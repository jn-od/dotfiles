# Preference maintenance policy and pre-pull machine review

- Date: 2026-11-24
- Origin: Mac
- Kind: source
- Affected: Mac and RDI; agents maintaining this repo and all shared-policy harnesses
- Risk: review-required
- Activation: on-pull

## Changes

Agent instructions now define centralization as common look, feel, interaction preferences and agent behavior, not permission to alter system functionality. Every config-maintenance task must reassess existing splits, reconcile canonical source, and record machine impact before publishing. `docs/config-boundaries.md` records current common/split decisions and reasons to revisit them.

Added dated, structured machine notes and publication checks. **Sync CLI changed:** default `scripts/sync` now fetches/previews only. `--pull <full-reviewed-sha>` fast-forwards exactly that revision; `--apply <full-reviewed-sha>` also requests interactive apply. An unacknowledged/stale revision, dirty/divergent state, or missing/invalid notes for impactful incoming changes blocks an update.

No shell theme, startup order, PATH, package, runtime, provider, credential, service, security or infrastructure setting is changed by this task. No background synchronization service is installed.

## Machine status

At source preparation on 2026-11-24, the Mac's existing shared-policy links expose these instruction edits from the working checkout. The RDI had not pulled this source change at that observation point. Publishing alone does not establish receiving-machine application. This is a source/maintenance change, not a machine reconfiguration receipt.

## Other-machine review

**Review before pull:** shared instructions and maintenance scripts change with the checkout; already-running agents can cache old rules. The old `--apply` invocation without a revision no longer works. Python 3.11+ and Git are existing repo prerequisites; do not install/upgrade them automatically to satisfy this change. Check local overrides, Git work and the common/split register rather than treating centralization as a functional migration.

## Centralization review

Retained one instruction policy for all harnesses and the already shared identical AWS source. Reassessed shell/client splits: shell appearance remains a candidate for a later scoped comparison; zsh/Bash startup functionality must not be transplanted. Native client APIs, local auth/provider state, actual paths and independently provisioned services remain legitimate boundaries. This task changes maintenance policy, not those implementations.

## Validation

On the Mac, 11 note/schema/range tests, 8 pre-pull safety tests, 11 profile/source tests, and installed Pi 1.6.0 startup plus all six imported offline helper suites passed. Script syntax, workflow YAML parsing, publication-range validation and redacted secret scanning passed. The new commit's Mac/Linux CI result must be checked separately after publication; the earlier baseline run is not evidence for this change. No live MCP/model probe, system repair or runtime upgrade was part of validation.

## Receiving steps

For an older pull-first receiver, manually fetch and inspect this note with `git show <fetched-sha>:changes/2026-11-24-maintenance-and-prepull-review.md`, the incoming paths and policy/script diff; then fast-forward only that reviewed SHA. Once upgraded, run `./scripts/sync` for preview and `./scripts/sync --pull <full-reviewed-sha>` to accept. No chezmoi apply is needed just to receive these policy/scripts/notes. Reload/start harness sessions when ready; do not apply unrelated pending config diffs as part of this change.

## Rollback

Use a reviewed corrective/revert commit without discarding local edits. Restoring the old sync script also restores its pull-first behavior, so continue using explicit fetch/review and exact-SHA fast-forward rather than invoking it blindly. These changes require no credential reset, package downgrade, service restart or system rollback.
