#!/usr/bin/env python3
"""Agent handoff for AWS CLI SSO. Credentials remain managed by the AWS CLI."""
import argparse
import configparser
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def save(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
            stream.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class Auth:
    def __init__(self, profile):
        self.profile = profile
        self.config_file = Path(os.environ.get("AWS_CONFIG_FILE", "~/.aws/config")).expanduser().resolve()
        config = configparser.RawConfigParser()
        config.read(self.config_file)
        section = "default" if profile == "default" else "profile " + profile
        if not config.has_section(section):
            raise ValueError(f"AWS profile does not exist: {profile}")
        self.settings = dict(config[section])
        self.session = self.settings.get("sso_session")
        if not self.session or not config.has_section("sso-session " + self.session):
            raise ValueError("A named sso-session profile is required")
        if not all(self.settings.get(k) for k in ("sso_account_id", "sso_role_name")):
            raise ValueError("Profile must specify sso_account_id and sso_role_name")
        self.aws = shutil.which("aws")
        if not self.aws:
            raise ValueError("AWS CLI v2 is required")
        root = Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser()
        self.directory = root / "aws-agent-auth"
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory.chmod(0o700)
        key = hashlib.sha256((str(self.config_file) + "\0" + self.session).encode()).hexdigest()[:24]
        self.path = self.directory / (key + ".json")
        self.lock = self.directory / (key + ".lock")

    def initial(self, request_id=None):
        return {"status": "starting", "request_id": request_id or uuid.uuid4().hex,
                "profile": self.profile, "sso_session": self.session,
                "account_id": self.settings["sso_account_id"],
                "role": self.settings["sso_role_name"], "machine": socket.gethostname(),
                "started_at": timestamp()}

    def read(self):
        try:
            state = json.loads(self.path.read_text())
        except FileNotFoundError:
            return {"status": "not_started", "profile": self.profile}
        receipt = self.directory / ("notification-" + state.get("request_id", "none") + ".json")
        if receipt.exists():
            state["notification"] = json.loads(receipt.read_text())
        return state

    def command(self, *args):
        return [self.aws, *args, "--no-cli-pager", "--cli-connect-timeout", "8",
                "--cli-read-timeout", "15"]

    def identity(self):
        try:
            result = subprocess.run(self.command("sts", "get-caller-identity", "--profile",
                                    self.profile, "--output", "json"), capture_output=True,
                                    text=True, timeout=40)
        except subprocess.TimeoutExpired:
            return {"status": "error", "reason": "identity_check_timeout"}
        if result.returncode:
            error = (result.stderr or result.stdout).strip()
            needs_login = re.search(
                r"error loading sso token|token .+does not exist|token has expired|"
                r"sso session .+(?:expired|invalid)|unauthorizedexception|"
                r"invalidgrantexception|expiredtoken", error, re.I)
            return {"status": "authentication_required" if needs_login else "error",
                    "reason": "sso_login_required" if needs_login else "identity_check_failed",
                    "error": error}
        identity = json.loads(result.stdout)
        expected_role = "assumed-role/AWSReservedSSO_" + self.settings["sso_role_name"] + "_"
        if identity.get("Account") != self.settings["sso_account_id"] or expected_role not in identity.get("Arn", ""):
            return {"status": "error", "reason": "unexpected_identity", "identity": identity}
        return {"status": "ready", "profile": self.profile, "identity": identity,
                "verified_at": timestamp()}

    def status(self):
        state = self.read()
        if state["status"] in ("starting", "authentication_required"):
            with open(self.lock, "a+") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return state
                state = self.read()
                if state["status"] in ("starting", "authentication_required"):
                    state.update(status="error", reason="login_process_stopped")
        return state

    def ensure(self):
        fd = os.open(self.lock, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return self.handoff()
            state = self.initial()
            save(self.path, state)
            identity = self.identity()
            if identity["status"] != "authentication_required":
                state.update(identity)
                save(self.path, state)
                return state
            save(self.path, state)
            env = dict(os.environ, AWS_CONFIG_FILE=str(self.config_file), PYTHONUNBUFFERED="1")
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--profile", self.profile,
                              "_worker", "--lock-fd", str(fd)], pass_fds=(fd,), env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        finally:
            os.close(fd)
        return self.handoff()

    def handoff(self):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            state = self.status()
            if state["status"] in ("ready", "error") or (state["status"] == "authentication_required" and state.get("complete_link")):
                return state
            time.sleep(0.1)
        return self.status()

    def worker(self, lock_fd):
        state = self.read()
        proc = None
        try:
            proc = subprocess.Popen(self.command("sso", "login", "--sso-session", self.session,
                                    "--use-device-code", "--no-browser"), stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            selector = selectors.DefaultSelector()
            selector.register(proc.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + 900
            output, pending = "", ""
            complete_link_next = False
            while selector.get_map():
                if time.monotonic() >= deadline:
                    raise TimeoutError("AWS device authorization did not finish within 15 minutes")
                for key, _ in selector.select(timeout=1):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    text = chunk.decode(errors="replace")
                    output = (output + text)[-12000:]
                    pending += text
                    while "\n" in pending:
                        line, pending = pending.split("\n", 1)
                        line = line.strip()
                        if line.startswith("Alternatively,"):
                            complete_link_next = True
                        elif line.startswith("https://"):
                            host = urlsplit(line).hostname or ""
                            if not any(host.endswith(suffix) for suffix in
                                       (".signin.aws", ".awsapps.com", ".amazonaws.com", ".api.aws")):
                                raise ValueError("Unexpected AWS authorization link hostname")
                            state.update(status="authentication_required", authorization_url=line)
                            if complete_link_next:
                                state["complete_link"] = True
                            if "verification_url" not in state:
                                state["verification_url"] = line
                        elif re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", line):
                            state["user_code"] = line
                        save(self.path, state)
            code = proc.wait(timeout=5)
            state.pop("authorization_url", None)
            state.pop("verification_url", None)
            state.pop("user_code", None)
            state.pop("complete_link", None)
            if code:
                state.update(status="error", reason="sso_login_failed", error=output.strip(), exit_code=code)
            else:
                identity = self.identity()
                if identity["status"] == "authentication_required":
                    identity["status"] = "error"
                state.update(identity)
            save(self.path, state)
        except Exception as error:
            for key in ("authorization_url", "verification_url", "user_code"):
                state.pop(key, None)
            state.update(status="error", reason="login_worker_failed", error=str(error))
            save(self.path, state)
        finally:
            if proc and proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            os.close(lock_fd)

    def message(self):
        state = self.status()
        if state["status"] == "authentication_required" and state.get("authorization_url"):
            state["slack_message"] = {
                "text": (f"AWS approval requested for {state['machine']} · {state['profile']}\n"
                         f"<" + state["authorization_url"] + "|Approve AWS login>\n"
                         f"Code: {state.get('user_code', 'shown on the AWS page')}. "
                         "Open on your phone; work resumes automatically after approval."),
                "unfurl_links": False, "unfurl_media": False}
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="ic-data-science")
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("ensure", "status", "message"):
        sub.add_parser(name)
    wait = sub.add_parser("wait")
    wait.add_argument("--timeout", type=int, default=50)
    notified = sub.add_parser("notified")
    notified.add_argument("--request-id", required=True)
    notified.add_argument("--message-id", required=True)
    worker = sub.add_parser("_worker", help=argparse.SUPPRESS)
    worker.add_argument("--lock-fd", type=int, required=True)
    args = parser.parse_args()
    try:
        auth = Auth(args.profile)
        if args.action == "_worker":
            auth.worker(args.lock_fd)
            return 0
        if args.action == "wait":
            if not 0 <= args.timeout <= 55:
                parser.error("--timeout must be between 0 and 55 seconds")
            deadline = time.monotonic() + args.timeout
            while True:
                result = auth.status()
                if result["status"] not in ("starting", "authentication_required") or time.monotonic() >= deadline:
                    break
                time.sleep(0.5)
        elif args.action == "notified":
            if not re.fullmatch(r"[0-9a-f]{32}", args.request_id):
                raise ValueError("Invalid request ID")
            result = auth.status()
            if result.get("request_id") != args.request_id:
                raise ValueError("The authorization request has changed; notification not recorded")
            save(auth.directory / ("notification-" + args.request_id + ".json"),
                 {"message_id": args.message_id, "sent_at": timestamp()})
            result = auth.status()
        else:
            result = getattr(auth, args.action)()
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == "ready" else 2 if result["status"] in ("starting", "authentication_required") else 1
    except (OSError, ValueError, configparser.Error) as error:
        print(json.dumps({"status": "error", "error": str(error)}, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
