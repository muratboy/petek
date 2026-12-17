#!/usr/bin/env python3
"""
Petek Programlama Dili - Belge Testleri

README.md, CHANGELOG.md ve docs/ altındaki kullanıcı belgelerini denetler:
- Her ```petek bloğu ayrı bir program olarak (`petek program.bal`) çalıştırılır. Bloğun hemen ardından
  ```çıktı bloğu geliyorsa ekrana yazılanlar (uyarı ve hata iletileri dahil) onunla birebir aynı olmalıdır;
  gelmiyorsa program hatasız bitmelidir. Çalıştırılmayacak örnekler (klavye girdisi, rastgele sayı,
  dosya ya da çizim yan etkisi olanlar) ```text bloğuna yazılır.
- Göreli bağlantılar ve resimler var olan dosyalara, `#çapa` bağlantıları var olan başlıklara gider.

Kullanım:
    python3 -m unittest tests/test_belgeler.py    -> Testleri çalıştırır
    python3 tests/test_belgeler.py --guncelle    -> ```çıktı bloklarını gerçek çıktıyla yeniden yazar
"""

import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote

PETEK_DIZINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Örnekleri çalıştırılan ve bağlantıları denetlenen belgeler
BELGELER = [
    "README.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "docs/README.md",
    "docs/KURULUM.md",
    "docs/DIL_REHBERI.md",
    "docs/YERLESIKLER.md",
    "docs/KOMUTLAR.md",
    "docs/MIMARI.md",
    "docs/OGRETICI.md",
]

_CIT_ACILIS = re.compile(r"^(?P<girinti>[ ]*)(?P<cit>`{3,})(?P<bilgi>[^`]*)$")


class Ornek:
    def __init__(self, belge, satir, kod, cikti, cikti_araligi):
        self.belge = belge
        self.satir = satir                # kod bloğunun açılış çitinin satır numarası (1'den)
        self.kod = kod
        self.cikti = cikti                # beklenen çıktı; ```çıktı bloğu yoksa None
        self.cikti_araligi = cikti_araligi  # ```çıktı bloğunun içerik satırları [bas, son)


def _bloklar(satirlar):
    """Çitli blokları sırayla döndürür: (bilgi, girinti, açılış_satırı, içerik_baş, içerik_son)."""
    i = 0
    while i < len(satirlar):
        m = _CIT_ACILIS.match(satirlar[i])
        if not m:
            i += 1
            continue
        girinti, cit, bilgi = m.group("girinti"), m.group("cit"), m.group("bilgi").strip()
        son = i + 1
        while son < len(satirlar):
            s = satirlar[son].strip()
            if s.startswith(cit) and set(s) == {"`"}:
                break
            son += 1
        yield bilgi, girinti, i, i + 1, son
        i = son + 1


def _girintisiz(satirlar, girinti):
    return [s[len(girinti):] if s.startswith(girinti) else s.lstrip(" ") for s in satirlar]


def ornekleri_bul(belge):
    """Belgedeki ```petek bloklarını ve (varsa) hemen ardından gelen ```çıktı bloklarını bulur."""
    if not os.path.isfile(os.path.join(PETEK_DIZINI, belge)):
        return []  # eksik belgeyi test_belgeler_var bildirir
    with open(os.path.join(PETEK_DIZINI, belge), encoding="utf-8") as f:
        satirlar = f.read().split("\n")
    bloklar = list(_bloklar(satirlar))
    ornekler = []
    for n, (bilgi, girinti, acilis, bas, son) in enumerate(bloklar):
        if bilgi != "petek":
            continue
        kod = "\n".join(_girintisiz(satirlar[bas:son], girinti)) + "\n"
        cikti, aralik = None, None
        if n + 1 < len(bloklar):
            s_bilgi, s_girinti, s_acilis, s_bas, s_son = bloklar[n + 1]
            arasi = satirlar[son + 1:s_acilis]
            if s_bilgi == "çıktı" and all(not s.strip() for s in arasi):
                cikti = "\n".join(_girintisiz(satirlar[s_bas:s_son], s_girinti))
                aralik = (s_bas, s_son, s_girinti)
        ornekler.append(Ornek(belge, acilis + 1, kod, cikti, aralik))
    return ornekler


