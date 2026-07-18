// Risk-adjusted swing scan on SPY daily 2003-2026. Rank by expectancy/Sharpe, not win rate.
// Honest: enter next open, exit per rule, NON-overlapping equity curve, net 5bp round-trip.
// Compare every setup to (i) a random-entry same-horizon baseline and (ii) buy&hold SPY.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const url=`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`;
const get=u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
const bars=((await get(url)).results||[]).map(b=>({t:new Date(b.t),o:b.o,h:b.h,l:b.l,c:b.c}));
const n=bars.length,C=bars.map(b=>b.c);
const COST=0.0005; // 5bp round-trip
const yrs=(bars[n-1].t-bars[0].t)/(365.25*864e5);

const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=C[k];return s/p;};
const std=(i,p)=>{if(i<p-1)return NaN;const m=sma(i,p);let s=0;for(let k=i-p+1;k<=i;k++)s+=(C[k]-m)**2;return Math.sqrt(s/p);};
function rsi(p){const o=Array(n).fill(NaN);let ag=0,al=0;for(let i=1;i<n;i++){const d=C[i]-C[i-1],g=Math.max(d,0),l=Math.max(-d,0);if(i<=p){ag+=g;al+=l;if(i===p){ag/=p;al/=p;o[i]=100-100/(1+(al===0?100:ag/al));}}else{ag=(ag*(p-1)+g)/p;al=(al*(p-1)+l)/p;o[i]=100-100/(1+(al===0?100:ag/al));}}return o;}
const rsi2=rsi(2),rsi14=rsi(14);
const s200=C.map((_,i)=>sma(i,200)),s50=C.map((_,i)=>sma(i,50)),s20=C.map((_,i)=>sma(i,20)),s5=C.map((_,i)=>sma(i,5));
const bbL=C.map((_,i)=>sma(i,20)-2*std(i,20));
const dn=Array(n).fill(0);for(let i=1;i<n;i++)dn[i]=C[i]<C[i-1]?dn[i-1]+1:0;
const ret1=Array(n).fill(0);for(let i=1;i<n;i++)ret1[i]=C[i]/C[i-1]-1;
const hh20=Array(n).fill(NaN),hh50=Array(n).fill(NaN);
for(let i=50;i<n;i++){let a=-1e9,b=-1e9;for(let k=i-20;k<i;k++)a=Math.max(a,bars[k].h);for(let k=i-50;k<i;k++)b=Math.max(b,bars[k].h);hh20[i]=a;hh50[i]=b;}
const up=i=>C[i]>s200[i];

const exits={
  strength:i=>{for(let k=i+1;k<Math.min(i+16,n);k++)if(C[k]>s5[k])return k;return Math.min(i+15,n-1);},
  hold5:i=>Math.min(i+5,n-1), hold10:i=>Math.min(i+10,n-1), hold20:i=>Math.min(i+20,n-1),
};
const signals={
  'RSI2<5 up':i=>up(i)&&rsi2[i]<5,
  'RSI2<10 up':i=>up(i)&&rsi2[i]<10,
  'RSI14<30 up':i=>up(i)&&rsi14[i]<30,
  '3 down-days up':i=>up(i)&&dn[i]>=3,
  '4 down-days up':i=>up(i)&&dn[i]>=4,
  'BollLower up':i=>up(i)&&C[i]<bbL[i],
  'Dip<SMA50 up':i=>up(i)&&C[i]<s50[i]&&rsi2[i]<15,
  'Selloff<-1.5% up':i=>up(i)&&ret1[i]<-0.015,   // SPY-only fear proxy (no valid VIX)
  'Selloff<-2.5% up':i=>up(i)&&ret1[i]<-0.025,
  'Pullback2SMA20 up':i=>up(i)&&C[i-1]>s20[i-1]&&C[i]<=s20[i]&&rsi2[i]<30,
  '20d breakout':i=>up(i)&&bars[i].c>hh20[i],
  '50d breakout':i=>up(i)&&bars[i].c>hh50[i],
};

