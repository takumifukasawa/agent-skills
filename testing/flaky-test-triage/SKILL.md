---
name: flaky-test-triage
description: Find and fix a test that passes alone but fails in the full run, in a git hook (pre-commit), in CI, or when the machine is busy — time-outs, assertions that see a stale screen or value, "invalid object" / "index.lock" errors from git fixtures. Reproduce it under load first, match it to a known cause, fix the cause, and prove the fix under the same load. Use when the user says "テストがたまに落ちる", "単独だと通る", "全体で回すと落ちる", "時間切れ", "flaky", "負荷のせい？", "pre-commit だけ落ちる", "CI だけ落ちる", "ワーカー数を下げたら通った", "this test is flaky", "passes locally, fails in CI", "only fails in the full suite". Not for tests that fail every time.
---

# flaky-test-triage — fix tests that only fail under load

Lowering the worker count, raising the time-out or retrying makes the red go away today and leaves the cause in place for the next busy machine. Load is the trigger, not the cause. So: reproduce, classify, fix, and prove under the same load.

## 1. Record before touching anything

- The file, test name, error text and duration of the failure, and the command that ran it (full suite, hook, CI job).
- How busy the machine was: `uptime` (load average) or the CI runner size. A failure while the machine was loaded points at the timing causes below.
- Run it alone: `<runner> <file> -t '<name>'` (vitest/jest), `pytest <file>::<name>`, `go test -run <Name>`. Passes alone, fails in the full run → this skill. Fails alone too → it isn't flaky, just broken.

## 2. Reproduce

- Same parallelism as the failing run (the full suite, or the files around it).
- Add CPU load and run it alone: `pids=; for i in $(seq 12); do yes >/dev/null & pids="$pids $!"; done`, run, then `kill $pids`. Adjust the count to roughly 1–2× the cores. This turns a "sometimes" into an "every time" surprisingly often.
- Only in a git hook: hooks export `GIT_DIR`, `GIT_INDEX_FILE` and friends, and the value differs between `git commit`, `git commit -a` and `git commit -- <path>`. Re-run with the variable set, e.g. `GIT_INDEX_FILE="$(git rev-parse --git-path index)" <runner> <file>` (in a worktree `.git` is a file, so don't write `.git/index`).
- Only in CI: compare env, CPU count, timezone/locale, file-system case sensitivity, and test order (`--sequence.shuffle`, `-p randomly`).

If it won't reproduce, add an assertion message that prints the state you'd need (see the table), and wait for the next failure rather than guessing.

## 3. Classify

| Symptom | Cause | Fix |
|---|---|---|
| Sees an old screen / old value | Waits a fixed time (`sleep`, short `setTimeout`) for async work | Wait for a condition: no requests in flight, or poll the assertion until it passes (with a cap) |
| Waits forever in `loading` | The wait loop re-triggers the thing it waits for (refresh/refetch each poll), and each new call discards the previous one | Trigger the next call only after the previous one settles; on failure print `loading/pending/error` to tell "stuck" from "wrong value" |
| `invalid object … for '<file>'`, `index.lock: Not a directory` | A test's git fixture inherits the hook's `GIT_*` variables and writes into the outer repository's index | Run fixture git commands with `GIT_*` removed from the env; find the culprit by pointing `GIT_INDEX_FILE` at a temp file and seeing which test creates it |
| A file-watch test sometimes fails | The "folder vanished" case is made with a recursive `rm` (files go first, one by one), or the test waits on a wall-clock deadline | Make the change atomic (`rename`), wait for the subscribed event, give the time-out to the test runner |
| 3 s alone, > 5 s in the full run | A heavy case (real git, restarts) competes for CPU | After ruling out the rows above, raise the limit for that one case only; keep every assertion |
| A child process doesn't start only from temp dirs | Path through a symlink (macOS `/var` → `/private/var`) vs. the real path in an "am I the entry point" check | Compare real paths (`realpath`) |
| Order-dependent | Shared global state, port, temp dir or env between tests | Isolate per test (unique dir/port, reset state in `afterEach`) |

No row fits → add state to the failure message, reproduce again, and add a row (to this table in the project's notes, or here if it is general).

## 4. Fix and prove it

- Re-run the step 2 reproduction (with the load) and see it pass several times. Passing alone proves nothing — it passed alone before.
- Run the project's full check. If you had to run it with fewer workers because the machine is slow, say so; passing with fewer workers is not the proof.
- Record the trap where the project keeps them (`docs/learnings.md`, a TROUBLESHOOTING note) as "symptom → cause → look at X first next time".

## Don't

- `skip`, delete the test, delete assertions, raise the global time-out, or add retries to make it green. If a limit really has to change, write down why and let a human decide.
- Close it as "load" — load is what exposed it.

## Worked example (one project's history; adapt, don't copy)

An Electron + Vitest project hit five of the rows above within a week:

- UI tests waited ~30 ms after a host round trip; under load the round trip took longer and the test read the old DOM. Twelve busy `yes` processes reproduced it every time; switching to "wait until in-flight requests are 0" fixed it.
- A diff view test polled every 10 ms and called `refresh()` on each poll; refresh drops responses from older calls, so once one refresh took >10 ms nothing ever landed. Only calling refresh when the previous one had finished fixed it.
- Worktree fixtures failed only in pre-commit: `git commit -a` points `GIT_INDEX_FILE` at `.git/index.lock`, and one fixture's `git add` wrote its own file there, so the real commit failed with `invalid object`. Stripping `GIT_*` from every fixture's env fixed it, and setting `GIT_INDEX_FILE` to a temp file found the one fixture that had been missed.
