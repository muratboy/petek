"""
Petek Programlama Dili - Doğrudan x86-64 Assembly Arka Ucu Test Paketi (test_asm_arka_uc.py)

PGÖ 0004 gereksinimlerini sınar:
- Üretilen .s kodunda gerçek '.intel_syntax noprefix', 'jo', 'jc', 'jae', 'idiv', 'test'+'jnz' doğrulaması
- SistemYorumlayici (başvuru) ile doğrudan x86-64 ELF ikilisinin diferansiyel denkliği
- İşaretli/doğal aritmetik, K4 tabana yuvarlayan '//' ve '%', donanım taşma tuzakları
- Bit işlemleri, kaydırma tuzakları, sarmal_*, doygun_*, en_büyük, en_küçük, mutlak, kes_böl, kes_kalan
- gerçek64 / gerçek32 aritmetiği, karekök, yakın_mı, gerçek->tam dönüşüm sınır tuzakları
- belki T, kısa devreli boşsa, boş_mu, değer_al(boş) tuzağı
- metin (UTF-8 bayt_sayısı, karakter_sayısı, baytlar, karakterler, dilim, birleştirme, tam_çöz, gerçek_çöz)
- N T sabit dizi, T dizisi (ekle, çıkar, temizlen, ekli, kopya, dizi_yap), kesit T ve 1-tabanlı sınır tuzakları
- kalıp (kur, metotlar, bu/kendisi, iç içe kalıp, kopya, >6 argüman)
- Türkçe morfolojik erişim kipi ('değişir' parametrelerle takas, aktar, UFCS kaydır, hal ekli serbest sıra çağrıları)
- CLI 'petek derle --hedef=asm', '--asm' ve '--yalnızca-asm' uçtan uca testleri
"""

import io
import os
import re
import sys
import tempfile
import unittest
import subprocess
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

from petek.asm_arka_uc import (
    asm_araclari_bul,
    asm_kod_uret,
    asm_derle,
    asm_derle_ve_calistir,
)
from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
from petek.yorumlayici import SistemYorumlayici
from petek.hata import PetekHatasi

# 'belki T dizisi' boş olabilen bir dizidir; değeri dizi olan sözlüğün 'al' sonucu da bu türdedir (C takımı da kullanır)
BELKI_DIZI_KODU = """# kip: sistem
kalıp Kutu:
    d: belki tam32 dizisi = boş
işlev tekli(x: tam32) belki tam32 dizisi döndürür:
    eğer x > 0 ise:
        döndür [x]
    döndür boş
değişken d: belki tam32 dizisi = boş
yazdır(d, d boşsa [7], tekli(3), tekli(0), Kutu(), Kutu([4]))
d = [10, 20, 30]
yazdır(d, d != boş, d.değer_al()[1])
değişken s: sözlük[metin, tam32 dizisi] = {"a": [1, 2]}
s["b"] = [3]
yazdır(s, s["a"], s.al("b") boşsa [9], s.al("c") boşsa [9])
"""
OGESI_BELKI_KODLARI = (
    ("değişken x: belki tam32 = 5\ndeğişken d = [x]\nyazdır(d)\n", "öğeleri 'belki' türünde olan dizi"),
    ("değişken d: dizi[belki tam32] = []\nd.ekle(5)\nyazdır(d)\n", "öğeleri 'belki' türünde olan dizi"),
    ('değişken s: sözlük[metin, belki tam32] = {"a": 5}\nyazdır(s)\n', "değerleri 'belki' türünde olan sözlük"),
)

AS_YOL, BAGLAYICI_YOL = asm_araclari_bul()
ASM_HAZIR = (AS_YOL is not None) and (BAGLAYICI_YOL is not None)


def ansi_temizle(metin: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*[mK]", "", metin)


def calistir_referans(kod: str, dosya_adi: str = "<test>", girdi_metni: str | None = None):
    """SistemYorumlayici ile çalıştırır; (rc, stdout, stderr) döner. Hata iletisi 'petek' komutundaki gibi standart
    hataya düşer (uyarılar ayrı sınanır, üçüncü değerde yalnız hata iletisi bulunur)."""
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


@unittest.skipUnless(ASM_HAZIR, "Sistemde /usr/bin/as veya bağlayıcı (gcc) bulunamadı.")
class AsmDiferansiyelTaban(unittest.TestCase):
    def diferansiyel_sinav(self, kod: str, mesaj: str = "", girdi_metni: str | None = None, denetimde: bool = False):
        rc_ref, out_ref, err_ref = calistir_referans(kod, dosya_adi="<test>", girdi_metni=girdi_metni)
        if not denetimde:
            # İki taraf da aynı sözdizimi ya da denetim hatasını verince vaka hiçbir şey sınamadan geçiyordu.
            self.assertNotRegex(ansi_temizle(err_ref), r"\[Petek (Sözcük|Sözdizim|Denetim) Hatası\]",
                                f"Vaka çalışmadan denetimde durdu [{mesaj}]; bilerek öyleyse denetimde=True ver.")
        rc_asm, out_asm, err_asm = asm_derle_ve_calistir(kod, dosya_adi="<test>", girdi_metni=girdi_metni)

        if rc_ref == 0:
            self.assertEqual(
                rc_asm,
                0,
                f"ASM çalıştırması başarısız (rc={rc_asm}) [{mesaj}]:\nSTDOUT:\n{out_asm}\nSTDERR:\n{err_asm}",
            )
            self.assertEqual(
                out_asm.strip(),
                out_ref.strip(),
                f"Çıktı uyuşmuyor [{mesaj}]\n--- ASM:\n{out_asm}\n--- REF:\n{out_ref}",
            )
        else:
            self.assertEqual(
                rc_asm,
                1,
                f"ASM çıkış kodu 1 olmalıydı (rc={rc_asm}) [{mesaj}]:\nSTDOUT:\n{out_asm}\nSTDERR:\n{err_asm}",
            )
            # Tuzaktan önceki çıktı standart çıktıda, tuzak iletisi standart hatada birebir aynı olmalı
            self.assertEqual(
                ansi_temizle(out_asm).strip(),
                ansi_temizle(out_ref).strip(),
                f"Tuzak öncesi standart çıktı uyuşmuyor [{mesaj}]",
            )
            asm_temiz = ansi_temizle(err_asm).strip()
            ref_temiz = ansi_temizle(err_ref).strip()
            self.assertEqual(
                asm_temiz,
                ref_temiz,
                f"Tuzak çıktısı birebir uyuşmuyor [{mesaj}]:\n--- ASM:\n{asm_temiz}\n--- REF:\n{ref_temiz}",
            )


class TestYapisalAssemblyDogrulama(unittest.TestCase):
    """Üretilen x86-64 Assembly (.s) kodunun donanım komutlarını ve doğrudan üretimini doğrular."""

    def test_01_intel_syntax_ve_temel_donanim_komutlari(self):
        kod = """# kip: sistem
değişken a: tam32 = 10
değişken b: tam32 = 3
değişken c: doğal32 = 5
değişken d: tam32 dizisi = [1, 2, 3]
değişken s: belki tam32 = 7
yazdır(a + b, a // b, c + 1, d[1], s boşsa 0)
"""
        asm = asm_kod_uret(kod)
        self.assertIn(".intel_syntax noprefix", asm)
        self.assertRegex(asm, r"\bjo\b")
        self.assertRegex(asm, r"\bjc\b")
        self.assertRegex(asm, r"\bdec\b")
        self.assertRegex(asm, r"\bjae\b")
        self.assertRegex(asm, r"\bidiv\b")
        self.assertRegex(asm, r"\bjnz\b")

    def test_02_c_kod_uretimi_yok(self):
        yol = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "asm_arka_uc.py")
        with open(yol, "r", encoding="utf-8") as f:
            kaynak = f.read()
        self.assertNotIn("c_uret", kaynak)
        self.assertNotIn("c_arka_uc", kaynak)
        self.assertNotIn("-S", kaynak)

    def test_03_desteklenmeyen_yapilar_reddedilir(self):
        with self.assertRaises(PetekHatasi):
            asm_kod_uret("x = 10\nyazdır(x)\n")
        for kod, parca in (
            ("# kip: sistem\ndeğişken x = 1\nseç x:\n    durum 1: yazdır(1)\n", "seç"),
            ("# kip: sistem\nişlev f()\n    döndür\narı f()\n", "arı"),
            ("# kip: sistem\nkullan matematik olarak mat\n", "bulunamadı"),
        ):
            with self.assertRaises(PetekHatasi) as cm:
                asm_kod_uret(kod)
            self.assertIn(parca, str(cm.exception))


