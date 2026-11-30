#!/usr/bin/env bash
# Copies state/state.json to the orphan 'state' branch: one commit, force-pushed, so the history never grows.
# Called after every run and every 10 minutes while the market-hours loop is open (a killed job then loses
# at most 10 minutes of memory instead of the whole chunk).
# Usage: bash .github/backup_state.sh <owner/repo> <token>
set -u
[ -f state/state.json ] || { echo "No state to back up"; exit 0; }
repo="$1"; token="$2"
# Never replace a newer copy: with the Oracle server as the main host, a GitHub job on standby still has the
# (older) copy it restored at its start, and the server's backup must win (compare the '_saved' stamps).
saved() { python3 -c 'import json,sys
try: print(int(json.load(sys.stdin).get("_saved", 0)))
except Exception: print(0)'; }
mine=$(saved < state/state.json)
theirs=$(curl -sf -H "Authorization: Bearer ${token}" -H "Accept: application/vnd.github.raw"   "https://api.github.com/repos/${repo}/contents/state.json?ref=state" | saved || echo 0)
if [ "${theirs:-0}" -gt "${mine:-0}" ]; then
  echo "The backup branch already has a newer copy; nothing to push"
  exit 0
fi
tmp=$(mktemp -d)
cp state/state.json "$tmp/state.json"
cd "$tmp" || exit 0
git init -q -b state
git config user.name "pipeline-bot"
git config user.email "pipeline-bot@users.noreply.github.com"
git add state.json
git commit -qm "state backup $(date -u +%FT%TZ)"
if git push -qf "https://x-access-token:${token}@github.com/${repo}.git" state; then
  echo "State backed up at $(date -u +%H:%M) UTC"
else
  echo "Backup push failed (will retry next time)"
fi
