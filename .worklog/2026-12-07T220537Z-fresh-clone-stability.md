**Their words:**

All six jobs pass end to end. Two last checks tonight:
1. Fresh checkout: clone origin into /tmp, and from that clone run pytest (in its own venv), ./check, and the job1 and job6 e2e scripts against the clone's solution/. Nothing from this folder (no .venv, caches or local state). Tell me anything that only worked here.
2. Stability: the judges play each scenario 3 times. Run run_all.sh 2 more times and show the pass count per job over the 3 runs. Fix only real plugin failures; for a test bug, say so.
Then commit if anything changed, and push.

**What I did:**

Fresh checkout:
- I cloned origin (0429962) into /tmp/nsit-fresh-GsGM/repo: nothing untracked or ignored.
- New venv: ruff passed, pytest 215 passed, ./check "All good".
- From the clone, I ran the job1 (10/10) and job6 (5/5) e2e scripts. The job6 session 2 log shows the plugin loaded from /tmp/nsit-fresh-GsGM/repo/solution, with no reference to my working folder.
- I found nothing that only worked here.
Stability: I ran run_all.sh twice more from the working repo. Both runs: every job passed all its checks, no FAIL. Counting per job, I found the total is 37 checks (10+5+6+4+7+5), not the 42 I had told them and written in the README. I corrected the README line (37 checks, 3 runs, the first-run job 4 test bug, plus the fresh-clone run) and commit it with this entry and push.
No plugin failures, so no plugin code changed.

**Files changed:** README.md, .worklog/2026-12-07T220537Z-fresh-clone-stability.md

**Where it stands:** done once the push below goes through. Left: the demo video (theirs).
