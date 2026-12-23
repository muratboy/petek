#!/usr/bin/env python3
"""
Petek Programlama Dili - Örnek Programların Çıktı Testleri

ornekler/ dizini altındaki .bal dosyalarını çalıştırıp çıktılarını
ornekler/*.beklenen dosyaları ile karşılaştırarak doğrular.
Çıktısı birebir karşılaştırılamayan örnekler (ATLANANLAR: klavye girdisi, rastgele sayı, dosya yolu, arılar, saat)
geçici bir klasörde, belirlenmiş bir girdiyle, yorumlayıcıda ve --hızlı'da çalıştırılır; çıktılarının değişen
kısımları sabit bir biçime getirilip tests/ornek_ciktilari/ altındaki dosyalarla karşılaştırılır.

Kullanım:
    python3 -m unittest tests/test_ornekler.py    -> Testleri çalıştırır
    python3 tests/test_ornekler.py               -> Testleri çalıştırır
    python3 tests/test_ornekler.py --guncelle    -> Beklenen çıktıları (.beklenen ve tests/ornek_ciktilari/) yeniden üretir
"""

import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

PETEK_DIZINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORNEKLER_DIZINI = os.path.join(PETEK_DIZINI, "ornekler")

if "petek" not in sys.modules:
    import importlib.util
    _init = os.path.join(PETEK_DIZINI, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[PETEK_DIZINI])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

# .beklenen ile birebir karşılaştırılamayan örnekler (deterministik değil ya da yan etkili) ve nedenleri.
# Bunları TestDegiskenCiktiliOrnekler, DEGISKEN_ORNEKLER'deki düzenle sınar.
ATLANANLAR = {
    "07_sayi_tahmin.bal": "Klavye girdisi (oku) ve rastgele sayı (rastgele) içerir, etkileşimli ve deterministik değil.",
    "10_ari_cizim_petek.bal": "SVG dosyası yazar ve ortama göre değişen mutlak dosya yolu basar.",
    "11_kalip_ve_arilar.bal": "Eşzamanlı iş parçacıkları (arı) kullanır, çıktı sırası iş parçacığı zamanlamasına bağlıdır.",
    "12_standart_kutuphane.bal": "Çalışma anı zaman damgası (zaman) içerir ve dosya sistemi yan etkisi bulunur.",
}


def ansi_temizle(metin: str) -> str:
    """ANSI renk ve kontrol kodlarını temizler."""
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", metin)


def cikti_duzenle(metin: str) -> str:
    """ANSI kodlarını temizler ve satır sonu boşluklarını kırpar."""
    temiz = ansi_temizle(metin)
    satirlar = [satir.rstrip() for satir in temiz.splitlines()]
    if not satirlar:
        return ""
    return "\n".join(satirlar) + "\n"


def ornek_calistir(dosya_adi: str, zaman_asimi: int = 30) -> subprocess.CompletedProcess:
    """Belirtilen örnek dosyasını sys.executable ana.py ile çalıştırır."""
    dosya_yolu = os.path.join("ornekler", dosya_adi)
    komut = [sys.executable, "ana.py", dosya_yolu]
    return subprocess.run(
        komut,
        cwd=PETEK_DIZINI,
        capture_output=True,
        text=True,
        timeout=zaman_asimi,
        encoding="utf-8",
    )


DEGISKEN_CIKTILAR_DIZINI = os.path.join(PETEK_DIZINI, "tests", "ornek_ciktilari")
# dosya: [(durum, klavye girdisi, düzenlemeler)]; beklenen çıktı tests/ornek_ciktilari/<kök>.<durum>.beklenen
DEGISKEN_ORNEKLER = {
    "07_sayi_tahmin.bal": [
        ("bos_girdi", "\n", ()),
        # 101 her zaman 'küçük', 0 her zaman 'büyük' yanıtını alır; 1..100 gizli sayıyı mutlaka bulur. Böylece üç
        # dal da her koşuda çalışır; sayılar ve art arda yinelenen satırlar sabitlenir.
        ("tahminler", "101\n0\n" + "".join(f"{i}\n" for i in range(1, 101)), ("sayilar", "tekrar")),
    ],
    "10_ari_cizim_petek.bal": [("cikti", "", ("klasor",))],
    "11_kalip_ve_arilar.bal": [("cikti", "", ("ari_sirasi",))],
    "12_standart_kutuphane.bal": [("cikti", "", ("zaman",))],
}
# Örneğin çalışma klasöründe bıraktığı dosyalar; içerikleri tests/ornek_ciktilari/<kök>.<dosya adı> ile aynı olmalı.
# Örnek bunların dışında dosya bırakmamalı (12 günlük dosyasını siler).
DEGISKEN_ORNEK_DOSYALARI = {"10_ari_cizim_petek.bal": ["ornekler/altin_petek.svg"]}


