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
