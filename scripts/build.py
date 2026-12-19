"""Build the SVG images used by the profile README.

Run:  python scripts/build.py
Needs: pip install fonttools brotli

Each SVG embeds a subset of the fonts it uses, so the type looks the same
on every device. Fonts are licensed under the SIL Open Font License 1.1.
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

# Palette
SEA = "#0F2A3A"      # background
DEEP = "#0B2231"     # card inset
CONTOUR = "#1F4757"  # map lines
SAFFRON = "#F4B43A"  # routes, highlights
GLASS = "#8FDCC8"    # secondary accent
PAPER = "#EEF3EF"    # main text
MUTED = "#9DB4BC"    # secondary text
ROSE = "#FF8A7A"     # failures, alerts

THEMES = {
    "dark": dict(SEA=SEA, DEEP=DEEP, CONTOUR=CONTOUR, SAFFRON=SAFFRON, GLASS=GLASS,
                 PAPER=PAPER, MUTED=MUTED, ROSE=ROSE, EDGE="#3F6E7B", SUFFIX=""),
    # Light theme: map paper with darker ink so small text keeps its contrast.
    "light": dict(SEA="#EEF4F2", DEEP="#FFFFFF", CONTOUR="#C5D8D5", SAFFRON="#9C6500",
                  GLASS="#1D7464", PAPER="#0F2A3A", MUTED="#4A6470", ROSE="#B83A28",
                  EDGE="#9DB8B6", SUFFIX="-light"),
}
EDGE, SUFFIX = "#3F6E7B", ""


def set_theme(name):
    globals().update(THEMES[name])


FACES = {
    "display": ("Bricolage", 800, "bricolage-grotesque-latin-800-normal.woff2"),
    "title": ("Bricolage", 700, "bricolage-grotesque-latin-700-normal.woff2"),
    "body": ("Instrument", 400, "instrument-sans-latin-400-normal.woff2"),
    "strong": ("Instrument", 600, "instrument-sans-latin-600-normal.woff2"),
}
_fonts = {k: TTFont(FONTS / v[2]) for k, v in FACES.items()}


def width(text, face, size):
    """Width of a line of text in pixels, from the font's advance widths."""
    font = _fonts[face]
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    upm = font["head"].unitsPerEm
    total = sum(hmtx[cmap.get(ord(c), cmap[ord(" ")])][0] for c in text)
    return total * size / upm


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


