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
import sys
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

    def test_ic_ice_islevde_acik_ret(self):
        for kod in ('işlev dış():\n    b = 1\n    işlev iç(q):\n        eğer q ise:\n            yazdır(b)\n'
                    '        değilse:\n            değişken b = 2\n    iç(doğru)\ndış()\n',
                    'b = 1\nişlev f(q):\n    işlev g():\n        b = 5\n    eğer q ise:\n        değişken b = 0\n'
                    '    yazdır(b)\n    g()\nf(yanlış)\n'):
            with self.subTest(kod=kod):
                with self.assertRaises(CalismaZamaniHatasi) as bag:
                    _cevirici_calistir(kod)
                self.assertIn("--hızlı kipinde henüz desteklenmiyor", bag.exception.mesaj)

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
    ("alici_bir_kez", 'kalıp K:\n    a = 1\nişlev yap()\n    yazdır("yapıldı")\n    döndür K()\nyazdır(yap().aa)\n', "a"),
]


def _hata_ipucu(motor, kod):
    """(stdout, ileti, ipucu, satır): hata iletisinin yanında ipucu da karşılaştırılır."""
    out_f, err_f = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out_f), redirect_stderr(err_f):
            if motor == "yorumlayici":
                coz = SozcukCozumleyici(kod, dosya_adi="<test>")
                ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
                Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod, uyari_akisi=err_f).yorumla(ast)
            else:
                cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=err_f)
    except PetekHatasi as e:
        return out_f.getvalue(), e.mesaj, e.ipucu, e.satir
    return out_f.getvalue(), None, None, None


class TestCeviriciNitelikOnerisi(unittest.TestCase):
    """Kalıpta olmayan özellik/metot: 'Acaba ... mı demek istedin?' önerisi ve örnekteki adlar; yorumlayıcı ≡ --hızlı."""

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
                    self.assertNotIn("Acaba", y[2])
                else:
                    self.assertTrue(y[2].startswith(f"Acaba '{oneri}' mı demek istedin? Mevcut özellikler: ["), y[2])


# Bloğa yerel yakala değişkeni ('olmazsa h =>' gibi; 2026-12-16): (ad, kod, yorumlayıcının çıktısı, ret_mi).
# ret_mi: --hızlı ve derleyici açıkça reddeder (bloktaki kısa işlev hata değişkenine erişir ya da blokta aynı
# adla yeni bildirim var); yorumlayıcı ve çevrimdışı motor çalıştırır.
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
     'hata 1 hata 2\n', True),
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
                if ret:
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
                self.assertEqual("Acaba 'mesaj' mı demek istedin?" in (y[2] or ""), oneri_var, y[2])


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


if __name__ == "__main__":
    unittest.main()
