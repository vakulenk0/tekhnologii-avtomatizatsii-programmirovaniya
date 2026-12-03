#!/usr/bin/env bash
# Проверяет вариант №3 на выдуманном текстовом файле; ВМ не требуется.
set -euo pipefail

lab=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
fixture="$lab/fixtures/variant3.txt"

expect_count() {
  local expected=$1 needle=$2 actual
  actual=$(bash "$lab/variant.sh" 3 "$fixture" "$needle")
  if [[ $actual != "$expected" ]]; then
    printf 'Ошибка: без подстроки «%s» ожидалось %s, получено %s.\n' "$needle" "$expected" "$actual" >&2
    exit 1
  fi
  printf 'OK: без подстроки «%s»: %s\n' "$needle" "$actual"
}

expect_invalid() {
  local description=$1 output rc=0
  shift
  output=$(bash "$lab/variant.sh" 3 "$@" 2>&1) || rc=$?
  if [[ $rc != 2 ]] || [[ $output != Использование:* ]]; then
    printf 'Ошибка: %s: ожидался код 2 и подсказка, получен код %s.\n%s\n' "$description" "$rc" "$output" >&2
    exit 1
  fi
  printf 'OK: %s, код %s\n' "$description" "$rc"
}

expect_count 4 'WARN'
expect_count 0 'event'
expect_count 5 '.*'
expect_invalid 'не указана подстрока' "$fixture"
expect_invalid 'файл не найден' "$fixture/missing" 'WARN'
