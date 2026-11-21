---
name: name-session
description: Name or rename Codex sessions and tasks with very brief lowercase, hyphen-separated titles. Use when choosing a session title or when the user requests session naming or renaming.
---

Choose a title from the session's main task or outcome.

- Use 1–3 meaningful words; prefer two.
- Use lowercase letters, with digits only when needed. Separate words with single hyphens.
- Exclude spaces, underscores, other punctuation, and leading or trailing hyphens.
- Omit filler such as "session", "chat", and "help", plus dates unless essential.
- Keep enough meaning to distinguish the task. Examples: `fix-login`, `aws-auth`, `pricing-review`.

For a rename request, call `mcp__codex_tui__set_thread_title` with the chosen `title`. Omit `threadId` for the current session. For another session, identify it with `list_threads` and, if needed, `read_thread`; use its returned ID. Clarify only if the target remains ambiguous.

When the user has requested a new session, supply the chosen name through the creation tool's `title` argument. Do not create a session solely to name it.

For suggestions only, return the title without renaming. After applying a title, confirm briefly only when the tool reports success. If renaming is unavailable or fails, provide the title and state that it was not applied.
