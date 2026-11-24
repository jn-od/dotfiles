# Dotfiles repository rules

- This repository must remain private: internal URLs and company instructions are intentional.
- `home/` contains chezmoi deployment entrypoints. `shared/AGENTS.md` is the only active user-level instruction text; harness entrypoints link to it through `~/.agents/AGENTS.md`. Imports, optional snapshots, docs, and tests are not deployed.
- Never import credentials, token stores, sessions, logs, memory databases/corpora, installation trees, node_modules, virtualenvs, or process state. Do not recursively add live `.pi` or `.codex` directories.
- Imported Codex plugin and bundled-marketplace **source snapshots** are the deliberate exception to cache exclusion. Preserve those bytes unless intentionally updating the snapshot.
- Do not add `exact_` directories, destructive removal scripts, auto-login, AWS operations, implicit service startup, or implicit apply/install hooks. Background synchronization requires explicit opt-in, narrowly scoped writes, and conflict-safe behavior.
- Keep machine-specific paths in templates/data. Trust grants, saved hook approvals, and allow rules must not silently activate on a new machine.
- Preserve provenance and exact originals when adapting imported settings. User instructions are deliberately shared across all harnesses; put real harness API differences in skills/adapters, not duplicated user policy. Do not guess that differing MCP URLs are equivalent.
- Use the same defaults on Mac and RDI except for verified OS/path/runtime differences. Keep credentials, project trust, gateway-owned catalogs, and provider login state machine-local.
- Never pin or downgrade Pi to preserve custom extensions. Test the installed/current release and update extension code when APIs change. Historical version records are evidence, not runtime requirements.
- Test with `python3 tests/test_dotfiles.py` (Python 3.11+, chezmoi, Bash, Node). Tests must use temporary HOME/config/cache/state and destinations, not the real home.
- Run `gitleaks dir . --redact --config .gitleaks.toml` before committing. Never print a discovered credential. Narrowly verify false positives; do not exempt whole source trees.
- GitHub reads: normal `gh` commands; read-only API queries through `gh-read`. Raw `gh api` writes require user approval.
- Publishing is separate from applying to any real Mac or RDI.
