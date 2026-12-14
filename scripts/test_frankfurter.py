import requests

URL = "https://api.frankfurter.dev/v2/rate/JPY/KRW"

response = requests.get(URL, timeout=10)

response.raise_for_status()

data = response.json()

rate = data["rate"]
rate_per_100 = rate * 100

print("기준 날짜:", data["date"])
print("기준 통화:", data["base"])
print("상대 통화:", data["quote"])
print(f"1엔당 환율: {rate:.4f}원")
print(f"100엔당 환율: {rate_per_100:.2f}원")

print("\n===== 과거 환율 조회 =====")

history_url = "https://api.frankfurter.dev/v2/rates"

params = {
    "base": "JPY",
    "quotes": "KRW",
    "from": "2026-12-01",
    "to": "2026-12-10"
}

response = requests.get(
    history_url,
    params=params,
    timeout=10
)

response.raise_for_status()

history = response.json()

for item in history:
    date = item["date"]
    rate = item["rate"] * 100

    print(f"{date}: {rate:.2f}원")

print(f"\n총 수집 데이터: {len(history)}건")