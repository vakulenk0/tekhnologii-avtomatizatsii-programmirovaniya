#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source_dir=../LAB2/app/board/templates/board
dest=.runtime/templates
test -f "$source_dir/index.html"
mkdir -p -- "$dest"
cp -R -- "$source_dir/." "$dest/"
cp -- templates/hosting_note.html "$dest/hosting_note.html"
(cd -- "$dest" && pwd -P)
