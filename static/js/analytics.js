/* JPY Insight: read-only analytics overview. Chart.js 4.5.1. */
(() => {
    'use strict';
    const root = document.getElementById('analyticsPage');
    if (!root) return;
    const $ = id => document.getElementById(id);
    const periods = new Set(['1m', '3m', '6m', '1y', '5y']);
    const colors = {rate:'#2563eb', ma5:'#ea580c', ma20:'#059669', ma60:'#9333ea', event:'#64748b'};
    const dayMs = 86400000;
    const day = date => Date.parse(date + 'T00:00:00Z') / dayMs;
    const dateString = value => new Date(Math.round(value) * dayMs).toISOString().slice(0, 10);
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    const fmt = (value, kind='number') => {
        if (value == null) return '—';
        if (kind === 'text') return typeof value === 'string' ? value : '—';
        if (!finite(value)) return '—';
        const n = value.toLocaleString('ko-KR', {maximumFractionDigits: kind === 'integer' ? 0 : 4});
        if (kind === 'won') return n + '원';
        if (kind === 'signed') return (value > 0 ? '+' : '') + n + '%';
        return kind === 'percent' ? n + '%' : n;
    };
    const element = (tag, value, className) => {
        const node = document.createElement(tag);
        if (value != null) node.textContent = value;
        if (className) node.className = className;
        return node;
    };
    const get = (obj, path) => path.split('.').reduce((value, key) => value?.[key], obj);
    const chartIds = ['anTrend','anReturns','anCumulative','anVolatility','anHistogram','anRateAcf','anReturnAcf'];
    const charts = new Map();
    let events = [], currentPeriod = root.dataset.defaultPeriod, controller = null, selectedEvent = -1;
    function clearCharts() {
        charts.forEach(chart => chart.destroy());
        charts.clear();
    }
    function showStatus(message, error=false) {
        $('anStatus').textContent = message;
        $('anStatus').classList.toggle('text-danger', error);
    }
    function setPeriod(period) {
        root.querySelectorAll('[data-an-period]').forEach(button => {
            const active = button.dataset.anPeriod === period;
            button.classList.toggle('active', active);
            button.setAttribute('aria-pressed', String(active));
        });
    }
    function makeChart(id, type, data, options={}, plugins=[]) {
        const canvas = $(id), holder = canvas.parentElement;
        const hasData = data.datasets.some(ds => ds.data.some(p => finite(typeof p === 'object' && p !== null ? p.y : p)));
        holder.hidden = !hasData;
        $(id + 'Empty').hidden = hasData;
        if (!hasData) return;
        const chart = new window.Chart(canvas, {type, data, options: {
            responsive:true, maintainAspectRatio:false, animation:false,
            ...options,
        }, plugins});
        charts.set(id, chart);
    }
    function dateOptions(result, yTitle, extra={}) {
        return {
            interaction:{mode:'nearest',axis:'x',intersect:false},
            scales:{x:{type:'linear', min:day(result.start_date), max:day(result.end_date),
                ticks:{precision:0,maxTicksLimit:7,callback:dateString}, grid:{display:false}, title:{display:true,text:'관측 날짜'}},
                y:{title:{display:true,text:yTitle}}},
            plugins:{tooltip:{callbacks:{title:items=>items.length ? dateString(items[0].parsed.x) : '',
                label:item=>item.dataset.label+': '+fmt(item.parsed.y, yTitle.includes('%')?'percent':'number')}}},
            ...extra,
        };
    }
    function lineData(series, key, label, color) {
        return {label, data:series.map(row=>({x:day(row.date), y:finite(row[key])?row[key]:null})),
            borderColor:color, backgroundColor:color, borderWidth:1.8, pointRadius:series.length>90?0:2,
            pointHoverRadius:4, tension:0, spanGaps:false};
    }
    const eventLines = {
        id:'analyticsEventLines',
        afterDatasetsDraw(chart) {
            const {ctx,chartArea,scales} = chart;
            if (!chartArea) return;
            ctx.save();
            ctx.beginPath(); ctx.rect(chartArea.left,chartArea.top,chartArea.width,chartArea.height); ctx.clip();
            // All actual event dates, including days without rate observations.
            const dates = new Set(events.map(event=>event.event_date));
            const activeDate = events[selectedEvent]?.event_date;
            for (const date of dates) {
                const x = scales.x.getPixelForValue(day(date));
                if (!finite(x)) continue;
                ctx.strokeStyle = date===activeDate?'#9333ea':'rgba(100,116,139,.48)';
                ctx.lineWidth = date===activeDate?2:1;
                ctx.setLineDash([4,4]); ctx.beginPath(); ctx.moveTo(x,chartArea.top); ctx.lineTo(x,chartArea.bottom); ctx.stroke();
            }
            ctx.restore();
        },
    };
    function renderCharts(result) {
        const series = result.series;
        const trendOpts = dateOptions(result, '원 / 100 JPY');
        trendOpts.onClick = (click, _items, chart) => {
            if (!finite(click.x) || !finite(click.y) || click.y<chart.chartArea.top || click.y>chart.chartArea.bottom) return;
            let nearest=-1, distance=9;
            events.forEach((event,i)=>{
                const d=Math.abs(chart.scales.x.getPixelForValue(day(event.event_date))-click.x);
                if (d<distance) {nearest=i;distance=d;}
            });
            if (nearest>=0) { $('anEventSelect').value=String(nearest); selectEvent(nearest); }
        };
        makeChart('anTrend','line',{datasets:[
            lineData(series,'rate','환율',colors.rate),lineData(series,'ma5','MA5',colors.ma5),
            lineData(series,'ma20','MA20',colors.ma20),lineData(series,'ma60','MA60',colors.ma60),
        ]},trendOpts,[eventLines]);
        makeChart('anReturns','bar',{datasets:[{label:'단순 수익률',data:series.map(r=>({x:day(r.date),y:r.simple_return_pct})),
            backgroundColor:series.map(r=>r.simple_return_pct>0?'#dc2626':'#2563eb'),maxBarThickness:12},
            {...lineData(series,'log_return_pct','로그 수익률','#0d9488'),type:'line',pointRadius:0,hidden:true}]},dateOptions(result,'수익률 (%)'));
        makeChart('anCumulative','line',{datasets:[lineData(series,'cumulative_return_pct','누적 변화율','#2563eb')]},dateOptions(result,'변화율 (%)'));
        makeChart('anVolatility','line',{datasets:[lineData(series,'volatility20_pct','20관측일','#ea580c'),lineData(series,'volatility60_pct','60관측일','#9333ea')]},dateOptions(result,'연율화 변동성 (%)'));
        const bins=result.distribution.histogram.bins;
        makeChart('anHistogram','bar',{labels:bins.map(b=>fmt(b.start)+' ~ '+fmt(b.end)),datasets:[{label:'관측 빈도',data:bins.map(b=>b.count),backgroundColor:'#60a5fa',borderColor:'#2563eb',borderWidth:1,barPercentage:1,categoryPercentage:1}]},{
            scales:{y:{beginAtZero:true,ticks:{precision:0},title:{display:true,text:'관측 건수'}},x:{ticks:{maxRotation:45,autoSkip:true},title:{display:true,text:'원 / 100 JPY'}}},
            plugins:{legend:{display:false},tooltip:{callbacks:{title:items=>{const b=bins[items[0].dataIndex];return '['+fmt(b.start)+', '+fmt(b.end)+(b.right_inclusive?']':')');}}}},
        });
        for (const [id,key] of [['anRateAcf','rate'],['anReturnAcf','log_return']]) {
            const points=result.autocorrelation[key].points;
            makeChart(id,'bar',{labels:points.map(p=>String(p.lag)),datasets:[{label:'ACF',data:points.map(p=>p.acf),backgroundColor:'#2563eb',maxBarThickness:7}]},{
                scales:{y:{min:-1,max:1},x:{title:{display:true,text:'시차 (Lag)'}}},plugins:{legend:{display:false}},
            });
        }
    }
    function svgEl(tag,attrs,text) {
        const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
        for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,String(v));
        if (text!=null) el.textContent=text;
        return el;
    }
    function renderBoxplot(box) {
        const host=$('anBoxplot'), tbody=$('anOutliers');
        host.replaceChildren(); tbody.replaceChildren();
        $('anOutlierCount').textContent='IQR 이상치 후보 '+fmt(box.outlier_count,'integer')+'건';
        if (!box.count || !finite(box.min) || !finite(box.max)) {
            $('anBoxplotSummary').textContent='계산 가능한 데이터가 없습니다.'; return;
        }
        const range=box.max-box.min;
        const pad=range===0?Math.max(1,Math.abs(box.min)*.005):range*.06;
        const low=box.min-pad, high=box.max+pad;
        const x=v=>45+(v-low)/(high-low)*710;
        const svg=svgEl('svg',{viewBox:'0 0 800 155','aria-hidden':'true'});
        const add=(tag,attrs,text)=>{const node=svgEl(tag,attrs,text);svg.append(node);return node;};
        const line=(x1,y1,x2,y2,stroke,width=1)=>add('line',{x1,y1,x2,y2,stroke,'stroke-width':width});
        line(45,112,755,112,'#94a3b8');
        for(let i=0;i<=5;i++){const v=low+(high-low)*i/5, px=x(v);line(px,112,px,119,'#94a3b8');add('text',{x:px,y:136,'font-size':13,'text-anchor':'middle',fill:'#475569'},v.toLocaleString('ko-KR',{maximumFractionDigits:2}));}
        line(x(box.lower_whisker),62,x(box.upper_whisker),62,'#64748b',2);
        for(const v of [box.lower_whisker,box.upper_whisker])line(x(v),43,x(v),81,'#64748b',2);
        add('rect',{x:x(box.q1),y:37,width:Math.max(1,x(box.q3)-x(box.q1)),height:50,fill:'#dbeafe',stroke:'#2563eb','stroke-width':2});
        line(x(box.median),37,x(box.median),87,'#2563eb',3);
        for(const outlier of box.outliers){
            const dot=add('circle',{cx:x(outlier.rate),cy:62,r:3.7,fill:'#dc2626','fill-opacity':.75});
            dot.append(svgEl('title',{},outlier.date+' · '+fmt(outlier.rate,'won')));
            const tr=element('tr');
            tr.append(element('td',outlier.date),element('td',fmt(outlier.rate,'won')),element('td',outlier.side==='LOWER'?'하단':'상단'));
            tbody.append(tr);
        }
        host.append(svg);
        $('anBoxplotSummary').textContent=`하단 수염 ${fmt(box.lower_whisker,'won')} · Q1 ${fmt(box.q1,'won')} · 중앙값 ${fmt(box.median,'won')} · Q3 ${fmt(box.q3,'won')} · 상단 수염 ${fmt(box.upper_whisker,'won')} · IQR ${fmt(box.iqr,'won')}`;
        if(!box.outliers.length){const row=element('tr');const cell=element('td','이상치 후보가 없습니다.','text-muted');cell.colSpan=3;row.append(cell);tbody.append(row);}
    }
    const impacts={STRONG:'엔화 강세 요인',WEAK:'엔화 약세 요인',NEUTRAL:'중립',UNCERTAIN:'영향 불확실'};
    function safeLink(value) {
        if(typeof value!=='string' || /[\s\\\x00-\x1f\x7f]/.test(value))return null;
        try {const u=new URL(value);return ['https:','http:'].includes(u.protocol)&&u.hostname&&!u.username&&!u.password?u.href:null;} catch {return null;}
    }
    function selectEvent(index) {
        selectedEvent=index;
        const detail=$('anEventDetail'), event=events[index]; detail.replaceChildren(); detail.hidden=!event;
        if(event){
            detail.append(element('h6',event.title,'fw-bold'),element('p',`${event.event_date} · ${event.source} · ${event.category} · ${impacts[event.impact]||'영향 불확실'}`,'an-note'));
            detail.append(element('p','발행 시각(KST): '+(event.published_at||'—'),'an-note'));
            detail.append(element('p',event.summary||'저장된 AI 요약이 없습니다.','an-wrap'));
            const grid=element('div',null,'an-event-grid');
            for(const [label,key] of [['직전 관측','before'],['이벤트 당일','same_day'],['직후 관측','after']]){
                const point=event[key], card=element('div');card.append(element('div',label,'an-note'),element('strong',point?fmt(point.rate,'won'):'미관측'),element('div',point?point.date:'—','an-note'));grid.append(card);
            }
            detail.append(grid);
            for(const [label,key] of [['직전 → 당일','before_to_event_pct'],['당일 → 직후','event_to_after_pct'],['직전 → 직후','before_to_after_pct']]){
                const value=event[key];detail.append(element('p',label+': '+fmt(value,'signed'),finite(value)?(value>0?'an-up':value<0?'an-down':'')+' mb-1':'an-note mb-1'));
            }
            const href=safeLink(event.source_url);
            if(href){const link=element('a','뉴스 원문 보기','btn btn-outline-primary btn-sm mt-2');link.href=href;link.target='_blank';link.rel='noopener noreferrer';detail.append(link);}
        }
        charts.get('anTrend')?.draw();
    }
    function renderEvents(data){
        events=data.events;
        const select=$('anEventSelect');select.replaceChildren();
        $('anEventCount').textContent=`이벤트 뉴스 ${data.event_count}건 · 당일 관측 ${data.same_day_count}건 · 전후 비교 가능 ${data.before_after_count}건`;
        if(!events.length){select.append(element('option','조회 기간에 저장된 주요 경제 이벤트가 없습니다.'));select.disabled=true;selectEvent(-1);return;}
        events.forEach((event,i)=>{const opt=element('option',event.event_date+' · '+event.title);opt.value=String(i);select.append(opt);});
        select.disabled=false; select.value='0'; selectEvent(0);
    }
    function validate(result, period){
        if(!result || result.period!==period || !Array.isArray(result.series) || result.count!==result.series.length || !result.statistics || !result.volatility || !result.quality || !Array.isArray(result.distribution?.histogram?.bins) || !Array.isArray(result.distribution?.boxplot?.outliers) || !Array.isArray(result.autocorrelation?.rate?.points) || !Array.isArray(result.autocorrelation?.log_return?.points) || !Array.isArray(result.events?.events) || !finite(day(result.start_date)) || !finite(day(result.end_date))) throw new Error('잘못된 분석 API 응답입니다.');
    }
    function render(result){
        root.querySelectorAll('[data-an-value]').forEach(node=>{
            const value=get(result,node.dataset.anValue);node.textContent=fmt(value,node.dataset.format);
            node.classList.toggle('an-up',node.dataset.format==='signed'&&finite(value)&&value>0);
            node.classList.toggle('an-down',node.dataset.format==='signed'&&finite(value)&&value<0);
        });
        $('anMissingDates').textContent=(result.quality.unobserved_weekdays||[]).join(', ')||'없음';
        $('anResults').hidden=false;
        renderEvents(result.events); renderCharts(result); renderBoxplot(result.distribution.boxplot);
    }
    async function load(period){
        if(!periods.has(period))return;
        controller?.abort(); const request=new AbortController();controller=request;currentPeriod=period;
        setPeriod(period);clearCharts();$('anResults').hidden=true;$('anLogin').hidden=true;
        showStatus('분석 데이터를 불러오는 중입니다.');
        try{
            if(typeof window.Chart!=='function')throw new Error('Chart.js를 불러오지 못했습니다. 인터넷 연결을 확인한 뒤 페이지를 새로고침하세요.');
            const url=new URL(root.dataset.apiUrl,window.location.origin);url.searchParams.set('period',period);
            const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:request.signal});
            if(controller!==request)return;
            if(response.redirected || response.status===401 || response.status===403){
                const link=$('anLogin');link.href=window.location.href;link.hidden=false;
                throw new Error('로그인 상태를 확인하고 다시 로그인하세요.');
            }
            if(!response.ok)throw new Error(`분석 조회 실패 (HTTP ${response.status}). 다시 조회하세요.`);
            if(!(response.headers.get('content-type')||'').includes('application/json'))throw new Error('JSON 응답을 받지 못했습니다. 로그인 상태를 확인하세요.');
            const result=await response.json(); if(controller!==request)return;
            validate(result,period);render(result);
            showStatus(`${result.start_date} ~ ${result.end_date} · ${result.source} · 실제 관측 ${fmt(result.count,'integer')}건${result.count===0?' · 조회 기간에 환율 데이터가 없습니다.':''}`);
        }catch(error){
            if(error.name==='AbortError'||controller!==request)return;
            clearCharts();$('anResults').hidden=true;showStatus(error.message||'분석 데이터를 조회하지 못했습니다.',true);
        }finally{if(controller===request)controller=null;}
    }
    root.querySelectorAll('[data-an-period]').forEach(button=>button.addEventListener('click',()=>load(button.dataset.anPeriod)));
    $('anReload').addEventListener('click',()=>load(currentPeriod));
    $('anEventSelect').addEventListener('change',event=>selectEvent(Number(event.target.value)));
    load(periods.has(currentPeriod)?currentPeriod:'1y');
})();
