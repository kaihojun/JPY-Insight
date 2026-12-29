# JPY Insight

**AI 공식 경제 발표 및 통계 데이터 분석 기반 엔화 투자 의사결정 지원 시스템**

JPY Insight는 엔화 관련 공식 경제 발표와 환율 데이터를 자동 수집·가공하고, Gemini 기반 정성적 분석, 검색 증강 생성(RAG) 기반 공식 발표 질의응답 및 환율 통계 분석을 통해 시장 동향 파악과 개인 투자 기록 관리를 지원하는 Django 웹 서비스입니다.

**시연 영상:** [JPY Insight 시연 영상 보기 (YouTube, 1분 21초)](https://www.youtube.com/watch?v=tvf8Yzz6hfM)

AI는 중앙은행과 정부 기관의 공식 발표만 분석하며, 언론 기사는 이용 조건에 따라 저장하거나 AI로 분석하지 않고 검색 결과(제목·요약·링크)만 표시합니다. 아래에서 AI 분석과 관련해 "뉴스"라고 쓴 자료는 이 공식 발표를 뜻합니다.

- 개인 프로젝트 (1인 개발)
- 개발 상태: 핵심 기능 구현 완료 · AWS EC2 배포 및 외부 HTTPS 접속 확인
- 2026-12-22: RAG 기반 공식 발표 질의응답 및 별도 요청 예산 관리 추가, ChromaDB 서버 연결·최근 뉴스 검색·본문 인용 검증 개선, 질문 잔여량·출처 이동 UI 및 일별 자동 증분 인덱싱 추가
- 2026-12-23: AWS EC2 기반 Ubuntu 서버 배포, Gunicorn·Caddy·systemd 운영 환경 구성, HTTPS 적용, 데이터 이전 및 RAG 인덱싱, AWS Budgets 비용 관리 설정
- 2026-12-27: 수집 기관을 3곳에서 5곳으로 확대, 연준·한국은행 원문 분석 범위 개선, 실시간 엔화 뉴스와 통계 분석 결론 카드 추가 (로컬에서 확인, AWS에는 미배포)
- 최종 제공 기능: 환율 조회 및 데이터 수집, 투자 기록 및 손익 관리, AI 공식 발표 분석 및 브리핑, RAG 기반 질의응답, 환율 통계 분석 및 시각화
- 목표 환율 알림은 최종 제공 범위에 포함하지 않습니다.

### 최근 개선 (2026-12-27)

| 항목 | 이전 | 이후 |
|---|---|---|
| 공식 수집 기관 / RSS | 3곳 / 5개 | 5곳 / 7개 |
| 키워드로 선별한 관련 글 (같은 RSS 64건 기준) | 22건 | 31건 |
| AI 분석이 허용되는 연준 연설 (최신 15건 기준) | 1건 | 15건 |
| 연준 FOMC 의사록에서 읽는 본문 (10월 회의 기준) | 775자 (안내문) | 35,434자 (의사록) |
| 브리핑을 계속할 수 있는 RSS 실패 수 (당시 RSS 5개 기준) | 0개 | 최대 4개 |
| 놓친 뉴스 자동 분석 기간 | 직전 24시간 | 최근 30일 |

선별·허용 건수는 분석 대상의 범위를 나타내며, AI 분석의 정확도를 측정한 값이 아닙니다.

## 1. 주요 기능

| 기능 | 상세 내용 |
|---|---|
| 사용자 인증 | 회원가입, 로그인, 로그아웃, 읽기 전용 체험 계정, 사용자별 데이터 접근 제어 |
| 환율 조회 및 데이터 수집 | Twelve Data 최신 시장 환율, Frankfurter 일별 환율, 기간별 추이 및 요약 통계, 원화·엔화 양방향 환산 |
| 투자 기록 및 손익 관리 | 매수·매도 이력 관리, 이동평균법 기반 평균 매수 환율, 실현·미실현손익 및 미실현 수익률 산출 |
| AI 공식 발표 분석 및 브리핑 | 일본은행·일본 재무성·연준·미국 경제분석국·한국은행 공식 RSS 수집, Gemini 발표 요약·엔화 영향 분류, 일일 경제 브리핑 및 히스토리 |
| 실시간 엔화 뉴스 | 네이버 뉴스 검색 결과를 저장이나 AI 입력 없이 출처·원문 링크와 함께 표시 |
| RAG 기반 공식 발표 질의응답 | AI 분석을 마친 공식 발표의 의미 기반 검색, Gemini 답변 생성, 순차 인용 링크, 질문 잔여량, 추천 질문 7종, 자동 증분 인덱싱 |
| 환율 통계 분석 및 시각화 | 기술통계, 이동평균, 환율 변화율·연율화 변동성, 히스토그램·상자그림, 쉬운 결론 문장, 주요 경제 이벤트 전후 환율 비교 |

## 2. 기술 스택

| 구분 | 기술 |
|---|---|
| Backend | Python 3.13 (로컬), Python 3.12 (AWS), Django 5.2 LTS, Django ORM |
| Database | SQLite, ChromaDB (RAG 로컬 HTTP 벡터 DB) |
| Frontend | HTML, CSS, JavaScript, Bootstrap, Chart.js |
| Data Collection | Requests, feedparser, BeautifulSoup4, PyMuPDF |
| Data Analysis | Pandas, NumPy, SciPy |
| Scheduler | APScheduler |
| AI | Gemini API (google-genai), Pydantic, FileLock |
| RAG | Gemini Embedding (`gemini-embedding-001`), ChromaDB, 코사인 유사도 검색 |
| Testing | Django TestCase, SimpleTestCase, unittest.mock |
| Infrastructure / Deployment | AWS EC2, Amazon EBS, Ubuntu Server 24.04 LTS, Gunicorn, Caddy, systemd, AWS Budgets |

정확한 패키지 버전은 `requirements.txt`를 기준으로 하며 RAG의 추가 의존성(ChromaDB)은 `requirements-rag.txt`에서 관리합니다.

## 3. 서비스 구조

Django MVT 구조에 Service Layer를 추가하여 데이터 수집·전처리, 금융 계산, AI 분석 및 화면 렌더링의 책임을 분리했습니다. 환율·뉴스 스케줄러는 웹 서버와 별도 프로세스로 동작하며, 화면 조회 시에는 저장된 데이터를 활용합니다.

```mermaid
flowchart LR
    F[Frankfurter / Twelve Data] --> E[환율 수집 서비스]
    R[BOJ / MOF / Fed / BEA / BOK RSS] --> N[뉴스 수집 및 정규화]
    S[APScheduler] --> E
    S --> N
    E --> DB[(SQLite)]
    N --> DB
    NV[네이버 뉴스 검색 API] --> V
    DB --> A[AI 공식 발표 분석 및 브리핑]
    A <--> G[Gemini API]
    A --> DB
    DB --> I[분석 완료 뉴스 인덱싱]
    I --> M[Gemini Embedding]
    M --> C[(ChromaDB)]
    VQ[사용자 질문] --> RQ[질문 임베딩 및 관련 뉴스 검색]
    RQ <--> C
    RQ --> Q[검색 근거 기반 답변 생성]
    Q <--> G
    Q --> V
    DB <--> P[투자 손익 계산]
    DB --> T[환율 통계 분석]
    DB --> V[Django 웹 서비스]
    P --> V
    T --> V
    V --> H[Template / JSON API / Chart.js]
```

### 3.1 AWS 클라우드 배포 환경 (2026-12-23 KST)

서울 리전의 AWS EC2 인스턴스에 Django 서비스를 배포하고 외부 인터넷에서 HTTPS로 접속할 수 있는 환경을 구성했습니다.

```mermaid
flowchart TD
    U[사용자 브라우저] -->|HTTPS| C[Caddy]
    subgraph AWS["AWS EC2 · Ubuntu Server"]
        C -->|정적 파일| ST[CSS / JS / 이미지]
        C -->|Reverse Proxy| W[Gunicorn · Django]
        W <--> DB[(SQLite)]
        W <-->|HTTP| V[(ChromaDB)]
        E[환율 수집 스케줄러] --> DB
        N[뉴스 수집·AI 분석·브리핑 스케줄러] --> DB
        N -->|자동 증분 인덱싱| V
        D[systemd] -.-> W
        D -.-> V
        D -.-> E
        D -.-> N
        D -.-> C
    end
    E --> FX[환율 API]
    N --> RSS[공식 RSS]
    N <--> AI[Gemini API]
    W <--> AI
```

| 항목 | 구성 |
|---|---|
| 인프라 | AWS EC2 서울 리전, t3.medium (2 vCPU, 4 GiB RAM), 암호화된 gp3 EBS 20 GiB |
| 실행 환경 | Ubuntu Server 24.04 LTS, Python 3.12 가상환경 |
| 웹 서버 | Gunicorn (Django WSGI 애플리케이션), Caddy 리버스 프록시 및 정적 파일 제공 |
| 네트워크 | SSH는 관리자의 IP로 제한, HTTP·HTTPS 외부 접근 허용, Gunicorn·ChromaDB는 루프백 주소에 바인딩 |
| 보안 | 운영 환경 DEBUG 비활성화, 허용 호스트 및 CSRF 신뢰 출처 설정, HTTPS 리디렉션 및 보안 쿠키 적용 |
| 프로세스 관리 | systemd를 통한 웹 서버, ChromaDB, 환율·뉴스 스케줄러의 독립 실행, 부팅 시 자동 시작 및 프로세스 재시작 설정 |
| 데이터 관리 | Django fixture 기반 환율·뉴스·브리핑 및 요청 예산 데이터 이전, 서버에서 RAG 인덱스 생성 |
| 비용 관리 | AWS Budgets 월별 비용 예산 및 이메일 알림, 실제 비용 임계값 초과 시 EC2 자동 중지 작업 설정 |

운영 설정 및 API 키는 서버 환경에서 별도로 관리하며 저장소에 포함하지 않습니다. 로컬 개발 환경과 AWS 실행 환경을 분리하고, Gunicorn 및 ChromaDB 포트를 외부에 직접 공개하지 않습니다.

현재는 외부 HTTPS 접속을 확인한 후 비용 관리를 위해 필요 시 인스턴스를 시작하는 방식으로 운영합니다. 탄력적 IP와 상시 접속 주소는 구성하지 않았으므로 인스턴스 중지 후 시작 시 퍼블릭 IP가 변경될 수 있으며, 변경 시 관련 접속 설정을 갱신해야 합니다. 서버 중지 중에는 자동 수집이 중단되며 EBS 유지 비용은 발생합니다. AWS Budgets는 비용 반영 지연이 있을 수 있어 절대적인 과금 상한을 보장하지 않습니다.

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

현재 **5개 공식 경제기관의 RSS 피드 7개**를 활성화하여 사용합니다.

| RSS 식별자 | 기관 | 데이터 | 수집 상태 |
|---|---|---|---|
| `BOJ` | Bank of Japan | [일본은행 영문 공지](https://www.boj.or.jp/en/rss/whatsnew.xml) | 활성 |
| `FED_MONETARY` | Federal Reserve | [통화정책 발표](https://www.federalreserve.gov/feeds/press_monetary.xml) | 활성 |
| `FED_SPEECHES` | Federal Reserve | [연준 관계자 연설](https://www.federalreserve.gov/feeds/speeches.xml) | 활성 |
| `BOK_MONETARY` | Bank of Korea | [통화정책 발표](https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690) | 활성 |
| `BOK_FOREIGN_EXCHANGE` | Bank of Korea | [금융외환시장](https://www.bok.or.kr/portal/bbs/B0000348/news.rss?menuNo=201109) | 활성 |
| `MOF_INTERNATIONAL` | Ministry of Finance Japan | [환율 개입 실적·외환보유액·국제금융 회의·월간 무역통계·주간 증권투자](https://www.mof.go.jp/english/news.rss) | 활성 |
| `BEA_NEWS` | Bureau of Economic Analysis | [미국 PCE 물가·GDP·무역](https://apps.bea.gov/rss/rss.xml) | 활성 |
| `BLS_CPI`, `BLS_EMPLOYMENT` | Bureau of Labor Statistics | 물가·고용 | 비활성 |

수집 범위와 AI 원문 분석 허용 범위는 분리합니다. RSS 수집이 활성화되어 있어도 모든 원문을 AI로 분석하는 것은 아닙니다.

| 자동화 항목 | 정책 |
|---|---|
| 시장 환율 | 2분마다, 시작 시 즉시 수집 시도 |
| 일별 환율 | 매일 09:05 KST, 최근 7일 재수집 (시작 시에도 실행) |
| 경제 뉴스 | 30분마다, 최근 30일 범위 내 관련 뉴스 수집 |
| AI 일별 브리핑 | 매일 09:00 KST, 직전 24시간 기준, 뉴스 수집 → 분석 → 브리핑 → 최근 30일 중 놓친 뉴스 분석 |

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
- 출처·분석 상태·날짜 필터, 공식 발표·언론 뉴스 배지, 페이지네이션, 원문 링크 제공(자료 종류 필터는 언론 뉴스가 저장된 경우에만 표시)
- **실시간 엔화 뉴스:** 사용자가 화면을 열거나 검색어를 누를 때마다 네이버 뉴스 검색 API를 조회합니다(기본 검색어: 엔화). NAVER API HUB 이용약관에 따라 결과를 저장·캐싱하거나 AI에 입력하지 않으며, 받은 순서 그대로 출처와 원문 링크를 표시합니다.

### 5.4 Gemini 기반 공식 발표 분석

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

- 미국 연준 통화정책 발표와 경제 키워드에 해당하는 공식 연설을 분석합니다. 별도 이용 제한 표시가 있는 원문은 제외합니다. BOJ·BOK는 별도의 원문 이용 정책 및 환경변수(`BOJ_AI_ENABLED`, `BOK_AI_ENABLED`)로 분석 범위를 제어합니다. 기본값은 false이며 수집 활성 여부와는 별개입니다.
- 연준의 FOMC 의사록, 경제전망, 재할인율 의사록은 안내문에 연결된 실제 자료(HTML·PDF)를 분석합니다.
- 일본은행이 매달 같은 주소에 올리는 지표는 주소 뒤에 발행일을 붙여 새 발표로 저장합니다.
- 한국은행 통화정책 게시판의 글은 추출한 본문으로 분석하고, 일일 금융외환시장 동향은 코스피·국고채 금리·원/달러 환율 등 확인된 수치와 표를 뺀 설명 문장을 AI에 전달합니다. 설명 문장을 찾지 못하면 수치만 전달합니다.
- 일본 재무성은 PDL1.0, 미국 경제분석국은 퍼블릭 도메인 안내에 따라 지정한 경로의 발표 자료만 분석하며, 일본 재무성 요약에는 이용 조건에 따라 출처와 AI 가공 사실을 표시합니다.
- 일본 월간 무역통계(세관 사이트)와 주간 증권투자(PDF)는 표에서 총액과 주요 항목만 뽑아 한국어 이름을 붙인 뒤 분석합니다. 주간 증권투자는 매주 같은 주소를 사용하므로 발행일로 구분하며, 다음 주 자료로 교체된 뒤에는 분석하지 않습니다.
- 공식 호스트·경로, 콘텐츠 형식 및 응답 크기를 검증하고 HTML 또는 PDF 본문을 추출합니다.
- 일반 기사 본문은 최대 35,000자, PDF 본문과 FOMC 의사록은 최대 80,000자, AI 전체 입력 길이는 최대 100,000자로 제한합니다.
- 한국어 제목, 요약, 주요 키워드, 경제 분야, 엔화 영향 및 판단 근거, 주요 이벤트 정보를 구조화하여 저장합니다.
- Pydantic으로 필수 필드, 타입 및 허용 분류를 검증합니다. 형식 검증이 경제적 정확성을 보장하는 것은 아닙니다.
- 한 실행당 최대 10건 분석, KST 날짜 기준 내부 요청 예산 32회(개별 뉴스 분석에 최대 30회, 브리핑용 2회 확보), 작업당 최대 2회 시도 예약을 적용합니다. 이는 실제 API 호출 횟수 또는 제공처 한도와 다른 내부 예산입니다.
- FileLock 및 DB의 원자적 예산 갱신, 중복 분석 방지와 실패 건 명시적 재시도를 적용합니다.

| 영향 분류 | 의미 |
|---|---|
| STRONG | 원화 대비 엔화 강세 요인 |
| WEAK | 원화 대비 엔화 약세 요인 |
| NEUTRAL | 상대적 영향이 중립적이라는 판단 |
| UNCERTAIN | 방향을 판단할 근거 부족 |

### 5.5 일일 AI 경제 브리핑

- 매일 09:00 KST에 종료되는 직전 24시간의 AI 분석 완료 뉴스를 종합합니다.
- 스케줄러 중단 등으로 분석하지 못한 최근 30일 뉴스는 브리핑 생성 후 남은 일별 예산으로 분석합니다. 지난 날짜의 브리핑은 다시 만들지 않습니다.
- 분석 완료 뉴스가 1건 이상이면 미완료 뉴스가 있더라도 브리핑을 생성합니다. 미반영 뉴스와 당시 분석 상태를 별도로 저장하고 상세 화면에 표시합니다.
- 일부 RSS 수집이 실패해도 수집된 뉴스로 브리핑을 생성하고 실패한 제공처를 로그에 남깁니다. 전체 수집 실패 또는 DB 저장 오류가 있으면 생성하지 않습니다.
- 날짜별 Unique 제약조건 및 저장 전 스냅샷 재검사를 사용합니다.
- 기존 브리핑은 중복 생성하지 않으며, 명시적으로 재생성한 경우만 갱신합니다. 실패 시 기존 브리핑을 보존합니다.
- 오늘의 브리핑은 KST 기준 오늘 날짜의 브리핑을 조회하고, 없으면 안내와 함께 오늘 이전의 가장 최신 브리핑을 표시합니다. 최근 브리핑은 오늘의 생성 여부와 무관하게 오늘 이전의 가장 최신 브리핑을 조회합니다. 보여 줄 브리핑이 하나도 없으면 미생성 상태로 표시합니다.
- 날짜별 히스토리 및 상세 결과를 제공하며 화면 조회 시 AI API를 호출하지 않습니다. 대시보드는 오늘을 포함한 최신 브리핑을 조회합니다.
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
| 한눈에 보는 결과 | 기간 변화율, 사분위 경계 기준 마지막 환율의 위치, 최근 변동 폭, 주요 공식 발표 3건(일본 2건 우선)의 전후 환율 (규칙 기반, 추가 AI 호출 없음) |

- 이동 계산에는 선행 관측값을 활용하지만 선택 기간 기술통계에는 포함하지 않습니다.
- 날짜 간격이 불연속인 로그 수익률은 일별 이동 변동성 계산에서 제외하며, 불규칙한 기간 수익률은 임의로 연율화하지 않습니다.
- 한국은행 일일 금융외환시장 동향과 일본 재무성 주간 증권투자는 정기적으로 나오는 자료이므로 AI 분류와 관계없이 주요 경제 이벤트에서 제외합니다.
- 기업서비스물가지수, 외화준비액, 금융안정보고서, 연준 인사 연설처럼 엔화 환율과 관련이 적은 자료도 이벤트에서 제외하며, 뉴스 목록에는 그대로 표시합니다.
- 의사록과 회의 주요 의견은 회의일이 아니라 공개일을 이벤트 날짜로 사용합니다.
- 주요 경제 이벤트 전후 최대 7일 이내 관측 환율을 연결하며, 환율과 뉴스 사이의 인과관계를 단정하지 않습니다.
- ACF(자기상관) 계산은 내부 통계 서비스에 포함되어 있습니다.
- 통계 분석은 과거 데이터의 해석을 위한 것으로 미래 환율을 예측하는 기능이 아닙니다.

### 5.7 RAG 기반 공식 발표 질의응답

기존 AI 뉴스 분석 결과를 벡터 DB에 인덱싱하고 사용자 질문과 의미상 관련된 뉴스 자료를 검색하여 Gemini에 전달합니다. 원문 HTML·PDF를 추가로 수집하거나 실시간 인터넷 검색을 수행하는 구조가 아닙니다.

```mermaid
flowchart LR
    A[분석 완료 뉴스] --> B[이용 정책 재검증]
    B --> C[제목 / 요약 / 키워드 / 영향 분석]
    C --> D[Gemini 문서 임베딩]
    D --> E[(ChromaDB)]
    F[사용자 질문] --> G[Gemini 질문 임베딩]
    G --> H[코사인 유사도 검색]
    E --> H
    H --> I[DB 상태 / 문서 해시 재검증]
    I --> J[관련 뉴스 최대 5건]
    J --> K[Gemini 구조화 답변]
    F --> K
    K --> L[Pydantic 및 출처 ID 검증]
    L --> M[답변 / 참고 뉴스 / 원문 링크]
```

| 항목 | 구현 내용 |
|---|---|
| 인덱싱 대상 | AI 분석이 완료되었고 현재 이용 정책상 허용되는 뉴스의 제목, 요약, 키워드 및 영향 분석 |
| 임베딩 | `gemini-embedding-001`, 문서 768차원 및 질문 768차원, 용도별 RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY |
| 벡터 저장 | ChromaDB 서버(로컬 `.rag_index/`), Django와 인덱싱 명령은 HttpClient로 연결 |
| 검색 | 코사인 유사도 기반 최대 5건, 초기 기준 0.35. 최근·최신·요즘 질문은 직전 30일 발표 뉴스 ID로 검색 범위를 사전 제한 |
| 데이터 정합성 | 뉴스 ID 및 문서 해시 기반 증분 인덱싱, FileLock으로 동시 색인 방지, 변경·삭제·분석 제외 자료의 사용 방지 |
| 답변 검증 | Pydantic 구조 검증, 검색된 뉴스 ID와 답변 본문 [id] 인용·source_ids 일치 검증, 검증된 ID를 첫 인용 순서의 화면 번호로 변환하고 해당 출처 카드·실제 DB 원문 URL 연결 |
| 질문 범위 | 최대 500자, 자료가 부족하거나 질문과 관련된 뉴스가 없으면 근거 부족 안내 |
| 요청 예산 | KST 날짜 기준 전체 사용자 공용 RAG 질문 최대 20건, `RAGRequestBudget`에서 별도 관리 |

- 뉴스 분석·브리핑의 하루 32회 내부 예약 예산과 RAG 질문 예산을 분리합니다. RAG 질문 1건은 질문 임베딩 1회와 답변 생성 최대 1회를 사용하며 생성 요청은 재시도하지 않습니다.
- 답변 생성 여부와 무관하게 검색을 시작한 질문은 RAG 예산을 예약합니다. 비어 있는 인덱스나 잘못된 질문은 외부 API 호출 전에 처리합니다.
- 관리 명령의 수동 증분 인덱싱과 일별 AI 브리핑 작업 후 자동 증분 인덱싱을 지원합니다. 자동 작업은 실행당 최대 15건의 새 임베딩으로 제한하고 뉴스 수집·분석 및 브리핑이 먼저 실행되도록 합니다. FileLock은 수동·자동 작업의 중복 실행을 방지하며, 색인 실패는 이미 생성된 브리핑을 변경하지 않습니다. 임베딩 호출은 뉴스 분석·브리핑 및 RAG 질문 예산과 별도로 실행되며 외부 제공자의 실제 한도는 공유될 수 있습니다. 15건은 실행당 제한이며 일별 별도 임베딩 예산은 아닙니다.
- 일반 로그인 사용자만 질의응답을 이용할 수 있습니다. 체험 계정 및 별도 시연 모드에서는 실제 질의응답 API 호출을 차단합니다. CSRF 검증 및 캐시 방지를 적용합니다.
- 추천 질문 7종은 클릭 시 입력창에 반영되며, 사용자가 질문을 제출하기 전에는 API를 호출하지 않습니다. 오늘 남은 공용 질문 횟수를 조회하고 제출 후 실제 예약량을 갱신해 표시합니다. 답변을 짧은 문단으로 나누고, 검증된 인용을 첫 등장 순서대로 1번부터 표시하며 클릭하면 해당 참고 뉴스 카드로 이동합니다.
- 답변은 기존 AI 요약·영향 분석을 근거로 생성합니다. 출처 ID 검증은 경제적 사실 정확성을 보장하지 않으며, 관련 자료가 없는 국가·주제는 근거 부족을 명시하도록 프롬프트에서 안내합니다.
- 현재 환율, 사용자별 투자 기록, 실시간 인터넷 검색 및 미래 환율 예측은 RAG의 검색 대상에 포함하지 않습니다. 현재 KST 시각을 Gemini 프롬프트에 전달하며 최근 질문에 해당 기간 자료가 없으면 오래된 뉴스로 대체하지 않습니다.

## 6. 트러블슈팅 및 개선 사례

### 미분석 뉴스로 인한 일일 AI 브리핑 생성 중단

- **문제:** 분석 미완료 뉴스가 존재하면 분석 완료 뉴스가 있어도 전체 브리핑 생성이 중단됨.
- **원인:** 분석 기간의 모든 대상 뉴스에 대한 분석 완료를 요구하는 생성 조건.
- **해결:** 분석 완료 뉴스가 1건 이상이면 생성하도록 변경하고, 미반영 뉴스와 분석 상태를 별도로 저장·조회하도록 개선. 추가 분석 후 기존 브리핑을 갱신할 수 있는 재생성 기능을 구현.
- **결과:** 완료 뉴스 2건, 미완료 뉴스 1건의 동일 조건에서도 브리핑 생성 및 미반영 뉴스 조회 가능.

### 연준 의사록 대신 안내문만 분석되던 문제

- **문제:** 한국은행 자료의 분석 누락을 계기로 수집처 전체를 점검하던 중, 연준 FOMC 의사록이 안내문 775자만 읽고 '분석 완료'로 저장된 것을 발견. 오류가 발생하지 않아 분석 상태만으로는 알 수 없었음.
- **원인:** RSS가 연결하는 페이지는 의사록 공개를 알리는 안내문이고, 실제 의사록은 안내문 안의 링크에 있음. 경제전망과 재할인율 의사록도 같은 구조.
- **해결:** 안내문에서 같은 연준 사이트의 지정된 경로에 해당하는 링크만 찾아 실제 자료(HTML·PDF)를 읽도록 변경. 의사록 끝의 참석자 명단과 각주는 제외하고, 경제전망 표는 연도를 붙인 문장으로 변환.
- **결과:** 분석에 사용하는 본문이 FOMC 의사록 775자 → 35,434자, 경제전망 470자 → 3,544자, 재할인율 의사록 689자 → 5,770자로 증가. 글자 수는 읽는 범위를 나타내며 분석 정확도를 측정한 값은 아님.

### RAG 요청 예산 분리 및 Windows 테스트 개선

- **요청 예산:** 질의응답이 기존 뉴스 분석 예산을 공유하던 구조에서 날짜별 RAG 질문 예산 모델을 분리하고, 조건부 원자적 증가로 하루 20건의 질문 예약 한도를 적용합니다. 기존 뉴스 분석 예산이 소진되어도 RAG 내부 예산이 남아 있으면 별도로 사용할 수 있습니다(외부 API 이용 한도는 별도).
- **테스트 환경:** Windows에서 ChromaDB의 SQLite 파일이 열린 상태로 임시 폴더를 삭제할 때 파일 잠금 오류가 발생했습니다. 테스트에서는 실제 ChromaDB의 인메모리 컬렉션을 사용하도록 변경하여 테스트 간 상태를 격리하고, 영속 저장은 실제 서비스에서 별도의 ChromaDB 서버가 담당합니다. ChromaDB 미설치 시 실제 ChromaDB가 필요한 테스트만 건너뛰며 질의응답 화면·예산 및 자동 작업의 Mock 테스트는 실행합니다.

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
        string source_type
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
    RAG_REQUEST_BUDGET {
        integer id PK
        date day UK
        integer reserved_questions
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
| AIRequestBudget | KST 날짜별 뉴스 분석·브리핑 내부 AI 요청 예약량, 날짜 Unique |
| RAGRequestBudget | KST 날짜별 전체 사용자 공용 RAG 질문 예약량, 날짜 Unique |

ChromaDB는 별도의 로컬 벡터 저장소이며, 뉴스 PK를 문서 ID로 사용하고 임베딩 벡터·문서·내용 해시를 저장합니다. 실제 뉴스 및 출처 조회는 SQLite의 News 모델을 사용합니다.

뉴스 분석 상태: `PENDING`, `COMPLETED`, `FAILED`, `SKIPPED`. AI 분석이 허용된 뉴스는 수집 시 `PENDING`, 그 외에는 `SKIPPED`로 저장합니다. 엔화 영향 분류: `STRONG`, `WEAK`, `NEUTRAL`, `UNCERTAIN`. 분석 이전 `UNCERTAIN`은 초기값이며 실제 AI 판단으로 집계하지 않습니다.

## 8. 프로젝트 구조

```text
JPY-Insight/
├── accounts/      # 사용자 인증 및 체험 계정
├── dashboard/     # 통합 대시보드
├── exchange/      # 환율 수집·조회·자동화
├── portfolio/     # 투자 거래 및 금융 계산
├── news/          # RSS 수집·HTML/PDF 처리·AI 분석·브리핑·RAG
├── analytics/     # 환율 통계 분석
├── alerts/        # 목표 환율 알림 확장용 (미제공)
├── config/        # Django 설정 및 URL
├── templates/     # 화면 템플릿
├── static/        # CSS, JavaScript, 이미지
├── scripts/       # 분석 환경·API 연결·RAG 확인 스크립트
├── .env.example
├── manage.py
├── requirements.txt
├── requirements-rag.txt  # 선택 RAG 의존성
└── README.md
```

## 9. 설치 및 실행 (Windows PowerShell)

저장소를 내려받아 `manage.py`가 있는 프로젝트 루트에서 실행합니다.

### 9.1 가상환경 및 의존성

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
# RAG 기능을 사용할 경우 추가 설치
python -m pip install -r requirements-rag.txt
python -m pip check
```

### 9.2 환경변수

```powershell
Copy-Item .env.example .env
```

`.env.example`의 변수명을 유지한 채 `.env`에 실제 설정값을 입력합니다. `DJANGO_SECRET_KEY`는 필수이며 `DJANGO_DEBUG=True`는 로컬 개발에서만 사용합니다. Twelve Data API 키는 시장 환율 수집에 필요합니다. AI 분석에는 `GEMINI_API_KEY`, `GEMINI_MODEL`을 설정합니다. 실제 테스트 모델은 `gemini-3.1-flash-lite`였으며 사용 가능한 모델은 계정과 제공처 정책에 따라 확인합니다. 실시간 엔화 뉴스에는 NAVER API HUB에서 발급한 `NAVER_API_KEY_ID`(Client ID), `NAVER_API_KEY`(Client Secret)가 필요하며, 비어 있으면 안내 문구와 네이버 검색 링크만 표시합니다. Frankfurter 및 현재 활성 RSS는 별도 API 키 없이 접근합니다. BOJ/BOK의 AI 원문 분석은 기본 비활성화이며 원문 이용 정책을 확인한 경우에만 해당 환경변수를 설정합니다. 이메일 설정은 현재 서비스 범위에서 사용하지 않습니다.

RAG 이용 시 기존 Gemini API 설정을 유지하고 다음 환경변수를 설정합니다. 기본값은 비활성화입니다.

```dotenv
JPY_RAG_ENABLED=true
JPY_RAG_EMBEDDING_MODEL=gemini-embedding-001
JPY_RAG_CHROMA_PORT=8001
JPY_RAG_AUTO_INDEX_ENABLED=true
```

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

### 9.5 RAG 인덱스 초기화 (선택)

기존 뉴스 분석을 완료하고 RAG 의존성, 환경변수 및 DB 마이그레이션을 적용합니다.

최초 전환 시 기존 Django 서버와 색인 작업을 모두 종료하고, 기존 `.rag_index/`가 있다면 폴더를 백업합니다. 프로젝트 루트의 별도 가상환경 터미널에서 ChromaDB 서버를 시작합니다.

```powershell
chroma run --host 127.0.0.1 --port 8001 --path .rag_index
```

서버를 실행 상태로 유지한 채 다른 터미널에서 색인을 생성·갱신합니다. 동일한 저장 경로와 컬렉션 이름을 사용하므로 기존 색인을 재사용할 수 있습니다.

```powershell
python manage.py index_rag_news --limit 5
python manage.py index_rag_news --limit 30
```

`--limit`은 실행당 새로 임베딩할 뉴스의 최대 수(1~100, 기본값 30)입니다. 기존 문서의 해시가 동일하면 재임베딩하지 않으며, 내용이 변경된 문서를 갱신하고 분석 대상에서 제외된 문서를 제거합니다. RAG 활성화 시 기본적으로 뉴스 스케줄러의 일별 AI 분석·브리핑 작업 이후 자동 색인을 실행합니다(회당 최대 15건). 일반 뉴스 수집 주기마다 실행하지는 않습니다. 수동 분석 결과를 즉시 반영하거나 밀린 뉴스를 추가할 때는 관리 명령을 계속 사용할 수 있습니다. 자동 색인을 끄려면 `JPY_RAG_AUTO_INDEX_ENABLED=false`로 설정합니다. ChromaDB 미실행 등으로 자동 색인이 실패하면 로그를 남기고 기존 뉴스·브리핑 처리는 유지하며, 다음 일별 작업 또는 수동 인덱싱에서 다시 시도할 수 있습니다. Django와 색인 명령은 같은 ChromaDB 서버에 연결되므로 색인 갱신 후 Django 서버 재시작이 필요하지 않습니다. 포트 변경 시 서버 실행 명령과 `JPY_RAG_CHROMA_PORT` 값을 함께 변경하며 ChromaDB를 외부 네트워크에 공개하지 않습니다.

### 9.6 프로젝트 실행

VS Code에서 각각 가상환경을 활성화한 뒤 다음 프로세스를 실행합니다. 기본 3개 터미널 외에 RAG를 사용할 때는 ChromaDB 서버용 터미널 1개를 추가합니다.

| 터미널 | 명령어 | 역할 |
|---|---|---|
| 1 | `python manage.py runserver` | Django 웹 서버 |
| 2 | `python manage.py run_exchange_scheduler` | 환율 자동 수집 |
| 3 | `python manage.py run_news_scheduler` | 뉴스 자동 수집 및 AI 브리핑 |
| 4 (RAG 선택) | `chroma run --host 127.0.0.1 --port 8001 --path .rag_index` | 로컬 벡터 DB 서버 |

브라우저 접속: <http://127.0.0.1:8000/>

관리자 페이지: <http://127.0.0.1:8000/admin/>

RAG 질의응답 페이지: <http://127.0.0.1:8000/news/rag/> (RAG 활성화 및 일반 계정 로그인 필요)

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

# RAG 뉴스 증분 인덱싱 (실제 임베딩 API 호출 가능)
python manage.py index_rag_news --limit 30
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
| GET | `/news/` | 오늘·최근 브리핑, 뉴스 목록, source/status/page 필터 |
| GET | `/news/?briefing=latest` | 오늘 날짜를 제외한 최신 브리핑 |
| GET | `/news/live/` | 실시간 엔화 뉴스 (네이버 뉴스 검색 결과, 저장하지 않음) |
| GET/POST | `/news/rag/` | RAG 질의응답 화면 및 질문 제출 (일반 계정 전용) |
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

감소율은 정책에 따른 처리량 감소 지표이며 뉴스 선별 정확도나 AI 분석 정확도를 의미하지 않습니다. 당시 3개 피드 구성에서 수행한 검증이며, 현재 7개 피드 구성과 구분합니다.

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

### RAG 실제 실행 검증 (2026-12-22 KST)

- `index_rag_news --limit 5` 실행 결과: 추가/갱신 5건, 기존 유지 0건, 다음 실행 대상 8건, 삭제 0건.
- 실제 웹 화면에서 경제 뉴스 질문에 대한 Gemini 답변 생성, 참조 뉴스 ID 표시 및 원문 링크 제공을 확인했습니다.
- 관련 자료가 없는 질문에 근거 부족을 안내하는 동작을 수동 확인했습니다.
- RAG 질문 예산 분리 후 자동화 테스트로 기존 뉴스 분석 예산 유지와 별도 질문 예산 차단을 확인했습니다.
- 자동화 테스트는 ChromaDB 검색을 실제로 검증하고 외부 Gemini 응답은 Mock으로 대체합니다. 검색 정확도·답변 정확도에 대한 정량 평가 데이터셋은 아직 구축하지 않았습니다.

### AWS EC2 배포 검증 (2026-12-23 KST)

| 검증 항목 | 당시 실행 결과 |
|---|---|
| Python 및 의존성 | Python 3.12.3, `pip check`: 의존성 충돌 없음 |
| SQLite 데이터 이전 | Django fixture 1개에서 2,638개 객체 로드 (환율·뉴스·브리핑·요청 예산 모델 합계) |
| RAG 초기 인덱싱 | `index_rag_news --limit 30`: 추가/갱신 13건, 기존 유지 0건, 다음 실행 대상 0건, 삭제 0건 |
| 웹 서버 내부 응답 | Gunicorn 요청에 HTTP 302 로그인 페이지 리디렉션 확인 |
| 서비스 상태 | jpy-web, jpy-chroma, jpy-exchange, jpy-news, caddy 모두 enabled 및 active 확인 |
| 외부 접속 | 퍼블릭 IPv4를 통한 HTTPS 웹 접속 확인 |
| Django 운영 점검 | `check --deploy`: 오류 없음, HSTS 미설정 경고(W004) 1건 |
| 비용 관리 | AWS Budgets 비용 알림 및 EC2 중지 작업 등록 확인 |

배포 시점의 동작 및 설정 확인 결과입니다. 장기 운영 안정성, 예약 수집의 지속성과 자동 비용 중지 작업의 실제 실행은 별도 검증이 필요합니다.

## 13. 자동화 테스트

Django 앱별 자동화 테스트로 주요 기능을 검증합니다.

| 범위 (2026-12-29 실행) | 테스트 수 | 결과 |
|---|---:|---|
| 뉴스 수집·AI 분석·브리핑·RAG (`news`) | 463 | 통과 |
| 환율 통계 분석 (`analytics`) | 127 | 통과 |
| 계정·대시보드·환율·투자 기록·알림 | 157 | 156개 통과, 1개 건너뜀 |
| **Django 앱 테스트 합계** | **747** | **실패 0개** |

Windows/Python 3.13 환경에서 저장소 내용만 새 폴더에 꺼내 실행한 결과입니다. 건너뛴 1개는 파일 기반 SQLite 테스트 DB가 필요한 동시 매도 테스트입니다. 이와 별도로 통계 분석 해석 문장 규칙의 Node.js 테스트 15개도 통과했습니다. Gemini API 응답은 Mock을 사용해 검증하며, 수동 검증 스크립트는 포함하지 않습니다. 같은 결과는 다음 명령으로 확인할 수 있습니다.

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run

# 최종 서비스 기능 테스트
python manage.py test accounts dashboard exchange portfolio news analytics alerts -v 2

# 통계 분석 해석 문장 규칙 테스트 (Node.js 필요, analytics 테스트에도 포함되며 Node.js가 없으면 건너뜀)
node --test analytics/analytics_text.test.cjs

# RAG 검색·UI·자동 인덱싱·스케줄러 테스트
python manage.py test news.test_rag news.test_rag_polish news.test_ai_scheduler -v 2

# ChromaDB 서버 실행 상태에서 프로세스 간 색인 반영 검증 (Gemini 호출 없음)
python scripts/check_rag_http.py
```

외부 RSS 및 AI 요청을 Mock으로 대체한 테스트는 실제 제공처의 요청량을 소모하지 않습니다. Django 테스트 DB와 실제 개발 DB를 분리하고, 화면 및 반응형 UI는 별도의 수동 검증으로 확인합니다.

## 14. 회고 및 향후 개선 방향

- **AI 분석 범위:** API 요청량과 뉴스 원문 이용 정책을 고려해 분석 대상을 선정합니다. 향후 분석 우선순위를 세분화하고 예산 사용을 개선할 예정입니다.
- **RAG 고도화:** 현재는 원문이 아닌 AI 요약·분석을 자료당 한 덩어리로 임베딩하므로 원문의 세부 내용은 검색하지 못합니다. 원문을 문단 단위로 나눠(Chunking) 검색 결과를 비교할 예정입니다. 검색 품질 평가 데이터셋 구축, 검색 결과 출처 다양성 개선, 유사도 기준 조정 및 검색·답변 정확도 개선을 후속 과제로 남겨두었습니다.
- **경제 이벤트 분석:** 주요 경제 지표를 추가 수집하고 통계적 분석 기법을 확대할 예정입니다.
- **운영 환경:** 로컬 개발 후 AWS EC2 환경에 배포하여 외부 HTTPS 접속을 확인했습니다. 향후 서버 모니터링, 자동 백업 및 장기 운영 안정성 검증을 개선할 예정입니다.

## 15. 유지보수 및 주의 사항

- 실제 API 키 및 비밀키, 로컬 DB, 가상환경 및 ChromaDB 로컬 인덱스(`.rag_index/`)는 저장소에 포함하지 않습니다. 저장소를 새로 받아 실행할 때 RAG 인덱스를 별도로 생성해야 합니다.
- SQLite는 동시 쓰기에 제한이 있으므로 외부 요청 중 DB 트랜잭션을 유지하지 않도록 하고 동일 스케줄러를 여러 개 실행하지 않습니다.
- 외부 데이터 수집 및 AI 원문 분석은 각 제공처의 이용 조건과 API 제공자의 데이터 처리 정책 범위에서 수행해야 합니다. 코드의 정책 검증만으로 이용 허가가 보장되는 것은 아닙니다.
- 로컬 실행 시 PC 종료 또는 절전 상태에서 자동 수집이 중단되며, AWS 배포 환경에서도 EC2 인스턴스를 중지하면 자동 수집이 중단됩니다. 스케줄러 시작 시 당일 브리핑 실행을 지원하지만 모든 과거 누락 작업의 자동 복구를 보장하지 않습니다.
- 환율은 제공자의 관측·기준 환율로 실제 은행 환전 가격과 다를 수 있습니다. AI 분석과 통계 결과는 참고용이며 향후 환율이나 투자 수익을 보장하지 않습니다.

