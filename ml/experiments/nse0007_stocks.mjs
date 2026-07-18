// NSE-0007 v0.1 — Failed Auction / Trapped Participant Edge (DAILY bars, multi-day hold).
// Failed upside breakout of a reference level -> SHORT; failed downside -> LONG. Prior-day & prior-week H/L.
// Falsification benchmarks: random, ordinary-close-beyond-level (no breakout), successful breakout (holds).
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const get=t=>new Promise((res,rej)=>{https.get(`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const mul=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};
const COST=0.0004, PEN=0.20, HOR=[1,3,5,10];

async function prep(tk){ const R=(await get(tk)).results||[]; const D=R.map(b=>new Date(b.t).toISOString().slice(0,10)),O=R.map(b=>b.o),H=R.map(b=>b.h),L=R.map(b=>b.l),C=R.map(b=>b.c);
  const n=C.length;
  // ATR14
  const TR=Array(n).fill(0);for(let i=1;i<n;i++)TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1]));
  const ATR=Array(n).fill(NaN);let a=0;for(let i=1;i<n;i++){if(i<=14){a+=TR[i];if(i===14)ATR[i]=a/14;}else ATR[i]=(ATR[i-1]*13+TR[i])/14;}
  // QUARANTINE bad wicks (DQI-0001): clip H/L wick to 3xATR beyond max(O,C)/min(O,C)
  let quar=0; const Hc=H.slice(),Lc=L.slice();
  for(let i=15;i<n;i++){ const hi=Math.max(O[i],C[i]),lo=Math.min(O[i],C[i]);
    if(H[i]-hi>3*ATR[i]){Hc[i]=hi+3*ATR[i];quar++;} if(lo-L[i]>3*ATR[i]){Lc[i]=lo-3*ATR[i];quar++;} }
  // prior-week H/L via ISO week key
  const wk=D.map(d=>{const dt=new Date(d);const day=(dt.getUTCDay()+6)%7;const th=new Date(dt);th.setUTCDate(dt.getUTCDate()-day+3);const y=th.getUTCFullYear();const w1=new Date(Date.UTC(y,0,4));return y*100+(1+Math.round(((th-w1)/864e5-3+((w1.getUTCDay()+6)%7))/7));});
  const wkH={},wkL={};for(let i=0;i<n;i++){const k=wk[i];wkH[k]=Math.max(wkH[k]??-1e9,Hc[i]);wkL[k]=Math.min(wkL[k]??1e9,Lc[i]);}
  const uniqW=[...new Set(wk)]; const prevWk={};uniqW.forEach((k,ix)=>{if(ix>0)prevWk[k]=uniqW[ix-1];});
  const PWH=wk.map(k=>prevWk[k]!=null?wkH[prevWk[k]]:NaN),PWL=wk.map(k=>prevWk[k]!=null?wkL[prevWk[k]]:NaN);
  return {tk,D,O,H:Hc,L:Lc,C,n,ATR,PDH:Hc.map((_,i)=>i?Hc[i-1]:NaN),PDL:Lc.map((_,i)=>i?Lc[i-1]:NaN),PWH,PWL,quar};
}

// forward return from open[i+1], hold h days, direction +1 long / -1 short; net cost
function fwd(A,i,h,dir){ const e=A.O[i+1]; if(e==null||i+h>=A.n)return null; const x=A.C[i+h]; return dir*(x/e-1)-COST; }

const ASSETS=await Promise.all(["AAPL","MSFT","NVDA","AMZN","GOOGL","META","JPM","V","XOM","UNH","MA","JNJ","PG","HD","COST","ORCL","AMD","NFLX","AVGO","LLY","TSLA","WMT","CRM","ADBE"].map(prep));
console.log(`=== NSE-0007 v0.1 — Failed Auction / Trapped Participant (daily) ===`);
console.log(`Quarantined bad wicks: ${ASSETS.map(a=>a.tk+':'+a.quar).join(' ')}  | penetration ${PEN} ATR, cost ${COST*1e4}bps, entry next open.`);

// collect events + control populations
const LEVELS=[['PDH','PDL','prior-day'],['PWH','PWL','prior-week']];
function stats(rets){ if(!rets.length)return null; const w=rets.filter(x=>x>0).length; const m=rets.reduce((a,b)=>a+b,0)/rets.length;
  const W=rets.filter(x=>x>0),Lz=rets.filter(x=>x<=0); const aw=W.length?W.reduce((a,b)=>a+b,0)/W.length:0,al=Lz.length?Lz.reduce((a,b)=>a+b,0)/Lz.length:0;
  const so=[...rets].sort((a,b)=>a-b);const es=so.slice(0,Math.max(1,Math.round(.05*rets.length))).reduce((a,b)=>a+b,0)/Math.max(1,Math.round(.05*rets.length));
  const gp=W.reduce((a,b)=>a+b,0),gl=-Lz.reduce((a,b)=>a+b,0);
  return {n:rets.length,win:100*w/rets.length,exp:m*100,aw:aw*100,al:al*100,payoff:al?Math.abs(aw/al):0,pf:gl>0?gp/gl:0,es:es*100}; }

for(const [Hlv,Llv,nm] of LEVELS){
  console.log(`\n--- Reference: ${nm} High/Low ---`);
  for(const h of HOR){
    const failShort=[],failLong=[],ordShort=[],ordLong=[],succShort=[],succLong=[],rnd=[];
    for(const A of ASSETS){ const rng=mul(4242);
      for(let i=20;i<A.n-11;i++){ const ref=A[Hlv][i],refL=A[Llv][i],atr=A.ATR[i]; if(isNaN(ref)||isNaN(atr))continue;
        const mid=(A.H[i]+A.L[i])/2;
        // failed upside breakout of high -> short
        if(A.H[i]>ref+PEN*atr && A.C[i]<ref && A.C[i]<mid){ const r=fwd(A,i,h,-1); if(r!=null)failShort.push(r); }
        // failed downside breakdown of low -> long
        else if(A.L[i]<refL-PEN*atr && A.C[i]>refL && A.C[i]>mid){ const r=fwd(A,i,h,1); if(r!=null)failLong.push(r); }
        // control: ordinary close below high level WITHOUT a breakout (high never exceeded ref)
        if(A.H[i]<=ref && A.C[i]<ref && A.C[i-1]>=ref){ const r=fwd(A,i,h,-1); if(r!=null)ordShort.push(r); }
        if(A.L[i]>=refL && A.C[i]>refL && A.C[i-1]<=refL){ const r=fwd(A,i,h,1); if(r!=null)ordLong.push(r); }
        // control: successful breakout that HOLDS (high penetrates AND closes above) -> continuation (short-side comparison uses -1? we measure its FWD as long-continuation)
        if(A.H[i]>ref+PEN*atr && A.C[i]>ref){ const r=fwd(A,i,h,1); if(r!=null)succLong.push(r); }
        // random
        if(rng()<0.02){ const r=fwd(A,i,h,rng()<0.5?1:-1); if(r!=null)rnd.push(r); }
      }
    }
    const fS=stats(failShort),fL=stats(failLong),oS=stats(ordShort),oL=stats(ordLong),sc=stats(succLong),rd=stats(rnd);
    const fmt=s=>s?`exp ${s.exp.toFixed(3)}% win ${s.win.toFixed(0)}% n${s.n} pf${s.pf.toFixed(2)}`:'-';
    console.log(` h=${h}d  FAILED-UP→SHORT: ${fmt(fS)}`);
    console.log(`        FAILED-DN→LONG:  ${fmt(fL)}`);
    console.log(`        [ctrl] ord-close-below→short: ${fmt(oS)} | ord-close-above→long: ${fmt(oL)}`);
    console.log(`        [ctrl] successful-breakout→long(continuation): ${fmt(sc)} | random: ${fmt(rd)}`);
    if(fS&&oS) console.log(`        >> failed-short EDGE vs ordinary-short: ${(fS.exp-oS.exp).toFixed(3)}pp | vs random: ${(fS.exp-(rd?rd.exp:0)).toFixed(3)}pp`);
    if(fL&&oL) console.log(`        >> failed-long  EDGE vs ordinary-long:  ${(fL.exp-oL.exp).toFixed(3)}pp | vs random: ${(fL.exp-(rd?rd.exp:0)).toFixed(3)}pp`);
  }
}
console.log(`\nRECONCILE: intraday 5m/15m version was KILLED (killed/2026-06-17_failed-breakout-reversal.md; shorts worse-than-random). This is the DAILY multi-day-hold variant. Gate: failed-breakout must beat BOTH ordinary close-beyond-level AND random, net cost, in BOTH directions, across assets.`);
