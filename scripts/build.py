"""Build the SVG images used by the profile README.

Run:  python scripts/build.py
Needs: pip install fonttools brotli

Each SVG embeds a subset of the fonts it uses, so the type looks the same
on every device. Fonts are licensed under the SIL Open Font License 1.1.
Every image is built twice: a dark version and a "-light" version.
All motion is CSS, so visitors who turn off animation see still images.
"""

import base64
import io
import math
import random
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"
OUT = ROOT / "assets"

# Orb hues shared by both themes
AMBER, TEAL, VIOLET, ROSE_H, BLUE = "#F4B43A", "#22C3A6", "#7C6CFF", "#FF6F91", "#3B82F6"

THEMES = {
    "dark": dict(
        SUFFIX="", BG1="#0A1631", BG2="#0C2A3A", ORB=0.55,
        TEXT="#F2F6F5", MUTED="#A9BAC4", ACCENT="#F6C25B", ACCENT2="#8FE3D0",
        ROSE="#FF8E8E", LINE="#FFFFFF", LINE_OP=0.06, EDGE="#5D7F92",
        GF1=0.13, GF2=0.04, GS1=0.55, GS2=0.08, OUTLINE="#FFFFFF", OUTLINE_OP=0.0,
        SHADOW="#020814", SHADOW_OP=0.45, SHINE=0.16, INSET="#0B1C33", INSET_OP=0.35,
    ),
    "light": dict(
        SUFFIX="-light", BG1="#F3F5FB", BG2="#E6F1EF", ORB=0.42,
        TEXT="#0E2236", MUTED="#4E6272", ACCENT="#9C6500", ACCENT2="#13705F",
        ROSE="#B83A28", LINE="#0E2236", LINE_OP=0.06, EDGE="#9FB3BE",
        GF1=0.72, GF2=0.42, GS1=1.0, GS2=0.55, OUTLINE="#0E2236", OUTLINE_OP=0.09,
        SHADOW="#3B4A6B", SHADOW_OP=0.14, SHINE=0.5, INSET="#FFFFFF", INSET_OP=0.35,
    ),
}


def set_theme(name):
    globals().update(THEMES[name])


set_theme("dark")

FACES = {
    "display": ("Bricolage", 800, "bricolage-grotesque-latin-800-normal.woff2"),
    "title": ("Bricolage", 700, "bricolage-grotesque-latin-700-normal.woff2"),
    "body": ("Instrument", 400, "instrument-sans-latin-400-normal.woff2"),
    "strong": ("Instrument", 600, "instrument-sans-latin-600-normal.woff2"),
}
_fonts = {k: TTFont(FONTS / v[2]) for k, v in FACES.items()}


def width(text, face, size, spacing=0):
    """Width of a line of text in pixels, from the font's advance widths."""
    font = _fonts[face]
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    upm = font["head"].unitsPerEm
    total = sum(hmtx[cmap.get(ord(c), cmap[ord(" ")])][0] for c in text)
    return total * size / upm + spacing * len(text)


def wrap(text, face, size, max_w):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if width(trial, face, size) <= max_w:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


