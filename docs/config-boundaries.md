# Common preferences and necessary splits

Last reviewed: **2026-12-10**. Review this register during every configuration-maintenance task. It records reasons to reconsider, not permanent exceptions.

## Boundary

Centralize user-facing **look, feel, interaction preferences and agent behavior**: one instruction policy, equivalent output/UX preferences, shell prompt layout/colors and themes. Share intent/data first; use thin shell/client renderers only when syntax or supported behavior differs.

Do not broaden cosmetic centralization into package/runtime installation, services, PATH or startup order, networking, security/trust, authentication, provider endpoints or infrastructure. A split is not obsolete merely because changing those things could make two machines match. Functional changes need separate authorization.

## Current decisions

| Area | Common source / status | Necessary difference or ownership | When to reconsider |
| --- | --- | --- | --- |
| User-level agent policy | `shared/AGENTS.md`, reached by all three harness adapters | Required filenames/locations differ; policy content does not | Add a link for another supported harness, not another policy copy |
| Shell appearance | **Not yet consolidated** across Mac zsh and RDI Bash | Shell syntax and terminal capabilities can differ; complete startup files also contain functional setup | Inspect actual prompt/theme/color preferences; share appearance data or equivalent presentation fragments where verified. Do not transplant whole startup files |
| Client interaction preferences | Shared policy plus native Pi/Codex settings templates | Client schemas and available UX features differ | Test semantic equivalence on current clients; centralize common values when supported, rather than copying similarly named keys blindly |
| Authentication request delivery | `shared/AGENTS.md`, read by AWS/Databricks agent definitions | One private-conversation default across clients; AWS device approval and Databricks callback handling remain service-specific | Change the common channel preference once; preserve real callback/delegation differences and existing pending login ownership |
| AWS helper and role reference | `shared/aws-agent-auth.py`, `shared/aws-roles.md` | Already deduplicated content was verified identical; harness dispatch APIs still differ | Share additional identical implementation only with evidence. Changing auth flow/permissions remains separately scoped, not a style cleanup |
| RDI terminal shortcuts | `shared/rdi-shell.sh`, tested in Bash and zsh; manual startup opt-in | This task separately authorizes RDI alias/auth cleanup. Existing SSO CLI, credentials, legacy-tool routing and actual checkout path remain machine-owned; no whole-startup transplant | Reuse the tested fragment where the current SSO CLI is independently installed. Do not install tools or copy credentials to force parity |
| Agent definitions and skills | Harness adapters under `home/` | Pi/Codex delegation APIs, CLI flags and capabilities differ | Recheck current APIs during related maintenance; extract genuinely common logic without weakening safeguards or inventing unsupported tools |
| Meeting archive skill | Codex source under `home/private_dot_codex/skills/archive-transcribed-calendar-events`; Pi adapter remains separately captured | The Codex connector response omits `canCopy` and uses local JSON upload; the inspected Pi adapter targets different raw metadata, JSON creation, pagination and auth APIs, with current live behavior unverified. Codex staged-copy fallback was verified on Mac on 2026-12-09; Pi runtime parity is not established | Reconcile a common archival core after verifying both connector contracts; retain only real tool/auth adapters. Do not change Pi endpoints/auth or overwrite its captured behavior to force parity |
| MCP registrations | Captured independently for each client | Similar server names do not prove equivalent URLs, authorization audience or behavior | Only merge after an explicitly scoped verification establishes equivalence; do not change endpoints just to reduce files |
| Provider/auth state, live model catalogs and project trust | Machine/provider-owned; excluded or opt-in | Different accounts, runtime owners and grants; not presentation preferences | Reconsider only under a separately authorized functional task, not routine centralization |
| Hindsight | Common optional adapter configuration | Mac has an independently provisioned local integration; RDI provisioning is not established | If another machine is independently provisioned, verify it before sharing that preference; do not install/start a service to force parity |
| Checkout paths and shell initialization | Explicit machine data and existing shell setup | Actual checkout paths, shell choice, initialization order and command availability differ | Appearance may converge independently. Preserve functional setup unless separately authorized |
| Harness versions | No Pi version lock; test current/installed releases | Upgrades can change supported APIs | Update adapters/tests to current APIs; do not downgrade or freeze a harness to avoid maintaining an extension |

## Maintenance decision

For each relevant split, record **centralized / retained / deferred**, the current evidence, intended behavior, validation and remaining uncertainty in the change note. A related task should not retain a split solely because it existed before. Unrelated areas need not be migrated or exhaustively researched; record which boundaries were assessed and why further work is deferred.

Removing a split must preserve the requested user experience and necessary machine functionality. Equal file contents or setting names alone do not prove cross-client semantics. Keep exact historical imports separate from active shared policy.

## Publication versus activation

A source commit is not a machine deployment receipt. Files linked into the checkout, including shared instructions and the shared helper, can change as soon as a receiver fast-forwards; ordinary rendered configuration generally waits for apply. Every change note must say which activation applies, what was actually verified, and what another machine must review before pulling.
