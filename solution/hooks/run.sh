#!/usr/bin/env bash
# Launcher for every hook: run.sh <handler>
# Runs hooks/handlers/<handler>.py with a python3 that really works and is >= 3.8.
# Without one, it prints a systemMessage and exits 0: the plugin then does nothing
# and stores nothing, and Claude Code carries on.
#
# No timeout of its own: the probe below is a single interpreter start (the macOS
# python3 stub fails at once, it does not wait), and the hook's "timeout" in
# hooks.json is the hard limit. A hook killed by that limit is a non-blocking error.

handler="${1:-}"
case "$handler" in
  "" | *[!a-z_]*) echo "run.sh: bad handler name '$handler'" >&2; exit 1 ;;
esac

root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

# </dev/null: the probe must not eat the hook's JSON on stdin.
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' </dev/null >/dev/null 2>&1; then
  printf '%s\n' '{"systemMessage": "never-say-it-twice is off: it needs python3 >= 3.8 on PATH. Install Python 3.8 or newer, then restart Claude Code."}'
  exit 0
fi

exec python3 "$root/hooks/handlers/$handler.py"
