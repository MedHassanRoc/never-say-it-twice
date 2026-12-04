"""SessionStart handler: for now, only says the plugin is loaded."""

import json
import sys


def main() -> None:
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": "never-say-it-twice is loaded.",
            }
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
