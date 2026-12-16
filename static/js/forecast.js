(() => {
  'use strict';
  const app = document.getElementById('forecast-app');
  if (!app) return;
  const el = id => document.getElementById(id);
  const fmt = (n, digits = 2) => typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('ko-KR', {minimumFractionDigits: digits, maximumFractionDigits: digits}) : '—';
  const signed = (n, digits = 2) => (n > 0 ? '+' : '') + fmt(n, digits);
  const order = a => `ARIMA(${a.join(',')})`;
  const put = (id, value) => { el(id).textContent = value; };
  let horizon = 30, sequence = 0, controller, charts = [];
  function table(id, rows) {
    const body = el(id); body.replaceChildren();
    for (const row of rows) {
      const tr = document.createElement('tr');
      if (row.selected) tr.className = 'fc-selected';
      for (const value of row.cells) { const td = document.createElement('td'); td.textContent = value; tr.append(td); }
      body.append(tr);
    }
  }
  function chart(id, config) { charts.push(new Chart(el(id), config)); }
  const opts = () => ({responsive: true, maintainAspectRatio: false, animation: false, interaction: {mode: 'index', intersect: false}});
  function correlation(id, rows) {
    chart(id, {type: 'bar', data: {labels: rows.map(r => r.lag), datasets: [
      {label: '95% 상한', type: 'line', data: rows.map(r=>r.band_upper), borderColor: '#8794a7', borderDash: [4,3], pointRadius: 0, borderWidth: 1},
      {label: '95% 하한', type: 'line', data: rows.map(r=>r.band_lower), borderColor: '#8794a7', borderDash: [4,3], pointRadius: 0, borderWidth: 1},
      {label: '상관계수', data: rows.map(r=>r.value), backgroundColor: rows.map(r=>r.significant?'#2563eb':'#aab5c5')}
    ]}, options: {...opts(), scales: {y: {suggestedMin: -.2, suggestedMax: .2}, x: {title: {display: true, text: 'Lag (일)'}}}}});
  }
  function render(p) {
    const f = p.forecast, s = p.summary, d = p.diagnostics, sel = p.selection;
    put('fc-last', fmt(f.last_rate)+'원'); put('fc-last-date', f.last_date);
    put('fc-period', `${f.horizon}일 후 예측 환율`); put('fc-value', fmt(s.predicted_rate)+'원'); put('fc-date', s.date);
    put('fc-change', signed(s.change_percent)+'%'); put('fc-delta', signed(s.change)+'원');
    el('fc-change').className = s.change_percent > 0 ? 'fc-positive' : s.change_percent < 0 ? 'fc-negative' : '';
    put('fc-order', order(sel.order)); put('fc-interval', `95% 예측구간: ${fmt(s.lower)} ~ ${fmt(s.upper)}원`);
    put('fc-info', `전체 ${f.observation_count}개 · 학습 ${p.train_count}개 · 평가 ${p.test_count}개 · 학습 기간 ${p.train_start} ~ ${p.train_end}`);
    put('fc-refit', `선정 AIC ${fmt(sel.aic,4)} / BIC ${fmt(sel.bic,4)} | 전체 재학습 AIC ${fmt(f.aic,4)} / BIC ${fmt(f.bic,4)}`);
    put('fc-cache', p.cache_hit ? '캐시 결과 재사용' : '새 예측 결과');
    put('fc-adf-note', `선택 차분 차수 d=${d.selected_d} · 차분 후 ${d.observation_count}개 관측값 (학습 데이터 기준)`);
    table('fc-adf', d.adf.map(r=>({cells:[r.d,fmt(r.statistic,4),r.p_value.toExponential(4),r.p_value<=.05?'단위근 귀무가설 기각':'기각 실패',r.used_lag]})));
    table('fc-candidates', [...sel.candidates].sort((a,b)=>(a.status==='SUCCESS'?0:1)-(b.status==='SUCCESS'?0:1)||(a.aic??Infinity)-(b.aic??Infinity)).map(r=>({selected:r.order.join(',')===sel.order.join(','),cells:[order(r.order),fmt(r.aic,4),fmt(r.bic,4),r.converged===true?'성공':r.converged===false?'실패':'—',r.status]})));
    table('fc-points', f.points.map(r=>({cells:[r.date,fmt(r.predicted_rate),fmt(r.lower),fmt(r.upper),signed(r.change_percent)+'%']})));
    if (typeof Chart !== 'function') throw new Error('그래프 라이브러리를 불러오지 못했습니다. 인터넷 연결을 확인하세요.');
    charts.forEach(c=>c.destroy()); charts=[];
    const hist=p.history, points=f.points, pad=Array(hist.length-1).fill(null), tail=Array(points.length).fill(null);
    const series=key=>[...pad,f.last_rate,...points.map(r=>r[key])];
    chart('fc-main',{type:'line',data:{labels:[...hist.map(r=>r.date),...points.map(r=>r.date)],datasets:[
      {label:'95% 하한',data:series('lower'),borderColor:'rgba(13,148,136,.45)',pointRadius:0,borderWidth:1},
      {label:'95% 상한',data:series('upper'),borderColor:'rgba(13,148,136,.45)',backgroundColor:'rgba(13,148,136,.15)',fill:'-1',pointRadius:0,borderWidth:1},
      {label:'실제 환율',data:[...hist.map(r=>r.rate),...tail],borderColor:'#2563eb',pointRadius:0,borderWidth:2},
      {label:'예측 환율',data:series('predicted_rate'),borderColor:'#0d9488',borderDash:[5,3],pointRadius:0,borderWidth:2}
    ]},options:{...opts(),scales:{x:{ticks:{maxTicksLimit:10}},y:{title:{display:true,text:'원 / 100엔'}}}}});
    correlation('fc-acf',d.acf); correlation('fc-pacf',d.pacf);
  }
  async function load() {
    const current=++sequence;
    if(controller) controller.abort();
    controller=new AbortController(); const active=controller;
    const timer=setTimeout(()=>active.abort(),90000);
    el('fc-results').hidden=true; el('fc-retry').hidden=true;
    el('fc-status').hidden=false; el('fc-status').className='alert alert-info';
    put('fc-status','예측 결과를 불러오는 중입니다. 최초 조회 시 모델 학습이 수행됩니다.');
    try {
      const url=new URL(app.dataset.api,window.location.origin); url.searchParams.set('horizon',String(horizon));
      const response=await fetch(url,{credentials:'same-origin',headers:{Accept:'application/json'},signal:active.signal});
      const payload=await response.json();
      if(current!==sequence)return;
      if(!response.ok)throw new Error(payload.error?.message||'예측 요청에 실패했습니다.');
      el('fc-results').hidden=false;
      render(payload); el('fc-status').hidden=true;
    } catch(error) {
      if(current!==sequence)return;
      charts.forEach(c=>c.destroy()); charts=[];
      el('fc-results').hidden=true; el('fc-status').className='alert alert-danger';
      put('fc-status',error.name==='AbortError'?'요청 시간이 초과되었습니다. 다시 조회해 주세요.':error.message||'예측 조회 오류');
      el('fc-retry').hidden=false;
    } finally {clearTimeout(timer);}
  }
  for(const button of app.querySelectorAll('[data-horizon]')) button.addEventListener('click',()=>{
    horizon=Number(button.dataset.horizon);
    for(const b of app.querySelectorAll('[data-horizon]')) {const selected=b===button;b.classList.toggle('btn-primary',selected);b.classList.toggle('btn-outline-primary',!selected);b.setAttribute('aria-pressed',String(selected));}
    load();
  });
  el('fc-retry').addEventListener('click',load);
  load();
})();
