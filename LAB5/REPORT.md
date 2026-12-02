# Лабораторная работа №5. Тома, сети и окружение Docker
Группа ФИ-61 · Д. М. Вакуленко

## Цель
Настроить журнал HTTP-запросов, подключить PostgreSQL, постоянное хранилище и индивидуальную сеть, показать чтение HTML-шаблона из каталога хоста.

## Конфигурация и контроль
| Механизм | Для чего в проекте | Как проверить |
|---|---|---|
| Переменные окружения | Передать адрес БД, имя БД и пароль удалённо от исходников. | Сервис запускается после готовности PostgreSQL; секреты отсутствуют в Git. |
| Именованный том | Сохранить данные PostgreSQL после пересоздания контейнера. | Создать тестовую запись, пересоздать сервисы без удаления тома и убедиться, что запись осталась. |
| Приватная сеть | Приложение обращается к БД по DNS-имени сервиса. | У базы нет опубликованного порта на хост; приложение отвечает на запросы и сохраняет данные. |
| Том шаблонов из каталога хоста | Взять HTML-шаблон Django с хоста, отдельно от образа. | Сравнить страницу до и после смены видимого маркера без пересборки. |
| Bind-каталог логов | Передать полный путь `HTTP_ACCESS_LOG_PATH` из Compose, писать время UTC и IP подключившегося клиента. | Сделать тестовый HTTP-запрос и найти новую JSON-строку в примонтированном каталоге; IP в отчёте редактировать. |
| Индивидуальная сеть | Имя — фамилия латиницей, подсеть `10.20.<номер варианта>.0/24`. | Проверить имя сети и IPAM через Docker. Номер варианта не подменять примером. |

Подробные команды и имена сервисов приведены в [инструкции](./). В контрольном опыте не использовать `docker compose down -v`: эта команда удаляет том и проверяет другой сценарий.

## Что приложить после запуска
По §4.5.9–4.5.11: пошаговое описание, листинг Compose (ниже), фактический скриншот образа в Docker Hub и Git-ссылка на репозиторий на GitHub с конфигурацией и каталогами. Дополнительно — проверка сети и IPAM, пример редактированного лога, шаблон до и после правки, сохранение записи. Не публиковать живые журналы и раскрытые переменные.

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
