#!/usr/bin/env bash
# Создаёт и очищает только собственную временную папку и процесс.
set -euo pipefail

work=$(mktemp -d "${TMPDIR:-/tmp}/tap-lab1.XXXXXX")
worker=''
cleanup() {
  if [[ -n $worker ]]; then
    kill "$worker" 2>/dev/null || true
    wait "$worker" 2>/dev/null || true
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT

printf '== Файлы и каталоги ==\n'
mkdir -p "$work/input" "$work/work"
printf '%s\n' 'INFO boot' 'WARN cache' 'INFO done' 'WARN cache' > "$work/input/events.txt"
cp "$work/input/events.txt" "$work/work/staging.txt"
mv "$work/work/staging.txt" "$work/work/events.txt"
find "$work" -type f -print
cmp "$work/input/events.txt" "$work/work/events.txt"

printf '\n== Права доступа ==\n'
chmod 640 "$work/work/events.txt"
if [[ $(uname -s) == Darwin ]]; then
  mode=$(stat -f '%Lp' "$work/work/events.txt")
else
  mode=$(stat -c '%a' "$work/work/events.txt")
fi
[[ $mode == 640 ]]
printf 'events.txt: %s (rw-r-----)\n' "$mode"

printf '\n== Обработка текста ==\n'
LC_ALL=C grep '^WARN ' "$work/work/events.txt" | LC_ALL=C sort | LC_ALL=C uniq -c
warn_count=$(awk '$1 == "WARN" { n++ } END { print n+0 }' "$work/work/events.txt")
[[ $warn_count == 2 ]]
printf 'Количество WARN: %s\n' "$warn_count"

printf '\n== Процесс ==\n'
sleep 45 &
worker=$!
if [[ $(uname -s) == Darwin ]]; then
  # A restricted test host may prohibit ps even for its own child.
  ps -p "$worker" -o pid= -o comm= 2>/dev/null || jobs -l
else
  ps -p "$worker" -o pid= -o comm=
fi
kill -0 "$worker"
kill "$worker"
wait "$worker" 2>/dev/null || true
worker=''
printf 'Дочерний sleep остановлен\n'
printf '\nПроверки пройдены.\n'
