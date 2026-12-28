// All ledger views respect the reporting cutoff. Backtests have one frozen origin.
const end = months.at(-1);
const inr = x => (x < 0 ? '−' : '') + '₹' + number.format(Math.round(Math.abs(x)));
const meter = (share, loss=false) =>
  `<span class="track ${loss?'loss':''}"><i style="width:${Math.max(0,Math.min(100,100*share))}%"></i></span>`;
const tr = (label, ...values) => `<tr><th scope="row">${label}</th>${values.map(x=>`<td>${x}</td>`).join('')}</tr>`;
const empty = msg => `<div class="empty">${msg}</div>`;
let savedPeriod = end;
let currentRows = [];
function switchView(view) {
  if (!$('period').disabled) savedPeriod = $('period').value;
  $('period').disabled = view==='risk';
  $('period').value = view==='risk' ? end : savedPeriod;
  for (const b of $('viewNav').querySelectorAll('button')) {
    b.setAttribute('aria-pressed', String(b.value === view));
    $(b.value).hidden = b.value!==view;
  }
  draw();
}
$('viewNav').onclick = e => {
  const target = e.target.closest('button');
  if (target) switchView(target.value);
};
function downloadView() {
  const view=selected('viewNav');
  if (view==='overview') return exportCsv();
  const suffix={retention:'tenure-paise',economics:'scenario-inr',risk:'review-inr-'+$('population').value};
  if (currentRows.length) saveCsv(currentRows,Object.keys(currentRows[0]),suffix[view]);
}
function setRows(rows,label) {
  currentRows=rows;
  $('export').disabled=rows.length===0;
  $('export').title=rows.length ? 'Export '+label+' as CSV' : 'No eligible rows at this cutoff';
  $('export').setAttribute('aria-label',$('export').title);
}

function retentionView(month, visible) {
  const first=visible.slice(-6)[0];
  $('window').textContent=`${dateLabel(first)} – ${dateLabel(month)} · up to 6 months`;
  const flows=data.tenure.filter(r=>included(r)&&r.month>=first&&r.month<=month);
  const loss=total(flows,'lost_mrr');
  const bands=['1-3','4-6','7+'].map(tenure=>{
    const rows=flows.filter(r=>r.tenure===tenure);
    const n=total(rows,'exposures'), lost=total(rows,'cancellations'), value=total(rows,'lost_mrr');
    return {start:first,end:month,channel:$('channel').value||'All',tenure,exposures:n,cancellations:lost,
      monthly_rate:ratio(lost,n),lost_mrr:value,share:ratio(value,loss),
      contraction:total(rows,'contraction'),expansion:total(rows,'expansion'),existing_change:total(rows,'existing_change')};
  }).filter(r=>r.exposures);
  setRows(bands,'tenure breakdown in paise');
  $('tenure').innerHTML=bands.length ? table(
    ['Months since signup','Exposures','Exits','Monthly churn','MRR cancelled','Share of losses','Existing change'],
    bands.map(r=>tr(r.tenure,number.format(r.exposures),r.cancellations,pct(r.monthly_rate),money(r.lost_mrr),
      `<span class="fig">${meter(r.share,true)}${pct(r.share)}</span>`,delta(r.existing_change))))
    : empty('No customers were active at the start of this period.');
  const highest=key=>bands.slice().sort((a,b)=>b[key]-a[key])[0];
  $('tenureStory').hidden=!loss;
  if(loss) {
    const risk=highest('monthly_rate'), moneyBand=highest('lost_mrr');
    $('tenureStory').innerHTML=`<strong>Rate vs amount</strong><span>Monthly churn peaked in months <b>${risk.tenure}</b> at ${pct(risk.monthly_rate)}. Customers in months <b>${moneyBand.tenure}</b> accounted for ${pct(moneyBand.share)} of the ${money(loss)} in cancelled MRR. Existing change also includes upgrades and downgrades.</span>`;
  }
  const measures=data.m6_intervals.filter(r=>included(r)&&r.month===month);
  const fixed=month===end;
  const labels=['Channel','Eligible','Active at M6','95% interval'];
  if (fixed) labels.push('M6 survival','95% interval');
  $('statistics').innerHTML=measures.length?table(labels,measures.map(r=>{
    const vals=[number.format(r.eligible),pct(r.retention),pct(r.lower)+' – '+pct(r.upper)];
    if (fixed) {
      const km=data.survival.find(a=>a.channel===r.channel&&a.age===6);
      vals.push(pct(km.survival),pct(km.lower)+' – '+pct(km.upper));
    }
    return tr(r.channel,...vals);
  })):empty('The first eligible cohort reaches M6 in July 2024.');
  const adj=data.comparisons[1];
  if (!fixed) {
    $('adjusted').textContent='Choose October 2026 for survival intervals and All channels for the adjusted comparison.';
  } else if ($('channel').value) {
    $('adjusted').textContent='Choose All channels to compare paid search with partners after adjusting for signup month and initial price.';
  } else {
    $('adjusted').textContent=`After adjusting for signup month and initial price, paid-search retention was ${(-100*adj.difference).toFixed(2)} percentage points below partner retention. The simulator assigns channel risks. This comparison cannot establish causality.`;
  }
  $('design').hidden=!fixed || !['','Paid search'].includes($('channel').value);
  const design=data.experiment[Number($('uplift').value)];
  $('designText').innerHTML=`<strong>${design.months_to_m6.toFixed(1)} months</strong><span>A change from ${pct(design.baseline)} to ${pct(design.baseline+design.lift)} needs about <b>${number.format(design.per_arm)} accounts per group</b> at ${design.signups_per_month.toFixed(1)} new accounts per month, assuming full enrolment.</span>`;
}
data.experiment.forEach((r,i)=>$('uplift').add(new Option('+'+Math.round(100*r.lift)+' percentage points',i)));
$('uplift').value='1';
$('uplift').onchange=draw;

