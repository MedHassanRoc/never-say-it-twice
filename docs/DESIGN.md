# Design

**Core idea:** the main Claude does the understanding, the hooks do the bookkeeping. No model calls of our own and no network calls. The runtime is Python 3.8+ with the standard library only, started by `hooks/run.sh`.

## How it works

1. **Telling Claude what to keep.** At SessionStart, the plugin tells Claude how to record what matters. When the user states a decision, a rule or a correction, or Claude learns how the project really works after a failure, Claude ends its reply with a fenced block tagged `nsit`. The block holds one short JSON record per line. It stays visible, so the user sees what gets kept.
2. **Saving the block.** The **Stop** hook reads `last_assistant_message` and runs each record through these steps:
   - validate it;
   - remove secrets;
   - check the quote against the transcript;
   - drop it if it is a duplicate;
   - save it.

   Hooks write the files directly, so this works in headless runs and asks for no permission.
3. **Asking for a missing record.** When the user's prompt looks like a rule ("always", "never", "from now on", "we decided", "until", "instead of"), **UserPromptSubmit** adds a soft nudge to record it. If the reply still has no record, the **Stop** hook blocks once as a backstop and asks Claude to record it or say why not. `stop_hook_active` prevents loops.

## Record format

```
{"kind":"rule","text":"Use pnpm, not npm","why":"lockfile is pnpm","quote":"we use pnpm here, never npm",
 "scope":["frontend/**"],"trigger":{"tool":"Bash","prefix":"npm install"},
 "until":{"merged":"redesign"},"replaces":"- Run `npm install` first"}
{"op":"expire","id":"r3","why":"redesign merged"}
```

| Field | Rules |
|---|---|
| `kind` | `decision`, `rule` or `lesson` |
| `text`, `why` | Required. One line each. |
| `quote` | The user's own words. |
| `who` | The person who decided or agreed, as Claude writes it when the user names them. Defaults to `told_by`. |
| `told_by` | Set by the hook: who told Claude. git `user.name` (else `"user"`) when the quote is verified, else `"claude"`. |
| `when` | Set by the hook, never by Claude. |
| `source` | Set by the hook: `user` if the quote matches a user message in the transcript, else `claude` (and the unverified quote is dropped). |
| `id` | Set by the hook (`r1`, `r2`, …). Shown in the rendered rules, so Claude can name a record later. |
| `scope` | Path globs, or `"project"`. |
| `trigger` | A Bash command prefix anchored at the start, or `{"tool":"Edit\|Write","glob":…}`. Nothing else. |
| `until` | Exactly one of these keys: `merged` (branch), `tag` (glob), `exists` or `gone` (path), `date` (`YYYY-MM-DD`). Free-text conditions are rejected. |
| `replaces` | The exact old line in an instruction file. |
| `op` | `{"op":"expire","id":…,"why":…}` ends a record. |

## Storage (all in the project, shared through git)

- **`.claude/never-say-it-twice/memory.json`** is the source of truth. It holds the records, their history (what was replaced or expired, when and why) and violation counters. A counter keeps the rule id and the time only, never the raw command. Writes use one `fcntl` lock and are atomic: a temp file, then `os.replace`. The folder's own `.gitignore` keeps the lock and temp files out of git.
- **`.claude/rules/never-say-it-twice/*.md`** are generated from `memory.json`. Project-wide items go in `project.md`. Each path scope gets its own file with `paths:` frontmatter, so Claude Code loads it natively only where it belongs. Each line shows the id, kind, rule, why, who (and told by, if different), date, source and, if any, when it ends.
- **`CLAUDE.md`** is never appended to. When a record says `replaces`, Claude makes the edit itself with Edit, so the user sees and accepts the diff. At Stop the hook looks for the old line (list marker and spacing ignored). If it is gone, the hook logs it in history once, with by, who, told_by, when and why. It also marks the record `in_instructions`: the record stays in `memory.json` (why, history, trigger) but is not rendered, because its rule now lives in `CLAUDE.md`. If it is still there, Stop blocks once and asks Claude to edit it or say why it stays.

## The six jobs

