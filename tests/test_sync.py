#!/usr/bin/env python3
"""Sync safety tests using temporary local Git repositories; no GitHub calls."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dotfiles-sync-tests-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        home = self.base / 'home'
        home.mkdir()
        self.env = dict(os.environ, HOME=str(home), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME='Sync Test',
                        GIT_AUTHOR_EMAIL='sync@example.invalid', GIT_COMMITTER_NAME='Sync Test',
                        GIT_COMMITTER_EMAIL='sync@example.invalid')
        self.remote = self.base / 'origin.git'
        self.writer = self.base / 'writer'
        self.reader = self.base / 'reader'
        self.git(self.base, 'init', '--bare', '--initial-branch=main', str(self.remote))
        self.git(self.base, 'clone', str(self.remote), str(self.writer))
        (self.writer / 'shared').mkdir()
        (self.writer / 'shared/AGENTS.md').write_text('original\n')
        (self.writer / 'scripts').mkdir()
        shutil.copy2(ROOT / 'scripts/sync', self.writer / 'scripts/sync')
        wrapper = self.writer / 'scripts/chezmoi'
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/chezmoi.log"\n')
        wrapper.chmod(0o755)
        self.publish('initial')
        self.git(self.base, 'clone', str(self.remote), str(self.reader))

    def git(self, cwd, *args):
        result = subprocess.run(['git', *args], cwd=cwd, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def publish(self, message):
        self.git(self.writer, 'add', '.')
        self.git(self.writer, 'commit', '-m', message)
        self.git(self.writer, 'push', 'origin', 'main')

    def sync(self, *args):
        return subprocess.run([str(self.reader / 'scripts/sync'), *args], cwd=self.reader,
                              env=self.env, text=True, capture_output=True)

    def test_fast_forward_updates_tracked_instructions_without_apply(self):
        (self.writer / 'shared/AGENTS.md').write_text('remote edit\n')
        self.publish('remote edit')
        result = self.sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'remote edit\n')
        self.assertEqual((Path(self.env['HOME']) / 'chezmoi.log').read_text(), 'diff\n')

    def test_dirty_edits_are_not_stashed_or_overwritten(self):
        (self.reader / 'shared/AGENTS.md').write_text('uncommitted local edit\n')
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        result = self.sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Local edits exist', result.stderr)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'uncommitted local edit\n')
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), before)
        self.assertFalse((Path(self.env['HOME']) / 'chezmoi.log').exists())

    def test_divergent_commits_require_explicit_resolution(self):
        (self.reader / 'shared/AGENTS.md').write_text('committed local edit\n')
        self.git(self.reader, 'add', '.')
        self.git(self.reader, 'commit', '-m', 'local edit')
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        (self.writer / 'shared/AGENTS.md').write_text('remote edit\n')
        self.publish('remote edit')
        result = self.sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), before)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'committed local edit\n')
        self.assertFalse(self.git(self.reader, 'status', '--porcelain'))

    def test_apply_requires_explicit_option_and_is_interactive(self):
        result = self.sync('--apply')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((Path(self.env['HOME']) / 'chezmoi.log').read_text(),
                         'diff\napply --interactive\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
