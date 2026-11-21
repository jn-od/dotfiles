# Initial verification — 2026-11-21 UTC

Host: macOS arm64. Tooling: chezmoi **2.74.1**, Gitleaks **8.30.1**. Downloaded tool archives were verified against their release checksum manifests. Neither tool was installed into the live user's PATH by this task.

Passed **43 offline checks**:

- 6 chezmoi integration tests: Mac/RDI profiles in temporary homes, opt-outs/opt-ins, paths with spaces/quotes/dollar signs, Bash syntax/local hook, config permissions, executable helper links, preservation of unmanaged credential sentinels, and idempotence.
- 8 auth-subagent Node runtime tests and 1 RDI-subagent Node runtime test.
- 3 auth helper Python tests, 1 MCP login-owner test, and 4 MCP policy tests.
- 20 mocked RDI lifecycle/control tests.

Import integrity: all **571** original Codex files verified before import. **569** unchanged files verified after rendering; settings and approval-rule adaptations are documented separately. Pi unchanged sources and Mac model metadata verified against the captured originals.

Gitleaks default rules plus the documented narrow parser-expression exception produced **no findings**. An additional byte-level comparison against **30 existing credential/token values** found no matches in the repository source files; credential values were not printed or recorded. These checks are not proof that every possible secret format is absent.

No live Mac configuration was applied, no RDI was accessed or changed, no login was attempted, and no AWS/MCP operation or Pi model turn was run. Source GitHub repositories were only read/cloned. Real Linux execution, shell login integration, installed-agent compatibility, gateway connectivity, MCP authorization, and plugin app connections remain unverified.

Git whitespace checks exempt only the three unchanged third-party notice files whose original CRLF/whitespace is preserved. Imported line endings are not normalized.
