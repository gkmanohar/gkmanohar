"""Build the SVG images used by the profile README.

Run:  python scripts/build.py
Needs: pip install fonttools brotli

Each SVG embeds a subset of Inter (SIL Open Font License 1.1), so the type
looks the same on every device. Every image is built twice: a dark version
and a "-light" version. All motion is CSS, so visitors who turn off
animation on their device see still images.
"""

import base64
import io
import math
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"
OUT = ROOT / "assets"

THEMES = {
    "dark": dict(
        SUFFIX="", BG="#000000", TEXT="#F5F5F7", MUTED="#A1A1A6", FAINT="#6E6E73",
        NAME1="#FFFFFF", NAME2="#8E8E93", HAIR="#FFFFFF", HAIR_OP=0.10,
        GF1=0.11, GF2=0.035, GS1=0.42, GS2=0.05, OUTLINE_OP=0.0, GLOW=0.5, SHINE=0.10,
        ORANGE="#FF9F0A", BLUE="#0A84FF", PINK="#FF375F", GREEN="#30D158", PURPLE="#BF5AF2",
        LINK="#2997FF",
    ),
    "light": dict(
        SUFFIX="-light", BG="#F5F5F7", TEXT="#1D1D1F", MUTED="#6E6E73", FAINT="#86868B",
        NAME1="#1D1D1F", NAME2="#6E6E73", HAIR="#000000", HAIR_OP=0.08,
        GF1=0.85, GF2=0.55, GS1=1.0, GS2=0.7, OUTLINE_OP=0.06, GLOW=0.28, SHINE=0.6,
        ORANGE="#C93400", BLUE="#0071E3", PINK="#D70015", GREEN="#248A3D", PURPLE="#8944AB",
        LINK="#0071E3",
    ),
}
# Glow colours stay bright in both themes; they sit behind glass.
GLOWS = dict(orange="#FF9F0A", blue="#0A84FF", pink="#FF375F", green="#30D158",
             purple="#BF5AF2", teal="#64D2FF")


def set_theme(name):
    globals().update(THEMES[name])


set_theme("dark")

FACES = {
    "bold": ("Inter", 700, "inter-latin-700-normal.woff2"),
    "semi": ("Inter", 600, "inter-latin-600-normal.woff2"),
    "medium": ("Inter", 500, "inter-latin-500-normal.woff2"),
    "body": ("Inter", 400, "inter-latin-400-normal.woff2"),
}
_fonts = {k: TTFont(FONTS / v[2]) for k, v in FACES.items()}


def width(text, face, size, spacing=0.0):
    """Width of a line of text in pixels, from the font's advance widths."""
    font = _fonts[face]
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    upm = font["head"].unitsPerEm
    total = sum(hmtx[cmap.get(ord(c), cmap[ord(" ")])][0] for c in text)
    return total * size / upm + spacing * len(text)


def wrap(text, face, size, max_w, spacing=0.0):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if width(trial, face, size, spacing) <= max_w:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    return lines


