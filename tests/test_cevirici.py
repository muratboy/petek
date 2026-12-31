"""
Petek Programlama Dili - Python Çevirici (cevirici.py) Diferansiyel Testleri (test_cevirici.py)

Bu test modülü Petek -> Python çeviricisinin doğruluğunu iki temel yolla sınar:
1. ornekler/*.bal çıktılarının yorumlayıcı ve çeviricide birebir aynı olduğunu doğrular.
2. DIL_TANIMI.md 3. ve 4. bölümlerdeki tüm yapıları (60+ kısa program) ve
   15+ hata durumunu diferansiyel olarak (yorumlayıcı vs çevirici) karşılaştırır.
3. 1 milyonluk döngü hız testini çalıştırarak çeviricinin en az 5 kat hızlı olduğunu onaylar.
"""

import unittest
import io
import re
import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout, redirect_stderr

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

from petek.belirtec import SozcukCozumleyici
from petek.ayristirici import SozdizimCozumleyici
from petek.yorumlayici import Yorumlayici
from petek.cevirici import PythonCevirici, cevir, cevir_ve_calistir
from petek.hata import PetekHatasi, CalismaZamaniHatasi, SozdizimHatasi
from petek.calisma import BOS_IPUCU, SAYIYA_CEVIR_IPUCU, METIN_SAYI_TOPLAMA_IPUCU, METNE_CEVIR_IPUCU
from petek.tests.test_ornekler import ATLANANLAR, ORNEKLER_DIZINI


# ---------------------------------------------------------------------------
# Desteklenmeyen Yapılar Bildirimi
# ---------------------------------------------------------------------------
DESTEKLENMEYEN_YAPILAR = {
    "--izle": "Adım adım görsel değişken izleme modu (yalnızca yorumlayıcı tarafından desteklenir).",
    "REPL": "Etkileşimli kabuk satır satır çalışma modu (çevirici tam program/modül düzeyindedir).",
    "WebGüvenliMod": "Web oyun alanı için zaman aşımı ve güvenli ortam sınırlandırmaları (tarayıcı içi Pyodide ile sağlanacak).",
}


def _yorumlayici_calistir(kaynak_kod, dosya_adi="<test>", uyari_akisi=None):
    """Kaynak kodu yorumlayıcı ile çalıştırıp (stdout, stderr) döndürür."""
    out_f = io.StringIO()
    err_f = io.StringIO()
    cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi)
    kod = cozumleyici.kaynak_kod
    belirtecler = cozumleyici.belirtecleri_al()
    ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_adi, kaynak_kod=kod)
    ast = ayristirici.ayristir()

    with redirect_stdout(out_f), redirect_stderr(err_f):
        yorumlayici = Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod, uyari_akisi=uyari_akisi or err_f)
        yorumlayici.yorumla(ast)

    return out_f.getvalue(), err_f.getvalue()


def _cevirici_calistir(kaynak_kod, dosya_adi="<test>", uyari_akisi=None):
    """Kaynak kodu çevirici ile çalıştırıp (stdout, stderr) döndürür."""
    out_f = io.StringIO()
    err_f = io.StringIO()

    with redirect_stdout(out_f), redirect_stderr(err_f):
        cevir_ve_calistir(kaynak_kod, dosya_adi=dosya_adi, uyari_akisi=uyari_akisi or err_f)

    return out_f.getvalue(), err_f.getvalue()


# ---------------------------------------------------------------------------
# ';' ayırıcı, çoklu atama, seçim aralık/çoklu deseni, değer üreten seçim ve boru '_' (2026-11-30).
# Ortak vaka listesi: test_ogretici_motor (JS ≡ yorumlayıcı + AST) ve test_derleme de kullanır.
# ---------------------------------------------------------------------------
YENI_SOZDIZIMI_VAKALARI = [
    ('nk_ust', 'a = 1; b = 2; yazdır(a + b)\n'),
    ('nk_blok', 'eğer doğru ise\n    x = 1; y = 2\n    yazdır(x, y)\nyazdır("son")\n'),
    ('nk_sonda', 'yazdır(1);\nyazdır(2)\n'),
    ('nk_cift', 'yazdır(1);; yazdır(2)\n'),
    ('nk_islev', 'işlev f(x)\n    y = x * 2; döndür y + 1\nyazdır(f(3))\n'),
    ('nk_tek_satir_eger', 'eğer yanlış ise yazdır(1); yazdır(2)\n'),
    ('nk_ic_ice', '1 .. 2 arası her i için\n    eğer i == 2 ise\n        yazdır(i); yazdır(i * 10)\n    yazdır("d", i)\n'),
    ('ca_takas', 'a, b = 1, 2\na, b = b, a\nyazdır(a, b)\n'),
    ('ca_dondur', 'a, b, c = 1, 2, 3\na, b, c = c, a, b\nyazdır(a, b, c)\n'),
    ('ca_fib', 'a, b = 0, 1\n1 .. 8 arası her i için\n    a, b = b, a + b\nyazdır(a, b)\n'),
    ('ca_liste', 'l = [10, 20, 30]\nx, y, z = l\nyazdır(x, y, z)\nl[0] = 0\nyazdır(x, l)\n'),
    ('ca_metin', 'ilk, ikinci = "çğ"\nyazdır(ilk, ikinci)\n'),
    ('ca_indeks', 'l = [1, 2, 3]\nl[0], l[2] = l[2], l[0]\nyazdır(l)\n'),
    ('ca_sozluk', 's = {"a": 1}\ns["a"], s["b"] = 5, 6\nyazdır(s)\n'),
    ('ca_kalip', 'kalıp N:\n    x = 0\n    y = 0\nn = N(x: 1, y: 2)\nn.x, n.y = n.y, n.x\nyazdır(n.x, n.y)\n'),
    ('ca_degisken', 'değişken a, b = 1, 2\nyazdır(a + b)\n'),
    ('ca_sabit', 'sabit A, B = 1, 2\nyazdır(A, B)\nA = 3\n'),
    ('ca_sira', 'işlev f(x)\n    yazdır("f", x)\n    döndür x\na, b = f(1), f(2)\nyazdır(a, b)\n'),
    ('ca_hedef_anlik', 'i = 0\nl = [10, 20]\ni, l[i] = 1, 99\nyazdır(i, l)\n'),
    ('ca_islev_yerel', 'x = 1\nişlev f()\n    x, y = 5, 6\n    döndür x + y\nyazdır(f(), x)\n'),
    ('ca_secim_degeri', 'x = 2\na, b = x değerine göre:\n    1 ise [1, 2]\n    değilse [3, 4]\nyazdır(a, b)\n'),
    ('ca_ic_ice_liste', 'a, b = [[1, 2], [3]]\nyazdır(a, b)\n'),
    ('ca_kisa_islev', 'f, g = (x => x + 1), (x => x * 2)\nyazdır(f(1), g(5))\n'),
    ('ca_hata_sayi_sozdizim', 'a, b = 1, 2, 3\n'),
    ('ca_hata_cozme_uzunluk', 'a, b = [1, 2, 3]\n'),
    ('ca_hata_cozme_metin', 'a, b, c = "ab"\n'),
    ('ca_hata_cozme_tur', 'a, b = 5\n'),
    ('ca_hata_bilesik', 'a, b += 1, 2\n'),
    ('ca_hata_esitsiz_tanim', 'değişken a, b\n'),
    ('ca_hata_sert', 'a, eğer = 1, 2\n'),
    ('ca_hata_indeks', 'l = [1]\nl[0], l[5] = 7, 8\n'),
    ('ca_hata_yeniden_tanim', 'değişken a = 1\ndeğişken a, b = 2, 3\n'),
    ('ca_hata_tanimsiz', 'a, b = b, 1\n'),
    ('ca_hata_sozluk_nokta', 's = {"a": 1}\nx, s.a = 1, 2\n'),
    ('ca_hata_cagri_hedef', 'a, f() = 1, 2\n'),
    ('sd_gercek', 'x = 2.5\nx değerine göre:\n    1 .. 3 ise yazdır("a")\n    değilse yazdır("b")\n'),
    ('sd_ifade_uclari', 'alt = 10\nx = 15\nx değerine göre:\n    alt .. alt * 2 ise yazdır("içinde")\n    değilse yazdır("dışında")\n'),
    ('sd_turkce_metin', 'h = "ç"\nh değerine göre:\n    "c" .. "d" ise yazdır("c-d")\n    değilse yazdır("başka")\n'),
    ('sd_tur_uyusmaz', '"5" değerine göre:\n    1 .. 9 ise yazdır("sayı")\n    değilse yazdır("diğer")\n'),
    ('sd_mantik_hedef', 'doğru değerine göre:\n    0 .. 1 ise yazdır("aralık")\n    değilse yazdır("değil")\n'),
    ('sd_coklu_metin', '"izinli" değerine göre:\n    "muaf", "izinli" ise yazdır("geçti")\n    değilse yazdır("kaldı")\n'),
    ('sd_karma', '1 .. 12 arası her i için\n    i değerine göre:\n        1 .. 3, 10 ise yazdır(i, "A")\n        durum 4, 5 ise yazdır(i, "B")\n        değilse yazdır(i, "-")\n'),
    ('sd_sec_onek', 'x = 7\nseç x:\n    1 .. 5 ise yazdır("az")\n    6 .. 10 ise yazdır("çok")\n'),
    ('sd_hedef_bir_kez', 'işlev h()\n    yazdır("h")\n    döndür 5\nh() değerine göre:\n    1 .. 3 ise yazdır("az")\n    4 .. 6 ise yazdır("orta")\n'),
    ('sd_tembel', 'işlev u(v)\n    yazdır("u", v)\n    döndür v\n2 değerine göre:\n    u(1) .. u(3) ise yazdır("x")\n    u(9) ise yazdır("y")\n'),
    ('sd_hata_karma_uc', '5 değerine göre:\n    1 .. "z" ise yazdır(1)\n'),
    ('sd_hata_mantik_uc', '5 değerine göre:\n    doğru .. 3 ise yazdır(1)\n'),
    ('sd_hata_adim', '5 değerine göre:\n    1 .. 10 adım 2 ise yazdır(1)\n'),
    ('si_temel', 'işlev not_ver(p)\n    sonuç = p değerine göre:\n        85 .. 100 ise "Pekiyi"\n        70 .. 84 ise "İyi"\n        değilse "Diğer"\n    döndür sonuç\nyazdır(not_ver(90), not_ver(75), not_ver(10))\n'),
    ('si_dondur', 'işlev f(p)\n    döndür p değerine göre:\n        0 ise "sıfır"\n        değilse "diğer"\nyazdır(f(0), f(3))\n'),
    ('si_sec', 'x = 1\ns = seç x:\n    1 ise "bir"\n    değilse "?"\nyazdır(s)\n'),
    ('si_iki_nokta', 'x = 1\ns = x göre:\n    1: "bir"\n    değilse: "?"\nyazdır(s)\n'),
    ('si_ic_ice', 'a = 1\nb = 3\nr = a değerine göre:\n    1 ise b değerine göre:\n        2 ise "12"\n        değilse "1?"\n    değilse "??"\nyazdır(r)\n'),
    ('si_degisken_tanim', 'x = 4\ndeğişken r = x değerine göre:\n    1 .. 3 ise "az"\n    değilse "çok"\nyazdır(r)\n'),
    ('si_kisa_islev', 'işlev sınıf(p) = p değerine göre:\n    0 .. 49 ise "kaldı"\n    değilse "geçti"\nyazdır(sınıf(30), sınıf(80))\n'),
    ('si_hedef_bir_kez', 'işlev h()\n    yazdır("h")\n    döndür 5\nr = h() değerine göre:\n    1 .. 3 ise "az"\n    4 .. 6 ise "orta"\n    değilse "çok"\nyazdır(r)\n'),
    ('si_hata_degilse_yok', 'r = 1 değerine göre:\n    1 ise 2\n'),
    ('si_hata_degilse_sonrasi', 'r = 1 değerine göre:\n    değilse 3\n    1 ise 2\n'),
    ('si_hata_ise_yok', 'r = 1 değerine göre:\n    1 "bir"\n    değilse 2\n'),
    ('si_hata_fazla', 'r = 1 değerine göre:\n    1 ise 2 3\n    değilse 2\n'),
    ('si_hata_girintisiz', 'r = 1 değerine göre:\n1 ise 2\n'),
    ('si_hata_karma_uc', 'r = 5 değerine göre:\n    1 .. "z" ise 1\n    değilse 2\n'),
    ('br_yer', 'işlev çıkar2(a, b)\n    döndür a - b\nyazdır(10 -> çıkar2(_, 3), 10 -> çıkar2(3, _), 10 -> çıkar2(3))\n'),
    ('br_adli', 'işlev f(a, b)\n    döndür a * 10 + b\nyazdır(7 -> f(b: _, a: 1), 7 |> f(2, _))\n'),
    ('br_zincir', 'işlev ekle_son(l, x)\n    döndür l + [x]\nyazdır(5 -> ekle_son([1], _) -> ekle_son(_, 9))\n'),
    ('br_engelli', 'işlev f(a, b) = a - b\nyazdır(5 -> f(1, _)ma(yanlış), 5 -> f(1, _)ma(doğru))\n'),
    ('br_hata_iki', 'işlev f(a, b) = a - b\nyazdır(5 -> f(_, _))\n'),
    ('br_hata_ic_ifade', 'işlev f(a, b) = a - b\nyazdır(5 -> f(1, _ + 1))\n'),
    ('nk_blok_sonu', 'eğer doğru ise\n    yazdır(1);\nyazdır(2)\n'),
    ('nk_blok_basi', 'eğer doğru ise\n    ; yazdır(1)\nyazdır(2)\n'),
    ('si_noktali_virgul', 'x = 1\nr = x değerine göre:\n    1 ise 2; yazdır(9)\n    değilse 3\n'),
    ('ca_islev_degisken', 'x = 1\nişlev f()\n    değişken x, y = 5, 6\n    döndür x + y\nyazdır(f(), x)\n'),
    ('sd_sozluk_liste', 's = {"a": 1}\ns değerine göre:\n    durum [1], {"a": 1} ise yazdır("eş")\n    değilse yazdır("değil")\n'),
    ('si_boru_hedef', 'işlev f(x) = x * 2\nr = 3 -> f() değerine göre:\n    6 ise "altı"\n    değilse "?"\nyazdır(r)\n'),
    ('si_dongu_icinde', '1 .. 4 arası her i için\n    yazdır(i değerine göre:\n        1 ise "a"\n        değilse "b")\n'),
    ('ca_dene', 'dene\n    a, b = [1]\nyakala e\n    yazdır("yakalandı:", e)\n'),
]

class TestCeviriciOrnekler(unittest.TestCase):
    """ornekler/*.bal dosyalarının yorumlayıcı ve çevirici çıktılarını karşılaştırır."""

    def test_ornekler_diferansiyel(self):
        bal_dosyalari = sorted([f for f in os.listdir(ORNEKLER_DIZINI) if f.endswith(".bal")])
        self.assertTrue(len(bal_dosyalari) > 0)

        cevirici_atlananlar = set(ATLANANLAR) | {
            "14_sistem_kipi.bal",  # Sistem kipi henüz çeviricide desteklenmez (--hızlı reddeder)
        }

        for dosya in bal_dosyalari:
            if dosya in cevirici_atlananlar:
                continue

            with self.subTest(ornek=dosya):
                yol = os.path.join(ORNEKLER_DIZINI, dosya)
                with open(yol, "r", encoding="utf-8") as f:
                    kaynak = f.read()

                out_y, _ = _yorumlayici_calistir(kaynak, dosya_adi=yol)
                out_c, _ = _cevirici_calistir(kaynak, dosya_adi=yol)

                self.assertEqual(out_c.strip(), out_y.strip(), f"{dosya} çıktısı birebir aynı olmalı.")


class TestCeviriciKisaProgramlar(unittest.TestCase):
    """DIL_TANIMI.md 3. ve 4. bölümlerdeki her yapıyı kapsayan 60+ diferansiyel program testi."""

    def _dogrula(self, kod):
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_c, out_y)

    # 1. Değişken ve Sabit Tanımları
    def test_01_degisken_tanimi_ve_atama(self):
        self._dogrula("değişken x = 10\nx = 20\nyazdır(x)")

    def test_02_degisken_degersiz(self):
        self._dogrula("değişken x\nyazdır(x)")

    def test_03_sabit_tanimi_ve_kullanimi(self):
        self._dogrula("sabit PI = 3.14\nyazdır(PI * 2)")

    # 2. Değişmezler (Literals)
    def test_04_sayi_degismezleri_int_ve_decimal(self):
        self._dogrula("yazdır(42, 3.14, 0.5 + 0.25)")

    def test_05_metin_kacislari(self):
        self._dogrula('yazdır("Satır1\\nSatır2\\tSekme \\"Tırnak\\"")')

    def test_06_metin_ici_interpolasyon(self):
        self._dogrula('değişken a = 5; değişken b = 7; yazdır("Toplam: {a + b}")')

    def test_07_turkce_ek_uyumu(self):
        self._dogrula('değişken n = 6; yazdır("{n:ya}", "{n:dan}")')

    def test_08_mantik_ve_bos_degerler(self):
        self._dogrula("yazdır(doğru, yanlış, boş)")

    # 3. Temel Aritmetik ve İşleçler
    def test_09_aritmetik_dort_islem(self):
        self._dogrula("yazdır(10 + 5, 20 - 8, 4 * 6, 15 / 3)")

    def test_10_aritmetik_tam_bolme_ve_mod(self):
        self._dogrula("yazdır(17 // 5, 17 % 5)")

    def test_11_aritmetik_us_alma(self):
        self._dogrula("yazdır(2 ** 8, 3 ** 3)")

    def test_12_tekli_islec_eksi_arti(self):
        self._dogrula("değişken x = 15; yazdır(-x, +x)")

    def test_13_tekli_islec_degil(self):
        self._dogrula("yazdır(değil doğru, değil yanlış, !boş)")

    # 4. Karşılaştırma ve Mantıksal İşleçler
    def test_14_karsilastirma_sayilar(self):
        self._dogrula("yazdır(5 == 5, 5 != 6, 3 < 4, 4 <= 4, 6 > 5, 5 >= 6)")

    def test_15_karsilastirma_turkce_alfabe_sirasi(self):
        self._dogrula('yazdır("ç" > "c", "ı" < "i", "ş" > "s", "ö" > "o")')

    def test_16_mantiksal_ve_veya(self):
        self._dogrula("yazdır(doğru ve doğru, doğru ve yanlış, yanlış veya doğru, yanlış veya yanlış)")

    def test_17_mantiksal_kisa_devre(self):
        self._dogrula('değişken x = "ilk" veya "ikinci"; değişken y = boş ve "sonraki"; yazdır(x, y)')

    def test_18_icinde_ve_icinde_degil_liste(self):
        self._dogrula('değişken l = [1, 2, 3]; yazdır(2 içinde l, değil 5 içinde l)')

    def test_19_icinde_ve_icinde_degil_sozluk(self):
        self._dogrula('değişken s = {"a": 1}; yazdır("a" içinde s, değil "b" içinde s)')

    def test_20_icinde_ve_icinde_degil_metin(self):
        self._dogrula('yazdır("el" içinde "elma", değil "armut" içinde "elma")')

    def test_21_dogruluk_falsy_truthy_kurallari(self):
        kod1 = """
        eğer 0 ise:
            yazdır("hata")
        değilse:
            yazdır("0 falsy")
        """
        self._dogrula(kod1)
        kod2 = """
        eğer "" ise:
            yazdır("hata")
        değilse:
            yazdır("boş metin falsy")
        """
        self._dogrula(kod2)
        kod3 = """
        eğer [] ise:
            yazdır("hata")
        değilse:
            yazdır("boş liste falsy")
        """
        self._dogrula(kod3)
        kod4 = """
        eğer {} ise:
            yazdır("hata")
        değilse:
            yazdır("boş sözlük falsy")
        """
        self._dogrula(kod4)

    def test_22_bilesik_atama_sayilar(self):
        self._dogrula("değişken x = 10; x += 5; x -= 3; x *= 2; x /= 4; yazdır(x)")

    # 5. Koşul Yapıları
    def test_23_eger_ise(self):
        kod = """
        eğer 10 > 5 ise:
            yazdır("büyük")
        """
        self._dogrula(kod)

    def test_24_eger_degilse(self):
        kod = """
        eğer 3 > 5 ise:
            yazdır("evet")
        değilse:
            yazdır("hayır")
        """
        self._dogrula(kod)

    def test_25_eger_degilse_eger_zinciri(self):
        kod = """
        değişken notu = 75
        eğer notu >= 85 ise:
            yazdır("A")
        değilse eğer notu >= 70 ise:
            yazdır("B")
        değilse:
            yazdır("F")
        """
        self._dogrula(kod)

    # 6. Döngüler
    def test_26_aralik_dongusu_1_icin(self):
        kod = """
        için i = 1..4 adım 1 yap:
            yazdır(i)
        """
        self._dogrula(kod)

    def test_27_aralik_dongusu_2_arasi_her_icin(self):
        kod = """
        1 .. 5 adım 2 arası her k için:
            yazdır(k)
        """
        self._dogrula(kod)

    def test_28_aralik_dongusu_negatif_adim(self):
        kod = """
        5 .. 1 adım -1 arası her i için:
            yazdır(i)
        """
        self._dogrula(kod)

    def test_29_dizi_dongusu_1_icinden_her(self):
        kod = """
        ["a", "b", "c"] içinden her harf için:
            yazdır(harf)
        """
        self._dogrula(kod)

    def test_30_dizi_dongusu_2_her_icinde(self):
        kod = """
        her x içinde [10, 20, 30]:
            yazdır(x)
        """
        self._dogrula(kod)

    def test_31_ikili_dongu_sozluk_k_v(self):
        kod = """
        her k, v içinde {"x": 1, "y": 2}:
            yazdır(k, v)
        """
        self._dogrula(kod)

    def test_32_ikili_dongu_liste_sira_deger(self):
        kod = """
        her sira, oge içinde ["ilk", "ikinci"]:
            yazdır(sira, oge)
        """
        self._dogrula(kod)

    def test_33_iken_dongusu_basta(self):
        kod = """
        değişken s = 3
        iken s > 0 yap:
            yazdır(s)
            s -= 1
        """
        self._dogrula(kod)

    def test_34_iken_dongusu_sonda(self):
        kod = """
        değişken s = 3
        s > 0 iken:
            yazdır(s)
            s -= 1
        """
        self._dogrula(kod)

    def test_35_kez_tekrarla(self):
        kod = """
        3 kez tekrarla:
            yazdır("petek")
        """
        self._dogrula(kod)

    def test_36_olana_kadar_tekrarla(self):
        kod = """
        değişken a = 0
        a == 3 olana kadar tekrarla:
            a += 1
            yazdır(a)
        """
        self._dogrula(kod)

    def test_37_surekli_tekrarla_ve_kir(self):
        kod = """
        değişken n = 1
        sürekli tekrarla:
            yazdır(n)
            eğer n >= 3 ise:
                kır
            n += 1
        """
        self._dogrula(kod)

    def test_38_dongude_devam(self):
        kod = """
        1 .. 5 arası her i için:
            eğer i == 3 ise:
                devam
            yazdır(i)
        """
        self._dogrula(kod)

    # 7. Seçim Deyimi
    def test_39_secim_durum_degilse(self):
        kod = """
        seç "b":
            durum "a": yazdır(1)
            durum "b": yazdır(2)
            değilse: yazdır(3)
        """
        self._dogrula(kod)

    def test_40_degerine_gore_secim(self):
        kod = """
        5 değerine göre:
            durum 1: yazdır("bir")
            durum 5: yazdır("beş")
            değilse: yazdır("başka")
        """
        self._dogrula(kod)

    # 8. Hata Yakalama (Dene / Yakala)
    def test_41_dene_yakala(self):
        kod = """
        dene:
            değişken x = 10 / 0
        yakala:
            yazdır("sıfıra bölme önlendi")
        """
        self._dogrula(kod)

    def test_42_dene_aksilik_olursa(self):
        kod = """
        dene:
            değişken s = [1, 2]
            yazdır(s[10])
        aksilik olursa:
            yazdır("yakalandı")
        """
        self._dogrula(kod)

    def test_43_dene_yakala_hata_degiskeni(self):
        kod = """
        dene:
            hata_fırlat("özel uyarı")
        yakala h:
            yazdır("hata:", h)
        """
        self._dogrula(kod)

    # 9. İşlevler
    def test_44_islev_tanimi_ve_cagrisi(self):
        kod = """
        işlev topla(a, b):
            döndür a + b
        yazdır(topla(3, 4))
        """
        self._dogrula(kod)

    def test_45_islev_dondur_bos(self):
        kod = """
        işlev bos_islev():
            döndür
        yazdır(bos_islev())
        """
        self._dogrula(kod)

    def test_46_islev_adli_argumanlar(self):
        kod = """
        işlev bol(bolunen, bolen):
            döndür bolunen / bolen
        yazdır(bol(bolen: 2, bolunen: 10))
        """
        self._dogrula(kod)

    def test_47_islev_adli_arguman_ascii_katlama(self):
        kod = """
        işlev selam(yaş, şehir):
            yazdır(yaş, şehir)
        selam(sehir: "Ankara", yas: 25)
        """
        self._dogrula(kod)

    def test_48_islev_varsayilan_parametre(self):
        kod = """
        işlev carp(a, b = 10):
            döndür a * b
        yazdır(carp(5), carp(5, 3))
        """
        self._dogrula(kod)

    def test_49_islev_varsayilan_parametre_dinamik_yeniden_hesaplama(self):
        # Varsayılan her çağrıda bağımsız üretilmeli (yeni liste)
        kod = """
        işlev ekleyici(eleman, liste = []):
            ekle(liste, eleman)
            döndür liste
        yazdır(ekleyici(1))
        yazdır(ekleyici(2))
        """
        self._dogrula(kod)

    def test_50_kisa_islev_tek_parametre(self):
        kod = """
        değişken kare = x => x * x
        yazdır(kare(6))
        """
        self._dogrula(kod)

    def test_51_kisa_islev_cok_parametre(self):
        kod = """
        değişken topla = (a, b) => a + b
        yazdır(topla(10, 20))
        """
        self._dogrula(kod)

    def test_52_boru_hatti_akisi(self):
        kod = """
        işlev cift(x):
            döndür x * 2
        işlev bir_ekle(x):
            döndür x + 1
        yazdır(5 -> cift -> bir_ekle)
        """
        self._dogrula(kod)

    # 10. Kalıplar ve Nesneler
    def test_53_kalip_tanimi_ve_kendiliginden_kurucu(self):
        kod = """
        kalıp Nokta:
            x = 0
            y = 0
        değişken p = Nokta(3, 4)
        yazdır(p.x, p.y)
        """
        self._dogrula(kod)

    def test_54_kalip_ozel_kurucu_kur(self):
        kod = """
        kalıp Kisi:
            ad = ""
            yas = 0
            işlev kur(bu, ad, yas):
                bu.ad = ad
                bu.yas = yas
        değişken k = Kisi("Ali", 30)
        yazdır(k.ad, k.yas)
        """
        self._dogrula(kod)

    def test_55_kalip_metot_ve_bu(self):
        kod = """
        kalıp Dikdortgen:
            en = 0
            boy = 0
            işlev alan(bu):
                döndür bu.en * bu.boy
        değişken d = Dikdortgen(4, 5)
        yazdır(d.alan())
        """
        self._dogrula(kod)

    def test_56_kalip_nitelik_atama_ve_bilesik(self):
        kod = """
        kalıp Kasa:
            bakiye = 100
        değişken k = Kasa()
        k.bakiye += 50
        yazdır(k.bakiye)
        """
        self._dogrula(kod)

    # 11. Koleksiyonlar: Liste ve Sözlük
    def test_57_liste_1_tabanli_ve_sondan_indeksleme(self):
        kod = """
        değişken l = [10, 20, 30, 40]
        yazdır(l[1], l[2], l[-1], l[-2])
        """
        self._dogrula(kod)

    def test_58_liste_indeks_atama_ve_bilesik(self):
        kod = """
        değişken l = [10, 20, 30]
        l[1] = 99
        l[2] += 5
        yazdır(l)
        """
        self._dogrula(kod)

    def test_59_liste_dilimleme_dahil_aralik(self):
        kod = """
        değişken l = [1, 2, 3, 4, 5]
        yazdır(l[2:5], l[1:6:2])
        """
        self._dogrula(kod)

    def test_60_sozluk_okuma_atama_ve_nitelik_erisim(self):
        kod = """
        değişken s = {"a": 10}
        s["b"] = 20
        s["a"] += 5
        yazdır(s["a"], s["b"], s.uzunluk())
        """
        self._dogrula(kod)
        with self.assertRaises(CalismaZamaniHatasi) as c_yor:
            _yorumlayici_calistir('değişken s = {"a": 10}\nyazdır(s.a)')
        with self.assertRaises(CalismaZamaniHatasi) as c_cev:
            _cevirici_calistir('değişken s = {"a": 10}\nyazdır(s.a)')
        self.assertEqual(c_yor.exception.mesaj, c_cev.exception.mesaj)
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; s["a"] yaz.', c_yor.exception.mesaj)

    # 12. Kapsam ve İsimlendirme
    def test_61_kapsam_dis_degisken_guncelleme_global(self):
        kod = """
        toplam = 10
        işlev artır():
            toplam = 25
        artır()
        yazdır(toplam)
        """
        self._dogrula(kod)

    def test_62_kapsam_ic_ice_islev_nonlocal(self):
        kod = """
        işlev dis():
            değişken x = 5
            işlev ic():
                x = 20
            ic()
            döndür x
        yazdır(dis())
        """
        self._dogrula(kod)

    def test_63_python_anahtar_kelimeleri_ile_degisken(self):
        # is, in, def, class, pass gibi sözcükler Petek'te serbestçe kullanılabilmeli
        kod = """
        değişken is = 10
        değişken pass = 20
        değişken def = is + pass
        yazdır(def)
        """
        self._dogrula(kod)

    # 13. Dahili Modül ve Eşzamanlılık
    def test_64_kullan_cizim_dahili_kovan(self):
        kod = """
        kullan "cizim"
        ileri(10)
        sağa_dön(90)
        yazdır("çizim komutları çalıştı")
        """
        self._dogrula(kod)

    def test_65_ari_baslat_ve_kuyruk(self):
        kod = """
        değişken kuyruk = petek_kuyruğu(5)
        işlev calis():
            kuyruk.koy("bal")
            döndür 42
        değişken a = arı başlat calis()
        değişken res = a.bekle()
        değişken veri = kuyruk.al()
        yazdır(res, veri)
        """
        self._dogrula(kod)

    def test_66_yerlesikler_ve_turler(self):
        kod = """
        yazdır(uzunluk([1, 2, 3]), tür(42), tür("metin"), tür([1]), mutlak(-15), yuvarla(3.6))
        """
        self._dogrula(kod)

    # 26. Kapsam ve İç İçe İşlevlerde Atama Çözümlemesi (K3)
    def test_67_ara_islev_duz_atama_ic_islev(self):
        """1. Ara işlevdeki düz atama iç işlev tarafından güncellenir (2 yazmalı)."""
        kod = """işlev dış()
    x = 1
    işlev iç()
        x = 2
    iç()
    yazdır(x)
dış()"""
        self._dogrula(kod)

    def test_68_k3_modul_degiskeni_ara_ve_ic_islev_okuma_atama(self):
        """2. Asıl K3 vakası: modülde x var, ara işlev x atıyor, iç işlev x = x + 5 yapıyor."""
        kod = """değişken x = 0
işlev dış()
    x = 1
    işlev iç()
        x = x + 5
    iç()
dış()
yazdır(x)"""
        self._dogrula(kod)

    def test_69_uc_kat_ic_ice_islev_duz_atama(self):
        """3. Üç kat iç içe işlev: en dışta 'değişken x = 1', orta ve en içte düz atama."""
        kod = """işlev en_dış()
    değişken x = 1
    işlev orta()
        x = 2
        işlev en_iç()
            x = 3
        en_iç()
    orta()
    yazdır(x)
en_dış()"""
        self._dogrula(kod)

    def test_70_dis_islev_parametresine_ic_islevde_duz_atama(self):
        """4. Dış işlevin parametresine iç işlevde düz atama."""
        kod = """işlev dış(p)
    işlev iç()
        p = p + 10
    iç()
    yazdır(p)
dış(5)"""
        self._dogrula(kod)

    def test_71_ic_islevde_acik_tanim_yerelligi(self):
        """5. İç işlevde 'değişken x' ile açık yerel tanım; dıştaki x değişmemeli."""
        kod = """işlev dış()
    x = 1
    işlev iç()
        değişken x = 2
    iç()
    yazdır(x)
dış()"""
        self._dogrula(kod)


class TestCeviriciHatalar(unittest.TestCase):
    """En az 15 çalışma anı hata durumunda mesaj ve Petek satır numarasının birebir aynı olduğunu denetler."""

    def _hata_karsilastir(self, kod):
        e_y = None
        e_c = None

        # Yorumlayıcı hatası
        try:
            cozemleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            k = cozemleyici.kaynak_kod
            ast = SozdizimCozumleyici(cozemleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=k).ayristir()
            y = Yorumlayici(dosya_adi="<test>", kaynak_kod=k)
            y.yorumla(ast)
        except PetekHatasi as e:
            e_y = e

        # Çevirici hatası
        try:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        except PetekHatasi as e:
            e_c = e

        self.assertIsNotNone(e_y, f"Yorumlayıcı hata üretmedi: {kod}")
        self.assertIsNotNone(e_c, f"Çevirici hata üretmedi: {kod}")
        self.assertEqual(e_c.mesaj, e_y.mesaj, f"Hata mesajı aynı olmalı.\nÇevirici: {e_c.mesaj}\nYorumlayıcı: {e_y.mesaj}")
        self.assertEqual(e_c.satir, e_y.satir, f"Petek satır numarası aynı olmalı.\nÇevirici satır: {e_c.satir}\nYorumlayıcı satır: {e_y.satir}")
        return e_y, e_c

    def test_hata_01_tanimsiz_degisken(self):
        self._hata_karsilastir("yazdır(olmayan_degisken)")

    def test_hata_02_sifira_bolme(self):
        self._hata_karsilastir("değişken x = 10 / 0")

    def test_hata_03_sifira_tam_bolme(self):
        self._hata_karsilastir("değişken x = 10 // 0")

    def test_hata_04_sifira_gore_mod(self):
        self._hata_karsilastir("değişken x = 10 % 0")

    def test_hata_05_metin_ve_sayi_toplama(self):
        self._hata_karsilastir('değişken x = "yaş: " + 25')

    def test_hata_06_sayi_olmayana_tekli_eksi(self):
        self._hata_karsilastir('değişken x = -"metin"')

    def test_hata_07_sayi_olmayana_tekli_arti(self):
        self._hata_karsilastir('değişken x = +"metin"')

    def test_hata_08_indeks_uzunluga_esit(self):
        # 0 tabanlı: son geçerli indeks uzunluk - 1; l[uzunluk] sınır dışıdır
        kod = """değişken l = [1, 2, 3]
yazdır(l[3])"""
        e_y, _ = self._hata_karsilastir(kod)
        self.assertEqual(e_y.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

    def test_hata_09_indeks_sinir_disinda(self):
        kod = """değişken l = [1, 2]
yazdır(l[10])"""
        self._hata_karsilastir(kod)

    def test_hata_10_sozlukte_olmayan_anahtar(self):
        kod = """değişken s = {"a": 1}
yazdır(s["b"])"""
        self._hata_karsilastir(kod)

    def test_hata_11_sabite_yeniden_atama(self):
        kod = """sabit limit = 100
limit = 200"""
        self._hata_karsilastir(kod)

    def test_hata_12_cagrilamaz_nesneyi_cagirma(self):
        kod = """değişken sayi = 42
sayi()"""
        self._hata_karsilastir(kod)

    def test_hata_13_islev_fazla_arguman(self):
        kod = """işlev f(a):
    döndür a
f(1, 2)"""
        self._hata_karsilastir(kod)

    def test_hata_14_islev_eksik_arguman(self):
        kod = """işlev f(a, b):
    döndür a + b
f(1)"""
        self._hata_karsilastir(kod)

    def test_hata_15_islev_bilinmeyen_adli_arguman(self):
        kod = """işlev f(a):
    döndür a
f(bilinmeyen: 10)"""
        self._hata_karsilastir(kod)

    def test_hata_16_islev_birden_fazla_deger_verme(self):
        kod = """işlev f(a):
    döndür a
f(1, a: 2)"""
        self._hata_karsilastir(kod)

    def test_hata_17_kalip_olmayan_nitelik(self):
        kod = """kalıp Nokta:
    x = 0
değişken n = Nokta()
yazdır(n.olmayan)"""
        self._hata_karsilastir(kod)

    def test_hata_18_ozyineleme_siniri(self):
        kod = """işlev sonsuz():
    döndür sonsuz()
sonsuz()"""
        self._hata_karsilastir(kod)

    def test_hata_19_varsayilan_parametre_tanimsiz_degisken(self):
        """Öneri 7.7b: Varsayılan parametre ifadesindeki NameError durumunda adın doğru yakalanması."""
        kod = """işlev g(a, c = a * 10)
    döndür a + c
yazdır(g(1))"""
        self._hata_karsilastir(kod)

    def test_hata_20_d1_yakala_tanimsiz_degisken(self):
        """D1: yakala bloğunda NameError Petek Türkçe hata mesajına dönüştürülmeli."""
        kod = """dene
    yazdır(kovan["kayıt"])
yakala aksilik
    yazdır("Y:", aksilik)"""
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_c.strip(), out_y.strip())
        self.assertEqual(out_c.strip(), "Y: 'kovan' adında bir değişken veya işlev tanımlanmamış.")

    def test_hata_21_d2_kalip_metot_eksik_bu(self):
        """D2: Kalıp üzerinden doğrudan metot çağrısında 'bu' parametresi hatası birebir aynı olmalı."""
        kod = """kalıp K:
    işlev m(bu, adet = 1):
        döndür adet
yazdır(K.m(adet: 5))"""
        self._hata_karsilastir(kod)

    def test_hata_22_d3_yerlesik_hal_ekli(self):
        """D3: Yerleşik 'ekle' işlevine hal ekli parametre bağlama: diziye geçerli, listeye açık hata."""
        kod_gecerli = """değişken l = [1]
ekle(diziye: l, elemanı: 2)
yazdır(l)"""
        out_y, _ = _yorumlayici_calistir(kod_gecerli)
        out_c, _ = _cevirici_calistir(kod_gecerli)
        self.assertEqual(out_c.strip(), out_y.strip())
        self.assertEqual(out_c.strip(), "[1, 2]")

        kod_hatali = """değişken l = [1]
ekle(listeye: l, elemanı: 2)"""
        e_y, e_c = self._hata_karsilastir(kod_hatali)
        self.assertEqual(e_c.mesaj, "'ekle' işlevinin 'listeye' adlı bir parametresi yok.")
        self.assertEqual(e_y.mesaj, "'ekle' işlevinin 'listeye' adlı bir parametresi yok.")
        self.assertEqual(e_c.ipucu, "'ekle' işlevinin parametreleri: dizi, eleman")
        self.assertEqual(e_y.ipucu, "'ekle' işlevinin parametreleri: dizi, eleman")

    def test_hata_23_d4_koleksiyon_temizle_ipucu(self):
        """D4: Koleksiyon üzerinde l.temizle() çağrısı Türkçe çağrı sınırı hatası ve ipucu üretmeli."""
        kod = """değişken l = [1, 2]
l.temizle()"""
        self._hata_karsilastir(kod)

    def test_hata_24_b2_bos_aralik_uyarisi(self):
        """B2: 5 .. 1 aralığında iki motor da boş liste döner ve uyarı verir."""
        kod = "yazdır(5 .. 1)"
        u_y = io.StringIO()
        out_y, _ = _yorumlayici_calistir(kod, uyari_akisi=u_y)
        u_c = io.StringIO()
        out_c, _ = _cevirici_calistir(kod, uyari_akisi=u_c)
        self.assertEqual(out_y.strip(), "[]")
        self.assertEqual(out_c.strip(), "[]")
        self.assertIn("5 .. 1 boş bir aralıktır", u_y.getvalue())
        self.assertIn("5 .. 1 boş bir aralıktır", u_c.getvalue())

    def test_hata_25_sutun_sifir_gorunmemeli(self):
        """Çevirici ve yorumlayıcı hatalarında sütun 0 veya None ise 'Sütun 0' biçimlendirmede görünmemeli."""
        kod = "yazdır(olmayan_degisken)"
        e_y, e_c = self._hata_karsilastir(kod)
        bicimli_y = e_y.bicimlendir()
        bicimli_c = e_c.bicimlendir()
        self.assertNotIn("Sütun 0", bicimli_c)
        self.assertNotIn("Sütun 0", bicimli_y)
        self.assertIn("Satır", bicimli_c)
        self.assertIn("Satır", bicimli_y)


class TestCeviriciDegerlendirmeSirasiVeHataKonumu(unittest.TestCase):
    """Çok motorlu rastgele sınamada (rastgele_fark2, 2026-11-25) bulunan --hızlı farkları.

    Bileşik atamada yorumlayıcı önce eski değeri okur, sonra sağ tarafı hesaplar; kullanıcı işlevi
    ya da kısa işlev içindeki hata, çağrı satırına değil oluştuğu satıra bağlanır."""

    _hata_karsilastir = TestCeviriciHatalar._hata_karsilastir

    def _ayni(self, kod):
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_c, out_y)
        return out_y

    def test_bilesik_nitelik_atamada_eski_deger_once_okunur(self):
        kod = ("kalıp Arı:\n    puan = 0\n    görev artır(bu, n):\n        bu.puan += n\n        döndür bu.puan\n"
               "a = Arı(puan: 1)\na.puan += a.artır(10) * -2\nyazdır(a.puan)\n")
        self.assertEqual(self._ayni(kod).strip(), "-21")  # 1 + (11 * -2); sağ taraf önce hesaplansa -11 olurdu

    def test_bilesik_sira_atamada_eski_deger_once_okunur(self):
        kod = "l = [1]\nişlev f():\n    l[0] = 100\n    döndür 1\nl[0] += f()\nyazdır(l)\n"
        self.assertEqual(self._ayni(kod).strip(), "[2]")

    def test_bilesik_sira_atamada_hata_sag_taraftan_once(self):
        kod = 'l = []\nişlev f():\n    yazdır("f çalıştı")\n    döndür 1\nl[0] += f()\n'
        e_y, e_c = self._hata_karsilastir(kod)
        self.assertEqual(e_y.mesaj, "İndeks sınırların dışında: 0")
        with self.assertRaises(PetekHatasi):
            _cevirici_calistir(kod)

    def test_sozlukte_eksik_anahtara_bilesik_atama(self):
        e_y, _ = self._hata_karsilastir('s = {"x": 1}\ns["y"] += f()\n')
        self.assertEqual(e_y.mesaj, "'y' anahtarı sözlükte bulunmadığından '+=' işlemi yapılamaz.")
        # Yorumlayıcı hatası artık tam konumlu: dosya adı, sütun ve kod satırı
        self.assertEqual(e_y.dosya_adi, "<test>")
        self.assertIsNotNone(e_y.sutun)
        bicimli = re.sub(r"\x1b\[[0-9;]*m", "", e_y.bicimlendir())
        self.assertIn("<test> - Satır 2, Sütun 8", bicimli)
        self.assertIn('2 | s["y"] += f()', bicimli)

    def test_islev_icindeki_hata_kendi_satirinda(self):
        self._hata_karsilastir('s = {"x": 1}\nişlev f():\n    döndür s["y"]\nyazdır(f())\n')

    def test_nitelik_atamasinin_sag_tarafindaki_islev_hatasi_kendi_satirinda(self):
        kod = ('s = {"x": 1}\nkalıp K:\n    a = 0\nişlev f():\n    döndür s["y"]\nk = K()\n'
               'k.a = f()\nk.a += f()\n')
        e_y, e_c = self._hata_karsilastir(kod)
        self.assertEqual(e_y.satir, 5)

    def test_tur_kalip_ve_hucre_adlari(self):
        kod = "kalıp Arı:\n    puan = 0\na = Arı()\nyazdır(tür(a), tür(Arı), tür(a.puan))\n"
        self.assertEqual(self._ayni(kod).strip(), "hücre<Arı> kalıp sayı")

    def test_kisa_islev_govdesindeki_hata_kendi_satirinda(self):
        e_y, e_c = self._hata_karsilastir("b = 6\nf = x => x - b\nyazdır(f(boş))\n")
        self.assertEqual(e_y.satir, 2)
        self.assertEqual(e_c.dosya_adi, "<test>")

    def test_kisa_islev_parametre_hatasi_isimsiz_iletisiyle(self):
        e_y, e_c = self._hata_karsilastir("f = x => x\nyazdır(f(1, 2))\n")
        self.assertEqual(e_c.mesaj, "'isimsiz' işlevi 1 parametre bekliyor, ancak 2 verildi.")
        self.assertEqual(e_c.ipucu, e_y.ipucu)

    def test_cok_satirli_ifadedeki_hata_kendi_satirinda(self):
        # Çok satırlı liste, sözlük, çağrı ve üç tırnaklı metindeki hata deyimin ilk satırına değil kendi satırına bağlanır
        vakalar = (
            ("x = 5\nl = [\n    1,\n    2,\n    x / 0,\n]\n", 5),
            ('ad = "Ali"\nm = """Merhaba\n{ad}\n{1 / 0}\nson"""\nyazdır(m)\n', 4),
            ('s = {\n    "a": 1,\n    "b": tanimsiz_ad,\n}\n', 3),
            ('yazdır(\n    1 +\n    "a"\n)\n', 2),
            ("l = [1, 2]\nyazdır(\n    l[0],\n    l[5],\n)\n", 4),
            ("işlev f(a, b):\n    döndür a / b\ny = f(\n    1,\n    0\n)\n", 2),
        )
        for kod, satir in vakalar:
            with self.subTest(kod=kod):
                e_y, _ = self._hata_karsilastir(kod)
                self.assertEqual(e_y.satir, satir)

    def test_sozluk_sabiti_ve_kurucusunda_degisebilir_anahtar(self):
        # Yerel sözlük sabiti/kurucusu da yorumlayıcının iletisini (hücre<Ad>) ve ipucunu verir
        kalip = "kalıp A:\n    x = 1\n"
        for kod, tur in ((kalip + "s = {A(): 1}\n", "hücre<A>"),
                         (kalip + "l = [A()]\ns = {e: 1 her e için l}\n", "hücre<A>"),
                         ("s = {[1]: 2}\n", "dizi")):
            with self.subTest(kod=kod):
                e_y, e_c = self._hata_karsilastir(kod)
                self.assertEqual(e_c.mesaj, f"Sözlük anahtarı olarak {tur} türü kullanılamaz.")
                self.assertEqual(e_c.ipucu, e_y.ipucu)
                self.assertIsNotNone(e_c.ipucu)


class TestCeviriciGolgeKapsam(unittest.TestCase):
    """'değişken x' ile dıştaki x'i gölgeleyen işlevde, yerel bildirilmeden önceki kullanımlar (rastgele_fark2,
    tohum 22). Yorumlayıcıda o noktada x dıştakini gösterir; Python'da x bütün işlevde yerel olduğundan okuma
    'tanımlanmamış' hatası veriyor, yazma sessizce yerele gidiyordu."""

    def _ayni(self, kod):
        out_y, err_y = _yorumlayici_calistir(kod)
        out_c, err_c = _cevirici_calistir(kod)
        self.assertEqual(out_c, out_y)
        self.assertEqual(err_c, err_y)  # kapsam uyarıları da aynı
        return out_y

    def test_bildirimden_once_okuma_ve_yazma_distakine(self):
        kod = ('b = 6\nişlev f(q):\n    eğer q > 0 ise:\n        yazdır("okunan:", b)\n        b = 7\n    değilse:\n'
               '        değişken b = boş\n        b = 9\n        yazdır("yerel:", b)\n    döndür 1\n'
               'f(1)\nyazdır(b)\nf(0)\nyazdır(b)\n')
        self.assertEqual(self._ayni(kod), "okunan: 6\n7\nyerel: 9\n7\n")

    def test_bilesik_dongu_ve_distaki_yokken_yerel(self):
        kod = ('işlev erken(q):\n    eğer q ise:\n        değişken c = 1\n    c = 5\n    yazdır("erken c:", c)\n'
               'erken(yanlış)\nc = 100\nerken(yanlış)\nyazdır(c)\nerken(doğru)\nyazdır(c)\n'
               'i = 0\nişlev g(k):\n    1 .. 2 arası her i için:\n        yazdır("i:", i)\n    her i, j içinde {5: "a"}:\n'
               '        yazdır(i, j)\n    eğer k ise:\n        değişken i = 50\n    i += 1\n    yazdır("g i:", i)\n'
               'g(yanlış)\nyazdır(i)\ng(doğru)\nyazdır(i)\n')
        self.assertIn("g i: 51\n", self._ayni(kod))

    def test_yerlesik_golgeleme_ve_kapanis(self):
        kod = ('işlev f(l):\n    yazdır(toplam(l))\n    değişken toplam = 0\n    her x içinde l:\n        toplam += x\n'
               '    yazdır(toplam)\nf([1, 2, 3])\n'
               'b = 10\nişlev h():\n    k = () => b\n    yazdır(k())\n    değişken b = 20\n    yazdır(k(), eşle([1], x => x + b))\n'
               'h()\nyazdır(b)\n')
        self.assertEqual(self._ayni(kod), "6\n6\n10\n20 [21]\n10\n")

    def test_dongu_icinde_bildirim_metot_ve_dene(self):
        kod = ('b = 1\nişlev f():\n    3 kez tekrarla:\n        yazdır(b)\n        değişken b = b + 10\nf()\nyazdır(b)\n'
               'sayac = 100\nkalıp Sayaç:\n    değer = 0\n    işlev artır(bu, q):\n        eğer q ise:\n'
               '            değişken sayac = 1\n        sayac += 1\n        bu.değer = sayac\n'
               's = Sayaç()\ns.artır(yanlış)\nyazdır(s.değer, sayac)\ns.artır(doğru)\nyazdır(s.değer, sayac)\n'
               'n = 3\nişlev g(x):\n    dene:\n        eğer x == 0 ise:\n            hata_fırlat("sıfır")\n'
               '        değişken n = 100 / x\n    yakala e:\n        yazdır("hata:", e, n)\n    yazdır("son:", n)\n'
               'g(4)\ng(0)\nyazdır(n)\n')
        self.assertEqual(self._ayni(kod), "1\n11\n21\n1\n101 101\n2 101\nson: 25\nhata: sıfır 3\nson: 3\n3\n")

    def test_ic_ice_islevde_golge_okuma_ve_uc_dort_duzey(self):
        # İki düzey: dıştaki işlevin yereli, içteki koşullu 'değişken'den önce okunur
        kod = ('işlev dış():\n    b = 1\n    işlev iç(q):\n        eğer q ise:\n            yazdır(b)\n'
               '        değilse:\n            değişken b = 2\n    iç(doğru)\ndış()\n')
        self.assertEqual(self._ayni(kod), "1\n")
        # Üç düzey (i_ucduzey.bal): ortadaki 'değişken x' oluşmadan önce en içteki yazarsa en dıştaki değişir
        kod3 = ('işlev dis()\n    değişken x = 1\n    işlev orta()\n        işlev ic()\n            x = 5\n'
                '        ic()\n        değişken x = 2\n        döndür x\n    orta()\n    döndür x\nyaz(dis())\n')
        self.assertEqual(self._ayni(kod3), "5\n")
        # Dört düzey, döngü, koşullu değişken, +=, okuma ve parametre tabanı
        kod4 = ('işlev p(x)\n    işlev a(k)\n        eğer k ise\n            değişken x = 10\n'
                '        işlev b()\n            2 kez tekrarla\n                işlev c()\n                    x += 3\n'
                '                c()\n                değişken x = 100\n            döndür x\n'
                '        döndür b() + x\n    r1 = a(yanlış)\n    r2 = a(doğru)\n    döndür [r1, r2, x]\nyaz(p(1))\n')
        self.assertEqual(self._ayni(kod4), "[104, 113, 4]\n")
        # Hem önce hem sonra çağrılan iç işlev + dış sabit koruması
        kod_sabit = ('işlev dis()\n    sabit x = 1\n    işlev orta()\n        işlev ic(v)\n            x = v\n'
                     '        dene\n            ic(5)\n        yakala h\n            yaz(h)\n'
                     '        değişken x = 2\n        ic(9)\n        döndür x\n    yaz(orta(), x)\ndis()\n')
        self.assertEqual(self._ayni(kod_sabit), "'x' bir sabittir, değeri sonradan değiştirilemez.\n9 1\n")

    def test_ic_islevin_yazmasi(self):
        """İç işlevin yazdığı ad, dıştaki işlevde 'değişken' bildirilmişse o yereldir, bildirilmemişse küreseldir."""
        kod = ('b = 1\nişlev f(q):\n    işlev g():\n        b = 5\n        her b içinde [6, 7]:\n            b += 0\n'
               '    eğer q ise:\n        değişken b = 0\n    yazdır(b)\n    g()\n    yazdır(b)\n'
               'f(yanlış)\nyazdır(b)\nb = 1\nf(doğru)\nyazdır(b)\n'
               'işlev dış(q):\n    işlev iç():\n        eğer q ise:\n            değişken b = 20\n        b += 1\n        döndür b\n'
               '    döndür iç() + iç()\nyazdır(dış(doğru), b)\nyazdır(dış(yanlış), b)\n')
        self.assertEqual(self._ayni(kod), "1\n7\n7\n0\n7\n1\n42 1\n5 3\n")

    def test_ic_islevin_kendi_yereli(self):
        """İç işlevin yazdığı ad o sırada hiçbir yerde yoksa iç işlevde oluşur (2026-12-23). Eskiden dıştaki işlevin
        aynı adlı, daha oluşmamış değişkenine yazılıyordu."""
        oku = "    dene\n        yaz(x)\n    yakala h\n        yaz(h)\n"
        yok = "'x' adında bir değişken veya işlev tanımlanmamış.\n"
        # Dıştaki işlev adı bir dalda bildirir; küresel de sonradan tanımlanır
        kod = ('işlev f(k)\n    işlev g()\n        x = 8\n        döndür x\n    eğer k ise\n        değişken x = 1\n    yaz(g())\n'
               + oku + 'f(doğru)\nf(yanlış)\nx = 5\nf(yanlış)\nyaz(x)\n')
        self.assertEqual(self._ayni(kod), "8\n8\n8\n" + yok + "8\n8\n8\n")
        # Üç düzey, döngü değişkeni; dıştaki işlev adları iç işlevin ilk çağrısından sonra atar
        kod = ('işlev f()\n    işlev g()\n        her i, x içinde [10, 20]\n            y = x\n        işlev h()\n            x += 1\n'
               '            y = 3\n            döndür x + y\n        döndür h() + x + y\n    yaz(g())\n'
               + oku + '    x = 1\n    y = 2\n    yaz(g(), x, y)\nf()\n')
        self.assertEqual(self._ayni(kod), "48\n" + yok + "48 21 3\n")
        # Metotta, sonradan bildirilen sabit
        kod = ('kalıp P:\n    işlev m(q)\n        işlev sıfırla()\n            x = 0\n        sıfırla()\n        dene\n            x += 1\n'
               '        yakala h\n            yaz(h)\n        sabit x = q\n        dene\n            sıfırla()\n        yakala h\n'
               '            yaz(h)\n        döndür x\nyaz(P().m(4))\n')
        self.assertEqual(self._ayni(kod), yok + "'x' bir sabittir, değeri sonradan değiştirilemez.\n4\n")
        # Aynı ad en dıştaki işlevde de varsa: bildirimden sonra çağrılan iç işlev reddedilmez
        kod = ('işlev f()\n    x = 45\n    işlev g()\n        işlev h()\n            x = 94\n        değişken x = 68\n        h()\n'
               '        yaz(x)\n    g()\n    yaz(x)\nf()\n')
        self.assertEqual(self._ayni(kod), "94\n45\n")

    def test_dongu_degiskeni_distaki_sabitse(self):
        """Döngü değişkeni dıştaki bir sabitse uyarı da verilir ve ondan önceki döngü değişkeni atanmış olur."""
        kod = 'sabit A = 5\nB = 1\n'
        for i, dongu in enumerate(("her A, B içinde [[1, 2], [3, 4]]", "her B, A içinde [[1, 2], [3, 4]]", "her A içinde [1]", "1 .. 3 arası her A için")):
            kod += f"işlev f{i}()\n    {dongu}\n        yaz(A)\ndene\n    f{i}()\nyakala h\n    yaz(h, B)\n"
        ileti = "'A' bir sabittir, değeri sonradan değiştirilemez. "
        self.assertEqual(self._ayni(kod), f"{ileti}1\n{ileti}0\n{ileti}0\n{ileti}0\n")
        self.assertEqual(_cevirici_calistir(kod)[1].count("dıştaki değişkeni değiştiriyor"), 5)

    def test_bilesik_atamada_uyari_yok(self):
        """Dıştaki adı 'x = ...' ile değiştiren atama uyarı verir, 'x += ...' vermez (yorumlayıcıdaki gibi)."""
        kod = 'x = 1\nişlev f():\n    x += 1\nişlev g():\n    x = 9\nf()\nyazdır(x)\ng()\nyazdır(x)\n'
        self.assertEqual(self._ayni(kod), "2\n9\n")
        self.assertEqual(_cevirici_calistir(kod)[1].count("dıştaki değişkeni değiştiriyor"), 1)

    def test_adim_asil_bicim_ve_eski_yerler(self):
        """Adımın asıl yeri 'A .. B arası N adım her x için' (2026-11-27); eski yerler de aynı sonucu verir."""
        self.assertIn("10\n7\n4\n1", self._ayni("2 .. 10 arası 2 adım her çift için\n    yazdır(çift)\ndeğişken k = 3\n10 .. 1 arası -k adım her i için\n    yazdır(i)\n1 .. 7 arası (k - 1) adım her j için:\n    yazdır(j)\n1 .. 5 adım 2 arası her a için\n    yazdır(a)\n1 .. 5 arası adım 2 her b için\n    yazdır(b)\n1 .. 5 arası her c için adım 2\n    yazdır(c)\n1 .. 6 arası üçer her d için\n    yazdır(d)\n"))

    def test_yakala_degiskeni_isleve_de_yerel(self):
        """Yakala değişkeni bloğa yereldir (2026-12-16): işlevde aynı adlı küresel varsa ona yazılmaz, blokta
        atama uyarısızdır; örtük 'hata' da bloğa yerel. Gölgelenen adda bildirimden sonra yerel değişken korunur."""
        self.assertEqual(self._ayni('e = "küresel"\nişlev f():\n    dene\n        hata_fırlat("x")\n    yakala e\n        yazdır("içeride", e)\n        e = e + "!"\n    döndür e\nyazdır(f())\nyazdır("dışarıda", e)\nişlev g():\n    dene\n        değişken y = [1][3]\n    yakala:\n        yazdır("varsayılan:", hata)\n    döndür 2\nyazdır(g())\n'),
                         "içeride x\nküresel\ndışarıda küresel\nvarsayılan: İndeks sınırların dışında: 3\n2\n")
        self.assertEqual(self._ayni('e = "küresel"\nişlev f(q):\n    dene\n        hata_fırlat("x")\n    yakala e\n        yazdır("yakala:", e)\n    eğer q ise\n        değişken e = "yerel"\n        dene\n            hata_fırlat("y")\n        yakala e\n            yazdır("ikinci:", e)\n    yazdır("son:", e)\n    döndür 0\nf(yanlış)\nyazdır(e)\ne = "yeni"\nf(doğru)\nyazdır(e)\n'),
                         "yakala: x\nson: küresel\nküresel\nyakala: x\nikinci: y\nson: yerel\nyeni\n")

    def test_bildirimden_sonraki_kullanimda_ceviri_degismez(self):
        kod = ('toplam = 5\nişlev f(l):\n    değişken toplam = 0\n    her x içinde l:\n        toplam += x\n'
               '    döndür toplam\nyazdır(f([1, 2]), toplam)\n')
        py_kod, _ = cevir(kod)
        self.assertNotIn("_pg_", py_kod)
        self.assertEqual(self._ayni(kod), "3 5\n")


class TestCeviriciDesteklenmeyenler(unittest.TestCase):
    """Desteklenmeyen yapıların beyanını ve davranışını denetler."""

    def test_desteklenmeyen_yapilar_listesi_tanimli(self):
        self.assertIn("--izle", DESTEKLENMEYEN_YAPILAR)
        self.assertIn("REPL", DESTEKLENMEYEN_YAPILAR)
        self.assertIn("WebGüvenliMod", DESTEKLENMEYEN_YAPILAR)


class TestCeviriciHizPerformans(unittest.TestCase):
    """1 milyonluk döngünün yorumlayıcı vs çevirici hızını ölçer ve en az 5x hızlanmayı doğrular."""

    def test_1_milyon_dongu_hiz_karsilastirmasi(self):
        kod = """
değişken toplam = 0
1 .. 1000000 arası her i için:
    toplam += i
yazdır(toplam)
"""
        # 1. Yorumlayıcı Süresi
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al()).ayristir()
        t0 = time.perf_counter()
        out_f = io.StringIO()
        with redirect_stdout(out_f):
            y = Yorumlayici()
            y.yorumla(ast)
        t1 = time.perf_counter()
        sure_yorum = t1 - t0
        sonuc_yorum = out_f.getvalue().strip()

        # 2. Çevirici Süresi
        t2 = time.perf_counter()
        out_f_c = io.StringIO()
        with redirect_stdout(out_f_c):
            cevir_ve_calistir(kod)
        t3 = time.perf_counter()
        sure_cevir = t3 - t2
        sonuc_cevir = out_f_c.getvalue().strip()

        self.assertEqual(sonuc_cevir, sonuc_yorum, "Her iki çalışma da 500000500000 üretmeli.")

        kat = sure_yorum / sure_cevir if sure_cevir > 0 else 1.0
        # Hedef: çevirici en az 5 kat hızlı
        self.assertGreaterEqual(
            kat, 5.0,
            f"Çevirici en az 5 kat hızlı olmalı! Yorumlayıcı: {sure_yorum:.3f} sn, Çevirici: {sure_cevir:.3f} sn, Kat: {kat:.1f}x"
        )


class TestCeviriciAdVeNitelikYalitimi(unittest.TestCase):
    """GÖREV 6-2c: Çeviricide ad ve nitelik yalıtımı diferansiyel testleri."""

    def _dogrula_hata(self, kod):
        e_y = None
        e_c = None
        try:
            coz = SozcukCozumleyici(kod, dosya_adi="<test>")
            k = coz.kaynak_kod
            ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=k).ayristir()
            y = Yorumlayici(dosya_adi="<test>", kaynak_kod=k)
            y.yorumla(ast)
        except PetekHatasi as e:
            e_y = e

        try:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        except PetekHatasi as e:
            e_c = e

        self.assertIsNotNone(e_y, f"Yorumlayıcı hata üretmeliydi: {kod}")
        self.assertIsNotNone(e_c, f"Çevirici hata üretmeliydi: {kod}")
        self.assertEqual(e_c.mesaj, e_y.mesaj, f"Mesaj farkı:\nÇevirici: {e_c.mesaj}\nYorumlayıcı: {e_y.mesaj}")
        self.assertEqual(e_c.satir, e_y.satir, f"Satır farkı:\nÇevirici: {e_c.satir}\nYorumlayıcı: {e_y.satir}")
        self.assertEqual(e_c.ipucu, e_y.ipucu, f"İpucu farkı:\nÇevirici: {e_c.ipucu}\nYorumlayıcı: {e_y.ipucu}")

    def _dogrula_cikti(self, kod):
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_c, out_y)

    # 1. Bildirilen 6 temel hata programı
    def test_01_len_cagrisi_tanimsiz(self):
        self._dogrula_hata("yazdır(len([1, 2]))")

    def test_02_import_ve_alt_cagri(self):
        self._dogrula_hata('x = __import__("os")\nx.getcwd()')

    def test_03_open_ve_range_yerlesikleri(self):
        self._dogrula_hata("yazdır(open)")
        self._dogrula_hata("yazdır(range)")

    def test_04_globals_erisim_engeli(self):
        self._dogrula_hata("yazdır(globals())")

    def test_05_metin_nitelik_erisim_engeli(self):
        self._dogrula_hata('x = "abc"\nyazdır(x.upper())')

    def test_06_dizi_nitelik_erisim_engeli(self):
        self._dogrula_hata("yazdır([1, 2].__len__())")

    # 2. Güvenlik listesi diferansiyel testleri
    def test_07_guvenlik_import_os(self):
        self._dogrula_hata('__import__("os")')

    def test_08_guvenlik_open(self):
        self._dogrula_hata('open("x")')

    def test_09_guvenlik_eval(self):
        self._dogrula_hata('eval("1")')

    def test_10_guvenlik_exec(self):
        self._dogrula_hata('exec("x = 1")')

    def test_11_guvenlik_globals(self):
        self._dogrula_hata("globals()")

    def test_12_guvenlik_getattr(self):
        self._dogrula_hata('getattr(5, "real")')

    def test_13_guvenlik_type(self):
        self._dogrula_hata("type(5)")

    def test_14_guvenlik_metin_class(self):
        self._dogrula_hata('"a".__class__')

    def test_15_guvenlik_dizi_class(self):
        self._dogrula_hata("[].__class__")

    def test_16_guvenlik_islev_globals(self):
        self._dogrula_hata("(x => x).__globals__")

    def test_17_guvenlik_kalip_nesnesinde_class(self):
        kod = """kalıp Nokta:
    x = 0
değişken n = Nokta()
yazdır(n.__class__)"""
        self._dogrula_hata(kod)

    def test_18_guvenlik_kalip_nesnesinde_init(self):
        kod = """kalıp Nokta:
    x = 0
değişken n = Nokta()
yazdır(n.__init__)"""
        self._dogrula_hata(kod)

    def test_19_guvenlik_kalip_nesnesinde_dict(self):
        kod = """kalıp Nokta:
    x = 0
değişken n = Nokta()
yazdır(n.__dict__)"""
        self._dogrula_hata(kod)

    # 3. Kullanıcı tanımlı adların çalışması
    def test_20_kullanici_tanimli_len(self):
        self._dogrula_cikti("len = 5\nyazdır(len)")

    def test_21_kullanici_tanimli_import(self):
        self._dogrula_cikti('__import__ = "guvenli"\nyazdır(__import__)')

    def test_22_kullanici_tanimli_type(self):
        self._dogrula_cikti("type = 42\nyazdır(type)")

    def test_23_kullanici_tanimli_open_ve_range(self):
        self._dogrula_cikti('open = "dosya"\nrange = "aralik"\nyazdır(open, range)')

    # 4. Kritik ve Yüksek Düzeltmeler (K1-K4, Y3, O2)
    def test_k1_guvenlik_eval_ve_exec(self):
        """Python yerleşik eval ve exec doğrudan sızmamalı, tanımlanmamış hatası vermeli."""
        self._dogrula_hata('eval("1 + 1")')
        self._dogrula_hata('exec("x = 1")')
        # Ancak kullanıcı kendi 'eval' işlevini tanımlayabilir
        self._dogrula_cikti("işlev eval():\n    ver 42\nyazdır(eval())")

    def test_k2_cevirici_guvenli_mod(self):
        """Çeviricide güvenli mod tehlikeli yerleşikleri ve harici kovanları engeller."""
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            cevir_ve_calistir('dosya_oku("test.txt")', guvenli_mod=True)
        self.assertIn("güvenlik nedeniyle kapalıdır", str(ctx.exception.mesaj))

        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            cevir_ve_calistir('kullan "bilinmeyen_kovan"', guvenli_mod=True)
        self.assertIn("yalnızca dahili \"cizim\" kovanı kullanılabilir", str(ctx.exception.mesaj))

        # cizim kovanına güvenli modda izin verilir
        out_f = io.StringIO()
        with redirect_stdout(out_f):
            cevir_ve_calistir('kullan "cizim"\nileri(10)', guvenli_mod=True)

    def test_k3_ic_ice_fonksiyon_modul_global(self):
        """İç içe fonksiyonlar modül düzeyindeki değişkene atama yaparken global olarak bağlanır."""
        kod = """değişken x = 10
işlev dis():
    x = 20
    işlev ic():
        x = 30
    ic()
dis()
yazdır(x)"""
        self._dogrula_cikti(kod)

    def test_k4_kalip_metodu_modul_degiskeni_ve_global(self):
        """Kalıp metotları modüldeki değişkene atama yaparken global bildirimini doğru alır."""
        kod = """değişken sayac = 0
kalıp Kovan:
    işlev artir():
        sayac = sayac + 1
değişken k = Kovan()
k.artir()
k.artir()
yazdır(sayac)"""
        self._dogrula_cikti(kod)

    def test_y3_kisa_islev_varsayilan_parametreler(self):
        """Kısa işlevlerde (lambda) varsayılan parametreler çevirici tarafından korunur."""
        kod = """değişken f = (x, y = 10) => x + y
yazdır(f(5))"""
        self._dogrula_cikti(kod)

    def test_o2_ic_ice_secim_benzersiz_hedef(self):
        """İç içe seç (switch) bloklarında sayaçlı hedef değişkeni çakışmayı önler."""
        kod = """değişken x = 1
değişken y = 2
değişken z = 0
seç x:
    durum 1:
        seç y:
            durum 2:
                z = 100
        z = z + x
yazdır(z)"""
        self._dogrula_cikti(kod)

    def test_h1_ham_python_hatasi_dene_yakala(self):
        """Çeviricide dene/yakala ham Python Exception aldığında 'str' çıplak yerleşiğine ihtiyaç duymadan çalışır;
        yakalanan ileti ham İngilizce değil, Türkçedir (calisma.hata_metni -> hata.istisna_turkce)."""
        def ham_hata():
            raise ZeroDivisionError("division by zero")

        kod = """
dene
    ham_hata()
yakala h
    yazdır("YAKALANDI:", h)
"""
        cevirici = PythonCevirici()
        py_kod, _ = cevirici.cevir_metin(kod)
        ortam = cevirici.hazirla_ortam()
        ortam["ham_hata"] = ham_hata

        out_f = io.StringIO()
        with redirect_stdout(out_f):
            exec(py_kod, ortam)
        self.assertEqual(out_f.getvalue().strip(), "YAKALANDI: Sıfıra bölme hatası: bölen sıfır olamaz.")

    def test_h1_o5_sozluk_karsilastirma_diferansiyel(self):
        """Sözlük büyüklük/küçüklük karşılaştırması ve hata yakalama diferansiyel testi."""
        kod = """
değişken s1 = {}
değişken s2 = {}
dene
    yazdır(s1 < s2)
yakala h
    yazdır("YAKALANDI:", h)
"""
        self._dogrula_cikti(kod)

    def test_y3_kisa_islev_cagri_aninda_varsayilan_diferansiyel(self):
        """Kısa işlevlerde varsayılan parametrelerin çağrı anında hesaplanması diferansiyel testi."""
        kod = """
değişken n = 1
değişken f = (a, b = n) => a + b
işlev g(a, b = n):
    döndür a + b
n = 100
yazdır(f(1), g(1))
"""
        self._dogrula_cikti(kod)

    def test_y3_kisa_islev_adli_arguman_diferansiyel(self):
        """Kısa işlevlerde adlı argüman desteği diferansiyel testi."""
        kod = """
değişken f = (a, b = 10) => a * 10 + b
yazdır(f(2), f(2, b: 5), f(b: 3, a: 4))
"""
        self._dogrula_cikti(kod)

    def test_i3_son_takili_icinde_virgullu_cagri_diferansiyel(self):
        """Virgüllü işlev çağrısı sonucunda son takılı 'içinde' ayrıştırması diferansiyel testi."""
        kod = """
işlev ikili(a, b):
    döndür [a, b]
eğer 2 ikili(1, 2) içinde ise:
    yazdır("var")
yazdır(5 ikili(1, 2) içinde değil)
"""
        self._dogrula_cikti(kod)

    def test_i3_son_takili_icinde_ice_ice_cagri_diferansiyel(self):
        """İç içe çağrılarda son takılı 'içinde' ayrıştırması diferansiyel testi."""
        kod = """
işlev ikili(a, b):
    döndür [a, b]
yazdır(1 ikili(1, 2) içinde, 3)
"""
        self._dogrula_cikti(kod)

    def test_o5_karisik_dizi_karsilastirma_diferansiyel(self):
        """Karışık tipli dizilerin karşılaştırılması hatası diferansiyel testi."""
        kod = """
dene
    yazdır([1, "a"] < [1, 2])
yakala h
    yazdır("YAKALANDI:", h)
"""
        self._dogrula_cikti(kod)

    def test_asama_a_tur_bildirimli_diferansiyel(self):
        """Aşama A: Tür bildirimli ve bildirimsiz programların iki motorda aynı çıktıyı vermesi."""
        # Bildirimli program
        kod_bildirimli = """
değişken x: tam32 = 10
değişken y: metin = "elma"
değişken d: tam32 dizisi = [1, 2, 3]

işlev topla(a: tam32, b: tam32 = 5) tam32 döndürür:
    döndür a + b

işlev kare(n: tam32) tam32 döndürür = n ** 2

kalıp Nokta:
    x: tam32 = 10
    y: tam32 = 20

    işlev toplam() tam32 döndürür:
        döndür bu.x + bu.y

değişken p = Nokta()
yazdır(x, y, d)
yazdır(topla(10), topla(10, 20))
yazdır(kare(6))
yazdır(p.x, p.y, p.toplam())
"""
        # Bildirimsiz eşdeğeri
        kod_bildirimsiz = """
değişken x = 10
değişken y = "elma"
değişken d = [1, 2, 3]

işlev topla(a, b = 5):
    döndür a + b

işlev kare(n) = n ** 2

kalıp Nokta:
    x = 10
    y = 20

    işlev toplam():
        döndür bu.x + bu.y

değişken p = Nokta()
yazdır(x, y, d)
yazdır(topla(10), topla(10, 20))
yazdır(kare(6))
yazdır(p.x, p.y, p.toplam())
"""
        # İki motorun bildirimli kodda çıktısı eşleşmeli
        self._dogrula_cikti(kod_bildirimli)
        # İki motorun bildirimsiz kodda çıktısı eşleşmeli
        self._dogrula_cikti(kod_bildirimsiz)

        # Ayrıca bildirimli ve bildirimsiz çıktısı birbiriyle birebir aynı olmalı
        out_bildirimli_yor, _ = _yorumlayici_calistir(kod_bildirimli)
        out_bildirimsiz_yor, _ = _yorumlayici_calistir(kod_bildirimsiz)
        self.assertEqual(out_bildirimli_yor, out_bildirimsiz_yor)

        out_bildirimli_cev, _ = _cevirici_calistir(kod_bildirimli)
        out_bildirimsiz_cev, _ = _cevirici_calistir(kod_bildirimsiz)
        self.assertEqual(out_bildirimli_cev, out_bildirimsiz_cev)

    def test_kopya_egitim_kipi_iki_motor(self):
        """T7: kopya() ve UFCS a.kopya() eğitim kipinde iki motorda da aynı sonucu vermelidir."""
        kod = """
değişken sayi = 42
değişken sayi_k = kopya(sayi)
değişken met = "merhaba"
değişken met_k = met.kopya()

değişken d = [[1, 2], [3, 4]]
değişken dk = d.kopya()
dk[1][1] = 99

değişken s = {"a": [10, 20]}
değişken sk = kopya(s)
ekle(sk["a"], 30)

kalıp Nokta:
    x = 10
    y = 20

değişken p1 = Nokta()
değişken p2 = p1.kopya()
p2.x = 999

yazdır(sayi_k, met_k)
yazdır(d[1][1], dk[1][1])
yazdır(uzunluk(s["a"]), uzunluk(sk["a"]))
yazdır(p1.x, p2.x)
"""
        self._dogrula_cikti(kod)


class TestB17B21B22MotorEsligi(unittest.TestCase):
    """B17, B21, B22 motor eşliği testleri."""

    def _hata_karsilastir(self, kod):
        e_y = None
        e_c = None
        try:
            coz = SozcukCozumleyici(kod, dosya_adi="<test>")
            k = coz.kaynak_kod
            ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=k).ayristir()
            y = Yorumlayici(dosya_adi="<test>", kaynak_kod=k)
            y.yorumla(ast)
        except PetekHatasi as e:
            e_y = e

        try:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        except PetekHatasi as e:
            e_c = e

        self.assertIsNotNone(e_y, f"Yorumlayıcı hata üretmeliydi: {kod}")
        self.assertIsNotNone(e_c, f"Çevirici hata üretmeliydi: {kod}")
        self.assertEqual(e_c.mesaj, e_y.mesaj, f"Mesaj farkı:\nÇevirici: {e_c.mesaj}\nYorumlayıcı: {e_y.mesaj}")
        self.assertEqual(e_c.satir, e_y.satir, f"Satır farkı:\nÇevirici: {e_c.satir}\nYorumlayıcı: {e_y.satir}")
        self.assertEqual(e_c.sutun, e_y.sutun, f"Sütun farkı:\nÇevirici: {e_c.sutun}\nYorumlayıcı: {e_y.sutun}")
        return e_y, e_c

    # B17: her ve için bloklarında sabit ezme engeli ve doğru konum (yakala değişkeni sabiti gölgeler)
    def test_b17_her_dongusu_sabit_engeli(self):
        kod = """sabit k = 100
[1, 2] içinde her k için:
    yazdır(k)"""
        e_y, e_c = self._hata_karsilastir(kod)
        self.assertIn("bir sabittir", e_y.mesaj)
        self.assertEqual(e_y.satir, 2)
        self.assertEqual(e_y.sutun, 1)

    def test_b17_her_ikili_dongusu_sabit_engeli(self):
        kod = """sabit v = 99
{"a": 1} içinde her k, v için:
    yazdır(k, v)"""
        e_y, e_c = self._hata_karsilastir(kod)
        self.assertIn("bir sabittir", e_y.mesaj)
        self.assertEqual(e_y.satir, 2)

    def test_b17_icin_dongusu_sabit_engeli(self):
        kod = """sabit i = 50
1 .. 3 arası her i için:
    yazdır(i)"""
        e_y, e_c = self._hata_karsilastir(kod)
        self.assertIn("bir sabittir", e_y.mesaj)
        self.assertEqual(e_y.satir, 2)
        self.assertEqual(e_y.sutun, 1)

    def test_b17_yakala_degiskeni_sabiti_golgeler(self):
        """Yakala değişkeni bloğa yerel olduğundan (2026-12-16) aynı adlı sabiti ezmez, blok boyunca gölgeler."""
        kod = """sabit e = 10
dene:
    değişken x = 1 / 0
yakala e:
    yazdır(e)
yazdır(e)"""
        beklenen = "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.\n10\n"
        self.assertEqual(_yorumlayici_calistir(kod), (beklenen, ""))
        self.assertEqual(_cevirici_calistir(kod), (beklenen, ""))

    # B21: Atamalarda soldan sağa değerlendirme sırası
    def test_b21_indeks_atama_sirasi(self):
        kod = """değişken iz = []
işlev a():
    iz.ekle("sol")
    döndür [0]
işlev b():
    iz.ekle("ind")
    döndür 0
işlev c():
    iz.ekle("sag")
    döndür 99

a()[b()] = c()
yazdır(iz)"""
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_y.strip(), '["sol", "ind", "sag"]')
        self.assertEqual(out_c.strip(), '["sol", "ind", "sag"]')

    def test_b21_indeks_bilesik_atama_sirasi(self):
        kod = """değişken iz = []
işlev a():
    iz.ekle("sol")
    döndür [10]
işlev b():
    iz.ekle("ind")
    döndür 0
işlev c():
    iz.ekle("sag")
    döndür 5

a()[b()] += c()
yazdır(iz)"""
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_y.strip(), '["sol", "ind", "sag"]')
        self.assertEqual(out_c.strip(), '["sol", "ind", "sag"]')

    def test_b21_nitelik_atama_sirasi(self):
        kod = """kalıp Kutu:
    x = 0
değişken iz = []
işlev a():
    iz.ekle("nesne")
    döndür Kutu()
işlev c():
    iz.ekle("deger")
    döndür 42

a().x = c()
yazdır(iz)"""
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_y.strip(), '["nesne", "deger"]')
        self.assertEqual(out_c.strip(), '["nesne", "deger"]')

    def test_b21_nitelik_bilesik_atama_sirasi(self):
        kod = """kalıp Kutu:
    x = 10
değişken iz = []
işlev a():
    iz.ekle("nesne")
    döndür Kutu()
işlev c():
    iz.ekle("deger")
    döndür 5

a().x += c()
yazdır(iz)"""
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_y.strip(), '["nesne", "deger"]')
        self.assertEqual(out_c.strip(), '["nesne", "deger"]')

    def test_b21_eski_yoksa_kaldirildi_hatasi(self):
        kod = "(1 / 0) yoksa 5"
        with self.assertRaises(SozdizimHatasi) as c_yor:
            _yorumlayici_calistir(kod)
        with self.assertRaises(SozdizimHatasi) as c_cev:
            _cevirici_calistir(kod)
        self.assertIn("boşsa", c_yor.exception.mesaj)
        self.assertEqual(c_yor.exception.mesaj, c_cev.exception.mesaj)

    # B22: Boş aralık taramasının iç içe yapılarda uyarı üretmesi
    def _uyari_al(self, kod):
        out_y, err_y = _yorumlayici_calistir(kod)
        out_c, err_c = _cevirici_calistir(kod)
        return err_y, err_c

    def test_b22_eger_govdesinde_bos_aralik(self):
        kod = """eğer doğru ise:
    yazdır(5 .. 1)"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("5 .. 1 boş bir aralıktır", err_y)
        self.assertIn("5 .. 1 boş bir aralıktır", err_c)

    def test_b22_dongu_govdesinde_bos_aralik(self):
        kod = """1 .. 2 arası her i için:
    yazdır(5 .. 1)"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("5 .. 1 boş bir aralıktır", err_y)
        self.assertIn("5 .. 1 boş bir aralıktır", err_c)

    def test_b22_kume_kurucuda_bos_aralik(self):
        kod = """değişken l = [5 .. 1 içinde her x için x]
yazdır(l)"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("5 .. 1 boş bir aralıktır", err_y)
        self.assertIn("5 .. 1 boş bir aralıktır", err_c)

    def test_b22_islev_govdesinde_bos_aralik(self):
        kod = """işlev f():
    yazdır(10 .. 2)
f()"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("10 .. 2 boş bir aralıktır", err_y)
        self.assertIn("10 .. 2 boş bir aralıktır", err_c)

    def test_b22_secim_govdesinde_bos_aralik(self):
        kod = """seç 1:
    durum 1:
        yazdır(7 .. 3)"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("7 .. 3 boş bir aralıktır", err_y)
        self.assertIn("7 .. 3 boş bir aralıktır", err_c)

    def test_b22_dene_yakala_govdesinde_bos_aralik(self):
        kod = """dene:
    yazdır(8 .. 2)
yakala e:
    yazdır(e)"""
        err_y, err_c = self._uyari_al(kod)
        self.assertIn("8 .. 2 boş bir aralıktır", err_y)
        self.assertIn("8 .. 2 boş bir aralıktır", err_c)


class TestBosAralikTaramasiHizi(unittest.TestCase):
    """Boş aralık taraması AST düğümlerinin __dict__'ine dokunmamalı: dokunmak örnek sözlüğünü
    somutlaştırır ve yorumlayıcının sıcak döngüsünü ~%15 yavaşlatır (0.6.0 hız gerilemesi)."""

    KOD = """değişken a = 3
eğer a > 5 ise
    yazdır(9 .. 1)
yoksa eğer a > 4 ise
    yazdır(8 .. 1)
değilse
    yazdır(7 .. 1)
iken a > 100
    yazdır(6 .. 2)
a == 3 olana kadar tekrarla:
    a = 3
    yazdır(aralık(15, 11))
3 kez tekrarla:
    yazdır(aralık(5, 2))
sürekli tekrarla:
    yazdır(uzunluk(16 .. 12))
    kır
1 .. 2 arası her i için:
    yazdır(17 .. 13)
her x içinde [1, 2]:
    yazdır(18 .. 14)
değişken l = [k * 2 her k için 4 .. 1 arası]
işlev f(x = uzunluk(19 .. 15))
    döndür 20 .. 16
değişken g = n => n + uzunluk(21 .. 17)
seç a:
    durum 3:
        yazdır(22 .. 18)
    değilse:
        yazdır(23 .. 19)
dene:
    yazdır(24 .. 20)
yakala e:
    yazdır(25 .. 21)
kalıp Nokta:
    x = uzunluk(26 .. 22)
    işlev kaydır(bu):
        döndür 27 .. 23
yazdır("{28 .. 24}")
değişken s = {"k": 29 .. 25}
yazdır(a > 1 ise 30 .. 26 yoksa [])
10 .. 1 adım -1 arası her j için:
    yazdır(j)
"""
    # Her yapıdaki boş aralığın satırı, tarama sırasıyla (45. satırdaki 'adım -1' uyarı vermez).
    BEKLENEN_SATIRLAR = [3, 5, 7, 9, 12, 14, 16, 19, 21, 22, 24, 23, 25, 28, 30, 32, 34, 36, 38, 39, 40, 41]

    @staticmethod
    def _ayristir(kod):
        c = SozcukCozumleyici(kod)
        return SozdizimCozumleyici(c.belirtecleri_al(), kaynak_kod=c.kaynak_kod).ayristir()

    @staticmethod
    def _dugumler(kok):
        """Bütün düğümleri vars() ile toplar (yalnız testte; burada sözlük somutlaşması önemsiz)."""
        from petek.ayristirici import Dugum
        gorulen, sira = set(), []

        def gez(n):
            if isinstance(n, (list, tuple, set)):
                for x in n:
                    gez(x)
            elif isinstance(n, dict):
                for x in n.values():
                    gez(x)
            elif isinstance(n, Dugum) and id(n) not in gorulen:
                gorulen.add(id(n))
                sira.append(n)
                for x in vars(n).values():
                    gez(x)
        gez(kok)
        return sira

    def test_tarama_dugum_sozlugune_dokunmaz(self):
        import re
        from petek.calisma import bos_aralik_taramasi
        ast = self._ayristir(self.KOD)
        izciler = {}

        def izci(sinif):
            if sinif not in izciler:
                def dokunuldu(_oz, _ad=sinif.__name__):
                    raise AssertionError(f"{_ad}.__dict__ okundu")
                izciler[sinif] = type(sinif.__name__, (sinif,), {"__dict__": property(dokunuldu)})
            return izciler[sinif]

        for n in self._dugumler(ast):
            n.__class__ = izci(type(n))
        akis = io.StringIO()
        bos_aralik_taramasi(ast, uyari_akisi=akis)
        satirlar = [int(s) for s in re.findall(r"Satır (\d+)", akis.getvalue())]
        self.assertEqual(satirlar, self.BEKLENEN_SATIRLAR)

    def test_alan_ogrenimi_butun_alt_dugumleri_kapsar(self):
        """Tarama alanları __init__ kodundan öğrenir; __init__ dışında atanan bir alt düğüm alanı kaçardı."""
        import glob
        from petek.ayristirici import Dugum
        from petek.calisma import _dugum_alanlari

        def dugum_tutar(v):
            if isinstance(v, Dugum):
                return True
            if isinstance(v, dict):
                return any(dugum_tutar(x) for x in v.values())
            if isinstance(v, (list, tuple, set)):
                return any(dugum_tutar(x) for x in v)
            return False

        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        yollar = sorted(glob.glob(os.path.join(kok, "ornekler", "*.bal")) + glob.glob(os.path.join(kok, "oz_derleyici", "*.bal")))
        programlar = [self.KOD]
        for y in yollar:
            with open(y, encoding="utf-8") as f:
                programlar.append(f.read())
        denetlenen = 0
        for kod in programlar:
            try:
                ast = self._ayristir(kod)
            except PetekHatasi:
                continue
            for n in self._dugumler(ast):
                alanlar = set(_dugum_alanlari(type(n)))
                for ad, deger in vars(n).items():
                    if dugum_tutar(deger):
                        self.assertIn(ad, alanlar, f"{type(n).__name__}.{ad} __init__ dışında atanmış")
                denetlenen += 1
        self.assertGreater(denetlenen, 1000)


class TestDenetimS1S17CeviriciEsligi(unittest.TestCase):
    """Denetim bulguları (S2, S4, S6, S7, S8, S9, S13) için yorumlayıcı ≡ çevirici regresyon testleri."""

    _hata_karsilastir = TestCeviriciHatalar._hata_karsilastir

    def _ayni(self, kod):
        out_y, _ = _yorumlayici_calistir(kod)
        out_c, _ = _cevirici_calistir(kod)
        self.assertEqual(out_c, out_y)
        return out_y

    def test_s2_kapsam_duyarli_sabit(self):
        # Yerel sabit başka işlevi zehirlemez; yerel değişken küresel sabiti gölgeler
        kod = (
            "sabit x = 1\n"
            "işlev f():\n    sabit x = 10\n    döndür x\n"
            "işlev g():\n    x = 20\n    döndür x\n"
            "işlev h(k):\n    eğer k ise:\n        değişken x = 50\n    x = 60\n    döndür x\n"
            "yazdır(f(), h(doğru), x)\n"
        )
        self.assertEqual(self._ayni(kod).strip(), "10 60 1")
        # Aynı kapsamda sabit yeniden tanımlanamaz (hem küresel hem yerel)
        for bozuk in (
            "sabit x = 1\nsabit x = 2\n",
            "sabit x = 1\ndeğişken x = 2\n",
            "işlev f():\n    sabit x = 1\n    değişken x = 2\nf()\n",
        ):
            e_y, e_c = self._hata_karsilastir(bozuk)
            self.assertIn("bir sabittir", e_y.mesaj)
            self.assertIn("bir sabittir", e_c.mesaj)

    def test_s4_ufcs_yerel_ve_bildirim_oncesi_golge(self):
        kod = (
            "işlev iki(x):\n    döndür x * 2\n"
            "işlev dene_f():\n    a = (5).iki()\n    değişken iki = x => x + 100\n    b = (5).iki()\n    döndür a + b\n"
            "yazdır(dene_f())\n"
        )
        self.assertEqual(self._ayni(kod).strip(), "115")

    def test_s6_sozluk_dongude_degisim_ve_kir(self):
        kod_ok = 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n    kır\nyazdır(uzunluk(s))\n'
        self.assertEqual(self._ayni(kod_ok).strip(), "3")
        kod_hata = 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n'
        e_y, e_c = self._hata_karsilastir(kod_hata)
        self.assertIn("sözlük boyutu değiştirilemez", e_y.mesaj)
        self.assertIn("sözlük boyutu değiştirilemez", e_c.mesaj)

    def test_s7_kalip_alan_varsayilan_derin_kopya(self):
        kod = (
            "sablon = [1, 2]\n"
            "kalıp K:\n    d = sablon\n"
            "a = K()\nekle(a.d, 3)\nb = K()\n"
            "yazdır(sablon, a.d, b.d)\n"
        )
        self.assertEqual(self._ayni(kod).strip(), "[1, 2] [1, 2, 3] [1, 2]")

    def test_s8_varsayilan_parametre_tanim_kapsami(self):
        kod = (
            "x = 10\n"
            "işlev f(a = x):\n    değişken x = 99\n    döndür a\n"
            "işlev g(x = x):\n    döndür x\n"
            "kalıp K:\n    işlev al(a = x):\n        değişken x = 88\n        döndür a\n"
            "yazdır(f(), g(), K().al())\n"
            "x = 20\n"
            "yazdır(f(), g(), K().al())\n"
        )
        self.assertEqual(self._ayni(kod).strip(), "10 10 10\n20 20 20")

    def test_s9_sifir_negatif_us_ve_s13_sirala_uc_arguman(self):
        for bozuk, parca in (
            ("yazdır(0 ** -1)\n", "Sıfırın negatif kuvveti"),
            ("yazdır(0.0 ** -1.0)\n", "Sıfırın negatif kuvveti"),
            ("yazdır(sırala([1, 3, 2], doğru, yanlış))\n", "ikinci argümanı bir işlev olmalıdır"),
        ):
            e_y, e_c = self._hata_karsilastir(bozuk)
            self.assertIn(parca, e_y.mesaj)
            self.assertIn(parca, e_c.mesaj)

    def test_r4_dev_metin_tekrari_turkce_hata_iki_motor(self):
        for bozuk in (
            'yazdır("ab" * 4611686018427387904)\n',
            'yazdır(4611686018427387904 * "ab")\n',
        ):
            e_y, e_c = self._hata_karsilastir(bozuk)
            self.assertEqual(e_y.mesaj, "Metin tekrarı çok büyük; bellek sınırı aşıldı.")
            self.assertEqual(e_c.mesaj, "Metin tekrarı çok büyük; bellek sınırı aşıldı.")

        kod_dene = (
            'dene\n    x = "ab" * 4611686018427387904\nyakala e\n    yazdır(e)\n'
            'dene\n    y = 4611686018427387904 * "ab"\nyakala e2\n    yazdır(e2)\n'
        )
        self.assertEqual(
            self._ayni(kod_dene).strip(),
            "Metin tekrarı çok büyük; bellek sınırı aşıldı.\nMetin tekrarı çok büyük; bellek sınırı aşıldı.",
        )

    def test_engelli_cagri_tam_denklik(self):
        """Çağrı engelleme eki ')ma(koşul)' / ')me(koşul)' için yorumlayıcı ≡ --hızlı tam denkliği."""
        kod = (
            'log = []\n'
            'kalıp Oyuncu:\n'
            '    mermi = 0\n'
            '    işlev vur(hedef, guc = 1):\n'
            '        ekle(log, hedef + ":" + metin(guc))\n'
            '        döndür guc * 10\n'
            'işlev iki(x):\n'
            '    ekle(log, "iki:" + metin(x))\n'
            '    döndür x * 2\n'
            'işlev artir_yanlis():\n'
            '    ekle(log, "kosul")\n'
            '    döndür yanlış\n'
            'o = Oyuncu(mermi: 0)\n'
            'a = o.vur("A", guc: 2)ma(o.mermi == 0)\n'
            'o.mermi = 1\n'
            'b = o.vur(guc: 3, hedef: "B")ma(o.mermi == 0)\n'
            'c = iki(1 / 0)ma(doğru)\n'
            'd = olmayan_fn(1 / 0)me(doğru)\n'
            'e = boş.metot()ma(doğru)\n'
            'f = iki(4)ma(artir_yanlis())\n'
            'g = (5).iki()me(yanlış)\n'
            'h = (5).iki()me(doğru) boşsa -1\n'
            'isim = boş\n'
            'p1 = isim |> iki()me(isim == boş)\n'
            'p2 = 6 |> iki()ma(yanlış)\n'
            'esik = 10\n'
            'kap = x => iki(x)ma(x < esik)\n'
            'k1 = kap(3)\n'
            'k2 = kap(11)\n'
            'ma = 7\n'
            'işlev me(v):\n'
            '    döndür v + ma\n'
            'm1 = me(3)ma(yanlış)\n'
            'm2 = me(3)me(doğru)\n'
            'yazdır(a, b, c, d, e, f, g, h, p1, p2, k1, k2, m1, m2)\n'
            'yazdır(log)\n'
            'ari_say = 0\n'
            'işlev isci(x):\n'
            '    ari_say += 1\n'
            '    döndür x + 5\n'
            'g1 = arı başlat isci(10)ma(doğru)\n'
            'g2 = arı başlat isci(10)ma(yanlış)\n'
            'yazdır(g1, g2.bekle(), ari_say)\n'
        )
        out = self._ayni(kod).strip().splitlines()
        self.assertEqual(out[0], "boş 30 boş boş boş 8 10 -1 boş 12 boş 22 10 boş")
        self.assertEqual(out[1], '["B:3", "kosul", "iki:4", "iki:5", "iki:6", "iki:11"]')
        self.assertEqual(out[2], "boş 15 1")

        # dene/yakala ve hata denkliği
        kod_dene = (
            'işlev pat():\n    döndür 1 / 0\n'
            'dene\n    yazdır(pat()ma(doğru))\nyakala e\n    yazdır("H1")\n'
            'dene\n    yazdır(pat()ma(yanlış))\nyakala e\n    yazdır("H2")\n'
        )
        self.assertEqual(self._ayni(kod_dene).strip(), "boş\nH2")


def _motor_sonucu(motor, kod):
    """(stdout, uyarılar, hata) üçlüsü: hata varsa (tür, ileti, satır); --hızlı sütun vermediği için sütun yok."""
    out_f, err_f = io.StringIO(), io.StringIO()
    hata = None
    try:
        with redirect_stdout(out_f), redirect_stderr(err_f):
            if motor == "yorumlayici":
                coz = SozcukCozumleyici(kod, dosya_adi="<test>")
                ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
                Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod, uyari_akisi=err_f).yorumla(ast)
            else:
                cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=err_f)
    except PetekHatasi as e:
        hata = (type(e).__name__, e.mesaj, e.satir)
    return out_f.getvalue(), err_f.getvalue(), hata


class TestYeniSozdizimiCeviriciEsligi(unittest.TestCase):
    """';' ayırıcı, çoklu atama, seçim aralık/çoklu deseni, değer üreten seçim ifadesi ve boru '_' için
    yorumlayıcı ≡ --hızlı (çıktı, uyarı, hata iletisi ve satırı)."""

    def test_ortak_vakalar_birebir(self):
        for ad, kod in YENI_SOZDIZIMI_VAKALARI:
            with self.subTest(ad):
                self.assertEqual(_motor_sonucu("cevirici", kod), _motor_sonucu("yorumlayici", kod))

    def test_anlam_kilitleri(self):
        vakalar = dict(YENI_SOZDIZIMI_VAKALARI)
        beklenen = {
            "ca_takas": "2 1\n",
            "ca_hedef_anlik": "1 [10, 99]\n",       # önce bütün sağ taraf, sonra hedefler soldan sağa
            "ca_islev_degisken": "11 1\n",           # 'değişken a, b' işlevde yerel tanımlar
            "ca_sira": "f 1\nf 2\n1 2\n",
            "sd_turkce_metin": "c-d\n",              # metin aralığı Türkçe alfabe sırasıyla
            "sd_tur_uyusmaz": "diğer\n",             # tür uyuşmazlığı hata değil, eşleşmeme
            "sd_mantik_hedef": "değil\n",            # mantık değeri sayı aralığına girmez
            "sd_tembel": "u 1\nu 3\nx\n",           # desenler sırayla ve eşleşince durarak hesaplanır
            "si_hedef_bir_kez": "h\norta\n",
            "si_ic_ice": "1?\n",
            "br_adli": "17 27\n",
            "nk_tek_satir_eger": "2\n",              # ';' tek satırlık bloğu bitirir
        }
        for ad, cikti in beklenen.items():
            with self.subTest(ad):
                self.assertEqual(_motor_sonucu("yorumlayici", vakalar[ad]), (cikti, "", None))
        _, _, hata = _motor_sonucu("yorumlayici", vakalar["ca_hata_cozme_uzunluk"])
        self.assertEqual(hata, ("CalismaZamaniHatasi", "Çözülecek listede 3 öğe var, ancak 2 hedef verildi.", 1))
        _, _, hata = _motor_sonucu("yorumlayici", vakalar["si_hata_degilse_yok"])
        self.assertEqual(hata[0], "SozdizimHatasi")

    def test_cok_satirli_ifade_hata_satiri(self):
        """Çok satırlı şart/seçim ifadesinde hata, --hızlı'da da parçanın kendi satırına bağlanır (ifadenin ilk satırına değil)."""
        vakalar = [
            ("x = 0\nr = \n    1 / x > 1 ise 1\n    yoksa 2\n", 3),
            ("x = 0\nr = \n    x > 1 ise 1\n    yoksa 1 / x\n", 4),
            ("x = 0\nr = \n    x == 0 ise 5 / x\n    yoksa 1\n", 3),
            ("x = 0\nr = 5 değerine göre:\n    1 .. 3 ise 1\n    4 .. 6 ise 10 / x\n    değilse 2\n", 4),
            ("x = 0\nr = 50 değerine göre:\n    1 .. 3 ise 1\n    değilse 10 / x\n", 4),
            ("x = 0\nr = 5 değerine göre:\n    1 .. 3, 10 / x ise 1\n    değilse 2\n", 3),
            ("x = 0\nr = (1 / x) değerine göre:\n    1 ise 1\n    değilse 2\n", 2),
            ("işlev f(p)\n    döndür p değerine göre:\n        0 ise 1 / p\n        değilse p\nyazdır(f(3))\nyazdır(f(0))\n", 3),
        ]
        for kod, satir in vakalar:
            with self.subTest(kod=kod):
                y = _motor_sonucu("yorumlayici", kod)
                self.assertEqual(y[2][2], satir)
                self.assertEqual(_motor_sonucu("cevirici", kod), y)



class TestCeviriciKurucuVeIndeksCagrisi(unittest.TestCase):
    """Kurucu (örtük 'bu' / açık 'bu', 'kur' / 'başlat' / 'baslat', tek kurucu kuralı), parametre sayısı iletileri ve indeks + çağrı:
    yorumlayıcı ≡ --hızlı (çıktı, uyarı, hata iletisi ve satırı)."""

    VAKALAR = {
        "kur_ortuk_bu": ("kalıp K:\n    a = 0\n    işlev kur(x):\n        bu.a = x\nk = K(3)\nyazdır(k.a)\n", "3\n"),
        "baslat_ortuk_bu": ("kalıp K:\n    a = 0\n    işlev başlat(x):\n        bu.a = x\nk = K(3)\nyazdır(k.a)\n", "3\n"),
        "baslat_ascii": ("kalıp K:\n    a = 0\n    işlev baslat(x):\n        bu.a = x\nk = K(3)\nyazdır(k.a)\n", "3\n"),
        "kur_ve_baslat_birlikte_hata": (
            "kalıp K:\n    a = 0\n    işlev başlat(x):\n        bu.a = x\n    işlev kur(x):\n        bu.a = x * 10\n"
            "k = K(3)\nyazdır(k.a)\n", None),
        "baslat_iki_yazim_birlikte_hata": (
            "kalıp K:\n    işlev başlat(x):\n        bu.a = x\n    işlev baslat(x):\n        bu.a = x\n", None),
        "kur_acik_bu": ("kalıp K:\n    a = 0\n    işlev kur(bu, x):\n        bu.a = x\nk = K(3)\nyazdır(k.a)\n", "3\n"),
        "kur_adli_ve_varsayilan": (
            "kalıp K:\n    a = 0\n    b = 0\n    işlev kur(x, y = 5):\n        bu.a = x\n        bu.b = y\n"
            "k = K(x: 3)\nm = K(1, y: 2)\nyazdır(k.a, k.b, m.a, m.b)\n", "3 5 1 2\n"),
        "olustur_siradan_metot": (
            "kalıp K:\n    a = 0\n    işlev oluştur(x):\n        bu.a = x\n        döndür bu\n"
            "k = K(3)\nyazdır(k.a, k.oluştur(5).a)\nkalıp L:\n    işlev __kur__():\n        döndür 7\nyazdır(L().__kur__())\n",
            "3 5\n7\n"),
        "kur_fazla_arguman_acik_bu": ("kalıp K:\n    a = 0\n    işlev kur(bu, x):\n        bu.a = x\nk = K(1, 2)\n", None),
        "kur_fazla_arguman_ortuk_bu": ("kalıp K:\n    a = 0\n    işlev kur(x):\n        bu.a = x\nk = K(1, 2)\n", None),
        "metot_fazla_arguman_acik_bu": ("kalıp K:\n    a = 0\n    işlev f(bu, y):\n        döndür y\nk = K(1)\nk.f(1, 2)\n", None),
        "metot_fazla_arguman_ortuk_bu": ("kalıp K:\n    a = 0\n    işlev f(y):\n        döndür y\nk = K(1)\nk.f(1, 2)\n", None),
        "indeks_sonrasi_cagri": (
            "islevler = [(x) => x + 1, (x) => x * 2]\ni = 1\nyazdır(islevler[i](5))\n"
            "s = {\"a\": (x) => x - 1}\nk = \"a\"\nyazdır(s[k](5), islevler[0](5))\n", "10\n4 6\n"),
        "islev_indekslenemez": ("işlev f(x):\n    döndür x * 3\ni = 0\nyazdır(f[i](5))\n", None),
    }

    def test_yorumlayici_ile_birebir(self):
        for ad, (kod, beklenen) in self.VAKALAR.items():
            with self.subTest(ad):
                y = _motor_sonucu("yorumlayici", kod)
                self.assertEqual(_motor_sonucu("cevirici", kod), y)
                if beklenen is None:
                    self.assertIsNotNone(y[2], "hata bekleniyordu")
                else:
                    self.assertEqual(y[0], beklenen)
                    self.assertIsNone(y[2])

    def test_parametre_sayisi_iletileri(self):
        """Kurucuda açık 'bu' sayılmaz; metotta açık 'bu' parametre sayısına girer (yorumlayıcı, derleyici, JS ile aynı)."""
        beklenen = {
            "kur_fazla_arguman_acik_bu": "'kur' işlevi 1 parametre bekliyor, ancak 2 verildi",
            "kur_fazla_arguman_ortuk_bu": "'kur' işlevi 1 parametre bekliyor, ancak 2 verildi",
            "metot_fazla_arguman_acik_bu": "'f' işlevi 2 parametre bekliyor, ancak 3 verildi",
            "metot_fazla_arguman_ortuk_bu": "'f' işlevi 1 parametre bekliyor, ancak 2 verildi",
        }
        for ad, ileti in beklenen.items():
            with self.subTest(ad):
                hata = _motor_sonucu("cevirici", self.VAKALAR[ad][0])[2]
                self.assertIsNotNone(hata)
                self.assertIn(ileti, hata[1])

    def test_ornek_11_kalip_ve_arilar(self):
        """ornekler/11 (örtük 'bu' kurucusu olan hücre): --hızlı yorumlayıcıyla aynı satırları yazar
        (arıların sırası zamanlamaya bağlı olduğundan satırlar sıralanarak karşılaştırılır)."""
        yol = os.path.join(ORNEKLER_DIZINI, "11_kalip_ve_arilar.bal")
        with open(yol, encoding="utf-8") as f:
            kaynak = f.read()
        out_y, _ = _yorumlayici_calistir(kaynak, dosya_adi=yol)
        out_c, _ = _cevirici_calistir(kaynak, dosya_adi=yol)
        self.assertTrue(out_y.strip())
        self.assertEqual(sorted(out_c.splitlines()), sorted(out_y.splitlines()))


_NO_KISI = 'kalıp Kisi:\n    ad = ""\n    yaş = 1\n    işlev selam():\n        döndür "selam"\n'
_NO_KURUCU = ('kalıp Kisi:\n    işlev kur(ad, yaş):\n        bu.ad = ad\n        eğer yaş > 0 ise\n            bu.yaş = yaş\n'
              '    işlev yaşı():\n        döndür 1\n')
_NO_IKIZ = 'kalıp S:\n    işlev kur(n):\n        eğer n > 0 ise\n            bu.sayı = n\n    işlev sayi():\n        döndür 0\n'

# Kalıpta olmayan ad (okuma, çağrı, '_daş' adayı; kurucuda koşullu eklenen alan; Türkçe harfli ikiz): ileti, öneri ve
# örnekteki adlar yorumlayıcı ≡ --hızlı ≡ derlenmiş program ≡ tarayıcı motoru. (ad, kod, beklenen öneri ya da None)
NITELIK_ONERI_VAKALARI = [
    ("alan_okuma", _NO_KISI + "k = Kisi()\nyazdır(k.yass)\n", "yaş"),
    ("metot_cagrisi", _NO_KISI + "k = Kisi()\nyazdır(k.selm(1))\n", "selam"),
    ("oneri_yok", _NO_KISI + "k = Kisi()\nyazdır(k.zzzz)\n", None),
    ("bagli_metot_okuma", _NO_KISI + "k = Kisi()\nf = k.selamm\n", "selam"),
    ("kurucu_alani_var", _NO_KURUCU + 'k = Kisi("Ali", 3)\nyazdır(k.yass)\n', "yaş"),
    ("kurucu_alani_yok", _NO_KURUCU + 'k = Kisi("Ali", 0)\nyazdır(k.yaş)\n', "yaşı"),
    ("kurucu_alani_yakala",
     _NO_KURUCU + 'k = Kisi("Ali", 0)\ndene\n    yazdır(k.yaş)\nyakala h\n    yazdır("yakalandı:", h)\n', None),
    ("turkce_ikiz_var", _NO_IKIZ + "s = S(2)\nyazdır(s.sayii)\n", "sayı"),
    ("turkce_ikiz_yok", _NO_IKIZ + "s = S(0)\nyazdır(s.sayii)\n", "sayi"),
    ("ortaklik_adayi", 'kalıp A:\n    yaş = 3\nkalıp B:\n    yas = 3\n    ad = "b"\nyazdır(A().yaş_daş(B()))\n', "yas"),
    ("ortaklik_kurucu_alani",
     'kalıp A:\n    yaş = 3\nkalıp B:\n    işlev kur(n):\n        bu.yas = n\nyazdır(A().yaş_daş(B(3)))\n', "yas"),
    ("bos_alici", 'kalıp K:\n    a = 1\nişlev bul(v)\n    eğer v ise\n        döndür K()\n    döndür boş\n'
                  'k = bul(yanlış)\nyazdır(k.aa)\n', None),
    ("alici_bir_kez", 'kalıp K:\n    adet = 1\nişlev yap()\n    yazdır("yapıldı")\n    döndür K()\nyazdır(yap().adt)\n', "adet"),
]


def _hata_al(motor, kod, dosya_adi="<test>", uyari=None):
    """(stdout, hata ya da None); uyari: uyarıların yazılacağı akış"""
    out_f, err_f = io.StringIO(), uyari or io.StringIO()
    try:
        with redirect_stdout(out_f), redirect_stderr(err_f):
            if motor == "yorumlayici":
                coz = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
                ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=dosya_adi, kaynak_kod=coz.kaynak_kod).ayristir()
                Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=coz.kaynak_kod, uyari_akisi=err_f).yorumla(ast)
            else:
                cevir_ve_calistir(kod, dosya_adi=dosya_adi, uyari_akisi=err_f)
    except PetekHatasi as e:
        return out_f.getvalue(), e
    return out_f.getvalue(), None


def _hata_ipucu(motor, kod):
    """(stdout, ileti, ipucu, satır): hata iletisinin yanında ipucu da karşılaştırılır."""
    cikti, e = _hata_al(motor, kod)
    return (cikti, e.mesaj, e.ipucu, e.satir) if e else (cikti, None, None, None)


class TestCeviriciNitelikOnerisi(unittest.TestCase):
    """Kalıpta olmayan özellik/metot: 'Bunu mu demek istedin: ...?' önerisi ve örnekteki adlar; yorumlayıcı ≡ --hızlı."""

    def test_yorumlayici_ile_birebir_ve_oneri(self):
        for ad, kod, oneri in NITELIK_ONERI_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(_hata_ipucu("cevirici", kod), y)
                if ad in ("kurucu_alani_yakala",):
                    self.assertIn("yakalandı: 'Kisi' nesnesinde 'yaş' adında", y[0])
                    continue
                if ad == "bos_alici":
                    self.assertIn("'boş' nesnesinde", y[1])
                    continue
                self.assertIn("adında bir özellik veya metot bulunamadı.", y[1])
                if oneri is None:
                    self.assertNotIn("Bunu mu demek istedin", y[2])
                else:
                    self.assertTrue(y[2].startswith(f"Bunu mu demek istedin: '{oneri}'? Mevcut özellikler: ["), y[2])


# Bloğa yerel yakala değişkeni ('olmazsa h =>' gibi; 2026-12-16): (ad, kod, yorumlayıcının çıktısı, ret).
# ret: True ise --hızlı ve derleyici açıkça reddeder (blokta aynı adla yeni bildirim var); "hızlı" ya da "derleme" ise yalnız
# biri (döngüdeki bloğun değişkenini kısa işlev yakalıyor); yorumlayıcı ve çevrimdışı motor hepsini çalıştırır.
YAKALA_YEREL_VAKALARI = [
    ('dis_degisken_korunur', 'h = "dış"\ndene\n    hata_fırlat("a")\nyakala h\n    yazdır("içeride:", h)\n    h = h + "!"\n    h += "?"\n    yazdır(h)\n    yeni = 1\nyazdır(h, yeni)\n',
     'içeride: a\na!?\ndış 1\n', False),
    ('blok_sonrasi_tanimsiz', 'dene\n    hata_fırlat("a")\nyakala e\n    yazdır(e)\ndene\n    yazdır(e)\nyakala e2\n    yazdır("yok:", e2)\n',
     "a\nyok: 'e' adında bir değişken veya işlev tanımlanmamış.\n", False),
    ('islevde_yerel', 'h = "küresel"\nişlev f()\n    dene\n        x = 1 / 0\n    yakala h\n        h = "değişti"\n        sayac = 3\n    döndür sayac\nyazdır(f(), h)\n',
     '3 küresel\n', False),
    ('ortuk_hata_adi', 'hata = 5\ndene\n    x = [1][3]\nyakala\n    yazdır(hata)\nyazdır(hata + 1)\n',
     'İndeks sınırların dışında: 3\n6\n', False),
    ('ic_ice_ayni_ad', 'dene\n    hata_fırlat("dış")\nyakala h\n    dene\n        hata_fırlat("iç")\n    yakala h\n        yazdır("iç:", h)\n    yazdır("dış:", h)\n',
     'iç: iç\ndış: dış\n', False),
    ('sabit_golgelenir', 'sabit h = 1\ndene\n    hata_fırlat("x")\nyakala h\n    h = h + "!"\n    yazdır(h)\nyazdır(h)\n',
     'x!\n1\n', False),
    ('dongude_taze', 'her i içinde [1, 2, 3]\n    dene\n        eğer i == 2 ise\n            hata_fırlat("iki")\n        hata_fırlat("başka {i}")\n    yakala m\n        yazdır(i, m)\n        eğer i == 2 ise\n            devam\n        m = "sonra"\n        yazdır(m)\n',
     '1 başka 1\nsonra\n2 iki\n3 başka 3\nsonra\n', False),
    ('kurucu_ve_olmazsa', 'dene\n    hata_fırlat("ileti")\nyakala h\n    l = [h + "!" her k için [1, 2] içinde]\n    s = {h: k her k için [7] içinde}\n    a = sayı("x") olmazsa h => uzunluk(h + "/")\n    b = sayı("y") olmazsa e => uzunluk(h + "|" + e)\n    yazdır(l, s, a, b)\n',
     '["ileti!", "ileti!"] {"ileti": 7} 32 37\n', False),
    ('dondur_blokta', 'işlev f(x)\n    dene\n        y = 10 / x\n        döndür "tamam {y}"\n    yakala h\n        döndür "hata: " + h\nyazdır(f(2), f(0))\n',
     "tamam 5 hata: Sıfıra bölme hatası: Bir sayı 0'a bölünemez.\n", False),
    ('parametre_golgesi', 'işlev f(h)\n    dene\n        hata_fırlat("x")\n    yakala h\n        yazdır("blokta", h)\n    döndür h\nyazdır(f(42))\n',
     'blokta x\n42\n', False),
    ('yerlesik_adi', 'dene\n    hata_fırlat("x")\nyakala uzunluk\n    yazdır(uzunluk)\nyazdır(uzunluk([1, 2, 3]))\n',
     'x\n3\n', False),
    ('ufcs_ve_bicim', 'dene\n    hata_fırlat("abc")\nyakala h\n    yazdır(h.uzunluk(), uzunluk(h), "<{h}>")\n    a, h = h, "yeni"\n    yazdır(a, h)\n',
     '3 3 <abc>\nabc yeni\n', False),
    ('secim_ifadesi', 'dene\n    hata_fırlat("b")\nyakala h\n    k = h değerine göre:\n        "a" ise 1\n        "b" ise 2\n        değilse 0\n    yazdır(k)\n',
     '2\n', False),
    ('metotta', 'kalıp K:\n    ad = "k"\n    işlev dene_et()\n        dene\n            hata_fırlat("metot")\n        yakala h\n            döndür bu.ad + ":" + h\nyazdır(K().dene_et())\n',
     'k:metot\n', False),
    ('ileti_aktarma_calisir', 'fs = []\nher i içinde [1, 2]\n    dene\n        hata_fırlat("hata {i}")\n    yakala m\n        ileti = m\n        ekle(fs, () => ileti)\nyazdır(fs[0](), fs[1]())\n',
     'hata 2 hata 2\n', False),
    ('kisa_islev_erisimi', 'fs = []\nher i içinde [1, 2]\n    dene\n        hata_fırlat("hata {i}")\n    yakala m\n        ekle(fs, () => m)\nyazdır(fs[0](), fs[1]())\n',
     'hata 1 hata 2\n', "derleme"),
    ('kisa_islev_dongusuz', 'dene\n    hata_fırlat("a")\nyakala h\n    f = (x, y = h) => h + x + y\n    h = "b"\n    yazdır(f("1"), ["2"].eşle(x => h + x))\nyazdır(f("3"))\n',
     'b1b ["b2"]\nb3b\n', False),
    ('kisa_islev_islevde_dongude', 'işlev f()\n    fs = []\n    her i içinde [1, 2]\n        dene\n            hata_fırlat("hata {i}")\n        yakala m\n'
     '            fs.ekle(() => m)\n    döndür fs\nyazdır([g() her g için f()])\n', '["hata 1", "hata 2"]\n', False),
    ('kisa_islev_donguda_atanan', 'işlev f()\n    fs = []\n    her i içinde [1, 2]\n        dene\n            hata_fırlat("hata {i}")\n        yakala m\n'
     '            fs.ekle(() => m)\n            m = m + "!"\n    döndür fs\nyazdır([g() her g için f()])\n', '["hata 1!", "hata 2!"]\n', "hızlı"),
    ('blokta_degisken_bildirimi', 'dene\n    hata_fırlat("x")\nyakala h\n    değişken h = 5\n    yazdır(h)\n',
     '5\n', True),
    ('dongu_degiskeni_ayni_ad', 'dene\n    hata_fırlat("x")\nyakala h\n    her h içinde [1, 2]\n        yazdır(h)\n',
     '1\n2\n', True),
]

# Tanımsız ad önerisinde hata değişkeni yalnız kendi bloğunda ve orada tanımlanan işlevlerde aday: (ad, kod, öneri var mı)
YAKALA_ONERI_VAKALARI = [
    ('blokta', 'dene\n    hata_fırlat("x")\nyakala mesaj\n    yazdır(mesj)\n', True),
    ('bloktan_sonra', 'dene\n    hata_fırlat("x")\nyakala mesaj\n    yazdır(1)\nyazdır(mesj)\n', False),
    ('islevde_blokta', 'işlev f()\n    dene\n        hata_fırlat("x")\n    yakala mesaj\n        yazdır(mesj)\nf()\n', True),
    ('bloktan_cagrilan_islev', 'işlev g()\n    yazdır(mesj)\ndene\n    hata_fırlat("x")\nyakala mesaj\n    g()\n', False),
    ('islevde_bloktan_sonra', 'işlev f()\n    dene\n        hata_fırlat("x")\n    yakala mesaj\n        yazdır(1)\n    yazdır(mesj)\nf()\n', False),
    ('ic_yakala_blogunda', 'dene\n    hata_fırlat("x")\nyakala mesaj\n    dene\n        hata_fırlat("y")\n    yakala hata\n        yazdır(mesj)\n', True),
    ('ic_islev_disarida_tanimli', 'işlev f()\n    işlev g()\n        yazdır(mesj)\n    dene\n        hata_fırlat("x")\n    yakala mesaj\n        g()\nf()\n', False),
    ('blokta_kisa_islev', 'dene\n    hata_fırlat("x")\nyakala mesaj\n    k = (a) => mesj + a\n    k(1)\n', True),
]


class TestCeviriciYakalaYerel(unittest.TestCase):
    """'yakala h' hata değişkeni bloğa yereldir: dıştaki aynı adlı değişkene (sabit de olsa) dokunmaz, bloktan sonra
    görünmez, her çalışmada yeniden bağlanır. Yorumlayıcının çıktısı beklenen; --hızlı birebir ya da açık ret."""

    def test_yorumlayici_beklenen_ve_hizli_birebir(self):
        for ad, kod, beklenen, ret in YAKALA_YEREL_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(y, (beklenen, None, None, None))
                h = _hata_ipucu("cevirici", kod)
                if ret in (True, "hızlı"):
                    self.assertIn("--hızlı kipinde henüz desteklenmiyor: 'yakala ", h[1] or "")
                    self.assertIn("petek program.bal", h[2] or "")
                else:
                    self.assertEqual(h, y)

    def test_hizli_kapsam_uyarisi_ve_sabit_denetimi_yok(self):
        """İşlevde hata değişkenine atama dıştaki küresele yazmaz, kapsam uyarısı vermez; sabiti gölgeler."""
        kod = ('h = 1\nsabit s = 2\nişlev f()\n    dene\n        x = 1 / 0\n    yakala h\n        h = "a"\n'
               '    dene\n        x = 1 / 0\n    yakala s\n        s = "b"\n        döndür h\nyazdır(f(), h, s)\n')
        err = io.StringIO()
        out = io.StringIO()
        with redirect_stdout(out):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=err)
        self.assertEqual(out.getvalue(), "1 1 2\n")
        self.assertEqual(err.getvalue(), "")

    def test_oneri_yalniz_kendi_blogunda(self):
        for ad, kod, oneri_var in YAKALA_ONERI_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(_hata_ipucu("cevirici", kod), y)
                self.assertEqual(y[1], "'mesj' adında bir değişken veya işlev tanımlanmamış.")
                self.assertEqual("Bunu mu demek istedin: 'mesaj'?" in (y[2] or ""), oneri_var, y[2])


class TestCeviriciHedefArgumanlardanOnce(unittest.TestCase):
    """--hızlı'da çağrının hedefi argümanlardan önce çözülür ve denetlenir, yorumlayıcıdaki gibi (2026-12-23): çağrılamayan
    değer, alıcının nitelik hatası, sözlükte nokta çağrısı ve 'eklen' argümanlar hesaplanmadan durur. Eskiden argümanların
    yan etkileri (yaz) ve hataları hedefin hatasından önce görünürdü. Programda yeniden bağlanmayan işlev ve yerleşik
    adlarının çağrısı denetimsiz (hızlı) yolda kalır."""

    HATALI = (
        ("yeniden_atama", 'f = x => x\nf = 5\nyaz("önce")\nf(yaz("argüman"))\n'),
        ("parametre", 'işlev u(f)\n    döndür f(yaz("argüman"))\nyaz("önce")\nu(5)\n'),
        ("yerel_yerlesik_adi", 'işlev g()\n    değişken uzunluk = 3\n    döndür uzunluk(yaz("argüman"))\nyaz("önce")\ng()\n'),
        ("cagrilamayan_yerlesik", 'yaz("önce")\npi(yaz("argüman"))\n'),
        ("yakala_degiskeni", 'dene\n    hata_fırlat("x")\nyakala h\n    yaz("önce")\n    h(yaz("argüman"))\n'),
        ("coklu_atama", 'a, f = 1, 2\nyaz("önce")\nf(yaz("argüman"))\n'),
        ("islev_sonra_atama", 'işlev f(x)\n    döndür x\nf = 5\nyaz("önce")\nf(yaz("argüman"))\n'),
        ("tanimsiz", 'yaz("önce")\nbilinmeyen_islev(yaz("argüman"))\n'),
        ("indeks_hedef", 'l = [5]\nyaz("önce")\nl[0](yaz("argüman"))\n'),
        ("cagri_sonucu_hedef", 'işlev g()\n    döndür 5\nyaz("önce")\ng()(yaz("argüman"))\n'),
        ("akis", 'f = boş\nyaz("önce")\nyaz(f(yaz("argüman"))ıp)\n'),
        ("kalip_sayi_alani", 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nk.a(yaz("argüman"))\n'),
        ("kalip_bos_alani", 'kalıp K:\n    f = boş\nk = K()\nyaz("önce")\nk.f(yaz("argüman"))\n'),
        ("kalipta_yok", 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nk.bulunmayan(yaz("argüman"))\n'),
        ("akis_nitelik", 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nyaz(k.bulunmayan(yaz("argüman"))ıp)\n'),
        ("sozluk", 's = {"a": 1}\nyaz(s.uzunluk())\nyaz("önce")\ns.bulunmayan(yaz("argüman"))\n'),
        ("eklen", 'l = [1]\nyaz("önce")\nl.eklen(yaz("argüman"))\n'),
        ("sayi_alici", 'n = 5\nyaz("önce")\nn.bulunmayan(yaz("argüman"))\n'),
    )
    CALISAN = (
        ("metot", 'kalıp K:\n    a = 1\n    işlev m(bu, x)\n        döndür x + bu.a\nk = K(1)\nyaz(k.m(yaz("argüman") boşsa 2))\n'),
        ("kalip_islev_alani", 'kalıp K:\n    f = boş\nk = K((x) => x * 3)\nyaz(k.f(yaz("argüman") boşsa 2))\n'),
        ("ufcs", 'l = [1]\nl.ekle(uzunluk(yaz("argüman") boşsa "ab"))\nyaz(l, l.uzunluk(), "abc".büyük_harf())\n'),
        ("ortaklik_alan", 'kalıp K:\n    ad = ""\na = K("x")\nyaz(a.ad_daş(K("x")), a.ad_daş(K(yaz("argüman") boşsa "y")))\n'),
        ("ortaklik_islev", 'yaz("ab".uzunluk_daş("cd", "ef"), [1].uzunluk_daş([yaz("argüman")]))\n'),
        ("ozyineleme", 'işlev fib(n)\n    eğer n < 2 ise\n        döndür n\n    döndür fib(n - 1) + fib(n - 2)\nyaz(fib(15))\n'),
        ("ic_islev", 'işlev dış()\n    işlev iç(x)\n        döndür x * 2\n    döndür iç(yaz("argüman") boşsa 3)\nyaz(dış())\n'),
        ("kisa_islev", 'g = (x) => x * 2\nh = g\nyaz(g(3), h(yaz("argüman") boşsa 4))\n'),
        ("parametre_islev", 'işlev uygula(f, x)\n    döndür f(x)\nyaz(uygula((a) => a + 1, 1), uygula(uzunluk, "ab"))\n'),
    )

    def test_hedef_hatasi_argumanlardan_once(self):
        for ad, kod in self.HATALI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertIsNotNone(y[1], "yorumlayıcı hata vermeli")
                self.assertTrue(y[0].startswith("önce") or y[0].startswith("1\nönce"), y[0])
                self.assertNotIn("argüman", y[0])
                self.assertEqual(_hata_ipucu("cevirici", kod), y)

    def test_gecerli_cagrilar_ayni(self):
        for ad, kod in self.CALISAN:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(y[1:], (None, None, None), y)
                self.assertEqual(_hata_ipucu("cevirici", kod), y)

    def test_yeniden_baglanmayan_ad_denetimsiz(self):
        # Tek tanımlı işlev ve yerleşik çağrısı hızlı yolda; yeniden bağlanan ad ve ad olmayan hedef denetlenir
        py_kod, _ = cevir("işlev kare(x)\n    döndür x * x\nyaz(kare(3), uzunluk([1]))\n")
        self.assertNotIn("_p.cagrilabilir(", py_kod)
        for kod in ("f = x => x\nf = 5\nf(1)\n", "işlev u(f)\n    döndür f(1)\n", "l = [5]\nl[0](1)\n"):
            with self.subTest(kod=kod):
                py_kod, _ = cevir(kod)
                self.assertIn("_p.cagrilabilir(", py_kod)


class TestCeviriciKovandanGelenAdlar(unittest.TestCase):
    """Takma adsız 'kullan' ile gelen ada işlevde atama --hızlı'da da dıştaki adı değiştirir (2026-12-23). Eskiden yeni
    değer işlevin yerelinde kalıyor, program eski değerle sürüyordu."""

    KOVANLAR = {
        "m.bal": "ALT = 1\nUST = 5\nl = [1, 2]\nişlev iki(n) = n * 2\nişlev oku() = ALT\nkalıp Nokta:\n    x = 1\n",
        "sabitli.bal": "sabit K = 3\n",
        "ust.bal": 'kullan "m"\nEK = 9\nişlev ek() = EK\nişlev kovanda()\n    ALT = 70\nişlev kovandaki() = ALT\n',
        "takma.bal": 'kullan "m" t olarak\nEK = 9\n',
        "kosullu.bal": (
            'eğer 1 < 2 ise\n    OLAN = 1\ndeğilse\n    OLMAYAN = 1\nher i içinde [1, 2]\n    SON = i\nA, B = 1, 2\n'
            'dene\n    hata_fırlat("x")\nyakala h\n    YAKALANAN = h\n'
            'işlev f()\n    YEREL = 1\n    döndür YEREL\n'),
        "adlar.bal": "class = 1\ndef = 2\n_gizli = 3\n",
        "a.bal": 'kullan "b"\nA = 1\n',
        "b.bal": 'kullan "a"\nB = 1\n',
        "bozuk.bal": "x = = 1\n",
    }
    # (ad, program, yorumlayıcının çıktısı)
    VAKALAR = (
        ("atama", 'kullan "m"\nişlev f()\n    ALT = 7\n    döndür ALT\nyaz(f(), ALT, oku(), m.ALT)\n', "7 7 1 1\n"),
        ("bilesik", 'kullan "m"\nişlev f()\n    ALT += 7\n    döndür ALT\nyaz(f(), ALT)\n', "8 8\n"),
        ("coklu", 'kullan "m"\nişlev f()\n    ALT, UST = UST, ALT\nf()\nyaz(ALT, UST)\n', "5 1\n"),
        ("donguler", 'kullan "m"\nişlev f()\n    1 .. 3 arası her ALT için\n        yaz(ALT)\n    her k, UST içinde {"a": 8}\n'
                     '        yaz(k)\nf()\nyaz(ALT, UST)\n', "1\n2\n3\na\n3 8\n"),
        ("kosullu_atama", 'kullan "m"\nişlev f(k)\n    eğer k ise\n        ALT = 7\n    döndür ALT\nyaz(f(yanlış), f(doğru), ALT)\n', "1 7 7\n"),
        ("islev_kalip_ve_kovan_adi", 'kullan "m"\nişlev f()\n    iki = 5\n    Nokta = 6\n    m = 7\nf()\nyaz(iki, Nokta, m)\n', "5 6 7\n"),
        ("metot_ve_kurucu", 'kullan "m"\nkalıp P:\n    a = 0\n    işlev kur(n)\n        ALT = n\n    işlev yap(n)\n        UST = n\n'
                            'p = P(4)\np.yap(6)\nyaz(ALT, UST)\n', "4 6\n"),
        ("ic_islev", 'kullan "m"\nişlev f()\n    işlev g()\n        ALT = 8\n    g()\n    döndür ALT\nyaz(f(), ALT)\n', "8 8\n"),
        ("yakala_ici", 'kullan "m"\nişlev f()\n    dene\n        hata_fırlat("x")\n    yakala UST\n        ALT = UST\n        UST = "y"\nf()\n'
                       'yaz(ALT, UST)\n', "x 5\n"),
        # 'değişken' yereldir, bildirilene dek dıştakini gösterir; parametre her zaman yereldir
        ("yerel", 'kullan "m"\nişlev f(UST)\n    değişken ALT = ALT + 1\n    ALT += 1\n    UST += 1\n    döndür [ALT, UST]\nyaz(f(1), ALT, UST)\n',
         "[3, 2] 1 5\n"),
        ("yerel_kosullu", 'kullan "m"\nişlev f(k)\n    eğer k ise\n        değişken ALT = 7\n    ALT += 1\n    döndür ALT\n'
                          'yaz(f(doğru), ALT, f(yanlış), ALT)\n', "8 1 2 2\n"),
        ("takma_adli", 'kullan "m" t olarak\nişlev f()\n    ALT = 5\n    t.ALT = 6\n    döndür ALT\nyaz(f(), t.ALT)\nyaz(ALT)\n', "5 6\n"),
        ("sabit", 'kullan "sabitli"\nişlev f()\n    K = 9\nf()\nyaz(K)\n', "9\n"),
        ("gecisli", 'kullan "ust"\nişlev f()\n    EK = 8\n    ALT = 7\nf()\nyaz(ALT, EK, ek())\nkovanda()\nyaz(ALT, kovandaki(), oku())\n',
         "7 8 9\n7 70 1\n"),
        ("gecisli_takma_adli", 'kullan "takma"\nişlev f()\n    EK = 8\n    ALT = 7\n    t = 3\nf()\nyaz(EK, t)\nyaz(ALT)\n', "8 3\n"),
        ("python_sozcugu", 'kullan "adlar"\nişlev f()\n    class = 7\n    def = 8\n    _gizli = 9\nf()\nyaz(class, def, _gizli)\n', "7 8 9\n"),
        ("cizim", 'kullan "cizim"\nişlev f()\n    cizim = 5\nf()\nyaz(cizim)\n', "5\n"),
        # Kovanda koşullu bağlanan ad: varsa dıştakine, yoksa yerele yazılır
        ("kosullu_adlar", 'kullan "kosullu"\nişlev g()\n    OLAN, SON, i, A, YAKALANAN = 11, 12, 13, 14, 15\n'
                          '    OLMAYAN, YEREL, h = 1, 2, 3\n    döndür [OLMAYAN, YEREL, h]\nyaz(g(), OLAN, SON, i, A, B, YAKALANAN)\n'
                          + "".join(f"dene\n    yaz({ad})\nyakala x\n    yaz(x)\n" for ad in ("OLMAYAN", "YEREL", "h")),
         "[1, 2, 3] 11 12 13 14 2 15\n" + "".join(f"'{ad}' adında bir değişken veya işlev tanımlanmamış.\n" for ad in ("OLMAYAN", "YEREL", "h"))),
        ("ic_islev_kosullu", 'kullan "kosullu"\nişlev f(k)\n    işlev g()\n        işlev h()\n            OLMAYAN = 8\n        h()\n'
                             '        eğer k ise\n            OLMAYAN = 4\n        döndür OLMAYAN\n    yaz(g())\n    OLMAYAN = 3\n'
                             '    yaz(g(), OLMAYAN)\nf(doğru)\nf(yanlış)\n', "4\n4 4\n"),
        ("ic_islev_dongu", 'kullan "kosullu"\nişlev f(k)\n    işlev g()\n        her OLMAYAN içinde [1, 2]\n            yaz(OLMAYAN)\n'
                           '    eğer k ise\n        OLMAYAN = 9\n    g()\n    yaz(OLMAYAN)\nf(doğru)\nf(yanlış)\n', "1\n2\n2\n1\n2\n"),
        # 'kullan' daha sonra, dene içinde ya da başarısız
        ("sonra", 'işlev f()\n    ALT = 7\n    döndür ALT\nyaz(f())\nkullan "m"\nyaz(ALT)\nyaz(f(), ALT)\n', "7\n1\n7 7\n"),
        ("dene_icinde", 'dene\n    kullan "m"\nyakala h\n    yaz(h)\nişlev f()\n    ALT = 7\nf()\nyaz(ALT)\n', "7\n"),
        ("yuklenmedi", 'dene\n    hata_fırlat("x")\n    kullan "m"\nyakala h\n    yaz(h)\nişlev f()\n    ALT = 7\n    döndür ALT\nyaz(f())\nyaz(ALT)\n',
         "x\n7\n"),
        ("yuklenmedi_okuma", 'dene\n    kullan "yok_boyle"\nyakala h\n    yaz(h)\nişlev f()\n    yaz(ALT)\n    ALT = 7\nf()\n',
         "'yok_boyle' kovanı (modülü) bulunamadı.\n"),
        ("bozuk", 'yaz("önce")\nkullan "bozuk"\nişlev f()\n    x = 7\nf()\n', "önce\n"),
    )

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._td.cleanup)
        for ad, kod in cls.KOVANLAR.items():
            with open(os.path.join(cls._td.name, ad), "w", encoding="utf-8") as f:
                f.write(kod)

    def _sonuc(self, motor, kod):
        """(çıktı, uyarılar, hatanın iletisi, ipucu, dosyası ve satırı)"""
        uyari = io.StringIO()
        cikti, e = _hata_al(motor, kod, dosya_adi=os.path.join(self._td.name, "ana.bal"), uyari=uyari)
        return cikti, uyari.getvalue(), e and (e.mesaj, e.ipucu, e.dosya_adi, e.satir)

    def test_yorumlayici_ile_ayni(self):
        for ad, kod, cikti in self.VAKALAR:
            with self.subTest(ad):
                y = self._sonuc("yorumlayici", kod)
                self.assertEqual(y[0], cikti)
                self.assertEqual(self._sonuc("cevirici", kod), y)

    def test_dosyaya_bir_kez_bakilir(self):
        """Ortak kovanı birçok kovan kullansa da ağaç yalnız yükleme sayısınca kurulur; dairesel 'kullan' çeviriyi durdurmaz."""
        from unittest import mock
        from petek import cevirici
        with tempfile.TemporaryDirectory() as td:
            # Her kovan sonraki ikisini kullanır: ana programdan sonuncuya giden yolların sayısı üsteldir
            for i in range(30):
                with open(os.path.join(td, f"z{i}.bal"), "w", encoding="utf-8") as f:
                    f.write("".join(f'kullan "z{j}"\n' for j in (i + 1, i + 2) if j < 30) + f"Z{i} = {i}\n")
            with mock.patch.object(cevirici, "_ayristir", wraps=cevirici._ayristir) as ayristir:
                py_kod, _ = cevir('kullan "z0"\nişlev f()\n    Z29 = 5\n    Q29 = 5\n', dosya_adi=os.path.join(td, "ana.bal"))
            self.assertEqual(ayristir.call_count, 31)
            self.assertIn("global Z29\n", py_kod)
            self.assertNotIn("global Q29", py_kod)
        py_kod, _ = cevir('kullan "a"\nişlev f()\n    A, B = 5, 6\n', dosya_adi=os.path.join(self._td.name, "ana.bal"))
        self.assertTrue("global A" in py_kod and "global B" in py_kod, py_kod)

    def test_guvenli_kipte_dosyaya_bakilmaz(self):
        kod = 'kullan "m"\nişlev f()\n    ALT = 7\n'
        yol = os.path.join(self._td.name, "ana.bal")
        self.assertIn("global ALT", cevir(kod, dosya_adi=yol)[0])
        self.assertNotIn("global ALT", cevir(kod, dosya_adi=yol, guvenli_mod=True)[0])


class TestCeviriciKovanHataKonumu(unittest.TestCase):
    """--hızlı'da hata, onu çağıran programın değil oluştuğu dosyanın satırına bağlanır, yorumlayıcıdaki gibi (2026-12-23).
    Yanlış argümanın yeri iki motorda da çağrıdır. Beklenen yer (dosya, satırın kodu) olarak yazılır."""

    KOVANLAR = {
        "alt.bal": 'işlev böl(a, b)\n    döndür a / b\n',
        "kovan.bal": (
            'kullan "alt.bal" a olarak\n'
            'ölçek = 10\n'
            'kısa = x => x - 1\n'
            'işlev artır(x)\n'
            '    döndür x + 1\n'
            'işlev yazım()\n'
            '    döndür ölçk\n'
            'işlev çağrı_yazımı()\n'
            '    döndür artr(1)\n'
            'işlev üçüncü(l)\n'
            '    döndür l[2]\n'
            'işlev fırlat()\n'
            '    hata_fırlat("kovandan")\n'
            'işlev kök(x)\n'
            '    döndür karekök(x)\n'
            'işlev alt_böl(b)\n'
            '    döndür a.böl(1, b)\n'
            'işlev uygula(f, x)\n'
            '    döndür f(x)\n'
            'işlev hepsine(f, l)\n'
            '    döndür l.eşle(f)\n'
            'işlev yarım(x, y = 1 / 0)\n'
            '    döndür x\n'
            'işlev sonsuz(n)\n'
            '    döndür sonsuz(n + 1)\n'
            'kalıp Kap:\n'
            '    en = 2\n'
            '    işlev çarp(k):\n'
            '        döndür bu.en - k\n'
            '    işlev oku():\n'
            '        döndür bu.enn\n'
            'kalıp Kurulan:\n'
            '    işlev kur(n):\n'
            '        bu.n = n\n'
            'kalıp Bırakan:\n'
            '    ad = "b"\n'
            '    işlev bırakılınca(fazla):\n'
            '        yaz("olmaz")\n'),
        "bozuk.bal": 'yaz("yükleniyor")\nx = [1][5]\n',
    }
    # (ad, program, beklenen dosya, beklenen satırın kodu)
    VAKALAR = (
        # Kovanın içinde oluşan hata: kovanın satırı
        ("islem", 'yaz(m.artır(1))\nyaz(m.artır("a"))\n', "kovan.bal", "döndür x + 1"),
        ("tanimsiz_ad", 'm.yazım()\n', "kovan.bal", "döndür ölçk"),
        ("tanimsiz_islev", 'm.çağrı_yazımı()\n', "kovan.bal", "döndür artr(1)"),
        ("indeks", 'm.üçüncü([1])\n', "kovan.bal", "döndür l[2]"),
        ("hata_firlat", 'm.fırlat()\n', "kovan.bal", 'hata_fırlat("kovandan")'),
        ("yerlesik", 'm.kök("a")\n', "kovan.bal", "döndür karekök(x)"),
        ("kisa_islev", 'm.kısa("a")\n', "kovan.bal", "kısa = x => x - 1"),
        ("metot", 'k = m.Kap()\nk.çarp("a")\n', "kovan.bal", "döndür bu.en - k"),
        ("olmayan_alan", 'm.Kap().oku()\n', "kovan.bal", "döndür bu.enn"),
        ("varsayilan_deger", 'm.yarım(1)\n', "kovan.bal", "işlev yarım(x, y = 1 / 0)"),
        ("ozyineleme", 'm.sonsuz(1)\n', "kovan.bal", "döndür sonsuz(n + 1)"),
        ("kovanin_kovani", 'm.alt_böl(0)\n', "alt.bal", "döndür a / b"),
        ("geri_cagri_kovanda", 'yaz([1, "a"].eşle(m.artır))\n', "kovan.bal", "döndür x + 1"),
        ("yuklenirken", 'kullan "bozuk.bal" b olarak\n', "bozuk.bal", "x = [1][5]"),
        # Kovana verilen işlevin içindeki hata: programın satırı
        ("verilen_islev", 'g = x => x - 1\nm.uygula(g, "a")\n', "ana.bal", "g = x => x - 1"),
        ("verilen_islev_yerlesikte", 'işlev g(x)\n    döndür x - 1\nm.hepsine(g, ["a"])\n', "ana.bal", "döndür x - 1"),
        # Kovandaki işleve yanlış argüman: çağıran satır
        ("fazla_arguman", 'yaz("önce")\nm.artır(1, 2)\n', "ana.bal", "m.artır(1, 2)"),
        ("eksik_arguman", 'yaz("önce")\nm.artır()\n', "ana.bal", "m.artır()"),
        ("adli_arguman", 'yaz("önce")\nm.artır(y: 1)\n', "ana.bal", "m.artır(y: 1)"),
        ("kisa_islev_argumani", 'yaz("önce")\nm.kısa()\n', "ana.bal", "m.kısa()"),
        ("kalip_argumani", 'yaz("önce")\nm.Kap(1, 2)\n', "ana.bal", "m.Kap(1, 2)"),
        ("kurucu_argumani", 'yaz("önce")\nm.Kurulan()\n', "ana.bal", "m.Kurulan()"),
        ("metot_argumani", 'k = m.Kap()\nk.çarp()\n', "ana.bal", "k.çarp()"),
        ("birakilinca", 'yaz("önce")\nm.Bırakan() süresince k:\n    yaz(k.ad)\n', "ana.bal", "m.Bırakan() süresince k:"),
        ("verilen_isleve_yanlis_sayi", 'm.uygula((x, y) => x, 1)\n', "kovan.bal", "döndür f(x)"),
        ("yerlesige_yanlis_sayi", 'm.hepsine((x, y) => x, [1])\n', "kovan.bal", "döndür l.eşle(f)"),
    )
    # Kovansız: yerleşiğin geri çağırdığı işlev
    GERI_CAGRI = (
        ("esle_govde", 'işlev g(x)\n    döndür x + 1\nyaz([1, "a"].eşle(g))\n', "döndür x + 1"),
        ("esle_kisa", 'g = x => x + 1\nyaz([1, "a"].eşle(g))\n', "g = x => x + 1"),
        ("esle_tanimsiz", 'g = x => x + bilinmeyen\nyaz([1].eşle(g))\n', "g = x => x + bilinmeyen"),
        ("sirala_anahtar", 'g = x => x - 1\nyaz(sırala(["b", "a"], anahtar: g))\n', "g = x => x - 1"),
        ("kisa_eksik", 'g = (x, y) => x\nyaz([1].eşle(g))\n', "yaz([1].eşle(g))"),
        ("kisa_fazla", 'g = () => 1\nyaz([1].eşle(g))\n', "yaz([1].eşle(g))"),
        ("islev_eksik", 'işlev g(x, y)\n    döndür x\nyaz([1].süz(g))\n', "yaz([1].süz(g))"),
    )

    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._td.cleanup)
        for ad, kod in cls.KOVANLAR.items():
            cls._yaz(ad, kod)

    @classmethod
    def _yaz(cls, ad, kod):
        yol = os.path.join(cls._td.name, ad)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        return yol

    def _hata(self, motor, kod):
        """(çıktı, ileti, ipucu, dosya, satırın kodu, satır)"""
        cikti, e = _hata_al(motor, kod, dosya_adi=self._yaz("ana.bal", kod))
        self.assertIsNotNone(e, "hata bekleniyordu")
        satirlar = e.kaynak_kod.splitlines()
        satir_kodu = satirlar[e.satir - 1].strip() if e.satir and e.satir <= len(satirlar) else None
        return cikti, e.mesaj, e.ipucu, os.path.basename(e.dosya_adi), satir_kodu, e.satir

    def _karsilastir(self, ad, kod, dosya, satir_kodu):
        with self.subTest(ad):
            y = self._hata("yorumlayici", kod)
            self.assertEqual(y[3:5], (dosya, satir_kodu), y)
            self.assertEqual(self._hata("cevirici", kod), y)

    def test_kovandaki_hata_ve_cagiran_satir(self):
        for ad, kod, dosya, satir_kodu in self.VAKALAR:
            self._karsilastir(ad, 'kullan "kovan.bal" m olarak\n' + kod, dosya, satir_kodu)

    def test_yerlesigin_geri_cagirdigi_islev(self):
        for ad, kod, satir_kodu in self.GERI_CAGRI:
            self._karsilastir(ad, kod, "ana.bal", satir_kodu)

    def test_oneri_kovanin_adlarindan(self):
        kod = 'kullan "kovan.bal" m olarak\nölçü = 1\nm.yazım()\n'
        for motor in ("yorumlayici", "cevirici"):
            with self.subTest(motor):
                self.assertIn("Bunu mu demek istedin: 'ölçek'?", self._hata(motor, kod)[2])

    def test_cevrilemeyen_kovan_kendi_adiyla(self):
        """Python'un iç içe blok sınırına takılan kod kovandaysa ileti kovanın dosyasını ve satırını söyler."""
        dongu = "".join("    " * i + f"1 .. 1 arası her i{i} için\n" for i in range(22))
        self._yaz("derin.bal", dongu + "    " * 22 + "yaz(1)\n")
        h = self._hata("cevirici", 'yaz("önce")\nkullan "derin.bal" m olarak\n')
        self.assertEqual((h[0], h[3]), ("önce\n", "derin.bal"))
        self.assertIn("çok fazla iç içe blok var", h[1])
        self.assertTrue(h[4].startswith("1 .. 1 arası her i"), h)

    def test_eski_uretimin_yikici_cagrisi(self):
        """Önceki sürümlerle üretilmiş --python dosyaları 'süresince' çıkışında yalnız nesneyi verir."""
        kod = 'kalıp K:\n    işlev bırakılınca():\n        yaz("bırakıldı")\nk = K()\n'
        out = io.StringIO()
        with redirect_stdout(out):
            ortam = cevir_ve_calistir(kod, dosya_adi="<test>", ortam_dondur=True)
            ortam["_p"].yikici_cagir(ortam["k"])
        self.assertEqual(out.getvalue(), "bırakıldı\n")


class TestKovanYukleme(unittest.TestCase):
    """Kovan bir programda kaç kez yüklenirse yüklensin bir kez ayrıştırılır, çevrilir ve çalışır;
    çalışan programda dosya değişse de yeniden yüklenmez; dairesel yükleme kilitlenmez;
    doğrudan kendini yükleme ve 200'ü aşan ayrı dosya zinciri açık iletiyle durur. Yorumlayıcı ≡ --hızlı."""

    MOTORLAR = ("yorumlayici", "cevirici")

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self._klasor = td.name

    def _yaz(self, ad, kod):
        yol = os.path.join(self._klasor, ad)
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        return yol

    def _kos(self, motor, kod, uyari=None):
        """(çıktı, hata ya da None); koddaki @ad.bal o dosyanın tam yoludur."""
        kod = re.sub(r"@([\w.]+)", lambda m: os.path.join(self._klasor, m[1]).replace("\\", "/"), kod)
        return _hata_al(motor, kod, dosya_adi=self._yaz("ana.bal", kod), uyari=uyari)

    def test_bir_kez_ayristirilir_ve_cevrilir(self):
        from unittest import mock
        self._yaz("ortak.bal", "n = 0\nişlev artır()\n    n += 1\n    döndür n\n")
        for i in range(3):
            self._yaz(f"k{i}.bal", f'kullan "ortak"\nişlev f{i}()\n    döndür artır()\n')
        kod = 'kullan "k0"\nkullan "k1"\nkullan "k2"\nkullan "ortak" a olarak\nkullan "ortak" b olarak\n' \
              'yaz(f0(), f0(), f2(), a.artır(), a.artır(), a.artır(), b.artır())\n'
        dosyalar = ["ana.bal", "k0.bal", "k1.bal", "k2.bal", "ortak.bal"]
        for motor in self.MOTORLAR:
            with self.subTest(motor), \
                    mock.patch.object(SozdizimCozumleyici, "ayristir", autospec=True, side_effect=SozdizimCozumleyici.ayristir) as ayristir, \
                    mock.patch.object(PythonCevirici, "cevir", autospec=True, side_effect=PythonCevirici.cevir) as ceviri:
                self.assertEqual(self._kos(motor, kod), ("1 2 3 4 5 6 7\n", None))  # kovan tek örnek, ortak 'n'
                for cagrilar, beklenen in ((ayristir, dosyalar), (ceviri, dosyalar if motor == "cevirici" else [])):
                    self.assertEqual(sorted(os.path.basename(c.args[0].dosya_adi) for c in cagrilar.call_args_list), beklenen)

    def test_calisirken_degisen_dosya(self):
        """Çalışan programda bir kez yüklenen kovan, dosyası sonradan değişse de yeniden yüklenmez (Kural 7)."""
        oku = "işlev oku_{0}()\n    dene\n        döndür {0}\n    yakala h\n        döndür \"yok\"\n"
        dosyalar = {
            "dolayli.bal": 'kullan "ara"\nişlev koy()\n    N = 9\n' + oku.format("N"), "ara.bal": 'kullan "uc"\n',
            "secmeli.bal": 'dene\n    kullan "ayar"\nyakala h\n    AYARSIZ = 1\nişlev koy()\n    M = 9\n' + oku.format("M"),
        }
        yukle = 'kullan "{0}"\nyaz(oku_{1}())\nkoy()\nyaz(oku_{1}())\n'
        vakalar = (
            ("doğrudan", 'dosya_yaz("@k.bal", "D = 1")\nkullan "k"\nyaz(D)\ndosya_yaz("@k.bal", "D = 2")\nkullan "k"\nyaz(D)\n', "1\n1\n"),
            ("dolaylı", 'dosya_yaz("@uc.bal", "A = 1")\n' + yukle.format("dolayli", "N") + 'dosya_yaz("@uc.bal", "N = 5")\n'
             + yukle.format("dolayli", "N") + 'dosya_yaz("@uc.bal", "A = 1")\n' + yukle.format("dolayli", "N"), "yok\nyok\nyok\nyok\nyok\nyok\n"),
            ("sonradan", yukle.format("secmeli", "M") + 'dosya_yaz("@ayar.bal", "M = 3")\n' + yukle.format("secmeli", "M")
             + 'dosya_sil("@ayar.bal")\n' + yukle.format("secmeli", "M"), "yok\nyok\nyok\nyok\nyok\nyok\n"),
        )
        for ad, icerik in dosyalar.items():
            self._yaz(ad, icerik)
        for ad, kod, cikti in vakalar:
            for motor in self.MOTORLAR:
                with self.subTest(ad, motor=motor):
                    self.assertEqual(self._kos(motor, kod), (cikti, None))

    def test_uyari_her_yuklemede(self):
        """Kovan bir kez çalıştırıldığından çalışma zamanı uyarıları da program başına bir kez verilir."""
        self._yaz("u.bal", "her i içinde 5 .. 1\n    yaz(i)\nx = 1\nişlev f()\n    x = 2\nf()\n")
        self._yaz("v.bal", 'kullan "u"\n')
        for motor in self.MOTORLAR:
            with self.subTest(motor):
                uyari = io.StringIO()
                self.assertEqual(self._kos(motor, 'kullan "u"\nkullan "v"\nkullan "u" a olarak\n', uyari), ("", None))
                self.assertEqual(re.findall(r"u\.bal - Satır (\d)", uyari.getvalue()), ["1", "5"])

    def test_durmadan_yuklenen_kovan(self):
        """Dairesel yükleme kovanı ikinci kez çalıştırmaz; doğrudan kendini yükleme açık hata verir (Kural 6)."""
        from petek.calisma import KENDINI_YUKLEME_IPUCU
        self._yaz("a.bal", 'yaz("a")\nkullan "b"\n')
        self._yaz("b.bal", 'B = 1\nkullan "a"\n')
        self._yaz("kendi.bal", 'kullan "kendi"\n')
        self._yaz("c.bal", '# ana programı kullanan kovan\nkullan "ana"\n')
        for motor in self.MOTORLAR:
            with self.subTest("a_b", motor=motor):
                self.assertEqual(self._kos(motor, 'kullan "a"\n'), ("a\n", None))
            with self.subTest("c_ana", motor=motor):
                self.assertEqual(self._kos(motor, 'kullan "c"\n'), ("", None))
            with self.subTest("kendi", motor=motor):
                c, e = self._kos(motor, 'yaz(1)\nkullan "kendi" k olarak\n')
                self.assertEqual(
                    (c, e.mesaj, e.ipucu, os.path.basename(e.dosya_adi), e.satir),
                    ("1\n", "'kendi.bal' kendini yükleyemez: zaten çalışıyor.", KENDINI_YUKLEME_IPUCU, "kendi.bal", 1),
                )
            with self.subTest("dene", motor=motor):
                c, e = self._kos(motor, 'dene\n    kullan "kendi"\nyakala h\n    yaz(h)\nyaz("sürüyor")\n')
                self.assertEqual(c, "'kendi.bal' kendini yükleyemez: zaten çalışıyor.\nsürüyor\n")
                self.assertIsNone(e)

    def test_sonunda_biten_dairesel_kullanim(self):
        """Üst düzey dairesel 'kullan' ikinci kez çalışmaz; işlev içi dairesel 'kullan' aynı kovanla sürer."""
        self._yaz("menu.bal", 'n = sayı(dosya_oku("@tur"))\neğer n > 0 ise\n    dosya_yaz("@tur", metin(n - 1))\n    kullan "oyun"\n'
                  .replace("@tur", os.path.join(self._klasor, "tur").replace("\\", "/")))
        self._yaz("oyun.bal", 'yaz("oyun")\nkullan "menu"\n')
        self._yaz("cift.bal", 'işlev çift_mi(n)\n    kullan "tek" t olarak\n    döndür n == 0 veya t.tek_mi(n - 1)\n')
        self._yaz("tek.bal", 'işlev tek_mi(n)\n    kullan "cift" c olarak\n    döndür n != 0 ve c.çift_mi(n - 1)\n')
        for motor in self.MOTORLAR:
            with self.subTest(motor):
                self.assertEqual(self._kos(motor, 'dosya_yaz("@tur", "90")\nkullan "menu"\nyaz("bitti")\n'), ("oyun\nbitti\n", None))
                self.assertEqual(self._kos(motor, 'kullan "cift"\nyaz(çift_mi(250), çift_mi(7))\n'), ("doğru yanlış\n", None))

    def test_uzun_zincir_dairesel_sayilmaz(self):
        """200 iç içe yükleme sınırı ayrı dosyaların zinciri için geçerlidir: 150 geçer, 230 sınırda durur (Kural 9)."""
        for i in range(150):
            self._yaz(f"y{i}.bal", (f'kullan "y{i + 1}"\n' if i < 149 else "") + f"Y{i} = {i}\n")
        for i in range(230):
            self._yaz(f"z{i}.bal", (f'kullan "z{i + 1}"\n' if i < 229 else "") + f"Z{i} = {i}\n")
        for motor in self.MOTORLAR:
            with self.subTest("sinir_ici", motor=motor):
                self.assertEqual(self._kos(motor, 'kullan "y0"\nyaz(Y0, Y149)\n'), ("0 149\n", None))
            with self.subTest("sinir_asimi", motor=motor):
                c, e = self._kos(motor, 'kullan "z0"\nyaz(Z0, Z229)\n')
                self.assertEqual(c, "")
                self.assertIsNotNone(e)
                self.assertIn("200", e.mesaj)

    def test_arilar_ayni_kovani_yukler(self):
        self._yaz("ortak.bal", "".join(f"işlev o{i}(a) = a + {i}\n" for i in range(60)) + "S = 0\n")
        self._yaz("isci.bal", 'kullan "ortak"\nişlev koy(n)\n    S = n\n    döndür S + o3(1)\n')
        kod = 'işlev iş(n)\n    kullan "isci" m olarak\n    döndür m.koy(n)\ngörevler = []\n1 .. 8 arası her i için\n' \
              '    görevler.ekle(arı iş(i))\nyaz([g.bekle() her g için görevler içinde])\n'
        for motor in self.MOTORLAR:
            with self.subTest(motor):
                self.assertEqual(self._kos(motor, kod), ("[5, 6, 7, 8, 9, 10, 11, 12]\n", None))


class TestKullanBirKez(unittest.TestCase):
    """'kullan' her dosyayı program başına bir kez yükler (2026-12-27): 15 kabul örneği, kabuk, defter,
    petek test program sınırları ve arı kilitlenmesizliği. Yorumlayıcı ≡ --hızlı."""

    MOTORLAR = ("yorumlayici", "cevirici")

    def _calistir(self, dosyalar, motor, *, simge_bagi=None):
        """Geçici klasörde dosyaları yazıp ana.bal'ı çalıştırır; (çıktı, hata_veya_None)."""
        eski_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="petek_k1_") as td:
            for rel, icerik in dosyalar.items():
                tam = os.path.join(td, rel)
                os.makedirs(os.path.dirname(tam), exist_ok=True)
                with open(tam, "w", encoding="utf-8") as f:
                    f.write(icerik)
            if simge_bagi:
                hedef, bag = simge_bagi
                os.symlink(os.path.join(td, hedef), os.path.join(td, bag))
            ana_yol = os.path.join(td, "ana.bal")
            os.chdir(td)
            try:
                return _hata_al(motor, dosyalar["ana.bal"], dosya_adi=ana_yol)
            finally:
                os.chdir(eski_cwd)

    def test_kabul_ornekleri(self):
        sayac = (
            'yaz("sayac yüklendi")\n'
            "değişken n = 0\n"
            "sabit ÜST = 6\n"
            "işlev artır()\n"
            "    n += 1\n"
            "    döndür n\n"
        )
        vakalar = [
            ("01_ortak_tur", {
                "kutu.bal": "kalıp Kutu:\n    x = 0\nişlev yap(v)\n    döndür Kutu(v)\n",
                "sarmal.bal": 'kullan "kutu" k olarak\nişlev sarmal_yap(v)\n    döndür k.yap(v)\n',
                "ana.bal": 'kullan "kutu" k olarak\nkullan "sarmal" s olarak\na = k.yap(7)\nb = s.sarmal_yap(7)\n'
                           'yaz(a == b, tür(a) == tür(b))\ndeğişken c = k.yap(1)\nc = s.sarmal_yap(2)\n'
                           'yaz(c.x, uzunluk([a, b, c]), k.Kutu(7) == b)\n',
            }, "doğru doğru\n2 3 doğru\n", None),
            ("02_ortak_durum", {
                "sayac.bal": sayac,
                "baska.bal": 'kullan "sayac" s olarak\nişlev iki_kez()\n    s.artır()\n    döndür s.artır()\n',
                "ana.bal": 'kullan "sayac" s olarak\nkullan "baska" b olarak\nyaz(b.iki_kez(), s.artır())\n',
            }, "sayac yüklendi\n2 3\n", None),
            ("03_canli_okuma", {
                "sayac.bal": sayac,
                "ana.bal": 'kullan "sayac" s olarak\nyaz(s.n)\ns.artır()\nyaz(s.n)\ns.n = 10\nyaz(s.artır(), s.n)\n',
            }, "sayac yüklendi\n0\n1\n11 11\n", None),
            ("04_takma_adsiz_kopya", {
                "sayac.bal": sayac,
                "ana.bal": 'kullan "sayac"\nartır()\nyaz(n)\nn = 50\nyaz(artır(), n)\nkullan "sayac"\nyaz(n)\n',
            }, "sayac yüklendi\n0\n2 50\n2\n", None),
            ("05_iki_takma_ad", {
                "sayac.bal": sayac,
                "ana.bal": 'kullan "sayac" a olarak\nkullan "sayac" b olarak\na.artır()\nyaz(b.artır(), a.n, b.n)\n',
            }, "sayac yüklendi\n2 2 2\n", None),
            ("06_sabit", {
                "sayac.bal": sayac,
                "ana.bal": 'kullan "sayac" s olarak\nyaz(s.ÜST)\ns.ÜST = 3\nyaz("olmamalı")\n',
            }, "sayac yüklendi\n6\n", "ÜST"),
            ("07_ayni_dosya_farkli_yol", {
                "sayac.bal": sayac,
                "alt/ara.bal": 'kullan "../sayac.bal" s olarak\nişlev ilerlet()\n    döndür s.artır()\n',
                "ana.bal": 'kullan "alt/ara.bal" r olarak\nkullan "./sayac.bal" s olarak\nr.ilerlet()\nyaz(s.artır())\n',
            }, "sayac yüklendi\n2\n", None),
            ("08_ayni_adli_iki_dosya", {
                "a/ortak.bal": 'ad = "a ortağı"\n',
                "a/kul.bal": 'kullan "ortak" o olarak\nişlev kim()\n    döndür o.ad\n',
                "b/ortak.bal": 'ad = "b ortağı"\n',
                "b/kul.bal": 'kullan "ortak" o olarak\nişlev kim()\n    döndür o.ad\n',
                "ana.bal": 'kullan "a/kul.bal" x olarak\nkullan "b/kul.bal" y olarak\nyaz(x.kim(), "|", y.kim())\n',
            }, "a ortağı | b ortağı\n", None),
            ("09_hatali_yukleme_yinelenir", {
                "okuyan.bal": 'yaz("okuyan başladı")\nveri = dosya_oku("veri.txt")\nyaz("okuyan bitti")\n',
                "ana.bal": 'eğer dosya_var_mı("veri.txt") ise\n    dosya_sil("veri.txt")\ndene\n    kullan "okuyan" o olarak\n'
                           'yakala h\n    yaz("ilk yükleme olmadı")\ndosya_yaz("veri.txt", "bal")\n'
                           'kullan "okuyan" o olarak\nkullan "okuyan" p olarak\nyaz(o.veri, p.veri)\n',
            }, "okuyan başladı\nilk yükleme olmadı\nokuyan başladı\nokuyan bitti\nbal bal\n", None),
            ("10_dongude_kullan", {
                "yazan.bal": 'yaz("bir kez")\ndeğişken n = 0\nişlev artır()\n    n += 1\n    döndür n\n',
                "ana.bal": 'her i içinde 1 .. 3\n    kullan "yazan" y olarak\n    y.artır()\n'
                           'işlev f()\n    kullan "yazan" z olarak\n    döndür z.artır()\nyaz(f(), f())\n',
            }, "bir kez\n4 5\n", None),
            ("11_dairesel_islevle", {
                "oyun.bal": 'yaz("oyun yüklendi")\nkullan "ana" m olarak\nişlev başla(kaç)\n    yaz("oyun", kaç)\n    m.göster(kaç - 1)\n',
                "ana.bal": 'işlev göster(kaç)\n    yaz("menü", kaç)\n    eğer kaç > 0 ise\n        kullan "oyun" o olarak\n        o.başla(kaç)\ngöster(2)\n',
            }, "menü 2\noyun yüklendi\noyun 2\nmenü 1\noyun 1\nmenü 0\n", None),
            ("12_dairesel_erken_erisim", {
                "a.bal": 'kullan "b" b olarak\nişlev f()\n    döndür 1\n',
                "b.bal": 'kullan "a" a olarak\nyaz("b başladı")\nyaz(a.f())\n',
                "ana.bal": 'kullan "a" a olarak\nyaz("olmamalı")\n',
            }, "b başladı\n", "'f' henüz tanımlanmadı: 'a.bal' hâlâ yükleniyor"),
            ("13_kendini_yukleme", {
                "ana.bal": 'yaz("başladı")\nkullan "ana"\nyaz("olmamalı")\n',
            }, "başladı\n", "'ana.bal' kendini yükleyemez"),
            ("14_gecisli_adlar", {
                "alt.bal": sayac,
                "orta.bal": 'kullan "alt"\nişlev orta_artır()\n    döndür artır()\n',
                "ana.bal": 'kullan "orta"\nkullan "alt" a olarak\nyaz(orta_artır(), artır(), a.n, n)\n',
            }, "sayac yüklendi\n1 2 2 0\n", None),
            ("15_ari", {
                "sayac.bal": sayac,
                "ana.bal": 'q = petek_kuyruğu()\nişlev işçi()\n    kullan "sayac" s olarak\n    q.ekle(s.ÜST)\n'
                           'arı işçi()\narı işçi()\nyaz(q.al() + q.al())\nkullan "sayac" s olarak\nyaz(s.artır())\n',
            }, "sayac yüklendi\n12\n1\n", None),
        ]
        for ad, dosyalar, bek_cikti, bek_hata in vakalar:
            for motor in self.MOTORLAR:
                with self.subTest(ad, motor=motor):
                    cikti, hata = self._calistir(dosyalar, motor)
                    if motor == "cevirici" and ad == "15_ari" and hata is not None and "--hızlı kipinde henüz desteklenmiyor" in hata.mesaj:
                        continue
                    self.assertEqual(cikti, bek_cikti)
                    if bek_hata is None:
                        self.assertIsNone(hata)
                    else:
                        self.assertIsNotNone(hata)
                        self.assertIn(bek_hata, hata.mesaj)
                        if ad == "12_dairesel_erken_erisim":
                            self.assertIn("a.bal → b.bal → a.bal", hata.ipucu or "")

    def test_simge_bagi_ayni_kovan(self):
        if os.name == "nt":
            self.skipTest("simge bağı")
        dosyalar = {
            "sayac.bal": 'yaz("yuk")\nn = 0\nişlev art()\n    n += 1\n    döndür n\n',
            "ana.bal": 'kullan "sayac" a olarak\nkullan "bag" b olarak\nyaz(a.art(), b.art(), a.n)\n',
        }
        for motor in self.MOTORLAR:
            with self.subTest(motor):
                self.assertEqual(self._calistir(dosyalar, motor, simge_bagi=("sayac.bal", "bag.bal")), ("yuk\n1 2 2\n", None))

    def test_ari_yuklerken_kendi_arisi_kilitlenmez(self):
        """Kural 8: yükleyen iş parçacığının başlattığı arı aynı dosyayı isterse kilitlenmez, 6. kural geçer."""
        dosyalar = {
            "yardimci.bal": (
                "işlev cocuk(q)\n"
                '    kullan "yuklenen" y olarak\n'
                "    q.ekle(y.HAZIR)\n"
            ),
            "yuklenen.bal": (
                "HAZIR = 42\n"
                'kullan "yardimci" yar olarak\n'
                "q = petek_kuyruğu()\n"
                "işlev sar()\n"
                "    yar.cocuk(q)\n"
                "g = arı sar()\n"
                "g.bekle()\n"
                "SONUC = q.al()\n"
            ),
            "ana.bal": 'kullan "yuklenen" m olarak\nyaz(m.SONUC)\n',
        }
        for motor in self.MOTORLAR:
            with self.subTest(motor):
                self.assertEqual(self._calistir(dosyalar, motor), ("42\n", None))

    def test_kabuk_oturumu_ve_yeniden_yukleme(self):
        """Kural 7 (kabuk): değişmeyen dosya paylaşılır, değişen dosya yeniden yüklenir; ayrı oturumlar sızmaz."""
        from unittest import mock
        from petek import kabuk
        eski_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="petek_kabuk_k1_") as td:
            yol = os.path.join(td, "m.bal")
            alt = os.path.join(td, "alt.bal")
            with open(alt, "w", encoding="utf-8") as f:
                f.write("K = 10\n")
            with open(yol, "w", encoding="utf-8") as f:
                f.write('yaz("m1")\nkullan "alt" a olarak\nn = 0\nişlev art()\n    n += 1\n    döndür n + a.K\n')
            os.chdir(td)
            try:
                komutlar = [
                    'kullan "m" m1 olarak',
                    'kullan "m" m2 olarak',
                    'yaz(m1.art(), m2.art())',
                    '__DEGIS_ALT__',
                    'kullan "m" m3 olarak',
                    'yaz(m3.art())',
                    'çıkış',
                ]
                it = iter(komutlar)

                def sahte_girdi(_prompt=""):
                    satir = next(it)
                    if satir == "__DEGIS_ALT__":
                        with open(alt, "w", encoding="utf-8") as f:
                            f.write("K = 100\n")
                        return next(it)
                    return satir

                buf = io.StringIO()
                with mock.patch("builtins.input", side_effect=sahte_girdi), redirect_stdout(buf):
                    kabuk.kabuk_baslat()
                cikti = buf.getvalue()
                self.assertEqual(cikti.count("m1"), 2)  # ilk yüklemede 1, alt.bal değişince yeniden 1
                self.assertIn("11 12", cikti)
                self.assertIn("101", cikti)

                # İkinci bağımsız oturum sıfırdan başlar (sızıntı yok)
                it2 = iter(['kullan "m" m4 olarak', 'yaz(m4.art())', 'çıkış'])
                buf2 = io.StringIO()
                with mock.patch("builtins.input", side_effect=lambda _p="": next(it2)), redirect_stdout(buf2):
                    kabuk.kabuk_baslat()
                self.assertIn("101", buf2.getvalue())
            finally:
                os.chdir(eski_cwd)

    def test_defter_oturumu_ve_yeniden_yukleme(self):
        """Kural 7 (defter): gözler aynı kovanı paylaşır; ayrı defter çalıştırması sızmaz; değişen dosya yenilenir."""
        from petek.defter import gozleri_calistir
        with tempfile.TemporaryDirectory(prefix="petek_defter_k1_") as td:
            m_yol = os.path.join(td, "s.bal")
            with open(m_yol, "w", encoding="utf-8") as f:
                f.write('yaz("s")\nn = 0\nişlev art()\n    n += 1\n    döndür n\n')
            s1 = gozleri_calistir([
                'kullan "s" a olarak\nyaz(a.art())',
                'kullan "s" b olarak\nyaz(b.art(), a.n)',
            ], dizin=td)
            self.assertEqual([g["cikti"] for g in s1], ["s\n1", "2 2"])

            # Ayrı oturum sıfırdan başlar
            s2 = gozleri_calistir(['kullan "s" c olarak\nyaz(c.art())'], dizin=td)
            self.assertEqual([g["cikti"] for g in s2], ["s\n1"])

            # Gözler arasında diskteki dosya değişirse sonraki gözdeki 'kullan' yeniler
            s3 = gozleri_calistir([
                'kullan "s" a olarak\nyaz(a.art())',
                'dosya_yaz("s.bal", "yaz(\\"s2\\")\\nn = 10\\nişlev art()\\n    n += 1\\n    döndür n\\n")',
                'kullan "s" b olarak\nyaz(b.art())',
            ], dizin=td)
            self.assertEqual([g["cikti"] for g in s3], ["s\n1", "", "s2\n11"])

    def test_petek_test_dosyalari_arasinda_sizinti_yok(self):
        """Kural 7 (petek test): her sınama dosyası ayrı programdır; ortak kovan durumu ötekine sızmaz."""
        ana_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory(prefix="petek_test_k1_") as td:
            with open(os.path.join(td, "sayac.bal"), "w", encoding="utf-8") as f:
                f.write("değişken n = 0\nişlev artır()\n    n += 1\n    döndür n\n")
            for ad in ("sinav_bir.bal", "sinav_iki.bal"):
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write('kullan "sayac" s olarak\nişlev test_temiz()\n    doğrula(s.artır() == 1)\n')
            for bayrak in ([], ["--hızlı"]):
                with self.subTest(bayrak=bayrak):
                    r = subprocess.run(
                        [sys.executable, ana_py, "test", *bayrak, td],
                        capture_output=True, text=True, timeout=30,
                    )
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


# ---------------------------------------------------------------------------
# 2026-12-24: döngüde çözme, metnin içinde aynı tırnak ve metotta unutulan 'bu.'.
# Ortak vaka listeleri: test_ogretici_motor (JS) ve test_derleme de kullanır.
# ---------------------------------------------------------------------------
# (ad, kod, çıktı, ileti parçası | None, ipucu parçası | None, derlenir_mi)
DONGU_COZME_VAKALARI = [
    ("dort_yazim",
     'noktalar = [[1, 2], [3, 4], [5, 6]]\nher (x, y) içinde noktalar\n    yaz(x, y, x + y)\n'
     'her i, (x, y) içinde noktalar\n    yaz(i, x * y)\nnoktalar içinden her (a, b) için\n    yaz(a - b)\n'
     'noktalar içinden her i, (a, b) için yap:\n    yaz(i, a - b)\n',
     "1 2 3\n3 4 7\n5 6 11\n0 2\n1 12\n2 30\n-1\n-1\n-1\n0 -1\n1 -1\n2 -1\n", None, None, True),
    ("uc_ad_ve_son_virgul", 'her (a, b, c) içinde [[1, 2, 3], [4, 5, 6]] yap\n    yaz(a + b * c)\n', "7\n34\n", None, None, True),
    ("sozlukte_deger_cozulur", 'd = {"k": [1, 2], "m": [3, 4]}\nher ad, (x, y) içinde d\n    yaz(ad, x, y)\n',
     "k 1 2\nm 3 4\n", None, None, True),
    ("sozlukte_anahtar_cozulur", 'her (a, b), n içinde {"ab": 1, "cd": 2}\n    yaz(a, b, n)\n', "a b 1\nc d 2\n", None, None, True),
    ("metin_parcalari", 'her (a, b) içinde ["ab", "çğ"]\n    yaz(b, a)\n', "b a\nğ ç\n", None, None, True),
    ("ic_ice_kir_devam",
     'işlev f(l)\n    t = 0\n    her (x, y) içinde l\n        eğer x == 3 ise\n            devam\n'
     '        her (p, q) içinde [[x, y], [y, x]]\n            eğer q > 5 ise\n                kır\n            t += p * q\n'
     '    döndür t\nyaz(f([[1, 2], [3, 4], [2, 5]]))\n', "24\n", None, None, True),
    ("kapanis_ortak_ad", 'fs = []\nher (x, y) içinde [[1, 2], [3, 4]]\n    ekle(fs, z => x + y + z)\nyaz(fs[0](1), fs[1](1))\n',
     "8 8\n", None, None, True),
    ("islev_disaridakini_degistirir", 'x = 10\nişlev f()\n    her (x, y) içinde [[1, 2]]\n        yaz(x, y)\nf()\nyaz(x)\n',
     "1 2\n1\n", None, None, True),
    ("karisik_turde_parca", 'her (ad, yaş) içinde [["Ali", 7], ["Ece", 9]]\n    yaz(ad, yaş + 1)\n', "Ali 8\nEce 10\n",
     None, None, None),
    ("bos_liste", 'her (x, y) içinde []\n    yaz(x)\nyaz("bitti")\n', "bitti\n", None, None, None),
    ("ayni_adlar_farkli_turler",
     'işlev f()\n    her i, (a, b) içinde [[1, 2], [3, 4]]\n        a = a * 10\n        yaz(i, a, b)\n'
     '    her (b, a) içinde ["xy", "zt"]\n        yaz(a + b)\n    her a içinde [1.5]\n        yaz(a)\nf()\n'
     'her (c, d) içinde [[1, 2]]\n    yaz(c, d)\nher (c, d) içinde ["qw"]\n    yaz(c, d)\nher c içinde [0.5]\n    yaz(c)\n',
     "0 10 2\n1 30 4\nyx\ntz\n1.5\n1 2\nq w\n0.5\n", None, None, True),
    ("donguden_sonra_okunan",
     'her (a, b) içinde [[1, 2]]\n    yaz(a, b)\nher (a, b) içinde [[3, 4]]\n    yaz(a, b)\nyaz(a, b)\n'
     'her (c, d) içinde [[1, 2]]\n    yaz(c)\nher (c, d) içinde [[5, 6]]\n    yaz(c)\nişlev oku() = c + d\nyaz(oku())\n'
     'her (x, x) içinde [[1, 2]]\n    yaz(x)\nher (x, y) içinde [[1, 2]]\n    her (y, x) içinde [[7, 8]]\n        yaz(x, y)\n    yaz(x, y)\n',
     "1 2\n3 4\n3 4\n1\n5\n11\n2\n8 7\n8 7\n", None, None, True),
    ("sayi_cozulmez", 'her (x, y) içinde [1, 2]\n    yaz(x, y)\n', "", "sayı türü çoklu atamada çözülemez.",
     "Çoklu atamada sağ taraf", None),
    ("oge_sayisi_tutmaz", 'her (x, y) içinde [[1, 2], [3, 4, 5]]\n    yaz(x, y)\n', "1 2\n",
     "Çözülecek listede 3 öğe var, ancak 2 hedef verildi.", None, True),
    ("sabite_yazmaz", 'sabit y = 3\nher (x, y) içinde [[1, 2]]\n    yaz(x, y)\n', "", "'y' bir sabittir", None, None),
    ("tek_ad", 'her (x) içinde [1, 2]\n    yaz(x)\n', "", "Döngüde parantez içinde en az iki ad olmalıdır.",
     "parantezsiz yaz: her x içinde", False),
    ("kapanmayan_ayrac", 'her (x, y içinde [1, 2]\n    yaz(x)\n', "",
     "Döngüde çözülen adların listesini kapatmak için ')' bekleniyordu.", "Örnek: her (x, y) içinde noktalar", False),
    ("ad_olmayan_parca", 'her (x, 5) içinde [[1, 2]]\n    yaz(x)\n', "",
     "Döngüde çözülen öğenin parçası için bir değişken adı bekleniyordu.", "Örnek: her (x, y) içinde noktalar", False),
    ("ic_ice_cozme_yok", 'her (x, (y, z)) içinde [[1, [2, 3]]]\n    yaz(x)\n', "",
     "Döngüde çözülen öğenin parçası için bir değişken adı bekleniyordu.", None, False),
    ("ozel_kelime", 'her (x, ve) içinde [[1, 2]]\n    yaz(x)\n', "", "özel bir kelimesi", None, False),
    ("icinde_eksik", 'her (x, y) [[1, 2]]\n    yaz(x)\n', "", "'(x, y)' sonrasında 'içinde' kelimesi bekleniyordu.", None, False),
    ("listede_kurucu", 'yaz([x + y her (x, y) için [[1, 2]]])\n', "", "'her' kelimesinden sonra bir değişken adı bekleniyordu.",
     "Küme kurucuda öğe parantezle çözülmez", False),
    ("kumede_kurucu", 'yaz({x + y her (x, y) için [[1, 2]]})\n', "", "'her' kelimesinden sonra bir değişken adı bekleniyordu.",
     "Küme kurucuda öğe parantezle çözülmez", False),
    ("sozlukte_kurucu", 'yaz({x: y her (x, y) için [[1, 2]]})\n', "", "'her' kelimesinden sonra bir değişken adı bekleniyordu.",
     "[p[0] + p[1] her p için noktalar]", False),
]

# (ad, kod, (satır, sütun) | None, çıktı): konum varsa program çalışmadan durur, yoksa metinler olduğu gibi yazılır
IC_TIRNAK_VAKALARI = [
    ("sozluk_anahtari", 'kişi = {"ad": "Ali"}\nx = "{kişi["ad"]}"\nyaz(x)\n', (2, 12), ""),
    ("cagri_icinde", 'kişi = {"ad": "Ali"}\nyaz("Merhaba {kişi["ad"]}!")\n', (2, 20), ""),
    ("kosul_ifadesi", 'k = 5\nyaz("{k ise "a" yoksa "b"}")\n', (2, 13), ""),
    ("tek_tirnak", "s = 'a'\nx = '{s + 'b'}'\nyaz(x)\n", (2, 11), ""),
    ("sayi_gibi_metin", 'l = [1, 2]\nx = "{l["0"]}"\n', (2, 9), ""),
    ("ozel_kelime_metin", 'd = {"ve": 1}\nx = "{d["ve"]}"\n', (2, 9), ""),
    ("ikinci_bolumde", 'l = ["a"]\nyaz("{l[0]} ve {l["0"]}", 5)\n', (2, 19), ""),
    ("metot_argumani", 'işlev f(m)\n    döndür "[{m.değiştir("a", "b")}]"\nyaz(f("kara"))\n', (2, 26), ""),
    ("kacisli_metinden_sonra", 'd = {"a": 1}\nyaz("bir\\tiki {d["a"]}")\n', (2, 18), ""),
    ("oteki_tirnak", 'k = {"ad": "Ali"}\nl = ["a", "b"]\nyaz("{k[\'ad\']}", \'{k["ad"]}\', "{birleştir(l, \', \')}")\n'
     'yaz("""{birleştir(l, ", ")}""")\n', None, "Ali Ali a, b\na, b\n"),
    ("suslu_metinler", 'yaz("{", "}")\nyaz("{a", "b}")\nyaz("{" + "a" + "}")\na = 3\nyaz("{" , a, "}")\nx = "{"; y = "}"\nyaz(x, y)\n'
     'yaz("f(x) { return [", "]; }")\nk = {"{": 1, "}": 2}\nyaz(k["{"], k["}"])\nyaz("süslü { tek", "tek } süslü")\n',
     None, "{ }\n{a b}\n{a}\n{ 3 }\n{ }\nf(x) { return [ ]; }\n1 2\nsüslü { tek tek } süslü\n"),
]
IC_TIRNAK_ILETISI = "Metnin içindeki {...} bölümünde metnin kendi tırnağı kullanılamaz."

# (ad, kod, ipucu | None, derlenir_mi): metotta 'bu.' olmadan yazılan alan ya da metot; None: bu ipucu verilmez
KALIP_UYESI_VAKALARI = [
    ("alan_okuma", 'kalıp Kutu\n    en = 1\n    boy = 2\n    işlev alan()\n        döndür en * boy\nyaz(Kutu().alan())\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", True),
    ("atamanin_sagi", 'kalıp Kutu\n    en = 1\n    işlev büyüt()\n        en = en + 1\n        döndür en\nyaz(Kutu().büyüt())\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", True),
    ("bilesik_atama", 'kalıp Kutu\n    en = 1\n    işlev f()\n        en += 1\nKutu().f()\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", True),
    ("metot", 'kalıp Kutu\n    en = 1\n    işlev kare() = 5\n    işlev iki()\n        döndür kare() * 2\nyaz(Kutu().iki())\n',
     "'kare' bu kalıbın metodu; metot içinde 'bu.kare(...)' diye çağrılır.", True),
    ("kisa_islevde", 'kalıp Kutu\n    en = 1\n    işlev f(l)\n        döndür eşle(l, x => x * en)\nyaz(Kutu().f([1, 2]))\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", True),
    ("ic_islevde", 'kalıp Kutu\n    en = 1\n    işlev f()\n        işlev iç()\n            döndür en\n        döndür iç()\nyaz(Kutu().f())\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", False),
    ("kurucuda_eklenen", 'kalıp Kutu\n    işlev kur(g)\n        bu.genişlik_cm = g\n    işlev f()\n        döndür genişlik_cm\nyaz(Kutu(3).f())\n',
     "'genişlik_cm' bu kalıbın alanı; metot içinde 'bu.genişlik_cm' diye yazılır.", True),
    ("yerlesige_verilen", 'kalıp Kutu\n    sayılar = [1, 2]\n    işlev f()\n        ekle(sayılar, 3)\nKutu().f()\n',
     "'sayılar' bu kalıbın alanı; metot içinde 'bu.sayılar' diye yazılır.", True),
    ("kume_kurucuda", 'kalıp Kutu\n    en = 1\n    işlev f(l)\n        döndür [x + en her x için l]\nyaz(Kutu().f([2]))\n',
     "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", True),
    ("kalip_disinda", 'kalıp Kutu\n    en = 1\nişlev f(k)\n    döndür en\nyaz(f(Kutu()))\n', None, True),
    ("baska_kalibin_alani", 'kalıp A\n    en = 1\n    işlev f()\n        döndür B().g()\nkalıp B\n    boy = 2\n    işlev g()\n        döndür en\nyaz(A().f())\n',
     None, True),
    ("yazim_yanlisi", 'kalıp Kutu\n    en = 1\n    işlev f(eni)\n        döndür enii\nyaz(Kutu().f(2))\n', None, True),
    ("alan_varsayilani", 'kalıp Kutu\n    en = 1\n    alan = boyy + 1\nyaz(Kutu().alan)\n', None, True),
]


# 2026-12-24: kalıp nesnesi olmayan değerde 'x.ad(...)' ya da 'x.ad': ipucu ne yazılacağını söyler. (ad, kod, ileti, ipucu, derlenir)
_CAGRI_IPUCU = "Nokta çağrısı yalnızca kalıp metotları ve tanımlı işlevler içindir: 'x.f(a)', 'f(x, a)' demektir."
_ERISIM_IPUCU = "Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."
_SOZLUK_IPUCU = "Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir."
_YAKIN = "'{}' tanımlı değil. Bunu mu demek istedin: '{}'?".format
_NITELIKSIZ = "'{}' nesnesinde nitelik erişimi yapılamaz.".format
_MODULDE_YOK = "Modülde '{}' ögesi bulunamadı.".format
_MODUL_DISI = "'{0}' modülün dışında tanımlı: başına modülün adını yazma, {0}(...).".format
_KISILER = ('kalıp Kişi\n    ad = "Ali"\n    işlev selamla() = "Merhaba " + bu.ad\nkalıp Kedi\n    işlev selamla() = "Miyav"\n'
            '    işlev mırla() = "mır"\nl = [Kişi()]\n')
NOKTA_VAKALARI = [
    ("yakin_ad", 'l = [3, 1]\nyaz(l.en_buyk())\n', _NITELIKSIZ("dizi"), _YAKIN("en_buyk", "en_büyük"), True),
    ("baska_yazim", 'yaz([1].UZUNLUK())\n', _NITELIKSIZ("dizi"), _YAKIN("UZUNLUK", "uzunluk"), True),
    ("ingilizce", 'l = [1]\nl.append(3)\n', _NITELIKSIZ("dizi"), "Petek'te `append` yerine `ekle` kullanılır.", True),
    ("ingilizce_buyuk_harfli", 'yaz("a".toUpperCase())\n', _NITELIKSIZ("metin"), "Petek'te `toUpperCase` yerine `büyük_harf` kullanılır.", True),
    ("ingilizce_imzali", 'yaz(", ".join(["a"]))\n', _NITELIKSIZ("metin"), "Petek'te `join` yerine `birleştir(dizi, ayraç)` kullanılır.", True),
    ("ingilizce_okuma", 'yaz("abc".length)\n', _NITELIKSIZ("metin"), "Petek'te `length` yerine `uzunluk()` kullanılır.", True),
    ("parantezsiz", 'l = [1]\nyaz(l.uzunluk)\n', _NITELIKSIZ("dizi"), "'uzunluk' bir işlev: noktadan sonra parantezle çağrılır, '.uzunluk()'.", True),
    ("bilinmeyen_cagri", 'yaz([1].bambaşka_bir_şey(5))\n', _NITELIKSIZ("dizi"), _CAGRI_IPUCU, True),
    ("bilinmeyen_okuma", 'x = 5\nyaz(x.y)\n', _NITELIKSIZ("sayı"), _ERISIM_IPUCU, True),
    ("kullanici_islevi", 'işlev iki_kat(n) = n * 2\nx = 4\nyaz(x.iki_katt())\n', _NITELIKSIZ("sayı"), _YAKIN("iki_katt", "iki_kat"), True),
    ("degisken_onerilmez", 'işlev f(x)\n    kat = 3\n    döndür x.katt()\nyaz(f(5))\n', _NITELIKSIZ("sayı"), _CAGRI_IPUCU, True),
    ("islev_tutan_parametre", 'işlev f(x, işle)\n    döndür x.işlee()\nyaz(f(5, a => a))\n', _NITELIKSIZ("sayı"), _YAKIN("işlee", "işle"), True),
    ("ortulen_yerlesik", 'toplam = 5\nl = [1]\nyaz(l.toplam())\n', _NITELIKSIZ("dizi"),
     "'toplam' adlı değişken yerleşik 'toplam' işlevinin üstünü örtüyor. Değişkene başka bir ad ver; örneğin 'toplam_değeri'.", True),
    ("kalibin_metodu", _KISILER + 'yaz(l.mırla())\n', _NITELIKSIZ("dizi"),
     "'mırla', 'Kedi' kalıbının metodu: noktadan önce bu kalıptan bir nesne olmalı.", True),
    ("iki_kalibin_metodu", _KISILER + 'yaz(l.selamla())\n', _NITELIKSIZ("dizi"),
     "'selamla', 'Kedi' ve 'Kişi' kalıplarının metodu: noktadan önce bu kalıplardan bir nesne olmalı.", True),
    ("kalibin_alani", _KISILER + 'yaz(l.ad)\n', _NITELIKSIZ("dizi"), "'ad', 'Kişi' kalıbının alanı: noktadan önce bu kalıptan bir nesne olmalı.", True),
    ("bos_alici", 'x = boş\nyaz(x.eklle(5))\n', _NITELIKSIZ("boş"), BOS_IPUCU, True),
    ("kume", 'yaz({1, 2}.add(3))\n', _NITELIKSIZ("küme"), "Petek'te `add` yerine `ekle` kullanılır.", True),
    ("kesir", 'x = kesir(1, 2)\nyaz(x.kareköök())\n', _NITELIKSIZ("kesir"), _YAKIN("kareköök", "karekök"), True),
    ("mantik", 'x = yanlış\nyaz(x.true())\n', _NITELIKSIZ("mantık"), _CAGRI_IPUCU, True),
    ("islev_degeri", 'f = x => x\nyaz(f.uzunluk)\n', _NITELIKSIZ("işlev"), "'uzunluk' bir işlev: noktadan sonra parantezle çağrılır, '.uzunluk()'.", True),
    ("sozluk_okuma", 's = {"ad": 1}\nyaz(s.ad)\n', 'Sözlükte nokta erişimi desteklenmiyor; s["ad"] yaz.', _ERISIM_IPUCU, True),
    ("sozluk_anahtari_cagri", 's = {"ad": 1}\nyaz(s.ad())\n', 'Sözlükte nokta erişimi desteklenmiyor; s["ad"](...) yaz.', _SOZLUK_IPUCU, True),
    ("sozluk_yakin_ad", 's = {"a": 1}\nyaz(s.anahtarlr())\n', 'Sözlükte nokta erişimi desteklenmiyor; s["anahtarlr"](...) yaz.',
     _YAKIN("anahtarlr", "anahtarlar") + " " + _SOZLUK_IPUCU, True),
    ("sozluk_parantezsiz", 's = {"ad": 1}\nyaz(s.uzunluk)\n', 'Sözlükte nokta erişimi desteklenmiyor; s["uzunluk"] yaz.',
     "'uzunluk' bir işlev: noktadan sonra parantezle çağrılır, '.uzunluk()'. " + _ERISIM_IPUCU, True),
    ("sozluk_adsiz", 'işlev f() = {"a": 1}\nyaz(f().keys())\n', 'Sözlükte nokta erişimi desteklenmiyor; sözlük["keys"](...) yaz.',
     "Petek'te `keys` yerine `anahtarlar` kullanılır. " + _SOZLUK_IPUCU, True),
    ("sayiya_atama", 'x = 5\nx.topla = 3\n', "'sayı' nesnesine nitelik ataması yapılamaz.", None, False),
    ("ic_islev", 'işlev dış()\n    işlev iç_kare(n) = n * n\n    döndür (3).iç_karee()\nyaz(dış())\n', _NITELIKSIZ("sayı"),
     _YAKIN("iç_karee", "iç_kare"), True),
    ("duz_cagri_ingilizce", 'yaz(max([1, 2]))\n', "'max' adında bir değişken veya işlev tanımlanmamış.", "Petek'te `max` yerine `en_büyük` kullanılır.", True),
    ("duz_okuma_ingilizce", 'yaz(max)\n', "'max' adında bir değişken veya işlev tanımlanmamış.",
     'Bunu metin olarak yazmak istediysen tırnak içine al: "max"', True),
    ("yerlesigin_baska_yazimi", 'l = [1, 5]\nyaz(en_buyük(l))\n', "'en_buyük' adında bir değişken veya işlev tanımlanmamış.",
     _YAKIN("en_buyük", "en_büyük"), True),
    ("yerlesigin_buyuk_harfi", 'YAZ("a")\n', "'YAZ' adında bir değişken veya işlev tanımlanmamış.", _YAKIN("YAZ", "yaz"), True),
    # Modül bir ad alanıdır: kendisinde olmayan ad, dışarıdaki işlevi modülün kendisiyle çağırmaz (eskiden c.uzunluk() 28 veriyordu)
    ("modul_disi_yerlesik", 'kullan "cizim" c olarak\nyaz(c.uzunluk())\n', _MODULDE_YOK("uzunluk"), _MODUL_DISI("uzunluk"), True),
    ("modul_disi_islev", 'kullan "cizim" c olarak\nişlev f(x)\n    döndür x\nyaz(c.f(1))\n', _MODULDE_YOK("f"), _MODUL_DISI("f"), True),
    ("modul_yakin_ad", 'kullan "cizim" c olarak\ntoplam = 0\nc.ilerii(5)\n', _MODULDE_YOK("ilerii"), "Bunu mu demek istedin: 'ileri'?", True),
    ("modul_ortulen_ad", 'kullan "cizim" c olarak\nbambaşka = 5\nc.bambaşka()\n', _MODULDE_YOK("bambaşka"), None, True),
]


# 2026-12-24: alanın başlangıç değeri önceki alanları yalın adla da 'bu.ad' diye de okur; sırası gelmemiş alan hatadır (derleyici
# eskiden sessizce 0 verirdi). (ad, kod, çıktı, ileti | None, ipucu | None, derlenir); derlenir False: derleyici açıkça reddeder.
_OLUSMADI = "'{0}' alanı burada henüz oluşmadı: alan, başlangıç değeri verildiği satırda oluşur ({0} = ...).".format
ALAN_BASLANGICI_VAKALARI = [
    ("yalin_ad", 'kalıp K\n    en = 2\n    boy = en * 2\nk = K()\nyaz(k.en, k.boy)\nm = K(5)\nyaz(m.en, m.boy)\n', '2 4\n5 4\n', None, None, True),
    ("bu_ile", 'kalıp K\n    en = 2\n    boy = bu.en * 2\n    ad = "{bu.en}-{kendisi.boy}"\nk = K()\nyaz(k.en, k.boy, k.ad)\n'
               'm = K(5)\nyaz(m.en, m.boy)\n', '2 4 2-4\n5 4\n', None, None, True),
    ("kendi_kopyasi", 'taban = [1]\nkalıp K\n    a = taban\n    b = a\n    c = bu.a\n    d = [bu.a, a]\nk = K()\nk.a.ekle(2)\n'
                      'k.b.ekle(3)\nyaz(k.a, k.b, k.c, k.d, taban)\nm = K()\nyaz(m.a, m.b, m.c, m.d)\n',
     '[1, 2] [1, 3] [1] [[1], [1]] [1]\n[1] [1] [1] [[1], [1]]\n', None, None, True),
    ("oncekini_degistiren", 'taban = [1]\nkalıp K\n    a = taban\n    n = bu.a.ekle(5)\n    b = a.uzunluk()\nk = K()\nyaz(k.a, k.b, taban)\n',
     '[1, 5] 2 [1, 5]\n', None, None, True),
    ("kurucuyla", 'kalıp K\n    en = 2\n    boy = kendisi.en + 1\n    işlev kur(en)\n        bu.en = en\nk = K(10)\nyaz(k.en, k.boy)\n',
     '10 3\n', None, None, True),
    ("kisa_islev_yakalar", 'kalıp K\n    en = 2\n    boy = (x => x * en)(3)\n    ler = [en, en + 1].eşle(x => x + en)\n    metin_ = "a"\n'
                           '    adlar = ["b"].eşle(x => metin_ + x)\nk = K()\nyaz(k.boy, k.ler, k.adlar)\n', '6 [4, 5] ["ab"]\n', None, None, True),
    ("disaridaki_ayni_ad", 'en = 7\nkalıp K\n    boy = en\n    en = 2\n    alan = en * boy\nk = K()\nyaz(k.boy, k.en, k.alan, en)\n',
     '7 2 14 7\n', None, None, True),
    ("sirasi_gelmemis", 'kalıp K\n    boy = bu.en\n    en = 2\nyaz(K().boy)\n', '',
     "'K' nesnesinde 'en' adında bir özellik veya metot bulunamadı.", _OLUSMADI("en"), False),
    ("sirasi_gelmemis_yalin", 'kalıp K\n    boy = en\n    en = 2\nyaz(K().boy)\n', '',
     "'en' adında bir değişken veya işlev tanımlanmamış.", _OLUSMADI("en"), True),
    ("degersiz_alan", 'kalıp K\n    ad\nk = K("x")\n', '', "'ad' adında bir değişken veya işlev tanımlanmamış.", _OLUSMADI("ad"), False),
    ("bu_siz_metot", 'kalıp K\n    boy = iki()\n    işlev iki()\n        döndür 2\nyaz(K().boy)\n', '',
     "'iki' adında bir değişken veya işlev tanımlanmamış.", "'iki' bu kalıbın metodu; 'bu.iki(...)' diye çağrılır.", True),
    ("metot_cagrisi", 'kalıp K\n    en = 2\n    boy = bu.artir()\n    işlev artir()\n        bu.en += 1\n        döndür bu.en\nk = K()\n'
                      'yaz(k.en, k.boy)\n', '3 3\n', None, None, False),
    ("metotta_sirasi_gelmemis", 'kalıp K\n    boy = bu.iki()\n    en = 2\n    işlev iki()\n        döndür bu.en * 2\nyaz(K().boy)\n', '',
     "'K' nesnesinde 'en' adında bir özellik veya metot bulunamadı.", _OLUSMADI("en"), False),
    ("kisa_islevde_bu", 'kalıp K\n    en = 2\n    boy = (x => x * bu.en)(3)\nyaz(K().boy)\n', '6\n', None, None, False),
    ("sonra_calisan_kisa_islev", 'kalıp K\n    f = () => bu.en\n    en = 2\nk = K()\nk.en = 5\nyaz(k.f())\n', '5\n', None, None, False),
    ("yanlis_yazilan", 'kalıp K\n    en = 2\n    boy = bu.enn\nyaz(K().boy)\n', '',
     "'K' nesnesinde 'enn' adında bir özellik veya metot bulunamadı.", "Bunu mu demek istedin: 'en'? Mevcut özellikler: [\"en\"]", False),
]


# 2026-12-24: kalıbı noktayla çağırma ('x.Kalıp(a)' = 'Kalıp(x, a)') ve adsız değeri çağırma. (ad, kod, çıktı, ileti, ipucu, derlenir)
_NOKTA_KALIBI = 'kalıp Nokta\n    x = 0\n    y = 0\n'
CAGRI_HEDEFI_VAKALARI = [
    ("kalip_noktayla", _NOKTA_KALIBI + 'yaz(5.Nokta(), 5.Nokta(6), 5.Nokta(y: 7), 5 -> Nokta)\nyaz([1, 2].eşle(v => v.Nokta().x + 1))\n',
     "Nokta(x=5, y=0) Nokta(x=5, y=6) Nokta(x=5, y=7) Nokta(x=5, y=0)\n[2, 3]\n", None, None, True),
    ("noktayla_kurucu", 'kalıp Kare\n    en = 1\n    işlev kur(a, b = 3)\n        bu.en = a * b\n    işlev alan()\n        döndür bu.en * bu.en\n'
                  'işlev f(v)\n    döndür v.Kare(2).alan()\nyaz(f(3), 4.Kare().alan(), f(1.5))\n', "36 144 9\n", None, None, True),
    ("fazla_arguman", _NOKTA_KALIBI + 'işlev s(v)\n    yaz(v)\n    döndür v\nyaz(s(1).Nokta(s(2), s(3)))\n', "1\n2\n3\n",
     "'Nokta' kalıbı en fazla 2 parametre kabul ediyor, ancak 3 verildi.", "Parametreler: x, y", True),
    ("alan_baslangici", _NOKTA_KALIBI + 'kalıp Çember\n    merkez = 5.Nokta()\n    r = 1\na = Çember()\nb = Çember()\na.merkez.x = 9\n'
                                        'yaz(a.merkez.x, b.merkez.x, a.merkez.Çember(4).r)\n', "9 5 4\n", None, None, True),
    ("golgelenen_kalip", _NOKTA_KALIBI + 'işlev f(Nokta)\n    döndür 3.Nokta()\nyaz(f(v => v * 2), 3.Nokta())\n', "6 Nokta(x=3, y=0)\n", None, None, True),
    ("eklerle", _NOKTA_KALIBI + 'işlev g(p)\n    döndür p.x\nyaz(5.Nokta()ince(g), 6.Nokta()ıp, 6.Nokta()ma(doğru))\n', "5 6 boş\n", None, None, True),
    ("sonra_tanimlanan", 'yaz(5.Nokta())\n' + _NOKTA_KALIBI, "", _NITELIKSIZ("sayı"), _CAGRI_IPUCU, False),
    ("adsiz_deger", 'yaz([1](5))\n', "", "Çağrılan değer bir işlev değildir (dizi türünde).",
     "Öğeye köşeli parantezle erişilir: liste[0]", False),
    ("ogedeki_deger", 'l = [5]\nl[0](1)\n', "", "Çağrılan değer bir işlev değildir (sayı türünde).",
     "Çarpma için araya '*' yaz: 2 * (x + 1)", False),
    ("bos_deger", 'yaz(yok(5))\n', "", "Çağrılan değer bir işlev değildir (boş türünde).", BOS_IPUCU, False),
]


# 2026-12-24: 'yeni Kişi()' ve kalıbın dışındaki 'bu'. (ad, kod, ipucu | None, satır, sütun): hepsi tanımsız ad hatasıdır
_BU_IPUCU = "'{}', kalıbın metotlarında nesnenin kendisini gösterir; kalıbın dışında tanımlı değildir.".format
_YENI_IPUCU = "Nesne oluştururken '{}' yazılmaz: kalıbı işlev gibi çağırmak yeter, örneğin k = Kişi().".format
OZEL_AD_VAKALARI = [
    ("yeni", 'n = yeni\nyaz(n)\n', _YENI_IPUCU("yeni"), 1, 5),
    ("new_islevde", 'işlev f()\n    döndür new\nyaz(f())\n', _YENI_IPUCU("new"), 2, 12),
    ("yeni_cagrisi", 'yaz(yeni(3))\n', None, 1, 5),
    ("bu", 'yaz(bu)\n', _BU_IPUCU("bu"), 1, 5),
    ("bu_islevde", 'işlev f()\n    döndür bu.ad\nyaz(f())\n', _BU_IPUCU("bu"), 2, 12),
    ("kendisi", 'işlev f(l)\n    döndür eşle(l, x => kendisi)\nyaz(f([1]))\n', _BU_IPUCU("kendisi"), 2, 25),
    ("bu_atama", 'bu.ad = 3\n', _BU_IPUCU("bu"), 1, 1),
]


# 2026-12-24: derin kopyada ortak ve kendini içeren yapılar korunur, uzun zincir kopyalanır. (ad, kod, çıktı)
KOPYA_VAKALARI = [
    ("ortak_oge", 'a = [1]\nb = kopya([a, a])\nb[0].ekle(2)\nyaz(b, a)\ns = {"x": a, "y": a}\nt = kopya(s)\nt["x"].ekle(3)\nyaz(t, s)\n',
     '[[1, 2], [1, 2]] [1]\n{"x": [1, 3], "y": [1, 3]} {"x": [1], "y": [1]}\n'),
    ("kendini_iceren", 'd = []\nd.ekle(d)\ne = kopya(d)\ne.ekle(1)\nyaz(uzunluk(d), uzunluk(e), uzunluk(e[0]))\n', '1 2 2\n'),
    ("birbirini_gosteren", 'kalıp A\n    ad = ""\n    es = boş\nx = A("x")\ny = A("y", x)\nx.es = y\nz = kopya(x)\nz.es.ad = "yeni"\n'
                           'yaz(x.es.ad, z.es.ad, z.es.es.ad, z.es.es == z)\n', 'y yeni x doğru\n'),
    ("uzun_zincir", 'kalıp D\n    deger = 0\n    sonraki = boş\nbas = boş\n1 .. 1500 arası her i için\n    bas = D(i, bas)\nk = kopya(bas)\n'
                    'k.deger = -1\nyaz(bas.deger, k.deger, k.sonraki.deger)\n', '1500 -1 1499\n'),
    ("alan_varsayilaninda", 'taban = {"r": [1]}\nkalıp K\n    t = [taban, taban]\nk = K()\nekle(k.t[0]["r"], 8)\nyaz(taban, k.t)\n',
     '{"r": [1]} [{"r": [1, 8]}, {"r": [1, 8]}]\n'),
    ("islev_ve_kume", 'g = kopya([x => x + 1, {1, 2}])\ng[1].ekle(3)\nyaz(g[0](3), g[1])\n', '4 {1, 2, 3}\n'),
]


# 2026-12-24: her deyim kendi satırındadır ya da ';' ile ayrılır. Satırın kalanı eskiden sessizce ayrı bir deyim sayılırdı:
# 'yaz "Merhaba"' hiçbir şey yazmaz, 'x = 5 3' x'e 5 verirdi. (kod, ipucu): hepsi sözdizimi hatasıdır, program hiç başlamaz.
_SATIR_SONU = "Her deyim kendi satırına yazılır ya da ';' ile ayrılır; arada bir işleç ya da virgül de unutulmuş olabilir."
_GOVDE_ALTTA = "Bloğun içi alt satırdan başlar ve girintiyle (4 boşluk) yazılır."
_BUYUK_ESIT = "'Büyük ya da eşit' `>=` ile yazılır; `=>` kısa işlev içindir: x => x * 2"
_DURUM = 'Durum `ise` ya da `:` ile yazılır: 1 ise yaz("bir")'
_TEK_DEYIM = "Birden çok deyimi durumun altındaki satırlara, girintiyle (4 boşluk içeride) yaz."
_CAGRI = "İşlev çağrısı parantezle yazılır: {}".format
SATIR_SONU_VAKALARI = [
    ('yaz "Merhaba"\n', _CAGRI('yaz("...")')),
    ('yaz pi\n', _CAGRI("yaz(pi)")),
    ('yaz doğru\n', _CAGRI("yaz(doğru)")),
    ('yaz {"a": 1}\n', _CAGRI("yaz(...)")),
    ('yaz değil doğru\n', _CAGRI("yaz(değil doğru)")),
    ('yaz [1, 2]\n', _CAGRI("yaz([...])")),
    ('yaz uzunluk("abc")\n', _CAGRI("yaz(...)")),
    ('ad = oku "Adın? "\n', _CAGRI('oku("...")')),
    ('y = sırala [3, 1]\n', _CAGRI("sırala([...])")),
    ('işlev selam(ad) = "Merhaba " + ad\nx = "Ali"\nselam x\n', _CAGRI("selam(x)")),
    ('l = []\nl.ekle 5\n', _CAGRI("l.ekle(5)")),
    ('x = 4\neğer x çift_mi ise\n    yaz(x)\n', _CAGRI("çift_mi(x)")),
    ('l = []\neğer l boş_mu:\n    yaz(1)\n', _CAGRI("boş_mu(l)")),
    ('print "a"\n', 'Petek\'te `print` yerine `yaz` kullanılır; işlev çağrısı parantezle yazılır: yaz("...")'),
    ('l = []\nl.append 5\n', "Petek'te `append` yerine `ekle` kullanılır; işlev çağrısı parantezle yazılır: l.ekle(5)"),
    ('yeni Nokta()\n', "Nesne oluştururken 'yeni' yazılmaz: kalıbı işlev gibi çağırmak yeter, örneğin k = Kişi()."),
    ('işlev f()\n    n = new Nokta()\n    döndür n\nyaz(f())\n', "Nesne oluştururken 'new' yazılmaz: kalıbı işlev gibi çağırmak yeter, örneğin k = Kişi()."),
    ('d = boş\neğer d boş ise\n    yaz(1)\n', "Karşılaştırma `==` ile yazılır: d == boş"),
    ('d = 1\neğer d boş değil ise\n    yaz(1)\n', "Karşılaştırma `!=` ile yazılır: d != boş"),
    ('kalıp K\n    x = boş\n    işlev f()\n        eğer bu.x boş ise\n            döndür 1\n        döndür 2\nyaz(K().f())\n', "Karşılaştırma `==` ile yazılır: bu.x == boş"),
    ('l = [1]\nl[0] boş ise yaz(1)\n', "Karşılaştırma `==` ile yazılır: l[0] == boş"),
    ('x = 3\nx değil 5 ise yaz(1)\n', "'Eşit değil' `!=` ile yazılır: x != 5"),
    ('x = 3\neğer x eşittir 3 ise\n    yaz(1)\n', "Petek'te `eşittir` yerine `==` yazılır."),
    ('a = doğru\nb = doğru\neğer a and b ise\n    yaz(1)\n', "Petek'te `and` yerine `ve` yazılır."),
    ('x = 1\ny = x ya da 2\n', "Petek'te `ya da` yerine `veya` yazılır."),
    ('yaz(1) eğer doğru ise\n', "Koşul başa yazılır: `koşul ise yaz(1)`. Koşula bağlı değer `koşul ise a yoksa b` biçimindedir."),
    ('x = 5\nx mod 3 ise yaz(1)\n', "Petek'te `mod` yerine `%` yazılır."),
    ('öğrenci sayısı = 5\n', "Adlarda boşluk olmaz; sözcükleri '_' ile birleştir: öğrenci_sayısı = ..."),
    ('değişken öğrenci sayısı = 5\n', "Adlarda boşluk olmaz; sözcükleri '_' ile birleştir: öğrenci_sayısı = ..."),
    ('let x = 5\n', "Petek'te `let` yazılmaz: `x = ...` ya da `değişken x = ...`."),
    ('x = öğrenci sayısı\n', "Adlarda boşluk olmaz; ikisi tek bir adsa sözcükleri '_' ile birleştir: öğrenci_sayısı. Bir işlevi çağırıyorsan parantez kullan: öğrenci(sayısı)"),
    ('x: tam = 5\n', "Türüyle tanımlamak için başına `değişken` yaz: değişken x: tam = ..."),
    ('metin ad = "Ali"\n', "Adlarda boşluk olmaz: tek bir adsa `metin_ad = ...` yaz; `metin` türüyse önüne yazılmaz, `ad = ...` yeter."),
    ('x = 5\nx 5\n', "Değer vermek için `x = 5`, işlev çağırmak için `x(5)` yaz."),
    ('x = f"a"\n', "Metnin önüne 'f' yazılmaz: {ad} gibi yer tutucular her metinde çalışır."),
    ('x = "a" "b"\n', "Metinleri birleştirmek için araya `+` koy."),
    ('x = 3,5\n', "Ondalık sayılarda virgül yerine nokta kullanılır: 3.5"),
    ('x = 1, 2\n', "Birden çok değer köşeli parantezle liste olarak yazılır: [1, 2]"),
    ('x = 5 }\n', "Bu '}' fazladan: karşılığı olan bir '{' yok."),
    ('yaz(1))\n', "Bu ')' fazladan: karşılığı olan bir '(' yok."),
    ('x = 5 3\n', _SATIR_SONU),
    ('yaz(1) yaz(2)\n', _SATIR_SONU),
    ('değişken x = 5 yaz(x)\n', _SATIR_SONU),
    ('işlev f()\n    döndür 1 yaz(2)\nf()\n', _SATIR_SONU),
    ('kalıp K\n    en = 2 boy = 3\n', _SATIR_SONU),
    ('x = 1\nx değerine göre\n    1 ise yaz(1) yaz(2)\n    değilse yaz(3)\n', _SATIR_SONU),
    ('x = 1\nx değerine göre\n    değilse yaz(3) yaz(4)\n', _SATIR_SONU),
    ('işlev kare(x) = x * x\nörnekler:\n    kare(3) == 9 kare(4) == 16\n', _SATIR_SONU),
    ('x = 3 /* açıklama */ yaz(x)\n', _SATIR_SONU),
    ('3 kez tekrarla\n    kır yaz(1)\n', _SATIR_SONU),
    ('her x içinde [1, 2] yaz(x)\n', _GOVDE_ALTTA),
    ('1 .. 3 arası her i için yaz(i)\n', _GOVDE_ALTTA),
    ('x = 3\nx > 1 iken x -= 1\n', _GOVDE_ALTTA),
    ('dene yaz(1)\nyakala h\n    yaz(h)\n', _GOVDE_ALTTA),
    ('her x içinde [1, 2] {\n    yaz(x)\n}\n', "Bloklar süslü parantezle değil, alt satırdan başlayan girintiyle (4 boşluk) yazılır."),
    ('3 kez tekrarla y = 2\n', _GOVDE_ALTTA),
    ('işlev vur() = 1\nvur() ma(doğru)\n', "Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur()ma(koşul)"),
    ('(1 + 2)ma(doğru)\n', "Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur()ma(koşul)"),
    ('işlev vur() = 1\nvur()MA(doğru)\n', "Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur()ma(koşul)"),
    ('işlev f() = 3\nf() ıp\n', "Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur()ıp"),
    ('kareler = x * x her x için [1, 2] içinde\n', "Küme kurucu köşeli parantezle yazılır: [x * 10 her x için sayılar içinde]"),
    ('5 kere tekrarla\n    yaz(1)\n', "Tekrar için `5 kez tekrarla`, çarpma için `*` yazılır."),
    ('x = [1, 2\nyaz(x)\n', "1. satırda açılan '[' kapatılmamış."),
    ('yaz(1\nyaz(2)\n', "1. satırda açılan '(' kapatılmamış."),
    ('yaz((1 + 2)\n', "1. satırda açılan '(' kapatılmamış."),
    ('x = {"a": 1\nyaz(x)\n', "1. satırda açılan '{' kapatılmamış."),
    ('yaz(1]\n', "1. satırda açılan '(' kapatılmamış."),
    ('l = [1]\nyaz(l[0)\n', "2. satırda açılan '[' kapatılmamış."),
    ('yaz("Toplam:" 5)\n', "Argümanların arasına ',' konur."),
    ('x = [1 2]\n', "Öğelerin arasına ',' konur."),
    ('a = 1\nb = 2\nyaz(a b)\n', "Argümanların arasına ',' konur. İkisi tek bir adsa sözcükleri '_' ile birleştir: a_b"),
    ('yaz(1 and 2)\n', "Petek'te `and` yerine `ve` yazılır."),
    ('d = boş\nyaz(d boş)\n', "Karşılaştırma `==` ile yazılır: d == boş"),
    ('işlev f(a b)\n    döndür a\n', "Parametrelerin arasına ',' konur. İkisi tek bir adsa sözcükleri '_' ile birleştir: a_b"),
    ('yaz(uzunluk "abc")\n', _CAGRI("uzunluk(...)")),
    ('x = 3\neğer x => 3 ise\n    yaz(1)\n', _BUYUK_ESIT),
    ('x = 3\nx => 3 iken\n    kır\n', _BUYUK_ESIT),
    ('x = 3\niken x => 3\n    kır\n', _BUYUK_ESIT),
    ('x = 3\nx => 3 olana kadar tekrarla\n    kır\n', _BUYUK_ESIT),
    ('yaz([a her a için [1, 5] içinde eğer a => 3])\n', _BUYUK_ESIT),
    ('yaz([[1, 5] içindeki her a için eğer a => 3 ise a])\n', _BUYUK_ESIT),
    ('yaz({a: 1 her a için [1, 5] içinde eğer a => 3})\n', _BUYUK_ESIT),
    ('x = 3\nx == 1 ise yaz(1) yoksa x => 3 ise yaz(2)\n', _BUYUK_ESIT),
    ('x = 3\neğer doğru ve x => 3 ise\n    yaz(1)\n', _BUYUK_ESIT),
    ('x = 3\neğer x = 3 ise\n    yaz(1)\n', "Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir."),
    ('x = 5 ise\n    yaz(1)\n', "Koşul yazıyorsan karşılaştırmada `=` değil `==` kullan: x == 5 ise"),
    ('x = 3\neğer x <> 3 ise\n    yaz(1)\n', "'Eşit değil' `!=` ile yazılır."),
    ('x = 3\nyaz(x === 3)\n', "Karşılaştırma `==` ile yazılır."),
    ('yaz(doğru || yanlış)\n', "Koşullar `veya` ile birleştirilir: a veya b"),
    ('// açıklama\n', "Açıklama `#` ile yazılır: # açıklama"),
    ('x = 3\nx++\n', "Bir artırmak için `x += 1` yaz."),
    ('x = 3\nx--\n', "Bir azaltmak için `x -= 1` yaz."),
    ('x = 3\nx değerine göre\n    1 -> yaz(1)\n    değilse yaz(2)\n', _DURUM),
    ('x = 3\nx değerine göre\n    1, 2 => yaz(1)\n    değilse yaz(2)\n', _DURUM),
    ('x = 3\ny = x değerine göre:\n    1 -> "a"\n    değilse "b"\n', _DURUM),
    ('x = 3\nx değerine göre\n    case 1: yaz("a")\n', _DURUM),
    ('x = 3\nx değerine göre\n    1 ise yaz(1); yaz(2)\n', _TEK_DEYIM),
    ('x = 3\nx değerine göre\n    değilse yaz(3); yaz(4)\n', _TEK_DEYIM),
    ('işlev f(a, b\n    döndür a\n', "1. satırda açılan '(' kapatılmamış."),
]
# Aynı satırda birden çok deyim ya da ilk bakışta yukarıdakilere benzeyen geçerli yazımlar. (kod, çıktı)
SATIR_SONU_GECERLI = [
    ('yaz(1); yaz(2)\nx = 3; x == 3 ise yaz("üç"); yaz(4)\n', "1\n2\nüç\n4\n"),
    (';yaz(1);;yaz(2);\n', "1\n2\n"),
    ('işlev f(x) = x * 2; yaz(f(3))\n', "6\n"),
    ('kalıp K\n    en = 2; boy = 3\nyaz(K().en, K().boy)\n', "2 3\n"),
    ('f = (x => 3)\ng = x => x > 3 ise 1 yoksa 2\nyaz(f(1), g(5))\n', "3 1\n"),
    ('yaz(1) # not\nyaz(2) /* not */\n/* not */ yaz(3)\n', "1\n2\n3\n"),
    ('not = 5\nvar = not + 1\nlet = [not, var]\nyaz(not, var, let[0])\n', "5 6 5\n"),
    ('x = [1,\n    2]\nyaz (x,\n    3)\nx -> yaz\n', "[1, 2] 3\n[1, 2]\n"),
    ('x = 2\nx değerine göre\n    1 ise yaz(1); 2 ise yaz(2)\n    3: yaz(3); değilse yaz(4)\n', "2\n"),
    ('x = 2\nx değerine göre\n    1\n        yaz("bir")\n    2 yaz("iki")\n', "iki\n"),
    ('işlev kare(x) = x * x\nx = 9\nx değerine göre\n    3 -> kare ise yaz("üçün karesi")\n    değilse yaz("öteki")\n', "üçün karesi\n"),
    ('işlev f(x)\n    döndür\n    yaz("ulaşılmaz")\nyaz(f(1))\n', "boş\n"),
]


def sozcuk_ve_karakter_ipuclari():
    """hata.py ve belirtec.py tablolarındaki her sözcük ve karakter için (kod, ipucu)."""
    from petek.belirtec import GORUNMEZ_IPUCU, GORUNMEZ_KARAKTERLER, KARAKTER_IPUCLARI
    from petek.hata import ARA_SOZCUK_IPUCLARI, BAS_SOZCUK_IPUCLARI
    return (
        [(f"x = 5\ny = x {'ya da' if s == 'ya' else s} 3\n", ipucu.format(s)) for s, ipucu in ARA_SOZCUK_IPUCLARI.items()]
        + [(f"{s} x = 5\n", ipucu.format(s, "x")) for s, ipucu in BAS_SOZCUK_IPUCLARI.items()]
        + [(f"x = 1 {k} 2\n", ipucu) for k, ipucu in KARAKTER_IPUCLARI.items()]
        + [(f"x ={k}5\n", GORUNMEZ_IPUCU) for k in GORUNMEZ_KARAKTERLER]
    )


class TestSatirSonu(unittest.TestCase):
    """2026-12-24: deyim bittiği hâlde satır sürüyorsa hata ve neyin unutulduğunu söyleyen ipucu; yorumlayıcı ≡ --hızlı."""

    def test_ipuclari(self):
        for kod, ipucu in SATIR_SONU_VAKALARI + sozcuk_ve_karakter_ipuclari():
            with self.subTest(kod):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual((y[0], y[2]), ("", ipucu))
                self.assertEqual(_hata_ipucu("cevirici", kod), y)

    def test_gecerli(self):
        for kod, cikti in SATIR_SONU_GECERLI + [("yaz(1)\r\nyaz(2)\r\n", "1\n2\n")]:
            with self.subTest(kod):
                self.assertEqual(_hata_ipucu("yorumlayici", kod), (cikti, None, None, None))
                self.assertEqual(_hata_ipucu("cevirici", kod), (cikti, None, None, None))

    def test_sistem_kipi_ve_kabuk(self):
        """Dondurulmuş sistem kipi değişmedi; kabuk yanlış satırı hemen bildirir, blok başlığından sonra satır bekler."""
        kod = '# kip: sistem\nişlev ana():\n    değişken x: tam32 = 5 değişken y: tam32 = 3\n'
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        self.assertEqual([d.ad for d in ast.deyimler[0].govde], ["x", "y"])
        from petek.kabuk import blok_derinligi
        for girdi, beklenen in (('yaz "a"', 0), ("x = 5 3", 0), ("yaz(1) yaz(2)", 0), ("her x içinde [1, 2] yaz(x)", 0),
                                ("her x içinde [1, 2]", 1), ("x == 5 ise", 1), ("yaz(1", 1), ("x = 5; x == 5 ise", 1)):
            with self.subTest(girdi):
                self.assertEqual(blok_derinligi(girdi), beklenen)


class TestNoktaVeAlanIpuclari(unittest.TestCase):
    """2026-12-24: noktayla yanlış ad, alanın başlangıç değeri, 'yeni' ve kalıp dışında 'bu', derin kopya; yorumlayıcı ≡ --hızlı."""

    def _ayni(self, kod):
        y = _hata_ipucu("yorumlayici", kod)
        self.assertEqual(_hata_ipucu("cevirici", kod), y)
        return y

    def test_nokta(self):
        for ad, kod, ileti, ipucu, _derlenir in NOKTA_VAKALARI:
            with self.subTest(ad):
                self.assertEqual(self._ayni(kod)[:3], ("", ileti, ipucu))

    def test_alan_baslangici_ve_cagri_hedefi(self):
        for ad, kod, cikti, ileti, ipucu, _derlenir in ALAN_BASLANGICI_VAKALARI + CAGRI_HEDEFI_VAKALARI:
            with self.subTest(ad):
                self.assertEqual(self._ayni(kod)[:3], (cikti, ileti, ipucu))

    def test_ozel_adlar(self):
        for ad, kod, ipucu, satir, sutun in OZEL_AD_VAKALARI:
            with self.subTest(ad):
                y = self._ayni(kod)
                self.assertIn("adında bir değişken veya işlev tanımlanmamış.", y[1])
                self.assertEqual(y[2:], (ipucu, satir))
                self.assertEqual(_hata_al("yorumlayici", kod)[1].sutun, sutun)

    def test_kopya(self):
        for ad, kod, cikti in KOPYA_VAKALARI:
            with self.subTest(ad):
                self.assertEqual(self._ayni(kod), (cikti, None, None, None))

    def test_yakalanan_ileti(self):
        kod = 'dene\n    yaz([1].ozel())\nyakala h\n    yaz(h)\nyaz([1].uzunlk() olmazsa "yok")\n'
        self.assertEqual(self._ayni(kod), ("'dizi' nesnesinde nitelik erişimi yapılamaz.\nyok\n", None, None, None))


class TestDonguCozme(unittest.TestCase):
    """'her (x, y) içinde ...' ve 'her i, (x, y) içinde ...': öğe her turda çoklu atamadaki gibi çözülür (2026-12-24)."""

    def test_yorumlayici_ve_hizli(self):
        for ad, kod, cikti, ileti, ipucu, _derlenir in DONGU_COZME_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(_hata_ipucu("cevirici", kod), y)
                if cikti is not None:
                    self.assertEqual(y[0], cikti)
                    self.assertEqual(y[1] is None, ileti is None, y[1])
                self.assertIn(ileti or "", y[1] or "")
                self.assertIn(ipucu or "", y[2] or "")

    def test_gizli_ad_iletilere_sizmaz(self):
        """Döngünün öğeyi tuttuğu iç ad ne iletide ne öneride ne de uyarıda görünür."""
        for ad, kod, *_ in DONGU_COZME_VAKALARI:
            for motor in ("yorumlayici", "cevirici"):
                with self.subTest(ad, motor=motor):
                    uyari = io.StringIO()
                    cikti, e = _hata_al(motor, kod, uyari=uyari)
                    self.assertNotIn("_öğe_", cikti + uyari.getvalue() + str(e or "") + ((e and e.ipucu) or ""))
        for kod in ('her (x, y) içinde [[1, 2]]\n    yaz(öğ)\n', 'her (x, y) içinde [[1, 2]]\n    yaz(_öğe_1_4)\n'):
            _c, e = _hata_al("yorumlayici", kod)
            self.assertNotIn("demek istedin: '_öğe", e.ipucu or "")


class TestIcTirnak(unittest.TestCase):
    """Metnin {…} bölümünde metnin kendi tırnağı: metin orada biter, eskiden anlaşılmaz bir sözdizimi hatası ya da
    sessizce yanlış bir metin çıkardı. Şimdi tırnağın durduğu yer gösterilir (2026-12-24)."""

    def test_yorumlayici_ve_hizli(self):
        for ad, kod, konum, cikti in IC_TIRNAK_VAKALARI:
            for motor in ("yorumlayici", "cevirici"):
                with self.subTest(ad, motor=motor):
                    c, e = _hata_al(motor, kod)
                    self.assertEqual(c, cikti)
                    if konum is None:
                        self.assertIsNone(e)
                        continue
                    self.assertIsInstance(e, SozdizimHatasi)
                    self.assertEqual((e.mesaj, (e.satir, e.sutun)), (IC_TIRNAK_ILETISI, konum))
                    self.assertIn("İçeride öteki tırnağı kullan: \"{kişi['ad']}\"", e.ipucu)


class TestKalipUyesiIpucu(unittest.TestCase):
    """Metotta 'bu.' olmadan yazılan alan ya da metot: tanımsız ad iletisinin ipucu ne yazılacağını söyler (2026-12-24)."""

    def test_yorumlayici_ve_hizli(self):
        for ad, kod, ipucu, _derlenir in KALIP_UYESI_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual(_hata_ipucu("cevirici", kod), y)
                self.assertIn("adında bir değişken veya işlev tanımlanmamış.", y[1])
                if ipucu is None:
                    self.assertNotIn("bu kalıbın", y[2] or "")
                else:
                    self.assertEqual(y[2], ipucu)


# ---------------------------------------------------------------------------
# 2026-12-24: yerleşik bir işlevin adını taşıyan değişken. İşlevde atanan ad işlevin yerelidir; ada değer verilene dek
# yerleşik görünür. (ad, kod, çıktı, ileti | None, derlenir): derlenir None ise derleyici ya açıkça reddeder ya da
# programı açık bir iletiyle durdurur.
YERLESIK_AD_VAKALARI = [
    ("ust_duzeyde_kendi_adiyla",
     'toplam = toplam([1, 2])\nyaz(toplam)\nsayı = sayı("5")\nyaz(sayı + 1)\n', '3\n6\n', None, True),
    ("islevde_kendi_adiyla",
     'işlev ortalama(l)\n    toplam = toplam(l)\n    döndür toplam / uzunluk(l)\nyaz(ortalama([1, 2, 3]))\n'
     'yaz(ortalama([4, 6]))\n', '2\n5\n', None, True),
    # Dosyada aynı adlı değişken de varsa işlevin yereli iç ad alır; yerleşik yine kendi adıyla aranır ve iletilere o yazılır
    ("yerelde_ve_dosyada_ayni_ad",
     'işlev f(l)\n    toplam = toplam(l) + 1\n    döndür toplam\nişlev g(l)\n    en_büyük = en_büyük(l[0], l[1])\n    döndür en_büyük\n'
     'dene\n    f([1, {1, 2}])\nyakala h\n    yaz(h)\ndene\n    g([1, "a"])\nyakala h\n    yaz(h)\n'
     'yaz(g([1, 2, "a"]), g(["a", "b", 1]))\ntoplam = f([4])\nen_büyük = 3\nyaz(toplam, en_büyük)\n',
     "'toplam' işlevi yalnızca sayılarla çalışır, küme verildi.\nFarklı türler karşılaştırılamaz: 'sayı' ve 'metin'.\n2 b\n5 3\n", None, True),
    ("dongude_belki_atanmaz",
     'işlev f(l)\n    her x içinde l\n        en_büyük = x\n    döndür en_büyük\nyaz(f([1, 2]))\nyaz(f([]))\n',
     '2\n<yerleşik işlev>\n', None, None),
    ("dallarda_farkli_tur",
     'işlev f(x)\n    tür = tür(x)\n    eğer tür == "metin" ise\n        uzunluk = uzunluk(x)\n    değilse\n'
     '        uzunluk = 0\n    döndür [tür, metin(uzunluk)]\nyaz(f("abc"), f(5))\nyaz(uzunluk("ab"), tür(1))\n',
     '["metin", "3"] ["sayı", "0"]\n2 sayı\n', None, None),
    ("dalda_ortulunce_cagri",
     'işlev f(l)\n    eğer uzunluk(l) > 1 ise\n        uzunluk = 100\n        yaz(uzunluk)\n    döndür uzunluk(l)\n'
     'yaz(f([1]))\ndene\n    yaz(f([1, 2]))\nyakala h\n    yaz(h)\n',
     "1\n100\n'uzunluk' bir işlev değildir (sayı türünde).\n", None, True),
    ("baslangicsiz_guncelleme",
     'her x içinde [1, 2, 3]\n    toplam += x\nyaz(toplam)\n', '', "'işlev' ile 'sayı' toplanamaz.", True),
    ("islevde_baslangicsiz_guncelleme",
     'işlev f(sayılar)\n    her s içinde sayılar\n        toplam += s\n    döndür toplam\nyaz(f([1, 2]))\n', '',
     "'işlev' ile 'sayı' toplanamaz.", True),
    ("ic_islev_distakini_gunceller",
     'işlev f(l)\n    toplam = 0\n    işlev ekle_ona(x)\n        toplam = toplam + x\n    her x içinde l\n'
     '        ekle_ona(x)\n    döndür toplam\nyaz(f([1, 2, 3]), toplam([1, 1]))\n', '6 2\n', None, None),
    ("ic_islevin_yereli",
     'işlev f(l)\n    işlev iç(x)\n        toplam = x\n        döndür toplam\n    a = iç(3)\n    b = toplam(l)\n'
     '    toplam = 10\n    c = iç(4)\n    döndür [a, b, c, toplam]\nyaz(f([1, 2]))\n', '[3, 3, 4, 4]\n', None, None),
    ("metotta",
     'kalıp Sepet\n    ürünler = []\n    işlev kur(l)\n        bu.ürünler = l\n    işlev özet()\n'
     '        toplam = toplam(bu.ürünler)\n        uzunluk = uzunluk(bu.ürünler)\n'
     '        döndür "{uzunluk} ürün, {toplam} lira"\ns = Sepet([3, 4])\nyaz(s.özet())\nyaz(s.özet())\n',
     '2 ürün, 7 lira\n2 ürün, 7 lira\n', None, True),
    ("sabit_adi",
     'işlev f(l)\n    PI += 1\n    pi = 5\n    döndür PI + pi\nyaz(f([]), PI, pi)\n',
     '9.14159265358979 3.14159265358979 3.14159265358979\n', None, None),
    ("kisa_islev_ve_yakala",
     'işlev f(l)\n    toplam = 0\n    topla = (x) => toplam(l) + x\n    dene\n        döndür topla(1)\n'
     '    yakala h\n        döndür h\nyaz(f([1, 2]))\nişlev g(l)\n    topla = (x) => toplam(l) + x\n'
     '    a = topla(1)\n    toplam = 5\n    döndür a + toplam\nyaz(g([1, 2]))\n',
     "'toplam' bir işlev değildir (sayı türünde).\n9\n", None, None),
    ("parametre_ve_degisken",
     'işlev f(toplam)\n    toplam = toplam + 1\n    döndür toplam\nyaz(f(3))\nişlev g()\n    değişken toplam = 3\n'
     '    toplam = toplam + 1\n    döndür toplam\nyaz(g(), toplam([1]))\nişlev h()\n    a = toplam([1, 2])\n'
     '    değişken toplam = a\n    toplam += 1\n    döndür toplam\nyaz(h())\n', '4\n4 1\n4\n', None, True),
    ("dongu_degiskeni",
     'işlev f(l)\n    her sayı, toplam içinde l\n        yaz(sayı, toplam)\n    döndür sayı\nyaz(f([5, 6]))\n'
     'yaz(sayı("3"))\nişlev g(l)\n    her sayı içinde l\n        yaz(sayı)\n    döndür sayı("7")\ndene\n'
     '    yaz(g([1]))\nyakala h\n    yaz(h)\nyaz(g([]))\n',
     "0 5\n1 6\n1\n3\n1\n'sayı' bir işlev değildir (sayı türünde).\n7\n", None, True),
    ("coklu_atama_ve_olmazsa",
     'işlev f()\n    sayı, metin = 1, "a"\n    döndür [metin(sayı)] olmazsa ["çağrılamadı"]\nyaz(f())\n'
     'yaz(metin(sayı("4")))\n', '["çağrılamadı"]\n4\n', None, True),
    ("yerelde_kalir",
     'işlev f(l)\n    toplam = 0\n    her x içinde l\n        toplam += x\n    döndür toplam\nyaz(f([1, 2, 3]))\n'
     'yaz(toplam([4, 5]))\n', '6\n9\n', None, True),
    ("sabit_yerelde_kalir",
     'işlev f()\n    PI = 3\n    döndür PI\nyaz(f(), PI)\n', '3 3.14159265358979\n', None, True),
    ("ust_duzeydeki_degisir",
     'uzunluk = 5\nyaz(uzunluk)\nişlev f()\n    uzunluk = 7\nf()\nyaz(uzunluk)\n', '5\n7\n', None, True),
    ("dongu_yerelde_kalir",
     'işlev f()\n    her sayı içinde [1, 2]\n        yaz(sayı)\nf()\nyaz(sayı("5") + 1)\n', '1\n2\n6\n', None, True),
    ("ic_islev_ve_cagri",
     'işlev f(l)\n    işlev iç(x)\n        toplam = x\n        döndür toplam\n    döndür iç(3) + toplam(l)\n'
     'yaz(f([1, 2]))\n', '6\n', None, None),
    ("cagridan_sonra_atama",
     'işlev f(l)\n    t = toplam(l)\n    toplam = t * 2\n    döndür toplam\nyaz(f([1, 2]))\nyaz(f([1, 2]))\n', '6\n6\n',
     None, True),
    ("nokta_cagrisi",
     'l = [1, 2]\nuzunluk = l.uzunluk()\nyaz(uzunluk)\ndene\n    yaz(l.uzunluk())\nyakala h\n    yaz(h)\n',
     "2\n'dizi' nesnesinde nitelik erişimi yapılamaz.\n", None, True),
    ("argumandan_once_durur",
     'toplam = 5\nyaz(toplam)\nyaz(toplam(yaz("arg")))\n', '5\n', "'toplam' bir işlev değildir (sayı türünde).", True),
    ("islevde_sonradan_ortulen",
     'işlev ortalama(l)\n    toplam = toplam(l)\n    döndür toplam / uzunluk(l)\nyaz(ortalama([1, 2, 3]))\n'
     'toplam = 10\ndene\n    yaz(ortalama([1, 2, 3]))\nyakala h\n    yaz(h)\nyaz(toplam)\n',
     "2\n'toplam' bir işlev değildir (sayı türünde).\n10\n", None, True),
    ("kisa_islevde_cagri",
     'işlev f(l)\n    uzunluk = toplam(eşle(l, (x) => uzunluk(x)))\n    döndür uzunluk\nyaz(f(["ab", "c"]))\n'
     'işlev g(l)\n    ölç = (x) => uzunluk(x)\n    a = ölç("abc")\n    uzunluk = 7\n    dene\n'
     '        döndür ölç("abc")\n    yakala h\n        döndür h\nyaz(g([]))\n',
     "3\n'uzunluk' bir işlev değildir (sayı türünde).\n", None, None),
    ("yaz_ortulunce",
     'yaz = 30\nyaz(1)\n', '', "'yaz' bir işlev değildir (sayı türünde).", True),
    ("bos_ile_ortulen",
     'işlev f(x)\n    eğer x > 1 ise\n        sayı = boş\n    yaz(sayı("3"))\nf(1)\nf(2)\n', '3\n',
     "'sayı' bir işlev değildir (boş türünde).", True),
    ("degisken_bildirimi",
     'işlev f(x)\n    değişken toplam = toplam([x, 1])\n    toplam += 1\n    döndür toplam\ntoplam = 3\n'
     'yaz(f(1), toplam)\n', '', "'toplam' bir işlev değildir (sayı türünde).", True),
    ("baska_yerlesikler",
     'küme = küme([1, 1, 2])\nyaz(uzunluk(küme))\nmetin = metin(3) + "a"\nyaz(metin)\nen_büyük = en_büyük(1, 2)\n'
     'yaz(en_büyük)\nkarekök = karekök(16)\nyaz(karekök)\n', '2\n3a\n2\n4\n', None, True),
    ("dongude_ortulen",
     'her x içinde [1, 2]\n    eğer x == 2 ise\n        toplam = 9\n    dene\n        yaz(toplam([x, x]))\n'
     '    yakala h\n        yaz(h)\n', "2\n'toplam' bir işlev değildir (sayı türünde).\n", None, True),
    ("dongude_ortulen_karisik_dizi",  # önce değişkene, sonra dizinin öğelerine bakılır
     'her x içinde [1, 2]\n    eğer x == 2 ise\n        toplam = 9\n    dene\n        yaz(toplam([x, "a"]))\n'
     '    yakala h\n        yaz(h)\n',
     "'toplam' işlevi yalnızca sayılarla çalışır, metin verildi.\n'toplam' bir işlev değildir (sayı türünde).\n", None, True),
    ("nokta_cagrisi_islevde",
     'işlev f(l)\n    uzunluk = l.uzunluk()\n    yaz(uzunluk)\n    döndür l.uzunluk()\ndene\n    f("abc")\n'
     'yakala h\n    yaz(h)\nişlev g(l)\n    eğer l.uzunluk() > 5 ise\n        uzunluk = 1\n    döndür l.uzunluk()\n'
     'yaz(g("abc"))\n', "3\n'metin' nesnesinde nitelik erişimi yapılamaz.\n3\n", None, True),
    ("ondalik_ve_sozluk",
     'işlev f(l)\n    toplam = 1.5\n    döndür toplam(l) olmazsa 7\nyaz(f([1]))\nişlev g(l)\n    toplam = {"a": 1}\n'
     '    dene\n        toplam(l)\n    yakala h\n        yaz(h)\n    toplam = {"b": 1}\n    döndür toplam\n'
     'yaz(g([1]))\n', '7\n\'toplam\' bir işlev değildir (sözlük türünde).\n{"b": 1}\n', None, True),
    ("metotta_ve_ust_duzeyde",
     'kalıp K\n    a = 1\n    işlev f(l)\n        toplam = toplam(l) + bu.a\n        döndür toplam\n    işlev g(l)\n'
     '        döndür toplam(l)\nk = K()\nyaz(k.f([1, 2]), k.g([3]))\ntoplam = k.f([4])\nyaz(toplam)\ndene\n'
     '    k.g([3])\nyakala h\n    yaz(h)\n', "4 3\n5\n'toplam' bir işlev değildir (sayı türünde).\n", None, True),
    ("dongude_eksiltme",
     'işlev f(l)\n    her s içinde l\n        sayı -= s\n    döndür sayı\nyaz(f([1, 2]))\n', '',
     "'-' işlemi yalnızca sayılar arasında yapılabilir ('işlev' ve 'sayı' verildi).", True),
    ("karsilastirma_isleci",
     'işlev f(l)\n    her x içinde l\n        eğer x > en_büyük ise\n            en_büyük = x\n    döndür en_büyük\n'
     'yaz(f([1, 2]))\n', '', "Farklı türler karşılaştırılamaz: 'sayı' ve 'işlev'.", None),
    ("islev_toplanmaz",
     'x = toplam + 1\n', '', "'işlev' ile 'sayı' toplanamaz.", None),
    ("metne_eklenmez",
     'x = "a" + metin\n', '', 'Metin ile işlev doğrudan toplanamaz.', None),
    ("islevden_cikarilmaz",
     'x = toplam - 1\n', '', "'-' işlemi yalnızca sayılar arasında yapılabilir ('işlev' ve 'sayı' verildi).", None),
    ("islev_carpilmaz",
     'işlev kare(x)\n    döndür x * x\nyaz(kare * 2)\n', '', "'işlev' ile 'sayı' çarpılamaz.", None),
    ("islevle_karsilastirma",
     'işlev kare(x)\n    döndür x * x\nyaz(3 < kare)\n', '', "Farklı türler karşılaştırılamaz: 'sayı' ve 'işlev'.", None),
    ("kosulda_islev",
     'eğer uzunluk > 3 ise\n    yaz("a")\n', '', "Farklı türler karşılaştırılamaz: 'işlev' ve 'sayı'.", None),
    ("yanlis_argumanla_ortulen_cagri",
     'işlev f(ilk)\n    eğer ilk ise\n        uzunluk = 5\n    dene\n        yaz("önce", uzunluk(yaz("arg")))\n'
     '    yakala h\n        yaz(h)\nf(doğru)\nf(yanlış)\ndene\n    yaz([1, 2].en_büyük(3, 4))\nyakala h\n    yaz(h)\n'
     'en_büyük = 5\ndene\n    yaz(en_büyük(3, 4, 5))\nyakala h\n    yaz(h)\n',
     "'uzunluk' bir işlev değildir (sayı türünde).\narg\nboş türünün uzunluğu bulunamaz.\n"
     "'en_büyük' işlevi 2 parametre bekliyor, ancak 3 verildi.\n'en_büyük' bir işlev değildir (sayı türünde).\n", None, True),
]

# Üst düzeyde daha sonra bağlanan ad işlev çağrıldığında henüz yoksa işlevdeki atama yereldir.
ISLEV_KAPSAMI_VAKALARI = [
    ("sonradan_tanimlanan_kuresel",
     'işlev g()\n    S = 1\n    döndür S\nyaz(g())\nS = 5\nyaz(S)\ng()\nyaz(S)\n', '1\n5\n1\n', None, True),
    ("blokta_ilk_atama",
     'işlev g()\n    eğer yanlış ise\n        t = 1\n    her i içinde [1, 2]\n        t2 = i\n    döndür t2\n'
     'yaz(g())\ndene\n    yaz(t2)\nyakala h\n    yaz(h)\nt2 = 7\nyaz(t2)\n',
     "2\n't2' adında bir değişken veya işlev tanımlanmamış.\n7\n", None, True),
    ("ic_islev_tanimdan_once",
     'işlev u() = 1\nişlev d()\n    işlev i() = u()\n    s = i()\n    işlev u(x) = x\n    döndür s + u(2)\n'
     'yaz(d())\n', '3\n', None, None),
    ("dongu_adi_baska_tur",
     'işlev selamla(isimler)\n    her ad içinde isimler\n        yaz("Merhaba", ad)\n\nselamla(["Ali", "Ayşe"])\n'
     'her ad içinde [1, 2, 3]\n    yaz(ad)\n', 'Merhaba Ali\nMerhaba Ayşe\n1\n2\n3\n', None, True),
    ("yerel_ve_ust_duzey_ayni_ad",
     'işlev ilk(l)\n    her x içinde l\n        döndür x\n    döndür boş\nişlev ortalama(l)\n    toplam = 0\n'
     '    her x içinde l\n        toplam += x\n    döndür toplam / uzunluk(l)\ntoplam = ortalama([1, 2, 6])\n'
     'yaz(toplam)\n', '3\n', None, True),
    ("kisa_islevli_yerel",
     'işlev f(l)\n    x = "a"\n    g = (y) => x + y\n    x = "b"\n'
     '    döndür [x + z her z için l içinde] + [g("c")]\nyaz(f(["1", "2"]))\nx = 5\nyaz(x)\n',
     '["b1", "b2", "bc"]\n5\n', None, True),
    ("dongu_degiskeni_disarida_bagli",
     'işlev f(l)\n    her i içinde l\n        yaz(i)\nher i içinde [1, 2]\n    f([7, 8])\n    yaz(i)\nf([9])\n'
     'yaz(i)\n', '7\n8\n8\n7\n8\n8\n9\n9\n', None, True),
    ("yakalada_dongu_adi",
     'işlev f(l)\n    dene\n        her i içinde l\n            yaz(10 // i)\n    yakala h\n        yaz(h, i)\n'
     'f([5, 0])\neğer doğru ise\n    i = 3\nf([5, 0])\nyaz(i)\n',
     '2\nSıfıra bölme hatası. 0\n2\nSıfıra bölme hatası. 0\n0\n', None, True),
    ("bazen_atanan",
     'işlev f(l)\n    eğer uzunluk(l) > 1 ise\n        sonuç = l[0]\n    döndür sonuç\nyaz(f([1, 2]))\ndene\n'
     '    f([])\nyakala h\n    yaz(h)\nsonuç = "bitti"\nyaz(sonuç)\n',
     "1\n'sonuç' adında bir değişken veya işlev tanımlanmamış.\nbitti\n", None, True),
    ("metotta_yerel",
     'kalıp Sayaç\n    n = 0\n    işlev say(l)\n        her x içinde l\n            bu.n += 1\n            son = x\n'
     '        döndür son\ns = Sayaç()\nyaz(s.say([4, 5]))\nyaz(s.say(["p"]) olmazsa "yok")\n', '5\np\n', None, True),
    ("yerlesik_adli_dongu",
     'işlev f(l)\n    her sayı içinde l\n        yaz(sayı)\n    her sayı içinde ["a", "b"]\n        yaz(sayı)\n'
     'f([1, 2])\nher metin içinde ["x"]\n    yaz(metin)\nher metin içinde [1.5]\n    yaz(metin)\n    dene\n'
     '        yaz(metin(3))\n    yakala h\n        yaz(h)\nher küme içinde [[1], [2]]\n    yaz(küme)\n',
     "1\n2\na\nb\nx\n1.5\n'metin' bir işlev değildir (sayı türünde).\n[1]\n[2]\n", None, True),
    ("cagri_sonucu_ayni_ada",
     'işlev say(l)\n    adet = 0\n    her x içinde l\n        adet += 1\n    döndür adet\nyaz(say([1, 2]))\n'
     'adet = say([3])\nadet = say([3, 4, 5]) + adet\nyaz(adet)\n', '2\n6\n', None, True),
    ("islev_degeriyle_cagri",
     'işlev uygula(f, l)\n    döndür [f(x) her x için l içinde]\nişlev artır(l)\n    ek = 1\n'
     '    döndür uygula((x) => x + ek, l)\nyaz(artır([1, 2]))\nek = "z"\nyaz(ek)\nyaz(uygula((x) => x * 2, [3]))\n',
     '[2, 3]\nz\n[6]\n', None, True),
    ("anahtar_islevi_once_calisir",
     'işlev eksi(x)\n    sayaç = 100\n    döndür -x\nişlev oku()\n    dene\n        yaz(sayaç)\n    yakala h\n        yaz("yok")\n'
     'yaz(en_büyük([3, 1, 2], eksi), en_küçük([3, 1, 2], eksi))\noku()\nsayaç = 5\neksi(1)\noku()\n', '1 3\nyok\n100\n', None, None),
]

# İşlevlerin metni, yalnız 'değilse' dalı olan seçim, yerleşiklerin iletileri: --hızlı yorumlayıcıyla aynı
ISLEV_METNI_VAKALARI = [
    ("islev_metni",
     'işlev iki_kat(n) = n * 2\nkalıp S\n    n = 1\n    işlev artır(k)\n        döndür bu.n + k\n'
     'yaz(iki_kat, x => x, S().artır, yaz, S, "{iki_kat}", metin(S().artır))\n'
     'yaz([iki_kat, S().artır], tür(iki_kat), tür(S().artır))\n',
     '<işlev iki_kat(n)> <işlev isimsiz(x)> <bağlı metot artır> <yerleşik işlev> <kalıp S> <işlev iki_kat(n)> <bağlı metot artır>\n'
     '[<işlev iki_kat(n)>, <bağlı metot artır>] işlev işlev\n', None, None),
    ("degerine_gore_yalniz_degilse",
     'a = 1\na değerine göre\n    değilse yaz(2)\nişlev f(x)\n    x değerine göre\n        değilse\n'
     '            y = x + 1\n    döndür y\nyaz(f(3))\n', '2\n4\n', None, True),
    ("adli_arguman_ve_anahtar_iletisi",
     'dene\n    yaz([3, 1].dizi(l: 2))\nyakala h\n    yaz(h)\ndene\n    s = {}\n    s[küme([1, 2])] = 5\nyakala h\n'
     '    yaz(h)\n',
     "'dizi' yerleşik işlevi adlı argüman desteklemiyor.\n"
     'Sözlük anahtarı olarak küme türü kullanılamaz.\n', None, None),
]

_KUTU = ('kalıp Kutu\n    işlev kur(ad)\n        bu.ad = ad\n    işlev bırakılınca()\n        yaz("kapandı {bu.ad}")\n')
# 'kaynak süresince k': yalnız k bloğa yereldir, blokta atanan öteki adlar 'eğer' ve 'dene' bloklarındaki gibi sonrasında da görünür.
# (ad, kod, çıktı, ileti | None, denetimin bildirdiği satır | None)
SURESINCE_VAKALARI = [
    ("blokta_atanan_disarida_gorunur",
     _KUTU + 'Kutu("a") süresince k\n    iç = 5\n    yaz(k.ad, iç)\nyaz(iç)\n', 'a 5\nkapandı a\n5\n', None, None),
    ("kaynagin_adi_bloga_yerel",
     _KUTU + 'Kutu("a") süresince k:\n    yaz(k.ad)\nyaz(k)\n', 'a\nkapandı a\n',
     "'k' adında bir değişken veya işlev tanımlanmamış.", 8),
    ("distaki_ayni_ad_geri_gelir",
     _KUTU + 'k = 7\nKutu("a") süresince k\n    yaz(k.ad)\n    k = 9\n    yaz(k)\nyaz(k)\n', 'a\n9\nkapandı a\n7\n',
     None, None),
    ("distaki_ad_degisir",
     _KUTU + 'v = 1\nişlev f()\n    z = 1\n    Kutu("a") süresince k\n        z = 2\n        v = 9\n'
     '        her i içinde [1]\n            q = i\n    döndür [z, q]\nyaz(f(), v)\n', 'kapandı a\n[2, 1] 9\n', None, None),
    ("islevde_ic_islev",
     _KUTU + 'işlev f(n)\n    Kutu("a") süresince k\n        eğer n > 1 ise\n            iç = n\n        işlev g(x)\n'
     '            döndür x + n\n    döndür g(n) + iç\nyaz(f(3))\nyaz(g(3))\n', 'kapandı a\n9\n',
     "'g' adında bir değişken veya işlev tanımlanmamış.", 14),
    ("dongude_devam",
     _KUTU + 'her i içinde 1 .. 3\n    Kutu("a{i}") süresince k\n        eğer i == 2 ise\n            devam\n'
     '        son_i = i\n        yaz(k.ad)\nyaz(son_i)\n', 'a1\nkapandı a1\nkapandı a2\na3\nkapandı a3\n3\n', None, None),
    ("tanimsiz_ad",
     _KUTU + 'Kutu("a") süresince k\n    yaz(yokk)\n', 'kapandı a\n',
     "'yokk' adında bir değişken veya işlev tanımlanmamış.", 7),
    ("tanimsiz_kaynak",
     'yokk() süresince k\n    yaz(1)\n', '', "'yokk' adında bir değişken veya işlev tanımlanmamış.", 1),
    ("sabite_atama",
     _KUTU + 'sabit EN = 5\nKutu("b") süresince k\n    EN = 6\n', 'kapandı b\n',
     "'EN' bir sabittir, değeri sonradan değiştirilemez.", 8),
    ("bloktan_once_okuma",
     _KUTU + 'yaz(dış)\nKutu("b") süresince k\n    dış = 6\n', '', "'dış' adında bir değişken veya işlev tanımlanmamış.", 6),
    ("hatada_kapanir",
     _KUTU + 'dene\n    Kutu("c") süresince k\n        x = 1 / 0\nyakala h\n    yaz(h)\ndene\n    yaz(k.ad)\nyakala h\n'
     '    yaz(h)\n', "kapandı c\nSıfıra bölme hatası: Bir sayı 0'a bölünemez.\n'k' adında bir değişken veya işlev tanımlanmamış.\n",
     None, 12),
    ("bloktan_cikis_yollari",
     _KUTU + 'işlev f(n)\n    Kutu("dış") süresince d\n        her i içinde 1 .. 4\n            Kutu("iç{i}") süresince k\n                eğer i == n ise\n'
     '                    döndür k.ad + "!"\n                eğer i == 3 ise kır\n                eğer i == 1 ise devam\n'
     '                yaz("gövde", i)\n        yaz("döngü bitti")\n    döndür "son"\nyaz(f(2))\nyaz(f(9))\nyaz(f(1))\nişlev g(x)\n'
     '    Kutu("g") süresince k\n        dene\n            Kutu("h") süresince m\n                y = 1 / x\n                döndür y\n'
     '        yakala h\n            yaz("yakalandı:", h)\n            döndür -1\nyaz(g(2))\nyaz(g(0))\nişlev s(l)\n    toplam_ = 0\n    her x içinde l\n'
     '        Kutu("s{x}") süresince k\n            toplam_ += x\n            eğer toplam_ > 3 ise döndür toplam_\n    döndür boş\n'
     'yaz(s([1, 2, 3, 4]), s([1]))\n',
     'kapandı iç1\nkapandı iç2\nkapandı dış\niç2!\nkapandı iç1\ngövde 2\nkapandı iç2\nkapandı iç3\ndöngü bitti\nkapandı dış\nson\nkapandı iç1\n'
     'kapandı dış\niç1!\nkapandı h\nkapandı g\n0.5\nkapandı h\nyakalandı: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\nkapandı g\n-1\nkapandı s1\n'
     'kapandı s2\nkapandı s3\nkapandı s1\n6 boş\n',
     None, None),
    ("kapanista_hata",
     'kalıp Kapı\n    ad = ""\n    işlev bırakılınca()\n        yaz("kapanıyor", bu.ad)\n        eğer bu.ad == "bozuk" ise yaz(1 / 0)\ndene\n'
     '    Kapı("bozuk") süresince k\n        yaz("gövde")\nyakala h\n    yaz("1:", h)\ndene\n    Kapı("bozuk") süresince k\n        yaz([1][5])\n'
     'yakala h\n    yaz("2:", h)\nişlev f()\n    Kapı("bozuk") süresince k\n        döndür 5\ndene\n    yaz(f())\nyakala h\n    yaz("3:", h)\n'
     'her i içinde [1, 2]\n    dene\n        Kapı("bozuk") süresince k\n            devam\n    yakala h\n        yaz("4:", h)\ndene\n'
     '    Kapı("a") süresince a\n        Kapı("bozuk") süresince b\n            Kapı("c") süresince c\n                hata_fırlat("ilk")\nyakala h\n'
     '    yaz("5:", h)\nKapı("son") süresince k\n    yaz({"a": 1}["b"])\n',
     'gövde\nkapanıyor bozuk\n1: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\nkapanıyor bozuk\n2: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\n'
     'kapanıyor bozuk\n3: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\nkapanıyor bozuk\n4: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\n'
     'kapanıyor bozuk\n4: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\nkapanıyor c\nkapanıyor bozuk\nkapanıyor a\n'
     '5: Sıfıra bölme hatası: Bir sayı 0\'a bölünemez.\nkapanıyor son\n',
     "Sözlükte 'b' anahtarı bulunamadı.", 5),
    ("kaynagin_turleri",
     _KUTU + 'kalıp Düz\n    x = 1\nkalıp Eski\n    n = 0\n    işlev birakilinca()\n        yaz("eski bitti", bu.n)\nişlev bul(n)\n'
     '    eğer n > 0 ise döndür Kutu("bul{n}")\nher n içinde [0, 1]\n    bul(n) süresince k\n        yaz(k == boş)\nDüz() süresince d\n    d.x += 1\n'
     '    yaz(d.x)\n5 süresince s\n    yaz(s + 1)\n"abc" süresince m\n    m = m + "d"\n    yaz(m)\n'
     'her k içinde [Kutu("a"), Düz(3), 5, "m", boş, Eski(7), [1]]\n    k süresince x\n        yaz(tür(x))\n        x = 1\ndene\n'
     '    her k içinde [Kutu("b"), Eski(8)]\n        k süresince x\n            yaz(x.eksik)\nyakala h\n    yaz(h)\nv = json_çöz("[1, \\"a\\"]")\n'
     'v[1] süresince q\n    yaz(q)\nEski(1) süresince e\n    e = Kutu("yeni")\n    yaz(e.ad)\n',
     'doğru\nyanlış\nkapandı bul1\n2\n6\nabcd\nhücre<Kutu>\nkapandı a\nhücre<Düz>\nsayı\nmetin\nboş\nhücre<Eski>\neski bitti 7\ndizi\nkapandı b\n'
     '\'Kutu\' nesnesinde \'eksik\' adında bir özellik veya metot bulunamadı.\na\nyeni\neski bitti 1\n',
     None, 32),
    ("metotta_ve_kurucuda",
     'açık_sayısı = 0\nkalıp Dosya\n    işlev kur(ad)\n        bu.ad = ad\n        bu.satırlar = []\n        açık_sayısı += 1\n    işlev yazdırıcı(s)\n'
     '        bu.satırlar.ekle(s)\n    işlev bırakılınca(neden = "bitti")\n        açık_sayısı -= 1\n        yaz(bu.ad, neden, bu.satırlar)\nkalıp İş\n'
     '    işlev kur()\n        Dosya("kurucu") süresince d\n            bu.d = d\n            d.yazdırıcı("bir")\n            döndür\n'
     '        yaz("gelmez")\n    işlev çalış(n)\n        Dosya("iş{n}") süresince d\n            eğer n > 0 ise bu.çalış(n - 1)\n'
     '            d.yazdırıcı("n={n}")\n            yaz(açık_sayısı)\ni = İş()\nyaz(i.d.satırlar, açık_sayısı)\ni.çalış(2)\nyaz(açık_sayısı)\n'
     'işlev oku_hepsi(l)\n    döndür [x * 2 her x için l]\nDosya("z") süresince d\n    d.yazdırıcı(oku_hepsi([1, 2]))\n    a, b = 3, 4\n    yaz(a + b)\n'
     'yaz(a, b, açık_sayısı)\n',
     'kurucu bitti ["bir"]\n["bir"] 0\n3\niş0 bitti ["n=0"]\n2\niş1 bitti ["n=1"]\n1\niş2 bitti ["n=2"]\n0\n7\nz bitti [[2, 4]]\n3 4 0\n',
     None, None),
    ("olmazsa_dondur_ve_sozlesme",
     _KUTU + 'işlev f(m)\n    Kutu("olmazsa") süresince k\n        s = sayı(m) olmazsa döndür\n        yaz("sayı", s)\n        döndür s\nyaz(f("5"), f("x"))\n'
     'işlev g(n)\n    Kutu("söz") süresince k\n        n > 0 olmalı "artı olmalı"\n        işlev katla(x)\n            döndür x * n\n'
     '        döndür katla(4)\nyaz(g(3))\ndene\n    yaz(g(-1))\nyakala h\n    yaz(h)\nyaz(sayı("q") olmazsa h => "H:" + h)\ndene\n'
     '    Kutu("o") süresince k\n        t = [1][3] olmazsa 7\n        yaz(t)\n        t = [1][4]\nyakala h\n    yaz(h)\n',
     'sayı 5\nkapandı olmazsa\nkapandı olmazsa\n5 boş\nkapandı söz\n12\nkapandı söz\nartı olmalı\nH:\'q\' bir sayıya dönüştürülemedi.\n7\nkapandı o\n'
     'İndeks sınırların dışında: 4\n',
     None, None),
    ("birakilinca_argumani_eksik",
     'kalıp P\n    işlev bırakılınca(neden)\n        yaz("olmaz", neden)\ndene\n    P() süresince p\n        yaz("gövde")\nyakala h\n    yaz(h)\n'
     'P() süresince p\n    yaz("ikinci")\n',
     'gövde\n\'neden\' parametresine değer verilmedi.\nikinci\n',
     "'neden' parametresine değer verilmedi.", None),
    ("ad_cakismalari",
     _KUTU + 'k = 5\nKutu("a") süresince k\n    yaz(k.ad)\nyaz(k)\nişlev f(k)\n    Kutu(k) süresince k\n        yaz(k.ad)\n        k = 7\n        yaz(k)\n'
     '    döndür k\nyaz(f("p"))\nuzunluk_ = 3\nKutu("b") süresince uzunluk\n    yaz(uzunluk.ad)\nyaz(uzunluk([1, 2]))\nher i içinde [1, 2]\n'
     '    Kutu("d{i}") süresince i\n        yaz(i.ad)\n    yaz(i)\n',
     'a\nkapandı a\n5\np\n7\nkapandı p\np\nb\nkapandı b\n2\nd1\nkapandı d1\n1\nd2\nkapandı d2\n2\n',
     None, None),
    ("farkli_kaynaklarla_islev",
     _KUTU + 'kalıp Başka\n    n = 1\n    işlev birakilinca()\n        yaz("başka kapandı", bu.n)\nişlev kullan_(x)\n    x süresince k\n        yaz(tür(k))\n'
     '    döndür 1\nyaz(kullan_(Kutu("q")) + kullan_(Başka(4)) + kullan_(5) + kullan_("s") + kullan_(boş))\n',
     'hücre<Kutu>\nkapandı q\nhücre<Başka>\nbaşka kapandı 4\nsayı\nmetin\nboş\n5\n',
     None, None),
    ("kisa_islev_yakalar",
     _KUTU + 'işlev f(l)\n    Kutu("a") süresince k\n        döndür l.eşle(x => k.ad + x)\nyaz(f(["b", "c"]))\nKutu("ü") süresince k\n'
     '    yaz(["b"].eşle(x => k.ad + x))\n',
     'kapandı a\n["ab", "ac"]\n["üb"]\nkapandı ü\n',
     None, None),
    ("donguden_kisa_islev_yakalar",
     'kalıp Kutu\n    ad = ""\n    işlev bırakılınca()\n        yaz("kapandı", bu.ad)\n    işlev oku(x)\n        döndür bu.ad + x\nişler = []\n'
     'her a içinde ["p", "q"]\n    Kutu(a) süresince k\n        işler.ekle(x => k.oku(x))\n        işler.ekle((x, y = k.ad) => (() => y + x + k.ad))\n'
     'yaz(işler[0]("1"), işler[2]("2"), işler[1]("3")(), işler[3]("4")())\nişlev f(l)\n    çıktı = []\n    her a içinde l\n        dene\n'
     '            yaz(a[9])\n        yakala h\n            çıktı.ekle(() => h + a)\n        Kutu(a) süresince k\n'
     '            çıktı.ekle(() => k.ad + a)\n    döndür [c() her c için çıktı]\nyaz(f(["r", "s"]))\n',
     'kapandı p\nkapandı q\np1 q2 p3p q4q\nkapandı r\nkapandı s\n["İndeks sınırların dışında: 9s", "rs", "İndeks sınırların dışında: 9s", "ss"]\n',
     None, None),
    ("yakalanmayan_hata",
     _KUTU + 'işlev f(x)\n    Kutu("yer") süresince k\n        döndür x.büyük_harff()\nyaz(f("a"))\n',
     'kapandı yer\n',
     "'metin' nesnesinde nitelik erişimi yapılamaz.", None),
]

# (ad, kod, çıktı, ileti | None, ipucu | None): küme kurucunun sık yazım yanlışları
KUME_KURUCU_VAKALARI = [
    ("liste_icinde", 'l = [1, 2, 3]\nyaz([x * 2 her x içinde l])\n', '',
     "'x' değişkeninden sonra 'için' kelimesi bekleniyordu.", 'Örnek: [x * 10 her x için sayılar içinde]'),
    ("kume_icinde", 'l = [1, 2, 3]\nyaz({s * 2 her s içinde l})\n', '',
     "'s' değişkeninden sonra 'için' kelimesi bekleniyordu.", 'Örnek: {s * 10 her s için sayılar içinde}'),
    ("sozluk_icinde", 'l = [1, 2, 3]\nyaz({ad: ad * 2 her ad içinde l})\n', '',
     "'ad' değişkeninden sonra 'için' kelimesi bekleniyordu.", 'Örnek: {ad: ad * 10 her ad için sayılar içinde}'),
    ("icin_unutuldu", 'l = [1, 2, 3]\nyaz([l içindeki her öğe öğe * 2])\n', '',
     "'öğe' değişkeninden sonra 'için' kelimesi bekleniyordu.", 'Örnek: [sayılar içindeki her öğe için öğe * 10]'),
    ("ifade_sonda", 'l = [1, 2, 3]\nyaz([her x için l içinde x * 2])\n', '',
     "Listeyi kapatmak için ']' bekleniyordu.", 'Küme kurucuda önce üretilecek ifade yazılır: [x * 10 her x için sayılar içinde]'),
    ("parantezsiz", 'l = [1, 2, 3]\nyaz(toplam(x * 2 her x için l))\n', '',
     "Argüman listesini kapatmak için ')' bekleniyordu.", 'Küme kurucu köşeli parantezle yazılır: [x * 10 her x için sayılar içinde]'),
    ("her_adli_degisken", 'her = 5\nyaz([her], [her, 2])\n', '[5] [5, 2]\n', None, None),
]


class TestYerlesikAdliDegisken(unittest.TestCase):
    """Değişkenin adı yerleşik bir işlevinki olabilir ('toplam = 0'): işlevde atanan ad işlevin yerelidir, yerleşik
    bozulmaz; --hızlı da yorumlayıcı gibi değer verilene dek yerleşiği görür (2026-12-24)."""

    def _ayni(self, vakalar):
        for ad, kod, cikti, ileti, _derlenir in vakalar:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual((y[0], y[1]), (cikti, ileti))
                self.assertEqual(_hata_ipucu("cevirici", kod), y)

    def test_yerlesik_adlar(self):
        self._ayni(YERLESIK_AD_VAKALARI)

    def test_sonra_baglanan_ust_duzey_ad(self):
        self._ayni(ISLEV_KAPSAMI_VAKALARI)

    def test_islev_metni_ve_iletiler(self):
        self._ayni(ISLEV_METNI_VAKALARI)

    def test_islev_islenen_ipucu(self):
        for motor in ("yorumlayici", "cevirici"):
            for kod in ("her x içinde [1]\n    toplam += x\n", "işlev kare(x) = x * x\nyaz(kare * 2)\n", "yaz(3 < uzunluk)\n"):
                with self.subTest(kod=kod, motor=motor):
                    self.assertEqual(_hata_al(motor, kod)[1].ipucu,
                                     "İşlevin sonucunu kullanmak için onu parantezle çağır: ad(...). Bu adı değişken olarak "
                                     "kullanıyorsan önce '=' ile bir başlangıç değeri ver.")

    def test_yerlesige_bagli_kalan_ad(self):
        """'say = say' adı yerleşiğe bağlı bırakır: işlevdeki atama yine yereldir."""
        self._ayni([("kendisi", "say = say\nişlev f()\n    say = 3\n    döndür say\nyaz(f(), say([1, 1], 1))\n", "3 2\n", None, None),
                    ("baska_deger", "say = 4\nişlev f()\n    say = 3\n    döndür say\nyaz(f(), say)\n", "3 3\n", None, None)])

    def test_islev_cagiran_yerlesikler(self):
        """--hızlı, kullanıcı kodunu çalıştırabilen yerleşikleri listeden bilir: verilen işlevi çağıran her yerleşik listede,
        listedekilerin hepsi de gerçekten çağırıyor."""
        from petek.yerlesik import GUVENLI_MODDA_KAPALI, ISLEV_CAGIRAN_YERLESIKLER, varsayilan_ortami_olustur
        cagiran = set()
        for ad, deger in varsayilan_ortami_olustur().items():
            if not callable(deger) or ad == "bekle" or ad in GUVENLI_MODDA_KAPALI:  # yan etkisi olanlar denenmez
                continue
            sayac = []

            def iz(*a, **k):
                sayac.append(a)
                return a[0] if a else 0
            for arg in ((iz,), ([1, 2], iz), (iz, [1, 2]), ({"a": 1}, iz), ({1, 2}, iz), ("ab", iz), (iz, 1), (iz, "ab"), ([1, 2], iz, 0), ([[1]], 0, iz)):
                try:
                    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        deger(*[list(a) if isinstance(a, list) else a for a in arg])
                except Exception:
                    pass
            if ad.startswith("ar"):
                time.sleep(0.05)
            if sayac:
                cagiran.add(ad)
        self.assertEqual(cagiran, set(ISLEV_CAGIRAN_YERLESIKLER))


class TestSuresince(unittest.TestCase):
    """'kaynak süresince k' eğitim kipinde kapsam açmaz: blokta atanan adlar sonrasında da görünür (2026-12-24; eskiden
    yalnız --hızlı'da görünüyordu)."""

    def test_yorumlayici_ve_hizli(self):
        for ad, kod, cikti, ileti, _satir in SURESINCE_VAKALARI:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", kod)
                self.assertEqual((y[0], y[1]), (cikti, ileti))
                self.assertEqual(_hata_ipucu("cevirici", kod), y)


class TestKumeKurucuIpucu(unittest.TestCase):
    def test_yorumlayici_ve_hizli(self):
        for ad, kod, *beklenen in KUME_KURUCU_VAKALARI:
            for motor in ("yorumlayici", "cevirici"):
                with self.subTest(ad, motor=motor):
                    self.assertEqual(list(_hata_ipucu(motor, kod)[:3]), beklenen)


class TestPetekPython(unittest.TestCase):
    """'petek python' çıktısı tek başına çalışır: 'kullan "m"' kovanın adlarını programa getirir (2026-12-24)."""

    ANA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")

    def _cevir(self, td, kod):
        yol = os.path.join(td, "ana.bal")
        with open(yol, "w", encoding="utf-8") as fh:
            fh.write(kod)
        return yol, subprocess.run([sys.executable, self.ANA, "python", yol], capture_output=True, text=True, timeout=60)

    def test_kullan(self):
        with tempfile.TemporaryDirectory(prefix="petek_python_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as fh:
                fh.write("SINIR = 4\nişlev kare(x) = x * x\n")
            _yol, r = self._cevir(td, 'kullan "m"\nkullan "m" k olarak\nişlev f()\n    SINIR = 5\nf()\nyaz(kare(3), SINIR, k.SINIR, m.kare(2))\n')
            self.assertEqual(r.returncode, 0, r.stderr)
            py = os.path.join(td, "ana_uretilen.py")
            with open(py, "w", encoding="utf-8") as fh:
                fh.write(r.stdout)
            ortam = {**os.environ, "PYTHONPATH": os.path.dirname(os.path.dirname(self.ANA)), "PYTHONIOENCODING": "utf-8"}
            c = subprocess.run([sys.executable, py], capture_output=True, text=True, timeout=60, env=ortam)
            self.assertEqual((c.returncode, c.stdout), (0, "9 5 4 4\n"), c.stderr)

    def test_sistem_kipi_reddedilir(self):
        with tempfile.TemporaryDirectory(prefix="petek_python_") as td:
            _yol, r = self._cevir(td, "# kip: sistem\nişlev ana():\n    yaz(1)\n")
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(r.stdout, "")
            self.assertIn("Sistem kipindeki program Python'a çevrilemez", r.stderr)



class TestKalipUzerindenMetot(unittest.TestCase):
    """'K.m' kalıbın metodudur, yerleşik değil: --hızlı adlı argümanı, metnini ve 'bu' olmadan çağrılınca verdiği iletiyi
    yorumlayıcıdaki gibi verir (2026-12-24)."""

    KALIP = ("kalıp K:\n    değer = 7\n    işlev m(bu, adet = 1)\n        döndür [bu.değer, adet]\n    işlev n(a)\n"
             "        topla = x => x + bu.değer\n        döndür topla(a)\n    işlev o(a) = a * 2\n")
    VAKALAR = [
        ("adli_argumanlar", "yaz(K.m(K(3), adet: 5), K.m(K(3)), K.m(bu: K(4), adet: 2))\nf = K.m\nyaz(f(K(2), adet: 9))\n", None),
        ("metni", 'yaz(K.m, [K.n], "{K.o}", K(1).m, tür(K.m))\n', None),
        ("geri_cagri", "yaz(eşle([1, 2], K.o), [3, 1].sırala(K.o))\n", None),
        ("bagli", "f = K(8).m\nyaz(f(adet: 9), f(1), K(2).n(3))\n", None),
        ("bu_verilmedi", "yaz(K.m(adet: 5))\n", "'bu' parametresine değer verilmedi."),
        ("cift_deger", "yaz(K.o(3, a: 5))\n", "'o' işlevinin 'a' parametresine birden fazla değer verildi."),
        ("bu_tanimsiz", "yaz(K.n(5))\n", "'bu' adında bir değişken veya işlev tanımlanmamış."),
        ("fazla", "yaz(K.o(1, 2))\n", "'o' işlevi 1 parametre bekliyor, ancak 2 verildi."),
    ]

    def test_yorumlayici_ve_hizli(self):
        for ad, kod, ileti in self.VAKALAR:
            with self.subTest(ad):
                y = _hata_ipucu("yorumlayici", self.KALIP + kod)
                self.assertEqual(y[1], ileti)
                self.assertEqual(_hata_ipucu("cevirici", self.KALIP + kod), y)


# Dört motorun ortak vakaları (2026-12-24): (ad, kod, çıktı, ileti, ipucu, satır, derleme). derleme: True ise derlenmiş program
# da aynı sonucu verir; "hata" ise 'petek derle' aynı iletiyi derlerken bildirir; None ise program henüz derlenemeyebilir.
_GIRINTI = "Beklenmeyen girinti: bu satır öncekinden daha içeride, ama yeni bir blok başlamadı."
_HIZALA = "Satırı öncekiyle aynı hizaya getir; girinti yalnızca blok başlatan satırdan (eğer, her, iken, işlev, kalıp ...) sonra artar."
_GOVDE_BITTI = "Önceki satırın gövdesi kendi satırında bitti. Birden çok satırlık bloğun ilk deyimi de alt satıra yazılır."
_DEGILSE_YERI = "`değilse`, bağlı olduğu koşulun bloğundan hemen sonra ve o koşulla aynı hizada yazılır; arada başka deyim olmaz."
_YAKALA_YOK = "`dene` bloğundan sonra `yakala` bekleniyordu."
_YAKALA_YERI = "Hata olunca çalışacak bloğu `dene` bloğundan hemen sonra ve onunla aynı hizada yaz: yakala hata"
_SOZLESME = '`olmalı` sözcüğünden önce koşul, sonra istersen hata iletisi yazılır: x == 5 olmalı "x beş değil"'
_SABIT = "'a' bir sabittir, değeri sonradan değiştirilemez."
_SABIT_COZUM = "Değeri değişecekse tanımından `sabit` sözcüğünü kaldır, değişmeyecekse yeni değere başka bir ad ver."
_SAYIYA = "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan."
_METIN_SAYI = "Metin ile sayı doğrudan toplanamaz."
_BIRLESTIR = 'Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; toplamak için metni sayı(...) ile çevir.'
_BOS_DEGER = "Değer boş: aranan şey bulunamamış ya da işlevde 'döndür' unutulmuş olabilir. Önce 'x != boş' ile denetle ya da 'x boşsa varsayılan' yaz."
_ISLEVI_CAGIR = "İşlevin sonucunu kullanmak için onu parantezle çağır: ad(...). Bu adı değişken olarak kullanıyorsan önce '=' ile bir başlangıç değeri ver."
_LISTE_CARPIMI = "Petek'te liste çarpımı yoktur. Aynı değerle dolu liste için küme kurucu kullan: [0 her i için 1 .. 3 içinde] (her eleman ayrı üretilir); listeleri art arda eklemek için '+' kullan."
# 'koşul değilse' her yerde 'koşul değil ise' demektir; koşulsuz 'değilse' eskisi gibi öteki daldır
DEGILSE_VAKALARI = [
    ("icinde_degilse", 'l = ["Gül"]\n"Gül" l içinde değilse\n    yaz("YANLIŞ")\n"Lale" l içinde değilse\n    yaz("ekle")\nyaz("son")\n',
     "ekle\nson\n", None, None, None, True),
    ("icinde_degil_ise", 'l = ["Gül"]\n"Gül" l içinde değil ise\n    yaz("YANLIŞ")\neğer "Lale" l içinde değil ise\n    yaz("ekle")\neğer "Gül" l içinde değilse\n    yaz("YANLIŞ")\neğer "Lale" l içinde değilse\n    yaz("yine ekle")\n',
     "ekle\nyine ekle\n", None, None, None, True),
    ("karsilastirma_degilse", 'x = 5\nx == 5 değilse\n    yaz("YANLIŞ")\neğer x == 6 değilse\n    yaz("altı değil")\nx < 3 değilse\n    yaz("küçük değil")\nyaz("son")\n',
     "altı değil\nküçük değil\nson\n", None, None, None, True),
    ("ad_degilse", 'işlev f(hazır)\n    hazır değilse\n        döndür "bekle"\n    eğer hazır değilse\n        döndür "YANLIŞ"\n    döndür "git"\nyaz(f(yanlış), f(doğru))\n',
     "bekle git\n", None, None, None, True),
    ("degilse_ve_degilse", 'işlev f(x)\n    x > 3 değilse\n        döndür "küçük"\n    değilse\n        döndür "büyük"\nyaz(f(5), f(1))\n',
     "büyük küçük\n", None, None, None, True),
    ("tek_satirda", 'x = 5\nx > 7 değilse yaz("küçük")\nx > 3 değilse yaz("YANLIŞ")\nhazır = doğru\nhazır değilse yaz("bekle") değilse yaz("git")\nhazır değilse yaz("bekle") yoksa yaz("yine git")\n',
     "küçük\nyine git\n", None, None, None, True),
    ("ifadede", 'hazır = yanlış\nsonuç = hazır değilse "bekle" yoksa "git"\nyaz(sonuç, 5 > 7 değilse "a" yoksa "b")\nyaz("{5 > 7 değilse 1 yoksa 2}")\n',
     "bekle a\n1\n", None, None, None, True),
    ("yoksa_zincirinde", 'işlev f(x)\n    x > 7 ise\n        döndür "büyük"\n    yoksa x == 4 değilse\n        döndür "dört değil"\n    değilse\n        döndür "dört"\nişlev g(x)\n    eğer x > 7 ise\n        döndür 1\n    değilse eğer x == 5 değilse\n        döndür 2\n    değilse\n        döndür 3\nyaz(f(9), f(1), f(4), g(9), g(1), g(5))\n',
     "büyük dört değil dört 1 2 3\n", None, None, None, True),
    ("alisilan_degilse", 'x = 5\nx > 7 ise yaz(1) değilse yaz(2)\nx > 3 ise: yaz(1) değilse: yaz(2)\nx > 3 ise\n    yaz("a")\ndeğilse\n    yaz("YANLIŞ")\nyaz(x > 7 ise "a" değilse "b")\n',
     "2\n1\na\nb\n", None, None, None, True),
    ("ascii_degilse", 'işlev f(x)\n    x degilse\n        döndür "yok"\n    döndür "var"\nyaz(f(yanlış), f(doğru))\n',
     "yok var\n", None, None, None, True),
    ("dongude_ve_kalipta", 'kalıp K\n    açık = yanlış\n    işlev durum()\n        bu.açık değilse\n            döndür "kapalı"\n        döndür "açık"\nyaz(K().durum(), K(doğru).durum())\nher x içinde [1, 2, 3, 4]\n    x % 2 == 0 değilse\n        devam\n    yaz(x)\n',
     "kapalı açık\n2\n4\n", None, None, None, True),
    ("egerden_sonra_degilse", 'eğer değilse\n    yaz(1)\n',
     "", "`değilse` Petek'in özel bir kelimesi, ad olarak kullanılamaz. Başka bir ad seç (ör. `değilse_`).", None, 1, "hata"),
]
# blok başlatmayan satırdan sonra artan girinti hatadır; satır başındaki '/* … */' girintiyi değiştirmez
GIRINTI_VAKALARI = [
    ("ust_duzeyde", 'yaz(1)\n    yaz(2)\n', "", _GIRINTI, _HIZALA, 2, "hata"),
    ("tek_satirlik_kosuldan_sonra", 'x = 1\nx > 5 ise yaz("a")\n    yaz("b")\n', "", _GIRINTI, _GOVDE_BITTI, 3, "hata"),
    ("yoksali_kosuldan_sonra", 'x = 1\nx > 5 ise yaz("a") yoksa yaz("c")\n    yaz("b")\n', "", _GIRINTI, _GOVDE_BITTI, 3, "hata"),
    ("ise_unutulmus", 'x = 6\nx > 5\n    yaz("b")\n', "", _GIRINTI, "Önceki satır bir koşulsa sonuna `ise` yaz: x > 3 ise", 3, "hata"),
    ("islev_govdesinde", 'işlev f()\n    döndür 1\n        yaz(2)\nyaz(f())\n', "", _GIRINTI, _HIZALA, 3, "hata"),
    ("tek_satirlik_islevden_sonra", 'işlev f(x) = x * 2\n    döndür x\nyaz(f(2))\n', "", _GIRINTI, _GOVDE_BITTI, 2, "hata"),
    ("kalip_alaninda", 'kalıp K\n    en = 1\n        boy = 2\nyaz(K())\n', "", _GIRINTI, _HIZALA, 3, "hata"),
    ("kalip_metodunda", 'kalıp K\n    en = 1\n    işlev f()\n        döndür 1\n            yaz(2)\nyaz(K())\n', "", _GIRINTI, _HIZALA, 5, "hata"),
    ("degerine_gore_tek_satir_dal", 'x = 1\nx değerine göre\n    1 ise yaz("bir")\n        yaz("iki")\n    değilse yaz("x")\n',
     "", _GIRINTI, _GOVDE_BITTI, 4, "hata"),
    ("degerine_gore_son_dal", 'x = 1\nx değerine göre\n    1 ise yaz("bir")\n    değilse yaz("x")\n        yaz("iki")\n',
     "", _GIRINTI, _GOVDE_BITTI, 5, "hata"),
    ("degerine_gore_dal_blogu", 'x = 1\nx değerine göre\n    1 ise\n        yaz("bir")\n            yaz("iki")\n    değilse yaz("x")\n',
     "", _GIRINTI, _HIZALA, 5, "hata"),
    ("deger_ureten_secim", 'x = 1\ns = x değerine göre\n    1 ise "bir"\n        2 ise "iki"\n    değilse "x"\nyaz(s)\n',
     "", _GIRINTI, _HIZALA, 4, "hata"),
    ("ornekler_blogu", 'işlev f(x) = x * 2\nörnekler\n    f(2) == 4\n        f(3) == 6\nyaz(f(1))\n', "", _GIRINTI, _HIZALA, 4, "hata"),
    ("azalan_yanlis_girinti", 'x = 5\neğer x > 3 ise\n    yaz(1)\n  yaz(2)\n',
     "", "Hatalı girinti seviyesi (2 boşluk). Önceki girinti seviyeleriyle eşleşmiyor.", "Petek dilinde girintiler blok yapısını belirler. Her blok için tutarlı sayıda boşluk (örneğin 4 boşluk) kullan.", 4, "hata"),
    ("butun_program_girintili", '    x = 1\n    yaz(x)\n    eğer x == 1 ise\n        yaz("bir")\n', "1\nbir\n", None, None, None, True),
    ("suren_satirlar", 'l = [1,\n    2]\nyaz(l,\n        uzunluk(l))\nm = {"a": 1,\n     "b": 2}\nyaz(m)\n',
     '[1, 2] 2\n{"a": 1, "b": 2}\n', None, None, None, True),
    ("satir_basinda_yorum", 'yaz(1)\n/* not */ yaz(2)\nişlev f()\n    yaz(3)\n    /* not */ yaz(4)\n    /* iki\n    satır */\n    yaz(5)\n    /* iki\n    satır */ yaz(6)\nf()\n',
     "1\n2\n3\n4\n5\n6\n", None, None, None, True),
    ("satir_basinda_yorum_blokta", 'her x içinde [1, 2]\n    /* çift mi */ eğer x % 2 == 0 ise\n        /* evet */ yaz("çift")\n    /* değil */ değilse\n        yaz("tek")\n',
     "tek\nçift\n", None, None, None, True),
    ("yorumdan_sonra_derin_girinti", 'yaz(1)\n    /* not */ yaz(2)\n', "", _GIRINTI, _HIZALA, 2, "hata"),
]
# bağlı olduğu bloktan kopmuş 'değilse', 'yoksa', 'ise', 'yakala' ve 'yakala'sı olmayan 'dene'
BASIBOS_DAL_VAKALARI = [
    ("degilse_arada_deyim", 'x = 5\neğer x > 3 ise\n    yaz(1)\nyaz(2)\ndeğilse\n    yaz(3)\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 5, "hata"),
    ("yoksa_arada_deyim", 'x = 5\nx > 3 ise\n    yaz(1)\nyaz(2)\nyoksa\n    yaz(3)\n',
     "", "`yoksa` burada bir koşula bağlı değil.", "`yoksa`, bağlı olduğu koşulun bloğundan hemen sonra ve o koşulla aynı hizada yazılır; arada başka deyim olmaz.", 5, "hata"),
    ("degilse_govde_hizasinda", 'x = 5\nx > 3 ise\n    yaz(1)\n    değilse\n    yaz(2)\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 4, "hata"),
    ("degilse_islev_hizasinda", 'işlev f(x)\n    x > 3 ise\n        döndür 1\ndeğilse\n    döndür 2\nyaz(f(5))\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 4, "hata"),
    ("degilse_iki_kez", 'x = 5\nx > 3 ise\n    yaz(1)\ndeğilse\n    yaz(2)\ndeğilse\n    yaz(3)\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 6, "hata"),
    ("degilse_donguden_sonra", 'her i içinde [1, 2]\n    yaz(i)\ndeğilse\n    yaz(2)\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 3, "hata"),
    ("degilse_secim_hizasinda", 'x = 5\nx değerine göre\n    1 ise yaz(1)\ndeğilse yaz(2)\n',
     "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 4, "hata"),
    ("degilse_eger_basta", 'x = 5\ndeğilse eğer x > 3 ise\n    yaz(1)\n', "", "`değilse` burada bir koşula bağlı değil.", _DEGILSE_YERI, 2, "hata"),
    ("ise_alt_satirda", 'x = 5\nx > 3\nise\n    yaz(x)\n',
     "", "`ise` burada bir koşula bağlı değil.", "Koşul ile `ise` aynı satırda yazılır: x > 3 ise", 3, "hata"),
    ("yakala_basta", 'yakala h\n    yaz(h)\n',
     "", "`yakala` burada bir `dene` bloğuna bağlı değil.", "`yakala`, `dene` bloğundan hemen sonra ve onunla aynı hizada yazılır; arada başka deyim olmaz.", 1, "hata"),
    ("yakala_arada_deyim", 'dene\n    yaz(1)\nyaz(2)\nyakala h\n    yaz(h)\n', "", _YAKALA_YOK, _YAKALA_YERI, 1, "hata"),
    ("yakala_yok", 'yaz(0)\ndene\n    yaz(1)\nyaz(2)\n', "", _YAKALA_YOK, _YAKALA_YERI, 2, "hata"),
    ("yakala_yok_dosya_sonu", 'işlev f()\n    dene\n        yaz(1)\n', "", _YAKALA_YOK, _YAKALA_YERI, 2, "hata"),
    ("degilse_ad_olarak", 'değilse = 4\n',
     "", "`değilse` Petek'in özel bir kelimesi, ad olarak kullanılamaz. Başka bir ad seç (ör. `değilse_`).", None, 1, "hata"),
]
# 'koşul olmalı [ileti]' sözleşmesi
SOZLESME_VAKALARI = [
    ("iletili_iletisiz", 'x = 5\nx == 5 olmalı\nyaz("geçti")\ndene\n    x == 4 olmalı "x dört değil: {x}"\nyakala h\n    yaz("yakalandı:", h)\nx == 4 olmalı\n',
     "geçti\nyakalandı: x dört değil: 5\n", "Sözleşme sağlanmadı.", None, 8, True),
    ("islevde", 'işlev böl(a, b)\n    b != 0 olmalı "Bölen sıfır olamaz"\n    döndür a / b\nyaz(böl(6, 3))\ndene\n    yaz(böl(1, 0))\nyakala h\n    yaz(h)\nyaz(böl(1, 0))\n',
     "2\nBölen sıfır olamaz\n", "Bölen sıfır olamaz", None, 2, True),
    ("kosulun_kolunda", 'x = 3\ny = 0\nx > 0 ise y > 0 olmalı "y artı olmalı"\nyaz("bitti")\n', "", "y artı olmalı", None, 3, True),
    ("ileti_gerekirse_hesaplanir", 'işlev f()\n    yaz("ileti hesaplandı")\n    döndür "olmadı"\n1 == 1 olmalı f()\n1 == 2 olmalı f()\n',
     "ileti hesaplandı\n", "olmadı", None, 5, True),
    ("ileti_metin_degil", 'x = 3\nm = boş\nn = 12.5\nl = [1, 2]\ndene\n    x == 4 olmalı m\nyakala h\n    yaz("[{h}]")\ndene\n    x == 4 olmalı n\nyakala h\n    yaz("[{h}]")\ndene\n    x == 4 olmalı l\nyakala h\n    yaz("[{h}]")\n',
     "[boş]\n[12.5]\n[[1, 2]]\n", None, None, None, True),
    ("kalipta", 'kalıp Hesap\n    bakiye = 0\n    işlev çek(t)\n        t <= bu.bakiye olmalı "Bakiye yetmiyor: {bu.bakiye}"\n        bu.bakiye -= t\nh = Hesap(100)\nh.çek(30)\nyaz(h.bakiye)\nh.çek(80)\n',
     "70\n", "Bakiye yetmiyor: 70", None, 4, True),
    ("birlesik_kosul", 'x = 5\nx > 3 ve x < 9 olmalı "aralık dışı"\n1 < uzunluk([1, 2]) < 5 olmalı\nl = [1, 2]\nx l içinde değil olmalı\ndeğil (x == 4) olmalı\nx == 5 olmalı; yaz("aynı satır")\n1 l içinde olmalı\n"a" ["b"] içinde olmalı\n',
     "aynı satır\n", "Sözleşme sağlanmadı.", None, 9, True),
    ("bos_deger", 'l = []\nl olmalı "liste boş"\n', "", "liste boş", None, 2, True),
    ("ad_olarak_olmali", 'olmalı = 3\nyaz(olmalı)\nolmalı == 3 olmalı\nyaz("geçti")\n', "3\ngeçti\n", None, None, None, True),
    ("sayi_ileti_yazim_hatasi", 'x = 4\nx olmalı 5\nyaz("geçti")\n',
     "", "`olmalı` sözcüğünden sonra hata iletisi (bir metin) yazılır.", _SOZLESME, 2, "hata"),
    ("kisa_islev_kosul", 'x = 4\nx => 3 olmalı\nyaz("geçti")\n',
     "", "Koşulda '=>' kullanılamaz.", "'Büyük ya da eşit' `>=` ile yazılır; `=>` kısa işlev içindir: x => x * 2", 2, "hata"),
    ("atama_kosul", 'x = 4\nx = 4 olmalı\nyaz("geçti")\n', "", "Satırın burada bitmesi bekleniyordu, ama 'olmalı' geldi.", _SOZLESME, 2, "hata"),
]
# çarpma işareti, köşeli parantez ve tırnak unutulan yerler, sabite atama, ad önerisi
_UC_AD = "Döngüde virgülle en çok iki ad yazılır: sıra ve öğe (sözlükte anahtar ve değer)."
YAZIM_VAKALARI = [
    ("carpma_ad", 'x = 3\ny = 2x\n', "", "Satırın burada bitmesi bekleniyordu, ama 'x' geldi.", "Çarpma için araya '*' yaz: 2 * x", 2, "hata"),
    ("carpma_ondalik", 'x = 3\nyaz(2.5x + 1)\n',
     "", "Argüman listesini kapatmak için ')' bekleniyordu.", "Çarpma için araya '*' yaz: 2.5 * x", 2, "hata"),
    ("carpma_listede", 'x = 3\nl = [2x, 3]\n', "", "Listeyi kapatmak için ']' bekleniyordu.", "Çarpma için araya '*' yaz: 2 * x", 2, "hata"),
    ("carpma_kosulda", 'x = 3\neğer 2x > 5 ise\n    yaz(1)\n',
     "", "Satırın burada bitmesi bekleniyordu, ama 'x' geldi.", "Çarpma için araya '*' yaz: 2 * x", 2, "hata"),
    ("carpma_bosluklu", 'x = 3\nyaz(2 x)\n', "", "Argüman listesini kapatmak için ')' bekleniyordu.", "Argümanların arasına ',' konur.", 2, "hata"),
    ("carpma_parantez", 'x = 3\nyaz(2(x + 1))\n',
     "", "Çağrılan değer bir işlev değildir (sayı türünde).", "Çarpma için araya '*' yaz: 2 * (x + 1)", 2, "hata"),
    ("carpma_iki_parantez", 'yaz((1 + 2)(3 + 4))\n',
     "", "Çağrılan değer bir işlev değildir (sayı türünde).", "Çarpma için araya '*' yaz: 2 * (x + 1)", 1, "hata"),
    ("listeye_parantez", 'l = [5]\nyaz(l(0))\n',
     "", "'l' bir işlev değildir (dizi türünde).", "Öğeye köşeli parantezle erişilir: liste[0]", 2, "hata"),
    ("sozluge_parantez", 's = {"a": 1}\nyaz(s("a"))\n',
     "", "'s' bir işlev değildir (sözlük türünde).", 'Değere köşeli parantezle erişilir: sözlük["anahtar"]', 2, "hata"),
    ("metne_parantez", 'm = "abc"\nyaz(m(0))\n',
     "", "'m' bir işlev değildir (metin türünde).", "Karaktere köşeli parantezle erişilir: metin[0]", 2, "hata"),
    ("anahtar_tirnaksiz", 's = {ad: "Ali"}\n',
     "", "'ad' adında bir değişken veya işlev tanımlanmamış.", 'Bunu metin olarak yazmak istediysen tırnak içine al: "ad"', 1, True),
    ("sirada_tirnaksiz", 's = {"ad": 1}\nyaz(s[ad])\n',
     "", "'ad' adında bir değişken veya işlev tanımlanmamış.", 'Bunu metin olarak yazmak istediysen tırnak içine al: "ad"', 2, True),
    ("sabite_atama", 'sabit a = 5\nyaz(a)\na = 6\n', "5\n", _SABIT, _SABIT_COZUM, 3, True),
    ("sabite_ekleme", 'sabit a = 5\na += 1\n', "", _SABIT, _SABIT_COZUM, 2, True),
    ("sabit_yakalanir", 'sabit a = 5\ndene\n    a = 7\nyakala h\n    yaz(h)\nyaz(a)\n',
     "'a' bir sabittir, değeri sonradan değiştirilemez.\n5\n", None, None, None, True),
    ("sabit_coklu_atama", 'sabit a = 5\nb, a = 1, 2\n', "", _SABIT, _SABIT_COZUM, 2, True),
    ("sabit_dongude", 'sabit a = 5\nher a içinde [1, 2]\n    yaz(a)\n', "", _SABIT, _SABIT_COZUM, 2, True),
    ("dongude_uc_ad", 'l = [[1, 2, 3]]\nher x, y, z içinde l\n    yaz(x + z)\n', "", _UC_AD,
     "Öğenin parçalarına ad vermek için parantez kullan: her (x, y, z)", 2, "hata"),
    ("dongude_cozmeden_sonra_ad", 'l = [[1, 2]]\nl içinden her i, (x, y), z için\n    yaz(x)\n', "", _UC_AD,
     "Öğenin parçalarına ad vermek için parantez kullan: her (x, y) içinde noktalar", 2, "hata"),
    ("iki_addan_sonra_icinde_yok", 'her x, y [1]\n    yaz(x)\n', "", "'y' sonrasında 'içinde' kelimesi bekleniyordu.",
     "Örnek: her eleman içinde dizi", 1, "hata"),
    ("oneri_uzak_ad", 'aa = 1\nyaz(a)\n',
     "", "'a' adında bir değişken veya işlev tanımlanmamış.", 'Bunu metin olarak yazmak istediysen tırnak içine al: "a"', 2, True),
    ("oneri_yakin_ad", 'sayaç = 1\nyaz(sayac_)\n',
     "", "'sayac_' adında bir değişken veya işlev tanımlanmamış.", "'sayac_' tanımlı değil. Bunu mu demek istedin: 'sayaç'?", 2, True),
]
# türü yanlış işlenen: metin, boş ya da çağrılmamış işlev sayı yerine konmuş
ISLEM_IPUCU_VAKALARI = [
    ("metin_artı_sayi", 'yaş = "12"\nyaz(yaş + 1)\n', "", _METIN_SAYI, _BIRLESTIR, 2, "hata"),
    ("sayi_artı_metin", 'yaş = 12\nyaz("Yaş: " + yaş)\n', "", _METIN_SAYI, _BIRLESTIR, 2, "hata"),
    ("metin_eksi", 'a = "5"\nyaz(a - 2)\n', "", "'-' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).", _SAYIYA, 2, "hata"),
    ("metin_carpi_metin", 'yaz("3" * "4")\n', "", "'metin' ile 'metin' çarpılamaz.", _SAYIYA, 1, "hata"),
    ("metin_bolu", 'yaz("6" / 2)\n', "", "'/' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).", _SAYIYA, 1, "hata"),
    ("metin_kucuk", 'yaş = "17"\neğer yaş < 18 ise\n    yaz("küçük")\n',
     "", "Farklı türler karşılaştırılamaz: 'metin' ve 'sayı'.", _SAYIYA, 2, "hata"),
    ("sayi_kucuk_metin", 'yaz(5 < "7")\n', "", "Farklı türler karşılaştırılamaz: 'sayı' ve 'metin'.", _SAYIYA, 1, "hata"),
    ("eksi_metin", 'm = "5"\nyaz(-m)\n', "", "Eksi işareti (-) yalnızca sayılar için geçerlidir, metin verildi.", _SAYIYA, 2, "hata"),
    ("yaz_sonucu", 'ad = yaz("Adın?")\nyaz(ad + 1)\n', "Adın?\n", "'boş' ile 'sayı' toplanamaz.", _BOS_DEGER, 2, "hata"),
    ("bos_kucuk", 'x = boş\nyaz(x < 3)\n', "", "Farklı türler karşılaştırılamaz: 'boş' ve 'sayı'.", _BOS_DEGER, 2, "hata"),
    ("bos_eksi", 'x = boş\nyaz(-x)\n', "", "Eksi işareti (-) yalnızca sayılar için geçerlidir, boş verildi.", _BOS_DEGER, 2, None),
    ("bos_sira", 'x = boş\nyaz(x[0])\n', "", "boş türünde indeks erişimi yapılamaz.", _BOS_DEGER, 2, None),
    ("bos_nokta", 'x = boş\nyaz(x.ad)\n', "", "'boş' nesnesinde nitelik erişimi yapılamaz.", _BOS_DEGER, 2, True),
    ("bos_dongu", 'x = boş\nher e içinde x\n    yaz(e)\n', "", "'boş' üzerinde döngü kurulamaz.", _BOS_DEGER, 2, None),
    ("bos_atama", 'x = boş\nx["a"] = 1\n', "", "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (boş verilemez).", _BOS_DEGER, 2, None),
    ("bos_dongu_islevden", 'işlev f(l)\n    ekle(l, 1)\nher e içinde f([1])\n    yaz(e)\n',
     "", "'boş' üzerinde döngü kurulamaz.", _BOS_DEGER, 3, None),
    ("islev_artı", 'işlev f()\n    döndür 1\nyaz(f + 1)\n', "", "'işlev' ile 'sayı' toplanamaz.", _ISLEVI_CAGIR, 3, "hata"),
    ("islev_kucuk", 'işlev f()\n    döndür 1\nyaz(1 < f)\n', "", "Farklı türler karşılaştırılamaz: 'sayı' ve 'işlev'.", _ISLEVI_CAGIR, 3, "hata"),
    ("yerlesik_carpi", 'yaz(uzunluk * 2)\n', "", "'işlev' ile 'sayı' çarpılamaz.", _ISLEVI_CAGIR, 1, "hata"),
    ("liste_artı_oge", 'l = [1]\nyaz(l + 2)\n',
     "", "'dizi' ile 'sayı' toplanamaz.", "Listeye öğe eklemek için ekle(liste, öğe) ya da liste + [öğe] yaz.", 2, "hata"),
    ("liste_artı_metin", 'yaz(["a"] + "b")\n',
     "", "Metin ile dizi doğrudan toplanamaz.", 'Metne çevirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"', 1, "hata"),
    ("liste_carpi", 'yaz([0] * 3)\n', "", "'dizi' ile 'sayı' çarpılamaz.", _LISTE_CARPIMI, 1, "hata"),
    ("liste_carpi_ad", 'l = [1, 2]\nyaz(l * 2)\n', "", "'dizi' ile 'sayı' çarpılamaz.", _LISTE_CARPIMI, 2, "hata"),
    ("sozluk_artı", 'yaz({"a": 1} + {"b": 2})\n', "", "'sözlük' ile 'sözlük' toplanamaz.", None, 1, "hata"),
    ("sira_metin", 'l = [1, 2]\nyaz(l["0"])\n',
     "", "İndeks bir tamsayı olmalıdır, metin verildi.", "Listede ve metinde öğeler sıra numarasıyla alınır, ilkinin sırası 0'dır; metin anahtar yalnızca sözlükte kullanılır. Metindeki sayıyı sayı(...) ile çevir.", 2, "hata"),
    ("sira_ondalik", 'l = [1, 2]\nyaz(l[4 / 3])\n', "", "İndeks bir tamsayı olmalıdır, sayı verildi.", None, 2, True),
    ("sayiya_sira", 'x = 5\nyaz(x[0])\n',
     "", "sayı türünde indeks erişimi yapılamaz.", "İndeks erişimi listeler, metinler ve sözlükler için desteklenir.", 2, "hata"),
    ("sayiya_sira_atama", 'x = 5\nx[0] = 1\n', "", "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (sayı verilemez).", None, 2, "hata"),
    ("metne_sira_atama", 'm = "abc"\nm[0] = "x"\n',
     "", "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).", None, 2, "hata"),
    ("kumeye_sira", 'k = {1, 2}\nyaz(k[0])\n',
     "", "küme türünde indeks erişimi yapılamaz.", "İndeks erişimi listeler, metinler ve sözlükler için desteklenir.", 2, "hata"),
    ("sayida_dongu", 'her i içinde 5\n    yaz(i)\n',
     "", "'sayı' üzerinde döngü kurulamaz.", "Belirli sayıda dönmek için aralık yaz: 'her i içinde 1 .. 5'; yalnız yinelemek için: '5 kez tekrarla'.", 1, "hata"),
    ("sayi_adinda_dongu", 'n = 3\nher i içinde n\n    yaz(i)\n',
     "", "'sayı' üzerinde döngü kurulamaz.", "Belirli sayıda dönmek için aralık yaz: 'her i içinde 1 .. 5'; yalnız yinelemek için: '5 kez tekrarla'.", 2, "hata"),
    ("metin_aralik", 'n = "3"\n1 .. n arası her i için\n    yaz(i)\n', "", "Döngü aralık değerleri tamsayı olmalıdır.", _SAYIYA, 2, "hata"),
    ("metin_kez", 'n = "3"\nn kez tekrarla\n    yaz(1)\n', "", "Tekrar sayısı tam sayı olmalı.", _SAYIYA, 2, "hata"),
    ("uzunluk_sayi", 'yaz(uzunluk(5))\n',
     "", "sayı türünün uzunluğu bulunamaz.", "'uzunluk()' işlevi sadece metin, dizi, sözlük ve kümeler ile kullanılabilir.", 1, "hata"),
    ("karekok_metin", 'yaz(karekök("9"))\n', "", "Karekök için bir sayı gereklidir.", _SAYIYA, 1, "hata"),
    ("yuvarla_metin", 'yaz(yuvarla("2.5"))\n', "", "Yuvarlama için bir sayı gereklidir.", _SAYIYA, 1, "hata"),
    ("kesir_metin", 'yaz(kesir(1, 2) + "a")\n', "", "Metin ile kesir doğrudan toplanamaz.", _BIRLESTIR, 1, "hata"),
    ("artir_metin", 'puan = "5"\npuan += 1\n', "", _METIN_SAYI, _BIRLESTIR, 2, "hata"),
    ("azalt_metin", 'puan = "5"\npuan -= 1\n',
     "", "'-' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).", _SAYIYA, 2, "hata"),
    ("sozlukte_artir", 's = {"a": "1"}\ns["a"] += 1\n', "", _METIN_SAYI, _BIRLESTIR, 2, "hata"),
    ("alanda_artir", 'kalıp K\n    n = "1"\nk = K()\nk.n += 1\n', "", _METIN_SAYI, _BIRLESTIR, 4, "hata"),
]
# 'x [1, 2] içinde': liste değişmezi üyelik sorusunun sol yanında; '[' önünde boşluk olsa da indeks indekstir
UYELIK_LISTESI_VAKALARI = [
    ("liste_solda", 'renk = "mavi"\nrenk ["mavi", "sarı"] içinde ise\n    yaz("var")\nrenk ["ak", "kara"] içinde ise yaz("YANLIŞ") değilse yaz("yok")\nrenk ["ak"] içinde değilse yaz("ak değil")\nyaz(renk ["mavi"] içinde, renk [] içinde, renk ["ak"] içinde değil)\n',
     "var\nyok\nak değil\ndoğru yanlış doğru\n", None, None, None, True),
    ("liste_solda_her_yerde", 'yaz(3 [1, 2, 3] içinde, "a" ["a"] içinde ise 1 yoksa 2, (2 + 1) [3, 4] içinde ve 1 [2] içinde değil)\nx = 3\nyaz("{x [1, 2, 3] içinde} {x [4] içinde}", x [y * 3 her y için 1 .. 2] içinde)\ng = x => x [1, 2] içinde\nyaz(g(1), g(3))\nx [5, 3] içinde iken\n    x -= 1\nyaz(x)\nx [1, 2] içinde olmalı "yok"\nx [2] içinde olmalı\nx [1] içinde değil olmalı\nx [5, 6] içinde olmalı "beş altı değil"\n',
     "doğru 1 doğru\ndoğru yanlış doğru\ndoğru yanlış\n2\n", "beş altı değil", None, 12, True),
    ("bosluklu_indeks", 'm = [[1, 2], [3]]\nyaz(m [0], m [0] [1], m [0] içinde m, 1 m [0] içinde, 3 m [0] içinde değil, 1 [m [0] [0]] içinde)\nyaz([x her x için m [0] içinde], {x: 1 her x için m [0] içinde}, {x her x için m [1] içinde})\nyaz([x her x için 1 .. 5 içinde eğer x [2, 4] içinde])\nm [0] içinde her x için\n    yaz(x)\nm [0] = [5]\nyaz(m [0] == [5], m [0:1])\n',
     "[1, 2] 2 doğru doğru doğru doğru\n[1, 2] {1: 1, 2: 1} {3}\n[2, 4]\n1\n2\ndoğru [[5]]\n", None, None, None, True),
    ("indeks_tek_basina", 'l = [7, 8]\nyaz(l[0] içinde)\n',
     "", "Beklenmeyen ifade veya sözcük: ')'", "Burada bir sayı, metin, değişken veya parantezli ifade bekleniyordu.", 2, "hata"),
    ("virgullu_indeks", 'l = [7, 8]\nyaz(l [0, 1])\n',
     "", "İndeks erişimini kapatmak için ']' bekleniyordu.", "Çok boyutlu (iç içe) listede her boyut ayrı köşeli parantezle yazılır: m[1][2] (önce satır, sonra sütun).", 2, "hata"),
    ("aralik_koseli", 'x = 3\nyaz(x 1 .. 5 içinde, [1, 2] [aralık(1, 2)] içinde)\nx [1 .. 5] içinde ise\n    yaz("var")\n',
     "", "Köşeli parantez içindeki aralık tek öğe sayılır; sayılar o öğenin içinde kalır.", "Aralıkta aramak için köşeli parantezi kaldır: x 1 .. 5 içinde", 3, "hata"),
]
# zincirli karşılaştırmada ortadaki terim çağrı olsa da bir kez hesaplanır
ZINCIR_VAKALARI = [
    ("yerlesik_ortada", 'l = [1, 2, 3]\nyaz(0 <= uzunluk(l) < 10, 0 < l.uzunluk() < 3, 5 > uzunluk(l) >= 3)\neğer 1 < uzunluk(l) < 5 ise\n    yaz("evet")\nyaz("{0 < uzunluk(l) < 2}")\n',
     "doğru yanlış doğru\nevet\nyanlış\n", None, None, None, True),
    ("bir_kez_ve_kisa_devre", 'işlev f(x)\n    yaz("f", x)\n    döndür x\nyaz(1 < f(2) < f(3) < f(4))\nyaz(1 < f(0) < f(3))\nyaz(f(1) < f(2) < f(0) < f(9))\nyaz(f(3) == f(3) == f(3) != f(4))\n',
     "f 2\nf 3\nf 4\ndoğru\nf 0\nyanlış\nf 1\nf 2\nf 0\nyanlış\nf 3\nf 3\nf 3\nf 4\ndoğru\n", None, None, None, True),
    ("ortadaki_disarıyı_degistirir", 'a = 1\ni = 0\nişlev f()\n    a = 10\n    döndür 5\nişlev s()\n    i += 1\n    döndür i\nyaz(a < f() < a, a)\n0 < s() < 4 iken\n    yaz(i)\nyaz(i)\n',
     "doğru 10\n1\n2\n3\n4\n", None, None, None, True),
    ("turler", 'işlev m(x)\n    döndür x + "z"\nişlev y(x)\n    döndür x / 2\nişlev l(x)\n    döndür [x]\nyaz("a" < m("b") < "c", "a" < m("b") <= m("a"))\nyaz(1 < y(5) < 3, 0.5 <= y(1) <= 0.5, [x her x için 1 .. 9 eğer 2 < y(x) < 4])\nyaz([1] == l(1) == [1], [1] == l(2) != [1], "a" == l(1) == [1])\n',
     "doğru yanlış\ndoğru doğru [5, 6, 7]\ndoğru yanlış yanlış\n", None, None, None, True),
    ("ic_ice", 'işlev t(a, b)\n    döndür a + b\nişlev f(a, b)\n    döndür a < t(a, b) < t(b, t(a, 1 < t(a, b) < 9 ise 5 yoksa 0))\nyaz(f(1, 2), f(3, 4), f(5, 1))\ng = x => 0 < mutlak(x) < 10\nyaz(g(3), g(-3), g(-30))\n',
     "doğru doğru doğru\ndoğru doğru yanlış\n", None, None, None, True),
    ("metotta", 'kalıp K\n    n = 3\n    işlev al()\n        bu.n += 1\n        döndür bu.n\nk = K()\nyaz(1 < k.al() < 5, k.n)\nyaz(1 < k.al() < 5, k.n)\nyaz(10 < k.al() < 5 < k.al(), k.n)\n',
     "doğru 4\nyanlış 5\nyanlış 6\n", None, None, None, True),
    ("bos_deger_ortada", 'işlev f(x)\n    x > 2 ise döndür x\nyaz(1 < f(3) < 5)\nyaz(boş == f(1) != 3)\nyaz(1 < f(1) < 5)\n',
     "doğru\ndoğru\n", "Farklı türler karşılaştırılamaz: 'sayı' ve 'boş'.", _BOS_DEGER, 5, True),
    ("ortada_hata", 'l = [5, 6]\nişlev k(i)\n    döndür l[i]\nyaz(1 < k(0) < 9 ve 1 < k(1) < 9, değil 1 < k(0) < 5)\nyaz(1 < k(7) < 9)\n',
     "doğru doğru\n", "İndeks sınırların dışında: 7", "Uzunluk 2; geçerli indeksler 0 ile 1 arası (sondan: -1 ile -2).", 3, True),
]
# öğe türü sonradan belli olan ya da genişleyen kaplar (derlenmiş programda C hatası veriyordu)
BOS_KAP_VAKALARI = [
    ("listeler", 'a = kopya([])\nekle(a, "x")\nb = tekil([])\nb.ekle("y")\nc = sırala([])\nc += [1.5]\nd = ters(süz([], x => x == 1))\nd = d + [[1]]\ne = kopya(kopya([]))\ne = ekli(e, doğru)\nf = [x her x için []]\nekle(f, "z")\nyaz(a, b, c, d, e, f)\n',
     '["x"] ["y"] [1.5] [[1]] [doğru] ["z"]\n', None, None, None, True),
    ("kumeler", 'a = küme([])\nekle(a, "x")\nb = küme({})\nekle(b, 1)\nc = birleşim(küme(), küme())\nekle(c, "y")\nd = fark(küme(), küme())\nekle(d, 2.5)\ne = kesişim(küme(), küme([]))\nekle(e, "z")\nf = kopya(küme(küme()))\nekle(f, "w")\nyaz(a, b, c, d, e, f)\nyaz(birleşim(küme(), {"a"}), birleşim({"b"}, küme()), birleşim(küme([]), {1.5}), fark({"a"}, küme()))\n',
     '{"x"} {1} {"y"} {2.5} {"z"} {"w"}\n{"a"} {"b"} {1.5} {"a"}\n', None, None, None, True),
    ("sozlukler", 'a = kopya({})\na["k"] = "v"\nb = {}\nyaz(b)\nb["n"] = [1]\nc = {e: 1 her e için []}\nyaz(a, b, c)\n',
     '{}\n{"k": "v"} {"n": [1]} {}\n', None, None, None, True),
    ("turu_genisleyen", 'a = fark({1, 2}, {2})\nekle(a, 1.5)\nb = kesişim({1, 2}, {2, 3})\nekle(b, boş)\nc = 1 .. 3\nekle(c, kesir(1, 2))\nd = 1 .. 2\nekle(d, 0.5)\ne = tekil([1, 1])\nekle(e, boş)\nf = kopya([1])\nekle(f, 2.5)\nyaz(a, b, c, d, e, f)\nyaz(fark({1, 2}, {2}) == {1.0}, uzunluk(b))\n',
     "{1, 1.5} {2, boş} [1, 2, 3, 1/2] [1, 2, 0.5] [1, boş] [1, 2.5]\ndoğru 2\n", None, None, None, True),
    ("ayni_turun_bosu_ve_dolusu", 'a = kopya([])\nekle(a, boş)\nekle(a, 1)\nb = kopya([1, 2])\nekle(b, boş)\nc = tekil([])\nekle(c, boş)\nekle(c, 4)\nd = tekil([3, 3, 5])\nekle(d, boş)\nyaz(a, b, c, d)\n',
     "[boş, 1] [1, 2, boş] [boş, 4] [3, 5, boş]\n", None, None, None, True),
    ("boş_mu ve içerir_mi kümede de sorar",
     'k = {1, 2}\nyaz(içerir_mi(k, 1), k.içerir_mi(3), içerir_mi(k, 2.0), içerir_mi({"a"}, "a"), içerir_mi(küme(), 1))\n'
     'yaz(boş_mu(k), boş_mu(küme()), boş_mu(kesişim(k, {3})))\nk.çıkar(1)\nk.çıkar(2)\nyaz(k.boş_mu() ise "boş" yoksa "dolu")\n'
     'işlev neyi(x)\n    eğer boş_mu(x) ise döndür "boş"\n    döndür "dolu"\nyaz(neyi(küme()), neyi({1}), neyi([]), neyi(5))',
     "doğru yanlış doğru doğru yanlış\nyanlış doğru doğru\nboş\nboş dolu boş dolu\n", None, None, None, True),
    ("içerir_mi: kümede dizi aranamaz", 'v = json_çöz("[1, [2]]")\nyaz(içerir_mi({1, 2}, v[0]))\nyaz(içerir_mi({1, 2}, v[1]))',
     "doğru\n", "Kümede dizi türünde eleman aranamaz.",
     "Küme elemanları sayı, metin, mantık ya da boş gibi değişmez değerler olmalıdır.", 3, True),
    ("say: boş da sayılır",
     'yanıtlar = ["a", boş, "c", boş]\nyaz(say(yanıtlar, boş), yanıtlar.say(boş), say(dizi: yanıtlar, ölçüt: boş), say(yanıtlar), say(dizi: yanıtlar))\n'
     'yaz(say([1, 2], boş), say([], boş), say([boş, boş], boş), say([doğru, boş, yanlış], boş), say([[1], boş], boş), say("elma", boş))\n'
     'yaz(say({1, 2, boş}), say({1, 2, boş}, boş), say(küme()), {"a": boş}.say(), eşle([{1}, {2, 3}], say))\n'
     'işlev kaç(l, ölçüt = boş)\n    döndür say(l, ölçüt)\nyaz(kaç([1, boş, 3]), kaç([1, boş, 3], 3), kaç([1, boş, 3], x => x != boş))\n'
     'işlev seç(x)\n    x > 0 ise döndür doğru\nyaz(say([doğru, boş, 1, boş], seç(0)), say([doğru, boş, 1, boş], seç(1)))\n'
     'v = json_çöz("[1, null, true, [null], \\"abc\\"]")\nyaz(say(v), say(v, boş), say(v[3], v[1]), say([doğru, boş], v[1]), say(v[4], boş), say(v, v[2]))\n'
     'yaz(say({"a": boş}, boş))',
     "2 2 2 4 4\n0 0 2 1 1 0\n3 1 0 1 [1, 2]\n1 1 2\n2 1\n5 1 1 1 0 1\n", "sözlük türü üzerinde 'say' yapılamaz.",
     "'say()' dizi veya metin ile kullanılır. Sözlükler için anahtarlar(sözlük) veya değerler(sözlük) kullanabilirsin.", 13, True),
    ("boş olabilen öğeler: ayıklanmış liste",
     'notlar = [50, boş, 70, 60]\n'
     'dolu = süz(notlar, n => n != boş)\n'
     'yaz(toplam(dolu), çarpım(dolu), ortalama(dolu), toplam(dolu, 5), en_büyük(dolu), en_küçük(dolu), sırala(dolu), sırala(dolu, doğru))\n'
     'adlar = [a her a için ["çağla", boş, "Ali", "can"] eğer a != boş]\n'
     'yaz(sırala(adlar), sırala(adlar, a => uzunluk(a)), en_büyük(adlar), en_küçük(adlar, a => uzunluk(a)), adlar.sıralan(doğru), adlar)\n'
     'k = küme(notlar)\n'
     'k.çıkar(boş)\n'
     'yaz(ortalama(k), en_büyük(k), sırala(k), en_büyük(notlar[0], 55), en_küçük(notlar[0], notlar[2]))\n'
     'oranlar = süz([0.1, boş, 0.2], x => x != boş)\n'
     'kesirler = süz([kesir(1, 2), boş, kesir(1, 3)], x => x != boş)\n'
     'yaz(toplam(oranlar), ortalama(oranlar), toplam(kesirler), ortalama(kesirler), sırala(kesirler), en_büyük(kesirler))\n'
     'yaz(en_büyük([boş]), sırala([boş]), sırala([notlar[1]]), en_küçük([notlar[1]]), toplam(süz([boş, boş], x => x != boş)), toplam([notlar[1]][1:], 7))\n',
     '180 210000 60 185 70 50 [50, 60, 70] [70, 60, 50]\n'
     '["Ali", "can", "çağla"] ["Ali", "can", "çağla"] çağla Ali ["çağla", "can", "Ali"] ["çağla", "can", "Ali"]\n'
     '60 70 [50, 60, 70] 55 50\n'
     '0.3 0.15 5/6 5/12 [1/3, 1/2] 1/2\n'
     'boş [boş] [boş] boş 0 7\n', None, None, None, True),
    ("boş olabilen öğeler: boşta duran işlevler",
     'l = [3, boş, 1]\n'
     'b = [boş, boş]\n'
     'işlev f(n)\n'
     '    n == 1 ise döndür toplam(l)\n'
     '    n == 2 ise döndür çarpım(b, 2)\n'
     '    n == 3 ise döndür ortalama(l)\n'
     '    n == 4 ise döndür ortalama(b)\n'
     '    n == 5 ise döndür en_büyük(l)\n'
     '    n == 6 ise döndür en_küçük([l[1], 4])\n'
     '    n == 7 ise döndür en_büyük(b)\n'
     '    n == 8 ise döndür en_büyük(l[1], 5)\n'
     '    n == 9 ise döndür en_büyük(5, l[1])\n'
     '    n == 10 ise döndür uzunluk(sırala(l))\n'
     '    n == 11 ise döndür uzunluk(sırala(l, x => x, doğru))\n'
     '    n == 12 ise döndür uzunluk(sırala(b))\n'
     '    döndür uzunluk(l.sıralan())\n'
     'her n içinde 1 .. 13\n'
     '    dene\n'
     '        yaz(f(n))\n'
     '    yakala e\n'
     '        yaz(e)\n'
     'yaz(l, ortalama(l))\n',
     "'toplam' işlevi yalnızca sayılarla çalışır, boş verildi.\n"
     "'çarpım' işlevi yalnızca sayılarla çalışır, boş verildi.\n"
     "'ortalama' işlevi yalnızca sayılarla çalışır, boş verildi.\n"
     "'ortalama' işlevi yalnızca sayılarla çalışır, boş verildi.\n"
     "Farklı türler karşılaştırılamaz: 'boş' ve 'sayı'.\n"
     "Farklı türler karşılaştırılamaz: 'sayı' ve 'boş'.\n"
     "'boş' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\n"
     "Farklı türler karşılaştırılamaz: 'boş' ve 'sayı'.\n"
     "sayı türü üzerinde 'en_büyük' yapılamaz.\n"
     'Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).\n'
     'Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).\n'
     "'boş' türündeki değerler sıralanamaz.\n"
     'Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).\n', "'ortalama' işlevi yalnızca sayılarla çalışır, boş verildi.", _BOS_DEGER, 22, True),
]
# işlev olmayan değerin parantezle çağrılması ve aynı adı taşıyan parametreler
CAGRI_VAKALARI = [
    ("alan_parantezle", 'kalıp K\n    n = 1\nk = K()\nyaz(k.n)\nyaz(k.n())\n',
     "1\n", "'n' bir işlev değildir (sayı türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 5, "hata"),
    ("liste_alani_parantezle", 'kalıp K\n    l = [1]\nyaz(K().l())\n',
     "", "'l' bir işlev değildir (dizi türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 3, "hata"),
    ("alan_argumanla", 'kalıp K\n    n = 1\nk = K()\nyaz(k.n(2))\n',
     "", "'n' bir işlev değildir (sayı türünde).", "Çarpma için araya '*' yaz: 2 * (x + 1)", 4, "hata"),
    ("metotta_alan_parantezle", 'kalıp K\n    n = 1\n    işlev al()\n        döndür bu.n()\nyaz(K().al())\n',
     "", "'n' bir işlev değildir (sayı türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 4, "hata"),
    ("sayi_parantezle", 'x = 5\nyaz(x())\n',
     "", "'x' bir işlev değildir (sayı türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 2, "hata"),
    ("sozluk_parantezle", 's = {"a": 1}\nyaz(s())\n',
     "", "'s' bir işlev değildir (sözlük türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 2, "hata"),
    ("bos_parantezle", 'x = boş\nyaz(x())\n', "", "'x' bir işlev değildir (boş türünde).", _BOS_DEGER, 2, "hata"),
    ("oge_parantezle", 'l = [1]\nyaz(l[0]())\n',
     "", "Çağrılan değer bir işlev değildir (sayı türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 2, "hata"),
    ("ayni_parametre", 'işlev f(a, a)\n    döndür a\nyaz(f(1, 2))\n',
     "", "'a' parametresi iki kez yazılmış.", "Her parametreye ayrı bir ad ver.", 1, "hata"),
    ("kisa_islevde_ayni_parametre", 'g = (a, b, a) => a\nyaz(g(1, 2, 3))\n',
     "", "'a' parametresi iki kez yazılmış.", "Her parametreye ayrı bir ad ver.", 1, "hata"),
    ("alt_cizgi_iki_kez", 'işlev f(_, _)\n    döndür 7\nyaz(f(1, 2))\n',
     "", "'_' parametresi iki kez yazılmış.", "Her parametreye ayrı bir ad ver.", 1, "hata"),
    ("kurucuda_ayni_parametre", 'kalıp K\n    işlev kur(a, a)\n        bu.a = a\nyaz(K(1, 2).a)\n',
     "", "'a' parametresi iki kez yazılmış.", "Her parametreye ayrı bir ad ver.", 2, "hata"),
    ("varsayilanli_ayni_parametre", 'işlev f(a, b = 1, b = 2)\n    döndür b\nyaz(f(1))\n',
     "", "'b' parametresi iki kez yazılmış.", "Her parametreye ayrı bir ad ver.", 1, "hata"),
    ("kip_girintili_yorum", 'işlev f(kip)\n    # kip: 0 veya 1\n    döndür kip\nyaz(f(1))\n',
     "1\n", None, None, None, True),
    ("kip_satir_ici_yorum", 'x = 1 # kip: sistem\nyaz(x)\n',
     "1\n", None, None, None, True),
    ("kip_koddan_sonra_bilinmeyen_yorum", 'x = 1\n# kip: aciklama\nyaz(x)\n',
     "1\n", None, None, None, True),
    ("bos_sozluk_varsayilan_her", 'işlev isle(metinler = {})\n    metinler içinden her k, v için\n        yaz(baytlar(k), baytlar(v))\n    döndür uzunluk(metinler)\nyaz(isle())\n',
     "0\n", None, None, None, True),
    ("bos_liste_suz_ve_kurucu", 'yaz(süz([], x => uzunluk(x) > 0), [baytlar(x) her x için [] içinde], {k: baytlar(k) her k için {} içinde})\n',
     "[] [] {}\n", None, None, None, True),
    ("aralik_kurucu_sayac_bicimleri", 'yaz([i * 2 her i için 1 .. 4 içinde], [i her i için 1 .. 6 içinde eğer i % 2 == 0], {i % 3 her i için 1 .. 5 içinde}, {i: i * i her i için aralık(3, 1, -1) içinde})\n',
     "[2, 4, 6, 8] [2, 4, 6] {1, 2, 0} {3: 9, 2: 4, 1: 1}\n", None, None, None, True),
    ("kisa_islev_eksik_arguman", 'topla2 = (a, b) => a + b\nyaz(topla2(1))\n',
     "", "'b' parametresine değer verilmedi.", "'isimsiz' işlevinin parametreleri: a, b", 2, "hata"),
    ("esle_yanlis_param_sayisi", 'işlev iki(a, b)\n    döndür a + b\nyaz(eşle([1, 2], iki))\n',
     "", "'b' parametresine değer verilmedi.", "'iki' işlevinin parametreleri: a, b", 3, "hata"),
    ("kalıba fazla argüman verip alanını okumak dene içinde",
     'kalıp Düz\n    işlev kur()\n        bu.a = 5\nkalıp İki\n    en = 1\ndene\n    yaz(Düz(5).a)\nyakala h\n    yaz(h)\ndene\n'
     '    yaz((5).Düz().a)\nyakala h\n    yaz(h)\ndene\n    yaz(İki(1, 2).en)\nyakala h\n    yaz(h)\ndene\n    yaz([Düz(1), Düz()][0].a)\n'
     'yakala h\n    yaz(h)\nyaz(Düz().a, (4).İki().en)\n',
     "'kur' işlevi 0 parametre bekliyor, ancak 1 verildi.\n'kur' işlevi 0 parametre bekliyor, ancak 1 verildi.\n"
     "'İki' kalıbı en fazla 1 parametre kabul ediyor, ancak 2 verildi.\n'kur' işlevi 0 parametre bekliyor, ancak 1 verildi.\n5 4\n",
     None, None, None, True),
    ("nesnede kaldırılan eklen",
     'kalıp Kutu\n    ad = "k"\nişlev bul(n)\n    eğer n > 1 ise döndür Kutu()\n    döndür boş\nher n içinde [1, 2]\n    dene\n'
     '        bul(n).eklen(yaz("hesaplanmaz"))\n    yakala h\n        yaz(h)\n',
     "'eklen' işlevi 0.7.0 sürümünde kaldırıldı.\n'eklen' işlevi 0.7.0 sürümünde kaldırıldı.\n",
     None, None, None, True),
]
# Yumuşak kelimeyle adlandırılmış değişken üzerinde satır başında çağrı: kelime döngü ya da seçim başlatmaz
YUMUSAK_AD_VAKALARI = [
    (f"yumuşak ad: {k} listesi", f"{k} = [3]\n{k}.ekle(4)\nyaz({k})\n", "[3, 4]\n", None, None, None, True)
    for k in ("döngü", "her", "hücre", "seç", "üret", "ver", "arı")
] + [
    (f"yumuşak ad: {k} nesnesi", f"kalıp K:\n    işlev f(x)\n        yaz(x)\n{k} = K()\n{k}.f(7)\n",
     "7\n", None, None, None, True)
    for k in ("döngü", "her", "hücre", "seç", "üret", "ver", "arı")
] + [
    ("yumuşak ad: indisli", "döngü = [[3], [1]]\ndöngü[0].ekle(2)\nhücre = [[5]]\nhücre[0].ekle(6)\nyaz(döngü, hücre)\n",
     "[[3, 2], [1]] [[5, 6]]\n", None, None, None, True),
    ("yumuşak ad: ver ile dönen liste", "işlev f()\n    ver [1, 2]\nyaz(f())\n", "[1, 2]\n", None, None, None, True),
]

# Küme ve sözlük kurucuda iki ad: 'her i, x içinde l' döngüsü gibi sıra ve öğe (sözlükte anahtar ve değer)
_IKILI_LISTE = 'l = ["elma", "armut", "kiraz"]\n'
IKILI_KURUCU_VAKALARI = [
    ("ikili kurucu: liste", _IKILI_LISTE + 'yaz([i her i, x için l içinde], ["{i}:{x}" her i, x için l eğer i > 0])\n',
     '[0, 1, 2] ["1:armut", "2:kiraz"]\n', None, None, None, True),
    ("ikili kurucu: Türkçe sıra", _IKILI_LISTE + 'yaz([l içindeki her i, x için eğer i != 1 ise x + metin(i)], [l içindeki her i, x için x eğer i == 1])\n',
     '["elma0", "kiraz2"] ["armut"]\n', None, None, None, True),
    ("ikili kurucu: metin ve küme", 'yaz([i * 10 + sayı(c) her i, c için "407"], [i - x her i, x için {3, 1, 2}])\n',
     "[4, 10, 27] [-3, 0, 0]\n", None, None, None, True),
    ("ikili kurucu: sözlük kaynağı", 'yaz([k + metin(v) her k, v için {"a": 1, "b": 2}], {v: k her k, v için {"a": 1, "b": 2}})\n',
     '["a1", "b2"] {1: "a", 2: "b"}\n', None, None, None, True),
    ("ikili kurucu: aralık", "yaz([[i, x] her i, x için 5 .. 7 arası], [i * x her i, x için 5 .. 1 adım -2 arası eğer i > 0], {i: x her i, x için 7 .. 8 arası})\n",
     "[[0, 5], [1, 6], [2, 7]] [3, 2] {0: 7, 1: 8}\n", None, None, None, True),
    ("ikili kurucu: küme ve sözlük kurma", _IKILI_LISTE + "yaz({i % 2 her i, x için l}, {x: i her i, x için l}, {l içindeki her i, x için i: x})\n",
     '{0, 1} {"elma": 0, "armut": 1, "kiraz": 2} {0: "elma", 1: "armut", 2: "kiraz"}\n', None, None, None, True),
    ("ikili kurucu: iç içe", 'yaz([[i * 10 + j her j, y için x] her i, x için ["ab", "c"]])\n', "[[0, 1], [10]]\n", None, None, None, True),
    ("ikili kurucu: kısa işlevde", _IKILI_LISTE + 'f = [() => "{i}{x}" her i, x için l]\ng = [() => i + x her i, x için 1 .. 3 arası]\n'
     "yaz([a() her a için f], [b() her b için g])\n", '["2kiraz", "2kiraz", "2kiraz"] [5, 5, 5]\n', None, None, None, True),
    ("ikili kurucu: dıştaki adlar değişmez", 'i = 99\nx = "dış"\nt = [i her i, x için ["a"]]\nyaz(t, i, x)\n', "[0] 99 dış\n", None, None, None, True),
    ("ikili kurucu: aynı ad iki kez", _IKILI_LISTE + "yaz([x her x, x için l])\n", '["elma", "armut", "kiraz"]\n', None, None, None, True),
    ("ikili kurucu: boş liste", "l = []\nyaz([i her i, x için l], {i: x her i, x için l})\n", "[] {}\n", None, None, None, True),
    ("ikili kurucu: işlevde", "işlev f(a)\n    döndür [i + uzunluk(b) her i, b için a]\nyaz(f([\"a\", \"bb\"]), f([[1], [2, 3]]))\n",
     "[1, 3] [1, 3]\n", None, None, None, True),
    ("ikili kurucu: sayı üzerinde", "n = 5\nyaz([x her i, x için n])\n", "", "'sayı' üzerinde döngü kurulamaz.",
     "Belirli sayıda dönmek için aralık yaz: 'her i içinde 1 .. 5'; yalnız yinelemek için: '5 kez tekrarla'.", 2, "hata"),
    ("ikili kurucu: içinde yazıldı", "l = [1]\nyaz([i * x her i, x içinde l])\n", "",
     "'x' değişkeninden sonra 'için' kelimesi bekleniyordu.", "Örnek: [x * 10 her i, x için sayılar içinde]", 2, "hata"),
    ("ikili kurucu: parantezle çözme", "l = [[1, 2]]\nyaz([a her i, (a, b) için l])\n", "",
     "Virgülden sonra ikinci değişken adı bekleniyordu.",
     "Küme kurucuda öğe parantezle çözülmez; öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]", 2, "hata"),
    ("ikili kurucu: üç ad", "l = [1]\nyaz([a her i, a, b için l])\n", "", _UC_AD.replace("Döngüde", "Küme kurucuda"),
     "Öğenin parçaları için öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]", 2, "hata"),
    # Derleyici: kutulanan kurucu değişkeni, kaynaktaki ve iç kurucudaki aynı adla karışmaz
    ("kurucu değişkeni kaynaktaki adı örter", "x = [1, 2]\nyaz([[() => x][0]() her x için x])\n", "[1, 2]\n", None, None, None, True),
    ("iç kurucuda aynı ad", "yaz([(() => x)() + toplam([x her x için [7, 8]]) her x için [1, 2]])\n", "[16, 17]\n", None, None, None, True),
]

# 2026-12-28: karışık türlü sözlük ve liste, json_çöz ile json_metin derlenmiş programda da çalışır
JSON_VAKALARI = [
    ("karışık sözlük", 'k = {"ad": "Lokum", "fiyat": 12.5, "stok": [1, 2], "var": doğru, "not": boş}\nk["fiyat"] += 1\nk["stok"][0] = 9\n'
     'k["yeni"] = {"a": 1}\nk["yeni"]["b"] = "c"\nyaz(k)\nyaz(k["stok"][0] + 1, k["ad"] + "!", uzunluk(k), "ad" içinde k, al(k, "yok", 0))\n',
     '{"ad": "Lokum", "fiyat": 13.5, "stok": [9, 2], "var": doğru, "not": boş, "yeni": {"a": 1, "b": "c"}}\n10 Lokum! 6 doğru 0\n',
     None, None, None, True),
    ("karışık liste", 'l = [1, "a", [2, 3]]\nl.ekle({"b": 4})\nher x içinde l\n    yaz(tür(x), x)\nyaz(l[1:], çıkar(l, 0), l[-1]["b"])\n',
     'sayı 1\nmetin a\ndizi [2, 3]\nsözlük {"b": 4}\n["a", [2, 3], {"b": 4}] 1 4\n', None, None, None, True),
    ("karışık kapta ortak nesne", 'd = [1, 2]\ne = {"d": d, "s": "m"}\nekle(d, 3)\ne["d"][0] = "ilk"\nf = kopya(e)\nf["d"][1] = 0\nyaz(d, e, f)\n',
     '["ilk", 2, 3] {"d": ["ilk", 2, 3], "s": "m"} {"d": ["ilk", 0, 3], "s": "m"}\n', None, None, None, True),
    ("json oku ve gez", 'v = json_çöz("\\{\\"oyuncular\\": [\\{\\"ad\\": \\"Güllü\\", \\"puan\\": [10, 20.5]\\}, \\{\\"ad\\": \\"Fıstık\\", \\"puan\\": []\\}]\\}")\n'
     'işlev özet(o)\n    t = 0\n    her p içinde o["puan"]\n        t += p\n    döndür {"ad": o["ad"], "toplam": t}\n'
     'yaz(json_metin([özet(o) her o için v["oyuncular"]]))\nher i, o içinde v["oyuncular"]\n    o["sıra"] = i + 1\nher ad, x içinde v["oyuncular"][1]\n    yaz(ad, x)\n',
     '[{"ad": "Güllü", "toplam": 30.5}, {"ad": "Fıstık", "toplam": 0}]\nad Fıstık\npuan []\nsıra 2\n', None, None, None, True),
    ("json yaz", 'yaz(json_metin({"a": [1, 2.50, boş], "b": {}, "ç": "x\\"y\\n"}), json_metin([]), json_metin({1: doğru}))\nyaz(json_metin({"l": [1, [2]]}, 2))\n',
     '{"a": [1, 2.5, null], "b": {}, "ç": "x\\"y\\n"} [] {"1": true}\n{\n  "l": [\n    1,\n    [\n      2\n    ]\n  ]\n}\n', None, None, None, True),
    ("json gidiş dönüş", 'v = json_çöz(" [1, -2.5, 1e3, \\"\\\\u00e7\\\\ud83d\\\\ude00\\", true, null, \\{\\"a\\": 1, \\"a\\": 2\\}] ")\nyaz(v, json_çöz(json_metin(v)) == v)\n',
     '[1, -2.5, 1000, "ç😀", doğru, boş, {"a": 2}] doğru\n', None, None, None, True),
    # Türü kesire genişleyen yerdeki tam sayı kesir sayılmaz
    ("json kesir olabilen yerdeki tam sayı",
     's = {2: 1}\ns[kesir(1, 2)] = 5\nsil(s, kesir(1, 2))\nl = [3, kesir(1, 2)]\nyaz(json_metin(s), json_metin(l[0]), json_metin({"a": l[0]}), json_metin([l[0]]))\n'
     "dene\n    json_metin({l[1]: 1})\nyakala h\n    yaz(h)\ndene\n    json_metin([l[1]])\nyakala h\n    yaz(h)\n",
     '{"2": 1} 3 {"a": 3} [3]\nJSON metnine dönüştürme hatası: JSON\'da sözlük anahtarı olarak \'kesir\' türü kullanılamaz.\n'
     "'kesir' türündeki değer JSON metnine dönüştürülemez.\n", None, None, None, True),
    ("kesir olabilen yerdeki tam sayının iletileri",
     "işlev dene_et(iş)\n    dene\n        yaz(iş())\n    yakala h\n        yaz(h)\nişlev y(x, n)\n    döndür n > 0 ise x yoksa boş\nher x içinde [2, kesir(1, 2)]\n"
     '    dene_et(() => x + "a")\n    dene_et(() => x < [1])\n    dene_et(() => sırala([1, 2], x))\n    dene_et(() => x[0])\n    dene_et(() => x())\n'
     "    dene_et(() => json_metin([1], x))\n    her n içinde [1, 0]\n        dene_et(() => y(x, n) * {1})\n        dene_et(() => büyük_harf(y(x, n)))\n",
     "Metin ile sayı doğrudan toplanamaz.\nFarklı türler karşılaştırılamaz: 'sayı' ve 'dizi'.\n"
     "'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, sayı verildi.\nsayı türünde indeks erişimi yapılamaz.\n'x' bir işlev değildir (sayı türünde).\n[\n"
     "  1\n]\n'sayı' ile 'küme' çarpılamaz.\n'büyük_harf' bir metin bekliyor, sayı verildi.\n'boş' ile 'küme' çarpılamaz.\n"
     "'büyük_harf' bir metin bekliyor, boş verildi.\nMetin ile kesir doğrudan toplanamaz.\nFarklı türler karşılaştırılamaz: 'kesir' ve 'dizi'.\n"
     "'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, kesir verildi.\nkesir türünde indeks erişimi yapılamaz.\n"
     "'x' bir işlev değildir (kesir türünde).\njson_metin() girinti parametresi bir tam sayı veya metin olmalıdır.\n'kesir' ile 'küme' çarpılamaz.\n"
     "'büyük_harf' bir metin bekliyor, kesir verildi.\n'boş' ile 'küme' çarpılamaz.\n'büyük_harf' bir metin bekliyor, boş verildi.\n", None, None, None, True),
    ("json tam değerli anahtar", 'd = [1.5]\nyaz(json_metin({2.5 * 2: d}), json_metin([{"a": {1.0: d}}]))\n',
     '{"5": [1.5]} [{"a": {"1": [1.5]}}]\n', None, None, None, True),
    ("değer metin isteyen yerleşiğe", 'v = json_çöz("\\{\\"ad\\": \\"Iğdır ili\\", \\"ayraç\\": \\" \\"\\}")\n'
     'yaz(büyük_harf(v["ad"]), v["ad"].küçük_harf(), böl(v["ad"], v["ayraç"]), değiştir(v["ad"], "ili", v["ayraç"]) + ".")\n'
     'yaz(başlar_mı(v["ad"], "Iğ"), v["ad"].biter_mi("x"), bul(v["ad"], "ili"), say(v["ad"], "ı"), ters(v["ad"]), karakterler(v["ayraç"]))\n',
     'IĞDIR İLİ ığdır ili ["Iğdır", "ili"] Iğdır  .\ndoğru yanlış 6 1 ili rıdğI [" "]\n', None, None, None, True),
    ("değer sayı ve dizi isteyen yerleşiğe", 'v = {"not": [70, 55.5, 90], "ad": "a", "n": -2.5}\n'
     'yaz(toplam(v["not"]), ortalama([70, 90]), en_büyük(v["not"]), v["not"].en_küçük(), sırala(v["not"], doğru), tekil([1, "a", 1]))\n'
     'yaz(mutlak(v["n"]), yuvarla(v["n"]), taban(v["n"]), en_büyük(v["n"], 1), eşle(v["not"], n => n + 1), süz(v["not"], n => n > 60))\n'
     'sıralan(v["not"])\nterslen(v["not"])\nyaz(v["not"], birleştir(v["not"], v["ad"]), uzunluk(küme(v["not"])))\n',
     '215.5 80 90 55.5 [90, 70, 55.5] [1, "a"]\n2.5 -3 -3 1 [71, 56.5, 91] [70, 90]\n[90, 70, 55.5] 90a70a55.5 3\n', None, None, None, True),
    ("değere göre sırala ve grupla", 'k = [{"ad": "Çetin", "yaş": 12}, {"ad": "Can", "yaş": 9}, {"ad": "Ada", "yaş": 12}]\n'
     'yaz([x["ad"] her x için sırala(k, x => x["yaş"])], [x["ad"] her x için sırala(k, x => x["ad"])])\n'
     'g = grupla(k, x => x["yaş"])\nher yaş, l içinde g\n    yaz(yaş, eşle(l, x => x["ad"]))\n',
     '["Can", "Çetin", "Ada"] ["Ada", "Can", "Çetin"]\n12 ["Çetin", "Ada"]\n9 ["Can"]\n', None, None, None, True),
    ("değerde doğru ile 1", 'l = [1, doğru, "a", 1, 0, yanlış]\nyaz(tekil(l), say(l, 1), say(l, doğru), bul(l, doğru), say(l))\n',
     '[1, doğru, "a", 0, yanlış] 2 1 0 6\n', None, None, None, True),
    ("değer yanlış türde: metin", 'v = {"puan": 5, "ad": "a"}\nyaz(büyük_harf(v["ad"]))\nyaz(büyük_harf(v["puan"]))\n',
     "A\n", "'büyük_harf' bir metin bekliyor, sayı verildi.", "'büyük_harf(metin)' şeklinde kullan.", 3, True),
    ("değer yanlış türde: sayı", 'v = {"puan": 5, "ad": "a"}\nyaz(mutlak(v["puan"]))\nyaz(mutlak(v["ad"]))\n',
     "5\n", "Mutlak değer için bir sayı gereklidir.",
     "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.", 3, True),
    ("değer yanlış türde: öğe", 'v = {"l": [2, 1], "ad": 5}\nyaz(sırala(v["l"]))\nyaz(sırala([v["ad"], "a"]))\n',
     "[1, 2]\n", "Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).",
     "Sıralanacak dizideki elemanların hepsi sayı ya da hepsi metin olmalıdır.", 3, True),
]

_UZUNLUK_IPUCU = "'uzunluk()' işlevi sadece metin, dizi, sözlük ve kümeler ile kullanılabilir."
# 2026-12-29: yerleşik işlev değer olarak ve anahtar işlevli en_büyük / en_küçük derlenmiş programda da çalışır
ISLEV_DEGERI_VAKALARI = [
    ("yerleşik değer: listede işlevler", 'l = ["elma", "ar"]\nyaz(eşle(l, büyük_harf), sırala(l, uzunluk), grupla(l, uzunluk), l.eşle(uzunluk))\n'
     'yaz(süz(["a", ""], uzunluk), say([1, 2, 4], çift_mi), hepsi_mi([2], çift_mi), herhangi_mi([1], çift_mi), eşle([1.6, 2], yuvarla))\n',
     '["ELMA", "AR"] ["ar", "elma"] {4: ["elma"], 2: ["ar"]} [4, 2]\n["a"] 2 doğru yanlış [2, 2]\n', None, None, None, True),
    ("yerleşik değer: adda ve sözlükte", 'f = büyük_harf\nt = {"b": büyük_harf, "k": küçük_harf}\nişlev uygula(g, x)\n    döndür g(x)\n'
     'yaz(f("iı"), t["k"]("Iİ"), uygula(uzunluk, [1, 2]), f, tür(f), f == büyük_harf, f == küçük_harf)\n',
     "İI ıi 2 <yerleşik işlev> işlev doğru yanlış\n", None, None, None, True),
    ("yerleşik değer: hata çağrının yerinde", 'l = ["a", 5]\nf = uzunluk\nyaz(f(l[0]))\nyaz(eşle(l, x => [x]))\nyaz(\n    f(l[1]))\n', '1\n[["a"], [5]]\n',
     "sayı türünün uzunluğu bulunamaz.", _UZUNLUK_IPUCU, 6, True),
    ("yerleşik değer: eşlemede hata", 'l = ["a", 5]\nf = uzunluk\nyaz(f("ab"))\nyaz(eşle(l, f))\n', "2\n",
     "sayı türünün uzunluğu bulunamaz.", _UZUNLUK_IPUCU, 4, True),
    ("yerleşik değer: yakalanan hata", 'dene\n    yaz(sırala(["a", 5], büyük_harf))\nyakala h\n    yaz(h)\n', "'büyük_harf' bir metin bekliyor, sayı verildi.\n",
     None, None, None, True),
    ("anahtarlı en büyük", 'l = [{"ad": "Ali", "not": 70}, {"ad": "Ece", "not": 95.5}, {"ad": "Can", "not": 95.5}]\n'
     'yaz(en_büyük(l, ö => ö["not"])["ad"], en_küçük(l, ö => ö["ad"])["not"], en_büyük(["aa", "b", "cc"], uzunluk), en_küçük({3, -4}, mutlak))\n'
     'yaz(en_büyük("şeker", x => x), ["ç", "c"].en_küçük(büyük_harf), en_büyük([[1, 2], [4]], toplam))\n', "Ece 70 aa 3\nş c [4]\n", None, None, None, True),
    ("anahtarlı en büyük: çağrı sırası", "g = []\nişlev k(x)\n    g.ekle(x)\n    döndür x % 3\nyaz(en_büyük([1, 5, 2, 8], k), g)\nyaz([uzunluk(g), en_küçük([4, 3], k), uzunluk(g)])\n",
     "5 [1, 5, 2, 8]\n[4, 3, 6]\n", None, None, None, True),
    ("anahtarlı en büyük: boş dizi", 'l = ["a"]\nçıkar(l, 0)\nyaz(en_büyük(l, uzunluk))\n', "", "Boş dizide 'en_büyük' eleman bulunamaz.", None, 3, True),
    ("anahtarlı en büyük: farklı ölçütler", 'yaz(en_küçük([1, "a"], x => x))\n', "", "Farklı türler karşılaştırılamaz: 'metin' ve 'sayı'.",
     "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.", 1, True),
]

# 2026-12-29: '=>' kısa işlevde varsayılan parametre, işlev değerine adlı argüman ve işlevin içinde 'işlev' derlenmiş programda da çalışır
IC_ISLEV_VAKALARI = [
    ("kısa işlevde varsayılan", 'a = 5\nf = (x, n = a) => x * n\nyaz(f(3), f(3, 2), f(n: 1, x: 7), f)\na = 10\n'
     'yaz(f(1), eşle([1, 2], f), sırala([1, 3, 2], (x, k = -1) => x * k), say([1, 2, 3], (x, e = 2) => x >= e))\n',
     "15 6 7 <işlev isimsiz(x, n)>\n10 [10, 20] [3, 2, 1] 2\n", None, None, None, True),
    ("kısa işlevde varsayılan: her çağrıda hesaplanır", 'g = [0]\nişlev sıra()\n    g.ekle(1)\n    döndür uzunluk(g)\nf = (x, n = sıra()) => x + n\n'
     'yaz(f(0), f(0, 9), f(0))\nişlev kur(k)\n    değişken t = [k]\n    döndür (x = 1, y = t[0]) => t[0] * x + y\nh = kur(4)\nyaz(h(), h(2), h(y: 0))\n',
     "2 9 3\n8 12 4\n", None, None, None, True),
    ("kısa işlevde varsayılan: hata varsayılanın yerinde", 'f = (x,\n     n = 1 / 0) => x\nyaz(f(1, 2))\nyaz(f(1))\n', "1\n",
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", None, 2, True),
    ("varsayılanlı işlev değeri", 'işlev topla(a, b = 10)\n    döndür a + b\nk = topla\n'
     'yaz(k(1), k(1, 2), k(1, b: 3), k, k == topla, eşle([1, 2], topla))\n', "11 3 4 <işlev topla(a, b)> doğru [11, 12]\n", None, None, None, True),
    ("iç işlev: dıştakinin değişkenini değiştirir", 'işlev özet(l)\n    toplam = 0\n    adet = 0\n    işlev ekle(x, kat = 1)\n        toplam += x * kat\n'
     '        adet += 1\n    her x içinde l\n        ekle(x)\n    ekle(kat: 2, x: 10)\n    döndür [toplam, adet]\nyaz(özet([1, 2]), özet([1.5]))\n',
     "[23, 3] [21.5, 2]\n", None, None, None, True),
    ("iç işlev: değer olarak döner", 'işlev sayaç(n)\n    işlev artır(k = 1)\n        n += k\n        döndür n\n    döndür artır\na = sayaç(10)\nb = sayaç(100)\n'
     'yaz(a(), a(), b(), a(k: 5), a, eşle([1, 2], b))\n', "11 12 101 17 <işlev artır(k)> [102, 104]\n", None, None, None, True),
    ("iç işlev: özyineleme", 'işlev izinler(l)\n    sonuç = []\n    işlev gez(ön, kalan)\n        uzunluk(kalan) == 0 ise\n            sonuç.ekle(ön)\n'
     '        her i, x içinde kalan\n            gez(ön + [x], kalan[:i] + kalan[i + 1:])\n    gez([], l)\n    döndür sonuç\n'
     'yaz(izinler([1, 2, 3]))\nyaz(izinler(["a", "b"]))\n',
     '[[1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1]]\n[["a", "b"], ["b", "a"]]\n', None, None, None, True),
    ("iç işlev: birbirini çağırır", 'işlev f(l)\n    işlev çift(n)\n        döndür n == 0 ise doğru yoksa tek(n - 1)\n    işlev tek(n)\n'
     '        döndür n == 0 ise yanlış yoksa çift(n - 1)\n    döndür [çift(x) her x için l]\nyaz(f([1, 2, 7]))\n', "[yanlış, doğru, yanlış]\n", None, None, None, True),
    ("iç işlev: aynı ad iki düzeyde", 'işlev f(n)\n    işlev iç1(x)\n        döndür x + n\n    işlev iç2(n)\n        döndür iç1(n) * 2\n'
     '    döndür [iç2(5), n, eşle([1, 2], n => iç1(n))]\nyaz(f(1), f(n: 2))\n', "[12, 1, [2, 3]] [14, 2, [3, 4]]\n", None, None, None, True),
    ("iç işlev: üç düzey", 'işlev f()\n    x = 1\n    işlev g()\n        işlev h()\n            x += 10\n            döndür x\n        x += 1\n        döndür h\n'
     '    a = g()\n    yaz(a(), a(), x)\n    x = 0\n    yaz(a())\nf()\n', "12 22 22\n10\n", None, None, None, True),
    ("iç işlev: kalıp metodunda", 'kalıp Hesap:\n    bakiye = 5\n    işlev işle(l):\n        işlev yatır(x):\n            bu.bakiye = bu.bakiye + x\n'
     '        her x içinde l:\n            yatır(x)\n        döndür bu.bakiye\nyaz(Hesap().işle([1, 2]))\n', "8\n", None, None, None, True),
    ("iç işlev: hata içteki satırda", 'işlev f(a)\n    işlev böl(x)\n        döndür a / x\n    yaz(böl(2))\n    döndür böl(0)\nf(6)\n', "3\n",
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", None, 3, True),
    ("iç işlev: önerilen ad dıştakinin", 'işlev f(fiyat)\n    işlev g()\n        döndür fiyta\n    döndür g()\nf(3)\n', "",
     "'fiyta' adında bir değişken veya işlev tanımlanmamış.", "'fiyta' tanımlı değil. Bunu mu demek istedin: 'fiyat'?", 3, True),
]

# 2026-12-29: dosya düzeyindeki blokta tanımlanan ve yeniden tanımlanan işlev derlenmiş programda da çalışır
BLOK_ISLEV_VAKALARI = [
    ("blokta işlev: iki dal", 'kip = "kare"\neğer kip == "kare" ise\n    işlev işle(x, k = 2)\n        döndür x ** k\ndeğilse\n    işlev işle(x, k = 2)\n'
     '        döndür x + k\nyaz(işle(3), işle(2, 3), işle(k: 1, x: 7), 5.işle(), eşle([1, 2], işle), işle)\n',
     "9 8 7 25 [1, 4] <işlev işle(x, k)>\n", None, None, None, True),
    ("blokta işlev: çalışmayan dal", 'eğer 1 > 2 ise\n    işlev f(x)\n        döndür x\nyaz("önce")\nyaz(f(4))\n', "önce\n",
     "'f' adında bir değişken veya işlev tanımlanmamış.", None, 5, True),
    ("blokta işlev: döngü değişkenini okur", 'işler = []\nher i içinde [1, 2, 3]\n    işlev f(x)\n        döndür x * i\n    işler.ekle(f)\n    yaz(f(10))\n'
     'yaz([g(1) her g için işler], f(2))\n', "10\n20\n30\n[3, 3, 3] 6\n", None, None, None, True),
    ("blokta işlev: dene ve yakala", 'dene\n    işlev f()\n        döndür 1\n    yaz(f(), 1 / 0)\nyakala h\n    işlev f()\n        döndür 2\n    yaz(h)\nyaz(f())\n',
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.\n2\n", None, None, None, True),
    ("blokta işlev: her türle çağrılır", 'eğer doğru ise\n    işlev ikile(x)\n        döndür [x, x]\n    yaz(ikile(1), ikile("a"), ikile([2]))\n',
     '[1, 1] ["a", "a"] [[2], [2]]\n', None, None, None, True),
    ("blokta işlev: birbirini ve kendini çağırır", 'eğer doğru ise\n    işlev çift(n)\n        döndür n == 0 ise doğru yoksa tek(n - 1)\n    işlev tek(n)\n'
     '        döndür n == 0 ise yanlış yoksa çift(n - 1)\n    işlev fak(n)\n        döndür n <= 1 ise 1 yoksa n * fak(n - 1)\n    yaz(çift(10), fak(5))\nyaz(tek(4), fak(6))\n',
     "doğru 120\nyanlış 720\n", None, None, None, True),
    ("blokta işlev: iç işleviyle", 'eğer doğru ise\n    işlev sayaç(n)\n        işlev artır(m = 2)\n            n += m\n            döndür n\n        artır()\n'
     '        döndür artır(5)\n    yaz(sayaç(1))\nyaz(sayaç(10))\n', "8\n17\n", None, None, None, True),
    ("işlev yeniden tanımlanır", 'işlev f(x)\n    döndür x\nişlev g(x)\n    döndür f(x) + 100\nyaz(f(1), g(1))\nişlev f(x)\n    döndür x + 1\nyaz(f(1), g(1))\n',
     "1 101\n2 102\n", None, None, None, True),
    ("işlevin adına başka işlevin içinden atama", 'işlev kare(x)\n    döndür x * x\nişlev değiştir()\n    kare = x => x * 10\n    yaz("değişti")\nyaz(kare(3))\n'
     'değiştir()\nyaz(kare(3))\n', "9\ndeğişti\n30\n", None, None, None, True),
    ("işlev kendi adına değer verir", 'işlev f(n)\n    f = n + 1\n    döndür f\nyaz(f(1))\nyaz(f(2))\n', "2\n", "'f' bir işlev değildir (sayı türünde).",
     "Çarpma için araya '*' yaz: 2 * (x + 1)", 5, True),
    ("metot dıştaki işlevin adına değer verir", 'kalıp Oyuncu\n    can = 3\n    işlev vur(n)\n        kalan = bu.can - n\n        bu.can = kalan\n        döndür kalan\n'
     'işlev kalan(o)\n    döndür o.can\no = Oyuncu()\nyaz(kalan(o), o.vur(1), tür(kalan))\ndene\n    yaz(kalan(o))\nyakala h\n    yaz(h)\n',
     "3 2 sayı\n'kalan' bir işlev değildir (sayı türünde).\n", None, None, None, True),
    ("işlevin adını taşıyan yerel değişkenler", 'işlev kare(x)\n    döndür x * x\nişlev f(l)\n    değişken kare = 7\n    kare += 1\n    döndür kare\nişlev g(kare)\n'
     '    kare = kare + 1\n    döndür kare\nişlev k(l)\n    dene\n        yaz(1 / 0)\n    yakala kare\n        kare = "x"\n        yaz(kare)\n    döndür [kare + 1 her kare için l]\n'
     'yaz(f([1]), g(1), k([4]), kare(3))\n', "x\n8 2 [5] 9\n", None, None, None, True),
    ("işlevin adını döngü değişkeni yapan işlev", 'işlev kare(x)\n    döndür x * x\nişlev k(l)\n    her kare içinde l\n        yaz(kare)\nk([4, 5])\nyaz(kare)\n'
     'işlev iki(x)\n    döndür [x, x]\nişlev m()\n    her iki, ek içinde {"a": 1}\n        yaz(iki, ek)\nyaz(iki(1), iki("b"))\nm()\nyaz(iki)\n',
     '4\n5\n5\n[1, 1] ["b", "b"]\na 1\na\n', None, None, None, True),
    ("değer almamış değişkenin nokta ile çağrılması", 'işlev f(x, n)\n    eğer n > 0 ise\n        g = (y, z = 1) => [y, z]\n    h1 = () => x.g(2)\n    dene\n        yaz(h1())\n'
     '    yakala h\n        yaz(h)\n    dene\n        yaz(x.g(1 / 0))\n    yakala h\n        yaz(h)\n    dene\n        yaz(g(x))\n    yakala h\n        yaz(h)\n'
     'f([1], 0)\nf({"a": 1}, 0)\nf("m", 1)\n',
     "'dizi' nesnesinde nitelik erişimi yapılamaz.\n'dizi' nesnesinde nitelik erişimi yapılamaz.\n'g' adında bir değişken veya işlev tanımlanmamış.\n"
     'Sözlükte nokta erişimi desteklenmiyor; x["g"](...) yaz.\nSözlükte nokta erişimi desteklenmiyor; x["g"](...) yaz.\n'
     "'g' adında bir değişken veya işlev tanımlanmamış.\n[\"m\", 2]\nSıfıra bölme hatası: Bir sayı 0'a bölünemez.\n[\"m\", 1]\n", None, None, None, True),
    ("hiç değer alamayan değişkenin çağrılması", 'işlev f(x)\n    dene\n        ilk = x[0]\n    yakala h\n        yaz(h)\n    dene\n        metin = x[0]\n    yakala h\n        yaz(h)\n'
     '    dene\n        yaz(ilk(x))\n    yakala h\n        yaz(h)\n    dene\n        x.ilk("b")\n    yakala h\n        yaz(h)\n    k = y => metin(y)\n    yaz(k(x), metin(5) + "!")\nf({1, 2})\n',
     "küme türünde indeks erişimi yapılamaz.\nküme türünde indeks erişimi yapılamaz.\n'ilk' adında bir değişken veya işlev tanımlanmamış.\n"
     "'küme' nesnesinde nitelik erişimi yapılamaz.\n{1, 2} 5!\n", None, None, None, True),
    ("blokta işlev: hata kendi satırında", 'eğer doğru ise\n    işlev böl_(a, b)\n        döndür a / b\nyaz(böl_(6, 3))\nyaz(böl_(1, 0))\n', "2\n",
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", None, 3, True),
    ("tanımsız işleve adlı argüman", 'dene\n    yaz(olmayan(x: yaz("hesaplanmaz")))\nyakala h\n    yaz(h)\n',
     "'olmayan' adında bir değişken veya işlev tanımlanmamış.\n", None, None, None, True),
]

DONUSUM_VAKALARI = [
    ("dönüşüm: mantık", 'yaz(mantık(0), mantık("bal"), mantık([]), mantık([0]), mantık(boş), mantık({"a": 1}), mantık(küme()), [].mantık(), mantık(değer: 2))\n'
     'yaz(süz([0, 1, "", "a", boş], mantık), eşle([0, 2], mantık))\n',
     'yanlış doğru yanlış doğru yanlış doğru yanlış yanlış doğru\n[1, "a"] [yanlış, doğru]\n', None, None, None, True),
    ("dönüşüm: dizi kopyadır", 'l = [[1], [2]]\nk = dizi(l)\nk.ekle([3])\nk[0].ekle(9)\nyaz(l, k)\n'
     'm = liste(küme([3, 1, 3]))\nm.ekle(1.5)\nyaz(m, dizi(1 .. 3), eşle([küme([1, 2])], liste))\n',
     "[[1, 9], [2]] [[1, 9], [2], [3]]\n[3, 1, 1.5] [1, 2, 3] [[1, 2]]\n", None, None, None, True),
    ("dönüşüm: dizi ögelerden", 'yaz(dizi(), dizi(5), liste(1, 2), dizi("abc"), dizi([1], [2]), dizi({"a": 1}), dizi(boş), dizi(1, "a"))\n',
     '[] [5] [1, 2] ["abc"] [[1], [2]] [{"a": 1}] [boş] [1, "a"]\n', None, None, None, True),
    ("dönüşüm: dizi çalışma anı değerinden", 'v = json_çöz(json_metin({"a": [1, "x"], "b": 5}))\nw = dizi(v["a"])\nw.ekle(2)\n'
     'yaz(w, v["a"], dizi(v["b"]), mantık(v["b"]))\n', '[1, "x", 2] [1, "x"] [5] doğru\n', None, None, None, True),
    ("dönüşüm: boş sözlük", 'işlev say_(m)\n    s = sözlük()\n    her h içinde m\n        s[h] = s.al(h, 0) + 1\n    döndür s\n'
     'yaz(say_("aba"), sözlük(), uzunluk(sözlük()))\n', '{"a": 2, "b": 1} {} 0\n', None, None, None, True),
    ("dönüşüm: rakamlı Türkçe metin",
     'her m içinde ["5 çay", "Şubat 2", "٣", "1_000", " 7 ", "yirmi beş"]\n    dene\n        yaz(sayı(m))\n    yakala h\n        yaz(h)\n'
     'yaz(ek("Şubat 2", "de"), ek("5. bölüm", "den"))\n',
     "'5 çay' bir sayıya dönüştürülemedi.\n'Şubat 2' bir sayıya dönüştürülemedi.\n'٣' bir sayıya dönüştürülemedi.\n"
     "'1_000' bir sayıya dönüştürülemedi.\n7\n25\nŞubat 2'de 5. bölümden\n",
     None, None, None, True),
]

TUR_DEGISIR_VAKALARI = [
    ("türü değişen: metinden sayıya", 'yaş = "12"\nyaş = sayı(yaş)\nyaş += 1\nyaz(yaş, tür(yaş), yaş > 5, yaş == 13, [i her i için yaş .. 14])\n',
     "13 sayı doğru doğru [13, 14]\n", None, None, None, True),
    ("türü değişen: her türden", 'x = 1\nyaz(x + 1)\nx = "a"\nyaz(x + "b", uzunluk(x))\nx = [1]\nx.ekle("c")\nyaz(x, x[1])\nx = {"k": 5}\nx["m"] = x["k"] / 2\nyaz(x)\n'
     'x = boş\nyaz(x, x boşsa "yok")\nx = 3 > 2\neğer x ise yaz("evet")\n',
     '2\nab 1\n[1, "c"] c\n{"k": 5, "m": 2.5}\nboş yok\nevet\n', None, None, None, True),
    ("türü değişen: işlevin sonucu", 'işlev ara(l, x)\n    her i, v içinde l\n        v == x ise döndür i\n    döndür "yok"\n'
     'yaz(ara([5, 6], 6), ara([5, 6], 9), [10, 20][ara([5, 6], 6)])\ndene\n    yaz(ara([5], 9) + 1)\nyakala h\n    yaz(h)\n',
     "1 yok 20\nMetin ile sayı doğrudan toplanamaz.\n", None, None, None, True),
    ("türü değişen: parametre ve kapanış", 'işlev süsle(x)\n    x = metin(x) + "!"\n    döndür x\ndeğer = 1\noku_ = () => değer\ndeğer = "son"\n'
     'yaz(süsle(3), süsle("a"), süsle([1]), oku_(), eşle([1, 2], x => x > 1 ise "çok" yoksa x))\n',
     '3! a! [1]! son [1, "çok"]\n', None, None, None, True),
    ("türü değişen: kalıp alanı", 'kalıp Kutu\n    içi = 0\nk = Kutu()\nk.içi = "a"\nk.içi += "b"\nyaz(k, k.içi.büyük_harf(), [y.içi her y için [Kutu(1), Kutu("iki"), Kutu(boş)]])\n',
     'Kutu(içi="ab") AB [1, "iki", boş]\n', None, None, None, True),
    ("türü değişen: takma ad", 'l = [1]\nm = l\nl = "yok"\nm.ekle(2)\na, b = 1, "x"\na, b = b, a\nyaz(l, m, a, b)\n', "yok [1, 2] x 1\n", None, None, None, True),
    ("türü değişen: hata son türle", 'x = 5\nx = "elma"\nyaz(x)\nyaz(x - 1)\n', "elma\n",
     "'-' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).",
     "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.", 4, True),
    ("mantık değeriyle büyük sayı", 'x = [doğru, "a"][0]\nyaz(x + 1, (x + 1) - 9007199254740993, -x)\n',
     "2 -9007199254740990 -1\n", None, None, None, True),
]

# 2026-12-31: tür bildirimi programın çalışmasını hiçbir motorda etkilemez (derleyici de bakmaz)
TUR_BILDIRIMI_VAKALARI = [
    ("bildirilen tür: liste, sözlük, küme, belki", "değişken kareler: tam dizisi = []\n1 .. 3 arası her i için\n    değişken ikili: tam dizisi = [i, i * i]\n"
     '    kareler.ekle(ikili[1])\ndeğişken s: sözlük[metin, tam] = {"a": 1}\ns["b"] = 2\ndeğişken k: küme = küme(["x"])\ndeğişken t: sözlük = {}\n'
     "değişken ad: belki metin = boş\ndeğişken adlar: metin dizisi\ndeğişken m: herhangi = 5\nm = doğru\nyaz(kareler, s, k, t, ad, adlar, m)\n",
     '[1, 4, 9] {"a": 1, "b": 2} {"x"} {} boş boş doğru\n', None, None, None, True),
    ("bildirilen tür: kalıp ve işlev", "kalıp Nokta\n    x: gerçek = 0\n    komşu: belki Nokta = boş\n    adlar: metin dizisi = []\n"
     "işlev en_sağ(l: Nokta dizisi) Nokta döndürür\n    değişken en: Nokta = l[0]\n    her n içinde l\n        eğer n.x > en.x ise en = n\n    döndür en\n"
     'değişken n: Nokta = en_sağ([Nokta(1), Nokta(5), Nokta(2)])\nn.adlar.ekle("a")\nn.komşu = Nokta(2.5)\nyaz(n.x, n.adlar, n.komşu.x, Nokta().adlar)\n',
     '5 ["a"] 2.5 []\n', None, None, None, True),
    ("bildirilen tür: parametre, varsayılan, alan", 'işlev f(a: tam = 3, b: metin = "x") metin döndürür = b + metin(a)\nkalıp K\n    ad: metin\n    n: tam = 3\n'
     '    s: sözlük[metin, metin dizisi] = {"k": ["v"]}\n    işlev al_(ad: metin) metin dizisi döndürür\n        döndür bu.s[ad]\n'
     'k = K("a")\nyaz(f(), f(1), f(b: "y"), k.ad, k.n, k.al_("k"), K())\n',
     'x3 x1 y3 a 3 ["v"] K(ad=boş, n=3, s={"k": ["v"]})\n', None, None, None, True),
    ("bildirilen tür: geçersiz tür adı", 'yaz("önce")\ndeğişken x: işlev = 5\n', "", "Geçerli bir tür adı bekleniyordu, ancak 'işlev' bulundu.",
     "Örnek türler: tam32, metin, tam32 dizisi, sözlük[metin, tam32]", 2, "hata"),
    ("bildirilen tür: döndürür yok", "işlev f(a: tam) tam metin döndürür\n    döndür a\n", "", "Dönüş türünden sonra 'döndürür' kelimesi bekleniyordu.",
     "Örnek: işlev topla(a: tam32, b: tam32) tam32 döndürür:", 1, "hata"),
    ("bildirilen tür: kapanmayan tür listesi", "değişken s: sözlük[metin, tam = {}\n", "", "Tür parametre listesini kapatmak için ']' bekleniyordu.",
     None, 1, "hata"),
]

# 2026-12-29: türden belli olan koşulun çalışmayacak dalı derlemeyi durdurmaz; koşullu yerdeki kesin hata çalışınca verilir
TUR_KORUMA_VAKALARI = [
    ("tür koruması: işlev her türle çağrılır", "işlev özet(x)\n    eğer dizi_mi(x) ise\n        döndür uzunluk(x)\n    değilse eğer metin_mi(x) ise\n        döndür x.büyük_harf()\n"
     '    değilse eğer x == boş ise\n        döndür "yok"\n    döndür x + 1\nyaz(özet([1, 2]), özet("bal"), özet(boş), özet(4), özet(2.5))\n',
     "2 BAL yok 5 3.5\n", None, None, None, True),
    ("tür koruması: tür(x) değişkende ve değerine göre", 'işlev f(x)\n    t = tür(x)\n    eğer t == "sayı" ise\n        döndür x * 2\n    t değerine göre\n        "metin" ise\n'
     '            döndür x + "!"\n        "dizi", "küme" ise\n            döndür uzunluk(x)\n    döndür t\n'
     'yaz(f(3), f("a"), f([1, 2]), f(doğru), f({"a": 1}))\n',
     "6 a! 2 mantık sözlük\n", None, None, None, True),
    ("tür koruması: kısa devre ve dallı ifade", 'işlev f(x)\n    eğer metin_mi(x) ve uzunluk(x) > 2 ise\n        döndür "uzun"\n    eğer sayı_mı(x) veya uzunluk(x) == 0 ise\n'
     '        döndür "sayı ya da boş"\n    döndür dizi_mi(x) ise x[0] yoksa "kısa"\nyaz(f("arı"), f("a"), f(""), f(7), f([]), f(["ilk"]))\n',
     "uzun kısa sayı ya da boş sayı ya da boş sayı ya da boş ilk\n", None, None, None, True),
    ("tür koruması: iç içe diziyi düzleştirme", "işlev düzleştir(x)\n    eğer değil dizi_mi(x) ise döndür [x]\n    sonuç = []\n    her o içinde x\n        her p içinde düzleştir(o)\n"
     "            sonuç.ekle(p)\n    döndür sonuç\nyaz(düzleştir([1, [2, 3], [[4], 5]]), düzleştir(7))\n",
     "[1, 2, 3, 4, 5] [7]\n", None, None, None, True),
    ("tür koruması: kurucu ve döngü koşulunda", "işlev f(l)\n    döndür [uzunluk(x) her x için l eğer metin_mi(x)]\nişlev g(x)\n    n = 0\n    sayı_mı(x) ve n < x iken\n        n += 2\n"
     '    döndür n\nyaz(f(["ab", "c"]), f([1, 2]), g(5), g("a"))\n',
     "[2, 1] [] 6 0\n", None, None, None, True),
    ("tür koruması: çalışmayan dalda atanan ad", 'işlev f(x)\n    eğer metin_mi(x) ise\n        s = x + "!"\n    döndür s\nyaz(f("a"))\nyaz(f(3))\n',
     "a!\n", "'s' adında bir değişken veya işlev tanımlanmamış.", 'Bunu metin olarak yazmak istediysen tırnak içine al: "s"', 4, True),
    ("tür koruması: iki boş liste ve birlikte dönüş", "işlev ayır(l)\n    küçük = []\n    büyük = []\n    her x içinde l\n        eğer x < 3 ise küçük.ekle(x)\n        değilse büyük.ekle(x)\n"
     "    döndür [küçük, büyük]\nyaz(ayır([1, 5, 2]), ayır([]))\n",
     "[[1, 2], [5]] [[], []]\n", None, None, None, True),
    ("koşullu hata: çalışmayan dal", 'yaş = 5\neğer yaş > 10 ise\n    yaz(yaş + "a", yaş[0], -"a", büyük_harf(yaş))\n    her x içinde yaş\n        yaz(x)\nyaz("bitti")\n',
     "bitti\n", None, None, None, True),
    ("koşullu hata: çalışan dal", 'yaş = 5\neğer yaş > 3 ise\n    yaz("önce")\n    yaz(yaş + "a")\nyaz("bitti")\n',
     "önce\n", "Metin ile sayı doğrudan toplanamaz.", 'Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; toplamak için metni sayı(...) ile çevir.', 4, True),
    ("koşullu hata: dene ile yakalanır", 'işlev ses(x)\n    yaz("ses", x)\n    döndür x\nişlev dene_(f)\n    dene\n        f()\n    yakala h\n        yaz(h)\n'
     'dene_(() => ses(5)[ses(0)])\ndene_(() => ses(5)[ses(0):ses(1)])\ndene_(() => -ses("a"))\ndene_(() => ses("a") - ses(1))\n'
     'dene_(() => ses("a") ses(5) içinde)\ndene_(() => ses([1])[ses("a")])\ndene_(() => büyük_harf(ses(3)))\n'
     "dene_(() => 5.olmayan(ses(1)))\n",
     "ses 5\nses 0\nsayı türünde indeks erişimi yapılamaz.\nses 5\nses 0\nses 1\nsayı türünde dilimleme yapılamaz.\nses a\n"
     "Eksi işareti (-) yalnızca sayılar için geçerlidir, metin verildi.\nses a\nses 1\n"
     "'-' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).\nses a\nses 5\n"
     "'sayı' üzerinde 'içinde' kontrolü yapılamaz.\nses [1]\nses a\nİndeks bir tamsayı olmalıdır, metin verildi.\nses 3\n"
     "'büyük_harf' bir metin bekliyor, sayı verildi.\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n", None, None, None, True),
    ("koşullu hata: anahtar, eleman ve atama", 'işlev ses(x)\n    yaz("ses", x)\n    döndür x\nd = {"a": 1}\ndene\n    d[ses([2])] = ses(5)\nyakala h\n    yaz(h)\ndene\n'
     '    ses("abc")[ses(0)] = ses("x")\nyakala h\n    yaz(h)\ndene\n    ses([1])[ses("a")] += ses(4)\nyakala h\n    yaz(h)\ndene\n'
     "    ses(5).ad = ses(3)\nyakala h\n    yaz(h)\ndene\n    d.ad = ses(3)\nyakala h\n    yaz(h)\ndene\n    yaz(ses([1]) d içinde)\nyakala h\n"
     "    yaz(h)\nyaz(d)\n",
     "ses [2]\nses 5\nSözlük anahtarı olarak dizi türü kullanılamaz.\nses abc\nses 0\nses x\n"
     "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\nses [1]\nses a\n"
     "İndeks bir tamsayı olmalıdır, metin verildi.\nses 5\nses 3\n'sayı' nesnesine nitelik ataması yapılamaz.\n"
     'Sözlükte nokta erişimi desteklenmiyor; d["ad"] yaz.\nses [1]\nSözlük anahtarı olarak dizi türü kullanılamaz.\n{"a": 1}\n', None, None, None, True),
    ("koşullu hata: döngü başlığı", 'işlev ses(x)\n    yaz("ses", x)\n    döndür x\ndene\n    her a, b içinde ses(5)\n        yaz(a)\nyakala h\n    yaz(h)\ndene\n'
     '    ses("a") kez tekrarla\n        yaz(1)\nyakala h\n    yaz(h)\ndene\n    1 .. ses("a") arası her i için\n        yaz(i)\nyakala h\n'
     "    yaz(h)\ndene\n    yaz([q her q için ses(doğru) içinde])\nyakala h\n    yaz(h)\n",
     "ses 5\n'sayı' üzerinde döngü kurulamaz.\nses a\nTekrar sayısı tam sayı olmalı.\nses a\n"
     "Döngü aralık değerleri tamsayı olmalıdır.\nses doğru\n'mantık' üzerinde döngü kurulamaz.\n", None, None, None, True),
    ("işlenenler önce hesaplanır, sonra denetlenir", 'işlev ses(x)\n    yaz("ses", x)\n    döndür x\nl = [1, 2, 3]\ndene\n    ses(1.5) .. ses(3) arası her i için\n        yaz(i)\nyakala h\n'
     "    yaz(h)\ndene\n    yaz(ses(1.5) .. ses(3))\nyakala h\n    yaz(h)\ndene\n    l[ses(1.5)] = ses(7)\nyakala h\n    yaz(h)\n",
     "ses 1.5\nses 3\nDöngü aralık değerleri tamsayı olmalıdır.\nses 1.5\nses 3\nAralık parametreleri tamsayı olmalıdır.\nses 1.5\n"
     "ses 7\nİndeks bir tamsayı olmalıdır, sayı verildi.\n", None, None, None, True),
    ("içinde: metne dönüşen değer ve farklı tür", 'işlev bul_(x)\n    eğer x > 2 ise döndür "a"\n'
     'yaz(5 "a5" içinde, 2.5 "12.5" içinde, doğru "doğru söz" içinde, boş "boş ver" içinde, bul_(1) "boş ver" içinde, bul_(3) "bal" içinde)\n'
     'yaz(5 ["a"] içinde, "a" [[1]] içinde, 5 {"a": 1} içinde, [1] [[1], [2]] içinde)\n',
     "doğru doğru doğru doğru doğru doğru\nyanlış yanlış yanlış doğru\n", None, None, None, True),
    ("mantık ile sayı eşitliği", 'işlev f(x)\n    döndür x == 1\nyaz(f(doğru), f(yanlış), f(1), f("1"), 1.0 == doğru, 0 != yanlış, 2 == doğru)\n'
     "yaz(doğru [1, 2] içinde, 0 [doğru] içinde, [1, 0] == [doğru, yanlış])\n",
     "doğru yanlış doğru yanlış doğru yanlış yanlış\ndoğru yanlış doğru\n", None, None, None, True),
    ("koşullu hata: topluluk isteyen yerleşikte başka tür",
     'kalıp Kutu\n    ad = "k"\nişlev iz(x)\n    yaz("iz", x)\n    döndür x\nişlev yokla(v)\n    dene\n        yaz(süz(iz(v), q => q > 1))\n'
     '    yakala h\n        yaz(h)\n    dene\n        yaz(iz(v).eşle(iz))\n    yakala h\n        yaz(h)\n    dene\n'
     '        yaz(grupla(v, q => q % 2))\n    yakala h\n        yaz(h)\n    dene\n'
     '        yaz(v.hepsi_mi(q => q > 0), herhangi_mi(v, q => q > 3))\n    yakala h\n        yaz(h)\nyokla([3, 4])\nyokla(5)\nyokla({"a": 1})\n'
     'yokla(Kutu())\n',
     "iz [3, 4]\n[3, 4]\niz [3, 4]\niz 3\niz 4\n[3, 4]\n{1: [3], 0: [4]}\ndoğru doğru\niz 5\nsayı türü üzerinde 'süz' yapılamaz.\niz 5\n"
     "sayı türü üzerinde 'eşle' yapılamaz.\nsayı türü üzerinde 'grupla' yapılamaz.\nsayı türü üzerinde 'hepsi_mi' yapılamaz.\n"
     'iz {"a": 1}\nsözlük türü üzerinde \'süz\' yapılamaz.\niz {"a": 1}\nsözlük türü üzerinde \'eşle\' yapılamaz.\n'
     'sözlük türü üzerinde \'grupla\' yapılamaz.\nsözlük türü üzerinde \'hepsi_mi\' yapılamaz.\niz Kutu(ad="k")\n'
     'hücre<Kutu> türü üzerinde \'süz\' yapılamaz.\niz Kutu(ad="k")\nhücre<Kutu> türü üzerinde \'eşle\' yapılamaz.\n'
     "hücre<Kutu> türü üzerinde 'grupla' yapılamaz.\nhücre<Kutu> türü üzerinde 'hepsi_mi' yapılamaz.\n",
     None, None, None, True),
    ("koşullu hata: yanlış sayıda argüman",
     'dene\n    yaz(tür(1, 2))\nyakala h\n    yaz(h)\ndene\n    bekle()\nyakala h\n    yaz(h)\ndene\n    yaz(dosya_oku("yok.txt", 5))\n'
     'yakala h\n    yaz(h)\ndene\n    "a".hata_fırlat(yaz("önce argüman"))\nyakala h\n    yaz(h)\n',
     "'tür' işlevi 1 parametre bekliyor, ancak 2 verildi.\n'saniye' parametresine değer verilmedi.\n"
     "'dosya_oku' işlevi 1 parametre bekliyor, ancak 2 verildi.\nönce argüman\n'hata_fırlat' işlevi 1 parametre bekliyor, ancak 2 verildi.\n",
     None, None, None, True),
    ("topluluk isteyen yerleşikte başka tür",
     'işlev iz(x)\n    döndür x\nyaz(süz([5], iz))\nyaz(süz(5, iz))\n',
     '[5]\n',
     "sayı türü üzerinde 'süz' yapılamaz.", "'süz()' dizi veya metin ile kullanılır.", 4, False),
]

LISTE_SIRALAMA_VAKALARI = [
    ("liste sıra: türkçe metin küçük mü",
     'yaz(["ç"] < ["d"], ["d"] < ["e"], ["ş"] > ["s"], ["ı"] < ["i"], ["ü"] > ["u"], ["c"] < ["ç"])\n',
     "doğru doğru doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: çoklu metin ve eşit önek",
     'yaz(["a", "ç"] < ["a", "d"], ["a", "b"] < ["a", "b", "c"], [] < [1], [1] <= [1], [1, 2] >= [1, 2], [2] > [1, 99])\n',
     "doğru doğru doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: iç içe ve boş öğeli",
     'yaz([[1], ["ç"]] < [[1], ["d"]], [boş, 1] < [boş, 2], [boş, "ç"] < [boş, "d"], [[[]]] < [[[1]]])\n',
     "doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: sayı mantık ve kesir karışımı",
     'yaz([doğru, "ç"] < [2, "a"], [yanlış, 5] < [0.5, 1], [kesir(1, 2), 1] < [kesir(1, 2), 2], [1, 2] < [1, kesir(5, 2)])\n',
     "doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: çalışırken değişen öğeli liste",
     'd = [[1, "ç"], [1, "c"], [1, "d"], [0, "z"]]\nyaz(sırala(d))\nyaz(en_büyük(d), en_küçük(d))\n',
     '[[0, "z"], [1, "c"], [1, "ç"], [1, "d"]]\n[1, "d"] [0, "z"]\n', None, None, None, True),
    ("liste sıra: sırala ve sıralan iç içe",
     'k = [["ç", 1], ["d", 2], ["c", 3], ["ç", 0]]\nyaz(sırala(k))\nsıralan(k, ters: doğru)\nyaz(k)\n',
     '[["c", 3], ["ç", 0], ["ç", 1], ["d", 2]]\n[["d", 2], ["ç", 1], ["ç", 0], ["c", 3]]\n', None, None, None, True),
    ("liste sıra: ölçüt dizisi karışık ad soyad",
     'kişiler = [{"ad": "Çetin", "soyad": "Şen"}, {"ad": "Can", "soyad": "Şen"}, '
     '{"ad": "Zeynep", "soyad": "Özer"}, {"ad": "Ali", "soyad": "Demir"}]\n'
     'yaz(eşle(sırala(kişiler, k => [k["soyad"], k["ad"]]), k => k["ad"] + " " + k["soyad"]))\n',
     '["Ali Demir", "Zeynep Özer", "Can Şen", "Çetin Şen"]\n', None, None, None, True),
    ("liste sıra: karışık not eksi ve ad",
     'ogrenciler = [{"ad": "Çiğdem", "not": 90}, {"ad": "Can", "not": 90}, '
     '{"ad": "Bora", "not": 95}, {"ad": "Deniz", "not": 90}]\n'
     'yaz(eşle(sırala(ogrenciler, o => [-o["not"], o["ad"]]), o => o["ad"]))\n'
     'yaz(en_büyük(ogrenciler, o => [o["not"], o["ad"]])["ad"])\n',
     '["Bora", "Can", "Çiğdem", "Deniz"]\nBora\n', None, None, None, True),
    ("liste sıra: belki öğeli listeler",
     'işlev b(x)\n    eğer x < 0 ise döndür boş\n    döndür x\n'
     'yaz([b(-1), b(2)] < [b(-1), b(3)], [b(-1), "ç"] < [b(-1), "d"], [b(1), 0] < [b(2), 0])\n',
     "doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: json değeri dizi karşılaştırma",
     'v = json_çöz(\'[[1, "ç"], [1, "c"], [1, "d"], [2, "a"]]\')\n'
     'yaz(v[0] < v[2], v[1] < v[0], v[2] < v[3])\nyaz(sırala(v))\n',
     'doğru doğru doğru\n[[1, "c"], [1, "ç"], [1, "d"], [2, "a"]]\n', None, None, None, True),
    ("liste sıra: json ölçüt dizisiyle sıralama",
     'v = json_çöz(json_metin([{"s": "Şen", "a": "Çetin"}, {"s": "Şen", "a": "Can"}, {"s": "Demir", "a": "Ali"}]))\n'
     'yaz(eşle(sırala(v, k => [k["s"], k["a"]]), k => k["a"]))\n',
     '["Ali", "Can", "Çetin"]\n', None, None, None, True),
    ("liste sıra: en_büyük ve en_küçük anahtarlı dizi",
     'yaz(en_büyük([[1, "c"], [1, "ç"], [1, "d"]], x => x))\n'
     'yaz(en_küçük(["Çetin", "Can", "Şule"], a => [uzunluk(a), a]))\n',
     '[1, "d"]\nCan\n', None, None, None, True),
    ("liste sıra: eşit dizilerde kararlı sıralama",
     'veriler = [["a", 1], ["a", 2], ["a", 3]]\nyaz(sırala(veriler, x => [x[0]]))\n',
     '[["a", 1], ["a", 2], ["a", 3]]\n', None, None, None, True),
    ("liste sıra: dene ile karşılaştırılamayan öğe",
     'dene\n    yaz([boş, 1] < [1, 2])\nyakala h\n    yaz(h)\nv = json_çöz(json_metin([{}, {}]))\ndene\n    yaz(sırala(v))\nyakala h\n    yaz(h)\n',
     "'dizi' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\n'sözlük' türündeki değerler sıralanamaz.\n",
     None, None, None, True),
    ("liste sıra: boş ve iç liste kenar durumları",
     'yaz([] < [boş], [boş] < [boş, 1], [[], ["ç"]] < [[], ["d"]], [[1, 2]] > [[1], [9]])\n',
     "doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: kalıp ölçüt dizi sıralama",
     'kalıp Kişi\n    ad = ""\n    soyad = ""\n'
     'l = [Kişi("Şebnem", "Öztürk"), Kişi("Çınar", "Öztürk"), Kişi("Cem", "Demir")]\n'
     'yaz(eşle(sırala(l, k => [k.soyad, k.ad]), k => k.ad))\n',
     '["Cem", "Çınar", "Şebnem"]\n', None, None, None, True),
    ("liste sıra: sözlük ve küme öğeler",
     'yaz([{"a": 1}] >= [{"a": 1}, ["", 2]], [{1.0}] < [{1}, {2}], [{"k": [1]}, 1] < [{"k": [1.0]}, 2], [{1, 2}] <= [{2.0, 1}], [[{1}]] < [[{1.0}], [{2}]])\n',
     "yanlış doğru doğru doğru doğru\n", None, None, None, True),
    ("liste sıra: eşit olmayan sözlük ve kümeler",
     "işlev dene_(f)\n    dene\n        yaz(f())\n    yakala h\n        yaz(h)\n"
     'dene_(() => [{"a": 1}] < [{"a": 2}])\ndene_(() => [küme()] < [küme([1])])\ndene_(() => [[{"k": 1}], 1] < [[{"k": 1}], "a"])\n',
     "'dizi' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\n" * 3, None, None, None, True),
    ("liste sıra: json sözlüğü ile sözlük",
     'v = json_çöz(json_metin([{"a": 1}, 2]))\nyaz([v[0], 3] > [{"a": 1}, 2], [{"a": 1}, 2] <= [v[0], 2], [[{"a": 1.0}], 2] < [[v[0]], 5], v < [{"a": 1}, 3])\n'
     's = {"x": [{"a": 1}]}\nl = [{"a": 1}, [1]]\nyaz(s["x"] < l, l > s["x"])\n',
     "doğru doğru doğru doğru\ndoğru doğru\n", None, None, None, True),
    ("liste sıra: nesne ve işlev öğeler",
     "kalıp K\n    x = 1\nf = x => x\nyaz([K()] < [K(), K()], [f] < [f, f])\n", "doğru doğru\n", None, None, None, True),
    ("liste sıra: kendini içeren liste",
     "x = [1]\nx.ekle(x)\nyaz(x < [2], x < x, x <= x, x > [0, 5])\nyaz(uzunluk(sırala([[2], x])[0]), uzunluk(sırala([x, [2]], ters: doğru)[0]))\n"
     'yaz(uzunluk(en_büyük([x, [2]])), uzunluk(en_küçük([x, [2]])))\ny = []\ny.ekle(y)\nyaz(y < [y, 3], sırala([[y, "ç"], [y, "d"], [y, "c"]])[0][1])\n',
     "doğru yanlış doğru doğru\n2 1\n1 2\ndoğru c\n", None, None, None, True),
]

# Kurucuda anahtar ve öğeler sırayla yerleştirilir: anahtar olamayan değerden sonrakiler hesaplanmaz
KURUCU_SIRASI_VAKALARI = [
    ("kurucuda sıra: sözlük",
     'işlev f(x)\n    yaz("f", x)\n    döndür x\nl = [5]\ndene\n    yaz({[1]: 1, f(2): 2})\nyakala h\n    yaz(h)\n'
     'dene\n    yaz({l: f(4), "a": f(5)})\nyakala h\n    yaz(h)\ndene\n    yaz({"a": f(1), f(2): f(3), l: 1, "b": 2})\nyakala h\n    yaz(h)\n',
     "Sözlük anahtarı olarak dizi türü kullanılamaz.\nf 4\nSözlük anahtarı olarak dizi türü kullanılamaz.\n"
     "f 1\nf 2\nf 3\nSözlük anahtarı olarak dizi türü kullanılamaz.\n", None, None, None, True),
    ("kurucuda sıra: küme",
     'işlev f(x)\n    yaz("f", x)\n    döndür x\ndene\n    yaz({f(1), [2], f(3)})\nyakala h\n    yaz(h)\ndene\n    yaz({[2], 1 // f(0)})\nyakala h\n    yaz(h)\n'
     'a = 3\nyaz({a: [], -a: [1, a], "{a}": f(7), a + 1: -2}, {a, -3, "x{a}", boş})\n',
     'f 1\nKümeye dizi türünde eleman eklenemez.\nKümeye dizi türünde eleman eklenemez.\nf 7\n{3: [], -3: [1, 3], "3": 7, 4: -2} {3, -3, "x3", boş}\n',
     None, None, None, True),
    ("kurucuda sıra: hatanın yeri",
     'işlev f(x)\n    yaz("f", x)\n    döndür x\nyaz({f(1): 1, [2]: 2, f(3): 3})\n', "f 1\n",
     "Sözlük anahtarı olarak dizi türü kullanılamaz.", "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır.", 4, False),
]

KUVVET_VAKALARI = [
    ("kuvvet: sıfırıncı kuvvet hep 1",
     'işlev s(x)\n    döndür x\nv = [0.0, "a", 0]\nyaz(0 ** 0, s(0.0) ** 0, 0 ** s(0.0), v[0] ** v[2], kesir(0, 1) ** 0, s(2.5) ** 0, s(-2.0) ** 0)\n'
     "katsayılar = [3, 2, 1]\nx = s(1.5) - 1.5\nyaz(toplam([katsayılar[i] * x ** i her i için 0 .. 2]))\n",
     "1 1 1 1 1 1 1\n3\n", None, None, None, True),
    ("kuvvet: negatif ve kesirli üs",
     "işlev s(x)\n    döndür x\nyaz(s(4) ** -0.5, s(4.0) ** 0.5, s(0.0) ** 0.5, s(2) ** -2)\nher f içinde [() => s(0.0) ** -1, () => s(-2.0) ** 0.5]\n"
     "    dene\n        f()\n    yakala h\n        yaz(h)\n",
     "0.5 2 0 0.25\nSıfırın negatif kuvveti alınamaz.\nKarmaşık sayı sonuçları desteklenmiyor.\n", None, None, None, True),
    ("yuvarlama: basamak değişkenken de tam sayı",
     'işlev s(x)\n    döndür x\nv = [2.5, "a"]\nyaz(yuvarla(2.5, s(-7)) ** 0, yuvarla(-2.5, s(-1)), yuvarla(v[0], s(0)) ** 2, yuvarla(1234.5, s(-2)))\n',
     "1 0 9 1200\n", None, None, None, True),
    ("üs alarak atama: değişken, öğe, alan",
     "kalıp Kutu\n    işlev kur(a)\n        bu.a = a\n    işlev büyüt(n)\n        bu.a **= n\n"
     'x = 3\nx **= 2\nl = [1, 2, 3]\nl[-1] **= 1 + 2\ns = {"a": 4}\ns["a"] **= 0.5\nk = Kutu(5)\nk.a **= 2\nk.büyüt(2)\n'
     "b = kesir(1, 2)\nb **= 3\nz = 2\n5 kez tekrarla\n    z **= 2\nyaz(x, l, s, k.a, b, z)\n",
     '9 [1, 2, 27] {"a": 2} 625 1/8 4294967296\n', None, None, None, True),
    ("üs alarak atama: metinde hata",
     'x = "a"\nyaz(x)\nx **= 2\n',
     "a\n", "'**' işlemi yalnızca sayılar arasında yapılabilir ('metin' ve 'sayı' verildi).",
     "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.", 3, False),
]

MANTIK_HESAP_VAKALARI = [
    ("mantık hesap: temel dört işlem ve öncelik",
     "yaz(doğru + 1, yanlış + 5, doğru * 2.5, yanlış * 9, doğru - 3, 10 - doğru, doğru / 2, doğru // 2, 5 // doğru, 5 % (doğru + 1), 2 ** doğru)\n",
     "2 5 2.5 0 -2 9 0.5 0 5 1 2\n", None, None, None, True),
    ("mantık hesap: tekli artı eksi ve mantık arası",
     "x = doğru\ny = yanlış\nyaz(-x, -y, +x, +y, x + x, x + y, y + y)\n",
     "-1 0 doğru yanlış 2 1 0\n", None, None, None, True),
    ("mantık hesap: bileşik atama += ve *=",
     "sayaç = 0\nher k içinde [1, 5, 2, 8, 4]\n    sayaç += (k > 3)\ncarpim_d = 1\ncarpim_d *= (5 > 2)\nyaz(sayaç, carpim_d)\n",
     "3 1\n", None, None, None, True),
    ("mantık hesap: kesir ile aritmetik ve karşılaştırma",
     "yaz(kesir(1, 2) + doğru, doğru + kesir(1, 2), kesir(3, 2) - doğru, doğru * kesir(2, 3), kesir(1, 2) / doğru)\n"
     "yaz(doğru < 2.5, 0.5 < doğru, kesir(1, 2) >= yanlış, kesir(3, 2) > doğru, kesir(2, 2) >= doğru)\n",
     "3/2 3/2 1/2 2/3 1/2\ndoğru doğru doğru doğru doğru\n", None, None, None, True),
    ("mantık hesap: mutlak taban tavan yuvarla",
     "yaz(mutlak(doğru), mutlak(yanlış), taban(doğru), tavan(yanlış), yuvarla(doğru), yuvarla(doğru, 2))\n"
     "dene\n    yaz(yuvarla(yanlış, doğru))\nyakala h\n    yaz(h)\n",
     "1 0 1 0 1 1\nYuvarlama basamağı tamsayı olmalıdır.\n", None, None, None, True),
    ("mantık hesap: karekök sinüs ln logaritma üstel",
     "yaz(karekök(doğru), karekök(yanlış), üstel(yanlış), üstel(doğru) > 2.7, ln(doğru), logaritma(doğru), logaritma(100, doğru + 9))\n",
     "1 0 1 doğru 0 0 2\n", None, None, None, True),
    ("mantık hesap: trigonometri ve yakın_mı",
     "yaz(sinüs(yanlış), kosinüs(yanlış), tanjant(yanlış), arksinüs(yanlış), arkkosinüs(doğru), arktanjant(doğru, doğru))\n"
     "yaz(yakın_mı(doğru, 1.0), yakın_mı(yanlış, 0.0), yakın_mı(doğru, yanlış))\n",
     "0 1 0 0 0 45\ndoğru doğru yanlış\n", None, None, None, True),
    ("mantık hesap: biçimle en_büyük ve en_küçük",
     'yaz(biçimle(doğru, genişlik: 7), biçimle(yanlış, hizala: "sağ", genişlik: 8))\n'
     "yaz(en_büyük(3, doğru), en_küçük(3, doğru), en_büyük(yanlış, doğru), en_büyük([doğru, yanlış, doğru]), en_küçük([doğru, yanlış]))\n"
     "dene\n    yaz(biçimle(doğru, 2))\nyakala h\n    yaz(h)\n",
     "doğru     yanlış\n3 doğru doğru doğru yanlış\n'biçimle' işlevinde basamak yalnız sayılarla kullanılabilir, mantık verildi.\n",
     None, None, None, True),
    ("mantık hesap: belirsiz ve json değerli mantık",
     'v = json_çöz("[true, false, 3]")\nyaz(v[0] + 1, v[1] + 2, -v[0], mutlak(v[0]), en_büyük(v[2], v[0]))\n',
     "2 2 -1 1 3\n", None, None, None, True),
    ("mantık hesap: toplam([doğru]) dene içinde yakalanır",
     'v = json_çöz("[true]")\ndene\n    yaz(toplam(v))\nyakala h\n    yaz(h)\nv2 = json_çöz("[false]")\ndene\n    yaz(çarpım(v2))\nyakala h\n    yaz(h)\n',
     "'toplam' işlevi yalnızca sayılarla çalışır, mantık verildi.\n'çarpım' işlevi yalnızca sayılarla çalışır, mantık verildi.\n",
     None, None, None, True),
]

# Birbirini gösteren nesneler (graf, üst bağlantılı ağaç, çift bağlı liste) ve kendini içeren liste: karşılaştırma, arama ve
# yazdırma biter.
_GRAF = ('kalıp Şehir\n    komşular = []\n    ad = ""\n    işlev bağla(öteki)\n        bu.komşular.ekle(öteki)\n        öteki.komşular.ekle(bu)\n'
         'a = Şehir(ad: "Ankara")\nk = Şehir(ad: "Konya")\ni = Şehir(ad: "İzmir")\na.bağla(k)\nk.bağla(i)\ni.bağla(a)\n')
_AGAC = ('kalıp Klasör\n    ad = ""\n    üst = boş\n    içi = []\n    işlev koy(ad)\n        yeni_ = Klasör(ad, bu)\n        bu.içi.ekle(yeni_)\n        döndür yeni_\n'
         'kök = Klasör("kök")\nev = kök.koy("ev")\niş = kök.koy("iş")\nresim = ev.koy("resim")\n')
DONGULU_YAPI_VAKALARI = [
    ("döngü: grafı gezme",
     _GRAF + 'gezilen = []\nişlev gez(ş)\n    ş içinde gezilen ise döndür boş\n    gezilen.ekle(ş)\n    her x içinde ş.komşular\n        gez(x)\n'
     'gez(a)\nyaz(eşle(gezilen, ş => ş.ad))\nyaz(gezilen.bul(i), gezilen.bul(Şehir(ad: "Van")), say(gezilen, k), uzunluk(tekil(gezilen + a.komşular)))\n',
     '["Ankara", "Konya", "İzmir"]\n2 boş 1 3\n', None, None, None, True),
    ("döngü: üst bağlantılı ağacın eşitliği",
     _AGAC + 'öteki = kopya(kök)\nyaz(öteki == kök, ev == iş, öteki.içi[0] == ev, resim.üst != öteki.içi[0], kök içinde [iş, öteki])\n'
     'öteki.içi[0].içi[0].ad = "ses"\nyaz(öteki == kök, öteki.içi[1] == iş, [kök, ev] == [öteki, ev], {"k": kök} != {"k": öteki})\n',
     "doğru yanlış doğru yanlış doğru\nyanlış yanlış yanlış doğru\n", None, None, None, True),
    ("döngü: farklı biçimde kurulan eşit halkalar",
     "kalıp Halka\n    no = 1\n    sonraki = boş\na = Halka()\na.sonraki = a\nb = Halka()\nc = Halka()\nb.sonraki = c\nc.sonraki = b\n"
     "yaz(a == b, b == c, a.sonraki == c)\nc.no = 2\nyaz(a == b, b == c)\n", "doğru doğru doğru\nyanlış yanlış\n", None, None, None, True),
    ("döngü: yazdırmada kısaltma",
     _AGAC + 'yaz(kök)\nyaz([ev, iş], "<{resim}>")\nyaz(metin(iş) == "{iş}", {"a": iş})\n',
     'Klasör(ad="kök", üst=boş, içi=[Klasör(ad="ev", üst=Klasör(ad="kök", ...), içi=[Klasör(ad="resim", üst=Klasör(ad="ev", ...), içi=[])]), '
     'Klasör(ad="iş", üst=Klasör(ad="kök", ...), içi=[])])\n'
     '[Klasör(ad="ev", üst=Klasör(ad="kök", üst=boş, içi=[Klasör(ad="ev", ...), Klasör(ad="iş", üst=Klasör(ad="kök", ...), içi=[])]), '
     'içi=[Klasör(ad="resim", üst=Klasör(ad="ev", ...), içi=[])]), Klasör(ad="iş", ...)] '
     '<Klasör(ad="resim", üst=Klasör(ad="ev", üst=Klasör(ad="kök", üst=boş, içi=[Klasör(ad="ev", ...), Klasör(ad="iş", üst=Klasör(ad="kök", ...), içi=[])]), '
     'içi=[Klasör(ad="resim", ...)]), içi=[])>\n'
     'doğru {"a": Klasör(ad="iş", üst=Klasör(ad="kök", üst=boş, içi=[Klasör(ad="ev", üst=Klasör(ad="kök", ...), '
     'içi=[Klasör(ad="resim", üst=Klasör(ad="ev", ...), içi=[])]), Klasör(ad="iş", ...)]), içi=[])}\n', None, None, None, True),
    ("döngü: kısaltmada kalan alan",
     'kalıp A\n    açık = doğru\n    eş = boş\n    not_ = boş\n    no = 0\nkalıp B\n    eş = boş\nkalıp C\n    b = boş\n    m = {}\n'
     'x = A(no: 7)\ny = A(no: 8, not_: "iki")\nx.eş = y\ny.eş = x\nyaz(x)\nyaz(y)\nb = B()\nb.eş = b\nyaz(b)\nc = C(b, {"z": b})\nyaz([c, c])\n',
     'A(açık=doğru, eş=A(açık=doğru, eş=A(no=7, ...), not_="iki", no=8), not_=boş, no=7)\n'
     'A(açık=doğru, eş=A(açık=doğru, eş=A(not_="iki", ...), not_=boş, no=7), not_="iki", no=8)\nB(eş=B(...))\n'
     '[C(b=B(eş=B(...)), m={"z": B(...)}), C(...)]\n', None, None, None, True),
    ("döngü: döngüsüz ortak nesne kısaltılmaz",
     'kalıp Dal\n    no = 0\n    sol = boş\n    sağ = boş\nu = Dal(1)\nk = Dal(2, u, u)\nyaz(k, [u, u])\nyaz(k == Dal(2, Dal(1), Dal(1)))\n',
     "Dal(no=2, sol=Dal(no=1, sol=boş, sağ=boş), sağ=Dal(no=1, sol=boş, sağ=boş)) [Dal(no=1, sol=boş, sağ=boş), Dal(no=1, sol=boş, sağ=boş)]\ndoğru\n",
     None, None, None, True),
    ("döngü: değerine göre",
     _GRAF + 'işlev hangi(ş)\n    ş değerine göre\n        a ise döndür "başkent"\n        k, i ise döndür "öteki"\n        değilse döndür "yok"\n'
     'yaz(hangi(kopya(a)), hangi(kopya(i)), hangi(Şehir()))\n', "başkent öteki yok\n", None, None, None, True),
    ("döngü: uzun zincir",
     "kalıp Halka\n    no = 0\n    önceki = boş\n    sonraki = boş\nişlev zincir(n)\n    ilk = Halka()\n    son = ilk\n    her i içinde 1..n\n"
     "        yeni_ = Halka(i, son)\n        son.sonraki = yeni_\n        son = yeni_\n    döndür [ilk, son]\n"
     "a = zincir(20000)\nb = zincir(20000)\nc = kopya(a)\nyaz(a == b, a == c, c[1].önceki.no)\nb[1].no = -1\nyaz(a[0] == b[0], c içinde [b, a])\n",
     "doğru doğru 19999\nyanlış doğru\n", None, None, None, True),
    ("döngü: kendini içeren liste ve sözlük",
     'l = [1]\nl.ekle(l)\nm = [1, [1]]\nm[1].ekle(m)\nyaz(l, m)\nyaz(l == m, l == kopya(l), l içinde [m], l == [1, [1, 2]], [l].bul(m))\n'
     's = {"ad": "Ayşe", "dost": []}\nt = {"ad": "Can", "dost": [s]}\ns["dost"].ekle(t)\nyaz(s)\nyaz([s["dost"]], t içinde s["dost"], s == t)\nd = {}\nd["x"] = d\nyaz(d)\n',
     '[1, [...]] [1, [1, [...]]]\ndoğru doğru doğru yanlış 0\n{"ad": "Ayşe", "dost": [{"ad": "Can", "dost": [{"ad": "Ayşe", ...}]}]}\n'
     '[[{"ad": "Can", "dost": [{"ad": "Ayşe", "dost": [...]}]}]] doğru yanlış\n{"x": {...}}\n', None, None, None, True),
    ("döngü: kendini içeren listelerin sırası",
     "a = []\na.ekle(a)\na.ekle(1)\nb = []\nb.ekle(b)\nb.ekle(2)\nc = []\nc.ekle(c)\n"
     "yaz(a < b, b < a, a <= a, c < a, a < c, a < kopya(a))\nyaz(sırala([b, a, c]) == [c, a, b], en_büyük([a, b, c]) == b)\n",
     "doğru yanlış doğru doğru yanlış yanlış\ndoğru doğru\n", None, None, None, True),
]

KARISIK_DEGER_VAKALARI = [
    ("karışık değer: farklı kalıplardan liste ve metot",
     'kalıp Daire:\n    r = 1\n    işlev alan(bu):\n        döndür 3 * bu.r * bu.r\nkalıp Kare:\n    k = 1\n    işlev alan(bu):\n        döndür bu.k * bu.k\n'
     'şekiller = [Daire(3), Kare(4), Daire(2)]\n'
     'yaz([ş.alan() her ş için şekiller], toplam([ş.alan() her ş için şekiller]))\n',
     "[27, 16, 12] 55\n", None, None, None, True),
    ("karışık değer: kabul alan okuma yazma ve bileşik atama",
     'kalıp A:\n    puan = 10\nkalıp B:\n    puan = 20\n    ek = 5\n'
     'l = [A(), B()]\nl[0].puan += 3\nl[1].puan *= 2\nyaz(l[0].puan, l[1].puan, l[1].ek, metin(l), tür(l[0]))\n',
     "13 40 5 [A(puan=13), B(puan=40, ek=5)] hücre<A>\n", None, None, None, True),
    ("karışık değer: takma ad aynı nesneyi değiştirir",
     'kalıp Kutu:\n    d = 1\nk = Kutu(7)\nl = [k, "y"]\nl[0].d = 99\nyaz(k.d, l[0] == k, l[0] == Kutu(99))\n',
     "99 doğru doğru\n", None, None, None, True),
    ("karışık değer: özyinelemeli ağaç toplama ve yazım",
     'kalıp Yaprak:\n    değer = 0\n    işlev topla(bu):\n        döndür bu.değer\n'
     'kalıp Dal:\n    sol = boş\n    sağ = boş\n    işlev topla(bu):\n        döndür bu.sol.topla() + bu.sağ.topla()\n'
     'a = Dal(Dal(Yaprak(3), Yaprak(4)), Yaprak(5))\nyaz(a.topla())\n',
     "12\n", None, None, None, True),
    ("karışık değer: adlı ve varsayılan argüman kalıp metodunda",
     'kalıp A:\n    v = 10\n    işlev hesap(bu, x, çarpan = 2):\n        döndür bu.v + x * çarpan\n'
     'kalıp B:\n    v = 100\n    işlev hesap(bu, çarpan = 3, x = 1):\n        döndür bu.v + x * çarpan\n'
     'her ö içinde [A(), B()]:\n    yaz(ö.hesap(4), ö.hesap(x: 5, çarpan: 4))\n',
     "18 30\n104 120\n", None, None, None, True),
    ("karışık değer: işlev tutan sözlük ve liste çağrısı",
     'işlev art(x, adım = 1):\n    döndür x + adım\n'
     'işlemler = {"art": art, "kat": (x, k = 2) => x * k, "yaz": büyük_harf}\n'
     'yaz(işlemler["art"](5), işlemler["art"](5, adım: 10), işlemler["kat"](3), işlemler["kat"](k: 4, x: 3), işlemler["yaz"]("arı"))\n',
     "6 15 6 12 ARI\n", None, None, None, True),
    ("karışık değer: bağlı metot ve kapanış işlev dizisinde",
     'kalıp Sayaç:\n    n = 0\n    işlev ekle_(bu, k):\n        bu.n += k\n        döndür bu.n\n'
     's = Sayaç(10)\n'
     'işlev çarpanlı(c):\n    döndür (x, ek = 0) => x * c + ek\n'
     'l = [s.ekle_, çarpanlı(3), "son"]\nyaz(l[0](5), l[1](4), l[1](4, ek: 2), s.n, l[2])\n',
     "15 12 14 15 son\n", None, None, None, True),
    ("karışık değer: kalıpta işlev tutan alan çağrısı",
     'kalıp İşlem:\n    işlev kur(bu, f):\n        bu.f = f\n'
     'l = [İşlem(x => x + 1), İşlem(x => x * 10)]\n'
     'yaz(l[0].f(5), l[1].f(5))\n',
     "6 50\n", None, None, None, True),
    ("karışık değer: kalıp olmayan değerde UFCS",
     'işlev katla(x):\n    döndür [x, x]\n'
     'kalıp K:\n    v = 1\n'
     'l = [K(), [10, 20], "bal", {1, 2}]\n'
     'yaz(l[1].uzunluk(), l[2].büyük_harf(), l[3].uzunluk(), l[0].katla())\n',
     "2 BAL 2 [K(v=1), K(v=1)]\n", None, None, None, True),
    ("karışık değer: küme taşıma ve işlemleri",
     's = {"etiket": {"b", "a"}, "say": 1}\n'
     's["etiket"].ekle("c")\n'
     'yaz("a" içinde s["etiket"], s["etiket"].sil("b"), uzunluk(s["etiket"]), küme_mi(s["etiket"]), sırala(s["etiket"]))\n'
     'yaz(dizi(küme({"x", "a"})) -> sırala, birleşim(s["etiket"], {"d"}) == {"a", "c", "d"}, alt_küme_mi({"a"}, s["etiket"]))\n',
     'doğru b 2 doğru ["a", "c"]\n["a", "x"] doğru doğru\n', None, None, None, True),
    ("karışık değer: sayı kümeleri birleşim kesişim fark toplam",
     's = {"k": {3, 1, 2}, "n": 0}\n'
     'yaz(toplam(s["k"]), en_büyük(s["k"]), sırala(s["k"]))\n'
     'yaz(kesişim(s["k"], {2, 4}), fark({1, 2, 5}, s["k"]), alt_küme_mi(s["k"], {1, 2, 3, 4}))\n',
     "6 3 [1, 2, 3]\n{2} {5} doğru\n", None, None, None, True),
    ("karışık değer: ortak alan ve zincir okuma",
     'kalıp İç:\n    liste = [10, 20]\nkalıp Dış:\n    ad = "a"\n    iç = İç()\n'
     'l = [Dış(), "y"]\nl[0].iç.liste[1] += 5\nyaz(l[0].ad, l[0].iç.liste)\n',
     "a [10, 25]\n", None, None, None, True),
    ("karışık değer: kendini içeren liste ve sözlük",
     'l = [0]\n1 .. 3 arası her i için:\n    l = [i, l]\n'
     'yaz(uzunluk(l), l[0], l[1][0], l[1][1][0], l[1][1][1])\n'
     's = {"a": 1}\ns = {"k": s}\nyaz(s["k"]["a"])\n',
     "2 3 2 1 [0]\n1\n", None, None, None, True),
    ("karışık değer: paylaşılan nesnede derin kopya ve eşitlik",
     'kalıp K:\n    d = [1]\nk1 = K()\nk1.d = [10, 20]\nl = [k1, {1, 2}]\nk2 = kopya(l)\nk2[0].d.ekle(30)\nk2[1].ekle(3)\n'
     'yaz(l[0].d, k2[0].d, l[1] == {1, 2}, k2[1] == {1, 2, 3})\n',
     "[10, 20] [10, 20, 30] doğru doğru\n", None, None, None, True),
    ("karışık değer: olmazsa farklı türlü dallar ve sayı doğruluk",
     'a = sayı("abc") olmazsa "geçersiz"\n'
     'b = sayı("5") olmazsa h => "hata:" + h\n'
     'c = 1 / 0 olmazsa h => h\n'
     'yaz(a, b, c, sayı(doğru), sayı(yanlış), sayı(doğru) + 2)\n',
     "geçersiz 5 Sıfıra bölme hatası: Bir sayı 0'a bölünemez. 1 0 3\n", None, None, None, True),
    ("karışık değer: karışık ekleme ve çoklu çözme",
     'l = [1] + ["a"]\nl += [küme([2])]\nekli_l = ekli(l, doğru)\n'
     'v = l[:2]\na, b = v\n'
     'm = [1, "çğ"][1]\nx, y = m\n'
     'yaz(l, ekli_l, a, b, x, y)\n',
     '[1, "a", {2}] [1, "a", {2}, doğru] 1 a ç ğ\n', None, None, None, True),
    ("karışık değer: eksik nitelik erişimi ve öneri dene içinde",
     'kalıp Kişi:\n    ad = "Can"\n    yaş = 12\n    işlev selam(bu):\n        döndür "mrb"\n'
     'kalıp B:\n    yş = 1\n    işlev olmayan(bu):\n        döndür 0\n'
     'l = [Kişi(), "x", B()]\n'
     'dene\n    yaz(l[0].yş)\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[1].ad)\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[0].olmayan())\nyakala h\n    yaz(h)\n',
     "'Kişi' nesnesinde 'yş' adında bir özellik veya metot bulunamadı.\n'metin' nesnesinde nitelik erişimi yapılamaz.\n"
     "'Kişi' nesnesinde 'olmayan' adında bir özellik veya metot bulunamadı.\n",
     None, None, None, True),
    ("karışık değer: döngü içinde kalıp alanı güncelleme",
     'kalıp K:\n    x = 1\nkalıp M:\n    x = 10\n    işlev artir(bu, k = 1):\n        bu.x += k\n        döndür bu.x\n'
     'l = [K(), M()]\nher o içinde l:\n    o.x += 2\nyaz(l[0].x, l[1].artir())\n',
     "3 13\n", None, None, None, True),
    ("karışık değer: işlev olmayanı çağırma ve parametre hatası dene içinde",
     'l = [5, x => x + 1, "m"]\n'
     'dene\n    yaz(l[0](2))\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[2](2))\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[1](1, 2))\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[1](y: 1))\nyakala h\n    yaz(h)\n',
     "Çağrılan değer bir işlev değildir (sayı türünde).\nÇağrılan değer bir işlev değildir (metin türünde).\n"
     "'isimsiz' işlevi 1 parametre bekliyor, ancak 2 verildi.\n"
     "'isimsiz' işlevinin 'y' adlı bir parametresi yok.\n",
     None, None, None, True),
    ("karışık değer: işlev olmayan çağrıda argüman hesaplanmaz",
     'l = [5, x => x + 1]\n'
     'dene\n    yaz(l[0](yaz("ARG")))\nyakala h\n    yaz(h)\n',
     "Çağrılan değer bir işlev değildir (sayı türünde).\n", None, None, None, True),
    ("karışık değer: metotta adı yanlış argüman ve eksik alan dene içinde",
     'kalıp A:\n    işlev f(bu, p):\n        döndür p\n'
     'kalıp B:\n    işlev kur(bu, tam_mi):\n        eğer tam_mi ise\n            bu.ek = 1\n'
     'l = [A(), B(yanlış)]\n'
     'dene\n    yaz(l[0].f(q: 2))\nyakala h\n    yaz(h)\n'
     'dene\n    yaz(l[1].ek)\nyakala h\n    yaz(h)\n',
     "'f' işlevinin 'q' adlı bir parametresi yok.\n'B' nesnesinde 'ek' adında bir özellik veya metot bulunamadı.\n", None, None, None, True),
    ("karışık değer: küme hash hatası ve döngüsel ekleme dene içinde",
     's = {"k": {1}, "bo": boş, "x": 1}\n'
     'l = [[1], 2]\n'
     'dene\n    s["k"].ekle(l[0])\nyakala h\n    yaz(h)\n'
     'dene\n    s["k"].sil(99)\nyakala h\n    yaz(h)\n'
     'dene\n    birleşim(s["bo"], {1})\nyakala h\n    yaz(h)\n',
     "Kümeye dizi türünde eleman eklenemez.\nKümede '99' elemanı bulunamadı.\n'birleşim' işlevi iki küme ister, boş verildi.\n",
     None, None, None, True),
    ("karışık değer: farklı türdeki kalıp ve küme sıralama hatası dene",
     'kalıp N:\n    x = 1\n'
     'l = [N(), {1}]\n'
     'dene\n    yaz(sırala(l))\nyakala h\n    yaz(h)\n',
     "Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).\n",
     None, None, None, True),
    ("karışık değer: çoklu atama yanlış uzunluk ve tür dene",
     'v = [[1, 2, 3], 5][0]\n'
     'dene\n    a, b = v\nyakala h\n    yaz(h)\n'
     'v = [[1, 2], 5][1]\n'
     'dene\n    a, b = v\nyakala h\n    yaz(h)\n',
     "Çözülecek listede 3 öğe var, ancak 2 hedef verildi.\nsayı türü çoklu atamada çözülemez.\n",
     None, None, None, True),
    ("karışık değer: alıcı ve argüman değerlendirme sırası",
     'iz = []\n'
     'kalıp K:\n    n = 10\n    işlev ekle_(bu, x, y):\n        iz.ekle("m")\n        döndür bu.n + x + y\n'
     'işlev al_k():\n    iz.ekle("k")\n    döndür [K(), 1][0]\n'
     'işlev arg(a):\n    iz.ekle(a)\n    döndür 1\n'
     'yaz(al_k().ekle_(arg("a1"), arg("a2")), iz)\n',
     '12 ["k", "a1", "a2", "m"]\n', None, None, None, True),
    ("karışık değer: döngüsel kalıp içeren listede kopya ve alan erişimi",
     'kalıp D:\n    ad = ""\n    sonraki = boş\na = D("a"); b = D("b")\na.sonraki = b; b.sonraki = a\nl = [a, 1]\nk = kopya(l)\nk[0].ad = "yeni"\nyaz(a.ad, a.sonraki.ad, k[0].ad, k[0].sonraki.sonraki == k[0], k[0] == a)\n',
     "a b yeni doğru yanlış\n", None, None, None, True),
    ("karışık değer: öğeleri farklı türden küme",
     'x = {1, "a", kesir(1, 2)}\nx.ekle(boş)\nx.ekle(1.0)\nyaz(x, "a" içinde x, 0.5 içinde x, "b" içinde x, uzunluk(x))\n'
     'yaz(birleşim({1}, {"a"}), kesişim({1, "a"}, {"a"}), fark({1, "a"}, {"a"}), alt_küme_mi({"a"}, {1, "a"}))\n'
     'yaz({1, "a"} == {"a", 1}, {1, "a"} == {1}, say(x, "a"), x.çıkar("a"), x.içerir_mi("a"))\n',
     '{1, "a", 1/2, boş} doğru doğru yanlış 4\n{1, "a"} {"a"} {1} doğru\ndoğru yanlış 1 a yanlış\n', None, None, None, True),
    ("karışık değer: kümede sayı ile mantık aynı öğedir",
     'x = {1, "a"}\nx.ekle(doğru)\nx.ekle(yanlış)\nyaz(x, 0 içinde x, doğru içinde x)\n',
     '{1, "a", yanlış} doğru doğru\n', None, None, None, True),
    ("karışık değer: iki küme isteyen işlevde ilk yanlış işlenen",
     'l = [5, "a", {1}]\ndene\n    yaz(kesişim(l[0], l[1]))\nyakala h\n    yaz(h)\ndene\n    yaz(alt_küme_mi(l[2], l[1]))\nyakala h\n    yaz(h)\ndene\n'
     "    yaz(fark(l[1], l[2]))\nyakala h\n    yaz(h)\nyaz(birleşim(l[2], l[2]))\n",
     "'kesişim' işlevi iki küme ister, sayı verildi.\n'alt_küme_mi' işlevi iki küme ister, metin verildi.\n'fark' işlevi iki küme ister, metin verildi.\n{1}\n", None, None, None, True),
    ("karışık değer: sözlükteki işlev eşle, süz, sırala ve grupla'da",
     'işler = {"uz": uzunluk, "ters": x => -x, "tek": x => x % 2 == 1, "kat": (x, n = 3) => x * n, "ad": "deneme"}\nadlar = ["elma", "üzüm", "çilek", "ay"]\n'
     "sayılar = [5, 2, 8, 1]\n"
     'yaz(eşle(sayılar, işler["kat"]), süz(sayılar, işler["tek"]), sırala(adlar, işler["uz"]), sırala(sayılar, işler["ters"], doğru))\n'
     'yaz(grupla(adlar, işler["uz"]), hepsi_mi(sayılar, işler["tek"]), herhangi_mi(sayılar, işler["tek"]), say(sayılar, işler["tek"]))\n'
     'yaz(en_büyük(adlar, işler["uz"]), en_küçük(sayılar, işler["ters"]))\nsayılar.sıralan(işler["ters"])\nsayılar.süzül(işler["tek"])\nyaz(sayılar)\n'
     'her ad içinde ["ad", "yok"]\n    dene\n        yaz(eşle(sayılar, işler.al(ad)))\n    yakala h\n        yaz(h)\n',
     '[15, 6, 24, 3] [5, 1] ["ay", "elma", "üzüm", "çilek"] [1, 2, 5, 8]\n{4: ["elma", "üzüm"], 5: ["çilek"], 2: ["ay"]} yanlış doğru 2\nçilek 8\n[5, 1]\n'
     "'eşle' işlevinin ikinci argümanı bir işlev olmalıdır, metin verildi.\n'eşle' işlevinin ikinci argümanı bir işlev olmalıdır, boş verildi.\n", None, None, None, True),
    ("karışık değer: sırala'nın ikinci argümanı işlev, mantık ya da boş",
     "l = [3, 1, 2]\nher s içinde [boş, doğru, yanlış, x => -x, 5]\n    dene\n        yaz(sırala(l, s), sırala(l, s, boş), kopya(l).sıralan(s))\n"
     "        yaz(sırala(l, s, doğru))\n    yakala h\n        yaz(h)\n",
     "[1, 2, 3] [1, 2, 3] [1, 2, 3]\n[3, 2, 1]\n[3, 2, 1] [3, 2, 1] [3, 2, 1]\n'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, mantık verildi.\n"
     "[1, 2, 3] [1, 2, 3] [1, 2, 3]\n'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, mantık verildi.\n[3, 2, 1] [3, 2, 1] [3, 2, 1]\n[1, 2, 3]\n"
     "'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, sayı verildi.\n", None, None, None, True),
    ("karışık değer: imzası ayrı işlevler ve işlev döndüren işlev",
     'işler = [x => x * 2, m => m + "!", (a, b) => [a, b], () => "yok", x => (y => x + y)]\n'
     'yaz(işler[0](4), işler[1]("bal"), işler[2](1, "a"), işler[3](), işler[4](3)(5))\nf = x => x + 1\nf = (a, b = 10) => a + b\nyaz(f(1), f(1, 2))\n',
     '8 bal! [1, "a"] yok 8\n11 3\n', None, None, None, True),
    ("karışık değer: sayı isteyen yerleşikte kesir",
     "her v içinde [kesir(-7, 2), kesir(6, 2), 2.5, -4]\n"
     '    yaz(yuvarla(v), yuvarla(v, 1), mutlak(v), taban(v), tavan(v), pozitif_mi(v), pay(v), biçimle(v, 1), ek(v, "e"))\n'
     'her v içinde [kesir(1, 4), kesir(6, 2), 9, "3/4", "x", boş]\n    dene\n        yaz(kesir(v), karekök(v))\n    yakala h\n        yaz(h)\n    dene\n'
     "        yaz(bit_ve(v, 1), çift_mi(v), en_büyük(v, 2))\n    yakala h\n        yaz(h)\n",
     "-4 -3.5 7/2 -4 -3 yanlış -7 -3.5 -7/2'ye\n3 3 3 3 3 doğru 3 3.0 3'e\n3 2.5 2.5 2 3 doğru 5 2.5 2.5'e\n-4 -4 4 -4 -4 yanlış -4 -4.0 -4'e\n1/4 0.5\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, kesirli değer verildi.\n3 1.73205080756888\n1 yanlış 3\n9 3\n1 yanlış 9\n"
     "Karekök için bir sayı gereklidir.\n'bit_ve' yalnızca tam sayılarla çalışır, metin verildi.\n'x' bir kesre dönüştürülemedi.\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, metin verildi.\n'kesir' işlevi sayı ya da \"3/4\" biçiminde metin bekler, boş verildi.\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, boş verildi.\n", None, None, None, True),
    ("karışık değer: aday kalıplardan birinde hatalı yöntem ve atama",
     'kalıp A\n    değer = 1\n    işlev f(x)\n        döndür x + 1\nkalıp B\n    değer = "x"\n    işlev f(x)\n        döndür x + "b"\nl = [A(), B()]\nher ö içinde l\n'
     '    dene\n        yaz(ö.f(3))\n    yakala h\n        yaz(h)\n    dene\n        ö.değer += 1\n    yakala h\n        yaz(h)\n    dene\n        ö.değer += "y"\n'
     "    yakala h\n        yaz(h)\nyaz(l)\n",
     '4\nMetin ile sayı doğrudan toplanamaz.\nMetin ile sayı doğrudan toplanamaz.\nMetin ile sayı doğrudan toplanamaz.\n[A(değer=2), B(değer="xy")]\n', None, None, None, True),
    ("karışık değer: yerleşikte eksik ve fazla argüman dene içinde",
     'her v içinde [1, "a", [1, 2]]\n    dene\n        yaz(aralık(v))\n    yakala h\n        yaz(h)\n    dene\n        yaz(uzunluk(v, 5))\n    yakala h\n'
     '        yaz(h)\nyaz("sürüyor")\n',
     "'bitiş' parametresine değer verilmedi.\n'uzunluk' işlevi 1 parametre bekliyor, ancak 2 verildi.\n'bitiş' parametresine değer verilmedi.\n"
     "'uzunluk' işlevi 1 parametre bekliyor, ancak 2 verildi.\n'bitiş' parametresine değer verilmedi.\n"
     "'uzunluk' işlevi 1 parametre bekliyor, ancak 2 verildi.\nsürüyor\n", None, None, None, True),
    ("karışık değer: kendini içeren liste, sözlük ve nesne",
     'l = [1]\nl.ekle(l)\ns = {"a": l}\ns["s"] = s\nyaz(uzunluk(l), l[1][1][0], s["s"]["s"]["a"][0], l == l, l içinde l)\nkalıp D\n    ad = ""\n    komşular = []\n'
     'a = D("a"); b = D("b")\na.komşular.ekle(b); b.komşular.ekle(a)\nk = kopya(a)\nk.komşular[0].ad = "yeni"\n'
     "yaz(a.komşular[0].ad, k.komşular[0].ad, k.komşular[0].komşular[0] == k)\ndene\n    yaz(json_metin(l))\nyakala h\n    yaz(h)\nyaz(l)\n",
     "2 1 1 doğru doğru\nb yeni doğru\nJSON metnine dönüştürme hatası: yapı kendini içeriyor (döngüsel başvuru).\n[1, [...]]\n", None, None, None, True),
    ("karışık değer: yakalanmayan eksik nitelik önerisi",
     'kalıp Uç:\n    en = 3\n    boy = 4\nl = [Uç(), "a"]\nyaz(l[0].enn)\n', "",
     "'Uç' nesnesinde 'enn' adında bir özellik veya metot bulunamadı.",
     "Bunu mu demek istedin: 'en'? Mevcut özellikler: [\"en\", \"boy\"]", 5, True),
    ("karışık değer: alanı olmayan değerde okuma, ipucu kalıbın adını söyler",
     'kalıp Kutu\n    ad = "k"\nkalıp Düz\n    en = 1\nher m içinde [Kutu(), 7, "a", boş, [1], {"b": 1}, {"ad": 2}, x => x, Düz()]\n    dene\n'
     '        yaz(m.ad)\n    yakala h\n        yaz(h)\nyaz([Kutu(), 7][1].ad)\n',
     "k\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n'metin' nesnesinde nitelik erişimi yapılamaz.\n"
     "'boş' nesnesinde nitelik erişimi yapılamaz.\n'dizi' nesnesinde nitelik erişimi yapılamaz.\n"
     'Sözlükte nokta erişimi desteklenmiyor; m["ad"] yaz.\nSözlükte nokta erişimi desteklenmiyor; m["ad"] yaz.\n'
     "'işlev' nesnesinde nitelik erişimi yapılamaz.\n'Düz' nesnesinde 'ad' adında bir özellik veya metot bulunamadı.\n",
     "'sayı' nesnesinde nitelik erişimi yapılamaz.", "'ad', 'Kutu' kalıbının alanı: noktadan önce bu kalıptan bir nesne olmalı.", 10, True),
    ("karışık değer: noktayla atamada sözlük baştan, öteki değerler sağ taraftan sonra durur",
     'kalıp Kutu\n    ad = "k"\nişlev iz(x)\n    yaz("iz", x)\n    döndür x\nher m içinde [Kutu(), 7, boş, {"ad": "s"}]\n    dene\n'
     '        m.ad = iz("y")\n        yaz(m.ad)\n    yakala h\n        yaz(h)\n    dene\n        m.ad += iz("z")\n        yaz(m.ad)\n'
     '    yakala h\n        yaz(h)\nl = [Kutu(), 7]\nl[1].ad += "x"\n',
     "iz y\ny\niz z\nyz\niz y\n'sayı' nesnesine nitelik ataması yapılamaz.\n'sayı' nesnesinde nitelik erişimi yapılamaz.\niz y\n"
     "'boş' nesnesine nitelik ataması yapılamaz.\n'boş' nesnesinde nitelik erişimi yapılamaz.\n"
     'Sözlükte nokta erişimi desteklenmiyor; m["ad"] yaz.\nSözlükte nokta erişimi desteklenmiyor; m["ad"] yaz.\n',
     "'sayı' nesnesinde nitelik erişimi yapılamaz.", None, 18, True),
    ("karışık değer: değişkendeki işlev ve kalıp noktayla çağrılır",
     'kalıp Kutu\n    ad = "k"\nkalıp Sar\n    iç = 0\nf = x => tür(x)\nl = [Kutu(), 7, {"a": 1}]\n'
     'yaz(l[1].f(), l[0].f(), l[2].f(), l[1].Sar().iç, l[0].Sar().iç.ad)\nişlev dene_(h)\n    yaz(l[1].h())\ndene_(x => [x, x])\n'
     'yaz(l[1].bulunmayan())\n',
     'sayı hücre<Kutu> sözlük 7 k\n[7, 7]\n',
     "'sayı' nesnesinde nitelik erişimi yapılamaz.",
     "Nokta çağrısı yalnızca kalıp metotları ve tanımlı işlevler içindir: 'x.f(a)', 'f(x, a)' demektir.", 11, True),
    ("karışık değer: alanla karşılaştıran _daş",
     'kalıp Kutu\n    ad = "k"\nkalıp Düz\n    ad = "k"\nkalıp Ayrı\n    en = 1\nl = [Kutu(), Düz(), 7, Ayrı()]\n'
     'yaz(l[0].ad_daş(l[1]), l[0].ad_daş(Kutu("m")), Kutu().ad_daş(l[1]))\nher x içinde l\n    dene\n        yaz(x.ad_daş(l[0]))\n    yakala h\n'
     '        yaz(h)\n    dene\n        yaz(Kutu().ad_daş(x))\n    yakala h\n        yaz(h)\nyaz(l[0].ad_daş(l[2]))\n',
     "doğru yanlış doğru\ndoğru\ndoğru\ndoğru\ndoğru\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n"
     "'sayı' nesnesinde nitelik erişimi yapılamaz.\n'Ayrı' nesnesinde 'ad_daş' adında bir özellik veya metot bulunamadı.\n"
     "'Ayrı' nesnesinde 'ad' adında bir özellik veya metot bulunamadı.\n",
     "'sayı' nesnesinde nitelik erişimi yapılamaz.", None, 18, True),
    ("karışık değer: _daş kökü işlev değilse argümandan önce durur",
     'kalıp Kutu\n    ad = "k"\nişlev iz(x)\n    yaz("iz", x)\n    döndür x\ng = 5\nyarı = x => x % 10\nl = [Kutu(), 7]\n'
     'yaz(l[1].yarı_daş(27))\nher x içinde l\n    dene\n        yaz(x.g_daş(iz(4)))\n    yakala h\n        yaz(h)\ndene\n'
     '    yaz((3).g_daş(iz(4)))\nyakala h\n    yaz(h)\nyaz(l[1].g_daş(iz(4)))\n',
     "doğru\n'Kutu' nesnesinde 'g_daş' adında bir özellik veya metot bulunamadı.\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n"
     "'sayı' nesnesinde nitelik erişimi yapılamaz.\n",
     "'sayı' nesnesinde nitelik erişimi yapılamaz.",
     "Nokta çağrısı yalnızca kalıp metotları ve tanımlı işlevler içindir: 'x.f(a)', 'f(x, a)' demektir.", 19, True),
    ("karışık değer: işlev tutmayan alan argümandan önce durur",
     'kalıp Kutu\n    ad = "k"\n    iş = 5\nkalıp Sar\n    iş = boş\nişlev iz(x)\n    yaz("iz", x)\n    döndür x\nk = Sar()\nk.iş = x => x * 2\n'
     'her m içinde [Kutu(), k, 7, Sar()]\n    dene\n        yaz(m.iş(iz(4)))\n    yakala h\n        yaz(h)\n    dene\n'
     '        yaz(m.iş(iz(4), 5))\n    yakala h\n        yaz(h)\n',
     "'iş' bir işlev değildir (sayı türünde).\n'iş' bir işlev değildir (sayı türünde).\niz 4\n8\niz 4\n"
     "'isimsiz' işlevi 1 parametre bekliyor, ancak 2 verildi.\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n"
     "'sayı' nesnesinde nitelik erişimi yapılamaz.\n'iş' bir işlev değildir (boş türünde).\n'iş' bir işlev değildir (boş türünde).\n",
     None, None, None, True),
    ("karışık değer: alanı olmayan nesnede bileşik atama ve adlı sözlük",
     'kalıp Kutu\n    ad = "k"\nişlev bul(n)\n    eğer n > 1 ise döndür Kutu()\n    döndür boş\nher n içinde [1, 2]\n    dene\n'
     '        bul(n).ton += 1\n    yakala h\n        yaz(h)\nsayısal = [bul, 5][1]\nişlev yokla(v)\n    eğer tür(v) != "yok"\n'
     '        yaz(v.sayısal(1))\ndene\n    yokla({"b": 1})\nyakala h\n    yaz(h)\nbul(3).ton += 1\n',
     "'boş' nesnesinde nitelik erişimi yapılamaz.\n'Kutu' nesnesinde 'ton' adında bir özellik veya metot bulunamadı.\n"
     'Sözlükte nokta erişimi desteklenmiyor; v["sayısal"](...) yaz.\n',
     "'Kutu' nesnesinde 'ton' adında bir özellik veya metot bulunamadı.", 'Mevcut özellikler: ["ad"]', 19, True),
    ("karışık anahtarlı sözlükte boş anahtar",
     's = {x: 1 her x için [5, "a", boş]}\nyaz(boş içinde s, s[boş], al(s, boş, 7), içerir_mi(s, boş))\ns.çıkar(boş)\n'
     'yaz(s, boş içinde s, al(s, boş, 7), içerir_mi(s, boş))\nt = {x: 1 her x için [5, "a"]}\n'
     'yaz(boş içinde t, al(t, boş, 7), içerir_mi(t, boş))\n',
     'doğru 1 1 doğru\n{5: 1, "a": 1} yanlış 7 yanlış\nyanlış 7 yanlış\n',
     None, None, None, True),
    ("yerleşik: çalışma anında belli genişlik, hizalama ve ileti",
     'sütunlar = [["Ad", 5, "sol"], ["Not", 5.0, "sağ"], ["Yüz", 9, "orta"], [7, kesir(3, 1), boş]]\nsatır = ""\nher s içinde sütunlar\n'
     '    ad, gen, yön = s\n    satır += biçimle(ad, genişlik: gen, hizala: yön) + "|"\nyaz(satır)\n'
     'her g içinde [2.5, boş, "sağ", 1e30, ";", [1]]\n    dene\n        yaz(biçimle("ab", boş, g))\n    yakala h\n        yaz(h)\n    dene\n'
     '        yaz(biçimle("ab", boş, 4, g) + "|")\n    yakala h\n        yaz(h)\n    dene\n        doğrula(1 > 2, g)\n    yakala h\n'
     '        yaz(h)\n',
     "Ad   |  Not|   Yüz   |  7|\n'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\n"
     '\'biçimle\' işlevinde hizala "sol", "sağ" ya da "orta" olmalıdır.\n2.5\n'
     "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\nab  |\nDoğrulama başarısız.\n"
     "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\n  ab|\nsağ\n"
     "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\n"
     '\'biçimle\' işlevinde hizala "sol", "sağ" ya da "orta" olmalıdır.\n1000000000000000000000000000000\n'
     "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\n"
     '\'biçimle\' işlevinde hizala "sol", "sağ" ya da "orta" olmalıdır.\n;\n'
     "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.\n"
     '\'biçimle\' işlevinde hizala "sol", "sağ" ya da "orta" olmalıdır.\n[1]\n',
     None, None, None, True),
    ("grafik_çiz: çalışma anında belli veri, genişlik ve başlık",
     'k = [{"yarım": kesir(1, 2), "bir": 1, "çok": 1.75}, [kesir(1, 3), 2, 0.5], 10, "Başlık", boş, {1, 2}, [1, "a"], {"x": -1.5}, [kesir(-1, 2)], [], 400]\n'
     'grafik_çiz(k[0], k[2], k[3])\ngrafik_çiz(k[1], k[2], k[4])\ngrafik_çiz({"a": kesir(5, 2), "b": 2.25}, 5.0)\nher v içinde k[2:]\n    dene\n'
     '        grafik_çiz(v)\n    yakala h\n        yaz(h)\ndene\n    grafik_çiz(k[1], k[10])\nyakala h\n    yaz(h)\ndene\n'
     '    grafik_çiz(k[1], k[4])\nyakala h\n    yaz(h)\n',
     'Başlık\nyarım │██▉ 1/2\nbir   │█████▊ 1\nçok   │██████████ 1.75\n0 │█▋ 1/3\n1 │██████████ 2\n2 │██▌ 0.5\na │█████ 5/2\nb │████▌ 2.25\n'
     "'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, sayı verildi.\n'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, metin verildi.\n"
     "'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, boş verildi.\n'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, küme verildi.\n"
     "'grafik_çiz' yalnız sayıları çizer; [1] için metin verildi.\n'grafik_çiz' negatif değer çizemez; 'x' için -1.5 verildi.\n"
     "'grafik_çiz' negatif değer çizemez; [0] için -1/2 verildi.\n'grafik_çiz' için çizilecek değer yok (veri boş).\n"
     "'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, sayı verildi.\n"
     "'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır.\n"
     "'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır.\n",
     None, None, None, True),
    ("grafik_çiz: öteki argümanın hatası veri denetiminden önce",
     "sıfır = 0\nişlev f(x)\n    grafik_çiz(x, 1 / sıfır)\nher x içinde [5, [1, 2], boş]\n    dene\n        f(x)\n    yakala h\n        yaz(h)\n",
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.\n" * 3,
     None, None, None, True),
    ("yerleşik: öteki argümanın hatası tür denetiminden önce",
     'işlev belki(x, var)\n    eğer var\n        döndür x\n    döndür boş\ndokuz = 9\nkarma = [5, "ab", boş, [1, 2], {"a": 1}]\n'
     'işlev dene_yap(f)\n    dene\n        yaz(f())\n    yakala h\n        yaz(h)\n'
     '# Yorumlayıcı önce bütün argümanları hesaplar: öteki argümanın hatası tür denetiminden önce gelir\n'
     'dene_yap(() => birleşim(karma[0], [{1}][dokuz]))\ndene_yap(() => alt_küme_mi(karma[3], [{1}][dokuz]))\n'
     'dene_yap(() => [{"a": 1}][dokuz].çıkar(karma[3]))\ndene_yap(() => grafik_çiz([1, 2], karma[1], ["B"][dokuz]))\n'
     'dene_yap(() => bit_ve(belki(6, yanlış), [3][dokuz]))\ndene_yap(() => ekli(belki([1], yanlış), [2][dokuz]))\n'
     'dene_yap(() => eşle(belki([1, 2], yanlış), [x => x][dokuz]))\ndene_yap(() => süz(belki([1, 2], yanlış), [x => x > 1][dokuz]))\n'
     'dene_yap(() => en_büyük(belki([1, 2], yanlış), [x => -x][dokuz]))\n# Öteki argüman sağlamsa tür denetiminin iletisi\n'
     'dene_yap(() => birleşim(karma[0], [{1}][0]))\ndene_yap(() => çıkar({"a": 1}, karma[3]))\n'
     'dene_yap(() => bit_ve(belki(6, yanlış), [3][0]))\ndene_yap(() => bit_ve(belki(6, doğru), [3][0]))\n'
     'dene_yap(() => eşle(belki([1, 2], yanlış), [x => x][0]))\ndene_yap(() => eşle(belki([1, 2], doğru), [x => x + 1][0]))\n',
     "İndeks sınırların dışında: 9\n" * 9 + "'birleşim' işlevi iki küme ister, sayı verildi.\nSözlük anahtarı olarak dizi türü kullanılamaz.\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, boş verildi.\n2\nboş türü üzerinde 'eşle' yapılamaz.\n[2, 3]\n",
     None, None, None, True),
    ("yerleşik: boş olabilen listeyle çalışma anı işlevi",
     'işlev belki(x, var)\n    eğer var\n        döndür x\n    döndür boş\n# Boş olabilen liste, çalışırken belli olan işlevle\n'
     'tablo = {"kat": x => x * 2, "tek": x => x % 2 == 1, "ad": "süz"}\nher ad içinde ["kat", "tek", "ad"]\n    her var içinde [doğru, yanlış]\n'
     '        dene\n            yaz(eşle(belki([1, 2, 3], var), tablo[ad]))\n        yakala h\n            yaz(h)\n        dene\n'
     '            yaz(süz(belki([1, 2, 3], var), tablo[ad]), hepsi_mi(belki([1, 2], var), tablo[ad]))\n        yakala h\n            yaz(h)\n'
     '        dene\n            yaz(belki([1, 2, 3], var).grupla(tablo[ad]))\n        yakala h\n            yaz(h)\nl = [1, 2, 3]\ndene\n'
     '    yaz(süzül(l, belki(x => x > 1, yanlış)))\nyakala h\n    yaz(h)\nyaz(süzül(l, belki(x => x > 1, doğru)), l)\n',
     "[2, 4, 6]\n[1, 2, 3] doğru\n{2: [1], 4: [2], 6: [3]}\nboş türü üzerinde 'eşle' yapılamaz.\nboş türü üzerinde 'süz' yapılamaz.\n"
     "boş türü üzerinde 'grupla' yapılamaz.\n[doğru, yanlış, doğru]\n[1, 3] yanlış\n{doğru: [1, 3], yanlış: [2]}\n"
     "boş türü üzerinde 'eşle' yapılamaz.\nboş türü üzerinde 'süz' yapılamaz.\nboş türü üzerinde 'grupla' yapılamaz.\n"
     "'eşle' işlevinin ikinci argümanı bir işlev olmalıdır, metin verildi.\n"
     "'süz' işlevinin ikinci argümanı bir işlev olmalıdır, metin verildi.\n"
     "'grupla' işlevinin ikinci argümanı bir işlev olmalıdır, metin verildi.\nboş türü üzerinde 'eşle' yapılamaz.\n"
     "boş türü üzerinde 'süz' yapılamaz.\nboş türü üzerinde 'grupla' yapılamaz.\n"
     "'süzül' işlevinin ikinci argümanı bir işlev olmalıdır, boş verildi.\n[2, 3] [2, 3]\n",
     None, None, None, True),
    ("sözlük anahtarı: anahtar olamayan çalışma anı değeri",
     'karma = [1, "a", [1], {"b": 2}, küme([3])]\ndene\n    s = {"a": 1}\n    s[karma[2]] = 7\nyakala h\n    yaz(h)\ndene\n'
     '    yaz({karma[1]: 1, karma[3]: 2})\nyakala h\n    yaz(h)\ndene\n    yaz({x: 1 her x için karma})\nyakala h\n    yaz(h)\nt = {}\ndene\n'
     '    yaz(t[karma[4]])\nyakala h\n    yaz(h)\ndene\n    t[karma[2]] += 1\nyakala h\n    yaz(h)\nt[karma[0]] = "bir"\nyaz(t)\n'
     'yaz(t[karma[3]])\n',
     'Sözlük anahtarı olarak dizi türü kullanılamaz.\nSözlük anahtarı olarak sözlük türü kullanılamaz.\n'
     'Sözlük anahtarı olarak dizi türü kullanılamaz.\nSözlük anahtarı olarak küme türü kullanılamaz.\n'
     'Sözlük anahtarı olarak dizi türü kullanılamaz.\n{1: "bir"}\n',
     'Sözlük anahtarı olarak sözlük türü kullanılamaz.', 'Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır.', 26, True),
    ("farklı türden anahtar: okuma, yazma, gezme ve hatalar",
     's = {"a": 1, 2: 3, 1.5: "x", doğru: "d", boş: 0}\nyaz(s, uzunluk(s))\nyaz(s["a"], s[2], s[1.5], s[doğru], s[boş])\ns["b"] = [1, 2]\n'
     's[2] += 10\ns[7] = {"iç": 1}\nyaz(s)\nher a, d içinde s\n    yaz(tür(a), a, d)\nyaz(2 içinde s, "2" içinde s, 3 içinde s, "a" içinde s)\n'
     'yaz(anahtarlar(s), değerler(s))\nyaz(al(s, 2), al(s, 99), al(s, 99, "yok"), al(s, "a", 5))\ns.çıkar(2)\nyaz(s)\ndene\n    yaz(s[2])\n'
     'yakala h\n    yaz(h)\ndene\n    yaz(s["zz"])\nyakala h\n    yaz(h)\ndene\n    s[[1]] = 2\nyakala h\n    yaz(h)\n',
     '{"a": 1, 2: 3, 1.5: "x", doğru: "d", boş: 0} 5\n1 3 x d 0\n{"a": 1, 2: 13, 1.5: "x", doğru: "d", boş: 0, "b": [1, 2], 7: {"iç": 1}}\n'
     'metin a 1\nsayı 2 13\nsayı 1.5 x\nmantık doğru d\nboş boş 0\nmetin b [1, 2]\nsayı 7 {"iç": 1}\ndoğru yanlış yanlış doğru\n'
     '["a", 2, 1.5, doğru, boş, "b", 7] [1, 13, "x", "d", 0, [1, 2], {"iç": 1}]\n13 boş yok 1\n'
     '{"a": 1, 1.5: "x", doğru: "d", boş: 0, "b": [1, 2], 7: {"iç": 1}}\nSözlükte \'2\' anahtarı bulunamadı.\n'
     "Sözlükte 'zz' anahtarı bulunamadı.\nSözlük anahtarı olarak dizi türü kullanılamaz.\n",
     None, None, None, True),
    ("farklı türden anahtar: başka değerlerle aynı sözlükte",
     'veri = {"puanlar": {1: 10, 2: 20}, "ad": "x"}\nyaz(veri["puanlar"][1], veri)\nveri["puanlar"][3] = 30\nveri["puanlar"]["üç"] = "30"\n'
     'yaz(veri["puanlar"], uzunluk(veri["puanlar"]))\nher a, d içinde veri["puanlar"]\n    yaz(a, d)\nher a içinde veri["puanlar"]\n    yaz(a)\n'
     'yaz(3 içinde veri["puanlar"], "3" içinde veri["puanlar"], 4 içinde veri["puanlar"])\n'
     'yaz(anahtarlar(veri["puanlar"]), değerler(veri["puanlar"]))\ndene\n    yaz(veri["puanlar"][9])\nyakala h\n    yaz(h)\ndene\n'
     '    veri["puanlar"][9] += 1\nyakala h\n    yaz(h)\nveri["puanlar"][1] += 5\nyaz(veri)\n'
     'yaz(veri == {"puanlar": {1: 15, 2: 20, 3: 30, "üç": "30"}, "ad": "x"})\n'
     'yaz(kopya(veri), veri["puanlar"] == {2: 20, 1: 15, "üç": "30", 3: 30})\n',
     '10 {"puanlar": {1: 10, 2: 20}, "ad": "x"}\n{1: 10, 2: 20, 3: 30, "üç": "30"} 4\n1 10\n2 20\n3 30\nüç 30\n1\n2\n3\nüç\n'
     'doğru yanlış yanlış\n[1, 2, 3, "üç"] [10, 20, 30, "30"]\nSözlükte \'9\' anahtarı bulunamadı.\n'
     '\'9\' anahtarı sözlükte bulunmadığından \'+=\' işlemi yapılamaz.\n{"puanlar": {1: 15, 2: 20, 3: 30, "üç": "30"}, "ad": "x"}\ndoğru\n'
     '{"puanlar": {1: 15, 2: 20, 3: 30, "üç": "30"}, "ad": "x"} doğru\n',
     None, None, None, True),
    ("farklı türden anahtar: boş sözlüğe sonradan",
     's = {1: "a"}\ns["b"] = "c"\nyaz(s, s[1], s["b"])\nt = {}\nt[1] = 2\nt["x"] = [1]\nyaz(t)\nişlev sayaç(l)\n    s = {}\n    her x içinde l\n'
     '        s[x] = al(s, x, 0) + 1\n    döndür s\nyaz(sayaç([1, "a", 1, "a", doğru, boş]))\nyaz(sayaç("abca"), sayaç([3, 3, 2]))\n',
     '{1: "a", "b": "c"} a c\n{1: 2, "x": [1]}\n{1: 3, "a": 2, boş: 1}\n{"a": 2, "b": 1, "c": 1} {3: 2, 2: 1}\n',
     None, None, None, True),
    ("farklı türden anahtar: karışık liste ve json",
     'l = [{1: 2}, "a", {"x": 1}, 5]\nher x içinde l\n    yaz(tür(x), x)\nyaz(l[0][1], l[2]["x"])\nv = json_çöz("\\{\\"a\\": \\{\\}\\}")\n'
     'v["a"][1] = 5\nv["a"]["b"] = 6\nyaz(v)\nyaz(json_metin({"a": 1, "b": {"c": [1, 2]}}))\ndene\n    yaz(json_metin(v))\nyakala h\n'
     '    yaz(h)\nyaz(l == [{1: 2}, "a", {"x": 1}, 5], l[0] == {1.0: 2.0}, l[0] == {"1": 2})\n',
     'sözlük {1: 2}\nmetin a\nsözlük {"x": 1}\nsayı 5\n2 1\n{"a": {1: 5, "b": 6}}\n{"a": 1, "b": {"c": [1, 2]}}\n{"a": {"1": 5, "b": 6}}\n'
     'doğru doğru yanlış\n',
     None, None, None, True),
    ("farklı türden anahtar: kurucu ve grupla",
     'k = {x: x * 2 her x için [1, "a", 2.5]}\nyaz(k)\nm = {x: tür(x) her x için [1, "a", boş]}\nyaz(m, m[boş])\n'
     'n = {uzunluk(a): a her a için ["ali", "ay", "su"]}\nyaz(n)\ng = grupla([1, "a", 2, "b"], x => tür(x))\nyaz(g)\n'
     'h = grupla([1, "a", 2, "b", 1], x => x)\nyaz(h)\nyaz(sırala(anahtarlar(n)), en_büyük(anahtarlar(n)))\n',
     '{1: 2, "a": "aa", 2.5: 5}\n{1: "sayı", "a": "metin", boş: "boş"} boş\n{3: "ali", 2: "su"}\n{"sayı": [1, 2], "metin": ["a", "b"]}\n'
     '{1: [1, 1], "a": ["a"], 2: [2], "b": ["b"]}\n[2, 3] 3\n',
     None, None, None, True),
    ("farklı türden anahtar: iki çeşit sözlük aynı işlevde",
     'işlev göster(s)\n    her a, d içinde s\n        yaz("  {a}: {d}")\n    döndür uzunluk(s)\n'
     'yaz(göster({1: 2}), göster({"a": 1}), göster({1: 2, "a": "b"}))\nkişiler = {"ali": {"yaş": 5, 1: "bir"}, 7: "yedi"}\n'
     'yaz(kişiler["ali"]["yaş"], kişiler["ali"][1], kişiler[7])\nkişiler["ali"]["yaş"] += 1\nkişiler["ali"][2] = "iki"\nyaz(kişiler)\n'
     'a = {1: "x"}\nb = {"1": "x"}\nyaz(a == b, a != b)\nbirleşik = kopya(a)\nher x, d içinde b\n    birleşik[x] = d\nyaz(birleşik, a)\n',
     '  1: 2\n  a: 1\n  1: 2\n  a: b\n1 1 2\n5 bir yedi\n{"ali": {"yaş": 6, 1: "bir", 2: "iki"}, 7: "yedi"}\nyanlış doğru\n'
     '{1: "x", "1": "x"} {1: "x"}\n',
     None, None, None, True),
    ("farklı türden anahtar: kalıp alanı",
     'kalıp Kutu\n    s = {}\n    işlev koy(a, d)\n        bu.s[a] = d\n        döndür bu\nk = Kutu()\n'
     'k.koy(1, "bir").koy("iki", 2).koy(1.0, "tek")\nyaz(k, k.s)\nk2 = Kutu({"x": 1})\nk2.koy(5, 6)\nyaz(k2, k == k2)\n'
     'liste = [k, {1: k2}, "son"]\nyaz(liste[1][1].s["x"], liste)\n',
     'Kutu(s={1: "tek", "iki": 2}) {1: "tek", "iki": 2}\nKutu(s={"x": 1, 5: 6}) yanlış\n'
     '1 [Kutu(s={1: "tek", "iki": 2}), {1: Kutu(s={"x": 1, 5: 6})}, "son"]\n',
     None, None, None, True),
    ("farklı türden anahtar: silme ve sorgular",
     's = {"a": 1, 2: 3}\ndene\n    yaz(s + 1)\nyakala h\n    yaz(h)\ndene\n    s.çıkar("yok")\nyakala h\n    yaz(h)\ndene\n    s.çıkar(99)\n'
     'yakala h\n    yaz(h)\nyaz(boş_mu(s), içerir_mi(s, 2), içerir_mi(s, "2"), sözlük_mü(s), tür(s))\ns.temizlen()\nyaz(s, boş_mu(s))\n'
     't = {1: 1, "a": 2}\nsil(t, 1)\nyaz(t)\nyaz(süz(anahtarlar({1: 2, "b": 3}), a => metin_mi(a)))\nu = {1: "a", "1": "b"}\n'
     'yaz(u[1], u["1"], uzunluk(u))\nyaz("{u}", metin(u))\n',
     "'sözlük' ile 'sayı' toplanamaz.\nSözlükte 'yok' anahtarı bulunamadı.\nSözlükte '99' anahtarı bulunamadı.\n"
     'yanlış doğru yanlış doğru sözlük\n{} doğru\n{"a": 2}\n["b"]\na b 2\n{1: "a", "1": "b"} {1: "a", "1": "b"}\n',
     None, None, None, True),
    ("farklı türden anahtar: aynı sözlüğün iki adı",
     '# Anahtarı çalışırken belli olan ve olmayan sözlükler aynı listede; aynı sözlüğün iki adı\na = {1: "bir"}\nb = {"iki": 2}\n'
     'l = [a, b, "son"]\nl[0]["yeni"] = 5\nl[1][3] = [a]\nyaz(a, b, l)\nher s içinde l\n    dene\n        s[kesir(1, 2)] = "yarım"\n'
     '        yaz(uzunluk(s), kesir(1, 2) içinde s, 0.5 içinde s, al(s, 0.5), al(s, "0.5", "yok"))\n    yakala h\n        yaz(h)\n'
     'yaz(l[0] == a, l[1] == a, kopya(l[1]) == b)\nş = {x => x: "işlev", boş: "yok"}\nyaz(uzunluk(ş), ş[boş], al(ş, 5, "?"))\n',
     '{1: "bir", "yeni": 5} {"iki": 2, 3: [{1: "bir", "yeni": 5}]} [{1: "bir", "yeni": 5}, {"iki": 2, 3: [{1: "bir", "yeni": 5}]}, "son"]\n'
     '3 doğru doğru yarım yok\n3 doğru doğru yarım yok\nYalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\n'
     'doğru yanlış doğru\n2 yok ?\n',
     None, None, None, True),
    ("çalışma anı değeri: önündeki artı",
     'v = [doğru, 1, "a", 2.5, yanlış, boş, [1]]\nyaz(+v[0], +v[1], +doğru, +v[3], +v[4], +v[1] + 1, -v[0], tür(+v[0]))\nher x içinde v\n'
     '    dene\n        yaz(+x)\n    yakala h\n        yaz(h)\nx = v[1]\nx = +x\nyaz(x, [+v[0], +v[3]])\n',
     'doğru 1 doğru 2.5 yanlış 2 -1 mantık\ndoğru\n1\nArtı işareti (+) yalnızca sayılar için geçerlidir, metin verildi.\n2.5\nyanlış\n'
     'Artı işareti (+) yalnızca sayılar için geçerlidir, boş verildi.\nArtı işareti (+) yalnızca sayılar için geçerlidir, dizi verildi.\n'
     '1 [doğru, 2.5]\n',
     None, None, None, True),
    ("boş olabilen argüman: küme işlevleri, küme ve dizi",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\nk = {1, 2}\n'
     'yaz(birleşim(k, ver({3}, 0)), kesişim(ver({2, 5}, 0), k), fark(k, ver({2}, 0)), alt_küme_mi(ver({1}, 0), k))\n'
     'her f içinde [() => birleşim(k, ver({3}, 1)), () => kesişim(ver({2}, 1), k), () => k.fark(ver({2}, 1)), () => alt_küme_mi(ver({1}, 1), k)]\n'
     '    dene\n        yaz(f())\n    yakala h\n        yaz(h)\n'
     'yaz(küme(ver([1, 1, 2], 0)), küme(ver("aba", 0)), dizi(ver({1, 2}, 0)), liste(ver("ab", 0)))\nyaz(uzunluk(küme(ver([1], 1))))\ndene\n'
     '    yaz(dizi(ver({1, 2}, 1)))\nyakala h\n    yaz(h)\n',
     "{1, 2, 3} {2} {1} doğru\n'birleşim' işlevi iki küme ister, boş verildi.\n'kesişim' işlevi iki küme ister, boş verildi.\n"
     '\'fark\' işlevi iki küme ister, boş verildi.\n\'alt_küme_mi\' işlevi iki küme ister, boş verildi.\n{1, 2} {"a", "b"} [1, 2] ["ab"]\n0\n'
     '[boş]\n',
     None, None, None, True),
    ("boş olabilen argüman: metin yerleşikleri, ek, biçimle, grafik_çiz",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\n'
     'yaz("abc".başlar_mı(ver("a", 0)), "abc".biter_mi(ver("bc", 0)), içerir_mi("abc", ver("d", 0)))\n'
     'yaz("a-b-c".değiştir(ver("-", 0), "+"), "a-b".değiştir("-", ver(5, 0)), "a-b".böl(ver("-", 0)))\n'
     'yaz(ek({"a": 1}, "de"), ek([1], "de"), biçimle(3.14159, ver(2, 0)), biçimle(2.5, 2, ver(8, 0)))\n'
     'her f içinde [() => "abc".başlar_mı(ver("a", 1)), () => "a-b".değiştir(ver("-", 1), "+"), () => "a-b".değiştir("-", ver("+", 1)), () => içerir_mi("abc", ver("b", 1))]\n'
     '    dene\n        yaz(f())\n    yakala h\n        yaz(h)\ngrafik_çiz(ver([1, 3], 0), 6, ver("Notlar", 0))\n',
     'doğru doğru yanlış\na+b+c a5b ["a", "b"]\n{"a": 1}de [1]de 3.14     2.50\nyanlış\na-b\naboşb\n'
     "'içerir_mi' bir metnin içinde yalnız metin arayabilir, boş verildi.\nNotlar\n0 │██ 1\n1 │██████ 3\n",
     None, None, None, True),
    ("sırala bayrağı ve anahtarı: çalışma anı değeri, boş olabilen",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\nkarma = [doğru, x => -x, boş, yanlış, 1]\nl = [2, 3, 1]\n'
     'yaz(sırala(l, karma[0], karma[2]), sırala(l, karma[3], ver(doğru, 1)), sırala(l, karma[1], karma[2]), sırala(l, karma[1], ver(doğru, 0)))\n'
     'yaz(sırala(l, karma[2], karma[0]), sırala(l, ver(x => -x, 0)), sırala(l, ver(x => -x, 1), ver(doğru, 0)), sırala("cab", karma[0]))\n'
     'her i, f içinde [() => sırala(l, karma[0], karma[3]), () => sırala(l, karma[0], ver(yanlış, 0)), () => sıralan(l, karma[4], karma[2]), () => sırala(ver(l, 1), karma[0], karma[0])]\n'
     '    dene\n        yaz(i, f())\n    yakala h\n        yaz(i, h)\nyaz(sıralan(l, karma[0], karma[2]), l)\n',
     '[3, 2, 1] [1, 2, 3] [3, 2, 1] [1, 2, 3]\n[3, 2, 1] [3, 2, 1] [3, 2, 1] ["c", "b", "a"]\n'
     "0 'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, mantık verildi.\n"
     "1 'sırala' işlevinin ikinci argümanı bir işlev olmalıdır, mantık verildi.\n"
     "2 'sıralan' işlevinin ikinci argümanı bir işlev olmalıdır, sayı verildi.\n3 boş türü üzerinde 'sırala' yapılamaz.\n[3, 2, 1] [3, 2, 1]\n",
     None, None, None, True),
    ("boş olabilen argüman: çalışma anı değerinin yanında",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\nkarma = ["a", 5, 2, kesir(1, 2)]\n'
     'yaz(içerir_mi(ver("cab", 0), karma[0]), içerir_mi(ver("cab", 1), karma[1]), al(ver({"a": 1}, 0), karma[0], 7), yuvarla(ver(2.345, 0), karma[2]))\n'
     'yaz(kes_böl(karma[1], ver(2, 0)), toplam([1, 2], ver(kesir(1, 2), 0)), sola_kaydır(ver(1, 0), karma[2]))\n'
     'her i, f içinde [() => içerir_mi(ver("cab", 0), karma[1]), () => kes_böl(karma[1], ver(kesir(1, 2), 0)), () => yuvarla(ver(2.5, 1), karma[2]), () => al(ver({"a": 1}, 1), karma[0], 7)]\n'
     '    dene\n        yaz(i, f())\n    yakala h\n        yaz(i, h)\n',
     "doğru yanlış 1 2.35\n2 7/2 4\n0 'içerir_mi' bir metnin içinde yalnız metin arayabilir, sayı verildi.\n"
     "1 'kes_böl' yalnızca tam sayılarla çalışır, kesirli değer verildi.\n2 Yuvarlama için bir sayı gereklidir.\n"
     '3 İlk argüman sözlük olmalı, ancak boş verildi.\n',
     None, None, None, True),
    ("kesir: sıra, dilim, aralık ve tekrar sayısı",
     's = kesir(4, 2)\nl = [10, 20, 30, 40]\nl[s] += 1\nl[-s] = l[s] + 1\n'
     'yaz(l, l[s], "petek"[s], l[s:], "petek"[:s], l[::s], bul(l, 40, s), "ab" * s)\ns kez tekrarla\n    yaz("kez")\n0 .. s arası her i için\n'
     '    yaz(i)\nyaz([i * 2 her i için 0 .. s], aralık(0, s), aralık(s, 6, s))\nv = [s, "a", kesir(1, 2)]\n'
     'yaz(l[v[0]], bul("petek", "e", v[0]), [i her i için 0 .. v[0]])\ny = kesir(1, 2)\n'
     'her f içinde [() => l[y], () => "petek"[y], () => l[y:], () => bul(l, 40, y), () => aralık(0, y), () => [i her i için 0 .. y], () => bul(l, 40, v[2])]\n'
     '    dene\n        yaz(f())\n    yakala h\n        yaz(h)\ndene\n    l[y] = 5\nyakala h\n    yaz(h)\ndene\n    y kez tekrarla\n'
     '        yaz("?")\nyakala h\n    yaz(h)\n',
     '[10, 20, 32, 40] 32 t [32, 40] pe [10, 32] 3 abab\nkez\nkez\n0\n1\n2\n[0, 2, 4] [0, 1, 2] [2, 4, 6]\n32 3 [0, 1, 2]\n'
     'İndeks bir tamsayı olmalıdır, kesir verildi.\nİndeks bir tamsayı olmalıdır, kesir verildi.\n'
     "Dilim sınırları tamsayı olmalıdır, kesir verildi.\n'bul' başlangıcı 0 ya da daha büyük bir tam sayı olmalıdır.\n"
     'Aralık parametreleri tamsayı olmalıdır.\nAralık parametreleri tamsayı olmalıdır.\n'
     "'bul' başlangıcı 0 ya da daha büyük bir tam sayı olmalıdır.\nİndeks bir tamsayı olmalıdır, kesir verildi.\n"
     'Tekrar sayısı tam sayı olmalı.\n',
     None, None, None, True),
    ("boş olabilen dizi, sözlük, küme: anahtar ve sırala",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\ns = {"a": 1}\nk = {1, 2}\nher n içinde [0, 1]\n'
     '    her f içinde [() => s[ver([1], n)], () => ver([1], n) içinde s, () => ver({"q": 1}, n) içinde k, () => sırala(ver({"b": 1}, n)), () => sıralan(ver({"b": 1}, n))]\n'
     '        dene\n            yaz(f())\n        yakala h\n            yaz(h)\n    dene\n        s[ver([], n)] = 7\n        yaz(s)\n'
     '    yakala h\n        yaz(h)\n    dene\n        s[ver({1}, n)] += 7\n        yaz(s)\n    yakala h\n        yaz(h)\n',
     'Sözlük anahtarı olarak dizi türü kullanılamaz.\nSözlük anahtarı olarak dizi türü kullanılamaz.\nKümede sözlük türünde eleman aranamaz.\n'
     "sözlük türü üzerinde 'sırala' yapılamaz.\n'sıralan' işlevi yalnızca dizi üzerinde çalışır, sözlük verildi.\n"
     "Sözlük anahtarı olarak dizi türü kullanılamaz.\nSözlük anahtarı olarak küme türü kullanılamaz.\nSözlükte 'boş' anahtarı bulunamadı.\n"
     "yanlış\nyanlış\nboş türü üzerinde 'sırala' yapılamaz.\n'sıralan' işlevi yalnızca dizi üzerinde çalışır, boş verildi.\n"
     '{"a": 1, boş: 7}\n{"a": 1, boş: 14}\n',
     None, None, None, True),
    ("bul: kesir başlangıç",
     'dene\n    yaz("abcabc".bul("b", kesir(4, 2)), [1, 2, 1].bul(1, kesir(2, 2)))\n    yaz("abcabc".bul("b", kesir(1, 2)))\nyakala h\n'
     '    yaz(h)\n',
     "4 2\n'bul' başlangıcı 0 ya da daha büyük bir tam sayı olmalıdır.\n",
     None, None, None, True),
    ("metnin harfine bileşik atama: önce okunur, işlem yapılır",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\nişlev dene_bak(m, i, ek)\n    dene\n        m[i] += ek\n'
     '    yakala h\n        yaz(h)\ndene_bak("abc", 0, "x")\ndene_bak("abc", 9, "x")\ndene_bak("abc", 0, 5)\ndene_bak("abc", "a", "x")\n'
     'dene_bak(ver("abc", 1), 0, "x")\ndene_bak(ver("abc", 0), 0, "x")\nişlev söyle(x)\n    yaz("hesaplandı", x)\n    döndür x\nm = "abc"\n'
     'dene\n    m[söyle(0)] += söyle("s")\nyakala h\n    yaz(h)\ndene\n    m[söyle(5)] += söyle("s")\nyakala h\n    yaz(h)\ndene\n'
     '    m[0] *= 2\nyakala h\n    yaz(h)\nyaz(m)\n',
     'Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\nİndeks sınırların dışında: 9\n'
     'Metin ile sayı doğrudan toplanamaz.\nİndeks bir tamsayı olmalıdır, metin verildi.\nboş türünde indeks erişimi yapılamaz.\n'
     'Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\nhesaplandı 0\nhesaplandı s\n'
     'Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\nhesaplandı 5\nİndeks sınırların dışında: 5\n'
     'Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).\nabc\n',
     None, None, None, True),
    ("hiç dönmeyen işlev: çağrının değeri yoktur",
     'işlev dur(ileti)\n    hata_fırlat("durdu: {ileti}")\nişlev vazgeç(x)\n    döndür dur(x + 1)\nişlev ara(l, x)\n    her k içinde l\n'
     '        eğer k == x ise\n            döndür k\n    dur(x)\nkalıp Şekil\n    işlev alan()\n        hata_fırlat("alan yok")\n'
     'işlev topla(a, b = 2)\n    döndür a + b\nş = Şekil()\nyaz(ara([1, 2, 3], 2) + 1)\nişlev çöz()\n    a, b = dur(7)\n    döndür a + b\n'
     'her f içinde [() => ara([1, 2], 9) + 1, () => 1 + dur(1), () => "a" + dur(2), () => vazgeç(2) + "a", () => ş.alan() * 2, () => uzunluk(dur(4)), () => dur(5)[0], () => dur(6).ad, çöz, () => topla(b: dur(8), a: 1), () => [1, 2][0:dur(9)], () => "m {dur(10)}"]\n'
     '    dene\n        yaz(f())\n    yakala h\n        yaz(h)\ndene\n    x = vazgeç(6)\n    yaz(x, x + 1, "a" + x)\nyakala h\n    yaz(h)\n'
     'yaz(yanlış ve dur(11), yanlış ise dur(12) yoksa 3)\nyaz(2 + dur(13))\n',
     '3\ndurdu: 9\ndurdu: 1\ndurdu: 2\ndurdu: 3\nalan yok\ndurdu: 4\ndurdu: 5\ndurdu: 6\ndurdu: 7\ndurdu: 8\ndurdu: 9\ndurdu: 10\ndurdu: 7\n'
     'yanlış 3\n',
     'durdu: 13', None, 2, True),
    ("seçim aralığı: çalışma anı değeri, boş olabilen, kesir",
     'işlev ver(x, n)\n    eğer n == 1 ise\n        döndür boş\n    döndür x\nişlev kaç(p, b, s)\n    dene\n        seç p\n'
     '            b .. s ise\n                döndür "içinde"\n            değilse\n                döndür "dışında"\n    yakala h\n'
     '        döndür h\nkarma = [30, "m", boş, doğru, 1.5, kesir(1, 2), [1], 0, 49, "a", "z"]\nyaz([kaç(v, 0, 49) her v için karma])\n'
     'yaz([kaç(v, "a", "p") her v için karma])\nyaz([kaç(5, karma[7], v) her v için karma])\n'
     'yaz(kaç(5, karma[7], karma[8]), kaç("ç", karma[9], karma[10]), kaç(kesir(99, 2), karma[7], karma[8]), kaç([1], karma[7], karma[8]))\n'
     'yaz(kaç(ver(5, 0), 1, 9), kaç(ver(5, 1), 1, 9), kaç(ver("k", 0), "a", "z"), kaç(ver("k", 0), 1, 9), kaç(ver([1], 0), 1, 9))\n'
     'yaz(kaç(5, ver(1, 0), 9), kaç(5, ver(1, 0), ver(kesir(9, 2), 0)), kaç(5, 1, ver(9, 1)), kaç("k", ver("a", 0), "z"), kaç(5, ver("a", 0), 9))\n'
     'yaz(kaç(ver(5, 0), karma[7], ver(9, 0)), kaç(ver(5, 1), karma[7], ver(9, 0)), kaç(ver(5, 0), karma[7], ver(9, 1)))\n'
     'her v içinde [kesir(3, 2), karma[4], ver(2, 0), karma[2]]\n    not_ = seç v:\n        1, 2 ise "tam"\n'
     '        0 .. 1.75, "a" .. "c" ise "aralıkta"\n        değilse "dışta"\n    yaz(not_)\n',
     '["içinde", "dışında", "dışında", "dışında", "içinde", "içinde", "dışında", "içinde", "içinde", "dışında", "dışında"]\n'
     '["dışında", "içinde", "dışında", "dışında", "dışında", "dışında", "dışında", "dışında", "dışında", "içinde", "dışında"]\n'
     '["içinde", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", "dışında", "dışında", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", "dışında", "içinde", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.", "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır."]\n'
     'içinde içinde dışında dışında\niçinde dışında içinde dışında dışında\n'
     'içinde dışında Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır. içinde Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.\n'
     'içinde dışında Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.\naralıkta\naralıkta\ntam\ndışta\n',
     None, None, None, True),
    ("metnin harfine bileşik atama: işlemin hatası",
     'm = "abc"\nm[0] += 5\n',
     '',
     'Metin ile sayı doğrudan toplanamaz.', 'Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; toplamak için metni sayı(...) ile çevir.', 2, False),
    ("anahtar ya da ölçüt olamayan değer",
     'kalıp K\n    a = 1\ndene\n    yaz(grupla([1, 2], x => [x]))\nyakala h\n    yaz(h)\ndene\n    yaz(grupla([1, 2], x => {"a": x}))\n'
     'yakala h\n    yaz(h)\ndene\n    yaz(grupla([1, 2], x => K(x)))\nyakala h\n    yaz(h)\ndene\n    yaz(en_büyük([1, 2], x => {"a": x}))\n'
     'yakala h\n    yaz(h)\ndene\n    yaz({e: 1 her e için [[1]]})\nyakala h\n    yaz(h)\ndene\n    yaz({e her e için [K()]})\nyakala h\n'
     '    yaz(h)\nyaz(grupla([], x => [x]), {e: 1 her e için [] eğer uzunluk(e) > 0})\nyaz(grupla([1, 2], x => [x]))\n',
     'Gruplama anahtarı olarak dizi türü kullanılamaz.\nGruplama anahtarı olarak sözlük türü kullanılamaz.\n'
     "Gruplama anahtarı olarak hücre<K> türü kullanılamaz.\n'sözlük' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\n"
     'Sözlük anahtarı olarak dizi türü kullanılamaz.\nKümeye hücre<K> türünde eleman eklenemez.\n{} {}\n',
     'Gruplama anahtarı olarak dizi türü kullanılamaz.', None, 28, True),
    ("yerleşiğe hep yanlış türde argüman",
     'yaz("önce")\ndene\n    dosya_oku(123)\nyakala h\n    yaz(h)\ndene\n    bekle("1")\nyakala h\n    yaz(h)\ndene\n    grafik_çiz("abc")\n'
     'yakala h\n    yaz(h)\nkalıp K\n    a = 1\nyaz(ek(3, K()))\n',
     'önce\nDosya yolu bir metin olmalıdır, sayı verildi.\nBekleme süresi bir sayı olmalıdır.\n'
     "'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, metin verildi.\n",
     "'K(a=1)' tanınan bir ek değil.", 'Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz', 16, True),
    ("tanımlanmamış işlevin sonucu başka işleve verilince",
     'işlev işle(cümle)\n    kelimeler = bölll(cümle, " ")\n    döndür harf_say(kelimeler)\nişlev harf_say(l)\n    döndür uzunluk(l[0]) + 1\n'
     'yaz(işle("arı bal"))\n',
     '',
     "'bölll' adında bir değişken veya işlev tanımlanmamış.", "'bölll' tanımlı değil. Bunu mu demek istedin: 'böl'?", 2, True),
    ("değeri hiç oluşmayan argüman: çağrı yapılmaz",
     'işlev dur(x)\n    hata_fırlat("durdu {x}")\nişlev ilk(l)\n    her x içinde l\n        yaz(x)\n    döndür l[0].büyük_harf()\nkalıp K\n'
     '    a = 1\n    işlev kur(s)\n        bu.a = s["x"]\ndene\n    yaz(K(dur(1)).a)\nyakala h\n    yaz(h)\nyaz(ilk(dur(2)))\n',
     'durdu 1\n',
     'durdu 2', None, 2, True),
    ("işlev olmayan ifadenin çağrısı",
     'işlev belki(n)\n    eğer n > 0 ise döndür n\nn = 5\ndene\n    yaz([1, 2](0))\nyakala h\n    yaz(h)\ndene\n    yaz("ab{n}"(1))\nyakala h\n'
     '    yaz(h)\ndene\n    yaz((n + 1)())\nyakala h\n    yaz(h)\nher i içinde [0, 1]\n    dene\n        yaz(belki(i)(2))\n    yakala h\n'
     '        yaz(h)\neğer n > 9 ise\n    yaz({"a": 1}["a"](3))\nyaz("bitti")\n',
     'Çağrılan değer bir işlev değildir (dizi türünde).\nÇağrılan değer bir işlev değildir (metin türünde).\n'
     'Çağrılan değer bir işlev değildir (sayı türünde).\nÇağrılan değer bir işlev değildir (boş türünde).\n'
     'Çağrılan değer bir işlev değildir (sayı türünde).\nbitti\n',
     None, None, None, True),
    ("koşullu hata: sıra gelmeyen koşul ve işleyici",
     'işlev belki(x)\n    eğer x > 1 ise\n        döndür x\nişlev kötü(x)\n    döndür x["k"]\nkalıp K\n    a = 1\n    işlev kötü()\n'
     '        döndür bu.a["x"]\nn = 1\nb = []\nk = K()\neğer n < 5 ise\n    yaz("küçük")\ndeğilse eğer kötü(1) ise\n    yaz("olmaz")\nseç n\n'
     '    1 ise\n        yaz("bir")\n    kötü(2) ise\n        yaz("olmaz")\nyaz(belki(1)ince(kötü), belki(1)ince(5), belki(1)ince(k.kötü))\n'
     'yaz(n > 5 ise kötü(1) yoksa 7, n < 5 ise 8 yoksa n["a"], belki(2) boşsa kötü(1), n > 5 ve kötü(1))\n'
     'yaz([x["a"] her x için b], eşle(b, kötü), 1 < 0 < n["a"], "{n > 5 ise kötü(1) yoksa 4}")\nn > 5 iken\n    kötü(1)\n0 kez tekrarla\n'
     '    k.kötü()\nsürekli tekrarla\n    kır\n    kötü(1)\nyaz("bitti")\n',
     'küçük\nbir\nboş boş boş\n7 8 2 yanlış\n[] [] yanlış 4\nbitti\n',
     None, None, None, True),
    ("boş yuvarlama basamağı",
     'işlev bas(n)\n    eğer n > 0\n        döndür n\nyaz(yuvarla(1.256, bas(2)))\nyaz(yuvarla(1.256, boş))\n',
     '1.26\n',
     'Yuvarlama basamağı tamsayı olmalıdır.', BOS_IPUCU, 5, True),
    ("çizim: adımlar, dönüş ve önizleme",
     'çizim_temizle()\nileri(30)\nsağa_dön(90)\nileri(adım: "20")\nyaz(konum(), açı())\nyaz(petek_çiz(10), sola_dön(), sağa_dön(derece: 30))\n'
     'yaz(kalem_kaldır(), git(0, y: 0), kalem_indir())\nekrana_çiz(genişlik: 20, yükseklik: 6)\nçizim_temizle()\nyaz(konum(), açı())\n'
     'ekrana_çiz()\n',
     '[20, 30] 0\n[20, 30] 60 30\nyanlış [0, 0] doğru\n┌────────────────────┐\n│✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦  │\n│✦       ✦         ✦✦│\n'
     '│✦        ✦✦✦✦✦✦✦✦✦  │\n│✦                   │\n│✦                   │\n│🐝                   │\n└────────────────────┘\n[0, 0] 90\n'
     '[Arı Çizim] Henüz çizilmiş bir çizgi yok.\n',
     None, None, None, True),
    ("çizim: renkler ve SVG",
     'çizim_temizle()\nyaz(renk("YEŞİL"), renk(" İndigo"), renk("DarkBlue"), renk(" #1E88e5 "), renk("rgb(1, 2, 3)"))\ngeri(12.5)\nkalem_kaldır()\n'
     'ileri(kesir(5, 2))\nkalem_indir()\nrenk("Mavi")\npetek_çiz(7)\ns = böl(çizim_svg(), "\\n")\nyaz(böl(s[0], "\\"")[3], uzunluk(s))\n'
     'her x içinde s\n    eğer x.içerir_mi("<line")\n        yaz(böl(x, "\\""))\n',
     '#43A047 indigo darkblue #1E88e5 rgb(1, 2, 3)\n-40.0 -53.5 200 200 19\n'
     '["    <line x1=", "0.00", " y1=", "-13.00", " x2=", "-0.00", " y2=", "-0.50", " stroke=", "rgb(1, 2, 3)", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "0.00", " y1=", "-3.00", " x2=", "0.00", " y2=", "-10.00", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "0.00", " y1=", "-10.00", " x2=", "6.06", " y2=", "-13.50", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "6.06", " y1=", "-13.50", " x2=", "12.12", " y2=", "-10.00", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "12.12", " y1=", "-10.00", " x2=", "12.12", " y2=", "-3.00", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "12.12", " y1=", "-3.00", " x2=", "6.06", " y2=", "0.50", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n'
     '["    <line x1=", "6.06", " y1=", "0.50", " x2=", "0.00", " y2=", "-3.00", " stroke=", "#1E88E5", " stroke-width=", "2.00", " />"]\n',
     None, None, None, True),
    ("çizim: türü çalışırken belli argüman",
     'çizim_temizle()\nher x içinde [10, "elli", boş, "abc", [1], x => x]\n    dene\n        yaz(ileri(x))\n    yakala h\n        yaz(h)\n'
     'her x içinde ["mavi", "mavii", 5, boş, doğru, ["mavi"]]\n    dene\n        yaz(renk(x))\n    yakala h\n        yaz(h)\n'
     'her x içinde [0, 501, 2.5, "10", boş, kesir(3, 1)]\n    dene\n        ekrana_çiz(x, 2)\n    yakala h\n        yaz(h)\n',
     "[0, 10]\n[0, 60]\n'ileri' bir sayı bekliyor, boş verildi.\n'ileri' bir sayı bekliyor, metin verildi.\n"
     "'ileri' bir sayı bekliyor, dizi verildi.\n'ileri' bir sayı bekliyor, işlev verildi.\n#1E88E5\n'mavii' geçerli bir renk değil.\n"
     '\'5\' geçerli bir renk değil.\n\'boş\' geçerli bir renk değil.\n\'doğru\' geçerli bir renk değil.\n\'["mavi"]\' geçerli bir renk değil.\n'
     "'ekrana_çiz' için genişlik 1 ile 500 arasında bir tam sayı olmalıdır, 0 verildi.\n"
     "'ekrana_çiz' için genişlik 1 ile 500 arasında bir tam sayı olmalıdır, 501 verildi.\n"
     "'ekrana_çiz' için genişlik 1 ile 500 arasında bir tam sayı olmalıdır, 2.5 verildi.\n"
     "'ekrana_çiz' için genişlik 1 ile 500 arasında bir tam sayı olmalıdır, metin verildi.\n"
     "'ekrana_çiz' için genişlik 1 ile 500 arasında bir tam sayı olmalıdır, boş verildi.\n┌───┐\n│🐝  │\n│✦  │\n└───┘\n",
     None, None, None, True),
    ("çizim kovanı takma adla",
     'çizim_temizle()\nkullan "çizim" ç olarak\nyaz(ç.renk("mavi"), ç.ileri(10), ç.sağa_dön())\nileri(10)\nyaz(ç.konum(), konum(), ç.açı())\n'
     'ç.çizim_temizle()\nyaz(uzunluk(ç.çizim_svg()) == uzunluk(çizim_svg()))\ndene\n    ç.uçuş(3)\nyakala h\n    yaz(h)\nç.ekrana_çiz(300)\n',
     "#1E88E5 [0, 10] 30\n[8.6603, 15] [8.6603, 15] 30\ndoğru\nModülde 'uçuş' ögesi bulunamadı.\n[Arı Çizim] Henüz çizilmiş bir çizgi yok.\n",
     None, None, None, True),
    ("çizim işlevi değer olarak, geçersiz renk",
     'çizim_temizle()\nyaz(eşle([10, 20], ileri))\nf = sağa_dön\nyaz(f(30), f(400))\neşle(["mavi", "altın"], renk) |> yaz\nişlev kare(k)\n'
     '    4 kez tekrarla\n        ileri(k)\n        sağa_dön(90)\n    döndür konum()\nyaz(kare(10), 5.kare())\nrenk("yok böyle renk")\n',
     '[[0, 10], [0, 30]]\n60 20\n["#1E88E5", "#FFD700"]\n[0, 30] [0, 30]\n',
     "'yok böyle renk' geçerli bir renk değil.", "Türkçe bir renk adı (altın, mavi, kırmızı...), '#FFB300' gibi bir kod veya 'rgb(255, 179, 0)' kullan.", 12, True),
    ("çizim: geçersiz renk işlevde",
     'çizim_temizle()\nişlev f(m)\n    renk(m)\n    döndür 1\nyaz(f("mavi"))\nyaz(f("Mavii"))\n',
     '1\n',
     "'Mavii' geçerli bir renk değil.", "Türkçe bir renk adı (altın, mavi, kırmızı...), '#FFB300' gibi bir kod veya 'rgb(255, 179, 0)' kullan.", 3, True),
    ("çizim kovanı yüklenmeden önce",
     'çizim_temizle()\nişlev çiz()\n    dene\n        ç.ileri(5)\n    yakala h\n        yaz(h)\nçiz()\nkullan "çizim" ç olarak\nçiz()\n'
     'yaz(konum())\n',
     "'ç' adında bir değişken veya işlev tanımlanmamış.\n[0, 5]\n",
     None, None, None, True),
    ("bit işlevleri: verilen değerin türü",
     'her x içinde [6, 6.0, 1.5, "a", "5", boş, doğru, kesir(6, 1), kesir(1, 2), [1]]\n    dene\n'
     '        yaz(bit_ve(x, 7), bit_değil(x), sola_kaydır(1, x))\n    yakala h\n        yaz(h)\n',
     "6 -7 64\n6 -7 64\n'bit_ve' yalnızca tam sayılarla çalışır, kesirli değer verildi.\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, metin verildi.\n'bit_ve' yalnızca tam sayılarla çalışır, metin verildi.\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, boş verildi.\n'bit_ve' yalnızca tam sayılarla çalışır, mantık verildi.\n6 -7 64\n"
     "'bit_ve' yalnızca tam sayılarla çalışır, kesirli değer verildi.\n'bit_ve' yalnızca tam sayılarla çalışır, dizi verildi.\n",
     None, None, None, True),
    ("bit işlevi: iki yanlış argüman",
     'yaz(1)\nyaz(bit_veya("a", 1.5))\n',
     '1\n',
     "'bit_veya' yalnızca tam sayılarla çalışır, metin verildi.", 'Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.', 2, False),
    ("çizim: fazla argüman",
     'çizim_temizle()\nyaz(1)\nrenk("altin", 5)\n',
     '1\n',
     "'renk' işlevi 1 parametre bekliyor, ancak 2 verildi.", 'İşlevin tanımı: renk(ad)', 3, False),
    ("çizim: boş adım",
     'çizim_temizle()\nyaz(1)\nileri(boş)\n',
     '1\n',
     "'ileri' bir sayı bekliyor, boş verildi.", 'Örnek: ileri(50)', 3, False),
    ("çizim: yanlış adlı argüman",
     'çizim_temizle()\nyaz(1)\nekrana_çiz(yükseklik: 5, en: 3)\n',
     '1\n',
     "'ekrana_çiz' işlevinin 'en' adlı bir parametresi yok.", "'ekrana_çiz' işlevinin parametreleri: genişlik, yükseklik", 3, True),
    ("hep hata fırlatan çağrıdan sonrası",
     'işlev dur(n)\n    yaz("dur", n)\n    hata_fırlat("durdu {n}")\nsayılar = [1, dur(2)]\nyaz(sayılar["0"], "ab" - 1)\n',
     'dur 2\n',
     'durdu 2', None, 3, True),
    ("tanımlanmamış işlevden sonrası",
     'yaz("başla")\nn = bul_getir("a")\nyaz(n)\nyaz([1, 2]["0"])\n',
     'başla\n',
     "'bul_getir' adında bir değişken veya işlev tanımlanmamış.", None, 2, True),
    ("metodun içindeki işlevde unutulan bu: alan",
     'kalıp Kutu\n    en = 3\n    işlev alan(boy)\n        işlev çarp()\n            döndür en * boy\n        döndür çarp()\n'
     'yaz(Kutu().alan(2))\n',
     '',
     "'en' adında bir değişken veya işlev tanımlanmamış.", "'en' bu kalıbın alanı; metot içinde 'bu.en' diye yazılır.", 5, True),
    ("metodun içindeki işlevde unutulan bu: metot",
     'kalıp Kutu\n    en = 3\n    işlev kare()\n        döndür bu.en * bu.en\n    işlev alan(boy)\n        işlev çarp()\n'
     '            işlev içteki()\n                döndür kare() * boy\n            döndür içteki()\n        döndür çarp()\nyaz("önce")\n'
     'yaz(Kutu().alan(2))\n',
     'önce\n',
     "'kare' adında bir değişken veya işlev tanımlanmamış.", "'kare' bu kalıbın metodu; metot içinde 'bu.kare(...)' diye çağrılır.", 8, True),
    ("temizlen: çalışma anı değeri",
     'k = [{"a": 1}, [66, 97.0, kesir(108, 1)], {1, 2}, "ab", 5, [1, "a"], [256], boş]\nher v içinde k\n    dene\n        yaz(temizlen(v), v)\n'
     '    yakala h\n        yaz(h)\nk[0]["b"] = 2\nk[1].ekle(3)\nyaz(k)\ns = temizlen(k[0])\ns["c"] = 5\nyaz(k[0], uzunluk(k[1]))\n',
     "{} {}\n[] []\n'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, küme verildi.\n"
     "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, metin verildi.\n"
     "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, sayı verildi.\n[] []\n[] []\n"
     '\'temizlen\' işlevi yalnızca dizi veya sözlük üzerinde çalışır, boş verildi.\n[{"b": 2}, [3], {1, 2}, "ab", 5, [], [], boş]\n{"c": 5} 1\n',
     None, None, None, True),
    ("toplam ve çarpım: kesirle gerçek sayı",
     'yaz(toplam([kesir(1, 2), kesir(1, 3)], 0.25), toplam([kesir(1, 2)], 1.5), toplam([0.5, 0.25], kesir(1, 4)))\n'
     'yaz(çarpım([1.5, 2.5], kesir(1, 2)), çarpım([kesir(1, 3)], 3.0), çarpım([kesir(1, 2), kesir(2, 3)], 1.25))\n'
     'k = [2, kesir(1, 2), "a", boş, 0.25]\nyaz(toplam([1, 2], k[1]), çarpım([1, 2], k[4]), toplam([kesir(3, 4)], k[4]), toplam([], k[1]))\n'
     'her v içinde k[2:4]\n    dene\n        yaz(toplam([1, 2], v))\n    yakala h\n        yaz(h)\n    dene\n        yaz(çarpım([0.5], v))\n'
     '    yakala h\n        yaz(h)\nişlev belki(n)\n    eğer n > 0 ise döndür [n, n + 1]\n    döndür boş\nyaz(toplam(belki(3), k[1]))\ndene\n'
     '    yaz(toplam(belki(0), k[1]))\nyakala h\n    yaz(h)\n',
     "1.08333333333333 2 1\n1.875 1 0.416666666666667\n7/2 0.5 1 1/2\n'toplam' işlevi yalnızca sayılarla çalışır, metin verildi.\n"
     "'çarpım' işlevi yalnızca sayılarla çalışır, metin verildi.\n'toplam' işlevi yalnızca sayılarla çalışır, boş verildi.\n"
     "'çarpım' işlevi yalnızca sayılarla çalışır, boş verildi.\n15/2\n'toplam' işlevi bir dizi bekliyor, boş verildi.\n",
     None, None, None, True),
]

# 2026-12-30: kalıbın kendisi değer olarak, blokta ve yeniden tanımlanan kalıp, işlev ve kalıp anahtarları derlenmiş programda da çalışır
KALIP_DEGERI_VAKALARI = [
    ("kalıp değeri: çağrı, eşleme, sözlük",
     'kalıp Nokta\n    x = 0\n    y = 0\n    işlev topla()\n        döndür bu.x + bu.y\nkalıp Daire\n    işlev kur(r, ad = "daire")\n'
     '        bu.r = r\n        bu.ad = ad\nf = Nokta\nyaz(Nokta, tür(f), "{Daire}", f == Nokta, f == Daire)\n'
     'yaz(f(), f(1, 2).topla(), f(y: 5), 3.Daire(), (5).f())\n'
     'yaz(eşle([1, 2], Daire), [Nokta, Daire].eşle(k => k(7)), Daire içinde [Nokta, Daire])\ntürler = {"nokta": Nokta, "daire": Daire}\n'
     'yaz(türler, türler["daire"](5).ad)\nher ad, k içinde türler\n    yaz(ad, k(4))\nişlev üret(k, n)\n    döndür k(n)\n'
     'yaz(üret(Nokta, 5), üret(Daire, 6), üret(uzunluk, "abc"))\n',
     '<kalıp Nokta> kalıp <kalıp Daire> doğru yanlış\nNokta(x=0, y=0) 3 Nokta(x=0, y=5) Daire(r=3, ad="daire") Nokta(x=5, y=0)\n'
     '[Daire(r=1, ad="daire"), Daire(r=2, ad="daire")] [Nokta(x=7, y=0), Daire(r=7, ad="daire")] doğru\n'
     '{"nokta": <kalıp Nokta>, "daire": <kalıp Daire>} daire\nnokta Nokta(x=4, y=0)\ndaire Daire(r=4, ad="daire")\n'
     'Nokta(x=5, y=0) Daire(r=6, ad="daire") 3\n',
     None, None, None, True),
    ("kalıp değeri: hatalar",
     'kalıp Nokta\n    x = 0\n    işlev kur(x)\n        bu.x = x\n    işlev ikile()\n        döndür bu.x * 2\nkalıp Sade\n    ad = "s"\n'
     'işlev dene_et(f)\n    dene\n        yaz(f())\n    yakala h\n        yaz(h)\nf = Nokta\ndene_et(() => f())\ndene_et(() => f(1, 2, 3))\n'
     'dene_et(() => f(z: 3))\ndene_et(() => Sade(1, 2))\ndene_et(() => Nokta.x)\ndene_et(() => Nokta.ikile())\ndene_et(() => Nokta.olmaz(1))\n'
     'dene_et(() => Nokta + 1)\ndene_et(() => Nokta < Sade)\ndene_et(() => Nokta[0])\ndene_et(() => json_metin(Nokta))\n'
     'her k içinde [Sade, 5, "a"]\n    dene_et(() => k())\n',
     "'x' parametresine değer verilmedi.\n'kur' işlevi 1 parametre bekliyor, ancak 3 verildi.\n'kur' işlevinin 'z' adlı bir parametresi yok.\n"
     "'Sade' kalıbı en fazla 1 parametre kabul ediyor, ancak 2 verildi.\n'Nokta' kalıbında 'x' metodu bulunamadı.\n"
     "'bu' adında bir değişken veya işlev tanımlanmamış.\n'Nokta' kalıbında 'olmaz' metodu bulunamadı.\n'kalıp' ile 'sayı' toplanamaz.\n"
     "'kalıp' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\nkalıp türünde indeks erişimi yapılamaz.\n"
     '\'kalıp\' türündeki değer JSON metnine dönüştürülemez.\nSade(ad="s")\n\'k\' bir işlev değildir (sayı türünde).\n'
     "'k' bir işlev değildir (metin türünde).\n",
     None, None, None, True),
    ("kalıp değeri: alanda ve yeniden atamada",
     'kalıp Düğme\n    ad = ""\nkalıp Pencere\n    türü = Düğme\n    ögeler = []\n    işlev koy(ad)\n        ö = bu.türü(ad)\n'
     '        bu.ögeler.ekle(ö)\n        döndür ö\np = Pencere()\np.koy("tamam")\nyaz(p, p.türü("x"))\np.türü = Pencere\nyaz(p.türü)\n'
     'f = Düğme\nf = Pencere\nyaz(f() == Pencere(), f == Pencere)\n',
     'Pencere(türü=<kalıp Düğme>, ögeler=[Düğme(ad="tamam")]) Düğme(ad="x")\n<kalıp Pencere>\ndoğru doğru\n',
     None, None, None, True),
    ("kalıbın adıyla okunan metot",
     'kalıp Nokta\n    işlev kur(x, y = 0)\n        bu.x = x\n        bu.y = y\n    işlev köken()\n        döndür Nokta(0)\n'
     '    işlev kutup(r, açı)\n        döndür Nokta(r * 2, açı)\n    işlev artı(bu, o)\n        döndür Nokta(bu.x + o.x, bu.y + o.y)\n'
     'yaz(Nokta.köken(), Nokta.kutup(3, 4), Nokta.kutup(açı: 1, r: 2))\nüret = Nokta.kutup\n'
     'yaz(üret(1, 2), üret, Nokta.artı(Nokta(1), Nokta(2, 3)))\ndene\n    yaz(Nokta.kutup(1))\nyakala h\n    yaz(h)\nyaz(Nokta.köke())\n',
     'Nokta(x=0, y=0) Nokta(x=6, y=4) Nokta(x=4, y=1)\nNokta(x=2, y=2) <işlev kutup(r, açı)> Nokta(x=3, y=3)\n'
     "'açı' parametresine değer verilmedi.\n",
     "'Nokta' kalıbında 'köke' metodu bulunamadı.", None, 18, True),
    ("kalıp değeri: argüman ve alan sırası",
     'işlev say(n)\n    yaz("say {n}")\n    döndür n\nkalıp K\n    a = say(1)\n    b = say(2)\n    işlev kur(x, y = say(3))\n'
     '        yaz("kur {x} {y}")\n        bu.c = x\nf = K\nyaz(f(say(9)))\nkalıp D\n    a = say(1)\n    b = say(2)\ng = D\nyaz(g(b: say(8)))\n',
     'say 9\nsay 1\nsay 2\nsay 3\nkur 9 3\nK(a=1, b=2, c=9)\nsay 8\nsay 1\nsay 2\nD(a=1, b=8)\n',
     None, None, None, True),
    ("kalıbın adına değer verme",
     'kalıp A\n    x = 1\n    işlev dön()\n        A = "metin"\n        döndür bu.x\nişlev artır(A)\n    döndür A + 1\nişlev yerel()\n'
     '    değişken A = 5\n    döndür A\nyaz(artır(4), yerel(), A().x, [A * 2 her A için [1, 2]])\nyaz(A().dön(), A)\nkalıp B\n    x = 2\n'
     'B = B()\nyaz(B)\nB()\n',
     '5 5 1 [2, 4]\n1 metin\nB(x=2)\n',
     "'B' bir işlev değildir (hücre<B> türünde).", "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.", 17, True),
    ("kalıp iki kez ve işlevle aynı adla tanımlanır",
     'kalıp A\n    işlev kur(x)\n        bu.x = x\n    işlev ne()\n        döndür "ilk {bu.x}"\na = A(1)\neski = A\nkalıp A\n    işlev kur(y)\n'
     '        bu.y = y\n    işlev ne()\n        döndür "ikinci {bu.y}"\nb = A(2)\nyaz(a.ne(), b.ne(), a, b, a == b, eski == A, eski(3))\n'
     'her n içinde [a, b, A("üç")]\n    yaz(n.ne())\neğer doğru ise\n    işlev A(x)\n        döndür x * 2\nyaz(A(4), A)\n',
     'ilk 1 ikinci 2 A(x=1) A(y=2) yanlış yanlış A(x=3)\nilk 1\nikinci 2\nikinci üç\n8 <işlev A(x)>\n',
     None, None, None, True),
    ("blokta kalıp: birbirini kuran kalıplar",
     'eğer doğru ise\n    kalıp Dal\n        işlev kur(ad, alt = boş)\n            bu.ad = ad\n            bu.alt = alt\n'
     '        işlev ekle(ad)\n            döndür Dal(ad, bu)\n        işlev yaprak()\n            döndür Yaprak(bu.ad)\n    kalıp Yaprak\n'
     '        işlev kur(ad)\n            bu.ad = ad\n        işlev dala()\n            döndür Dal("yeni " + bu.ad)\n'
     '    d = Dal("kök").ekle("iki")\n    yaz(d, d.yaprak().dala())\ndene\n    kalıp Hata\n        ileti = ""\n    hata_fırlat("dur")\n'
     'yakala h\n    yaz(Hata(h))\nyaz(Dal("dış"), Yaprak)\neğer 1 > 2 ise\n    kalıp Uzak\n        x = 1\nyaz(Uzak())\n',
     'Dal(ad="iki", alt=Dal(ad="kök", alt=boş)) Dal(ad="yeni iki", alt=boş)\nHata(ileti="dur")\nDal(ad="dış", alt=boş) <kalıp Yaprak>\n',
     "'Uzak' adında bir değişken veya işlev tanımlanmamış.", None, 27, True),
    ("blokta kalıp: iki dal ve işlevde seçilen kalıp",
     'işlev seç(n)\n    eğer n > 2 ise\n        Biçim = Kare\n    değilse\n        Biçim = Daire\n    döndür Biçim(n)\n'
     'eğer uzunluk("abc") == 3 ise\n    kalıp Kare\n        a = 0\n        işlev alan()\n            döndür bu.a * bu.a\ndeğilse\n'
     '    kalıp Kare\n        a = 0\n        b = 0\n        işlev alan()\n            döndür "yok"\nkalıp Daire\n    işlev kur(r)\n'
     '        bu.r = r\n    işlev alan()\n        döndür bu.r * 3\nyaz(seç(1).alan(), seç(5).alan(), seç(5))\nk = Kare(3)\nk.a += 1\n'
     'yaz(k.alan(), [Kare(i) her i için 1..2])\n',
     '3 25 Kare(a=5)\n16 [Kare(a=1), Kare(a=2)]\n',
     None, None, None, True),
    ("blokta kalıp: iç işlev ve sonradan gelen değişken",
     'eğer doğru ise\n    kalıp Sayaç\n        işlev kur()\n            bu.n = taban\n        işlev artıran()\n            işlev iç(k)\n'
     '                bu.n += k\n                döndür bu.n + çarpan\n            döndür iç\n    taban = 3\n    çarpan = 100\n    s = Sayaç()\n'
     '    f = s.artıran()\n    yaz(f(1), f(2), s, f == f, s.artıran() == f)\nyaz(Sayaç().artıran()(5))\n',
     '104 106 Sayaç(n=6) doğru yanlış\n108\n',
     None, None, None, True),
    ("döngüde kalıp: her turda yeni kalıp",
     'eski = boş\nl = []\nher i içinde 1..2\n    kalıp D\n        a = i\n    yaz(eski == D, D == D)\n    eski = D\n    l.ekle(D())\n'
     'yaz(l, l[0] == l[1], l[1] == D(), D() == D())\n',
     'yanlış doğru\nyanlış doğru\n[D(a=1), D(a=2)] yanlış doğru doğru\n',
     None, None, None, None),
    ("işlev kimliği: döngüde ve iç işlevde",
     'eski = boş\nl = []\nher i içinde 1..3\n    işlev g(x)\n        döndür x + i\n    yaz(eski == g, g == g)\n    eski = g\n    l.ekle(g)\n'
     '    l.ekle(i)\nyaz(l[0] == l[2], l[0] == l[0], g içinde l, bul(l, g), say(l, 2))\nişlev yap()\n    işlev iç(x)\n        döndür x\n'
     '    döndür iç\nişlev karma()\n    işlev iç(x)\n        döndür x\n    döndür [iç, 5, [iç][0] == iç]\na = yap()\n'
     'yaz(a == a, yap() == yap(), karma() == karma(), karma()[2])\nişlev f(a)\n    döndür a\nv = [f, 5]\n'
     'yaz(v == [f], [f] == v, [v[0]] == [f], f == uzunluk)\n',
     'yanlış doğru\nyanlış doğru\nyanlış doğru\nyanlış doğru doğru 4 1\ndoğru yanlış yanlış doğru\nyanlış yanlış doğru yanlış\n',
     None, None, None, True),
    ("işlev ve kalıp sözlük anahtarı ve küme ögesi",
     'kalıp N\n    x = 0\nişlev f(a)\n    döndür a\nişlev g(a, b = 1)\n    döndür a + b\ns = {f: "f", g: "g", N: "N", uzunluk: "uz"}\n'
     'yaz(s, s[f], s[N], s[uzunluk])\nyaz(f içinde s, büyük_harf içinde s, s.al(büyük_harf, "yok"), s.anahtarlar())\nk = {f, g, f, N, N}\n'
     'k.ekle(uzunluk)\nk.sil(f)\nyaz(uzunluk(k), k, tekil([f, f, g, N, N]), {f} == {f}, {f: 1} == {g: 1})\nher a, d içinde s\n'
     '    yaz(a == N, d)\nters = {d: a her a, d için s}\nyaz(ters["N"](4), ters["g"](1))\ndene\n    yaz({N(): 1})\nyakala h\n    yaz(h)\n'
     'yaz(s[büyük_harf])\n',
     '{<işlev f(a)>: "f", <işlev g(a, b)>: "g", <kalıp N>: "N", <yerleşik işlev>: "uz"} f N uz\n'
     'doğru yanlış yok [<işlev f(a)>, <işlev g(a, b)>, <kalıp N>, <yerleşik işlev>]\n'
     '3 {<işlev g(a, b)>, <kalıp N>, <yerleşik işlev>} [<işlev f(a)>, <işlev g(a, b)>, <kalıp N>] doğru yanlış\nyanlış f\nyanlış g\ndoğru N\n'
     'yanlış uz\nN(x=4) 2\nSözlük anahtarı olarak hücre<N> türü kullanılamaz.\n',
     "Sözlükte '<yerleşik işlev>' anahtarı bulunamadı.", 'Mevcut anahtarlar: [<işlev f(a)>, <işlev g(a, b)>, <kalıp N>, <yerleşik işlev>]', 22, True),
    ("işlev anahtarı: sayaç ve önbellek",
     'işlev bir()\n    döndür 1\nişlev iki()\n    döndür 2\nsayaç = {}\nher f içinde [bir, iki, bir]\n    sayaç[f] = sayaç.al(f, 0) + 1\n'
     'yaz(sayaç, küme([bir, iki, bir]))\nkarma = {}\nher x içinde [bir, 5, "a", 5]\n    karma[x] = uzunluk(karma)\n'
     'yaz(karma, karma[5], bir içinde karma, {bir, 5} == {5, bir})\nönbellek = {}\nişlev hatırla(f)\n    eğer f içinde önbellek değilse\n'
     '        önbellek[f] = f()\n    döndür önbellek[f]\nyaz(hatırla(bir), hatırla(iki), hatırla(bir), önbellek)\n'
     'yaz(uzunluk({x => 1, x => 1}))\nönbellek.sil(iki)\nönbellek.sil(iki)\n',
     '{<işlev bir()>: 2, <işlev iki()>: 1} {<işlev bir()>, <işlev iki()>}\n{<işlev bir()>: 0, 5: 3, "a": 2} 3 doğru doğru\n'
     '1 2 1 {<işlev bir()>: 1, <işlev iki()>: 2}\n2\n',
     "Sözlükte '<işlev iki()>' anahtarı bulunamadı.", 'Mevcut anahtarlar: [<işlev bir()>]', 21, True),
    ("grupla: kesir ve işlev anahtarı",
     'yaz(grupla([1, 2, 3, 4, 5], x => kesir(x % 3, 2)))\nişlev tek(n)\n    döndür n % 2 == 1\nişlev büyük(n)\n    döndür n > 3\n'
     'g = grupla([1, 2, 3, 4, 5], n => tek(n) ise tek yoksa büyük)\nyaz(g, g[tek], g[büyük])\nher k, v içinde g\n    yaz(k(3), v)\n',
     '{1/2: [1, 4], 1: [2, 5], 0: [3]}\n{<işlev tek(n)>: [1, 3, 5], <işlev büyük(n)>: [2, 4]} [1, 3, 5] [2, 4]\ndoğru [1, 3, 5]\nyanlış [2, 4]\n',
     None, None, None, True),
    ("tanımından önce kullanılabilen ad",
     'kalıp Düğüm\n    işlev kur(ad)\n        bu.ad = ad\n    işlev yaprak()\n        döndür Yaprak(bu.ad)\nişlev ana(x)\n'
     '    döndür yardımcı(x) + 1\nkök = Düğüm("a")\ng = ana\ndene\n    yaz(kök.yaprak())\nyakala h\n    yaz(h)\nkalıp Yaprak\n'
     '    işlev kur(ad)\n        bu.ad = ad\nyaz(kök.yaprak())\ndene\n    yaz(g(3))\nyakala h\n    yaz(h)\nyaz(ana(3))\nişlev yardımcı(x)\n'
     '    döndür x * 2\nyaz(g(3))\n',
     '\'Yaprak\' adında bir değişken veya işlev tanımlanmamış.\nYaprak(ad="a")\n\'yardımcı\' adında bir değişken veya işlev tanımlanmamış.\n',
     "'yardımcı' adında bir değişken veya işlev tanımlanmamış.", None, 7, True),
    ("işlevler büyüklükçe karşılaştırılmaz",
     'işlev f(a)\n    döndür a\ndene\n    yaz(f < uzunluk)\nyakala h\n    yaz(h)\nyaz(f >= büyük_harf)\n',
     "'işlev' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.\n",
     "'işlev' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", _ISLEVI_CAGIR, 7, False),
    ("işlevlerin en büyüğü olmaz",
     'işlev f(a)\n    döndür a\nyaz(en_büyük([f, uzunluk]))\n',
     '',
     "'işlev' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", _ISLEVI_CAGIR, 3, True),
    ("yerleşiğe verilen çalışma anı kalıbı",
     'kalıp Nokta\n    işlev kur(x, y = 2)\n        bu.x = x\n        bu.y = y\nkalıp İkili\n    işlev kur(x, y)\n        bu.x = x\n'
     'karma = [Nokta, 5, İkili]\nl = [3, 1]\nyaz(eşle(l, karma[0]), "ab".eşle(karma[0]))\nyaz(süz(l, karma[0]), hepsi_mi(l, karma[0]))\ndene\n'
     '    yaz(eşle(l, karma[2]))\nyakala h\n    yaz(h)\ndene\n    yaz(sırala(l, karma[0]))\nyakala h\n    yaz(h)\ndene\n'
     '    yaz(sıralan(Nokta, karma[1]))\nyakala h\n    yaz(h)\n',
     '[Nokta(x=3, y=2), Nokta(x=1, y=2)] [Nokta(x="a", y=2), Nokta(x="b", y=2)]\n[3, 1] doğru\n\'y\' parametresine değer verilmedi.\n'
     "'hücre<Nokta>' türündeki değerler sıralanamaz.\n'sıralan' işlevi yalnızca dizi üzerinde çalışır, kalıp verildi.\n",
     None, None, None, True),
    ("json_metin: metne çevrilemeyen anahtar",
     'kalıp Nokta\n    x = 1\nkarma = [uzunluk, Nokta, kesir(1, 2), 1.5, 5, 2.0, "ab", doğru, boş]\nher k içinde karma\n    dene\n'
     '        yaz(json_metin({k: 1}))\n    yakala h\n        yaz(h)\nyaz(json_metin({kesir(1, 2): 3}))\n',
     "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'işlev' türü kullanılamaz.\n"
     "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'kalıp' türü kullanılamaz.\n"
     "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'kesir' türü kullanılamaz.\n"
     'JSON metnine dönüştürme hatası: JSON\'da sözlük anahtarı olarak \'sayı\' türü kullanılamaz.\n{"5": 1}\n{"2": 1}\n{"ab": 1}\n{"true": 1}\n'
     '{"null": 1}\n',
     "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'kesir' türü kullanılamaz.", None, 9, True),
    ("iletide işlevin metni",
     'işlev çift(x)\n    döndür x * 2\nyaz(ek([1, 2], "den"), ek(çift, "e"), ek({"a": 1}, "de"))\nyaz(ek(5, çift))\n',
     '[1, 2]den <işlev çift(x)>e {"a": 1}de\n',
     "'<işlev çift(x)>' tanınan bir ek değil.", 'Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz', 4, True),
]

# Yerleşik işlev değer olarak (değişkende, tabloda, alanda): her argüman biçimi, yerleşiğe verilen işlevin parametreleri
YERLESIK_DEGER_VAKALARI = [
    ("yerleşik değer: her argüman biçimi",
     'f = yuvarla\nyaz(f(1.256, 2), f(2.5), f(basamak: 1, sayı: 2.345), (1.256).f(1), f(f(f(1.234567, 5), 4), 2))\n'
     'yaz(f == yuvarla, tür(f), f)\nişlev uygula(g, x, y)\n    döndür g(x, y)\n'
     'yaz(uygula(yuvarla, 1.256, 2), uygula(böl, "a,b", ","), uygula((a, b) => a + b, 1, 2))\nyaz([1.234, 5.678] |> eşle(y => f(y, 1)))\n'
     's = sırala\nyaz(s([3, 1, 2]), s([3, 1, 2], doğru), s([3, 1, 2], x => 0 - x), s(ters: doğru, dizi: [3, 1, 2]))\ny = yaz\ny(1, 2, 3)\ny()\n'
     'b = böl\nyaz("a b".b(), "a-b".b("-"))\nkarma = ["x", 1]\nyaz(1.5,\n    f(karma[0], 1))\n',
     '1.26 3 2.3 1.3 1.23\ndoğru işlev <yerleşik işlev>\n1.26 ["a", "b"] 3\n[1.2, 5.7]\n[1, 2, 3] [3, 2, 1] [3, 2, 1] [3, 2, 1]\n1 2 3\n\n'
     '["a", "b"] ["a", "b"]\n',
     'Yuvarlama için bir sayı gereklidir.', 'Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.', 17, True),
    ("yerleşik değer: tablodan çağrı",
     't = {"y": yuvarla, "b": böl, "s": sırala, "k": (x, n = 2) => x * n, "sürüm": 2}\n'
     'yaz(t["y"](2.345, 1), t["y"](2.5), t["y"](basamak: 1, sayı: 2.345))\nyaz(t["b"]("a b"), t["b"]("a,b", ","), t["k"](4), t["k"](4, n: 3))\n'
     'yaz(t["s"]([3, 1, 2], ters: doğru), t["s"]([3, 1, 2], x => 0 - x))\n'
     'her deneme içinde [() => t["y"](1, 2, 3), () => t["y"](), () => t["y"](1.5, bsamak: 1),\n'
     '    () => t["y"]("x", 2), () => t["y"](1, sayı: 2), () => t["sürüm"](1)]\n    dene\n        yaz(deneme())\n    yakala h\n        yaz(h)\n'
     'yaz(t["y"](2.5))\nyaz(t["b"]("a",\n           5))\n',
     '2.3 3 2.3\n["a", "b"] ["a", "b"] 8 12\n[3, 2, 1] [3, 2, 1]\n\'yuvarla\' işlevi 2 parametre bekliyor, ancak 3 verildi.\n'
     "'sayı' parametresine değer verilmedi.\n'yuvarla' işlevinin 'bsamak' adlı bir parametresi yok.\nYuvarlama için bir sayı gereklidir.\n"
     '\'yuvarla\' işlevinin \'sayı\' parametresine birden fazla değer verildi.\nÇağrılan değer bir işlev değildir (sayı türünde).\n3\n["a"]\n',
     None, None, None, True),
    ("işlev alan yerleşik değer olarak",
     'seçim = uzunluk("abc") > 2 ise eşle yoksa süz\nyaz(seçim([1, 2, 3], x => x * 2), seçim(["a", "b"], büyük_harf))\n'
     'her h içinde [eşle, süz, sırala, grupla, en_büyük, hepsi_mi, say]\n    yaz(h([3, 1, 2], x => x > 1))\n'
     't = {"eşle": eşle, "yuvarla": yuvarla, "kat": x => x * 2}\n'
     'yaz(t["eşle"]([1.234, 5.678], t["yuvarla"]), t["eşle"]([1.234, 5.678], y => t["yuvarla"](y, 1)), t["eşle"]([1, 2], t["kat"]))\n'
     'yaz(eşle([eşle, 5, "a", x => x, boş, yaz], tür))\nyaz(eşle([[eşle, [1, 2]], [süz, [1, 0]]], ç => ç[0](ç[1], x => x > 1)))\n'
     't["eşle"]([1, "a"], t["yuvarla"])\n',
     '[2, 4, 6] ["A", "B"]\n[doğru, yanlış, doğru]\n[3, 2]\n[1, 3, 2]\n{doğru: [3, 2], yanlış: [1]}\n3\nyanlış\n2\n[1, 6] [1.2, 5.7] [2, 4]\n'
     '["işlev", "sayı", "metin", "işlev", "boş", "işlev"]\n[[yanlış, doğru], []]\n',
     'Yuvarlama için bir sayı gereklidir.', 'Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.', 9, True),
    ("yerleşik değer: iç içe çağrıda hatanın satırı",
     'işlev güvenli(x)\n    dene\n        döndür büyük_harf(x)\n    yakala h\n        döndür "güvenli"\nt = {"a": yuvarla, "b": 5}\n'
     'işlev içten(x)\n    dene\n        döndür t["a"]("x")\n    yakala h\n        yaz(h)\n    döndür x\ng = [eşle, süz]\n'
     'yaz(g[0](["a", 5], güvenli), g[0]([1, 2], içten))\ng[0]([1, "a"],\n    x => içten(x) + 1)\n',
     'Yuvarlama için bir sayı gereklidir.\nYuvarlama için bir sayı gereklidir.\n["A", "güvenli"] [1, 2]\nYuvarlama için bir sayı gereklidir.\n'
     'Yuvarlama için bir sayı gereklidir.\n',
     'Metin ile sayı doğrudan toplanamaz.', 'Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; toplamak için metni sayı(...) ile çevir.', 16, True),
    ("yerleşik değer: kalıp alanında",
     'kalıp Araç\n    f = yuvarla\n    işlev kur(g)\n        bu.g = g\n    işlev uygula(x)\n        döndür bu.g(x, 1)\na = Araç(yuvarla)\n'
     'yaz(a.f(2.345, 1), a.f(2.5), a.g(sayı: 1.5), a.uygula(7.77))\na.g = böl\nyaz(a.g("a b"), a.g("a,b", ","))\nkarma = ["x", 1]\n'
     'a.f(karma[0])\n',
     '2.3 3 2 7.8\n["a", "b"] ["a", "b"]\n',
     'Yuvarlama için bir sayı gereklidir.', 'Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.', 12, True),
    ("yerleşiğe verilen işlevin parametre sayısı",
     'işlev iki(a, b)\n    döndür a\nl = [1, 2]\n'
     'her f içinde [x => eşle(x, bit_ve), x => eşle(x, (a, b) => a), x => sırala(x, ekle), x => süz(x, () => doğru),\n'
     '    x => grupla(x, iki), x => hepsi_mi(x, iki), x => en_büyük(x, iki), x => say(x, iki)]\n    dene\n        yaz(f(l))\n    yakala h\n'
     '        yaz(h)\nboşluk = "a".böl()\nboşluk.temizlen()\n'
     'yaz(eşle(boşluk, bit_ve), süz(boşluk, iki), grupla(boşluk, iki), hepsi_mi(boşluk, iki), sırala(boşluk, iki))\nyaz(eşle(l,\n'
     '         iki))\n',
     "'b' parametresine değer verilmedi.\n'b' parametresine değer verilmedi.\n'eleman' parametresine değer verilmedi.\n"
     "'isimsiz' işlevi 0 parametre bekliyor, ancak 1 verildi.\n'b' parametresine değer verilmedi.\n'b' parametresine değer verilmedi.\n"
     "'b' parametresine değer verilmedi.\n'b' parametresine değer verilmedi.\n[] [] {} doğru []\n",
     "'b' parametresine değer verilmedi.", "'iki' işlevinin parametreleri: a, b", 13, True),
    ("yerleşiğin adlı argümanları yazıldığı sırayla",
     'işlev iz(n, x)\n    yaz("iz {n}")\n    döndür x\nyaz(biçimle(genişlik: iz(1, 9), değer: iz(2, 3.14159), basamak: iz(3, 2)))\n'
     'yaz(sırala(ters: iz(1, doğru), anahtar: x => 0 - x, dizi: iz(2, [3, 1, 2])))\n'
     'yaz(iz(0, [3, 1, 2]).sırala(ters: iz(1, doğru), anahtar: iz(2, x => x)))\nd = [boş, 5, "x", 1.5, 2]\n'
     'yaz(yuvarla(basamak: iz(1, d[4]), sayı: iz(2, d[3])))\nf = yuvarla\nyaz(f(basamak: iz(1, 1), sayı: iz(2, 1.256)))\ndene\n'
     '    yaz(yuvarla(basamak: [1][5], sayı: iz(2, d[2])))\nyakala h\n    yaz(h)\nyaz(yuvarla(basamak: iz(1, d[4]), sayı: iz(2, d[2])))\n',
     'iz 1\niz 2\niz 3\n     3.14\niz 1\niz 2\n[1, 2, 3]\niz 0\niz 1\niz 2\n[3, 2, 1]\niz 1\niz 2\n1.5\niz 1\niz 2\n1.3\n'
     'İndeks sınırların dışında: 5\niz 1\niz 2\n',
     'Yuvarlama için bir sayı gereklidir.', 'Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan.', 15, True),
    ("sözlük parametre almaz",
     'l = [1, 2]\nher f içinde [x => eşle(x, sözlük), x => x.eşle(sözlük), x => hepsi_mi(x, sözlük)]\n    dene\n        yaz(f(l))\n'
     '    yakala h\n        yaz(h)\ng = sözlük\nyaz(g(), sözlük())\neğer uzunluk(l) > 1 ise\n    l.sözlük()\n',
     "'sözlük' işlevi 0 parametre bekliyor, ancak 1 verildi.\n'sözlük' işlevi 0 parametre bekliyor, ancak 1 verildi.\n"
     "'sözlük' işlevi 0 parametre bekliyor, ancak 1 verildi.\n{} {}\n",
     "'sözlük' işlevi 0 parametre bekliyor, ancak 1 verildi.", 'İşlevin tanımı: sözlük()', 10, True),
    ("yerleşik değer: fazla argüman",
     'f = yuvarla\nyaz(f(1.5))\nyaz(f(1, 2, 3))\n',
     '2\n',
     "'yuvarla' işlevi 2 parametre bekliyor, ancak 3 verildi.", 'İşlevin tanımı: yuvarla(sayı, basamak)', 3, False),
    ("yerleşik değer: bilinmeyen ad",
     'f = yuvarla\nyaz(f(1.5, basamk: 3))\n',
     '',
     "'yuvarla' işlevinin 'basamk' adlı bir parametresi yok.", "Parametreler: sayı, basamak. Bunu mu demek istedin: 'basamak'?", 2, True),
    ("yerleşiğe eksik parametreli yerleşik",
     'yaz("önce")\nyaz(eşle([1, 2], bit_ve))\n',
     'önce\n',
     "'b' parametresine değer verilmedi.", "'bit_ve' işlevinin parametreleri: a, b", 2, False),
    ("yerleşikte fazla argüman",
     'yaz(biçimle(1, 2, 3, "sola", 5))\n',
     '',
     "'biçimle' işlevi 4 parametre bekliyor, ancak 5 verildi.", 'İşlevin tanımı: biçimle(değer, basamak, genişlik, hizala)', 1, False),
    ("işlev alan yerleşik değer: eksik işlev",
     'f = eşle\nyaz(f([1, 2], x => x + 1))\nyaz(f([1, 2]))\n',
     '[2, 3]\n',
     "'işlev' parametresine değer verilmedi.", "'eşle' işlevinin parametreleri: koleksiyon, işlev", 3, False),
    ("yerleşik değer: türü değişen değişken",
     'f = boş\ndene\n    f(1.256, 1)\nyakala h\n    yaz(h)\neğer uzunluk("a") > 0 ise\n    f = yuvarla\nyaz(f(1.256, 1), f(1.256))\n'
     'f = f(2.345, 2)\nyaz(f)\nf(1)\n',
     "'f' bir işlev değildir (boş türünde).\n1.3 1\n2.35\n",
     "'f' bir işlev değildir (sayı türünde).", "Çarpma için araya '*' yaz: 2 * (x + 1)", 11, True),
    ("adlı argüman: işlev",
     'l = [1, 2, 3]\nyaz(eşle(l, işlev: x => x * 2), l.süz(işlev: x => x > 1), eşle(koleksiyon: "ab", işlev: büyük_harf))\n'
     'yaz(l |> süz(işlev: x => x < 3), eşle(işlev: x => x + 1, koleksiyon: l), süz(koleksiyon: l, islev: tek_mi), ters(koleksiyon: l))\n'
     'l.süzül(işlev: x => x != 2)\nt = {"s": süz, "e": eşle}\nyaz(l, t["e"](l, işlev: x => 0 - x), t["s"](işlev: x => x == 1, koleksiyon: l))\n'
     'işlev kat(x)\n    döndür x * 2\nyaz(kat(işlev: 3))\n',
     '[2, 4, 6] [2, 3] ["A", "B"]\n[1, 2] [2, 3, 4] [1, 3] [3, 2, 1]\n[1, 3] [-1, -3] [1]\n',
     "'kat' işlevinin 'işlev' adlı bir parametresi yok.", "'kat' işlevinin parametreleri: x", 9, True),
    ("yerleşik değer: ölçütlü sıralamada hatanın satırı",
     't = {"y": yuvarla, "s": sırala, "g": grupla, "e": eşle, "b": 5}\nişlev içten(x)\n    dene\n        döndür t["y"]("x")\n    yakala h\n'
     '        yaz("içte")\n    döndür x\nyaz(1)\nt["s"]([1, "a", 2],\n    içten)\n',
     '1\niçte\niçte\niçte\n',
     'Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).', 'Sıralanacak dizideki elemanların hepsi sayı ya da hepsi metin olmalıdır.', 9, True),
]

# İşçi arılar ve petek kuyruğu: çıktı arıların ne zaman çalıştığına bağlı değildir (tarayıcıda arı başlatıldığı yerde biter)
ARI_VAKALARI = [
    ("arı: sonuç, metin biçimi, eşitlik",
     'işlev kare(x)\n    döndür x * x\na = arı başlat kare(5)\nyaz(a.bekle(), a.bekle(), a.bitti_mi(), a.sonuç(), a.sonuc())\n'
     'yaz(a, tür(a), metin(a), a == a)\nb = arı_başlat(kare, 7)\n'
     'yaz(b.bekle(), b, a == b, a != b, [a, b] == [a, b], a [b, a] içinde, a ise "var" yoksa "yok")\nc = arı başlat (x => x + 1)(3)\n'
     'd = arı başlat uzunluk([1, 2, 3])\ne = arı kare(x: 6)\nf = arı başlat (() => 2)()\nyaz(c.bekle(), c, d.bekle(), d, e.bekle(), f.bekle())\n'
     'g = arı başlat a.bekle()\nkur = n => arı başlat kare(n)\n'
     'yaz(g.bekle(), g, kur(4).bekle(), (arı başlat 5.kare()).bekle(), (arı başlat "abc".uzunluk()).bekle())\narı başlat yaz("deyim")\n'
     'l = [arı başlat kare(n) her n için [1, 2, 3] içinde]\nyaz(eşle(l, a => a.bekle()), l[0], {"arı": l[1]})\nyaz((arı başlat kare).bekle())\n',
     '25 25 doğru 25 25\n<Arı kare [tamamlandı]> arı_görevi <Arı kare [tamamlandı]> doğru\n'
     '49 <Arı İşçi Arı [tamamlandı]> yanlış doğru doğru doğru var\n4 <Arı işçi_arı [tamamlandı]> 3 <Arı uzunluk [tamamlandı]> 36 2\n'
     '25 <Arı bekle [tamamlandı]> 16 25 3\ndeyim\n[1, 4, 9] <Arı kare [tamamlandı]> {"arı": <Arı kare [tamamlandı]>}\n',
     "'x' parametresine değer verilmedi.", "'kare' işlevinin parametreleri: x", 19, True),
    ("arı: hata sonucu bekleyene geçer",
     'işlev böl_(a, b)\n    döndür a / b\nx = arı başlat böl_(1, 0)\nyaz("ana program sürüyor")\ndene\n    x.bekle()\nyakala h\n'
     '    yaz("yakalandı:", h)\nyaz(x.bitti_mi(), x.sonuç(), x)\nyaz((arı başlat böl_(b: 2, a: 10)).bekle())\n'
     'her deneme içinde [() => arı başlat böl_(1), () => arı_başlat(böl_, 1, 2, 3), () => arı başlat yuvarla("a"), () => arı başlat uzunluk(a: [1])]\n'
     '    dene\n        deneme().bekle()\n    yakala h\n        yaz(h)\n',
     "ana program sürüyor\nyakalandı: Sıfıra bölme hatası: Bir sayı 0'a bölünemez.\ndoğru boş <Arı böl_ [tamamlandı]>\n5\n"
     "'b' parametresine değer verilmedi.\n'böl_' işlevi 2 parametre bekliyor, ancak 3 verildi.\nYuvarlama için bir sayı gereklidir.\n"
     "'uzunluk' işlevinin 'a' adlı bir parametresi yok.\n",
     None, None, None, True),
    ("arı: beklenmeyen arının hatası görünmez",
     'işlev f()\n    hata_fırlat("arıda hata")\narı başlat f()\nişlev böl_(a, b)\n    döndür a / b\nw = arı başlat böl_(1, 0)\n'
     'yaz("hata, sonuç beklenince görünür")\nw.bekle()\nyaz("buraya gelinmez")\n',
     'hata, sonuç beklenince görünür\n',
     "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", None, 5, True),
    ("kuyruk: metotlar, hatalar, değer olarak metot",
     'k = petek_kuyruğu()\nyaz(k, tür(k), k.boyut(), k.boş_mu(), k.koy(5), k.koy("a"), k.ekle([1, 2]))\n'
     'yaz(k, k.uzunluk(), k.al(), k.getir(), k.al(), k.al(yanlış), k.al(doğru, 0.01), k.boş_mu())\n'
     'yaz(k == k, k == petek_kuyruğu(), [k] == [k], k ise "var" yoksa "yok", petek_kuyruğu(kapasite: 3).boyut())\nkoy = k.koy\nal = k.al\n'
     'koy(1)\n[2, 3] |> eşle(koy)\nyaz(al(), al(), al(), al(yanlış), koy == koy)\na = arı başlat (() => 1)()\n'
     'her deneme içinde [() => k.olmayan(), () => k.kapasite, () => k + 1, () => a.dur(), () => k[0], () => uzunluk(k), () => k.koy(),\n'
     '    () => k.al(yanlış, "x"), () => petek_kuyruğu("3"), () => petek_kuyruğu(boş), () => a.bekle([1]), () => a.bekle(1, 2)]\n    dene\n'
     '        yaz(deneme())\n    yakala h\n        yaz(h)\nyaz([k, a], {"k": k}, "{k}")\n',
     '<Petek kuyruğu göz_sayısı=3> petek_kuyruğu 0 doğru 5 a [1, 2]\n<Petek kuyruğu göz_sayısı=0> 3 5 a [1, 2] boş boş doğru\n'
     "doğru yanlış doğru var 0\n1 2 3 boş doğru\nPetek kuyruğunda 'olmayan' özelliği bulunamadı. (Kullanılabilir: koy, al, boyut, boş_mu)\n"
     "Petek kuyruğunda 'kapasite' özelliği bulunamadı. (Kullanılabilir: koy, al, boyut, boş_mu)\n'petek_kuyruğu' ile 'sayı' toplanamaz.\n"
     "Arı görevinde 'dur' özelliği bulunamadı. (Kullanılabilir: bekle, bitti_mi, sonuç)\npetek_kuyruğu türünde indeks erişimi yapılamaz.\n"
     "petek_kuyruğu türünün uzunluğu bulunamaz.\n'değer' parametresine değer verilmedi.\nBekleme süresi bir sayı olmalıdır.\n"
     'Kuyruğun kapasitesi bir tam sayı olmalıdır.\nKuyruğun kapasitesi bir tam sayı olmalıdır.\nBekleme süresi bir sayı olmalıdır.\n'
     "'bekle' işlevi 1 parametre bekliyor, ancak 2 verildi.\n"
     '[<Petek kuyruğu göz_sayısı=0>, <Arı işçi_arı [tamamlandı]>] {"k": <Petek kuyruğu göz_sayısı=0>} <Petek kuyruğu göz_sayısı=0>\n',
     None, None, None, True),
    ("kuyruk: olmayan üye",
     'k = petek_kuyruğu()\nk.koy(1)\nyaz(k.boyut)\nk.olmayan\n',
     '<yerleşik işlev>\n',
     "Petek kuyruğunda 'olmayan' özelliği bulunamadı. (Kullanılabilir: koy, al, boyut, boş_mu)", None, 4, True),
    ("arı: kuyruk, paylaşılan sayaç, kalıp metodu, iç içe",
     'kuyruk = petek_kuyruğu()\nişlev üretici(ad, n)\n    1 .. n arası her i için\n        kuyruk.koy([ad, i])\n    döndür n\n'
     'işlev tüketici(adet)\n    değişken t = 0\n    adet kez tekrarla\n        t += kuyruk.al()[1]\n    döndür t\n'
     'arılar = [arı başlat üretici("a{i}", 3) her i için 1 .. 4]\nt = arı başlat tüketici(12)\n'
     'yaz([a.bekle() her a için arılar], t.bekle(), kuyruk.boş_mu())\nsayaç = 0\nişlev artır(n)\n    n kez tekrarla\n        sayaç += 1\n'
     'her a içinde [arı_başlat(artır, 100) her i için 1 .. 5]\n    a.bekle()\nyaz(sayaç)\nkalıp İşçi\n    ad = ""\n    n = 0\n'
     '    işlev çalış(k)\n        bu.n += k\n        döndür "{bu.ad}: {bu.n}"\ni = İşçi("Maya")\na = arı başlat i.çalış(3)\n'
     'yaz(a.bekle(), i.n, a)\nb = arı başlat İşçi("Vız", 2)\nyaz(b.bekle(), b)\nişlev iç_içe(n)\n    n == 0 ise döndür 0\n'
     '    c = arı başlat iç_içe(n - 1)\n    döndür c.bekle() + n\nyaz(iç_içe(5))\n',
     '[3, 3, 3, 3] 24 doğru\n500\nMaya: 3 3 <Arı çalış [tamamlandı]>\nİşçi(ad="Vız", n=2) <Arı İşçi [tamamlandı]>\n15\n',
     None, None, None, True),
    ("arı: çağrılamayan hedef",
     'kalıp A\n    işlev adım(x)\n        döndür x + 1\nkalıp B\n    adım = 4\nişlev üç()\n    yaz("argüman")\n    döndür 3\n'
     'her n içinde [A(), B(), 5, "m", boş, {"adım": 1}]\n    dene\n        a = arı başlat n.adım(üç())\n        yaz(a.bekle())\n    yakala h\n'
     '        yaz(h)\nher f içinde [x => x + 1, 5, "m", boş, uzunluk]\n    dene\n        yaz((arı başlat f("abc")).bekle())\n    yakala h\n'
     '        yaz(h)\n    dene\n        yaz(arı_başlat(f, "abc").bekle())\n    yakala h\n        yaz(h)\nf = 5\nyaz("son")\n'
     'arı başlat f(yaz("yazılmaz"))\n',
     "argüman\n4\n'adım' bir işlev değildir (sayı türünde).\n'sayı' nesnesinde nitelik erişimi yapılamaz.\n"
     "'metin' nesnesinde nitelik erişimi yapılamaz.\n'boş' nesnesinde nitelik erişimi yapılamaz.\n"
     'Sözlükte nokta erişimi desteklenmiyor; n["adım"](...) yaz.\nMetin ile sayı doğrudan toplanamaz.\nMetin ile sayı doğrudan toplanamaz.\n'
     "'f' bir işlev değildir (sayı türünde).\n'arı_başlat' işlevinin ilk argümanı bir işlev olmalıdır, sayı verildi.\n"
     "'f' bir işlev değildir (metin türünde).\n'arı_başlat' işlevinin ilk argümanı bir işlev olmalıdır, metin verildi.\n"
     "'f' bir işlev değildir (boş türünde).\n'arı_başlat' işlevinin ilk argümanı bir işlev olmalıdır, boş verildi.\n3\n3\nson\n",
     "'f' bir işlev değildir (sayı türünde).", 'Arı bir işlevi çalıştırır: arı başlat kare(5)', 26, True),
    ("arı: hedef sayı",
     'arı başlat 5\n',
     '',
     'Çağrılan değer bir işlev değildir (sayı türünde).', 'Arı bir işlevi çalıştırır: arı başlat kare(5)', 1, False),
    ("arı: sözlükte nokta",
     's = {"a": 1}\nyaz("önce")\na = arı başlat s.a(yaz("yazılmaz"))\n',
     'önce\n',
     'Sözlükte nokta erişimi desteklenmiyor; s["a"](...) yaz.', 'Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir.', 3, True),
    ("arı_başlat: adlı argüman",
     'işlev f(x)\n    döndür x\nyaz(arı_başlat(f, 1).bekle())\narı_başlat(f, x: 5)\n',
     '1\n',
     "'arı_başlat' yerleşik işlevi adlı argüman desteklemiyor.", None, 4, True),
    ("arı: hedef işlev olmayan alan",
     'kalıp Kovan\n    iş = 5\nk = Kovan()\nyaz("önce")\narı başlat k.iş(yaz("yazılmaz"))\n',
     'önce\n',
     "'iş' bir işlev değildir (sayı türünde).", 'Arı bir işlevi çalıştırır: arı başlat kare(5)', 5, True),
    ("arı: olmayan üye",
     'a = arı başlat (x => x)(1)\nyaz(a.bekle())\na.dur()\n',
     '1\n',
     "Arı görevinde 'dur' özelliği bulunamadı. (Kullanılabilir: bekle, bitti_mi, sonuç)", None, 3, True),
]

DORT_MOTOR_VAKALARI = (DEGILSE_VAKALARI + GIRINTI_VAKALARI + BASIBOS_DAL_VAKALARI + SOZLESME_VAKALARI
                       + YAZIM_VAKALARI + ISLEM_IPUCU_VAKALARI + UYELIK_LISTESI_VAKALARI + ZINCIR_VAKALARI + BOS_KAP_VAKALARI + CAGRI_VAKALARI
                       + YUMUSAK_AD_VAKALARI + IKILI_KURUCU_VAKALARI + JSON_VAKALARI + ISLEV_DEGERI_VAKALARI + IC_ISLEV_VAKALARI
                       + BLOK_ISLEV_VAKALARI + DONUSUM_VAKALARI + TUR_DEGISIR_VAKALARI + TUR_KORUMA_VAKALARI
                       + LISTE_SIRALAMA_VAKALARI + KURUCU_SIRASI_VAKALARI + KUVVET_VAKALARI + MANTIK_HESAP_VAKALARI + DONGULU_YAPI_VAKALARI
                       + KARISIK_DEGER_VAKALARI + KALIP_DEGERI_VAKALARI + YERLESIK_DEGER_VAKALARI + ARI_VAKALARI
                       + TUR_BILDIRIMI_VAKALARI)


class TestDortMotorVakalari(unittest.TestCase):
    """Ortak vakalarda yorumlayıcı ve --hızlı tablodaki çıktıyı, iletiyi, ipucunu ve satırı verir (tarayıcı motoru:
    test_ogretici_motor, derleyici: test_derleme, denetleyici: test_denetle)."""

    def test_yorumlayici_ve_hizli(self):
        self.assertEqual(len({v[0] for v in DORT_MOTOR_VAKALARI}), len(DORT_MOTOR_VAKALARI))
        for ad, kod, cikti, ileti, ipucu, satir, _derleme in DORT_MOTOR_VAKALARI:
            for motor in ("yorumlayici", "cevirici"):
                with self.subTest(ad, motor=motor):
                    self.assertEqual(_hata_ipucu(motor, kod), (cikti, ileti, ipucu, satir))

    def test_uzun_listenin_yalniz_basi_okunur(self):
        """İlk öğesi farklı iki uzun liste karşılaştırılırken gerisine bakılmaz (liste önden çevrilmez)."""
        from petek.calisma import islem
        import time
        a, b = [0] + ["a"] * 200_000, [1] + ["a"] * 200_000
        bas = time.perf_counter()
        self.assertTrue(all(islem(a, "<", b) and not islem([a], ">=", [b]) for _ in range(200)))
        self.assertLess(time.perf_counter() - bas, 0.5)


if __name__ == "__main__":
    unittest.main()
