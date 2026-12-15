document.addEventListener("DOMContentLoaded", function () {

    const historySection = document.getElementById("exchangeHistory");
    const chartContainer = document.getElementById("historyChartContainer");
    const canvas = document.getElementById("exchangeRateChart");
    const chartMessage = document.getElementById("chartMessage");

    const historyMax = document.getElementById("historyMax");
    const historyMin = document.getElementById("historyMin");
    const historyAverage = document.getElementById("historyAverage");
    const historyCount = document.getElementById("historyCount");
    const historyRange = document.getElementById("historyRange");

    const historyPeriodLabel = document.getElementById("historyPeriodLabel");

    const retryHistoryButton =
        document.getElementById("retryHistoryButton");

    const periodButtons = document.querySelectorAll(
        "#historyPeriodButtons button[data-period]"
    );

    if (!historySection || !canvas) {
        return;
    }

    if (typeof Chart === "undefined") {

        chartMessage.textContent =
            "그래프 라이브러리를 불러오지 못했습니다.";

        console.error("Chart.js loading failed.");

        return;
    }

    const historyUrl = historySection.dataset.historyUrl;

    const MILLISECONDS_PER_DAY = 86400000;

    const PERIOD_LABELS = {
        "1m": "1개월",
        "3m": "3개월",
        "6m": "6개월",
        "1y": "1년",
        "5y": "5년"
    };

    let exchangeRateChart = null;

    let selectedPeriod = "1m";

    let historyController = null;


    // 환율 출력 형식 변환
    function formatRate(value) {

        if (value === null || value === undefined) {
            return "-- 원";
        }

        const number = Number(value);

        if (!Number.isFinite(number)) {
            return "-- 원";
        }

        return number.toLocaleString("ko-KR", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }) + "원";

    }


    // 날짜 문자열을 일 단위 숫자로 변환
    function dateToDay(dateString) {

        return Date.parse(
            dateString + "T00:00:00Z"
        ) / MILLISECONDS_PER_DAY;

    }


    // 일 단위 숫자를 날짜 문자열로 변환
    function dayToDate(day) {

        return new Date(
            day * MILLISECONDS_PER_DAY
        ).toISOString().slice(0, 10);

    }


    // 선택된 기간 버튼 및 제목 갱신
    function updatePeriodButtons(period) {

        selectedPeriod = period;

        periodButtons.forEach(function (button) {

            const isActive =
                button.dataset.period === period;

            button.classList.toggle(
                "active",
                isActive
            );

            button.setAttribute(
                "aria-pressed",
                String(isActive)
            );

        });

        historyPeriodLabel.textContent =
            "최근 " + PERIOD_LABELS[period];

    }


    // 요약 통계 화면 갱신
    function updateHistorySummary(result) {

        historyMax.textContent =
            formatRate(result.summary.max);

        historyMin.textContent =
            formatRate(result.summary.min);

        historyAverage.textContent =
            formatRate(result.summary.average);

        historyCount.textContent =
            result.count.toLocaleString("ko-KR") + "건";

        historyRange.textContent =
            "조회 기간: " +
            result.start_date.replaceAll("-", ".") +
            " ~ " +
            result.end_date.replaceAll("-", ".");

    }


    // 요약 통계 초기화
    function resetHistorySummary() {

        historyMax.textContent = "-- 원";
        historyMin.textContent = "-- 원";
        historyAverage.textContent = "-- 원";
        historyCount.textContent = "-- 건";
        historyRange.textContent = "조회 기간: --";

    }


    // 기존 Chart 객체 제거
    function destroyHistoryChart() {

        if (exchangeRateChart !== null) {

            exchangeRateChart.destroy();

            exchangeRateChart = null;

        }

        chartContainer.hidden = true;

    }


    // Chart.js 그래프 생성
    function renderHistoryChart(result) {

        const points = result.data.map(function (item) {

            const x = dateToDay(item.date);

            const y = Number(item.rate);

            if (
                !Number.isFinite(x) ||
                !Number.isFinite(y) ||
                y <= 0
            ) {

                throw new Error(
                    "잘못된 환율 그래프 데이터입니다."
                );

            }

            return {
                x: x,
                y: y
            };

        });

        destroyHistoryChart();

        chartContainer.hidden = false;

        exchangeRateChart = new Chart(canvas, {

            type: "line",

            data: {

                datasets: [
                    {
                        label: "엔화 환율",

                        data: points,

                        borderColor: "#2563eb",

                        backgroundColor:
                            "rgba(37, 99, 235, 0.08)",

                        borderWidth: 2,

                        fill: true,

                        tension: 0,

                        pointRadius:
                            points.length > 100 ? 0 : 3,

                        pointHoverRadius: 6
                    }
                ]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                animation: false,

                interaction: {
                    mode: "nearest",
                    axis: "x",
                    intersect: false
                },

                plugins: {

                    legend: {
                        display: false
                    },

                    tooltip: {

                        callbacks: {

                            title: function (items) {

                                return dayToDate(
                                    items[0].parsed.x
                                );

                            },

                            label: function (context) {

                                return "환율: " +
                                    formatRate(context.parsed.y);

                            }

                        }

                    }

                },

                scales: {

                    x: {

                        type: "linear",

                        min: dateToDay(result.start_date),

                        max: dateToDay(result.end_date),

                        title: {
                            display: true,
                            text: "관측 날짜"
                        },

                        grid: {
                            display: false
                        },

                        ticks: {

                            precision: 0,

                            maxTicksLimit: 8,

                            callback: function (value) {

                                return dayToDate(value);

                            }

                        }

                    },

                    y: {

                        beginAtZero: false,

                        title: {
                            display: true,
                            text: "환율 (원 / 100 JPY)"
                        }

                    }

                }

            }

        });

    }


    // 기간별 환율 API 조회
    async function loadHistory(period = "1m") {

        // 지원하지 않는 조회 기간 차단
        if (!Object.hasOwn(PERIOD_LABELS, period)) {
            return;
        }

        // 이전 API 요청이 진행 중이라면 취소
        if (historyController !== null) {

            historyController.abort();

        }

        const controller = new AbortController();

        historyController = controller;

        updatePeriodButtons(period);

        destroyHistoryChart();

        resetHistorySummary();

        retryHistoryButton.classList.add("d-none");

        chartMessage.textContent =
            "환율 데이터를 불러오는 중입니다.";

        chartMessage.classList.remove("text-danger");

        chartMessage.classList.add("text-muted");

        try {

            const url = new URL(
                historyUrl,
                window.location.origin
            );

            url.searchParams.set("period", period);

            const response = await fetch(url, {

                method: "GET",

                credentials: "same-origin",

                cache: "no-store",

                signal: controller.signal

            });

            // 이전 요청의 응답이라면 무시
            if (historyController !== controller) {
                return;
            }

            if (!response.ok) {

                throw new Error(
                    "환율 조회 실패: HTTP " + response.status
                );

            }

            const result = await response.json();

            // JSON 변환 도중 새 요청이 발생했는지 확인
            if (historyController !== controller) {
                return;
            }

            if (
                !Array.isArray(result.data) ||
                !result.summary ||
                result.period !== period ||
                result.count !== result.data.length
            ) {

                throw new Error(
                    "잘못된 API 응답 형식입니다."
                );

            }

            if (result.data.length === 0) {

                destroyHistoryChart();

                updateHistorySummary(result);

                chartMessage.textContent =
                    "해당 기간에 수집된 환율 데이터가 없습니다.";

                return;

            }

            renderHistoryChart(result);

            updateHistorySummary(result);

            chartMessage.textContent =
                "실제 관측된 일별 환율 데이터를 표시합니다.";

        } catch (error) {

            // 사용자가 기간을 변경하여 취소된 요청은 무시
            if (
                error.name === "AbortError" ||
                historyController !== controller
            ) {

                return;

            }

            console.error(
                "Failed to load exchange history:",
                error
            );

            destroyHistoryChart();

            resetHistorySummary();

            chartMessage.textContent =
                "환율 데이터를 불러오지 못했습니다.";

            chartMessage.classList.remove("text-muted");

            chartMessage.classList.add("text-danger");

            retryHistoryButton.classList.remove("d-none");
        } finally {

            if (historyController === controller) {

                historyController = null;

            }

        }

    }


    // 기간 선택 버튼 클릭 이벤트 등록
    periodButtons.forEach(function (button) {

        button.addEventListener("click", function () {

            const period = button.dataset.period;

            // 동일 기간을 조회 중이라면 중복 요청 방지
            if (
                selectedPeriod === period &&
                historyController !== null
            ) {

                return;

            }

            loadHistory(period);

        });

    });

    // 그래프 조회 재시도
    retryHistoryButton.addEventListener(
        "click",
        function () {

            loadHistory(selectedPeriod);

        }
    );

    // 최초 페이지 접속 시 최근 1개월 조회
    loadHistory("1m");

});

