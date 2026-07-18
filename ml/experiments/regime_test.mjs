// Regime-aware trend-following: does detecting CHOP vs TREND tame drawdown / whipsaw?
// SPY 2003-2026 daily. Compare plain 200d trend vs ER-gated / ER-scaled / ADX-gated. Cash@4%.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const url=`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const B=((await get(url)).results||[]).map(b=>({t:new Date(b.t),o:b.o,h:b.h,l:b.l,c:b.c}));
const n=B.length, C=B.map(x=>x.c), H=B.map(x=>x.h), L=B.map(x=>x.l);
const yrs=(B[n-1].t-B[0].t)/(365.25*864e5);
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const s200=C.map((_,i)=>sma(i,200));
// Efficiency Ratio (n=20): |net move| / sum|daily move|
const ER=Array(n).fill(NaN); const win=20;
for(let i=win;i<n;i++){ let vol=0; for(let k=i-win+1;k<=i;k++)vol+=Math.abs(C[k]-C[k-1]); ER[i]= vol? Math.abs(C[i]-C[i-win])/vol : 0; }
// ADX(14)
const TR=Array(n).fill(0),pDM=Array(n).fill(0),mDM=Array(n).fill(0);
for(let i=1;i<n;i++){ TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1]));
  const up=H[i]-H[i-1], dn=L[i-1]-L[i]; pDM[i]=(up>dn&&up>0)?up:0; mDM[i]=(dn>up&&dn>0)?dn:0; }
const p=14; const ATR=Array(n).fill(NaN),pDI=Array(n).fill(NaN),mDI=Array(n).fill(NaN),ADX=Array(n).fill(NaN);
let atr=0,ap=0,am=0;
for(let i=1;i<n;i++){ if(i<=p){atr+=TR[i];ap+=pDM[i];am+=mDM[i]; if(i===p){}} else {atr=atr-atr/p+TR[i];ap=ap-ap/p+pDM[i];am=am-am/p+mDM[i];}
  if(i>=p){ pDI[i]=100*ap/atr; mDI[i]=100*am/atr; } }
const DX=Array(n).fill(NaN); for(let i=p;i<n;i++){ const s=pDI[i]+mDI[i]; DX[i]= s? 100*Math.abs(pDI[i]-mDI[i])/s : 0; }
let adx=0; for(let i=p;i<n;i++){ if(i<2*p){adx+=DX[i]; if(i===2*p-1)ADX[i]=adx/p;} else {ADX[i]=(ADX[i-1]*(p-1)+DX[i])/p;} }

const dret=Array(n).fill(0); for(let i=1;i<n;i++)dret[i]=C[i]/C[i-1]-1;
const cashDaily=Math.pow(1.04,1/252)-1;
function run(posFn){ // posFn(i-1)->exposure[0..1] for day i (decided at close i-1)
  let eq=1,peak=1,mdd=0,inMkt=0,switches=0,prev=-1; const rs=[];
  for(let i=1;i<n;i++){ let e=posFn(i-1); if(isNaN(e))e=0; const lvl=e>0.66?2:e>0.1?1:0; if(lvl!==prev){switches++;prev=lvl;}
    const r=e*dret[i]+(1-e)*cashDaily; rs.push(r); eq*=(1+r);peak=Math.max(peak,eq);mdd=Math.min(mdd,eq/peak-1); inMkt+=e; }
  const m=rs.reduce((a,b)=>a+b,0)/rs.length, sd=Math.sqrt(rs.reduce((a,b)=>a+(b-m)**2,0)/rs.length);
  return {cagr:(Math.pow(eq,1/yrs)-1)*100, sharpe:m/sd*Math.sqrt(252), mdd:mdd*100, exp:100*inMkt/rs.length, switches};
}
const up=i=>C[i]>s200[i];
const strats={
  'Buy&Hold':               i=>1,
  'Trend200 (plain)':       i=>up(i)?1:0,
  'Trend + ER-gate(>0.30)': i=>(up(i)&&ER[i]>0.30)?1:0,
  'Trend + ER-scaled':      i=>up(i)?Math.max(0,Math.min(1,(ER[i]-0.10)/0.30)):0,
  'Trend + ADX-gate(>25)':  i=>(up(i)&&ADX[i]>25)?1:0,
  'Trend + ADX-scaled':     i=>up(i)?Math.max(0,Math.min(1,(ADX[i]-15)/25)):0,
};
console.log(`SPY 2003-2026 (${yrs.toFixed(1)}y). Regime-aware trend-following. Cash@4%. "restraint in chop" = cut exposure when ER/ADX low.\n`);
console.log('strategy'.padEnd(26),'CAGR%  Sharpe  maxDD%  avgExp%  switches');
for(const [nm,f] of Object.entries(strats)){ const r=run(f);
  console.log(nm.padEnd(26), r.cagr.toFixed(1).padStart(5), r.sharpe.toFixed(2).padStart(7), r.mdd.toFixed(0).padStart(7), r.exp.toFixed(0).padStart(7), String(r.switches).padStart(9)); }
console.log('\nRead: does gating/scaling by trend-quality (ER/ADX) raise Sharpe & cut maxDD/whipsaw vs plain Trend200? That is "restraint inside trends".');
