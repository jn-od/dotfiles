# Authentication requests use the active private conversation

- Date: 2026-11-30
- Origin: RDI; Ubuntu workspace at /home/ubuntu (configured profile: rdi)
- Kind: both
- Affected: local Codex, Pi and shared-policy harnesses; Mac/RDI receivers after review and application
- Risk: review-required
- Activation: mixed

## Changes

Changed the user-authorized auth delivery preference: links and required actions default to the active private conversation, with subagents relaying through the parent. Another delivery channel, including Slack, requires an explicit request for that authentication attempt. Removed the standing self-DM preference, chat-fallback consent gates, Slack reconnection for delivery, and Slack callback polling from the Codex AWS/Databricks and Pi AWS definitions.

The common policy is in `shared/AGENTS.md`; the parent presents the action request before waiting for approval. Service-specific login, account selection, session reuse, bounded waits, identity checks and validated Databricks callback input remain in their existing workflows. Pi now returns a pending approval link in its final turn report because its runner does not expose progress messages to the parent. The detached login stays alive for the same handle to observe/resume.

Preserved the three exact imported definitions under `imports/*/original/` and adapted provenance checks to use those originals. Helpers still expose their existing optional `slack_message` payloads; payload creation does not send a message. No separate notification service was added.

## Machine status

On 2026-11-30, updated the canonical source and exactly three installed files: `~/.codex/agents/aws-auth.toml`, `~/.codex/agents/databricks-auth.toml`, and `~/.pi/agent/agents/aws-auth.md`. Their bytes match the source. All four user-level instruction aliases resolve to the changed shared policy; this session received that policy update. Copies of the three prior installed definitions were saved privately under `/tmp` before editing.

Other running sessions and saved Pi auth handles may retain old prompts. No login, Slack send, credential change, MCP reconnection or other machine application was performed. Mac/RDI receiving machines have not been verified or changed by this task. Publishing this source does not apply it on receiving machines.

## Other-machine review

Review the common policy and the three adapted definitions before pulling. Shared policy links change as soon as the checkout changes; rendered definitions require explicit application. Keep the checkout and existing `~/.agents/AGENTS.md` link available because the definitions read the common policy. No new package or integration is required.

Existing Pi auth handles save their system prompts; reload alone does not replace them. Preserve any pending login's current owner rather than starting a competing attempt. Use a new Pi parent session for future auth attempts and a new Codex session to reload agent definitions. Chat delivery does not provide a separate out-of-conversation notification.

## Centralization review

Centralized the previously repeated channel preference in the one shared user policy. Retained Pi/Codex dispatch and pending-turn adapters because only Pi's final turn report crosses its runner boundary. Retained AWS device approval and Databricks localhost callback handling because those protocols differ. Existing helper code, CLI/provider state, MCP registrations/endpoints and unrelated shell/client boundaries remain outside this preference change.

## Validation

Verified the installed copies match source, all shared instruction aliases resolve correctly, the two changed TOML definitions parse, and the diff has no whitespace errors. Offline repository checks passed across the initial run and affected-layer retries: 11 change-note tests, 8 sync tests, 13 profile/source tests, and installed Pi 1.5.2 startup with all six nested offline suites. The two final delivery-policy/Pi-handoff regressions passed after review refinements. Independent test review found the coverage sufficient without redundant cases or new fixtures. Publication-range note validation against HEAD passed.

The initial installed-Pi check failed because the asdf Node shim could not resolve under the isolated temporary HOME. Retrying with the existing Node binary directory on that test invocation's PATH passed; no installation, persistent PATH edit or runtime version change was needed. Before publication, the redacted repository secret scan passed using Gitleaks 8.30.1 from its official release, checked against the published SHA-256 and extracted under `/tmp`; no system package was installed. No live authentication or Slack notification behavior was tested.

## Receiving steps

Run the repository sync preview and review the exact fetched revision, this note, local differences and activation timing before accepting that revision. Apply only the three reviewed agent definition targets if their local diffs are understood; do not apply unrelated pending configuration. Start fresh harness sessions for future auth attempts after any existing attempt finishes. Do not reset credentials or change MCP registrations to activate this preference.

## Rollback

Use a reviewed corrective commit restoring the prior policy and three definitions, then explicitly apply only the affected definition targets and start fresh sessions. On this workspace the pre-edit definition copies under `/tmp` can support a reviewed local restoration. Preserve other edits and pending login ownership. Restoring the old definitions also restores their prior Slack self-DM defaults; it needs no credential deletion or service change.
