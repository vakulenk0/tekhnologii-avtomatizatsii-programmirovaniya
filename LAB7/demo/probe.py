"""Живой сценарий для отдельной пустой базы в ЛР7; не запускать на рабочем проекте."""

from html.parser import HTMLParser
from http.cookiejar import CookieJar
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
import json
import sys


class Forms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = None
        self.forms = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "form" and values.get("method", "").lower() == "post":
            self.fields = {}
            self.forms.append((values.get("action", ""), self.fields))
        elif tag == "input" and self.fields is not None and values.get("name"):
            self.fields[values["name"]] = values.get("value", "")

    def handle_endtag(self, tag):
        if tag == "form":
            self.fields = None


def main():
    root, environment = sys.argv[1:]
    parsed = urlsplit(root)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or not parsed.port or parsed.netloc != f"127.0.0.1:{parsed.port}"
            or parsed.path or parsed.query or parsed.fragment):
        raise SystemExit("Требуется loopback URL отдельного пустого стенда.")
    if environment not in {"lab7-demo-staging", "lab7-demo-production"}:
        raise SystemExit("Неизвестная демонстрационная среда.")
    browser = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def get(path: str) -> str:
        with browser.open(root + path, timeout=8) as response:
            assert response.status == 200 and response.url == root + path
            return response.read().decode("utf8")

    def submit(html: str, field: str, values: dict[str, str]) -> str:
        parser = Forms()
        parser.feed(html)
        (action, initial), = [(action, inputs) for action, inputs in parser.forms if field in inputs]
        assert action.startswith("/") and not action.startswith("//")
        assert initial.get("csrfmiddlewaretoken"), "Форма не выдала CSRF-токен."
        request = Request(root + action, urlencode({**initial, **values}).encode(), method="POST",
                          headers={"Referer": root + "/"})
        with browser.open(request, timeout=8) as response:
            assert response.status == 200 and response.url == root + "/"
            return response.read().decode("utf8")

    health = json.loads(get("/healthz/"))
    assert health == {"status": "ok"}
    print("GET /healthz/ HTTP 200:", json.dumps(health))
    html = get("/")
    assert "Доска задач" in html and "Пока нет задач." in html
    assert 'class="badge"' not in html, "Нужна новая пустая база; данные не изменены."
    done_title = f"Проверить поставку — {environment}"
    open_title = f"Подготовить следующее изменение — {environment}"
    html = submit(html, "title", {"title": done_title})
    assert done_title in html
    for status in ("open", "in_progress"):
        html = submit(html, "expected_status", {"expected_status": status})
    html = submit(html, "title", {"title": open_title})
    assert done_title in html and open_title in html and html.count('class="badge"') == 2

    filtered = get("/?status=done")
    assert done_title in filtered and open_title not in filtered
    assert 'value="done" selected' in filtered and filtered.count('class="badge"') == 1
    print("GET /?status=done HTTP 200: 1 завершённая задача из 2.")
    fallback = get("/?status=invalid")
    assert done_title in fallback and open_title in fallback
    assert 'value="" selected' in fallback and fallback.count('class="badge"') == 2
    print("GET /?status=invalid HTTP 200: показаны обе задачи.")
    print("POST создания и смена статуса проверены по настоящему HTTP с CSRF.")


if __name__ == "__main__":
    main()
