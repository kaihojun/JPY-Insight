(() => {
  'use strict';
  const app = document.getElementById('exchange-app');
  if (!app) return;
  const el = name => document.getElementById(`ex-${name}`);
  const refresh = el('refresh');
  let busy = false;
  let stopped = false;
  let timer;
  const number = value => {
    if (typeof value !== 'number' && typeof value !== 'string') return null;
    if (typeof value === 'string' && !value.trim()) return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  };
  const format = n => n.toLocaleString('ko-KR', {minimumFractionDigits:2, maximumFractionDigits:2});
  const signed = n => `${n > 0 ? '+' : ''}${format(n)}`;
  const time = value => {
    if (!value) return '—';
    return window.jpyDates.dateTime(value) || '—';
  };
  // 문제가 있을 때만 안내 띠를 표시
  function status(message, kind) {
    el('fresh').textContent = '';
    el('status').className = `alert alert-${kind}`;
    el('status').hidden = false;
    el('status').textContent = message;
  }
  function fresh() {
    el('status').hidden = true;
    el('status').textContent = '';
    el('fresh').className = 'small text-success';
    el('fresh').textContent = '● 최신 관측 환율';
  }
  function render(data) {
    if (!data || !['FRESH','STALE','UNAVAILABLE'].includes(data.status)) throw new Error('잘못된 환율 응답');
    const rate = number(data.rate);
    const previous = number(data.previous_rate);
    const amount = number(data.change_amount);
    const percent = number(data.change_percent);
    if (data.status !== 'UNAVAILABLE' && (rate === null || rate <= 0)) throw new Error('유효하지 않은 환율');
    const available = data.status !== 'UNAVAILABLE';
    el('rate').textContent = available ? `${format(rate)}원` : '—';
    el('observed').textContent = `관측 시간: ${available ? time(data.observed_at) : '—'}`;
    el('source').textContent = `출처: ${data.source || 'Twelve Data'}`;
    const comparable = available && previous !== null && previous > 0 && amount !== null && percent !== null;
    el('change').textContent = comparable ? `${signed(amount)}원 (${signed(percent)}%)` : '—';
    el('change').classList.toggle('ex-up', comparable && data.direction === 'UP');
    el('change').classList.toggle('ex-down', comparable && data.direction === 'DOWN');
    el('previous').textContent = previous !== null && previous > 0 ? `비교 환율: ${format(previous)}원 (${window.jpyDates.dots(data.previous_date) || '날짜 미확인'})` : '비교 환율: —';
    el('checked').textContent = `마지막 조회: ${time(new Date())}`;
    if (!available) status('아직 수집된 시장 환율이 없습니다.', 'secondary');
    else if (data.status === 'STALE') status('갱신 지연: 마지막으로 수집된 환율입니다.', 'warning');
    else fresh();
    const quote = {rate:available ? rate : null, status:data.status, observedAt:data.observed_at};
    app.exchangeQuote = quote;
    app.exchangeQuoteError = false;
    app.dispatchEvent(new CustomEvent('exchange:rate', {detail:quote}));
  }
  async function load() {
    if (busy || stopped || document.hidden) return;
    busy = true;
    refresh.disabled = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(app.dataset.latestUrl, {credentials:'same-origin', cache:'no-store', signal:controller.signal, headers:{Accept:'application/json'}});
      if (response.status === 401 || response.status === 403 || response.redirected) {
        app.exchangeQuote = null;
        app.exchangeQuoteError = true;
        app.dispatchEvent(new CustomEvent('exchange:rate-error', {detail:{loginExpired:true}}));
        stopped = true;
        clearInterval(timer);
        status('로그인 상태를 확인하고 페이지를 다시 열어 주세요.', 'warning');
        return;
      }
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      render(await response.json());
    } catch (error) {
      app.exchangeQuoteError = true;
      app.dispatchEvent(new CustomEvent('exchange:rate-error', {detail:{loginExpired:false}}));
      status('환율 조회에 실패했습니다. 이전 표시값을 유지합니다. 다시 조회해 주세요.', 'warning');
    } finally {
      clearTimeout(timeout);
      busy = false;
      refresh.disabled = stopped;
    }
  }
  refresh.addEventListener('click', load);
  document.addEventListener('visibilitychange', () => {if (!document.hidden) load();});
  timer = setInterval(load, 30000);
  load();
})();