class Svg:
    """Collects SVG markup and the characters each face uses."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.parts, self.css = [], []
        self.used = {k: set() for k in FACES}

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, face, size, fill, extra=""):
        self.used[face].update(s)
        fam = f"{FACES[face][0]}{FACES[face][1]}"
        esc = s.replace("&", "&amp;").replace("<", "&lt;")
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" '
            f'font-size="{size}" fill="{fill}" {extra}>{esc}</text>'
        )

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
        css = self.font_css() + "".join(self.css)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" '
            f'height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" '
            f'aria-label="{self.title}"><title>{self.title}</title>'
            f"<style>{css}</style>" + "".join(self.parts) + "</svg>"
        )
        OUT.mkdir(exist_ok=True)
        name = name.replace(".svg", f"{SUFFIX}.svg")
        (OUT / name).write_text(svg)
        print(f"{name}: {len(svg) // 1024} KB")


# ---------- shared drawing helpers ----------

def contours(peaks, rings, step, seed, clip_id, opacity=0.9):
    """Topographic rings around each peak, as one <g>."""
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
            op = opacity * (1 - i / (rings + 2))
            paths.append(
                f'<path d="{dstr}" fill="none" stroke="{CONTOUR}" '
                f'stroke-width="1.1" opacity="{op:.2f}"/>'
            )
    return f'<g clip-path="url(#{clip_id})">' + "".join(paths) + "</g>"


def frame(svg, clip_id, radius=22):
    svg.add(
        f'<defs><clipPath id="{clip_id}"><rect width="{svg.w}" height="{svg.h}" '
        f'rx="{radius}"/></clipPath></defs>'
        f'<rect width="{svg.w}" height="{svg.h}" rx="{radius}" fill="{SEA}"/>'
    )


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
    s = Svg(1200, 460, "Manohar: I build software that remembers decisions, maps code and guards systems")
    frame(s, "c")
    s.add(contours([(880, 210), (1090, 380), (640, 470)], 11, 30, 7, "c"))

    hub = (905, 232)
    nodes = [
        ("Hindsight Board", "agent memory", (735, 108), (-1, -1)),
        ("Code Atlas", "code maps", (1075, 92), (1, -1)),
        ("Sentinel Trinity", "security", (1110, 300), (1, 1)),
        ("Agri Chain", "supply routes", (948, 398), (1, 1)),
        ("ManoharCart", "e-commerce", (712, 330), (-1, 1)),
    ]
    s.css.append(
        "@keyframes rise{from{opacity:0;transform:translateY(14px)}}"
        "@keyframes draw{from{stroke-dashoffset:var(--l)}}"
        "@keyframes pop{from{opacity:0;transform:scale(.2)}}"
        "@keyframes fade{from{opacity:0}}"
        "@keyframes flow{to{stroke-dashoffset:-64}}"
        "@keyframes pulse{0%,100%{opacity:.25;transform:scale(1)}50%{opacity:0;transform:scale(2.4)}}"
        ".rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}"
        ".route{animation:draw 1.3s cubic-bezier(.6,0,.2,1) both}"
        ".node{transform-box:fill-box;transform-origin:center;animation:pop .5s cubic-bezier(.3,1.6,.5,1) both}"
        ".label{animation:fade .6s ease both}"
        ".flow{animation:flow 3.2s linear infinite, fade .8s ease both}"
        ".ring{transform-box:fill-box;transform-origin:center;animation:pulse 3.6s ease-in-out infinite}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    )

    for i, (name, sub, (x, y), (dx, dy)) in enumerate(nodes):
        cx = (hub[0] + x) / 2 + (y - hub[1]) * 0.22
        cy = (hub[1] + y) / 2 - (x - hub[0]) * 0.22
        L = quad_len(hub, (cx, cy), (x, y))
        d = f"M{hub[0]},{hub[1]} Q{cx:.1f},{cy:.1f} {x},{y}"
        delay = 0.7 + i * 0.22
        s.add(
            f'<path class="route" d="{d}" fill="none" stroke="{SAFFRON}" stroke-width="2" '
            f'stroke-linecap="round" stroke-dasharray="{L:.1f}" style="--l:{L:.1f};animation-delay:{delay:.2f}s" opacity=".85"/>'
            f'<path class="flow" d="{d}" fill="none" stroke="{PAPER}" stroke-width="2.4" '
            f'stroke-linecap="round" stroke-dasharray="1.5 30.5" style="animation-delay:{delay + 1.4:.2f}s" opacity=".55"/>'
        )
        nd = delay + 1.05
        s.add(
            f'<circle class="node" cx="{x}" cy="{y}" r="9" fill="{SEA}" stroke="{SAFFRON}" '
            f'stroke-width="2.5" style="animation-delay:{nd:.2f}s"/>'
            f'<circle class="node" cx="{x}" cy="{y}" r="3.5" fill="{SAFFRON}" style="animation-delay:{nd:.2f}s"/>'
        )
        lx = x + 18 if dx > 0 else x - 18
        anchor = "start" if dx > 0 else "end"
        if dx > 0 and lx + width(name, "strong", 15) > 1180:
            lx, anchor = x - 18, "end"
        ly = y - 2 if dy < 0 else y + 2
        s.add(f'<g class="label" style="animation-delay:{nd + 0.1:.2f}s">')
        s.text(lx, ly, name, "strong", 15, PAPER, f'text-anchor="{anchor}"')
        s.text(lx, ly + 18, sub, "body", 13, MUTED, f'text-anchor="{anchor}"')
        s.add("</g>")

    s.add(
        f'<circle class="ring" cx="{hub[0]}" cy="{hub[1]}" r="16" fill="{GLASS}" style="animation-delay:2.6s"/>'
        f'<circle class="node" cx="{hub[0]}" cy="{hub[1]}" r="13" fill="{GLASS}" style="animation-delay:.5s"/>'
        f'<circle class="node" cx="{hub[0]}" cy="{hub[1]}" r="5" fill="{SEA}" style="animation-delay:.5s"/>'
    )

    s.add('<g class="rise">')
    s.text(60, 92, "gkmanohar on GitHub", "strong", 15, GLASS)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.12s">')
    s.text(54, 218, "Manohar", "display", 128, PAPER, 'letter-spacing="-4"')
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.28s">')
    s.text(60, 274, "I build software that remembers decisions,", "body", 23, PAPER)
    s.text(60, 306, "maps code and guards systems.", "body", 23, PAPER)
    s.add("</g>")
    s.add('<g class="rise" style="animation-delay:.42s">')
    s.add(f'<rect x="60" y="352" width="34" height="3" rx="1.5" fill="{SAFFRON}"/>')
    s.text(108, 359, "Full-stack developer working in Python, Django, FastAPI and Next.js", "body", 15, MUTED)
    s.add("</g>")
    s.save("hero.svg")


# ---------- project cards ----------

def card(fname, title, context, desc, tags, motif):
    s = Svg(600, 330, f"{title}: {desc}")
    frame(s, "c", 20)
    s.add(contours([(560, 330)], 7, 26, len(title), "c", 0.6))
    s.add(f'<rect x="340" y="28" width="232" height="226" rx="14" fill="{DEEP}" stroke="{CONTOUR}"/>')
    s.text(32, 66, title, "title", 30, PAPER, 'letter-spacing="-.6"')
    s.text(32, 94, context, "strong", 13, GLASS)
    for i, line in enumerate(wrap(desc, "body", 15, 284)):
        s.text(32, 132 + i * 23, line, "body", 15, MUTED)
    x = 32
    for t in tags:
        w = width(t, "strong", 12) + 22
        if x + w > 570:
            break
        s.add(f'<rect x="{x}" y="276" width="{w:.1f}" height="28" rx="14" fill="none" stroke="{CONTOUR}" stroke-width="1.5"/>')
        s.text(x + 11, 294.5, t, "strong", 12, PAPER)
        x += w + 8
    motif(s)
    s.save(fname)


def m_hindsight(s):
    # past decisions on a timeline, then a forecast that runs past the plan
    y0 = 92
    s.text(360, 58, "Past decisions", "strong", 12, MUTED)
    s.add(f'<line x1="360" y1="{y0}" x2="552" y2="{y0}" stroke="{CONTOUR}" stroke-width="2"/>')
    for x, ok in [(372, True), (404, False), (436, True), (468, False), (500, True), (532, False)]:
        col = GLASS if ok else ROSE
        s.add(f'<circle cx="{x}" cy="{y0}" r="7" fill="{DEEP}" stroke="{col}" stroke-width="2.5"/>')
    s.text(360, 124, "3 assumptions failed before", "body", 12, ROSE)
    s.text(360, 166, "New proposal", "strong", 12, MUTED)
    s.add(f'<rect x="360" y="178" width="120" height="14" rx="7" fill="{GLASS}" opacity=".85"/>')
    s.add(f'<rect x="360" y="202" width="120" height="14" rx="7" fill="{SAFFRON}"/>')
    s.add(f'<path d="M474,202 H543 A7,7 0 0 1 543,216 H474" fill="none" stroke="{SAFFRON}" stroke-width="2" stroke-dasharray="5 4"/>')
    s.text(486, 190, "plan 6 wk", "body", 12, PAPER)
    s.text(360, 238, "forecast 9 wk", "strong", 12, SAFFRON)


def m_atlas(s):
    files = {
        "urls.py": (362, 52), "views.py": (462, 52),
        "forms.py": (362, 130), "models.py": (462, 130),
        "utils.py": (412, 204),
    }
    edges = [("urls.py", "views.py", False), ("views.py", "models.py", True),
             ("views.py", "forms.py", False), ("forms.py", "models.py", False),
             ("models.py", "utils.py", True), ("forms.py", "utils.py", False)]
    for a, b, hot in edges:
        (x1, y1), (x2, y2) = files[a], files[b]
        col, w = (SAFFRON, 2.5) if hot else (EDGE, 1.8)
        s.add(f'<line x1="{x1 + 45}" y1="{y1 + 15}" x2="{x2 + 45}" y2="{y2 + 15}" stroke="{col}" stroke-width="{w}"/>')
    for name, (x, y) in files.items():
        hot = name in ("views.py", "models.py", "utils.py")
        s.add(f'<rect x="{x}" y="{y}" width="90" height="30" rx="8" fill="{DEEP}" stroke="{SAFFRON if hot else CONTOUR}" stroke-width="2"/>')
        s.text(x + 45, y + 20, name, "strong", 12, PAPER if hot else MUTED, 'text-anchor="middle"')
    s.text(456, 246, "linked to views.py line 42", "body", 12, SAFFRON, 'text-anchor="middle"')


def m_sentinel(s):
    cx, cy = 456, 132
    for r, col, dash in [(86, CONTOUR, ""), (64, GLASS, "4 6"), (42, CONTOUR, "")]:
        extra = f'stroke-dasharray="{dash}"' if dash else ""
        s.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="1.8" {extra}/>')
    s.add(f'<path d="M{cx},{cy} L{cx + 86},{cy} A86,86 0 0 0 {cx + 86 * math.cos(-0.7):.1f},{cy + 86 * math.sin(-0.7):.1f} Z" fill="{GLASS}" opacity=".18"/>')
    shield = f"M{cx},{cy - 26} L{cx + 21},{cy - 17} L{cx + 21},{cy + 2} C{cx + 21},{cy + 17} {cx + 10},{cy + 24} {cx},{cy + 29} C{cx - 10},{cy + 24} {cx - 21},{cy + 17} {cx - 21},{cy + 2} L{cx - 21},{cy - 17} Z"
    s.add(f'<path d="{shield}" fill="{DEEP}" stroke="{SAFFRON}" stroke-width="2.5"/>')
    s.add(f'<path d="M{cx - 8},{cy + 1} l6,6 l11,-12" fill="none" stroke="{SAFFRON}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>')
    for (a, r, col) in [(2.4, 70, ROSE), (4.1, 52, GLASS), (5.4, 80, GLASS)]:
        s.add(f'<circle cx="{cx + r * math.cos(a):.1f}" cy="{cy + r * math.sin(a):.1f}" r="5" fill="{col}"/>')
    s.text(cx, 246, "1 prompt injection quarantined", "body", 12, ROSE, 'text-anchor="middle"')


def m_agri(s):
    stops = [("Farm", 372), ("Cold store", 456), ("Market", 540)]
    y = 70
    s.add(f'<path d="M372,{y} L540,{y}" stroke="{SAFFRON}" stroke-width="2.5" stroke-dasharray="7 6"/>')
    for name, x in stops:
        s.add(f'<circle cx="{x}" cy="{y}" r="9" fill="{DEEP}" stroke="{SAFFRON}" stroke-width="2.5"/>')
        s.text(x, y + 30, name, "strong", 12, PAPER, 'text-anchor="middle"')
    s.text(360, 140, "Storage temperature", "strong", 12, MUTED)
    base, top = 230, 158
    s.add(f'<rect x="360" y="{top + 14}" width="194" height="22" fill="{GLASS}" opacity=".12"/>')
    vals = [4, 4.5, 4.2, 5, 4.8, 5.5, 7.8, 9.2, 6.5, 5, 4.6, 4.4]
    pts = [(362 + i * 17.5, base - (v - 2) * 8.4) for i, v in enumerate(vals)]
    s.add('<polyline points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="none" stroke="{GLASS}" stroke-width="2.2" stroke-linejoin="round"/>')
    s.add(f'<circle cx="{pts[7][0]:.1f}" cy="{pts[7][1]:.1f}" r="5" fill="{ROSE}"/>')
    s.text(pts[7][0] - 10, pts[7][1] + 4, "spoilage risk", "body", 12, ROSE, 'text-anchor="end"')


def stack():
    s = Svg(1200, 330, "Tools I build with: interfaces, services, data, chain and AI, shipping")
    frame(s, "c")
    s.add(contours([(1150, 40), (60, 330)], 8, 30, 3, "c", 0.55))
    s.text(48, 70, "What I build with", "title", 30, PAPER, 'letter-spacing="-.6"')
    s.text(48, 98, "The tools behind the projects above, grouped like a map legend.", "body", 15, MUTED)

    def marker(kind, x, y, col):
        if kind == "circle":
            return f'<circle cx="{x}" cy="{y}" r="5" fill="none" stroke="{col}" stroke-width="2"/>'
        if kind == "square":
            return f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" fill="none" stroke="{col}" stroke-width="2"/>'
        if kind == "triangle":
            return f'<path d="M{x},{y - 6} L{x + 6},{y + 5} L{x - 6},{y + 5} Z" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>'
        if kind == "diamond":
            return f'<path d="M{x},{y - 6} L{x + 6},{y} L{x},{y + 6} L{x - 6},{y} Z" fill="none" stroke="{col}" stroke-width="2"/>'
        return f'<path d="M{x - 5},{y - 5} L{x + 5},{y + 5} M{x + 5},{y - 5} L{x - 5},{y + 5}" stroke="{col}" stroke-width="2" stroke-linecap="round"/>'

    groups = [
        ("Interfaces", "circle", ["Next.js", "React", "TypeScript", "Tailwind CSS", "GSAP"]),
        ("Services", "square", ["Python", "Django", "FastAPI", "Node.js"]),
        ("Data", "triangle", ["PostgreSQL", "MongoDB", "Recharts"]),
        ("Chain and AI", "diamond", ["Solidity", "Groq", "Agent memory"]),
        ("Shipping", "cross", ["Docker", "GitHub Actions", "Vercel", "Render"]),
    ]
    for i, (name, kind, items) in enumerate(groups):
        x = 48 + i * 226
        s.add(marker(kind, x + 6, 141, SAFFRON))
        s.text(x + 22, 146, name, "strong", 15, SAFFRON)
        s.add(f'<line x1="{x}" y1="160" x2="{x + 196}" y2="160" stroke="{CONTOUR}" stroke-width="1.5"/>')
        for j, item in enumerate(items):
            y = 188 + j * 24
            s.add(marker(kind, x + 6, y - 5, GLASS))
            s.text(x + 22, y, item, "body", 15, PAPER)
    s.save("stack.svg")


def build_all():
    hero()
    card("card-hindsight.svg", "Hindsight Board", "Hack with Hyderabad 4.0",
         "An agent that remembers every company decision and how it turned out. It recalls the assumptions that failed and forecasts the real duration of new work.",
         ["Next.js", "FastAPI", "Hindsight", "Groq"], m_hindsight)
    card("card-atlas.svg", "MANU Code Atlas", "Local-first code intelligence",
         "Import a project and get dependency graphs, architecture diagrams and impact reports. Every link points back to the source line that made it.",
         ["Django", "Python", "Static analysis", "Docker"], m_atlas)
    card("card-sentinel.svg", "Sentinel Trinity", "Smart India Hackathon, SIH26163",
         "An evidence-first security assessment platform. It detects prompt injection, checks protocol payloads and IPC trust, and writes remediation reports.",
         ["Django", "Security", "Reports"], m_sentinel)
    card("card-agri.svg", "Agri Supply Chain", "Post-harvest loss in India",
         "IoT sensors watch cold storage, a blockchain records each step from farm to market, and ML predicts spoilage before it happens.",
         ["React", "Node.js", "MongoDB", "Solidity"], m_agri)
    stack()


if __name__ == "__main__":
    for theme in THEMES:
        set_theme(theme)
        build_all()
