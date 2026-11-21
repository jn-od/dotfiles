"""Offline RDI safety tests. Every AWS process is mocked; no cloud access occurs."""
import argparse
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "scripts/rdi-control.py"
spec = importlib.util.spec_from_file_location("rdi_control", SOURCE)
rdi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rdi)

OWNER = "jonathan.norton@opendoor.com"
ID = "i-0123456789abcdef0"
OTHER = "i-0123456789abcdef1"
ARN = f"arn:aws:sts::{rdi.ACCOUNT}:assumed-role/AWSReservedSSO_ps-eng-opendoor_abc123/{OWNER}"


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pi-rdi-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.config = self.root / "config"
        self.config.write_text(f"""[profile rdi-dev]
sso_session = opendoor
sso_account_id = {rdi.ACCOUNT}
sso_role_name = ps-eng-opendoor
[sso-session opendoor]
sso_start_url = https://opendoor.awsapps.com/start
sso_region = us-east-1
""")
        self.environment = patch.dict(os.environ, {"HOME": str(self.root), "PATH": "/fixture", "AWS_PROFILE": "unrelated-default"}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.which = patch.object(rdi.shutil, "which", return_value="/fixture/aws")
        self.which.start()
        self.addCleanup(self.which.stop)
        self.process = patch.object(rdi.subprocess, "run", side_effect=self.aws)
        self.process.start()
        self.addCleanup(self.process.stop)
        self.calls = []
        self.identity = {"Account": rdi.ACCOUNT, "Arn": ARN, "UserId": "AROA_FIXTURE:" + OWNER}
        self.current = {"InstanceId": ID, "InstanceType": "m7i.2xlarge", "Architecture": "x86_64",
                        "State": {"Name": "stopped"}, "Placement": {"AvailabilityZone": "us-east-1b"},
                        "IamInstanceProfile": {"Arn": f"arn:aws:iam::{rdi.ACCOUNT}:instance-profile/rdi-dev-instance"},
                        "Tags": [{"Key": "Name", "Value": "AROA_OLD:" + OWNER}, {"Key": "owner", "Value": OWNER}],
                        "HibernationOptions": {"Configured": False}}
        self.extra = []
        self.error_operation = None
        self.error_message = ""
        self.timeout_after_write = False

    def args(self, action="status", **overrides):
        values = dict(profile="rdi-dev", config_file=str(self.config), region="us-east-1",
                      permission_set="ps-eng-opendoor", expected_arn=ARN, action=action,
                      instance_id=ID, instance_type=None, hours=None, confirm_terminate=None, apply=False)
        values.update(overrides)
        return argparse.Namespace(**values)

    def manager(self, action="status", **overrides):
        return rdi.Manager(self.args(action, **overrides))

    def mutations(self):
        return [command for command in self.calls if any(operation in command for operation in (
            "start-instances", "stop-instances", "reboot-instances", "modify-instance-attribute", "create-tags", "delete-tags", "terminate-instances"))]

    def aws(self, command, **kwargs):
        self.calls.append(command)
        self.assertEqual(command[0], "/fixture/aws")
        self.assertNotIn("login", command)
        self.assertNotIn("logout", command)
        self.assertNotIn("sso", command)
        self.assertEqual(kwargs["env"]["AWS_CONFIG_FILE"], str(self.config))
        self.assertEqual(kwargs["env"]["AWS_MAX_ATTEMPTS"], "1")
        self.assertEqual(kwargs["env"]["AWS_PROFILE"], "unrelated-default")
        if command[1:] == ["--version"]:
            return subprocess.CompletedProcess(command, 0, "aws-cli/2.39.6 fixture", "")
        self.assertEqual(command[command.index("--profile") + 1], "rdi-dev")
        self.assertEqual(command[command.index("--region") + 1], "us-east-1")
        service = "sts" if "sts" in command else "ec2"
        operation = command[command.index(service) + 1]
        if operation == self.error_operation:
            return subprocess.CompletedProcess(command, 255, "", self.error_message)
        result = {}
        if operation == "get-caller-identity":
            result = self.identity
        elif operation == "describe-instances":
            result = {"Reservations": [{"Instances": [deepcopy(self.current)] + deepcopy(self.extra)}]}
        elif operation == "describe-instance-types":
            kind = command[command.index("--instance-types") + 1]
            result = {"InstanceTypes": [{"InstanceType": kind, "ProcessorInfo": {"SupportedArchitectures": ["arm64" if kind.startswith("m7g") else "x86_64"]}}]}
        elif operation in ("start-instances", "stop-instances", "terminate-instances"):
            self.current["State"]["Name"] = {"start-instances": "pending", "stop-instances": "stopping", "terminate-instances": "shutting-down"}[operation]
        elif operation == "modify-instance-attribute":
            self.current["InstanceType"] = json.loads(command[command.index("--instance-type") + 1])["Value"]
        elif operation in ("create-tags", "delete-tags"):
            updates = json.loads(command[command.index("--tags") + 1])
            tags = {tag["Key"]: tag["Value"] for tag in self.current["Tags"]}
            for tag in updates:
                if operation == "delete-tags":
                    tags.pop(tag["Key"], None)
                else:
                    tags[tag["Key"]] = tag["Value"]
            self.current["Tags"] = [{"Key": key, "Value": value} for key, value in tags.items()]
        elif operation != "reboot-instances":
            self.fail("Unexpected AWS operation: " + operation)
        if self.timeout_after_write and self.mutations():
            self.timeout_after_write = False
            raise subprocess.TimeoutExpired(command, 40)
        return subprocess.CompletedProcess(command, 0, json.dumps(result), "")

    def blocked(self, action, status, **overrides):
        with self.assertRaises(rdi.Blocked) as context:
            self.manager(action, **overrides).run()
        self.assertEqual(context.exception.status, status)
        return context.exception.reason

    def test_default_is_read_only_and_uses_approved_identity(self):
        before = self.config.read_text()
        result = self.manager("start").run()
        self.assertEqual(result["status"], "planned")
        self.assertEqual(self.mutations(), [])
        self.assertEqual(self.config.read_text(), before)
        self.assertFalse((self.root / ".aws").exists())

    def test_inventory_merges_owner_and_legacy_queries_without_foreign_or_non_rdi(self):
        foreign = deepcopy(self.current)
        foreign["InstanceId"] = OTHER
        foreign["Tags"] = [{"Key": "owner", "Value": "someone.else@opendoor.com"}]
        unrelated = deepcopy(self.current)
        unrelated["InstanceId"] = "i-0123456789abcdef2"
        unrelated.pop("IamInstanceProfile")
        self.extra = [foreign, unrelated]
        result = self.manager("list").run()
        self.assertEqual([item["instance_id"] for item in result["instances"]], [ID])
        queries = [command for command in self.calls if "--filters" in command]
        self.assertEqual(len(queries), 2)
        self.assertIn(f"Name=tag:owner,Values={OWNER}", queries[0])
        self.assertIn(f"Name=tag:Name,Values=*:{OWNER}", queries[1])

    def test_conflicting_ownership_and_packer_are_never_mutated(self):
        for tags in (
            [{"Key": "owner", "Value": "someone.else@opendoor.com"}, {"Key": "Name", "Value": "AROA:" + OWNER}],
            [{"Key": "owner", "Value": OWNER}, {"Key": "Name", "Value": "AROA:someone.else@opendoor.com"}],
            [{"Key": "owner", "Value": OWNER}, {"Key": "ManagedBy", "Value": "packer"}],
        ):
            with self.subTest(tags=tags):
                self.current["Tags"] = tags
                self.blocked("start", "blocked", apply=True)
                self.assertEqual(self.mutations(), [])

    def test_legacy_owner_and_security_group_are_supported(self):
        self.current["Tags"] = [{"Key": "Name", "Value": "OTHER_ROLE_ID:" + OWNER}]
        self.current.pop("IamInstanceProfile")
        self.current["SecurityGroups"] = [{"GroupName": "rdi-dev-instance"}]
        self.assertEqual(self.manager().run()["status"], "observed")

    def test_start_is_submitted_once_then_observed_without_retry(self):
        result = self.manager("start", apply=True).run()
        self.assertEqual(result["status"], "pending")
        self.assertTrue(result["submitted"])
        self.assertEqual(len(self.mutations()), 1)
        self.assertEqual(self.manager("start", apply=True).run()["status"], "pending")
        self.current["State"]["Name"] = "running"
        self.assertEqual(self.manager("status").run()["instance"]["state"], "running")
        self.assertFalse(self.manager("start", apply=True).run()["changed"])
        self.assertEqual(len(self.mutations()), 1)

    def test_stop_is_not_hibernation_or_force(self):
        self.current["State"]["Name"] = "running"
        result = self.manager("stop", apply=True).run()
        self.assertEqual(result["status"], "pending")
        command = self.mutations()[0]
        self.assertNotIn("--hibernate", command)
        self.assertNotIn("--force", command)
        self.assertNotIn("--skip-os-shutdown", command)

    def test_ambiguous_pause_does_nothing(self):
        self.blocked("pause", "needs_input", apply=True)
        self.assertEqual(self.mutations(), [])

    def test_hibernation_requires_support_and_is_never_substituted(self):
        self.current["State"]["Name"] = "running"
        self.blocked("hibernate", "blocked", apply=True)
        self.assertEqual(self.mutations(), [])
        self.current["HibernationOptions"]["Configured"] = True
        result = self.manager("hibernate", apply=True).run()
        self.assertTrue(result["hibernation_requested"])
        self.assertIn("--hibernate", self.mutations()[0])

    def test_pause_auto_stop_preserves_longer_deferral_aligns_tags_and_leaves_compute(self):
        future = str(int(time.time() + 3 * 24 * 3600))
        self.current["Tags"] += [{"Key": "PostponeStoppingUntil", "Value": future}, {"Key": "PostponeSuspensionUntil", "Value": "1"}]
        result = self.manager("pause-auto-stop", hours=1, apply=True).run()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["instance"]["auto_stop_tags"], {key: future for key in rdi.DEFER_TAGS})
        self.assertEqual(self.current["State"]["Name"], "stopped")
        self.assertEqual(len(self.mutations()), 1)
        self.assertIn("create-tags", self.mutations()[0])

    def test_pause_duration_is_required_finite_and_bounded(self):
        for hours in (None, 0, -1, 169, float("nan"), float("inf")):
            with self.subTest(hours=hours):
                self.blocked("pause-auto-stop", "needs_input", hours=hours, apply=True)
        self.assertEqual(self.mutations(), [])

    def test_restore_auto_stop_only_removes_deferrals(self):
        self.current["Tags"] += [{"Key": key, "Value": "123"} for key in rdi.DEFER_TAGS]
        self.current["Tags"].append({"Key": "LastActivityAt", "Value": "777"})
        result = self.manager("resume-auto-stop", apply=True).run()
        self.assertEqual(result["status"], "completed")
        tags = rdi.tag_map(self.current)
        self.assertEqual(tags["LastActivityAt"], "777")
        self.assertEqual(tags["owner"], OWNER)
        self.assertFalse(any(key in tags for key in rdi.DEFER_TAGS))

    def test_resize_needs_stopped_state_and_compatible_explicit_type(self):
        self.current["State"]["Name"] = "running"
        self.blocked("resize", "blocked", instance_type="m7i.4xlarge", apply=True)
        self.current["State"]["Name"] = "stopped"
        self.blocked("resize", "blocked", instance_type="m7g.4xlarge", apply=True)
        self.assertEqual(self.mutations(), [])
        result = self.manager("resize", instance_type="m7i.4xlarge", apply=True).run()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["instance"]["instance_type"], "m7i.4xlarge")
        self.assertEqual(len(self.mutations()), 1)

    def test_reboot_acceptance_is_not_claimed_as_completion(self):
        self.current["State"]["Name"] = "running"
        self.assertEqual(self.manager("reboot", apply=True).run()["status"], "pending")

    def test_termination_requires_exact_confirmation_and_never_uses_force(self):
        self.blocked("terminate", "needs_confirmation", apply=True)
        self.blocked("terminate", "needs_confirmation", confirm_terminate=OTHER, apply=True)
        self.assertEqual(self.mutations(), [])
        self.assertEqual(self.manager("terminate", confirm_terminate=ID, apply=True).run()["status"], "pending")
        self.assertIn("terminate-instances", self.mutations()[0])

    def test_expired_credentials_request_auth_but_access_denied_does_not(self):
        self.error_operation = "get-caller-identity"
        self.error_message = "ExpiredToken: token has expired"
        self.blocked("start", "requires_auth", apply=True)
        self.assertEqual(self.mutations(), [])
        self.error_operation = "describe-instances"
        self.error_message = "AccessDenied: not authorized to perform ec2:DescribeInstances"
        self.blocked("start", "blocked", apply=True)
        self.assertEqual(self.mutations(), [])

    def test_wrong_identity_and_account_never_select_a_different_profile(self):
        for field, value in (("Account", "073545338079"), ("Arn", ARN.replace("ps-eng", "ps-admin"))):
            original = self.identity[field]
            self.identity[field] = value
            self.blocked("start", "requires_auth", apply=True)
            self.identity[field] = original
        self.assertFalse(any("ec2" in command for command in self.calls))

    def test_conflicting_provider_is_not_cleared_or_executed(self):
        with patch.dict(os.environ, AWS_ACCESS_KEY_ID="fixture-only"):
            self.blocked("start", "requires_auth", apply=True)
            self.assertEqual(os.environ["AWS_ACCESS_KEY_ID"], "fixture-only")
        self.config.write_text(self.config.read_text().replace("sso_session = opendoor", "credential_process = forbidden-browser-login\nsso_session = opendoor"))
        self.blocked("start", "requires_auth", apply=True)
        self.assertEqual(self.calls, [])

    def test_uncertain_mutation_is_never_replayed_after_timeout(self):
        self.timeout_after_write = True
        manager = self.manager("start", apply=True)
        with self.assertRaises(rdi.Blocked) as error:
            manager.run()
        self.assertEqual(error.exception.status, "pending")
        self.assertTrue(manager.submitted)
        self.assertEqual(self.current["State"]["Name"], "pending")
        self.assertEqual(self.manager("status").run()["status"], "observed")
        self.assertEqual(len(self.mutations()), 1)

    def test_preflight_state_or_deferral_races_do_not_write(self):
        for action in ("start", "pause-auto-stop"):
            with self.subTest(action=action):
                self.current["State"]["Name"] = "stopped"
                self.current["Tags"] = [{"Key": "owner", "Value": OWNER}]
                manager = self.manager(action, hours=1, apply=True)
                observe = manager.instance
                count = 0

                def concurrent_change(instance_id):
                    nonlocal count
                    count += 1
                    if count == 2:
                        if action == "start":
                            self.current["State"]["Name"] = "pending"
                        else:
                            self.current["Tags"].append({"Key": "PostponeStoppingUntil", "Value": "123"})
                    return observe(instance_id)

                manager.instance = concurrent_change
                with self.assertRaises(rdi.Blocked) as error:
                    manager.run()
                self.assertEqual(error.exception.status, "blocked")
                self.assertEqual(self.mutations(), [])

    def test_exact_instance_id_required_and_ownership_is_not_repaired(self):
        self.blocked("start", "blocked", instance_id="my-laptop", apply=True)
        self.assertEqual(self.mutations(), [])


if __name__ == "__main__":
    unittest.main()
