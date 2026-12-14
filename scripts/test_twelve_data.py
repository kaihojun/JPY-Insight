import os
from pathlib import Path

import requests
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("TWELVE_DATA_API_KEY")

if not api_key:
    raise ValueError("Twelve Data API Key가 설정되지 않았습니다.")

URL = "https://api.twelvedata.com/exchange_rate"

params = {
    "symbol": "JPY/KRW",
    "apikey": api_key
}

response = requests.get(
    URL,
    params=params,
    timeout=10
)

data = response.json()

if response.status_code != 200 or data.get("status") == "error":
    print("API 호출 실패")
    print("HTTP 상태 코드:", response.status_code)
    print("오류 메시지:", data.get("message", "알 수 없는 오류"))

else:
    rate = float(data["rate"])
    rate_per_100 = rate * 100

    print("API 호출 성공")
    print("통화쌍:", data["symbol"])
    print(f"1엔당 환율: {rate:.4f}원")
    print(f"100엔당 환율: {rate_per_100:.2f}원")
    print("Timestamp:", data.get("timestamp"))