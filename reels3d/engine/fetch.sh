#!/usr/bin/env bash
# fetch.sh RUN DEST KEY: download and unlock the frames of a finished drawing run
set -euo pipefail; R=repos/4umr/psx-news-pipeline; T=$(mktemp -d)
gh api "$R/actions/runs/$1/artifacts?per_page=50" --jq '.artifacts[]|select(.name|startswith("frames"))|[.id,.name]|@tsv' > $T/l
while read -r id n; do (gh api "$R/actions/artifacts/$id/zip" > $T/$n.zip && python3 -I -m zipfile -e $T/$n.zip $T/$n && openssl enc -d -aes-256-cbc -pbkdf2 -in $T/$n/frames.enc -pass "file:$3" | tar -xzf - -C "$2") & done < $T/l; wait; wc -l < $T/l
