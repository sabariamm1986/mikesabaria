# Hook Check Script Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add one offline script that checks every `.claude/hooks/*.sh` file parses, is executable, and runs cleanly in a sandbox.

**Architecture:** `tests/check-hooks.sh` checks the syntax and file mode of each hook in a hooks directory (default `.claude/hooks`), then runs the three session hooks once each, with a throwaway `HOME`, a temp project dir and fake `rtk` and `claude` binaries. A self-test, `tests/check-hooks.test.sh`, points the checker at temp fixture dirs to prove it catches broken hooks. Neither script uses the network.

**Tech Stack:** Bash, coreutils, `python3` (already required by `ensure-plugins.sh`). There are no new dependencies: `shellcheck` and `bats` are not installed.

**Spec:** The user's request in session (2026-12-14): "a small script that checks the .claude/hooks scripts parse and run cleanly". There is no separate spec doc.

## Global Constraints

- Network: never use it. `rtk-install.sh` downloads a binary, so it gets a syntax check only and never runs.
- Never read or write the real `$HOME`, `~/.claude` or `~/.local/bin`. Every run sets `HOME` to a `mktemp -d` dir, removed on `EXIT` with `trap`.
- Interpreter comes from the shebang: `#!/usr/bin/env bash` → `bash -n`, `#!/usr/bin/env sh` → `sh -n`. Any other shebang is an error.
- Output: one line per check, `ok <name>` or `FAIL <name>: <reason>`. Exit 0 only if every check passes. Otherwise exit 1.
- Script argument: `tests/check-hooks.sh [HOOKS_DIR]`, default `"$(dirname "$0")/../.claude/hooks"`.

## Review Focus

1. **A hook loses its exec bit:** `settings.json` runs hooks by path, so a non-executable hook silently fails at session start. Expect `FAIL <name>: not executable`. Test in Task 1.
2. **A hook has no shebang or an unknown one:** expect `FAIL <name>: unknown interpreter`, not a crash. Test in Task 1.
3. **The hooks dir is empty or wrong:** expect `FAIL no hooks found in <dir>` and exit 1, not a silent pass. Test in Task 1.
4. **A smoke run reaches the real machine,** such as calling the real `claude plugin install`. Expect fake `claude` on `PATH` to record any call, and the check to fail if it was called. Test in Task 2.
5. **The hooks dir path contains spaces:** expect the same results as without spaces. Test in Task 1 (fixture dir named `hooks dir`).

---

### Task 1: Static checks (syntax, exec bit, shebang)

**Files:**
- Create: `tests/check-hooks.sh`
- Test: `tests/check-hooks.test.sh`

**Interfaces:**
- Produces: `tests/check-hooks.sh [HOOKS_DIR]`. Exit 0/1. Output lines as in Global Constraints. Task 2 appends smoke checks to the same script, after the static loop.
- Produces: in the test file, `assert_run <expect_exit> <expect_grep> -- <cmd...>` helper. It runs the command, compares exit code, and `grep -F`s the output. It prints `PASS`/`FAIL` and counts failures. The file exits 1 if any fail.

- [ ] **Step 1: Write the failing test** in `tests/check-hooks.test.sh` (`#!/usr/bin/env bash`, `set -u`, temp dir `T` removed by `trap`). Fixture dir: `"$T/hooks dir"`. Cases:

```bash
# good: executable, parses
printf '#!/usr/bin/env bash\necho hi\n' > "$D/good.sh"; chmod +x "$D/good.sh"
assert_run 0 "ok good.sh" -- tests/check-hooks.sh "$D"
# bad syntax
printf '#!/usr/bin/env bash\nif then\n' > "$D/bad.sh"; chmod +x "$D/bad.sh"
assert_run 1 "FAIL bad.sh: syntax" -- tests/check-hooks.sh "$D"
# not executable (fresh dir with only this file)
assert_run 1 "FAIL noexec.sh: not executable" -- ...
# unknown interpreter
printf '#!/usr/bin/env python3\nprint(1)\n' > ...; assert_run 1 "FAIL py.sh: unknown interpreter" -- ...
# empty dir
assert_run 1 "FAIL no hooks found" -- tests/check-hooks.sh "$T/empty"
# the real hooks pass
assert_run 0 "ok rtk-install.sh" -- tests/check-hooks.sh
```

