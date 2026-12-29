"""Petek defteri (.defter): Markdown anlatımı ile çalıştırılabilir Petek gözlerini bir arada tutan eğitim biçimi.

Biçim düz Markdown'dur (git dostu; her metin düzenleyicide ve kod barındırma sitelerinde okunur):
  - Satır başında ```petek ile açılan çitli blok bir kod gözüdür.
  - Kod gözünün hemen ardından (arada yalnız boş satırlar) gelen ```çıktı bloğu o gözün son çıktısıdır.
  - Geri kalan her şey anlatımdır; iki kod gözü arasındaki anlatım tek bir anlatım gözüdür.

Çalıştırma "yukarıdan sırayla"dır: kod gözleri aynı ortamda baştan sırayla çalışır, bir gözü çalıştırmak
üstündeki bütün kod gözlerini yeniden çalıştırmak demektir (gizli durum yok). Bir gözdeki hata o gözü
durdurur; sonraki gözler çalışmaya devam eder (hata gösteren örnek gözler defteri kesmez).

Biçimin JS karşılığı editor/vscode-petek/defter.js; tarayıcıda çalıştırma ogretici_motor.js
gozleriCalistir ile birebirdir.
"""
import html
import io
import json
import os
import re
import shutil
import sys
import unicodedata
from contextlib import redirect_stderr, redirect_stdout

from petek.hata import CalismaZamaniHatasi, PetekHatasi, dosya_hatasi_satiri, renkli_mi, boya, uzerine_yazma_engeli

ANSI = re.compile(r"\x1b\[[0-9;]*m")
CIKTI_SINIRI = 50000  # göz başına (kod noktası); ogretici_motor.js CIKTI_SINIRI ile aynı
KESIK_ISARETI = "\n... (çıktı çok uzun olduğu için kesildi)"

_CIT_ACAN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
_CIT_KAPAYAN = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")


class Goz:
    """Defterin bir gözü: tur "anlatim" (Markdown) ya da "kod" (Petek); kod gözünde cikti son çıktıdır (yoksa None)."""

    __slots__ = ("tur", "kaynak", "cikti")

    def __init__(self, tur, kaynak, cikti=None):
        self.tur = tur
        self.kaynak = kaynak
        self.cikti = cikti

    def __eq__(self, diger):
        return isinstance(diger, Goz) and (self.tur, self.kaynak, self.cikti) == (diger.tur, diger.kaynak, diger.cikti)

    def __repr__(self):
        return f"Goz({self.tur!r}, {self.kaynak!r}, {self.cikti!r})"

    def sozluk(self):
        return {"tur": self.tur, "kaynak": self.kaynak, "cikti": self.cikti}


# ---------------------------------------------------------------------------------------------
# Biçim: ayrıştırma ve yazma (defter.js ile birebir)
# ---------------------------------------------------------------------------------------------
def _cit_ac(satir):
    """Satır çitli bir blok açıyorsa (girinti, çit, bilgi metni) döndürür (CommonMark)."""
    m = _CIT_ACAN.match(satir)
    if not m:
        return None
    cit, bilgi = m.group(2), m.group(3)
    if cit[0] == "`" and "`" in bilgi:  # ters tırnaklı çitin bilgi metninde ters tırnak olamaz
        return None
    return m.group(1), cit, bilgi.strip(" \t")


def _cit_kapar_mi(satir, cit):
    m = _CIT_KAPAYAN.match(satir)
    return bool(m) and m.group(1)[0] == cit[0] and len(m.group(1)) >= len(cit)


def _bilgi_sozcugu(bilgi):
    """Bilgi metninin ilk sözcüğü (çitin dili): ```petek, ```çıktı."""
    return unicodedata.normalize("NFC", re.split(r"[ \t]+", bilgi.strip(" \t"), maxsplit=1)[0])


def _bos_mu(satir):
    """Boş satır: yalnız boşluk ve sekme (CommonMark)."""
    return satir.strip(" \t") == ""


def _blok_sonu(satirlar, bas, cit):
    """Çitli bloğun kapanış satırının indeksi (kapanmamışsa len(satirlar))."""
    j = bas
    while j < len(satirlar) and not _cit_kapar_mi(satirlar[j], cit):
        j += 1
    return j


def _bos_kirp(satirlar):
    """Baştaki ve sondaki boş (yalnız boşluk içeren) satırları atar."""
    bas, son = 0, len(satirlar)
    while bas < son and _bos_mu(satirlar[bas]):
        bas += 1
    while son > bas and _bos_mu(satirlar[son - 1]):
        son -= 1
    return satirlar[bas:son]


def _satirlar(metin):
    metin = metin.replace("\r\n", "\n").replace("\r", "\n")
    if metin.startswith("﻿"):
        metin = metin[1:]
    if metin.endswith("\n"):
        metin = metin[:-1]
    return metin.split("\n")


