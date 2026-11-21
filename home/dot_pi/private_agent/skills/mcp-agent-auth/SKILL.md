---
name: mcp-agent-auth
description: Delegate MCP installation, configuration, authorization, and verification to the mcp-manager subagent. Use for adding MCPs, MCP login, expired credentials, or setting up selected servers.
compatibility: Pi auth-subagents extension and Python 3 on macOS/Linux.
---

# Delegate MCP Setup and Authorization

Use Pi's **auth_subagent** tool with agent **mcp-manager**
([definition](../../agents/mcp-manager.md)). Pass the user's verbatim request,
authorized scope, working directory, catalog override if supplied, and relevant
browser/Remote-SSH context. The subagent owns its catalog, setup/auth workflow,
verification, and running login processes. Do not load/run that workflow in the
parent.

## Default routine-authentication permission

Within a user-authorized MCP task, delegate necessary login/re-authentication
for the requested, already-configured servers without redundant conversational
approval. The subagent may use the appropriate Pi or Codex client, including a
configured companion needed by the task; authentication is never executed by
the parent. Preserve exact client commands and independent credential stores.

Include this scoped permission in every `start` and `resume` task, outside the
unchanged verbatim user request. This also updates permission context for
existing handles whose saved agent prompts predate this rule. If the child asks
only for this already-granted routine permission, resume the same handle with
the rule rather than asking the user again.

This default excludes unrelated servers, installation/enabling, arbitrary
config changes, expanded access scopes, credential deletion/logout, and Slack
writes. Honor explicit install-only, no-login, verification-only, and client
restrictions. Required provider/browser consent must still be honored; relay
genuine consent requests or operations outside the authorized scope. Resource
edits alone do not initiate live authentication.

## Dispatch and follow-ups

- Use `action: "list"` to find an existing handle for the same scope. Otherwise
  use `action: "start"`, `agent: "mcp-manager"`, `task`, `cwd`, and a stable `key`
  for that scope. New handles have fresh, isolated context.
- Use `status` or bounded `wait` (0–50 seconds) on the returned `handle`;
  continue independent work. Observation timeout/Escape/reload does not kill
  the login. Repeating `start` with the same key does not resubmit the request.
- After the turn completes, reuse it with `action: "resume"`, `handle`, and
  `task` for follow-ups, callbacks, or browser-approval replies. Forward replies
  unchanged without echoing callback URLs. Keep pending process ownership with
  that subagent; do not spawn a replacement or start a second login.
- Relay genuine provider-consent/out-of-scope questions and per-server
  installation/authentication evidence; do not re-ask for default routine permission.
  A completed turn or saved login is not necessarily verified tool access.

The catalog is now agent-owned at
[agents/mcp-manager/mcps.yaml](../../agents/mcp-manager/mcps.yaml).
Adding/editing these resources does not authorize live MCP setup or login.

Pi invocation: `/skill:mcp-agent-auth`; run `/reload` after editing resources.
`PI_CODING_AGENT_DIR` replaces `~/.pi/agent`. If **auth_subagent** is missing,
report that blocker and request `/reload` or a new Pi session; do not fall back
to a nonexistent Codex default/spawn-agent interface or execute auth in the parent.
