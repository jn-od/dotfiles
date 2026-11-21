---
name: aws-agent-auth
description: Delegate AWS authentication and task-specific role/profile selection to an isolated subagent. Use before AWS access, for missing or expired SSO credentials, or when the correct AWS account/role is unclear.
---

Delegate to **aws_auth** ([agent definition](../../agents/aws-auth.toml)); keep authentication procedures and tool output in that subagent.

Pass the task, target machine, requested profile/role/account/region if supplied, environment, intended service/operation, and any observed error. Use fresh context when supported. If the custom role is unavailable, spawn a fresh **default** subagent instructed to read the definition and follow its `developer_instructions`; do not load the workflow into the parent.

Reuse the same subagent for that machine/SSO session, including follow-ups for another role. Forward required user replies; continue independent work. The subagent owns role selection, profile preparation, cached-session reuse, private approval delivery, bounded waits, and STS verification. Keep the bundled `scripts/aws-agent-auth.py` in place; the installed helper links to it.

Wait for verified **ready** before dependent AWS work. Use its returned profile and configuration path explicitly. Authentication does not establish service permissions or authorize resource changes. Relay concrete blockers or missing prerequisites; never substitute another account/role silently. If subagents are unavailable, report that blocker.
