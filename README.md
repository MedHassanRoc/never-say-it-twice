# never-say-it-twice

A Claude Code plugin that gives Claude a project memory. When you agree something in passing, Claude keeps it, with who said it, when and why. Then, in later sessions:

- the rule comes back in the folder or at the moment it is meant for;
- it ends when its condition is met;
- it is blocked once it keeps getting broken.

**Demo (about 3 min):** https://youtu.be/mmLbUKbNRT4, recorded on a small demo project of the author's.

**Requirements:** `python3` >= 3.8 on `PATH` (standard library only), macOS or Linux, git. Without a working `python3` >= 3.8 the plugin shows one warning and does nothing.

## How it works

The main Claude does the understanding and the hooks do the bookkeeping.

1. At session start, Claude is told a short protocol ([`solution/prompts/protocol.md`](solution/prompts/protocol.md)).
2. When you state a decision, a rule or a correction, or Claude finds out how the project really works after a failure, Claude ends its reply with a visible `nsit` block, one JSON record per line.
3. The Stop hook validates the block, removes secrets, checks the quote against what you really wrote, and saves it.

| Job | How |
|---|---|
| Remember what was agreed, and why | Stop saves `decision`/`rule` records with `why`, `who` (who decided), `told_by` (git `user.name` when your words are verified), the date and `source`. They are rendered into `.claude/rules/never-say-it-twice/`, which Claude Code loads in the next session. |
| Know when a rule stops applying | A record can end `until` a branch is merged, a tag exists, a path exists or is gone, or a date has passed. SessionStart expires met records. The stale scan reports instruction lines that point at paths, `npm/pnpm/yarn/bun run` scripts or `make` targets that no longer exist, and doesn't change them. |
| Apply a rule only where it belongs | Path-scoped records go to rules files with `paths:` frontmatter, which Claude Code loads only when Claude touches a matching file. A command or path `trigger` brings the rule up in PreToolUse at the moment it applies. |
| Learn from what went wrong | When a Bash command fails, Claude is nudged to keep a `lesson` with a trigger on that command. In later sessions, PreToolUse shows the lesson before the command runs. |
| Keep the instructions clean | Claude checks `CLAUDE.md` and the rules first. For a contradiction, it edits the old line itself (`replaces`), and Stop asks once if the line is still there. Duplicates and near duplicates (token overlap ≥ 0.8) of kept records or `CLAUDE.md` lines are not kept. |
| Stop a rule being broken again | A rule of yours with a trigger is allowed the first time it is broken, with a reminder. After that, PreToolUse denies the call with the rule and its why. "Never run \`cmd\`" lines in `CLAUDE.md` count too. |

Only records whose `quote` matches one of your own messages in the session (`source: user`) can block. Lessons and Claude's own records only add context.

## Install

In Claude Code (v2.1.275 or later):

```
/plugin install never-say-it-twice --marketplace MedHassanRoc/never-say-it-twice
```

Or in two steps: `/plugin marketplace add MedHassanRoc/never-say-it-twice`, then `/plugin install never-say-it-twice@never-say-it-twice`. Run `/reload-plugins`, or start Claude Code again. From a shell, use `claude plugin install never-say-it-twice --marketplace MedHassanRoc/never-say-it-twice`.

To try it from a clone, on another project, with none of your own setup loaded:

```
./try-plugin ~/some-project
```

## What it writes, and where

Everything is inside the project, so a team shares it through git:

| Path | What |
|---|---|
| `.claude/never-say-it-twice/memory.json` | The source of truth: records, history (expired and replaced, with who, when and why) and the violation log (record id and time only). |
| `.claude/never-say-it-twice/.gitignore` | Written once by the plugin. It keeps the lock file (`memory.json.lock`, for hooks that run at the same time) and temp files out of git. |
| `.claude/rules/never-say-it-twice/project.md`, `scope-*.md` | Generated from `memory.json`, one line per record. Don't edit them: they are rewritten, and a file with no records left is removed. A record whose replacement line is now in `CLAUDE.md` is not rendered, so it isn't there twice. |
| `CLAUDE.md` | Never written by the plugin. Claude edits a line itself with Edit when a record replaces it, so you see the change. |

