# Технологии автоматизации программирования · ФИ-61

Учебный проект **«Доска задач»** — Django-приложение с SQLite для локальной проверки и PostgreSQL для лабораторной с Docker Compose. Работа с задачей описана конечным автоматом: «Открыта» → «В работе» → «Готова». В репозитории собраны исходники, инструкции и отчёты для семи лабораторных, практической и блока Model Checking.

| Работа | Материалы | Что проверять при демонстрации |
|---|---|---|
| ЛР1 · Debian | [файлы](LAB1/) · [отчёт](LAB1/REPORT.md) | сеть, окно MC, SSH, команды Bash и права доступа |
| ЛР2 · Разработка | [приложение](LAB2/app/) · [отчёт](LAB2/REPORT.md) | создание и переходы задач, Git-ссылка и скриншот удалённого репозитория |
| ЛР3 · Docker | [файлы](LAB3/) · [отчёт](LAB3/REPORT.md) | отдельная ВМ Debian 12, Engine, Compose, тестовый контейнер |
| ЛР4 · Образ и контейнер | [файлы](LAB4/) · [отчёт](LAB4/REPORT.md) | сборка образа Python, запуск Django и HTTP-проверка |
| ЛР5 · Хранение и сеть | [файлы](LAB5/) · [отчёт](LAB5/REPORT.md) | PostgreSQL, именованный том, приватная сеть, подмена шаблона через bind mount |
| ЛР6 · k3s | [файлы](LAB6/) · [отчёт](LAB6/REPORT.md) | k9s, Pod с Django и PostgreSQL, Service и сохранение данных после замены Pod |
| ЛР7 · CI/CD | [файлы](LAB7/) · [отчёт](LAB7/REPORT.md) | GitHub Actions, тесты, сборка образа, staging и ручное продвижение в production |
| ПР · Риски | [отчёт](PRACTICE/REPORT.md) | 16 рисков, ранжирование, карта и меры |
| Model Checking · Доклад | [слайды](MODEL_CHECKING/TALK.md) · [текст выступления](MODEL_CHECKING/SPEAKER_NOTES.md) | конечная модель, контрпример и применение в разработке |
| Model Checking · ИЗ | [отчёт](MODEL_CHECKING/REPORT.md) · [проверка](MODEL_CHECKING/check_model.py) | полный обход конечной модели и обнаружение внесённого дефекта |

## Как проходить

1. Выполнить ЛР1 в Debian 12. ЛР2 можно разрабатывать локально. Для ЛР3 методика курса указывает **отдельную чистую ВМ Debian 12**.
2. На Docker-ВМ пройти ЛР3–5, затем использовать тот же проект в k3s и CI/CD. Запуск и порядок действий для каждого окружения описаны рядом с конфигурацией.
3. Для подготовки к экзамену открыть [отдельные практические примеры](EXAM/README.md). Прогнать Model Checking локально: `python3 MODEL_CHECKING/check_model.py --tasks 3`. Демо намеренного дефекта: `python3 MODEL_CHECKING/check_model.py --tasks 3 --simulate-defect` (ожидаемый код 1).
4. Проверить [состояние проверок](VERIFICATION.md) и [чек-лист сдачи](SUBMISSION.md). Отчёты не выдают ненаблюдавшийся запуск за факт.

## Локальное приложение

```bash
cd LAB2/app
python3 -m venv .venv-tap-board
source .venv-tap-board/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py runserver 127.0.0.1:8000
```

Открыть `http://127.0.0.1:8000/`. Эндпоинт диагностики — `/healthz/`. Для работы с PostgreSQL смотреть ЛР5. Рабочие пароли, локальные БД и kubeconfig в Git не добавлять.
