#!/usr/bin/env python3
"""
Perfil de GitHub estilo Steam — LL4NZZ
======================================

Genera todas las piezas SVG animadas de la carpeta /assets.

- Las piezas fijas (cabecera, logros, objetos, ilustración, juego favorito)
  salen de la configuración de abajo: edita los textos y vuelve a ejecutar.
- Las piezas vivas (nivel, insignias, actividad reciente) se calculan con
  datos reales de tu cuenta. El workflow de GitHub Actions ejecuta este
  script todos los días y hace commit de los SVG actualizados.

Uso local:
    pip install fonttools
    python scripts/steam_profile.py --demo          # datos de ejemplo
    GH_USER=tu_usuario GITHUB_TOKEN=xxx python scripts/steam_profile.py

Todo el texto se convierte a trazos vectoriales, así se ve idéntico en
cualquier navegador sin depender de fuentes instaladas.
"""

import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "assets"
FUENTES = Path(__file__).resolve().parent / "fonts"

# ════════════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN — edita aquí tus textos
# ════════════════════════════════════════════════════════════════════════

PERFIL = {
    "alias": "LL4NZZ",
    "nombre": "Sergio",
    "titulo": "Tecnólogo en Análisis y Desarrollo de Software",
    "bio": "Analítica de datos y automatización para operaciones de cobranza. "
           "Convierto bases de Excel en tableros, alertas y reportes que llegan solos.",
    # Frases que se escriben solas en la cabecera (máx. ~42 caracteres)
    "frases": [
        "automatizo procesos con Apps Script",
        "proceso y analizo datos con pandas",
        "construyo tableros en Looker Studio",
        "aprendiendo Power BI, RPA e IA",
    ],
    # Estado tipo "Actualmente en partida"
    "en_partida": ("EN PARTIDA", "Python 3 · Google Colab"),
}

# (icono, nombre, desbloqueado)
LOGROS = [
    ("birrete", "Tecnólogo ADSO", True),
    ("amanecer", "Madrugador", True),
    ("chat", "Automatizador", True),
    ("barras", "Analista de cartera", True),
    ("campana", "Centinela", True),
    ("tablero", "Arquitecto de tableros", True),
    ("portapapeles", "Mentor de Excel", True),
    ("dona", "Power BI", False),
    ("robot", "RPA", False),
    ("chispa", "IA aplicada", False),
]

# (monograma, nombre, rareza)  rareza: legendario | epico | raro | comun | progreso
OBJETOS = [
    ("py", "Python", "legendario"),
    ("gs", "Google Apps Script", "epico"),
    ("xl", "Excel y Google Sheets", "epico"),
    ("pd", "pandas", "raro"),
    ("nb", "Colab y Jupyter", "raro"),
    ("ls", "Looker Studio", "raro"),
    ("api", "API WhatsApp · Infobip", "comun"),
    ("bi", "Power BI", "progreso"),
]

JUEGO_FAVORITO = {
    "nombre": "Fortnite",
    "tambien": "También en rotación: EA FC 27",
    "datos": [
        ("Plataforma", "PC · cable de red"),
        ("Prioridad", "FPS máximos sobre calidad"),
        ("Equipo", "Ryzen 7 9800X3D · RTX 5060"),
        ("Directos", "kick.com/ll4nzz"),
    ],
    "derecha": "Transmite en Kick como LL4NZZ",
}

DESPEDIDA = "Gracias por pasar por mi perfil"

# ════════════════════════════════════════════════════════════════════════
#  Paleta (negro, gris y blanco + verde "en partida")
# ════════════════════════════════════════════════════════════════════════

C = {
    "bg0": "#08090b", "bg1": "#0f1013", "panel": "#131418", "panel2": "#191b20",
    "line": "#25282e", "line2": "#363a42", "txt": "#ececee", "sub": "#a7abb3",
    "dim": "#6c717a", "faint": "#3b3f47", "white": "#ffffff",
    "green": "#a3cf4b", "green2": "#6e8f2c",
}
RAREZA = {
    "legendario": ("#ffffff", "LEGENDARIO"),
    "epico": ("#cfd3da", "ÉPICO"),
    "raro": ("#959ba5", "RARO"),
    "comun": ("#6c717a", "COMÚN"),
    "progreso": ("#4b4f57", "EN PROGRESO"),
}
MESES = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.",
         "jul.", "ago.", "sept.", "oct.", "nov.", "dic."]
W = 860


# ════════════════════════════════════════════════════════════════════════
#  Texto → trazos vectoriales
# ════════════════════════════════════════════════════════════════════════

class Fuente:
    def __init__(self, archivo, clave):
        f = TTFont(str(FUENTES / archivo))
        self.gs = f.getGlyphSet()
        self.cmap = f.getBestCmap()
        self.upm = f["head"].unitsPerEm
        self.clave = clave
        self._cache = {}
        self.elipsis = "…" if ord("…") in self.cmap else "..."

    def glifo(self, ch):
        return self.cmap.get(ord(ch))

    def ancho(self, texto, size, tracking=0):
        s = size / self.upm
        nombres = [self.glifo(c) for c in texto]
        nombres = [n for n in nombres if n]
        return sum(self.gs[n].width for n in nombres) * s + tracking * max(len(nombres) - 1, 0)

    def trazo(self, nombre):
        if nombre not in self._cache:
            pen = SVGPathPen(self.gs, ntos=lambda v: ("%.1f" % v).rstrip("0").rstrip("."))
            self.gs[nombre].draw(pen)
            self._cache[nombre] = pen.getCommands()
        return self._cache[nombre]

    def limpiar(self, texto):
        """Quita caracteres que la fuente no tiene (emojis, etc.) y espacios dobles."""
        texto = "".join(c for c in (texto or "") if c == " " or self.glifo(c))
        return " ".join(texto.split())

    def recortar(self, texto, size, maxw):
        texto = self.limpiar(texto)
        if self.ancho(texto, size) <= maxw:
            return texto
        while texto and self.ancho(texto.rstrip() + self.elipsis, size) > maxw:
            texto = texto[:-1]
        return texto.rstrip() + self.elipsis

    def envolver(self, texto, size, maxw):
        lineas, actual = [], ""
        for palabra in texto.split():
            prueba = (actual + " " + palabra).strip()
            if self.ancho(prueba, size) <= maxw or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        if actual:
            lineas.append(actual)
        return lineas


BRUSH = Fuente("KaushanScript.woff", "k")
TIT = Fuente("Rajdhani-Bold.woff", "r")
TIT2 = Fuente("Rajdhani-SemiBold.woff", "q")
CUERPO = Fuente("Barlow-Regular.woff", "b")
CUERPO2 = Fuente("Barlow-SemiBold.woff", "s")
MONO = Fuente("JetBrainsMono-Medium.woff", "m")


class SVG:
    def __init__(self, w, h, titulo):
        self.w, self.h, self.titulo = w, h, titulo
        self.glifos = {}
        self.defs = []
        self.css = []
        self.partes = []
        self._n = 0

    def id(self, base):
        self._n += 1
        return f"{base}{self._n}"

    def add(self, s):
        self.partes.append(s)

    def texto(self, f, s, x, y, size, fill=None, anchor="start", tracking=0,
              opacity=None, attrs=""):
        """Devuelve (svg, ancho). El texto queda con línea base en y."""
        fill = fill or C["txt"]
        ancho = f.ancho(s, size, tracking)
        if anchor == "middle":
            x -= ancho / 2
        elif anchor == "end":
            x -= ancho
        sc = size / f.upm
        cx, usos = 0.0, []
        for ch in s:
            n = f.glifo(ch)
            if not n:
                continue
            d = f.trazo(n)
            if d:
                gid = f.clave + re.sub(r"[^A-Za-z0-9]", "_", n)
                self.glifos[gid] = d
                usos.append(f'<use href="#{gid}" x="{cx:.0f}"/>')
            cx += f.gs[n].width + tracking / sc
        op = f' opacity="{opacity}"' if opacity is not None else ""
        g = (f'<g fill="{fill}"{op} {attrs} transform="translate({x:.1f},{y:.1f}) '
             f'scale({sc:.5f},{-sc:.5f})">{"".join(usos)}</g>')
        return g, ancho

    def t(self, *a, **k):
        g, _ = self.texto(*a, **k)
        self.add(g)
        return _

    def render(self):
        glifos = "".join(f'<path id="{k}" d="{v}"/>' for k, v in self.glifos.items())
        css = ("@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
               + "".join(self.css))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.titulo)}">'
                f'<title>{escape(self.titulo)}</title><style>{css}</style>'
                f'<defs>{glifos}{"".join(self.defs)}</defs>{"".join(self.partes)}</svg>')

    def guardar(self, nombre):
        ASSETS.mkdir(exist_ok=True)
        (ASSETS / nombre).write_text(self.render(), encoding="utf-8")


# ════════════════════════════════════════════════════════════════════════
#  Piezas reutilizables
# ════════════════════════════════════════════════════════════════════════

