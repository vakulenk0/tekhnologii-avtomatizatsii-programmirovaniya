#!/usr/bin/env bash
# Checks that can be reproduced without changing a VM or a cluster.
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd -- "$root"
python=${PYTHON_BIN:-python3}
app_python=$("$python" -c 'import sys; print(sys.executable)')
while IFS= read -r -d '' f; do
  bash -n "$f"
done < <(git ls-files -z --cached --others --exclude-standard -- '*.sh')
printf '%s\n' 'Shell syntax OK'
bash LAB1/practical.sh
if [ -x LAB7/scripts/test-deploy.sh ]; then
  LAB7/scripts/test-deploy.sh
fi

"$app_python" -m unittest discover -s MODEL_CHECKING -p 'test_*.py'
"$app_python" MODEL_CHECKING/check_model.py --tasks 3
if output=$("$app_python" MODEL_CHECKING/check_model.py --tasks 3 --simulate-defect); then
  printf '%s\n' 'Expected the injected transition to be rejected.' >&2
  exit 1
else
  result=$?
  printf '%s\n' "$output"
  test "$result" -eq 1
  grep -Fq 'forbidden transition' <<< "$output"
fi

(
  cd LAB2/app
  unset POSTGRES_HOST POSTGRES_PORT POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD
  unset SQLITE_PATH HTTP_ACCESS_LOG_PATH
  "$app_python" manage.py check
  "$app_python" manage.py makemigrations --check --dry-run
  "$app_python" manage.py test -v 1
)
