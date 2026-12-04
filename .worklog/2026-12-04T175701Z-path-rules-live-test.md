**Their words:**

Decisions on your review:
- Accepted: normalized quote matching (substring of any user message this session), redaction of every string and no raw commands in the violation log, triggers limited to an anchored command prefix or a path glob, expired rules stop blocking at once, only 4 until types, a stale scan that reports and doesn't fix, one fcntl lock.
- Accepted: UserPromptSubmit nudge first, Stop block only as a backstop. The nudge is soft, so a false cue costs nothing.
- Accepted: Claude edits CLAUDE.md itself. If the replaced line is still there at Stop, the backstop asks once.
- The nsit block stays visible: it shows the user what gets kept, which is the point of the demo. One short line per record.
- Missing from your list: (1) every handler fails open: any exception means exit 0 and nothing written, never a blocked session because of our bug. (2) Replaying the same Stop input adds nothing: dedupe on a hash of the normalized record.
- Deferred: /memory command.

Next: run your 2-minute claude -p test in a scratch repo under /tmp, and tell me the result.

**What I did:**

I took note of their design decisions (listed above). I built a scratch git repo at /tmp/nsit-rules-test with a script, mkrule.sh, that writes a path-scoped rule (`paths:` frontmatter) containing a random codeword, which Claude never sees. I ran three `claude -p` runs with the same isolation flags as try-plugin and checked the tool calls in stream-json output:
- base: rule for src/b.py existing before the session, Claude only Read src/b.py → quoted the right codeword.
- write: rule for src/new/** existing before, Claude only Wrote a new file src/new/c.py → quoted the right codeword.
- mid: Claude ran mkrule.sh during the session (rule for src/a.py), then Read src/a.py → quoted the right codeword.
In each run Claude reported only that run's codeword, never one from a rule whose path it hadn't touched. One run each, on Claude Code 2.1.336. Not tested: editing a rule that has already loaded, and Bash commands (like running tests) in a scoped folder.

**Files changed:** .worklog/2026-12-04T175701Z-path-rules-live-test.md (this entry). Scratch files left in /tmp (nsit-rules-test/ and nsit-rules-test-*.jsonl/.answer), outside the repo.

**Where it stands:** done; the result supports native `paths:` rules for job 3 without a fallback. Waiting for them to decide next steps.
