"""Pre-quarter updates: what banks, lenders, jewellers, retailers and staples companies file in the first days after a quarter ends, before their results.

`monthly/prequarter.json` is written by hand from the filings; see `monthly/HOWTO.md`. A quarter is [value, year-ago value or None, growth on a year earlier in % or None, flag];
flag "w" means worked out from other filed figures, "n" taken from a later filing, "o" the company said "more than". Growth given only in words stays in words: `lines` holds [exact words, step], where the step only sets the shade.
"""
import html, json, os, re

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monthly", "prequarter.json")
GROUPS = ["Banks", "Lenders", "Jewellers", "Retail & food", "Staples"]
QUOTE_MAX = 420


def order(q): return int(q[4:]) * 4 + int(q[1])


def problems(D):
    """Everything wrong with the data file, in words; empty when it is fine."""
    bad = []
    for c in D["companies"]:
        s = c["sym"]
        if c["group"] not in GROUPS: bad.append(f"{s}: unknown group {c['group']}")
        if c["head"] and c["head"] not in {m["k"] for m in c["metrics"]}: bad.append(f"{s}: headline {c['head']} is not one of its figures")
        if not c["metrics"] and not c["lines"]: bad.append(f"{s}: nothing filed")
        for m in c["metrics"]:
            for q, r in m["q"].items():
                w = f"{s} {m['k']} {q}"; flag = r[3] if len(r) > 3 else ""
                if not re.fullmatch(r"Q[1-4]FY\d\d", q): bad.append(w + ": bad quarter")
                if not isinstance(r[0], (int, float)) or r[0] <= 0 and not m.get("growth"): bad.append(w + ": no value")
                if r[1] and r[2] is not None and abs((r[0] / r[1] - 1) * 100 - r[2]) > .06: bad.append(w + ": growth does not match its two figures")
                if q not in c["filings"] and flag != "n": bad.append(w + ": no filing behind it")
        for lab, d in c["lines"]:
            for q, (words, step) in d.items():
                if q not in c["filings"]: bad.append(f"{s} {lab} {q}: no filing behind it")
                if not words or step is not None and not -1 <= step <= 6: bad.append(f"{s} {lab} {q}: bad words or step")
        for q, t, link in c["say"]:
            if len(t) > QUOTE_MAX: bad.append(f"{s} {q}: quote over {QUOTE_MAX} characters")
            if link not in [l for _, l in c["filings"].get(q, [])]: bad.append(f"{s} {q}: quote is not linked to that quarter's filing")
        for v in c["filings"].values():
            for _, l in v:
                if not re.fullmatch(r"https://[\w./-]+\.pdf", l): bad.append(f"{s}: odd link {l}")
    return bad


def load(path=PATH):
    """The page's data, or None when there is no file. A file with something wrong in it stops here rather than reaching the page."""
    if not os.path.exists(path): return None
    with open(path, encoding="utf-8") as f: D = json.load(f)
    bad = problems(D)
    if bad: raise ValueError("monthly/prequarter.json: " + "; ".join(bad[:5]))
    return dict(asof=D["asof"], quarters=sorted({q for c in D["companies"] for q in c["filings"]}, key=order), companies=D["companies"])


def data_script(M):
    d = M.get("prequarter")
    return "" if not d else f'<script id="prequarter-data" type="application/json">{json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'