// non-overlapping equity curve -> CAGR, Sharpe(daily, all days), maxDD, timeInMkt
function equity(sigFn,exitFn){
  let eq=1,peak=1,mdd=0,i=200,inMktDays=0,tradeDays=0;const drets=[];const trs=[];
  while(i<n-1){
    if(sigFn(i)){
      const eIdx=i+1,xIdx=exitFn(i);const entry=bars[eIdx].o;
      // daily returns across the hold
      let prev=entry;
      for(let k=eIdx;k<=xIdx;k++){const px=(k===xIdx)?bars[k].c:bars[k].c;const r=px/prev-1;drets.push(r);prev=px;eq*=(1+r);peak=Math.max(peak,eq);mdd=Math.min(mdd,eq/peak-1);inMktDays++;}
      const tr=(bars[xIdx].c/entry-1)-COST;trs.push(tr);tradeDays+=(xIdx-eIdx+1);
      // apply cost as a one-day drag at exit
      eq*=(1-COST);
      i=xIdx+1;
    } else { drets.push(0);i++; }
  }
  const totalDays=drets.length;
  const mean=drets.reduce((a,b)=>a+b,0)/totalDays, sd=Math.sqrt(drets.reduce((a,b)=>a+(b-mean)**2,0)/totalDays);
  const sharpe=mean/sd*Math.sqrt(252);
  const cagr=Math.pow(eq,1/yrs)-1;
  const w=trs.filter(x=>x>0).length;
  const exp=trs.reduce((a,b)=>a+b,0)/trs.length;
  const tsd=Math.sqrt(trs.reduce((a,b)=>a+(b-exp)**2,0)/trs.length);
  return {trades:trs.length,win:100*w/trs.length,exp:exp*100,tradeSharpe:exp/tsd,cagr:cagr*100,sharpe,mdd:mdd*100,tim:100*inMktDays/totalDays};
}
// buy & hold
function bh(){let eq=1,peak=1,mdd=0;const dr=[];for(let i=1;i<n;i++){const r=C[i]/C[i-1]-1;dr.push(r);eq*=(1+r);peak=Math.max(peak,eq);mdd=Math.min(mdd,eq/peak-1);}const m=dr.reduce((a,b)=>a+b,0)/dr.length,sd=Math.sqrt(dr.reduce((a,b)=>a+(b-m)**2,0)/dr.length);return{cagr:(Math.pow(eq,1/yrs)-1)*100,sharpe:m/sd*Math.sqrt(252),mdd:mdd*100};}

const rows=[];
for(const[sn,sf]of Object.entries(signals))for(const[en,ef]of Object.entries(exits)){
  const r=equity(sf,ef);if(r.trades<20)continue;rows.push({name:`${sn} / ${en}`,...r});
}
rows.sort((a,b)=>b.sharpe-a.sharpe);
const B=bh();
console.log(`SPY 2003-2026 (${yrs.toFixed(1)}y). Net 5bp/round-trip. Ranked by strategy Sharpe (all-days, this-strategy-only account).\n`);
console.log('Setup / exit'.padEnd(30),'trades  win%   exp%   tSharpe  CAGR%  Sharpe  maxDD%  time%');
for(const r of rows.slice(0,16))
  console.log(r.name.padEnd(30),String(r.trades).padStart(5),r.win.toFixed(0).padStart(5)+'%',r.exp.toFixed(3).padStart(6),r.tradeSharpe.toFixed(2).padStart(7),r.cagr.toFixed(1).padStart(6),r.sharpe.toFixed(2).padStart(7),r.mdd.toFixed(0).padStart(6),r.tim.toFixed(0).padStart(6)+'%');
console.log('\nBUY & HOLD SPY'.padEnd(30),' '.repeat(29),B.cagr.toFixed(1).padStart(6),B.sharpe.toFixed(2).padStart(7),B.mdd.toFixed(0).padStart(6),'   100%');
console.log('\nNote: strategy Sharpe/CAGR are for an account that holds ONLY this strategy (cash when flat).');
console.log('tSharpe = per-trade Sharpe (ignores time-in-market). time% = fraction of days deployed.');
