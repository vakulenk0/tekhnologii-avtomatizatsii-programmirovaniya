#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source_dir=../LAB2/app/board/templates/board
dest=.runtime/templates
test -f "$source_dir/index.html"
# Only project HTML is copied here. Container UID 10001 must be able to read it,
# including when the caller uses umask 077 for the separate .env file.
[[ ! -L .runtime && ! -L "$dest" && ! -L "$dest/index.html" && ! -L "$dest/hosting_note.html" ]] || {
    printf 'Путь к шаблонам не должен быть символической ссылкой.\n' >&2
    exit 2
}
install -d -m 0755 -- "$dest"
install -m 0644 -- "$source_dir/index.html" "$dest/index.html"
install -m 0644 -- templates/hosting_note.html "$dest/hosting_note.html"
(cd -- "$dest" && pwd -P)
