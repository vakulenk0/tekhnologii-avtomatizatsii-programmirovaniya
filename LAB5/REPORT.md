# Лабораторная работа №5. Тома, сети и окружение Docker
Д. М. Вакуленко, группа ФИ-61

[Отчёт со скриншотами (Word)](REPORT.docx).

## Цель
Перевести «Доску задач» на PostgreSQL, настроить сеть по номеру варианта и вынести данные, журнал запросов и шаблоны за пределы контейнера.

## Настройки и проверка
| Что настроено | Зачем | Как проверить на ВМ |
|---|---|---|
| Окружение | Параметры БД и секрет Django берутся из `.env`, а не из исходников. | Django запускается после готовности PostgreSQL. В Git есть только пример `.env` без рабочих значений. |
| Том `pgdata` | PostgreSQL хранит данные независимо от контейнера. | Создать задачу, остановить и заново поднять Compose без удаления тома. Задача должна остаться в списке. |
| Сеть `database` | Веб-сервис обращается к БД по имени `db`; порт БД не выставлен наружу. | Проверить подключение Django к PostgreSQL и отсутствие опубликованного порта у `db`. |
| Том `template_files` | Django читает HTML из каталога хоста через именованный том на основе bind mount. | На странице должен появиться маркер из `LAB5/templates/hosting_note.html`. Изменение проверяется без пересборки образа. |
| Bind mount для журнала | Django пишет время UTC и IP клиента в `HTTP_ACCESS_LOG_PATH`. Файл остаётся в каталоге хоста. | Отправить запрос, найти новую строку JSONL. Перед включением в отчёт замаскировать адрес. |
| Сеть `Vakulenko` | Подключить веб-сервис к подсети `10.20.3.0/24` для рабочего варианта №3. | Из `LAB5` запустить `LAB_VARIANT=3 bash verify.sh`. При совпадении подсети первая строка — `Vakulenko: 10.20.3.0/24`. |

Порядок запуска есть в [инструкции](README.md). Для проверки сохранности данных использовать `docker compose down` без `-v`: с этим флагом Compose удалит том.

## Локальная проверка
В тестах Django проверены запись времени UTC, IPv4/IPv6 и игнорирование подменённого адреса из заголовка. Проверен YAML Compose. В примере `.env` указан рабочий вариант №3; запуск PostgreSQL, подключение томов и фактическую подсеть нужно показать на ВМ.

## Что приложить к отчёту
По §4.5.9–4.5.11 нужны описание выполненных действий, листинг Compose (ниже), скриншот образа в Docker Hub с именем владельца и тегом, а также ссылка на [каталог ЛР5 в репозитории](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/tree/main/LAB5). После запуска добавить вывод проверки сети, строку журнала с замаскированным IP, скриншот шаблона и подтверждение, что задача сохранилась после перезапуска. Не прикладывать рабочий `.env` и полный журнал.

## Приложения

### A. Docker Compose
Файл: `LAB5/compose.yaml`.

```yaml
name: tap-lab5
services:
  web:
    image: ${TAP_IMAGE:-tap-board:lab5}
    build:
      context: ../LAB2/app
      dockerfile: ../../LAB4/Dockerfile
    environment:
      DJANGO_SECRET_KEY: ${DJANGO_SECRET_KEY:?Set DJANGO_SECRET_KEY in LAB5/.env}
      DJANGO_DEBUG: "0"
      DJANGO_ALLOWED_HOSTS: "localhost,127.0.0.1"
      HTTP_LOG_DIR: /app/runtime-logs
      HTTP_ACCESS_LOG_PATH: /app/runtime-logs/http.jsonl
      POSTGRES_HOST: db
      POSTGRES_PORT: "5432"
      POSTGRES_DB: ${POSTGRES_DB:-tap}
      POSTGRES_USER: ${POSTGRES_USER:-tap}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in LAB5/.env}
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${WEB_PORT:-8001}:8000"
    networks:
      - frontend
      - database
    volumes:
      - type: bind
        source: ./logs/runtime
        target: /app/runtime-logs
        bind:
          create_host_path: false
      - type: volume
        source: template_files
        target: /app/board/templates/board
        read_only: true
        volume:
          nocopy: true
  db:
    image: postgres:16-bookworm
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-tap}
      POSTGRES_USER: ${POSTGRES_USER:-tap}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in LAB5/.env}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - database
    volumes:
      - pgdata:/var/lib/postgresql/data
networks:
  frontend:
    name: Vakulenko
    ipam:
      config:
        - subnet: "10.20.${LAB_VARIANT:?Set LAB_VARIANT to the assigned variant}.0/24"
  database:
    internal: true
volumes:
  pgdata:
  template_files:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: "${LAB_TEMPLATE_DIR:?Set LAB_TEMPLATE_DIR to the prepared absolute template path}"
```

## Фактический запуск

Образ [`vakulenk0/tap-board:lab5`](https://hub.docker.com/r/vakulenk0/tap-board/tags?name=lab5) опубликован, загружен и запущен с PostgreSQL 16. Подтверждены сеть `Vakulenko` (`10.20.3.0/24`), шаблон с хоста и HTTP-журнал. После `docker compose down` без флага `-v` и повторного запуска ID контейнера PostgreSQL изменился, но тот же том, журнал, задача и её статус остались. Права подготовленных файлов HTML (`0644`) и каталога (`0755`) проверены при `umask 077`.
