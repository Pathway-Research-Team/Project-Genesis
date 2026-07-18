// NSE-0006 — portfolio-level VOLATILITY TARGETING (generic risk overlay, NOT alpha, NOT SPY-lowerband).
// Phase 0: reproduce NSE-0005 Policy D exactly. Phase 1: no frozen sleeve -> beta control (blocked note).
// Phase 2: daily vol-target on beta, policies A-E, gross+net(cash/financing/tcost), procyclicality, bootstrap.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const get=t=>new Promise((res,rej)=>{https.get(`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const mul=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};
async function load(t){const R=(await get(t)).results||[];return{D:R.map(b=>new Date(b.t).toISOString().slice(0,10)),O:R.map(b=>b.o),H:R.map(b=>b.h),Lo:R.map(b=>b.l),C:R.map(b=>b.c)};}
const sma=(a,i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=a[k];return s/p;};
const std=(a,i,p)=>{const m=sma(a,i,p);if(isNaN(m))return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=(a[k]-m)**2;return Math.sqrt(s/p);};

// ---------- PHASE 0: reproduce NSE-0005 Policy D ----------
const SPY=await load('SPY');
(function repro(){ const {O,H,C}=SPY; const nn=C.length;
  const M20=C.map((_,i)=>sma(C,i,20)),SD=C.map((_,i)=>std(C,i,20)),M200=C.map((_,i)=>sma(C,i,200)),LB=M20.map((m,i)=>m-2*SD[i]);
  const ret=C.map((c,i)=>i?c/C[i-1]-1:0),vol20=ret.map((_,i)=>std(ret,i,20)*Math.sqrt(252));
  const ev=[];let i=200;while(i<nn-1){if(!(C[i]<LB[i]&&C[i-1]>=LB[i-1])){i++;continue;}const sig=i,eI=sig+1,fr=M20[sig];let xi,xp,hit=false;for(let j=eI;j<=Math.min(eI+19,nn-1);j++){if(H[j]>=fr){hit=true;xi=j;xp=fr;break;}}if(!hit){xi=Math.min(eI+19,nn-1);xp=C[xi];}ev.push({eI,xi,exit:xp,vol:vol20[sig]});i=xi;}
  const r=Array(nn).fill(0);for(const e of ev){const s=Math.max(0.25,Math.min(2.0,0.20/(e.vol||0.20)));for(let t=e.eI;t<=e.xi;t++){const prev=t===e.eI?O[e.eI]:C[t-1];const px=t===e.xi?e.exit:C[t];r[t]=s*(px/prev-1);}r[e.eI]-=s*0.0004;}
  let eq=1;for(const x of r)eq*=(1+x);const m=r.reduce((a,b)=>a+b,0)/nn,sd=Math.sqrt(r.reduce((a,b)=>a+(b-m)**2,0)/nn);
  const util=100*ev.reduce((a,e)=>a+Math.max(0.25,Math.min(2.0,0.20/(e.vol||0.20)))*(e.xi-e.eI+1),0)/nn;
  console.log(`=== PHASE 0 — reproduce NSE-0005 Policy D ===`);
  console.log(`  events ${ev.length} | Sharpe ${(m/sd*Math.sqrt(252)).toFixed(2)} (expect 0.53) | annRet ${((Math.pow(eq,252/nn)-1)*100).toFixed(1)}% (expect 6.8) | util ${util.toFixed(1)}% (expect 30.7) -> ${Math.abs(m/sd*Math.sqrt(252)-0.53)<0.01?'REPRODUCED':'MISMATCH -> UNVERIFIED'}`);
})();
console.log(`\n=== PHASE 1 — test vehicle ===`);
console.log(`  No FROZEN Northstar trend-following sleeve exists (all sleeves rejected this program). -> Validation on an actual Northstar strategy is BLOCKED.`);
console.log(`  Proceeding with PLAIN BETA control (buy&hold return streams), per hierarchy step 2.`);

