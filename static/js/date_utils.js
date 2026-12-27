// 화면 공통 날짜 표시: 2026.12.27 12:34 (한국 시간)
window.jpyDates = (() => {
    'use strict';

    const KST_OFFSET_MS = 9 * 60 * 60 * 1000;

    const kstIso = value => {
        const ms = typeof value === 'string'
            ? Date.parse(value)
            : Number(value ?? NaN);

        return Number.isFinite(ms)
            ? new Date(ms + KST_OFFSET_MS).toISOString()
            : '';
    };

    // 'YYYY-MM-DD' 날짜 문자열 → 'YYYY.MM.DD'
    const dots = text => String(text ?? '').replaceAll('-', '.');

    // 시각(ISO 문자열, 밀리초, Date) → 한국 시간 문자열
    const date = value => dots(kstIso(value).slice(0, 10));
    const time = value => kstIso(value).slice(11, 16);
    const dateTime = value => `${date(value)} ${time(value)}`.trim();

    // 그래프 가로축: 시작일과 종료일을 포함해 같은 간격으로 날짜 표시
    const evenDayTicks = axis => {
        const span = axis.max - axis.min;

        const steps = Math.min(
            Math.max(span, 1),
            6,
            Math.max(Math.floor(axis.maxWidth / 100), 1)
        );

        axis.ticks = Array.from({length: steps + 1}, (_, index) => ({
            value: Math.round(axis.min + span * index / steps)
        }));
    };

    return {dots, date, time, dateTime, evenDayTicks};
})();