def ayristir(metin):
    """.defter metnini gözlere ayırır."""
    satirlar = _satirlar(metin)
    gozler, anlatim = [], []

    def anlatimi_kapat():
        kirpik = _bos_kirp(anlatim)
        if kirpik:
            gozler.append(Goz("anlatim", "\n".join(kirpik)))
        anlatim.clear()

    i, n = 0, len(satirlar)
    while i < n:
        ac = _cit_ac(satirlar[i])
        if ac is None:
            anlatim.append(satirlar[i])
            i += 1
            continue
        girinti, cit, bilgi = ac
        j = _blok_sonu(satirlar, i + 1, cit)
        if girinti == "" and _bilgi_sozcugu(bilgi) == "petek":
            anlatimi_kapat()
            kaynak = "\n".join(satirlar[i + 1:j])
            i = j + 1
            k = i
            while k < n and _bos_mu(satirlar[k]):
                k += 1
            cikti = None
            ac2 = _cit_ac(satirlar[k]) if k < n else None
            if ac2 is not None and ac2[0] == "" and _bilgi_sozcugu(ac2[2]) == "çıktı":
                m = _blok_sonu(satirlar, k + 1, ac2[1])
                cikti = "\n".join(satirlar[k + 1:m])
                i = m + 1
            gozler.append(Goz("kod", kaynak, cikti))
        else:  # başka bir çitli blok anlatımın parçasıdır; içindeki ```petek göz sayılmaz
            anlatim.extend(satirlar[i:j + 1])
            i = j + 1
    anlatimi_kapat()
    return gozler


def _cit_sec(icerik):
    """İçeriği kesmeyecek çit: satır başındaki en uzun ters tırnak dizisinden bir uzun (en az üç)."""
    en_uzun = 0
    for satir in icerik.split("\n"):
        m = re.match(r"^ {0,3}(`+)", satir)
        if m:
            en_uzun = max(en_uzun, len(m.group(1)))
    return "`" * max(3, en_uzun + 1)


def _blok(bilgi, icerik):
    cit = _cit_sec(icerik)
    return f"{cit}{bilgi}\n{icerik}\n{cit}" if icerik != "" else f"{cit}{bilgi}\n{cit}"


def _anlatim_metni(kaynak):
    """Anlatımı yazılabilir biçime getirir: boş kenarlar atılır; satır başındaki ```petek / ```çıktı çiti bir boşlukla
    girintilenir (yoksa defter yeniden açılınca göz ya da çıktı sanılırdı; Markdown görünümü aynıdır); kapanmamış çit
    kapatılır (yoksa sonraki gözleri yutardı)."""
    satirlar = _bos_kirp(_satirlar(kaynak))
    acik = None
    for i, satir in enumerate(satirlar):
        if acik is None:
            ac = _cit_ac(satir)
            if ac is not None:
                acik = ac[1]
                if ac[0] == "" and _bilgi_sozcugu(ac[2]) in ("petek", "çıktı"):
                    satirlar[i] = " " + satir
        elif _cit_kapar_mi(satir, acik):
            acik = None
    if acik is not None:
        satirlar.append(acik)
    return "\n".join(satirlar)


def yaz(gozler):
    """Gözleri .defter metnine çevirir (gözler arasında bir boş satır; boş çıktı yazılmaz)."""
    parcalar = []
    for g in gozler:
        if g.tur == "anlatim":
            metin = _anlatim_metni(g.kaynak)
            if metin:
                parcalar.append(metin)
            continue
        kaynak = g.kaynak.replace("\r\n", "\n").replace("\r", "\n")
        blok = _blok("petek", kaynak)
        if g.cikti:
            blok += "\n\n" + _blok("çıktı", g.cikti.replace("\r\n", "\n").replace("\r", "\n"))
        parcalar.append(blok)
    return "\n\n".join(parcalar) + "\n" if parcalar else ""


# ---------------------------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------------------------
KLAVYE_ISLEVLERI = ("oku", "girdi", "sayı_oku", "sayi_oku")


def _defterde_klavye(ad):
    """Defterde klavyeden okuyan işlevlerin yerine geçer (gözler etkileşimsiz çalışır; JS motoru da aynı iletiyi verir)."""
    def kapali(*_argumanlar, **_adli):
        raise CalismaZamaniHatasi(
            f"Defterde klavyeden okunamaz: '{ad}' kullanılamıyor.",
            ipucu="Değeri doğrudan yaz (ör. ad = \"Ayşe\") ya da programı 'petek dosya.bal' ile çalıştır.")
    return kapali


def _defterde_temizle():
    """Defterde 'temizle()' ekranı değil, gözün o ana kadarki çıktısını siler (JS motoru da aynı)."""
    for akis in (sys.stdout, sys.stderr):
        if isinstance(akis, io.StringIO):
            akis.seek(0)
            akis.truncate()
    return None


