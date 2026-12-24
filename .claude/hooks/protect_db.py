"""PreToolUse hook: stop Claude from damaging the Spendly SQLite database.

Exit code 2 blocks the tool call and sends stderr back to Claude.
This is a guardrail against accidents, not a security sandbox.
"""

import json
import re
import sys

DB_NAME = re.compile(r"expense_tracker\.db", re.IGNORECASE)

# Wildcards that would sweep up the database without naming it.
DB_WILDCARD = re.compile(r"\*\.db\b|\bexpense_\*", re.IGNORECASE)

DESTRUCTIVE = re.compile(
    r"(?<![\w.-])(rm|rmdir|rd|del|erase|ri|mv|move|cp|copy|ren|truncate|unlink|shred"
    r"|tee|dd|sc|ac|remove-item|move-item|copy-item|rename-item|new-item|clear-item"
    r"|clear-content|set-content|add-content|out-file)(?![\w-])"
    # A redirect counts only when the database is its target.
    r"|>\|?\s*[\"']?[^\s;&|<>\"']*expense_tracker\.db"
    r"|(?<!\w)-delete\b|::(delete|write\w*|move|replace)\b|\.(restore|read)\b"
    r"|\b(drop\s+table|delete\s+from|alter\s+table|update\s+\w+\s+set)\b"
    r"|\b(os\.(remove|replace)|shutil\.move|unlink\(|write_bytes)"
    r"|\bopen\([^)]*,\s*[\"'][wa]"
    r"|\bgit\s+(checkout|restore)\b",
    re.IGNORECASE,
)

# `git clean -x` and `git stash --all` remove gitignored files, the database included.
GIT_REMOVES_IGNORED = re.compile(
    r"\bgit\s+clean\b(?![^;&|]*(\s-[a-z]*n|--dry-run))[^;&|]*\s-[a-wyz]*x"
    r"|\bgit\s+stash\b[^;&|]*\s(--all\b|-a\b)",
    re.IGNORECASE,
)


def block_reason(tool_name, tool_input):
    if tool_name in ("Bash", "PowerShell"):
        command = tool_input.get("command", "")
        if GIT_REMOVES_IGNORED.search(command):
            return "This git command would remove expense_tracker.db."
        named = DB_NAME.search(command) or DB_WILDCARD.search(command)
        if named and DESTRUCTIVE.search(command):
            return "This command could delete or overwrite expense_tracker.db."
        return None

    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if DB_NAME.search(re.split(r"[\\/]", path)[-1]):
        return "expense_tracker.db must not be edited directly."
    return None


def main():
    payload = json.load(sys.stdin)
    reason = block_reason(payload.get("tool_name", ""), payload.get("tool_input", {}))
    if reason:
        print(f"Blocked by protect_db hook: {reason} Ask the user first.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
