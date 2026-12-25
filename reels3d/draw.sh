#!/usr/bin/env bash
# Unlock the designs in memory-backed storage, draw this machine's share, lock the frames again.
set -euo pipefail
PASS="$(printf %s "$PASS" | tr -d '[:space:]')"; export PASS
W=$(mktemp -d /dev/shm/reel.XXXX); trap 'rm -rf "$W"' EXIT
openssl enc -d -aes-256-cbc -pbkdf2 -iter 300000 -in reels3d/private.enc -out "$W/p.pem" -pass env:PASS
unset PASS
for n in designs job; do
  openssl pkeyutl -decrypt -inkey "$W/p.pem" -pkeyopt rsa_padding_mode:oaep -in "reels3d/$n.key" -out "$W/$n.k"
  openssl enc -d -aes-256-cbc -pbkdf2 -in "reels3d/$n.enc" -out "$W/$n.tgz" -pass "file:$W/$n.k"
  mkdir -p "$W/$n" && tar -xzf "$W/$n.tgz" -C "$W/$n"
done
mkdir -p "$W/frames" out
python -B "$W/job/clips.py" "$1" "$2" "$W/designs" "$W/job" "$W/frames" 2>&1 | grep -E "^(done|error|Error)|Traceback|line [0-9]" || true
ls "$W/frames" | wc -l
tar -czf "$W/f.tgz" -C "$W/frames" . && openssl enc -aes-256-cbc -pbkdf2 -salt -in "$W/f.tgz" -out out/frames.enc -pass "file:$W/job.k"