CSS_BASE = """
.ash{animation:ash linear infinite}
@keyframes ash{0%{transform:translate(0,0);opacity:0}15%{opacity:var(--o,.6)}100%{transform:translate(var(--dx,20px),var(--dy,-220px));opacity:0}}
.sweep{animation:sweep 5s ease-in-out infinite}
@keyframes sweep{0%{transform:translateX(-160px)}35%{transform:translateX(560px)}100%{transform:translateX(560px)}}
.shine{animation:shine 6s ease-in-out infinite}
@keyframes shine{0%{transform:translateX(-90px)}22%{transform:translateX(120px)}100%{transform:translateX(120px)}}
.pulse{transform-box:fill-box;transform-origin:center;animation:pulse 1.8s ease-out infinite}
@keyframes pulse{0%{transform:scale(1);opacity:.7}100%{transform:scale(2.8);opacity:0}}
.grow{transform-box:fill-box;transform-origin:left center;animation:grow 1.8s cubic-bezier(.2,.8,.2,1) forwards}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.blink{animation:blink 1s steps(2,start) infinite}
@keyframes blink{to{visibility:hidden}}
.spin{transform-box:fill-box;transform-origin:center;animation:spin 14s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.glow{animation:glow 3.2s ease-in-out infinite}
@keyframes glow{0%,100%{opacity:.35}50%{opacity:.9}}
"""


def gradientes_base(svg):
    svg.defs.append(
        f'<linearGradient id="gPanel" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{C["panel2"]}"/><stop offset="1" stop-color="{C["panel"]}"/></linearGradient>'
        '<linearGradient id="gHead" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".09"/><stop offset=".6" stop-color="#fff" stop-opacity=".02"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="gShine" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="gBlade" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#f4f5f7"/><stop offset=".55" stop-color="#b9bdc4"/>'
        '<stop offset="1" stop-color="#7d828b"/></linearGradient>'
        '<linearGradient id="gBar" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#8d929b"/><stop offset="1" stop-color="#ffffff"/></linearGradient>'
    )
    svg.css.append(CSS_BASE)


def panel(svg, titulo, derecha=None, y=0, h=None):
    h = h or svg.h
    svg.add(f'<rect x=".5" y="{y + .5}" width="{svg.w - 1}" height="{h - 1}" rx="4" '
            f'fill="url(#gPanel)" stroke="{C["line"]}"/>')
    svg.add(f'<rect x="1" y="{y + 1}" width="{svg.w - 2}" height="38" rx="3.5" fill="url(#gHead)"/>')
    svg.add(f'<path d="M1 {y + 39.5}H{svg.w - 1}" stroke="{C["line"]}"/>')
    # rombo con brillo antes del título
    svg.add(f'<path d="M19 {y + 20}l5-5 5 5-5 5z" fill="{C["white"]}" class="glow"/>')
    svg.t(TIT2, titulo, 36, y + 26, 17, fill=C["txt"], tracking=1.6)
    if derecha:
        svg.t(CUERPO, derecha, svg.w - 18, y + 25.5, 13, fill=C["dim"], anchor="end")


def cenizas(svg, x0, x1, y0, y1, n, seed, color="#fff"):
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        r = rnd.choice([0.8, 1, 1.2, 1.6, 2])
        dur, delay = rnd.uniform(6, 13), -rnd.uniform(0, 13)
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{color}" class="ash" '
                   f'style="--o:{rnd.uniform(.3, .8):.2f};--dx:{rnd.uniform(-30, 45):.0f}px;'
                   f'--dy:{-rnd.uniform(120, 240):.0f}px;animation-duration:{dur:.1f}s;'
                   f'animation-delay:{delay:.1f}s"/>')
    svg.add("".join(out))


HOJA = "M8,-6 Q240,-4 452,-32 Q448,-22 436,-17 Q236,10 8,6 Z"


def katana(svg, x, y, ang, esc, silueta=False, opac=1.0, barrido=True):
    """Katana en coordenadas locales: empuñadura a la izquierda, punta a la derecha."""
    cid = svg.id("blade")
    svg.defs.append(f'<clipPath id="{cid}"><path d="{HOJA}"/></clipPath>')
    hoja_fill = "#0b0c0f" if silueta else "url(#gBlade)"
    borde = '#e9ebee' if silueta else '#ffffff'
    rombos = "".join(
        f'<path d="M{cx - 7},0 L{cx},-6 L{cx + 7},0 L{cx},6Z" fill="none" '
        f'stroke="#9aa0a9" stroke-width="1.3" opacity=".8"/>'
        for cx in range(-140, -14, 15))
    brillo = (f'<g clip-path="url(#{cid})"><rect class="sweep" x="0" y="-40" width="90" height="80" '
              f'fill="url(#gShine)"/></g>') if barrido else ""
    svg.add(
        f'<g transform="translate({x},{y}) rotate({ang}) scale({esc})" opacity="{opac}">'
        # empuñadura
        f'<rect x="-156" y="-8.5" width="146" height="17" rx="4" fill="#15161a" stroke="#4a4e56"/>{rombos}'
        f'<rect x="-164" y="-9" width="10" height="18" rx="3" fill="#2b2e34" stroke="#6c717a"/>'
        # tsuba y habaki
        f'<ellipse cx="-6" cy="0" rx="6" ry="25" fill="#1c1e23" stroke="#8a8f98" stroke-width="1.5"/>'
        f'<rect x="0" y="-8" width="11" height="16" rx="1.5" fill="#9aa0a9"/>'
        # hoja
        f'<path d="{HOJA}" fill="{hoja_fill}" stroke="{borde}" stroke-width="{1.2 if silueta else .6}"/>'
        f'<path d="M20,2.5 Q60,-2 100,1 T180,-1 T260,-5 T340,-11 T426,-19" fill="none" '
        f'stroke="#fff" stroke-width="1" opacity="{.55 if silueta else .5}"/>'
        f'{brillo}</g>')


# ════════════════════════════════════════════════════════════════════════
#  Iconos (dibujados con trazos, 32×32 centrados en 0,0)
# ════════════════════════════════════════════════════════════════════════

ICONOS = {
    "birrete": '<path d="M-15 -3 L0 -10 L15 -3 L0 4Z"/><path d="M-9 0 v7 q9 6 18 0 v-7"/><path d="M13 -2 v9"/><circle cx="13" cy="9" r="1.4"/>',
    "amanecer": '<path d="M-15 8 H15"/><path d="M-9 8 a9 9 0 0 1 18 0"/><path d="M0 -12 v5 M-10 -8 l3 3 M10 -8 l-3 3 M-15 0 h4 M15 0 h-4"/><path d="M-8 13 H8"/>',
    "chat": '<path d="M-14 -11 H14 V6 H-2 L-9 12 V6 H-14Z"/><circle cx="-6" cy="-2.5" r="1.4"/><circle cx="0" cy="-2.5" r="1.4"/><circle cx="6" cy="-2.5" r="1.4"/>',
    "barras": '<path d="M-14 13 H14"/><path d="M-10 13 V3 M-3 13 V-3 M4 13 V0 M11 13 V-8"/><path d="M-12 -4 L-3 -11 L4 -6 L13 -14"/>',
    "campana": '<path d="M-10 6 V-2 a10 10 0 0 1 20 0 V6 l3 4 H-13Z"/><path d="M-3 13 a3 3 0 0 0 6 0"/><path d="M0 -12 v-2"/>',
    "tablero": '<rect x="-14" y="-12" width="28" height="24" rx="2"/><path d="M-14 -5 H14 M-2 -5 V12"/><path d="M-10 8 a5 5 0 0 1 4 -8"/><path d="M2 8 h8 M2 3 h8"/>',
    "portapapeles": '<rect x="-11" y="-11" width="22" height="25" rx="2"/><rect x="-5" y="-14" width="10" height="6" rx="1.5"/><path d="M-5 3 l4 4 l7 -9"/>',
    "dona": '<circle cx="0" cy="0" r="12"/><circle cx="0" cy="0" r="5"/><path d="M0 -12 V-5 M12 0 H5"/>',
    "robot": '<rect x="-11" y="-7" width="22" height="18" rx="3"/><circle cx="-5" cy="1" r="2"/><circle cx="5" cy="1" r="2"/><path d="M-4 7 h8 M0 -7 v-5"/><circle cx="0" cy="-13" r="1.6"/><path d="M-11 1 h-3 M11 1 h3"/>',
    "chispa": '<path d="M0 -14 C1 -5 5 -1 14 0 C5 1 1 5 0 14 C-1 5 -5 1 -14 0 C-5 -1 -1 -5 0 -14Z"/><path d="M10 -12 v6 M7 -9 h6"/>',
    # insignias
    "carpeta": '<path d="M-13 -9 H-3 l3 3 H13 V11 H-13Z"/><path d="M-13 -2 H13"/>',
    "pila": '<path d="M-12 -6 L0 -12 L12 -6 L0 0Z"/><path d="M-12 0 L0 6 L12 0"/><path d="M-12 6 L0 12 L12 6"/>',
    "calendario": '<rect x="-12" y="-10" width="24" height="22" rx="2"/><path d="M-12 -3 H12 M-6 -13 v5 M6 -13 v5"/><path d="M-5 5 l3 3 l7 -7"/>',
    "llama": '<path d="M0 -14 C6 -6 11 -2 11 4 a11 11 0 0 1 -22 0 C-11 -2 -6 0 -4 -5 C-2 -1 0 -2 0 -14Z"/><path d="M0 12 a4 4 0 0 1 -4 -4 c0 -3 3 -5 4 -8 c1 3 4 5 4 8 a4 4 0 0 1 -4 4z"/>',
    "rayo": '<path d="M3 -14 L-9 2 H0 L-3 14 L9 -2 H0Z"/>',
    "estrella": '<path d="M0 -13 L3.8 -4.5 L13 -3.8 L6 2.3 L8.1 11.5 L0 6.7 L-8.1 11.5 L-6 2.3 L-13 -3.8 L-3.8 -4.5Z"/>',
    "llaves": '<path d="M-6 -11 q-5 0 -5 5 v3 q0 3 -3 3 q3 0 3 3 v3 q0 5 5 5"/><path d="M6 -11 q5 0 5 5 v3 q0 3 3 3 q-3 0 -3 3 v3 q0 5 -5 5"/>',
    "escudo": '<path d="M0 -14 L12 -9 V0 C12 7 6 12 0 14 C-6 12 -12 7 -12 0 V-9Z"/><path d="M-5 0 l4 4 l7 -8"/>',
    "personas": '<circle cx="-5" cy="-5" r="4.5"/><path d="M-14 11 a9 9 0 0 1 18 0"/><circle cx="8" cy="-3" r="3.5"/><path d="M6 6 a8 8 0 0 1 9 5"/>',
    "candado": '<rect x="-6" y="-1" width="12" height="9" rx="1.5"/><path d="M-4 -1 v-3 a4 4 0 0 1 8 0 v3"/>',
}


