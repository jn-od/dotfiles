# Dotfiles repository rules

- This repository must remain private: internal URLs and company instructions are intentional.
- Only `home/` is chezmoi source state; `.chezmoiroot` selects it. Repository-only imports, optional snapshots, docs, and tests must not deploy.
- Never import credentials, token stores, sessions, logs, memory databases/corpora, installation trees, node_modules, virtualenvs, or process state. Do not recursively add live `.pi` or `.codex` directories.
- Imported Codex plugin and bundled-marketplace **source snapshots** are the deliberate exception to cache exclusion. Preserve those bytes unless intentionally updating the snapshot.
- Do not add `exact_` directories, removal scripts, auto-login, AWS operations, service startup, or implicit apply/install hooks.
- Keep machine-specific paths in templates/data. Trust grants, saved hook approvals, and allow rules must not silently activate on a new machine.
- Preserve provenance and exact originals when adapting imported user settings. Do not merge Pi and Codex agent instructions or guess that differing MCP URLs are equivalent.
- Test with `python3 tests/test_dotfiles.py` (Python 3.11+, chezmoi, Bash, Node). Tests must use temporary HOME/config/cache/state and destinations, not the real home.
- Run `gitleaks dir . --redact --config .gitleaks.toml` before committing. Never print a discovered credential. Narrowly verify false positives; do not exempt whole source trees.
- GitHub reads: normal `gh` commands; read-only API queries through `gh-read`. Raw `gh api` writes require user approval.
- Publishing is separate from applying to any real Mac or RDI.
