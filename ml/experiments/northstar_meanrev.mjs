// NORTHSTAR edge-validation v0.1 — SPY lower-Bollinger mean-reversion (LONG oversold->mean).
// Event: first close < 20d/2sigma lower band (fresh cross). One per excursion. No new event until
// prior resolves (target hit OR 20 td timeout). Entry = NEXT open. Targets: frozen 20d-SMA vs dynamic.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const R=((await (u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)}))(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`)).results||[]);
const D=R.map(b=>new Date(b.t).toISOString().slice(0,10)), O=R.map(b=>b.o),H=R.map(b=>b.h),Lo=R.map(b=>b.l),C=R.map(b=>b.c);
const n=C.length;
const sma=(a,i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=a[k];return s/p;};
const std=(a,i,p)=>{const m=sma(a,i,p);if(isNaN(m))return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=(a[k]-m)**2;return Math.sqrt(s/p);};
const ret=Array(n).fill(0);for(let i=1;i<n;i++)ret[i]=C[i]/C[i-1]-1;
const M20=C.map((_,i)=>sma(C,i,20)), SD20=C.map((_,i)=>std(C,i,20));
const M50=C.map((_,i)=>sma(C,i,50)), M200=C.map((_,i)=>sma(C,i,200));
const LB=C.map((_,i)=>M20[i]-2*SD20[i]);
const vol5=ret.map((_,i)=>std(ret,i,5)), vol20=ret.map((_,i)=>std(ret,i,20));
const HOLD=20, COST=0.0004; // 4bps round-trip

// ---- event detection + simulation (frozen target, next-open entry, delay d sessions) ----
function scan(delay=0, dynamicTarget=false){
  const ev=[]; let i=200;
  while(i<n-1){
    if(!(C[i]<LB[i] && C[i-1]>=LB[i-1])){ i++; continue; }              // fresh cross below band
    const sig=i, eIdx=sig+1+delay; if(eIdx>=n){break;}
    const entry=O[eIdx], froze=M20[sig];
    let exitIdx=null, exitPx=null, hit=false, mae=0, mfe=0;
    for(let j=eIdx;j<=Math.min(eIdx+HOLD-1,n-1);j++){
      mae=Math.min(mae,(Lo[j]-entry)/entry); mfe=Math.max(mfe,(H[j]-entry)/entry);
      const tgt = dynamicTarget? M20[j] : froze;
      if(H[j]>=tgt){ hit=true; exitIdx=j; exitPx=tgt; break; }
    }
    if(!hit){ exitIdx=Math.min(eIdx+HOLD-1,n-1); exitPx=C[exitIdx]; }
    const r=(exitPx-entry)/entry;
    const constructive = C[sig]>M200[sig] && M200[sig]>M200[sig-21];
    ev.push({sig, date:D[sig], entry, exit:exitPx, exitDate:D[exitIdx], ret:r, hit, days:exitIdx-eIdx+1, mae, mfe, constructive,
      // failure-state vars @ signal close
      distTo200:(C[sig]-M200[sig])/M200[sig], slope200:(M200[sig]-M200[sig-21])/M200[sig-21],
      volExp: vol5[sig]/vol20[sig], slope20:(M20[sig]-M20[sig-21])/M20[sig-21], slope50:(M50[sig]-M50[sig-21])/M50[sig-21] });
    i=exitIdx; // no new event until this one resolves
  }
  return ev;
}
const EV=scan(0,false);

