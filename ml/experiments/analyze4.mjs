import fs from 'fs';
const data=JSON.parse(fs.readFileSync('C:/Users/thoma/AppData/Local/Temp/universe_daily.json','utf8'));
const TK=Object.keys(data);
const allDates=new Set();
for(const t of TK) for(const d of Object.keys(data[t].m)) allDates.add(d);
const dates=[...allDates].sort();
const idx=Object.fromEntries(dates.map((d,i)=>[d,i]));
const R={}, CLOSE={};
for(const t of TK){
  const arr=Array(dates.length).fill(null), cl=Array(dates.length).fill(null);
  let ds=Object.keys(data[t].m).sort();
  if(t==='META') ds=ds.filter(d=>d>='2022-07-01');
  for(let k=0;k<ds.length;k++){ cl[idx[ds[k]]]=data[t].m[ds[k]].c; if(k>0) arr[idx[ds[k]]]=Math.log(data[t].m[ds[k]].c/data[t].m[ds[k-1]].c); }
  R[t]=arr; CLOSE[t]=cl;
}
const names=TK.filter(t=>!['SPY','QQQ','IWM'].includes(t));
function pearson(xs,ys){const n=xs.length,mx=xs.reduce((a,b)=>a+b)/n,my=ys.reduce((a,b)=>a+b)/n;let c=0,vx=0,vy=0;for(let i=0;i<n;i++){c+=(xs[i]-mx)*(ys[i]-my);vx+=(xs[i]-mx)**2;vy+=(ys[i]-my)**2;}return c/Math.sqrt(vx*vy);}

// ===== BREADTH: point-in-time fraction of names above own 50d SMA =====
function sma(t,i,N){ let s=0,n=0; for(let k=i-N+1;k<=i;k++){ if(CLOSE[t][k]!=null){s+=CLOSE[t][k];n++;} } return n>=N*0.8?s/n:null; }
const rec=[];
for(let e=60;e<dates.length-21;e++){
  // breadth: fraction above 50d SMA (point-in-time, uses close through e)
  let above=0,tot=0;
  for(const t of names){ const s=sma(t,e,50), c=CLOSE[t][e]; if(s!=null&&c!=null){tot++; if(c>s)above++;} }
  if(tot<20)continue;
  const breadth=above/tot;
  // equal-weight return today vs QQQ today (divergence)
  let ewr=0,ewn=0; for(const t of names){ if(R[t][e]!=null){ewr+=R[t][e];ewn++;} }
  ewr/=ewn;
  const qqqr=R.QQQ[e];
  const diverg=qqqr-ewr; // >0: cap-weight (mega) outperformed equal-weight today
  // forward QQQ 21d return, forward worst day, next-day return
  const fwd=[];for(let k=1;k<=21;k++){const r=R.QQQ[e+k];if(r!=null)fwd.push(r);}
  if(fwd.length<15)continue;
  const fret=fwd.reduce((a,b)=>a+b,0)*100;
  const worst=Math.min(...fwd)*100;
  const nxt=(R.QQQ[e+1]!=null)?R.QQQ[e+1]*100:null;
  rec.push({date:dates[e],breadth,diverg:diverg*100,fret,worst,nxt});
}
console.log('samples:',rec.length);
console.log('\n=== BREADTH (frac above 50d SMA, point-in-time) -> QQQ forward ===');
console.log('corr(breadth, fwd21dRet):',pearson(rec.map(r=>r.breadth),rec.map(r=>r.fret)).toFixed(3));
console.log('corr(breadth, fwdWorstDay):',pearson(rec.map(r=>r.breadth),rec.map(r=>r.worst)).toFixed(3));
// quintiles by breadth
const sb=[...rec].sort((a,b)=>a.breadth-b.breadth); const q=Math.floor(sb.length/5);
console.log('quintile  avgBreadth  fwd21dRet%  fwdWorst%  n');
for(let k=0;k<5;k++){const g=sb.slice(k*q,(k+1)*q);const av=f=>g.reduce((a,x)=>a+x[f],0)/g.length;console.log(`Q${k+1}`.padEnd(9),av('breadth').toFixed(2).padStart(8),av('fret').toFixed(2).padStart(11),av('worst').toFixed(2).padStart(10),String(g.length).padStart(5));}

// ===== NARROW LEADERSHIP: rolling 21d sum of (QQQ - EW) divergence, point-in-time -> forward =====
console.log('\n=== NARROW-LEADERSHIP (21d cum divergence: mega-cap minus equal-weight) -> QQQ forward ===');
// build cumulative divergence rolling
const rec2=rec.map((r,i)=>r); // has diverg
// compute rolling 21d sum of diverg aligned by index in rec (consecutive)
const withCum=[];
for(let i=21;i<rec.length;i++){ let s=0; for(let k=i-21;k<i;k++)s+=rec[k].diverg; withCum.push({...rec[i],cumDiv:s}); }
console.log('corr(21dCumDivergence, fwd21dRet):',pearson(withCum.map(r=>r.cumDiv),withCum.map(r=>r.fret)).toFixed(3),'(neg=narrow leadership precedes weakness)');
const sd=[...withCum].sort((a,b)=>a.cumDiv-b.cumDiv);const q2=Math.floor(sd.length/5);
console.log('quintile  avgCumDiv%  fwd21dRet%  fwdWorst%  n');
for(let k=0;k<5;k++){const g=sd.slice(k*q2,(k+1)*q2);const av=f=>g.reduce((a,x)=>a+x[f],0)/g.length;const lab=k===0?"Q1broad":k===4?"Q5narrow":("Q"+(k+1));console.log(lab.padEnd(9),av("cumDiv").toFixed(2).padStart(7),av("fret").toFixed(2).padStart(11),av("worst").toFixed(2).padStart(10),String(g.length).padStart(5));}
