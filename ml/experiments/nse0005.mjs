// NSE-0005 — SPY 200-day regime as a POSITION-SIZING GOVERNOR (not alpha).
// Frozen event population (lower-band mean-reversion). Daily MTM. Policies A-E + uniform-50.
// Equal-risk normalization + seeded block-bootstrap CIs + anchored walk-forward + cross-asset.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const get=t=>new Promise((res,rej)=>{https.get(`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const mul=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};
const HOLD=20, COST=0.0004, TARGETV=0.20;

async function load(t){ const R=(await get(t)).results||[]; return {D:R.map(b=>new Date(b.t).toISOString().slice(0,10)),O:R.map(b=>b.o),H:R.map(b=>b.h),Lo:R.map(b=>b.l),C:R.map(b=>b.c)}; }
const sma=(a,i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=a[k];return s/p;};
const std=(a,i,p)=>{const m=sma(a,i,p);if(isNaN(m))return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=(a[k]-m)**2;return Math.sqrt(s/p);};

function events(A){ const {O,H,Lo,C,D}=A; const nn=C.length;
  const M20=C.map((_,i)=>sma(C,i,20)),SD=C.map((_,i)=>std(C,i,20)),M200=C.map((_,i)=>sma(C,i,200)),LB=M20.map((m,i)=>m-2*SD[i]);
  const ret=C.map((c,i)=>i?c/C[i-1]-1:0); const vol20=ret.map((_,i)=>std(ret,i,20)*Math.sqrt(252));
  const ev=[]; let i=200;
  while(i<nn-1){ if(!(C[i]<LB[i]&&C[i-1]>=LB[i-1])){i++;continue;}
    const sig=i,eI=sig+1,entry=O[eI],fr=M20[sig]; let xi=null,xp=null,hit=false;
    for(let j=eI;j<=Math.min(eI+HOLD-1,nn-1);j++){ if(H[j]>=fr){hit=true;xi=j;xp=fr;break;} }
    if(!hit){xi=Math.min(eI+HOLD-1,nn-1);xp=C[xi];}
    const constructive=C[sig]>M200[sig]&&M200[sig]>M200[sig-21];
    ev.push({sig,eI,xi,entry,exit:xp,hit,constructive,vol:vol20[sig],date:D[sig],yr:+D[sig].slice(0,4),tradeRet:(xp-entry)/entry-COST});
    i=xi;
  }
  return {ev, nn, ret};
}

// data-integrity checks
function integrity(A){ const {O,H,Lo,C,D}=A; const nn=C.length; const flags=[];
  const tr=C.map((_,i)=>i?Math.max(H[i]-Lo[i],Math.abs(H[i]-C[i-1]),Math.abs(Lo[i]-C[i-1])):0);
  const atr=tr.map((_,i)=>sma(tr,i,20));
  let ohlcBad=0,gap=0,atrAnom=0;
  for(let i=1;i<nn;i++){
    if(H[i]<Math.max(O[i],C[i],Lo[i])-1e-6||Lo[i]>Math.min(O[i],C[i],H[i])+1e-6){ohlcBad++;}
    if(Math.abs(C[i]/C[i-1]-1)>0.20)gap++;
    if(atr[i]>0&&(H[i]-Lo[i])/atr[i]>10){atrAnom++;flags.push(`${D[i]} range/ATR=${((H[i]-Lo[i])/atr[i]).toFixed(0)} (high ${H[i].toFixed(0)})`);}
  }
  return {ohlcBad,gap,atrAnom,flags};
}

