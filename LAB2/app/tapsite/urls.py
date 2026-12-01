"""Маршруты учебной доски."""

from django.urls import path

from board import views

urlpatterns = [
    path("", views.index, name="board-index"),
    path("tasks/<int:pk>/advance/", views.advance, name="board-advance"),
    path("healthz/", views.healthz, name="healthz"),
]
