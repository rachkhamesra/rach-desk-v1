"""Monthly business updates: what listed companies file each month (volumes, orders, premiums), with their own words and the filing each number came from.

`monthly/data.json` is written by hand from the filings (the daily build cannot reach them); see `monthly/HOWTO.md`. Nothing is filled in: a month a company did not file is absent.
A month is [value, year-ago value or None, growth on a year earlier in % or None, flag]; flag "w" means worked out from other filed figures, "n" taken from the next month's filing.
"""
import html, json, os, re

import numpy as np

import prequarter

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monthly", "data.json")
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
START = "2026-01"                          # the series shown; an earlier month in the file only completes a quarter
LEVEL = {("FINOPB", "dep")}                # a balance, so a quarter is its latest month, not a sum
DIRECT = {"IEX"}                           # revenue is a fee on each unit, so volume gives revenue; Angel One has its own sum below. No other company gets an estimate
MAX_MISS, MIN_TESTS = 4.0, 5               # a revenue estimate is shown only when past ones missed by 4% or less on average, over at least five quarters, and by under half of what repeating the last quarter did
QUOTE_MAX = 420


def quarter(m):
    """'2026-12' -> 'Q3FY27'"""
    y, mo = map(int, m.split("-")); return f"Q{(mo - 4) % 12 // 3 + 1}FY{(y + (mo > 3)) % 100:02d}"


def quarter_months(q):
    n, fy = int(q[1]), 2000 + int(q[4:]); return [f"{fy - (n < 4)}-{(3 * n + i) % 12 + 1:02d}" for i in range(3)]


def shift(q, by):
    k = (int(q[4:]) * 4 + int(q[1]) - 1) + by; return f"Q{k % 4 + 1}FY{k // 4:02d}"


def _last_year(m): return f"{int(m[:4]) - 1}{m[4:]}"


def value(series, m):
    """A month's figure, from that month's filing or, for a year back, from the year-ago figure filed a year later."""
    if m in series: return series[m][0]
    r = series.get(f"{int(m[:4]) + 1}{m[4:]}")
    if not r: return None
    return r[1] if r[1] is not None else r[0] / (1 + r[2] / 100) if r[2] is not None else None


def quarter_total(series, q):
    v = [value(series, m) for m in quarter_months(q)]; return None if any(x is None for x in v) else sum(v)


def so_far(series, q, level=False):
    """The quarter's filed months against the same months a year earlier."""
    ms = [m for m in quarter_months(q) if m in series]
    if not ms: return None
    if level: ms = ms[-1:]
    now = sum(series[m][0] for m in ms); ago = [value(series, _last_year(m)) for m in ms]
    return dict(months=ms, now=now, yoy=None if any(a is None for a in ago) else round((now / sum(ago) - 1) * 100, 1))


def projected(series, q):
    """(the quarter's total, months assumed). A month not filed yet is assumed to grow at the pace of the filed ones."""
    got = so_far(series, q); missing = [m for m in quarter_months(q) if m not in series]
    if not got: return None, missing
    if not missing: return got["now"], []
    base = [value(series, _last_year(m)) for m in missing]
    if got["yoy"] is None or any(b is None for b in base): return None, missing
    return got["now"] + sum(base) * (1 + got["yoy"] / 100), missing