def cikti_birlestir(sonuc):
    """Göz sonucunu ({"cikti", "hata"}) deftere yazılacak tek metne çevirir."""
    return "\n".join(p for p in (sonuc.get("cikti") or "", sonuc.get("hata") or "") if p)


def gozleri_calistir(kaynaklar, dizin=None):
    """Kod gözlerini aynı ortamda sırayla çalıştırır (ogretici_motor.js gozleriCalistir ile birebir).

    Her göz "göz N" adıyla ayrı ayrıştırılır ve kendi yorumlayıcısıyla çalışır; ortam ortaktır. Başka bir
    gözde tanımlanan işlev o gözün yorumlayıcısıyla çalıştığı için hata konumu tanımlandığı göze göre verilir.
    Dönüş, göz başına {"cikti": çıktı + uyarılar, "hata": hata metni ("" yoksa)}.
    dizin: göreli dosya yolları ve 'kullan' için çalışma klasörü (çalışma süresince).
    """
    from petek import cizim
    from petek.ayristirici import SozdizimCozumleyici
    from petek.belirtec import SozcukCozumleyici, kip_belirle
    from petek.calisma import KovanTablosu
    from petek.yorumlayici import Yorumlayici, beklenmeyen_hatayi_cevir

    sonuclar = []
    ortam = None
    kovan_tablosu = KovanTablosu(etkilesimli=True)
    eski_dizin = os.getcwd()
    if dizin:
        os.chdir(dizin)
    try:
        cizim.cizim_temizle()
        for i, kaynak in enumerate(kaynaklar, 1):
            ad = f"göz {i}"
            out, err = io.StringIO(), io.StringIO()
            hata = ""
            kaynak_n = kaynak
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    kip, kip_satiri = kip_belirle(kaynak, dosya_adi=ad)
                    if kip == "sistem":
                        raise CalismaZamaniHatasi(
                            "Defter gözleri eğitim kipinde çalışır; '# kip: sistem' kullanılamaz.",
                            satir=kip_satiri, dosya_adi=ad, kaynak_kod=kaynak,
                            ipucu="Sistem kipindeki programı ayrı bir .bal dosyasında çalıştır.")
                    cozumleyici = SozcukCozumleyici(kaynak, dosya_adi=ad)
                    kaynak_n = cozumleyici.kaynak_kod
                    ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi=ad, kaynak_kod=kaynak_n).ayristir()
                    yorumlayici = Yorumlayici(dosya_adi=ad, kaynak_kod=kaynak_n, ortam=ortam, kovan_tablosu=kovan_tablosu)
                    if ortam is None:
                        ortam = yorumlayici.ortam
                        for klavye_adi in KLAVYE_ISLEVLERI:
                            if klavye_adi in ortam.degerler:
                                ortam.degerler[klavye_adi] = _defterde_klavye(klavye_adi)
                        ortam.degerler["temizle"] = _defterde_temizle
                        ortam.yerlesikleri_belirle()
                    yorumlayici.yorumla(ast)
                except PetekHatasi as e:
                    hata = ANSI.sub("", e.bicimlendir())
                except Exception as e:  # beklenmeyen iç hata da konumlu ve Türkçe
                    hata = ANSI.sub("", beklenmeyen_hatayi_cevir(e, dosya_adi=ad, kaynak_kod=kaynak_n).bicimlendir())
            parcalar = (out.getvalue().rstrip("\n"), ANSI.sub("", err.getvalue()).rstrip("\n"))
            cikti = "\n".join(p for p in parcalar if p)
            if len(cikti) > CIKTI_SINIRI:
                cikti = cikti[:CIKTI_SINIRI] + KESIK_ISARETI
            sonuclar.append({"cikti": cikti, "hata": hata.rstrip("\n")})
    finally:
        if dizin:
            os.chdir(eski_dizin)
    return sonuclar


def defteri_calistir(gozler, dizin=None):
    """Bütün kod gözlerini çalıştırıp çıktılarını gözlere yazar; göz başına sonuç listesini döndürür."""
    kod_gozleri = [g for g in gozler if g.tur == "kod"]
    sonuclar = gozleri_calistir([g.kaynak for g in kod_gozleri], dizin=dizin)
    for g, s in zip(kod_gozleri, sonuclar):
        g.cikti = cikti_birlestir(s) or None
    return sonuclar


# ---------------------------------------------------------------------------------------------
# Markdown -> HTML (yalnız standart kitaplık; ham HTML kaçışlanır)
# ---------------------------------------------------------------------------------------------
_GUVENLI_URL = re.compile(r"^(https?://|mailto:|#|\./|\.\./|/)|^[^:/?#]+(/|$|[?#])", re.IGNORECASE)


def _url(adres):
    adres = adres.strip()
    return adres if _GUVENLI_URL.match(adres) else None


