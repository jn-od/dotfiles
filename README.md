# dotfiles

**Private** configuration for Jonathan's coding tools on Mac and Linux/RDI. Internal URLs and company instructions are intentional. Never make this repository public.

## Organization

| Path | Responsibility |
| --- | --- |
| `shared/AGENTS.md` | **One user-level instruction file for every harness** |
| `shared/aws-agent-auth.py`, `shared/aws-roles.md` | Identical AWS implementation/reference shared by Pi and Codex |
| `home/` | Chezmoi entrypoints: harness adapters, common settings, skills and templates |
| `scripts/` | Explicit setup, validation and synchronization commands; no implicit hooks |
| `tests/` | Isolated profile, source-integrity and installed-Pi tests |
| `imports/` | Historical originals/manifests, not active instruction copies |
| `optional/hindsight/` | Historical source/configuration, not a service or memory backup |

`.chezmoiroot` selects `home/`. Harness-specific agent definitions remain separate because their APIs differ. Shared policy and identical implementations do not fork by harness or machine. See [import provenance](imports/README.md).

## One instruction file

```text
shared/AGENTS.md                 canonical tracked file in this checkout
       ↑
~/.agents/AGENTS.md              link into this checkout
       ↑
~/.codex/AGENTS.md               Codex adapter
~/.pi/agent/AGENTS.md            Pi adapter
~/.claude/CLAUDE.md              Claude Code adapter (its required filename)
```

All four home paths resolve to the same file. The aliases are independent of full Pi/Codex configuration management. They install instructions, not the harness executables.

**Edit `shared/AGENTS.md` in this repository.** Editing an alias also works if the editor follows symlinks; do not replace an alias with a regular file. `chezmoi edit` on a symlink edits the link definition, not the instruction text. New harnesses need only an adapter link, not another policy copy.

Edits immediately change the file seen by every local harness. Already-running sessions may cache instructions: reload Pi or start a new harness session. Historical instruction originals in `imports/` are provenance only.

## First adoption

