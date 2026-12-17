#!/usr/bin/env python3
"""
Petek Programlama Dili - Örnek Programların Çıktı Testleri

ornekler/ dizini altındaki .bal dosyalarını çalıştırıp çıktılarını
ornekler/*.beklenen dosyaları ile karşılaştırarak doğrular.
Deterministik olmayan veya yan etkili örnekler ATLANANLAR sözlüğünde listelenir.

Kullanım:
    python3 -m unittest tests/test_ornekler.py    -> Testleri çalıştırır
    python3 tests/test_ornekler.py               -> Testleri çalıştırır
    python3 tests/test_ornekler.py --guncelle    -> Beklenen çıktıları (.beklenen) yeniden üretir
"""

import os
import re
import subprocess
import sys
import unittest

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

# Deterministik olmayan veya yan etkili örnekler ve atlanma nedenleri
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
                    self.skipTest(f"Atlandı: {ATLANANLAR[dosya]}")
                    continue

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


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--guncelle":
        beklenenleri_guncelle()
    else:
        unittest.main()
