"""Birleşik gözlü petek simgesi: farklı göz sayıları ve dizilimleri.
Konumlar (yarım adım sütun, satır): aynı satırda komşu gözler 2 yarım adım, alt satır 1 yarım adım kaymış."""
import math
import os
import sys

S3 = math.sqrt(3)
ALAN = 124.0  # 128'lik kutuda kullanılabilir alan

M, B, D, Y = "mühürlü", "boş", "dolu", "yarı"

DIZILIMLER = {
    "3_ucgen":   [((0, 0), D), ((-1, 1), M), ((1, 1), Y)],
    "4_elmas":   [((0, 0), M), ((-1, 1), D), ((1, 1), B), ((0, 2), Y)],
    "5_uc_iki":  [((-2, 0), M), ((0, 0), B), ((2, 0), D), ((-1, 1), Y), ((1, 1), M)],
    "6_piramit": [((0, 0), D), ((-1, 1), M), ((1, 1), Y), ((-2, 2), B), ((0, 2), M), ((2, 2), D)],
    "7_cicek":   [((-1, 0), M), ((1, 0), D), ((-2, 1), Y), ((0, 1), B), ((2, 1), M), ((-1, 2), D), ((1, 2), M)],
    "10_kovan":  [((-2, 0), M), ((0, 0), D), ((2, 0), M),
                  ((-3, 1), Y), ((-1, 1), B), ((1, 1), M), ((3, 1), D),
                  ((-2, 2), D), ((0, 2), M), ((2, 2), Y)],
}


def koseler(cx, cy, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in (-90, -30, 30, 90, 150, 210)]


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


def svg_uret(gozler):
    sutunlar = [c for (c, _), _ in gozler]
    satirlar = [s for (_, s), _ in gozler]
    ds, dsat = max(sutunlar) - min(sutunlar), max(satirlar) - min(satirlar)
    # dış çizgi R ile ölçeklenir (0.17R): genişlik = ds·(√3/2)R + √3R + 0.17R
    r_gen = ALAN / (ds * S3 / 2 + S3 + 0.17)
    r_yuk = ALAN / (dsat * 1.5 + 2 + 0.17)
    R = min(r_gen, r_yuk)
    dis_kenar = 0.17 * R
    duvar = 0.22 * R
    ri = R - (duvar / 2) / math.cos(math.radians(30))
    kose = 0.14 * ri
    gen = ds * S3 / 2 * R
    yuk = dsat * 1.5 * R
    ox = 64 - gen / 2 - min(sutunlar) * S3 / 2 * R
    oy = 64 - yuk / 2 - min(satirlar) * 1.5 * R
    merkez = [(ox + c * S3 / 2 * R, oy + s * 1.5 * R, durum) for (c, s), durum in gozler]

    duvarlar = "\n".join(
        '    <polygon points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in koseler(cx, cy, R)) + '"/>'
        for cx, cy, _ in merkez)
    govde = []
    for i, (cx, cy, durum) in enumerate(merkez):
        ic = yuvarlak_altigen(cx, cy, ri, kose)
        if durum == M:
            hx, hy = cx - 0.3 * ri, cy - 0.37 * ri
            govde.append(f'  <path d="{ic}" fill="url(#pk-mum)"/>\n'
                         f'  <ellipse cx="{hx:.2f}" cy="{hy:.2f}" rx="{0.32 * ri:.2f}" ry="{0.155 * ri:.2f}" '
                         f'fill="#FFFFFF" fill-opacity="0.6" transform="rotate(-28 {hx:.2f} {hy:.2f})"/>')
        elif D == durum:
            govde.append(f'  <path d="{ic}" fill="url(#pk-bal)"/>\n'
                         f'  <path d="M{cx - 0.57 * ri:.2f},{cy - 0.07 * ri:.2f} Q{cx - 0.52 * ri:.2f},{cy - 0.57 * ri:.2f} '
                         f'{cx - 0.05 * ri:.2f},{cy - 0.69 * ri:.2f}" fill="none" stroke="#FFFFFF" '
                         f'stroke-width="{max(0.15 * ri, 1.2):.2f}" stroke-linecap="round" stroke-opacity="0.6"/>')
        elif durum == B:
            govde.append(f'  <path d="{ic}" fill="url(#pk-derin)"/>')
        else:
            yuzey = cy + 0.05 * ri
            govde.append(f'  <clipPath id="pk-yari-{i}"><path d="{ic}"/></clipPath>\n'
                         f'  <path d="{ic}" fill="url(#pk-derin)"/>\n'
                         f'  <g clip-path="url(#pk-yari-{i})">\n'
                         f'    <rect x="{cx - R:.2f}" y="{yuzey:.2f}" width="{2 * R:.2f}" height="{R:.2f}" fill="url(#pk-bal)"/>\n'
                         f'    <rect x="{cx - R:.2f}" y="{yuzey - 0.2:.2f}" width="{2 * R:.2f}" height="{0.11 * ri:.2f}" fill="#FFE08A"/>\n'
                         f'  </g>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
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
  <g fill="url(#pk-duvar)" stroke="#D0801F" stroke-width="{dis_kenar:.2f}" stroke-linejoin="round">
{duvarlar}
  </g>
""" + "\n".join(govde) + "\n</svg>\n"


hedef = sys.argv[1]
os.makedirs(hedef, exist_ok=True)
for ad, gozler in DIZILIMLER.items():
    with open(os.path.join(hedef, ad + ".svg"), "w", encoding="utf-8") as f:
        f.write(svg_uret(gozler))
print(" ".join(DIZILIMLER))