EASE = "cubic-bezier(.16,1,.3,1)"
MOTION_CSS = (
    "@keyframes rise{from{opacity:0;transform:translateY(22px)}}"
    "@keyframes fade{from{opacity:0}}"
    "@keyframes pop{from{opacity:0;transform:scale(.4)}}"
    "@keyframes draw{from{stroke-dashoffset:var(--l)}}"
    "@keyframes grow{from{transform:scaleX(0)}}"
    "@keyframes drift{to{transform:translate(var(--x),var(--y)) scale(var(--s))}}"
    "@keyframes flow{to{stroke-dashoffset:-80}}"
    "@keyframes halo{0%,100%{opacity:0;transform:scale(1)}40%{opacity:.5}100%{transform:scale(2.6)}}"
    "@keyframes spin{to{transform:rotate(360deg)}}"
    "@keyframes travel{from{offset-distance:0%}to{offset-distance:100%}}"
    "@keyframes shine{0%{transform:translateX(0)}30%,100%{transform:translateX(var(--w))}}"
    f".rise{{animation:rise 1.4s {EASE} both}}"
    f".fade{{animation:fade 1.2s {EASE} both}}"
    f".pop{{transform-box:fill-box;transform-origin:center;animation:pop .9s {EASE} both}}"
    f".draw{{animation:draw 1.8s {EASE} both}}"
    f".grow{{transform-box:fill-box;transform-origin:left;animation:grow 1.4s {EASE} both}}"
    ".glow{transform-box:fill-box;transform-origin:center;animation:drift var(--d) ease-in-out infinite alternate}"
    ".flow{animation:flow 4s linear infinite,fade 1s ease both}"
    ".halo{transform-box:fill-box;transform-origin:center;animation:halo 3.2s ease-out infinite}"
    ".spin{transform-box:view-box;animation:spin 6s linear infinite}"
    ".travel{animation:travel var(--t) cubic-bezier(.65,0,.35,1) infinite,fade .5s ease both}"
    ".shine{animation:shine 9s cubic-bezier(.4,0,.2,1) infinite}"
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

    def text(self, x, y, s, face, size, fill, track=0.0, extra=""):
        """Text with tracking given in em, as in Apple's type specs."""
        self.used[face].update(s)
        fam = f"{FACES[face][0]}{FACES[face][1]}"
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        ls = f'letter-spacing="{track * size:.2f}"' if track else ""
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" '
                f'fill="{fill}" {ls} {extra}>{esc}</text>')

    def t(self, *a, **k):
        self.add(self.text(*a, **k))

    def font_css(self):
        out = []
        for face, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt"]
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(chars) + " ")
            font = TTFont(FONTS / FACES[face][2])
            sub.subset(font)
            buf = io.BytesIO()
            font.flavor = "woff2"
            font.save(buf)
            data = base64.b64encode(buf.getvalue()).decode()
            fam = f"{FACES[face][0]}{FACES[face][1]}"
            out.append(f"@font-face{{font-family:{fam};"
                       f"src:url(data:font/woff2;base64,{data}) format('woff2');}}")
        return "".join(out)

    def save(self, name):
        shared = (
            f'<linearGradient id="gfill" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="{GF1}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="{GF2}"/></linearGradient>'
            f'<linearGradient id="gstroke" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="{GS1}"/>'
            f'<stop offset=".35" stop-color="#fff" stop-opacity="{GS2}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="{GS2 * 2:.2f}"/></linearGradient>'
            f'<linearGradient id="shineg" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity="{SHINE}"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="namegrad" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset=".2" stop-color="{NAME1}"/><stop offset="1" stop-color="{NAME2}"/></linearGradient>'
            f'<filter id="soft" x="-30%" y="-30%" width="160%" height="160%">'
            f'<feGaussianBlur stdDeviation="18"/></filter>'
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{self.title}">'
            f"<title>{self.title}</title><style>{self.font_css()}{MOTION_CSS}"
            f"text{{font-kerning:normal}}</style>"
            f"<defs>{shared}{''.join(self.defs)}</defs>" + "".join(self.parts) + "</svg>"
        )
        OUT.mkdir(exist_ok=True)
        name = name.replace(".svg", f"{SUFFIX}.svg")
        (OUT / name).write_text(svg)
        print(f"{name}: {len(svg) // 1024} KB")


# ---------- shared drawing helpers ----------

