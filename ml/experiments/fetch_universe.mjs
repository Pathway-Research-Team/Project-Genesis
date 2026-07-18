import https from 'https';
import fs from 'fs';
const KEY=process.env.POLYGON_API_KEY || (fs.readFileSync('c:/Users/thoma/Project-Genesis/.env','utf8').match(/^POLYGON_API_KEY="?([^"\n]+)"?/m)||[])[1];
const UNIV=['AAPL','MSFT','NVDA','AMZN','META','GOOGL','AVGO','TSLA','LLY','JPM','V','XOM','UNH','MA','JNJ','PG','HD','COST','ORCL','NFLX','AMD','PEP','ADBE','CRM','WMT','SPY','QQQ','IWM'];
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const data={};
for(const t of UNIV){
  const u=`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2015-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
  let r; try{ r=await get(u);}catch(e){ console.error('fail',t,e.message); continue; }
  const res=r.results||[]; const m={};
  for(const b of res){ const d=new Date(b.t).toISOString().slice(0,10); m[d]={o:b.o,h:b.h,l:b.l,c:b.c,v:b.v}; }
  data[t]={m,count:res.length};
  console.error(t,res.length);
  await sleep(100);
}
fs.writeFileSync('C:/Users/thoma/AppData/Local/Temp/universe_daily.json',JSON.stringify(data));
console.error('SAVED',Object.keys(data).length,'tickers');
