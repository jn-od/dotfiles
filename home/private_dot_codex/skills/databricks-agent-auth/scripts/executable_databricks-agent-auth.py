#!/usr/bin/env python3
"""Agent handoff for Databricks CLI OAuth; the CLI manages credential storage."""
import argparse
import configparser
import fcntl
import hashlib
import hmac
import http.client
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
from urllib.parse import urlsplit, parse_qs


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
        self.config_file = Path(os.environ.get("DATABRICKS_CONFIG_FILE", "~/.databrickscfg")).expanduser().resolve()
        config = configparser.RawConfigParser()
        config.read(self.config_file)
        if profile == "__settings__" or (profile != "DEFAULT" and not config.has_section(profile)):
            raise ValueError(f"Databricks profile does not exist: {profile}")
        self.settings = dict(config[profile])
        self.host = self.settings.get("host", "").rstrip("/")
        parsed = urlsplit(self.host)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Profile must specify an HTTPS Databricks workspace host")
        if os.environ.get("DATABRICKS_HOST", self.host).rstrip("/") != self.host:
            raise ValueError("DATABRICKS_HOST conflicts with the selected profile")
        self.cli = shutil.which("databricks")
        if not self.cli:
            raise ValueError("Databricks CLI is required")
        policy_path = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser() / "databricks-agent-auth.json"
        self.policy = json.loads(policy_path.read_text()) if policy_path.exists() else {}
        if profile == self.policy.get("profile") and self.host != self.policy.get("host"):
            raise ValueError("Workspace host differs from the recorded configuration; review before signing in")
        root = Path(os.environ.get("XDG_STATE_HOME", "~/.local/state")).expanduser()
        self.directory = root / "databricks-agent-auth"
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory.chmod(0o700)
        key = hashlib.sha256((str(self.config_file) + "\0" + self.host + "\0" + profile).encode()).hexdigest()[:24]
        self.path = self.directory / (key + ".json")
        self.lock = self.directory / (key + ".lock")

    def initial(self, request_id=None):
        return {"status": "starting", "request_id": request_id or uuid.uuid4().hex,
                "profile": self.profile, "host": self.host, "machine": socket.gethostname(),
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
        return [self.cli, *args, "--profile", self.profile]

    def environment(self):
        return dict(os.environ, DATABRICKS_CONFIG_FILE=str(self.config_file), BROWSER="none", NO_COLOR="1")

    def identity(self):
        try:
            result = subprocess.run(self.command("current-user", "me", "--attributes", "id,userName,active",
                                    "--output", "json"), capture_output=True,
                                    text=True, timeout=40, env=self.environment(), stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"status": "error", "reason": "identity_check_timeout"}
        if result.returncode:
            error = (result.stderr or result.stdout).strip()
            needs_login = re.search(
                r"no (?:cached |oauth )?tokens? (?:found|available)|not logged in|"
                r"please (?:run .*auth login|re.?authenticate|log in)|"
                r"refresh token (?:is invalid|is missing|has expired)|invalid_grant|"
                r"missing refresh token|cache:.*not found|token (?:has )?expired|"
                r"cannot find.*(?:token|credentials)", error, re.I)
            needs_login = needs_login and self.settings.get("auth_type", "databricks-cli") == "databricks-cli"
            return {"status": "authentication_required" if needs_login else "error",
                    "reason": "oauth_login_required" if needs_login else "identity_check_failed",
                    "error": error}
        identity = json.loads(result.stdout)
        expected_user = self.policy.get("user_name")
        if not identity.get("id") or not identity.get("userName") or identity.get("active") is False or (expected_user and identity.get("userName") != expected_user):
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
            env = self.environment()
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
            if state["status"] in ("ready", "error") or (state["status"] == "authentication_required" and state.get("authorization_url")):
                return state
            time.sleep(0.1)
        return self.status()

    def worker(self, lock_fd):
        state = self.read()
        proc = None
        try:
            proc = subprocess.Popen(self.command("auth", "login", "--host", self.host, "--timeout", "15m"),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, env=self.environment(), start_new_session=True)
            selector = selectors.DefaultSelector()
            selector.register(proc.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + 900
            output, pending = "", ""
            while selector.get_map():
                if time.monotonic() >= deadline:
                    raise TimeoutError("Databricks authorization did not finish within 15 minutes")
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
                        if line.startswith("https://"):
                            url = urlsplit(line)
                            if url.hostname not in {urlsplit(self.host).hostname, "accounts.cloud.databricks.com", "login.databricks.com"}:
                                raise ValueError("Unexpected Databricks authorization link hostname")
                            params = parse_qs(url.query)
                            callback = self.one(params, "redirect_uri")
                            expected_state = self.one(params, "state")
                            self.loopback(callback)
                            if self.one(params, "client_id") != "databricks-cli" or self.one(params, "code_challenge_method") != "S256" or not self.one(params, "code_challenge"):
                                raise ValueError("Expected Databricks CLI OAuth with PKCE")
                            state.update(status="authentication_required", authorization_url=line,
                                         callback_uri=callback, oauth_state=expected_state,
                                         phone_requires_callback_return=True)
                        save(self.path, state)
            code = proc.wait(timeout=5)
            self.clear_challenge(state)
            if code:
                state.update(status="error", reason="oauth_login_failed",
                             error=re.sub(r"https?://\S+", "<URL omitted>", output).strip(), exit_code=code)
            else:
                identity = self.identity()
                if identity["status"] == "authentication_required":
                    identity["status"] = "error"
                state.update(identity)
            save(self.path, state)
        except Exception as error:
            self.clear_challenge(state)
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
                "text": (f"Databricks sign-in for {state['machine']} · {state['profile']}\n"
                         f"<" + state["authorization_url"] + "|Sign in to Databricks>\n"
                         "On a phone: after sign-in, reply here with the final localhost URL so the agent can finish. "
                         "The phone may show a connection error at that final URL."),
                "unfurl_links": False, "unfurl_media": False}
        return state

    @staticmethod
    def one(params, key):
        values = params.get(key, [])
        if len(values) != 1 or not values[0]:
            raise ValueError("Missing or ambiguous OAuth parameter: " + key)
        return values[0]

    @staticmethod
    def loopback(value):
        url = urlsplit(value)
        if url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"} or not url.port or url.username or url.password or url.fragment:
            raise ValueError("OAuth callback must target the CLI's local loopback listener")
        return url

    @staticmethod
    def clear_challenge(state):
        for key in ("authorization_url", "callback_uri", "oauth_state", "phone_requires_callback_return"):
            state.pop(key, None)

    def complete(self, callback_url):
        state = self.status()
        if state["status"] != "authentication_required":
            raise ValueError("No active Databricks login is waiting for a callback")
        expected = self.loopback(state["callback_uri"])
        supplied = self.loopback(callback_url)
        if (supplied.hostname, supplied.port, supplied.path or "/") != (expected.hostname, expected.port, expected.path or "/"):
            raise ValueError("Callback destination does not match the active request")
        params = parse_qs(supplied.query, keep_blank_values=True)
        if not hmac.compare_digest(self.one(params, "state"), state["oauth_state"]):
            raise ValueError("Callback state does not match the active request")
        if "error" not in params:
            self.one(params, "code")
        connection = http.client.HTTPConnection(expected.hostname, expected.port, timeout=10)
        try:
            connection.request("GET", (expected.path or "/") + "?" + supplied.query)
            response = connection.getresponse()
            response.read(65536)
            if response.status not in range(200, 400):
                raise ValueError("Local OAuth listener rejected the callback")
        finally:
            connection.close()
        # Only report the verified identity/state. Never print or persist the code.
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            result = self.status()
            if result["status"] not in ("starting", "authentication_required"):
                return result
            time.sleep(0.1)
        return self.status()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=os.environ.get("DATABRICKS_CONFIG_PROFILE", "DEFAULT"))
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("ensure", "status", "message"):
        sub.add_parser(name)
    sub.add_parser("complete", help="Read the final localhost callback URL from standard input")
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
        if args.action == "complete":
            callback = sys.stdin.readline(16384).strip()
            if not callback:
                raise ValueError("Expected the localhost callback URL on standard input")
            result = auth.complete(callback)
        elif args.action == "wait":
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
    except (OSError, ValueError, configparser.Error, http.client.HTTPException) as error:
        print(json.dumps({"status": "error", "error": str(error)}, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
