# RDI manager for Pi

Activate with `/reload`, then `/skill:rdi-manager <request>`.

- Agent: `~/.pi/agent/agents/rdi-manager.md`.
- Thin delegation skill: `~/.pi/agent/skills/rdi-manager/SKILL.md`.
- Tool: `rdi_subagent` (`start`, `status`, `wait`, `resume`, `list`).
- Operations/helper/evidence: `~/.pi/agent/agents/rdi-manager/`.
- Resource root override: `PI_CODING_AGENT_DIR`.

## Separation

The parent sends the exact task, authorized operations/targets, machine/region,
and existing AWS readiness metadata. The RDI agent owns lifecycle work only.
Missing/expired credentials return `requires_auth`; the parent uses the existing
`aws-agent-auth` routing skill and resumes the **same RDI handle** after
`aws_auth` returns ready metadata. No credentials cross the delegation boundary.
No login, credential export, role selection, AWS profile/cache repair, or auth
workflow duplication belongs in the RDI manager.

Ordinary installed `rdi` commands can rewrite profiles or invoke login. The
bundled helper instead uses explicit-profile AWS CLI calls, checks caller/target
and ownership, and never invokes RDI login/setup or AWS SSO login. Ordinary AWS
CLI provider refresh may still use its existing cache. The agent-owned reference
records the source evidence and stale-guide contradictions.

## Operations

Inventory/status, start, stop, supported hibernation, pause/restore automatic
stopping, reboot, resize, and explicitly confirmed termination are supported.
Ambiguous pause/resume prompts for clarification. Cleanup postponement needs a
duration of at most seven days, does not start compute, and is not protection
from termination. Creation/rebuild and storage/network/IAM/SSH changes require
a separate scoped plan and approval; they are not implicit lifecycle repairs.

The helper defaults to a read-only plan. `--apply` requires an authorized exact
action/target. It blocks wrong accounts/identities, conflicting credential
providers, foreign/conflicting owners, unknown RDI resource markers, and Packer
builders. It never retags ownership, changes API protection flags, forces a stop,
or automatically retries a mutation. After a submitted request, reconcile live
state before any retry, including after renewed credentials.

## Runner and state

Uses the existing auth-subagents runner as **generic process/session plumbing**,
not as an authentication workflow. RDI has a separate state namespace:
`<agent-dir>/rdi-subagents/<hashed-parent-session>/<handle>/`. Its tool cannot read
or resume auth handles. Parent session, task-scoped key, model/thinking/cwd,
private files, and persistent conversation behavior match the existing agents.
Final reports are limited to 16 KiB; raw child tools/thinking/stderr stay private.

Start returns immediately. Bounded wait/timeout, Escape, reload, or parent exit
does **not** cancel background work. Reuse the same handle; do not resubmit an
uncertain start/stop/resize. A completed turn is not proof a cloud action
completed. This is context/process isolation, not a permission sandbox.

## Offline tests

```sh
PYTHONDONTWRITEBYTECODE=1 python3 ~/.pi/agent/agents/rdi-manager/tests/control_test.py -v
node --test ~/.pi/agent/extensions/rdi-manager/tests/runtime.test.mjs
node --test ~/.pi/agent/extensions/auth-subagents/tests/runtime.test.mjs
PYTHONDONTWRITEBYTECODE=1 python3 ~/.pi/agent/extensions/auth-subagents/tests/helpers_test.py -v
```

AWS processes are mocked for lifecycle tests. Runner tests use a fake Pi CLI.
These tests do not validate actual EC2 grants, an instance inventory, cleanup
job deployment, SSH/application readiness, or any live cloud operation.