class TestAritmetikVeTasmaTuzaklari(AsmDiferansiyelTaban):
    """İşaretli/doğal aritmetik, K4 taban bölme/kalan, üs alma ve donanım jo/jc taşma tuzakları."""

    def test_04_tam8_16_32_64_aritmetik(self):
        kod = """# kip: sistem
değişken a8: tam8 = 40
değişken b8: tam8 = 12
değişken a16: tam16 = 300
değişken b16: tam16 = 25
değişken a32: tam32 = -7
değişken b32: tam32 = 3
değişken a64: tam64 = 1000000000000
değişken b64: tam64 = 7
yazdır(a8 + b8, a8 - b8, a8 * 2, a8 // b8, a8 % b8)
yazdır(a16 + b16, a16 - b16, a16 * b16, a16 // b16, a16 % b16)
yazdır(a32 // b32, a32 % b32, a32 // -b32, a32 % -b32)
yazdır(a64 // b64, a64 % b64)
"""
        self.diferansiyel_sinav(kod, "tam8_16_32_64_aritmetik")

    def test_05_k4_negatif_taban_bolme_ve_kalan(self):
        kod = """# kip: sistem
değişken p: tam64 = 7
değişken n: tam64 = -7
değişken d: tam64 = 3
değişken nd: tam64 = -3
yazdır(p // d, p % d)
yazdır(n // d, n % d)
yazdır(p // nd, p % nd)
yazdır(n // nd, n % nd)
değişken tam_bol: tam64 = -6
yazdır(tam_bol // 3, tam_bol % 3, tam_bol // -3, tam_bol % -3)
"""
        self.diferansiyel_sinav(kod, "k4_negatif_taban")

    def test_06_dogal8_16_32_64_bayt_boyut_aritmetik(self):
        kod = """# kip: sistem
değişken d8: doğal8 = 200
değişken d16: doğal16 = 60000
değişken d32: doğal32 = 4000000000
değişken d64: doğal64 = 10000000000000000000
değişken by: bayt = 250
değişken boy: boyut = 1000000
yazdır(d8 - 50, d8 // 3, d8 % 3)
yazdır(d16 + 5000, d32 - 1000000000, d64 // 3, d64 % 3)
yazdır(by, boy)
"""
        self.diferansiyel_sinav(kod, "dogal_aritmetik")

    def test_07_tam_sinirlar_ve_min_mod_eksi_bir(self):
        kod = """# kip: sistem
değişken m8: tam8 = -128
değişken m16: tam16 = -32768
değişken m32: tam32 = -2147483647 - 1
değişken m64: tam64 = -9223372036854775807 - 1
yazdır(m8, m8 % -1, m16, m16 % -1, m32, m32 % -1, m64, m64 % -1)
"""
        self.diferansiyel_sinav(kod, "tam_sinirlar_min_mod_m1")

    def test_08_tuzak_tam8_toplama_tasmasi(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam8 = 127\na += 1\n", "tam8_add_ovf")

    def test_09_tuzak_tam8_cikarma_tasmasi(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam8 = -128\na -= 1\n", "tam8_sub_ovf")

    def test_10_tuzak_tam8_carpma_tasmasi(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam8 = 64\ndeğişken b: tam8 = 2\nyazdır(a * b)\n", "tam8_mul_ovf")

    def test_11_tuzak_tam16_ve_tam64_tasma(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam16 = 32767\na += 1\n", "tam16_ovf")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam64 = 9223372036854775807\na += 1\n", "tam64_ovf")

    def test_12_tuzak_tam64_min_bolu_eksi_bir(self):
        kod = """# kip: sistem
değişken mn: tam64 = -9223372036854775807 - 1
değişken e: tam64 = -1
yazdır(mn // e)
"""
        self.diferansiyel_sinav(kod, "tam64_min_bolu_m1")

    def test_13_tuzak_tam64_tekli_eksi_min(self):
        kod = """# kip: sistem
değişken a: tam64 = -9223372036854775807
a -= 1
yazdır(a)
yazdır(-a)
"""
        self.diferansiyel_sinav(kod, "tam64_tekli_eksi_min")

    def test_14_tuzak_dogal8_ve_dogal64_ve_boyut_tasma(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: doğal8 = 16\nyazdır(a * a)\n", "dogal8_mul_ovf")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: doğal64 = 18446744073709551615\nyazdır(d)\nd += 1\n", "dogal64_add_ovf")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: boyut = 0\ndeğişken b: boyut = 1\nyazdır(a - b)\n", "boyut_sub_ovf")

    def test_15_tuzak_sifira_bolme_ve_kalan(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam32 = 10\ndeğişken b: tam32 = 0\nyazdır(a // b)\n", "tam32_div0")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: doğal32 = 10\ndeğişken b: doğal32 = 0\nyazdır(a % b)\n", "dogal32_mod0")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken g: gerçek64 = 1.0\ndeğişken z: gerçek64 = 0.0\nyazdır(g / z)\n", "f64_div0")

    def test_16_us_alma_ve_tuzaklari(self):
        kod_ok = """# kip: sistem
değişken a: tam32 = 2
değişken z: tam32 = 0
değişken o: tam32 = 1
değişken e: tam32 = -1
yazdır(a ** 10, a ** 0, z ** 0, z ** 5, o ** 1000, e ** 10, e ** 11)
değişken u: doğal8 = 2
yazdır(u ** 7)
"""
        self.diferansiyel_sinav(kod_ok, "us_gecerli")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam32 = 2\ndeğişken u: tam32 = -1\nyazdır(a ** u)\n", "us_negatif")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken b: doğal8 = 2\nyazdır(b ** 8)\n", "us_dogal8_tasma")

    def test_17_bilesik_atamalar(self):
        kod = """# kip: sistem
değişken x: tam64 = 10
x += 5
x -= 3
x *= 4
x //= 5
x %= 7
x **= 3
yazdır(x)
"""
        self.diferansiyel_sinav(kod, "bilesik_atamalar")


class TestBitSarmalDoygunMatematik(AsmDiferansiyelTaban):
    """Bit işlemleri, kaydırma tuzakları, sarmal_*, doygun_*, en_büyük, en_küçük, mutlak, kes_*."""

    def test_18_bit_islemleri_tum_genislikler(self):
        kod = """# kip: sistem
değişken t8: tam8 = -100
değişken t16: tam16 = -32768
değişken t32: tam32 = -2147483648
değişken t64: tam64 = -9223372036854775808
yazdır(sağa_kaydır(t8, 1), sağa_kaydır(t8, 7), sola_kaydır(tam8(1), 6))
yazdır(bit_ve(t16, tam16(32767)), bit_veya(t16, tam16(32767)), bit_özel_veya(t16, tam16(32767)), bit_değil(t16))
yazdır(t32.sağa_kaydır(31), t32.sola_kaydır(1), bit_değil(t32))
yazdır(t64.sağa_kaydır(63), t64.sola_kaydır(1), bit_değil(t64))
değişken d8: doğal8 = 240
değişken d64: doğal64 = 18446744073709551615
yazdır(d8.bit_değil(), d8.sağa_kaydır(4), d8.sola_kaydır(2))
yazdır(d64.bit_değil(), d64.sağa_kaydır(32), d64.bit_ve(65535))
"""
        self.diferansiyel_sinav(kod, "bit_islemleri_tum_genislikler")

    def test_19_tuzak_kaydirma_aralik_disi(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam8 = 1\ndeğişken n: tam32 = 8\nyazdır(sola_kaydır(a, n))\n", "kaydir_tam8_8")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam32 = 1\ndeğişken n: tam32 = -1\nyazdır(sağa_kaydır(a, n))\n", "kaydir_neg")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: doğal64 = 1\ndeğişken n: tam32 = 64\nyazdır(a.sağa_kaydır(n))\n", "kaydir_d64_64")
        # Miktar sabitse aynı hata program başlamadan verilir
        self.diferansiyel_sinav("# kip: sistem\ndeğişken a: tam8 = 1\nyazdır(sola_kaydır(a, 8))\n", "kaydir_sabit", denetimde=True)

    def test_20_sarmal_ve_doygun_aritmetik(self):
        kod = """# kip: sistem
değişken a8: tam8 = 127
yazdır(sarmal_topla(a8, 1), sarmal_çıkar(a8, -2), sarmal_çarp(a8, 2))
yazdır(doygun_topla(a8, 10), doygun_çıkar(tam8(-120), 20), doygun_çarp(a8, 2))
değişken d8: doğal8 = 250
yazdır(doygun_topla(d8, 10), doygun_çıkar(d8, 255), sarmal_çıkar(doğal8(0), 1))
değişken t64: tam64 = 9223372036854775807
yazdır(sarmal_topla(t64, 1), doygun_topla(t64, 5), doygun_çarp(t64, -2))
değişken u64: doğal64 = 18446744073709551615
yazdır(sarmal_topla(u64, 1), doygun_topla(u64, 5), doygun_çıkar(doğal64(0), 1), doygun_çarp(u64, 2))
"""
        self.diferansiyel_sinav(kod, "sarmal_ve_doygun")

    def test_21_kes_bol_kes_kalan_ve_mutlak(self):
        kod = """# kip: sistem
değişken a: tam32 = -7
değişken b: tam32 = 3
yazdır(kes_böl(a, b), kes_kalan(a, b), kes_böl(7, -2), kes_kalan(7, -2))
yazdır(mutlak(a), mutlak(gerçek64(-3.14)), mutlak(doğal8(5)))
"""
        self.diferansiyel_sinav(kod, "kes_bol_kalan_mutlak")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken mn: tam8 = -128\nyazdır(mutlak(mn))\n", "mutlak_min_tuzak")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken mn: tam32 = -2147483647 - 1\nyazdır(kes_böl(mn, -1))\n", "kes_bol_min_tuzak")

    def test_22_en_buyuk_en_kucuk_tek_degerlendirme(self):
        kod = """# kip: sistem
değişken c: tam32 = 0
işlev artir() tam32 döndürür:
    c += 1
    döndür c
değişken eb = en_büyük(artir(), artir())
değişken ek = en_küçük(artir(), artir())
yazdır(eb, ek, c, en_büyük(1.5, 2.5), en_küçük(1.5, 2.5))
"""
        self.diferansiyel_sinav(kod, "en_buyuk_kucuk_yan_etki")


class TestGercekSayilarVeDonusumler(AsmDiferansiyelTaban):
    """gerçek64/gerçek32 aritmetiği, biçimlendirme, karekök, yakın_mı ve dönüşüm sınır tuzakları."""

    def test_23_gercek64_ve_gercek32_aritmetik_yazim(self):
        kod = """# kip: sistem
yazdır(2.0, 0.1 + 0.2, 10000000000000000.0, 0.00001, -0.0)
değişken a: gerçek64 = -7.5
değişken b: gerçek64 = 2.0
yazdır(a // b, a % b, a / b, 2.0 ** 3.0)
değişken f: gerçek32 = 0
10 kez tekrarla:
    f += 0.1
yazdır(f, f * 3)
"""
        self.diferansiyel_sinav(kod, "gercek64_gercek32")

    def test_24_karekok_ve_yakin_mi(self):
        kod = """# kip: sistem
yazdır(karekök(16), karekök(2.25), yakın_mı(0.1 + 0.2, 0.3), yakın_mı(1.0, 2.0))
"""
        self.diferansiyel_sinav(kod, "karekok_yakin_mi")
        self.diferansiyel_sinav("# kip: sistem\nyazdır(karekök(-4.0))\n", "karekok_negatif_tuzak")

    def test_25_gercek_tam_donusum_sinirlari_ve_tuzaklar(self):
        kod_ok = """# kip: sistem
değişken g1: gerçek64 = -128.9
değişken g2: gerçek64 = -0.5
değişken g3: gerçek64 = 2147483647.0
değişken g4: gerçek64 = 4294967295.0
yazdır(tam8(g1), doğal8(g2), tam32(g3), doğal32(g4))
"""
        self.diferansiyel_sinav(kod_ok, "gercek_tam_ok")
        self.diferansiyel_sinav("# kip: sistem\nyazdır(tam8(1000.0))\n", "tam8_float_tuzak")
        self.diferansiyel_sinav("# kip: sistem\nyazdır(tam64(9223372036854775808.0))\n", "tam64_ust_float_tuzak")
        self.diferansiyel_sinav("# kip: sistem\nyazdır(doğal64(18446744073709551616.0))\n", "dogal64_ust_float_tuzak")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken z: gerçek64 = 0.0\nyazdır(tam64(z / z))\n", "nan_float_tuzak")

    def test_26_karakter_donusumleri_ve_tuzagi(self):
        kod = """# kip: sistem
değişken c = karakter(65)
değişken tr = karakter("ş")
yazdır(c, doğal32(c), tr, doğal32(tr))
"""
        self.diferansiyel_sinav(kod, "karakter_ok")
        self.diferansiyel_sinav("# kip: sistem\nyazdır(karakter(1114112))\n", "karakter_ust_tuzak")


class TestBelkiVeBossa(AsmDiferansiyelTaban):
    """belki T, kısa devreli boşsa, boş_mu ve değer_al(boş) tuzağı."""

    def test_27_belki_turler_ve_yazdirma(self):
        kod = """# kip: sistem
değişken b1: belki tam32 = boş
değişken b2: belki tam32 = 42
değişken b3: belki metin = boş
değişken b4: belki metin = "merhaba"
değişken b5: belki gerçek64 = boş
değişken b6: belki gerçek64 = 3.14
değişken b7: belki mantık = doğru
değişken b8: belki karakter = karakter("A")
yazdır(b1, b2, b3, b4, b5, b6, b7, b8)
yazdır(b1 == boş, b1 != boş, b2 == boş, b2 != boş, boş == b3, boş != b4)
"""
        self.diferansiyel_sinav(kod, "belki_yazdirma")

    def test_28_kisa_devreli_bossa(self):
        kod = """# kip: sistem
işlev patla(n: tam32) tam32 döndürür:
    döndür 1 // n
değişken b1: belki tam32 = boş
değişken b2: belki tam32 = 42
değişken m1: belki metin = boş
değişken m2: belki metin = "dolu"
yazdır(b1 boşsa 10, b2 boşsa patla(0), m1 boşsa "yedek", m2 boşsa "yedek")
yazdır(b1 boşsa patla(0))
"""
        self.diferansiyel_sinav(kod, "kisa_devreli_bossa")

    def test_29_bos_mu_ve_deger_al_ve_tuzak(self):
        kod = """# kip: sistem
değişken b1: belki tam32 = boş
değişken b2: belki tam32 = 99
değişken m: belki metin = "petek"
değişken bos_d: tam32 dizisi = []
değişken dolu_d: tam32 dizisi = [1]
yazdır(boş_mu(b1), boş_mu(b2), boş_mu(""), boş_mu("x"), boş_mu(bos_d), boş_mu(dolu_d))
yazdır(değer_al(b2), değer_al(m))
"""
        self.diferansiyel_sinav(kod, "bos_mu_deger_al")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken b: belki tam32 = boş\nyazdır(değer_al(b))\n", "deger_al_bos_tuzak")

    def test_30_belki_donduren_islevler(self):
        kod = """# kip: sistem
işlev bol(a: tam32, b: tam32) belki tam32 döndürür:
    eğer b == 0 ise
        döndür boş
    döndür a // b
işlev ara(k: metin) belki metin döndürür:
    eğer k == "var" ise
        döndür "bulundu"
    döndür
yazdır(bol(10, 2), bol(10, 0), ara("var"), ara("yok"))
"""
        self.diferansiyel_sinav(kod, "belki_donduren")


class TestMetinUTF8(AsmDiferansiyelTaban):
    """UTF-8 metin işlemleri: bayt_sayısı, karakter_sayısı, baytlar, karakterler, dilim, tam_çöz, gerçek_çöz."""

    def test_31_utf8_bayt_karakter_ve_dilim(self):
        kod = """# kip: sistem
değişken tr = "çiçek"
değişken emoji = "🐝ar"
yazdır(bayt_sayısı(tr), karakter_sayısı(tr), tr.bayt_sayısı(), tr.karakter_sayısı())
yazdır(emoji.bayt_sayısı(), emoji.karakter_sayısı())
yazdır(dilim(tr, 1, 3), dilim(emoji, 0, 2))
yazdır(tr.baytlar(), tr.karakterler())
"""
        self.diferansiyel_sinav(kod, "utf8_metin_api")

    def test_32_metin_birlestirme_bicimli_ve_icinde(self):
        kod = """# kip: sistem
değişken ad = "Petek"
değişken v: tam32 = 7
değişken s = "Merhaba " + ad + " " + metin(v)
değişken f = "{ad} v{v} hazır!"
yazdır(s)
yazdır(f)
yazdır("Petek" içinde s, "yok" içinde s, "" içinde s)
yazdır("elma" < "armut", "armut" < "elma", "abc" == "abc", "abc" != "abd")
"""
        self.diferansiyel_sinav(kod, "metin_birlestir_bicimli")

    def test_33_tam_coz_gercek_coz_ve_donusum_tuzagi(self):
        kod = """# kip: sistem
yazdır(tam_çöz("42"), tam_çöz("-99"), tam_çöz("abc"), tam_çöz(" 42 "))
yazdır(gerçek_çöz("3.14"), gerçek_çöz("2,5"), gerçek_çöz("yok"))
yazdır(tam32("  -123  "), doğal8("255"), gerçek64("2,5"), gerçek32("-0.5"))
"""
        self.diferansiyel_sinav(kod, "tam_gercek_coz")
        self.diferansiyel_sinav('# kip: sistem\nyazdır(tam8("200"))\n', "metin_tam8_tasma")
        self.diferansiyel_sinav('# kip: sistem\nyazdır(tam32("abc"))\n', "metin_tam32_gecersiz")


class TestDizilerKesitlerVeSinirTuzaklari(AsmDiferansiyelTaban):
    """N T sabit dizi, T dizisi, kesit T ve 1-tabanlı sınır tuzakları."""

    def test_34_sabit_dizi_ve_negatif_indeks(self):
        kod = """# kip: sistem
değişken t: 4 tam32 = [1, 2, 3, 4]
t[1] = 20
t[-1] += 6
yazdır(t, t[1], uzunluk(t), t[-1], t[-4], 20 t içinde, 99 t içinde)
"""
        self.diferansiyel_sinav(kod, "sabit_dizi")

    def test_35_dinamik_dizi_ekle_cikar_temizlen_ekli_kopya(self):
        kod = """# kip: sistem
değişken d: tam32 dizisi = [10, 20, 30]
d.ekle(40)
değişken d2 = ekli(d, 50)
değişken c = d.çıkar()
değişken c2 = d.kopya()
c2[0] = 999
yazdır(d, d2, c, c2)
d.temizlen()
yazdır(d, uzunluk(d), boş_mu(d))
"""
        self.diferansiyel_sinav(kod, "dinamik_dizi_api")

    def test_36_kesit_dilim_dizi_yap_ve_izolasyon(self):
        kod = """# kip: sistem
değişken d: tam32 dizisi = [1, 2, 3, 4, 5, 6]
değişken k = d[1:5]
d[1] = 99
değişken yeni = dizi_yap(k)
yeni.ekle(77)
yazdır(d)
yazdır(k, k[0], k[-1], k[1:3])
yazdır(yeni)
"""
        self.diferansiyel_sinav(kod, "kesit_dizi_yap")

    def test_37_iki_boyutlu_dizi_ve_derin_kopya(self):
        kod = """# kip: sistem
değişken m: dizi[tam32 dizisi] = [[1, 2], [3]]
ekle(m[1], 4)
m[0][1] = 7
değişken n = m.kopya()
n[0][0] = 88
yazdır(m, n, uzunluk(m[1]))
"""
        self.diferansiyel_sinav(kod, "iki_boyut_derin_kopya")

    def test_38_tuzak_0_tabanli_sinir_ihlalleri(self):
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[0], d[1], d[-2])\n", "dizi_idx0_gecerli")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[2])\n", "dizi_idx_uzunluk")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[-3])\n", "dizi_idxm3")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = []\nyazdır(d[0])\n", "dizi_bos_idx0")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nd[4] = 10\n", "dizi_atama_sinir")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken s: 2 tam32 = [1, 2]\nyazdır(s[2])\n", "sabit_dizi_sinir")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\nyazdır(d[0:2], d[0:1], d[1:1])\n", "dilim_sifir_ucu")
        # Yapısal: 0 tabanlı sıra erişimi 'dec' içermez; negatif indeks cmovs ile uzunluk eklenerek indirgenir
        asm_src = asm_kod_uret("# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2]\ndeğişken i: tam64 = 1\nyazdır(d[i])\n", dosya_adi="<sira>")
        blok = re.search(r"# \[Petek x86-64\] 0-tabanlı tek-dallanma sınır denetimi[^\n]*\n(.*?)\n    jae  ", asm_src, re.DOTALL)
        self.assertIsNotNone(blok, "0 tabanlı sıra denetimi bloğu ASM'de bulunamadı.")
        self.assertIn("cmovs", blok.group(1))
        self.assertNotIn("dec", blok.group(1))

    def test_39_buyuk_dongu_ve_her_donguleri(self):
        kod = """# kip: sistem
değişken d: tam64 dizisi = []
1 .. 500 arası her i için:
    ekle(d, i)
değişken t: tam64 = 0
her i, x içinde d:
    eğer i % 2 == 0 ise
        t += x
yazdır(uzunluk(d), t, d[499])
"""
        self.diferansiyel_sinav(kod, "buyuk_dizi_her")


