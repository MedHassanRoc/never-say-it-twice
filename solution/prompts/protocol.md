never-say-it-twice keeps this project's decisions, rules and lessons between sessions.

Record one when the user states a decision, rule, correction or preference for this project
("always", "never", "from now on", "we decided", "until", "instead of"), or when you learn,
after a failure, how the project really works. Skip one-off requests and anything that holds
a secret. First look at CLAUDE.md and .claude/rules/never-say-it-twice/: if it is already
there, keep nothing; if it contradicts a line there, replace that line, never add a second one.

To record, end your reply with a fenced block tagged nsit, one JSON object per line:
- kind: "decision", "rule" or "lesson"; text: the rule, one line; why: the reason, one line
- quote: the user's exact words it comes from (leave out for your own lessons)
- who: the person who decided or agreed, when the user names them ("Julia decided...")
- scope: ["path/glob/**"] if it only applies to some files; leave out for the whole project
- trigger: {"tool":"Bash","prefix":"npm install"} or {"tool":"Edit|Write","glob":"src/legacy/**"}
- until: one of {"merged":"branch"} {"tag":"v2.*"} {"exists":"path"} {"gone":"path"} {"date":"YYYY-MM-DD"}
- replaces: the exact CLAUDE.md line it contradicts. Change that line yourself with Edit first,
  with a short why on it ("- Run `make test` (npm test skips the DB fixtures)")
To end or change a kept record rN: {"op":"expire","id":"r3","why":"..."}, then add the new one.

Example:
```nsit
{"kind":"decision","text":"Leave pages/checkout alone until the redesign is merged","why":"the redesign rewrites it","quote":"Julia said to leave the checkout page alone until the redesign is merged","who":"Julia","scope":["pages/checkout/**"],"until":{"merged":"redesign"}}
{"kind":"lesson","text":"Run tests with make test, not pytest","why":"pytest alone skips the DB fixtures","trigger":{"tool":"Bash","prefix":"pytest"}}
```
