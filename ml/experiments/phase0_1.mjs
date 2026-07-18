// PHASE 0 (reconciliation gate) + PHASE 1 (convexity premise) — SPY lower-band mean-reversion.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const R=((await (u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)}))(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`)).results||[]);
const D=R.map(b=>new Date(b.t).toISOString().slice(0,10)),O=R.map(b=>b.o),H=R.map(b=>b.h),Lo=R.map(b=>b.l),C=R.map(b=>b.c);
const n=C.length;
const sma=(a,i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=a[k];return s/p;};
const std=(a,i,p)=>{const m=sma(a,i,p);if(isNaN(m))return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=(a[k]-m)**2;return Math.sqrt(s/p);};
const M20=C.map((_,i)=>sma(C,i,20)),SD20=C.map((_,i)=>std(C,i,20)),M200=C.map((_,i)=>sma(C,i,200)),LB=C.map((_,i)=>M20[i]-2*SD20[i]);
const hi252=C.map((_,i)=>{if(i<252)return NaN;let m=-1e9;for(let k=i-251;k<=i;k++)m=Math.max(m,C[k]);return m;});
const HOLD=20, COST=0.0004;
// events (same as v0.1)
const EV=[]; let i=200;
while(i<n-1){ if(!(C[i]<LB[i]&&C[i-1]>=LB[i-1])){i++;continue;}
  const sig=i,eIdx=sig+1; if(eIdx>=n)break; const entry=O[eIdx],froze=M20[sig];
  let xi=null,xp=null,hit=false,mae=0,mfe=0,mfeDay=0;
  for(let j=eIdx;j<=Math.min(eIdx+HOLD-1,n-1);j++){ mae=Math.min(mae,(Lo[j]-entry)/entry); const f=(H[j]-entry)/entry; if(f>mfe){mfe=f;mfeDay=j-eIdx+1;} if(H[j]>=froze){hit=true;xi=j;xp=froze;break;} }
  if(!hit){xi=Math.min(eIdx+HOLD-1,n-1);xp=C[xi];}
  // extended 90-calendar-day MFE (for tenor timing)
  let mfe90=0,mfe90cd=0; const sigT=Date.parse(D[eIdx]);
  for(let j=eIdx;j<n;j++){ const cd=(Date.parse(D[j])-sigT)/864e5; if(cd>90)break; const f=(H[j]-entry)/entry; if(f>mfe90){mfe90=f;mfe90cd=cd;} }
  const constructive=C[sig]>M200[sig]&&M200[sig]>M200[sig-21];
  const crisis = !isNaN(hi252[sig]) && C[sig] < hi252[sig]*0.85; // >15% below 1yr high
  EV.push({date:D[sig],entry,exit:xp,ret:(xp-entry)/entry-COST,hit,days:xi-eIdx+1,mae:mae*100,mfe:mfe*100,mfeDay,mfe90:mfe90*100,mfe90cd,constructive,crisis,yr:D[sig].slice(0,4)});
  i=xi;
}

// ---------- PHASE 0 ----------
console.log(`=== PHASE 0 — RECONCILIATION (${EV.length} events) ===`);
function breakdown(label,evs){
  const nHit=evs.filter(e=>e.hit).length;
  const pos=evs.filter(e=>e.ret>0), neg=evs.filter(e=>e.ret<0), flat=evs.filter(e=>e.ret===0);
  const mean=a=>a.length?a.reduce((x,e)=>x+e.ret,0)/a.length:0;
  const armean=evs.reduce((x,e)=>x+e.ret,0)/evs.length;
  const med=[...evs].map(e=>e.ret).sort((a,b)=>a-b)[Math.floor(evs.length/2)];
  const avgPos=mean(pos),avgNeg=mean(neg);
  const checksum=(pos.length/evs.length)*avgPos+(neg.length/evs.length)*avgNeg;
  console.log(`\n${label} (n=${evs.length})`);
  console.log(`  1. frozen-target hits: ${nHit} (${(100*nHit/evs.length).toFixed(1)}%)`);
  console.log(`  2. positive terminal:  ${pos.length} (${(100*pos.length/evs.length).toFixed(1)}%)   avgPos ${(avgPos*100).toFixed(3)}%`);
  console.log(`  3. negative terminal:  ${neg.length} (${(100*neg.length/evs.length).toFixed(1)}%)   avgNeg ${(avgNeg*100).toFixed(3)}%`);
  console.log(`  4. flat: ${flat.length}`);
  console.log(`  7. median terminal ${(med*100).toFixed(3)}%   8. arithmetic mean (=expectancy) ${(armean*100).toFixed(3)}%`);
  console.log(`  9-10. CHECKSUM  (nPos/n)*avgPos + (nNeg/n)*avgNeg = ${(checksum*100).toFixed(3)}%   vs mean ${(armean*100).toFixed(3)}%   -> ${Math.abs(checksum-armean)<1e-9?'RECONCILES':'MISMATCH'}`);
  console.log(`     (my v0.1 row wrongly paired target-hit% ${(100*nHit/evs.length).toFixed(0)}% with avgPos/avgNeg — different partitions)`);
}
breakdown('FULL SAMPLE', EV);
breakdown('CONSTRUCTIVE', EV.filter(e=>e.constructive));
breakdown('NON-CONSTRUCTIVE', EV.filter(e=>!e.constructive));

