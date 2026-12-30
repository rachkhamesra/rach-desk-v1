"""The SECTORS tab's shell, and the condensed version of it on Today. The tab itself is drawn in the browser by assets/sector_ui.js from assets/sector_engine.js; see rotation.py for its data."""
import html, json, os
import rotation

HERE = os.path.dirname(os.path.abspath(__file__))
def _read(name):
    with open(os.path.join(HERE, "assets", name), encoding="utf-8") as f: return f.read()


CSS = _read("sector.css")
JS = _read("sector_engine.js") + _read("sector_ui.js")
VIEWS = [("overview", "OVERVIEW"), ("map", "ROTATION MAP"), ("rankings", "RANKINGS"), ("heatmap", "HEATMAP"), ("deep", "SECTOR PAGE"), ("history", "HISTORY"), ("pairs", "PAIRS"), ("record", "ALERT RECORD")]


def data_script(M):
    """The tab's own data, parsed only when the tab is first opened."""
    d = M.get("sector_data")
    return "" if not d else f'<script id="sector-data" type="application/json">{json.dumps(d, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'


def tab(M, subtabs):
    if not M.get("sector_data"): return "<h2>Sectors</h2><p class='desc'>The sector figures could not be prepared in this build. The rest of the site is not affected.</p>"
    view = lambda k, body: f'<div class="subview" data-sub="{k}"{"" if k == "overview" else " hidden"}>{body}</div>'
    player = '<div class="srplayer"><button type="button" class="srbtn srplay" aria-pressed="false">▶ Play</button><input type="range" class="srdate" min="0" max="1" step="1" aria-label="Date shown"><span class="srday"></span><span class="srzoom"><button type="button" class="srbtn" data-z="in" aria-label="Zoom in">+</button><button type="button" class="srbtn" data-z="out" aria-label="Zoom out">−</button><button type="button" class="srbtn" data-z="reset">Reset view</button><button type="button" class="srbtn srfull">Full screen</button></span></div>'
    return ('<h2>Sectors</h2><div class="subl">Which groups are gaining and losing ground, how broadly, and since when</div>' + subtabs(VIEWS)
            + '<p class="srwait">Working out the sector figures…</p><div class="srmain" hidden><details class="srctl" open><summary>Universe, benchmark and weighting</summary><div class="srglobal"></div></details><p class="srcover"></p>'
            + view("overview", '<div class="srpanels"></div><div class="srtwo"><div class="srmapslot"><div class="srmapbox"><div class="srmapbar"></div><div class="srplot"><svg></svg><div class="srtip" hidden></div></div>' + player + '</div></div>'
                   '<div class="sralbox"><div class="hd"><h3>What’s changing</h3><button type="button" class="srbtn srgear">Settings</button></div><div class="sralerts"></div></div></div>'
                   '<div class="srtslot"><div class="srtablebox"><div class="srtablebar"></div><div class="srtable"></div></div></div>')
            + view("map", '<div class="srmapslot2"></div>') + view("rankings", '<div class="srmovers"></div><div class="srtslot2"></div>')
            + view("heatmap", '<div class="srhopt"></div><div class="srcrumb"></div><div class="srheat"></div><div class="srlegend"></div>') + view("deep", '<div class="srdeep"></div>')
            + view("history", '<div class="srhistbar"></div><div class="srhist"></div><div class="srbump"></div>') + view("pairs", '<div class="srpair"></div>') + view("record", '<div class="srrec"></div>')
            + '</div><dialog class="srset"></dialog><dialog class="srdoc"></dialog>')


def spark(v, w=52, h=16):
    if len(v) < 3: return ""
    lo, hi = min(v), max(v); s = (hi - lo) or 1
    p = "L".join(f"{i / (len(v) - 1) * (w - 2) + 1:.1f} {h - 2 - (x - lo) / s * (h - 4):.1f}" for i, x in enumerate(v))
    return f'<svg class="srsp" width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true"><path d="M{p}" fill="none" stroke="var(--{"g" if v[-1] >= v[0] else "r"})" stroke-width="1.5"/></svg>'


PANELS = [("emerging", "Emerging leadership", "blue"), ("established", "Established leadership", "g"), ("losing", "Losing leadership", "am"), ("weak", "Persistent weakness", "r")]


def today(M):
    """Today's condensed sector section: the four leadership lists at the tab's standard settings, each sector opening its page."""
    L = M.get("sector_summary")
    if not L: return ""
    sg = lambda v, d=1: "–" if v is None else f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.{d}f}"; tone = lambda v: "" if not v else "g" if v > 0 else "r"; e = html.escape
    row = lambda x: (f'<tr><td class="l"><a class="srgo" href="#" data-sector="{e(x["sector"], quote=True)}">{e(x["sector"])}</a></td><td>{x["rank"]} <small class="{tone(x["up5"])}">{sg(x["up5"], 0)}</small></td>'
                     f'<td class="{tone(x["ex5"])}">{sg(x["ex5"])}</td><td>{x["b50"]:.0f}%</td><td>{spark(x["spark"])}</td></tr>')
    pan = "".join(f'<section class="srpan" style="--q:var(--{c})"><h3>{t}</h3>' + (f'<table><thead><tr><th class="l">Sector</th><th>Rank</th><th>Ex 5D</th><th>&gt;50</th><th></th></tr></thead>{"".join(map(row, L[k]))}</table>' if L[k] else '<p class="srnone">No sector meets every condition</p>') + '</section>' for k, t, c in PANELS)
    return (f'<section class="tdsec tdsr" id="td-sectors"><div class="tdsech"><h2>Sector rotation</h2><span class="mut">Strength against Nifty 50. Rank with places gained in 5 sessions, 5-session excess return, share of stocks above their 50DMA</span>'
            f'<a class="tdlink" data-go="sectors">ROTATION MAP, HEATMAP AND ALERTS →</a></div><div class="srpanels">{pan}</div></section>')
