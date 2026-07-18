// Your instinct, tested: does a trend-EXIT overlay avoid the big drawdown?
// Hold SPY when close>200d SMA (signal at close t -> position t+1); else cash. Compare to buy&hold.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const url=`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const bars=((await get(url)).results||[]).map(b=>({t:new Date(b.t),c:b.c}));
const n=bars.length,C=bars.map(b=>b.c);
const yrs=(bars[n-1].t-bars[0].t)/(365.25*864e5);
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const s200=C.map((_,i)=>sma(i,200));
const dret=[]; for(let i=1;i<n;i++) dret.push(C[i]/C[i-1]-1);

function curve(getPos, cashYield){ // getPos(i)->1 hold or 0 cash for day i's return (decided at close i-1)
  let eq=1,peak=1,mdd=0; const rs=[]; let switches=0,prevPos=0,inMkt=0;
  const cashDaily=Math.pow(1+cashYield,1/252)-1;
  for(let i=1;i<n;i++){
    const pos=getPos(i-1); // position for day i decided using info through close i-1
    if(pos!==prevPos){switches++;prevPos=pos;}
    const r= pos? dret[i-1] : cashDaily;
    rs.push(r); eq*=(1+r); peak=Math.max(peak,eq); mdd=Math.min(mdd,eq/peak-1); if(pos)inMkt++;
  }
  const m=rs.reduce((a,b)=>a+b,0)/rs.length, sd=Math.sqrt(rs.reduce((a,b)=>a+(b-m)**2,0)/rs.length);
  return {cagr:(Math.pow(eq,1/yrs)-1)*100, sharpe:m/sd*Math.sqrt(252), mdd:mdd*100, switches, tim:100*inMkt/rs.length, eq};
}
// max drawdown within a date window for a given curve's daily positions
function crisisDD(getPos,y0,y1,cashYield){
  let eq=1,peak=1,mdd=0; const cashDaily=Math.pow(1+cashYield,1/252)-1;
  for(let i=1;i<n;i++){const yr=bars[i].t.getUTCFullYear(); if(yr<y0||yr>y1)continue; const pos=getPos(i-1); const r=pos?dret[i-1]:cashDaily; eq*=(1+r);peak=Math.max(peak,eq);mdd=Math.min(mdd,eq/peak-1);}
  return mdd*100;
}
const bh=i=>1;
const trend=i=> (C[i]>s200[i]?1:0);

console.log(`SPY 2003-2026 (${yrs.toFixed(1)}y). Trend overlay = 200-day SMA. Cash parked at 0% and 4% T-bill.\n`);
for(const [cy,lbl] of [[0,'cash 0%'],[0.04,'cash 4%']]){
  const B=curve(bh,cy), T=curve(trend,cy);
  console.log(`--- ${lbl} ---`);
  console.log(`Buy&Hold      CAGR ${B.cagr.toFixed(1)}%  Sharpe ${B.sharpe.toFixed(2)}  maxDD ${B.mdd.toFixed(0)}%  timeIn 100%`);
  console.log(`Trend-overlay CAGR ${T.cagr.toFixed(1)}%  Sharpe ${T.sharpe.toFixed(2)}  maxDD ${T.mdd.toFixed(0)}%  timeIn ${T.tim.toFixed(0)}%  switches ${T.switches}`);
}
console.log('\nDrawdown during each crisis (Buy&Hold vs Trend, cash 4%):');
for(const [y0,y1,nm] of [[2007,2009,'GFC 07-09'],[2020,2020,'COVID 2020'],[2022,2022,'Bear 2022']]){
  console.log(`  ${nm}: B&H ${crisisDD(bh,y0,y1,0.04).toFixed(0)}%   Trend ${crisisDD(trend,y0,y1,0.04).toFixed(0)}%`);
}
