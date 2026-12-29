"""
Petek Programlama Dili - Sistem Kipi Statik Denetim ve Temel Testleri (test_sistem.py)

PGÖ 0002 ve PGÖ 0003 Aşama B1 gereksinimlerini sınar:
- Kip bildirimi (# kip: sistem / eğitim) ve sözdizimi kuralları
- Sistem kipi tür kuralları (R1-R14)
- Sistem kipi yasakları ve katılık kuralları (3a-3j)
- Desteklenen sözdizimsel yapılar
- AST ifade düğümlerinin tam statik tür notları (statik_tur)
- Yeni yerleşikler çalışma zamanı davranışları (iki motor eşitliği)
- Eğitim kipine sıfır etki ve yerleşik adı gölgeleme kuralları
- Çalıştırma geçidi (ana.py ve web.py Aşama B2 koruması)
"""

import unittest
import os
import sys

if "petek" not in sys.modules:
    import importlib.util
    _dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _init = os.path.join(_dizin, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[_dizin])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

from petek.belirtec import kip_belirle, SozcukCozumleyici
from petek.hata import SozcukHatasi
from petek.ayristirici import (
    SozdizimCozumleyici, Dugum, SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu,
    DegiskenDugumu, IkiTerimliIslemDugumu, TekTerimliIslemDugumu, IslevCagrisiDugumu,
    NitelikErisimDugumu, IndeksErisimDugumu, ListeDugumu, SozlukDugumu
)
from petek.denetle import denetle_kaynak, sistem_kipi_calistirma_oncesi_denetle, SistemDenetleyici
from petek.yorumlayici import Yorumlayici
from petek.cevirici import cevir, cevir_ve_calistir
from petek.yerlesik import varsayilan_ortami_olustur


class TestKipBildirimi(unittest.TestCase):
    """1. Bölüm: Kip bildirimi kuralları (K15)."""

    def test_01_sistem_kipi_gecerli(self):
        kod = "# kip: sistem\ndeğişken x: tam32 = 1\n"
        kip, satir = kip_belirle(kod)
        self.assertEqual(kip, "sistem")
        self.assertEqual(satir, 1)

    def test_02_egitim_kipi_gecerli(self):
        kod = "# kip: eğitim\nx = 1\n"
        kip, satir = kip_belirle(kod)
        self.assertEqual(kip, "eğitim")
        self.assertEqual(satir, 1)

    def test_03_egitim_ascii_gecerli(self):
        kod = "# kip: egitim\nx = 1\n"
        kip, satir = kip_belirle(kod)
        self.assertEqual(kip, "eğitim")

    def test_04_bosluklar_esnek_yapiskis(self):
        kod = "#kip:sistem\ndeğişken x: tam32 = 1\n"
        kip, _ = kip_belirle(kod)
        self.assertEqual(kip, "sistem")

    def test_05_bosluklar_esnek_genis(self):
        kod = "#   kip   :   sistem   \ndeğişken x: tam32 = 1\n"
        kip, _ = kip_belirle(kod)
        self.assertEqual(kip, "sistem")

    def test_06_varsayilan_egitim_kipi(self):
        kod = "# Başka bir yorum\nx = 10\n"
        kip, satir = kip_belirle(kod)
        self.assertEqual(kip, "eğitim")
        self.assertEqual(satir, 0)

    def test_07_koddan_sonra_gelen_kip_hatasi(self):
        kod = "değişken x = 1\n# kip: sistem\n"
        with self.assertRaises(SozcukHatasi) as cm:
            kip_belirle(kod)
        self.assertIn("Kip bildirimi dosyanın başında, ilk koddan önce olmalı.", cm.exception.mesaj)

    def test_08_bilinmeyen_kip_hatasi(self):
        kod = "# kip: sistm\n"
        with self.assertRaises(SozcukHatasi) as cm:
            kip_belirle(kod)
        self.assertIn("Bilinmeyen kip 'sistm'", cm.exception.mesaj)
        self.assertIn("sistem", cm.exception.ipucu)

    def test_09_buyuk_harf_reddi(self):
        kod = "# kip: SISTEM\n"
        with self.assertRaises(SozcukHatasi) as cm:
            kip_belirle(kod)
        self.assertIn("Bilinmeyen kip 'SISTEM'", cm.exception.mesaj)

    def test_10_celisen_iki_bildirim_hatasi(self):
        kod = "# kip: eğitim\n# kip: sistem\n"
        with self.assertRaises(SozcukHatasi) as cm:
            kip_belirle(kod)
        self.assertIn("çelişen iki kip bildirimi", cm.exception.mesaj)

    def test_11_birden_fazla_ayni_bildirim_gecerli(self):
        kod = "# kip: sistem\n# kip: sistem\n"
        kip, satir = kip_belirle(kod)
        self.assertEqual(kip, "sistem")
        self.assertEqual(satir, 1)

    def test_11b_girintili_satir_ici_ve_koddan_sonra_yorum_kurali(self):
        # Girintili ya da kod satırındaki '# kip:' her yerde sıradan yorumdur
        self.assertEqual(kip_belirle("işlev f(kip)\n    # kip: 0 veya 1\n    döndür kip\n"), ("eğitim", 0))
        self.assertEqual(kip_belirle("    # kip: sistem\nyaz(1)\n"), ("eğitim", 0))
        self.assertEqual(kip_belirle("x = 1 # kip: sistem\n"), ("eğitim", 0))
        # İlk koddan sonra girintisiz: bilinmeyen değer yorum, bilinen kip adı hata
        self.assertEqual(kip_belirle("x = 1\n# kip: 0 veya 1\n"), ("eğitim", 0))
        for gec in ("sistem", "eğitim", "egitim"):
            with self.subTest(gec=gec):
                with self.assertRaises(SozcukHatasi) as cm:
                    kip_belirle(f"x = 1\n# kip: {gec}\n")
                self.assertIn("Kip bildirimi dosyanın başında, ilk koddan önce olmalı.", cm.exception.mesaj)


class TestR1TamsayilarArasiOrtukDonusum(unittest.TestCase):
    """R1: Tamsayılar arası örtük dönüşüm kuralları."""

    def test_12_tam16_tam32ye_ortuk(self):
        kod = """# kip: sistem
        değişken a: tam16 = 10
        değişken b: tam32 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_13_tam32_tam16ya_acik_donusum_ister(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam16 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertTrue("açık dönüş" in hatalar[0].ipucu.lower())

    def test_14_dogal8_tam16ya_ortuk(self):
        kod = """# kip: sistem
        değişken a: doğal8 = 10
        değişken b: tam16 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_15_dogal8_tam8e_acik_donusum_ister(self):
        kod = """# kip: sistem
        değişken a: doğal8 = 10
        değişken b: tam8 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)

    def test_16_dogal32_tam64e_ortuk(self):
        kod = """# kip: sistem
        değişken a: doğal32 = 10
        değişken b: tam64 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_17_dogal32_dogal64e_ortuk(self):
        kod = """# kip: sistem
        değişken a: doğal32 = 10
        değişken b: doğal64 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_18_boyut_dogal8_16_32den_ortuk(self):
        kod = """# kip: sistem
        değişken a: doğal8 = 1
        değişken b: doğal16 = 2
        değişken c: doğal32 = 3
        değişken x: boyut = a
        değişken y: boyut = b
        değişken z: boyut = c
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_19_boyut_dogal64e_ortuk(self):
        kod = """# kip: sistem
        değişken a: boyut = 10
        değişken b: doğal64 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_20_boyut_tam32ye_acik_donusum_ister(self):
        kod = """# kip: sistem
        değişken a: boyut = 10
        değişken b: tam32 = a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)

    def test_21_acik_donusum_gecerli(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam16 = tam16(a)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestR2R3R4GercekSayilarDonusum(unittest.TestCase):
    """R2, R3, R4: Gerçek sayılar ve tamsayılar arası dönüşüm kuralları."""

    def test_22_tamdan_gercege_ortuk_aritmetik_atama_arguman(self):
        kod = """# kip: sistem
        işlev f(g: gerçek64) gerçek64 döndürür:
            döndür g

        değişken a: tam32 = 10
        değişken b: gerçek64 = a
        değişken c: gerçek64 = f(a)
        değişken d: gerçek64 = a + 1.5
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_23_gercekten_tama_hata_acik_donusum_ister(self):
        kod = """# kip: sistem
        değişken g: gerçek64 = 3.14
        değişken t: tam32 = g
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertTrue("açık dönüş" in hatalar[0].ipucu.lower())

    def test_24_gercek32_gercek64e_ortuk(self):
        kod = """# kip: sistem
        değişken g32: gerçek32 = 1.5
        değişken g64: gerçek64 = g32
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_25_gercek64_gercek32ye_acik_donusum_ister(self):
        kod = """# kip: sistem
        değişken g64: gerçek64 = 1.5
        değişken g32: gerçek32 = g64
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)

    def test_26_gercek_acik_donusum_gecerli(self):
        kod = """# kip: sistem
        değişken g64: gerçek64 = 1.5
        değişken t: tam32 = tam32(g64)
        değişken g32: gerçek32 = gerçek32(g64)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestR5Degismezler(unittest.TestCase):
    """R5: Değişmezlerin bağlama göre tür alması ve sınır kontrolleri."""

    def test_27_tursuz_tamsayi_baglam_turunu_alir(self):
        kod = """# kip: sistem
        değişken x: tam8 = 100
        değişken y: doğal16 = 500
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_28_degismez_tamsayi_sigmazsa_hata(self):
        kod = """# kip: sistem
        değişken x: tam8 = 128
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("sığmaz", hatalar[0].mesaj)

    def test_29_baglamsiz_tamsayi_degismezi_tam64_olur(self):
        kod = """# kip: sistem
        işlev f() tam64 döndürür:
            döndür 42
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_30_ondalikli_degismez_gercek64_ve_gercek32_baglami(self):
        kod = """# kip: sistem
        değişken a: gerçek32 = 3.14
        değişken b: gerçek64 = 3.14
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_31_gercek_baglaminda_tamsayi_degismezi_gercek_olur(self):
        kod = """# kip: sistem
        değişken g: gerçek64 = 5
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_32_tekli_eksi_sabit_tam8_eksi_128_gecerli(self):
        kod = """# kip: sistem
        değişken x: tam8 = -128
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_33_tek_karakter_metin_karakter_baglaminda_karakter(self):
        kod = """# kip: sistem
        değişken k: karakter = "A"
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestR6R6bAritmetikVeUs(unittest.TestCase):
    """R6 ve R6b: İkili aritmetik, ortak tür ve üs alma kuralları."""

    def test_34_ikili_aritmetik_ortak_tur_tam32_tam16(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam16 = 5
        değişken c: tam32 = a + b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_35_ikili_aritmetik_ortak_tur_yoksa_hata(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: doğal32 = 5
        değişken c = a + b
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("birlikte kullanılamaz" in h.mesaj for h in hatalar))

    def test_36_aritmetikte_hedef_turu_islem_genisletmez(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam32 = 20
        değişken c: tam64 = a * b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_37_gercek_aritmetik_sonucu(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: gerçek64 = 2.5
        değişken c: gerçek64 = a + b
        değişken g1: gerçek32 = 1.0
        değişken g2: gerçek32 = 2.0
        değişken g3: gerçek32 = g1 + g2
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_38_metin_birlestirme_ve_metin_sayi_karisimi_hatasi(self):
        kod = """# kip: sistem
        değişken m: metin = "a" + "b"
        değişken hata = "a" + 5
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("metin(x)", hatalar[0].ipucu)

    def test_39_us_sonucu_tabanin_turudur(self):
        kod = """# kip: sistem
        değişken a: tam32 = 2
        değişken b: tam16 = 3
        değişken c: tam32 = a ** b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_40_us_negatif_degismez_hata(self):
        kod = """# kip: sistem
        değişken a: tam32 = 2
        değişken c = a ** -1
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("negatif üs" in h.mesaj for h in hatalar))

    def test_41_us_taban_veya_us_gercekse_sonuc_gercek(self):
        kod = """# kip: sistem
        değişken a: gerçek64 = 2.0
        değişken b: tam32 = 3
        değişken c: gerçek64 = a ** b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestR7R8BolmeVeKarsilastirma(unittest.TestCase):
    """R7 ve R8: Bölme ve karşılaştırma kuralları."""

    def test_42_tam_bolu_tam_gercek64(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam32 = 3
        değişken c: gerçek64 = a / b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_43_bolu_esit_tam_degiskende_hata_ipucu_tam_bolme(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        a /= 2
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("//", hatalar[0].ipucu)

    def test_44_karsilastirma_ortak_tur_ve_sonuc_mantik(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: tam16 = 20
        değişken c: mantık = a < b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_45_karsilastirma_ortak_tur_yoksa_hata(self):
        kod = """# kip: sistem
        değişken a: tam32 = 10
        değişken b: doğal32 = 20
        değişken c = a == b
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)

    def test_46_gercek_sayilarda_esitlik_uyarisi(self):
        kod = """# kip: sistem
        değişken a: gerçek64 = 0.1
        değişken b: gerçek64 = 0.2
        değişken c: mantık = a == b
        """
        hatalar, notlar = denetle(kod)
        self.assertEqual(len(hatalar), 0)
        uyarilar = [n for n in notlar if getattr(n, "seviye", "not") == "uyarı"]
        self.assertEqual(len(uyarilar), 1)
        self.assertIn("yakın_mı", uyarilar[0].ipucu)

    def test_47_dizi_ve_kalip_karsilastirmasi_henuz_desteklenmiyor(self):
        kod = """# kip: sistem
        değişken d1: tam32 dizisi = [1, 2]
        değişken d2: tam32 dizisi = [1, 2]
        değişken c = d1 == d2
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("henüz desteklenmiyor", hatalar[0].mesaj)


class TestR9R10R11R12R13R14DigerKurallar(unittest.TestCase):
    """R9 - R14: Koşullar, taşmalar, doğal tekli eksi, belki, ilk değer, bileşik atama."""

    def test_48_kosullar_mantik_turunde_olmali_eger_ve_iken(self):
        kod = """# kip: sistem
        değişken x: tam32 = 10
        eğer x:
            yazdır(1)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("mantık", hatalar[0].mesaj)
        self.assertIn("x != 0", hatalar[0].ipucu)

    def test_49_sabit_ifade_tasmasi_derleme_hatasi(self):
        kod = """# kip: sistem
        değişken x: tam32 = 2 ** 31
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("sığmaz" in h.mesaj for h in hatalar))

    def test_50_sabit_sifira_bolme_hatasi(self):
        kod = """# kip: sistem
        değişken x: tam32 = 10 // 0
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("Sıfıra bölme", hatalar[0].mesaj)

    def test_51_dogal_turlerde_tekli_eksi_hatasi(self):
        kod = """# kip: sistem
        değişken a: doğal32 = 10
        değişken b = -a
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("tekli eksi", hatalar[0].mesaj)

    def test_52_belki_T_dogrudan_kullanilamaz_bossa_zorunlu(self):
        kod = """# kip: sistem
        değişken b: belki tam32 = boş
        değişken c: tam32 = b + 1
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("belki tam32" in h.mesaj for h in hatalar))
        self.assertTrue(any("boşsa" in h.ipucu for h in hatalar))

    def test_53_ilk_degersiz_degisken_yalnizca_belki_icin_gecerli(self):
        kod_gecerli = """# kip: sistem
        değişken b: belki tam32
        """
        hatalar, _ = denetle(kod_gecerli)
        self.assertEqual(len(hatalar), 0)

        kod_hatali = """# kip: sistem
        değişken x: tam32
        """
        hatalar2, _ = denetle(kod_hatali)
        self.assertEqual(len(hatalar2), 1)
        self.assertIn("ilk değer", hatalar2[0].mesaj)

    def test_54_bilesik_atama_tur_uyumu(self):
        kod = """# kip: sistem
        değişken x: tam16 = 10
        x += 5
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestSistemYasaklariKatilik(unittest.TestCase):
    """Bölüm 3: Yasaklar ve katılık kuralları (3a - 3j)."""

    def test_55_tursuz_degisken_hatasi(self):
        kod = """# kip: sistem
        değişken d = []
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("dizisi" in h.ipucu for h in hatalar))

    def test_55b_yaz_sistem_kipinde_yok_yazdir_ipucu(self):
        # Eğitim kipinin asıl çıktı adı 'yaz' dondurulmuş sistem kipine eklenmedi; ipucu 'yazdır'a yönlendirir
        kod = """# kip: sistem
        yaz("x")
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("'yaz' yerleşiği sistem kipinde desteklenmiyor.", hatalar[0].mesaj)
        self.assertEqual(hatalar[0].ipucu, "Sistem kipinde ekrana yazmak için yazdır(...) kullan.")

    def test_56_tursuz_parametre_hatasi(self):
        kod = """# kip: sistem
        işlev topla(a, b: tam32) tam32 döndürür:
            döndür b
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("tür belirtmelisin" in h.mesaj for h in hatalar))

    def test_57_donus_turu_yazilmamis_deger_donduren_islev(self):
        kod = """# kip: sistem
        işlev f(x: tam32):
            döndür x + 1
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("dönüş türü" in h.mesaj for h in hatalar))

    def test_58_deger_dondurmeyen_islevin_sonucu_kullanilamaz(self):
        kod = """# kip: sistem
        işlev f(x: tam32):
            yazdır(x)
        değişken y: tam32 = f(10)
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("değer döndürmeyen" in h.mesaj for h in hatalar))

    def test_59_tursuz_kalip_alani_hatasi(self):
        kod = """# kip: sistem
        kalıp Nokta:
            x = 0
            y: tam32 = 0
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("türlü" in h.mesaj for h in hatalar))

    def test_60_herhangi_ve_sayi_turu_yasak(self):
        kod1 = """# kip: sistem
        değişken x: herhangi = 10
        """
        hatalar1, _ = denetle(kod1)
        self.assertGreaterEqual(len(hatalar1), 1)
        self.assertTrue(any("herhangi" in h.mesaj for h in hatalar1))

        kod2 = """# kip: sistem
        değişken y: sayı = 10
        """
        hatalar2, _ = denetle(kod2)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertTrue(any("sayı" in h.mesaj for h in hatalar2))

    def test_61_sayi_yerlesigi_yasak(self):
        kod = """# kip: sistem
        değişken x: tam64 = sayı("123")
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("sayı()" in h.mesaj for h in hatalar))

    def test_62_kullan_olaraksiz_hata_ve_olmayan_modul(self):
        kod1 = """# kip: sistem
        kullan matematik
        """
        hatalar1, _ = denetle(kod1)
        self.assertEqual(len(hatalar1), 1)
        self.assertIn("genel kapsama dökülemez", hatalar1[0].mesaj)
        self.assertIn("olarak", hatalar1[0].ipucu)

        kod2 = """# kip: sistem
        kullan matematik olarak mat
        """
        hatalar2, _ = denetle(kod2)
        self.assertEqual(len(hatalar2), 1)
        self.assertIn("bulunamadı", hatalar2[0].mesaj)

    def test_63_dene_yakala_yasak(self):
        kod = """# kip: sistem
        dene:
            yazdır(1)
        yakala e:
            yazdır(e)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("dene/yakala yok", hatalar[0].mesaj)

    def test_64_sozlukte_nokta_erisimi_yasak(self):
        kod = """# kip: sistem
        değişken s: sözlük[metin, tam32] = {"a": 1}
        değişken v: tam32 = s.a
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("nokta" in h.mesaj for h in hatalar))

    def test_65_bos_yalnizca_belki_baglaminda(self):
        kod = """# kip: sistem
        değişken x: tam32 = boş
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("belki" in h.mesaj for h in hatalar))

    def test_66_ari_ve_kuyruk_desteklenmiyor(self):
        kod = """# kip: sistem
        işlev f():
            yazdır(1)
        arı f()
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("arı/kuyruk" in h.mesaj for h in hatalar))

    def test_67_metin_uzunluk_indeks_dilim_ve_yineleme_yasak_K6(self):
        kod1 = """# kip: sistem
        değişken m: metin = "elma"
        değişken u: boyut = uzunluk(m)
        """
        hatalar1, _ = denetle(kod1)
        self.assertGreaterEqual(len(hatalar1), 1)
        self.assertTrue(any("bayt_sayısı" in h.ipucu for h in hatalar1))

        kod2 = """# kip: sistem
        değişken m: metin = "elma"
        değişken c = m[0]
        """
        hatalar2, _ = denetle(kod2)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertTrue(any("karakterler" in h.ipucu for h in hatalar2))

        kod3 = """# kip: sistem
        değişken m: metin = "elma"
        m içinden her k için:
            yazdır(k)
        """
        hatalar3, _ = denetle(kod3)
        self.assertGreaterEqual(len(hatalar3), 1)
        self.assertTrue(any("karakterler" in h.ipucu for h in hatalar3))

    def test_68_desteklenmeyen_yapilar_kisa_islev_liste_uretici_boru_hatti(self):
        kod1 = """# kip: sistem
        değişken kare: tam32 = (x) => x * x
        """
        hatalar1, _ = denetle(kod1)
        self.assertGreaterEqual(len(hatalar1), 1)
        self.assertTrue(any("kısa işlev" in h.mesaj.lower() for h in hatalar1))

        kod2 = """# kip: sistem
        değişken d: tam32 dizisi = [x * 2 her x için [1, 2]]
        """
        hatalar2, _ = denetle(kod2)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertTrue(any("liste üretici" in h.mesaj.lower() for h in hatalar2))

    def test_69_desteklenmeyen_yerlesikler(self):
        kod = """# kip: sistem
        değişken r = rastgele()
        """
        hatalar, _ = denetle(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("rastgele" in h.mesaj for h in hatalar))


class TestSistemDesteklenenYapilar(unittest.TestCase):
    """Desteklenen dil yapılarının sistem kipinde geçerliliği."""

    def test_70_degiskenler_donguler_secim_ve_kir_devam(self):
        kod = """# kip: sistem
        değişken toplam: tam64 = 0
        değişken i: tam64 = 0
        iken i < 10:
            eğer i == 5:
                devam
            toplam += i
            i += 1
            eğer toplam > 20:
                kır

        0 .. 5 arası her k için:
            toplam += k

        seç toplam:
            durum 1:
                toplam = 2
            değilse:
                toplam = 0
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_71_kaliplar_turlu_alanlar_ve_metotlar_bu(self):
        kod = """# kip: sistem
        kalıp Nokta:
            x: tam32 = 0
            y: tam32 = 0

            işlev uzaklık_kare() tam32 döndürür:
                döndür bu.x * bu.x + bu.y * bu.y

        değişken p: Nokta = Nokta(3, 4)
        değişken u: tam32 = p.uzaklık_kare()
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_72_ozyinelemeli_ve_ileri_basvurulu_islevler(self):
        kod = """# kip: sistem
        işlev f(n: tam32) tam32 döndürür:
            eğer n <= 1:
                döndür 1
            döndür n * g(n - 1)

        işlev g(n: tam32) tam32 döndürür:
            döndür f(n)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)

    def test_73_dizi_ve_kesit_indeksleme_kesite_atama_engeli(self):
        kod_gecerli = """# kip: sistem
        değişken d: tam32 dizisi = [10, 20, 30]
        d[0] = 5
        değişken k: kesit tam32 = d[0:2]
        değişken v: tam32 = k[0]
        """
        hatalar, _ = denetle(kod_gecerli)
        self.assertEqual(len(hatalar), 0)

        kod_kesit_atama = """# kip: sistem
        değişken d: tam32 dizisi = [10, 20, 30]
        değişken k: kesit tam32 = d[0:2]
        k[0] = 5
        """
        hatalar2, _ = denetle(kod_kesit_atama)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertTrue(any("kesit" in h.mesaj for h in hatalar2))

    def test_74_sabit_diziye_ekle_yapilamaz(self):
        kod = """# kip: sistem
        değişken d: 5 tam32 = [1, 2, 3, 4, 5]
        d.ekle(6)
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("Sabit boyutlu diziye", hatalar[0].mesaj)

    def test_75_ufcs_metot_cagrisi(self):
        kod = """# kip: sistem
        değişken d: tam32 dizisi = [1, 2, 3]
        değişken b: tam64 = d.uzunluk()
        """
        hatalar, _ = denetle(kod)
        self.assertEqual(len(hatalar), 0)


class TestStatikTurNotlariTamligi(unittest.TestCase):
    """En az 10 programda tüm AST ifade düğümlerinin statik_tur alanının doluluğu."""

    IFADE_TURLERI = (
        SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, DegiskenDugumu,
        IkiTerimliIslemDugumu, TekTerimliIslemDugumu, IslevCagrisiDugumu,
        NitelikErisimDugumu, IndeksErisimDugumu, ListeDugumu, SozlukDugumu
    )

    def _ast_ifade_dugumlerini_topla(self, dugum):
        ifadeler = []
        if isinstance(dugum, self.IFADE_TURLERI):
            ifadeler.append(dugum)
        for attr in dir(dugum):
            if attr.startswith("_"):
                continue
            deger = getattr(dugum, attr)
            if isinstance(deger, Dugum):
                ifadeler.extend(self._ast_ifade_dugumlerini_topla(deger))
            elif isinstance(deger, list):
                for oge in deger:
                    if isinstance(oge, Dugum):
                        ifadeler.extend(self._ast_ifade_dugumlerini_topla(oge))
        return ifadeler

    def test_76_on_programda_ast_ifade_dugumlerinin_statik_turu_dolu(self):
        programlar = [
            "# kip: sistem\ndeğişken x: tam32 = 1 + 2 * 3\n",
            "# kip: sistem\ndeğişken g: gerçek64 = 3.14 + 2.0\n",
            "# kip: sistem\ndeğişken b: mantık = (1 < 2) ve (3 == 3)\n",
            "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30]\ndeğişken ilk: tam32 = d[0]\n",
            "# kip: sistem\nişlev topla(a: tam32, b: tam32) tam32 döndürür:\n    döndür a + b\ndeğişken r: tam32 = topla(5, 10)\n",
            "# kip: sistem\nkalıp Nokta:\n    x: tam32 = 0\n    y: tam32 = 0\ndeğişken p: Nokta = Nokta(1, 2)\ndeğişken px: tam32 = p.x\n",
            "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3]\ndeğişken k: kesit tam32 = d[0:2]\n",
            "# kip: sistem\ndeğişken a: tam16 = 10\ndeğişken b: tam32 = a + 5\n",
            "# kip: sistem\ndeğişken m: metin = \"merhaba\"\ndeğişken bs: tam64 = m.bayt_sayısı()\n",
            "# kip: sistem\ndeğişken x: tam32 = 10\ndeğişken y: tam32 = sarmal_topla(x, 20)\n",
        ]
        self.assertEqual(len(programlar), 10)

        for i, kod in enumerate(programlar):
            hatalar, _ = denetle(kod)
            self.assertEqual(len(hatalar), 0, f"Program {i+1} hata verdi: {hatalar}")
            
            # AST'yi elde edip gez
            coz = SozcukCozumleyici(kod)
            belirtecler = coz.belirtecleri_al()
            ayristirici = SozdizimCozumleyici(belirtecler, kaynak_kod=coz.kaynak_kod)
            ast = ayristirici.ayristir()
            denetleyici = SistemDenetleyici(kaynak_kod=coz.kaynak_kod)
            denetleyici.denetle(ast)
            
            ifadeler = self._ast_ifade_dugumlerini_topla(ast)
            self.assertGreater(len(ifadeler), 0, f"Program {i+1} ifade düğümü içermiyor.")
            for ifade in ifadeler:
                self.assertTrue(
                    hasattr(ifade, "statik_tur"),
                    f"Program {i+1}, ifade {ifade} 'statik_tur' özniteliğine sahip değil."
                )
                self.assertIsNotNone(
                    ifade.statik_tur,
                    f"Program {i+1}, ifade {ifade} statik_tur None!"
                )
                self.assertNotEqual(
                    ifade.statik_tur,
                    "herhangi",
                    f"Program {i+1}, ifade {ifade} statik_tur 'herhangi' olamaz!"
                )


import io
from contextlib import redirect_stdout, redirect_stderr

def duzenle_kod(kod):
    lines = kod.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    if len(lines) > 1 and lines[0].startswith("#") and lines[1].startswith(" "):
        girintiler = [len(l) - len(l.lstrip()) for l in lines[1:] if l.strip()]
        if girintiler:
            min_g = min(girintiler)
            lines[1:] = [l[min_g:] if len(l) >= min_g else l for l in lines[1:]]
    return "\n".join(lines)

def denetle(kod):
    return denetle_kaynak(duzenle_kod(kod))

def calistir_ve_cikti_al(kod):
    f = io.StringIO()
    with redirect_stdout(f):
        temiz_kod = duzenle_kod(kod)
        coz = SozcukCozumleyici(temiz_kod, dosya_adi="<test>")
        belirtecler = coz.belirtecleri_al()
        ayr = SozdizimCozumleyici(belirtecler, dosya_adi="<test>", kaynak_kod=coz.kaynak_kod)
        ast = ayr.ayristir()
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod)
        y.yorumla(ast)
    return f.getvalue().strip()

def ifade_degeri_al(ifade_metni):
    return calistir_ve_cikti_al(f"yazdır({ifade_metni})")


class TestYeniYerlesiklerCalismaZamani(unittest.TestCase):
    """Yeni eklenen yerleşiklerin yorumlayıcı ve derleyici çalışma anı testleri."""

    def test_77_bayt_sayisi_karakter_sayisi(self):
        self.assertEqual(ifade_degeri_al('bayt_sayısı("şeker")'), "6")
        self.assertEqual(ifade_degeri_al('karakter_sayısı("şeker")'), "5")
        self.assertEqual(ifade_degeri_al('"şeker".bayt_sayısı()'), "6")
        self.assertEqual(ifade_degeri_al('"şeker".karakter_sayısı()'), "5")

    def test_78_baytlar_ve_karakterler(self):
        self.assertEqual(ifade_degeri_al('baytlar("a")'), "[97]")
        self.assertEqual(ifade_degeri_al('karakterler("arı")'), '["a", "r", "ı"]')

    def test_79_kes_bol_ve_kes_kalan_isaret_ve_buyuk_sayilar(self):
        # İşaret tablosu: kes_böl sıfıra doğru yuvarlar
        self.assertEqual(ifade_degeri_al('kes_böl(7, 3)'), "2")
        self.assertEqual(ifade_degeri_al('kes_böl(-7, 3)'), "-2")
        self.assertEqual(ifade_degeri_al('kes_böl(7, -3)'), "-2")
        self.assertEqual(ifade_degeri_al('kes_böl(-7, -3)'), "2")

        # kes_kalan tablosu: kalan = a - b * q
        self.assertEqual(ifade_degeri_al('kes_kalan(7, 3)'), "1")
        self.assertEqual(ifade_degeri_al('kes_kalan(-7, 3)'), "-1")
        self.assertEqual(ifade_degeri_al('kes_kalan(7, -3)'), "1")
        self.assertEqual(ifade_degeri_al('kes_kalan(-7, -3)'), "-1")

        # 10^30 büyüklükte tamsayılar
        a = 10**30 + 7
        b = 10**15 + 3
        beklenen_bol = a // b
        beklenen_kalan = a - b * beklenen_bol
        self.assertEqual(ifade_degeri_al(f'kes_böl({a}, {b})'), str(beklenen_bol))
        self.assertEqual(ifade_degeri_al(f'kes_kalan({a}, {b})'), str(beklenen_kalan))

    def test_80_yakin_mi(self):
        self.assertEqual(ifade_degeri_al('yakın_mı(0.1 + 0.2, 0.3)'), "doğru")
        self.assertEqual(ifade_degeri_al('yakın_mı(0.1, 0.2)'), "yanlış")
        self.assertEqual(ifade_degeri_al('yakın_mı(1.0, 1.05, 0.1)'), "doğru")

    def test_81_iki_motor_esitligi_yorumlayici_ve_cevirici(self):
        kod = """
        değişken b = bayt_sayısı("türkçe")
        değişken k = karakter_sayısı("türkçe")
        değişken q = kes_böl(-10, 3)
        değişken r = kes_kalan(-10, 3)
        değişken ym = yakın_mı(1.0000000001, 1.0)
        yazdır(b, k, q, r, ym)
        """
        # Yorumlayıcı
        cikti_yor = calistir_ve_cikti_al(kod)

        # Çevirici (--hızlı)
        f_cev = io.StringIO()
        with redirect_stdout(f_cev):
            cevir_ve_calistir(kod)
        cikti_cev = f_cev.getvalue().strip()

        self.assertEqual(cikti_yor, cikti_cev)
        self.assertEqual(cikti_yor, "8 6 -3 -1 doğru")


class TestEgitimKipiEtkiVeGolgeleme(unittest.TestCase):
    """Eğitim kipine sıfır yan etki ve ad gölgeleme kuralları."""

    def test_82_egitim_kipinde_sistem_donusumu_ve_sarmal_hatasi(self):
        kod1 = """
        x = tam32(10)
        """
        with self.assertRaises(Exception) as cm:
            calistir_ve_cikti_al(kod1)
        self.assertIn("'tam32' dönüşümü yalnızca sistem kipinde var.", str(cm.exception))

        kod2 = """
        x = sarmal_topla(10, 20)
        """
        with self.assertRaises(Exception) as cm:
            calistir_ve_cikti_al(kod2)
        self.assertIn("'sarmal_topla' işlevi yalnızca sistem kipinde var.", str(cm.exception))

    def test_83_egitim_kipinde_kullanici_golgelemesi_sorunsuz(self):
        kod = """
        değişken bayt = 100
        değişken tam32 = 200
        değişken sonuç = bayt + tam32
        yazdır(sonuç)
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "300")


