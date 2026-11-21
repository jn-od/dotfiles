---
name: databricks-agent-auth
description: Delegate Databricks authentication to isolated subagents. Use for routine login, expired OAuth sessions, or first-time machine setup.
---

Delegate authentication; keep detailed procedures and tool output in the subagent.

- **Routine login/refresh:** `databricks_auth` ([definition](../../agents/databricks-auth.toml)).
- **Machine installation/configuration:** `databricks_auth_setup` ([definition](../../agents/databricks-auth-setup.toml)).

Spawn the selected role with the target machine/profile and requested outcome, using fresh context when supported. If named-role selection is unavailable, spawn a fresh subagent instructed to read the matching TOML and follow its `developer_instructions`; do not load that file in the main thread.

Reuse the existing subagent for that machine/profile and forward necessary user replies. Continue independent work while it runs. On `setup_required`, hand off to the setup role after the routine agent exits; expired sessions alone stay with routine auth. Relay required user actions, await results before dependent Databricks operations, and accept success only from verified `ready`. Return concise status; keep credentials and callback codes private. If subagents are unavailable, report the blocker.
