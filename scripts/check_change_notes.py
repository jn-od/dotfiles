#!/usr/bin/env python3
"""Validate curated machine notes and require one for impactful publication ranges."""
import argparse
from datetime import date
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r'^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.md$')
FIELDS = ('Date', 'Origin', 'Kind', 'Affected', 'Risk', 'Activation')
SECTIONS = ('Changes', 'Machine status', 'Other-machine review', 'Centralization review',
            'Validation', 'Receiving steps', 'Rollback')
ENUMS = {'Kind': {'source', 'machine-application', 'both'},
         'Risk': {'low', 'review-required', 'breaking'},
         'Activation': {'on-pull', 'on-apply', 'manual', 'mixed'}}
CONTROLS = {'AGENTS.md', '.chezmoiroot', '.gitignore', '.gitleaks.toml', '.gitattributes',
            'docs/config-boundaries.md'}
PREFIXES = ('home/', 'shared/', 'scripts/', '.github/workflows/')


def git(root, *args):
    result = subprocess.run(['git', *args], cwd=root, text=True, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Git inspection failed')
    return result.stdout


def revision(root, value):
    return git(root, 'rev-parse', '--verify', '--end-of-options', value + '^{commit}').strip()


def is_note(path):
    path = PurePosixPath(path)
    return path.parent == PurePosixPath('changes') and bool(NAME.fullmatch(path.name))


def note_errors(path, content):
    errors = []
    name = PurePosixPath(path).name
    if not is_note(path):
        errors.append(f'{path}: expected changes/YYYY-MM-DD-topic.md')
    content = content.replace('\r\n', '\n')
    values = {}
    for field in FIELDS:
        matches = re.findall(r'^- ' + re.escape(field) + r':[ \t]*([^\n]*)$', content, re.M)
        if len(matches) != 1 or not matches[0].strip():
            errors.append(f'{path}: exactly one nonempty {field} field is required')
        else:
            values[field] = matches[0].strip()
    if 'Date' in values:
        try:
            parsed = date.fromisoformat(values['Date'])
            if parsed.isoformat() != values['Date'] or name[:10] != values['Date']:
                errors.append(f'{path}: date must be ISO format and match the filename')
        except ValueError:
            errors.append(f'{path}: invalid ISO date')
    for field, allowed in ENUMS.items():
        if field in values and values[field] not in allowed:
            errors.append(f'{path}: invalid {field} classification')
    for section in SECTIONS:
        match = re.search(r'^## ' + re.escape(section) + r'\s*\n(.*?)(?=^## |\Z)', content, re.M | re.S)
        if not match or not match[1].strip():
            errors.append(f'{path}: nonempty {section} section is required')
    return errors


def collect_notes(root, end=None):
    if end:
        paths = git(root, 'ls-tree', '-rz', '--name-only', end, '--', 'changes/').split('\0')
        paths = [p for p in paths if p.endswith('.md') and PurePosixPath(p).parent == PurePosixPath('changes')]
        return {p: git(root, 'show', f'{end}:{p}') for p in paths
                if PurePosixPath(p).name not in {'README.md', 'TEMPLATE.md'}}
    folder = root / 'changes'
    return {p.relative_to(root).as_posix(): p.read_text() for p in sorted(folder.glob('*.md'))
            if p.name not in {'README.md', 'TEMPLATE.md'}}


def changed_paths(root, base, end=None):
    args = ['diff', '--no-ext-diff', '--no-textconv', '--name-status', '--no-renames', '-z', base]
    if end:
        args.append(end)
    parts = git(root, *args, '--').split('\0')
    parts = parts[:-1] if parts and parts[-1] == '' else parts
    if len(parts) % 2:
        raise ValueError('Unexpected Git diff framing')
    changes = list(zip(parts[::2], parts[1::2]))
    if not end:
        changes.extend(('A', p) for p in git(root, 'ls-files', '--others', '--exclude-standard', '-z').split('\0') if p)
    return changes


def validate(root, base=None, end=None):
    end = revision(root, end) if end else None
    notes = collect_notes(root, end)
    errors = [error for path, content in notes.items() for error in note_errors(path, content)]
    if not notes:
        errors.append('No dated machine change notes found')
    if base:
        changes = changed_paths(root, revision(root, base), end)
        impactful = any(path in CONTROLS or path.startswith(PREFIXES)
                        or (is_note(path) and status != 'A') for status, path in changes)
        added = {path for status, path in changes if status == 'A' and is_note(path) and path in notes}
        if impactful and not added:
            errors.append('Configuration/maintenance changes require a NEW dated machine note in this publication range')
    return errors, len(notes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='Compare this commit to the working tree (including untracked notes)')
    parser.add_argument('--revision', help='Instead inspect this committed tree; safe before checkout/pull')
    args = parser.parse_args()
    try:
        errors, count = validate(ROOT, args.base, args.revision)
    except (ValueError, OSError) as error:
        print(f'Change-note inspection failed: {error}', file=sys.stderr)
        return 1
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    scope = 'publication range' if args.base else 'schema only'
    print(f'Checked {count} machine change notes ({scope}); semantic/machine safety still requires review.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