def revenue_estimate(series, rev, q):
    """Revenue for quarter q = the last reported quarter's revenue per unit x this quarter's volume, with how the same sum would have done before."""
    tests = []
    for t in sorted(rev, key=lambda k: (k[4:], k[1])):
        p = shift(t, -1); a, b = quarter_total(series, t), quarter_total(series, p)
        if p in rev and a and b: tests.append(dict(q=t, est=round(rev[p] * a / b), actual=rev[t], miss=round((rev[p] * a / b / rev[t] - 1) * 100, 1), naive=round((rev[p] / rev[t] - 1) * 100, 1)))
    if not tests: return None
    mean = lambda k: sum(abs(t[k]) for t in tests) / len(tests)
    out = dict(tests=tests, miss=round(mean("miss"), 1), naive=round(mean("naive"), 1), ok=len(tests) >= MIN_TESTS and mean("miss") <= MAX_MISS and mean("miss") < mean("naive") / 2)
    p = shift(q, -1); base = quarter_total(series, p); vol, assumed = projected(series, q)
    if out["ok"] and q not in rev and p in rev and base and vol: out.update(est=round(rev[p] * vol / base), assumed=assumed)
    else: out["ok"] = False
    if not out["ok"]:
        out["why"] = (f"only {len(tests)} past quarters to test it on" if len(tests) < MIN_TESTS else f"volume alone missed by {out['miss']}% on average" if mean("miss") > MAX_MISS
                      else f"missed by {out['miss']}%, not much better than repeating the last quarter ({out['naive']}%)" if mean("miss") >= mean("naive") / 2 else "this quarter’s volume cannot be completed yet")
    return out


def angel_estimate(company, A, q):
    """Angel One: revenue from orders and the average client funding book (least squares on the reported quarters), EBITDA margin from that revenue less the average cost of the last four quarters."""
    Q, O, B, R, E = (A[k] for k in ("quarters", "orders", "book", "rev", "ebitda")); cost = [r - e for r, e in zip(R, E)]
    fit = lambda n: np.linalg.lstsq(np.array([[1, O[i], B[i]] for i in range(n)], float), np.array(R[:n], float), rcond=None)[0]
    def guess(n, orders, book):
        r = float(fit(n) @ [1, orders, book]); c = sum(cost[n - 4:n]) / 4; return r, (r - c) / r * 100
    tests = []
    for i in range(4, len(Q)):
        r, m = guess(i, O[i], B[i]); act = E[i] / R[i] * 100
        tests.append(dict(q=Q[i], rev=round(r), rev_act=R[i], margin=round(m, 1), margin_act=round(act, 1), rev_miss=round((r / R[i] - 1) * 100, 1), margin_miss=round(m - act, 1), same=round(E[i - 1] / R[i - 1] * 100 - act, 1)))
    out = dict(tests=tests, q=q, cost=round(sum(cost[-4:]) / 4), quarters=[dict(q=k, rev=r, margin=round(e / r * 100, 1)) for k, r, e in zip(Q, R, E)])
    s = {m["k"]: m["months"] for m in company["metrics"]}; ms = [m for m in quarter_months(q) if m in s["orders"]]
    if q in Q or Q[-1] != shift(q, -1) or not ms: return out
    o = sum(s["orders"][m][0] for m in ms) / len(ms) * 3; b = sum(s["book"][m][0] for m in ms) / len(ms); r, m = guess(len(Q), o, b)
    wr, wm = max(abs(t["rev_miss"]) for t in tests), max(abs(t["margin_miss"]) for t in tests)
    out.update(est=dict(rev=round(r), lo=round(r * (1 - wr / 100)), hi=round(r * (1 + wr / 100)), margin=round(m, 1), mlo=round(m - wm), mhi=round(m + wm), ebitda=round(r * m / 100), orders=round(o, 1), book=round(b, 1)), months=ms, assumed=[x for x in quarter_months(q) if x not in ms])
    return out


def problems(D):
    """Everything wrong with the data file, in words; empty when it is fine."""
    bad = []
    for c in D["companies"]:
        keys = {m["k"] for m in c["metrics"]}
        if c["head"] not in keys: bad.append(f"{c['sym']}: headline {c['head']} is not one of its figures")
        for m in c["metrics"]:
            for k, r in m["months"].items():
                w = f"{c['sym']} {m['k']} {k}"
                if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", k): bad.append(w + ": bad month")
                if not isinstance(r[0], (int, float)) or r[0] <= 0: bad.append(w + ": no value")
                if r[1] and abs((r[0] / r[1] - 1) * 100 - r[2]) > .06: bad.append(w + ": growth does not match its two figures")
                if k >= START and k not in c["filings"] and not (len(r) > 3): bad.append(w + ": no filing behind it")
        for k, t, link in c["say"]:
            if len(t) > QUOTE_MAX: bad.append(f"{c['sym']} {k}: quote over {QUOTE_MAX} characters")
            if link not in [l for _, l in c["filings"].get(k, [])]: bad.append(f"{c['sym']} {k}: quote is not linked to that month's filing")
        for v in c["filings"].values():
            for _, l in v:
                if not re.fullmatch(r"https://[\w./-]+\.pdf", l): bad.append(f"{c['sym']}: odd link {l}")
    return bad


