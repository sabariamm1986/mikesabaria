#!/usr/bin/env bash
# SessionStart hook: make sure the RTK binary exists in this container.
# Cloud containers start fresh, so ~/.local/bin/rtk is gone each new session.
# Uses RTK's official install.sh (vendored copy, reviewed), pinned to a release.
set -u
RTK_VERSION="${RTK_VERSION:-v1.3.0}"
BIN="$HOME/.local/bin/rtk"

# Put ~/.local/bin on PATH for the session's Bash tool, so rewritten `rtk ...` commands run.
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$CLAUDE_ENV_FILE"
fi

if [ -x "$BIN" ] || command -v rtk >/dev/null 2>&1; then
  exit 0
fi

RTK_VERSION="$RTK_VERSION" sh "$CLAUDE_PROJECT_DIR/.claude/hooks/rtk-install.sh" >&2 \
  || echo "ensure-rtk: RTK install failed; Bash commands will run without RTK." >&2
exit 0
