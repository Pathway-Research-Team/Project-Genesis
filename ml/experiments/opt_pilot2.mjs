// PILOT v2 (robust): trend-following via bought options, ITM/ATM/OTM priced on IDENTICAL entries.
// Signal & exit are underlying-based (same for all 3 moneyness) -> clean apples-to-apples.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const UNIV=['SPY','QQQ','IWM','XLK','XLF','XLE','XLV','AAPL','MSFT','META','GOOGL','AMZN','TSLA'];
const iso=t=>new Date(t).toISOString().slice(0,10);
const dnum=d=>Date.parse(d); const addDays=(d,n)=>iso(dnum(d)+n*864e5);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function get(u){ for(let a=0;a<5;a++){ try{ const r=await new Promise((res,rej)=>{https.get(u,x=>{let s='';x.on('data',d=>s+=d);x.on('end',()=>res(s))}).on('error',rej)}); const j=JSON.parse(r); if(j.status==='ERROR'&&/exceeded|limit/i.test(j.error||'')){await sleep(800);continue;} return j; }catch(e){ await sleep(500);} } return {}; }
const SPREAD={ITM:0.02,ATM:0.03,OTM:0.06};
const MULT={call:{ITM:0.93,ATM:1.0,OTM:1.07}, put:{ITM:1.07,ATM:1.0,OTM:0.93}};

// underlyings + SMA
const U={};
for(const t of UNIV){ const r=await get(`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2023-06-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`);
  const b=(r.results||[]).map(x=>({d:iso(x.t),c:x.c})); const C=b.map(x=>x.c);
  const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
  b.forEach((x,i)=>{x.s200=sma(i,200)}); U[t]=b; }
console.log('Underlyings loaded.');

const expCache=new Map(), strkCache=new Map(), barCache=new Map();
async function expiries(u,type,asof){ const key=`${u}|${type}|${asof.slice(0,7)}`; if(expCache.has(key))return expCache.get(key);
  const r=await get(`https://api.polygon.io/v3/reference/options/contracts?underlying_ticker=${u}&contract_type=${type}&as_of=${asof}&expiration_date.gte=${addDays(asof,80)}&expiration_date.lte=${addDays(asof,140)}&limit=1000&apiKey=${KEY}`);
  const e={}; for(const c of (r.results||[])) e[c.expiration_date]=(e[c.expiration_date]||0)+1;
  const list=Object.entries(e).sort((a,b)=>b[1]-a[1]).map(x=>x[0]); expCache.set(key,list); return list; }
async function strikes(u,type,asof,exp){ const key=`${u}|${type}|${exp}`; if(strkCache.has(key))return strkCache.get(key);
  const r=await get(`https://api.polygon.io/v3/reference/options/contracts?underlying_ticker=${u}&contract_type=${type}&expiration_date=${exp}&as_of=${asof}&limit=1000&apiKey=${KEY}`);
  const ks=(r.results||[]).map(c=>c.strike_price).sort((a,b)=>a-b); strkCache.set(key,ks); return ks; }
const optTk=(u,exp,type,k)=>`O:${u}${exp.slice(2).replace(/-/g,'')}${type==='call'?'C':'P'}${String(Math.round(k*1000)).padStart(8,'0')}`;
async function bars(tk,d0,d1){ if(barCache.has(tk))return barCache.get(tk); const r=await get(`https://api.polygon.io/v2/aggs/ticker/${tk}/range/1/day/${d0}/${d1}?adjusted=true&sort=asc&limit=500&apiKey=${KEY}`); const m={}; for(const x of (r.results||[]))m[iso(x.t)]=x.c; barCache.set(tk,m); return m; }
const near=(ks,x)=>ks.reduce((b,s)=>Math.abs(s-x)<Math.abs(b-x)?s:b,ks[0]);
const priceNear=(m,d,fwd=4)=>{ for(let k=0;k<=fwd;k++){const dd=addDays(d,k); if(m[dd]!=null)return[m[dd],dd];} return[null,null]; };