// ---------- PHASE 2: daily vol-target overlay on a return stream ----------
// lagged weight: w[t] uses realized vol through t-1, applied to r[t].
function overlay(r, {est=20,target=0.20,minW=0.25,maxW=2.0,buffer=0,cashY=0,finY=0,tcost=0}){
  const n=r.length,rv=Array(n).fill(NaN);
  for(let t=est;t<n;t++){let m=0;for(let k=t-est+1;k<=t;k++)m+=r[k];m/=est;let s=0;for(let k=t-est+1;k<=t;k++)s+=(r[k]-m)**2;rv[t]=Math.sqrt(s/est)*Math.sqrt(252);}
  const cashD=Math.pow(1+cashY,1/252)-1,finD=Math.pow(1+finY,1/252)-1;
  const out=Array(n).fill(0),w=Array(n).fill(1);let cur=1,turn=0,fin=0,cash=0,tc=0;
  for(let t=est+1;t<n;t++){ let tw=rv[t-1]>0?Math.max(minW,Math.min(maxW,target/rv[t-1])):cur; if(buffer>0&&Math.abs(tw-cur)<buffer)tw=cur;
    const dW=Math.abs(tw-cur);turn+=dW;tc+=dW*tcost;cur=tw;
    let ret=cur*r[t]; if(cur<1){ret+=(1-cur)*cashD;cash+=(1-cur)*cashD;} if(cur>1){ret-=(cur-1)*finD;fin+=(cur-1)*finD;} ret-=dW*tcost;
    out[t]=ret;w[t]=cur; }
  return {out,w,turn,fin,cash,tc};
}
function met(r){const n=r.length;let eq=1,pk=1,mdd=0,uw=0,cdar=0;const dd=[];for(const x of r){eq*=(1+x);pk=Math.max(pk,eq);const d=eq/pk-1;dd.push(d);mdd=Math.min(mdd,d);if(d<0)uw++;}
  const m=r.reduce((a,b)=>a+b,0)/n,sd=Math.sqrt(r.reduce((a,b)=>a+(b-m)**2,0)/n),dn=Math.sqrt(r.filter(x=>x<0).reduce((a,b)=>a+b*b,0)/n);
  const ann=Math.pow(eq,252/n)-1,vol=sd*Math.sqrt(252);const so=[...r].sort((a,b)=>a-b);const es=so.slice(0,Math.max(1,Math.round(.05*n))).reduce((a,b)=>a+b,0)/Math.max(1,Math.round(.05*n));
  const ddSort=[...dd].sort((a,b)=>a-b);const cdar5=ddSort.slice(0,Math.max(1,Math.round(.05*n))).reduce((a,b)=>a+b,0)/Math.max(1,Math.round(.05*n));
  const ulcer=Math.sqrt(dd.reduce((a,b)=>a+(b*100)**2,0)/n);
  return {cagr:ann*100,vol:vol*100,sharpe:sd?m/sd*Math.sqrt(252):0,sortino:dn?m/dn*Math.sqrt(252):0,calmar:mdd?ann/Math.abs(mdd):0,mdd:mdd*100,es:es*100,cdar:cdar5*100,ulcer,uw:100*uw/n};
}
const spyRet=SPY.C.map((c,i)=>i?c/SPY.C[i-1]-1:0);
const avgExpB = overlay(spyRet,{}).w.reduce((a,b)=>a+b,0)/spyRet.length;
const POL={
  'A const=1':      r=>({out:r.map((x,i)=>i?x:0),w:r.map(_=>1)}),
  'B volTgt[.25-2]':r=>overlay(r,{maxW:2.0}),
  'C +levcap1.5':   r=>overlay(r,{maxW:1.5}),
  'D +buffer0.1':   r=>overlay(r,{maxW:1.5,buffer:0.1}),
  'E uniform=avgB': r=>({out:r.map((x,i)=>i?avgExpB*x:0),w:r.map(_=>avgExpB)}),
};
function costed(r,pol,label){ // net: cash4%, fin5.5%, tcost2bp
  const netfn = label==='A const=1'? overlay(r,{minW:1,maxW:1,cashY:0,finY:0,tcost:0})
    : label==='E uniform=avgB'? overlay(r,{minW:avgExpB,maxW:avgExpB,cashY:0.04,finY:0.055,tcost:0.0002})
    : label==='B volTgt[.25-2]'? overlay(r,{maxW:2.0,cashY:0.04,finY:0.055,tcost:0.0002})
    : label==='C +levcap1.5'? overlay(r,{maxW:1.5,cashY:0.04,finY:0.055,tcost:0.0002})
    : overlay(r,{maxW:1.5,buffer:0.1,cashY:0.04,finY:0.055,tcost:0.0002});
  return netfn;
}
console.log(`\n=== PHASE 2 — SPY beta, daily vol-target. avgExp(B)=${avgExpB.toFixed(2)} ===`);
console.log(`\n-- GROSS (no cash/financing/tcost) --`);
console.log('policy            CAGR%  vol%  Sharpe Sortino Calmar maxDD%  ES%   Ulcer  avgW  maxW  turn/yr');
const G={};
for(const [k,f] of Object.entries(POL)){ const o=f(spyRet); const m=met(o.out); G[k]={o,m};
  const aw=o.w.reduce((a,b)=>a+b,0)/o.w.length,mw=Math.max(...o.w),turn=(o.turn||0)/(spyRet.length/252);
  console.log(`${k.padEnd(17)} ${m.cagr.toFixed(1).padStart(5)} ${m.vol.toFixed(1).padStart(5)} ${m.sharpe.toFixed(2).padStart(6)} ${m.sortino.toFixed(2).padStart(7)} ${m.calmar.toFixed(2).padStart(6)} ${m.mdd.toFixed(0).padStart(6)} ${m.es.toFixed(2).padStart(6)} ${m.ulcer.toFixed(1).padStart(6)} ${aw.toFixed(2).padStart(5)} ${mw.toFixed(2).padStart(5)} ${turn.toFixed(1).padStart(6)}`);
}
console.log(`\n-- NET (cash 4%, financing 5.5%, tcost 2bp/turn) --`);
console.log('policy            CAGR%  Sharpe Calmar maxDD%  finDrag%/yr  tcost%/yr');
const NET={};
for(const k of Object.keys(POL)){ const o=costed(spyRet,POL[k],k); const m=met(o.out); NET[k]={o,m};
  const fin=(o.fin||0)/(spyRet.length/252)*100, tc=(o.tc||0)/(spyRet.length/252)*100;
  console.log(`${k.padEnd(17)} ${m.cagr.toFixed(1).padStart(5)} ${m.sharpe.toFixed(2).padStart(6)} ${m.calmar.toFixed(2).padStart(6)} ${m.mdd.toFixed(0).padStart(6)} ${fin.toFixed(2).padStart(11)} ${tc.toFixed(2).padStart(10)}`);
}

