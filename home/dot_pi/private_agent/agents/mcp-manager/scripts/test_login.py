"""Offline Codex ownership regression tests; no live OAuth or MCP calls."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

LOGIN = Path(__file__).with_name("login.py")


class CodexLogin(unittest.TestCase):
    def test_exact_command_distinct_handles_and_existing_owner(self):
        with tempfile.TemporaryDirectory(prefix="mcp-codex-login-test-") as directory:
            root = Path(directory).resolve()
            binary = root / "bin"
            binary.mkdir()
            fixture = "#!" + sys.executable + "\n" + '''import json, os, pathlib, sys, time
root = pathlib.Path(os.environ["TEST_ROOT"])
with (root / "launches").open("a") as stream:
    stream.write(json.dumps([pathlib.Path(sys.argv[0]).name, *sys.argv[1:]]) + "\\n")
print("waiting for approval", flush=True)
while not (root / "approve").exists(): time.sleep(0.02)
print("Successfully logged in", flush=True)
'''
            for name in ("pi", "codex"):
                file = binary / name
                file.write_text(fixture)
                file.chmod(0o700)
            env = dict(os.environ, PATH=str(binary) + os.pathsep + os.environ["PATH"],
                       PI_CODING_AGENT_DIR=str(root / "pi"), CODEX_HOME=str(root / "codex-a"),
                       TEST_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1")
            handles = []
            pids = []

            def call(*args, environment=env):
                result = subprocess.run([sys.executable, str(LOGIN), *args], env=environment,
                                        cwd=root, capture_output=True, text=True, timeout=10)
                return json.loads(result.stdout)

            def wait(handle, terminal):
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    state = call("status", handle)
                    if state["status"] in terminal and state.get("output_tail"):
                        return state
                    time.sleep(0.02)
                self.fail("Fixture did not reach expected state")

            try:
                first = call("start", "slack", "--client", "codex")
                handles.append(first["handle"])
                running = wait(first["handle"], {"running"})
                pids.append(running["pid"])
                duplicate = call("start", "slack", "--client", "codex", "--retry")
                self.assertEqual(duplicate["handle"], first["handle"])
                self.assertEqual(running["command"][1:], ["mcp", "login", "slack"])
                self.assertEqual(running["config"], str(root / "codex-a/config.toml"))
                pi = call("start", "slack")
                handles.append(pi["handle"])
                pids.append(wait(pi["handle"], {"running"})["pid"])
                other = call("start", "slack", "--client", "codex",
                             environment=dict(env, CODEX_HOME=str(root / "codex-b")))
                handles.append(other["handle"])
                pids.append(wait(other["handle"], {"running"})["pid"])
                self.assertEqual(len(set(handles)), 3)
                invalid = call("start", "slack", "--client", "codex", "--local")
                self.assertEqual(invalid["status"], "failed")
                launches = [json.loads(line) for line in (root / "launches").read_text().splitlines()]
                self.assertEqual(launches.count(["codex", "mcp", "login", "slack"]), 2)
                self.assertIn(["pi", "mcp", "login", "slack", "--timeout", "300"], launches)
                (root / "approve").touch()
                for handle in handles:
                    done = wait(handle, {"completed", "failed"})
                    self.assertEqual(done["status"], "completed")
                    self.assertEqual(done["exit_code"], 0)
                call("start", "slack", "--client", "codex")
                self.assertEqual(len((root / "launches").read_text().splitlines()), 3)
                # A scoped routine re-auth after a terminal attempt needs no new
                # conversational-approval flag; live-owner retries above still dedupe.
                for client, original in (("codex", first), ("pi", pi)):
                    renewed = call("start", "slack", "--client", client, "--retry")
                    self.assertEqual(renewed["handle"], original["handle"])
                    self.assertEqual(wait(renewed["handle"], {"completed", "failed"})["exit_code"], 0)
                self.assertEqual(len((root / "launches").read_text().splitlines()), 5)
            finally:
                (root / "approve").touch()
                for pid in pids:
                    try:
                        os.killpg(pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                time.sleep(0.1)


if __name__ == "__main__":
    unittest.main()