// build daily MTM return series for a sizing policy
function daily(A, ev, sizeFn){ const {O,C}=A; const nn=C.length; const r=Array(nn).fill(0);
  for(const e of ev){ const s=sizeFn(e); if(s===0)continue;
    for(let t=e.eI;t<=e.xi;t++){ const prev=(t===e.eI)?O[e.eI]:C[t-1]; const px=(t===e.xi)?e.exit:C[t]; r[t]=s*(px/prev-1); }
    r[e.eI]-=s*COST;
  }
  return r;
}
function metrics(r){ const nn=r.length; let eq=1,pk=1,mdd=0,uw=0; const dd=[]; for(const x of r){eq*=(1+x);pk=Math.max(pk,eq);const d=eq/pk-1;dd.push(d);mdd=Math.min(mdd,d);if(d<0)uw++;}
  const m=r.reduce((a,b)=>a+b,0)/nn, sd=Math.sqrt(r.reduce((a,b)=>a+(b-m)**2,0)/nn);
  const dn=Math.sqrt(r.filter(x=>x<0).reduce((a,b)=>a+b*b,0)/nn);
  const ann=Math.pow(eq,252/nn)-1, vol=sd*Math.sqrt(252);
  const sorted=[...r].sort((a,b)=>a-b), es=sorted.slice(0,Math.max(1,Math.round(0.05*nn))).reduce((a,b)=>a+b,0)/Math.max(1,Math.round(0.05*nn));
  const ulcer=Math.sqrt(dd.reduce((a,b)=>a+(b*100)**2,0)/nn);
  return {ann,vol,sharpe:sd?m/sd*Math.sqrt(252):0,sortino:dn?m/dn*Math.sqrt(252):0,mdd:mdd*100,calmar:mdd?ann/Math.abs(mdd):0,es5:es*100,ulcer,uw:100*uw/nn,eqFinal:eq};
}
const ceq=(mm,g)=>mm.ann-0.5*g*mm.vol*mm.vol;

const SPY=await load('SPY'); const {ev:EV}=events(SPY);
const constr=e=>e.constructive;
const volSize=e=> Math.max(0.25, Math.min(2.0, TARGETV/(e.vol||TARGETV)));
const POL={ A:e=>1, B:e=>constr(e)?1:0, C:e=>constr(e)?1:0.5, D:e=>volSize(e), E:e=>volSize(e)*(constr(e)?1:0.5), U50:e=>0.5 };

console.log(`=== NSE-0005 — SPY 200d regime position-sizing governor ===`);
console.log(`Frozen population: ${EV.length} lower-band events, ${EV.filter(constr).length} constructive / ${EV.filter(e=>!constr(e)).length} non-constructive. Cash@0%. Cost ${COST*1e4}bps. targetVol ${TARGETV}.`);

// --- Phase 0 integrity appendix ---
const ig=integrity(SPY);
console.log(`\n--- DATA-INTEGRITY APPENDIX ---`);
console.log(`  OHLC-consistency violations: ${ig.ohlcBad} | >20% adjacent-bar gaps: ${ig.gap} | ATR-range anomalies(>10x): ${ig.atrAnom}`);
console.log(`  Quarantined (ATR-anomaly): ${ig.flags.join(' ; ')||'none'}`);
console.log(`  NOTE: NSE-0005 sizing uses CLOSE-based returns + trailing vol only -> DQI-0001 (2004-08-05 bad HIGH) does NOT affect this study. Path-metric quarantine recorded.`);

// --- main metrics (unscaled) ---
console.log(`\n--- CORE METRICS (unscaled) ---`);
console.log('pol  annRet%  vol%  Sharpe Sortino Calmar  maxDD%  ES5%   Ulcer  util%  CEQ(g3)%');
const M={}; for(const k of Object.keys(POL)){ const r=daily(SPY,EV,POL[k]); M[k]={r,m:metrics(r)}; const m=M[k].m;
  const util=100*EV.reduce((a,e)=>a+POL[k](e)*(e.xi-e.eI+1),0)/SPY.C.length;
  console.log(`${k.padEnd(4)} ${(m.ann*100).toFixed(1).padStart(6)} ${m.vol.toFixed(1).padStart(5)} ${m.sharpe.toFixed(2).padStart(6)} ${m.sortino.toFixed(2).padStart(7)} ${m.calmar.toFixed(2).padStart(6)} ${m.mdd.toFixed(1).padStart(7)} ${m.es5.toFixed(2).padStart(6)} ${m.ulcer.toFixed(2).padStart(6)} ${util.toFixed(1).padStart(5)} ${(ceq(m,3)*100).toFixed(1).padStart(7)}`);
}
console.log(`  (Leverage-invariant Sharpe/Sortino/Calmar are the equal-risk view: U50 must ~equal A; a governor with real info must beat A here.)`);

// --- equal-vol normalization: return & maxDD at A's vol ---
console.log(`\n--- EQUAL-VOL NORMALIZED to A (vol=${M.A.m.vol.toFixed(1)}%) — return/maxDD at equal risk ---`);
console.log('pol  annRet%@equalVol  maxDD%@equalVol');
for(const k of Object.keys(POL)){ const k2=M.A.m.vol/M[k].m.vol; const rs=M[k].r.map(x=>x*k2); const mm=metrics(rs);
  console.log(`${k.padEnd(4)} ${(mm.ann*100).toFixed(2).padStart(12)} ${mm.mdd.toFixed(1).padStart(15)}`); }

