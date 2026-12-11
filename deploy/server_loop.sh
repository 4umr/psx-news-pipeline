#!/usr/bin/env bash
# The server's loop (started by systemd, psx-pipeline.service). Same work as one GitHub loop job after
# another: newest code, Research Lab levels, the pipeline under the watchdog, state backup, intraday archive.
# Which host runs the passes is set by config server.primary (pipeline/lease.py): GitHub by default, this server covers.
set -u
cd /opt/psx-pipeline || exit 1
export PATH="$PWD/.venv/bin:$PATH" PIPELINE_HOST=oracle TZ=Asia/Karachi PYTHONUNBUFFERED=1
export GITHUB_REPOSITORY="${GITHUB_REPOSITORY:-4umr/psx-news-pipeline}"
for v in TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID TELEGRAM_ADMIN_CHAT_ID GITHUB_TOKEN; do
  [ -n "${!v:-}" ] || { echo "Missing $v in /etc/psx-pipeline.env"; sleep 300; exit 1; }
done
mkdir -p state/lab
while :; do
  git fetch -q origin main && git reset -q --hard origin/main  # newest code (state/ is ignored by git, never touched)
  pip install -q -r requirements.txt >/dev/null 2>&1 || true
  # last night's Research Lab levels for the level alerts (encrypted branch, read only)
  if git fetch -q --depth=1 origin lab-data 2>/dev/null && git show FETCH_HEAD:lab.tgz.enc > /tmp/lab.tgz.enc; then
    # GitHub's secret holds the token followed by two line breaks, and the workflows encrypt with it as is
    ok=""
    for KEY in "$TELEGRAM_BOT_TOKEN"$'\n\n' "$TELEGRAM_BOT_TOKEN"; do
      KEY="$KEY" openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:KEY -in /tmp/lab.tgz.enc 2>/dev/null \
        | tar xz -C state/lab 2>/dev/null && { ok=1; break; }
    done
    [ -n "$ok" ] || echo "Research Lab levels not refreshed"
  fi
  JOB_MINUTES=100 BACKUP_SECONDS=300 STALE_MINUTES=15 \
    bash .github/run_watchdog.sh auto "$GITHUB_REPOSITORY" "$GITHUB_TOKEN"
  bash .github/backup_state.sh "$GITHUB_REPOSITORY" "$GITHUB_TOKEN"
  shopt -s nullglob
  have=$(GH_TOKEN="$GITHUB_TOKEN" gh release view intraday -R "$GITHUB_REPOSITORY" --json assets --jq '.assets[].name' 2>/dev/null || true)
  have_a=$(GH_TOKEN="$GITHUB_TOKEN" gh release view archive -R "$GITHUB_REPOSITORY" --json assets --jq '.assets[].name' 2>/dev/null || true)
  for f in state/intraday/*.csv.gz; do
    n=$(basename "$f")
    rel=intraday; known="$have"
    case "$n" in archive-*) rel=archive; known="$have_a";; esac
    printf '%s\n' "$known" | grep -qx "$n" && continue
    GH_TOKEN="$GITHUB_TOKEN" gh release upload "$rel" "$f" -R "$GITHUB_REPOSITORY" && echo "Archived $n" || true
  done
  shopt -u nullglob
  sleep 5
done