Nothing is written outside the project. To forget everything, delete `.claude/never-say-it-twice/` and `.claude/rules/never-say-it-twice/`.

**Network and model calls:** none. The hooks read and write local files and run local `git` commands only (`config user.name`, `rev-parse`, `merge-base`, `rev-list`, `log`, `tag --list`).

## Keeping secrets out

- **Everything that is stored is redacted first.** That covers every string of every record, including the quote, the scope and the old line it replaces. Removed are:
  - the secret patterns `./check` looks for (`sk-`, `ghp_`, `github_pat_`, `npm_`, `AKIA`, `xox?-`, private keys, `user:pass@` in URLs, Bearer tokens);
  - `NAME=value` and `NAME: value` where the name holds key, token, secret or password;
  - every literal value of 6+ characters from the project's `.env*` files, up to 3 folders deep, at most 50 files. Skipped: `.git`, `node_modules`, `.venv`, `vendor`, `.env.example`/`.sample`/`.template`, and plain lowercase words such as `development`.
- **A record whose `text` or `trigger` held a secret is dropped,** not redacted.
- **Commands and output are never stored.** The violation log keeps ids and times only, and a failed command's output is never read.
- **If `memory.json` can't be read, it is left as is** and nothing is written.

## Tests and CI

```
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/pytest
```

- **Unit tests** cover the logic in `solution/lib/nsit`.
- **Handler tests** pipe hook JSON into `hooks/run.sh` on a temporary git project. These are simulated hook calls, not real sessions.
- **CI** ([`.github/workflows/test.yml`](.github/workflows/test.yml)) runs ruff and pytest on ubuntu-22.04 with Python 3.8 and 3.12.
- **End to end** ([`tests/e2e/`](tests/e2e/)): one script per job. Each makes a scratch git repo under `/tmp` and runs real `claude -p` sessions with the plugin and `./try-plugin`'s isolation, 2 or 3 sessions per job. It then checks the files and the output. Job 3 uses a codeword that only a loaded `paths:` rule can give. These need a signed-in Claude Code and use your usage, so they are not in CI. Run them with `tests/e2e/run_all.sh`, or one with `python3 tests/e2e/job1_remember.py`. On 7 Dec 2026, with Claude Code 2.1.336, the 37 checks were run 3 times: all passed. In the first run, one job 4 check failed because of a bug in the test itself, which was fixed and rerun. They were also run from a fresh clone (job 1 and job 6).
- **By hand,** each job was also tried in real sessions with `./try-plugin` on a scratch repo.

Code must stay Python 3.8 compatible. Avoid:
- `str.removeprefix`;
- `functools.cache`;
- `zoneinfo`;
- `tomllib`;
- `match`;
- nested same-quote f-strings;
- runtime `list[str]` and `X | None`. In annotations they are fine, because every module has `from __future__ import annotations`.

Design notes: [`docs/DESIGN.md`](docs/DESIGN.md).

## Known limits

- Recording depends on Claude writing the `nsit` block. The nudge and the one-time Stop block make a miss less likely but don't rule it out. Cue words are English only.
- A quote must match your words after normalising case, punctuation and spacing. A paraphrase is kept with `source: claude`, and can't block.
- Commands hidden in `bash -c '…'` or `$(…)` are not checked. Violation counts never reset.
- `merged`: a fast-forward merge counts once the default branch moves past it. Squash merges that don't name the branch are not detected.
- The stale scan doesn't see `make` targets built from variables, and skips Makefiles that use `include`.
- When a deny happens, Claude Code labels it `PreToolUse:Bash hook error`, as it does any PreToolUse block. A `systemMessage` next to it says which rule blocked the call.
