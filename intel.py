"""The day's intelligence: what managements said on camera and what the press reported, written up as one short story per day.

StockScans is only reachable from a Claude session, not from the build, so a scheduled session writes one file per day, intel/days/YYYY-MM-DD.json, following
intel/DAILY_PROMPT.md. This module checks those files, writes the running store (intel/STORY.md) from them, and hands them to the Today page.

    python intel.py            check every day file and rewrite intel/STORY.md
    python intel.py --check    check only; fails if a file breaks a rule or STORY.md is out of date
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "intel")
STANCES = {"new": "NEW", "builds": "BUILDS ON", "against": "GOES AGAINST"}
EFFECTS = {"helped": "HELPED", "hurt": "HURT", "mixed": "MIXED"}
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LIMITS = {"headline": 130, "para": 620, "note": 420, "why": 260, "said": 260}       # characters: the page has to stay short enough to read


def _sources(items, where, bad):
    if not items: bad.append(f"{where}: needs at least one source")
    for s in items or []:
        if not (isinstance(s, list) and len(s) == 2 and s[0] and str(s[1]).startswith("https://")): bad.append(f"{where}: a source is [publisher, https link], got {s!r}")


def problems(days):
    """Every broken rule across the day files, oldest first. The rule that matters most: 'builds' and 'against' must name an earlier stored day on the same thread."""
    bad, seen = [], {}
    for d in sorted(days, key=lambda x: str(x.get("date", ""))):
        date = str(d.get("date", "")); at = f"{date or '?'}"
        def text(v, kind, where):
            if not isinstance(v, str) or not v.strip(): bad.append(f"{at} {where}: empty")
            elif len(v) > LIMITS[kind]: bad.append(f"{at} {where}: {len(v)} characters, the limit is {LIMITS[kind]}")
        if not DAY.match(date): bad.append(f"{at}: date must be YYYY-MM-DD"); continue
        text(d.get("headline"), "headline", "headline")
        if not 1 <= len(d.get("story") or []) <= 3: bad.append(f"{at} story: one to three paragraphs")
        for i, p in enumerate(d.get("story") or []): text(p, "para", f"story {i + 1}")
        today = {}
        for t in d.get("threads") or []:
            key = t.get("key", ""); where = f"thread {key or '?'}"
            if not re.match(r"^[a-z0-9-]+$", key): bad.append(f"{at} {where}: key must be lower-case words joined by hyphens")
            if key in today: bad.append(f"{at} {where}: listed twice")
            if not t.get("title"): bad.append(f"{at} {where}: needs a title")
            text(t.get("today"), "note", f"{where} today")
            if t.get("stance") not in STANCES: bad.append(f"{at} {where}: stance must be one of {', '.join(STANCES)}")
            elif t["stance"] == "new":
                if key in seen: bad.append(f"{at} {where}: marked new but first seen on {seen[key][0]}")
                if t.get("before"): bad.append(f"{at} {where}: a new thread has nothing before it")
            else:
                text(t.get("before"), "note", f"{where} before")
                if t.get("before_date") not in seen.get(key, []): bad.append(f"{at} {where}: before_date {t.get('before_date')} is not an earlier stored day on this thread ({', '.join(seen.get(key, [])) or 'none'})")
            if not t.get("industries"): bad.append(f"{at} {where}: name the industries it affects")
            _sources(t.get("src"), f"{at} {where}", bad); today[key] = 1
        for key in today: seen.setdefault(key, []).append(date)
        for x in d.get("industries") or []:
            if x.get("effect") not in EFFECTS: bad.append(f"{at} industry {x.get('name')}: effect must be one of {', '.join(EFFECTS)}")
            text(x.get("why"), "why", f"industry {x.get('name')}")
        for v in d.get("voices") or []:
            text(v.get("said"), "said", f"voice {v.get('sym')}")
            if not v.get("sym") or not v.get("company"): bad.append(f"{at} voice: needs sym and company")
            _sources(v.get("src"), f"{at} voice {v.get('sym')}", bad)
        for c in d.get("checks") or []: text(c, "note", "checks")
    dates = [d.get("date") for d in days]
    bad += [f"{x}: two files for one day" for x in sorted({x for x in dates if dates.count(x) > 1}, key=str)]
    return bad


def read(root=ROOT):
    """Every day file, oldest first. A file whose name and date differ is an error, not a guess."""
    out = []
    for path in sorted(glob.glob(os.path.join(root, "days", "*.json"))):
        with open(path, encoding="utf-8") as f: d = json.load(f)
        if os.path.basename(path) != f"{d.get('date')}.json": raise ValueError(f"{os.path.basename(path)} holds the date {d.get('date')}")
        out.append(d)
    return out


def threads(days):
    """[{key, title, latest, points: [(date, stance, today)]}], most recently touched first; within a day, in the order that day listed them."""
    T = {}
    for d in days:
        for i, t in enumerate(d.get("threads") or []):
            r = T.setdefault(t["key"], dict(key=t["key"], points=[])); r["title"] = t["title"]; r["latest"] = d["date"]; r["_i"] = i; r["industries"] = t["industries"]
            r["points"].append((d["date"], t["stance"], t["today"]))
    rows = sorted(T.values(), key=lambda r: r["_i"]); rows.sort(key=lambda r: r["latest"], reverse=True)
    return rows


def story_md(days, keep=30):
    """The running store as one readable file: every thread with its history, then the daily stories, newest first."""
    L = ["# The running story", "", "Written by `python intel.py` from `intel/days/*.json`. Do not edit by hand: change the day file and run it again.", "",
         f"{len(days)} days stored, {days[0]['date']} to {days[-1]['date']}." if days else "Nothing stored yet.", "", "## Threads", ""]
    for r in threads(days):
        L += [f"### {r['title']} (`{r['key']}`)", f"Affects: {', '.join(r['industries'])}", ""]
        L += [f"- **{date}, {STANCES[st].lower()}:** {txt}" for date, st, txt in reversed(r["points"])] + [""]
    L += ["## Day by day", ""]
    for d in list(reversed(days))[:keep]:
        L += [f"### {d['date']}: {d['headline']}", ""]
        for p in d["story"]: L += [p, ""]
        if d.get("industries"): L += [f"- {x['name']} ({EFFECTS[x['effect']].lower()}): {x['why']}" for x in d["industries"]] + [""]
        if d.get("checks"): L += ["Checked or set aside:"] + [f"- {c}" for c in d["checks"]] + [""]
    if len(days) > keep: L += [f"Older days are in `intel/days/`.", ""]
    return "\n".join(L).rstrip() + "\n"


def load(root=ROOT):
    """For the page: the valid days, oldest first. A broken file stops at the check in the daily run and in the tests, so here it only has to raise."""
    days = read(root); bad = problems(days)
    if bad: raise ValueError("; ".join(bad[:5]))
    return days


def main(argv):
    days = read(); bad = problems(days)
    for b in bad: print("  " + b)
    if bad: print(f"{len(bad)} problem{'s' if len(bad) != 1 else ''} in intel/days"); return 1
    path, text = os.path.join(ROOT, "STORY.md"), story_md(days)
    if "--check" in argv:
        same = os.path.exists(path) and open(path, encoding="utf-8").read() == text
        print("ok" if same else "intel/STORY.md is out of date: run python intel.py"); return 0 if same else 1
    with open(path, "w", encoding="utf-8") as f: f.write(text)
    print(f"{len(days)} days, {len(threads(days))} threads; wrote intel/STORY.md"); return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
