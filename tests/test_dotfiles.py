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
    def __init__(self, base, profile, changes=None):
        self.base = base
        self.home = base / 'home'
        self.home.mkdir(parents=True)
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
        command = [CHEZMOI, '--source', str(ROOT), '--destination', str(self.home),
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
                (machine.home / '.codex/config.toml').write_text('# unmanaged Mac Codex\n')
            machine.apply()
            cls.machines[profile] = machine

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_profile_defaults_and_local_state(self):
        for profile, machine in self.machines.items():
            with self.subTest(profile=profile):
                self.assertEqual(machine.data['manageCodex'], profile == 'rdi')
                self.assertEqual(machine.data['manageBash'], profile == 'rdi')
                self.assertEqual(machine.data['managePiModels'], profile == 'mac')
                self.assertFalse(machine.data['enableHindsight'])
                for name in ['.codex/auth.json', '.pi/agent/mcp-auth.json']:
                    self.assertEqual((machine.home / name).read_text(), 'unmanaged-state-sentinel\n')
                settings = json.loads((machine.home / '.pi/agent/settings.json').read_text())
                self.assertEqual(settings['extensions'], [])
                self.assertEqual(settings['defaultThinkingLevel'], 'xhigh')
                self.assertEqual('defaultProvider' in settings, profile == 'mac')
                self.assertFalse((machine.home / '.codex/rules/default.rules').exists())
                helper = machine.home / '.local/bin/aws-agent-auth'
                self.assertTrue(helper.is_symlink())
                self.assertTrue(helper.resolve().is_file())
                self.assertTrue(os.access(helper, os.X_OK))
                expected = '.codex' if profile == 'rdi' else '.pi/agent'
                self.assertEqual(helper.resolve(), (machine.home / expected / 'skills/aws-agent-auth/scripts/aws-agent-auth.py').resolve())
        mac = self.machines['mac']
        self.assertEqual((mac.home / '.bashrc').read_text(), 'unmanaged-mac-shell\n')
        self.assertEqual((mac.home / '.codex/config.toml').read_text(), '# unmanaged Mac Codex\n')
        self.assertFalse((mac.home / '.local/bin/databricks-agent-auth').exists())
        self.assertFalse((self.machines['rdi'].home / '.pi/agent/models.json').exists())

    def test_codex_import_integrity(self):
        machine = self.machines['rdi']
        manifest = json.loads((ROOT / 'imports/codex-config/backup-manifest.json').read_text())
        verified = 0
        for entry in manifest['files']:
            if entry['path'] in ['.codex/config.toml', '.codex/rules/default.rules']:
                continue
            target = machine.home / entry['path']
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), entry['sha256'], entry['path'])
            verified += 1
        self.assertEqual(verified, 569)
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
            target = machine.home / entry['path']
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), entry['sha256'], entry['path'])
        actual = json.loads((machine.home / '.pi/agent/models.json').read_text())
        original = json.loads((ROOT / 'imports/pi-mac/original/models.json').read_text())
        self.assertEqual(actual, original)
        self.assertTrue(actual['providers']['od-ai']['apiKey'].startswith('!'))
        self.assertEqual(stat.S_IMODE((machine.home / '.pi/agent/settings.json').stat().st_mode), 0o600)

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
            'manageCodexRules': True, 'managePiModels': True, 'enableHindsight': True})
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
        result = subprocess.run(['bash', '--noprofile', '--rcfile', str(machine.home / '.bashrc'), '-ic', 'dcode'],
                                env=dict(machine.env, PATH='/usr/bin:/bin', TERM='dumb'),
                                text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout.strip(), code_root)

    def test_disable_everything(self):
        machine = Machine(self.base / 'disabled', 'mac', {
            'manageBash': False, 'manageCodex': False, 'managePi': False})
        machine.apply()
        self.assertFalse((machine.home / '.codex').exists())
        self.assertFalse((machine.home / '.pi').exists())
        self.assertFalse((machine.home / '.local/bin/aws-agent-auth').exists())


if __name__ == '__main__':
    if not shutil.which(CHEZMOI):
        raise SystemExit('chezmoi is required (or set CHEZMOI=/path/to/chezmoi)')
    unittest.main(verbosity=2)
