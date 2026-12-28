import json, html, datetime, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent
data = json.loads((ROOT / "data" / "catalysts.json").read_text(encoding="utf-8"))
edition = datetime.date.fromisoformat(data["meta"]["edition_date"])
cats = data["catalysts"]
e = html.escape

BASIS = {
    "guided": ("Guided", "#257de0"),
    "derived": ("Derived", "#f47230"),
    "analyst": ("Analyst", "#6a4ce2"),
    "none": ("Not quantified", "#878787"),
}


def d(s):
    return datetime.date.fromisoformat(s)


def bucket(c):
    if c["status"] == "happened":
        return "Recently happened"
    s, en = d(c["date_start"]), d(c["date_end"])
    if en < edition:
        return "Overdue, check status"
    if s < edition:
        return "In progress now"
    if s <= edition + datetime.timedelta(days=7):
        return "This week"
    if s <= edition + datetime.timedelta(days=30):
        return "Next 30 days"
    if s <= edition + datetime.timedelta(days=90):
        return "Next 90 days"
    return "Later"


ORDER = ["This week", "In progress now", "Overdue, check status", "Recently happened", "Next 30 days", "Next 90 days", "Later"]
groups = {k: [] for k in ORDER}
for c in sorted(cats, key=lambda x: x["date_start"]):
    groups[bucket(c)].append(c)


def chip(b):
    label, col = BASIS[b]
    return f'<span class="chip" style="--c:{col}">{e(label)}</span>'


def card(c):
    rows = "".join(
        f'<tr><td class="m">{e(i["metric"])}</td><td>{e(i["text"])}</td><td>{chip(i["basis"])}</td></tr>'
        for i in c["impact"]
    )
    src = "; ".join(e(s) for s in c["sources"])
    return f"""<article class="card" data-co="{e(c['company'])}">
<div class="top"><span class="co">{e(c['company'])}</span><span class="when">{e(c['window'])}</span></div>
<h3>{e(c['title'])}</h3>
<p class="head">{e(c['headline'])}</p>
<p class="what">{e(c['what'])}</p>
<table>{rows}</table>
<p class="watch"><b>Watch:</b> {e(c['watch'])}</p>
<p class="src">Sources: {src}</p>
</article>"""