ESTRELLA = "M0 -13 L3.8 -4.5 L13 -3.8 L6 2.3 L8.1 11.5 L0 6.7 L-8.1 11.5 L-6 2.3 L-13 -3.8 L-3.8 -4.5Z"


def icono(nombre, x, y, color, ancho=2.2, esc=1.0):
    return (f'<g transform="translate({x},{y}) scale({esc})" fill="none" stroke="{color}" '
            f'stroke-width="{ancho}" stroke-linecap="round" stroke-linejoin="round">{ICONOS[nombre]}</g>')


def hexagono(cx, cy, r):
    pts = [(cx + r * math.cos(math.radians(60 * i - 90)), cy + r * math.sin(math.radians(60 * i - 90)))
           for i in range(6)]
    return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + "Z"


# ════════════════════════════════════════════════════════════════════════
#  Nivel estilo Steam
# ════════════════════════════════════════════════════════════════════════

def nivel_desde_xp(xp):
    """Como Steam: cada decena de niveles cuesta 100 XP más por nivel."""
    nivel, resto = 0, xp
    while True:
        costo = 100 * (nivel // 10 + 1)
        if resto < costo:
            return nivel, resto, costo
        resto -= costo
        nivel += 1


INSIGNIAS = [
    ("carpeta", "Primer repo", lambda d: d["repos"] >= 1),
    ("pila", "Coleccionista", lambda d: d["repos"] >= 10),
    ("calendario", "Constante", lambda d: d["contrib"] >= 100),
    ("llama", "Imparable", lambda d: d["contrib"] >= 500),
    ("rayo", "Racha de 7", lambda d: (d.get("racha_max") or 0) >= 7),
    ("estrella", "Primera estrella", lambda d: d["estrellas"] >= 1),
    ("llaves", "Políglota", lambda d: len(d["lenguajes"]) >= 3),
    ("escudo", "Veterano", lambda d: d["anios"] >= 1),
    ("personas", "Comunidad", lambda d: d["seguidores"] >= 10),
]


def calcular_nivel(d):
    ganadas = [ok(d) for _, _, ok in INSIGNIAS]
    xp = (d["contrib"] * 10 + d["repos"] * 50 + d["estrellas"] * 25
          + d["seguidores"] * 20 + sum(ganadas) * 100 + d["anios"] * 100)
    nivel, resto, costo = nivel_desde_xp(xp)
    return {"xp": xp, "nivel": nivel, "resto": resto, "costo": costo, "ganadas": ganadas}


def circulo_nivel(svg, cx, cy, r, nivel, size):
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="{r + 5}" fill="none" stroke="{C["sub"]}" '
            f'stroke-width="1" stroke-dasharray="2 5" class="spin"/>')
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#0b0c0f" stroke="{C["white"]}" stroke-width="2.5"/>')
    svg.t(TIT, str(nivel), cx, cy + size * 0.36, size, fill=C["white"], anchor="middle")


# ════════════════════════════════════════════════════════════════════════
#  1. Cabecera
# ════════════════════════════════════════════════════════════════════════

