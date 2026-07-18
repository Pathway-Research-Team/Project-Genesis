// Demonstrate the bracket-geometry illusion: same entry (RSI2<10 in uptrend),
// but exit on a small PROFIT TARGET (tight) with a wide/no stop -> win rate inflates
// toward 80-90% while expectancy does NOT improve (the few losers gap big).
import https from 'https';
const KEY = process.env.POLYGON_API_KEY;
const url=`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const bars=((await get(url)).results||[]).map(b=>({t:new Date(b.t),o:b.o,h:b.h,l:b.l,c:b.c}));
const n=bars.length,C=bars.map(b=>b.c);
function rsi(arr,p){const o=Array(arr.length).fill(NaN);let ag=0,al=0;for(let i=1;i<arr.length;i++){const d=arr[i]-arr[i-1],g=Math.max(d,0),l=Math.max(-d,0);if(i<=p){ag+=g;al+=l;if(i===p){ag/=p;al/=p;o[i]=100-100/(1+(al===0?100:ag/al));}}else{ag=(ag*(p-1)+g)/p;al=(al*(p-1)+l)/p;o[i]=100-100/(1+(al===0?100:ag/al));}}return o;}
const rsi2=rsi(C,2);const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const sma200=C.map((_,i)=>sma(i,200));

function bracket(target, stop, maxHold){ // target/stop as fractions; stop=null => no stop
  const tr=[];
  for(let i=200;i<n-1;i++){
    if(!(C[i]>sma200[i]&&rsi2[i]<10)) continue;
    const entry=bars[i+1].o; if(!entry) continue;
    let ret=null;
    for(let k=i+1;k<Math.min(i+1+maxHold,n);k++){
      const tp=entry*(1+target), sl=stop!=null?entry*(1-stop):null;
      if(sl!=null && bars[k].l<=sl){ ret=-stop; break; }      // stop hit (assume filled at stop)
      if(bars[k].h>=tp){ ret=target; break; }                 // target hit
      if(k===Math.min(i+1+maxHold,n)-1){ ret=(bars[k].c-entry)/entry; }
    }
    if(ret!=null) tr.push(ret);
  }
  const w=tr.filter(r=>r>0).length; const avg=tr.reduce((a,b)=>a+b,0)/tr.length;
  const worst=Math.min(...tr);
  return {n:tr.length, win:100*w/tr.length, avg:avg*100, worst:worst*100};
}
console.log('Same entry (RSI2<10, uptrend). Exit = profit target / stop / 15-day timeout.\n');
console.log('target  stop     n    win%    avg%/trade   worst%');
for(const [t,s] of [[0.004,null],[0.004,0.05],[0.003,null],[0.002,null],[0.006,0.03],[0.01,0.02]]){
  const r=bracket(t,s,15);
  console.log(`${(t*100).toFixed(1)}%   ${s==null?'none ':(s*100).toFixed(0)+'%  '}  ${String(r.n).padStart(4)}  ${r.win.toFixed(1).padStart(5)}%   ${r.avg.toFixed(3).padStart(7)}%   ${r.worst.toFixed(1)}%`);
}
