from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    is_demo = models.BooleanField(
        default=False,
        verbose_name="체험용 계정 여부"
    )