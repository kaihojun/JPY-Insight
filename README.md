# JPY Insight

**AI 경제 뉴스 및 통계 데이터 분석 기반 엔화 투자 의사결정 지원 시스템**

JPY Insight는 엔화 관련 경제 뉴스와 환율 데이터를 자동 수집·가공하고, Gemini 기반 정성적 분석 및 환율 통계 분석을 통해 시장 동향 파악과 개인 투자 기록 관리를 지원하는 Django 웹 서비스입니다.

- 개인 프로젝트 (1인 개발)
- 개발 상태: 핵심 기능 구현 완료 · 로컬 실행 환경 기준
- 최종 제공 기능: 환율 조회 및 데이터 수집, 투자 기록 및 손익 관리, AI 경제 뉴스 분석 및 브리핑, 환율 통계 분석 및 시각화
- ARIMA 환율 예측은 별도로 구현·검증했으나 최종 서비스에서는 비활성화했습니다. 목표 환율 알림은 최종 제공 범위에 포함하지 않습니다.

## 1. 주요 기능

| 기능 | 상세 내용 |
|---|---|
| 사용자 인증 | 회원가입, 로그인, 로그아웃, 읽기 전용 체험 계정, 사용자별 데이터 접근 제어 |
| 환율 조회 및 데이터 수집 | Twelve Data 최신 시장 환율, Frankfurter 일별 환율, 기간별 추이 및 요약 통계, 원화·엔화 양방향 환산 |
| 투자 기록 및 손익 관리 | 매수·매도 이력 관리, 이동평균법 기반 평균 매수 환율, 실현·미실현손익 및 미실현 수익률 산출 |
| AI 경제 뉴스 분석 및 브리핑 | BOJ·BOK·Fed 공식 RSS 수집, Gemini 뉴스 요약·엔화 영향 분류, 일일 경제 브리핑 및 히스토리 |
| 환율 통계 분석 및 시각화 | 기술통계, 이동평균, 환율 변화율·연율화 변동성, 히스토그램·상자그림, 주요 경제 이벤트 전후 환율 비교 |

## 2. 기술 스택

| 구분 | 기술 |
|---|---|
| Backend | Python 3.13, Django 5.2 LTS, Django ORM |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript, Bootstrap, Chart.js |
| Data Collection | Requests, feedparser, BeautifulSoup4, PyMuPDF |
| Data Analysis | Pandas, NumPy, SciPy |
| Scheduler | APScheduler |
| AI | Gemini API (google-genai), Pydantic, FileLock |
| Testing | Django TestCase, SimpleTestCase, unittest.mock |
| Experimental Forecast | statsmodels, scikit-learn (예측 기능 비활성화) |

정확한 패키지 버전은 `requirements.txt`를 기준으로 합니다.

## 3. 서비스 구조

Django MVT 구조에 Service Layer를 추가하여 데이터 수집·전처리, 금융 계산, AI 분석 및 화면 렌더링의 책임을 분리했습니다. 환율·뉴스 스케줄러는 웹 서버와 별도 프로세스로 동작하며, 화면 조회 시에는 저장된 데이터를 활용합니다.

```mermaid
flowchart LR
    F[Frankfurter / Twelve Data] --> E[환율 수집 서비스]
    R[BOJ / BOK / Fed RSS] --> N[뉴스 수집 및 정규화]
    S[APScheduler] --> E
    S --> N
    E --> DB[(SQLite)]
    N --> DB
    DB --> A[AI 뉴스 분석 및 브리핑]
    A <--> G[Gemini API]
    A --> DB
    DB <--> P[투자 손익 계산]
    DB --> T[환율 통계 분석]
    DB --> V[Django 웹 서비스]
    P --> V
    T --> V
    V --> H[Template / JSON API / Chart.js]
```

## 4. 데이터 제공처 및 자동 수집

### 환율

