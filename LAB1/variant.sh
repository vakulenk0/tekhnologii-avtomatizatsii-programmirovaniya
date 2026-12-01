#!/usr/bin/env bash
# Задание 4.1.3.14: номер операции = остаток от деления варианта на 10 + 1.
set -euo pipefail
usage() {
  cat >&2 <<'TEXT'
Использование: variant.sh НОМЕР_ВАРИАНТА ПАРАМЕТРЫ...
1: КАТАЛОГ (поиск Bot)       6: КАТАЛОГ СТРОКА
2: PID... (свой учебный sleep в текущем сеансе)
3: СТРОКА (поиск /var/log)   7: СТРОКА (число процессов)
4: ФАЙЛ СТРОКА (без строки)  8: СТРОКА (список процессов)
5: СТРОКА ФАЙЛ               9: ИМЯ_ФАЙЛА КАТАЛОГ (права 740)
10: PID NICE (0–19, свой учебный sleep в текущем сеансе)
TEXT
  exit 2
}
[[ $# -ge 2 && $1 =~ ^[1-9][0-9]{0,2}$ ]] || usage
(( $1 <= 254 )) || usage
operation=$(( $1 % 10 + 1 ))
shift
search() {
  local dir
  [[ -d $1 && -r $1 && -n $2 ]] || usage
  dir=$(cd -- "$1" && pwd -P)
  find -P "$dir" -type f -exec sh -c '
    needle=$1
    shift
    for file do
      [ -r "$file" ] || continue
      grep -IlF -- "$needle" "$file" || [ "$?" -eq 1 ] || exit 1
    done
  ' sh "$2" {} +
}
count_lines() {
  [[ -f $1 && -r $1 && -n $2 ]] || usage
  NEEDLE=$2 awk -v mode="$3" '((index($0, ENVIRON["NEEDLE"]) > 0) == mode) { n++ } END { print n+0 }' <"$1"
}
selected_processes() {
  [[ -n $1 ]] || usage
  ps -eo pid=,comm= | NEEDLE=$1 awk '{
    line=$0
    sub(/^[[:space:]]*[0-9]+[[:space:]]+/, "", line)
    if (index(line, ENVIRON["NEEDLE"])) print $0
  }'
}
require_demo_pid() {
  local record uid sid comm self_sid
  [[ $(uname -s) == Linux && $EUID != 0 && $1 =~ ^[1-9][0-9]*$ ]] || usage
  self_sid=$(ps -p $$ -o sid= | tr -d '[:space:]')
  record=$(ps -p "$1" -o uid= -o sid= -o comm=) || usage
  read -r uid sid comm <<<"$record"
  [[ $uid == "$EUID" && $sid == "$self_sid" && $comm == sleep ]] || {
    echo 'Укажите PID своего процесса sleep из этого учебного сеанса.' >&2; exit 2;
  }
}
case $operation in
  1) [[ $# == 1 ]] || usage; search "$1" Bot ;;
  2)
    for pid in "$@"; do require_demo_pid "$pid"; done
    for pid in "$@"; do
      kill -TERM "$pid"
      for _ in {1..25}; do
        if ! kill -0 "$pid" 2>/dev/null; then break; fi
        sleep 0.1
      done
      if kill -0 "$pid" 2>/dev/null; then
        echo "PID $pid ещё существует" >&2; exit 1
      fi
      printf 'PID %s завершён\n' "$pid"
    done ;;
  3) [[ $# == 1 ]] || usage; search /var/log "$1" ;;
  4) [[ $# == 2 ]] || usage; count_lines "$1" "$2" 0 ;;
  5) [[ $# == 2 ]] || usage; count_lines "$2" "$1" 1 ;;
  6) [[ $# == 2 ]] || usage; search "$1" "$2" ;;
  7) [[ $# == 1 ]] || usage; selected_processes "$1" | awk 'END { print NR+0 }' ;;
  8) [[ $# == 1 ]] || usage; selected_processes "$1" ;;
  9)
    [[ $# == 2 && $1 != */* && $1 != . && $1 != .. && -n $1 && -d $2 ]] || usage
    target=$(cd -- "$2" && pwd -P)/$1
    (umask 077; set -o noclobber; : >"$target")
    chmod 740 "$target"
    printf '%s\n' "$target" ;;
  10)
    [[ $# == 2 && $2 =~ ^([0-9]|1[0-9])$ ]] || usage
    require_demo_pid "$1"
    renice -n "$2" -p "$1"
    ps -p "$1" -o pid= -o ni= -o comm= ;;
esac
