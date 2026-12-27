/* JPY Insight: read-only analytics overview. Chart.js 4.5.1. */

(() => {
    'use strict';

    const root = document.getElementById('analyticsPage');

    if (!root) return;

    const $ = id => document.getElementById(id);

    const periods = new Set(['1m', '3m', '6m', '1y', '5y']);

    const periodLabels = {
        '1m': '1개월',
        '3m': '3개월',
        '6m': '6개월',
        '1y': '1년',
        '5y': '5년'
    };

    const colors = {
        rate: '#2563eb',
        ma5: '#ea580c',
        ma20: '#059669',
        ma60: '#9333ea',
        event: '#64748b'
    };

    const dayMs = 86400000;

    const day = date =>
        Date.parse(date + 'T00:00:00Z') / dayMs;

    const dateString = value =>
        new Date(Math.round(value) * dayMs)
            .toISOString()
            .slice(0, 10)
            .replaceAll('-', '.');

    const finite = value =>
        typeof value === 'number' && Number.isFinite(value);

    const fmt = (value, kind = 'number', precision = 4) => {
        if (value == null) return '—';

        if (kind === 'text') {
            return typeof value === 'string' ? value : '—';
        }

        if (!finite(value)) return '—';

        const n = value.toLocaleString('ko-KR', {
            maximumFractionDigits:
                kind === 'integer' ? 0 : precision
        });

        if (kind === 'won') return n + '원';

        if (kind === 'signed') {
            return (value > 0 ? '+' : '') + n + '%';
        }

        return kind === 'percent' ? n + '%' : n;
    };

    const element = (tag, value, className) => {
        const node = document.createElement(tag);

        if (value != null) node.textContent = value;
        if (className) node.className = className;

        return node;
    };

    const get = (obj, path) =>
        path.split('.').reduce((value, key) => value?.[key], obj);

    const charts = new Map();

    let events = [];
    let currentPeriod = root.dataset.defaultPeriod;
    let controller = null;
    let selectedEvent = -1;

    // 기존 차트 제거
    function clearCharts() {
        charts.forEach(chart => chart.destroy());
        charts.clear();

        $('anOverviewPanel').hidden = true;
    }

    // 조회 상태 표시
    function showStatus(message, error = false) {
        $('anStatus').textContent = message;

        $('anStatus').classList.toggle(
            'text-danger',
            error
        );
    }

    // 분석 기간 버튼 설정
    function setPeriod(period) {
        root.querySelectorAll('[data-an-period]').forEach(button => {
            const active = button.dataset.anPeriod === period;

            button.classList.toggle('active', active);

            button.setAttribute(
                'aria-pressed',
                String(active)
            );
        });
    }

    // 공통 차트 생성
    function makeChart(
        id,
        type,
        data,
        options = {},
        plugins = []
    ) {
        const canvas = $(id);
        const holder = canvas.parentElement;

        const hasData = data.datasets.some(ds =>
            ds.data.some(p =>
                finite(
                    typeof p === 'object' && p !== null
                        ? p.y
                        : p
                )
            )
        );

        holder.hidden = !hasData;
        $(id + 'Empty').hidden = hasData;

        if (!hasData) return;

        const chart = new window.Chart(canvas, {
            type,
            data,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                ...options
            },
            plugins
        });

        charts.set(id, chart);
    }

    // 날짜 기반 차트 공통 옵션
    function dateOptions(result, yTitle, extra = {}) {
        return {
            interaction: {
                mode: 'nearest',
                axis: 'x',
                intersect: false
            },

            scales: {
                x: {
                    type: 'linear',
                    min: day(result.start_date),
                    max: day(result.end_date),

                    afterBuildTicks: window.jpyDates.evenDayTicks,

                    ticks: {
                        autoSkip: false,
                        maxRotation: 0,
                        callback: dateString
                    },

                    grid: {
                        display: false
                    },

                    title: {
                        display: true,
                        text: '관측 날짜'
                    }
                },

                y: {
                    title: {
                        display: true,
                        text: yTitle
                    }
                }
            },

            plugins: {
                tooltip: {
                    callbacks: {
                        title: items =>
                            items.length
                                ? dateString(items[0].parsed.x)
                                : '',

                        label: item =>
                            item.dataset.label + ': ' +
                            fmt(
                                item.parsed.y,
                                yTitle.includes('%')
                                    ? 'percent'
                                    : 'number'
                            )
                    }
                }
            },

            ...extra
        };
    }

    // 선형 차트 데이터 구성
    function lineData(series, key, label, color) {
        return {
            label,

            data: series.map(row => ({
                x: day(row.date),
                y: finite(row[key]) ? row[key] : null
            })),

            borderColor: color,
            backgroundColor: color,
            borderWidth: 1.8,

            pointRadius: series.length > 90 ? 0 : 2,
            pointHoverRadius: 4,

            tension: 0,
            spanGaps: false
        };
    }

    // 경제 이벤트 세로선 플러그인
    const eventLines = {
        id: 'analyticsEventLines',

        afterDatasetsDraw(chart) {
            const { ctx, chartArea, scales } = chart;

            if (!chartArea) return;

            ctx.save();

            ctx.beginPath();

            ctx.rect(
                chartArea.left,
                chartArea.top,
                chartArea.width,
                chartArea.height
            );

            ctx.clip();

            const dates = new Set(
                events.map(event => event.event_date)
            );

            const activeDate =
                events[selectedEvent]?.event_date;

            for (const date of dates) {
                const x = scales.x.getPixelForValue(
                    day(date)
                );

                if (!finite(x)) continue;

                ctx.strokeStyle =
                    date === activeDate
                        ? '#9333ea'
                        : 'rgba(100,116,139,.48)';

                ctx.lineWidth =
                    date === activeDate ? 2 : 1;

                ctx.setLineDash([4, 4]);

                ctx.beginPath();
                ctx.moveTo(x, chartArea.top);
                ctx.lineTo(x, chartArea.bottom);
                ctx.stroke();
            }

            ctx.restore();
        }
    };

    // 통계분석 그래프 생성
    function renderCharts(result) {
        const series = result.series;

        // 상단 엔화 환율 추이 그래프
        $('anOverviewPanel').hidden = false;

        const overviewDataset = {
            ...lineData(series, 'rate', '환율', colors.rate),
            fill: 'start',
            backgroundColor: 'rgba(37, 99, 235, 0.08)',
            pointBackgroundColor: '#2563eb',
            borderWidth: 2
        };

        const overviewOptions = dateOptions(
            result,
            '원 / 100 JPY'
        );

        overviewOptions.plugins.legend = {
            display: false
        };

        makeChart(
            'anOverviewRate',
            'line',
            {
                datasets: [overviewDataset]
            },
            overviewOptions
        );

        /*
         * 1. 환율 추세 및 이동평균
         */

        const trendOpts = dateOptions(
            result,
            '원 / 100 JPY'
        );

        trendOpts.onClick = (click, _items, chart) => {
            if (
                !finite(click.x) ||
                !finite(click.y) ||
                click.y < chart.chartArea.top ||
                click.y > chart.chartArea.bottom
            ) {
                return;
            }

            let nearest = -1;
            let distance = 9;

            events.forEach((event, i) => {
                const d = Math.abs(
                    chart.scales.x.getPixelForValue(
                        day(event.event_date)
                    ) - click.x
                );

                if (d < distance) {
                    nearest = i;
                    distance = d;
                }
            });

            if (nearest >= 0) {
                $('anEventSelect').value = String(nearest);
                selectEvent(nearest);
            }
        };

        makeChart(
            'anTrend',
            'line',
            {
                datasets: [
                    lineData(series, 'rate', '환율', colors.rate),
                    lineData(series, 'ma5', 'MA5', colors.ma5),
                    lineData(series, 'ma20', 'MA20', colors.ma20),
                    lineData(series, 'ma60', 'MA60', colors.ma60)
                ]
            },
            trendOpts,
            [eventLines]
        );

        /*
         * 2. 관측일별 환율 변화율
         */

        makeChart(
            'anReturns',
            'bar',
            {
                datasets: [
                    {
                        label: '환율 변화율',

                        data: series.map(r => ({
                            x: day(r.date),
                            y: r.simple_return_pct
                        })),

                        backgroundColor: series.map(r =>
                            r.simple_return_pct > 0
                                ? '#dc2626'
                                : r.simple_return_pct < 0
                                    ? '#2563eb'
                                    : '#94a3b8'
                        ),

                        maxBarThickness: 12
                    }
                ]
            },
            dateOptions(result, '변화율 (%)')
        );

        /*
         * 3. 이동 변동성
         */

        makeChart(
            'anVolatility',
            'line',
            {
                datasets: [
                    lineData(
                        series,
                        'volatility20_pct',
                        '20일',
                        '#ea580c'
                    ),

                    lineData(
                        series,
                        'volatility60_pct',
                        '60일',
                        '#9333ea'
                    )
                ]
            },
            dateOptions(result, '연율화 변동성 (%)')
        );

        /*
         * 4. 환율 히스토그램
         */

        const bins = result.distribution.histogram.bins;

        makeChart(
            'anHistogram',
            'bar',
            {
                labels: bins.map(b =>
                    fmt(b.start, 'number', 2) +
                    ' ~ ' +
                    fmt(b.end, 'number', 2)
                ),

                datasets: [
                    {
                        label: '관측 빈도',

                        data: bins.map(b => b.count),

                        backgroundColor: '#60a5fa',
                        borderColor: '#2563eb',
                        borderWidth: 1,

                        barPercentage: 1,
                        categoryPercentage: 1
                    }
                ]
            },
            {
                scales: {
                    y: {
                        beginAtZero: true,

                        ticks: {
                            precision: 0
                        },

                        title: {
                            display: true,
                            text: '관측 건수'
                        }
                    },

                    x: {
                        ticks: {
                            maxRotation: 45,
                            autoSkip: true
                        },

                        title: {
                            display: true,
                            text: '원 / 100 JPY'
                        }
                    }
                },

                plugins: {
                    legend: {
                        display: false
                    },

                    tooltip: {
                        callbacks: {
                            title: items => {
                                const b = bins[items[0].dataIndex];

                                return (
                                    '[' +
                                    fmt(b.start) +
                                    ', ' +
                                    fmt(b.end) +
                                    (b.right_inclusive ? ']' : ')')
                                );
                            }
                        }
                    }
                }
            }
        );
    }

    // SVG 요소 생성
    function svgEl(tag, attrs, text) {
        const el = document.createElementNS(
            'http://www.w3.org/2000/svg',
            tag
        );

        for (const [k, v] of Object.entries(attrs)) {
            el.setAttribute(k, String(v));
        }

        if (text != null) {
            el.textContent = text;
        }

        return el;
    }

    // 상자그림 및 이상치 표시
    function renderBoxplot(box) {
        const host = $('anBoxplot');
        const tbody = $('anOutliers');

        host.replaceChildren();
        tbody.replaceChildren();

        $('anOutlierCount').textContent =
            'IQR 이상치 후보 ' +
            fmt(box.outlier_count, 'integer') +
            '건';

        if (
            !box.count ||
            !finite(box.min) ||
            !finite(box.max)
        ) {
            $('anBoxplotSummary').textContent =
                '계산 가능한 데이터가 없습니다.';

            return;
        }

        const range = box.max - box.min;

        const pad =
            range === 0
                ? Math.max(1, Math.abs(box.min) * 0.005)
                : range * 0.06;

        const low = box.min - pad;
        const high = box.max + pad;

        const x = v =>
            45 + (v - low) / (high - low) * 710;

        const svg = svgEl('svg', {
            viewBox: '0 0 800 155',
            'aria-hidden': 'true'
        });

        const add = (tag, attrs, text) => {
            const node = svgEl(tag, attrs, text);

            svg.append(node);

            return node;
        };

        const line = (
            x1,
            y1,
            x2,
            y2,
            stroke,
            width = 1
        ) =>
            add('line', {
                x1,
                y1,
                x2,
                y2,
                stroke,
                'stroke-width': width
            });

        // X축 생성
        line(45, 112, 755, 112, '#94a3b8');

        for (let i = 0; i <= 5; i++) {
            const v = low + (high - low) * i / 5;
            const px = x(v);

            line(px, 112, px, 119, '#94a3b8');

            add(
                'text',
                {
                    x: px,
                    y: 136,
                    'font-size': 13,
                    'text-anchor': 'middle',
                    fill: '#475569'
                },
                v.toLocaleString('ko-KR', {
                    maximumFractionDigits: 2
                })
            );
        }

        // 상자그림 수염
        line(
            x(box.lower_whisker),
            62,
            x(box.upper_whisker),
            62,
            '#64748b',
            2
        );

        for (const v of [
            box.lower_whisker,
            box.upper_whisker
        ]) {
            line(x(v), 43, x(v), 81, '#64748b', 2);
        }

        // 제1사분위수 ~ 제3사분위수
        add('rect', {
            x: x(box.q1),
            y: 37,

            width: Math.max(
                1,
                x(box.q3) - x(box.q1)
            ),

            height: 50,

            fill: '#dbeafe',
            stroke: '#2563eb',
            'stroke-width': 2
        });

        // 중앙값 표시
        line(
            x(box.median),
            37,
            x(box.median),
            87,
            '#2563eb',
            3
        );

        // 이상치 후보 표시
        for (const outlier of box.outliers) {
            const dot = add('circle', {
                cx: x(outlier.rate),
                cy: 62,
                r: 3.7,

                fill: '#dc2626',
                'fill-opacity': 0.75
            });

            dot.append(
                svgEl(
                    'title',
                    {},
                    window.jpyDates.dots(outlier.date) +
                    ' · ' +
                    fmt(outlier.rate, 'won')
                )
            );

            const tr = element('tr');

            tr.append(
                element('td', window.jpyDates.dots(outlier.date)),

                element(
                    'td',
                    fmt(outlier.rate, 'won')
                ),

                element(
                    'td',
                    outlier.side === 'LOWER'
                        ? '하단'
                        : '상단'
                )
            );

            tbody.append(tr);
        }

        host.append(svg);

        $('anBoxplotSummary').textContent =
            `하단 수염 ${fmt(box.lower_whisker, 'won')} · ` +
            `Q1 ${fmt(box.q1, 'won')} · ` +
            `중앙값 ${fmt(box.median, 'won')} · ` +
            `Q3 ${fmt(box.q3, 'won')} · ` +
            `상단 수염 ${fmt(box.upper_whisker, 'won')} · ` +
            `IQR ${fmt(box.iqr, 'won')}`;

        if (!box.outliers.length) {
            const row = element('tr');

            const cell = element(
                'td',
                '이상치 후보가 없습니다.',
                'text-muted'
            );

            cell.colSpan = 3;

            row.append(cell);
            tbody.append(row);
        }
    }

    // 뉴스 영향 분류
    const impacts = {
        STRONG: '엔화 강세 요인',
        WEAK: '엔화 약세 요인',
        NEUTRAL: '중립',
        UNCERTAIN: '영향 불확실'
    };

    // 뉴스 링크 유효성 확인
    function safeLink(value) {
        if (
            typeof value !== 'string' ||
            /[\s\\\x00-\x1f\x7f]/.test(value)
        ) {
            return null;
        }

        try {
            const u = new URL(value);

            return (
                ['https:', 'http:'].includes(u.protocol) &&
                u.hostname &&
                !u.username &&
                !u.password
            )
                ? u.href
                : null;

        } catch {
            return null;
        }
    }

    // 화면에 표시하는 기관 이름 (news/constants.py와 동일)
    const sourceLabels = {
        'Bank of Japan': '일본은행 (BOJ)',
        'Federal Reserve': '미국 연준 (Fed)',
        'Bank of Korea': '한국은행 (BOK)',
        'Ministry of Finance Japan': '일본 재무성 (MOF)',
        'Bureau of Economic Analysis': '미국 경제분석국 (BEA)',
        'Bureau of Labor Statistics': '미국 노동통계국 (BLS)'
    };

    const sourceCountries = {
        'Bank of Japan': '일본',
        'Ministry of Finance Japan': '일본',
        'Federal Reserve': '미국',
        'Bureau of Economic Analysis': '미국',
        'Bureau of Labor Statistics': '미국',
        'Bank of Korea': '한국'
    };

    // 경제 이벤트 상세 정보 표시
    function selectEvent(index) {
        selectedEvent = index;

        const detail = $('anEventDetail');
        const event = events[index];

        detail.replaceChildren();
        detail.hidden = !event;

        if (event) {
            detail.append(
                element(
                    'h6',
                    event.title,
                    'fw-bold'
                ),

                element(
                    'p',
                    `${window.jpyDates.dots(event.event_date)} · ` +
                    `${sourceLabels[event.source] || event.source} · ` +
                    `${event.category} · ` +
                    `${impacts[event.impact] || '영향 불확실'}`,
                    'an-note'
                )
            );

            detail.append(
                element(
                    'p',
                    '발행 시각(KST): ' +
                    (window.jpyDates.dateTime(event.published_at) || '—'),
                    'an-note'
                )
            );

            const summary = element('p', null, 'an-wrap');

            if (event.summary) {
                summary.append(
                    element(
                        'span',
                        'AI 요약',
                        'badge bg-light text-dark border me-1'
                    ),
                    ' ',
                    event.summary
                );
            } else {
                summary.textContent = '저장된 AI 요약이 없습니다.';
            }

            detail.append(summary);

            // 일본 재무성 이용 조건(PDL1.0)에 따른 출처 및 가공 표시
            if (
                event.summary &&
                event.source === 'Ministry of Finance Japan'
            ) {
                detail.append(
                    element(
                        'div',
                        'ⓘ 일본 재무성 자료(PDL1.0)를 JPY Insight가 AI로 가공',
                        'source-notice'
                    )
                );
            }

            const grid = element(
                'div',
                null,
                'an-event-grid'
            );

            for (const [label, key] of [
                ['직전 관측', 'before'],
                ['이벤트 당일', 'same_day'],
                ['직후 관측', 'after']
            ]) {
                const point = event[key];
                const card = element('div');

                card.append(
                    element(
                        'div',
                        label,
                        'an-note'
                    ),

                    element(
                        'strong',
                        point
                            ? fmt(point.rate, 'won')
                            : '미관측'
                    ),

                    element(
                        'div',
                        point ? window.jpyDates.dots(point.date) : '—',
                        'an-note'
                    )
                );

                grid.append(card);
            }

            detail.append(grid);

            for (const [label, key] of [
                ['직전 → 당일', 'before_to_event_pct'],
                ['당일 → 직후', 'event_to_after_pct'],
                ['직전 → 직후', 'before_to_after_pct']
            ]) {
                const value = event[key];

                detail.append(
                    element(
                        'p',
                        label + ': ' + fmt(value, 'signed'),

                        finite(value)
                            ? (
                                value > 0
                                    ? 'an-up'
                                    : value < 0
                                        ? 'an-down'
                                        : ''
                            ) + ' mb-1'
                            : 'an-note mb-1'
                    )
                );
            }

            const href = safeLink(event.source_url);

            if (href) {
                const link = element(
                    'a',
                    '뉴스 원문 보기',
                    'btn btn-outline-primary btn-sm mt-2'
                );

                link.href = href;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';

                detail.append(link);
            }
        }

        charts.get('anTrend')?.draw();
    }

    // 경제 이벤트 목록 표시
    function renderEvents(data) {
        events = data.events;

        const select = $('anEventSelect');

        select.replaceChildren();

        $('anEventCount').textContent =
            `이벤트 뉴스 ${data.event_count}건 · ` +
            `당일 관측 ${data.same_day_count}건 · ` +
            `전후 비교 가능 ${data.before_after_count}건`;

        if (!events.length) {
            select.append(
                element(
                    'option',
                    '조회 기간에 저장된 주요 경제 이벤트가 없습니다.'
                )
            );

            select.disabled = true;

            selectEvent(-1);

            return;
        }

        events.forEach((event, i) => {
            const opt = element(
                'option',
                window.jpyDates.dots(event.event_date) +
                ' · ' + event.title
            );

            opt.value = String(i);

            select.append(opt);
        });

        select.disabled = false;
        select.value = '0';

        selectEvent(0);
    }

    // API 응답 데이터 검증
    function validate(result, period) {
        if (
            !result ||
            result.period !== period ||
            !Array.isArray(result.series) ||
            result.count !== result.series.length ||
            !result.statistics ||
            !result.volatility ||
            !result.quality ||
            !Array.isArray(
                result.distribution?.histogram?.bins
            ) ||
            !Array.isArray(
                result.distribution?.boxplot?.outliers
            ) ||
            !Array.isArray(result.events?.events) ||
            !finite(day(result.start_date)) ||
            !finite(day(result.end_date))
        ) {
            throw new Error(
                '잘못된 분석 API 응답입니다.'
            );
        }
    }

    /*
     * 통계분석 종합 해석
     *
     * AI API를 사용하지 않고
     * 기존 통계 데이터를 기반으로 자동 해석
     */

    function renderSummary(result) {

        const host = $('anSummary');

        host.replaceChildren();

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


        // 종합 해석 카드 생성
        const add = (label, message) => {

            const row = element(
                'div',
                null,
                'an-summary-item'
            );

            row.append(
                element('strong', label),
                element('p', message, 'mb-0')
            );

            host.append(row);

        };


        // 그래프별 해석 표시
        const write = (id, message) => {

            const node = $(id);

            if (node) {
                node.textContent = message;
            }

        };


        let trend = empty;
        let ma = '';
        let returns = empty;

        let rolling = empty;
        let distribution = empty;
        let boxText = empty;

        let period = empty;
        let recent = empty;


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
                `최고 ${won(max.rate)}(${window.jpyDates.dots(max.date)})가 ` +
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
                ['ma5', '5개'],
                ['ma20', '20개'],
                ['ma60', '60개']
            ]

                .filter(([key]) => finite(last[key]))

                .map(([key, label]) => {

                    const diff = rounded(
                        last.rate - last[key]
                    );

                    return (
                        `최근 ${label} 관측값 평균` +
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

                recent = ma;

            } else {

                recent =
                    '마지막 관측일에 비교 가능한 이동평균이 없습니다.';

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

                `. 구간별 ${maxCount}건으로 ` +
                `각각 전체 ${total}건 중 ` +
                `${pct(maxCount / total * 100)}입니다.`;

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
        6. 그래프별 해석 적용
        ===================================== */

        write(
            'anTrendExplain',
            [trend, ma].filter(Boolean).join(' ')
        );

        write(
            'anReturnsExplain',
            returns
        );

        write(
            'anVolatilityExplain',
            rolling
        );

        write(
            'anHistogramExplain',
            distribution
        );

        write(
            'anBoxExplain',
            boxText
        );


        /* =====================================
        7. 종합 해석 출력
        ===================================== */

        if (!series.length) {

            add(
                '분석 결과',
                '조회 기간에 해석할 환율 데이터가 없습니다.'
            );

            return;

        }


        add(
            '전체 환율 흐름',

            period +

            (
                finite(stats.mean)
                    ? ` 기간 평균은 ${won(stats.mean)}입니다.`
                    : ''
            )
        );

        add(
            '최근 환율 위치',
            recent
        );

        add(
            '환율 변동 정도',

            (
                finite(stats.std)

                    ? `환율 수준의 표준편차는 ${won(stats.std)}으로 ` +
                    '평균 주변의 흩어짐 정도를 나타냅니다. '

                    : ''
            ) +

            rolling
        );

        add(
            '주요 환율 분포',
            distribution
        );

        add(
            '이상치 분석',
            boxText
        );

    }

    // 한눈에 보는 결과: 이미 계산된 값과 정해진 규칙만 사용 (AI 미사용)
    function renderConclusion(result) {
        const rows = result.series.filter(row => finite(row.rate));
        const last = rows[rows.length - 1];

        $('anConclusion').hidden = !last;

        if (!last) return;

        const won = value => fmt(value, 'won', 2);
        const pct = value => fmt(value, 'percent', 2);
        const rounded = value => Number(value.toFixed(2));

        const {min, max, mean} = result.statistics;
        const box = result.distribution.boxplot;
        const change = result.volatility.period_return_pct;
        const lastDate = window.jpyDates.dots(last.date).slice(5);

        const hasRange = [min, max, mean].every(finite) && max > min;
        const hasChange = rows.length > 1 && finite(change);
        const moved = hasChange ? rounded(change) : 0;
        const tone = moved > 0 ? 'an-up' : moved < 0 ? 'an-down' : '';

        // 상자그림의 하위·상위 25% 경계로 위치 판단
        const level =
            !hasRange || !finite(box.q1) || !finite(box.q3)
                ? null
                : last.rate < box.q1
                    ? '낮은 편'
                    : last.rate > box.q3
                        ? '높은 편'
                        : '중간 수준';

        const headline = $('anHeadline');

        headline.replaceChildren();

        if (hasChange) {
            headline.append(
                `최근 ${periodLabels[result.period]} 동안 엔화는 `,
                element(
                    'span',
                    moved
                        ? `${pct(Math.abs(change))} ` +
                          (moved > 0 ? '올랐습니다' : '내렸습니다')
                        : '거의 변하지 않았습니다',
                    tone
                ),
                '. '
            );
        }

        headline.append(
            level
                ? `마지막 환율은 이 기간에서 ${level}입니다.`
                : `마지막 환율은 ${won(last.rate)}입니다.`
        );

        // 최저와 최고 사이의 위치
        $('anPosition').hidden = !hasRange;

        if (hasRange) {
            const place = value => Math.min(
                100,
                Math.max(0, (value - min) / (max - min) * 100)
            );

            const now = place(last.rate);

            $('anPositionNow').textContent =
                `마지막 환율(${lastDate}) ${won(last.rate)}`;

            // 글자가 막대 밖으로 나가지 않도록 위치만큼 당김
            $('anPositionNow').style.left = `${now}%`;
            $('anPositionNow').style.transform = `translateX(-${now}%)`;

            $('anPositionDot').style.left = `${now}%`;
            $('anPositionMean').style.left = `${place(mean)}%`;

            $('anPositionMin').textContent = `최저 ${won(min)}`;
            $('anPositionAverage').textContent = `┃ 평균 ${won(mean)}`;
            $('anPositionMax').textContent = `최고 ${won(max)}`;
        }

        const points = $('anPoints');

        points.replaceChildren();

        const add = (label, title, message, className) => {
            const card = element('div');

            card.append(
                element('span', label, 'an-note'),
                element('strong', title, className),
                element('p', message, 'an-note mb-0')
            );

            points.append(card);
        };

        if (hasChange) {
            add(
                '기간 흐름',
                moved > 0 ? '▲ 상승' : moved < 0 ? '▼ 하락' : '변화 거의 없음',
                `시작 ${won(rows[0].rate)}, 마지막 ${won(last.rate)}입니다.`,
                tone
            );
        }

        if (finite(last.ma60)) {
            const gap = rounded(last.rate - last.ma60);

            add(
                '최근 위치',
                gap > 0
                    ? '60일 평균보다 높음'
                    : gap < 0
                        ? '60일 평균보다 낮음'
                        : '60일 평균과 같음',
                `최근 60개 관측값 평균은 ${won(last.ma60)}` +
                (
                    gap
                        ? `이며, 차이는 ${won(Math.abs(gap))}입니다.`
                        : '입니다.'
                )
            );
        }

        const short = last.volatility20_pct;
        const long = last.volatility60_pct;

        if (finite(short) && finite(long) && long > 0) {
            // 차이가 10% 이내면 비슷한 것으로 표시
            const ratio = short / long;

            add(
                '최근 출렁임',
                ratio < 0.9
                    ? '잠잠해짐'
                    : ratio > 1.1
                        ? '커짐'
                        : '비슷함',
                `20일 변동성 ${pct(short)}, 60일 변동성 ${pct(long)}입니다.`
            );
        }
    }

    // 서버가 고른 공식 발표(일본 우선)와 발표 전후 환율
    function renderRecentEvents(data) {
        const list = $('anRecentEvents');

        const recent = (data.highlight_ids || [])
            .map(id => data.events.findIndex(event => event.news_id === id))
            .filter(index => index >= 0)
            .map(index => ({event: data.events[index], index}));

        list.replaceChildren();

        $('anRecentNote').textContent = recent.length
            ? '최근 일본 발표를 먼저 보여 줍니다. ' +
              '미국·한국 발표도 원/엔 환율에 영향을 줄 수 있어 함께 표시합니다. ' +
              '한국어 제목은 AI가 정리했습니다.'
            : '이 기간에 보여 줄 주요 공식 발표가 없습니다.';

        for (const {event, index} of recent) {
            const item = element('li');
            const text = element('div');

            const meta = element('span', null, 'an-note');
            const country = sourceCountries[event.source];

            if (country) {
                meta.append(
                    element(
                        'span',
                        country,
                        'badge me-2 ' + (
                            country === '일본'
                                ? 'bg-primary'
                                : 'bg-light text-dark border'
                        )
                    )
                );
            }

            meta.append(
                `${window.jpyDates.dots(event.event_date)} · ` +
                (sourceLabels[event.source] || event.source)
            );

            text.append(meta, element('strong', event.title));

            // 일본 재무성 이용 조건(PDL1.0)에 따른 출처 및 가공 표시
            if (event.source === 'Ministry of Finance Japan') {
                text.append(
                    element(
                        'div',
                        'ⓘ 일본 재무성 자료(PDL1.0)를 JPY Insight가 AI로 가공',
                        'source-notice'
                    )
                );
            }

            // 발표 후 관측값이 아직 없으면 당일 환율까지만 비교
            const [end, value] = event.after
                ? [event.after, event.before_to_after_pct]
                : [event.same_day, event.before_to_event_pct];

            const rate = element('div', null, 'an-recent-rate');

            if (event.before && end && finite(value)) {
                const short = point =>
                    window.jpyDates.dots(point.date).slice(5);

                rate.append(
                    element(
                        'strong',
                        fmt(value, 'signed', 2),
                        value > 0 ? 'an-up' : value < 0 ? 'an-down' : ''
                    ),
                    element(
                        'span',
                        `${short(event.before)} ` +
                        `${fmt(event.before.rate, 'won', 2)} → ` +
                        `${short(end)} ${fmt(end.rate, 'won', 2)}`,
                        'an-note'
                    )
                );
            } else {
                rate.append(
                    element('span', '비교할 환율이 아직 없습니다', 'an-note')
                );
            }

            const button = element(
                'button',
                '자세히',
                'btn btn-outline-primary btn-sm'
            );

            button.type = 'button';
            button.setAttribute('aria-label', `${event.title} 자세히 보기`);

            button.addEventListener('click', () => {
                $('anEventSelect').value = String(index);
                selectEvent(index);
                $('anEventPanel').scrollIntoView({block: 'start'});
            });

            item.append(text, rate, button);
            list.append(item);
        }
    }

    // 전체 분석 결과 표시
    function render(result) {
        root.querySelectorAll(
            '[data-an-value]'
        ).forEach(node => {
            const value = get(
                result,
                node.dataset.anValue
            );

            node.textContent = fmt(
                value,
                node.dataset.format,

                node.classList.contains('an-kpi')
                    ? 2
                    : 4
            );

            node.classList.toggle(
                'an-up',

                node.dataset.format === 'signed' &&
                finite(value) &&
                value > 0
            );

            node.classList.toggle(
                'an-down',

                node.dataset.format === 'signed' &&
                finite(value) &&
                value < 0
            );
        });

        $('anMissingDates').textContent =
            (
                result.quality.unobserved_weekdays || []
            ).join(', ') || '없음';

        $('anResults').hidden = false;

        renderConclusion(result);
        renderSummary(result);
        renderEvents(result.events);
        renderRecentEvents(result.events);
        renderCharts(result);
        renderBoxplot(result.distribution.boxplot);
    }

    // 분석 데이터 조회
    async function load(period) {
        if (!periods.has(period)) return;

        controller?.abort();

        const request = new AbortController();

        controller = request;
        currentPeriod = period;

        setPeriod(period);
        clearCharts();

        $('anConclusion').hidden = true;
        $('anResults').hidden = true;
        $('anLogin').hidden = true;

        showStatus(
            '분석 데이터를 불러오는 중입니다.'
        );

        try {
            if (typeof window.Chart !== 'function') {
                throw new Error(
                    'Chart.js를 불러오지 못했습니다. ' +
                    '인터넷 연결을 확인한 뒤 페이지를 새로고침하세요.'
                );
            }

            const url = new URL(
                root.dataset.apiUrl,
                window.location.origin
            );

            url.searchParams.set(
                'period',
                period
            );

            const response = await fetch(url, {
                credentials: 'same-origin',
                cache: 'no-store',
                signal: request.signal
            });

            if (controller !== request) return;

            // 로그인 상태 검증
            if (
                response.redirected ||
                response.status === 401 ||
                response.status === 403
            ) {
                const link = $('anLogin');

                link.href = window.location.href;
                link.hidden = false;

                throw new Error(
                    '로그인 상태를 확인하고 다시 로그인하세요.'
                );
            }

            // HTTP 응답 상태 검증
            if (!response.ok) {
                throw new Error(
                    `분석 조회 실패 (HTTP ${response.status}). 다시 조회하세요.`
                );
            }

            // JSON 응답 검증
            if (
                !(
                    response.headers.get('content-type') || ''
                ).includes('application/json')
            ) {
                throw new Error(
                    'JSON 응답을 받지 못했습니다. 로그인 상태를 확인하세요.'
                );
            }

            const result = await response.json();

            if (controller !== request) return;

            validate(result, period);

            render(result);

            showStatus(
                `${window.jpyDates.dots(result.start_date)} ~ ` +
                `${window.jpyDates.dots(result.end_date)} · ` +

                `${result.source} · ` +

                `실제 관측 ${fmt(result.count, 'integer')}건` +

                (
                    result.count === 0
                        ? ' · 조회 기간에 환율 데이터가 없습니다.'
                        : ''
                )
            );

        } catch (error) {
            if (
                error.name === 'AbortError' ||
                controller !== request
            ) {
                return;
            }

            clearCharts();

            $('anConclusion').hidden = true;
            $('anResults').hidden = true;

            showStatus(
                error.message ||
                '분석 데이터를 조회하지 못했습니다.',
                true
            );

        } finally {
            if (controller === request) {
                controller = null;
            }
        }
    }

    // 조회 기간 변경 이벤트
    root.querySelectorAll(
        '[data-an-period]'
    ).forEach(button => {
        button.addEventListener(
            'click',

            () => load(
                button.dataset.anPeriod
            )
        );
    });

    // 다시 조회 버튼 이벤트
    $('anReload').addEventListener(
        'click',
        () => load(currentPeriod)
    );

    // 경제 이벤트 선택
    $('anEventSelect').addEventListener(
        'change',

        event => selectEvent(
            Number(event.target.value)
        )
    );

    // 최초 페이지 로딩
    load(
        periods.has(currentPeriod)
            ? currentPeriod
            : '1y'
    );

})();