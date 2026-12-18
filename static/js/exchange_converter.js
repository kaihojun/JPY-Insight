(() => {
    'use strict';

    const app = document.getElementById('exchange-app');

    if (!app) return;

    const el = name =>
        document.getElementById(`ex-convert-${name}`);

    const direction = el('direction');
    const amount = el('amount');
    const result = el('result');
    const koreanResult = el('korean');
    const inputKorean = el('input-korean');

    if (
        !direction ||
        !amount ||
        !result ||
        !koreanResult ||
        !inputKorean
    ) return;

    let quote = null;
    let failure = Boolean(app.exchangeQuoteError);

    function accept(data) {
        const rate = data?.rate;

        return (
            data &&
            ['FRESH', 'STALE'].includes(data.status) &&
            typeof rate === 'number' &&
            Number.isFinite(rate) &&
            rate > 0
        ) ? data : null;
    }

    quote = accept(app.exchangeQuote);

    // 원본 시장 환율 표시
    const format = n => n.toLocaleString('ko-KR', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });

    // 정수 금액 및 천 단위 쉼표 표시
    const formatInteger = n => n.toLocaleString('ko-KR', {
        maximumFractionDigits: 0
    });

    // 한글 단위 금액 변환
    function formatKoreanAmount(value, currency) {
        let amount = Math.round(value);

        if (!Number.isSafeInteger(amount) || amount < 0) {
            return '—';
        }

        if (amount === 0) {
            return `0${currency}`;
        }

        const units = [
            { value: 1000000000000, label: '조' },
            { value: 100000000, label: '억' },
            { value: 10000, label: '만' }
        ];

        const parts = [];

        for (const unit of units) {
            const count = Math.floor(amount / unit.value);

            if (count > 0) {
                parts.push(
                    `${formatInteger(count)}${unit.label}`
                );

                amount %= unit.value;
            }
        }

        if (amount > 0) {
            parts.push(
                `${formatInteger(amount)}${currency}`
            );

            return parts.join(' ');
        }

        return `${parts.join(' ')} ${currency}`;
    }

    // 입력창 천 단위 쉼표 자동 적용
    function formatAmountInput() {
        const original = amount.value;

        const cursor =
            amount.selectionStart ?? original.length;

        const digitsBeforeCursor =
            original.slice(0, cursor)
                .replace(/,/g, '')
                .length;

        const raw = original.replace(/,/g, '').trim();

        if (raw === '') {
            amount.value = '';
            return;
        }

        // 정수가 아닌 입력은 계산 단계에서 검증
        if (!/^\d+$/.test(raw)) {
            return;
        }

        const numeric = Number(raw);

        if (!Number.isSafeInteger(numeric)) {
            return;
        }

        amount.value = formatInteger(numeric);

        // 입력 중 커서 위치 유지
        if (document.activeElement === amount) {
            let digitCount = 0;
            let position = 0;

            while (
                position < amount.value.length &&
                digitCount < digitsBeforeCursor
            ) {
                if (/\d/.test(amount.value[position])) {
                    digitCount++;
                }

                position++;
            }

            amount.setSelectionRange(
                position,
                position
            );
        }
    }

    function render() {
        const krw = direction.value === 'krw';

        const inputCurrency = krw ? '원' : '엔';
        const outputCurrency = krw ? '엔' : '원';

        el('label').textContent = krw
            ? '원화 금액 (KRW)'
            : '엔화 금액 (JPY)';

        result.textContent = '—';
        koreanResult.textContent = '—';
        inputKorean.textContent = '—';

        // 쉼표 제거 후 숫자로 변환
        const rawAmount = amount.value
            .replace(/,/g, '')
            .trim();

        const n = Number(rawAmount);

        const valid =
            /^\d+$/.test(rawAmount) &&
            Number.isSafeInteger(n) &&
            n >= 0 &&
            n <= 1e12;

        amount.setAttribute(
            'aria-invalid',
            String(!valid)
        );

        // 입력 금액의 한글 단위 표시
        if (valid) {
            inputKorean.textContent =
                formatKoreanAmount(n, inputCurrency)
                    .replace(/ (?=[원엔]$)/, '');
        }

        const status = el('status');

        if (!quote) {
            el('rate').textContent = '적용 환율: —';

            status.textContent =
                '사용 가능한 시장 환율이 없습니다.';

            return;
        }

        // 원 단위 환율 반올림
        const roundedRate = Math.round(quote.rate);

        el('rate').textContent =
            `적용 환율: 100엔 = ${format(quote.rate)}원 ` +
            `(약 ${formatInteger(roundedRate)}원)`;

        if (roundedRate <= 0) {
            status.textContent =
                '반올림한 환율로 계산할 수 없습니다.';

            return;
        }

        const observed = Date.parse(quote.observedAt);

        const stale =
            failure ||
            quote.status === 'STALE' ||
            !Number.isFinite(observed) ||
            Date.now() - observed >= 300000;

        status.textContent = stale
            ? '마지막으로 확인된 시장 환율을 반올림하여 계산합니다. 최신 환율과 다를 수 있습니다.'
            : '최신 수집 시장 환율을 원 단위로 반올림하여 계산합니다.';

        if (!valid) {
            status.textContent +=
                ' 금액은 0 이상 1조 이하의 정수로 입력해 주세요.';

            return;
        }

        // 환전 금액 계산
        const converted = krw
            ? n / roundedRate * 100
            : n * roundedRate / 100;

        if (Number.isFinite(converted)) {
            const roundedAmount = Math.round(converted);

            result.textContent =
                `${formatInteger(roundedAmount)}${outputCurrency}`;

            koreanResult.textContent =
                formatKoreanAmount(
                    roundedAmount,
                    outputCurrency
                );
        }
    }

    // 환율 갱신 이벤트
    app.addEventListener('exchange:rate', event => {
        quote = accept(event.detail);
        failure = false;

        render();
    });

    // 환율 조회 실패 이벤트
    app.addEventListener('exchange:rate-error', event => {
        failure = true;

        if (event.detail?.loginExpired) {
            quote = null;
        }

        render();
    });

    // 입력 금액 변경
    amount.addEventListener('input', () => {
        formatAmountInput();
        render();
    });

    // 변환 방향 변경
    direction.addEventListener('change', render);

    // 최초 화면 로딩
    formatAmountInput();
    render();

})();