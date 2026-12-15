# JPY Insight

AI 및 시계열 분석 기반 엔화 투자 동향 분석 시스템

## 프로젝트 소개

엔화 환율 데이터를 수집하고 투자 손익 관리,
AI 경제 뉴스 분석, 통계 분석 및 환율 예측 기능을
제공하는 Django 기반 웹 애플리케이션입니다.

## 개발 목적

- Python 및 Django 기반 웹 서비스 개발
- 외부 API 연동 및 데이터 수집 자동화
- 통계 분석 및 시계열 예측 모델 구현
- 생성형 AI 기반 경제 이슈 분석

## 개발 환경

- Python 3.13
- Django 5.2 LTS
- SQLite
- HTML / CSS / JavaScript
- Bootstrap / Chart.js (예정)
- Pandas / NumPy / SciPy
- Statsmodels / Scikit-learn
- Gemini API
- APScheduler

## 외부 API

- Frankfurter API
- Twelve Data API
- Google Gemini API

## 주요 기능

- [x] 회원가입 및 로그인
- [x] 로그아웃 및 세션 관리
- [x] 체험용 계정
- [x] 사용자별 데이터 접근 제어 기반
- [x] 메인 대시보드 기본 화면
- [x] 보유 엔화 및 최근 투자 기록 조회
- [ ] 현재 및 과거 엔화 환율 조회
- [ ] 투자 기록 등록 및 수정·삭제
- [ ] 투자 손익 및 수익률 계산
- [ ] AI 경제 뉴스 분석
- [ ] 환율 통계 분석
- [ ] ARIMA 기반 환율 예측
- [ ] 예측 모델 성능 평가
- [ ] 목표 환율 알림

## 개발 진행 상황

- [x] DAY 01. 개발 환경 구축
- [x] DAY 02. DB 설계 및 회원 관리
- [x] DAY 03. 환율 API 연동
- [ ] DAY 04. 환율 시각화 및 대시보드
- [ ] DAY 05. 투자 포트폴리오 관리
- [ ] DAY 06. 경제 뉴스 수집
- [ ] DAY 07. AI 경제 뉴스 분석
- [ ] DAY 08. 환율 통계 분석
- [ ] DAY 09. ARIMA 기반 환율 예측
- [ ] DAY 10. 예측 모델 성능 평가
- [ ] DAY 11. 목표 환율 알림
- [ ] DAY 12. UI/UX 개선
- [ ] DAY 13. 통합 테스트 및 최적화
- [ ] DAY 14. 프로젝트 최종 정리

## 자동화 테스트

```bash
python manage.py test accounts portfolio dashboard exchange -v 2
```

| 테스트 대상 | 테스트 수 | 결과 |
|---|---:|---|
| Accounts | 11 | PASS |
| Portfolio | 5 | PASS |
| Dashboard | 5 | PASS |
| Exchange | 44 | PASS |
| Total | 65 | PASS |

- 테스트 실행일: 2026-12-15
- 전체 테스트: 65개
- 테스트 성공률: 100%
- 실행 시간: 1.898초
- 실패 및 오류: 0건

외부 API 호출은 unittest.mock을 활용하여 대체하고,
데이터베이스 테스트는 독립적인 SQLite 테스트 DB에서 수행합니다.

### 테스트 실행 방법

```powershell
python manage.py test accounts portfolio dashboard -v 2
```

### 주요 검증 항목

- 회원가입 입력값 및 중복 아이디 검증
- 비밀번호 해시 처리
- 세션 기반 로그인 및 로그아웃
- CSRF 보호
- 체험용 계정 및 중복 생성 방지
- 사용자별 투자 데이터 분리
- 보유 엔화 계산
- 비로그인 사용자 접근 제한
- 대시보드 캐싱 방지

## 체험용 계정

별도의 회원가입 없이 서비스를 이용할 수 있도록
체험용 계정과 샘플 투자 데이터를 제공합니다.

마이그레이션 적용 후 다음 명령어를 실행합니다.

```powershell
python manage.py create_demo_user
```

서버 실행 후 로그인 페이지에서
'체험 계정으로 시작하기' 버튼을 클릭합니다.

- 비밀번호 입력 없이 체험 로그인
- 샘플 투자 기록 3건 제공
- 보유 엔화 120,000엔
- 일반 회원과 투자 데이터 분리
- 읽기 전용 계정으로 설계
- 투자 기록 변경 제한은 투자 관리 기능 구현 시 적용 예정

### 환율 데이터 수집 및 관리

- Frankfurter API 기반 최근 5년간 일별 환율 수집
- Twelve Data API 기반 2분 주기 시장 환율 수집
- 연도별 분할 수집을 통한 장기간 데이터 처리
- 100 JPY 기준 KRW 환율 단위 통일
- Decimal 기반 환율 정밀도 관리
- Bulk Insert 및 Upsert를 통한 대량 데이터 저장
- Unique Constraint를 통한 중복 저장 방지
- Transaction 기반 데이터 무결성 관리
- UTC 기준 관측 시간 저장 및 KST 변환
- APScheduler 기반 자동 수집
- API 장애 발생 시 기존 저장 데이터 활용
- FRESH, STALE, UNAVAILABLE 상태 구분
- Logging 기반 수집 결과 및 오류 관리

## 환율 데이터 수집

### 과거 5년치 환율 수집

```bash
python manage.py collect_daily_rates
```

### 최근 1년치 환율 수집

```bash
python manage.py collect_daily_rates --years 1
```

### 특정 기간 환율 수집

```bash
python manage.py collect_daily_rates --start-date 2025-01-06 --end-date 2025-01-10
```

### 최신 시장 환율 수집

```bash
python manage.py collect_market_rate
```

### 환율 자동 수집 스케줄러 실행

```bash
python manage.py run_exchange_scheduler
```

- 시장 환율: 2분마다 수집
- 일별 환율: 매일 오전 9시 5분(KST) 갱신
- 최근 7일간 일별 환율 재수집
- Django 웹 서버와 독립적인 프로세스로 실행
- 스케줄러는 단일 프로세스로 실행
- Ctrl + C를 통한 정상 종료

### 데이터 이용 안내

실제 API 데이터는 데이터 제공자의 이용약관 및 허용 범위
내에서 개인 개발 목적으로 사용합니다.

외부 제출 및 공개 시에는 가상 시장 환율 데이터를 사용하며,
API Key와 로컬 데이터베이스는 저장소에 포함하지 않습니다.

## 개발 상태

현재 개발 진행 중입니다.

## Disclaimer

본 프로젝트는 학습 및 포트폴리오를 목적으로 개발하며,
제공하는 환율 정보와 분석 결과는 투자 참고용입니다.