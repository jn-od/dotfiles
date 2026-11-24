# Verification

`./scripts/check` runs three layers:

1. **Profile/source tests:** temporary Mac/RDI homes, one canonical instruction file, all harness adapter links, editing through aliases in an isolated source copy, same defaults except real OS/path differences, original manifests, opt-ins/opt-outs, preserved machine-local config and credentials, Bash and idempotence.
2. **Sync safety tests:** temporary local bare repositories; fast-forward updates, dirty-tree refusal, divergent-commit preservation, and explicitly interactive apply. No GitHub access.
3. **Installed-Pi tests:** whichever `pi` is on PATH (or `PI_BINARY`), offline RPC startup with custom tool selection, skill discovery, and all six imported offline agent/helper suites. Provider keys and absolute credential paths are not inherited. The known no-model/login warning is allowed in the empty test HOME; extension diagnostics are not. No version comparison or downgrade.

Python 3.11+, chezmoi, Bash and Node are required. Runtime tests skip if Pi is absent; CI installs Pi `@latest` on Mac and Linux. Set `CHEZMOI` to choose an absolute chezmoi binary. All test HOME/config/cache/state and destinations are temporary; no live apply, authentication, inference or cloud operation occurs. Discovery is not proof of authenticated model access.

The imported suites cover auth-subagent runtime, RDI runtime, auth helpers, MCP login, MCP policy and RDI controls. They use fake/mock CLIs, not live services.

Before committing:

```sh
./scripts/check
gitleaks dir . --redact --config .gitleaks.toml
```

Gitleaks uses default rules plus a narrowly scoped, verified vendored-parser code-expression exception. No whole source/plugin tree is exempted. `VERIFICATION.md` records the historical initial capture, not current runtime requirements.