def backdrop(s, glows, radius=28):
    """Flat background with slow, soft colour glows behind the glass."""
    cid = s.uid("clip")
    s.defs.append(f'<clipPath id="{cid}"><rect width="{s.w}" height="{s.h}" rx="{radius}"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})"><rect width="{s.w}" height="{s.h}" fill="{BG}"/>')
    for (cx, cy, r, key, op, dx, dy, sc, dur) in glows:
        gid = s.uid("glow")
        col = GLOWS[key]
        s.defs.append(
            f'<radialGradient id="{gid}"><stop offset="0" stop-color="{col}" stop-opacity="{op * GLOW:.2f}"/>'
            f'<stop offset=".5" stop-color="{col}" stop-opacity="{op * GLOW * .3:.3f}"/>'
            f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        s.add(f'<circle class="glow" cx="{cx}" cy="{cy}" r="{r}" fill="url(#{gid})" '
              f'style="--x:{dx}px;--y:{dy}px;--s:{sc};--d:{dur}s"/>')
    s.add("</g>")
    s.add(f'<rect x=".5" y=".5" width="{s.w - 1}" height="{s.h - 1}" rx="{radius}" fill="none" '
          f'stroke="{HAIR}" stroke-opacity="{HAIR_OP}"/>')


def glass(s, x, y, w, h, r, shine_delay=None):
    """Frosted glass: tinted fill, bright top edge, inner highlight, soft shadow."""
    s.add(f'<rect x="{x + 10}" y="{y + 22}" width="{w - 20}" height="{h - 14}" rx="{r}" '
          f'fill="#000" opacity="{.5 if not SUFFIX else .10}" filter="url(#soft)"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{BG}" opacity="{.35 if not SUFFIX else .2}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#gfill)"/>')
    s.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" '
          f'stroke="url(#gstroke)" stroke-width="1"/>')
    if OUTLINE_OP:
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="none" '
              f'stroke="#000" stroke-opacity="{OUTLINE_OP}"/>')
    if shine_delay is not None:
        cid = s.uid("gc")
        s.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>')
        sw = min(220, w * .5)
        s.add(f'<g clip-path="url(#{cid})"><g class="shine" style="--w:{w + sw * 2 + 120}px;animation-delay:{shine_delay}s">'
              f'<rect x="{x - sw - 80}" y="{y - 30}" width="{sw}" height="{h + 60}" fill="url(#shineg)" '
              f'transform="skewX(-20)" transform-origin="{x} {y}"/></g></g>')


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
    s = Svg(1200, 520, "Manohar. Software that remembers, maps and protects. Full-stack developer working in Python, Django, FastAPI and Next.js.")
    backdrop(s, [
        (900, 250, 340, "blue", .9, -50, 30, 1.12, 16),
        (1120, 90, 250, "purple", .8, -40, 40, 1.15, 13),
        (720, 500, 240, "teal", .55, 50, -30, 1.1, 18),
    ])

    # Name: letters rise in one after another, filled with a soft vertical gradient.
    size, track = 112, -0.045
    x = 56
    letters = []
    for i, ch in enumerate("Manohar"):
        letters.append((x, ch, i))
        x += width(ch, "bold", size) + track * size
    for lx, ch, i in letters:
        s.add(f'<g class="rise" style="animation-delay:{.1 + i * .055:.3f}s">'
              + s.text(lx, 236, ch, "bold", size, "url(#namegrad)") + "</g>")
    mid = s.uid("m")
    s.defs.append(f'<mask id="{mid}">' + "".join(
        s.text(lx, 236, ch, "bold", size, "#fff") for lx, ch, _ in letters) + "</mask>")
    s.add(f'<g mask="url(#{mid})"><g class="shine" style="--w:760px;animation-delay:2s">'
          f'<rect x="-180" y="120" width="160" height="140" fill="url(#shineg)" transform="skewX(-20)" '
          f'opacity="{3 if not SUFFIX else 1}"/></g></g>')

    s.add('<g class="rise" style="animation-delay:.55s">')
    s.t(60, 300, "Software that remembers,", "semi", 30, TEXT, -0.02)
    s.t(60, 338, "maps and protects.", "semi", 30, TEXT, -0.02)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.7s">')
    for i, line in enumerate(wrap("Full-stack developer working in Python, Django, FastAPI and Next.js. I build AI agents, code analysis tools and security platforms.", "body", 17, 470, -0.01 * 17)):
        s.t(60, 390 + i * 26, line, "body", 17, MUTED, -0.01)
    s.add("</g>")

    # Right: glass panel with a route to each project, tinted in that project's colour.
    px, py, pw, ph = 628, 44, 528, 432
    s.add('<g class="fade" style="animation-delay:.25s">')
    glass(s, px, py, pw, ph, 32, shine_delay=4)
    s.add("</g>")
    hub = (890, 262)
    nodes = [
        ("Hindsight Board", "Agent memory", (734, 132), 1, ORANGE),
        ("Code Atlas", "Code maps", (1040, 120), 1, BLUE),
        ("Sentinel Trinity", "Security", (1084, 330), -1, PINK),
        ("Agri Supply Chain", "Supply routes", (918, 420), 1, GREEN),
        ("ManoharCart", "E-commerce", (768, 386), -1, PURPLE),
    ]
    for i, (name, sub, (x, y), side, col) in enumerate(nodes):
        cx = (hub[0] + x) / 2 + (y - hub[1]) * 0.2
        cy = (hub[1] + y) / 2 - (x - hub[0]) * 0.2
        L = quad_len(hub, (cx, cy), (x, y))
        d = f"M{hub[0]},{hub[1]} Q{cx:.1f},{cy:.1f} {x},{y}"
        delay = .9 + i * .16
        s.add(f'<path class="draw" d="{d}" fill="none" stroke="{TEXT}" stroke-opacity=".28" stroke-width="1.5" '
              f'stroke-linecap="round" stroke-dasharray="{L:.1f}" style="--l:{L:.1f};animation-delay:{delay:.2f}s"/>')
        s.add(f'<path class="flow" d="{d}" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" '
              f'stroke-dasharray="14 66" style="animation-delay:{delay + 1.2:.2f}s"/>')
        nd = delay + .9
        s.add(f'<circle class="halo" cx="{x}" cy="{y}" r="7" fill="{col}" opacity="0" style="animation-delay:{nd + i * .6:.2f}s"/>'
              f'<circle class="pop" cx="{x}" cy="{y}" r="9" fill="{BG}" stroke="{col}" stroke-width="2" style="animation-delay:{nd:.2f}s"/>'
              f'<circle class="pop" cx="{x}" cy="{y}" r="3.5" fill="{col}" style="animation-delay:{nd:.2f}s"/>')
        anchor = "start" if side > 0 else "end"
        lx = x + 20 * side
        s.add(f'<g class="rise" style="animation-delay:{nd + .1:.2f}s">')
        s.t(lx, y - 1, name, "semi", 14, TEXT, -0.01, f'text-anchor="{anchor}"')
        s.t(lx, y + 17, sub, "body", 12, MUTED, 0, f'text-anchor="{anchor}"')
        s.add("</g>")
    s.add(f'<circle class="halo" cx="{hub[0]}" cy="{hub[1]}" r="10" fill="{TEXT}" opacity="0" style="animation-delay:2.6s"/>'
          f'<circle class="pop" cx="{hub[0]}" cy="{hub[1]}" r="11" fill="{TEXT}" style="animation-delay:.6s"/>'
          f'<circle class="pop" cx="{hub[0]}" cy="{hub[1]}" r="4" fill="{BG}" style="animation-delay:.6s"/>')
    s.save("hero.svg")