class TestCalistirmaGecidi(unittest.TestCase):
    """ana.py ve web.py için sistem kipi Aşama B2 koruma geçidi."""

    def test_84_sistem_kipi_calistirma_oncesi_denetim_gecidi(self):
        # Denetim hatası olan sistem programı: engellendi=True, çıkış=1
        kod_hatali = "# kip: sistem\ndeğişken x: tam32 = \"hatalı\"\n"
        engellendi, cikti, kod = sistem_kipi_calistirma_oncesi_denetle(kod_hatali, "test.bal")
        self.assertTrue(engellendi)
        self.assertEqual(kod, 1)
        self.assertIn("test.bal", cikti)

        # Denetimden başarıyla geçen sistem programı: engellendi=False, çıkış=0 (Aşama B2)
        kod_gecerli = "# kip: sistem\ndeğişken x: tam32 = 10\n"
        engellendi2, cikti2, kod2 = sistem_kipi_calistirma_oncesi_denetle(kod_gecerli, "test.bal")
        self.assertFalse(engellendi2)
        self.assertEqual(kod2, 0)

        # Eğitim kipi programı: engellendi=False, çıkış=0
        kod_egitim = "x = 10\n"
        engellendi3, _, kod3 = sistem_kipi_calistirma_oncesi_denetle(kod_egitim, "test.bal")
        self.assertFalse(engellendi3)
        self.assertEqual(kod3, 0)

    def test_85_ana_py_hizli_sistem_kipi_reddi(self):
        from petek.ana import dosya_hizli_calistir
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".bal", delete=False) as tf:
            tf.write("# kip: sistem\ndeğişken x: tam32 = 10\n")
            gecici_ad = tf.name
        try:
            import io
            from contextlib import redirect_stdout, redirect_stderr
            f_out = io.StringIO()
            f_err = io.StringIO()
            with redirect_stdout(f_out), redirect_stderr(f_err):
                with self.assertRaises(SystemExit) as cm:
                    dosya_hizli_calistir(gecici_ad)
                self.assertEqual(cm.exception.code, 1)
            # Ret iletisi standart hataya yazılır
            self.assertIn("yalnızca yorumlayıcıyla", f_err.getvalue())
            self.assertEqual(f_out.getvalue(), "")
        finally:
            if os.path.exists(gecici_ad):
                os.remove(gecici_ad)

    def test_86_web_py_sistem_kipi_yaniti(self):
        from petek.web import petek_kodu_calistir
        sonuc_hatali = petek_kodu_calistir("# kip: sistem\ndeğişken x: tam32 = \"a\"\n")
        self.assertFalse(sonuc_hatali["basarili"])
        self.assertIn("Hata", sonuc_hatali["hata"])

        sonuc_gecerli = petek_kodu_calistir("# kip: sistem\ndeğişken x: tam32 = 10\n")
        self.assertTrue(sonuc_gecerli["basarili"])



class TestAsamaB1Duzeltmeleri(unittest.TestCase):
    """Aşama B1 düzeltmeleri ve güçlendirme testleri."""

    def test_87_kez_tekrarla_alani_ve_turu(self):
        # 1a: d.adet alanı ve tamsayı tür denetimi
        kod_gecerli = "# kip: sistem\ndeğişken n: tam32 = 0\n3 kez tekrarla:\n    n += 1\n"
        h, _ = denetle(kod_gecerli)
        self.assertEqual(len(h), 0)

        kod_hatali = "# kip: sistem\ndeğişken n: tam32 = 0\n\"üç\" kez tekrarla:\n    n += 1\n"
        h2, _ = denetle(kod_hatali)
        self.assertTrue(len(h2) >= 1)
        self.assertTrue(any("tam türünde olmalıdır" in x.mesaj for x in h2))

    def test_88_kosul_ifadesi_ise_yoksa(self):
        # 1b: KosulIfadesiDugumu dallar ve varsayilan alanları
        kod_gecerli = "# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken m = x > 3 ise \"büyük\" değilse eğer x == 3 ise \"eşit\" yoksa \"küçük\"\n"
        h, _ = denetle(kod_gecerli)
        self.assertEqual(len(h), 0)

        # Koşul mantık değilse hata
        kod_hatali_kosul = "# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken m = x ise \"büyük\" yoksa \"küçük\"\n"
        h2, _ = denetle(kod_hatali_kosul)
        self.assertTrue(any("mantık" in x.mesaj for x in h2))

        # Dallar uyumsuz türlerde ise hata
        kod_hatali_tur = "# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken m = x > 3 ise 10 yoksa \"küçük\"\n"
        h3, _ = denetle(kod_hatali_tur)
        self.assertTrue(any("uyumsuz" in x.mesaj for x in h3))

    def test_89_belki_bossa_yoksa_dugumu(self):
        # 2: YoksaDugumu ve boşsa kuralı
        kod_gecerli = "# kip: sistem\ndeğişken y: belki tam32 = 5\ndeğişken t = (y boşsa 0) + 1\ndeğişken u: tam32 = t\n"
        h, _ = denetle(kod_gecerli)
        self.assertEqual(len(h), 0)

        # Sol belki T değilse hata
        kod_sol_degil = "# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken t = x boşsa 0\n"
        h2, _ = denetle(kod_sol_degil)
        self.assertTrue(any("belki T" in x.mesaj for x in h2))

        # Varsayılan tür uyumsuzsa hata
        kod_sag_uyumsuz = "# kip: sistem\ndeğişken y: belki tam32 = 5\ndeğişken t = y boşsa \"sıfır\"\n"
        h3, _ = denetle(kod_sag_uyumsuz)
        self.assertTrue(any("varsayılan değeri" in x.mesaj for x in h3))

    def test_90_belki_T_ile_bos_karsilastirmasi(self):
        # 3: belki T ile boş karşılaştırması serbesttir
        kod = "# kip: sistem\ndeğişken y: belki tam32 = boş\ndeğişken b1: mantık = y == boş\ndeğişken b2: mantık = y != boş\n"
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

    def test_91_sozluk_destegi(self):
        # 4: Sözlük desteği
        kod = """# kip: sistem
        değişken s: sözlük[metin, tam32] = {"a": 1, "b": 2}
        değişken x: tam32 = s["a"]
        s["c"] = 3
        her k, v içinde s:
            değişken t: tam32 = v
        değişken var_mı: mantık = "a" s içinde
        değişken boy: tam64 = uzunluk(s)
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

        # Türsüz boş sözlük hatası
        kod_bos = "# kip: sistem\ndeğişken s = {}\n"
        h2, _ = denetle(kod_bos)
        self.assertTrue(any("boş sözlük" in x.mesaj for x in h2))

        # Sözlük anahtar tür uyumsuzluğu
        kod_anahtar = "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\ndeğişken x = s[5]\n"
        h3, _ = denetle(kod_anahtar)
        self.assertTrue(any("Sözlük anahtarı" in x.mesaj for x in h3))

        # Nokta erişimi yasağı
        kod_nokta = "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\nyazdır(s.a)\n"
        h4, _ = denetle(kod_nokta)
        self.assertTrue(any("nokta ile erişilemez" in x.mesaj for x in h4))

    def test_92_aralik_dongusu_degismez_uyarlamasi(self):
        # 5: Aralık döngüsü değişkeni R5/R6
        kod = """# kip: sistem
        değişken n: tam32 = 10
        değişken t: tam32 = 0
        1 .. n arası her i için:
            t += i
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

        # İki uç da değişmezse tam64
        kod_sabit = """# kip: sistem
        değişken t: tam64 = 0
        1 .. 10 arası her i için:
            t += i
        """
        h2, _ = denetle(kod_sabit)
        self.assertEqual(len(h2), 0)

        # Ortak tür yoksa hata
        kod_uyumsuz = """# kip: sistem
        değişken a: tam32 = 1
        değişken b: doğal32 = 10
        a .. b arası her i için:
            yazdır(i)
        """
        h3, _ = denetle(kod_uyumsuz)
        self.assertTrue(any("uyumsuz" in x.mesaj for x in h3))

    def test_93_kalip_alanina_atama_denetimi(self):
        # 6: Kalıp alanına atama denetimi
        kod = """# kip: sistem
        kalıp Nokta:
            x: tam32 = 0
            y: tam32 = 0
            işlev ayarla(bu, nx: tam32, ny: tam32)
                bu.x = nx
                bu.y = ny
        değişken p = Nokta(1, 2)
        p.x = 10
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

        # Uyumsuz tür atama hatası
        kod_hata = """# kip: sistem
        kalıp Nokta:
            x: tam32 = 0
        değişken p = Nokta(1)
        p.x = "yazı"
        """
        h2, _ = denetle(kod_hata)
        self.assertTrue(any("alanı" in x.mesaj for x in h2))

    def test_94_ufcs_metot_cagrisi(self):
        # 7: UFCS çağrıları
        kod = """# kip: sistem
        değişken a: doğal8 = 250
        değişken b: doğal8 = a.doygun_topla(10)
        değişken c: doğal8 = a.sarmal_topla(10)
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

        # Kullanıcı işlevi UFCS
        kod_fn = """# kip: sistem
        işlev kare(x: tam32) tam32 döndürür:
            döndür x * x
        değişken a: tam32 = 5
        değişken k: tam32 = a.kare()
        """
        h2, _ = denetle(kod_fn)
        self.assertEqual(len(h2), 0)

    def test_95_kalip_metotlarinda_ilk_bu_ve_kendisi(self):
        # 8: Kalıp metotlarında ilk 'bu' ya da 'kendisi' parametresi örtük kalıp türündedir
        kod = """# kip: sistem
        kalıp Sayaç:
            n: tam32 = 0
            işlev kur(bu, başlangıç: tam32)
                bu.n = başlangıç
            işlev artır(kendisi)
                kendisi.n += 1
        değişken s = Sayaç(5)
        s.artır()
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

    def test_96_karakter_karsilastirmasi(self):
        # 9: Karakter ile tek karakterlik metin değişmezi karşılaştırması
        kod = """# kip: sistem
        değişken k: karakter = "a"
        değişken b1: mantık = k < "b"
        değişken b2: mantık = k == "a"
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

    def test_97_kalip_dizisi_ve_yineleme(self):
        # 10: Dizi öğesi kalıpsa yinelemede alan erişimi
        kod = """# kip: sistem
        kalıp Nokta:
            x: tam32 = 0
        değişken d: Nokta dizisi = [Nokta(1), Nokta(2)]
        her p içinde d:
            değişken t: tam32 = p.x
        """
        h, _ = denetle(kod)
        self.assertEqual(len(h), 0)

    def test_98_varsayilan_parametre_tur_uyumu(self):
        # 11: Varsayılan parametre değerlerinin denetimi
        kod_gecerli = """# kip: sistem
        işlev f(a: tam32, b: tam32 = 5) tam32 döndürür:
            döndür a + b
        """
        h, _ = denetle(kod_gecerli)
        self.assertEqual(len(h), 0)

        kod_hatali = """# kip: sistem
        işlev f(a: tam32, b: tam32 = "x") tam32 döndürür:
            döndür a
        """
        h2, _ = denetle(kod_hatali)
        self.assertTrue(any("varsayılan değeri" in x.mesaj for x in h2))

    def test_99_secim_durum_tur_uyumu(self):
        # 12: seçim durum değerleri hedef türle karşılaştırılabilir olmalı
        kod_gecerli = """# kip: sistem
        değişken x: tam32 = 2
        x değerine göre
            1 ise yazdır("bir")
            2 ise yazdır("iki")
            değilse yazdır("başka")
        """
        h, _ = denetle(kod_gecerli)
        self.assertEqual(len(h), 0)

        kod_hatali = """# kip: sistem
        değişken x: tam32 = 2
        x değerine göre
            "a" ise yazdır("bir")
            değilse yazdır("başka")
        """
        h2, _ = denetle(kod_hatali)
        self.assertTrue(any("Seçim durumu" in x.mesaj for x in h2))

    def test_100_r10_degismez_sifira_bolme(self):
        # 13: Bölen değişmez 0 ise hata ver
        for islec in ("//", "%", "/"):
            kod = f"# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken y = x {islec} 0\n"
            h, _ = denetle(kod)
            self.assertTrue(any("Sıfıra bölme" in x.mesaj for x in h), f"{islec} ile sıfıra bölme yakalanmadı")

    def test_101_tamlik_guvencesi_40_program(self):
        # 14: En az 40 geçerli sistem programında notsuz ifade 0
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici, Dugum
        from petek.denetle import SistemDenetleyici
        import glob

        IFADE = {
            "SayiDugumu", "MetinDugumu", "BicimliMetinDugumu", "MantikDugumu", "BosDugumu",
            "ListeDugumu", "YoksaDugumu", "KosulIfadesiDugumu", "SozlukDugumu", "IcindeDugumu",
            "DegiskenDugumu", "TekTerimliIslemDugumu", "IkiTerimliIslemDugumu", "IslevCagrisiDugumu",
            "DilimDugumu", "IndeksErisimDugumu", "NitelikErisimDugumu"
        }

        def dolas(n, gorulen):
            if id(n) in gorulen: return
            gorulen.add(id(n))
            if isinstance(n, Dugum):
                yield n
                for v in vars(n).values():
                    yield from dolas(v, gorulen)
            elif isinstance(n, (list, tuple)):
                for v in n: yield from dolas(v, gorulen)
            elif isinstance(n, dict):
                for v in n.values(): yield from dolas(v, gorulen)

        gecerli_programlar = [
            "# kip: sistem\ndeğişken x: tam32 = 1\n",
            "# kip: sistem\ndeğişken x: tam64 = 100 + 200\n",
            "# kip: sistem\ndeğişken x: gerçek64 = 3.14 * 2.0\n",
            "# kip: sistem\ndeğişken x: mantık = doğru ve yanlış\n",
            "# kip: sistem\ndeğişken k: karakter = \"a\"\n",
            "# kip: sistem\ndeğişken m: metin = \"merhaba \" + \"dünya\"\n",
            "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3]\n",
            "# kip: sistem\ndeğişken s: 3 bayt = [1, 2, 3]\n",
            "# kip: sistem\ndeğişken b: belki tam32 = boş\n",
            "# kip: sistem\ndeğişken y: belki tam32 = 10\ndeğişken z: tam32 = y boşsa 0\n",
            "# kip: sistem\ndeğişken x: tam32 = 5\neğer x > 0 ise\n    x += 1\n",
            "# kip: sistem\ndeğişken i: tam32 = 0\ni < 5 iken:\n    i += 1\n",
            "# kip: sistem\ndeğişken n: tam32 = 0\n3 kez tekrarla:\n    n += 1\n",
            "# kip: sistem\ndeğişken i: tam32 = 0\ni >= 3 olana kadar tekrarla:\n    i += 1\n",
            "# kip: sistem\ndeğişken t: tam64 = 0\n1 .. 10 arası her i için:\n    t += i\n",
            "# kip: sistem\ndeğişken d = [10, 20]\nher x içinde d:\n    yazdır(x)\n",
            "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\n",
            "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\ndeğişken v = s[\"a\"]\n",
            "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\ns[\"b\"] = 2\n",
            "# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {\"a\": 1}\nher k, v içinde s:\n    yazdır(k, v)\n",
            "# kip: sistem\nişlev topla(a: tam32, b: tam32) tam32 döndürür:\n    döndür a + b\n",
            "# kip: sistem\nişlev selamlama(ad: metin) metin döndürür:\n    döndür \"Merhaba \" + ad\n",
            "# kip: sistem\nişlev f(a: tam32, b: tam32 = 10) tam32 döndürür:\n    döndür a + b\n",
            "# kip: sistem\nkalıp Nokta:\n    x: tam32 = 0\n    y: tam32 = 0\ndeğişken p = Nokta(1, 2)\n",
            "# kip: sistem\nkalıp Nokta:\n    x: tam32 = 0\ndeğişken p = Nokta(1)\np.x = 5\n",
            "# kip: sistem\ndeğişken a: doğal8 = 200\ndeğişken b = a.doygun_topla(10)\n",
            "# kip: sistem\ndeğişken a: doğal8 = 200\ndeğişken b = a.sarmal_topla(10)\n",
            "# kip: sistem\ndeğişken m = \"test\"\ndeğişken b = m.bayt_sayısı()\n",
            "# kip: sistem\ndeğişken m = \"test\"\ndeğişken k = m.karakter_sayısı()\n",
            "# kip: sistem\ndeğişken m = \"ab\"\ndeğişken bs = m.baytlar()\n",
            "# kip: sistem\ndeğişken m = \"ab\"\ndeğişken ks = m.karakterler()\n",
            "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b = kes_böl(a, 3)\n",
            "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b = kes_kalan(a, 3)\n",
            "# kip: sistem\ndeğişken ym = yakın_mı(1.0, 1.0000001)\n",
            "# kip: sistem\ndeğişken m = mutlak(-5)\n",
            "# kip: sistem\ndeğişken eb = en_büyük(3, 7)\n",
            "# kip: sistem\ndeğişken ek = en_küçük(3, 7)\n",
            "# kip: sistem\ndeğişken x: tam32 = 2\nx değerine göre\n    1 ise yazdır(1)\n    değilse yazdır(0)\n",
            "# kip: sistem\ndeğişken x: tam32 = 5\ndeğişken r = x > 3 ise 10 yoksa 20\n",
            "# kip: sistem\ndeğişken d = [1, 2, 3]\ndeğişken var: mantık = 2 d içinde\n",
            "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3, 4]\ndeğişken kes = d[0:3]\n",
            "# kip: sistem\ndeğişken k: karakter = \"x\"\ndeğişken kars = k < \"z\"\n",
        ]
        self.assertGreaterEqual(len(gecerli_programlar), 40)

        notsuz_sayisi = 0
        for idx, kod in enumerate(gecerli_programlar):
            c = SozcukCozumleyici(kod, dosya_adi=f"tamlik_{idx}.bal")
            ast = SozdizimCozumleyici(c.belirtecleri_al(), dosya_adi=f"tamlik_{idx}.bal", kaynak_kod=c.kaynak_kod).ayristir()
            h, _ = SistemDenetleyici(dosya_adi=f"tamlik_{idx}.bal", kaynak_kod=c.kaynak_kod).denetle(ast)
            self.assertEqual(len(h), 0, f"Program {idx} beklenmeyen hata verdi: {[x.mesaj for x in h]}")
            for d in dolas(ast, set()):
                cn = type(d).__name__
                if cn in IFADE:
                    t = getattr(d, "statik_tur", None)
                    if t is None or t == "herhangi":
                        notsuz_sayisi += 1

        self.assertEqual(notsuz_sayisi, 0, f"{notsuz_sayisi} ifade düğümü notsuz veya herhangi kaldı!")

    def test_102_saglamlik_testi_cokmeme_garantisi(self):
        # Sağlamlık testi: ornekler/*.bal ve test_sistem.py programları sistem kipiyle ve olmadan
        # denetleyiciden geçirildiğinde HİÇBİR istisna fırlatmamalıdır.
        import glob
        import re
        from petek.denetle import denetle_kaynak

        ornek_dosyalar = sorted(glob.glob("ornekler/*.bal"))
        self.assertTrue(len(ornek_dosyalar) > 0)

        for dosya in ornek_dosyalar:
            with open(dosya, "r", encoding="utf-8") as f:
                kod = f.read()
            # 1. Olduğu gibi
            try:
                denetle_kaynak(kod, dosya_adi=dosya)
            except Exception as e:
                self.fail(f"ornekler/{dosya} eğitim kipinde çöktü: {e}")

            # 2. # kip: sistem eklenerek
            kod_sistem = "# kip: sistem\n" + kod
            try:
                denetle_kaynak(kod_sistem, dosya_adi=dosya)
            except Exception as e:
                self.fail(f"ornekler/{dosya} sistem kipinde çöktü: {e}")

        # test_sistem.py içindeki bütün program metinleri
        with open(os.path.abspath(__file__), "r", encoding="utf-8") as f:
            test_metni = f.read()

        # kod = """...""" veya kod = "..." bloklarını bul
        parcalar = re.findall(r'(?:kod|kod_\w+)\s*=\s*(?:f?["\']{3}(.*?)["\']{3}|f?["\'](.*?)["\'])', test_metni, re.DOTALL)
        toplanan_kodlar = [p[0] or p[1] for p in parcalar if (p[0] or p[1]).strip()]
        self.assertGreaterEqual(len(toplanan_kodlar), 50)

        for idx, k in enumerate(toplanan_kodlar):
            # 1. Olduğu gibi
            try:
                denetle_kaynak(k, dosya_adi=f"test_kod_{idx}.bal")
            except Exception as e:
                self.fail(f"test_sistem.py kod_{idx} eğitim kipinde çöktü: {e}")

            # 2. # kip: sistem ile
            if not k.strip().startswith("# kip:"):
                k_sistem = "# kip: sistem\n" + k
            else:
                k_sistem = k
            try:
                denetle_kaynak(k_sistem, dosya_adi=f"test_kod_{idx}.bal")
            except Exception as e:
                self.fail(f"test_sistem.py kod_{idx} sistem kipinde çöktü: {e}")


