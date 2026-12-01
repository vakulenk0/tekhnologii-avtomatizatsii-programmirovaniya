#!/usr/bin/env bash
set -euo pipefail

if [[ $(uname -s) != Linux || ! -r /etc/os-release ]]; then
  echo 'Запускайте только на отдельной учебной ВМ Debian 12.' >&2
  exit 2
fi
# shellcheck disable=SC1091
source /etc/os-release
if [[ ${ID:-} != debian || ${VERSION_ID:-} != 12 || ${VERSION_CODENAME:-} != bookworm ]]; then
  echo 'Нужна отдельная чистая ВМ Debian 12 bookworm.' >&2
  exit 2
fi
if [[ ${1:-} != --clean-lab-vm || $# != 1 ]]; then
  echo 'Подтвердите назначение ВМ аргументом --clean-lab-vm.' >&2
  exit 2
fi
if [[ $EUID != 0 ]]; then
  echo 'На отдельной ВМ запустите через sudo.' >&2
  exit 2
fi

conflicts=()
for pkg in docker.io docker-compose docker-compose-v2 docker-doc podman-docker containerd runc; do
  state=$(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true)
  if [[ $state == installed ]]; then
    conflicts+=("$pkg")
  fi
done
if (( ${#conflicts[@]} )); then
  printf 'Конфликтующие пакеты: %s. Используйте чистую ВМ.\n' "${conflicts[*]}" >&2
  exit 3
fi

apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
key=$(mktemp)
trap 'rm -f -- "$key"' EXIT
curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
  https://download.docker.com/linux/debian/gpg --output "$key"
install -m 0644 "$key" /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<EOF_SOURCE
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: bookworm
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF_SOURCE
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