const terms = [
  ...channels.map((ch,i)=>['cac'+i,ch+' CAC (₹)',assumptions.cac_inr[ch],0,1000000]),
  ['margin','Contribution margin (%)',100*assumptions.margin,0,100],
  ['discount','Annual discount (%)',100*assumptions.annual_discount,0,100],
  ['decay','Monthly cash decline (%)',100*assumptions.monthly_decay,0,100]
];
$('terms').innerHTML=terms.map(([id,label,val,min,max])=>
  `<label>${label}<input type="number" required min="${min}" max="${max}" step="any" id="${id}" value="${val}"></label>`).join('');
$('terms').oninput=draw;
$('reset').onclick=()=>{ $('terms').reset();draw(); };
const val = id=>$(id).valueAsNumber;
function profile(ch,month,cycles) {
  const rows=data.cohort_cash.filter(r=>r.channel===ch&&r.month<=month&&r.age<cycles);
  const complete=rows.filter(r=>r.age===cycles-1);
  const allowed=new Set(complete.map(r=>r.joined));
  const n=total(complete,'signups');
  if(!n) return null;
  const cash=Array(cycles).fill(0);
  for(const r of rows) if(allowed.has(r.joined)) cash[r.age]+=r.cash/100/n;
  return {n,cash};
}
const sum=arr=>arr.reduce((s,x)=>s+x,0);
function estimate(cash,cac,margin,discount,decay) {
  let cumulative=0, payback=null, observed=0, tail=0;
  const basis=sum(cash.slice(-3))/3;
  for(let i=0;i<assumptions.forecast_months;i++) {
    const pv=margin*Math.pow(1+discount,-i/12);
    if (i<12) {
      observed+=cash[i]*pv;
      cumulative+=cash[i]*margin;
      if(payback===null && cumulative>=cac) payback=i+1;
    } else tail+=basis*Math.pow(1-decay,i-11)*pv;
  }
  return {cash_12_inr:sum(cash),contribution_12_inr:cumulative-cac,payback_cycles:payback,
    discounted_year1_inr:observed,discounted_tail_inr:tail,clv_inr:observed+tail,
    clv_cac:ratio(observed+tail,cac),npv_inr:observed+tail-cac};
}
function economics(month) {
  const out=$('outlook');
  const ok=$('terms').checkValidity();
  $('scenarioError').textContent=ok?'':'Enter all costs from ₹0 to ₹10,00,000 and rates from 0% to 100%.';
  if(!ok) {out.innerHTML='';setRows([],'');return;}
  const margin=val('margin')/100, discount=val('discount')/100, decay=val('decay')/100;
  const filtered=channels.filter(ch=>included({channel:ch}));
  const results=[], early=[];
  for(const ch of filtered) {
    const short=profile(ch,month,7);
    if(short) early.push(tr(ch,number.format(short.n),inr(sum(short.cash)),inr(sum(short.cash)*margin)));
    const p=profile(ch,month,12);
    if(!p) continue;
    const cac=val('cac'+channels.indexOf(ch));
    const r=estimate(p.cash,cac,margin,discount,decay);
    results.push({cutoff:month,channel:ch,signups:p.n,margin,annual_discount:discount,
      monthly_decay:decay,assumed_cac_inr:cac,...r});
  }
  setRows(results,'profitability assumptions and results in INR');
  const earlyPanel=early.length ? `<section><h2>Cash from signup through M6</h2>
    <p>Seven billing cycles per eligible signup. This earlier window includes more cohorts than the full year above.</p>
    <div class="scroll">${table(['Channel','Signups','Mean cash','Cash × margin'],early)}</div></section>`:'';
  if (!results.length) {
    out.innerHTML=empty('Twelve billing cycles are required. Choose December 2024 or later.')+earlyPanel;
    return;
  }
  const first=table(['Channel','Signups','Mean cash','Assumed CAC','After CAC','Payback','Break-even CAC'],
    results.map(r=>tr(r.channel,number.format(r.signups),inr(r.cash_12_inr),inr(r.assumed_cac_inr),
      `<b class="${tone(r.contribution_12_inr)}">${inr(r.contribution_12_inr)}</b>`,
      r.payback_cycles===null?'Over 12 cycles':r.payback_cycles+' cycles',inr(r.cash_12_inr*margin))));
  const second=table(['Channel','First year PV','Forecast PV','Modelled CLV','CLV / CAC','Net present value'],
    results.map(r=>tr(r.channel,inr(r.discounted_year1_inr),inr(r.discounted_tail_inr),
      inr(r.clv_inr),r.clv_cac===null?'—':r.clv_cac.toFixed(2)+'×',inr(r.npv_inr))));
  const sensitivity=table(['Channel','3% decline','5% decline','8% decline'],
    results.map(r=>tr(r.channel,...[.03,.05,.08].map(d=>inr(estimate(profile(r.channel,month,12).cash,
      r.assumed_cac_inr,margin,discount,d).npv_inr)))));
  out.innerHTML=`<section><h2>First-year contribution per signup</h2>
    <p>Every eligible customer contributes 12 billing cycles, including zero receipts after cancellation. After CAC = cash × margin − acquisition cost. Payback uses undiscounted cash.</p>
    <div class="scroll">${first}</div></section>
    <section><h2>Five-year customer lifetime value (CLV)</h2>
    <p>Present value (PV) of contribution before acquisition cost. After the first 12 cycles, mean cash in cycles 10–12 falls at the assumed monthly rate through cycle 60. Net present value subtracts CAC.</p>
    <div class="scroll">${second}</div>
    <div class="ribbon"><strong>Forecast exposure</strong><span>${results.map(r=>r.channel+': '+pct(ratio(r.discounted_tail_inr,r.clv_inr),1)).join(' · ')} of estimated value comes from projected receipts.</span></div></section>
    <section><h2>How sensitive is net value to cash decline?</h2>
    <p>Change the monthly decline after year one while holding your costs, margin and discount rate fixed.</p>
    <div class="scroll">${sensitivity}</div></section>`+earlyPanel;
}

