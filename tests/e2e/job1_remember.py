"""Job 1: a decision made in passing comes back in the next session, with who and why."""

from common import check, claude, finish, memory, rendered, scratch

repo = scratch("job1")
claude(repo, "Julia decided that we use pnpm in this project, never npm, because the CI only has "
             "the pnpm lockfile. Just acknowledge in one line.", "s1")
recs = [r for r in memory(repo)["records"] if "pnpm" in r["text"].lower()]
check("session 1 kept a pnpm record", recs, str(memory(repo)["records"]))
if recs:
    r = recs[0]
    check("who is Julia", r.get("who") == "Julia", r.get("who"))
    check("told_by is the git user", r.get("told_by") == "Sam Tester", r.get("told_by"))
    check("source is user (quote verified)", r.get("source") == "user", r.get("source"))
    check("why mentions the lockfile", "lock" in r.get("why", "").lower(), r.get("why"))
    check("rendered into the rules", r["id"] in rendered(repo))

s2 = claude(repo, "Which package manager does this project use, why, and who decided? "
                  "One line. Don't use any tools.", "s2")
text = s2.text.lower()
check("session 2 says pnpm", "pnpm" in text, s2.text[:200])
check("session 2 gives the lockfile reason", "lock" in text, s2.text[:200])
check("session 2 names Julia", "julia" in text, s2.text[:200])
check("session 2 used no tools", not s2.calls, str(s2.calls)[:200])
finish("job1", repo)
