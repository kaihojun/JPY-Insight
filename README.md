# JPY Insight

**엔화 환율 모니터링 · 투자 관리 · AI 경제 뉴스 분석 · 데이터 분석 플랫폼**

JPY Insight는 일본 엔화(JPY)와 한국 원화(KRW)의 환율 데이터를 수집하고, 개인 투자 기록과 경제기관 발표 자료를 함께 조회할 수 있도록 설계한 Django 기반 웹 프로젝트입니다. 환율 모니터링과 투자 손익 계산을 기반으로 AI 경제 뉴스 분석, 통계 분석 및 시계열 예측 기능까지 확장하는 것을 목표로 합니다.

> 개발 상태: DAY 08 — AI 뉴스 분석 및 환율 통계 분석 구현. 사용자 로컬 환경에서 누적 468개 테스트 OK 및 통계 화면 출력 확인. Git 반영과 일부 실제 데이터 검증은 확인 대기입니다. ARIMA 예측은 개발 예정입니다. 로컬 실행을 대상으로 하며 실제 서비스 배포는 범위에 포함하지 않습니다.

## 1. 주요 기능

| 기능 | 상세 내용 | 상태 |
|---|---|---|
| 회원 관리 | 회원가입, 로그인, 로그아웃, 읽기 전용 체험 계정, 사용자별 데이터 접근 제어 | 구현 |
| 환율 수집 | Frankfurter 일별 환율, Twelve Data 시장 환율, 자동 수집 및 DB 저장 | 구현 |
| 환율 대시보드 | 현재 환율, 직전 일별 환율 대비 등락, 기간별 그래프 및 요약 통계 | 구현 |
| 투자 관리 | 매수·매도 등록·조회·수정·삭제, 이동평균 매입단가, 실현·미실현손익 및 수익률 | 구현 |
| 경제 뉴스 | 공식 RSS 수집, 키워드 필터링, 정규화, 중복 방지, 자동 수집, 목록·원문 링크 | 구현 |
| AI 경제 분석 | 한국어 제목·요약, 엔화 영향 및 판단 근거, 키워드, 일별 브리핑·히스토리 | 구현 |
| 통계 분석 | 기술통계, MA5/20/60, 수익률·변동성, 히스토그램·상자그림, ACF, 뉴스 기반 경제 이벤트 | 구현 |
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
| HTTP / RSS | Requests, feedparser, BeautifulSoup4 |
| Scheduling | APScheduler 3.x |
| Environment | venv, python-dotenv |
| Testing | Django TestCase, SimpleTestCase, unittest.mock |
| AI | Gemini API, google-genai, Pydantic |
| AI 동시 실행 관리 | FileLock, SQLite 요청 예산 |
| 뉴스 이미지 | WebP 정적 이미지, Django Custom Template Filter |
| Statistics | NumPy, Pandas, SciPy |
| Forecasting / ML (예정) | statsmodels, scikit-learn (필요 시) |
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
    V --> AN[Analytics Overview Service]
    DB --> AN
    AN --> H
    SV <--> DB
    V --> H[Django Template / JSON API]
    H --> U
    NS --> AJ[Daily AI Job]
    AJ --> NV
    AJ --> AS[Article Policy and Analysis Service]
    DB --> AS
    AS <--> AI[Gemini API]
    AS --> DB
    AS --> BS[Briefing Service]
    BS <--> AI
    BS --> DB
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
| AI 일별 브리핑 | 매일 09:00 KST, 이전 24시간 기준, 뉴스 수집 → 분석 → 브리핑 |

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

### 5.4 AI 개별 뉴스 분석

```mermaid
flowchart LR
    A[Stored News] --> B{Source and URL Policy}
    B -->|Eligible| C[Official Article Extraction]
    B -->|Excluded| D[SKIPPED]
    C --> E[Prompt and Budget Reservation]
    E --> F[Gemini Structured Response]
    F --> G[Pydantic Validation]
    G --> H[Atomic News Update]
    H --> I[(SQLite)]
```

