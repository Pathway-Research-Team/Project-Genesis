// Honest re-check of the prosecutor's kill: how much of the regime-gate "edge" was the fake 4% cash?
// SPY 2003-2026. Show each strategy at 4% cash (my bug) vs 0% cash (honest floor), plus
// leverage-to-match-SPY-vol RETURN (the exposure-honest benchmark).
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const B=((await (u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)}))(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`)).results||[]).map(b=>({h:b.h,l:b.l,c:b.c}));
const n=B.length,C=B.map(x=>x.c),H=B.map(x=>x.h),L=B.map(x=>x.l);
const yrs=n/252;
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const s200=C.map((_,i)=>sma(i,200));
const ER=Array(n).fill(NaN); for(let i=20;i<n;i++){let v=0;for(let k=i-19;k<=i;k++)v+=Math.abs(C[k]-C[k-1]);ER[i]=v?Math.abs(C[i]-C[i-20])/v:0;}
// ADX14
const TR=Array(n).fill(0),pD=Array(n).fill(0),mD=Array(n).fill(0);
for(let i=1;i<n;i++){TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1]));const u=H[i]-H[i-1],d=L[i-1]-L[i];pD[i]=(u>d&&u>0)?u:0;mD[i]=(d>u&&d>0)?d:0;}
const ADX=Array(n).fill(NaN);let atr=0,ap=0,am=0;const DX=Array(n).fill(NaN);
for(let i=1;i<n;i++){if(i<=14){atr+=TR[i];ap+=pD[i];am+=mD[i];}else{atr=atr-atr/14+TR[i];ap=ap-ap/14+pD[i];am=am-am/14+mD[i];}if(i>=14&&atr>0){const s=100*ap/atr+100*am/atr;DX[i]=s?100*Math.abs(100*ap/atr-100*am/atr)/s:0;}}
let a=0;for(let i=14;i<n;i++){if(isNaN(DX[i]))continue;if(i<28){a+=DX[i];if(i===27)ADX[i]=a/14;}else ADX[i]=(ADX[i-1]*13+DX[i])/14;}
const dret=Array(n).fill(0);for(let i=1;i<n;i++)dret[i]=C[i]/C[i-1]-1;
const up=i=>C[i]>s200[i];
const strats={
 'Buy&Hold':i=>1,
 'Plain trend':i=>up(i)?1:0,
 'ADX>25 gate':i=>(up(i)&&ADX[i]>25)?1:0,
 'ADX-scaled':i=>up(i)?Math.max(0,Math.min(1,(ADX[i]-15)/25)):0,
};
function metrics(fn,cashYld){
 const cd=Math.pow(1+cashYld,1/252)-1; const rs=[];let eq=1,pk=1,mdd=0,ex=0;
 for(let i=1;i<n;i++){let e=fn(i-1);if(isNaN(e))e=0;const r=e*dret[i]+(1-e)*cd;rs.push(r);eq*=(1+r);pk=Math.max(pk,eq);mdd=Math.min(mdd,eq/pk-1);ex+=e;}
 const m=rs.reduce((x,y)=>x+y,0)/rs.length,sd=Math.sqrt(rs.reduce((x,y)=>x+(y-m)**2,0)/rs.length);
 return {sharpe:m/sd*Math.sqrt(252),cagr:(Math.pow(eq,1/yrs)-1)*100,mdd:mdd*100,exp:100*ex/rs.length,volAnn:sd*Math.sqrt(252)*100,mean:m};
}
// SPY target vol for leverage-matching
const spyVol=metrics(i=>1,0).volAnn;
console.log('SPY 2003-2026. Prosecutor check: fake 4% cash vs honest 0% cash, + return levered to SPY vol.\n');
console.log('strategy'.padEnd(14),'Sharpe@4%  Sharpe@0%   avgExp%   CAGR@0%   maxDD@0%   CAGR levered-to-SPYvol@0%');
for(const [nm,f] of Object.entries(strats)){
 const m4=metrics(f,0.04), m0=metrics(f,0.0);
 const lev = spyVol/m0.volAnn; // scale to SPY vol
 // levered CAGR: compound daily levered returns (equity-only leg, no cash coupon)
 let eq=1;for(let i=1;i<n;i++){let e=f(i-1);if(isNaN(e))e=0;const r=(e*dret[i])*lev;eq*=(1+r);}
 const cagrL=(Math.pow(eq,1/yrs)-1)*100;
 console.log(nm.padEnd(14), m4.sharpe.toFixed(2).padStart(8), m0.sharpe.toFixed(2).padStart(10), m0.exp.toFixed(0).padStart(9), m0.cagr.toFixed(1).padStart(9), m0.mdd.toFixed(0).padStart(10), cagrL.toFixed(1).padStart(12));
}
console.log('\nKEY: if Sharpe@0% <= plain trend, the gate added nothing real (prosecutor #4). Levered-to-SPY-vol CAGR = honest apples-to-apples return at equal risk.');
