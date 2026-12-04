**Their words:**

Good catches, all three accepted:
1. The launcher runs python3 and checks the version (>= 3.8) with a short timeout. It doesn't just check that the command exists, because the macOS stub would pass that.
2. Real 3.8 run: we use Docker locally (python:3.8-slim) once we have tests, and a CI matrix (3.8 + 3.12) on GitHub Actions later. Not now: no tests yet means pytest exits with code 5.
3. Keep the 3.8 limits list. It goes in the README dev section later, not in CLAUDE.md.

Now set up dev tooling only, no plugin code yet:
- .venv at the repo root (already ignored), with pytest, pytest-cov and ruff listed in requirements-dev.txt
- pyproject.toml at the root, used for tool config only: ruff with target-version py38, pytest with testpaths = ["tests"]
- tests/ at the repo root, outside solution/, so the installed plugin stays lean

Then run ./check and show me the full output. I expect 2 FAILs for now (solution/ is empty, README is still the brief). Tell me if anything else fails.

Commit as "chore: configure python dev tooling" and push.

**What I did:**

I wrote requirements-dev.txt (pytest, pytest-cov, ruff, unpinned) and pyproject.toml (ruff target py38, pytest testpaths tests). I created tests/ with an empty .gitkeep so git tracks it, made .venv with Python 3.12.3 and installed pytest 9.2.0, pytest-cov 7.1.0 and ruff 0.17.6. `ruff check .` passed; pytest ran no tests (exit 5, as they expected). I ran ./check: the 2 expected FAILs plus 1 WARN for 2 uncommitted worklog entries, nothing else failing. Then I committed as a5440e2 with those entries and pushed to origin/main. This entry is written after the push and goes in the next commit.

**Files changed:** requirements-dev.txt, pyproject.toml, tests/.gitkeep, .worklog/2026-12-04T172214Z-python-dev-tooling.md

**Where it stands:** done; pushed (origin/main = a5440e2).