// --- bootstrap CIs (seeded block) for pre-registered differences ---
function bootDiff(rX,rY,fn,reps=1000,L=15,seed=12345){ const rng=mul(seed); const nn=rX.length; const out=[];
  for(let it=0;it<reps;it++){ const ix=[]; while(ix.length<nn){ const st=Math.floor(rng()*(nn-L)); for(let k=0;k<L&&ix.length<nn;k++)ix.push(st+k);}
    const a=ix.map(j=>rX[j]),b=ix.map(j=>rY[j]); out.push(fn(metrics(a))-fn(metrics(b))); }
  out.sort((x,y)=>x-y); return {lo:out[Math.floor(.025*reps)],hi:out[Math.floor(.975*reps)],med:out[Math.floor(.5*reps)]}; }
console.log(`\n--- INCREMENTAL-INFO TESTS (ΔSharpe, seeded block-bootstrap 95% CI; seed 12345, L=15, 1000 reps; Bonferroni k=5 -> use 99% for sig) ---`);
const tests=[['C - A (regime partial vs baseline)','C','A'],['C - U50 (regime-specific vs blanket 50%)','C','U50'],['D - A (vol-sizing alone)','D','A'],['E - D (does 200d add beyond vol?)','E','D'],['C - B (partial vs binary exclusion)','C','B']];
for(const [lbl,x,y] of tests){ const ci=bootDiff(M[x].r,M[y].r,m=>m.sharpe); console.log(`  ${lbl.padEnd(42)} ΔSharpe ${ci.med.toFixed(3)}  95%CI [${ci.lo.toFixed(3)}, ${ci.hi.toFixed(3)}]  ${ci.lo>0?'>0':(ci.hi<0?'<0':'spans 0')}`); }

// --- anchored walk-forward by era (Sharpe) ---
console.log(`\n--- ANCHORED WALK-FORWARD (Sharpe by era; gate: stable sign of C-A & E-D) ---`);
const eras=[[2004,2009],[2010,2015],[2016,2020],[2021,2026]];
for(const [y0,y1] of eras){ const sub=EV.filter(e=>e.yr>=y0&&e.yr<=y1);
  const sh=k=>metrics(daily(SPY,sub,POL[k])).sharpe;
  console.log(`  ${y0}-${y1} (n=${sub.length}):  A ${sh('A').toFixed(2)}  C ${sh('C').toFixed(2)}  D ${sh('D').toFixed(2)}  E ${sh('E').toFixed(2)}  | C-A ${(sh('C')-sh('A')).toFixed(2)}  E-D ${(sh('E')-sh('D')).toFixed(2)}`); }

// --- exclude top-N winners/losers (gate #5) ---
console.log(`\n--- EXCLUDE TOP-N (dependency on extremes) — Policy A annRet% ---`);
const byW=[...EV].sort((a,b)=>b.tradeRet-a.tradeRet);
for(const nX of [1,2,3,5]){ const exW=EV.filter(e=>!byW.slice(0,nX).includes(e)), exL=EV.filter(e=>!byW.slice(-nX).includes(e));
  console.log(`  excl ${nX} best: ${(metrics(daily(SPY,exW,POL.A)).ann*100).toFixed(1)}%   excl ${nX} worst: ${(metrics(daily(SPY,exL,POL.A)).ann*100).toFixed(1)}%`); }

// --- cross-asset external validation (untuned) ---
console.log(`\n--- UNTUNED CROSS-ASSET VALIDATION (Sharpe; gate: directional consistency of C-A & E-D) ---`);
for(const t of ['QQQ','IWM','DIA']){ const Ax=await load(t); const {ev}=events(Ax);
  const sh=k=>metrics(daily(Ax,ev,POL[k])).sharpe;
  console.log(`  ${t} (n=${ev.length}, constr ${ev.filter(constr).length}):  A ${sh('A').toFixed(2)}  C ${sh('C').toFixed(2)}  D ${sh('D').toFixed(2)}  E ${sh('E').toFixed(2)}  | C-A ${(sh('C')-sh('A')).toFixed(2)}  E-D ${(sh('E')-sh('D')).toFixed(2)}`); }
console.log(`\nGates: reject as info-governor if C~=A on leverage-invariant metrics (mechanical), or C~=U50, or D>=E, or CIs span 0, or WF/cross-asset signs unstable.`);
