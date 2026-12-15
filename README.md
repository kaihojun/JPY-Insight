# JPY Insight

> 환율 데이터 수집부터 투자 손익 분석, AI 경제 뉴스 및 통계 기반 환율 예측까지 연결하는 엔화 투자 분석 웹 애플리케이션

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2%20LTS-092E20?logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952B3?logo=bootstrap&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4-FF6384?logo=chartdotjs&logoColor=white)

**개발 상태:** DAY 05 기준 — 환율 수집·시각화, 사용자 인증, 투자 기록 관리 및 금융 계산 기능 구현. AI 뉴스와 통계 예측 기능은 개발 예정.

## 목차

- [1. 프로젝트 소개](#1-프로젝트-소개)
- [2. 주요 기능](#2-주요-기능)
- [3. 기술 스택](#3-기술-스택)
- [4. 시스템 아키텍처](#4-시스템-아키텍처)
- [5. 데이터베이스 설계](#5-데이터베이스-설계)
- [6. 핵심 구현 및 금융 계산](#6-핵심-구현-및-금융-계산)
- [7. 프로젝트 구조](#7-프로젝트-구조)
- [8. 설치 및 실행](#8-설치-및-실행)
- [9. API 명세](#9-api-명세)
- [10. 자동화 테스트](#10-자동화-테스트)
- [11. 개발 로드맵](#11-개발-로드맵)
- [12. 제약사항 및 보안](#12-제약사항-및-보안)

## 1. 프로젝트 소개

JPY Insight는 엔화 환율의 변화와 개인 투자 기록을 한 화면에서 확인하고, 데이터에 기반하여 투자 현황을 분석할 수 있도록 개발하는 개인 프로젝트다.

일별 환율과 최신 시장 환율을 수집·저장하고, 실제 매수·매도 기록에 이동평균법을 적용하여 평균 매수 환율, 취득 원가, 실현손익 및 평가손익을 계산한다. 향후 경제 뉴스의 AI 분석과 통계적 시계열 예측을 추가하여 환율 변화의 배경과 불확실성을 함께 제공하는 것을 목표로 한다.

### 개발 목적

- 외부 API 기반 경제 데이터 수집 및 자동화 파이프라인 구축
- Django 기반 사용자 인증, 서비스 계층 및 내부 JSON API 설계
- 거래 원장 기반 금융 계산과 데이터 무결성 검증
- 환율 시계열 시각화와 통계적 예측 모델 구현
- 자동화 테스트를 통한 정상·예외 상황 검증

본 프로젝트는 학습 및 포트폴리오 목적의 로컬 웹 애플리케이션이며 실제 환전·주문 체결을 제공하지 않는다.

## 2. 주요 기능

| 기능 | 주요 내용 | 상태 |
| --- | --- | --- |
| 사용자 인증 | 회원가입, 로그인, 로그아웃, 체험용 계정 | 구현 |
| 환율 수집 | 과거 일별 환율 및 최신 시장 환율 자동 수집 | 구현 |
| 대시보드 | 현재 환율, 비교 환율 대비 등락, 관측 시간, 데이터 상태 | 구현 |
| 환율 시각화 | 1개월·3개월·6개월·1년·5년 그래프 및 요약 통계 | 구현 |
| 투자 기록 관리 | 매수·매도 등록, 수정, 삭제, 필터링, 페이지네이션 | 구현 |
| 투자 분석 | 이동평균법, 잔여 원금, 실현손익, 미실현손익, 수익률, 총손익 | 구현 |
| 자동 갱신 | 30초 Polling 기반 환율 및 투자 정보 갱신 | 구현 |
| 경제 뉴스 | 경제 뉴스 수집, 정규화, 중복 방지 | 예정 |
| AI 경제 분석 | Gemini 기반 뉴스 요약 및 엔화 영향 분석 | 예정 |
| 통계 분석 | 기술통계량, 이동평균, 변동률 및 변동성 | 예정 |
| 환율 예측 | ARIMA 기반 시계열 예측, 예측구간 및 성능 평가 | 예정 |
| 목표 환율 알림 | 목표 환율 도달 시 이메일 알림 | 선택 |

### 주요 화면

| 화면 | 구성 |
| --- | --- |
| 로그인 / 회원가입 | 일반 회원 인증 및 체험 모드 |
| 대시보드 | 최신 환율, 기간별 그래프, 투자 요약 카드 8개, 최근 투자 기록 |
| 투자 관리 | 전체 거래 요약, 매수·매도 필터, 거래별 실현손익, 페이지네이션 |
| 거래 등록 / 수정 / 삭제 | 입력값 검증, 소유권 확인, 삭제 확인 화면 |

## 3. 기술 스택

| 분류 | 기술 |
| --- | --- |
| Language | Python 3.13 |
| Backend | Django 5.2 LTS, Django ORM, Django Templates |
| Frontend | HTML, CSS, JavaScript, Bootstrap 5, Chart.js 4 |
| Database | SQLite |
| HTTP / Scheduling | Requests, APScheduler 3.x |
| Financial Calculation | Python Decimal |
| Environment | python-dotenv, venv |
| Test | Django TestCase, SimpleTestCase, TransactionTestCase, unittest.mock |
| Development Tools | VS Code, Git, GitHub, DB Browser for SQLite |
| AI / Data Analysis (예정) | Google Gen AI SDK, pandas, NumPy, SciPy, statsmodels, scikit-learn |

정확한 라이브러리 버전은 `requirements.txt`를 기준으로 한다. AI 및 통계 관련 라이브러리는 초기 개발 환경에 포함되어 있으며 본 서비스 기능 연동은 이후 단계에서 진행한다.

### 외부 데이터 및 API

| 서비스 | 용도 | 적용 상태 |
| --- | --- | --- |
| [Frankfurter](https://frankfurter.dev/) | 과거 일별 JPY/KRW 환율 | 구현 |
| [Twelve Data](https://twelvedata.com/) | 최신 JPY/KRW 시장 환율 | 구현 |
| [Gemini API](https://ai.google.dev/) | 경제 뉴스 요약 및 영향 분석 | 초기 연동 테스트 / 기능 예정 |
| 경제 뉴스 RSS/API | 경제 뉴스 수집 | 출처 선정 예정 |

## 4. 시스템 아키텍처

```mermaid
flowchart TD
    F[Frankfurter API] --> EC[Exchange Client / Service]
    T[Twelve Data API] --> EC
    S[APScheduler / Management Command] --> EC
    EC --> DB[(SQLite)]
    DB --> ES[Exchange Service]
    DB --> PS[Portfolio Service]
    ES --> PS
    ES --> V[Django Views / JSON API]
    PS --> P[Presentation Layer]
    P --> V
    A[Accounts / Session Authentication] --> V
    V --> UI[Django Templates / JavaScript / Chart.js]
    UI -->|30초 Polling / 수동 조회| V
    UI -->|거래 등록·수정·삭제| V
    V -->|거래 변경 요청| PS
    PS -->|검증 및 원자적 저장| DB
```

### 데이터 수집 및 갱신 정책

| 작업 | 정책 |
| --- | --- |
| 과거 일별 환율 초기 수집 | 기본 최근 5년, 연 단위 분할 수집 |
| 일별 환율 갱신 | 매일 09:05 KST, 최근 7일 재수집 |
| 최신 시장 환율 수집 | 2분 주기 설정 |
| 브라우저 자동 조회 | 30초 주기, 저장된 DB 데이터 조회 |
| 최신성 판단 | 관측 후 300초 이상 경과 시 STALE |
| 환율 단위 | KRW / 100 JPY |
| 시간대 | UTC 기반 저장, Asia/Seoul 기준 표시 |

일별 환율은 날짜 기준 Upsert, 시장 환율은 출처와 관측 시간 기준 Upsert를 적용한다. 실제 시장 관측 시간과 최초 DB 수집 시간을 구분하며, 자동 갱신 시 외부 환율 API를 직접 호출하지 않는다. 스케줄러 주기는 설정값이며 실제 데이터 갱신은 제공자의 관측 빈도, API 한도 및 실행 상태에 영향을 받는다.

## 5. 데이터베이스 설계

```mermaid
erDiagram
    USER ||--o{ TRANSACTION : owns
    USER {
        bigint id PK
        string username UK
        string email
        boolean is_demo
    }
    TRANSACTION {
        bigint id PK
        bigint user_id FK
        string transaction_type
        decimal amount_jpy
        decimal rate
        datetime traded_at
        datetime created_at
        datetime updated_at
    }
    DAILY_EXCHANGE_RATE {
        bigint id PK
        date date UK
        decimal rate
        string source
        datetime collected_at
    }
    MARKET_EXCHANGE_RATE {
        bigint id PK
        decimal rate
        string source
        datetime observed_at
        datetime collected_at
    }
    NEWS {
        bigint id PK
        string title
        text summary
        string category
        string impact
        text analysis
        string source
        string source_url UK
        datetime published_at
        datetime created_at
    }
```

*주요 필드 중심의 ERD이며 Django 인증 기본 필드 및 일부 제약조건 표기는 생략했다. News 모델은 초기 DB 설계에 포함되어 있으나 수집·분석 기능은 예정 상태다.*

| 모델 | 역할 및 제약조건 |
| --- | --- |
| User | 사용자 및 체험용 계정 구분 |
| Transaction | 사용자별 매수·매도 기록, 양수 수량·환율, 거래 유형 제한, 사용자·거래 일시 인덱스 |
| DailyExchangeRate | 날짜 유일 제약조건, 양수 환율 |
| MarketExchangeRate | 출처 + 관측 시간 복합 유일 제약조건, 양수 환율 |
| News | 원문 URL 중복 방지, 뉴스 요약 및 분석 결과 저장용 |

## 6. 핵심 구현 및 금융 계산

### 6.1. 이동평균법 기반 원가 관리

거래를 `traded_at`, `id` 오름차순으로 재생하여 매수·매도에 따른 보유량과 취득 원가를 계산한다. 평균 환율과 손익은 거래 원장에서 파생하며 별도로 중복 저장하지 않는다.

| 지표 | 계산 방식 |
| --- | --- |
| 원화 거래 금액 | 거래 엔화 ÷ 100 × 거래 환율 |
| 평균 매수 환율 | 잔여 투자 원금 ÷ 보유 엔화 × 100 |
| 매도분 취득 원가 | 매도 전 잔여 원금 × 매도 수량 ÷ 매도 전 보유량 |
| 실현손익 | 실제 매도 금액 − 매도분 취득 원가 |
| 평가금액 | 보유 엔화 ÷ 100 × 최신 시장 환율 |
| 미실현손익 | 평가금액 − 잔여 투자 원금 |
| 미실현 수익률 | 미실현손익 ÷ 잔여 투자 원금 × 100 |
| 총손익 | 누적 실현손익 + 미실현손익 |

- 일부 매도에서는 보유량과 취득 원가를 같은 비율로 차감한다.
- 전량 매도 시 잔여 원금은 0, 평균 매수 환율은 `None`으로 처리하되 누적 실현손익을 유지한다.
- `Decimal`과 `localcontext()`를 사용하여 내부 유효 숫자 50자리로 계산하고, 표시 단계에서 `ROUND_HALF_UP`을 적용한다.
- 원화는 1원 단위, 평균 매수 환율과 수익률은 소수점 둘째 자리까지 표시한다.

#### 계산 예시

| 거래 | 엔화 수량 | 환율 (원 / 100엔) | 거래 금액 |
| --- | ---: | ---: | ---: |
| 매수 | 100,000 | 900.00 | 900,000원 |
| 매수 | 50,000 | 920.00 | 460,000원 |
| 매도 | 30,000 | 950.00 | 285,000원 |

가상의 시장 환율 912.35원을 적용한 결과:

| 지표 | 결과 |
| --- | ---: |
| 보유 엔화 | ¥120,000 |
| 평균 매수 환율 | 906.67원 |
| 잔여 투자 원금 | 1,088,000원 |
| 현재 평가금액 | 1,094,820원 |
| 누적 실현손익 | +13,000원 |
| 미실현손익 | +6,820원 |
| 미실현 수익률 | +0.63% |
| 총손익 | +19,820원 |

위 수치는 자동화 테스트의 예시이며 실제 시장 환율을 의미하지 않는다.

### 6.2. 거래 무결성 및 동시성 제어

**문제:** 최종 보유량만 검증하면 과거 매수 기록을 수정하거나 삭제했을 때 중간 거래 시점에서 보유량이 음수가 되는 문제를 발견하지 못할 수 있다. 동시에 매도 요청이 실행되는 경우에도 초과 매도가 발생할 수 있다.

**해결:** 등록·수정·삭제를 `transaction.atomic()` 내부에서 실행하고 전체 거래를 시간순으로 검증한다. 검증에 실패하면 DB 변경을 롤백한다. SQLite의 `IMMEDIATE` 트랜잭션 모드와 10초 잠금 대기 설정을 적용하여 쓰기 트랜잭션을 직렬화하도록 설계했다.

```mermaid
flowchart TD
    A[거래 등록 / 수정 / 삭제] --> B[사용자 권한 및 입력값 검증]
    B --> C[BEGIN IMMEDIATE / atomic]
    C --> D[거래 DB 변경]
    D --> E[전체 거래 시간순 재계산]
    E --> F{모든 거래 시점의 보유량이 정상인가?}
    F -->|Yes| G[COMMIT]
    F -->|No| H[ROLLBACK]
```

예를 들어 100,000엔 매수 → 80,000엔 매도 → 100,000엔 매수 순서에서 최초 매수를 삭제하면 최종 보유량은 20,000엔이지만 중간 보유량은 -80,000엔이다. 이 경우 삭제를 거부한다.

### 6.3. 환율과 투자 평가정보의 일관성

대시보드 최초 조회 및 통합 API에서 한 번 조회한 최신 환율 결과를 투자 요약 Service에 전달한다. 환율 카드와 평가금액을 각각 다른 환율로 계산하지 않도록 한다.

- `calculate_cost_basis()` : 거래 기반 취득 원가 및 실현손익 계산
- `calculate_portfolio_valuation()` : 시장 환율 기반 투자 평가
- `get_portfolio_summary()` : 전체 금융 정보 통합
- `presentation.py` : Decimal 반올림, 표시 문자열 및 손익 방향 처리

| 환율 상태 | 평가 정책 |
| --- | --- |
| FRESH | 최신 관측 환율 적용 |
| STALE | 마지막 관측 환율 적용, 갱신 지연 안내 |
| UNAVAILABLE | 보유분 평가금액·미실현손익 미계산 |
| 조회 실패 | 최초 화면은 거래 기반 정보 유지, 자동 조회 실패 시 마지막 표시값 유지 |

보유 엔화가 없는 경우 평가금액과 미실현손익은 0이며 미실현 수익률은 계산하지 않는다. 환율 변동과 평가손익은 동일한 통합 API 응답으로 갱신한다.

## 7. 프로젝트 구조

```text
JPY-Insight/
├── accounts/                 # 사용자 모델, 인증, 체험용 계정
├── config/                   # Django 설정 및 루트 URL
│   ├── settings.py
│   ├── settings_concurrency.py
│   └── urls.py
├── dashboard/                # 대시보드 View 및 테스트
├── exchange/                 # 환율 API 클라이언트, 수집, 조회
│   ├── management/commands/  # 수집 및 스케줄러 명령어
│   ├── models.py
│   ├── services.py
│   └── views.py
├── portfolio/                # 투자 기록 및 금융 계산
│   ├── constants.py
│   ├── models.py
│   ├── forms.py
│   ├── services.py
│   ├── presentation.py
│   ├── views.py
│   ├── urls.py
│   ├── tests.py
│   └── test_investment.py
├── news/                     # 뉴스 데이터 모델 / 기능 예정
├── analytics/                # 통계 및 시계열 분석 예정
├── alerts/                   # 목표 환율 알림 예정
├── templates/
│   ├── base.html
│   ├── accounts/
│   ├── dashboard/
│   │   ├── index.html
│   │   └── portfolio_summary.html
│   └── portfolio/
│       ├── index.html
│       ├── form.html
│       └── confirm_delete.html
├── static/
│   ├── css/style.css
│   └── js/dashboard.js
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

주요 파일만 표기했으며 migrations, `__init__.py` 및 기타 파일은 생략했다.

## 8. 설치 및 실행

Windows PowerShell 기준이다. Python 3.13 및 Git이 설치되어 있어야 한다. GitHub 저장소를 Clone 또는 다운로드한 후 프로젝트 루트(`manage.py`가 있는 위치)에서 실행한다.

### 8.1. 가상환경 및 라이브러리

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

### 8.2. 환경변수 설정

```powershell
Copy-Item .env.example .env
```

`.env`를 열고 `.env.example`에 정의된 환경변수에 실제 값을 입력한다.

| 설정 | 용도 |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django 필수 보안 키 |
| `DJANGO_DEBUG` | 로컬 개발 시 `True` |
| Twelve Data API Key | 최신 시장 환율 수집 |
| Gemini API Key / Model | 향후 AI 뉴스 분석 |
| 이메일 설정 | 향후 선택적 알림 기능 |

Django Secret Key 생성:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

발급된 키를 `.env`에 입력한다. Frankfurter는 API Key 없이 이용하는 방식으로 구현되어 있다. 외부 서비스의 사용량 및 이용 조건을 확인한 후 실행한다.

### 8.3. 데이터베이스 초기화 및 환율 수집

```powershell
python manage.py migrate
python manage.py check
python manage.py collect_daily_rates
python manage.py collect_market_rate
```

과거 환율을 최근 1년으로 제한하거나 특정 기간만 수집할 수도 있다.

```powershell
python manage.py collect_daily_rates --years 1
python manage.py collect_daily_rates --start-date 2025-01-06 --end-date 2025-01-10
```

### 8.4. Django 서버 및 환율 스케줄러 실행

**터미널 1 — 웹 서버**

```powershell
python manage.py runserver
```

브라우저에서 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)에 접속한다. 회원가입하거나 로그인 화면에서 체험용 계정을 이용할 수 있다. 체험용 계정은 거래 조회만 가능하다.

**터미널 2 — 자동 환율 수집 (선택)**

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py run_exchange_scheduler
```

스케줄러는 웹 서버와 별도로 하나의 프로세스만 실행한다. 수집을 하지 않는 경우 기존 저장된 환율을 사용하며 데이터가 없으면 미수집 상태로 표시한다. 실행 종료는 각 터미널에서 `Ctrl+C`를 사용한다.

### 8.5. 라이브러리 변경 시

```powershell
python -m pip freeze | Out-File -Encoding utf8 requirements.txt
python -m pip check
```

## 9. API 명세

### 환율 및 투자 요약 JSON API

| Method | Endpoint | 설명 |
| --- | --- | --- |
| GET | `/exchange/api/latest/` | 최신 시장 환율 및 비교 환율 정보 |
| GET | `/exchange/api/history/?period=1m` | 기간별 일별 환율 및 요약 통계 |
| GET | `/portfolio/api/summary/` | 환율·투자 통합 요약 |

- 조회 기간: `1m`, `3m`, `6m`, `1y`, `5y`
- 세션 인증 필요, 체험용 계정 조회 허용
- 금융 계산값은 JSON의 Decimal 문자열로 반환하며 화면 표시용 데이터는 별도로 제공
- 사용자별 API 응답 캐시 제한 (`never_cache`)

#### 투자 요약 API 응답 예시 (일부 필드)

```json
{
  "exchange_summary": {
    "rate": "912.3500",
    "status": "FRESH",
    "unit": "KRW_PER_100_JPY"
  },
  "portfolio_summary": {
    "holding_amount": "120000",
    "remaining_cost": "1088000",
    "market_rate": "912.3500",
    "valuation_amount": "1094820",
    "realized_profit": "13000",
    "unrealized_profit": "6820",
    "total_profit": "19820"
  },
  "portfolio_cards": {
    "realized_profit": {
      "label": "누적 실현손익",
      "text": "+13,000원",
      "direction": "UP"
    }
  },
  "portfolio_notice": "최신 관측 환율 기준으로 평가한 투자 정보입니다."
}
```

실제 응답에는 관측 시간, 비교 환율 및 기타 투자 요약 필드, 전체 카드가 포함된다. Decimal 문자열의 후행 0 등은 실제 값에 따라 달라질 수 있다.

### 투자 관리 페이지

| Method | Endpoint | 설명 |
| --- | --- | --- |
| GET | `/portfolio/` | 거래 목록 조회 |
| GET / POST | `/portfolio/create/` | 등록 화면 / 등록 처리 |
| GET / POST | `/portfolio/<id>/edit/` | 수정 화면 / 수정 처리 |
| GET / POST | `/portfolio/<id>/delete/` | 삭제 확인 / 삭제 처리 |

- 목록 필터: `type=ALL`, `BUY`, `SELL`
- 페이지네이션: `page` 파라미터, 페이지당 10건
- 타인 거래 접근 제한, 체험용 계정 변경 제한, POST 요청 CSRF 보호

## 10. 자동화 테스트

DAY 05 기준 실제 로컬 실행 결과:

| 검증 범위 | 검색 | 통과 | 건너뜀 | 실패 | 소요 시간 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 신규 투자 기능 테스트 | 45 | 45 | 0 | 0 | 5.387초 |
| 전체 회귀 테스트 | 142 | 141 | 1 | 0 | 4.214초 |

신규 테스트 45개는 전체 회귀 테스트 142개에 포함된다. 일반 회귀 테스트에서 건너뛴 1개는 파일 기반 SQLite 동시성 테스트이며 별도 실행이 필요하다.

| 신규 투자 테스트 분류 | 테스트 수 |
| --- | ---: |
| 이동평균법 및 실현손익 | 8 |
| 평가금액 및 수익률 | 5 |
| 금융 데이터 표시 | 2 |
| 거래 입력 Form | 4 |
| CRUD 및 데이터 무결성 | 9 |
| 투자 관리 View | 7 |
| 투자 요약 JSON API | 8 |
| 대시보드 통합 | 2 |
| **합계** | **45** |

```powershell
# 전체 회귀 테스트
python manage.py test accounts portfolio dashboard exchange -v 2

# 신규 투자 기능 테스트
python manage.py test portfolio.test_investment -v 2

# 파일 기반 SQLite 동시성 테스트 (별도 실행)
python manage.py test portfolio.tests.PortfolioConcurrencyTests --settings=config.settings_concurrency --parallel 1 -v 2
```

외부 서비스 응답과 장애 상황은 Mocking을 사용하여 재현한다. 테스트 중 의도적인 예외 로그가 출력될 수 있으며 최종 `OK`/`FAILED` 결과를 기준으로 판단한다. Django 테스트는 서버 응답과 템플릿 렌더링을 검증하며 브라우저의 실제 Polling은 별도 수동 테스트 대상이다.

## 11. 개발 로드맵

| 단계 | 개발 내용 | 상태 |
| --- | --- | --- |
| DAY 01 | 개발 환경 구축 및 외부 API 초기 연동 | 구현 |
| DAY 02 | DB 설계 및 사용자 인증 | 구현 |
| DAY 03 | 외부 환율 API 연동 및 자동 수집 | 구현 |
| DAY 04 | 환율 데이터 시각화 및 대시보드 | 구현 |
| DAY 05 | 투자 기록 관리 및 수익률 계산 | 기능 구현 / 마무리 |
| DAY 06 | 경제 뉴스 자동 수집 | 예정 |
| DAY 07 | AI 뉴스 요약 및 엔화 영향 분석 | 예정 |
| DAY 08 | 환율 데이터 기초 통계 분석 | 예정 |
| DAY 09 | ARIMA 기반 환율 예측 | 예정 |
| DAY 10 | 예측 성능 평가 및 모델 검증 | 예정 |
| DAY 11 | 목표 환율 알림 | 선택 |
| DAY 12 | UI/UX 및 디자인 개선 | 예정 |
| DAY 13 | 전체 기능 통합 및 최종 테스트 | 예정 |
| DAY 14 | README 및 포트폴리오 최종 정리 | 예정 |

## 12. 제약사항 및 보안

- 로컬 환경을 대상으로 하며 클라우드 배포 및 대규모 트래픽 처리는 범위에서 제외한다.
- 시장 환율은 은행의 실제 환전 환율과 다를 수 있으며, 수수료·스프레드·세금은 계산하지 않는다.
- Frankfurter 비교값과 Twelve Data 시장 관측값은 출처와 관측 기준이 다르므로 등락률은 공식 전일 종가 대비 수익률과 다를 수 있다.
- 미실현 수익률은 현재 잔여 투자 원금 대비 손익이며 전체 기간 누적 또는 연환산 수익률이 아니다.
- SQLite는 DB 단위 쓰기 제어를 사용하며, 대량 거래 및 동시 접속 환경에는 추가 최적화가 필요하다. 직접 SQL 또는 Service를 우회한 변경에 대해서는 시간순 원장 검증을 보장하지 않는다.
- Decimal 기반 계산에도 반복 나눗셈과 SQLite 숫자 저장에 따른 정밀도 한계가 존재한다.
- 외부 API 한도 및 장애에 따라 환율 갱신이 지연될 수 있다. 저장과 사용은 제공자 이용 조건을 따른다.
- `.env`, `db.sqlite3`, `.venv/`, `__pycache__/`는 Git 추적 대상에서 제외한다. 실제 API Key, 비밀번호 및 개인 투자 데이터는 저장소에 공개하지 않는다.
- 향후 제공할 AI 분석과 통계 예측은 참고 정보이며 미래 환율이나 투자 수익을 보장하지 않는다.

---

**JPY Insight** · 개인 학습 및 포트폴리오 프로젝트