# ---------- project cards ----------

def card(fname, title, context, desc, tags, motif, glow):
    s = Svg(600, 340, f"{title}. {context}. {desc}")
    backdrop(s, [(470, 150, 230, glow, .9, -30, 20, 1.12, 14),
                 (60, 360, 200, glow, .35, 40, -20, 1.1, 17)])
    s.add('<g class="rise" style="animation-delay:.05s">')
    s.t(32, 62, title, "semi", 28, TEXT, -0.025)
    s.t(32, 90, context, "medium", 14, MUTED, -0.005)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.18s">')
    for i, line in enumerate(wrap(desc, "body", 15, 272)):
        s.t(32, 136 + i * 23, line, "body", 15, MUTED, -0.005)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.3s">')
    x = 32
    for i, t in enumerate(tags):
        if i:
            s.add(f'<line x1="{x}" y1="296" x2="{x}" y2="310" stroke="{HAIR}" stroke-opacity="{HAIR_OP * 2}"/>')
            x += 12
        s.t(x, 307.5, t, "medium", 13, TEXT, -0.005)
        x += width(t, "medium", 13) + 12
    s.add("</g>")
    s.add('<g class="fade" style="animation-delay:.15s">')
    glass(s, 340, 24, 236, 240, 24, shine_delay=3)
    s.add("</g>")
    motif(s)
    s.save(fname)


