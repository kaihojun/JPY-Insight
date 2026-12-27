// 통계 분석 해석 문장 테스트 (추가 패키지 없이 Node 기본 기능만 사용)
// 실행: node --test analytics/analytics_text.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const context = vm.createContext({window: {}});

for (const name of ['date_utils.js', 'analytics_text.js']) {
    const file = path.join(__dirname, '..', 'static', 'js', name);

    vm.runInContext(fs.readFileSync(file, 'utf8'), context, {filename: name});
}

const text = context.window.jpyAnalyticsText;

const dateAt = (start, index) =>
    new Date(Date.parse(start) + index * 86400000).toISOString().slice(0, 10);

// 환율 목록으로 API 응답과 같은 모양의 데이터를 만듦
function makeResult(rates, options = {}) {
    const {period = '3m', start = '2026-10-01', last = {}, box = {}, bins} = options;

    const series = rates.map((rate, index) => ({
        date: dateAt(start, index),
        rate,
        simple_return_pct: index ? (rate / rates[index - 1] - 1) * 100 : null
    }));

    Object.assign(series.at(-1) ?? {}, last);

    return {
        period,
        series,
        statistics: {
            mean: rates.length
                ? rates.reduce((sum, rate) => sum + rate, 0) / rates.length
                : null,
            std: null
        },
        volatility: {
            period_return_pct: rates.length > 1
                ? (rates.at(-1) / rates[0] - 1) * 100
                : null
        },
        distribution: {
            boxplot: {
                count: rates.length,
                median: 900,
                q1: 880,
                q3: 920,
                outlier_count: 0,
                ...box
            },
            histogram: {
                bins: bins ?? [
                    {start: 820, end: 880, count: 1},
                    {start: 880, end: 940, count: 3}
                ]
            }
        }
    };
}

const build = (...args) => text.buildSummary(makeResult(...args));

test('환율이 내리면 하락 문장과 10만 엔 값의 차이를 표시', () => {
    const {charts, summary} = build([932.46, 900, 910, 825.54], {period: '1y'});

    assert.equal(charts.trend.title, '1년 전보다 엔화 환율이 내렸습니다.');
    assert.equal(
        charts.trend.message,
        '10만 엔이 1년 전에는 약 93만 2천 원이었고, ' +
        '지금은 약 82만 6천 원입니다. (수수료 제외)'
    );
    assert.equal(summary[0].message, '10만 엔 값이 약 10만 6천 원 줄었습니다.');
    assert.equal(summary[1].title, '이 기간에서 낮은 편입니다.');
    assert.equal(charts.box.message, '지금은 그보다 낮습니다. 유난히 튀는 값은 없었습니다.');
});

test('환율이 오르면 상승 문장을 표시', () => {
    const {charts, summary} = build([860, 900, 890, 990], {box: {outlier_count: 2}});

    assert.equal(charts.trend.title, '3개월 전보다 엔화 환율이 올랐습니다.');
    assert.equal(summary[0].message, '10만 엔 값이 약 13만 원 늘었습니다.');
    assert.equal(summary[1].title, '이 기간에서 높은 편입니다.');
    assert.equal(charts.returns.title, '오른 날이 내린 날보다 많았습니다.');
    assert.match(charts.box.message, /유난히 높거나 낮았던 날은 2일입니다/);
});

test('환율이 그대로면 변화 없음 문장을 표시', () => {
    const {charts, summary} = build([900, 910, 900]);

    assert.equal(charts.trend.title, '3개월 전과 엔화 환율이 거의 같습니다.');
    assert.equal(charts.trend.message, '10만 엔은 그때도 지금도 약 90만 원입니다.');
    assert.equal(charts.returns.title, '오른 날과 내린 날이 비슷했습니다.');
    assert.equal(summary[1].title, '이 기간에서 중간 수준입니다.');
});

test('오른 날과 내린 날의 차이가 작으면 "조금"을 붙임', () => {
    const result = makeResult(Array(11).fill(900));

    // 변화율 10건 중 하락이 1건 더 많음 (차이 10%)
    result.series.forEach((row, index) => {
        row.simple_return_pct = index === 0
            ? null
            : index <= 5 ? -0.1 : index <= 9 ? 0.1 : 0;
    });

    assert.equal(
        text.buildSummary(result).charts.returns.title,
        '내린 날이 오른 날보다 조금 많았습니다.'
    );
});

test('20일과 60일 변동성의 차이가 10% 이내면 비슷한 것으로 판단', () => {
    const swing = (short, long) =>
        text.swingChange({volatility20_pct: short, volatility60_pct: long});

    assert.equal(swing(8.9, 10), 'down');
    assert.equal(swing(9, 10), 'same');
    assert.equal(swing(11, 10), 'same');
    assert.equal(swing(11.1, 10), 'up');
    assert.equal(swing(null, 10), null);
    assert.equal(swing(5, 0), null);
});

test('변동 폭 문장이 판단 결과와 일치', () => {
    const title = short => build([900, 910], {
        last: {volatility20_pct: short, volatility60_pct: 10}
    }).charts.rolling.title;

    assert.equal(title(5), '최근 환율의 변동 폭이 줄었습니다.');
    assert.equal(title(10), '최근 환율의 변동 폭은 전과 비슷합니다.');
    assert.equal(title(15), '최근 환율의 변동 폭이 커졌습니다.');
});

