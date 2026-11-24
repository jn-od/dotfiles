#!/usr/bin/env python3
"""Exercise whichever Pi is installed; no version gate, login, or network calls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_dotfiles import Machine

PI = shutil.which(os.environ.get('PI_BINARY', 'pi'))


@unittest.skipUnless(PI, 'Pi is not installed on this test runner')
class PiRuntimeTest(unittest.TestCase):
    def test_installed_pi_and_imported_suites(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-pi-runtime-') as directory:
            machine = Machine(Path(directory) / 'machine', 'rdi', {
                'manageBash': False, 'manageCodex': False, 'manageAwsAgentAuth': False})
            machine.apply()
            agent = machine.home / '.pi/agent'
            # Do not inherit provider keys or absolute credential/config paths.
            allowed = {'PATH', 'HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                       'XDG_STATE_HOME', 'TMPDIR', 'LANG', 'LC_ALL', 'SYSTEMROOT'}
            env = {k: v for k, v in machine.env.items() if k in allowed}
            env.update(PI_OFFLINE='1', PI_CODING_AGENT_DIR=str(agent),
                       PYTHONDONTWRITEBYTECODE='1', AWS_EC2_METADATA_DISABLED='true')
            print(subprocess.check_output([PI, '--version'], env=env, text=True).strip(), flush=True)
            commands = [{'id': name, 'type': name} for name in
                        ['get_state', 'get_commands', 'get_available_models']]
            result = subprocess.run([
                PI, '--mode', 'rpc', '--no-session', '--offline', '--no-mcp', '--no-approve',
                '--tools', 'read,bash,edit,write,auth_subagent,rdi_subagent'],
                input=''.join(json.dumps(c) + '\n' for c in commands), env=env, cwd=machine.home,
                text=True, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            diagnostics = result.stderr.strip().splitlines()
            # Current Pi can warn about the intentionally unauthenticated test HOME.
            expected_warning = 'Warning: No models available. Use /login to log into a provider via OAuth or API key. See:'
            if (len(diagnostics) == 3 and diagnostics[0] == expected_warning
                    and diagnostics[1].strip().endswith('/docs/providers.md')
                    and diagnostics[2].strip().endswith('/docs/models.md')):
                diagnostics = []
            self.assertFalse(diagnostics, result.stderr)
            records = [json.loads(line) for line in result.stdout.split('\n') if line.strip()]
            responses = {r['id']: r for r in records if r.get('type') == 'response' and 'id' in r}
            for command in commands:
                self.assertTrue(responses.get(command['id'], {}).get('success'), records)
            names = {c['name'] for c in responses['get_commands']['data']['commands']}
            self.assertTrue({'skill:aws-agent-auth', 'skill:mcp-agent-auth', 'skill:rdi-manager'} <= names)
            # Ambient-capable providers may advertise models without a login.
            # Discovery is not evidence of authenticated access; no prompt is sent.
            self.assertIsInstance(responses['get_available_models']['data']['models'], list)
            auth = agent / 'auth.json'
            if auth.exists():
                self.assertFalse(json.loads(auth.read_text()))
            suites = [
                ['node', '--test', str(agent / 'extensions/auth-subagents/tests/runtime.test.mjs')],
                ['node', '--test', str(agent / 'extensions/rdi-manager/tests/runtime.test.mjs')],
                ['python3', str(agent / 'extensions/auth-subagents/tests/helpers_test.py')],
                ['python3', str(agent / 'agents/mcp-manager/scripts/test_login.py')],
                ['python3', str(agent / 'agents/mcp-manager/scripts/test_policy.py')],
                ['python3', str(agent / 'agents/rdi-manager/tests/control_test.py')],
            ]
            for command in suites:
                with self.subTest(suite=command[-1]):
                    result = subprocess.run(command, env=env, cwd=machine.home,
                                            text=True, capture_output=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
