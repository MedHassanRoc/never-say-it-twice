**Their words:**

Decision on language: Python 3, standard library only at runtime, compatible down to Python 3.8.

Why: the organizers said the README is where we list what the scoring run needs, so a declared python3 fits their process. It's on almost every macOS (Command Line Tools, which git already needs) and Linux dev machine. JSON from hooks is easy to handle and the logic is easy to unit test.
Why 3.8 and not newer: Ubuntu 20.04 is still supported by Claude Code and ships 3.8. It costs us almost nothing.
Rejected: bash + awk (parsing hook JSON by hand is fragile and hard to test), bash + jq (jq not guaranteed on Linux), Node (not guaranteed).

Safety net: each hook goes through a tiny bash launcher. If python3 is missing, it exits 0 with a systemMessage saying what to install. Then the plugin does nothing and stores nothing, so it can never keep a secret, and Claude Code keeps working.

README will state "Requirements: python3 >= 3.8" at the top.

Confirm you see no blocker. No code yet.

**What I did:**

I checked the local tools: Python 3.12.3, no python3.8 or uv, Docker present (Windows Docker Desktop), Claude Code 2.1.336. I confirmed there is no blocker and raised three points for the plan: the launcher must check the Python version, not only that python3 exists (the macOS python3 stub); we need a real 3.8 run (via Docker) because local is 3.12; and the 3.8 language limits to avoid. No code written.

**Files changed:** .worklog/2026-12-04T171812Z-python-decision-check.md (this entry)

**Where it stands:** done; waiting for their next step.
