// Swing-pattern win-rate scan on SPY daily, 2003-09 -> today.
// Honest rules: enter NEXT day's open after signal, exit at close. Report win rate,
// expectancy, a random-entry baseline (same horizon), worst loss, and per-regime.
import https from 'https';

const KEY = process.env.POLYGON_API_KEY;
const url = `https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;

function get(u){return new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)})}

const raw = (await get(url)).results || [];
const bars = raw.map(b=>({t:new Date(b.t),o:b.o,h:b.h,l:b.l,c:b.c,v:b.v}));
const n = bars.length;
console.log(`Bars: ${n}  ${bars[0].t.toISOString().slice(0,10)} -> ${bars[n-1].t.toISOString().slice(0,10)}`);

// --- indicators ---
const C = bars.map(b=>b.c);
function sma(arr,i,p){ if(i<p-1) return NaN; let s=0; for(let k=i-p+1;k<=i;k++) s+=arr[k]; return s/p; }
// Wilder RSI
function rsiSeries(arr,p){
  const out=Array(arr.length).fill(NaN); let ag=0,al=0;
  for(let i=1;i<arr.length;i++){
    const d=arr[i]-arr[i-1]; const g=Math.max(d,0), l=Math.max(-d,0);
    if(i<=p){ ag+=g; al+=l; if(i===p){ag/=p;al/=p; out[i]=100-100/(1+(al===0?100:ag/al));} }
    else { ag=(ag*(p-1)+g)/p; al=(al*(p-1)+l)/p; out[i]=100-100/(1+(al===0?100:ag/al)); }
  }
  return out;
}
const rsi2 = rsiSeries(C,2);
const rsi14 = rsiSeries(C,14);
const sma200 = C.map((_,i)=>sma(C,i,200));
const sma5 = C.map((_,i)=>sma(C,i,5));
const sma50 = C.map((_,i)=>sma(C,i,50));
// consecutive down-close streak ending at i
const downStreak=Array(n).fill(0);
for(let i=1;i<n;i++) downStreak[i]= C[i]<C[i-1] ? downStreak[i-1]+1 : 0;
// 20-day high/low (prior, excludes today)
const hh20=Array(n).fill(NaN), ll20=Array(n).fill(NaN);
for(let i=20;i<n;i++){let hi=-1e9,lo=1e9;for(let k=i-20;k<i;k++){hi=Math.max(hi,bars[k].h);lo=Math.min(lo,bars[k].l);}hh20[i]=hi;ll20[i]=lo;}

function regime(d){const y=d.getUTCFullYear();return y;}

// Trade: signal at bar i (using info up to close i). Enter open i+1, exit per rule. Return pct = (exit-entry)/entry.
function runTrades(signalFn, exitFn){
  const trades=[];
  for(let i=200;i<n-1;i++){
    if(!signalFn(i)) continue;
    const entry=bars[i+1].o; if(!entry) continue;
    const ex=exitFn(i); // returns exit bar index (>= i+1)
    if(ex==null||ex>=n) continue;
    const exit=bars[ex].c;
    const ret=(exit-entry)/entry;
    trades.push({i,entry,exit,ret,hold:ex-(i+1),year:regime(bars[i+1].t)});
  }
  return trades;
}
// exit rules
const holdN = N => i => Math.min(i+N, n-1);        // fixed N trading days after signal (entry is i+1, so hold ~N-1)
const connorsExit = (maxHold=10) => i => { for(let k=i+1;k<Math.min(i+1+maxHold,n);k++){ if(C[k]>sma5[k]) return k; } return Math.min(i+1+maxHold,n-1); };

function stats(trades){
  const w=trades.filter(t=>t.ret>0).length;
  const rets=trades.map(t=>t.ret);
  const avg=rets.reduce((a,b)=>a+b,0)/(rets.length||1);
  const sorted=[...rets].sort((a,b)=>a-b);
  const worst=sorted[0], p5=sorted[Math.floor(0.05*sorted.length)];
  const avgHold=trades.reduce((a,t)=>a+t.hold,0)/(trades.length||1);
  return {n:trades.length, win:(100*w/(trades.length||1)), avg:avg*100, worst:worst*100, p5:p5*100, avgHold:avgHold.toFixed(1)};
}
// random-entry baseline for a given hold rule: every eligible day (above 200sma or not, matched)
function baseline(exitFn, filterFn){
  const trades=[];
  for(let i=200;i<n-1;i++){ if(filterFn && !filterFn(i)) continue; const entry=bars[i+1].o; const ex=exitFn(i); if(ex>=n) continue; trades.push({ret:(bars[ex].c-entry)/entry}); }
  const w=trades.filter(t=>t.ret>0).length; const avg=trades.reduce((a,t)=>a+t.ret,0)/trades.length;
  return {win:100*w/trades.length, avg:avg*100, n:trades.length};
}

const up = i => C[i]>sma200[i];  // above 200-day = uptrend filter

const setups = [
  {name:'RSI(2)<5 in uptrend, exit>SMA5 (Connors)', sig:i=>up(i)&&rsi2[i]<5, exit:connorsExit(10)},
  {name:'RSI(2)<10 in uptrend, exit>SMA5',          sig:i=>up(i)&&rsi2[i]<10, exit:connorsExit(10)},
  {name:'RSI(2)<5 in uptrend, fixed 5-day hold',    sig:i=>up(i)&&rsi2[i]<5, exit:holdN(5)},
  {name:'3 down days in uptrend, exit>SMA5',        sig:i=>up(i)&&downStreak[i]>=3, exit:connorsExit(10)},
  {name:'RSI(14)<30 in uptrend, exit>SMA5',         sig:i=>up(i)&&rsi14[i]<30, exit:connorsExit(10)},
  {name:'Below-SMA50 dip in uptrend, exit>SMA5',    sig:i=>up(i)&&C[i]<sma50[i]&&rsi2[i]<15, exit:connorsExit(10)},
  {name:'20-day breakout, fixed 10-day hold',       sig:i=>bars[i].c>hh20[i]&&up(i), exit:holdN(10)},
];

console.log('\nSetup | trades | win% | avg%/trade | avgHold(d) | worst% | 5%tail% | vs-random win% / avg%');
for(const s of setups){
  const tr=runTrades(s.sig,s.exit);
  const st=stats(tr);
  const bl=baseline(s.exit, up); // random entry, same uptrend filter + same exit horizon
  console.log(`${s.name}\n   n=${st.n}  win=${st.win.toFixed(1)}%  avg=${st.avg.toFixed(3)}%  hold=${st.avgHold}  worst=${st.worst.toFixed(1)}%  p5=${st.p5.toFixed(1)}%   [random: win=${bl.win.toFixed(1)}% avg=${bl.avg.toFixed(3)}%]`);
}

// buy-and-hold reference
const bh=(C[n-1]/C[0]-1)*100, years=(bars[n-1].t-bars[0].t)/(365.25*864e5);
console.log(`\nBuy&Hold SPY total ${bh.toFixed(0)}% over ${years.toFixed(1)}y (adj close, dividends included in adjusted series).`);
