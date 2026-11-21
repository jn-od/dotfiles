---
name: archive-transcribed-calendar-events
description: Archive every Google Calendar event that has an available meeting transcript into a private, event-ID-named Google Drive folder. Use when Pi needs to archive Google Meets, scan or backfill recent meetings, defer events whose transcripts are missing or delayed, copy Gemini transcript documents and any recordings, preserve all Calendar attachments in calendar-event.json, skip already processed events, or explicitly reprocess events without creating duplicate canonical folders.
compatibility: Pi with Google Calendar and Google Drive MCP tools available through codemode.
---

# Archive Transcribed Calendar Events

Archive eligible events from the user's primary Google Calendar into a private Drive hierarchy. Use Google Calendar and Google Drive MCP tools; do not download files locally when Drive can copy them server-side.

## Pi execution

Invoke with `/skill:archive-transcribed-calendar-events` for the default scan, or append a request such as `reprocess event <event-id>` or `archive meetings from 2026-10-01 through 2026-10-31`.

- Use `codemode` to discover tools with `searchTools(query, { namespace: "mcp__google_calendar" })` or namespace `mcp__google_drive`; inspect schemas with `describeTool(name)` before calling `tools.<name>(args)`. Do not use Codex-only tool names or agent interfaces.
- The configured connectors expose these operations; rediscover equivalents if schemas change:

  | Purpose | Tools |
  | --- | --- |
  | Calendar scan and full event details | `mcp__google_calendar__list_events`, `mcp__google_calendar__get_event` |
  | Drive readiness, folder contents, privacy | `mcp__google_drive__get_metadata`, `mcp__google_drive__list_folder`, `mcp__google_drive__list_permissions` |
  | Staging folder, server-side copies, JSON | `mcp__google_drive__create_folder`, `mcp__google_drive__copy_file`, `mcp__google_drive__create_file` |
  | Commit or rollback by renaming | `mcp__google_drive__rename_file` |
  | Read back JSON; recoverable cleanup | `mcp__google_drive__fetch_file`, `mcp__google_drive__delete_file` |

- Check both rejected calls and MCP `isError` results. Read `structuredContent` when present; otherwise parse the appropriate text content. Preserve the Calendar Event resource, not the MCP response wrapper, in `calendar-event.json`. Do not invent fields omitted by a connector.
- Calendar `list_events` currently caps `max_results` at 100 without a page token. Subdivide capped time ranges and deduplicate by occurrence-specific event ID: Calendar bounds select overlapping events, so adjacent queries can repeat them. If a range cannot be subdivided sufficiently, report an incomplete scan rather than claiming completeness. Drive `list_folder` uses `pageSize`, `pageToken`, and `nextPageToken`; consume every page.
- Set `parentFolderId` explicitly for copies and JSON creation, and the destination parent explicitly for folder creation. Use `create_file` with `mimeType: "application/json"` and `content: JSON.stringify(event, null, 2)`. Compare `copy_file`'s `originalFileId` with the selected source ID.
- For cleanup, call `delete_file` only with `permanent: false`. Never call Calendar mutation tools or Drive sharing tools. A `shared: false` metadata flag is not a substitute for listing permissions. If copyability, ownership, privacy, or another required verification cannot be established, stop or defer as specified below; never weaken the gate.
- If MCP tools require setup or authorization, load the `mcp-agent-auth` skill and delegate through `auth_subagent` to `mcp-manager`; do not perform authentication in the parent or read credentials. Resume archival only after verified access. Installing this skill alone does not authorize login or an archive run.
- Batch independent reads with `Promise.allSettled` and inspect every result. Keep per-event writes, commit, rollback, and verification ordered. Run only one archiver per destination: Drive names are not unique, and a re-list is not an atomic lock. Stop before commit if concurrency is suspected.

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
3. Drive metadata confirms every selected transcript source exists, is readable, and has `canCopy: true`.

No other attachment is required. A transcript-only event is ready and must be archived. Recordings and other attachments are optional.