def _vurgu(metin):
    """**kalın**, __kalın__, *eğik*, _eğik_ (sözcük içindeki alt çizgi eğik yapmaz: degisken_adi)."""
    metin = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", metin)
    metin = re.sub(r"(?<![\w_])__(?=\S)(.+?)(?<=\S)__(?![\w_])", r"<strong>\1</strong>", metin)
    metin = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", metin)
    return re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", metin)


def _satir_ici(metin):
    """Satır içi Markdown: `kod`, **kalın**, *eğik*, [bağlantı](adres), ![resim](adres), <https://...>, satır sonu.
    Üretilen etiketler yer tutucuyla saklanır; adreslerdeki _ ve * vurguya dönüşmez."""
    parcalar = re.split(r"(`+)(.+?)(?<!`)\1(?!`)", metin.replace("\x00", ""), flags=re.S)
    sonuc = []
    for i in range(0, len(parcalar), 3):
        sakli = []

        def sakla(parca):
            sakli.append(parca)
            return f"\x00{len(sakli) - 1}\x00"

        def resim(m):
            adres = _url(html.unescape(m.group(2)))
            if adres is None:
                return m.group(0)
            return sakla(f'<img alt="{m.group(1)}" src="{html.escape(adres, quote=True)}">')

        def baglanti(m):
            adres = _url(html.unescape(m.group(2)))
            if adres is None:
                return m.group(0)
            return sakla(f'<a href="{html.escape(adres, quote=True)}">{_vurgu(m.group(1))}</a>')

        duz = html.escape(parcalar[i], quote=True)
        duz = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|>~])", lambda m: f"&#{ord(m.group(1))};", duz)
        duz = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", resim, duz)
        duz = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", baglanti, duz)
        duz = re.sub(r"&lt;(https?://[^\s&]+)&gt;", lambda m: sakla(f'<a href="{m.group(1)}">{m.group(1)}</a>'), duz)
        duz = _vurgu(duz)
        duz = re.sub(r"(?: {2,}|\\)\n", "<br>\n", duz)
        duz = re.sub(r"\x00(\d+)\x00", lambda m: sakli[int(m.group(1))], duz)
        sonuc.append(duz)
        if i + 2 < len(parcalar):
            kod = parcalar[i + 2].replace("\n", " ")
            if kod.strip() and kod.startswith(" ") and kod.endswith(" "):
                kod = kod[1:-1]
            sonuc.append(f"<code>{html.escape(kod)}</code>")
    return "".join(sonuc)


_BASLIK = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
_CIZGI = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_ALINTI = re.compile(r"^ {0,3}> ?")
_LISTE = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])([ \t]+|$)(.*)$")
_TABLO_AYRAC = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$")


def _tablo_hucreleri(satir):
    satir = satir.strip()
    if satir.startswith("|"):
        satir = satir[1:]
    if satir.endswith("|") and not satir.endswith("\\|"):
        satir = satir[:-1]
    return [h.strip().replace("\\|", "|") for h in re.split(r"(?<!\\)\|", satir)]


def _blok_baslar_mi(satir):
    return bool(_cit_ac(satir) or _BASLIK.match(satir) or _CIZGI.match(satir) or _ALINTI.match(satir) or _LISTE.match(satir))