Install [chezmoi](https://www.chezmoi.io/install/) and the desired harnesses separately. Clone this private repo using existing GitHub access, then:

```sh
cd /path/to/dotfiles
./scripts/chezmoi init
./scripts/chezmoi diff
# Back up existing files shown in the diff; review replacements and symlinks.
./scripts/chezmoi apply --interactive
```

**Do not use `init --apply` for first adoption.** Plain init does not deploy files. No hooks install packages, authenticate, grant project trust, start services, or apply changes automatically.

Use `./scripts/chezmoi`, not an unrelated default checkout. This wrapper selects this repository and a dedicated machine-local config at `${XDG_CONFIG_HOME:-~/.config}/dotfiles/chezmoi.toml`. `DOTFILES_CONFIG` can override that location. An older default chezmoi repository is left untouched.

Keep the checkout available: shared instructions and the shared AWS implementation link into it. Moving it requires reviewing/reapplying the adapter links.

## Mac/RDI defaults

**Defaults are the same unless the machines actually differ.** Explicit machine-local choices survive reinitialization.

| Control | Mac | RDI | Reason |
| --- | --- | --- | --- |
| Shared user instructions | On | On | One policy |
| Codex agents/skills and Pi configuration | On | On | Same capabilities where installed |
| Full Codex `config.toml` replacement | Off | Off | Preserve local provider, project trust and runtime-owned settings |
| Pi gateway model snapshot | Off | Off | Live catalogs belong to the provider/gateway |
| Saved Codex approval rules | Off | Off | Approvals must not silently transfer |
| Hindsight integration | Off | Off | Requires separately provisioned local service/adapter |
| Bash startup management | Off | On | Mac uses an existing shell setup; RDI uses Bash |
| Company checkout | `~/src/code` | `~/code` | Actual checkout locations |

`./scripts/chezmoi edit-config` changes the untracked `[data]` settings. Review the diff after changes:

- `manageAgentInstructions`: controls the common instructions and all adapter links; default true.
- `manageCodex`, `managePi`, `manageBash`: component management. Disabling a client component does not disable shared instructions.
- `manageCodexConfig`: explicit opt-in to replacing the entire Codex config from the template. Normally leave false. Project trust and saved hook grants are not copied.
- `manageCodexPlugins`: controls imported plugin source snapshots. File deployment is not proof of client activation or a reason to freeze Codex upgrades.
- `manageCodexRules`: explicit opt-in to the imported allow rules; default false.
- `manageAwsAgentAuth`: default true. False preserves an existing shared command during incremental adoption. The managed command and both clients' helper paths use `shared/aws-agent-auth.py`.
- `managePiModels`: optional opt-in to a captured od-ai model definition, not normal catalog synchronization. Leave false when od-ai/provider tooling owns `models.json`.
- `piDefaultProvider`, `piDefaultModel`: optional explicit choices; empty by default, never inferred from Mac versus RDI. Authentication is separate.
- `piGatewayUrl`, `piGatewayKeyCommand`: only for the optional model snapshot. Verify the actual sanctioned local endpoint/credential command. Never put a literal credential in data.
- `enableHindsight`, `hindsightPluginPath`: opt-in for an already-provisioned integration; no service or memory migration.
- `codeRoot`: actual absolute checkout path. Bash-only local additions belong in unmanaged `~/.bashrc.local`.

Existing machine overrides from incremental adoption are not silently flipped. Credentials, OAuth stores, project trust, gateway-owned catalogs, sessions and memory data remain machine-local.

## Synchronization: what is and is not automatic

**There is currently no background commit/push/pull service.** Chezmoi is not a bidirectional synchronization daemon. A local edit does not reach the other machine merely because this repository exists.

Because the instruction aliases link directly to a tracked file, no re-import step is needed:

```sh
# Editing machine, from this checkout:
$EDITOR shared/AGENTS.md
./scripts/check
# Review the diff and run the secret scan before committing.
git add shared/AGENTS.md
git commit -m "Update shared agent instructions"
git push

# Receiving machine, from its checkout:
./scripts/sync
```

`sync` requires a clean checkout, pulls with **fast-forward only**, then shows the chezmoi diff. Shared linked files update with the checkout. Other configuration changes still require a reviewed apply:

```sh
./scripts/sync --apply
```

This uses interactive apply. It never auto-stashes, auto-commits, rebases, force-pushes, or discards divergent edits. If both machines have edits, resolve them explicitly before receiving changes.

Background synchronization is a **separate opt-in policy**, not installed by init/apply. Automatic publication should be scoped explicitly (for example shared instructions only), with secret scanning and conflict handling; arbitrary live `.pi`/`.codex` state must never be recursively imported or published.

## Upgrades

**Upgrade Pi normally. No pinned Pi version, startup gate, or downgrade rule exists here.** Custom extensions must follow Pi's current APIs, not constrain its version. Pi install trees, installation dependency locks and update state are not tracked.

```sh
pi update
./scripts/check
```

Use the appropriate package manager if it owns the installation. Tests exercise whichever `pi` is on PATH (`PI_BINARY` overrides it). CI installs **Pi `@latest`** on Mac and Linux and checks it on pushes and a schedule. If an API changes, fix the extension and rerun tests; do not downgrade Pi to satisfy the snapshot. Historical version numbers are capture/test evidence only.

## Verification and boundaries

Python 3.11+, Node.js, chezmoi and (for runtime tests) Pi are required:

```sh
./scripts/check
gitleaks dir . --redact --config .gitleaks.toml
```

`CHEZMOI` can select an absolute chezmoi binary. Tests use temporary HOME/config/cache/state and destinations, including an isolated source copy when testing edits through symlinks. They check shared aliases, common defaults, opt-outs, preserved credential sentinels, original imports, idempotence, Bash behavior, six offline helper/agent suites and installed-Pi RPC startup. No live AWS, MCP, model inference or login is attempted.

Authentication is per machine. AWS CLI v2, company roles, MCP authorization, Databricks, od-ai, `gh-read` and optional company tooling remain separate prerequisites. Pi and Codex MCP registrations retain their independently captured URLs until verified; similar names are not evidence of equivalence.

Never recursively add live `.pi` or `.codex` directories. Only add explicit reviewed source paths. Imported Codex plugin/marketplace **source snapshots** are the deliberate cache-path exception; credentials, logs, sessions, memory corpora/databases, environments and installations remain excluded. See [tests](tests/README.md) for offline suite details.
