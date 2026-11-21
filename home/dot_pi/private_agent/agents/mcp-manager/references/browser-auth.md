# Browser authorization

Use flags declared in the catalog; different providers need not support the same
CLI options. For Pi, use `pi mcp login <server> --timeout 300` both locally and
remotely. Pi MCP login has no `--no-browser` flag and opens the page itself.
A terminal/PTY also accepts a pasted redirect URL; a non-TTY process can complete
only through its loopback callback. Preserve the login process while waiting.

For a user-authorized MCP task, necessary routine login/re-authentication for
requested, already-configured servers uses the manager's default permission:
no redundant conversational approval, appropriate Pi/Codex client, subagent
execution only. Required provider/browser consent must still be honored. This
is not permission for expanded access scopes, credential deletion, config
changes, unrelated servers, or Slack writes; explicit task restrictions prevail.

## Persistent MCP login process

Pi bash calls do not expose persistent stdin handles. Use the bundled helper
`~/.pi/agent/agents/mcp-manager/scripts/login.py` (resolve the resource root via
`PI_CODING_AGENT_DIR`). It uses a detached PTY and private state, not a second
model or credential store. It keeps running when a bash observation or subagent
turn ends. Commands, executed in the delegated working directory:

- `python3 /absolute/path/to/login.py start SERVER --timeout 300`
- `python3 /absolute/path/to/login.py status HANDLE`
- `python3 /absolute/path/to/login.py input HANDLE` with the full redirect URL
  and newline on stdin, never in argv or interpolated into a shell command.

Add `--local` to start only for a selected project-local registration. The helper
respects `PI_CODING_AGENT_DIR`, returns a stable handle per config/server, and
reuses an existing attempt. `--retry` starts a new attempt only if no owner is
live; use it only after confirmed failure/expiry and authorized retry. Never
retry a saved login merely because the current MCP connection is stale.

Exit 2 means starting/running/input delivered; exit 0 means the login command
completed with zero exit status; exit 1 means failed/interrupted. Inspect
`output_tail` privately for explicit success/error and the existing authorization
URL. Input delivery is not proof of successful login. Do not forward raw output
or callback URLs to the parent. Return the handle and concise requested action;
resume the same owner after the reply. End-to-end probe verification is separate.
A terminal subagent turn may report pending approval; the login keeps running.

### Catalog entries using Codex

Use `python3 /absolute/path/to/login.py start SERVER --client codex --timeout 300`.
The helper executes exactly `codex mcp login SERVER`; `--timeout` limits the
helper's ownership window and is not passed to Codex. It resolves registration
identity from `CODEX_HOME/config.toml` (default `~/.codex/config.toml`), keeping
Pi and Codex handles separate. Use the same `status`/`input` handle on follow-ups;
never launch a duplicate login while its owner is alive. Do not add unsupported
Pi flags, copy credentials between clients, or claim Codex login authenticated
Pi. Codex CLI help determines whether manual callback input is supported; do
not assume Pi's pasted-redirect behavior applies. Use the normal local browser
launch, or forward this same process's existing authorization URL remotely.

## VS Code Remote-SSH: user's local browser

Use VS Code's remote browser-forwarding helper to open the page on the user's
local computer. A missing server-side browser or `DISPLAY` does not imply local
browser launch is unavailable.

1. Prefer the session's `BROWSER` helper and `VSCODE_IPC_HOOK_CLI` socket. The
   helper is normally under `~/.vscode-server/cli/servers/*/server/bin/helpers/browser.sh`
   or the older `~/.vscode-server/bin/*/bin/helpers/browser.sh` layout.
2. If the agent shell stripped these variables, recover only these settings
   from this user's running VS Code terminal/client processes. Match the current
   workspace or inherited session. Do not guess from socket modification times
   when several windows are connected. If process visibility or IPC access is
   restricted, report it rather than inventing a tool-escalation parameter.
3. Invoke the helper with the exact authorization URL as one process argument
   and `VSCODE_IPC_HOOK_CLI` set for that invocation. The installed helper sends
   VS Code's `--openExternal` request to the connected local client. Do not
   install a graphical browser on the remote server for this flow.
4. If localhost on the user's computer cannot reach the remote CLI, run the
   same catalog `auth.commands` under a persistent PTY so Pi accepts a pasted
   callback. Immediately open that attempt's authorization URL through the helper.
   Do not add Codex's `--no-browser` option to a Pi command.
5. Prefer automatic completion: after opening the tab, poll the same login
   process before requesting manual input. If automatic completion is unavailable
   and the CLI requests it, ask for the full redirect URL from the address bar,
   even if the localhost page fails to load. Feed it to the same process's stdin.

A successful IPC request establishes that local browser opening was requested;
do not claim the page visibly loaded without inspection or user confirmation.

## Other browser environments

Use the CLI's normal browser launch on a local desktop. In a managed cloud
desktop, follow the cloud-desktop skill when available to open the exact URL in
shared Chrome and show the Desktop panel when the user needs to act. Let the
user enter credentials, complete MFA, or approve access; pause agent input during
takeover.

If a process is already waiting, open its existing URL and preserve the process.
If normal mode cannot accept a callback from the user's device because it lacks
a terminal, cancel that attempt and restart once under a persistent PTY using
the same catalog command. Use the replacement attempt's URL; do not reuse a
cancelled/expired URL.

When neither local forwarding nor a usable browser opener is available, report
the concrete limitation and provide the exact authorization URL as a fallback.
Preserve the waiting process. Never treat opened pages or submitted callbacks
as proof of a completed login.
