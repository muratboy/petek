"""Sembolik / düz (2D) petek simgesi: gradyansız, parıltısız; durumlar düz renk ve basit şekillerle.
Stiller: duz_birlesik, duz_ayrik, cizgi, tek_renk. Dizilimler: 3_ucgen, 5_uc_iki, 7_cicek."""
import math
import os
import sys

S3 = math.sqrt(3)
ALAN = 124.0
M, B, D, Y = "mühürlü", "boş", "dolu", "yarı"

DIZILIMLER = {
    "3_ucgen":  [((0, 0), D), ((-1, 1), M), ((1, 1), Y)],
    "5_uc_iki": [((-2, 0), M), ((0, 0), B), ((2, 0), D), ((-1, 1), Y), ((1, 1), M)],
    "7_cicek":  [((-1, 0), M), ((1, 0), D), ((-2, 1), Y), ((0, 1), B), ((2, 1), M), ((-1, 2), D), ((1, 2), M)],
}

# stil: (boşluk/R, dış pay/R)
STILLER = {"duz_birlesik": (0.0, 0.0), "duz_ayrik": (0.2, 0.0), "cizgi": (0.0, 0.16), "tek_renk": (0.2, 0.0)}

DUVAR, MUM, MUM_IZ, BAL, KOYU = "#C8721A", "#F6D59E", "#D9A055", "#FFB41F", "#4B2708"
HALKA, TEK, CIZGI, CIZGI_BAL, CIZGI_MUM = "#F0941F", "#F29A1E", "#E8901C", "#FFC233", "#F6DBA8"


def koseler(cx, cy, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
            for a in (-90, -30, 30, 90, 150, 210)]


def alt(cx, cy, r, kose=0.0):
    """Yuvarlak köşeli altıgen yolu (kose=0: keskin)."""
    k = koseler(cx, cy, r)
    f = lambda p: f"{p[0]:.2f},{p[1]:.2f}"
    if kose <= 0:
        return "M" + " L".join(f(p) for p in k) + " Z"
    t = kose / r
    ara = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    p = [(ara(k[i], k[i - 1]), k[i], ara(k[i], k[(i + 1) % 6])) for i in range(6)]
    d = f"M{f(p[0][2])}"
    for p1, v, p2 in p[1:] + p[:1]:
        d += f" L{f(p1)} Q{f(v)} {f(p2)}"
    return d + " Z"


def yarim(kimlik, kirpma_yolu, cx, cy, R, renk, yuzey_kay=0.0):
    return (f'  <clipPath id="{kimlik}"><path d="{kirpma_yolu}"/></clipPath>\n'
            f'  <rect x="{cx - R:.2f}" y="{cy + yuzey_kay:.2f}" width="{2 * R:.2f}" height="{R:.2f}" fill="{renk}" '
            f'clip-path="url(#{kimlik})"/>')


