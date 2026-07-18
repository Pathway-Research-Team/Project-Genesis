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
  if(t==='META') ds=ds.filter(d=>d>='2022-07-01'); // drop Meta Materials contamination
  for(let k=1;k<ds.length;k++){ arr[idx[ds[k]]]=Math.log(data[t].m[ds[k]].c/data[t].m[ds[k-1]].c); }
  R[t]=arr;
}
const names=TK.filter(t=>!['SPY','QQQ','IWM'].includes(t));
function corrLag(a,b,lag){ // corr(a[t], b[t+lag])
  let n=0,sa=0,sb=0,saa=0,sbb=0,sab=0;
  for(let i=0;i<a.length;i++){ const j=i+lag; if(j<0||j>=b.length)continue; if(a[i]==null||b[j]==null)continue; n++;sa+=a[i];sb+=b[j];saa+=a[i]*a[i];sbb+=b[j]*b[j];sab+=a[i]*b[j]; }
  if(n<50)return{r:null,n};
  const cov=sab/n-(sa/n)*(sb/n),va=saa/n-(sa/n)**2,vb=sbb/n-(sb/n)**2;
  return{r:cov/Math.sqrt(va*vb),n};
}
// ===== LEAD-LAG: constituent(t) -> QQQ(t+1), honest. Also same-bar (lag0) for contrast =====
console.log('=== LEAD-LAG constituent(t) -> QQQ(t+1) [honest] vs same-bar lag0 ===');
console.log('name   sameBar(l0)  predictNext(l+1)  n');
const ll=[];
for(const t of names){
  const l0=corrLag(R[t],R.QQQ,0).r, l1=corrLag(R[t],R.QQQ,1);
  ll.push({t,l0,l1:l1.r,n:l1.n});
}
ll.sort((a,b)=>Math.abs(b.l1)-Math.abs(a.l1));
for(const x of ll.slice(0,12)) console.log(x.t.padEnd(6),x.l0.toFixed(3).padStart(8),x.l1.toFixed(3).padStart(14),String(x.n).padStart(8));
// reverse: QQQ(t) -> constituent(t+1)
console.log('\n=== REVERSE: QQQ(t) -> constituent(t+1) (does ETF lead the name?) ===');
const rev=[];
for(const t of names){ const r=corrLag(R.QQQ,R[t],1); rev.push({t,r:r.r,n:r.n}); }
rev.sort((a,b)=>b.r-a.r);
for(const x of rev.slice(0,6)) console.log(x.t.padEnd(6),'QQQ->',x.t.padEnd(6),x.r.toFixed(3));
for(const x of rev.slice(-3)) console.log(x.t.padEnd(6),'QQQ->',x.t.padEnd(6),x.r.toFixed(3));

// ===== BETA + up/down asymmetry to QQQ =====
console.log('\n=== BETA to QQQ + UP/DOWN asymmetry (beta on QQQ-up days vs QQQ-down days) ===');
console.log('name   beta   betaUp  betaDn  asym(dn-up)');
function beta(y,x,filter){ let sxy=0,sxx=0,n=0; for(let i=0;i<x.length;i++){ if(x[i]==null||y[i]==null)continue; if(filter&&!filter(x[i]))continue; sxy+=x[i]*y[i];sxx+=x[i]*x[i];n++; } return sxx>0?sxy/sxx:null; }
const betas=[];
for(const t of names){
  const b=beta(R[t],R.QQQ),bu=beta(R[t],R.QQQ,x=>x>0),bd=beta(R[t],R.QQQ,x=>x<0);
  betas.push({t,b,bu,bd,asym:bd-bu});
}
betas.sort((a,b)=>b.asym-a.asym);
for(const x of betas) console.log(x.t.padEnd(6),x.b.toFixed(2).padStart(5),x.bu.toFixed(2).padStart(6),x.bd.toFixed(2).padStart(6),x.asym.toFixed(2).padStart(8));
