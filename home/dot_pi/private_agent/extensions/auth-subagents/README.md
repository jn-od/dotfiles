# Pi authentication subagents

Pi adaptation of the downloaded Codex `aws_auth` and `mcp-manager` workflows.
No Pi version lock or npm dependency installation. Upgrade Pi normally; run
`python3 tests/test_pi_runtime.py` from the dotfiles repo to check the installed
release, and update these extensions when an API changes rather than downgrade Pi.

## Activate

Run `/reload` or start a new Pi session. Use:

- `/skill:aws-agent-auth <AWS task/profile/account context>`
- `/skill:mcp-agent-auth <install/authorize request and server subset>`

Both skills route through the `auth_subagent` extension tool. The parent sends
only the delegated request/context, not its conversation or authentication
procedures. The child inherits the dispatching model/thinking level and the OS
environment. It uses Pi's normal model/MCP configuration and credential stores.
Skills are not advertised in children, preventing recursive auth delegation.

## Resources

Relative to `${PI_CODING_AGENT_DIR:-~/.pi/agent}`:

```text
agents/aws-auth.md                         AWS workflow
agents/aws-auth/references/roles.md         Imported routing evidence (not entitlements)
agents/mcp-manager.md                      MCP workflow
agents/mcp-manager/mcps.yaml                Pi server catalog; same 11 imported endpoints/probes
agents/mcp-manager/references/browser-auth.md
agents/mcp-manager/scripts/login.py        Persistent OAuth terminal owner
skills/aws-agent-auth/SKILL.md              AWS routing only
skills/aws-agent-auth/scripts/aws-agent-auth.py
skills/mcp-agent-auth/SKILL.md              MCP routing only
extensions/auth-subagents/                 Tool, detached worker, offline tests
```

`~/.local/bin/aws-agent-auth` links to the installed AWS skill's helper. The
helper and role reference were copied unchanged. Pi-specific paths, tool APIs,
and sandbox assumptions were adapted in the agent definition. MCP catalog and
browser guidance retain the existing Pi-compatible CLI behavior: `mcp.json`,
`mcpServers`, separate registration/login, and no `pi mcp login --no-browser`.
No Codex credentials are copied. Existing Pi registrations/settings are unchanged.

The previous MCP skill is backed up under
`backups/auth-migration-20261112-112609/mcp-agent-auth/`.

## Tool protocol

```json
{"action":"start","agent":"aws_auth","key":"local-opendoor","cwd":"/work","task":"Verbatim task plus authorized scope and target"}
{"action":"wait","handle":"<returned 32-character handle>","waitSeconds":10}
{"action":"resume","handle":"<same handle>","task":"Follow-up or required user reply"}
{"action":"status","handle":"<same handle>"}
{"action":"list"}
```

- `start` returns immediately. A stable agent/cwd/key is idempotent: another
  `start` returns the existing handle without resubmitting a task. Use distinct
  keys for distinct machines/SSO sessions, not to bypass pending approval.
- `resume` uses the same private Pi conversation. It refuses concurrent prompts.
  Each turn runs in a new Pi process; browser/AWS login processes are detached
  and remain owned by that conversation across turns. Saved thread cwd/model/
  trust/prompt are reused rather than silently changed on follow-up.
- `wait` observes for at most 50 seconds. Timeout, Escape, reload, or parent
  shutdown does **not** cancel a child or provider login. Reattach with the same
  parent Pi session and handle. Parent session IDs isolate handle listings.
- There is no automatic login retry. Follow the workflows' failure/expiry and
  explicit-retry rules. A dead worker is reported as interrupted, never ready.
- `completed` means the **Pi turn** ended successfully, not that authentication
  worked. Inspect the final report. AWS work requires freshly verified `ready`
  for the requested account/permission set; MCP login and authenticated probe
  verification remain separate outcomes.

Only final assistant reports cross the tool boundary (16 KiB limit); raw tool
results, thinking, stderr, and process logs remain in the child. `list` omits old
reports to avoid re-forwarding approval links. Secret-safe behavior also depends
on following the agent instructions; the runner cannot guarantee that a model's
final text contains no sensitive data.

## Process and privacy details

Thread state, session files, and worker logs are in
`<agent-dir>/auth-subagents/<hashed-parent-id>/<handle>/` (directories 0700,
files 0600). Task/callback-bearing request files are removed after each turn;
private Pi transcripts still contain delegated prompts/tool calls. Do not copy
these files into tickets, public logs, Slack, or chat.

The MCP terminal helper uses `<agent-dir>/mcp-login-processes/`, a per-config/
server lock, and a private temporary Unix socket. Callback URLs are delivered
through stdin/socket, not shell interpolation, process arguments, or a disk input
queue. PTY stdin supports Pi's manual callback flow; non-TTY stderr prevents
Node readline from echoing the callback into the helper log. Exit status 2 means
pending/input delivered, 0 means the login command completed, and 1 means error.
`--retry` cannot replace an owner that is still live.

AWS state remains under `${XDG_STATE_HOME:-~/.local/state}/aws-agent-auth`; AWS
CLI caches and Pi's `mcp-auth.json` remain the credential authorities. Do not
remove caches, collect passwords/MFA, or broaden roles/scopes to fix errors.

Isolation is **context/process isolation, not a permission sandbox**. Children
have the current user's permissions and load only Pi's built-in codemode,
tool-search, and MCP extensions, not third-party extensions. Existing project
trust is inherited only for the same cwd; a different cwd is not implicitly
trusted. Pi has no Codex escalation/spawn-agent API.

## Verification

```sh
node --test ~/.pi/agent/extensions/auth-subagents/tests/runtime.test.mjs
PYTHONDONTWRITEBYTECODE=1 python3 ~/.pi/agent/extensions/auth-subagents/tests/helpers_test.py -v
```

These tests use fake CLIs only: private output boundaries, UTF-8 JSONL parsing,
idempotency, session resume, parent scoping, bounded/aborted observation,
concurrent-request rejection, failed/malformed/truncated results, AWS shared SSO
ownership and target identity checks, OAuth PTY callbacks, non-echoing Node
readline, and explicit login retries.

Historical capture verification (Pi 1.5.2, not a supported-version restriction): extension/tool and skill discovery with
no diagnostics; execution of the list tool; all catalog mappings/commands; and a
real two-turn child conversation that remembered its first-turn marker. That
smoke test disabled MCP, called no tools, and attempted no AWS/MCP login.
Live AWS/MCP authorization and Remote-SSH browser forwarding are not validated
by these compatibility tests.
