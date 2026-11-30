# Import provenance

| Source | Commit / capture |
| --- | --- |
| https://github.com/jn-od/bash-config | `f0f4cd908edb73c29593c4f6e8ab3315f309ae8f` |
| https://github.com/jn-od/codex-config | `487c1dbc5c780b8ab1542ead122d805b062bbe5f`; original snapshot 2026-11-21T03:17:58Z |
| Mac `~/.pi/agent` | Safe source/config allowlist; per-file SHA-256 in `pi-mac/manifest.json` |

No old repository was modified, renamed, or deleted. This is a source import, not a merge of unrelated Git histories.

## Adaptations

- Original Bash files are retained here. Active Bash adds a machine-local `codeRoot`, uses it for navigation/company tooling, guards optional direnv, exposes `~/.local/bin`, and loads an unmanaged `.bashrc.local` last.
- All **571 Codex files** were verified against the original backup manifest before import. **566** retain their original content when Codex/plugin management is enabled, including identical AWS code/reference now reached through shared links. `AGENTS.md` deliberately links to the common user policy; its exact original is archived here. `config.toml` and `rules/default.rules` have archived originals and opt-in active templates. Full config replacement and saved approval rules are disabled by default; trust/hook grants remain machine-local. AWS and Databricks routine agent definitions now read the shared auth-delivery preference; their exact captured originals are archived as `codex-config/original/aws-auth.toml` and `codex-config/original/databricks-auth.toml`.
- The original backup `SHA256SUMS` and manifest describe the **original `.codex/` tree**, not this repository's encoded chezmoi source names. Run `tests/test_dotfiles.py` here instead of running that old checksum command at the new repository root.
- Pi MCP registrations, skills, other agents and extension implementation/tests retain their captured content. The AWS agent now reads the shared auth-delivery preference; its exact captured original is archived as `pi-mac/original/aws-auth.md`. Identical AWS helper/reference content is shared with Codex through links. Pi user instructions now link to the single common policy; the original is archived as `pi-mac/original/AGENTS.md`. The auth extension README now documents upgrade-and-test rather than a captured-version requirement; its exact original is also archived. The source allowlist excludes bytecode and runtime/install/auth state.
- Original Pi settings and models are retained here. Active settings omit mutable changelog state, make Hindsight opt-in, and accept explicit machine-local provider/model defaults without inferring them from OS or model-snapshot management. Model snapshots are opt-in on both Mac and RDI; provider tooling normally owns the live catalog. Snapshot metadata is unchanged; its loopback URL and credential-fetch **command** remain templated. No command was run to retrieve a credential.
- Hindsight source/config and setup notes are repository-only under `optional/hindsight/`. These are historical snapshots, not a restorable service or memory backup. Provision dependencies/auth separately; do not copy the old home path or opt-in policy blindly to another machine.

The two clients' different Slack proxy URLs are intentionally retained, pending client-specific verification. No login or live service probe was performed during centralization.