# Shared motion. Every animation stops for prefers-reduced-motion.
MOTION_CSS = (
    "@keyframes rise{from{opacity:0;transform:translateY(16px)}}"
    "@keyframes fade{from{opacity:0}}"
    "@keyframes pop{from{opacity:0;transform:scale(.3)}}"
    "@keyframes draw{from{stroke-dashoffset:var(--l)}}"
    "@keyframes grow{from{transform:scaleX(0)}}"
    "@keyframes drift{to{transform:translate(var(--x),var(--y)) scale(var(--s))}}"
    "@keyframes flow{to{stroke-dashoffset:-64}}"
    "@keyframes pulse{0%,100%{opacity:.35;transform:scale(1)}60%{opacity:0;transform:scale(2.6)}}"
    "@keyframes beat{0%,100%{opacity:1}50%{opacity:.35}}"
    "@keyframes spin{to{transform:rotate(360deg)}}"
    "@keyframes travel{from{offset-distance:0%}to{offset-distance:100%}}"
    "@keyframes shine{0%{transform:translateX(0)}28%,100%{transform:translateX(var(--w))}}"
    ".rise{animation:rise 1s cubic-bezier(.2,.75,.2,1) both}"
    ".fade{animation:fade .8s ease both}"
    ".pop{transform-box:fill-box;transform-origin:center;animation:pop .55s cubic-bezier(.3,1.6,.5,1) both}"
    ".draw{animation:draw 1.4s cubic-bezier(.6,0,.2,1) both}"
    ".grow{transform-box:fill-box;transform-origin:left;animation:grow 1.1s cubic-bezier(.6,0,.2,1) both}"
    ".orb{transform-box:fill-box;transform-origin:center;animation:drift var(--d) ease-in-out infinite alternate}"
    ".flow{animation:flow 3.2s linear infinite,fade .8s ease both}"
    ".ring{transform-box:fill-box;transform-origin:center;animation:pulse 3.4s ease-in-out infinite}"
    ".beat{animation:beat 2.4s ease-in-out infinite}"
    ".spin{transform-box:view-box;animation:spin 5s linear infinite}"
    ".travel{animation:travel var(--t) cubic-bezier(.45,0,.55,1) infinite,fade .4s ease both}"
    ".shine{animation:shine 8s cubic-bezier(.5,0,.3,1) infinite}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
)


