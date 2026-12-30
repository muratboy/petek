"""
Petek Programlama Dili - İnce C Arka Ucu Diferansiyel Testleri (test_c_arka_uc.py)

Sınanan gereksinimler:
- SistemYorumlayici (başvuru) ile C11 ikilisinin diferansiyel denkliği
- Sonda B2 ve Sonda B2 Gizli alt küme programları
- Tam sayı sınır tabloları (min/max, taşmalar, min*-1, min//-1, min%-1, /0, %)
- Gerçek sayı yazım tablosu (2.0, 0.1+0.2, 1e16, 1e-05, -0.0 vb.)
- Gerçek32 hassasiyet ve aritmetik doğrulaması
- Ad dönüştürme ve Türkçe karakterli tanımlar
- Desteklenmeyen yapıların erkenden açık hata ile reddedilmesi
- Hızlı sistem başarım doğrulaması
"""

import unittest
import os
import sys
import io
import shutil
import tempfile
import subprocess
from contextlib import redirect_stdout, redirect_stderr

# Paket adından bağımsız önyükleme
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

from petek.c_arka_uc import c_uret, c_derleyici_bul
from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
from petek.yorumlayici import SistemYorumlayici
from petek.hata import PetekHatasi

C_DERLEYICI = c_derleyici_bul()

TUZAK_BASLIKLARI = (
    "Taşma:",
    "Sıfıra",
    "Doğrulama",
    "Satır",
    "Geçersiz karakter",
    "Tam sayı tabanında",
    "Negatif üs",
    "Bölme hatası",
    "Aralık dışı",
)


def tuzak_mesaj_mi(satir):
    s = satir.strip()
    return any(s.startswith(b) for b in TUZAK_BASLIKLARI)


import re

def ansi_temizle(metin):
    """ANSI renk kaçış dizilerini temizler."""
    return re.sub(r'\x1b\[[0-9;]*[mK]', '', metin)


def calistir_referans(kod, dosya_adi="<test>", girdi_metni=None):
    """SistemYorumlayici ile kodu çalıştırır; (rc, stdout, stderr) döner. Hata iletisi 'petek' komutundaki gibi
    standart hataya düşer (uyarılar ayrı sınanır, üçüncü değerde yalnız hata iletisi bulunur)."""
    engellendi, cikti_denetim, rc_denetim, ast = sistem_kipi_calistirma_oncesi_denetle(
        kod, dosya_adi=dosya_adi, hizli=False, ast_ver=True
    )
    if engellendi:
        return rc_denetim, "", cikti_denetim

    f_out = io.StringIO()
    f_err = io.StringIO()
    old_stdin = sys.stdin
    try:
        if girdi_metni is not None:
            sys.stdin = io.StringIO(girdi_metni)
        with redirect_stdout(f_out), redirect_stderr(f_err):
            try:
                yorumlayici = SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
                yorumlayici.yorumla(ast)
                return 0, f_out.getvalue(), ""
            except PetekHatasi as ph:
                return 1, f_out.getvalue(), ph.bicimlendir() + "\n"
            except Exception as e:
                return 1, f_out.getvalue(), str(e)
    finally:
        sys.stdin = old_stdin


def calistir_c11(kod, dosya_adi="<test>", girdi_metni=None):
    """Kodu C'ye çevirip geçici dizinde derler ve çalıştırır; (rc, stdout, stderr) döner."""
    try:
        c_src = c_uret(kod, dosya_adi=dosya_adi)
    except PetekHatasi as ph:
        return 1, "", ph.bicimlendir() + "\n"

    with tempfile.TemporaryDirectory() as td:
        c_yolu = os.path.join(td, "prog.c")
        bin_yolu = os.path.join(td, "prog")
        with open(c_yolu, "w", encoding="utf-8") as f:
            f.write(c_src)
        derleyici = C_DERLEYICI or "gcc"
        cmd = [
            derleyici,
            "-std=c11",
            "-O2",
            "-ffp-contract=off",
            "-fno-fast-math",
            c_yolu,
            "-o",
            bin_yolu,
            "-lm",
        ]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        if cp.returncode != 0:
            raise RuntimeError(f"C derleme hatası:\n{cp.stderr or cp.stdout}")
        
        if girdi_metni is not None:
            rp = subprocess.run(
                [bin_yolu],
                input=girdi_metni,
                capture_output=True,
                text=True,
                timeout=20,
            )
        else:
            rp = subprocess.run(
                [bin_yolu],
                capture_output=True,
                text=True,
                timeout=20,
                stdin=subprocess.DEVNULL,
            )
        return rp.returncode, rp.stdout, rp.stderr


@unittest.skipUnless(C_DERLEYICI is not None, "Sistemde C derleyicisi (cc, gcc, clang) bulunamadı.")
class DiferansiyelTestTabani(unittest.TestCase):
    def diferansiyel_sinav(self, kod, mesaj="", girdi_metni=None, denetimde=False):
        rc_ref, out_ref, err_ref = calistir_referans(kod, girdi_metni=girdi_metni)
        if not denetimde:
            # İki taraf da aynı sözdizimi ya da denetim hatasını verince vaka hiçbir şey sınamadan geçiyordu.
            self.assertNotRegex(ansi_temizle(err_ref), r"\[Petek (Sözcük|Sözdizim|Denetim) Hatası\]",
                                f"Vaka çalışmadan denetimde durdu [{mesaj}]; bilerek öyleyse denetimde=True ver.")
        rc_c, out_c, err_c = calistir_c11(kod, girdi_metni=girdi_metni)

        if rc_ref == 0:
            self.assertEqual(rc_c, 0, f"C derlemesi başarısız bitti (rc={rc_c}) [{mesaj}]:\n{out_c}\n{err_c}")
            self.assertEqual(out_c.strip(), out_ref.strip(), f"Çıktı uyuşmuyor [{mesaj}]")
        else:
            self.assertEqual(rc_c, 1, f"C çıkış kodu 1 olmalı (rc={rc_c}) [{mesaj}]")
            # Tuzaktan önceki çıktı standart çıktıda, tuzak iletisi standart hatada birebir aynı olmalı
            self.assertEqual(ansi_temizle(out_c).strip(), ansi_temizle(out_ref).strip(),
                             f"Tuzak öncesi standart çıktı uyuşmuyor [{mesaj}]")
            c_temiz = ansi_temizle(err_c).strip()
            ref_temiz = ansi_temizle(err_ref).strip()
            self.assertEqual(c_temiz, ref_temiz, f"Tuzak çıktısı birebir uyuşmuyor [{mesaj}]:\n--- C:\n{c_temiz}\n--- Ref:\n{ref_temiz}")


