---
name: archive-transcribed-calendar-events
description: Archive every Google Calendar event that has an available meeting transcript into a private, event-ID-named Google Drive folder. Use when Codex needs to scan or backfill recent meetings, defer events whose transcripts are missing or delayed, copy Gemini transcript documents and any recordings, preserve all Calendar attachments in calendar-event.json, skip already processed events, or explicitly reprocess events without creating duplicate canonical folders.
---

# Archive Transcribed Calendar Events

Archive eligible events from the user's primary Google Calendar into a private Drive hierarchy. Use Google Calendar and Google Drive MCP tools; do not download files locally when Drive can copy them server-side.

## Codex connector execution

- Discover available Google Calendar and Google Drive operations and inspect their schemas. Use Drive file operations for native Docs too; a separate Docs-content connector is not required for copies.
- Calendar batch reads may return fewer events than requested. Check returned occurrence IDs and fetch every missing detail; do not assume the requested batch size was honored.
- Read the actual tool result, including `isError` and the structured success value. A listed operation or OAuth scope is not proof it executed.
- Preserve the Calendar Event resource, not the MCP wrapper. Convert connector snake_case fields to standard Calendar names and nesting, including `iCalUID`, attachment `fileId/fileUrl/mimeType`, `responseStatus`, `useDefault`, and `start/end/originalStartTime` date objects. Omit unavailable fields and display-only aliases; retain all original source attachments.
- When raw JSON creation is unavailable, write UTF-8 JSON in a scratch directory and upload it with MIME type `application/json`, filename `calendar-event.json`, and the staging parent ID. Parse locally and compare a returned Drive checksum with the exact uploaded bytes when available; otherwise read back and parse the remote JSON. Never count an empty text extraction as proof of an empty JSON file.
- For file fetches, set `include_base64: false` unless inline bytes are explicitly needed. Prefer metadata/checksum verification when sufficient. Do not download recordings that Drive can copy server-side.

## Fixed defaults

- Destination folder ID: `1XOe5CaUwfzGbe9KkimqUiO1VxBJs1eue`
- Destination folder link: `https://drive.google.com/drive/folders/1XOe5CaUwfzGbe9KkimqUiO1VxBJs1eue`
- Calendar: `primary`
- Scan window: the most recent 30 days, from `now - 30 days` through `now`
- Canonical subfolder name: the exact occurrence-specific Google Calendar event `id`
- Metadata filename: `calendar-event.json`

Honor user-supplied calendar, date-range, or destination overrides. Continue to use the event ID as the identity key unless the user explicitly changes that convention.

## Eligibility and artifact classification

Retrieve each candidate with Calendar `events.get` or the equivalent detailed MCP operation. An event is ready for processing only when:

1. It is not cancelled.
2. Its Calendar `attachments[]` contains a transcript document.
3. Drive metadata confirms every selected transcript source exists and is accessible. If `canCopy` is exposed, require it to be true. If it is omitted, use the staged-copy verification below; omission is not evidence of denial.

No other attachment is required. A transcript-only event must be archived once its copies pass verification. Recordings and other attachments are optional.

### Copyability verification

- Use an explicit per-file `canCopy: false` as a denial: defer the event before writing. Never override a permission denial or broaden sharing.
- A missing `canCopy` field means **unknown**, not false. A connector may accept a fields selector but omit this capability from its normalized response. Do not require an unavailable field or infer copyability from writer/owner/share roles.
- After the complete read-only gate for all candidates, an otherwise eligible event with unknown copyability may enter **private staging**. Verify the staging folder is owner-only before placing files in it. Attempt each selected server-side copy once into that folder.
- A successful copy plus independent readback establishes copyability for that source in this run. Verify a new file ID, expected MIME type and name, staging parent, readability, and owner-only permissions. Compare the source/original ID when the connector exposes it. Do not reuse one source's success as proof for another source.
- Commit only after **every** selected transcript and recording, the JSON contract, and privacy checks pass. Do not leave or count a partial archive as processed.
- If a copy is denied or a source has disappeared, trash only this run's staging material and defer the event. For transport/unknown failures, report failure after safe cleanup; do not blindly retry a possibly completed write. Preserve any existing canonical archive. Report the verification method and any failed cleanup.


Treat a missing transcript, a transcript attachment not yet added to Calendar, an inaccessible transcript URL/file ID, or an explicit `canCopy: false` as **deferred**, not processed and not failed. When known during preflight, create no folder, staging folder, JSON file, or copied file. A denial discovered only by the permitted staged-copy check requires cleanup of that run’s staging folder before deferral. Because no canonical event-ID folder exists, a later daily or on-demand invocation will examine it again automatically.

Classify a transcript as a Google document whose title contains `Notes by Gemini`, whose URL contains `meet_tnfm_calendar`, or which is explicitly returned as `meetingTranscriptUrl`. Prefer the explicit transcript URL, then a title/date match for the event. If several distinct transcript documents qualify, copy all of them with numeric suffixes.

