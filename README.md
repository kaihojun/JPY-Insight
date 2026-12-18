# JPY Insight

**엔화 환율 데이터 분석 및 투자 관리 플랫폼**

일본 엔화(JPY)와 한국 원화(KRW)의 환율 데이터를 수집·정제하고, 통계 분석과 AI 경제 뉴스 분석을 통해 환율 움직임을 이해할 수 있도록 설계한 개인 포트폴리오 프로젝트입니다.

환율 조회에 그치지 않고 개인의 엔화 거래 기록과 손익, 경제기관의 발표 자료, 환율의 분포 및 변동성을 하나의 웹 애플리케이션에서 확인할 수 있습니다.

> **개발 상태:** 최종 개발 완료 · 로컬 포트폴리오 시연용
> **기존 개발 완료 시 테스트:** 전체 850개 실행 (849개 통과, 1개 건너뜀, 실패·오류 0개)
> **환율 단위:** 100 JPY당 KRW · 시간 기준: KST (Asia/Seoul)

## 1. 프로젝트 배경 및 목표

환율 데이터를 단순히 조회하는 것만으로는 환율의 움직임이나 투자 성과를 이해하기 어렵습니다. 경제 뉴스를 별도로 찾아야 하고, 통계 지표의 의미도 직접 해석해야 하는 불편함이 있습니다.

JPY Insight는 이러한 문제를 해결하기 위해 다음 목표를 설정했습니다.

- **데이터 수집 자동화:** 외부 환율 API와 공식 경제기관 RSS를 활용하여 분석 가능한 데이터를 구축합니다.
- **통계적 해석:** 이동평균, 변화율, 변동성, 분포 및 이상치 후보를 통해 환율의 특성을 분석합니다.
- **AI 정보 분석:** 경제 발표의 핵심 내용과 엔화에 미칠 수 있는 영향을 정리하고 판단 근거를 제공합니다.
- **투자 기록 관리:** 사용자별 거래 내역과 평균 매수 환율, 실현·미실현손익을 계산합니다.
- **재현성과 신뢰성:** 데이터 검증, 분석 이용 정책, 요청 예산, 자동화 테스트 및 독립적인 시연 환경을 적용합니다.

## 2. 주요 기능

| 화면 | 주요 기능 |
| --- | --- |
| 대시보드 | 최신 시장 환율 및 등락, 투자 현황과 손익, 환율 그래프, 최근 5건의 거래 및 뉴스, 최근 경제 브리핑 |
| 환율 조회 | 기간별 환율 추이, 최저·최고·평균 환율, 상세 내역, 원화↔엔화 환산 계산기 |
| 투자 관리 | 매수·매도 기록 등록·수정·삭제, 거래 유형 필터, 보유량 및 거래별 실현손익 |
| AI 경제 뉴스 | 오늘의 브리핑, 뉴스 한국어 요약, 엔화 영향 분류와 근거, 주요 키워드, 출처·상태·날짜 필터 |
| 통계 분석 | 환율 추이, 주요 지표, 이동평균, 관측일별 변화율, 이동 변동성, 히스토그램, 상자그림, 경제 이벤트 및 데이터 품질 |
| 회원 관리 | 회원가입, 로그인·로그아웃, 사용자별 거래 데이터 분리, 읽기 전용 체험 계정 |

## 3. 기술 스택

| 구분 | 기술 |
| --- | --- |
| Language | Python 3.13 |
| Backend | Django 5.2.20, Django ORM, Service Layer |
| Database | SQLite |
| Frontend | HTML5, CSS3, JavaScript, Django Template, Bootstrap 5.3.8 |
| Visualization | Chart.js 4.5.1, SVG 상자그림 |
| Data Analysis | Pandas 2.3.3, NumPy 2.2.6, SciPy 1.15.3 |
| Data Collection | Requests, feedparser, BeautifulSoup4 |
| Document Processing | PyMuPDF, PyMuPDF4LLM |
| AI | Gemini API, google-genai, Pydantic |
| Scheduling | APScheduler 3.11.3 |
| Environment / Concurrency | python-dotenv, FileLock, SQLite transaction |
| Testing | Django TestCase, SimpleTestCase, unittest.mock |
| Development | Windows, VS Code, Git / GitHub |

전체 의존성 및 정확한 패키지 버전은 [requirements.txt](requirements.txt)를 참고합니다.

## 4. 시스템 아키텍처