def md_html(metin):
    """Markdown metnini güvenli HTML'e çevirir (başlık, paragraf, liste, alıntı, kod, tablo, çizgi)."""
    satirlar = _satirlar(metin) if metin else []
    cikti = []
    i, n = 0, len(satirlar)
    while i < n:
        satir = satirlar[i]
        if not satir.strip():
            i += 1
            continue
        ac = _cit_ac(satir)
        if ac is not None:
            girinti, cit, bilgi = ac
            j = _blok_sonu(satirlar, i + 1, cit)
            govde = "\n".join(s[len(girinti):] if s.startswith(girinti) else s.lstrip() for s in satirlar[i + 1:j])
            dil = _bilgi_sozcugu(bilgi)
            sinif = f' class="dil-{html.escape(dil, quote=True)}"' if dil else ""
            cikti.append(f"<pre><code{sinif}>{html.escape(govde)}</code></pre>")
            i = j + 1
            continue
        m = _BASLIK.match(satir)
        if m:
            d = len(m.group(1))
            cikti.append(f"<h{d}>{_satir_ici(m.group(2) or '')}</h{d}>")
            i += 1
            continue
        if _CIZGI.match(satir):
            cikti.append("<hr>")
            i += 1
            continue
        if _ALINTI.match(satir):
            ic = []
            while i < n and satirlar[i].strip() and (_ALINTI.match(satirlar[i]) or not _blok_baslar_mi(satirlar[i])):
                ic.append(_ALINTI.sub("", satirlar[i], count=1))
                i += 1
            cikti.append(f"<blockquote>{md_html(chr(10).join(ic))}</blockquote>")
            continue
        m = _LISTE.match(satir)
        if m:
            sirali = m.group(2)[0].isdigit()
            ogeler = []
            while i < n:
                m = _LISTE.match(satirlar[i])
                if not m or m.group(2)[0].isdigit() != sirali:
                    break
                girinti = len(m.group(1)) + len(m.group(2)) + max(1, len(m.group(3)))
                ic = [m.group(4)]
                i += 1
                while i < n:
                    s = satirlar[i]
                    if not s.strip():
                        if i + 1 < n and satirlar[i + 1].startswith(" " * girinti) and satirlar[i + 1].strip():
                            ic.append("")
                            i += 1
                            continue
                        break
                    if s.startswith(" " * girinti):
                        ic.append(s[girinti:])
                    elif _LISTE.match(s) or _blok_baslar_mi(s):
                        break
                    else:  # tembel devam satırı
                        ic.append(s.strip())
                    i += 1
                ic_html = md_html("\n".join(ic))
                if ic_html.startswith("<p>") and ic_html.count("<p>") == 1:  # sıkı liste
                    ic_html = ic_html[3:].replace("</p>", "", 1)
                ogeler.append(f"<li>{ic_html}</li>")
                while i < n and not satirlar[i].strip():
                    if i + 1 < n and _LISTE.match(satirlar[i + 1]):
                        i += 1
                    else:
                        break
            etiket = "ol" if sirali else "ul"
            cikti.append(f"<{etiket}>{''.join(ogeler)}</{etiket}>")
            continue
        if "|" in satir and i + 1 < n and _TABLO_AYRAC.match(satirlar[i + 1]) and "-" in satirlar[i + 1]:
            basliklar = _tablo_hucreleri(satir)
            hizalar = []
            for h in _tablo_hucreleri(satirlar[i + 1]):
                hizalar.append("center" if h.startswith(":") and h.endswith(":") else
                               "right" if h.endswith(":") else "left" if h.startswith(":") else "")
            i += 2
            govde = []
            while i < n and satirlar[i].strip() and "|" in satirlar[i]:
                govde.append(_tablo_hucreleri(satirlar[i]))
                i += 1

            def hucre(etiket, metin, k):
                hiza = hizalar[k] if k < len(hizalar) and hizalar[k] else ""
                stil = f' style="text-align:{hiza}"' if hiza else ""
                return f"<{etiket}{stil}>{_satir_ici(metin)}</{etiket}>"

            bas = "".join(hucre("th", h, k) for k, h in enumerate(basliklar))
            satir_html = "".join("<tr>" + "".join(hucre("td", r[k] if k < len(r) else "", k) for k in range(len(basliklar))) + "</tr>"
                                 for r in govde)
            cikti.append(f'<div class="tablo"><table><thead><tr>{bas}</tr></thead><tbody>{satir_html}</tbody></table></div>')
            continue
        paragraf = [satir]
        i += 1
        while i < n and satirlar[i].strip() and not _blok_baslar_mi(satirlar[i]):
            paragraf.append(satirlar[i])
            i += 1
        metin_p = "\n".join(s.lstrip() for s in paragraf)
        cikti.append(f"<p>{_satir_ici(metin_p)}</p>")
    return "\n".join(cikti)


# ---------------------------------------------------------------------------------------------
# Tek dosya, çevrimdışı, etkileşimli HTML sayfası
# ---------------------------------------------------------------------------------------------
def _baslik_bul(gozler, varsayilan):
    for g in gozler:
        if g.tur == "anlatim":
            for satir in g.kaynak.split("\n"):
                m = re.match(r"^ {0,3}#[ \t]+(.+?)[ \t#]*$", satir)
                if m:
                    return re.sub(r"[`*_]", "", m.group(1)).strip()
            break
    return varsayilan


def _cikti_html(sonuc):
    parcalar = []
    if sonuc.get("cikti"):
        parcalar.append(html.escape(sonuc["cikti"]))
    if sonuc.get("hata"):
        parcalar.append(f'<span class="hata">{html.escape(sonuc["hata"])}</span>')
    return "\n".join(parcalar)


