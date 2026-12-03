#!/usr/bin/env bash
# Локальные проверки без изменения рабочей БД и без подключения к кластеру.
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
export PYTHONDONTWRITEBYTECODE=1

# Относительный PYTHON_BIN считается от корня репозитория.
python_bin=${PYTHON_BIN:-python3}
if ! app_python=$("$python_bin" -c 'import sys; print(sys.executable)'); then
  printf 'Не удалось запустить Python: %s. Проверьте PYTHON_BIN.\n' "$python_bin" >&2
  exit 2
fi
if ! "$app_python" -c 'import django' >/dev/null 2>&1; then
  printf '%s\n' 'В выбранном Python нет Django. Установите зависимости LAB2/app/requirements.txt и укажите PYTHON_BIN.' >&2
  exit 2
fi

if ! temp_parent=$(cd -- "${TMPDIR:-/tmp}" && pwd) ||
   ! work=$(mktemp -d "$temp_parent/tap-check.XXXXXX"); then
  printf '%s\n' 'Не удалось создать временный каталог. Проверьте TMPDIR.' >&2
  exit 2
fi
trap 'rm -rf -- "$work"' EXIT
export TMPDIR="$work"

if ! git ls-files -z --cached --others --exclude-standard -- '*.sh' >"$work/scripts"; then
  printf '%s\n' 'Не удалось получить список shell-скриптов из Git.' >&2
  exit 2
fi
while IFS= read -r -d '' f; do
  bash -n -- "$f"
done <"$work/scripts"
printf '%s\n' 'Shell syntax OK'
bash LAB1/practical.sh
bash LAB1/test-variant3.sh
if [ -x LAB7/scripts/test-deploy.sh ]; then
  LAB7/scripts/test-deploy.sh
fi

"$app_python" -m unittest discover -s MODEL_CHECKING -p 'test_*.py'
"$app_python" MODEL_CHECKING/check_model.py --tasks 3
if output=$("$app_python" MODEL_CHECKING/check_model.py --tasks 3 --simulate-defect); then
  printf '%s\n' 'Контрольный запуск не обнаружил запрещённый переход.' >&2
  exit 1
else
  result=$?
  printf '%s\n' "$output"
  if [[ $result != 1 ]] || ! grep -Fq 'forbidden transition' <<< "$output"; then
    printf 'Неожиданный результат контрольного запуска: код %s, ожидался 1 с сообщением forbidden transition.\n' "$result" >&2
    exit 1
  fi
fi

(
  cd LAB2/app
  unset POSTGRES_HOST POSTGRES_PORT POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD
  unset HTTP_ACCESS_LOG_PATH DJANGO_SETTINGS_MODULE DJANGO_SECRET_KEY DJANGO_DEBUG
  unset DJANGO_ALLOWED_HOSTS DJANGO_CSRF_TRUSTED_ORIGINS
  export SQLITE_PATH="$work/db.sqlite3"
  "$app_python" manage.py check
  "$app_python" manage.py makemigrations --check --dry-run
  "$app_python" manage.py test -v 1
)
