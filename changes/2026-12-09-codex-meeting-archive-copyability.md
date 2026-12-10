# Codex meeting archive copyability fallback

- Date: 2026-12-09
- Origin: Mac
- Kind: both
- Affected: Mac Codex archive skill; receiving Mac/RDI Codex installations when explicitly applied
- Risk: review-required
- Activation: manual

## Changes

User authorized testing Copy File and making the Google Meet archive workflow work. The Codex Drive metadata response omits canCopy even when requested. Missing capability metadata now permits one server-side copy per selected source into verified owner-only staging; explicit denial, inaccessible sources, full manifests, privacy checks, rollback and source preservation remain enforced. A successful copy is verified independently before canonical commit. No permission grants, connector registrations, endpoints, packages, runtimes or authentication settings change.

Add the previously unmanaged Codex skill, its existing JSON contract and existing UI metadata to the canonical dotfiles source. Retain the Pi-specific captured adapter unchanged. Add a temporary-home deployment test and document the connector boundary.

## Machine status

On 2026-12-09, an actual Drive copy of a transcript owned by another user succeeded. Readback showed the new document was owned only by the acting user in the owner-only staging folder. JSON upload and its Drive checksum were also verified. The updated Codex SKILL.md is applied directly on this Mac by the scoped repair action. The source copies are for future reviewed deployment. Pi, other Macs and RDIs are not changed or live-verified. The resumed archive run completed: 68 events scanned, 25 new canonical archives created with 27 transcript Docs, one recording and 25 JSON files; 20 existing archives skipped and 23 events without transcript attachments deferred. Every new folder and file passed owner-only permission checks and manifest verification. The completion report is separate and is not a processing ledger. Source changes remain uncommitted and unpushed; other machines are not deployed.

## Other-machine review

Requires connected Calendar reads and Drive folder/copy/upload/metadata/rename/trash operations. Source access, per-file copy permission, and owner-only destination privacy must still be checked on each run. This is a bounded staging fallback, not authority to bypass access denials or change sharing. Review receiving local skill edits before apply. No receiving-machine authentication or runtime parity is established.

## Centralization review

Retained: Pi/Codex tool adapters remain separate because the inspected Pi adapter targets different raw metadata, JSON creation, pagination and authentication APIs, but its current live behavior is unverified; equivalence is not verified. Codex behavior is now reconciled into dotfiles rather than a live-only fork. Deferred: extracting a common archival core until both current connector contracts can be verified without weakening either adapter. All other boundaries were reviewed for relevance and remain outside this archive repair. No system functionality was changed to force parity.

## Validation

Live Copy File, new-file metadata/parent/owner-only permission readback, and JSON upload/checksum checks passed on this Mac. The skill validator passed using an existing cached PyYAML dependency without installing packages. All four archive-skill deployment tests passed on temporary Mac/RDI homes, including source-exact deployment, references, idempotence, preserved local configuration and opt-out. The repository check passed its note, sync, profile/source, Codex preferences, RDI shortcut, Herdr and archive layers, then failed at the untouched Pi launcher's --version command with exit 126. The isolated Pi test failed identically outside the sandbox; no Pi repair was attempted. The publication-range note check and git diff --check passed. Copy source/original IDs are not exposed by the Codex result; the source ID is grounded by the actual copy request and source attachments are retained in JSON.

## Receiving steps

Review this note and the exact incoming revision before any pull. Preview sync normally; do not pull blindly or overwrite local differences. The new Codex skill source waits for explicit scoped apply; changing this checkout alone does not deploy it. Compare the receiving skill and rendered diff first. Existing Pi behavior and machine-local connector/auth settings must not be changed automatically. A new skill invocation loads the repaired instructions; no app restart or automatic archive run is prescribed.

## Rollback

Restore the previous Codex SKILL.md from the scoped repair backup, or review/reapply its prior source version. Keep a copy of local edits before replacement. Do not reset the repository or remove archives. Archive copies remain valid independently of a skill rollback; sources and pre-existing archives are untouched.
