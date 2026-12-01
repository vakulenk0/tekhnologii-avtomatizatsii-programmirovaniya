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
