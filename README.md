# Технологии автоматизации программирования (ТАП)

В лабораторных используется одно приложение — «Доска задач» на Django. В нём можно создать задачу и перевести её из «Новая» в «В работе», а затем в «Готово». Для запуска на компьютере достаточно SQLite. В работах с PostgreSQL настройки базы передаются через переменные окружения.

| Работа | Что в папке |
|---|---|
| ЛР1 | [Debian 12, SSH, права и Bash](LAB1/), [отчёт](LAB1/REPORT.md) |
| ЛР2 | [Исходники доски задач](LAB2/app/), [отчёт](LAB2/REPORT.md) |
| ЛР3 | [Установка Docker Engine и Compose на Debian](LAB3/), [отчёт](LAB3/REPORT.md) |
| ЛР4 | [Сборка своего образа и запуск через Compose](LAB4/), [отчёт](LAB4/REPORT.md) |
| ЛР5 | [PostgreSQL, сеть, тома, шаблоны и HTTP-журнал](LAB5/), [отчёт](LAB5/REPORT.md) |
| ЛР6 | [Развёртывание в k3s и проверка через k9s](LAB6/), [отчёт](LAB6/REPORT.md) |
| ЛР7 | [Сборка и тестирование в GitHub Actions](LAB7/), [отчёт](LAB7/REPORT.md) |
| Практическая | [Оценка 16 рисков по этапам DevOps](PRACTICE/REPORT.md) |
| Model Checking | [Слайды](MODEL_CHECKING/TALK.pptx), [текст выступления](MODEL_CHECKING/SPEAKER_NOTES.md), [индивидуальная работа](MODEL_CHECKING/REPORT.md) |

ЛР1 и ЛР3 по методичке выполняются на отдельных ВМ Debian 12. Порядок запуска Docker, k3s и CI приведён рядом с конфигурацией соответствующей работы. Для подготовки к экзамену есть [примеры заданий](EXAM/README.md).

В [журнале проверок](VERIFICATION.md) указано, какие команды уже запускались. Что приложить к отчётам, перечислено [в памятке по сдаче](SUBMISSION.md).

## Запуск доски задач

```bash
cd LAB2/app
python3 -m venv .venv-tap-board
source .venv-tap-board/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py test
python manage.py runserver 127.0.0.1:8000
```

Доска открывается по адресу <http://127.0.0.1:8000/>. По `/healthz/` можно проверить, отвечает ли приложение. Для запуска с PostgreSQL см. [ЛР5](LAB5/).

## Проверка модели

Из корня репозитория запустить `python3 MODEL_CHECKING/check_model.py --tasks 3`. Флаг `--simulate-defect` добавляет запрещённый переход только в проверяемую модель. В таком запуске код выхода 1 означает, что проверка нашла ошибку.
