#!/usr/bin/env python3
"""Machine-note structure/range checks; all Git operations are local and temporary."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from note_fixtures import note_text

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('change_notes', ROOT / 'scripts/check_change_notes.py')
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class NoteSchemaTest(unittest.TestCase):
    def test_complete_note(self):
        self.assertEqual(notes.note_errors('changes/2026-11-24-test.md', note_text()), [])

    def test_origin_cannot_be_empty_or_missing(self):
        for content in [note_text(Origin=''), note_text().replace('- Origin: test fixture\n', '')]:
            with self.subTest(content=bool(content)):
                self.assertTrue(any('Origin' in e for e in notes.note_errors('changes/2026-11-24-test.md', content)))

    def test_date_must_be_real_and_match_filename(self):
        for value in ['2026-02-30', '2026-11-23', 'not-a-date']:
            self.assertTrue(notes.note_errors('changes/2026-11-24-test.md', note_text(Date=value)))

    def test_required_review_and_rollback_sections(self):
        content = note_text().replace('## Other-machine review', '## Other heading')
        content = content.replace('## Rollback\n\nReview receiver BEFORE pulling. Test fixture only.', '## Rollback\n')
        errors = notes.note_errors('changes/2026-11-24-test.md', content)
        self.assertTrue(any('Other-machine review' in e for e in errors))
        self.assertTrue(any('Rollback' in e for e in errors))

    def test_classifications_and_dated_filename(self):
        self.assertTrue(notes.note_errors('changes/undated.md', note_text()))
        for field in ['Kind', 'Risk', 'Activation']:
            self.assertTrue(notes.note_errors('changes/2026-11-24-test.md', note_text(**{field: 'invalid'})))


class PublicationRangeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dotfiles-note-tests-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'home').mkdir()
        (self.root / 'changes').mkdir()
        self.env = dict(os.environ, HOME=str(self.root / 'home'), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME='Notes Test',
                        GIT_AUTHOR_EMAIL='notes@example.invalid', GIT_COMMITTER_NAME='Notes Test',
                        GIT_COMMITTER_EMAIL='notes@example.invalid',
                        XDG_CONFIG_HOME=str(self.root / 'config'),
                        XDG_DATA_HOME=str(self.root / 'data'),
                        XDG_CACHE_HOME=str(self.root / 'cache'),
                        XDG_STATE_HOME=str(self.root / 'state'))
        environment = patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        self.git('init', '--initial-branch=main')
        (self.root / 'shared').mkdir()
        (self.root / 'shared/AGENTS.md').write_text('original\n')
        (self.root / 'changes/2026-11-24-initial.md').write_text(note_text())
        self.git('add', '.')
        self.git('commit', '-m', 'baseline')
        self.base = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        result = subprocess.run(['git', *args], cwd=self.root, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def change_policy(self):
        (self.root / 'shared/AGENTS.md').write_text('new preference\n')

    def test_existing_note_does_not_cover_a_new_change(self):
        self.change_policy()
        errors, _ = notes.validate(self.root, self.base)
        self.assertTrue(any('NEW dated' in e for e in errors))

    def test_untracked_new_note_counts_for_local_precommit_check(self):
        self.change_policy()
        (self.root / 'changes/2026-11-24-new.md').write_text(note_text())
        self.assertEqual(notes.validate(self.root, self.base)[0], [])

    def test_editing_a_historical_note_is_not_a_new_entry(self):
        self.change_policy()
        path = self.root / 'changes/2026-11-24-initial.md'
        path.write_text(path.read_text() + '\nAdditional historical context.\n')
        self.assertTrue(any('NEW dated' in e for e in notes.validate(self.root, self.base)[0]))

    def test_historical_correction_requires_a_followup_note(self):
        path = self.root / 'changes/2026-11-24-initial.md'
        path.write_text(path.read_text() + '\nExplicit historical correction.\n')
        self.assertTrue(any('NEW dated' in e for e in notes.validate(self.root, self.base)[0]))
        (self.root / 'changes/2026-11-24-correction.md').write_text(note_text())
        self.assertEqual(notes.validate(self.root, self.base)[0], [])

    def test_remote_revision_can_be_checked_without_checkout(self):
        self.change_policy()
        path = self.root / 'changes/2026-11-24-new.md'
        path.write_text(note_text())
        self.git('add', '.')
        self.git('commit', '-m', 'documented change')
        end = self.git('rev-parse', 'HEAD')
        # Different local content must neither contaminate nor be overwritten by inspection.
        path.write_text(note_text(Risk='invalid'))
        before = path.read_bytes()
        self.assertEqual(notes.validate(self.root, self.base, end)[0], [])
        self.assertTrue(notes.validate(self.root, self.base)[0])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.git('rev-parse', 'HEAD'), end)

    def test_plain_documentation_does_not_require_a_machine_note(self):
        folder = self.root / 'docs'
        folder.mkdir()
        (folder / 'spelling.md').write_text('Documentation-only correction.\n')
        self.assertEqual(notes.validate(self.root, self.base)[0], [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
