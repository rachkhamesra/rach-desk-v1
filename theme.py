"""The page's colour schemes, each in dark and light. Every colour on the page is one of the roles below, so a scheme is only a table of values.

Roles: bg/panel/inset/raise are surfaces (page, card, sunk, lifted); line/line2 are rules (quiet, strong); ink/ink2/mut are text; ac is the scheme's accent (links,
selected things); on is text placed on a filled colour. The signal colours (up, down, amber, chart series) are shared by all schemes, one set per mode, so green
and red mean the same thing in each. hg/hr/hb fill table cells behind ordinary text."""

DARK = dict(g="#45c98a", r="#ee5a4c", am="#e8a93a", blue="#5aa9ff", vio="#b58cff", teal="#5fd0c0", pink="#ff8fc8", org="#ff8a50", yel="#ffd84d", lime="#c9d86a",
            slate="#6b7684", slate2="#9fb0c4", gry="#a3a39c", hg="#248a52", hr="#cd463c", hb="#3f83cc", shade="rgba(0,0,0,.82)", shadow="rgba(0,0,0,.7)")
LIGHT = dict(g="#107a58", r="#c0341f", am="#a04e00", blue="#1a5fc4", vio="#7b3fd0", teal="#007387", pink="#bd2269", org="#b04508", yel="#677000", lime="#5f6f00",
             slate="#76818e", slate2="#56677a", gry="#75756e", hg="#5cc690", hr="#f0938a", hb="#86b6ee", shade="rgba(20,18,14,.55)", shadow="rgba(40,34,24,.22)")

_KEYS = ("bg", "panel", "inset", "raise", "line", "line2", "ink", "ink2", "mut", "ac", "on")
def _s(values): return dict(zip(_KEYS, ("#" + v for v in values.split())))


SCHEMES = {                                       # key: (name, one line on it, dark, light)
    "tape": ("Tape", "Black and gold; newsprint by day",
             _s("0a0a0a 141414 101010 1d1d1c 262626 444440 f2f2ee cfcfc8 8f8f89 ffd17a 0a0a0a"), _s("f7f5f0 ffffff fbfaf6 ece9e1 e0dcd1 bdb7a8 1b1a17 45423b 676359 835400 ffffff")),
    "harbour": ("Harbour", "Deep navy and ice blue",
                _s("0b1220 121c2e 0e1727 1b2940 22314a 3d5273 eaf1fb c3d0e2 8c9db7 7cd4f5 08101c"), _s("f2f6fa ffffff f8fafc e3ebf3 d6e0ea a9bacb 0f2137 35495f 536779 0b6288 ffffff")),
    "salmon": ("Salmon", "Financial-paper pink and teal",
               _s("1a1412 241c19 1e1715 302622 3a2e29 64514a f9ece2 dcc8bb a89386 7ccbd2 140f0d"), _s("fdf1e6 fff9f3 fff5ec f5e3d3 ecd6c3 c9ab93 2a1c15 5a4438 745a4c 0d5f6a ffffff")),
    "moss": ("Moss", "Forest green and brass",
             _s("0d1411 151f1a 111a16 1f2c25 26352d 465b50 ecf3ec c6d3c9 8b9d92 dcc76e 0a100d"), _s("f3f6f0 ffffff f9fbf7 e4ebe0 d8e1d3 aebcab 16231b 3b4b41 57685d 6a5a08 ffffff")),
    "plum": ("Plum", "Aubergine and orchid",
             _s("14101c 1d1729 181322 2a2239 322843 574872 f3eefb d2c7e3 9f92b6 e3aef2 120e19"), _s("f8f5fb ffffff fcfafd ece5f3 e2d9ec bfb0d0 231a33 4b3f5f 67597c 842b90 ffffff")),
}
DEFAULT, DEFAULT_MODE = "tape", "dark"


def values(scheme, mode):
    _, _, dark, light = SCHEMES[scheme]
    return {**dark, **DARK} if mode == "dark" else {**light, **LIGHT}


def css():
    """One block of custom properties per scheme and mode. The default is on :root, so the page is coloured even if the picker's script never runs."""
    block = lambda sel, s, m: f'{sel}{{color-scheme:{m};' + "".join(f"--{k}:{v};" for k, v in values(s, m).items()) + "}"
    return block(":root", DEFAULT, DEFAULT_MODE) + "\n" + "\n".join(block(f':root[data-scheme="{s}"][data-mode="{m}"]', s, m) for s in SCHEMES for m in ("dark", "light"))


# Runs in <head>, before anything is drawn, so the page never flashes in the wrong colours.
HEAD_JS = ("(function(){var d=document.documentElement,s,m;try{s=localStorage.getItem('desk-scheme');m=localStorage.getItem('desk-mode')}catch(e){}"
           "if(!/^(%s)$/.test(s||''))s='%s';if(!/^(dark|light|auto)$/.test(m||''))m='%s';d.dataset.pick=m;d.dataset.scheme=s;"
           "d.dataset.mode=m==='auto'?(window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches?'light':'dark'):m})();" % ("|".join(SCHEMES), DEFAULT, DEFAULT_MODE))


def picker():
    """The Colours button and its panel: light, dark or the device's setting, and one swatch row per scheme."""
    modes = "".join(f'<button type="button" class="thmode" data-pick="{k}">{lab}</button>' for k, lab in (("light", "Light"), ("dark", "Dark"), ("auto", "Auto")))
    def dots(s, m): v = values(s, m); return f'<span class="thsw" style="background:{v["bg"]};border-color:{v["line2"]}">' + "".join(f'<i style="background:{v[k]}"></i>' for k in ("ink", "ac", "g", "r")) + "</span>"
    rows = "".join(f'<button type="button" class="thscheme" data-scheme-pick="{k}"><span class="thnames"><b>{name}</b><small>{note}</small></span>{dots(k, "light")}{dots(k, "dark")}</button>' for k, (name, note, _, _) in SCHEMES.items())
    return (f'<div class="thwrap"><button type="button" id="thbtn" aria-expanded="false" aria-controls="thpanel">Colours</button>'
            f'<div id="thpanel" hidden><div class="thmodes" role="group" aria-label="Light or dark">{modes}</div><div role="group" aria-label="Colour scheme">{rows}</div></div></div>')


def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a, b):
    """WCAG contrast ratio of two hex colours."""
    x, y = sorted((_lum(a), _lum(b)), reverse=True); return (x + .05) / (y + .05)


def mix(a, b, share):
    """`share` of colour a over colour b, as color-mix(in srgb) draws it."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share)):02x}" for i in (1, 3, 5))
