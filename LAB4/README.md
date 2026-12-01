# ЛР №4 — Dockerfile и Docker Compose

`Dockerfile` берёт официальный стартовый образ Python 3.12 slim-bookworm, устанавливает зависимости из ЛР №2 и копирует приложение в `/app`. Контейнер запускается как UID/GID 10001: сначала Django применяет миграции, затем Gunicorn слушает порт 8000. SQLite хранится в отдельном именованном томе. В образе нет секретов.

Из папки `LAB4` (на учебной машине с Docker и Compose v2, при необходимости добавьте `sudo` перед `docker`):
```bash
if [ ! -e .env ]; then
  (umask 077; printf 'DJANGO_SECRET_KEY=%s\nWEB_PORT=8000\n' "$(openssl rand -hex 32)" > .env)
fi
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8000/healthz/
docker compose exec -T web id
```
Откройте [доску задач](http://127.0.0.1:8000/) в браузере, добавьте одну задачу, переведите её в работу и затем завершите. Если Docker работает на ВМ, откройте в отдельном терминале SSH-проброс (подставьте адрес и пользователя): `ssh -N -L 8000:127.0.0.1:8000 USER@IP_ВМ`, после чего откройте тот же URL на хосте.

Для проверки сборки без Compose **из корня репозитория**: `docker build -t tap-board:lab4 -f LAB4/Dockerfile LAB2/app`.

**Подтверждение:** строка `healthy` в `docker compose ps`, HTTP 200 с JSON `{"status":"ok"}` (пробелы в JSON могут отличаться), вывод `id` с UID 10001 и скриншот доски. `docker compose down` завершает работу, не удаляя том с тестовыми задачами.

## Публикация в Docker Hub (§4.4.5)

В учебной ВМ после клонирования `labs` из учебного GitLab сначала снимите экран каталога клона и ветки `main`. Создайте репозиторий образов в Docker Hub и авторизуйтесь штатной командой `docker login` (не помещайте пароль или токен в Git). Из `LAB4`:
```bash
export TAP_IMAGE='docker.io/ДОКЕРХАБ_ИМЯ/tap-board:lab4'  # подставить реальное имя
docker compose build web
docker push "$TAP_IMAGE"
docker compose up -d --no-build --pull always --wait
curl -fsS http://127.0.0.1:8000/healthz/
```
Локальная архитектура образа совпадает с архитектурой ВМ. Для одновременной поддержки arm64 и amd64 используйте настроенный Buildx и `docker buildx build --platform linux/arm64,linux/amd64 -t "$TAP_IMAGE" -f ../LAB4/Dockerfile ../LAB2/app --push` вместо локального build/push. После публикации приложите скриншот страницы Docker Hub (владелец, тег), Dockerfile, Compose, исходники `LAB2/app/board/views.py` и `LAB2/app/board/templates/board/index.html` и ссылку на учебный `labs.git`. Из-за несогласованной нумерации в подпункте 4 §4.4.5 файлы положены в `LAB4` по §4.4.7, не в `LAB3`.
