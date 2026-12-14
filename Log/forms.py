from django import forms

from Log.models import Log


class LogCreateForm(forms.ModelForm):
    class Meta:
        model = Log
        fields = ["category", "level", "target", "operation", "detail"]
        widgets = {
            "category": forms.Select(attrs={"class": "input"}),
            "level": forms.Select(attrs={"class": "input"}),
            "target": forms.TextInput(attrs={"class": "input", "placeholder": "目标主机或模块"}),
            "operation": forms.TextInput(attrs={"class": "input", "placeholder": "操作摘要"}),
            "detail": forms.Textarea(attrs={"class": "input", "rows": 2, "placeholder": "补充说明"}),
        }