Classify a recording when its MIME type starts with `video/` or its title contains `Recording`. Copy every distinct recording. Preserve every other Calendar attachment in the JSON but do not copy it unless the user asks.

Do not treat a URL pasted only in `description` as an attachment. Preserve description links in the JSON.

## Scan completely

1. Confirm the destination folder exists and is a folder.
2. List its permissions. Require exactly one owner permission for the acting user and no other user, group, domain, or anyone permission. Stop before writing if the destination is not private.
3. List every direct child of the destination, following pagination. Build an exact-name index of canonical event folders.
4. List primary-calendar events in the scan window. Follow pagination. If the Calendar MCP caps results without pagination, divide the window into smaller non-overlapping time ranges until every range is below the cap.
5. Fetch full details for every event before testing eligibility. Do not infer transcript or attachment presence from a list result.
6. Resolve Drive metadata for every selected transcript and every attached recording before any Drive write. Finish this read-only gate for all candidates before creating the first staging folder. Defer missing/inaccessible sources and explicit copy denials. Keep omitted copyability as pending staged-copy verification, not a reason to stop the run. A missing recording does not defer a transcript-only event; an attached recording that is inaccessible or explicitly not copyable defers the event to avoid an incomplete archive.

Use `[now - 30 days, now]` for the default rolling window, not the previous completed calendar month.

## Default incremental behavior

Use Drive state as the processing ledger; do not maintain a separate local state file.

- If exactly one destination child folder has the exact event ID name, treat the event as processed and skip it without changing anything.
- If no exact event-ID folder exists, process it as new.
- If more than one exact event-ID folder exists, stop for that event and report the duplicate legacy state. Do not guess which folder is canonical.
- Never use meeting title, date, transcript ID, or recording ID as the idempotency key.
- Run only one archiver per destination. Re-list immediately before commit to detect a competing canonical folder; Drive names are not unique, so this is not an atomic lock. Stop before commit if concurrency is suspected.

## Recover interrupted runs before processing

Before normal eligibility processing, reconcile temporary folders named `.staging-*`, `.rollback-*`, `.failed-*`, and legacy `.replaced-*`. Group them by the embedded exact event ID. Treat `.replaced-*` as `.rollback-*`.

Use a two-hour concurrency grace period based on folder creation or modification time. Do not modify a temporary folder newer than two hours; stop processing that event and report a possible concurrent run. For older temporary folders:

1. Re-list the destination and require at most one canonical folder, one rollback folder, one staging folder, and one failed folder for an event ID. If any category has duplicates, preserve everything and report manual reconciliation rather than guessing.
2. If no canonical folder exists and one rollback folder exists, restore the rollback folder to the exact event ID first. Validate its `calendar-event.json`, folder identity, contents, readability, and owner-only permissions. Do not trash any other temporary folder until restoration succeeds.
3. If a canonical folder and rollback folder both exist, fully validate the canonical archive against its `calendar-event.json` and, when the Calendar event remains available, the current event's expected transcript/recording manifest. If validation succeeds, move the rollback folder to recoverable Trash. If validation fails, rename the canonical folder to `.failed-<event-id>-<UTC-timestamp>`, restore the rollback folder to the exact event ID, verify restoration, and trash only the failed replacement after restoration succeeds.
4. If a canonical folder exists without rollback and validates successfully, trash stale staging and failed folders. If the canonical folder does not validate, preserve all material and report manual reconciliation.
5. If no canonical or rollback folder exists, trash stale staging as incomplete so the event can be rebuilt normally. Trash a stale failed folder only when a complete canonical archive exists; if it is the sole remaining artifact, preserve it and report manual reconciliation.
6. Re-list the destination after every recovery action. Require exactly one valid canonical folder or none, as appropriate, and no temp folder that was reported as cleaned.

Never permanently delete recovery material. Prefer restoring a known prior canonical archive over promoting staging or failed material. Never promote a staging or failed folder directly to canonical during startup recovery; rebuild from current Calendar and Drive sources instead.

## Process a new event

Enter this workflow only after the complete read-only gate: all selected sources are accessible and none explicitly denies copying. Resolve any unknown copyability through verified staging copies before commit.

