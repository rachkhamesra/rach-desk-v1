/* The Sector Rotation engine: every number on the SECTORS tab, from each stock's daily history. No page code in here, so the same file is run by the tests (tests/test_rotation.py) against
   a separate calculation in rotation.py. A missing value is NaN throughout and is never turned into zero; nothing at session t reads a session after t. */
const SectorEngine=(()=>{
const HZ=[5,20,60,120],nan=n=>new Float64Array(n).fill(NaN),ok=x=>x===x&&x!=null&&isFinite(x);
const DEFAULTS={A:{fromPct:50,pctUp:15,breadthUp:5,ex5:0},B:{move:2,delivery:1.3,breadthUp:0,rm5:0},C:{outperform:60,ex20:0,delivery:1},D:{cap5:0,equal5:0,outperform:40},E:{topPct:75,rm5:0},F:{flat:-.5,delivery:1.2,days:2},G:{bottomPct:25,ex5:0}};
const num=a=>{const o=nan(a.length);for(let i=0;i<a.length;i++)if(a[i]!=null)o[i]=a[i];return o};
/* mean of a full window of n sessions; NaN if any session in it is missing */
function sma(x,n){const N=x.length,o=nan(N);let s=0,m=0;for(let i=0;i<N;i++){if(ok(x[i])){s+=x[i];m++}if(i>=n&&ok(x[i-n])){s-=x[i-n];m--}if(m===n)o[i]=s/n}return o}
/* exponential average, first value as the seed, shown once n values have been seen */
function ema(x,n){const N=x.length,o=nan(N),a=2/(n+1);let e=NaN,m=0;for(let i=0;i<N;i++){if(!ok(x[i]))continue;e=m?a*x[i]+(1-a)*e:x[i];m++;if(m>=n)o[i]=e}return o}
/* highest or lowest of the w values ending d sessions ago; NaN unless all w are there */
function extreme(x,w,d,hi){const N=x.length,o=nan(N),q=[];let head=0,miss=0;for(let i=0;i<N;i++){const j=i-d;if(j<0)continue;if(!ok(x[j]))miss++;else{while(q.length>head&&(hi?x[q[q.length-1]]<=x[j]:x[q[q.length-1]]>=x[j]))q.pop();q.push(j)}
  if(j-w>=0&&!ok(x[j-w]))miss--;while(head<q.length&&q[head]<=j-w)head++;if(j>=w-1&&!miss)o[i]=x[q[head]]}return o}
function median(a,n){if(!n)return NaN;const s=a.subarray(0,n).sort();return n%2?s[(n-1)/2]:(s[n/2-1]+s[n/2])/2}
const NONE=255;
/* Everything about one stock that no control changes. raw: c,h,l adjusted prices; dq delivered shares; oi open interest; tv traded value in crore (may be missing). */
function stock(raw){const c=num(raw.c),h=num(raw.h),l=num(raw.l),q=num(raw.dq),oi=raw.oi&&raw.oi.length?num(raw.oi):null,N=c.length,ret=nan(N),rat=nan(N),S={c,q,oi,ret,rat,tv:raw.tv?num(raw.tv):null};
 for(let i=1;i<N;i++)if(ok(c[i])&&ok(c[i-1])&&c[i-1])ret[i]=c[i]/c[i-1]-1;
 let s=0,m=0;for(let i=0;i<N;i++){if(ok(q[i])&&m>=15&&s>0)rat[i]=q[i]/(s/m);if(ok(q[i])){s+=q[i];m++}if(i>=20&&ok(q[i-20])){s-=q[i-20];m--}}
 const m20=sma(c,20),m50=sma(c,50),m100=sma(c,100),m200=sma(c,200),H=extreme(h,252,0,true),L=extreme(l,252,0,false),pH=extreme(h,252,1,true),pL=extreme(l,252,1,false),cH=extreme(c,252,1,true),cL=extreme(c,252,1,false),r60=extreme(c,60,1,true),s60=extreme(c,60,1,false);
 const flag=f=>{const o=new Uint8Array(N);for(let i=0;i<N;i++){const v=f(i);o[i]=v==null?NONE:v?1:0}return o},all=(...x)=>x.every(ok);
 S.m50=m50;S.m200=m200;S.H=H;S.L=L;
 S.a20=flag(i=>all(c[i],m20[i])?c[i]>m20[i]*(1+1e-9):null);S.a50=flag(i=>all(c[i],m50[i])?c[i]>m50[i]*(1+1e-9):null);S.a200=flag(i=>all(c[i],m200[i])?c[i]>m200[i]*(1+1e-9):null);
 S.hi=flag(i=>all(c[i],H[i])?c[i]>=H[i]*.95:null);S.lo=flag(i=>all(c[i],L[i])?c[i]<=L[i]*1.05:null);
 S.nh=flag(i=>all(c[i],h[i],pH[i],cH[i])?h[i]>=pH[i]*(1-1e-10)&&c[i]>cH[i]:null);S.nl=flag(i=>all(c[i],l[i],pL[i],cL[i])?l[i]<=pL[i]*(1+1e-10)&&c[i]<cL[i]:null);
 const up=flag(i=>all(c[i],r60[i])?c[i]>r60[i]:null),dn=flag(i=>all(c[i],s60[i])?c[i]<s60[i]:null),first=x=>{const o=new Uint8Array(N);let last=-99;for(let i=0;i<N;i++){if(x[i]===NONE)o[i]=NONE;else if(x[i]){if(i-last>10)o[i]=1;last=i}}return o};
 S.bo=first(up);S.bd=first(dn);S.nb=flag(i=>all(c[i],r60[i])?c[i]<=r60[i]&&c[i]>=r60[i]*.97:null);S.ns=flag(i=>all(c[i],s60[i])?c[i]>=s60[i]&&c[i]<=s60[i]*1.03:null);
 const sig=(dir)=>{const o=new Uint8Array(N).fill(NONE);if(!oi)return o;for(let i=1;i<N;i++){if(!all(ret[i],rat[i],oi[i],oi[i-1],m50[i],m100[i],m200[i]))continue;const abv=c[i]>m50[i]&&c[i]>m100[i]&&c[i]>m200[i];o[i]=(dir>0?ret[i]>0&&abv:ret[i]<0&&c[i]<m50[i]&&c[i]<m100[i])&&rat[i]>1&&oi[i]<oi[i-1]?1:0}return o};
 S.ac=sig(1);S.se=sig(-1);return S}
/* Market value in crore at session t from the newest official figure in force by then: implied shares x that day's price. */
const capAt=(sh,eff,c,t)=>{for(let k=eff.length-1;k>=0;k--)if(eff[k]<=t&&sh&&ok(sh[k])&&ok(c[t]))return sh[k]*c[t];return NaN};
const back=(x,t,h)=>t-h>=0&&ok(x[t])&&ok(x[t-h])&&x[t-h]?(x[t]/x[t-h]-1)*100:NaN;
const diff=(x,t,h)=>t-h>=0&&ok(x[t])&&ok(x[t-h])?x[t]-x[t-h]:NaN;
/* the plain average of the daily returns of every stock in a list, compounded: the equal-weighted universe as a benchmark */
function equalIndex(list,N){const o=nan(N);let v=100,on=false;for(let t=0;t<N;t++){let s=0,m=0;for(const S of list)if(ok(S.ret[t])){s+=S.ret[t];m++}if(m){if(!on){on=true;if(t)o[t-1]=v}v*=1+s/m;o[t]=v}}return o}
/* Daily history of one sector. mem: [{S,sh}], bench: index levels, abn: delivery multiple that counts as abnormal. */
function sector(mem,bench,eff,N,abn){const X={size:mem.length,mem},F=k=>X[k]=nan(N);['n','ew','cw','md','b20','b50','b200','out5','out20','hi','lo','dm','ab','tv','tvx','nh','nl','bo','bd','nb','ns','ac','se','disp','qs','nq'].forEach(F);
 const A=new Float64Array(mem.length+1),lv={ew:100,cw:100,md:100};let on=false;const share=(k,t)=>{let y=0,m=0;for(const {S} of mem){const v=S[k][t];if(v!==NONE){m++;y+=v}}return m?y/m*100:NaN},count=(k,t)=>{let y=0,m=0;for(const {S} of mem){const v=S[k][t];if(v!==NONE){m++;y+=v}}return m?y:NaN};
 const flow=(k,t)=>{let y=0,m=0;for(const {S} of mem){let d=0,z=0;for(let i=Math.max(0,t-4);i<=t;i++){const v=S[k][i];if(v!==NONE){z++;d+=v}}if(z===5){m++;if(d>=2)y++}}return m?y:NaN};
 for(let t=0;t<N;t++){let n=0,s=0,cs=0,cw=0;for(const {S,sh} of mem){const r=S.ret[t];if(!ok(r))continue;A[n++]=r;s+=r;const w=capAt(sh,eff,S.c,t-1);if(t&&ok(w)){cs+=w*r;cw+=w}}
  X.n[t]=n;if(n){if(!on){on=true;if(t)X.ew[t-1]=X.md[t-1]=100}lv.ew*=1+s/n;X.ew[t]=lv.ew;if(cw>0){if(!ok(X.cw[t-1]))X.cw[t-1]=lv.cw;lv.cw*=1+cs/cw;X.cw[t]=lv.cw}lv.md*=1+median(A,n);X.md[t]=lv.md}
  X.b20[t]=share('a20',t);X.b50[t]=share('a50',t);X.b200[t]=share('a200',t);X.hi[t]=share('hi',t);X.lo[t]=share('lo',t);for(const k of ['nh','nl','bo','bd','nb','ns'])X[k][t]=count(k,t);X.ac[t]=flow('ac',t);X.se[t]=flow('se',t);
  for(const h of [5,20]){const b=back(bench,t,h);let y=0,m=0;for(const {S} of mem){const r=back(S.c,t,h);if(ok(r)){A[m++]=r;if(r>b)y++}}if(m&&ok(b))X['out'+h][t]=y/m*100;
   if(h===20&&m>=3){let a=0,v=0;for(let i=0;i<m;i++)a+=A[i];a/=m;for(let i=0;i<m;i++)v+=(A[i]-a)**2;X.disp[t]=Math.sqrt(v/(m-1));if(m>=4){const z=A.subarray(0,m).sort(),k=Math.max(1,Math.floor(m/4));let lo=0,hi=0;for(let i=0;i<k;i++){lo+=z[i];hi+=z[m-1-i]}X.qs[t]=(hi-lo)/k}}}
  let m=0,y=0;for(const {S} of mem)if(ok(S.rat[t])){A[m++]=S.rat[t];if(S.rat[t]>=abn)y++}X.nq[t]=m;if(m){X.ab[t]=y/m*100;X.dm[t]=median(A,m)}
  let v=0,w=0;for(const {S} of mem)if(S.tv&&ok(S.tv[t])){v+=S.tv[t];w++}if(w)X.tv[t]=v;let q=0,k=0;for(let i=Math.max(0,t-20);i<t;i++)if(ok(X.tv[i])){q+=X.tv[i];k++}if(w&&k>=15&&q>0)X.tvx[t]=v/(q/k)}
 X.dm5=nan(N);X.dz=nan(N);for(let t=0;t<N;t++){let s=0,m=0;for(let i=Math.max(0,t-4);i<=t;i++)if(ok(X.dm[i])){s+=X.dm[i];m++}if(m===5)X.dm5[t]=s/5;
  let a=0,b=0,k=0;for(let i=Math.max(0,t-60);i<t;i++)if(ok(X.dm[i])){a+=X.dm[i];b+=X.dm[i]**2;k++}if(k>=40&&ok(X.dm[t])){const sd=Math.sqrt(Math.max(0,(b-a*a/k)/(k-1)));if(sd>0)X.dz[t]=(X.dm[t]-a/k)/sd}}
 return X}
function medianReturn(X,t,h){const A=new Float64Array(X.mem.length);let m=0;for(const {S} of X.mem){const r=back(S.c,t,h);if(ok(r))A[m++]=r}return median(A,m)}
const QUADS=['Leading','Weakening','Lagging','Improving'];
const quad=(s,m)=>!ok(s)||!ok(m)?-1:s>=0?(m>=0?0:1):(m<0?2:3);
/* The lines that depend on the chosen weighting and lookbacks. */
function lines(X,bench,o){const N=bench.length,ix=X[o.weight],rp=nan(N);X.ix=ix;for(let t=0;t<N;t++)if(ok(ix[t])&&ok(bench[t])&&bench[t])rp[t]=ix[t]/bench[t];X.rp=rp;const e=ema(rp,o.ema);X.rs=nan(N);X.rm=nan(N);X.rm5=nan(N);X.q=new Int8Array(N).fill(-1);
 for(let t=0;t<N;t++)if(ok(rp[t])&&ok(e[t]))X.rs[t]=100*(rp[t]/e[t]-1);for(let t=0;t<N;t++){X.rm[t]=diff(X.rs,t,o.mom);X.rm5[t]=diff(X.rs,t,5);X.q[t]=quad(X.rs[t],X.rm[t])}
 X.ex={};for(const h of HZ){const x=X.ex[h]=nan(N);for(let t=h;t<N;t++)x[t]=(o.weight==='md'?medianReturn(X,t,h):back(ix,t,h))-back(bench,t,h)}return X}
/* Percentile of each sector on each horizon (0 worst, 100 best, ties share), the weighted composite, and its rank, separately for every session. */
function rank(secs,o,N){const K=secs.length;for(const X of secs){X.pc={};HZ.forEach(h=>X.pc[h]=nan(N));X.comp=nan(N);X.rk=nan(N);X.rp100=nan(N)}const used=HZ.filter((h,i)=>o.weights[i]>0),W=used.map(h=>o.weights[HZ.indexOf(h)]),tot=W.reduce((a,b)=>a+b,0),of=nan(N);
 for(let t=0;t<N;t++){const E=secs.filter(X=>X.n[t]>=o.min&&HZ.every(h=>ok(X.ex[h][t])||!used.includes(h)));of[t]=E.length;if(E.length<2||!tot)continue;
  for(const h of HZ){const G=E.filter(X=>ok(X.ex[h][t]));for(const X of G){let lo=0,eq=0;const v=X.ex[h][t];for(const Y of G){if(Y.ex[h][t]<v)lo++;else if(Y.ex[h][t]===v)eq++}X.pc[h][t]=G.length>1?(lo+(eq-1)/2)/(G.length-1)*100:NaN}}
  for(const X of E){let s=0;used.forEach((h,i)=>s+=W[i]*X.pc[h][t]);X.comp[t]=s/tot}for(const X of E){let r=1;for(const Y of E)if(Y.comp[t]>X.comp[t]+1e-9)r++;X.rk[t]=r;X.rp100[t]=(E.length-r)/(E.length-1)*100}}
 return of}
const up=(X,t,h)=>t-h>=0&&ok(X.rk[t])&&ok(X.rk[t-h])?X.rk[t-h]-X.rk[t]:NaN;
const sum=(x,t,n)=>{let s=0;for(let i=t-n+1;i<=t;i++){if(i<0||!ok(x[i]))return NaN;s+=x[i]}return s};
/* The seven screens. Each is a list of [what is tested, the value, whether it passes]; an unknown value fails its test. */
const ALERTS={A:['Early rotation',1],B:['Emerging accumulation',1],C:['Broad-based breakout',1],D:['Narrow leadership',-1],E:['Leadership exhaustion',-1],F:['Emerging distribution',-1],G:['Potential reversal',1]};
const f1=(v,u='',s=true)=>!ok(v)?'not known':(s&&v>0?'+':'')+(Math.round(v*10)/10).toFixed(1).replace('-','−')+u;
function tests(k,X,t,p){const d=(x,h)=>diff(X[x],t,h);switch(k){
 case 'A':{const b=t>=5?X.rp100[t-5]:NaN,g=diff(X.rp100,t,5);return [['RS percentile five sessions ago',f1(b,'',false),b<p.fromPct,`below ${p.fromPct}`],['Change in RS percentile over 5 sessions',f1(g,' pts'),g>=p.pctUp,`at least +${p.pctUp}`],['Change in share above 50DMA over 5 sessions',f1(d('b50',5),' pts'),d('b50',5)>=p.breadthUp,`at least +${p.breadthUp}`],['5D excess return',f1(X.ex[5][t],'%'),X.ex[5][t]>p.ex5,`above ${p.ex5}%`]]}
 case 'B':{const r=back(X.ix,t,5);return [['5D return',f1(r,'%'),Math.abs(r)<=p.move,`within ±${p.move}%`],['Median delivery multiple',ok(X.dm[t])?X.dm[t].toFixed(2)+'×':'not known',X.dm[t]>p.delivery,`above ${p.delivery}×`],['Change in share above 50DMA over 5 sessions',f1(d('b50',5),' pts'),d('b50',5)>p.breadthUp,`above ${p.breadthUp}`],['Five-day relative momentum',f1(X.rm5[t]),X.rm5[t]>p.rm5,`above ${p.rm5}`]]}
 case 'C':return [['Stocks beating the benchmark over 5D',f1(X.out5[t],'%',false),X.out5[t]>=p.outperform,`at least ${p.outperform}%`],['20D excess return',f1(X.ex[20][t],'%'),X.ex[20][t]>p.ex20,`above ${p.ex20}%`],['Change in share near 52-week highs over 5 sessions',f1(d('hi',5),' pts'),d('hi',5)>0,'rising'],['Median delivery multiple',ok(X.dm[t])?X.dm[t].toFixed(2)+'×':'not known',X.dm[t]>p.delivery,`above ${p.delivery}×`]];
 case 'D':{const a=back(X.cw,t,5),b=back(X.ew,t,5);return [['5D return, market-cap weighted',f1(a,'%'),a>p.cap5,`above ${p.cap5}%`],['5D return, equal weighted',f1(b,'%'),b<=p.equal5,`at most ${p.equal5}%`],['Stocks beating the benchmark over 5D',f1(X.out5[t],'%',false),X.out5[t]<p.outperform,`below ${p.outperform}%`]]}
 case 'E':{const a=sum(X.nh,t,5),b=sum(X.nh,t-5,5);return [['60D excess-return percentile',f1(X.pc[60][t],'',false),X.pc[60][t]>=p.topPct,`at least ${p.topPct}`],['Five-day relative momentum',f1(X.rm5[t]),X.rm5[t]<p.rm5,`below ${p.rm5}`],['Change in share above 50DMA over 5 sessions',f1(d('b50',5),' pts'),d('b50',5)<0,'falling'],['Fresh 52-week highs, last 5 sessions against the 5 before',ok(a)&&ok(b)?`${a} against ${b}`:'not known',a<b,'fewer']]}
 case 'F':{const a=back(X.cw,t,5),e=back(X.ew,t,5),e0=t>=5?back(X.ew,t-5,5):NaN;let s=0,m=0;for(let i=Math.max(1,t-9);i<=t;i++)if(X.ew[i]<X.ew[i-1]&&ok(X.dm[i])){s+=X.dm[i];m++}const q=m?s/m:NaN;return [['5D return, market-cap weighted',f1(a,'%'),a>=p.flat,`at least ${p.flat}%`],['5D return, equal weighted, now against five sessions ago',ok(e)&&ok(e0)?`${f1(e,'%')} against ${f1(e0,'%')}`:'not known',e<e0,'lower'],[`Average delivery multiple on falling sessions (${m} of the last 10)`,ok(q)?q.toFixed(2)+'×':'not known',m>=p.days&&q>p.delivery,`above ${p.delivery}× on at least ${p.days}`],['Change in share below 50DMA over 5 sessions',f1(-d('b50',5),' pts'),d('b50',5)<0,'rising']]}
 case 'G':{const a=sum(X.nl,t,5),b=sum(X.nl,t-5,5);return [['60D excess-return percentile',f1(X.pc[60][t],'',false),X.pc[60][t]<=p.bottomPct,`at most ${p.bottomPct}`],['5D excess return',f1(X.ex[5][t],'%'),X.ex[5][t]>p.ex5,`above ${p.ex5}%`],['Change in share above 20DMA over 5 sessions',f1(d('b20',5),' pts'),d('b20',5)>0,'rising'],['Fresh 52-week lows, last 5 sessions against the 5 before',ok(a)&&ok(b)?`${a} against ${b}`:'not known',a<b,'fewer']]}}}
/* [start, end] of each spell a screen was on for a sector; a pause of up to two sessions does not end a spell. Only sessions on which the sector is ranked count. */
function spells(k,X,p,N){const out=[];let s=-1,last=-9;for(let t=5;t<N;t++){if(!ok(X.rk[t])||!tests(k,X,t,p).every(c=>c[2]))continue;if(s<0||t-last>3){if(s>=0)out.push([s,last]);s=t}last=t}if(s>=0)out.push([s,last]);return out}
/* What followed: enter at the close after the session the alert first showed (the data is only out that evening). A new alert for the same sector within 20 sessions of the last counted one is not a new observation. */
const FWD=[5,10,20,60];
function record(k,secs,p,bench,N,breadth){const E=[];for(const X of secs){let last=-99;for(const [s] of spells(k,X,p,N)){if(s-last<=20)continue;last=s;const i=s+1;if(i>=N)continue;const at=h=>i+h<N&&ok(X.ix[i])&&ok(X.ix[i+h])&&ok(bench[i+h])?((X.ix[i+h]/X.ix[i])-(bench[i+h]/bench[i]))*100:NaN,e={X,t:s,f:FWD.map(at),up:NaN,dn:NaN,rg:!ok(breadth[s])?-1:breadth[s]<40?0:breadth[s]<=60?1:2};
   if(i+20<N){let a=0,b=0;for(let h=1;h<=20;h++){const v=at(h);if(ok(v)){a=Math.max(a,v);b=Math.min(b,v)}}e.up=a;e.dn=b}E.push(e)}}
 const st=v=>{v=v.filter(ok);const n=v.length;if(!n)return {n:0};const a=Float64Array.from(v);return {n,mean:v.reduce((x,y)=>x+y,0)/n,median:median(a,n),pos:v.filter(x=>x>0).length/n*100}};
 return {n:E.length,days:new Set(E.map(e=>e.t)).size,h:FWD.map((_,i)=>st(E.map(e=>e.f[i]))),up:st(E.map(e=>e.up)),dn:st(E.map(e=>e.dn)),rg:[0,1,2].map(g=>st(E.filter(e=>e.rg===g).map(e=>e.f[2]))),E}}
/* every ranked sector on every session, entered the same way: what an alert has to beat */
function baseline(secs,bench,N){return FWD.map(h=>{let s=0,n=0,y=0;for(const X of secs)for(let t=0;t+1+h<N;t++){if(!ok(X.rk[t]))continue;const i=t+1,v=((X.ix[i+h]/X.ix[i])-(bench[i+h]/bench[i]))*100;if(ok(v)){s+=v;n++;if(v>0)y++}}return {n,mean:n?s/n:NaN,pos:n?y/n*100:NaN}})}
/* The four leadership lists; a sector is in at most one, tested in this order: losing, established, emerging, weak. */
function leadership(secs,t){const R=secs.filter(X=>ok(X.rk[t])),n=R.length,third=Math.ceil(n/3),o={emerging:[],established:[],losing:[],weak:[]},pct=(f,X)=>{const v=f(X);if(!ok(v))return NaN;let lo=0,m=0;for(const Y of R){const w=f(Y);if(ok(w)){m++;if(w<v)lo++}}return m>1?lo/(m-1)*100:NaN};
 const b5=X=>diff(X.b50,t,5),u5=X=>diff(X.rp100,t,5),best=X=>{let b=1e9;for(let i=Math.max(0,t-20);i<t;i++)if(ok(X.rk[i]))b=Math.min(b,X.rk[i]);return b};
 for(const X of R){const ex=h=>X.ex[h][t];if(best(X)<=third&&up(X,t,5)<0&&b5(X)<0&&X.rm5[t]<0)o.losing.push([X,u5(X)]);else if(X.rk[t]<=third&&ex(20)>0&&ex(60)>0&&ex(120)>0)o.established.push([X,-(X.pc[20][t]+X.pc[60][t]+X.pc[120][t])]);
  else if(up(X,t,5)>0&&ex(5)>0&&b5(X)>0){const s=[pct(u5,X),pct(b5,X),pct(Y=>Y.dm5[t],X)];if(s.every(ok))o.emerging.push([X,-(s[0]+s[1]+s[2])])}else if(X.rk[t]>n-third&&ex(20)<0&&ex(60)<0&&ex(120)<0&&X.b50[t]<50)o.weak.push([X,-X.rk[t]])}
 for(const k in o)o[k]=o[k].sort((a,b)=>a[1]-b[1]||(a[0].name<b[0].name?-1:1)).slice(0,5).map(x=>x[0]);return o}
/* ---- pairs ---- */
function pair(a,b,N){const x=nan(N),r=(S,t)=>S.ret[t],o={};for(const w of [20,60,120]){const c=nan(N),be=nan(N);for(let t=w;t<N;t++){let sx=0,sy=0,xx=0,yy=0,xy=0,m=0;for(let i=t-w+1;i<=t;i++){const p=r(a,i),q=r(b,i);if(ok(p)&&ok(q)){sx+=p;sy+=q;xx+=p*p;yy+=q*q;xy+=p*q;m++}}if(m<w*.9)continue;const cv=xy-sx*sy/m,vx=xx-sx*sx/m,vy=yy-sy*sy/m;if(vx>0&&vy>0){c[t]=cv/Math.sqrt(vx*vy);be[t]=cv/vy}}o['c'+w]=c;o['b'+w]=be}
 for(let t=0;t<N;t++)if(ok(a.c[t])&&ok(b.c[t])&&b.c[t])x[t]=a.c[t]/b.c[t];o.ratio=x;const lr=x.map(v=>ok(v)?Math.log(v):NaN);o.z=nan(N);o.lr=lr;o.mu=nan(N);for(let t=60;t<N;t++){let s=0,q=0,m=0;for(let i=t-60;i<t;i++)if(ok(lr[i])){s+=lr[i];q+=lr[i]**2;m++}if(m>=54&&ok(lr[t])){const sd=Math.sqrt(Math.max(0,(q-s*s/m)/(m-1)));if(sd>0){o.z[t]=(lr[t]-s/m)/sd;o.mu[t]=s/m}}}
 /* beta-adjusted spread: today's return of A less yesterday's beta times B, added up over 20 sessions */
 const dsp=nan(N);for(let t=1;t<N;t++)if(ok(o.b60[t-1])&&ok(r(a,t))&&ok(r(b,t)))dsp[t]=(r(a,t)-o.b60[t-1]*r(b,t))*100;o.spread=nan(N);for(let t=0;t<N;t++)o.spread[t]=sum(dsp,t,20);return o}
/* The gaps of a pair up to session T, and where the present one stands. A gap opens when the Z-score first reaches 2 either way. It closes only when the ratio itself is back at the average it had on
   the day the gap opened; the average moving to meet the ratio does not count. After 60 sessions it is written off, and the next one needs a fresh crossing. Nothing after T is read. */
const GAP={z:2,days:60};
function gaps(o,T){const L=o.lr,E=[];let c=null;for(let t=1;t<=T;t++){if(!ok(L[t]))continue;if(c){const g=c.s*(L[t]-c.mu);if(g>c.worst){c.worst=g;c.wt=t}if(g<=0||t-c.t>=GAP.days){c.end=t;c.days=t-c.t;c.closed=g<=0;E.push(c);c=null}}
  else if(Math.abs(o.z[t])>=GAP.z&&Math.abs(o.z[t-1])<GAP.z){const s=Math.sign(o.z[t]),g=s*(L[t]-o.mu[t]);c={t,s,mu:o.mu[t],open:g,worst:g,wt:t}}}
 const shut=E.filter(e=>e.closed),d=Float64Array.from(shut,e=>e.days),last=E[E.length-1],R={past:E,n:E.length,closed:shut.length,days:d.length?median(d,d.length):NaN,now:c};
 if(!c){R.state=last&&last.closed&&T-last.end<10?'closed':last&&!last.closed&&Math.abs(o.z[T])>=GAP.z?'stuck':'none';return R}
 const at=t=>c.s*(L[t]-c.mu),g=at(T),k=Math.max(c.t,T-5);R.back=(c.worst-g)/c.worst*100;R.move=g-at(k);R.age=T-c.t;
 R.state=!ok(g)?'none':Math.abs(o.z[T])<1&&R.back<100/3?'caught':R.move<0?(R.back>=100/3?'reverting':'turning'):R.back>=100/3?'slipping':'diverging';return R}
const vol=(S,t,w=60)=>{let s=0,q=0,m=0;for(let i=Math.max(1,t-w+1);i<=t;i++)if(ok(S.ret[i])){s+=S.ret[i];q+=S.ret[i]**2;m++}return m>=w*.9?Math.sqrt((q-s*s/m)/(m-1)*252)*100:NaN};
return {HZ,FWD,DEFAULTS,ALERTS,QUADS,NONE,ok,stock,sector,lines,rank,equalIndex,capAt,back,diff,up,sum,tests,spells,record,baseline,leadership,pair,gaps,vol,sma,ema,median}})();
if(typeof module!=='undefined')module.exports=SectorEngine;