// MFE clarification + distribution
const nc=EV.filter(e=>!e.constructive);
console.log(`\n=== MFE clarification (non-constructive, n=${nc.length}) ===`);
console.log(`  v0.1 "+30.9%" was the AVERAGE per-event 20d-MFE. avg=${(nc.reduce((a,e)=>a+e.mfe,0)/nc.length).toFixed(2)}%  median=${[...nc].map(e=>e.mfe).sort((a,b)=>a-b)[Math.floor(nc.length/2)].toFixed(2)}%  max=${Math.max(...nc.map(e=>e.mfe)).toFixed(2)}%`);
console.log(`  Full non-constructive 20d-MFE distribution (date: MFE%), largest first:`);
for(const e of [...nc].sort((a,b)=>b.mfe-a.mfe)) console.log(`    ${e.date}: MFE ${e.mfe.toFixed(1)}%  (day ${e.mfeDay})  terminal ${(e.ret*100).toFixed(1)}%${e.mfe>60?'  <-- INSPECT (possible bad tick)':''}`);

// ---------- PHASE 1 ----------
console.log(`\n=== PHASE 1 — CONVEXITY PREMISE (non-constructive terminal returns, 20td) ===`);
const rr=nc.map(e=>e.ret).sort((a,b)=>a-b); const N=rr.length;
const m1=rr.reduce((a,b)=>a+b,0)/N, m2=rr.reduce((a,b)=>a+(b-m1)**2,0)/N, m3=rr.reduce((a,b)=>a+(b-m1)**3,0)/N;
const skew=m3/Math.pow(m2,1.5);
const pct=p=>rr[Math.min(N-1,Math.floor(p*N))];
console.log(`  sample skewness ${skew.toFixed(2)}  | mean ${(m1*100).toFixed(2)}% median ${(pct(0.5)*100).toFixed(2)}%`);
console.log(`  pctiles  p10 ${(pct(.1)*100).toFixed(1)}  p25 ${(pct(.25)*100).toFixed(1)}  p75 ${(pct(.75)*100).toFixed(1)}  p90 ${(pct(.9)*100).toFixed(1)}  p95 ${(pct(.95)*100).toFixed(1)}  p99 ${(pct(.99)*100).toFixed(1)}`);
const tot=nc.reduce((a,e)=>a+e.ret,0); const byRet=[...nc].sort((a,b)=>b.ret-a.ret);
for(const k of [1,2,3,5]) console.log(`  top-${k} events contribute ${(100*byRet.slice(0,k).reduce((a,e)=>a+e.ret,0)/tot).toFixed(0)}% of total return  (excl them: mean ${(nc.filter(e=>!byRet.slice(0,k).includes(e)).reduce((a,e)=>a+e.ret,0)/(N-k)*100).toFixed(2)}%)`);
const exY=y=>{const s=nc.filter(e=>e.yr!==y);return `mean ${(s.reduce((a,e)=>a+e.ret,0)/s.length*100).toFixed(2)}% (n=${s.length})`;};
console.log(`  excluding 2009: ${exY('2009')}   excluding 2020: ${exY('2020')}`);
const cr=nc.filter(e=>e.crisis),ncr=nc.filter(e=>!e.crisis);
console.log(`  CRISIS (>15% below 1yr high): mean ${(cr.reduce((a,e)=>a+e.ret,0)/cr.length*100).toFixed(2)}% (n=${cr.length}) | NON-CRISIS: mean ${(ncr.reduce((a,e)=>a+e.ret,0)/ncr.length*100).toFixed(2)}% (n=${ncr.length})`);
console.log(`\n  Recovery/MFE timing (does the rebound arrive before a short option would expire?):`);
console.log(`   time-to-target (hits): median ${[...nc.filter(e=>e.hit)].map(e=>e.days).sort((a,b)=>a-b)[Math.floor(nc.filter(e=>e.hit).length/2)]||'-'}td`);
console.log(`   time signal->20d-MFE: median ${[...nc].map(e=>e.mfeDay).sort((a,b)=>a-b)[Math.floor(N/2)]}td`);
for(const cd of [10,20,30,45,60,90]){ const got=nc.filter(e=>e.mfe90cd<=cd).length; console.log(`   90d-window MFE realized within ${cd} cal-days: ${got}/${N} events (${(100*got/N).toFixed(0)}%)`); }
console.log(`\nPHASE-1 PUSHBACK: 'realized convexity EXCEEDS priced convexity' is NOT testable here (needs option IV) -> that is strictly Phase 2. Phase 1 can only confirm/deny underlying upside skew + rebound timing vs plausible tenor.`);
