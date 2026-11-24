# Shared harness configuration baseline

- Date: 2026-11-24
- Origin: Mac; baseline reconstructed from verified setup observations
- Kind: both
- Affected: Mac and RDI; Pi, Codex, Claude Code adapters
- Risk: review-required
- Activation: mixed

## Changes

Baseline source revision: `cb854ce`. One user policy in `shared/AGENTS.md` replaced active per-harness instruction copies. Native filenames link through `~/.agents/AGENTS.md`. Identical AWS helper/reference content moved to `shared/`; harness API adapters remain separate. Common profile defaults no longer select different clients or gateway catalogs just because the OS differs. Current-Pi tests replace captured-version guidance; no runtime version lock was added.

Earlier RDI setup installed Pi/chezmoi, applied Pi settings, five skills, three agent definitions and the auth/RDI extensions, and installed twelve MCP registrations. OAuth/live tool access and model inference were not verified; existing Codex, Bash and the shared AWS command were preserved. Mac setup installed chezmoi/gitleaks. These are historical setup facts, **not centralization steps to replay on another machine**. No credential store, provider configuration, service or system setting was migrated by the later consolidation.

## Machine status

Observed on 2026-11-24: Mac and RDI Git checkouts reached `cb854ce`; the four instruction links resolved to byte-identical canonical policy on both machines. Only instruction links were applied in that adoption. Existing runtime/provider configs and shell files remained unchanged. Private original-file backups were saved under each machine's `~/.local/state/dotfiles/instructions-adoption-*`. This baseline is not proof of current login/model/MCP access.

## Other-machine review

The checkout must remain at its configured path because shared links point into it. Editors must follow, not replace, the instruction symlinks. The Mac has an older default `workstation` chezmoi checkout; the dotfiles wrapper uses a separate config/state/cache and must not hijack it. New profile defaults are not evidence that every rendered client file was applied. Review existing local overrides before any full apply.

## Centralization review

Centralized policy content and byte-identical AWS code/reference. Retained native filenames, dispatch APIs, local provider/auth state, actual checkout paths and provisioned-service choices. The two clients' similarly named MCP endpoints were not assumed equivalent. Shell appearance across zsh/Bash was **not** consolidated in this change.

## Validation

Profile/source, sync-safety and installed-Pi/offline helper suites passed on Mac and Linux with current Pi 1.6.0. GitHub run `45420198611` passed on both runners, including secret scans. Both machines' instruction links and unchanged non-instruction config hashes were verified during adoption. These checks did not authenticate to MCPs or validate live inference.

## Receiving steps

Read this baseline and the incoming maintenance/pre-pull note before updating an older checkout. The `scripts/sync` at `cb854ce` was pull-first; do not mistake it for the newer preview-only receiver. Existing shared links activate on checkout changes; regular rendered files still require explicit reviewed apply. First-time link adoption needs backups and review, not blind full apply. Reload/start new harness sessions after policy changes.

## Rollback

For a text-only policy change, review a normal revert/new corrective commit and publish it; do not hard-reset local work. Before removing/reverting the canonical target or link layout, restore the original instruction files from the private adoption backups or otherwise replace the links deliberately, so no harness is left pointing at a missing file. Reapply only reviewed targets; do not reset credentials or system configuration.