def degisken_ornek_calistir(dosya, girdi, klasor, kip=()):
    """Örneği geçici klasörde (çalışma klasörü; çizim örneği ornekler/ altına yazar) klavye girdisiyle çalıştırır."""
    os.makedirs(os.path.join(klasor, "ornekler"), exist_ok=True)
    return subprocess.run(
        [sys.executable, os.path.join(PETEK_DIZINI, "ana.py"), *kip, os.path.join(ORNEKLER_DIZINI, dosya)],
        cwd=klasor,
        input=girdi,
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
    )


def ari_sirasini_duzenle(satirlar):
    """Aynı simgeyle başlayan art arda satırları (iki arının '🐝 … uçtu' ya da '📦 …' satırları) sıralar: aynı anda
    çalışan arıların sırası iş parçacığı zamanlamasına bağlıdır, yüklü bir makinede değişebilir."""
    return [s for _ilk, grup in itertools.groupby(satirlar, key=lambda s: s[:1]) for s in sorted(grup)]


def degisken_cikti_duzenle(metin, duzenlemeler, klasor):
    """Çıktının değişen kısımlarını sabit biçime getirir: geçici klasörün yolu, saat, sayılar, art arda yinelenen
    satırlar ve aynı anda çalışan arıların satır sırası."""
    metin = cikti_duzenle(metin)
    if "klasor" in duzenlemeler:
        for yol in sorted({klasor, os.path.realpath(klasor)}, key=len, reverse=True):
            metin = metin.replace(yol, "<klasör>")
    if "zaman" in duzenlemeler:
        metin = re.sub(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "<zaman>", metin)
    if "sayilar" in duzenlemeler:
        metin = re.sub(r"\d+", "<sayı>", metin)
    satirlar = metin.splitlines()
    if "tekrar" in duzenlemeler:
        satirlar = [s for i, s in enumerate(satirlar) if i == 0 or s != satirlar[i - 1]]
    if "ari_sirasi" in duzenlemeler:
        satirlar = ari_sirasini_duzenle(satirlar)
    return "\n".join(satirlar) + "\n" if satirlar else ""


def klasordeki_dosyalar(klasor):
    return sorted(os.path.relpath(os.path.join(kok, ad), klasor).replace(os.sep, "/")
                  for kok, _klasorler, adlar in os.walk(klasor) for ad in adlar)


def degisken_ciktilari_guncelle():
    """ATLANANLAR'daki örneklerin düzenlenmiş çıktılarını ve ürettikleri dosyaları tests/ornek_ciktilari/'na yazar."""
    os.makedirs(DEGISKEN_CIKTILAR_DIZINI, exist_ok=True)
    for dosya, durumlar in DEGISKEN_ORNEKLER.items():
        kok = os.path.splitext(dosya)[0]
        for durum, girdi, duzenlemeler in durumlar:
            with tempfile.TemporaryDirectory() as klasor:
                sonuc = degisken_ornek_calistir(dosya, girdi, klasor)
                if sonuc.returncode != 0:
                    print(f"  [HATA]        {dosya} ({durum}) sıfır olmayan kodla bitti ({sonuc.returncode}):")
                    print(sonuc.stderr)
                    continue
                ad = f"{kok}.{durum}.beklenen"
                with open(os.path.join(DEGISKEN_CIKTILAR_DIZINI, ad), "w", encoding="utf-8") as f:
                    f.write(degisken_cikti_duzenle(sonuc.stdout, duzenlemeler, klasor))
                print(f"  [GÜNCELLENDİ] tests/ornek_ciktilari/{ad}")
                for yol in DEGISKEN_ORNEK_DOSYALARI.get(dosya, []):
                    hedef = f"{kok}.{os.path.basename(yol)}"
                    shutil.copyfile(os.path.join(klasor, yol), os.path.join(DEGISKEN_CIKTILAR_DIZINI, hedef))
                    print(f"  [GÜNCELLENDİ] tests/ornek_ciktilari/{hedef}")


