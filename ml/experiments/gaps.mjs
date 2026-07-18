// Opening-gap classification (daily, survivorship-clean ETFs). Do gaps continue or fade,
// by size and volume? Intraday (open->close) + multi-day drift, vs unconditional.
import https from 'https';
const KEY=process.env.POLYGON_API_KEY;
const get=t=>new Promise((res,rej)=>{https.get(`https://api.polygon.io/v2/aggs/ticker/${t}/range/1/day/2003-01-01/2026-07-17?adjusted=true&sort=asc&limit=50000&apiKey=${KEY}`,r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(JSON.parse(s)))}).on('error',rej)});
function stats(a){if(!a.length)return null;const m=a.reduce((x,y)=>x+y,0)/a.length;const w=100*a.filter(x=>x>0).length/a.length;return{n:a.length,mean:m*100,win:w};}
for(const tk of ['SPY','QQQ','IWM']){
  const R=(await get(tk)).results||[];const O=R.map(b=>b.o),H=R.map(b=>b.h),L=R.map(b=>b.l),C=R.map(b=>b.c),V=R.map(b=>b.v);const n=C.length;
  const TR=Array(n).fill(0);for(let i=1;i<n;i++)TR[i]=Math.max(H[i]-L[i],Math.abs(H[i]-C[i-1]),Math.abs(L[i]-C[i-1]));
  const ATR=Array(n).fill(NaN);let a=0;for(let i=1;i<n;i++){if(i<=14){a+=TR[i];if(i===14)ATR[i]=a/14;}else ATR[i]=(ATR[i-1]*13+TR[i])/14;}
  const avgV=Array(n).fill(NaN);for(let i=20;i<n;i++){let s=0;for(let k=i-19;k<=i;k++)s+=V[k];avgV[i]=s/20;}
  // classify each day's gap
  const buckets={};
  const o2c=[],fwd1=[],fwd3=[]; // unconditional (from open)
  for(let i=20;i<n-3;i++){ if(isNaN(ATR[i-1]))continue;
    const gapATR=(O[i]-C[i-1])/ATR[i-1]; const dir=gapATR>0?'UP':'DN'; const sz=Math.abs(gapATR)<0.5?'sm':Math.abs(gapATR)<1.5?'md':'lg';
    const volConf=V[i]>avgV[i]?'hiV':'loV';
    const intraday=(C[i]/O[i]-1); // open->close (continuation if same sign as gap)
    const d3=(C[i+3]/O[i]-1);
    const beyondRange = O[i]>H[i-1]||O[i]<L[i-1]?'outRange':'inRange';
    const key=`${dir}-${sz}-${volConf}-${beyondRange}`;
    (buckets[key]=buckets[key]||{intra:[],d3:[],cont:0,fade:0}).intra.push(intraday);
    buckets[key].d3.push(d3);
    // continuation = intraday same direction as gap
    if(Math.sign(intraday)===Math.sign(gapATR))buckets[key].cont++;else buckets[key].fade++;
    o2c.push(intraday);fwd3.push(d3);
  }
  console.log(`\n=== ${tk} (n=${n}) — open->close by gap class. Unconditional open->close ${stats(o2c).mean.toFixed(3)}% (win ${stats(o2c).win.toFixed(0)}%) ===`);
  console.log('class(dir-size-vol-range)     n    open->close%  fwd3d%   continue%');
  const keys=Object.keys(buckets).sort();
  for(const k of keys){ const b=buckets[k]; if(b.intra.length<30)continue; const si=stats(b.intra),s3=stats(b.d3);
    console.log(`${k.padEnd(28)} ${String(si.n).padStart(5)}  ${si.mean.toFixed(3).padStart(10)}  ${s3.mean.toFixed(2).padStart(6)}   ${(100*b.cont/(b.cont+b.fade)).toFixed(0).padStart(6)}%`);
  }
}
console.log('\nNote: DAILY resolution — no premarket/first-15min volume (needs Databento intraday). "continue%"=open->close same sign as gap. ETFs only (survivorship-clean); single-name gaps need the PIT harness.');
