# Gera as imagens e o README no estilo "mangá de xerox".
# Uso: python scripts/zine.py assets   (o README.md vai pra pasta acima de assets)
# Fontes (achadas pelo fc-match): Dela Gothic One, Yuji Syuku, JetBrains Mono, Noto Serif CJK JP.
import base64
import hashlib
import subprocess
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(sys.argv[1])
(OUT / "m").mkdir(parents=True, exist_ok=True)
# o nome de cada SVG leva o hash do conteúdo: o cache do GitHub (raw + CDN) segura o nome antigo
# por minutos e ignora query string, então só um nome novo garante a imagem nova
for old in [*OUT.glob("*.svg"), *OUT.glob("m/*.svg")]:
    old.unlink()
FILES = {}  # "hero.svg" / "m/hero.svg" -> "hero.<hash>.svg" / "m/hero.<hash>.svg"
AVATAR = Path(__file__).with_name("avatar.jpg")

# Projeto principal: preencha e rode o script. Ele entra como um painel grande acima dos
# outros, com a fase atual e o roadmap, e o README é reescrito. Exemplo:
# FEATURED = dict(
#     title="nome", tech="ZIG", desc="Uma ou duas frases sobre o projeto.",
#     repo="https://github.com/gengibrepower/nome", file="nome",
#     phases=["Visão", "Janela", "Toolkit", "Editor", "Markdown", "Polimento"], phase=0,
#     note="O que está sendo feito agora, numa frase.",
# )
FEATURED = dict(
    title="Yohakio", tech="ZIG",
    desc="App de notas próprio, escrito em Zig do zero: janela Wayland, renderização na GPU, toolkit de UI e editor com vim motions. O vault é só uma pasta de .md.",
    repo="https://github.com/gengibrepower/yohakio", file="yohakio",
    phases=["Visão", "Janela e texto", "Toolkit", "Editor", "Markdown", "Polimento"], phase=1,
    note="Rumo ao M1: abrir a janela direto no Wayland e fazer um .md aparecer na tela, com texto renderizado na GPU.",
)

# Página de mangá: o principal grande em cima; embaixo, um médio (size="m") alto à esquerda
# e dois pequenos empilhados à direita.
CW = 405  # o GitHub põe 20px à direita de img align=left: 405 + 20 + 405 cabe na coluna de ~834px
PROJECTS = [
    dict(title="Exchange", tech="RUST", desc="Simulador de exchange com matching determinístico e event sourcing.", repo="https://github.com/gengibrepower/Exchange", file="exchange", size="m"),
    dict(title="cross-border-pay", tech="GO", desc="Gateway de pagamentos internacionais, com ledger de partidas dobradas e idempotência.", repo="https://github.com/gengibrepower/cross-border-pay", file="cross-border-pay"),
    dict(title="AMPS", tech="TYPESCRIPT", desc="Estacionamento modelado como grafo de vagas e vias, com roteamento.", repo="https://github.com/gengibrepower/AMPS", file="amps"),
]

BIO = "Estudante de Engenharia de Software na PUCPR. Trabalho com Node.js e TypeScript e, nos projetos pessoais, escrevo software de baixo nível em Zig, Rust e C."
TAG = "dev backend · programação de sistemas"
STACK = ["Zig", "C", "Rust", "Go", "TypeScript", "Node", "SQL", "Linux"]
LOW_LEVEL = {"Zig", "C", "Rust"}
LINKEDIN = "https://www.linkedin.com/in/felipe-gegembauer/"

W = 846  # largura do README no desktop
MW = 420  # versão de celular, servida via <picture> abaixo de 768px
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

    def fit(self, texts, size, max_w):
        return min([size] + [size * max_w / self.width(t, size) for t in texts])


dela = Face("Dela Gothic One")
brush = Face("Yuji Syuku")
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
    """Devolve (svg, baseline da última linha)."""
    lines = wrap(text, face, size, max_w)
    paths = "".join(f'<path d="{face.path(l, size, x, y + i * size * leading)}" fill="{color}"/>' for i, l in enumerate(lines))
    return paths, y + (len(lines) - 1) * size * leading


def shadowed(d, front, back, dx=4, dy=3):
    return f'<path d="{d}" fill="{back}" transform="translate({dx},{dy})"/><path d="{d}" fill="{front}"/>'


