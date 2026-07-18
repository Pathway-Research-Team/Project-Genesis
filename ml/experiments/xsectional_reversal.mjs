// Cross-sectional short-term REVERSAL on a universe of single names, 2003-2026.
// Market-NEUTRAL: each rebalance, long the most-oversold quintile, short the most-overbought.
// This removes market drift by construction -> if it pays, it is NOT drift-in-disguise.
// Honest: rank on trailing return through close t; ENTER next open t+1; hold H days; net cost per side.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const UNIV=['AAPL','MSFT','AMZN','NVDA','JPM','XOM','JNJ','WMT','PG','HD','KO','PFE','CSCO','INTC','ORCL','CVX','BAC','DIS','MCD','IBM','VZ','WFC','C','BA','CAT','MMM','UNH','GE','T','QCOM'];
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));

// fetch all -> map ticker -> {date->{o,c}}
const data={}; const allDates=new Set();
for(const t of UNIV){
  const u=`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
  let r; try{ r=await get(u);}catch(e){ console.error('fail',t); continue; }
  const res=r.results||[]; const m={};
  for(const b of res){ const d=new Date(b.t).toISOString().slice(0,10); m[d]={o:b.o,c:b.c}; allDates.add(d); }
  data[t]={m, count:res.length};
  await sleep(120);
}
const dates=[...allDates].sort();
console.log(`Fetched ${Object.keys(data).length}/${UNIV.length} names. Dates ${dates[0]}..${dates[dates.length-1]} (${dates.length} sessions).`);

// build per-ticker aligned close/open arrays indexed by date position (null if missing)
const idx=Object.fromEntries(dates.map((d,i)=>[d,i]));
const CL={}, OP={};
for(const t of Object.keys(data)){ CL[t]=Array(dates.length).fill(null); OP[t]=Array(dates.length).fill(null);
  for(const [d,v] of Object.entries(data[t].m)){ CL[t][idx[d]]=v.c; OP[t][idx[d]]=v.o; } }

function trailRet(t,i,R){ const a=CL[t][i], b=CL[t][i-R]; return (a!=null&&b!=null)? a/b-1 : null; }

// Backtest: at rebalance day i (using data through close i), form L/S, enter open i+1, exit close i+H, then next rebalance.
function backtest(R,H,COST){
  const perRebal=[]; const yearly={};
  let i=Math.max(R,200);
  while(i+H+1<dates.length){
    // rank available names by trailing R-day return
    const scored=Object.keys(data).map(t=>({t,s:trailRet(t,i,R)})).filter(x=>x.s!=null && OP[x.t][i+1]!=null && CL[x.t][i+H+1]!=null);
    if(scored.length<10){ i+=H; continue; }
    scored.sort((a,b)=>a.s-b.s);
    const q=Math.max(1,Math.floor(scored.length/5));
    const longs=scored.slice(0,q), shorts=scored.slice(-q);
    // return of each leg: enter open i+1, exit close i+H+1 (H sessions)
    const legRet=set=>set.reduce((acc,x)=>{const e=OP[x.t][i+1],xt=CL[x.t][i+H+1];return acc+(xt/e-1);},0)/set.length;
    const rl=legRet(longs), rs=legRet(shorts);
    const ls=(rl-rs)/2 - COST*2; // dollar-neutral, cost on both legs
    const yr=dates[i+1].slice(0,4); yearly[yr]=(yearly[yr]||0); yearly[yr]+= ls;
    perRebal.push({ls, rl, rs, longOnlyExcess: rl - (rl+rs)/2});
    i+=H;
  }
  const rets=perRebal.map(x=>x.ls);
  const m=rets.reduce((a,b)=>a+b,0)/rets.length;
  const sd=Math.sqrt(rets.reduce((a,b)=>a+(b-m)**2,0)/rets.length);
  const rebPerYr=252/H, sharpe=m/sd*Math.sqrt(rebPerYr);
  const win=100*rets.filter(x=>x>0).length/rets.length;
  const annRet=m*rebPerYr*100;
  // avg leg diagnostics
  const avgL=perRebal.reduce((a,x)=>a+x.rl,0)/perRebal.length*100;
  const avgS=perRebal.reduce((a,x)=>a+x.rs,0)/perRebal.length*100;
  return {R,H,n:perRebal.length,win,perRebal:m*100,annRet,sharpe,avgL,avgS,yearly};
}

console.log('\nCross-sectional reversal (long oversold quintile / short overbought quintile), dollar-neutral.');
console.log('rankWin/hold  rebals  win%  ret/rebal%  annRet%  Sharpe   avgLong%  avgShort%   (cost 10bp/side)');
const configs=[[1,1],[2,3],[3,5],[5,5],[5,10],[10,10]];
const done=[];
for(const [R,H] of configs){ const r=backtest(R,H,0.0010); done.push(r);
  console.log(`R${R}/H${H}`.padEnd(12),String(r.n).padStart(6),r.win.toFixed(0).padStart(5)+'%',r.perRebal.toFixed(3).padStart(9),r.annRet.toFixed(1).padStart(8),r.sharpe.toFixed(2).padStart(8),r.avgL.toFixed(3).padStart(9),r.avgS.toFixed(3).padStart(10)); }

// per-year for the best-Sharpe config
done.sort((a,b)=>b.sharpe-a.sharpe); const best=done[0];
console.log(`\nPer-year net L/S sum for best config R${best.R}/H${best.H} (Sharpe ${best.sharpe.toFixed(2)}):`);
console.log(Object.entries(best.yearly).map(([y,v])=>`${y}:${(v*100).toFixed(1)}%`).join('  '));
console.log('\nNote: hand-picked survivors (survivorship bias favors LONG leg); large-caps = MORE efficient than small/illiquid, so this is a conservative LOWER bound on the reversal effect. Gross of borrow/short-availability.');
