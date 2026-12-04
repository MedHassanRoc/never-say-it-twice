**Their words:**

Decisions:
- Accepted: ignore when/id from Claude, skip lowercase-word .env values and .env.example/.sample/.template, leave prose like "Token: rotate weekly" alone.
- Change: read .env* files up to 3 folders deep, because monorepos keep things like apps/api/.env. Skip .git, node_modules, .venv and vendor, max 50 files. Add a test.
- Commit now, without the 3.8 run. Say in the commit body that 3.8 is not verified yet. I'm enabling Docker's WSL integration, and we run the 3.8 check before the next commit.
Commit as "feat: add record validation, redaction and atomic store" and push.

**What I did:**

I added env_files() in redact.py: os.walk from the project root, entering folders up to 3 levels below it, skipping .git, node_modules, .venv and vendor, in sorted order, stopping at 50 files; env_values() now reads those. I added two tests: one with .env files at several depths and in skipped folders (only apps/api/.env and a/b/c/.env count; a/b/c/d/.env, the skipped folders and .env.example don't), and one with 60 files capped at 50. ruff passed; pytest 63 passed (Python 3.12). I committed as 426e213, with a body saying Python 3.8 is not verified yet, and pushed to origin/main.

**Files changed:** solution/lib/nsit/redact.py, tests/test_redact.py, .worklog/2026-12-04T180805Z-env-depth-commit.md

**Where it stands:** done; pushed (origin/main = 426e213). The Python 3.8 Docker run is still to do before the next commit.
