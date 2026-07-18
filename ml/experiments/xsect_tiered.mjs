// Survivorship-free tiered cross-sectional reversal, full US market via grouped-daily.
// Tier by DOLLAR-VOLUME (the illiquidity axis). Market-neutral within tier. Honest next-open entry.
// Smoking gun we're testing: does the reversal effect GROW as liquidity falls? (micro > small > large)
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const START='2018-01-01', END='2026-07-17';
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>{try{res(JSON.parse(s))}catch(e){rej(e)}})}).on('error',rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));

// 1) trading calendar from SPY
const spy=await get(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/${START}/${END}?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`);
const dates=(spy.results||[]).map(b=>new Date(b.t).toISOString().slice(0,10));
console.log(`Trading days: ${dates.length} (${dates[0]}..${dates[dates.length-1]})`);

// 2) fetch grouped-daily for each date (batched), keep only tradeable small/micro rows to bound memory
const days=new Array(dates.length); // each: Map ticker -> {o,c,dv}
let fetched=0;
async function fetchDay(k){
  const d=dates[k];
  let r; for(let a=0;a<3;a++){ try{ r=await get(`https://api.polygon.io/v2/aggs/grouped/locale/us/market/stocks/${d}?adjusted=true&apiKey=${KEY}`); break;}catch(e){ await sleep(400);} }
  const m=new Map();
  for(const x of (r&&r.results)||[]){ if(!x.c||!x.v||!x.o)continue; const dv=x.c*x.v; if(x.o<2||dv<1e5||dv>3e7)continue; m.set(x.T,{o:x.o,c:x.c,dv}); }
  days[k]=m; fetched++;
}
const BATCH=8;
for(let i=0;i<dates.length;i+=BATCH){ const chunk=[]; for(let j=i;j<Math.min(i+BATCH,dates.length);j++)chunk.push(fetchDay(j)); await Promise.all(chunk); if(i%400===0)console.error(`  fetched ${fetched}/${dates.length}`); }
console.log(`Fetched all. avg tradeable small/micro names/day: ${Math.round(days.reduce((a,m)=>a+(m?m.size:0),0)/days.length)}`);

const TIERS=[
  {name:'micro  $0.1-2M ', lo:1e5, hi:2e6,  cost:0.0040},
  {name:'small  $2-8M   ', lo:2e6, hi:8e6,  cost:0.0025},
  {name:'smid   $8-30M  ', lo:8e6, hi:3e7,  cost:0.0015},
];
function backtest(R,H,tier){
  const per=[]; const yearly={};
  for(let t=Math.max(R, 5); t+H+1<dates.length; t+=H){
    const dT=days[t], dR=days[t-R], dE=days[t+1], dX=days[t+1+H];
    if(!dT||!dR||!dE||!dX)continue;
    const rows=[];
    for(const [tk,v] of dT){ if(v.dv<tier.lo||v.dv>=tier.hi)continue; const pr=dR.get(tk), e=dE.get(tk), x=dX.get(tk); if(!pr||!e||!x)continue; rows.push({tk, s:v.c/pr.c-1, fwd:x.c/e.o-1}); }
    if(rows.length<20)continue;
    rows.sort((a,b)=>a.s-b.s);
    const q=Math.max(3,Math.floor(rows.length/5));
    const L=rows.slice(0,q), S=rows.slice(-q);
    const rl=L.reduce((a,r)=>a+r.fwd,0)/L.length, rs=S.reduce((a,r)=>a+r.fwd,0)/S.length;
    const gross=(rl-rs)/2, net=gross - tier.cost*2;
    per.push({gross,net,rl,rs,names:rows.length});
    const yr=dates[t+1].slice(0,4); yearly[yr]=(yearly[yr]||0)+net;
  }
  if(per.length<10)return null;
  const g=per.map(x=>x.gross), nt=per.map(x=>x.net);
  const mean=a=>a.reduce((x,y)=>x+y,0)/a.length, sd=a=>{const m=mean(a);return Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length)};
  const rpy=252/H;
  return {n:per.length, avgNames:Math.round(mean(per.map(x=>x.names))),
    grossAnn:mean(g)*rpy*100, netAnn:mean(nt)*rpy*100, sharpe:mean(nt)/sd(nt)*Math.sqrt(rpy),
    win:100*nt.filter(x=>x>0).length/nt.length,
    avgL:mean(per.map(x=>x.rl))*100, avgS:mean(per.map(x=>x.rs))*100, yearly};
}
for(const [R,H] of [[5,5],[10,10],[3,5]]){
  console.log(`\n=== Reversal  rank ${R}d / hold ${H}d  (long oversold quintile, short overbought, dollar-neutral) ===`);
  console.log('tier'.padEnd(16),'rebals  names  grossAnn%  netAnn%  Sharpe  win%   avgLong%  avgShort%');
  for(const tier of TIERS){ const r=backtest(R,H,tier); if(!r){console.log(tier.name,' (insufficient)');continue;}
    console.log(tier.name, String(r.n).padStart(5), String(r.avgNames).padStart(6), r.grossAnn.toFixed(1).padStart(9), r.netAnn.toFixed(1).padStart(8), r.sharpe.toFixed(2).padStart(7), r.win.toFixed(0).padStart(5)+'%', r.avgL.toFixed(2).padStart(9), r.avgS.toFixed(2).padStart(10)); }
}
// per-year for micro 5/5
const mv=backtest(5,5,TIERS[0]);
if(mv) console.log(`\nMicro 5/5 per-year net%: `+Object.entries(mv.yearly).map(([y,v])=>`${y}:${(v*100).toFixed(0)}`).join('  '));
console.log('\nCaveats: net uses tier round-trip cost (micro 40bp/side..smid 15bp/side); real micro spreads can exceed this. Short-availability/borrow NOT modeled (many micros hard/impossible to short). Gross-long-only leg = the actually-tradeable retail version.');