Treat a missing transcript, a transcript attachment not yet added to Calendar, an inaccessible transcript URL/file ID, or a transcript with `canCopy` false as **deferred**, not processed and not failed. Create no folder, staging folder, JSON file, or copied file for a deferred event. Because no canonical event-ID folder exists, a later daily or on-demand invocation will examine it again automatically.

Classify a transcript as a Google document whose title contains `Notes by Gemini`, whose URL contains `meet_tnfm_calendar`, or which is explicitly returned as `meetingTranscriptUrl`. Prefer the explicit transcript URL, then a title/date match for the event. If several distinct transcript documents qualify, copy all of them with numeric suffixes.

Classify a recording when its MIME type starts with `video/` or its title contains `Recording`. Copy every distinct recording. Preserve every other Calendar attachment in the JSON but do not copy it unless the user asks.

Do not treat a URL pasted only in `description` as an attachment. Preserve description links in the JSON.

## Scan completely

1. Confirm the destination folder exists and is a folder.
2. List its permissions. Require exactly one owner permission for the acting user and no other user, group, domain, or anyone permission. Stop before writing if the destination is not private.
3. List every direct child of the destination, following pagination. Build an exact-name index of canonical event folders.
4. List primary-calendar events in the scan window. Follow pagination. If the Calendar MCP caps results without pagination, divide the window into smaller non-overlapping time ranges until every range is below the cap.
5. Fetch full details for every event before testing eligibility. Do not infer transcript or attachment presence from a list result.
6. Resolve Drive metadata for every selected transcript and every attached recording before any Drive write. Finish this read-only readiness gate for all candidates before creating the first staging folder. A missing recording does not defer a transcript-only event; an attachment classified as a recording but inaccessible or not copyable does defer the event to avoid an incomplete archive.

Use `[now - 30 days, now]` for the default rolling window, not the previous completed calendar month.

## Default incremental behavior

Use Drive state as the processing ledger; do not maintain a separate local state file.

- If exactly one destination child folder has the exact event ID name, treat the event as processed and skip it without changing anything.
- If no exact event-ID folder exists, process it as new.
- If more than one exact event-ID folder exists, stop for that event and report the duplicate legacy state. Do not guess which folder is canonical.
- Never use meeting title, date, transcript ID, or recording ID as the idempotency key.
- Re-list the destination immediately before committing a new folder to detect an archive committed since the initial scan. This check does not provide a distributed lock; follow the single-run restriction above.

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

Enter this workflow only after the event passes the complete read-only readiness gate, including transcript accessibility and copyability.

1. Create a staging folder under the destination named `.staging-<event-id>-<UTC-timestamp>`.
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

Reprocess only when the user explicitly asks to reprocess, refresh, replace, rerun, or force an already processed event. Never create a second canonical event folder. Apply the same read-only readiness gate first. If the current transcript is missing or not copyable, defer reprocessing and leave the existing canonical folder untouched.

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
- If a transcript is absent, delayed, inaccessible, or not copyable, classify the event as deferred and perform zero writes for that event. Report the exact event ID and reason; do not create a marker folder or state file.
- If an attached recording passes readiness checks but later fails during copying, do not archive a partial event. Trash staging and report the exact event ID and recording.
- If no recording or other attachment exists, archive the transcript and JSON. Record zero recordings in the completion report.
- Never count `.staging-*`, `.rollback-*`, `.failed-*`, or `.replaced-*` folders as processed state. Reconcile them using the interrupted-run recovery procedure before normal processing.

## Completion report

Report the scan window and counts for scanned, ready, deferred, created, skipped-as-already-processed, reprocessed, recovered, cleaned, and failed events. For each created or reprocessed event, link the canonical folder, transcript copies, recording copies, and `calendar-event.json`. State that permissions were verified owner-only. List each recovery or cleanup action, deferred event IDs with concise transcript-readiness reasons, skipped event IDs, and any preserved state requiring manual reconciliation.