// ---- stats ----
const q=(a,p)=>{const s=[...a].sort((x,y)=>x-y);return s[Math.max(0,Math.floor(p*s.length)-0)]??0;};
function stats(evs, cost=COST){
  if(!evs.length)return null;
  const g=evs.map(e=>e.ret), net=evs.map(e=>e.ret-cost);
  const W=net.filter(x=>x>0), L=net.filter(x=>x<=0);
  const sum=a=>a.reduce((x,y)=>x+y,0), mean=a=>a.length?sum(a)/a.length:0, med=a=>{const s=[...a].sort((x,y)=>x-y);return s.length?s[Math.floor(s.length/2)]:0;};
  const grossProfit=sum(W), grossLoss=-sum(L);
  const es5=mean([...net].sort((x,y)=>x-y).slice(0,Math.max(1,Math.round(0.05*net.length))));
  // equity curve (sequential, 1 unit/trade net)
  let eq=1,pk=1,mdd=0; for(const e of evs){eq*=(1+e.ret-cost);pk=Math.max(pk,eq);mdd=Math.min(mdd,eq/pk-1);}
  return {
    nTot:evs.length, nWin:W.length, nFail:evs.filter(e=>!e.hit).length, hitRate:100*evs.filter(e=>e.hit).length/evs.length,
    avg:mean(net)*100, median:med(net)*100, avgWin:mean(W)*100, avgLoss:mean(L)*100,
    payoff: L.length? (mean(W)/Math.abs(mean(L))) : Infinity, expectancy:mean(net)*100,
    pf: grossLoss>0? grossProfit/grossLoss : Infinity,
    mae:mean(evs.map(e=>e.mae))*100, mfe:mean(evs.map(e=>e.mfe))*100,
    medDays:med(evs.map(e=>e.days)), avgDays:mean(evs.map(e=>e.days)),
    es5:es5*100, maxDD:mdd*100
  };
}
function show(label,evs){ const s=stats(evs); if(!s){console.log(`${label}: no events`);return;}
  console.log(`\n${label}  (n=${s.nTot})`);
  console.log(`  target-hit ${s.hitRate.toFixed(0)}% | success ${s.nTot-s.nFail} / fail ${s.nFail} | expectancy(net) ${s.expectancy.toFixed(3)}% | PF ${s.pf.toFixed(2)}`);
  console.log(`  avg ${s.avg.toFixed(3)}% med ${s.median.toFixed(3)}% | avgWin ${s.avgWin.toFixed(2)}% avgLoss ${s.avgLoss.toFixed(2)}% payoff ${s.payoff.toFixed(2)}`);
  console.log(`  MAE ${s.mae.toFixed(2)}% MFE ${s.mfe.toFixed(2)}% | time-to-exit med ${s.medDays}d avg ${s.avgDays.toFixed(1)}d | ES5% ${s.es5.toFixed(2)}% | seqMaxDD ${s.maxDD.toFixed(1)}%`);
}

console.log(`=== NORTHSTAR v0.1 — SPY lower-2sigma Bollinger mean-reversion, ${D[200]}..${D[n-1]} ===`);
console.log(`Def: first close<20d/2sd lower band (fresh cross); one/excursion; entry NEXT open; target 20d-SMA(frozen); ${HOLD}td timeout; cost ${COST*1e4}bps rt.`);
console.log(`\nIndependent lower-band events: ${EV.length}`);
show('FULL SAMPLE (net)', EV);
show('CONSTRUCTIVE regime (SPY>rising 200d)', EV.filter(e=>e.constructive));
show('NON-CONSTRUCTIVE regime', EV.filter(e=>!e.constructive));

// ---- frozen vs dynamic target: how much of reversion is SMA drifting to meet price ----
const dyn=scan(0,true);
const hitF=100*EV.filter(e=>e.hit).length/EV.length, hitD=100*dyn.filter(e=>e.hit).length/dyn.length;
console.log(`\n--- FROZEN vs DYNAMIC target hit-rate ---`);
console.log(`  frozen  20d-SMA @signal: ${hitF.toFixed(1)}%`);
console.log(`  dynamic 20d-SMA:         ${hitD.toFixed(1)}%   (delta ${(hitD-hitF).toFixed(1)}pp = reversion credited to the SMA falling toward price)`);

