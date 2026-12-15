from ..constants import (
    FRANKFURTER_BASE_URL,
    BASE_CURRENCY,
    QUOTE_CURRENCY
)

from ..exceptions import ExchangeDataError

from .http import request_json


def fetch_daily_rates(start_date, end_date):

    url = f"{FRANKFURTER_BASE_URL}/rates"

    params = {
        "base": BASE_CURRENCY,
        "quotes": QUOTE_CURRENCY,
        "from": start_date.isoformat(),
        "to": end_date.isoformat()
    }

    data = request_json(
        url,
        params=params
    )

    if not isinstance(data, list):

        raise ExchangeDataError(
            "Frankfurter API 응답 형식이 올바르지 않습니다."
        )

    return data