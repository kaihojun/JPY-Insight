from django.contrib.auth import login
from django.views.decorators.http import require_POST

from .constants import DEMO_USERNAME
from .models import User
from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render

from .forms import SignupForm, LoginForm


def signup(request):

    if request.user.is_authenticated:
        return redirect("dashboard:index")

    if request.method == "POST":

        form = SignupForm(request.POST)

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "회원가입이 완료되었습니다. 로그인해 주세요."
            )

            return redirect("accounts:login")

    else:
        form = SignupForm()

    return render(
        request,
        "accounts/signup.html",
        {"form": form}
    )


class UserLoginView(LoginView):

    template_name = "accounts/login.html"

    authentication_form = LoginForm

    redirect_authenticated_user = True

    def form_valid(self, form):

        response = super().form_valid(form)

        messages.success(
            self.request,
            f"{form.get_user().username}님, 환영합니다."
        )

        return response

class UserLogoutView(LogoutView):

    def post(self, request, *args, **kwargs):

        response = super().post(
            request, *args, **kwargs
        )

        messages.success(
            request,
            "정상적으로 로그아웃되었습니다."
        )

        return response

@require_POST
def demo_login(request):

    if request.user.is_authenticated:
        return redirect("dashboard:index")

    user = User.objects.filter(
        username=DEMO_USERNAME,
        is_demo=True,
        is_active=True,
        is_staff=False,
        is_superuser=False
    ).first()

    if user is None or user.has_usable_password():

        messages.error(
            request,
            "체험용 계정을 사용할 수 없습니다."
        )

        return redirect("accounts:login")

    login(
        request,
        user,
        backend="django.contrib.auth.backends.ModelBackend"
    )

    messages.info(
        request,
        "체험용 계정으로 로그인했습니다."
    )

    return redirect("dashboard:index")