# Verification

`./scripts/check` runs six layers:

1. **Machine notes:** required structure/classifications/dates, origin and receiving/rollback information, and range checks requiring a new note for impactful changes. A fetched Git tree can be checked without checkout; inspecting it must not overwrite local content. Local untracked notes count for pre-commit checks. Historical note edits alone do not cover a new source change.
2. **Pre-pull safety:** temporary local bare repositories; fetch/preview must leave HEAD and linked preferences unchanged. Only an exact reviewed revision can fast-forward. Stale acknowledgements, missing/invalid notes, dirty trees and divergent commits are rejected. Apply is explicitly interactive. No GitHub access.
3. **Profile/source tests:** temporary Mac/RDI homes, one canonical instruction file, all harness adapter links, edits through aliases in an isolated source copy, common defaults except real OS/path differences, original manifests, opt-ins/opt-outs, preserved local config/credential sentinels, Bash and idempotence.
4. **RDI shortcuts:** temporary HOME/state and stub RDI/cloud/auth commands; Bash and zsh (when installed) verify explicit profile/role/config routing, stable IDs, legacy zero-based indexes, no startup network/auth, argument validation, environment preservation and failure propagation before mutation. No live RDI operation.
5. **Meeting archive skill:** Node tests apply only the managed Codex archive skill to temporary Mac/RDI homes, verify source-exact files and references, idempotence, preserved local configuration, and the `manageCodex=false` opt-out. No Calendar, Drive, auth, or live-home write. Live copy/privacy/archive validation is recorded separately in the dated change note.
6. **Installed Pi:** whichever `pi` is on PATH (or `PI_BINARY`), offline RPC startup with custom tool selection, skill discovery, and six imported offline agent/helper suites. Provider keys and absolute credential paths are not inherited. Only the known no-model warning is allowed; extension diagnostics fail. No version gate or downgrade.

Python 3.11+, chezmoi, Bash and Node are required. Runtime tests skip if Pi is absent; CI installs Pi `@latest` on Mac and Linux. Set `CHEZMOI` to choose a chezmoi binary. Test HOME/config/cache/state and Git repositories/destinations are temporary. No live apply, auth, inference or cloud operation occurs. Model discovery is not proof of access.

The real-repo note checker is read-only. CI uses full Git history to validate the push/PR range when a base is available; scheduled/manual runs without a base validate note structure. These minimum checks do not prove semantic safety or deployment status.

Before committing:

```sh
./scripts/check
python3 scripts/check_change_notes.py --base origin/main
gitleaks dir . --redact --config .gitleaks.toml
```

Gitleaks uses default rules plus a narrowly scoped, verified vendored-parser code-expression exception. No whole source/plugin tree is exempted. `VERIFICATION.md` records the historical initial capture, not current runtime requirements.
