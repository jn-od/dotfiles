# dotfiles

**Private** chezmoi configuration for Jonathan's Mac and Linux RDIs. Contains internal service URLs and company-specific instructions; do not make public.

## Contents

- **Bash:** RDI startup file and navigation helpers imported from [bash-config](https://github.com/jn-od/bash-config).
- **Codex:** all 571 source files from [codex-config](https://github.com/jn-od/codex-config), including instructions, seven agent definitions, skills, rules, and explicitly backed-up plugin/bundled-marketplace sources.
- **Pi:** Mac instructions, settings, MCP registrations, model definitions, five skills, three agent definitions and references/helpers, and auth/RDI subagent extensions with their offline tests.
- **Hindsight:** source scripts, configuration snapshot, dependency versions, and historical setup notes under `optional/hindsight/`. Not the database, ingested company sources, secret token, model weights, installed adapter, or Python environment.

Only `home/` is deployed, via `.chezmoiroot`. `imports/`, `optional/`, tests, and documentation are repository-only. Imported provenance and SHA-256 manifests are retained. See [imports/README.md](imports/README.md) for adaptations.

## First machine setup

Install chezmoi using the [official instructions](https://www.chezmoi.io/install/). On macOS:

```sh
brew install chezmoi
```

With existing GitHub SSH access to this private repository:

```sh
chezmoi init --ssh jn-od/dotfiles
chezmoi diff
# Back up existing files shown in the diff, then review every replacement:
chezmoi apply --interactive
```

**Do not use `init --apply` for the first adoption.** No files are applied by plain `init`. There are no automatic install/login/startup scripts in this repository. Existing credentials, sessions, and unrelated files are not managed or deleted. Matching managed files can be overwritten by an approved apply; disabling management later does not undo earlier changes.

Choose **mac** or **rdi** and set the **Opendoor checkout** path. Defaults:

| Setting | mac | rdi |
| --- | --- | --- |
| Checkout | `~/src/code` | `~/code` |
| Bash startup files | Unmanaged | Managed |
| Codex configuration | Unmanaged | Managed |
| Pi instructions/skills/agents/extensions/MCPs | Managed | Managed |
| Pi Mac-local od-ai model configuration | Managed | Unmanaged |
| Hindsight integration | Off | Off |
| Codex saved approval rules | Off | Off |

The Mac profile deliberately leaves zsh, existing Bash startup files, and existing Codex settings alone. Bash login shells on an RDI must already source `~/.bashrc` through their existing `.profile`/`.bash_profile`; those files are not replaced. Machine-only shell additions belong in the unmanaged `~/.bashrc.local` hook.

## Machine-specific controls

`chezmoi edit-config` edits the **untracked machine-local** `[data]` configuration. Review `chezmoi diff` after every change.

- `manageBash`, `manageCodex`, `managePi`: explicit component switches.
- `codeRoot`: absolute checkout path; used by Bash navigation and company shell tooling.
- `manageCodexPlugins`: defaults to true; false omits both plugin snapshots and the local marketplace/plugin registration. Source snapshots are intentionally versioned despite living under Codex's `plugins/cache` and `.tmp` paths.
- `manageCodexRules`: false by default. Review the imported allow rules before enabling; they are approvals, not harmless preferences.
- `managePiModels`: controls the od-ai model file and provider/model defaults. False leaves an existing model file unmanaged and does not force the Mac provider. Configure/login to your chosen Pi provider separately on an RDI.
- `piGatewayUrl`, `piGatewayKeyCommand`: captured Mac loopback gateway and credential-fetch command. The captured port **45276 is machine-specific and can change**. Verify your sanctioned od-ai setup before applying; store no literal credential here.
- `enableHindsight`, `hindsightPluginPath`: only enable after separately provisioning the local service, official adapter, workspace policy, and credential. On the existing Mac, choose **yes** during init if retaining the already-provisioned integration. Defaults do not start or migrate it.

Codex project trust and saved hook approvals are deliberately **not deployed**. Trust checkouts individually on each machine. The original exact settings and rules remain in `imports/codex-config/original/`.

`~/.local/bin/aws-agent-auth` points to the Codex helper when Codex is managed; otherwise it points to Pi's helper. The Databricks helper link exists only when Codex is managed. A conflicting existing command will appear in the adoption diff; review before replacing it.

## Prerequisites and boundaries

- Install Pi and/or Codex separately. Pi extension sources were captured against **Pi 1.5.2**; they depend on its extension APIs and package imports. Install a compatible Pi with **Node.js 22.19+**. Executables, Pi's managed installation, npm dependencies, and update state are not vendored.
- Authentication is per machine. AWS CLI v2, company role/profile setup, MCP authorizations, od-ai, the company `gh-read` wrapper, Databricks tooling, and optional cloudflared/od-project tooling remain separate prerequisites. The imported catalogs document expected commands; company CLI sources come from your company checkout, not this repo.
- Pi and Codex MCP configurations are preserved independently. Their Slack endpoint registrations differ in the source snapshots; this pass does not guess which one supersedes the other. Reauthorize each client and verify the intended service separately.
- Credentials, OAuth stores, `.secrets`, transcripts, logs, memory data, databases, compiled files, and general runtime/install caches are excluded. Imported plugin **source** snapshots are the explicit exception.
- Some imported documentation/vendor tests contain historical example paths. Active Bash paths, the Codex marketplace path, optional approval-rule home path, and Pi's optional Hindsight extension path are portable; historical notes are not installation automation.

## Daily use

```sh
chezmoi git -- pull --ff-only
chezmoi diff
chezmoi apply --interactive

chezmoi edit ~/.pi/agent/AGENTS.md
chezmoi diff
chezmoi apply --interactive
chezmoi git -- add .
chezmoi git -- commit -m "Update agent instructions"
chezmoi git -- push
```

Edit existing templates rather than recursively re-adding `~/.pi` or `~/.codex`; those directories accumulate secrets and runtime state. Only add reviewed, explicit paths. Gitignore rules and scanners are defense-in-depth, not proof that an arbitrary import is safe.

## Verification

Python **3.11+**, chezmoi, Bash, and Node.js are required for these offline checks:

```sh
python3 tests/test_dotfiles.py
# Or CHEZMOI=/absolute/path/to/chezmoi python3 tests/test_dotfiles.py

gitleaks dir . --redact --config .gitleaks.toml
```

Integration tests initialize/render/apply Mac and RDI profiles in temporary homes; verify 569 unchanged Codex files against the original hashes, Pi import integrity, syntax, permissions, helper symlinks, quoted checkout paths, local hooks, opt-outs, and idempotence. They preserve credential-state sentinels and do not contact AWS/MCP, run model turns, or authenticate.

See [tests/README.md](tests/README.md) for imported Pi offline suites. Profile rendering on macOS is **not** a live Linux/RDI installation test. Real shell login, CLI compatibility, company gateway connectivity, plugin app connections, and service authorization still require machine-specific verification.
