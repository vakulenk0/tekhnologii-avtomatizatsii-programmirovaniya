# Журнал проверок

## Локальный запуск

Проверки выполнялись на macOS arm64, Python 3.14.5. Для Django скрипт создаёт временную SQLite и удаляет её после запуска. База приложения остаётся на месте.

| Проверка | Результат |
|---|---|
| `bash LAB1/practical.sh` | Код 0. Найдены две строки WARN, проверены права 640, дочерний процесс остановлен. Скрипт запустился на Mac; это не проверка Debian или SSH. |
| `bash LAB1/test-variant3.sh` | Скрипт для варианта №3 проверяется на учебном файле. Это не результат работы с системными журналами Debian. |
| `python manage.py check`, `python manage.py makemigrations --check --dry-run` | Ошибок Django нет, новых миграций нет. Обе команды завершились с кодом 0. |
| `python manage.py test -v 1` | 11 тестов прошли. Проверялись в том числе журнал HTTP, IPv4/IPv6 и игнорирование заголовка с подменённым IP. |
| Миграция и запуск Gunicorn на временном Unix-сокете | `/healthz/` вернул `{"status": "ok"}`, на главной странице появился заголовок «Доска задач». После проверки сервер остановлен. |
| Проверка `bash -n` для `.sh` и разбор YAML | Синтаксис команд и файлов конфигурации проверен. Манифесты в k3s не применялись. |
| `LAB7/scripts/test-deploy.sh` | Четыре сценария с имитацией `kubectl` прошли. |
| `python3 MODEL_CHECKING/check_model.py --tasks 3` | Код 0, `PASS tasks=3 states=64 transitions=144 non_stuttering_steps_to_complete=9`. |
| Та же команда с `--simulate-defect` | Код 1, `forbidden transition`: `absent → open → done`. Это ожидаемый результат контрольного примера. |
| `python3 -m unittest discover -s MODEL_CHECKING -p 'test_*.py'` | 3 теста прошли. |

Чтобы повторить локальные проверки, установить зависимости приложения и из корня выполнить `PYTHON_BIN=LAB2/app/.venv-tap-board/bin/python scripts/check-local.sh`.

## GitHub Actions

В [прогоне на коммите `b85961b`](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/runs/46833663994) прошли тесты Django и модели. Docker-образ собрался, запустился и ответил на запросы к `/healthz/` и главной странице.

В текущем [workflow GitHub Actions](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/workflows/ci.yml) отдельно проверяются Bash-задание варианта №3 и запуск Compose для ЛР5. Это тестовый Linux-runner, а не работа на отдельной ВМ Debian. Развёртывание в k3s и публикация образов проверяются отдельно.

## Прогоны для отчётов со скриншотами

| Работа | Что проверено на работающем стенде |
|---|---|
| [ЛР1](LAB1/REPORT.docx) | Debian 12.15 ARM64 на VirtualBox, LVM, DHCP, реальный вход SSH, MC, права и скрипт варианта №3. |
| [ЛР2](LAB2/REPORT.docx) | Реальные ответы Django с временной SQLite: создание задачи и переходы по статусам. |
| [ЛР3](LAB3/REPORT.docx) | Отдельная Debian-ВМ: Docker 29.10.1, Compose v5.8.1, `hello-world`. |
| [ЛР4](LAB4/REPORT.docx) | Образ `vakulenk0/tap-board:lab4` опубликован и загружен из Docker Hub, веб-контейнер healthy, UID/GID 10001, задача дошла до «Готово». |
| [ЛР5](LAB5/REPORT.docx) | Образ `vakulenk0/tap-board:lab5` опубликован и загружен; сеть `10.20.3.0/24`, шаблон и журнал проверены. Пересоздание контейнера не удалило том PostgreSQL, задачу и журнал. |
| [ЛР6](LAB6/REPORT.docx) | k3s через k3d на Debian ARM64, k9s, Pod 2/2 и PVC Bound. После замены Pod задача сохранилась на том же PV. |
| [ЛР7](LAB7/REPORT.docx) | [GitHub Actions, №47093933656](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/runs/47093933656): 14 тестов, демонстрационный фильтр и один образ в двух временных окружениях. Отдельный локальный runner этим прогоном не регистрировался. |