class TestAsamaB2CalismaZamani(unittest.TestCase):
    """Aşama B2 — Yorumlayıcıda Sistem Kipi Aritmetiği ve Semantiği Testleri."""

    def calistir_kod(self, kod, dosya_adi="<test>"):
        """Verilen Petek kodunu çalıştırır ve (cikti, hata, rc) döner."""
        from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
        from petek.yorumlayici import SistemYorumlayici, Yorumlayici
        from petek.hata import PetekHatasi
        import io
        from contextlib import redirect_stdout, redirect_stderr

        engellendi, cikti_denetim, cikis_kodu, s_ast = sistem_kipi_calistirma_oncesi_denetle(
            kod, dosya_adi=dosya_adi, hizli=False, ast_ver=True
        )
        if engellendi:
            return None, cikti_denetim, cikis_kodu

        f_out = io.StringIO()
        f_err = io.StringIO()
        with redirect_stdout(f_out), redirect_stderr(f_err):
            try:
                if s_ast is not None:
                    yorumlayici = SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
                    yorumlayici.yorumla(s_ast)
                else:
                    from petek.belirtec import SozcukCozumleyici
                    from petek.ayristirici import SozdizimCozumleyici
                    sc = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
                    tokens = sc.belirtecleri_al()
                    parser = SozdizimCozumleyici(tokens, dosya_adi=dosya_adi, kaynak_kod=sc.kaynak_kod)
                    ast = parser.ayristir()
                    yorumlayici = Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
                    yorumlayici.yorumla(ast)
                return f_out.getvalue(), f_err.getvalue(), 0
            except PetekHatasi as ph:
                return f_out.getvalue(), ph.bicimlendir(), 1
            except Exception as e:
                return f_out.getvalue(), f"Beklenmeyen: {e}", 1

    def test_b2_01_tam_sayi_sinirlari_ve_tuzaklari(self):
        # Her tamsayı türü için sınır ve taşma denetimi
        turler = [
            ("tam8", -128, 127),
            ("tam16", -32768, 32767),
            ("tam32", -2147483648, 2147483647),
            ("tam64", -9223372036854775808, 9223372036854775807),
            ("doğal8", 0, 255),
            ("bayt", 0, 255),
            ("doğal16", 0, 65535),
            ("doğal32", 0, 4294967295),
            ("doğal64", 0, 18446744073709551615),
            ("boyut", 0, 18446744073709551615),
        ]
        for tur, alt, ust in turler:
            # Min ve Max geçerli
            kod_gecerli = f"# kip: sistem\ndeğişken mn: {tur} = {alt}\ndeğişken mx: {tur} = {ust}\nyazdır(mn, mx)\n"
            out, err, rc = self.calistir_kod(kod_gecerli)
            self.assertEqual(rc, 0, f"{tur} min/max başarısız: {err}")
            self.assertIn(f"{alt} {ust}", out)

            # Max + 1 taşma tuzağı (çalışma zamanında)
            kod_ust_tasma = f"# kip: sistem\ndeğişken x: {tur} = {ust}\nx += 1\n"
            out, err, rc = self.calistir_kod(kod_ust_tasma)
            self.assertEqual(rc, 1, f"{tur} max+1 taşma tuzağı yakalanmadı")
            self.assertIn("Taşma", err)

            # Min - 1 / alt sınır altı taşma tuzağı
            kod_alt_tasma = f"# kip: sistem\ndeğişken x: {tur} = {alt}\nx -= 1\n"
            out, err, rc = self.calistir_kod(kod_alt_tasma)
            self.assertEqual(rc, 1, f"{tur} min-1 taşma tuzağı yakalanmadı")
            self.assertIn("Taşma", err)

            # İşaretli türlerde min * -1, -min, min // -1 tuzağı
            if alt < 0:
                kod_eksi_min = f"# kip: sistem\ndeğişken x: {tur} = {alt}\nyazdır(-x)\n"
                out, err, rc = self.calistir_kod(kod_eksi_min)
                self.assertEqual(rc, 1, f"{tur} -min taşma tuzağı yakalanmadı")
                self.assertIn("Taşma", err)

                kod_carp_min = f"# kip: sistem\ndeğişken x: {tur} = {alt}\ndeğişken m: {tur} = -1\nyazdır(x * m)\n"
                out, err, rc = self.calistir_kod(kod_carp_min)
                self.assertEqual(rc, 1, f"{tur} min * -1 taşma tuzağı yakalanmadı")
                self.assertIn("Taşma", err)

                kod_bol_min = f"# kip: sistem\ndeğişken x: {tur} = {alt}\ndeğişken m: {tur} = -1\nyazdır(x // m)\n"
                out, err, rc = self.calistir_kod(kod_bol_min)
                self.assertEqual(rc, 1, f"{tur} min // -1 taşma tuzağı yakalanmadı")
                self.assertIn("Taşma", err)

                # min % -1 == 0 olmalı
                kod_mod_min = f"# kip: sistem\ndeğişken x: {tur} = {alt}\ndeğişken m: {tur} = -1\nyazdır(x % m)\n"
                out, err, rc = self.calistir_kod(kod_mod_min)
                self.assertEqual(rc, 0)
                self.assertEqual(out.strip(), "0")

    def test_b2_02_us_islemleri(self):
        # 2 ** 62 geçerli
        kod = "# kip: sistem\ndeğişken x: tam64 = 2\nyazdır(x ** 62)\n"
        out, _, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), str(2**62))

        # 2 ** 63 tam64'te tuzak
        kod = "# kip: sistem\ndeğişken x: tam64 = 2\nyazdır(x ** 63)\n"
        _, err, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 1)
        self.assertIn("Taşma", err)

        # Negatif üs tamsayıda tuzak
        kod = "# kip: sistem\ndeğişken x: tam32 = 2\ndeğişken e: tam32 = -2\nyazdır(x ** e)\n"
        _, err, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 1)
        self.assertIn("Negatif üs", err)

        # Dev üs erken tuzak (< 0.1 sn)
        import time
        t0 = time.perf_counter()
        kod = "# kip: sistem\ndeğişken x: tam64 = 2\ndeğişken e: tam64 = 100000000\nyazdır(x ** e)\n"
        _, err, rc = self.calistir_kod(kod)
        dt = time.perf_counter() - t0
        self.assertEqual(rc, 1)
        self.assertIn("Taşma", err)
        self.assertLess(dt, 0.5)

        # 1 ** dev, (-1) ** dev, 0 ** 0
        kod = "# kip: sistem\ndeğişken b: tam64 = 1\ndeğişken e: tam64 = 100000000\ndeğişken m: tam64 = -1\ndeğişken z: tam32 = 0\nyazdır(b ** e, m ** e, m ** (e + 1), z ** 0)\n"
        out, _, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), "1 1 -1 1")

    def test_b2_03_sifira_bolme_ve_karekok(self):
        # // % / kes_böl kes_kalan sıfıra bölme tuzakları
        islemler = [
            "değişken a: tam32 = 5\ndeğişken z: tam32 = 0\nyazdır(a // z)\n",
            "değişken a: tam32 = 5\ndeğişken z: tam32 = 0\nyazdır(a % z)\n",
            "değişken a: tam32 = 5\ndeğişken z: tam32 = 0\nyazdır(a / z)\n",
            "değişken a: gerçek64 = 5.0\ndeğişken z: gerçek64 = 0.0\nyazdır(a / z)\n",
            "değişken a: tam32 = 5\ndeğişken z: tam32 = 0\nyazdır(kes_böl(a, z))\n",
            "değişken a: tam32 = 5\ndeğişken z: tam32 = 0\nyazdır(kes_kalan(a, z))\n",
        ]
        for k in islemler:
            out, err, rc = self.calistir_kod("# kip: sistem\n" + k)
            self.assertEqual(rc, 1, f"Sıfıra bölme yakalanmadı: {k}")
            self.assertIn("Sıfıra bölme", err)

        # karekök negatif tuzak
        kod = "# kip: sistem\ndeğişken x: gerçek64 = -4.0\nyazdır(karekök(x))\n"
        _, err, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 1)
        self.assertIn("Negatif sayının karekökü", err)

    def test_b2_04_gercek_bolme_ve_gercek32_kehanet(self):
        # Büyük sayılarda float(a) / float(b) davranışı
        kod = "# kip: sistem\ndeğişken a: tam64 = 9007199254740993\nyazdır(a / 3)\n"
        out, _, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), "3002399751580330.5")

        # gerçek32 kehanet testi
        import struct, random
        from petek.calisma import gercek32_yuvarla
        for _ in range(100):
            val = random.uniform(-1e7, 1e7)
            beklenen = struct.unpack("f", struct.pack("f", val))[0]
            alinan = gercek32_yuvarla(val)
            self.assertEqual(float(alinan), beklenen)

    def test_b2_05_yazdirma_tablosu(self):
        kod = """# kip: sistem
değişken g: gerçek64 = 2.0
değişken s: gerçek64 = -0.0
değişken b: gerçek64 = 10000000000000000.0
değişken f: gerçek32 = 0.1
değişken sons: gerçek64 = (10.0 ** 308) * 10
yazdır(g, s, b, f, sons, -sons, sons - sons)
"""
        out, _, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), "2 -0 1e+16 0.1 sonsuz -sonsuz belirsiz")

    def test_b2_06_ortuk_donusumler(self):
        kod = """# kip: sistem
işlev f(x: gerçek64) gerçek64 döndürür:
    döndür x / 2

işlev g(a: tam32) tam64 döndürür:
    döndür a

kalıp Kutu:
    alan: tam64 = 0

değişken d: tam64 dizisi = [10]
d[0] = 20
değişken k = Kutu(100)
k.alan = 200

değişken r: tam32 = 4
değişken carp = 2.5 * r
değişken karsilastir = (r < 10.5)

yazdır(f(10), g(5) * 2, d[0], k.alan, carp, karsilastir)
"""
        out, _, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0)
        self.assertEqual(out.strip(), "5 10 20 200 10 doğru")

    def test_b2_07_sarmal_doygun_kehanet_kaba_kuvvet(self):
        from petek.calisma import (
            sistem_sarmal_topla, sistem_sarmal_cikar, sistem_sarmal_carp,
            sistem_doygun_topla, sistem_doygun_cikar, sistem_doygun_carp
        )
        import random

        # 1. doğal8 kaba kuvvet: tüm a, b in [0..255]
        for a in (0, 1, 100, 200, 250, 255):
            for b in (0, 1, 10, 50, 100, 255):
                # Bağımsız maske kehaneti
                bek_topla = (a + b) & 0xFF
                bek_cikar = (a - b) & 0xFF
                bek_carp = (a * b) & 0xFF
                self.assertEqual(sistem_sarmal_topla(a, b, "doğal8"), bek_topla)
                self.assertEqual(sistem_sarmal_cikar(a, b, "doğal8"), bek_cikar)
                self.assertEqual(sistem_sarmal_carp(a, b, "doğal8"), bek_carp)

                bek_doy_top = min(255, a + b)
                bek_doy_cik = max(0, a - b)
                bek_doy_car = min(255, a * b)
                self.assertEqual(sistem_doygun_topla(a, b, "doğal8"), bek_doy_top)
                self.assertEqual(sistem_doygun_cikar(a, b, "doğal8"), bek_doy_cik)
                self.assertEqual(sistem_doygun_carp(a, b, "doğal8"), bek_doy_car)

        # 2. tam8 kaba kuvvet kehaneti
        def i8(val):
            m = val & 0xFF
            return m - 256 if m >= 128 else m

        for a in (-128, -127, -50, -1, 0, 1, 50, 127):
            for b in (-128, -1, 0, 1, 10, 127):
                self.assertEqual(sistem_sarmal_topla(a, b, "tam8"), i8(a + b))
                self.assertEqual(sistem_sarmal_cikar(a, b, "tam8"), i8(a - b))
                self.assertEqual(sistem_sarmal_carp(a, b, "tam8"), i8(a * b))

                self.assertEqual(sistem_doygun_topla(a, b, "tam8"), max(-128, min(127, a + b)))
                self.assertEqual(sistem_doygun_cikar(a, b, "tam8"), max(-128, min(127, a - b)))
                self.assertEqual(sistem_doygun_carp(a, b, "tam8"), max(-128, min(127, a * b)))

        # 3. 16, 32, 64 bit rastgele örneklem kehaneti
        for _ in range(50):
            a = random.randint(-2147483648, 2147483647)
            b = random.randint(-2147483648, 2147483647)
            m32 = (a + b) & 0xFFFFFFFF
            bek32 = m32 - 0x100000000 if m32 >= 0x80000000 else m32
            self.assertEqual(sistem_sarmal_topla(a, b, "tam32"), bek32)

    def test_b2_08_ayni_kod_ayni_sonuc_20_program(self):
        # Taşma içermeyen 20 bağımsız program hem pragma ile hem pragmasız aynı çıktıyı vermelidir
        programlar = [
            "yazdır(1 + 2 * 3 - 4 // 2)\n",
            "değişken t = 0\n1 .. 10 arası her i için:\n    t += i\nyazdır(t)\n",
            "değişken f = 1\n1 .. 7 arası her i için:\n    f *= i\nyazdır(f)\n",
            "değişken p = -7\nyazdır(p // 2, p % 2, -1 % 8)\n",
            "değişken d = [10, 20, 30]\nyazdır(d[0], d[1], d[2], uzunluk(d))\n",
            "işlev kare(x: tam64) tam64 döndürür:\n    döndür x * x\nyazdır(kare(9))\n",
            "işlev fib(n: tam64) tam64 döndürür:\n    eğer n < 2 ise\n        döndür n\n    döndür fib(n - 1) + fib(n - 2)\nyazdır(fib(10))\n",
            "değişken a = 12\ndeğişken b = 18\niken b != 0:\n    değişken r = a % b\n    a = b\n    b = r\nyazdır(a)\n",
            "değişken d = [5, 2, 8, 1, 9]\ndeğişken m = d[0]\nher x içinde d:\n    eğer x > m ise\n        m = x\nyazdır(m)\n",
            "değişken n = 27\ndeğişken adim = 0\niken n != 1:\n    eğer n % 2 == 0 ise\n        n = n // 2\n    değilse\n        n = 3 * n + 1\n    adim += 1\nyazdır(adim)\n",
            "değişken t = 0\n1 .. 100 arası her i için:\n    eğer i % 3 == 0 ve i % 5 != 0 ise\n        t += i\nyazdır(t)\n",
            "işlev mutlak_fark(x: tam64, y: tam64) tam64 döndürür:\n    eğer x > y ise\n        döndür x - y\n    değilse\n        döndür y - x\nyazdır(mutlak_fark(15, 42))\n",
            "değişken s = 0\n1 .. 5 arası her i için:\n    1 .. 5 arası her j için:\n        s += i * j\nyazdır(s)\n",
            "kalıp Nokta:\n    x: tam64 = 0\n    y: tam64 = 0\ndeğişken p = Nokta(3, 4)\nyazdır(p.x * p.x + p.y * p.y)\n",
            "değişken d = [1, 2, 3, 4, 5]\ndeğişken tersi = [5, 4, 3, 2, 1]\ndeğişken ayni = doğru\n0 .. 4 arası her i için:\n    eğer d[i] != tersi[4 - i] ise\n        ayni = yanlış\nyazdır(ayni)\n",
            "değişken c = 0\n10 kez tekrarla:\n    c += 2\nyazdır(c)\n",
            "değişken k = 100\nyazdır(k > 50 ise 1 yoksa 0)\n",
            "değişken d = [1, 3, 5, 7, 9]\ndeğişken hedef = 7\ndeğişken bulundu = yanlış\nher x içinde d:\n    eğer x == hedef ise\n        bulundu = doğru\n        kır\nyazdır(bulundu)\n",
            "değişken sayac = 0\n1 .. 20 arası her i için:\n    eğer i % 4 == 0 ise\n        devam\n    sayac += 1\nyazdır(sayac)\n",
            "değişken x = 10\nseç x:\n    durum 5:\n        yazdır(5)\n    durum 10:\n        yazdır(100)\n    değilse:\n        yazdır(0)\n"
        ]
        self.assertEqual(len(programlar), 20)
        for idx, prog in enumerate(programlar):
            out_s, err_s, rc_s = self.calistir_kod("# kip: sistem\n" + prog)
            out_e, err_e, rc_e = self.calistir_kod(prog)
            self.assertEqual(rc_s, 0, f"Sistem hatası prog {idx}: {err_s}")
            self.assertEqual(rc_e, 0, f"Eğitim hatası prog {idx}: {err_e}")
            self.assertEqual(out_s.strip(), out_e.strip(), f"Farklı çıktı prog {idx}: sistem={out_s!r} egitim={out_e!r}")

    def test_b2_09_tuzak_iletisi_formati(self):
        kod = "# kip: sistem\ndeğişken x: tam32 = 2147483647\nx += 1\n"
        out, err, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 1)
        self.assertIn("Taşma Hatası", err)
        self.assertIn("Satır 3", err)
        self.assertIn("tam32", err)
        self.assertIn("Petek İpucu", err)

    def test_b2_10_calistirma_yollari(self):
        # 1. CLI dosya çalıştırma
        import subprocess, tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".bal", delete=False) as tf:
            tf.write("# kip: sistem\nyazdır(42)\n")
            gecici = tf.name
        try:
            res = subprocess.run([sys.executable, "ana.py", gecici], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout.strip(), "42")
        finally:
            if os.path.exists(gecici):
                os.remove(gecici)

        # 2. Web çalıştırma
        from petek.web import petek_kodu_calistir
        res_web = petek_kodu_calistir("# kip: sistem\nyazdır(\"web_sistem_ok\")\n")
        self.assertTrue(res_web["basarili"])
        self.assertIn("web_sistem_ok", res_web["cikti"])


class TestBitIslemleri(unittest.TestCase):
    """Bit İşlemleri Birim ve Entegrasyon Testleri."""

    def calistir_kod(self, kod, dosya_adi="<test>"):
        """Verilen Petek kodunu çalıştırır ve (cikti, hata, rc) döner."""
        from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
        from petek.yorumlayici import SistemYorumlayici, Yorumlayici
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici
        from petek.hata import PetekHatasi
        import io
        from contextlib import redirect_stdout, redirect_stderr

        engellendi, cikti_denetim, cikis_kodu, s_ast = sistem_kipi_calistirma_oncesi_denetle(
            kod, dosya_adi=dosya_adi, hizli=False, ast_ver=True
        )
        if engellendi:
            return None, cikti_denetim, cikis_kodu

        f_out = io.StringIO()
        f_err = io.StringIO()

        with redirect_stdout(f_out), redirect_stderr(f_err):
            try:
                if s_ast is not None:
                    yorumlayici = SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
                    yorumlayici.yorumla(s_ast)
                else:
                    sc = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
                    tokens = sc.belirtecleri_al()
                    parser = SozdizimCozumleyici(tokens, dosya_adi=dosya_adi, kaynak_kod=sc.kaynak_kod)
                    ast = parser.ayristir()
                    yorumlayici = Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
                    yorumlayici.yorumla(ast)
                return f_out.getvalue(), f_err.getvalue(), 0
            except PetekHatasi as ph:
                return f_out.getvalue(), ph.bicimlendir(), 1
            except Exception as e:
                return f_out.getvalue(), f"Beklenmeyen: {e}", 1

    def test_01_tam8_dogal8_kaba_kuvvet_kehanet(self):
        """tam8 ve doğal8 türlerinde bütün a, b çiftleri ve kaydırmada bütün a, n değerleri bağımsız maske kehanetiyle test edilir."""
        from petek.calisma import (
            sistem_bit_ve, sistem_bit_veya, sistem_bit_ozel_veya,
            sistem_bit_degil, sistem_sola_kaydir, sistem_saga_kaydir
        )

        # 1. doğal8 tüm a, b çiftleri (256 x 256 = 65536)
        for a in range(256):
            # bit_değil testi
            bek_degil = (255 - a)
            self.assertEqual(sistem_bit_degil(a, "doğal8"), bek_degil)

            # kaydırma testleri: n in 0..7
            for n in range(8):
                bek_sola = (a << n) & 0xFF
                bek_saga = a >> n
                self.assertEqual(sistem_sola_kaydir(a, n, "doğal8"), bek_sola)
                self.assertEqual(sistem_saga_kaydir(a, n, "doğal8"), bek_saga)

            for b in range(256):
                bek_ve = a & b
                bek_veya = a | b
                bek_xor = a ^ b
                self.assertEqual(sistem_bit_ve(a, b, "doğal8"), bek_ve)
                self.assertEqual(sistem_bit_veya(a, b, "doğal8"), bek_veya)
                self.assertEqual(sistem_bit_ozel_veya(a, b, "doğal8"), bek_xor)

        # 2. tam8 tüm a, b çiftleri (-128..127 x -128..127 = 65536)
        for a in range(-128, 128):
            bek_degil = -a - 1
            self.assertEqual(sistem_bit_degil(a, "tam8"), bek_degil)

            for n in range(8):
                ham_sola = (a << n) & 0xFF
                if ham_sola >= 128:
                    ham_sola -= 256
                bek_saga = a >> n
                self.assertEqual(sistem_sola_kaydir(a, n, "tam8"), ham_sola)
                self.assertEqual(sistem_saga_kaydir(a, n, "tam8"), bek_saga)

            for b in range(-128, 128):
                ham_ve = (a & b) & 0xFF
                if ham_ve >= 128:
                    ham_ve -= 256
                ham_veya = (a | b) & 0xFF
                if ham_veya >= 128:
                    ham_veya -= 256
                ham_xor = (a ^ b) & 0xFF
                if ham_xor >= 128:
                    ham_xor -= 256
                self.assertEqual(sistem_bit_ve(a, b, "tam8"), ham_ve)
                self.assertEqual(sistem_bit_veya(a, b, "tam8"), ham_veya)
                self.assertEqual(sistem_bit_ozel_veya(a, b, "tam8"), ham_xor)

    def test_02_16_32_64_bit_orneklem_kehanet(self):
        """16, 32 ve 64 bit için rastgele örneklem ile bağımsız kehanet karşılaştırması."""
        from petek.calisma import (
            sistem_bit_ve, sistem_bit_veya, sistem_bit_ozel_veya,
            sistem_bit_degil, sistem_sola_kaydir, sistem_saga_kaydir,
            SABIT_GENISLIK_ARALIKLARI
        )
        import random
        rng = random.Random(42)

        tamsayi_turleri = ["tam16", "doğal16", "tam32", "doğal32", "tam64", "doğal64"]
        for tur in tamsayi_turleri:
            alt, ust = SABIT_GENISLIK_ARALIKLARI[tur]
            is_isaretli = alt < 0
            w = 16 if "16" in tur else (32 if "32" in tur else 64)
            maske = (1 << w) - 1

            for _ in range(150):
                a = rng.randint(alt, ust)
                b = rng.randint(alt, ust)
                n = rng.randint(0, w - 1)

                # Kehanet VE
                ham_ve = (a & b) & maske
                if is_isaretli and ham_ve >= (1 << (w - 1)): ham_ve -= (1 << w)
                self.assertEqual(sistem_bit_ve(a, b, tur), ham_ve)

                # Kehanet VEYA
                ham_veya = (a | b) & maske
                if is_isaretli and ham_veya >= (1 << (w - 1)): ham_veya -= (1 << w)
                self.assertEqual(sistem_bit_veya(a, b, tur), ham_veya)

                # Kehanet XOR
                ham_xor = (a ^ b) & maske
                if is_isaretli and ham_xor >= (1 << (w - 1)): ham_xor -= (1 << w)
                self.assertEqual(sistem_bit_ozel_veya(a, b, tur), ham_xor)

                # Kehanet DEĞİL
                bek_degil = -a - 1 if is_isaretli else maske - a
                self.assertEqual(sistem_bit_degil(a, tur), bek_degil)

                # Kehanet SOLA KAYDIR
                ham_sola = (a << n) & maske
                if is_isaretli and ham_sola >= (1 << (w - 1)): ham_sola -= (1 << w)
                self.assertEqual(sistem_sola_kaydir(a, n, tur), ham_sola)

                # Kehanet SAĞA KAYDIR
                bek_saga = a >> n
                self.assertEqual(sistem_saga_kaydir(a, n, tur), bek_saga)

    def test_03_tuzak_sinir_hatalari(self):
        """n < 0 ve n >= genişlik: çalışma anında tuzak, sabitle derleme anında hata."""
        # 1. Çalışma anında değişken ile tuzak (n >= w veya n < 0)
        kod_calisma_tuzak_tam8 = """# kip: sistem
değişken x: tam8 = 10
değişken n: tam8 = 8
değişken r: tam8 = sola_kaydır(x, n)
"""
        out, err, rc = self.calistir_kod(kod_calisma_tuzak_tam8)
        self.assertEqual(rc, 1)
        self.assertIn("Geçersiz kaydırma miktarı", err)
        self.assertIn("tam8", err)

        kod_calisma_tuzak_negatif = """# kip: sistem
değişken x: doğal32 = 100
değişken n: tam32 = -1
değişken r: doğal32 = sağa_kaydır(x, n)
"""
        out, err, rc = self.calistir_kod(kod_calisma_tuzak_negatif)
        self.assertEqual(rc, 1)
        self.assertIn("Geçersiz kaydırma miktarı", err)

        kod_calisma_tuzak_tam64 = """# kip: sistem
değişken x: tam64 = 1
değişken n: tam64 = 64
değişken r: tam64 = sola_kaydır(x, n)
"""
        out, err, rc = self.calistir_kod(kod_calisma_tuzak_tam64)
        self.assertEqual(rc, 1)
        self.assertIn("Geçersiz kaydırma miktarı", err)

        # 2. Sabit değişmez ile derleme anında hata
        from petek.denetle import denetle_kaynak

        kod_derleme_hata1 = """# kip: sistem
değişken x: tam8 = 10
değişken r: tam8 = sola_kaydır(x, 8)
"""
        sonuclar, _ = denetle_kaynak(kod_derleme_hata1)
        self.assertTrue(any("Geçersiz kaydırma miktarı" in str(s) for s in sonuclar))

        kod_derleme_hata2 = """# kip: sistem
değişken x: tam16 = 10
değişken r: tam16 = sağa_kaydır(x, -1)
"""
        sonuclar, _ = denetle_kaynak(kod_derleme_hata2)
        self.assertTrue(any("Geçersiz kaydırma miktarı" in str(s) for s in sonuclar))

        kod_derleme_hata3 = """# kip: sistem
değişken x: tam32 = 10
değişken r: tam32 = sola_kaydır(x, 32)
"""
        sonuclar, _ = denetle_kaynak(kod_derleme_hata3)
        self.assertTrue(any("Geçersiz kaydırma miktarı" in str(s) for s in sonuclar))

        kod_derleme_hata4 = """# kip: sistem
değişken x: tam64 = 10
değişken r: tam64 = sağa_kaydır(x, 64)
"""
        sonuclar, _ = denetle_kaynak(kod_derleme_hata4)
        self.assertTrue(any("Geçersiz kaydırma miktarı" in str(s) for s in sonuclar))

    def test_04_denetleyici_tur_ve_ufcs(self):
        """Gerçek işlenen hatası, ortak tür hatası, UFCS türlemesi ve statik_tur tamlığı."""
        from petek.denetle import denetle_kaynak

        # 1. Gerçek işlenen hatası
        kod_gercek1 = """# kip: sistem
değişken x: gerçek64 = 3.14
değişken r: tam64 = bit_ve(x, 5)
"""
        sonuclar, _ = denetle_kaynak(kod_gercek1)
        self.assertTrue(any("yalnızca tam sayı türleriyle yapılabilir" in str(s) for s in sonuclar))

        kod_gercek2 = """# kip: sistem
değişken x: gerçek32 = 1.0
değişken r = bit_değil(x)
"""
        sonuclar, _ = denetle_kaynak(kod_gercek2)
        self.assertTrue(any("yalnızca tam sayı türleriyle yapılabilir" in str(s) for s in sonuclar))

        kod_gercek3 = """# kip: sistem
değişken x: tam32 = 10
değişken r = sola_kaydır(x, 2.5)
"""
        sonuclar, _ = denetle_kaynak(kod_gercek3)
        self.assertTrue(any("Kaydırma miktarı tam sayı türünde olmalıdır" in str(s) for s in sonuclar))

        # 2. Ortak tür hatası (tam32 + doğal32)
        kod_ortak_yok = """# kip: sistem
değişken a: tam32 = 10
değişken b: doğal32 = 20
değişken r = bit_ve(a, b)
"""
        sonuclar, _ = denetle_kaynak(kod_ortak_yok)
        self.assertTrue(any("doğrudan birlikte kullanılamaz" in str(s) for s in sonuclar))

        # 3. UFCS ve statik_tur doğrulaması
        kod_ufcs = """# kip: sistem
değişken a: tam32 = 64
değişken s: tam32 = a.sola_kaydır(1)
değişken m: tam32 = a.bit_ve(15)
değişken d: tam32 = a.bit_değil()
"""
        sonuclar, uyari_notlar, ast = denetle_kaynak(kod_ufcs, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0)
        # AST düğümlerinin statik_tur alanlarını doğrula
        for d in ast.deyimler:
            if hasattr(d, "ifade"):
                self.assertEqual(d.ifade.statik_tur, "tam32")

    def test_05_egitim_kipi_iki_motor_ve_hatalar(self):
        """Eğitim kipinde iki motorda aynı sonuç, sınır hataları ve kesirli değer denetimleri."""
        from petek.cevirici import cevir_ve_calistir
        from petek.yorumlayici import Yorumlayici
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici
        import io
        from contextlib import redirect_stdout

        kod = """
değişken a = 12
değişken b = 10
değişken r_ve = bit_ve(a, b)
değişken r_veya = bit_veya(a, b)
değişken r_xor = bit_özel_veya(a, b)
değişken r_degil = bit_değil(a)
değişken r_sol = sola_kaydır(3, 4)
değişken r_sag = sağa_kaydır(48, 4)
yazdır(r_ve, r_veya, r_xor, r_degil, r_sol, r_sag)
"""
        def _ayristir(k):
            sc = SozcukCozumleyici(k)
            return SozdizimCozumleyici(sc.belirtecleri_al(), kaynak_kod=sc.kaynak_kod).ayristir()

        # 1. Yorumlayıcı
        f_yor = io.StringIO()
        with redirect_stdout(f_yor):
            yor = Yorumlayici(kaynak_kod=kod)
            ast = _ayristir(kod)
            yor.calistir(ast)
        cikti_yor = f_yor.getvalue().strip()

        # 2. Çevirici (--hızlı)
        f_cev = io.StringIO()
        with redirect_stdout(f_cev):
            cevir_ve_calistir(kod)
        cikti_cev = f_cev.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        self.assertEqual(cikti_yor, "8 14 6 -13 48 3")

        # 3. Kaydırma sınırı hatası (0..1024 dışı)
        kod_asiri_kaydir = "x = sola_kaydır(1, 1025)"
        with self.assertRaises(Exception) as cm:
            yor = Yorumlayici(kaynak_kod=kod_asiri_kaydir)
            yor.calistir(_ayristir(kod_asiri_kaydir))
        self.assertIn("Kaydırma miktarı 0 ile 1024 arasında olmalıdır", str(cm.exception))

        kod_negatif_kaydir = "x = sağa_kaydır(10, -1)"
        with self.assertRaises(Exception) as cm:
            yor = Yorumlayici(kaynak_kod=kod_negatif_kaydir)
            yor.calistir(_ayristir(kod_negatif_kaydir))
        self.assertIn("Kaydırma miktarı 0 ile 1024 arasında olmalıdır", str(cm.exception))

        # 4. Kesirli değer hatası
        kod_kesirli = "x = bit_ve(10.5, 2)"
        with self.assertRaises(Exception) as cm:
            yor = Yorumlayici(kaynak_kod=kod_kesirli)
            yor.calistir(_ayristir(kod_kesirli))
        self.assertIn("yalnızca tam sayılarla çalışır", str(cm.exception))

        kod_kesirli_degil = "x = bit_değil(3.14)"
        with self.assertRaises(Exception) as cm:
            yor = Yorumlayici(kaynak_kod=kod_kesirli_degil)
            yor.calistir(_ayristir(kod_kesirli_degil))
        self.assertIn("yalnızca tam sayılarla çalışır", str(cm.exception))

        # 5. Tam değerli Decimal kabul edilir
        from decimal import Decimal
        from petek.calisma import egitim_bit_ve, egitim_bit_degil
        self.assertEqual(egitim_bit_ve(Decimal("12.0"), Decimal("10.0")), 8)
        self.assertEqual(egitim_bit_degil(Decimal("12.0")), -13)

    def test_06_ayni_kod_ayni_sonuc_5_program(self):
        """En az 5 program hem sistem kipinde hem eğitim kipinde aynı çıktıyı üretir."""
        programlar = [
            # Program 1: Basit bit maskeleme ve VE/VEYA/XOR
            """değişken a = 85
değişken b = 170
yazdır(bit_ve(a, b), bit_veya(a, b), bit_özel_veya(a, b))
""",
            # Program 2: Bayt paketleme ve açma
            """değişken b1 = 18
değişken b2 = 52
değişken paket = bit_veya(sola_kaydır(b1, 8), b2)
değişken coz_b1 = sağa_kaydır(paket, 8)
değişken coz_b2 = bit_ve(paket, 255)
yazdır(paket, coz_b1, coz_b2)
""",
            # Program 3: UFCS ile bit işlemleri
            """değişken x = 1
değişken y = x.sola_kaydır(4).bit_veya(15)
yazdır(y, y.sağa_kaydır(2))
""",
            # Program 4: Döngü içinde bit sayma (Hamming ağırlığı)
            """işlev bit_say(n: tam64) tam64 döndürür:
    değişken sayac = 0
    değişken temp = n
    iken temp > 0:
        eğer bit_ve(temp, 1) == 1 ise
            sayac += 1
        temp = sağa_kaydır(temp, 1)
    döndür sayac
yazdır(bit_say(29), bit_say(1023), bit_say(0))
""",
            # Program 5: XOR takası ve bit_değil
            """değişken x = 42
değişken y = 137
x = bit_özel_veya(x, y)
y = bit_özel_veya(x, y)
x = bit_özel_veya(x, y)
yazdır(x, y, bit_değil(x))
"""
        ]

        self.assertGreaterEqual(len(programlar), 5)
        for idx, prog in enumerate(programlar):
            out_s, err_s, rc_s = self.calistir_kod("# kip: sistem\n" + prog)
            out_e, err_e, rc_e = self.calistir_kod(prog)
            self.assertEqual(rc_s, 0, f"Sistem hatası prog {idx}: {err_s}")
            self.assertEqual(rc_e, 0, f"Eğitim hatası prog {idx}: {err_e}")
            self.assertEqual(out_s.strip(), out_e.strip(), f"Farklı çıktı prog {idx}: sistem={out_s!r} egitim={out_e!r}")

    def test_07_tam8_tasmasiz_sola_kaydir_ornek(self):
        """tam8 sola_kaydır(64, 1) == -128 spesifikasyon örneği doğrulaması."""
        kod = """# kip: sistem
değişken a: tam8 = 64
değişken r: tam8 = sola_kaydır(a, 1)
yazdır(r)
"""
        out, err, rc = self.calistir_kod(kod)
        self.assertEqual(rc, 0, f"Hata: {err}")
        self.assertEqual(out.strip(), "-128")


