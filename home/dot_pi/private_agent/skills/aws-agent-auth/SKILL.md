---
name: aws-agent-auth
description: Delegate AWS authentication and task-specific role/profile selection to an isolated subagent. Use before AWS access, for missing or expired SSO credentials, or when the correct AWS account/role is unclear.
compatibility: Pi auth-subagents extension, Python 3 on macOS/Linux, and AWS CLI v2.
---

# Delegate AWS Authentication

Use Pi's **auth_subagent** tool with agent **aws_auth**
([definition](../../agents/aws-auth.md)). Keep authentication procedures and
raw tool output in that subagent; do not read/run its workflow in the parent.

1. Call `auth_subagent` with `action: "list"` and reuse the handle for the same
   machine/SSO session. Otherwise call `action: "start"`, `agent: "aws_auth"`, a
   stable `key` identifying that machine/SSO session, and the working directory.
   Pass the task verbatim, authorized scope, target machine, requested
   profile/role/account/region/config file, environment, intended
   service/operation, observed error, and browser/delivery context. New handles
   start with fresh context, not the parent's conversation.
2. Continue independent work. Use `status` or bounded `wait` (at most 50 seconds)
   on that handle. An observation timeout or Escape does not cancel its process.
   A repeated `start` for the same key does not send another task.
3. Once its turn completes, forward user replies/follow-ups with `resume`,
   `handle`, and `task`. Reuse this handle for other roles on that session;
   do not start another agent/login to get around a pending request. If it
   returns pending approval, retain its request_id and ownership; use a bounded
   resume/poll follow-up on the same handle to observe approval automatically.
4. Wait for an explicit freshly verified **ready** report before dependent AWS
   work. A completed subagent turn is not AWS readiness. Use the returned
   profile and configuration path explicitly. Authentication does not establish
   service permissions or authorize resource changes. Relay concrete blockers;
   never substitute another account/role silently.

The subagent owns role selection, minimal profile preparation, cached-session
reuse, private approval delivery, bounded waits, and STS verification. Keep
[scripts/aws-agent-auth.py](scripts/aws-agent-auth.py) in place; the helper at
`~/.local/bin/aws-agent-auth` links to it.

Pi invocation: `/skill:aws-agent-auth`; reload with `/reload` after edits.
`PI_CODING_AGENT_DIR` replaces `~/.pi/agent`. If **auth_subagent** is unavailable,
report the missing extension and request `/reload` or a new Pi session. Do not
run authentication in the parent or invoke Codex's spawn tools.
