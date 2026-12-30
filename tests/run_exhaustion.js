// node tests/run_exhaustion.js in.json out.json — runs the page's own engine on the bars the tests hand it.
const fs=require('fs'),E=require('../assets/exhaustion_engine.js'),I=JSON.parse(fs.readFileSync(process.argv[2])),P={...E.DEFAULTS,...I.p},N=I.dates.length;
const env={exp:new Set(I.exp||[]),oim:Float64Array.from(I.oim||new Array(N).fill(0)),nifty:Float64Array.from(I.nifty||new Array(N).fill(100))},a=x=>Array.from(x,v=>v===v?v:null),out={};
const L=Object.entries(I.stocks).map(([s,r])=>E.stock({s,...r},env));for(const X of L)E.relate(X,env,I.sector?L:null);const avg={open:E.averages(L,'open'),close:E.averages(L,'close')};
for(const X of L){const T=I.T??X.N-1,S=E.scan(X,I.dates,P,I.tf||['S','M','L','W'],T),pick=s=>({kind:s.kind,dir:s.dir,tf:s.tf,dev:s.dev,det:s.det??null,cancel:s.cancel??null,trig:s.trig??null,first:s.first??null,ft:s.ft??null,inv:s.inv??null,exp:s.exp??null,why:s.why||null,dup:!!s.dup,triple:s.s0??null,part:!!s.part,tr:s.tr,hist:s.hist});
 const W=X.W||E.weekly(X,I.dates,T);out[X.s]={rsi:a(E.rsi(X.c,P.rsi)),clv:a(X.clv),dm:a(X.dm),oid:X.oid&&a(X.oid),rs:a(X.rs),setups:S.map(pick),asof:(I.asof||[]).map(t=>S.map(s=>{const q=E.asOf(s,t);return q&&[s.kind,s.dir,s.tf,s.dev,q.stage,q.h.s1,q.h.s2]}).filter(Boolean)),week:{o:a(W.o),h:a(W.h),l:a(W.l),c:a(W.c),end:W.end,part:!!W.part},breaks:E.breaks(X,1,P),caps:E.capitulations(X,1,P),
  ev:S.filter(s=>s.kind==='reg').map(s=>{const t=s.det??s.dev,v=E.evidence(X,E.query(s,s.hist[s.hist.length-1]),t,P,{wk:null});return {cut:v.imp.cut===v.imp.cut?v.imp.cut:null,got:v.score.got,max:v.score.max,of:v.score.of,fam:v.score.fam.map(f=>[f.k,f.got,f.max])}}),
  fw:(I.fw||[]).map(([t,d,e])=>E.forward(X,t,d,e,{nifty:env.nifty,avg}))}}
fs.writeFileSync(process.argv[3],JSON.stringify(out));
if(I.thin)fs.writeFileSync(process.argv[3],JSON.stringify(E.thin(I.thin,5)));