def view(M):
    """The PRE-QUARTER view inside the Monthly tab."""
    d = M.get("prequarter")
    if not d: return '<div class="subview" data-sub="mu-pre" hidden><div class="card rempty">No pre-quarter updates have been added yet.</div></div>'
    last = d["quarters"][-1]; n = sum(last in c["filings"] for c in d["companies"])
    return ('<div class="subview" data-sub="mu-pre" hidden>'
            f'<p class="munote">What {len(d["companies"])} companies file just after a quarter ends, before their results. {n} {"has" if n == 1 else "have"} filed for {html.escape(last)} so far.</p>'
            '<div class="fobar"><div class="urgrp" id="pq-groups"></div><label id="pq-quarters"></label></div><div id="pq-table"></div><div id="pq-co"></div>'
            '<details class="callblock"><summary>WHERE THIS COMES FROM</summary><ul><li>Each company’s own filing with the exchanges, read by hand; every quarter links to it. Figures are provisional and unaudited.</li>'
            '<li>FCNR(B) is foreign-currency money from Indians abroad. The RBI ran a special swap window for it from June to August 2026, which swelled September 2026 loans and deposits at the banks that used it. “Worked out” growth takes the amounts the bank disclosed off this year’s balance. A dash means the bank did not mention it, not that it had none.</li>'
            '<li>Banks count loans differently (gross or net), so compare growth, not size.</li><li>Staples companies give growth in words. The words are theirs; the shade only orders them from falling to twenties or more.</li>'
            '<li>HDFC Bank’s and Kotak’s CASA ratios are worked out. Federal Bank files no such update in the exchange list we read. Not investment advice.</li></ul></details></div>')


CSS = """
.pqg{display:flex;align-items:center;gap:8px;justify-content:flex-end}.pqg .pqb{position:relative;width:84px;height:9px;flex:none}.pqg .pqb i{position:absolute;top:0;height:9px;border-radius:0 2px 2px 0}.pqg>span:last-child{min-width:46px;text-align:right}.pqkey{display:flex;gap:16px;flex-wrap:wrap;margin:6px 0 10px;font-size:12px;color:var(--mut)}.pqkey i{display:inline-block;width:14px;height:9px;margin-right:5px}
.pqw{border-collapse:separate;border-spacing:2px;width:100%;max-width:1000px;margin:4px 0 14px;table-layout:fixed}.pqw th{font-size:11px;color:var(--mut);text-align:left;padding:3px 8px;font-weight:600}.pqw td{padding:6px 8px;font-size:12.5px;line-height:1.35;color:var(--ink);white-space:normal;text-align:left;border:0;vertical-align:top}.pqw th{white-space:normal}.pqw td:first-child{color:var(--mut);padding-left:0}.pqh{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;margin-top:18px}
@media(max-width:700px){.pqg .pqb{width:34px}.pqg{gap:5px}.pqw td,.pqw th{padding:5px 4px;font-size:11.5px}.pqw td:first-child{width:76px}}
"""

