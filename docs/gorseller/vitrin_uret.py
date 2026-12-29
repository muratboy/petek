#!/usr/bin/env python3
"""README görsellerini üretir: kod vitrini (vitrin.svg) ve hata iletisi örneği (hata-iletisi.svg).

Çıktılar elle yazılmaz: programlar Petek yorumlayıcısında gerçekten çalıştırılır ve ekrana yazdıkları
görsele aynen konur. Renkler VS Code eklentisinin "Petek Koyu" temasındandır. Dil değişirse görselleri
yenilemek için deponun kökünden:

    python3 docs/gorseller/vitrin_uret.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape as _escape


def nitelik(metin):
    """XML metni ve nitelik değeri için kaçırır (başlık ve erişilebilirlik açıklaması)."""
    return _escape(metin, {'"': "&quot;"})


def escape(metin):
    """Görünen eş aralıklı metin: boşluklar bölünmez boşluk olur, girinti korunur."""
    return nitelik(metin).replace(" ", "\u00a0")

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HEDEF = os.path.join(KOK, "docs", "gorseller")

VITRIN = '''# Petek'e hoş geldin!
işlev selamla(ad, şehir)
    yaz("Merhaba {ad}, {şehir:den} sevgiler!")

selamla("Ayşe", "İzmir")
selamla("Can", "Ankara")

notlar = [72, 95, 58, 88]
geçenler = notlar -> süz(n => n >= 60) -> sırala
yaz("Geçenler: {geçenler}")

1 .. 3 arası her tur için
    yaz("{tur}. tur tamam")

yaz(0.1 + 0.2 == 0.3)
'''

HATALI_AD = "yaş.bal"
HATALI = '''yaş = 12
yaz("Yaşın: " + yaş)
'''

# "Petek Koyu" teması (editor/vscode-petek/themes/petek-koyu-tema.json)
ZEMIN, KENAR_ZEMIN, BASLIK_ZEMIN, DURUM_ZEMIN = "#1B1917", "#161412", "#141210", "#221D17"
YAZI, SATIR_NO, SOLUK = "#EDE8E0", "#6E655A", "#A39886"
RENK = {
    "yorum": ("#7D7366", "italic", None),
    "metin": ("#86EFAC", None, None),
    "gomulu": ("#F59E0B", None, "700"),       # metin içi { }
    "ek": ("#F472B6", None, "700"),           # {ifade:ek}
    "kosul": ("#C084FC", None, "700"),
    "dongu": ("#A78BFA", None, None),
    "donus": ("#FB7185", None, "700"),
    "bildirim": ("#60A5FA", None, "700"),
    "mantik": ("#C084FC", None, None),
    "sabit": ("#FBBF24", None, None),
    "sayi": ("#FBBF24", None, None),
    "akis": ("#F59E0B", None, "700"),         # -> .. =>
    "islec": ("#D6CFC4", None, None),
    "islev": ("#FCD34D", None, None),         # kullanıcı işlevi
    "yerlesik": ("#F59E0B", None, None),
    "parametre": ("#FDBA74", "italic", None),
    "ad": (YAZI, None, None),
}
SOZCUK = {}
for tur, sozcukler in {
    "kosul": "eğer ise değilse yoksa boşsa",
    "dongu": "her için arası iken kez tekrarla içinden içinde içindeki sürekli olana kadar adım",
    "donus": "döndür ver kır devam",
    "bildirim": "işlev kalıp değişken sabit görev eylem işlem",
    "mantik": "ve veya değil",
    "sabit": "doğru yanlış boş",
}.items():
    for s in sozcukler.split():
        SOZCUK[s] = tur

YAZI_AILESI = ("ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', "
               "'Liberation Mono', monospace")
BASLIK_AILESI = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
AD = r"[A-Za-zÇĞİÖŞÜçğıöşü_][A-Za-z0-9ÇĞİÖŞÜçğıöşü_]*"


def calistir(kod, dosya_adi):
    """Programı yorumlayıcıda çalıştırır; ekran çıktısını (ANSI renkleriyle) döndürür."""
    # İletiler yalnız terminalde renkli: çıktı yönlendirildiği için renk FORCE_COLOR ile istenir
    ortam = {k: v for k, v in os.environ.items() if k != "NO_COLOR"}
    ortam["FORCE_COLOR"] = "1"
    with tempfile.TemporaryDirectory() as klasor:
        with open(os.path.join(klasor, dosya_adi), "w", encoding="utf-8") as f:
            f.write(kod)
        sonuc = subprocess.run([sys.executable, os.path.join(KOK, "ana.py"), dosya_adi], cwd=klasor,
                               capture_output=True, text=True, encoding="utf-8", env=ortam)
    return sonuc.stdout + sonuc.stderr


def yerlesik_adlari():
    kod = "import json, yerlesik; print(json.dumps(sorted(yerlesik.varsayilan_ortami_olustur())))"
    sonuc = subprocess.run([sys.executable, "-c", kod], cwd=KOK, capture_output=True, text=True, check=True)
    return set(json.loads(sonuc.stdout))


def renklendir(kod, yerlesikler):
    """Kodu satır satır [(tür, parça), ...] listelerine böler (vitrin için yeterli, küçük bir sözcükleyici)."""
    islevler, parametreler = set(), set()
    for m in re.finditer(rf"işlev\s+({AD})\s*\(([^)]*)\)", kod):
        islevler.add(m.group(1))
        parametreler.update(p.strip() for p in m.group(2).split(",") if p.strip())
    parametreler.update(re.findall(rf"({AD})\s*=>", kod))
    belirtec = re.compile(rf"(?P<yorum>#.*)|(?P<metin>\"(?:[^\"\\]|\\.)*\")|(?P<sayi>\d+(?:\.\d+)?)"
                          rf"|(?P<akis>->|\.\.|=>)|(?P<ad>{AD})|(?P<bosluk>\s+)|(?P<islec>.)")

    def ifade(parca):
        cikti = []
        for m in belirtec.finditer(parca):
            tur, deger = m.lastgroup, m.group()
            if tur == "metin":
                cikti.extend(metin_parcalari(deger))
                continue
            if tur == "ad":
                sonraki = parca[m.end():].lstrip()
                if deger in SOZCUK:
                    tur = SOZCUK[deger]
                elif deger in parametreler:
                    tur = "parametre"
                elif deger in islevler:
                    tur = "islev"
                elif deger in yerlesikler and (sonraki.startswith("(") or parca[:m.start()].rstrip().endswith("->")):
                    tur = "yerlesik"
            elif tur == "bosluk":
                tur = "ad"
            cikti.append((tur, deger))
        return cikti

    def metin_parcalari(metin):
        cikti, i = [], 0
        for m in re.finditer(r"\{([^{}:]*)(?::([^{}]*))?\}", metin):
            cikti.append(("metin", metin[i:m.start()]))
            cikti.append(("gomulu", "{"))
            cikti.extend(ifade(m.group(1)))
            if m.group(2) is not None:
                cikti.append(("ek", ":" + m.group(2)))
            cikti.append(("gomulu", "}"))
            i = m.end()
        cikti.append(("metin", metin[i:]))
        return [p for p in cikti if p[1]]

    return [ifade(satir) for satir in kod.rstrip("\n").split("\n")]


def tspanlar(parcalar):
    sonuc = []
    for tur, deger in parcalar:
        renk, egik, kalin = RENK[tur]
        nitelik = f' fill="{renk}"'
        if egik:
            nitelik += f' font-style="{egik}"'
        if kalin:
            nitelik += f' font-weight="{kalin}"'
        sonuc.append(f"<tspan{nitelik}>{escape(deger)}</tspan>")
    return "".join(sonuc)


ANSI_RENK = {"33": "#FBBF24", "36": "#67E8F9", "32": "#86EFAC", "31": "#F87171"}
KALIN = ' font-weight="700"'


def ansi_parcalari(satir):
    """ANSI renk kodlu bir satırı [(renk, kalın_mı, parça), ...] listesine çevirir."""
    sonuc, renk, kalin, i = [], YAZI, False, 0
    for m in re.finditer(r"\x1b\[([0-9;]*)m", satir):
        if m.start() > i:
            sonuc.append((renk, kalin, satir[i:m.start()]))
        for kod in (m.group(1) or "0").split(";"):
            if kod in ("0", ""):
                renk, kalin = YAZI, False
            elif kod == "1":
                kalin = True
            elif kod in ANSI_RENK:
                renk = ANSI_RENK[kod]
        i = m.end()
    if i < len(satir):
        sonuc.append((renk, kalin, satir[i:]))
    return sonuc


def pencere(genislik, yukseklik, baslik, govde, aciklama):
    """Gölgeli, yuvarlak köşeli bir editör/terminal penceresi çizer (dış boşluk: 24)."""
    p, w, h = 24, genislik - 48, yukseklik - 48
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{genislik}" height="{yukseklik}" viewBox="0 0 {genislik} {yukseklik}" role="img" aria-label="{nitelik(aciklama)}">
  <title>{nitelik(aciklama)}</title>
  <defs>
    <filter id="golge" x="-10%" y="-10%" width="120%" height="130%">
      <feDropShadow dx="0" dy="8" stdDeviation="10" flood-color="#000000" flood-opacity="0.28"/>
    </filter>
    <clipPath id="pencere"><rect x="{p}" y="{p}" width="{w}" height="{h}" rx="12"/></clipPath>
  </defs>
  <rect x="{p}" y="{p}" width="{w}" height="{h}" rx="12" fill="{ZEMIN}" filter="url(#golge)"/>
  <g clip-path="url(#pencere)">
    <rect x="{p}" y="{p}" width="{w}" height="40" fill="{BASLIK_ZEMIN}"/>
    <circle cx="{p + 22}" cy="{p + 20}" r="6" fill="#FF5F57"/>
    <circle cx="{p + 42}" cy="{p + 20}" r="6" fill="#FEBC2E"/>
    <circle cx="{p + 62}" cy="{p + 20}" r="6" fill="#28C840"/>
    <text x="{p + w / 2}" y="{p + 25}" text-anchor="middle" font-family="{BASLIK_AILESI}" font-size="13" fill="{SOLUK}">{nitelik(baslik)}</text>
{govde}
  </g>
  <rect x="{p + 0.5}" y="{p + 0.5}" width="{w - 1}" height="{h - 1}" rx="12" fill="none" stroke="#3A332B"/>
</svg>
'''


def vitrin_svg(surum):
    yerlesikler = yerlesik_adlari()
    satirlar = renklendir(VITRIN, yerlesikler)
    cikti = calistir(VITRIN, "vitrin.bal").rstrip("\n").split("\n")
    yazi, aralik, p = 15, 24, 24
    kod_genislik, cikti_genislik = 560, 352
    genislik = p * 2 + kod_genislik + cikti_genislik
    govde_yuksekligi = max(len(satirlar), len(cikti) + 2) * aralik + 36
    yukseklik = p * 2 + 40 + govde_yuksekligi + 26
    ust = p + 40
    x_cikti = p + kod_genislik
    parcalar = [
        f'    <rect x="{x_cikti}" y="{ust}" width="{cikti_genislik}" height="{govde_yuksekligi}" fill="{KENAR_ZEMIN}"/>',
        f'    <line x1="{x_cikti}" y1="{ust}" x2="{x_cikti}" y2="{ust + govde_yuksekligi}" stroke="#2A251F"/>',
        f'    <g font-family="{YAZI_AILESI}" font-size="{yazi}" xml:space="preserve" style="white-space:pre">',
    ]
    for n, satir in enumerate(satirlar, 1):
        y = ust + 18 + n * aralik - 6
        parcalar.append(f'      <text x="{p + 40}" y="{y}" text-anchor="end" fill="{SATIR_NO}">{n}</text>')
        parcalar.append(f'      <text x="{p + 58}" y="{y}">{tspanlar(satir)}</text>')
    parcalar.append(f'      <text x="{x_cikti + 22}" y="{ust + 30}" font-family="{BASLIK_AILESI}" font-size="11" '
                    f'font-weight="700" letter-spacing="1.5" fill="{SOLUK}">ÇIKTI</text>')
    parcalar.append(f'      <text x="{x_cikti + 22}" y="{ust + 30 + aralik + 4}" fill="{SATIR_NO}">$ petek vitrin.bal</text>')
    for n, satir in enumerate(cikti, 1):
        y = ust + 34 + (n + 1) * aralik
        parcalar.append(f'      <text x="{x_cikti + 22}" y="{y}" fill="{YAZI}">{escape(satir)}</text>')
    parcalar.append("    </g>")
    durum_y = ust + govde_yuksekligi
    parcalar.append(f'    <rect x="{p}" y="{durum_y}" width="{genislik - 2 * p}" height="26" fill="{DURUM_ZEMIN}"/>')
    parcalar.append(f'    <circle cx="{p + 20}" cy="{durum_y + 13}" r="4" fill="#F59E0B"/>')
    parcalar.append(f'    <text x="{p + 32}" y="{durum_y + 17}" font-family="{BASLIK_AILESI}" font-size="11" '
                    f'fill="{SOLUK}">Petek {escape(surum)}</text>')
    parcalar.append(f'    <text x="{genislik - p - 16}" y="{durum_y + 17}" text-anchor="end" font-family="{BASLIK_AILESI}" '
                    f'font-size="11" fill="{SOLUK}">UTF-8 · .bal</text>')
    aciklama = "Petek kod örneği ve çıktısı: " + " / ".join(cikti)
    return pencere(genislik, yukseklik, "vitrin.bal — Petek", "\n".join(parcalar), aciklama)


def satira_bol(parcalar, en):
    """Pencereye sığmayan satırı sözcük arasından böler; süren satır, satırın kendi girintisiyle başlar."""
    metin = "".join(parca for _r, _k, parca in parcalar)
    if len(metin) <= en:
        return [parcalar]
    kesim = metin.rfind(" ", 0, en + 1)
    ilk, kalan, yer = [], [], 0
    for renk, kalin, parca in parcalar:
        bas = max(0, kesim - yer)
        if parca[:bas]:
            ilk.append((renk, kalin, parca[:bas]))
        if parca[bas:]:
            kalan.append((renk, kalin, parca[bas:]))
        yer += len(parca)
    renk, kalin, parca = kalan[0]
    girinti = metin[:len(metin) - len(metin.lstrip())]
    kalan[0] = (renk, kalin, girinti + parca.lstrip())
    return [ilk] + satira_bol(kalan, en)


def hata_svg():
    satirlar = calistir(HATALI, HATALI_AD).rstrip("\n").split("\n")
    yazi, aralik, p = 14, 22, 24
    genislik = 960
    gorunen = [g for satir in satirlar for g in satira_bol(ansi_parcalari(satir), 100)]
    yukseklik = p * 2 + 40 + (len(gorunen) + 1) * aralik + 36
    ust = p + 40
    parcalar = [f'    <g font-family="{YAZI_AILESI}" font-size="{yazi}" xml:space="preserve" style="white-space:pre">',
                f'      <text x="{p + 22}" y="{ust + 30}"><tspan fill="{SATIR_NO}">$ </tspan>'
                f'<tspan fill="{YAZI}">petek {escape(HATALI_AD)}</tspan></text>']
    for n, satir in enumerate(gorunen, 1):
        y = ust + 30 + n * aralik
        ici = "".join(
            f'<tspan fill="{renk}"{KALIN if kalin else ""}>{escape(parca)}</tspan>'
            for renk, kalin, parca in satir)
        parcalar.append(f'      <text x="{p + 22}" y="{y}">{ici}</text>')
    parcalar.append("    </g>")
    duz = [re.sub(r"\x1b\[[0-9;]*m", "", s).strip() for s in satirlar]
    aciklama = "Petek hata iletisi örneği: " + " / ".join(s for s in duz if s)
    return pencere(genislik, yukseklik, "Terminal", "\n".join(parcalar), aciklama)


def surum_oku():
    with open(os.path.join(KOK, "__init__.py"), encoding="utf-8") as f:
        return re.search(r'__version__\s*=\s*"([^"]+)"', f.read()).group(1)


def main():
    for ad, icerik in (("vitrin.svg", vitrin_svg(surum_oku())), ("hata-iletisi.svg", hata_svg())):
        yol = os.path.join(HEDEF, ad)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(icerik)
        print(f"yazıldı: {os.path.relpath(yol, KOK)}")


if __name__ == "__main__":
    main()
