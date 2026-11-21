"""Offline instruction-contract tests; no model, OAuth, network, or Slack calls.

These guard the persisted conversational policy, not model compliance or an OS
permission boundary. Process ownership/command execution have separate tests.
"""
import csv
from io import StringIO
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]
MANAGER = ROOT / "agents/mcp-manager.md"
ROUTER = ROOT / "skills/mcp-agent-auth/SKILL.md"
CATALOG = ROOT / "agents/mcp-manager/mcps.yaml"
BROWSER = ROOT / "agents/mcp-manager/references/browser-auth.md"
ENDPOINT = "https://opendoor.runlayer.com/api/v1/proxy/5ab76c8d-596c-4b52-8f37-01d5965ac942/mcp"


def normalized(text):
    return " ".join(text.split())


def policy(file):
    text = file.read_text()
    return normalized(text.split("## Default routine-authentication permission\n", 1)[1].split("\n## ", 1)[0])


class RoutineAuthPolicy(unittest.TestCase):
    def test_manager_and_parent_share_scoped_default_permission(self):
        for file in (MANAGER, ROUTER):
            with self.subTest(file=str(file)):
                text = policy(file)
                for phrase in ("user-authorized MCP task", "login/re-authentication", "already-configured",
                               "appropriate Pi or Codex client", "configured companion", "conversational approval"):
                    self.assertIn(phrase, text)
                self.assertRegex(text, r"never (?:executed by the parent|executed by the parent\.)")
                for exclusion in ("unrelated servers", "installation/enabling", "arbitrary config changes",
                                  "expanded access scopes", "credential deletion/logout", "Slack writes"):
                    self.assertIn(exclusion, text)
                for restriction in ("install-only", "no-login", "verification-only", "client restrictions"):
                    self.assertIn(restriction, text)
                self.assertIn("Required provider/browser consent must still be honored", text)

    def test_parent_forwards_permission_on_start_and_resume_not_parent_auth(self):
        text = normalized(ROUTER.read_text())
        self.assertIn("Include this scoped permission in every `start` and `resume` task", text)
        self.assertIn("outside the unchanged verbatim user request", text)
        self.assertIn("saved agent prompts predate this rule", text)
        self.assertIn("resume the same handle with the rule rather than asking the user again", text)
        self.assertIn("do not re-ask for default routine permission", text)
        self.assertIn("do not fall back", text)
        self.assertIn("or execute auth in the parent", text)

    def test_slack_exact_codex_policy_and_separate_pi_companion(self):
        text = CATALOG.read_text()
        slack = re.search(r"^  slack:\n(.*?)(?=^  [\w-]+:|\Z)", text, re.M | re.S).group(1)
        self.assertIn("      name: codex", slack)
        self.assertIn("      url: " + ENDPOINT, slack)
        commands = []
        for line in slack.splitlines():
            match = re.fullmatch(r"\s*- \[(.*)\]", line)
            if match:
                commands.append(next(csv.reader(StringIO(match.group(1)), quotechar="'", skipinitialspace=True)))
        self.assertEqual(commands, [["codex", "mcp", "add", "slack", "--url", ENDPOINT],
                                    ["codex", "mcp", "login", "slack"]])
        compact = normalized(slack)
        self.assertIn("routine Pi login/re-authentication has default permission", compact)
        self.assertIn("pi mcp login slack-od --timeout 300", compact)
        self.assertIn("independent credential stores", compact)
        self.assertIn("process logins sequentially and reuse each pending owner", compact)
        self.assertIn("Never send a Slack test message", compact)
        self.assertNotIn("do not start a second client login without authorization", compact)

    def test_consent_ownership_read_only_verification_and_install_only_stay_required(self):
        manager = normalized(MANAGER.read_text())
        browser = normalized(BROWSER.read_text())
        for phrase in ("Reuse working sessions first", "preserve the same pending login owner",
                       "does not bypass provider consent or OS controls",
                       "Verify authenticated read-only tool access after login",
                       "In **install-only** mode, stop after registration checks; do not start login",
                       "Do not log out, delete caches", "never copy Codex credentials"):
            self.assertIn(phrase, manager)
        self.assertNotIn("A companion endpoint correction does not authorize another login", manager)
        self.assertIn("Required provider/browser consent must still be honored", browser)
        self.assertIn("never launch a duplicate login while its owner is alive", browser)
        self.assertIn("Never retry a saved login merely because the current MCP connection is stale", browser)


if __name__ == "__main__":
    unittest.main()
