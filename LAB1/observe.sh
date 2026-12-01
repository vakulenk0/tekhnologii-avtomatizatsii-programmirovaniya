#!/usr/bin/env bash
set -euo pipefail

if [[ $(uname -s) != Linux || ! -r /etc/os-release ]]; then
  echo 'Запустите этот скрипт на гостевой Debian 12.' >&2
  exit 2
fi
# shellcheck disable=SC1091
source /etc/os-release
if [[ ${ID:-} != debian || ${VERSION_ID:-} != 12 ]]; then
  echo 'Нужна Debian 12 (bookworm).' >&2
  exit 2
fi
printf '\n== ОС и оболочка ==\n'
printf '%s\n' "${PRETTY_NAME}"
uname -m
bash --version | sed -n '1p'

printf '\n== Сеть ==\n'
ip -brief address
ip route
getent hosts debian.org
printf '\n== Установленные пакеты и sshd ==\n'
dpkg-query -W -f='${Package}\t${Version}\n' mc openssh-server
systemctl is-active ssh
if [[ -n ${SSH_CONNECTION:-} ]]; then
  printf 'Сеанс SSH: да\n'
else
  printf 'Сеанс SSH: нет (запущено не из SSH-сеанса)\n'
fi
