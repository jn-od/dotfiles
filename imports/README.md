# Import provenance

| Source | Commit / capture |
| --- | --- |
| https://github.com/jn-od/bash-config | `f0f4cd908edb73c29593c4f6e8ab3315f309ae8f` |
| https://github.com/jn-od/codex-config | `487c1dbc5c780b8ab1542ead122d805b062bbe5f`; original snapshot 2026-11-21T03:17:58Z |
| Mac `~/.pi/agent` | Safe source/config allowlist; per-file SHA-256 in `pi-mac/manifest.json` |

No old repository was modified, renamed, or deleted. This is a source import, not a merge of unrelated Git histories.

## Adaptations

- Original Bash files are retained here. Active Bash adds a machine-local `codeRoot`, uses it for navigation/company tooling, guards optional direnv, exposes `~/.local/bin`, and loads an unmanaged `.bashrc.local` last.
- All **571 Codex files** were verified against the original backup manifest before import. **569** deploy byte-for-byte unchanged when Codex/plugin management is enabled. The other two are `config.toml` and `rules/default.rules`: originals are retained here; active versions template paths, omit machine-local trust/hook grants, optionally register plugins, and keep approval rules disabled by default.
- The original backup `SHA256SUMS` and manifest describe the **original `.codex/` tree**, not this repository's encoded chezmoi source names. Run `tests/test_dotfiles.py` here instead of running that old checksum command at the new repository root.
- Pi `AGENTS.md`, MCP registrations, skills, agents/references/helpers, and extension sources/tests are imported unchanged. The source allowlist excludes bytecode and runtime/install/auth state.
- Original Pi settings and models are retained here. Active settings omit mutable changelog state, make Hindsight opt-in with a portable/configurable path, and only preselect od-ai when its models are managed. Model metadata is unchanged; its loopback URL and credential-fetch **command** are templated. No command was run to retrieve a credential.
- Hindsight source/config and setup notes are repository-only under `optional/hindsight/`. These are historical snapshots, not a restorable service or memory backup. Provision dependencies/auth separately; do not copy the old home path or opt-in policy blindly to another machine.

The two clients' different Slack proxy URLs are intentionally retained, pending client-specific verification. No login or live service probe was performed during centralization.
