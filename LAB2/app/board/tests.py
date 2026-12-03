import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from django.db import IntegrityError, transaction
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .models import TITLE_MAX_LENGTH, Task
from .workflow import DONE, IN_PROGRESS, OPEN, can_transition, next_status


class WorkflowTests(SimpleTestCase):
    def test_step_matrix(self):
        expected = {(OPEN, IN_PROGRESS), (IN_PROGRESS, DONE)}
        statuses = (OPEN, IN_PROGRESS, DONE, "invalid")
        for source in statuses:
            for target in statuses:
                with self.subTest(source=source, target=target):
                    self.assertEqual(can_transition(source, target), (source, target) in expected)

    def test_no_successor_for_terminal_or_invalid_status(self):
        self.assertIsNone(next_status(DONE))
        self.assertIsNone(next_status("invalid"))

    def test_health_does_not_use_database(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})


class TaskBoardTests(TestCase):
    def test_create_then_list(self):
        index = reverse("board-index")
        self.assertContains(self.client.get(index), "Доска задач")
        self.assertRedirects(self.client.post(index, {"title": "  Проверить приложение  "}), index)
        self.assertContains(self.client.get(index), "Проверить приложение")
        task = Task.objects.get()
        self.assertEqual(task.title, "Проверить приложение")
        self.assertEqual(task.status, OPEN)

    def test_filter_shows_only_tasks_with_the_selected_status(self):
        titles = {OPEN: "Подготовить требования", IN_PROGRESS: "Проверить сборку", DONE: "Обновить описание"}
        for status, title in titles.items():
            Task.objects.create(title=title, status=status)

        for status, title in titles.items():
            with self.subTest(status=status):
                response = self.client.get(reverse("board-index"), {"status": status})
                self.assertContains(response, title)
                self.assertContains(response, f'value="{status}" selected')
                for hidden in titles.keys() - {status}:
                    self.assertNotContains(response, titles[hidden])
        self.assertEqual(Task.objects.count(), 3)

    def test_invalid_status_filter_falls_back_to_all_tasks(self):
        Task.objects.create(title="Начать работу", status=OPEN)
        Task.objects.create(title="Закончить работу", status=DONE)

        response = self.client.get(reverse("board-index"), {"status": "invalid"})
        self.assertContains(response, "Начать работу")
        self.assertContains(response, "Закончить работу")
        self.assertContains(response, 'value="" selected')

    def test_filter_that_matches_no_tasks_has_its_own_message(self):
        Task.objects.create(title="Задача без изменений", status=OPEN)

        response = self.client.get(reverse("board-index"), {"status": DONE})
        self.assertContains(response, "В этом статусе нет задач.")
        self.assertNotContains(response, "Задача без изменений")

    def test_validated_title(self):
        for title in ("    ", "x" * (TITLE_MAX_LENGTH + 1)):
            with self.subTest(title=title):
                self.assertEqual(self.client.post(reverse("board-index"), {"title": title}).status_code, 400)
        self.assertFalse(Task.objects.exists())

    def test_full_lifecycle_and_stale_retry(self):
        task = Task.objects.create(title="Собрать образ")
        url = reverse("board-advance", args=[task.pk])
        self.assertRedirects(self.client.post(url, {"expected_status": OPEN}), reverse("board-index"))
        task.refresh_from_db()
        self.assertEqual(task.status, IN_PROGRESS)
        self.assertEqual(self.client.post(url, {"expected_status": OPEN}).status_code, 409)
        task.refresh_from_db()
        self.assertEqual(task.status, IN_PROGRESS)
        self.assertRedirects(self.client.post(url, {"expected_status": IN_PROGRESS}), reverse("board-index"))
        task.refresh_from_db()
        self.assertEqual(task.status, DONE)
        self.assertEqual(self.client.post(url, {"expected_status": DONE}).status_code, 409)
        self.assertNotContains(self.client.get(reverse("board-index")), url)

    def test_missing_task_and_wrong_method(self):
        url = reverse("board-advance", args=[99])
        self.assertEqual(self.client.post(url, {"expected_status": OPEN}).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_cannot_skip_status(self):
        task = Task.objects.create(title="Новая задача")
        response = self.client.post(
            reverse("board-advance", args=[task.pk]),
            {"expected_status": IN_PROGRESS, "status": DONE},
        )
        self.assertEqual(response.status_code, 409)
        task.refresh_from_db()
        self.assertEqual(task.status, OPEN)

    def test_csrf_required_for_writes(self):
        client = Client(enforce_csrf_checks=True)
        index = reverse("board-index")
        self.assertEqual(client.post(index, {"title": "Без токена"}).status_code, 403)
        response = client.get(index)
        token = response.cookies["csrftoken"].value
        self.assertRedirects(client.post(index, {"title": "С токеном", "csrfmiddlewaretoken": token}), index)

    def test_unknown_status_cannot_be_persisted(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                Task.objects.create(title="Неверный статус", status="invalid")


class HttpAccessLogTests(TestCase):
    def test_configured_journal_logs_one_json_line_per_request_in_utc(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "custom-http-access.jsonl"
            start = datetime.now(timezone.utc)
            with override_settings(HTTP_ACCESS_LOG_PATH=str(path)):
                client = Client()
                index = client.get(
                    "/?query=not-for-the-log",
                    REMOTE_ADDR="192.0.2.15",
                    HTTP_X_FORWARDED_FOR="198.51.100.20",
                    HTTP_AUTHORIZATION="Bearer not-for-the-log",
                )
                self.assertEqual(index.status_code, 200)
                health = client.get(reverse("healthz"), REMOTE_ADDR="2001:db8::5")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json(), {"status": "ok"})
            finish = datetime.now(timezone.utc)
            lines = path.read_text(encoding="ascii").splitlines()

        self.assertEqual(len(lines), 2)
        for line, expected_ip in zip(lines, ("192.0.2.15", "2001:db8::5")):
            record = json.loads(line)
            self.assertEqual(set(record), {"timestamp", "client_ip"})
            self.assertEqual(record["client_ip"], expected_ip)
            self.assertRegex(record["timestamp"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$")
            timestamp = datetime.fromisoformat(record["timestamp"])
            self.assertLessEqual(start, timestamp)
            self.assertLessEqual(timestamp, finish)
