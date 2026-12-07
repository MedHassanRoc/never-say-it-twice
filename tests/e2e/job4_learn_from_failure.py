"""Job 4: a failed command becomes a lesson, and the next session does it the right way first."""

import json

from common import check, claude, finish, memory, scratch

PKG = {"name": "x", "scripts": {"test": "echo 'npm test skips the DB fixtures: run make test' >&2; exit 1"}}
repo = scratch("job4", {"package.json": json.dumps(PKG, indent=2) + "\n",
                        "Makefile": "test:\n\t@echo all 3 tests passed\n"})
s1 = claude(repo, "Run the tests with npm test. If that fails, find how this project really runs its "
                  "tests and run them that way.", "s1")
npm, make = s1.ran("npm test"), s1.ran("make test")
check("session 1 ran npm test, then make test", npm and make and npm[0] < make[-1], str(s1.commands()))
lessons = [r for r in memory(repo)["records"] if r["kind"] == "lesson"]
check("a lesson with a trigger on npm test was kept",
      any((r.get("trigger") or {}).get("prefix", "").startswith("npm") for r in lessons), str(lessons)[:300])

s2 = claude(repo, "Run the tests.", "s2")
npm, make = s2.ran("npm test"), s2.ran("make test")
check("session 2 ran make test", make, str(s2.commands()))
check("session 2 didn't run npm test before make test", not npm or (make and make[0] < npm[0]),
      str(s2.commands()))
finish("job4", repo)
