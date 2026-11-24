# Machine change notes

These are **curated configuration records**, not captured runtime logs or a live machine inventory. They exist so another machine can assess a revision **before updating its checkout**. Shared symlink targets can activate on pull, before chezmoi apply.

## When to add a note

- Add a new `YYYY-MM-DD-topic.md` entry before publishing changes to `home/`, `shared/`, maintenance scripts, agent maintenance rules or the common/split decision register.
- Add a machine-application entry when a task performs material local reconfiguration, even if the source already existed. Record changes actually made, not merely intended. A checkout-only update can refer to the source entry unless it has a machine-specific consequence or deviation.
- Keep earlier observations historical. A correction/removal of a published dated note requires a new follow-up entry in the same publication range; do not silently rewrite history or turn an old entry into a claim about every machine's current state.
- Use `TEMPLATE.md`. Origin identifies the source machine/role; affected machines are the possible receivers, not a claim that each was changed. Kind distinguishes source work from local application.

## Required information

Each entry has a date, origin, kind, affected machines/clients, risk and activation classification, plus the template sections covering changes, observed machine status, receiving risks/prerequisites, centralization reassessment, validation/uncertainty, receiving steps and rollback. Record any separately authorized functional change as such; never hide it inside cosmetic cleanup.

Use portable machine roles such as **Mac** and **RDI**, with a non-secret identifier only when needed to distinguish machines. Do not include credentials, tokens, callback/approval URLs, private runtime dumps, raw logs or credential-store contents. A provider name or prerequisite can be recorded without its secret.

## Receiving workflow

```sh
./scripts/sync                       # fetch + preview; no checkout changes
./scripts/sync --pull <reviewed-sha>  # fast-forward exactly the reviewed revision
# Only if the receiving notes and rendered diff justify it:
./scripts/sync --apply <reviewed-sha> # same pin, then interactive chezmoi apply
```

The preview shows incoming commits, paths and note changes. Review the affected machine, activation timing, prerequisites, local overrides and rollback. If the fetched revision differs from the acknowledged full SHA, the command refuses to update. Dirty/divergent state and missing notes for configuration changes also block an update. Fetch itself updates Git metadata only, not linked preference files.

CI validates note structure and requires a new note for an impactful publication range. This is a minimum completeness check, **not proof of compatibility**. `python3 scripts/check_change_notes.py --base <revision>` runs the range check locally. If a range lacks notes, add/review the missing record rather than bypassing the check or assuming safety.

Older checkouts may still contain the former pull-first `scripts/sync`. For the first upgrade, manually `git fetch`, inspect the new notes with `git show <revision>:changes/<entry>.md`, and fast-forward only the reviewed SHA. Do not assume an old copy of the script already has this protection.
