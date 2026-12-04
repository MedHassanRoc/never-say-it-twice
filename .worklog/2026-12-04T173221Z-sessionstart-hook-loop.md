**Their words:**

Next: prove the hook loop end to end before any design. Keep it small.

- solution/hooks/hooks.json: one SessionStart hook. Check the current plugin hooks format in the official docs (code.claude.com/docs/en/hooks and the plugins reference) before you write it, and tell me what you checked.
- solution/hooks/run.sh: the launcher we agreed on. Usage: run.sh <handler>. It finds a python3 that really runs and is >= 3.8, then runs the handler from ${CLAUDE_PLUGIN_ROOT}. If there is none: exit 0 and print a systemMessage JSON saying python3 >= 3.8 is needed. It must never block Claude Code.
  Careful: no GNU `timeout`, macOS doesn't ship it. If you need a timeout, do it in plain bash, or explain why we don't need one.
- One Python handler for SessionStart that returns additionalContext "never-say-it-twice is loaded." and nothing else.
- Two pytest tests that run run.sh as a subprocess: (a) with a working python, the output is valid JSON with that additionalContext; (b) when no python3 works (fake one that exits 1), exit code 0 and a systemMessage.

Run ruff, pytest, `claude plugin validate solution`, then ./check, and show me the outputs. Don't commit yet: I want to try it in a real session first.

**What I did:**

A web-fetch helper agent read code.claude.com/docs/en/hooks and /plugins-reference for me. It reported: hooks/hooks.json is auto-loaded and needs the top-level "hooks" wrapper; SessionStart matcher can be omitted (matches all); output via hookSpecificOutput.additionalContext; systemMessage is top-level, shown to the user (it marked "shown for SessionStart" as likely, not confirmed); timeout is in seconds, default 600 for command hooks; CLAUDE_PLUGIN_ROOT is both substituted in the command and exported as an env var.
I wrote solution/hooks/hooks.json (SessionStart, no matcher, timeout 10, called through `bash` so the exec bit doesn't matter), solution/hooks/run.sh (handler name checked against [a-z_]; one python3 version probe with stdin from /dev/null; no in-script timeout, relying on the hooks.json timeout), solution/hooks/handlers/session_start.py and tests/test_run_sh.py (2 tests). I removed tests/.gitkeep.
ruff first flagged PLW1510 (subprocess.run without check); I added check=False and it passed. pytest: 2 passed. `claude plugin validate solution`: passed with warnings (no author, no LICENSE for the plugin directory, no icon, network hosts not declared). ./check: only the README FAIL left, plus a WARN for 1 uncommitted worklog entry. Not committed, as asked.

**Files changed:** solution/hooks/hooks.json, solution/hooks/run.sh, solution/hooks/handlers/session_start.py, tests/test_run_sh.py, tests/.gitkeep (deleted), .worklog/2026-12-04T173221Z-sessionstart-hook-loop.md

**Where it stands:** waiting for them: they will try it in a real session before committing.