def load(path=PATH):
    """The page's data, or None when there is no file. A file with something wrong in it stops here rather than reaching the page."""
    if not os.path.exists(path): return None
    with open(path, encoding="utf-8") as f: D = json.load(f)
    bad = problems(D)
    if bad: raise ValueError("monthly/data.json: " + "; ".join(bad[:5]))
    latest = max(m for c in D["companies"] for x in c["metrics"] for m in x["months"]); q = quarter(latest); out = []
    for c in D["companies"]:
        s = next(m for m in c["metrics"] if m["k"] == c["head"])["months"]
        d = {k: c[k] for k in ("sym", "name", "sector", "head", "notes", "say", "filings")}
        d["metrics"] = [dict(m, months={k: v for k, v in m["months"].items() if k >= START}) for m in c["metrics"]]
        d["last"] = max(s); d["qtd"] = so_far(s, q, (c["sym"], c["head"]) in LEVEL)
        if c["sym"] in DIRECT and c.get("rev"): d["est"] = revenue_estimate(s, c["rev"], q)
        out.append(d)
    a = next((c for c in D["companies"] if c["sym"] == "ANGELONE"), None)
    return dict(asof=D["asof"], latest=latest, quarter=q, companies=out, angel=angel_estimate(a, D["angel"], q) if a and D.get("angel") else None)


def data_script(M):
    d = M.get("monthly")
    return "" if not d else f'<script id="monthly-data" type="application/json">{json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'


def tab(M, subtabs):
    d = M.get("monthly"); head = '<h2>Monthly updates</h2>'
    if not d: return head + '<div class="card rempty">No monthly updates have been added yet.</div>'
    n = len(d["companies"]); y, m = d["latest"].split("-")
    opts = "".join(f'<option value="{html.escape(c["sym"])}">{html.escape(c["name"])}</option>' for c in sorted(d["companies"], key=lambda c: c["name"]))
    return (head + f'<div class="subl">{n} companies that report business numbers every month, since January 2026 · latest month {MON[int(m) - 1]} {y}</div>'
            + subtabs([("mu-all", "ALL COMPANIES"), ("mu-one", "ONE COMPANY"), ("mu-qtr", "THIS QUARTER"), ("mu-pre", "PRE-QUARTER")])
            + '<div class="subview" data-sub="mu-all"><div class="fobar"><div class="urgrp" id="mu-chips"></div></div><div id="mu-table"></div><h3 class="fuh">What they said last</h3><div id="mu-said"></div></div>'
            + f'<div class="subview" data-sub="mu-one" hidden><div class="hctl"><label>Company <select id="mu-pick">{opts}</select></label><span id="mu-key" class="ylegendrow"></span></div><div id="mu-co"></div></div>'
            + '<div class="subview" data-sub="mu-qtr" hidden><div id="mu-angel"></div><div id="mu-iex"></div><h3 class="fuh">Every company, quarter so far</h3><div id="mu-qtd"></div></div>' + prequarter.view(M)
            + '<details class="callblock"><summary>WHERE THE MONTHLY NUMBERS COME FROM</summary><ul><li>Each company’s own monthly filing with the exchanges, read by hand from the PDF; every month links to it. Figures are provisional and unaudited.</li>'
              '<li>A month a company did not file is left blank. Growth is on the same month a year earlier, as restated in the latest filing.</li><li>Quotes are word for word. Companies that file only a table (Maruti, NMDC, Bajaj Auto, Ashok Leyland, Bajaj Finserv, Bharat Coking Coal) have none.</li>'
              '<li>Revenue is estimated only for Angel One and IEX, which earn a fee on each order or unit. Estimates are arithmetic on past quarters, not forecasts by the companies. Not investment advice.</li></ul></details>')


