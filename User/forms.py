from django import forms
from django.contrib.auth import get_user_model

from User.models import OpsGroup

User = get_user_model()


class RegisterForm(forms.Form):
    username = forms.CharField(
        min_length=3,
        max_length=32,
        label="用户名",
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "3-32位字母、数字或下划线"}),
    )
    email = forms.EmailField(
        label="邮箱",
        widget=forms.EmailInput(attrs={"class": "input", "placeholder": "name@company.com"}),
    )
    phone = forms.CharField(
        max_length=24,
        required=False,
        label="手机号",
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "选填"}),
    )
    department = forms.CharField(
        max_length=64,
        required=False,
        initial="运维研发部",
        label="部门",
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "如：基础架构部"}),
    )
    password = forms.CharField(
        min_length=6,
        max_length=64,
        label="密码",
        widget=forms.PasswordInput(attrs={"class": "input", "placeholder": "至少 6 位字符"}),
    )
    password_confirm = forms.CharField(
        min_length=6,
        max_length=64,
        label="确认密码",
        widget=forms.PasswordInput(attrs={"class": "input", "placeholder": "再次输入密码"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if not all(c.isalnum() or c in ("_", "-", ".") for c in username):
            raise forms.ValidationError("用户名仅支持字母、数字、下划线、中划线和点号")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("该用户名已被注册")
        return username

    def clean(self):
        cleaned = super().clean()
        pwd = cleaned.get("password")
        pwd2 = cleaned.get("password_confirm")
        if pwd and pwd2 and pwd != pwd2:
            self.add_error("password_confirm", "两次输入的密码不一致")
        return cleaned


class UserCreateForm(forms.ModelForm):
    password = forms.CharField(
        min_length=6,
        max_length=64,
        label="初始密码",
        widget=forms.PasswordInput(attrs={"class": "input", "placeholder": "至少 6 位"}),
    )

    class Meta:
        model = User
        fields = ["username", "email", "phone", "department", "role", "ops_group"]
        widgets = {
            "username": forms.TextInput(attrs={"class": "input", "placeholder": "登录账号"}),
            "email": forms.EmailInput(attrs={"class": "input", "placeholder": "邮箱地址"}),
            "phone": forms.TextInput(attrs={"class": "input", "placeholder": "手机号"}),
            "department": forms.TextInput(attrs={"class": "input", "placeholder": "所属部门"}),
            "role": forms.Select(attrs={"class": "input"}),
            "ops_group": forms.Select(attrs={"class": "input"}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if user.role == User.Role.ADMIN:
            user.is_staff = True
        if commit:
            user.save()
        return user


class OpsGroupForm(forms.ModelForm):
    class Meta:
        model = OpsGroup
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "input", "placeholder": "如：核心基础设施组"}),
            "description": forms.TextInput(attrs={"class": "input", "placeholder": "职责范围说明"}),
        }
