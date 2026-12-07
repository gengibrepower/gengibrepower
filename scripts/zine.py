# Gera as imagens do README no estilo "mangá de xerox".
# Uso: python scripts/zine.py assets
# Fontes (achadas pelo fc-match): Dela Gothic One, Yuji Syuku, JetBrains Mono, Noto Serif CJK JP.
import base64
import subprocess
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
AVATAR = Path(__file__).with_name("avatar.jpg")

W = 846
PAPER = "#EEE8E6"
INK = "#1A1212"
SOFT = "#3A2C2C"
MAROON = "#5A2226"
RED = "#CF3236"


def load(pattern):
    out = subprocess.run(["fc-match", "-f", "%{file}\n%{index}\n%{family[0]}", pattern], capture_output=True, text=True, check=True).stdout
    file, index, family = out.split("\n")
    if family != pattern.split(":")[0]:
        sys.exit(f"fonte '{pattern}' não instalada (fc-match achou '{family}')")
    return TTFont(file, fontNumber=int(index))


class Face:
    def __init__(self, pattern, weight=None):
        font = load(pattern)
        self.glyphs = font.getGlyphSet(location={"wght": weight} if weight else None)
        self.cmap = font.getBestCmap()
        self.upem = font["head"].unitsPerEm
        self.hmtx = font["hmtx"]

    def advance(self, ch, size):
        return self.hmtx[self.cmap[ord(ch)]][0] * size / self.upem

    def width(self, text, size, tracking=0.0):
        return sum(self.advance(c, size) + tracking for c in text) - tracking

    def path(self, text, size, x, y, tracking=0.0):
        pen = SVGPathPen(self.glyphs)
        scale = size / self.upem
        cx = x
        for ch in text:
            self.glyphs[self.cmap[ord(ch)]].draw(TransformPen(pen, (scale, 0, 0, -scale, cx, y)))
            cx += self.advance(ch, size) + tracking
        return pen.getCommands()

    def centered(self, text, size, cx, y, tracking=0.0):
        return self.path(text, size, cx - self.width(text, size, tracking) / 2, y, tracking)

    def fit(self, texts, size, max_w):
        return min([size] + [size * max_w / self.width(t, size) for t in texts])


dela = Face("Dela Gothic One")
brush = Face("Yuji Syuku")
mono = Face("JetBrains Mono", 400)
mono_b = Face("JetBrains Mono", 700)
serif = Face("Noto Serif CJK JP:medium")


