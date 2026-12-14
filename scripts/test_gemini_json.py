import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")

if not api_key:
    raise ValueError("Gemini API Key가 설정되지 않았습니다.")


class NewsAnalysis(BaseModel):
    title: str = Field(description="경제 이슈 제목")
    summary: str = Field(description="경제 이슈 핵심 요약")
    category: str = Field(description="경제 이슈 분류")
    impact: Literal[
        "STRONG", "WEAK", "NEUTRAL", "UNCERTAIN"
    ]
    analysis: str = Field(description="엔화 영향 분석 근거")


client = genai.Client(api_key=api_key)

prompt = """
당신은 외환시장 경제 분석가입니다.

아래 가상의 경제 자료를 분석하세요.

[경제 자료]
일본은행이 물가 상승에 대응하기 위해
기준금리 인상 가능성을 검토하고 있다.
미국과 일본의 금리 차이는 축소될 가능성이 있다.

[분석 조건]
1. 제공된 자료만 근거로 분석할 것
2. 한국어로 작성할 것
3. 핵심 내용을 간결하게 요약할 것
4. 엔화 강세 및 약세 가능성을 분석할 것
5. 미래 환율을 단정하지 말 것

[영향 분류]
STRONG: 엔화 강세 요인
WEAK: 엔화 약세 요인
NEUTRAL: 중립 요인
UNCERTAIN: 판단하기 어려움
"""

response = client.interactions.create(
    model=model,
    input=prompt,
    response_format={
        "type": "text",
        "mime_type": "application/json",
        "schema": NewsAnalysis.model_json_schema()
    }
)

result = NewsAnalysis.model_validate_json(
    response.output_text
)

print("===== Gemini JSON 응답 =====")
print(result.model_dump_json(indent=4))

print("\n===== 개별 데이터 조회 =====")
print("제목:", result.title)
print("분류:", result.category)
print("요약:", result.summary)
print("엔화 영향:", result.impact)
print("분석:", result.analysis)