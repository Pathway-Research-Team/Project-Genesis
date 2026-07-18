// NSE-0008 Phase 1A.7-F WS1 — public Cboe strategy-benchmark falsification study.
// External proxies (NOT the 90% corridor). Report every frozen benchmark incl failures.
import fs from 'fs'; import https from 'https';
const D="C:/Users/thoma/AppData/Local/Temp";
const LIVE={PUT:2007,PUTY:2015,CNDR:2015,BFLY:2015,PPUT:2015,CLL:2008,CLLZ:2017,BXM:2002,BXMD:2016,BXY:2006}; // approx live-launch; pre = backfilled
function parseCboe(s){ const d={}; for(const ln of fs.readFileSync(`${D}/cboe_${s}.csv`,'utf8').split('\n').slice(1)){ const p=ln.split(','); if(p.length<2)continue; const m=p[0].trim().match(/(\d+)\/(\d+)\/(\d+)/); const v=parseFloat(p[1]); if(!m||isNaN(v))continue; d[`${m[3]}-${m[1].padStart(2,'0')}-${m[2].padStart(2,'0')}`]=v; } return d; }
const get=u=>new Promise((res,rej)=>{https.get(u,{headers:{'User-Agent':'Mozilla/5.0'}},r=>{let s='';r.on('data',d=>s+=d);r.on('end',()=>res(s))}).on('error',rej)});
// SPX total return daily
const tr=JSON.parse(await get("https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500TR?period1=473385600&period2=1790000000&interval=1d")).chart.result[0];
const SPXTR={}; tr.timestamp.forEach((t,i)=>{const c=tr.indicators.quote[0].close[i]; if(c!=null)SPXTR[new Date(t*1000).toISOString().slice(0,10)]=c;});

function metrics(px){
  const dts=Object.keys(px).sort(); const lv=dts.map(d=>px[d]);
  const dr=[]; for(let i=1;i<lv.length;i++)dr.push(lv[i]/lv[i-1]-1);
  let eq=1,pk=1,mdd=0,uwStart=null,maxUW=0;
  const ddseries=[];
  for(const r of dr){ eq*=(1+r); pk=Math.max(pk,eq); const dd=eq/pk-1; ddseries.push(dd); mdd=Math.min(mdd,dd);
    if(dd<0){ if(uwStart===null)uwStart=0; uwStart++; maxUW=Math.max(maxUW,uwStart);} else uwStart=null; }
  const yrs=(new Date(dts[dts.length-1])-new Date(dts[0]))/(365.25*864e5);
  const cagr=(Math.pow(lv[lv.length-1]/lv[0],1/yrs)-1)*100;
  const m=dr.reduce((a,b)=>a+b,0)/dr.length, sd=Math.sqrt(dr.reduce((a,b)=>a+(b-m)**2,0)/dr.length);
  const dn=Math.sqrt(dr.filter(x=>x<0).reduce((a,b)=>a+b*b,0)/dr.length);
  const vol=sd*Math.sqrt(252), sharpe=m/sd*Math.sqrt(252), sortino=m/dn*Math.sqrt(252);
  const so=[...dr].sort((a,b)=>a-b), es=so.slice(0,Math.round(.05*dr.length)).reduce((a,b)=>a+b,0)/Math.round(.05*dr.length);
  // monthly
  const mo={}; for(const d of dts){const k=d.slice(0,7); mo[k]=px[d];} const mk=Object.keys(mo).sort();
  const mr=[]; for(let i=1;i<mk.length;i++)mr.push(mo[mk[i]]/mo[mk[i-1]]-1);
  const posM=100*mr.filter(x=>x>0).length/mr.length;
  return {cagr,vol:vol*100,sharpe,sortino,calmar:cagr/Math.abs(mdd*100),mdd:mdd*100,es:es*100,posM,worstM:Math.min(...mr)*100,bestM:Math.max(...mr)*100,maxUW,yrs,start:dts[0],lv,dts,px};
}
function windowRet(px,d0,d1){ const dts=Object.keys(px).filter(d=>d>=d0&&d<=d1).sort(); if(dts.length<2)return null;
  let eq=1,pk=1,mdd=0; for(let i=1;i<dts.length;i++){eq*=px[dts[i]]/px[dts[i-1]];pk=Math.max(pk,eq);mdd=Math.min(mdd,eq/pk-1);}
  return {ret:(px[dts[dts.length-1]]/px[dts[0]]-1)*100, mdd:mdd*100}; }
function eraCagr(px,y0,y1){ const dts=Object.keys(px).filter(d=>{const y=+d.slice(0,4);return y>=y0&&y<=y1;}).sort(); if(dts.length<20)return null;
  const yrs=(new Date(dts[dts.length-1])-new Date(dts[0]))/(365.25*864e5); return (Math.pow(px[dts[dts.length-1]]/px[dts[0]],1/yrs)-1)*100; }

