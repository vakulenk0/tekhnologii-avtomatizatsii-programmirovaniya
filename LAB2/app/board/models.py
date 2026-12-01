from django.db import models

from .workflow import DONE, IN_PROGRESS, OPEN

STATUS_CHOICES = (
    (OPEN, "Новая"),
    (IN_PROGRESS, "В работе"),
    (DONE, "Готово"),
)
TITLE_MAX_LENGTH = 120


class Task(models.Model):
    title = models.CharField("Название", max_length=TITLE_MAX_LENGTH)
    status = models.CharField(
        "Статус", max_length=11, choices=STATUS_CHOICES, default=OPEN,
    )
    created_at = models.DateTimeField("Добавлена", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=(OPEN, IN_PROGRESS, DONE)),
                name="board_task_known_status",
            ),
            models.CheckConstraint(
                condition=~models.Q(title=""), name="board_task_nonempty_title",
            ),
        ]

    def __str__(self):
        return self.title