def html_uret(gozler, baslik, sonuclar=None):
    """Defteri tek dosya HTML sayfasına çevirir. Kod gözleri tarayıcıda (gömülü çevrimdışı motor) düzenlenip
    yukarıdan sırayla çalıştırılabilir. sonuclar: kod gözü başına {"cikti", "hata"} (yoksa deftere yazılı çıktı)."""
    from petek import __version__
    from petek.ogretici import motor_js_uret

    parcalar = []
    no = 0
    for g in gozler:
        if g.tur == "anlatim":
            parcalar.append(f'<section class="goz anlatim">{md_html(g.kaynak)}</section>')
            continue
        sonuc = sonuclar[no] if sonuclar is not None and no < len(sonuclar) else {"cikti": g.cikti or "", "hata": ""}
        no += 1
        satir_sayisi = max(1, g.kaynak.count("\n") + 1)
        cikti_html = _cikti_html(sonuc)
        parcalar.append(
            f'<section class="goz kod" data-no="{no}"><div class="goz-ust"><span class="goz-no">Göz {no}</span>'
            f'<button type="button" class="calistir" title="Bu gözü ve üstündekileri çalıştır (Ctrl+Enter)">▶ Çalıştır</button></div>'
            f'<textarea spellcheck="false" autocapitalize="off" autocomplete="off" rows="{satir_sayisi}" '
            f'aria-label="Göz {no} kodu">{html.escape(g.kaynak)}</textarea>'
            f'<pre class="cikti"{"" if cikti_html else " hidden"} aria-live="polite">{cikti_html}</pre></section>')
    degerler = {"BASLIK": html.escape(baslik), "SURUM": html.escape(__version__),
                "GOZLER": "\n".join(parcalar), "MOTOR": motor_js_uret()}
    # Tek geçişte değiştirilir: eklenen içerikteki (ör. bir gözdeki "__MOTOR__") yer tutucu yeniden değiştirilmez
    return re.sub(r"__(BASLIK|SURUM|GOZLER|MOTOR)__", lambda m: degerler[m.group(1)], _HTML_SABLONU)


