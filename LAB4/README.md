# ЛР №4 — Dockerfile и Docker Compose

Образ собирается на основе `python:3.12-slim-bookworm` из исходников ЛР2. При запуске Django применяет миграции, затем Gunicorn слушает порт 8000 от UID/GID 10001. SQLite хранится в томе `app_data`, а секрет Django передаётся при запуске.

Выполните из `LAB4` на ВМ с Docker и Compose v2. Если доступ к Docker настроен через `sudo`, добавьте его к командам `docker`:
```bash
if [ ! -e .env ]; then
  (umask 077; printf 'DJANGO_SECRET_KEY=%s\nWEB_PORT=8000\n' "$(openssl rand -hex 32)" > .env)
fi
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS "http://$(docker compose port web 8000)/healthz/"
docker compose exec -T web id
```
На [доске задач](http://127.0.0.1:8000/) создайте задачу, переведите её в «В работе», затем в «Готово». Чтобы открыть страницу на хосте, пробросьте порт ВМ в отдельном терминале: `ssh -N -L 8000:127.0.0.1:8000 USER@IP_ВМ`. Если поменяли `WEB_PORT`, используйте этот порт на стороне ВМ.

Для проверки сборки без Compose **из корня репозитория**: `docker build -t tap-board:lab4 -f LAB4/Dockerfile LAB2/app`.

Для отчёта сохраните статус `healthy`, ответ HTTP 200 с `{"status":"ok"}`, вывод `id` с UID 10001 и скриншот доски. Команда `docker compose down` останавливает сервис, не удаляя том с задачами.

## Публикация в Docker Hub (§4.4.5)

Клонируйте [репозиторий проекта](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya) на ВМ и сохраните скриншот каталога и ветки `main`. Войдите в Docker Hub через `docker login`; пароль или токен не добавляйте в Git. Из `LAB4`:
```bash
export TAP_IMAGE='docker.io/ДОКЕРХАБ_ИМЯ/tap-board:lab4'  # подставить реальное имя
docker compose build web
docker push "$TAP_IMAGE"
docker compose up -d --no-build --pull always --wait
curl -fsS "http://$(docker compose port web 8000)/healthz/"
```
Обычная сборка создаёт образ для архитектуры ВМ. Если нужны и arm64, и amd64, вместо локальной сборки и отправки используйте настроенный Buildx: `docker buildx build --platform linux/arm64,linux/amd64 -t "$TAP_IMAGE" -f ../LAB4/Dockerfile ../LAB2/app --push`. К отчёту приложите скриншот Docker Hub с владельцем и тегом, Dockerfile, Compose, `LAB2/app/board/views.py`, `LAB2/app/board/templates/board/index.html` и [ссылку на репозиторий](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya). Файлы этой работы лежат в `LAB4` по §4.4.7; номер `LAB3` в подпункте 4 §4.4.5 не совпадает с этим указанием.

[Отчёт о запуске со скриншотами (Word)](REPORT.docx).
