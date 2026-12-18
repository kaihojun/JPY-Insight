"""Offline, repeatable seed for the isolated demo database only."""
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path
from random import Random
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from news.models import DailyBriefing, News

KST = ZoneInfo("Asia/Seoul")
# Reserved non-resolving domain and non-HTTP scheme: unique fixture identifiers.
# Existing news templates and analytics event serializer accept only HTTP(S) links.
URL_PREFIX = "ftp://demo.invalid/jpy-insight/news/"

# Fictional editorial fixtures. The demo banner and fictional source identify them.
# impact, region, category, headline, summary, interpretation, keywords
SAMPLES = [
    # Latest briefing: WEAK 3 / UNCERTAIN 1
    ("WEAK", "일본", "물가", "일본 소비자물가 상승세 둔화…추가 긴축 기대 약화",
     "에너지와 식료품 가격의 상승 압력이 완화되면서 소비자물가 상승세가 둔화됐다. 서비스 가격도 이전보다 완만하게 움직여 시장의 추가 금리 인상 기대가 낮아졌다.",
     "일본의 추가 금리 인상 기대가 후퇴하면 엔화 자산의 상대적 금리 매력이 약해질 수 있습니다. 다른 조건이 동일할 때 100엔당 원화 환율에 하락 압력으로 작용할 수 있는 요인입니다.",
     ["소비자물가", "서비스물가", "긴축 기대"]),
    ("WEAK", "일본", "통화정책", "일본 통화정책, 완화 기조 유지에 무게",
     "내수 회복의 지속성과 기업의 임금 인상 여력을 확인할 필요성이 제기됐다. 시장에서는 정책 정상화 속도가 예상보다 느려질 수 있다는 전망이 확대됐다.",
     "금리 정상화가 지연될 경우 한·일 상대 금리 차가 엔화에 불리하게 유지될 가능성이 있습니다. 다만 실제 정책 결정에 따라 영향은 달라집니다.",
     ["통화정책", "금리 정상화", "금리 차"]),
    ("WEAK", "한국", "금융시장", "국내 채권시장 외국인 자금 유입…원화 수요 회복",
     "국내 국채와 우량 채권에 대한 외국인 매수세가 이어졌다. 원화 표시 자산 수요가 확대되면서 외환시장에서 원화 매수 수요도 늘어나는 흐름을 보였다.",
     "원화 자산에 대한 수요 증가는 원화 강세 압력으로 이어질 수 있습니다. 엔화 자체의 가치가 유지되더라도 원화 대비 엔화 환율은 낮아질 수 있습니다.",
     ["국채", "외국인 자금", "원화 수요"]),
    ("UNCERTAIN", "미국", "외환시장", "달러 흐름 혼조…원화와 엔화 반응 엇갈려",
     "미국 통화정책에 대한 전망이 엇갈리는 가운데 달러 매수와 매도 수요가 동시에 확대됐다. 아시아 외환시장에서도 원화와 엔화의 움직임에 차이가 나타났다.",
     "달러 변동만으로 JPY/KRW 방향을 정할 수 없습니다. 원화와 엔화가 각각 얼마나 반응하는지 추가 확인이 필요하므로 영향은 불확실합니다.",
     ["달러", "외환시장", "수급"]),

    # Previous briefing: STRONG 2 / UNCERTAIN 2
    ("STRONG", "일본", "고용", "일본 기업 임금 인상 흐름 확대…정책 정상화 기대",
     "노동력 확보 경쟁으로 임금 인상 계획을 확대하는 기업이 늘었다. 임금 개선이 소비와 서비스 가격에 이어질 것이라는 기대도 함께 형성됐다.",
     "임금 상승이 지속되어 일본의 통화정책 정상화 기대를 높이면 엔화 자산의 매력이 개선될 수 있습니다. 이는 원화 대비 엔화 강세 요인입니다.",
     ["임금", "노동시장", "정책 정상화"]),
    ("STRONG", "일본", "외환시장", "엔화 매도 포지션 축소…매수 수요 유입",
     "외환시장 참가자들이 누적된 엔화 매도 포지션을 줄이는 흐름을 보였다. 금리 변화 가능성을 반영한 위험 관리 수요가 엔화 매수로 이어졌다.",
     "엔화 매도 포지션을 되돌리는 과정에서 엔화 매수 수요가 증가할 수 있습니다. 원화 수급에 큰 변화가 없다면 JPY/KRW 상승 요인입니다.",
     ["포지션", "외환 수급", "엔화 매수"]),
    ("UNCERTAIN", "한국", "물가", "국내 물가 둔화에도 근원물가 흐름은 혼재",
     "상품 가격 상승 압력은 줄었지만 일부 서비스 가격은 높은 흐름을 유지했다. 시장에서는 물가 안정 속도와 향후 금리 결정에 대한 해석이 갈렸다.",
     "상품 물가 둔화와 서비스 물가의 지속성이 한국 금리 기대에 상반된 영향을 줄 수 있어 원화 대비 엔화 방향을 판단하기 어렵습니다.",
     ["근원물가", "서비스 가격", "금리 기대"]),
    ("UNCERTAIN", "미국", "통화정책", "미국 금리 전망 엇갈려…물가와 고용 모두 주목",
     "물가 안정과 고용 둔화의 정도를 확인하려는 분위기가 형성됐다. 금융시장에서는 금리 인하 시점에 대해 서로 다른 전망이 나타났다.",
     "미국 금리 변화는 달러를 통해 양국 통화에 영향을 주지만 상대적 민감도는 다릅니다. 일본과 한국의 정책 기대를 함께 살펴야 합니다.",
     ["미국 금리", "고용", "물가"]),

    # STRONG 1 / NEUTRAL 2
    ("STRONG", "일본", "금융시장", "일본 국채 수익률 상승…엔화 자산 관심 확대",
     "정책금리 전망 변화에 따라 일본 중장기 국채의 수익률이 상승했다. 금융시장에서는 일본 채권의 상대적인 투자 매력에 대한 관심이 늘었다.",
     "일본 자산에 대한 수요가 엔화 수요로 이어진다면 원화 대비 엔화 강세 요인이 될 수 있습니다.",
     ["국채금리", "채권시장", "엔화 수요"]),
    ("NEUTRAL", "한국", "경제성장", "국내 성장 전망 유지…수출과 소비 회복세 점검",
     "수출 회복세와 내수의 완만한 개선을 반영한 기존 성장 전망이 유지됐다. 새로운 정책 변화나 전망 조정은 제시되지 않았다.",
     "기존 기대에서 벗어난 정보가 제한적이므로 추가적인 원화 또는 엔화 방향성은 중립적으로 판단합니다.",
     ["경제성장", "수출", "내수"]),
    ("NEUTRAL", "미국", "고용", "미국 고용 증가세, 시장 예상 범위 유지",
     "고용 증가 폭이 시장 예상 범위에 머물렀으며 실업률의 변화도 제한적이었다. 고용시장에 대한 기존 평가를 크게 바꿀 요인은 나타나지 않았다.",
     "기존 정책금리 기대를 크게 변화시킬 새로운 정보가 제한적이므로 JPY/KRW에 대한 추가 영향은 중립적입니다.",
     ["고용", "실업률", "시장 예상"]),

    # WEAK 1 / NEUTRAL 1 / UNCERTAIN 1
    ("WEAK", "일본", "경제성장", "일본 내수 회복 지연…금리 정상화 전망 후퇴",
     "가계 소비의 회복 속도가 예상보다 더딘 가운데 기업 투자 심리도 신중한 흐름을 보였다. 금융시장의 추가 금리 인상 기대가 일부 후퇴했다.",
     "일본 성장 전망 약화가 긴축 기대 감소로 연결되면 엔화 매수 유인이 줄어들 수 있습니다.",
     ["내수", "소비", "성장 전망"]),
    ("NEUTRAL", "일본", "재정정책", "일본 기존 예산 집행 일정 재확인",
     "기존에 공표된 재정 사업의 집행 일정이 다시 정리됐다. 추가 지출 규모나 신규 국채 발행 계획에는 변화가 없었다.",
     "재정정책의 방향과 규모에 새로운 변화가 없으므로 환율에 대한 추가 영향은 제한적입니다.",
     ["재정정책", "예산", "국채"]),
    ("UNCERTAIN", "한국", "금융시장", "국내 주식·채권 자금 흐름 상반",
     "외국인 주식 매도세와 채권 매수세가 동시에 나타났다. 자산별로 자금 흐름이 달라 원화 수급에 대한 시장 평가가 엇갈렸다.",
     "채권 유입에 따른 원화 매수와 주식 유출에 따른 원화 매도 압력이 상충하므로 엔화 상대 방향을 단정하기 어렵습니다.",
     ["외국인 자금", "채권", "주식"]),

    # STRONG 2
    ("STRONG", "한국", "통화정책", "국내 금리 인하 기대 확대…한·일 금리 차 주목",
     "물가 안정과 내수 개선 필요성이 부각되면서 국내 정책금리 인하 가능성에 대한 논의가 확대됐다. 시장에서는 양국 금리 차의 변화에 주목했다.",
     "한국 금리 기대가 낮아지고 일본 금리 기대가 유지될 경우 상대적인 금리 변화가 엔화에 유리하게 작용할 수 있습니다.",
     ["한국 금리", "금리 인하", "금리 차"]),
    ("STRONG", "일본", "물가", "일본 서비스 물가 상승세 지속…임금 영향 주목",
     "인건비 상승을 반영한 서비스 가격 조정이 이어졌다. 일시적인 상품 가격보다 임금과 서비스 물가의 지속성에 대한 시장 관심이 커졌다.",
     "지속적인 서비스 물가 상승이 통화정책 정상화 기대를 강화할 경우 엔화 수요가 상대적으로 확대될 수 있습니다.",
     ["서비스 물가", "임금", "인플레이션"]),

    # WEAK 1 / NEUTRAL 1
    ("WEAK", "한국", "경제성장", "국내 수출 전망 개선…원화 자산 관심 회복",
     "주요 수출 품목의 수요 개선 전망으로 국내 성장 기대가 높아졌다. 수출기업 실적과 원화 자산에 대한 시장 관심도 함께 늘었다.",
     "수출대금 환전과 원화 자산 수요가 실제 원화 매수로 이어진다면 원화 대비 엔화 약세 요인이 될 수 있습니다.",
     ["수출", "성장 기대", "원화"]),
    ("NEUTRAL", "미국", "금융시장", "금융시장 운영 절차 안내…정책 조건 변화 없어",
     "금융시장 운영과 관련된 기존 절차와 일정이 재안내됐다. 정책금리나 유동성 공급 조건을 변경하는 내용은 포함되지 않았다.",
     "새로운 금리나 통화 수급 충격이 확인되지 않아 엔화 영향은 중립적으로 분류합니다.",
     ["시장 운영", "유동성", "금융시장"]),

    # NEUTRAL 1 / UNCERTAIN 1
    ("NEUTRAL", "일본", "고용", "일본 노동시장 안정적 흐름…고용 여건 유지",
     "기업의 채용 수요와 구직 여건이 기존 수준에서 크게 벗어나지 않았다. 노동시장의 전반적인 평가도 유지됐다.",
     "새로운 임금이나 정책 전망의 변화가 제한적이므로 엔화 방향에 대한 추가적인 정보는 중립적입니다.",
     ["노동시장", "고용", "채용"]),
    ("UNCERTAIN", "한국", "재정정책", "재정지출 확대 기대와 국채 공급 부담 공존",
     "경기 지원을 위한 재정지출 확대 가능성이 논의됐다. 동시에 재원 조달에 필요한 채권 공급 증가가 금융시장에 미칠 영향에도 관심이 모였다.",
     "성장 기대 개선과 채권 공급 증가에 따른 금리 변화가 서로 다른 경로로 원화에 영향을 줄 수 있어 상대 환율의 방향은 불확실합니다.",
     ["재정지출", "국채 공급", "성장 기대"]),
]

