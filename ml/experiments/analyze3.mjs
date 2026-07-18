import fs from 'fs';
const data=JSON.parse(fs.readFileSync('C:/Users/thoma/AppData/Local/Temp/universe_daily.json','utf8'));
const TK=Object.keys(data);
const allDates=new Set();
for(const t of TK) for(const d of Object.keys(data[t].m)) allDates.add(d);
const dates=[...allDates].sort();
const idx=Object.fromEntries(dates.map((d,i)=>[d,i]));
const R={};
for(const t of TK){
  const arr=Array(dates.length).fill(null);
  let ds=Object.keys(data[t].m).sort();
  if(t==='META') ds=ds.filter(d=>d>='2022-07-01');
  for(let k=1;k<ds.length;k++){ arr[idx[ds[k]]]=Math.log(data[t].m[ds[k]].c/data[t].m[ds[k-1]].c); }
  R[t]=arr;
}
const names=TK.filter(t=>!['SPY','QQQ','IWM'].includes(t));
// rolling 21d avg pairwise corr, computed at each day t using data through t (point-in-time)
const W=21;
function avgCorrAt(e){ // window [e-W, e)
  const s=e-W; let sum=0,cnt=0;
  for(let i=0;i<names.length;i++)for(let j=i+1;j<names.length;j++){
    const a=R[names[i]],b=R[names[j]];
    let n=0,sa=0,sb=0,saa=0,sbb=0,sab=0;
    for(let k=s;k<e;k++){ if(a[k]==null||b[k]==null)continue; n++;sa+=a[k];sb+=b[k];saa+=a[k]*a[k];sbb+=b[k]*b[k];sab+=a[k]*b[k]; }
    if(n<15)continue;
    const cov=sab/n-(sa/n)*(sb/n),va=saa/n-(sa/n)**2,vb=sbb/n-(sb/n)**2;
    if(va>0&&vb>0){sum+=cov/Math.sqrt(va*vb);cnt++;}
  }
  return cnt>0?sum/cnt:null;
}
// build point-in-time C_t and forward metrics on QQQ
const rec=[];
for(let e=W+1;e<dates.length-21;e++){
  const C=avgCorrAt(e); if(C==null)continue;
  // forward 21d realized vol of QQQ (days e..e+20), annualized
  const fwd=[]; for(let k=0;k<21;k++){ const r=R.QQQ[e+k]; if(r!=null)fwd.push(r); }
  if(fwd.length<15)continue;
  const m=fwd.reduce((a,b)=>a+b,0)/fwd.length;
  const vol=Math.sqrt(fwd.reduce((a,b)=>a+(b-m)**2,0)/fwd.length)*Math.sqrt(252)*100;
  const worst=Math.min(...fwd)*100; // worst single day fwd
  const fret=fwd.reduce((a,b)=>a+b,0)*100; // forward 21d return
  // trailing 21d realized vol (to test if C adds beyond just current vol)
  const trl=[];for(let k=e-21;k<e;k++){const r=R.QQQ[k];if(r!=null)trl.push(r);}
  const tm=trl.reduce((a,b)=>a+b,0)/trl.length;
  const tvol=Math.sqrt(trl.reduce((a,b)=>a+(b-tm)**2,0)/trl.length)*Math.sqrt(252)*100;
  rec.push({date:dates[e],C,vol,worst,fret,tvol});
}
console.log('point-in-time samples:',rec.length);
function pearson(xs,ys){const n=xs.length,mx=xs.reduce((a,b)=>a+b)/n,my=ys.reduce((a,b)=>a+b)/n;let c=0,vx=0,vy=0;for(let i=0;i<n;i++){c+=(xs[i]-mx)*(ys[i]-my);vx+=(xs[i]-mx)**2;vy+=(ys[i]-my)**2;}return c/Math.sqrt(vx*vy);}
const C=rec.map(r=>r.C);
console.log('\n=== Does point-in-time cross-sectional CORR predict QQQ forward 21d outcomes? ===');
console.log('corr(C, forward-realized-vol):   ',pearson(C,rec.map(r=>r.vol)).toFixed(3));
console.log('corr(C, forward-worst-day):      ',pearson(C,rec.map(r=>r.worst)).toFixed(3),' (neg = high C -> worse crash)');
console.log('corr(C, forward-21d-return):     ',pearson(C,rec.map(r=>r.fret)).toFixed(3));
console.log('corr(trailingVol, forward-vol):  ',pearson(rec.map(r=>r.tvol),rec.map(r=>r.vol)).toFixed(3),' (baseline persistence)');
// Does C add BEYOND trailing vol? partial: regress forward vol on tvol, corr residual with C
function resid(y,x){const n=x.length,mx=x.reduce((a,b)=>a+b)/n,my=y.reduce((a,b)=>a+b)/n;let sxy=0,sxx=0;for(let i=0;i<n;i++){sxy+=(x[i]-mx)*(y[i]-my);sxx+=(x[i]-mx)**2;}const b=sxy/sxx,a=my-b*mx;return y.map((v,i)=>v-(a+b*x[i]));}
const rv=resid(rec.map(r=>r.vol),rec.map(r=>r.tvol));
console.log('partial corr(C, fwd-vol | trailingVol):',pearson(C,rv).toFixed(3),' (does dispersion add beyond current vol?)');
// Quintile table: sort by C, forward outcomes
const sorted=[...rec].sort((a,b)=>a.C-b.C);
const q=Math.floor(sorted.length/5);
console.log('\n=== QUINTILES by point-in-time cross-sectional corr C ===');
console.log('quintile   avgC   fwdVol%  fwdWorstDay%  fwd21dRet%   n');
for(let k=0;k<5;k++){
  const grp=sorted.slice(k*q,(k+1)*q);
  const avg=f=>grp.reduce((a,x)=>a+x[f],0)/grp.length;
  console.log(`Q${k+1}(${k===0?'dispersed':k===4?'correlated':'  '})`.padEnd(16),avg('C').toFixed(2).padStart(5),avg('vol').toFixed(1).padStart(8),avg('worst').toFixed(2).padStart(11),avg('fret').toFixed(2).padStart(11),String(grp.length).padStart(5));
}
