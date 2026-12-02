#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ -z ${LAB_TEMPLATE_DIR:-} && -f .runtime/templates/index.html ]]; then
  export LAB_TEMPLATE_DIR="$PWD/.runtime/templates"
fi

# Читаем только номер варианта из окружения Compose; остальные переменные не печатаем.
variant=$(docker compose config --environment | sed -n 's/^LAB_VARIANT=//p')
if [[ ! $variant =~ ^[1-9][0-9]{0,2}$ ]] || (( variant > 254 )); then
  printf 'Укажите выданный номер LAB_VARIANT от 1 до 254.\n' >&2
  exit 2
fi
subnet=$(docker network inspect Vakulenko --format '{{range .IPAM.Config}}{{println .Subnet}}{{end}}')
if [[ $subnet != "10.20.${variant}.0/24" ]]; then
  printf 'Vakulenko: ожидалась подсеть 10.20.%s.0/24, получена %s\n' "$variant" "$subnet" >&2
  exit 1
fi
printf 'Vakulenko: %s\n' "$subnet"

docker compose ps
port=$(docker compose port web 8000)
base_url="http://${port}"
curl --fail --silent --show-error "$base_url/healthz/"
printf '\n'

page=$(curl --fail --silent --show-error "$base_url/")
if [[ $page != *'data-template-source="lab5-bind"'* ]]; then
  printf 'Ожидался маркер шаблона, подключённого с хоста.\n' >&2
  exit 1
fi
printf 'Bind mount: маркер lab5-bind присутствует в HTML\n'
docker compose exec -T web python manage.py shell -c 'from django.db import connection; assert connection.vendor == "postgresql"; connection.ensure_connection(); print("Django DB: " + connection.vendor)'
docker compose exec -T db sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT current_database();"'
docker compose exec -T web python - <<'PY'
import ipaddress
import json
import os
from datetime import datetime
from pathlib import Path

path = Path(os.environ["HTTP_ACCESS_LOG_PATH"])
with path.open(encoding="utf-8") as log:
    line = ""
    for line in log:
        pass
assert line, "HTTP log is empty"
record = json.loads(line)
stamp = record["timestamp"]
assert stamp.endswith("Z") and datetime.fromisoformat(stamp).utcoffset().total_seconds() == 0
ipaddress.ip_address(record["client_ip"])
print("Журнал: найдены корректные timestamp UTC и client_ip (без вывода адреса)")
PY