def cabecera(d, niv):
    H = 300
    svg = SVG(W, H, f"{PERFIL['alias']} — {PERFIL['nombre']}, {PERFIL['titulo']}. Nivel {niv['nivel']}.")
    gradientes_base(svg)
    svg.defs.append(
        f'<linearGradient id="gBg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{C["bg0"]}"/>'
        f'<stop offset="1" stop-color="#17191d"/></linearGradient>'
        '<radialGradient id="gMoon"><stop offset="0" stop-color="#fff" stop-opacity=".16"/>'
        '<stop offset=".45" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="gAvatar" cx=".5" cy=".35"><stop offset="0" stop-color="#262930"/>'
        '<stop offset="1" stop-color="#0a0b0d"/></radialGradient>'
        '<linearGradient id="gFrame" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#fff"/><stop offset=".3" stop-color="#5d626b"/>'
        '<stop offset=".5" stop-color="#fff"/><stop offset=".75" stop-color="#4a4e56"/><stop offset="1" stop-color="#fff"/>'
        '<animateTransform attributeName="gradientTransform" type="rotate" from="0 .5 .5" to="360 .5 .5" '
        'dur="5s" repeatCount="indefinite"/></linearGradient>'
        f'<clipPath id="cHead"><rect width="{W}" height="{H}" rx="6"/></clipPath>'
        '<clipPath id="cAvatar"><rect x="30" y="36" width="176" height="176" rx="2"/></clipPath>'
    )
    svg.css.append("""
.ink{stroke-dasharray:420;stroke-dashoffset:420;animation:ink 9s ease-out infinite}
@keyframes ink{0%{stroke-dashoffset:420}12%{stroke-dashoffset:0}88%{stroke-dashoffset:0;opacity:1}100%{stroke-dashoffset:0;opacity:0}}
.cut{stroke-dasharray:340;stroke-dashoffset:340;animation:cut 9s ease-in infinite}
@keyframes cut{0%,14%{stroke-dashoffset:340;opacity:1}17%{stroke-dashoffset:0;opacity:1}24%,100%{stroke-dashoffset:0;opacity:0}}
.flash{animation:flash 9s ease-out infinite}
@keyframes flash{0%,15.5%{opacity:0}17%{opacity:.22}26%,100%{opacity:0}}
.vis{animation:vis linear infinite}
""")
    svg.add('<g clip-path="url(#cHead)">')
    svg.add(f'<rect width="{W}" height="{H}" fill="url(#gBg)"/>')
    # luna y paisaje de fondo
    svg.add('<circle cx="560" cy="80" r="190" fill="url(#gMoon)"/>')
    svg.add('<circle cx="560" cy="80" r="62" fill="#fff" opacity=".045"/>')
    svg.add('<path d="M0 300 L0 250 L70 222 L150 246 L240 205 L330 240 L420 214 L520 252 L600 226 '
            'L700 250 L790 220 L860 238 L860 300Z" fill="#fff" opacity=".028"/>')
    svg.add('<path d="M0 300 L0 270 L110 250 L210 272 L300 256 L420 278 L540 258 L660 280 L760 262 '
            'L860 274 L860 300Z" fill="#000" opacity=".35"/>')
    katana(svg, 420, 262, -21, 0.98, silueta=False, opac=0.14, barrido=True)
    cenizas(svg, 0, W, 120, 310, 34, seed=11)
    svg.add(f'<rect class="flash" width="{W}" height="{H}" fill="#fff"/>')
    svg.add('</g>')
    svg.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="none" stroke="{C["line"]}"/>')

    # ── avatar con marco animado
    svg.add('<rect x="22" y="28" width="192" height="192" rx="4" fill="none" stroke="url(#gFrame)" stroke-width="3"/>')
    for (x, y, sx, sy) in [(22, 28, 1, 1), (214, 28, -1, 1), (22, 220, 1, -1), (214, 220, -1, -1)]:
        svg.add(f'<path d="M{x} {y + 18 * sy} V{y} H{x + 18 * sx}" fill="none" stroke="#fff" stroke-width="3"/>')
    svg.add('<g clip-path="url(#cAvatar)">')
    svg.add('<rect x="30" y="36" width="176" height="176" fill="url(#gAvatar)"/>')
    svg.add('<circle cx="140" cy="102" r="50" fill="#eceef1"/>')
    svg.add('<circle cx="140" cy="102" r="64" fill="#fff" opacity=".06"/>')
    svg.add('<path d="M30 190 L80 168 L120 184 L170 160 L206 176 V212 H30Z" fill="#000" opacity=".55"/>')
    katana(svg, 62, 196, -38, 0.36, silueta=True, barrido=False)
    cenizas(svg, 30, 206, 120, 214, 10, seed=3)
    svg.add('</g>')
    svg.t(TIT2, PERFIL["alias"], 118, 205, 13, fill=C["sub"], anchor="middle", tracking=4)

    # ── nombre en caligrafía con trazo de tinta
    x0 = 238
    _, wname = svg.texto(BRUSH, PERFIL["alias"], 0, 0, 66)
    svg.t(BRUSH, PERFIL["alias"], x0, 94, 66, fill=C["white"])
    svg.add(f'<path class="ink" d="M{x0 + 4} 112 Q{x0 + wname * .5} 102 {x0 + wname + 26} 106" '
            f'fill="none" stroke="#fff" stroke-width="3.2" stroke-linecap="round"/>')
    svg.add(f'<path class="cut" d="M{x0 - 10} 104 L{x0 + wname + 30} 40" fill="none" stroke="#fff" '
            f'stroke-width="2" stroke-linecap="round"/>')

    wn = svg.t(CUERPO2, PERFIL["nombre"], x0, 140, 16, fill=C["txt"])
    svg.t(CUERPO, "· " + PERFIL["titulo"], x0 + wn + 7, 140, 15, fill=C["sub"])

    # ── consola con frases que se escriben solas
    svg.add(f'<rect x="{x0}" y="154" width="392" height="32" rx="3" fill="#000" fill-opacity=".45" stroke="{C["line2"]}"/>')
    svg.t(MONO, ">", x0 + 12, 175, 14, fill=C["green"])
    frases = PERFIL["frases"]
    N, T = len(frases), 3.6
    ciclo = N * T
    ventana = 100 / N
    svg.css.append(f"@keyframes vis{{0%{{opacity:1}}{ventana - .01:.2f}%{{opacity:1}}"
                   f"{ventana:.2f}%{{opacity:0}}100%{{opacity:0}}}}")
    for i, fr in enumerate(frases):
        n = len(fr)
        w = MONO.ancho(fr, 14)
        a, b, c = ventana * .42, ventana * .86, ventana * .97
        svg.css.append(
            f"@keyframes tip{i}{{0%{{transform:scaleX(0);animation-timing-function:steps({n},end)}}"
            f"{a:.2f}%{{transform:scaleX(1)}}{b:.2f}%{{transform:scaleX(1);animation-timing-function:steps({n},end)}}"
            f"{c:.2f}%,100%{{transform:scaleX(0)}}}}"
            f"@keyframes cur{i}{{0%{{transform:translateX(0);animation-timing-function:steps({n},end)}}"
            f"{a:.2f}%{{transform:translateX({w:.1f}px)}}{b:.2f}%{{transform:translateX({w:.1f}px);"
            f"animation-timing-function:steps({n},end)}}{c:.2f}%,100%{{transform:translateX(0)}}}}")
        delay = -(((N - i) % N) * T)
        anim = f"animation-duration:{ciclo}s;animation-delay:{delay}s;animation-iteration-count:infinite"
        cid = svg.id("tip")
        svg.defs.append(f'<clipPath id="{cid}"><rect x="0" y="-16" width="{w + 2:.1f}" height="22" '
                        f'style="animation-name:tip{i};{anim}"/></clipPath>')
        g, _ = svg.texto(MONO, fr, 0, 0, 14, fill=C["txt"])
        svg.add(f'<g class="vis" style="{anim}" transform="translate({x0 + 30},175)">'
                f'<g clip-path="url(#{cid})">{g}</g>'
                f'<g style="animation-name:cur{i};{anim}"><rect class="blink" x="1" y="-13" width="8" height="16" '
                f'fill="{C["white"]}" opacity=".85"/></g></g>')

    # ── bio
    y = 210
    for linea in CUERPO.envolver(PERFIL["bio"], 14, 392)[:3]:
        svg.t(CUERPO, linea, x0, y, 14, fill=C["sub"])
        y += 19
    # chips con datos reales
    chips = [f"En GitHub desde {d['desde']}", f"{d['repos']} repositorios públicos"]
    cx = x0
    for chip in chips:
        w = CUERPO2.ancho(chip, 12) + 20
        svg.add(f'<rect x="{cx}" y="{H - 40}" width="{w:.0f}" height="22" rx="11" fill="#fff" '
                f'fill-opacity=".05" stroke="{C["line2"]}"/>')
        svg.t(CUERPO2, chip, cx + 10, H - 25, 12, fill=C["sub"])
        cx += w + 8

    # ── columna derecha: nivel, insignia destacada, estado
    xr = 652
    svg.add(f'<rect x="{xr - 10}" y="24" width="198" height="{H - 48}" rx="4" fill="#000" fill-opacity=".32" stroke="{C["line"]}"/>')
    svg.t(TIT2, "Nivel", xr + 6, 66, 24, fill=C["txt"])
    circulo_nivel(svg, xr + 140, 58, 23, niv["nivel"], 24)

    # insignia destacada = la más alta conseguida
    idx = max([i for i, g in enumerate(niv["ganadas"]) if g], default=None)
    nombre_ins = INSIGNIAS[idx][1] if idx is not None else "Recién llegado"
    ico = INSIGNIAS[idx][0] if idx is not None else "carpeta"
    yb = 98
    svg.add(f'<path d="M{xr - 2} {yb + .5}H{xr + 178}" stroke="{C["line"]}"/>')
    svg.add(f'<path d="{hexagono(xr + 22, yb + 33, 21)}" fill="#1d1f24" stroke="#fff" stroke-width="1.6"/>')
    svg.add(icono(ico, xr + 22, yb + 33, "#fff", 2, .78))
    cid = svg.id("hx")
    svg.defs.append(f'<clipPath id="{cid}"><path d="{hexagono(xr + 22, yb + 33, 21)}"/></clipPath>')
    svg.add(f'<g clip-path="url(#{cid})"><rect class="shine" x="{xr - 20}" y="{yb}" width="40" height="70" '
            f'fill="url(#gShine)" transform="rotate(20)"/></g>')
    svg.t(CUERPO, "Insignia destacada", xr + 52, yb + 25, 11.5, fill=C["dim"])
    svg.t(CUERPO2, CUERPO2.recortar(nombre_ins, 14.5, 126), xr + 52, yb + 43, 14.5, fill=C["txt"])
    svg.t(CUERPO, f"{niv['xp']:,} XP".replace(",", "."), xr + 52, yb + 59, 12, fill=C["sub"])

    # estado en partida
    ys = 176
    svg.add(f'<path d="M{xr - 2} {ys + .5}H{xr + 178}" stroke="{C["line"]}"/>')
    svg.add(f'<rect x="{xr - 2}" y="{ys + 12}" width="3" height="40" fill="{C["green"]}"/>')
    svg.add(f'<circle cx="{xr + 14}" cy="{ys + 25}" r="4" fill="{C["green"]}" class="pulse"/>')
    svg.add(f'<circle cx="{xr + 14}" cy="{ys + 25}" r="4" fill="{C["green"]}"/>')
    svg.t(TIT2, PERFIL["en_partida"][0], xr + 26, ys + 30, 15, fill=C["green"], tracking=1.2)
    svg.t(CUERPO, CUERPO.recortar(PERFIL["en_partida"][1], 13.5, 160), xr + 10, ys + 49, 13.5, fill="#b9d77f")

    # botón
    yb2 = H - 50
    svg.add(f'<rect x="{xr}" y="{yb2}" width="178" height="28" rx="2" fill="#2a2d33" stroke="{C["line2"]}"/>')
    svg.add(f'<rect x="{xr}" y="{yb2}" width="178" height="14" rx="2" fill="#fff" opacity=".05"/>')
    svg.t(TIT2, "VER REPOSITORIOS", xr + 89, yb2 + 19, 13.5, fill=C["txt"], anchor="middle", tracking=1.4)
    svg.guardar("header.svg")


# ════════════════════════════════════════════════════════════════════════
#  2. Escaparate de ilustraciones (la pieza "GIF")
# ════════════════════════════════════════════════════════════════════════

def trazo_pincel(rnd, cx, y0, y1, ancho):
    pasos = 26
    izq, der = [], []
    for i in range(pasos + 1):
        t = i / pasos
        y = y0 + (y1 - y0) * t
        w = ancho * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 1.3)) ) * (1 - 0.35 * t)
        dx = 6 * math.sin(t * 5.5)
        izq.append((cx + dx - w / 2 + rnd.uniform(-2.5, 2.5), y))
        der.append((cx + dx + w / 2 + rnd.uniform(-2.5, 2.5), y))
    pts = izq + der[::-1]
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"