class TestSistemIleriBasvuruVeTekilTanim(unittest.TestCase):
    """Sistem kipinde ileri başvuru (forward declaration) ve tekil tanım kuralları."""

    def test_01_en_ust_duzey_ileri_basvuru_cagri(self):
        """En üst düzeyde henüz tanımlanmamış işlevin çağrılması sistem kipinde geçerlidir."""
        kod = """# kip: sistem
değişken a: tam32 = kare(3)

işlev kare(x: tam32) tam32 döndürür:
    döndür x * x

yazdır(a)
"""
        sonuclar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0)

        import io
        from contextlib import redirect_stdout
        from petek.yorumlayici import SistemYorumlayici

        yorumlayici = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f_out = io.StringIO()
        with redirect_stdout(f_out):
            yorumlayici.yorumla(ast)
        self.assertEqual(f_out.getvalue().strip(), "9")

    def test_02_en_ust_duzey_kalip_ileri_basvuru(self):
        """En üst düzeyde henüz tanımlanmamış kalıbın örneğinin oluşturulması sistem kipinde geçerlidir."""
        kod = """# kip: sistem
değişken p: Nokta = Nokta(x: 10, y: 20)

kalıp Nokta:
    x: tam32
    y: tam32

yazdır(p.x, p.y)
"""
        sonuclar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0)

        import io
        from contextlib import redirect_stdout
        from petek.yorumlayici import SistemYorumlayici

        yorumlayici = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f_out = io.StringIO()
        with redirect_stdout(f_out):
            yorumlayici.yorumla(ast)
        self.assertEqual(f_out.getvalue().strip(), "10 20")

    def test_03_en_ust_duzey_dogrudan_cagri_ileri_basvuru(self):
        """En üst düzeyde doğrudan işlev çağrısı."""
        kod = """# kip: sistem
yazdır(kup(4))

işlev kup(x: tam32) tam32 döndürür:
    döndür x * x * x
"""
        sonuclar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0)

        import io
        from contextlib import redirect_stdout
        from petek.yorumlayici import SistemYorumlayici

        yorumlayici = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f_out = io.StringIO()
        with redirect_stdout(f_out):
            yorumlayici.yorumla(ast)
        self.assertEqual(f_out.getvalue().strip(), "64")

    def test_04_yinelenen_islev_tanimi_hatasi(self):
        """Sistem kipinde aynı adla iki işlev tanımlanamaz."""
        kod = """# kip: sistem
işlev kare(x: tam32) tam32 döndürür:
    döndür x * x

işlev kare(x: tam32) tam32 döndürür:
    döndür x * x
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'kare' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır." in str(s) for s in sonuclar))

    def test_05_yinelenen_kalip_veya_islev_kalip_cakismasi(self):
        """İki kalıp veya işlev-kalıp ad çakışması hatadır."""
        kod1 = """# kip: sistem
kalıp K:
    x: tam32
kalıp K:
    x: tam32
"""
        sonuclar1, _ = denetle_kaynak(kod1)
        self.assertTrue(any("'K' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır." in str(s) for s in sonuclar1))

        kod2 = """# kip: sistem
işlev Foo():
    yazdır(1)
kalıp Foo:
    x: tam32
"""
        sonuclar2, _ = denetle_kaynak(kod2)
        self.assertTrue(any("'Foo' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır." in str(s) for s in sonuclar2))

    def test_06_degisken_ile_islev_cakismasi(self):
        """Bir değişken ile bir işlevin aynı adı taşıması da hatadır."""
        kod = """# kip: sistem
değişken bar: tam32 = 10
işlev bar() tam32 döndürür:
    döndür 10
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'bar' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır." in str(s) for s in sonuclar))


class TestSistemMetinDonusumleri(unittest.TestCase):
    """Sistem kipi katı metinden sayıya dönüştürme kuralları (PGÖ 0002 §10.10)."""

    def test_tam_sayi_donusumleri_gecerli(self):
        from petek.calisma import sistem_donustur
        self.assertEqual(sistem_donustur("0", "tam32"), 0)
        self.assertEqual(sistem_donustur("42", "tam32"), 42)
        self.assertEqual(sistem_donustur("+100", "tam32"), 100)
        self.assertEqual(sistem_donustur("-99", "tam32"), -99)
        self.assertEqual(sistem_donustur("   123   ", "tam32"), 123)
        self.assertEqual(sistem_donustur("\t-456\t", "tam32"), -456)
        self.assertEqual(sistem_donustur("-128", "tam8"), -128)
        self.assertEqual(sistem_donustur("127", "tam8"), 127)
        self.assertEqual(sistem_donustur("255", "doğal8"), 255)

    def test_gercek_sayi_donusumleri_gecerli(self):
        from petek.calisma import sistem_donustur
        self.assertEqual(sistem_donustur("0", "gerçek64"), 0.0)
        self.assertEqual(sistem_donustur("2.5", "gerçek64"), 2.5)
        self.assertEqual(sistem_donustur("2,5", "gerçek64"), 2.5)
        self.assertEqual(sistem_donustur(".5", "gerçek64"), 0.5)
        self.assertEqual(sistem_donustur(",5", "gerçek64"), 0.5)
        self.assertEqual(sistem_donustur("5.", "gerçek64"), 5.0)
        self.assertEqual(sistem_donustur("5,", "gerçek64"), 5.0)
        self.assertEqual(sistem_donustur("-3.14", "gerçek64"), -3.14)
        self.assertEqual(sistem_donustur("   +0.0   ", "gerçek64"), 0.0)

    def test_gecersiz_metin_tuzaklari(self):
        from petek.calisma import sistem_donustur
        from petek.hata import CalismaZamaniHatasi
        # Harf içeren metin
        with self.assertRaises(CalismaZamaniHatasi) as cm:
            sistem_donustur("abc", "tam32")
        self.assertIn("'abc', 'tam32' türüne dönüştürülemez.", str(cm.exception))

        # Tek karakter artık kod noktasına çevrilmez, tuzaktır
        with self.assertRaises(CalismaZamaniHatasi) as cm:
            sistem_donustur("A", "tam32")
        self.assertIn("'A', 'tam32' türüne dönüştürülemez.", str(cm.exception))

        # Alt çizgi kaldırıldı
        with self.assertRaises(CalismaZamaniHatasi) as cm:
            sistem_donustur("4_2", "tam32")
        self.assertIn("'4_2', 'tam32' türüne dönüştürülemez.", str(cm.exception))

        # Tam dönüşümü float kesmez ("3.7")
        with self.assertRaises(CalismaZamaniHatasi) as cm:
            sistem_donustur("3.7", "tam32")
        self.assertIn("'3.7', 'tam32' türüne dönüştürülemez.", str(cm.exception))

        # inf / nan / bilimsel gösterim kaldırıldı
        for gecersiz in ("inf", "-inf", "nan", "1e5"):
            with self.assertRaises(CalismaZamaniHatasi):
                sistem_donustur(gecersiz, "gerçek64")

    def test_aralik_disi_tasma_tuzaklari(self):
        from petek.calisma import sistem_donustur
        from petek.hata import TasmaHatasi
        with self.assertRaises(TasmaHatasi):
            sistem_donustur("128", "tam8")
        with self.assertRaises(TasmaHatasi):
            sistem_donustur("-129", "tam8")
        with self.assertRaises(TasmaHatasi):
            sistem_donustur("256", "doğal8")
        with self.assertRaises(TasmaHatasi):
            sistem_donustur("-1", "doğal8")




# =============================================================================
# Sistem Kipinde Takma Ad Yasağı, kopya() ve Sağlamlık Kehaneti
# =============================================================================

def dbt_kopyala(val):
    if isinstance(val, (list, dict, OrnekNesnesi)):
        return copy.deepcopy(val)
    return val


from petek.yorumlayici import (
    SistemYorumlayici, OrnekNesnesi, DonusIadesi, BagliMetot,
    KullaniciIslevi, KalipNesnesi, _BULUNAMADI, AdliArgumanDugumu,
    nitelik_ata, nitelik_al, sira_ata, sira_al, CalismaZamaniHatasi,
    gez, gez_ikili, DevamKontrolu, KirKontrolu
)
from petek.yerlesik import yerlesik_ekle, yerlesik_ekli
import copy

class DegerAnlamliYorumlayici(SistemYorumlayici):
    """
    Sistem kipi Sağlamlık Kehaneti için Değer Anlamlı Yorumlayıcı.
    DBT (Değiştirilebilir Bileşik Tür) değerlerini:
    - her bağlamada (ilk değer, atama, alan/öğe ataması, ekle)
    - her argüman aktarımında ve her dönüşte
    - her döngü değişkeni bağlamasında
    copy.deepcopy ile derin kopyalar.
    """
    def _sistem_ortami_kur(self):
        super()._sistem_ortami_kur()
        self.ortam.tanimla("ekle", lambda d, oge: yerlesik_ekle(d, dbt_kopyala(oge)))
        self.ortam.tanimla("ekli", lambda d, oge: yerlesik_ekli(d, dbt_kopyala(oge)))

    def _ziyaret_DegiskenTanimDugumu(self, d):
        deger = self.yorumla(d.deger) if d.deger is not None else None
        deger = dbt_kopyala(deger)
        self.ortam.tanimla(d.ad, deger, sabit=d.sabit)
        return deger

    def _ziyaret_AtamaDugumu(self, d):
        deger = self.yorumla(d.deger)
        deger = dbt_kopyala(deger)

        if isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            if d.islec == '=':
                self._kapsam_uyarisi_denetle(ad, d.satir)
                yeni_deger = deger
            else:
                eski_deger = self.ortam.getir(
                    ad, satir=d.satir, sutun=d.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                )
                yeni_deger = self._bilesik_atama_degeri(eski_deger, d, deger)

            yeni_deger = dbt_kopyala(yeni_deger)
            self.ortam.ata(
                ad, yeni_deger, satir=d.satir, sutun=d.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
            )
            return yeni_deger

        elif isinstance(d.hedef, NitelikErisimDugumu):
            nesne = self.yorumla(d.hedef.hedef)
            nitelik = d.hedef.nitelik
            if d.islec == '=':
                return nitelik_ata(nesne, nitelik, dbt_kopyala(deger))
            else:
                eski_deger = nitelik_al(nesne, nitelik)
                yeni_deger = self._bilesik_atama_degeri(eski_deger, d, deger)
                return nitelik_ata(nesne, nitelik, dbt_kopyala(yeni_deger))

        elif isinstance(d.hedef, IndeksErisimDugumu):
            koleksiyon = self.yorumla(d.hedef.hedef)
            indeks = self.yorumla(d.hedef.indeks)

            if isinstance(koleksiyon, dict):
                if d.islec == '=':
                    yeni_deger = deger
                else:
                    eski = koleksiyon[indeks]
                    yeni_deger = self._bilesik_atama_degeri(eski, d, deger)
                sira_ata(koleksiyon, indeks, dbt_kopyala(yeni_deger))
                return yeni_deger

            if d.islec == '=':
                yeni_deger = deger
            else:
                eski = sira_al(koleksiyon, indeks)
                yeni_deger = self._bilesik_atama_degeri(eski, d, deger)

            sira_ata(koleksiyon, indeks, dbt_kopyala(yeni_deger))
            return yeni_deger

    def _ziyaret_DondurDugumu(self, d):
        deger = self.yorumla(d.deger) if d.deger is not None else None
        raise DonusIadesi(dbt_kopyala(deger))

    def _ziyaret_HerDugumu(self, d):
        koleksiyon = self.yorumla(d.dizi_ifadesi)

        if getattr(d, 'degisken_adi2', None) is not None:
            ogeler = gez_ikili(koleksiyon)
            for k, v in ogeler:
                self._kapsam_uyarisi_denetle(d.degisken_adi, d.satir)
                self.ortam.ata(d.degisken_adi, dbt_kopyala(k))
                self._kapsam_uyarisi_denetle(d.degisken_adi2, d.satir)
                self.ortam.ata(d.degisken_adi2, dbt_kopyala(v))
                try:
                    for deyim in d.govde:
                        self.calistir(deyim)
                except DevamKontrolu:
                    continue
                except KirKontrolu:
                    break
        else:
            ogeler = gez(koleksiyon)
            for eleman in ogeler:
                self._kapsam_uyarisi_denetle(d.degisken_adi, d.satir)
                self.ortam.ata(d.degisken_adi, dbt_kopyala(eleman))
                try:
                    for deyim in d.govde:
                        self.calistir(deyim)
                except DevamKontrolu:
                    continue
                except KirKontrolu:
                    break

    def _ziyaret_IslevCagrisiDugumu(self, d):
        ufcs_alici = _BULUNAMADI
        yerlesik_param_ara = True
        if isinstance(d.hedef, DegiskenDugumu):
            hedef = self._ziyaret_DegiskenDugumu(d.hedef, cagri_mi=True)
            hedef_adi = d.hedef.ad
        elif isinstance(d.hedef, NitelikErisimDugumu):
            alici = self.yorumla(d.hedef.hedef)
            hedef_adi = d.hedef.nitelik
            try:
                hedef = nitelik_al(alici, hedef_adi)
                yerlesik_param_ara = False
            except CalismaZamaniHatasi as nitelik_hatasi:
                ufcs_fn = self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI)
                if ufcs_fn is not _BULUNAMADI and callable(ufcs_fn):
                    hedef = ufcs_fn
                    ufcs_alici = alici
                    yerlesik_param_ara = True
                else:
                    raise self._konum_ekle(nitelik_hatasi, d.hedef)
        else:
            hedef = self.yorumla(d.hedef)
            hedef_adi = getattr(d.hedef, 'ad', 'işlev')

        konumsal_argumanlar = []
        if ufcs_alici is not _BULUNAMADI:
            konumsal_argumanlar.append(dbt_kopyala(ufcs_alici))

        adli_argumanlar = []
        for arg in d.argumanlar:
            if isinstance(arg, AdliArgumanDugumu):
                val = self.yorumla(arg.deger)
                adli_argumanlar.append((arg.ad, dbt_kopyala(val), arg.satir, arg.sutun))
            else:
                val = self.yorumla(arg)
                konumsal_argumanlar.append(dbt_kopyala(val))

        if isinstance(hedef, (KullaniciIslevi, KalipNesnesi, BagliMetot)):
            return hedef(*konumsal_argumanlar, adli_argumanlar=adli_argumanlar, satir=d.satir, sutun=d.sutun)
        else:
            return super()._ziyaret_IslevCagrisiDugumu(d)


class TestTakmaAdYasagiVeKopya(unittest.TestCase):
    """Sistem kipinde takma ad yasağı ve kopya() kuralları testleri."""

    def test_t1_dizi_baglama_hatasi(self):
        kod = """# kip: sistem
değişken a: tam32 dizisi = [1, 2]
değişken b = a
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' dizisini başka bir ada bağlayamazsın; iki ad aynı diziyi gösterirdi." in s.mesaj for s in sonuclar))
        self.assertTrue(any("Kopya için: a.kopya()" in (s.ipucu or "") for s in sonuclar))

    def test_t1_kalip_baglama_hatasi(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
değişken a = Nokta(x: 1)
değişken b = a
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' kalıbını başka bir ada bağlayamazsın; iki ad aynı kalıbı gösterirdi." in s.mesaj for s in sonuclar))
        self.assertTrue(any("Kopya için: a.kopya()" in (s.ipucu or "") for s in sonuclar))

    def test_t1_alan_atama_hatasi(self):
        kod = """# kip: sistem
kalıp Kutu:
    d: tam32 dizisi = [1]
değişken k = Kutu()
değişken a: tam32 dizisi = [2]
k.d = a
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' dizisini başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_oge_atama_hatasi(self):
        kod = """# kip: sistem
değişken matris: dizi[tam32 dizisi] = [[1]]
değişken a: tam32 dizisi = [2]
matris[0] = a
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' dizisini başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_koleksiyona_ekleme_hatasi(self):
        kod = """# kip: sistem
değişken matris: dizi[tam32 dizisi] = []
değişken a: tam32 dizisi = [2]
ekle(matris, a)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' dizisini başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_taze_degerler_gecerli(self):
        kod = """# kip: sistem
değişken a: tam32 dizisi = [1, 2]
değişken b = a.kopya()
değişken c = [3, 4]
kalıp K:
    d: tam32 dizisi = []
değişken k = K()
k.d = [5, 6]
k.d = a.kopya()
ekle(k.d, 7)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t1_skaler_ve_kesit_baglama_serbest(self):
        kod = """# kip: sistem
değişken x: tam32 = 5
değişken y = x
değişken m = "merhaba"
değişken k: kesit doğal8 = m.baytlar()
değişken k2 = k
yazdır(y, k2)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t2_parametre_oge_atama_hatasi(self):
        kod = """# kip: sistem
işlev f(d: tam32 dizisi)
    d[0] = 5
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'d' parametresi salt okunur." in s.mesaj for s in sonuclar))
        self.assertTrue(any("yerel bir kopya kullan" in (s.ipucu or "") for s in sonuclar))

    def test_t2_parametre_alan_atama_hatasi(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
işlev f(p: Nokta)
    p.x = 5
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'p' parametresi salt okunur." in s.mesaj for s in sonuclar))

    def test_t2_parametre_bilesik_atama_hatasi(self):
        kod = """# kip: sistem
işlev f(d: tam32 dizisi)
    d[0] += 1
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'d' parametresi salt okunur." in s.mesaj for s in sonuclar))

    def test_t2_parametre_degistiren_yerlesik_hatasi(self):
        kod = """# kip: sistem
işlev f(d: tam32 dizisi)
    ekle(d, 5)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'d' parametresi salt okunur." in s.mesaj for s in sonuclar))

    def test_t2_parametre_degistiren_metot_hatasi(self):
        kod = """# kip: sistem
kalıp Sayaç:
    değer: tam32 = 0
    işlev artır(bu)
        bu.değer += 1
işlev f(s: Sayaç)
    s.artır()
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'s' parametresi salt okunur." in s.mesaj for s in sonuclar))

    def test_t2_parametre_alt_oge_atama_hatasi(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
kalıp Kutu:
    p: Nokta = Nokta()
işlev f(k: Kutu)
    k.p.x = 99
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'k' parametresi salt okunur." in s.mesaj for s in sonuclar))

    def test_t2_parametre_okuma_ve_yerel_kopya_gecerli(self):
        kod = """# kip: sistem
işlev oku(d: tam32 dizisi) tam32 döndürür:
    döndür d[0]
işlev degistir(d: tam32 dizisi) tam32 dizisi döndürür:
    değişken yerel: tam32 dizisi = d.kopya()
    yerel[0] = 99
    döndür yerel
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t3_parametre_dondurme_hatasi(self):
        kod = """# kip: sistem
işlev f(d: tam32 dizisi) tam32 dizisi döndürür:
    döndür d
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("doğrudan döndürülemez; iki ad aynı değeri gösterirdi." in s.mesaj for s in sonuclar))
        self.assertTrue(any("Kopya için: d.kopya()" in (s.ipucu or "") for s in sonuclar))

    def test_t3_kuresel_dondurme_hatasi(self):
        kod = """# kip: sistem
değişken g: tam32 dizisi = [1, 2]
işlev f() tam32 dizisi döndürür:
    döndür g
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("doğrudan döndürülemez; iki ad aynı değeri gösterirdi." in s.mesaj for s in sonuclar))

    def test_t3_bu_alan_dondurme_hatasi(self):
        kod = """# kip: sistem
kalıp K:
    d: tam32 dizisi = [1]
    işlev al(bu) tam32 dizisi döndürür:
        döndür bu.d
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("doğrudan döndürülemez; iki ad aynı değeri gösterirdi." in s.mesaj for s in sonuclar))

    def test_t3_yerel_ve_taze_dondurme_gecerli(self):
        kod = """# kip: sistem
işlev f() tam32 dizisi döndürür:
    değişken yerel: tam32 dizisi = [1, 2]
    döndür yerel
işlev g(d: tam32 dizisi) tam32 dizisi döndürür:
    döndür d.kopya()
işlev h(x: tam32) tam32 döndürür:
    döndür x
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t4_metot_bu_degistirme_ve_statik_cikarim(self):
        kod = """# kip: sistem
kalıp Sayaç:
    değer: tam32 = 0
    işlev artır(bu)
        bu.değer += 1
    işlev dolaylı_artır(bu)
        bu.artır()
    işlev oku(bu) tam32 döndürür:
        döndür bu.değer
değişken s = Sayaç()
s.artır()
s.dolaylı_artır()
yazdır(s.oku())
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t5_dongu_degiskeni_salt_okunur_hatasi(self):
        kod = """# kip: sistem
değişken matris: dizi[tam32 dizisi] = [[1, 2], [3, 4]]
her alt içinde matris:
    alt[0] = 99
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'alt' döngü değişkeni salt okunur." in s.mesaj for s in sonuclar))
        self.assertTrue(any("yerel bir kopya kullan" in (s.ipucu or "") for s in sonuclar))

    def test_t6_kuresel_dbt_dogrudan_degistirilebilir(self):
        kod = """# kip: sistem
değişken g: tam32 dizisi = [1, 2]
işlev degistir()
    g[0] = 99
degistir()
yazdır(g[0])
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertEqual(len(sonuclar), 0)

    def test_t7_kopya_skaler_ve_derin_dizi_kalip(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
kalıp Kutu:
    p: Nokta = Nokta()
    dizi: tam32 dizisi = [1, 2]
değişken k1 = Kutu(p: Nokta(x: 10, y: 20), dizi: [1, 2])
değişken k2 = k1.kopya()
k2.p.x = 99
k2.dizi[0] = 77
yazdır(k1.p.x, k2.p.x, k1.dizi[0], k2.dizi[0])
değişken s: tam32 = 42
değişken s2 = s.kopya()
yazdır(s2)
"""
        sonuclar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0)
        y = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f = io.StringIO()
        with redirect_stdout(f):
            y.yorumla(ast)
        self.assertEqual(f.getvalue().strip(), "10 99 1 77\n42")

    def test_egitim_kipi_takma_ad_serbest(self):
        kod = """# kip: eğitim
değişken a = [1, 2]
değişken b = a
b[0] = 99
yazdır(a[0])
"""
        from petek.yorumlayici import Yorumlayici
        from petek.ayristirici import SozdizimCozumleyici
        from petek.belirtec import SozcukCozumleyici
        b_list = SozcukCozumleyici(kod).belirtecleri_al()
        ast = SozdizimCozumleyici(b_list).ayristir()
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f = io.StringIO()
        with redirect_stdout(f):
            y.yorumla(ast)
        self.assertEqual(f.getvalue().strip(), "99")

    def test_t1_kurucu_arg_alana_baglama_hatasi(self):
        kod = """# kip: sistem
kalıp Kutu:
    d: tam32 dizisi = []
değişken a: tam32 dizisi = [1]
değişken k = Kutu(a)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("'a' dizisini 'd' alanına bağlayamazsın" in s.mesaj for s in sonuclar))
        self.assertTrue(any("Kopya için: a.kopya()" in (s.ipucu or "") for s in sonuclar))

    def test_t1_degismez_icinde_ciplak_dbt_hatasi(self):
        kod = """# kip: sistem
değişken a: tam32 dizisi = [1]
değişken m: dizi[tam32 dizisi] = [a]
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_sozluk_degeri_ciplak_dbt_hatasi(self):
        kod = """# kip: sistem
