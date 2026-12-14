from io import StringIO

from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .models import User
from portfolio.models import Transaction


class AccountTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.password = "Secure!Pass2026"

        cls.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password=cls.password
        )

        call_command(
            "create_demo_user",
            stdout=StringIO()
        )

    # 1. 정상 회원가입
    def test_signup_success(self):

        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "password1": self.password,
                "password2": self.password,
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:login")
        )

        user = User.objects.get(
            username="newuser"
        )

        self.assertTrue(
            user.check_password(self.password)
        )

        self.assertNotEqual(
            user.password,
            self.password
        )

        self.assertFalse(user.is_demo)
        self.assertFalse(user.is_staff)

    # 2. 중복 아이디 가입 제한
    def test_duplicate_username(self):

        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "testuser",
                "password1": self.password,
                "password2": self.password,
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            response.context["form"].errors
        )

        self.assertEqual(
            User.objects.filter(
                username="testuser"
            ).count(),
            1
        )

    # 3. 비밀번호 불일치
    def test_password_mismatch(self):

        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "newuser",
                "password1": self.password,
                "password2": "Different!Pass2026",
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            User.objects.filter(
                username="newuser"
            ).exists()
        )

        self.assertIn(
            "password2",
            response.context["form"].errors
        )

    # 4. 정상 로그인
    def test_login_success(self):

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "testuser",
                "password": self.password,
            }
        )

        self.assertRedirects(
            response,
            reverse("dashboard:index")
        )

        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(self.user.pk)
        )

    # 5. 잘못된 비밀번호
    def test_login_failure(self):

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "testuser",
                "password": "wrong_password",
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

        self.assertTrue(
            response.context["form"].errors
        )

    # 6. 정상 로그아웃
    def test_logout_success(self):

        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:logout")
        )

        self.assertRedirects(
            response,
            reverse("accounts:login")
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session
        )

    # 7. GET 로그아웃 제한
    def test_logout_get_not_allowed(self):

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("accounts:logout")
        )

        self.assertEqual(response.status_code, 405)

        self.assertIn(
            "_auth_user_id",
            self.client.session
        )

    # 8. CSRF 토큰 없는 로그아웃 제한
    def test_logout_requires_csrf(self):

        client = Client(
            enforce_csrf_checks=True
        )

        client.force_login(self.user)

        response = client.post(
            reverse("accounts:logout")
        )

        self.assertEqual(response.status_code, 403)

        self.assertIn(
            "_auth_user_id",
            client.session
        )

    # 9. 체험용 계정 로그인
    def test_demo_login(self):

        response = self.client.post(
            reverse("accounts:demo_login")
        )

        self.assertRedirects(
            response,
            reverse("dashboard:index")
        )

        demo = User.objects.get(
            username="demo"
        )

        self.assertTrue(demo.is_demo)
        self.assertFalse(demo.is_staff)
        self.assertFalse(demo.is_superuser)
        self.assertFalse(demo.has_usable_password())

        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(demo.pk)
        )

    # 10. 체험 계정 중복 생성 방지
    def test_demo_creation_idempotency(self):

        call_command(
            "create_demo_user",
            stdout=StringIO()
        )

        self.assertEqual(
            User.objects.filter(
                username="demo"
            ).count(),
            1
        )

        self.assertEqual(
            Transaction.objects.filter(
                user__username="demo"
            ).count(),
            3
        )

    # 11. 체험용 아이디 가입 제한
    def test_demo_username_reserved(self):

        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "DEMO",
                "password1": self.password,
                "password2": self.password,
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "username",
            response.context["form"].errors
        )

        self.assertEqual(
            User.objects.filter(
                username__iexact="demo"
            ).count(),
            1
        )