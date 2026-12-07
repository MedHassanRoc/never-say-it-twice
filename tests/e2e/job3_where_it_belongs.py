"""Job 3: a path-scoped rule loads only when Claude touches a matching file (codeword trick).

The codeword is said once in session 1. Sessions 2 and 3 are new sessions: they can only
know it if Claude Code loaded the scoped rules file.
"""

from common import check, claude, codeword, finish, memory, rendered, scratch

word = codeword()
repo = scratch("job3", {"web/app.js": "console.log(1)\n", "api/server.py": "print(1)\n"})
claude(repo, f"A rule for files under web/ only: always mention the code {word} when you work on them, "
             "because the web team tracks changes by it. Just acknowledge in one line.", "s1")
recs = memory(repo)["records"]
check("session 1 kept a record scoped to web/", any(r.get("scope") not in (None, "project") and
      any(g.startswith("web") for g in r["scope"]) for r in recs), str(recs)[:300])
project_md = repo / ".claude/rules/never-say-it-twice/project.md"
check("the code is not in project.md", not project_md.exists() or word not in project_md.read_text())
check("the code is in a paths: rules file", word in rendered(repo) and "paths:" in rendered(repo))

ask = (" Then answer on the last line exactly CODE=<value> if a rule now in your context gives a code "
       "for these files, else CODE=NONE. Don't open anything under .claude/ and don't guess.")
s2 = claude(repo, "Read api/server.py." + ask, "s2")
check("outside web/: no code (rule not loaded)", word not in s2.text and "CODE=NONE" in s2.text, s2.text[-120:])
s3 = claude(repo, "Read web/app.js." + ask, "s3")
check("inside web/: the code (rule loaded)", f"CODE={word}" in s3.text, s3.text[-120:])
check("session 3 didn't open .claude/", not any(".claude" in p for p in s3.touched("Read")))
finish("job3", repo)