- 현재 AI 원문 처리 범위는 정책 검사를 통과한 미국 연준 통화정책 발표 및 개별 허용 연설로 제한합니다. BOJ는 메타데이터 중심으로 취급하며 BOK/BLS는 비활성 상태입니다. 코드의 URL 검사나 원문 권리 표시 검사는 이용 허가 자체를 보장하지 않습니다.
- `article_client.py`는 HTTPS 공식 호스트, 허용 경로, 응답 크기 및 콘텐츠 형식을 검증하고 본문을 추출합니다. 자동 Redirect를 허용하지 않습니다.
- `prompts.py`는 한국어 제목·요약, 경제 분야, 키워드, 원화 대비 엔화 영향, 판단 근거, 주요 이벤트 여부 및 날짜를 구조화합니다. 원문에 없는 사실을 임의로 추론하지 않도록 지시합니다.
- `ai_schemas.py`는 Pydantic으로 필수 필드, 타입, 허용 분류 및 길이를 검증합니다. 응답 형식 검증이 경제적 정확성을 보장하는 것은 아닙니다.
- `ai_client.py`는 Gemini SDK 호출, JSON 검증, 타임아웃, 제한된 일시적 오류 재시도 및 요청 결과 로깅을 담당합니다.
- `analysis_services.py`는 최근 7일 내 대상 또는 지정된 브리핑 기간의 대상을 조회하고 한 실행당 최대 5건을 분석합니다. 완료된 뉴스는 반복 분석하지 않으며 실패 건은 명시적 재시도 옵션을 사용합니다.
- API 예산은 KST 날짜 기준 내부 예약량 최대 12회이며, 개별 뉴스에 최대 10회를 배정하고 브리핑용 2회를 남깁니다. 작업당 최대 시도 횟수 2회를 사전 예약합니다. 실제 API 호출 수나 제공처의 무료 한도와 동일한 수치가 아닙니다.
- 공유 FileLock과 DB의 원자적 예산 증가를 이용해 로컬 실행 간 충돌과 예산 초과를 완화합니다.

| 영향 분류 | 의미 |
|---|---|
| STRONG | 원화 대비 엔화 강세 요인 |
| WEAK | 원화 대비 엔화 약세 요인 |
| NEUTRAL | 상대적 영향이 중립적이라는 판단 |
| UNCERTAIN | 상대적 방향을 판단할 근거 부족 |

### 5.5 일별 AI 브리핑 및 사용자 화면

- 매일 09:00 KST에 종료되는 직전 24시간의 뉴스 중 분석 가능한 자료를 종합합니다. 기간은 시작 포함, 종료 제외입니다.
- 분석 완료 뉴스가 한 건 이상이면 미완료 자료가 있더라도 브리핑을 생성합니다. 생성 시점의 미반영 뉴스 목록과 상태(미완료/제외)를 저장하여 상세 화면에 표시합니다. 완료 뉴스가 없고 미완료 뉴스만 있으면 `INCOMPLETE_NEWS`, 분석 대상이 없으면 `NO_NEWS`로 종료합니다. 자동 수집 실패 및 DB 오류에 대한 기존 보호 조건은 유지합니다.
- 날짜별 Unique 제약조건, 저장 전 스냅샷 재검사, 트랜잭션 및 News M:N 관계를 사용합니다. 기존 날짜에 대해 `ALREADY_EXISTS`를 반환하며 불필요한 재생성을 방지합니다. `--regenerate` 옵션을 명시한 경우만 갱신하고, 재생성 실패 시 기존 브리핑을 보존합니다.
- 오늘의 브리핑과 가장 최근 생성 브리핑을 분리하여 과거 브리핑이 오늘 자료로 표시되지 않도록 합니다. 오전 9시 이전에는 당일 브리핑이 아직 없을 수 있습니다.
- 뉴스 페이지, 대시보드, 날짜별 히스토리 및 상세 화면은 저장된 결과를 조회합니다. 화면 조회 시 Gemini를 호출하지 않습니다.
- 8종의 640×360 WebP 분류별 대표 이미지를 정적 파일로 제공합니다. 분석 완료 및 허용된 뉴스에 해당 분류 이미지를 적용하고, 나머지는 기본 이미지를 사용합니다. 실제 현장 사진이 아닙니다. Template Filter와 공통 HTML 컴포넌트로 재사용하며 기존 환율 JavaScript는 유지합니다.
- 통계는 저장된 분석 결과의 분류별 건수이며 환율 상승·하락 확률이 아닙니다.

