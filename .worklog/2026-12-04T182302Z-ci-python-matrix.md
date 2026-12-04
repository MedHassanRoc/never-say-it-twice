**Their words:**

Docker won't start in WSL tonight, I'm not spending more time on it. Plan B: add a GitHub Actions workflow that runs ruff and pytest on ubuntu-22.04 with Python 3.8 and 3.12. Commit as "ci: test on python 3.8 and 3.12", push, then check the run with gh and show me the result.

**What I did:**

I wrote .github/workflows/test.yml: push to main and pull requests, ubuntu-22.04, a matrix of Python 3.8 and 3.12 (fail-fast off), pip install -r requirements-dev.txt, then pytest -v. ruff runs only in the 3.12 job, since it checks against py38 whatever Python runs it. I committed as c8b2634 (with the previous worklog entry) and pushed. My first `gh run` call failed with a 404 because gh resolved to the `upstream` starter repo; I reran with `-R MedHassanRoc/never-say-it-twice`. Run 47396849031 succeeded:
- 3.8 job: Python 3.8.18, pytest 8.3.5, 63 passed.
- 3.12 job: Python 3.12.16, ruff all checks passed, 63 passed.
The only annotations were Node.js 20 deprecation warnings for actions/checkout@v4 and setup-python@v5.

**Files changed:** .github/workflows/test.yml, .worklog/2026-12-04T182302Z-ci-python-matrix.md

**Where it stands:** done; Python 3.8 compatibility is now verified in CI (origin/main = c8b2634).
