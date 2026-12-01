# Mac RDI shortcut cleanup and isolated SSO profile routing

- Date: 2026-12-01
- Origin: Mac; local jonathan.norton workstation
- Kind: both
- Affected: this Mac's RDI terminal shortcuts and machine-local AWS/legacy-SAML routing; optional Bash/zsh receivers
- Risk: review-required
- Activation: mixed

## Changes

Separately authorized functional work: cleaned up RDI shortcuts and the legacy credential collision identified by the user. Added `shared/rdi-shell.sh` as the canonical Bash/zsh implementation of `rdid`, `rdis` and `rdir`. Preserved zero-based indexes/default index 0; added stable explicit instance-ID targets, validation of every argument, explicit RDI profile/role/config selection and failure propagation. The fragment does not authenticate on source, export credentials, install tools or force login/logout. Existing terminal SSO renewal remains the current company CLI's responsibility.

Replaced only the old inline shortcut definitions in this Mac's `~/.zshrc` with a small source adapter. Preserved its existing global AWS_PROFILE setting, PATH/startup setup and unrelated functions/tooling. The whole startup file is not imported or managed by chezmoi.

The delegated AWS auth agent renamed only the static credentials header `rdi-dev` to `rdi-dev-legacy-saml` and changed the legacy `[rdi-dev]` saml2aws destination `aws_profile` to `rdi-dev-legacy-saml`. Credential values were retained, not copied into this repo or deleted. Unrelated `od-ds` routing and all other file bytes/modes were preserved. This prevents the old writer from recreating the canonical-name collision. The installed RDI 0.6.0 already uses SSO: the legacy-auth text was a static-credentials warning, not evidence that the CLI was running saml2aws.

## Machine status

On 2026-12-01, this Mac's new login zsh resolved all three shortcuts to the canonical fragment. Existing open terminal sessions retain their old definitions until the fragment is sourced again or a new shell starts. The shared source activates on checkout update for a machine that already sources it; first adoption is manual.

AWS auth reused the cached Identity Center session and freshly verified the `rdi-dev` SSO identity for account `011833511115`, permission set `ps-eng-opendoor`, region `us-east-1`, at 2026-12-01T14:48:51Z. `~/.aws/config` was unchanged. The two machine-local routing edits are applied; no new auth approval was needed. No auth tokens, credentials or raw process logs are tracked. RDI lifecycle state is reported separately; this note is not a remote configuration deployment receipt.

The delegated RDI manager started the only higher-capacity owned target, `i-095ef5e49f91448a9` (`m7i-flex.4xlarge`, 16 vCPU / 64 GiB), and observed it running with instance/system/attached-EBS checks all OK at 2026-12-01T14:52:55Z. The original `i-0dae337c03cfe35e6` (`m7i-flex.2xlarge`) was still running and unchanged. SSH/application readiness was not tested. No auto-stop policy or remote shell configuration was changed.

Other machines and RDI shell configuration were not changed. No broad chezmoi apply or package/service change was performed. The user authorized publication of this task's source, tests, documentation and machine note; publication does not deploy the shell adapter or auth routing on another machine. The existing untracked 2026-11-30 Mac application note was preserved and excluded from this publication.

## Other-machine review

Requires an independently installed, current SSO-based company RDI CLI supporting `--aws-profile` and `--role`, a verified authorized SSO profile and the correct checkout path. Stop if local shortcut behavior or intended account/role differs. Explicit profile/role overrides are available; they do not grant access. Index order remains dependent on the CLI list order and is not a stable identity.

Do not copy this Mac's auth files, legacy profile names or shell startup wholesale. Renaming a credentials profile can affect local tools that explicitly used that static profile; this Mac's legacy writer was redirected with it. Other machines need their own scoped inspection before any analogous auth routing change. No automatic credential migration is included.

## Centralization review

Centralized: the three RDI shortcuts now share one small implementation, verified in Bash and zsh rather than retaining an unnecessary syntax split. Retained: native shell startup files, machine checkout paths, credentials, existing SSO CLI ownership and Pi/Codex auth dispatch differences. No duplicated auth flow was added. Deferred: unrelated shell appearance, MCP/provider endpoints and runtime/package differences; no evidence from this task justifies changing them. Updated `docs/config-boundaries.md` with this decision.

## Validation

Offline Bash/zsh shortcut tests pass using temporary HOME/state and stub RDI/cloud/auth commands. They cover source-time inactivity, default/index/explicit-ID targeting, leading-zero indexes, malformed/extra arguments, empty/failed listing, mutation failures, profile/role/config routing and preservation of unrelated parent AWS environment. The new tests are included in `scripts/check`.

`zsh -n ~/.zshrc` passed. A fresh login zsh resolved the shortcuts to `shared/rdi-shell.sh` and resolved a supplied instance ID without calling AWS. The auth subagent verified exact unique replacements and original modes; reversing the two labels in memory reproduced the pre-edit full-file hashes.

`./scripts/check` passed: 11 machine-note tests, 8 sync tests, 13 profile/source tests, both offline RDI shell suites and installed Pi 1.5.2 with its nested offline suites. `python3 scripts/check_change_notes.py --base origin/main`, `git diff --check` and `gitleaks dir . --redact --config .gitleaks.toml` passed. These offline checks do not establish remote SSH readiness.

A live native `rdi list` / `rdis` smoke test was not executed: the RDI manager's native-command boundary excludes CLI paths that can rewrite auth configuration or initiate login. Its source/config inspection verified that the static-warning condition is now false, and explicit-profile helper/API inventory succeeded at 2026-12-01T14:55:01Z. This is not a claim of an executed warning-free terminal run. No extra start was submitted for testing.

## Receiving steps

Review this note and the exact incoming revision before pull. Existing shared-fragment consumers activate changed function definitions when they next source it; ordinary chezmoi apply does not manage this opt-in adapter. On first adoption, review existing aliases and add only the documented source line with the actual checkout path. Start a new shell or source the fragment explicitly. Do not automatically run login/setup, modify credentials, apply unrelated pending configuration or install missing capabilities.

## Rollback

This Mac's original startup file is backed up at `~/.local/state/dotfiles/backups/20261201T145042Z-rdi-aliases/zshrc`. Review subsequent edits before restoring only the RDI block, then start a new shell. Alternatively remove the new source adapter and restore the previous shortcut definitions. For source rollback use a reviewed corrective change, not a Git reset.

The auth agent created no extra credential backups or copies. To reverse routing, first confirm exactly one `[rdi-dev-legacy-saml]` credentials header and no `[rdi-dev]` credentials header; change only that header back. In `.saml2aws` section `[rdi-dev]`, confirm the destination still equals `rdi-dev-legacy-saml` before changing only that value back. Preserve modes and unrelated later edits; stop on unexpected content. This rollback deliberately reintroduces the old static/SSO collision and permits the legacy writer to target the canonical profile again. Never delete the credentials file or roll back unrelated profiles.