1. **Remember what was agreed.** `decision` records with why, who and when are rendered into the rules files and loaded in the next session.
2. **Stops applying.**
   - **Expiry:** at SessionStart the hook checks each `until` and expires the record with why `condition met: ...`, then re-renders. PreToolUse checks `date`, `exists` and `gone` on every call, so those stop blocking at once. `merged` means the branch tip is in the default branch (origin's, else `main`, else `master`) and that branch has moved past it, or a merge commit on it names the branch (so a branch deleted after its merge still counts). Squash merges that don't name the branch are not detected. Without git, `merged` and `tag` stay open.
   - **Stale lines:** at SessionStart the hook scans `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md` and the rendered rules for backticked spans that no longer resolve. That covers relative paths whose parent folder exists, `npm`/`pnpm`/`yarn`/`bun run` scripts missing from `package.json`, and `make` targets missing from the Makefile (skipped if it uses `include`). It reports the lines to Claude, at most 10, and tells the user how many. It doesn't fix them.
3. **Where it belongs.** Path scope uses native `paths:` rules. The moment scope uses PreToolUse: when a command or path matches a `trigger`, the rule is added as `additionalContext`, only then.
4. **Learn from failure.** PostToolUseFailure on Bash nudges Claude: once you find out how the project really does it, record a `lesson` with a trigger on the failing command's prefix (tool + subcommand). It stores nothing and never reads the error output. PreToolUse then shows the lesson before that command in later sessions.
5. **Clean instructions.** The protocol tells Claude to read `CLAUDE.md` and the rendered rules before recording. It should keep nothing that is already there, use `replaces` (editing the line itself) for a contradicted instruction line, and use `expire` then a new record for a kept one. The hook skips exact duplicates (hash of the normalised record) and near duplicates: Jaccard token overlap ≥ 0.8, common words left out and negations kept. Those are compared with active records of the same scope and with `CLAUDE.md` lines. It reports `duplicate of rX` or `duplicate of CLAUDE.md line N`. A record that adds its own trigger or until is kept. Rendered files hold one line per record.
6. **Stop it being broken.** A rule with a `trigger` counts violations: rules and decisions with `source: user` only; lessons and Claude's own records are context only. The first break is allowed with a reminder. Every later one gets a PreToolUse `deny` with the rule, the why and how to end it (the record's own expire line), plus a `systemMessage` for the user. The docs show both a JSON deny and an exit-2 block labelled `hook error`; no documented field changes that label. The log keeps id and time only. Each part of a compound command (`&&`, `||`, `;`, `|`, `&`, outside quotes) is checked. Lines in `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` with never / don't / do not before a backticked command count too (id `md-xxxxxx`).

## Safety

- **Fail open.** Any exception in a handler means exit 0, nothing written and Claude Code carries on. If no `python3` ≥ 3.8 works, `run.sh` shows a `systemMessage` and the plugin stays off.
- **Only the user's own words can block.** A record counts as a user rule only if its normalised `quote` is a substring of a user message from this session, and only user rules can block. Text read in files or tool output never becomes a rule by itself.
- **Never keep a secret.** Before anything is saved, these are removed from every string:
  - known secret patterns;
  - any literal value found in the project's `.env*` files.

  If a record still looks like a secret, it is dropped.
- **Replay adds nothing.** Running the same Stop input twice writes nothing new, because records are deduped by their hash.

## Decisions and evidence

- **The review led to these changes to the first plan:**
  - normalised quote matching;
  - triggers limited to a prefix or a glob;
  - only 4 `until` types;
  - the stale scan reports instead of fixing;
  - the UserPromptSubmit nudge comes first, with Stop as a backstop;
  - Claude edits `CLAUDE.md` itself;
  - fail-open handlers and replay dedupe were added.

  A `/memory` command is deferred.
- **What the docs confirm.** Stop gets `last_assistant_message`, `stop_hook_active` and `transcript_path`. A PreToolUse `deny` works in `claude -p`. PostToolUseFailure, PreToolUse and UserPromptSubmit can all return `additionalContext`.
- **Live test (Claude Code 2.1.336, `claude -p`, one run each).** Each rule held a random codeword that Claude never saw, so quoting it proves the rule loaded. A path-scoped rule loaded:
  - on Read of a matching file;
  - on Write of a **new** matching file;
  - when the rule file was **written mid-session**.

  No rule loaded for paths Claude didn't touch. So job 3 needs no fallback for rules recorded in the same session. This codeword check becomes our end-to-end test for job 3.

## Layout

```
solution/
  hooks/hooks.json, run.sh
  hooks/handlers/   session_start, user_prompt_submit, pre_tool_use, post_tool_use_failure, stop
  prompts/          protocol.md: what SessionStart tells Claude
  lib/nsit/         records (validate, dedupe, apply)  store (lock, atomic write)  redact
                    transcript (user's words)  cues  capture (Stop)  render  hook (plumbing)
                    triggers  guard (PreToolUse)  instructions (CLAUDE.md lines)  failure
                    conditions (until)  stale
tests/              unit tests of lib/nsit, plus run.sh/handlers as subprocesses
```
