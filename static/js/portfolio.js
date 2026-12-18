(() => {

    "use strict";

    const form = document.getElementById("portfolioForm");

    if (!form) {
        return;
    }

    const amountInput = form.querySelector('[name="amount_jpy"]');
    const rateInput = form.querySelector('[name="rate"]');

    const amountKorean = document.getElementById("pfAmountKorean");
    const preview = document.getElementById("pfPreview");
    const previewLabel = document.getElementById("pfPreviewLabel");
    const previewAmount = document.getElementById("pfPreviewAmount");
    const previewKorean = document.getElementById("pfPreviewKorean");
    const previewRate = document.getElementById("pfPreviewRate");

    if (
        !amountInput ||
        !rateInput ||
        !amountKorean ||
        !preview ||
        !previewLabel ||
        !previewAmount ||
        !previewKorean ||
        !previewRate
    ) {
        return;
    }

    const MAX_AMOUNT = 999999999999999n;


    // 천 단위 쉼표
    function formatInteger(value) {

        return value.toLocaleString("ko-KR");

    }


    // 한글 금액 단위 표시
    function formatKoreanAmount(value, currency) {

        if (value === 0n) {
            return `0${currency}`;
        }

        const units = [
            [100000000000000000000n, "해"],
            [10000000000000000n, "경"],
            [1000000000000n, "조"],
            [100000000n, "억"],
            [10000n, "만"]
        ];

        let remaining = value;
        const parts = [];

        for (const [size, unit] of units) {

            const count = remaining / size;

            if (count > 0n) {

                parts.push(`${formatInteger(count)}${unit}`);

                remaining %= size;

            }
        }

        if (remaining > 0n) {

            parts.push(formatInteger(remaining));

        }

        return parts.join(" ") + currency;

    }


    // 입력란 숫자 추출
    function parseAmount() {

        const raw = amountInput.value.replace(/,/g, "");

        if (!/^[0-9]+$/.test(raw)) {
            return null;
        }

        const amount = BigInt(raw);

        if (amount <= 0n || amount > MAX_AMOUNT) {
            return null;
        }

        return amount;

    }


    // 엔화 수량 입력 시 자동 쉼표 적용
    function formatAmountInput() {

        const original = amountInput.value;

        amountInput.setCustomValidity("");

        if (!original) {
            return;
        }

        const raw = original.replace(/,/g, "");

        if (!/^[0-9]+$/.test(raw)) {

            amountInput.setCustomValidity(
                "엔화 수량은 정수로 입력해 주세요."
            );

            return;

        }

        const amount = BigInt(raw);

        if (amount > MAX_AMOUNT) {

            amountInput.setCustomValidity(
                "엔화 수량은 최대 15자리까지 입력할 수 있습니다."
            );

            return;

        }

        if (amount === 0n) {

            amountInput.setCustomValidity(
                "거래 엔화 수량은 0보다 커야 합니다."
            );

        }

        const cursor = amountInput.selectionStart
            ?? original.length;

        const digitsBeforeCursor = original
            .slice(0, cursor)
            .replace(/[^0-9]/g, "")
            .length;

        const formatted = formatInteger(amount);

        amountInput.value = formatted;

        // 쉼표가 추가되어도 입력 커서 위치 유지
        let position = 0;
        let digitCount = 0;

        while (
            position < formatted.length &&
            digitCount < digitsBeforeCursor
        ) {

            if (/[0-9]/.test(formatted[position])) {
                digitCount++;
            }

            position++;

        }

        amountInput.setSelectionRange(position, position);

    }


    // 환율을 소수점 4자리 정수로 변환
    // 예: 834.43 → 8344300
    function parseRate() {

        const raw = rateInput.value.trim();

        if (!rateInput.validity.valid) {
            return null;
        }

        const match = raw.match(
            /^([0-9]*)(?:\.([0-9]*))?$/
        );

        if (!match || raw === "" || raw === ".") {
            return null;
        }

        const integer = (match[1] || "0")
            .replace(/^0+(?=\d)/, "");

        const fraction = match[2] || "";

        if (
            integer.length > 8 ||
            fraction.length > 4
        ) {
            return null;
        }

        const scaledRate =
            BigInt(integer) * 10000n +
            BigInt(fraction.padEnd(4, "0"));

        if (scaledRate <= 0n) {
            return null;
        }

        return scaledRate;

    }


    // 적용 환율 표시
    function formatRate(scaledRate) {

        const integer = scaledRate / 10000n;

        const fraction = (scaledRate % 10000n)
            .toString()
            .padStart(4, "0")
            .replace(/0+$/, "")
            .padEnd(2, "0");

        return `${formatInteger(integer)}.${fraction}`;

    }


    // 거래 금액 계산 및 미리보기
    function renderPreview() {

        const selectedType = form.querySelector(
            '[name="transaction_type"]:checked'
        )?.value;

        const amount = parseAmount();
        const scaledRate = parseRate();

        previewLabel.textContent =
            selectedType === "BUY"
                ? "매수 금액"
                : selectedType === "SELL"
                    ? "매도 금액"
                    : "거래 금액 미리보기";


        // 한글 엔화 수량 표시
        amountKorean.textContent =
            amount !== null
                ? formatKoreanAmount(amount, "엔")
                : "—";


        // 적용 환율 표시
        previewRate.textContent =
            scaledRate !== null
                ? `적용 환율: 100엔 = ${formatRate(scaledRate)}원`
                : "적용 환율: —";


        if (
            amount === null ||
            scaledRate === null
        ) {

            previewAmount.textContent = "—";
            previewKorean.textContent = "—";

            return;

        }


        // 거래 금액 = 엔화 수량 × 실제 환율 / 100
        // 환율의 소수점 4자리 보정 포함
        const divisor = 1000000n;

        const numerator = amount * scaledRate;

        // ROUND_HALF_UP 방식
        const totalKrw =
            (numerator + divisor / 2n) / divisor;


        previewAmount.textContent =
            `${formatInteger(totalKrw)}원`;

        previewKorean.textContent =
            formatKoreanAmount(totalKrw, "원");

    }


    // 입력 이벤트
    amountInput.addEventListener("input", () => {

        formatAmountInput();

        renderPreview();

    });

    rateInput.addEventListener("input", renderPreview);

    form.querySelectorAll(
        '[name="transaction_type"]'
    ).forEach(input => {

        input.addEventListener(
            "change",
            renderPreview
        );

    });


    // 초기 실행
    preview.hidden = false;
    amountKorean.hidden = false;

    formatAmountInput();
    renderPreview();

})();