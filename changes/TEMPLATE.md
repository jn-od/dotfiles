# Short description

- Date: YYYY-MM-DD
- Origin: Mac or RDI; optional non-secret machine identifier
- Kind: source | machine-application | both
- Affected: relevant machines and harnesses
- Risk: low | review-required | breaking
- Activation: on-pull | on-apply | manual | mixed

## Changes

What changed and why. Classify appearance/preferences/agent behavior separately from any independently authorized functional change.

## Machine status

What was actually changed/verified on the origin machine, what is source-only, and which receiving machines are unverified. State the observation date; do not imply that a push deployed anything.

## Other-machine review

Likely impact, local overrides/capabilities, prerequisites, known incompatibilities and conditions requiring a stop before pulling/applying. Use "none identified" only with its verification limits.

## Centralization review

Previously split areas reassessed; centralized/retained/deferred decisions, evidence and reasons. Preserve real differences without widening scope into system changes.

## Validation

Checks performed and where, failures/uncertainties, and what has not been verified. Never use model/tool discovery as authentication proof.

## Receiving steps

What must be reviewed before pull, what activates immediately, whether an explicit apply/restart is needed, and which machine-local setup must not be changed automatically.

## Rollback

A non-destructive way back, including necessary backups/explicit re-apply. Do not recommend hard reset, credential deletion, forced updates or automatic system repair.
