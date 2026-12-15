import os

from ..constants import (
    TWELVE_DATA_BASE_URL,
    CURRENCY_PAIR
)

from ..exceptions import (
    ExchangeAPIError,
    ExchangeDataError
)

from .http import request_json


def fetch_market_rate():

    api_key = os.getenv(
        "TWELVE_DATA_API_KEY"
    )

    if not api_key:

        raise ExchangeAPIError(
            "Twelve Data API Key가 설정되지 않았습니다."
        )

    url = f"{TWELVE_DATA_BASE_URL}/exchange_rate"

    params = {
        "symbol": CURRENCY_PAIR,
        "apikey": api_key
    }

    data = request_json(
        url,
        params=params
    )

    if not isinstance(data, dict):

        raise ExchangeDataError(
            "Twelve Data API 응답 형식이 올바르지 않습니다."
        )

    if data.get("status") == "error":

        raise ExchangeAPIError(
            "Twelve Data API에서 오류를 반환했습니다.",
            status_code=data.get("code")
        )

    if not all(
        field in data
        for field in ("symbol", "rate", "timestamp")
    ):

        raise ExchangeDataError(
            "Twelve Data API 필수 응답 항목이 누락되었습니다."
        )

    return data