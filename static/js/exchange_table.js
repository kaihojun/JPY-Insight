(() => {
  'use strict';
  const app=document.getElementById('exchange-app');
  if (!app) return;
  const byId=id=>document.getElementById(id);
  const body=byId('ex-table-body'), status=byId('ex-table-status'), note=byId('ex-table-note');
  const heading=byId('ex-table-date-heading'), pageLabel=byId('ex-table-page');
  const prev=byId('ex-table-prev'), next=byId('ex-table-next');
  if (![body,status,note,heading,pageLabel,prev,next].every(Boolean)) return;
  const PAGE_SIZE=10;
  let rows=[], page=1, period='', source='';
  const number=new Intl.NumberFormat('ko-KR',{minimumFractionDigits:2,maximumFractionDigits:2});
  const date=new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'});
  const time=new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
  function cell(tr,value,align=false,change=null){
    const td=document.createElement('td');td.textContent=value;
    if(align)td.classList.add('text-end');
    if(change!==null&&change!==0)td.classList.add(change>0?'ex-up':'ex-down');
    tr.append(td);
  }
  function signed(n){return (n>0?'+':'')+number.format(n===0?0:n);}
  function render(){
    const pages=Math.ceil(rows.length/PAGE_SIZE);
    page=Math.max(1,Math.min(page,pages||1));
    body.replaceChildren();
    const start=(page-1)*PAGE_SIZE;
    for(const row of rows.slice(start,start+PAGE_SIZE)){
      const tr=document.createElement('tr');
      cell(tr,date.format(row.x)+(period==='1d'?' '+time.format(row.x):''));
      cell(tr,number.format(row.y)+'원',true);
      cell(tr,row.change===null?'—':signed(row.change)+'원',true,row.change);
      cell(tr,row.percent===null?'—':signed(row.percent)+'%',true,row.percent);
      body.append(tr);
    }
    if(!rows.length){const tr=document.createElement('tr');cell(tr,'표시할 환율 데이터가 없습니다.');tr.firstChild.colSpan=4;body.append(tr);}
    pageLabel.textContent=pages?`${page} / ${pages} 페이지 · ${start+1}–${Math.min(start+PAGE_SIZE,rows.length)} / ${rows.length.toLocaleString('ko-KR')}건`:'0 / 0 페이지';
    prev.disabled=page<=1;next.disabled=page>=pages;
  }
  app.addEventListener('exchange:history',event=>{
    const d=event.detail;
    if(period!==d.period)page=1;
    period=d.period;source=d.source;
    heading.textContent=period==='1d'?'관측 시각 (KST)':'기준 날짜';
    rows=d.points.map((p,i)=>{
      const prior=i?d.points[i-1]:null;
      // Do not label changes across missing observations as regular-period changes.
      const maxGap=period==='1d'?300000:86400000;
      const comparable=prior&&p.x-prior.x<=maxGap;
      const change=comparable?p.y-prior.y:null;
      return {x:p.x,y:p.y,change,percent:comparable?change/prior.y*100:null};
    }).reverse();
    status.textContent=`${source} · ${rows.length.toLocaleString('ko-KR')}건 · 최신순`;
    note.textContent=period==='1d'?'직전 관측값과 비교합니다. 5분을 초과하는 관측 공백 및 최초 관측값은 비교하지 않습니다.':'직전 일별 관측값과 비교합니다. 날짜 공백 및 조회 기간의 최초 관측값은 비교하지 않습니다.';
    render();
  });
  app.addEventListener('exchange:history-reset',event=>{rows=[];page=1;status.textContent=event.detail.message;note.textContent='';render();});
  app.addEventListener('exchange:history-error',()=>{status.textContent=rows.length?'조회 실패 · 마지막 조회 결과를 유지합니다.':'환율 상세 내역을 불러오지 못했습니다.';});
  prev.addEventListener('click',()=>{if(page>1){page--;render();}});
  next.addEventListener('click',()=>{if(page*PAGE_SIZE<rows.length){page++;render();}});
})();