// ---- delayed-entry stress (+1 session) ----
const del=scan(1,false); const sd=stats(del);
console.log(`\n--- DELAYED ENTRY (+1 session) stress ---  n=${sd.nTot} hit ${sd.hitRate.toFixed(0)}% expectancy ${sd.expectancy.toFixed(3)}% (vs next-open ${stats(EV).expectancy.toFixed(3)}%)`);

// ---- by year ----
console.log(`\n--- BY CALENDAR YEAR (net expectancy% / n / hit%) ---`);
const byY={}; for(const e of EV){const y=e.date.slice(0,4);(byY[y]=byY[y]||[]).push(e);}
console.log(Object.entries(byY).map(([y,es])=>{const s=stats(es);return `${y}:${s.expectancy.toFixed(2)}%(${s.nTot},${s.hitRate.toFixed(0)}%)`;}).join('  '));

// ---- excl 5 worst ----
const worst5=[...EV].sort((a,b)=>a.ret-b.ret).slice(0,5);
show('EXCLUDING 5 WORST events', EV.filter(e=>!worst5.includes(e)));
console.log('  5 worst:', worst5.map(e=>`${e.date} ${(e.ret*100).toFixed(1)}%`).join(', '));

// ---- BENCHMARKS ----
console.log(`\n=== BENCHMARKS (mean ${HOLD}td forward return, %) ===`);
// 1 unconditional
const fwd=[]; for(let i=200;i<n-HOLD;i++)fwd.push((C[i+HOLD]/C[i]-1));
console.log(`  1. Unconditional ${HOLD}td forward: ${(fwd.reduce((a,b)=>a+b,0)/fwd.length*100).toFixed(3)}%`);
// 2 random dates same horizon (avg of event-count random samples, deterministic: every 7th day)
const rnd=[]; for(let i=200;i<n-HOLD;i+=7)rnd.push(C[i+HOLD]/C[i]-1);
console.log(`  2. Random-date ${HOLD}td (every 7th day, n=${rnd.length}): ${(rnd.reduce((a,b)=>a+b,0)/rnd.length*100).toFixed(3)}%`);
// 3 vol-matched: dates whose vol20 is in the event-vol range, forward 20d
const evVols=EV.map(e=>vol20[e.sig]).sort((a,b)=>a-b); const vlo=evVols[Math.floor(0.1*evVols.length)],vhi=evVols[Math.floor(0.9*evVols.length)];
const vm=[]; for(let i=200;i<n-HOLD;i++)if(vol20[i]>=vlo&&vol20[i]<=vhi)vm.push(C[i+HOLD]/C[i]-1);
console.log(`  3. Vol-matched (vol20 in event 10-90pctile, n=${vm.length}): ${(vm.reduce((a,b)=>a+b,0)/vm.length*100).toFixed(3)}%`);
// 4 200d-regime-alone: forward 20d return when constructive
const reg=[]; for(let i=200;i<n-HOLD;i++)if(C[i]>M200[i]&&M200[i]>M200[i-21])reg.push(C[i+HOLD]/C[i]-1);
console.log(`  4. 200d constructive-regime only (no band, n=${reg.length}): ${(reg.reduce((a,b)=>a+b,0)/reg.length*100).toFixed(3)}%`);
// 5 stationary block bootstrap null: resample daily returns in blocks, regenerate expectancy
function bootNull(iter=300, blk=10){ const rs=ret.slice(1); let ge=0;
  const actual=stats(EV).expectancy/100;
  for(let it=0;it<iter;it++){ const syn=[C[0]]; let idx=0;
    while(syn.length<n){ let st=(it*97+syn.length*13)%(rs.length-blk); for(let k=0;k<blk&&syn.length<n;k++)syn.push(syn[syn.length-1]*(1+rs[st+k])); }
    // recompute bands+events on syn quickly (frozen target, next-open ~ use close proxy for open)
    const m20=syn.map((_,i)=>sma(syn,i,20)),s20=syn.map((_,i)=>std(syn,i,20)),lb=syn.map((_,i)=>m20[i]-2*s20[i]);
    let i2=20,exp=[]; while(i2<syn.length-1){ if(syn[i2]<lb[i2]&&syn[i2-1]>=lb[i2-1]){ const e=syn[i2+1],t=m20[i2];let hit=false,xi=null,xp=null;
      for(let j=i2+1;j<=Math.min(i2+HOLD-1,syn.length-1);j++){if(syn[j]>=t){hit=true;xi=j;xp=t;break;}} if(!hit){xi=Math.min(i2+HOLD-1,syn.length-1);xp=syn[xi];}
      exp.push((xp-e)/e-COST); i2=xi; } else i2++; }
    const me=exp.length?exp.reduce((a,b)=>a+b,0)/exp.length:0; if(me>=actual)ge++;
  }
  return ge/iter;
}
console.log(`  5. Stationary block-bootstrap null (300 paths): p(bootstrap expectancy >= actual) = ${bootNull().toFixed(3)}`);