const MON=['ITM','ATM','OTM'];
const trades={ITM:[],ATM:[],OTM:[]};
let attempts=0, ok=0;
for(const u of UNIV){
  const b=U[u]; let i=0;
  while(i<b.length-1){
    const day=b[i];
    if(day.d<'2024-07-01'||isNaN(day.s200)||i%21!==0){ i++; continue; }
    const type=day.c>day.s200?'call':'put';
    // determine exit day from UNDERLYING (same for all moneyness)
    const exps=await expiries(u,type,day.d); if(!exps.length){ i++; continue; }
    const tgt=dnum(addDays(day.d,105)); const exp=exps.sort((a,b)=>Math.abs(dnum(a)-tgt)-Math.abs(dnum(b)-tgt))[0];
    let j=i+1;
    while(j<b.length){ const dj=b[j]; const broke=type==='call'?dj.c<dj.s200:dj.c>dj.s200; const dte=(dnum(exp)-dnum(dj.d))/864e5; if(broke||dte<=21||dj.d>=exp) break; j++; }
    const exitDay=b[Math.min(j,b.length-1)].d;
    // price 3 moneyness on [day.d, exitDay]
    const ks=await strikes(u,type,day.d,exp); attempts++;
    if(ks.length){ let any=false;
      for(const mon of MON){ const k=near(ks, day.c*MULT[type][mon]); const m=await bars(optTk(u,exp,type,k), day.d, addDays(exp,2));
        const [pe,de]=priceNear(m,day.d), [px]=priceNear(m,exitDay,-4)||[null];
        // exit: nearest bar on/just-before exitDay
        let exitPx=null; for(let kk=0;kk<=6;kk++){const dd=addDays(exitDay,-kk); if(m[dd]!=null){exitPx=m[dd];break;}}
        if(pe!=null&&exitPx!=null&&pe>0.05){ const ret=(exitPx*(1-SPREAD[mon]/2))/(pe*(1+SPREAD[mon]/2))-1; trades[mon].push({u,type,entryD:day.d,exitD:exitDay,ret}); any=true; } }
      if(any)ok++;
    }
    i=Math.max(j,i+1);
  }
  console.error(`  ${u} done (attempts ${attempts}, ok ${ok})`);
}
function stats(tr){ if(!tr.length)return null; const r=tr.map(t=>t.ret*100).sort((a,b)=>a-b);
  const win=100*r.filter(x=>x>0).length/r.length, avg=r.reduce((a,b)=>a+b,0)/r.length, med=r[Math.floor(r.length/2)];
  // equal-$ compounding across the pooled trade sequence (by exit date)
  const seq=[...tr].sort((a,b)=>dnum(a.exitD)-dnum(b.exitD)); let eq=1,peak=1,mdd=0;
  for(const t of seq){ eq*=(1+t.ret/ ( // scale: each trade sized 1/7 of book (up to 7 concurrent)
     7)); peak=Math.max(peak,eq); mdd=Math.min(mdd,eq/peak-1);}
  return {n:r.length,win,avg,med,best:r[r.length-1],worst:r[0], zeros:100*r.filter(x=>x<=-90).length/r.length, eqx:eq, mdd:mdd*100};
}
console.log('\nTrend-following via bought options — ITM/ATM/OTM on identical entries. 2024-07..2026-07. Real prices.');
console.log('mon   trades  win%  avg%  med%   best%   worst%  -100%rate   book×(1/7-sized)  bookMaxDD%');
for(const mon of MON){ const s=stats(trades[mon]); if(!s){console.log(mon,'no trades');continue;}
  console.log(`${mon}  ${String(s.n).padStart(6)} ${s.win.toFixed(0).padStart(4)}% ${s.avg.toFixed(0).padStart(5)} ${s.med.toFixed(0).padStart(5)} ${s.best.toFixed(0).padStart(7)} ${s.worst.toFixed(0).padStart(7)} ${s.zeros.toFixed(0).padStart(8)}%  ${s.eqx.toFixed(2).padStart(10)}      ${s.mdd.toFixed(0).padStart(6)}`); }
const spyRet=((U.SPY[U.SPY.length-1].c/U.SPY.find(x=>x.d>='2024-07-01').c-1)*100).toFixed(0);
console.log(`\nBenchmark SPY buy&hold same window: +${spyRet}%. Trades share identical entry/exit signal; only moneyness differs.`);
console.log('Caveats: ~2yr mostly-bull (few put trades); modeled spreads ITM2/ATM3/OTM6%; book× assumes 1/7 sizing; pilot, not certification.');
