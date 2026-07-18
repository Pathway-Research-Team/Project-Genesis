// Consolidated validation: regime-gated trend-following on SINGLE NAMES, equal-weight sleeves,
// net of cost, per-year, split by dispersion regime. Candidate to hand to edge-prosecutor.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const NAMES=['AAPL','MSFT','NVDA','AMZN','GOOGL','JPM','V','XOM','UNH','MA','JNJ','PG','HD','COST','ORCL','AMD','PEP','ADBE','CRM','WMT','TSLA','NFLX','AVGO','LLY'];
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>{try{res(JSON.parse(s))}catch(e){rej(e)}})}).on('error',rej)});
const iso=t=>new Date(t).toISOString().slice(0,10);
const COST=0.0005; // 5bp per position change per sleeve

const D={};
for(const s of NAMES){ const r=await get(`https://api.polygon.io/v2/aggs/ticker/${s}/range/1/day/2004-06-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`);
  const b=(r.results||[]).map(x=>({d:iso(x.t),o:x.o,h:x.h,l:x.l,c:x.c})); D[s]=b; }
const cal=[...new Set(Object.values(D).flat().map(x=>x.d))].sort();
const idx=Object.fromEntries(cal.map((d,i)=>[d,i]));
console.log(`Universe ${NAMES.length} names, ${cal.length} sessions ${cal[0]}..${cal[cal.length-1]}`);

// per-name aligned series + indicators
const S={};
for(const s of NAMES){ const C=Array(cal.length).fill(null),H=Array(cal.length).fill(null),L=Array(cal.length).fill(null);
  for(const b of D[s]){ const i=idx[b.d]; C[i]=b.c;H[i]=b.h;L[i]=b.l; }
  const sma200=Array(cal.length).fill(NaN),ER=Array(cal.length).fill(NaN),ADX=Array(cal.length).fill(NaN),ret=Array(cal.length).fill(0);
  for(let i=0;i<cal.length;i++){ if(C[i]==null)continue;
    if(i>=199){ let ok=true,sm=0; for(let k=i-199;k<=i;k++){if(C[k]==null){ok=false;break;}sm+=C[k];} if(ok)sma200[i]=sm/200; }
    if(i>=1&&C[i-1]!=null)ret[i]=C[i]/C[i-1]-1;
    if(i>=20&&C[i-20]!=null){ let vol=0,ok=true; for(let k=i-19;k<=i;k++){if(C[k]==null||C[k-1]==null){ok=false;break;}vol+=Math.abs(C[k]-C[k-1]);} if(ok&&vol)ER[i]=Math.abs(C[i]-C[i-20])/vol; }
  }
  // ADX(14)
  const TR=Array(cal.length).fill(0),pDM=Array(cal.length).fill(0),mDM=Array(cal.length).fill(0);
  for(let i=1;i<cal.length;i++){ if(C[i]==null||C[i-1]==null||H[i]==null||L[i]==null||H[i-1]==null||L[i-1]==null)continue;
    TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1])); const up=H[i]-H[i-1],dn=L[i-1]-L[i]; pDM[i]=(up>dn&&up>0)?up:0; mDM[i]=(dn>up&&dn>0)?dn:0; }
  let atr=0,ap=0,am=0,adx=0,cnt=0; const p=14; const DX=Array(cal.length).fill(NaN);
  for(let i=1;i<cal.length;i++){ if(TR[i]===0&&pDM[i]===0&&mDM[i]===0&&C[i]==null)continue;
    if(cnt<p){atr+=TR[i];ap+=pDM[i];am+=mDM[i];} else {atr=atr-atr/p+TR[i];ap=ap-ap/p+pDM[i];am=am-am/p+mDM[i];}
    cnt++; if(cnt>=p&&atr>0){ const pdi=100*ap/atr,mdi=100*am/atr,s=pdi+mdi; DX[i]=s?100*Math.abs(pdi-mdi)/s:0; } }
  let a=0,c2=0; for(let i=1;i<cal.length;i++){ if(isNaN(DX[i]))continue; if(c2<p){a+=DX[i];c2++; if(c2===p)ADX[i]=a/p;} else {ADX[i]=(ADX[i-1]*(p-1)+DX[i])/p;} }
  S[s]={C,ret,sma200,ER,ADX};
}
// dispersion index: 63d avg pairwise corr across names available
const disp=Array(cal.length).fill(NaN);
for(let i=63;i<cal.length;i++){ const av=NAMES.filter(s=>S[s].C[i]!=null&&S[s].C[i-63]!=null); if(av.length<8)continue;
  let sum=0,cnt=0; for(let a=0;a<av.length;a++)for(let b=a+1;b<av.length;b++){ const x=S[av[a]].ret.slice(i-62,i+1),y=S[av[b]].ret.slice(i-62,i+1);
    let mx=0,my=0;for(let k=0;k<x.length;k++){mx+=x[k];my+=y[k];}mx/=x.length;my/=y.length; let sxy=0,sx=0,sy=0;
    for(let k=0;k<x.length;k++){sxy+=(x[k]-mx)*(y[k]-my);sx+=(x[k]-mx)**2;sy+=(y[k]-my)**2;} if(sx>0&&sy>0){sum+=sxy/Math.sqrt(sx*sy);cnt++;} }
  if(cnt)disp[i]=sum/cnt; }
const dvals=disp.filter(x=>!isNaN(x)).sort((a,b)=>a-b); const dmed=dvals[Math.floor(dvals.length/2)];

