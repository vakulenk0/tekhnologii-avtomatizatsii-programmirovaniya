#!/usr/bin/env bash
set -euo pipefail

if [[ $(uname -s) != Linux || ! -r /etc/os-release ]]; then
  echo 'Запустите этот скрипт на учебной ВМ Debian 12.' >&2
  exit 2
fi
# shellcheck disable=SC1091
source /etc/os-release
if [[ ${ID:-} != debian || ${VERSION_ID:-} != 12 || $EUID != 0 ]]; then
  echo 'Запустите через sudo на учебной ВМ Debian 12.' >&2
  exit 2
fi

printf '%s\n' "${PRETTY_NAME}"
ip -brief address
ip route
getent hosts download.docker.com
systemctl is-active docker
printf "\n== Команды для отчёта ==\n"
docker -v
hostname
docker ps -a
printf "\n== Дополнительные проверки ==\n"
docker version --format 'Client: {{.Client.Version}} Server: {{.Server.Version}}'
docker compose version
docker buildx version
docker run --rm hello-world
