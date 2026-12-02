# Лабораторная работа №4. Dockerfile и Docker Compose
Группа ФИ-61 · Д. М. Вакуленко

## Цель
Из стартового образа Python собрать образ с приложением «Доска задач», запустить контейнер и проверить, что Django обслуживает запросы.

## Решение
Контекст сборки — исходники `LAB2/app`. Dockerfile устанавливает зависимости из фиксированного списка и добавляет приложение. Процесс обслуживает HTTP через Gunicorn; миграции выполняются по командам лабораторной. Локальная конфигурация использует SQLite; PostgreSQL и явное разделение сети и хранения добавляются в ЛР5. Переменные передаются при запуске, без записи рабочего секрета в образ.

## Эксперимент
1. Подготовить параметры среды по [инструкции](./) и проверить итоговую конфигурацию Compose.
2. Собрать образ и запустить сервис. Проверить статус контейнера и вывод Gunicorn.
3. Выполнить запрос к `/healthz/`; открыть главную страницу и создать тестовую задачу.
4. Сопоставить вывод сборки, идентификатор образа и фактический запущенный сервис.

Критерии: сборка завершается с кодом 0; контейнер не перезапускается циклически; HTTP-проверка успешна; созданная задача видна в списке.

## Что приложить после запуска
По §4.4.5–4.4.7: опубликовать образ в Docker Hub, клонировать `labs` в домашний каталог ВМ и показать реальный запуск образа. Приложить описание, Dockerfile, Compose, код Django-представления и шаблона (листинги ниже), скриншоты клона и Docker Hub с именем владельца и содержимым, Git-ссылку на проект на GitHub. Дополнительно сохранить реальный HTTP-ответ. Не выводить секреты.

## Приложения

### A. Dockerfile
Файл: `LAB4/Dockerfile`.

```dockerfile
# Build context: LABS/LAB2/app. See LAB4/compose.yaml for a local run.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DEBUG=0 \
    SQLITE_PATH=/app/data/db.sqlite3
WORKDIR /app

RUN groupadd --gid 10001 tap \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin tap \
    && install -d -o 10001 -g 10001 -m 0750 /app/data
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY . .

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
    CMD ["python", "-c", "from http.client import HTTPConnection; c=HTTPConnection('127.0.0.1',8000,timeout=2); c.request('GET','/healthz/'); assert c.getresponse().status == 200"]
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn --bind 0.0.0.0:8000 tapsite.wsgi:application"]
```


### Б. Docker Compose
Файл: `LAB4/compose.yaml`.

```yaml
name: tap-lab4
services:
  web:
    image: ${TAP_IMAGE:-tap-board:lab4}
    build:
      context: ../LAB2/app
      dockerfile: ../../LAB4/Dockerfile
    environment:
      DJANGO_SECRET_KEY: ${DJANGO_SECRET_KEY:?Set DJANGO_SECRET_KEY in LAB4/.env}
      DJANGO_DEBUG: "0"
      DJANGO_ALLOWED_HOSTS: "localhost,127.0.0.1"
    ports:
      - "127.0.0.1:${WEB_PORT:-8000}:8000"
    volumes:
      - app_data:/app/data
volumes:
  app_data:
```


### В. Django-представления
Файл: `LAB2/app/board/views.py`.

```python
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_safe, require_http_methods

from .forms import TaskForm
from .models import Task
from .workflow import next_status


@require_http_methods(["GET", "HEAD", "POST"])
def index(request):
    form = TaskForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        Task.objects.create(title=form.cleaned_data["title"])
        return redirect("board-index")

    tasks = [
        {"task": task, "next_status": next_status(task.status)}
        for task in Task.objects.all()
    ]
    return render(
        request, "board/index.html", {"form": form, "tasks": tasks},
        status=400 if request.method == "POST" else 200,
    )


@require_POST
def advance(request, pk):
    expected = request.POST.get("expected_status", "")
    target = next_status(expected)
    # Compare-and-set: повтор старого запроса больше не меняет статус.
    if target is not None and Task.objects.filter(pk=pk, status=expected).update(status=target):
        return redirect("board-index")
    if not Task.objects.filter(pk=pk).exists():
        raise Http404("Задача не найдена")
    return HttpResponse(
        "Переход уже выполнен или недопустим. Обновите страницу.", status=409,
    )


@require_safe
def healthz(request):
    return JsonResponse({"status": "ok"})
```


### Г. HTML-шаблон Django
Файл: `LAB2/app/board/templates/board/index.html`.

```html
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Доска задач</title>
  <style>
    :root { font-family: system-ui, sans-serif; color: #182333; background: #f4f7fb; }
    body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
    header, section { background: white; border: 1px solid #dbe3ef; border-radius: 12px; margin-bottom: 1rem; padding: 1rem 1.3rem; }
    h1, h2 { margin: 0 0 .6rem; }
    p { line-height: 1.5; }
    form { margin: .5rem 0; }
    label, input, button { font: inherit; }
    input { padding: .5rem .6rem; box-sizing: border-box; max-width: 100%; border-radius: 6px; border: 1px solid #7290b4; }
    button { cursor: pointer; background: #164a79; border: 1px solid #164a79; border-radius: 6px; color: white; padding: .5rem .7rem; }
    .errorlist { color: #9c2028; }
    .task-list { padding-left: 1.2rem; }
    .task-list > li { padding: .35rem 0; overflow-wrap: anywhere; }
    .badge { display: inline-block; background: #e7effa; border-radius: 0.25rem; padding: .1rem .3rem; margin-left: .4rem; }
  </style>
</head>
<body>
  <header>
    <h1>Доска задач</h1>
    <p>Новая → В работе → Готово</p>
  </header>
  <main>
    <section aria-labelledby="creation">
      <h2 id="creation">Новая задача</h2>
      <form method="post" action="{% url 'board-index' %}">
        {% csrf_token %}
        {{ form.title.label_tag }}
        {{ form.title }}
        <button type="submit">Добавить</button>
        {{ form.title.errors }}
      </form>
    </section>
    <section aria-labelledby="list">
      <h2 id="list">Список задач</h2>
      <ul class="task-list">
        {% for item in tasks %}
          <li>
            <strong>{{ item.task.title }}</strong>
            <span class="badge">{{ item.task.get_status_display }}</span>
            {% if item.next_status %}
              <form method="post" action="{% url 'board-advance' pk=item.task.pk %}">
                {% csrf_token %}
                <input type="hidden" name="expected_status" value="{{ item.task.status }}">
                <button type="submit">
                  {% if item.next_status == 'in_progress' %}Взять в работу{% else %}Завершить{% endif %}
                </button>
              </form>
            {% endif %}
          </li>
        {% empty %}
          <li>Пока нет задач.</li>
        {% endfor %}
      </ul>
    </section>
  </main>
  <footer>{% include 'board/hosting_note.html' %}</footer>
</body>
</html>
```
