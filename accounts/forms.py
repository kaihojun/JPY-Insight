from .constants import DEMO_USERNAME
from django import forms
from django.contrib.auth.forms import (
    UserCreationForm,
    AuthenticationForm
)

from .models import User


class SignupForm(UserCreationForm):

    email = forms.EmailField(
        required=False,
        label="이메일 (선택)"
    )

    class Meta(UserCreationForm.Meta):
        model = User

        fields = (
            "username",
            "email",
            "password1",
            "password2",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

        self.fields["username"].label = "아이디"
        self.fields["username"].widget.attrs["placeholder"] = "사용할 아이디를 입력하세요"
        self.fields["email"].widget.attrs["placeholder"] = "example@email.com"
        self.fields["password1"].widget.attrs["placeholder"] = "비밀번호를 입력하세요"
        self.fields["password2"].widget.attrs["placeholder"] = "비밀번호를 다시 입력하세요"

    
    def clean_username(self):
        username = self.cleaned_data["username"]

        if username.casefold() == DEMO_USERNAME.casefold():
            raise forms.ValidationError(
                "체험용 계정의 아이디는 사용할 수 없습니다."
            )

        return super().clean_username()


class LoginForm(AuthenticationForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["username"].label = "아이디"
        self.fields["password"].label = "비밀번호"

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

        self.fields["username"].widget.attrs[
            "placeholder"
        ] = "아이디를 입력하세요"

        self.fields["password"].widget.attrs[
            "placeholder"
        ] = "비밀번호를 입력하세요"