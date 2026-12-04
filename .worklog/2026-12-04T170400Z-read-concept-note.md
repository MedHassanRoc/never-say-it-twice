**Their words:**

Small correction on your point 7: --setting-sources only skips settings. A plugin data dir (CLAUDE_PLUGIN_DATA) should still work under try-plugin, to verify. I still want memory in the project, for other reasons: one store per project, the judge can read it, and a team shares it through git.

Next, my concept note: .private/concept-note.md. I wrote it after kick-off, in French. Ideas only, no code. It stays local (.private/ is in .git/info/exclude): never commit it, never copy it into the repo.

Read it as background, not as a spec: the kit and the README win when they disagree. Don't act on it yet. Confirm you have it and list the 3 points from it that matter most for scoring.

**What I did:**

I took their correction: a plugin data dir may still work under try-plugin (not verified yet), and memory stays in the project by their choice. I read their local concept note, confirmed `.private/` is listed in `.git/info/exclude`, and replied with the 3 points from it that matter most for scoring, plus where it differs from the kit. I did not copy any of the note into the repo and did not act on it.

**Files changed:** .worklog/2026-12-04T170400Z-read-concept-note.md (this entry)

**Where it stands:** done; waiting for their next step. Whether CLAUDE_PLUGIN_DATA works under try-plugin is still to check.
