#!/bin/bash
# Fabrique l'EPUB, le pousse sur GitHub et attend qu'il soit réellement en ligne.
set -euo pipefail
cd "$(dirname "$0")"
URL="https://valentin-droid.github.io/mon-journal/journal.epub"
python3 construire.py "$@"
git config user.name "Mon journal"
git config user.email "63446112+Valentin-Droid@users.noreply.github.com"
git add -A
git diff --cached --quiet || git commit -qm "Édition du $(date +%F)"
git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q origin HEAD:main
attendu=$(shasum -a 256 docs/journal.epub | cut -d' ' -f1)
for _ in $(seq 1 27); do
  recu=$(curl -fsSL -m 15 "$URL?v=$RANDOM" 2>/dev/null | shasum -a 256 | cut -d' ' -f1) || true
  if [ "$recu" = "$attendu" ]; then echo "En ligne : $URL"; exit 0; fi
  sleep 20
done
echo "Poussé, mais pas encore en ligne après 9 minutes : $URL" >&2
exit 1