def svg_uret(stil, gozler):
    g, pay = STILLER[stil]
    sut = [c for (c, _), _ in gozler]
    sat = [s for (_, s), _ in gozler]
    ds, dsat = max(sut) - min(sut), max(sat) - min(sat)
    adim = S3 + g  # merkezler arası / R
    R = min(ALAN / (ds * adim / 2 + S3 + pay), ALAN / (dsat * adim * S3 / 2 + 2 + pay))
    dx, dy = adim * R / 2, adim * R * S3 / 2
    ox = 64 - ds * dx / 2 - min(sut) * dx
    oy = 64 - dsat * dy / 2 - min(sat) * dy
    gz = [(ox + c * dx, oy + s * dy, durum) for (c, s), durum in gozler]
    p = []

    if stil == "duz_birlesik":
        duvar = 0.22 * R
        ri = R - (duvar / 2) / math.cos(math.radians(30))
        p.append(f'  <g fill="{DUVAR}">' + "".join(f'<path d="{alt(x, y, R)}"/>' for x, y, _ in gz) + "</g>")
        for i, (x, y, durum) in enumerate(gz):
            ic = alt(x, y, ri, 0.1 * ri)
            if durum == M:
                p.append(f'  <path d="{ic}" fill="{MUM}"/>\n'
                         f'  <path d="{alt(x, y, 0.42 * ri, 0.06 * ri)}" fill="none" stroke="{MUM_IZ}" stroke-width="{0.11 * ri:.2f}"/>')
            elif durum == D:
                p.append(f'  <path d="{ic}" fill="{BAL}"/>')
            elif durum == B:
                p.append(f'  <path d="{ic}" fill="{KOYU}"/>')
            else:
                p.append(f'  <path d="{ic}" fill="{KOYU}"/>\n' + yarim(f"pk-y{i}", ic, x, y, R, BAL))

    elif stil == "duz_ayrik":
        kose = 0.18 * R
        halka = 0.2 * R
        ri = R - halka / math.cos(math.radians(30))
        for i, (x, y, durum) in enumerate(gz):
            dis = alt(x, y, R, kose)
            ic = alt(x, y, ri, 0.7 * kose)
            if durum == M:
                p.append(f'  <path d="{dis}" fill="{MUM}"/>\n'
                         f'  <path d="{alt(x, y, 0.45 * R, 0.08 * R)}" fill="none" stroke="{MUM_IZ}" stroke-width="{0.1 * R:.2f}"/>')
            elif durum == D:
                p.append(f'  <path d="{dis}" fill="{BAL}"/>')
            elif durum == B:
                p.append(f'  <path d="{dis}" fill="{HALKA}"/>\n  <path d="{ic}" fill="{KOYU}"/>')
            else:
                p.append(f'  <path d="{dis}" fill="{HALKA}"/>\n  <path d="{ic}" fill="{KOYU}"/>\n'
                         + yarim(f"pk-y{i}", ic, x, y, R, BAL))

    elif stil == "cizgi":
        cizgi = 0.15 * R
        ri = R - (cizgi / 2 + 0.07 * R) / math.cos(math.radians(30))
        for i, (x, y, durum) in enumerate(gz):
            ic = alt(x, y, ri, 0.1 * ri)
            if durum == M:
                p.append(f'  <path d="{ic}" fill="{CIZGI_MUM}"/>')
            elif durum == D:
                p.append(f'  <path d="{ic}" fill="{CIZGI_BAL}"/>')
            elif durum == Y:
                p.append(yarim(f"pk-y{i}", ic, x, y, R, CIZGI_BAL))
        p.append(f'  <g fill="none" stroke="{CIZGI}" stroke-width="{cizgi:.2f}" stroke-linejoin="round">'
                 + "".join(f'<path d="{alt(x, y, R)}"/>' for x, y, _ in gz) + "</g>")

    else:  # tek_renk: tek renk glif, oyuklar saydam (evenodd)
        kose = 0.18 * R
        cer = 0.17 * R  # çerçeve kalınlığı
        ri = R - cer / math.cos(math.radians(30))
        ri2 = ri - 0.1 * R / math.cos(math.radians(30))  # yarı dolgu ile çerçeve arası boşluk
        for i, (x, y, durum) in enumerate(gz):
            dis = alt(x, y, R, kose)
            if durum == D:
                p.append(f'  <path d="{dis}" fill="{TEK}"/>')
            elif durum == M:
                halka_dis = alt(x, y, 0.6 * R, 0.1 * R)
                halka_ic = alt(x, y, 0.6 * R - 0.13 * R / math.cos(math.radians(30)), 0.08 * R)
                p.append(f'  <path d="{dis} {halka_dis} {halka_ic}" fill="{TEK}" fill-rule="evenodd"/>')
            else:
                p.append(f'  <path d="{dis} {alt(x, y, ri, 0.7 * kose)}" fill="{TEK}" fill-rule="evenodd"/>')
                if durum == Y:
                    p.append(yarim(f"pk-y{i}", alt(x, y, ri2, 0.5 * kose), x, y, R, TEK, 0.04 * R))

    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">\n'
            f'  <!-- Petek (.bal) dosya simgesi, sembolik düz stil ({stil}): mühürlü, boş, dolu, yarı dolu gözler -->\n'
            + "\n".join(p) + "\n</svg>\n")


hedef = sys.argv[1]
os.makedirs(hedef, exist_ok=True)
for stil in STILLER:
    for ad, gozler in DIZILIMLER.items():
        with open(os.path.join(hedef, f"{stil}__{ad}.svg"), "w", encoding="utf-8") as f:
            f.write(svg_uret(stil, gozler))
print("tamam")
