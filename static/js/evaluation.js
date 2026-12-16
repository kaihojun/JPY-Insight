(() => {
  'use strict';
  const app = document.getElementById('evaluation-app');
  if (!app) return;
  const $ = id => document.getElementById('ev-' + id);
  const horizons = ['1','7','14','30'];
  const charts = new Map();
  let payload, loading = false;
  const num = (v, d = 4) => typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—';
  const pct = v => v == null ? '—' : num(v,2) + '%';
  const order = o => 'ARIMA(' + o.join(',') + ')';
  const text = (id, v) => { $(id).textContent = v; };
  const pval = v => v === 0 ? '0 (수치 정밀도 한계)' : v < .0001 ? v.toExponential(3) : num(v);
  function table(id, rows, selected = -1) {
    const body = $(id); body.replaceChildren();
    rows.forEach((values, i) => {
      const tr = document.createElement('tr');
      if (i === selected) tr.classList.add('ev-selected');
      values.forEach(v => { const td = document.createElement('td'); td.textContent = String(v ?? '—'); tr.append(td); });
      body.append(tr);
    });
  }
  function chart(id, type, labels, datasets, options = {}) {
    if (charts.has(id)) charts.get(id).destroy();
    if (!window.Chart) return;
    charts.set(id, new window.Chart($(id), {type, data:{labels,datasets}, options:{responsive:true,maintainAspectRatio:false,animation:false, ...options}}));
  }
  const line = (label,data,color,extra={}) => ({type:'line',label,data,borderColor:color,backgroundColor:color,pointRadius:0,borderWidth:1.5,...extra});
  const bar = (label,data,color) => ({label,data,backgroundColor:color});
  function kpis(c) {
    $('kpis').replaceChildren();
    [['MAE',num(c.candidate.mae)+'원',c.mae_improvement_percent],['RMSE',num(c.candidate.rmse)+'원',c.rmse_improvement_percent],['MAPE',num(c.candidate.mape)+'%',c.mape_improvement_percent],['MSE Skill Score',num(c.mse_skill_score,6),c.mse_skill_score == null ? null : c.mse_skill_score*100]].forEach(([name,value,improvement],i)=>{
      const col=document.createElement('div'); col.className='col-6 col-xl-3';
      const card=document.createElement('div'); card.className='ev-card';
      const label=document.createElement('small'); label.textContent=name;
      const strong=document.createElement('strong');strong.className='ev-value';strong.textContent=value;
      const sub=document.createElement('small');sub.className=improvement>0?'ev-good':improvement<0?'ev-bad':'';
      sub.textContent=improvement==null?'비교 불가':(i===3?'MSE 개선율 ':'Naive 대비 개선율 ')+pct(improvement);
      card.append(label,strong,sub);col.append(card);$('kpis').append(col);
    });
  }
  function render() {
    const report=payload[$('model').value] || payload.original;
    const fixed=$('mode').value==='fixed_origin'; $('horizon').disabled=fixed;
    const h=$('horizon').value; const section=fixed?report.fixed_origin:report.walk_forward[h];
    const c=section.comparison, points=section.points, residual=report.residuals;
    text('context',`${order(report.order)} · ${fixed?'Fixed-origin (전체 시차 혼합)':'Walk-forward '+h+'일'} · ${c.candidate.count}개 평가`);
    kpis(c);
    table('metrics',[['MAE (원)',num(c.baseline.mae),num(c.candidate.mae),pct(c.mae_improvement_percent)],['RMSE (원)',num(c.baseline.rmse),num(c.candidate.rmse),pct(c.rmse_improvement_percent)],['MAPE (%)',num(c.baseline.mape),num(c.candidate.mape),pct(c.mape_improvement_percent)],['Mean Error (원)',num(c.baseline.mean_error),num(c.candidate.mean_error),'—']]);
    text('winner','RMSE 기준: '+(c.rmse_winner==='tie'?'동률':c.rmse_winner===c.baseline.method?'Naive 우수':'ARIMA 우수')+' · 통계적 유의성을 의미하지 않습니다.');
    const comparisons=horizons.map(k=>report.walk_forward[k].comparison);
    table('horizons',comparisons.map((v,i)=>[horizons[i]+'일',v.candidate.count,num(v.baseline.rmse),num(v.candidate.rmse),pct(v.rmse_improvement_percent)]),fixed?-1:horizons.indexOf(h));
    chart('rmse-chart','bar',horizons.map(k=>k+'일'),[bar('Naive',comparisons.map(v=>v.baseline.rmse),'#94a3b8'),bar('ARIMA',comparisons.map(v=>v.candidate.rmse),'#2563eb')],{scales:{y:{beginAtZero:true}}});
    chart('forecast-chart','line',points.map(p=>p.date),[line('하한',points.map(p=>p.lower),'#0d9488',{borderDash:[4,3]}),line('상한',points.map(p=>p.upper),'#0d9488',{borderDash:[4,3],fill:'-1',backgroundColor:'rgba(13,148,136,.12)'}),line('실제',points.map(p=>p.actual_rate),'#334155'),line('ARIMA',points.map(p=>p.predicted_rate),'#2563eb')],{interaction:{mode:'index',intersect:false}});
    table('points',points.map(p=>[p.date,p.origin_date,num(p.actual_rate,2),num(p.predicted_rate),num(p.lower),num(p.upper)]));
    const cv=section.coverage;
    text('coverage-note',`선택한 평가: 명목 ${pct(cv.confidence_level*100)} · 실제 ${pct(cv.coverage_percent)} · 차이 ${num(cv.coverage_gap_pp,2)}%p`);
    table('coverage',[['Fixed-origin',report.fixed_origin.coverage],...horizons.map(k=>[k+'일',report.walk_forward[k].coverage])].map(([name,v])=>[name,`${v.covered_count} / ${v.count}`,pct(v.coverage_percent),num(v.coverage_gap_pp,2),v.lower_violations,v.upper_violations,num(v.mean_interval_width,2),num(v.mean_interval_score,2)]),fixed?0:horizons.indexOf(h)+1);
    text('residual-info',`학습 잔차 ${residual.count}개 · 초기 제외 ${residual.burn_in}개 · 평균 ${num(residual.mean)}원 · 표준편차 ${num(residual.std)}원 · 표준화 평균 ${num(residual.standardized_mean)} · 표준화 표준편차 ${num(residual.standardized_std)} · 이상치 ${residual.outliers.length}개`);
    table('tests',[...residual.ljung_box.map(v=>['Ljung-Box '+v.lag,v.df,num(v.statistic),pval(v.p_value),v.reject?'기각':'기각 실패']),['Jarque-Bera',2,num(residual.jarque_bera.statistic),pval(residual.jarque_bera.p_value),residual.jarque_bera.reject?'정규성 기각':'기각 실패']]);
    const rp=residual.points;
    chart('residual-chart','line',rp.map(p=>p.date),[line('표준화 잔차',rp.map(p=>p.standardized),'#2563eb'),line('+3',rp.map(()=>3),'#b42318',{borderDash:[4,3]}),line('-3',rp.map(()=>-3),'#b42318',{borderDash:[4,3]}),line('이상치',rp.map(p=>Math.abs(p.standardized)>3?p.standardized:null),'#b42318',{showLine:false,pointRadius:3})]);
    const ac=residual.acf;
    chart('acf-chart','bar',ac.map(p=>p.lag),[bar('ACF',ac.map(p=>p.value),'#2563eb'),line('상한',ac.map(p=>p.upper),'#b42318',{borderDash:[4,3]}),line('하한',ac.map(p=>p.lower),'#b42318',{borderDash:[4,3]})]);
    chart('hist-chart','bar',residual.histogram.map(p=>`${num(p.lower,2)}~${num(p.upper,2)}`),[bar('빈도',residual.histogram.map(p=>p.count),'#2563eb')],{scales:{y:{beginAtZero:true}}});
    const qq=residual.qq, min=Math.min(qq[0].theoretical,qq[0].observed), max=Math.max(qq.at(-1).theoretical,qq.at(-1).observed);
    chart('qq-chart','scatter',[],[{label:'표준화 잔차 분위수',data:qq.map(p=>({x:p.theoretical,y:p.observed})),backgroundColor:'#2563eb',pointRadius:2},{type:'line',label:'y=x 기준선',data:[{x:min,y:min},{x:max,y:max}],borderColor:'#b42318',pointRadius:0,borderDash:[4,3]}],{scales:{x:{type:'linear',title:{display:true,text:'이론 분위수'}},y:{title:{display:true,text:'관측 분위수'}}}});
    table('outliers', [...residual.outliers].sort((a,b)=>Math.abs(b.standardized)-Math.abs(a.standardized)).map(p=>[p.date,num(p.residual),num(p.standardized)]));
  }
  function overview() {
    const d=payload.dataset,o=payload.optimization;
    text('data',`학습 ${d.train_count}개 (${d.train_start} ~ ${d.train_end}) · 평가 ${d.test_count}개 (${d.test_start} ~ ${d.test_end})`);
    text('policy','학습 구간 내부 후보 선정 · 외부 평가 보고 · 고정 모수 상태 갱신 · '+(payload.cache_hit?'캐시 사용':'신규 계산'));
    text('snapshot','Snapshot ID: '+d.snapshot_id);
    $('model').options[0].textContent='기존 '+order(payload.original.order);
    $('model').options[1].disabled=!payload.candidate;
    $('model').options[1].textContent=payload.candidate?'개선 후보 '+order(payload.candidate.order):'개선 후보 없음';
    $('model').value='original';
    text('opt-info',`내부 학습 ${o.inner_train_count}개 · 내부 검증 ${o.inner_validation_count}개 · 최소 개선 기준 ${pct(o.minimum_improvement_percent)} · 최고 개선율 ${pct(o.best_improvement_percent)}`);
    table('candidates',o.candidates.map(p=>[order(p.order),p.status+(p.message?' / '+p.message:''),num(p.rmse),num(p.mae),p.order.join(',')===o.selected_order.join(',')?'선정':'—']),o.candidates.findIndex(p=>p.order.join(',')===o.selected_order.join(',')));
    text('opt-status',`내부 최적 ${order(o.best_order)} · 선정 ${order(o.selected_order)} · ${({retained_baseline:'기존 모형 유지',candidate_evaluated:'개선 후보 평가 완료',candidate_evaluation_failed:'후보 평가 실패'})[payload.candidate_status] || payload.candidate_status}`);
    text('candidate-compare',payload.candidate?'외부 1일 RMSE: 기존 '+num(payload.original.walk_forward['1'].comparison.candidate.rmse)+'원 / 후보 '+num(payload.candidate.walk_forward['1'].comparison.candidate.rmse)+'원':'외부 별도 후보 평가 결과 없음');
  }
  function fail(e) { $('results').hidden=true; $('status').hidden=false; $('status').className='alert alert-danger'; text('status',e.message || '평가 결과 표시 실패'); $('retry').hidden=false; }
  async function load() {
    if(loading)return; loading=true; $('retry').hidden=true; $('results').hidden=true; $('status').hidden=false; $('status').className='alert alert-info'; text('status','평가 결과를 불러오는 중입니다. 최초 계산은 시간이 걸릴 수 있습니다.');
    const controller=new AbortController(); const timer=setTimeout(()=>controller.abort(),180000);
    try {
      const response=await fetch(app.dataset.api,{credentials:'same-origin',headers:{Accept:'application/json'},signal:controller.signal});
      const data=await response.json().catch(()=>null);
      if(!response.ok)throw new Error(data?.error?.message || `평가 요청 실패 (HTTP ${response.status})`);
      if(!data?.original || !data?.dataset || !data?.optimization)throw new Error('평가 응답 형식이 올바르지 않습니다.');
      payload=data; overview(); $('results').hidden=false; render();
      if(window.Chart) $('status').hidden=true; else { $('status').className='alert alert-warning'; text('status','Chart.js를 불러오지 못했습니다. 표 데이터는 확인할 수 있습니다.'); $('retry').hidden=false; }
    } catch(e) { fail(e.name==='AbortError'?new Error('평가 요청 시간이 초과되었습니다. 다시 조회해 주세요.'):e); }
    finally {clearTimeout(timer); loading=false;}
  }
  ['model','mode','horizon'].forEach(id=>$(id).addEventListener('change',()=>{if(payload)try{render();}catch(e){fail(e);}}));
  $('retry').addEventListener('click',load); load();
})();
