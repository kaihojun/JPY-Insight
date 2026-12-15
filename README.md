# JPY Insight

**엔화 환율 모니터링 · 투자 관리 · 경제 뉴스 수집 · 데이터 분석 플랫폼**

JPY Insight는 일본 엔화(JPY)와 한국 원화(KRW)의 환율 데이터를 수집하고, 개인 투자 기록과 경제기관 발표 자료를 함께 조회할 수 있도록 설계한 Django 기반 웹 프로젝트입니다. 환율 모니터링과 투자 손익 계산을 기반으로 AI 경제 뉴스 분석, 통계 분석 및 시계열 예측 기능까지 확장하는 것을 목표로 합니다.

> 개발 상태: DAY 06 — 경제 뉴스 수집 및 조회 기능 구현. AI 분석 및 예측은 개발 예정입니다. 로컬 실행을 대상으로 하며 실제 서비스 배포는 범위에 포함하지 않습니다.

## 1. 주요 기능

| 기능 | 상세 내용 | 상태 |
|---|---|---|
| 회원 관리 | 회원가입, 로그인, 로그아웃, 읽기 전용 체험 계정, 사용자별 데이터 접근 제어 | 구현 |
| 환율 수집 | Frankfurter 일별 환율, Twelve Data 시장 환율, 자동 수집 및 DB 저장 | 구현 |
| 환율 대시보드 | 현재 환율, 직전 일별 환율 대비 등락, 기간별 그래프 및 요약 통계 | 구현 |
| 투자 관리 | 매수·매도 등록·조회·수정·삭제, 이동평균 매입단가, 실현·미실현손익 및 수익률 | 구현 |
| 경제 뉴스 | 공식 RSS 수집, 키워드 필터링, 정규화, 중복 방지, 자동 수집, 목록·원문 링크 | 구현 |
| AI 경제 분석 | 한국어 제목·요약, 엔화 영향 및 판단 근거, 키워드, 일별 브리핑·히스토리 | 예정 (저장 모델 및 UI 기반 구현) |
| 통계 분석 | 기술통계, 이동평균, 변동성, 환율 그래프 경제 이벤트 연동 | 예정 |
| 시계열 예측 | ARIMA, 예측구간, 기준 모델 비교 및 오차 평가 | 예정 |
| 목표 환율 알림 | 목표 환율 조건 및 이메일 알림 | 선택 기능 · 예정 |

## 2. 기술 스택

| 구분 | 기술 |
|---|---|
| Language | Python 3.13 |
| Backend | Django 5.2 LTS, Django ORM, Service Layer |
| Database | SQLite |
| Frontend | HTML5, CSS3, JavaScript, Django Template, Bootstrap 5.3 |
| Visualization | Chart.js 4 |
| HTTP / RSS | Requests, feedparser |
| Scheduling | APScheduler 3.x |
| Environment | venv, python-dotenv |
| Testing | Django TestCase, SimpleTestCase, unittest.mock |
| AI (연동 예정) | Gemini API, google-genai, Pydantic |
| Statistics / ML (활용 예정) | NumPy, Pandas, SciPy, Statsmodels, Scikit-learn |
| Development | Windows, VS Code, Git, GitHub, DB Browser for SQLite |

정확한 패키지 버전은 `requirements.txt`를 기준으로 합니다.

## 3. 시스템 아키텍처

Django MVT 구조에 Service Layer를 추가하여 데이터 수집, 금융 계산 및 화면 렌더링의 책임을 분리합니다. 외부 데이터 수집과 웹 서버를 독립 프로세스로 실행하며, 사용자 화면에서는 저장된 데이터를 조회합니다.

```mermaid
flowchart TD
    F[Frankfurter API] --> E[Exchange Client]
    T[Twelve Data API] --> E
    B[BOJ RSS] --> N[News Client]
    M[Fed Monetary RSS] --> N
    S[Fed Speeches RSS] --> N
    ES[Exchange Scheduler] --> E
    NS[News Scheduler] --> N
    E --> EV[Exchange Service]
    N --> NF[Filter and Normalizer]
    NF --> NV[News Service]
    EV --> DB[(SQLite)]
    NV --> DB
    U[Browser] --> V[Django URL and View]
    V --> SV[Exchange / Portfolio / News Services]
    SV <--> DB
    V --> H[Django Template / JSON API]
    H --> U
    DB -.-> AI[Gemini Analysis - Planned]
    AI -.-> DB
```

