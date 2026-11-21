# RDI operation reference

## Authentication is a dependency, not this agent's job

Use the parent -> `aws-agent-auth` -> `aws_auth` route. Request account
`011833511115`, the target machine and service region, and the exact lifecycle
operation. The AWS agent selects/reuses the appropriate profile and permission
set. Its imported routing evidence maps the user's legacy RDI engineering role
to `ps-eng-opendoor`; that mapping is not proof of a current grant. The manager
must not choose another role after AccessDenied.

The manager consumes ready metadata and passes explicit `--profile`,
`--config-file`, `--region`, `--permission-set`, and `--expected-arn` to its helper.
No default-profile guessing. The helper only accepts a named-session SSO profile
for the expected RDI target; it blocks environment/static/credential-process
provider conflicts rather than clearing or changing them. Standard AWS CLI
provider refresh may still use the existing SSO cache; this helper never starts
an interactive login, exports credentials, or writes AWS configuration.

## Installed CLI evidence and why management does not invoke it

Inspected 2026-11-12 on this machine:

- `command -v rdi`: `/opt/homebrew/bin/rdi`, installed version 0.4.0.
- Source: `/opt/homebrew/Cellar/rdi/0.4.0/libexec/rdi`.
- Homebrew formula: `/opt/homebrew/Cellar/rdi/0.4.0/.brew/rdi.rb`, sourced from
  [opendoor-labs/rdi v0.4.0](https://github.com/opendoor-labs/rdi/tree/v0.4.0).
- `main()` invokes `ensure_sso_profile()` before executing normal subcommands.
  `list_instances()`, `start()`, `stop()`, and other handlers invoke
  `ensure_logged_in()`, which can invoke `login()`. The installed CLI also
  removes several credential-provider environment variables at module load.
- `start()` can offer an instance-type capacity fallback and update SSH config.
  Those actions are outside a plain EC2 start request.

Therefore: inspect `rdi --help` or source if needed, but use `rdi-control.py` for
management. Do not call `rdi --sso --aws-profile ... list/start/stop` and assume
that passing a profile disables profile rewriting or login. Do not import the
rdi script: module-level environment edits are also side effects.

## Identity, ownership, and resource boundaries

Installed `owner_tag()` / `owner_tag_filters()` / `describe_my_instances()` use:

1. `owner=<STS session email>`.
2. Legacy `Name=<role-id>:<same email>`, matched with the exact email suffix.
3. Separate queries for the two tag keys, merged/deduplicated by InstanceId.

The helper requires an explicit target and a fresh STS match to the parent's
ready ARN/account/permission set. It derives the owner only from a matching
email-shaped UserId/ARN session name; it does not claim independent proof of
human identity. Conflicting owner/legacy tags block mutation. An IAM profile
`arn:aws:iam::011833511115:instance-profile/rdi-dev-instance` or security group
`rdi-dev-instance` supplies additional RDI evidence. Packer builders are excluded.
Unknown/contractor resource naming is a blocker for source/ownership review,
not permission to add an unchecked override or retag the instance.

RDI infrastructure source uses `${prefix}-instance` for both the IAM instance
profile and instance security group:
[instance IAM](https://github.com/opendoor-labs/code/blob/master/terraform/services/rdi/tf/ec2-dev/iam/instance.tf),
[instance networking](https://github.com/opendoor-labs/code/blob/master/terraform/services/rdi/tf/ec2-dev/network/security-groups.tf).
The `rdi-dev-instance` name also appears in the local cleanup source examples.
These are source conventions, not a verified inventory of the user's instances.

## Pause and cleanup policy

There is no literal `rdi pause` subcommand in installed 0.4.0 help. Distinguish:

| User intent | Helper action | Effect / verification limit |
| --- | --- | --- |
| Stop compute | `stop --instance-id ID` | EC2 normal stop; RAM/jobs/sessions are not preserved |
| Preserve RAM through hibernation | `hibernate --instance-id ID` | Requires configured support; stopped alone does not prove RAM was saved |
| Keep running / pause auto-stop | `pause-auto-stop --hours H` | Bounded cleanup deferral, 0 < H <= 168; does not start compute |
| Restore automatic stopping | `resume-auto-stop` | Clears supported stopping-deferral tags; does not stop immediately |
| Start stopped compute | `start` | EC2 running is separate from SSH/SSM/application readiness |

Installed `postpone_stopping()` sets `PostponeStoppingUntil` to a Unix timestamp
and limits requests to seven days. The local
[cleanup source](https://github.com/opendoor-labs/code/blob/master/terraform/services/rdi/rdi-cleanup.py),
last file commit `52073e68216` (2026-10-06), reads **both**
`PostponeStoppingUntil` and `PostponeSuspensionUntil`; the last encountered tag
wins in that parser. The helper aligns an already-present second tag to avoid
that ordering conflict and does not shorten a longer existing deferral. Restoring
auto-stop removes both keys, and only those keys. A workload can write a new
deferral later. Never change LastActivityAt or disable API protection flags.

Tag read-back verifies metadata only. It does not establish that the cleanup
job's deployed version matches this checkout, that a particular schedule ran,
or that termination/manual stop/failure is disabled. TimeUntilStop and
TimeUntilTerminate are periodic estimates, not an SLA. Use UTC when reporting
an expiry, and distinguish it from the observation timestamp.

## Commands and result interpretation

Read-only plan is the default. Supply `--apply` only for an exact authorized
mutation. `pause` intentionally returns needs_input. All mutation requests use
argument arrays, one AWS request attempt, and bounded timeouts. A timeout after
submission requires observation/reconciliation, never an automatic replay.

The helper supports list/status, start, stop, hibernate, reboot, resize,
pause-auto-stop, resume-auto-stop, and explicitly confirmed termination. It is
not a creation, volume, IAM, networking, SSH-installation, or remote-exec tool.
Return a separately authorized plan for those requests instead of improvising.

Exit 0: observed/planned/completed. Exit 2: pending/needs_input/
needs_confirmation/requires_auth. Exit 1: blocked/setup_required/error.
`submitted=true` remains material even if verification/auth then fails.

## Documentation and contradictions

The [Remote Development Guide](https://knowledgebase.apps.opendoor.com/doc/engineering/development/engineering/runbooks-and-guides/remote-development-rdi-guide.md)
(Glean update 2026-09-29, owner metadata Matteo Pelosi) and
[Technical Write-up](https://knowledgebase.apps.opendoor.com/doc/engineering/development/engineering/reference/rdi-technical-write-up.md)
(Glean update 2026-09-24, original content dated 2022-09-28, owner Parth Gala)
were opened for context. The guide contains older SSO visibility warnings based
on exact Name matching; installed 0.4.0 source instead queries portable owner
and legacy email suffixes. Prefer installed source for that client's behavior,
without claiming the deployed IAM migration or the user's service permissions
are verified. Do not copy the older guide's password/login/cache-deletion
troubleshooting into this manager.
