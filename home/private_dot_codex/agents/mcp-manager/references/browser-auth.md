# Browser authorization

Open required OAuth pages in the user's browser. Browser suppression is a
callback-handling option, not a reason to leave required authorization unopened.
Use flags and command variants declared in the catalog; different providers
need not support the same CLI options.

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
   when several windows are connected. Request tool escalation when process
   visibility or IPC access is sandbox-restricted.
3. Invoke the helper with the exact authorization URL as one process argument
   and `VSCODE_IPC_HOOK_CLI` set for that invocation. The installed helper sends
   VS Code's `--openExternal` request to the connected local client. Do not
   install a graphical browser on the remote server for this flow.
4. For clients offering pasted-callback support, use the catalog's
   `auth.remote_commands` if localhost on the user's computer cannot reach the
   remote CLI. Immediately open that attempt's authorization URL through the
   helper. A suppressed CLI browser must not suppress this local browser request.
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

If a suppressed-browser process is already waiting, open its existing URL and
preserve the process. If normal mode cannot accept a callback from the user's
device, cancel that attempt and restart once with the catalog's remote command
variant. Use the replacement attempt's URL; do not reuse a cancelled/expired URL.

When neither local forwarding nor a usable browser opener is available, report
the concrete limitation and provide the exact authorization URL as a fallback.
Preserve the waiting process. Never treat opened pages or submitted callbacks
as proof of a completed login.