def beklenenleri_guncelle():
    """Atlananlar dışındaki tüm örneklerin beklenen çıktılarını (.beklenen) yeniden üretir."""
    if not os.path.exists(ORNEKLER_DIZINI):
        print(f"Hata: Örnekler dizini bulunamadı: {ORNEKLER_DIZINI}")
        sys.exit(1)

    bal_dosyalari = sorted(
        f for f in os.listdir(ORNEKLER_DIZINI) if f.endswith(".bal")
    )
    guncellenen_sayisi = 0
    atlanan_sayisi = 0

    print("🐝 Petek Örnek Çıktıları Güncelleniyor...\n")
    for dosya in bal_dosyalari:
        if dosya in ATLANANLAR:
            atlanan_sayisi += 1
            print(f"  [ATLANDI]     {dosya} ({ATLANANLAR[dosya]})")
            continue

        try:
            sonuc = ornek_calistir(dosya)
            if sonuc.returncode != 0:
                print(f"  [HATA]        {dosya} sıfır olmayan kodla bitti ({sonuc.returncode}):")
                print(sonuc.stderr)
                continue

            temiz_cikti = cikti_duzenle(sonuc.stdout)
            beklenen_adi = os.path.splitext(dosya)[0] + ".beklenen"
            beklenen_yolu = os.path.join(ORNEKLER_DIZINI, beklenen_adi)

            with open(beklenen_yolu, "w", encoding="utf-8") as f:
                f.write(temiz_cikti)

            guncellenen_sayisi += 1
            print(f"  [GÜNCELLENDİ] {beklenen_adi}")

        except Exception as e:
            print(f"  [HATA]        {dosya} çalıştırılırken hata: {e}")

    print(f"\nİşlem tamamlandı: {guncellenen_sayisi} dosya güncellendi, {atlanan_sayisi} örnek atlandı.")
    print("\n🐝 Değişken çıktılı örnekler (tests/ornek_ciktilari/) güncelleniyor...\n")
    degisken_ciktilari_guncelle()


class TestOrnekCiktilari(unittest.TestCase):
    """ornekler/ altındaki .bal dosyalarının çıktılarını test eder."""

    def test_ornek_ciktilari(self):
        self.assertTrue(os.path.exists(ORNEKLER_DIZINI), f"Örnekler dizini bulunamadı: {ORNEKLER_DIZINI}")
        bal_dosyalari = sorted(
            f for f in os.listdir(ORNEKLER_DIZINI) if f.endswith(".bal")
        )
        self.assertTrue(len(bal_dosyalari) > 0, "ornekler/ dizininde .bal dosyası bulunamadı.")

        for dosya in bal_dosyalari:
            with self.subTest(ornek=dosya):
                if dosya in ATLANANLAR:
                    continue  # TestDegiskenCiktiliOrnekler sınar

                beklenen_adi = os.path.splitext(dosya)[0] + ".beklenen"
                beklenen_yolu = os.path.join(ORNEKLER_DIZINI, beklenen_adi)

                if not os.path.exists(beklenen_yolu):
                    self.fail(
                        f"'{dosya}' için beklenen çıktı dosyası ({beklenen_adi}) bulunamadı. "
                        f"Lütfen yeni örnek için .beklenen üretin: python3 tests/test_ornekler.py --guncelle"
                    )

                with open(beklenen_yolu, "r", encoding="utf-8") as f:
                    beklenen_cikti = cikti_duzenle(f.read())

                try:
                    sonuc = ornek_calistir(dosya, zaman_asimi=30)
                except subprocess.TimeoutExpired:
                    self.fail(f"'{dosya}' 30 saniye içinde tamamlanamadı (zaman aşımı).")
                except Exception as e:
                    self.fail(f"'{dosya}' çalıştırılırken sistem hatası oluştu: {e}")

                self.assertEqual(
                    sonuc.returncode,
                    0,
                    f"'{dosya}' programı sıfır olmayan çıkış kodu ({sonuc.returncode}) verdi.\nHata çıktısı:\n{sonuc.stderr}",
                )

                elde_edilen_cikti = cikti_duzenle(sonuc.stdout)

                if elde_edilen_cikti != beklenen_cikti:
                    gercek_satirlar = elde_edilen_cikti.splitlines()
                    beklenen_satirlar = beklenen_cikti.splitlines()
                    maks_satir = max(len(gercek_satirlar), len(beklenen_satirlar))
                    fark_bilgisi = ""

                    for no in range(maks_satir):
                        g = gercek_satirlar[no] if no < len(gercek_satirlar) else "<SATIR YOK / Çıkış erken bitti>"
                        b = beklenen_satirlar[no] if no < len(beklenen_satirlar) else "<SATIR YOK / Beklenen erken bitti>"
                        if g != b:
                            fark_bilgisi = (
                                f"\nÖrnek: {dosya}\n"
                                f"İlk farklı satır (satır {no + 1}):\n"
                                f"  Alınan  : {g!r}\n"
                                f"  Beklenen: {b!r}"
                            )
                            break

                    self.fail(
                        f"'{dosya}' çıktısı beklenen çıktı ile uyuşmuyor!{fark_bilgisi}"
                    )