GROUP_SIZES = (4, 4, 3, 3, 2, 2, 2)
EVENT_INDICES = {0, 4, 8, 14, 16}

# Handwritten editorial briefings, not AI responses. Same ordering as GROUP_SIZES.
BRIEFINGS = [
    ("일본 긴축 기대 약화와 원화 수요 회복",
     "일본의 소비자물가 상승세가 완화되고 완화적 통화정책 유지 전망이 확대되면서 엔화 자산의 상대적 금리 매력이 약화될 가능성이 나타났다. 여기에 국내 채권시장으로의 외국인 자금 유입은 원화 수요를 뒷받침하는 요인으로 작용할 수 있다. 다만 미국 달러의 방향과 원화·엔화의 상대적인 반응은 엇갈리고 있어 실제 환율 하락을 단정하기는 어렵다."),
    ("일본 임금 상승과 엔화 매수 수요 확대",
     "일본 기업의 임금 인상 흐름과 엔화 매도 포지션 축소가 엔화 수요를 뒷받침하는 요인으로 나타났다. 임금과 물가의 지속적인 개선은 통화정책 정상화 기대에도 영향을 줄 수 있다. 한편 국내 근원물가와 미국 금리 전망은 해석이 엇갈려 한·일 금리 기대와 외환 수급을 함께 살펴볼 필요가 있다."),
    ("일본 국채 수익률 상승과 주요 경제 전망 유지",
     "일본 국채 수익률 상승은 일본 자산의 상대적 매력을 높일 수 있는 요인이다. 한국 성장 전망과 미국 고용 지표는 기존 시장 예상에서 크게 벗어나지 않아 추가적인 정책 기대 변화는 제한적이다. 일본 자산 수요가 실제 엔화 수요로 이어지는지가 주요 관찰 대상이다."),
    ("일본 내수 회복 지연과 국내 자금 흐름 혼조",
     "일본 내수 회복이 지연되면서 추가적인 금리 정상화 기대가 약해질 가능성이 있다. 기존 일본 예산 집행 일정에는 새로운 변화가 없었으며 한국의 주식·채권 자금 흐름은 서로 다른 방향으로 나타났다. 엔화 약세 요인이 일부 확인되지만 원화 수급의 순효과는 불확실하다."),
    ("한·일 정책금리 기대 변화와 일본 서비스 물가 상승",
     "한국의 금리 인하 기대와 일본 서비스 물가 상승세가 맞물리면서 양국의 상대 금리 전망에 관심이 집중됐다. 일본 긴축 기대가 유지되고 한국의 금리 기대가 낮아질 경우 엔화의 상대적인 금리 매력이 높아질 수 있다. 향후 실제 정책 결정과 물가 흐름을 확인해야 한다."),
    ("국내 수출 전망 개선과 원화 수요 회복 가능성",
     "국내 수출 전망 개선은 원화 자산 수요 확대 가능성을 높이는 요인이다. 미국 금융시장 운영 안내에는 정책 조건을 바꾸는 새로운 내용이 없어 추가적인 달러 변동 신호로 보기 어렵다. 원화 수요 변화가 엔화 환율에도 영향을 미칠 수 있다."),
    ("일본 고용 안정과 국내 재정정책 불확실성",
     "일본 노동시장은 기존 흐름을 유지해 새로운 금리 기대 변화가 제한적이다. 한국의 재정지출 확대 기대와 국채 공급 부담은 성장과 금리에 서로 다른 영향을 미칠 수 있다. 양국 통화정책과 자금 흐름에서 보다 구체적인 정보가 확인될 때까지 엔화 방향은 판단하기 어렵다."),
]