def m_hindsight(s):
    y0 = 92
    s.t(360, 58, "Past decisions", "medium", 12, MUTED)
    s.add(f'<line x1="360" y1="{y0}" x2="556" y2="{y0}" stroke="{HAIR}" stroke-opacity="{HAIR_OP * 2}" stroke-width="1.5"/>')
    for i, (x, ok) in enumerate([(372, True), (404, False), (436, True), (468, False), (500, True), (532, False)]):
        col = TEXT if ok else PINK
        s.add(f'<circle class="pop" cx="{x}" cy="{y0}" r="6" fill="{BG}" stroke="{col}" stroke-width="2" '
              f'style="animation-delay:{.6 + i * .1:.2f}s"/>')
    s.add('<g class="fade" style="animation-delay:1.3s">')
    s.t(360, 124, "3 assumptions failed before", "body", 12, PINK)
    s.add("</g>")
    s.t(360, 166, "New proposal", "medium", 12, MUTED)
    s.add(f'<rect class="grow" x="360" y="178" width="120" height="12" rx="6" fill="{TEXT}" opacity=".85" style="animation-delay:1.1s"/>')
    s.add(f'<rect class="grow" x="360" y="202" width="182" height="12" rx="6" fill="{ORANGE}" style="animation-delay:1.6s"/>')
    s.add(f'<line x1="480" y1="172" x2="480" y2="222" stroke="{TEXT}" stroke-opacity=".5" stroke-dasharray="2 3"/>')
    s.add('<g class="fade" style="animation-delay:1.5s">')
    s.t(488, 189, "plan 6 wk", "body", 12, TEXT)
    s.add("</g>")
    s.add('<g class="fade" style="animation-delay:2.6s">')
    s.t(360, 240, "Forecast 9 wk", "semi", 12, ORANGE)
    s.add("</g>")


def m_atlas(s):
    files = {"urls.py": (362, 50), "views.py": (464, 50), "forms.py": (362, 128),
             "models.py": (464, 128), "utils.py": (413, 200)}
    for a, b in [("urls.py", "views.py"), ("views.py", "forms.py"), ("forms.py", "models.py"), ("forms.py", "utils.py")]:
        (x1, y1), (x2, y2) = files[a], files[b]
        s.add(f'<line x1="{x1 + 45}" y1="{y1 + 15}" x2="{x2 + 45}" y2="{y2 + 15}" stroke="{HAIR}" '
              f'stroke-opacity="{HAIR_OP * 2.5}" stroke-width="1.5"/>')
    hot = "M509,65 L509,143 L458,215"
    s.add(f'<path class="draw" d="{hot}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round" '
          f'stroke-dasharray="168" style="--l:168;animation-delay:.9s"/>')
    for i, (name, (x, y)) in enumerate(files.items()):
        hot_ = name in ("views.py", "models.py", "utils.py")
        s.add(f'<g class="pop" style="animation-delay:{.4 + i * .08:.2f}s">')
        s.add(f'<rect x="{x}" y="{y}" width="90" height="30" rx="10" fill="{BG}"/>')
        s.add(f'<rect x="{x}" y="{y}" width="90" height="30" rx="10" fill="url(#gfill)" '
              f'stroke="{BLUE if hot_ else HAIR}" stroke-opacity="{1 if hot_ else HAIR_OP * 2.5}" stroke-width="1.2"/>')
        s.t(x + 45, y + 19.5, name, "medium", 12, TEXT if hot_ else MUTED, 0, 'text-anchor="middle"')
        s.add("</g>")
    s.add(f'<circle class="travel" r="4" fill="{BLUE}" style="offset-path:path(\'{hot}\');--t:2.8s;animation-delay:2.4s"/>')
    s.add('<g class="fade" style="animation-delay:2s">')
    s.t(458, 250, "Linked to views.py, line 42", "body", 12, BLUE, 0, 'text-anchor="middle"')
    s.add("</g>")