1. Create a staging folder under the destination named `.staging-<event-id>-<UTC-timestamp>`. Independently verify its owner-only permissions before copying.
2. Copy each selected source transcript into staging with the name `YYYY-MM-DD - <sanitized-summary> - Transcript`. Add ` 2`, ` 3`, and so on before the extension-equivalent suffix when needed.
3. Copy each recording into staging with the name `YYYY-MM-DD - <sanitized-summary> - Recording.<extension>`. Add numeric suffixes for multiple recordings. Preserve the source MIME type.
4. Read [references/calendar-event-json.md](references/calendar-event-json.md) completely and create `calendar-event.json` in staging.
5. Verify staging contains the JSON, every expected transcript, and every expected recording. Verify each copy's source/original file ID when the tool exposes it.
6. List permissions on the staging folder and every created file. Require exactly the acting user as owner and no other permissions. Never share the copies. If privacy cannot be established, trash staging and report the failure.
7. Re-list destination children. If the canonical event-ID folder now exists, trash staging and skip the event.
8. Rename staging to the exact event ID.
9. Verify there is exactly one canonical event-ID folder and that it remains private.

Sanitize a summary for filenames by replacing `/`, `\\`, `:`, `*`, `?`, `\"`, `<`, `>`, and `|` with spaces, collapsing repeated whitespace, and trimming. Do not sanitize the canonical folder name.

## Explicit reprocessing

Reprocess only when the user explicitly asks to reprocess, refresh, replace, rerun, or force an already processed event. Never create a second canonical event folder. Apply the same read-only gate and staged-copy fallback. If a required source is missing, inaccessible, or copying is denied, defer and leave the existing canonical folder untouched. Unknown copyability may be tested only in separate owner-only staging; it never permits an early mutation of the old archive.

Treat reprocessing as a two-phase replacement with rollback:

### Phase 1: prepare without touching the existing archive

1. Record the existing canonical folder ID and list its direct contents. Do not rename, move, edit, empty, overwrite, trash, or delete that folder or any file inside it.
2. Build the replacement in a separate staging folder using the current Calendar event and current source attachments.
3. Create an expected manifest containing `calendar-event.json`, every selected transcript copy, and every selected recording copy, including expected MIME types and source/original file IDs.
4. Verify staging against the manifest: require exactly the expected files, successfully parse the JSON, validate the JSON contract, confirm every copy, and confirm owner-only permissions on the staging folder and every file.
5. Re-fetch or list every staged file to prove it is readable. If any Phase 1 check fails, trash only staging and leave every pre-existing entry unchanged.
6. Re-list the destination and require exactly the same zero or one canonical folder observed at the start. Stop safely if the canonical folder changed or if more than one exists.

At the end of Phase 1, the replacement is confirmed buildable and complete, but the existing archive must still be fully intact and canonical.

### Phase 2: commit with rollback

1. If no canonical folder existed, rename staging to the exact event ID and verify it as a normal new event.
2. If one canonical folder existed, rename that intact folder to `.rollback-<event-id>-<UTC-timestamp>`. Renaming is the first allowed mutation to the old archive; do not trash or delete it.
3. Rename staging to the exact event ID.
4. If the staging rename fails, immediately rename the rollback folder to the exact event ID, verify restoration, and trash staging.
5. Independently verify the new canonical folder again against the full manifest, JSON contract, parent folder, exact canonical name, and owner-only permissions. Also require exactly one exact canonical event-ID folder.
6. If post-commit verification fails, rename the failed new canonical folder to `.failed-<event-id>-<UTC-timestamp>`, rename the rollback folder back to the exact event ID, verify restoration, and then trash only the failed replacement.
7. Only after post-commit verification succeeds completely may the rollback folder be moved to Trash without permanent deletion.
8. Verify the trashed rollback folder is no longer an active child and the new canonical folder remains complete and private.

Never reuse, clear, merge into, overwrite files within, or individually delete entries from the old canonical folder. No pre-existing folder or file may be trashed or deleted until the replacement is canonical and has passed the complete second verification. Permanent deletion is forbidden.

## Failure handling

- Leave source Calendar events and source Drive files unchanged.
- Use recoverable Trash operations, never permanent deletion.
- On a source-copy failure, trash the incomplete staging folder and leave any canonical folder untouched.
- If a transcript is absent, delayed, inaccessible, or explicitly not copyable during preflight, defer with zero writes for that event. If a denial is discovered by the staged-copy fallback, clean only that run’s staging folder, then defer. Report the exact event ID and reason; do not create a marker folder or state file.
- If an attached recording passes readiness checks but later fails during copying, do not archive a partial event. Trash staging and report the exact event ID and recording.
- If no recording or other attachment exists, archive the transcript and JSON. Record zero recordings in the completion report.
- Never count `.staging-*`, `.rollback-*`, `.failed-*`, or `.replaced-*` folders as processed state. Reconcile them using the interrupted-run recovery procedure before normal processing.

## Completion report

Report the scan window and counts for scanned, ready, deferred, created, skipped-as-already-processed, reprocessed, recovered, cleaned, and failed events. For each created or reprocessed event, link the canonical folder, transcript copies, recording copies, and `calendar-event.json`. State that permissions were verified owner-only. List each recovery or cleanup action, deferred event IDs with concise transcript-readiness reasons, skipped event IDs, and any preserved state requiring manual reconciliation.
