import fs from 'fs';
const data=JSON.parse(fs.readFileSync('C:/Users/thoma/AppData/Local/Temp/universe_daily.json','utf8'));
const TK=Object.keys(data);
// common date axis = union, but returns need consecutive closes per ticker
const allDates=new Set();
for(const t of TK) for(const d of Object.keys(data[t].m)) allDates.add(d);
const dates=[...allDates].sort();
const idx=Object.fromEntries(dates.map((d,i)=>[d,i]));
// close-to-close log returns aligned to date axis (null if gap)
const R={}; // ticker -> array of daily returns indexed by date position i (return from i-1 close to i close)
for(const t of TK){
  const arr=Array(dates.length).fill(null);
  const ds=Object.keys(data[t].m).sort();
  for(let k=1;k<ds.length;k++){
    const c0=data[t].m[ds[k-1]].c, c1=data[t].m[ds[k]].c;
    arr[idx[ds[k]]]=Math.log(c1/c0);
  }
  R[t]=arr;
}
// helper: pairwise corr over overlapping non-null
function corr(a,b){
  let n=0,sa=0,sb=0,saa=0,sbb=0,sab=0;
  for(let i=0;i<a.length;i++){ if(a[i]==null||b[i]==null)continue; n++; sa+=a[i];sb+=b[i];saa+=a[i]*a[i];sbb+=b[i]*b[i];sab+=a[i]*b[i]; }
  if(n<30)return {r:null,n};
  const cov=sab/n-(sa/n)*(sb/n), va=saa/n-(sa/n)**2, vb=sbb/n-(sb/n)**2;
  return {r:cov/Math.sqrt(va*vb),n};
}
// 1. Full correlation matrix (print corr to SPY, QQQ, IWM for each name)
console.log('=== CORR OF EACH NAME TO ETFs (full 2015-2026 overlap) ===');
console.log('name    rSPY   rQQQ   rIWM   n');
const names=TK.filter(t=>!['SPY','QQQ','IWM'].includes(t));
const rows=[];
for(const t of names){
  const rs=corr(R[t],R.SPY).r, rq=corr(R[t],R.QQQ).r, ri=corr(R[t],R.IWM).r;
  rows.push({t,rs,rq,ri});
}
rows.sort((a,b)=>b.rq-a.rq);
for(const x of rows) console.log(x.t.padEnd(7),x.rs.toFixed(3),' ',x.rq.toFixed(3),' ',x.ri.toFixed(3));
// ETF cross corr
console.log('\nETF cross-corr: SPY-QQQ',corr(R.SPY,R.QQQ).r.toFixed(3),'SPY-IWM',corr(R.SPY,R.IWM).r.toFixed(3),'QQQ-IWM',corr(R.QQQ,R.IWM).r.toFixed(3));

// 2. Clustering via avg pairwise corr among mega-tech vs others (simple)
const tech=['AAPL','MSFT','NVDA','AMZN','META','GOOGL','AVGO','TSLA','ORCL','NFLX','AMD','ADBE','CRM'];
const nontech=['LLY','JPM','V','XOM','UNH','MA','JNJ','PG','HD','COST','PEP','WMT'];
function avgPair(list){let s=0,n=0;for(let i=0;i<list.length;i++)for(let j=i+1;j<list.length;j++){const c=corr(R[list[i]],R[list[j]]).r;if(c!=null){s+=c;n++;}}return s/n;}
function crossPair(a,b){let s=0,n=0;for(const x of a)for(const y of b){const c=corr(R[x],R[y]).r;if(c!=null){s+=c;n++;}}return s/n;}
console.log('\n=== CLUSTER avg pairwise corr ===');
console.log('within TECH:',avgPair(tech).toFixed(3),' within NONTECH:',avgPair(nontech).toFixed(3),' cross TECH-NONTECH:',crossPair(tech,nontech).toFixed(3));

// 3. Rolling avg pairwise correlation (dispersion regime) - 63d window across all 25 names
console.log('\n=== ROLLING 63d AVG PAIRWISE CORR (all names) — spikes vs drops ===');
const win=63;
const series=[];
for(let e=win;e<dates.length;e+=5){
  const s=e-win;
  let sum=0,cnt=0;
  for(let i=0;i<names.length;i++)for(let j=i+1;j<names.length;j++){
    const a=R[names[i]].slice(s,e),b=R[names[j]].slice(s,e);
    const c=corr(a,b).r; if(c!=null){sum+=c;cnt++;}
  }
  series.push({date:dates[e-1],ac:sum/cnt});
}
// report extremes
const sorted=[...series].sort((a,b)=>b.ac-a.ac);
console.log('HIGHEST avg-corr (correlation spikes / everything moves together):');
for(const x of sorted.slice(0,6)) console.log('  ',x.date,x.ac.toFixed(3));
console.log('LOWEST avg-corr (dispersion / decorrelation):');
for(const x of sorted.slice(-6)) console.log('  ',x.date,x.ac.toFixed(3));
const mean=series.reduce((a,x)=>a+x.ac,0)/series.length;
console.log('mean rolling avg-corr:',mean.toFixed(3));
fs.writeFileSync('C:/Users/thoma/AppData/Local/Temp/rollcorr.json',JSON.stringify(series));