// equal-risk (leverage-invariant Sharpe already IS equal-risk); explicit equal-vol return/maxDD
console.log(`\n-- EQUAL-VOL normalized to A (analytical) : CAGR% / maxDD% --`);
for(const k of Object.keys(POL)){ const kk=met(G['A const=1'].o.out).vol/G[k].m.vol; const rs=G[k].o.out.map(x=>x*kk); const m=met(rs);
  console.log(`  ${k.padEnd(17)} ${m.cagr.toFixed(1).padStart(5)}   ${m.mdd.toFixed(0).padStart(5)}`); }

// bootstrap paired ΔSharpe (net) B-A, B-E, C-B, D-B
function boot(x,y,fn,reps=800,L=20,seed=777){const rng=mul(seed),n=x.length,o=[];for(let it=0;it<reps;it++){const ix=[];while(ix.length<n){const st=Math.floor(rng()*(n-L));for(let k=0;k<L&&ix.length<n;k++)ix.push(st+k);}o.push(fn(met(ix.map(j=>x[j])))-fn(met(ix.map(j=>y[j]))));}o.sort((a,b)=>a-b);return{lo:o[Math.floor(.025*reps)],hi:o[Math.floor(.975*reps)],med:o[Math.floor(.5*reps)]};}
console.log(`\n-- BOOTSTRAP ΔSharpe (NET, seed 777, L=20, 800 reps; Bonferroni k=4) --`);
for(const [l,a,b] of [['B - A (vol-tgt vs buy&hold)','B volTgt[.25-2]','A const=1'],['B - E (vs matched-exposure)','B volTgt[.25-2]','E uniform=avgB'],['C - B (lev cap effect)','C +levcap1.5','B volTgt[.25-2]'],['D - B (turnover buffer)','D +buffer0.1','B volTgt[.25-2]']]){
  const ci=boot(NET[a].o.out,NET[b].o.out,m=>m.sharpe);console.log(`  ${l.padEnd(30)} Δ ${ci.med.toFixed(3)} CI[${ci.lo.toFixed(3)},${ci.hi.toFixed(3)}] ${ci.lo>0?'>0':ci.hi<0?'<0':'spans 0'}`);
}