```mermaid
flowchart TD
    subgraph External["외부 데이터 제공처"]
        F["Frankfurter<br/>일별 환율"]
        T["Twelve Data<br/>시장 환율"]
        R["BOJ / Fed / BOK<br/>공식 RSS 및 허용 자료"]
        G["Gemini API"]
    end

    subgraph Collection["수집·분석 프로세스"]
        E["환율 수집 스케줄러<br/>단위 정규화 · 검증"]
        N["뉴스 수집 스케줄러<br/>필터 · 정규화 · 중복 방지"]
        A["AI 분석 서비스<br/>이용 정책 · 문서 처리 · 결과 검증"]
        B["일별 경제 브리핑"]
    end

    F --> E
    T --> E
    R --> N
    N --> A
    A <--> G
    A --> B
    B <--> G

    E --> DB[("SQLite")]
    N --> DB
    A --> DB
    B --> DB

    subgraph Web["Django 웹 애플리케이션"]
        S["Service Layer<br/>환율 · 투자 손익 · 통계 분석"]
        V["Views / JSON API / Templates"]
        U["사용자 화면<br/>HTML · Bootstrap · Chart.js"]
    end

    DB <--> S
    S <--> V
    V <--> U
```

웹 서버와 수집 스케줄러를 별도 프로세스로 실행합니다. 화면 요청은 DB에 저장된 데이터를 조회하며, 통계 계산은 서버에서 수행합니다. 사용자가 화면을 새로 고칠 때마다 외부 환율 API나 Gemini API를 호출하지 않도록 구성했습니다.

## 5. 핵심 구현

### 5.1 환율 데이터 수집 및 모니터링