# Additional fictional economic storylines for the longer history.
EXTRA_SAMPLES = [
    ("STRONG", "일본", "통화정책", "일본 금융정책 정상화 논의 확대",
     "물가 목표 달성 가능성과 임금 흐름을 중심으로 완화 정책 조정 논의가 확대됐다.",
     "일본의 정책금리 인상 기대가 커지면 엔화 보유의 상대적 금리 매력이 높아질 수 있습니다.", ["금리", "정상화"]),
    ("STRONG", "일본", "경제성장", "일본 소비 회복세 개선…경기 전망 상향 관심",
     "가계의 실질 구매력 회복과 서비스 소비 개선이 내수 전망을 뒷받침했다.",
     "내수 회복이 정책 정상화 기대를 지지하면 원화 대비 엔화에 강세 압력이 생길 수 있습니다.", ["소비", "경제성장"]),
    ("STRONG", "한국", "물가", "국내 물가 상승 압력 완화…완화 정책 기대",
     "상품 가격 상승률이 완만해지고 물가 전망에 대한 우려도 일부 줄었다.",
     "한국 금리 인하 기대가 커질 경우 한·일 상대 금리 차가 엔화에 유리해질 수 있습니다.", ["물가", "금리 인하"]),
    ("STRONG", "일본", "외환시장", "일본 기업 해외자금 환류 수요 확대",
     "해외 사업에서 발생한 자금의 국내 환류를 검토하는 기업들이 늘면서 외환시장 관심이 확대됐다.",
     "해외자금이 실제 엔화로 환전될 경우 상대적인 엔화 매수 수요가 증가할 수 있습니다.", ["자금 환류", "엔화 매수"]),
    ("STRONG", "일본", "금융시장", "일본 채권 수요 다변화…국내 자산 관심",
     "장기적인 자산 배분을 재검토하는 투자자들의 일본 채권에 대한 관심이 높아졌다.",
     "일본 채권 매입 관련 환전 수요가 증가한다면 엔화에 강세 압력이 발생할 수 있습니다.", ["채권", "자산 배분"]),
    ("STRONG", "한국", "경제성장", "국내 소비 회복 속도 둔화…성장 기대 조정",
     "내수 소비의 회복 속도가 당초 기대보다 더딘 가운데 성장 전망에 대한 시장 평가가 조정됐다.",
     "한국의 성장 및 금리 기대가 동시에 낮아지면 상대적으로 엔화가 강해질 수 있습니다.", ["내수", "성장 전망"]),
    ("STRONG", "일본", "고용", "일본 서비스업 인력 수요 증가…임금 부담 확대",
     "서비스업의 인력 부족이 이어지면서 임금 인상과 인력 확보 비용이 주요 관심사로 부각됐다.",
     "임금 상승이 서비스 물가와 정책금리 전망을 지지하면 엔화 강세 요인이 될 수 있습니다.", ["인력 부족", "임금"]),

    ("WEAK", "일본", "외환시장", "일본 수입업체 외화 결제 수요 확대",
     "수입대금 결제를 준비하는 기업들의 외화 수요가 확대되면서 엔화 매도 흐름이 나타났다.",
     "엔화 매도가 지속되고 원화 수급이 유지될 경우 JPY/KRW에 하락 압력이 생길 수 있습니다.", ["수입대금", "외환 수급"]),
    ("WEAK", "한국", "통화정책", "국내 통화정책 신중론 확대…금리 인하 기대 후퇴",
     "물가와 금융안정에 대한 확인 필요성이 제기되면서 빠른 금리 인하에 대한 기대가 낮아졌다.",
     "한국 금리 기대가 높게 유지될 경우 원화가 엔화보다 상대적인 금리 매력을 확보할 수 있습니다.", ["기준금리", "금융안정"]),
    ("WEAK", "일본", "고용", "일본 임금 인상 속도 둔화…소비 개선 전망 조정",
     "기업의 비용 부담으로 임금 인상 폭에 대한 기대가 낮아지며 소비 전망에도 신중론이 나타났다.",
     "임금과 물가의 선순환 기대가 약해지면 일본의 금리 정상화 기대가 후퇴할 수 있습니다.", ["임금", "소비"]),
    ("WEAK", "일본", "금융시장", "일본 투자자 해외채권 비중 확대 관심",
     "상대적으로 높은 해외 채권수익률에 대한 관심이 커지며 해외자산 배분을 검토하는 움직임이 나타났다.",
     "해외채권 투자에 필요한 외화 매수 수요는 엔화에 약세 압력으로 작용할 수 있습니다.", ["해외채권", "자산 배분"]),
    ("WEAK", "한국", "외환시장", "국내 수출기업 외화대금 환전 수요 유입",
     "수출대금 정산에 따른 기업의 원화 환전 수요가 외환시장에 유입됐다.",
     "원화 매수 수요가 지속된다면 원화 대비 엔화 환율은 낮아질 수 있습니다.", ["수출대금", "원화 매수"]),
    ("WEAK", "일본", "물가", "일본 상품가격 압력 완화…물가 전망 조정",
     "원재료 비용 상승세가 둔화되며 일부 상품가격의 추가 인상 계획도 조정됐다.",
     "물가 상승 압력 완화로 금리 인상 기대가 약해지면 엔화 수요에 부정적인 요인이 될 수 있습니다.", ["상품가격", "물가 전망"]),
    ("WEAK", "일본", "경제성장", "일본 기업 투자 계획 신중…제조업 경기 회복 지연",
     "제조업 수요 전망에 대한 불확실성이 확대되면서 일부 기업이 설비투자 계획을 점검했다.",
     "성장 전망 약화가 일본의 추가 긴축 기대 감소로 이어진다면 엔화 약세 압력이 커질 수 있습니다.", ["제조업", "설비투자"]),

    ("NEUTRAL", "일본", "금융시장", "일본 금융시장 거래 일정 재안내",
     "기존 거래 일정과 결제 절차가 재안내됐으며 새로운 금융시장 운영 조건은 제시되지 않았다.",
     "시장 운영에 대한 기술적 안내로 새로운 상대 금리나 수급 변화가 없어 영향은 중립적입니다.", ["결제", "거래 일정"]),
    ("NEUTRAL", "한국", "고용", "국내 노동시장 주요 지표 기존 흐름 유지",
     "고용 여건 평가가 기존 수준에서 크게 달라지지 않았고 채용 수요의 변화도 제한적이었다.",
     "기존 시장 기대를 변경할 새로운 정보가 부족해 엔화 방향에 대한 영향은 중립적입니다.", ["고용", "채용"]),
    ("NEUTRAL", "미국", "물가", "미국 가격 지표, 기존 시장 예상 범위",
     "상품과 서비스 가격의 흐름이 기존 예상 범위에 머물면서 물가 전망에 큰 변화가 없었다.",
     "미국 금리 기대를 변경할 추가 신호가 제한적이므로 JPY/KRW에 대한 영향은 중립적입니다.", ["물가", "시장 예상"]),
    ("NEUTRAL", "한국", "재정정책", "국내 재정 집행 현황과 기존 사업 일정 점검",
     "이미 확정된 재정사업 진행 상황이 점검됐으며 새로운 예산 규모나 조달 계획은 제시되지 않았다.",
     "기존 재정계획의 변경이 없어 양국 상대 환율에 추가 영향을 줄 정보가 제한적입니다.", ["재정", "예산"]),
    ("NEUTRAL", "일본", "경제성장", "일본 생산 활동 전망 유지",
     "제조업과 서비스업 생산 흐름이 기존 전망과 비슷하게 유지됐다.",
     "성장 기대의 변화가 제한적이므로 금리와 환율에 대한 추가적인 방향성은 중립적입니다.", ["생산", "경제성장"]),
    ("NEUTRAL", "미국", "통화정책", "미국 통화정책 운영 원칙 재확인",
     "기존 정책 평가 기준과 경제 지표 점검 원칙이 다시 설명됐다. 새로운 금리 방향은 제시되지 않았다.",
     "이미 알려진 정책 접근의 재확인으로 추가적인 환율 방향성은 제한적입니다.", ["통화정책", "정책 평가"]),
    ("NEUTRAL", "한국", "외환시장", "국내 외환시장 거래 제도 현황 점검",
     "외환 거래 절차와 시장 운영 현황이 점검됐으며 외환 수급에 영향을 줄 신규 조치는 없었다.",
     "실제 외환 매수·매도 또는 금리 조건의 변화가 확인되지 않아 중립으로 분류합니다.", ["외환 거래", "시장 제도"]),

    ("UNCERTAIN", "일본", "재정정책", "일본 경기 지원 논의와 재정 부담 평가 엇갈려",
     "경기 지원 필요성이 부각된 동시에 재원 조달과 향후 국채 공급에 대한 우려가 제기됐다.",
     "성장 개선 기대와 재정 부담에 따른 금융시장 반응이 상충해 상대 환율 방향은 불확실합니다.", ["경기 지원", "국채 공급"]),
    ("UNCERTAIN", "한국", "경제성장", "국내 수출 개선에도 내수 회복 전망 혼재",
     "수출 여건 개선 전망과 내수 소비의 더딘 회복이 동시에 나타났다.",
     "성장 기대와 금리 인하 기대에 미치는 효과가 다를 수 있어 원화 대비 엔화 방향은 불확실합니다.", ["수출", "내수"]),
    ("UNCERTAIN", "미국", "고용", "미국 노동시장 지표 상반…금리 기대 엇갈려",
     "신규 채용의 완만한 증가와 일부 산업에서의 인력 조정이 함께 관찰됐다.",
     "고용 자료에 대한 해석이 엇갈려 달러를 경유한 원화와 엔화의 상대적 반응은 판단하기 어렵습니다.", ["고용", "금리 기대"]),
    ("UNCERTAIN", "일본", "금융시장", "일본 주식·채권 가격 움직임 혼조",
     "기업 실적에 대한 기대와 금리 상승 부담으로 주식과 채권의 가격 움직임에 차이가 나타났다.",
     "자산별 자금 흐름이 상반돼 엔화 매수·매도의 순효과는 불확실합니다.", ["주식", "채권"]),
    ("UNCERTAIN", "미국", "외환시장", "달러 수요와 위험선호 변화 동반",
     "달러 매수 수요가 확대되는 한편 위험자산에 대한 수요도 일부 회복됐다.",
     "달러 수요와 위험선호 변화가 원화와 엔화에 서로 다른 영향을 줄 수 있으므로 방향을 확정하기 어렵습니다.", ["달러", "위험선호"]),
    ("UNCERTAIN", "일본", "물가", "일본 상품과 서비스 물가 흐름 차별화",
     "상품 가격 상승세는 둔화됐지만 서비스 가격 상승 압력은 유지됐다.",
     "서로 다른 물가 신호가 일본의 정책금리 전망에 상반된 영향을 줄 수 있어 환율 방향은 불확실합니다.", ["상품물가", "서비스물가"]),
    ("UNCERTAIN", "한국", "통화정책", "국내 금리 전망, 물가와 금융안정 변수 주목",
     "물가 안정 기대와 가계부채·금융안정에 대한 우려가 동시에 제기됐다.",
     "금리 인하와 동결 가능성이 함께 논의되는 상황에서는 원화와 엔화의 상대적인 방향을 단정하기 어렵습니다.", ["금리 전망", "금융안정"]),
]