def ilustracion():
    H = 340
    svg = SVG(W, H, f"Escaparate de ilustraciones: katana frente a la luna y caligrafía {PERFIL['alias']}, animado.")
    gradientes_base(svg)
    svg.css.append("""
.petal{transform-box:fill-box;transform-origin:center;animation:petal linear infinite}
@keyframes petal{0%{transform:translate(0,0) rotate(0deg);opacity:0}10%{opacity:.85}100%{transform:translate(var(--dx),var(--dy)) rotate(560deg);opacity:0}}
.cloud{animation:cloud linear infinite}
@keyframes cloud{from{transform:translateX(-260px)}to{transform:translateX(700px)}}
.slash{stroke-dasharray:760;stroke-dashoffset:760;animation:slash 7s ease-in infinite}
@keyframes slash{0%,48%{stroke-dashoffset:760;opacity:1}53%{stroke-dashoffset:0;opacity:1}64%,100%{stroke-dashoffset:0;opacity:0}}
.wflash{animation:wflash 7s ease-out infinite}
@keyframes wflash{0%,51%{opacity:0}53%{opacity:.2}66%,100%{opacity:0}}
.reveal{transform-box:fill-box;transform-origin:top;animation:reveal 8s cubic-bezier(.3,.7,.2,1) infinite}
@keyframes reveal{0%{transform:scaleY(0)}28%{transform:scaleY(1)}90%{transform:scaleY(1);opacity:1}100%{transform:scaleY(1);opacity:0}}
.drop{transform-box:fill-box;transform-origin:center;animation:drop 8s ease-out infinite}
@keyframes drop{0%,24%{transform:scale(0);opacity:0}30%{transform:scale(1.15);opacity:1}90%{transform:scale(1);opacity:1}100%{opacity:0}}
.moonbreath{animation:mb 6s ease-in-out infinite}
@keyframes mb{0%,100%{opacity:.18}50%{opacity:.32}}
.rain{animation:rain linear infinite}
@keyframes rain{from{transform:translateY(-60px)}to{transform:translateY(320px)}}
.sigil{animation:glow 4s ease-in-out infinite}
""")
    panel(svg, "ESCAPARATE DE ILUSTRACIONES", "Tinta, luna y acero")
    # ── marco principal
    x, y, w, h = 14, 54, 600, 272
    svg.defs.append(
        f'<clipPath id="cMain"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/></clipPath>'
        f'<clipPath id="cSide"><rect x="626" y="{y}" width="220" height="{h}" rx="2"/></clipPath>'
        '<linearGradient id="gSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050608"/>'
        '<stop offset=".7" stop-color="#15171c"/><stop offset="1" stop-color="#202329"/></linearGradient>'
        '<radialGradient id="gHalo"><stop offset="0" stop-color="#fff" stop-opacity=".55"/>'
        '<stop offset=".35" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="gMoonFace" cx=".38" cy=".35"><stop offset="0" stop-color="#ffffff"/>'
        '<stop offset="1" stop-color="#c9cdd3"/></radialGradient>'
    )
    svg.add('<g clip-path="url(#cMain)">')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gSky)"/>')
    rnd = random.Random(21)
    estrellas = "".join(f'<circle cx="{rnd.uniform(x, x + w):.0f}" cy="{rnd.uniform(y, y + 160):.0f}" '
                        f'r="{rnd.choice([.6, .8, 1])}" fill="#fff" opacity="{rnd.uniform(.2, .7):.2f}"/>'
                        for _ in range(60))
    svg.add(estrellas)
    mx, my = 420, 140
    svg.add(f'<circle class="moonbreath" cx="{mx}" cy="{my}" r="150" fill="url(#gHalo)"/>')
    svg.add(f'<circle cx="{mx}" cy="{my}" r="72" fill="url(#gMoonFace)"/>')
    for (a, b, r) in [(-22, -14, 9), (18, 20, 13), (26, -24, 6), (-30, 26, 7)]:
        svg.add(f'<circle cx="{mx + a}" cy="{my + b}" r="{r}" fill="#000" opacity=".07"/>')
    # nubes
    for i, (cy, ww, dur, dl, op) in enumerate([(120, 220, 38, -5, .10), (168, 300, 52, -30, .08), (96, 160, 30, -18, .07)]):
        svg.add(f'<g class="cloud" style="animation-duration:{dur}s;animation-delay:{dl}s">'
                f'<ellipse cx="{x}" cy="{cy}" rx="{ww / 2}" ry="9" fill="#fff" opacity="{op}"/>'
                f'<ellipse cx="{x + 40}" cy="{cy - 7}" rx="{ww / 3}" ry="8" fill="#fff" opacity="{op}"/></g>')
    # montañas
    svg.add(f'<path d="M{x} {y + h} L{x} 240 L70 205 L130 228 L200 180 L270 222 L330 200 L400 236 L470 196 '
            f'L540 230 L{x + w} 210 L{x + w} {y + h}Z" fill="#2a2d33" opacity=".75"/>')
    svg.add(f'<path d="M{x} {y + h} L{x} 270 L90 248 L170 268 L250 238 L350 266 L430 250 L520 272 '
            f'L{x + w} 256 L{x + w} {y + h}Z" fill="#14161a"/>')
    svg.add(f'<path d="M{x} {y + h} L{x} 300 L120 288 L260 302 L380 290 L500 304 L{x + w} 294 L{x + w} {y + h}Z" fill="#08090b"/>')
    # katana cruzando la luna
    katana(svg, 150, 268, -24, 0.92, silueta=True, barrido=True)
    # pétalos / ceniza
    rnd = random.Random(5)
    petalos = []
    for _ in range(26):
        px, py = rnd.uniform(x - 40, x + w), rnd.uniform(y - 30, y + 120)
        petalos.append(
            f'<ellipse class="petal" cx="{px:.0f}" cy="{py:.0f}" rx="{rnd.uniform(2.5, 4.5):.1f}" '
            f'ry="{rnd.uniform(1.2, 2):.1f}" fill="#fff" opacity=".8" style="--dx:{rnd.uniform(120, 260):.0f}px;'
            f'--dy:{rnd.uniform(180, 300):.0f}px;animation-duration:{rnd.uniform(7, 13):.1f}s;'
            f'animation-delay:{-rnd.uniform(0, 13):.1f}s"/>')
    svg.add("".join(petalos))
    # corte de katana + destello
    svg.add(f'<path class="slash" d="M{x - 10} {y + h - 40} L{x + w + 10} {y + 30}" stroke="#fff" '
            f'stroke-width="2.4" stroke-linecap="round"/>')
    svg.add(f'<rect class="wflash" x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff"/>')
    # firma
    svg.t(BRUSH, PERFIL["alias"], x + 22, y + 50, 32, fill="#fff", opacity=".92")
    svg.add(f'<rect class="sigil" x="{x + w - 52}" y="{y + h - 52}" width="34" height="34" rx="3" fill="none" '
            f'stroke="#fff" stroke-width="2"/>')
    svg.t(BRUSH, "LL", x + w - 35, y + h - 26, 18, fill="#fff", anchor="middle")
    svg.add('</g>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="none" stroke="{C["line2"]}"/>')

    # ── marco lateral: trazo de tinta vertical con caligrafía
    sx, sw = 626, 220
    svg.add('<g clip-path="url(#cSide)">')
    svg.add(f'<rect x="{sx}" y="{y}" width="{sw}" height="{h}" fill="#0b0c0e"/>')
    rnd = random.Random(9)
    lluvia = "".join(
        f'<path class="rain" d="M{rnd.uniform(sx, sx + sw):.0f} {rnd.uniform(y - 40, y + h):.0f} l-3 14" '
        f'stroke="#fff" stroke-width="1" opacity="{rnd.uniform(.08, .25):.2f}" '
        f'style="animation-duration:{rnd.uniform(1.4, 2.6):.1f}s;animation-delay:{-rnd.uniform(0, 3):.1f}s"/>'
        for _ in range(38))
    svg.add(lluvia)
    pincel = trazo_pincel(random.Random(4), sx + sw / 2, y + 22, y + h - 18, 92)
    svg.add(f'<g class="reveal"><path d="{pincel}" fill="#eceef1"/>')
    rnd = random.Random(12)
    for _ in range(9):  # pincel seco
        xx = sx + sw / 2 + rnd.uniform(-34, 34)
        y_ini = y + h - rnd.uniform(34, 46)
        svg.add(f'<path d="M{xx:.0f} {y_ini:.0f} q{rnd.uniform(-4, 4):.0f} 14 {rnd.uniform(-6, 6):.0f} '
                f'{rnd.uniform(24, 40):.0f}" stroke="#eceef1" stroke-width="{rnd.uniform(1, 2.6):.1f}" '
                f'fill="none" stroke-linecap="round"/>')
    letras = list(PERFIL["alias"])
    paso = (h - 96) / max(len(letras) - 1, 1)
    for i, ch in enumerate(letras):
        svg.t(BRUSH, ch, sx + sw / 2 + 3, y + 62 + i * paso, 36, fill="#0b0c0e", anchor="middle")
    svg.add('</g>')
    for (dx, dy, r) in [(-70, 40, 5), (64, 120, 3.5), (-58, 200, 4), (70, 236, 2.5), (54, 60, 2)]:
        svg.add(f'<circle class="drop" cx="{sx + sw / 2 + dx}" cy="{y + dy}" r="{r}" fill="#eceef1"/>')
    svg.add('</g>')
    svg.add(f'<rect x="{sx}" y="{y}" width="{sw}" height="{h}" rx="2" fill="none" stroke="{C["line2"]}"/>')
    svg.guardar("ilustracion.svg")


# ════════════════════════════════════════════════════════════════════════
#  3. Escaparate de logros
# ════════════════════════════════════════════════════════════════════════

def logros():
    H = 224
    total = len(LOGROS)
    hechos = sum(1 for *_, ok in LOGROS if ok)
    pct = round(100 * hechos / total)
    svg = SVG(W, H, f"Escaparate de logros: {hechos} de {total} desbloqueados.")
    gradientes_base(svg)
    svg.defs.append(
        '<linearGradient id="gTile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2d34"/>'
        '<stop offset="1" stop-color="#14161a"/></linearGradient>')
    panel(svg, "ESCAPARATE DE LOGROS", f"{hechos} de {total} logros")
    paso = 82
    x0 = (W - ((total - 1) * paso + 62)) / 2
    for i, (ico, nombre, ok) in enumerate(LOGROS):
        x = x0 + i * paso
        y = 58
        cx, cy = x + 31, y + 31
        if ok:
            svg.add(f'<rect x="{x}" y="{y}" width="62" height="62" rx="4" fill="url(#gTile)" stroke="#9aa0a9" stroke-width="1.2"/>')
            svg.add(f'<rect x="{x + 3}" y="{y + 3}" width="56" height="56" rx="2" fill="none" stroke="#fff" stroke-opacity=".08"/>')
            svg.add(icono(ico, cx, cy, "#fff", 2.2))
            cid = svg.id("lg")
            svg.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="62" height="62" rx="4"/></clipPath>')
            svg.add(f'<g clip-path="url(#{cid})"><g transform="translate({x},{y})"><rect class="shine" '
                    f'style="animation-delay:{i * .35:.2f}s" x="-30" y="-20" width="34" height="110" '
                    f'fill="url(#gShine)" transform="rotate(18)"/></g></g>')
            color = C["txt"]
        else:
            svg.add(f'<rect x="{x}" y="{y}" width="62" height="62" rx="4" fill="#0e0f12" stroke="{C["faint"]}" stroke-dasharray="4 3"/>')
            svg.add(icono(ico, cx, cy, "#4a4e56", 2.2))
            svg.add(f'<circle cx="{x + 54}" cy="{y + 8}" r="10" fill="#1c1e23" stroke="{C["faint"]}"/>')
            svg.add(icono("candado", x + 54, y + 7.5, C["sub"], 1.6, .72))
            color = C["dim"]
        lineas = CUERPO2.envolver(nombre, 11.5, 78)[:2]
        for j, l in enumerate(lineas):
            svg.t(CUERPO2, l, cx, y + 82 + j * 14, 11.5, fill=color, anchor="middle")
        if not ok:
            svg.t(CUERPO, "en progreso", cx, y + 82 + len(lineas) * 14, 10.5, fill=C["faint"], anchor="middle")
    # progreso
    yb = 184
    svg.t(CUERPO, f"{hechos} de {total} logros desbloqueados ({pct} %)", 30, yb, 13, fill=C["sub"])
    svg.t(CUERPO, "Los bloqueados son mi siguiente meta", W - 30, yb, 13, fill=C["dim"], anchor="end")
    svg.add(f'<rect x="30" y="{yb + 12}" width="{W - 60}" height="10" rx="2" fill="#000" fill-opacity=".5" stroke="{C["line2"]}"/>')
    svg.add(f'<rect class="grow" x="31" y="{yb + 13}" width="{(W - 62) * hechos / total:.0f}" height="8" rx="1.5" fill="url(#gBar)"/>')
    svg.guardar("logros.svg")