| 제공처 | 활용 데이터 | 수집 정책 |
|---|---|---|
| [Frankfurter](https://frankfurter.dev/) | 일별 JPY/KRW 기준 환율 | 최초 과거 5년 수집 명령 제공, 매일 09:05 KST 최근 7일 갱신 |
| [Twelve Data](https://twelvedata.com/) | 최신 시장 환율 | 2분마다 수집 시도, API 키 필요 |

- 환율 단위는 **100 JPY당 KRW**로 통일합니다.
- 시장 환율 관측 시각과 DB 수집 시간을 구분하고 최신 관측 데이터를 조회합니다.
- 5분 이상 오래된 시장 환율은 STALE 상태로 표시합니다. 오래된 값이 곧 API 장애를 의미하지는 않습니다.
- 화면은 30초마다 DB를 조회하며 외부 API 수집 주기와 구분합니다.
- 1일 추이는 Twelve Data의 당일 관측값, 1주 및 1개월·3개월·6개월·1년·5년 추이는 Frankfurter 일별 기준 환율을 활용합니다.
- 서로 다른 제공처의 환율을 비교할 때 출처 및 관측 시점을 표시하며 공식 전일 종가 대비 등락과 구분합니다.

### 경제 뉴스

현재 **3개 공식 경제기관의 RSS 피드 5개**를 활성화하여 사용합니다.

| RSS 식별자 | 기관 | 데이터 | 수집 상태 |
|---|---|---|---|
| `BOJ` | Bank of Japan | [일본은행 영문 공지](https://www.boj.or.jp/en/rss/whatsnew.xml) | 활성 |
| `FED_MONETARY` | Federal Reserve | [통화정책 발표](https://www.federalreserve.gov/feeds/press_monetary.xml) | 활성 |
| `FED_SPEECHES` | Federal Reserve | [연준 관계자 연설](https://www.federalreserve.gov/feeds/speeches.xml) | 활성 |
| `BOK_MONETARY` | Bank of Korea | [통화정책 발표](https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690) | 활성 |
| `BOK_FOREIGN_EXCHANGE` | Bank of Korea | [금융외환시장](https://www.bok.or.kr/portal/bbs/B0000348/news.rss?menuNo=201109) | 활성 |
| `BLS_CPI`, `BLS_EMPLOYMENT` | Bureau of Labor Statistics | 물가·고용 | 비활성 |

수집 범위와 AI 원문 분석 허용 범위는 분리합니다. RSS 수집이 활성화되어 있어도 모든 원문을 AI로 분석하는 것은 아닙니다.

| 자동화 항목 | 정책 |
|---|---|
| 시장 환율 | 2분마다, 시작 시 즉시 수집 시도 |
| 일별 환율 | 매일 09:05 KST, 최근 7일 재수집 (시작 시에도 실행) |
| 경제 뉴스 | 30분마다, 최근 30일 범위 내 관련 뉴스 수집 |
| AI 일별 브리핑 | 매일 09:00 KST, 직전 24시간 기준, 뉴스 수집 → 분석 → 브리핑 |

뉴스 스케줄러를 오전 9시 이후 시작하면 당일 브리핑 작업을 즉시 실행하도록 설정합니다. 기존 브리핑 및 분석 완료 뉴스는 중복 생성·분석을 방지합니다.

## 5. 핵심 구현

### 5.1 환율 조회 및 데이터 수집

- 외부 API 응답 형식, 날짜, 환율 유효성 검증
- 일별 환율은 날짜 기준, 시장 환율은 제공처와 관측 시각 기준 Upsert
- 최신 관측 상태(FRESH, STALE, UNAVAILABLE) 구분
- Django ORM과 Chart.js 기반 기간별 조회 및 시각화
- Fetch API를 활용한 30초 주기 자동 갱신과 중복 요청·오류 처리
- 최신 저장 시장 환율을 기준으로 한 원화·엔화 양방향 환산 계산기 (수수료 및 은행별 환율 차이는 제외)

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

- **Extract:** 공식 RSS 요청, 응답 크기·타임아웃 제한, 제공처별 오류 처리
- **Transform:** 경제 키워드 필터링, HTML 및 추적용 URL 파라미터 제거, 날짜 정규화
- **Load:** 최근 30일 수집 범위 검사, URL Unique 제약과 `get_or_create()`를 통한 중복 방지
- 동일 URL 재수집 시 기존 AI 분석 결과 유지, 저장 단위 실패 격리
- 뉴스 출처·분석 상태·날짜 필터, 페이지네이션, 원문 링크 제공

### 5.4 Gemini 기반 뉴스 분석

```mermaid
flowchart LR
    A[저장된 뉴스] --> B{기관 및 원문 정책 검증}
    B -->|허용| C[HTML / PDF 본문 추출 및 정규화]
    B -->|제외| D[SKIPPED]
    C --> E[프롬프트 구성 및 AI 요청 예산 예약]
    E --> F[Gemini 구조화 응답]
    F --> G[Pydantic 검증]
    G --> H[(분석 결과 저장)]
```

- 미국 연준 통화정책 발표 및 허용된 연설을 분석합니다. BOJ·BOK는 별도의 원문 이용 정책 및 환경변수(`BOJ_AI_ENABLED`, `BOK_AI_ENABLED`)로 분석 범위를 제어합니다. 기본값은 false이며 수집 활성 여부와는 별개입니다.
- 공식 호스트·경로, 콘텐츠 형식 및 응답 크기를 검증하고 HTML 또는 PDF 본문을 추출합니다.
- 일반 기사 본문은 최대 35,000자, PDF 본문은 최대 80,000자, AI 전체 입력 길이는 최대 100,000자로 제한합니다.
- 한국어 제목, 요약, 주요 키워드, 경제 분야, 엔화 영향 및 판단 근거, 주요 이벤트 정보를 구조화하여 저장합니다.
- Pydantic으로 필수 필드, 타입 및 허용 분류를 검증합니다. 형식 검증이 경제적 정확성을 보장하는 것은 아닙니다.
- 한 실행당 최대 5건 분석, KST 날짜 기준 내부 요청 예산 12회(개별 뉴스 10회, 브리핑용 2회), 작업당 최대 2회 시도 예약을 적용합니다. 이는 실제 API 호출 횟수 또는 제공처 한도와 다른 내부 예산입니다.
- FileLock 및 DB의 원자적 예산 갱신, 중복 분석 방지와 실패 건 명시적 재시도를 적용합니다.

| 영향 분류 | 의미 |
|---|---|
| STRONG | 원화 대비 엔화 강세 요인 |
| WEAK | 원화 대비 엔화 약세 요인 |
| NEUTRAL | 상대적 영향이 중립적이라는 판단 |
| UNCERTAIN | 방향을 판단할 근거 부족 |

### 5.5 일일 AI 경제 브리핑

- 매일 09:00 KST에 종료되는 직전 24시간의 AI 분석 완료 뉴스를 종합합니다.
- 분석 완료 뉴스가 1건 이상이면 미완료 뉴스가 있더라도 브리핑을 생성합니다. 미반영 뉴스와 당시 분석 상태를 별도로 저장하고 상세 화면에 표시합니다.
- 날짜별 Unique 제약조건 및 저장 전 스냅샷 재검사를 사용합니다.
- 기존 브리핑은 중복 생성하지 않으며, 명시적으로 재생성한 경우만 갱신합니다. 실패 시 기존 브리핑을 보존합니다.
- 오늘의 브리핑, 최근 브리핑, 날짜별 히스토리 및 상세 결과를 제공하며 화면 조회 시 AI API를 호출하지 않습니다.
- 영향별 집계는 뉴스 분류 건수이며 환율 상승·하락 확률을 의미하지 않습니다.

### 5.6 환율 통계 분석 및 시각화

Frankfurter 일별 기준 환율을 기반으로 선택 기간의 분석 결과를 제공하며, 금융 계산에는 Decimal, 통계 계산에는 float64를 사용합니다.

| 분석 | 구현 기준 |
|---|---|
| 데이터 품질 | 날짜 정렬, 중복 및 비정상 데이터 검증, 미관측 날짜 확인 |
| 기술통계 | 평균·중앙값·최저·최고, 표본분산·표준편차, 사분위수 등 |
| 이동평균 | 5·20·60개 실제 관측값 기반 단순이동평균 |
| 환율 변화율 | 직전 관측값 대비 단순·로그 수익률 및 기간 누적 변화율 |
| 변동성 | 로그 수익률 표본표준편차, 20·60개 이동 변동성, 연속 일별 관측 기준 sqrt(365) 연율화 |
| 분포 및 이상치 | 히스토그램과 Tukey 1.5 IQR 상자그림, 이상치 후보 표시 |
| 경제 이벤트 | AI 분석 완료 주요 뉴스의 이벤트 날짜 전후 관측 환율 및 변화율 비교 |

- 이동 계산에는 선행 관측값을 활용하지만 선택 기간 기술통계에는 포함하지 않습니다.
- 날짜 간격이 불연속인 로그 수익률은 일별 이동 변동성 계산에서 제외하며, 불규칙한 기간 수익률은 임의로 연율화하지 않습니다.
- 주요 경제 이벤트 전후 최대 7일 이내 관측 환율을 연결하며, 환율과 뉴스 사이의 인과관계를 단정하지 않습니다.
- ACF(자기상관) 계산은 내부 통계 서비스에 포함되어 있습니다.
- 통계 분석은 과거 데이터의 해석을 위한 것으로 미래 환율을 예측하는 기능이 아닙니다.

## 6. 트러블슈팅 및 개선 사례

### 미분석 뉴스로 인한 일일 AI 브리핑 생성 중단

- **문제:** 분석 미완료 뉴스가 존재하면 분석 완료 뉴스가 있어도 전체 브리핑 생성이 중단됨.
- **원인:** 분석 기간의 모든 대상 뉴스에 대한 분석 완료를 요구하는 생성 조건.
- **해결:** 분석 완료 뉴스가 1건 이상이면 생성하도록 변경하고, 미반영 뉴스와 분석 상태를 별도로 저장·조회하도록 개선. 추가 분석 후 기존 브리핑을 갱신할 수 있는 재생성 기능을 구현.
- **결과:** 완료 뉴스 2건, 미완료 뉴스 1건의 동일 조건에서도 브리핑 생성 및 미반영 뉴스 조회 가능.

### 일본은행(BOJ) 보고서 PDF 본문 추출 오류

- **문제:** 단칸(Tankan) 보고서의 추출 본문이 369,974자로 증가하여 기존 일반 기사 길이 제한(35,000자)을 초과하고 `AIArticlePolicyError`가 발생.
- **원인:** 시각적 배치 기준 텍스트 정렬(`sort=True`) 및 표·공백이 많은 PDF의 특성, 정규화 부족.
- **해결:** `sort=False`로 변경, `normalize_pdf_text()`로 불필요한 공백·줄바꿈 정규화, 표 처리 및 PDF 전용 길이 제한(80,000자) 적용.
- **결과:** 일반 기사에 대한 35,000자 제한을 유지하면서 PDF 입력 전처리 및 별도 길이 정책을 적용하도록 개선.

## 7. 데이터베이스 설계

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
    AI_REQUEST_BUDGET {
        integer id PK
        date day UK
        integer reserved_attempts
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
| DailyBriefing | 날짜별 브리핑, 기간 및 영향별 집계, News와 M:N 관계 |
| AIRequestBudget | KST 날짜별 내부 AI 요청 예약량, 날짜 Unique |

뉴스 분석 상태: `PENDING`, `COMPLETED`, `FAILED`, `SKIPPED`. 엔화 영향 분류: `STRONG`, `WEAK`, `NEUTRAL`, `UNCERTAIN`. 분석 이전 `UNCERTAIN`은 초기값이며 실제 AI 판단으로 집계하지 않습니다.

## 8. 프로젝트 구조

```text
JPY-Insight/
├── accounts/      # 사용자 인증 및 체험 계정
├── dashboard/     # 통합 대시보드
├── exchange/      # 환율 수집·조회·자동화
├── portfolio/     # 투자 거래 및 금융 계산
├── news/          # RSS 수집·HTML/PDF 처리·AI 분석·브리핑
├── analytics/     # 환율 통계 분석
├── forecast/      # ARIMA 예측 실험 및 테스트 (웹 기능 비활성화)
├── alerts/        # 목표 환율 알림 확장용 (미제공)
├── config/        # Django 설정 및 URL
├── templates/     # 화면 템플릿
├── static/        # CSS, JavaScript, 이미지
├── scripts/       # 분석 환경 및 예측 검증 스크립트
├── .env.example
├── manage.py
├── requirements.txt
└── README.md
```

## 9. 설치 및 실행 (Windows PowerShell)

저장소를 내려받아 `manage.py`가 있는 프로젝트 루트에서 실행합니다.

### 9.1 가상환경 및 의존성

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

### 9.2 환경변수

```powershell
Copy-Item .env.example .env
```

`.env.example`의 변수명을 유지한 채 `.env`에 실제 설정값을 입력합니다. `DJANGO_SECRET_KEY`는 필수이며 `DJANGO_DEBUG=True`는 로컬 개발에서만 사용합니다. Twelve Data API 키는 시장 환율 수집에 필요합니다. AI 분석에는 `GEMINI_API_KEY`, `GEMINI_MODEL`을 설정합니다. 실제 테스트 모델은 `gemini-3.1-flash-lite`였으며 사용 가능한 모델은 계정과 제공처 정책에 따라 확인합니다. Frankfurter 및 현재 활성 RSS는 별도 API 키 없이 접근합니다. BOJ/BOK의 AI 원문 분석은 기본 비활성화이며 원문 이용 정책을 확인한 경우에만 해당 환경변수를 설정합니다. 이메일 설정은 현재 서비스 범위에서 사용하지 않습니다.

개발용 Django 비밀키 생성:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

실제 비밀키 및 API 키는 GitHub에 올리지 않습니다.

### 9.3 DB 초기화 및 체험 계정

```powershell
python manage.py migrate
python manage.py check
python manage.py create_demo_user
```

관리자 페이지가 필요한 경우:

```powershell
python manage.py createsuperuser
```

### 9.4 최초 데이터 수집

```powershell
python manage.py collect_daily_rates --years 5
python manage.py collect_market_rate
python manage.py collect_news
```

외부 API 호출은 네트워크 상태 및 제공자의 이용 한도에 영향을 받습니다. 과거 환율 수집은 기본 5년 또는 `--years 1` 등으로 기간을 지정할 수 있습니다.

### 9.5 프로젝트 실행

VS Code에서 터미널 3개를 열고 각각 가상환경을 활성화한 뒤 실행합니다.

| 터미널 | 명령어 | 역할 |
|---|---|---|
| 1 | `python manage.py runserver` | Django 웹 서버 |
| 2 | `python manage.py run_exchange_scheduler` | 환율 자동 수집 |
| 3 | `python manage.py run_news_scheduler` | 뉴스 자동 수집 및 AI 브리핑 |

브라우저 접속: <http://127.0.0.1:8000/>

관리자 페이지: <http://127.0.0.1:8000/admin/>

각 프로세스는 Ctrl+C로 종료합니다. Windows/Python 3.13 환경에서 뉴스 스케줄러의 종료 지연이 관찰되었으며, 개선은 보류 중입니다. PC 종료 또는 절전 상태에서는 자동 수집이 중단됩니다.

## 10. 수동 실행 명령어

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

# 개별 AI 분석 (실제 API 호출 가능)
python manage.py analyze_news --limit 1

# 지정한 브리핑 기간 뉴스 분석
python manage.py analyze_news --date 2026-12-16 --limit 5

# 최신 종료 기간의 브리핑 생성
python manage.py generate_briefing

# 지정 날짜의 브리핑 생성
python manage.py generate_briefing --date 2026-12-16

# 기존 브리핑을 최신 분석 완료 뉴스로 재생성
python manage.py generate_briefing --date 2026-12-16 --regenerate
```

실패 뉴스 재분석은 `analyze_news --retry-failed` 옵션으로 명시적으로 실행합니다. 날짜 지정은 종료된 분석 기간에 한하며 개별 분석의 최근 30일 제한 및 일별 예산을 적용합니다. AI 명령은 실제 외부 호출을 발생시킬 수 있습니다.

뉴스 명령어는 미등록·비활성 제공처 입력, RSS 실패 및 부분 DB 저장 실패 시 오류 종료합니다. 정상적으로 저장된 데이터는 유지됩니다.

## 11. 주요 URL 및 내부 API

| Method | URL | 설명 |
|---|---|---|
| GET | `/` | 통합 대시보드 |
| GET | `/exchange/` | 환율 조회 및 환산 계산기 |
| GET | `/exchange/api/short-history/?period=1d` | 1일·1주 환율 추이 |
| GET | `/portfolio/` | 투자 거래 목록 |
| GET | `/news/` | 오늘의 브리핑, 뉴스 목록, source/status/page 필터 |
| GET | `/news/briefings/` | 브리핑 히스토리, 페이지당 10건 |
| GET | `/news/briefings/2026-12-16/` | 날짜별 브리핑 상세 |
| GET/POST | `/portfolio/create/` | 거래 등록 |
| GET/POST | `/portfolio/<id>/edit/` | 거래 수정 |
| GET/POST | `/portfolio/<id>/delete/` | 삭제 확인 및 POST 삭제 |
| GET | `/exchange/api/latest/` | 최신 환율 및 등락·관측 정보 |
| GET | `/exchange/api/history/?period=1m` | 기간별 일별 환율 및 통계 |
| GET | `/portfolio/api/summary/` | 사용자 투자 요약 및 화면 갱신 데이터 |
| GET | `/analytics/` | 통계 분석 페이지 |
| GET | `/analytics/api/overview/?period=1y` | 통합 기술통계·시계열·분포·ACF·이벤트 JSON |
| GET | `/admin/` | 관리자 페이지 (권한 필요) |

사용자용 페이지와 내부 API는 인증이 필요합니다. 뉴스와 환율은 공통 데이터이며 투자 기록은 로그인 사용자별로 분리합니다.

## 12. 개발 과정의 실제 검증 기록

아래는 개발 중 기록한 당시 실행 결과이며, 현재 데이터 건수나 평균 성능을 의미하지 않습니다.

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

감소율은 정책에 따른 처리량 감소 지표이며 뉴스 선별 정확도나 AI 분석 정확도를 의미하지 않습니다. 당시 3개 피드 구성에서 수행한 검증이며, 현재 5개 피드 구성의 최신 집계와 구분합니다.

### AI 분석 및 브리핑 실제 실행 (2026-12-16 KST)

| 항목 | 개별 분석 | 일별 브리핑 |
|---|---:|---:|
| 모델 | gemini-3.1-flash-lite | gemini-3.1-flash-lite |
| 입력 토큰 | 3,118 | 1,474 |
| 출력 토큰 | 452 | 321 |
| 전체 토큰 | 3,570 | 1,795 |
| API 응답 시간 | 3.22초 | 2.09초 |
| JSON 검증 | 성공 | 성공 |

두 호출의 응답 시간 합계 5.31초, 토큰 합계 5,365개. 단일 실행 로그이며 평균 성능이나 전체 파이프라인 지연을 의미하지 않습니다.

- `analyze_news --limit 1`: news ID 6 분석 완료, 실패 0건.
- `generate_briefing`: 2026-12-16 브리핑 ID 1 생성. 분석 기간 12월 15일 09:00 ~ 12월 16일 09:00 KST.
- 저장된 분석 뉴스 1건, 강세 0 / 약세 0 / 중립 1 / 불확실 0, 미완료 0건.
- 수동 `run_daily_ai_job()` 재실행: RSS 3개 성공, 72건 수신, 7건 중복, DB 오류 0, `ALREADY_EXISTS`, 추가 AI 호출 0건.
- 실제 대시보드의 최근 뉴스 5건에서 카테고리별 이미지 및 기본 이미지 표시 확인.
- AI 내용의 원문 대조 및 예약 실행은 별도 검증이 필요한 항목입니다.

## 13. 자동화 테스트

개발 중 작성한 Django 앱 테스트를 최종 서비스 제공 범위와 예측 실험 범위로 분리하여 관리합니다.

| 범위 | 테스트 수 |
|---|---:|
| 최종 서비스 활성 기능 (accounts, dashboard, exchange, portfolio, news, analytics) | 641 |
| ARIMA 예측 관련 테스트 (forecast) | 214 |
| 전체 개발 과정의 Django 앱 테스트 | 855 |

위 숫자는 개발 과정에서 집계한 테스트 수입니다. 수동 검증 스크립트는 포함하지 않으며, 최종 서비스 범위의 테스트와 비활성화된 예측 실험의 테스트를 구분합니다. 최신 테스트 실행 결과는 다음 명령으로 확인할 수 있습니다.

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run

# 최종 서비스 기능 테스트
python manage.py test accounts dashboard exchange portfolio news analytics -v 2

# 예측 실험 테스트 (웹 기능 활성화와 별개)
python manage.py test forecast -v 2
```

외부 RSS 및 AI 요청을 Mock으로 대체한 테스트는 실제 제공처의 요청량을 소모하지 않습니다. Django 테스트 DB와 실제 개발 DB를 분리하고, 화면 및 반응형 UI는 별도의 수동 검증으로 확인합니다.

## 14. 회고 및 향후 개선 방향

- **AI 분석 범위:** API 요청량과 뉴스 원문 이용 정책을 고려해 분석 대상을 선정합니다. 향후 분석 우선순위를 세분화하고 예산 사용을 개선할 예정입니다.
- **경제 이벤트 분석:** 주요 경제 지표를 추가 수집하고 통계적 분석 기법을 확대할 예정입니다.
- **운영 환경:** 로컬 환경에서 개발했으며 클라우드 배포, 모니터링 및 장기 운영 안정성 검증은 후속 개선 사항입니다.
- **예측:** ARIMA 모델 학습·평가 및 백테스트 관련 코드와 테스트를 보존하되 현재 웹 서비스에는 제공하지 않습니다.

## 15. 유지보수 및 주의 사항

- 실제 API 키 및 비밀키, 로컬 DB, 가상환경은 저장소에 포함하지 않습니다.
- SQLite는 동시 쓰기에 제한이 있으므로 외부 요청 중 DB 트랜잭션을 유지하지 않도록 하고 동일 스케줄러를 여러 개 실행하지 않습니다.
- 외부 데이터 수집 및 AI 원문 분석은 각 제공처의 이용 조건과 API 제공자의 데이터 처리 정책 범위에서 수행해야 합니다. 코드의 정책 검증만으로 이용 허가가 보장되는 것은 아닙니다.
- PC 종료 또는 절전 상태에서는 자동 수집이 중단됩니다. 스케줄러 시작 시 당일 브리핑 실행을 지원하지만 모든 과거 누락 작업의 자동 복구를 보장하지 않습니다.
- 환율은 제공자의 관측·기준 환율로 실제 은행 환전 가격과 다를 수 있습니다. AI 분석과 통계 결과는 참고용이며 향후 환율이나 투자 수익을 보장하지 않습니다.