def cikti_duzenle(metin):
    """ANSI kodlarını temizler, satır sonu boşluklarını ve sondaki boş satırları atar."""
    temiz = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", metin)
    return "\n".join(s.rstrip() for s in temiz.split("\n")).strip("\n")


def calistir(kod):
    """Kodu geçici bir klasörde 'petek program.bal' olarak çalıştırır: (çıkış kodu, ekran çıktısı)."""
    with tempfile.TemporaryDirectory() as klasor:
        with open(os.path.join(klasor, "program.bal"), "w", encoding="utf-8") as f:
            f.write(kod)
        ortam = dict(os.environ, PYTHONUNBUFFERED="1")
        ortam.pop("PETEK_HATA_AYIKLA", None)
        sonuc = subprocess.run([sys.executable, os.path.join(PETEK_DIZINI, "ana.py"), "program.bal"],
                               cwd=klasor, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8", timeout=60, env=ortam)
    return sonuc.returncode, cikti_duzenle(sonuc.stdout)


def tum_ornekler():
    return [o for belge in BELGELER for o in ornekleri_bul(belge)]


def calistir_hepsi(ornekler):
    with ThreadPoolExecutor(max_workers=min(16, (os.cpu_count() or 2) * 2)) as havuz:
        return list(havuz.map(lambda o: calistir(o.kod), ornekler))


# --- Bağlantılar -------------------------------------------------------------------------------------

_BAGLANTI = re.compile(r"(?<!!)\[(?:[^\]\[]|\[[^\]]*\])*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_RESIM = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
_HTML = re.compile(r"""(?:src|href|srcset)=["']([^"']+)["']""")


def _citsiz(metin):
    """Çitli kod bloklarını boşaltır (içlerindeki '#' satırları başlık değildir)."""
    satirlar = metin.split("\n")
    for _bilgi, _girinti, acilis, _bas, son in list(_bloklar(satirlar)):
        for k in range(acilis, min(son + 1, len(satirlar))):
            satirlar[k] = ""
    return "\n".join(satirlar)


def _kod_disi(metin):
    """Çitli kod bloklarını ve satır içi kodu atar (içlerindeki köşeli parantezler bağlantı değildir)."""
    return re.sub(r"`[^`\n]*`", "", _citsiz(metin))


def baslik_capasi(baslik):
    """GitHub'ın başlıktan çapa üretme kuralı: küçük harf, harf/rakam/işaret/-/boşluk dışı atılır, boşluk -."""
    baslik = re.sub(r"<[^>]+>", "", baslik)
    baslik = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", baslik)
    baslik = baslik.replace("`", "").replace("*", "").strip().lower()
    tutulan = "".join(c for c in baslik if c in "- _" or unicodedata.category(c)[0] in "LMN")
    return tutulan.replace(" ", "-")


def capalar(yol):
    with open(yol, encoding="utf-8") as f:
        metin = _citsiz(f.read())  # başlıktaki satır içi kod çapaya katılır
    sayac, sonuc = {}, set()
    for m in re.finditer(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", metin, re.MULTILINE):
        capa = baslik_capasi(m.group(1))
        if capa in sayac:
            sayac[capa] += 1
            capa = f"{capa}-{sayac[capa]}"
        else:
            sayac[capa] = 0
        sonuc.add(capa)
    for m in re.finditer(r"""<a\s+(?:name|id)=["']([^"']+)["']""", metin):
        sonuc.add(m.group(1))
    return sonuc


def _sade(capa):
    """Birleşen işaretleri atar: 'i̇şlevler' ile 'işlevler' aynı sayılır (öneri için)."""
    return "".join(c for c in unicodedata.normalize("NFD", capa) if unicodedata.category(c) != "Mn")


def kirik_baglantilar(belge):
    yol = os.path.join(PETEK_DIZINI, belge)
    if not os.path.isfile(yol):
        return [f"{belge}: belge yok"]
    with open(yol, encoding="utf-8") as f:
        metin = _kod_disi(f.read())
    hedefler = _BAGLANTI.findall(metin) + _RESIM.findall(metin) + _HTML.findall(metin)
    kiriklar = []
    for hedef in hedefler:
        if re.match(r"^[a-z][a-z0-9+.-]*:", hedef, re.IGNORECASE):  # http:, https:, mailto: ...
            continue
        dosya, _, capa = hedef.partition("#")
        dosya, capa = unquote(dosya), unquote(capa)
        hedef_yol = os.path.normpath(os.path.join(os.path.dirname(yol), dosya)) if dosya else yol
        if not os.path.exists(hedef_yol):
            kiriklar.append(f"{belge}: dosya yok: {hedef}")
        elif capa and hedef_yol.endswith(".md") and capa not in capalar(hedef_yol):
            yakin = [c for c in capalar(hedef_yol) if _sade(c) == _sade(capa)]
            oneri = f" (doğrusu: #{yakin[0]})" if yakin else ""
            kiriklar.append(f"{belge}: başlık yok: {hedef}{oneri}")
    return kiriklar


# --- Testler -----------------------------------------------------------------------------------------

class TestBelgeOrnekleri(unittest.TestCase):

    def test_belgeler_var(self):
        for belge in BELGELER:
            self.assertTrue(os.path.isfile(os.path.join(PETEK_DIZINI, belge)), belge)

    def test_ornekler_calisir_ve_ciktilar_tutar(self):
        ornekler = tum_ornekler()
        self.assertGreater(len(ornekler), 0)
        for ornek, (kod, cikti) in zip(ornekler, calistir_hepsi(ornekler)):
            with self.subTest(belge=ornek.belge, satir=ornek.satir):
                if ornek.cikti is None:
                    self.assertEqual(kod, 0, f"{ornek.belge}:{ornek.satir} hatasız çalışmalı:\n{cikti}")
                else:
                    self.assertEqual(cikti, cikti_duzenle(ornek.cikti),
                                     f"{ornek.belge}:{ornek.satir} çıktısı belgedekiyle aynı değil")

    def test_baglantilar_ve_capalar(self):
        kiriklar = [k for belge in BELGELER for k in kirik_baglantilar(belge)]
        self.assertEqual(kiriklar, [], "\n".join(kiriklar))

    def test_baslik_capasi_kurali(self):
        self.assertEqual(baslik_capasi("Hızlı bakış"), "hızlı-bakış")
        self.assertEqual(baslik_capasi("5. Yerleşik İşlevler (Standart Kütüphane)"),
                         "5-yerleşik-i\u0307şlevler-standart-kütüphane")
        self.assertEqual(baslik_capasi("`petek derle`: yerel kod"), "petek-derle-yerel-kod")
        self.assertEqual(baslik_capasi("🚀 Kurulum"), "-kurulum")


def ciktilari_guncelle():
    """Her belgedeki ```çıktı bloklarını gerçek çıktıyla yeniden yazar."""
    for belge in BELGELER:
        ornekler = [o for o in ornekleri_bul(belge) if o.cikti_araligi]
        if not ornekler:
            continue
        yol = os.path.join(PETEK_DIZINI, belge)
        with open(yol, encoding="utf-8") as f:
            satirlar = f.read().split("\n")
        degisen = 0
        for ornek, (_kod, cikti) in reversed(list(zip(ornekler, calistir_hepsi(ornekler)))):
            bas, son, girinti = ornek.cikti_araligi
            yeni = [girinti + s if s else "" for s in cikti.split("\n")] if cikti else []
            if satirlar[bas:son] != yeni:
                satirlar[bas:son] = yeni
                degisen += 1
        if degisen:
            with open(yol, "w", encoding="utf-8") as f:
                f.write("\n".join(satirlar))
        print(f"{belge}: {len(ornekler)} çıktı bloğu, {degisen} güncellendi")


if __name__ == "__main__":
    if "--guncelle" in sys.argv:
        ciktilari_guncelle()
    else:
        unittest.main()