# Seven recent days keep their individually written stories. Older days use a
# deterministic mix of economic storylines, with different editorial angles.
# Exactly 225 older completed items (30x2 + 47x3 + 6x4), 245 total completed.
OLDER_SIZES = [2] * 30 + [3] * 47 + [4] * 6
DAY_COUNT = 90
EVENT_AGES = {8, 14, 19, 25, 31, 36, 42, 48, 53, 59, 65, 71, 77, 83, 88}

MIXES = {
    2: [("STRONG", "STRONG"), ("WEAK", "WEAK"), ("NEUTRAL", "UNCERTAIN"),
        ("STRONG", "UNCERTAIN"), ("WEAK", "NEUTRAL"), ("UNCERTAIN", "UNCERTAIN")],
    3: [("STRONG", "STRONG", "UNCERTAIN"), ("WEAK", "WEAK", "UNCERTAIN"),
        ("STRONG", "WEAK", "NEUTRAL"), ("NEUTRAL", "NEUTRAL", "UNCERTAIN"),
        ("NEUTRAL", "UNCERTAIN", "UNCERTAIN"), ("WEAK", "NEUTRAL", "UNCERTAIN")],
    4: [("STRONG", "STRONG", "STRONG", "UNCERTAIN"),
        ("WEAK", "WEAK", "WEAK", "UNCERTAIN"),
        ("STRONG", "STRONG", "WEAK", "WEAK"),
        ("NEUTRAL", "NEUTRAL", "NEUTRAL", "UNCERTAIN"),
        ("NEUTRAL", "UNCERTAIN", "UNCERTAIN", "UNCERTAIN"),
        ("STRONG", "WEAK", "NEUTRAL", "UNCERTAIN")],
}
ANGLES = [
    ("시장 반응 주목", "시장에서는 관련 발표가 정책금리 기대와 외환 수급에 어떻게 반영되는지 주목했다."),
    ("후속 지표 관심", "당장의 방향을 확정하기보다 후속 경제 지표에서 같은 흐름이 이어지는지를 확인하려는 분위기다."),
    ("정책 전망 점검", "시장의 기존 정책 전망과 이번 정보 사이의 차이가 주요 평가 대상이 됐다."),
    ("외환시장 영향 관심", "외환시장 참가자들은 원화와 엔화의 상대적인 반응을 함께 점검했다."),
    ("향후 흐름 주시", "이번 흐름의 지속 여부에 따라 시장 평가가 달라질 수 있다는 점도 관심을 모았다."),
    ("양국 지표 비교", "한·일 경제 지표의 상대적인 변화와 향후 정책 결정에 대한 관심이 이어졌다."),
    ("시장 기대 변화 점검", "시장에서는 발표 이전의 기대와 이후 평가가 얼마나 달라지는지 살펴봤다."),
    ("관련 경제 동향 점검", "다른 경제 지표와 금융시장 상황을 함께 확인할 필요성도 부각됐다."),
    ("금리와 수급 주목", "금리 기대뿐 아니라 실제 외환 수급이 어떤 방향으로 움직이는지도 주요 확인 대상이다."),
    ("전망 불확실성 확인", "향후 발표와 국제 금융시장 여건에 따라 평가가 바뀔 가능성이 남아 있다."),
]