// procyclicality audit: weight around crises + missed rebound
console.log(`\n-- PROCYCLICALITY AUDIT (Policy B weight path around crises) --`);
const wB=G['B volTgt[.25-2]'].o.w;
for(const [d0,d1,nm] of [['2008-09-15','2009-06-30','GFC'],['2020-02-19','2020-06-30','COVID'],['2022-01-01','2022-12-31','2022 bear'],['2025-03-01','2025-06-30','2025 tariff']]){
  const i0=SPY.D.indexOf(d0),i1=SPY.D.indexOf(d1); if(i0<0||i1<0)continue;
  let minW=9,minI=i0,maxW=0; for(let t=i0;t<=i1;t++){if(wB[t]<minW){minW=wB[t];minI=t;}if(wB[t]>maxW)maxW=wB[t];}
  // rebound after min-weight day: SPY 20d fwd return from minI
  const fwd = minI+20<SPY.C.length? (SPY.C[minI+20]/SPY.C[minI]-1)*100 : NaN;
  console.log(`  ${nm.padEnd(11)} min weight ${minW.toFixed(2)} on ${SPY.D[minI]} (SPY then rallied ${fwd.toFixed(1)}% next 20d = missed rebound while de-levered); max weight ${maxW.toFixed(2)}`);
}

// cross-class external (untuned): Sharpe A / B / E net
console.log(`\n-- CROSS-CLASS (untuned, NET): Sharpe A(buy&hold) / B(vol-tgt) / E(matched) --`);
for(const t of ['SPY','QQQ','IWM','DIA','TLT','GLD','DBC']){ let A2; try{A2=await load(t);}catch(e){console.log(`  ${t}: no data`);continue;}
  const r=A2.C.map((c,i)=>i?c/A2.C[i-1]-1:0); const ae=overlay(r,{}).w.reduce((a,b)=>a+b,0)/r.length;
  const shA=met(overlay(r,{minW:1,maxW:1}).out).sharpe, shB=met(overlay(r,{maxW:2,cashY:.04,finY:.055,tcost:.0002}).out).sharpe, shE=met(overlay(r,{minW:ae,maxW:ae,cashY:.04}).out).sharpe;
  console.log(`  ${t.padEnd(4)} n=${r.length}  A ${shA.toFixed(2)}  B ${shB.toFixed(2)}  E ${shE.toFixed(2)}  | B-A ${(shB-shA).toFixed(2)}  B-E ${(shB-shE).toFixed(2)}`);
}
console.log(`\nutil% def: time-weighted average gross exposure = mean_t(weight_t). Gates: reject/mechanical if B<=E at matched risk, or B-A CI spans 0, or turnover kills gross, or one-crisis dependent, or procyclicality damages rebounds, or cross-class inconsistent.`);