## 4. 데이터 제공처 및 자동 수집

### 환율

| 제공처 | 활용 데이터 | 수집 정책 |
|---|---|---|
| [Frankfurter](https://frankfurter.dev/) | 일별 JPY/KRW 기준 환율 | 최초 과거 5년 수집 명령 제공, 매일 09:05 KST 최근 7일 갱신 |
| [Twelve Data](https://twelvedata.com/) | 최신 시장 환율 | 2분 주기, API 키 필요 |

- 환율 단위는 **100 JPY당 KRW**로 통일합니다.
- 금액 및 환율 계산은 `Decimal`을 활용합니다.
- 시장 환율의 관측 시간과 DB 수집 시간을 구분하며 최신 관측 데이터를 조회합니다.
- 시장 환율이 5분 이상 오래되면 STALE 상태로 표시합니다. 오래된 환율이 곧 API 장애를 의미하는 것은 아닙니다.
- 화면 자동 갱신 주기는 30초이며 시장 환율 수집 주기와 별개입니다.
- 일별 환율 그래프 조회 범위: 1개월, 3개월, 6개월, 1년, 5년. 관측되지 않은 날짜의 환율은 임의 생성하지 않습니다.

### 경제 뉴스

현재 **2개 공식 경제기관의 RSS 피드 3개**를 사용합니다.

| RSS 식별자 | 기관 | 데이터 | 상태 |
|---|---|---|---|
| `BOJ` | Bank of Japan | [일본은행 영문 공지](https://www.boj.or.jp/en/rss/whatsnew.xml) | 활성 |
| `FED_MONETARY` | Federal Reserve | [통화정책 발표](https://www.federalreserve.gov/feeds/press_monetary.xml) | 활성 |
| `FED_SPEECHES` | Federal Reserve | [연준 관계자 연설](https://www.federalreserve.gov/feeds/speeches.xml) | 활성 |
| `BLS_CPI`, `BLS_EMPLOYMENT` | Bureau of Labor Statistics | 물가·고용 | 비활성 |
| `BOK_MONETARY`, `BOK_FOREIGN_EXCHANGE` | Bank of Korea | 통화정책·외환시장 | 비활성 |

미국 노동통계국은 URL 식별 및 대체 피드 검증, 한국은행은 데이터 활용 조건 확인 후 활성화를 검토합니다. 출처 필터는 RSS 식별자가 아닌 기관명을 기준으로 제공합니다.

| 자동화 항목 | 정책 |
|---|---|
| 시장 환율 | 2분마다, 시작 시 즉시 실행 |
| 일별 환율 | 매일 09:05 KST, 최근 7일 재수집 (시작 시에도 실행) |
| 경제 뉴스 | 30분마다, 시작 시 즉시 실행 |
| AI 일별 브리핑 | 매일 09:00 KST, 이전 24시간 기준 (예정) |

## 5. 핵심 구현

### 5.1 환율 데이터 수집 및 대시보드

- API 응답의 데이터 형식, 날짜, 환율의 유효성 검증
- 일별 환율은 날짜 기준 일괄 Upsert, 시장 환율은 제공처와 관측 시각 기준 Upsert
- 최신 환율 상태(FRESH, STALE, UNAVAILABLE) 구분
- Chart.js를 활용한 기간별 일별 환율 그래프 및 최댓값·최솟값·평균 표시
- Fetch API를 이용한 환율·투자 요약 갱신, 요청 중복 및 오래된 응답 처리
- 조회 오류 시 안내 메시지를 제공하고 가능한 경우 기존 화면 데이터를 유지

### 5.2 엔화 투자 관리

- 로그인 사용자별 거래 조회 및 수정·삭제 권한 검증
- 이동평균법 기반 매입단가 및 손익 계산
- 매도 시 보유 수량 초과 검증, 과거 거래 수정·삭제 후 전체 거래 이력 재검증
- SQLite IMMEDIATE 트랜잭션과 원자적 작업을 통한 동시 쓰기 문제 완화
- 수수료 및 세금은 현재 계산 범위에서 제외

| 항목 | 계산 방식 |
|---|---|
| 거래금액 | 엔화 수량 / 100 × 거래 환율 |
| 평균 매입 환율 | 잔여 매입원가 / 보유 엔화 × 100 |
| 실현손익 | 매도금액 − 매도분에 배분된 매입원가 |
| 평가금액 | 보유 엔화 / 100 × 현재 환율 |
| 미실현손익 | 평가금액 − 잔여 매입원가 |
| 미실현 수익률 | 미실현손익 / 잔여 매입원가 × 100 |
| 총손익 | 실현손익 + 미실현손익 |

현재 환율을 조회할 수 없는 경우 평가 관련 지표를 임의로 0으로 표시하지 않습니다. 보유량 또는 원가가 0인 경우 수익률을 계산할 수 없는 상태를 구분합니다.

### 5.3 경제 뉴스 ETL 파이프라인

```mermaid
flowchart LR
    A[Official RSS] --> B[HTTP and RSS Parsing]
    B --> C[Economic Keyword Filter]
    C --> D[Normalization]
    D --> E[7-day Window Check]
    E --> F{Normalized URL Exists?}
    F -->|No| G[Insert News]
    F -->|Yes| H[Keep Existing News]
    G --> I[(SQLite)]
    H --> I
    I --> J[News Page and Dashboard]
```

- **Extract:** HTTP 요청 타임아웃, 응답 크기 제한, RSS 파싱 및 제공처별 장애 처리
- **Transform:** 통화정책·외환·물가·경제성장·고용·금융시장 키워드, 비경제 공지 제외, HTML 제거, URL 추적 파라미터 제거, UTC 날짜 정규화
- **Load:** 최근 7일 수집 범위 검사, `source_url` Unique 제약조건 및 `get_or_create()`를 사용한 개별 트랜잭션 저장
- 발행일을 확인할 수 없는 항목은 현재 정책상 저장 가능하며 UI에서 발행일 미확인으로 표시합니다. 미래 발행일은 제외합니다.
- 동일 URL을 재수집해도 기존 AI 분석 결과를 변경하지 않습니다. 다른 URL의 동일 기사는 별도로 저장될 수 있습니다.
- RSS 수집·전처리를 DB 트랜잭션 밖에서 수행하고 저장 단위로 실패를 격리합니다.
- 전체 뉴스 통계, 기관·분석 상태 필터, 10건 단위 페이지네이션, 대시보드 최근 5건, 공식 원문 링크를 제공합니다.
- 이용 허용 범위 미확인 뉴스는 `SKIPPED`로 저장하며 `COMPLETED` 뉴스만 실제 분석 결과를 표시합니다.

### 5.4 스케줄러와 데이터 일관성

환율과 뉴스 스케줄러는 별도 프로세스에서 실행합니다. 각 스케줄러는 APScheduler `BlockingScheduler`, 단일 작업 스레드, `max_instances=1`, `coalesce=True`를 사용합니다. 뉴스 작업은 5분의 실행 지연 허용 시간을 설정하고 실행 전후 DB 연결을 정리합니다. `max_instances`는 프로세스 내부 제한이므로 동일 스케줄러를 여러 개 실행하지 않습니다.

## 6. 데이터베이스 설계

```mermaid
erDiagram
    USER ||--o{ TRANSACTION : owns
    DAILY_BRIEFING ||--o{ BRIEFING_NEWS : includes
    NEWS ||--o{ BRIEFING_NEWS : references
    USER {
        integer id PK
        string username UK
        boolean is_demo
    }
    TRANSACTION {
        integer id PK
        integer user_id FK
        string transaction_type
        decimal amount_jpy
        decimal rate
        datetime traded_at
    }
    DAILY_EXCHANGE_RATE {
        integer id PK
        date date UK
        decimal rate
        string source
    }
    MARKET_EXCHANGE_RATE {
        integer id PK
        decimal rate
        string source
        datetime observed_at
    }
    NEWS {
        integer id PK
        string title
        string source
        string source_url UK
        datetime published_at
        boolean analysis_allowed
        string analysis_status
        string impact
        date event_date
        boolean is_key_event
    }
    DAILY_BRIEFING {
        integer id PK
        date briefing_date UK
        datetime period_start
        datetime period_end
        integer news_count
    }
    BRIEFING_NEWS {
        integer id PK
        integer dailybriefing_id FK
        integer news_id FK
    }
```

주요 필드 중심의 논리 ERD입니다. 실제 Django 테이블과 전체 필드는 각 App의 `models.py` 및 Migration을 참조합니다.

| 모델 | 역할 및 제약 |
|---|---|
| User | Django 사용자 확장, 체험 계정 구분 |
| Transaction | 사용자별 매수·매도 이력, 양수 금액·환율 검증 |
| DailyExchangeRate | 날짜별 기준 환율, 날짜 Unique |
| MarketExchangeRate | 시장 관측 환율, source + observed_at 복합 Unique |
| News | 원본 뉴스, 한국어 제목·요약·키워드·영향·분석 상태, URL Unique |
| DailyBriefing | 날짜별 브리핑, 기간 및 영향별 집계, News와 M:N 관계 (생성 기능 예정) |

뉴스 분석 상태: `PENDING`, `COMPLETED`, `FAILED`, `SKIPPED`. 엔화 영향 분류: `STRONG`, `WEAK`, `NEUTRAL`, `UNCERTAIN`. 분석 이전 `UNCERTAIN`은 초기값이며 실제 AI 판단으로 집계하지 않습니다.

## 7. 프로젝트 구조

```text
JPY-Insight/
├── accounts/                 # 사용자 인증 및 체험 계정
├── dashboard/                # 통합 대시보드
├── exchange/                 # 환율 수집, 조회 및 자동화
│   ├── clients/
│   ├── management/commands/
│   ├── models.py
│   ├── services.py
│   └── views.py
├── portfolio/                # 거래 관리 및 금융 계산
│   ├── forms.py
│   ├── models.py
│   ├── services.py
│   ├── presentation.py
│   └── views.py
├── news/                     # 경제 뉴스 ETL 및 조회
│   ├── management/commands/
│   │   ├── collect_news.py
│   │   └── run_news_scheduler.py
│   ├── clients.py
│   ├── constants.py
│   ├── exceptions.py
│   ├── filters.py
│   ├── normalizers.py
│   ├── models.py
│   ├── services.py
│   ├── scheduler.py
│   ├── views.py
│   └── test_*.py
├── analytics/                # 통계·예측 (예정)
├── alerts/                   # 목표 환율 알림 (예정)
├── config/                   # Django 설정 및 URL
├── templates/
│   ├── accounts/
│   ├── dashboard/
│   ├── portfolio/
│   ├── news/
│   │   ├── index.html
│   │   └── recent.html
│   └── base.html
├── static/
│   ├── css/style.css
│   └── js/dashboard.js
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

주요 파일만 표시했으며 Migration, 초기화 파일 및 기타 테스트 파일은 일부 생략했습니다.

## 8. 설치 및 실행 (Windows PowerShell)

저장소를 내려받아 `manage.py`가 있는 프로젝트 루트에서 실행합니다.

### 8.1 가상환경 및 의존성

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

### 8.2 환경변수

```powershell
Copy-Item .env.example .env
```

`.env.example`의 변수명을 유지한 채 `.env`에 실제 설정값을 입력합니다. `DJANGO_SECRET_KEY`는 필수이며 `DJANGO_DEBUG=True`는 로컬 개발에서만 사용합니다. Twelve Data API 키는 시장 환율 수집에 필요합니다. Gemini API 키와 모델 설정은 DAY 07, 이메일 설정은 알림 구현 단계에서 사용합니다. Frankfurter 및 현재 활성 RSS는 별도 API 키 없이 접근합니다.

개발용 Django 비밀키 생성:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

실제 비밀키 및 API 키는 GitHub에 올리지 않습니다.

### 8.3 DB 초기화 및 체험 계정

```powershell
python manage.py migrate
python manage.py check
python manage.py create_demo_user
```

관리자 페이지가 필요한 경우:

```powershell
python manage.py createsuperuser
```

### 8.4 최초 데이터 수집

```powershell
python manage.py collect_daily_rates --years 5
python manage.py collect_market_rate
python manage.py collect_news
```

외부 API 호출은 네트워크 상태 및 제공자의 이용 한도에 영향을 받습니다. 과거 환율 수집은 기본 5년 또는 `--years 1` 등으로 기간을 지정할 수 있습니다.

### 8.5 프로젝트 실행

VS Code에서 터미널 3개를 열고 각각 가상환경을 활성화한 뒤 실행합니다.

| 터미널 | 명령어 | 역할 |
|---|---|---|
| 1 | `python manage.py runserver` | Django 웹 서버 |
| 2 | `python manage.py run_exchange_scheduler` | 환율 자동 수집 |
| 3 | `python manage.py run_news_scheduler` | 뉴스 자동 수집 |

브라우저 접속: <http://127.0.0.1:8000/>

관리자 페이지: <http://127.0.0.1:8000/admin/>

각 프로세스는 Ctrl+C로 종료합니다. Windows/Python 3.13 환경에서 뉴스 스케줄러의 종료 지연이 관찰되었으며, 개선은 보류 중입니다. PC 종료 또는 절전 상태에서는 자동 수집이 중단됩니다.

## 9. 수동 실행 명령어

```powershell
# 최근 1년 일별 환율
python manage.py collect_daily_rates --years 1

# 특정 기간 일별 환율
python manage.py collect_daily_rates --start-date 2025-01-06 --end-date 2025-01-10

# 최신 시장 환율
python manage.py collect_market_rate

# 전체 활성 RSS
python manage.py collect_news

# 일본은행 RSS만 수집
python manage.py collect_news --source BOJ

# 여러 RSS 선택 수집
python manage.py collect_news --source BOJ --source FED_MONETARY
```

뉴스 명령어는 미등록·비활성 제공처 입력, RSS 실패 및 부분 DB 저장 실패 시 오류 종료합니다. 정상적으로 저장된 데이터는 유지됩니다.

## 10. 주요 URL 및 내부 API

| Method | URL | 설명 |
|---|---|---|
| GET | `/` | 통합 대시보드 |
| GET | `/portfolio/` | 투자 거래 목록 |
| GET | `/news/` | 뉴스 목록, source/status/page 필터 |
| GET | `/exchange/api/latest/` | 최신 환율 및 등락·관측 정보 |
| GET | `/exchange/api/history/?period=1m` | 기간별 일별 환율 및 통계 |
| GET | `/portfolio/api/summary/` | 사용자 투자 요약 및 화면 갱신 데이터 |
| GET | `/admin/` | 관리자 페이지 (권한 필요) |

사용자용 페이지와 내부 API는 인증이 필요합니다. 뉴스와 환율은 공통 데이터이며 투자 기록은 로그인 사용자별로 분리합니다.

## 11. 실제 구현 결과

### 경제 뉴스 수집 검증 (2026-12-15 KST)

| 항목 | BOJ | FED_MONETARY | FED_SPEECHES | 합계 |
|---|---:|---:|---:|---:|
| RSS 수신 | 42 | 15 | 15 | 72 |
| 관련 뉴스 | 14 | 15 | 6 | 35 |
| 키워드 제외 | 28 | 0 | 9 | 37 |
| 기간 제외 | 11 | 13 | 4 | 28 |
| 정규화 실패 | 0 | 0 | 0 | 0 |
| 최종 저장 대상 | 3 | 2 | 2 | 7 |
| 자동 재수집 시 중복 제외 | 3 | 2 | 2 | 7 |
| 자동 재수집 시 신규 저장 | 0 | 0 | 0 | 0 |
| 자동 재수집 시 DB 오류 | 0 | 0 | 0 | 0 |

- 실제 DB 저장 및 관리자 화면에서 뉴스 7건 확인 (BOJ 3건, Fed 4건)
- 키워드·기간 적용에 따른 원본 데이터 감소율: **90.28% (65/72)**
- 동일 RSS 재수집 시 기존 뉴스 7건 중복 제외, 신규 저장 0건
- 23:50:03 KST 스케줄러 최초 실행에서 활성 RSS 3개 모두 성공
- 뉴스 목록 및 대시보드 최근 뉴스 UI 표시 확인, 공통 카드 높이 문제 수정

감소율은 정책에 따른 처리량 감소 지표이며 뉴스 선별 정확도나 AI 분석 정확도를 의미하지 않습니다. 실제 30분 반복 실행은 별도 검증이 필요합니다.

## 12. 자동화 테스트

| 범위 | 구성 테스트 수 | 확인 상태 |
|---|---:|---|
| DAY 05까지 전체 회귀 | 142 | 141 통과, 1 Skip (DAY 05 실행 결과) |
| 뉴스 키워드 필터 | 15 | 통과 확인 |
| 뉴스 정규화 | 16 | 통과 확인 |
| 뉴스 Service 및 DB | 15 | 통과 확인 |
| 뉴스 Management Command | 9 | 통과 확인 |
| 뉴스 스케줄러 | 8 | 실행 결과 확인 필요 |
| 뉴스 조회 및 대시보드 | 16 | 실행 결과 확인 필요 |
| DAY 06 뉴스 전체 | 79 | 55개 통과 확인 (0.129초), 신규 24개 미확인 |
| 전체 프로젝트 예상 | 221 | DAY 06 최종 회귀 테스트 확인 필요 |

```powershell
python manage.py test news -v 2
python manage.py test accounts portfolio dashboard exchange news -v 2
```

실제 RSS 요청을 Mock으로 대체하여 테스트 데이터의 일관성을 유지합니다. 테스트 DB를 사용하므로 로컬 운영 DB를 변경하지 않습니다. SQLite 파일 기반 동시성 검증은 인메모리 DB 테스트와 별개로 수행하며, 브라우저 JavaScript 동작 및 UI는 수동 검증이 필요합니다.

## 13. 개발 로드맵

| Day | 내용 | 상태 |
|---|---|---|
| 01 | 개발 환경 구축 | 완료 |
| 02 | DB 설계 및 사용자 인증 | 완료 |
| 03 | 환율 API 연동 및 자동 수집 | 완료 |
| 04 | 환율 시각화 및 대시보드 | 완료 |
| 05 | 투자 기록 및 수익률 계산 | 완료 |
| 06 | 경제 뉴스 자동 수집 및 조회 | 구현 완료 · 최종 검증 및 Git 반영 진행 중 |
| 07 | Gemini 뉴스 분석 및 일별 브리핑 | 예정 |
| 08 | 환율 통계 분석 및 경제 이벤트 연동 | 예정 |
| 09 | ARIMA 환율 예측 | 예정 |
| 10 | 예측 모델 평가 및 개선 | 예정 |
| 11 | 목표 환율 알림 | 선택 기능 · 예정 |
| 12 | UI/UX 개선 | 예정 |
| 13 | 통합 테스트 및 리팩토링 | 예정 |
| 14 | 최종 포트폴리오 및 문서 정리 | 예정 |

## 14. 유지보수 및 보안

- 의존성 추가 또는 버전 변경 후 실행:

```powershell
python -m pip freeze | Out-File -Encoding utf8 requirements.txt
python -m pip check
```

- 모델 변경 시 Migration 파일을 생성·적용하고 Git에 포함합니다.
- `.env`, `.venv/`, `db.sqlite3` 및 개인정보·API 비밀값은 Git 추적 대상에서 제외합니다.
- SQLite는 동시 쓰기에 제한이 있습니다. 외부 네트워크 요청 중 DB 트랜잭션을 유지하지 않으며 다중 프로세스의 쓰기 잠금 가능성은 남아 있습니다.
- RSS 링크를 제공하되 데이터 저장·재사용 및 AI 처리 범위는 제공처 조건을 확인하여 결정합니다. 현재 수집 뉴스의 AI 분석은 승인하지 않은 상태입니다.
- 외부 API의 요금제 및 요청 한도, 데이터 제공 정책 변경에 따라 수집 설정을 조정해야 합니다.
- Windows Ctrl+C 종료 지연, 30분 주기 반복 실행 검증, 반응형 UI 개선, 미분석 뉴스 재처리 정책은 후속 개발에서 검토합니다.
- 환율 정보는 제공자의 관측·기준 환율이며 실제 은행 환전 가격과 다를 수 있습니다. AI 분석 및 통계 예측은 참고용으로 실제 환율 방향이나 투자 수익을 보장하지 않습니다.