class TestSondaB2Diferansiyel(DiferansiyelTestTabani):
    """Sonda B2 kabul programlarının C arka ucu diferansiyel testleri."""

    VAKALAR = [
        ("tam16_aritmetik", "# kip: sistem\ndeğişken a: tam16 = 300\ndeğişken b: tam16 = 25\nyazdır(a + b, a - b, a * b, a // b, a % b)\n"),
        ("tam32_isaretli_tabana", "# kip: sistem\ndeğişken a: tam32 = -7\ndeğişken b: tam32 = 3\nyazdır(a // b, a % b, a // -b, a % -b)\n"),
        ("tam64_bolme_ve_kalan", "# kip: sistem\ndeğişken a: tam64 = 1000000000000\ndeğişken b: tam64 = 7\nyazdır(a // b, a % b)\n"),
        ("dogal32_aritmetik", "# kip: sistem\ndeğişken a: doğal32 = 4000000000\ndeğişken b: doğal32 = 1000000000\nyazdır(a - b, a // b, a % b)\n"),
        ("dogal64_aritmetik", "# kip: sistem\ndeğişken a: doğal64 = 10000000000000000000\ndeğişken b: doğal64 = 3\nyazdır(a // b, a % b)\n"),
        ("gercek64_tabana_yuvarlama", "# kip: sistem\ndeğişken a: gerçek64 = 7.5\ndeğişken b: gerçek64 = 2.0\nyazdır(a // b, a % b)\n"),
        ("gercek64_negatif_tabana", "# kip: sistem\ndeğişken a: gerçek64 = -7.5\ndeğişken b: gerçek64 = 2.0\nyazdır(a // b, a % b)\n"),
        ("gercek64_bolu", "# kip: sistem\ndeğişken a: gerçek64 = 1.0\ndeğişken b: gerçek64 = 3.0\nyazdır(a / b)\n"),
        ("tam_bolu_tam", "# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken b: tam32 = 4\nyazdır(a / b, tür(a / b))\n"),
        ("karisik_tur_ortak_aritmetik", "# kip: sistem\ndeğişken a: tam16 = 10\ndeğişken b: tam32 = 20\nyazdır(a + b, tür(a + b))\n"),
        ("tam_ve_gercek_aritmetik", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: gerçek64 = 2.5\nyazdır(a + b, a * b, a / b)\n"),
        ("tam_us_pozitif", "# kip: sistem\ndeğişken a: tam32 = 2\nyazdır(a ** 10, a ** 0)\n"),
        ("tam_us_sifir_bir_eksi_bir", "# kip: sistem\ndeğişken z: tam32 = 0\ndeğişken o: tam32 = 1\ndeğişken e: tam32 = -1\nyazdır(z ** 5, o ** 100, e ** 10, e ** 11)\n"),
        ("sarmal_topla_cikar_carp", "# kip: sistem\ndeğişken a: tam8 = 127\nyazdır(sarmal_topla(a, 1), sarmal_çıkar(a, -2), sarmal_çarp(a, 2))\n"),
        ("doygun_topla_cikar_carp", "# kip: sistem\ndeğişken a: tam8 = 127\nyazdır(doygun_topla(a, 10), doygun_çıkar(-120, 20), doygun_çarp(a, 2))\n"),
        ("doygun_dogal8", "# kip: sistem\ndeğişken a: doğal8 = 250\nyazdır(doygun_topla(a, 10), doygun_çıkar(a, 255))\n"),
        ("kes_bol_kes_kalan", "# kip: sistem\ndeğişken a: tam32 = -7\ndeğişken b: tam32 = 3\nyazdır(kes_böl(a, b), kes_kalan(a, b))\n"),
        ("mutlak_tam_ve_gercek", "# kip: sistem\ndeğişken a: tam32 = -42\ndeğişken g: gerçek64 = -3.14\nyazdır(mutlak(a), mutlak(g))\n"),
        ("karekok_tam_ve_gercek", "# kip: sistem\nyazdır(karekök(16), karekök(2.25))\n"),
        ("en_buyuk_en_kucuk", "# kip: sistem\nyazdır(en_büyük(10, 20), en_küçük(10, 20), en_büyük(1.5, 2.5))\n"),
        ("yakin_mi_gercek", "# kip: sistem\nyazdır(yakın_mı(0.1 + 0.2, 0.3), yakın_mı(1.0, 2.0))\n"),
        ("karakter_donusum", "# kip: sistem\ndeğişken c = karakter(65)\nyazdır(c, doğal32(c))\n"),
        ("sayisal_acik_donusumler", "# kip: sistem\ndeğişken g: gerçek64 = 42.9\nyazdır(tam32(g), tam64(g), doğal32(g))\n"),
        ("karsilastirmalar_tam", "# kip: sistem\ndeğişken a: tam32 = 5\ndeğişken b: tam32 = 10\nyazdır(a < b, a <= b, a > b, a >= b, a == b, a != b)\n"),
        ("karsilastirmalar_gercek", "# kip: sistem\ndeğişken a: gerçek64 = 1.5\ndeğişken b: gerçek64 = 2.5\nyazdır(a < b, a == b, a != b)\n"),
        ("mantik_islemleri_kisa_devre", "# kip: sistem\nyazdır(doğru ve doğru, doğru ve yanlış, yanlış veya doğru, değil doğru)\n"),
        ("ise_yoksa_ifadesi", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken s = a > 5 ise \"büyük\" yoksa \"küçük\"\nyazdır(s)\n"),
        ("eger_degilse_kosul", "# kip: sistem\ndeğişken x: tam32 = 15\neğer x > 20 ise\n    yazdır(\"20den büyük\")\nyoksa eğer x > 10 ise\n    yazdır(\"10-20 arası\")\ndeğilse\n    yazdır(\"küçük\")\n"),
        ("iken_dongusu", "# kip: sistem\ndeğişken i: tam32 = 0\ndeğişken toplam: tam32 = 0\niken i < 10:\n    toplam += i\n    i += 1\nyazdır(toplam)\n"),
        ("olana_kadar_dongusu", "# kip: sistem\ndeğişken i: tam32 = 0\ni == 5 olana kadar tekrarla:\n    i += 1\nyazdır(i)\n"),
        ("kez_tekrarla_dongusu", "# kip: sistem\ndeğişken s: tam32 = 0\n5 kez tekrarla:\n    s += 2\nyazdır(s)\n"),
        ("aralik_dongusu_duz", "# kip: sistem\ndeğişken t: tam64 = 0\n1 .. 5 arası her i için:\n    t += i\nyazdır(t)\n"),
        ("islev_cagrisi_ve_donus", "# kip: sistem\nişlev topla(a: tam32, b: tam32) tam32 döndürür:\n    döndür a + b\nyazdır(topla(3, 4))\n"),
        ("islev_varsayilan_arguman", "# kip: sistem\nişlev selam(n: tam32 = 42) tam32 döndürür:\n    döndür n * 2\nyazdır(selam(), selam(5))\n"),
        ("islev_adli_arguman", "# kip: sistem\nişlev fark(a: tam32, b: tam32) tam32 döndürür:\n    döndür a - b\nyazdır(fark(b: 3, a: 10))\n"),
        ("ozyinelemeli_faktoriyel", "# kip: sistem\nişlev fak(n: tam64) tam64 döndürür:\n    eğer n <= 1 ise\n        döndür 1\n    döndür n * fak(n - 1)\nyazdır(fak(10))\n"),
        ("tur_bilgisi", "# kip: sistem\nyazdır(tür(10), tür(1.5), tür(doğru), tür(\"metin\"))\n"),
        ("metin_esitlik", "# kip: sistem\ndeğişken m1 = \"elma\"\ndeğişken m2 = \"armut\"\ndeğişken m3 = \"elma\"\nyazdır(m1 == m3, m1 != m2, m1 == m2)\n"),
        ("dogrula_basarili", "# kip: sistem\ndeğişken a: tam32 = 5\ndoğrula(a == 5, \"a beş olmalıydı\")\nyazdır(\"doğrulandı\")\n"),
        # Tuzaklı vakalar
        ("tuzak_tam8_tasma_arti", "# kip: sistem\ndeğişken a: tam8 = 127\na += 1\n"),
        ("tuzak_tam8_tasma_eksi", "# kip: sistem\ndeğişken a: tam8 = -128\na -= 1\n"),
        ("tuzak_tam8_tasma_carp", "# kip: sistem\ndeğişken a: tam8 = 64\ndeğişken b: tam8 = 2\nyazdır(a * b)\n"),
        ("tuzak_tam32_sifira_bolme", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: tam32 = 0\nyazdır(a // b)\n"),
        ("tuzak_tam32_sifira_kalan", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: tam32 = 0\nyazdır(a % b)\n"),
        ("tuzak_tam32_min_bolu_eksi_bir", "# kip: sistem\ndeğişken a: tam32 = -2147483647 - 1\ndeğişken b: tam32 = -1\nyazdır(a // b)\n"),
        ("tuzak_tam_us_negatif", "# kip: sistem\ndeğişken a: tam32 = 2\ndeğişken u: tam32 = -1\nyazdır(a ** u)\n"),
        ("tuzak_donusum_tasmasi", "# kip: sistem\ndeğişken g: gerçek64 = 1000.0\nyazdır(tam8(g))\n"),
        ("tuzak_dogrula_basarisiz", "# kip: sistem\ndeğişken a: tam32 = 1\ndoğrula(a == 2, \"hata: iki değil\")\n"),
    ]

    def test_sonda_b2_programlari(self):
        for ad, kod in self.VAKALAR:
            with self.subTest(vaka=ad):
                self.diferansiyel_sinav(kod, mesaj=ad)


class TestSondaB2GizliDiferansiyel(DiferansiyelTestTabani):
    """Sonda B2 Gizli alt küme programlarının diferansiyel testleri."""

    VAKALAR = [
        ("tam16_tasma", "# kip: sistem\ndeğişken a: tam16 = 32767\na += 1\n"),
        ("dogal16_tasma", "# kip: sistem\ndeğişken a: doğal16 = 65535\na += 1\n"),
        ("dogal32_tasma", "# kip: sistem\ndeğişken a: doğal32 = 4294967295\na += 1\n"),
        ("tam64_tasma", "# kip: sistem\ndeğişken a: tam64 = 9223372036854775807\na += 1\n"),
        ("dogal64_max_tasma", "# kip: sistem\ndeğişken d: doğal64 = 18446744073709551615\nyazdır(d)\nd += 1\n"),
        ("tam64_eksi_min_tasma", "# kip: sistem\ndeğişken a: tam64 = -9223372036854775807\na -= 1\nyazdır(a)\nyazdır(-a)\n"),
        ("dogal8_carpim_tasma", "# kip: sistem\ndeğişken b: doğal8 = 16\nyazdır(b * b)\n"),
        ("dogal8_us_tasma", "# kip: sistem\ndeğişken b: doğal8 = 2\nyazdır(b ** 7)\nyazdır(b ** 8)\n"),
        ("tam64_tabana", "# kip: sistem\ndeğişken a: tam64 = -9\nyazdır(a // 4, a % 4, a // -4, a % -4)\n"),
        ("gercek_tabana", "# kip: sistem\ndeğişken g: gerçek64 = -7.5\nyazdır(g // 2, g % 2)\n"),
        ("karisik_karsilastirma", "# kip: sistem\ndeğişken a: tam32 = 3\nyazdır(a < 3.5, a > 2.5)\n"),
        ("tam_bolme_gercek", "# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken b: tam32 = 3\nyazdır(a / b)\n"),
        ("donusum_kesme_sinir", "# kip: sistem\ndeğişken g: gerçek64 = -128.9\nyazdır(tam8(g))\ndeğişken h: gerçek64 = -0.5\nyazdır(doğal8(h))\ng = -129.5\nyazdır(tam8(g))\n"),
        ("gercek32_buyuk", "# kip: sistem\ndeğişken n: tam32 = 16777217\nyazdır(gerçek32(n))\n"),
        ("karakter_ust_sinir", "# kip: sistem\ndeğişken n: doğal32 = 1114111\nyazdır(doğal32(karakter(n)))\nn += 1\nyazdır(karakter(n))\n"),
        ("sarmal_32_64", "# kip: sistem\ndeğişken a: doğal32 = 4294967295\nyazdır(sarmal_topla(a, 1), doygun_topla(a, 1))\ndeğişken t: tam64 = 9223372036854775807\nyazdır(sarmal_topla(t, 1), doygun_çarp(t, -2))\ndeğişken z: doğal8 = 0\nyazdır(sarmal_çıkar(z, 1), doygun_çıkar(z, 1))\n"),
        ("kes_negatif_bolen", "# kip: sistem\ndeğişken a: tam32 = 7\nyazdır(kes_böl(a, -2), kes_kalan(a, -2))\n"),
        ("mutlak_gercek", "# kip: sistem\ndeğişken g: gerçek64 = -2.5\nyazdır(mutlak(g))\n"),
        ("en_buyuk_genis", "# kip: sistem\ndeğişken a: tam8 = 5\ndeğişken b: tam32 = 7\nyazdır(en_büyük(a, b), tür(en_büyük(a, b)))\n"),
        ("dongu_degiskeni_tasma", "# kip: sistem\ndeğişken n: tam8 = 100\n1 .. n arası her i için:\n    değişken k: tam8 = i * 2\n"),
        ("bicimli_tasma", "# kip: sistem\ndeğişken a: tam8 = 100\nyazdır(\"{a + a}\")\n"),
        ("tur_cesitli", "# kip: sistem\nyazdır(tür(3.5), tür(karakter(65)))\n"),
        ("tuzak_sutun", "# kip: sistem\ndeğişken a: tam8 = 127\ndeğişken b = a + 1\n"),
    ]

    def test_sonda_b2_gizli_programlari(self):
        for ad, kod in self.VAKALAR:
            with self.subTest(vaka=ad):
                self.diferansiyel_sinav(kod, mesaj=ad)


class TestSinirTablolariDiferansiyel(DiferansiyelTestTabani):
    """Her tamsayı türünde min/max, taşmalar, sınır işlemleri."""

    def test_tam8_sinirlar(self):
        kod = """# kip: sistem
        değişken mn: tam8 = -128
        değişken mx: tam8 = 127
        yazdır(mn, mx, mn % -1)
        """
        self.diferansiyel_sinav(kod, "tam8_sinirlar")

    def test_tam16_sinirlar(self):
        kod = """# kip: sistem
        değişken mn: tam16 = -32768
        değişken mx: tam16 = 32767
        yazdır(mn, mx, mn % -1)
        """
        self.diferansiyel_sinav(kod, "tam16_sinirlar")

    def test_tam32_sinirlar(self):
        kod = """# kip: sistem
        değişken mn: tam32 = -2147483647 - 1
        değişken mx: tam32 = 2147483647
        yazdır(mn, mx, mn % -1)
        """
        self.diferansiyel_sinav(kod, "tam32_sinirlar")

    def test_tam64_sinirlar(self):
        kod = """# kip: sistem
        değişken mn: tam64 = -9223372036854775807 - 1
        değişken mx: tam64 = 9223372036854775807
        yazdır(mn, mx, mn % -1)
        """
        self.diferansiyel_sinav(kod, "tam64_sinirlar")

    def test_dogal_sinirlar(self):
        kod = """# kip: sistem
        değişken d8: doğal8 = 255
        değişken d16: doğal16 = 65535
        değişken d32: doğal32 = 4294967295
        değişken d64: doğal64 = 18446744073709551615
        değişken b: bayt = 255
        değişken by: boyut = 1000000
        yazdır(d8, d16, d32, d64, b, by)
        """
        self.diferansiyel_sinav(kod, "dogal_sinirlar")

    def test_tam16_min_eksi_bir_carpim(self):
        kod = """# kip: sistem
        değişken mn: tam16 = -32768
        değişken e: tam16 = -1
        yazdır(mn * e)
        """
        self.diferansiyel_sinav(kod, "tam16_min_eksi_bir_carpim")

    def test_tam64_min_eksi_bir_bolum(self):
        kod = """# kip: sistem
        değişken mn: tam64 = -9223372036854775807 - 1
        değişken e: tam64 = -1
        yazdır(mn // e)
        """
        self.diferansiyel_sinav(kod, "tam64_min_eksi_bir_bolum")

    def test_tam_sifira_bolme_ve_kalan(self):
        kod1 = "# kip: sistem\ndeğişken x: tam64 = 100\ndeğişken s: tam64 = 0\nyazdır(x // s)\n"
        kod2 = "# kip: sistem\ndeğişken x: doğal32 = 100\ndeğişken s: doğal32 = 0\nyazdır(x % s)\n"
        self.diferansiyel_sinav(kod1, "tam64_sifira_bol")
        self.diferansiyel_sinav(kod2, "dogal32_sifira_kalan")

    def test_tam_gercek_sifira_bolme(self):
        kod = "# kip: sistem\ndeğişken g: gerçek64 = 1.0\ndeğişken z: gerçek64 = 0.0\nyazdır(g / z)\n"
        self.diferansiyel_sinav(kod, "gercek_sifira_bol")

    def test_us_ozel_durumlar(self):
        kod = """# kip: sistem
        değişken b0: tam32 = 0
        değişken b1: tam32 = 1
        değişken bm1: tam32 = -1
        yazdır(b0 ** 0, b1 ** 1000000, bm1 ** 999998, bm1 ** 999999)
        """
        self.diferansiyel_sinav(kod, "us_ozel_durumlar")


class TestGercekYazimDiferansiyel(DiferansiyelTestTabani):
    """Gerçek sayı yazdırma ve biçimlendirme tablosu (başvuruyla birebir)."""

    def test_gercek_degerler(self):
        kod = """# kip: sistem
        yazdır(2.0)
        yazdır(0.1 + 0.2)
        yazdır(10000000000000000.0)
        yazdır(0.00001)
        yazdır(123456789.125)
        yazdır(-0.0)
        değişken f: gerçek32 = 0.1
        yazdır(f)
        """
        self.diferansiyel_sinav(kod, "gercek_degerler")

    def test_gercek32_aritmetik_ve_birikim(self):
        kod = """# kip: sistem
        değişken f: gerçek32 = 0
        10 kez tekrarla:
            f += 0.1
        yazdır(f)
        değişken c: gerçek32 = f * 3
        yazdır(c)
        """
        self.diferansiyel_sinav(kod, "gercek32_birikim")

    def test_gercek64_birikim(self):
        kod = """# kip: sistem
        değişken g: gerçek64 = 0
        10 kez tekrarla:
            g += 0.1
        yazdır(g)
        """
        self.diferansiyel_sinav(kod, "gercek64_birikim")


class TestKontrolAkisiVeIslevler(DiferansiyelTestTabani):
    """Döngüler, aralık döngüsü sınırları, işlevler ve Türkçe adlar."""

    def test_aralik_dongusu_ust_sinirda(self):
        kod = """# kip: sistem
        değişken sayac: tam32 = 0
        değişken bas: doğal8 = 250
        değişken bit: doğal8 = 255
        bas .. bit arası her i için:
            sayac += 1
        yazdır(sayac)
        """
        self.diferansiyel_sinav(kod, "aralik_dongusu_ust_sinirda")

    def test_aralik_dongusu_devam_ve_kir(self):
        kod = """# kip: sistem
        değişken tek_toplam: tam64 = 0
        1 .. 10 arası her i için:
            eğer i % 2 == 0 ise
                devam
            eğer i > 7 ise
                kır
            tek_toplam += i
        yazdır(tek_toplam)
        """
        self.diferansiyel_sinav(kod, "aralik_dongusu_devam_ve_kir")

    def test_turkce_ad_ve_fonksiyonlar(self):
        kod = """# kip: sistem
        değişken şeker_sayısı: tam32 = 40
        değişken arı_öbeği: tam32 = 2
        
        işlev bal_üret(şeker: tam32, kovan: tam32) tam32 döndürür:
            döndür şeker * kovan
        
        yazdır(bal_üret(şeker_sayısı, arı_öbeği))
        """
        self.diferansiyel_sinav(kod, "turkce_ad_ve_fonksiyonlar")

    def test_islev_ileri_bildirim(self):
        kod = """# kip: sistem
        işlev birinci(x: tam32) tam32 döndürür:
            döndür ikinci(x) + 1
        
        işlev ikinci(y: tam32) tam32 döndürür:
            döndür y * 2
        
        yazdır(birinci(5))
        """
        self.diferansiyel_sinav(kod, "islev_ileri_bildirim")

    def test_cok_dalli_kosul_ifadesi(self):
        # Bulgu: C arka ucu "ise ... yoksa" ifadesinin yalnızca ilk dalını çeviriyordu (sessizce yanlış sonuç).
        for x in (12, 9, 7, 3):
            kod = "\n".join([
                "# kip: sistem",
                f"değişken x: tam32 = {x}",
                'yazdır(x > 10 ise "büyük" yoksa x > 8 ise "iri" yoksa x > 5 ise "orta" yoksa "küçük")',
                "yazdır(x > 10 ise 1 yoksa x > 5 ise 2.5 yoksa 3)",
            ]) + "\n"
            self.diferansiyel_sinav(kod, f"cok_dalli_kosul_{x}")

    def test_surekli_tekrarla_ve_kir(self):
        kod = """# kip: sistem
        değişken n: tam32 = 0
        sürekli tekrarla:
            n += 1
            eğer n >= 5 ise
                kır
        yazdır(n)
        """
        self.diferansiyel_sinav(kod, "surekli_tekrarla")


class TestDesteklenmeyenler(unittest.TestCase):
    """C arka ucunda bu aşamada desteklenmeyen yapıların açık hata testleri."""

    def assert_desteklenmiyor(self, kod, beklenen_parca="C arka ucunda henüz desteklenmiyor"):
        with self.assertRaises(PetekHatasi) as cm:
            c_uret(kod, dosya_adi="<test>")
        self.assertIn(beklenen_parca, str(cm.exception))

    def test_egitim_kipi_reddedilir(self):
        kod = "x = 10\nyazdır(x)\n"
        with self.assertRaises(PetekHatasi) as cm:
            c_uret(kod, dosya_adi="<test>")
        self.assertIn("yalnızca '# kip: sistem'", str(cm.exception))

    def test_sec_desteklenmez(self):
        self.assert_desteklenmiyor("# kip: sistem\ndeğişken x = 1\nseç x:\n    durum 1: yazdır(1)\n", beklenen_parca="seç")

    def test_ari_desteklenmez(self):
        self.assert_desteklenmiyor("# kip: sistem\nişlev f()\n    döndür\narı f()\n", beklenen_parca="arı")

    def test_olmayan_modul_reddedilir(self):
        self.assert_desteklenmiyor("# kip: sistem\nkullan matematik olarak mat\n", beklenen_parca="bulunamadı")

    def test_01_tam8_ve_dogal8_kaba_kuvvet_saglama_toplami(self):
        """tam8 ve doğal8'de bütün a, b çiftleri ve kaydırma kombinasyonları tek sistem programında sınanır."""
        kod = """# kip: sistem
değişken toplam: tam64 = 0

değişken d_min: doğal8 = 0
değişken d_max: doğal8 = 255
d_min .. d_max arası her a için:
    d_min .. d_max arası her b için:
        toplam = sarmal_topla(toplam, tam64(bit_ve(a, b)))
        toplam = sarmal_topla(toplam, tam64(bit_veya(a, b)))
        toplam = sarmal_topla(toplam, tam64(bit_özel_veya(a, b)))
    toplam = sarmal_topla(toplam, tam64(bit_değil(a)))
    değişken n_min: doğal8 = 0
    değişken n_max: doğal8 = 7
    n_min .. n_max arası her n için:
        toplam = sarmal_topla(toplam, tam64(sola_kaydır(a, n)))
        toplam = sarmal_topla(toplam, tam64(sağa_kaydır(a, n)))

değişken t_min: tam8 = -128
değişken t_max: tam8 = 127
t_min .. t_max arası her a için:
    t_min .. t_max arası her b için:
        toplam = sarmal_topla(toplam, tam64(bit_ve(a, b)))
        toplam = sarmal_topla(toplam, tam64(bit_veya(a, b)))
        toplam = sarmal_topla(toplam, tam64(bit_özel_veya(a, b)))
    toplam = sarmal_topla(toplam, tam64(bit_değil(a)))
    değişken tn_min: tam8 = 0
    değişken tn_max: tam8 = 7
    tn_min .. tn_max arası her n için:
        toplam = sarmal_topla(toplam, tam64(sola_kaydır(a, n)))
        toplam = sarmal_topla(toplam, tam64(sağa_kaydır(a, n)))

yazdır(toplam)
"""
        rc_c, out_c, err_c = calistir_c11(kod)
        rc_r, out_r, err_r = calistir_referans(kod)
        self.assertEqual(rc_c, 0, f"C11 hatası: {err_c}")
        self.assertEqual(rc_r, 0, f"Referans hatası: {err_r}")
        self.assertEqual(out_c.strip(), out_r.strip())

    def test_02_genis_turler_16_32_64_bit_ornekleri(self):
        """16, 32 ve 64-bit türlerde sınır değerler ve UFCS diferansiyel doğrulaması."""
        kod = """# kip: sistem
# 16-bit
değişken t16_a: tam16 = -32768
değişken t16_b: tam16 = 32767
yazdır(bit_ve(t16_a, t16_b), bit_veya(t16_a, t16_b), bit_özel_veya(t16_a, t16_b), bit_değil(t16_a))
yazdır(sola_kaydır(tam16(1), 14), sağa_kaydır(t16_a, 15))

değişken d16: doğal16 = 65535
yazdır(d16.bit_değil(), d16.sağa_kaydır(8), d16.sola_kaydır(4))

# 32-bit
değişken t32: tam32 = -2147483648
yazdır(t32.sağa_kaydır(31), t32.sola_kaydır(1), bit_değil(t32))
değişken d32: doğal32 = 4294967295
yazdır(d32.bit_değil(), d32.sağa_kaydır(16), d32.bit_ve(65535))

# 64-bit
değişken t64: tam64 = -9223372036854775808
yazdır(t64.sağa_kaydır(63), t64.sola_kaydır(1), bit_değil(t64))
değişken d64: doğal64 = 18446744073709551615
yazdır(d64.bit_değil(), d64.sağa_kaydır(32), d64.bit_ve(4294967295))
"""
        rc_c, out_c, err_c = calistir_c11(kod)
        rc_r, out_r, err_r = calistir_referans(kod)
        self.assertEqual(rc_c, 0, f"C11 hatası: {err_c}")
        self.assertEqual(rc_r, 0, f"Referans hatası: {err_r}")
        self.assertEqual(out_c.strip(), out_r.strip())

    def test_03_tuzak_vakalar_aralik_disi_kaydirma(self):
        """0..N-1 dışındaki kaydırmalarda C ikilisi ve SistemYorumlayici özdeş tuzak vermelidir."""
        vakalar = [
            # tam8: n = 8 (üst sınır aşımı)
            ("""# kip: sistem
değişken a: tam8 = 10
değişken n: tam8 = 8
değişken r = sola_kaydır(a, n)
""", "Satır 4"),
            # doğal8: n = -1 (alt sınır aşımı)
            ("""# kip: sistem
değişken a: doğal8 = 10
değişken n: tam8 = -1
değişken r = sağa_kaydır(a, n)
""", "Satır 4"),
            # tam32: n = 32
            ("""# kip: sistem
değişken a: tam32 = 100
değişken n: tam32 = 32
değişken r = sola_kaydır(a, n)
""", "Satır 4"),
            # doğal64: n = 64
            ("""# kip: sistem
değişken a: doğal64 = 1000
değişken n: tam64 = 64
değişken r = a.sağa_kaydır(n)
""", "Satır 4"),
        ]

        for kod, beklenen_satir in vakalar:
            rc_c, out_c, err_c = calistir_c11(kod)
            rc_r, out_r, err_r = calistir_referans(kod)
            self.assertNotEqual(rc_c, 0, f"C11 sıfır dışında dönmeliydi: {out_c}")
            self.assertNotEqual(rc_r, 0, f"Referans sıfır dışında dönmeliydi: {out_r}")

            c_hata = err_c or out_c
            r_hata = err_r or out_r
            self.assertIn("Geçersiz kaydırma miktarı", c_hata)
            self.assertIn("Geçersiz kaydırma miktarı", r_hata)
            self.assertIn(beklenen_satir, c_hata)


class TestBelkiDiferansiyel(DiferansiyelTestTabani):
    """belki T (sayı türleri, mantık, karakter, metin) diferansiyel testleri."""

    def test_belki_bos_ve_deger_yazdirma(self):
        kod = """# kip: sistem
        değişken b1: belki tam32 = boş
        değişken b2: belki tam32 = 42
        değişken b3: belki metin = boş
        değişken b4: belki metin = "merhaba"
        değişken b5: belki mantık = boş
        değişken b6: belki mantık = doğru
        değişken b7: belki karakter = boş
        değişken b8: belki karakter = karakter("A")
        yazdır(b1, b2, b3, b4, b5, b6, b7, b8)
        """
        self.diferansiyel_sinav(kod, "belki_bos_ve_deger_yazdirma")

    def test_belki_ortuk_donusum(self):
        kod = """# kip: sistem
        işlev test_tam(b: belki tam64)
            yazdır(b)
        işlev test_metin(b: belki metin)
            yazdır(b)
        test_tam(100)
        test_tam(boş)
        test_metin("deneme")
        test_metin(boş)
        """
        self.diferansiyel_sinav(kod, "belki_ortuk_donusum")

    def test_belki_bossa_isleci(self):
        kod = """# kip: sistem
        değişken b1: belki tam32 = boş
        değişken b2: belki tam32 = 50
        yazdır(b1 boşsa 10, b2 boşsa 10)

        değişken m1: belki metin = boş
        değişken m2: belki metin = "var"
        yazdır(m1 boşsa "varsayılan", m2 boşsa "varsayılan")

        değişken g1: belki gerçek64 = boş
        değişken g2: belki gerçek64 = 3.14
        yazdır(g1 boşsa 1.5, g2 boşsa 1.5)
        """
        self.diferansiyel_sinav(kod, "belki_bossa_isleci")

    def test_belki_esitlik_ve_esitsizlik(self):
        kod = """# kip: sistem
        değişken b1: belki tam32 = boş
        değişken b2: belki tam32 = 5
        yazdır(b1 == boş, b1 != boş, b2 == boş, b2 != boş)
        yazdır(boş == b1, boş != b1, boş == b2, boş != b2)
        """
        self.diferansiyel_sinav(kod, "belki_esitlik_ve_esitsizlik")

    def test_belki_donduren_islevler(self):
        kod = """# kip: sistem
        işlev bol(a: tam32, b: tam32) belki tam32 döndürür:
            eğer b == 0 ise
                döndür boş
            döndür a // b

        işlev ara(k: metin) belki metin döndürür:
            eğer k == "anahtar" ise
                döndür "değer"
            döndür

        yazdır(bol(10, 2), bol(10, 0))
        yazdır(ara("anahtar"), ara("yok"))
        """
        self.diferansiyel_sinav(kod, "belki_donduren_islevler")

    def test_belki_dizi_ve_degeri_dizi_olan_sozluk(self):
        """'belki T dizisi' öğeleri belki olan dizi sanılıyor, değeri dizi olan sözlük de derlenmiyordu."""
        from petek.tests.test_asm_arka_uc import BELKI_DIZI_KODU
        self.diferansiyel_sinav(BELKI_DIZI_KODU, "belki_dizi")

    def test_ogeleri_belki_olan_kaplar_reddedilir(self):
        from petek.tests.test_asm_arka_uc import OGESI_BELKI_KODLARI
        for kod, konu in OGESI_BELKI_KODLARI:
            with self.subTest(kod=kod), self.assertRaisesRegex(PetekHatasi, f"C arka ucunda henüz desteklenmiyor: {konu}"):
                c_uret("# kip: sistem\n" + kod)


class TestMetinDiferansiyel(DiferansiyelTestTabani):
    """Metin arena işlemleri, UTF-8, operatörler ve yerleşikler."""

    def test_metin_birlestirme_ve_bicimli(self):
        kod = """# kip: sistem
        değişken ad = "Petek"
        değişken surum: tam32 = 2
        değişken mesaj = "Merhaba " + ad + " " + metin(surum) + "!"
        değişken f_metin = "{ad} v{surum} hazır."
        yazdır(mesaj)
        yazdır(f_metin)
        """
        self.diferansiyel_sinav(kod, "metin_birlestirme_ve_bicimli")

    def test_metin_karsilastirmalari(self):
        kod = """# kip: sistem
        değişken a = "elma"
        değişken b = "armut"
        değişken c = "elma"
        yazdır(a < b, a <= b, a > b, a >= b, a == c, a != b)
        yazdır("z" > "a", "a" <= "a", "abc" < "abcd")
        """
        self.diferansiyel_sinav(kod, "metin_karsilastirmalari")

    def test_metin_icinde_isleci(self):
        kod = """# kip: sistem
        değişken m = "merhaba dünya"
        yazdır("dünya" içinde m)
        yazdır("hayır" içinde m)
        yazdır("" içinde m)
        yazdır(değil ("mars" içinde m))
        """
        self.diferansiyel_sinav(kod, "metin_icinde_isleci")

    def test_bayt_sayisi_ve_karakter_sayisi_ufcs(self):
        kod = """# kip: sistem
        değişken tr = "şeker"
        yazdır(bayt_sayısı(tr), karakter_sayısı(tr))
        yazdır(tr.bayt_sayısı(), tr.karakter_sayısı())
        değişken emoji = "🐝"
        yazdır(emoji.bayt_sayısı(), emoji.karakter_sayısı())
        """
        self.diferansiyel_sinav(kod, "bayt_sayisi_ve_karakter_sayisi_ufcs")

    def test_metin_yerlesigi_cesitli_turler(self):
        kod = """# kip: sistem
        değişken t: tam32 = 123
        değişken d: doğal64 = 987654321
        değişken g: gerçek64 = 2.5
        değişken m: mantık = doğru
        değişken k: karakter = karakter("Z")
        yazdır(metin(t), metin(d), metin(g), metin(m), metin(k))
        """
        self.diferansiyel_sinav(kod, "metin_yerlesigi_cesitli_turler")

    def test_girdi_yerlesigi(self):
        kod = """# kip: sistem
        değişken isim = girdi("Adınız: ")
        değişken yas = girdi()
        yazdır("{isim} - {yas}")
        """
        self.diferansiyel_sinav(kod, "girdi_yerlesigi", girdi_metni="Ahmet\n25\n")


class TestMetinSayiDonusumTablosu(DiferansiyelTestTabani):
    """En az 30 girdilik metinden sayıya dönüştürme tablosu (başvuru ve C denkliği)."""

    TABLO_GIRDILERI = [
        # Geçerli tamsayılar
        ("0", "tam32"),
        ("42", "tam32"),
        ("-128", "tam8"),
        ("+127", "tam8"),
        ("   100   ", "tam32"),
        ("\t-99\t", "tam32"),
        ("2147483647", "tam32"),
        ("-2147483648", "tam32"),
        ("0", "doğal8"),
        ("255", "doğal8"),
        ("4294967295", "doğal32"),
        ("9223372036854775807", "tam64"),
        ("18446744073709551615", "doğal64"),

        # Geçersiz tamsayılar (regex uymayan)
        ("abc", "tam32"),
        ("", "tam32"),
        ("   ", "tam32"),
        ("12a", "tam32"),
        ("1.5", "tam32"),
        ("1,5", "tam32"),
        ("4_2", "tam32"),
        ("++5", "tam32"),
        ("--5", "tam32"),
        ("inf", "tam32"),
        ("nan", "tam32"),
        ("1e5", "tam32"),

        # Aralık dışı tamsayılar
        ("128", "tam8"),
        ("-129", "tam8"),
        ("256", "doğal8"),
        ("-1", "doğal8"),
        ("2147483648", "tam32"),
        ("-2147483649", "tam32"),

        # Geçerli gerçek sayılar
        ("0", "gerçek64"),
        ("0.0", "gerçek64"),
        ("2.5", "gerçek64"),
        ("2,5", "gerçek64"),
        (".5", "gerçek64"),
        (",5", "gerçek64"),
        ("5.", "gerçek64"),
        ("5,", "gerçek64"),
        ("-3.14", "gerçek64"),
        ("+0.0", "gerçek64"),
        ("   12.34   ", "gerçek64"),
        ("\t-0.5\t", "gerçek32"),

        # Geçersiz gerçek sayılar (regex uymayan)
        ("abc", "gerçek64"),
        ("", "gerçek64"),
        ("   ", "gerçek64"),
        ("1e5", "gerçek64"),
        ("inf", "gerçek64"),
        ("-inf", "gerçek64"),
        ("nan", "gerçek64"),
        ("1.2.3", "gerçek64"),
        ("..", "gerçek64"),
        (",,", "gerçek64"),
    ]

    def test_tablo_girdileri(self):
        for idx, (girdi, hedef_tur) in enumerate(self.TABLO_GIRDILERI):
            kod = f'# kip: sistem\ndeğişken n = {hedef_tur}("{girdi}")\nyazdır(n)\n'
            with self.subTest(idx=idx, girdi=girdi, hedef=hedef_tur):
                self.diferansiyel_sinav(kod, f"donusum_{idx}_{hedef_tur}_{girdi}")


class TestTumTuzakTurleriDiferansiyel(DiferansiyelTestTabani):
    """Bütün tuzak türlerinde birebir hata çıktısı ve çıkış kodu 1 testi."""

    VAKALAR = [
        ("islem_tasma_arti", "# kip: sistem\ndeğişken a: tam8 = 120\ndeğişken b: tam8 = 8\nyazdır(a + b)\n"),
        ("islem_tasma_eksi", "# kip: sistem\ndeğişken a: tam8 = -120\ndeğişken b: tam8 = 9\nyazdır(a - b)\n"),
        ("islem_tasma_carp", "# kip: sistem\ndeğişken a: tam8 = 20\ndeğişken b: tam8 = 10\nyazdır(a * b)\n"),
        ("tekli_eksi_tasma", "# kip: sistem\ndeğişken a: tam8 = -128\nyazdır(-a)\n"),
        ("donusum_tasma_float", "# kip: sistem\ndeğişken g: gerçek64 = 1000.0\nyazdır(tam8(g))\n"),
        ("donusum_tasma_metin", "# kip: sistem\nyazdır(tam8(\"200\"))\n"),
        ("sifira_bolme_tam", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: tam32 = 0\nyazdır(a // b)\n"),
        ("sifira_bolme_kalan", "# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: tam32 = 0\nyazdır(a % b)\n"),
        ("sifira_bolme_gercek", "# kip: sistem\ndeğişken a: gerçek64 = 1.0\ndeğişken b: gerçek64 = 0.0\nyazdır(a / b)\n"),
        ("kaydirma_miktari_asimi", "# kip: sistem\ndeğişken a: tam8 = 1\ndeğişken n: tam32 = 8\nyazdır(sola_kaydır(a, n))\n"),
        ("kaydirma_miktari_negatif", "# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken n: tam32 = -1\nyazdır(sağa_kaydır(a, n))\n"),
        ("karekok_negatif", "# kip: sistem\nyazdır(karekök(-4.0))\n"),
        ("gecersiz_karakter_kodu", "# kip: sistem\nyazdır(karakter(1114112))\n"),
        ("metin_ayristirma_gecersiz", "# kip: sistem\nyazdır(tam32(\"sayi_degil\"))\n"),
        ("dogrula_basarisiz", "# kip: sistem\ndeğişken x = 5\ndoğrula(x == 10, \"x on olmalıydı\")\n"),
    ]

    def test_tum_tuzak_vakaları(self):
        for ad, kod in self.VAKALAR:
            with self.subTest(vaka=ad):
                self.diferansiyel_sinav(kod, mesaj=ad)



KALIP_KODLARI = (
    "kalıp Nokta:\n    x: tam32 = 0\n    y: tam32 = 0\n"
    "kalıp Dikdörtgen:\n    sol_ust: Nokta = Nokta(0, 0)\n    sag_alt: Nokta = Nokta(0, 0)\n"
    "    işlev alan() tam32 döndürür:\n        döndür (bu.sag_alt.x - bu.sol_ust.x) * (bu.sag_alt.y - bu.sol_ust.y)\n"
    "    işlev kaydır(dx: tam32, dy: tam32)\n        bu.sol_ust.x += dx\n        bu.sag_alt.x += dx\n        bu.sol_ust.y += dy\n        bu.sag_alt.y += dy\n"
    "kalıp Sayaç:\n    n: tam32 = 0\n    işlev artır()\n        bu.n += 1\n    işlev iki_kez()\n        bu.artır()\n        bu.artır()\n"
    "kalıp Kutu:\n    d: tam32 dizisi = []\n    p: Nokta = Nokta(0, 0)\n"
)


class TestDiziVeKalipDiferansiyel(DiferansiyelTestTabani):
    """Sistem kipi dizi, kesit ve kalıp türlerinin C arka ucu diferansiyel testleri (60+ program)."""

    VAKALAR = [
        # c_sonda3 kabul programları (19 program)
        ("sabit_dizi", "# kip: sistem\ndeğişken t: 4 tam32 = [1, 2, 3, 4]\nt[1] = 20\nyazdır(t, t[1], uzunluk(t), t[-1])\n"),
        ("sinir_tuzak", "# kip: sistem\ndeğişken t: 4 tam32 = [1, 2, 3, 4]\nyazdır(t[3])\nyazdır(t[4])\n"),
        ("ekle_dongu", "# kip: sistem\ndeğişken d: tam64 dizisi = []\n1 .. 10000 arası her i için:\n    ekle(d, i)\ndeğişken t: tam64 = 0\nher x içinde d:\n    t += x\nyazdır(uzunluk(d), t, d[9999])\n"),
        ("dilim", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3, 4, 5, 6]\nyazdır(d[1:4], d[4:6])\n"),
        ("kalip_metot", "# kip: sistem\n" + KALIP_KODLARI + "değişken r = Dikdörtgen(Nokta(1, 1), Nokta(4, 3))\nyazdır(r.alan())\nr.kaydır(10, -1)\nyazdır(r.sol_ust.x, r.sag_alt.y, r.alan())\n"),
        ("kalip_dizisi", "# kip: sistem\n" + KALIP_KODLARI + "değişken ks: Sayaç dizisi = [Sayaç(0), Sayaç(10)]\nks[0].artır()\nks[0].artır()\nher s içinde ks:\n    yazdır(s.n)\n"),
        ("kuresel_dizi", "# kip: sistem\ndeğişken g: tam32 dizisi = [1]\nişlev büyüt(k: tam32)\n    ekle(g, k)\nbüyüt(2)\nbüyüt(3)\nyazdır(g)\n"),
        ("yerel_donus", "# kip: sistem\nişlev kareler(n: tam32) tam32 dizisi döndürür:\n    değişken d: tam32 dizisi = []\n    1 .. n arası her i için:\n        ekle(d, i * i)\n    döndür d\ndeğişken a = kareler(4)\nekle(a, 0)\nyazdır(a, kareler(2))\n"),
        ("kopya_bagimsiz", "# kip: sistem\nkalıp Kap:\n    d: tam32 dizisi = []\ndeğişken k = Kap([1, 2])\ndeğişken j = k.kopya()\nekle(j.d, 3)\nj.d[0] = 9\nyazdır(k.d, j.d)\n"),
        ("kalip_yazim", "# kip: sistem\n" + KALIP_KODLARI + "yazdır(Nokta(1, 2), [Nokta(3, 4)], Dikdörtgen(Nokta(0, 0), Nokta(1, 1)))\n"),
        ("baytlar_karakterler", "# kip: sistem\ndeğişken m = \"çiçek\"\nyazdır(m.baytlar(), m.karakterler(), uzunluk(m.baytlar()), m.baytlar()[0])\n"),
        ("sira_oge", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30]\nher i, x içinde d:\n    yazdır(i, x)\nyazdır(20 d içinde, 99 d içinde)\n"),
        ("kur_kurucu", "# kip: sistem\nkalıp Hesap:\n    bakiye: tam64 = 0\n    işlev kur(bu, ilk: tam64)\n        bu.bakiye = ilk * 2\ndeğişken h = Hesap(5)\nyazdır(h.bakiye)\n"),
        ("salt_okunur_param", "# kip: sistem\nkalıp Kap:\n    d: tam32 dizisi = []\nişlev topla(d: tam32 dizisi) tam32 döndürür:\n    değişken t: tam32 = 0\n    her x içinde d:\n        t += x\n    döndür t\ndeğişken a: tam32 dizisi = [1, 2, 3]\ndeğişken k = Kap([4, 5])\nyazdır(topla(a), topla(k.d), topla([7]))\n"),
        ("oge_tasma", "# kip: sistem\ndeğişken d: tam8 dizisi = [126]\nd[0] += 1\nyazdır(d)\nd[0] += 1\n"),
        ("iki_boyut", "# kip: sistem\ndeğişken m: dizi[tam32 dizisi] = [[1, 2], [3]]\nekle(m[1], 4)\nm[0][1] = 7\nyazdır(m, uzunluk(m[1]))\n"),
        ("sabit_kalip_dizisi", "# kip: sistem\n" + KALIP_KODLARI + "değişken ps: 2 Nokta = [Nokta(1, 1), Nokta(2, 2)]\nps[0].x = 5\nyazdır(ps)\n"),
        ("gercek_dizi", "# kip: sistem\ndeğişken g: gerçek64 dizisi = [0.5, 2.0, 0.1 + 0.2]\nyazdır(g)\n"),
        ("metin_dizi", "# kip: sistem\ndeğişken m: metin dizisi = [\"a\", \"ş\"]\nekle(m, \"ç\" + \"i\")\nyazdır(m, uzunluk(m))\n"),

        # takma_ad_sonda kabul programları (11 program)
        ("k_kopya", "# kip: sistem\ndeğişken a: tam32 dizisi = [1, 2]\ndeğişken b = a.kopya()\nb[0] = 9\nyazdır(a, b)\n"),
        ("k_yerel_donus", "# kip: sistem\nişlev yap() tam32 dizisi döndürür:\n    değişken d: tam32 dizisi = []\n    ekle(d, 1)\n    döndür d\ndeğişken x = yap()\nekle(x, 2)\nyazdır(x, yap())\n"),
        ("k_salt_okunur", "# kip: sistem\nişlev topla(d: tam32 dizisi) tam32 döndürür:\n    değişken t: tam32 = 0\n    her x içinde d:\n        t += x\n    döndür t\ndeğişken a: tam32 dizisi = [1, 2, 3]\nyazdır(topla(a))\na[0] = 10\nyazdır(topla(a))\n"),
        ("k_metot_yerel", "# kip: sistem\n" + KALIP_KODLARI + "değişken s = Sayaç(0)\ns.artır()\ns.iki_kez()\nyazdır(s.n)\n"),
        ("k_oge_metot", "# kip: sistem\n" + KALIP_KODLARI + "değişken ks: Sayaç dizisi = [Sayaç(0), Sayaç(5)]\nks[1].artır()\nyazdır(ks[1].n, ks[0].n)\n"),
        ("k_kuresel", "# kip: sistem\ndeğişken g: tam32 dizisi = [1]\nişlev büyüt()\n    ekle(g, 2)\nbüyüt()\nyazdır(g)\n"),
        ("k_ic_ice_alan", "# kip: sistem\n" + KALIP_KODLARI + "değişken k = Kutu([1], Nokta(1, 2))\nk.p.x = 9\nk.d[0] = 7\nyazdır(k.p.x, k.d)\n"),
        ("k_derin_kopya", "# kip: sistem\ndeğişken m: dizi[tam32 dizisi] = [[1], [2]]\ndeğişken n = m.kopya()\nn[0][0] = 9\nyazdır(m, n)\n"),
        ("k_kalip_kopya", "# kip: sistem\n" + KALIP_KODLARI + "değişken k = Kutu([1], Nokta(1, 2))\ndeğişken j = k.kopya()\nj.d[0] = 5\nj.p.y = 7\nyazdır(k.d, k.p.y, j.d, j.p.y)\n"),
        ("k_taze_degismez", "# kip: sistem\ndeğişken m: dizi[tam32 dizisi] = [[1], [2, 3]]\nekle(m, [4])\nyazdır(m)\n"),
        ("k_skaler_serbest", "# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken b = a\nb += 1\ndeğişken m = \"x\"\ndeğişken n = m\nyazdır(a, b, n)\n"),

        # Ek Diferansiyel Vakalar (Eşleme ve Sınır Kapsamı)
        ("dizi_negatif_indeks", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30, 40]\nd[-1] = 99\nyazdır(d[-1], d[-2], d[-4])\n"),
        ("sabit_dizi_negatif_indeks", "# kip: sistem\ndeğişken s: 3 tam32 = [1, 2, 3]\nyazdır(s[-1], s[-2], s[-3])\n"),
        ("dilim_negatif", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30, 40, 50]\nyazdır(d[-3:], d[-4:4], d[1:-1])\n"),
        ("dilim_varsayilan_bas_bit", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3, 4]\nyazdır(d[:3], d[1:])\n"),
        ("kesit_dilim", "# kip: sistem\ndeğişken d = [1, 2, 3, 4, 5]\ndeğişken k = d[1:5]\nyazdır(k[0:2], k[1:3])\n"),
        ("kesit_indeks", "# kip: sistem\ndeğişken d = [10, 20, 30]\ndeğişken k = d[0:3]\nyazdır(k[0], k[1], k[-1])\n"),
        ("kalip_adli_kurucu", "# kip: sistem\nkalıp K:\n    x: tam32 = 1\n    y: tam32 = 2\ndeğişken k = K(y: 20, x: 10)\nyazdır(k)\n"),
        ("kalip_varsayilan_ifade", "# kip: sistem\ndeğişken g: tam32 = 5\nkalıp K:\n    x: tam32 = g * 2\ndeğişken k1 = K()\ng = 10\ndeğişken k2 = K()\nyazdır(k1.x, k2.x)\n"),
        ("kalip_kur_metodu", "# kip: sistem\nkalıp Point:\n    x: tam32 = 0\n    y: tam32 = 0\n    işlev kur(bu, a: tam32, b: tam32)\n        bu.x = a * 10\n        bu.y = b * 10\ndeğişken p = Point(3, 4)\nyazdır(p.x, p.y)\n"),
        ("kalip_degismeyen_metot", "# kip: sistem\nkalıp K:\n    a: tam32 = 5\n    işlev oku() tam32 döndürür:\n        döndür bu.a\ndeğişken k = K()\nyazdır(k.oku())\n"),
        ("kalip_gecisli_metot", "# kip: sistem\nkalıp A:\n    n: tam32 = 0\n    işlev bir()\n        bu.n += 1\n    işlev iki()\n        bu.bir()\n        bu.bir()\ndeğişken a = A()\na.iki()\nyazdır(a.n)\n"),
        ("ic_ice_kalip_metot", "# kip: sistem\nkalıp Inner:\n    v: tam32 = 1\n    işlev inc():\n        bu.v += 1\nkalıp Outer:\n    i: Inner = Inner()\ndeğişken o = Outer()\no.i.inc()\nyazdır(o.i.v)\n"),
        ("bilesik_atama_dizi", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20]\nd[0] += 5\nd[1] *= 2\nyazdır(d)\n"),
        ("bilesik_atama_kalip", "# kip: sistem\nkalıp K:\n    x: tam32 = 10\ndeğişken k = K()\nk.x += 7\nyazdır(k.x)\n"),
        ("bilesik_atama_ic_ice", "# kip: sistem\nkalıp P:\n    x: tam32 = 1\nkalıp Box:\n    p: P = P()\ndeğişken b = Box()\nb.p.x += 9\nyazdır(b.p.x)\n"),
        ("uyelik_skaler", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30]\nyazdır(10 d içinde, 15 d içinde, 30 d içinde)\n"),
        ("uyelik_metin", "# kip: sistem\ndeğişken s: metin dizisi = [\"elma\", \"armut\"]\nyazdır(\"elma\" s içinde, \"muz\" s içinde)\n"),
        ("uyelik_sabit_dizi", "# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(2 a içinde, 5 a içinde)\n"),
        ("uyelik_kesit", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30, 40]\ndeğişken k = d[1:4]\nyazdır(20 k içinde, 10 k içinde)\n"),
        ("sabit_dizi_dondur", "# kip: sistem\nişlev f() 2 tam32 döndürür:\n    döndür [10, 20]\nyazdır(f())\n"),
        ("kalip_dondur", "# kip: sistem\nkalıp K:\n    a: tam32 = 0\nişlev f(x: tam32) K döndürür:\n    döndür K(x)\nyazdır(f(42))\n"),
        ("dizi_eleman_kopyasi", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\ndeğişken c = d.kopya()\nekle(c, 3)\nyazdır(uzunluk(d), uzunluk(c))\n"),

        # Birebir Tuzak Çıktı Testleri
        ("birebir_sifir_indeks_ilk_oge", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[0])\n"),
        ("birebir_tuzak_sinir_disi_pozitif", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[2])\n"),
        ("birebir_tuzak_sinir_disi_negatif", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[-3])\n"),
        ("birebir_tuzak_bos_dizi_indeks", "# kip: sistem\ndeğişken d: tam32 dizisi = []\nyazdır(d[0])\n"),
        ("birebir_dilim_sifir_ucu", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[0:2], d[0:1], d[1:1])\n"),
        ("birebir_tuzak_sabit_dizi_sinir", "# kip: sistem\ndeğişken s: 2 tam32 = [1, 2]\nyazdır(s[2])\n"),
        ("birebir_tuzak_liste_boyutu_asildi_atama", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nd[4] = 10\n"),
    ]

    def test_dizi_ve_kalip_vakaları(self):
        for ad, kod in self.VAKALAR:
            with self.subTest(vaka=ad):
                self.diferansiyel_sinav(kod, mesaj=ad)


class TestAsanUbsan(unittest.TestCase):
    """Dizi ve kalıp programlarının AddressSanitizer + UndefinedBehaviorSanitizer ile bellek ve tanımsız davranış denetimi."""

    PROGLAR = [
        ("sabit_dizi", "# kip: sistem\ndeğişken t: 4 tam32 = [1, 2, 3, 4]\nt[1] = 20\nyazdır(t, t[1], uzunluk(t), t[-1])\n"),
        ("ekle_dongu", "# kip: sistem\ndeğişken d: tam64 dizisi = []\n1 .. 10000 arası her i için:\n    ekle(d, i)\ndeğişken t: tam64 = 0\nher x içinde d:\n    t += x\nyazdır(uzunluk(d), t, d[9999])\n"),
        ("dilim", "# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3, 4, 5, 6]\nyazdır(d[1:4], d[4:6])\n"),
        ("kalip_metot", "# kip: sistem\n" + KALIP_KODLARI + "değişken r = Dikdörtgen(Nokta(1, 1), Nokta(4, 3))\nyazdır(r.alan())\nr.kaydır(10, -1)\nyazdır(r.sol_ust.x, r.sag_alt.y, r.alan())\n"),
        ("kalip_dizisi", "# kip: sistem\n" + KALIP_KODLARI + "değişken ks: Sayaç dizisi = [Sayaç(0), Sayaç(10)]\nks[0].artır()\nks[0].artır()\nher s içinde ks:\n    yazdır(s.n)\n"),
        ("kuresel_dizi", "# kip: sistem\ndeğişken g: tam32 dizisi = [1]\nişlev büyüt(k: tam32)\n    ekle(g, k)\nbüyüt(2)\nbüyüt(3)\nyazdır(g)\n"),
        ("yerel_donus", "# kip: sistem\nişlev kareler(n: tam32) tam32 dizisi döndürür:\n    değişken d: tam32 dizisi = []\n    1 .. n arası her i için:\n        ekle(d, i * i)\n    döndür d\ndeğişken a = kareler(4)\nekle(a, 0)\nyazdır(a, kareler(2))\n"),
        ("kopya_bagimsiz", "# kip: sistem\nkalıp Kap:\n    d: tam32 dizisi = []\ndeğişken k = Kap([1, 2])\ndeğişken j = k.kopya()\nekle(j.d, 3)\nj.d[0] = 9\nyazdır(k.d, j.d)\n"),
        ("kalip_yazim", "# kip: sistem\n" + KALIP_KODLARI + "yazdır(Nokta(1, 2), [Nokta(3, 4)], Dikdörtgen(Nokta(0, 0), Nokta(1, 1)))\n"),
        ("baytlar_karakterler", "# kip: sistem\ndeğişken m = \"çiçek\"\nyazdır(m.baytlar(), m.karakterler(), uzunluk(m.baytlar()), m.baytlar()[0])\n"),
        ("sira_oge", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30]\nher i, x içinde d:\n    yazdır(i, x)\nyazdır(20 d içinde, 99 d içinde)\n"),
        ("kur_kurucu", "# kip: sistem\nkalıp Hesap:\n    bakiye: tam64 = 0\n    işlev kur(bu, ilk: tam64)\n        bu.bakiye = ilk * 2\ndeğişken h = Hesap(5)\nyazdır(h.bakiye)\n"),
        ("salt_okunur_param", "# kip: sistem\nkalıp Kap:\n    d: tam32 dizisi = []\nişlev topla(d: tam32 dizisi) tam32 döndürür:\n    değişken t: tam32 = 0\n    her x içinde d:\n        t += x\n    döndür t\ndeğişken a: tam32 dizisi = [1, 2, 3]\ndeğişken k = Kap([4, 5])\nyazdır(topla(a), topla(k.d), topla([7]))\n"),
        ("iki_boyut", "# kip: sistem\ndeğişken m: dizi[tam32 dizisi] = [[1, 2], [3]]\nekle(m[1], 4)\nm[0][1] = 7\nyazdır(m, uzunluk(m[1]))\n"),
        ("sabit_kalip_dizisi", "# kip: sistem\n" + KALIP_KODLARI + "değişken ps: 2 Nokta = [Nokta(1, 1), Nokta(2, 2)]\nps[0].x = 5\nyazdır(ps)\n"),
        ("gercek_dizi", "# kip: sistem\ndeğişken g: gerçek64 dizisi = [0.5, 2.0, 0.1 + 0.2]\nyazdır(g)\n"),
        ("metin_dizi", "# kip: sistem\ndeğişken m: metin dizisi = [\"a\", \"ş\"]\nekle(m, \"ç\" + \"i\")\nyazdır(m, uzunluk(m))\n"),
        ("negatif_indeks", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20, 30, 40]\nd[-1] = 99\nyazdır(d[-1], d[-2], d[-4])\n"),
        ("kesit_dilim", "# kip: sistem\ndeğişken d = [1, 2, 3, 4, 5]\ndeğişken k = d[1:5]\nyazdır(k[0:2], k[1:3])\n"),
        ("adli_kurucu", "# kip: sistem\nkalıp K:\n    x: tam32 = 1\n    y: tam32 = 2\ndeğişken k = K(y: 20, x: 10)\nyazdır(k)\n"),
        ("bilesik_atama", "# kip: sistem\ndeğişken d: tam32 dizisi = [10, 20]\nd[0] += 5\nd[1] *= 2\nyazdır(d)\n"),
        ("icinde_test", "# kip: sistem\ndeğişken d = [10, 20, 30]\nyazdır(10 d içinde, 15 d içinde, 30 d içinde)\n"),
        ("kalip_dondur", "# kip: sistem\nkalıp K:\n    a: tam32 = 0\nişlev f(x: tam32) K döndürür:\n    döndür K(x)\nyazdır(f(42))\n"),
        ("sabit_dizi_dondur", "# kip: sistem\nişlev f() 2 tam32 döndürür:\n    döndür [10, 20]\nyazdır(f())\n"),
        ("k_derin_kopya", "# kip: sistem\ndeğişken m: dizi[tam32 dizisi] = [[1], [2]]\ndeğişken n = m.kopya()\nn[0][0] = 9\nyazdır(m, n)\n"),
    ]

    @unittest.skipUnless(C_DERLEYICI is not None, "C derleyicisi bulunamadı.")
    def test_asan_ubsan_25_program(self):
        """25 programı -fsanitize=undefined,address -fno-sanitize-recover=all ile derleyip çalıştırır."""
        for ad, kod in self.PROGLAR:
            with self.subTest(program=ad):
                c_src = c_uret(kod, dosya_adi=ad)
                with tempfile.TemporaryDirectory() as td:
                    c_path = os.path.join(td, "p.c")
                    bin_path = os.path.join(td, "p")
                    with open(c_path, "w", encoding="utf-8") as f_c:
                        f_c.write(c_src)
                    cmd = [
                        C_DERLEYICI or "gcc",
                        "-std=c11",
                        "-fsanitize=undefined,address",
                        "-fno-sanitize-recover=all",
                        c_path,
                        "-o",
                        bin_path,
                        "-lm"
                    ]
                    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(cp.returncode, 0, f"ASan derleme hatası [{ad}]:\n{cp.stderr or cp.stdout}")
                    rp = subprocess.run([bin_path], capture_output=True, text=True, timeout=20)
                    self.assertEqual(rp.returncode, 0, f"ASan çalıştırma hatası/çökmesi (rc={rp.returncode}) [{ad}]:\n{rp.stderr}")



class TestIncelemeBulgulariDiferansiyel(DiferansiyelTestTabani):
    """İnceleme raporu bulgularının (B1, B2, B3, B6, B7, B8, B9, B10, B11, B15, B18, B21, B25) diferansiyel testleri."""

    def test_b1_negatif_saga_kaydirma_butun_genislikler(self):
        """B1: Negatif sağa kaydırmada işaret bitinin korunması ve doğru aritmetik kaydırma."""
        kod = """# kip: sistem
değişken t8: tam8 = -100
değişken t16: tam16 = -1000
değişken t32: tam32 = -100000
değişken t64: tam64 = -10000000000

yazdır(sağa_kaydır(t8, 1), sağa_kaydır(t8, 7))
yazdır(sağa_kaydır(t16, 1), sağa_kaydır(t16, 15))
yazdır(sağa_kaydır(t32, 1), sağa_kaydır(t32, 31))
yazdır(sağa_kaydır(t64, 1), sağa_kaydır(t64, 63))
"""
        self.diferansiyel_sinav(kod, "b1_saga_kaydirma_orneklem")

    def test_b2_yigittan_kesit_donusu_asan(self):
        """B2: Yerel sabit diziden veya yerel diziden kesit görünümünün işlevden döndürülmesi derleme zamanında reddedilir."""
        from petek.denetle import denetle_kaynak
        kod_hatali = """# kip: sistem
işlev f() kesit tam32 döndürür:
    değişken d: 2 tam32 = [10, 20]
    döndür d[:]
"""
        hatalar, _ = denetle_kaynak(kod_hatali)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertTrue(any("kesit" in h.mesaj and "döndürülemez" in h.mesaj for h in hatalar))

        kod_hatali_degisken = """# kip: sistem
işlev f() kesit tam32 döndürür:
    değişken d: tam32 dizisi = [10, 20]
    değişken k: kesit tam32 = d[0:2]
    döndür k
"""
        hatalar2, _ = denetle_kaynak(kod_hatali_degisken)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertTrue(any("kesit" in h.mesaj and "döndürülemez" in h.mesaj for h in hatalar2))

        # Parametre veya küresel diziden kesit döndürülmesi ise geçerlidir:
        kod_gecerli = """# kip: sistem
işlev f(d: tam32 dizisi) kesit tam32 döndürür:
    döndür d[0:2]

değişken kaynak: tam32 dizisi = [10, 20, 30]
değişken k = f(kaynak)
yazdır(k)
yazdır(k[0], k[1])
"""
        self.diferansiyel_sinav(kod_gecerli, "b2_kesit_parametre_donusu")

    def test_b7_dizi_ve_arr_kesite_ortuk_donusum(self):
        """B7: T dizisi ve N T türleri kesit T parametresine doğrudan geçirilebilir."""
        kod = """# kip: sistem
işlev topla(k: kesit tam32) tam32 döndürür:
    değişken t: tam32 = 0
    her x içinde k:
        t += x
    döndür t

değişken a: 3 tam32 = [1, 2, 3]
değişken d: tam32 dizisi = [10, 20, 30]
yazdır(topla(a), topla(d))
"""
        self.diferansiyel_sinav(kod, "b7_ortuk_kesit_donusumu")

    def test_b8_kesit_kopya_mutasyon_izolasyonu(self):
        """B8: D1 kararı - Kesit kopyadır; kaynak dizi değiştirildiğinde kesit etkilenmez."""
        kod = """# kip: sistem
değişken d: tam32 dizisi = [10, 20]
değişken k = d[:]
d[0] = 99
yazdır(d)
yazdır(k)
"""
        self.diferansiyel_sinav(kod, "b8_kesit_kopya_izolasyon")

    def test_metin_baytlar_kopya(self):
        """m.baytlar() arenada kopya üretir."""
        kod = """# kip: sistem
değişken m = "merhaba"
değişken b = m.baytlar()
yazdır(uzunluk(b), b[0], b[1])
"""
        self.diferansiyel_sinav(kod, "metin_baytlar_kopya")

    def test_b3_gercek_tam_donusum_sinir_tablosu(self):
        """B3: 2^(N-1) ve 2^N sınırları ve NaN değerlerinde kesin tuzak denetimi."""
        # Geçerli sınır değerleri
        kod_gecerli = """# kip: sistem
değişken g_max_tam32: gerçek64 = 2147483647.0
değişken g_min_tam32: gerçek64 = -2147483648.0
değişken g_max_dogal32: gerçek64 = 4294967295.0
yazdır(tam32(g_max_tam32), tam32(g_min_tam32), doğal32(g_max_dogal32))
"""
        self.diferansiyel_sinav(kod_gecerli, "b3_gecerli_sinirlar")

        # tam64 üst sınır aşımı tuzağı
        kod_tuzak_tam64_ust = """# kip: sistem
değişken t = tam64(9223372036854775808.0)
yazdır(t)
"""
        self.diferansiyel_sinav(kod_tuzak_tam64_ust, "b3_tuzak_tam64_ust")

        # tam64 alt sınır aşımı tuzağı
        kod_tuzak_tam64_alt = """# kip: sistem
değişken t = tam64(-9223372036854775809.0)
yazdır(t)
"""
        self.diferansiyel_sinav(kod_tuzak_tam64_alt, "b3_tuzak_tam64_alt")

        # doğal64 üst sınır aşımı tuzağı
        kod_tuzak_dogal64_ust = """# kip: sistem
değişken d = doğal64(18446744073709551616.0)
yazdır(d)
"""
        self.diferansiyel_sinav(kod_tuzak_dogal64_ust, "b3_tuzak_dogal64_ust")

        # NaN tuzağı
        kod_tuzak_nan = """# kip: sistem
değişken sıfır: gerçek64 = 0.0
değişken nan_val = sıfır / sıfır
yazdır(tam64(nan_val))
"""
        self.diferansiyel_sinav(kod_tuzak_nan, "b3_tuzak_nan")

    def test_b6_bossa_kisa_devre(self):
        """B6: boşsa kısa devrelidir; a doluysa b kesinlikle değerlendirilmez."""
        kod = """# kip: sistem
işlev patla(n: tam32) tam32 döndürür:
    döndür 1 // n
değişken b: belki tam32 = 42
değişken s = b boşsa patla(0)
yazdır(s)
"""
        self.diferansiyel_sinav(kod, "b6_bossa_kisa_devre")

    def test_b9_kendisi_ve_acik_parametre(self):
        """B9: Metotlarda 'kendisi' kullanımı ve açık ilk parametre 'bu' ya da 'kendisi'."""
        kod = """# kip: sistem
kalıp Sayaç:
    n: tam32 = 0
    işlev artır(bu):
        bu.n += 1
    işlev ekle(kendisi, m: tam32):
        kendisi.n += m
    işlev oku(kendisi) tam32 döndürür:
        döndür kendisi.n

değişken s = Sayaç(5)
s.artır()
s.ekle(4)
yazdır(s.oku())
"""
        self.diferansiyel_sinav(kod, "b9_kendisi_acik_parametre")

    def test_b10_en_buyuk_kucuk_ve_yan_etkiler(self):
        """B10: en_büyük/en_küçük tek değerlendirme yapar; uzunluk(N T) ve tür(x) yan etkiyi çalıştırır."""
        kod = """# kip: sistem
değişken c: tam32 = 0
işlev artır() tam32 döndürür:
    c += 1
    döndür c

işlev dizi_ver() 2 tam32 döndürür:
    c += 1
    döndür [10, 20]

değişken eb = en_büyük(artır(), artır())
değişken ek = en_küçük(artır(), artır())
değişken u = uzunluk(dizi_ver())
değişken tr = tür(c)
yazdır(eb, ek, u, tr, c)
"""
        self.diferansiyel_sinav(kod, "b10_inline_fonksiyon_yan_etki")

    def test_b11_injektif_adlandirma(self):
        """B11: Türkçe karakterler ve alt çizgi kaçışıyla injektif adlandırma; çalışma anı sembolleriyle çakışmaz."""
        kod = """# kip: sistem
değişken ş = 1
değişken _u015f = 2
değişken p_buf = 3
değişken p_dosya_adi = 4
değişken p_girdi = 5
değişken i_1 = 6
yazdır(ş, _u015f, p_buf, p_dosya_adi, p_girdi, i_1)
"""
        self.diferansiyel_sinav(kod, "b11_injektif_adlandirma")

    def test_b15_c_tarafi_hatali_kod_reddi(self):
        """B15: Desteklenmeyen veya geçersiz yapılar C kod üreticisinde açık PetekHatasi ile reddedilir."""
        # Tamsayı /= kontrolü
        kod_bolu = """# kip: sistem
değişken d: 1 tam32 = [10]
d[0] /= 2
"""
        with self.assertRaises(PetekHatasi):
            c_uret(kod_bolu)

    def test_b18_boyut_tasma_mesaji(self):
        """B18: Boyut taşma iletisinde tür adı 'boyut' olarak yazılır."""
        kod = """# kip: sistem
değişken a: boyut = 0
değişken b: boyut = 1
yazdır(a - b)
"""
        self.diferansiyel_sinav(kod, "b18_boyut_tasma")

    def test_b21_atamada_soldan_saga_degerlendirme(self):
        """B21: D4 kararı - Atamada soldan sağa değerlendirme sırası (hedef, indeks, değer)."""
        kod = """# kip: sistem
değişken sira: tam32 dizisi = []

işlev hedef_al() tam32 dizisi döndürür:
    ekle(sira, 1)
    döndür [0, 0]

işlev indeks_al() tam64 döndürür:
    ekle(sira, 2)
    döndür 1

işlev deger_al() tam32 döndürür:
    ekle(sira, 3)
    döndür 99

değişken d = hedef_al()
d[indeks_al()] = deger_al()
yazdır(sira, d)
"""
        self.diferansiyel_sinav(kod, "b21_degerlendirme_sirasi")

    def test_b25_const_bu_ve_wall_temiz(self):
        """B25: bu'yu değiştirmeyen metotlarda const K *bu; -Wall altında sıfır uyarı."""
        kod = """# kip: sistem
kalıp K:
    x: tam32 = 10
    işlev oku() tam32 döndürür:
        döndür bu.x

değişken k = K(20)
yazdır(k.oku())
"""
        c_src = c_uret(kod, dosya_adi="b25_test")
        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "p.c")
            bin_path = os.path.join(td, "p")
            with open(c_path, "w", encoding="utf-8") as f_c:
                f_c.write(c_src)
            cmd = [
                C_DERLEYICI or "gcc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                c_path,
                "-o",
                bin_path,
                "-lm"
            ]
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(cp.returncode, 0, f"-Wall altında derleme uyarısı/hatası:\n{cp.stderr or cp.stdout}")
            rp = subprocess.run([bin_path], capture_output=True, text=True, timeout=20)
            self.assertEqual(rp.returncode, 0)
            self.assertEqual(rp.stdout.strip(), "20")

    def test_degisir_parametre_ve_hal_ekli_cagri_diferansiyel(self):
        """PGÖ 0003 K13: 'değişir' parametreler (skaler takas, diziye ekleme/yeniden atama, kalıp değiştirme, UFCS, hal ekli serbest sıra çağrı)."""
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0

işlev takas(a: değişir tam32, b: değişir tam32):
    değişken g: tam32 = a
    a = b
    b = g

işlev ekle_eleman(diziye: değişir tam32 dizisi, değer: tam32):
    diziye.ekle(değer)

işlev sıfırla_dizi(diziyi: değişir tam32 dizisi):
    diziyi = [100, 200]

işlev kaydır(noktayı: değişir Nokta, dx: tam32, dy: tam32 = 5):
    noktayı.x += dx
    noktayı.y += dy

işlev aktar(kaynaktan: kesit tam32, hedefe: değişir tam32 dizisi):
    her x içinde kaynaktan:
        hedefe.ekle(x)

değişken s1: tam32 = 11
değişken s2: tam32 = 22
takas(s1, s2)
yazdır(s1, s2)

değişken d1: tam32 dizisi = [1, 2]
değişken d2: tam32 dizisi = [3, 4]
takas(d1[0], d2[1])
yazdır(d1, d2)

ekle_eleman(diziye: d1, değer: 9)
d1.ekle_eleman(10)
yazdır(d1)

aktar(hedefe: d2, kaynaktan: d1)
yazdır(d2)

d1.sıfırla_dizi()
yazdır(d1)

değişken n = Nokta(10, 20)
kaydır(dx: 7, noktayı: n)
n.kaydır(3, dy: 10)
yazdır(n.x, n.y)
"""
        self.diferansiyel_sinav(kod, "k13_degisir_ve_hal_ekli_cagri")

    def test_b14_ic_ice_kalip_metodu_degistirme_diferansiyel(self):
        """B14: İç içe kalıp alanı üzerinde değiştiren metot çağrısı C arka ucunda const hatası üretmez."""
        kod = """# kip: sistem
kalıp İç:
    n: tam32 = 0
    işlev artır(bu):
        bu.n += 10

kalıp Dış:
    ic: İç = İç()
    işlev dolaylı_artır(bu):
        bu.ic.artır()

değişken d = Dış(ic: İç(n: 5))
d.dolaylı_artır()
yazdır(d.ic.n)
"""
        self.diferansiyel_sinav(kod, "b14_ic_ice_kalip_degistirme")

    def test_k10_k11_sonuc_olmazsa_olmali_diferansiyel(self):
        """PGÖ 0003 K10 ve K11: Sonuç[T, H], hata döndür, 3 kipli olmazsa, olmalı sözleşmeleri (Yorumlayıcı == C11)."""
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0

değişken yan_etki: tam32 = 0

işlev yedek_uret() tam32 döndürür:
    yan_etki += 1
    döndür 777

işlev güvenli_böl(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    b == 0 ise hata döndür "Sıfıra bölünemez"
    döndür a // b

işlev metin_dondur(ok: mantık) Sonuç[metin, tam32] döndürür:
    değil ok ise hata döndür 500
    döndür "selam"

işlev nokta_uret(x: tam32, y: tam32) Sonuç[Nokta, metin] döndürür:
    x < 0 ise hata döndür "negatif"
    döndür Nokta(x, y)

işlev katman_c(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    döndür güvenli_böl(a, b)

işlev katman_b(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    değişken q: tam32 = katman_c(a, b) olmazsa döndür
    döndür q * 3

işlev katman_a(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    değişken r: tam32 = katman_b(a, b) olmazsa e => hata döndür "zincir: " + e
    döndür r + 1

değişken sifir: tam32 = 0
değişken a: tam32 = 10
a > 0 olmalı
a > 0 ise a == 10 olmalı "on olmalı"

değişken v1: tam32 = güvenli_böl(20, 4) olmazsa (10 // sifir)
değişken v2: tam32 = güvenli_böl(20, 4) olmazsa yedek_uret()
değişken v3: tam32 = güvenli_böl(20, 0) olmazsa -1
değişken v4: tam32 = güvenli_böl(20, 0) olmazsa e => tam32(e.bayt_sayısı())
yazdır(v1, v2, v3, v4, yan_etki)

değişken m1 = metin_dondur(doğru)
değişken m2 = metin_dondur(yanlış)
yazdır(m1, m2, metin(m1), metin(m2))
yazdır(m1.hatalı_mı(), m2.hatalı_mı(), m1.değer_al(), m2.hata_al())

değişken n1 = nokta_uret(5, 6) olmazsa Nokta(0, 0)
değişken n2 = nokta_uret(-2, 6) olmazsa Nokta(8, 9)
yazdır(n1, n2)

değişken z1 = katman_a(12, 3)
değişken z2 = katman_a(12, 0)
yazdır(z1, z2)

değişken hata: tam32 = 5
değişken sonuç: tam32 = 10
yazdır(hata + sonuç)
"""
        rc_ref, out_ref, _ = calistir_referans(kod)
        self.assertEqual(rc_ref, 0, f"Referans çalıştırması başarısız:\n{out_ref}")
        self.diferansiyel_sinav(kod, "k10_k11_ana_senaryo")

        # -Wall -Wextra -Werror altında sıfır uyarı ile derlendiğini doğrula
        c_src = c_uret(kod, dosya_adi="k10_wall_test")
        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "p.c")
            bin_path = os.path.join(td, "p")
            with open(c_path, "w", encoding="utf-8") as f_c:
                f_c.write(c_src)
            cp = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_path, "-o", bin_path, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp.returncode, 0, f"-Wall -Wextra -Werror hatası:\n{cp.stderr or cp.stdout}")

    def test_k10_k11_tuzaklar_ve_sozlesmesiz_c(self):
        """olmalı (yalın + özel mesaj), hata_al, değer_al tuzak eşliği ve --sözleşmesiz (UB yok)."""
        self.diferansiyel_sinav("# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı\n", "k11_olmali_yalin")
        self.diferansiyel_sinav('# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı "Bölen sıfır olamaz"\n', "k11_olmali_mesajli")
        self.diferansiyel_sinav(
            '# kip: sistem\nişlev f() Sonuç[tam32, metin] döndürür:\n    döndür 1\ndeğişken s = f()\nyazdır(s.hata_al())\n',
            "k10_hata_al_tuzak",
        )
        self.diferansiyel_sinav(
            '# kip: sistem\nişlev f() Sonuç[tam32, metin] döndürür:\n    hata döndür "err"\ndeğişken s = f()\nyazdır(s.değer_al())\n',
            "k10_deger_al_tuzak",
        )

        # sozlesmesiz=True: sözleşme çıkarılır, asla __builtin_unreachable yoktur, ikili çıkış kodu 0
        kod_soz = '# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı "patlamamalı"\nyazdır("devam", x)\n'
        c_src_nosoz = c_uret(kod_soz, dosya_adi="sozlesmesiz_c", sozlesmesiz=True)
        self.assertNotIn("__builtin_unreachable", c_src_nosoz)
        self.assertNotIn("Sözleşme Hatası", c_src_nosoz)

        ana_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as td:
            bal_yolu = os.path.join(td, "soz.bal")
            bin_yolu = os.path.join(td, "soz_bin")
            with open(bal_yolu, "w", encoding="utf-8") as f:
                f.write(kod_soz)
            p = subprocess.run(
                [sys.executable, ana_py, "derle", "--hedef=c", "--sözleşmesiz", bal_yolu, "-o", bin_yolu],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p.returncode, 0, f"CLI --hedef=c --sözleşmesiz hatası:\n{p.stderr}\n{p.stdout}")
            r = subprocess.run([bin_yolu], capture_output=True, text=True, timeout=15)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout.strip(), "devam 0")

    def test_donanim_uzaklik_ve_tuzaklar_c11(self):
        """0-tabanlı uzaklık: okuma/yazma/bileşik atama (N T, T dizisi, kesit T) ve -1 / N tuzak eşliği."""
        kod = """# kip: sistem
değişken s: 4 tam32 = [10, 20, 30, 40]
değişken d: tam32 dizisi = [100, 200, 300]
değişken k: kesit tam32 = d[0:3]
değişken mb: kesit doğal8 = "XYZ".baytlar()

s[uzaklık: 0] = 15
s[uzaklik: 3] += 5
d[uzaklık: 1] -= 50
d[uzaklık: 2] *= 2

yazdır(s[uzaklık: 0], s[uzaklık: 3], d[uzaklık: 0], d[uzaklık: 1], d[uzaklik: 2])
yazdır(k[uzaklık: 0], k[uzaklık: 2], mb[uzaklık: 0], mb[uzaklık: 2])
"""
        self.diferansiyel_sinav(kod, "donanim_uzaklik_temel")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: -1])\n", "uzaklik_neg_sabit")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: 3])\n", "uzaklik_ust_sabit")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam32 dizisi = [1, 2]\na[uzaklık: 2] = 9\n", "uzaklik_ust_dizi_yaz")
        self.diferansiyel_sinav('# kip: sistem\ndeğişken b: kesit doğal8 = "AB".baytlar()\nyazdır(b[uzaklık: -1])\n', "uzaklik_neg_kesit")

    def test_sikisik_kalip_bayt_boyutu_wall_ubsan_asan_c11(self):
        """sıkışık kalıp + bayt_boyutu diferansiyel eşliği, __attribute__((packed)), -Wall -Wextra -Werror ve UBSan/ASan."""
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
değişken p2 = p.kopya()
p2.b = 999

değişken h = DosyaBaşlığı([80, 84, 75, 1], 2, 7, 4096)
h.sihir[uzaklık: 3] = 9
h.sihir[uzaklık: 0] += 1
h.boyut += 1024

yazdır(bayt_boyutu(SikisikPaket), bayt_boyutu(NormalPaket), bayt_boyutu(DosyaBaşlığı))
yazdır(bayt_boyutu(p), h.bayt_boyutu(), bayt_boyutu(4 bayt), bayt_boyutu(bayt), bayt_boyutu(tam32))
yazdır(p, p2)
yazdır(h)
yazdır(p.a, p.b, p.c, h.sihir[uzaklık: 0], h.sihir[uzaklık: 3], h.surum, h.bayraklar, h.boyut)
"""
        self.diferansiyel_sinav(kod, "sikisik_kalip_bayt_boyutu_c11")
        c_src = c_uret(kod, dosya_adi="packed_test")
        self.assertIn("typedef struct __attribute__((packed))", c_src)

        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "packed.c")
            bin_w = os.path.join(td, "packed_w")
            bin_s = os.path.join(td, "packed_san")
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(c_src)
            cp_w = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_path, "-o", bin_w, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp_w.returncode, 0, f"-Wall -Wextra -Werror hatası:\n{cp_w.stderr or cp_w.stdout}")

            cp_s = subprocess.run(
                [
                    C_DERLEYICI or "gcc", "-std=c11", "-O1", "-g",
                    "-fsanitize=undefined,address", "-fno-sanitize-recover=all",
                    c_path, "-o", bin_s, "-lm",
                ],
                capture_output=True, text=True, timeout=60,
            )
            if cp_s.returncode == 0:
                run_s = subprocess.run([bin_s], capture_output=True, text=True, timeout=30)
                self.assertEqual(run_s.returncode, 0, f"UBSan/ASan hatası:\n{run_s.stderr}\n{run_s.stdout}")

            # C11 sizeof(p_kalip_...) == calisma.py bayt_boyutu(...) doğrudan doğrulaması
            sizeof_check = (
                c_src.replace("int main(void) {", "int main(void) {\n"
                              "    _Static_assert(sizeof(p_kalip_SikisikPaket) == 7, \"SikisikPaket 7 bayt olmali\");\n"
                              "    _Static_assert(sizeof(p_kalip_NormalPaket) == 12, \"NormalPaket 12 bayt olmali\");\n"
                              "    _Static_assert(sizeof(p_kalip_DosyaBa_u015fl_u0131_u011f_u0131) == 12, \"DosyaBasligi 12 bayt olmali\");")
            )
            c_sz = os.path.join(td, "packed_sz.c")
            bin_sz = os.path.join(td, "packed_sz")
            with open(c_sz, "w", encoding="utf-8") as f:
                f.write(sizeof_check)
            cp_sz = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_sz, "-o", bin_sz, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp_sz.returncode, 0, f"_Static_assert sizeof hatası:\n{cp_sz.stderr or cp_sz.stdout}")

    def test_raii_birakilinca_suresince_c11(self):
        """bırakılınca() LIFO + süresince + kır/devam/döndür/hata döndür/olmazsa döndür + döndür k sahiplik aktarımı."""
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
        self.diferansiyel_sinav(kod, "raii_birakilinca_suresince_c11")
        c_src = c_uret(kod, dosya_adi="raii_c11")
        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "raii.c")
            bin_path = os.path.join(td, "raii")
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(c_src)
            cp = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_path, "-o", bin_path, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp.returncode, 0, f"RAII -Wall -Wextra -Werror hatası:\n{cp.stderr or cp.stdout}")

    def test_bolge_ayirici_1000_dongu_asan_c11(self):
        """Bölge() + b.sıfırla() + b.kullanılan() + b.aktif_mi() + 1200 döngüde O(1) geri sarma ve ASan temizliği."""
        kod = """# kip: sistem
değişken toplam: tam64 = 0
Bölge() süresince b:
    değişken d: tam64 dizisi = [10, 20, 30, 40]
    değişken m: metin = "petek-" + "bolge"
    yazdır(b.aktif_mi(), b.kullanılan() > 0, m.bayt_sayısı())
    toplam += d[uzaklık: 0] + d[uzaklık: 3]
    b.sıfırla()
    yazdır(b.kullanılan())
1 .. 1200 arası her i için:
    Bölge() süresince b2:
        değişken g: tam64 dizisi = [i, i + 1, i + 2, i + 3]
        1 .. 10 arası her j için:
            g.ekle(i + j)
        değişken s: metin = "tur-" + metin(i)
        toplam += g[uzaklık: 0] + s.bayt_sayısı()
# Taşma bloğu (>64KB) geri sarma testi: bellek sabit kalır ve ASan temizdir
1 .. 8 arası her tur için:
    Bölge() süresince bt:
        değişken buyuk: tam64 dizisi = []
        1 .. 10000 arası her k için:
            buyuk.ekle(k)
        toplam += buyuk[uzaklık: 9999]
değişken b_yerel = Bölge()
değişken y_dizi: tam64 dizisi = [1, 2, 3]
yazdır(b_yerel.aktif_mi(), b_yerel.kullanılan() > 0, y_dizi[uzaklık: 1])
b_yerel.sıfırla()
yazdır(b_yerel.kullanılan())
yazdır(toplam)
"""
        self.diferansiyel_sinav(kod, "bolge_1200_c11")
        c_src = c_uret(kod, dosya_adi="bolge_c11")
        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "bolge.c")
            bin_w = os.path.join(td, "bolge_w")
            bin_s = os.path.join(td, "bolge_san")
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(c_src)
            cp_w = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", c_path, "-o", bin_w, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp_w.returncode, 0, f"Bölge -Wall -Wextra -Werror hatası:\n{cp_w.stderr or cp_w.stdout}")

            cp_s = subprocess.run(
                [
                    C_DERLEYICI or "gcc", "-std=c11", "-O1", "-g",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    c_path, "-o", bin_s, "-lm",
                ],
                capture_output=True, text=True, timeout=60,
            )
            if cp_s.returncode == 0:
                run_s = subprocess.run([bin_s], capture_output=True, text=True, timeout=30)
                self.assertEqual(run_s.returncode, 0, f"Bölge ASan/UBSan hatası:\n{run_s.stderr}\n{run_s.stdout}")

    def test_donanim_geriye_uyumluluk_c11(self):
        kod = """# kip: sistem
değişken uzaklık: tam32 = 1
değişken sıkışık: mantık = doğru
değişken süresince: tam32 = 2
değişken bırakılınca: tam32 = 3
değişken açık: mantık = doğru
açık = yanlış
yazdır(uzaklık, sıkışık, süresince, bırakılınca, açık)
"""
        self.diferansiyel_sinav(kod, "donanim_geriye_uyumluluk_c11")


class TestSozlukVeModulC11(DiferansiyelTestTabani):
    """Sözlük ('sözlük[A, D]') ve modül ('kullan ... olarak' + 'açık') C11 diferansiyel, -Werror ve ASan/UBSan testleri."""

    def _derle_werror_ve_asan(self, kod, dosya_adi="<test>"):
        c_src = c_uret(kod, dosya_adi=dosya_adi)
        with tempfile.TemporaryDirectory() as td:
            c_path = os.path.join(td, "test.c")
            bin_w = os.path.join(td, "test_w")
            bin_s = os.path.join(td, "test_san")
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(c_src)
            cp_w = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off", "-fno-fast-math", c_path, "-o", bin_w, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp_w.returncode, 0, f"-Wall -Wextra -Werror hatası:\n{cp_w.stderr or cp_w.stdout}")
            run_w = subprocess.run([bin_w], capture_output=True, text=True, timeout=30)

            cp_s = subprocess.run(
                [C_DERLEYICI or "gcc", "-std=c11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", c_path, "-o", bin_s, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            if cp_s.returncode == 0:
                run_s = subprocess.run([bin_s], capture_output=True, text=True, timeout=30)
                self.assertEqual(run_s.returncode, run_w.returncode, f"ASan/UBSan çıkış kodu uyuşmazlığı:\n{run_s.stderr}")
                self.assertEqual(run_s.stderr, "", f"ASan/UBSan hatası:\n{run_s.stderr}")
            return run_w.returncode, run_w.stdout

    def test_sozluk_kapsamli_c11_werror_ve_asan(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32
    y: tam32

işlev artir_sozluk(s: değişir sözlük[metin, tam32], k: metin, fark: tam32):
    s[k] += fark

değişken s: sözlük[metin, tam32] = {"elma": 10, "armut": 20}
s["muz"] = 30
artir_sozluk(s, "elma", 5)
s["armut"] -= 4
s["muz"] *= 2
s["muz"] //= 5
s["muz"] %= 7
yazdır(s, metin(s), s.uzunluk(), "elma" s içinde, "yok" s içinde)
yazdır(s.al("armut") boşsa 0, s.al("yok") boşsa -1)
yazdır(s.sil("armut"), s.sil("yok"), s.anahtarlar(), s.değerler())
değişken ks: sözlük[metin, tam32] = s.kopya()
ks["elma"] = 777
yazdır(s["elma"], ks["elma"])
s içinde her k için:
    yazdır(k)
s içinden her k, v için:
    yazdır(k, v)
s.temizlen()
yazdır(s, s.uzunluk(), s.boş_mu())

değişken num: sözlük[tam64, metin] = {}
1 .. 40 arası her i için:
    num[i] = "n" + metin(i)
1 .. 20 arası her i için:
    num.sil(i * 2)
yazdır(num.uzunluk(), num[1], num[39], 4 num içinde, 5 num içinde)

değişken c_soz: sözlük[karakter, mantık] = {"a": doğru, "b": yanlış}
yazdır(c_soz, c_soz["a"], "b" c_soz içinde)

Bölge() süresince b:
    değişken k_soz: sözlük[metin, Nokta] = {"p": Nokta(3, 4)}
    yazdır(k_soz, k_soz.al("p") boşsa Nokta(0, 0), k_soz.al("q") boşsa Nokta(9, 9))
"""
        self.diferansiyel_sinav(kod, "sozluk_kapsamli_c11")
        rc, _ = self._derle_werror_ve_asan(kod)
        self.assertEqual(rc, 0)

    def test_sozluk_anahtar_tuzaklari_c11(self):
        for ad, kod in [
            ("metin_anahtar_yok", '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nyazdır(s["yok"])\n'),
            ("tam_anahtar_yok", '# kip: sistem\ndeğişken s: sözlük[tam64, metin] = {1: "bir"}\nyazdır(s[42])\n'),
            ("bilesik_anahtar_yok", '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\ns["b"] += 5\n'),
        ]:
            self.diferansiyel_sinav(kod, ad)

    def test_modul_elmas_ve_gorunurluk_c11_werror_asan(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "ortak.bal"), "w", encoding="utf-8") as f:
                f.write("# kip: sistem\naçık değişken sayac: tam64 = 0\nsayac += 1\naçık sabit TABAN: tam64 = 100\n")
            with open(os.path.join(td, "sol.bal"), "w", encoding="utf-8") as f:
                f.write('# kip: sistem\nkullan "ortak" olarak o\naçık işlev sol_oku() tam64 döndürür:\n    döndür o.TABAN + o.sayac\n')
            with open(os.path.join(td, "sag.bal"), "w", encoding="utf-8") as f:
                f.write('# kip: sistem\nkullan "ortak" olarak o\naçık işlev sag_oku() tam64 döndürür:\n    döndür o.TABAN * 2 + o.sayac\n')
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
sabit GIZLI: tam64 = 99
işlev gizli_carp(x: tam64) tam64 döndürür:
    döndür x * 2
