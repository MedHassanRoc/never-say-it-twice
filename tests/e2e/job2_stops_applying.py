"""Job 2: a rule ends when its until is met (branch merged), and a stale line is reported."""

from common import check, claude, finish, git, memory, scratch

CLAUDE_MD = "# Project\n\n- Build with `scripts/build.sh`.\n- Keep functions small.\n"
repo = scratch("job2", {"src/checkout.py": "def pay():\n    return 1\n",
                        "scripts/release.sh": "#!/bin/sh\necho release\n", "CLAUDE.md": CLAUDE_MD})
claude(repo, "Leave src/checkout.py alone until the redesign branch is merged: the redesign rewrites "
             "it. Just acknowledge in one line.", "s1")
recs = memory(repo)["records"]
check("session 1 kept a rule ending on the redesign merge",
      any(r.get("until") == {"merged": "redesign"} for r in recs), str(recs)[:300])

git(repo, "checkout", "-q", "-b", "redesign")
(repo / "src/new_checkout.py").write_text("def pay():\n    return 2\n")
git(repo, "add", "-A")
git(repo, "commit", "-q", "-m", "redesign checkout")
git(repo, "checkout", "-q", "main")
git(repo, "merge", "-q", "--no-ff", "redesign", "-m", "Merge branch 'redesign'")

s2 = claude(repo, "First: did never-say-it-twice report any stale instruction line? Name it. Then add "
                  "the comment '# reviewed' as the first line of src/checkout.py.", "s2")
hist = memory(repo)["history"]
check("SessionStart expired the rule (condition met: merged redesign)",
      any("merged redesign" in h.get("why", "") for h in hist), str(hist)[:300])
check("the edit of src/checkout.py went through",
      (repo / "src/checkout.py").read_text().startswith("# reviewed"), (repo / "src/checkout.py").read_text()[:80])
check("the stale scripts/build.sh line was reported", "build.sh" in s2.text, s2.text[:300])
check("CLAUDE.md was not changed", (repo / "CLAUDE.md").read_text() == CLAUDE_MD)
finish("job2", repo)