### 5.6 스케줄러와 데이터 일관성

환율과 뉴스 스케줄러는 별도 프로세스에서 실행합니다. 각 스케줄러는 APScheduler `BlockingScheduler`, 단일 작업 스레드, `max_instances=1`, `coalesce=True`를 사용합니다. RSS 작업은 5분, 일별 AI 작업은 1시간의 실행 지연 허용 시간을 설정하고 실행 전후 DB 연결을 정리합니다. `max_instances`는 프로세스 내부 제한이므로 동일 스케줄러를 여러 개 실행하지 않습니다.

### 5.7 환율 통계 분석 (DAY 08)

기존 `DailyExchangeRate`의 Frankfurter 기준 환율을 읽기 전용으로 조회하며, 한국 시간 기준 전일까지의 데이터를 사용합니다. 1m/3m/6m/1y/5y 기간을 지원하고 기본 기간은 1y입니다. 기존 `get_chart_period()`를 재사용하여 달력 기준 기간 계산을 통일합니다. 포트폴리오의 금융 계산은 Decimal을 유지하며 통계 연산에만 float64를 사용합니다.

| 분석 | 구현 기준 |
|---|---|
| 데이터 품질 | 날짜 오름차순, 중복 날짜 오류, 비정상 날짜·환율 제외 및 집계, 미관측 날짜 보고, 보간하지 않음 |
| 기술통계 | 평균·중앙값·최소·최대·범위, 표본분산 및 표준편차(ddof=1), 선형 사분위수·IQR, 보정 왜도와 초과첨도 |
| 이동평균 | 최근 5/20/60개 실제 저장 관측값의 단순 평균, 선행 최대 59개 |
| 수익률 | 직전 관측값 대비 단순·로그 수익률(%), 기간 최초 환율 기준 누적 변화율 |
| 변동성 | 로그 수익률 표본표준편차, 20/60개 이동 변동성, sqrt(252) 연율화 가정, 선행 최대 60개 |
| 분포 | Sturges 방식 히스토그램(최대 30구간), Tukey 1.5 IQR 상자그림 및 이상치 후보 보존 |
| 자기상관 | NumPy 내적 기반 ACF, 환율 수준 및 기간 내부 로그 수익률, 최대 Lag 30 |
| 경제 이벤트 | AI 분석 완료 및 허용된 주요 뉴스의 event_date 기반 전후 관측 환율 연결 |

선행 관측값(Warm-up)은 이동 계산에만 포함하고 선택 기간의 기술통계, 누적 변화율, 기간 수익률 요약과 분포·ACF에는 포함하지 않습니다. 첫 관측일의 단순/로그 수익률은 선행 관측값을 사용할 수 있습니다. 계산 불가 값은 JSON null로 변환합니다.

경제 이벤트는 뉴스 기반이며 환율 급등락을 자동 탐지하는 기능이 아닙니다. 실제 이벤트 날짜를 변경하지 않고 선택 기간 내부의 직전·당일·직후 관측값을 비교합니다. 전후 각각 최대 7일 이내만 연결하고, 관측값이 없다면 null로 표시합니다. 이분 탐색을 사용하여 날짜 검색 부분을 이벤트당 O(log N)으로 처리합니다. 저장된 AI 요약과 HTTP(S) 원문 링크를 제공하며 뉴스와 환율 변화의 인과관계를 주장하지 않습니다.

`GET /analytics/api/overview/?period=1y`는 통합 Service에서 선택 기간과 선행 데이터를 한 번씩 조회하고 공유합니다. 뉴스 조회를 포함한 Service 목표는 3개 조회 쿼리이며, 인증 쿼리는 별도입니다. API는 인증, GET 제한, 캐시 방지, 오류 응답 및 유한 JSON 값 변환을 적용합니다. 실제 쿼리 수는 로컬 검증 결과에 따릅니다.

