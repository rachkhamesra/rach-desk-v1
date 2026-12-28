"""The page's colours, in a dark and a light tone. Every colour on the page is one of the roles below.

Roles: bg/panel/inset/raise are surfaces (page, card, sunk, lifted); line/line2 are rules (quiet, strong); ink/ink2/mut are text; ac is the accent (links, selected
things); on is text placed on a filled colour. The rest are signals and chart series. hg/hr/hb fill table cells behind ordinary text."""

DARK = dict(g="#45c98a", r="#ee5a4c", am="#e8a93a", blue="#5aa9ff", vio="#b58cff", teal="#5fd0c0", pink="#ff8fc8", org="#ff8a50", yel="#ffd84d", lime="#c9d86a",
            slate="#6b7684", slate2="#9fb0c4", gry="#a3a39c", hg="#248a52", hr="#cd463c", hb="#3f83cc", shade="rgba(0,0,0,.82)", shadow="rgba(0,0,0,.7)")
LIGHT = dict(g="#107a58", r="#c0341f", am="#a04e00", blue="#1a5fc4", vio="#7b3fd0", teal="#007387", pink="#bd2269", org="#b04508", yel="#677000", lime="#5f6f00",
             slate="#76818e", slate2="#56677a", gry="#75756e", hg="#5cc690", hr="#f0938a", hb="#86b6ee", shade="rgba(20,18,14,.55)", shadow="rgba(40,34,24,.22)")

_KEYS = ("bg", "panel", "inset", "raise", "line", "line2", "ink", "ink2", "mut", "ac", "on")
def _s(values): return dict(zip(_KEYS, ("#" + v for v in values.split())))


TONES = {"dark": {**_s("0a0a0a 141414 101010 1d1d1c 262626 444440 f2f2ee cfcfc8 8f8f89 ffd17a 0a0a0a"), **DARK},
         "light": {**_s("f7f5f0 ffffff fbfaf6 ece9e1 e0dcd1 bdb7a8 1b1a17 45423b 676359 835400 ffffff"), **LIGHT}}


def css():
    """The two tones as custom properties. Dark is on :root, so the page is coloured even if the switch's script never runs."""
    block = lambda sel, m: f'{sel}{{color-scheme:{m};' + "".join(f"--{k}:{v};" for k, v in TONES[m].items()) + "}"
    return block(":root", "dark") + "\n" + block(':root[data-mode="light"]', "light")


# Runs in <head>, before anything is drawn, so the page never flashes in the wrong tone.
HEAD_JS = "(function(){var m;try{m=localStorage.getItem('desk-mode')}catch(e){}document.documentElement.dataset.mode=m==='light'?'light':'dark'})();"
BUTTON = ('<button type="button" id="thbtn" aria-label="Switch to light mode"><svg class="thsun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/>'
          '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
          '<svg class="thmoon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z"/></svg></button>')          # sun while dark, moon while light: the tone a click switches to


def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a, b):
    """WCAG contrast ratio of two hex colours."""
    x, y = sorted((_lum(a), _lum(b)), reverse=True); return (x + .05) / (y + .05)


def mix(a, b, share):
    """`share` of colour a over colour b, as color-mix(in srgb) draws it."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * share + int(b[i:i + 2], 16) * (1 - share)):02x}" for i in (1, 3, 5))
