**Their words:**

Job 5 tested with try-plugin: Claude edited the CLAUDE.md line in place (npm test → make test), "Keep functions small." untouched, and the record had replaces. Works.
One problem: the same instruction now sits in CLAUDE.md and in project.md (r1). That's a duplicate, which job 5 forbids. Fix: a record whose replaces was applied stays in memory.json (why, history, trigger) but is not rendered. The protocol asks Claude to add a short why to the new CLAUDE.md line.
Also: don't make users gitignore memory.json.lock. The plugin writes .claude/never-say-it-twice/.gitignore with the lock in it. Update the README.

Last build step: tests/e2e/, one script per job. Each sets up a scratch repo under /tmp, runs claude -p with the same flags as try-plugin across 2 sessions, and asserts on files and output (use the codeword trick where it helps). They are real runs, so not in CI (they need a login). Run each once, show me a pass/fail table, fix what fails.
Then: ./check 0 FAIL, every worklog entry committed, push.

**What I did:**

They reported their own job 5 try-plugin test (it worked, but r1 showed up in both CLAUDE.md and project.md). I did not run it.
- edef61f: once a record's replaced line is gone, the record is marked `in_instructions`. It stays in memory.json (why, history, trigger, so it still guards) but render skips it. This also covers the case where the replacement lands after the one-time block. The protocol asks for a short why on the new CLAUDE.md line (24 lines now). The test file was shared with the next item, so I staged a version without the .gitignore test for this commit. The previous worklog entry went in here too.
- a92c42c: store.locked writes .claude/never-say-it-twice/.gitignore (memory.json.lock, *.tmp) the first time. A test checks with git that memory.json is tracked and the lock isn't. I updated README and DESIGN.md.
- pytest: 215 passed (ruff hit PLW1510 once, then fixed).
I wrote tests/e2e/: common.py (scratch repo under /tmp, claude -p with try-plugin's flags plus stream-json and --allowedTools Bash Read Edit Write Glob Grep, parsing, PASS/FAIL), job1…job6 scripts (2–3 sessions each; job 3 uses a codeword), and run_all.sh, which runs them in parallel. Not named test_*.py, so pytest and CI don't collect them.
I started the run in the background. These e2e files are not committed yet; results are not in yet.

**Files changed:** solution/lib/nsit/{capture,render,records,store}.py, solution/prompts/protocol.md, tests/test_handlers.py, README.md, docs/DESIGN.md, tests/e2e/{common.py,job1_remember.py,job2_stops_applying.py,job3_where_it_belongs.py,job4_learn_from_failure.py,job5_clean_instructions.py,job6_stop_breaking.py,run_all.sh}, .worklog/2026-12-07T215446Z-no-dup-render-e2e-start.md

**Where it stands:** not finished. The e2e run is in progress; next: the pass/fail table, fixes, ./check, commit and push.