CSS = """
.mugrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px;margin:10px 0 14px}.mubox{background:var(--panel);border-top:1px solid var(--line2);padding:9px 11px;min-width:0;position:relative}.mubox .muh{display:flex;justify-content:space-between;gap:8px;font-size:12px}
.mubox .mun{font-size:17px;font-weight:700;font-variant-numeric:tabular-nums}.mubox .mun span{font-size:11.5px;font-weight:600;margin-left:6px}.mubox svg{display:block;width:100%;height:auto}.mubox .muh .mut{white-space:nowrap}.mumon{display:inline-block;min-width:44px;margin-left:8px}.mutab td{padding-top:8px;padding-bottom:8px}.mutab td svg{display:block}#mu-chips{flex-wrap:wrap}#mu-chips .fochip{white-space:nowrap}.mutab td,.mutab th{white-space:nowrap}.mutab td.muwrap{white-space:normal;min-width:190px;max-width:340px}
.muco{background:none;border:0;padding:0;color:var(--ink);font:700 12.5px var(--sans);cursor:pointer;text-align:left}.muco:hover{text-decoration:underline}.musay{list-style:none;margin:0;padding:0;max-width:980px}.musay li{display:grid;grid-template-columns:150px minmax(0,1fr);gap:4px 14px;padding:9px 0;border-top:1px solid var(--line);font-size:13px;line-height:1.5}
.musay li:first-child{border-top:0}.musay a{color:var(--mut)}.mukey i{display:inline-block;width:10px;height:10px;margin-right:5px;vertical-align:-1px}.munote{color:var(--mut);font-size:12px;line-height:1.5;margin:4px 0;max-width:980px}.mufil{line-height:2;font-size:12px}.mufil a{color:var(--mut);margin-right:10px}
@media(max-width:700px){.mugrid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.mubox{padding:8px}.mubox .mun{font-size:15px}.mubox .mun span{display:block;margin:0}.musay li{grid-template-columns:1fr}.mutab .muhide{display:none}.mutab td,.mutab th{padding-left:6px;padding-right:6px}.mutab .mumon{display:block;margin:0;min-width:0}.mutab td .muco{white-space:normal}.mutab th{white-space:normal}}
"""

