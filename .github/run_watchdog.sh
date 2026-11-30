#!/usr/bin/env bash
# Runs one pipeline command with a watchdog (added 30 Nov 2026 after Friday 27 Nov: a check froze at 12:45,
# GitHub killed the job at 13:26 as 'cancelled', so no next job was asked for, and nothing watched the market
# until about 17:00).
#
#   bash .github/run_watchdog.sh "<command>" <owner/repo> <token>
#
# - The pipeline writes the time to state/heartbeat before, during and after every pass. If that file is older
#   than STALE_MINUTES, the pass is frozen: stop it (TERM, then KILL after 30 s), note it in
#   state/watchdog.log (the next start tells the owner), and for the loop commands start again in this job.
# - The job's work ends by JOB_MINUTES (default 105) so saving, backing up and handing over always happen well
#   before GitHub's 125-minute limit. A loop is started with the minutes that are left.
# - The state is copied to the backup branch every 10 minutes while it runs.
# - A crash of a loop command is restarted after 30 s (at most 3 times).
set -u
cmd="$1"; repo="$2"; token="$3"
budget="${JOB_MINUTES:-105}"; stale="${STALE_MINUTES:-15}"
hb=state/heartbeat; wlog=state/watchdog.log
mkdir -p state
start=$(date +%s); end=$((start + budget * 60)); last_backup=$start
loop=0; case "$cmd" in auto*|loop*) loop=1 ;; esac
crashes=0; rc=0

while :; do
  now=$(date +%s); left=$(( (end - now) / 60 ))
  args="$cmd"
  if [ "$loop" = 1 ]; then
    [ "$left" -lt 3 ] && break
    case "$cmd" in *--minutes*) ;; *) args="$cmd --minutes $left" ;; esac
  fi
  date +%s > "$hb"
  echo "Starting: python -m pipeline $args"
  python -m pipeline $args &
  pid=$!; killed=0
  while kill -0 "$pid" 2>/dev/null; do
    sleep 10
    now=$(date +%s)
    if [ $((now - last_backup)) -ge "${BACKUP_SECONDS:-600}" ]; then
      bash .github/backup_state.sh "$repo" "$token" || true
      last_backup=$now
    fi
    beat=$(cat "$hb" 2>/dev/null || echo "$now")
    case "$beat" in ''|*[!0-9]*) beat=$now ;; esac
    quiet=$((now - beat))
    if [ "$quiet" -gt $((stale * 60)) ] || [ "$now" -gt $((end + 300)) ]; then
      mins=$((quiet / 60))
      echo "::warning::Watchdog: no sign of life for ${mins} minutes; stopping the frozen process"
      kill -TERM "$pid" 2>/dev/null || true
      for _ in $(seq 30); do sleep 1; kill -0 "$pid" 2>/dev/null || break; done
      kill -KILL "$pid" 2>/dev/null || true
      echo "$beat $mins" >> "$wlog"
      killed=1
    fi
  done
  rc=0; wait "$pid" || rc=$?
  if [ "$killed" = 1 ]; then
    rc=0
    [ "$loop" = 1 ] && continue
    break
  fi
  if [ "$rc" != 0 ] && [ "$loop" = 1 ] && [ "$crashes" -lt 3 ]; then
    crashes=$((crashes + 1))
    echo "::warning::The loop stopped with an error (exit $rc); starting it again in 30 seconds"
    sleep 30
    continue
  fi
  break
done
exit "$rc"
