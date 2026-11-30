#!/usr/bin/env python3
"""Offline integration tests. All chezmoi destinations, HOME, and state are temporary."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHEZMOI = os.environ.get('CHEZMOI', 'chezmoi')


class Machine:
    def __init__(self, base, profile, changes=None, source=ROOT):
        self.base = base
        self.source = source
        self.home = base / 'home'
        self.home.mkdir(parents=True)
        # Ubuntu's system Bash startup otherwise prints a sudo hint in temporary homes.
        (self.home / '.hushlogin').touch()
        self.config = base / 'config/chezmoi.toml'
        self.config.parent.mkdir()
        self.env = dict(os.environ, HOME=str(self.home),
                        XDG_CONFIG_HOME=str(base / 'config'),
                        XDG_DATA_HOME=str(base / 'data'),
                        XDG_CACHE_HOME=str(base / 'cache'),
                        XDG_STATE_HOME=str(base / 'state'))
        self.override = {'chezmoi': {'homeDir': str(self.home),
                                    'os': 'darwin' if profile == 'mac' else 'linux'}}
        self.run('init', '--promptDefaults', '--promptChoice', f'Machine profile={profile}')
        self.data = tomllib.loads(self.config.read_text())['data']
        assert self.data['profile'] == profile, self.data
        if changes:
            source = self.config.read_text()
            for key, value in changes.items():
                old = f'{key} = {json.dumps(self.data[key])}'
                new = f'{key} = {json.dumps(value)}'
                assert old in source, old
                source = source.replace(old, new, 1)
            self.config.write_text(source)
            self.data = tomllib.loads(source)['data']

    def run(self, *args):
        command = [CHEZMOI, '--source', str(self.source), '--destination', str(self.home),
                   '--config', str(self.config), '--cache', str(self.base / 'cache/chezmoi'),
                   '--persistent-state', str(self.base / 'state.boltdb'), '--no-tty',
                   '--override-data', json.dumps(self.override), *args]
        result = subprocess.run(command, env=self.env, text=True, capture_output=True)
        if result.returncode:
            raise AssertionError(f'{command!r}\n{result.stdout}\n{result.stderr}')
        return result.stdout

    def apply(self):
        self.run('apply', '--force')
        assert not self.run('status').strip(), 'Apply is not idempotent'


class DotfilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='dotfiles-tests-')
        cls.base = Path(cls.temp.name)
        cls.machines = {}
        for profile in ['mac', 'rdi']:
            machine = Machine(cls.base / profile, profile)
            for path in ['.codex/auth.json', '.pi/agent/mcp-auth.json']:
                target = machine.home / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('unmanaged-state-sentinel\n')
            (machine.home / '.bashrc.local').write_text('export DOTFILES_LOCAL_LOADED=yes\n')
            if profile == 'mac':
                (machine.home / '.bashrc').write_text('unmanaged-mac-shell\n')
            (machine.home / '.codex/config.toml').write_text('# machine-local Codex configuration\n')
            (machine.home / '.pi/agent/models.json').write_text('{"providers": {}}\n')
            machine.apply()
            cls.machines[profile] = machine

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_profile_defaults_and_local_state(self):
        for profile, machine in self.machines.items():
            with self.subTest(profile=profile):
                self.assertEqual(tomllib.loads(machine.config.read_text())['sourceDir'], str(ROOT))
                self.assertTrue(machine.data['manageCodex'])
                self.assertTrue(machine.data['manageAgentInstructions'])
                self.assertFalse(machine.data['manageCodexConfig'])
                self.assertEqual(machine.data['manageBash'], profile == 'rdi')
                self.assertFalse(machine.data['managePiModels'])
                self.assertFalse(machine.data['enableHindsight'])
                for name in ['.codex/auth.json', '.pi/agent/mcp-auth.json']:
                    self.assertEqual((machine.home / name).read_text(), 'unmanaged-state-sentinel\n')
                settings = json.loads((machine.home / '.pi/agent/settings.json').read_text())
                self.assertEqual(settings['extensions'], [])
                self.assertEqual(settings['defaultThinkingLevel'], 'xhigh')
                self.assertNotIn('defaultProvider', settings)
                self.assertNotIn('defaultModel', settings)
                self.assertEqual((machine.home / '.codex/config.toml').read_text(), '# machine-local Codex configuration\n')
                self.assertEqual((machine.home / '.pi/agent/models.json').read_text(), '{"providers": {}}\n')
                self.assertFalse((machine.home / '.codex/rules/default.rules').exists())
                helper = machine.home / '.local/bin/aws-agent-auth'
                self.assertTrue(helper.is_symlink())
                self.assertTrue(helper.resolve().is_file())
                self.assertTrue(os.access(helper, os.X_OK))
                self.assertEqual(helper.resolve(), ROOT / 'shared/aws-agent-auth.py')
        mac = self.machines['mac']
        self.assertEqual((mac.home / '.bashrc').read_text(), 'unmanaged-mac-shell\n')
        self.assertTrue((mac.home / '.local/bin/databricks-agent-auth').is_symlink())

    def test_codex_import_integrity(self):
        machine = Machine(self.base / 'full-codex-import', 'rdi', {'manageCodexConfig': True})
        machine.apply()
        manifest = json.loads((ROOT / 'imports/codex-config/backup-manifest.json').read_text())
        originals = {
            '.codex/agents/aws-auth.toml': 'aws-auth.toml',
            '.codex/agents/databricks-auth.toml': 'databricks-auth.toml',
        }
        verified = 0
        for entry in manifest['files']:
            if entry['path'] in ['.codex/config.toml', '.codex/rules/default.rules', '.codex/AGENTS.md']:
                continue
            target = (ROOT / 'imports/codex-config/original' / originals[entry['path']]
                      if entry['path'] in originals else machine.home / entry['path'])
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), entry['sha256'], entry['path'])
            verified += 1
        self.assertEqual(verified, 568)
        original = ROOT / 'imports/codex-config/original/AGENTS.md'
        expected = next(e['sha256'] for e in manifest['files'] if e['path'] == '.codex/AGENTS.md')
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), expected)
        config_path = machine.home / '.codex/config.toml'
        config = tomllib.loads(config_path.read_text())
        self.assertNotIn('projects', config)
        self.assertNotIn('hooks', config)
        self.assertEqual(config['approval_policy'], 'on-request')
        marketplace = Path(config['marketplaces']['openai-bundled']['source'])
        self.assertTrue((marketplace / '.agents/plugins/marketplace.json').is_file())
        self.assertEqual(stat.S_IMODE(config_path.stat().st_mode), 0o600)
        self.assertNotIn('/home/ubuntu', config_path.read_text())

    def test_pi_import_integrity(self):
        machine = self.machines['mac']
        manifest = json.loads((ROOT / 'imports/pi-mac/manifest.json').read_text())
        for entry in manifest['files']:
            if not entry['path'].startswith('.pi/agent/') or '/hindsight-test/' in entry['path']:
                continue
            if entry['path'] in ['.pi/agent/settings.json', '.pi/agent/models.json']:
                continue
            originals = {
                '.pi/agent/AGENTS.md': 'AGENTS.md',
                '.pi/agent/agents/aws-auth.md': 'aws-auth.md',
                '.pi/agent/extensions/auth-subagents/README.md': 'auth-subagents-README.md',
            }
            target = (ROOT / 'imports/pi-mac/original' / originals[entry['path']]
                      if entry['path'] in originals else machine.home / entry['path'])
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), entry['sha256'], entry['path'])
        self.assertEqual(stat.S_IMODE((machine.home / '.pi/agent/settings.json').stat().st_mode), 0o600)

    def test_scoped_wrapper_leaves_legacy_chezmoi_untouched(self):
        machine = Machine(self.base / 'scoped-wrapper', 'mac')
        legacy = self.base / 'legacy-workstation'
        legacy.mkdir()
        (legacy / 'sentinel').write_text('legacy source\n')
        default = machine.base / 'config/chezmoi/chezmoi.toml'
        default.parent.mkdir()
        default.write_text(f'sourceDir = {json.dumps(str(legacy))}\n')
        before = default.read_bytes()
        result = subprocess.run([str(ROOT / 'scripts/chezmoi'), '--no-tty',
                                 '--override-data', json.dumps(machine.override),
                                 'init', '--promptDefaults'], env=dict(machine.env, CHEZMOI=CHEZMOI),
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        scoped = machine.base / 'config/dotfiles/chezmoi.toml'
        self.assertEqual(tomllib.loads(scoped.read_text())['sourceDir'], str(ROOT))
        self.assertEqual(default.read_bytes(), before)
        self.assertEqual((legacy / 'sentinel').read_text(), 'legacy source\n')
        self.assertTrue((machine.base / 'state/dotfiles/chezmoi.boltdb').exists())

    def test_shared_instructions_and_common_defaults(self):
        for machine in self.machines.values():
            for name in ['.agents/AGENTS.md', '.codex/AGENTS.md', '.pi/agent/AGENTS.md', '.claude/CLAUDE.md']:
                target = machine.home / name
                self.assertTrue(target.is_symlink(), name)
                self.assertEqual(target.resolve(), ROOT / 'shared/AGENTS.md')
        mac, rdi = (self.machines[p] for p in ['mac', 'rdi'])
        differences = {k for k in mac.data if mac.data[k] != rdi.data[k]}
        self.assertEqual(differences, {'profile', 'codeRoot', 'manageBash', 'hindsightPluginPath'})

    def test_installed_auth_agents_use_shared_delivery_policy(self):
        installed = self.machines['rdi'].home
        policy = (installed / '.agents/AGENTS.md').read_text()
        _, heading, remainder = policy.partition('## Authentication requests\n')
        self.assertTrue(heading)
        delivery = ' '.join(remainder.split('\n## ', 1)[0].split()).lower()
        self.assertIn('active private conversation by default', delivery)
        self.assertRegex(delivery, r'slack[^.]*only when explicitly requested for that authentication attempt')
        self.assertIn('do not reconnect slack for auth delivery or poll slack for auth replies '
                      'unless slack was explicitly requested for that attempt', delivery)
        for name in ('.codex/agents/aws-auth.toml', '.codex/agents/databricks-auth.toml',
                     '.pi/agent/agents/aws-auth.md'):
            with self.subTest(agent=name):
                instructions = (installed / name).read_text()
                if name.endswith('.toml'):
                    instructions = tomllib.loads(instructions)['developer_instructions']
                self.assertIn('**Authentication requests** policy in ~/.agents/AGENTS.md', instructions)
                self.assertNotIn('slack', instructions.lower())

    def test_pi_aws_returns_pending_approval_to_parent(self):
        definition = self.machines['rdi'].home / '.pi/agent/agents/aws-auth.md'
        handoff = definition.read_text().partition('## Pending ownership and return contract\n\n')[2]
        pending = handoff.split('\n\n', 1)[0]
        self.assertRegex(pending, r'end this turn[^.]*authentication_required report')
        for field in ('request_id', 'authorization_url', 'user_code'):
            self.assertIn(field, pending)
        self.assertIn('resume the same auth_subagent handle', pending)

    def test_editing_any_alias_updates_one_tracked_file(self):
        source = self.base / 'isolated-source'
        source.mkdir()
        for name in ['home', 'shared']:
            shutil.copytree(ROOT / name, source / name)
        shutil.copy2(ROOT / '.chezmoiroot', source / '.chezmoiroot')
        machine = Machine(self.base / 'editable-aliases', 'mac', source=source)
        machine.apply()
        (machine.home / '.codex/AGENTS.md').write_text('isolated shared edit\n')
        for name in ['.agents/AGENTS.md', '.pi/agent/AGENTS.md', '.claude/CLAUDE.md']:
            self.assertEqual((machine.home / name).read_text(), 'isolated shared edit\n')
        self.assertEqual((source / 'shared/AGENTS.md').read_text(), 'isolated shared edit\n')
        self.assertNotEqual((ROOT / 'shared/AGENTS.md').read_text(), 'isolated shared edit\n')

    def test_bash_paths_and_local_hook(self):
        machine = self.machines['rdi']
        for name in ['.bashrc', '.bash_aliases']:
            subprocess.run(['bash', '-n', str(machine.home / name)], check=True)
        result = subprocess.run(['bash', '--noprofile', '--rcfile', str(machine.home / '.bashrc'),
                                 '-ic', 'dcode; printf "%s\\n" "$DOTFILES_LOCAL_LOADED"'],
                                env=dict(machine.env, PATH='/usr/bin:/bin', TERM='dumb'),
                                text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout.splitlines(), [machine.data['codeRoot'], 'yes'])

    def test_opt_outs_opt_ins_and_quoted_paths(self):
        code_root = str(self.base / 'checkout with spaces' / "quote'and$dollar")
        machine = Machine(self.base / 'custom', 'rdi', {
            'codeRoot': code_root, 'manageCodexPlugins': False,
            'manageCodexConfig': True, 'manageCodexRules': True,
            'managePiModels': True, 'enableHindsight': True,
            'piDefaultProvider': 'od-ai', 'piDefaultModel': 'user-selected-model'})
        # Reinitialization must preserve explicitly false values.
        machine.run('init', '--promptDefaults')
        self.assertFalse(tomllib.loads(machine.config.read_text())['data']['manageCodexPlugins'])
        machine.apply()
        self.assertFalse((machine.home / '.codex/plugins').exists())
        self.assertFalse((machine.home / '.codex/.tmp').exists())
        config = tomllib.loads((machine.home / '.codex/config.toml').read_text())
        self.assertNotIn('marketplaces', config)
        rules = (machine.home / '.codex/rules/default.rules').read_text()
        self.assertIn(json.dumps(str(machine.home)), rules)
        self.assertNotIn('/home/ubuntu', rules)
        settings = json.loads((machine.home / '.pi/agent/settings.json').read_text())
        self.assertEqual(settings['extensions'], [machine.data['hindsightPluginPath']])
        self.assertEqual(settings['defaultProvider'], 'od-ai')
        self.assertEqual(settings['defaultModel'], 'user-selected-model')
        actual = json.loads((machine.home / '.pi/agent/models.json').read_text())
        original = json.loads((ROOT / 'imports/pi-mac/original/models.json').read_text())
        self.assertEqual(actual, original)
        result = subprocess.run(['bash', '--noprofile', '--rcfile', str(machine.home / '.bashrc'), '-ic', 'dcode'],
                                env=dict(machine.env, PATH='/usr/bin:/bin', TERM='dumb'),
                                text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout.strip(), code_root)

    def test_pi_only_adoption_preserves_existing_clients(self):
        machine = Machine(self.base / 'pi-only', 'rdi', {
            'manageBash': False, 'manageCodex': False,
            'manageAwsAgentAuth': False, 'managePiModels': False})
        machine.run('init', '--promptDefaults')
        self.assertFalse(tomllib.loads(machine.config.read_text())['data']['manageAwsAgentAuth'])
        codex_helper = machine.home / '.codex/skills/aws-agent-auth/scripts/aws-agent-auth.py'
        codex_helper.parent.mkdir(parents=True)
        codex_helper.write_text('# existing Codex helper\n')
        codex_config = machine.home / '.codex/config.toml'
        codex_config.write_text('# existing Codex configuration\n')
        bashrc = machine.home / '.bashrc'
        bashrc.write_text('# existing Bash configuration\n')
        helper = machine.home / '.local/bin/aws-agent-auth'
        helper.parent.mkdir(parents=True)
        helper.parent.chmod(0o775)
        helper.parent.parent.chmod(0o775)
        helper.symlink_to(codex_helper)
        machine.apply()
        self.assertEqual(helper.readlink(), codex_helper)
        self.assertEqual(stat.S_IMODE(helper.parent.stat().st_mode), 0o775)
        self.assertEqual(stat.S_IMODE(helper.parent.parent.stat().st_mode), 0o775)
        self.assertEqual(codex_helper.read_text(), '# existing Codex helper\n')
        self.assertEqual(codex_config.read_text(), '# existing Codex configuration\n')
        self.assertEqual(bashrc.read_text(), '# existing Bash configuration\n')
        self.assertNotIn('.local/bin/aws-agent-auth', machine.run('managed'))
        self.assertTrue((machine.home / '.pi/agent/extensions/auth-subagents/index.ts').is_file())
        self.assertFalse((machine.home / '.pi/agent/models.json').exists())

    def test_legacy_config_keeps_shared_helper_default(self):
        machine = Machine(self.base / 'legacy-config', 'rdi')
        machine.config.write_text(machine.config.read_text().replace('manageAwsAgentAuth = true\n', '', 1))
        machine.apply()
        helper = machine.home / '.local/bin/aws-agent-auth'
        self.assertEqual(helper.resolve(), ROOT / 'shared/aws-agent-auth.py')

    def test_disable_everything(self):
        machine = Machine(self.base / 'disabled', 'mac', {
            'manageBash': False, 'manageCodex': False, 'managePi': False,
            'manageAgentInstructions': False})
        machine.apply()
        self.assertFalse((machine.home / '.codex').exists())
        self.assertFalse((machine.home / '.pi').exists())
        self.assertFalse((machine.home / '.local/bin/aws-agent-auth').exists())


if __name__ == '__main__':
    if not shutil.which(CHEZMOI):
        raise SystemExit('chezmoi is required (or set CHEZMOI=/path/to/chezmoi)')
    unittest.main(verbosity=2)