JS = r"""
/* ---------- pre-quarter updates ---------- */
(()=>{let P=null,grp='Banks',qs='latest',co=null;const $=i=>document.getElementById(i),key=q=>+q.slice(4)*4+ +q[1],E={Q1:'June',Q2:'September',Q3:'December',Q4:'March'},
 ql=q=>E[q.slice(0,2)]+' 20'+(+q.slice(4)-(q[1]==='4'?0:1)),sg=(v,d)=>(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(d==null?(Math.abs(v)<10?1:0):d),col=v=>v>0?'g':v<0?'r':'mut',
 num=(v,x)=>x.unit==='₹ cr'&&v>=1e5?'₹'+(v/1e5).toFixed(2)+' lakh cr':(x.unit[0]==='₹'?'₹':'')+Number(v).toLocaleString('en-IN',{minimumFractionDigits:x.dp,maximumFractionDigits:x.dp})+(x.unit==='%'?'%':x.unit==='₹ cr'?' cr':x.unit?' '+x.unit:''),
 val=(r,x)=>x.growth?(r[3]==='o'?'over ':'')+sg(r[0],x.dp)+'%':num(r[0],x),met=(c,k)=>c.metrics.find(m=>m.k===k),prev=q=>{const k=key(q)-1;return 'Q'+((k-1)%4+1)+'FY'+String(Math.floor((k-1)/4)).padStart(2,'0')},
 none='<span class="mut">–</span>',pc=(v,t)=>v==null?none:`<span style="color:var(--${col(v)})"${t?` title="${t}"`:''}>${sg(v)}%</span>`,at=(c,k,q)=>{const m=met(c,k);return m&&m.q[q]},gr=(c,k,q)=>{const m=met(c,k),r=m&&m.q[q];return !r?null:m.growth?r[0]:r[2]},
 qoq=(c,k,q)=>{const a=at(c,k,q),b=at(c,k,prev(q));return a&&b?(a[0]/b[0]-1)*100:null},last=c=>Object.keys(c.filings).sort((a,b)=>key(b)-key(a))[0],name=c=>`<button type="button" class="muco" data-pq="${escH(c.sym)}">${escH(c.name)}</button>`;
 function bar(v,adj,hi){if(v==null)return none;const w=x=>Math.max(0,Math.min(100,Math.abs(x)/hi*100)),a=adj?adj[0]:v,c=v<0?'r':'ac';return `<div class="pqg"><span class="pqb"><i style="left:0;width:${w(v)}%;background:var(--${c});opacity:${adj?.35:1}"></i>${adj?`<i style="left:0;width:${w(a)}%;background:var(--ac)"></i>`:''}</span>${pc(v)}</div>`}
 function spark(c){const m=met(c,c.head),Q=P.quarters,vs=Q.map(q=>gr(c,c.head,q)),hi=Math.max(10,...vs.filter(v=>v!=null).map(Math.abs)),w=14,H=22;return `<svg viewBox="0 0 ${Q.length*w} ${H}" width="${Q.length*w}" height="${H}" role="img" aria-label="Growth by quarter"><line x1="0" x2="${Q.length*w}" y1="${H-.5}" y2="${H-.5}" stroke="var(--line2)"/>${vs.map((v,i)=>v==null?'':`<rect x="${i*w+2}" width="${w-4}" y="${(H-1-Math.max(1,Math.abs(v)/hi*(H-2))).toFixed(1)}" height="${Math.max(1,Math.abs(v)/hi*(H-2)).toFixed(1)}" rx="1" fill="var(--${v<0?'r':'ac'})"><title>${ql(Q[i])}: ${sg(v)}%</title></rect>`).join('')}</svg>`}
 const tbl=(h,r)=>`<div class="tw mutab"><table><thead><tr>${h}</tr></thead><tbody>${r}</tbody></table></div>`;
 function words(c){const Q=P.quarters.filter(q=>c.lines.some(l=>l[1][q]));return `<table class="pqw"><thead><tr><th></th>${Q.map(q=>`<th>${ql(q)}</th>`).join('')}</tr></thead><tbody>${c.lines.map(l=>`<tr><td>${escH(l[0])}</td>${Q.map(q=>{const x=l[1][q];if(!x)return '<td class="mut">not given</td>';const s=x[1],bg=s==null?'var(--panel)':s<0?'color-mix(in srgb,var(--r) 24%,transparent)':`color-mix(in srgb,var(--g) ${s*8}%,var(--panel))`;return `<td style="background:${bg}">${escH(x[0])}</td>`}).join('')}</tr>`).join('')}</tbody></table>`}
 function table(){$('pq-groups').innerHTML=[...new Set(P.companies.map(c=>c.group))].map(g=>`<button type="button" class="fochip${g===grp?' on':''}" data-pqg="${escH(g)}" aria-pressed="${g===grp}">${escH(g).toUpperCase()}</button>`).join('');
  const st=grp==='Staples',all=P.companies.filter(c=>c.group===grp),Q=[...P.quarters].reverse().filter(q=>all.some(c=>c.filings[q]));if(qs!=='latest'&&!Q.includes(qs))qs='latest';
  $('pq-quarters').innerHTML=st?'':`Quarter <select id="pq-q">${['latest',...Q].map(q=>`<option value="${q}"${q===qs?' selected':''}>${q==='latest'?'Latest filed':ql(q)}</option>`).join('')}</select>`;
  if(st){$('pq-table').innerHTML='<div class="pqkey"><span>Expected growth on a year earlier, in the companies’ own words. Stronger green is faster; red is a fall.</span></div>'+all.map(c=>`<h3 class="fuh">${name(c)}</h3>${words(c)}`).join('');return}
  const at_=c=>qs==='latest'?last(c):qs,L=all.filter(c=>c.filings[at_(c)]||at(c,c.head,at_(c))).map(c=>({c,q:at_(c)}));L.sort((a,b)=>key(b.q)-key(a.q)||(gr(b.c,b.c.head,b.q)??-1e9)-(gr(a.c,a.c.head,a.q)??-1e9));
  const first=(c,q)=>`<td class="l">${name(c)}<div class="mut">${ql(q)}</div></td>`;
  if(grp==='Banks'||grp==='Lenders'){const bk=grp==='Banks',hi=Math.max(20,...L.flatMap(({c,q})=>['adv',bk?'dep':'disb'].map(k=>Math.abs(gr(c,k,q)||0)))),fc=L.some(({c,q})=>c.adj[q]);
   $('pq-table').innerHTML=(bk&&fc?'<div class="pqkey"><span><i style="background:var(--ac)"></i>Growth on a year earlier</span><span><i style="background:var(--ac);opacity:.35"></i>Of which the RBI’s one-off FCNR(B) window, where the bank gave it</span></div>':'')+tbl('<th class="l">COMPANY</th><th>LOANS, ON A YEAR EARLIER</th>'+(bk&&fc?'<th>WITHOUT FCNR(B)</th>':'')+'<th>ON LAST QUARTER</th>'+(bk?'<th>DEPOSITS, ON A YEAR EARLIER</th>'+(fc?'<th>WITHOUT FCNR(B)</th>':'')+'<th>ON LAST QUARTER</th><th>CASA RATIO</th>':'<th>LOANS PAID OUT, ON A YEAR EARLIER</th><th class="l">LOAN BOOK</th>'),
    L.map(({c,q})=>{const a=c.adj[q]||{},ad=k=>!fc?'':`<td>${a[k]?pc(a[k][0],a[k][1]?'Worked out from the amounts the bank disclosed':'Given by the bank'):c.adj[q]?'<span class="mut">not given</span>':none}</td>`,r=at(c,'casar',q);return `<tr>${first(c,q)}<td>${bar(gr(c,'adv',q),a.adv,hi)}</td>${bk?ad('adv'):''}<td>${pc(qoq(c,'adv',q))}</td>`+(bk?`<td>${bar(gr(c,'dep',q),a.dep,hi)}</td>${ad('dep')}<td>${pc(qoq(c,'dep',q))}</td><td>${r?r[0].toFixed(1)+'%'+(r[1]!=null?` <span class="mumon" style="color:var(--${col(Math.round((r[0]-r[1])*10))})">${sg(r[0]-r[1],1)} pts</span>`:''):none}</td>`:`<td>${bar(gr(c,'disb',q),null,hi)}</td><td class="l">${at(c,'adv',q)?num(at(c,'adv',q)[0],met(c,'adv')):none}</td>`)+'</tr>'}).join(''))}
  else{const hi=Math.max(20,...L.map(({c,q})=>Math.abs(gr(c,'rev',q)||0)));$('pq-table').innerHTML=tbl('<th class="l">COMPANY</th><th>SALES, ON A YEAR EARLIER</th>'+(grp==='Jewellers'?'':'<th>SALES</th>')+'<th>SAME-STORE</th><th>STORES</th><th>ADDED IN THE QUARTER</th><th class="l">SALES GROWTH BY QUARTER</th>',L.map(({c,q})=>{const s=at(c,'stores',q),p=at(c,'stores',prev(q)),v=at(c,'rev',q);return `<tr>${first(c,q)}<td>${bar(gr(c,'rev',q),null,hi)}</td>${grp==='Jewellers'?'':`<td>${v?num(v[0],{unit:'₹ cr',dp:0}):none}</td>`}<td>${pc(gr(c,'like',q))}</td><td>${s?s[0].toLocaleString('en-IN'):none}</td><td>${s&&p?sg(s[0]-p[0],0):none}</td><td class="l">${spark(c)}</td></tr>`}).join(''))}}
 function chart(box,x){const Q=P.quarters,s=x.q,W=Math.max(150,Math.floor(box.clientWidth)),H=104,T=8,B=16,line=x.unit==='%'&&!x.growth||x.k==='cust'||x.k==='stores',now=Q.map(q=>s[q]?s[q][0]:null),ago=Q.map(q=>s[q]?s[q][1]:null),ok=[...now,...ago].filter(v=>v!=null);let lo=Math.min(0,...ok),hi=Math.max(...ok);if(line){lo=Math.min(...ok);const p=(hi-lo)*.15||hi*.05;lo-=p;hi+=p}
  const y=v=>T+(hi-v)/((hi-lo)||1)*(H-T-B),bw=(W-4)/Q.length,cx=i=>2+(i+.5)*bw,path=a=>{let d='',pen=0;a.forEach((v,i)=>{if(v==null){pen=0;return}d+=(pen?'L':'M')+cx(i).toFixed(1)+' '+y(v).toFixed(1);pen=1});return d};let g=[.5,1].map(f=>{const v=lo+(hi-lo)*f;return `<line x1="2" x2="${W-2}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--line)"/>`}).join('')+`<line x1="2" x2="${W-2}" y1="${(line?H-B:y(0)).toFixed(1)}" y2="${(line?H-B:y(0)).toFixed(1)}" stroke="var(--line2)"/>`;
  if(line)g+=`<path d="${path(ago)}" fill="none" stroke="var(--ink)" stroke-width="1.2" stroke-dasharray="3 3"/><path d="${path(now)}" fill="none" stroke="var(--ac)" stroke-width="2"/>`+now.map((v,i)=>v==null?'':`<circle cx="${cx(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.5" fill="var(--ac)"/>`).join('');
  else Q.forEach((q,i)=>{if(now[i]!=null)g+=`<rect x="${(cx(i)-bw*.3).toFixed(1)}" width="${(bw*.6).toFixed(1)}" y="${Math.min(y(now[i]),y(0)).toFixed(1)}" height="${Math.max(1,Math.abs(y(now[i])-y(0))).toFixed(1)}" rx="1.5" fill="var(--${now[i]<0?'r':'ac'})"/>`;if(ago[i]!=null)g+=`<line x1="${(cx(i)-bw*.4).toFixed(1)}" x2="${(cx(i)+bw*.4).toFixed(1)}" y1="${y(ago[i]).toFixed(1)}" y2="${y(ago[i]).toFixed(1)}" stroke="var(--ink)" stroke-width="1.5"/>`});
  Q.forEach((q,i)=>{g+=`<text x="${cx(i).toFixed(1)}" y="${H-4}" fill="var(--mut)" font-size="9.5" text-anchor="middle">${ql(q).slice(0,3)+(W<220?'':' '+ql(q).slice(-2))}</text>`});box.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escH(x.label)} by quarter">${g}<rect class="yhit" width="${W}" height="${H}" fill="transparent"/></svg><div class="ytip" hidden></div>`;
  const hit=box.querySelector('.yhit'),tip=box.querySelector('.ytip'),move=e=>{const b=hit.getBoundingClientRect(),i=Math.max(0,Math.min(Q.length-1,Math.floor((e.clientX-b.left)/b.width*Q.length))),r=s[Q[i]];tip.hidden=false;tip.style.left=Math.min(W-140,Math.max(0,cx(i)+8))+'px';tip.innerHTML=`<b>${ql(Q[i])}</b>`+(r?`<div>${val(r,x)}</div>${r[1]!=null?`<div class="mut">a year earlier ${num(r[1],x)}</div>`:''}${r[2]!=null?`<div>${pc(r[2])}</div>`:''}${r[3]==='w'?'<div class="mut">worked out</div>':r[3]==='n'?'<div class="mut">from a later filing</div>':''}`:'<div class="mut">not filed</div>')};hit.onmousemove=move;hit.onmouseleave=()=>{tip.hidden=true};hit.ontouchstart=hit.ontouchmove=e=>move(e.touches[0])}
 function company(){const L=P.companies.filter(c=>c.group===grp),c=L.find(x=>x.sym===co)||L[0];co=c.sym;const Q=Object.keys(c.filings).sort((a,b)=>key(b)-key(a)),a=Object.keys(c.adj)[0];
  $('pq-co').innerHTML=`<div class="pqh" id="pq-top"><label>Company <select id="pq-pick">${L.map(x=>`<option value="${escH(x.sym)}"${x===c?' selected':''}>${escH(x.name)}</option>`).join('')}</select></label>${c.metrics.some(m=>Object.values(m.q).some(r=>r[1]!=null))?'<span class="mukey"><i style="background:var(--ac)"></i>The quarter</span><span class="mukey"><i style="background:var(--ink);height:2px;vertical-align:3px"></i>A year earlier</span>':''}</div>
   ${c.metrics.length?`<div class="mugrid">${c.metrics.map((x,i)=>{const k=Object.keys(x.q).sort((m,n)=>key(n)-key(m))[0],r=x.q[k],ch=x.growth||r[1]==null&&r[2]==null?'':x.unit==='%'?`<span style="color:var(--${col(x.k==='cof'?r[1]-r[0]:r[0]-r[1])})">${sg(r[0]-r[1],x.dp)} pts</span>`:pc(r[2]);return `<div class="mubox"><div class="muh"><b>${escH(x.label)}</b><span class="mut">${ql(k).slice(0,3)+' '+ql(k).slice(-2)}</span></div><div class="mun">${val(r,x)}${ch.replace('<span style="','<span style="font-size:11.5px;margin-left:6px;')}</div><div class="ycbox" style="min-height:0" id="pq-c${i}"></div></div>`}).join('')}</div>`:''}
   ${c.lines.length&&c.group!=='Staples'?words(c):''}${c.notes.map(n=>`<p class="munote">${escH(n)}</p>`).join('')}
   <h3 class="fuh">What management said</h3>${c.say.length?'<ul class="musay">'+[...new Set(c.say.map(s=>s[0]))].map(q=>{const s=c.say.filter(x=>x[0]===q);return `<li><div><b>${ql(q)}</b><br><a href="${escH(s[0][2])}" target="_blank" rel="noopener">Filing ↗</a></div><div>${s.map(x=>'“'+escH(x[1])+(/[.!?]$/.test(x[1])?'':' …')+'”').join('<br>')}</div></li>`}).join('')+'</ul>':'<p class="munote">This company files only its numbers, without comments.</p>'}
   <h3 class="fuh">Filings</h3><div class="mufil">${Q.map(q=>c.filings[q].map(f=>`<a href="${escH(f[1])}" target="_blank" rel="noopener">${ql(q)} ↗</a>`).join('')).join('')}</div>`;c.metrics.forEach((x,i)=>chart($('pq-c'+i),x))}
 function draw(){const el=$('prequarter-data');if(!P){if(!el)return;P=JSON.parse(el.textContent)}const v=document.querySelector('#p-monthly > .subview[data-sub="mu-pre"]');if(v&&!v.hidden&&$('pq-table')){table();company()}}
 document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('.tab[data-t="monthly"],#p-monthly .subtab,[data-pqg],[data-pq]');if(!t)return;if(t.dataset.pqg){grp=t.dataset.pqg;co=null;draw();return}if(t.dataset.pq){co=t.dataset.pq;company();$('pq-top').scrollIntoView({block:'start'});return}setTimeout(draw)});
 document.addEventListener('change',e=>{if(e.target.id==='pq-q'){qs=e.target.value;table()}if(e.target.id==='pq-pick'){co=e.target.value;company()}});window.addEventListener('resize',()=>{if(P)draw()})})();
"""