_HTML_SABLONU = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="Petek __SURUM__ (petek defter --html)">
<title>__BASLIK__</title>
<style>
:root {
  color-scheme: light;
  --zemin: #fbf8f2; --yuzey: #ffffff; --yazi: #2a2118; --soluk: #6f6253; --cizgi: #e6dccb;
  --bal: #a3590c; --bal-acik: #f6c453; --ana-yazi: #ffffff; --kod-zemin: #f5efe4; --hata: #b3261e; --uyari-zemin: #fff4d6;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --zemin: #15110c; --yuzey: #1f1912; --yazi: #f1e6d2; --soluk: #b3a38c; --cizgi: #3a2f22;
    --bal: #f0a945; --bal-acik: #f6c453; --ana-yazi: #1f1912; --kod-zemin: #120e09; --hata: #ff8a80; --uyari-zemin: #3a2c10;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --zemin: #15110c; --yuzey: #1f1912; --yazi: #f1e6d2; --soluk: #b3a38c; --cizgi: #3a2f22;
  --bal: #f0a945; --bal-acik: #f6c453; --ana-yazi: #1f1912; --kod-zemin: #120e09; --hata: #ff8a80; --uyari-zemin: #3a2c10;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--zemin); color: var(--yazi); font: 16px/1.6 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 860px; margin: 0 auto; padding: 24px 16px 64px; }
.arac { position: sticky; top: 0; z-index: 2; display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
  padding: 10px 0; background: var(--zemin); border-bottom: 1px solid var(--cizgi); margin-bottom: 16px; }
.arac .not { color: var(--soluk); font-size: 13px; margin-left: auto; }
button { font: inherit; font-size: 14px; padding: 4px 12px; border-radius: 6px; border: 1px solid var(--cizgi);
  background: var(--yuzey); color: var(--yazi); cursor: pointer; }
button:hover { border-color: var(--bal); }
button.ana { background: var(--bal); border-color: var(--bal); color: var(--ana-yazi); }
button:disabled { opacity: .5; cursor: default; }
code, pre, textarea { font: 14px/1.5 ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace; }
.anlatim code { background: var(--kod-zemin); padding: 1px 5px; border-radius: 4px; }
.anlatim pre { background: var(--kod-zemin); padding: 10px 12px; border-radius: 8px; overflow-x: auto; }
.anlatim pre code { background: none; padding: 0; }
.anlatim a { color: var(--bal); }
.anlatim blockquote { margin: 0; padding: 2px 14px; border-left: 4px solid var(--bal-acik); color: var(--soluk); }
.anlatim img { max-width: 100%; }
.tablo { overflow-x: auto; }
.anlatim table { border-collapse: collapse; margin: 8px 0; }
.anlatim th, .anlatim td { border: 1px solid var(--cizgi); padding: 4px 10px; }
.goz.kod { margin: 14px 0; border: 1px solid var(--cizgi); border-radius: 10px; background: var(--yuzey); overflow: hidden; }
.goz.kod.calisiyor { border-color: var(--bal); }
.goz-ust { display: flex; align-items: center; justify-content: space-between; padding: 4px 8px 4px 12px;
  border-bottom: 1px solid var(--cizgi); font-size: 13px; color: var(--soluk); }
.goz.kod textarea { display: block; width: 100%; border: 0; resize: vertical; padding: 10px 12px; background: var(--kod-zemin);
  color: var(--yazi); tab-size: 4; white-space: pre; overflow-x: auto; outline: none; }
.goz.kod textarea:focus { box-shadow: inset 3px 0 0 var(--bal); }
.cikti { margin: 0; padding: 10px 12px; border-top: 1px solid var(--cizgi); white-space: pre-wrap; overflow-wrap: anywhere; }
.cikti .hata { color: var(--hata); }
.cikti .destek { display: block; background: var(--uyari-zemin); border-radius: 6px; padding: 6px 8px; color: var(--yazi); }
footer { color: var(--soluk); font-size: 13px; margin-top: 40px; border-top: 1px solid var(--cizgi); padding-top: 10px; }
</style>
</head>
<body>
<main>
<div class="arac" role="toolbar" aria-label="Defter">
<button type="button" class="ana" id="hepsini">▶ Tümünü çalıştır</button>
<button type="button" id="sifirla" title="Kodu ve çıktıları sayfanın ilk hâline döndür">Sıfırla</button>
<span class="not">Gözler yukarıdan sırayla çalışır: bir gözü çalıştırmak üstündeki gözleri de yeniden çalıştırır (Ctrl+Enter).</span>
</div>
__GOZLER__
<footer>Petek __SURUM__ defteri · <code>petek defter --html</code> ile üretildi · Kod bu sayfaya gömülü çevrimdışı Petek motoruyla tarayıcında çalışır.</footer>
</main>
<script>__MOTOR__</script>
<script>
(function () {
  "use strict";
  var gozler = Array.prototype.slice.call(document.querySelectorAll("section.goz.kod"));
  var ilk = gozler.map(function (g) {
    return { kod: g.querySelector("textarea").value, html: g.querySelector(".cikti").innerHTML };
  });
  function boyutla(t) { t.style.height = "auto"; t.style.height = (t.scrollHeight + 2) + "px"; }
  function kaynaklar(k) { return gozler.slice(0, k + 1).map(function (g) { return g.querySelector("textarea").value; }); }
  function goster(g, r) {
    var pre = g.querySelector(".cikti");
    pre.textContent = "";
    if (r.cikti) pre.appendChild(document.createTextNode(r.cikti));
    if (r.hata) {
      if (r.cikti) pre.appendChild(document.createTextNode("\\n"));
      var s = document.createElement("span");
      s.className = r.destek === false ? "destek" : "hata";
      s.textContent = r.hata;
      pre.appendChild(s);
    } else if (r.destek === false) {
      var d = document.createElement("span");
      d.className = "destek";
      d.textContent = "Bu göz çalıştırılmadı: " + (r.neden || "çevrimdışı motor desteklemiyor") + ".";
      pre.appendChild(d);
    }
    pre.hidden = !pre.firstChild;
  }
  function calistir(k) {  // 1..k gözleri baştan çalışır; çıktıları da yenilenir (gizli durum yok)
    if (!window.PetekMotoru || !window.PetekMotoru.gozleriCalistir) return;
    var sonuclar = window.PetekMotoru.gozleriCalistir(kaynaklar(k));
    for (var i = 0; i <= k; i++) goster(gozler[i], sonuclar[i]);
  }
  gozler.forEach(function (g, k) {
    var t = g.querySelector("textarea");
    boyutla(t);
    t.addEventListener("input", function () { boyutla(t); });
    t.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); calistir(k); return; }
      if (e.key === "Tab" && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {
        e.preventDefault();
        var a = t.selectionStart, b = t.selectionEnd;
        t.value = t.value.slice(0, a) + "    " + t.value.slice(b);
        t.selectionStart = t.selectionEnd = a + 4;
        boyutla(t);
      }
    });
    g.querySelector("button.calistir").addEventListener("click", function () { calistir(k); });
  });
  document.getElementById("hepsini").addEventListener("click", function () { if (gozler.length) calistir(gozler.length - 1); });
  document.getElementById("sifirla").addEventListener("click", function () {
    gozler.forEach(function (g, k) {
      var t = g.querySelector("textarea");
      t.value = ilk[k].kod; boyutla(t);
      var pre = g.querySelector(".cikti");
      pre.innerHTML = ilk[k].html; pre.hidden = !ilk[k].html;
    });
  });
})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------------------------
# Komut satırı: petek defter <dosya.defter> [--html [-o sayfa.html]] | petek defter --json
# ---------------------------------------------------------------------------------------------
KULLANIM = "Kullanım: petek defter <dosya.defter> [--html [-o sayfa.html]]"


def _json_kipi():
    """Editör arayüzü: stdin {"gozler": [kaynak, ...], "dizin": klasör?} -> stdout {"surum": 1, "gozler": [...]}."""
    try:
        istek = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        kaynaklar = istek["gozler"]
        if not isinstance(kaynaklar, list) or not all(isinstance(k, str) for k in kaynaklar):
            raise ValueError("gozler")
        dizin = istek.get("dizin")
        if dizin is not None and not isinstance(dizin, str):
            raise ValueError("dizin")
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        print(boya("[Hata]", "1;31", renkli_mi()) + " Defter isteği okunamadı: stdin'de {\"gozler\": [\"kod\", ...]} biçiminde JSON bekleniyordu.",
              file=sys.stderr)
        return 2
    if dizin and not os.path.isdir(dizin):
        dizin = None
    sonuclar = gozleri_calistir(kaynaklar, dizin=dizin)
    sys.stdout.write(json.dumps({"surum": 1, "gozler": sonuclar}, ensure_ascii=True))
    sys.stdout.write("\n")
    return 0