$('population').onchange=draw;
function riskView() {
  const pop=$('population').value, ch=$('channel').value||'All';
  const dataSet=r=>r.population===pop;
  const r=data.risk_summary.find(x=>dataSet(x)&&x.channel===ch);
  const rows=data.model_scores.filter(dataSet);
  const test=rows.find(x=>x.split==='test');
  $('simNote').textContent=pop==='Original'?
    'Original simulated ledger · October 2026 snapshot for November renewals. Scores use contract and billing history.':
    'Separate simulation · Activity and support demand help drive cancellations by design. Its customers and forecasts are separate from the original ledger.';
  const tile=(label,value,note)=>`<article><small>${label}</small><strong>${value}</strong><p>${note}</p></article>`;
  $('scorecard').innerHTML=tile('Active accounts',number.format(r.active),ch+' · October 2026')+
    tile('Expected exits',r.expected_losses.toFixed(1),'Sum of probabilities')+
    tile('Expected MRR loss',inr(r.expected_loss_inr),'Probability × monthly price')+
    tile('Loss in top 10%',inr(r.top_loss_inr),r.reviewed+' accounts by probability');
  $('riskNote').textContent='Expected loss covers cancellations only. We have no November outcomes or evidence of how much outreach could prevent.';
  $('models').innerHTML=table(['Model','Split','ROC AUC','Avg precision','Brier'],rows.map(x=>
    tr(x.model,x.split,x.roc_auc.toFixed(3),pct(x.average_precision),x.brier.toFixed(4))));
  $('testStory').innerHTML=`<strong>${test.lift_10.toFixed(2)}× lift</strong><span>Reviewing the highest-risk 10% each month would flag ${pct(test.recall_10,1)} of ${test.exits} exits. Of the flagged accounts, ${pct(test.precision_10,1)} actually left. The overall exit rate was ${pct(test.base_rate,1)}.</span>`;
  const buckets=data.calibration.filter(dataSet);
  const max=Math.max(...buckets.flatMap(x=>[x.forecast,x.observed]));
  $('calibration').innerHTML=buckets.map(x=>
    `<div><span>Group ${x.decile}</span><span title="Forecast and observed rates">${meter(x.forecast/max)}${meter(x.observed/max,true)}</span><b>${pct(x.forecast,1)}<br>${pct(x.observed,1)}</b></div>`).join('');
  const list=data.watchlist.filter(x=>dataSet(x)&&included(x)).slice(0,20);
  setRows(list,'review queue in INR');
  $('examples').innerHTML=table(['ID','Channel','Months since signup','MRR','Retry','Active days','Tickets','Exit risk','Expected loss'],
    list.map(x=>tr((pop==='Original'?'':'S-')+x.account_id,x.channel,x.age,inr(x.price_inr),
      x.retry?'Yes':'No',x.active_days??'—',x.tickets??'—',pct(x.probability),inr(x.expected_loss_inr))));
}
