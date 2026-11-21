---
name: rdi-manager
description: "Use for managing RDI instances: list/status, start/stop, pause/resume, auto-stop postponement, reboot, resizing, or deletion."
compatibility: Pi rdi-manager extension, Python 3, AWS CLI v2, and the existing aws-agent-auth delegation skill.
---

# Delegate RDI Management

Use **rdi_subagent** for **rdi-manager**
([definition](../../agents/rdi-manager.md)). Keep lifecycle procedures and raw
instance/tool output in that subagent. Do not load/run its workflow in the parent.

- Use `action: "list"` to find its existing handle for the same machine/account/
  region. Otherwise use `action: "start"`, `task`, `cwd`, and a stable `key` for
  that scope. Pass the user's verbatim request, authorized actions and targets,
  instance IDs/aliases, machine, region, relevant errors, and any existing AWS
  ready metadata (profile, config_file, account_id, permission_set, arn,
  verified_at). Never pass credentials. New handles use fresh context.
- Continue independent work. Observe with `status` or bounded `wait` (0–50
  seconds). Timeout/Escape/reload does not cancel in-flight work. Repeating
  `start` for the same key does not resubmit the request. After the turn ends,
  forward follow-ups and user answers through `resume` on the **same handle**.
- For **requires_auth**, use the existing **aws-agent-auth** routing skill to
  delegate to **aws_auth** for the RDI target. Then resume this RDI manager with
  its ready metadata, not credentials. Neither this skill nor rdi-manager owns
  AWS login/profile setup. Keep any submitted operation attached to this handle;
  credential renewal must not cause a blind replay of a mutation.
- Relay clarification/confirmation questions, including ambiguous pause/resume,
  and return the user's exact answer and authorized scope. Do not turn a generic
  management request into deletion consent. A completed model turn is not proof
  of a completed EC2 operation; relay observed state and verification separately.

Invoke `/skill:rdi-manager`. If **rdi_subagent** is missing, request `/reload` or
installation of its extension. Do not fall back to parent-side resource changes
or a nonexistent Codex subagent API. `PI_CODING_AGENT_DIR` replaces `~/.pi/agent`.