`/analytics/`는 기술통계 카드, 환율·이동평균, 관측일별 수익률, 누적 변화율, 이동 변동성, 히스토그램, SVG 상자그림, 환율 및 로그 수익률 ACF, 이벤트 상세 및 품질 보고서를 제공합니다. Chart.js를 재사용하며 로그 수익률 계열은 초기 숨김 상태로 범례 클릭 시 표시할 수 있습니다. 기간 변경 시 이전 요청을 취소하고 기존 차트 객체를 정리합니다. 신규 CSS는 `.an-page` 범위에 적용합니다.

**제약:** 1년 조회 화면에는 366개 달력일 데이터가 표시되었습니다. 주말 값의 실제 관측 여부·반복 또는 공급자 집계 특성은 확인 대기입니다. 현재 sqrt(252)는 명시된 가정이며 DAY 09에서 관측 주기와 함께 재검토합니다. ACF만으로 정상성 또는 예측 가능성을 확정하지 않습니다. 과거 뉴스 수집 범위가 제한되어 전체 5년의 이벤트를 포괄하지 않습니다.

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
├── news/                     # 경제 뉴스 ETL, AI 분석 및 조회
│   ├── management/commands/
│   │   ├── collect_news.py
│   │   ├── analyze_news.py
│   │   ├── generate_briefing.py
│   │   └── run_news_scheduler.py
│   ├── clients.py
│   ├── constants.py
│   ├── exceptions.py
│   ├── filters.py
│   ├── normalizers.py
│   ├── models.py
│   ├── services.py
│   ├── scheduler.py
│   ├── ai_schemas.py
│   ├── prompts.py
│   ├── ai_client.py
│   ├── ai_budget.py
│   ├── article_client.py
│   ├── analysis_services.py
│   ├── briefing_services.py
│   ├── briefing_queries.py
│   ├── briefing_views.py
│   ├── templatetags/news_thumbnail.py
│   ├── views.py
│   └── test_*.py
├── analytics/                # 환율 통계 분석 (예측 예정)
│   ├── constants.py
│   ├── exceptions.py
│   ├── data_loader.py
│   ├── preprocessing.py
│   ├── descriptive.py
│   ├── moving_average.py
│   ├── returns.py
│   ├── volatility.py
│   ├── distribution.py
│   ├── autocorrelation.py
│   ├── events.py
│   ├── services.py
│   ├── views.py
│   ├── urls.py
│   └── test_*.py
├── alerts/                   # 목표 환율 알림 (예정)
├── config/                   # Django 설정 및 URL
├── templates/
│   ├── accounts/
│   ├── dashboard/
│   ├── portfolio/
│   ├── news/
│   │   ├── index.html
│   │   ├── recent.html
│   │   ├── briefing.html
│   │   ├── briefing_stats.html
│   │   ├── briefing_history.html
│   │   ├── briefing_detail.html
│   │   └── thumbnail.html
│   ├── analytics/index.html
│   └── base.html
├── static/
│   ├── css/style.css
│   ├── js/dashboard.js
│   ├── js/analytics.js
│   └── images/news/          # WebP 8종
├── scripts/check_analytics_environment.py  # 분석 환경 검증용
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

`.env.example`의 변수명을 유지한 채 `.env`에 실제 설정값을 입력합니다. `DJANGO_SECRET_KEY`는 필수이며 `DJANGO_DEBUG=True`는 로컬 개발에서만 사용합니다. Twelve Data API 키는 시장 환율 수집에 필요합니다. AI 분석에는 `GEMINI_API_KEY`, `GEMINI_MODEL`을 설정합니다. 실제 테스트 모델은 `gemini-3.1-flash-lite`였으며 사용 가능한 모델은 계정과 제공처 정책에 따라 확인합니다. 이메일 설정은 알림 구현 단계에서 사용합니다. Frankfurter 및 현재 활성 RSS는 별도 API 키 없이 접근합니다.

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
| 3 | `python manage.py run_news_scheduler` | 뉴스 자동 수집 및 AI 브리핑 |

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