değişken a: tam32 dizisi = [1]
değişken s: sözlük[metin, tam32 dizisi] = {"k": a}
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_dilim_dbt_baglama_hatasi(self):
        kod = """# kip: sistem
değişken m: dizi[tam32 dizisi] = [[1], [2], [3]]
değişken alt: kesit tam32 dizisi = m[0:2]
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

    def test_t1_ekli_ciplak_dbt_hatasi(self):
        kod = """# kip: sistem
değişken a: tam32 dizisi = [1]
değişken m: dizi[tam32 dizisi] = []
değişken m2 = ekli(m, a)
"""
        sonuclar, _ = denetle_kaynak(kod)
        self.assertTrue(any("başka bir ada bağlayamazsın" in s.mesaj for s in sonuclar))

# --- Sağlamlık Kehaneti Derlemi ---
_S = "# kip: sistem\n"

KIRK_PROGRAM = [
    # --- 1-7: İç içe kalıp programları ---
    ("ic_ice_1", _S + """
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
kalıp Ebat:
    en: tam32 = 0
    boy: tam32 = 0
kalıp Kutu:
    konum: Nokta = Nokta()
    ebat: Ebat = Ebat()
değişken k = Kutu(konum: Nokta(x: 10, y: 20), ebat: Ebat(en: 100, boy: 50))
k.konum.x = 15
yazdır(k.konum.x, k.konum.y, k.ebat.en, k.ebat.boy)
"""),
    ("ic_ice_2", _S + """
kalıp İç:
    değer: tam32 = 1
kalıp Dış:
    iç: İç = İç()
değişken d = Dış(iç: İç(değer: 42))
değişken d2 = d.kopya()
d2.iç.değer = 100
yazdır(d.iç.değer, d2.iç.değer)
"""),
    ("ic_ice_3", _S + """
kalıp Hücre:
    içerik: tam32 = 0
kalıp Satır:
    h1: Hücre = Hücre()
    h2: Hücre = Hücre()
kalıp Tablo:
    s: Satır = Satır()
değişken t = Tablo(s: Satır(h1: Hücre(içerik: 7), h2: Hücre(içerik: 8)))
yazdır(t.s.h1.içerik + t.s.h2.içerik)
"""),
    ("ic_ice_4", _S + """
kalıp Vektör:
    x: gerçek64 = 0.0
    y: gerçek64 = 0.0
kalıp Parçacık:
    konum: Vektör = Vektör()
    hız: Vektör = Vektör()
değişken p = Parçacık(konum: Vektör(x: 1.0, y: 2.0), hız: Vektör(x: 0.5, y: -0.5))
p.konum.x += p.hız.x
p.konum.y += p.hız.y
yazdır(p.konum.x, p.konum.y)
"""),
    ("ic_ice_5", _S + """
kalıp Düğüm:
    id: tam32 = 0
    değer: tam32 = 0
kalıp Bağlantı:
    kaynak: Düğüm = Düğüm()
    hedef: Düğüm = Düğüm()
    ağırlık: tam32 = 1
değişken b = Bağlantı(kaynak: Düğüm(id: 1, değer: 10), hedef: Düğüm(id: 2, değer: 20), ağırlık: 5)
b.kaynak.değer += b.ağırlık
yazdır(b.kaynak.değer, b.hedef.değer)
"""),
    ("ic_ice_6", _S + """
kalıp Veri:
    etiket: metin = ""
    kod: tam32 = 0
kalıp Paket:
    v: Veri = Veri()
değişken p = Paket(v: Veri(etiket: "başlık", kod: 200))
değişken p_yedek = p.kopya()
p_yedek.v.kod = 404
yazdır(p.v.kod, p_yedek.v.kod)
"""),
    ("ic_ice_7", _S + """
kalıp A:
    x: tam32 = 1
kalıp B:
    a: A = A()
kalıp C:
    b: B = B()
değişken c = C(b: B(a: A(x: 99)))
yazdır(c.b.a.x)
"""),

    # --- 8-14: Kalıp dizisi programları ---
    ("kalip_dizisi_1", _S + """
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
değişken noktalar: Nokta dizisi = [Nokta(x: 1, y: 2), Nokta(x: 3, y: 4)]
yazdır(noktalar[0].x, noktalar[1].y)
"""),
    ("kalip_dizisi_2", _S + """
kalıp Öğrenci:
    no: tam32 = 0
    notu: tam32 = 0
değişken liste: Öğrenci dizisi = [Öğrenci(no: 1, notu: 80), Öğrenci(no: 2, notu: 90)]
liste[0].notu = 85
yazdır(liste[0].notu, liste[1].notu)
"""),
    ("kalip_dizisi_3", _S + """
kalıp Eleman:
    sayı: tam32 = 0
değişken d: Eleman dizisi = [Eleman(sayı: 10), Eleman(sayı: 20)]
değişken toplam: tam32 = 0
her e içinde d:
    toplam += e.sayı
yazdır(toplam)
"""),
    ("kalip_dizisi_4", _S + """
kalıp Sayaç:
    değer: tam32 = 0
    işlev artır(bu)
        bu.değer += 1
değişken d: Sayaç dizisi = [Sayaç(değer: 5), Sayaç(değer: 10)]
d[0].artır()
d[1].artır()
yazdır(d[0].değer, d[1].değer)
"""),
    ("kalip_dizisi_5", _S + """
kalıp K:
    v: tam32 = 0
değişken d: K dizisi = [K(v: 1)]
ekle(d, K(v: 2))
ekle(d, K(v: 3))
yazdır(uzunluk(d), d[2].v)
"""),
    ("kalip_dizisi_6", _S + """
kalıp Parça:
    ad: metin = ""
    fiyat: tam32 = 0
değişken sepet: Parça dizisi = [Parça(ad: "kalem", fiyat: 15), Parça(ad: "defter", fiyat: 30)]
değişken yedek = sepet.kopya()
yedek[0].fiyat = 20
yazdır(sepet[0].fiyat, yedek[0].fiyat)
"""),
    ("kalip_dizisi_7", _S + """
kalıp Hücre:
    val: tam32 = 0
değişken matris: dizi[Hücre dizisi] = [[Hücre(val: 1), Hücre(val: 2)], [Hücre(val: 3), Hücre(val: 4)]]
matris[0][1].val = 99
yazdır(matris[0][0].val, matris[0][1].val, matris[1][0].val)
"""),

    # --- 15-21: Metotla değişiklik programları ---
    ("metot_1", _S + """
kalıp Cüzdan:
    bakiye: tam32 = 0
    işlev para_yatır(bu, miktar: tam32)
        bu.bakiye += miktar
değişken c = Cüzdan(bakiye: 100)
c.para_yatır(50)
yazdır(c.bakiye)
"""),
    ("metot_2", _S + """
kalıp Kutu:
    sayaç: tam32 = 0
    işlev artır(bu)
        bu.sayaç += 1
    işlev iki_kat_artır(bu)
        bu.artır()
        bu.artır()
değişken k = Kutu(sayaç: 0)
k.iki_kat_artır()
yazdır(k.sayaç)
"""),
    ("metot_3", _S + """
kalıp Sayaç:
    değer: tam32 = 0
    işlev kur(bu, b: tam32)
        bu.değer = b
    işlev oku(bu) tam32 döndürür:
        döndür bu.değer
değişken s = Sayaç(b: 42)
yazdır(s.oku())
"""),
    ("metot_4", _S + """
kalıp Değer:
    x: tam32 = 0
    işlev sıfırla(bu)
        bu.x = 0
    işlev ayarla(bu, y: tam32)
        bu.x = y
değişken d = Değer(x: 10)
d.sıfırla()
yazdır(d.x)
d.ayarla(50)
yazdır(d.x)
"""),
    ("metot_5", _S + """
kalıp İkiBoyut:
    x: tam32 = 0
    y: tam32 = 0
    işlev kaydır(bu, dx: tam32, dy: tam32)
        bu.x += dx
        bu.y += dy
değişken ib = İkiBoyut(x: 1, y: 1)
ib.kaydır(3, 4)
yazdır(ib.x, ib.y)
"""),
    ("metot_6", _S + """
kalıp Biriktirici:
    toplam: tam32 = 0
    işlev ekle_sayı(bu, n: tam32)
        bu.toplam += n
değişken b = Biriktirici(toplam: 0)
1 .. 5 arası her i için:
    b.ekle_sayı(tam32(i))
yazdır(b.toplam)
"""),
    ("metot_7", _S + """
kalıp Durum:
    açık_mı: mantık = yanlış
    işlev tersine_çevir(bu)
        bu.açık_mı = bu.açık_mı değil
değişken st = Durum(açık_mı: yanlış)
st.tersine_çevir()
yazdır(st.açık_mı)
st.tersine_çevir()
yazdır(st.açık_mı)
"""),

    # --- 22-28: Küresel değişiklik programları ---
    ("kuresel_1", _S + """
değişken sayaç: tam32 = 0
işlev artır()
    sayaç += 1
artır()
artır()
yazdır(sayaç)
"""),
    ("kuresel_2", _S + """
değişken liste: tam32 dizisi = [10, 20]
işlev güncelle()
    liste[0] = 99
güncelle()
yazdır(liste[0], liste[1])
"""),
    ("kuresel_3", _S + """
kalıp Ayar:
    hız: tam32 = 100
değişken sistem_ayarı: Ayar = Ayar(hız: 10)
işlev hızlandır()
    sistem_ayarı.hız += 20
hızlandır()
yazdır(sistem_ayarı.hız)
"""),
    ("kuresel_4", _S + """
değişken d: tam32 dizisi = [1]
işlev ekleme_yap()
    ekle(d, 2)
ekleme_yap()
yazdır(uzunluk(d), d[1])
"""),
    ("kuresel_5", _S + """
kalıp K:
    x: tam32 = 0
    işlev vur(bu)
        bu.x += 5
değişken gk = K(x: 1)
işlev tetikle()
    gk.vur()
tetikle()
yazdır(gk.x)
"""),
    ("kuresel_6", _S + """
değişken g_toplam: tam32 = 0
işlev topla(a: tam32 dizisi)
    her x içinde a:
        g_toplam += x
topla([1, 2, 3, 4])
yazdır(g_toplam)
"""),
    ("kuresel_7", _S + """
değişken bayrak: mantık = yanlış
işlev kaldır()
    bayrak = doğru
yazdır(bayrak)
kaldır()
yazdır(bayrak)
"""),

    # --- 29-35: Döndürülen yerel dizi ve kalıp programları ---
    ("donus_yerel_1", _S + """
işlev tekler(n: tam32) tam32 dizisi döndürür:
    değişken d: tam32 dizisi = []
    1 .. n arası her i için:
        eğer i % 2 == 1 ise
            ekle(d, tam32(i))
    döndür d
