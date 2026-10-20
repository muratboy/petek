"""Birleşik gözlü varyant: gözler ortak mum duvarını paylaşır (boşluksuz petek dokusu).
Dizilim ve durumlar mevcut simgeyle aynı: mühürlü, boş, dolu / yarı dolu, mühürlü."""
import math
import sys

S3 = math.sqrt(3)
DIS_KENAR = 4.0                 # dış hattı yumuşatan çizgi kalınlığı
R = (124 - DIS_KENAR) / (3 * S3)  # gözler boşluksuz döşenir: merkezler arası √3·R
DUVAR = 5.0                     # komşu iki göz arasındaki ortak duvar kalınlığı
D = S3 * R
V = 1.5 * R
cx0 = 64.0
y1 = (128 - 3.5 * R) / 2 + R
y2 = y1 + V
RI = R - (DUVAR / 2) / math.cos(math.radians(30))  # göz içi yarıçapı


def koseler(cx, cy, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in (-90, -30, 30, 90, 150, 210)]


def duz_altigen(cx, cy, r):
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in koseler(cx, cy, r))


def yuvarlak_altigen(cx, cy, r, kose):
    k = koseler(cx, cy, r)
    t = kose / r
    ara = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    f = lambda p: f"{p[0]:.2f},{p[1]:.2f}"
    p = [(ara(k[i], k[i - 1]), k[i], ara(k[i], k[(i + 1) % 6])) for i in range(6)]
    d = f"M{f(p[0][2])}"
    for p1, v, p2 in p[1:] + p[:1]:
        d += f" L{f(p1)} Q{f(v)} {f(p2)}"
    return d + " Z"


def ic(cx, cy):
    return yuvarlak_altigen(cx, cy, RI, 3.0)


def muhurlu(cx, cy):
    return f"""  <path d="{ic(cx, cy)}" fill="url(#pk-mum)"/>
  <ellipse cx="{cx - 6:.2f}" cy="{cy - 7.5:.2f}" rx="6.5" ry="3.1" fill="#FFFFFF" fill-opacity="0.6" transform="rotate(-28 {cx - 6:.2f} {cy - 7.5:.2f})"/>"""


def bos(cx, cy):
    return f"""  <path d="{ic(cx, cy)}" fill="url(#pk-derin)"/>"""


def dolu(cx, cy):
    return f"""  <path d="{ic(cx, cy)}" fill="url(#pk-bal)"/>
  <path d="M{cx - 11.5:.2f},{cy - 1.5:.2f} Q{cx - 10.5:.2f},{cy - 11.5:.2f} {cx - 1:.2f},{cy - 14:.2f}" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-opacity="0.6"/>"""


def yari_dolu(cx, cy):
    yuzey = cy + 1.0
    return f"""  <clipPath id="pk-yari"><path d="{ic(cx, cy)}"/></clipPath>
  <path d="{ic(cx, cy)}" fill="url(#pk-derin)"/>
  <g clip-path="url(#pk-yari)">
    <rect x="{cx - R:.2f}" y="{yuzey:.2f}" width="{2 * R:.2f}" height="{R:.2f}" fill="url(#pk-bal)"/>
    <rect x="{cx - R:.2f}" y="{yuzey - 0.2:.2f}" width="{2 * R:.2f}" height="2.2" fill="#FFE08A"/>
  </g>"""


gozler = [(cx0 - D, y1), (cx0, y1), (cx0 + D, y1), (cx0 - D / 2, y2), (cx0 + D / 2, y2)]
duvarlar = "\n".join(f'    <polygon points="{duz_altigen(x, y, R)}"/>' for x, y in gozler)

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <!-- Petek (.bal) dosya simgesi: ortak mum duvarlı birleşik gözler (mühürlü, boş, dolu, yarı dolu) -->
  <defs>
    <linearGradient id="pk-duvar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#E39A2E"/>
      <stop offset="100%" stop-color="#C06A12"/>
    </linearGradient>
    <radialGradient id="pk-mum" cx="42%" cy="36%" r="70%">
      <stop offset="0%" stop-color="#FFF0CC"/>
      <stop offset="50%" stop-color="#F7CD87"/>
      <stop offset="100%" stop-color="#E9AA5E"/>
    </radialGradient>
    <linearGradient id="pk-bal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFD44D"/>
      <stop offset="60%" stop-color="#FFAE1A"/>
      <stop offset="100%" stop-color="#F59300"/>
    </linearGradient>
    <linearGradient id="pk-derin" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3F1F05"/>
      <stop offset="100%" stop-color="#7C4511"/>
    </linearGradient>
  </defs>
  <!-- Ortak mum duvarı: gözler boşluksuz döşenir, dış hat yumuşatılır -->
  <g fill="url(#pk-duvar)" stroke="#D0801F" stroke-width="{DIS_KENAR}" stroke-linejoin="round">
{duvarlar}
  </g>
{muhurlu(*gozler[0])}
{bos(*gozler[1])}
{dolu(*gozler[2])}
{yari_dolu(*gozler[3])}
{muhurlu(*gozler[4])}
</svg>
"""

with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write(svg)
print(f"R {R:.2f}, iç R {RI:.2f}")
