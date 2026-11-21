# Offline tests

Run `python3 tests/test_dotfiles.py` with Python 3.11+ and chezmoi on PATH (or set `CHEZMOI`). Every destination, HOME, cache, and chezmoi state directory is temporary. No live config is applied. Mac and RDI are profile simulations, not a cross-platform runtime guarantee.

To exercise the imported Pi extension/helper suites after rendering into an isolated test home:

```sh
# Set AGENT to that temporary home's .pi/agent directory, NOT a credential store.
node --test "$AGENT/extensions/auth-subagents/tests/runtime.test.mjs"
node --test "$AGENT/extensions/rdi-manager/tests/runtime.test.mjs"
PYTHONDONTWRITEBYTECODE=1 python3 "$AGENT/extensions/auth-subagents/tests/helpers_test.py" -v
PYTHONDONTWRITEBYTECODE=1 python3 "$AGENT/agents/mcp-manager/scripts/test_login.py" -v
PYTHONDONTWRITEBYTECODE=1 python3 "$AGENT/agents/mcp-manager/scripts/test_policy.py" -v
PYTHONDONTWRITEBYTECODE=1 python3 "$AGENT/agents/rdi-manager/tests/control_test.py" -v
```

These suites use fake/mock CLIs; they do not verify credentials, cloud permissions, remote lifecycle operations, or actual OAuth flows. No Pi model turn is needed.

Gitleaks uses its default rules plus one path-and-exact-expression exception for a verified code expression in the vendored TypeScript parser bundles. That expression was inspected as code, not a credential. No whole plugin tree is exempted.
