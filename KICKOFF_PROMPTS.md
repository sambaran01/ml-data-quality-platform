# Prompts to use with Codex

## 0. One-time setup (you, not Codex)

```bash
mkdir ml-data-quality-platform && cd ml-data-quality-platform
git init
mkdir -p docs/adr
# copy AGENTS.md to the repo root, ROADMAP.md and STATE.md into docs/
git add . && git commit -m "add agent instructions and roadmap"
```

Then open Codex in this folder. Codex reads `AGENTS.md` automatically.

---

## 1. First prompt (review, no code)

```
Read AGENTS.md, docs/ROADMAP.md and docs/STATE.md.

Do not write application code yet. Reply with:
1. A 10-line summary of the project and the headline demo, in your own words (so I can check you understood it).
2. Any real objections to ADR-001 to ADR-008 or to the roadmap ordering. Skip anything that is just restating them.
3. Your plan for Slice 0 (tasks 0.1-0.4): files you will create, commands, and tests.
4. Questions you need answered before starting (max 3).

Then stop and wait.
```

## 2. Starting a task

```
Do task 0.1 from docs/ROADMAP.md.
Follow AGENTS.md: short plan first, then implement, test, update docs/STATE.md and docs/LEARNING_LOG.md.
Show me how to verify it.
```

Same pattern for every task: replace the ID.

## 3. Learning check (do this after each important task)

```
Explain task 1.5 as if I must defend it in an interview: how NullCheck decides WARN vs FAIL, which thresholds are configurable, what would give a false alarm, and what test would catch a regression. Then give me 3 questions to test my understanding, without answers.
```

## 4. When something breaks

```
The test/command below fails. Follow the debugging rule in AGENTS.md: explain the root cause in 2-3 lines, make the smallest fix, re-run, and show the result. Do not rewrite unrelated code.

<paste error output>
```

## 5. When you want to change a decision

```
I want to reconsider ADR-00X. Do not change code. Give: current approach, the problem with it, proposed approach, trade-offs, and migration cost. Wait for my approval.
```

## 6. End of slice review

```
Slice N is complete. Review the repo against the "Slice done when" criteria in docs/ROADMAP.md. List what is missing or weak, any tests that only assert the happy path, and any code that violates ADR-002 (pure library rule). Do not fix anything yet.
```

## 7. Good habits

- Start each task on a fresh branch (`git switch -c task-1.5`) and merge when the tests pass.
- Read the diff before accepting. Ask Codex to explain anything you can't explain yourself.
- Hand-write one core piece yourself per slice (for example the PSI function), then compare with Codex's version. It's the fastest way to learn it.
- Run the examples in `LEARNING_LOG.md` to verify claims yourself.
- If a session gets long and Codex starts drifting, start a new session and point it at `AGENTS.md` and `docs/STATE.md`.
