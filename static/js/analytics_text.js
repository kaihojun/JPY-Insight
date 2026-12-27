// 통계 분석 해석 문장: 화면을 그리지 않고 정해진 규칙으로 문장만 만듦 (AI 미사용)
window.jpyAnalyticsText = (() => {
    'use strict';

    const periodLabels = {
        '1m': '1개월',
        '3m': '3개월',
        '6m': '6개월',
        '1y': '1년',
        '5y': '5년'
    };

    const dayMs = 86400000;

    const day = date =>
        Date.parse(date + 'T00:00:00Z') / dayMs;

    const finite = value =>
        typeof value === 'number' && Number.isFinite(value);

    const fmt = (value, kind = 'number', precision = 2) => {
        if (value == null) return '—';

        if (kind === 'date') {
            return typeof value === 'string'
                ? window.jpyDates.dots(value)
                : '—';
        }

        if (!finite(value)) return '—';

        const digits = kind === 'integer' ? 0 : precision;

        // 자릿수를 고정하고, 반올림해 0이 된 값에는 부호를 붙이지 않음
        const n = value.toLocaleString('ko-KR', {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits,
            signDisplay: kind === 'signed' ? 'exceptZero' : 'negative'
        });

        if (kind === 'won') return n + '원';

        return ['percent', 'signed'].includes(kind) ? n + '%' : n;
    };

    // 5년은 하루 단위 막대와 선이 겹치므로 단순하게 표시
    const isLong = result => result.period === '5y';

    // 월별 변화율: 전월 마지막 관측값 대비 (첫 달은 첫 관측값 대비)
    function monthlyChanges(series) {
        const rows = series
            .filter(row => finite(row.rate) && row.rate > 0)
            .slice()
            .sort((a, b) => a.date.localeCompare(b.date));

        const ends = new Map();

        rows.forEach(row => ends.set(row.date.slice(0, 7), row));

        let base = rows[0];

        return [...ends].flatMap(([month, end]) => {
            const start = base;

            base = end;

            // 첫 달 관측값이 하나뿐이면 비교할 값이 없음
            if (start === end) return [];

            return [{
                month: window.jpyDates.dots(month),
                x: (day(start.date) + day(end.date)) / 2,
                change: (end.rate / start.rate - 1) * 100
            }];
        });
    }

    // 상자그림의 하위·상위 25% 경계로 위치 판단
    const rateLevel = (rate, box) =>
        !finite(box.q1) || !finite(box.q3) || box.q1 === box.q3
            ? null
            : rate < box.q1
                ? '낮은 편'
                : rate > box.q3
                    ? '높은 편'
                    : '중간 수준';

    // 20일·60일 변동성 비교: 차이가 10% 이내면 비슷한 것으로 표시
    const swingChange = row => {
        const short = row?.volatility20_pct;
        const long = row?.volatility60_pct;

        if (!finite(short) || !finite(long) || long <= 0) return null;

        const ratio = short / long;

        return ratio < 0.9 ? 'down' : ratio > 1.1 ? 'up' : 'same';
    };

    // 100엔당 환율을 10만 엔 값으로 표시 (천 원 단위): 932 → 93만 2천 원
    const manWon = thousands => {
        const man = Math.floor(thousands / 10);
        const rest = thousands % 10;

        return [man && `${man}만`, rest && `${rest}천`]
            .filter(Boolean)
            .join(' ') + ' 원';
    };

    /*
     * 통계분석 종합 해석
     *
     * AI API를 사용하지 않고
     * 기존 통계 데이터를 기반으로 자동 해석
     */

    function buildSummary(result) {

        const empty = '계산 가능한 데이터가 없습니다.';

        const won = value => fmt(value, 'won', 2);

        const pct = value => fmt(value, 'percent', 2);

        const pp = value => fmt(value, 'number', 2) + '%p';

        const rounded = value => Number(value.toFixed(2));

        const series = result.series
            .filter(row => finite(row.rate))
            .slice()
            .sort((a, b) => a.date.localeCompare(b.date));

        const stats = result.statistics;
        const vol = result.volatility;
        const box = result.distribution.boxplot;
        const bins = result.distribution.histogram.bins;


        let trend = empty;
        let ma = '';
        let returns = empty;

        let rolling = empty;
        let distribution = empty;
        let boxText = empty;

        let period = empty;


        /* =====================================
        1. 환율 추세 및 이동평균 분석
        ===================================== */

        if (series.length) {

            const first = series[0];

            const last = series[series.length - 1];

            const min = series.reduce(
                (a, b) => b.rate < a.rate ? b : a
            );

            const max = series.reduce(
                (a, b) => b.rate > a.rate ? b : a
            );

            const change = vol.period_return_pct;


            // 전체 기간 변화
            if (series.length >= 2 && finite(change)) {

                period =
                    `최초 ${won(first.rate)}에서 ` +
                    `마지막 ${won(last.rate)}으로 변했습니다. `;

                period += rounded(change) === 0

                    ? '기간 변화율은 소수점 둘째 자리 기준 0%입니다.'

                    : `기간 시작 대비 ${pct(Math.abs(change))} ` +
                    `${change > 0 ? '상승' : '하락'}했습니다.`;

            } else {

                period =
                    `마지막 관측 환율은 ${won(last.rate)}입니다. ` +
                    '기간 변화율을 계산할 데이터가 부족합니다.';

            }


            // 최고 및 최저 환율
            trend =
                `${period} ` +
                `최저 ${won(min.rate)}(${window.jpyDates.dots(min.date)}), ` +
                `최고 ${won(max.rate)}(${window.jpyDates.dots(max.date)})이 ` +
                '관측되었습니다.';


            // 마지막 환율과 최저 환율 비교
            if (
                series.length > 1 &&
                min.date < last.date &&
                rounded(last.rate - min.rate) > 0
            ) {

                trend +=
                    ` 마지막 환율은 기간 최저점보다 ` +
                    `${won(last.rate - min.rate)} 높았습니다.`;

            }


            // 마지막 환율과 이동평균 비교
            const comparisons = [
                ['ma5', '5일'],
                ['ma20', '20일'],
                ['ma60', '60일']
            ]

                .filter(([key]) => finite(last[key]))

                .map(([key, label]) => {

                    const diff = rounded(
                        last.rate - last[key]
                    );

                    return (
                        `최근 ${label} 평균` +
                        `(${won(last[key])})보다 ` +

                        (
                            diff > 0
                                ? '높습니다'
                                : diff < 0
                                    ? '낮습니다'
                                    : '표시 정밀도에서 차이가 없습니다'
                        ) +

                        '.'
                    );

                });


            if (comparisons.length) {

                ma =
                    '마지막 환율은 ' +
                    comparisons.join(' ');

            }

        }


        /* =====================================
        2. 관측일별 환율 변화율 분석
        ===================================== */

        const changes = result.series.filter(
            row => finite(row.simple_return_pct)
        );

        if (changes.length) {

            const up = changes.filter(
                row => row.simple_return_pct > 0
            );

            const down = changes.filter(
                row => row.simple_return_pct < 0
            );

            const unchanged =
                changes.length - up.length - down.length;

            returns =
                `계산된 변화율 ${changes.length}건 중 ` +
                `상승 ${up.length}건, ` +
                `하락 ${down.length}건, ` +
                `보합 ${unchanged}건입니다.`;


            // 최대 상승
            if (up.length) {

                const top = up.reduce(
                    (a, b) =>
                        b.simple_return_pct >
                        a.simple_return_pct
                            ? b
                            : a
                );

                returns +=
                    ` 최대 상승은 ${window.jpyDates.dots(top.date)}` +
                    `(${pct(top.simple_return_pct)} 상승)입니다.`;

            }


            // 최대 하락
            if (down.length) {

                const bottom = down.reduce(
                    (a, b) =>
                        b.simple_return_pct <
                        a.simple_return_pct
                            ? b
                            : a
                );

                returns +=
                    ` 최대 하락은 ${window.jpyDates.dots(bottom.date)}` +
                    `(${pct(Math.abs(bottom.simple_return_pct))} 하락)입니다.`;

            }

        }


        // 5년은 그래프와 같은 월별 기준으로 해석
        const months = isLong(result) ? monthlyChanges(series) : [];

        if (months.length) {

            const up = months.filter(m => m.change > 0);
            const down = months.filter(m => m.change < 0);

            const top = months.reduce(
                (a, b) => b.change > a.change ? b : a
            );

            const bottom = months.reduce(
                (a, b) => b.change < a.change ? b : a
            );

            returns =
                `월별 변화율 ${months.length}건 중 ` +
                `상승 ${up.length}건, ` +
                `하락 ${down.length}건, ` +
                `보합 ${months.length - up.length - down.length}건입니다.`;

            if (up.length) {
                returns +=
                    ` 가장 많이 오른 달은 ${top.month}` +
                    `(${pct(top.change)} 상승)입니다.`;
            }

            if (down.length) {
                returns +=
                    ` 가장 많이 내린 달은 ${bottom.month}` +
                    `(${pct(Math.abs(bottom.change))} 하락)입니다.`;
            }

            returns +=
                ` 첫 달은 ${window.jpyDates.dots(series[0].date)}부터, ` +
                '마지막 달은 ' +
                `${window.jpyDates.dots(series[series.length - 1].date)}` +
                '까지의 변화입니다.';

        }


        /* =====================================
        3. 이동 변동성 분석
        ===================================== */

        const rollingText = [];

        for (const [key, label] of [
            ['volatility20_pct', '20일'],
            ['volatility60_pct', '60일']
        ]) {

            const rows = result.series

                .filter(row => finite(row[key]))

                .slice()

                .sort(
                    (a, b) => a.date.localeCompare(b.date)
                );


            if (!rows.length) {

                rollingText.push(
                    `${label} 변동성을 계산할 ` +
                    '연속 데이터가 부족합니다.'
                );

                continue;

            }


            const first = rows[0];

            const last = rows[rows.length - 1];

            let line =
                `${label} 변동성의 마지막 계산값은 ` +
                `${pct(last[key])}(${window.jpyDates.dots(last.date)})입니다.`;


            if (rows.length > 1) {

                const diff =
                    rounded(last[key]) -
                    rounded(first[key]);

                line += diff === 0

                    ? ' 첫 계산값과 표시 자릿수 기준 같습니다.'

                    : ` 첫 계산값(${pct(first[key])})보다 ` +
                    `${pp(Math.abs(diff))} ` +
                    `${diff > 0 ? '높아졌습니다' : '낮아졌습니다'}.`;

            }

            rollingText.push(line);

        }

        rolling = rollingText.join(' ');


        /* =====================================
        4. 환율 히스토그램 분석
        ===================================== */

        const validBins = bins.filter(b =>

            finite(b.start) &&
            finite(b.end) &&
            Number.isInteger(b.count) &&
            b.count >= 0

        );

        const total = validBins.reduce(
            (sum, b) => sum + b.count,
            0
        );


        if (total > 0) {

            const maxCount = Math.max(
                ...validBins.map(b => b.count)
            );

            const top = validBins.filter(
                b => b.count === maxCount
            );

            const label = b =>
                `${won(b.start)}~${won(b.end)}`;


            distribution =
                '가장 많이 관측된 구간은 ' +

                top.slice(0, 3)
                    .map(label)
                    .join(', ') +

                (
                    top.length > 3
                        ? ` 외 ${top.length - 3}개`
                        : ''
                ) +

                '입니다' +

                (
                    top.length > 1
                        ? '(공동 최다)'
                        : ''
                ) +

                `. ${top.length > 1 ? '각각 ' : ''}` +
                `${total}일 중 ${maxCount}일` +
                `(${pct(maxCount / total * 100)})입니다.`;

        }


        /* =====================================
        5. 상자그림 및 이상치 분석
        ===================================== */

        if (
            box.count &&
            finite(box.median) &&
            finite(box.q1) &&
            finite(box.q3) &&
            finite(box.outlier_count)
        ) {

            boxText = box.count > 1

                ? '가운데 약 50%의 환율은 ' +
                `${won(box.q1)}~${won(box.q3)}에 분포하며 ` +
                `중앙값은 ${won(box.median)}입니다.`

                : '관측값이 1개이며 ' +
                `환율은 ${won(box.median)}입니다.`;


            boxText +=
                ` 1.5 IQR 기준 이상치 후보는 ` +
                `${box.outlier_count}건입니다. ` +
                '이상치 후보는 오류를 뜻하지 않습니다.';

        }


        /* =====================================
        6. 쉬운 결론 (정해진 규칙만 사용, 예측·권유 없음)
        ===================================== */

        const name = periodLabels[result.period];
        const long = isLong(result);
        const last = series[series.length - 1];
        const near = value => fmt(value, 'won', 0);

        // 반올림해 같아지는 좁은 구간은 소수점까지 표시
        const range = (start, end) =>
            near(start) === near(end)
                ? `${won(start)}~${won(end)}`
                : `약 ${fmt(start, 'integer')}~${near(end)}`;

        // 기준값과의 차이를 '약 10원 낮습니다'처럼 표시
        const gapText = diff =>
            Math.abs(diff) < 0.5
                ? '거의 같습니다'
                : `약 ${near(Math.abs(diff))} ` +
                  (diff > 0 ? '높습니다' : '낮습니다');

        const easy = {
            trend: {message: trend},
            returns: {message: returns},
            rolling: {message: rolling},
            distribution: {message: distribution},
            box: {message: boxText}
        };

        const change = vol.period_return_pct;
        const hasChange = series.length > 1 && finite(change);

        const flowTitle = !hasChange
            ? ''
            : rounded(change) > 0
                ? `${name} 전보다 엔화 환율이 올랐습니다.`
                : rounded(change) < 0
                    ? `${name} 전보다 엔화 환율이 내렸습니다.`
                    : `${name} 전과 엔화 환율이 거의 같습니다.`;

        // 10만 엔 값 (천 원 단위)
        const before = series.length ? Math.round(series[0].rate) : 0;
        const now = last ? Math.round(last.rate) : 0;

        if (hasChange) {
            easy.trend = {
                title: flowTitle,
                message: before === now
                    ? `10만 엔은 그때도 지금도 약 ${manWon(now)}입니다.`
                    : `10만 엔이 ${name} 전에는 약 ${manWon(before)}이었고, ` +
                      `지금은 약 ${manWon(now)}입니다. (수수료 제외)`,
                figures: [trend, ma].filter(Boolean).join(' ')
            };
        }

        // 오른 날과 내린 날 비교 (5년은 월 단위)
        const moves = long
            ? months.map(m => ({label: m.month, value: m.change}))
            : changes.map(row => ({
                label: window.jpyDates.dots(row.date),
                value: row.simple_return_pct
            }));

        if (moves.length > 1) {
            const unit = long ? '달' : '날';
            const up = moves.filter(m => m.value > 0).length;
            const down = moves.filter(m => m.value < 0).length;
            const lead = Math.abs(up - down) / moves.length;

            const most = moves.reduce(
                (a, b) => Math.abs(b.value) > Math.abs(a.value) ? b : a
            );

            const [more, less] = up > down
                ? ['오른', '내린']
                : ['내린', '오른'];

            easy.returns = {
                title: lead < 0.05
                    ? `오른 ${unit}과 내린 ${unit}이 비슷했습니다.`
                    : `${more} ${unit}이 ${less} ${unit}보다 ` +
                      `${lead < 0.2 ? '조금 ' : ''}많았습니다.`,
                message: most.value
                    ? `${long ? '한 달에' : '하루에'} 가장 크게 움직인 폭은 ` +
                      `${pct(Math.abs(most.value))}입니다. ` +
                      `(${most.label} ${most.value > 0 ? '상승' : '하락'})`
                    : '환율이 움직이지 않았습니다.',
                figures: returns
            };
        }

        const swing = swingChange(last);

        if (swing) {
            easy.rolling = {
                title: {
                    down: '최근 환율의 변동 폭이 줄었습니다.',
                    up: '최근 환율의 변동 폭이 커졌습니다.',
                    same: '최근 환율의 변동 폭은 전과 비슷합니다.'
                }[swing],
                message: {
                    down: '최근 20일의 움직임이 60일 기준보다 작습니다.',
                    up: '최근 20일의 움직임이 60일 기준보다 큽니다.',
                    same: '최근 20일과 60일의 움직임이 비슷합니다.'
                }[swing],
                figures: rolling
            };
        }

        const peak = Math.max(0, ...validBins.map(b => b.count));
        const peaks = validBins.filter(b => b.count === peak);

        if (total > 1 && peaks.length === 1 && last) {
            const [{start, end}] = peaks;
            const every = Math.round(total / peak);

            const place = last.rate < start
                ? `이 구간보다 ${gapText(last.rate - start)}`
                : last.rate > end
                    ? `이 구간보다 ${gapText(last.rate - end)}`
                    : '이 구간 안에 있습니다';

            easy.distribution = {
                title: `${range(start, end)}이 가장 흔했습니다.`,
                message:
                    (every > 1
                        ? `약 ${every}일 중 1일꼴입니다. `
                        : '대부분의 날이 이 구간이었습니다. ') +
                    `지금은 ${place.replace('구간보다 거의', '구간과 거의')}.`,
                figures: distribution
            };
        } else if (total > 1 && peaks.length > 1) {
            easy.distribution = {
                title: '가장 흔한 환율 구간이 여러 개입니다.',
                message: '환율이 한곳에 몰리지 않았습니다.',
                figures: distribution
            };
        }

        const level = last ? rateLevel(last.rate, box) : null;

        if (level && finite(box.outlier_count)) {
            easy.box = {
                title: `${name} 중 절반은 ${range(box.q1, box.q3)} 사이였습니다.`,
                message:
                    {
                        '낮은 편': '지금은 그보다 낮습니다. ',
                        '높은 편': '지금은 그보다 높습니다. ',
                        '중간 수준': '지금도 그 안에 있습니다. '
                    }[level] +
                    (box.outlier_count
                        ? '유난히 높거나 낮았던 날은 ' +
                          `${box.outlier_count}일입니다.`
                        : '유난히 튀는 값은 없었습니다.'),
                figures: boxText
            };
        }

        /* =====================================
        7. 종합 해석 출력
        ===================================== */

        if (!last) {

            return {
                charts: easy,
                summary: [{
                    label: '분석 결과',
                    message: '조회 기간에 해석할 환율 데이터가 없습니다.'
                }]
            };

        }

        const summary = [];

        summary.push({
            label: '전체 흐름',
            title: flowTitle,
            message: hasChange && before !== now
                ? `10만 엔 값이 약 ${manWon(Math.abs(now - before))} ` +
                  `${now > before ? '늘었습니다' : '줄었습니다'}.`
                : hasChange ? '' : period,
            figures: hasChange ? period : ''
        });

        const compare = (label, value) =>
            finite(value)
                ? `${label}${
                    Math.abs(last.rate - value) < 0.5 ? '과' : '보다'
                } ${gapText(last.rate - value)}.`
                : '';

        summary.push({
            label: '지금 위치',
            title: level ? `이 기간에서 ${level}입니다.` : '',
            message: [
                compare('기간 평균', stats.mean),
                compare('최근 60일 평균', last.ma60)
            ].filter(Boolean).join(' '),
            figures: [
                finite(stats.mean)
                    ? `기간 평균은 ${won(stats.mean)}입니다.`
                    : '',
                ma
            ].filter(Boolean).join(' ')
        });

        summary.push({
            label: '최근 변동 폭',
            ...easy.rolling,
            figures: [
                finite(stats.std)
                    ? '평균에서 벗어난 정도(표준편차)는 ' +
                      `${won(stats.std)}입니다.`
                    : '',
                easy.rolling.figures
            ].filter(Boolean).join(' ')
        });

        return {charts: easy, summary};
    }

    return {
        periodLabels,
        dayMs,
        day,
        finite,
        fmt,
        isLong,
        monthlyChanges,
        rateLevel,
        swingChange,
        manWon,
        buildSummary
    };
})();
