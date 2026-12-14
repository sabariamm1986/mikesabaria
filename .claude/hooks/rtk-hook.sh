#!/usr/bin/env bash
# PreToolUse(Bash) hook: RTK's official Claude Code hook (`rtk hook claude`).
# Passes the command through untouched if RTK isn't installed yet.
RTK="$(command -v rtk || echo "$HOME/.local/bin/rtk")"
[ -x "$RTK" ] || exit 0
exec "$RTK" hook claude
