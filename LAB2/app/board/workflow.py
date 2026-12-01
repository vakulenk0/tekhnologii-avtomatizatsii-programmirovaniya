"""Чистая конечная модель жизненного цикла задачи."""

OPEN = "open"
IN_PROGRESS = "in_progress"
DONE = "done"

_ALLOWED_NEXT = {OPEN: IN_PROGRESS, IN_PROGRESS: DONE}


def next_status(status: str) -> str | None:
    """Возвращает единственного допустимого преемника или None."""
    return _ALLOWED_NEXT.get(status)


def can_transition(old: str, new: str) -> bool:
    """Проверяет один шаг; самопереходы и пропуск этапов запрещены."""
    successor = next_status(old)
    return successor is not None and successor == new