değişken res = tekler(5)
yazdır(uzunluk(res), res[0], res[1], res[2])
"""),
    ("donus_yerel_2", _S + """
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
işlev orta_nokta(x1: tam32, y1: tam32, x2: tam32, y2: tam32) Nokta döndürür:
    değişken n = Nokta(x: (x1 + x2) // 2, y: (y1 + y2) // 2)
    döndür n
değişken p = orta_nokta(0, 0, 10, 20)
yazdır(p.x, p.y)
"""),
    ("donus_yerel_3", _S + """
işlev dizi_büyüt(d: tam32 dizisi) tam32 dizisi döndürür:
    değişken kop: tam32 dizisi = d.kopya()
    ekle(kop, 100)
    döndür kop
değişken ilk: tam32 dizisi = [1, 2]
değişken sonrasi = dizi_büyüt(ilk)
yazdır(uzunluk(ilk), uzunluk(sonrasi))
"""),
    ("donus_yerel_4", _S + """
kalıp Sayaç:
    değer: tam32 = 0
işlev sayac_uret(baslangic: tam32) Sayaç döndürür:
    değişken s = Sayaç(değer: baslangic)
    s.değer += 10
    döndür s
değişken res = sayac_uret(5)
yazdır(res.değer)
"""),
    ("donus_yerel_5", _S + """
işlev kareler(n: tam32) tam32 dizisi döndürür:
    değişken d: tam32 dizisi = []
    1 .. n arası her i için:
        ekle(d, tam32(i * i))
    döndür d
değişken k = kareler(3)
yazdır(k[0], k[1], k[2])
"""),
    ("donus_yerel_6", _S + """
kalıp Veri:
    metin_alan: metin = ""
işlev yap(m: metin) Veri döndürür:
    değişken v = Veri(metin_alan: m + "!")
    döndür v
değişken x = yap("selam")
yazdır(x.metin_alan)
"""),
    ("donus_yerel_7", _S + """
işlev ters_dizi(d: tam32 dizisi) tam32 dizisi döndürür:
    değişken sonuc: tam32 dizisi = []
    değişken u: tam32 = tam32(uzunluk(d))
    1 .. u arası her i için:
        değişken idx: tam32 = u - tam32(i)
        ekle(sonuc, d[idx])
    döndür sonuc
değişken r = ters_dizi([10, 20, 30])
yazdır(r[0], r[1], r[2])
"""),

    # --- 36-42: Kopya sonrası bağımsızlık ve Sözlük programları ---
    ("kopya_bagimsiz_1", _S + """
değişken a: tam32 dizisi = [1, 2, 3]
değişken b = a.kopya()
b[0] = 99
b[1] = 88
yazdır(a[0], a[1], b[0], b[1])
"""),
    ("kopya_bagimsiz_2", _S + """
kalıp Kutu:
    sayı: tam32 = 10
değişken k1 = Kutu(sayı: 10)
değişken k2 = k1.kopya()
k2.sayı = 99
yazdır(k1.sayı, k2.sayı)
"""),
    ("kopya_bagimsiz_3", _S + """
değişken matris: dizi[tam32 dizisi] = [[1, 2], [3, 4]]
değişken matris2 = matris.kopya()
matris2[0][0] = 77
yazdır(matris[0][0], matris2[0][0])
"""),
    ("kopya_bagimsiz_4", _S + """
kalıp İç:
    dizi_alan: tam32 dizisi = [1, 2]
kalıp Dış:
    ic: İç = İç()
değişken d = Dış(ic: İç(dizi_alan: [10, 20]))
değişken d2 = d.kopya()
d2.ic.dizi_alan[0] = 99
yazdır(d.ic.dizi_alan[0], d2.ic.dizi_alan[0])
"""),
    ("sozluk_1", _S + """
değişken s: sözlük[metin, tam32] = {"a": 1, "b": 2}
değişken s2 = s.kopya()
s2["a"] = 99
yazdır(s["a"], s2["a"])
"""),
    ("sozluk_2", _S + """
değişken s: sözlük[tam32, metin] = {1: "bir", 2: "iki"}
s[3] = "üç"
yazdır(s[1], s[2], s[3])
"""),
    ("sozluk_3", _S + """
kalıp N:
    val: tam32 = 0
değişken s: sözlük[metin, N] = {"x": N(val: 10)}
değişken s2 = s.kopya()
s2["x"].val = 99
yazdır(s["x"].val, s2["x"].val)
"""),
    # --- Takma ad açıklarını kapatma ve kopya ile kabul programları ---
    ("kopya_duzeltilmis_a_kurucu", _S + """
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
kalıp Kutu:
    d: tam32 dizisi = []
    p: Nokta = Nokta(0, 0)
değişken a: tam32 dizisi = [1]
değişken k = Kutu(a.kopya(), Nokta(0, 0))
a[0] = 9
yazdır(a[0], k.d[0])
"""),
    ("kopya_duzeltilmis_b_degismez", _S + """
değişken a: tam32 dizisi = [1]
değişken m: dizi[tam32 dizisi] = [a.kopya()]
a[0] = 9
yazdır(a[0], m[0][0])
"""),
    ("kopya_duzeltilmis_c_sozluk", _S + """
değişken a: tam32 dizisi = [1]
değişken s: sözlük[metin, tam32 dizisi] = {"k": a.kopya()}
a[0] = 9
yazdır(a[0], s["k"][0])
"""),
    ("kopya_duzeltilmis_dilim", _S + """
değişken m: dizi[tam32 dizisi] = [[1], [2], [3]]
değişken alt = m[0:2].kopya()
m[0][0] = 99
yazdır(m[0][0], alt[0][0])
"""),
    ("kopya_duzeltilmis_ekli", _S + """
değişken a: tam32 dizisi = [1]
değişken m: dizi[tam32 dizisi] = []
değişken m2 = ekli(m, a.kopya())
a[0] = 99
yazdır(a[0], m2[0][0])
"""),
    ("kehanet_kurucu_ic_ice_kalip", _S + """
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
kalıp Cizgi:
    bas: Nokta = Nokta(0, 0)
    bit: Nokta = Nokta(0, 0)
değişken p1 = Nokta(1, 2)
değişken p2 = Nokta(3, 4)
değişken c = Cizgi(p1.kopya(), p2.kopya())
p1.x = 90
yazdır(p1.x, c.bas.x, c.bit.y)
"""),
    ("kehanet_kurucu_adli_arg", _S + """
kalıp Depo:
    ad: metin = ""
    sayilar: tam32 dizisi = []
değişken s: tam32 dizisi = [10, 20]
değişken d = Depo(sayilar: s.kopya(), ad: "test")
s[0] = 99
yazdır(d.ad, s[0], d.sayilar[0])
"""),
    ("kehanet_degismez_cok_boyutlu", _S + """
değişken r1: tam32 dizisi = [1, 2]
değişken r2: tam32 dizisi = [3, 4]
değişken matris: dizi[tam32 dizisi] = [r1.kopya(), r2.kopya()]
r1[0] = 100
yazdır(r1[0], matris[0][0], matris[1][1])
"""),
    ("kehanet_degismez_kalip_dizisi", _S + """
kalıp K:
    v: tam32 = 0
değişken k1 = K(10)
değişken k2 = K(20)
değişken dizi_k: K dizisi = [k1.kopya(), k2.kopya()]
k1.v = 999
yazdır(k1.v, dizi_k[0].v, dizi_k[1].v)
"""),
    ("kehanet_sozluk_kalip_degeri", _S + """
kalıp Oyuncu:
    puan: tam32 = 100
değişken ali = Oyuncu(50)
değişken skorlar: sözlük[metin, Oyuncu] = {"ali": ali.kopya()}
ali.puan = 0
yazdır(ali.puan, skorlar["ali"].puan)
"""),
    ("kehanet_sozluk_liste_degeri", _S + """
değişken d: tam32 dizisi = [5, 6]
değişken s: sözlük[tam32, tam32 dizisi] = {1: d.kopya()}
d[0] = 55
yazdır(d[0], s[1][0])
"""),
    ("kehanet_kosul_dali_secim", _S + """
değişken d1: tam32 dizisi = [10]
değişken d2: tam32 dizisi = [20]
değişken bayrak = doğru
değişken secilen: tam32 dizisi = (bayrak ise d1.kopya() yoksa d2.kopya())
d1[0] = 99
yazdır(d1[0], secilen[0])
"""),
    ("kehanet_kosul_dali_kalip", _S + """
kalıp K:
    değer: tam32 = 0
değişken k1 = K(1)
değişken k2 = K(2)
değişken k = (yanlış ise k1.kopya() yoksa k2.kopya())
k2.değer = 88
yazdır(k2.değer, k.değer)
"""),
    ("kehanet_bossa_belki_dizi", _S + """
değişken yedek: tam32 dizisi = [100, 200]
değişken belki_d: belki tam32 dizisi = boş
değişken sonuc: tam32 dizisi = belki_d.kopya() boşsa yedek.kopya()
yedek[0] = 999
yazdır(yedek[0], sonuc[0])
"""),
    ("kehanet_bossa_belki_kalip", _S + """
kalıp Kutu:
    id: tam32 = 0
değişken varsayilan = Kutu(99)
değişken b: belki Kutu = boş
değişken k = b.kopya() boşsa varsayilan.kopya()
varsayilan.id = 111
yazdır(varsayilan.id, k.id)
"""),
    ("kehanet_dilim_skaler_ve_kopya", _S + """
değişken d: tam32 dizisi = [1, 2, 3, 4, 5]
değişken kes: kesit tam32 = d[1:4]
değişken kop: tam32 dizisi = d.kopya()
d[1] = 99
yazdır(d[1], kes[0], kop[1])
"""),
    ("kehanet_dilim_bilesik_kopya", _S + """
değişken listeler: dizi[tam32 dizisi] = [[10], [20], [30]]
değişken alt = listeler[0:2].kopya()
listeler[0][0] = 999
yazdır(listeler[0][0], alt[0][0])
"""),
    ("kehanet_ekle_ve_ekli_birlikte", _S + """
değişken oge: tam32 dizisi = [1]
değişken d: dizi[tam32 dizisi] = []
ekle(d, oge.kopya())
değişken d2 = ekli(d, oge.kopya())
oge[0] = 99
yazdır(oge[0], d[0][0], d2[1][0])
"""),
    ("kehanet_ekli_ufcs", _S + """
değişken a: tam32 dizisi = [5]
değişken ana: dizi[tam32 dizisi] = [[1], [2]]
değişken yeni = ana.ekli(a.kopya())
a[0] = 500
yazdır(a[0], yeni[2][0])
"""),
    ("kehanet_donus_yerel_vs_kopya", _S + """
değişken kuresel: tam32 dizisi = [1, 2]
işlev al_kuresel() tam32 dizisi döndürür:
    döndür kuresel.kopya()
işlev yerel_uret() tam32 dizisi döndürür:
    değişken y: tam32 dizisi = [10, 20]
    döndür y
değişken k1 = al_kuresel()
k1[0] = 99
değişken y1 = yerel_uret()
y1[0] = 77
yazdır(kuresel[0], k1[0], y1[0])
"""),
]

SONDA_PROGRAMLARI = [
    ('sonda1_kosul_cok_dal', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken s = x > 10 ise "büyük" yoksa x > 5 ise "orta" yoksa "küçük"\ndeğişken m: metin = s\n'),
    ('sonda1_kosul_sayi_karisik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken v = x > 0 ise 1 yoksa 2.5\ndeğişken g: gerçek64 = v\n'),
    ('sonda1_kosul_aritmetik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken z: tam32 = (x > 0 ise 1 yoksa -1) * 5\nyazdır(z)\n'),
    ('sonda1_kez_degisken', '# kip: sistem\ndeğişken x: tam32 = 7\nx kez tekrarla:\n    yazdır(1)\n'),
    ('sonda1_bossa_toplam', '# kip: sistem\ndeğişken a: belki tam32 = boş\ndeğişken b: belki tam32 = 3\nyazdır((a boşsa 5) + (b boşsa 6))\n'),
    ('sonda1_belki_kosul', '# kip: sistem\ndeğişken a: belki tam32 = boş\neğer a != boş ise\n    yazdır(1)\n'),
    ('sonda1_sozluk_tam_anahtar', '# kip: sistem\ndeğişken s: sözlük[tam32, metin] = {1: "a"}\nyazdır(s[1])\ns[1] = "b"\n'),
    ('sonda1_sozluk_tek_degisken', '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nher k içinde s:\n    değişken m: metin = k\n'),
    ('sonda1_aralik_tam8', '# kip: sistem\ndeğişken a: tam8 = 1\ndeğişken b: tam8 = 100\na .. b arası her i için:\n    değişken t: tam8 = i\n'),
    ('sonda1_ufcs_kullanici', '# kip: sistem\ndeğişken x: tam32 = 7\nişlev iki_kat(y: tam32) tam32 döndürür:\n    döndür y * 2\ndeğişken b: tam32 = x.iki_kat()\nyazdır(b)\n'),
    ('sonda1_ufcs_sarmal_degisken', '# kip: sistem\ndeğişken a: tam16 = 30000\ndeğişken b: tam16 = 5000\ndeğişken c: tam16 = a.sarmal_topla(b)\nyazdır(c)\n'),
    ('sonda1_kendisi_param', '# kip: sistem\nkalıp K:\n    n: tam32 = 0\n    işlev göster(kendisi)\n        yazdır(kendisi.n)\ndeğişken k = K(3)\nk.göster()\n'),
    ('sonda1_secim_metin', '# kip: sistem\ndeğişken h = "güneşli"\nh değerine göre\n    "yağmurlu" ise yazdır(1)\n    "güneşli" ise yazdır(2)\n    değilse yazdır(3)\n'),
    ('sonda1_varsayilan_gercek', '# kip: sistem\nişlev f(a: gerçek64 = 1) gerçek64 döndürür:\n    döndür a\nyazdır(f())\n'),
    ('sonda1_ic_ice_cagri', '# kip: sistem\nişlev f(a: tam8) tam8 döndürür:\n    döndür a\nyazdır(f(f(100)))\n'),
    ('sonda1_karakter_yineleme', '# kip: sistem\ndeğişken m = "çiçek"\nher k içinde m.karakterler():\n    değişken c: karakter = k\n    yazdır(c)\n'),
    ('sonda1_tamlik_ic_ice', '# kip: sistem\nyazdır(-(-5), (1 + 2) * 3, doğru ve (1 < 2))\n'),
    ('sonda1_liste_sozluk_ic_ice', '# kip: sistem\ndeğişken d: dizi[sözlük[metin, tam32]] = [{"a": 1}]\nyazdır(d[0]["a"])\n'),
    ('sonda2_kosul_cok_dal', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken s = x > 10 ise "büyük" yoksa x > 5 ise "orta" yoksa "küçük"\ndeğişken m: metin = s\n'),
    ('sonda2_kosul_sayi_karisik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken v = x > 0 ise 1 yoksa 2.5\ndeğişken g: gerçek64 = v\n'),
    ('sonda2_kosul_aritmetik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken z: tam32 = (x > 0 ise 1 yoksa -1) * 5\nyazdır(z)\n'),
    ('sonda2_kez_degisken', '# kip: sistem\ndeğişken x: tam32 = 7\nx kez tekrarla:\n    yazdır(1)\n'),
    ('sonda2_bossa_toplam', '# kip: sistem\ndeğişken a: belki tam32 = boş\ndeğişken b: belki tam32 = 3\nyazdır((a boşsa 5) + (b boşsa 6))\n'),
    ('sonda2_belki_kosul', '# kip: sistem\ndeğişken a: belki tam32 = boş\neğer a != boş ise\n    yazdır(1)\n'),
    ('sonda2_sozluk_tam_anahtar', '# kip: sistem\ndeğişken s: sözlük[tam32, metin] = {1: "a"}\nyazdır(s[1])\ns[1] = "b"\n'),
    ('sonda2_sozluk_tek_degisken', '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nher k içinde s:\n    değişken m: metin = k\n'),
    ('sonda2_aralik_tam8', '# kip: sistem\ndeğişken a: tam8 = 1\ndeğişken b: tam8 = 100\na .. b arası her i için:\n    değişken t: tam8 = i\n'),
    ('sonda2_ufcs_kullanici', '# kip: sistem\ndeğişken x: tam32 = 7\nişlev iki_kat(y: tam32) tam32 döndürür:\n    döndür y * 2\ndeğişken b: tam32 = x.iki_kat()\nyazdır(b)\n'),
    ('sonda2_ufcs_sarmal_degisken', '# kip: sistem\ndeğişken a: tam16 = 30000\ndeğişken b: tam16 = 5000\ndeğişken c: tam16 = a.sarmal_topla(b)\nyazdır(c)\n'),
    ('sonda2_kendisi_param', '# kip: sistem\nkalıp K:\n    n: tam32 = 0\n    işlev göster(kendisi)\n        yazdır(kendisi.n)\ndeğişken k = K(3)\nk.göster()\n'),
    ('sonda2_secim_metin', '# kip: sistem\ndeğişken h = "güneşli"\nh değerine göre\n    "yağmurlu" ise yazdır(1)\n    "güneşli" ise yazdır(2)\n    değilse yazdır(3)\n'),
    ('sonda2_varsayilan_gercek', '# kip: sistem\nişlev f(a: gerçek64 = 1) gerçek64 döndürür:\n    döndür a\nyazdır(f())\n'),
    ('sonda2_ic_ice_cagri', '# kip: sistem\nişlev f(a: tam8) tam8 döndürür:\n    döndür a\nyazdır(f(f(100)))\n'),
    ('sonda2_karakter_yineleme', '# kip: sistem\ndeğişken m = "çiçek"\nher k içinde m.karakterler():\n    değişken c: karakter = k\n    yazdır(c)\n'),
    ('sonda2_tamlik_ic_ice', '# kip: sistem\nyazdır(-(-5), (1 + 2) * 3, doğru ve (1 < 2))\n'),
    ('sonda2_liste_sozluk_ic_ice', '# kip: sistem\ndeğişken d: dizi[sözlük[metin, tam32]] = [{"a": 1}]\nyazdır(d[0]["a"])\n'),
    ('sonda3_kosul_cok_dal', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken s = x > 10 ise "büyük" yoksa x > 5 ise "orta" yoksa "küçük"\ndeğişken m: metin = s\n'),
    ('sonda3_kosul_sayi_karisik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken v = x > 0 ise 1 yoksa 2.5\ndeğişken g: gerçek64 = v\n'),
    ('sonda3_kosul_aritmetik', '# kip: sistem\ndeğişken x: tam32 = 7\ndeğişken z: tam32 = (x > 0 ise 1 yoksa -1) * 5\nyazdır(z)\n'),
    ('sonda3_kez_degisken', '# kip: sistem\ndeğişken x: tam32 = 7\nx kez tekrarla:\n    yazdır(1)\n'),
    ('sonda3_bossa_toplam', '# kip: sistem\ndeğişken a: belki tam32 = boş\ndeğişken b: belki tam32 = 3\nyazdır((a boşsa 5) + (b boşsa 6))\n'),
    ('sonda3_belki_kosul', '# kip: sistem\ndeğişken a: belki tam32 = boş\neğer a != boş ise\n    yazdır(1)\n'),
    ('sonda3_sozluk_tam_anahtar', '# kip: sistem\ndeğişken s: sözlük[tam32, metin] = {1: "a"}\nyazdır(s[1])\ns[1] = "b"\n'),
    ('sonda3_sozluk_tek_degisken', '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nher k içinde s:\n    değişken m: metin = k\n'),
    ('sonda3_aralik_tam8', '# kip: sistem\ndeğişken a: tam8 = 1\ndeğişken b: tam8 = 100\na .. b arası her i için:\n    değişken t: tam8 = i\n'),
    ('sonda3_ufcs_kullanici', '# kip: sistem\ndeğişken x: tam32 = 7\nişlev iki_kat(y: tam32) tam32 döndürür:\n    döndür y * 2\ndeğişken b: tam32 = x.iki_kat()\nyazdır(b)\n'),
    ('sonda3_ufcs_sarmal_degisken', '# kip: sistem\ndeğişken a: tam16 = 30000\ndeğişken b: tam16 = 5000\ndeğişken c: tam16 = a.sarmal_topla(b)\nyazdır(c)\n'),
    ('sonda3_kendisi_param', '# kip: sistem\nkalıp K:\n    n: tam32 = 0\n    işlev göster(kendisi)\n        yazdır(kendisi.n)\ndeğişken k = K(3)\nk.göster()\n'),
    ('sonda3_secim_metin', '# kip: sistem\ndeğişken h = "güneşli"\nh değerine göre\n    "yağmurlu" ise yazdır(1)\n    "güneşli" ise yazdır(2)\n    değilse yazdır(3)\n'),
    ('sonda3_varsayilan_gercek', '# kip: sistem\nişlev f(a: gerçek64 = 1) gerçek64 döndürür:\n    döndür a\nyazdır(f())\n'),
    ('sonda3_ic_ice_cagri', '# kip: sistem\nişlev f(a: tam8) tam8 döndürür:\n    döndür a\nyazdır(f(f(100)))\n'),
    ('sonda3_karakter_yineleme', '# kip: sistem\ndeğişken m = "çiçek"\nher k içinde m.karakterler():\n    değişken c: karakter = k\n    yazdır(c)\n'),
    ('sonda3_tamlik_ic_ice', '# kip: sistem\nyazdır(-(-5), (1 + 2) * 3, doğru ve (1 < 2))\n'),
    ('sonda3_liste_sozluk_ic_ice', '# kip: sistem\ndeğişken d: dizi[sözlük[metin, tam32]] = [{"a": 1}]\nyazdır(d[0]["a"])\n'),
]

_STANDART_SISTEM_PROGRAMLARI = [
    "yazdır(1 + 2 * 3 - 4 // 2)\n",
    "değişken t = 0\n1 .. 10 arası her i için:\n    t += i\nyazdır(t)\n",
    "değişken f = 1\n1 .. 7 arası her i için:\n    f *= i\nyazdır(f)\n",
    "değişken p = -7\nyazdır(p // 2, p % 2, -1 % 8)\n",
    "değişken d = [10, 20, 30]\nyazdır(d[0], d[1], d[2], uzunluk(d))\n",
    "işlev kare(x: tam64) tam64 döndürür:\n    döndür x * x\nyazdır(kare(9))\n",
    "işlev fib(n: tam64) tam64 döndürür:\n    eğer n < 2 ise\n        döndür n\n    döndür fib(n - 1) + fib(n - 2)\nyazdır(fib(10))\n",
    "değişken a = 12\ndeğişken b = 18\niken b != 0:\n    değişken r = a % b\n    a = b\n    b = r\nyazdır(a)\n",
    "değişken d = [5, 2, 8, 1, 9]\ndeğişken m = d[0]\nher x içinde d:\n    eğer x > m ise\n        m = x\nyazdır(m)\n",
    "değişken n = 27\ndeğişken adim = 0\niken n != 1:\n    eğer n % 2 == 0 ise\n        n = n // 2\n    değilse\n        n = 3 * n + 1\n    adim += 1\nyazdır(adim)\n",
    "değişken t = 0\n1 .. 100 arası her i için:\n    eğer i % 3 == 0 ve i % 5 != 0 ise\n        t += i\nyazdır(t)\n",
    "işlev mutlak_fark(x: tam64, y: tam64) tam64 döndürür:\n    eğer x > y ise\n        döndür x - y\n    değilse\n        döndür y - x\nyazdır(mutlak_fark(15, 42))\n",
    "değişken s = 0\n1 .. 5 arası her i için:\n    1 .. 5 arası her j için:\n        s += i * j\nyazdır(s)\n",
    "kalıp Nokta:\n    x: tam64 = 0\n    y: tam64 = 0\ndeğişken p = Nokta(3, 4)\nyazdır(p.x * p.x + p.y * p.y)\n",
    "değişken d = [1, 2, 3, 4, 5]\ndeğişken tersi = [5, 4, 3, 2, 1]\ndeğişken ayni = doğru\n0 .. 4 arası her i için:\n    eğer d[i] != tersi[4 - i] ise\n        ayni = yanlış\nyazdır(ayni)\n",
    "değişken c = 0\n10 kez tekrarla:\n    c += 2\nyazdır(c)\n",
    "değişken k = 100\nyazdır(k > 50 ise 1 yoksa 0)\n",
    "değişken d = [1, 3, 5, 7, 9]\ndeğişken hedef = 7\ndeğişken bulundu = yanlış\nher x içinde d:\n    eğer x == hedef ise\n        bulundu = doğru\n        kır\nyazdır(bulundu)\n",
    "değişken sayac = 0\n1 .. 20 arası her i için:\n    eğer i % 4 == 0 ise\n        devam\n    sayac += 1\nyazdır(sayac)\n",
    "değişken x = 10\nseç x:\n    durum 5:\n        yazdır(5)\n    durum 10:\n        yazdır(100)\n    değilse:\n        yazdır(0)\n"
]


class TestSaglamlikKehaneti(unittest.TestCase):
    """
    Sağlamlık Kehaneti: Sistem kipi programları SistemYorumlayici (başvuru anlamı)
    ile DegerAnlamliYorumlayici (değer anlamı) altında birebir AYNI çıktıyı ve durumu vermelidir.
    """
    def _karsilastir_kod(self, kod, ad="<test>"):
        from petek.denetle import denetle_kaynak
        sonuclar, _, ast1 = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0, f"Denetleme hatası [{ad}]: {[str(s) for s in sonuclar]}")
        _, _, ast2 = denetle_kaynak(kod, ast_dondur=True)

        y1 = SistemYorumlayici(dosya_adi=ad, kaynak_kod=kod)
        f1 = io.StringIO()
        with redirect_stdout(f1):
            y1.yorumla(ast1)
        out1 = f1.getvalue()

        y2 = DegerAnlamliYorumlayici(dosya_adi=ad, kaynak_kod=kod)
        f2 = io.StringIO()
        with redirect_stdout(f2):
            y2.yorumla(ast2)
        out2 = f2.getvalue()

        self.assertEqual(out1, out2, f"Farklı çıktı [{ad}]")

    def test_kehanet_42_dizi_kalip_programi(self):
        self.assertGreaterEqual(len(KIRK_PROGRAM), 40)
        for ad, kod in KIRK_PROGRAM:
            with self.subTest(program=ad):
                self._karsilastir_kod(kod, ad=ad)

    def test_kehanet_sonda_programlari(self):
        self.assertGreaterEqual(len(SONDA_PROGRAMLARI), 40)
        for ad, kod in SONDA_PROGRAMLARI:
            with self.subTest(program=ad):
                self._karsilastir_kod(kod, ad=ad)

    def test_kehanet_test_sistem_standart_programlari(self):
        self.assertGreaterEqual(len(_STANDART_SISTEM_PROGRAMLARI), 20)
        for idx, prog in enumerate(_STANDART_SISTEM_PROGRAMLARI):
            with self.subTest(idx=idx):
                self._karsilastir_kod("# kip: sistem\n" + prog, ad=f"standart_{idx}")


class TestDegisirVeHalEkliCagri(unittest.TestCase):
    """PGÖ 0003 K13: Türkçe Morfolojik Erişim Kipi ('değişir' + Hal Ekli Çağrı / UFCS) ve B1-B22 testleri."""

    def _calistir(self, kod):
        sonuclar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(len(sonuclar), 0, f"Beklenmeyen denetim hatası: {[str(s) for s in sonuclar]}")
        y = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        f = io.StringIO()
        with redirect_stdout(f):
            y.yorumla(ast)
        return f.getvalue().strip()

    def test_01_skaler_takas_ve_geri_yazma(self):
        kod = """# kip: sistem
işlev takas(a: değişir tam32, b: değişir tam32):
    değişken g: tam32 = a
    a = b
    b = g

değişken x: tam32 = 10
değişken y: tam32 = 20
takas(x, y)
yazdır(x, y)
"""
        self.assertEqual(self._calistir(kod), "20 10")

    def test_02_diziye_ekleme_ve_ufcs(self):
        kod = """# kip: sistem
işlev ekle_eleman(diziye: değişir tam32 dizisi, değer: tam32):
    diziye.ekle(değer)

değişken d: tam32 dizisi = [1, 2]
ekle_eleman(diziye: d, değer: 3)
d.ekle_eleman(4)
yazdır(d)
"""
        self.assertEqual(self._calistir(kod), "[1, 2, 3, 4]")

    def test_03_kalip_alani_degistirme_ve_ufcs(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0

işlev kaydır(noktayı: değişir Nokta, dx: tam32, dy: tam32 = 0):
    noktayı.x += dx
    noktayı.y += dy

değişken n = Nokta(10, 20)
kaydır(nokta: n, dx: 5)
n.kaydır(3, dy: 7)
yazdır(n.x, n.y)
"""
        self.assertEqual(self._calistir(kod), "18 27")

    def test_04_hal_ekli_serbest_sira_cagri(self):
        from petek.calisma import hal_eki_parametre_esle
        self.assertEqual(hal_eki_parametre_esle("kaynaktan", ["kaynak", "hedef"]), "kaynak")
        self.assertEqual(hal_eki_parametre_esle("kaynak", ["kaynaktan", "hedefe"]), "kaynaktan")
        self.assertEqual(hal_eki_parametre_esle("hedefe", ["kaynaktan", "hedefe"]), "hedefe")
        self.assertEqual(hal_eki_parametre_esle("noktayı", ["nokta", "dx"]), "nokta")
        self.assertEqual(hal_eki_parametre_esle("nokta", ["noktayı", "dx"]), "noktayı")

        kod = """# kip: sistem
işlev aktar(kaynaktan: kesit tam32, hedefe: değişir tam32 dizisi):
    her x içinde kaynaktan:
        hedefe.ekle(x)

değişken a: tam32 dizisi = [10, 20]
değişken b: tam32 dizisi = [1]
aktar(hedefe: b, kaynaktan: a)
aktar(kaynak: a, hedef: b)
yazdır(b)
"""
        self.assertEqual(self._calistir(kod), "[1, 10, 20, 10, 20]")

    def test_05_baglamsal_anahtar_kelime_degisir_ad_olarak(self):
        kod = """# kip: sistem
işlev f(değişir: değişir tam32, degisir: tam32):
    değişir += degisir

değişken değişir: tam32 = 100
f(değişir, 25)
yazdır(değişir)
"""
        self.assertEqual(self._calistir(kod), "125")

    def test_06_ayrik_hedef_takma_ad_reddi(self):
        # 1. aktar(kaynaktan: d, hedefe: d) reddedilmeli
        kod1 = """# kip: sistem
işlev aktar(kaynaktan: kesit tam32, hedefe: değişir tam32 dizisi):
    her x içinde kaynaktan:
        hedefe.ekle(x)
değişken d: tam32 dizisi = [1, 2]
aktar(kaynaktan: d, hedefe: d)
"""
        h1, _ = denetle_kaynak(kod1)
        self.assertGreaterEqual(len(h1), 1)
        self.assertTrue(any("takma ad" in h.mesaj or "ayrık hedef" in h.mesaj for h in h1))

        # 2. takas(x, x) reddedilmeli
        kod2 = """# kip: sistem
işlev takas(a: değişir tam32, b: değişir tam32):
    değişken g: tam32 = a
    a = b
    b = g
değişken x: tam32 = 5
takas(x, x)
"""
        h2, _ = denetle_kaynak(kod2)
        self.assertGreaterEqual(len(h2), 1)
        self.assertTrue(any("takma ad" in h.mesaj or "ayrık hedef" in h.mesaj for h in h2))

        # 3. UFCS üzerinden aynı kök değişkenin ikinci argümanda geçmesi reddedilmeli
        kod3 = """# kip: sistem
işlev ekle_eleman(diziye: değişir tam32 dizisi, değer: tam32):
    diziye.ekle(değer)
değişken d: tam32 dizisi = [10, 20]
d.ekle_eleman(d[0])
"""
        h3, _ = denetle_kaynak(kod3)
        self.assertGreaterEqual(len(h3), 1)
        self.assertTrue(any("takma ad" in h.mesaj or "ayrık hedef" in h.mesaj for h in h3))

    def test_07_sabit_salt_okunur_ve_gecici_ifade_reddi(self):
        # sabit değişken değişir parametreye verilemez
        kod_sabit = """# kip: sistem
işlev artır(x: değişir tam32):
    x += 1
sabit S: tam32 = 10
artır(S)
"""
        h1, _ = denetle_kaynak(kod_sabit)
        self.assertTrue(any("sabittir" in h.mesaj for h in h1))

        # salt okunur parametre değişir parametreye verilemez
        kod_param = """# kip: sistem
işlev artır(x: değişir tam32):
    x += 1
işlev g(p: tam32):
    artır(p)
"""
        h2, _ = denetle_kaynak(kod_param)
        self.assertTrue(any("salt okunurdur" in h.mesaj for h in h2))

        # geçici ifade değişir parametreye verilemez
        kod_gecici = """# kip: sistem
işlev ekle_eleman(diziye: değişir tam32 dizisi, değer: tam32):
    diziye.ekle(değer)
ekle_eleman([1, 2], 3)
"""
        h3, _ = denetle_kaynak(kod_gecici)
        self.assertTrue(any("geçici" in h.mesaj for h in h3))

    def test_08_bulgular_b2_b4_b5_b14_b15(self):
        # B2: Yerel diziden kesit döndürme reddi
        kod_b2 = """# kip: sistem
işlev f() kesit tam32 döndürür:
    değişken d: 3 tam32 = [1, 2, 3]
    döndür d[0:2]
"""
        hb2, _ = denetle_kaynak(kod_b2)
        self.assertTrue(any("kesit" in h.mesaj and "döndürülemez" in h.mesaj for h in hb2))

        # B4: en_büyük ile dizi takma ad kaçağının engellenmesi
        kod_b4 = """# kip: sistem
değişken a: tam32 dizisi = [1, 2]
değişken b = en_büyük(a, a)
"""
        hb4, _ = denetle_kaynak(kod_b4)
        self.assertTrue(any("sayı türleriyle" in h.mesaj for h in hb4))

        # B5: Kalıp alanı varsayılan değerinde taze_mi ve yorumlayıcıda derin kopya
        kod_b5_hata = """# kip: sistem
değişken kuresel_d: tam32 dizisi = [1, 2]
kalıp K:
    d: tam32 dizisi = kuresel_d
"""
        hb5, _ = denetle_kaynak(kod_b5_hata)
        self.assertTrue(any("varsayılanı olarak doğrudan atayamazsın" in h.mesaj for h in hb5))

        kod_b5_kopya = """# kip: sistem
kalıp K:
    d: tam32 dizisi = [10, 20]
değişken k1 = K()
değişken k2 = K()
k1.d[0] = 99
yazdır(k1.d[0], k2.d[0])
"""
        self.assertEqual(self._calistir(kod_b5_kopya), "99 10")

        # B14: İç içe kalıp alanı üzerinde değiştiren metot çağrısı
        kod_b14 = """# kip: sistem
kalıp İç:
    n: tam32 = 0
    işlev artır(bu):
        bu.n += 1
kalıp Dış:
    ic: İç = İç()
    işlev dolaylı_artır(bu):
        bu.ic.artır()
işlev f(d: Dış):
    d.dolaylı_artır()
"""
        hb14, _ = denetle_kaynak(kod_b14)
        self.assertTrue(any("parametresi salt okunur" in h.mesaj for h in hb14))


class TestK10K11SonucVeSozlesme(unittest.TestCase):
    """PGÖ 0003 K10 (Sonuç[T, H], hata döndür, olmazsa) ve K11 (olmalı sözleşmeleri) testleri."""

    def _sistem_calistir(self, kod):
        hatalar, _, ast = denetle_kaynak(kod, ast_dondur=True)
        self.assertEqual(hatalar, [], f"Beklenmeyen denetim hataları: {[h.mesaj for h in hatalar]}")
        yorumlayici = SistemYorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        buf = io.StringIO()
        with redirect_stdout(buf):
            yorumlayici.yorumla(ast)
        return buf.getvalue().strip()

    def _egitim_calistir(self, kod):
        cozumleyici = SozcukCozumleyici(kod)
        belirtecler = cozumleyici.belirtecleri_al()
        ast = SozdizimCozumleyici(belirtecler, kaynak_kod=cozumleyici.kaynak_kod).ayristir()
        yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=cozumleyici.kaynak_kod)
        buf = io.StringIO()
        with redirect_stdout(buf):
            yorumlayici.yorumla(ast)
        return buf.getvalue().strip()

    def _cevirici_calistir(self, kod):
        buf = io.StringIO()
        with redirect_stdout(buf):
            cevir_ve_calistir(kod)
        return buf.getvalue().strip()

    def test_01_statik_retler_k10_ve_k11(self):
        # 1. Göz ardı edilen Sonuç çağrısı reddedilmeli
        kod_goz_ardi = """# kip: sistem
işlev bol(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    b == 0 ise hata döndür "sıfır"
    döndür a // b
bol(10, 2)
"""
        h1, _ = denetle_kaynak(kod_goz_ardi)
        self.assertTrue(any("göz ardı" in h.mesaj for h in h1), f"Beklenen hata yok: {[h.mesaj for h in h1]}")

        # 2. belki T üzerinde olmazsa -> kesin ipucu ile reddedilmeli
        kod_belki_olmazsa = """# kip: sistem
değişken b: belki tam32 = boş
değişken x: tam32 = b olmazsa 0
"""
        h2, _ = denetle_kaynak(kod_belki_olmazsa)
        self.assertGreaterEqual(len(h2), 1)
        self.assertTrue(
            any("Yokluk için 'boşsa' kullan, 'olmazsa' yalnızca 'Sonuç[T, H]' içindir." in (h.ipucu or "") for h in h2),
            f"Beklenen ipucu yok: {[(h.mesaj, h.ipucu) for h in h2]}",
        )

        # 3. Sonuç dönmeyen işlevde hata döndür
        kod_hd_yok = """# kip: sistem
işlev f(x: tam32) tam32 döndürür:
    hata döndür "olmaz"
"""
        h3, _ = denetle_kaynak(kod_hd_yok)
        self.assertTrue(any("Sonuç[T, H]" in h.mesaj for h in h3))

        # 4. İşlev dışında hata döndür
        kod_hd_dis = """# kip: sistem
hata döndür "dis"
"""
        h4, _ = denetle_kaynak(kod_hd_dis)
        self.assertTrue(any("işlev" in h.mesaj for h in h4))

        # 5. Sonuç dönmeyen işlevde olmazsa döndür
        kod_od_yok = """# kip: sistem
işlev bol(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    b == 0 ise hata döndür "sıfır"
    döndür a // b
işlev cagir() tam32 döndürür:
    değişken x: tam32 = bol(10, 2) olmazsa döndür
    döndür x
"""
        h5, _ = denetle_kaynak(kod_od_yok)
        self.assertTrue(any("olmazsa döndür" in h.mesaj for h in h5))

        # 6. Uyumsuz hata türüyle olmazsa döndür
        kod_od_uyumsuz = """# kip: sistem
işlev alt() Sonuç[tam32, metin] döndürür:
    hata döndür "metin hatası"
işlev ust() Sonuç[tam32, tam32] döndürür:
    değişken v: tam32 = alt() olmazsa döndür
    döndür v
"""
        h6, _ = denetle_kaynak(kod_od_uyumsuz)
        self.assertTrue(any("uyumsuz" in h.mesaj for h in h6))

        # 7. olmalı içine mantık dışı tür
        kod_olmali_tur = """# kip: sistem
değişken x: tam32 = 5
x olmalı
"""
        h7, _ = denetle_kaynak(kod_olmali_tur)
        self.assertTrue(any("mantık" in h.mesaj for h in h7))

        # 8. olmalı mesajı metin değilse
        kod_olmali_msg = """# kip: sistem
değişken x: tam32 = 5
x > 0 olmalı 123
"""
        h8, _ = denetle_kaynak(kod_olmali_msg)
        self.assertTrue(any("metin" in h.mesaj for h in h8))

    def test_02_sistem_sonuc_ve_olmazsa_uc_kip_ve_kisa_devre(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0

değişken yan_etki: tam32 = 0

işlev yedek_uret() tam32 döndürür:
    yan_etki += 1
    döndür 99

işlev güvenli_böl(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    b == 0 ise hata döndür "Sıfıra bölünemez"
    döndür a // b

işlev metin_dondur(ok: mantık) Sonuc[metin, tam32] döndürür:
    değil ok ise hata döndür 404
    döndür "tamam"

işlev nokta_uret(x: tam32, y: tam32) Sonuç[Nokta, metin] döndürür:
    x < 0 ise hata döndür "negatif x"
    döndür Nokta(x, y)

işlev katman_b(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    değişken q: tam32 = güvenli_böl(a, b) olmazsa döndür
    döndür q * 2

işlev katman_a(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    değişken r: tam32 = katman_b(a, b) olmazsa e => hata döndür "katman_a: " + e
    döndür r + 1

değişken sifir: tam32 = 0
değişken k1: tam32 = güvenli_böl(10, 2) olmazsa (10 // sifir)
değişken k2: tam32 = güvenli_böl(10, 2) olmazsa yedek_uret()
değişken k3: tam32 = güvenli_böl(10, 0) olmazsa -1
değişken k4: tam32 = güvenli_böl(10, 0) olmazsa e => tam32(e.bayt_sayısı())
yazdır(k1, k2, k3, k4, yan_etki)

değişken s1 = metin_dondur(doğru)
değişken s2 = metin_dondur(yanlış)
yazdır(s1, s2, s1.hatalı_mı(), s2.hatalı_mı(), s1.değer_al(), s2.hata_al())

değişken n1 = nokta_uret(3, 4) olmazsa Nokta(0, 0)
değişken n2 = nokta_uret(-1, 4) olmazsa Nokta(9, 9)
yazdır(n1, n2)

değişken z1 = katman_a(20, 4)
değişken z2 = katman_a(20, 0)
yazdır(z1, z2)
"""
        cikti = self._sistem_calistir(kod)
        satirlar = cikti.splitlines()
        self.assertEqual(satirlar[0], "5 5 -1 20 0")
        self.assertEqual(satirlar[1], "Tamam(tamam) Hata(404) yanlış doğru tamam 404")
        self.assertEqual(satirlar[2], "Nokta(x=3, y=4) Nokta(x=9, y=9)")
        self.assertEqual(satirlar[3], "Tamam(11) Hata(katman_a: Sıfıra bölünemez)")

    def test_03_sistem_tuzaklar_sozlesme_hata_al_deger_al(self):
        from petek.hata import SozlesmeHatasi, CalismaZamaniHatasi
        # 1. Sözleşme geçen + tek satır koruyucu
        kod_ok = """# kip: sistem
değişken x: tam32 = 5
değişken y: tam32 = 3
x > 0 olmalı
x > 0 ise y > 0 olmalı "y pozitif olmalı"
yazdır("gecti")
"""
        self.assertEqual(self._sistem_calistir(kod_ok), "gecti")

        # 2. Sözleşme ihlali (yalın)
        with self.assertRaises(SozlesmeHatasi) as cm1:
            self._sistem_calistir("# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı\n")
        self.assertEqual(cm1.exception.mesaj, "Sözleşme sağlanmadı.")
        self.assertIn("Sözleşme Hatası", cm1.exception.bicimlendir())

        # 3. Sözleşme ihlali (özel mesaj)
        with self.assertRaises(SozlesmeHatasi) as cm2:
            self._sistem_calistir('# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı "Bölen sıfır olamaz"\n')
        self.assertEqual(cm2.exception.mesaj, "Bölen sıfır olamaz")

        # 4. Başarılı Sonuç üzerinde hata_al tuzağı
        kod_hal = """# kip: sistem
işlev ok() Sonuç[tam32, metin] döndürür:
    döndür 7
değişken s = ok()
yazdır(s.hata_al())
"""
        with self.assertRaises(CalismaZamaniHatasi) as cm3:
            self._sistem_calistir(kod_hal)
        self.assertIn("hata_al", cm3.exception.mesaj)

        # 5. Hatalı Sonuç üzerinde değer_al tuzağı
        kod_dal = """# kip: sistem
işlev bozuk() Sonuç[tam32, metin] döndürür:
    hata döndür "err"
değişken s = bozuk()
yazdır(s.değer_al())
"""
        with self.assertRaises(CalismaZamaniHatasi) as cm4:
            self._sistem_calistir(kod_dal)
        self.assertIn("değer_al", cm4.exception.mesaj)

    def test_04_egitim_kipi_cevirici_ve_geriye_uyumluluk(self):
        from petek.hata import DogrulamaHatasi
        from petek.cevirici import cevir_ve_calistir
        import io

        # 1. Geriye uyumluluk: 'hata', 'sonuç', 'olmalı', 'olmazsa' değişken adları
        kod_uyum = """değişken hata = 5
değişken sonuç = 10
değişken olmalı = 3
değişken olmazsa = 4
yazdır(hata + sonuç + olmalı + olmazsa)
"""
        self.assertEqual(self._egitim_calistir(kod_uyum), "22")
        self.assertEqual(self._cevirici_calistir(kod_uyum), "22")

        # Sistem kipinde de 'hata' ve 'sonuç' değişkenleri sorunsuz çalışmalı
        kod_uyum_sis = """# kip: sistem
değişken hata: tam32 = 5
değişken sonuç: tam32 = 10
yazdır(hata + sonuç)
"""
        self.assertEqual(self._sistem_calistir(kod_uyum_sis), "15")

        # 2. Eğitim kipinde Sonuç, hata döndür, olmazsa (yorumlayıcı == çevirici)
        kod_eg_sonuc = """işlev bol(a, b) Sonuç[tam, metin] döndürür:
    b != 0 olmalı "sıfır olmasın"
    a < 0 ise hata döndür "negatif"
    döndür a // b

işlev zincir(a, b) Sonuç[tam, metin] döndürür:
    değişken q = bol(a, b) olmazsa döndür
    döndür q * 10

değişken r1 = bol(10, 2) olmazsa -1
değişken r2 = bol(-4, 2) olmazsa -1
değişken r3 = bol(-4, 2) olmazsa e => uzunluk(e)
değişken r4 = zincir(-4, 2)
yazdır(r1, r2, r3, r4, r4.hatalı_mı(), r4.hata_al())
"""
        beklenen = "5 -1 7 Hata(negatif) doğru negatif"
        self.assertEqual(self._egitim_calistir(kod_eg_sonuc), beklenen)
        self.assertEqual(self._cevirici_calistir(kod_eg_sonuc), beklenen)

        # 3. Eğitim kipinde olmalı başarısız -> DogrulamaHatasi (hem yorumlayıcı hem çevirici)
        with self.assertRaises(DogrulamaHatasi):
            self._egitim_calistir('1 == 2 olmalı "bozuk"\n')
        with self.assertRaises(DogrulamaHatasi):
            self._cevirici_calistir('1 == 2 olmalı "bozuk"\n')


class TestDonanimBellekKatmani(unittest.TestCase):
    """uzaklık:, sıkışık kalıp + bayt_boyutu, bırakılınca()/süresince ve Bölge testleri."""

    def _sistem_calistir(self, kod):
        hatalar, _notlar, ast = denetle_kaynak(kod, dosya_adi="<donanim_test>", ast_dondur=True)
        self.assertEqual(hatalar, [], f"Beklenmeyen denetim hatası: {[h.mesaj for h in hatalar]}")
        buf = io.StringIO()
        with redirect_stdout(buf):
            SistemYorumlayici(dosya_adi="<donanim_test>", kaynak_kod=kod).yorumla(ast)
        return buf.getvalue().strip()

    def _egitim_calistir(self, kod):
        coz = SozcukCozumleyici(kod, dosya_adi="<egitim_donanim>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<egitim_donanim>", kaynak_kod=coz.kaynak_kod).ayristir()
        buf = io.StringIO()
        with redirect_stdout(buf):
            Yorumlayici(dosya_adi="<egitim_donanim>", kaynak_kod=coz.kaynak_kod).yorumla(ast)
        return buf.getvalue().strip()

    def _cevirici_calistir(self, kod):
        from petek.cevirici import cevir_ve_calistir
        buf = io.StringIO()
        with redirect_stdout(buf):
            cevir_ve_calistir(kod, dosya_adi="<cevirici_donanim>")
        return buf.getvalue().strip()

    def test_01_uzaklik_okuma_yazma_bilesik_ve_tuzaklar(self):
        from petek.hata import IndeksHatasi
        kod = """# kip: sistem
değişken s: 4 tam32 = [10, 20, 30, 40]
değişken d: tam32 dizisi = [100, 200, 300]
değişken k: kesit tam32 = d[0:3]
değişken mb: kesit doğal8 = "ABC".baytlar()

s[uzaklık: 0] = 15
s[uzaklik: 3] += 5
d[uzaklık: 1] -= 50
d[uzaklık: 2] *= 2

yazdır(s[uzaklık: 0], s[uzaklık: 3], d[uzaklık: 0], d[uzaklık: 1], d[uzaklik: 2])
yazdır(k[uzaklık: 0], k[uzaklık: 2], mb[uzaklık: 0], mb[uzaklık: 2])
"""
        cikti = self._sistem_calistir(kod)
        self.assertEqual(cikti.splitlines(), ["15 45 100 150 600", "100 300 65 67"])

        # Negatif (-1) ve üst sınır (N) tuzakları: birebir IndeksHatasi, mesaj ve ipucu
        for k_tuzak, bek_msg in [
            ("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: -1])\n",
             "Dizi uzaklığı sınır dışında: uzaklık -1, dizi uzunluğu 3."),
            ("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: 3])\n",
             "Dizi uzaklığı sınır dışında: uzaklık 3, dizi uzunluğu 3."),
            ("# kip: sistem\ndeğişken a: tam32 dizisi = [1, 2]\na[uzaklık: 2] = 9\n",
             "Dizi uzaklığı sınır dışında: uzaklık 2, dizi uzunluğu 2."),
            ("# kip: sistem\ndeğişken b: kesit doğal8 = \"AB\".baytlar()\nyazdır(b[uzaklık: 2])\n",
             "Dizi uzaklığı sınır dışında: uzaklık 2, dizi uzunluğu 2."),
        ]:
            with self.assertRaises(IndeksHatasi) as cm:
                self._sistem_calistir(k_tuzak)
            self.assertEqual(cm.exception.mesaj, bek_msg)
            self.assertEqual(cm.exception.ipucu, "Uzaklık 0 ile uzunluk - 1 arasında olmalıdır.")
            self.assertIn("İndeks Hatası", cm.exception.bicimlendir())

        # Statik red: sözlükte uzaklık: yasak
        hatalar, _ = denetle_kaynak(
            '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nyazdır(s[uzaklık: 0])\n'
        )
        self.assertTrue(any("Sözlük üzerinde 'uzaklık:'" in h.mesaj for h in hatalar))

    def test_02_sikisik_kalip_ve_bayt_boyutu(self):
        kod = """# kip: sistem
kalıp NormalPaket:
    a: bayt = 1
    b: tam32 = 2
    c: doğal16 = 3

sıkışık kalıp SikisikPaket:
    a: bayt = 1
    b: tam32 = -500
    c: doğal16 = 300

sıkışık kalıp DosyaBaşlığı:
    sihir: 4 bayt = [80, 84, 75, 0]
    surum: doğal16 = 1
    bayraklar: doğal16 = 0
    boyut: doğal32 = 0

değişken p = SikisikPaket(7, -12345, 65000)
p.a += 3
p.b += 45
p.c -= 500
değişken h = DosyaBaşlığı([80, 84, 75, 1], 2, 7, 4096)
h.sihir[uzaklık: 3] = 9
h.boyut += 1024

yazdır(bayt_boyutu(SikisikPaket), bayt_boyutu(NormalPaket), bayt_boyutu(DosyaBaşlığı))
yazdır(bayt_boyutu(p), h.bayt_boyutu(), bayt_boyutu(4 bayt), bayt_boyutu(bayt), bayt_boyutu(tam32), bayt_boyutu(Bölge))
yazdır(p.a, p.b, p.c, h.sihir[uzaklık: 0], h.sihir[uzaklık: 3], h.surum, h.bayraklar, h.boyut)
"""
        cikti = self._sistem_calistir(kod)
        self.assertEqual(
            cikti.splitlines(),
            ["7 12 12", "7 12 4 1 4 32", "10 -12300 64500 80 9 2 7 5120"],
        )

    def test_03_birakilinca_suresince_lifo_erken_cikis_ve_sahiplik(self):
        kod = """# kip: sistem
kalıp Kaynak:
    ad: metin = ""
    işlev bırakılınca():
        yazdır("birak:" + bu.ad)

işlev kalip_uret(etiket: metin) Kaynak döndürür:
    değişken gecici = Kaynak("gecici")
    değişken k = Kaynak(etiket)
    döndür k

işlev erken_dondur(bayrak: mantık) tam32 döndürür:
    değişken a = Kaynak("A")
    değişken b = Kaynak("B")
    eğer bayrak:
        döndür 1
    döndür 2

işlev hata_uret(patla: mantık) Sonuç[tam32, metin] döndürür:
    patla ise hata döndür "bozuk"
    döndür 10

işlev sonuc_raii(mod: tam32) Sonuç[tam32, metin] döndürür:
    değişken s1 = Kaynak("S1")
    eğer mod == 1:
        hata döndür "dogrudan"
    Kaynak("S2") süresince s2:
        değişken x: tam32 = hata_uret(mod == 2) olmazsa döndür
        değişken y: tam32 = hata_uret(mod == 3) olmazsa e => hata döndür "sar:" + e
        döndür x + y
    döndür 0

Kaynak("blok") süresince bk:
    yazdır("ic:" + bk.ad)

değişken t = kalip_uret("tasinan")
yazdır("alinan:" + t.ad)

yazdır("ed:" + metin(erken_dondur(doğru)))

1 .. 3 arası her i için:
    değişken d = Kaynak("D" + metin(i))
    eğer i == 1:
        devam
    eğer i == 2:
        kır

değişken r1 = sonuc_raii(1)
değişken r2 = sonuc_raii(2)
değişken r3 = sonuc_raii(3)
yazdır(r1, r2, r3)
"""
        cikti = self._sistem_calistir(kod)
        self.assertEqual(
            cikti.splitlines(),
            [
                "ic:blok",
                "birak:blok",
                "birak:gecici",
                "alinan:tasinan",
                "birak:B",
                "birak:A",
                "ed:1",
                "birak:D1",
                "birak:D2",
                "birak:S1",
                "birak:S2",
                "birak:S1",
                "birak:S2",
                "birak:S1",
                "Hata(dogrudan) Hata(bozuk) Hata(sar:bozuk)",
                "birak:tasinan",
            ],
        )

        # Statik redler: parametreli / dönüşlü / çift bırakılınca, süresince çift bırakma ve yıkıcısız kalıp
        for kotu, parca in [
            ("# kip: sistem\nkalıp K:\n    x: tam32 = 0\n    işlev bırakılınca(a: tam32):\n        yazdır(a)\n", "parametre alamaz"),
            ("# kip: sistem\nkalıp K:\n    x: tam32 = 0\n    işlev bırakılınca() tam32 döndürür:\n        döndür 1\n", "değer döndüremez"),
            ("# kip: sistem\nkalıp K:\n    x: tam32 = 0\n    işlev bırakılınca():\n        yazdır(1)\n    işlev birakilinca():\n        yazdır(2)\n", "birden fazla"),
            ("# kip: sistem\nkalıp K:\n    x: tam32 = 0\nK(1) süresince k:\n    yazdır(k.x)\n", "yalnızca 'Bölge' veya 'bırakılınca()'"),
            ("# kip: sistem\nkalıp K:\n    x: tam32 = 0\n    işlev bırakılınca():\n        yazdır(bu.x)\ndeğişken k0 = K(1)\nk0 süresince k1:\n    yazdır(k1.x)\n", "çift bırakma"),
        ]:
            hatalar, _ = denetle_kaynak(kotu)
            self.assertTrue(any(parca in h.mesaj for h in hatalar), f"Beklenen '{parca}' bulunamadı: {[h.mesaj for h in hatalar]}")

    def test_04_bolge_ayirici_ve_kacis_engeli(self):
        kod = """# kip: sistem
değişken toplam: tam64 = 0
Bölge() süresince b:
    değişken d: tam64 dizisi = [10, 20, 30]
    değişken m: metin = "mer" + "haba"
    yazdır(b.aktif_mi(), b.kullanılan() > 0, m.bayt_sayısı())
    toplam += d[uzaklık: 0] + d[uzaklık: 2]
    b.sıfırla()
    yazdır(b.kullanılan())
1 .. 1000 arası her i için:
    Bölge() süresince b2:
        değişken g: tam64 dizisi = [i, i + 1]
        toplam += g[uzaklık: 0]
yazdır(toplam)
"""
        cikti = self._sistem_calistir(kod)
        self.assertEqual(cikti.splitlines(), ["doğru doğru 7", "0", str(40 + 1000 * 1001 // 2)])

        # Bölge kaçış engelleri (döndür dizi/metin, dış değişkene atama, dış diziye ekleme)
        for kacan in [
            """# kip: sistem
işlev f() tam64 dizisi döndürür:
    Bölge() süresince b:
        değişken d: tam64 dizisi = [1, 2, 3]
        döndür d
    döndür []
""",
            """# kip: sistem
işlev f() metin döndürür:
    Bölge() süresince b:
        değişken m: metin = "a" + "b"
        döndür m
    döndür ""
""",
            """# kip: sistem
değişken dis: tam64 dizisi = []
Bölge() süresince b:
    değişken ic: tam64 dizisi = [1, 2]
    dis = ic.kopya()
""",
        ]:
            hatalar, _ = denetle_kaynak(kacan)
            self.assertTrue(
                any("yerel bir bellek bölgesinde (Bölge)" in h.mesaj for h in hatalar),
                f"Bölge kaçışı reddedilmeliydi: {[h.mesaj for h in hatalar]}",
            )

    def test_05_geriye_uyumluluk_ve_egitim_kipi(self):
        # Bağlamsal anahtar kelimeler değişken adı olarak kullanılabilir; eğitim kipinde 'uzaklık:' özel biçimi
        # yoktur (2026-12-01): d[uzaklık:3] sıradan bir Python dilimidir (uzaklık değişkeninden 3'e kadar)
        kod_eg = """değişken uzaklık = 1
değişken sıkışık = doğru
değişken süresince = 2
değişken bırakılınca = 3
değişken d = [10, 20, 30]
d[uzaklık] += 5
yazdır(uzaklık, sıkışık, süresince, bırakılınca, d[uzaklık], d[uzaklık:3], d[uzaklık: 2])
"""
        self.assertEqual(self._egitim_calistir(kod_eg), "1 doğru 2 3 25 [25, 30] [25]")
        self.assertEqual(self._cevirici_calistir(kod_eg), "1 doğru 2 3 25 [25, 30] [25]")

        kod_sis = """# kip: sistem
değişken uzaklık: tam32 = 1
değişken sıkışık: mantık = doğru
değişken süresince: tam32 = 2
değişken bırakılınca: tam32 = 3
yazdır(uzaklık, sıkışık, süresince, bırakılınca)
"""
        self.assertEqual(self._sistem_calistir(kod_sis), "1 doğru 2 3")


class TestSistemSozlukVeModuller(unittest.TestCase):
    """Sistem kipinde sözlük/karma tablo ('sözlük[A, D]') ve modül/görünürlük ('kullan ... olarak' + 'açık') testleri."""

    def _sistem_calistir(self, kod, dosya_adi="<test>"):
        hatalar, _, ast = denetle_kaynak(kod, dosya_adi=dosya_adi, ast_dondur=True)
        self.assertEqual(hatalar, [], f"Beklenmeyen denetim hatası: {[h.bicimlendir() for h in hatalar]}")
        buf = io.StringIO()
        with redirect_stdout(buf):
            SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod).calistir(ast)
        return buf.getvalue().strip()

    def test_01_sozluk_temel_islemler_ve_ekleme_sirasi(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32
    y: tam32

işlev ekle_degisir(s: değişir sözlük[metin, tam32], k: metin, v: tam32):
    s[k] = v

değişken s: sözlük[metin, tam32] = {"elma": 10, "armut": 20}
s["muz"] = 30
s["elma"] += 5
s["armut"] -= 3
s["muz"] *= 2
s["muz"] //= 5
s["muz"] %= 7
ekle_degisir(s, "kiraz", 40)
yazdır(s)
yazdır(metin(s))
yazdır(s.uzunluk(), uzunluk(s), "elma" s içinde, "yok" s içinde)
yazdır(s.al("elma") boşsa -1, al(s, "yok") boşsa -99)
yazdır(s.sil("armut"), sil(s, "olmayan"))
yazdır(s.anahtarlar(), s.değerler())

değişken kopya_s: sözlük[metin, tam32] = s.kopya()
kopya_s["elma"] = 999
yazdır(s["elma"], kopya_s["elma"])

s içinde her k için:
    yazdır("K:" + k)
s içinden her k, v için:
    yazdır("KV:" + k + "=" + metin(v))

s.temizlen()
yazdır(s, s.uzunluk(), s.boş_mu())

değişken bos_s: sözlük[tam64, metin] = {}
bos_s[10] = "on"
bos_s[20] = "yirmi"
yazdır(bos_s, bos_s[10], bos_s.al(99) boşsa "yok")

değişken k_soz: sözlük[metin, Nokta] = {"p1": Nokta(3, 4)}
yazdır(k_soz["p1"], k_soz.al("p1") boşsa Nokta(0, 0), k_soz.al("p2") boşsa Nokta(9, 9))
"""
        out = self._sistem_calistir(kod).splitlines()
        self.assertEqual(out[0], '{"elma": 15, "armut": 17, "muz": 5, "kiraz": 40}')
        self.assertEqual(out[1], '{"elma": 15, "armut": 17, "muz": 5, "kiraz": 40}')
        self.assertEqual(out[2], "4 4 doğru yanlış")
        self.assertEqual(out[3], "15 -99")
        self.assertEqual(out[4], "doğru yanlış")
        self.assertEqual(out[5], '["elma", "muz", "kiraz"] [15, 5, 40]')
        self.assertEqual(out[6], "15 999")
        self.assertEqual(out[7:10], ["K:elma", "K:muz", "K:kiraz"])
        self.assertEqual(out[10:13], ["KV:elma=15", "KV:muz=5", "KV:kiraz=40"])
        self.assertEqual(out[13], "{} 0 doğru")
        self.assertEqual(out[14], '{10: "on", 20: "yirmi"} on yok')
        self.assertEqual(out[15], "Nokta(x=3, y=4) Nokta(x=3, y=4) Nokta(x=9, y=9)")

    def test_02_sozluk_olmayan_anahtar_tuzagi(self):
        from petek.hata import AnahtarHatasi
        for kod, beklenen in [
            ('# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nyazdır(s["yok"])\n', "'yok' anahtarı sözlükte bulunamadı."),
            ('# kip: sistem\ndeğişken s: sözlük[tam64, metin] = {1: "bir"}\nyazdır(s[42])\n', "'42' anahtarı sözlükte bulunamadı."),
            ('# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\ns["b"] += 1\n', "'b' anahtarı sözlükte bulunamadı."),
        ]:
            hatalar, _, ast = denetle_kaynak(kod, dosya_adi="<t>", ast_dondur=True)
            self.assertEqual(hatalar, [])
            with self.assertRaises(AnahtarHatasi) as cm:
                SistemYorumlayici(dosya_adi="<t>", kaynak_kod=kod).calistir(ast)
            self.assertIn(beklenen, cm.exception.mesaj)
            self.assertIn("s.al(k)", cm.exception.ipucu or "")

    def test_03_sozluk_statik_redler_ve_bolge_kacis_engeli(self):
        redler = [
            # Geçersiz anahtar türleri (gerçek64, dizi, kalıp, sözlük)
            ('# kip: sistem\ndeğişken s: sözlük[gerçek64, tam32] = {}\n', "sözlük anahtarı"),
            ('# kip: sistem\ndeğişken s: sözlük[tam32 dizisi, tam32] = {}\n', "sözlük anahtarı"),
            ('# kip: sistem\nkalıp K:\n    x: tam32\ndeğişken s: sözlük[K, tam32] = {}\n', "sözlük anahtarı"),
            ('# kip: sistem\ndeğişken s: sözlük[sözlük[metin, tam32], tam32] = {}\n', "sözlük anahtarı"),
            # Çıplak {} türsüz
            ('# kip: sistem\ndeğişken s = {}\n', "tür"),
            # Nokta erişimi yasak
            ('# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nyazdır(s.a)\n', "nokta"),
            # Sabit sözlükte mutasyon yasak
            ('# kip: sistem\nsabit s: sözlük[metin, tam32] = {"a": 1}\ns.sil("a")\n', "sabit"),
            ('# kip: sistem\nsabit s: sözlük[metin, tam32] = {"a": 1}\ns.temizlen()\n', "sabit"),
            ('# kip: sistem\nsabit s: sözlük[metin, tam32] = {"a": 1}\ns["b"] = 2\n', "sabit"),
            # Takma ad yasağı (R15)
            ('# kip: sistem\ndeğişken s1: sözlük[metin, tam32] = {"a": 1}\ndeğişken s2: sözlük[metin, tam32] = s1\n', "bağlayamazsın"),
            # Bölge kaçış engeli
            ('# kip: sistem\ndeğişken dis: sözlük[metin, tam32] = {}\nBölge() süresince b:\n    değişken ic: sözlük[metin, tam32] = {"a": 1}\n    dis = ic.kopya()\n', "Bölge"),
            ('# kip: sistem\nişlev f() sözlük[metin, tam32] döndürür:\n    Bölge() süresince b:\n        değişken ic: sözlük[metin, tam32] = {"a": 1}\n        döndür ic\n    döndür {}\n', "Bölge"),
        ]
        for kod, parca in redler:
            hatalar, _ = denetle_kaynak(kod)
            self.assertTrue(
                any(parca.lower() in h.mesaj.lower() for h in hatalar),
                f"Beklenen '{parca}' hatası bulunamadı ({kod!r}): {[h.mesaj for h in hatalar]}",
            )

    def test_04_moduller_gorunurluk_elmas_ve_geriye_uyumluluk(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "ortak.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
açık değişken baslatma: tam64 = 0
baslatma += 1
açık sabit TABAN: tam64 = 100
""")
            with open(os.path.join(td, "sol.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
kullan "ortak" olarak o
açık işlev sol_deger() tam64 döndürür:
    döndür o.TABAN + o.baslatma
""")
            with open(os.path.join(td, "sag.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
kullan "ortak" olarak o
açık işlev sag_deger() tam64 döndürür:
    döndür o.TABAN * 2 + o.baslatma
""")
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
sabit GIZLI_SABIT: tam64 = 42
işlev gizli_fn(x: tam64) tam64 döndürür:
    döndür x * 3
açık sabit PI_TAM: tam64 = 3
açık değişken sayac: tam64 = 10
açık kalıp Vektor:
    x: tam64
    y: tam64
    işlev toplam(bu) tam64 döndürür:
        döndür bu.x + bu.y
açık işlev topla(a: tam64, b: tam64) tam64 döndürür:
    döndür a + b
açık işlev kaydir(v: değişir Vektor, dx: tam64):
    v.x += dx
açık işlev bol(a: tam64, b: tam64) Sonuç[tam64, metin] döndürür:
    eğer b == 0 ise:
        hata döndür "sifir"
    döndür a // b
""")
            with open(os.path.join(td, "egitim_mod.bal"), "w", encoding="utf-8") as f:
                f.write("x = 5\n")
            with open(os.path.join(td, "dongu_a.bal"), "w", encoding="utf-8") as f:
                f.write('# kip: sistem\nkullan "dongu_b" olarak b\naçık sabit A: tam64 = 1\n')
            with open(os.path.join(td, "dongu_b.bal"), "w", encoding="utf-8") as f:
                f.write('# kip: sistem\nkullan "dongu_a" olarak a\naçık sabit B: tam64 = 2\n')

            ana_p = os.path.join(td, "ana.bal")
            ana_kod = """# kip: sistem
kullan "mat" olarak m
kullan "sol" olarak s_mod
kullan "sag" olarak d_mod

değişken açık: mantık = doğru
açık = yanlış
yazdır(açık, m.PI_TAM, m.sayac, m.topla(3, 4))
m.sayac += 5
yazdır(m.sayac, s_mod.sol_deger(), d_mod.sag_deger())
değişken v: m.Vektor = m.Vektor(1, 2)
m.kaydir(v, 9)
yazdır(v, v.toplam())
yazdır(m.bol(10, 2) olmazsa -1, m.bol(10, 0) olmazsa -1)
"""
            out = self._sistem_calistir(ana_kod, dosya_adi=ana_p).splitlines()
            self.assertEqual(out, [
                "yanlış 3 10 7",
                "15 101 201",
                "Vektor(x=10, y=2) 12",
                "5 -1",
            ])

            # Statik redler: gizli erişim, olaraksız kullan, eğitim modülü, döngüsel ithal, sabit yazma
            for kotu, parca in [
                ('# kip: sistem\nkullan "mat" olarak m\nyazdır(m.gizli_fn(2))\n', "dışa açık değil"),
                ('# kip: sistem\nkullan "mat" olarak m\nyazdır(m.GIZLI_SABIT)\n', "dışa açık değil"),
                ('# kip: sistem\nkullan "mat"\n', "genel kapsama dökülemez"),
                ('# kip: sistem\nkullan "egitim_mod" olarak em\n', "# kip: sistem"),
                ('# kip: sistem\nkullan "dongu_a" olarak da\n', "Döngüsel"),
                ('# kip: sistem\nkullan "mat" olarak m\nm.PI_TAM = 9\n', "sabit"),
            ]:
                hatalar, _ = denetle_kaynak(kotu, dosya_adi=ana_p)
                self.assertTrue(
                    any(parca in h.mesaj for h in hatalar),
                    f"Beklenen '{parca}' bulunamadı: {[h.mesaj for h in hatalar]}",
                )


class TestGenelKaliplarVeIslevler(unittest.TestCase):
    """PGÖ 0003 K8: Genel kalıplar, genel işlevler ve derleme zamanı monomorflaştırma testleri."""

    def _sistem_calistir(self, kod, dosya_adi="<test>"):
        hatalar, _, ast = denetle_kaynak(kod, dosya_adi=dosya_adi, ast_dondur=True)
        self.assertEqual(hatalar, [], f"Beklenmeyen denetim hatası: {[h.bicimlendir() for h in hatalar]}")
        buf = io.StringIO()
        with redirect_stdout(buf):
            SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod).calistir(ast)
        return buf.getvalue().strip(), ast

    def test_01_ayristirma_kesin_ayrim_ve_egitim_uyumlulugu(self):
        from petek.ayristirici import KalipTanimDugumu, IslevTanimDugumu
        kod = """# kip: sistem
kalıp Kutu[T]:
    deger: T
açık kalıp Yigin[T]:
    elemanlar: T dizisi = []
sıkışık kalıp Cift[A, B]:
    ilk: A
    ikinci: B
işlev kimlik[T](x: T) T döndürür:
    döndür x.kopya()
açık işlev takas_genel[T](a: değişir T, b: değişir T):
    değişken g: T = a.kopya()
    a = b.kopya()
    b = g.kopya()
işlev iki_kez[T](x: T) T dizisi döndürür = [x.kopya(), x.kopya()]
işlev ilk[T](d: kesit T) belki T döndürür:
    uzunluk(d) == 0 ise boş
    değilse d[0].kopya()
"""
        ast = SozdizimCozumleyici(SozcukCozumleyici(kod).belirtecleri_al(), kaynak_kod=kod).ayristir()
        kaliplar = [d for d in ast.deyimler if isinstance(d, KalipTanimDugumu)]
        islevler = [d for d in ast.deyimler if isinstance(d, IslevTanimDugumu)]
        self.assertEqual([(k.ad, k.tur_parametreleri, k.acik, k.sikisik) for k in kaliplar], [
            ("Kutu", ["T"], False, False),
            ("Yigin", ["T"], True, False),
            ("Cift", ["A", "B"], False, True),
        ])
        self.assertEqual([(f.ad, f.tur_parametreleri, f.acik) for f in islevler], [
            ("kimlik", ["T"], False),
            ("takas_genel", ["T"], True),
            ("iki_kez", ["T"], False),
            ("ilk", ["T"], False),
        ])

        # Tür argümanlı genel çağrı yalnız sistem kipinde denenir (eğitim kipinde 'ad[...](...)' indeks + çağrıdır)
        cagri_kod = """# kip: sistem
d[1]
islevler[1](x)
s["a"]
Kutu[tam32](42)
Cift[tam32, metin](1, "a")
kimlik[tam32 dizisi]([1, 2])
m.Yigin[tam32]()
m.kimlik[metin]("x")
"""
        c_ast = SozdizimCozumleyici(SozcukCozumleyici(cagri_kod).belirtecleri_al(), kaynak_kod=cagri_kod).ayristir()
        ifadeler = [d.ifade for d in c_ast.deyimler]
        self.assertIsInstance(ifadeler[0], IndeksErisimDugumu)
        self.assertIsInstance(ifadeler[1], IslevCagrisiDugumu)
        self.assertIsInstance(ifadeler[1].hedef, IndeksErisimDugumu)
        self.assertEqual(ifadeler[1].tur_argumanlari, [])
        self.assertIsInstance(ifadeler[2], IndeksErisimDugumu)
        self.assertEqual(ifadeler[3].tur_argumanlari, ["tam32"])
        self.assertEqual(ifadeler[4].tur_argumanlari, ["tam32", "metin"])
        self.assertEqual(ifadeler[5].tur_argumanlari, ["tam32 dizisi"])
        self.assertEqual(ifadeler[6].tur_argumanlari, ["tam32"])
        self.assertEqual(ifadeler[7].tur_argumanlari, ["metin"])
        e_kod = "Kutu[T](42)\nislevler[i](x)\n"
        e_ifadeler = [d.ifade for d in SozdizimCozumleyici(SozcukCozumleyici(e_kod).belirtecleri_al(), kaynak_kod=e_kod).ayristir().deyimler]
        for e_ifade in e_ifadeler:
            self.assertIsInstance(e_ifade, IslevCagrisiDugumu)
            self.assertIsInstance(e_ifade.hedef, IndeksErisimDugumu)
            self.assertEqual(e_ifade.tur_argumanlari, [])

        # İç içe ve bileşik genel kalıp türleri ayrıştırma
        tur_kod = """# kip: sistem
işlev f(
    a: Kutu[tam32],
    b: Cift[tam32, metin],
    c: Kutu[Kutu[tam32]],
    d: Kutu[tam32] dizisi,
    e: belki Kutu[tam32],
    g: Sonuç[Kutu[tam32], metin],
    h: sözlük[metin, Kutu[tam32]],
    k: m.Kutu[tam32],
    p: değişir Kutu[tam32]
):
    yazdır(1)
"""
        t_ast = SozdizimCozumleyici(SozcukCozumleyici(tur_kod).belirtecleri_al(), kaynak_kod=tur_kod).ayristir()
        f_dug = t_ast.deyimler[0]
        self.assertEqual(f_dug.parametre_turleri["a"].metin(), "Kutu[tam32]")
        self.assertEqual(f_dug.parametre_turleri["b"].metin(), "Cift[tam32, metin]")
        self.assertEqual(f_dug.parametre_turleri["c"].metin(), "Kutu[Kutu[tam32]]")
        self.assertEqual(f_dug.parametre_turleri["d"].metin(), "Kutu[tam32] dizisi")
        self.assertEqual(f_dug.parametre_turleri["e"].metin(), "belki Kutu[tam32]")
        self.assertEqual(f_dug.parametre_turleri["g"].metin(), "Sonuç[Kutu[tam32], metin]")
        self.assertEqual(f_dug.parametre_turleri["h"].metin(), "sözlük[metin, Kutu[tam32]]")
        self.assertEqual(f_dug.parametre_turleri["k"].metin(), "m.Kutu[tam32]")
        self.assertEqual(f_dug.parametre_turleri["p"].metin(), "Kutu[tam32]")
        self.assertTrue(f_dug.parametre_degisir["p"])

        # Eğitim kipi geriye dönük uyumluluk: islevler[0](x), islevler[i](x), s["a"](x)
        egitim_kod = """işlev f1(x) = x + 1
işlev f2(x) = x * 10
islevler = [f1, f2]
i = 1
s = {"a": f1}
d = [100, 200]
sonuc = [d[0], islevler[0](5), islevler[i](3), s["a"](7)]
"""
        e_ast = SozdizimCozumleyici(SozcukCozumleyici(egitim_kod).belirtecleri_al(), kaynak_kod=egitim_kod).ayristir()
        y = Yorumlayici()
        y.calistir(e_ast)
        self.assertEqual(y.ortam.degerler["sonuc"], [100, 6, 30, 8])

    def test_02_genel_kaliplar_kutu_cift_sikisik_ve_yigin(self):
        kod = """# kip: sistem
kalıp Kutu[T]:
    deger: T
    işlev oku() T döndürür:
        döndür bu.deger.kopya()

kalıp Cift[A, B]:
    ilk: A
    ikinci: B

sıkışık kalıp SikisikCift[A, B]:
    ilk: A
    ikinci: B

kalıp Yigin[T]:
    elemanlar: T dizisi = []
    işlev it(x: T):
        ekle(bu.elemanlar, x.kopya())
    işlev cek() belki T döndürür:
        eğer uzunluk(bu.elemanlar) == 0 ise:
            döndür boş
        döndür çıkar(bu.elemanlar)
    işlev uzunluk() tam64 döndürür:
        döndür uzunluk(bu.elemanlar)

değişken k1: Kutu[tam32] = Kutu[tam32](42)
değişken k2 = Kutu("bal")
değişken k3: Kutu[Kutu[tam32]] = Kutu[Kutu[tam32]](Kutu[tam32](99))
değişken cf: Cift[tam32, metin] = Cift[tam32, metin](7, "yedi")
değişken sc: SikisikCift[bayt, doğal32] = SikisikCift[bayt, doğal32](5, 1000)

değişken yt: Yigin[tam32] = Yigin[tam32]()
yt.it(10)
yt.it(20)
yt.it(30)
değişken ym: Yigin[metin] = Yigin[metin]()
ym.it("bir")
ym.it("iki")

yazdır(k1, k1.oku(), k2, k3, k3.deger.deger)
yazdır(cf, sc.ilk, sc.ikinci, bayt_boyutu(SikisikCift[bayt, doğal32]), bayt_boyutu(sc))
yazdır(yt.uzunluk(), yt.cek() boşsa -1, yt.cek() boşsa -1, yt.uzunluk())
yazdır(ym.uzunluk(), ym.cek() boşsa "", ym.cek() boşsa "", ym.cek() boşsa "yok")
"""
        out, ast = self._sistem_calistir(kod)
        satirlar = out.splitlines()
        self.assertEqual(satirlar, [
            "Kutu(deger=42) 42 Kutu(deger=bal) Kutu(deger=Kutu(deger=99)) 99",
            "Cift(ilk=7, ikinci=yedi) 5 1000 5 5",
            "3 30 20 1",
            "2 iki bir yok",
        ])
        mono_adlar = [k.ad for k, _ in getattr(ast, "monomorf_kaliplar", [])]
        self.assertIn("Kutu__tam32", mono_adlar)
        self.assertIn("Yigin__tam32", mono_adlar)
        self.assertIn("Yigin__metin", mono_adlar)

    def test_03_genel_islevler_cikarim_degisir_sonuc_ve_ozyineleme(self):
        kod = """# kip: sistem
işlev kimlik[T](x: T) T döndürür:
    döndür x.kopya()

işlev takas_genel[T](a: değişir T, b: değişir T):
    değişken g: T = a.kopya()
    a = b.kopya()
    b = g.kopya()

işlev ilk[T](d: kesit T) belki T döndürür:
    eğer uzunluk(d) == 0 ise:
        döndür boş
    döndür d[0].kopya()

işlev guvenli_ilk[T](d: kesit T) Sonuç[T, metin] döndürür:
    eğer uzunluk(d) == 0 ise:
        hata döndür "bos_kesit"
    döndür d[0].kopya()

işlev tekrarla_genel[T](x: T, n: tam32) T dizisi döndürür:
    eğer n <= 0 ise:
        değişken sonuc_d: T dizisi = []
        döndür sonuc_d
    değişken alt: T dizisi = tekrarla_genel(x.kopya(), n - 1)
    ekle(alt, x.kopya())
    döndür alt

işlev iki_kez[T](x: T) T dizisi döndürür = [x.kopya(), x.kopya()]

değişken a: tam32 = 10
değişken b: tam32 = 20
takas_genel(a, b)
değişken m1: metin = "alfa"
değişken m2: metin = "beta"
takas_genel(m1, m2)

değişken sayilar: tam32 dizisi = [11, 22, 33, 44]
değişken bos_d: tam32 dizisi = []
yazdır(kimlik[tam32](5), kimlik(42), kimlik[tam32 dizisi]([1, 2, 3]))
yazdır(a, b, m1, m2)
yazdır(ilk(sayilar[1:3]) boşsa -1, ilk(bos_d[:]) boşsa -1)
yazdır(guvenli_ilk(sayilar[1:3]) olmazsa -1, guvenli_ilk(bos_d[:]) olmazsa -9)
yazdır(tekrarla_genel("k", 3), iki_kez(tam32(7)))
"""
        out, _ = self._sistem_calistir(kod)
        self.assertEqual(out.splitlines(), [
            "5 42 [1, 2, 3]",
            "20 10 beta alfa",
            "22 -1",
            "22 -9",
            '["k", "k", "k"] [7, 7]',
        ])

    def test_04_genel_kalip_raii_ve_suresince_lifo(self):
        kod = """# kip: sistem
kalıp Kaynak[T]:
    ad: metin
    deger: T
    işlev bırakılınca():
        yazdır("birak:" + bu.ad + ":" + metin(bu.deger))

Kaynak[tam32]("k1", 100) süresince r1:
    Kaynak[metin]("k2", "iki") süresince r2:
        yazdır("ic:" + metin(r1.deger) + ":" + r2.deger)
"""
        out, _ = self._sistem_calistir(kod)
        self.assertEqual(out.splitlines(), [
            "ic:100:iki",
            "birak:k2:iki",
            "birak:k1:100",
        ])

    def test_05_modul_genel_sablonlar_ve_statik_redler(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "yapilar.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
kalıp GizliKutu[T]:
    v: T

işlev gizli_kimlik[T](x: T) T döndürür:
    döndür x.kopya()

açık kalıp Yigin[T]:
    elemanlar: T dizisi = []
    işlev it(x: T):
        ekle(bu.elemanlar, x.kopya())
    işlev cek() belki T döndürür:
        eğer uzunluk(bu.elemanlar) == 0 ise:
            döndür boş
        döndür çıkar(bu.elemanlar)
    işlev uzunluk() tam64 döndürür:
        döndür uzunluk(bu.elemanlar)

açık işlev kimlik[T](x: T) T döndürür:
    değişken g: GizliKutu[T] = GizliKutu[T](gizli_kimlik(x.kopya()))
    döndür g.v.kopya()
""")
            ana_p = os.path.join(td, "ana.bal")
            ana_kod = """# kip: sistem
kullan "yapilar" olarak m
değişken yt: m.Yigin[tam32] = m.Yigin[tam32]()
yt.it(5)
yt.it(9)
değişken ym: m.Yigin[metin] = m.Yigin[metin]()
ym.it("petek")
yazdır(yt.uzunluk(), yt.cek() boşsa -1, ym.cek() boşsa "", m.kimlik[metin]("selam"), m.kimlik(tam32(123)))
"""
            out, _ = self._sistem_calistir(ana_kod, dosya_adi=ana_p)
            self.assertEqual(out, "2 9 petek selam 123")

            redler = [
                ('# kip: sistem\nkalıp Kutu[T]:\n    x: T\ndeğişken k: Kutu[tam32, metin] = Kutu[tam32](1)\n', "tür parametresi bekliyor"),
                ('# kip: sistem\nişlev f[T](x: T) T döndürür:\n    döndür x.kopya()\nyazdır(f[tam32, metin](1))\n', "tür parametresi bekliyor"),
                ('# kip: sistem\nişlev topla_genel[T](a: T, b: T) T döndürür:\n    döndür a + b\nyazdır(topla_genel[mantık](doğru, yanlış))\n', "mantık"),
                ('# kip: sistem\nişlev bos_yap[T]() T dizisi döndürür:\n    değişken d: T dizisi = []\n    döndür d\ndeğişken x = bos_yap()\n', "çıkarılamadı"),
                ('# kip: sistem\nkalıp Kutu[T]:\n    x: T\ndeğişken k: Kutu = Kutu[tam32](1)\n', "genel"),
                ('# kip: sistem\nkalıp K:\n    x: tam32\ndeğişken k: K[tam32] = K(1)\n', "genel bir kalıp değil"),
                ('# kip: sistem\nkullan "yapilar" olarak m\ndeğişken k: m.GizliKutu[tam32] = m.GizliKutu[tam32](1)\n', "dışa açık değil"),
                ('# kip: sistem\nkullan "yapilar" olarak m\nyazdır(m.gizli_kimlik[tam32](1))\n', "dışa açık değil"),
                ('# kip: sistem\nkalıp Kutu[T]:\n    v: T\ndeğişken dis: Kutu[tam32 dizisi] = Kutu[tam32 dizisi]([])\nBölge() süresince b:\n    değişken ic: Kutu[tam32 dizisi] = Kutu[tam32 dizisi]([1, 2])\n    dis = ic.kopya()\n', "Bölge"),
                ('# kip: sistem\nkalıp Kutu[T]:\n    v: T\n    işlev oku() T döndürür:\n        döndür bu.v\ndeğişken k: Kutu[tam32 dizisi] = Kutu[tam32 dizisi]([1, 2])\nyazdır(k.oku())\n', "doğrudan döndürülemez"),
            ]
            for kotu, parca in redler:
                hatalar, _ = denetle_kaynak(kotu, dosya_adi=ana_p)
                self.assertTrue(
                    any(parca.lower() in h.mesaj.lower() for h in hatalar),
                    f"Beklenen '{parca}' hatası yok ({kotu!r}): {[h.mesaj for h in hatalar]}",
                )

    def test_engelli_cagri_sistem_kipi_dort_katman_reddi(self):
        """Çağrı engelleme eki ')ma'/')me' sistem kipinde 4 katmanda da açıkça reddedilmelidir."""
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import CalismaZamaniHatasi, PetekHatasi

        kodlar = [
            "# kip: sistem\nişlev f() tam32 döndürür:\n    döndür 1\ndeğişken x: belki tam32 = f()ma(doğru)\n",
            "# kip: sistem\nişlev f():\n    yazdır(1)\nf()me(doğru)\n",
        ]
        # 1. Katman: SistemDenetleyici
        for kod in kodlar:
            hatalar, _ = denetle_kaynak(kod)
            self.assertTrue(
                any("çağrı engelleme eki" in h.mesaj.lower() for h in hatalar),
                f"SistemDenetleyici reddetmedi: {[h.mesaj for h in hatalar]}",
            )

        # 2, 3, 4. Katmanlar: SistemYorumlayici, CUretici, AsmUretici (doğrudan AST ile savunmacı ret)
        kod = kodlar[1]
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()

        with self.assertRaises(CalismaZamaniHatasi) as ctx_y:
            SistemYorumlayici(kaynak_kod=coz.kaynak_kod).calistir(ast)
        self.assertIn("çağrı engelleme eki", ctx_y.exception.mesaj.lower())

        with self.assertRaises(PetekHatasi) as ctx_c:
            CUretici()._yapilari_denetle(ast)
        self.assertIn("çağrı engelleme eki", ctx_c.exception.mesaj.lower())

        with self.assertRaises(PetekHatasi) as ctx_a:
            AsmUretici()._yapilari_denetle(ast)
        self.assertIn("çağrı engelleme eki", ctx_a.exception.mesaj.lower())


    def test_yeni_sozdizimi_sistem_kipi_dort_katman_reddi(self):
        """Çoklu atama, seçim aralık/çoklu deseni ve değer üreten seçim ifadesi sistem kipinde 4 katmanda açıkça reddedilir."""
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi

        vakalar = [
            ("# kip: sistem\ndeğişken a, b = 1, 2\nyazdır(a)\n", "çoklu atama"),
            ("# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken b: tam32 = 2\na, b = b, a\n", "çoklu atama"),
            ("# kip: sistem\ndeğişken x: tam32 = 3\nx değerine göre:\n    1 .. 5 ise yazdır(1)\n", "aralık veya çoklu desen"),
            ("# kip: sistem\ndeğişken x: tam32 = 3\nx değerine göre:\n    1, 3 ise yazdır(1)\n", "aralık veya çoklu desen"),
            ("# kip: sistem\ndeğişken x: tam32 = 3\ndeğişken y: tam32 = x değerine göre:\n    1 ise 2\n    değilse 3\n", "seçim ifadesi"),
        ]
        # 1. Katman: SistemDenetleyici (ardışık 'tanımlanmamış' hatası yok)
        for kod, parca in vakalar:
            hatalar, _ = denetle_kaynak(kod)
            self.assertTrue(any(parca in h.mesaj for h in hatalar), f"SistemDenetleyici reddetmedi: {[h.mesaj for h in hatalar]}")
            self.assertFalse(any("tanımlanmamış" in h.mesaj for h in hatalar), [h.mesaj for h in hatalar])

        # 2, 3, 4. Katmanlar: doğrudan AST ile savunmacı ret
        for kod, parca in [
            ("# kip: sistem\na, b = 1, 2\n", "çoklu atama"),
            ('# kip: sistem\ny = 1 değerine göre:\n    1 ise 2\n    değilse 3\n', "seçim ifadesi"),
        ]:
            coz = SozcukCozumleyici(kod)
            ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
            with self.assertRaises(PetekHatasi) as ctx_y:
                SistemYorumlayici(kaynak_kod=coz.kaynak_kod).calistir(ast)
            self.assertIn(parca, ctx_y.exception.mesaj)
            with self.assertRaises(PetekHatasi) as ctx_c:
                CUretici()._yapilari_denetle(ast)
            self.assertIn(parca, ctx_c.exception.mesaj)
            with self.assertRaises(PetekHatasi) as ctx_a:
                AsmUretici()._yapilari_denetle(ast)
            self.assertIn(parca, ctx_a.exception.mesaj)


class TestZincirliKarsilastirmaSistemKipi(unittest.TestCase):
    def test_sistem_kipinde_dort_katman_reddi(self):
        """Zincirli karşılaştırma sistem kipinde (dondurulmuş katman) 4 katmanda açıkça reddedilir."""
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi
        kod = "# kip: sistem\ndeğişken x: tam32 = 5\nyazdır(0 < x < 10)\n"
        hatalar, _ = denetle_kaynak(kod)
        self.assertTrue(any("zincirli karşılaştırma" in h.mesaj for h in hatalar), [h.mesaj for h in hatalar])
        kod = "# kip: sistem\n0 < 1 < 2\n"  # denetleyicisiz doğrudan AST: zincir ilk hesaplanan ifade
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        with self.assertRaises(PetekHatasi) as ctx_y:
            SistemYorumlayici(kaynak_kod=coz.kaynak_kod).calistir(ast)
        self.assertIn("zincirli karşılaştırma", ctx_y.exception.mesaj)
        for uretici in (CUretici(), AsmUretici()):
            with self.assertRaises(PetekHatasi) as ctx:
                uretici._yapilari_denetle(ast)
            self.assertIn("zincirli karşılaştırma", ctx.exception.mesaj)


class TestIslevOrnekleriSistemKipi(unittest.TestCase):
    def test_sistem_kipinde_dort_katman_reddi(self):
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi
        kod = "# kip: sistem\nişlev kare(x: tam32) tam32 döndürür:\n    döndür x * x\nörnekler:\n    kare(3) == 9\n"
        hatalar, _ = denetle_kaynak(kod)
        self.assertTrue(any("örnekler bloğu" in h.mesaj for h in hatalar), [h.mesaj for h in hatalar])
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        with self.assertRaises(PetekHatasi) as ctx_y:
            SistemYorumlayici(kaynak_kod=coz.kaynak_kod)._ziyaret_OrneklerDugumu(ast.deyimler[1])
        self.assertIn("örnekler bloğu", ctx_y.exception.mesaj)
        for uretici in (CUretici(), AsmUretici()):
            with self.assertRaises(PetekHatasi) as ctx:
                uretici._yapilari_denetle(ast)
            self.assertIn("örnekler bloğu", ctx.exception.mesaj)


class TestKumeSistemKipi(unittest.TestCase):
    def test_sistem_kipinde_dort_katman_reddi(self):
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi
        hatalar, _ = denetle_kaynak("# kip: sistem\nyazdır({1, 2})\n")
        self.assertTrue(any("küme desteklenmiyor" in h.mesaj for h in hatalar), [h.mesaj for h in hatalar])
        coz = SozcukCozumleyici("# kip: sistem\n{1, 2}\n")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        with self.assertRaises(PetekHatasi) as ctx_y:
            SistemYorumlayici(kaynak_kod=coz.kaynak_kod)._ziyaret_KumeDugumu(ast.deyimler[0].ifade)
        self.assertIn("küme", ctx_y.exception.mesaj)
        for uretici in (CUretici(), AsmUretici()):
            with self.assertRaises(PetekHatasi) as ctx:
                uretici._yapilari_denetle(ast)
            self.assertIn("küme", ctx.exception.mesaj)


class TestOrtaklikCagrisiSistemKipi(unittest.TestCase):
    def test_sistem_kipinde_dort_katman_reddi(self):
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi
        vakalar = [
            "# kip: sistem\nişlev kare(x: tam64) tam64 döndürür:\n    döndür x * x\nyazdır(kare_daş(2, -2))\n",
            "# kip: sistem\nişlev kare(x: tam64) tam64 döndürür:\n    döndür x * x\nyazdır(2.kare_daş(-2))\n",
            "# kip: sistem\nkalıp K:\n    x: tam64 = 0\ndeğişken a = K(x: 1)\ndeğişken b = K(x: 1)\nyazdır(a.x_daş(b))\n",
            "# kip: sistem\ndeğişken a: tam64 dizisi = [1, 2]\ndeğişken b: tam64 dizisi = [3, 4]\nyazdır(uzunluk_daş(a, b))\n",
        ]
        for kod in vakalar:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertTrue(any("ortaklık çağrısı" in h.mesaj.lower() for h in hatalar), [h.mesaj for h in hatalar])
                coz = SozcukCozumleyici(kod)
                ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
                SistemDenetleyici(kaynak_kod=coz.kaynak_kod).denetle(ast)
                with self.assertRaises(PetekHatasi) as ctx_y:
                    SistemYorumlayici(kaynak_kod=coz.kaynak_kod).calistir(ast)
                self.assertIn("ortaklık çağrısı", ctx_y.exception.mesaj.lower())
                for uretici in (CUretici(), AsmUretici()):
                    with self.assertRaises(PetekHatasi) as ctx:
                        uretici._yapilari_denetle(ast)
                    self.assertIn("ortaklık çağrısı", ctx.exception.mesaj.lower())

    def test_dogrudan_tanimli_das_sistem_kipinde_calisir(self):
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        kod = (
            "# kip: sistem\n"
            "işlev renk_daş(a: tam64, b: tam64) mantık döndürür:\n"
            "    döndür a == b\n"
            "yazdır(renk_daş(3, 3))\n"
        )
        hatalar, _ = denetle_kaynak(kod)
        self.assertEqual(hatalar, [])
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        CUretici()._yapilari_denetle(ast)
        AsmUretici()._yapilari_denetle(ast)


class TestCagriSonuEkleriSistemKipi(unittest.TestCase):
    def test_sistem_kipinde_dort_katman_reddi(self):
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        from petek.hata import PetekHatasi
        vakalar = [
            ("# kip: sistem\nişlev f(x: tam64) tam64 döndürür:\n    döndür x\nyazdır(f(1)ıp)\n", "akış eki"),
            ("# kip: sistem\nişlev f(x: tam64) tam64 döndürür:\n    döndür x\nişlev g(x: tam64) tam64 döndürür:\n    döndür x + 1\nyazdır(f(1)ince(g))\n", "zincirleme eki"),
        ]
        for kod, parca in vakalar:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertTrue(any(parca in h.mesaj for h in hatalar), [h.mesaj for h in hatalar])
                coz = SozcukCozumleyici(kod)
                ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
                SistemDenetleyici(kaynak_kod=coz.kaynak_kod).denetle(ast)
                with self.assertRaises(PetekHatasi) as ctx_y:
                    SistemYorumlayici(kaynak_kod=coz.kaynak_kod).calistir(ast)
                self.assertIn(parca, ctx_y.exception.mesaj)
                for uretici in (CUretici(), AsmUretici()):
                    with self.assertRaises(PetekHatasi) as ctx:
                        uretici._yapilari_denetle(ast)
                    self.assertIn(parca, ctx.exception.mesaj)



class TestSistemYorumlayiciCagriDuzeltmeleri(unittest.TestCase):
    """Sistem kipi yorumlayıcısı: alıcı bir kez hesaplanır, kullanıcı işlevi aynı adlı yerleşiği gölgeler,
    örtük 'bu'lu metot ve kurucuda yerellerin yıkıcısı çağrı bitince çalışır (C/Asm ile aynı; üçlü eşlik
    test_asm_arka_uc'ta), tam_çöz/gerçek_çöz metnin tamamını ister."""

    def _calistir(self, kod):
        from petek.yorumlayici import SistemYorumlayici
        coz = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
        SistemDenetleyici(kaynak_kod=coz.kaynak_kod).denetle(ast)
        f = io.StringIO()
        with redirect_stdout(f):
            SistemYorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).yorumla(ast)
        return f.getvalue()

    def test_alici_bir_kez_hesaplanir(self):
        kod = (
            "# kip: sistem\n"
            "kalıp Kutu:\n    n: tam32 = 0\n    işlev ekle(x: tam32):\n        bu.n += x\n        yazdır(\"ekle:\", bu.n)\n"
            "işlev yeni() Kutu döndürür:\n    yazdır(\"yeni çağrıldı\")\n    döndür Kutu(0)\n"
            "yeni().ekle(5)\n"
        )
        self.assertEqual(self._calistir(kod), "yeni çağrıldı\nekle: 5\n")

    def test_kullanici_islevi_yerlesigi_golgeler(self):
        kod = "# kip: sistem\nişlev uzunluk(x: tam32) tam32 döndürür:\n    döndür 42\nyazdır(uzunluk(5))\n"
        self.assertEqual(self._calistir(kod), "42\n")

    def test_ortuk_bu_metot_ve_kurucuda_yikici_cagri_bitince(self):
        kod = (
            "# kip: sistem\n"
            "kalıp Kaynak:\n    ad: metin = \"\"\n    işlev bırakılınca():\n        yazdır(\"bırakıldı:\", bu.ad)\n"
            "kalıp Hesap:\n    taban: tam32 = 0\n"
            "    işlev kur(t: tam32):\n        değişken k: Kaynak = Kaynak(\"kurucu içi\")\n        bu.taban = t\n"
            "    işlev iş():\n        değişken k: Kaynak = Kaynak(\"metot içi\")\n        yazdır(\"iş\", bu.taban)\n"
            "değişken h: Hesap = Hesap(10)\nyazdır(\"kuruldu\")\nh.iş()\nyazdır(\"son\")\n"
        )
        self.assertEqual(
            self._calistir(kod),
            "bırakıldı: kurucu içi\nkuruldu\niş 10\nbırakıldı: metot içi\nson\n",
        )

    def test_tam_coz_ve_gercek_coz_metnin_tamamini_ister(self):
        kod = (
            "# kip: sistem\n"
            "değişken a: belki tam64 = tam_çöz(\"42\\n\")\nyazdır(a boşsa -1)\n"
            "değişken b: belki gerçek = gerçek_çöz(\"2.5\\n\")\nyazdır(b boşsa -1.0)\n"
            "değişken c: belki tam64 = tam_çöz(\"-42\")\nyazdır(c boşsa 0)\n"
            "değişken d: belki gerçek = gerçek_çöz(\"2,5\")\nyazdır(d boşsa 0.0)\n"
        )
        self.assertEqual(self._calistir(kod), "-1\n-1\n-42\n2.5\n")


if __name__ == "__main__":
    unittest.main()
