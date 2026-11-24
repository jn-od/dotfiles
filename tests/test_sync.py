#!/usr/bin/env python3
"""Pre-pull safety tests using local temporary Git repositories, not GitHub."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from note_fixtures import note_text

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
                        GIT_COMMITTER_EMAIL='sync@example.invalid', PYTHONDONTWRITEBYTECODE='1',
                        XDG_CONFIG_HOME=str(self.base / 'config'), XDG_DATA_HOME=str(self.base / 'data'),
                        XDG_CACHE_HOME=str(self.base / 'cache'), XDG_STATE_HOME=str(self.base / 'state'))
        self.remote = self.base / 'origin.git'
        self.writer = self.base / 'writer'
        self.reader = self.base / 'reader'
        self.git(self.base, 'init', '--bare', '--initial-branch=main', str(self.remote))
        self.git(self.base, 'clone', str(self.remote), str(self.writer))
        (self.writer / 'shared').mkdir()
        (self.writer / 'shared/AGENTS.md').write_text('original\n')
        (self.writer / 'scripts').mkdir()
        for name in ['sync', 'check_change_notes.py']:
            shutil.copy2(ROOT / 'scripts' / name, self.writer / 'scripts' / name)
        wrapper = self.writer / 'scripts/chezmoi'
        wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/chezmoi.log"\n')
        wrapper.chmod(0o755)
        self.add_note('initial')
        self.publish('initial')
        self.git(self.base, 'clone', str(self.remote), str(self.reader))

    def git(self, cwd, *args):
        result = subprocess.run(['git', *args], cwd=cwd, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def add_note(self, topic, **fields):
        folder = self.writer / 'changes'
        folder.mkdir(exist_ok=True)
        (folder / f'2026-11-24-{topic}.md').write_text(note_text(**fields))

    def publish(self, message):
        self.git(self.writer, 'add', '.')
        self.git(self.writer, 'commit', '-m', message)
        self.git(self.writer, 'push', 'origin', 'main')
        return self.git(self.writer, 'rev-parse', 'HEAD')

    def incoming(self, topic='remote-change', **fields):
        (self.writer / 'shared/AGENTS.md').write_text(f'{topic}\n')
        self.add_note(topic, **fields)
        return self.publish(topic)

    def sync(self, *args):
        return subprocess.run([str(self.reader / 'scripts/sync'), *args], cwd=self.reader,
                              env=self.env, text=True, capture_output=True)

    def assert_original(self, before):
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), before)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'original\n')
        self.assertFalse((Path(self.env['HOME']) / 'chezmoi.log').exists())

    def test_preview_shows_machine_notes_without_updating_checkout(self):
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        target = self.incoming()
        result = self.sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(target, result.stdout)
        self.assertIn('Review receiver BEFORE pulling', result.stdout)
        self.assertIn('Preview only', result.stdout)
        self.assert_original(before)

    def test_exact_reviewed_revision_fast_forwards_without_apply(self):
        target = self.incoming()
        result = self.sync('--pull', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), target)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'remote-change\n')
        self.assertLess(result.stdout.index('Review receiver BEFORE pulling'), result.stdout.index('Checkout updated'))
        self.assertEqual((Path(self.env['HOME']) / 'chezmoi.log').read_text(), 'diff\n')

    def test_stale_reviewed_revision_does_not_pull_newer_changes(self):
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        reviewed = self.incoming()
        self.incoming('newer-change')
        result = self.sync('--pull', reviewed)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Reviewed SHA does not match', result.stderr)
        self.assert_original(before)

    def test_missing_new_note_blocks_even_an_explicit_pull(self):
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        (self.writer / 'shared/AGENTS.md').write_text('undocumented change\n')
        target = self.publish('no new note')
        result = self.sync('--pull', target)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('NEW dated machine note', result.stderr)
        self.assert_original(before)

    def test_invalid_incoming_note_is_not_accepted(self):
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        target = self.incoming(Risk='unknown')
        result = self.sync('--pull', target)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('invalid Risk', result.stderr)
        self.assert_original(before)

    def test_dirty_edits_are_not_stashed_or_overwritten(self):
        (self.reader / 'shared/AGENTS.md').write_text('uncommitted local edit\n')
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        result = self.sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Local edits exist', result.stderr)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'uncommitted local edit\n')
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), before)

    def test_divergent_commits_require_explicit_resolution(self):
        (self.reader / 'shared/AGENTS.md').write_text('committed local edit\n')
        self.git(self.reader, 'add', '.')
        self.git(self.reader, 'commit', '-m', 'local edit')
        before = self.git(self.reader, 'rev-parse', 'HEAD')
        self.incoming()
        result = self.sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('cannot fast-forward', result.stderr)
        self.assertEqual(self.git(self.reader, 'rev-parse', 'HEAD'), before)
        self.assertEqual((self.reader / 'shared/AGENTS.md').read_text(), 'committed local edit\n')
        self.assertFalse(self.git(self.reader, 'status', '--porcelain'))

    def test_apply_is_interactive_and_requires_a_reviewed_revision(self):
        self.assertEqual(self.sync('--apply').returncode, 2)
        target = self.incoming()
        result = self.sync('--apply', target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((Path(self.env['HOME']) / 'chezmoi.log').read_text(),
                         'diff\napply --interactive\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
