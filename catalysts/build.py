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
<style>
:root{{--bg:#fff;--fg:#1a1a1a;--mut:#666;--line:#e5e5e5;--card:#fafafa}}
@media(prefers-color-scheme:dark){{:root{{--bg:#191919;--fg:#efefef;--mut:#9c9c9c;--line:#303030;--card:#1f1f1f}}}}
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
.chip{{font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid var(--c);color:var(--c);white-space:nowrap}}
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


def eline(c):
    return (
        f'<tr><td style="padding:8px 0;border-top:1px solid #e5e5e5;font:14px/1.5 Arial,sans-serif">'
        f'<b>{e(c["company"])}</b> &middot; {e(c["title"])}<br>'
        f'<span style="color:#666;font-size:12px">{e(c["window"])}</span><br>{e(c["headline"])}</td></tr>'
    )


email = '<table width="100%" cellpadding="0" cellspacing="0" style="max-width:640px;margin:auto">'
email += f'<tr><td style="font:500 18px Arial,sans-serif;padding-bottom:6px">Pharma catalysts, week of {e(edition.isoformat())}</td></tr>'
for k in ["This week", "In progress now", "Overdue, check status", "Recently happened", "Next 30 days", "Next 90 days"]:
    if groups[k]:
        email += f'<tr><td style="font:500 13px Arial,sans-serif;color:#666;padding-top:14px">{e(k)}</td></tr>'
        email += "".join(eline(c) for c in groups[k])
email += '<tr><td style="font:12px Arial,sans-serif;color:#666;padding-top:16px">FY28E impacts. Derived figures are my arithmetic on management anchors, not company guidance.</td></tr></table>'
(ROOT / "out").mkdir(exist_ok=True)
(ROOT / "out" / "email.html").write_text(email, encoding="utf-8")
print("built", {k: len(v) for k, v in groups.items()})
