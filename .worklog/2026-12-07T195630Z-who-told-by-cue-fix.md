**Their words:**

Tested job 1 by hand with try-plugin on an empty repo.
Session 1: Claude emitted the nsit block and Stop said "added r1". project.md has r1 with the why, the date and source user.
Session 2: [what Claude answered].
Two bugs:
1. who shows "MH", not Julia. The record had no who field, so the protocol doesn't ask for it. Make the protocol ask for who when the user names who decided or agreed, and show it in an example. If the who / told-by split from my earlier message isn't done yet, do it now.
2. False cue: Stop blocked on "never" inside a path (never-say-it-twice). Cues must match whole words only, not parts of paths or hyphenated names. Add a test.
Fix both, run ./check, commit, push.

**What I did:**

They reported their own manual test (session 1 worked; session 2's answer was left as a placeholder in their message, so I don't know what Claude answered). I did not run those sessions.
Bug 1: the protocol now has a `who` line ("the person who decided or agreed, when the user names them") and the decision example carries "who":"Julia" (22 lines). They referred to an earlier message about a who / told-by split; I never received such a message in this chat. I implemented my own reading:
- `who` is the person who decided or agreed, as Claude writes it.
- `told_by` is set by the hook: git user.name when the quote is verified, else "claude".
- `who` defaults to `told_by`. Claude can't set `told_by` or `source` (both ignored).
- Rendered lines show "(Julia, told by MH, date, source)" when the two differ.
- I updated DESIGN.md.
Bug 2: cues now need a boundary that isn't a word character, `/`, `.`, `\`, `~` or `-`. Tests:
- These no longer match: never-say-it-twice, ~/dev/never-say-it-twice, src/never/, always.py, until_done, a Windows path.
- These still match: "Never.", "(always)", a quoted "never", and a real "never" after a path.
- A simulated Stop test shows a path with "never" doesn't block.
- A simulated Stop test checks that Julia becomes `who` and the git user `told_by`.
ruff passed, pytest 113 passed; ./check showed only the README FAIL (plus a WARN for 1 uncommitted entry, included in the commit). I committed as b3dac62 and pushed. My first `gh run` check showed the previous run's jobs, because the new run wasn't registered yet. Polling by commit found run 47905349771: passed on 3.8 and 3.12.

**Files changed:** solution/prompts/protocol.md, solution/lib/nsit/{records,capture,render,cues}.py, docs/DESIGN.md, tests/{test_cues,test_records,test_render,test_handlers}.py, .worklog/2026-12-07T195630Z-who-told-by-cue-fix.md

**Where it stands:** done; pushed (origin/main = b3dac62), CI green. Waiting for them to confirm the who/told_by reading and to say what happened in session 2.
