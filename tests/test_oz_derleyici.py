"""
Petek Programlama Dili - Kendi Kendini Barındırma Turnusolü Test Paketi (test_oz_derleyici.py)

PGÖ 0002 Aşama G / T11 gereksinimlerini sınar:
- oz_derleyici/{tur,belirtec,ana}.bal dosyalarının 'petek denetle' (denetle_kaynak) ile 0 hata vermesi
- oz_derleyici/ana.bal çıktısının üç motorda (SistemYorumlayici == C11 -Wall -Wextra -Werror -fsanitize=address,undefined == x86-64 Assembly) bayt bayt birebir aynı olması
- Doğrudan x86-64 Assembly ile derlenen öz-sözcük çözümleyici ikilisinin ornekler/{01_merhaba,03_kosullar,14_sistem_kipi}.bal ile oz_derleyici/{tur,belirtec}.bal dosyalarının KENDİ KAYNAK KODUNU hatasız çözümleyip Python SozcukCozumleyici ile tutarlı belirteç sayıları üretmesi
- Kapanmamış metin değişmezi ve geçersiz girintide 'Sonuç' + 'olmazsa' hata mesajlarının üç motorda birebir aynı olması
- CLI 'python3 ana.py derle --hedef=asm oz_derleyici/ana.bal -o <tmp_bin>' uçtan uca yerel ELF ikili testi
- Öz-barındırma sırasında bulunan derleyici köşe düzeltmelerinin (kip_belirle metin içi '# kip:', SistemYorumlayici karakterler->doğal32, C11 karakter dizisi->kesit karakter) gerileme testleri
"""

import io
import os
import sys
import tempfile
import unittest
import subprocess
from collections import Counter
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

from petek.belirtec import SozcukCozumleyici, BelirtecTuru, kip_belirle
from petek.denetle import denetle_kaynak, sistem_kipi_calistirma_oncesi_denetle
from petek.yorumlayici import SistemYorumlayici
from petek.c_arka_uc import c_uret, c_derleyici_bul
from petek.asm_arka_uc import asm_araclari_bul, asm_kod_uret, asm_derle, asm_derle_ve_calistir
from petek.hata import PetekHatasi, SozcukHatasi

KOK_DIZIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OZ_DIZIN = os.path.join(KOK_DIZIN, "oz_derleyici")

AS_YOL, BAGLAYICI_YOL = asm_araclari_bul()
ASM_HAZIR = (AS_YOL is not None) and (BAGLAYICI_YOL is not None)
C_DERLEYICI = c_derleyici_bul()

# Öz-sözcük çözümleyicinin birinci sınıf anahtar kelime olarak tanıdığı sistem kipi bağlamsal kelimeleri
SISTEM_BAGLAMSAL_ANAHTARLAR = {"ACIK", "SIKISIK", "HATA", "OLMALI", "OLMAZSA", "SURESINCE"}

ISLEC_VE_NOKTALAMA_TURLERI = {
    "ARTI", "EKSI", "CARPI", "BOLU", "TAM_BOLU", "MOD", "US",
    "ATAMA", "ARTI_ATAMA", "EKSI_ATAMA", "CARPI_ATAMA", "BOLU_ATAMA", "TAM_BOLU_ATAMA", "MOD_ATAMA", "US_ATAMA",
    "ESIT", "ESIT_DEGIL", "KUCUK", "KUCUK_ESIT", "BUYUK", "BUYUK_ESIT",
    "SOL_PARANTEZ", "SAG_PARANTEZ", "SOL_KOSELI", "SAG_KOSELI", "SOL_SUSLU", "SAG_SUSLU",
    "VIRGUL", "IKI_NOKTA", "ARALIK", "NOKTA_NOKTA", "NOKTA", "OK", "BORU", "KISA_ISLEV",
}

OZEL_AKIS_TURLERI = {"GIRINTI", "CIKINTI", "YENI_SATIR", "DOSYA_SONU"}
DEGER_TURLERI = {"SAYI", "METIN", "TANIMLAYICI"}


