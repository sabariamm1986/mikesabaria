#!/usr/bin/env bash
# SessionStart hook: install the Config Pack plugins enabled in .claude/settings.json
# if this container doesn't have them yet (cloud containers start with an empty
# plugin cache). Uses each plugin's official `claude plugin install` command.
set -u
cd "$CLAUDE_PROJECT_DIR" || exit 0
REG="$HOME/.claude/plugins/installed_plugins.json"
missing=$(python3 -I - "$CLAUDE_PROJECT_DIR/.claude/settings.json" "$REG" "$CLAUDE_PROJECT_DIR" <<'PY'
import json, sys, os
s = json.load(open(sys.argv[1]))
try: reg = json.load(open(sys.argv[2])).get("plugins", {})
except Exception: reg = {}
for p, on in s.get("enabledPlugins", {}).items():
    if on and not any(r.get("scope") == "project" and r.get("projectPath") == sys.argv[3]
                      and os.path.isdir(r.get("installPath", "")) for r in reg.get(p, [])):
        src = s.get("extraKnownMarketplaces", {}).get(p.split("@", 1)[1], {}).get("source", {})
        print(p + " " + (src.get("repo") or src.get("url") or "-"))
PY
)
[ -z "$missing" ] && exit 0
while read -r p mkt; do
  if [ "$mkt" = "-" ]; then
    claude plugin install "$p" --scope project </dev/null >&2
  else  # marketplace declared in settings: pass its source so it's added first
    claude plugin install "${p%@*}" --marketplace "$mkt" --scope project </dev/null >&2
  fi || echo "ensure-plugins: failed to install $p" >&2
done <<< "$missing"