| 데이터 | 제공처 | 적용 방식 |
| --- | --- | --- |
| 일별 기준 환율 | [Frankfurter](https://frankfurter.dev/) | 과거 환율 수집, 조회 및 통계 분석 |
| 시장 환율 | [Twelve Data](https://twelvedata.com/) | 최신 저장 환율 및 투자 평가금액, 당일 그래프 |

- 원본 환율을 **100엔당 원화 가격**으로 정규화하고 Decimal 소수점 4자리로 저장합니다.
- 일별 환율은 날짜 기준, 시장 환율은 출처와 관측 시각 기준으로 중복 저장을 방지합니다.
- 시장 환율의 관측 시각과 저장 시각을 구분하고, 최신성 상태(FRESH / STALE / UNAVAILABLE)를 표시합니다.
- 관측 시각이 5분 기준을 넘긴 경우 이전 저장 환율임을 안내합니다. API 오류가 발생해도 기존 정상 데이터를 유지합니다.
- 웹 화면에서는 30초마다 DB를 자동 조회하고 수동 갱신도 제공합니다.
- 1일 그래프는 당일 시장 관측값, 1주는 직전 7일 일별 환율, 1개월·3개월·6개월·1년·5년은 일별 기준 환율을 사용합니다.
- 시장 환율과 직전 일별 환율은 서로 다른 출처이므로 비교 수치를 공식 전일 종가 대비 등락으로 해석하지 않습니다.

**환산 계산기**

원화→엔화 및 엔화→원화를 모두 지원합니다. 최신 시장 환율을 원 단위로 반올림해 계산하고 결과도 정수로 표시합니다. 천 단위 콤마와 만·억 등 한국어 금액 단위를 함께 제공합니다.

예시: 100엔당 834.43원인 경우, 계산기 적용 환율은 834원입니다. 1,000,000엔을 입력하면 8,340,000원(834만원)으로 표시됩니다.

이 반올림 방식은 참고용 환산 계산기에만 적용하며, 개인 거래 기록은 실제 입력한 거래 환율로 계산합니다. 은행별 환율 차이와 수수료는 포함하지 않습니다.

### 5.2 엔화 투자 기록 및 손익 계산

개인의 매수·매도 기록을 거래 일시와 ID 순서로 처리하고 **이동평균법**으로 잔여 취득원가를 관리합니다.

| 지표 | 계산 방법 |
| --- | --- |
| 거래 금액 | 거래 엔화 수량 × 거래 환율 ÷ 100 |
| 평균 매수 환율 | 잔여 취득원가 ÷ 보유 엔화 × 100 |
| 매도 취득원가 | 매도 직전 잔여 취득원가 × 매도 수량 ÷ 매도 직전 보유 수량 |
| 실현손익 | 매도 금액 − 매도 취득원가 |
| 현재 평가금액 | 보유 엔화 × 최신 저장 시장 환율 ÷ 100 |
| 미실현손익 | 현재 평가금액 − 잔여 취득원가 |
| 미실현 수익률 | 미실현손익 ÷ 잔여 취득원가 × 100 |
| 총손익 | 누적 실현손익 + 미실현손익 |

계산 과정에서는 Decimal을 사용하며 원화 표시 금액은 원 단위로 반올림합니다. 보유량이 0인 경우 평균 매수 환율 등 정의할 수 없는 값은 별도로 처리합니다.

**계산 예시 (시연 계정의 샘플 거래 기준)**

| 거래 | 엔화 | 환율 (원/100엔) | 원화 거래금액 |
| --- | ---: | ---: | ---: |
| 매수 | 100,000엔 | 900원 | 900,000원 |
| 매수 | 50,000엔 | 920원 | 460,000원 |
| 매도 | 30,000엔 | 950원 | 285,000원 |

- 남은 보유량: **120,000엔**
- 평균 매수 환율: **906.67원** (표시용 반올림)
- 잔여 취득원가: **1,088,000원**
- 누적 실현손익: **+13,000원**

과거 거래를 수정하거나 삭제할 때 이후 거래까지 재검증하여 보유량 초과 매도를 방지합니다. 거래 등록·수정·삭제는 원자적 트랜잭션으로 처리하며, 미래 거래 일시·잘못된 수량 및 환율·다른 사용자 거래에 대한 접근을 제한합니다.

### 5.3 경제 뉴스 데이터 파이프라인

뉴스 데이터는 공식 경제기관의 RSS를 기반으로 수집합니다. 최종 설정에서는 3개 기관의 5개 RSS 피드를 활성화했습니다.

| 기관 | 활성 피드 |
| --- | --- |
| 일본은행 (BOJ) | 최신 발표 |
| 미국 연방준비제도 (Fed) | 통화정책 발표, 연설문 |
| 한국은행 (BOK) | 통화정책, 금융·외환시장 동향 |

```mermaid
flowchart TD
    R["공식 RSS 수집"] --> V["최근 30일 범위 및 데이터 검증"]
    V --> K["경제 키워드 필터링"]
    K --> M["제목 · URL · 발표 시각 정규화"]
    M --> D["중복 제거"]
    D --> P["AI 분석 이용 정책 확인"]
    P --> DB[("뉴스 메타데이터 저장")]
    DB --> S["뉴스 목록 · 검색 · 원문 링크"]
    P --> A["허용 자료만 AI 분석 대상으로 처리"]
```

- 외환시장, 통화정책, 물가, 고용, 경제성장 등 관련 키워드를 적용합니다.
- 영어·한국어·일본어 키워드를 활용해 관련 경제 발표를 선별합니다.
- URL 정규화, 추적 파라미터 제거 및 중복 판별을 통해 동일 뉴스 저장을 방지합니다.
- 비정상 응답, 날짜 오류 및 출처별 수집 실패를 구분하고 로그에 기록합니다.
- 출처, 분석 상태, 시작·종료 날짜(KST)로 필터링하고 조회 결과를 페이지당 10건씩 제공합니다.

### 5.4 AI 개별 경제 뉴스 분석

수집과 AI 분석은 분리된 단계입니다. 뉴스가 RSS에 공개되어 있다는 이유만으로 본문을 무조건 AI에 전달하지 않습니다.

1. 출처 및 공식 문서 URL, AI 이용 허용 정책을 검증합니다.
2. 지원되는 HTML·PDF에서 필요한 본문을 추출하고 입력 크기 등을 제한합니다.
3. 허용된 자료를 Gemini에 전달해 한국어 제목, 요약, 엔화 영향, 분석 근거, 키워드 등을 생성합니다.
4. Pydantic 스키마와 추가 검증을 적용한 후 결과를 저장합니다.
5. 원문에서 주요 경제 이벤트로 판단한 정보는 이벤트 날짜와 함께 저장합니다.

| 엔화 영향 | 의미 |
| --- | --- |
| STRONG | 엔화 강세 방향으로 작용할 수 있는 요인 |
| WEAK | 엔화 약세 방향으로 작용할 수 있는 요인 |
| NEUTRAL | 방향성에 중립적인 요인 |
| UNCERTAIN | 제공 자료만으로 영향 방향을 판단하기 어려운 경우 |

분석 상태를 대기·완료·실패·제외로 관리합니다. 분석 제외 뉴스도 원문 확인용 목록에는 표시할 수 있습니다.

**AI 이용 정책 및 안정성**

- Fed 통화정책 발표와 개별 허용 목록에 등록된 연설문을 대상으로 정책을 검증합니다.
- BOJ/BOK는 기본적으로 AI 분석 비활성화 상태입니다. 자료별 허용 목록 또는 이용 범위 확인 후의 별도 설정을 지원합니다. 코드의 허용 규칙 자체가 자료 이용 권한을 보장하는 것은 아닙니다.
- 공식 호스트·리다이렉트·문서 형식 및 다운로드 크기 등을 검증합니다.
- 프롬프트에서 자료에 없는 사실이나 수치 생성, 확정적 미래 환율 판단을 제한합니다.
- 일별 AI 요청 예산은 KST 기준 최대 12회 **시도 예약량**입니다. 개별 분석은 최대 10회 예약, 브리핑을 위해 2회를 확보하고 호출 전 최대 2회의 시도를 예약합니다.
- 실제 한 번만 호출했더라도 예약량을 반환하지 않습니다. 이는 외부 API 한도가 아닌 프로젝트 내부 보호 정책입니다.
- 개별 분석은 배치당 최대 5건으로 제한하고 FileLock과 DB의 원자적 예산 갱신으로 중복 실행 및 요청 초과를 제어합니다.

### 5.5 일별 AI 경제 브리핑

매일 오전 9시(KST)를 기준으로 직전 24시간에 발표된 저장 뉴스 중 분석이 허용되고 완료된 뉴스를 이용합니다.

```text
전일 09:00 (포함) ───────────── 당일 09:00 (미포함)
        뉴스 수집 → 개별 AI 분석 → 종합 브리핑 생성
```

- 제목, AI 종합 경제 동향, 주요 키워드 및 분석에 사용된 뉴스 목록을 제공합니다.
- 강세·약세·중립·불확실 건수는 저장된 개별 분석 결과를 집계합니다.
- 날짜별 브리핑 이력과 상세 화면에서 분석에 사용된 원자료를 확인할 수 있습니다.
- 수집 또는 분석이 불완전한 경우 종합 브리핑 생성을 중단하는 흐름을 적용합니다.
- 브리핑 집계 건수는 환율 상승·하락 확률이 아닙니다.

### 5.6 환율 통계 분석

선택 기간의 Frankfurter 일별 환율 데이터를 기반으로 통계 지표를 계산하고 시각화합니다. 1개월·3개월·6개월·1년·5년을 선택할 수 있습니다.

| 분석 기법 | 계산 기준 | 사용자에게 제공하는 의미 |
| --- | --- | --- |
| 기술통계 | 평균, 중앙값, 최솟값·최댓값, 표본표준편차 | 환율 수준 및 평균 주변의 분산 정도 |
| 기간 변화율 | (마지막 환율 ÷ 첫 환율 − 1) × 100 | 선택 기간의 시작과 끝을 비교한 등락 |
| 단순 이동평균 | 최근 5·20·60개 관측값의 평균 | 일시적인 등락을 완화해 단기·중장기 흐름 비교 |
| 관측일별 변화율 | (현재 환율 ÷ 직전 관측 환율 − 1) × 100 | 상승·하락의 크기를 관측일별로 확인 |
| 연율화 변동성 | 일별 로그 변화율의 표본표준편차 × √365 | 과거 일별 변동 폭을 연간 기준으로 환산 |
| 이동 변동성 | 최근 20·60개 연속 달력일 로그 변화율 | 단기 및 상대적으로 장기의 변동성 변화 |
| 히스토그램 | Sturges 규칙 기반 환율 구간별 빈도 | 환율이 자주 관측된 가격 구간 |
| 상자그림 / IQR | 사분위수와 1.5 IQR 경계 | 환율 분포 및 통계적으로 특이한 관측값 후보 |

로그 변화율은 자연로그를 사용하며 백분율 단위로 계산합니다. 표본표준편차의 자유도는 n−1입니다.

```text
일별 로그 변화율(%) = ln(현재 환율 / 직전 환율) × 100
IQR = Q3 − Q1
이상치 후보 경계 = [Q1 − 1.5 × IQR, Q3 + 1.5 × IQR]
```

**데이터 전처리 및 분석 품질**

- 날짜와 환율의 유효성을 확인하고 양수인 유한 환율만 사용합니다.
- 관측값을 날짜 오름차순으로 정렬하고 중복 날짜를 검증합니다.
- 선택 기간 이전의 실제 관측값을 최대 60개 불러와 이동평균 및 이동 변동성 계산에 활용한 뒤, 선택 기간만 반환합니다.
- 누락 날짜의 환율을 임의로 생성하거나 보간하지 않습니다.
- 관측 간격이 1일이 아닌 변화율을 일별 변동성 계산에 사용하지 않습니다. 연속 달력일 조건을 만족하지 않는 구간의 연율화 값은 표시하지 않습니다.
- 유효 관측 수, 잘못된 날짜·환율, 평일·주말 미관측, 최초·마지막 관측일, 선행 관측값 등의 품질 정보를 제공합니다. 평일 미관측에는 공휴일이 포함될 수 있으므로 수집 실패로 단정하지 않습니다.
- IQR 이상치 후보는 데이터 오류로 단정하지 않으며 원본 데이터에서 제거하지 않습니다.

**통계분석 종합 해석**

수치와 전문 용어만 보여주는 대신, 실제 계산값을 기반으로 환율 수준, 이동평균의 상대적 위치, 변화율, 변동성, 분포 및 이상치의 의미를 한국어 문장으로 설명합니다. 전체 분석 요약과 그래프별 해석을 함께 제공하며, 분석 기간을 변경하면 해석도 갱신됩니다.

해석은 기존 통계 결과에 대한 JavaScript 기반 규칙형 설명입니다. Gemini를 추가 호출하거나 미래 환율을 예측하는 기능이 아닙니다.

### 5.7 경제 이벤트와 환율 변화 비교

분석 허용·완료 상태이며 주요 이벤트로 분류된 뉴스의 날짜를 환율 그래프에 세로선으로 표시합니다.

- 이벤트 선택 시 관련 뉴스와 관측값을 확인할 수 있습니다.
- 선택 기간 내 이벤트 이전·당일·이후의 실제 환율을 매칭합니다. 이벤트 날짜와 7일을 초과해 떨어진 관측값은 사용하지 않습니다.
- 관측값이 존재하는 구간의 변화율만 비교하며 날짜를 임의로 이동하거나 환율을 보간하지 않습니다.
- 뉴스 발생과 환율 변화의 시간상 관계를 확인하는 기능이며 인과관계를 검증하는 분석은 아닙니다.

## 6. 데이터베이스 설계

주요 기능에서 사용하는 엔티티와 실제 관계를 요약했습니다. Django 기본 인증 관련 테이블 및 일부 관리 필드는 생략했습니다.

```mermaid
erDiagram
    USER ||--o{ TRANSACTION : records
    DAILY_BRIEFING }o--o{ NEWS : includes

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
        datetime observed_at
        datetime collected_at
        string source
    }
    NEWS {
        bigint id PK
        string title
        string title_ko
        text summary
        string category
        string source
        string source_url UK
        datetime published_at
        string impact
        text analysis
        boolean analysis_allowed
        string analysis_status
        json keywords
        date event_date
        boolean is_key_event
    }
    DAILY_BRIEFING {
        bigint id PK
        date briefing_date UK
        string title
        text summary
        json keywords
        datetime period_start
        datetime period_end
        int news_count
        int strong_count
        int weak_count
        int neutral_count
        int uncertain_count
        datetime generated_at
    }
    AI_REQUEST_BUDGET {
        bigint id PK
        date day UK
        int reserved_attempts
    }
```

- User와 Transaction의 1:N 관계로 거래를 사용자별로 분리합니다.
- DailyBriefing과 News 사이의 M:N 관계로 브리핑에 포함된 원자료를 추적합니다.
- 시장 환율은 (source, observed_at) 복합 유일 제약을 적용합니다.
- 환율·거래량에 양수 제약, 거래 유형에 허용값 제약을 적용합니다.
- 거래 테이블에 사용자·거래 일시 복합 인덱스를 설정합니다.
- 환율과 이벤트의 결합은 날짜 기반 분석 처리이며, 두 테이블 사이에 별도의 외래키 관계를 설정하지 않습니다.

## 7. 자동 수집 및 실행 안정성

| 작업 | 실행 주기 (KST) | 역할 |
| --- | --- | --- |
| 시장 환율 수집 | 2분마다 | 최신 시장 관측값 저장 |
| 일별 환율 갱신 | 매일 09:05 | 전일까지 최근 7일 일별 환율 갱신 |
| RSS 뉴스 수집 | 30분마다 | 관련 뉴스 수집 및 중복 제거 |
| 일별 AI 작업 | 매일 09:00 | 뉴스 수집 → 개별 분석 → 브리핑 생성 |
| 화면 자동 조회 | 30초마다 | DB의 최신 환율·투자 평가정보 갱신 |

스케줄러 작업은 동시 실행 수를 제한하고 작업 후 DB 연결을 정리합니다. 시장 환율 수집 중 주요 인증·권한·요청 한도 관련 오류가 발생하면 해당 작업을 일시 정지합니다. 수집 실패 시 이전 저장 데이터와 최신성 상태를 이용하여 화면에 안내합니다.

## 8. 포트폴리오 시연 모드

실제 경제 뉴스나 AI API 호출 여부에 영향을 받지 않고 뉴스 분석 기능을 시연할 수 있도록 별도 환경을 구성했습니다.

| 항목 | 일반 실행 | 포트폴리오 시연 |
| --- | --- | --- |
| 설정 | config.settings | config.settings_demo |
| 데이터베이스 | db.sqlite3 | db_demo.sqlite3 |
| 뉴스·브리핑 | 수집 및 분석 결과 | 명시적으로 표시된 가상 샘플 |
| AI API | 설정과 이용 정책에 따라 호출 | 시연 데이터 생성 시 호출하지 않음 |
| 거래 체험 | 읽기 전용 샘플 계정 지원 | 동일한 체험 계정 별도 생성 |

시연용 데이터는 다음과 같습니다.

| 샘플 데이터 | 수량 |
| --- | ---: |
| 전체 뉴스 | 250건 |
| 분석 완료 | 245건 (강세 50건, 약세 57건, 중립 59건, 불확실 79건) |
| 분석 대기 / 제외 | 3건 / 2건 |
| 일별 브리핑 | 최근 90일 기준 90건 |
| 주요 경제 이벤트 | 20건 |
| 엔화 투자 기록 | 3건 |

시연 모드 상단 안내와 가상 뉴스 출처 표시를 통해 실제 경제기관 발표 및 실제 Gemini 응답과 구분합니다. 기사·브리핑 제목에는 별도의 샘플 접두사를 붙이지 않습니다. 최신 7일은 개별 작성한 기사·브리핑을 사용하고, 이전 기간은 작성된 가상 경제 시나리오를 조합하여 날짜별 영향 분포와 기사를 다양하게 구성합니다. 샘플 뉴스에는 실제 원문으로 연결되는 공개 URL을 부여하지 않습니다. 날짜는 실행 시점의 브리핑 기준 시각을 기준으로 생성하며 재실행해도 데이터가 중복 누적되지 않도록 구성했습니다.

오전 9시 이전에 시연 데이터를 생성하면 가장 최근에 종료된 전일 9시 기준 브리핑이 생성되므로 지난 브리핑 목록에서 확인할 수 있습니다.

시연 명령은 전용 설정 및 DB 파일을 확인하며 실제 뉴스·브리핑이 섞여 있을 경우 생성을 중단합니다. 실제 수집한 환율만 별도로 복사해 가상 뉴스와 함께 표시할 수 있습니다.

로그인 화면의 '체험 계정으로 시작하기' 버튼을 통해 회원가입 없이 기능을 조회할 수 있습니다. 공유 체험 계정의 투자 데이터 변경은 서버에서 제한합니다.

## 9. 프로젝트 구조

```text
JPY-Insight/
├── accounts/             # 회원 인증, 체험 계정
├── dashboard/            # 통합 대시보드
├── exchange/             # 환율 API 연동, 수집, 조회, 스케줄러
│   ├── clients/
│   ├── management/commands/
│   ├── models.py
│   └── services.py
├── portfolio/            # 매수·매도 관리 및 손익 계산
│   ├── forms.py
│   ├── models.py
│   ├── presentation.py
│   └── services.py
├── news/                 # RSS, 문서 수집, AI 분석, 브리핑
│   ├── management/commands/
│   ├── analysis_policy.py
│   ├── analysis_services.py
│   ├── ai_budget.py
│   ├── ai_client.py
│   ├── ai_schemas.py
│   ├── briefing_services.py
│   ├── pdf_parser.py
│   └── prompts.py
├── analytics/            # 환율 통계 분석
│   ├── data_loader.py
│   ├── preprocessing.py
│   ├── descriptive.py
│   ├── moving_average.py
│   ├── returns.py
│   ├── volatility.py
│   ├── distribution.py
│   ├── events.py
│   └── services.py
├── config/
│   ├── settings.py
│   ├── settings_demo.py
│   └── urls.py
├── templates/            # Django HTML 템플릿
├── static/               # CSS, JavaScript, 뉴스 이미지
├── scripts/              # 데이터·기능 검증 스크립트
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

현재 제공하는 기능 중심의 구조입니다. 마이그레이션, 테스트 등 일부 파일 및 화면에서 사용하지 않는 모듈은 생략했습니다.

## 10. 설치 및 실행

Windows PowerShell 기준으로 `manage.py`가 있는 프로젝트 루트에서 실행합니다.

### 10.1 가상환경 및 패키지

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

### 10.2 환경변수

```powershell
Copy-Item .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

생성된 비밀키를 `.env`의 `DJANGO_SECRET_KEY`에 설정합니다.

| 환경변수 | 설명 |
| --- | --- |
| DJANGO_SECRET_KEY | Django 비밀키 (필수) |
| DJANGO_DEBUG | 로컬 개발 시 True |
| DJANGO_ALLOWED_HOSTS | localhost,127.0.0.1 |
| DJANGO_CSRF_TRUSTED_ORIGINS | 필요한 경우 신뢰할 Origin 설정 |
| TWELVE_DATA_API_KEY | 시장 환율 외부 수집 시 필요 |
| GEMINI_API_KEY | 실제 AI 분석 시 필요 |
| GEMINI_MODEL | 사용 가능한 Gemini 모델 ID |
| BOJ_AI_ENABLED / BOK_AI_ENABLED | 기본값 false, 이용 범위를 확인한 경우에만 설정 변경 |

실제 비밀키와 API 키를 Git에 포함하지 않습니다. 제공처의 네트워크 접근 상태, 이용 권한 및 요청 한도에 따라 실제 수집·분석 가능 여부가 달라질 수 있습니다.

### 10.3 일반 모드 초기 설정

```powershell
python manage.py migrate
python manage.py check
python manage.py create_demo_user

python manage.py collect_daily_rates --years 5
python manage.py collect_market_rate
python manage.py collect_news
```

Twelve Data 키가 없는 경우 시장 환율 수집 명령은 생략할 수 있습니다. 이때 저장된 시장 환율이 없다면 해당 값은 미제공 상태로 표시됩니다.

별도 터미널 3개에서 가상환경을 활성화한 후 각각 실행합니다.

| 터미널 | 명령어 |
| --- | --- |
| 웹 서버 | `python manage.py runserver` |
| 환율 수집 | `python manage.py run_exchange_scheduler` |
| 뉴스 수집 및 AI 작업 | `python manage.py run_news_scheduler` |

브라우저에서 <http://127.0.0.1:8000/> 에 접속합니다. 스케줄러는 실행 중인 동안에만 작동하며 PC 종료·절전 시 자동 수집은 중단됩니다.

### 10.4 시연 모드 실행 (포트폴리오 권장)

시연 모드에는 실제 AI API 키가 필요하지 않습니다. Django 비밀키와 기본 패키지 설치는 필요합니다.

일반 DB에 수집된 환율이 있다면 환율 테이블만 내보냅니다. 일반 DB가 없다면 앞 단계에서 마이그레이션 및 일별 환율 수집을 먼저 진행할 수 있습니다.

```powershell
python manage.py dumpdata exchange.DailyExchangeRate exchange.MarketExchangeRate --output demo_rates.json
```

시연 전용 DB를 초기화합니다.

```powershell
python manage.py migrate --settings=config.settings_demo
python manage.py loaddata demo_rates.json --settings=config.settings_demo
python manage.py create_demo_user --settings=config.settings_demo
python manage.py create_demo_news --settings=config.settings_demo
python manage.py runserver --settings=config.settings_demo
```

복사할 환율이 없는 경우 dumpdata 및 loaddata 단계는 생략할 수 있지만 환율 그래프와 투자 평가에 사용할 관측값은 표시되지 않습니다.

**시연 모드에서는 실제 뉴스 수집 및 AI 분석 스케줄러를 실행하지 않습니다.** 일반 DB와 시연 DB를 혼용하지 않도록 설정을 명시합니다. 시연 DB, 환율 복사 파일, 실제 DB는 Git에서 제외합니다.

### 10.5 수동 명령어

일반 모드에서 필요한 데이터 작업만 개별적으로 실행할 수 있습니다.

```powershell
# 특정 기간의 일별 환율 수집
python manage.py collect_daily_rates --start-date 2025-01-06 --end-date 2025-01-10

# 일본은행 RSS 수집
python manage.py collect_news --source BOJ

# 허용된 뉴스 개별 AI 분석 (외부 호출 가능)
python manage.py analyze_news --limit 1

# 실패한 뉴스 재분석
python manage.py analyze_news --retry-failed

# 가장 최근 종료된 분석 기간의 브리핑 생성
python manage.py generate_briefing

# 특정 날짜 브리핑 생성 (이미 종료된 기간)
python manage.py generate_briefing --date 2026-12-16
```

## 11. 주요 URL 및 API

| Method | URL | 설명 |
| --- | --- | --- |
| GET | `/` | 대시보드 |
| GET/POST | `/accounts/login/` | 로그인 |
| GET/POST | `/accounts/signup/` | 회원가입 |
| POST | `/accounts/demo/` | 체험 계정 로그인 |
| GET | `/exchange/` | 환율 조회 및 계산기 |
| GET | `/exchange/api/latest/` | 최신 시장 환율 및 등락 |
| GET | `/exchange/api/history/?period=1m` | 기간별 일별 환율 및 요약 |
| GET | `/exchange/api/short-history/?period=1d` | 당일 시장 또는 1주 일별 환율 |
| GET | `/portfolio/` | 투자 거래 내역 |
| GET/POST | `/portfolio/create/` | 거래 등록 |
| GET/POST | `/portfolio/<id>/edit/` | 거래 수정 |
| GET/POST | `/portfolio/<id>/delete/` | 삭제 확인 및 POST 삭제 |
| GET | `/portfolio/api/summary/` | 로그인 사용자 투자 현황 |
| GET | `/news/` | 뉴스 목록 및 오늘의 브리핑 |
| GET | `/news/briefings/` | 브리핑 이력 |
| GET | `/news/briefings/<YYYY-MM-DD>/` | 일별 브리핑 상세 |
| GET | `/analytics/` | 환율 통계 분석 |
| GET | `/analytics/api/overview/?period=1y` | 통계 분석 JSON 결과 |

환율과 뉴스는 공통 데이터로 제공하고 개인 투자 기록은 로그인 사용자별로 제한합니다. 페이지와 내부 데이터 API는 인증 기반으로 접근을 제어합니다.

## 12. 테스트 및 검증

```powershell
python manage.py check
python manage.py test
```

**최종 로컬 테스트 결과 (2026-12-18, 전체 저장소 기준)**

```text
Ran 850 tests in 46.695s

OK (skipped=1)
```

| 결과 | 개수 |
| --- | ---: |
| 전체 테스트 | 850 |
| 통과 | 849 |
| 건너뜀 | 1 |
| 실패 및 오류 | 0 |

위 결과는 개발 완료 시 실제 로컬 환경에서 실행한 전체 테스트 결과이며, 이후 시연 데이터 90일 확장 변경에 대한 테스트 결과는 포함하지 않습니다. 변경 후에는 아래 명령으로 시연 데이터 테스트를 다시 실행합니다.

```powershell
python manage.py test news.test_demo_news
```

전체 실행 수에는 현재 사용자 화면에서 제공하지 않는 내부 모듈의 테스트도 포함됩니다.

주요 검증 범위:

| 영역 | 검증 항목 |
| --- | --- |
| 회원·투자 관리 | 인증, 체험 계정 제한, 다른 사용자 접근 방지, 초과 매도, 거래 수정·삭제, 원가 및 손익 |
| 환율 수집·조회 | API 오류, 유효값과 시각 검증, 중복 저장, 조회 기간 및 최신성 상태 |
| 뉴스 수집 | RSS 필터, 날짜·URL 정규화, 중복 제거, 부분 실패 |
| AI 분석·브리핑 | 출처 정책, 문서 검증, 스키마, 재시도·요청 예산, 브리핑 기간 및 집계 |
| 통계 분석 | 결측·잘못된 관측값, 이동평균, 변화율, 변동성, 히스토그램, IQR, 이벤트 매칭 |
| 시연 데이터 | 전용 DB 보호, 데이터 건수, 분류 및 브리핑 기간, 반복 실행 시 중복 방지 |

## 13. 프로젝트를 통해 구현한 기술적 역량

| 역량 | 프로젝트 적용 |
| --- | --- |
| Data Engineering | 외부 API·RSS 기반 ETL, 데이터 정규화, 중복 제어, 스케줄링 |
| Statistical Analysis | 기술통계, 이동평균, 변화율, 변동성, 분포 및 이상치 후보 분석 |
| Data Visualization | 기간별 그래프, 이벤트 연결, 분석 지표와 한국어 해석 제공 |
| AI Application | 허용 문서 기반 분석, 정형 응답 검증, 영향 분류 및 일별 종합 |
| Data Quality & Reliability | 누락값 정책, 실제 관측값 기반 처리, 최신성 표시, 요청 예산 및 오류 처리 |
| Software Engineering | 모듈별 서비스 구조, 사용자 데이터 격리, 트랜잭션, 자동화 테스트, 시연 환경 분리 |

## 14. 분석의 한계 및 유의 사항

- 본 프로젝트는 개인 학습 및 포트폴리오 목적으로 개발한 로컬 실행형 웹 애플리케이션입니다.
- 외부 환율 데이터는 실제 은행의 환전 가능 가격과 다를 수 있으며 수수료·세금·환율 우대는 반영하지 않습니다.
- AI 뉴스 분석은 허용된 자료 범위의 참고 정보이며, 생성 결과에 오류가 있을 수 있습니다.
- 통계 분석은 과거 관측값을 설명합니다. 경제 이벤트와 환율 변화 사이의 인과관계 또는 미래 방향을 확정하지 않습니다.
- 포트폴리오 시연용 뉴스·AI 요약·브리핑·경제 이벤트는 실제 발표나 실제 AI 호출 결과가 아닌 가상 사례입니다.
- 실제 데이터의 다운로드 및 처리 가능 여부는 제공기관의 이용 정책과 API 한도에 따릅니다.

---

**JPY Insight** — 환율 데이터 수집부터 정제, 통계적 해석, AI 경제 정보 분석 및 웹 시각화까지 하나의 흐름으로 구현한 개인 데이터 분석 프로젝트입니다.