// 최신 시장 환율 자동 갱신
document.addEventListener("DOMContentLoaded", function () {

    const summarySection = document.getElementById("exchangeSummary");

    if (!summarySection) {
        return;
    }

    const currentRate = document.getElementById("currentRate");
    const rateStatus = document.getElementById("rateStatus");
    const rateSource = document.getElementById("rateSource");
    const rateObservedAt = document.getElementById("rateObservedAt");
    const rateAge = document.getElementById("rateAge");

    const changePercent = document.getElementById("changePercent");
    const changeAmount = document.getElementById("changeAmount");
    const previousRate = document.getElementById("previousRate");
    const previousDate = document.getElementById("previousDate");
    const comparisonNotice = document.getElementById("comparisonNotice");

    const refreshButton = document.getElementById("refreshRateButton");
    const refreshSpinner = document.getElementById("refreshSpinner");
    const autoRefreshStatus = document.getElementById("autoRefreshStatus");
    const lastRefreshedAt = document.getElementById("lastRefreshedAt");
    const loginRequiredNotice = document.getElementById("loginRequiredNotice");

    const latestUrl = summarySection.dataset.latestUrl;

    const REFRESH_INTERVAL = 30000;
    const REQUEST_TIMEOUT = 10000;

    let isRefreshing = false;
    let sessionExpired = false;
    let timerId = null;


    // 숫자 출력 형식
    function formatNumber(value) {

        if (value === null || value === undefined) {
            return "--";
        }

        const number = Number(value);

        if (!Number.isFinite(number)) {
            return "--";
        }

        return number.toLocaleString("ko-KR", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });

    }


    // 환율 출력 형식
    function formatRate(value) {

        if (value === null || value === undefined) {
            return "-- 원";
        }

        return formatNumber(value) + "원";

    }


    // 변동액 및 변동률 출력 형식
    function formatChange(value, unit, direction) {

        if (value === null || value === undefined) {
            return "-- " + unit;
        }

        const number = Number(value);

        if (!Number.isFinite(number)) {
            return "-- " + unit;
        }

        if (
            ["UP", "DOWN"].includes(direction) &&
            Math.abs(number) < 0.005
        ) {

            const movement =
                direction === "UP" ? "상승" : "하락";

            return "0.01" + unit + " 미만 " + movement;

        }

        const prefix = number > 0 ? "+" : "";

        return prefix + formatNumber(number) + unit;

    }


    // 한국 시간 기준 날짜 출력
    function formatDateTime(value) {

        if (!value) {
            return "--";
        }

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "--";
        }

        return date.toLocaleString("ko-KR", {
            timeZone: "Asia/Seoul",
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hourCycle: "h23"
        });

    }


    // 조회 중 UI 처리
    function setLoading(isLoading) {

        refreshButton.disabled =
            isLoading || sessionExpired;

        refreshSpinner.classList.toggle(
            "d-none",
            !isLoading
        );

        summarySection.setAttribute(
            "aria-busy",
            String(isLoading)
        );

    }


    // 환율 상태 메시지
    function setRateStatus(message, colorClass) {

        const span = document.createElement("span");

        span.className = colorClass;

        span.textContent = "● " + message;

        rateStatus.replaceChildren(span);

    }


    // 등락 방향 색상 변경
    function updateRateDirection(element, direction) {

        element.classList.remove(
            "rate-up",
            "rate-down",
            "rate-flat"
        );

        if (direction === "UP") {

            element.classList.add("rate-up");

        } else if (direction === "DOWN") {

            element.classList.add("rate-down");

        } else {

            element.classList.add("rate-flat");

        }

    }


    // 최신 환율 API 응답 검증
    function isValidSummary(result) {

        if (!result || typeof result !== "object") {
            return false;
        }

        const requiredFields = [
            "rate",
            "source",
            "observed_at",
            "status",
            "age_seconds",
            "previous_rate",
            "previous_date",
            "change_amount",
            "change_percent",
            "direction",
            "unit"
        ];

        if (!requiredFields.every(
            field => Object.hasOwn(result, field)
        )) {
            return false;
        }

        if (!["FRESH", "STALE", "UNAVAILABLE"].includes(
            result.status
        )) {
            return false;
        }

        if (result.unit !== "KRW_PER_100_JPY") {
            return false;
        }

        if (![null, "UP", "DOWN", "FLAT"].includes(
            result.direction
        )) {
            return false;
        }

        const rateFields = ["rate", "previous_rate"];

        if (!rateFields.every(field =>
            result[field] === null ||
            (
                typeof result[field] === "string" &&
                Number.isFinite(Number(result[field])) &&
                Number(result[field]) > 0
            )
        )) {
            return false;
        }

        const changeFields = [
            "change_amount",
            "change_percent"
        ];

        if (!changeFields.every(field =>
            result[field] === null ||
            (
                typeof result[field] === "string" &&
                result[field].trim() !== "" &&
                Number.isFinite(Number(result[field]))
            )
        )) {
            return false;
        }

        if (
            result.previous_date !== null &&
            (
                typeof result.previous_date !== "string" ||
                !/^\d{4}-\d{2}-\d{2}$/.test(result.previous_date)
            )
        ) {
            return false;
        }

        if (result.status === "UNAVAILABLE") {

            return result.rate === null;

        }

        return (
            result.rate !== null &&
            typeof result.observed_at === "string" &&
            Number.isFinite(Date.parse(result.observed_at)) &&
            Number.isInteger(result.age_seconds) &&
            result.age_seconds >= 0
        );

    }

        // 투자 요약 카드 응답 검증
    function isValidPortfolioCards(cards, notice) {

        if (!cards || typeof cards !== "object") {
            return false;
        }

        if (typeof notice !== "string") {
            return false;
        }

        const requiredFields = [
            "holding_amount",
            "average_rate",
            "remaining_cost",
            "valuation_amount",
            "realized_profit",
            "unrealized_profit",
            "unrealized_return_rate",
            "total_profit"
        ];

        return requiredFields.every(function (field) {

            const card = cards[field];

            const element = document.querySelector(
                `[data-portfolio-field="${field}"]`
            );

            return element !== null
                && card !== null
                && typeof card === "object"
                && typeof card.text === "string"
                && ["UP", "DOWN", "FLAT"].includes(card.direction);

        });

    }


    // 투자 요약 카드 화면 갱신
    function updatePortfolioCards(cards, notice) {

        const elements = document.querySelectorAll(
            "#portfolioSummary [data-portfolio-field]"
        );

        elements.forEach(function (element) {

            const field = element.dataset.portfolioField;

            const card = cards[field];

            if (!card) {
                return;
            }

            element.textContent = card.text;

            element.classList.remove(
                "rate-up",
                "rate-down",
                "rate-flat"
            );

            if (card.direction === "UP") {

                element.classList.add("rate-up");

            } else if (card.direction === "DOWN") {

                element.classList.add("rate-down");

            } else {

                element.classList.add("rate-flat");

            }

        });

        const noticeElement = document.getElementById(
            "portfolioValuationNotice"
        );

        if (noticeElement) {

            noticeElement.textContent = notice;

        }

    }


    // 최신 환율 화면 갱신
    function updateLatestSummary(result) {

        currentRate.textContent =
            formatRate(result.rate);

        rateSource.textContent =
            "출처: " + (result.source || "Twelve Data");

        rateObservedAt.textContent =
            "관측 시간: " +
            formatDateTime(result.observed_at);

        rateAge.textContent =
            result.age_seconds !== null
                ? "관측 후 " +
                  result.age_seconds.toLocaleString("ko-KR") +
                  "초 경과"
                : "";


        // 데이터 최신성
        if (result.status === "FRESH") {

            setRateStatus(
                "최신 관측 환율",
                "text-success"
            );

        } else if (result.status === "STALE") {

            setRateStatus(
                "갱신 지연 · 마지막 관측값",
                "text-warning"
            );

        } else {

            setRateStatus(
                "아직 수집된 시장 환율이 없습니다.",
                "text-muted"
            );

        }


        // 등락 방향 색상
        updateRateDirection(
            changePercent,
            result.direction
        );

        updateRateDirection(
            changeAmount,
            result.direction
        );

        const arrow =
            result.direction === "UP" ? "▲ " :
            result.direction === "DOWN" ? "▼ " : "";


        changePercent.textContent =
            arrow + formatChange(
                result.change_percent,
                "%",
                result.direction
            );

        changeAmount.textContent =
            formatChange(
                result.change_amount,
                "원",
                result.direction
            );


        // 비교 환율 정보
        previousRate.textContent =
            "비교 환율: " +
            formatRate(result.previous_rate);

        previousDate.textContent =
            "비교 날짜: " +
            (
                result.previous_date
                    ? result.previous_date.replaceAll("-", ".")
                    : "--"
            );


        // 비교 데이터 상태 안내
        if (result.rate === null) {

            comparisonNotice.textContent =
                "시장 환율이 수집되면 비교 결과가 표시됩니다.";

        } else if (result.previous_rate === null) {

            comparisonNotice.textContent =
                "비교할 일별 환율 데이터가 없습니다.";

        } else if (result.status === "STALE") {

            comparisonNotice.textContent =
                "마지막 관측 환율 기준으로 계산되었습니다.";

        } else {

            comparisonNotice.textContent = "";

        }

    }


    // 로그인 만료 처리
    function handleSessionExpired() {

        sessionExpired = true;

        clearInterval(timerId);

        timerId = null;

        loginRequiredNotice.classList.remove("d-none");

        autoRefreshStatus.textContent =
            "자동 갱신 중지";

        setRateStatus(
            "로그인이 필요합니다.",
            "text-danger"
        );

        rateAge.textContent =
            "자동 갱신이 중지되었습니다.";

        comparisonNotice.textContent =
            "마지막 표시값입니다. 다시 로그인해 주세요.";

        const portfolioNotice = document.getElementById(
            "portfolioValuationNotice"
        );

        if (portfolioNotice) {

            portfolioNotice.textContent =
                "로그인 세션이 만료되어 투자 정보 갱신이 중단되었습니다.";

        }

    }


    // 최신 환율 API 요청
    async function refreshLatestRate() {

        if (
            sessionExpired ||
            document.hidden ||
            isRefreshing
        ) {
            return;
        }

        isRefreshing = true;

        setLoading(true);

        autoRefreshStatus.textContent =
            "환율 조회 중...";

        const controller = new AbortController();

        const timeoutId = setTimeout(function () {

            controller.abort();

        }, REQUEST_TIMEOUT);


        try {

            const response = await fetch(latestUrl, {

                method: "GET",
                credentials: "same-origin",
                cache: "no-store",
                signal: controller.signal

            });


            // 인증 만료
            if (
                response.status === 403 ||
                response.status === 401
            ) {

                handleSessionExpired();

                return;

            }


            if (!response.ok) {

                throw new Error(
                    "HTTP " + response.status
                );

            }


            const data = await response.json();

            // 환율 및 투자 정보 응답 검증
            if (
                !data ||
                !isValidSummary(data.exchange_summary) ||
                !isValidPortfolioCards(
                    data.portfolio_cards,
                    data.portfolio_notice
                )
            ) {

                throw new Error(
                    "잘못된 환율 또는 투자 정보 응답입니다."
                );

            }

            // 최신 환율 화면 갱신
            updateLatestSummary(data.exchange_summary);

            // 투자 요약 카드 화면 갱신
            updatePortfolioCards(
                data.portfolio_cards,
                data.portfolio_notice
            );

            lastRefreshedAt.textContent =
                "마지막 조회 성공: " +
                formatDateTime(new Date());

            autoRefreshStatus.textContent =
                "30초마다 자동 조회";


        } catch (error) {

            console.error(
                "Failed to refresh latest rate:",
                error
            );

            if (error.name === "AbortError") {

                setRateStatus(
                    "환율 조회 시간 초과",
                    "text-warning"
                );

            } else {

                setRateStatus(
                    "환율 갱신 실패",
                    "text-warning"
                );

            }

            autoRefreshStatus.textContent =
                "다음 자동 조회에서 재시도";

            rateAge.textContent =
                "현재 경과 시간을 확인할 수 없습니다.";

            comparisonNotice.textContent =
                "조회 실패 · 마지막 표시값을 유지합니다.";

            const noticeElement = document.getElementById(
                "portfolioValuationNotice"
            );

            if (noticeElement) {

                noticeElement.textContent =
                    "투자 정보 갱신 실패: 마지막 조회 결과를 표시합니다.";

            }


        } finally {

            clearTimeout(timeoutId);

            isRefreshing = false;

            setLoading(false);

        }

    }


    // 수동 갱신 버튼
    refreshButton.addEventListener(
        "click",
        refreshLatestRate
    );


    // 자동 갱신
    timerId = setInterval(
        refreshLatestRate,
        REFRESH_INTERVAL
    );


    // 브라우저 탭 복귀 시 즉시 조회
    document.addEventListener(
        "visibilitychange",
        function () {

            if (!document.hidden) {

                refreshLatestRate();

            }

        }
    );


    // 최초 페이지 접속 시 조회
    refreshLatestRate();

});