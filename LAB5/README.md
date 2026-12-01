# ЛР №5 — данные, сети, HTTP-журнал и шаблоны Docker

- **Том `pgdata`** хранит данные PostgreSQL между пересозданиями контейнеров. Не используйте `down -v`, если их нужно сохранить.
- **Сети**: web слушает только локальный порт хоста и использует стандартное имя Compose `frontend`, у сети Docker имя **Vakulenko** и подсеть `10.20.NVAR.0/24`, где `NVAR` — выданный вариант. Сервис db подключён только к внутренней сети `database`; его порт не опубликован. Django ждёт готовности БД и подключается к ней по имени `db`.
- **Журнал:** переменная `HTTP_LOG_DIR` указывает на каталог контейнера `/app/runtime-logs`, `HTTP_ACCESS_LOG_PATH` — на файл `http.jsonl` внутри. Django пишет JSONL с UTC-временем и IP непосредственного HTTP-клиента в каталог, подключённый **bind mount** с хоста. Адрес в контейнере может принадлежать мосту/NAT; значения из заголовков запроса не принимаются за доверенный адрес.
- **Шаблоны:** отдельный именованный Docker volume `template_files` через драйвер local/bind берёт каталог хоста и монтируется в `board/templates/board` в режиме read-only, без автоматического копирования шаблонов из образа. Подготовка копирует актуальный UI из `LAB2` и добавляет проверяемую пометку из `LAB5/templates/hosting_note.html`.
- Секрет Django и пароль БД находятся в локальном `.env`, который игнорируется Git.

## Прогон в Debian ВМ

В каталоге `LAB5` (при необходимости добавляйте `sudo` перед командами Docker и `bash verify.sh`; тогда переносите только необходимые `LAB_TEMPLATE_DIR,TAP_IMAGE` через `sudo --preserve-env=LAB_TEMPLATE_DIR,TAP_IMAGE`):
```bash
export LAB_TEMPLATE_DIR="$(bash prepare-templates.sh)"
sudo install -d -o 10001 -g 10001 -m 0750 "$PWD/logs/runtime"
if [ ! -e .env ]; then
  (umask 077; printf 'DJANGO_SECRET_KEY=%s\nPOSTGRES_DB=tap\nPOSTGRES_USER=tap\nPOSTGRES_PASSWORD=%s\nWEB_PORT=8001\nLAB_VARIANT=\n' \
    "$(openssl rand -hex 32)" "$(openssl rand -hex 24)" > .env)
fi
# Впишите выданный вариант числом в LAB_VARIANT в .env, допустимо 1–254.
docker compose config --quiet
docker compose up -d --build --wait
bash verify.sh
```
Если подсеть занята, сначала проверьте сети в учебной ВМ; не удаляйте чужие Docker-ресурсы. При изменении шаблона заново запустите подготовку и перезапустите web (шаблоны могут кешироваться). Для проверки с хоста ВМ используйте SSH-проброс порта 8001.

**Подтверждение:** на доске виден маркер шаблона хоста, скрипт печатает PostgreSQL и корректный JSONL, а инспектирование сети — назначенную подсеть. Создайте тестовую задачу, остановите Compose через `docker compose down` без `-v`, поднимите его через `docker compose up -d --wait`: запись PostgreSQL и файл журнала должны сохраниться. Фиксируйте наблюдение только после запуска.

## Образ Docker Hub (§4.5.9–4.5.11)

После `docker login` задайте своё имя вместо условного, затем:
```bash
export TAP_IMAGE='docker.io/ДОКЕРХАБ_ИМЯ/tap-board:lab5'
docker compose build web
docker push "$TAP_IMAGE"
docker compose up -d --no-build --pull always --wait
bash verify.sh
```
К отчёту добавьте краткий ход работы, листинг Compose, скриншот Docker Hub с владельцем и тегом, ссылку `.git` на учебный репозиторий. В `LAB5` храните исходники оболочки, отчёт и каталоги `logs` и `templates`; реальные IP-адреса и секреты не публикуйте. Подпункт 6 §4.5.9 содержит несогласованную нумерацию; расположение файлов `LAB5` соответствует §4.5.11.
