// TRUSTWORTHY small test: SPY-only, ITM/ATM/OTM on identical trend-following trades.
// Hard-throttled (14s/call) to respect the options rate limit. Every trade printed for audit.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const iso=t=>new Date(t).toISOString().slice(0,10); const dnum=d=>Date.parse(d); const addDays=(d,n)=>iso(dnum(d)+n*864e5);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
// serialized throttle
let last=0; async function get(u){ const wait=14000-(Date.now()-last); if(wait>0)await sleep(wait); last=Date.now();
  for(let a=0;a<6;a++){ const r=await new Promise((res,rej)=>{https.get(u,x=>{let s='';x.on('data',d=>s+=d);x.on('end',()=>res(s))}).on('error',rej)}); let j; try{j=JSON.parse(r)}catch(e){j={}}
    if(j&&j.status==='ERROR'||/exceeded/i.test(JSON.stringify(j))){ await sleep(15000); last=Date.now(); continue; } return j; } return {}; }
const SPREAD={ITM:0.02,ATM:0.03,OTM:0.06}, MULT={ITM:0.93,ATM:1.0,OTM:1.07};

console.log('Loading SPY daily...');
const sr=await get(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2023-06-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`);
const b=(sr.results||[]).map(x=>({d:iso(x.t),c:x.c})); const C=b.map(x=>x.c);
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
b.forEach((x,i)=>x.s200=sma(i,200));
const near=(ks,x)=>ks.reduce((a,s)=>Math.abs(s-x)<Math.abs(a-x)?s:a,ks[0]);
const optTk=(exp,type,k)=>`O:SPY${exp.slice(2).replace(/-/g,'')}${type==='call'?'C':'P'}${String(Math.round(k*1000)).padStart(8,'0')}`;
const pxNear=(m,d,dir)=>{ for(let k=0;k<=6;k++){const dd=addDays(d,dir*k); if(m[dd]!=null)return m[dd];} return null; };

const trades={ITM:[],ATM:[],OTM:[]};
let i=0;
while(i<b.length-1){
  const day=b[i];
  if(day.d<'2024-07-15'||isNaN(day.s200)||i%21!==0){ i++; continue; }
  const type=day.c>day.s200?'call':'put';
  // exit day from underlying: cross 200d against pos, or ~21DTE, or expiry
  const er=await get(`https://api.polygon.io/v3/reference/options/contracts?underlying_ticker=SPY&contract_type=${type}&as_of=${day.d}&expiration_date.gte=${addDays(day.d,80)}&expiration_date.lte=${addDays(day.d,140)}&limit=1000&apiKey=${KEY}`);
  const exps={}; for(const c of (er.results||[]))exps[c.expiration_date]=(exps[c.expiration_date]||0)+1;
  const el=Object.keys(exps); if(!el.length){ i++; continue; }
  const tgt=dnum(addDays(day.d,105)); const exp=el.sort((a,z)=>Math.abs(dnum(a)-tgt)-Math.abs(dnum(z)-tgt))[0];
  let j=i+1; while(j<b.length){ const dj=b[j]; const broke=type==='call'?dj.c<dj.s200:dj.c>dj.s200; const dte=(dnum(exp)-dnum(dj.d))/864e5; if(broke||dte<=21||dj.d>=exp)break; j++; }
  const exitDay=b[Math.min(j,b.length-1)].d;
  const kr=await get(`https://api.polygon.io/v3/reference/options/contracts?underlying_ticker=SPY&contract_type=${type}&expiration_date=${exp}&as_of=${day.d}&limit=1000&apiKey=${KEY}`);
  const ks=(kr.results||[]).map(c=>c.strike_price).sort((a,z)=>a-z); if(!ks.length){ i=Math.max(j,i+1); continue; }
  const line=[`${day.d}->${exitDay} ${type} exp${exp}`];
  for(const mon of ['ITM','ATM','OTM']){
    const k=near(ks, day.c*MULT[mon]); const m=await get(`https://api.polygon.io/v2/aggs/ticker/${optTk(exp,type,k)}/range/1/day/${day.d}/${addDays(exp,2)}?adjusted=true&sort=asc&limit=500&apiKey=${KEY}`);
    const bar={}; for(const x of (m.results||[]))bar[iso(x.t)]=x.c;
    const pe=pxNear(bar,day.d,1), px=pxNear(bar,exitDay,-1);
    if(pe!=null&&px!=null&&pe>0.05){ const ret=(px*(1-SPREAD[mon]/2))/(pe*(1+SPREAD[mon]/2))-1; trades[mon].push(ret); line.push(`${mon} k${k} $${pe.toFixed(2)}->$${px.toFixed(2)} ${(ret*100).toFixed(0)}%`); }
    else line.push(`${mon} k${k} n/a`);
  }
  console.log('  '+line.join(' | '));
  i=Math.max(j,i+1);
}
console.log('\n=== SUMMARY (SPY trend-following, real option prices, net modeled spread) ===');
console.log('mon  trades  win%   avg%   median%   best%   worst%   -100%rate');
for(const mon of ['ITM','ATM','OTM']){ const r=trades[mon].map(x=>x*100).sort((a,z)=>a-z); if(!r.length){console.log(mon,'none');continue;}
  const win=100*r.filter(x=>x>0).length/r.length, avg=r.reduce((a,z)=>a+z,0)/r.length, med=r[Math.floor(r.length/2)];
  console.log(`${mon} ${String(r.length).padStart(6)} ${win.toFixed(0).padStart(5)}% ${avg.toFixed(0).padStart(6)} ${med.toFixed(0).padStart(8)} ${r[r.length-1].toFixed(0).padStart(7)} ${r[0].toFixed(0).padStart(7)} ${(100*r.filter(x=>x<=-90).length/r.length).toFixed(0).padStart(9)}%`); }
const spyRet=((C[C.length-1]/b.find(x=>x.d>='2024-07-15').c-1)*100).toFixed(0);
console.log(`\nSPY buy&hold same window: +${spyRet}%. Small sample — directional read, not certification.`);