def build_days():
    """Return 90 ordered (stories, briefing_title, summary, event_slots) tuples."""
    days = []
    offset = 0
    for age, size in enumerate(GROUP_SIZES):
        stories = SAMPLES[offset:offset + size]
        events = {slot for slot in range(size) if offset + slot in EVENT_INDICES}
        days.append((stories, *BRIEFINGS[age], events))
        offset += size

    rng = Random(20261218)
    sizes = OLDER_SIZES.copy()
    rng.shuffle(sizes)
    pools = {impact: [] for impact in ("STRONG", "WEAK", "NEUTRAL", "UNCERTAIN")}
    for row in SAMPLES + EXTRA_SAMPLES:
        pools[row[0]].append(row)
    for pool in pools.values():
        rng.shuffle(pool)
    usage = Counter()
    mix_usage = Counter()
    for age, size in enumerate(sizes, start=len(days)):
        options = MIXES[size]
        # Cycle distributions for each size; a fixed seed diversifies placement.
        mix = options[mix_usage[size] % len(options)]
        mix_usage[size] += 1
        stories = []
        for impact in mix:
            used = usage[impact]
            pool = pools[impact]
            _, region, category, title, summary, analysis, words = pool[used % len(pool)]
            angle, context = ANGLES[(used // len(pool) + pool.index(pool[used % len(pool)])) % len(ANGLES)]
            usage[impact] += 1
            stories.append((impact, region, category, f"{title} · {angle}",
                            f"{summary} {context}", analysis, words))
        counts = Counter(mix)
        if counts["STRONG"] > counts["WEAK"]:
            closing = "강세 요인이 상대적으로 많지만 실제 환율 방향은 상대 금리와 외환 수급을 함께 확인해야 한다."
        elif counts["WEAK"] > counts["STRONG"]:
            closing = "약세 요인이 상대적으로 많지만 원화와 엔화의 실제 반응은 추가 확인이 필요하다."
        elif counts["STRONG"] and counts["WEAK"]:
            closing = "강세와 약세 요인이 혼재해 어느 한쪽 방향을 단정하기 어렵다."
        else:
            closing = "기존 기대를 바꿀 확정적인 방향성 정보가 제한적이므로 후속 지표를 확인할 필요가 있다."
        # Synthesize the specific stories rather than restating the labels.
        title = stories[0][3].split(" · ", 1)[0] + " 등 주요 경제 동향"
        paragraphs = [f"{row[4]} {row[5]}" for row in stories]
        brief = " ".join(paragraphs + [closing])
        if age in EVENT_AGES:
            # Exactly one marked item on selected days; prefer directional stories.
            slot = next((i for i, row in enumerate(stories)
                         if row[0] in ("STRONG", "WEAK")), 0)
            events = {slot}
        else:
            events = set()
        days.append((stories, title, brief, events))
    return days


def latest_cutoff(now):
    now = now.astimezone(KST)
    end = datetime.combine(now.date(), time(9), tzinfo=KST)
    return end if now >= end else end - timedelta(days=1)


@transaction.atomic
def seed_demo_news(now):
    """Replace/update only our own fixture records, never existing real data."""
    if News.objects.exclude(source_url__startswith=URL_PREFIX).exists():
        raise CommandError("시연 DB에 실제 뉴스가 있습니다. 안전을 위해 중단합니다.")
    # Both legacy (prefixed) and current titles are supported. Verify provenance
    # through the attached news records, not through mutable display titles.
    for existing in DailyBriefing.objects.all().prefetch_related("news"):
        linked = list(existing.news.all())
        if not linked or any(not item.source_url.startswith(URL_PREFIX) for item in linked):
            raise CommandError("시연 DB에 실제 또는 출처를 확인할 수 없는 브리핑이 있습니다. 안전을 위해 중단합니다.")

    now = now.astimezone(KST)
    cutoff = latest_cutoff(now)
    dates = []
    index = 0
    for age, (stories, briefing_title, summary, event_slots) in enumerate(build_days()):
        end = cutoff - timedelta(days=age)
        start = end - timedelta(days=1)
        rows = []

        for slot, (impact, region, category, title, article_summary, analysis, words) in enumerate(stories):
            index += 1
            published = start + timedelta(hours=3 + slot)
            item, _ = News.objects.update_or_create(
                source_url=f"{URL_PREFIX}completed-{index}",
                defaults={
                    "title": title,
                    "title_ko": title,
                    "source": f"가상 뉴스 · {region} 경제",
                    "category": category,
                    "summary": article_summary,
                    "analysis": analysis,
                    "impact": impact,
                    "keywords": words,
                    "published_at": published,
                    "analysis_allowed": True,
                    "analysis_status": News.AnalysisStatus.COMPLETED,
                    "analysis_note": "실제 AI 호출 없이 작성한 시연용 데이터",
                    "analyzed_at": published + timedelta(minutes=15),
                    "event_date": published.date() if slot in event_slots else None,
                    "is_key_event": slot in event_slots,
                    "source_excerpt": "",
                },
            )
            rows.append(item)
        counts = Counter(item.impact for item in rows)
        keywords = list(dict.fromkeys(word for item in rows for word in item.keywords))[:8]
        briefing, _ = DailyBriefing.objects.update_or_create(
            briefing_date=end.date(),
            defaults={
                "title": briefing_title,
                "summary": summary,
                "keywords": keywords,
                "period_start": start,
                "period_end": end,
                "news_count": len(rows),
                "strong_count": counts["STRONG"],
                "weak_count": counts["WEAK"],
                "neutral_count": counts["NEUTRAL"],
                "uncertain_count": counts["UNCERTAIN"],
            },
        )
        briefing.news.set(rows)
        dates.append(end.date())

    # Pending items belong only to the unfinished briefing period.
    # They must not invalidate already completed historical briefing fixtures.
    for i, (title, region) in enumerate([
        ("일본 기업 경기 동향…설비투자 계획 점검", "일본"),
        ("미국 주간 고용시장 동향과 구직 여건", "미국"),
        ("국내 금융·외환시장 동향과 채권 수급", "한국"),
    ]):
        News.objects.update_or_create(
            source_url=f"{URL_PREFIX}pending-{i + 1}",
            defaults={
                "title": title, "title_ko": "",
                "source": f"가상 뉴스 · {region} 경제", "category": "",
                "summary": "", "analysis": "", "impact": News.Impact.UNCERTAIN,
                "published_at": cutoff + (now - cutoff) * ((3 - i) / 4),
                "analysis_allowed": True,
                "analysis_status": News.AnalysisStatus.PENDING,
                "analysis_note": "", "analyzed_at": None,
                "event_date": None, "is_key_event": False, "keywords": [],
                "source_excerpt": "",
            },
        )
    for i, (title, region) in enumerate([
        ("일본 통화정책 관련 발표 참고자료", "일본"),
        ("국내 금융시장 통계 원자료", "한국"),
    ]):
        News.objects.update_or_create(
            source_url=f"{URL_PREFIX}skipped-{i + 1}",
            defaults={
                "title": title, "title_ko": "",
                "source": f"가상 뉴스 · {region} 경제", "category": "",
                "summary": "", "analysis": "", "impact": News.Impact.UNCERTAIN,
                "published_at": cutoff - timedelta(days=i + 2, hours=2),
                "analysis_allowed": False,
                "analysis_status": News.AnalysisStatus.SKIPPED,
                "analysis_note": "시연용: AI 분석 이용 범위 미확인" if i == 0 else "시연용: 지원하지 않는 형식",
                "analyzed_at": None, "event_date": None, "is_key_event": False,
                "keywords": [], "source_excerpt": "",
            },
        )

    # All existing briefings were checked above before any write.
    DailyBriefing.objects.exclude(briefing_date__in=dates).delete()
    retained_urls = [f"{URL_PREFIX}completed-{i}" for i in range(1, index + 1)]
    retained_urls += [f"{URL_PREFIX}pending-{i}" for i in range(1, 4)]
    retained_urls += [f"{URL_PREFIX}skipped-{i}" for i in range(1, 3)]
    News.objects.filter(source_url__startswith=URL_PREFIX).exclude(
        source_url__in=retained_urls
    ).delete()
    return {
        "news": News.objects.filter(source_url__startswith=URL_PREFIX).count(),
        "briefings": DailyBriefing.objects.count(),
        "events": News.objects.filter(source_url__startswith=URL_PREFIX, is_key_event=True).count(),
    }


class Command(BaseCommand):
    help = "별도 시연 DB에 가상 뉴스 및 브리핑을 생성합니다. 외부 API를 호출하지 않습니다."

    def handle(self, *args, **options):
        db = settings.DATABASES["default"]
        expected = (settings.BASE_DIR / "db_demo.sqlite3").resolve()
        if (
            not getattr(settings, "DEMO_NEWS_MODE", False)
            or db["ENGINE"] != "django.db.backends.sqlite3"
            or Path(db["NAME"]).resolve() != expected
        ):
            raise CommandError("반드시 --settings=config.settings_demo 로 실행하세요.")

        counts = seed_demo_news(timezone.now())
        self.stdout.write(self.style.SUCCESS(
            f"시연용 뉴스 {counts['news']}건, 브리핑 {counts['briefings']}건, "
            f"가상 이벤트 {counts['events']}건 생성/갱신 완료."
        ))