def wrap(text, face, size, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and face.width(trial, size) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    return lines


def paragraph(text, face, size, x, y, max_w, color, leading=1.6):
    lines = wrap(text, face, size, max_w)
    paths = "".join(f'<path d="{face.path(l, size, x, y + i * size * leading)}" fill="{color}"/>' for i, l in enumerate(lines))
    return paths, y + (len(lines) - 1) * size * leading


def shadowed(d, front, back, dx=4, dy=3):
    return f'<path d="{d}" fill="{back}" transform="translate({dx},{dy})"/><path d="{d}" fill="{front}"/>'


def doc(w, h, body, aria, seed):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{aria}">
  <defs>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="2" seed="{seed}" stitchTiles="stitch"/>
      <feColorMatrix type="matrix" values="0 0 0 0 0.1  0 0 0 0 0.07  0 0 0 0 0.07  0 0 0 -2.2 1.25"/>
    </filter>
    <pattern id="dots" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r="1.4" fill="{INK}"/></pattern>
    <pattern id="halftone" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="2.6" fill="{RED}"/></pattern>
  </defs>
{body}
  <rect width="{w}" height="{h}" filter="url(#grain)" opacity="0.35" style="mix-blend-mode:multiply"/>
</svg>
"""


def hero():
    h = 540
    avatar = base64.b64encode(AVATAR.read_bytes()).decode()
    # quadro 1: foto (o 七転八起 já vem desenhado nela)
    px, py, pw, ph = 10, 10, 330, 520
    photo = f"""
  <clipPath id="photo"><rect x="{px}" y="{py}" width="{pw}" height="{ph}"/></clipPath>
  <g clip-path="url(#photo)">
    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="{RED}"/>
    <filter id="xerox"><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncR type="linear" slope="1.6" intercept="-0.25"/><feFuncG type="linear" slope="1.6" intercept="-0.25"/><feFuncB type="linear" slope="1.6" intercept="-0.25"/></feComponentTransfer></filter>
    <image href="data:image/jpeg;base64,{avatar}" x="{px - 120}" y="{py}" width="{ph}" height="{ph}" preserveAspectRatio="xMidYMid slice" filter="url(#xerox)" style="mix-blend-mode:multiply"/>
    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="url(#dots)" opacity="0.18"/>
  </g>
  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="none" stroke="{INK}" stroke-width="3"/>"""

    # quadro 2: nome e bio
    nx, ny, nw, nh = 348, 10, 488, 362
    tx = nx + 28
    name_size = dela.fit(["FELIPE", "GEGEMBAUER"], 64, nw - 56 - 6)
    tag = "dev backend · sistemas distribuídos · redes"
    tag_w = mono_b.width(tag, 15) + 28
    bio, _ = paragraph(
        "Estudante de Engenharia de Software na PUCPR. Trabalho com Node.js e TypeScript e, nos projetos pessoais, mexo com sistemas distribuídos e redes.",
        serif, 16, tx, ny + 274, nw - 56, SOFT,
    )
    name = f"""
  <clipPath id="name"><rect x="{nx}" y="{ny}" width="{nw}" height="{nh}"/></clipPath>
  <g clip-path="url(#name)"><circle cx="{nx + nw + 10}" cy="{ny - 10}" r="140" fill="url(#halftone)" opacity="0.35"/></g>
  <rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" fill="none" stroke="{INK}" stroke-width="3"/>
  <path d="{mono_b.path("~/gengibrepower", 13, tx, ny + 50, 1)}" fill="{RED}"/>
  {shadowed(dela.path("FELIPE", name_size, tx, ny + 50 + name_size * 1.05), INK, RED)}
  {shadowed(dela.path("GEGEMBAUER", name_size, tx, ny + 50 + name_size * 2.0), INK, RED)}
  <g transform="rotate(-1.5 {tx + tag_w / 2} {ny + 214})">
    <rect x="{tx}" y="{ny + 196}" width="{tag_w}" height="36" fill="{INK}"/>
    <path d="{mono_b.path(tag, 15, tx + 14, ny + 219)}" fill="{PAPER}"/>
  </g>
  {bio}"""

    # quadro 3: stack
    sx, sy, sw, sh = 348, 380, 488, 150
    chips, cx, cy = [], sx + 24, sy + 70
    for i, label in enumerate(["TypeScript", "Node", "Go", "Rust", "Zig", "C", "SQL", "Linux"]):
        w = mono_b.width(label, 14) + 20
        if cx + w > sx + sw - 24:
            cx, cy = sx + 24, cy + 38
        main = i < 2
        box = f'fill="{RED}"' if main else f'fill="none" stroke="{PAPER}" stroke-width="2"'
        chips.append(f'<rect x="{cx}" y="{cy - 20}" width="{w}" height="28" {box}/><path d="{mono_b.path(label, 14, cx + 10, cy - 1)}" fill="{PAPER}"/>')
        cx += w + 8
    stack = f"""
  <rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="{INK}"/>
  <path d="{mono_b.path("STACK / ", 12, sx + 24, sy + 34, 2.4)}" fill="{RED}"/>
  <path d="{serif.path("道具", 12, sx + 24 + mono_b.width("STACK / ", 12, 2.4) + 2.4, sy + 34, 2.4)}" fill="{RED}"/>
  {"".join(chips)}"""

    body = f"""
  <rect width="{W}" height="{h}" fill="{PAPER}"/>
  {photo}{name}{stack}
  <rect x="2" y="2" width="{W - 4}" height="{h - 4}" fill="none" stroke="{INK}" stroke-width="4"/>"""
    aria = "Felipe Gegembauer. Dev backend: sistemas distribuídos e redes. Estudante de Engenharia de Software na PUCPR."
    (OUT / "hero.svg").write_text(doc(W, h, body, aria, 7))


def section():
    h = 66
    label = shadowed(dela.path("作品 PROJETOS", 30, 24, 45), PAPER, INK, 3, 3)
    right = "3 capítulos →"
    body = f"""
  <rect width="{W}" height="{h}" fill="{RED}"/>
  {label}
  <path d="{mono_b.path(right, 13, W - 24 - mono_b.width(right, 13), 39)}" fill="{INK}"/>
  <rect x="2" y="2" width="{W - 4}" height="{h - 4}" fill="none" stroke="{INK}" stroke-width="4"/>"""
    (OUT / "sec-projetos.svg").write_text(doc(W, h, body, "Projetos", 41))


CW, CH = 282, 330
# quadros com corte diagonal; os três lado a lado formam uma faixa de mangá
PANELS = [
    [(4, 4), (278, 4), (270, 326), (4, 326)],
    [(10, 4), (276, 4), (270, 326), (4, 326)],
    [(10, 4), (278, 4), (278, 326), (4, 326)],
]


def card(i, numeral, title, tech, desc, filename, inverted=False, seed=21):
    bg, num_c, title_c, tag_bg, tag_c, desc_c = (RED, INK, PAPER, PAPER, RED, INK) if inverted else (PAPER, RED, INK, INK, PAPER, SOFT)
    poly = " ".join(f"{x},{y}" for x, y in PANELS[i])
    x = 20 + (6 if i else 0)
    title_size = dela.fit([title], 23, CW - x - 26)
    tag_w = mono_b.width(tech, 12) + 16
    text, _ = paragraph(desc, serif, 15, x, 186, CW - x - 28, desc_c, 1.5)
    title_d = dela.path(title, title_size, x, 126)
    body = f"""
  <rect width="{CW}" height="{CH}" fill="{INK}"/>
  <polygon points="{poly}" fill="{bg}"/>
  <path d="{brush.path(numeral, 56, x, 78)}" fill="{num_c}"/>
  {shadowed(title_d, title_c, INK, 2, 2) if inverted else f'<path d="{title_d}" fill="{title_c}"/>'}
  <rect x="{x}" y="{140}" width="{tag_w}" height="22" fill="{tag_bg}"/>
  <path d="{mono_b.path(tech, 12, x + 8, 155)}" fill="{tag_c}"/>
  {text}"""
    (OUT / filename).write_text(doc(CW, CH, body, f"{title} ({tech}): {desc}", seed + i))


def footer():
    h = 170
    kanji = dela.path("七転八起", 62, 32, 108)
    btn = "LinkedIn ↗"
    bw = mono_b.width(btn, 16) + 40
    bx, by = W - 32 - bw, 62
    motto, _ = paragraph("Caia sete vezes, levante-se oito.", serif, 16, 32 + dela.width("七転八起", 62) + 28, 80, 190, SOFT, 1.5)
    body = f"""
  <rect width="{W}" height="{h}" fill="{PAPER}"/>
  <circle cx="70" cy="190" r="110" fill="url(#halftone)" opacity="0.4"/>
  {shadowed(kanji, RED, MAROON, 3, 3)}
  {motto}
  <g transform="rotate(2 {bx + bw / 2} {by + 24})">
    <rect x="{bx + 5}" y="{by + 5}" width="{bw}" height="48" fill="{RED}"/>
    <rect x="{bx}" y="{by}" width="{bw}" height="48" fill="{INK}"/>
    <path d="{mono_b.path(btn, 16, bx + 20, by + 30)}" fill="{PAPER}"/>
  </g>
  <rect x="2" y="2" width="{W - 4}" height="{h - 4}" fill="none" stroke="{INK}" stroke-width="4"/>"""
    (OUT / "footer.svg").write_text(doc(W, h, body, "LinkedIn — 七転八起: Caia sete vezes, levante-se oito", 5))


hero()
section()
card(0, "一", "cross-border-pay", "GO", "Gateway de pagamentos internacionais, com ledger de partidas dobradas e idempotência.", "card-cross-border-pay.svg")
card(1, "二", "Exchange", "RUST", "Simulador de exchange com matching determinístico e event sourcing.", "card-exchange.svg")
card(2, "三", "AMPS", "TYPESCRIPT", "Estacionamento modelado como grafo de vagas e vias, com roteamento.", "card-amps.svg", inverted=True)
footer()
print("ok")
