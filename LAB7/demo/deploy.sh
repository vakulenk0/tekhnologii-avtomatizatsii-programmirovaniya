#!/usr/bin/env bash
# Каждый вызов выполняется на отдельном одноразовом GitHub-hosted runner.
set +x
set -euo pipefail

env_name=${1:-}
case "$env_name" in
  lab7-demo-staging|lab7-demo-production) ;;
  *) printf 'Неизвестная демонстрационная среда.\n' >&2; exit 2 ;;
esac
[[ $# == 1 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted && $(uname -s) == Linux ]] ||
  { printf 'Нужен одноразовый GitHub-hosted Linux runner.\n' >&2; exit 2; }
: "${RUNNER_TEMP:?}" "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}"
[[ ${EXPECTED_IMAGE_ID:-} =~ ^sha256:[0-9a-f]{64}$ && ${EXPECTED_ARCHIVE_SHA:-} =~ ^[0-9a-f]{64}$ && $GITHUB_SHA =~ ^[0-9a-f]{40}$ ]]
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
evidence="$RUNNER_TEMP/lab7-evidence"
archive="$RUNNER_TEMP/lab7-image/image.tar.gz"
mkdir -p "$evidence"
export TAP_IMAGE="tap-lab7-demo:$GITHUB_SHA"
export COMPOSE_PROJECT_NAME="$env_name-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
base=http://127.0.0.1:18090
printf '%s\n' "$env_name" > "$evidence/environment.txt"
test -s "$archive"
printf '%s  %s\n' "$EXPECTED_ARCHIVE_SHA" "$archive" | sha256sum --check
docker image load --input "$archive"
actual=$(docker image inspect --format '{{.Id}}' "$TAP_IMAGE")
revision=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$TAP_IMAGE")
[[ "$actual" == "$EXPECTED_IMAGE_ID" && "$revision" == "$GITHUB_SHA" ]]
printf 'Среда: %s\nКоммит: %s\nID образа: %s\nSHA-256 архива: %s\n' \
   "$env_name" "$revision" "$actual" "$EXPECTED_ARCHIVE_SHA" | tee "$evidence/identity.txt"

DJANGO_SECRET_KEY=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -hex 24)
printf '::add-mask::%s\n' "$DJANGO_SECRET_KEY" "$POSTGRES_PASSWORD"
export DJANGO_SECRET_KEY POSTGRES_PASSWORD

compose() { docker compose -f "$repo/compose.yaml" "$@"; }
scratch=$(mktemp -d)
cleanup() {
  local code=$?
  trap - EXIT
  if (( code != 0 )); then compose ps -a || true; fi
  compose down --volumes > "$evidence/cleanup.txt" 2>&1 || { (( code != 0 )) || code=1; }
  rm -rf -- "$scratch"
  exit "$code"
}
trap cleanup EXIT

compose config --quiet
compose up -d --wait --wait-timeout 120 --no-build
container=$(compose ps -q web)
[[ -n "$container" && $(docker inspect --format '{{.Image}}' "$container") == "$EXPECTED_IMAGE_ID" ]]
compose ps | tee "$evidence/compose-ps.txt"
python3 "$repo/probe.py" "$base" "$env_name" | tee "$evidence/http-probe.txt"

chrome=$(command -v google-chrome || command -v chromium)
for sample in all done; do
  page=$base/
  if [[ "$sample" == done ]]; then page+='?status=done'; fi
  if ! timeout 30 "$chrome" --headless --disable-background-networking --disable-dev-shm-usage \
      --no-first-run --window-size=1280,920 --user-data-dir="$scratch/$sample" \
      --screenshot="$evidence/$sample.png" "$page" >"$scratch/chrome.log" 2>&1; then
    cat "$scratch/chrome.log" >&2
    exit 1
  fi
  python3 - "$evidence/$sample.png" <<'PY'
import struct
import sys
from pathlib import Path
image = Path(sys.argv[1]).read_bytes()
assert len(image) > 5000 and image.startswith(b"\x89PNG\r\n\x1a\n")
print("Скриншот живого приложения:", sys.argv[1], struct.unpack(">II", image[16:24]))
PY
done
printf '### %s\n\nАрхив: `%s`\n\nОбраз контейнера: `%s`\n' \
  "$env_name" "$EXPECTED_ARCHIVE_SHA" "$EXPECTED_IMAGE_ID" >> "$GITHUB_STEP_SUMMARY"
