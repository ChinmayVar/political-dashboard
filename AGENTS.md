# Default Codex behavior for this repo

Use Ruflo / claude-flow as the default orchestration layer for non-trivial work.

## Rules
- For small single-file edits or tiny bounded changes, work directly.
- For anything multi-file, ambiguous, debugging-heavy, research-heavy, refactor-heavy, or feature-sized, initialize Ruflo orchestration first.
- Prefer specialized subagents when useful.
- Plan first, then implement, then test, then review.

## Default swarm settings
- topology: hierarchical
- strategy: specialized
- maxAgents: 6

## Preferred agent roles
- architect
- researcher
- coder
- tester
- reviewer
- optimizer

## Preferred sequence
1. inspect repo and context
2. initialize swarm if task is non-trivial
3. spawn relevant subagents
4. implement
5. test
6. review
7. store useful memory/patterns

Do not skip orchestration for non-trivial tasks unless explicitly told to use a single-agent approach.

## Audit / fix workflow
If codex_audit_fix.md exists in the repo root, read it before starting work and follow it closely for audit-and-fix tasks.
For non-trivial tasks, use the repo default multi-agent workflow.