test('변동성 작은 글씨는 기간의 첫 값과 마지막 값을 비교', () => {
    const result = makeResult([900, 910], {
        last: {volatility20_pct: 5.4, volatility60_pct: 6.18}
    });

    Object.assign(result.series[0], {volatility20_pct: 3.83, volatility60_pct: 7});

    assert.equal(
        text.buildSummary(result).charts.rolling.figures,
        '20일 변동성의 마지막 계산값은 5.40%(2026.10.02)입니다. ' +
        '첫 계산값(3.83%)보다 1.57%p 높아졌습니다. ' +
        '60일 변동성의 마지막 계산값은 6.18%(2026.10.02)입니다. ' +
        '첫 계산값(7.00%)보다 0.82%p 낮아졌습니다.'
    );

    // 값이 없으면 결론 없이 부족하다고 안내
    const {title, message} = build([900, 910]).charts.rolling;

    assert.equal(title, undefined);
    assert.match(message, /60일 변동성을 계산할 연속 데이터가 부족합니다/);
});

test('환율 위치는 하위·상위 25% 경계로 판단', () => {
    const box = {q1: 880, q3: 920};

    assert.equal(text.rateLevel(879.99, box), '낮은 편');
    assert.equal(text.rateLevel(880, box), '중간 수준');
    assert.equal(text.rateLevel(920, box), '중간 수준');
    assert.equal(text.rateLevel(920.01, box), '높은 편');
    assert.equal(text.rateLevel(900, {q1: 900, q3: 900}), null);
});

test('가장 흔한 구간과 지금 환율의 차이를 표시', () => {
    const {charts} = build([900, 910, 905, 825.54], {
        bins: [
            {start: 819.06, end: 862.33, count: 80},
            {start: 862.33, end: 891.18, count: 80},
            {start: 891.18, end: 920.03, count: 79},
            {start: 920.03, end: 934.45, count: 87},
            {start: 934.45, end: 963.30, count: 40}
        ]
    });

    assert.equal(charts.distribution.title, '약 920~934원이 가장 흔했습니다.');
    assert.equal(
        charts.distribution.message,
        '약 4일 중 1일꼴입니다. 지금은 이 구간보다 약 94원 낮습니다.'
    );
    assert.match(charts.distribution.figures, /366일 중 87일\(23\.77%\)입니다\.$/);
});

test('가장 흔한 구간이 여러 개면 하나만 고르지 않음', () => {
    const {distribution} = build([850, 900], {
        bins: [
            {start: 820, end: 880, count: 1},
            {start: 880, end: 940, count: 1}
        ]
    }).charts;

    assert.equal(distribution.title, '가장 흔한 환율 구간이 여러 개입니다.');
    assert.match(distribution.figures, /\(공동 최다\)\. 각각 2일 중 1일/);
});

test('5년은 월별 변화율을 사용', () => {
    // 2026-01-30부터 4일: 1월 900 → 990, 2월 990 → 891
    const result = makeResult([900, 990, 950, 891], {period: '5y', start: '2026-01-30'});

    const months = text.monthlyChanges(result.series);

    assert.deepEqual(
        Array.from(months, m => [m.month, Number(m.change.toFixed(6))]),
        [['2026.01', 10], ['2026.02', -10]]
    );

    const {returns} = text.buildSummary(result).charts;

    assert.equal(returns.title, '오른 달과 내린 달이 비슷했습니다.');
    assert.match(returns.message, /^한 달에 가장 크게 움직인 폭은 10\.00%입니다/);
    assert.match(returns.figures, /^월별 변화율 2건 중 상승 1건, 하락 1건/);
});

test('작은 글씨는 "일 평균"으로 표시하고 조사를 맞게 사용', () => {
    const {figures} = build([950, 900], {
        last: {ma5: 910, ma20: 890, ma60: 900}
    }).charts.trend;

    assert.match(figures, /최고 950\.00원\(2026\.10\.01\)이 관측되었습니다/);
    assert.match(figures, /최근 5일 평균\(910\.00원\)보다 낮습니다/);
    assert.match(figures, /최근 20일 평균\(890\.00원\)보다 높습니다/);
    assert.doesNotMatch(figures, /개 관측값 평균/);
});

test('데이터가 1건이면 비교하는 결론을 만들지 않음', () => {
    const {charts, summary} = build([825.54], {
        box: {median: 825.54, q1: 825.54, q3: 825.54},
        bins: [{start: 825.54, end: 825.54, count: 1}]
    });

    for (const chart of Object.values(charts)) {
        assert.equal(chart.title, undefined);
        assert.ok(chart.message);
    }

    assert.match(summary[0].message, /계산할 데이터가 부족합니다/);
});

test('데이터가 없으면 안내 문장만 표시', () => {
    const {charts, summary} = build([], {
        box: {median: null, q1: null, q3: null},
        bins: []
    });

    assert.equal(charts.trend.message, '계산 가능한 데이터가 없습니다.');
    assert.equal(summary.length, 1);
    assert.equal(summary[0].message, '조회 기간에 해석할 환율 데이터가 없습니다.');
});

test('10만 엔 값을 만 원·천 원 단위로 표시', () => {
    assert.equal(text.manWon(932), '93만 2천 원');
    assert.equal(text.manWon(860), '86만 원');
    assert.equal(text.manWon(1037), '103만 7천 원');
    assert.equal(text.manWon(7), '7천 원');
});
