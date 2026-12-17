(() => {
  'use strict';
  const app = document.getElementById('exchange-app');
  const group = document.getElementById('ex-periods');
  if (!app || !group) return;
  const status = document.getElementById('ex-history-status');
  const note = document.getElementById('ex-history-note');
  const wrap = document.getElementById('ex-chart-wrap');
  const canvas = document.getElementById('ex-chart');
  const buttons = [...group.querySelectorAll('[data-period]')];
  let period = '1m', chart = null, active = null, stopped = false;
  const fmt = (ms, intraday, full = false) => new Intl.DateTimeFormat('ko-KR', {
    timeZone:'Asia/Seoul', ...(intraday ? {hour:'2-digit',minute:'2-digit',hourCycle:'h23'} : {month:'2-digit',day:'2-digit'}),
    ...(full ? {year:'numeric',month:'2-digit',day:'2-digit'} : {})
  }).format(ms);
  const summaryFields = Object.fromEntries(['max','min','average','count','note'].map(key=>[key,document.getElementById(`ex-summary-${key}`)]));
  const formatRate = value => Number(value).toLocaleString('ko-KR',{minimumFractionDigits:2,maximumFractionDigits:2})+'원';
  function clearSummary() {
    for (const key of ['max','min','average','count']) summaryFields[key].textContent='—';
    summaryFields.note.textContent='';
  }
  function renderSummary(payload, points, intraday) {
    clearSummary();
    summaryFields.count.textContent=points.length.toLocaleString('ko-KR')+'건';
    if (!points.length) return;
    const values = points.map(point=>point.y);
    const supplied = payload.summary || {};
    const fallback = {max:Math.max(...values),min:Math.min(...values),average:values.reduce((a,b)=>a+b,0)/values.length};
    for (const key of ['max','min','average']) {
      const raw=supplied[key];
      const value=raw!==null&&raw!==undefined&&raw!==''&&Number.isFinite(Number(raw))&&Number(raw)>0?Number(raw):fallback[key];
      summaryFields[key].textContent=formatRate(value);
    }
    summaryFields.note.textContent=intraday?'당일 수집된 시장 환율 관측값의 단순 평균입니다. 미수집 시간대는 포함하지 않습니다.':'선택 기간에 저장된 일별 기준 환율의 단순 평균입니다.';
  }
  function clearChart() {
    if (chart) {chart.destroy(); chart = null;}
    wrap.hidden = true;
  }
  function render(payload, selected) {
    if (payload.period !== selected || !Array.isArray(payload.data)) throw new Error('Invalid history response');
    const intraday = selected === '1d';
    const points = payload.data.map(row => {
      const x = Date.parse(intraday ? row.observed_at : `${row.date}T00:00:00+09:00`);
      const y = Number(row.rate);
      if (!Number.isFinite(x) || !Number.isFinite(y) || y <= 0) throw new Error('Invalid history point');
      return {x,y};
    });
    if (points.some((point,i) => i && point.x <= points[i-1].x)) throw new Error('Invalid history order');
    note.textContent = intraday ? '한국 시간 기준 오늘의 실제 관측값입니다. 5분을 초과하는 관측 공백은 선으로 연결하지 않습니다.' : 'Frankfurter 일별 기준 환율입니다. 현재 시장 환율과 관측 기준이 다릅니다.';
    clearChart();
    renderSummary(payload,points,intraday);
    app.dispatchEvent(new CustomEvent('exchange:history', {detail:{period:selected,source:payload.source,points}}));
    if (!points.length) {status.textContent = '선택한 기간에 저장된 환율 데이터가 없습니다.'; return;}
    status.textContent = `${payload.source} · ${points.length.toLocaleString('ko-KR')}건 · ${fmt(points[0].x,intraday,true)} ~ ${fmt(points.at(-1).x,intraday,true)}`;
    if (typeof Chart === 'undefined') {status.textContent += ' · 차트 라이브러리를 불러오지 못했습니다.'; return;}
    const series = [];
    const labels = [];
    const dayMs = 86400000;
    points.forEach((point,i) => {
      if (intraday) {
        if (i && point.x-points[i-1].x > 5*60*1000) series.push({x:points[i-1].x+1,y:null});
        series.push(point);
      } else {
        // Missing calendar dates remain gaps, not invented exchange rates.
        if (i) {
          for (let x=points[i-1].x+dayMs; x<point.x; x+=dayMs) {
            labels.push(new Date(x+9*60*60*1000).toISOString().slice(0,10));
            series.push(null);
          }
        }
        labels.push(new Date(point.x+9*60*60*1000).toISOString().slice(0,10));
        series.push(point.y);
      }
    });
    const fullDate = selected === '1y' || selected === '5y';
    const formatDate = label => fmt(Date.parse(`${label}T00:00:00+09:00`),false,fullDate);
    const xScale = intraday ? {
      type:'linear',
      min:points.length>1?points[0].x:undefined,
      max:points.length>1?points.at(-1).x:undefined,
      ticks:{maxTicksLimit:7,callback:v=>fmt(v,true)},
      title:{display:true,text:'관측 시각 (KST)'}
    } : {
      type:'category',
      offset:false,
      ticks:{autoSkip:selected!=='1w',maxTicksLimit:7,maxRotation:0,callback:function(value){return formatDate(this.getLabelForValue(value));}},
      title:{display:true,text:'기준 날짜'}
    };
    wrap.hidden = false;
    chart = new Chart(canvas, {
      type:'line',
      data:{...(intraday?{}:{labels}),datasets:[{label:'100엔당 원화',data:series,borderColor:'#2563eb',backgroundColor:'#2563eb',borderWidth:1.8,pointRadius:['6m','1y','5y'].includes(selected)?0:3,pointHoverRadius:5,pointHitRadius:10,spanGaps:false,tension:0}]},
      options:{
        responsive:true,maintainAspectRatio:false,animation:false,parsing:!intraday,
        interaction:{mode:intraday?'nearest':'index',intersect:false,axis:'x'},
        scales:{x:xScale,y:{title:{display:true,text:'원 / 100엔'}}},
        plugins:{legend:{display:false},tooltip:{callbacks:{
          title:items=>items.length?(intraday?fmt(items[0].parsed.x,true,true):items[0].label):'',
          label:item=>`${item.parsed.y.toFixed(2)}원`
        }}}
      }
    });
  }
  async function load({switching=false}={}) {
    if (stopped || document.hidden) return;
    if (active && !switching) return;
    if (active) active.abort();
    const selected = period;
    const controller = new AbortController(); active = controller;
    if (switching) {app.dispatchEvent(new CustomEvent('exchange:history-reset',{detail:{message:'환율 데이터를 불러오는 중입니다.'}}));clearChart(); clearSummary(); note.textContent=''; status.textContent='환율 데이터를 불러오는 중입니다.';}
    const timeout = setTimeout(()=>controller.abort(),10000);
    try {
      const url = new URL(['1d','1w'].includes(selected)?app.dataset.shortHistoryUrl:app.dataset.historyUrl,location.href);
      url.searchParams.set('period',selected);
      const response = await fetch(url,{credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{Accept:'application/json'}});
      if (active !== controller) return;
      if (response.status===401||response.status===403||response.redirected) {stopped=true;app.dispatchEvent(new CustomEvent('exchange:history-reset',{detail:{message:'로그인 상태를 확인해 주세요.'}}));clearChart();clearSummary();status.textContent='로그인 상태를 확인해 주세요.';return;}
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const payload = await response.json();
      if (active===controller && selected===period) render(payload,selected);
    } catch (err) {
      if (active===controller) {app.dispatchEvent(new CustomEvent('exchange:history-error'));status.textContent=chart?'환율 조회 실패 · 이전 그래프를 유지합니다.':'환율 데이터를 불러오지 못했습니다. 새로고침해 주세요.';}
    } finally {clearTimeout(timeout);if(active===controller)active=null;}
  }
  buttons.forEach(button=>button.addEventListener('click',()=>{
    if(stopped)return;
    period=button.dataset.period;
    buttons.forEach(b=>{const on=b===button;b.classList.toggle('btn-primary',on);b.classList.toggle('btn-outline-primary',!on);b.setAttribute('aria-pressed',String(on));});
    load({switching:true});
  }));
  document.getElementById('ex-refresh').addEventListener('click',()=>load());
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)load();});
  setInterval(()=>{if(period==='1d')load();},30000);
  load({switching:true});
})();
