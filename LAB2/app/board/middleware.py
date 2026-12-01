"""Опциональный локальный журнал HTTP-запросов для ЛР №5."""

import ipaddress
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, MiddlewareNotUsed

logger = logging.getLogger(__name__)


class HttpAccessLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        path = settings.HTTP_ACCESS_LOG_PATH
        if not path:
            raise MiddlewareNotUsed
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ImproperlyConfigured("HTTP_ACCESS_LOG_PATH должен быть абсолютным путём к файлу")

    def __call__(self, request):
        timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        try:
            client_ip = str(ipaddress.ip_address(request.META.get("REMOTE_ADDR", "")))
        except ValueError:
            client_ip = None
        line = json.dumps({"timestamp": timestamp, "client_ip": client_ip}) + "\n"
        try:
            # Одно короткое append-записывание на запрос, включая несколько WSGI-воркеров.
            with self.path.open("ab", buffering=0) as file:
                file.write(line.encode("ascii"))
        except OSError as error:
            # Не раскрываем клиенту путь и не срываем ответ при ошибке носителя.
            logger.error("Не удалось дописать HTTP-журнал (%s)", type(error).__name__)
        return self.get_response(request)