def m_sentinel(s):
    cx, cy = 458, 132
    for r, dash in [(86, ""), (63, "3 5"), (40, "")]:
        extra = f'stroke-dasharray="{dash}"' if dash else ""
        s.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{HAIR}" stroke-opacity="{HAIR_OP * 2.5}" stroke-width="1.2" {extra}/>')
    gid = s.uid("sw")
    s.defs.append(f'<linearGradient id="{gid}" x1="1" y1="0" x2="0" y2="0">'
                  f'<stop offset="0" stop-color="{TEXT}" stop-opacity=".22"/>'
                  f'<stop offset="1" stop-color="{TEXT}" stop-opacity="0"/></linearGradient>')
    a = 0.9
    wedge = f"M{cx},{cy} L{cx + 86},{cy} A86,86 0 0 0 {cx + 86 * math.cos(-a):.1f},{cy + 86 * math.sin(-a):.1f} Z"
    s.add(f'<g class="spin" style="transform-origin:{cx}px {cy}px"><path d="{wedge}" fill="url(#{gid})"/>'
          f'<line x1="{cx}" y1="{cy}" x2="{cx + 86}" y2="{cy}" stroke="{TEXT}" stroke-opacity=".6" stroke-width="1.2"/></g>')
    for ang, r, col in [(4.1, 52, TEXT), (5.4, 76, TEXT)]:
        s.add(f'<circle cx="{cx + r * math.cos(ang):.1f}" cy="{cy + r * math.sin(ang):.1f}" r="3.5" fill="{col}" opacity=".7"/>')
    bx, by = cx + 68 * math.cos(2.4), cy + 68 * math.sin(2.4)
    s.add(f'<circle class="halo" cx="{bx:.1f}" cy="{by:.1f}" r="5" fill="{PINK}" opacity="0"/>'
          f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="4.5" fill="{PINK}"/>')
    shield = (f"M{cx},{cy - 24} L{cx + 19},{cy - 16} L{cx + 19},{cy + 2} C{cx + 19},{cy + 15} {cx + 9},{cy + 22} "
              f"{cx},{cy + 26} C{cx - 9},{cy + 22} {cx - 19},{cy + 15} {cx - 19},{cy + 2} L{cx - 19},{cy - 16} Z")
    s.add(f'<g class="pop" style="animation-delay:.4s"><path d="{shield}" fill="{BG}" stroke="{TEXT}" stroke-width="1.8"/>'
          f'<path class="draw" d="M{cx - 7},{cy + 1} l5,5 l10,-11" fill="none" stroke="{TEXT}" stroke-width="2" '
          f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="24" style="--l:24;animation-delay:1s"/></g>')
    s.add('<g class="fade" style="animation-delay:1.3s">')
    s.t(cx, 250, "1 prompt injection quarantined", "body", 12, PINK, 0, 'text-anchor="middle"')
    s.add("</g>")


def m_agri(s):
    y = 66
    s.add(f'<path class="draw" d="M372,{y} L544,{y}" stroke="{HAIR}" stroke-opacity="{HAIR_OP * 3}" stroke-width="1.5" '
          f'stroke-dasharray="172" style="--l:172;animation-delay:.4s"/>')
    for i, (name, x) in enumerate([("Farm", 372), ("Cold store", 458), ("Market", 544)]):
        s.add(f'<circle class="pop" cx="{x}" cy="{y}" r="7" fill="{BG}" stroke="{TEXT}" stroke-width="1.8" '
              f'style="animation-delay:{.4 + i * .2:.2f}s"/>')
        s.add(f'<g class="fade" style="animation-delay:{.6 + i * .2:.2f}s">')
        s.t(x, y + 28, name, "medium", 12, TEXT, 0, 'text-anchor="middle"')
        s.add("</g>")
    s.add(f'<circle class="travel" r="4.5" fill="{GREEN}" style="offset-path:path(\'M372,{y} L544,{y}\');--t:3.8s;animation-delay:1.6s"/>')
    s.t(360, 140, "Storage temperature", "medium", 12, MUTED)
    base, top = 230, 158
    s.add(f'<rect x="360" y="{top + 14}" width="196" height="22" rx="6" fill="{GREEN}" opacity=".12"/>')
    vals = [4, 4.5, 4.2, 5, 4.8, 5.5, 7.8, 9.2, 6.5, 5, 4.6, 4.4]
    pts = [(362 + i * 17.5, base - (v - 2) * 8.4) for i, v in enumerate(vals)]
    L = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    s.add('<polyline class="draw" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) +
          f'" fill="none" stroke="{GREEN}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" '
          f'stroke-dasharray="{L:.0f}" style="--l:{L:.0f};animation-delay:1s"/>')
    qx, qy = pts[7]
    s.add(f'<circle class="halo" cx="{qx:.1f}" cy="{qy:.1f}" r="5" fill="{PINK}" opacity="0" style="animation-delay:2.4s"/>'
          f'<circle class="pop" cx="{qx:.1f}" cy="{qy:.1f}" r="4.5" fill="{PINK}" style="animation-delay:2s"/>')
    s.add('<g class="fade" style="animation-delay:2.2s">')
    s.t(qx - 10, qy + 4, "Spoilage risk", "body", 12, PINK, 0, 'text-anchor="end"')
    s.add("</g>")


def stack():
    s = Svg(1200, 360, "Tools I use. Interfaces: Next.js, React, TypeScript, Tailwind CSS, GSAP. Services: Python, Django, FastAPI, Node.js. Data: PostgreSQL, MongoDB, Recharts. Chain and AI: Solidity, Groq, agent memory. Shipping: Docker, GitHub Actions, Vercel, Render.")
    backdrop(s, [(260, 300, 300, "teal", .5, 50, -30, 1.1, 17),
                 (980, 120, 300, "purple", .6, -50, 30, 1.12, 14)])
    s.add('<g class="rise">')
    s.t(48, 74, "Tools I use", "semi", 34, TEXT, -0.025)
    s.add("</g>")
    rows = [
        ("Interfaces", ["Next.js", "React", "TypeScript", "Tailwind CSS", "GSAP"]),
        ("Services", ["Python", "Django", "FastAPI", "Node.js"]),
        ("Data", ["PostgreSQL", "MongoDB", "Recharts"]),
        ("Chain and AI", ["Solidity", "Groq", "Agent memory"]),
        ("Shipping", ["Docker", "GitHub Actions", "Vercel", "Render"]),
    ]
    gx, gy, gw, rh = 40, 104, 1120, 46
    s.add('<g class="fade" style="animation-delay:.15s">')
    glass(s, gx, gy, gw, rh * len(rows) + 16, 24, shine_delay=3)
    s.add("</g>")
    for i, (label, items) in enumerate(rows):
        y = gy + 8 + i * rh
        if i:
            s.add(f'<line x1="{gx + 28}" y1="{y}" x2="{gx + gw - 28}" y2="{y}" stroke="{HAIR}" stroke-opacity="{HAIR_OP}"/>')
        s.add(f'<g class="rise" style="animation-delay:{.35 + i * .08:.2f}s">')
        s.t(gx + 28, y + 29, label, "medium", 15, MUTED, -0.005)
        x = gx + 240
        for it in items:
            s.t(x, y + 29, it, "medium", 16, TEXT, -0.01)
            x += width(it, "medium", 16, -0.16) + 36
        s.add("</g>")
    s.save("stack.svg")


def build_all():
    hero()
    card("card-hindsight.svg", "Hindsight Board", "Hack with Hyderabad 4.0",
         "An agent that remembers every company decision and how it turned out. It recalls the assumptions that failed and forecasts the real duration of new work.",
         ["Next.js", "FastAPI", "Hindsight", "Groq"], m_hindsight, "orange")
    card("card-atlas.svg", "MANU Code Atlas", "Local-first code intelligence",
         "Import a project and get dependency graphs, architecture diagrams and impact reports. Every link points back to the source line that made it.",
         ["Django", "Python", "Static analysis", "Docker"], m_atlas, "blue")
    card("card-sentinel.svg", "Sentinel Trinity", "Smart India Hackathon, SIH26163",
         "An evidence-first security assessment platform. It detects prompt injection, checks protocol payloads and IPC trust, and writes remediation reports.",
         ["Django", "Security", "Reports"], m_sentinel, "pink")
    card("card-agri.svg", "Agri Supply Chain", "Post-harvest loss in India",
         "IoT sensors watch cold storage, a blockchain records each step from farm to market, and ML predicts spoilage before it happens.",
         ["React", "Node.js", "MongoDB", "Solidity"], m_agri, "green")
    stack()


if __name__ == "__main__":
    for theme in THEMES:
        set_theme(theme)
        build_all()
