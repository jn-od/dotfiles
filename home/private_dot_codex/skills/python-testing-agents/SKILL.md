---
name: python-testing-agents
description: Delegate Python test writing and execution to python_test_writer, then independent coverage and excess review to python_test_evaluator. Use when Python implementation work needs tests written, updated, run, or evaluated.
---

# Python testing delegation

Keep production implementation and final integration with the main agent. Delegate
test work to the two named roles; their agent files own testing standards. Resolve
agent files under `$CODEX_HOME/agents/`, defaulting to `~/.codex/agents/`.

1. Spawn `python_test_writer` once behavior is defined, alongside implementation
   when useful. Supply requirements/acceptance criteria, production paths and diff
   or base reference, relevant contracts, known test commands/environment, and
   explicit ownership of test/fixture/data paths. State that the workspace is
   shared and others' edits must be preserved.
2. Send contract changes and the final relevant production diff to the same writer.
   Require prompt reports of production defects with a reproducer and expected vs.
   actual behavior; fix production defects in the main agent. The writer returns
   changed paths, covered behavior, exact commands/results, and remaining gaps.
3. After tests are ready, spawn `python_test_evaluator`. Supply the requirements,
   final production/test diff, fixture paths, and execution evidence. Require a
   review of missing critical coverage, excess/redundancy, readability, separate
   synthetic data, and unnecessary retesting of unchanged code or dependencies.
   The evaluator reviews without editing and returns concrete findings with
   locations, reasons, and minimal fixes, or a concise sufficient/uncertain verdict.
4. Route actionable test findings through the main agent to the same writer. Send
   revisions/results back to the evaluator to reassess affected findings. Resolve
   requirement disagreements against the contract; report unresolved ambiguity.
5. Finish against the final relevant revision: appropriate tests executed, critical
   findings addressed, and no redundant additions. Report remaining failures,
   skipped checks, or evidence gaps explicitly; earlier green results become stale
   when relevant production/test code changes.

Use follow-up messages for related work, with paths and changed contracts rather
than full conversation repeats. Keep test-writing ownership with the writer and
production ownership with the main agent. Neither testing agent delegates again.
Do not create tests without meaningful regression protection.

If a named role is unavailable, report it and spawn a worker with the exact
`developer_instructions` from that role's TOML plus the scoped task. Do not silently
omit either role. If delegation itself is unavailable, disclose the limitation.