def _defteri_yaz(yol, metin):
    """Defteri yanında yazılan geçici dosyayla değiştirir: disk dolarsa ya da metin yazılamazsa eski defter yerinde kalır."""
    metin.encode("utf-8")
    asil = os.path.realpath(yol)  # bağ ise gösterdiği dosya değişir
    gecici = f"{asil}.yeni"
    try:
        f = open(gecici, "x", encoding="utf-8")
    except (FileExistsError, PermissionError):  # klasöre yazılamıyor: defterin kendisine yazılır
        with open(asil, "w", encoding="utf-8") as f:
            f.write(metin)
        return
    try:
        with f:
            f.write(metin)
        shutil.copymode(asil, gecici)
        os.replace(gecici, asil)
    except BaseException:
        os.unlink(gecici)
        raise


def defter_cli(hedefler, html_kipi=False, cikti=None, json_kipi=False):
    """'petek defter' alt komutu."""
    if json_kipi:
        if hedefler:
            print(KULLANIM + "\n       petek defter --json   (stdin'den JSON; editör içindir)", file=sys.stderr)
            return 1
        return _json_kipi()
    if len(hedefler) != 1:
        print(KULLANIM, file=sys.stderr)
        return 1
    yol = hedefler[0]
    if not yol.endswith(".defter"):
        print(f"{boya('[Hata]', '1;31', renkli_mi())} '{yol}' bir defter dosyası değil (uzantı .defter olmalı).", file=sys.stderr)
        print("İpucu: Petek programını çalıştırmak için: petek dosya.bal", file=sys.stderr)
        return 1
    if not os.path.exists(yol):
        print(f"{boya('[Hata]', '1;31', renkli_mi())} '{yol}' dosyası bulunamadı.", file=sys.stderr)
        return 1
    try:
        with open(yol, "r", encoding="utf-8") as f:
            metin = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', yol, e, renkli_mi())}", file=sys.stderr)
        return 1
    hedef = (cikti or os.path.splitext(yol)[0] + ".html") if html_kipi else None
    engel = hedef and uzerine_yazma_engeli(hedef, "html")
    if engel:
        print(f"{boya('[Hata]', '1;31', renkli_mi())} {engel}", file=sys.stderr)
        print(f"İpucu: Hedefi .html uzantısıyla ver: petek defter {yol} --html -o sayfa.html", file=sys.stderr)
        return 1
    gozler = ayristir(metin)
    sonuclar = defteri_calistir(gozler, dizin=os.path.dirname(os.path.abspath(yol)))
    hatalilar = [(i, s["hata"]) for i, s in enumerate(sonuclar, 1) if s["hata"]]
    if html_kipi:
        baslik = _baslik_bul(gozler, os.path.splitext(os.path.basename(yol))[0])
        sayfa = html_uret(gozler, baslik, sonuclar)
        try:
            sayfa.encode("utf-8")  # yazılamayan karakter, var olan sayfa boşaltılmadan bildirilir
            with open(hedef, "w", encoding="utf-8") as f:
                f.write(sayfa)
        except (OSError, UnicodeEncodeError) as e:
            print(f"{boya('[Hata]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyasına yazılamadı', hedef, e, renkli_mi())}", file=sys.stderr)
            return 1
        print(f"🐝 [Petek Defter] {len(sonuclar)} göz çalıştı; HTML sayfası oluşturuldu: {hedef}")
    else:
        yeni = yaz(gozler)
        if yeni != metin:
            try:
                with open(yol, "r", encoding="utf-8") as f:
                    simdiki = f.read()
                if simdiki != metin:  # gözler çalışırken düzenlendi: o değişiklik ezilmez
                    print(f"{boya('[Hata]', '1;31', renkli_mi())} '{yol}' gözler çalışırken değişti; çıktılar yazılmadı.", file=sys.stderr)
                    print(f"İpucu: Defteri kaydettikten sonra yeniden çalıştır: petek defter {yol}", file=sys.stderr)
                    return 1
                _defteri_yaz(yol, yeni)
            except (OSError, UnicodeError) as e:
                print(f"{boya('[Hata]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyasına yazılamadı', yol, e, renkli_mi())}", file=sys.stderr)
                return 1
        durum = "çıktılar güncellendi" if yeni != metin else "çıktılar zaten günceldi"
        print(f"🐝 [Petek Defter] {yol}: {len(sonuclar)} göz çalıştı, {durum}.")
    for no, hata in hatalilar:
        satirlar = hata.split("\n")
        ileti = satirlar[1].strip() if len(satirlar) > 1 else satirlar[0]
        print(f"  ✗ göz {no}: {ileti}")
    return 0
