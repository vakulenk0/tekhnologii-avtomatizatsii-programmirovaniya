from django import forms

from .models import TITLE_MAX_LENGTH


class TaskForm(forms.Form):
    title = forms.CharField(
        label="Название", max_length=TITLE_MAX_LENGTH,
        widget=forms.TextInput(attrs={"placeholder": "Например, проверить сборку"}),
    )
