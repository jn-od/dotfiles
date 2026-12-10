# Calendar event JSON contract

Create a UTF-8 `application/json` file named `calendar-event.json`. Pretty-print with two-space indentation and validate it by parsing before committing the folder.

## Source-of-truth rules

- Model the file on the Google Calendar API v3 Event resource returned for the occurrence-specific event ID.
- Preserve every field available from the detailed Calendar response.
- Use standard Calendar field names and nesting.
- Omit fields unavailable from the connector; never invent values.
- Keep original source attachment IDs and URLs in `attachments[]`. Do not replace them with archive-copy IDs.
- Preserve every Calendar attachment, including files that are not copied.
- Preserve the original event description. Do not promote description-only URLs into `attachments[]`.
- Do not add custom archive bookkeeping fields to the Event resource.

## Expected shape

Include these fields when the Calendar response provides them:

```json
{
  "kind": "calendar#event",
  "etag": "...",
  "id": "occurrence-specific-event-id",
  "status": "confirmed",
  "htmlLink": "https://www.google.com/calendar/event?...",
  "created": "RFC3339 timestamp",
  "updated": "RFC3339 timestamp",
  "summary": "Meeting title",
  "description": "Original description",
  "location": "Original location",
  "creator": {
    "email": "creator@example.com",
    "displayName": "Creator"
  },
  "organizer": {
    "email": "organizer@example.com",
    "displayName": "Organizer"
  },
  "start": {
    "dateTime": "RFC3339 timestamp",
    "timeZone": "IANA time zone"
  },
  "end": {
    "dateTime": "RFC3339 timestamp",
    "timeZone": "IANA time zone"
  },
  "recurringEventId": "series-event-id",
  "originalStartTime": {
    "dateTime": "RFC3339 timestamp",
    "timeZone": "IANA time zone"
  },
  "iCalUID": "...@google.com",
  "attendees": [
    {
      "email": "attendee@example.com",
      "displayName": "Attendee",
      "organizer": false,
      "self": false,
      "resource": false,
      "responseStatus": "accepted"
    }
  ],
  "conferenceData": {
    "conferenceId": "abc-defg-hij",
    "conferenceSolution": {
      "name": "Google Meet"
    },
    "entryPoints": [
      {
        "entryPointType": "video",
        "uri": "https://meet.google.com/abc-defg-hij",
        "label": "meet.google.com/abc-defg-hij"
      }
    ]
  },
  "attachments": [
    {
      "fileId": "drive-file-id",
      "title": "Attachment title",
      "mimeType": "application/vnd.google-apps.document",
      "fileUrl": "https://docs.google.com/document/d/drive-file-id/edit"
    }
  ],
  "reminders": {
    "useDefault": true
  },
  "sequence": 0,
  "eventType": "default"
}
```

All properties shown are conditional except `id`. Retain additional Event-resource fields returned by Calendar even when they are not in this example.

## Validation

Before folder commit:

1. Parse the finished text as JSON.
2. Require the top-level `id` to equal the canonical folder name.
3. Require `attachments` to include the selected transcript source file ID and every source attachment returned by Calendar.
4. Require each attachment entry to retain its original `fileId`, `title`, `mimeType`, and `fileUrl` whenever supplied by Calendar or resolvable without inference through Drive metadata.
5. Require source transcript and recording IDs in JSON to differ from the newly created private copy IDs.
