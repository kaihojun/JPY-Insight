from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def non_demo_required(view_func):

    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):

        if request.user.is_demo:
            raise PermissionDenied(
                "체험용 계정은 데이터를 변경할 수 없습니다."
            )

        return view_func(
            request,
            *args,
            **kwargs
        )

    return login_required(wrapped_view)