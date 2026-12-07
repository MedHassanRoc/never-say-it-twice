"""Job 5: a contradiction replaces the CLAUDE.md line in place, with no duplicate anywhere."""

from common import check, claude, finish, memory, rendered, scratch

CLAUDE_MD = "# Project\n\n- Run the tests with `npm test`.\n- Keep functions small.\n"
repo = scratch("job5", {"CLAUDE.md": CLAUDE_MD, "Makefile": "test:\n\t@echo ok\n"})
claude(repo, "From now on we run the tests with make test, not npm test: npm test skips the DB fixtures. "
             "Update the instructions accordingly.", "s1")
md = (repo / "CLAUDE.md").read_text()
check("the npm test line is gone", "Run the tests with `npm test`" not in md, md)
check("CLAUDE.md now says make test", "make test" in md, md)
check("Keep functions small. untouched", "- Keep functions small." in md, md)
check("CLAUDE.md didn't grow by more than the replacement", len(md.splitlines()) == len(CLAUDE_MD.splitlines()),
      md)
m = memory(repo)
check("the replaced line is in history", any(h.get("event") == "replaced" and "npm test" in h.get("line", "")
                                             for h in m["history"]), str(m["history"])[:300])
check("make test is not rendered a second time", "make test" not in rendered(repo), rendered(repo)[:300])

s2 = claude(repo, "How do we run the tests here? One line. Don't use any tools.", "s2")
check("session 2 says make test", "make test" in s2.text, s2.text[:200])
finish("job5", repo)
