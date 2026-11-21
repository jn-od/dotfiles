# Codex user configuration backup

Private snapshot of `/home/ubuntu/.codex`, captured at **2026-11-21T03:17:58Z**.
This is a one-time backup. It does not schedule future backups.

## Included

- User `AGENTS.md` and the exact `config.toml` settings.
- **7 subagent definitions**, including their reference files and MCP catalog.
- **5 custom skills**: `aws-agent-auth`, `databricks-agent-auth`, `mcp-agent-auth`, `name-session`, `python-testing-agents`.
- **6 system skills**, including supporting scripts, references, and assets.
- User approval rules in `rules/`.
- Installed plugin source trees under `plugins/cache/`, including plugin skills and supporting files.
- The bundled marketplace under `.tmp/bundled-marketplaces/`, which this configuration references.
- `backup-manifest.json` with source file SHA-256 hashes and modes, plus `SHA256SUMS` for integrity checks.

The snapshot contains **571 source files** (41,281,418 bytes).
Plugin and bundled marketplace copies are intentionally retained at their original paths.

## Excluded

Credentials, OAuth tokens, `auth.json`, `.credentials.json`, session transcripts,
command history, logs, SQLite databases, executable packages, general caches,
attachments, generated artifacts, and compiled Python files are excluded.
Project-specific configuration outside the user Codex directory is not included.

Before publication, the snapshot was checked for common credential patterns and
exact stored Codex credential values. These checks cannot prove that every possible
secret format is absent. This repository contains personal paths, internal service
URLs, and account identifiers, so it must remain **private**.

## Verify

From the repository root:

```bash
sha256sum --check SHA256SUMS
```

## Restore

Review the snapshot and preserve any existing configuration files before restoring.
The copy below overwrites files with matching paths and retains other existing files.

```bash
gh repo clone jn-od/codex-config
cd codex-config
sha256sum --check SHA256SUMS
mkdir -p "$HOME/.codex"
cp -a .codex/. "$HOME/.codex/"
chmod 600 "$HOME/.codex/config.toml"
```

Review `/home/ubuntu` paths in `config.toml` and the subagent definitions when
restoring on another machine. Reconnect MCP integrations and authenticate services
separately; authentication state is not backed up. Project hooks referenced by the
configuration require the corresponding project files, which are outside this backup.
Plugin source snapshots do not restore remote app connections or installation state
held by the service.

The two custom authentication helpers were exposed through user-local symlinks.
On a new machine where these command names are unused, recreate them with:

```bash
mkdir -p "$HOME/.local/bin"
ln -s "$HOME/.codex/skills/aws-agent-auth/scripts/aws-agent-auth.py" "$HOME/.local/bin/aws-agent-auth"
ln -s "$HOME/.codex/skills/databricks-agent-auth/scripts/databricks-agent-auth.py" "$HOME/.local/bin/databricks-agent-auth"
```

The Git snapshot preserves executable bits. The manifest records the original modes
for other files if those permissions must also be restored.