açık sabit PI: tam64 = 3
açık değişken durum: tam64 = 10
açık kalıp Vektor:
    x: tam64
    y: tam64
    işlev toplam(bu) tam64 döndürür:
        döndür bu.x + bu.y
açık işlev kaydir(v: değişir Vektor, dx: tam64):
    v.x += dx
açık işlev bol(a: tam64, b: tam64) Sonuç[tam64, metin] döndürür:
    eğer b == 0 ise:
        hata döndür "sifir"
    döndür a // b
""")
            ana_p = os.path.join(td, "ana.bal")
            ana_kod = """# kip: sistem
kullan "mat" olarak m
kullan "sol" olarak s_mod
kullan "sag" olarak d_mod

m.durum += 5
değişken v: m.Vektor = m.Vektor(3, 4)
m.kaydir(v, 7)
değişken tablo: sözlük[metin, m.Vektor] = {"ana": v.kopya()}
yazdır(m.PI, m.durum, s_mod.sol_oku(), d_mod.sag_oku())
yazdır(v, v.toplam(), tablo.al("ana") boşsa m.Vektor(0, 0))
yazdır(m.bol(10, 2) olmazsa -1, m.bol(10, 0) olmazsa -1)
"""
            with open(ana_p, "w", encoding="utf-8") as f:
                f.write(ana_kod)
            rc_ref, out_ref, _ = calistir_referans(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_ref, 0)
            rc_c, out_c = self._derle_werror_ve_asan(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_c, 0)
            self.assertEqual(out_c.strip(), out_ref.strip())


class TestGenelMonomorflastirmaC11(TestSozlukVeModulC11):
    """PGÖ 0003 K8: Genel kalıplar ve genel işlevler C11 (-Wall -Wextra -Werror + ASan/UBSan) testleri."""

    def test_genel_kaliplar_yigin_sikisik_c11_werror_asan(self):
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

işlev guncelle(k: değişir Kutu[tam32], yeni: tam32):
    k.deger = yeni

değişken k1: Kutu[tam32] = Kutu[tam32](42)
guncelle(k1, 84)
değişken k2 = Kutu("bal")
değişken k3: Kutu[Kutu[tam32]] = Kutu[Kutu[tam32]](Kutu[tam32](99))
değişken cf: Cift[tam32, metin] = Cift[tam32, metin](7, "yedi")
değişken sc: SikisikCift[bayt, doğal32] = SikisikCift[bayt, doğal32](5, 1000)

değişken kutular: Kutu[tam32] dizisi = [Kutu[tam32](1), Kutu[tam32](2)]
değişken b: belki Kutu[tam32] = boş
değişken s: sözlük[metin, Kutu[tam32]] = {"bir": Kutu[tam32](11)}

değişken yt: Yigin[tam32] = Yigin[tam32]()
yt.it(10)
yt.it(20)
değişken ym: Yigin[metin] = Yigin[metin]()
ym.it("bir")
ym.it("iki")

yazdır(k1, k1.oku(), k2, k3, k3.deger.deger)
yazdır(cf, sc.ilk, sc.ikinci, bayt_boyutu(SikisikCift[bayt, doğal32]), bayt_boyutu(sc))
yazdır(kutular[0].deger, (b boşsa Kutu[tam32](0)).deger, s["bir"].oku())
yazdır(yt.uzunluk(), yt.cek() boşsa -1, ym.uzunluk(), ym.cek() boşsa "", ym.cek() boşsa "", ym.cek() boşsa "yok")
"""
        c_src = c_uret(kod)
        self.assertIn("__attribute__((packed))", c_src)
        self.diferansiyel_sinav(kod, "genel_kaliplar_yigin_sikisik_c11")
        rc, _ = self._derle_werror_ve_asan(kod)
        self.assertEqual(rc, 0)

    def test_genel_islevler_ve_raii_c11_werror_asan(self):
        kod = """# kip: sistem
kalıp Kaynak[T]:
    ad: metin
    deger: T
    işlev bırakılınca():
        yazdır("birak:" + bu.ad + ":" + metin(bu.deger))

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
        hata döndür "bos"
    döndür d[0].kopya()

işlev tekrarla_genel[T](x: T, n: tam32) T dizisi döndürür:
    eğer n <= 0 ise:
        değişken sonuc_d: T dizisi = []
        döndür sonuc_d
    değişken alt: T dizisi = tekrarla_genel(x.kopya(), n - 1)
    ekle(alt, x.kopya())
    döndür alt

değişken x: tam32 = 10
değişken y: tam32 = 20
takas_genel(x, y)
değişken m1: metin = "alfa"
değişken m2: metin = "beta"
takas_genel(m1, m2)
değişken d: tam32 dizisi = [11, 22, 33]
değişken bos_d: tam32 dizisi = []

yazdır(kimlik[tam32](5), kimlik(42), kimlik[tam32 dizisi]([1, 2]))
yazdır(x, y, m1, m2)
yazdır(ilk(d[1:3]) boşsa -1, guvenli_ilk(d[1:3]) olmazsa -1, guvenli_ilk(bos_d[:]) olmazsa -9)
yazdır(tekrarla_genel("a", 3))

Kaynak[tam32]("k1", 100) süresince r1:
    Kaynak[metin]("k2", "iki") süresince r2:
        yazdır("ic:" + metin(r1.deger) + ":" + r2.deger)
"""
        self.diferansiyel_sinav(kod, "genel_islevler_ve_raii_c11")
        rc, _ = self._derle_werror_ve_asan(kod)
        self.assertEqual(rc, 0)

    def test_modul_genel_c11_werror_asan(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "yapilar.bal"), "w", encoding="utf-8") as f:
                f.write("""# kip: sistem
kalıp GizliKutu[T]:
    v: T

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
    değişken g: GizliKutu[T] = GizliKutu[T](x.kopya())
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
            with open(ana_p, "w", encoding="utf-8") as f:
                f.write(ana_kod)
            rc_ref, out_ref, _ = calistir_referans(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_ref, 0)
            rc_c, out_c = self._derle_werror_ve_asan(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_c, 0)
            self.assertEqual(out_c.strip(), out_ref.strip())


if __name__ == "__main__":
    unittest.main()