def tag(text, size, x, y, bg, fg):
    """Etiqueta com o topo em y; devolve (svg, largura)."""
    w = mono_b.width(text, size) + size * 1.4
    h = size * 1.85
    return f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h:.1f}" fill="{bg}"/><path d="{mono_b.path(text, size, x + size * 0.7, y + h * 0.7)}" fill="{fg}"/>', w


def frame(x, y, w, h, stroke=3):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="{stroke}"/>'


def write(w, h, body, aria, seed, name):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:.0f}" viewBox="0 0 {w} {h:.0f}" role="img" aria-label="{aria}">
  <defs>
    <filter id="xerox"><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncR type="linear" slope="1.6" intercept="-0.25"/><feFuncG type="linear" slope="1.6" intercept="-0.25"/><feFuncB type="linear" slope="1.6" intercept="-0.25"/></feComponentTransfer></filter>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="2" seed="{seed}" stitchTiles="stitch"/>
      <feColorMatrix type="matrix" values="0 0 0 0 0.1  0 0 0 0 0.07  0 0 0 0 0.07  0 0 0 -2.2 1.25"/>
    </filter>
    <pattern id="dots" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r="1.4" fill="{INK}"/></pattern>
    <pattern id="halftone" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="2.6" fill="{RED}"/></pattern>
  </defs>
{body}
  <rect width="{w}" height="{h:.0f}" filter="url(#grain)" opacity="0.35" style="mix-blend-mode:multiply"/>
