(() => {
  'use strict';
  const app = document.getElementById('exchange-app');
  if (!app) return;
  const el = name => document.getElementById(`ex-convert-${name}`);
  const direction = el('direction'), amount = el('amount'), result = el('result');
  if (!direction || !amount || !result) return;
  let quote = null, failure = Boolean(app.exchangeQuoteError);
  function accept(data) {
    const rate = data?.rate;
    return data && ['FRESH','STALE'].includes(data.status) && typeof rate === 'number' && Number.isFinite(rate) && rate > 0 ? data : null;
  }
  quote = accept(app.exchangeQuote);
  const format = n => n.toLocaleString('ko-KR', {minimumFractionDigits:2, maximumFractionDigits:2});
  function render() {
    const krw = direction.value === 'krw';
    el('label').textContent = krw ? '원화 금액 (KRW)' : '엔화 금액 (JPY)';
    result.textContent = '—';
    el('rate').textContent = quote ? `적용 환율: 100엔 = ${format(quote.rate)}원` : '적용 환율: —';
    const status = el('status');
    if (!quote) {status.textContent = '사용 가능한 시장 환율이 없습니다.'; return;}
    const observed = Date.parse(quote.observedAt);
    const stale = failure || quote.status === 'STALE' || !Number.isFinite(observed) || Date.now() - observed >= 300000;
    status.textContent = stale ? '마지막으로 확인된 환율을 사용합니다. 최신 환율과 다를 수 있습니다.' : '최신 수집 시장 환율 기준입니다.';
    const n = Number(amount.value);
    const valid = amount.value.trim() !== '' && Number.isFinite(n) && n >= 0 && n <= 1e12;
    amount.setAttribute('aria-invalid', String(!valid));
    if (!valid) {status.textContent += ' 금액은 0 이상 1조 이하로 입력해 주세요.'; return;}
    const converted = krw ? n / quote.rate * 100 : n * quote.rate / 100;
    if (Number.isFinite(converted)) result.textContent = `${format(converted)}${krw?'엔':'원'}`;
  }
  app.addEventListener('exchange:rate', event => {
    const data = event.detail;
    quote = accept(data);
    failure = false;
    render();
  });
  app.addEventListener('exchange:rate-error', event => {
    failure = true;
    if (event.detail?.loginExpired) quote = null;
    render();
  });
  amount.addEventListener('input', render);
  direction.addEventListener('change', render);
  render();
})();
