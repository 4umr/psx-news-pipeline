#!/usr/bin/env bash
# lock.sh NAME DIR: pack DIR and lock it for the drawing machines (reels3d/NAME.enc + NAME.key).
# A fresh random key per file, itself locked with the public key. The plain key stays in KEYDIR (private).
set -euo pipefail
cd "$(dirname "$0")"; n=$1; d=$2; : "${KEYDIR:?private folder for the plain key}"
umask 077; openssl rand -hex 32 > "$KEYDIR/$n.k"
tar -czf - -C "$d" . | openssl enc -aes-256-cbc -pbkdf2 -salt -out "$n.enc" -pass "file:$KEYDIR/$n.k"
openssl pkeyutl -encrypt -pubin -inkey public.pem -pkeyopt rsa_padding_mode:oaep -in "$KEYDIR/$n.k" -out "$n.key"