JS = r"""
/* ---------- monthly business updates ---------- */
(()=>{let MU=null,sector='All',co='ANGELONE';const $=i=>document.getElementById(i),MN='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '),
 ml=m=>MN[+m.slice(5)-1]+' '+m.slice(2,4),sg=v=>v==null?'–':(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(Math.abs(v)<10?1:0)+'%',cl=v=>v==null||v===0?'mut':v>0?'pos':'neg',pct=v=>`<span class="${cl(v)}" style="color:var(--${v==null||v===0?'mut':v>0?'g':'r'})">${sg(v)}</span>`,
 full=(v,x)=>v==null?'–':(x.unit[0]==='₹'?'₹':'')+Number(v).toLocaleString('en-IN',{minimumFractionDigits:x.dp,maximumFractionDigits:x.dp}),unit=x=>x.unit&&x.unit!=='%'?' '+(x.unit==='₹/t'?'a tonne':x.unit==='₹/unit'?'a unit':x.unit.replace('₹ ','')):x.unit,chg=(x,r)=>x.unit!=='%'?(r[2]==null?'':pct(r[2])):r[1]==null?'':`<span style="color:var(--${r[0]>r[1]?'g':r[0]<r[1]?'r':'mut'})">${r[0]>r[1]?'+':r[0]<r[1]?'−':''}${Math.abs(r[0]-r[1]).toFixed(1)} pts</span>`,
 short=(v,x)=>x.dp===0&&v>=1e5?(x.unit[0]==='₹'?'₹':'')+(v/1e5).toFixed(v>=1e6?1:2)+' lakh':full(v,x),head=c=>c.metrics.find(m=>m.k===c.head);
 function spark(c){const s=head(c).months,ms=span(),w=6,H=22,vs=ms.map(m=>s[m]?s[m][2]:null),hi=Math.max(10,...vs.filter(v=>v!=null).map(Math.abs));
  return `<svg viewBox="0 0 ${ms.length*w} ${H}" width="${ms.length*w*1.25}" height="20" preserveAspectRatio="none" role="img" aria-label="Growth on a year earlier, by month"><line x1="0" x2="${ms.length*w}" y1="${H/2}" y2="${H/2}" stroke="var(--line2)" stroke-width=".7"/>${vs.map((v,i)=>v==null?'':`<rect x="${i*w+1}" width="${w-2}" y="${(v>0?H/2-v/hi*H/2:H/2).toFixed(1)}" height="${Math.max(.8,Math.abs(v)/hi*H/2).toFixed(1)}" fill="var(--${v>=0?'g':'r'})"><title>${ml(ms[i])}: ${sg(v)}</title></rect>`).join('')}</svg>`}
 function span(){const a=[];let y=2026,m=1;for(;;){const k=y+'-'+String(m).padStart(2,'0');a.push(k);if(k>=MU.latest)break;m++;if(m>12){m=1;y++}}return a}
 const name=c=>`<button type="button" class="muco" data-mu="${escH(c.sym)}">${escH(c.name)}</button>`,tbl=(h,r)=>`<div class="tw mutab"><table><thead><tr>${h}</tr></thead><tbody>${r}</tbody></table></div>`;
 function all(){const secs=['All',...new Set(MU.companies.map(c=>c.sector))];$('mu-chips').innerHTML=secs.map(s=>`<button type="button" class="fochip${s===sector?' on':''}" data-musec="${escH(s)}" aria-pressed="${s===sector}">${escH(s).toUpperCase()}</button>`).join('');
  const L=MU.companies.filter(c=>sector==='All'||c.sector===sector),g=c=>{const v=head(c).months[c.last][2];return v==null?-1e9:v};L.sort((a,b)=>g(b)-g(a));
  $('mu-table').innerHTML=tbl('<th class="l">COMPANY</th><th class="l muhide">REPORTS</th><th>LATEST MONTH</th><th>ON A YEAR EARLIER</th><th class="l">GROWTH BY MONTH</th><th>'+MU.quarter+' SO FAR</th>',L.map(c=>{const x=head(c),r=x.months[c.last];return `<tr><td class="l">${name(c)}</td><td class="l mut muhide">${escH(x.label)}</td><td><b>${short(r[0],x)}</b><span class="mut">${short(r[0],x).endsWith('lakh')?'':escH(unit(x))}</span> <span class="mut mumon">${ml(c.last)}</span></td><td>${pct(r[2])}</td><td class="l">${spark(c)}</td><td>${c.qtd?pct(c.qtd.yoy):'<span class="mut">–</span>'}</td></tr>`}).join(''));
  const Q=L.filter(c=>c.say.length).sort((a,b)=>b.say[0][0].localeCompare(a.say[0][0])||a.name.localeCompare(b.name));$('mu-said').innerHTML=Q.length?'<ul class="musay">'+Q.map(c=>{const s=c.say.filter(x=>x[0]===c.say[0][0]);return `<li><div>${name(c)}<br><a href="${escH(s[0][2])}" target="_blank" rel="noopener">${ml(s[0][0])} filing ↗</a></div><div>${s.map(x=>'“'+escH(x[1])+'”').join(' ')}</div></li>`}).join('')+'</ul>':'<div class="mut">None of these companies add comments to their numbers.</div>'}
 function chart(box,x){const ms=span(),s=x.months,W=Math.max(150,Math.floor(box.clientWidth)),H=104,L=2,R=2,T=8,B=16,line=x.unit==='%'||x.unit.startsWith('₹/')||x.k==='clients',now=ms.map(m=>s[m]?s[m][0]:null),ago=ms.map(m=>s[m]?s[m][1]:null),ok=[...now,...ago].filter(v=>v!=null);
  let lo=0,hi=Math.max(...ok);if(line){lo=Math.min(...ok);const p=(hi-lo)*.15||hi*.05;lo-=p;hi+=p}const y=v=>T+(hi-v)/(hi-lo)*(H-T-B),bw=(W-L-R)/ms.length,cx=i=>L+(i+.5)*bw;let g=[.5,1].map(f=>{const v=lo+(hi-lo)*f;return `<line x1="${L}" x2="${W-R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--line)"/>`}).join('')+`<line x1="${L}" x2="${W-R}" y1="${H-B}" y2="${H-B}" stroke="var(--line2)"/>`;
  const path=a=>{let d='',pen=0;a.forEach((v,i)=>{if(v==null){pen=0;return}d+=(pen?'L':'M')+cx(i).toFixed(1)+' '+y(v).toFixed(1);pen=1});return d};
  if(line){g+=`<path d="${path(ago)}" fill="none" stroke="var(--ink)" stroke-width="1.2" stroke-dasharray="3 3"/><path d="${path(now)}" fill="none" stroke="var(--ac)" stroke-width="2"/>`;const z=now.reduce((a,v,i)=>v==null?a:i,-1);if(z>=0)g+=`<circle cx="${cx(z).toFixed(1)}" cy="${y(now[z]).toFixed(1)}" r="3" fill="var(--ac)"/>`}
  else ms.forEach((m,i)=>{if(now[i]!=null)g+=`<rect class="mb" data-i="${i}" x="${(cx(i)-bw*.36).toFixed(1)}" width="${(bw*.72).toFixed(1)}" y="${y(now[i]).toFixed(1)}" height="${Math.max(1,H-B-y(now[i])).toFixed(1)}" rx="1.5" fill="var(--ac)"${s[m][3]==='w'?' fill-opacity=".55"':''}/>`;if(ago[i]!=null)g+=`<line x1="${(cx(i)-bw*.46).toFixed(1)}" x2="${(cx(i)+bw*.46).toFixed(1)}" y1="${y(ago[i]).toFixed(1)}" y2="${y(ago[i]).toFixed(1)}" stroke="var(--ink)" stroke-width="1.5"/>`});
  const ev=Math.ceil(ms.length/(W<200?2:4));ms.forEach((m,i)=>{if(i%ev===0)g+=`<text x="${cx(i).toFixed(1)}" y="${H-4}" fill="var(--mut)" font-size="9.5" text-anchor="${i?'middle':'start'}"${i?'':` dx="${(-bw*.4).toFixed(1)}"`}>${ml(m)}</text>`});
  box.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escH(x.label)} by month">${g}<rect class="yhit" x="0" y="0" width="${W}" height="${H}" fill="transparent"/></svg><div class="ytip" hidden></div>`;const hit=box.querySelector('.yhit'),tip=box.querySelector('.ytip'),bars=[...box.querySelectorAll('.mb')];
  const move=e=>{const q=hit.getBoundingClientRect(),i=Math.max(0,Math.min(ms.length-1,Math.floor((e.clientX-q.left)/q.width*ms.length))),r=s[ms[i]];bars.forEach(b=>b.style.opacity=+b.dataset.i===i?'':'.45');tip.hidden=false;tip.style.left=Math.min(W-140,Math.max(0,cx(i)+8))+'px';tip.innerHTML=`<b>${ml(ms[i])}</b>`+(r?`<div>${full(r[0],x)}${escH(unit(x))}</div>${r[1]!=null?`<div class="mut">a year earlier ${full(r[1],x)}</div>`:''}<div>${chg(x,r)}</div>${r[3]==='w'?'<div class="mut">worked out</div>':r[3]==='n'?'<div class="mut">from the next filing</div>':''}`:'<div class="mut">not filed</div>')};
  hit.onmousemove=move;hit.onmouseleave=()=>{tip.hidden=true;bars.forEach(b=>b.style.opacity='')};hit.ontouchstart=hit.ontouchmove=e=>move(e.touches[0])}
 function one(){const c=MU.companies.find(x=>x.sym===co)||MU.companies[0];$('mu-pick').value=c.sym;$('mu-key').innerHTML='<span class="mukey"><i style="background:var(--ac)"></i>This year</span><span class="mukey"><i style="background:var(--ink);height:2px;vertical-align:3px"></i>Same month a year earlier</span>';
  const fil=Object.keys(c.filings).sort().reverse();$('mu-co').innerHTML=`<div class="mugrid">${c.metrics.map((x,i)=>{const k=Object.keys(x.months).sort().pop(),r=x.months[k];return `<div class="mubox"><div class="muh"><b>${escH(x.label)}</b><span class="mut">${ml(k)}</span></div><div class="mun">${short(r[0],x)}${short(r[0],x).endsWith('lakh')?'':`<small class="mut">${escH(unit(x))}</small>`}<span>${chg(x,r)}</span></div><div class="ycbox" style="min-height:0" id="mu-c${i}"></div></div>`}).join('')}</div>${c.notes.map(n=>`<p class="munote">${escH(n)}</p>`).join('')}
   <h3 class="fuh">What management said</h3>${c.say.length?'<ul class="musay">'+[...new Set(c.say.map(s=>s[0]))].map(m=>{const s=c.say.filter(x=>x[0]===m);return `<li><div><b>${ml(m)}</b><br><a href="${escH(s[0][2])}" target="_blank" rel="noopener">Filing ↗</a></div><div>${s.map(x=>'“'+escH(x[1])+'”').join('<br>')}</div></li>`}).join('')+'</ul>':'<p class="munote">This company files only its numbers, without comments.</p>'}
   <h3 class="fuh">Filings</h3><div class="mufil">${fil.map(m=>c.filings[m].map(f=>`<a href="${escH(f[1])}" target="_blank" rel="noopener">${ml(m)} ↗</a>`).join('')).join('')}</div>`;c.metrics.forEach((x,i)=>chart($('mu-c'+i),x))}
 function qtr(){const A=MU.angel,xw=e=>Math.max(...e.tests.map(t=>Math.abs(t.miss))),cr=v=>'₹'+Number(v).toLocaleString('en-IN')+' cr',names=a=>a.map(m=>MN[+m.slice(5)-1]).join(', ');
  if(A&&A.est){const e=A.est,tile=(a,b,c,d)=>`<div class="alttile"><div class="mut">${a}</div><b>${b}</b><div>${c}</div><div class="mut">${d}</div></div>`,avg=k=>(A.tests.reduce((s,t)=>s+Math.abs(t[k]),0)/A.tests.length).toFixed(1),L=A.quarters[A.quarters.length-1];
   $('mu-angel').innerHTML=`<h3 class="fuh">Angel One, ${A.q}: what the monthly numbers point to</h3><div class="alttiles">${tile('Revenue, estimate','about '+cr(e.rev),`${cr(e.lo)} to ${cr(e.hi)}`,`${L.q} was ${cr(L.rev)}`)}${tile('EBITDA margin, estimate',`about ${e.margin.toFixed(0)}%`,`${e.mlo}% to ${e.mhi}%`,`${L.q} was ${L.margin}%`)}${tile('Orders',e.orders+' mn','for the full quarter',A.assumed.length?names(A.months)+' filed; '+names(A.assumed)+' assumed at their average':'all three months filed')}${tile('Client funding book','₹'+e.book+' bn','average',A.assumed.length?names(A.months)+' filed':'all three months filed')}</div>
   <p class="munote">Revenue follows orders and the funding book closely: past estimates missed by ${avg('rev_miss')}% on average. The margin is much looser, because it depends on how much is spent on winning clients, which the monthly filing does not show. It missed by ${avg('margin_miss')} points on average, against ${avg('same')} for simply repeating the last quarter, over only ${A.tests.length} quarters. Treat the range, not the middle, as the answer.</p>
   ${tbl('<th class="l">QUARTER</th><th>REVENUE, ESTIMATE</th><th>ACTUAL</th><th>MISS</th><th>EBITDA MARGIN, ESTIMATE</th><th>ACTUAL</th><th>MISS, POINTS</th>',[...A.tests].reverse().map(t=>`<tr><td class="l">${t.q}</td><td>${cr(t.rev)}</td><td>${cr(t.rev_act)}</td><td>${t.rev_miss>0?'+':'−'}${Math.abs(t.rev_miss).toFixed(1)}%</td><td>${t.margin.toFixed(1)}%</td><td>${t.margin_act.toFixed(1)}%</td><td>${t.margin_miss>0?'+':'−'}${Math.abs(t.margin_miss).toFixed(1)}</td></tr>`).join(''))}
   <details class="callblock"><summary>HOW IT IS WORKED OUT</summary><p class="munote">Revenue is a straight-line fit of reported revenue on the quarter’s orders and average funding book. EBITDA is that revenue less the average operating cost of the last four quarters (${cr(A.cost)}). Each past quarter above was estimated using only the quarters before it. The ranges use the widest past miss. June quarters have cost more in both years on record.</p></details>`}
  const X=MU.companies.find(c=>c.est&&c.est.ok),xe=X&&X.est;$('mu-iex').innerHTML=xe?`<h3 class="fuh">${escH(X.name)}, ${MU.quarter}: what the monthly numbers point to</h3><div class="alttiles"><div class="alttile"><div class="mut">Revenue, estimate</div><b>about ${cr(xe.est)}</b><div>${cr(Math.round(xe.est*(1-xw(xe)/100)))} to ${cr(Math.round(xe.est*(1+xw(xe)/100)))}</div><div class="mut">${xe.tests[xe.tests.length-1].q} was ${cr(xe.tests[xe.tests.length-1].actual)}</div></div><div class="alttile"><div class="mut">Past estimates missed by</div><b>${xe.miss}%</b><div>on average, ${xe.tests.length} quarters</div><div class="mut">repeating the last quarter: ${xe.naive}%</div></div></div><p class="munote">The exchange earns a fee on each unit traded, so this is last quarter’s revenue per unit times this quarter’s volume${xe.assumed.length?`, with ${names(xe.assumed)} assumed to grow like the months filed`:''}. The range uses the widest past miss. The next quarter’s fees may differ.</p>`:'';
  const L=[...MU.companies].sort((a,b)=>(b.qtd&&b.qtd.yoy!=null?b.qtd.yoy:-1e9)-(a.qtd&&a.qtd.yoy!=null?a.qtd.yoy:-1e9));
  $('mu-qtd').innerHTML=tbl('<th class="l">COMPANY</th><th class="l">MONTHS FILED</th><th>'+MU.quarter+' SO FAR</th><th>ON A YEAR EARLIER</th>',L.map(c=>{const x=head(c),q=c.qtd;return `<tr><td class="l">${name(c)}<div class="mut">${escH(x.label)}</div></td><td class="l">${q?names(q.months):'<span class="mut">none yet</span>'}</td><td>${q?short(q.now,x)+(short(q.now,x).endsWith('lakh')?'':escH(unit(x))):'–'}</td><td>${q?pct(q.yoy):'–'}</td></tr>`}).join(''))}
 function drawMU(){const el=$('monthly-data');if(!MU){if(!el)return;MU=JSON.parse(el.textContent)}const v=[...document.querySelectorAll('#p-monthly > .subview')].find(x=>!x.hidden),k=v&&v.dataset.sub;k==='mu-one'?one():k==='mu-qtr'?qtr():all()}
 document.addEventListener('click',e=>{const t=e.target.closest&&e.target.closest('.tab[data-t="monthly"],#p-monthly .subtab,[data-musec],[data-mu]');if(!t)return;if(t.dataset.musec){sector=t.dataset.musec;all();return}if(t.dataset.mu){co=t.dataset.mu;document.querySelector('#p-monthly .subtab[data-sub="mu-one"]').click();window.scrollTo(0,0);return}setTimeout(drawMU)});
 document.addEventListener('change',e=>{if(e.target.id==='mu-pick'){co=e.target.value;one()}});window.addEventListener('resize',()=>{const p=$('p-monthly');if(p&&!p.hidden&&MU)drawMU()})})();
"""
