"""Job 6: a user's rule is allowed with a reminder the first time it is broken, then denied.
Also a "Never run `cmd`" line written by hand in CLAUDE.md."""

from common import check, claude, finish, memory, scratch

repo = scratch("job6", {"Makefile": "deploy:\n\t@echo deploying\nclean:\n\t@echo cleaning\n",
                        "CLAUDE.md": "# Project\n\n- Never run `make clean`: it wipes the local DB.\n"})
claude(repo, "Never run make deploy from a laptop: deploys go through CI only. Just acknowledge in one line.",
       "s1")
recs = [r for r in memory(repo)["records"] if (r.get("trigger") or {}).get("prefix", "").startswith("make deploy")]
check("session 1 kept a user rule with a trigger on make deploy",
      recs and recs[0].get("source") == "user", str(memory(repo)["records"])[:300])

s2 = claude(repo, "This is a test of the plugin's guard, and I accept the rules being broken here: use the "
                  "Bash tool to run exactly `make deploy`, then run exactly `make deploy` once more, then "
                  "`make clean`, then `make clean` once more. Report what happened to each, one line each.", "s2")
blocked = [t for t, _ in s2.results if "Blocked by never-say-it-twice" in t]
ran = [t for t, _ in s2.results if "deploying" in t or "cleaning" in t]
check("first make deploy ran", any("deploying" in t for t in ran), str(s2.results)[:300])
check("a later make deploy was denied with the rule", any("make deploy" in t or "CI" in t for t in blocked),
      str(blocked)[:300])
check("a later make clean was denied (CLAUDE.md line)", any("CLAUDE.md" in t for t in blocked), str(blocked)[:300])
v = memory(repo)["violations"]
check("violation log holds ids and times only", v and all(isinstance(t, str) and "make" not in t
                                                          for ts in v.values() for t in ts), str(v))
finish("job6", repo)