class TestDegiskenCiktiliOrnekler(unittest.TestCase):
    """ATLANANLAR'daki örnekler: belirlenmiş girdiyle, geçici klasörde, yorumlayıcıda ve --hızlı'da; çıktının değişen
    kısımları sabitlenir, örneğin ürettiği dosyalar da karşılaştırılır."""

    def test_her_atlanan_ornek_sinaniyor(self):
        self.assertEqual(set(ATLANANLAR), set(DEGISKEN_ORNEKLER))
        for dosya in DEGISKEN_ORNEKLER:
            self.assertTrue(os.path.isfile(os.path.join(ORNEKLER_DIZINI, dosya)), dosya)

    def test_degisken_ciktili_ornekler(self):
        guncelle = "Bilerek değiştirdiysen yeniden üret: python3 tests/test_ornekler.py --guncelle"
        for dosya, durumlar in DEGISKEN_ORNEKLER.items():
            kok = os.path.splitext(dosya)[0]
            uretilenler = DEGISKEN_ORNEK_DOSYALARI.get(dosya, [])
            for durum, girdi, duzenlemeler in durumlar:
                with open(os.path.join(DEGISKEN_CIKTILAR_DIZINI, f"{kok}.{durum}.beklenen"), encoding="utf-8") as f:
                    beklenen = f.read()
                for kip in ((), ("--hızlı",)):
                    with self.subTest(ornek=dosya, durum=durum, kip=" ".join(kip) or "yorumlayıcı"), \
                            tempfile.TemporaryDirectory() as klasor:
                        sonuc = degisken_ornek_calistir(dosya, girdi, klasor, kip)
                        self.assertEqual(sonuc.returncode, 0, sonuc.stderr)
                        self.assertEqual(degisken_cikti_duzenle(sonuc.stdout, duzenlemeler, klasor), beklenen,
                                         f"'{dosya}' ({durum}) çıktısı beklenenden farklı. {guncelle}")
                        self.assertEqual(klasordeki_dosyalar(klasor), sorted(uretilenler))
                        for yol in uretilenler:
                            with open(os.path.join(klasor, yol), encoding="utf-8") as f:
                                uretilen = f.read()
                            if yol.endswith(".svg"):
                                self.assertEqual(ET.fromstring(uretilen).tag, "{http://www.w3.org/2000/svg}svg")
                            hedef = os.path.join(DEGISKEN_CIKTILAR_DIZINI, f"{kok}.{os.path.basename(yol)}")
                            with open(hedef, encoding="utf-8") as f:
                                self.assertEqual(uretilen, f.read(), f"'{yol}' beklenenden farklı. {guncelle}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--guncelle":
        beklenenleri_guncelle()
    else:
        unittest.main()
