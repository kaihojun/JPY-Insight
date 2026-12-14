import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

if not api_key:
    raise ValueError("Gemini API Key가 설정되지 않았습니다.")

client = genai.Client(api_key=api_key)

response = client.interactions.create(
    model=model,
    input="엔화 환율에 영향을 미치는 주요 경제적 요인 3가지를 한국어로 설명해줘."
)

print("===== Gemini API 응답 =====")
print(response.output_text)