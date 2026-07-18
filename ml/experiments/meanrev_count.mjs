// How many mean-reversion events on SPY 2003-2026, up and down?
// Definition: price stretches beyond a band around the 20-day mean, then RETURNS to the mean.
// UP-reversion  = stretched BELOW (oversold) -> closes back up to the 20d mean.
// DOWN-reversion= stretched ABOVE (overbought)-> closes back down to the 20d mean.
// Non-overlapping events; a stretch that doesn't revert within 20 trading days = FAILED (trended away).
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const B=((await (u=>new Promise((res,rej)=>{https.get(u,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)}))(`https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`)).results||[]).map(b=>b.c);
const n=B.length, yrs=n/252;
const sma=(i,p)=>{if(i<p-1)return NaN;let s=0;for(let k=i-p+1;k<=i;k++)s+=B[k];return s/p;};
const std=(i,p)=>{const m=sma(i,p);let s=0;for(let k=i-p+1;k<=i;k++)s+=(B[k]-m)**2;return Math.sqrt(s/p);};
const P=20;
const M=B.map((_,i)=>sma(i,P)), SD=B.map((_,i)=>std(i,P));

// count for a given "stretch" threshold definition: fn(i) -> 'over'|'under'|null
function count(bandFn, label){
  let upRev=0,downRev=0,upFail=0,downFail=0; const upDays=[],downDays=[];
  let i=P;
  while(i<n){
    const b=bandFn(i);
    if(b==null){i++;continue;}
    // armed: find first return to mean within 20d
    let reverted=false, days=0;
    for(let j=i+1;j<Math.min(i+21,n);j++){ days=j-i;
      if(b==='under' && B[j]>=M[j]){reverted=true;break;}
      if(b==='over'  && B[j]<=M[j]){reverted=true;break;}
    }
    if(b==='under'){ reverted?(upRev++,upDays.push(days)):upFail++; }
    else           { reverted?(downRev++,downDays.push(days)):downFail++; }
    // advance past this event: skip until price is back inside the band (fresh arming only)
    let j=i+1; while(j<n && bandFn(j)===b) j++;
    i=Math.max(j, i+1);
  }
  const med=a=>a.length?[...a].sort((x,y)=>x-y)[Math.floor(a.length/2)]:0;
  console.log(`\n${label}`);
  console.log(`  UP-reversions   (oversold  -> back to mean): ${upRev}   (failed/trended-down further: ${upFail}, revert rate ${(100*upRev/(upRev+upFail)).toFixed(0)}%, median ${med(upDays)}d)`);
  console.log(`  DOWN-reversions (overbought-> back to mean): ${downRev}   (failed/trended-up further:  ${downFail}, revert rate ${(100*downRev/(downRev+downFail)).toFixed(0)}%, median ${med(downDays)}d)`);
  console.log(`  total events ${upRev+downRev+upFail+downFail}  (~${((upRev+downRev+upFail+downFail)/yrs).toFixed(1)}/yr)`);
}

console.log(`SPY ${yrs.toFixed(1)} years (2003-2026), ${n} daily bars. Mean = 20-day SMA. Revert = close returns to the 20d mean within 20 trading days.`);
count(i=> B[i] < M[i]-2*SD[i] ? 'under' : B[i] > M[i]+2*SD[i] ? 'over' : null, 'Definition A: 2-sigma Bollinger band (the standard)');
count(i=> B[i] < M[i]*0.97 ? 'under' : B[i] > M[i]*1.03 ? 'over' : null, 'Definition B: +/-3% from the 20-day mean');
count(i=> B[i] < M[i]*0.95 ? 'under' : B[i] > M[i]*1.05 ? 'over' : null, 'Definition C: +/-5% from the 20-day mean (big stretches)');
