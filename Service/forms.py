from django import forms

from Service.models import ServerUser, Service


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = [
            "host",
            "ip",
            "mac",
            "env",
            "status",
            "region",
            "ssh_port",
            "system",
            "kernel",
            "model",
            "cpu",
            "cpu_cores",
            "mem",
            "disk",
            "tags",
            "notes",
        ]
        widgets = {
            "host": forms.TextInput(attrs={"class": "input", "placeholder": "如：prod-web-01"}),
            "ip": forms.TextInput(attrs={"class": "input", "placeholder": "如：10.0.1.24"}),
            "mac": forms.TextInput(attrs={"class": "input", "placeholder": "选填，如 00:1A:2B:3C:4D:5E"}),
            "env": forms.Select(attrs={"class": "input"}),
            "status": forms.Select(attrs={"class": "input"}),
            "region": forms.TextInput(attrs={"class": "input", "placeholder": "如：华东-上海机房"}),
            "ssh_port": forms.NumberInput(attrs={"class": "input", "min": 1, "max": 65535}),
            "system": forms.TextInput(attrs={"class": "input", "placeholder": "如：Ubuntu 24.04 LTS"}),
            "kernel": forms.TextInput(attrs={"class": "input", "placeholder": "如：6.8.0-45-generic"}),
            "model": forms.TextInput(attrs={"class": "input", "placeholder": "如：Dell R750 / KVM"}),
            "cpu": forms.TextInput(attrs={"class": "input", "placeholder": "如：Intel Xeon Gold 6338"}),
            "cpu_cores": forms.NumberInput(attrs={"class": "input", "min": 1}),
            "mem": forms.TextInput(attrs={"class": "input", "placeholder": "如：32.0 GB"}),
            "disk": forms.TextInput(attrs={"class": "input", "placeholder": "如：500.0 GB"}),
            "tags": forms.TextInput(attrs={"class": "input", "placeholder": "逗号分隔，如：web,nginx,core"}),
            "notes": forms.Textarea(attrs={"class": "input", "rows": 2, "placeholder": "运维备注信息"}),
        }


class ServerCredentialForm(forms.ModelForm):
    secret = forms.CharField(
        label="密码或私钥内容",
        widget=forms.PasswordInput(attrs={"class": "input", "placeholder": "将使用 Fernet 加密存储"}),
    )

    class Meta:
        model = ServerUser
        fields = ["label", "username", "port", "auth_type"]
        widgets = {
            "label": forms.TextInput(attrs={"class": "input", "placeholder": "如：root 运维账号"}),
            "username": forms.TextInput(attrs={"class": "input", "placeholder": "如：root / ubuntu"}),
            "port": forms.NumberInput(attrs={"class": "input", "min": 1, "max": 65535}),
            "auth_type": forms.Select(attrs={"class": "input"}),
        }

    def save(self, service: Service, commit=True):
        cred = super().save(commit=False)
        cred.service = service
        cred.set_secret(self.cleaned_data["secret"])
        if commit:
            cred.save()
        return cred