- [ ] **Step 2: Run the test to verify it fails.**
  Run: `bash tests/check-hooks.test.sh`
  Expected: every case `FAIL`, exit 1 (script missing).

- [ ] **Step 3: Implement `tests/check-hooks.sh`.**
  Use `set -u` and loop over `"$DIR"/*.sh` with `nullglob`. Per file: `[ -x ]`, then `head -1` matched against the two shebangs, then `bash -n`/`sh -n`, capturing stderr into the `syntax` reason. Track `fail=1` and `exit "$fail"`. Run `chmod +x` on the file.

- [ ] **Step 4: Run the test to verify it passes.**
  Run: `bash tests/check-hooks.test.sh`
  Expected: all `PASS`, exit 0.

- [ ] **Step 5: Commit.**
  ```bash
  git add tests/check-hooks.sh tests/check-hooks.test.sh
  git commit -m "test: add static checks for .claude/hooks scripts"
  ```

### Task 2: Sandboxed smoke runs

**Files:**
- Modify: `tests/check-hooks.sh` (append after the static loop)
- Test: `tests/check-hooks.test.sh` (append cases)

**Interfaces:**
- Consumes: `tests/check-hooks.sh [HOOKS_DIR]` and `assert_run` from Task 1.
- Produces: 3 more output lines: `ok run rtk-hook.sh`, `ok run ensure-rtk.sh`, `ok run ensure-plugins.sh`, or `FAIL run <name>: <reason>`. Smoke runs happen only when `HOOKS_DIR` contains that hook, so Task 1's fixtures are unaffected.

Sandbox for every run: `S=$(mktemp -d)`, `HOME="$S/home"`, `PATH="$S/bin:/usr/local/bin:/usr/bin:/bin"`, `CLAUDE_PROJECT_DIR="$S/proj"`, stdin `</dev/null`. `$S/bin/claude` is a fake that runs `echo "$@" >> "$S/claude-called"`. The repo's `settings.json` is copied to `$S/proj/.claude/settings.json`.

Expected behavior per hook:

| Hook | Setup | Pass when |
|---|---|---|
| `rtk-hook.sh` | no `rtk` anywhere in sandbox | exit 0, empty stdout |
| `ensure-rtk.sh` | fake executable `$HOME/.local/bin/rtk`; `CLAUDE_ENV_FILE=$S/env` | exit 0; `$S/env` contains `export PATH="$HOME/.local/bin:$PATH"` literally; `rtk-install.sh` not run |
| `ensure-plugins.sh` | `$HOME/.claude/plugins/installed_plugins.json` lists every `enabledPlugins` key with `scope: project`, `projectPath: $S/proj`, `installPath:` an existing dir under `$S` | exit 0; `$S/claude-called` absent |

- [ ] **Step 1: Write the failing tests.** Append to the test file:
  - `assert_run 0 "ok run rtk-hook.sh" -- tests/check-hooks.sh`
  - same for `ok run ensure-rtk.sh` and `ok run ensure-plugins.sh`
  - Negative case (Review Focus 4): fixture dir copied from the real hooks, with the registry setup made to miss one plugin by setting env `CHECK_HOOKS_DROP_PLUGIN=1`, which is read only by the checker. Expect `assert_run 1 "FAIL run ensure-plugins.sh: claude was called"`.

- [ ] **Step 2: Run the tests to verify they fail.**
  Run: `bash tests/check-hooks.test.sh`
  Expected: the 4 new cases `FAIL`; Task 1 cases still `PASS`.

- [ ] **Step 3: Implement the smoke runs** in `tests/check-hooks.sh`, using the sandbox and table above. Build the registry JSON with `python3 -I` reading the copied `settings.json`, so new plugins need no script change.

- [ ] **Step 4: Run the tests to verify they pass.**
  Run: `bash tests/check-hooks.test.sh && tests/check-hooks.sh`
  Expected: all `PASS`; checker prints 4 `ok <name>` + 3 `ok run <name>`; exit 0. Confirm `~/.claude/plugins/installed_plugins.json` mtime is unchanged.

- [ ] **Step 5: Commit.**
  ```bash
  git add tests/check-hooks.sh tests/check-hooks.test.sh
  git commit -m "test: add sandboxed smoke runs for session hooks"
  ```