companies = sorted({c["company"] for c in cats})
opts = "".join(f'<option value="{e(x)}">{e(x)}</option>' for x in companies)
body = ""
for k in ORDER:
    if groups[k]:
        body += f"<h2>{e(k)}</h2>" + "".join(card(c) for c in groups[k])

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pharma catalyst tracker</title>
<script>if(location.search.indexOf('embed')>-1)document.documentElement.className='embed';</script>
<style>
:root{{--bg:#fff;--fg:#1a1a1a;--mut:#666;--line:#e5e5e5;--card:#fafafa}}
@media(prefers-color-scheme:dark){{:root{{--bg:#191919;--fg:#efefef;--mut:#9c9c9c;--line:#303030;--card:#1f1f1f}}}}
html.embed{{--bg:#0a0a0a;--fg:#f2f2ee;--mut:#8b8b86;--line:#262626;--card:#141414}}html.embed main{{max-width:none;padding-top:6px}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}
main{{max-width:780px;margin:0 auto;padding:20px 16px 60px}}
h1{{font-size:22px;font-weight:500;margin:0 0 4px}}h2{{font-size:16px;font-weight:500;margin:28px 0 8px;color:var(--mut)}}
h3{{font-size:16px;font-weight:500;margin:4px 0}}
.sub{{color:var(--mut);font-size:13px;margin:0 0 14px}}
select{{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}}
.top{{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--mut);flex-wrap:wrap}}
.co{{font-weight:500;color:var(--fg)}}.head{{margin:4px 0 6px}}.what{{color:var(--mut);font-size:13px;margin:0 0 8px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}td{{padding:4px 6px 4px 0;vertical-align:top;border-top:1px solid var(--line)}}
td.m{{width:70px;color:var(--mut)}}
.chip{{font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid var(--c);color:color-mix(in srgb,var(--c) 65%,var(--fg));white-space:nowrap}}
.watch,.src{{font-size:12px;margin:8px 0 0}}.src{{color:var(--mut)}}
</style></head><body><main>
<h1>Pharma catalyst tracker</h1>
<p class="sub">Edition {e(edition.isoformat())}. Large and mid-cap Indian pharma, FY28E impacts. Guided means management gave the number; derived means my arithmetic on their anchors. Not investment advice.</p>
<select id="co" aria-label="Filter by company"><option value="">All companies</option>{opts}</select>
{body}
</main>
<script>
document.getElementById('co').addEventListener('change',function(){{var v=this.value;document.querySelectorAll('.card').forEach(function(c){{c.style.display=(!v||c.dataset.co===v)?'':'none';}});}});
</script></body></html>"""

(ROOT / "index.html").write_text(page, encoding="utf-8")


# ---------- email (timeline layout) ----------
F = "Arial,sans-serif"
INK, MUTED, LINE, ACCENT = "#1b1f24", "#5f6670", "#e3e6ea", "#0f6b5c"
DIRS = {"pos": ("#13693f", "#e3f3ea", "#e3f3ea"), "neg": ("#a4281c", "#fde4e1", "#fde4e1"),
        "neu": ("#3d4a5c", "#e9edf2", "#e9edf2"), "none": ("#7a828d", "#ffffff", "#cfd3d9")}


def when(c):
    s, en = d(c["date_start"]), d(c["date_end"])
    if c["status"] == "happened" or s == en:
        return s.strftime("%-d %b")
    if s.year == en.year and s.month == en.month:
        return s.strftime("%b")
    if (en - s).days > 200:
        return s.strftime("%b %y") + "+"
    return f'{s.strftime("%b")}-{en.strftime("%b")}'


def echip(ch):
    fg, bg, bd = DIRS.get(ch.get("dir", "neu"), DIRS["neu"])
    b = ch.get("basis", "none")
    tag = "" if b == "none" else f' <span style="font-size:10px;font-weight:400;letter-spacing:.2px">&middot; {e(BASIS[b][0].lower())}</span>'
    return (f'<span style="display:inline-block;background:{bg};color:{fg};border:1px {"dashed" if ch.get("dir") == "none" else "solid"} {bd};'
            f'font:12px/1.3 {F};padding:2px 8px;border-radius:5px;margin:3px 4px 0 0"><b>{e(ch["metric"])}</b> {e(ch["text"])}{tag}</span>')


def chips_for(c):
    if c.get("chips"):
        return c["chips"]
    return [{"metric": i["metric"], "text": i["text"][:70], "basis": i["basis"], "dir": "none" if i["basis"] == "none" else "neu"} for i in c["impact"]]


def eline(c):
    chips = "".join(echip(ch) for ch in chips_for(c))
    return (f'<tr><td style="padding:9px 0;border-top:1px solid {LINE}"><table width="100%" cellpadding="0" cellspacing="0"><tr>'
            f'<td width="58" valign="top" style="font:600 12px {F};color:{ACCENT};padding-top:2px">{e(when(c))}</td>'
            f'<td valign="top"><div style="font:600 14px/1.35 {F};color:{INK}">{e(c["company"])} '
            f'<span style="font-weight:400">&middot; {e(c["title"])}</span></div><div style="padding-top:1px">{chips}</div></td></tr></table></td></tr>')


def ebar(label, v, vmax, color):
    w = max(round(v / vmax * 100), 1) if v else 0
    bar = ('<table width="100%" cellpadding="0" cellspacing="0"><tr>'
           + (f'<td width="{w}%" bgcolor="{color}" style="height:14px;font-size:0;line-height:0;border-radius:3px">&nbsp;</td>' if w else "")
           + '<td style="font-size:0">&nbsp;</td></tr></table>')
    note = "&#8377;0" if not v else f"+&#8377;{v:,} cr"
    return (f'<tr><td width="64" style="font:12px {F};color:{MUTED};padding:3px 8px 3px 0">{e(label)}</td><td style="padding:3px 0">{bar}</td>'
            f'<td width="84" align="right" style="font:600 12px {F};color:{INK};padding:3px 0 3px 8px;white-space:nowrap">{note}</td></tr>')


def ehero(h):
    vmax = max(v for blk in h["blocks"] for _, v in blk["rows"]) or 1
    colors = ["#0f6b5c", "#3b7dd8", "#a8641c"]
    blocks = ""
    for i, blk in enumerate(h["blocks"]):
        rows = "".join(ebar(l, v, vmax, colors[i % 3]) for l, v in blk["rows"])
        blocks += (f'<tr><td style="padding:12px 0 2px;font:600 13px {F};color:{INK}">{e(blk["name"])} '
                   f'<span style="font-weight:400;color:{MUTED};font-size:12px">{e(h["unit"])}</span></td></tr>'
                   f'<tr><td><table width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr>')
    return (f'<tr><td style="padding-top:12px"><table width="100%" cellpadding="0" cellspacing="0" bgcolor="#f7faf9" style="background:#f7faf9;border:1px solid {LINE};border-radius:8px">'
            f'<tr><td style="padding:14px 16px"><div style="font:700 11px {F};letter-spacing:1px;text-transform:uppercase;color:{ACCENT}">Biggest swing: {e(h["company"])}</div>'
            f'<div style="font:600 16px/1.35 {F};color:{INK};padding-top:4px">{e(h["headline"])}</div>'
            f'<table width="100%" cellpadding="0" cellspacing="0">{blocks}</table>'
            f'<div style="padding-top:10px;font:12px/1.5 {F};color:{MUTED}"><b>Derived.</b> {e(h["note"])}</div></td></tr></table></td></tr>')


def lpill(label, k):
    fg, bg, bd = DIRS[k]
    return (f'<span style="display:inline-block;background:{bg};color:{fg};border:1px {"dashed" if k == "none" else "solid"} {bd};font:600 10px {F};'
            f'padding:2px 7px;border-radius:9px;white-space:nowrap">{label}</span>')


def esection(name, n):
    return (f'<tr><td style="padding:20px 0 6px"><span style="font:700 11px {F};letter-spacing:1px;text-transform:uppercase;color:{ACCENT}">{e(name)}</span>'
            f' <span style="font:11px {F};color:{MUTED}">&middot; {n}</span></td></tr>')


quantified = sum(1 for c in cats if any(i["basis"] != "none" for i in c["impact"]))
inner = ehero(data["meta"]["hero"]) if data["meta"].get("hero") else ""
for k in ORDER:
    if groups[k]:
        inner += esection(k, len(groups[k])) + "".join(eline(c) for c in groups[k])
legend = " ".join([lpill("Tailwind", "pos"), lpill("Headwind", "neg"), lpill("Neutral", "neu"), lpill("Not quantified", "none")])
email = (f'<table width="100%" cellpadding="0" cellspacing="0" bgcolor="#f3f4f6" style="background:#f3f4f6"><tr><td align="center" style="padding:16px 8px">'
         f'<table width="100%" cellpadding="0" cellspacing="0" style="max-width:640px"><tr><td bgcolor="{ACCENT}" style="background:{ACCENT};border-radius:10px 10px 0 0;padding:18px 20px">'
         f'<div style="font:600 11px {F};letter-spacing:1px;color:#bfe3da;text-transform:uppercase">Pharma catalyst watch</div>'
         f'<div style="font:600 21px/1.25 {F};color:#ffffff;padding-top:4px">Week of {edition.strftime("%-d %b %Y")}</div>'
         f'<div style="font:13px/1.4 {F};color:#d6efe9;padding-top:4px">What could move revenue, EBITDA or PAT, in date order</div></td></tr>'
         f'<tr><td bgcolor="#ffffff" style="background:#ffffff;padding:6px 20px 18px;border-radius:0 0 10px 10px"><table width="100%" cellpadding="0" cellspacing="0">'
         f'<tr><td style="padding:12px 0 4px;font:12px/1.6 {F};color:{MUTED}">{legend}<br>Colour shows direction. The small tag shows the source: guided (management), derived (my arithmetic), analyst.<br>'
         f'{quantified} of {len(cats)} catalysts carry a number. FY28E unless stated.</td></tr>{inner}'
         f'<tr><td style="padding:16px 0 0;border-top:1px solid {LINE};font:11px/1.5 {F};color:{MUTED}">Derived figures are my arithmetic on management anchors at &#8377;{data["meta"]["fx_inr_per_usd"]} per $, not company guidance. '
         f'Analyst figures are broker or media estimates. Not investment advice.</td></tr></table></td></tr></table></td></tr></table>')
(ROOT / "out").mkdir(exist_ok=True)
(ROOT / "out" / "email.html").write_text(email, encoding="utf-8")
print("built", {k: len(v) for k, v in groups.items()})