class Svg:
    """Collects SVG markup and the characters each face uses."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.parts, self.defs = [], []
        self.used = {k: set() for k in FACES}
        self.n = 0

    def uid(self, p):
        self.n += 1
        return f"{p}{self.n}"

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, face, size, fill, extra=""):
        self.used[face].update(s)
        fam = f"{FACES[face][0]}{FACES[face][1]}"
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" '
            f'font-size="{size}" fill="{fill}" {extra}>{esc}</text>'
        )

    def t(self, *a, **k):
        self.add(self.text(*a, **k))

    def font_css(self):
        out = []
        for face, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga"]
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(chars) + " ")
            font = TTFont(FONTS / FACES[face][2])
            sub.subset(font)
            buf = io.BytesIO()
            font.flavor = "woff2"
            font.save(buf)
            data = base64.b64encode(buf.getvalue()).decode()
            fam = f"{FACES[face][0]}{FACES[face][1]}"
            out.append(
                f"@font-face{{font-family:{fam};"
                f"src:url(data:font/woff2;base64,{data}) format('woff2');}}"
            )
        return "".join(out)

    def save(self, name):
        shared = (
            f'<linearGradient id="gfill" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="{GF1}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="{GF2}"/></linearGradient>'
            f'<linearGradient id="gstroke" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="{GS1}"/>'
            f'<stop offset=".45" stop-color="#fff" stop-opacity="{GS2}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="{GS1 * .5:.2f}"/></linearGradient>'
            f'<linearGradient id="shineg" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity="{SHINE}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG2}"/></linearGradient>'
            f'<filter id="soft" x="-20%" y="-20%" width="140%" height="160%">'
            f'<feGaussianBlur stdDeviation="14"/></filter>'
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
            f'height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" '
            f'aria-label="{self.title}"><title>{self.title}</title>'
            f"<style>{self.font_css()}{MOTION_CSS}</style>"
            f"<defs>{shared}{''.join(self.defs)}</defs>" + "".join(self.parts) + "</svg>"
        )
        OUT.mkdir(exist_ok=True)
        name = name.replace(".svg", f"{SUFFIX}.svg")
        (OUT / name).write_text(svg)
        print(f"{name}: {len(svg) // 1024} KB")


# ---------- shared drawing helpers ----------

def contours(peaks, rings, step, seed, opacity=1.0):
    rnd = random.Random(seed)
    paths = []
    for (cx, cy) in peaks:
        ph = [rnd.uniform(0, math.tau) for _ in range(3)]
        for i in range(1, rings + 1):
            r = i * step
            pts = []
            for k in range(73):
                t = k / 72 * math.tau
                d = 1 + 0.13 * math.sin(3 * t + ph[0] + i * 0.15) \
                    + 0.07 * math.sin(5 * t + ph[1]) \
                    + 0.04 * math.sin(2 * t + ph[2] - i * 0.1)
                pts.append((cx + r * d * math.cos(t), cy + r * d * 0.78 * math.sin(t)))
            dstr = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"
            paths.append(f'<path d="{dstr}"/>')
    return (f'<g fill="none" stroke="{LINE}" stroke-width="1.1" '
            f'opacity="{LINE_OP * opacity * 1.6:.3f}">' + "".join(paths) + "</g>")


def backdrop(s, orbs, peaks, seed, radius=26):
    """Gradient background, drifting colour light and faint contours."""
    cid = s.uid("clip")
    s.defs.append(f'<clipPath id="{cid}"><rect width="{s.w}" height="{s.h}" rx="{radius}"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})"><rect width="{s.w}" height="{s.h}" fill="url(#bg)"/>')
    for (cx, cy, r, col, op, dx, dy, sc, dur) in orbs:
        gid = s.uid("orb")
        s.defs.append(
            f'<radialGradient id="{gid}"><stop offset="0" stop-color="{col}" stop-opacity="{op * ORB:.2f}"/>'
            f'<stop offset=".55" stop-color="{col}" stop-opacity="{op * ORB * .35:.2f}"/>'
            f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>'
        )
        s.add(
            f'<circle class="orb" cx="{cx}" cy="{cy}" r="{r}" fill="url(#{gid})" '
            f'style="--x:{dx}px;--y:{dy}px;--s:{sc};--d:{dur}s"/>'
        )
    s.add(contours(peaks, 10, 30, seed))
    s.add(f'<rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="{radius}" fill="none" '
          f'stroke="url(#gstroke)" stroke-opacity=".7"/>')
    if OUTLINE_OP:
        s.add(f'<rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="{radius}" fill="none" '
              f'stroke="{OUTLINE}" stroke-opacity="{OUTLINE_OP}"/>')
    s.add("</g>")


def glass(s, x, y, w, h, r, shine_delay=None, shadow=True):
    """A frosted panel: soft shadow, tinted fill, lit edge and a passing sheen."""
    if shadow:
        s.add(f'<rect x="{x + 6}" y="{y + 14}" width="{w - 12}" height="{h - 6}" rx="{r}" '
              f'fill="{SHADOW}" opacity="{SHADOW_OP}" filter="url(#soft)"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{INSET}" opacity="{INSET_OP}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#gfill)"/>')
    s.add(f'<rect x="{x + .6}" y="{y + .6}" width="{w - 1.2}" height="{h - 1.2}" rx="{r}" fill="none" '
          f'stroke="url(#gstroke)" stroke-width="1.2"/>')
    if OUTLINE_OP:
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="none" '
              f'stroke="{OUTLINE}" stroke-opacity="{OUTLINE_OP}"/>')
    if shine_delay is not None:
        cid = s.uid("gc")
        s.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>')
        sw = min(180, w * .45)
        s.add(
            f'<g clip-path="url(#{cid})"><g class="shine" style="--w:{w + sw * 2 + 80}px;animation-delay:{shine_delay}s">'
            f'<rect x="{x - sw - 60}" y="{y - 20}" width="{sw}" height="{h + 40}" fill="url(#shineg)" '
            f'transform="skewX(-18)" transform-origin="{x} {y}"/></g></g>'
        )


def pill(s, x, y, label, face="strong", size=12, dot=None, h=28):
    w = width(label, face, size) + (34 if dot else 24)
    glass(s, x, y, w, h, h / 2, shadow=False)
    tx = x + 12
    if dot:
        s.add(f'<circle class="beat" cx="{x + 14}" cy="{y + h / 2}" r="3.5" fill="{dot}"/>')
        tx = x + 24
    s.t(tx, y + h / 2 + size * .36, label, face, size, TEXT)
    return w


def quad_len(p0, c, p1, n=40):
    total, prev = 0.0, p0
    for i in range(1, n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]
        total += math.dist(prev, (x, y))
        prev = (x, y)
    return total


# ---------- hero ----------

def hero():
    s = Svg(1200, 500, "Manohar: I build software that remembers decisions, maps code and guards systems")
    backdrop(s, [
        (1000, 110, 300, AMBER, .75, -60, 40, 1.1, 14),
        (700, 470, 320, TEAL, .7, 70, -50, 1.15, 17),
        (1180, 470, 260, VIOLET, .8, -50, -40, 1.2, 12),
        (180, -60, 340, BLUE, .55, 60, 50, 1.1, 19),
        (420, 520, 220, ROSE_H, .35, 40, -30, 1.2, 15),
    ], [(880, 250), (1100, 420)], 7, 28)

    # Left: name, tagline, stack pills
    pill(s, 60, 54, "gkmanohar on GitHub", dot=ACCENT2)
    name, size, ls = "Manohar", 116, -3
    x = 54
    letters = []
    for i, ch in enumerate(name):
        letters.append((x, ch, i))
        x += width(ch, "display", size) + ls
    glyphs = "".join(
        f'<g class="rise" style="animation-delay:{.15 + i * .06:.2f}s">'
        + s.text(lx, 222, ch, "display", size, TEXT) + "</g>"
        for lx, ch, i in letters)
    s.add(glyphs)
    # sheen that runs across the name
    mid = s.uid("m")
    s.defs.append(f'<mask id="{mid}">' + "".join(
        s.text(lx, 222, ch, "display", size, "#fff") for lx, ch, _ in letters) + "</mask>")
    s.add(f'<g mask="url(#{mid})"><g class="shine" style="--w:760px;animation-delay:2.2s">'
          f'<rect x="-160" y="80" width="150" height="180" fill="url(#shineg)" transform="skewX(-18)" '
          f'opacity="{1 if SUFFIX else 2.4}"/></g></g>')

    s.add('<g class="rise" style="animation-delay:.6s">')
    s.t(60, 280, "I build software that remembers decisions,", "body", 23, TEXT)
    s.t(60, 312, "maps code and guards systems.", "body", 23, TEXT)
    s.t(60, 352, "Full-stack developer in Python, Django, FastAPI and Next.js", "body", 15, MUTED)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.8s">')
    x = 60
    for label in ["Python", "Django", "FastAPI", "Next.js", "React", "Solidity"]:
        x += pill(s, x, 388, label, size=13, h=32) + 8
    s.add("</g>")

    # Right: glass map panel with routes to each project
    px, py, pw, ph = 612, 36, 552, 428
    s.add('<g class="fade" style="animation-delay:.3s">')
    glass(s, px, py, pw, ph, 26, shine_delay=4)
    s.add("</g>")
    hub = (880, 250)
    nodes = [
        ("Hindsight Board", "agent memory", (720, 128), 1),
        ("Code Atlas", "code maps", (1040, 112), 1),
        ("Sentinel Trinity", "security", (1078, 318), 1),
        ("Agri Chain", "supply routes", (920, 412), 1),
        ("ManoharCart", "e-commerce", (712, 372), 1),
    ]
    rc = s.uid("rc")
    s.defs.append(f'<clipPath id="{rc}"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="26"/></clipPath>')
    s.add(f'<g clip-path="url(#{rc})">' + contours([hub], 7, 26, 3, 1.4) + "</g>")
    for i, (name_, sub, (x, y), side) in enumerate(nodes):
        cx = (hub[0] + x) / 2 + (y - hub[1]) * 0.22
        cy = (hub[1] + y) / 2 - (x - hub[0]) * 0.22
        L = quad_len(hub, (cx, cy), (x, y))
        d = f"M{hub[0]},{hub[1]} Q{cx:.1f},{cy:.1f} {x},{y}"
        delay = 1.0 + i * 0.2
        s.add(
            f'<path class="draw" d="{d}" fill="none" stroke="{ACCENT}" stroke-width="2.2" stroke-linecap="round" '
            f'stroke-dasharray="{L:.1f}" style="--l:{L:.1f};animation-delay:{delay:.2f}s"/>'
            f'<path class="flow" d="{d}" fill="none" stroke="{TEXT}" stroke-width="2.6" stroke-linecap="round" '
            f'stroke-dasharray="1.5 30.5" opacity=".6" style="animation-delay:{delay + 1.4:.2f}s"/>'
        )
        nd = delay + 1.1
        s.add(
            f'<circle class="ring" opacity="0" cx="{x}" cy="{y}" r="9" fill="{ACCENT}" style="animation-delay:{nd + i * .5:.2f}s"/>'
            f'<circle class="pop" cx="{x}" cy="{y}" r="8.5" fill="{BG1}" stroke="{ACCENT}" stroke-width="2.5" style="animation-delay:{nd:.2f}s"/>'
            f'<circle class="pop" cx="{x}" cy="{y}" r="3.5" fill="{ACCENT}" style="animation-delay:{nd:.2f}s"/>'
        )
        cw = max(width(name_, "strong", 13), width(sub, "body", 11)) + 26
        chx = x + 18 if side > 0 else x - 18 - cw
        if chx + cw > px + pw - 10:
            chx = x - 18 - cw
        s.add(f'<g class="rise" style="animation-delay:{nd + .1:.2f}s">')
        glass(s, chx, y - 22, cw, 44, 12, shadow=True)
        s.t(chx + 13, y - 3, name_, "strong", 13, TEXT)
        s.t(chx + 13, y + 13, sub, "body", 11, MUTED)
        s.add("</g>")
    s.add(
        f'<circle class="ring" opacity="0" cx="{hub[0]}" cy="{hub[1]}" r="16" fill="{ACCENT2}" style="animation-delay:2.4s"/>'
        f'<circle class="pop" cx="{hub[0]}" cy="{hub[1]}" r="14" fill="{ACCENT2}" style="animation-delay:.7s"/>'
        f'<circle class="pop" cx="{hub[0]}" cy="{hub[1]}" r="5.5" fill="{BG1}" style="animation-delay:.7s"/>'
    )
    s.save("hero.svg")


# ---------- project cards ----------

def card(fname, title, context, desc, tags, motif, orbs):
    s = Svg(600, 340, f"{title}: {desc}")
    backdrop(s, orbs, [(560, 340)], len(title), 22)
    s.add('<g class="rise" style="animation-delay:.1s">')
    s.t(32, 62, title, "title", 30, TEXT, 'letter-spacing="-.6"')
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.2s">')
    pill(s, 32, 78, context, size=12, dot=ACCENT2, h=26)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.3s">')
    for i, line in enumerate(wrap(desc, "body", 15, 284)):
        s.t(32, 140 + i * 23, line, "body", 15, MUTED)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.45s">')
    x = 32
    for t in tags:
        x += pill(s, x, 284, t) + 8
    s.add("</g>")
    s.add('<g class="fade" style="animation-delay:.2s">')
    glass(s, 340, 26, 234, 236, 18, shine_delay=3)
    s.add("</g>")
    motif(s)
    s.save(fname)


def m_hindsight(s):
    y0 = 92
    s.t(360, 58, "Past decisions", "strong", 12, MUTED)
    s.add(f'<line x1="360" y1="{y0}" x2="552" y2="{y0}" stroke="{EDGE}" stroke-width="2"/>')
    for i, (x, ok) in enumerate([(372, True), (404, False), (436, True), (468, False), (500, True), (532, False)]):
        col = ACCENT2 if ok else ROSE
        s.add(f'<circle class="pop" cx="{x}" cy="{y0}" r="7" fill="{BG1}" stroke="{col}" stroke-width="2.5" '
              f'style="animation-delay:{.6 + i * .12:.2f}s"/>')
    s.add('<g class="fade" style="animation-delay:1.4s">')
    s.t(360, 124, "3 assumptions failed before", "body", 12, ROSE)
    s.add("</g>")
    s.t(360, 166, "New proposal", "strong", 12, MUTED)
    s.add(f'<rect class="grow" x="360" y="178" width="120" height="14" rx="7" fill="{ACCENT2}" style="animation-delay:1.2s"/>')
    s.add(f'<rect class="grow" x="360" y="202" width="120" height="14" rx="7" fill="{ACCENT}" style="animation-delay:1.5s"/>')
    L = 170
    s.add(f'<path class="draw" d="M474,202 H543 A7,7 0 0 1 543,216 H474" fill="none" stroke="{ACCENT}" stroke-width="2" '
          f'stroke-dasharray="{L}" style="--l:{L};animation-delay:2.4s"/>')
    s.add(f'<circle class="ring" opacity="0" cx="550" cy="209" r="6" fill="{ACCENT}" style="animation-delay:3.4s"/>')
    s.add('<g class="fade" style="animation-delay:1.6s">')
    s.t(486, 190, "plan 6 wk", "body", 12, TEXT)
    s.add("</g>")
    s.add('<g class="fade" style="animation-delay:3s">')
    s.t(360, 240, "forecast 9 wk", "strong", 12, ACCENT)
    s.add("</g>")


def m_atlas(s):
    files = {
        "urls.py": (362, 50), "views.py": (462, 50),
        "forms.py": (362, 128), "models.py": (462, 128),
        "utils.py": (412, 200),
    }
    edges = [("urls.py", "views.py"), ("views.py", "forms.py"), ("forms.py", "models.py"), ("forms.py", "utils.py")]
    for a, b in edges:
        (x1, y1), (x2, y2) = files[a], files[b]
        s.add(f'<line x1="{x1 + 45}" y1="{y1 + 15}" x2="{x2 + 45}" y2="{y2 + 15}" stroke="{EDGE}" stroke-width="1.8"/>')
    hot = "M507,65 L507,143 L457,215"
    s.add(f'<path class="draw" d="{hot}" fill="none" stroke="{ACCENT}" stroke-width="2.6" stroke-linejoin="round" '
          f'stroke-dasharray="168" style="--l:168;animation-delay:.9s"/>')
    for i, (name, (x, y)) in enumerate(files.items()):
        is_hot = name in ("views.py", "models.py", "utils.py")
        s.add(f'<g class="pop" style="animation-delay:{.4 + i * .1:.2f}s">')
        s.add(f'<rect x="{x}" y="{y}" width="90" height="30" rx="9" fill="{BG1}" opacity=".85"/>')
        s.add(f'<rect x="{x}" y="{y}" width="90" height="30" rx="9" fill="url(#gfill)" '
              f'stroke="{ACCENT if is_hot else EDGE}" stroke-width="1.8"/>')
        s.t(x + 45, y + 19.5, name, "strong", 12, TEXT if is_hot else MUTED, 'text-anchor="middle"')
        s.add("</g>")
    s.add(f'<circle class="travel" r="5" fill="{ACCENT}" style="offset-path:path(\'{hot}\');--t:2.6s;animation-delay:2.4s"/>')
    s.add('<g class="fade" style="animation-delay:2s">')
    s.t(457, 250, "linked to views.py line 42", "body", 12, ACCENT, 'text-anchor="middle"')
    s.add("</g>")


def m_sentinel(s):
    cx, cy = 457, 134
    for r, col, dash in [(88, EDGE, ""), (64, ACCENT2, "4 6"), (40, EDGE, "")]:
        extra = f'stroke-dasharray="{dash}"' if dash else ""
        s.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="1.6" opacity=".9" {extra}/>')
    gid = s.uid("sw")
    s.defs.append(
        f'<linearGradient id="{gid}" x1="1" y1="0" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{ACCENT2}" stop-opacity=".45"/>'
        f'<stop offset="1" stop-color="{ACCENT2}" stop-opacity="0"/></linearGradient>')
    a = 0.9
    wedge = (f"M{cx},{cy} L{cx + 88},{cy} A88,88 0 0 0 "
             f"{cx + 88 * math.cos(-a):.1f},{cy + 88 * math.sin(-a):.1f} Z")
    s.add(f'<g class="spin" style="transform-origin:{cx}px {cy}px"><path d="{wedge}" fill="url(#{gid})"/>'
          f'<line x1="{cx}" y1="{cy}" x2="{cx + 88}" y2="{cy}" stroke="{ACCENT2}" stroke-width="2" opacity=".8"/></g>')
    for i, (ang, r, col) in enumerate([(2.4, 70, ROSE), (4.1, 52, ACCENT2), (5.4, 78, ACCENT2)]):
        s.add(f'<circle class="beat" cx="{cx + r * math.cos(ang):.1f}" cy="{cy + r * math.sin(ang):.1f}" r="5" '
              f'fill="{col}" style="animation-delay:{i * .8:.1f}s"/>')
    s.add(f'<circle class="ring" opacity="0" cx="{cx + 70 * math.cos(2.4):.1f}" cy="{cy + 70 * math.sin(2.4):.1f}" r="5" fill="{ROSE}"/>')
    shield = (f"M{cx},{cy - 26} L{cx + 21},{cy - 17} L{cx + 21},{cy + 2} C{cx + 21},{cy + 17} {cx + 10},{cy + 24} "
              f"{cx},{cy + 29} C{cx - 10},{cy + 24} {cx - 21},{cy + 17} {cx - 21},{cy + 2} L{cx - 21},{cy - 17} Z")
    s.add(f'<g class="pop" style="animation-delay:.5s"><path d="{shield}" fill="{BG1}" stroke="{ACCENT}" stroke-width="2.5"/>'
          f'<path class="draw" d="M{cx - 8},{cy + 1} l6,6 l11,-12" fill="none" stroke="{ACCENT}" stroke-width="2.5" '
          f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="26" style="--l:26;animation-delay:1.1s"/></g>')
    s.add('<g class="fade" style="animation-delay:1.4s">')
    s.t(cx, 250, "1 prompt injection quarantined", "body", 12, ROSE, 'text-anchor="middle"')
    s.add("</g>")


def m_agri(s):
    stops = [("Farm", 372), ("Cold store", 457), ("Market", 542)]
    y = 66
    s.add(f'<path class="draw" d="M372,{y} L542,{y}" stroke="{ACCENT}" stroke-width="2.5" stroke-dasharray="170" '
          f'style="--l:170;animation-delay:.5s" opacity=".55"/>')
    for i, (name, x) in enumerate(stops):
        s.add(f'<circle class="pop" cx="{x}" cy="{y}" r="9" fill="{BG1}" stroke="{ACCENT}" stroke-width="2.5" '
              f'style="animation-delay:{.4 + i * .25:.2f}s"/>')
        s.add(f'<g class="fade" style="animation-delay:{.6 + i * .25:.2f}s">')
        s.t(x, y + 30, name, "strong", 12, TEXT, 'text-anchor="middle"')
        s.add("</g>")
    s.add(f'<circle class="travel" r="5" fill="{ACCENT2}" stroke="{BG1}" stroke-width="2" '
          f'style="offset-path:path(\'M372,{y} L542,{y}\');--t:3.6s;animation-delay:1.6s"/>')
    s.t(360, 140, "Storage temperature", "strong", 12, MUTED)
    base, top = 230, 158
    s.add(f'<rect x="360" y="{top + 14}" width="196" height="22" rx="4" fill="{ACCENT2}" opacity=".14"/>')
    vals = [4, 4.5, 4.2, 5, 4.8, 5.5, 7.8, 9.2, 6.5, 5, 4.6, 4.4]
    pts = [(362 + i * 17.5, base - (v - 2) * 8.4) for i, v in enumerate(vals)]
    L = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    s.add('<polyline class="draw" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) +
          f'" fill="none" stroke="{ACCENT2}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" '
          f'stroke-dasharray="{L:.0f}" style="--l:{L:.0f};animation-delay:1s"/>')
    px, py = pts[7]
    s.add(f'<circle class="ring" opacity="0" cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{ROSE}" style="animation-delay:2.4s"/>')
    s.add(f'<circle class="pop" cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{ROSE}" style="animation-delay:2.1s"/>')
    s.add('<g class="fade" style="animation-delay:2.3s">')
    s.t(px - 10, py + 4, "spoilage risk", "body", 12, ROSE, 'text-anchor="end"')
    s.add("</g>")


def stack():
    s = Svg(1200, 380, "Tools I build with: interfaces, services, data, chain and AI, shipping")
    backdrop(s, [
        (1100, 40, 300, VIOLET, .7, -60, 40, 1.15, 15),
        (120, 380, 300, TEAL, .65, 60, -40, 1.1, 18),
        (620, 420, 260, AMBER, .5, -40, -40, 1.2, 13),
    ], [(1150, 40), (60, 360)], 3, 26)
    s.add('<g class="rise">')
    s.t(48, 66, "What I build with", "title", 30, TEXT, 'letter-spacing="-.6"')
    s.t(48, 94, "The tools behind the projects above, grouped like a map legend.", "body", 15, MUTED)
    s.add("</g>")

    def marker(kind, x, y, col):
        if kind == "circle":
            return f'<circle cx="{x}" cy="{y}" r="5" fill="none" stroke="{col}" stroke-width="2"/>'
        if kind == "square":
            return f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" rx="1.5" fill="none" stroke="{col}" stroke-width="2"/>'
        if kind == "triangle":
            return f'<path d="M{x},{y - 6} L{x + 6},{y + 5} L{x - 6},{y + 5} Z" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>'
        if kind == "diamond":
            return f'<path d="M{x},{y - 6} L{x + 6},{y} L{x},{y + 6} L{x - 6},{y} Z" fill="none" stroke="{col}" stroke-width="2"/>'
        return (f'<path d="M{x - 5},{y - 5} L{x + 5},{y + 5} M{x + 5},{y - 5} L{x - 5},{y + 5}" '
                f'stroke="{col}" stroke-width="2" stroke-linecap="round"/>')

    groups = [
        ("Interfaces", "circle", ["Next.js", "React", "TypeScript", "Tailwind CSS", "GSAP"]),
        ("Services", "square", ["Python", "Django", "FastAPI", "Node.js"]),
        ("Data", "triangle", ["PostgreSQL", "MongoDB", "Recharts"]),
        ("Chain and AI", "diamond", ["Solidity", "Groq", "Agent memory"]),
        ("Shipping", "cross", ["Docker", "GitHub Actions", "Vercel", "Render"]),
    ]
    for i, (name, kind, items) in enumerate(groups):
        x = 40 + i * 226
        s.add(f'<g class="rise" style="animation-delay:{.2 + i * .1:.2f}s">')
        glass(s, x, 124, 210, 224, 18, shine_delay=2.5 + i * .25)
        s.add(marker(kind, x + 26, 157, ACCENT))
        s.t(x + 42, 162, name, "strong", 15, ACCENT)
        s.add(f'<line x1="{x + 18}" y1="180" x2="{x + 192}" y2="180" stroke="{EDGE}" stroke-opacity=".6"/>')
        s.add("</g>")
        for j, item in enumerate(items):
            y = 210 + j * 27
            s.add(f'<g class="rise" style="animation-delay:{.5 + i * .1 + j * .07:.2f}s">')
            s.add(marker(kind, x + 26, y - 5, ACCENT2))
            s.t(x + 42, y, item, "body", 15, TEXT)
            s.add("</g>")
    s.save("stack.svg")


def build_all():
    hero()
    card("card-hindsight.svg", "Hindsight Board", "Hack with Hyderabad 4.0",
         "An agent that remembers every company decision and how it turned out. It recalls the assumptions that failed and forecasts the real duration of new work.",
         ["Next.js", "FastAPI", "Hindsight", "Groq"], m_hindsight,
         [(560, 40, 240, AMBER, .8, -40, 30, 1.15, 13), (120, 360, 260, VIOLET, .7, 50, -30, 1.1, 16)])
    card("card-atlas.svg", "MANU Code Atlas", "Local-first code intelligence",
         "Import a project and get dependency graphs, architecture diagrams and impact reports. Every link points back to the source line that made it.",
         ["Django", "Python", "Static analysis", "Docker"], m_atlas,
         [(540, 300, 260, TEAL, .8, -40, -30, 1.15, 14), (80, 20, 240, BLUE, .7, 40, 30, 1.1, 17)])
    card("card-sentinel.svg", "Sentinel Trinity", "Smart India Hackathon, SIH26163",
         "An evidence-first security assessment platform. It detects prompt injection, checks protocol payloads and IPC trust, and writes remediation reports.",
         ["Django", "Security", "Reports"], m_sentinel,
         [(520, 60, 240, ROSE_H, .7, -40, 30, 1.15, 15), (100, 340, 260, VIOLET, .75, 50, -30, 1.1, 12)])
    card("card-agri.svg", "Agri Supply Chain", "Post-harvest loss in India",
         "IoT sensors watch cold storage, a blockchain records each step from farm to market, and ML predicts spoilage before it happens.",
         ["React", "Node.js", "MongoDB", "Solidity"], m_agri,
         [(520, 320, 260, TEAL, .75, -40, -30, 1.15, 16), (90, 30, 240, AMBER, .7, 40, 30, 1.1, 13)])
    stack()


if __name__ == "__main__":
    for theme in THEMES:
        set_theme(theme)
        build_all()