const IDX={PUT:parseCboe('PUT'),PUTY:parseCboe('PUTY'),CNDR:parseCboe('CNDR'),BFLY:parseCboe('BFLY'),PPUT:parseCboe('PPUT'),CLL:parseCboe('CLL'),CLLZ:parseCboe('CLLZ'),BXM:parseCboe('BXM'),BXMD:parseCboe('BXMD'),SPXTR};
console.log("=== WS1: Cboe strategy benchmarks vs SPX total-return (external falsification proxies) ===");
console.log("idx    live   histFrom  CAGR%  vol%  Sharpe Sortino Calmar maxDD%  ES%   posM%  vsSPX-CAGR  DDreduction");
const M={};
for(const [k,px] of Object.entries(IDX)){ const m=metrics(px); M[k]=m; }
const sp=M.SPXTR;
for(const k of ['SPXTR','PUT','PUTY','CNDR','BFLY','BXM','BXMD','PPUT','CLL','CLLZ']){ const m=M[k]; if(!m)continue;
  const vs=k==='SPXTR'?0:m.cagr-sp.cagr; const ddr=k==='SPXTR'?0:m.mdd-sp.mdd; // positive ddr = smaller drawdown
  console.log(`${k.padEnd(6)} ${(LIVE[k]||'-').toString().padEnd(6)} ${m.start.slice(0,7)}  ${m.cagr.toFixed(1).padStart(5)} ${m.vol.toFixed(1).padStart(5)} ${m.sharpe.toFixed(2).padStart(6)} ${m.sortino.toFixed(2).padStart(7)} ${m.calmar.toFixed(2).padStart(6)} ${m.mdd.toFixed(0).padStart(6)} ${m.es.toFixed(2).padStart(6)} ${m.posM.toFixed(0).padStart(5)}  ${vs>=0?'+':''}${vs.toFixed(1).padStart(5)}     ${ddr>=0?'+':''}${ddr.toFixed(0)}`);
}
console.log("\n=== CRISIS SURVIVAL (return% / maxDD% in window) — did premium-selling survive independent crises? ===");
const crises=[['dotcom','2000-09-01','2002-10-31'],['GFC-2008','2008-09-01','2009-03-31'],['2011','2011-07-01','2011-10-31'],['2018Q4','2018-10-01','2018-12-31'],['COVID','2020-02-15','2020-04-30'],['2022','2022-01-01','2022-12-31']];
console.log("idx     "+crises.map(c=>c[0].padEnd(13)).join(''));
for(const k of ['SPXTR','PUT','PUTY','CNDR','BFLY','PPUT','CLL']){ if(!M[k])continue;
  console.log(k.padEnd(7)+' '+crises.map(([nm,a,b])=>{const w=windowRet(M[k].px,a,b);return (w?`${w.ret>=0?'+':''}${w.ret.toFixed(0)}/${w.mdd.toFixed(0)}`:'n/a').padEnd(13);}).join(''));
}
console.log("\n=== ERA DECLINE (CAGR%) — did modern performance weaken? ===");
console.log("idx     <2014  >=2014  <2020  >=2020");
for(const k of ['SPXTR','PUT','PUTY','CNDR','BFLY','PPUT','CLL']){ if(!M[k])continue;
  const f=x=>x==null?'  -  ':(x>=0?'+':'')+x.toFixed(1);
  console.log(`${k.padEnd(7)} ${f(eraCagr(M[k].px,1900,2013)).padStart(5)} ${f(eraCagr(M[k].px,2014,2026)).padStart(6)} ${f(eraCagr(M[k].px,1900,2019)).padStart(6)} ${f(eraCagr(M[k].px,2020,2026)).padStart(6)}`);
}
console.log("\n=== 'COST OF PROTECTION' (PUT naked vs PPUT/CLL protected) — full-history CAGR / maxDD ===");
for(const k of ['PUT','PPUT','CLL','CLLZ']){ if(!M[k])continue; console.log(`  ${k.padEnd(5)} CAGR ${M[k].cagr.toFixed(1)}%  maxDD ${M[k].mdd.toFixed(0)}%  Sharpe ${M[k].sharpe.toFixed(2)}  (from ${M[k].start.slice(0,7)})`);}
console.log("\nCAVEATS: most indices are BACKFILLED to 1986 (live-launch years shown); pre-live = hypothetical. PUT/PUTY include T-bill collateral (compare to SP500TR). These are NOT the Project Genesis 90% corridor — external proxies only. A positive result keeps NSE-0008 alive; a strong negative may falsify the broader premise.");
