// [edge-prosecutor 2026-07-17] Mechanism control for REGIME-GATED TREND on single names.
// Purpose: isolate two candidate flaws WITHOUT market data (Polygon key dead / stooq walled):
//   (A) constant 4% cash yield inflates any gate that parks in cash,
//   (B) the Sharpe ladder is bought with EXPOSURE (tighter gate -> less time invested).
// NOT the survivorship-free re-run (that needs grouped-daily). Synthetic trending GBM,
// candidate's exact indicator + port() logic copied verbatim. Illustrates DIRECTION/MECHANISM.
const YRS=21, N=252*YRS, NAMES=24;
function rng(seed){let x=seed>>>0;return()=>{x^=x<<13;x^=x>>>17;x^=x<<5;x>>>=0;return x/4294967296;};}
const rnd=rng(12345);
function gauss(){let u=0,v=0;while(!u)u=rnd();while(!v)v=rnd();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*v);}
// realistic-ish: common market factor (drift+vol) + idio; survivorship-like positive drift
const cal=[...Array(N).keys()];
const S={};
for(let s=0;s<NAMES;s++){
  const C=Array(N).fill(null),H=Array(N).fill(null),L=Array(N).fill(null),ret=Array(N).fill(0);
  let p=100; const mu=0.10/252, sig=0.28/Math.sqrt(252);
  for(let i=0;i<N;i++){ const r=mu + sig*gauss(); p*=(1+r); C[i]=p; ret[i]= i? C[i]/C[i-1]-1:0; H[i]=p*(1+Math.abs(sig*0.5*gauss())); L[i]=p*(1-Math.abs(sig*0.5*gauss())); }
  const sma200=Array(N).fill(NaN),ER=Array(N).fill(NaN),ADX=Array(N).fill(NaN);
  for(let i=0;i<N;i++){ if(i>=199){let sm=0;for(let k=i-199;k<=i;k++)sm+=C[k];sma200[i]=sm/200;}
    if(i>=20){let vol=0;for(let k=i-19;k<=i;k++)vol+=Math.abs(C[k]-C[k-1]);if(vol)ER[i]=Math.abs(C[i]-C[i-20])/vol;} }
  const TR=Array(N).fill(0),pDM=Array(N).fill(0),mDM=Array(N).fill(0);
  for(let i=1;i<N;i++){TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1]));const up=H[i]-H[i-1],dn=L[i-1]-L[i];pDM[i]=(up>dn&&up>0)?up:0;mDM[i]=(dn>up&&dn>0)?dn:0;}
  let atr=0,ap=0,am=0,cnt=0;const pp=14;const DX=Array(N).fill(NaN);
  for(let i=1;i<N;i++){if(cnt<pp){atr+=TR[i];ap+=pDM[i];am+=mDM[i];}else{atr=atr-atr/pp+TR[i];ap=ap-ap/pp+pDM[i];am=am-am/pp+mDM[i];}cnt++;if(cnt>=pp&&atr>0){const pdi=100*ap/atr,mdi=100*am/atr,su=pdi+mdi;DX[i]=su?100*Math.abs(pdi-mdi)/su:0;}}
  let a=0,c2=0;for(let i=1;i<N;i++){if(isNaN(DX[i]))continue;if(c2<pp){a+=DX[i];c2++;if(c2===pp)ADX[i]=a/pp;}else{ADX[i]=(ADX[i-1]*(pp-1)+DX[i])/pp;}}
  S[s]={C,ret,sma200,ER,ADX};
}
const COST=0.0005;
function port(expFn,cashAnn){ const cashDaily=Math.pow(1+cashAnn,1/252)-1;
  let eq=1;const rs=[];const prev={};let inMkt=0,switches=0;
  for(let i=1;i<N;i++){ const av=[...Array(NAMES).keys()].filter(s=>!isNaN(S[s].sma200[i-1])); if(!av.length){rs.push(0);continue;}
    let day=0;for(const s of av){let e=expFn(s,i-1);if(isNaN(e))e=0;const pv=prev[s]||0;if(Math.abs(e-pv)>0.5)switches++;day+=(e*S[s].ret[i]+(1-e)*cashDaily)-Math.abs(e-pv)*COST;prev[s]=e;inMkt+=e;}
    day/=av.length;rs.push(day);eq*=(1+day);}
  const m=rs.reduce((a,b)=>a+b,0)/rs.length,sd=Math.sqrt(rs.reduce((a,b)=>a+(b-m)**2,0)/rs.length);
  return {sharpe:m/sd*Math.sqrt(252),exp:100*inMkt/rs.length,switches,cagr:(Math.pow(eq,252/rs.length)-1)*100};
}
const up=(s,i)=>S[s].C[i]>S[s].sma200[i];
const strats={
  'EW buy&hold':      (s,i)=>1,
  'Per-name trend':   (s,i)=>up(s,i)?1:0,
  'Trend+ADX>25':     (s,i)=>(up(s,i)&&S[s].ADX[i]>25)?1:0,
  'Trend+ADX-scaled': (s,i)=>up(s,i)?Math.max(0,Math.min(1,(S[s].ADX[i]-15)/25)):0,
  'Trend+ER>0.30':    (s,i)=>(up(s,i)&&S[s].ER[i]>0.30)?1:0,
};
console.log('SYNTHETIC trending GBM, '+NAMES+' names, '+YRS+'y. Candidate logic verbatim. Mechanism only.');
console.log('strategy'.padEnd(18),'  Sh@4%cash  Sh@0%cash   dSharpe   avgExp%  switches');
for(const [nm,f] of Object.entries(strats)){
  const a=port(f,0.04), b=port(f,0.00);
  console.log(nm.padEnd(18), a.sharpe.toFixed(2).padStart(9), b.sharpe.toFixed(2).padStart(11),
    (a.sharpe-b.sharpe).toFixed(2).padStart(9), a.exp.toFixed(0).padStart(9), String(a.switches).padStart(9));
}
console.log('\nRead: (1) Sharpe RISES as avgExp% FALLS across the gate ladder = exposure/beta effect, not skill.');
console.log('      (2) dSharpe = Sharpe uplift purchased purely by the fabricated 4% cash yield.');
