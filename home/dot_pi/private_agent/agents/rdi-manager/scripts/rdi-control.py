#!/usr/bin/env python3
"""RDI lifecycle operations using an already prepared AWS SSO profile. Never logs in."""
import argparse
import configparser
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

ACCOUNT = "011833511115"
DEFER_TAGS = ("PostponeStoppingUntil", "PostponeSuspensionUntil")
AUTH_ERRORS = re.compile(r"expiredtoken|tokenrefreshrequired|error loading sso token|sso session.*(?:expired|invalid)|token has expired|unable to locate credentials|no credentials|invalidgrantexception", re.I)


class Blocked(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def tag_map(instance):
    result = {}
    for tag in instance.get("Tags", []):
        key, value = tag["Key"], tag["Value"]
        if key in result:
            raise Blocked("blocked", "duplicate_ownership_or_metadata_tags")
        result[key] = value
    return result


def owned_rdi(instance, owner):
    tags = tag_map(instance)
    tagged_owner = tags.get("owner", "")
    name = tags.get("Name", "")
    legacy_owner = name.split(":", 1)[1] if ":" in name else ""
    if tagged_owner and tagged_owner != owner:
        return False
    if legacy_owner and legacy_owner != owner:
        return False
    if tagged_owner != owner and legacy_owner != owner:
        return False
    profile = instance.get("IamInstanceProfile", {}).get("Arn", "")
    groups = {group.get("GroupName") for group in instance.get("SecurityGroups", [])}
    return tags.get("ManagedBy") != "packer" and (
        profile == f"arn:aws:iam::{ACCOUNT}:instance-profile/rdi-dev-instance"
        or "rdi-dev-instance" in groups
    )


class Manager:
    def __init__(self, args):
        self.args = args
        self.config_file = str(Path(args.config_file).expanduser().resolve())
        self.aws = shutil.which("aws")
        self.submitted = False
        if not self.aws:
            raise Blocked("setup_required", "AWS CLI v2 is required")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]*", args.profile):
            raise Blocked("requires_auth", "invalid_explicit_profile")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-\d+", args.region):
            raise Blocked("blocked", "invalid_explicit_region")
        if any(os.environ.get(key) for key in (
            "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_SECURITY_TOKEN",
            "AWS_WEB_IDENTITY_TOKEN_FILE", "AWS_ROLE_ARN", "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI",
            "AWS_CONTAINER_CREDENTIALS_FULL_URI",
        )):
            raise Blocked("requires_auth", "conflicting_credential_provider_environment; parent must resolve with aws_auth")
        config = configparser.RawConfigParser()
        if not config.read(self.config_file):
            raise Blocked("requires_auth", "missing_approved_AWS_config_file")
        section = "default" if args.profile == "default" else "profile " + args.profile
        if not config.has_section(section):
            raise Blocked("requires_auth", "missing_approved_profile")
        settings = dict(config[section])
        forbidden = {"credential_process", "source_profile", "credential_source", "role_arn", "web_identity_token_file", "aws_access_key_id", "aws_secret_access_key", "aws_session_token"}
        if forbidden.intersection(settings):
            raise Blocked("requires_auth", "profile_has_unapproved_credential_provider")
        shared = configparser.RawConfigParser()
        shared.read(Path(os.environ.get("AWS_SHARED_CREDENTIALS_FILE", "~/.aws/credentials")).expanduser())
        if shared.has_section(args.profile) and forbidden.intersection(shared[args.profile]):
            raise Blocked("requires_auth", "shared_credentials_override_selected_profile")
        if settings.get("sso_account_id") != ACCOUNT or settings.get("sso_role_name") != args.permission_set:
            raise Blocked("requires_auth", "approved_profile_target_mismatch")
        session = settings.get("sso_session")
        if not session or not config.has_section("sso-session " + session):
            raise Blocked("requires_auth", "AWS agent must supply a named-session SSO profile")
        self.env = dict(os.environ, AWS_CONFIG_FILE=self.config_file, AWS_PAGER="", AWS_MAX_ATTEMPTS="1", AWS_RETRY_MODE="standard")
        version = subprocess.run([self.aws, "--version"], capture_output=True, text=True, timeout=10, env=self.env)
        if version.returncode or not (version.stdout + version.stderr).startswith("aws-cli/2."):
            raise Blocked("setup_required", "AWS CLI v2 is required")
        identity = self.call("sts", "get-caller-identity")
        arn = identity.get("Arn", "")
        expected_role = rf"arn:aws:sts::{ACCOUNT}:assumed-role/AWSReservedSSO_{re.escape(args.permission_set)}_[A-Za-z0-9]+/.+"
        if identity.get("Account") != ACCOUNT or arn != args.expected_arn or not re.fullmatch(expected_role, arn):
            raise Blocked("requires_auth", "unexpected_identity; do not select another role")
        user_id = identity.get("UserId", "")
        if ":" not in user_id:
            raise Blocked("blocked", "cannot_establish_instance_owner_from_identity")
        self.owner = user_id.split(":", 1)[1]
        if not re.fullmatch(r"[A-Za-z0-9._%+-]+@opendoor\.com", self.owner) or arn.rsplit("/", 1)[-1] != self.owner:
            raise Blocked("blocked", "cannot_establish_email_owner; do not guess ownership")

    def call(self, service, operation, *arguments, mutation=False):
        command = [self.aws, "--profile", self.args.profile, "--region", self.args.region,
                   "--output", "json", "--no-cli-pager", "--cli-connect-timeout", "8", "--cli-read-timeout", "15",
                   service, operation, *arguments]
        if mutation:
            self.submitted = True
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=40, env=self.env)
        except subprocess.TimeoutExpired:
            raise Blocked("pending" if self.submitted else "blocked", "request_timeout; inspect current state before any retry")
        if result.returncode:
            error = (result.stderr or result.stdout).strip()
            status = "requires_auth" if AUTH_ERRORS.search(error) else "blocked"
            raise Blocked(status, error[:600] or "AWS request failed")
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def instance(self, instance_id):
        if not re.fullmatch(r"i-(?:[a-f0-9]{8}|[a-f0-9]{17})", instance_id or ""):
            raise Blocked("blocked", "an_exact_instance_id_is_required")
        response = self.call("ec2", "describe-instances", "--instance-ids", instance_id)
        found = [i for reservation in response.get("Reservations", []) for i in reservation.get("Instances", [])]
        if len(found) != 1 or found[0].get("InstanceId") != instance_id:
            raise Blocked("blocked", "instance_not_found_or_ambiguous")
        if not owned_rdi(found[0], self.owner):
            raise Blocked("blocked", "ownership_conflict_or_not_a_user_RDI; do not retag or bypass")
        return found[0]

    def summary(self, instance):
        tags = tag_map(instance)
        return {"instance_id": instance["InstanceId"], "state": instance["State"]["Name"],
                "instance_type": instance.get("InstanceType"), "az": instance.get("Placement", {}).get("AvailabilityZone"),
                "owner": self.owner, "hibernation_configured": instance.get("HibernationOptions", {}).get("Configured", False),
                "auto_stop_tags": {key: tags[key] for key in DEFER_TAGS if key in tags},
                "cleanup_estimate_tags": {key: tags[key] for key in ("TimeUntilStop", "TimeUntilTerminate") if key in tags}}

    def run(self):
        args = self.args
        if args.action == "list":
            found = {}
            for key, value in (("owner", self.owner), ("Name", "*:" + self.owner)):
                response = self.call("ec2", "describe-instances", "--filters", f"Name=tag:{key},Values={value}")
                for reservation in response.get("Reservations", []):
                    for instance in reservation.get("Instances", []):
                        if owned_rdi(instance, self.owner):
                            found[instance["InstanceId"]] = self.summary(instance)
            return {"status": "observed", "instances": sorted(found.values(), key=lambda i: i["instance_id"])}
        before = self.instance(args.instance_id)
        state = before["State"]["Name"]
        if args.action == "status":
            return {"status": "observed", "instance": self.summary(before)}
        if args.action == "pause":
            raise Blocked("needs_input", "pause is ambiguous: stop compute, hibernate memory, or pause auto-stop? No change made")
        if state in ("terminated", "shutting-down"):
            raise Blocked("blocked", "instance_is_terminal")
        operation, parameters, desired = None, [], None
        if args.action in ("start", "stop", "hibernate"):
            desired = "running" if args.action == "start" else "stopped"
            if state == desired and args.action != "hibernate":
                return {"status": "completed", "changed": False, "instance": self.summary(before)}
            if state in ("pending", "stopping"):
                return {"status": "pending", "changed": False, "instance": self.summary(before), "reason": "observe existing transition; do not issue another mutation"}
            if args.action == "hibernate" and (state != "running" or not before.get("HibernationOptions", {}).get("Configured")):
                raise Blocked("blocked", "hibernation_requires_running_instance_with_hibernation_configured; stop is not a substitute")
            if args.action == "start" and state != "stopped" or args.action == "stop" and state != "running":
                raise Blocked("blocked", "unsupported_source_state")
            operation = "start-instances" if args.action == "start" else "stop-instances"
            parameters = ["--instance-ids", args.instance_id]
            if args.action == "hibernate":
                parameters.append("--hibernate")
        elif args.action == "reboot":
            if state != "running":
                raise Blocked("blocked", "reboot_requires_running_instance")
            operation, parameters = "reboot-instances", ["--instance-ids", args.instance_id]
        elif args.action == "resize":
            if state != "stopped":
                raise Blocked("blocked", "resize_requires_stopped_instance; stop/restart needs separate authorization")
            if not re.fullmatch(r"[a-z][a-z0-9-]*\.[a-z0-9]+", args.instance_type or ""):
                raise Blocked("needs_input", "an_explicit_instance_type_is_required")
            if before.get("InstanceType") == args.instance_type:
                return {"status": "completed", "changed": False, "instance": self.summary(before)}
            types = self.call("ec2", "describe-instance-types", "--instance-types", args.instance_type).get("InstanceTypes", [])
            if len(types) != 1 or before.get("Architecture") not in types[0].get("ProcessorInfo", {}).get("SupportedArchitectures", []):
                raise Blocked("blocked", "instance_type_architecture_mismatch_or_unknown")
            operation, parameters = "modify-instance-attribute", ["--instance-id", args.instance_id, "--instance-type", json.dumps({"Value": args.instance_type})]
        elif args.action == "pause-auto-stop":
            if args.hours is None or not math.isfinite(args.hours) or not 0 < args.hours <= 168:
                raise Blocked("needs_input", "specify_duration_greater_than_zero_and_at_most_168_hours")
            now = time.time()
            tags = tag_map(before)
            try:
                existing = [int(tags[key]) for key in DEFER_TAGS if key in tags]
            except ValueError:
                raise Blocked("blocked", "malformed_cleanup_deferral; do not overwrite unknown metadata")
            deadline = max([now + args.hours * 3600] + existing)
            if deadline > now + 168 * 3600:
                raise Blocked("needs_input", "existing_deferral_exceeds_seven_days; do not shorten or extend it implicitly")
            until = str(int(deadline))
            # Cleanup reads either key; align an existing second key so tag order cannot defeat the request.
            keys = ["PostponeStoppingUntil"] + (["PostponeSuspensionUntil"] if "PostponeSuspensionUntil" in tags else [])
            operation, parameters = "create-tags", ["--resources", args.instance_id, "--tags", json.dumps([{"Key": key, "Value": until} for key in keys])]
        elif args.action == "resume-auto-stop":
            operation, parameters = "delete-tags", ["--resources", args.instance_id, "--tags", json.dumps([{"Key": key} for key in DEFER_TAGS])]
        elif args.action == "terminate":
            if args.confirm_terminate != args.instance_id:
                raise Blocked("needs_confirmation", "permanent data loss: require fresh user confirmation naming this instance ID")
            operation, parameters, desired = "terminate-instances", ["--instance-ids", args.instance_id], "terminated"
        else:
            raise Blocked("blocked", "unsupported_action")
        if not args.apply:
            return {"status": "planned", "operation": operation, "changed": False, "instance": self.summary(before)}
        latest = self.instance(args.instance_id)
        if any(latest.get(key) != before.get(key) for key in ("State", "InstanceType", "Architecture", "HibernationOptions")):
            raise Blocked("blocked", "instance_changed_during_preflight; observe and replan without retrying the mutation")
        if args.action in ("pause-auto-stop", "resume-auto-stop"):
            old_tags, new_tags = tag_map(before), tag_map(latest)
            if any(old_tags.get(key) != new_tags.get(key) for key in DEFER_TAGS):
                raise Blocked("blocked", "cleanup_deferral_changed_during_preflight; do not overwrite concurrent changes")
        self.call("ec2", operation, *parameters, mutation=True)
        after = self.instance(args.instance_id)
        after_tags = tag_map(after)
        verified = desired is not None and after["State"]["Name"] == desired
        if args.action == "resize":
            verified = after.get("InstanceType") == args.instance_type
        elif args.action == "pause-auto-stop":
            verified = all(after_tags.get(key) == until for key in keys)
        elif args.action == "resume-auto-stop":
            verified = not any(key in after_tags for key in DEFER_TAGS)
        return {"status": "completed" if verified else "pending", "submitted": True, "operation": operation,
                "instance": self.summary(after), "reason": "observed target state/metadata" if verified else "accepted request; completion not yet verified",
                "hibernation_requested": args.action == "hibernate"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--config-file", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--permission-set", required=True)
    parser.add_argument("--expected-arn", required=True)
    parser.add_argument("action", choices=["list", "status", "start", "stop", "pause", "hibernate", "reboot", "resize", "pause-auto-stop", "resume-auto-stop", "terminate"])
    parser.add_argument("--instance-id")
    parser.add_argument("--instance-type")
    parser.add_argument("--hours", type=float)
    parser.add_argument("--confirm-terminate")
    parser.add_argument("--apply", action="store_true", help="Execute an explicitly authorized action; default is a read-only plan")
    args = parser.parse_args()
    manager = None
    try:
        manager = Manager(args)
        result = manager.run()
    except Blocked as error:
        result = {"status": error.status, "reason": error.reason}
    except (OSError, ValueError, TypeError, KeyError, configparser.Error, subprocess.TimeoutExpired):
        result = {"status": "blocked", "reason": "configuration, prerequisite, or response error; inspect privately, do not attempt login"}
    if manager and manager.submitted:
        result["submitted"] = True
        result["retry_policy"] = "observe before any retry; a failed response may follow an accepted mutation"
    result.update(profile=args.profile, config_file=str(Path(args.config_file).expanduser().resolve()), region=args.region,
                  observed_at=datetime.now(timezone.utc).isoformat())
    print(json.dumps(result))
    return 0 if result["status"] in ("observed", "planned", "completed") else 2 if result["status"] in ("pending", "needs_input", "needs_confirmation", "requires_auth") else 1


if __name__ == "__main__":
    raise SystemExit(main())
