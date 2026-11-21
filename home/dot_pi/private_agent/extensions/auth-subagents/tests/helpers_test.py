"""Offline process tests: fake CLIs only, never real AWS, OAuth, Slack, or MCP calls."""
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
AWS = ROOT / "skills/aws-agent-auth/scripts/aws-agent-auth.py"
MCP = ROOT / "agents/mcp-manager/scripts/login.py"


class Helpers(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="pi-auth-helpers-")
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                        PI_CODING_AGENT_DIR=str(self.root / "pi"), XDG_STATE_HOME=str(self.root / "state"),
                        AWS_CONFIG_FILE=str(self.root / "config"), TEST_ROOT=str(self.root), PYTHONDONTWRITEBYTECODE="1")
        self.children = []

    def tearDown(self):
        # Release any fixture waiting for approval; leave no detached test workers.
        (self.root / "approve").touch()
        for pid in self.children:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        time.sleep(0.05)
        self.temp.cleanup()

    def executable(self, name, source):
        file = self.bin / name
        file.write_text("#!" + sys.executable + "\n" + source)
        file.chmod(0o700)

    def call(self, helper, *args, input=None, env=None):
        result = subprocess.run([sys.executable, str(helper), *args], input=input, text=True,
                                capture_output=True, env=env or self.env, cwd=self.root, timeout=15)
        self.assertTrue(result.stdout, result.stderr)
        return result.returncode, json.loads(result.stdout)

    def poll(self, fn, terminal):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            code, state = fn()
            if state["status"] in terminal and (state["status"] != "running" or state.get("output_tail")):
                return code, state
            time.sleep(0.05)
        self.fail("Fixture did not reach expected status: " + repr(state))

    def test_mcp_pty_callback_ownership_and_explicit_retry(self):
        self.executable("pi", '''import os, pathlib, sys
root = pathlib.Path(os.environ["TEST_ROOT"])
server = sys.argv[3]
with (root / "launches").open("a") as stream: stream.write(server + "\\n")
print("TTY=" + str(sys.stdin.isatty()), flush=True)
if server == "fail":
    print("fixture login failed", flush=True)
    sys.exit(1)
print("https://example.invalid/approve", flush=True)
callback = sys.stdin.readline()
assert callback.startswith("http://127.0.0.1")
print("Successfully logged in", flush=True)
''')
        _, first = self.call(MCP, "start", "slack-od")
        handle = first["handle"]
        _, running = self.poll(lambda: self.call(MCP, "status", handle), {"running"})
        self.children.append(running["pid"])
        _, duplicate = self.call(MCP, "start", "slack-od", "--retry")
        self.assertEqual(duplicate["handle"], handle)
        self.assertEqual((self.root / "launches").read_text().splitlines(), ["slack-od"])
        callback = "http://127.0.0.1:1234/callback?code=PRIVATE_CALLBACK"
        code, delivered = self.call(MCP, "input", handle, input=callback + "\n")
        self.assertEqual(code, 2)
        self.assertFalse(delivered["verified"])
        code, done = self.poll(lambda: self.call(MCP, "status", handle), {"completed", "failed"})
        self.assertEqual(code, 0, done)
        self.assertIn("TTY=True", done["output_tail"])
        self.assertIn("Successfully logged in", done["output_tail"])
        self.assertNotIn("PRIVATE_CALLBACK", done["output_tail"])
        self.call(MCP, "start", "slack-od")
        self.assertEqual((self.root / "launches").read_text().splitlines(), ["slack-od"])
        _, failed = self.call(MCP, "start", "fail")
        self.poll(lambda: self.call(MCP, "status", failed["handle"]), {"failed"})
        self.call(MCP, "start", "fail")
        self.assertEqual((self.root / "launches").read_text().splitlines().count("fail"), 1)
        self.call(MCP, "start", "fail", "--retry")
        self.poll(lambda: self.call(MCP, "status", failed["handle"]), {"failed"})
        self.assertEqual((self.root / "launches").read_text().splitlines().count("fail"), 2)
        _, invalid = self.call(MCP, "input", handle, input="https://not-loopback.invalid/callback")
        self.assertEqual(invalid["status"], "failed")
        self.assertEqual((self.root / "pi/mcp-login-processes").stat().st_mode & 0o777, 0o700)

    def test_mcp_node_readline_never_echoes_redirect(self):
        fixture = self.bin / "pi"
        fixture.write_text("#!" + shutil.which("node") + '''
const readline = require("node:readline/promises");
console.log("TTY=" + process.stdin.isTTY + ",stderr=" + Boolean(process.stderr.isTTY));
const rl = readline.createInterface({input: process.stdin, output: process.stderr});
rl.question("Paste redirect: ").then(value => {
    rl.close();
    if (!value.startsWith("http://127.0.0.1")) process.exit(1);
    console.log("Signed in to MCP server");
});
''')
        fixture.chmod(0o700)
        _, first = self.call(MCP, "start", "node-readline")
        handle = first["handle"]
        _, running = self.poll(lambda: self.call(MCP, "status", handle), {"running"})
        self.children.append(running["pid"])
        callback = "http://127.0.0.1:1234/callback?code=PRIVATE_NODE_CALLBACK"
        self.call(MCP, "input", handle, input=callback + "\n")
        code, done = self.poll(lambda: self.call(MCP, "status", handle), {"completed", "failed"})
        self.assertEqual(code, 0, done)
        self.assertIn("TTY=true,stderr=false", done["output_tail"])
        self.assertIn("Signed in to MCP server", done["output_tail"])
        self.assertNotIn("PRIVATE_NODE_CALLBACK", done["output_tail"])

    def test_aws_cached_identity_pending_session_reuse_and_fresh_target_check(self):
        (self.root / "config").write_text('''[profile ds]
sso_session = opendoor
sso_account_id = 073545338079
sso_role_name = ps-data-science-opendoor
region = us-east-1
[profile prod]
sso_session = opendoor
sso_account_id = 762233741768
sso_role_name = ps-mwaa-production-ui-opendoor
region = us-east-1
[sso-session opendoor]
sso_start_url = https://opendoor.awsapps.com/start
sso_region = us-east-1
''')
        self.executable("aws", '''import json, os, pathlib, sys, time
root = pathlib.Path(os.environ["TEST_ROOT"])
args = sys.argv[1:]
if args[:2] == ["sso", "login"]:
    with (root / "aws-launches").open("a") as stream: stream.write("login\\n")
    print("Alternatively, open the following URL:", flush=True)
    print("https://device.awsapps.com/start?user_code=ABCD-EFGH", flush=True)
    print("ABCD-EFGH", flush=True)
    while not (root / "approve").exists(): time.sleep(0.05)
    (root / "cached").touch()
    sys.exit(0)
assert args[:2] == ["sts", "get-caller-identity"]
if not (root / "cached").exists():
    print("SSO session has expired", file=sys.stderr)
    sys.exit(1)
profile = args[args.index("--profile") + 1]
account, role = ("762233741768", "ps-mwaa-production-ui-opendoor") if profile == "prod" else ("073545338079", "ps-data-science-opendoor")
if os.environ.get("TEST_WRONG"): account = "000000000000"
print(json.dumps({"Account": account, "Arn": "arn:aws:sts::" + account + ":assumed-role/AWSReservedSSO_" + role + "_123/user"}))
''')
        code, pending = self.call(AWS, "--profile", "ds", "ensure")
        self.assertEqual(code, 2, pending)
        request = pending["request_id"]
        _, other = self.call(AWS, "--profile", "prod", "ensure")
        self.assertEqual(other["request_id"], request)
        self.assertEqual(other["profile"], "ds")
        self.assertEqual((self.root / "aws-launches").read_text().splitlines(), ["login"])
        _, message = self.call(AWS, "--profile", "ds", "message")
        self.assertIn(message["authorization_url"], message["slack_message"]["text"])
        self.assertFalse(message["slack_message"]["unfurl_links"])
        self.call(AWS, "--profile", "ds", "notified", "--request-id", request, "--message-id", "fixture-message")
        _, receipt = self.call(AWS, "--profile", "ds", "message")
        self.assertEqual(receipt["notification"]["message_id"], "fixture-message")
        (self.root / "approve").touch()
        code, done = self.poll(lambda: self.call(AWS, "--profile", "ds", "status"), {"ready", "error"})
        self.assertEqual(code, 0, done)
        code, prod = self.call(AWS, "--profile", "prod", "ensure")
        self.assertEqual(code, 0, prod)
        self.assertEqual(prod["identity"]["Account"], "762233741768")
        self.assertIn("verified_at", prod)
        code, wrong = self.call(AWS, "--profile", "prod", "ensure", env=dict(self.env, TEST_WRONG="1"))
        self.assertEqual(code, 1)
        self.assertEqual(wrong["reason"], "unexpected_identity")
        self.assertEqual((self.root / "aws-launches").read_text().splitlines(), ["login"])


if __name__ == "__main__":
    unittest.main()