// ---- FAILURE-STATE model (3 vars) ----
console.log(`\n=== FAILURE-STATE (why do ${EV.filter(e=>!e.hit).length} events fail to revert?) — 3 candidate vars @ signal close ===`);
const succ=EV.filter(e=>e.hit), fail=EV.filter(e=>!e.hit);
const mn=(a,f)=>a.reduce((x,e)=>x+f(e),0)/a.length;
for(const [nm,f] of [['dist-to-200d %',e=>e.distTo200*100],['200d slope %/mo',e=>e.slope200*100],['vol-expansion (5d/20d)',e=>e.volExp],['20d slope %/mo',e=>e.slope20*100]]){
  console.log(`  ${nm.padEnd(24)} success mean ${mn(succ,f).toFixed(3)}  |  FAIL mean ${mn(fail,f).toFixed(3)}`);
}
// compact filter: constructive (above rising 200d) AND vol not expanding (5d/20d < 1.3)
const filt=e=> e.constructive && e.volExp<1.3;
console.log(`\n--- Compact failure filter: take only if (SPY>rising 200d) AND (5d/20d vol < 1.3) ---`);
show('FILTERED events', EV.filter(filt));
show('200d-regime filter ONLY (constructive)', EV.filter(e=>e.constructive));
const base=stats(EV), fl=stats(EV.filter(filt)), rg=stats(EV.filter(e=>e.constructive));
console.log(`\n  expectancy  base ${base.expectancy.toFixed(3)}%  ->  200d-only ${rg.expectancy.toFixed(3)}%  ->  compact ${fl.expectancy.toFixed(3)}%`);
console.log(`  seqMaxDD    base ${base.maxDD.toFixed(1)}%  ->  200d-only ${rg.maxDD.toFixed(1)}%  ->  compact ${fl.maxDD.toFixed(1)}%`);
console.log(`  ES5%        base ${base.es5.toFixed(2)}%  ->  200d-only ${rg.es5.toFixed(2)}%  ->  compact ${fl.es5.toFixed(2)}%`);
console.log(`  fails kept  base ${base.nFail}  ->  200d-only ${rg.nFail}  ->  compact ${fl.nFail}   (of ${fail.length} total fails)`);

// ---- failed events list ----
console.log(`\n=== ALL FAILED lower-band reversions (did NOT reach frozen 20d-SMA within ${HOLD}td) ===`);
console.log('date        entry   exit    ret%    MAE%   days  regime');
for(const e of fail) console.log(`${e.date}  ${e.entry.toFixed(2).padStart(7)} ${e.exit.toFixed(2).padStart(7)} ${(e.ret*100).toFixed(1).padStart(6)} ${(e.mae*100).toFixed(1).padStart(6)} ${String(e.days).padStart(5)}  ${e.constructive?'constructive':'non-constr'}`);
console.log('\nCapital exposure (days in a trade / total): '+(100*EV.reduce((a,e)=>a+e.days,0)/(n-200)).toFixed(1)+'%');
