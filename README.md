# dotfiles

**Private** configuration for Jonathan's coding tools on Mac and Linux/RDI. Internal URLs and company instructions are intentional. Never make this repository public.

## Organization

| Path | Responsibility |
| --- | --- |
| `shared/AGENTS.md` | **One user-level instruction file for every harness** |
| `shared/aws-agent-auth.py`, `shared/aws-roles.md` | Identical AWS implementation/reference shared by Pi and Codex |
| `shared/rdi-shell.sh` | Explicitly sourced Bash/zsh RDI shortcuts; no startup authentication |
| `home/` | Chezmoi entrypoints: harness adapters, common settings, skills and templates |
| `scripts/` | Explicit setup, validation and synchronization commands; no implicit hooks |
| `tests/` | Isolated profile, source-integrity and installed-Pi tests |
| `changes/` | Dated machine-impact notes to review before pulling |
| `docs/config-boundaries.md` | Current common/split decisions and reasons to reassess them |
| `imports/` | Historical originals/manifests, not active instruction copies |
| `optional/hindsight/` | Historical source/configuration, not a service or memory backup |

`.chezmoiroot` selects `home/`. Harness-specific agent definitions remain separate because their APIs differ. Shared policy and identical implementations do not fork by harness or machine. See [import provenance](imports/README.md).

**Centralization means common look, feel, interaction preferences and agent behavior**, not changing system functionality to make machines match. Preserve packages/runtimes, services, PATH/startup order, auth, trust, providers and infrastructure unless a task separately authorizes them. Shell appearance is a candidate for common theme/preferences with shell-specific adapters; full zsh/Bash startup functionality must not be transplanted. Appearance parity has not yet been implemented.

Agents maintaining preferences must keep canonical source/docs/tests and [machine change notes](changes/README.md) current, and reassess earlier splits in the [decision register](docs/config-boundaries.md). A historical difference is not a permanent reason to keep duplication.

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

Authentication links and required actions default to the active private conversation;
auth subagents relay them through the parent. Slack delivery, reconnection for
delivery, and reply polling require an explicit request for that auth attempt.
The common preference lives in `shared/AGENTS.md`; AWS/Databricks definitions retain
their service-specific login and verification steps. Existing Pi auth handles keep
their saved prompts: finish any pending login with its current owner, then use a
new Pi parent session for future attempts. Start a new Codex session to reload
agent definitions. This preference does not add a separate notification service.

## RDI terminal shortcuts (explicit opt-in)

For an existing installation of the **SSO-based company RDI CLI**, source
`shared/rdi-shell.sh` from your own Bash/zsh startup file using the actual checkout
path. This is a small manual adapter, not management of your whole shell startup:

```sh
# This Mac's checkout; use the receiving machine's real path.
[ ! -r "$HOME/src/dotfiles/shared/rdi-shell.sh" ] || . "$HOME/src/dotfiles/shared/rdi-shell.sh"
```

- `rdid [index|instance-id]`: print the selected ID; default index is still `0`.
- `rdis [index|instance-id]`: start the selected instance.
- `rdir [index|instance-id]`: reboot the selected instance.

Indexes follow `rdi list` order and can change. **Use an explicit instance ID for
a stable target.** Invalid/extra arguments and failed listings stop before a
mutation. Profile/role default to `rdi-dev` / `ps-eng-opendoor`; explicit
`RDI_AWS_PROFILE` / `RDI_AWS_ROLE` overrides are supported. Commands set an explicit
`AWS_CONFIG_FILE` (existing override or `~/.aws/config`) without changing the
parent shell's environment. The RDI CLI still owns normal terminal SSO renewal;
the fragment adds no legacy login, forced logout, credential export or startup
network call. Agent authentication remains delegated through the auth skill.

If the CLI warns about old same-name static credentials, inspect only that
profile and its legacy writer. Do not delete the entire credentials file or
redirect unrelated profiles. Credentials and legacy-tool settings stay
machine-local, never in this repository. See the dated change notes for actual
machine application; sourcing this shared fragment makes later source edits
active in new shells, without chezmoi apply. Existing terminals must source the
fragment again or start a new shell.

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

## Synchronization and receiving-machine review

**No background commit/push/pull service is enabled.** Chezmoi is not a bidirectional sync daemon. Preference-maintenance tasks include updating the canonical source and a dated machine-impact note; publication and deployment are distinct.

```sh
# Editing machine, from this checkout:
$EDITOR shared/AGENTS.md
# Add and fill a new dated changes/YYYY-MM-DD-topic.md from changes/TEMPLATE.md.
./scripts/check
python3 scripts/check_change_notes.py --base origin/main
gitleaks dir . --redact --config .gitleaks.toml
# Review/stage only the authorized source and note, then commit and push.
```

On the receiving machine:

```sh
./scripts/sync                            # fetch + preview only; no checkout change
./scripts/sync --pull <full-reviewed-sha> # accept exactly the reviewed fetched revision
# Only if the notes and rendered diff justify an explicit configuration apply:
./scripts/sync --apply <full-reviewed-sha>
```

The preview shows incoming commits, paths and machine notes **before fast-forwarding**. Review the origin/affected machines, actual local versus source-only changes, prerequisites, activation timing, centralization decisions, validation limits and rollback. Shared symlink targets can activate immediately on checkout update, before any chezmoi apply; running harnesses may need reload/new sessions.

A stale/unacknowledged revision, dirty/divergent Git state, in-progress Git operation or missing/invalid notes for impactful incoming changes blocks the update. Accepted updates are **fast-forward only**; rendered configuration is applied only with explicit interactive `--apply`. There is no auto-stash, auto-commit, rebase, force-push or automatic system repair.

**First upgrade from an older checkout:** its existing `sync` script may still pull before previewing. Manually fetch, inspect the incoming notes/diff with Git, and fast-forward only the reviewed SHA. See [the receiving workflow](changes/README.md). Do not assume the new protection is already installed.

CI validates note structure and requires a new dated note for impactful publication ranges when a base revision is available. This enforces record completeness, not semantic compatibility or proof of deployment. Add a machine-application note when material local reconfiguration occurs; historical notes are not a live inventory.

Background synchronization remains a separate opt-in policy. Arbitrary live `.pi`/`.codex` state must never be recursively imported or published.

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

`CHEZMOI` can select an absolute chezmoi binary. Tests use temporary HOME/config/cache/state and destinations, including an isolated source copy when testing edits through symlinks. They check shared aliases, common defaults, opt-outs, preserved credential sentinels, original imports, idempotence, note schemas/publication ranges, pre-pull safety, Bash behavior, six offline helper/agent suites and installed-Pi RPC startup. No live AWS, MCP, model inference or login is attempted.

Authentication is per machine. AWS CLI v2, company roles, MCP authorization, Databricks, od-ai, `gh-read` and optional company tooling remain separate prerequisites. Pi and Codex MCP registrations retain their independently captured URLs until verified; similar names are not evidence of equivalence.

Never recursively add live `.pi` or `.codex` directories. Only add explicit reviewed source paths. Imported Codex plugin/marketplace **source snapshots** are the deliberate cache-path exception; credentials, logs, sessions, memory corpora/databases, environments and installations remain excluded. See [tests](tests/README.md) for offline suite details.