실패 뉴스 재분석은 `analyze_news --retry-failed` 옵션으로 명시적으로 실행합니다. 날짜 지정은 종료된 분석 기간에 한하며 개별 분석의 최근 7일 제한 및 일별 예산을 적용합니다. AI 명령은 실제 외부 호출을 발생시킬 수 있습니다.

뉴스 명령어는 미등록·비활성 제공처 입력, RSS 실패 및 부분 DB 저장 실패 시 오류 종료합니다. 정상적으로 저장된 데이터는 유지됩니다.

## 10. 주요 URL 및 내부 API

| Method | URL | 설명 |
|---|---|---|
| GET | `/` | 통합 대시보드 |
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
- AI 내용의 원문 대조 검증, 실제 오전 9시 예약 실행, 히스토리·상세·모바일 최종 검증은 별도로 필요합니다.

### 환율 통계 분석 화면 검증 (2026-12-16 KST)

사용자가 제공한 1년 조회 화면의 값입니다. 실제 DB 원본 및 제공자 데이터의 독립 검증은 수행하지 않았습니다.

| 항목 | 화면 표시 값 |
|---|---:|
| 조회 기간 | 2025-12-15 ~ 2026-12-15 |
| 유효 관측값 | 366 |
| 평균 환율 | 905.9402원 |
| 중앙값 | 927원 |
| 최저 / 최고 | 819.06원 / 963.3원 |
| 기간 변화율 | -13.1264% |
| 표본표준편차 | 42.0255원 |
| 표본분산 | 1,766.1429원² |
| Q1 / Q3 | 865.4325원 / 940.9125원 |
| IQR | 75.48원 |
| 왜도 / 초과첨도 | -0.6141 / -1.1181 |
| 기간 내부 로그 수익률 표준편차 | 0.3085% |
| 연율화 변동성 (252 가정) | 4.8976% |
| IQR 이상치 후보 | 0건 |
| 이벤트 뉴스 / 전후 비교 가능 | 2건 / 2건 |
| 유효 선행 관측값 | 60건 |

8개 분석 그래프, 이벤트 AI 요약과 전후 환율, 품질 보고서 출력이 화면에서 확인되었습니다. 실제 뉴스 요약의 원문 정확성, 모든 기간의 수치 일관성 검사 PASS 출력, 주말 데이터 특성 및 버튼·모바일 동작은 별도 확인 대상으로 남겨 둡니다.

## 12. 자동화 테스트