# ════════════════════════════════════════════════════════════════════════
#  4. Escaparate de objetos (stack técnico)
# ════════════════════════════════════════════════════════════════════════

def objetos():
    H = 236
    svg = SVG(W, H, "Escaparate de objetos: " + ", ".join(n for _, n, _ in OBJETOS) + ".")
    gradientes_base(svg)
    svg.css.append("""
.leg{animation:leg 2.6s ease-in-out infinite}
@keyframes leg{0%,100%{opacity:.25}50%{opacity:.7}}
.float{transform-box:fill-box;transform-origin:center;animation:float 3.6s ease-in-out infinite}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}
""")
    panel(svg, "ESCAPARATE DE OBJETOS", f"Inventario técnico · {len(OBJETOS)} objetos")
    n = len(OBJETOS)
    tw, paso = 96, 104
    x0 = (W - ((n - 1) * paso + tw)) / 2
    for i, (mono, nombre, rar) in enumerate(OBJETOS):
        col, etiqueta = RAREZA[rar]
        x, y = x0 + i * paso, 56
        prog = rar == "progreso"
        rid = svg.id("rg")
        svg.defs.append(f'<radialGradient id="{rid}" cy=".45"><stop offset="0" stop-color="{col}" '
                        f'stop-opacity="{.06 if prog else .28}"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        dash = ' stroke-dasharray="4 3"' if prog else ""
        svg.add(f'<rect x="{x}" y="{y}" width="{tw}" height="162" rx="3" fill="#0e0f12" stroke="{col}" '
                f'stroke-opacity="{.9 if not prog else .8}"{dash}/>')
        svg.add(f'<rect x="{x + 1}" y="{y + 1}" width="{tw - 2}" height="96" fill="url(#{rid})"/>')
        if rar == "legendario":
            svg.add(f'<rect class="leg" x="{x + 1}" y="{y + 1}" width="{tw - 2}" height="96" fill="url(#{rid})"/>')
        cx, cy = x + tw / 2, y + 50
        retraso = f'style="animation-delay:{-i * .45:.2f}s"'
        svg.add(f'<g class="float" {retraso}>')
        svg.add(f'<path d="{hexagono(cx, cy, 30)}" fill="#16181c" stroke="{col}" stroke-width="{2 if not prog else 1.4}"{dash}/>')
        svg.add(f'<path d="{hexagono(cx, cy, 23)}" fill="none" stroke="{col}" stroke-opacity=".35"/>')
        svg.t(MONO, mono, cx, cy + 6.5, 18 if len(mono) < 3 else 15, fill=("#55595f" if prog else "#fff"), anchor="middle")
        svg.add('</g>')
        if not prog:
            cid = svg.id("ob")
            svg.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{tw}" height="162" rx="3"/></clipPath>')
            svg.add(f'<g clip-path="url(#{cid})"><g transform="translate({x},{y})"><rect class="shine" '
                    f'style="animation-delay:{1.2 + i * .3:.2f}s" x="-30" y="-30" width="30" height="230" '
                    f'fill="url(#gShine)" opacity=".6" transform="rotate(16)"/></g></g>')
        lineas = CUERPO2.envolver(nombre, 12, 84)[:2]
        yl = y + 116 if len(lineas) == 2 else y + 123
        for j, l in enumerate(lineas):
            svg.t(CUERPO2, l, cx, yl + j * 15, 12, fill=(C["dim"] if prog else C["txt"]), anchor="middle")
        svg.t(TIT2, etiqueta, cx, y + 152, 10.5, fill=col if not prog else C["dim"], anchor="middle", tracking=1.2)
        svg.add(f'<rect x="{x + 1}" y="{y + 159}" width="{tw - 2}" height="2.5" fill="{col}" opacity="{.4 if prog else 1}"/>')
    svg.guardar("objetos.svg")


# ════════════════════════════════════════════════════════════════════════
#  5. Actividad reciente (datos reales)
# ════════════════════════════════════════════════════════════════════════

def capsula(svg, x, y, w, h, nombre):
    semilla = int(hashlib.md5(nombre.encode()).hexdigest()[:8], 16)
    rnd = random.Random(semilla)
    cid = svg.id("cap")
    svg.defs.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/></clipPath>')
    tono = rnd.choice(["#1b1d22", "#202329", "#17191d", "#24272d"])
    svg.add(f'<g clip-path="url(#{cid})"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{tono}"/>')
    estilo = rnd.randint(0, 2)
    if estilo == 0:
        for k in range(9):
            xx = x - 40 + k * 28 + rnd.uniform(-6, 6)
            svg.add(f'<path d="M{xx:.0f} {y + h} L{xx + 60:.0f} {y}" stroke="#fff" stroke-width="{rnd.uniform(4, 16):.0f}" '
                    f'opacity="{rnd.uniform(.03, .1):.2f}"/>')
    elif estilo == 1:
        cx, cy = x + w * rnd.uniform(.55, .8), y + h * rnd.uniform(.3, .6)
        for r in range(10, 120, 14):
            svg.add(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r}" fill="none" stroke="#fff" opacity="{.16 - r / 900:.2f}"/>')
    else:
        pts = " ".join(f"{x + i * w / 8:.0f},{y + h - rnd.uniform(10, h - 10):.0f}" for i in range(9))
        svg.add(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="2" opacity=".25"/>')
        svg.add(f'<path d="M{x} {y + h * .7:.0f} H{x + w}" stroke="#fff" opacity=".08"/>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gHead)"/>')
    iniciales = "".join(p[0] for p in re.split(r"[-_\s.]+", nombre) if p)[:3].upper() or nombre[:2].upper()
    svg.t(TIT, iniciales, x + 14, y + h - 14, 34, fill="#fff", opacity=".92")
    svg.add('</g>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="none" stroke="{C["line2"]}"/>')


def fecha_corta(iso):
    f = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).date()
    return f"{f.day} {MESES[f.month - 1]} {f.year}"


def actividad(d):
    recientes = d["recientes"][:3]
    filas = max(1, len(recientes))
    H = 56 + filas * 88 + 6
    derecha = (f"{d['contrib']:,} contribuciones en el último año".replace(",", ".")
               if d["contrib"] is not None else "")
    svg = SVG(W, H, "Actividad reciente: " + ", ".join(r["nombre"] for r in recientes))
    gradientes_base(svg)
    panel(svg, "ACTIVIDAD RECIENTE", derecha)
    if not recientes:
        svg.add(f'<rect x="14" y="54" width="{W - 28}" height="76" rx="3" fill="#000" fill-opacity=".25" stroke="{C["line"]}"/>')
        svg.t(CUERPO2, "Aún no hay repositorios públicos.", 34, 88, 16, fill=C["txt"])
        svg.t(CUERPO, "La primera partida está por empezar.", 34, 110, 13.5, fill=C["sub"])
    for i, r in enumerate(recientes):
        y = 54 + i * 88
        svg.add(f'<rect x="14" y="{y}" width="{W - 28}" height="78" rx="3" fill="#000" fill-opacity=".25" stroke="{C["line"]}"/>')
        capsula(svg, 20, y + 6, 176, 66, r["nombre"])
        svg.t(CUERPO2, CUERPO2.recortar(r["nombre"], 17, 400), 214, y + 30, 17, fill=C["txt"])
        desc = CUERPO.limpiar(r.get("descripcion")) or "Sin descripción"
        svg.t(CUERPO, CUERPO.recortar(desc, 13.5, 410), 214, y + 52, 13.5, fill=C["sub"])
        svg.t(CUERPO, "última sesión el " + fecha_corta(r["actualizado"]), W - 30, y + 30, 13, fill=C["dim"], anchor="end")
        detalle = r.get("lenguaje") or "—"
        g, wd = svg.texto(CUERPO2, detalle, 0, 0, 13)
        xs = W - 30
        if r.get("estrellas"):
            txt_e = str(r["estrellas"])
            we = CUERPO2.ancho(txt_e, 13)
            svg.t(CUERPO2, txt_e, xs, y + 52, 13, fill=C["sub"], anchor="end")
            svg.add(f'<g transform="translate({xs - we - 10},{y + 47.5}) scale(.42)" fill="{C["sub"]}">'
                    f'<path d="{ESTRELLA}"/></g>')
            xs -= we + 26
        svg.t(CUERPO2, detalle, xs, y + 52, 13, fill=C["sub"], anchor="end")
        svg.add(f'<circle cx="{xs - wd - 10}" cy="{y + 47.5}" r="4" fill="#fff" opacity=".75"/>')
    svg.guardar("actividad.svg")


# ════════════════════════════════════════════════════════════════════════
#  6. Insignias y estadísticas (datos reales)
# ════════════════════════════════════════════════════════════════════════

def insignias(d, niv):
    H = 352
    ganadas = niv["ganadas"]
    svg = SVG(W, H, f"Nivel {niv['nivel']}, {sum(ganadas)} insignias de {len(INSIGNIAS)}.")
    gradientes_base(svg)
    panel(svg, "INSIGNIAS Y ESTADÍSTICAS", f"{niv['xp']:,} XP en total".replace(",", "."))
    # nivel
    svg.add(f'<rect x="14" y="54" width="268" height="104" rx="3" fill="#000" fill-opacity=".25" stroke="{C["line"]}"/>')
    circulo_nivel(svg, 66, 100, 32, niv["nivel"], 30)
    svg.t(TIT2, f"Nivel {niv['nivel']}", 114, 92, 22, fill=C["txt"])
    falta = niv["costo"] - niv["resto"]
    svg.t(CUERPO, f"Faltan {falta} XP para el nivel {niv['nivel'] + 1}", 114, 112, 12.5, fill=C["sub"])
    svg.add(f'<rect x="114" y="122" width="152" height="8" rx="2" fill="#000" fill-opacity=".6" stroke="{C["line2"]}"/>')
    svg.add(f'<rect class="grow" x="115" y="123" width="{150 * niv["resto"] / niv["costo"]:.0f}" height="6" rx="1.5" fill="url(#gBar)"/>')
    # estadísticas
    def num(v):
        return "—" if v is None else f"{v:,}".replace(",", ".")
    stats = [("Repositorios", num(d["repos"])), ("Estrellas", num(d["estrellas"])),
             ("Seguidores", num(d["seguidores"])), ("Contribuciones (año)", num(d["contrib"])),
             ("Racha actual", "—" if d.get("racha") is None else f"{d['racha']} días"),
             ("Racha máxima", "—" if d.get("racha_max") is None else f"{d['racha_max']} días")]
    for i, (lab, val) in enumerate(stats):
        col, fila = i % 3, i // 3
        x, y = 296 + col * 186, 54 + fila * 54
        svg.add(f'<rect x="{x}" y="{y}" width="176" height="48" rx="3" fill="#000" fill-opacity=".25" stroke="{C["line"]}"/>')
        svg.t(CUERPO, lab, x + 12, y + 17, 11.5, fill=C["dim"])
        svg.t(TIT, val, x + 12, y + 40, 22, fill=C["white"])
    # insignias
    y0 = 176
    svg.t(TIT2, f"INSIGNIAS  {sum(ganadas)}/{len(INSIGNIAS)}", 18, y0 + 4, 14, fill=C["sub"], tracking=1.2)
    svg.add(f'<path d="M150 {y0}H{W - 18}" stroke="{C["line"]}"/>')
    paso = (W - 36) / len(INSIGNIAS)
    for i, ((ico, nombre, _), ok) in enumerate(zip(INSIGNIAS, ganadas)):
        cx, cy = 18 + paso * (i + .5), y0 + 46
        if ok:
            svg.add(f'<path d="{hexagono(cx, cy, 27)}" fill="#1d1f24" stroke="#fff" stroke-width="1.8"/>')
            svg.add(f'<path d="{hexagono(cx, cy, 21)}" fill="none" stroke="#fff" stroke-opacity=".25"/>')
            svg.add(icono(ico, cx, cy, "#fff", 2.1, .82))
            cid = svg.id("ih")
            svg.defs.append(f'<clipPath id="{cid}"><path d="{hexagono(cx, cy, 27)}"/></clipPath>')
            svg.add(f'<g clip-path="url(#{cid})"><g transform="translate({cx - 30},{cy - 30})"><rect class="shine" '
                    f'style="animation-delay:{2 + i * .3:.2f}s" x="-30" y="-20" width="28" height="100" '
                    f'fill="url(#gShine)" transform="rotate(18)"/></g></g>')
        else:
            svg.add(f'<path d="{hexagono(cx, cy, 27)}" fill="#0e0f12" stroke="{C["faint"]}" stroke-dasharray="4 3"/>')
            svg.add(icono(ico, cx, cy, "#3f434b", 2.1, .82))
        svg.t(CUERPO2, nombre, cx, cy + 46, 11, fill=C["txt"] if ok else C["dim"], anchor="middle")
    # lenguajes
    y1 = 318
    svg.t(TIT2, "LENGUAJES MÁS USADOS", 18, y1 - 2, 14, fill=C["sub"], tracking=1.2)
    total = sum(d["lenguajes"].values()) or 1
    top = [(k, v) for k, v in d["lenguajes"].most_common(5) if v / total >= .01]
    tonos = ["#ffffff", "#c2c6cd", "#8b9099", "#5e636c", "#40444b"]
    x = 18
    ancho_barra = W - 36
    svg.add(f'<rect x="18" y="{y1 + 8}" width="{ancho_barra}" height="8" rx="2" fill="#000" fill-opacity=".5"/>')
    leyenda_x = 200
    for (nombre, v), tono in zip(top, tonos):
        w = ancho_barra * v / total
        svg.add(f'<rect class="grow" x="{x:.1f}" y="{y1 + 8}" width="{max(w - 1.5, 1):.1f}" height="8" fill="{tono}"/>')
        x += w
    for (nombre, v), tono in zip(top, tonos):
        et = f"{nombre} {round(100 * v / total)} %"
        svg.add(f'<circle cx="{leyenda_x}" cy="{y1 - 6.5}" r="4" fill="{tono}"/>')
        leyenda_x += 10 + svg.t(CUERPO, et, leyenda_x + 9, y1 - 2, 12, fill=C["sub"]) + 16
    if not top:
        svg.t(CUERPO, "Aparecerán cuando publiques código", 200, y1 - 2, 12, fill=C["dim"])
    svg.guardar("insignias.svg")


# ════════════════════════════════════════════════════════════════════════
#  7. Juego favorito / fuera del código
# ════════════════════════════════════════════════════════════════════════

def fuera_del_codigo():
    H = 222
    j = JUEGO_FAVORITO
    svg = SVG(W, H, f"Juego favorito: {j['nombre']}. {j['tambien']}. {j['derecha']}.")
    gradientes_base(svg)
    svg.css.append("""
.storm{transform-box:fill-box;transform-origin:center;animation:storm 6s ease-in-out infinite}
@keyframes storm{0%{transform:scale(1.25);opacity:.15}60%{transform:scale(.62);opacity:.9}100%{transform:scale(.62);opacity:0}}
.eq{transform-box:fill-box;transform-origin:50% 100%;animation:eq .9s ease-in-out infinite alternate}
@keyframes eq{from{transform:scaleY(.25)}to{transform:scaleY(1)}}
.scan{animation:scan 3.5s linear infinite}
@keyframes scan{from{transform:translateY(-10px)}to{transform:translateY(160px)}}
""")
    panel(svg, "JUEGO FAVORITO", j["derecha"])
    x, y, w, h = 14, 54, 300, 154
    svg.defs.append(f'<clipPath id="cGame"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2"/></clipPath>'
                    '<radialGradient id="gStorm"><stop offset=".6" stop-color="#fff" stop-opacity="0"/>'
                    '<stop offset="1" stop-color="#fff" stop-opacity=".35"/></radialGradient>')
    svg.add('<g clip-path="url(#cGame)">')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#111215"/>')
    for k in range(0, w, 20):
        svg.add(f'<path d="M{x + k} {y} V{y + h}" stroke="#fff" opacity=".04"/>')
    for k in range(0, h, 20):
        svg.add(f'<path d="M{x} {y + k} H{x + w}" stroke="#fff" opacity=".04"/>')
    cx, cy = x + 196, y + 76
    for dl in (0, -2, -4):
        svg.add(f'<circle class="storm" style="animation-delay:{dl}s" cx="{cx}" cy="{cy}" r="74" fill="url(#gStorm)" '
                f'stroke="#fff" stroke-width="1.5"/>')
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="20" fill="none" stroke="#fff" stroke-width="1.6"/>')
    svg.add(f'<path d="M{cx - 30} {cy}h18 M{cx + 12} {cy}h18 M{cx} {cy - 30}v18 M{cx} {cy + 12}v18" stroke="#fff" stroke-width="1.6"/>')
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="2.2" fill="#fff"/>')
    svg.add(f'<rect class="scan" x="{x}" y="{y}" width="{w}" height="2" fill="#fff" opacity=".12"/>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gHead)"/>')
    svg.t(TIT, j["nombre"].upper(), x + 16, y + h - 18, 30, fill="#fff", tracking=1.5)
    svg.add('</g>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="none" stroke="{C["line2"]}"/>')
    # datos
    tx = 336
    svg.t(CUERPO2, j["nombre"], tx, 84, 24, fill=C["txt"])
    svg.t(CUERPO, j["tambien"], tx, 106, 14, fill=C["sub"])
    for i, (k, v) in enumerate(j["datos"]):
        col, fila = i % 2, i // 2
        bx, by = tx + col * 256, 122 + fila * 44
        svg.add(f'<rect x="{bx}" y="{by}" width="246" height="38" rx="3" fill="#000" fill-opacity=".25" stroke="{C["line"]}"/>')
        svg.t(CUERPO, k, bx + 12, by + 15, 11, fill=C["dim"])
        svg.t(CUERPO2, CUERPO2.recortar(v, 13.5, 222), bx + 12, by + 31, 13.5, fill=C["txt"])
    # ecualizador "en directo"
    ex = W - 58
    for k, (alto, dl) in enumerate([(14, 0), (22, -.3), (10, -.6), (18, -.15)]):
        svg.add(f'<rect class="eq" style="animation-delay:{dl}s" x="{ex + k * 7}" y="{84 - alto}" width="4" height="{alto}" fill="#fff" opacity=".85"/>')
    svg.guardar("fuera-del-codigo.svg")


# ════════════════════════════════════════════════════════════════════════
#  8. Botones y cierre
# ════════════════════════════════════════════════════════════════════════

def boton(nombre, texto, ico):
    w, h = 200, 40
    svg = SVG(w, h, texto)
    svg.defs.append('<linearGradient id="gBtn" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34373e"/>'
                    '<stop offset="1" stop-color="#1d1f24"/></linearGradient>'
                    '<linearGradient id="gShine" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                    '<stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                    f'<clipPath id="cb"><rect width="{w}" height="{h}" rx="3"/></clipPath>')
    svg.css.append(".shine{animation:shine 5s ease-in-out infinite}"
                   "@keyframes shine{0%{transform:translateX(-60px)}30%{transform:translateX(260px)}100%{transform:translateX(260px)}}")
    svg.add(f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="3" fill="url(#gBtn)" stroke="#4a4e56"/>')
    svg.add('<g clip-path="url(#cb)"><rect class="shine" x="0" y="-10" width="40" height="60" fill="url(#gShine)" transform="rotate(15)"/></g>')
    iconos_btn = {
        "carpeta": icono("carpeta", 24, 20, "#fff", 2, .62),
        "play": '<path d="M18 12 L31 20 L18 28Z" fill="#fff"/>',
        "camara": '<g transform="translate(24,20)" fill="none" stroke="#fff" stroke-width="1.8">'
                  '<rect x="-9" y="-9" width="18" height="18" rx="5"/><circle r="4.2"/><circle cx="5" cy="-5" r=".8" fill="#fff"/></g>',
    }
    svg.add(iconos_btn[ico])
    svg.t(TIT2, texto, 44 + (w - 56) / 2, 26, 14.5, fill=C["txt"], anchor="middle", tracking=1.4)
    svg.guardar(nombre)


def cierre():
    H = 92
    svg = SVG(W, H, DESPEDIDA)
    gradientes_base(svg)
    svg.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="4" fill="url(#gPanel)" stroke="{C["line"]}"/>')
    katana(svg, 341, 38, 0, 0.62, silueta=False, opac=.9, barrido=True)
    svg.add(f'<path d="M30 38H226 M634 38H830" stroke="{C["line2"]}"/>')
    svg.t(CUERPO, DESPEDIDA, W / 2, 72, 14, fill=C["sub"], anchor="middle")
    svg.t(BRUSH, PERFIL["alias"], W - 28, 76, 22, fill="#fff", anchor="end", opacity=".85")
    svg.guardar("footer.svg")


# ════════════════════════════════════════════════════════════════════════
#  Datos de GitHub
# ════════════════════════════════════════════════════════════════════════

DEMO = {
    "usuario": "ll4nzz", "repos": 6, "estrellas": 3, "seguidores": 4, "contrib": 214,
    "racha": 5, "racha_max": 12, "anios": 1, "desde": 2025,
    "lenguajes": Counter({"Python": 52, "Jupyter Notebook": 27, "JavaScript": 21}),
    "recientes": [
        {"nombre": "analisis-comparativo-cartera", "descripcion": "Pipeline en Python que compara cortes de Excel y detecta cambios por gestión",
         "lenguaje": "Python", "estrellas": 2, "actualizado": "2026-12-03T15:00:00Z"},
        {"nombre": "monitor-productividad", "descripcion": "Notebook de Colab con alertas de productividad por WhatsApp",
         "lenguaje": "Jupyter Notebook", "estrellas": 1, "actualizado": "2026-11-28T15:00:00Z"},
        {"nombre": "difusion-whatsapp-apps-script", "descripcion": "Campañas automáticas de WhatsApp con Google Apps Script",
         "lenguaje": "JavaScript", "estrellas": 0, "actualizado": "2026-11-20T15:00:00Z"},
    ],
}


def api(url, token, cuerpo=None):
    req = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode() if cuerpo else None,
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
                 "User-Agent": "perfil-estilo-steam", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def rachas(dias, hoy):
    """dias: lista de (fecha, cuenta) ordenada. Devuelve (actual, máxima)."""
    maxima = run = 0
    for _, c in dias:
        run = run + 1 if c > 0 else 0
        maxima = max(maxima, run)
    actual = 0
    pendientes = [x for x in dias if x[0] <= hoy]
    if pendientes and pendientes[-1][1] == 0:  # hoy aún sin contribuir: no rompe la racha
        pendientes = pendientes[:-1]
    for _, c in reversed(pendientes):
        if c == 0:
            break
        actual += 1
    return actual, maxima


def obtener_datos(usuario, token):
    base = "https://api.github.com"
    u = api(f"{base}/users/{usuario}", token)
    repos = []
    for pagina in range(1, 6):
        lote = api(f"{base}/users/{usuario}/repos?per_page=100&page={pagina}&type=owner&sort=pushed", token)
        repos += lote
        if len(lote) < 100:
            break
    propios = [r for r in repos if not r.get("fork") and not r.get("private")]
    lenguajes = Counter()
    for r in propios[:20]:
        try:
            for k, v in api(r["languages_url"], token).items():
                lenguajes[k] += v
        except Exception:
            if r.get("language"):
                lenguajes[r["language"]] += 1
    recientes = [r for r in propios if r["name"].lower() != usuario.lower() and not r.get("archived")]
    recientes.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    creado = dt.datetime.fromisoformat(u["created_at"].replace("Z", "+00:00"))
    hoy = dt.datetime.now(dt.timezone.utc)
    d = {
        "usuario": u["login"], "repos": u.get("public_repos", len(propios)),
        "estrellas": sum(r.get("stargazers_count", 0) for r in propios),
        "seguidores": u.get("followers", 0), "desde": creado.year,
        "anios": int((hoy - creado).days // 365), "lenguajes": lenguajes,
        "contrib": None, "racha": None, "racha_max": None,
        "recientes": [{"nombre": r["name"], "descripcion": r.get("description"),
                       "lenguaje": r.get("language"), "estrellas": r.get("stargazers_count", 0),
                       "actualizado": r.get("pushed_at") or r.get("updated_at")} for r in recientes[:3]],
    }
    try:
        q = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar"
             "{totalContributions weeks{contributionDays{date contributionCount}}}}}}")
        res = api(f"{base}/graphql", token, {"query": q, "variables": {"login": usuario}})
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        dias = sorted((dt.date.fromisoformat(x["date"]), x["contributionCount"])
                      for w in cal["weeks"] for x in w["contributionDays"])
        d["contrib"] = cal["totalContributions"]
        d["racha"], d["racha_max"] = rachas(dias, hoy.date())
    except Exception as e:
        print(f"Aviso: sin calendario de contribuciones ({e}); uso búsqueda de commits.")
        try:
            desde = (hoy - dt.timedelta(days=365)).date().isoformat()
            s = api(f"{base}/search/commits?q=author:{usuario}+author-date:>{desde}&per_page=1", token)
            d["contrib"] = s.get("total_count", 0)
        except Exception as e2:
            print(f"Aviso: tampoco pude contar commits ({e2}).")
    return d


def actualizar_readme(usuario):
    readme = RAIZ / "README.md"
    if readme.exists():
        txt = readme.read_text(encoding="utf-8")
        if "TU_USUARIO" in txt:
            readme.write_text(txt.replace("TU_USUARIO", usuario), encoding="utf-8")
            print(f"README: TU_USUARIO → {usuario}")


def main():
    demo = "--demo" in sys.argv
    usuario = os.environ.get("GH_USER")
    token = os.environ.get("GITHUB_TOKEN")
    if demo or not (usuario and token):
        if not demo:
            print("Sin GH_USER/GITHUB_TOKEN: genero con datos de ejemplo.")
        d = DEMO
    else:
        try:
            d = obtener_datos(usuario, token)
        except Exception as e:
            print(f"No pude leer la API de GitHub ({e}). Dejo los SVG como estaban.")
            return
        actualizar_readme(d["usuario"])
    calc = dict(d, contrib=d["contrib"] or 0)
    niv = calcular_nivel(calc)
    cabecera(d, niv)
    ilustracion()
    logros()
    objetos()
    actividad(d)
    insignias(d, niv)
    fuera_del_codigo()
    boton("btn-repos.svg", "VER REPOSITORIOS", "carpeta")
    boton("btn-kick.svg", "DIRECTOS EN KICK", "play")
    boton("btn-instagram.svg", "INSTAGRAM", "camara")
    cierre()
    print(f"Listo: nivel {niv['nivel']} ({niv['xp']} XP), {sum(niv['ganadas'])} insignias.")


if __name__ == "__main__":
    main()
