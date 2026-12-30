/* The Exhaustion engine: RSI divergence, its lifecycle, the supporting evidence and the historical tests. No page code in here, so the tests run the same file (tests/test_exhaustion.py).
   Two rules hold throughout. (1) Every scan walks forward one bar at a time and only reads bars up to the one it stands on, so a signal carries the date it could first be seen.
   (2) A missing value is NaN and stays missing; it is never turned into zero. Bearish signals are the bullish code run on mirrored prices (−high, −low) and 100 − RSI. */
const ExhaustionEngine=(()=>{
const nan=n=>new Float64Array(n).fill(NaN),ok=x=>x===x&&x!=null&&isFinite(x),clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const num=a=>{const o=nan(a.length);for(let i=0;i<a.length;i++)if(a[i]!=null)o[i]=a[i];return o};
const DEFAULTS={rsi:14,L:3,R:3,ext:.25,diff:5,bull:35,bear:65,free:false,sig:20,retr:1,prom:0,price:true,rsiv:'level',near:false,trig:'prev',expiry:10,life:40,ft:1,buf:0,leg:5,impLeg:10,
 dm:2,vm:2,clv:.65,wick:.35,dry:.1,brk:5,w:{rsi:25,part:20,oi:15,rs:15,brk:15,candle:5,tf:5}};
const BANDS={S:[5,15],M:[16,40],L:[41,90],W:[4,20]};
const TRIGS={prev:'Close beyond the previous session\'s high or low',reclaim:'Close back across the breached level',rsi30:'RSI back across 30 (70 for bearish)',rsi40:'RSI back across 40 (60 for bearish)',rsima:'RSI crosses its 9-session average',ma5:'Close crosses the 5-day average',swing:'Break of the swing between the two pivots',trend:'Break of the trendline through the last two swings',fs:'RSI failure swing'};
/* ---- indicators ---- */
/* Wilder: the first average is the plain mean of n changes, then avg = (avg × (n−1) + today) / n */
function rsi(c,n){const N=c.length,o=nan(N);let g=0,l=0,m=0;for(let i=1;i<N;i++){if(!ok(c[i])||!ok(c[i-1])){g=l=m=0;continue}const d=c[i]-c[i-1],u=d>0?d:0,v=d<0?-d:0;m++;
  if(m<=n){g+=u/n;l+=v/n}else{g=(g*(n-1)+u)/n;l=(l*(n-1)+v)/n}if(m>=n)o[i]=l===0?(g===0?50:100):100-100/(1+g/l)}return o}
function tr(h,l,c){const o=nan(c.length);for(let i=1;i<c.length;i++)if(ok(h[i])&&ok(l[i])&&ok(c[i-1]))o[i]=Math.max(h[i],c[i-1])-Math.min(l[i],c[i-1]);return o}
function wilder(x,n){const o=nan(x.length);let a=0,m=0;for(let i=0;i<x.length;i++){if(!ok(x[i])){if(m){a=m=0}continue}m++;a=m<=n?a+x[i]/n:(a*(n-1)+x[i])/n;if(m>=n)o[i]=a}return o}
function sma(x,n,least=n){const o=nan(x.length);let s=0,m=0;for(let i=0;i<x.length;i++){if(ok(x[i])){s+=x[i];m++}if(i>=n&&ok(x[i-n])){s-=x[i-n];m--}if(m>=least&&m)o[i]=s/m}return o}
/* today against the mean of the 20 sessions before it (at least 15 of them known); today is left out */
function multiple(x){const a=sma(x,20,15),o=nan(x.length);for(let i=1;i<x.length;i++)if(ok(x[i])&&a[i-1]>0)o[i]=x[i]/a[i-1];return o}
/* the highest or lowest of the w bars before each bar, that bar left out; NaN without a full window */
function prior(x,w,hi){const o=nan(x.length);for(let i=w;i<x.length;i++){let b=x[i-1];for(let j=i-w;j<i;j++){if(!ok(x[j])){b=NaN;break}if(hi?x[j]>b:x[j]<b)b=x[j]}o[i]=b}return o}
const median=a=>{if(!a.length)return NaN;const s=[...a].sort((x,y)=>x-y),n=s.length;return n%2?s[(n-1)/2]:(s[n/2-1]+s[n/2])/2},mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:NaN;
const slice=(x,a,b)=>{const o=[];for(let i=Math.max(0,a);i<=b;i++)if(ok(x[i]))o.push(x[i]);return o};
/* ---- bars ---- */
const daily=X=>({o:X.o,h:X.h,l:X.l,c:X.c,n:X.c.length,end:null,wk:false});
/* Weeks run Monday to Friday; a Saturday or Sunday session joins the week that follows it. A week is complete at its Friday, or, when Friday was a holiday, once the next week has begun.
   Only sessions up to T are read. `part`: the last bar is a week still in progress. */
function weekly(X,dates,T){const W=[],key=i=>{const d=new Date(dates[i]+'T00:00:00Z'),g=(d.getUTCDay()+6)%7;return Math.floor((d/864e5-g)/7)+(g>4?1:0)};let k=null,w=null;
 for(let i=0;i<=T;i++){const q=key(i);if(q!==k){if(w&&w.end<0)w.end=i;w={o:NaN,h:NaN,l:NaN,c:NaN,end:-1,lo:i,hi:i,a:i,b:i};W.push(w);k=q}w.b=i;if(!ok(X.c[i]))continue;if(!ok(w.o))w.o=X.o[i];if(!(X.h[i]<=w.h)){w.h=X.h[i];w.hi=i}if(!(X.l[i]>=w.l)){w.l=X.l[i];w.lo=i}w.c=X.c[i];if(new Date(dates[i]+'T00:00:00Z').getUTCDay()===5)w.end=i}
 const part=W.length>0&&W[W.length-1].end<0;if(part)W[W.length-1].end=T;const f=k=>Float64Array.from(W,x=>x[k]);return {o:f('o'),h:f('h'),l:f('l'),c:f('c'),n:W.length,end:W.map(x=>x.end),lo:W.map(x=>x.lo),hi:W.map(x=>x.hi),a:W.map(x=>x.a),b:W.map(x=>x.b),part,wk:true}}
/* one direction of a set of bars, mirrored when bearish so every rule below reads as the bullish one */
function side(B,dir,P){const s=x=>dir>0?x:Float64Array.from(x,v=>-v),r0=B.rsi&&B.rsiN===P.rsi?B.rsi:(B.rsiN=P.rsi,B.rsi=rsi(B.c,P.rsi)),a=B.atr||(B.atr=wilder(tr(B.h,B.l,B.c),14)),r=dir>0?r0:Float64Array.from(r0,v=>100-v);
 const c=s(B.c),lo=dir>0?B.l:s(B.h),hi=dir>0?B.h:s(B.l),V={B,dir,c,lo,hi,r,a,n:B.n,m5:sma(c,5),rm:sma(r,9)};V.fs=failure(r);V.ph=[];V.at=B.end?i=>B.end[i]:i=>i;V.px=B.wk?i=>(dir>0?B.lo:B.hi)[i]:i=>i;return V}
/* Classic failure swing: RSI under 30, back over 30, a pullback that holds above 30, then a new high over the first recovery. Marks the bar it completes on. */
function failure(r){const o=new Uint8Array(r.length);let st=0,pk=0;for(let i=1;i<r.length;i++){const x=r[i];if(!ok(x)){st=0;continue}if(x<30){st=1;continue}
  if(st===1){if(x>30){st=2;pk=x}}else if(st===2){if(x>=pk)pk=x;else st=3}else if(st===3&&x>pk){o[i]=1;st=0}}return o}
/* a low no higher than the L bars before it and lower than the R bars after it */
function pivotLow(lo,i,L,R){if(i<L||!ok(lo[i]))return false;for(let j=i-L;j<i;j++)if(!(lo[i]<=lo[j]))return false;for(let j=i+1;j<=i+R;j++)if(!(lo[i]<lo[j]))return false;return true}
const rsiAt=(V,p,t,P)=>{if(!P.near)return V.r[p];let b=NaN;for(let j=Math.max(0,p-2);j<=Math.min(p+2,t);j++)if(ok(V.r[j])&&!(V.r[j]>=b))b=V.r[j];return b};
const minOf=(x,a,b)=>{let m=Infinity;for(let i=a;i<=b;i++)if(x[i]<m)m=x[i];return m},maxOf=(x,a,b)=>{let m=-Infinity;for(let i=a;i<=b;i++)if(x[i]>m)m=x[i];return m};
/* how far price rose on both sides of a low, in ATR: the smaller of the ten bars before and the bars up to its confirmation */
const prominence=(V,p,R)=>Math.min(maxOf(V.hi,Math.max(0,p-10),p),maxOf(V.hi,p,Math.min(V.n-1,p+R)))-V.lo[p];
/* Is p1 → p2 a regular divergence, seen from bar t? Returns its measurements or null. */
function regular(V,p1,p2,t,band,P){const {lo,hi,a}=V,sep=p2-p1;if(sep<band[0]||sep>band[1]||p1+P.R>p2||!ok(a[p2])||!ok(a[p1]))return null;const e=(lo[p1]-lo[p2])/a[p2];if(!(e>=P.ext))return null;
 const r1=rsiAt(V,p1,t,P),r2=rsiAt(V,p2,t,P);if(!(r2-r1>=P.diff))return null;if(!P.free&&!(r1<(V.dir>0?P.bull:100-P.bear)))return null;
 if(P.sig&&(p1<P.sig-1||minOf(lo,p1-P.sig+1,p1)<lo[p1]))return null;
 const rt=(maxOf(hi,p1,p2)-lo[p1])/a[p1];if(!(rt>=P.retr))return null;const pr=prominence(V,p1,P.R)/a[p1];if(P.prom&&!(pr>=P.prom))return null;
 if(P.price&&minOf(lo,p1+1,p2-1)<lo[p2])return null;
 if(P.rsiv!=='off')for(let j=p1+(P.near?3:1);j<p2-(P.near?2:0);j++){const ln=P.rsiv==='line'?r1+(r2-r1)*(j-p1)/sep:r1;if(V.r[j]<ln-1e-9)return null}
 return {p1,p2,r1,r2,ext:e,sep,retr:rt,prom:pr}}
function hidden(V,p1,p2,t,band,P){const {lo,a}=V,sep=p2-p1;if(sep<band[0]||sep>band[1]||!ok(a[p2])||!ok(a[p1]))return null;const e=(lo[p2]-lo[p1])/a[p2],r1=rsiAt(V,p1,t,P),r2=rsiAt(V,p2,t,P);
 if(!(e>=P.ext)||!(r1-r2>=P.diff)||minOf(V.lo,p1+1,p2-1)<lo[p1])return null;const rt=(maxOf(V.hi,p1,p2)-lo[p2])/a[p2];return rt>=P.retr?{p1,p2,r1,r2,ext:e,sep,retr:rt,prom:prominence(V,p1,P.R)/a[p1]}:null}
/* the primary pair for p2: the most recent earlier confirmed pivot that passes every rule */
function pick(test,V,piv,p2,t,band,P){for(let k=piv.length-1;k>=0;k--){if(p2-piv[k]>band[1])break;const m=test(V,piv[k],p2,t,band,P);if(m)return m}return null}
function third(V,piv,m,P){for(let k=piv.length-1;k>=0;k--){const p=piv[k];if(p>=m.p1)continue;if(m.p1-p>90)break;if(m.p1-p<5||p+P.R>m.p1)continue;const r=rsiAt(V,p,m.p1,P);if((V.lo[p]-V.lo[m.p1])/V.a[m.p1]>=P.ext&&r<m.r1&&minOf(V.lo,p+1,m.p1-1)>=V.lo[m.p1])return {p,r}}return null}
/* Walks the bars of one stock, one direction, one pivot-gap band. Each setup keeps every date it changed on, so its state on any past session can be read back. */
function walk(V,tf,P,wantHidden){const {lo,hi,c,r,a,n,B}=V,band=BANDS[tf],piv=[],hp=[],out=[],live=[];let cand=null;const wait=Math.max(P.R,P.near?2:0);
 const revise=(s,m,t)=>{s.hist.push({t:V.at(t),...m,s1:V.px(m.p1),s2:V.px(m.p2)});Object.assign(s,m);s.s1=V.px(m.p1);s.s2=V.px(m.p2);s.tr={};s.early={}};
 const triggers=(s,t)=>{const T=s.tr,set=(k,v)=>{if(v&&T[k]==null)T[k]=t};if(t>=s.p2)set('reclaim',c[t]>lo[s.p1]);if(t<=s.p2)return;set('prev',c[t]>hi[t-1]);set('rsi30',r[t]>30&&r[t-1]<=30);set('rsi40',r[t]>40&&r[t-1]<=40);
  set('rsima',r[t]>V.rm[t]&&r[t-1]<=V.rm[t-1]);set('ma5',c[t]>V.m5[t]&&c[t-1]<=V.m5[t-1]);set('swing',c[t]>maxOf(hi,s.p1,s.p2));set('fs',!!V.fs[t]);
  const k=hp.length;if(k>1){const y=hp[k-1],x=hp[k-2];if(hi[y]<hi[x])set('trend',c[t]>hi[y]+(hi[y]-hi[x])/(y-x)*(t-y))}};
 const step=(s,t)=>{triggers(s,t);if(c[t]<lo[s.p2]-P.buf*(a[t]||0)){s.inv=V.at(t);return false}
  const g=s.tr[P.trig];if(s.tg==null&&g!=null){s.tg=t;s.trig=V.at(t);s.first=V.at(g)}
  if(s.tg!=null){if(s.ft==null&&t>s.tg&&c[t]-c[s.tg]>=P.ft*a[s.tg])s.ft=V.at(t);if(t-s.tg>=P.life){s.exp=V.at(t);s.why='old';return false}}
  else if(t-s.b>=P.expiry){s.exp=V.at(t);s.why='untriggered';return false}return true};
 const open=(s,t)=>{s.b=t;s.det=V.at(t);for(const o of live)if(o.kind===s.kind){o.exp=V.at(t);o.why='replaced';s.dup=true}for(let k=live.length-1;k>=0;k--)if(live[k].kind===s.kind)live.splice(k,1);const q=third(V,piv,s,P);if(q&&s.kind==='reg'){s.p0=q.p;s.r0=q.r;s.s0=V.px(q.p)}if(step(s,t))live.push(s)};
 for(let t=1;t<n;t++){const half=B.part&&t===n-1,i=t-P.R;
  if(!half){for(let k=live.length-1;k>=0;k--)if(!step(live[k],t))live.splice(k,1);
   if(i>=0&&pivotLow(lo,i,P.L,P.R)){piv.push(i);if(wantHidden&&!P.near){const m=pick(hidden,V,piv.slice(0,-1),i,t,band,P);if(m){const s={kind:'hid',tf,dir:V.dir,hist:[],dev:V.at(t)};revise(s,m,t);for(let j=i;j<=t;j++)triggers(s,j);out.push(s);open(s,t)}}}
   if(i>=0){let top=i>=P.L&&ok(hi[i]);for(let j=i-P.L;top&&j<i;j++)top=hi[i]>=hi[j];for(let j=i+1;top&&j<=t;j++)top=hi[i]>hi[j];if(top)hp.push(i)}}
  if(!ok(lo[t]))continue;
  let left=t>=P.L;for(let j=t-P.L;left&&j<t;j++)left=lo[t]<=lo[j];
  if(cand){if(lo[t]<=lo[cand.p2]){const m=left?pick(regular,V,piv,t,t,band,P):null;if(m){revise(cand,m,t);cand.part=half;triggers(cand,t)}else if(!half){cand.cancel=V.at(t);cand=null}}
   else if(!half){if(P.near){const m=regular(V,cand.p1,cand.p2,t,band,P);if(!m){cand.cancel=V.at(t);cand=null}else if(m.r2!==cand.r2||m.r1!==cand.r1){const T=cand.tr;revise(cand,m,t);cand.tr=T}}
    if(cand){triggers(cand,t);if(t-cand.p2>=wait){const s=cand;cand=null;open(s,t)}}}}
  else if(left){const m=pick(regular,V,piv,t,t,band,P);if(m){cand={kind:'reg',tf,dir:V.dir,hist:[],dev:V.at(t),part:half};revise(cand,m,t);triggers(cand,t);out.push(cand)}}}
 return out}
/* What was on screen at session T: the pair as it stood then and the stage it had reached. */
function asOf(s,T){if(s.dev>T)return null;let h=null;for(const x of s.hist)if(x.t<=T)h=x;const by=x=>x!=null&&x<=T;
 const stage=by(s.cancel)?'CANCELLED':!by(s.det)?'DEVELOPING':by(s.inv)?'INVALIDATED':by(s.exp)?'EXPIRED':by(s.ft)?'FOLLOW-THROUGH':by(s.trig)?'TRIGGERED':'DETECTED';return {h,stage,done:/CAN|INV|EXP/.test(stage)}}
/* ---- one stock: every daily series the evidence reads ---- */
function stock(raw,E){const g=k=>raw[k]?num(raw[k]):null,X={s:raw.s,o:g('o'),h:g('h'),l:g('l'),c:g('c'),dq:g('dq'),v:g('v'),oi:raw.oi&&raw.oi.some(x=>x!=null)?num(raw.oi):null,bs:g('bs')},N=X.c.length,f=fn=>{const o=nan(N);for(let i=1;i<N;i++)o[i]=fn(i);return o};
 X.N=N;X.ret=f(i=>X.c[i]/X.c[i-1]-1);X.dm=X.dq?multiple(X.dq):nan(N);X.vm=X.v?multiple(X.v):nan(N);X.dv=X.dq?f(i=>X.dq[i]*X.c[i]):nan(N);X.ndv=multiple(X.dv);
 const rg=i=>X.h[i]-X.l[i];X.clv=f(i=>rg(i)>0?(X.c[i]-X.l[i])/rg(i):NaN);X.lw=f(i=>rg(i)>0?(Math.min(X.o[i],X.c[i])-X.l[i])/rg(i):NaN);X.uw=f(i=>rg(i)>0?(X.h[i]-Math.max(X.o[i],X.c[i]))/rg(i):NaN);
 X.tr=f(i=>(Math.max(X.h[i],X.c[i-1])-Math.min(X.l[i],X.c[i-1]))/X.c[i-1]);X.atr=wilder(tr(X.h,X.l,X.c),14);X.m50=sma(X.c,50);X.m200=sma(X.c,200);X.ma5=sma(X.c,5);
 X.lo={};X.hi={};for(const w of [20,60,120]){X.lo[w]=prior(X.l,w,false);X.hi[w]=prior(X.h,w,true)}
 /* open interest falls for everyone when a series expires and rebuilds after, so each day is measured against the median F&O stock's change that day */
 X.oid=X.oi?f(i=>X.oi[i-1]>0?X.oi[i]/X.oi[i-1]/(1+E.oim[i])-1:NaN):null;return X}
/* sector index of equal daily weights with the stock itself left out (at least three others), and the ratios to it and to the Nifty */
function relate(X,E,mem){const N=X.N,sx=nan(N);let v=100;if(mem){let on=false;for(let i=1;i<N;i++){let s=0,m=0;for(const Y of mem)if(Y!==X&&ok(Y.ret[i])){s+=Y.ret[i];m++}if(m>=3){if(!on){on=true;sx[i-1]=v}v*=1+s/m;sx[i]=v}}}
 X.sx=sx;X.rs=nan(N);X.rn=nan(N);X.xs=nan(N);X.xm=nan(N);for(let i=0;i<N;i++){X.rs[i]=X.c[i]/sx[i];X.rn[i]=X.c[i]/E.nifty[i];if(i){X.xs[i]=X.ret[i]-(sx[i]/sx[i-1]-1);X.xm[i]=X.ret[i]-(E.nifty[i]/E.nifty[i-1]-1)}}X.im={}}
/* price move against the signal per unit of normal delivered value (kind: ret, xm Nifty-adjusted, xs sector-adjusted) */
function impact(X,dir,kind='ret'){const k=kind+dir;if(X.im[k])return X.im[k];const o=nan(X.N),r=X[kind];for(let i=1;i<X.N;i++)if(ok(r[i])&&X.ndv[i]>0)o[i]=Math.max(-dir*r[i],0)/X.ndv[i];return X.im[k]=o}
function impactCut(X,dir,p1,p2,n,kind='ret'){const im=impact(X,dir,kind),leg=(a,b)=>{const o=[];for(let i=Math.max(1,a);i<=b;i++)if(ok(im[i])&&dir*X[kind][i]<0)o.push(im[i]);return o},A=leg(p1-n+1,p1),B=leg(Math.max(p1+1,p2-n+1),p2),a=median(A),b=median(B);return {a,b,na:A.length,nb:B.length,cut:A.length>=3&&B.length>=3&&a>0?1-b/a:NaN}}
/* open-interest change over (a, b] beyond the median F&O stock's, compounded daily */
const oiMove=(X,a,b)=>{if(!X.oid||a<0)return NaN;let v=1,m=0;for(let i=a+1;i<=b;i++)if(ok(X.oid[i])){v*=1+X.oid[i];m++}return m>=Math.max(1,(b-a)*.6)?v-1:NaN};
function pctile(x,t,n,least){const w=slice(x,t-n+1,t);if(w.length<least||!ok(x[t]))return NaN;return w.filter(v=>v<=x[t]).length/w.length*100}
function zscore(x,t,n,least){const w=slice(x,t-n+1,t);if(w.length<least||!ok(x[t]))return NaN;const m=mean(w),s=Math.sqrt(mean(w.map(v=>(v-m)**2)));return s?(x[t]-m)/s:NaN}
function position(X,t,k=5){const p=t>=k?X.c[t]/X.c[t-k]-1:NaN,o=oiMove(X,t-k,t);if(!ok(p)||!ok(o))return null;if(Math.abs(o)<.02||Math.abs(p)<.01)return 'Inconclusive';return p>0?(o>0?'Potential long build-up':'Potential short covering'):o>0?'Potential short build-up':'Potential long unwinding'}
/* Everything known at session t about a pair of pivots at sessions p1 and p2. */
function evidence(X,q,t,P,ctx={}){const {dir,p1,p2,m}=q,V={},n=P.leg,chg=(a,b)=>ok(a)&&ok(b)&&a>0?b/a-1:NaN,avg=(x,p)=>{const w=slice(x,p-n+1,p);return w.length>=Math.ceil(n*.6)?mean(w):NaN},cl=dir>0?X.clv:Float64Array.from([X.clv[p1],X.clv[p2]],v=>1-v);
 V.dq=X.dq?chg(avg(X.dq,p1),avg(X.dq,p2)):NaN;V.dv=chg(avg(X.dv,p1),avg(X.dv,p2));V.vol=X.v?chg(avg(X.v,p1),avg(X.v,p2)):NaN;V.tr=chg(avg(X.tr,p1),avg(X.tr,p2));
 const bad=p=>{const w=slice(X.ret,p-n+1,p).filter(r=>dir*r<0);return w.length?mean(w)*dir:NaN};V.r1=bad(p1);V.r2=bad(p2);V.dm1=X.dm[p1];V.dm2=X.dm[p2];V.vm2=X.vm[p2];V.clv=dir>0?X.clv[p2]:1-X.clv[p2];V.wick=(dir>0?X.lw:X.uw)[p2];V.clv1=dir>0?X.clv[p1]:1-X.clv[p1];
 V.imp=impactCut(X,dir,p1,p2,P.impLeg);V.impM=impactCut(X,dir,p1,p2,P.impLeg,'xm');V.impS=impactCut(X,dir,p1,p2,P.impLeg,'xs');
 V.oi=oiMove(X,p1,p2);V.oi1=oiMove(X,p1-n,p1);V.oi2=oiMove(X,p2-n,p2);V.o1=oiMove(X,t-1,t);V.o5=oiMove(X,t-5,t);V.o20=oiMove(X,t-20,t);V.op=X.oi?pctile(X.oi,t,252,120):NaN;V.oz=X.oi?zscore(X.oi,t,60,40):NaN;V.pos=position(X,t);V.b1=X.bs?X.bs[p1]:NaN;V.b2=X.bs?X.bs[p2]:NaN;V.bp=X.bs?pctile(X.bs,p2,252,120):NaN;
 V.rs=dir*(X.rs[p2]/X.rs[p1]-1);V.rn=dir*(X.rn[p2]/X.rn[p1]-1);
 /* the first pivot as a level: the current spell beyond it, and whether a close came back inside the window */
 const lo=dir>0?X.l:X.h,lv=lo[p1],past=i=>dir*(X.c[i]-lv)>0;let b=p2;while(b-1>p1&&!past(b-1))b--;while(b<p2&&!(dir*(lo[b]-lv)<0))b++;let r=null;for(let i=b;i<=Math.min(t,b+P.brk);i++)if(past(i)){r=i;break}V.lvl=lv;V.b=b;V.rec=r;V.held=r!=null&&past(t);V.follow=V.held&&dir*(X.c[t]-lv)>=.5*X.atr[t];V.depth=Math.abs(lo[p2]-lv)/X.atr[p2];
 V.out=0;for(let i=b;i<=t&&!past(i);i++)V.out++;V.fresh=[120,60,20].find(w=>dir>0?X.l[p2]<X.lo[w][p2]:X.h[p2]>X.hi[w][p2])||0;
 V.dry=ok(V.dq)&&V.dq<=-P.dry&&ok(V.tr)&&V.tr<0;V.heavy=V.dm2>=P.dm&&(!ok(V.vm2)||V.vm2>=P.vm);V.absorb=V.heavy&&V.clv>=P.clv&&V.wick>=P.wick;
 V.label=V.dry&&V.dm2>=P.dm?'Conflicting':V.absorb?'Potential absorption':V.heavy&&V.fresh?'Potential capitulation':V.dry?'Drying up':'None';
 V.move=dir*(X.c[t]/lo[p2]-1);V.moveA=dir*(X.c[t]-lo[p2])/X.atr[t];V.wk=ctx.wk??null;V.score=score(V,m,P,!!X.oi);return V}
/* The score: fixed rules, points per family. A family without data is left out of the maximum, never scored as zero. `got` is points earned, `max` the points that could be checked. */
function score(V,m,P,fo){const K=[],add=(k,name,items)=>{const base=items.reduce((s,x)=>s+x.of,0),w=P.w[k]/base;let got=0,max=0;for(const x of items){x.of*=w;if(x.p==null||x.p!==x.p)x.p=null;else{x.p=clamp(x.p)*x.of;got+=x.p;max+=x.of}}K.push({k,name,got,max,of:P.w[k],items})},yes=x=>x==null?null:x?1:0,has=(v,f)=>ok(v)?f(v):null;
 add('rsi','RSI divergence',[{n:'Size of the RSI gap (full at 20 points)',of:10,p:(m.r2-m.r1)/20},{n:'First RSI: how extreme (full at 20, or 80 for bearish)',of:5,p:(35-m.r1)/15},{n:'New price extreme (full at 2 ATR)',of:5,p:m.ext/2},{n:'Pivot stands out and the bounce between is real (3 ATR each)',of:5,p:(clamp(m.prom/3)+clamp(m.retr/3))/2}]);
 const dry=[has(V.dq,v=>-v/.4),has(V.vol,v=>-v/.4)].filter(x=>x!=null).map(x=>clamp(x)),abs=[has(V.dm2,v=>v>=P.dm?1:0),has(V.vm2,v=>v>=P.vm?1:0)].filter(x=>x!=null),alt=dry.length||abs.length?Math.max(dry.length?mean(dry):0,abs.length?mean(abs):0):null;
 add('part','Participation and price impact',[{n:'Less price move per unit delivered (full at half)',of:10,p:has(V.imp.cut,v=>v/.5)},{n:'Drying up (40% less) or absorption (heavy delivery and volume), whichever is stronger',of:10,p:alt}]);
 add('oi','Futures positioning',[{n:'Open interest unusual for the stock (top or bottom fifth of a year)',of:5,p:fo?has(V.op,v=>v>=80||v<=20?1:0):null},{n:'Open interest cut by 5% between pivots, against the F&O median (part marks if it built more slowly)',of:5,p:fo&&ok(V.oi)?(V.oi<=-.05?1:V.oi2<V.oi1?.5:0):null},{n:'Futures premium to the F&O median moved the signal\'s way',of:5,p:fo&&ok(V.b1)&&ok(V.b2)?(m.dir*(V.b2-V.b1)>0?1:0):null}]);
 add('rs','Relative strength',[{n:'Stronger against its sector than at the first pivot',of:10,p:has(V.rs,v=>v>0?1:0)},{n:'Stronger against the Nifty than at the first pivot',of:5,p:has(V.rn,v=>v>0?1:0)}]);
 add('brk','Failed break',[{n:`Closed back across the first pivot within ${P.brk} sessions, and still there`,of:10,p:yes(V.held)},{n:'Half an ATR beyond it',of:5,p:yes(V.follow)}]);
 add('candle','Candle',[{n:'Long wick at the extreme',of:2,p:has(V.wick,v=>v>=P.wick?1:0)},{n:'Close away from the extreme',of:2,p:has(V.clv,v=>v>=P.clv?1:0)},{n:'Narrower ranges than the first leg',of:1,p:has(V.tr,v=>v<0?1:0)}]);
 add('tf','Higher timeframe',[{n:'A weekly divergence the same way was live',of:5,p:yes(V.wk)}]);
 return {fam:K,got:K.reduce((s,x)=>s+x.got,0),max:K.reduce((s,x)=>s+x.max,0),of:K.reduce((s,x)=>s+x.of,0)}}
/* ---- screens that do not need a divergence ---- */
/* Price beyond an earlier extreme that closes back inside within `brk` sessions. Levels leave the current candle out; the longest look-back broken is the one named. */
function breaks(X,dir,P){const lo=dir>0?X.l:X.h,M=dir>0?X.lo:X.hi,out=[],m=Float64Array.from(lo,v=>dir*v);let sw=NaN,e=null;
 for(let t=21;t<X.N;t++){if(!ok(X.c[t]))continue;const i=t-P.R-1;if(pivotLow(m,i,P.L,P.R))sw=lo[i];
  if(!e){for(const w of [120,60,20,0]){const lv=w?M[w][t]:sw;if(ok(lv)&&dir*(lo[t]-lv)<0&&(w||dir*(X.c[t-1]-lv)>0)){e={b:t,lvl:lv,w,ext:lo[t],dm:X.dm[t]};break}}if(!e)continue}
  if(dir*(lo[t]-e.ext)<0)e.ext=lo[t];if(X.dm[t]>e.dm)e.dm=X.dm[t];
  if(dir*(X.c[t]-e.lvl)>0){out.push({...e,r:t,dir,out:t-e.b,pct:Math.abs(e.ext/e.lvl-1),atr:Math.abs(e.ext-e.lvl)/X.atr[t]});e=null}else if(t-e.b>=P.brk)e=null}return out}
/* A fresh 20, 60 or 120-day extreme on abnormal delivery and volume; `abs` when the close was pushed well away from the extreme with a long wick. */
function capitulations(X,dir,P){const lo=dir>0?X.l:X.h,M=dir>0?X.lo:X.hi,out=[];for(let t=21;t<X.N;t++){if(!(X.dm[t]>=P.dm)||(X.v&&!(X.vm[t]>=P.vm)))continue;const w=[120,60,20].find(w=>dir*(lo[t]-M[w][t])<0);if(!w)continue;const clv=dir>0?X.clv[t]:1-X.clv[t],wk=(dir>0?X.lw:X.uw)[t];out.push({t,w,dir,dm:X.dm[t],vm:X.vm[t],clv,wick:wk,abs:clv>=P.clv&&wk>=P.wick})}return out}
/* At a 20-day extreme (within 3%), delivered value above normal over five sessions while the usual price move per unit delivered has shrunk to the lowest quarter of the last 60. First session of each spell. */
function absorption(X,dir,P){const im=impact(X,dir),lo=dir>0?X.l:X.h,M=dir>0?X.lo:X.hi,md=nan(X.N),out=[];for(let t=5;t<X.N;t++){const w=[];for(let i=t-4;i<=t;i++)if(ok(im[i])&&dir*X.ret[i]<0)w.push(im[i]);if(w.length>=2)md[t]=median(w)}let last=-9;
 for(let t=60;t<X.N;t++){const ex=dir>0?Math.min(M[20][t],lo[t]):Math.max(M[20][t],lo[t]),p=pctile(md,t,60,30),n=mean(slice(X.ndv,t-4,t));if(!(Math.abs(X.c[t]/ex-1)<=.03)||!(p<=25)||!(n>=1.2))continue;if(t-last>5)out.push({t,dir,p,ndv:n,near:dir*(X.c[t]/ex-1),md:md[t],end:t});else out[out.length-1].end=t;last=t}return out}
/* ---- all of it for one stock ---- */
function scan(X,dates,P,tfs,T){const D=X.D||(X.D=daily(X)),out=[];for(const dir of [1,-1]){const V=side(D,dir,P);for(const tf of tfs)if(tf!=='W')out.push(...walk(V,tf,P,true))}
 if(tfs.includes('W')){const W=weekly(X,dates,T);X.W=W;for(const dir of [1,-1])out.push(...walk(side(W,dir,P),'W',P,true))}for(const s of out)s.X=X;return out}
const liveAt=(s,t)=>s.det!=null&&s.det<=t&&!(s.inv<=t)&&!(s.exp<=t);
const query=(s,h)=>({dir:s.dir,p1:h.s1,p2:h.s2,m:{...h,dir:s.dir}});
/* ---- historical tests ---- */
/* Drops repeats: walks signals in the order they were seen and keeps one only if none was kept in the `gap` sessions before. Order matters: taking the ones that later confirmed first would use hindsight. */
function thin(L,gap){const o=[];let last=-1e9;for(const x of [...L].sort((a,b)=>a.t-b.t))if(x.t-last>=gap){o.push(x);last=x.t}return o}
const HZ=[1,3,5,10,20,40];
/* Entry after the signal session t. open: next open; close: next close; open2: the open after that. Exit: the close h sessions after t (after the entry session's own count for later entries). */
const LAG={open:[1,'o'],close:[1,'c'],open2:[2,'o']};
function forward(X,t,dir,entry,bm){const [k,f]=LAG[entry],e=t+k,px=ok(X[f][e])?X[f][e]:NaN,o={e,px,r:{},n:{},g:{},u:{}};if(!(px>0))return null;const sh=k-1+(f==='c'?1:0);
 for(const h of HZ){const x=t+sh+h;if(x>=X.N||!ok(X.c[x]))continue;o.r[h]=(X.c[x]/px-1)*100;const b0=e-(f==='o'?1:0);o.n[h]=o.r[h]-(bm.nifty[x]/bm.nifty[b0]-1)*100;o.g[h]=ok(X.sx[x])&&ok(X.sx[b0])?o.r[h]-(X.sx[x]/X.sx[b0]-1)*100:NaN;const u=bm.avg[entry]&&bm.avg[entry][h][t];if(ok(u))o.u[h]=o.r[h]-u}
 const end=Math.min(X.N-1,e+19);if(end-e>=19){let up=-1e9,dn=1e9,at=0;for(let i=f==='c'?e+1:e;i<=end;i++){const hi=dir*((dir>0?X.h[i]:X.l[i])/px-1)*100,lo=dir*((dir>0?X.l[i]:X.h[i])/px-1)*100;if(hi>up){up=hi;at=i-e+1}if(lo<dn)dn=lo}o.mfe=up;o.mae=dn;o.mt=at}return o}
/* the average of every stock in the list bought the same way on the same session */
function averages(list,entry){const N=list[0].N,[k,f]=LAG[entry],sh=k-1+(f==='c'?1:0),o={};for(const h of HZ){const a=nan(N);for(let t=0;t+sh+h<N;t++){let s=0,m=0;for(const X of list){const r=X.c[t+sh+h]/X[f][t+k]-1;if(ok(r)){s+=r;m++}}if(m>=20)a[t]=s/m*100}o[h]=a}return o}
function stats(E,h,cost=0,key='r'){const v=[],raw=[];for(const e of E){const x=e.f[key][h];if(ok(x)){v.push(e.dir*x-cost);raw.push(x)}}const n=v.length;if(!n)return {n:0};const w=v.filter(x=>x>0),l=v.filter(x=>x<=0),m=mean(v),sd=Math.sqrt(mean(v.map(x=>(x-m)**2))),aw=mean(w),al=mean(l);return {n,mean:m,med:median(v),hit:w.length/n*100,win:aw,loss:al,pay:ok(aw)&&al<0?aw/-al:NaN,sd,raw:mean(raw),v}}
/* Equal slots, no leverage. Entries at the next open (or the chosen entry), one position per stock, best score first when slots run out; out at the open after an invalidating close, or at the close after `hold` sessions. */
function portfolio(E,list,N,{hold=20,slots=20,cost=.3,entry='open'}={}){const by=new Map(),q=E.filter(e=>e.f).sort((a,b)=>a.f.e-b.f.e||b.sc-a.sc||(a.X.s<b.X.s?-1:1)),eq=[],pos=[];if(!q.length)return null;let i=0,cash=1,turn=0,gross=[],net=[],cnt=[],taken=0;const start=q[0].f.e;
 const val=(p,x)=>p.w*(1+p.dir*(x/p.px-1));for(let t=start;t<N;t++){let v=cash;for(const p of pos)v+=p.last;
  for(let k=pos.length-1;k>=0;k--){const p=pos[k];if(p.inv!=null&&p.inv<t&&p.inv>=p.e){const x=ok(p.X.o[t])?p.X.o[t]:p.X.c[t];if(!ok(x))continue;const z=val(p,x);cash+=z-Math.abs(z)*cost/200;turn+=Math.abs(z);pos.splice(k,1)}}
  for(;i<q.length&&q[i].f.e<=t;i++){const e=q[i];if(e.f.e<t||pos.length>=slots||pos.some(p=>p.X===e.X))continue;const w=Math.min(v/slots,cash);if(w<=0)continue;cash-=w;turn+=w;taken++;pos.push({X:e.X,dir:e.dir,px:e.f.px,w:w*(1-cost/200),e:t,inv:e.inv,last:w})}
  for(let k=pos.length-1;k>=0;k--){const p=pos[k],x=p.X.c[t];if(ok(x))p.last=val(p,x);if(t-p.e>=hold-1){const z=p.last;cash+=z-Math.abs(z)*cost/200;turn+=Math.abs(z);pos.splice(k,1)}}
  v=cash;let g=0,nn=0;for(const p of pos){v+=p.last;g+=p.w;nn+=p.dir*p.w}eq.push(v);gross.push(g/v*100);net.push(nn/v*100);cnt.push(pos.length)}
 const r=[];for(let k=1;k<eq.length;k++)r.push(eq[k]/eq[k-1]-1);const m=mean(r),sd=Math.sqrt(mean(r.map(x=>(x-m)**2))),yrs=eq.length/252;let pk=1,dd=0;const D=eq.map(v=>{pk=Math.max(pk,v);const d=v/pk-1;dd=Math.min(dd,d);return d*100});
 return {start,eq,dd:D,ann:(Math.pow(eq[eq.length-1],1/yrs)-1)*100,vol:sd*Math.sqrt(252)*100,sharpe:sd?m/sd*Math.sqrt(252):NaN,mdd:dd*100,turn:turn/yrs/mean(eq)*100,gross:mean(gross),net:mean(net),avg:mean(cnt),taken,signals:q.length}}
return {DEFAULTS,BANDS,TRIGS,HZ,rsi,wilder,tr,sma,prior,multiple,median,mean,weekly,daily,side,walk,asOf,stock,relate,impact,impactCut,oiMove,pctile,position,evidence,score,breaks,capitulations,absorption,scan,liveAt,query,forward,averages,thin,stats,portfolio,ok,failure,pivotLow}})();
if(typeof module!=='undefined')module.exports=ExhaustionEngine;
