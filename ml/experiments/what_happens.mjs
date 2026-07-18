// What actually happens after 3 consecutive down days (in uptrend)? Forward returns at
// several holds vs the UNCONDITIONAL uptrend baseline. Enter next open, exit close of +h.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const url=`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const bars=((await get(url)).results||[]).map(b=>({t:new Date(b.t),o:b.o,h:b.h,l:b.l,c:b.c}));
const n=bars.length,C=bars.map(b=>b.c);
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const s200=C.map((_,i)=>sma(i,200));
const dn=Array(n).fill(0);for(let i=1;i<n;i++)dn[i]=C[i]<C[i-1]?dn[i-1]+1:0;
const up=i=>C[i]>s200[i];

function fwd(filter,h){ // enter open i+1, exit close i+1+h-1 ; h in trading days held
  const r=[];
  for(let i=200;i<n-h-1;i++){ if(!filter(i)) continue; const e=bars[i+1].o, x=bars[i+h].c; r.push((x-e)/e); }
  const w=r.filter(x=>x>0).length; const m=r.reduce((a,b)=>a+b,0)/r.length;
  const sorted=[...r].sort((a,b)=>a-b); const med=sorted[Math.floor(r.length/2)];
  return {n:r.length,win:100*w/r.length,mean:m*100,med:med*100,worst:sorted[0]*100,best:sorted[r.length-1]*100};
}
const sig=i=>up(i)&&dn[i]>=3;      // 3 down days, uptrend
const base=i=>up(i);               // ANY uptrend day (the drift baseline)

console.log('SPY 2003-2026. Forward return, enter next open, hold H days.\n');
for(const h of [1,2,3,5]){
  const s=fwd(sig,h), b=fwd(base,h);
  console.log(`HOLD ${h}d`);
  console.log(`  after 3-down-days : win ${s.win.toFixed(0)}%  mean ${s.mean.toFixed(3)}%  median ${s.med.toFixed(3)}%  worst ${s.worst.toFixed(1)}%  (n=${s.n})`);
  console.log(`  any uptrend day   : win ${b.win.toFixed(0)}%  mean ${b.mean.toFixed(3)}%  median ${b.med.toFixed(3)}%  worst ${b.worst.toFixed(1)}%  (n=${b.n})`);
  console.log(`  EDGE from the 3-down signal: +${(s.mean-b.mean).toFixed(3)}% mean, +${(s.win-b.win).toFixed(0)} win-pts\n`);
}
// how often is day+1 alone green after 3 down days?
const d1=fwd(sig,1);
console.log(`Next-day-only bounce after 3 down days: ${d1.win.toFixed(0)}% green, mean ${d1.mean.toFixed(3)}%.`);
