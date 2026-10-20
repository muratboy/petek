"""Petek .bal dosya simgesi üreteci: 3 + 2 dizilimli, yuvarlak köşeli altıgen gözler.
Durumlar: mühürlü (mum kapaklı), boş, dolu, yarı dolu."""
import math
import sys

S3 = math.sqrt(3)
R = 21.2      # göz dış yarıçapı (köşeye)
G = 5.0       # gözler arası boşluk
KOSE = 4.2    # köşe yuvarlama payı
DUVAR = 4.6   # boş/yarı dolu gözde mum duvarı kalınlığı

D = S3 * R + G                  # aynı sıradaki merkezler arası
V = D * S3 / 2                  # sıralar arası dikey uzaklık
genislik = 2 * D + S3 * R
yukseklik = V + 2 * R
cx0 = 64.0
y1 = (128 - yukseklik) / 2 + R
y2 = y1 + V


def koseler(cx, cy, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in (-90, -30, 30, 90, 150, 210)]


def yuvarlak_altigen(cx, cy, r, kose=KOSE):
    k = koseler(cx, cy, r)
    kenar = r  # düzgün altıgende kenar = yarıçap
    t = kose / kenar

    def ara(a, b):
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    f = lambda p: f"{p[0]:.2f},{p[1]:.2f}"
    parcalar = []
    for i in range(6):
        v, onceki, sonraki = k[i], k[i - 1], k[(i + 1) % 6]
        p1, p2 = ara(v, onceki), ara(v, sonraki)
        parcalar.append((p1, v, p2))
    d = f"M{f(parcalar[0][2])}"
    for p1, v, p2 in parcalar[1:] + parcalar[:1]:
        d += f" L{f(p1)} Q{f(v)} {f(p2)}"
    return d + " Z"


def muhurlu(cx, cy):
    ic = yuvarlak_altigen(cx, cy, R - 5.2, 3.2)
    return f"""  <!-- Mühürlü göz: bal dolmuş, üstü mumla kapanmış (hafif kubbe) -->
  <path d="{yuvarlak_altigen(cx, cy, R)}" fill="url(#pk-mum)" stroke="#C97A30" stroke-width="1.2" stroke-opacity="0.7"/>
  <path d="{ic}" fill="none" stroke="#C47A34" stroke-width="1.6" stroke-opacity="0.5"/>
  <ellipse cx="{cx - 5.5:.2f}" cy="{cy - 7:.2f}" rx="6.2" ry="3" fill="#FFFFFF" fill-opacity="0.55" transform="rotate(-28 {cx - 5.5:.2f} {cy - 7:.2f})"/>"""


def dolu(cx, cy):
    return f"""  <!-- Dolu göz: parlak, açık bal -->
  <path d="{yuvarlak_altigen(cx, cy, R)}" fill="url(#pk-bal)"/>
  <path d="M{cx - 11:.2f},{cy - 2:.2f} Q{cx - 10:.2f},{cy - 11:.2f} {cx - 1:.2f},{cy - 13.5:.2f}" fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" stroke-opacity="0.6"/>"""


def bos(cx, cy):
    return f"""  <!-- Boş göz: mum duvarı, derin koyu iç -->
  <path d="{yuvarlak_altigen(cx, cy, R)}" fill="url(#pk-duvar)"/>
  <path d="{yuvarlak_altigen(cx, cy, R - DUVAR / math.cos(math.radians(30)), 3.0)}" fill="url(#pk-derin)"/>"""


def yari_dolu(cx, cy, kimlik):
    ic = yuvarlak_altigen(cx, cy, R - DUVAR / math.cos(math.radians(30)), 3.0)
    yuzey = cy + 1.0
    return f"""  <!-- Yarı dolu göz: alt yarısında bal, üstü boş -->
  <clipPath id="{kimlik}"><path d="{ic}"/></clipPath>
  <path d="{yuvarlak_altigen(cx, cy, R)}" fill="url(#pk-duvar)"/>
  <path d="{ic}" fill="url(#pk-derin)"/>
  <g clip-path="url(#{kimlik})">
    <rect x="{cx - R:.2f}" y="{yuzey:.2f}" width="{2 * R:.2f}" height="{R:.2f}" fill="url(#pk-bal-ic)"/>
    <rect x="{cx - R:.2f}" y="{yuzey - 0.2:.2f}" width="{2 * R:.2f}" height="2.2" fill="#FFD66B"/>
  </g>"""


ust = [(cx0 - D, y1), (cx0, y1), (cx0 + D, y1)]
alt = [(cx0 - D / 2, y2), (cx0 + D / 2, y2)]

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <!-- Petek (.bal) dosya simgesi: mühürlü, boş, dolu ve yarı dolu bal peteği gözleri -->
  <defs>
    <radialGradient id="pk-mum" cx="42%" cy="36%" r="70%">
      <stop offset="0%" stop-color="#FDE6B8"/>
      <stop offset="45%" stop-color="#F4B96E"/>
      <stop offset="100%" stop-color="#DD8F42"/>
    </radialGradient>
    <linearGradient id="pk-bal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFC53D"/>
      <stop offset="55%" stop-color="#FF9A05"/>
      <stop offset="100%" stop-color="#E67A00"/>
    </linearGradient>
    <linearGradient id="pk-bal-ic" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFB21C"/>
      <stop offset="100%" stop-color="#E67A00"/>
    </linearGradient>
    <linearGradient id="pk-duvar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFB53C"/>
      <stop offset="100%" stop-color="#F08C12"/>
    </linearGradient>
    <linearGradient id="pk-derin" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#4A2507"/>
      <stop offset="100%" stop-color="#8A4E14"/>
    </linearGradient>
  </defs>
{muhurlu(*ust[0])}
{bos(*ust[1])}
{dolu(*ust[2])}
{yari_dolu(*alt[0], "pk-yari")}
{muhurlu(*alt[1])}
</svg>
"""

with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write(svg)
print(f"genişlik {genislik:.1f}, yükseklik {yukseklik:.1f}, üst y {y1 - R:.1f}")
