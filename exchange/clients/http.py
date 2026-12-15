from decimal import Decimal

import requests

from ..constants import API_TIMEOUT
from ..exceptions import ExchangeAPIError, ExchangeDataError


def request_json(url, params=None):

    try:

        response = requests.get(
            url,
            params=params,
            timeout=API_TIMEOUT
        )

    except requests.exceptions.Timeout:

        raise ExchangeAPIError(
            "외부 API 응답 시간이 초과되었습니다."
        ) from None

    except requests.exceptions.ConnectionError:

        raise ExchangeAPIError(
            "외부 API 서버에 연결할 수 없습니다."
        ) from None

    except requests.exceptions.RequestException:

        raise ExchangeAPIError(
            "외부 API 요청 중 오류가 발생했습니다."
        ) from None

    if not 200 <= response.status_code < 300:

        raise ExchangeAPIError(
            f"외부 API HTTP 오류: {response.status_code}",
            status_code=response.status_code
        )

    try:

        return response.json(
            parse_float=Decimal
        )

    except ValueError:

        raise ExchangeDataError(
            "API 응답을 JSON으로 변환할 수 없습니다."
        ) from None