const cashDaily=Math.pow(1.04,1/252)-1;
function port(expFn){ // expFn(s,i-1)->exposure for name s on day i
  let eq=1,peak=1,mdd=0; const rs=[]; const prev={}; const yearly={}; let inMkt=0,switches=0;
  for(let i=1;i<cal.length;i++){ const av=NAMES.filter(s=>S[s].ret[i]!=null&&!isNaN(S[s].sma200[i-1])); if(!av.length){rs.push(0);continue;}
    let day=0; for(const s of av){ let e=expFn(s,i-1); if(isNaN(e))e=0; const pv=prev[s]||0; if(Math.abs(e-pv)>0.5)switches++;
      day+= (e*S[s].ret[i]+(1-e)*cashDaily) - Math.abs(e-pv)*COST; prev[s]=e; inMkt+=e; }
    day/=av.length; rs.push(day); eq*=(1+day);peak=Math.max(peak,eq);mdd=Math.min(mdd,eq/peak-1);
    const yr=cal[i].slice(0,4); yearly[yr]=(yearly[yr]||1)*(1+day);
  }
  const m=rs.reduce((a,b)=>a+b,0)/rs.length, sd=Math.sqrt(rs.reduce((a,b)=>a+(b-m)**2,0)/rs.length);
  const yrs=rs.length/252; const cagr=(Math.pow(eq,1/yrs)-1)*100;
  return {cagr, sharpe:m/sd*Math.sqrt(252), mdd:mdd*100, switches, rs, yearly, exp:100*inMkt/(rs.length)};
}
const up=(s,i)=>S[s].C[i]>S[s].sma200[i];
const strats={
  'EW buy&hold':        (s,i)=>1,
  'Per-name trend':     (s,i)=>up(s,i)?1:0,
  'Trend+ADX>25 gate':  (s,i)=>(up(s,i)&&S[s].ADX[i]>25)?1:0,
  'Trend+ER>0.30 gate': (s,i)=>(up(s,i)&&S[s].ER[i]>0.30)?1:0,
  'Trend+ADX-scaled':   (s,i)=>up(s,i)?Math.max(0,Math.min(1,(S[s].ADX[i]-15)/25)):0,
};
console.log('\nEqual-weight single-name sleeves. Net 5bp/change. Cash@4%.');
console.log('strategy'.padEnd(22),'CAGR%  Sharpe  maxDD%  avgExp%  switches');
const R={};
for(const [nm,f] of Object.entries(strats)){ const r=port(f); R[nm]=r;
  console.log(nm.padEnd(22), r.cagr.toFixed(1).padStart(5), r.sharpe.toFixed(2).padStart(7), r.mdd.toFixed(0).padStart(7), r.exp.toFixed(0).padStart(7), String(r.switches).padStart(9)); }
// SPY benchmark
const spy=await get(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2005-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`);
const sc=(spy.results||[]).map(x=>x.c); let e=1,pk=1,md=0; const sr=[]; for(let i=1;i<sc.length;i++){const rr=sc[i]/sc[i-1]-1;sr.push(rr);e*=(1+rr);pk=Math.max(pk,e);md=Math.min(md,e/pk-1);}
const sm=sr.reduce((a,b)=>a+b,0)/sr.length,ss=Math.sqrt(sr.reduce((a,b)=>a+(b-sm)**2,0)/sr.length);
console.log(`SPY buy&hold`.padEnd(22), ((Math.pow(e,252/sr.length)-1)*100).toFixed(1).padStart(5), (sm/ss*Math.sqrt(252)).toFixed(2).padStart(7), (md*100).toFixed(0).padStart(7));
// per-year for the ADX gate
console.log('\nPer-year return, Trend+ADX>25 gate:');
console.log(Object.entries(R['Trend+ADX>25 gate'].yearly).map(([y,v])=>`${y}:${((v-1)*100).toFixed(0)}%`).join('  '));
console.log('\nDispersion split (median disp='+dmed.toFixed(2)+'): does the gated strat do better when dispersion is HIGH (low corr)?');
for(const regime of ['HIGH-disp(low-corr)','LOW-disp(high-corr)']){
  const f=strats['Trend+ADX>25 gate']; let eq=1; const rs=[];
  for(let i=1;i<cal.length;i++){ if(isNaN(disp[i-1]))continue; const hi=disp[i-1]<dmed; const want=regime.startsWith('HIGH'); if(hi!==want)continue;
    const av=NAMES.filter(s=>S[s].ret[i]!=null&&!isNaN(S[s].sma200[i-1])); if(!av.length)continue; let day=0; for(const s of av){let ex=f(s,i-1);if(isNaN(ex))ex=0;day+=ex*S[s].ret[i]+(1-ex)*cashDaily;} day/=av.length; rs.push(day); }
  const m=rs.reduce((a,b)=>a+b,0)/rs.length,sd=Math.sqrt(rs.reduce((a,b)=>a+(b-m)**2,0)/rs.length);
  console.log(`  ${regime}: days ${rs.length}, ann ${(m*252*100).toFixed(1)}%, Sharpe ${(m/sd*Math.sqrt(252)).toFixed(2)}`);
}
console.log('\nCaveats: fixed textbook thresholds (unfitted); survivorship (current large-caps); turnover cost modeled 5bp; IID Sharpe (block-bootstrap for prosecutor). Hand to edge-prosecutor.');
