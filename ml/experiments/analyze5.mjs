import fs from 'fs';
const data=JSON.parse(fs.readFileSync('C:/Users/thoma/AppData/Local/Temp/universe_daily.json','utf8'));
const TK=Object.keys(data);
const allDates=new Set(); for(const t of TK) for(const d of Object.keys(data[t].m)) allDates.add(d);
const dates=[...allDates].sort(); const idx=Object.fromEntries(dates.map((d,i)=>[d,i]));
const R={},CL={},OP={};
for(const t of TK){ const r=Array(dates.length).fill(null),c=Array(dates.length).fill(null),o=Array(dates.length).fill(null);
  let ds=Object.keys(data[t].m).sort(); if(t==='META')ds=ds.filter(d=>d>='2022-07-01');
  for(let k=0;k<ds.length;k++){c[idx[ds[k]]]=data[t].m[ds[k]].c;o[idx[ds[k]]]=data[t].m[ds[k]].o;if(k>0)r[idx[ds[k]]]=Math.log(data[t].m[ds[k]].c/data[t].m[ds[k-1]].c);}
  R[t]=r;CL[t]=c;OP[t]=o; }
const names=TK.filter(t=>!['SPY','QQQ','IWM'].includes(t));
function mean(a){return a.reduce((x,y)=>x+y,0)/a.length;}
function tstat(a){const m=mean(a),sd=Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length);return m/(sd/Math.sqrt(a.length));}

// ===== TEST A: MEGA-CAP GAP SPILLOVER =====
// gap at open t (known 9:30 t). Predict QQQ close t -> close t+1 (honest, next-day).
console.log('=== TEST A: mega-cap open-gap(t) -> QQQ next-day return (close t -> close t+1) ===');
const megas=['AAPL','MSFT','NVDA','AMZN','GOOGL','META'];
// aggregate: max abs gap among megas each day, and signed avg gap
const buckets={bigUp:[],bigDn:[],small:[]};
for(let e=1;e<dates.length-1;e++){
  if(R.QQQ[e+1]==null||CL.QQQ[e]==null)continue;
  // largest-magnitude mega gap today
  let best=null;
  for(const t of megas){ if(OP[t][e]!=null&&CL[t][e-1]!=null){ const g=OP[t][e]/CL[t][e-1]-1; if(best==null||Math.abs(g)>Math.abs(best))best=g; } }
  if(best==null)continue;
  const nxt=R.QQQ[e+1]*100;
  if(best>0.03)buckets.bigUp.push(nxt); else if(best<-0.03)buckets.bigDn.push(nxt); else buckets.small.push(nxt);
}
for(const [k,v] of Object.entries(buckets)) console.log(k.padEnd(8),'n='+String(v.length).padStart(4),'QQQ next-day mean%='+mean(v).toFixed(3).padStart(7),'t='+tstat(v).toFixed(2).padStart(6));
// SAME-DAY contemporaneous (for contrast / leakage awareness): gap(t) vs QQQ close t-1->close t
console.log('(contemporaneous same-day QQQ reaction, NOT tradeable, for contrast:)');
const sd={bigUp:[],bigDn:[]};
for(let e=1;e<dates.length;e++){let best=null;for(const t of megas){if(OP[t][e]!=null&&CL[t][e-1]!=null){const g=OP[t][e]/CL[t][e-1]-1;if(best==null||Math.abs(g)>Math.abs(best))best=g;}}if(best==null||R.QQQ[e]==null)continue;if(best>0.03)sd.bigUp.push(R.QQQ[e]*100);else if(best<-0.03)sd.bigDn.push(R.QQQ[e]*100);}
console.log('  bigUp same-day QQQ%',mean(sd.bigUp).toFixed(3),' bigDn same-day QQQ%',mean(sd.bigDn).toFixed(3));

// ===== TEST B: REGIME-CONDITIONAL SINGLE-NAME TREND =====
// Point-in-time 21d avg pairwise corr regime. Then measure 50d-SMA trend-following signal quality
// on SINGLE NAMES vs on the INDEX, split by corr regime.
// Signal: if close>50dSMA go long name next day (hold 5d fwd return). Measure avg fwd 5d return of long signals.
console.log('\n=== TEST B: single-name 50d-SMA trend follow, split by cross-sectional CORR regime ===');
function sma(t,i,N){let s=0,n=0;for(let k=i-N+1;k<=i;k++){if(CL[t][k]!=null){s+=CL[t][k];n++;}}return n>=N*0.8?s/n:null;}
// precompute point-in-time corr regime (21d) sampled each day (reuse simple)
function avgCorrAt(e){const s=e-21;let sum=0,cnt=0;for(let i=0;i<names.length;i++)for(let j=i+1;j<names.length;j++){const a=R[names[i]],b=R[names[j]];let n=0,sa=0,sb=0,saa=0,sbb=0,sab=0;for(let k=s;k<e;k++){if(a[k]==null||b[k]==null)continue;n++;sa+=a[k];sb+=b[k];saa+=a[k]*a[k];sbb+=b[k]*b[k];sab+=a[k]*b[k];}if(n<15)continue;const cov=sab/n-(sa/n)*(sb/n),va=saa/n-(sa/n)**2,vb=sbb/n-(sb/n)**2;if(va>0&&vb>0){sum+=cov/Math.sqrt(va*vb);cnt++;}}return cnt?sum/cnt:null;}
const Cser=Array(dates.length).fill(null);
for(let e=22;e<dates.length;e+=1) Cser[e]=avgCorrAt(e);
// median C
const cvals=Cser.filter(x=>x!=null).sort((a,b)=>a-b); const medC=cvals[Math.floor(cvals.length/2)];
console.log('median 21d cross-sectional corr:',medC.toFixed(3));
// single-name trend signals fwd 5d, bucketed by regime; also fwd5d "market-neutral" (name minus QQQ) to strip beta
const single={lowC:[],highC:[]}, singleNeutral={lowC:[],highC:[]};
for(let e=60;e<dates.length-6;e++){
  if(Cser[e]==null)continue; const reg=Cser[e]<medC?'lowC':'highC';
  for(const t of names){
    const s=sma(t,e,50),c=CL[t][e]; if(s==null||c==null)continue;
    if(c>s){ // long signal
      if(CL[t][e+5]!=null){ const fr=Math.log(CL[t][e+5]/c)*100; single[reg].push(fr);
        if(CL.QQQ[e+5]!=null&&CL.QQQ[e]!=null){ const qf=Math.log(CL.QQQ[e+5]/CL.QQQ[e])*100; singleNeutral[reg].push(fr-qf); } }
    }
  }
}
console.log('single-name LONG (close>50dSMA) fwd-5d return, raw:');
console.log('  lowCorr regime: mean%',mean(single.lowC).toFixed(3),'n',single.lowC.length,'| highCorr: mean%',mean(single.highC).toFixed(3),'n',single.highC.length);
console.log('single-name LONG fwd-5d, MARKET-NEUTRAL (name minus QQQ, strips beta/drift):');
console.log('  lowCorr: mean%',mean(singleNeutral.lowC).toFixed(4),'t',tstat(singleNeutral.lowC).toFixed(2),'| highCorr: mean%',mean(singleNeutral.highC).toFixed(4),'t',tstat(singleNeutral.highC).toFixed(2));