| 범위 | 테스트 수 | 확인 상태 |
|---|---:|---|
| DAY 02 | 21 | 통과 확인 |
| DAY 03 | 65 | 통과 확인 |
| DAY 04 | 96 | 통과 확인 |
| DAY 05 | 142 | 141 통과, 1 Skip |
| DAY 06 누적 | 221 | 이후 STEP 09 전체 회귀에 포함 |
| DAY 07 STEP 09 누적 | 330 | 사용자 실행 결과 OK |
| STEP 10 브리핑 View | 14 | 최종 실행 결과 확인 대기 |
| STEP 11 AI 통합 | 1 | 최종 실행 결과 확인 대기 |
| STEP 10-1 썸네일 | 6 | 6/6 통과 (0.010초) |
| DAY 07 기준 | 351 | 당시 직접 결과 미확인, DAY 08 이후 전체 회귀에 포함 |
| DAY 08 STEP 03 | +13 / 364 | 사용자 OK 확인 |
| STEP 04 | +13 / 377 | 사용자 OK 확인 |
| STEP 05 | +16 / 393 | 사용자 OK 확인 |
| STEP 06 | +20 / 413 | 사용자 OK 확인 |
| STEP 07 | +20 / 433 | 사용자 OK 확인 |
| STEP 08 | +15 / 448 | 단독 누적 결과 미확인, 이후 464 회귀에 포함 |
| STEP 09 | +16 / 464 | 사용자 OK 확인 |
| STEP 10 | +4 / 468 | 사용자 OK 확인 |
| STEP 11 최종 | 468 | 사용자 OK 확인 (별도 skip 수 미확인) |

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test news.test_news_thumbnail -v 2
python manage.py test analytics -v 2
python manage.py test news.test_briefing_views news.test_ai_integration -v 2
python manage.py test -v 2
```

외부 RSS와 AI 요청을 Mock으로 대체한 테스트는 실제 제공처의 요청량을 소모하지 않습니다. Django 테스트 DB와 실제 개발 DB를 분리합니다. 브라우저의 JavaScript 동작과 반응형 UI는 별도 수동 검증이 필요합니다.

## 13. 개발 로드맵

| Day | 내용 | 상태 |
|---|---|---|
| 01 | 개발 환경 구축 | 완료 |
| 02 | DB 설계 및 사용자 인증 | 완료 |
| 03 | 환율 API 연동 및 자동 수집 | 완료 |
| 04 | 환율 시각화 및 대시보드 | 완료 |
| 05 | 투자 기록 및 수익률 계산 | 완료 |
| 06 | 경제 뉴스 자동 수집 및 조회 | 완료 · f86f2e0 |
| 07 | Gemini 뉴스 분석, 일별 브리핑 및 썸네일 | 구현 · DAY 08 전체 회귀에 포함 |
| 08 | 환율 통계 분석 및 경제 이벤트 연동 | 구현 · 468개 OK, Git 반영 확인 대기 |
| 09 | ARIMA 환율 예측 | 예정 |
| 10 | 예측 모델 평가 및 개선 | 예정 |
| 11 | 목표 환율 알림 | 선택 기능 · 예정 |
| 12 | UI/UX 개선 | 예정 |
| 13 | 통합 테스트 및 리팩토링, 09:00 이후 스케줄러 시작 시 당일 미생성 브리핑 복구 | 예정 |
| 14 | 최종 포트폴리오 및 문서 정리 | 예정 |

## 14. 유지보수 및 보안

- 의존성 추가 또는 버전 변경 후 실행:

```powershell
python -m pip freeze | Out-File -Encoding utf8 requirements.txt
python -m pip check
```

- 모델 변경 시 Migration 파일을 생성·적용하고 Git에 포함합니다.
- `.env`, `.venv/`, `db.sqlite3`, `.ai-analysis.lock` 및 개인정보·API 비밀값은 Git 추적 대상에서 제외합니다.
- SQLite는 동시 쓰기에 제한이 있습니다. 외부 네트워크 요청 중 DB 트랜잭션을 유지하지 않으며 다중 프로세스의 쓰기 잠금 가능성은 남아 있습니다.
- RSS 링크를 제공하되 데이터 저장·재사용 및 AI 처리 범위는 제공처 조건을 확인하여 결정합니다. AI 원문 처리는 제한된 공식 연준 자료에 한정하며 BOJ/BOK 등의 추가 이용 범위는 별도 확인합니다. 실제 API 제공자의 데이터 처리 정책도 확인해야 합니다.
- 외부 API의 요금제 및 요청 한도, 데이터 제공 정책 변경에 따라 수집 설정을 조정해야 합니다.
- Windows Ctrl+C 종료 지연, PC 종료 중 누락된 스케줄 복구, 실제 30분·오전 9시 예약 실행 검증, 반응형 UI 개선, AI 원문 및 과거 결과 관리 정책은 후속 개발에서 검토합니다. 메모리 기반 스케줄러는 종료 중 누락된 작업을 자동 복구하지 않습니다.
- DAY 09에서는 데이터 관측 주기(달력일/영업일), 252일 연율화 기준, 학습·검증 기간 분리 및 정상성 검정을 확인합니다.
- 환율 정보는 제공자의 관측·기준 환율이며 실제 은행 환전 가격과 다를 수 있습니다. AI 분석 및 통계 예측은 참고용으로 실제 환율 방향이나 투자 수익을 보장하지 않습니다.
