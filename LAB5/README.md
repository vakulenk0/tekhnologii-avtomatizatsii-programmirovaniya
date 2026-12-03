# ЛР №5 — данные, сети, HTTP-журнал и шаблоны Docker

- В томе **`pgdata`** остаются данные PostgreSQL, когда контейнер пересоздаётся. `down -v` удаляет том.
- У веб-сервиса два подключения: к внутренней сети `database` и к `frontend`. В Docker вторая сеть называется **Vakulenko**, для рабочего варианта №3 её подсеть — `10.20.3.0/24`. PostgreSQL доступен приложению по имени `db` внутри `database`, его порт не опубликован. Порт веб-сервиса доступен только на локальном адресе хоста.
- Django пишет время UTC и IP клиента в `http.jsonl`. `HTTP_LOG_DIR` указывает на каталог `/app/runtime-logs`, подключённый с хоста через bind mount; `HTTP_ACCESS_LOG_PATH` — на файл внутри него. При подключении через мост или NAT IP может быть адресом посредника. Django берёт адрес подключения, а не значение из HTTP-заголовка.
- Том `template_files` подключает каталог хоста к `board/templates/board` только для чтения. Скрипт подготовки копирует шаблон из `LAB2` и подставляет `LAB5/templates/hosting_note.html` с видимой пометкой. Так можно отличить шаблон с хоста от шаблона в образе.
- Секрет Django и пароль БД находятся в локальном `.env`, который игнорируется Git.

## Запуск на ВМ с Debian

Из `LAB5` создайте локальный `.env`, если его ещё нет:
```bash
if [ ! -e .env ]; then
  (umask 077; printf 'DJANGO_SECRET_KEY=%s\nPOSTGRES_DB=tap\nPOSTGRES_USER=tap\nPOSTGRES_PASSWORD=%s\nWEB_PORT=8001\nLAB_VARIANT=3\n' \
    "$(openssl rand -hex 32)" "$(openssl rand -hex 24)" > .env)
fi
```
Если `.env` уже был создан, задайте в нём `LAB_VARIANT=3`, не меняя секреты. Для запуска без правки файла выполните `export LAB_VARIANT=3`: значение из терминала имеет приоритет над `.env`. Затем в том же каталоге:

```bash
LAB_TEMPLATE_DIR="$(bash prepare-templates.sh)" && export LAB_TEMPLATE_DIR
sudo install -d -o 10001 -g 10001 -m 0750 "$PWD/logs/runtime"
docker compose config --quiet
docker compose up -d --build --wait
bash verify.sh
```
Если для Docker нужен `sudo`, перед командами `docker` и `bash verify.sh` используйте `sudo --preserve-env=LAB_TEMPLATE_DIR,TAP_IMAGE,LAB_VARIANT`. Если сеть проекта осталась от другого варианта, выполните `docker compose down` без `-v` и заново поднимите проект. Если подсеть занята другим сервисом, сначала выясните, каким. После правки шаблона снова запустите скрипт подготовки и перезапустите `web`, чтобы сбросить кеш шаблонов. Для просмотра страницы на хосте пробросьте порт 8001 через SSH.

При проверке на странице должна появиться пометка шаблона с хоста. Проверить именно вариант №3 можно командой `LAB_VARIANT=3 bash verify.sh`. Первая строка при совпадении подсети — `Vakulenko: 10.20.3.0/24`; дальше скрипт проверяет PostgreSQL, журнал и шаблон. Чтобы проверить том, создайте задачу, выполните `docker compose down` без `-v` и запустите сервисы снова: `docker compose up -d --wait`. Задача и журнал должны остаться.

## Образ Docker Hub (§4.5.9–4.5.11)

После локальной проверки войдите в Docker Hub через `docker login` и выполните из `LAB5`, подставив своё имя:
```bash
export TAP_IMAGE='docker.io/ДОКЕРХАБ_ИМЯ/tap-board:lab5'
docker compose build web
docker push "$TAP_IMAGE"
docker compose up -d --no-build --pull always --wait
bash verify.sh
```
К отчёту приложите порядок действий, листинг Compose, скриншот Docker Hub с владельцем и тегом и [адрес репозитория](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya). Скрипты, отчёт и каталоги `logs` и `templates` находятся в `LAB5` по §4.5.11. Рабочие IP-адреса и содержимое `.env` в Git не добавляйте.

[Отчёт о запуске со скриншотами (Word)](REPORT.docx).