class TestKaliplarVeKontrolAkisi(AsmDiferansiyelTaban):
    """kalıp (kur, metotlar, bu/kendisi, iç içe kalıp, kopya), kontrol akışı ve işlevler."""

    def test_40_kalip_kur_bu_kendisi_ic_ice_ve_kopya(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0
    işlev ekle_x(kendisi, dx: tam32):
        kendisi.x += dx

kalıp Kutu:
    p: Nokta = Nokta(0, 0)
    d: tam32 dizisi = []
    işlev kur(bu, bas_x: tam32, bas_y: tam32):
        bu.p = Nokta(bas_x * 2, bas_y * 2)
        bu.d = [bas_x, bas_y]
    işlev kaydir(bu, dx: tam32):
        bu.p.ekle_x(dx)
        bu.d.ekle(dx)

değişken k = Kutu(3, 4)
değişken j = k.kopya()
j.kaydir(10)
yazdır(k)
yazdır(j)
"""
        self.diferansiyel_sinav(kod, "kalip_kur_ic_ice_kopya")

    def test_41_kalip_dizisi_ve_donus(self):
        kod = """# kip: sistem
kalıp Sayaç:
    n: tam32 = 0
    işlev artır(bu):
        bu.n += 1
    işlev iki_kez(bu):
        bu.artır()
        bu.artır()

işlev uret(v: tam32) Sayaç döndürür:
    döndür Sayaç(v)

değişken ks: Sayaç dizisi = [uret(0), uret(10)]
ks[0].iki_kez()
ks[1].artır()
yazdır(ks, ks[0].n, ks[1].n)
"""
        self.diferansiyel_sinav(kod, "kalip_dizisi_donus")

    def test_42_kontrol_akisi_cok_dalli_kosul_ve_donguler(self):
        kod = """# kip: sistem
değişken toplam: tam64 = 0
değişken i: tam32 = 0
iken i < 10:
    i += 1
    eğer i % 2 == 0 ise
        devam
    eğer i > 7 ise
        kır
    toplam += i
değişken j: tam32 = 0
j == 4 olana kadar tekrarla:
    j += 1
değişken s: tam32 = 0
sürekli tekrarla:
    s += 1
    eğer s == 3 ise
        kır
değişken u_sayac: tam32 = 0
değişken u1: doğal8 = 250
değişken u2: doğal8 = 255
u1 .. u2 arası her k için:
    u_sayac += 1
değişken x: tam32 = 7
değişken etik = x > 10 ise "büyük" yoksa x > 5 ise "orta" yoksa "küçük"
yazdır(toplam, j, s, u_sayac, etik)
"""
        self.diferansiyel_sinav(kod, "kontrol_akisi")

    def test_43_ozyineleme_ileri_bildirim_ve_cok_parametre(self):
        kod = """# kip: sistem
işlev fak(n: tam64) tam64 döndürür:
    eğer n <= 1 ise
        döndür 1
    döndür n * fak(n - 1)

işlev birinci(x: tam32) tam32 döndürür:
    döndür ikinci(x) + 1

işlev ikinci(y: tam32) tam32 döndürür:
    döndür y * 2

işlev sekiz_topla(a: tam32, b: tam32, c: tam32, d: tam32, e: tam32, f: tam32, g: tam32, h: tam32) tam32 döndürür:
    döndür a + b + c + d + e + f + g + h

değişken şeker_sayısı: tam32 = 10
değişken _u015f: tam32 = 20
yazdır(fak(10), birinci(5), sekiz_topla(1, 2, 3, 4, 5, 6, 7, 8), şeker_sayısı, _u015f)
"""
        self.diferansiyel_sinav(kod, "ozyineleme_ve_8_param")


class TestMorfolojikErisimKipiVeCLI(AsmDiferansiyelTaban):
    """Türkçe Morfolojik Erişim Kipi ('değişir', hal ekli serbest sıra çağrıları, UFCS) ve CLI."""

    def test_44_degisir_takas_aktar_ufcs_kaydir(self):
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32 = 0
    y: tam32 = 0

işlev takas(a: değişir tam32, b: değişir tam32):
    değişken g: tam32 = a
    a = b
    b = g

işlev aktar(kaynaktan: kesit tam32, hedefe: değişir tam32 dizisi):
    her x içinde kaynaktan:
        hedefe.ekle(x)

işlev kaydır(noktayı: değişir Nokta, dx: tam32, dy: tam32 = 5):
    noktayı.x += dx
    noktayı.y += dy

işlev ekle_eleman(diziye: değişir tam32 dizisi, değer: tam32):
    diziye.ekle(değer)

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
aktar(hedefe: d2, kaynaktan: d1)
d1.aktar(hedefe: d2)
yazdır(d1)
yazdır(d2)

değişken n = Nokta(10, 20)
kaydır(dx: 7, noktayı: n)
n.kaydır(5)
yazdır(n.x, n.y)
"""
        self.diferansiyel_sinav(kod, "morfolojik_erisim_kipi")

    def test_45_d4_soldan_saga_atama_ve_girdi(self):
        kod_d4 = """# kip: sistem
değişken sira: tam32 dizisi = []
işlev idx_al() tam64 döndürür:
    ekle(sira, 1)
    döndür 1
işlev val_al() tam32 döndürür:
    ekle(sira, 2)
    döndür 77
değişken d: tam32 dizisi = [10, 20]
d[idx_al()] = val_al()
yazdır(sira, d)
"""
        self.diferansiyel_sinav(kod_d4, "d4_soldan_saga")

        kod_girdi = """# kip: sistem
değişken isim = girdi("Ad: ")
değişken yas = girdi()
yazdır("{isim}={yas}")
"""
        self.diferansiyel_sinav(kod_girdi, "girdi_asm", girdi_metni="Petek\n2026\n")

    def test_46_cli_derle_hedef_asm_ve_yalnizca_asm(self):
        ana_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        kod = """# kip: sistem
işlev kare(n: tam32) tam32 döndürür:
    döndür n * n
değişken x: tam32 = 9
yazdır("sonuç:", kare(x))
"""
        with tempfile.TemporaryDirectory(prefix="petek_cli_asm_") as td:
            bal_yolu = os.path.join(td, "deneme.bal")
            asm_yolu = os.path.join(td, "deneme.s")
            bin_yolu = os.path.join(td, "deneme_bin")
            bin_yolu2 = os.path.join(td, "deneme_bin2")
            with open(bal_yolu, "w", encoding="utf-8") as f:
                f.write(kod)

            # 1. --hedef=asm --yalnızca-asm
            p1 = subprocess.run(
                [sys.executable, ana_py, "derle", "--hedef=asm", "--yalnızca-asm", bal_yolu, "-o", asm_yolu],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p1.returncode, 0, f"CLI --yalnızca-asm hatası: {p1.stderr}\n{p1.stdout}")
            self.assertTrue(os.path.isfile(asm_yolu))
            with open(asm_yolu, "r", encoding="utf-8") as f:
                s_icerik = f.read()
            self.assertIn(".intel_syntax noprefix", s_icerik)
            self.assertRegex(s_icerik, r"\bjo\b")

            # 2. --hedef=asm -> ELF ikili üret ve çalıştır
            p2 = subprocess.run(
                [sys.executable, ana_py, "derle", "--hedef=asm", bal_yolu, "-o", bin_yolu],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p2.returncode, 0, f"CLI --hedef=asm hatası: {p2.stderr}\n{p2.stdout}")
            self.assertTrue(os.path.isfile(bin_yolu))
            r2 = subprocess.run([bin_yolu], capture_output=True, text=True, timeout=15)
            self.assertEqual(r2.returncode, 0)
            self.assertEqual(r2.stdout.strip(), "sonuç: 81")

            # 3. --asm kısayolu
            p3 = subprocess.run(
                [sys.executable, ana_py, "derle", "--asm", bal_yolu, "-o", bin_yolu2],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p3.returncode, 0, f"CLI --asm hatası: {p3.stderr}\n{p3.stdout}")
            r3 = subprocess.run([bin_yolu2], capture_output=True, text=True, timeout=15)
            self.assertEqual(r3.returncode, 0)
            self.assertEqual(r3.stdout.strip(), "sonuç: 81")

    def test_47_her_metin_ve_metin_indeks_tuzaklari(self):
        kod = """# kip: sistem
değişken m = "arı🐝"
değişken c_say: tam32 = 0
her i, c içinde m.karakterler():
    yazdır(i, c)
    c_say += 1
değişken h = m.karakterler()
yazdır(c_say, h[:2], h[1:], h[-2:])
"""
        self.diferansiyel_sinav(kod, "her_metin_ve_dilimler")
        self.diferansiyel_sinav('# kip: sistem\ndeğişken m = "ab"\nyazdır(m[0])\n', "metin_idx0", denetimde=True)
        self.diferansiyel_sinav('# kip: sistem\ndeğişken m = "ab"\nyazdır(m[:2])\n', "metin_dilim", denetimde=True)

    def test_48_belki_kalip_ve_dizi_icinde(self):
        kod = """# kip: sistem
kalıp Kayit:
    ad: belki metin = boş
    puan: belki tam32 = boş
değişken k1 = Kayit("Ali", 95)
değişken k2 = Kayit(boş, boş)
yazdır(k1, k2)
"""
        self.diferansiyel_sinav(kod, "belki_kalip_dizi")
        self.diferansiyel_sinav(BELKI_DIZI_KODU, "belki_dizi")

    def test_48b_ogeleri_belki_olan_kaplar_reddedilir(self):
        """Tür adı 'belki T dizisi' ile karıştığından çöken program üretiliyordu."""
        for kod, konu in OGESI_BELKI_KODLARI:
            with self.subTest(kod=kod), self.assertRaisesRegex(PetekHatasi, f"Assembly arka ucunda henüz desteklenmiyor: {konu}"):
                asm_kod_uret("# kip: sistem\n" + kod)

    def test_49_dogrula_ve_tur_ve_cikar_bos_tuzak(self):
        kod = """# kip: sistem
değişken x: tam32 = 5
doğrula(x == 5, "beş olmalı")
yazdır(tür(x), tür(x / 2), tür("abc"), tür(doğru), tür(karakter(65)))
"""
        self.diferansiyel_sinav(kod, "dogrula_ve_tur")
        self.diferansiyel_sinav('# kip: sistem\ndeğişken x: tam32 = 1\ndoğrula(x == 2, "iki değil")\n', "dogrula_tuzak")
        self.diferansiyel_sinav("# kip: sistem\ndeğişken d: tam32 dizisi = []\nyazdır(d.çıkar())\n", "cikar_bos_tuzak")

    def test_50_degisir_metin_belki_ve_buyuk_kalip(self):
        kod = """# kip: sistem
kalıp Buyuk:
    a: tam64 = 1
    b: tam64 = 2
    c: tam64 = 3
    d: tam64 = 4
    e: metin = "x"

işlev degistir_metin(hedefe: değişir metin, ek: metin):
    hedefe = hedefe + ek

işlev degistir_belki(hedefe: değişir belki tam32, yeni: tam32):
    hedefe = yeni

işlev sifirla_dizi(diziyi: değişir tam32 dizisi):
    diziyi = [100, 200]

değişken s: metin = "merhaba"
degistir_metin(hedefe: s, ek: " dünya")
değişken b: belki tam32 = boş
degistir_belki(hedefe: b, yeni: 55)
değişken dz: tam32 dizisi = [1, 2, 3]
dz.sifirla_dizi()
değişken bk = Buyuk(10, 20, 30, 40, "petek")
değişken bk2 = bk.kopya()
bk2.d = 999
yazdır(s, b, dz)
yazdır(bk)
yazdır(bk2)
"""
        self.diferansiyel_sinav(kod, "degisir_metin_belki_buyuk_kalip")

    def test_51_k10_k11_yapisal_stc_clc_ve_sozlesme(self):
        """PGÖ 0004 Yapısal Assembly testi: Sonuç epilogunda stc/clc ve olmalı için Sözleşme Hatası."""
        kod = """# kip: sistem
işlev güvenli_böl(a: tam32, b: tam32) Sonuç[tam32, metin] döndürür:
    b == 0 ise hata döndür "Sıfıra bölünemez"
    döndür a // b

değişken x: tam32 = 10
x > 0 olmalı "x pozitif olmalı"
değişken r: tam32 = güvenli_böl(x, 2) olmazsa -1
yazdır(r)
"""
        asm_s = asm_kod_uret(kod, dosya_adi="yapisal_k10_k11")
        self.assertRegex(asm_s, r"\bstc\b")
        self.assertRegex(asm_s, r"\bclc\b")
        self.assertIn("Sözleşme Hatası", asm_s)
        self.assertIn("call _p_tuzak_sozlesme", asm_s)

        # sozlesmesiz=True: sözleşme çağrısı üretilmez
        asm_nosoz = asm_kod_uret(kod, dosya_adi="yapisal_k10_k11_nosoz", sozlesmesiz=True)
        self.assertNotIn("call _p_tuzak_sozlesme", asm_nosoz)

    def test_52_k10_k11_sonuc_olmazsa_olmali_diferansiyel(self):
        """PGÖ 0003 K10 & K11 tam diferansiyel eşlik: Yorumlayıcı == x86-64 Assembly."""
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

işlev dizi_uret(ok: mantık) Sonuç[tam32 dizisi, metin] döndürür:
    değil ok ise hata döndür "dizi yok"
    döndür [10, 20, 30]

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

değişken d1 = dizi_uret(doğru) olmazsa [1]
değişken d2 = dizi_uret(yanlış) olmazsa [9, 8]
d1.ekle(40)
yazdır(d1, d2)

değişken z1 = katman_a(12, 3)
değişken z2 = katman_a(12, 0)
yazdır(z1, z2)

değişken hata: tam32 = 5
değişken sonuç: tam32 = 10
yazdır(hata + sonuç)
"""
        rc_ref, out_ref, _ = calistir_referans(kod, dosya_adi="<test>")
        self.assertEqual(rc_ref, 0, f"Referans çalıştırması başarısız:\n{out_ref}")
        self.diferansiyel_sinav(kod, "k10_k11_asm_tam")

    def test_53_k10_k11_tuzaklar_ve_sozlesmesiz_cli_asm(self):
        """Tuzak çıktı eşliği (olmalı yalın/mesajlı, hata_al, değer_al) ve --hedef=asm --sözleşmesiz."""
        self.diferansiyel_sinav("# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı\n", "asm_k11_yalin")
        self.diferansiyel_sinav('# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı "Bölen sıfır olamaz"\n', "asm_k11_mesaj")
        self.diferansiyel_sinav(
            '# kip: sistem\nişlev f() Sonuç[tam32, metin] döndürür:\n    döndür 1\ndeğişken s = f()\nyazdır(s.hata_al())\n',
            "asm_k10_hata_al_tuzak",
        )
        self.diferansiyel_sinav(
            '# kip: sistem\nişlev f() Sonuç[tam32, metin] döndürür:\n    hata döndür "err"\ndeğişken s = f()\nyazdır(s.değer_al())\n',
            "asm_k10_deger_al_tuzak",
        )

        # --hedef=asm --sözleşmesiz CLI testi
        kod_soz = '# kip: sistem\ndeğişken x: tam32 = 0\nx > 0 olmalı "patlamamalı"\nyazdır("devam", x)\n'
        ana_py = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as td:
            bal_yolu = os.path.join(td, "soz.bal")
            bin_yolu = os.path.join(td, "soz_asm_bin")
            with open(bal_yolu, "w", encoding="utf-8") as f:
                f.write(kod_soz)
            p = subprocess.run(
                [sys.executable, ana_py, "derle", "--hedef=asm", "--sözleşmesiz", bal_yolu, "-o", bin_yolu],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(p.returncode, 0, f"CLI --hedef=asm --sözleşmesiz hatası:\n{p.stderr}\n{p.stdout}")
            r = subprocess.run([bin_yolu], capture_output=True, text=True, timeout=15)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout.strip(), "devam 0")

    def _uclu_motor_sinav(self, kod: str, mesaj: str = ""):
        """SistemYorumlayici == C11 (-Wall -Wextra -Werror) == x86-64 ASM birebir çıktı/tuzak eşliği."""
        from petek.c_arka_uc import c_uret, c_derleyici_bul
        rc_ref, out_ref, err_ref = calistir_referans(kod, dosya_adi="<uclu>")
        rc_asm, out_asm, err_asm = asm_derle_ve_calistir(kod, dosya_adi="<uclu>")

        c_src = c_uret(kod, dosya_adi="<uclu>")
        with tempfile.TemporaryDirectory() as td:
            c_yolu = os.path.join(td, "p.c")
            bin_c = os.path.join(td, "p_c")
            with open(c_yolu, "w", encoding="utf-8") as f:
                f.write(c_src)
            cc = c_derleyici_bul() or "gcc"
            cp = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", c_yolu, "-o", bin_c, "-lm"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp.returncode, 0, f"C11 -Wall -Wextra -Werror hatası [{mesaj}]:\n{cp.stderr or cp.stdout}")
            r_c = subprocess.run([bin_c], capture_output=True, text=True, timeout=30)
            rc_c, out_c, err_c = r_c.returncode, r_c.stdout, r_c.stderr

        if rc_ref == 0:
            self.assertEqual(rc_c, 0, f"C11 başarısız [{mesaj}]:\n{out_c}")
            self.assertEqual(rc_asm, 0, f"ASM başarısız [{mesaj}]:\n{out_asm}\n{err_asm}")
            self.assertEqual(out_c.strip(), out_ref.strip(), f"C11 != REF [{mesaj}]")
            self.assertEqual(out_asm.strip(), out_ref.strip(), f"ASM != REF [{mesaj}]")
        else:
            self.assertEqual(rc_c, 1, f"C11 çıkış kodu 1 olmalıydı [{mesaj}]")
            self.assertEqual(rc_asm, 1, f"ASM çıkış kodu 1 olmalıydı [{mesaj}]")
            ref_t = ansi_temizle(out_ref).strip()
            self.assertEqual(ansi_temizle(out_c).strip(), ref_t, f"C11 tuzak öncesi çıktı != REF [{mesaj}]")
            self.assertEqual(ansi_temizle(out_asm).strip(), ref_t, f"ASM tuzak öncesi çıktı != REF [{mesaj}]")
            ref_h = ansi_temizle(err_ref).strip()
            self.assertEqual(ansi_temizle(err_c).strip(), ref_h, f"C11 tuzak != REF [{mesaj}]")
            self.assertEqual(ansi_temizle(err_asm).strip(), ref_h, f"ASM tuzak != REF [{mesaj}]")

    def test_54_uzaklik_yapisal_ve_uclu_eslik_asm(self):
        """0-tabanlı uzaklık: ASM'de dec olmadan cmp+jae ve _p_tuzak_uzaklik + üçlü motor okuma/yazma/tuzak eşliği."""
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
        asm_src = asm_kod_uret(kod, dosya_adi="<uclu>")
        self.assertIn("_p_tuzak_uzaklik", asm_src)
        # 0-tabanlı uzaklık bloğunda 'dec' olmadan doğrudan 'cmp  rcx, rdx' + 'jae' doğrulaması
        uzk_blok = re.search(
            r"# \[Petek x86-64\][^\n]*0-tabanlı[^\n]*uzaklı[^\n]*\n(.*?)\n    jae  \.L_uzk_tuzak_",
            asm_src,
            re.DOTALL,
        )
        self.assertIsNotNone(uzk_blok, "0-tabanlı uzaklık tek-dallanma bloğu ASM'de bulunamadı.")
        self.assertIn("cmp  rcx, rdx", uzk_blok.group(1))
        self.assertNotIn("dec", uzk_blok.group(1))

        self._uclu_motor_sinav(kod, "uclu_uzaklik_okuma_yazma")
        self._uclu_motor_sinav("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: -1])\n", "uclu_uzaklik_neg_sabit")
        self._uclu_motor_sinav("# kip: sistem\ndeğişken a: 3 tam32 = [1, 2, 3]\nyazdır(a[uzaklık: 3])\n", "uclu_uzaklik_ust_sabit")
        self._uclu_motor_sinav("# kip: sistem\ndeğişken a: tam32 dizisi = [1, 2]\na[uzaklık: 2] = 9\n", "uclu_uzaklik_ust_dizi_yaz")
        self._uclu_motor_sinav('# kip: sistem\ndeğişken b: kesit doğal8 = "AB".baytlar()\nyazdır(b[uzaklık: 2])\n', "uclu_uzaklik_ust_kesit")

    def test_55_sikisik_kalip_ve_bayt_boyutu_uclu_eslik_asm(self):
        """sıkışık kalıp (7 vs 12 bayt, DosyaBaşlığı = 12 bayt) ve 1B/2B/4B/8B okuma/yazma üçlü motor eşliği."""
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

sıkışık kalıp DarIsaretli:
    kucuk8: tam8 = -10
    kucuk16: tam16 = -2000
    buyuk64: tam64 = 123456789012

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

değişken di = DarIsaretli(-5, -1000, -9000000000)
di.kucuk8 -= 3
di.kucuk16 += 250

yazdır(bayt_boyutu(SikisikPaket), bayt_boyutu(NormalPaket), bayt_boyutu(DosyaBaşlığı), bayt_boyutu(DarIsaretli))
yazdır(bayt_boyutu(p), h.bayt_boyutu(), bayt_boyutu(4 bayt), bayt_boyutu(bayt), bayt_boyutu(tam32))
yazdır(p, p2)
yazdır(h)
yazdır(di.kucuk8, di.kucuk16, di.buyuk64)
yazdır(p.a, p.b, p.c, h.sihir[uzaklık: 0], h.sihir[uzaklık: 3], h.surum, h.bayraklar, h.boyut)
"""
        self._uclu_motor_sinav(kod, "uclu_sikisik_kalip_bayt_boyutu")

    def test_56_birakilinca_suresince_uclu_eslik_asm(self):
        """bırakılınca() LIFO, süresince, kır/devam/döndür/hata döndür/olmazsa döndür ve döndür k sahiplik üçlü eşliği."""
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

işlev bolge_ici_sonuc(ok: mantık) Sonuç[tam64, tam64] döndürür:
    Bölge() süresince b:
        değişken g: tam64 dizisi = [11, 22, 33]
        değil ok ise hata döndür g[uzaklık: 0]
        döndür g[uzaklık: 2]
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
değişken r4 = bolge_ici_sonuc(doğru)
değişken r5 = bolge_ici_sonuc(yanlış)
yazdır(r1, r2, r3, r4, r5)
"""
        self._uclu_motor_sinav(kod, "uclu_raii_birakilinca_suresince")

    def test_57_bolge_ayirici_1000_dongu_uclu_eslik_asm(self):
        """Bölge() + b.sıfırla() + b.kullanılan() + b.aktif_mi() + 1200 döngü üçlü motor eşliği."""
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
# Taşma bloğu (>64KB) geri sarma testi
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
        asm_src = asm_kod_uret(kod, dosya_adi="<uclu>")
        self.assertIn("_p_bolge_ac", asm_src)
        self.assertIn("_p_bolge_sifirla", asm_src)
        self.assertIn("_p_bolge_kapat", asm_src)
        self._uclu_motor_sinav(kod, "uclu_bolge_1200_dongu")

    def test_58_geriye_uyumluluk_uclu_eslik_asm(self):
        kod = """# kip: sistem
değişken uzaklık: tam32 = 1
değişken sıkışık: mantık = doğru
değişken süresince: tam32 = 2
değişken bırakılınca: tam32 = 3
değişken açık: mantık = doğru
açık = yanlış
yazdır(uzaklık, sıkışık, süresince, bırakılınca, açık)
"""
        self._uclu_motor_sinav(kod, "uclu_geriye_uyumluluk")

    def test_59_sozluk_karma_tablo_uclu_eslik_ve_tuzaklar_asm(self):
        """sözlük[A, D] tüm işlemleri, yeniden karmalama, Bölge içi kullanım ve AnahtarHatasi üçlü motor eşliği."""
        kod = """# kip: sistem
kalıp Nokta:
    x: tam32
    y: tam32

işlev ekle_soz(s: değişir sözlük[metin, tam32], k: metin, v: tam32):
    s[k] = v

değişken s: sözlük[metin, tam32] = {"elma": 10, "armut": 20}
s["muz"] = 30
s["elma"] += 5
s["armut"] -= 3
s["muz"] *= 2
s["muz"] //= 5
s["muz"] %= 7
ekle_soz(s, "kiraz", 40)
yazdır(s, metin(s), s.uzunluk(), "elma" s içinde, "yok" s içinde)
yazdır(s.al("armut") boşsa 0, s.al("yok") boşsa -1)
yazdır(s.sil("armut"), s.sil("yok"), s.anahtarlar(), s.değerler())
değişken k_s: sözlük[metin, tam32] = s.kopya()
k_s["elma"] = 888
yazdır(s["elma"], k_s["elma"])
s içinde her k için:
    yazdır("K:" + k)
s içinden her k, v için:
    yazdır("KV:" + k + ":" + metin(v))
s.temizlen()
yazdır(s, s.uzunluk(), s.boş_mu())

değişken num: sözlük[tam64, metin] = {}
1 .. 35 arası her i için:
    num[i] = "v" + metin(i)
1 .. 15 arası her i için:
    num.sil(i * 2)
yazdır(num.uzunluk(), num[1], num[35], 4 num içinde, 5 num içinde)

Bölge() süresince b:
    değişken noktalar: sözlük[metin, Nokta] = {"p": Nokta(5, 6)}
    yazdır(noktalar, noktalar.al("p") boşsa Nokta(0, 0), noktalar.al("yok") boşsa Nokta(1, 1))
"""
        asm_src = asm_kod_uret(kod, dosya_adi="<uclu>")
        self.assertIn("_p_fnv1a_bytes", asm_src)
        self.assertIn("_p_sozluk_koy_slot", asm_src)
        self.assertIn("_p_sozluk_rehash", asm_src)
        self._uclu_motor_sinav(kod, "uclu_sozluk_karma_tablo")

        for ad, tkod in [
            ("uclu_sozluk_tuzak_metin", '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\nyazdır(s["yok"])\n'),
            ("uclu_sozluk_tuzak_tam", '# kip: sistem\ndeğişken s: sözlük[tam64, metin] = {1: "bir"}\nyazdır(s[42])\n'),
            ("uclu_sozluk_tuzak_bilesik", '# kip: sistem\ndeğişken s: sözlük[metin, tam32] = {"a": 1}\ns["b"] += 5\n'),
        ]:
            self._uclu_motor_sinav(tkod, ad)

    def test_60_modul_elmas_ve_gorunurluk_uclu_eslik_asm(self):
        """Çok dosyalı modül + elmas (tek başlatma) + değişir + Sonuç/olmazsa + sözlük üçlü motor eşliği."""
        import tempfile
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
            asm_src = asm_kod_uret(ana_kod, dosya_adi=ana_p)
            self.assertIn("pm_ortak__init:", asm_src)
            self.assertIn("pm_mat_kaydir:", asm_src)

            rc_ref, out_ref, _ = calistir_referans(ana_kod, dosya_adi=ana_p)
            rc_asm, out_asm, err_asm = asm_derle_ve_calistir(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_ref, 0)
            self.assertEqual(rc_asm, 0, f"ASM modül hatası: {err_asm}\n{out_asm}")
            self.assertEqual(out_asm.strip(), out_ref.strip())

            # C11 eşliği de doğrulanır
            from petek.c_arka_uc import c_uret, c_derleyici_bul
            cc = c_derleyici_bul()
            if cc:
                c_src = c_uret(ana_kod, dosya_adi=ana_p)
                c_p = os.path.join(td, "ana.c")
                b_p = os.path.join(td, "ana_c")
                with open(c_p, "w", encoding="utf-8") as f:
                    f.write(c_src)
                cp = subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", c_p, "-o", b_p, "-lm"], capture_output=True, text=True, timeout=60)
                self.assertEqual(cp.returncode, 0, cp.stderr)
                rp = subprocess.run([b_p], capture_output=True, text=True, timeout=30)
                self.assertEqual(rp.returncode, 0)
                self.assertEqual(rp.stdout.strip(), out_ref.strip())

    def test_61_genel_kaliplar_yigin_sikisik_uclu_eslik_asm(self):
        """PGÖ 0003 K8: Kutu[T], Cift[A, B], sıkışık kalıp SikisikCift[A, B] ve Yigin[T] üçlü motor eşliği."""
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

değişken kutular: Kutu[tam32] dizisi = [Kutu[tam32](1), Kutu[tam32](2)]
değişken b: belki Kutu[tam32] = boş
değişken s: sözlük[metin, Kutu[tam32]] = {"bir": Kutu[tam32](11)}

değişken yt: Yigin[tam32] = Yigin[tam32]()
yt.it(10)
yt.it(20)
yt.it(30)
değişken ym: Yigin[metin] = Yigin[metin]()
ym.it("bir")
ym.it("iki")

yazdır(k1, k1.oku(), k2, k3, k3.deger.deger)
yazdır(cf, sc.ilk, sc.ikinci, bayt_boyutu(SikisikCift[bayt, doğal32]), bayt_boyutu(sc))
yazdır(kutular[0].deger, (b boşsa Kutu[tam32](0)).deger, s["bir"].oku())
yazdır(yt.uzunluk(), yt.cek() boşsa -1, yt.cek() boşsa -1, yt.uzunluk())
yazdır(ym.uzunluk(), ym.cek() boşsa "", ym.cek() boşsa "", ym.cek() boşsa "yok")
"""
        asm_src = asm_kod_uret(kod, dosya_adi="<uclu>")
        self.assertIn("Kutu__tam32", asm_src)
        self.assertIn("Yigin__tam32", asm_src)
        self.assertIn("Yigin__metin", asm_src)
        self._uclu_motor_sinav(kod, "uclu_genel_kaliplar_yigin_sikisik")

    def test_62_genel_islevler_degisir_sonuc_ve_raii_uclu_eslik_asm(self):
        """PGÖ 0003 K8: Genel işlevler (açık/örtük çıkarım, değişir, kesit, Sonuç, özyineleme) + genel RAII üçlü eşlik."""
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

işlev iki_kez[T](x: T) T dizisi döndürür = [x.kopya(), x.kopya()]

işlev sec_genel[T](bayrak: mantık, a: T, b: T) T döndürür:
    bayrak ise a.kopya()
    değilse b.kopya()

değişken x: tam32 = 10
değişken y: tam32 = 20
takas_genel(x, y)
değişken m1: metin = "alfa"
değişken m2: metin = "beta"
takas_genel(m1, m2)

değişken d: tam32 dizisi = [11, 22, 33, 44]
değişken bos_d: tam32 dizisi = []

yazdır(kimlik[tam32](5), kimlik(42), kimlik[tam32 dizisi]([1, 2, 3]))
yazdır(x, y, m1, m2)
yazdır(ilk(d[1:3]) boşsa -1, guvenli_ilk(d[1:3]) olmazsa -1, guvenli_ilk(bos_d[:]) olmazsa -9)
yazdır(tekrarla_genel("a", 3), iki_kez(tam32(7)), sec_genel(doğru, "evet", "hayir"))

Kaynak[tam32]("k1", 100) süresince r1:
    Kaynak[metin]("k2", "iki") süresince r2:
        yazdır("ic:" + metin(r1.deger) + ":" + r2.deger)
"""
        self._uclu_motor_sinav(kod, "uclu_genel_islevler_degisir_sonuc_raii")

    def test_63_modul_genel_sablonlar_uclu_eslik_asm(self):
        """PGÖ 0003 K8: Modülden açık kalıp Yigin[T] ve açık işlev kimlik[T] üçlü motor eşliği."""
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
            rc_asm, out_asm, err_asm = asm_derle_ve_calistir(ana_kod, dosya_adi=ana_p)
            self.assertEqual(rc_ref, 0)
            self.assertEqual(rc_asm, 0, f"ASM modül genel hatası: {err_asm}\n{out_asm}")
            self.assertEqual(out_asm.strip(), out_ref.strip())

            from petek.c_arka_uc import c_uret, c_derleyici_bul
            cc = c_derleyici_bul()
            if cc:
                c_src = c_uret(ana_kod, dosya_adi=ana_p)
                c_p = os.path.join(td, "ana.c")
                b_p = os.path.join(td, "ana_c")
                b_s = os.path.join(td, "ana_san")
                with open(c_p, "w", encoding="utf-8") as f:
                    f.write(c_src)
                cp = subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", c_p, "-o", b_p, "-lm"], capture_output=True, text=True, timeout=60)
                self.assertEqual(cp.returncode, 0, cp.stderr)
                rp = subprocess.run([b_p], capture_output=True, text=True, timeout=30)
                self.assertEqual(rp.returncode, 0)
                self.assertEqual(rp.stdout.strip(), out_ref.strip())
                cps = subprocess.run([cc, "-std=c11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", c_p, "-o", b_s, "-lm"], capture_output=True, text=True, timeout=60)
                if cps.returncode == 0:
                    rps = subprocess.run([b_s], capture_output=True, text=True, timeout=30)
                    self.assertEqual(rps.returncode, 0)
                    self.assertEqual(rps.stderr, "")


    def test_64_ortuk_bu_metot_ve_kurucu_yikici_ve_golgeleme_uclu_eslik_asm(self):
        """Örtük 'bu'lu metot/kurucu ve açık 'bu'lu metotta yerellerin yıkıcısı çağrı bitince çalışır; kullanıcının
        tanımladığı 'uzunluk' yerleşiği gölgeler: yorumlayıcı == C11 == ASM."""
        kod = """# kip: sistem
kalıp Kaynak:
    ad: metin = ""
    işlev bırakılınca():
        yazdır("bırakıldı:", bu.ad)

kalıp Hesap:
    taban: tam32 = 0
    işlev kur(t: tam32):
        değişken k: Kaynak = Kaynak("kurucu içi")
        bu.taban = t
        yazdır("kurucu çalışıyor")
    işlev iş():
        değişken k: Kaynak = Kaynak("metot içi")
        yazdır("iş çalışıyor", bu.taban)
    işlev iş2(bu):
        değişken k: Kaynak = Kaynak("açık bu")
        yazdır("iş2 çalışıyor")

değişken h: Hesap = Hesap(10)
yazdır("kuruldu")
h.iş()
h.iş2()
yazdır("son")
"""
        self._uclu_motor_sinav(kod, "uclu_ortuk_bu_raii")
        _, out_ref, _ = calistir_referans(kod, dosya_adi="<uclu>")
        self.assertEqual(out_ref.splitlines()[:3], ["kurucu çalışıyor", "bırakıldı: kurucu içi", "kuruldu"])
        self._uclu_motor_sinav(
            "# kip: sistem\nişlev uzunluk(x: tam32) tam32 döndürür:\n    döndür x + 37\nyazdır(uzunluk(5))\n",
            "uclu_yerlesik_golgeleme",
        )

    def test_65_tam_coz_gercek_coz_tam_eslesme_asm(self):
        """tam_çöz/gerçek_çöz metnin tamamını ister (sondaki satır sonu dahil): yorumlayıcı == ASM."""
        self.diferansiyel_sinav(
            "# kip: sistem\n"
            "değişken a: belki tam64 = tam_çöz(\"42\\n\")\nyazdır(a boşsa -1)\n"
            "değişken b: belki gerçek = gerçek_çöz(\"2.5\\n\")\nyazdır(b boşsa -1.0)\n"
            "değişken c: belki tam64 = tam_çöz(\"-42\")\nyazdır(c boşsa 0)\n",
            "tam_coz_tam_eslesme",
        )

    def test_66_sistem_kipinde_kurucu_yalniz_kur_uclu_eslik_asm(self):
        """Sistem kipinde kurucu yalnız 'kur'dur; 'başlat' sıradan metottur ve 'kur' ile birlikte tanımlanabilir:
        yorumlayıcı == C11 == ASM (yorumlayıcı eskiden 'başlat'ı kurucu sayıyordu)."""
        kod = """# kip: sistem
kalıp Hesap:
    taban: tam32 = 0
    işlev başlat(t: tam32):
        bu.taban = t * 2
        yazdır("başlat çalıştı")
kalıp Sayac:
    n: tam32 = 0
    işlev kur(n: tam32):
        bu.n = n
    işlev başlat():
        bu.n = bu.n + 100
değişken h: Hesap = Hesap(10)
yazdır(h.taban)
h.başlat(4)
yazdır(h.taban)
değişken s: Sayac = Sayac(5)
yazdır(s.n)
s.başlat()
yazdır(s.n)
"""
        self._uclu_motor_sinav(kod, "uclu_kurucu_yalniz_kur")
        _, out_ref, _ = calistir_referans(kod, dosya_adi="<uclu>")
        self.assertEqual(out_ref.splitlines(), ["10", "başlat çalıştı", "8", "5", "105"])

    def test_67_yeni_sistem_yerlesikleri_asm_hedefinde_reddedilir(self):
        """Dondurulmuş asm hedefi yeni dosya/klasör/süreç/komut yerleşiklerini açıkça reddeder."""
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        cagrilar = (
            'dosya_bayt_oku("a")',
            'dosya_bayt_yaz("a", [1])',
            'bayttan_metin([65])',
            'klasör_listele(".")',
            'klasör_oluştur("a")',
            'dosya_bilgisi("a")',
            'dosya_kopyala("a", "b")',
            'dosya_taşı("a", "b")',
            'sembolik_bağ_oluştur("a", "b")',
            'sembolik_bağ_oku("a")',
            'argümanlar()',
            'ortam_al("PATH")',
            'çıkış(0)',
            'hata_yaz("x")',
            'komut_çalıştır(["true"])',
            'süreç_başlat(["true"])',
            'süreç_yaz(1, "a")',
            'süreç_oku(1)',
            'süreç_girdiyi_kapat(1)',
            'süreç_bitir(1)',
            'http_dinle(0)',
            'http_bekle(1)',
            'http_başlık(1, "a")',
            'http_gövde(1)',
            'http_yanıt_başlığı(1, "a", "b")',
            'http_yanıtla(1, 200)',
            'http_dosya_gönder(1, "a")',
            'http_kapat(1)',
        )
        with tempfile.TemporaryDirectory(prefix="petek_asm_red_") as td:
            for i, cagri in enumerate(cagrilar):
                yol = os.path.join(td, f"s_{i}.bal")
                with open(yol, "w", encoding="utf-8") as fh:
                    fh.write(f"# kip: sistem\n{cagri}\n")
                r = subprocess.run(
                    [sys.executable, ana, "derle", "--hedef=asm", yol],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
                )
                self.assertNotEqual(r.returncode, 0, cagri)
                birlesik = r.stdout + r.stderr
                self.assertIn("desteklenmiyor", birlesik, f"{cagri}: {birlesik}")


if __name__ == "__main__":
    unittest.main()