def _calistir_referans(kod: str, dosya_adi: str):
    engellendi, cikti_denetim, rc_denetim, ast = sistem_kipi_calistirma_oncesi_denetle(
        kod, dosya_adi=dosya_adi, hizli=False, ast_ver=True
    )
    if engellendi:
        return rc_denetim, cikti_denetim, ""

    f_out = io.StringIO()
    f_err = io.StringIO()
    with redirect_stdout(f_out), redirect_stderr(f_err):
        try:
            y = SistemYorumlayici(dosya_adi=dosya_adi, kaynak_kod=kod)
            y.yorumla(ast)
            return 0, f_out.getvalue(), ""
        except PetekHatasi as ph:
            print(ph.bicimlendir())
            return 1, f_out.getvalue(), str(ph)
        except Exception as e:
            return 1, f_out.getvalue(), str(e)


def _calistir_c11_siki(kod: str, dosya_adi: str):
    """C11 kodunu -Wall -Wextra -Werror ve ASan/UBSan ile derleyip çalıştırır."""
    c_src = c_uret(kod, dosya_adi=dosya_adi)
    cc = C_DERLEYICI or "gcc"
    with tempfile.TemporaryDirectory(prefix="petek_oz_c_") as td:
        c_yolu = os.path.join(td, "oz.c")
        bin_w = os.path.join(td, "oz_w")
        bin_san = os.path.join(td, "oz_san")
        with open(c_yolu, "w", encoding="utf-8") as f:
            f.write(c_src)

        cp_w = subprocess.run(
            [cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off", "-fno-fast-math", c_yolu, "-o", bin_w, "-lm"],
            capture_output=True, text=True, timeout=60,
        )
        if cp_w.returncode != 0:
            raise AssertionError(f"C11 -Wall -Wextra -Werror derleme hatası:\n{cp_w.stderr or cp_w.stdout}")
        r_w = subprocess.run([bin_w], capture_output=True, text=True, timeout=30)

        cp_s = subprocess.run(
            [cc, "-std=c11", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", c_yolu, "-o", bin_san, "-lm"],
            capture_output=True, text=True, timeout=60,
        )
        if cp_s.returncode == 0:
            r_s = subprocess.run([bin_san], capture_output=True, text=True, timeout=30)
            if r_s.returncode != r_w.returncode or r_s.stderr:
                raise AssertionError(f"ASan/UBSan hatası (rc={r_s.returncode}):\n{r_s.stderr}\n{r_s.stdout}")
            if r_s.stdout != r_w.stdout:
                raise AssertionError("ASan/UBSan çıktısı -O2 çıktısıyla uyuşmuyor.")

        return r_w.returncode, r_w.stdout, r_w.stderr


def _kategori_sayilari(tur_listesi):
    """Belirteç tür listesini anahtar_kelime/tanimlayici/sayi/metin/islec/girinti/cikinti/yeni_satir/dosya_sonu olarak sayar."""
    c = Counter(tur_listesi)
    sayilar = {
        "sayi": c["SAYI"],
        "metin": c["METIN"],
        "tanimlayici": c["TANIMLAYICI"],
        "girinti": c["GIRINTI"],
        "cikinti": c["CIKINTI"],
        "yeni_satir": c["YENI_SATIR"],
        "dosya_sonu": c["DOSYA_SONU"],
        "islec": sum(v for k, v in c.items() if k in ISLEC_VE_NOKTALAMA_TURLERI),
        "anahtar_kelime": sum(
            v for k, v in c.items()
            if k not in DEGER_TURLERI and k not in ISLEC_VE_NOKTALAMA_TURLERI and k not in OZEL_AKIS_TURLERI
        ),
        "sistem_baglamsal": sum(c[k] for k in SISTEM_BAGLAMSAL_ANAHTARLAR),
        "toplam": len(tur_listesi),
    }
    return sayilar


class TestOzDerleyiciDenetimVeUcluMotor(unittest.TestCase):
    """oz_derleyici/ modüllerinin statik denetimi, üçlü motor denkliği ve hata kanalı testleri."""

    def test_01_tum_moduller_denetle_sifir_hata(self):
        for ad in ("tur.bal", "belirtec.bal", "ana.bal"):
            yol = os.path.join(OZ_DIZIN, ad)
            self.assertTrue(os.path.isfile(yol), f"Dosya eksik: {yol}")
            with open(yol, "r", encoding="utf-8") as f:
                kaynak = f.read()
            with self.subTest(dosya=ad):
                hatalar, _notlar, ast = denetle_kaynak(kaynak, dosya_adi=yol, ast_dondur=True)
                self.assertEqual(
                    hatalar,
                    [],
                    f"oz_derleyici/{ad} denetim hatası verdi:\n" + "\n".join(h.bicimlendir() for h in hatalar),
                )
                self.assertIsNotNone(ast)

    @unittest.skipUnless(ASM_HAZIR and C_DERLEYICI is not None, "ASM araçları veya C derleyicisi bulunamadı.")
    def test_02_ana_bal_uclu_motor_bayt_bayt_eslik(self):
        ana_yolu = os.path.join(OZ_DIZIN, "ana.bal")
        with open(ana_yolu, "r", encoding="utf-8") as f:
            ana_kod = f.read()

        # ASM kodunun doğrudan üretildiğini doğrula (genel Yigin[tam32], modül önekleri, Bölge)
        asm_src = asm_kod_uret(ana_kod, dosya_adi=ana_yolu)
        self.assertIn(".intel_syntax noprefix", asm_src)
        self.assertIn("Yigin__tam32", asm_src)
        self.assertIn("pm_belirtec_cozumle:", asm_src)
        self.assertIn("_p_bolge_ac", asm_src)

        rc_ref, out_ref, err_ref = _calistir_referans(ana_kod, dosya_adi=ana_yolu)
        self.assertEqual(rc_ref, 0, f"SistemYorumlayici hatası:\n{out_ref}\n{err_ref}")

        rc_c, out_c, err_c = _calistir_c11_siki(ana_kod, dosya_adi=ana_yolu)
        self.assertEqual(rc_c, 0, f"C11 çalıştırma hatası:\n{out_c}\n{err_c}")

        rc_asm, out_asm, err_asm = asm_derle_ve_calistir(ana_kod, dosya_adi=ana_yolu)
        self.assertEqual(rc_asm, 0, f"ASM çalıştırma hatası:\n{out_asm}\n{err_asm}")

        # Bayt bayt birebir eşlik
        self.assertEqual(out_c.encode("utf-8"), out_ref.encode("utf-8"), f"C11 != REF\n--- C11:\n{out_c}\n--- REF:\n{out_ref}")
        self.assertEqual(out_asm.encode("utf-8"), out_ref.encode("utf-8"), f"ASM != REF\n--- ASM:\n{out_asm}\n--- REF:\n{out_ref}")

        # Beklenen temel çıktılar doğrulaması
        self.assertIn("SISTEM|kip=sistem|", out_ref)
        self.assertIn("EGITIM|kip=eğitim|", out_ref)
        self.assertIn("HATA_METIN|kip=sistem|hata=Kapatılmamış metin değişmezi", out_ref)
        self.assertIn("HATA_GIRINTI|kip=sistem|hata=Hatalı girinti seviyesi", out_ref)
        self.assertIn("BOLGE|aktif=doğru|kullanildi=doğru", out_ref)

    @unittest.skipUnless(ASM_HAZIR and C_DERLEYICI is not None, "ASM araçları veya C derleyicisi bulunamadı.")
    def test_03_hata_kanali_kapanmamis_metin_ve_bozuk_girinti_uclu_eslik(self):
        test_kod = r'''# kip: sistem
kullan "tur" olarak t
kullan "belirtec" olarak b

işlev hata_mesaji_al(kaynak: metin) metin döndürür:
    değişken toks: t.Belirtec dizisi = b.cozumle(kaynak) olmazsa e => [t.Belirtec("HATA", e, 1, 1)]
    eğer uzunluk(toks) > 0 ise:
        döndür toks[uzaklık: 0].ozet()
    döndür "BOS"

yazdır("M1|" + hata_mesaji_al("değişken s = \"kapanmamis"))
yazdır("M2|" + hata_mesaji_al("değişken s = 'tek_tirnak_acik"))
yazdır("G1|" + hata_mesaji_al("eğer doğru ise:\n    yazdır(1)\n  yazdır(2)\n"))
yazdır("A1|" + hata_mesaji_al("değişken x = 1 .. 10\ndeğişken y = 3.14\n"))
'''
        sanal_yol = os.path.join(OZ_DIZIN, "<hata_test>")
        rc_ref, out_ref, err_ref = _calistir_referans(test_kod, dosya_adi=sanal_yol)
        rc_c, out_c, err_c = _calistir_c11_siki(test_kod, dosya_adi=sanal_yol)
        rc_asm, out_asm, err_asm = asm_derle_ve_calistir(test_kod, dosya_adi=sanal_yol)

        self.assertEqual(rc_ref, 0, f"REF hata: {out_ref}\n{err_ref}")
        self.assertEqual(rc_c, 0, f"C11 hata: {out_c}\n{err_c}")
        self.assertEqual(rc_asm, 0, f"ASM hata: {out_asm}\n{err_asm}")
        self.assertEqual(out_c, out_ref)
        self.assertEqual(out_asm, out_ref)

        self.assertIn("M1|HATA(Kapatılmamış metin değişmezi", out_ref)
        self.assertIn("M2|HATA(Kapatılmamış metin değişmezi", out_ref)
        self.assertIn("G1|HATA(Hatalı girinti seviyesi (2 boşluk, satır 3))", out_ref)
        self.assertIn("A1|DEGISKEN(değişken)@1:1", out_ref)

    @unittest.skipUnless(ASM_HAZIR, "ASM araçları bulunamadı.")
    def test_04_kendi_kendini_cozumleme_self_lexing_x86_64_asm(self):
        """Doğrudan x86-64 Assembly ile derlenen öz-sözcük çözümleyici hem örnekleri hem kendi kaynak kodunu çözer."""
        surucu_kod = """# kip: sistem
kullan "tur" olarak t
kullan "belirtec" olarak b

Bölge() süresince bolge:
    değişken satir_sayisi: tam64 = tam64(girdi())
    değişken kaynak: metin = ""
    değişken s: tam64 = 0
    iken s < satir_sayisi:
        değişken satir_metni: metin = girdi()
        kaynak = kaynak + satir_metni + "\\n"
        s += 1
    yazdır("KIP=" + t.kip_tespit_et(kaynak))
    değişken r = b.cozumle(kaynak)
    eğer r.hatalı_mı() ise:
        yazdır("HATA=" + r.hata_al())
    değilse:
        değişken toks: t.Belirtec dizisi = r olmazsa []
        değişken i: tam64 = 0
        değişken n: tam64 = uzunluk(toks)
        yazdır("TOPLAM=" + metin(n))
        iken i < n:
            değişken tok: t.Belirtec = toks[uzaklık: i].kopya()
            yazdır("TOK|" + tok.tur + "|" + metin(tok.satir) + "|" + metin(tok.sutun))
            i += 1
"""
        hedefler = [
            ("ornekler/01_merhaba.bal", "eğitim", True),
            ("ornekler/03_kosullar.bal", "eğitim", True),
            ("ornekler/14_sistem_kipi.bal", "sistem", True),
            ("oz_derleyici/tur.bal", "sistem", False),
            ("oz_derleyici/belirtec.bal", "sistem", False),
        ]

        with tempfile.TemporaryDirectory(prefix="petek_self_lex_") as td:
            bin_yolu = os.path.join(td, "oz_lexer_x86_64")
            asm_derle(surucu_kod, cikti_yolu=bin_yolu, dosya_adi=os.path.join(OZ_DIZIN, "<self_lex>"))
            self.assertTrue(os.path.isfile(bin_yolu))

            for goreli_yol, beklenen_kip, birebir_anahtar in hedefler:
                tam_yol = os.path.join(KOK_DIZIN, goreli_yol)
                with open(tam_yol, "r", encoding="utf-8") as f:
                    kaynak = f.read()

                satirlar = kaynak.splitlines()
                stdin_veri = f"{len(satirlar)}\n" + "\n".join(satirlar) + "\n"

                with self.subTest(dosya=goreli_yol):
                    rp = subprocess.run([bin_yolu], input=stdin_veri, capture_output=True, text=True, timeout=30)
                    self.assertEqual(rp.returncode, 0, f"{goreli_yol} çalıştırma hatası:\n{rp.stderr}\n{rp.stdout}")

                    cikti_satirlari = rp.stdout.splitlines()
                    self.assertGreaterEqual(len(cikti_satirlari), 2)
                    self.assertEqual(cikti_satirlari[0], f"KIP={beklenen_kip}")
                    self.assertFalse(cikti_satirlari[1].startswith("HATA="), f"Öz-çözümleyici hatası: {cikti_satirlari[1]}")

                    oz_turler = [satir.split("|")[1] for satir in cikti_satirlari[2:]]
                    py_toks = SozcukCozumleyici(kaynak, dosya_adi=tam_yol).belirtecleri_al()
                    py_turler = [tok.tur.name for tok in py_toks]

                    oz_s = _kategori_sayilari(oz_turler)
                    py_s = _kategori_sayilari(py_turler)

                    # Toplam belirteç, sayı, metin, işleç, girinti, çıkıntı, yeni satır ve dosya sonu birebir eşit!
                    for alan in ("toplam", "sayi", "metin", "islec", "girinti", "cikinti", "yeni_satir", "dosya_sonu"):
                        self.assertEqual(
                            oz_s[alan], py_s[alan],
                            f"{goreli_yol} '{alan}' sayısı uyuşmuyor: oz={oz_s[alan]} != py={py_s[alan]}",
                        )

                    # Kelime (anahtar_kelime + tanimlayici) toplamı birebir eşit!
                    self.assertEqual(
                        oz_s["anahtar_kelime"] + oz_s["tanimlayici"],
                        py_s["anahtar_kelime"] + py_s["tanimlayici"],
                        f"{goreli_yol} toplam kelime belirteci sayısı uyuşmuyor.",
                    )

                    if birebir_anahtar:
                        self.assertEqual(oz_s["anahtar_kelime"], py_s["anahtar_kelime"])
                        self.assertEqual(oz_s["tanimlayici"], py_s["tanimlayici"])
                    else:
                        # Sistem kipinin 6 bağlamsal anahtar kelimesi (açık/sıkışık/hata/olmalı/olmazsa/süresince)
                        # öz-çözümleyicide anahtar kelime, Python belirtec.py'de TANIMLAYICI olarak sayılır.
                        self.assertEqual(oz_s["anahtar_kelime"], py_s["anahtar_kelime"] + oz_s["sistem_baglamsal"])
                        self.assertEqual(oz_s["tanimlayici"] + oz_s["sistem_baglamsal"], py_s["tanimlayici"])

    @unittest.skipUnless(ASM_HAZIR, "ASM araçları bulunamadı.")
    def test_05_islevsel_ozellikler_aralik_islecler_kacis_ve_turkce(self):
        """'1 .. 10', '3.14', tüm çok/tek karakterli işleçler, kaçış dizileri ve Türkçe harfler doğrulaması."""
        test_kod = r'''# kip: sistem
kullan "tur" olarak t
kullan "belirtec" olarak b

değişken ornek: metin = "1 .. 10 3.14 == != <= >= += -= *= /= //= %= **= // -> => + - * / % ** = < > ( ) [ ] { } : , . ğüşıöçĞÜŞİÖÇ _ad \"a\\nb\\tc\\\"\\\\\" 'tek'\n"
değişken toks: t.Belirtec dizisi = b.cozumle(ornek) olmazsa []
değişken turler: metin = ""
değişken i: tam64 = 0
iken i < uzunluk(toks):
    eğer i > 0 ise:
        turler = turler + ","
    turler = turler + toks[uzaklık: i].tur
    i += 1
yazdır(turler)
'''
        sanal_yol = os.path.join(OZ_DIZIN, "<islec_test>")
        rc_ref, out_ref, _ = _calistir_referans(test_kod, dosya_adi=sanal_yol)
        rc_asm, out_asm, err_asm = asm_derle_ve_calistir(test_kod, dosya_adi=sanal_yol)
        self.assertEqual(rc_ref, 0)
        self.assertEqual(rc_asm, 0, err_asm)
        self.assertEqual(out_asm, out_ref)

        beklenen = (
            "SAYI,ARALIK,SAYI,SAYI,"
            "ESIT,ESIT_DEGIL,KUCUK_ESIT,BUYUK_ESIT,"
            "ARTI_ATAMA,EKSI_ATAMA,CARPI_ATAMA,BOLU_ATAMA,TAM_BOLU_ATAMA,MOD_ATAMA,US_ATAMA,"
            "TAM_BOLU,OK,KISA_ISLEV,"
            "ARTI,EKSI,CARPI,BOLU,MOD,US,ATAMA,KUCUK,BUYUK,"
            "SOL_PARANTEZ,SAG_PARANTEZ,SOL_KOSELI,SAG_KOSELI,SOL_SUSLU,SAG_SUSLU,"
            "IKI_NOKTA,VIRGUL,NOKTA,"
            "TANIMLAYICI,TANIMLAYICI,METIN,METIN,YENI_SATIR,DOSYA_SONU"
        )
        self.assertEqual(out_asm.strip(), beklenen)

    def test_08_satir_basi_parantez_ve_noktali_virgul_girintisi(self):
        """Satır başında '(' / '[' ile başlayan deyim blok dışına çıkar (ÇIKINTI) ya da blok açar (GİRİNTİ);
        girintili satırda ';' sonrası sahte GİRİNTİ üretilmez. Öz-sözcük çözümleyicinin yapı belirteçleri Python
        SozcukCozumleyici ile birebir aynıdır."""
        import json
        from petek.belirtec import SozcukCozumleyici
        kaynak = ("eğer yanlış ise\n    yazdır(1); yazdır(2)\n(1 + 2) -> yazdır()\n"
                  "eğer doğru ise\n    [1, 2] -> yazdır()\nyazdır(3)\n")
        yapi = ("GIRINTI", "CIKINTI", "YENI_SATIR", "DOSYA_SONU")
        python_yapi = ",".join(b.tur.name for b in SozcukCozumleyici(kaynak).belirtecleri_al() if b.tur.name in yapi)
        test_kod = (
            '# kip: sistem\nkullan "tur" olarak t\nkullan "belirtec" olarak b\n'
            f'değişken ornek: metin = {json.dumps(kaynak, ensure_ascii=False)}\n'
            'değişken toks: t.Belirtec dizisi = b.cozumle(ornek) olmazsa []\n'
            'değişken turler: metin = ""\ndeğişken i: tam64 = 0\n'
            'iken i < uzunluk(toks):\n'
            '    değişken tur: metin = toks[uzaklık: i].tur\n'
            '    eğer tur == "GIRINTI" veya tur == "CIKINTI" veya tur == "YENI_SATIR" veya tur == "DOSYA_SONU" ise:\n'
            '        eğer turler != "" ise:\n            turler = turler + ","\n'
            '        turler = turler + tur\n'
            '    i += 1\nyazdır(turler)\n'
        )
        rc, cikti, hata = _calistir_referans(test_kod, dosya_adi=os.path.join(OZ_DIZIN, "<girinti_test>"))
        self.assertEqual(rc, 0, hata)
        self.assertEqual(cikti.strip(), python_yapi)
        self.assertEqual(python_yapi.count("GIRINTI"), 2)

    def test_09_rakam_ayraci(self):
        """Rakam ayracı (1_000_000): öz-sözcük çözümleyici '_' işaretini değere katmadan tek SAYI belirteci üretir."""
        test_kod = (
            '# kip: sistem\nkullan "tur" olarak t\nkullan "belirtec" olarak b\n'
            'değişken ornek: metin = "1_000 3.141_5 x_1 7\\n"\n'
            'değişken toks: t.Belirtec dizisi = b.cozumle(ornek) olmazsa []\n'
            'değişken cikti: metin = ""\ndeğişken i: tam64 = 0\n'
            'iken i < uzunluk(toks):\n'
            '    cikti = cikti + toks[uzaklık: i].tur + ":" + toks[uzaklık: i].deger + " "\n'
            '    i += 1\nyazdır(cikti)\n'
        )
        rc, cikti, hata = _calistir_referans(test_kod, dosya_adi=os.path.join(OZ_DIZIN, "<ayrac_test>"))
        self.assertEqual(rc, 0, hata)
        self.assertTrue(cikti.startswith("SAYI:1000 SAYI:3.1415 TANIMLAYICI:x_1 SAYI:7 "), cikti)

    @unittest.skipUnless(ASM_HAZIR, "ASM araçları bulunamadı.")
    def test_06_cli_derle_hedef_asm_oz_derleyici_ana_bal(self):
        """CLI: 'python3 ana.py derle --hedef=asm oz_derleyici/ana.bal -o <tmp_bin>' yerel ELF üretir ve çalıştırır."""
        ana_py = os.path.join(KOK_DIZIN, "ana.py")
        oz_ana = os.path.join(OZ_DIZIN, "ana.bal")
        with open(oz_ana, "r", encoding="utf-8") as f:
            oz_kod = f.read()
        rc_ref, out_ref, _ = _calistir_referans(oz_kod, dosya_adi=oz_ana)
        self.assertEqual(rc_ref, 0)

        with tempfile.TemporaryDirectory(prefix="petek_cli_oz_") as td:
            bin_yolu = os.path.join(td, "oz_ana_elf")
            cp = subprocess.run(
                [sys.executable, ana_py, "derle", "--hedef=asm", oz_ana, "-o", bin_yolu],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(cp.returncode, 0, f"CLI derle --hedef=asm hatası:\n{cp.stderr}\n{cp.stdout}")
            self.assertTrue(os.path.isfile(bin_yolu))

            # ELF başlığı doğrulaması (\x7fELF)
            with open(bin_yolu, "rb") as bf:
                magic = bf.read(4)
            self.assertEqual(magic, b"\x7fELF", "Üretilen ikili geçerli bir x86-64 ELF dosyası değil.")

            rp = subprocess.run([bin_yolu], capture_output=True, text=True, timeout=30)
            self.assertEqual(rp.returncode, 0, f"ELF ikili çalıştırma hatası:\n{rp.stderr}\n{rp.stdout}")
            self.assertEqual(rp.stdout.encode("utf-8"), out_ref.encode("utf-8"))

    def test_07_gerileme_kip_belirle_metin_ici_ve_karakter_kesit(self):
        """Öz-barındırma sırasında yakalanan 3 derleyici köşe hatasının gerileme testleri."""
        # 1. Metin değişmezi ve kod içi yorumdaki '# kip: sistem' sıradan yorumdur; girintisiz geç bildirim reddedilir
        kod_gecerli = '# kip: sistem\ndeğişken s: metin = "# kip: sistem\\nyazdır(1)"\ndeğişken x: tam32 = 1 # kip: sistem\n'
        self.assertEqual(kip_belirle(kod_gecerli), ("sistem", 1))
        with self.assertRaises(SozcukHatasi):
            kip_belirle('# kip: sistem\ndeğişken x: tam32 = 1\n# kip: sistem\n')

        # 2. karakterler(...) elemanları doğal32(ch) dönüşümü + karakter dizisi -> kesit karakter geçişi (3 motor)
        if ASM_HAZIR and C_DERLEYICI is not None:
            kod_k = """# kip: sistem
işlev ilk_kod(ks: kesit karakter) doğal32 döndürür:
    döndür doğal32(ks[uzaklık: 0])
değişken d: karakter dizisi = karakterler("Aş")
yazdır(ilk_kod(d), doğal32(d[uzaklık: 1]))
"""
            rc_r, out_r, _ = _calistir_referans(kod_k, dosya_adi="<gerileme>")
            rc_c, out_c, _ = _calistir_c11_siki(kod_k, dosya_adi="<gerileme>")
            rc_a, out_a, _ = asm_derle_ve_calistir(kod_k, dosya_adi="<gerileme>")
            self.assertEqual((rc_r, rc_c, rc_a), (0, 0, 0))
            self.assertEqual(out_r.strip(), "65 351")
            self.assertEqual(out_c, out_r)
            self.assertEqual(out_a, out_r)


if __name__ == "__main__":
    unittest.main()
