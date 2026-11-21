---
name: mcp-agent-auth
description: Delegate MCP installation, configuration, authorization, and verification to the mcp-manager subagent. Use for adding MCPs, MCP login, expired credentials, or setting up selected servers.
---

# Delegate MCP Setup and Authorization

Spawn one **mcp-manager** subagent using its [agent definition](../../agents/mcp-manager.toml).
Pass the user's verbatim request, authorized scope, working directory, catalog
override if supplied, and relevant browser/Remote-SSH context. The subagent owns
the catalog, setup/auth workflow, verification, and running login processes.

Reuse that subagent for follow-ups and forward callbacks or browser-approval
replies to it. Relay its questions and results; keep pending process ownership
with the same subagent. Do not run the workflow in the parent.

If the custom role is not exposed in the current session, spawn a **default**
subagent and tell it to read `developer_instructions` from the agent definition
and execute the request directly. Do not load the workflow into the parent.