</svg>
"""
    key = ("m/" if w == MW else "") + name
    FILES[key] = key.replace(".svg", f".{hashlib.sha1(svg.encode()).hexdigest()[:8]}.svg")
    (OUT / FILES[key]).write_text(svg)


def name_panel(x, y, w, h=None):
    pad = 28 if w > MW else 20
    tx, inner = x + pad, w - 2 * pad
    size = dela.fit(["FELIPE", "GEGEMBAUER"], 64, inner - 6)
    top = y + pad + 22
    l2 = top + size * 2.0
    tag_size = mono_b.fit([TAG], 15, inner - 24)
    tag_svg, tag_w = tag(TAG, tag_size, tx, l2 + 18, INK, PAPER)
    bio_size = 16 if w > MW else 15
    bio, last = paragraph(BIO, serif, bio_size, tx, l2 + 18 + tag_size * 1.85 + bio_size * 2.6, inner, SOFT)
    h = h or last - y + pad
    svg = f"""
  <clipPath id="name"><rect x="{x}" y="{y}" width="{w}" height="{h:.0f}"/></clipPath>
  <g clip-path="url(#name)"><circle cx="{x + w + 10}" cy="{y - 10}" r="{140 if w > MW else 100}" fill="url(#halftone)" opacity="0.35"/></g>
  {frame(x, y, w, h)}
  <path d="{mono_b.path("~/gengibrepower", 13, tx, top, 1)}" fill="{RED}"/>
  {shadowed(dela.path("FELIPE", size, tx, top + size * 1.05), INK, RED)}
  {shadowed(dela.path("GEGEMBAUER", size, tx, l2), INK, RED)}
  <g transform="rotate(-1.5 {tx + tag_w / 2} {l2 + 30})">{tag_svg}</g>
  {bio}"""
    return svg, h


def stack_panel(x, y, w, h=None):
    pad = 24 if w > MW else 20
    chips, cx, cy = [], x + pad, y + 70
    for label in STACK:
        cw = mono_b.width(label, 14) + 20
        if cx + cw > x + w - pad:
            cx, cy = x + pad, cy + 38
        box = f'fill="{RED}"' if label in LOW_LEVEL else f'fill="none" stroke="{PAPER}" stroke-width="2"'
        chips.append(f'<rect x="{cx}" y="{cy - 20}" width="{cw}" height="28" {box}/><path d="{mono_b.path(label, 14, cx + 10, cy - 1)}" fill="{PAPER}"/>')
        cx += cw + 8
    h = h or cy - y + 30
    label = "STACK / "
    svg = f"""
  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{INK}"/>
  <path d="{mono_b.path(label, 12, x + pad, y + 34, 2.4)}" fill="{RED}"/>
  <path d="{serif.path("道具", 12, x + pad + mono_b.width(label, 12, 2.4) + 2.4, y + 34, 2.4)}" fill="{RED}"/>
  {"".join(chips)}"""
    return svg, h


def photo_panel(x, y, w, h, ix, iy, size):
    # foto antiga de propósito: não repete o avatar atual do GitHub; o 七転八起 e as carpas vêm nela
    avatar = base64.b64encode(AVATAR.read_bytes()).decode()
    return f"""
  <clipPath id="photo"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>
  <g clip-path="url(#photo)">
    <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{RED}"/>
    <image href="data:image/jpeg;base64,{avatar}" x="{ix}" y="{iy}" width="{size}" height="{size}" filter="url(#xerox)" style="mix-blend-mode:multiply"/>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#dots)" opacity="0.18"/>
  </g>
  {frame(x, y, w, h)}"""


def hero(w):
    if w > MW:  # foto à direita, longe do avatar da barra lateral do GitHub
        name, _ = name_panel(10, 10, 488, 362)
        stack, _ = stack_panel(10, 380, 488, 150)
        photo = photo_panel(506, 10, 330, 520, 506 - 120, 10, 520)
        h = 540
    else:  # celular: o avatar do GitHub fica em cima, então a foto vai pro fim
        name, nh = name_panel(10, 10, 400)
        stack, sh = stack_panel(10, 10 + nh + 8, 400)
        py = 10 + nh + 8 + sh + 8
        photo = photo_panel(10, py, 400, 300, 10, py - 70, 400)
        h = py + 300 + 10
    body = f"""
  <rect width="{w}" height="{h:.0f}" fill="{PAPER}"/>
  {name}{stack}{photo}
  {frame(2, 2, w - 4, h - 4, 4)}"""
    write(w, h, body, f"Felipe Gegembauer. {TAG}. {BIO}", 7, "hero.svg")


def section(w, count):
    h, size = (66, 30) if w > MW else (56, 24)
    right = f"{count} capítulos →"
    body = f"""
  <rect width="{w}" height="{h}" fill="{RED}"/>
  {shadowed(dela.path("作品 PROJETOS", size, 20, h / 2 + size * 0.38), PAPER, INK, 3, 3)}
  <path d="{mono_b.path(right, 13, w - 20 - mono_b.width(right, 13), h / 2 + 5)}" fill="{INK}"/>
  {frame(2, 2, w - 4, h - 4, 4)}"""
    write(w, h, body, "Projetos", 41, "sec-projetos.svg")


def featured(w, p):
    """Projeto principal: painel grande em preto com descrição, fase atual e roadmap."""
    wide = w > MW
    pad = 32 if wide else 20
    num_size = 120 if wide else 64
    x = pad + brush.width("一", num_size) + (32 if wide else 18)
    inner = w - x - pad
    label = "PROJETO PRINCIPAL"
    stamp = "EM DESENVOLVIMENTO"
    sw = mono_b.width(stamp, 12, 2) + 24
    title_size = dela.fit([p["title"]], 48 if wide else 30, inner - 4)
    title_y = 74 + title_size * 1.05
    tag_svg, tag_w = tag(p["tech"], 12, x, title_y + 14, PAPER, INK)
    # carimbo no canto no desktop; no celular não cabe ao lado do rótulo, vai pra perto da etiqueta
    sx, sy = (w - pad - sw, 32) if wide else (x + tag_w + 12, title_y + 10)
    desc_size = 17 if wide else 15
    desc, last = paragraph(p["desc"], serif, desc_size, x, title_y + 36 + desc_size * 1.9, inner, "#D9CFCC")
    # roadmap: uma caixa por fase; antes da atual = feita, atual = vermelha
    ry = max(last, pad + num_size * 1.1) + 46
    cols = len(p["phases"]) if wide else 3
    gap = 8
    bw = (w - 2 * pad - gap * (cols - 1)) / cols
    bh = 58
    boxes = []
    for i, name in enumerate(p["phases"]):
        bx, by = pad + (i % cols) * (bw + gap), ry + 16 + (i // cols) * (bh + gap)
        if i < p["phase"]:
            fill, fg, sub = f'fill="{MAROON}"', PAPER, "FEITA"
        elif i == p["phase"]:
            fill, fg, sub = f'fill="{RED}"', PAPER, "AGORA"
        else:
            fill, fg, sub = f'fill="none" stroke="#5A4A48" stroke-width="2"', "#9C8A88", ""
        ns = serif.fit([name], 15, bw - 20)
        boxes.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh}" {fill}/>'
            f'<path d="{mono_b.path(f"FASE {i} {sub}".strip(), 10, bx + 10, by + 20, 1.2)}" fill="{fg}"/>'
            f'<path d="{serif.path(name, ns, bx + 10, by + 44)}" fill="{fg}"/>'
        )
    rows = -(-len(p["phases"]) // cols)
    ny = ry + 16 + rows * (bh + gap) + 22
    note, last = paragraph(p["note"], serif, 15, pad + mono_b.width("AGORA: ", 12, 1.2), ny, w - 2 * pad - mono_b.width("AGORA: ", 12, 1.2), PAPER, 1.5)
    h = last + pad
    body = f"""
  <rect width="{w}" height="{h:.0f}" fill="{INK}"/>
  <circle cx="{w + 20}" cy="-20" r="{180 if wide else 120}" fill="url(#halftone)" opacity="0.3"/>
  <path d="{brush.path("一", num_size, pad, pad + 40 + num_size * 0.88)}" fill="{RED}"/>
  <path d="{mono_b.path(label, 12, x, 52, 2.4)}" fill="{RED}"/>
  <g transform="rotate(-4 {sx + sw / 2} {sy + 15})"><rect x="{sx}" y="{sy}" width="{sw}" height="30" fill="none" stroke="{RED}" stroke-width="2.5"/><path d="{mono_b.path(stamp, 12, sx + 12, sy + 20, 2)}" fill="{RED}"/></g>
  {shadowed(dela.path(p["title"], title_size, x, title_y), PAPER, RED, 3, 3)}
  {tag_svg}{desc}
  <path d="{mono_b.path("ROADMAP", 12, pad, ry, 2.4)}" fill="{RED}"/>
  {"".join(boxes)}
  <path d="{mono_b.path("AGORA:", 12, pad, ny, 1.2)}" fill="{RED}"/>
  {note}
  {frame(2, 2, w - 4, h - 4, 4)}"""
    write(w, h, body, f"Projeto principal, em desenvolvimento: {p['title']} ({p['tech']}): {p['desc']} Agora: {p['note']}", 11, f"card-{p['file']}.svg")


def card(p, numeral, h=None):
    """Médio: alto e vermelho, à esquerda. Pequeno: horizontal, empilhado à direita.
    Sem h devolve a altura que precisa; com h, desenha."""
    medium = p.get("size") == "m"
    if medium:
        bg, num_c, title_c, tag_bg, tag_c, desc_c = RED, INK, PAPER, PAPER, RED, INK
        x, num_size, num_y = 24, 72, 96
        inner = CW - x - 36
        title_size = dela.fit([p["title"]], 32, inner)
        title_y = num_y + 30 + title_size
        desc_size = 16
        # corte diagonal do lado que encosta nos pequenos
        poly = [(4, 4), (CW - 4, 4), (CW - 14, (h or 0) - 4), (4, (h or 0) - 4)]
    else:
        bg, num_c, title_c, tag_bg, tag_c, desc_c = PAPER, RED, INK, INK, PAPER, SOFT
        num_size, num_y = 48, 70
        x = 24 + brush.width(numeral, num_size) + 18
        inner = CW - x - 24
        title_size = dela.fit([p["title"]], 22, inner)
        title_y = 26 + title_size
        desc_size = 15
        poly = [(12, 4), (CW - 4, 4), (CW - 4, (h or 0) - 4), (4, (h or 0) - 4)]
    desc, last = paragraph(p["desc"], serif, desc_size, x, title_y + 44 + desc_size * 1.5, inner, desc_c, 1.5)
    if h is None:
        return last + 26
    tag_svg, _ = tag(p["tech"], 12, x, title_y + 14, tag_bg, tag_c)
    title_d = dela.path(p["title"], title_size, x, title_y)
    points = " ".join(f"{a},{b:.0f}" for a, b in poly)
    body = f"""
  <rect width="{CW}" height="{h:.0f}" fill="{INK}"/>
  <clipPath id="panel"><polygon points="{points}"/></clipPath>
  <g clip-path="url(#panel)"><rect width="{CW}" height="{h:.0f}" fill="{bg}"/>{f'<circle cx="{CW - 30}" cy="{h + 10:.0f}" r="150" fill="url(#halftone)" style="mix-blend-mode:multiply" opacity="0.5"/>' if medium else ""}</g>
  <path d="{brush.path(numeral, num_size, 24, num_y)}" fill="{num_c}"/>
  {shadowed(title_d, title_c, INK, 2, 2) if medium else f'<path d="{title_d}" fill="{title_c}"/>'}
  {tag_svg}{desc}"""
    write(CW, h, body, f"{p['title']} ({p['tech']}): {p['desc']}", 21, f"card-{p['file']}.svg")


def footer(w):
    wide = w > MW
    h = 170 if wide else 180
    size = 62 if wide else 46
    kanji = dela.path("七転八起", size, 24 if wide else 20, 108 if wide else 72)
    btn = "LinkedIn ↗"
    bs = 16 if wide else 14
    bw, bh = mono_b.width(btn, bs) + 40, bs * 3
    bx, by = (w - 32 - bw, 62) if wide else (w - 24 - bw, 108)
    mx, my = (24 + dela.width("七転八起", size) + 28, 80) if wide else (20, 112)
    motto, _ = paragraph("Caia sete vezes, levante-se oito.", serif, 16 if wide else 14, mx, my, 190 if wide else 160, SOFT, 1.5)
    body = f"""
  <rect width="{w}" height="{h}" fill="{PAPER}"/>
  <circle cx="{70 if wide else w - 40}" cy="190" r="110" fill="url(#halftone)" opacity="0.4"/>
  {shadowed(kanji, RED, MAROON, 3, 3)}
  {motto}
  <g transform="rotate(2 {bx + bw / 2} {by + bh / 2})">
    <rect x="{bx + 5}" y="{by + 5}" width="{bw}" height="{bh}" fill="{RED}"/>
    <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="{INK}"/>
    <path d="{mono_b.path(btn, bs, bx + 20, by + bh * 0.64)}" fill="{PAPER}"/>
  </g>
  {frame(2, 2, w - 4, h - 4, 4)}"""
    write(w, h, body, "LinkedIn — 七転八起: Caia sete vezes, levante-se oito", 5, "footer.svg")


def readme():
    def src(name):
        return f"assets/{FILES[name]}"

    def pic(name, alt, href="#"):
        return f'<a href="{href}"><picture><source media="(max-width: 767px)" srcset="{src("m/" + name)}"><img src="{src(name)}" alt="{alt}" width="100%"></picture></a>'

    def alt(p):
        return f"{p['title']} ({p['tech']}): {p['desc']}"

    # largura em px (não %): o GitHub limita a imagem à coluna, então no celular cada card ocupa uma linha.
    # O médio flutua à esquerda (align) e os pequenos se empilham do lado dele.
    def img(p, extra=""):
        return f'<a href="{p["repo"]}"><img{extra} src="{src(f"card-{p['file']}.svg")}" alt="{alt(p)}" width="{CW}"></a>'

    row = img(medium, ' align="left"') + "".join(img(p) for p in smalls) + '<br clear="left">'
    top = f"{pic(f'card-{FEATURED["file"]}.svg', f'Projeto principal, em desenvolvimento: {alt(FEATURED)}', FEATURED['repo'])}\n" if FEATURED else ""
    text = f"""{pic("hero.svg", f"Felipe Gegembauer. {TAG}. {BIO} Stack: {', '.join(STACK)}.")}

<p align="center">
{pic("sec-projetos.svg", "Projetos")}
{top}{row}
</p>

{pic("footer.svg", "七転八起: Caia sete vezes, levante-se oito. Link para o LinkedIn.", LINKEDIN)}
"""
    (OUT.parent / "README.md").write_text(text)


medium = next(p for p in PROJECTS if p.get("size") == "m")
smalls = [p for p in PROJECTS if p is not medium]
assert len(smalls) == 2, "o layout tem um médio e dois pequenos"
for w in (W, MW):
    hero(w)
    section(w, len(PROJECTS) + bool(FEATURED))
    if FEATURED:
        featured(w, FEATURED)
    footer(w)
numerals = iter("二三四" if FEATURED else "一二三")
nums = {id(p): next(numerals) for p in [medium] + smalls}
hs = max(card(p, nums[id(p)]) for p in smalls)
# ~4px de folga por linha que o navegador põe embaixo de cada imagem inline
hm = max(card(medium, nums[id(medium)]), 2 * hs + 8)
card(medium, nums[id(medium)], hm)
for p in smalls:
    card(p, nums[id(p)], hs)
readme()
print("ok")
