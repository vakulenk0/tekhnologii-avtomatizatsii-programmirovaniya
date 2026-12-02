# Что проверено

Проверки запускались локально на macOS arm64, Python 3.14.5. Для Django использовалась временная изолированная среда с пакетами из `LAB2/app/requirements.txt`. Внешние стенды и аккаунты не использовались.

| Работа или компонент | Команда или проверка | Наблюдаемый результат |
|---|---|---|
| ЛР1: упражнения | `bash LAB1/practical.sh` | Код 0; временные файлы созданы, права 640, строк WARN — 2, дочерний процесс остановлен. Это пробный запуск сценария на Mac, **не** установка Debian и не проверка MC через SSH. |
| ЛР2: приложение | `python manage.py check`, `python manage.py makemigrations --check --dry-run` | Коды 0; `System check identified no issues (0 silenced).`, `No changes detected`. |
| ЛР2: тесты | `python manage.py test -v 1` | Код 0; `Found 11 test(s).`, `Ran 11 tests`, `OK`. SQLite. В том числе HTTP-журнал для ЛР5: IPv4/IPv6, время UTC, игнорирование подменённого заголовка. |
| ЛР2: запрос | Миграция во временную SQLite; Gunicorn на временном Unix-сокете; `curl --unix-socket …` к `/healthz/` и `/` | Миграция применена, `{"status": "ok"}`, `<title>Доска задач</title>`, код 0. Сервер после проверки остановлен. |
| Скрипты | `bash -n` для всех `.sh` | Код 0. |
| ЛР4–7: конфигурация | Локальный разбор Compose/Kubernetes YAML и проверка связей путей, сервисов, томов и переменных окружения | Файлы читаются как YAML; ожидаемые ссылки на исходники, настройки и контракты присутствуют. Не означает запуск Docker/Compose или k3s. |
| ЛР7: обёртка развёртывания | `LAB7/scripts/test-deploy.sh` | Код 0, 4 сценария со специально подставленной командой kubectl: корректный digest, чужой namespace/изменяемый тег, несовпадение после рендера, несовпадение после rollout. Реальный кластер не затрагивался. |
| ЛР7: GitHub Actions | Локальный разбор workflow и проверка синтаксиса shell-блоков | YAML и Bash разобраны успешно. Права публикации выдаются отдельной задаче; публикация требует явного включения. Удалённый workflow и развёртывание не запускались. |
| Model Checking | `python3 MODEL_CHECKING/check_model.py --tasks 3` | Код 0, `PASS tasks=3 states=64 transitions=144 non_stuttering_steps_to_complete=9`. |
| Model Checking: контрольный дефект | Та же команда с `--simulate-defect` | **Ожидаемый код 1**: `forbidden transition`, трасса `absent → open → done`. Исходники приложения не менялись. |
| Model Checking: тесты | `python3 -m unittest discover -s MODEL_CHECKING -p 'test_*.py'` | Код 0; 3 теста, `OK`. |

Всё, что возможно без Docker и кластера, можно повторить из корня командой `PYTHON_BIN=LAB2/app/.venv-tap-board/bin/python scripts/check-local.sh` после установки зависимостей. Полные результаты проверки Docker, PostgreSQL в контейнере, Debian VM, k9s, удалённого Git и GitHub Actions нужно получить на фактическом учебном стенде; для них в отчётах перечислены критерии и артефакты. Скриншоты не заменены макетами.
