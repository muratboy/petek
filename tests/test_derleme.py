"""Tür çıkarımlı derleme testleri (tür yazılmamış eğitim kodu → yerel ikili).

Her programda yorumlayıcının çıktısı ile derlenmiş ikilinin çıktısı birebir aynı olmalıdır.
Derlenemeyen yapılar açık "henüz derlenemiyor" iletisiyle reddedilmelidir; hiçbir durumda
yanlış çıktı ya da C derleyici hatası kabul edilmez.
"""
import itertools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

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

PETEK_DIZINI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANA = os.path.join(PETEK_DIZINI, "ana.py")
C_DERLEYICI = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")


def _libmpdec_var():
    if not C_DERLEYICI:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="petek_mpdec_chk_") as td:
            c_yol = os.path.join(td, "chk.c")
            o_yol = os.path.join(td, "chk")
            with open(c_yol, "w", encoding="utf-8") as f:
                f.write("#include <mpdecimal.h>\nint main(void){return 0;}\n")
            r = subprocess.run([C_DERLEYICI, c_yol, "-o", o_yol, "-lmpdec"], capture_output=True, timeout=15)
            return r.returncode == 0
    except Exception:
        return False


_MPDEC_VAR = _libmpdec_var()
# Türü derlenen ama çalışma anı değerine dönüşemeyen değer (tur_cikarimi.deger_olabilir_mi: en çok 16 kat iç içe)
DERIN_LISTE, DERIN_LISTE_TURU = "[" * 17 + "1" + "]" * 17, "liste[" * 17 + "tam" + "]" * 17


def _temizle(metin):
    return "\n".join(s.rstrip() for s in re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", metin).strip().splitlines())


def _uyarisiz(metin):
    """Standart hatadaki '[Petek Uyarısı]' bloklarını ayıklar: uyarıları yorumlayıcı çalışırken, derleyici derlerken
    verir (ayrı sınanır); geriye hata iletisi kalır."""
    kalan, atla = [], False
    for s in re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", metin).splitlines(keepends=True):
        if not s.startswith(" "):
            atla = "[Petek Uyarısı]" in s
        if not atla:
            kalan.append(s)
    return "".join(kalan)


def _yorumla(yol, girdi="", cwd=None):
    # Hata iletisi standart hataya, standart çıktı boşaltıldıktan sonra yazılır: ikisi art arda terminaldeki görünümdür
    r = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=60, input=girdi, cwd=cwd)
    return r.returncode, _temizle(r.stdout + _uyarisiz(r.stderr))


def _derle(yol, ikili, *bayraklar):
    d = subprocess.run([sys.executable, ANA, "derle", *bayraklar, yol, "-o", ikili], capture_output=True, text=True, timeout=180,
                       stdin=subprocess.DEVNULL)
    return d.returncode, _temizle(d.stdout + d.stderr)


def _calistir(ikili, girdi="", cwd=None):
    c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, input=girdi, cwd=cwd)
    return c.returncode, _temizle(c.stdout + _uyarisiz(c.stderr))


def _ret_dogrula(sinama, yol, d_cikti):
    """Derlemede reddedilen programın iletisi ya derleyicinin eksiğini söyler ('henüz derlenemiyor') ya da programın kendi
    hatasını ('Bu programda hata var'). İkincisi yalnız yorumlayıcı da aynı satırda duruyorsa doğrudur."""
    if "henüz derlenemiyor" in d_cikti:
        return
    satir = re.search(r"Bu programda hata var \((?:.* - )?Satır (\d+)\): ", d_cikti)
    sinama.assertIsNotNone(satir, d_cikti)
    rc, cikti = _yorumla(yol)
    sinama.assertNotEqual(rc, 0, d_cikti)
    sinama.assertIn(f" - Satır {satir[1]}, ", cikti)


HIZ = """işlev kare(x)
    döndür x * x
değişken toplam = 0
1 .. 100000 arası her i için:
    eğer i % 2 == 0 ise
        toplam += kare(i) - i
    değilse
        toplam -= 1
yazdır(toplam)
"""

EGITIM_ORNEGI = """değişken ad = "Ayşe"
değişken puanlar = [85, 92, 78]

işlev ortalama_al(liste)
    döndür toplam(liste) / uzunluk(liste)

değişken ort = ortalama_al(puanlar)
yazdır("{ad} öğrencisinin ortalaması: {ort}")
yazdır(ort >= 80 ise "başarılı" yoksa "çalışmalı")

puanlar içinden her p için:
    eğer p.çift_mi() ise
        yazdır(p, "çift")
    değilse
        yazdır(p, "tek")

yazdır([x * x her x için 1 .. 5 arası])

3 kez tekrarla:
    yazdır("vız")

değişken hava = "güneşli"
hava değerine göre
    "yağmurlu" ise yazdır("kovanda kal")
    "güneşli" ise yazdır("bal topla")
    değilse yazdır("bekle")
"""

# Yorumlayıcıyla birebir aynı çıktı vermesi gereken programlar
AYNI_PROGRAMLAR = [
    # doğru 1'e eşittir ama say onları ayrı sayar (2026-12-29)
    ("mantik_sayi_capraz", 'yaz(içerir_mi([1, 2], doğru), içerir_mi({1: "a"}, doğru), say([1, 2, 1], doğru), say([doğru, yanlış], 1), say([1, boş], doğru))\n'
     'yaz(say([doğru, boş], 1), say([doğru], doğru), say([[1], [doğru]], [1]), bul([1, 2], doğru), al({1: "a"}, doğru), al({doğru: "a"}, 2, "z"))\n'),
    # Adımın asıl yeri (2026-11-27): A .. B arası N adım her x için; eski yerler de aynı
    ("adim_asil_bicim_ve_eski_yerler", "2 .. 10 arası 2 adım her çift için\n    yazdır(çift)\ndeğişken k = 3\n10 .. 1 arası -k adım her i için\n    yazdır(i)\n1 .. 7 arası (k - 1) adım her j için:\n    yazdır(j)\n1 .. 5 adım 2 arası her a için\n    yazdır(a)\n1 .. 5 arası adım 2 her b için\n    yazdır(b)\n1 .. 5 arası her c için adım 2\n    yazdır(c)\n1 .. 6 arası üçer her d için\n    yazdır(d)\n"),
    # Aşama 4.1: PI/pi, metin kodlama, trigonometri, yakın_mı, kes_*, bit_*, kopya, say, grupla
    ('a41_pi_sabiti_ve_golgeleme', (
        'yazdır(PI, pi, PI == pi, yuvarla(PI, basamak: 4), 2 * PI)\n'
        'işlev cevre(r):\n'
        '    döndür 2 * PI * r\n'
        'işlev yerel_pi():\n'
        '    değişken pi = 10\n'
        '    döndür pi + PI\n'
        'işlev param_pi(PI):\n'
        '    döndür PI * 3 + pi\n'
        'değişken f = pi => pi + 1\n'
        'yazdır(cevre(5), yerel_pi(), param_pi(2), f(7), [pi * 2 her pi için [1, 2, 3]])\n'
        'kalıp Daire:\n'
        '    r = 1\n'
        '    işlev alan(bu):\n'
        '        döndür PI * bu.r * bu.r\n'
        'yazdır(Daire(3).alan())\n'
    )),
    ("a41_pi_islev_dogrudan_atama", "işlev f():\n    PI = 3\n    döndür PI\nyazdır(f(), PI > 3.1)\n"),
    ('a41_pi_kuresel_golgeleme', (
        'değişken pi = 5\n'
        'yazdır(pi, PI)\n'
        'işlev oku():\n'
        '    döndür pi + PI\n'
        'yazdır(oku())\n'
    )),
    ('a41_metin_kodlama', (
        'yazdır(bayt_sayısı("şeker"), bayt_sayisi("çiçek"), bayt_sayısı("🐝"), bayt_sayısı(""))\n'
        'yazdır(karakter_sayısı("şeker"), karakter_sayisi("çiçek"), karakter_sayısı("🐝"), karakter_sayısı(""))\n'
        'yazdır(baytlar("ab"), baytlar("ş"), baytlar(""), karakterler("çiçek"), karakterler("🐝a"), karakterler(""))\n'
        'yazdır("şeker".bayt_sayısı(), bayt_sayısı(metin: "arı"), "arı".karakterler(), baytlar(metin: "A"))\n'
        'değişken b = baytlar("AB")\n'
        'ekle(b, 0.5)\n'
        'değişken k = karakterler("ab")\n'
        'ekle(k, boş)\n'
        'yazdır(b, k)\n'
        'değişken bm = "ş"\n'
        'eğer yanlış ise\n    bm = boş\n'
        'yazdır(bayt_sayısı(bm), baytlar(bm), karakter_sayısı(bm), karakterler(bm))\n'
        'bm = boş\n'
        'dene\n    yazdır(bayt_sayısı(bm))\nyakala e\n    yazdır("bs_b:", e)\n'
        'dene\n    yazdır(baytlar(bm))\nyakala e\n    yazdır("bl_b:", e)\n'
        'dene\n    yazdır(karakter_sayısı(bm))\nyakala e\n    yazdır("ks_b:", e)\n'
        'dene\n    yazdır(karakterler(bm))\nyakala e\n    yazdır("kl_b:", e)\n'
        'dene\n    yazdır(bayt_sayısı(123))\nyakala e\n    yazdır("bs_s:", e)\n'
        'dene\n    yazdır(baytlar(doğru))\nyakala e\n    yazdır("bl_m:", e)\n'
        'dene\n    yazdır(karakter_sayısı([1]))\nyakala e\n    yazdır("ks_l:", e)\n'
        'dene\n    yazdır(karakterler(boş))\nyakala e\n    yazdır("kl_n:", e)\n'
    )),
    ('ters_trigonometri', (
        'yaz(arksinüs(0), arksinüs(0.5), arksinüs(1), arksinus(-0.5), arkkosinüs(0.5), arkkosinüs(1), arkkosinus(-1), arkkosinüs(0))\n'
        'yaz(arktanjant(1), arktanjant(-1), arktanjant(1, 1), arktanjant(1, -1), arktanjant(-1, -1), arktanjant(1, 0), arktanjant(0, -1), arktanjant(0, 0))\n'
        'yaz(arktanjant(dikey: 3, yatay: 4), (3).arktanjant(4), kesir(1, 2) -> arksinüs, arktanjant(kesir(1, 2), 2.5), arktanjant(-0.0, -1), arksinüs(-0.0))\n'
        'yaz(arksinüs(0.5) == 30, arktanjant(1) == 45, tür(arktanjant(2)), eşle([0, 1], arkkosinüs), eşle([0, 1], arktanjant), arktanjant(0.00000000000001))\n'
        'işlev dene_(f)\n'
        '    dene\n'
        '        yaz(f())\n'
        '    yakala h\n'
        '        yaz("hata:", h)\n'
        'dene_(() => arksinüs(1.01))\n'
        'dene_(() => arkkosinüs(-2))\n'
        'dene_(() => arkkosinüs(kesir(4, 3)))\n'
        'değişken b = boş\n'
        'eğer uzunluk("a") == 2 ise\n'
        '    b = 0.5\n'
        'dene_(() => arksinüs(b))\n'
        'dene_(() => arkkosinüs(b))\n'
        'dene_(() => arktanjant(b))\n'
        'dene_(() => arktanjant(1, b))\n'
        'değişken i = -12\n'
        'i <= 12 iken\n'
        '    yaz(biçimle(arksinüs(i / 12), 9), biçimle(arkkosinüs(i / 12), 9), biçimle(arktanjant(i * 0.7), 9), biçimle(arktanjant(i, 5 - i), 9), yuvarla(arktanjant(sinüs(i * 15), kosinüs(i * 15)), 9))\n'
        '    i += 1\n'
    )),
    ('logaritma_ve_ustel', (
        'yaz(ln(1), ln(10), ln(2.718281828459045), logaritma(1000), logaritma(0.001), logaritma(8, 2), logaritma(125, 5), logaritma(1024, taban: 4), logaritma(2, 10), logaritma(5, 0.2))\n'
        'yaz(üstel(0), üstel(1), üstel(-1), ustel(709), üstel(-800), ln(üstel(2.5)), (100).logaritma(), kesir(1, 8) -> logaritma(2))\n'
        'yaz(logaritma(125, 5) == 3, tür(ln(2)), eşle([1, 10, 100], v => logaritma(v)))\n'
        'işlev dene_(f)\n'
        '    dene\n'
        '        yaz(f())\n'
        '    yakala h\n'
        '        yaz("hata:", h)\n'
        'dene_(() => ln(0))\n'
        'dene_(() => ln(-2.5))\n'
        'dene_(() => ln(kesir(-1, 3)))\n'
        'dene_(() => logaritma(0))\n'
        'dene_(() => logaritma(5, 1))\n'
        'dene_(() => logaritma(5, 0))\n'
        'dene_(() => logaritma(5, -2))\n'
        'dene_(() => logaritma(-5, -2))\n'
        'dene_(() => üstel(710))\n'
        'değişken b = boş\n'
        'eğer uzunluk("a") == 2 ise\n'
        '    b = 3.5\n'
        'dene_(() => ln(b))\n'
        'dene_(() => üstel(b))\n'
        'dene_(() => logaritma(10, b))\n'
        'değişken i = 0\n'
        'i < 12 iken\n'
        '    yaz(biçimle(ln(i * 7.3 + 0.01), 9), biçimle(logaritma(i * 1.7 + 0.2), 9), logaritma(2 ** i, 2), logaritma(3 ** i, 3), biçimle(üstel(i / 3 - 5), 9))\n'
        '    i += 1\n'
    )),
    ('a41_trigonometri_ve_yakin_mi', (
        'yazdır(sinüs(0), sinüs(30), kosinüs(60), tanjant(45), sinüs(90), kosinüs(0), sinüs(180))\n'
        'yazdır(sinus(-30), kosinus(120), tanjant(0.0), yuvarla(sinüs(30), basamak: 2), yuvarla(kosinüs(60), basamak: 2))\n'
        'yazdır(sinüs(açı: 30), (60).kosinüs(), tanjant(açı: 45))\n'
        'değişken ba = 30\n'
        'eğer yanlış ise\n    ba = boş\n'
        'yazdır(yuvarla(sinüs(ba), 2))\n'
        'ba = boş\n'
        'dene\n    yazdır(sinüs(ba))\nyakala e\n    yazdır("sin_b:", e)\n'
        'dene\n    yazdır(kosinüs(ba))\nyakala e\n    yazdır("cos_b:", e)\n'
        'dene\n    yazdır(tanjant(ba))\nyakala e\n    yazdır("tan_b:", e)\n'
        'yazdır(yakın_mı(0.1 + 0.2, 0.3), yakın_mı(1.0, 1.0000000001), yakın_mı(1.0, 1.01))\n'
        'yazdır(yakin_mi(1.0, 1.05, 0.1), yakın_mı(1000000, 1000000.0005), yakın_mı(1, 1, -0.1))\n'
        'yazdır(yakın_mı(a: 1.0, b: 1.001, tolerans: 0.01), yakın_mı(b: 2, a: 2))\n'
        'değişken sayac = 0\n'
        'işlev yan(v):\n'
        '    sayac += 1\n'
        '    döndür v\n'
        'yazdır(yakın_mı(yan(1.0), yan(1.0)), sayac)\n'
        'dene\n    yazdır(yakın_mı(boş, 1))\nyakala e\n    yazdır("yk_b1:", e)\n'
        'dene\n    yazdır(yakın_mı(1, boş))\nyakala e\n    yazdır("yk_b2:", e)\n'
        'dene\n    yazdır(yakın_mı(ba, ba))\nyakala e\n    yazdır("yk_b3:", e)\n'
        'dene\n    yazdır(yakın_mı(1, 1, ba))\nyakala e\n    yazdır("yk_bt:", e)\n'
    )),
    ('a41_kes_ve_bit', (
        'değişken imin = -9223372036854775807 - 1\n'
        'değişken imax = 9223372036854775807\n'
        'yazdır(kes_böl(7, 2), kes_böl(-7, 2), kes_böl(7, -2), kes_böl(-7, -2), kes_bol(8.0, 2.0))\n'
        'yazdır(kes_kalan(7, 2), kes_kalan(-7, 2), kes_kalan(7, -2), kes_kalan(-7, -2), kes_kalan(imin, -1))\n'
        'yazdır(kes_böl(a: -9, b: 2), kes_kalan(a: -9, b: 2))\n'
        'dene\n    yazdır(kes_böl(7, 2.5))\nyakala e\n    yazdır("kb_kes:", e)\n'
        'dene\n    yazdır(kes_kalan(7.5, 0))\nyakala e\n    yazdır("kk_kes:", e)\n'
        'dene\n    yazdır(kes_böl(7, 0))\nyakala e\n    yazdır("kb_0:", e)\n'
        'dene\n    yazdır(kes_kalan(7, 0))\nyakala e\n    yazdır("kk_0:", e)\n'
        'dene\n    yazdır(kes_böl(boş, 2))\nyakala e\n    yazdır("kb_b:", e)\n'
        'yazdır(bit_ve(12, 10), bit_veya(12, 10), bit_özel_veya(12, 10), bit_ozel_veya(-1, 5))\n'
        'yazdır(bit_değil(0), bit_degil(5), bit_değil(-1), bit_değil(imin), bit_değil(imax))\n'
        'yazdır(bit_ve(6.0, 3.0), bit_değil(4.0))\n'
        'yazdır(sola_kaydır(1, 0), sola_kaydır(1, 10), sola_kaydır(1, 62), sola_kaydır(-1, 63), sola_kaydir(0, 500), sola_kaydır(0, 1024))\n'
        'yazdır(sağa_kaydır(32, 2), sağa_kaydır(-7, 1), sağa_kaydır(-8, 1), sağa_kaydır(imax, 63), sağa_kaydır(imin, 1), sağa_kaydır(imin, 63), saga_kaydir(-5, 1000), sağa_kaydır(5, 1000))\n'
        'yazdır(bit_ve(a: 7, b: 3), sola_kaydır(a: 3, n: 4), sağa_kaydır(a: 48, n: 4))\n'
        'değişken bx = 4\n'
        'eğer yanlış ise\n    bx = boş\n'
        'yazdır(bit_değil(bx))\n'
        'bx = boş\n'
        'dene\n    yazdır(bit_ve(1, 2.5))\nyakala e\n    yazdır("bv_k:", e)\n'
        'dene\n    yazdır(bit_değil(bx))\nyakala e\n    yazdır("bd_b:", e)\n'
        'dene\n    yazdır(bit_ve(boş, 1))\nyakala e\n    yazdır("bv_b:", e)\n'
        'dene\n    yazdır(sola_kaydır(1, -1))\nyakala e\n    yazdır("sk_n:", e)\n'
        'dene\n    yazdır(sola_kaydır(0, 1025))\nyakala e\n    yazdır("sk_h:", e)\n'
        'dene\n    yazdır(sağa_kaydır(1, -2))\nyakala e\n    yazdır("sg_n:", e)\n'
        'dene\n    yazdır(sağa_kaydır(1, 1025))\nyakala e\n    yazdır("sg_h:", e)\n'
        'dene\n    yazdır(sola_kaydır(1, 1.5))\nyakala e\n    yazdır("sk_k:", e)\n'
    )),
    ('a41_kopya_derin_ve_dongusel', (
        'yazdır(kopya(42), kopya(3.5), kopya("arı"), kopya(doğru), kopya(boş))\n'
        'değişken f = x => x + 1\n'
        'değişken fk = kopya(f)\n'
        'yazdır(fk(9))\n'
        'değişken a = [[1, 2], [3, 4]]\n'
        'değişken b = kopya(a)\n'
        'ekle(b[1], 0.5)\n'
        'yazdır(a, b)\n'
        'değişken s = {"k": [10, 20]}\n'
        'değişken sk = s.kopya()\n'
        'ekle(sk["k"], 30)\n'
        'sk["yeni"] = [99]\n'
        'yazdır(s, sk)\n'
        'kalıp Dugum:\n'
        '    deger = 0\n'
        '    etiketler = []\n'
        '    sonraki = boş\n'
        'değişken d1 = Dugum(1, ["a"])\n'
        'değişken d2 = Dugum(2, ["b"])\n'
        'd1.sonraki = d2\n'
        'd2.sonraki = d1\n'
        'değişken dk = kopya(d1)\n'
        'dk.deger = 100\n'
        'ekle(dk.etiketler, "z")\n'
        'dk.sonraki.deger = 200\n'
        'yazdır(d1.deger, d1.etiketler, d1.sonraki.deger, dk.deger, dk.etiketler, dk.sonraki.deger)\n'
        'yazdır(dk == d1, dk.sonraki == d2, dk.sonraki.sonraki == dk)\n'
        'kalıp Ops:\n'
        '    v = 1\n'
        '    işlev kur(bu, x):\n'
        '        eğer x > 0 ise\n'
        '            bu.ek = [x]\n'
        ''
        'değişken o1 = Ops(0)\n'
        'değişken o2 = Ops(5)\n'
        'değişken ok1 = kopya(o1)\n'
        'değişken ok2 = kopya(o2)\n'
        'ekle(ok2.ek, 6)\n'
        'yazdır(o1, ok1, o2, ok2)\n'
        'değişken bl = [1, 2]\n'
        'eğer yanlış ise\n    bl = boş\n'
        'değişken blk = kopya(bl)\n'
        'ekle(değer_al(blk), 9)\n'
        'yazdır(bl, blk)\n'
        'bl = boş\n'
        'yazdır(kopya(bl))\n'
        'yazdır(kopya(değer: [7, 8]))\n'
    )),
    ('a41_say_ve_grupla', (
        'yazdır(say([1, 2, 3]), say("çiçek"), say({"a": 1, "b": 2}), say([1, 2], boş), say({1, 2}))\n'
        'yazdır(say([1, 2, 3, 4, 5], x => x % 2 == 0), say("çiçek", h => h == "ç"), [10, 20, 30].say(x => x > 15))\n'
        'yazdır(say("ababa", "aba"), say("çiçek", "ç"), say("çiçek", ""), say("", ""), say("abc", 1))\n'
        'yazdır(say([1, 2, 1, 3, 1], 1), say([1, 2.0, 1], 1.0), say([1, 2], "a"), say([], 1))\n'
        'yazdır(say([[1, 2], [3], [1, 2]], [1, 2]), say(dizi: [1, 1, 2], ölçüt: 1))\n'
        'değişken b_olcut = boş\n'
        'eğer yanlış ise\n    b_olcut = 1\n'
        'yazdır(say([1, 2, 1], b_olcut))\n'
        'b_olcut = 1\n'
        'yazdır(say([1, 2, 1], b_olcut))\n'
        'değişken b_fn = boş\n'
        'eğer yanlış ise\n    b_fn = x => x > 1\n'
        'yazdır(say([1, 2, 3], b_fn))\n'
        'b_fn = x => x > 1\n'
        'yazdır(say([1, 2, 3], b_fn))\n'
        'değişken b_kol = boş\n'
        'eğer yanlış ise\n    b_kol = [1, 2]\n'
        'dene\n    yazdır(say(b_kol))\nyakala e\n    yazdır("say_b1:", e)\n'
        'dene\n    yazdır(say(b_kol, 1))\nyakala e\n    yazdır("say_b2:", e)\n'
        'dene\n    yazdır(say(boş))\nyakala e\n    yazdır("say_n1:", e)\n'
        'dene\n    yazdır(say(boş, 1))\nyakala e\n    yazdır("say_n2:", e)\n'
        'dene\n    yazdır(say(123))\nyakala e\n    yazdır("say_s:", e)\n'
        'dene\n    yazdır(say({"a": 1}, "a"))\nyakala e\n    yazdır("say_soz:", e)\n'
        'değişken g1 = grupla([1, 2, 3, 4, 5], x => x % 2)\n'
        'değişken g2 = grupla(["arı", "at", "bal", "böcek", "ay"], k => k[0])\n'
        'değişken g3 = grupla("abac", h => h)\n'
        'değişken g4 = grupla([1, 2, 3, 4], x => x > 2)\n'
        'değişken g5 = grupla(dizi: [10, 20, 15], anahtar: x => x / 10)\n'
        'ekle(g1[1], 0.5)\n'
        'yazdır(g1)\n'
        'yazdır(g2)\n'
        'yazdır(g3)\n'
        'yazdır(g4)\n'
        'yazdır(g5)\n'
        'yazdır(grupla([], x => x + 0))\n'
        'değişken esik = 0\n'
        'işlev anahtar_f(x):\n'
        '    döndür x > esik\n'
        'esik = 2\n'
        'yazdır(grupla([1, 2, 3, 4], anahtar_f))\n'
        'dene\n    yazdır(grupla(b_kol, x => x))\nyakala e\n    yazdır("grp_b1:", e)\n'
        'değişken b_anahtar = boş\n'
        'eğer yanlış ise\n    b_anahtar = x => x\n'
        'dene\n    yazdır(grupla([1, 2], b_anahtar))\nyakala e\n    yazdır("grp_b2:", e)\n'
    )),
    # Aşama 3.4: içerir_mi, sayı_yaz/sayı_okunuşu/yazıdan_sayı, tekil/tekilleş, terslen/temizlen/sıralan
    ('a34_icerir_mi', (
        'değişken sayac = 0\n'
        'işlev yan(v):\n'
        '    sayac += 1\n'
        '    döndür v\n'
        'kalıp Kutu:\n'
        '    v = 0\n'
        'değişken k1 = Kutu(1)\n'
        'değişken k2 = Kutu(1)\n'
        'yazdır(içerir_mi("merhaba dünya", "dünya"), içerir_mi("çiçek", "çe"), içerir_mi("arı", "bal"), içerir_mi("", ""))\n'
        'yazdır("merhaba".içerir_mi("hab"), içerir_mi(metin: "petek", parça: "tek"), "petek".içerir_mi(parça: "et"))\n'
        'yazdır(icerir_mi("Türkçe", "rkç"), içerir_mi([1, 2, 3], 2), içerir_mi([1, 2.0, 3], 2), içerir_mi([1, 2], "x"), içerir_mi([], 1))\n'
        'yazdır(içerir_mi([1, boş], boş), içerir_mi([1, 2], boş), içerir_mi([k1], k1), içerir_mi([k1], k2))\n'
        'yazdır(içerir_mi({"a": 1, "b": 2}, "a"), içerir_mi({"a": 1}, "z"), içerir_mi({"a": 1}, 1), içerir_mi({1: "a"}, 1.0))\n'
        'yazdır(içerir_mi({1: "a", boş: "b"}, boş), içerir_mi({1: "a"}, boş), içerir_mi({}, "a"))\n'
        'yazdır(içerir_mi(5, "a"), içerir_mi(boş, 1), içerir_mi(doğru, 1), içerir_mi(k1, 1))\n'
        'değişken bm = boş\n'
        'eğer yanlış ise\n    bm = "merhaba"\n'
        'değişken bl = boş\n'
        'eğer yanlış ise\n    bl = [1, 2]\n'
        'değişken bs = boş\n'
        'eğer yanlış ise\n    bs = {"a": 1}\n'
        'yazdır(içerir_mi(bm, yan("a")), sayac, içerir_mi(bl, yan(1)), sayac, içerir_mi(bs, yan("a")), sayac)\n'
        'bm = "merhaba"\nbl = [1, 2]\nbs = {"a": 1}\n'
        'yazdır(içerir_mi(bm, "hab"), içerir_mi(bl, 2), içerir_mi(bs, "a"), içerir_mi(yan([1, 2]), yan(2)), sayac)\n'
        'değişken bk = "a"\n'
        'eğer yanlış ise\n    bk = boş\n'
        'yazdır(içerir_mi(bs, bk))\n'
        'bk = boş\n'
        'yazdır(içerir_mi(bs, bk))\n'
        'dene\n    yazdır(içerir_mi(yan(5), 1 // 0))\nyakala e\n    yazdır("sira_hata:", sayac, e)\n'
    )),
    ('bul', (
        'işlev belki_m(k)\n    eğer k > 0 ise\n        döndür "a-b-c"\n    döndür boş\n'
        'işlev ilk(s, a)\n    değişken p = bul(s, a)\n    eğer p == boş ise\n        döndür s\n    döndür s[0 : p]\n'
        'm = "çiçek 🐝 arı çiçek"\n'
        'yazdır(bul(m, "çiçek"), bul(m, "çiçek", 1), m.bul("🐝"), bul(m, "yok"), bul(m, ""), bul(m, "", 17), bul(m, "", 18), bul(m, "ç", 100), bul(m, "ek", 6 / 2))\n'
        'yazdır(ilk("ad=değer", "="), ilk("yok", "="), bul(belki_m(1), "-", 2), [bul(m, "k"), bul(m, "z")], bul(m, "k") ise 1 yoksa 2)\n'
        'l = [3, 5, 7, 5]\n'
        'yazdır(bul(l, 5), l.bul(5, 2), bul(l, 9), bul(l, 5.0), bul(["a", "b"], "b"), bul([], 1), bul(l, 3, 50), bul(l, "a"), bul([1, boş], boş), bul([[1], [2]], [2]), bul([1.5, 2], 2))\n'
        'yazdır(eşle(["ab", "ba"], x => bul(x, "b")), bul(koleksiyon: l, aranan: 7), bul(l, 5, başlangıç: 3))\n'
        'yer, adet = 0, 0\niken doğru\n    p = bul("a,b,,c", ",", yer)\n    eğer p == boş ise\n        kır\n    adet += 1\n    yer = p + 1\nyazdır(adet, yer)\n'
        'dene\n    bul(belki_m(0), "a")\nyakala h\n    yazdır(h)\n'
        'dene\n    bul("abc", belki_m(0))\nyakala h\n    yazdır(h)\n'
        'dene\n    bul(l, 5, -1)\nyakala h\n    yazdır(h)\n'
        'dene\n    bul(m, "a", 1 / 2)\nyakala h\n    yazdır(h)\n'
        'kalıp Yer:\n    x = 0\n    işlev kur(x)\n        bu.x = x\n    işlev bul(y)\n        döndür "metot {y}"\n'
        'n = Yer(3)\nyazdır(n.bul(5), bul([Yer(1), n], n))\n'
    )),
    ('a34_sayi_yaz_ve_yazidan_sayi', (
        'değişken imin = -9223372036854775807 - 1\n'
        'yazdır(sayı_yaz(0), sayı_yaz(1), sayı_yaz(-1), sayı_yaz(100), sayı_yaz(1000), sayı_yaz(1000000), sayı_yaz(1001000))\n'
        'yazdır(sayı_yaz(imin))\n'
        'yazdır(sayı_yaz(9223372036854775807))\n'
        'yazdır(sayı_okunuşu(42), sayi_okunusu(999), sayi_yaz(-1234), (42).sayı_yaz(), sayı_yaz(sayı: 2026))\n'
        'yazdır(sayı_yaz(0.0), sayı_yaz(-0.0), sayı_yaz(1.0), sayı_yaz(-0.5), sayı_yaz(3.05), sayı_yaz(12.345))\n'
        'yazdır(sayı_yaz(10.0 ** 20), sayı_yaz(-(10.0 ** 20)))\n'
        'yazdır(sayı_yaz(0.0001), sayı_yaz(0.00001), sayı_yaz(0.000001), sayı_yaz(0.000000001), sayı_yaz(0.000000000000001))\n'
        'yazdır(sayı_yaz(1 / 3))\n'
        'yazdır(yazıdan_sayı("sıfır"), yazıdan_sayı("eksi sıfır"), yazıdan_sayı("artı kırk iki"), yazıdan_sayı("ARTI YÜZ"))\n'
        'yazdır(yazıdan_sayı("eksi üç tam onda beş"), yazıdan_sayı("üç virgül sıfır beş"), yazıdan_sayı("üç virgül bir dört"))\n'
        'yazdır(yazıdan_sayı("üç nokta iki beş"), yazıdan_sayı("eksi sıfır virgül sıfır"), yazıdan_sayı("onda beş"))\n'
        'yazdır("yüzde yirmi beş".yazıdan_sayı(), yazıdan_sayı(metin: "bin dokuz yüz seksen dört"), yazidan_sayi("yirmi bir"))\n'
        'yazdır(sayı_yaz(yazıdan_sayı("iki bin yirmi altı tam binde yüz yirmi beş")))\n'
        'değişken bx = 7\n'
        'eğer yanlış ise\n    bx = boş\n'
        'yazdır(sayı_yaz(bx))\n'
        'bx = boş\n'
        'dene\n    yazdır(sayı_yaz(bx))\nyakala e\n    yazdır("sy_bbos:", e)\n'
        'dene\n    yazdır(sayı_yaz(boş))\nyakala e\n    yazdır("sy_bos:", e)\n'
        'dene\n    yazdır(sayı_yaz(doğru))\nyakala e\n    yazdır("sy_mantik:", e)\n'
        'dene\n    yazdır(sayı_yaz("abc"))\nyakala e\n    yazdır("sy_metin:", e)\n'
        'dene\n    yazdır(sayı_yaz(10.0 ** 21))\nyakala e\n    yazdır("sy_sinir:", e)\n'
        'dene\n    yazdır(sayı_yaz(0.0000000000000001))\nyakala e\n    yazdır("sy_ondalik:", e)\n'
        'dene\n    yazdır(yazıdan_sayı("geçersiz"))\nyakala e\n    yazdır("ys_gecersiz:", e)\n'
        'dene\n    yazdır(yazıdan_sayı("üç tam onda on"))\nyakala e\n    yazdır("ys_pay:", e)\n'
        'dene\n    yazdır(yazıdan_sayı(""))\nyakala e\n    yazdır("ys_bosm:", e)\n'
        'dene\n    yazdır(yazıdan_sayı(123))\nyakala e\n    yazdır("ys_sayi:", e)\n'
        'dene\n    yazdır(yazıdan_sayı(boş))\nyakala e\n    yazdır("ys_bos:", e)\n'
    )),
    ('a34_tekil_ve_tekilles', (
        'değişken a = [3, 1, 2, 1, 3, 4]\n'
        'değişken t1 = tekil(a)\n'
        'ekle(t1, 0.5)\n'
        'yazdır(a, t1)\n'
        'değişken b = a\n'
        'değişken t2 = tekilleş(b)\n'
        'ekle(t2, 0.5)\n'
        'yazdır(a, b, t2)\n'
        'değişken buyuk = []\n'
        '1 .. 80 arası her i için:\n'
        '    ekle(buyuk, i % 17)\n'
        ''
        'yazdır(uzunluk(tekil(buyuk)), tekil(buyuk)[0], tekil(buyuk)[-1])\n'
        'değişken bmet = []\n'
        '1 .. 60 arası her i için:\n'
        '    ekle(bmet, "öğe_" + metin(i % 13))\n'
        ''
        'yazdır(uzunluk(bmet.tekilleş()), uzunluk(bmet), bmet[0])\n'
        'yazdır(tekil([1, 1.0, 2.5, 2.5, 0.0, -0.0]), tekil([doğru, yanlış, doğru]), tekil(["ç", "a", "ç", "ş"]))\n'
        'yazdır(tekil([boş, boş]), tekil([1, boş, 1, boş, 2]), tekil([]))\n'
        'yazdır(tekil([[1, 2], [3], [1, 2]]), tekil([{"a": 1}, {"a": 1}, {"b": 2}]))\n'
        'kalıp Kutu:\n    v = 0\n'
        'değişken k1 = Kutu(1)\ndeğişken k2 = Kutu(1)\n'
        'yazdır(uzunluk(tekil([k1, k2, k1])), tekil(dizi: [5, 5, 2]), [9, 8, 9].tekilles())\n'
        'değişken bl = boş\n'
        'eğer yanlış ise\n    bl = [1, 1]\n'
        'dene\n    yazdır(tekil(bl))\nyakala e\n    yazdır("t_bbos:", e)\n'
        'dene\n    yazdır(tekilleş(bl))\nyakala e\n    yazdır("ts_bbos:", e)\n'
        'dene\n    yazdır(tekil("abc"))\nyakala e\n    yazdır("t_metin:", e)\n'
        'dene\n    yazdır(tekilleş(boş))\nyakala e\n    yazdır("ts_bos:", e)\n'
    )),
    ('a34_terslen_temizlen_siralan', (
        'değişken r1 = [1, 2, 3, 4]\n'
        'değişken r2 = r1\n'
        'değişken r3 = terslen(r1)\n'
        'ekle(r3, 0.5)\n'
        'yazdır(r1, r2, r3, terslen([]), terslen([7]), terslen([1, 2, 3]))\n'
        'değişken s1 = [3, 1, 4, 1, 5]\n'
        'değişken s2 = s1\n'
        'yazdır(sıralan(s1), s1, s2)\n'
        'yazdır(s1.sıralan(doğru), s2)\n'
        'yazdır(s1.sıralan(doğru, boş), s1.sıralan(ters: yanlış), s1.sıralan(x => -x))\n'
        'değişken kel = ["bb", "a", "cc", "dd", "e"]\n'
        'yazdır(kel.sıralan(anahtarla: m => uzunluk(m)), kel)\n'
        'yazdır(kel.sıralan(anahtar: m => uzunluk(m), ters: doğru), kel)\n'
        'değişken zincir = [3, 1, 2, 1]\n'
        'yazdır(zincir.ekle(4).tekilleş().sıralan().terslen(), zincir)\n'
        'değişken c1 = [1, 2, 3]\n'
        'değişken c2 = c1\n'
        'yazdır(temizlen(c1), c1, c2)\n'
        'ekle(c1, 42)\n'
        'yazdır(c1, c2)\n'
        'değişken cs1 = {"a": 1, "b": 2}\n'
        'değişken cs2 = cs1\n'
        'yazdır(temizlen(cs1), cs1, cs2)\n'
        'cs1["yeni"] = 7\n'
        'yazdır(cs1, cs2, uzunluk(cs1))\n'
        'değişken ds = {"a": 1, "b": 2}\n'
        'dene\n    her k içinde ds:\n        temizlen(ds)\nyakala e\n    yazdır("s6_temizlen:", e)\n'
        'değişken ds2 = {"a": 1, "b": 2}\n'
        'her k içinde ds2:\n    temizlen(ds2)\n    kır\n'
        'yazdır("s6_kir:", uzunluk(ds2))\n'
        'değişken bl = boş\n'
        'eğer yanlış ise\n    bl = [2, 1]\n'
        'dene\n    yazdır(terslen(bl))\nyakala e\n    yazdır("tl_bbos:", e)\n'
        'dene\n    yazdır(temizlen(bl))\nyakala e\n    yazdır("tm_bbos:", e)\n'
        'dene\n    yazdır(sıralan(bl))\nyakala e\n    yazdır("sr_bbos:", e)\n'
        'dene\n    yazdır(terslen("abc"))\nyakala e\n    yazdır("tl_m:", e)\n'
        'dene\n    yazdır(temizlen(5))\nyakala e\n    yazdır("tm_s:", e)\n'
        'dene\n    yazdır(sıralan("abc"))\nyakala e\n    yazdır("sr_m:", e)\n'
    )),
    # D10: sıralan(l, anahtar) anahtar işlevi kullanıcı kodu çalıştırır; sonradan tanımlanan küresel denetlenir
    ('a34_siralan_anahtar_kuresel_once', 'işlev anahtar(x):\n    döndür x + g\ndeğişken l = [3, 1]\nyazdır(sıralan(l, anahtar))\ndeğişken g = 5\nyazdır(g)\n'),
    ('a34_terslen_bos_hatasi', 'değişken l = boş\neğer yanlış ise\n    l = [1, 2]\nyazdır(terslen(l))\n'),
    ('a34_siralan_bos_hatasi', 'değişken l = boş\neğer yanlış ise\n    l = [2, 1]\nyazdır(sıralan(l))\n'),
    # Aşama 3.3: dene/yakala (setjmp/longjmp çerçeve yığını; denetim akışı dışındaki her hata yakalanır, yakala değişkeni
    # düz atama kuralıyla bağlanır; dene içinden döndür/kır/devam çerçeveyi kapatır; dene'de değişen yereller volatile)
    ('a33_dene_temel', 'dene\n    yazdır("önce")\n    değişken x = 10 / 0\n    yazdır("çalışmamalı")\nyakala e\n    yazdır("yakalandı:", e)\ndene\n    hata_fırlat("özel hata")\nyakala\n    yazdır("hata değişkeni:", hata)\nişlev böl(a, b):\n    değişken sonuc = -1\n    dene\n        sonuc = a // b\n        döndür sonuc\n    yakala e\n        yazdır("işlevde yakalandı:", e, sonuc)\n    döndür sonuc * 100\nyazdır(böl(7, 2), böl(1, 0))\ndeğişken l = [1, 2, 3]\ndene\n    yazdır(l[4])\nyakala e\n    yazdır(e)\n1 .. 5 arası her i için:\n    dene\n        eğer i == 2 ise\n            devam\n        eğer i == 4 ise\n            kır\n        yazdır("i", i, 10 // (i - 3))\n    yakala e\n        yazdır("döngüde:", e)\nyazdır("bitti")\ndene\n    dene\n        doğrula(yanlış, "iç doğrulama")\n    yakala e\n        yazdır("iç:", e)\n        hata_fırlat("dışa")\nyakala e\n    yazdır("dış:", e)\n'),
    ('a33_dene_volatile_ve_kalip', 'işlev topla_hata(n, sinir):\n    değişken t = 0\n    değişken i = 0\n    dene\n        iken i < n\n            i += 1\n            t += i\n            eğer t > sinir ise\n                hata_fırlat("sınır aşıldı")\n    yakala e\n        yazdır(e, "t =", t, "i =", i)\n        n = -1\n    yazdır("n =", n)\n    döndür t\nyazdır(topla_hata(100, 50), topla_hata(5, 1000))\nkalıp Hesap:\n    toplam = 0\n    işlev ekle(bu, x):\n        dene\n            bu.toplam += 10 // x\n        yakala e\n            bu.toplam = -1\n            yazdır("kalıpta:", e)\n        döndür bu.toplam\nh = Hesap()\nyazdır(h.ekle(2), h.ekle(0), h.toplam)\n'),
    ('a33_dene_yakala_kuresel', 'e = "küresel"\nişlev f():\n    dene\n        hata_fırlat("x")\n    yakala e\n        yazdır("içeride", e)\n    döndür 1\nf()\nyazdır("dışarıda", e)\nişlev g():\n    dene\n        değişken y = [1][2]\n    yakala:\n        yazdır("varsayılan:", hata)\n    döndür hata\nyazdır(g())\n'),
    ('a33_dene_ic_ice_ve_dongu', 'işlev derin(n):\n    eğer n == 0 ise\n        hata_fırlat("dipte hata")\n    döndür derin(n - 1) + 1\ndene\n    yazdır(derin(5))\naksilik olursa e\n    yazdır("aksilik:", e)\ndeğişken sayac = 0\ndene\n    dene\n        sayac += 1\n        hata_fırlat("iç")\n    yakala e\n        sayac += 10\n        yazdır("iç yakala", e, sayac)\n        değişken z = [1, 2][8]\nyakala e2\n    yazdır("dış yakala", e2, sayac)\ndeğişken b = boş\neğer yanlış ise\n    b = 3\ndene\n    yazdır(b + 1)\nyakala e\n    yazdır(e)\n1 .. 3 arası her i için:\n    1 .. 3 arası her j için:\n        dene\n            eğer j == 2 ise\n                kır\n            yazdır(i, j)\n        yakala e\n            yazdır("olmaz")\nkalıp Kasa:\n    para = 100\n    işlev çek(bu, m):\n        dene\n            eğer m > bu.para ise\n                hata_fırlat("yetersiz bakiye")\n            bu.para -= m\n            döndür bu.para\n        yakala e\n            yazdır("kasa:", e)\n            döndür -1\nk = Kasa()\nyazdır(k.çek(30), k.çek(500), k.para)\ndene\n    yazdır(sayı("abc"))\nyakala e\n    yazdır("sayı:", e)\n'),
    ('a33_dene_golge_yakala', 'e = "küresel"\nişlev f(q):\n    dene\n        hata_fırlat("x")\n    yakala e\n        yazdır("yakala:", e)\n    eğer q ise\n        değişken e = "yerel"\n        dene\n            hata_fırlat("y")\n        yakala e\n            yazdır("ikinci:", e)\n    yazdır("son:", e)\n    döndür 0\nf(yanlış)\nyazdır(e)\ne = "yeni"\nf(doğru)\nyazdır(e)\n'),
    # Yığın koruması yorumlayıcının sınırının altındaki özyinelemeye karışmaz
    ('ozyineleme_derinlik_1000', 'işlev d(n):\n    eğer n == 0 ise\n        döndür 0\n    döndür d(n - 1) + 1\nyazdır(d(1000))\n'),
    # Aşama 3.2b: adlı argüman ve varsayılan parametre (calisma.parametreleri_bagla ile birebir; varsayılan tanım
    # ortamında ve her çağrıda; hatalar argümanlar/alan varsayılanları hesaplandıktan sonra yorumlayıcının iletisiyle)
    ('a32b_varsayilan_ve_adli', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nyazdır(selam("Ali"), selam("Ali", "?"), selam(ek: "?", ad: "Can"), selam(ad: "Ece"))\nx = 10\nişlev f(x, y = x):\n    döndür [x, y]\nyazdır(f(1), f(1, 2), f(y: 3, x: 4))\nişlev say():\n    yazdır("say")\n    döndür 5\nişlev g(a = say(), b = say()):\n    döndür a + b\nyazdır(g())\nyazdır(g(b: 1))\nyazdır(g(2))\nkalıp Nokta:\n    x = 0\n    y = 0\nyazdır(Nokta(y: 4), Nokta(3), Nokta(y: 1, x: 2))\nkalıp K:\n    a = 0\n    b = 0\n    işlev kur(bu, a, b = 2):\n        bu.a = a\n        bu.b = b\n    işlev topla(bu, c = 10):\n        döndür bu.a + bu.b + c\n    işlev çarp(k = 3):\n        döndür bu.a * k\nk = K(1)\nyazdır(k, K(a: 3, b: 4), k.topla(), k.topla(c: 1), k.çarp(), k.çarp(k: 5))\nişlev artır(n, adım = 1):\n    döndür n + adım\nyazdır(5.artır(), 5.artır(adım: 10))\ndeğişken l = [5, 3, 9, 1]\nyazdır(çıkar(l, sıra: 1), l, sırala(l, ters: doğru), sırala(l, tersi: doğru), yuvarla(3.14159, basamak: 2))\nyazdır(böl("a,b", ayraç: ","), birleştir(["x", "y"], ayraç: "-"), l.sırala(ters: doğru))\n'),
    ('a32b_hata_bilinmeyen_ad_sira', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(selam(say(1), isim: say(2)))\n'),
    ('a32b_hata_eksik_parametre', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(h(b: 2))\n'),
    ('a32b_kalip_alan_once_hata', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(Nokta(z: 1))\n'),
    ('a32b_yerlesik_bilgi_adi', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(çıkar(l, x: 1))\n'),
    ('a32b_yerlesik_adli_desteklemiyor', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(x: 1)\n'),
    ('a32b_metot_bu_sayimi', 'işlev selam(ad, ek = "!"):\n    döndür ad + ek\nişlev say(n):\n    yazdır("say", n)\n    döndür n\nişlev h(a, b):\n    döndür a + b\nkalıp Nokta:\n    x = say(0)\n    y = 0\nkalıp K:\n    a = 0\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken l = [5, 3]\nyazdır(k.topla(1, 2))\n'),
    ('kalip_fazla_arg_auto', 'kalıp N:\n    x = 0\n    y = 0\nyazdır(N(1, 2, 3))\n'),
    # Düz çağrıda (f(x), f küresel işlev değeri) yorumlayıcı önce hedefi okur, sonra argümanları hesaplar; UFCS sırası
    # (önce alıcı) yalnız x.f() için (9a5ce85 gerilemesi: içteki tanımsız f1'in sütunu bildiriliyordu)
    ("islev_degeri_hedef_once", "değişken b = 8\neğer yanlış ise\n    değişken f1 = x => x - b\n"
                                "değişken a = 1\na += f1(f1(-3))\n"),
    # Aşama 3.2a: dilimleme (calisma.dilim; Python dilim kırpması, boş sınır verilmemiş sayılır)
    ("a32_dilim", 'değişken l = [10, 20, 30, 40, 50]\ndeğişken m = "çağrı şen"\n'
                  'yazdır(l[1:4], l[:2], l[2:], l[-2:], l[:-1], l[-3:-1], l[0:100], l[-100:2], l[3:2])\n'
                  'yazdır(l[4::-1], l[::-2], l[0::2], l[-1:-6:-2], l[1:4:5], l[2::-1])\n'
                  'yazdır(m[0:3], m[-3:], m[::-1], m[1:2], m[9:20], m[1.0:3.0])\n'
                  'değişken b = boş\neğer yanlış ise\n    b = 2\n'
                  'yazdır(l[b:4], l[1:b], l[boş:boş], [1.5, 2][0:1], [[1], [2, 3]][1:])\n'
                  'değişken k = [1, 2, 3]\ndeğişken d = k[0:2]\nekle(d, 9)\nyazdır(k, d)\n'),
    ("a32_dilim_islev", 'işlev ilk_iki(x):\n    döndür x[:2]\n'
                        'yazdır(ilk_iki([3, 4, 5]), ilk_iki("ağaç"), ilk_iki([1.5]), ilk_iki("ağaç")[1:])\n'
                        'değişken t = 0\nher x içinde [1, 2, 3, 4][1:]:\n    t += x\nyazdır(t, [5, 6, 7][-1::-1][1:])\n'),
    ("a32_dilim_sifir_ve_sira", 'işlev f(n):\n    yazdır("f", n)\n    döndür n\ndeğişken l = [1, 2, 3]\nyazdır(l[f(1):f(0)])\n'),
    ("a32_dilim_bos_hedef", 'değişken x = boş\neğer yanlış ise\n    x = [1]\nyazdır(x[1.5:3])\n'),
    # sırala(l, f): adı geçen anahtar işlevi kullanıcı kodu çalıştırır; sonradan tanımlanan küresel denetlenir
    ("sirala_anahtar_kuresel_once", 'işlev anahtar(x):\n    döndür x + g\ndeğişken l = [3, 1]\nyazdır(sırala(l, anahtar))\n'
                                    'değişken g = 5\nyazdır(g)\n'),
    # Aşama 3.1c: ek ve metin içi ekler ("{x:den}" -> ek(x, "den")); yerlesik_ek ile birebir
    ("a31c_ek", 'yazdır(ek("kitap", "e"), ek("Ankara", "den"), ek(5, "de"), ek(10.5, "i"), ek("çocuk", "in"), ek("renk", "i"), ek("ağaç", "a"))\n'
                'yazdır(ek("süt", "e"), ek("kalp", "e"), ek("saat", "i"), ek("  ev  ", "ler"), ek("çiçek!", "de"), ek("日本", "den"), ek("", "e"), ek("", "den"))\n'
                'yazdır(ek(0.0000001, "den"), ek(10.0 ** 20, "den"), ek(-3, "e"), ek(1000000, "den"), ek(2000000000, "e"), ek(100, "ün"), ek(0, "ı"))\n'
                'yazdır(ek("123", "ün"), ek("-0.50", "de"), ek("٣", "den"), ek("²³.5", "te"), ek("ılık ışık", "a"), ek("İzmir", "e"), ek("Iğdır", "DEN"), ek("tank", "ı"))\n'),
    ("a31c_ek_bicimli_metin", 'işlev nereden(yer):\n    döndür "{yer:den} geldim"\n'
                              'değişken m = boş\neğer yanlış ise\n    m = "ev"\n'
                              'değişken ad = "Ali"\ndeğişken n = 3\n'
                              'yazdır(nereden("İstanbul"), nereden(2.5), nereden(7), "{n:ten} {ad:ye} {ad:LER}", "kitap".ek("ı"), ek(m, "de"), ad.ek(" in "))\n'),
    ("a31c_ek_bilinmeyen", 'değişken s = "ev"\nyazdır("{s:xyz}")\n'),
    # belki değer 0 / "" iken boş sayılmamalı (rastgele_fark2 tohum 39: "0'a" yerine "None'ye" yazılıyordu)
    ("a31c_ek_belki_yanlis_degerler", 'değişken x = 0\ndeğişken y = ""\ndeğişken z = "de"\neğer yanlış ise\n    x = boş\n'
                                      '    y = boş\n    z = boş\nyazdır(ek(x, "e"), "{x:den}", ek(y, "e"), ek("ev", z))\n'),
    # mantık ve boş değerler Petek metin biçimiyle eklenir (doğrudan, boşta), Python str() ile değil
    ("a31c_ek_mantik", 'yazdır(ek(doğru, "den"), ek(yanlış, "e"), ek(boş, "de"))\n'),
    # 'değişken b' ile küreseli gölgeleyen işlevde yerel bildirilmeden yazma küresele gider (küresel yoksa yerel oluşur)
    ("golge_yazma", 'işlev erken(q):\n    eğer q ise:\n        değişken c = 1\n    c = 5\n    yazdır("erken c:", c)\n'
                    'erken(yanlış)\nc = 100\nerken(yanlış)\nyazdır(c)\nerken(doğru)\nyazdır(c)\n'
                    'b = 6\nişlev f(q):\n    eğer q > 0 ise:\n        b += 10\n        yazdır("okunan:", b)\n'
                    '    değilse:\n        değişken b = boş\n        b = 9\n    b = 7\n    yazdır("son:", b)\n'
                    'f(1)\nyazdır(b)\nf(0)\nyazdır(b)\n'
                    'i = 0\nişlev g(k):\n    1 .. 2 arası her i için:\n        yazdır("i:", i)\n    her i içinde [7, 8]:\n'
                    '        yazdır("her i:", i)\n    eğer k ise:\n        değişken i = 50\n    i += 1\n    yazdır("g i:", i)\n'
                    'g(yanlış)\nyazdır(i)\ng(doğru)\nyazdır(i)\n'),
    # Aşama 3.1b: sırala (kararlı, ters, anahtar işlevi, Türk alfabesi) ve tam Unicode büyük/küçük harf
    ("a31b_sirala", 'değişken l = [3, 1, 2, 1]\nyazdır(sırala(l), l, sırala(l, doğru), sırala([2.5, 1, 0.1]), sırala([doğru, yanlış, doğru]))\n'
                    'yazdır(sırala(["z", "ç", "c", "ğ", "g", "ı", "i", "I", "İ", "ş", "s", "Ş", "ab", "a"]))\n'
                    'yazdır(sırala("çay bahçesi"), sırala("çay", doğru), sırala([]), sırala([1, 2, 3], boş))\n'),
    ("a31b_sirala_anahtar", 'değişken notlar = {"Ali": 70, "Ayşe": 90, "Can": 70}\ndeğişken adlar = anahtarlar(notlar)\n'
                            'yazdır(sırala(adlar, a => notlar[a]), sırala(adlar, a => notlar[a], doğru))\n'
                            'yazdır(sırala([5, 3, 8], x => -x), sırala(["bb", "a", "ccc"], m => uzunluk(m)), sırala([2, 1], x => x, 0))\n'),
    ("a31b_sirala_sozluk_hatasi", 'değişken s = {"b": 1}\nyazdır(sırala(s))\n'),
    ("a31b_sirala_bos_hatasi", "değişken l = boş\neğer yanlış ise\n    l = [2, 1]\nyazdır(sırala(l))\n"),
    ("a31b_buyuk_kucuk_harf", 'yazdır(büyük_harf("istanbul ılık iğde"), küçük_harf("İSTANBUL ILIK IĞDIR"), büyük_harf("straße ŉ ǆ ﬁ 🐝"), küçük_harf("ΣΑΣ ÀÉ"))\n'
                              'yazdır("ağaç".büyük_harf(), büyük_harf(""))\n'),
    ("a31b_buyuk_harf_bos_hatasi", 'değişken m = boş\neğer yanlış ise\n    m = "a"\nyazdır(büyük_harf(m))\n'),
    # Aşama 3.1a yerleşikleri (yerlesik.py ile birebir)
    ("a31_tur", 'değişken l = [1]\nyazdır(tür(1), tür(2.5), tür("a"), tür(doğru), tür(l), tür({"a": 1}), tür(boş))\n'
                'değişken x = boş\neğer yanlış ise\n    x = 5\nyazdır(tür(x), sayı_mı(x), tam_mı(x), metin_mi(x))\n'),
    ("a31_dogrula", 'değişken a = 0\ndoğrula(1 == 1, "olmaz")\ndoğrula(uzunluk([1]) == 1)\nyazdır("geçti")\ndoğrula(a > 1, "a büyük olmalı: {a}")\n'),
    ("a31_dogrula_varsayilan_mesaj", "doğrula(yanlış)\n"),
    ("a31_hata_firlat", 'yazdır("önce")\nhata_fırlat("Kendi hatam")\n'),
    ("a31_ters_ekli", 'değişken l = [3, 1, 2]\nyazdır(ters(l), l, ters("çiçek🐝"), ekli(l, 9), l, ekli(l, 2.5), l.ters())\n'),
    ("a31_metin", 'değişken m = "  Çay bahçesi  "\nyazdır("[" + kırp(m) + "]", m.kırp(), böl("a b  c"), böl("a,b,,c", ","), böl("x y", ""))\n'
                  'yazdır(birleştir([3, 1], "-"), birleştir(["a", "b"]), birleştir([1.5, 2], ", "), değiştir("bal arısı", "a", "e"), değiştir("ab", "", "-"))\n'
                  'yazdır(başlar_mı("çiçek", "çi"), biter_mi("çiçek", "ek"), başlar_mı(5, "a"), biter_mi("a", ""))\n'),
    ("a31_yuvarla", "yazdır(yuvarla(2.5), yuvarla(3.5), yuvarla(-2.5), yuvarla(1250, -2), yuvarla(-150, -2), yuvarla(2.345, 2), yuvarla(7, 2))\n"
                    "yazdır(yuvarla(2.675, 2), yuvarla(0.5), yuvarla(-0.5), yuvarla(12345.6789, -2), yuvarla(1000.0), yuvarla(5, -20))\n"),
    ("a31_yuvarla_28_basamak", "yazdır(yuvarla(100000000000000000, 15))\n"),
    ("a31_ortalama_carpim", "yazdır(ortalama([3, 1, 2]), ortalama([1, 2]), ortalama([0.5, 1.25]), çarpım([3, 1, 2]), çarpım([1.5, 2]), çarpım([]))\n"),
    ("a31_ortalama_bos", "değişken l = [1]\nçıkar(l)\nyazdır(ortalama(l))\n"),
    ("a31_yuklemler", "yazdır(taban(2.7), tavan(2.1), taban(-2.5), tavan(-2.5), taban(7), pozitif_mi(3), negatif_mi(-0.5))\n"
                      'yazdır(asal_mı(2), asal_mı(1), asal_mı(-7), asal_mı(97), asal_mı(91), asal_mı(7.0), asal_mı(7.5))\n'
                      'yazdır(tam_mı(3), tam_mı(3.0), tam_mı(3.5), tam_mı("3"), sayı_mı(1), metin_mi("a"), dizi_mi([1]), sözlük_mü({}), mantık_mı(yanlış))\n'),
    ("a31_bos_metin_kirp", 'değişken m = boş\neğer yanlış ise\n    m = "a"\nyazdır(kırp(m))\n'),
    ("a31_bos_liste_birlestir", 'değişken k = boş\neğer yanlış ise\n    k = [1]\nyazdır(birleştir(k))\n'),
    ("a31_bos_sayi_pozitif", 'değişken x = boş\neğer yanlış ise\n    x = 5\nyazdır(pozitif_mi(x))\n'),
    ("a31_bol_bos_ayrac", 'değişken p = boş\neğer yanlış ise\n    p = "x"\nyazdır(böl("a b", p), böl("ayb", "y"))\n'),
    # rastgele_fark2 (2026-11-25): yalnız bir dalda tanımlanan kapanış çağrısında "tırnak içine al" ipucu verilmez
    ("tanimsiz_kapanis_cagrisi", "eğer yanlış ise\n    değişken f = x => x + 1\nyazdır(f(2))\n"),
    # Eksik sözlük anahtarına bileşik atama: tam konumlu (dosya, sütun, kod satırı) hata
    ("sozluk_bilesik_eksik_anahtar", 'değişken s = {"x": 1}\nyazdır(s["x"])\ns["y"] += 1\n'),
    ("kabul_hiz", HIZ),
    ("kabul_egitim_ornegi", EGITIM_ORNEGI),
    ("fib", "işlev fib(n)\n    eğer n < 2 ise\n        döndür n\n    döndür fib(n - 1) + fib(n - 2)\nyazdır(fib(20))\n"),
    ("tam_gercek_birlesme", "değişken t = 0\n1 .. 10 arası her i için:\n    t += i / 4\nyazdır(t)\n"),
    ("liste_basvuru_anlami", "değişken a = [1, 2]\ndeğişken b = a\nekle(b, 3)\nyazdır(a, b)\n"),
    ("liste_islevde_degisir", "işlev doldur(l)\n    1 .. 3 arası her i için:\n        ekle(l, i * i)\ndeğişken d = []\ndoldur(d)\nyazdır(d, uzunluk(d))\n"),
    ("metin_karakterleri", "değişken m = \"çiçek\"\nyazdır(uzunluk(m), m[0], m[-1])\ndeğişken s = \"\"\nher h içinde m:\n    s = h + s\nyazdır(s)\n"),
    ("metin_sira_karakter", "her i, h içinde \"ağaç\":\n    yazdır(i, h)\n"),
    ("gercek_yazimi", "yazdır(1 / 3, 0.1 + 0.2, 10 / 4, 7 / 7, karekök(2), 2.5 * 4, 10.0 ** 20)\n"),
    ("collatz", "değişken n = 27\ndeğişken adım = 0\nn != 1 iken:\n    eğer n % 2 == 0 ise\n        n = n // 2\n    değilse\n        n = 3 * n + 1\n    adım += 1\nyazdır(adım)\n"),
    ("kume_kurucu_suzgec", "yazdır([x her x için 1 .. 20 arası eğer x % 3 == 0])\n"),
    ("secim", "değişken n = 3\nn değerine göre\n    1 ise yazdır(\"bir\")\n    3 ise yazdır(\"üç\")\n    değilse yazdır(\"?\")\n"),
    ("kir_devam", "1 .. 10 arası her i için:\n    eğer i % 2 == 0 ise\n        devam\n    eğer i > 7 ise\n        kır\n    yazdır(i)\n"),
    ("indeks_hatasi_blogu", "değişken d = [1, 2]\nyazdır(d[0])\nyazdır(d[2])\n"),
    ("sifira_bolme_blogu", "değişken z = 0\nyazdır(\"önce\")\nyazdır(10 / z)\n"),
    ("sifira_tam_bolme_blogu", "değişken z = 0\nyazdır(10 // z)\n"),
    ("sifira_mod_blogu", "değişken z = 0\nyazdır(10 % z)\n"),
    ("yerlesikler", "değişken l = [3, -7, 5]\nyazdır(en_büyük(3, 9), en_küçük(3, 2.5), mutlak(-4), toplam(l), uzunluk(l), en_büyük(l))\n"),
    ("bicimli_metin", "değişken a = 3\nyazdır(\"{a} kere {a} = {a * a}\")\n"),
    ("mantik_ve_kosul_ifadesi", "değişken x = 7\nyazdır(x > 5 ve x < 10, x > 5 veya yanlış, x > 10 ise \"b\" yoksa x > 5 ise \"o\" yoksa \"k\")\n"),
    ("adimli_dongu_ve_son_deger", "10 .. 1 adım -3 arası her i için:\n    yazdır(i)\nyazdır(i)\n1 .. 3 arası her j için:\n    j = j * 100\nyazdır(j)\n"),
    ("liste_donduren_islev", "işlev kareler(n)\n    değişken d = []\n    1 .. n arası her i için:\n        ekle(d, i * i)\n    döndür d\nyazdır(kareler(4))\n"),
    ("kuresel_kapsam", "değişken sayaç = 0\nişlev artır()\n    sayaç += 1\nartır()\nartır()\nyazdır(sayaç)\ndeğişken x = 1\nişlev f()\n    değişken x = 99\n    döndür x\nyazdır(f(), x)\n"),
    ("kuresel_liste_ve_sayac", "değişken kayıt = []\ndeğişken çağrı = 0\nişlev kaydet(v)\n    ekle(kayıt, v)\n    çağrı += 1\nkaydet(1)\nkaydet(2)\nyazdır(kayıt, çağrı)\n"),
    ("islev_dongusu_kuresel_ad", "değişken i = 100\nişlev say()\n    1 .. 3 arası her i için:\n        yazdır(i)\nsay()\nyazdır(i)\n"),
    ("turkce_metin_siralama", "yazdır(\"a\" < \"b\", \"ş\" > \"z\", \"ağ\" < \"ağaç\")\n"),
    ("sira_ve_oge", "değişken l = [10, 20, 30]\nher i, x içinde l:\n    yazdır(i, x)\n"),
    ("olana_kadar", "değişken i = 0\ni >= 5 olana kadar tekrarla:\n    i += 2\nyazdır(i)\n"),
    ("bos_liste", "değişken d = []\nyazdır(d, uzunluk(d))\n"),
    ("karisik_sayi_listesi", "değişken l = [1, 2.5, 3]\nyazdır(l, toplam(l))\n"),
    ("metin_ve_mantik_listesi", "değişken m = [\"a\", \"ş\"]\nekle(m, \"ç\")\ndeğişken b = [doğru, yanlış]\nyazdır(m, m[1], b)\n"),
    ("gercek_taban_bolme", "yazdır(7.5 // 2, -7.5 // 2, -7 // 2, -7 % 2)\n"),
    # --- Aşama 2.1: Aşama 1'de sessizce yanlış çıktı veren desenler ---
    # Tür genişlemesi (değişken tek türlüdür) ve takma ad (aynı listeyi gösteren değerler birlikte genişler)
    ("genisleme_dongu_okumasi", "değişken t = 1\n3 kez tekrarla:\n    yazdır(t + 1)\n    t = t + 0.5\n"),
    ("genisleme_parametre", "işlev yarıla(x)\n    x = x / 2\n    döndür x\nyazdır(yarıla(5))\n"),
    ("genisleme_ekle_ve_takma_ad", "değişken a = [1, 2]\ndeğişken b = a\nekle(b, 2.5)\nl = [1, 2, 3]\nl[0] = 0.5\nyazdır(a, b, l)\n"),
    ("genisleme_liste_parametresi", "işlev ekle_yarım(l)\n    ekle(l, 0.5)\ndeğişken s = [1]\nekle_yarım(s)\nyazdır(s)\n"),
    ("genisleme_ozyineleme", "işlev f(n)\n    eğer n < 1 ise\n        döndür 0.5\n    döndür n + f(n - 1)\nyazdır(f(3))\n"),
    ("genisleme_bilesik_atama", "değişken t = 0.5\nt += 1\ndeğişken u = 2.5\nu *= 2\nyazdır(t, u)\n"),
    ("genisleme_aralik", "değişken l = 1 .. 3\nekle(l, 0.5)\nyazdır(l)\n"),
    ("cok_turlu_islev_ornekleri", "işlev göster(x)\n    yazdır(\"değer:\", x)\ngöster(5)\ngöster(\"arı\")\nişlev yarım(x)\n    döndür x // 2\nyazdır(yarım(7), yarım(7.5))\n"),
    # Doğruluk kuralı ve 've'/'veya' değerleri
    ("dogruluk_kurali", "eğer 0 ise\n    yazdır(\"sıfır\")\neğer \"\" ise\n    yazdır(\"boş metin\")\neğer [] ise\n    yazdır(\"boş liste\")\neğer [0] ise\n    yazdır(\"dolu liste\")\n"),
    ("ve_veya_degeri", "yazdır(0 veya 5, 3 ve 0, değil 0, değil \"\", 0 veya 2.5, \"\" veya \"b\", değil [], değil [0])\n"),
    ("kosulda_karma_ve_veya", "değişken x = 5\ndeğişken l = []\neğer x ve uzunluk(l) == 0 ise\n    yazdır(\"bir\")\neğer l veya \"\" ise\n    yazdır(\"iki\")\nyazdır(değil (x ve l), değil (0 veya \"\"))\n"),
    # Bileşik sıra ataması ve liste birleştirme
    ("bilesik_sira_atamasi", "değişken l = [1, 2, 3]\nl[0] += 5\nl[1] *= 0.5\nl[-1] -= 1\nyazdır(l)\n"),
    ("liste_birlestirme", "değişken a = [1, 2]\ndeğişken b = [3.5]\nyazdır(a + b, a, [] + a)\n"),
    # Soldan sağa değerlendirme (yan etkili işlenen)
    ("sira_ikili_islem", "değişken g = 1\nişlev artır()\n    g = g + 10\n    döndür 1\nyazdır(g + artır())\nyazdır(g)\n"),
    ("sira_arguman", "değişken g = 1\nişlev artır()\n    g = g + 10\n    döndür 1\nişlev topla(a, b)\n    döndür a * 100 + b\nyazdır(topla(g, artır()))\n"),
    ("sira_bilesik_atama", "değişken g = 1\nişlev artır()\n    g = g * 10\n    döndür 1\ng += artır()\nyazdır(g)\n"),
    ("sira_yazdir", "işlev f()\n    yazdır(\"içeride\")\n    döndür 5\nyazdır(\"dışarıda\", f())\ndeğişken l = [1, 2, 3]\nyazdır(çıkar(l), l, çıkar(l, 0), l)\n"),
    # Kullanıcı işlevi yerleşiği gölgeler; eğitimde olmayan ad yorumlayıcıdaki hatayı verir
    ("kullanici_islevi_yerlesigi_golgeler", "işlev toplam(a, b)\n    döndür a * b\nyazdır(toplam(2, 3))\n"),
    ("tanimsiz_islev", "yazdır(\"önce\")\nyazdır(tam(3.7))\n"),
    # Metin eşitliği tam, sıralama Türkçe (eşitlikte kod noktası)
    ("metin_esitlik_ve_sira", "yazdır(\"Arı\" == \"arı\", \"Arı\" <= \"arı\", \"Arı\" < \"arı\", \"a1\" < \"ab\", \"a b\" < \"ab\", \"â\" < \"b\", \"ı\" < \"i\", \"é\" > \"z\")\n"),
    ("metin_icinde_hesaplanan", "değişken k = \"ar\" + \"ı\"\nyazdır(k içinde [\"arı\", \"bal\"], \"ar\" içinde \"arı\", 1 içinde [1.0, 2.5], 3 içinde [1, 2] değil)\n"),
    # çıkar
    ("cikar", "değişken l = [1, 2, 3, 4]\nyazdır(çıkar(l), çıkar(l, 0), çıkar(l, -1), l)\ndeğişken m = [doğru, yanlış]\nyazdır(m.çıkar(), m)\n"),
    ("cikar_bos_liste_hatasi", "değişken b = [1]\nçıkar(b)\nyazdır(çıkar(b))\n"),
    ("sira_yazma_hatasi", "değişken l = []\nl[-1] = 5\n"),
    # Tam beklenen yerde gerçek değer
    ("tam_degerli_gercek", "değişken l = [1, 2, 3]\nyazdır(l[4 / 2], 1 .. 6 / 2, aralık(1, 4 / 2))\n(6 / 2) kez tekrarla:\n    yazdır(\"k\")\n"),
    ("kesirli_sira_hatasi", "değişken l = [1, 2]\nyazdır(l[0])\nyazdır(l[2.5])\n"),
    ("kesirli_dongu_hatasi", "1 .. 2 adım 0.5 arası her x için:\n    yazdır(x)\n"),
    ("dongu_adim_sifir_hatasi", "değişken a = 0\n1 .. 5 adım a arası her i için:\n    yazdır(i)\n"),
    # sayı(metin), öteki yerleşikler
    ("sayi_metin", "yazdır(sayı(\"7\") + 1, sayı(\" 12 \"), sayı(\"+5\"), sayı(\"1,000\"), sayı(\"3.0\"), sayı(2.5) + 1)\n"),
    ("sayi_gecersiz_hatasi", "yazdır(\"önce\")\nyazdır(sayı(\"abc\"))\n"),
    ("yerlesik_ayrintilari", "yazdır(karekök(16), çift_mi(4.0), tek_mi(3.0), çift_mi(3.5), metin([1.5, 2.0]), metin([\"a\"]))\nyazdır(karekök(-1))\n"),
    ("kume_kurucu_metin", "yazdır([h + \"!\" her h için \"abç\"], [x * 2 her x için [1, 2] eğer x > 1])\n"),
    # Atanmamış okuma, gölgeleme, sızmayan küme değişkeni: yorumlayıcıdaki hata ya da değer
    ("atanmamis_yerel_okuma", "işlev f()\n    eğer yanlış ise\n        y = 3\n    yazdır(y)\nf()\n"),
    ("golgeleme_once_kuresel", "değişken x = 5\nişlev f()\n    yazdır(x)\n    değişken x = 1\n    yazdır(x)\nf()\n"),
    ("kuresel_tanimdan_once_cagri", "işlev f()\n    yazdır(g)\nf()\ndeğişken g = 5\n"),
    ("kume_degiskeni_sizmaz", "değişken l = [x * 2 her x için [1, 2]]\nyazdır(l)\nyazdır(x)\n"),
    # --- Gerçek sayılar yorumlayıcıyla birebir (libmpdec: Python decimal, 28 basamak; sonuç tamsa tam) ---
    ("ondalik_birikim", "değişken t = 0\n1 .. 1000 arası her i için:\n    t += 0.1\nyazdır(t, t == 100)\n"),
    ("ondalik_tam_bolme_zinciri", "değişken b = 0.2 + 1.25 - 2 + 1\nyazdır(b, 183 % b, 6 // (183 % b))\n"),
    ("ondalik_sadelesme", "değişken x = 0.1\nyazdır(x * 3 == 0.3, (x + 1000000) - 1000000, 1 / 3 * 3, 2 / 3 + 1 / 3)\n"),
    ("ondalik_sonucu_buyuk_tam", "yazdır(10.0 ** 20, 2.0 ** 70, 123456789.0 * 1000000000000)\n"),
    ("ondalik_bolme_tam_cikar", "değişken a = 10 / 4\ndeğişken b = 10 / 5\nyazdır(a, b, b * 1000000000000000000, 7.5 // 2, 7.5 % 2, -7.5 % 2)\n"),
    ("sayi_metin_ondalik", "yazdır(sayı(\"1.75\") * 2, sayı(\"2,5\") + 1, sayı(\"12345678901234567890\") + 1)\n"),
    ("negatif_sabit_us", "yazdır(2 ** -1, 10 ** -2, 2.5 ** 2, 4 ** 0.5)\n"),
    ("ondalik_karekok_mutlak", "yazdır(karekök(2), karekök(16), karekök(0.25), mutlak(-2.5), -(0.1), en_büyük(2, 2.0), en_küçük([3.5, 1, 2]))\n"),
    # --- Aşama 2.3: yazıyla sayı, rastgele ---
    ("yaziyla_sayi", "yazdır(sayı(\"kırk iki\"), sayı(\"eksi üç tam onda beş\"), sayı(\"üç virgül sıfır beş\"), sayı(\"üç virgül bir dört\"), sayı(\"yüzde yirmi beş\"), sayı(\"bin dokuz yüz seksen dört\"), sayı(\"bin kentilyon\"), sayı(\"ÜÇ\"))\n"),
    ("yaziyla_sayi_gecersiz", "yazdır(sayı(\"on bir\"))\nyazdır(sayı(\"kırk kırk\"))\n"),
    ("rastgele_aralik", "değişken r = rastgele(1, 6)\nyazdır(r >= 1 ve r <= 6)\ndeğişken s = rastgele(5, 1)\nyazdır(s >= 1 ve s <= 5, rastgele(3, 3), rastgele(4 / 2, 2))\nyazdır(rastgele(1, 2.5))\n"),
    # --- Aşama 2.4: iç içe listeler ve liste eşitliği ---
    ("ic_ice_liste_temel", "değişken m = [[1, 2], [3]]\nekle(m, [4, 5])\nekle(m[0], 9)\nyazdır(m, uzunluk(m), uzunluk(m[0]), m[1][0], m[-1][-1])\n"),
    ("ic_ice_liste_uc_kat_metin_mantik", "değişken k = [[[1, 2]], [[3]]]\ndeğişken s = [[\"a\", \"ş\"], [\"ç\"]]\ndeğişken b = [[doğru, yanlış], []]\nyazdır(k, k[0][0][1], s, b, metin(k), \"S={s}\")\n"),
    ("ic_ice_liste_genisleme_ve_takma_ad", "değişken a = [[1, 2], [3]]\ndeğişken b = a\nekle(b[0], 0.5)\na[1][0] = 2.5\nyazdır(a, b)\n"),
    ("ic_ice_liste_islev_ve_monomorf", "işlev duz(m)\n    değişken r = []\n    her satir içinde m:\n        her x içinde satir:\n            ekle(r, x)\n    döndür r\nyazdır(duz([[1, 2], [3, 4]]))\nyazdır(duz([[\"a\", \"ş\"], [\"ç\"]]))\nyazdır(duz([[1, 2.5], [3]]))\n"),
    ("ic_ice_liste_islev_icinde_genisle", "işlev boz(m)\n    ekle(m[0], 0.5)\ndeğişken a = [[1]]\nboz(a)\nyazdır(a)\n"),
    ("ic_ice_liste_birlestir_ve_bilesik", "değişken a = [[1], [2]]\ndeğişken b = a\na[0] += [9]\nyazdır(a, b)\na += [[3]]\nyazdır(a, b)\ndeğişken bos_l = []\nyazdır(bos_l + a, a + bos_l, [[]] + [[\"x\"]])\n"),
    ("ic_ice_liste_cikar_ve_kume", "değişken m = [[1, 2], [3], [4, 5]]\nyazdır(çıkar(m), çıkar(m, 0), çıkar(m[0]), m)\nyazdır([[i * j her j için 1 .. 3 arası] her i için 1 .. 2 arası])\n"),
    ("ic_ice_liste_esitlik_icinde_secim", "değişken m = [[1, 2], [3, 4]]\ndeğişken hedef = [3, 4]\nyazdır(m == [[1, 2], [3, 4]], m == [[1.0, 2.0], [3.0, 4.0]], m != [[1, 2]])\nyazdır(hedef içinde m, [3.0, 4.0] içinde m, [1, 3] içinde m değil)\nhedef değerine göre\n    durum [1, 2] ise yazdır(\"bir\")\n    durum [3.0, 4.0] ise yazdır(\"iki\")\n    değilse yazdır(\"yok\")\n"),
    ("ic_ice_liste_bos_esitlik_ve_erisim", "değişken bos_l = []\ndeğişken m = [[1]]\nyazdır(bos_l == m, bos_l == [1], [[]] == [[\"x\"]], [[]] == [[]], \"a\" içinde bos_l, [1] içinde bos_l)\nçıkar(m)\nyazdır(bos_l == m, m == bos_l)\nher s içinde bos_l:\n    yazdır(uzunluk(s), s[0])\n    ekle(s, \"x\")\n"),
    ("ic_ice_liste_sinir_hatasi", "değişken m = [[1, 2], [3]]\nyazdır(m[1][0])\nyazdır(m[1][1])\n"),
    # --- Aşama 2.5: boş değeri, belki türler, boşsa, boş_mu, değer_al, dönüşsüz işlev ---
    ("bos_deger_ve_degersiz_bildirim", "değişken a\ndeğişken b = boş\nyazdır(a, b, metin(b), \"x={a}\", [boş, boş])\na = 42\nyazdır(a, a == boş, a == 42)\n"),
    ("bos_dogruluk_esitlik_secim_icinde", "değişken x = boş\neğer yanlış ise\n    x = 1\nyazdır(değil boş, boş veya 5, boş ve 5, 5 ve boş, boş == 0, boş == \"\", boş == yanlış, boş == [])\nyazdır(boş içinde [1, boş, 2], boş içinde [1, 2], boş içinde \"arı\")\nx değerine göre\n    1 ise yazdır(\"bir\")\n    boş ise yazdır(\"boşmuş\")\n    değilse yazdır(\"yok\")\n"),
    ("bossa_ve_kisa_devre", "değişken n = 0\nişlev yan()\n    n += 1\n    döndür 99\ndeğişken a = boş\ndeğişken b = 0\ndeğişken c = \"\"\ndeğişken d = []\nyazdır(a boşsa 42, b boşsa 42, c boşsa \"x\", d boşsa [1], boş boşsa boş)\nyazdır(5 boşsa yan(), n, boş boşsa yan(), n)\ndeğişken x = 10\neğer yanlış ise\n    x = boş\nyazdır(x boşsa yan(), n)\nx = boş\nyazdır(x boşsa yan(), n)\n"),
    ("bos_mu_ve_deger_al", "değişken x = 5\neğer yanlış ise\n    x = boş\nyazdır(boş_mu(boş), boş_mu(0), boş_mu(0.0), boş_mu(\"\"), boş_mu([]), boş_mu(yanlış), boş_mu(\"a\"), boş_mu([1]))\nyazdır(değer_al(x) + 1, değer_al(10))\n"),
    ("deger_al_bos_hatasi", "değişken x = 5\nx = boş\nyazdır(değer_al(x))\n"),
    ("deger_dondurmeden_biten_islev", "işlev f(x)\n    eğer x > 0 ise\n        döndür 1\nyazdır(f(1))\nyazdır(f(-1))\n"),
    ("degersiz_islev_ve_yazdir_sonucu", "işlev f()\n    yazdır(\"a\")\ndeğişken x = f()\ndeğişken y = yazdır(\"b\")\nyazdır(x, y, x == boş, y boşsa 7)\n"),
    ("belki_ozyineleme_ve_ciplak_dondur", "işlev ara(l, i, aranan)\n    eğer i > uzunluk(l) ise\n        döndür boş\n    eğer l[i] == aranan ise\n        döndür i\n    döndür ara(l, i + 1, aranan)\nişlev say(n)\n    eğer n <= 0 ise\n        döndür\n    yazdır(n)\n    say(n - 1)\ndeğişken k = ara([10, 20, 30], 1, 20)\nyazdır(k, ara([10, 20, 30], 1, 99), k + 1, say(2))\n"),
    ("belki_listeler_ve_ic_ice", "değişken lm = [\"a\", boş, \"b\\\"c\"]\ndeğişken ic = [[1, boş], boş, [2]]\ndeğişken l = 1 .. 3\nekle(l, boş)\nyazdır(lm, metin(lm), ic, ic == [[1.0, boş], boş, [2.0]], l, [boş] + [1])\n"),
    ("belki_koleksiyon_ve_golgeleme", "değişken m = \"arı\"\neğer yanlış ise\n    m = boş\ndeğişken l = [10, 20]\neğer yanlış ise\n    l = boş\nekle(l, 30)\nyazdır(uzunluk(m), m[1], uzunluk(l), toplam(l), en_büyük(l), [x * 2 her x için l])\ndeğişken g = 5\nişlev f()\n    yazdır(g)\n    değişken g = boş\n    g = 9\n    yazdır(g)\nf()\nyazdır(g)\n"),
    ("belki_hata_topla", "değişken x = 1\nx = boş\nyazdır(x + 1)\n"),
    ("belki_hata_uzunluk", "değişken x = \"a\"\nx = boş\nyazdır(uzunluk(x))\n"),
    # --- Aşama 2.6: kısa işlevler (=>), kapanışlar, işlev değerleri, boru hattı ve yüksek mertebeli yerleşikler ---
    ("kisa_islev_temel", "değişken f = (x) => x * 2\ndeğişken kare = x => x * x\ndeğişken k42 = () => 42\ndeğişken topla = (a, b) => a + b\nyazdır(f(3), f(2.5), kare(5), k42(), topla(3, 4), ((x) => x + 1)(10))\n"),
    ("kisa_islev_kapanis_ve_degisim", "işlev ekleyici(n)\n    döndür (x) => x + n\nişlev yap()\n    değişken k = 10\n    değişken f = (x) => x + k\n    k = 20\n    döndür f\nişlev gec()\n    değişken f = () => v\n    değişken v = 77\n    döndür f\ndeğişken fs = [() => x her x için [1, 2]]\nyazdır(ekleyici(5)(1), ekleyici(0.5)(2), yap()(1), gec()(), fs[0](), fs[1]())\n"),
    ("kisa_islev_ic_ice_ve_bileske", "değişken f = a => b => c => a + b * c\nişlev bileske(f1, f2)\n    döndür x => f1(f2(x))\ndeğişken h = bileske(x => x * 2, x => x + 3)\nyazdır(f(1)(2)(3), h(4), h(10))\n"),
    ("islev_deger_adli_ve_kimlik", "işlev uygula(fn, x)\n    döndür fn(x)\nişlev iki_kat(n)\n    döndür n * 2\ndeğişken a = iki_kat\ndeğişken fs = [iki_kat, x => x + 0.5]\ndeğişken k1 = x => x + 1\ndeğişken k2 = k1\ndeğişken k3 = x => x + 1\nyazdır(uygula(x => x + 1, 5), uygula(iki_kat, 5), uygula(s => s + \"!\", \"arı\"))\nyazdır(fs[0](3), fs[1](3), a == iki_kat, k1 == k2, k1 == k3, metin(iki_kat), metin(k1), değil k1, boş_mu(k1))\n"),
    ("kisa_islev_ozyineleme", "değişken fak = boş\nfak = n => n <= 1 ise 1 yoksa n * fak(n - 1)\nişlev yerel_fak(m)\n    değişken g = boş\n    g = n => n <= 1 ise 1 yoksa n * g(n - 1)\n    döndür g(m)\nyazdır(fak(5), yerel_fak(6))\n"),
    ("kisa_islev_belki_ve_bos_cagri", "değişken f = boş\neğer doğru ise\n    f = x => x + 1\ndeğişken g = boş\neğer yanlış ise\n    g = x => x + 2\nyazdır(f(5), (g boşsa f)(10))\nyazdır(g(5))\n"),
    ("esle_suz_suzul_hepsi_herhangi_boru", "değişken sayac = 0\nişlev cift_bak(x)\n    sayac += 1\n    döndür x % 2 == 0\ndeğişken l = [1, 2, 3, 4, 5]\ndeğişken y = l\nsüzül(y, n => n > 2)\nyazdır(l, y)\nyazdır(eşle([1, 2, 3], n => n * 10), süz(\"a1b2ç\", h => h >= \"a\"), eşle(\"ab\", h => h + \"!\"))\nyazdır([1, 2, 3, 4].süz(x => x > 1).eşle(x => x * x), [1, 2, 3] -> süz(x => x > 1) -> eşle(x => x * 10), 5 -> (x => x * 3))\nyazdır(hepsi_mi([2, 3, 4], cift_bak), sayac, herhangi_mi([1, 4, 6], cift_bak), sayac, hepsi_mi([1, 0], boş), herhangi_mi([0, 1], boş))\n"),
    ("esle_bos_hatasi", "değişken f = x => x + 1\nf = boş\nyazdır(eşle([1], f))\n"),
    # --- Aşama 2.7: sözlükler (sıralı karma tablo, tek türlü anahtar/değer) ---
    ("sozluk_temel_ve_sira", "değişken bos_s = {}\nyazdır(bos_s, metin(bos_s), uzunluk(bos_s), boş_mu(bos_s), değil bos_s)\ndeğişken s = {\"a\": 1, \"b\": 2, \"a\": 3}\ns[\"c\"] = 4\ns[\"b\"] += 10\nçıkar(s, \"a\")\nsil(s, \"b\")\ns[\"a\"] = 99\nyazdır(s, metin(s), \"{s}\", uzunluk(s), anahtarlar(s), değerler(s), \"a\" içinde s, \"z\" içinde s, \"a\" içinde {})\n"),
    ("sozluk_takma_ad_ve_genisleme", "değişken a = {\"x\": 1}\ndeğişken b = a\nb[\"y\"] = 2.5\nyazdır(a, b)\ndeğişken e1 = {}\ndeğişken e2 = e1\ne2[\"k\"] = 42\nyazdır(e1, e2, e1 == e2)\ndeğişken sm = {\"a\": \"mer\"}\nsm[\"a\"] += \"haba\"\ndeğişken sl = {\"a\": [1, 2]}\nsl[\"a\"] += [3]\ndeğişken sg = {\"a\": 5}\nsg[\"a\"] /= 2\nyazdır(sm, sl, sg)\n"),
    ("sozluk_tam_gercek_ve_esitlik", "değişken s = {1: \"bir\", 2: \"iki\"}\nyazdır(s[1], s[1.0], 1.0 içinde s, 3.0 içinde s)\ndeğişken g = {0.0: \"a\", -0.0: \"b\", 1.0: \"c\"}\ng[0] = \"C\"\nyazdır(g, uzunluk(g), {1: \"a\"} == {1.0: \"a\"}, {\"x\": 1, \"y\": 2} == {\"y\": 2, \"x\": 1}, {\"x\": [1, 2]} == {\"x\": [1.0, 2.0]})\ndeğişken k1 = {boş: 1, 1: 2}\ndeğişken k2 = {1: 2}\nyazdır(k1 == k2, {1: 2} == {1.0: 2})\ns değerine göre\n    durum {2: \"iki\", 1: \"bir\"} ise yazdır(\"eslesti\")\n    değilse yazdır(\"hayir\")\n"),
    ("sozluk_her_kume_kapanis_boru", "değişken s = {\"bir\": 1, \"iki\": 2, \"üç\": 3}\nher k içinde s:\n    yazdır(k, s[k])\nher k, v içinde s:\n    yazdır(k + \"=\" + metin(v))\nyazdır([k + \"!\" her k için s])\ndeğişken fns = [() => k her k için s]\nher f içinde fns:\n    yazdır(f())\ndeğişken ops = {\"art\": x => x + 1, \"kat\": x => x * 2}\nyazdır(ops[\"art\"](5), ops[\"kat\"](5), s -> değerler -> süz(x => x > 1) -> eşle(x => x * 10))\n"),
    ("sozluk_turler_belki_ve_islev", "işlev topla_deger(d)\n    değişken t = 0\n    her k, v içinde d:\n        t += v\n    döndür t\nişlev bul(bayrak)\n    eğer bayrak ise\n        döndür {\"x\": 42}\n    döndür boş\ndeğişken m = {doğru: 1, yanlış: 0}\ndeğişken bn = {boş: \"hiç\"}\ndeğişken bm = {\"a\": \"x\", \"b\": boş}\ndeğişken a = bul(doğru)\ndeğişken b = bul(yanlış)\nyazdır(topla_deger(m), m, bn, bn[boş], bm, metin(bm), a, b, (b boşsa {\"x\": 0})[\"x\"])\ndeğişken bos_s = {}\nyazdır(anahtarlar(bos_s), değerler(bos_s), [k her k için bos_s])\n"),
    ("sozluk_rehash_stres", "değişken s = {}\n1 .. 200 arası her i için:\n    s[metin(i)] = i * 2\n1 .. 150 arası her i için:\n    sil(s, metin(i))\n1 .. 100 arası her i için:\n    s[metin(i)] = i * 3\n1 .. 100 arası her i için:\n    s[\"gecici\"] = i\n    sil(s, \"gecici\")\nyazdır(uzunluk(s), s[\"1\"], s[\"100\"], s[\"151\"], s[\"200\"])\n"),
    ("sozluk_hata_anahtar_yok", "değişken s = {1: \"a\", 1.5: \"b\"}\nyazdır(s[2.5])\n"),
    ("sozluk_hata_mantik_yok", "değişken s = {doğru: 1}\nyazdır(s[yanlış])\n"),
    ("sozluk_hata_cikar_yok", "değişken s = {\"a\": 1}\nçıkar(s, \"z\")\n"),
    ("sozluk_hata_bilesik_yok", "değişken s = {\"a\": 1}\ns[\"z\"] += 1\n"),
    ("sozluk_hata_belki_bos_erisim", "değişken s = {\"a\": 1}\ns = boş\nyazdır(s[\"a\"])\n"),
    # --- Aşama 2.8: kalıp / hücre, kurucu, metotlar, bağlı metot, öz-yinelemeli yapılar ---
    ("kalip_temel_ve_hucre", "kalıp Nokta:\n    x = 0\n    y = 0\nhücre Dikdörtgen:\n    en = 1\n    boy = 1\n    işlev alan(bu):\n        döndür bu.en * bu.boy\n    işlev büyüt(oran):\n        bu.en *= oran\n        kendisi.boy *= oran\n        döndür bu\ndeğişken a = Nokta()\ndeğişken b = Nokta(3)\ndeğişken c = Nokta(3, 4)\ndeğişken d = Dikdörtgen(3, 4)\nyazdır(a, b, c, metin(c), \"{c}\", a == a, a == b, boş_mu(a), değil a, [a, c])\nd.büyüt(2.5)\nyazdır(d, d.alan())\n"),
    ("kalip_kur_bu_kendisi_ve_alternatif", "kalıp Kutu:\n    ad = \"\"\n    deger = 0\n    işlev kur(bu, a, d):\n        bu.ad = a\n        eğer d < 0 ise\n            bu.deger = -1\n            döndür 999\n        kendisi.deger = d\n    işlev artir(n):\n        bu.deger += n\n        döndür kendisi.deger\n    işlev ozet(kendisi):\n        döndür \"{kendisi.ad}:{kendisi.deger}\"\nkalıp Kisi:\n    işlev başlat(bu, ad, yas):\n        yazdır(bu)\n        bu.ad = ad\n        bu.yas = yas\nkalıp S:\n    v = 0\n    işlev oluştur(x):\n        bu.v = x * 2\ndeğişken k1 = Kutu(\"bal\", 10)\ndeğişken k2 = Kutu(\"bos\", -5)\ndeğişken p = Kisi(\"Ali\", 12)\nyazdır(k1, k1.artir(5), k1.ozet(), k2, p, S(4))\n"),
    ("kalip_takma_ad_taze_varsayilan_genisleme", "değişken x = 100\nkalıp K:\n    x = 10\n    y = x + 5\n    l = []\n    s = {}\ndeğişken a = K()\ndeğişken b = a\ndeğişken c = K(2)\nb.x = 2.5\nekle(b.l, 1)\nekle(a.l, 0.5)\nb.s[\"a\"] = 10\na.s[\"b\"] = 2.5\nyazdır(x, a, b, c, a == b, a == c)\n"),
    ("kalip_bagli_liste_agac_ve_graf", "kalıp Dugum:\n    deger = 0\n    sonraki = boş\n    komsular = []\nkalıp Agac:\n    val = 0\n    sol = boş\n    sag = boş\nişlev agac_ekle(kok, v):\n    eğer kok == boş ise\n        döndür Agac(v, boş, boş)\n    eğer v < kok.val ise\n        kok.sol = agac_ekle(kok.sol, v)\n    değilse\n        kok.sag = agac_ekle(kok.sag, v)\n    döndür kok\nişlev gez(kok, out):\n    eğer kok == boş ise\n        döndür\n    gez(kok.sol, out)\n    ekle(out, kok.val)\n    gez(kok.sag, out)\ndeğişken bas = boş\n1 .. 4 arası her i için:\n    bas = Dugum(i * 10, bas)\ndeğişken t = 0\ndeğişken cur = bas\niken cur != boş yap:\n    t += cur.deger\n    cur = cur.sonraki\nekle(bas.komsular, Dugum(99, boş))\ndeğişken kok = boş\nher v içinde [5, 2, 7, 1, 3]:\n    kok = agac_ekle(kok, v)\ndeğişken sirali = []\ngez(kok, sirali)\nyazdır(t, bas.komsular[0].deger, sirali)\n"),
    ("kalip_metot_duck_typing_ve_ufcs", "işlev tanit(x):\n    döndür \"serbest\"\nkalıp Kedi:\n    ad = \"Minnoş\"\n    işlev ses(bu):\n        döndür bu.ad + \": miyav\"\n    işlev tanit():\n        döndür \"metot:\" + bu.ad\n    işlev temizlen(bu):\n        bu.ad = \"temiz\"\n        döndür bu\nkalıp Kopek:\n    ad = \"Karabaş\"\n    işlev ses(bu):\n        döndür bu.ad + \": hav\"\nişlev konustur(hayvan):\n    hayvan.ad += \"!\"\n    döndür hayvan.ses()\nişlev ozet(k):\n    döndür \"ozet:\" + k.ad\ndeğişken sayac = 0\nişlev kedi_uret():\n    sayac += 1\n    döndür Kedi()\ndeğişken k = Kedi()\nyazdır(konustur(k), konustur(Kopek()), k.tanit(), \"duz\".tanit(), k.ozet(), k.boş_mu())\nyazdır(kedi_uret().tanit(), sayac, k.temizlen())\n"),
    ("kalip_kapanis_bagli_metot_ve_alan_islev", "kalıp Sayac:\n    n = 0\n    işlev artir(bu, k):\n        bu.n += k\n        döndür bu.n\n    işlev ekle_im(k):\n        bu.n += k\n        döndür bu.n\n    işlev kapanis_yap(bu, carpan):\n        değişken ek = 1\n        döndür x => bu.n + x * carpan + ek\nkalıp Islemci:\n    işlev kur(bu, f):\n        bu.fn = f\ndeğişken s = Sayac(5)\ndeğişken f = s.artir\ndeğişken kp = s.kapanis_yap(2)\ns.n = 10\ndeğişken fs = [s.artir]\ndeğişken i = Islemci(x => x * 3)\nyazdır(f, metin(f), f == f, s.artir == s.artir, f(3), fs[0](2), kp(4))\nyazdır(eşle([1, 2, 3], s.ekle_im), s.n, i.fn(7))\n"),
    ("kalip_sozluk_esitlik_zincir_ve_belki", "kalıp Ic:\n    v = 1\n    l = [10, 20]\n    s = {\"k\": 5}\nkalıp Dis:\n    ic = Ic()\n    işlev ver_ic(bu):\n        döndür bu.ic\nkalıp A:\n    x = 1\nkalıp B:\n    x = 1\ndeğişken d = Dis()\nd.ic.v += 9\nd.ic.l[0] += 5\nd.ic.s[\"k\"] *= 4\nd.ver_ic().v += 100\ndeğişken a1 = A(1)\ndeğişken a2 = A(2)\ndeğişken b1 = B(1)\ndeğişken sz = {\"bir\": a1, \"iki\": a2}\ndeğişken o = boş\neğer yanlış ise\n    o = A(9)\nyazdır(d, sz[\"bir\"], \"bir\" içinde sz, a1 == A(1), a1 == a2, a1 == b1, a1 == boş, (o boşsa a1).x, eşle([a1, a2], k => k.x * 10))\na1 değerine göre\n    durum a2 ise yazdır(\"iki\")\n    durum A(1) ise yazdır(\"bir\")\n    değilse yazdır(\"yok\")\n"),
    ("kalip_hata_kur_eksik_alan", "kalıp K:\n    a = 1\n    işlev kur(bu, bayrak):\n        eğer bayrak ise\n            bu.ek = 42\n    işlev f(bu):\n        döndür bu.a\ndeğişken k1 = K(doğru)\ndeğişken k2 = K(yanlış)\nyazdır(k1, k1.ek, k2)\nyazdır(k2.ek)\n"),
    ("alan_olusma_sirasi",
     "kalıp K\n"
     "    işlev kur(a)\n"
     "        eğer a ise\n"
     "            bu.x = 1\n"
     "            bu.y = 2\n"
     "        değilse\n"
     "            bu.y = 3\n"
     "            bu.x = 4\n"
     "yazdır(K(doğru), K(yanlış), [K(yanlış)], K(doğru) == K(yanlış))\n"
     "kalıp Kişi\n"
     "    ülke = \"TR\"\n"
     "    işlev kur(ad)\n"
     "        bu.ad = ad\n"
     "        eğer ad == \"Ali\"\n"
     "            bu.yaş = 5\n"
     "        değilse\n"
     "            bu.şehir = \"İzmir\"\n"
     "            bu.yaş = 7\n"
     "    işlev evlen(eş)\n"
     "        bu.eş = eş\n"
     "        eş.eş = bu\n"
     "    işlev taşın(şehir)\n"
     "        bu.şehir = şehir\n"
     "a = Kişi(\"Ali\")\n"
     "b = Kişi(\"Ayşe\")\n"
     "a.taşın(\"Van\")\n"
     "yazdır(a, a == b, \"{b}\")\n"
     "a.evlen(b)\n"
     "yazdır(a, b)\n"
     "c = kopya(a)\n"
     "c.kopya_mı = doğru\n"
     "a.puan = 3\n"
     "c.puan = 3\n"
     "yazdır(c, a, a == c)\n"
     "dene\n"
     "    yazdır(b.puan)\n"
     "yakala h\n"
     "    yazdır(h)\n"
     "dene\n"
     "    b.puan += 1\n"
     "yakala h\n"
     "    yazdır(h)\n"
     "a.puan += 1\n"
     "yazdır(a.puan, a.şehir)\n"
     "yazdır(b.şehrim)\n"),
    ("alan_kurucuda_kesin_mi",
     "hepsi = []\n"
     "işlev dışarıdan(o)\n"
     "    o.a = \"dış\"\n"
     "    o.z = 0\n"
     "kalıp Dönen\n"
     "    işlev kur(n)\n"
     "        bu.a = n\n"
     "        eğer n > 1 ise döndür\n"
     "        bu.b = n\n"
     "    işlev tamamla()\n"
     "        bu.c = 1\n"
     "        bu.b = 2\n"
     "kalıp Veren\n"
     "    işlev kur(n)\n"
     "        dışarıdan(bu)\n"
     "        bu.b = n\n"
     "        bu.a = n\n"
     "kalıp Çağıran\n"
     "    işlev kur()\n"
     "        bu.a = 1\n"
     "        bu.b = bu.hesapla()\n"
     "        bu.c = 2\n"
     "    işlev hesapla()\n"
     "        bu.c = 5\n"
     "        döndür bu.a + 1\n"
     "kalıp Dallı\n"
     "    işlev kur(n)\n"
     "        eğer n == 0\n"
     "            bu.a = \"sıfır\"\n"
     "            bu.b = []\n"
     "        değilse eğer n == 1\n"
     "            bu.a = \"bir\"\n"
     "            bu.b = [1]\n"
     "        değilse\n"
     "            bu.a = \"çok\"\n"
     "            bu.b = [n]\n"
     "        bu.c = bu.a + \"!\"\n"
     "        yazdır(\"ara: {bu}\")\n"
     "        bu.d = bu.b\n"
     "kalıp Erken\n"
     "    işlev kur(n)\n"
     "        hepsi.ekle(bu)\n"
     "        bu.a = 10 // n\n"
     "        bu.b = n\n"
     "kalıp Açık\n"
     "    işlev kur(bu, kendisi)\n"
     "        kendisi.ek = 1\n"
     "        bu.a = kendisi\n"
     "kalıp Okuyan\n"
     "    işlev kur()\n"
     "        dene\n"
     "            yazdır(bu.a)\n"
     "        yakala h\n"
     "            yazdır(h)\n"
     "        bu.a = 1\n"
     "d = Dönen(5)\n"
     "yazdır(d, Dönen(1))\n"
     "d.tamamla()\n"
     "yazdır(d, Veren(3), Çağıran(), Dallı(0), Dallı(1), Dallı(2), Okuyan())\n"
     "dene\n"
     "    Erken(0)\n"
     "yakala h\n"
     "    yazdır(h, hepsi)\n"
     "hepsi[0].b = 1\n"
     "hepsi[0].a = 2\n"
     "yazdır(hepsi, Erken(2), hepsi[0] == hepsi[1])\n"
     "yazdır(Açık(Dönen(0)))\n"),
    ("alan_deger_alicisina_ekleme",
     "kalıp Daire\n"
     "    işlev kur(r)\n"
     "        bu.r = r\n"
     "kalıp Kare\n"
     "    işlev kur(a)\n"
     "        bu.a = a\n"
     "        bu.renk = \"kırmızı\"\n"
     "işlev boya(o, renk)\n"
     "    o.renk = renk\n"
     "    o.kat = 1\n"
     "    o.kat += 1\n"
     "    döndür o.kat\n"
     "l = [Daire(2), Kare(3), Daire(4)]\n"
     "her i, ş içinde l\n"
     "    ş.no = i\n"
     "    eğer i == 1 ise ş.renk = \"mavi\"\n"
     "yazdır(l)\n"
     "her ş içinde l\n"
     "    dene\n"
     "        yazdır(ş.renk)\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "l[0].renk = 5\n"
     "l[0].renk += 1\n"
     "yazdır(l[0].renk, l)\n"
     "d = Daire(1)\n"
     "yazdır(boya(d, \"sarı\"), boya(l[2], \"ak\"), d, l)\n"
     "d.kat2 = x => x * 2\n"
     "d.boşluk = boş\n"
     "yazdır(d.kat2(4), d.boşluk)\n"
     "d.boşluk = [1]\n"
     "yazdır(d.boşluk)\n"
     "yazdır(l[1].rnk)\n"),
    ("bos_alicida_metot_cagrisi",
     "işlev iz(x)\n"
     "    yazdır(\"iz\", x)\n"
     "    döndür x\n"
     "kalıp K\n"
     "    yaş = 5\n"
     "    işlev ver(k)\n"
     "        döndür k\n"
     "    işlev iki(a, b = iz(9))\n"
     "        döndür a + b\n"
     "    işlev üç(bu, a, b = 1)\n"
     "        döndür a * b\n"
     "işlev bul(n)\n"
     "    eğer n == 0 ise döndür K()\n"
     "her n içinde [0, 1]\n"
     "    x = bul(n)\n"
     "    dene\n"
     "        yazdır(x.iki(iz(5)))\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "    dene\n"
     "        yazdır(x.iki(b: iz(1), a: iz(2)), x.üç(iz(4)))\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "    dene\n"
     "        yazdır(x.ver(iz(2), m: 5))\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "    dene\n"
     "        yazdır(x.üç(b: iz(3)))\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "    dene\n"
     "        yazdır(x.yaş(iz(1)))\n"
     "    yakala h\n"
     "        yazdır(h)\n"
     "yazdır(bul(1).üç())\n"),
    ("ayni_islev_baska_turlerle",
     "kalıp K\n"
     "    işlev uzunluk()\n"
     "        döndür 7\n"
     "kalıp D\n"
     "    ilk = 7\n"
     "işlev bul(n)\n"
     "    eğer n ise döndür K()\n"
     "işlev iz(x)\n"
     "    yaz(\"iz\", x)\n"
     "    döndür x\n"
     "işlev f(x)\n"
     "    uzunluk = 3\n"
     "    dene\n"
     "        döndür x.uzunluk()\n"
     "    yakala h\n"
     "        döndür h\n"
     "işlev g(x)\n"
     "    eğer tür(x) == \"metin\" ise uzunluk = 3\n"
     "    dene\n"
     "        döndür x.uzunluk()\n"
     "    yakala h\n"
     "        döndür h\n"
     "işlev k(x)\n"
     "    dene\n"
     "        ilk = [x, 1]\n"
     "        yaz(x.ilk(iz(1)))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    uzunluk = 5\n"
     "    dene\n"
     "        yaz((-x).uzunluk())\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz(say(x))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "yaz(f(\"abc\"), f(K()), f([1]))\n"
     "yaz(g(K()), g(\"abc\"), g(bul(1)), g(bul(0)), g([1]))\n"
     "k(boş)\n"
     "k(3)\n"
     "k(\"ab\")\n"
     "k(K())\n"
     "k(D())\n"
     "k({\"a\": 1})\n"
     "k(q => q)\n"
     "k(kesir(1, 2))\n"
     "k(kesir(4, 2))\n"),
    ("kesin_hata_bos_olabilen_islenen",
     "kalıp K\n"
     "    değer = 1\n"
     "işlev bk(n)\n"
     "    eğer n > 0 ise döndür K()\n"
     "işlev bt(n)\n"
     "    döndür (n > 0 ise 3 yoksa boş)\n"
     "işlev iz(x)\n"
     "    yaz(\"iz\", x)\n"
     "    döndür x\n"
     "işlev dene_(f)\n"
     "    dene\n"
     "        yaz(f())\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "her n içinde [0, 1]\n"
     "    k = bk(n)\n"
     "    t = bt(n)\n"
     "    dene_(() => t.uzunluk())\n"
     "    dene_(() => k.ekle(iz(1)))\n"
     "    dene_(() => ekle([1], t, iz(5)))\n"
     "    dene_(() => k(iz(2)))\n"
     "    dene_(() => t(iz(2)))\n"
     "    dene_(() => t[iz(0)])\n"
     "    dene_(() => t[iz(0):1])\n"
     "    dene_(() => iz(1) içinde k)\n"
     "    dene_(() => -k)\n"
     "    dene_(() => iz(2) * k)\n"
     "    dene_(() => k * k)\n"
     "    dene_(() => k < t)\n"
     "    dene_(() => k + \"a\")\n"
     "    dene_(() => k == t)\n"
     "    dene_(() => [e * 2 her e için t])\n"
     "    dene_(() => [1, 2][k])\n"
     "    dene_(() => büyük_harf(t))\n"
     "    dene\n"
     "        t[iz(0)] = 5\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        t += k\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "yaz(bk(0) == bt(0), bk(1) == bt(1))\n"
     "yaz(bk(1) + 1)\n"),
    ("duran_islenen",
     "kalıp K\n"
     "    a = 1\n"
     "işlev iz(x)\n"
     "    yaz(\"iz\", x)\n"
     "    döndür x\n"
     "işlev f(x)\n"
     "    dene\n"
     "        yaz(iz(1) + -x)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz((-x)[iz(\"a\")], (-x).çıkar([1]))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz(iz(3) içinde -x)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz(uzunluk(-x, 1, 2))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        a = -x\n"
     "        a.b = 5\n"
     "        a[0] = 3\n"
     "        her q içinde a\n"
     "            yaz(q + \"a\" + 1)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        a, b = iz(x)\n"
     "        yaz(a, b)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "f([1, 2])\n"
     "f(\"ab\")\n"
     "f(boş)\n"
     "f(3)\n"
     "f({\"a\": 1})\n"
     "f({1, 2})\n"
     "f(K())\n"
     "f(q => q)\n"
     "işlev g(x)\n"
     "    dene\n"
     "        yaz(x[0].ekle())\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz(uzunluk(iz(2), x[iz(0)], iz(3)))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        yaz(iz(1) + x[5] * iz(\"a\"))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "g({})\n"
     "g([])\n"
     "işlev dur()\n"
     "    döndür [1][5]\n"
     "dene\n"
     "    yaz(uzunluk(dur(), 1, 2))\n"
     "yakala h\n"
     "    yaz(h)\n"),
    ("metin_carpi_gercek_ve_kesir_us",
     "işlev g(m, s)\n"
     "    dene\n"
     "        yaz(\"[{m * s}]\", s * m)\n"
     "        m *= s\n"
     "        yaz(m)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "işlev u(t, s)\n"
     "    dene\n"
     "        yaz(t ** s, t ** s + 1, tür(t ** s))\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "g(\"ab\", 2.0)\n"
     "g(\"ab\", 2.5)\n"
     "g(\"ab\", -1.0)\n"
     "g(\"ab\", kesir(4, 2))\n"
     "g(\"ab\", kesir(1, 2))\n"
     "u(4, kesir(1, 2))\n"
     "u(4, kesir(2, 1))\n"
     "u(kesir(4, 9), kesir(1, 2))\n"
     "u(kesir(4, 9), kesir(2, 1))\n"
     "u(-4, kesir(1, 2))\n"
     "u(0, kesir(-1, 1))\n"
     "u(0, kesir(-1, 2))\n"
     "u(doğru, kesir(1, 2))\n"
     "u(2.5, kesir(1, 2))\n"
     "v = json_çöz(\"[4, 2.5]\")\n"
     "u(v[0], kesir(1, 2))\n"
     "u(v[1], kesir(2, 1))\n"
     "x = 2.0\n"
     "yaz(x * \"ab\", 2 ** kesir(1, 2), kesir(1, 2) ** kesir(1, 2), \"b\" * 3.0)\n"),
    ("sozlukte_baska_tur_anahtar",
     "kalıp K\n"
     "    a = 1\n"
     "işlev bs(n)\n"
     "    eğer n > 0 ise döndür {\"b\": 2}\n"
     "işlev bl(n)\n"
     "    döndür (n > 0 ise [7, 8] yoksa boş)\n"
     "işlev dene_(g)\n"
     "    dene\n"
     "        yaz(g())\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "işlev f(x)\n"
     "    dene\n"
     "        x.değer = 5\n"
     "        yaz(x)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "    dene\n"
     "        x.değer += 5\n"
     "        yaz(x)\n"
     "    yakala h\n"
     "        yaz(h)\n"
     "s = {\"a\": 1, \"c\": 3}\n"
     "dene_(() => s[0])\n"
     "dene_(() => s[1.5])\n"
     "dene_(() => s[doğru])\n"
     "dene_(() => s[kesir(1, 2)])\n"
     "dene_(() => {1: 5}[\"a\"])\n"
     "dene_(() => {1: 5}[1.0])\n"
     "dene_(() => bs(1)[7])\n"
     "dene_(() => bs(0)[7])\n"
     "dene_(() => s[\"a\"])\n"
     "l = bl(1)\n"
     "yaz([l, \"a\"], toplam(l), l.toplam(), en_büyük(l), sırala(l), ortalama(l))\n"
     "dene_(() => toplam(bl(0)))\n"
     "her e içinde json_çöz(\"[4, null, \\\"a\\\", [1], \\{\\\"değer\\\": 1\\}]\")\n"
     "    f(e)\n"
     "    dene_(() => aralık(e))\n"
     "    dene_(() => uzunluk(e, 5))\n"
     "f(K())\n"
     "yaz(s[0] + 1)\n"),
    ("kalip_hata_belki_bos_oku", "kalıp K:\n    x = 1\ndeğişken k = K(5)\nk = boş\nyazdır(k.x)\n"),
    ("kalip_hata_belki_bos_atama", "kalıp K:\n    x = 1\ndeğişken k = K(5)\nk = boş\nk.x = 2\n"),
    ("kalip_hata_belki_bos_metot", "kalıp K:\n    x = 1\n    işlev f(bu):\n        döndür bu.x\ndeğişken k = K(5)\nk = boş\nyazdır(k.f())\n"),
    ("kalip_hata_belki_islev_alani", "kalıp K:\n    işlev kur(bu, f):\n        bu.fn = f\ndeğişken k = K(x => x + 1)\nk.fn = boş\nyazdır(k.fn(4))\n"),
    # 2026-11-30: ';' deyim ayırıcı ve boru hattında '_' yer tutucusu (ayrıştırıcı düzeyinde; derleyici ek iş yapmaz)
    ("noktali_virgul_ayirici", "a = 1; b = 2; yazdır(a + b)\neğer a < b ise\n    x = a * 10; y = b * 10\n    yazdır(x, y);\nyazdır(\"son\")\n"),
    ("yeni_coklu_atama", "a, b = 1, 2\na, b = b, a\nl = [3, 4, 5]\nl[0], l[2] = l[2], l[0]\nx, y, z = l\ndeğişken ilk, ikinci = \"çğ\"\nyazdır(a, b, l, x, y, z, ilk, ikinci)\n"),
    ("yeni_secim_araligi_ve_coklu_desen", "1 .. 12 arası her i için\n    i değerine göre:\n        1 .. 3, 10 ise yazdır(i, \"A\")\n        durum 4, 5 ise yazdır(i, \"B\")\n        değilse yazdır(i, \"-\")\nh = \"ç\"\nh değerine göre:\n    \"a\" .. \"c\" ise yazdır(\"a-c\")\n    \"ç\" .. \"f\" ise yazdır(\"ç-f\")\n"),
    ("yeni_secim_ifadesi", "işlev not_ver(p) = p değerine göre:\n    85 .. 100 ise \"Pekiyi\"\n    70 .. 84.5 ise \"İyi\"\n    değilse \"Diğer\"\nyazdır(not_ver(92), not_ver(80), not_ver(10))\nx = 5\nr = seç x:\n    5 ise \"beş\"\n    değilse \"?\"\nyazdır(r)\n"),
    # Eğitim kipinde 'ad[i](...)' her zaman indeks + çağrıdır (genel tür argümanı yalnız sistem kipinde)
    ("indeks_sonrasi_cagri", "islevler = [(x) => x + 1, (x) => x * 2]\ni = 1\nyazdır(islevler[i](5))\ns = {\"a\": (x) => x - 1}\nk = \"a\"\nyazdır(s[k](5), islevler[0](5))\n"),
    ("boru_yer_tutucu", "işlev çıkar2(a, b)\n    döndür a - b\nişlev f(a, b)\n    döndür a * 10 + b\nyazdır(10 -> çıkar2(_, 3), 10 -> çıkar2(3, _), 10 -> çıkar2(3), 7 -> f(b: _, a: 1), 7 |> f(2, _))\n"),
    # 2026-12-17: 'yaz' ekrana yazmanın asıl adı, 'yazdır'/'yazdir' eş adı; kullanıcının 'yaz' tanımı yerleşiği gölgeler
    ("yaz_es_adlari", "yaz(\"bal\", 1, 2.5, doğru, boş, [1, 2])\nyaz()\nyazdır(\"eş\")\nyazdir(\"ascii\")\n10 -> yaz\n\"nokta\".yaz()\nişlev f()\n    yaz(\"iç\")\n    döndür 1\nyaz(f(), \"{f()}\")\n"),
    ("yaz_kullanici_tanimi", "işlev yaz(x)\n    yazdır(\"<\" + metin(x) + \">\")\nyaz(5)\n5 -> yaz\n"),
    ("yaz_degisken", "yaz = 30\nyazdır(yaz + 1)\n"),
    # Karma değerli kaplarda kalıp, işlev, küme ve kesir
    ("tur_degisimi", "değişken x = 5\nx = küme([1])\nyazdır(x)\n"),
    ("karisik_liste", "değişken l = [1, küme([1])]\nyazdır(l)\n"),
    ("karisik_ic_ice_liste", "değişken m = [[1], [küme([1])]]\nyazdır(m)\n"),
    ("sozluk_karisik_deger", "değişken s = {\"a\": 1, \"b\": küme([1])}\nyazdır(s)\n"),
    ("farkli_param_sayisi_islev", "değişken f = x => x + 1\nf = (a, b) => a + b\nyazdır(f(1))\n"),
    ("belki_uyumsuz_tur", "değişken x = boş\nx = 5\nx = küme([1])\nyazdır(x)\n"),
    ("karma_ve_degeri", "değişken x = 5\nyazdır(x ve küme([1]))\n"),
    ("kendini_iceren_islev",
     "f = x => x(x)\nyazdır(f(y => 5))\nfakt = (öz, n) => n < 2 ise 1 yoksa n * öz(öz, n - 1)\nyazdır(fakt(fakt, 5))\n"
     "Y = g => (x => x(x))(x => g(y => x(x)(y)))\nyazdır(Y(öz => n => n < 2 ise 1 yoksa n * öz(n - 1))(6))\n"),
    ("kendini_iceren_liste", "değişken l = []\nekle(l, l)\nyazdır(l)\n"),
    ("karsilikli_dongusel_liste", "değişken a = []\ndeğişken b = []\nekle(a, b)\nekle(b, a)\nyazdır(a)\n"),
    ("sozluk_kendini_iceren", "değişken s = {}\ns[\"a\"] = s\nyazdır(s)\n"),
    ("bos_kendini_iceren_liste", "değişken l = [boş]\nekle(l, l)\nyazdır(l)\n"),
    ("karisik_kesir_ve_json_hata",
     's = {"oran": kesir(1, 3), "k": {1, 2}, "n": 0}\n'
     'kalıp N:\n    x = 1\n'
     'x = kesir(1, 2); y = x; x = 0.5\n'
     'yazdır(s["oran"] + 1, 2 + s["oran"], -s["oran"], pay(s["oran"]), payda(s["oran"]), y, x, x + 1)\n'
     'yazdır(toplam([s["oran"], 1]), ortalama([s["oran"], 1]))\n'
     'l = [N(), {1}, x => x, s["oran"]]\n'
     'her o içinde l:\n    dene\n        yazdır(json_metin(o))\n    yakala h\n        yazdır(h)\n'),
    ("bagli_metot_varsayilanli", 'kalıp K:\n    a = 1\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken f = k.topla\nyazdır(f())\n'),
    ("varsayilanli_metot_degeri",
     "adım = 10\n"
     "işlev varsay()\n"
     "    yazdır(\"hesaplandı\")\n"
     "    döndür 3\n"
     "kalıp Sayaç\n"
     "    işlev kur(n)\n"
     "        bu.n = n\n"
     "    işlev artır(k = 1)\n"
     "        bu.n += k\n"
     "        döndür bu.n\n"
     "    işlev çok(a, b = adım, c = varsay())\n"
     "        döndür [bu.n, a, b, c]\n"
     "    işlev açık(bu, k = 5)\n"
     "        döndür bu.n + k\n"
     "    işlev hepsi(l)\n"
     "        döndür eşle(l, bu.artır)\n"
     "s = Sayaç(5)\n"
     "f = s.artır\n"
     "yazdır(f(), f(10), s.n, f, tür(f), f == s.artır)\n"
     "h = s.çok\n"
     "yazdır(h(1), h(1, 2, 3), h(1, c: 7))\n"
     "adım = 20\n"
     "yazdır(h(1))\n"
     "s = Sayaç(100)\n"
     "yazdır(f(), s.n, s.hepsi([1, 2]), eşle([1, 2], s.açık))\n"
     "g = s.açık\n"
     "yazdır(g(), g(1))\n"),
    ("varsayilanli_metot_degeri_alici",
     "kalıp Daire\n"
     "    işlev kur(r)\n"
     "        bu.r = r\n"
     "    işlev alan(k = 3)\n"
     "        döndür k * bu.r * bu.r\n"
     "kalıp Kare\n"
     "    işlev kur(a)\n"
     "        bu.a = a\n"
     "    işlev alan(k = 1, ek = 0)\n"
     "        döndür bu.a * bu.a * k + ek\n"
     "işlev yap(var)\n"
     "    yazdır(\"yap\")\n"
     "    döndür var ise Daire(5) yoksa boş\n"
     "l = [Daire(2), Kare(3)]\n"
     "her f içinde [ş.alan her ş için l]\n"
     "    yazdır(f(), f(2), f)\n"
     "t = {\"d\": Daire(2).alan, \"k\": Kare(2).alan, \"x\": x => x}\n"
     "yazdır(t[\"d\"](), t[\"k\"](5, ek: 100), t[\"k\"](ek: 7), t[\"x\"](1))\n"
     "f = yap(doğru).alan\n"
     "yazdır(f(), f(1))\n"
     "dene\n"
     "    f = yap(yanlış).alan\n"
     "    yazdır(\"gelmez\")\n"
     "yakala h\n"
     "    yazdır(h)\n"
     "her o içinde [Daire(1), \"metin\"]\n"
     "    dene\n"
     "        a = o.alan\n"
     "        yazdır(a(), a(k: 0))\n"
     "    yakala h\n"
     "        yazdır(h)\n"),
]

# Girdi okuyan programlar: (ad, kod, stdin). Yorumlayıcı ile derlenmiş ikili aynı girdiyle çalışır.
GIRDILI_PROGRAMLAR = [
    ("oku_istemli", "değişken ad = oku(\"Adın ne? \")\nyazdır(\"Merhaba\", ad)\ndeğişken b = girdi()\nyazdır(\"[\" + b + \"]\", uzunluk(b))\n", "Ali\nÇağrı Şen\n"),
    ("oku_dosya_sonu", "değişken a = oku(\"> \")\nyazdır(\"[\" + a + \"]\", uzunluk(a))\n", ""),
    ("oku_satir_sonu_cr", "değişken a = oku()\nyazdır(uzunluk(a))\n", "arı\r\n"),
    ("oku_tam_istem", "değişken n = oku(5)\nyazdır(n)\n", "bal\n"),
    ("sayi_oku_yeniden_sorar", "değişken y = sayı_oku(\"Yaş: \")\nyazdır(y + 1)\ndeğişken z = sayı_oku()\nyazdır(z * 2)\n", "abc\n12\n2,5\n"),
    ("sayi_oku_dosya_sonu", "değişken y = sayı_oku(\"Sayı: \")\nyazdır(y)\n", "x\n"),
    ("sayi_oku_yaziyla", "değişken y = sayı_oku()\nyazdır(y)\ndeğişken z = sayı_oku()\nyazdır(z, z + 1)\n", "kırk iki\neksi üç tam onda beş\n"),
    ("tahmin_dongusu", "değişken gizli = 7\ndeğişken deneme = 0\nsürekli tekrarla:\n    değişken c = oku(\"Tahmin: \")\n    eğer c == \"\" ise\n        kır\n    deneme += 1\n    eğer sayı(c) == gizli ise\n        yazdır(\"Bildin!\", deneme)\n        kır\n", "3\n9\n7\n"),
]

# Açık iletiyle reddedilmesi gerekenler: "henüz derlenemiyor" ya da (yorumlayıcı da duruyorsa) "Bu programda hata var"
RED_PROGRAMLAR = [
    # Aşama 3.4 açık retleri (Python TypeError / çapraz bool-sayı / S13 / metin dışı dosya yolu)
    ("a34_icerir_mi_metin_sayi", 'yazdır(içerir_mi("abc", 1))\n'),
    ("a34_icerir_mi_metin_bos", 'yazdır(içerir_mi("abc", boş))\n'),
    ("a34_icerir_mi_liste_anahtar_sozluk", 'yazdır(içerir_mi({"a": 1}, [1]))\n'),
    ("a34_siralan_s13_uc_arg_mantik", 'değişken l = [3, 1, 2]\nyazdır(sıralan(l, doğru, yanlış))\n'),
    # Varsayılanlı metodu/işlevi değer olarak kullanma: işlev değeri sabit sayıda argümanla çağrılır (Aşama 3.2b kapsam dışı)
    # Bildirimden önceki yazma küresele gider; küresel başka türde olduğundan derlenemez (sessizce yerele yazılmaz)
    ("golge_yazma_tur_farki", "b = 1\nişlev f():\n    b = \"x\"\n    değişken b = \"y\"\n    yazdır(b)\nf()\nyazdır(b)\n"),
    ("toplam_ic_ice_liste", "yazdır(toplam([[1, 2], [3]]))\n"),
    ("sozluk_noktayla_atama", "değişken s = {\"a\": 1}\ns.a = 5\nyazdır(s)\n"),
    ("kalip_ic_ice", "işlev f():\n    kalıp K:\n        x = 1\n    döndür 1\nyazdır(f())\n"),
    ("kalip_metotla_ayni_adli_alan", "kalıp N:\n    x = 1\n    işlev f()\n        döndür 1\ndeğişken n = N()\nn.f = 2\n"),
    ("kalip_dongude", "her i içinde [1, 2]\n    kalıp N:\n        x = i\n    yazdır(N())\n"),
    ("kalip_kucuktur", "kalıp N:\n    x = 1\nyazdır(N() < N())\n"),
    ("s4_ufcs_bildirim_oncesi_golge", "işlev iki(x):\n    döndür x * 2\nişlev dene_f():\n    a = (5).iki()\n    değişken iki = x => x + 100\n    döndür a + (5).iki()\nyazdır(dene_f())\n"),
    ("islev_kucuktur", "değişken f = x => x\ndeğişken g = x => x\nyazdır(f < g)\n"),
    ("sayiyi_cagir", "değişken x = 5\nyazdır(x(3))\n"),
    # İşlev indekslenemez: 'f[i](5)' eskiden sessizce f(5) gibi çalışıyordu
    ("islev_indeksleme", "işlev f(x):\n    döndür x * 3\ni = 0\nyazdır(f[i](5))\n"),
    ("suzul_metin", "süzül(\"ab\", h => h == \"a\")\n"),
    # Aşama 4.1 açık retler
    ("a41_pi_golge_oncesi_okuma", "yazdır(pi)\ndeğişken pi = 5\nyazdır(pi)\n"),
]

# Derlenmiş programda tuzakla bitmesi gerekenler (bilinen farklar: 64 bit tam sayı)
TUZAK_PROGRAMLAR = [
    ("a41_kes_bol_int64_min_tasma", "değişken m = -9223372036854775807 - 1\nyazdır(kes_böl(m, -1))\n", "64 bit"),
    ("a41_sola_kaydir_64_bit_tasma", "yazdır(sola_kaydır(1, 63))\n", "64 bit"),
    ("a41_sola_kaydir_buyuk_n_tasma", "yazdır(sola_kaydır(1, 500))\n", "64 bit"),
    # Bilinen fark dene içinde yakalanmaz (yorumlayıcı orada hata vermez; derlenmiş program açık iletiyle durur)
    ("a33_dene_bilinen_fark_yakalanmaz", 'dene\n    değişken x = 9223372036854775807\n    x += 1\n    yazdır("taşmadı", x)\nyakala e\n    yazdır("yakalandı", e)\nyazdır("son")\n', "64 bit"),
    # Yığın koruması: sonsuz özyineleme iletisiz SIGSEGV yerine açık iletiyle durur; sınır yorumlayıcınınkinden farklı
    # olduğundan dene ile yakalanmaz. Kuyruk özyinelemesi -fno-optimize-sibling-calls sayesinde sonsuz döngüye dönmez.
    ("a33_ozyineleme_dene_icinde_yakalanmaz", 'işlev f(n):\n    döndür f(n + 1) + 1\ndene\n    yazdır(f(0))\nyakala e\n    yazdır("yakalandı:", e)\nişlev derinlik(n):\n    eğer n == 0 ise\n        döndür 0\n    döndür derinlik(n - 1) + 1\ndene\n    yazdır(derinlik(3000))\nyakala e\n    yazdır("3000:", e)\nyazdır("son")\n', "yığın sınırı aşıldı"),
    ("ozyineleme_kalip_alaninda", "kalıp A\n    b = B()\nkalıp B\n    a = A()\nyazdır(A())\n", "'A' işlevi kendini çok fazla çağırdı; derlenmiş programın"),
    ("ozyineleme_kurulusta", "kalıp K\n    işlev kur(n)\n        bu.n = K(n + 1)\nyazdır(K(1))\n", "'K' işlevi kendini çok fazla çağırdı; derlenmiş programın"),
    ("ozyineleme_kisa_islev", "işlev kur()\n    g = x => g(x + 1)\n    döndür g\nyazdır(kur()(1))\n", "'g' işlevi kendini çok fazla çağırdı; derlenmiş programın"),
    ("ozyineleme_alandaki_kisa_islev", "kalıp K\n    a = boş\nk = K()\nk.a = (x, n = 1) => k.a(x + n)\nyazdır(k.a(1))\n", "'a' işlevi kendini çok fazla çağırdı; derlenmiş programın"),
    ("ozyineleme_kuyruk_cagrisi_sonsuz", 'işlev f(n):\n    döndür f(n + 1)\nyazdır(f(0))\n', "yığın sınırı aşıldı"),
    ("tasma_64_bit", "değişken x = 1\n70 kez tekrarla:\n    x *= 2\nyazdır(x)\n", "64 bit"),
    ("negatif_us", "değişken e = -1\nyazdır(2 ** e)\n", "Negatif üs"),
    ("buyuk_gercek_taban_bolme", "değişken b = 10.0 ** 30\nyazdır(b // 1)\n", "64 bit"),
    ("s2_sabit_yeniden_tanim", "sabit x = 1\nsabit x = 2\nyazdır(x)\n", "bir sabittir"),
    ("s2_yerel_sabit_ezme", "işlev f():\n    sabit x = 1\n    değişken x = 2\n    döndür x\nyazdır(f())\n", "bir sabittir"),
    ("s5_metin_tekrar_tasma", 'yazdır("ab" * 4611686018427387904)\n', "derlenmiş programın sınırını aştı"),
    ("s6_sozluk_dongude_degisim", 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n', "sözlük boyutu değiştirilemez"),
    ("s9_sifir_negatif_us", "yazdır(0 ** -1)\n", "Sıfırın negatif kuvveti"),
    ("s10_cok_derin_yazdirma", "kalıp Dugum:\n    sonraki = boş\nd = Dugum()\n300000 kez tekrarla:\n    d = Dugum(d)\nyazdır(d)\n", "çok derin"),
    ("s14_tanimsiz_ufcs_alici_sirasi", "(1 / 0).olmayan()\n", "Sıfıra bölme"),
    ("karisik_metotla_ayni_adli_alan", "kalıp K:\n    x = 1\n    işlev f()\n        döndür 1\nl = [K(), 2]\nl[0].f = 5\n", "yeni alan eklenemez"),
]


@unittest.skipUnless(C_DERLEYICI, "C derleyicisi (cc/gcc/clang) bulunamadı")
class TestTurCikarimliDerleme(unittest.TestCase):
    def setUp(self):
        self.dizin = tempfile.mkdtemp(prefix="petek_derleme_test_")

    def tearDown(self):
        shutil.rmtree(self.dizin, ignore_errors=True)

    def _yaz(self, ad, kod):
        yol = os.path.join(self.dizin, ad + ".bal")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        return yol, os.path.join(self.dizin, ad + "_ikili")

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yorumlayici_ile_ayni_cikti(self):
        for ad, kod in AYNI_PROGRAMLAR:
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertEqual(d_rc, 0, f"derlenemedi:\n{d_cikti}")
                r_rc, r_cikti = _yorumla(yol)
                c_rc, c_cikti = _calistir(ikili)
                self.assertEqual(c_cikti, r_cikti)
                self.assertEqual(c_rc != 0, r_rc != 0)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_tanimsiz_ad_onerisi_yorumlayici_ile_ayni(self):
        """Tanımsız ad önerisi derlenmiş programda da aynı: değer konumunda dil sabitleri, işlevde yereller,
        parametreler, döngü ve küme kurucu değişkenleri, kapanış, metotta 'bu'/'kendisi', önceki alanlar."""
        from petek.tests.test_petek import TestAdOnerisiVeKalitim
        for i, (kod, aranan, _o) in enumerate(TestAdOnerisiVeKalitim.KAPSAM_VAKALARI):
            with self.subTest(kod=kod):
                yol, ikili = self._yaz(f"oneri_{i}", kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertEqual(d_rc, 0, f"derlenemedi:\n{d_cikti}")
                r_rc, r_cikti = _yorumla(yol)
                c_rc, c_cikti = _calistir(ikili)
                self.assertIn(f"'{aranan}'", r_cikti)
                self.assertEqual(c_cikti, r_cikti)
                self.assertNotEqual(c_rc, 0)

    def test_hata_iletisi_standart_hataya(self):
        """Derlenmiş programda da (iki sayı kipinde) çalışma hatası standart hataya, önceki çıktı standart çıktıya
        yazılır ve yorumlayıcınınkiyle aynıdır; derleyicinin reddi de standart hataya düşer."""
        yol, ikili = self._yaz("akis", 'yazdır("önce")\nl = [1, 2]\nyazdır(l[5])\n')
        r = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL)
        self.assertEqual((r.returncode, r.stdout), (1, "önce\n"), r.stderr)
        self.assertIn("Satır 3", r.stderr)
        for kip in [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else []):
            with self.subTest(kip=" ".join(kip) or "kesin"):
                d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                                   text=True, timeout=180, stdin=subprocess.DEVNULL)
                self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
                self.assertEqual((c.returncode, c.stdout), (1, "önce\n"), c.stderr)
                self.assertEqual(_temizle(c.stderr), _temizle(_uyarisiz(r.stderr)))
        yol, ikili = self._yaz("akis_red", 'yazdır("önce"\n')
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili], capture_output=True, text=True,
                           timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual((d.returncode, d.stdout), (1, ""))
        self.assertIn("Sözdizim Hatası", d.stderr)
        self.assertFalse(os.path.exists(ikili))

    def test_desteklenmeyen_yapilar_acikca_reddedilir(self):
        for ad, kod in RED_PROGRAMLAR:
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertNotEqual(d_rc, 0)
                _ret_dogrula(self, yol, d_cikti)
                self.assertNotIn("error:", d_cikti)  # C derleyici hatası sızmamalı
                self.assertFalse(os.path.exists(ikili))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_bilinen_farklar_tuzakla_biter(self):
        for ad, kod, parca in TUZAK_PROGRAMLAR:
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertEqual(d_rc, 0, d_cikti)
                c = subprocess.run([ikili], capture_output=True, text=True, timeout=60)
                self.assertNotEqual(c.returncode, 0)
                self.assertIn(parca, _temizle(c.stdout + c.stderr))

    @unittest.skipUnless(_MPDEC_VAR and os.name == "posix", "libmpdec-dev ve POSIX gerekir")
    def test_genis_yiginda_cok_derin_yazdirma_tuzakla_biter(self):
        """Python 3.10/3.11'de ayrıştırıcı C yığınını 64 MB'ye çıkarır; alt süreç de bu sınırı devralır.
        Çok derin yazdırma geniş yığında da karesel metin biriktirmeye düşmeden hemen tuzakla durmalıdır."""
        import resource

        def genis_yigin():
            yumusak, kati = resource.getrlimit(resource.RLIMIT_STACK)
            hedef = (64 << 20) if kati == resource.RLIM_INFINITY else min(64 << 20, kati)
            if yumusak != resource.RLIM_INFINITY and yumusak < hedef:
                resource.setrlimit(resource.RLIMIT_STACK, (hedef, kati))

        kod = "kalıp Dugum:\n    sonraki = boş\nd = Dugum()\n300000 kez tekrarla:\n    d = Dugum(d)\nyazdır(d)\n"
        yol, ikili = self._yaz("s10_genis_yigin", kod)
        d_rc, d_cikti = _derle(yol, ikili)
        self.assertEqual(d_rc, 0, d_cikti)
        c = subprocess.run([ikili], capture_output=True, text=True, timeout=15, preexec_fn=genis_yigin)
        self.assertNotEqual(c.returncode, 0)
        self.assertIn("çok derin", _temizle(c.stdout + c.stderr))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_girdi_okuyan_programlar(self):
        for ad, kod, girdi in GIRDILI_PROGRAMLAR:
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertEqual(d_rc, 0, f"derlenemedi:\n{d_cikti}")
                r_rc, r_cikti = _yorumla(yol, girdi)
                c_rc, c_cikti = _calistir(ikili, girdi)
                self.assertEqual(c_cikti, r_cikti)
                self.assertEqual(c_rc != 0, r_rc != 0)

    def test_hizli_gercek_sayi_oku(self):
        kod = "değişken y = sayı_oku()\nyazdır(y * 2, y / 4)\n"
        yol, ikili = self._yaz("hizli_sayi_oku", kod)
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"], capture_output=True, text=True, timeout=180)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        self.assertEqual(_calistir(ikili, "x\n2,5\n")[1], _yorumla(yol, "x\n2,5\n")[1])

    def test_hizli_gercek_double_ile_derler(self):
        kod = "değişken t = 0\n1 .. 10 arası her i için:\n    t += i / 4\nyazdır(t, 1 / 3)\n"
        yol, ikili = self._yaz("hizli_gercek", kod)
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"], capture_output=True, text=True, timeout=180)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        self.assertEqual(_calistir(ikili)[1], _yorumla(yol)[1])

    def test_s9_hizli_gercek_us_ve_yuvarla_guvenligi(self):
        for ad, kod, parca in (
            ("s9_hg_sifir_neg", "yazdır(0.0 ** -1.0)\n", "Sıfırın negatif kuvveti"),
            ("s9_hg_karmasik", "yazdır((-2.0) ** 0.5)\n", "Karmaşık sayı"),
            ("s9_hg_tasma", "yazdır(10.0 ** 400)\n", "Sayı sınırı aşıldı"),
        ):
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"], capture_output=True, text=True, timeout=180)
                self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                c = subprocess.run([ikili], capture_output=True, text=True, timeout=60)
                self.assertNotEqual(c.returncode, 0)
                self.assertIn(parca, _temizle(c.stdout + c.stderr))

        yol, ikili = self._yaz("s9_hg_yuvarla_400", "yazdır(yuvarla(3.14, 400))\n")
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"], capture_output=True, text=True, timeout=180)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        self.assertEqual(_calistir(ikili), (0, "3.14"))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_s1_s2_s4_s5_s6_s11_s14_regresyon(self):
        programlar = [
            ("s1_kisa_islev_dis_cagri", "işlev artir(x):\n    döndür x + 1\nk = a => artir(a) * 2\nyazdır(k(5))\n"),
            ("s2_yerel_sabit_yalitimi", "sabit x = 1\nişlev f():\n    sabit x = 10\n    döndür x\nişlev g():\n    değişken x = 20\n    x = 30\n    döndür x\nyazdır(f(), g(), f(), x)\n"),
            ("s4_ufcs_yerel_golge", "işlev iki(x):\n    döndür x * 2\nişlev dene_f():\n    değişken iki = x => x + 100\n    döndür (5).iki()\nyazdır(dene_f())\n"),
            ("s5_aralik_int64_max", "sayac = 0\niçin i = 9223372036854775806..9223372036854775807:\n    sayac += 1\nyazdır(sayac)\n"),
            ("s6_sozluk_dongude_kir", 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n    kır\nyazdır(uzunluk(s))\n'),
            ("s11_bos_liste_monomorf", 'işlev gecir(x):\n    döndür x\na1 = gecir([10])\na = []\nb = []\nc = gecir(a)\nd = gecir(b)\nekle(a, "merhaba")\nekle(d, 42)\nyazdır(a1, c, b)\n'),
            ("s14_yerlesik_golge_renk", 'işlev renk(ad):\n    döndür "seçilen:" + ad\nyazdır(renk("mavi"))\n'),
        ]
        for ad, kod in programlar:
            with self.subTest(program=ad):
                yol, ikili = self._yaz(ad, kod)
                d_rc, d_cikti = _derle(yol, ikili)
                self.assertEqual(d_rc, 0, f"derlenemedi:\n{d_cikti}")
                r_rc, r_cikti = _yorumla(yol)
                c_rc, c_cikti = _calistir(ikili)
                self.assertEqual(c_cikti, r_cikti)
                self.assertEqual(c_rc != 0, r_rc != 0)

    def test_libmpdec_yalniz_gercek_sayida_gerekir(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        _c, gerek = c_uret_egitim_ayrintili("değişken x = 5\nyazdır(x * 2, x // 2, \"a\")\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken m = [[1, 2], [3]]\nyazdır(m == [[1, 2], [3]])\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken m = [[1.5]]\nyazdır(m)\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken m = [[1.5]]\nyazdır(m)\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken x = boş\nx = 5\nyazdır(x)\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken x = boş\nx = 1.5\nyazdır(x)\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(boş_mu(0.0))\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(boş_mu(0.0))\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken f = x => x + 1\nyazdır(f(2))\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken f = x => x + 0.5\nyazdır(f(2))\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken f = x => x + 0.5\nyazdır(f(2))\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken s = {\"a\": 1}\nyazdır(s)\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken s = {\"a\": 1.5}\nyazdır(s)\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken s = {1.5: \"a\"}\nyazdır(s)\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("değişken s = {1.5: \"a\"}\nyazdır(s)\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("kalıp K:\n    x = 1\nyazdır(K(2))\n")
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("kalıp K:\n    x = 1.5\nyazdır(K())\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("kalıp K:\n    x = 1.5\nyazdır(K())\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(1 / 3)\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(1 / 3)\n", hizli_gercek=True)
        self.assertFalse(gerek)
        # Aşama 3.4: sayı_yaz(tam) ve dosya_* libmpdec gerektirmez; C_DOSYA yalnız dosya_* kullanıldığında eklenir
        c_sade, gerek = c_uret_egitim_ayrintili("yazdır(sayı_yaz(42))\n")
        self.assertFalse(gerek)
        self.assertNotIn("p_egitim_dosya_oku", c_sade)
        self.assertNotIn("p_egitim_dosya_yaz", c_sade)
        self.assertNotIn("<sys/stat.h>", c_sade)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(sayı_yaz(3.5))\n")
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili("yazdır(sayı_yaz(3.5))\n", hizli_gercek=True)
        self.assertFalse(gerek)
        _c, gerek = c_uret_egitim_ayrintili('yazdır(yazıdan_sayı("kırk iki"))\n')
        self.assertTrue(gerek)
        _c, gerek = c_uret_egitim_ayrintili('yazdır(yazıdan_sayı("kırk iki"))\n', hizli_gercek=True)
        self.assertFalse(gerek)
        c_dosya, gerek = c_uret_egitim_ayrintili('yazdır(dosya_var_mı("ornek.txt"))\n')
        self.assertFalse(gerek)
        self.assertIn("p_egitim_dosya_var_mi", c_dosya)
        self.assertIn("<sys/stat.h>", c_dosya)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a34_dosya_yerlesikleri(self):
        with tempfile.TemporaryDirectory(prefix="petek_a34_dosya_") as td:
            f1 = os.path.join(td, "deneme.txt").replace("\\", "/")
            f_tr = os.path.join(td, "çiçek_arı.txt").replace("\\", "/")
            f_crlf = os.path.join(td, "satir_sonu.txt").replace("\\", "/")
            f_buyuk = os.path.join(td, "buyuk.txt").replace("\\", "/")
            f_yok = os.path.join(td, "olmayan.txt").replace("\\", "/")
            d_yol = td.replace("\\", "/")
            with open(f_crlf, "wb") as fh:
                fh.write("bir\r\niki\rüç\r\rson\r".encode("utf-8"))

            kod = (
                f'değişken sayac = 0\n'
                f'işlev yan(v):\n'
                f'    sayac += 1\n'
                f'    döndür v\n'
                f'kalıp Not:\n'
                f'    ad = "bal"\n'
                f'    puan = 10\n'
                f'yazdır(dosya_var_mı("{f1}"), dosya_var_mı(boş), dosya_var_mı(123), dosya_var_mı([1]))\n'
                f'yazdır(dosya_yaz("{f1}", "Merhaba 🐝\\n"))\n'
                f'yazdır(dosya_ekle("{f1}", [1, 2.5, 3]))\n'
                f'yazdır(dosya_ekle("{f1}", "\\n"))\n'
                f'yazdır(dosya_ekle("{f1}", {{"a": doğru, "b": boş}}))\n'
                f'yazdır(dosya_ekle("{f1}", "\\n"))\n'
                f'yazdır(dosya_ekle("{f1}", Not()))\n'
                f'yazdır(dosya_var_mı("{f1}"), dosya_oku("{f1}"))\n'
                f'yazdır(dosya_yaz("{f1}", "kısa"), dosya_oku("{f1}"))\n'
                f'yazdır(dosya_oku("{f_crlf}"))\n'
                f'yazdır(dosya_sil("{f1}"), dosya_var_mı("{f1}"), dosya_sil("{f1}"))\n'
                f'yazdır(dosya_yaz(yol: "{f_tr}", içerik: "Çiçek ve Arı"))\n'
                f'yazdır(dosya_oku(yol: "{f_tr}"), "{f_tr}".dosya_var_mı(), "{f_tr}".dosya_sil())\n'
                f'değişken kocaman = "0123456789abcdef" * 7000\n'
                f'yazdır(dosya_yaz("{f_buyuk}", kocaman), uzunluk(dosya_oku("{f_buyuk}")), dosya_sil("{f_buyuk}"))\n'
                f'değişken byol = boş\n'
                f'eğer yanlış ise\n'
                f'    byol = "{f1}"\n'
                f''
                f'yazdır(dosya_var_mı(byol))\n'
                f'dene\n    yazdır(dosya_oku(byol))\nyakala e\n    yazdır("boku:", e)\n'
                f'dene\n    yazdır(dosya_yaz(byol, yan("x")))\nyakala e\n    yazdır("byaz:", sayac, e)\n'
                f'dene\n    yazdır(dosya_ekle(boş, yan("y")))\nyakala e\n    yazdır("bekle:", sayac, e)\n'
                f'dene\n    yazdır(dosya_sil(byol))\nyakala e\n    yazdır("bsil:", e)\n'
                f'dene\n    yazdır(dosya_oku("{f_yok}"))\nyakala e\n    yazdır("yok:", e)\n'
                f'dene\n    yazdır(dosya_oku("{d_yol}"))\nyakala e\n    yazdır("doku:", e)\n'
                f'dene\n    yazdır(dosya_yaz("{d_yol}", "a"))\nyakala e\n    yazdır("dyaz:", e)\n'
                f'dene\n    yazdır(dosya_ekle("{d_yol}", "a"))\nyakala e\n    yazdır("dekle:", e)\n'
                f'dene\n    yazdır(dosya_sil("{d_yol}"))\nyakala e\n    yazdır("dsil:", e)\n'
            )
            yol, ikili = self._yaz("a34_dosya", kod)
            r_rc, r_cikti = _yorumla(yol)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    hedef = ikili + ("_hg" if hizli else "_mp")
                    cmd = [sys.executable, ANA, "derle", yol, "-o", hedef]
                    if hizli:
                        cmd.append("--hızlı-gerçek")
                    d = subprocess.run(cmd, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    c_rc, c_cikti = _calistir(hedef)
                    self.assertEqual(c_rc, 0)
                    self.assertEqual(c_cikti, r_cikti)

            # Yakalanmayan ENOENT hata iletisi + ipucu yorumlayıcıyla birebir aynı olmalı
            kod_yok = f'yazdır(dosya_oku("{f_yok}"))\n'
            yol_yok, ikili_yok = self._yaz("a34_dosya_enoent", kod_yok)
            d_rc, d_cikti = _derle(yol_yok, ikili_yok)
            self.assertEqual(d_rc, 0, d_cikti)
            r_rc, r_cikti = _yorumla(yol_yok)
            c_rc, c_cikti = _calistir(ikili_yok)
            self.assertEqual(c_cikti, r_cikti)
            self.assertEqual(c_rc != 0, r_rc != 0)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a34_hizli_gercek_ve_asan_ubsan(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        with tempfile.TemporaryDirectory(prefix="petek_a34_asan_") as td:
            f_yol = os.path.join(td, "asan_dosya.txt").replace("\\", "/")
            kod = (
                f'değişken imin = -9223372036854775807 - 1\n'
                f'yazdır(sayı_yaz(imin), sayı_yaz(10.0 ** 20), sayı_yaz(1 / 3))\n'
                f'yazdır(yazıdan_sayı("üç virgül sıfır beş"), yazıdan_sayı("sıfır virgül " + ("sıfır " * 60) + "bir"))\n'
                f'değişken l = [5, 1, 5, 3, 1, 2]\n'
                f'yazdır(içerir_mi(l, 3), içerir_mi("çiçek", "çe"), l.tekilleş().sıralan(doğru).terslen())\n'
                f'değişken s = {{"x": 1, "y": 2}}\n'
                f'yazdır(içerir_mi(s, "x"), temizlen(s))\n'
                f'yazdır(dosya_yaz("{f_yol}", "Türkçe 🐝\\r\\nSatır 2"), dosya_oku("{f_yol}"), dosya_sil("{f_yol}"))\n'
            )
            bal = os.path.join(td, "asan_test.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)

            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal, hizli_gercek=hizli)
                    cf = os.path.join(td, f"asan_{int(hizli)}.c")
                    bf = os.path.join(td, f"asan_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ]
                    if mpdec:
                        cmd.append("-lmpdec")
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

            # --hızlı-gerçek kipinde sayı_yaz(Inf/NaN) tuzağı dene/yakala ile yakalanabilir
            kod_inf = (
                'değişken inf = 100000000000000000000.0 * 100000000000000000000.0\n'
                'değişken dev = inf * inf * inf * inf * inf * inf * inf * inf\n'
                'dene\n    yazdır(sayı_yaz(dev))\nyakala e\n    yazdır("inf:", e)\n'
                'dene\n    yazdır(sayı_yaz(dev - dev))\nyakala e\n    yazdır("nan:", e)\n'
            )
            yol_inf, ikili_inf = self._yaz("a34_hg_inf_nan", kod_inf)
            d = subprocess.run(
                [sys.executable, ANA, "derle", yol_inf, "-o", ikili_inf, "--hızlı-gerçek"],
                capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL,
            )
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            c_rc, c_cikti = _calistir(ikili_inf)
            self.assertEqual(c_rc, 0)
            self.assertEqual(
                c_cikti,
                "inf: Geçersiz sayı değeri metne dönüştürülemez.\nnan: Geçersiz sayı değeri metne dönüştürülemez.",
            )

    def _cok_dosyali_yaz(self, kok, dosyalar):
        for goreli, icerik in dosyalar.items():
            yol = os.path.join(kok, goreli)
            os.makedirs(os.path.dirname(yol), exist_ok=True)
            with open(yol, "w", encoding="utf-8") as fh:
                fh.write(icerik)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a35_kullan_olarak_ve_anlik_goruntu(self):
        with tempfile.TemporaryDirectory(prefix="petek_a35_olarak_") as td:
            self._cok_dosyali_yaz(td, {
                "mat.bal": (
                    'yazdır("mat_init")\n'
                    'sabit PI = 3.14\n'
                    'değişken sayac = 0\n'
                    'değişken liste = [1, 2]\n'
                    'değişken sozluk = {"a": 1}\n'
                    'değişken fn = x => x * 2\n'
                    'işlev topla(a, b):\n'
                    '    döndür a + b\n'
                    'işlev ekle_varsayilan(a, b = 10):\n'
                    '    döndür a + b\n'
                    'işlev artir():\n'
                    '    sayac += 1\n'
                    '    döndür sayac\n'
                    'işlev ekle_oge(v):\n'
                    '    ekle(liste, v)\n'
                    '    sozluk["son"] = v\n'
                    'işlev patla():\n'
                    '    döndür 1 / 0\n'
                    'işlev pi_boz():\n'
                    '    PI = 9\n'
                    'kalıp Nokta:\n'
                    '    x = 0\n'
                    '    y = 0\n'
                    '    işlev kur(bu, x = 1, y = 2):\n'
                    '        bu.x = x\n'
                    '        bu.y = y\n'
                    '    işlev uzun(bu, k = 1):\n'
                    '        döndür (bu.x + bu.y) * k\n'
                    '    işlev toplam_xy(bu):\n'
                    '        döndür bu.x + bu.y\n'
                    'değişken p = Nokta(3, 4)\n'
                    'işlev oku_p():\n'
                    '    döndür p.x\n'
                ),
                "ana.bal": (
                    'yazdır("önce")\n'
                    'kullan "mat" olarak m\n'
                    'yazdır("sonra")\n'
                    'yazdır(m.PI, m.sayac, m.topla(2, 3), m.ekle_varsayilan(5), m.ekle_varsayilan(b: 20, a: 1))\n'
                    'yazdır(m.artir(), m.sayac)\n'
                    'm.sayac = 99\n'
                    'm.sayac += 1\n'
                    'yazdır(m.sayac, m.artir(), m.sayac)\n'
                    'işlev dis_degistir():\n'
                    '    m.sayac = 77\n'
                    'dis_degistir()\n'
                    'yazdır("dis:", m.sayac, m.artir())\n'
                    'dene\n    m.PI = 6.28\nyakala e\n    yazdır("pi_sabit:", e)\n'
                    'yazdır("pi_son:", m.PI)\n'
                    'dene\n    m.pi_boz()\nyakala e\n    yazdır("pi_boz:", e)\n'
                    'm.ekle_oge(3)\n'
                    'ekle(m.liste, 4)\n'
                    'm.sozluk["b"] = 2\n'
                    'yazdır(m.liste, m.sozluk)\n'
                    'yazdır("fn1:", m.fn(5))\n'
                    'm.fn = x => x + 10\n'
                    'yazdır("fn2:", m.fn(5))\n'
                    'değişken n = m.Nokta(y: 4, x: 3)\n'
                    'değişken bm = n.toplam_xy\n'
                    'yazdır(n, tür(n), n.uzun(), n.uzun(k: 3), bm, bm(), m.topla)\n'
                    'değişken f = m.topla\n'
                    'yazdır("f:", f(7, 8), f)\n'
                    'yazdır("p1:", m.p, m.oku_p())\n'
                    'm.p.x = 55\n'
                    'yazdır("p2:", m.p, m.oku_p())\n'
                    'dene\n    m.patla()\nyakala e\n    yazdır("patla:", e)\n'
                    'değişken yan = 0\n'
                    'işlev say():\n'
                    '    yan += 1\n'
                    '    döndür 1\n'
                    'dene\n    yazdır(m.olmayan)\nyakala e\n    yazdır("olmayan:", e)\n'
                    'dene\n    yazdır(m.olmayan(say()))\nyakala e\n    yazdır("olmayan_c:", yan, e)\n'
                    'dene\n    yazdır(m.topla(1, 2, 3))\nyakala e\n    yazdır("topla_arg:", e)\n'
                    'dene\n    yazdır(m.Nokta(1, 2, 3))\nyakala e\n    yazdır("nokta_arg:", e)\n'
                ),
            })
            ana = os.path.join(td, "ana.bal")
            ikili = os.path.join(td, "ana_ikili")
            d_rc, d_cikti = _derle(ana, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            r_rc, r_cikti = _yorumla(ana)
            c_rc, c_cikti = _calistir(ikili)
            self.assertEqual(r_rc, 0, r_cikti)
            self.assertEqual(c_rc, 0)
            self.assertEqual(c_cikti, r_cikti)

            # Yeni Türkçe son takı sırası: 'kullan "mat" m olarak' ve 'kullan mat m2 olarak'
            ana_yeni = os.path.join(td, "ana_yeni.bal")
            ikili_yeni = os.path.join(td, "ana_yeni_ikili")
            with open(ana_yeni, "w", encoding="utf-8") as fh:
                fh.write('kullan "mat" m olarak\nkullan mat m2 olarak\nyaz(m.topla(3, 4), m2.topla(1, 2), m.PI)\n')
            d_rc2, d_cikti2 = _derle(ana_yeni, ikili_yeni)
            self.assertEqual(d_rc2, 0, d_cikti2)
            r_rc2, r_cikti2 = _yorumla(ana_yeni)
            c_rc2, c_cikti2 = _calistir(ikili_yeni)
            self.assertEqual(r_rc2, 0, r_cikti2)
            self.assertEqual(c_rc2, 0)
            self.assertEqual(c_cikti2, r_cikti2)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a35_ciplak_gecisli_cift_yukleme_ve_golgeleme(self):
        with tempfile.TemporaryDirectory(prefix="petek_a35_genel_") as td:
            self._cok_dosyali_yaz(td, {
                "bos.bal": "",
                "mat.bal": (
                    'yazdır("mat_yuk")\n'
                    'sabit PI = 3.14\n'
                    'değişken sayac = 10\n'
                    'değişken l = []\n'
                    'işlev topla(a, b):\n'
                    '    döndür a + b\n'
                    'işlev iki(x):\n'
                    '    döndür x * 2\n'
                    'işlev dort(x):\n'
                    '    döndür x.iki().iki()\n'
                    'işlev artir(v):\n'
                    '    sayac += 1\n'
                    '    ekle(l, v)\n'
                    '    döndür sayac\n'
                    'işlev yerel_x():\n'
                    '    x = 5\n'
                    '    döndür x\n'
                    'işlev oku_dis():\n'
                    '    döndür x\n'
                    'kalıp Kutu:\n'
                    '    v = 0\n'
                ),
                "alt/c.bal": (
                    'değişken c_say = 0\n'
                    'işlev kare(x):\n'
                    '    c_say += 1\n'
                    '    döndür x * x\n'
                ),
                "alt/b.bal": (
                    'kullan "c" olarak mc\n'
                    'işlev hesap(x):\n'
                    '    döndür mc.kare(x) + 1\n'
                ),
                "d.bal": (
                    'kullan "alt/c"\n'
                    'işlev kup(x):\n'
                    '    döndür kare(x) * x\n'
                ),
                "ana.bal": (
                    'değişken x = 100\n'
                    'kullan "bos" olarak b\n'
                    'yazdır("önce")\n'
                    'kullan "mat"\n'
                    'yazdır("sonra")\n'
                    'yazdır(PI, sayac, mat.sayac, topla(2, 3), mat.topla(2, 3), (4).iki(), mat.dort(3))\n'
                    'PI = 77\n'
                    'sayac = 88\n'
                    'mat.sayac = 55\n'
                    'yazdır(PI, sayac, mat.sayac, artir(1), sayac, mat.sayac, l, mat.l)\n'
                    'yazdır("izole1:", yerel_x(), x)\n'
                    'dene\n    yazdır(oku_dis())\nyakala e\n    yazdır("izole2:", e)\n'
                    'kullan "mat" olarak m1\n'
                    'kullan "mat" olarak m2\n'
                    'yazdır(m1.artir(10), m1.artir(20), m2.artir(99))\n'
                    'yazdır(m1.l, m2.l, m1.Kutu(1), m2.Kutu(2), tür(m1.Kutu(1)))\n'
                    'kullan "alt/b" olarak mb\n'
                    'kullan "d" olarak md\n'
                    'yazdır(mb.hesap(4), mb.mc.kare(3), md.kup(3), md.kare(5), md.c.kare(2))\n'
                    'kalıp YerelK:\n'
                    '    sayac = 42\n'
                    'işlev fp(m1):\n'
                    '    döndür m1.sayac\n'
                    'işlev fl():\n'
                    '    değişken m1 = YerelK(84)\n'
                    '    döndür m1.sayac\n'
                    'değişken lm = m1 => m1.sayac\n'
                    'yazdır("golge:", m1.sayac, fp(YerelK(11)), fl(), lm(YerelK(33)), [m1.sayac her m1 için [YerelK(1), YerelK(2)]])\n'
                ),
            })
            ana = os.path.join(td, "ana.bal")
            ikili = os.path.join(td, "ana_ikili")
            d_rc, d_cikti = _derle(ana, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            r_rc, r_cikti = _yorumla(ana)
            c_rc, c_cikti = _calistir(ikili)
            self.assertEqual(r_rc, 0, r_cikti)
            self.assertEqual(c_rc, 0)
            self.assertEqual(c_cikti, r_cikti)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a35_hata_konumu_eksik_modul_ve_sozdizimi(self):
        with tempfile.TemporaryDirectory(prefix="petek_a35_hata_") as td:
            senaryolar = [
                ("modul_islev_hata", {
                    "m.bal": "işlev patla():\n    döndür 1 / 0\n",
                    "ana.bal": 'kullan "m" olarak mm\nmm.patla()\n',
                }),
                ("modul_init_hata", {
                    "m.bal": 'yazdır("bas")\ndeğişken x = 1 / 0\n',
                    "ana.bal": 'kullan "m" olarak mm\n',
                }),
                ("modul_varsayilan_hata", {
                    "m.bal": "işlev f(a = 1 / 0):\n    döndür a\n",
                    "ana.bal": 'kullan "m" olarak mm\nmm.f()\n',
                }),
                ("modul_kalip_varsayilan_hata", {
                    "m.bal": "kalıp K:\n    x = 1 / 0\n",
                    "ana.bal": 'kullan "m" olarak mm\nmm.K()\n',
                }),
                ("longjmp_sonrasi_ana_konum", {
                    "m.bal": "işlev patla():\n    döndür 1 / 0\n",
                    "ana.bal": 'kullan "m" olarak mm\ndene\n    mm.patla()\nyakala e\n    yazdır("yak:", e)\nyazdır(2 / 0)\n',
                }),
                ("geri_cagri_ana_konum", {
                    "m.bal": "işlev uygula(f, x):\n    döndür f(x)\n",
                    "ana.bal": 'kullan "m" olarak mm\nişlev pat(x):\n    döndür x / 0\nmm.uygula(pat, 5)\n',
                }),
                ("eksik_modul_yakalanmayan", {
                    "ana.bal": 'yazdır("önce")\nkullan "yok"\n',
                }),
                ("eksik_modul_dene", {
                    "ana.bal": 'dene\n    kullan "olmayan" olarak x\nyakala e\n    yazdır("yak:", e)\n',
                }),
                ("yarim_init_sonrasi_erisim", {
                    "m.bal": "değişken a = 1\ndeğişken b = 1 / 0\nişlev f():\n    döndür a\n",
                    "ana.bal": (
                        'dene\n    kullan "m" olarak mm\nyakala e\n    yazdır("y1:", e)\n'
                        'dene\n    yazdır(mm.f())\nyakala e\n    yazdır("y2:", e)\n'
                        'dene\n    yazdır(mm.a)\nyakala e\n    yazdır("y3:", e)\n'
                    ),
                }),
            ]
            for ad, dosyalar in senaryolar:
                with self.subTest(senaryo=ad):
                    alt = os.path.join(td, ad)
                    self._cok_dosyali_yaz(alt, dosyalar)
                    ana = os.path.join(alt, "ana.bal")
                    ikili = os.path.join(alt, "ikili")
                    d_rc, d_cikti = _derle(ana, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    r_rc, r_cikti = _yorumla(ana)
                    c_rc, c_cikti = _calistir(ikili)
                    self.assertEqual(c_cikti, r_cikti)
                    self.assertEqual(c_rc != 0, r_rc != 0)

            # Sözdizim ve sözcük hatası olan modül derlemede yorumlayıcıdaki gibi düzgün hata verir
            for ad, bozuk_kod, beklenen in (
                ("sozdizim", "değişken x = (1 + 2\n", "Sözdizim Hatası"),
                ("sozcuk", "değişken x = 2 ^ 3\n", "Sözcük Hatası"),
            ):
                with self.subTest(hatali_modul=ad):
                    alt = os.path.join(td, "bozuk_" + ad)
                    self._cok_dosyali_yaz(alt, {
                        "bozuk.bal": bozuk_kod,
                        "ana.bal": 'kullan "bozuk"\n',
                    })
                    d_rc, d_cikti = _derle(os.path.join(alt, "ana.bal"), os.path.join(alt, "ikili"))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("bozuk.bal", d_cikti)
                    self.assertIn(beklenen, d_cikti)

    def test_a35_kullan_acik_retler(self):
        with tempfile.TemporaryDirectory(prefix="petek_a35_red_") as td:
            retler = [
                ("dongusel_ab", {"a.bal": 'kullan "b"\n', "b.bal": 'kullan "a"\n', "ana.bal": 'kullan "a"\n'}, "döngüsel"),
                ("cizim_onceki_ad", {"ana.bal": 'renk = "mavi"\nkullan "çizim"\n'}, "'renk' adı bu 'kullan'dan önce de tanımlı"),
                ("cizim_deger", {"ana.bal": 'kullan "çizim"\nyaz(cizim)\n'}, "modül nesnesi değer olarak"),
                ("dinamik", {"ana.bal": 'değişken ad = "m"\nkullan ad + ".bal"\n'}, "dinamik"),
                ("islev_ici", {"m.bal": "x = 1\n", "ana.bal": 'işlev f():\n    kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("eger_ici", {"m.bal": "x = 1\n", "ana.bal": 'eğer doğru ise\n    kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("iken_ici", {"m.bal": "x = 1\n", "ana.bal": 'iken yanlış:\n    kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("her_ici", {"m.bal": "x = 1\n", "ana.bal": 'her i içinde [1]:\n    kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("icin_ici", {"m.bal": "x = 1\n", "ana.bal": '1 .. 2 arası her i için:\n    kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("sec_ici", {"m.bal": "x = 1\n", "ana.bal": '1 değerine göre\n    1 ise kullan "m"\n'}, "koşul, döngü veya işlev"),
                ("deger_ata", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\ndeğişken y = mm\n'}, "modül nesnesi değer olarak"),
                ("deger_yazdir", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nyazdır(mm)\n'}, "modül nesnesi değer olarak"),
                ("deger_indeks", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nyazdır(mm["x"])\n'}, "modül nesnesi değer olarak"),
                ("deger_arg", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nişlev f(a):\n    döndür 1\nf(mm)\n'}, "modül nesnesi değer olarak"),
                ("yeni_oge", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nmm.yeni = 1\n'}, "sonradan yeni öge ekleme"),
                ("islev_ata", {"m.bal": "işlev f():\n    döndür 1\n", "ana.bal": 'kullan "m" olarak mm\nmm.f = 2\n'}, "yeniden atanamaz"),
                ("takma_ezme", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nmm = 5\n'}, "hem modül hem"),
                ("takma_islev_ezme", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nişlev f():\n    mm = 5\nf()\n'}, "yeniden atanamaz"),
                ("ciplak_cakisma", {"m.bal": "işlev f():\n    döndür 1\n", "ana.bal": 'kullan "m"\nişlev f():\n    döndür 2\n'}, "hem modülden aktarılıyor"),
                ("kosullu_golge", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nişlev f(q):\n    eğer q ise\n        değişken mm = 1\n    döndür mm.x\nf(doğru)\n'}, "koşullu"),
                ("sistem_modulu", {"s.bal": "# kip: sistem\nişlev f() tam döndürür:\n    döndür 1\n", "ana.bal": 'kullan "s" olarak ss\n'}, "sistem kipi"),
            ]
            for ad, dosyalar, parca in retler:
                with self.subTest(ret=ad):
                    alt = os.path.join(td, ad)
                    self._cok_dosyali_yaz(alt, dosyalar)
                    ana = os.path.join(alt, "ana.bal")
                    ikili = os.path.join(alt, "ikili")
                    d_rc, d_cikti = _derle(ana, ikili)
                    self.assertNotEqual(d_rc, 0, f"{ad} reddedilmeliydi")
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    self.assertIn(parca, d_cikti)
                    self.assertNotIn("error:", d_cikti)
                    self.assertFalse(os.path.exists(ikili))
            # Doğrudan kendini yükleme: yorumlayıcıyla aynı çalışma anı hatası (Kural 6)
            alt_oz = os.path.join(td, "dongusel_oz")
            self._cok_dosyali_yaz(alt_oz, {"ana.bal": 'kullan "ana"\n'})
            ana_oz, ikili_oz = os.path.join(alt_oz, "ana.bal"), os.path.join(alt_oz, "ikili")
            d_rc, d_cikti = _derle(ana_oz, ikili_oz)
            self.assertEqual(d_rc, 0, d_cikti)
            r_rc, r_cikti = _yorumla(ana_oz)
            c_rc, c_cikti = _calistir(ikili_oz)
            self.assertNotEqual(r_rc, 0)
            self.assertEqual(c_rc, r_rc)
            self.assertIn("kendini yükleyemez", c_cikti)
            self.assertEqual(c_cikti, r_cikti)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a35_hizli_gercek_ve_asan_ubsan(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        with tempfile.TemporaryDirectory(prefix="petek_a35_asan_") as td:
            self._cok_dosyali_yaz(td, {
                "bos.bal": "",
                "hesap.bal": (
                    'değişken k = 0.5\n'
                    'değişken sayac = 0\n'
                    'işlev olcek(x, c = k):\n'
                    '    sayac += 1\n'
                    '    döndür x * c + sayac\n'
                    'işlev patla():\n'
                    '    döndür 1 / 0\n'
                    'kalıp Vektor:\n'
                    '    x = 0.0\n'
                    '    y = 0.0\n'
                    '    işlev boy2(bu):\n'
                    '        döndür bu.x * bu.x + bu.y * bu.y\n'
                ),
                "ana.bal": (
                    'kullan "bos" olarak b\n'
                    'kullan "hesap" olarak h\n'
                    'yazdır(h.olcek(4), h.olcek(4, c: 2.5), h.sayac)\n'
                    'h.sayac = 42\n'
                    'yazdır(h.sayac, h.olcek(2))\n'
                    'değişken v = h.Vektor(3.0, 4.0)\n'
                    'yazdır(v, tür(v), v.boy2())\n'
                    'dene\n    h.patla()\nyakala e\n    yazdır("yak:", e)\n'
                    'dene\n    yazdır(h.olmayan)\nyakala e\n    yazdır("yok:", e)\n'
                    'dene\n    yazdır(h.olcek(1, 2, 3))\nyakala e\n    yazdır("arg:", e)\n'
                    'dene\n    kullan "yok_modul" olarak ym\nyakala e\n    yazdır("ym:", e)\n'
                ),
            })
            ana = os.path.join(td, "ana.bal")
            with open(ana, "r", encoding="utf-8") as fh:
                kod = fh.read()
            r_rc, r_cikti = _yorumla(ana)
            self.assertEqual(r_rc, 0, r_cikti)

            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=ana, hizli_gercek=hizli)
                    cf = os.path.join(td, f"a35_{int(hizli)}.c")
                    bf = os.path.join(td, f"a35_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ]
                    if mpdec:
                        cmd.append("-lmpdec")
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a41b_tarih(self):
        """tarih(): bugünün yerel tarihi 'YYYY-AA-GG' (metin); yorumlayıcı, --hızlı ve derlenmiş program (iki sayı
        kipinde) aynı; programdaki aynı adlı işlev ya da kalıp yerleşiğin üstünü örter."""
        import datetime
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        c_t, mp_t = c_uret_egitim_ayrintili("yazdır(tarih())\n")
        self.assertFalse(mp_t)
        self.assertIn("p_egitim_tarih", c_t)

        kod = ('değişken t = tarih()\n'
               'yazdır(t)\n'
               'yazdır(tür(t), uzunluk(t), t <= zaman()[0:10], t[4] == "-" ve t[7] == "-")\n')
        yol, ikili = self._yaz("a41b_tarih", kod)
        komutlar = [("yorumlayıcı", [sys.executable, ANA, yol]), ("--hızlı", [sys.executable, ANA, "--hızlı", yol])]
        for kip in ((), ("--hızlı-gerçek",)):
            hedef = ikili + ("_hg" if kip else "_mp")
            d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", hedef, *kip], capture_output=True, text=True,
                               timeout=180, stdin=subprocess.DEVNULL)
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            komutlar.append((" ".join(("derle",) + kip), [hedef]))
        for ad, komut in komutlar:
            with self.subTest(kip=ad):
                once = datetime.date.today().isoformat()
                r = subprocess.run(komut, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
                sonra = datetime.date.today().isoformat()  # gece yarısı sınırı
                self.assertEqual((r.returncode, r.stderr), (0, ""))
                satirlar = r.stdout.splitlines()
                self.assertIn(satirlar[0], (once, sonra))
                self.assertEqual(satirlar[1:], ["metin 10 doğru doğru"])

        ortuk = ('işlev tarih()\n    döndür 5\n'
                 'kalıp Tarih:\n    yıl = 0\n'
                 'yazdır(tarih() + 1, Tarih(2024).yıl)\n')
        yol, ikili = self._yaz("a41b_tarih_ortuk", ortuk)
        d_rc, d_cikti = _derle(yol, ikili)
        self.assertEqual(d_rc, 0, d_cikti)
        self.assertEqual(_yorumla(yol), (0, "6 2024"))
        self.assertEqual(_calistir(ikili), (0, "6 2024"))

    def test_temizle_yazilanlarin_sirasini_bozmaz(self):
        """Ekranı başka bir süreç siler: önce yazılanlar, çıktı boruya giderken de silmeden önce çıkar."""
        yol, ikili = self._yaz("temizle", 'yaz("önce")\ntemizle()\nf = temizle\nyaz(f(), "sonra")\n')
        d_rc, d_cikti = _derle(yol, ikili)
        self.assertEqual(d_rc, 0, d_cikti)
        ciktilar = [subprocess.run(komut, capture_output=True, timeout=60, env={**os.environ, "TERM": "xterm"}).stdout
                    for komut in ([sys.executable, ANA, yol], [sys.executable, ANA, "--hızlı", yol], [ikili])]
        self.assertEqual(ciktilar[1:], ciktilar[:1] * 2)
        self.assertRegex(ciktilar[0].decode("utf-8"), r"(?s)\Aönce\n.*boş sonra\n\Z")

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a41_petek_oku_yaz_zaman_ve_bekle(self):
        import time as _time
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        # Koşullu libmpdec ve <time.h> kontrolü
        c_z, mp_z = c_uret_egitim_ayrintili("yazdır(zaman())\n")
        self.assertFalse(mp_z)
        self.assertIn("p_egitim_zaman", c_z)
        _c_zd, mp_zd = c_uret_egitim_ayrintili("yazdır(zaman_damgası())\n")
        self.assertTrue(mp_zd)
        _c_zd_h, mp_zd_h = c_uret_egitim_ayrintili("yazdır(zaman_damgası())\n", hizli_gercek=True)
        self.assertFalse(mp_zd_h)

        # petek_oku / petek_yaz birebir dosya_oku / dosya_yaz denkliği
        with tempfile.TemporaryDirectory(prefix="petek_a41_io_") as td:
            f1 = os.path.join(td, "kovan.txt").replace("\\", "/")
            f_yok = os.path.join(td, "yok.txt").replace("\\", "/")
            kod_io = (
                f'yazdır(petek_yaz("{f1}", "Bal 🐝\\nSatır 2"))\n'
                f'yazdır(petek_oku("{f1}"))\n'
                f'yazdır(petek_yaz(yol: "{f1}", içerik: "Yeni"), petek_oku(yol: "{f1}"))\n'
                f'dene\n    yazdır(petek_oku("{f_yok}"))\nyakala e\n    yazdır("yok:", e)\n'
                f'dene\n    yazdır(petek_oku(boş))\nyakala e\n    yazdır("bos:", e)\n'
            )
            yol_io, ikili_io = self._yaz("a41_petek_io", kod_io)
            d_rc, d_cikti = _derle(yol_io, ikili_io)
            self.assertEqual(d_rc, 0, d_cikti)
            r_rc, r_cikti = _yorumla(yol_io)
            c_rc, c_cikti = _calistir(ikili_io)
            self.assertEqual(r_rc, 0, r_cikti)
            self.assertEqual(c_rc, 0)
            self.assertEqual(c_cikti, r_cikti)

        # zaman(), zaman_damgası(), bekle()
        kod_zm = (
            'değişken z = zaman()\n'
            'değişken t1 = zaman_damgası()\n'
            'değişken b0 = bekle(0)\n'
            'değişken bn = bekle(-1)\n'
            'değişken bp = bekle(0.02)\n'
            'değişken t2 = zaman_damgasi()\n'
            'yazdır(z)\n'
            'yazdır(t1)\n'
            'yazdır(t2 >= t1, t2 - t1 >= 0.015)\n'
            'yazdır(b0, bn, bp)\n'
            'değişken bs = 0\n'
            'eğer yanlış ise\n    bs = boş\n'
            'bs = boş\n'
            'dene\n    bekle(bs)\nyakala e\n    yazdır("bk_b:", e)\n'
            'dene\n    bekle(boş)\nyakala e\n    yazdır("bk_n:", e)\n'
        )
        yol_zm, ikili_zm = self._yaz("a41_zaman", kod_zm)
        for hizli in (False, True):
            with self.subTest(hizli_gercek=hizli):
                hedef = ikili_zm + ("_hg" if hizli else "_mp")
                cmd = [sys.executable, ANA, "derle", yol_zm, "-o", hedef]
                if hizli:
                    cmd.append("--hızlı-gerçek")
                d = subprocess.run(cmd, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                once = _time.time()
                c_rc, c_cikti = _calistir(hedef)
                sonra = _time.time()
                self.assertEqual(c_rc, 0, c_cikti)
                satirlar = c_cikti.splitlines()
                self.assertRegex(satirlar[0], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
                ts_val = float(satirlar[1])
                self.assertGreaterEqual(ts_val, once - 2.0)
                self.assertLessEqual(ts_val, sonra + 2.0)
                self.assertEqual(satirlar[2], "doğru doğru")
                self.assertEqual(satirlar[3], "boş boş boş")
                self.assertEqual(satirlar[4], "bk_b: Bekleme süresi bir sayı olmalıdır.")
                self.assertEqual(satirlar[5], "bk_n: Bekleme süresi bir sayı olmalıdır.")

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_a41_hizli_gercek_ve_asan_ubsan(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        with tempfile.TemporaryDirectory(prefix="petek_a41_asan_") as td:
            f_yol = os.path.join(td, "a41_asan.txt").replace("\\", "/")
            kod = (
                f'değişken imin = -9223372036854775807 - 1\n'
                f'yazdır(yuvarla(PI, 4), yuvarla(pi, 4), yuvarla(sinüs(30), 2), yuvarla(kosinüs(60), 2), yuvarla(tanjant(45), 2))\n'
                f'yazdır(yakın_mı(0.1 + 0.2, 0.3), yakın_mı(1.0, 1.05, 0.1))\n'
                f'yazdır(kes_böl(-7, 2), kes_kalan(-7, 2), kes_kalan(imin, -1))\n'
                f'yazdır(bit_ve(12, 10), bit_veya(12, 10), bit_özel_veya(12, 10), bit_değil(imin), sola_kaydır(-1, 63), sağa_kaydır(-7, 1), sağa_kaydır(imin, 63))\n'
                f'yazdır(bayt_sayısı("çiçek"), baytlar("ab"), karakter_sayısı("çiçek"), karakterler("arı"))\n'
                f'yazdır(petek_yaz("{f_yol}", "Aşama 4.1"), petek_oku("{f_yol}"), dosya_sil("{f_yol}"))\n'
                f'kalıp Dugum:\n'
                f'    v = 0\n'
                f'    sonraki = boş\n'
                f'değişken d = Dugum(7)\n'
                f'd.sonraki = d\n'
                f'değişken dk = kopya(d)\n'
                f'dk.v = 8\n'
                f'yazdır(d.v, dk.v, dk.sonraki == dk, dk == d)\n'
                f'yazdır(say("ababa", "aba"), say("çiçek", ""), say([1, 2, 3, 4], x => x % 2 == 0), say([1, 2, 1], 1))\n'
                f'yazdır(grupla([1, 2, 3, 4], x => x % 2), grupla("aba", h => h))\n'
                f'değişken z_ok = uzunluk(zaman()) == 19\n'
                f'değişken zd_ok = zaman_damgası() > 1000000000\n'
                f'değişken t_ok = uzunluk(tarih()) == 10 ve tarih() <= zaman()[0:10]\n'
                f'yazdır(z_ok, zd_ok, bekle(0), t_ok)\n'
            )
            bal = os.path.join(td, "a41_asan.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)

            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal, hizli_gercek=hizli)
                    cf = os.path.join(td, f"a41_{int(hizli)}.c")
                    bf = os.path.join(td, f"a41_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ]
                    if mpdec:
                        cmd.append("-lmpdec")
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_ornekler_ya_ayni_ya_da_acik_ret(self):
        """Her koşu kendi geçici klasöründe: örnek 12 çalışma klasörüne sabit adlı bir dosya yazıp siler, aynı anda koşan
        iki takım birbirinin dosyasını silebilirdi. İki koşu arasında değişebilen saat karşılaştırılmaz."""
        def kos(calistir, yol):
            with tempfile.TemporaryDirectory(prefix="petek_ornek_") as klasor:
                kod, cikti = calistir(yol, cwd=klasor)
            return kod, re.sub(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", "<zaman>", cikti)

        dizin = os.path.join(PETEK_DIZINI, "ornekler")
        for dosya in sorted(os.listdir(dizin)):
            if not dosya.endswith(".bal"):
                continue
            with self.subTest(ornek=dosya):
                with open(os.path.join(dizin, dosya), encoding="utf-8") as f:
                    kod = f.read()
                yol, ikili = self._yaz(dosya[:-4], kod)
                d_rc, d_cikti = _derle(yol, ikili)
                if d_rc != 0:
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    self.assertNotIn("error:", d_cikti)
                    continue
                sonuclar = [kos(_calistir, ikili), kos(_yorumla, yol)]
                if "arı başlat" in kod:  # aynı anda çalışan arıların satırları yük altında yer değiştirebilir
                    sonuclar = [(rc, sorted(cikti.splitlines())) for rc, cikti in sonuclar]
                self.assertEqual(*sonuclar)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_engelli_cagri_derleme_ve_asan_ubsan(self):
        """Çağrı engelleme eki ')ma'/'me' derleme denkliği (libmpdec + --hızlı-gerçek, -Werror + ASan/UBSan + modül)."""
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        with tempfile.TemporaryDirectory(prefix="petek_engelli_cagri_") as td:
            with open(os.path.join(td, "m_eng.bal"), "w", encoding="utf-8") as fh:
                fh.write("işlev iki(x):\n    döndür x * 2\n")

            kod = (
                'kullan "m_eng" olarak m\n'
                'log = []\n'
                'kalıp Oyuncu:\n'
                '    mermi = 0\n'
                '    işlev vur(hedef, guc = 1):\n'
                '        ekle(log, hedef + ":" + metin(guc))\n'
                '        döndür guc * 10\n'
                'işlev artir_ve_yanlis():\n'
                '    ekle(log, "kosul")\n'
                '    döndür yanlış\n'
                'işlev deger_al_tam(x):\n'
                '    ekle(log, "t:" + metin(x))\n'
                '    döndür x + 1\n'
                'işlev deger_al_gercek(x):\n'
                '    döndür x / 2\n'
                'işlev liste_ver(x):\n'
                '    döndür [x, x + 1]\n'
                'işlev sozluk_ver(k):\n'
                '    döndür {k: 7}\n'
                'işlev islev_ver(c):\n'
                '    döndür x => x + c\n'
                'işlev geri_say(n):\n'
                '    döndür geri_say(n - 1)ma(n <= 0) boşsa n\n'
                'işlev ufcs_kat(x):\n'
                '    döndür x * 3\n'
                '# Deyim konumunda yazdır ve normal çağrı\n'
                'yazdır("gorunmemeli")ma(doğru)\n'
                'yazdır("gorunmeli")me(yanlış)\n'
                'deger_al_tam(100)ma(doğru)\n'
                'deger_al_tam(10)ma(artir_ve_yanlis())\n'
                '# Kısa devre: 1/0, tanımsız hedef, modül olmayan üye\n'
                'r_sifir = deger_al_tam(1 / 0)ma(doğru)\n'
                'r_tanimsiz = olmayan_fn(1 / 0)ma(doğru)\n'
                'r_mod_ok = m.iki(6)ma(yanlış)\n'
                'r_mod_eng = m.iki(6)ma(doğru)\n'
                'r_mod_yok = m.olmayan()ma(doğru)\n'
                '# Kalıp metodu, UFCS, adlı argüman, boru |>\n'
                'o = Oyuncu(mermi: 0)\n'
                'k1 = o.vur("A", guc: 2)ma(o.mermi == 0)\n'
                'o.mermi = 2\n'
                'k2 = o.vur(guc: 4, hedef: "B")ma(o.mermi == 0)\n'
                'u1 = (5).ufcs_kat()ma(yanlış)\n'
                'u2 = (5).ufcs_kat()me(doğru) boşsa -1\n'
                'b1 = 7 |> deger_al_tam()ma(doğru)\n'
                'b2 = 7 |> deger_al_tam()me(yanlış)\n'
                '# Çeşitli BelkiTur türleri (gerçek, liste, sözlük, kalıp, işlev)\n'
                'g1 = deger_al_gercek(5)ma(yanlış)\n'
                'g2 = deger_al_gercek(5)ma(doğru)\n'
                'l1 = liste_ver(3)me(yanlış)\n'
                'l2 = liste_ver(3)me(doğru)\n'
                's1 = sozluk_ver("a")ma(yanlış)\n'
                's2 = sozluk_ver("a")ma(doğru)\n'
                'o2 = Oyuncu(mermi: 9)ma(doğru)\n'
                'fn1 = islev_ver(5)ma(yanlış)\n'
                'fn2 = islev_ver(5)ma(doğru)\n'
                'yazdır(r_sifir, r_tanimsiz, r_mod_ok, r_mod_eng, r_mod_yok, k1, k2, u1, u2, b1, b2)\n'
                'yazdır(g1, g2, l1, l2, s1, s2, o2, fn2)\n'
                'yazdır(değer_al(fn1)(4), geri_say(3))\n'
                '# Değerlendirme sırası (yan_etkili_mi)\n'
                'toplam_sira = (deger_al_tam(1)ma(yanlış) boşsa 0) + (deger_al_tam(2)ma(yanlış) boşsa 0)\n'
                'yazdır(toplam_sira)\n'
                '# Kapanış yakalama (hem kapanış içinde hem engelli çağrı içinde)\n'
                'esik = 5\n'
                'kap = x => deger_al_tam(x)ma(x < esik)\n'
                'yazdır(kap(2), kap(8))\n'
                'k_ek = 10\n'
                'yazdır(eşle([1, 2], y => y + k_ek)ma(hepsi_mi([2, 4], z => z > esik)))\n'
                '# Koşullu atanmış değişken + kesin atama analizi\n'
                'c_flag = yanlış\n'
                'eğer c_flag ise\n'
                '    değişken kosullu_x = 99\n'
                ''
                'yazdır(kosullu_x)ma(değil c_flag)\n'
                'c_flag = doğru\n'
                'eğer c_flag ise\n'
                '    değişken kosullu_y = 77\n'
                ''
                'yazdır(kosullu_y)ma(değil c_flag)\n'
                '# dene/yakala ve ma/me değişken adları\n'
                'dene\n'
                '    yazdır(deger_al_tam(1 / 0)ma(yanlış))\n'
                'yakala e\n'
                '    yazdır("yakalandi:" + e)\n'
                ''
                'ma = 3\n'
                'işlev me(v):\n'
                '    döndür v + ma\n'
                'yazdır(ma, me(4)ma(yanlış), me(4)me(doğru))\n'
                'yazdır(log)\n'
            )
            bal = os.path.join(td, "eng_test.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)

            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal, hizli_gercek=hizli)
                    cf = os.path.join(td, f"eng_{int(hizli)}.c")
                    bf = os.path.join(td, f"eng_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ]
                    if mpdec:
                        cmd.append("-lmpdec")
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)


    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_turkce_calisma_hatalari_yorumlayici_ile_ayni(self):
        """Çalışma anı hataları Türkçe (2026-11-30); derlenmiş program yorumlayıcıyla aynı Türkçe
        iletiyi (ve ipucunu) verir — eskiden ikisi de İngilizce '[Errno 13] Permission denied', "'NoneType' object
        is not iterable", "[<class 'decimal.InvalidOperation'>]" gibi iletileri birebir taklit ediyordu."""
        with tempfile.TemporaryDirectory(prefix="petek_tr_derleme_") as td:
            td_ = td.replace("\\", "/")
            ikili_dosya = f"{td_}/ikili.bin"
            with open(ikili_dosya, "wb") as fh:
                fh.write(b"abc\xed\xa0\x80xyz")  # UTF-8 ile kodlanmış vekil: Python çözücüsü reddeder
            ortak = (
                'değişken m = boş\n'
                'değişken t = boş\n'
                'eğer yanlış ise\n'
                '    m = "abc"\n'
                '    t = 0.5\n'
                f'dene\n    yazdır(dosya_oku("{ikili_dosya}"))\nyakala e\n    yazdır("utf:", e)\n'
                f'dene\n    yazdır(dosya_yaz("{td_}/yok/a.txt", "x"))\nyakala e\n    yazdır("yaz:", e)\n'
                f'dene\n    yazdır(dosya_sil("{td_}"))\nyakala e\n    yazdır("sil:", e)\n'
                'dene\n    yazdır(büyük_harf(m))\nyakala e\n    yazdır("bh:", e)\n'
                'dene\n    yazdır(küçük_harf(m))\nyakala e\n    yazdır("kh:", e)\n'
                'dene\n    yazdır(yakın_mı(1.0, 1.0, t))\nyakala e\n    yazdır("yk:", e)\n'
                'dene\n    yazdır(yuvarla(1.5, 40))\nyakala e\n    yazdır("yv:", e)\n'
                'dene\n    yazdır(ek("²", "de"))\nyakala e\n    yazdır("ek:", e)\n'
            )
            yakalanmayanlar = [
                ("utf", f'yazdır(dosya_oku("{ikili_dosya}"))\n'),
                ("yazma", f'dosya_yaz("{td_}/yok/a.txt", "x")\n'),
                ("buyuk", 'değişken m = boş\neğer yanlış ise\n    m = "a"\nyazdır(büyük_harf(m))\n'),
            ]
            # libmpdec kipinde üs taşması: eskiden derlenmiş program "Karmaşık sayı..." derken yorumlayıcı çöküyordu
            programlar = [("ortak", ortak)] + yakalanmayanlar + [
                ("us", 'değişken a = 10.0\ndeğişken b = 999999999\nyazdır(a ** b)\n')]
            for ad, kod in programlar:
                with self.subTest(program=ad):
                    yol, ikili = self._yaz(f"tr_{ad}", kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    r_rc, r_cikti = _yorumla(yol)
                    c_rc, c_cikti = _calistir(ikili)
                    self.assertEqual(c_cikti, r_cikti)
                    self.assertEqual(c_rc != 0, r_rc != 0)
                    self.assertNotRegex(r_cikti, r"Errno|codec|NoneType|<class|object is|invalid literal")
            # --hızlı-gerçek (double) kipinde de dosya ve metin hataları aynı (yuvarla'nın 28 basamak sınırı
            # yalnız ondalık kipte vardır; double kipinin belgelenmiş farkı)
            ortak_hg = ortak.replace('dene\n    yazdır(yuvarla(1.5, 40))\nyakala e\n    yazdır("yv:", e)\n', '')
            self.assertNotEqual(ortak_hg, ortak)
            yol, ikili = self._yaz("tr_ortak_hg", ortak_hg)
            d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"], capture_output=True,
                               text=True, timeout=180, stdin=subprocess.DEVNULL)
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            self.assertEqual(_calistir(ikili)[1], _yorumla(yol)[1])
            beklenen = [
                f"utf: '{ikili_dosya}' dosyası okunamadı: içerik UTF-8 biçiminde değil.",
                f"yaz: '{td_}/yok/a.txt' dosyasına yazılamadı: böyle bir dosya ya da klasör yok.",
                f"sil: '{td_}' dosyası silinemedi: bu bir klasör, dosya değil.",
                "bh: 'büyük_harf' bir metin bekliyor, boş verildi.",
                "kh: 'küçük_harf' bir metin bekliyor, boş verildi.",
                "yk: 'yakın_mı' toleransı bir sayı olmalıdır, boş verildi.",
                "yv: 'yuvarla' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.",
                "ek: '²' tam sayıya çevrilemez.",
            ]
            self.assertEqual(_yorumla(self._yaz("tr_ortak_kontrol", ortak)[0])[1].splitlines(), beklenen)
            # Yeni C çalışma anı parçaları (errno tablosu, UTF-8 denetimi, Türkçe tuzaklar) ASan/UBSan + -Werror temiz
            sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
            from petek.c_arka_uc import c_uret_egitim_ayrintili
            beklenen_cikti = _yorumla(self._yaz("tr_ortak_asan", ortak)[0])[1]
            for hizli in (False, True):
                with self.subTest(asan_hizli_gercek=hizli):
                    kaynak = ortak_hg if hizli else ortak
                    c_kod, mpdec = c_uret_egitim_ayrintili(kaynak, dosya_adi="tr_asan.bal", hizli_gercek=hizli)
                    cf = os.path.join(td, f"tr_asan_{int(hizli)}.c")
                    bf = os.path.join(td, f"tr_asan_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                           "-Wno-unused-function", "-Wno-unused-parameter",
                           "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                           "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(_temizle(run.stdout),
                                     _yorumla(self._yaz(f"tr_asan_k{int(hizli)}", kaynak)[0])[1] if hizli else beklenen_cikti)


class TestYeniSozdizimiDerleme(unittest.TestCase):
    """Çoklu atama, seçim aralık/çoklu deseni ve değer üreten seçim ifadesinin derlemesi (2026-11-30): derleme hattı
    bunları tür çıkarımından önce bildiği yapılara indirger (tur_cikarimi.yeni_sozdizimini_indirge)."""

    # Yorumlayıcıda çalışma hatası veren ya da derleyicinin zaten desteklemediği yapılar: açık ret
    ACIK_RET = {"ca_hata_cozme_tur", "ca_hata_sozluk_nokta"}

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_ortak_vakalar_yorumlayici_ile_ayni(self):
        from concurrent.futures import ThreadPoolExecutor
        from petek.tests.test_cevirici import YENI_SOZDIZIMI_VAKALARI
        with tempfile.TemporaryDirectory(prefix="petek_yeni_sozdizimi_") as td:
            def isle(vaka):
                ad, kod = vaka
                yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                r = _yorumla(yol)
                d = _derle(yol, ikili)
                c = _calistir(ikili) if d[0] == 0 else None
                return ad, r, d, c
            with ThreadPoolExecutor(max_workers=8) as havuz:
                sonuclar = list(havuz.map(isle, YENI_SOZDIZIMI_VAKALARI))
        for ad, (r_rc, r_cikti), (d_rc, d_cikti), c in sonuclar:
            with self.subTest(ad):
                if "Sözdizim Hatası" in r_cikti:
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("Sözdizim Hatası", d_cikti)
                elif ad in self.ACIK_RET:
                    self.assertNotEqual(d_rc, 0)
                    if "henüz derlenemiyor" not in d_cikti:   # yorumlayıcıda da duruyorsa onun iletisiyle
                        self.assertIn(re.search(r"Bu programda hata var \(Satır \d+\): (.*)", d_cikti)[1], r_cikti)
                else:
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c[1], r_cikti)
                    self.assertEqual(c[0] != 0, r_rc != 0)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_asan_ubsan_werror_iki_sayi_kipi(self):
        kod = (
            'işlev çıkar_(m, n) = m - n\n'
            'a, b = 1, 2\na, b = b, a + b\ndeğişken ilk, ikinci = "çğ"\nsabit A, B = [10, 20]\n'
            'l = [3, 4, 5]\nl[0], l[2] = l[2], l[0]\nx, y, z = l\nyazdır(a, b, ilk, ikinci, A, B, l, x, y, z)\n'
            'işlev not_ver(p) = p değerine göre:\n    85 .. 100 ise "Pekiyi"\n    70 .. 84.5 ise "İyi"\n'
            '    0, 1, 2 ise "sıfıra yakın"\n    değilse "Diğer"\n'
            '1 .. 5 arası her i için\n    yazdır(not_ver(i * 22))\n    i değerine göre:\n'
            '        1 .. 2, 5 ise yazdır("A")\n        durum 3 ise yazdır("B")\n        değilse yazdır("-")\n'
            'h = "ç"\nr = seç h:\n    "a" .. "c" ise 1\n    "ç" .. "f" ise 2\n    değilse 3\n'
            'yazdır(r, 10 -> çıkar_(3, _))\n'
            'dene\n    p, q = [1]\nyakala e\n    yazdır("yakalandı:", e)\n'
            'k = "5"\nt = k değerine göre:\n    1 .. 9 ise "sayı"\n    değilse "değil"\nyazdır(t)\n'
            # kapanışlı yedek yol: iç içe seçim, indeks hedefi, bileşik atama
            'işlev f(a, b)\n    döndür a değerine göre:\n        1 ise b değerine göre:\n'
            '            1 .. 5 ise "1-küçük"\n            değilse "1-büyük"\n        2, 3 ise "iki-üç"\n        değilse "diğer"\n'
            'yazdır(f(1, 3), f(1, 9), f(3, 0), f(7, 7))\n'
            'm = ["", "", ""]\n0 .. 2 arası her i için\n    m[i] = i değerine göre:\n        0 ise "bir"\n        değilse "çok"\n'
            'u = 10\n1 .. 4 arası her j için\n    u += j değerine göre:\n        1 .. 2 ise 100\n        değilse 1\n'
            'yazdır(m, u)\n'
        )
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_yeni_asan_") as td:
            bal = os.path.join(td, "yeni.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal, hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"yeni_{int(hizli)}.c"), os.path.join(td, f"yeni_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

    def test_deyim_degeri_secim_kapanis_uretmez(self):
        """'x =', 'döndür' ve 'işlev f(x) = ...' değerindeki seçim hedefi öne alınır: kapanış (ve her değerlendirmede
        bellek) yok; iç içe seçim gibi öteki yerler kapanışla çalışır."""
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici
        from petek.tur_cikarimi import TurCikarici

        def kisa_sayisi(kod):
            ast = SozdizimCozumleyici(SozcukCozumleyici(kod).belirtecleri_al(), kaynak_kod=kod).ayristir()
            return len(TurCikarici(ast, kaynak_kod=kod).cikar().kisa_ornekleri)

        self.assertEqual(kisa_sayisi(
            'işlev puan(p) = p değerine göre:\n    85 .. 100 ise 4\n    değilse 0\n'
            'işlev harf(p)\n    döndür p değerine göre:\n        1, 2 ise "a"\n        değilse "b"\n'
            't = 7 değerine göre:\n    1 .. 9 ise 1\n    değilse 2\n'
            'değişken u = t değerine göre:\n    1 ise 1\n    değilse 2\n'
            'a, b = t değerine göre:\n    1 ise [1, 2]\n    değilse [3, 4]\n'
            'yazdır(puan(90), harf(2), t, u, a, b)\n'), 0)
        self.assertEqual(kisa_sayisi(
            'r = 1 değerine göre:\n    1 ise 2 değerine göre:\n        2 ise "a"\n        değilse "b"\n'
            '    değilse "c"\nyazdır(r)\n'), 1)



class TestIncelemeTuru2Derleme(unittest.TestCase):
    """2026-12-04 incelemesi: derlenmiş program hata ipuçlarını yorumlayıcıyla aynı Petek biçiminde verir, bu/kendisi
    takma adı açık alıcıda da kurulur, tanımından önce çağrılan üst düzey işlev/kalıp açıkça reddedilir (R3)."""

    AYNI = [
        ("ipucu_metin", 's = {"a": 1, "b": 2}\nyazdır(s["c"])\n'),
        ("ipucu_mantik", "s = {doğru: 1, yanlış: 2}\nyazdır(s[boş])\n"),
        ("ipucu_gercek", "s = {1.5: 1, 2.25: 3}\nyazdır(s[7.5])\n"),
        ("ipucu_cikar", 's = {"x": 1}\nçıkar(s, "y")\n'),
        ("ipucu_bilesik", "s = {doğru: 1}\ns[yanlış] += 1\n"),
        ("ipucu_kacis", 's = {"k\\"1": 1}\nyazdır(s["z"])\n'),
        ("bu_kendisi_1", "kalıp K\n    değişken x = 1\n    işlev f(bu)\n        döndür kendisi.x\nyazdır(K().f())\n"),
        ("bu_kendisi_2", "kalıp K\n    değişken x = 1\n    işlev f(kendisi)\n        döndür bu.x\nyazdır(K().f())\n"),
        ("bu_kendisi_3", "kalıp K\n    değişken x = 1\n    işlev f(bu, kendisi)\n        döndür bu.x + kendisi\nyazdır(K().f(10))\n"),
        ("bu_kendisi_4", "kalıp K\n    değişken x = 1\n    işlev f(a, kendisi)\n        döndür bu.x + a + kendisi\nyazdır(K().f(10, 100))\n"),
        ("bu_kendisi_kurucu", "kalıp K\n    değişken x = 0\n    işlev kur(kendisi, a)\n        bu.x = a\n    işlev g(bu)\n"
                              "        kendisi.x += 1\n        döndür bu.x\nyazdır(K(41).g())\n"),
        ("tanim_sirasi_gecerli", "işlev g() = f(1)\nişlev f(x) = x + 1\nyazdır(g())\n"),
        ("once_cagri_dolayli", "işlev g() = f(1)\nyazdır(g())\nişlev f(x) = x\n"),
        ("satir_basi_parantez", 'eğer yanlış ise\n    yazdır("içeride")\n(1 + 2) -> yazdır\n[4, 5] -> yazdır\n'),
    ]
    RED = [
        ("once_cagri_islev", "yazdır(f(1))\nişlev f(x) = x * 2\n", "Bu programda hata var (Satır 1): 'f' işlevini tanımından önce çağırıyorsun."),
        ("once_cagri_kalip", "k = K()\nkalıp K\n    değişken x = 1\n", "Bu programda hata var (Satır 1): 'K' kalıbını tanımından önce çağırıyorsun."),
    ]

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni_sonuc(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory(prefix="petek_inceleme2_") as td:
            def isle(vaka):
                ad, kod = vaka
                yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                r = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=60)
                d = _derle(yol, ikili)
                c = subprocess.run([ikili], capture_output=True, text=True, timeout=60) if d[0] == 0 else None
                return ad, r, d, c
            with ThreadPoolExecutor(max_workers=8) as havuz:
                sonuclar = list(havuz.map(isle, self.AYNI))
        for ad, r, (d_rc, d_cikti), c in sonuclar:
            with self.subTest(ad):
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(_temizle(c.stdout + c.stderr), _temizle(r.stdout + r.stderr))
                self.assertEqual(c.returncode != 0, r.returncode != 0)
                self.assertNotIn("Decimal(", c.stdout + c.stderr)
                self.assertNotIn("True", c.stdout + c.stderr)

    def test_tanimdan_once_kullanim_acikca_reddedilir(self):
        with tempfile.TemporaryDirectory(prefix="petek_inceleme2_red_") as td:
            for ad, kod, parca in self.RED:
                with self.subTest(ad):
                    yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(parca, d_cikti)
                    self.assertFalse(os.path.exists(ikili))
                    r_rc, r_cikti = _yorumla(yol)
                    self.assertNotEqual(r_rc, 0)
                    self.assertIn("tanımlanmamış", r_cikti)



class TestZincirliKarsilastirmaDerleme(unittest.TestCase):
    """Zincirli karşılaştırma derleme hattında '(a < b) ve (b < c)' biçimine indirgenir; ortadaki terimde çağrı varsa
    değeri geçicide tutulur, ikinci okuma çağrıyı yinelemez (öteki vakalar: test_cevirici.ZINCIR_VAKALARI)."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni_ve_cagri_bir_kez(self):
        ayni = ("x = 50\ny = 2.5\nyazdır(0 < x < 10, 10 > 5 > 1, 1 < 2 < 3 < 4, 1 < 3 < 2 < 4, 1 == 1 != 2, 0 < y <= 2.5)\n"
                "l = [3, 7, 1]\nyazdır([v her v için l içinde eğer 2 < v < 8], \"a\" < \"ç\" < \"d\")\n"
                "i = 0\ntoplam = 0\n0 <= i < 5 iken\n    toplam += i\n    i += 1\nyazdır(toplam)\n")
        with tempfile.TemporaryDirectory(prefix="petek_zincir_") as td:
            yol, ikili = os.path.join(td, "z.bal"), os.path.join(td, "z_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(ayni)
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), _yorumla(yol))
            with open(yol, "w", encoding="utf-8") as f:
                f.write("işlev f(n)\n    yaz(n)\n    döndür n\nyaz(1 < f(2) < 3, 1 < f(5) < f(4) < f(9))\n")
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), (0, "2\n5\n4\ndoğru yanlış"))



class TestRakamAyraciDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni(self):
        kod = ("yazdır(1_000_000, 3.141_592, 1_0 + 2_0, -2_5, 0.000_1)\nnüfus = 85_000_000\nyazdır(nüfus // 1_000)\n"
               "dene\n    yazdır(sayı(\"1_000\"))\nyakala e\n    yazdır(e)\n")
        with tempfile.TemporaryDirectory(prefix="petek_ayrac_") as td:
            yol, ikili = os.path.join(td, "a.bal"), os.path.join(td, "a_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), _yorumla(yol))



class TestIslevOrnekleriDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_derlenmis_programda_atlanir(self):
        kod = ('işlev kare(x)\n    döndür x * x\nörnekler:\n    kare(3) == 9\n    sonra(1) == 2\n'
               'işlev sonra(n) = n + 1\nyazdır(kare(4), sonra(1))\n')
        with tempfile.TemporaryDirectory(prefix="petek_ornek_") as td:
            yol, ikili = os.path.join(td, "o.bal"), os.path.join(td, "o_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), _yorumla(yol))
            self.assertEqual(_calistir(ikili), (0, "16 2"))



class TestBicimleDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_yorumlayici_ile_ayni(self):
        from petek.tests.test_petek import BICIMLE_KOD
        kod = (BICIMLE_KOD +
               'fiyatlar = {"elma": 12.5, "armut": 7}\nfiyatlar içinden her ad, fiyat için\n'
               '    yazdır(biçimle(ad, genişlik: 8) + biçimle(fiyat, basamak: 2, genişlik: 9) + " TL")\n'
               'dene\n    yazdır(biçimle("a", basamak: 2))\nyakala e\n    yazdır(e)\n'
               'dene\n    yazdır(biçimle(3, hizala: "yukarı"))\nyakala e\n    yazdır(e)\n')
        with tempfile.TemporaryDirectory(prefix="petek_bicimle_") as td:
            yol, ikili = os.path.join(td, "b.bal"), os.path.join(td, "b_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            r = _yorumla(yol)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    komut = [sys.executable, ANA, "derle", yol, "-o", ikili] + (["--hızlı-gerçek"] if hizli else [])
                    d = subprocess.run(komut, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), r)



# Küme derlemesi (p_kume_*: ekleme sıralı karma küme; eşitlik sırasız)
KUME_DERLEME_KOD = (
    'A = {1, 2, 3}\nB = {3, 4}\n'
    'yazdır(A, B, uzunluk(A), 2 içinde A, 5 içinde A, tür(A), küme_mi(A), küme_mi(3), "a" içinde A, 1.5 içinde A)\n'
    'yazdır(birleşim(A, B), kesişim(A, B), fark(A, B), alt_küme_mi({1, 2}, A), alt_küme_mi(A, B))\n'
    'yazdır(küme(), küme([3, 1, 3, 2]), küme("arı"), küme({"a": 1, "b": 2}), küme(A), küme(boş), {2, 1} == {1, 2}, {1} != {1, 2})\n'
    'yazdır({1, 1.0, 2}, {1, 2} == {2.0, 1.0}, birleşim({1, 2}, {2.5}), kesişim({1, 2}, {2.0}), fark({1.5, 2}, {2}))\n'
    'yazdır({kesir(1, 2), kesir(2, 4), kesir(1, 3)}, {doğru, yanlış, doğru}, {"b", "a"}, [{1}, küme()], "{A}", metin(B))\n'
    'k = küme()\nk.ekle(5)\nekle(k, 3)\nk.ekle(5)\nyazdır(k, uzunluk(k), çıkar(k, 5), k)\n'
    'dene\n    çıkar(k, 9)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(en_büyük(küme()))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(ortalama(küme()))\nyakala e\n    yazdır(e)\n'
    'm = {"elma", "armut", "elma"}\nher meyve içinde m\n    yazdır(meyve)\nher i, meyve içinde m\n    yazdır(i, meyve)\n'
    'yazdır([x + "!" her x için m içinde], sırala(m, doğru), sırala(m, x => x), birleştir(sırala(m), "-"))\n'
    's = {3, 1, 2}\n'
    'yazdır(toplam(s), çarpım(s), ortalama(s), en_büyük(s), en_küçük(s), sırala(s), eşle(s, x => x * 2), süz(s, x => x > 1))\n'
    'yazdır(say(s, 2), hepsi_mi(s, x => x > 0), herhangi_mi(s, x => x > 2), grupla(s, x => x % 2))\n'
    'a = {1, 2}\nb = a\nb.ekle(3)\nc = kopya(a)\nc.ekle(4)\nyazdır(a, b, c, a == b, a == c)\n'
    'boşk = küme()\neğer boşk ise\n    yazdır("dolu")\ndeğilse\n    yazdır("boş küme")\n'
    'yazdır(boş_mu(küme()), boş_mu(boşk), boşk == küme())\n'
    'g = {1, 2, 3}\nher y içinde g\n    g.ekle(y + 10)\nyazdır(g, uzunluk(g))\n'
    'h = küme()\n1 .. 1000 arası her i için\n    h.ekle(i % 300)\n1 .. 299 arası 2 adım her i için\n    çıkar(h, i)\n'
    'h.ekle(1)\nyazdır(uzunluk(h), toplam(h), en_büyük(h), en_küçük(h), sırala(h)[0], sırala(h)[-1], küme(sırala(h)) == h)\n'
    'kalıp Nokta\n    x = 0\n    y = 0\np1 = Nokta(1, 2)\np2 = Nokta(1, 2)\np3 = Nokta(3, 4)\n'
    'yazdır(p1 == p2, p1 == p3, uzunluk(tekil([p1, p2, p3, p1])), Nokta(1, 2) içinde [p1, p3])\n'
    'kalıp Kutu\n    içerik = küme()\n    işlev koy(bu, x)\n        bu.içerik.ekle(x)\n        döndür bu\n'
    'kt = Kutu()\nkt.koy(2).koy(1).koy(2)\nyazdır(kt.içerik, kt)\n'
    'bk = boş\neğer doğru ise\n    bk = {1, 2}\nyazdır(bk, uzunluk(bk), 1 içinde bk)\n'
    'd = {"a": {1, 2}}\nd["a"].ekle(3)\nll = [{1}, {2, 3}]\nkl = kopya(ll)\nkl[0].ekle(5)\nyazdır(d, ll, kl, uzunluk(ll[1]))\n'
    'işlev ekle_hepsi(kk, liste)\n    her x içinde liste\n        kk.ekle(x)\n    döndür kk\n'
    'yazdır(ekle_hepsi(küme(), [3, 1, 3]), ekle_hepsi({"x"}, ["y", "x"]))\n'
    # Küme kurucu (2026-12-06): {ifade her x için kaynak (eğer koşul)}
    'yazdır({x % 3 her x için 1 .. 10 arası}, {x her x için [3, 1, 3] içinde eğer x > 0}, {c her c için "arı" içinde})\n'
    'yazdır({["a", "b", "a"] içindeki her c için c + "!"}, {[1, 2, 3] içindeki her x için eğer x > 1 ise x % 2})\n'
    'kk = {x * x her x için küme([-2, 2, 3]) içinde}\nyazdır(kk, tür(kk), uzunluk(kk), {x her x için [] içinde}, {1, 2})\n'
    'ss = {"a": 1, "b": 2}\nyazdır({v * 10 her v için değerler(ss) içinde}, {a2 her a2 için ss içinde}, {kesir(1, i) her i için 1 .. 4 arası})\n'
    'yy = 10\nişlev ff(n)\n    döndür {i * yy her i için 1 .. n arası eğer i % 2 == 1}\nyazdır(ff(5), ff(0))\n'
    'gg = m2 => {c her c için m2 içinde}\nyazdır(gg("kovan"), birleşim(gg("arı"), {"z"}))\n'
)
# Kurucuda anahtar/öğe ancak liste boş değilse hesaplanır: değere bağlı, açık ret ('{{1}: 2}' ve '{[1, 2]}' gibi sabitler
# yorumlayıcıda da her zaman hata verir; test_kesin_hata_yerlesik_ve_sozluk_anahtari)
# Anahtar ya da eleman olamayan değer: yorumlayıcının iletisiyle, onun gösterdiği yerde durur (kümede öğe, sözlükte ayraç;
# kurucuda l boşsa hiç hesaplanmaz)
KUME_KURUCU_HATALARI = [
    "l = [küme([1])]\nd = {e: 2 her e için l}\n",
    "l = [[1, 2]]\nyazdır({e her e için l})\n",
    "yazdır({[e] + [1] her e için 1 .. 3})\n",
    "l = [5, [1]]\nyazdır({\n    1,\n    l[1]})\n",
    "l = [5, [1]]\nyazdır({\n    1: 2,\n    l[1]: 3})\n",
    "a = [1]\neğer 1 > 0 ise\n    yazdır({1, a})\n",
    "işlev v(x, n)\n    eğer n > 0 ise\n        döndür boş\n    döndür x\nyazdır({1, v([1], 0)})\n",
]


class TestKumeDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_yorumlayici_ile_ayni(self):
        with tempfile.TemporaryDirectory(prefix="petek_kume_") as td:
            yol, ikili = os.path.join(td, "k.bal"), os.path.join(td, "k_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(KUME_DERLEME_KOD)
            r = _yorumla(yol)
            self.assertEqual(r[0], 0, r[1])
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    komut = [sys.executable, ANA, "derle", yol, "-o", ikili] + (["--hızlı-gerçek"] if hizli else [])
                    d = subprocess.run(komut, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), r)

    def test_kurucuda_anahtar_olamayan_deger(self):
        with tempfile.TemporaryDirectory(prefix="petek_kume_kurucu_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", kod, None) for i, kod in enumerate(KUME_KURUCU_HATALARI)]):
                self.assertEqual(y[0], 1)
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_asan_ubsan_werror_iki_sayi_kipi(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_kume_asan_") as td:
            bal = os.path.join(td, "kume.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(KUME_DERLEME_KOD)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(KUME_DERLEME_KOD, dosya_adi=bal, hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"kume_{int(hizli)}.c"), os.path.join(td, f"kume_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)



# Kesir derlemesi (p_kesir: 64 bit pay/payda; değişken tam ya da kesir tutabilir, gerçekle karışamaz)
KESIR_DERLEME_KOD = (
    'a = kesir(3, 4)\nb = kesir(1, 6)\n'
    'yazdır(a + b, a - b, a * b, a / b, a // b, a % b, a ** 2, a ** -2, -a, +a)\n'
    'yazdır(a + 1, 1 + a, a * 2, 2 / a, a - 1, 7 // a, a % 1, 7 % kesir(2, 3), kesir(-7, 2) // 2, kesir(-7, 2) % 2)\n'
    'yazdır(a < b, a > b, a == kesir(6, 8), a != b, a == 0.75, a < 0.8, 0.5 < a, a == 1, kesir(3, 1) == 3, 3 == kesir(3, 1))\n'
    'yazdır(kesir(2, 4), kesir(4, 2), kesir(-3, 6), kesir(3, -6), kesir(5), kesir(0, 5), kesir(-2, 3) ** -3, a ** 0)\n'
    'birikim = 0\nher k içinde [kesir(1, 2), kesir(1, 3), kesir(1, 6)]\n    birikim = birikim + k\n'
    'yazdır(birikim, kesir_mi(birikim), pay(birikim), payda(birikim), tür(birikim))\n'
    'y = 3\neğer yanlış ise\n    y = kesir(1, 2)\n'
    'yazdır(tür(y), y, kesir_mi(y), y + 1, y * 2, y - 5, y // 2, y % 2, y ** 2, y / 3, tür(y / 3))\n'
    'x = kesir(1, 3)\n'
    'yazdır(x + 0.5, x * 1.5, 0.25 + x, sayı(x), sayı(kesir(4, 2)), x / 0.5, x // 0.1, kesir(1, 4) ** 0.5, 2.0 ** kesir(1, 2))\n'
    'yazdır(kesir("3/4"), kesir(" -6 / 8 "), kesir("  7/ 21 "), kesir("+3/-9"), kesir("0.25"), kesir(0.125), kesir("üç"), kesir(2.5))\n'
    'yazdır(kesir("10"), kesir("1,5"), kesir("2.50"), kesir(-0.0), kesir(pay: 2, payda: 8))\n'
    'yazdır(pay(kesir(2, 6)), payda(kesir(2, 6)), pay(5), payda(5), pay(0.25), payda(0.25))\n'
    'l = [kesir(1, 2), kesir(3, 4), kesir(1, 4)]\n'
    'yazdır(l, toplam(l), en_büyük(l), en_küçük(l), ortalama(l), çarpım(l), sırala(l), sırala(l, doğru), sırala(l, v => -v))\n'
    'yazdır(mutlak(kesir(-2, 3)), taban(kesir(7, 2)), tavan(kesir(7, 2)), taban(kesir(-7, 2)), tavan(kesir(-7, 2)), karekök(kesir(1, 4)))\n'
    'yazdır(çift_mi(kesir(4, 2)), tek_mi(kesir(3, 1)), çift_mi(kesir(1, 2)), sayı_mı(kesir(1, 2)), tam_mı(kesir(4, 2)), tam_mı(kesir(1, 2)))\n'
    'yazdır(en_büyük(kesir(1, 2), 1), en_küçük(kesir(1, 2), 1), tür(en_büyük(1, kesir(1, 1))), tür(en_büyük(kesir(1, 1), 1)))\n'
    'yazdır(pozitif_mi(kesir(-1, 2)), negatif_mi(kesir(-1, 2)), asal_mı(kesir(14, 2)), yuvarla(kesir(1, 3), 3), yuvarla(kesir(5, 2)), yuvarla(kesir(-5, 2)))\n'
    'yazdır(yuvarla(sinüs(kesir(30, 1)), 3), kosinüs(kesir(0, 1)), yakın_mı(kesir(1, 3), 0.33333, 0.0001), kes_böl(kesir(7, 1), 2), kes_kalan(kesir(9, 1), kesir(4, 2)))\n'
    'yazdır(ek(kesir(1, 3), "i"), ek(kesir(3, 4), "de"), ek(kesir(5, 6), "den"), ek(kesir(4, 2), "e"), ek(kesir(-3, 7), "in"), "{kesir(2, 5):i}")\n'
    'yazdır(sayı_yaz(kesir(3, 4)), "|", sayı_yaz(kesir(-5, 6)), "|", sayı_yaz(kesir(7, 1000)), "|", sayı_yaz(kesir(4, 2)))\n'
    'yazdır(biçimle(kesir(2, 3), basamak: 3, genişlik: 8), biçimle(kesir(-1, 3), genişlik: 6, hizala: "sol"), biçimle(kesir(1, 3)), "|")\n'
    'd = {kesir(1, 2): "yarım", kesir(1, 4): "çeyrek"}\n'
    'yazdır(d[kesir(2, 4)], d, kesir(1, 2) içinde d, "{kesir(2, 3)} ve {kesir(4, 2)}", metin(kesir(5, 10)), tür(kesir(1, 2)))\n'
    'kalıp Tarif\n    ad = ""\n    oran = kesir(1, 2)\n    işlev iki_kat(bu)\n        döndür bu.oran * 2\n'
    't = Tarif("kek", kesir(3, 4))\nyazdır(t.ad, t.oran, t.iki_kat(), t)\n'
    'm = [kesir(1, 2), kesir(1, 3)]\nn = kopya(m)\nn.ekle(kesir(1, 4))\n'
    'yazdır(m, n, m == [kesir(2, 4), kesir(2, 6)], kesir(1, 3) içinde m, 1 içinde [kesir(1, 1)], tekil([kesir(2, 4), kesir(1, 2), 1, kesir(1, 1)]))\n'
    'yazdır(birleştir(m, ", "), say(n, kesir(1, 2)), hepsi_mi(n, v => v < 1), grupla(n, v => payda(v)), ters(m), m[0:1])\n'
    'işlev f(p, q = kesir(1, 2))\n    döndür p + q\n'
    'g = k => kesir(1, k)\nyazdır(f(1), f(kesir(1, 3)), f(1, q: kesir(1, 4)), g(5), eşle([1, 2, 3], g), süz([kesir(1, 2), kesir(3, 2)], v => v > 1))\n'
    'z = kesir(1, 2)\nz += 1\nz -= kesir(1, 4)\nz *= 2\nz /= 3\nyazdır(z, boş_mu(kesir(0, 1)), kesir(0, 1) ise "e" yoksa "h", değil kesir(1, 2), kesir(0, 1) veya kesir(1, 3))\n'
    'h = boş\neğer yanlış ise\n    h = kesir(1, 3)\n'
    'w = 5\neğer yanlış ise\n    w = kesir(1, 2)\n'
    'dene\n    yazdır(kesir(1, 0))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(1, 2) / 0)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(1, 2) // 0)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(1, 2) % 0)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(0, 1) ** -1)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir("abc"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir("1/2/3"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(1.5, 2))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir("1/0"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(doğru))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(h))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir("3", 4))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(3, kesir(1, 2)))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(pay("a"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(payda(doğru))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kes_böl(kesir(7, 2), 2))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(h + 1)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kesir(1, 3) - h)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(h < kesir(1, 3))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(w * h)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(yakın_mı(kesir(1, 3), h))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(kes_kalan(h, kesir(4, 2)))\nyakala e\n    yazdır(e)\n'
    'sx = kesir(1, 2)\nsx değerine göre\n    0 .. 1 ise yazdır("içinde")\n    değilse yazdır("dışında")\nsy = seç kesir(3, 2):\n    kesir(1, 2) .. 1 ise "ilk"\n    1 .. kesir(5, 2) ise "ikinci"\n    değilse "yok"\nyazdır(sy)\nsz = 0.75 değerine göre:\n    kesir(1, 2) .. kesir(3, 4) ise "aralıkta"\n    değilse "dışında"\nyazdır(sz)\n"b" değerine göre\n    kesir(1, 2) .. 1 ise yazdır("olmaz")\n    değilse yazdır("metin eşleşmez")\ndene\n    kesir(1, 2) değerine göre\n        kesir(1, 3) .. "z" ise yazdır("x")\n        değilse yazdır("y")\nyakala e\n    yazdır(e)\n'
    'st = 3\neğer yanlış ise\n    st = kesir(1, 3)\nst değerine göre\n    1 .. kesir(7, 2) ise yazdır("st içinde")\n    değilse yazdır("st dışında")\n'
)
# Python'un kesin Fraction/Decimal karşılaştırması (28 basamak; --hızlı-gerçek double'da tutulamaz)
KESIR_ONDALIK_KOD = ('yazdır(kesir(1, 3) == 0.3333333333333333333333333333, kesir(1, 3) > 0.3333333333333333333333333333, '
                     'kesir(1, 3) < 0.3333333333333333333333333334, 0.3333333333333333333333333333 < kesir(1, 3))\n')
KESIR_TUZAK_PROGRAMLARI = [
    # Tam sayı tutan kesir değişkeni tam sayıya bölünürse yorumlayıcıda ondalık sayı çıkar
    ("y = 7\neğer yanlış ise\n    y = kesir(1, 2)\ndene\n    yazdır(y / 2)\nyakala e\n    yazdır(\"yakalandı\")\n",
     "Bu bölme derlenmiş programda kesir değil ondalık sayı verirdi"),
    ("s = 0\n1 .. 50 arası her n için\n    s = s + kesir(1, n)\nyazdır(s)\n", "Kesrin payı ya da paydası 64 bit sınırını aştı."),
]


class TestKesirDerleme(unittest.TestCase):
    def _derle_calistir(self, td, ad, kod, hizli=False):
        yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        komut = [sys.executable, ANA, "derle", yol, "-o", ikili] + (["--hızlı-gerçek"] if hizli else [])
        d = subprocess.run(komut, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
        return yol, ikili, d

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_yorumlayici_ile_ayni(self):
        with tempfile.TemporaryDirectory(prefix="petek_kesir_") as td:
            for hizli in (False, True):
                for ad, kod in (("k", KESIR_DERLEME_KOD), ("o", KESIR_ONDALIK_KOD)):
                    if hizli and ad == "o":
                        continue
                    with self.subTest(program=ad, hizli_gercek=hizli):
                        yol, ikili, d = self._derle_calistir(td, ad, kod, hizli)
                        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                        r = _yorumla(yol)
                        self.assertEqual(r[0], 0, r[1])
                        self.assertEqual(_calistir(ikili), r)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_bilinen_farklar_tuzakla_biter(self):
        with tempfile.TemporaryDirectory(prefix="petek_kesir_tuzak_") as td:
            for i, (kod, parca) in enumerate(KESIR_TUZAK_PROGRAMLARI):
                with self.subTest(kod=kod):
                    _yol, ikili, d = self._derle_calistir(td, f"t{i}", kod)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    c = subprocess.run([ikili], capture_output=True, text=True, timeout=60)
                    self.assertNotEqual(c.returncode, 0)
                    cikti = _temizle(c.stdout + c.stderr)
                    self.assertIn(parca, cikti)
                    self.assertNotIn("yakalandı", cikti)  # bilinen fark tuzağı dene ile yakalanmaz

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_asan_ubsan_werror_iki_sayi_kipi(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_kesir_asan_") as td:
            bal = os.path.join(td, "kesir.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(KESIR_DERLEME_KOD)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(KESIR_DERLEME_KOD, dosya_adi=bal, hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"kesir_{int(hizli)}.c"), os.path.join(td, f"kesir_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)



GRAFIK_DERLEME_KOD = (
    'grafik_çiz({"elma": 12, "armut": 7, "kiraz": 0, "şeftali": 20})\n'
    'grafik_çiz([3, 1, 4, 1, 5], genişlik: 10, başlık: "Rakamlar")\n'
    'grafik_çiz({"Ocak": 120, "Şubat": 95.5}, genişlik: 20, başlık: "Bal hasadı (kg)")\n'
    'grafik_çiz([0.1, 0.25, 1.0, 0.333], 8)\n'
    'grafik_çiz({"yarım": kesir(1, 2), "çeyrek": kesir(1, 4), "tam": 1}, genişlik: 16)\n'
    'grafik_çiz([kesir(1, 3), kesir(2, 3), 1], genişlik: 3)\n'
    'grafik_çiz([0, 0, 0])\ngrafik_çiz({1: 5, 2: 10, 30: 15}, 5, 42)\n'
    'grafik_çiz([1, 3, 5, 7, 16], genişlik: 1)\ngrafik_çiz([kesir(1, 32), kesir(3, 32), kesir(5, 32), 1], genişlik: 1)\n'
    'grafik_çiz([0.03125, 0.09375, 1], genişlik: 1)\ngrafik_çiz([1, 2], genişlik: kesir(4, 2))\ngrafik_çiz([1, 2], genişlik: 10.0)\n'
    'grafik_çiz({"ğüşiöç": 1, "a": 2}, genişlik: 4, başlık: boş)\n'
    'grafik_çiz([kesir(9223372036854775807, 2), 9223372036854775807], genişlik: 7)\n'
    'grafik_çiz([9223372036854775807, 1, 4611686018427387904], genişlik: 200)\n'
    'grafik_çiz({doğru: 1, yanlış: 2})\ngrafik_çiz({kesir(1, 2): 3, 0: 4})\n'
    'b = boş\neğer yanlış ise\n    b = "Başlık"\ngrafik_çiz([1, 2], 4, b)\nb = "Var"\ngrafik_çiz([1, 2], 4, b)\n'
    'x = grafik_çiz([1])\nyazdır(x)\n'
    'd = {"a": 1}\nd["b"] = boş\nl = [1, boş, 3]\n'
    'dene\n    grafik_çiz(d)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz(l)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1, -2, 3])\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz({"a": 1, "b": -0.5})\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([], 10)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1, 2], 0)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1, 2], 201)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1, 2], 2.5)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1], 10.0 ** 30)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1], boş)\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz(["a", "b"])\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz({"x": "a"})\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([doğru])\nyakala e\n    yazdır(e)\n'
    'dene\n    grafik_çiz([1, kesir(-1, 3)])\nyakala e\n    yazdır(e)\n'
)


class TestGrafikDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_ve_asan_ubsan_yorumlayici_ile_ayni(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_grafik_") as td:
            bal = os.path.join(td, "grafik.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(GRAFIK_DERLEME_KOD)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    ikili = os.path.join(td, f"g_{int(hizli)}")
                    komut = [sys.executable, ANA, "derle", bal, "-o", ikili] + (["--hızlı-gerçek"] if hizli else [])
                    d = subprocess.run(komut, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), (0, r_cikti))
                    c_kod, mpdec = c_uret_egitim_ayrintili(GRAFIK_DERLEME_KOD, dosya_adi=bal, hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"grafik_{int(hizli)}.c"), os.path.join(td, f"grafik_asan_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

    def test_sozluk_ya_da_dizi_olmayan_veri_yorumlayicinin_iletisiyle_durur(self):
        with tempfile.TemporaryDirectory(prefix="petek_grafik_ret_") as td:
            for _ad, _b, y, sonuclar in _vakalari_isle(td, [("metin", 'grafik_çiz("abc")\n', None), ("sayi", "grafik_çiz(5)\n", None)]):
                self.assertEqual(y[0], 1)
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=_ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)


# CSV derlemesi: alanlar çalışma anında boş, sayı ya da metin olan değer türüdür (p_deger)
CSV_DERLEME_KOD = (
    's = csv_çöz("ad,yaş,şehir\nAyşe,12,Rize\nCan,9,\n")\nyazdır(s)\n'
    'her satır içinde s\n    yazdır(satır["ad"], satır["yaş"], satır["şehir"], tür(satır["yaş"]), tür(satır["şehir"]))\n'
    'p = csv_çöz("ad,puan\nA,10\nB,2.5\nC,abc\nD,\n")\ntoplam = 0\nher satır içinde p\n'
    '    eğer sayı_mı(satır["puan"]) ise\n        toplam += satır["puan"]\nyazdır(toplam)\n'
    'yazdır(p[0]["puan"] + 1, p[1]["puan"] * 2, p[0]["puan"] > 5, p[2]["puan"] == "abc", p[3]["puan"] boşsa 0)\n'
    'z = csv_çöz("a,b,c,d\n3,x,2.5,\n-4,yy,0,\n")\nr = z[0]\nq = z[1]\n'
    'yazdır(r["a"] + q["a"], r["a"] * q["a"], r["a"] / q["a"], r["a"] // q["a"], r["a"] % q["a"], r["a"] ** 2, r["c"] * r["a"])\n'
    'yazdır(r["b"] + q["b"], r["b"] * r["a"], r["a"] * r["b"], r["b"] < q["b"], r["b"] >= "x", r["a"] < q["a"], r["a"] == 3, '
    'r["a"] == 3.0, r["b"] == "x", r["d"] == boş)\n'
    'yazdır(r["a"] != r["b"], r["d"] boşsa "yok", r["a"] boşsa 7, tür(r["d"]), sayı_mı(r["a"]), metin_mi(r["b"]), tam_mı(r["c"]), '
    'tam_mı(r["a"]), boş_mu(r["d"]), boş_mu(r["b"]))\n'
    'yazdır(-r["a"], sayı(r["a"]), metin(r["a"]) + "!", ek(r["a"], "den"), r["a"] ve r["b"], r["d"] veya 5, değil r["a"])\n'
    'eğer r["d"] ise\n    yazdır("d dolu")\ndeğilse\n    yazdır("d boş")\n'
    'b = r["b"]\nyazdır("{b:i}", "{b}", büyük_harf(metin(b)))\n'
    'işlev çift(v)\n    döndür v * 2\nyazdır(çift(r["a"]), çift(r["b"]), çift(q["c"]))\n'
    'l = [r["a"], r["b"], r["d"]]\nyazdır(l, l[1], uzunluk(l), "x" içinde l, 3 içinde l, boş içinde l)\n'
    'd = {}\nher satır içinde z\n    her k, v içinde satır\n        d[v] = k\nyazdır(d, d[3], d["x"], d[boş])\n'
    'x = r["a"]\nx = x + 1\ny = r["b"]\ny = 5\nyazdır(x, y)\n'
    'kalıp Kayıt\n    ad = ""\n    değer = boş\n'
    'kl = []\nher satır içinde p\n    kl.ekle(Kayıt(satır["ad"], satır["puan"]))\nyazdır(kl)\n'
    'grafik_çiz({"a": p[0]["puan"], "b": p[1]["puan"]}, genişlik: 10)\n'
    'dene\n    grafik_çiz({"c": p[2]["puan"]})\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["b"] - 1)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["d"] + 1)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["b"] < 1)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["d"] < r["d"])\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["b"] * 1.5)\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(-r["b"])\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(sayı(r["d"]))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(sayı(r["b"]))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(r["b"] + r["d"])\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(csv_çöz("a,b\n1,2,3\n"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(csv_çöz("a,\\"b\n"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(csv_çöz("a,a\n1,2\n"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(csv_çöz("a,,b\n1,2,3\n"))\nyakala e\n    yazdır(e)\n'
    'dene\n    yazdır(csv_çöz("a\n1\n", "ab"))\nyakala e\n    yazdır(e)\n'
    'yazdır(csv_çöz("sep=;\r\nx;y\r\n1,5;0532\r\n"), csv_çöz("\ufeffa\tb\n-0\t+3\n"), csv_çöz("a|b\n1|2\n", "|"))\n'
)
JSON_DERLEME_KOD = r"""işlev dene_oku(m)
    dene
        yaz(json_çöz(m))
    yakala h
        yaz("!!", h)
her m içinde ["", "[1,]", "[1 2]", "\{\"a\" 1\}", "\{a:1\}", "\{\"a\":1,\}", "[1,2", "\"abc", "\"a\nb\"", "\"\\x\"", "\"\\u12g4\"", "01", "1.", "-", "1e+",
              "nullx", "[1] 2", "-Infinity", "[NaN]", "\"\\ud83d\"", "\"\\udc00a\"", "[1,\n\n ş]", "123456789.125", "1e-3", "\"\\u0000\"", "\"\t\"", "[[], \{\}]"]
    dene_oku(m)
işlev dene_yap(f)
    dene
        yaz(f())
    yakala h
        yaz("!!", h)
v = json_çöz("\{\"s\": 5, \"m\": \"çay\", \"d\": [3, \"x\", null], \"z\": \{\"k\": true\}, \"b\": null\}")
dene_yap(() => v["yok"])
dene_yap(() => v["s"]["a"])
dene_yap(() => v["d"][3])
dene_yap(() => v["d"]["a"])
dene_yap(() => v["d"][0.5])
dene_yap(() => v["b"][0])
dene_yap(() => v["d"] + 1)
dene_yap(() => v["z"] - v["d"])
dene_yap(() => uzunluk(v["s"]))
dene_yap(() => ekle(v["m"], 1))
dene_yap(() => çıkar(v["d"], 9))
dene_yap(() => al(v["d"], "a", 0))
dene_yap(() => anahtarlar(v["s"]))
dene_yap(() => json_çöz(v["d"]))
dene_yap(() => json_metin(v, v["d"]))
dene_yap(() => json_metin(v, v["d"][0]))
dene_yap(() => json_metin(kesir(1, 2)))
dene_yap(() => json_metin({"a": küme([1])}))
dene_yap(() => json_metin({0.5: 1}))
dene_yap(() => [1, 2, 3][v["s"]])
dene_yap(() => v["m"][1:] + v["m"][0])
dene_yap(() => [1, 2, 3][v["b"]:v["d"][0]])
dene_yap(() => v == json_çöz(json_metin(v)))
dene_yap(() => [v["d"] == [3, "x", boş], v["z"] == {"k": doğru}, 3 içinde v["d"], "k" içinde v["z"], içerir_mi(v["m"], "a")])
dene_yap(() => json_metin([dosya_bilgisi(".")["klasör_mü"], csv_çöz("a,b\n1,x\n")], "--"))
dene_yap(() => [json_metin({1: "a", 2.0: "b"}), json_metin({doğru: 1}, 0), json_metin([[], {}, [[]]], 1.0)])
s = {"sıra": 1}
s["böl"] = böl("p,q", ",")
s["böl"][0] = 4
s["csv"] = csv_çöz("a\n1\n")
s["csv"][0]["a"] = "z"
yaz(s, json_metin(s))
v["kendi"] = v
dene_yap(() => json_metin(v))
derin = json_çöz("[1]")
için i = 1 .. 3000
    derin = [derin]
yaz(uzunluk(derin))
"""
# Her çağrı bütün değer türleriyle denenir: sonuç ya da ileti yorumlayıcıdakiyle aynı olmalı
DEGER_CAGRILARI = """büyük_harf(x)|kırp(x)|bayt_sayısı(x)|karakterler(x)|yazıdan_sayı(x)|böl(x)|böl("a 3b", x)|değiştir(x, "a", "z")|değiştir("ab3", x, x)
birleştir(x, "-")|birleştir([1, "a", boş], x)|x.başlar_mı("a")|biter_mi("ab", x)|ek(x, "den")|yuvarla(x)|yuvarla(x, 1)|mutlak(x)|karekök(x)|taban(x)|sinüs(x)
logaritma(x, 2)|logaritma(8, x)|arksinüs(x)|arkkosinüs(x)|arktanjant(x)|arktanjant(2, x)|çift_mi(x)|pozitif_mi(x)|asal_mı(x)|sayı_yaz(x)|pay(x)|bit_ve(x, 3)|bit_değil(x)|sola_kaydır(1, x)|kes_böl(7, x)|yakın_mı(x, 1)
toplam(x)|ortalama(x)|x.çarpım()|bayttan_metin(x)|terslen(x)|sıralan(x)|tekil(x)|ekli(x, 5)|sırala(x)|sırala(x, k => metin(k), doğru)|eşle(x, k => metin(k) + "!")
süz(x, k => k)|grupla(x, k => k)|hepsi_mi(x)|herhangi_mi(x, k => k == 1)|ters(x)|en_büyük(x)|x.en_küçük()|say(x)|say(x, 1)|say(x, "a")|say(x, doğru)
say(x, k => k == 1)|say([1, 2, 1], x)|say("abab", x)|bul(x, "a")|bul(x, 1)|bul("abab", x, 1)|bul([1, 2, 1], 1, x)|içerir_mi("ab3", x)|içerir_mi({"a": 1}, x)
al({"a": 1}, x)|x içinde {"a": 1}|x içinde küme([1, 2])|küme(x)|değer_al(x)|biçimle(x, 2)|biçimle(x, genişlik: 5)|dosya_oku(x)|x.dosya_var_mı()
klasör_listele(x)|ortam_al(x, "v")|csv_çöz(x)""".replace("\n", "|").split("|")
DEGER_ARGUMAN_KOD = 'değerler_l = json_çöz("[null, 3, 1.5, \\"yok3\\", \\"3\\", \\"\\", true, false, [1, 2], [\\"a\\", \\"b\\", \\"a\\"], [1, \\"a\\"], ' \
    '[true, 1, 0], \\{\\"a\\": 1\\}, -2, \\"ığü\\", [3.5, 1, 2], [null], 4.0]")\nişlev iz(x, ad)\n    yaz(ad)\n    döndür x\n' + "".join(
        f"her x içinde değerler_l\n    dene\n        yaz({c})\n    yakala h\n        yaz({i}, h)\n" for i, c in enumerate(DEGER_CAGRILARI)) + \
    'v = değerler_l\ndene\n    yaz(değiştir(iz(v[3], "bir"), iz(v[1], "iki"), iz(v[4], "üç")), bul(iz(v[9], "dört"), iz("b", "beş")))\n' \
    '    yaz(büyük_harf(iz(v[1], "altı")))\nyakala h\n    yaz(h)\n'
def _json_rastgele_program(r):
    """Rastgele JSON metnini okuyup yolları, işlemleri ve değiştirmeleri deneyen program; her deneme kendi 'dene' bloğundadır."""
    import json

    def kacir(m):
        return json.dumps(m, ensure_ascii=False).replace("{", "\\{").replace("}", "\\}")

    def deger(d):
        k = r.random()
        if d <= 0 or k < 0.5:
            return r.choice([None, True, False, 0, r.randint(-50, 50), round(r.uniform(-9, 9), 3), 1.0, "", "a", "lokum şöleni", "5", "Ğ😀"])
        if k < 0.75:
            return [deger(d - 1) for _ in range(r.randint(0, 4))]
        return {r.choice(["a", "b", "ad", "ş", "boş yer"]): deger(d - 1) for _ in range(r.randint(0, 4))}

    def petek(v):
        if v is None or isinstance(v, bool):
            return {None: "boş", True: "doğru", False: "yanlış"}[v]
        if isinstance(v, str):
            return kacir(v)
        if isinstance(v, list):
            return "[" + ", ".join(map(petek, v)) + "]"
        return "{" + ", ".join(f"{kacir(k)}: {petek(x)}" for k, x in v.items()) + "}" if isinstance(v, dict) else repr(v)

    def yol(v):
        s = ""
        while isinstance(v, (list, dict)) and v and r.random() < 0.8:
            i = r.choice(list(v)) if isinstance(v, dict) else r.randrange(len(v))
            s += f"[{kacir(i) if isinstance(v, dict) else r.choice([i, i - len(v)])}]"
            v = v[i]
        return s
    satirlar = []
    for i in range(5):
        v = [deger(3), deger(4), deger(2)]
        satirlar.append(f"v{i} = json_çöz({kacir(json.dumps(v, ensure_ascii=r.random() < 0.5, indent=r.choice([None, 1])))})\n")
        for j in range(10):
            hedef, sabit = f"v{i}{yol(v)}", petek(deger(2))  # sözlüğe metin olmayan anahtar yazmak derlemede açık ret olduğundan
            a, b = (f"v{i}{yol(v)}" + (r.choice(["[0]", "[9]", '["yok"]', "[1.5]"]) if r.random() < 0.12 else "") for _ in "ab")
            islem = r.choice([
                f"yaz({a} {r.choice(['+', '-', '*', '/', '==', '!='])} {b})", f"yaz({a} == {sabit}, tür({b}))", f"{hedef} = {sabit}", f"{hedef} += 1",
                f"her e içinde {a}\n        yaz(e)", f"her k, e içinde {a}\n        yaz(k, e)", f"yaz([q her q için {a}], uzunluk({a}))",
                f"yaz({b} içinde {a})", f"yaz(içerir_mi({a}, {sabit}))", f"{a}.ekle({sabit})", f"yaz(çıkar({a}, {r.choice(['0', '-1', kacir('a')])}))",
                f"yaz(al({a}, \"a\", {sabit}), anahtarlar({a}), değerler({a}))", f"yaz({a}[{r.choice(['1:', '0:2', '::-1'])}])",
                f"yaz(json_metin({a}, {r.choice(['boş', '2', kacir('--')])}))", f"yaz(json_çöz(json_metin({a})) == {a}, kopya({a}) == {a})",
                f"yaz(json_metin({sabit}))", f"x{i}_{j} = {sabit}\n    yaz(x{i}_{j}, değil {a}, metin({a}))", f"yaz(sayı({a}))"])
            satirlar.append(f"dene\n    {islem}\nyakala h\n    yaz(\"!\", h)\n")
        satirlar.append(f"yaz(v{i})\n")
    return "".join(satirlar)


def _islev_degeri_rastgele_program(r):
    """Yerleşiği değer olarak kullanan programlar: işlev listesi, sözlüğü, parametresi ve koleksiyon işlevleri iç içe."""
    metinler = ["ali", "Çiğ", "", "ıhlamur", "3", "4,5", "İğde"]
    m2m, m2s, l2s = ("büyük_harf", "küçük_harf", "kırp", "metin"), ("uzunluk", "karakter_sayısı", "bayt_sayısı"), ("toplam", "en_büyük", "en_küçük", "uzunluk")
    s2b, s2s = ("çift_mi", "tek_mi", "pozitif_mi", "negatif_mi"), ("mutlak", "taban", "tavan", "yuvarla", "metin")

    def ml():
        ogeler = [f'"{r.choice(metinler)}"' for _ in range(r.randint(1, 4))]
        return "[" + ", ".join(ogeler + (["5"] if r.random() < 0.15 else [])) + "]"

    def sl():
        return "[" + ", ".join(str(r.choice((3, -4, 2.5, 7, 0, -1.25))) for _ in range(r.randint(1, 4))) + "]"
    satirlar = ["işlev uygula(g, l)", "    döndür eşle(l, g)", f"f = {r.choice(m2m[:3])}", f'g = [{", ".join(r.sample(m2m[:3], 2))}]',
                f't = {{"a": {r.choice(m2s)}, "b": {r.choice(m2s)}}}']
    for i in range(6):
        ifade = r.choice((
            lambda: f"eşle({ml()}, {r.choice(m2m + m2s)})",
            lambda: f"{r.choice(('en_büyük', 'en_küçük'))}({ml()}, {r.choice(m2m[:3] + m2s)})",
            lambda: f"{r.choice(('en_büyük', 'en_küçük'))}({sl()}, {r.choice(('mutlak', 'taban', 'x => -x', 'x => x * x'))})",
            lambda: f"{r.choice(('süz', 'say', 'hepsi_mi', 'herhangi_mi'))}({sl()}, {r.choice(s2b)})",
            lambda: f"{r.choice(('sırala', 'grupla'))}({ml()}, {r.choice(m2m[:3] + m2s)})",
            lambda: f"eşle({sl()}, {r.choice(s2s)})",
            lambda: f"eşle([{sl()}, {sl()}], {r.choice(l2s)})",
            lambda: f"en_büyük([{sl()}, {sl()}], {r.choice(l2s)})",
            lambda: f"uygula(f, {ml()})",
            lambda: f"g[{r.randint(0, 1)}]({ml()}[-1])",
            lambda: f't["{r.choice("ab")}"]({ml()}[0])',
            lambda: f"eşle({ml()}, x => f(x) + metin(uzunluk(x)))",
        ))()
        satirlar += ["dene", f"    yaz({ifade})", "yakala h", "    yaz(h)"] if r.random() < 0.6 and i < 5 else [f"yaz({ifade})"]
    return "\n".join(satirlar) + "\n"


class TestIslevDegeriDerleme(unittest.TestCase):
    """2026-12-29: yerleşik işlev değer olarak (eşle(l, büyük_harf)) ve anahtar işlevli en_büyük / en_küçük."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261229)
        with tempfile.TemporaryDirectory(prefix="petek_islev_degeri_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _islev_degeri_rastgele_program(r), None) for i in range(16)]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_hata_cagrinin_dosyasinda_gorunur(self):
        """Yerleşik yüklenen dosyada çağrılıyorsa hata o dosyanın satırında, ana programda çağrılıyorsa ana programdadır."""
        with tempfile.TemporaryDirectory(prefix="petek_islev_degeri_modul_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write("islem = büyük_harf\nişlev hepsine(l, g)\n    döndür eşle(l, g)\n")
            for ad, son, yer in (("ana", "yaz(eşle(l, m.islem))", "ana.bal - Satır 4, "), ("modul", "yaz(m.hepsine(l, uzunluk))", "m.bal - Satır 3, ")):
                with self.subTest(ad):
                    yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad)
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(f'kullan "m"\nyaz(m.hepsine(["a"], uzunluk), m.islem("b"))\nl = ["a", 5]\n{son}\n')
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    y = _yorumla(yol)
                    self.assertIn(yer, y[1])
                    self.assertEqual(_calistir(ikili), y)

    def test_ayni_adli_degisken(self):
        """Başka bir işlevin aynı adlı parametresi ya da kalıp alanı yerleşiği örtmez; görünen değişken örter."""
        kodlar = {
            "parametre": 'işlev f(uzunluk)\n    döndür uzunluk + 1\nyaz(f(2), eşle(["ab"], uzunluk))\n',
            "alan": 'kalıp K\n    uzunluk = 3\nyaz(K().uzunluk, eşle(["ab"], uzunluk))\n',
        }
        if _MPDEC_VAR and C_DERLEYICI:
            with tempfile.TemporaryDirectory(prefix="petek_islev_degeri_ad_") as td:
                for ad, _b, y, sonuclar in _vakalari_isle(td, [(ad, kod, None) for ad, kod in kodlar.items()]):
                    self.assertEqual(y, (0, "3 [2]"))
                    for kip, (d_rc, d_cikti), c in sonuclar:
                        with self.subTest(ad, kip=kip):
                            self.assertEqual((d_rc, c), (0, y), d_cikti)

    def test_acik_ret(self):
        with tempfile.TemporaryDirectory(prefix="petek_islev_degeri_ret_") as td:
            for ad, kod, ileti in (
                ("degisken", "f = petek_kuyruğu\nk = f(2)\n", "'petek_kuyruğu' işlevi derlemede henüz desteklenmiyor (Satır 2)"),
                ("tablo", 't = {"a": yuvarla, "b": petek_kuyruğu}\nyaz(t["a"](1.5))\n', "'petek_kuyruğu' işlevi derlemede henüz desteklenmiyor (Satır 1)"),
            ):
                with self.subTest(ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(ileti, d_cikti)

    def test_derlerken_ve_denetlerken_ekran_silinmez(self):
        """Yanlış çağrı, yerleşik örnek argümanlarla denenerek bulunur; 'temizle' denenirken kullanıcının ekranı silinmez."""
        from unittest import mock
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.denetle import denetle_kaynak
        from petek.tur_cikarimi import TurCikarimHatasi
        for kod in ("temizle()\n", "f = temizle\nf()\n", "l = [1]\nl.temizle()\n"):
            with self.subTest(kod), mock.patch("os.system") as sistem:
                denetle_kaynak(kod)
                try:
                    c_uret_egitim_ayrintili(kod)
                except TurCikarimHatasi:
                    pass
                sistem.assert_not_called()


def _ic_islev_rastgele_program(r):
    """Adları birbirini örten iç içe işlevler, varsayılan parametreler ve kısa işlevler. Dosya düzeyindeki adlar (A, B) ile
    işlevlerin içindeki adlar ayrıdır; değişkenler iç işlevlerden önce tanımlanır, böylece her program derlenir."""
    satirlar, sayac = ["A = 3", "B = 7"], [0]

    def ifade(adlar, d=0):
        k = r.random()
        if k < 0.25:
            return str(r.randint(0, 9))
        if k < 0.7 or d > 1:
            return r.choice(adlar)
        return f"({ifade(adlar, d + 1)} {r.choice('+-*')} {ifade(adlar, d + 1)}) % 97"

    def cagri(adlar, islevler):
        ad, parametreler, varsayilanli = r.choice(islevler)
        degerler = [ifade(adlar) for _p in parametreler]
        n = len(parametreler) - (r.randint(0, 1) if varsayilanli else 0)
        if n > 1 and r.random() < 0.3:
            return f"{ad}({parametreler[1]}: {degerler[1]}, {parametreler[0]}: {degerler[0]})"
        return f"{ad}({', '.join(degerler[:n])})"

    def islev(g, disardakiler, derinlik):
        sayac[0] += 1
        ad, bosluk = f"f{sayac[0]}", "    " * (g + 1)
        parametreler = r.sample("xyz", r.randint(1, 2))
        varsayilanli = r.random() < 0.5
        yazim = parametreler[:-1] + [parametreler[-1] + f" = {r.choice(['A', 'B + 1', '4'])}"] if varsayilanli else parametreler
        satirlar.append(f"{'    ' * g}işlev {ad}({', '.join(yazim)})")
        yereller = r.sample("abc", r.randint(1, 2))
        gorunen = [a for a in disardakiler if a not in yereller]
        for y in yereller:
            satirlar.append(f"{bosluk}değişken {y} = {ifade(parametreler + gorunen + ['A'])}")
        adlar = sorted(set(disardakiler) | set(parametreler) | set(yereller))
        islevler = [islev(g + 1, adlar, derinlik + 1) for _i in range(r.randint(1, 2))] if derinlik < 2 else []
        for _i in range(r.randint(1, 3)):
            k, hedef = r.random(), r.choice(yereller)
            if islevler and k < 0.3:
                satirlar.append(f"{bosluk}{hedef} = {cagri(adlar, islevler)}")
            elif islevler and k < 0.6:
                f_ad, f_par, f_var = r.choice(islevler)
                if len(f_par) - f_var > 1:
                    satirlar.append(f"{bosluk}yaz([{f_ad}(k, {ifade(adlar)}) her k için [1, 2]])")
                else:
                    satirlar.append(bosluk + r.choice((f"yaz(eşle([1, {ifade(adlar)}], {f_ad}))",
                                                       f"yaz([{f_ad}(k) her k için [1, 2]])", f"tut{len(satirlar)} = {f_ad}; yaz(tut{len(satirlar)}(2), tut{len(satirlar)})")))
            elif k < 0.75:
                satirlar.append(f"{bosluk}{r.choice(adlar)} += {r.randint(1, 5)}")
            elif k < 0.9:
                satirlar.append(f"{bosluk}kısa{len(satirlar)} = (k, n = {ifade(adlar)}) => k * n + {hedef}; "
                                f"yaz(kısa{len(satirlar)}(2), kısa{len(satirlar)}(n: 3, k: {ifade(adlar)}))")
            else:
                satirlar.append(f"{bosluk}yaz({hedef}, 5 / {ifade(adlar)} olmazsa -1)")
        satirlar.append(f"{bosluk}döndür {ifade(adlar)}")
        return ad, parametreler, varsayilanli

    islevler = [islev(0, [], 0) for _i in range(2)]
    satirlar.extend(f"yaz({cagri(['A', 'B'], islevler)})" for _i in range(4))
    return "\n".join(satirlar) + "\n"


class TestIcIslevDerleme(unittest.TestCase):
    """2026-12-29: işlevin içinde 'işlev', '=>' kısa işlevde varsayılan parametre ve işlev değerine adlı argüman."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261229)
        with tempfile.TemporaryDirectory(prefix="petek_ic_islev_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _ic_islev_rastgele_program(r), None) for i in range(24)]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yuklenen_dosyada(self):
        """İç işlev ve varsayılanlar yüklenen dosyanın adlarını görür; hata o dosyanın satırında görünür."""
        with tempfile.TemporaryDirectory(prefix="petek_ic_islev_modul_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write("taban = 10\nkat = (x, n = taban) => x * n\nişlev sayaç()\n    değişken adet = 0\n    işlev artır(k = taban)\n"
                        "        adet += k\n        döndür 100 / (adet - 25)\n    döndür [artır(), artır(7), artır(k: 1), adet]\n"
                        "işlev boz(b)\n    işlev böl_(p)\n        döndür 1 / (p - b)\n    döndür eşle([1, 2], böl_)\n")
            for ad, son, yer in (("sonuc", "yaz(m.boz(3))", None), ("hata", "yaz(m.boz(2))", "m.bal - Satır 11, ")):
                with self.subTest(ad):
                    yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad)
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(f'kullan "m"\ntaban = 2\nyaz(m.kat(3), m.kat(3, 4), m.kat(n: 1, x: 5))\nm.taban = 20\nyaz(m.kat(3), m.sayaç())\n{son}\n')
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    y = _yorumla(yol)
                    self.assertEqual(y[0] != 0, yer is not None, y[1])
                    self.assertIn(yer or "", y[1])
                    self.assertEqual(_calistir(ikili), y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_asan_ubsan(self):
        """Yakalanan değişkenler ve varsayılanlar bellek hatasız ve uyarısız derlenir."""
        import random
        from concurrent.futures import ThreadPoolExecutor
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        r = random.Random(29)
        kodlar = [_ic_islev_rastgele_program(r) for _i in range(5)]
        kodlar.append('işlev f(ad)\n    değişken l = []\n    işlev koy(x, son = "!")\n        l.ekle(ad + x + son)\n        döndür uzunluk(l)\n'
                      '    eşle(["a", "b"], koy)\n    g = (x, n = l) => koy(x) + uzunluk(n)\n    döndür [g("c"), g("d", ["z"]), uzunluk(l)]\n'
                      'yaz(f("k"), f("ç"))\nh = (x, kullanılmayan = 5) => x\nyaz(h(1), h(1, 2))\n')
        with tempfile.TemporaryDirectory(prefix="petek_ic_islev_asan_") as td:
            def isle(i):
                yol, cf, bf = (os.path.join(td, f"p{i}{u}") for u in (".bal", ".c", "_asan"))
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kodlar[i])
                c_kod, mpdec = c_uret_egitim_ayrintili(kodlar[i], dosya_adi=yol)
                with open(cf, "w", encoding="utf-8") as f:
                    f.write(c_kod)
                comp = subprocess.run([C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                                       "-Wno-unused-parameter", "-Wno-clobbered", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                                       "-fno-sanitize-address-use-after-scope", "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"]
                                      + (["-lmpdec"] if mpdec else []), capture_output=True, text=True, timeout=180)
                if comp.returncode:
                    return comp.stderr, None, None
                run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                return "", (run.returncode, _temizle(run.stdout + run.stderr)), _yorumla(yol)
            with ThreadPoolExecutor(max_workers=6) as havuz:
                sonuclar = list(havuz.map(isle, range(len(kodlar))))
        for i, (uyari, c, y) in enumerate(sonuclar):
            with self.subTest(i):
                self.assertEqual(uyari, "")
                self.assertEqual(c, y)

    def test_acik_ret(self):
        with tempfile.TemporaryDirectory(prefix="petek_ic_islev_ret_") as td:
            for ad, kod, ileti in (
                ("once", "işlev f()\n    yaz(g())\n    işlev g()\n        döndür 1\nf()\n", "(Satır 2)"),
                ("kuresel", "a = 1\nişlev f()\n    a = 2\n    işlev g()\n        döndür a\n    döndür g()\nyaz(f())\n",
                 "'a' işlevin dışında da var; yerel olması için dıştaki işlevde 'değişken a = ...' yaz"),
            ):
                with self.subTest(ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(ileti, d_cikti)


def _blok_islev_rastgele_program(r):
    """f, g, h işlevleri dosya düzeyinde ve iç içe bloklarda (koşul, döngü, 'dene') yeniden yeniden tanımlanır; çağrıların
    bir kısmı tanımdan öncedir. Baştaki blok üç adı da en az iki kez tanımlı yapar."""
    s = ["A = 3", "B = [1, 2]", "sayı_ = 0", f"eğer A {r.choice('<>')} 2 ise"]
    for a in "fgh":
        s += [f"    işlev {a}(x)", f"        döndür x * {r.randint(1, 9)}"]

    def ifade(yerel, d=0):
        k = r.random()
        if k < 0.3:
            return str(r.randint(0, 9))
        if k < 0.65 or d > 1:
            return r.choice(yerel + ["A", "sayı_", "uzunluk(B)"])
        return f"({ifade(yerel, d + 1)} {r.choice('+-*')} {ifade(yerel, d + 1)}) % 97"

    def cagri(yerel):
        a = r.choice("fgh")
        return r.choice((f"{a}({ifade(yerel)})", f"{a}({ifade(yerel)})", f"{a}(x: {ifade(yerel)})", f"toplam(eşle([1, {ifade(yerel)}], {a}))",
                         f"toplam([{a}(k) her k için B])", f"(y => {a}(y) + 1)({ifade(yerel)})"))

    def tanim(b):
        a, k = r.choice("fgh"), r.random()
        s.append(f"{b}işlev {a}(x)")
        if k < 0.3:
            s.extend((f"{b}    eğer x > {r.randint(0, 3)} ve x < 50 ise", f"{b}        döndür {a}(x - 1) + {ifade(['x'])}"))
        elif k < 0.45:
            s.extend((f"{b}    eğer x < 0 ise", f"{b}        döndür {cagri(['x'])}"))
        elif k < 0.6:
            s.extend((f"{b}    değişken t = {ifade(['x'])}", f"{b}    işlev iç(m)", f"{b}        t += m", f"{b}        döndür t",
                      f"{b}    iç({ifade(['x'])})"))
        elif k < 0.7:
            s.append(f"{b}    sayı_ += 1")
        s.append(f"{b}    döndür {'iç(1)' if 0.45 <= k < 0.6 else ifade(['x'])}")

    def blok(d, n):
        b = "    " * d
        for _i in range(n):
            k = r.random()
            if k < 0.33:
                tanim(b)
            elif k < 0.6 or d > 2:
                s.extend((f"{b}dene", f"{b}    yaz({cagri([])}, {cagri([])})", f"{b}yakala e", f"{b}    yaz(e)"))
            elif k < 0.7:
                s.append(b + r.choice((f"A = {ifade([])}", f"B.ekle({ifade([])})", f"yaz({r.choice('fgh')})")))
            elif k < 0.85:
                s.append(f"{b}eğer {ifade([])} > {r.randint(0, 5)} ise")
                blok(d + 1, r.randint(1, 3))
                s.append(f"{b}değilse")
                blok(d + 1, r.randint(1, 3))
            elif k < 0.93:
                s.append(b + r.choice(("2 kez tekrarla", f"her i{d} içinde [1, 2]")))
                blok(d + 1, r.randint(1, 3))
            else:
                s.append(f"{b}dene")
                blok(d + 1, r.randint(1, 2))
                s.extend((f"{b}    yaz(1 / {r.choice('01')})", f"{b}yakala h{d}"))
                blok(d + 1, r.randint(1, 2))

    blok(0, r.randint(5, 9))
    s.extend(("dene", "    yaz(f(1), g(2), h(3))", "yakala e", "    yaz(e)"))
    return "\n".join(s) + "\n"


def _tur_degisir_rastgele_program(r):
    """Türü sürekli değişen değişkenler, parametreler ve dönüş değerleri; işlemlerin çoğu tür uyuşmazlığında 'dene' ile yakalanır."""
    sabitler = ["0", "3", "-2", '"a"', '"12"', '""', "doğru", "boş", "[]", "[1, 2]", '["x"]', '{"a": 1}', "{}"]
    ekler = ["5", '"e"', "boş"]

    def ifade(adlar, d=0):
        k = r.random()
        if d > 2 or k < 0.35:
            return r.choice(adlar)
        a, b = ifade(adlar, d + 1), ifade(adlar, d + 1)
        if k < 0.6:
            return f"({a} {r.choice(('+', '+', '-', '*', '//', '==', '<'))} {b})"
        if k < 0.75:
            return f"({a} ise {b} yoksa {ifade(adlar, d + 1)})"
        if k < 0.8:
            return f"({a} boşsa {b})"
        if k < 0.85 and adlar != ["p"]:
            return f"{r.choice('fg')}({a})"
        return f"{r.choice(('metin', 'tür', 'mantık', 'uzunluk', 'sayı', 'dizi', 'kopya', 'büyük_harf', 'metin_mi', 'boş_mu'))}({a})"

    def deyim(b, adlar):
        v, k = r.choice(adlar), r.random()
        if k < 0.65:
            s.extend((f"{b}dene", f"{b}    {v} {r.choice(('=', '=', '=', '+='))} {ifade(adlar)}", f"{b}yakala h", f"{b}    yaz(h)"))
        elif k < 0.8:
            s.extend((f"{b}eğer mantık({v}) ise", f"{b}    {v} = {r.choice(sabitler)}", f"{b}değilse", f"{b}    {v} = {r.choice(sabitler)}"))
        else:
            s.extend((f"{b}dene", f"{b}    her o içinde {v}", f"{b}        yaz(o, tür(o))", f"{b}    {v}.ekle({r.choice(ekler)})",
                      f"{b}yakala h", f"{b}    yaz(h)"))
        s.append(f"{b}yaz({v}, tür({v}))")

    s = []
    for a in "fg":
        s.extend((f"işlev {a}(p)", f'    p = p ise p yoksa {r.choice(sabitler)}'))
        for _i in range(r.randint(1, 2)):
            deyim("    ", ["p"])
        s.extend((f"    eğer mantık(p) ise döndür p", f"    döndür {r.choice(sabitler)}"))
    adlar = ["x", "y", "z"]
    for a in adlar:
        s.extend(f"{a} = {c}" for c in r.sample(sabitler[:8], 2) + [r.choice(sabitler)])
    for _i in range(r.randint(5, 9)):
        deyim("", adlar)
    return "\n".join(s) + "\nyaz(x, y, z)\n"


class TestTurDegisirDerleme(unittest.TestCase):
    """2026-12-29: türü değişen değişken, alan ve dönüş değeri çalışma anı değeri olur (ortak vakalar: TUR_DEGISIR_VAKALARI)."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261229)
        derlenen = 0
        with tempfile.TemporaryDirectory(prefix="petek_tur_degisir_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _tur_degisir_rastgele_program(r), None) for i in range(40)]):
                for kip, (d_rc, _d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        if d_rc or "derlenmiş program" in c[1]:  # açık ret ya da belgelenmiş çalışma anı sınırı
                            continue
                        derlenen += 1
                        self.assertEqual(c, y)
        self.assertGreater(derlenen, 40)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yuklenen_dosyada(self):
        with tempfile.TemporaryDirectory(prefix="petek_tur_degisir_modul_") as td:
            for ad, kod in (("m", 'ayar = 1\nişlev al_()\n    döndür ayar\n'), ("n", 'ad = 1\n'), ("o", 'ad = "o"\n')):
                with open(os.path.join(td, ad + ".bal"), "w", encoding="utf-8") as f:
                    f.write(kod)
            kod = ('kullan "m" a olarak\nyaz(a.al_() + 1)\na.ayar = "x"\nyaz(a.al_() + "y", a.ayar)\n'
                   'kullan "n"\nyaz(ad + 1)\nkullan "o"\nyaz(ad + "b")\n')
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("ana", kod, None)])
            self.assertEqual(y, (0, "2\nxy x\n2\nob"))
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    def test_acik_ret(self):
        """16 kattan derin liste başka türde bir değerle birleşemez; sözlük, kesir, küme, işlev ve kalıp nesnesi ise derlenip
        yorumlayıcıyla aynı çıktıyı verir."""
        with tempfile.TemporaryDirectory(prefix="petek_tur_degisir_ret_") as td:
            for ad, deger, tur in (("derin", DERIN_LISTE, DERIN_LISTE_TURU),):
                with self.subTest(ret=ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(f'x = "a"\nx = {deger}\nyaz(x)\n')
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(f"'x' önce metin (Satır 1), sonra {tur} oluyor (Satır 2)", d_cikti)
            degerler = [("sozluk", "{1: 2}"), ("kume", "küme([1])"), ("islev", "n => n"), ("kalip", "K()"), ("kesir", "[kesir(1, 2)]")]
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [(
                "deger_olan",
                "kalıp K\n    a = 1\n" + "".join(f'işlev f_{a}()\n    x = "a"\n    x = {d}\n    döndür x\nyaz(f_{a}())\n' for a, d in degerler),
                None,
            )])
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)


class TestBlokIslevDerleme(unittest.TestCase):
    """2026-12-29: dosya düzeyindeki blokta tanımlanan ve yeniden tanımlanan işlevler (ortak vakalar: BLOK_ISLEV_VAKALARI)."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261229)
        derlenen = 0
        with tempfile.TemporaryDirectory(prefix="petek_blok_islev_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _blok_islev_rastgele_program(r), None) for i in range(24)]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        if d_rc:  # yalnız yorumlayıcıda da hata verecek satır bildirilebilir
                            self.assertIn("Bu programda hata var", d_cikti)
                            continue
                        derlenen += 1
                        self.assertEqual(c, y)
        self.assertGreater(derlenen, 40)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yuklenen_dosyada(self):
        with tempfile.TemporaryDirectory(prefix="petek_blok_islev_modul_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write("taban = 10\neğer taban > 5 ise\n    işlev kat(x, n = taban)\n        döndür x * n\ndeğilse\n    işlev kat(x, n = taban)\n"
                        "        döndür 0\nişlev kullanan(x)\n    döndür kat(x, 2) + 1\n")
            kod = ('kullan "m" a olarak\neğer doğru ise\n    işlev kat(x)\n        döndür x + 1000\nyaz(kat(1), a.kat(2), a.kat(n: 3, x: 5), a.kullanan(4))\n'
                   "a.taban = 7\nyaz(a.kat(2), eşle([1, 2], a.kat))\n")
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("ana", kod, None)])
            self.assertEqual(y, (0, "1001 20 15 9\n14 [7, 14]"))
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yuklenen_dosyanin_kaliplari(self):
        """Yüklenen dosyanın iki kez tanımlanan, değer olarak verilen ve programınkiyle aynı adı taşıyan kalıpları."""
        kovan = ('kalıp Araç\n    işlev kur(ad)\n        bu.ad = ad\n    işlev eski()\n        döndür "eski {bu.ad}"\nilk = Araç("ilk")\n'
                 'kalıp Araç\n    işlev kur(ad, hız = 10)\n        bu.ad = ad\n        bu.hız = hız\n    işlev eş()\n'
                 '        döndür Araç(bu.ad + "2", bu.hız * 2)\nkalıp Kutu\n    içerik = boş\n    işlev koy(x)\n        bu.içerik = x\n'
                 '        döndür bu\n    işlev hazır(x)\n        döndür Kutu().koy(x)\n    işlev içi()\n        döndür bu.içerik\n'
                 'işlev üret(k, x)\n    döndür k(x)\nseçilen = Kutu\nişlev geç(x)\n    döndür sonra(x)\n')
        ana = ('kullan "m" m olarak\nyaz(m.ilk.eski(), m.Araç("tren").eş(), m.üret(m.Araç, "bisiklet"), m.Kutu.hazır(3))\n'
               'yaz(m.seçilen == m.Kutu, m.seçilen().koy("x"), m.Kutu)\nkalıp Kutu\n    renk = "mavi"\n'
               'her k içinde [Kutu, m.Kutu, m.Araç]\n    dene\n        yaz(k, k())\n    yakala h\n        yaz(h)\n'
               's = {Kutu: "benim", m.Kutu: "onun"}\nyaz(s, s[m.seçilen], Kutu == m.Kutu, Kutu() == m.Kutu())\n'
               'dene\n    yaz(m.geç(1))\nyakala h\n    yaz(h)\ndene\n    yaz(m.Kutu.olmaz())\nyakala h\n    yaz(h)\nyaz(m.Kutu.içi())\n')
        with tempfile.TemporaryDirectory(prefix="petek_kovan_kalip_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write(kovan)
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("ana", ana, None)])
            self.assertEqual(y[0], 1)
            self.assertTrue(y[1].startswith(
                'eski ilk Araç(ad="tren2", hız=20) Araç(ad="bisiklet", hız=10) Kutu(içerik=3)\ndoğru Kutu(içerik="x") <kalıp Kutu>\n'
                '<kalıp Kutu> Kutu(renk="mavi")\n<kalıp Kutu> Kutu(içerik=boş)\n\'ad\' parametresine değer verilmedi.\n'
                '{<kalıp Kutu>: "benim", <kalıp Kutu>: "onun"} onun yanlış yanlış\n'
                "'sonra' adında bir değişken veya işlev tanımlanmamış.\n'Kutu' kalıbında 'olmaz' metodu bulunamadı.\n"), y[1])
            self.assertIn("m.bal - Satır 21, Sütun 16\n  'bu' adında bir değişken veya işlev tanımlanmamış.", y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yuklenen_dosyada_islevden_atama(self):
        with tempfile.TemporaryDirectory(prefix="petek_blok_islev_atama_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write("işlev küp(x)\n    döndür x * x * x\nişlev boz()\n    küp = 3\nişlev kullanan(x)\n    döndür küp(x)\n")
            kod = ('kullan "m" a olarak\nkullan "m"\nyaz(a.küp(2), küp(2), a.kullanan(3))\na.boz()\nyaz(a.küp, küp(2))\ndene\n    yaz(a.kullanan(3))\n'
                   "yakala h\n    yaz(h)\n")
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("ana", kod, None)])
            self.assertEqual(y, (0, "8 8 27\n3 8\n'küp' bir işlev değildir (sayı türünde)."))
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    def test_acik_ret(self):
        with tempfile.TemporaryDirectory(prefix="petek_blok_islev_ret_") as td:
            for ad, kod, ileti in (
                ("yakala", "dene\n    yaz(1 / 0)\nyakala h\n    işlev f()\n        döndür h\n    yaz(f())\n",
                 "'yakala h' bloğunda tanımlanan bir iç işlev ya da kısa işlev hata değişkenini kullanıyor"),
                ("derin", f"işlev f(x)\n    döndür x\nf = {DERIN_LISTE}\nyaz(f)\n",
                 f"'f' önce 1 parametreli işlev (Satır 1), sonra {DERIN_LISTE_TURU} oluyor (Satır 3)"),
                ("kalip", "her i içinde [1]\n    kalıp D\n        a = i\n", "döngünün içinde tanımlanan kalıp ('D') derlenmiyor"),
            ):
                with self.subTest(ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(ileti, d_cikti)


class TestJsonDerleme(unittest.TestCase):
    """2026-12-28: json_çöz, json_metin ve karışık türlü sözlük/liste derlenmiş programda yorumlayıcıdaki sonucu verir."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_ve_asan_ubsan_yorumlayici_ile_ayni(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_json_") as td:
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("json", JSON_DERLEME_KOD, None)])
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)
                    c_kod, mpdec = c_uret_egitim_ayrintili(JSON_DERLEME_KOD, dosya_adi=os.path.join(td, "json.bal"), hizli_gercek=bool(kip))
                    cf, bf = os.path.join(td, f"j{len(kip)}.c"), os.path.join(td, f"j{len(kip)}_asan")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    comp = subprocess.run([C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                                           "-Wno-unused-parameter", "-Wno-clobbered", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                                           "-fno-sanitize-address-use-after-scope", "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"]
                                          + (["-lmpdec"] if mpdec else []), capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual((run.returncode, run.stderr, _temizle(run.stdout)), (0, "", y[1]))

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261228)
        with tempfile.TemporaryDirectory(prefix="petek_json_rastgele_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _json_rastgele_program(r), None) for i in range(16)]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    def test_deger_argumanlari(self):
        with tempfile.TemporaryDirectory(prefix="petek_deger_arguman_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [("değer", DEGER_ARGUMAN_KOD, None)]):
                self.assertGreater(len(y[1].splitlines()), len(DEGER_CAGRILARI) * 18)
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    def test_desteklenmeyen_deger_durur(self):
        # Derlenmiş programın karşılayamadığı birleşim: farklı bir sonuç vermez, 'dene' ile de yakalanmadan durur
        with tempfile.TemporaryDirectory(prefix="petek_deger_dur_") as td:
            for i, kod in enumerate(("yaz(v[0] < v[1])",)):
                with self.subTest(kod=kod):
                    yol = os.path.join(td, f"d{i}.bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write('v = json_çöz("[\\"д\\", \\"ж\\"]")\n'
                                + f"dene\n    {kod}\nyakala h\n    yaz(h)\n")
                    ikili = os.path.join(td, f"d{i}")
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    s = subprocess.run([ikili], capture_output=True, text=True)
                    self.assertNotEqual(s.returncode, 0)
                    self.assertEqual(s.stdout, "")
                    self.assertIn("derlenmiş programda", s.stderr)
                    self.assertIn("petek program.bal", s.stderr)


def _csv_rastgele_metin(r):
    """csv_çöz rastgele sınaması için metin (başlık + satırlar ya da rastgele parçalar)."""
    if r.random() < 0.6:
        ayr = r.choice([",", ";", "\t"])
        bas = ayr.join(r.choice(["ad", "yaş", "not", "şehir", "", " x "]) for _ in range(r.randint(1, 4)))
        satirlar = [bas] + [ayr.join(r.choice(["", "12", "-3", "0532", "3,5", "2.5", '"a;b"', '"x""y"', "Ç ş", " 7 ", "abc"])
                                     for _ in range(r.randint(0, 5))) for _ in range(r.randint(0, 4))]
        m = r.choice(["\n", "\r\n", "\r"]).join(satirlar)
        if r.random() < 0.2:
            m = r.choice(["sep=;", "sep=,", "sep=\t", "SEP=;"]) + r.choice(["\n", "\r\n"]) + m
    else:
        parcalar = ["a", "Ç", "ş", " ", ",", ";", "\t", '"', "\n", "\r", "\r\n", "1", "0", "-", ".", "12", "3,5", "0532",
                    "sep=;", "|", '""', '"a,b"', '"x\ny"', '"q""r"', "1e5", "+3", "\u3000"]
        m = "".join(r.choice(parcalar) for _ in range(r.randint(0, 14)))
    if r.random() < 0.1:
        m = "\ufeff" + m
    return m


class TestCsvDerleme(unittest.TestCase):
    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_ve_asan_ubsan_yorumlayici_ile_ayni(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_csv_") as td:
            bal = os.path.join(td, "csv.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(CSV_DERLEME_KOD)
            r_rc, r_cikti = _yorumla(bal)
            self.assertEqual(r_rc, 0, r_cikti)
            for hizli in (False, True):
                with self.subTest(hizli_gercek=hizli):
                    ikili = os.path.join(td, f"c_{int(hizli)}")
                    komut = [sys.executable, ANA, "derle", bal, "-o", ikili] + (["--hızlı-gerçek"] if hizli else [])
                    d = subprocess.run(komut, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), (0, r_cikti))
                    c_kod, mpdec = c_uret_egitim_ayrintili(CSV_DERLEME_KOD, dosya_adi=bal, hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"csv_{int(hizli)}.c"), os.path.join(td, f"csv_asan_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, "")
                    self.assertEqual(_temizle(run.stdout), r_cikti)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_csv_oku_dosyadan(self):
        with tempfile.TemporaryDirectory(prefix="petek_csv_dosya_") as td:
            dosyalar = {
                "excel.csv": "\ufeffsep=;\r\nkovan;bal\r\nKaçkar;120\r\nUludağ;95,5\r\n".encode("utf-8"),
                "bozuk.csv": "ad,şehir\nAyşe,İzmir\n".encode("cp1254"),
                "nul.csv": b"a,b\n1,\x002\n",
                "fazla.csv": "ad,yaş\nA,1\nB,2,3\n".encode("utf-8"),
                "cok.csv": ("x,y\n" + "".join(f"{i},{i * 7 % 13}\n" for i in range(2000))).encode(),
            }
            for ad, icerik in dosyalar.items():
                with open(os.path.join(td, ad), "wb") as fh:
                    fh.write(icerik)
            y = lambda ad: os.path.join(td, ad).replace("\\", "/")
            kod = (f'yazdır(csv_oku("{y("excel.csv")}"))\n'
                   f'dene\n    yazdır(csv_oku("{y("excel.csv")}", ","))\nyakala e\n    yazdır(e)\n'
                   f'v = csv_oku("{y("cok.csv")}")\nt = 0\nher r içinde v\n    t = t + r["x"] * r["y"]\nyazdır(uzunluk(v), t, v[1999])\n'
                   + "".join(f'dene\n    csv_oku("{y(ad)}")\nyakala e\n    yazdır(e)\n'
                             for ad in ("bozuk.csv", "nul.csv", "fazla.csv", "yok.csv", "."))
                   + f'csv_oku("{y("bozuk.csv")}")\n')
            bal = os.path.join(td, "oku.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            r = _yorumla(bal)
            self.assertNotEqual(r[0], 0)
            self.assertIn("CSV UTF-8", r[1])
            ikili = os.path.join(td, "oku_ikili")
            d_rc, d_cikti = _derle(bal, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_csv_metinleri_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261205)

        def kacir(m):
            return (m.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
                    .replace("\t", "\\t").replace("{", "\\{").replace("}", "\\}"))
        parcalar = []
        for i in range(150):
            ayr = r.choice([None] * 8 + [",", ";", "\t", "|", "ş", "", "ab"])
            arg = f'"{kacir(_csv_rastgele_metin(r))}"' + ("" if ayr is None else f', "{kacir(ayr)}"')
            parcalar.append(f'yazdır("#{i}")\ndene\n    yazdır(csv_çöz({arg}))\nyakala e\n    yazdır("HATA", e)\n')
        with tempfile.TemporaryDirectory(prefix="petek_csv_rastgele_") as td:
            bal, ikili = os.path.join(td, "r.bal"), os.path.join(td, "r_ikili")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write("".join(parcalar))
            r_sonuc = _yorumla(bal)
            d_rc, d_cikti = _derle(bal, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r_sonuc)


KIYAS_ESITLIK_KODU = """işlev f(x) = x == "a"
yazdır(f(1), f("a"), 1 == "1", 1 != "1", 2.5 == "x", [1] == ["a"], [] == [], [1, 2] != ["a"])
sayac = 0
işlev yan()
    sayac += 1
    döndür sayac
yazdır(yan() == "x", sayac, boş == 1, {"a": 1} == {"a": "b"}, doğru == "doğru")
l = [1, 2, 3]
yazdır("a" == l, l != 5, 3 == l[2])
puan = 90
not_harfi = puan değerine göre:
    85 .. 100        ise "Pekiyi"
    70 .. 84         ise "İyi"
    "muaf", "izinli" ise "Geçti"
    değilse              "Kaldı"
yazdır(not_harfi)
işlev harf(puan)
    değişken h = puan değerine göre:
        85 .. 100 ise "A"
        70 .. 84 ise "B"
        "muaf", "izinli" ise "M"
        değilse "C"
    döndür h
yazdır(harf(90), harf(70), harf("muaf"), harf(12), harf("z"))
x = 5
x değerine göre
    "beş" ise
        yazdır("metin")
    5 ise
        yazdır("sayı")
a = [1]
b = ["a"]
yazdır(a[1:] == b[1:], a[1:] != b[1:])
s1 = {"k": 1}
s2 = {"k": "v"}
çıkar(s1, "k")
çıkar(s2, "k")
yazdır(s1 == s2, s1 != s2)
"""

KIYAS_METIN_KODU = """işlev kontrol(s)
    değişken n = uzunluk(s)
    değişken t = ""
    0 .. n - 1 arası her i için
        t += s[i]
    değişken g = ""
    n - 1 .. 0 arası -1 adım her i için
        g += s[i]
    değişken h = ""
    her c içinde s
        h += c
    değişken z = ""
    1 .. n arası her i için
        z += s[-i]
    yazdır(n, t == s, h == s, g == z, s[0], s[-1], s[n // 2])
    yazdır(s[3:9], s[::-1] == g, s[::7], s[-5:], s[n:], s[2:2], s[-1000:3], s[::-13])
    döndür boş

kısa = "çğıöşü"
kontrol(kısa)
uzun_ascii = "abcdefghijklmnopqrstuvwxyz" * 10
kontrol(uzun_ascii)
uzun_tr = "Çalışkan arılar ğüşıöç kovanda bal yapar 🐝🍯 ve şenlik! " * 9
kontrol(uzun_tr)
karisik = "a" * 70 + "ş" + "b" * 40 + "🐝"
kontrol(karisik)
# palindrom (iki uçtan)
işlev palindrom_mu(s)
    değişken i = 0
    değişken j = uzunluk(s) - 1
    i < j iken
        eğer s[i] != s[j] ise
            döndür yanlış
        i += 1
        j -= 1
    döndür doğru
p = "ğüş" * 40 + "x" + "şüğ" * 40
yazdır(palindrom_mu(p), palindrom_mu(p + "a"))
# önbellek taşması: 12 farklı uzun metin sırayla
metinler = []
1 .. 12 arası her k için
    metinler.ekle(("ş" + metin(k)) * 30)
değişken top = ""
0 .. 59 arası her q için
    her m içinde metinler
        top += m[q]
yazdır(uzunluk(top), top[:40], top[-20:])
dene
    yazdır(uzun_tr[uzunluk(uzun_tr)])
yakala e
    yazdır(e)
dene
    yazdır(uzun_tr[-uzunluk(uzun_tr) - 1])
yakala e
    yazdır(e)
dene
    yazdır(""[0])
yakala e
    yazdır(e)
yazdır(uzun_tr[-uzunluk(uzun_tr)], uzun_tr[1000:], uzun_tr[50:60:3])
"""

KIYAS_METIN_HIZ_KODU = """s = "çalışkan arı " * 15385
yazdır(uzunluk(s))
değişken say1 = 0
her c içinde s
    eğer c == "ı" ise
        say1 += 1
değişken say2 = 0
0 .. uzunluk(s) - 1 arası her i için
    eğer s[i] == "ş" ise
        say2 += 1
değişken say3 = 0
değişken j = 0
j < uzunluk(s) iken
    eğer s[j] == s[uzunluk(s) - 1 - j] ise
        say3 += 1
    j += 1
değişken kmer = {}
0 .. uzunluk(s) - 5 arası her i için
    p = s[i:i + 5]
    eğer p kmer içinde ise
        kmer[p] += 1
    değilse
        kmer[p] = 1
yazdır(say1, say2, say3, uzunluk(kmer))
"""

KIYAS_UYARI_KODU = """i = 100
a = 0
b = 0
k = 0
x = ""
işlev say()
    0 .. 2 arası her i için
        boş
    a = 5
    a += 1
    a, b = b, a
    her k içinde [1, 2]
        boş
    dene
        x = "a" + metin(1 / 0)
    yakala x
        boş
    döndür i
5 .. 1 arası her j için
    yazdır(j)
yazdır(say(), i, a, b, k, x)
yazdır(say())
"""

# Bulgu 1 ve 3: 600 MB'tan çok geçici metin ve liste, küçük canlı veri; uzun ömürlü kalıp, liste ve sözlük toplamalar
# boyunca bozulmamalı
KIYAS_BELLEK_KODU = """kalıp Kayıt:
    ad = ""
    puanlar = []

parça = "petek" * 2000
kayıtlar = []
sözlük = {}
toplam = 0
1 .. 30000 arası her i için
    s = parça + metin(i)
    l = [s, s + "!"]
    toplam += uzunluk(l[1])
    eğer i % 1000 == 0 ise
        kayıtlar.ekle(Kayıt("k{i}", [i, i * 2]))
        sözlük["k{i}"] = metin(i) * 3
özet = 0
her k içinde kayıtlar
    özet += k.puanlar[1] + uzunluk(k.ad) + uzunluk(sözlük[k.ad])
yazdır(toplam, uzunluk(kayıtlar), özet)
"""


GC_ADRES_KODU = """işlev sayfa_ekle(hedef, no, boy)
    değişken sayfa = []
    değişken i = 0
    iken i < boy
        sayfa.ekle((no * 7919 + i * 31) % 251)
        i += 1
    sayfa[2] = no % 256
    değişken n = uzunluk(sayfa)
    i = 0
    iken i < n
        hedef.ekle(sayfa[i])
        i += 1

işlev akış(adet, boy)
    değişken sonuç = []
    değişken i = 0
    iken i < adet
        sayfa_ekle(sonuç, i, boy)
        i += 1
    döndür sonuç

değişken s = akış(40, 700)
değişken s2 = akış(3, 700)
değişken bozuk = 0
değişken k = 0
iken k < uzunluk(s)
    değişken beklenen = ((k // 700) * 7919 + (k % 700) * 31) % 251
    eğer k % 700 == 2 ise
        beklenen = k // 700
    eğer s[k] != beklenen ise
        bozuk += 1
    k += 1
yaz(bozuk, uzunluk(s), uzunluk(s2))
"""

# Yakalanan hatanın iletisi, onu saklayacak kutu ayrılırken çöp toplayıcının görmediği bir yerde duruyordu
GC_ARI_KODU = """işlev işçi(n)
    bozuk = 0
    her i içinde 1 .. 400
        dene
            hata_fırlat("{n}.{i}")
        yakala h
            g = () => h
            eğer g() != "{n}.{i}" ise
                bozuk += 1
    döndür bozuk

l = [arı başlat işçi(n) her n için [1, 2, 3]]
yaz([a.bekle() her a için l], işçi(4))
"""

# Her büyük (ve her 23.) ayırmadan önce çöp toplamayı zorlar, boşalan bellek öbeklerini 0x5A ile doldurur
GC_ZORLA_C = """#include <gc.h>
#include <string.h>
void *__real_GC_malloc(size_t);
void *__real_GC_malloc_atomic(size_t);
static __attribute__((noinline)) void yigin_sil(void) {
    volatile char b[4096];
    for (int i = 0; i < 4096; i++) b[i] = 0;
}
static __attribute__((noinline)) void zorla(size_t n) {
    static long say = 0;
    if (++say % 23 != 0 && n < 256) return;
    yigin_sil();
    GC_gcollect();
    size_t b = 16;
    while (b < n) b *= 2;
    for (size_t k = b > 64 ? b / 4 : 16; k <= b; k *= 2)
        for (int i = 0; i < (k > 65536 ? 4 : 24); i++) {
            void *c = __real_GC_malloc_atomic(k);
            if (c) memset(c, 0x5A, k);
        }
}
void *__wrap_GC_malloc(size_t n) { zorla(n); return __real_GC_malloc(n); }
void *__wrap_GC_malloc_atomic(size_t n) { zorla(n); return __real_GC_malloc_atomic(n); }
"""


def _gc_var():
    if not C_DERLEYICI:
        return False
    from petek.c_arka_uc import gc_kullanilabilir_mi
    return gc_kullanilabilir_mi(C_DERLEYICI)


class TestKiyasBulgulariDerleme(unittest.TestCase):
    """Kıyas düzeneğinin (2026-12-12) derleyici bulguları: tam sayı üs taşmasında işlenenler (bulgu 10), kesin hatanın
    yorumlayıcının iletisiyle bildirilmesi (11), farklı türlerin eşitliği (5), uyarıların derleme sırasında yazılması (14),
    uzun metinde doğrusal indeks, dilim ve harf harf gezme (2)."""

    def _yaz(self, td, ad, kod):
        yol = os.path.join(td, ad + ".bal")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        return yol, os.path.join(td, ad + "_ikili")

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_us_tasmasi_islenenleri_gosterir(self):
        vakalar = (
            ("x = 2\nyazdır(x ** 70)\n", "Tam sayı 64 bit sınırını aştı: 2 ** 70", "orada tam sayılar sınırsızdır"),
            ("e = -1\nyazdır(2 ** e)\n", "Negatif üs derlenmiş programda tam sayı sonucu veremez.",
             "Üssü gerçek sayı yap (ör. 2 ** -1.0)"),
        )
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_us_") as td:
            for i, (kod, ileti, ipucu) in enumerate(vakalar):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"u{i}", kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    rc, cikti = _calistir(ikili)
                    self.assertNotEqual(rc, 0)
                    self.assertIn(ileti, cikti)
                    self.assertIn(ipucu, cikti)
                    self.assertNotIn("^", cikti.split("|")[0])

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_kesin_hata_yorumlayicinin_iletisiyle(self):
        vakalar = (
            ('yazdır("başla")\nyazdır([0] * 3)\n', 2, "'dizi' ile 'sayı' çarpılamaz.", "küme kurucu kullan"),
            ('yazdır(1)\nişlev f(x)\n    döndür x + "a"\nyazdır(f(1))\n', 3, "Metin ile sayı doğrudan toplanamaz.", "metin(...)"),
            ('s = "abc"\ns[0] = "x"\n', 2, "Yalnızca liste veya sözlük elemanlarına atama yapılabilir (metin verilemez).",
             "Bu işlem yorumlayıcıda da hata verir."),
            # Eskiden "henüz derlenemiyor" diye reddedilenler (sözlük/küme sıralaması, boş ya da küme toplamı, kesir + metin)
            ('yazdır({"a": 1} < {"b": 2})\n', 1, "'sözlük' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.",
             "Bu işlem yorumlayıcıda da hata verir."),
            ("yazdır(boş + 1)\n", 1, "'boş' ile 'sayı' toplanamaz.", "Değer boş: "),
            ("yazdır({1, 2} < {1, 2, 3})\n", 1, "'küme' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.",
             "alt_küme_mi(A, B)"),
            ("yazdır({1} + {2})\n", 1, "'küme' ile 'küme' toplanamaz.", "birleşim(A, B)"),
            ('yazdır(kesir(1, 2) + "a")\n', 1, "Metin ile kesir doğrudan toplanamaz.", "metin(...)"),
        )
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_kesin_") as td:
            for i, (kod, satir, ileti, ipucu) in enumerate(vakalar):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"k{i}", kod)
                    self.assertIn(ileti, _yorumla(yol)[1])
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(f"Bu programda hata var (Satır {satir}): {ileti}", d_cikti)
                    self.assertIn(ipucu, d_cikti)
                    self.assertNotIn("henüz derlenemiyor", d_cikti)
            # Açık ret kalan: türleri başka bir satırdaki çatışma yüzünden güvenilmez işlem (burada l[0] çalışma anında 5'tir)
            capisma = ("l = []\nişlev f()\n    ekle(l, 5)\n1 .. 2 arası her i için\n    eğer i == 2 ise\n"
                       f"        yazdır(l[0] % 2)\n        ekle(l, {DERIN_LISTE})\n    eğer i == 1 ise\n        f()\n")
            for i, kod in enumerate((capisma,)):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"deger{i}", kod)
                    self.assertEqual(_yorumla(yol)[0], 0)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor", d_cikti)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_kesin_hata_yerlesik_ve_sozluk_anahtari(self):
        """Derleyicinin reddettiği saf yerleşik çağrısı ve anahtar olamayan kesin türle sözlük erişimi yorumlayıcıda da
        her değerde hata verir: 'henüz derlenemiyor' değil, yorumlayıcının iletisi ve ipucuyla 'Bu programda hata var'."""
        kalip = "kalıp A:\n    x = 1\n"
        vakalar = (
            ("l = [1, 2]\nyazdır(al(l, 0, 5))\n", 2),
            ("l = [1, 2]\nyazdır(l.al(0, varsayılan: 5))\n", 2),
            ('s = {"a": 1}\nyazdır(al(s, "a", 1, 2))\n', 2),
            ("yazdır(uzunluk(1, 2))\n", 1),
            ('yazdır(karekök("4"))\n', 1),
            (kalip + "a = A()\nyazdır(uzunluk(a))\n", 4),
            ("yazdır({[1]: 2})\n", 1),
            (kalip + "s = {A(): 1}\n", 3),
            ('s = {"x": 1}\ns[{"a": 1}] = 2\n', 2),
            ('s = {"x": 1}\nyazdır(s[küme([1])])\n', 2),
            (kalip + 's = {"x": 1}\nyazdır(A() s içinde)\n', 4),
            (kalip + 's = {"x": 1}\nyazdır(s.al(A()))\n', 4),
            ("yazdır({[1, 2]})\n", 1),
            ("d = {{1}: 2}\n", 1),
            ("yazdır([1] {1, 2} içinde)\n", 1),
            (kalip + "yazdır({A()})\n", 3),
            # Eskiden açık retle reddedilenler (RED_PROGRAMLAR)
            ("yazdır(en_küçük(4, 7, 1))\n", 1),
            ('yazdır(sinüs("30"))\n', 1),
            ('yazdır(yakın_mı("a", 1))\n', 1),
            ('yazdır(kes_böl("a", 2))\n', 1),
            ("yazdır(bit_ve(doğru, 1))\n", 1),
        )
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_yerlesik_") as td:
            for i, (kod, satir) in enumerate(vakalar):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"y{i}", kod)
                    rc, y_cikti = _yorumla(yol)
                    self.assertNotEqual(rc, 0)
                    satirlar = y_cikti.splitlines()
                    ileti = satirlar[1].strip()
                    ipucu = next((x.split("Petek İpucu:", 1)[1].strip() for x in satirlar if "Petek İpucu:" in x),
                                 "Bu işlem yorumlayıcıda da hata verir.")
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(f"Bu programda hata var (Satır {satir}): {ileti}", d_cikti)
                    self.assertIn(f"İpucu: {ipucu}", d_cikti)
            # Sonucu değere bağlı olanlar derlenir: 'belki' anahtar (burada boş, yorumlayıcıda çalışır) ve kurucu anahtarı
            # (liste boşsa hiç hesaplanmaz)
            for _ad, _b, y, sonuclar in _vakalari_isle(td, [
                    ("r0", "işlev f(b)\n    eğer b ise\n        döndür [1]\n    döndür boş\n"
                           's = {"x": 1}\nyazdır(f(yanlış) s içinde)\n', None),
                    ("r1", "l = [[1]]\nyazdır({e: 1 her e için l})\n", None)]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=_ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)
            yol, ikili = self._yaz(td, "golge", "işlev f(al)\n    döndür al(1, 2)\nyazdır(f((a, b) => a + b))\n")
            self.assertEqual(_derle(yol, ikili)[0], 0)
            self.assertEqual(_calistir(ikili), _yorumla(yol))

    def _asan_dogrula(self, td, ad, kod, beklenen):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        for hizli in (False, True):
            with self.subTest(ad=ad, hizli_gercek=hizli):
                c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=ad + ".bal", hizli_gercek=hizli)
                cf = os.path.join(td, f"{ad}_{int(hizli)}.c")
                bf = os.path.join(td, f"{ad}_asan_{int(hizli)}")
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(c_kod)
                cmd = [
                    C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-function", "-Wno-unused-parameter",
                    "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                    "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                ] + (["-lmpdec"] if mpdec else [])
                comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                self.assertEqual(comp.returncode, 0, comp.stderr)
                run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stderr, "")
                self.assertEqual(_temizle(run.stdout), beklenen)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_farkli_turlerin_esitligi(self):
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_esit_") as td:
            yol, ikili = self._yaz(td, "esit", KIYAS_ESITLIK_KODU)
            r = _yorumla(yol)
            self.assertEqual(r[0], 0, r[1])
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "esit", KIYAS_ESITLIK_KODU, r[1])

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_uyarilar_derleme_sirasinda_yorumlayicidaki_gibi(self):
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_uyari_") as td:
            self._yaz(td, "uy", KIYAS_UYARI_KODU)
            r = subprocess.run([sys.executable, ANA, "uy.bal"], cwd=td, capture_output=True, text=True, timeout=60)
            d = subprocess.run([sys.executable, ANA, "derle", "uy.bal", "-o", "uy_ikili"], cwd=td, capture_output=True,
                               text=True, timeout=180, stdin=subprocess.DEVNULL)
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            self.assertIn("işlevin dışında tanımlı", r.stderr)
            self.assertIn("boş bir aralıktır", r.stderr)
            self.assertEqual(d.stderr, r.stderr)  # bayt bayt aynı (renk kodları dahil), her uyarı bir kez
            c = subprocess.run([os.path.join(td, "uy_ikili")], capture_output=True, text=True, timeout=60)
            self.assertEqual(c.stdout, r.stdout)
            self.assertEqual(c.stderr, "")  # derlenmiş program çalışırken uyarı yazmaz

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_uzun_metinde_indeks_dilim_ve_gezme(self):
        import time
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_metin_") as td:
            yol, ikili = self._yaz(td, "metin", KIYAS_METIN_KODU)
            r = _yorumla(yol)
            self.assertEqual(r[0], 0, r[1])
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "metin", KIYAS_METIN_KODU, r[1])
            # 200 bin harflik metinde gezme, s[i], iki uçtan s[i] ve 5 harflik dilim: eskiden her erişim metni baştan
            # sayıyordu (dakikalar); şimdi doğrusal (onlarca milisaniye)
            yol, ikili = self._yaz(td, "hiz", KIYAS_METIN_HIZ_KODU)
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            t0 = time.monotonic()
            self.assertEqual(_calistir(ikili), (0, "200005\n30770 15385 15385 13"))
            self.assertLess(time.monotonic() - t0, 10)

    @unittest.skipUnless(sys.platform.startswith("linux") and _MPDEC_VAR and _gc_var(),
                         "libgc-dev, libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_cop_toplayici_gecici_bellegi_geri_kazanir(self):
        """Bulgu 1 ve 3 (karar 2026-12-12: libgc varsa kullan): program toplam 600 MB'tan çok geçici bellek ayırır.
        Adres alanı 256 MB ile sınırlıyken çöp toplayıcılı ikili yorumlayıcıyla aynı çıktıyı verir; arenalı ikili
        (PETEK_GC=0) belleği tüketip durur. Çöp toplayıcılı çalışma anı -Werror ile de temiz derlenir."""
        import resource
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        def sinirla():
            resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))

        with tempfile.TemporaryDirectory(prefix="petek_kiyas_bellek_") as td:
            yol, ikili = self._yaz(td, "bellek", KIYAS_BELLEK_KODU)
            r = _yorumla(yol)
            self.assertEqual(r, (0, "300168894 30 930594"))
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, preexec_fn=sinirla)
            self.assertEqual((c.returncode, _temizle(c.stdout), c.stderr), (0, r[1], ""))
            arena = os.path.join(td, "bellek_arena")
            d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", arena], capture_output=True, text=True,
                               timeout=180, stdin=subprocess.DEVNULL, env=dict(os.environ, PETEK_GC="0"))
            self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
            c = subprocess.run([arena], capture_output=True, text=True, timeout=60, preexec_fn=sinirla)
            self.assertNotEqual(c.returncode, 0)
            self.assertIn("Bellek yetersiz", c.stderr)
            for hizli in (False, True):
                with self.subTest(werror_hizli_gercek=hizli):
                    c_kod, mpdec = c_uret_egitim_ayrintili(KIYAS_BELLEK_KODU + "yazdır(toplam / 7)\n",
                                                           dosya_adi="bellek.bal", hizli_gercek=hizli)
                    cf, bf = os.path.join(td, f"gc_{int(hizli)}.c"), os.path.join(td, f"gc_{int(hizli)}")
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [C_DERLEYICI, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                           "-Wno-unused-parameter", "-DP_GC", cf, "-o", bf, "-lm", "-lgc"] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    self.assertEqual((run.returncode, run.stderr), (0, ""))
                    self.assertTrue(_temizle(run.stdout).startswith(r[1] + "\n42881270.5714"), run.stdout)

    def _gc_zorla_derle(self, td, yol, ikili):
        """Her büyük ayırmadan önce çöp toplayan ve boşalan belleği dolduran ikili. Üretilen kod değişmesin diye zorlama,
        PATH'teki 'cc'nin bağlayıcı seçeneğiyle eklenir."""
        zorla_c, zorla_o, cc = (os.path.join(td, a) for a in ("zorla.c", "zorla.o", "cc"))
        with open(zorla_c, "w", encoding="utf-8") as fh:
            fh.write(GC_ZORLA_C)
        gercek = shutil.which(C_DERLEYICI)
        subprocess.run([gercek, "-O2", "-c", zorla_c, "-o", zorla_o], check=True, timeout=60)
        with open(cc, "w", encoding="utf-8") as fh:
            fh.write(f'#!/bin/sh\nexec "{gercek}" "{zorla_o}" "$@" -Wl,--wrap=GC_malloc,--wrap=GC_malloc_atomic\n')
        os.chmod(cc, 0o755)
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili], capture_output=True, text=True,
                           timeout=180, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, PATH=td + os.pathsep + os.environ.get("PATH", "")))
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        with open(ikili, "rb") as fh:
            self.assertIn(b"GC_gcollect", fh.read(), "zorlanmış toplama ikiliye bağlanmadı")

    @unittest.skipUnless(sys.platform.startswith("linux") and _gc_var(), "libgc-dev ya da C derleyicisi bulunamadı")
    def test_cop_toplayici_arinin_hata_iletisini_geri_almaz(self):
        """Çöp toplayıcı iş parçacığına özel belleği taramaz: yakalanan hatanın iletisi yalnız orada dururken toplama olursa
        metin sessizce bozuluyordu. Arı kullanan programda ileti arının kaydında durur."""
        with tempfile.TemporaryDirectory(prefix="petek_gc_ari_") as td:
            yol, ikili = self._yaz(td, "arı", GC_ARI_KODU)
            self._gc_zorla_derle(td, yol, ikili)
            self.assertEqual(_calistir(ikili), (0, "[0, 0, 0] 0"))

    @unittest.skipUnless(sys.platform.startswith("linux") and _gc_var(), "libgc-dev ya da C derleyicisi bulunamadı")
    def test_cop_toplayici_okunan_listeyi_geri_almaz(self):
        """Gerçek bir ses kodlayıcıda bulundu (2026-12-29): `hedef.ekle(kaynak[i])` döngüsünde gcc, kaynak listenin yalnız
        kaydırılmış adresini tutuyordu; hedef büyürken çöp toplayıcı çalışırsa kaynağın belleği geri alınıyor, listeye
        sessizce yanlış öğeler giriyordu (yaklaşık 700 çalıştırmada bir)."""
        with tempfile.TemporaryDirectory(prefix="petek_gc_adres_") as td:
            yol, ikili = self._yaz(td, "kopya", GC_ADRES_KODU)
            self._gc_zorla_derle(td, yol, ikili)
            self.assertEqual(_calistir(ikili), (0, "0 28000 2100"))

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_kesir_ile_tam_degerli_gercek(self):
        """Rastgele sonda (KESIR=1, tohum 76/78; karar 2026-12-12): yorumlayıcıda tam sayı olan gerçek ('/' sonucu,
        ortalama, gerçek türlü sözlükte duran tam değer) kesirle işlemde orada kesir verir; derlenmiş program eskiden
        sessizce gerçek veriyordu, artık açık hatayla durur (dene yakalamaz). Ondalık kipte ret yalnız yorumlayıcı kesir
        verdiğinde; '//' yorumlayıcı gibi kesin. --hızlı-gerçek tam değerli her double'da temkinli reddeder."""
        ileti = "Tam sayı ile kesir işleminin sonucu yorumlayıcıda kesirdir; derlenmiş programda gerçek sayı olurdu."
        ret_vakalari = (
            ("yazdır((6 / 3) + kesir(1, 3))\n", "7/3"),
            ('s = {"x": 2, "z": 0}\ns["z"] = 1.5\nyazdır(kesir(5, 2) + s["x"])\n', "9/2"),
            ("o = ortalama([1, 3])\nyazdır(kesir(1, 2) * o)\n", "1"),
            ("yazdır(kesir(1, 2) ** (6 / 3))\n", "1/4"),
            ("yazdır((6 / 3) ** kesir(4, 2))\n", "4"),
            ("n = uzunluk([])\nyazdır(yuvarla(25.5, n) + kesir(1, 3))\n", "79/3"),
            ('dene\n    yazdır((6 / 3) + kesir(1, 3))\nyakala e\n    yazdır("yakalandı")\n', "7/3"),
        )
        ayni = ("yazdır(2.5 + kesir(1, 3), 2.0 + kesir(1, 3), (1.5 + 0.5) * kesir(1, 3), kesir(1, 3) - (1 / 3))\n"
                "yazdır((6 / 3) ** kesir(1, 2), (6 / 3) < kesir(7, 3), (6 / 3) == kesir(4, 2))\n"
                "yazdır((-6 / 3) // kesir(1, 3), kesir(7, 2) // (6 / 3), kesir(-1, 3) // (6 / 3))\n"
                "kl = [kesir(1, 2)]\nekle(kl, 3)\nyazdır((6 / 3) + kl[1], (6 / 3) / kl[1], kesir(9, 2) // kl[1])\n"
                # İpucundaki iki yazım: türü açıkça seçmek
                "x = kesir(6 / 3) + kesir(1, 3)\ny = (6 / 3) + sayı(kesir(1, 3))\nyazdır(x, tür(x), y, tür(y))\n")
        with tempfile.TemporaryDirectory(prefix="petek_kesir_tam_") as td:
            for i, (kod, yorumlayici_ciktisi) in enumerate(ret_vakalari):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"r{i}", kod)
                    self.assertEqual(_yorumla(yol), (0, yorumlayici_ciktisi))
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertEqual(d_rc, 0, d_cikti)
                    rc, cikti = _calistir(ikili)
                    self.assertNotEqual(rc, 0)
                    self.assertIn(ileti, cikti)
                    self.assertIn("kesir için sayıyı çevir (kesir(x)), ondalık için kesri çevir (sayı(k))", cikti)
                    self.assertNotIn("yakalandı", cikti)
            yol, ikili = self._yaz(td, "ayni", ayni)
            y_rc, y_cikti = _yorumla(yol)
            self.assertEqual(y_rc, 0, y_cikti)
            self.assertEqual(y_cikti.splitlines()[2], "-6 1 -1")  # (-6 / 3) // kesir(1, 3): kesin; 28 basamakla -7 olurdu
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), (0, y_cikti))
            # --hızlı-gerçek: double'da 2.0 ile '/' sonucu 2 ayırt edilemez, tam değerli double kesirle reddedilir
            for ad, kod, beklenen in (("d_ret", "yazdır(2.0 + kesir(1, 3))\n", None),
                                      ("d_tamam", "yazdır(2.5 + kesir(1, 3))\n", "2.83333333333333")):
                with self.subTest(hizli_gercek=kod):
                    yol, ikili = self._yaz(td, ad, kod)
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, "--hızlı-gerçek"],
                                       capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    rc, cikti = _calistir(ikili)
                    if beklenen is None:
                        self.assertNotEqual(rc, 0)
                        self.assertIn("--hızlı-gerçek ile derlenmiş program bunu ayırt edemez", cikti)
                    else:
                        self.assertEqual((rc, cikti), (0, beklenen))

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yeni_turkce_ekler_derleme(self):
        from petek.tests.test_petek import TestYeniTurkceEkler
        kod = TestYeniTurkceEkler.ORNEK_KOD
        with tempfile.TemporaryDirectory(prefix="petek_yeni_ek_") as td:
            yol, ikili = self._yaz(td, "ekler", kod)
            r = _yorumla(yol)
            self.assertEqual(r, (0, TestYeniTurkceEkler.BEKLENEN))
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "ekler", kod, r[1])
            # Tanınmayan ek hatası ve yeni ipucu
            h_yol, h_ikili = self._yaz(td, "ek_hata", 'yazdır(ek(5, "xyz"))\n')
            d_rc, d_cikti = _derle(h_yol, h_ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            rc, cikti = _calistir(h_ikili)
            self.assertNotEqual(rc, 0)
            self.assertIn("Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz", cikti)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_ortaklik_cagrisi_derleme(self):
        from petek.tests.test_petek import TestOrtaklikCagrisi
        ek_kod = (
            TestOrtaklikCagrisi.ORNEK_KOD
            + 'işlev ayni_boy(a, b):\n'
            + '    döndür uzunluk_daş(a, b)\n'
            + 'yazdır(ayni_boy("ab", "cd"), ayni_boy([1, 2], [3, 4]))\n'
            + 'işlev kapanis_test(k):\n'
            + '    f = x => x % k\n'
            + '    döndür (a, b) => f_daş(a, b)\n'
            + 'g = kapanis_test(4)\n'
            + 'yazdır(g(5, 9), g(5, 6))\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_ortaklik_") as td:
            yol, ikili = self._yaz(td, "ortaklik", ek_kod)
            r = _yorumla(yol)
            self.assertEqual(r[0], 0, r[1])
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "ortaklik", ek_kod, r[1])
            for i, h_kod in enumerate((
                'uzunluk_daş("tek")\n',
                '"tek".uzunluk_daş()\n',
                'kalıp K:\n    x = 1\nk = K(1)\nk.x_daş()\n',
                'kalıp K:\n    x = 1\nk = K(1)\nk.x_daş(k, ekstra: 1)\n',
            )):
                with self.subTest(h_kod=h_kod):
                    hy, hi = self._yaz(td, f"oh_{i}", h_kod)
                    yr = _yorumla(hy)
                    d_rc, d_cikti = _derle(hy, hi)
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(_calistir(hi), yr)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_olmazsa_egitim_derleme(self):
        from petek.tests.test_petek import TestEgitimOlmazsa
        kod = TestEgitimOlmazsa.ORNEK_KOD
        with tempfile.TemporaryDirectory(prefix="petek_olmazsa_") as td:
            yol, ikili = self._yaz(td, "olmazsa", kod)
            r = _yorumla(yol)
            self.assertEqual(r, (0, TestEgitimOlmazsa.BEKLENEN))
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "olmazsa", kod, r[1])
            # Üst düzey 'olmazsa döndür' yorumlayıcıyla aynı çalışma hatasını verir
            for i, ukod in enumerate(('x = sayı("abc") olmazsa döndür\n', 'x = 1 olmazsa döndür\n')):
                uy, ui = self._yaz(td, f"ou_{i}", ukod)
                yr = _yorumla(uy)
                d_rc, d_cikti = _derle(uy, ui)
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(_calistir(ui), yr)
            # Bilinen fark tuzakları (Taşma Hatası / derlenmiş program) olmazsa ile yakalanmaz
            for i, tkod in enumerate((
                'x = 2\nyazdır((x ** 70) olmazsa 0)\n',
                'yazdır(((6 / 3) + kesir(1, 3)) olmazsa 0.0)\n',
            )):
                ty, ti = self._yaz(td, f"ot_{i}", tkod)
                d_rc, d_cikti = _derle(ty, ti)
                self.assertEqual(d_rc, 0, d_cikti)
                rc, cikti = _calistir(ti)
                self.assertNotEqual(rc, 0, cikti)
            # Farklı tür kolları çalışma anı değerine yükselip derlenir; değere çevrilemeyen türdeki kol reddedilir
            for i, (kol, beklenen) in enumerate((('"hata"', "hata"), ("{1: 2}", "{1: 2}"))):
                ky, ki = self._yaz(td, f"ok_karma{i}", f"yazdır((10 // 0) olmazsa {kol})\n")
                d_rc, d_cikti = _derle(ky, ki)
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(_calistir(ki), (0, beklenen))
            ry, ri = self._yaz(td, "ok_ret", f"yazdır((10 // 0) olmazsa {DERIN_LISTE})\n")
            r_rc, r_cikti = _derle(ry, ri)
            self.assertNotEqual(r_rc, 0)
            self.assertIn("henüz derlenemiyor", r_cikti)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_cagri_sonu_ekleri_derleme(self):
        from petek.tests.test_petek import TestCagriSonuEkleri
        kod = TestCagriSonuEkleri.ORNEK_KOD
        with tempfile.TemporaryDirectory(prefix="petek_cagri_sonu_") as td:
            yol, ikili = self._yaz(td, "cagri_sonu", kod)
            r = _yorumla(yol)
            self.assertEqual(r, (0, TestCagriSonuEkleri.BEKLENEN))
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "cagri_sonu", kod, r[1])
            # Argümansız f()ıp çalışma zamanı tuzağı yorumlayıcıyla birebir
            hy, hi = self._yaz(td, "ip_hata", "işlev f():\n    döndür 1\nf()ıp\n")
            yr = _yorumla(hy)
            d_rc, d_cikti = _derle(hy, hi)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(hi), yr)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_kalip_yapisal_esitlik_derleme(self):
        from petek.tests.test_petek import TestKalipYapisalEsitlik
        # Standart örnek + döngüsel liste[Dugum] içeren graf kalıbı eşitliği (karşılıklı özyinelemeli eşitlik)
        ek_graf = (
            'kalıp Graf:\n    ad = ""\n    komsular = []\n'
            'g1 = Graf("a", [Graf("b", [])])\n'
            'g2 = Graf("a", [Graf("b", [])])\n'
            'g3 = Graf("a", [Graf("c", [])])\n'
            'yazdır(g1 == g2, g1 == g3, [g1] == [g2])\n'
        )
        kod = TestKalipYapisalEsitlik.ORNEK_KOD + ek_graf
        with tempfile.TemporaryDirectory(prefix="petek_kalip_esit_") as td:
            yol, ikili = self._yaz(td, "kalip_esit", kod)
            r = _yorumla(yol)
            self.assertEqual(r, (0, TestKalipYapisalEsitlik.BEKLENEN + "\ndoğru yanlış doğru"))
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "kalip_esit", kod, r[1])
            # Değiştirilebilir kalıp sözlük anahtarı ya da küme elemanı olarak derlemede reddedilir
            for i, rkod in enumerate((
                'kalıp N:\n    x = 1\ns = {N(1): 10}\n',
                'kalıp N:\n    x = 1\nk = {N(1)}\n',
            )):
                ry, ri = self._yaz(td, f"kalip_anahtar_{i}", rkod)
                d_rc, d_cikti = _derle(ry, ri)
                self.assertNotEqual(d_rc, 0, d_cikti)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_al_uclu_sozluk_kurucu_bilimsel_derleme(self):
        from petek.tests.test_petek import TestAlUcluSozlukKurucuBilimsel
        ek_kod = (
            'işlev yan_etki(x):\n    yazdır("yan", x)\n    döndür x\n'
            's_yan = {"a": 10}\n'
            'yazdır(al(s_yan, "a", yan_etki(99)))\n'
            'belki_s = doğru ise {"x": 7} yoksa boş\n'
            'yazdır(al(belki_s, "x", 0), al(belki_s, "y", 5))\n'
            'kapanis_soz = {k: x => x + k her k için 1 .. 3 arası}\n'
            'yazdır(kapanis_soz[1](10), kapanis_soz[3](10))\n'
            'bos_sk = {k: k her k için [] içinde}\n'
            'yazdır(uzunluk(bos_sk), al(bos_sk, 1, 77))\n'
            'kume_sk = {k: k * 2 her k için {2, 4} içinde}\n'
            'yazdır(kume_sk)\n'
        )
        # Karışık değerli {"a": 1, "b": boş} -> BelkiTur(TamTur) tek türlü derlenebilir!
        kod = TestAlUcluSozlukKurucuBilimsel.ORNEK_KOD + ek_kod
        with tempfile.TemporaryDirectory(prefix="petek_yeni4_") as td:
            yol, ikili = self._yaz(td, "yeni4", kod)
            r = _yorumla(yol)
            self.assertEqual(r[0], 0, r[1])
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), r)
            self._asan_dogrula(td, "yeni4", kod, r[1])
            # Varsayılan ondalık derlemede 1e3 + kesir(1, 2) kesin ondalık olarak çalışır
            ky, ki = self._yaz(td, "bil_kesir", "yazdır(1e3 + kesir(1, 2))\n")
            kr = _yorumla(ky)
            self.assertEqual(kr, (0, "1000.5"))
            d_rc, d_cikti = _derle(ky, ki)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ki), kr)
            # Sıfır üslü bilimsel sabit (1e0 == Decimal('1')) de ondalıktır; tam sayı sanılıp kesirle 4/3 vermez
            sy, si = self._yaz(td, "sifir_us", "yazdır(kesir(1, 3) + 1e0, 2E0 * kesir(1, 3), 3e-0 + kesir(1, 2))\n")
            sr = _yorumla(sy)
            self.assertEqual(sr, (0, "1.33333333333333 0.666666666666667 3.5"))
            d_rc, d_cikti = _derle(sy, si)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(si), sr)
            # BelkiTur sözlük boş ise al() yorumlayıcıyla birebir çalışma hatası verir (yan etki sırası dahil)
            bkod = (
                'işlev yan():\n    yazdır("once")\n    döndür 5\n'
                'bs = yanlış ise {"a": 1} yoksa boş\n'
                'yazdır(al(bs, "a", yan()))\n'
            )
            by, bi = self._yaz(td, "al_bos", bkod)
            yr = _yorumla(by)
            d_rc, d_cikti = _derle(by, bi)
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(bi), yr)
            # Double aralığına sığmayan bilimsel sabit --hızlı-gerçek kipinde açıkça reddedilir
            dy, di = self._yaz(td, "dev_us", "yazdır(1e500)\n")
            dh = subprocess.run([sys.executable, ANA, "derle", "--hızlı-gerçek", dy, "-o", di],
                                capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            self.assertNotEqual(dh.returncode, 0)
            self.assertIn("double aralığına sığmıyor", _temizle(dh.stdout + dh.stderr))


class TestNitelikOnerisiDerleme(unittest.TestCase):
    """Kalıpta olmayan ad (okuma, çağrı, '_daş' adayı): derlenmiş program yorumlayıcıyla aynı iletiyi, 'Bunu mu
    demek istedin: ...?' önerisini ve örnekteki adları verir. Kurucuda koşullu eklenen alanı olan kalıpta öneri çalışma anında
    derleme anında sıralanmış adaylardan seçilir (eskiden okuma 'henüz derlenemiyor', çağrı 'tanımlanmamış' derdi)."""

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni(self):
        from concurrent.futures import ThreadPoolExecutor
        from petek.tests.test_cevirici import NITELIK_ONERI_VAKALARI
        with tempfile.TemporaryDirectory(prefix="petek_nitelik_oneri_") as td:
            def isle(vaka):
                ad, kod, oneri = vaka
                yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                d = _derle(yol, ikili)
                return ad, oneri, _yorumla(yol), d, (_calistir(ikili) if d[0] == 0 else None)
            with ThreadPoolExecutor(max_workers=8) as havuz:
                sonuclar = list(havuz.map(isle, NITELIK_ONERI_VAKALARI))
        for ad, oneri, (r_rc, r_cikti), (d_rc, d_cikti), c in sonuclar:
            with self.subTest(ad):
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(c[1], r_cikti)
                self.assertEqual(c[0] != 0, r_rc != 0)
                if oneri is not None:
                    self.assertIn(f"Bunu mu demek istedin: '{oneri}'?", c[1])

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_asan_ubsan_werror(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.tests.test_cevirici import NITELIK_ONERI_VAKALARI
        with tempfile.TemporaryDirectory(prefix="petek_nitelik_asan_") as td:
            for ad, kod, _oneri in NITELIK_ONERI_VAKALARI:
                with self.subTest(ad):
                    bal = os.path.join(td, ad + ".bal")
                    with open(bal, "w", encoding="utf-8") as fh:
                        fh.write(kod)
                    r_rc, r_cikti = _yorumla(bal)
                    c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
                    cf, bf = os.path.join(td, ad + ".c"), os.path.join(td, ad)
                    with open(cf, "w", encoding="utf-8") as fh:
                        fh.write(c_kod)
                    cmd = [
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unused-function", "-Wno-unused-parameter",
                        "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                    ] + (["-lmpdec"] if mpdec else [])
                    comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                    # Petek'in hata iletisi standart hatada; ASan/UBSan raporu olsaydı birleşik çıktı tutmazdı
                    self.assertEqual(_temizle(run.stdout + run.stderr), r_cikti)
                    self.assertNotIn("Sanitizer", run.stderr)
                    self.assertEqual(run.returncode != 0, r_rc != 0)


class TestYakalaYerelDerleme(unittest.TestCase):
    """'yakala h' hata değişkeni bloğa yereldir: derleyici onu bloğunda ayrı bir iç ada ($yN_h) çevirir. Derlenmiş
    program yorumlayıcıyla aynı çıktıyı verir (dış değişken korunur, sabit gölgelenir, işlevde küresele yazılmaz);
    dosya düzeyindeki döngüde kısa işlev hata değişkenine erişirse ya da blokta aynı adla bildirim varsa açık ret. Tanımsız ad
    önerisinde hata değişkeni yalnız kendi bloğunda aday (eskiden ana programda her yerde aday sayılıyordu)."""

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni_ya_da_acik_ret(self):
        from concurrent.futures import ThreadPoolExecutor
        from petek.tests.test_cevirici import YAKALA_YEREL_VAKALARI, YAKALA_ONERI_VAKALARI
        vakalar = [(ad, kod, ret) for ad, kod, _b, ret in YAKALA_YEREL_VAKALARI]
        vakalar += [(ad, kod, False) for ad, kod, _o in YAKALA_ONERI_VAKALARI]
        with tempfile.TemporaryDirectory(prefix="petek_yakala_yerel_") as td:
            def isle(vaka):
                ad, kod, ret = vaka
                yol, ikili = os.path.join(td, ad + ".bal"), os.path.join(td, ad + "_ikili")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                d = _derle(yol, ikili)
                return ad, ret, _yorumla(yol), d, (_calistir(ikili) if d[0] == 0 else None)
            with ThreadPoolExecutor(max_workers=8) as havuz:
                sonuclar = list(havuz.map(isle, vakalar))
        for ad, ret, (r_rc, r_cikti), (d_rc, d_cikti), c in sonuclar:
            with self.subTest(ad):
                if ret in (True, "derleme"):
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    continue
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(c[1], r_cikti)
                self.assertEqual(c[0] != 0, r_rc != 0)


def _vakalari_isle(td, vakalar, kipler=((), ("--hızlı-gerçek",))):
    """Her vakayı (ad, kod, beklenen) td'ye yazar; yorumlayıcıda ve her sayı kipinde derleyip çalıştırır (8 iş paralel).
    Döndürür: [(ad, beklenen, (yorum_kodu, yorum_çıktısı), [(kip, (derle_kodu, derle_çıktısı), çalıştırma | None)])]."""
    from concurrent.futures import ThreadPoolExecutor

    def isle(vaka):
        ad, kod, beklenen = vaka
        yol = os.path.join(td, ad + ".bal")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(kod)
        sonuc = []
        for kip in kipler:
            ikili = os.path.join(td, ad + ("_hg" if kip else "_mp"))
            d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                               text=True, timeout=180, stdin=subprocess.DEVNULL)
            d = (d.returncode, _temizle(d.stdout + d.stderr))
            sonuc.append((" ".join(("derle",) + kip), d, _calistir(ikili) if d[0] == 0 else None))
        return ad, beklenen, _yorumla(yol), sonuc

    adlar = [v[0] for v in vakalar]
    assert len(set(adlar)) == len(adlar), "aynı adlı iki vaka aynı dosyaya yazılır"
    with ThreadPoolExecutor(max_workers=8) as havuz:
        return list(havuz.map(isle, vakalar))


class TestSuresinceDerleme(unittest.TestCase):
    """'kaynak süresince k' bloğu (2026-12-30): 'bırakılınca' olağan bitişte, hatada ve bloktan her çıkışta (döndür, kır, devam,
    çıkış) çağrılır (ortak vakalar: SURESINCE_VAKALARI)."""

    KUTU = 'kalıp Kutu\n    ad = ""\n    işlev bırakılınca()\n        yaz("kapandı", bu.ad)\n'

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_ortak_vakalar(self):
        from petek.tests.test_cevirici import SURESINCE_VAKALARI
        islevde = ('işlev f(l)\n    işler = []\n    her a içinde ["p", "q"]\n        Kutu(a) süresince k\n            yaz(l.eşle(x => k.ad + x))\n'
                   '            işler.ekle(() => k.ad)\n            işler.ekle((y = k.ad) => y + "!")\n            k = Kutu(k.ad + "2")\n'
                   '            işler.ekle(() => k.ad)\n    döndür [i() her i için işler]\nyaz(f(["1", "2"]))\n')
        vakalar = [(v[0], v[1], None) for v in SURESINCE_VAKALARI] + [("islevde_dongudeki_blok", self.KUTU + islevde, None)]
        with tempfile.TemporaryDirectory(prefix="petek_suresince_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, vakalar):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        if ad == "donguden_kisa_islev_yakalar":  # dosya düzeyindeki döngü (test_acik_ret)
                            self.assertIn("döngüyü bir işlevin içine yazarsan derlenir.", d_cikti)
                            continue
                        if d_rc:  # yalnız yorumlayıcının da durduğu satır bildirilebilir
                            self.assertIn("Bu programda hata var", d_cikti)
                            self.assertNotEqual(y[0], 0)
                            continue
                        self.assertEqual((c[0] != 0, c[1]), (y[0] != 0, y[1]))

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_cikis_ve_kovan(self):
        with tempfile.TemporaryDirectory(prefix="petek_suresince_kovan_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as f:
                f.write(self.KUTU + 'Kutu("yükleme") süresince k\n    yük = k.ad\nişlev işle(x)\n    Kutu("kovan") süresince k\n        eğer x == 0 ise çıkış(3)\n'
                        "        döndür 6 / x\n")
            kod = ('kullan "m" olarak m\nm.Kutu("ana") süresince k\n    yaz(m.yük, k.ad, m.işle(2))\n    dene\n        yaz(m.işle("a"))\n    yakala h\n        yaz(h)\n'
                   '    yaz(m.işle(0))\nyaz("gelmez")\n')
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("ana", kod, None)])
            self.assertEqual(y, (3, "kapandı yükleme\nkapandı kovan\nyükleme ana 3\nkapandı kovan\n"
                                 "'/' işlemi yalnızca sayılar arasında yapılabilir ('sayı' ve 'metin' verildi).\nkapandı kovan\nkapandı ana"))
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    def test_acik_ret(self):
        """Blok değişkenini iç işlev, dosya düzeyindeki döngüde kısa işlev kullanıyor: sessiz fark yerine açık ret."""
        ileti = "'süresince k' bloğunda tanımlanan bir iç işlev ya da kısa işlev blok değişkenini kullanıyor"
        with tempfile.TemporaryDirectory(prefix="petek_suresince_ret_") as td:
            for ad, kod, ipucu in (
                ("ic_islev", 'işlev f()\n    Kutu("a") süresince k\n        işlev iç()\n            döndür k.ad\n        döndür iç()\nyaz(f())\n',
                 "yorumlayıcıda çalıştırabilirsin: petek program.bal"),
                ("dongude", 'işler = []\nher a içinde ["p", "q"]\n    Kutu(a) süresince k\n        işler.ekle(() => k.ad)\nyaz(işler[0]())\n',
                 "döngüyü bir işlevin içine yazarsan derlenir."),
            ):
                with self.subTest(ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(self.KUTU + kod)
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn(ileti, d_cikti)
                    self.assertIn(ipucu, d_cikti)


# (ad, kod, beklenen): "ayni" derlenir ve iki sayı kipinde yorumlayıcıyla aynı çıktıyı verir; "ret" eskisi gibi
# 'henüz derlenemiyor' ile reddedilir (ad ayrılamaz: döngü dışında geçiyor, iç içe, küresel, kapanış ...).
DONGU_AYIRMA_VAKALARI = [
    ("islevde_farkli_turler",
     'işlev f()\n    her x içinde ["a", "b"]\n        yazdır(x)\n    her x içinde [1, 2]\n        yazdır(x + 1)\nf()\n',
     "ayni"),
    ("ana_programda_farkli_turler",
     'her x içinde ["a", "b"]\n    yazdır(x + "!")\nher x içinde [[1], [2, 3]]\n    yazdır(uzunluk(x))\n'
     'her x içinde [0.5]\n    yazdır(x * 2)\n', "ayni"),
    ("metotta",
     'kalıp Sepet\n    değişken adlar = ["elma", "armut"]\n    değişken fiyatlar = [3, 5]\n'
     '    işlev göster(bu)\n        her x içinde bu.adlar\n            yazdır("ürün: {x}")\n'
     '        toplam = 0\n        her x içinde bu.fiyatlar\n            toplam += x\n        yazdır(toplam)\n'
     'Sepet().göster()\n', "ayni"),
    ("cift_degiskenli_ve_sayma",
     'işlev f()\n    her i, x içinde ["a", "b"]\n        yazdır(i, x)\n    her i, x içinde [1.5, 2.5]\n'
     '        yazdır(i, x * 2)\n    her k, x içinde {"bir": 1, "iki": 2}\n        yazdır(k, x + 1)\n'
     '    için x = 10 .. 1 adım -4\n        yazdır(x)\nf()\n', "ayni"),
    ("kir_devam_atama_kume_kurucu_olmazsa",
     'işlev f()\n    her x içinde [1, 2, 3, 4]\n        eğer x == 2\n            devam\n        eğer x == 4\n'
     '            kır\n        x = x * 10\n        yazdır(x)\n    her x içinde ["a", "7"]\n'
     '        yazdır([x + y her y için ["1", "2"]], [x her x için [7, 8]])\n'
     '        yazdır(metin(sayı(x)) olmazsa x => "yedek {uzunluk(x)}", x)\nf()\n', "ayni"),
    ("ust_duzey_eger_dene_icinde",
     'eğer doğru\n    her x içinde ["a"]\n        yazdır(x)\ndene\n    her x içinde [1, 2]\n        yazdır(x * 3)\n'
     'yakala h\n    yazdır(h)\nher x içinde [0.5]\n    yazdır(x)\n', "ayni"),
    ("oneri_islevde",
     'işlev f()\n    her x içinde ["a"]\n        yazdır(x)\n    her x içinde [3]\n        yazdır(x)\n'
     '    her yıl içinde [1]\n        yazdır(yıl)\n    her yıl içinde [2]\n        yazdır(yılx)\nf()\n', "ayni"),
    ("oneri_ana_programda",
     'her ad içinde ["a"]\n    yazdır(ad)\nher ad içinde [1]\n    yazdır(ad)\nyazdır(adx)\n', "ayni"),
    # Ad ayrılmaz: aynı türde eski davranış (çıktı yorumlayıcıyla aynı), farklı türde açık ret
    ("donguden_sonra_kullanim_ayni_tur",
     'işlev f()\n    her x içinde [1, 2]\n        yazdır(x)\n    yazdır(x)\n    her x içinde [3]\n        yazdır(x)\n'
     '    yazdır(x)\nf()\n', "ayni"),
    ("ic_ice_ayni_ad_ayni_tur",
     'işlev f()\n    her x içinde [10, 20]\n        her x içinde [1, 2]\n            yazdır(x)\n        yazdır(x)\nf()\n',
     "ayni"),
    ("kapanis_ayni_tur",
     'işlev f()\n    l = []\n    her x içinde [1, 2]\n        l.ekle(() => x)\n    her x içinde [7]\n        yazdır(x)\n'
     '    yazdır(l[0]())\nf()\n', "ayni"),
    ("kuresel_ayni_tur",
     'x = 0\nişlev f()\n    her x içinde [1, 2]\n        yazdır(x)\n    her x içinde [3]\n        yazdır(x)\nf()\n'
     'yazdır(x)\n', "ayni"),
    ("islev_ust_duzey_degiskeni_okur_ayni_tur",
     'her x içinde [1, 2]\n    yazdır(x)\nher x içinde [5]\n    yazdır(x)\nişlev g()\n    yazdır(x)\ng()\n', "ayni"),
    ("donguden_sonra_kullanim", 'işlev f()\n    her x içinde ["a"]\n        yazdır(x)\n    her x içinde [1]\n'
     '        yazdır(x)\n    yazdır(x)\nf()\n', "ayni"),
    ("ic_ice_ayni_ad", 'işlev f()\n    her x içinde ["a", "b"]\n        her x içinde [1, 2]\n            yazdır(x)\n'
     '        yazdır(x)\nf()\n', "ayni"),
    ("kuresel", 'x = 0\nişlev f()\n    her x içinde ["a"]\n        yazdır(x)\n    her x içinde [1]\n        yazdır(x)\n'
     'f()\n', "ayni"),
    ("kapanis", 'işlev f()\n    l = []\n    her x içinde [1, 2]\n        l.ekle(() => x)\n    her x içinde ["a"]\n'
     '        yazdır(x)\n    yazdır(l[0]())\nf()\n', "ayni"),
    ("islev_ust_duzey_degiskeni_okur", 'her x içinde ["a"]\n    yazdır(x)\nher x içinde [1]\n    yazdır(x)\n'
     'işlev g()\n    yazdır(x)\ng()\n', "ayni"),
    ("kaynakta_onceki_deger", 'işlev f()\n    her x içinde [[1, 2], [3]]\n        yazdır(x)\n    her x içinde x\n'
     '        yazdır(x)\nf()\n', "ayni"),
    ("yerlesik_ad", 'işlev f()\n    her uzunluk içinde ["a"]\n        yazdır(uzunluk)\n    her uzunluk içinde [1]\n'
     '        yazdır(uzunluk)\nf()\n', "ayni"),
    # Küme artık tam ile birleşip çalışma anı değeri olur; metin dışı anahtarlı sözlükle birleşemez
    ("donguden_sonra_kullanim_kume", 'işlev f()\n    her x içinde [küme([1])]\n        yazdır(x)\n    her x içinde [1]\n'
     '        yazdır(x)\n    yazdır(x)\nf()\n', "ayni"),
    ("donguden_sonra_kullanim_sozluk_anahtar", 'işlev f()\n    her x içinde [{1: 2}]\n        yazdır(x)\n    her x içinde [1]\n'
     '        yazdır(x)\n    yazdır(x)\nf()\n', "ayni"),
    ("donguden_sonra_kullanim_derin_liste", f'işlev f()\n    her x içinde [{DERIN_LISTE}]\n        yazdır(x)\n    her x içinde [1]\n'
     '        yazdır(x)\n    yazdır(x)\nf()\n', "ret"),
]


class TestDonguDegiskeniAyirmaDerleme(unittest.TestCase):
    """Aynı adı farklı türlerle bağlayan döngüler: ad yalnız döngü gövdelerinde kullanılıyorsa derleyici her döngünün
    değişkenini ayrı bir iç ada ($dN_x) çevirir ve program derlenir; derlenmiş program iki sayı kipinde yorumlayıcıyla
    aynı çıktıyı verir (tanımsız ad önerisi dahil). Ad ayrılamıyorsa (döngüden sonra okunuyor, iç içe, küresel,
    kapanış, yerleşik ...) tek değişken kalır: farklı türlerde çalışma anı değeri olur, birleşemeyen türlerde açık ret."""

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yorumlayici_ile_ayni_ya_da_acik_ret(self):
        with tempfile.TemporaryDirectory(prefix="petek_dongu_ayir_") as td:
            sonuclar = _vakalari_isle(td, DONGU_AYIRMA_VAKALARI)
        for ad, beklenen, (r_rc, r_cikti), kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    if beklenen == "ret":
                        self.assertNotEqual(d_rc, 0)
                        self.assertIn("henüz derlenemiyor", d_cikti)
                        continue
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c[1], r_cikti)
                    self.assertEqual(c[0], r_rc)
        oneriler = {ad: r[1] for ad, _b, r, _k in sonuclar}
        self.assertIn("Bunu mu demek istedin: 'yıl'?", oneriler["oneri_islevde"])
        self.assertIn("Bunu mu demek istedin: 'ad'?", oneriler["oneri_ana_programda"])

    def test_yalniz_ayrilabilen_adlar_ayrilir(self):
        """Ayrılabilen ad her döngüde ayrı iç ada çevrilir; ayrılamayanlara (aynı türde olsa da) dokunulmaz."""
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici
        from petek.tur_cikarimi import TurCikarici
        vakalar = dict((ad, kod) for ad, kod, _b in DONGU_AYIRMA_VAKALARI)
        beklenen = {
            "islevde_farkli_turler": {"$d1_x", "$d2_x"},
            "ana_programda_farkli_turler": {"$d1_x", "$d2_x", "$d3_x"},
            "oneri_islevde": {"$d1_x", "$d2_x", "$d3_yıl", "$d4_yıl"},
            "donguden_sonra_kullanim_ayni_tur": set(),
            "ic_ice_ayni_ad_ayni_tur": set(),
            "kapanis_ayni_tur": set(),
            "kuresel_ayni_tur": set(),
            "islev_ust_duzey_degiskeni_okur_ayni_tur": set(),
        }
        for ad, adlar in beklenen.items():
            with self.subTest(ad):
                kod = vakalar[ad]
                ast = SozdizimCozumleyici(SozcukCozumleyici(kod).belirtecleri_al(), kaynak_kod=kod).ayristir()
                tc = TurCikarici(ast, kaynak_kod=kod).cikar()
                self.assertEqual(tc.dongu_ic_adlari, adlar)
                self.assertTrue(all(tc.degisken_gorunen_adlari[a] == a.split("_", 1)[1] for a in adlar))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_moduller(self):
        """Modül işlevinin yerel döngü değişkeni ana programın küreselinden bağımsızdır (ayrı ortam); ana programın
        işlevi ve üst düzey döngüleri de ayrılır. Modülün kendi küreseli olan ad ayrılmaz."""
        modul = ('sayac = 0\nişlev say(l)\n    her x içinde l\n        yazdır(x)\n    her x içinde ["z"]\n'
                 '        yazdır(x + "!")\nher k içinde [1, 2]\n    sayac += k\n')
        ana = ('kullan "araclar" olarak a\na.say([1, 2])\nyazdır(a.sayac)\nişlev g()\n    her x içinde ["p"]\n'
               '        yazdır(x)\n    her x içinde [5]\n        yazdır(x * 2)\ng()\nher kat içinde ["q"]\n'
               '    yazdır(kat)\nher kat içinde [6]\n    yazdır(kat * 3)\nyazdır(katx)\n')
        kuresel = ('x = 0\nişlev say()\n    her x içinde [1]\n        yazdır(x)\n    her x içinde ["z"]\n'
                   '        yazdır(x)\n')
        with tempfile.TemporaryDirectory(prefix="petek_dongu_ayir_modul_") as td:
            with open(os.path.join(td, "araclar.bal"), "w", encoding="utf-8") as f:
                f.write(modul)
            with open(os.path.join(td, "kuresel.bal"), "w", encoding="utf-8") as f:
                f.write(kuresel)
            sonuclar = _vakalari_isle(td, [
                ("ana", ana, "ayni"),
                ("ana_kuresel", 'kullan "kuresel" olarak k\nk.say()\n', "ayni"),
            ])
        for ad, _beklenen, (r_rc, r_cikti), kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual((c[0], c[1]), (r_rc, r_cikti))
                    self.assertIn("Bunu mu demek istedin: 'kat'?" if ad == "ana" else "1\nz", r_cikti)


# Boş olabilen kalıp alıcısında aynı adlı işlev/yerleşikle çakışan metot çağrısı (o.m(...)): yorumlayıcı alıcı boş
# değilse metodu, boşsa m(o, ...) UFCS'i çağırır. "ayni": derlenir ve iki sayı kipinde yorumlayıcıyla aynı çıktı/çıkış
# kodu; "ret:<parça>": iletisinde <parça> geçen açık ret ('henüz derlenemiyor').
BELKI_UFCS_VAKALARI = [
    ('bos_mu_yerlesik',
     'kalıp Düğüm:\n    tür_adı = "boş"\n    işlev boş_mu()\n        döndür bu.tür_adı == "boş"\n\nişlev bul(n)\n'
     '    eğer n > 0 ise\n        değişken d = Düğüm()\n        d.tür_adı = "metin"\n        döndür d\n'
     '    eğer n == 0 ise\n        döndür Düğüm()\n    döndür boş\n\nişlev dolu_mu(d)\n    eğer d.boş_mu() ise\n'
     '        döndür yanlış\n    döndür doğru\n\nyazdır(dolu_mu(bul(1)))\nyazdır(dolu_mu(bul(0)))\n'
     'yazdır(dolu_mu(bul(-1)))\n',
     'ayni'),
    ('metin_yerlesik',
     'kalıp Kişi:\n    ad = ""\n    işlev metin()\n        döndür "Kişi(" + bu.ad + ")"\nişlev bul(n)\n'
     '    eğer n > 0 ise\n        değişken k = Kişi()\n        k.ad = "Ali"\n        döndür k\n    döndür boş\n'
     'yazdır(bul(1).metin())\nyazdır(bul(0).metin())\n',
     'ayni'),
    ('kullanici_islevi_arguman_sirasi',
     'kalıp K:\n    a = 1\n    işlev topla(x, y)\n        döndür bu.a + x + y\nişlev topla(k, x, y)\n'
     '    yazdır("işlev topla, k boş mu: " + metin(k == boş))\n    döndür x * y\nişlev al(n)\n'
     '    yazdır("al " + metin(n))\n    eğer n > 0 ise\n        döndür K()\n    döndür boş\nişlev arg(v)\n'
     '    yazdır("arg " + metin(v))\n    döndür v\nyazdır(al(1).topla(arg(2), arg(3)))\n'
     'yazdır(al(0).topla(arg(4), arg(5)))\n',
     'ayni'),
    ('kalip_donduren_metot_belki',
     'kalıp D:\n    değer = 0\n    sonraki = boş\n    işlev ilk()\n        döndür bu\nişlev ilk(x)\n'
     '    döndür boş\nişlev al(n)\n    eğer n > 0 ise\n        değişken d = D()\n        d.değer = n\n'
     '        döndür d\n    döndür boş\ndeğişken a = al(3).ilk()\nyazdır(a == boş)\nyazdır(a.değer)\n'
     'değişken b = al(0).ilk()\nyazdır(b == boş)\n',
     'ayni'),
    ('ayni_islev_farkli_alicilar',
     'kalıp K:\n    a = 1\n    işlev boş_mu()\n        döndür bu.a == 0\nişlev denetle(x)\n    döndür x.boş_mu()\n'
     'işlev al(n)\n    eğer n > 0 ise\n        değişken k = K()\n        k.a = n - 1\n        döndür k\n'
     '    döndür boş\nyazdır(denetle(K()))\nyazdır(denetle(al(1)))\nyazdır(denetle(al(2)))\n'
     'yazdır(denetle(al(0)))\nyazdır(denetle([]))\nyazdır(denetle(boş))\n',
     'ayni'),
    ('zincir',
     'kalıp D:\n    v = 0\n    işlev kopya()\n        eğer bu.v > 1 ise\n            değişken y = D()\n'
     '            y.v = bu.v - 1\n            döndür y\n        döndür boş\n    işlev boş_mu()\n'
     '        döndür bu.v == 0\nişlev al(n)\n    eğer n >= 0 ise\n        değişken d = D()\n        d.v = n\n'
     '        döndür d\n    döndür boş\nyazdır(al(3).kopya().boş_mu())\nyazdır(al(1).kopya().boş_mu())\n'
     'yazdır(al(-1).kopya().boş_mu())\nyazdır(al(-1).kopya())\nyazdır(al(5).kopya().kopya().v)\n',
     'ayni'),
    ('deyim_kosul_kisa_islev_govdesi',
     'kalıp K:\n    a = 0\n    işlev boş_mu()\n        yazdır("metot boş_mu")\n        döndür bu.a == 0\n'
     '    işlev dolu_mu()\n        döndür değil bu.boş_mu()\nişlev al(n)\n    eğer n > 0 ise\n        döndür K()\n'
     '    döndür boş\nal(1).boş_mu()\nal(0).boş_mu()\neğer al(0).boş_mu() ise\n    yazdır("koşul: boş")\n'
     'değişken f = x => al(x).boş_mu()\nyazdır(f(1))\nyazdır(f(0))\nyazdır(K().dolu_mu())\n',
     'ayni'),
    ('acik_bu',
     'kalıp K:\n    a = 7\n    işlev metin(bu)\n        döndür "K:" + metin(bu.a)\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).metin())\nyazdır(al(0).metin())\n',
     'ayni'),
    ('baglama_hatasi_iki_dalda',
     'kalıp K:\n    a = 7\n    işlev boş_mu()\n        döndür yanlış\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\nyazdır(al(0).boş_mu())\nyazdır(al(1).boş_mu(5))\n',
     'ayni'),
    ('adli_arguman',
     'kalıp K:\n    a = 1\n    işlev ölçekle(kat = 2, ek = 0)\n        döndür bu.a * kat + ek\n'
     'işlev ölçekle(x, kat = 3, ek = 0)\n    döndür kat * 100 + ek\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\nyazdır(al(1).ölçekle(ek: 5))\nyazdır(al(0).ölçekle(ek: 5))\n'
     'yazdır(al(1).ölçekle(4))\nyazdır(al(0).ölçekle(4))\n',
     'ayni'),
    ('yerlesik_bos_dalinda_hata',
     'kalıp Yığın:\n    öğeler = []\n    işlev uzunluk()\n        döndür uzunluk(bu.öğeler)\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür Yığın()\n    döndür boş\nyazdır(al(1).uzunluk())\n'
     'yazdır(al(0).uzunluk())\n',
     'ayni'),
    # Eskiden açık retti: boş değişkende açık 'bu' parametreli metot, boş dalda uzunluk(boş) hatası
    ('bos_degiskende_acik_bu_yerlesik_hatasi',
     'kalıp K:\n    işlev uzunluk(bu):\n        döndür 1\ndeğişken k = K()\nk = boş\nyazdır(k.uzunluk())\n',
     'ayni'),
    ('alan_islevi',
     'işlev etiket()\n    döndür "alan işlevi"\nkalıp K:\n    metin = etiket\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\ndeğişken k = al(1)\nyazdır(k.metin())\nyazdır(al(0).metin())\n',
     'ayni'),
    ('ayni_adli_kuresel_degisken',
     'kalıp K:\n    a = 1\n    işlev selam()\n        döndür "selam"\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\ndeğişken selam = al(1).selam()\nyazdır(selam)\nselam = al(0).selam()\n'
     'yazdır(selam)\n',
     'ayni'),
    ('kullanici_islevi_bos_denetimi',
     'kalıp K:\n    ad = "k"\n    işlev tanıt()\n        döndür "ben " + bu.ad\nişlev tanıt(x)\n'
     '    eğer x == boş ise\n        döndür "yok"\n    döndür "işlev " + x.ad\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\nyazdır(al(1).tanıt())\nyazdır(al(0).tanıt())\nyazdır(tanıt(al(1)))\n',
     'ayni'),
    ('dongu_ve_esle',
     'kalıp K:\n    a = 1\n    işlev boş_mu()\n        döndür bu.a == 0\nişlev al(n)\n    eğer n > 0 ise\n'
     '        değişken k = K()\n        k.a = n - 1\n        döndür k\n    döndür boş\ndeğişken say = 0\n'
     'her d içinde [al(1), al(0), al(2)]\n    eğer d.boş_mu() ise\n        say += 1\nyazdır(say)\n'
     'yazdır([al(1), al(0), al(3)].eşle(x => x.boş_mu()))\n',
     'ayni'),
    ('yazdir_adli_metot',
     'kalıp K:\n    a = 1\n    işlev yazdır()\n        yazdır("K yazdırıldı: " + metin(bu.a))\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nal(1).yazdır()\nal(0).yazdır()\n'
     'değişken r = al(0).yazdır()\nyazdır(r)\n',
     'ayni'),
    ('yerel_degisken_golgesi',
     'kalıp K:\n    a = 1\n    işlev selam()\n        döndür "metot"\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\nişlev f(n)\n    değişken selam = 5\n    yazdır(selam)\n'
     '    döndür al(n).selam()\nyazdır(f(1))\nyazdır(f(0))\n',
     'ayni'),
    ('bagli_liste_bu_sonraki',
     'kalıp Düğüm:\n    değer = 0\n    sonraki = boş\n    işlev boş_mu()\n        döndür yanlış\n'
     '    işlev metin()\n        eğer bu.sonraki.boş_mu() ise\n            döndür metin(bu.değer)\n'
     '        döndür metin(bu.değer) + " -> " + bu.sonraki.metin()\ndeğişken a = Düğüm()\na.değer = 1\n'
     'değişken b = Düğüm()\nb.değer = 2\na.sonraki = b\nyazdır(a.metin())\nyazdır(b.metin())\n'
     'yazdır(a.sonraki.sonraki.metin())\n',
     'ayni'),
    ('dal_turleri_uyusmaz',
     'kalıp K:\n    a = 1\n    işlev ölç()\n        döndür "metin"\nişlev ölç(x)\n    döndür 5\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).ölç())\nyazdır(al(0).ölç() + 1)\n',
     'ayni'),
    ('dal_turleri_farkli',
     'kalıp K:\n    a = 1\n    işlev ölç()\n        döndür {1: "bir"}\nişlev ölç(x)\n    döndür 5\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).ölç())\nyazdır(al(0).ölç())\n',
     'ayni'),
    ('kuresel_degisken_ve_yerlesik',
     'kalıp K:\n    a = 1\n    işlev boş_mu()\n        döndür yanlış\nişlev al(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\ndeğişken boş_mu = al(0).boş_mu()\nyazdır(boş_mu)\n',
     'ret:aynı adlı değişkene ya da kalıba bağlı'),
    ('kisa_islev_argumani',
     'kalıp K:\n    a = 1\n    işlev uygula(f)\n        döndür f(bu.a)\nişlev uygula(x, f)\n    döndür f(0)\n'
     'işlev al(n)\n    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).uygula(v => v + 10))\n',
     'ret:kısa işlev argümanı'),
    ('kalip_adi',
     'kalıp Nokta:\n    x = 0\nkalıp K:\n    a = 1\n    işlev Nokta()\n        döndür 5\nişlev al(n)\n'
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).Nokta())\n',
     'ret:aynı adlı değişkene ya da kalıba bağlı'),
    ('yerel_kisa_islev',
     'kalıp K:\n    a = 1\n    işlev selam()\n        döndür "metot"\nişlev bul(n)\n    eğer n > 0 ise\n'
     '        döndür K()\n    döndür boş\nişlev f(n)\n    değişken selam = x => "yerel"\n'
     '    döndür bul(n).selam()\nyazdır(f(1))\nyazdır(f(0))\n',
     'ret:aynı adlı değişkene ya da kalıba bağlı'),
    ('bos_dali_hep_hata',
     'kalıp Yığın:\n    öğeler = []\n    işlev uzunluk()\n        döndür uzunluk(bu.öğeler)\n    işlev ekle(x)\n'
     '        bu.öğeler.ekle(x)\nişlev al(n)\n    eğer n > 0 ise\n        döndür Yığın()\n    döndür boş\n'
     'işlev arg(v)\n    yazdır("arg " + metin(v))\n    döndür v\ndeğişken y = al(1)\ny.ekle(arg(3))\n'
     'yazdır(y.uzunluk())\nyazdır(al(0).ekle(arg(9)))\n',
     'ayni'),
    ('islev_isteyen_yerlesik_bos_dalinda',
     'kalıp Yığın:\n    öğeler = []\n    işlev süz(x)\n        döndür x\nişlev al(n)\n    eğer n > 0 ise\n        döndür Yığın()\n'
     '    döndür boş\nyazdır(al(1).süz(3))\nyazdır(al(0).süz(4))\n',
     'ayni'),
    ('bos_dali_cizim',
     'kalıp Kalem:\n    uç = 1\n    işlev renk()\n        döndür "mavi"\nişlev al(n)\n    eğer n > 0 ise\n        döndür Kalem()\n'
     '    döndür boş\nyazdır(al(1).renk())\nyazdır(al(0).renk())\n',
     'ayni'),
    ('bos_dali_derlenemez',
     'kalıp Arı:\n    ad = 1\n    işlev petek_kuyruğu()\n        döndür "metot"\nişlev al(n)\n    eğer n > 0 ise\n        döndür Arı()\n'
     '    döndür boş\nyazdır(al(1).petek_kuyruğu())\nyazdır(al(0).petek_kuyruğu())\n',
     'ret:petek_kuyruğu(boş) çağrılır ve bu dal derlenemiyor'),
]

class TestBosOlabilenAlicidaUfcsDerleme(unittest.TestCase):
    """Boş olabilen kalıp alıcısında aynı adlı kullanıcı işlevi ya da yerleşikle çakışan metot çağrısı: derleyici alıcıyı
    bir kez hesaplar; boşsa UFCS dalını (yerleşiğin boşla her değerde verdiği hata yorumlayıcının iletisiyle çalışma anı
    tuzağıdır), değilse metodu çalıştırır. Sonuç aynı adlı değişkenin atanmışlığına bağlıysa (yerel/küresel değişken,
    işlev tutan değişken, kalıp) ya da boş dalı derlenemiyorsa açıkça reddedilir."""

    def _dogrula(self, sonuclar):
        for ad, beklenen, (r_rc, r_cikti), kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    if beklenen.startswith("ret:"):
                        self.assertNotEqual(d_rc, 0)
                        self.assertIn("henüz derlenemiyor", d_cikti)
                        self.assertIn(beklenen[4:], d_cikti)
                        continue
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual((c[0], c[1]), (r_rc, r_cikti))
        return {ad: r for ad, _b, r, _k in sonuclar}

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yorumlayici_ile_ayni_ya_da_acik_ret(self):
        with tempfile.TemporaryDirectory(prefix="petek_belki_ufcs_") as td:
            yorum = self._dogrula(_vakalari_isle(td, BELKI_UFCS_VAKALARI))
        # Boş dalı gerçekten çalışır: UFCS sonucu ve yerleşiğin hata iletisi konumuyla yorumlayıcıdaki gibi
        self.assertEqual(yorum["bos_mu_yerlesik"][1].split(), ["doğru", "yanlış", "yanlış"])
        self.assertIn("Satır 10, Sütun 21", yorum["yerlesik_bos_dalinda_hata"][1])
        self.assertIn("boş türünün uzunluğu bulunamaz.", yorum["yerlesik_bos_dalinda_hata"][1])

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_moduller(self):
        """Ad, yorumlayıcının ortamındaki gibi çözülür: 'kullan' ile çıplak gelen modül işlevi (eskiden boş dalı sessizce
        nitelik hatasına düşüyordu), modülün kendi kalıbı ve işleviyle çakışan çağrı, takma adlı modülde boş dalının
        yerleşiğe (say) düşmesi."""
        yapilar = ('kalıp Düğüm:\n    değer = 0\n    sonraki = boş\n    işlev boş_mu()\n        döndür yanlış\n'
                   '    işlev say()\n        döndür 1\nişlev say(d)\n    döndür 0\nişlev zincir(n)\n'
                   '    değişken baş = boş\n    için i = 1 .. n\n        değişken d = Düğüm()\n'
                   '        d.değer = i\n        d.sonraki = baş\n        baş = d\n    döndür baş\n'
                   'işlev uzunluk_hesapla(baş)\n    değişken t = 0\n    değişken g = baş\n'
                   '    iken değil g.boş_mu()\n        t += g.say()\n        g = g.sonraki\n    döndür t\n')
        araclar = 'işlev selam(x)\n    döndür "modül selamı"\n'
        with tempfile.TemporaryDirectory(prefix="petek_belki_ufcs_modul_") as td:
            for ad, kod in (("yapilar", yapilar), ("araclar", araclar)):
                with open(os.path.join(td, ad + ".bal"), "w", encoding="utf-8") as f:
                    f.write(kod)
            yorum = self._dogrula(_vakalari_isle(td, [
                ("ciplak_modul_islevi",
                 'kullan "araclar"\nkalıp K:\n    a = 1\n    işlev selam()\n        döndür "metot selamı"\n'
                      'işlev bul(n)\n    eğer n > 0 ise\n        döndür K()\n    döndür boş\n'
                      'yazdır(bul(1).selam())\nyazdır(bul(0).selam())\n',
                 "ayni"),
                ("modul_ici",
                 'kullan "yapilar"\nyazdır(uzunluk_hesapla(zincir(4)))\nyazdır(uzunluk_hesapla(zincir(0)))\n'
                      'değişken z = zincir(2)\nyazdır(z.say())\nyazdır(zincir(0).say())\n'
                      'yazdır(zincir(0).boş_mu())\n',
                 "ayni"),
                ("takma_adli_modul",
                 'kullan "yapilar" olarak y\ndeğişken z = y.zincir(3)\nyazdır(z.say())\n'
                      'yazdır(y.zincir(0).say())\nyazdır(y.uzunluk_hesapla(y.zincir(5)))\n',
                 "ayni"),
            ]))
        self.assertEqual(yorum["ciplak_modul_islevi"][1].splitlines(), ["metot selamı", "modül selamı"])
        self.assertIn("'say' işlevi dizi, metin, sözlük veya küme bekliyor, boş verildi.", yorum["takma_adli_modul"][1])


class TestEkTurkceKurallariDerleme(unittest.TestCase):
    """ek() Türkçe kuralları (tek heceliler, ünlü düşmesi, kısaltmalar): derlenmiş program test_petek'teki tablonun
    TDK yazımlarını verir; sözcük listeleri C'ye yerlesik.py'den üretilir. ASan/UBSan ve -Werror temiz."""

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_tablo_asan_ubsan_werror(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.tests.test_petek import TestEkTurkceKurallari
        kod = TestEkTurkceKurallari.ORNEK_KOD + 'x = "şehir"\ny = "TDK"\nyazdır("{x:e} {y:in}")\n'
        beklenen = TestEkTurkceKurallari.BEKLENEN + "\nşehre TDK'nin"
        with tempfile.TemporaryDirectory(prefix="petek_ek_turkce_") as td:
            bal = os.path.join(td, "ek.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            self.assertEqual(_yorumla(bal), (0, beklenen))
            c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
            cf, bf = os.path.join(td, "ek.c"), os.path.join(td, "ek")
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(c_kod)
            cmd = [
                C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-Wno-unused-function", "-Wno-unused-parameter",
                "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
            ] + (["-lmpdec"] if mpdec else [])
            comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            self.assertEqual(comp.returncode, 0, comp.stderr)
            run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.stderr, "")
            self.assertEqual(run.returncode, 0)
            self.assertEqual(_temizle(run.stdout), beklenen)


class TestPetekYolVeOrneklerModuluDerleme(unittest.TestCase):
    """PETEK_YOL üzerinden <paket>/<paket>.bal ve içinde 'örnekler:' bulunan modülün derlenmesi."""

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_petek_yol_paket_ve_ornekler_blogu_derlenir(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        with tempfile.TemporaryDirectory(prefix="petek_yol_derle_") as td:
            kutup = os.path.join(td, "kutup")
            paket = os.path.join(kutup, "mat")
            uyg = os.path.join(td, "uyg")
            os.makedirs(paket)
            os.makedirs(uyg)
            with open(os.path.join(paket, "mat.bal"), "w", encoding="utf-8") as fh:
                fh.write(
                    "işlev kare(x)\n"
                    "    döndür x * x\n"
                    "örnekler:\n"
                    "    kare(3) == 9\n"
                )
            ana_bal = os.path.join(uyg, "ana.bal")
            kod = 'kullan "mat" olarak m\nyaz(m.kare(7))\n'
            with open(ana_bal, "w", encoding="utf-8") as fh:
                fh.write(kod)

            eski = os.environ.get("PETEK_YOL")
            try:
                os.environ["PETEK_YOL"] = kutup
                self.assertEqual(_yorumla(ana_bal), (0, "49"))
                c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=ana_bal)
                cf, bf = os.path.join(td, "ana.c"), os.path.join(td, "ana")
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(c_kod)
                cmd = [C_DERLEYICI, "-std=c11", "-O1", cf, "-o", bf, "-lm"] + (["-lmpdec"] if mpdec else [])
                comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                self.assertEqual(comp.returncode, 0, comp.stderr)
                run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(_temizle(run.stdout), "49")
            finally:
                if eski is None:
                    os.environ.pop("PETEK_YOL", None)
                else:
                    os.environ["PETEK_YOL"] = eski


    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_kalip_varsayilan_adli_islev_alani_asan_ubsan(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        kod = (
            'işlev bos_is(v)\n'
            '    boş\n'
            'değişken iz = []\n'
            'işlev ekle_a(v)\n'
            '    iz.ekle("A:" + v)\n'
            'kalıp Abone:\n'
            '    fn = bos_is\n'
            'a1 = Abone()\n'
            'a2 = Abone(ekle_a)\n'
            'a3 = kopya(a2)\n'
            'f1 = a1.fn\n'
            'f2 = a3.fn\n'
            'f1("x")\n'
            'f2("10")\n'
            'yaz(iz, a2 == a3, a1 == a2)\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_kalip_fn_") as td:
            bal = os.path.join(td, "abone.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            rc, beklenen = _yorumla(bal)
            self.assertEqual(rc, 0, beklenen)
            c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
            cf, bf = os.path.join(td, "abone.c"), os.path.join(td, "abone")
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(c_kod)
            cmd = [
                C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-Wno-unused-function", "-Wno-unused-parameter",
                "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
            ] + (["-lmpdec"] if mpdec else [])
            comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            self.assertEqual(comp.returncode, 0, comp.stderr)
            run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.stderr, "")
            self.assertEqual(run.returncode, 0)
            self.assertEqual(_temizle(run.stdout), beklenen)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_bos_sozluk_ve_kume_metot_ornegi_asan_ubsan(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        kod = (
            'kalıp Hesap:\n'
            '    carpan = 2.0\n'
            '    işlev deger(ad, baglam = {})\n'
            '        eğer ad içinde baglam ise\n'
            '            döndür (baglam[ad] + 0.0) * bu.carpan\n'
            '        döndür bu.carpan\n'
            'işlev kume_say(k)\n'
            '    döndür uzunluk(k)\n'
            'h = Hesap(3.0)\n'
            'bos_k = küme()\n'
            'dolu_k = {10, 20}\n'
            'yaz(h.deger("x"), h.deger("x", {"x": 4.0}), kume_say(bos_k), kume_say(dolu_k))\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_bos_sozluk_") as td:
            bal = os.path.join(td, "bos_soz.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            rc, beklenen = _yorumla(bal)
            self.assertEqual(rc, 0, beklenen)
            c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
            cf, bf = os.path.join(td, "bos_soz.c"), os.path.join(td, "bos_soz")
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(c_kod)
            cmd = [
                C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-Wno-unused-function", "-Wno-unused-parameter",
                "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
            ] + (["-lmpdec"] if mpdec else [])
            comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            self.assertEqual(comp.returncode, 0, comp.stderr)
            run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.stderr, "")
            self.assertEqual(run.returncode, 0)
            self.assertEqual(_temizle(run.stdout), beklenen)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_hata_firlat_sonlu_islev_belki_tur_olmaz_asan_ubsan(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili

        kod = (
            'işlev sec(ad)\n'
            '    eğer ad == "a" ise\n'
            '        döndür 1.25\n'
            '    eğer ad == "b" ise\n'
            '        döndür 2.5\n'
            '    hata_fırlat("bilinmeyen: " + ad)\n'
            'işlev tek_dal(x)\n'
            '    eğer x > 0 ise\n'
            '        döndür x * 10\n'
            '    değilse\n'
            '        hata_fırlat("negatif")\n'
            'işlev engelli_hata(x)\n'
            '    eğer x > 0 ise\n'
            '        döndür 7\n'
            '    hata_fırlat("dur")ma(doğru)\n'
            'işlev yakalanan_hata(x)\n'
            '    eğer x > 0 ise\n'
            '        döndür 9\n'
            '    dene\n'
            '        hata_fırlat("ic")\n'
            '    yakala h\n'
            '        boş\n'
            'işlev yalniz_hata()\n'
            '    hata_fırlat("yalniz")\n'
            'değişken yk = yanlış\n'
            'dene\n'
            '    yalniz_hata()\n'
            'yakala h\n'
            '    yk = doğru\n'
            'yaz(biçimle(sec("a"), 2), biçimle(tek_dal(3), 0), engelli_hata(0), yakalanan_hata(0), yk)\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_hata_donus_") as td:
            bal = os.path.join(td, "hata_donus.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            rc, beklenen = _yorumla(bal)
            self.assertEqual(rc, 0, beklenen)
            c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
            cf, bf = os.path.join(td, "hata_donus.c"), os.path.join(td, "hata_donus")
            with open(cf, "w", encoding="utf-8") as fh:
                fh.write(c_kod)
            cmd = [
                C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-Wno-unused-function", "-Wno-unused-parameter",
                "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
            ] + (["-lmpdec"] if mpdec else [])
            comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            self.assertEqual(comp.returncode, 0, comp.stderr)
            run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.stderr, "")
            self.assertEqual(run.returncode, 0)
            self.assertEqual(_temizle(run.stdout), beklenen)

    def test_sonucu_olagan_sozluktur(self):
        """dosya_bilgisi ve komut_çalıştır'ın sonucu olağan bir sözlüktür: gezilir, değişir, başka değerlerle bir arada durur
        (sabit anahtarla okumak dışındaki kullanımlar derlenmiyordu)."""
        bas = 'k = komut_çalıştır(["echo", "a"])\nb = dosya_bilgisi(".")\n'
        vakalar = (
            ("okuma", 'her ad, d içinde k\n    yaz(ad, d)\nher ad içinde ["kod", "yok"]\n    yaz(ad içinde k, al(k, ad, 5))\n'
                      'yaz(k[["kod", "hata"][0]], değerler(k), say(k), uzunluk(json_metin(k)))\n'),
            ("degisme", 'k["yeni"] = b["klasör_mü"]\nk["kod"] += 1\nk[1] = "bir"\nc = k\nc.sil("hata")\nyaz(k, c == k)\nk.temizlen()\nyaz(k, c)\n'),
            ("bir_arada", 's = {"komut": k, "ad": "echo"}\ns["komut"]["çıktı"] = "b"\nyaz(s, k["çıktı"])\nx = 5\nx = b\n'
                          'yaz(x["klasör_mü"], [k, 1, boş], k == {"kod": 0, "çıktı": "b", "hata": ""})\n'),
            ("hatalar", 'dene\n    yaz(k["yok"])\nyakala h\n    yaz(h)\ndene\n    yaz(k < b)\nyakala h\n    yaz(h)\nyaz(b["boyut"] > -1, b["yok"])\n'))
        with tempfile.TemporaryDirectory(prefix="petek_kayit_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(ad, bas + kod, None) for ad, kod in vakalar]):
                self.assertEqual(y[0], ad == "hatalar", y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    def test_sistem_yerlesikleri_derle_ve_hizli_gercek(self):
        """İkili dosya, klasör, dosya bilgisi, kopyala/taşı, süreç ve dış program yerleşikleri:
        yorumlayıcı == --hızlı == petek derle == petek derle --hızlı-gerçek (-Wall -Wextra -Werror)."""
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        kod = (
            'işlev kesin_cikis_denetle(x)\n'
            '    eğer x > 0 ise\n'
            '        döndür x * 2\n'
            '    çıkış(9)\n'
            'yaz("kesin:", biçimle(kesin_cikis_denetle(5), 0))\n'
            'yaz("args:", argümanlar())\n'
            'yaz("env:", ortam_al("PETEK_DERLE_ENV", "yok"), ortam_al("OLMAYAN_DERLE_ENV", "vars"), boş_mu(ortam_al("OLMAYAN_DERLE_ENV")))\n'
            'hata_yaz("hata_satiri", 42, [1, 2])\n'
            'yaz("utf8:", bayttan_metin(baytlar("çiçek 🐝")))\n'
            'dene\n'
            '    bayttan_metin([255, 254])\n'
            'yakala h\n'
            '    yaz("utf8_h:", h)\n'
            'k = ortam_al("PETEK_DERLE_DIR", "")\n'
            'klasör_oluştur(k + "/alt/derin")\n'
            'klasör_oluştur(k + "/alt/derin")\n'
            'dosya_bayt_yaz(k + "/alt/derin/veri.bin", [0, 65, 255, 10])\n'
            'yaz("bayt:", dosya_bayt_oku(k + "/alt/derin/veri.bin"))\n'
            'dosya_kopyala(k + "/alt/derin/veri.bin", k + "/alt/derin/kopya.bin")\n'
            'dosya_taşı(k + "/alt/derin/kopya.bin", k + "/alt/derin/0.bin")\n'
            'dene\n    dosya_kopyala(k + "/alt/derin/veri.bin", k + "/alt/../alt/derin/veri.bin")\n'
            'yakala h\n    yaz("kendine:", h[uzunluk(k) + 1:], dosya_bayt_oku(k + "/alt/derin/veri.bin"))\n'
            'yaz("liste:", klasör_listele(k + "/alt/derin"))\n'
            'fb = dosya_bilgisi(k + "/alt/derin/veri.bin")\n'
            'kb = dosya_bilgisi(k + "/alt/derin")\n'
            'yaz("bilgi:", fb["boyut"], fb["klasör_mü"], fb["değiştirilme"] > 0, kb["klasör_mü"], tür(fb), sözlük_mü(fb), uzunluk(fb), anahtarlar(fb), "boyut" fb içinde)\n'
            'r1 = komut_çalıştır(["true"])\n'
            'r2 = komut_çalıştır(["false"])\n'
            'r3 = komut_çalıştır(["echo", "merhaba", "$HOME; exit 9"])\n'
            'r4 = komut_çalıştır(["sh", "-c", "echo c_out; echo c_err >&2; exit 3"])\n'
            'yaz("komut:", r1["kod"], r2["kod"], r3["kod"], kırp(r3["çıktı"]), r4["kod"], kırp(r4["çıktı"]), kırp(r4["hata"]))\n'
            'yaz("soz:", tür(r4), sözlük_mü(r4), uzunluk(r4), anahtarlar(r4), al(r4, "kod", -1), al(r4, "yok", 88), r4 == kopya(r4))\n'
            'r5 = komut_çalıştır(["sh", "-c", "i=0; while [ $i -lt 400 ]; do echo 012345678901234567890123456789; echo e01234567890123456789012345678 >&2; i=$((i+1)); done"])\n'
            'yaz("boru:", r5["kod"], uzunluk(r5["çıktı"]) > 8000, uzunluk(r5["hata"]) > 8000)\n'
            'dene\n'
            '    komut_çalıştır(["sleep", "5"], 1)\n'
            'yakala h\n'
            '    yaz("za:", h)\n'
            'dene\n'
            '    komut_çalıştır(["olmayan_program_xyz_999"])\n'
            'yakala h\n'
            '    yaz("yok:", h)\n'
            'dene\n'
            '    çıkış(3)\n'
            'yakala h\n'
            '    yaz("YAKALANMAMALI")\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_sis_derle_") as td:
            bal = os.path.join(td, "sis.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)

            def _cal(cmd, cal_dir):
                os.makedirs(cal_dir, exist_ok=True)
                env = dict(os.environ, PETEK_DERLE_ENV="bal", PETEK_DERLE_DIR=cal_dir)
                return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, env=env)

            ref = _cal([sys.executable, ANA, bal, "--", "--force", "arg2"], os.path.join(td, "r_yorum"))
            self.assertEqual(ref.returncode, 3, ref.stdout + ref.stderr)
            self.assertEqual(ref.stderr, "hata_satiri 42 [1, 2]\n")
            self.assertIn("kendine: /alt/derin/veri.bin' dosyası kopyalanamadı: kaynak ile hedef aynı dosya. [0, 65, 255, 10]\n", ref.stdout)

            hiz = _cal([sys.executable, ANA, "--hızlı", bal, "--", "--force", "arg2"], os.path.join(td, "r_hizli"))
            self.assertEqual(hiz.returncode, 3)
            self.assertEqual(hiz.stdout, ref.stdout)
            self.assertEqual(hiz.stderr, ref.stderr)

            for etiket, hg in (("mpdec", False), ("double", True)):
                c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal, hizli_gercek=hg)
                cf = os.path.join(td, f"sis_{etiket}.c")
                bf = os.path.join(td, f"sis_{etiket}")
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(c_kod)
                cc_cmd = [
                    C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-function", "-Wno-unused-parameter",
                    "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm",
                ] + (["-lmpdec"] if mpdec else [])
                comp = subprocess.run(cc_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
                self.assertEqual(comp.returncode, 0, f"{etiket} derleme hatası:\n{comp.stderr}")
                run = _cal([bf, "--force", "arg2"], os.path.join(td, f"r_{etiket}"))
                self.assertEqual(run.returncode, 3, f"{etiket} rc={run.returncode}\n{run.stdout}\n{run.stderr}")
                self.assertEqual(run.stdout, ref.stdout, f"{etiket} stdout farkı")
                self.assertEqual(run.stderr, ref.stderr, f"{etiket} stderr farkı")



def _renk_ortami(**ek):
    """NO_COLOR, FORCE_COLOR ve TERM'i temizlenmiş, verilenlerin eklendiği ortam (renk kuralı sınamaları için)."""
    ortam = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "FORCE_COLOR", "TERM", "PETEK_HATA_AYIKLA")}
    ortam["PYTHONUNBUFFERED"] = "1"
    ortam.update(ek)
    return ortam


def _ptyde_calistir(komut, ortam):
    """Komutu standart çıktısı ve standart hatası bir sözde terminale (pty) bağlı çalıştırır: (çıkış kodu, çıktı)."""
    import pty
    ana, yan = pty.openpty()
    try:
        p = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=yan, stderr=yan, env=ortam, close_fds=True)
    finally:
        os.close(yan)
    parcalar = []
    while True:
        try:
            b = os.read(ana, 65536)
        except OSError:  # yazan taraf kapandı (Linux: EIO)
            break
        if not b:
            break
        parcalar.append(b)
    os.close(ana)
    return p.wait(timeout=120), b"".join(parcalar).decode("utf-8", "replace")


class TestRenkliIletilerDerleme(unittest.TestCase):
    """Derlenmiş programın hata iletisi de yalnız terminalde renkli (C p_renkli, Assembly _p_renkli; kural
    hata.renkli_mi ile aynı): yönlendirilmiş çıktıda, NO_COLOR'da ve TERM=dumb'da renksiz, FORCE_COLOR'da renkli.
    Eğitim kipinde iki sayı kipi, sistem kipinde C ve Assembly ikilisi her durumda yorumlayıcıyla bayt bayt aynı yazar;
    derleyicinin kendi uyarıları da aynı kurala uyar."""

    ANSI = re.compile(r"\x1b\[[0-9;]*m")
    BORU = (("varsayılan", {}), ("NO_COLOR", {"NO_COLOR": "1"}), ("FORCE_COLOR", {"FORCE_COLOR": "1"}),
            ("ikisi", {"NO_COLOR": "1", "FORCE_COLOR": "1"}), ("TERM=dumb", {"TERM": "dumb"}))
    TERMINAL = (("varsayılan", {}), ("NO_COLOR", {"NO_COLOR": "1"}), ("TERM=dumb", {"TERM": "dumb"}),
                ("TERM=dumb+FORCE", {"TERM": "dumb", "FORCE_COLOR": "1"}))
    PROGRAMLAR = {
        "egitim": 'yaz("önce")\ndeğişken l = [1, 2]\nyaz(l[5])\n',
        "kacis": ('değişken esc = bayttan_metin([27])\nyaz(esc + "[31mprogramın rengi" + esc + "[0m")\n'
                  'hata_fırlat(esc + "[32mkullanıcı iletisi" + esc + "[0m")\n'),
        "sistem": ('# kip: sistem\ndeğişken d: tam32 dizisi = [1, 2, 3]\ndeğişken i: tam32 = 7\nyazdır("önce")\n'
                   'yazdır(d[i])\n'),
    }

    def _karsilastir(self, ad, yol, ikili):
        """İkiliyi yorumlayıcıyla yönlendirilmiş çıktıda ve (POSIX'te) sözde terminalde karşılaştırır."""
        for etiket, ek in self.BORU:
            with self.subTest(program=ad, ikili=os.path.basename(ikili), ortam=etiket):
                ortam = _renk_ortami(**ek)
                y = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=120, env=ortam,
                                   stdin=subprocess.DEVNULL)
                c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, env=ortam,
                                   stdin=subprocess.DEVNULL)
                self.assertEqual(y.returncode, 1, y.stderr)
                self.assertEqual((c.returncode, c.stdout, c.stderr), (y.returncode, y.stdout, y.stderr))
                # Petek'in kendi başlığı yalnız FORCE_COLOR'da renkli; programın kendi kaçış dizileri hep yerinde
                self.assertEqual(y.stderr.startswith("\x1b[1;33m🐝 [Petek "), etiket == "FORCE_COLOR", y.stderr)
                if ad == "kacis":
                    self.assertIn("\x1b[32mkullanıcı iletisi\x1b[0m", y.stderr)
                else:
                    self.assertEqual("\x1b[" in y.stderr, etiket == "FORCE_COLOR", y.stderr)
        if os.name != "posix":
            return
        cikti = {}
        for etiket, ek in self.TERMINAL:
            with self.subTest(program=ad, ikili=os.path.basename(ikili), terminal=etiket):
                ortam = _renk_ortami(**ek)
                y = _ptyde_calistir([sys.executable, ANA, yol], ortam)
                c = _ptyde_calistir([ikili], ortam)
                self.assertEqual(c, y)
                cikti[etiket] = y[1]
        self.assertEqual(cikti["NO_COLOR"], cikti["TERM=dumb"])
        self.assertEqual(cikti["TERM=dumb+FORCE"], cikti["varsayılan"])
        if ad != "kacis":
            self.assertNotIn("\x1b", cikti["NO_COLOR"])
            self.assertIn("\x1b[1;33m", cikti["varsayılan"])
            self.assertEqual(cikti["NO_COLOR"], self.ANSI.sub("", cikti["varsayılan"]))

    def _derle(self, td, ad, *secenekler):
        yol = os.path.join(td, f"{ad}.bal")
        with open(yol, "w", encoding="utf-8") as f:
            f.write(self.PROGRAMLAR[ad])
        ikili = os.path.join(td, ad + "".join(s.strip("-")[:3] for s in secenekler))
        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *secenekler], capture_output=True,
                           text=True, timeout=180, stdin=subprocess.DEVNULL, env=_renk_ortami())
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        self.assertNotIn("\x1b", d.stdout + d.stderr)
        return yol, ikili

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_egitim_kipi_iki_sayi_kipinde(self):
        kipler = [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else [])
        with tempfile.TemporaryDirectory(prefix="petek_renk_") as td:
            for kip in kipler:
                for ad in ("egitim", "kacis"):
                    yol, ikili = self._derle(td, ad, *kip)
                    self._karsilastir(ad, yol, ikili)
            # Kullanıcının kendi kaçış dizileri renksiz kipte de olduğu gibi kalır
            r = subprocess.run([ikili], capture_output=True, text=True, timeout=60, env=_renk_ortami(NO_COLOR="1"))
            self.assertEqual(r.stdout, "\x1b[31mprogramın rengi\x1b[0m\n")
            self.assertIn("\n  \x1b[32mkullanıcı iletisi\x1b[0m\n", r.stderr)
            self.assertTrue(r.stderr.startswith("🐝 [Petek Çalışma Zamanı Hatası]"), r.stderr)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_sistem_kipi_c_ve_assembly(self):
        from petek.asm_arka_uc import asm_araclari_bul
        hedefler = [()]
        if all(asm_araclari_bul()) and sys.platform.startswith("linux") and os.uname().machine == "x86_64":
            hedefler.append(("--asm",))
        with tempfile.TemporaryDirectory(prefix="petek_renk_sis_") as td:
            for hedef in hedefler:
                yol, ikili = self._derle(td, "sistem", *hedef)
                self._karsilastir("sistem", yol, ikili)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_derleyici_uyarilari(self):
        kod = ("değişken sayaç = 0\nişlev artır()\n    sayaç = sayaç + 1\nartır()\n"
               "5 .. 1 arası her i için\n    yaz(i)\nyaz(sayaç)\n")
        with tempfile.TemporaryDirectory(prefix="petek_renk_uyari_") as td:
            yol = os.path.join(td, "uyari.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            metinler = {}
            for etiket, ek in self.BORU:
                with self.subTest(ortam=etiket):
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", os.path.join(td, "uyari"),
                                        "--hızlı-gerçek"], capture_output=True, text=True, timeout=180,
                                       stdin=subprocess.DEVNULL, env=_renk_ortami(**ek))
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertIn("[Petek Uyarısı]", d.stderr)
                    self.assertIn("boş bir aralıktır", d.stderr)
                    self.assertEqual("\x1b[" in d.stderr, etiket == "FORCE_COLOR", d.stderr)
                    metinler[etiket] = d.stderr
            for etiket in ("varsayılan", "NO_COLOR", "ikisi", "TERM=dumb"):
                self.assertEqual(metinler[etiket], self.ANSI.sub("", metinler["FORCE_COLOR"]))


class TestYerlesikAdiVeSozlukOkumaDerleme(unittest.TestCase):
    """Türkçe adlı yerleşiğin bağlama iletisi derlemede de iç ASCII adı göstermez (2026-12-23): derleme anı kesin
    hatası ve derlenmiş programın adlı argüman hatası yorumlayıcıdaki gibi çağrıdaki adı (yerleşiğin adlarından biri
    değilse Türkçe asıl adı) kullanır; sözlükte anahtar olamayan değerle okuma yazmadaki ileti ve ipucuyla durur."""

    KESIN = (
        ("yazdır(en_küçük(4, 7, 1))\n", 1, "'en_küçük' işlevi 2 parametre bekliyor, ancak 3 verildi.",
         "İşlevin tanımı: en_küçük(dizi, anahtar)"),
        ("yazdır(en_kucuk(4, 7, 1))\n", 1, "'en_kucuk' işlevi 2 parametre bekliyor, ancak 3 verildi.",
         "İşlevin tanımı: en_kucuk(dizi, anahtar)"),
        ("yazdır([4, 7].en_küçük(1, 2))\n", 1, "'en_küçük' işlevi 2 parametre bekliyor, ancak 3 verildi.",
         "İşlevin tanımı: en_küçük(dizi, anahtar)"),
        ('s = {"a": 1}\nyazdır(s[[1]])\n', 2, "Sözlük anahtarı olarak dizi türü kullanılamaz.",
         "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."),
        ('s = {"a": 1}\nk = [1]\nyazdır(s[k])\n', 3, "Sözlük anahtarı olarak dizi türü kullanılamaz.",
         "Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."),
    )
    CALISMA = (
        ("yazdır(en_küçük([4, 7], sayı: 1))\n", "'en_küçük' işlevinin 'sayı' adlı bir parametresi yok.",
         "'en_küçük' işlevinin parametreleri: dizi, anahtar"),
        ("yazdır([4, 7].en_küçük(sayı: 1))\n", "'en_küçük' işlevinin 'sayı' adlı bir parametresi yok.",
         "'en_küçük' işlevinin parametreleri: dizi, anahtar"),
        ("l = [1, 2]\nyazdır(çıkar(l, sayı: 1))\n", "'çıkar' işlevinin 'sayı' adlı bir parametresi yok.",
         "Bunu mu demek istedin: 'sıra'?"),
    )

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_yorumlayiciyla_ayni(self):
        kipler = [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else [])
        with tempfile.TemporaryDirectory(prefix="petek_yerlesik_adi_") as td:
            for k, kip in enumerate(kipler):
                for i, (kod, satir, ileti, ipucu) in enumerate(self.KESIN):
                    with self.subTest(kip=kip, kod=kod):
                        yol, ikili = os.path.join(td, f"k{i}.bal"), os.path.join(td, f"k{i}_{k}")
                        with open(yol, "w", encoding="utf-8") as f:
                            f.write(kod)
                        rc, y_cikti = _yorumla(yol)
                        self.assertNotEqual(rc, 0)
                        self.assertIn(ileti, y_cikti)
                        self.assertIn(ipucu, y_cikti)
                        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                                           text=True, timeout=180, stdin=subprocess.DEVNULL)
                        d_cikti = _temizle(d.stdout + d.stderr)
                        self.assertNotEqual(d.returncode, 0)
                        self.assertIn(f"Bu programda hata var (Satır {satir}): {ileti}", d_cikti)
                        self.assertIn(f"İpucu: {ipucu}", d_cikti)
                for i, (kod, ileti, ipucu) in enumerate(self.CALISMA):
                    with self.subTest(kip=kip, kod=kod):
                        yol, ikili = os.path.join(td, f"c{i}.bal"), os.path.join(td, f"c{i}_{k}")
                        with open(yol, "w", encoding="utf-8") as f:
                            f.write(kod)
                        d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                                           text=True, timeout=180, stdin=subprocess.DEVNULL)
                        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                        c = _calistir(ikili)
                        self.assertEqual(c, _yorumla(yol))
                        self.assertNotEqual(c[0], 0)
                        self.assertIn(ileti, c[1])
                        self.assertIn(ipucu, c[1])


def _bos_islev_toplu_programi():
    """Her vaka kendi boş işlev değerini (fN) kullanır (türleri çakışmasın); hata dene/yakala ile yakalanır."""
    vakalar = (
        (2, 'f{n}(l, yaz("argüman {n}"))'),          # düz çağrı: hedef boşsa argüman değerlendirilmez
        (2, 'l.f{n}(yaz("argüman {n}"))'),           # UFCS, dizi alıcı: alıcının nitelik hatası
        (2, 's.f{n}(yaz("argüman {n}"))'),           # UFCS, sözlük alıcı
        (1, 'Kutu(f{n}).işle(yaz("argüman {n}"))'),  # kalıp alanındaki boş işlev
        (2, 'f{n}(l[5], yaz("argüman {n}"))'),       # hedef denetimi argümanın hatasından önce
        (1, 'l[5].f{n}()'),                           # UFCS: alıcının hatası boş denetiminden önce
        (1, '[f{n}][0](yaz("argüman {n}"))'),        # ad olmayan hedef: 'işlev'
        (1, 'Kovan("a").f{n}()'),                     # kalıp alıcı
        (1, 'dizi_ya_da_boş(yanlış).f{n}()'),         # boş olabilen alıcı, boş
        (1, 'dizi_ya_da_boş(doğru).f{n}()'),          # boş olabilen alıcı, dolu
        (1, '"abc".f{n}()'),
        (1, 'doğru.f{n}()'),
        (0, 's.yok_böyle(yaz("argüman {n}"))'),      # sözlükte tanımsız adla nokta çağrısı
        (0, 'sözlük_ya_da_boş(yanlış).yok_böyle()'),
        (0, 'l.yok_böyle(yaz("argüman {n}"))'),      # dizide tanımsız metot
        (0, '"abc".yok_böyle()'),
        (0, 's.eklen()'),
        (1, 'l.ekle(3)ince(f{n})'),                   # zincir çağrısı
    )
    satirlar = [
        "işlev dizi_ya_da_boş(k)", "    eğer k ise", "        döndür [1]", "    döndür boş",
        "işlev sözlük_ya_da_boş(k)", "    eğer k ise", '        döndür {"a": 1}', "    döndür boş",
        "kalıp Kovan:", '    ad = "x"', "kalıp Kutu:", "    işle = boş", "l = [1, 2]", 's = {"a": 1}',
    ]
    for n, (p, _g) in enumerate(vakalar, 1):
        if p:
            satirlar += [f"işlev seç{n}(k)", "    eğer k ise", f"        döndür ({', '.join('xyz'[:p])}) => x",
                         "    döndür boş", f"f{n} = seç{n}(yanlış)"]
    for n, (_p, govde) in enumerate(vakalar, 1):
        satirlar += ["dene", "    " + govde.format(n=n), "yakala h", f'    yaz("{n}:", h)']
    # Türü değişen döngü değişkeni iç ada çevrilir; iletide görünen adı
    satirlar += ["[1, 2] içinden her d için", "    yaz(d)", '[{"a": 1}] içinden her d için', "    dene",
                 "        d.yok_böyle()", "    yakala h", '        yaz("19:", h)', 'yaz("son")']
    return "\n".join(satirlar) + "\n"


class TestBosIslevVeNitelikCagrisiDerleme(unittest.TestCase):
    """Derlenmiş programda çağrılamayan hedef yorumlayıcıdaki gibi (2026-12-23): boş işlev değeri (f(x), x.f(), kalıp
    alanı, a()ince(f)) ve tanımsız adla nokta çağrısı (dizi/metin/sözlük) argümanlar değerlendirilmeden durur; x.f()'de
    alıcı önce hesaplanır ve alıcının nitelik iletisi x.f'nin konumunda verilir; zincirde konum işleyicinin; yerleşik
    adlı değişkende ipucu yerleşiğin üstünün örtüldüğünü söyler. Eskiden argümanların yan etkileri görünürdü, iletiler
    ve konumlar farklıydı, döngü değişkeninin iç adı ($d2_s) iletiye sızardı."""

    SEC = "işlev seç(k)\n    eğer k ise\n        döndür (x) => x\n    döndür boş\n"
    YAKALANMAYAN = (
        (SEC + "uzunluk = seç(yanlış)\nyaz(\"önce\")\nyaz(uzunluk(5))\n", "Satır 7, Sütun 12",
         "'uzunluk' bir işlev değildir (boş türünde).", "'uzunluk' adlı değişken yerleşik 'uzunluk' işlevinin üstünü örtüyor."),
        (SEC + "uzunluk = seç(yanlış)\nl = [1]\nyaz(\"önce\")\nl.ekle(2)ince(uzunluk)\n", "Satır 8, Sütun 15",
         "'uzunluk' bir işlev değildir (boş türünde).", "örneğin 'uzunluk_değeri'"),
        (SEC + "f = seç(yanlış)\nl = [1]\nyaz(\"önce\")\nl.f()\n", "Satır 8, Sütun 2",
         "'dizi' nesnesinde nitelik erişimi yapılamaz.", None),
        (SEC + "kalıp K:\n    a = 1\n    görev kur(bu, x):\n        bu.ek = x\nf = seç(yanlış)\nk = K(1)\nyaz(\"önce\")\nk.f()\n",
         "Satır 12, Sütun 2", "'K' nesnesinde 'f' adında bir özellik veya metot bulunamadı.", "Mevcut özellikler:"),
        ('yaz("önce")\ns = {"a": 1}\ns.yok_boyle(yaz("argüman"))\n', "Satır 3, Sütun 2",
         'Sözlükte nokta erişimi desteklenmiyor; s["yok_boyle"](...) yaz.', "Sözlükte nokta çağrısı yalnızca"),
        ('yaz("önce")\nl = [1]\nl.yok_boyle(yaz("argüman"))\n', "Satır 3, Sütun 2",
         "'dizi' nesnesinde nitelik erişimi yapılamaz.", None),
        ('yaz("önce")\nl = [1]\nl.eklen()\n', "Satır 3, Sütun 2", "'eklen' işlevi 0.7.0 sürümünde kaldırıldı.", None),
    )

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yorumlayiciyla_ayni(self):
        kipler = [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else [])
        with tempfile.TemporaryDirectory(prefix="petek_bos_islev_") as td:
            yol = os.path.join(td, "toplu.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(_bos_islev_toplu_programi())
            y = _yorumla(yol)
            self.assertEqual(y[0], 0, y[1])
            self.assertNotIn("argüman", y[1])
            for satir in ("2: 'dizi' nesnesinde nitelik erişimi yapılamaz.", "4: 'işle' bir işlev değildir (boş türünde).",
                          "6: İndeks sınırların dışında: 5", "7: Çağrılan değer bir işlev değildir (boş türünde).",
                          "9: 'boş' nesnesinde nitelik erişimi yapılamaz.", "17: 'eklen' işlevi 0.7.0 sürümünde kaldırıldı.",
                          '19: Sözlükte nokta erişimi desteklenmiyor; d["yok_böyle"](...) yaz.'):
                self.assertIn(satir, y[1])
            for k, kip in enumerate(kipler):
                with self.subTest(kip=kip, program="toplu"):
                    ikili = os.path.join(td, f"toplu_{k}")
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                                       text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), y)
            for i, (kod, konum, ileti, ipucu) in enumerate(self.YAKALANMAYAN):
                with self.subTest(kod=kod):
                    yol, ikili = os.path.join(td, f"y{i}.bal"), os.path.join(td, f"y{i}")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    y = _yorumla(yol)
                    self.assertNotEqual(y[0], 0)
                    self.assertIn(f"{konum}\n  {ileti}", y[1])
                    self.assertNotRegex(y[1], r"(?m)^argüman$")  # argüman değerlendirilmez (kaynak satırında geçer)
                    if ipucu:
                        self.assertIn(ipucu, y[1])
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kipler[0]], capture_output=True,
                                       text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), y)

    def test_ortaklik_adli_bos_islev_degeri_ufcs_reddedilir(self):
        # f boşsa yorumlayıcı '_daş' adında ortaklık çağrısına geçer: derleme açıkça reddeder
        kod = self.SEC + "bölge_daş = seç(yanlış)\nl = [1]\nl.bölge_daş()\n"
        with tempfile.TemporaryDirectory(prefix="petek_bos_islev_ret_") as td:
            yol = os.path.join(td, "ret.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            rc, cikti = _derle(yol, os.path.join(td, "ret"))
        self.assertNotEqual(rc, 0)
        self.assertIn("Bu program henüz derlenemiyor: boş olabilen 'bölge_daş' işlev değerinin", cikti)


def _zincir_nitelik_toplu_programi():
    """a()ince(x.ad) vakaları; aynı adlı küresel işlevler (f, metot) UFCS'ye düşülmediğini gösterir. Hata dene/yakala ile
    yakalanır."""
    vakalar = (
        "[1].ekle(2)ince(k.metot)",                        # kalıp metodu: metot(k, sonuç)
        "[1].ekle(2)ince(kutu.işle)",                      # kalıp alanındaki işlev
        "[1].ekle(2)ince(al().metot)",                     # alıcı bir kez hesaplanır
        "bul([1])ince(k.f)",                               # sonuç boşsa işleyici okunmaz
        "[1].ekle(2)ince(kalıp_ya_da_boş(doğru).metot)",
        "[1].ekle(2)ince(k.f)",                            # kalıpta yok: f(k, sonuç) çağrılmaz
        "[1].ekle(2)ince(m.f)",                            # metin
        "[1].ekle(2)ince(s.f)",                            # sözlük: kendi iletisi
        "[1].ekle(2)ince(kalıp_ya_da_boş(yanlış).metot)",  # boş alıcı, aynı adlı küresel işlev
        "[1].ekle(2)ince(l.uzunluk)",                      # yerleşik adı (eskiden derleme hatası)
        "[1].ekle(2)ince(k.ad_daş)",                       # ortaklık yok
        "[1].ekle(2)ince(l.eklen)",
        "[1].ekle(2)ince(n.f)",
        "[1].ekle(2)ince(l[5].f)",                         # alıcının hatası önce
    )
    satirlar = [
        "işlev f(a, b)", '    döndür "işlev"', "işlev metot(a, b)", '    döndür "işlev"',
        "kalıp K:", '    ad = "k"', "    işlev metot(bu, x)", "        döndür uzunluk(x) * 10",
        "kalıp Kutu:", "    işle = boş",
        "işlev kalıp_ya_da_boş(b)", "    eğer b ise", '        döndür K("b")', "    döndür boş",
        "işlev al()", '    yaz("al")', '    döndür K("a")',
        "işlev bul(l)", "    döndür boş",
        'k = K("k")', "kutu = Kutu((x) => uzunluk(x) + 100)", "l = [1, 2]", 's = {"a": 1}', 'm = "abc"', "n = 5",
    ]
    for n, govde in enumerate(vakalar, 1):
        satirlar += ["dene", f'    yaz("{n}:", {govde})', "yakala h", f'    yaz("{n}!", h)']
    # Türü değişen döngü değişkeni iç ada çevrilir; iletide görünen adı
    satirlar += ["[1, 2] içinden her d için", "    yaz(d)", '[{"a": 1}] içinden her d için', "    dene",
                 "        [1].ekle(2)ince(d.f)", "    yakala h", '        yaz("15!", h)', 'yaz("son")']
    return "\n".join(satirlar) + "\n"


class TestZincirNitelikIsleyicisiDerleme(unittest.TestCase):
    """Zincirde nitelikle verilen işleyici (a()ince(x.ad)) yorumlayıcıdaki gibi değer olarak okunur (2026-12-23): kalıbın
    alanı ya da metodu; kalıpta yoksa, alıcı kalıp örneği değilse ya da boşsa nitelik hatası (sözlükte kendi iletisi),
    aynı adlı işlev olsa da. Eskiden derlenmiş program UFCS'ye düşüp f(x, sonuç) çağırırdı (sessiz yanlış sonuç) ya da
    yanlış iletiyle derlenmezdi."""

    UST = 'işlev f(a, b)\n    döndür "işlev"\n'
    YAKALANMAYAN = (
        (UST + 'kalıp K:\n    a = 1\nk = K(1)\nl = [1]\nyaz("önce")\nyaz(l.ekle(2)ince(k.f))\n', "Satır 8, Sütun 20",
         "'K' nesnesinde 'f' adında bir özellik veya metot bulunamadı.", 'Mevcut özellikler: ["a"]'),
        (UST + 's = {"a": 1}\nyaz("önce")\nyaz([1].ekle(2)ince(s.f))\n', "Satır 5, Sütun 22",
         'Sözlükte nokta erişimi desteklenmiyor; s["f"] yaz.',
         "Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."),
        ('işlev metot(a, b)\n    döndür "işlev"\nkalıp K:\n    a = 1\n    işlev metot(bu, x)\n        döndür "metot"\n'
         'işlev seç(b)\n    eğer b ise\n        döndür K(1)\n    döndür boş\nk = seç(yanlış)\nyaz("önce")\n'
         "yaz([1].ekle(2)ince(k.metot))\n", "Satır 13, Sütun 22", "'boş' nesnesinde nitelik erişimi yapılamaz.", None),
    )

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yorumlayiciyla_ayni(self):
        kipler = [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else [])
        with tempfile.TemporaryDirectory(prefix="petek_zincir_nitelik_") as td:
            yol = os.path.join(td, "toplu.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(_zincir_nitelik_toplu_programi())
            y = _yorumla(yol)
            self.assertEqual(y[0], 0, y[1])
            self.assertNotIn("işlev", y[1])
            for satir in ("1: 20\n2: 102\nal\n3: 20\n4: boş\n5: 20\n",
                          "6! 'K' nesnesinde 'f' adında bir özellik veya metot bulunamadı.",
                          "7! 'metin' nesnesinde nitelik erişimi yapılamaz.",
                          '8! Sözlükte nokta erişimi desteklenmiyor; s["f"] yaz.',
                          "9! 'boş' nesnesinde nitelik erişimi yapılamaz.", "10! 'dizi' nesnesinde nitelik erişimi yapılamaz.",
                          "14! İndeks sınırların dışında: 5", '15! Sözlükte nokta erişimi desteklenmiyor; d["f"] yaz.'):
                self.assertIn(satir, y[1])
            for k, kip in enumerate(kipler):
                with self.subTest(kip=kip, program="toplu"):
                    ikili = os.path.join(td, f"toplu_{k}")
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kip], capture_output=True,
                                       text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), y)
            for i, (kod, konum, ileti, ipucu) in enumerate(self.YAKALANMAYAN):
                with self.subTest(kod=kod):
                    yol, ikili = os.path.join(td, f"y{i}.bal"), os.path.join(td, f"y{i}")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    y = _yorumla(yol)
                    self.assertNotEqual(y[0], 0)
                    self.assertIn(f"{konum}\n  {ileti}", y[1])
                    if ipucu:
                        self.assertIn(ipucu, y[1])
                    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili, *kipler[0]], capture_output=True,
                                       text=True, timeout=180, stdin=subprocess.DEVNULL)
                    self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                    self.assertEqual(_calistir(ikili), y)


# (program, beklenen satırlar): yorumlayıcı ve --hızlı sınaması tests/test_petek.py'de
DOSYA_BOLUMU_VE_BAG = (
    'k = ortam_al("PETEK_SINAMA_DIZIN", "") + "/a"\nklasör_oluştur(k)\ny = k + "/v.bin"\nb = k + "/bağ"\n'
    'dosya_bayt_yaz(y, [0, 1, 2, 3, 250, 255])\n'
    'yaz(dosya_bayt_oku(y, 4), dosya_bayt_oku(y, 2, 3), dosya_bayt_oku(y, adet: 2), dosya_bayt_oku(y, 4, 100000000000), dosya_bayt_oku(y, 50))\n'
    'yaz(dosya_bayt_oku(y, 6, 1), dosya_bayt_oku(y, 0, 0), dosya_bayt_oku(y, 1, boş), dosya_bayt_oku(y, 4 / 2, 2.0), dosya_bayt_oku(y, 1, [boş, "a"][0]))\n'
    'dene\n    dosya_bayt_oku(y, -1)\nyakala h\n    yaz(h)\n'
    'dene\n    dosya_bayt_oku(y, 0, 1 / 2)\nyakala h\n    yaz(h)\n'
    'yaz(uzunluk(dosya_bayt_oku("/dev/zero", 10, 5000)))\n'
    'yaz(sembolik_bağ_oku(b), sembolik_bağ_oku(y), sembolik_bağ_oluştur("v.bin", b), sembolik_bağ_oku(b), dosya_bayt_oku(b, 1, 1))\n'
    'dene\n    sembolik_bağ_oluştur("x", b)\nyakala h\n    yaz(h[uzunluk(k) + 1:])\n'
    'yaz(dosya_sil(b), dosya_var_mı(y), dosya_sil(b))\n'
    'sembolik_bağ_oluştur("yok/ç", b)\nyaz(dosya_var_mı(b), sembolik_bağ_oku(b), dosya_sil(b), klasör_listele(k))\n'
    'klasör_oluştur(k + "/kl")\nsembolik_bağ_oluştur("kl", b)\nyaz(dosya_bilgisi(b)["klasör_mü"], dosya_sil(b), klasör_listele(k))\n'
    'dene\n    sembolik_bağ_oku(y + "/x")\nyakala h\n    yaz(h[uzunluk(k) + 1:])\ndosya_sil(y)\n',
    ["[250, 255] [2, 3, 250] [0, 1] [250, 255] []", "[] [] [1, 2, 3, 250, 255] [2, 3] [1, 2, 3, 250, 255]",
     "'dosya_bayt_oku' başlangıcı 0 ya da daha büyük bir tam sayı olmalıdır.",
     "'dosya_bayt_oku' adedi 0 ya da daha büyük bir tam sayı olmalıdır.", "5000", "boş boş doğru v.bin [1]",
     "/bağ' sembolik bağı oluşturulamadı: dosya zaten var.", "doğru doğru yanlış", 'yanlış yok/ç doğru ["v.bin"]',
     'doğru doğru ["kl", "v.bin"]', "/v.bin/x' sembolik bağı okunamadı: yolun bir parçası klasör değil."])


class TestDosyaBolumuVeBag(unittest.TestCase):
    def test_derlenen_program_ayni(self):
        with tempfile.TemporaryDirectory(prefix="petek_bolum_") as td:
            kaynak = os.path.join(td, "p.bal")
            with open(kaynak, "w", encoding="utf-8") as f:
                f.write(DOSYA_BOLUMU_VE_BAG[0])
            for ek in ([], ["--hızlı-gerçek"]):
                ikili, dizin = os.path.join(td, "p"), tempfile.mkdtemp(dir=td)
                d = subprocess.run([sys.executable, ANA, "derle", kaynak, "-o", ikili, *ek], capture_output=True, text=True,
                                   timeout=180, stdin=subprocess.DEVNULL)
                self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
                r = subprocess.run([ikili], capture_output=True, text=True, timeout=60, env=dict(os.environ, PETEK_SINAMA_DIZIN=dizin))
                self.assertEqual((r.returncode, r.stdout.splitlines()), (0, DOSYA_BOLUMU_VE_BAG[1]), r.stderr)

    def test_tanimsiz_islev_kendi_satirinda_bildirilir(self):
        """Tanımlanmamış işlevin türü bilinmeyen sonucu sonraki satırda sorun çıkarıyordu; ileti o satırı ve derleyiciyi
        suçluyordu ('dilim sınırının türü derlemede belirlenemedi'). Program derlenir, yorumlayıcı gibi o satırda durur;
        derlenemeyen programda da ileti o satırı gösterir."""
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.tur_cikarimi import TurCikarimHatasi
        with self.assertRaises(TurCikarimHatasi) as c:
            c_uret_egitim_ayrintili("s = 5\np = olmayan(s)\nhatalı_mı(10)\n")
        self.assertIn("'olmayan' adında bir değişken ya da işlev tanımlanmamış.", str(c.exception))
        self.assertEqual((c.exception.satir, c.exception.kesin), (2, True))
        with tempfile.TemporaryDirectory(prefix="petek_tanimsiz_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [
                    ("ust", 's = "a b"\np = olmayan(s, " ")\nyaz(s[0 : p])\n', None),
                    ("cizim", "p = olmayan(5)\nileri(p)\n", None),
                    ("islevde", 'işlev f(s)\n    p = olmayan(s, " ")\n    döndür s[0 : p] + "x"\nyaz(f("a b"))\n', None)]):
                self.assertIn("'olmayan' adında bir değişken veya işlev tanımlanmamış.", y[1])
                self.assertIn("Satır 1" if ad == "cizim" else "Satır 2", y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)


class TestSifirKarakteriDerleme(unittest.TestCase):
    """Metinde U+0000 (2026-12-23): derlenmiş program metni sıfır baytta kesmez, yorumlayıcıyla bayt bayt aynı çıktıyı
    verir ve aynı dosyaları yazar; işletim sistemine gidemeyeceği yerde (dosya yolu, komut argümanı) onun iletisiyle
    durur. Eskiden metnin kalanı hata verilmeden kayboluyor, "a\\0b" yolu "a" dosyasına ulaşıyordu."""

    ISLEMLER = (
        "uzunluk(m)", "bayt_sayısı(m)", "baytlar(m)", "karakterler(m)", "ters(m)", "m[1:]", "m[:-1]", "m[::2]",
        "büyük_harf(m)", "küçük_harf(m)", "kırp(m)", "böl(m)", "böl(m, N)", 'böl(m, "")', 'değiştir(m, N, "-")',
        'değiştir(m, "a", N)', "birleştir([m, m], N)", "başlar_mı(m, N)", "biter_mi(m, N)", "N m içinde", "m * 2",
        "bul(m, N)", 'bul(m, "b")', "bul(m, N, 1)",
        'biçimle(m, genişlik: 6, hizala: "orta")', 'ek(m, "den")', "boş_mu(m)", '"<{m}>"', "[[m], [N]]", '{"k": m}',
        "{m: 1}", 'm == "a"', 'm < "a"', "m <= N", "m ise 1 yoksa 0", "say(m)", "bayttan_metin(baytlar(m)) == m",
    )
    YOL = '"a" + N + "b"'
    # Her biri dene/yakala içinde yazdırılır: iletideki U+0000 da korunur
    HATALAR = (
        'sayı("1" + N)', 'yazıdan_sayı("bir" + N)', 'hata_fırlat("x" + N + "y")', 'doğrula(yanlış, N + "!")',
        '{"a": 1}["a" + N]', f"dosya_oku({YOL})", f"dosya_bayt_oku({YOL})", f'dosya_yaz({YOL}, "x")',
        f'dosya_ekle({YOL}, "x")', f"dosya_bayt_yaz({YOL}, [1])", f"dosya_var_mı({YOL})", f"dosya_sil({YOL})",
        f'dosya_bilgisi({YOL})["boyut"]', f'dosya_kopyala({YOL}, "y")', f'dosya_kopyala("a", {YOL})',
        f'dosya_kopyala("yok", {YOL})', f'dosya_taşı({YOL}, "y")', f'dosya_taşı("a", {YOL})',
        f'sembolik_bağ_oluştur({YOL}, "y")', f'sembolik_bağ_oluştur("a", {YOL})', f"sembolik_bağ_oku({YOL})", f"klasör_listele({YOL})",
        f"klasör_oluştur({YOL})", f'klasör_oluştur("k/" + {YOL} + "/z")', f"csv_oku({YOL})", 'csv_oku("nul.csv")',
        f'ortam_al({YOL}, "ön" + N)', f'komut_çalıştır(["echo", {YOL}])["çıktı"]', f'komut_çalıştır([{YOL}])["çıktı"]',
        'komut_çalıştır(["printf", "x\\\\000y\\\\000"])["çıktı"]',
        # yarım kalan ve geçersiz UTF-8: Python gibi hatalı dizi başına tek U+FFFD
        'komut_çalıştır(["printf", "\\\\342\\\\202z\\\\360\\\\237\\\\303\\\\303\\\\247\\\\355\\\\240"])["çıktı"]',
    )
    PROGRAMLAR = {
        "islemler": (
            'N = bayttan_metin([0])\nl = [N, "a" + N + "b", N + "a", "a" + N, N + N, "ş" + N + "Ğ", " " + N + " ", '
            '"1" + N, "\\n" + N + "\\"", "", "ab"]\nl içinden her m için\n'
            + "".join(f"    yazdır({i}, {islem})\n" for i, islem in enumerate(ISLEMLER))
            + "yazdır(sırala(l), sırala(l, ters: doğru), küme(l + l))\nyazdır(grupla(l, x => uzunluk(x)))\n"
            "s = {}\nl içinden her m için\n    s[m] = uzunluk(m)\n"
            'yazdır(s, s[N], al(s, "a" + N + "b"), al(s, "a", -1), anahtarlar(s))\n'
            'u = ("aş" + N) * 50\nyazdır(uzunluk(u), u[98:104], u[::7], u[-1] == N, uzunluk(böl(u, N)))\n', b"", {}),
        "kaynakta": (
            'k = {"a\x00b": "x\x00\x007", "c": "\x00"}  # yorumda \x00\nyazdır(k, k["a\x00b"], "a" k içinde)\n'
            'kalıp Kutu:\n    işlev kur(bu, ad)\n        bu.ad = ad\nb = Kutu("a\x00b")\nyazdır(b, "{b}\x00.", b == Kutu("a\x00c"))\n'
            'işlev f(x)\n    eğer x > 0 ise\n        döndür "p\x00"\n    döndür boş\nyazdır(f(1), f(0), [f(1), f(0)])\n'
            '["\x00", "a\x00b", "a"] içinden her m için\n    m değerine göre\n        "\x00" ise yazdır("tek")\n'
            '        "a\x00b" ise yazdır("orta")\n        değilse yazdır("öteki")\n'
            'grafik_çiz({"a\x00b": 3, "cd": 5})\nhata_yaz("e\x00", ["\x00"])\n', b"", {}),
        "girdi": (
            'a = oku("istem\x00> ")\nl = [a, oku(), oku()]\nn = sayı_oku("n\x00: ")\nyazdır(l, n, [oku(), oku()], uzunluk(a))\n'
            'yazdır(a == "ab", a == "a\x00b", uzunluk(l[1]), bayt_sayısı(l[2]))\n',
            b"a\x00b\n" + b"x" * 126 + b"\x00\x00\n\x00\r\n1\x00\n7\n\xc5\x9f\x00", {}),
        "dosya": (
            'N = bayttan_metin([0])\nm = dosya_oku("g.bin")\nyazdır(uzunluk(m), bayt_sayısı(m), uzunluk(böl(m, N)))\n'
            'dosya_yaz("c1", m)\ndosya_ekle("c1", N + "ş")\ndosya_bayt_yaz("c2", baytlar(m))\ndosya_yaz("c3", [m[0:3]])\n'
            'yazdır(dosya_oku("c1") == m + N + "ş", bayttan_metin(dosya_bayt_oku("c2")) == m)\n'
            'yazdır(csv_çöz("ad;yaş\\nAli;3\\n")[0]["ad"] + N)\n'
            + "".join(f"dene\n    yazdır({i}, {islem})\nyakala h\n    yazdır({i}, h, uzunluk(h))\n"
                      for i, islem in enumerate(HATALAR))
            + 'yazdır(sırala(klasör_listele(".")))\n', b"",
            {"g.bin": b"ab\x00cd\r\n\x00\rx\x00\x00\xc5\x9f\x00", "nul.csv": b"a,b\n1,\x002\n", "a": b"YANLIS DOSYA"}),
    }
    # Yakalanmayan hata: ileti ve kaynak satırı standart hataya kesilmeden yazılır
    YAKALANMAYAN = (
        ('yazdır("önce\x00")\nhata_fırlat("x\x00y")  # \x00\n', b"", 'x\x00y\n  2 | hata_fırlat("x\x00y")  # \x00\n'),
        ('yazdır(dosya_oku("a\x00b"))\n', b"", "'a\x00b' dosyası okunamadı: metin boş karakter (NUL) içeremez."),
        ('yazdır(oku())\n', b"a\xffb\n", "Veri UTF-8 olarak çözülemedi (bayt konumu 1)."),
    )

    def _kos(self, komut, kod, girdi=b"", dosyalar=None):
        """Programı kendi boş klasöründe çalıştırır: (çıkış kodu, stdout, stderr, klasörde kalan dosyalar)."""
        with tempfile.TemporaryDirectory(prefix="petek_sifir_") as kok:
            for ad, icerik in {"p.bal": kod.encode("utf-8"), **(dosyalar or {})}.items():
                with open(os.path.join(kok, ad), "wb") as f:
                    f.write(icerik)
            r = subprocess.run(komut, cwd=kok, input=girdi, capture_output=True, timeout=60)
            kalan = {}
            for klasor, _, adlar in os.walk(kok):
                for ad in adlar:
                    with open(os.path.join(klasor, ad), "rb") as f:
                        kalan[os.path.relpath(os.path.join(klasor, ad), kok)] = f.read()
            return r.returncode, r.stdout, r.stderr, kalan

    def _derle(self, td, ad, kod, *secenekler):
        with open(os.path.join(td, "p.bal"), "wb") as f:
            f.write(kod.encode("utf-8"))
        ikili = os.path.join(td, ad)
        d = subprocess.run([sys.executable, ANA, "derle", "p.bal", "-o", ikili, *secenekler], cwd=td, capture_output=True,
                           text=True, timeout=180, stdin=subprocess.DEVNULL)
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)
        return ikili

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_iki_sayi_kipinde_yorumlayiciyla_ayni(self):
        kipler = [("--hızlı-gerçek",)] + ([()] if _MPDEC_VAR else [])
        with tempfile.TemporaryDirectory(prefix="petek_sifir_derle_") as td:
            for ad, (kod, girdi, dosyalar) in self.PROGRAMLAR.items():
                y = self._kos([sys.executable, ANA, "p.bal"], kod, girdi, dosyalar)
                self.assertEqual(y[0], 0, y[2])
                self.assertIn(b"\x00", y[1])
                for kip in kipler:
                    with self.subTest(program=ad, kip=kip):
                        self.assertEqual(self._kos([self._derle(td, ad, kod, *kip)], kod, girdi, dosyalar), y)
            self.assertEqual(y[3]["a"], b"YANLIS DOSYA")
            self.assertEqual(y[3]["c1"], b"ab\x00cd\n\x00\nx\x00\x00\xc5\x9f\x00\x00\xc5\x9f")

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yakalanmayan_hatalar(self):
        with tempfile.TemporaryDirectory(prefix="petek_sifir_hata_") as td:
            for i, (kod, girdi, ileti) in enumerate(self.YAKALANMAYAN):
                with self.subTest(kod=kod):
                    y = self._kos([sys.executable, ANA, "p.bal"], kod, girdi)
                    self.assertEqual(y[0], 1)
                    self.assertIn(ileti, y[2].decode("utf-8"))
                    self.assertEqual(self._kos([self._derle(td, f"y{i}", kod, "--hızlı-gerçek")], kod, girdi), y)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_asan_ubsan_werror(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_sifir_asan_") as td:
            for ad, (kod, girdi, dosyalar) in self.PROGRAMLAR.items():
                with self.subTest(program=ad):
                    c_kod, _ = c_uret_egitim_ayrintili(kod, dosya_adi="p.bal", hizli_gercek=True)
                    cf, bf = os.path.join(td, ad + ".c"), os.path.join(td, ad)
                    with open(cf, "w", encoding="utf-8") as f:
                        f.write(c_kod)
                    comp = subprocess.run([
                        C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                        "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                        "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"], capture_output=True, text=True, timeout=120)
                    self.assertEqual(comp.returncode, 0, comp.stderr)
                    self.assertEqual(self._kos([bf], kod, girdi, dosyalar),
                                     self._kos([sys.executable, ANA, "p.bal"], kod, girdi, dosyalar))

    SISTEM = (
        '# kip: sistem\ndeğişken N = metin(karakter(0))\ndeğişken l = [N, "a" + N + "b", "a", "ab", "", metin(karakter(1))]\n'
        "l içinden her x için\n    l içinden her y için\n        yazdır(x < y, x <= y, x > y, x >= y, x == y, x != y)\n"
        "    yazdır(x, bayt_sayısı(x), karakter_sayısı(x), x.karakterler(), x.baytlar(), N x içinde)\n"
        'değişken s: sözlük[metin, tam64] = {"a" + N: 1, N: 2}\nyazdır(l, s, s["a" + N], "a" s içinde)\n'
        'kalıp K:\n    ad: metin\nyazdır(K("a\x007"), "<{N}\x00>")\n'
        'değişken a = girdi("istem\x00> ")\ndeğişken b = girdi()\nyazdır(a, b, bayt_sayısı(a), bayt_sayısı(b))\n')
    SISTEM_TUZAKLARI = (
        ('doğrula(1 == 2, "\x00ol\x00madı")', "\x00ol\x00madı"),
        ('yazdır(tam64("1\x00"))', "'1\x00', 'tam64' türüne dönüştürülemez."),
        ('yazdır(gerçek64("1\x00"))', "'1\x00', 'gerçek64' türüne dönüştürülemez."),
        ('yazdır(karakter("a\x00"))', "'a\x00' tek bir karakter değil"),
        ('değişken s: sözlük[metin, tam64] = {"a": 1}; yazdır(s["a\x00"])', "'a\x00' anahtarı sözlükte bulunamadı."),
        ('işlev f(a: tam64) tam64 döndürür:\n    a > 5 olmalı "küçük\x00!"\n    döndür a\nyazdır(f(1))', "küçük\x00!"),
    )

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_sistem_kipi_c_ve_assembly(self):
        from petek.asm_arka_uc import asm_araclari_bul
        hedefler = [()]
        if all(asm_araclari_bul()) and sys.platform.startswith("linux") and os.uname().machine == "x86_64":
            hedefler.append(("--asm",))
        girdi = b"a\x00b\n" + b"x" * 253 + b"\x00\x00\n"
        with tempfile.TemporaryDirectory(prefix="petek_sifir_sis_") as td:
            y = self._kos([sys.executable, ANA, "p.bal"], self.SISTEM, girdi)
            self.assertEqual(y[0], 0, y[2])
            for hedef in hedefler:
                with self.subTest(hedef=hedef):
                    self.assertEqual(self._kos([self._derle(td, "s", self.SISTEM, *hedef)], self.SISTEM, girdi), y)
            for satir, ileti in self.SISTEM_TUZAKLARI:
                kod = f"# kip: sistem\n{satir}  # \x00\n"
                y = self._kos([sys.executable, ANA, "p.bal"], kod)
                self.assertEqual(y[0], 1)
                self.assertIn(f"\n  {ileti}", y[2].decode("utf-8"))
                for hedef in hedefler:
                    with self.subTest(hedef=hedef, satir=satir):
                        self.assertEqual(self._kos([self._derle(td, "t", kod, *hedef)], kod), y)



class TestYuklenenDosyaninHatasiDerleme(unittest.TestCase):
    """'kullan' ile yüklenen dosyadaki derleme anı hatası o dosyanın yolu ve satırıyla bildirilir (derleyici dosyaları tek
    programda birleştirir; satır eskiden ana programınmış gibi yazılıyordu). Ana programdaki hatanın biçimi değişmez."""
    KESIN = "# açıklama\nişlev k(a)\n    döndür [0] * 3\n"
    CARPMA = "'dizi' ile 'sayı' çarpılamaz."
    # ad: (ana program, yüklenen dosyalar, hatanın dosyası (None: ana program), satırı, ileti; "<K>" klasör)
    PROGRAMLAR = {
        "işlevde": ('kullan "kovan"\n\n\n\nyaz(k(1))\n', {"kovan.bal": KESIN}, "kovan.bal", 3, CARPMA),
        "takma adla": ('kullan "kovan" m olarak\n\n\n\nyaz(m.k(1))\n', {"kovan.bal": KESIN}, "kovan.bal", 3, CARPMA),
        "alt klasörde": ('kullan "alt/kovan"\nyaz(k(1))\n', {"alt/kovan.bal": KESIN}, "alt/kovan.bal", 3, CARPMA),
        "iç içe": ('kullan "kovan"\nyaz(1)\n', {"kovan.bal": '# a\nkullan "ic"\n', "ic.bal": "\n\n\nx = [0] * 3\n"}, "ic.bal", 4, CARPMA),
        "üst düzeyde": ('kullan "kovan"\nyaz(1)\n', {"kovan.bal": "\n\ns = hatalı_mı(5)\n"}, "kovan.bal", 3,
                        "'hatalı_mı' işlevi derlemede henüz desteklenmiyor"),
        "çok satırlı biçimli metinde": ('kullan "kovan"\nyaz(k(1))\n', {
            "kovan.bal": 'işlev k(a)\n    döndür """x\n  {a}\n  {[0] * 3} y"""\n'}, "kovan.bal", 4, CARPMA),
        "döngüsel yükleme": ('kullan "kovan"\n', {"kovan.bal": '\nkullan "ic"\n', "ic.bal": '\n\n\nkullan "kovan"\n'}, "ic.bal", 4, None),
        # Birleşik programdaki iç adlar ('__pmod_1__x') iletide görünmez
        "tür değişimi": ('kullan "kovan"\nyaz(k())\n', {"kovan.bal": 'işlev k()\n    x = 1\n    yaz(x)\n    x = ' + DERIN_LISTE + "\n    döndür x\n"},
                         "kovan.bal", 4, f"'x' önce tam (Satır 2), sonra {DERIN_LISTE_TURU} oluyor"),
        # Hata ana programda: yalnız satır yazılır
        "ana programda": ('kullan "kovan"\n\nyaz([0] * k(1))\n', {"kovan.bal": "işlev k(a) = a\n"}, None, 3, CARPMA),
        "ana programın kısa işlevinde": ('kullan "kovan"\n\nyaz(k([1], x => hatalı_mı(x)))\n', {
            "kovan.bal": "işlev k(l, f)\n    döndür l.eşle(f)\n"}, None, 3, "'hatalı_mı' işlevi derlemede henüz desteklenmiyor"),
        "modülün değişkenini çağırma": ('kullan "kovan" k olarak\nyaz(k.sayaç(1))\n', {"kovan.bal": "sayaç = 5\n"}, None, 2,
                                        "'sayaç' bir işlev değildir (sayı türünde)."),
        # Çevrilemeyen satırdan önce bulunamayan kovan varsa o söylenir: ondan gelen adlar bilinmiyor
        "bulunamayan kovan": ('yaz(1)\nkullan "yok_kovan" y olarak\nyaz(y.toplam([1, 2]), hatalı_mı(5))\n', {}, None, 2,
                              "'yok_kovan' kovanı (modülü) bulunamadı."),
        "yüklenen dosyanın bulunamayan kovanı": ('kullan "kovan" k olarak\nyaz(k.f(1))\n', {
            "kovan.bal": 'a = 1\nkullan "yok_kovan"\nm = hatalı_mı(5)\nişlev f(x)\n    döndür x\n'}, "kovan.bal", 2,
            "'yok_kovan' kovanı (modülü) bulunamadı."),
        "bulunamayan kovanı olan kovan": ('yaz(1)\nkullan "kovan"\nyaz(hatalı_mı(5))\n', {"kovan.bal": 'kullan "yok_kovan" y olarak\n'}, None, 2,
                                          "'kovan' kovanı yüklenemiyor (kovan.bal - Satır 1): 'yok_kovan' kovanı (modülü) bulunamadı."),
        "iki dosyada tür değişimi": ('kullan "kovan"\nb = Kutu()\n\nb.x = ' + DERIN_LISTE + "\n", {"kovan.bal": "\nkalıp Kutu:\n    x = 0\n"}, None, 4,
                                     f"'x' önce tam (<K>/kovan.bal - Satır 3), sonra {DERIN_LISTE_TURU} oluyor"),
        # Sözcük, kip ve sözdizimi hataları (kaynak satırıyla)
        "geçersiz kip": ('kullan "kovan"\n', {"kovan.bal": "# kip: uçan\nx = 1\n"}, "kovan.bal", 1, None),
        "sözdizimi": ('kullan "kovan"\n', {"kovan.bal": "\nx = = 1\n"}, "kovan.bal", 2, None),
    }

    @staticmethod
    def _yaz(td, dosyalar):
        for ad, icerik in dosyalar.items():
            os.makedirs(os.path.dirname(os.path.join(td, ad)), exist_ok=True)
            with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                f.write(icerik)

    def test_egitim_kipi(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.hata import PetekHatasi
        from petek.tur_cikarimi import TurCikarimHatasi
        for ad, (ana, dosyalar, dosya, satir, ileti) in self.PROGRAMLAR.items():
            with self.subTest(program=ad), tempfile.TemporaryDirectory(prefix="petek_modul_hata_") as td:
                self._yaz(td, dosyalar)
                with self.assertRaises((TurCikarimHatasi, PetekHatasi)) as yakalanan:
                    c_uret_egitim_ayrintili(ana, dosya_adi=os.path.join(td, "ana.bal"))
                h, metin = yakalanan.exception, None
                self.assertEqual(h.satir, satir)
                if ileti is not None:
                    self.assertEqual(h.mesaj.replace(td, "<K>"), ileti)
                if isinstance(h, TurCikarimHatasi):
                    self.assertEqual(h.dosya_adi, os.path.join(td, dosya) if dosya else None)
                    yer = f"({td}/{dosya} - Satır {satir})" if dosya else f"(Satır {satir})"
                    metin = h.bicimlendir().split("\n")[0]
                    self.assertEqual(metin, f"Bu programda hata var {yer}: {h.mesaj}" if h.kesin else
                                     f"Bu program henüz derlenemiyor: {h.mesaj} {yer}")
                else:
                    metin = h.bicimlendir(renkli=False)
                    self.assertIn(f"] {td}/{dosya} - Satır {satir}", metin)
                    self.assertIn(f"\n  {satir} | {dosyalar[dosya].splitlines()[satir - 1]}\n", metin)

    def test_komut_satiri(self):
        with tempfile.TemporaryDirectory(prefix="petek_modul_hata_") as td:
            self._yaz(td, {"ana.bal": 'kullan "kovan"\nyaz(k(1))\n', "kovan.bal": self.KESIN})
            r = subprocess.run([sys.executable, ANA, "derle", "ana.bal"], cwd=td, capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, r.stdout), (1, ""))
            self.assertRegex(r.stderr, rf"^Bu programda hata var \(.*/kovan\.bal - Satır 3\): {re.escape(self.CARPMA)}\nİpucu: ")

    ADIMLI = "    değişken t: tam32 = 0\n    1 .. 9 adım 2 arası her i için\n        t += a\n    döndür t\n"
    ISLEV = "açık işlev k(a: tam32) tam32 döndürür\n"
    SISTEM = {  # ad: (yüklenen dosyalar, hatanın dosyası, satırı)
        "üretim reddi (işlevde)": ({"kovan.bal": "# kip: sistem\n\n" + ISLEV + ADIMLI}, "kovan.bal", 5),
        "üretim reddi (iç içe)": ({"kovan.bal": '# kip: sistem\nkullan "ic" olarak n\n\n' + ISLEV + "    döndür n.k(a)\n",
                                   "ic.bal": "# kip: sistem\n\n\n\n\n" + ISLEV + ADIMLI}, "ic.bal", 8),
        "denetim": ({"kovan.bal": "# kip: sistem\n\n" + ISLEV + '    döndür "x"\n'}, "kovan.bal", 4),
        "geçersiz kip": ({"kovan.bal": "# kip: uçan\n\n" + ISLEV + "    döndür a\n"}, "kovan.bal", 1),
    }

    def test_sistem_kipi(self):
        """Sistem kipinde C ve Assembly üretiminin reddi de yüklenen dosyayı ve onun kaynak satırını gösterir."""
        hedefler = [()] + ([("--asm",)] if sys.platform.startswith("linux") and os.uname().machine == "x86_64" else [])
        for ad, (dosyalar, dosya, satir) in self.SISTEM.items():
            with tempfile.TemporaryDirectory(prefix="petek_modul_hata_") as td:
                self._yaz(td, {**dosyalar, "ana.bal": '# kip: sistem\nkullan "kovan" olarak m\n' + "# ana program\n" * 9 + "yazdır(m.k(1))\n"})
                for hedef in hedefler:
                    with self.subTest(program=ad, hedef=hedef):
                        r = subprocess.run([sys.executable, ANA, "derle", *hedef, "ana.bal"], cwd=td, capture_output=True, text=True, timeout=60)
                        self.assertEqual(r.returncode, 1)
                        self.assertRegex(r.stderr, rf"\] \S*/{re.escape(dosya)} - Satır {satir}\b")
                        self.assertIn(f"\n  {satir} | {dosyalar[dosya].splitlines()[satir - 1]}\n", r.stderr)


# Dosyalar ve ana programlar: yüklenen dosyanın üst düzeyi, işlevleri ve ondan gelen adları kullanan ana program
KOVAN_KODU_DOSYALARI = {
    "coklu.bal": '''a, b = 1, 2
a, b = b, a
değişken c, d = a + 1, "d"
sabit E, F = 5, 6
l = [1, 2, 3]
l[0], l[2] = l[2], l[0]
x, y, z = l
eğer a == 2 ise
    p, q = "p", "q"
değilse
    q, p = "p", "q"
işlev topla(m, n) = m + n
işlev g()
    s, t = topla(a, b), E
    a, u = 10, {E, F, topla(E, 1)}
    değişken b, v = 20, 30
    döndür [s, t, a, uzunluk(u), b, v]
yaz(a, b, c, d, E, F, l, x, y, z, p, q, g(), a, b)
''',
    "yakalama.bal": '''h = "dıştaki"
işlev e() = 7
dene
    dene
        hata_fırlat("iç")
    yakala h
        yaz(h)
        hata_fırlat("dış {h}")
yakala h
    h, k = h + "!", 3
    yaz(h, k)
dene
    hata_fırlat("x")
yakala e
    her n içinde [1, 2]
        dene
            hata_fırlat("{e}{n}")
        yakala i
            yaz(e, i)
işlev f()
    dene
        hata_fırlat("f")
    yakala h
        döndür h
yaz(h, k, e(), f())
''',
    "secim.bal": '''ALT, UST = 1, 5
işlev iki(n) = n * 2
işlev sınıf(n)
    n değerine göre
        ALT .. UST ise döndür "arada"
        iki(UST), 20 ise döndür "belirli"
        değilse döndür "başka"
işlev değer(n)
    r = n değerine göre
        ALT ise iki(UST)
        değilse iki(n) değerine göre
            8 ise "sekiz".uzunluk()
            değilse -1
    döndür r
UST değerine göre
    2 .. iki(3) ise yaz("içinde")
    değilse yaz("dışında")
ad = iki(ALT) değerine göre
    1, 2 ise "az"
    değilse "çok"
küme1 = {ALT, UST, iki(ALT), 1}
yaz(sınıf(3), sınıf(10), sınıf(9), değer(1), değer(4), değer(5), ad, uzunluk(küme1), 5 küme1 içinde, 0 < ALT < UST)
''',
    "donguler.bal": '''her i içinde ["q", "w"]
    yaz(i)
her i içinde [6]
    yaz(i * 3)
her k, v içinde {"a": 1}
    yaz(k, v)
her v, k içinde ["s"]
    yaz(k, v)
dene
    hata_fırlat("x")
yakala h
    her j içinde [h]
        yaz(j)
    her j içinde [1.5]
        yaz(j, h)
''',
    "ust.bal": 'kullan "secim"\na, b = iki(ALT), UST\nişlev h(l)\n    l.ekle(iki(b))\nkalıp Nokta:\n    x = 1\n    işlev kat(n) = bu.x * n\n',
}
KOVAN_KODU_PROGRAMLARI = [
    *((ad.split(".")[0] + "_yukle", f'kullan "{ad}"\n', "ayni") for ad in ("coklu.bal", "yakalama.bal", "secim.bal", "donguler.bal")),
    ("takma_adla", 'kullan "coklu" m olarak\nyaz(m.a, m.b, m.E, m.x, m.p, m.l)\nm.a, b = 7, m.topla(m.b, 1)\nyaz(m.a, b, m.g())\n', "ayni"),
    ("ciplak", '''kullan "secim"
a, b = iki(2), UST
ALT, UST = UST, ALT
yaz(a, b, ALT, UST, sınıf(3), secim.UST)
işlev f(n)
    değişken iki, k = 4, {n, ALT, UST}
    döndür iki + uzunluk(k)
yaz(f(9), iki(4))
iki(a) değerine göre
    UST .. ALT ise yaz("arada")
    secim.iki(4), 9 ise yaz("belirli")
    değilse yaz("başka")
r = ALT değerine göre
    5 ise iki(ALT)
    değilse 0
yaz(r)
dene
    hata_fırlat("x")
yakala iki
    yaz(iki)
yaz(iki(1))
''', "ayni"),
    ("gecisli", '''kullan "ust" u olarak
l = [u.a]
u.h(l)ıp
p, q = u.Nokta(3), u.Nokta()
yaz(l, u.b, p.kat(2), q.x, u.sınıf(20), u.secim.ALT)
''', "ayni"),
    ("yakala_blogunda", '''dene
    hata_fırlat("x")
yakala h
    kullan "secim" s olarak
    yaz(h, s.ALT)
yaz(s.iki(4))
''', "ayni"),
    ("olmayan_oge", 'kullan "yakalama" y olarak\nyaz(y.h)\nyaz(y.i)\n', "ayni"),
    ("bloktan_sonra", 'kullan "donguler"\nyaz(h)\n', "ayni"),
    ("sabite_atama", 'kullan "coklu"\nE, y = 1, 2\n', "ayni"),
]


class TestYuklenenDosyaninKoduDerleme(unittest.TestCase):
    """'kullan' ile yüklenen dosyanın kodu ve ondan gelen adları kullanan program, derlenince de yorumlayıcıdaki gibi
    çalışır (derleyici dosyaları adlarını önekleyerek tek programda birleştirir; çoklu atama, 'yakala h', seçim ve küme
    eskiden 'tanımlanmamış' hatasıyla duruyordu). Tek dosyada reddedilen kod yüklenen dosyada da aynı iletiyle reddedilir."""

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yorumlayici_ile_ayni(self):
        with tempfile.TemporaryDirectory(prefix="petek_kovan_kodu_") as td:
            for ad, kod in KOVAN_KODU_DOSYALARI.items():
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            sonuclar = _vakalari_isle(td, KOVAN_KODU_PROGRAMLARI)
        for ad, _beklenen, yorum, kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, yorum)
        ciktilar = {ad: yorum for ad, _b, yorum, _k in sonuclar}
        self.assertEqual(ciktilar["coklu_yukle"], (0, "2 1 3 d 5 6 [3, 2, 1] 3 2 1 p q [3, 5, 10, 2, 20, 30] 10 1"))
        self.assertEqual(ciktilar["yakalama_yukle"], (0, "iç\ndış iç! 3\nx x1\nx x2\ndıştaki 3 7 f"))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yuklenmemis_dosya(self):
        """Dosyası yüklenmemiş ad (kullan 'dene' içinde yarıda kaldı ya da daha sonra yazıldı) yorumlayıcıda tanımsızdır:
        derlenmiş program da aynı iletiyle durur. Eskiden 5.artır(), y.k.artır(1), y.artır(1), 1.artır_daş(1) sessizce
        çalışıyor, ileti kimi yerde adın kendisini öneriyordu."""
        arac = ("sabit A = 4\nB = [1]\nişlev artır(n) = n + 1\nişlev fazla(n, m = [2]) = n + m\nişlev ekle_yaz(l)\n"
                "    l.ekle(9)\n    döndür l\nkalıp Nokta:\n    x = 1\n    işlev kat(n) = bu.x * n\n")
        yarim = ('dene\n    hata_fırlat("yarıda")\n    kullan "arac" k olarak\nyakala h\n    yaz(h)\n'
                 'dene\n    hata_fırlat("yine")\n    kullan "arac"\nyakala h\n    yaz(h)\n'
                 "işlev g() = k.artır(1)\nişlev g2(n) = n.artır() + artır(n)\nişlev iyi() = 9\n")
        ifadeler = ["y.iyi()", "y.k.artır(1)", "y.k.A", "y.k.Nokta(3).kat(2)", "y.k.Nokta()", "y.artır(1)", "y.Nokta()", "y.g()", "y.g2(1)",
                    "artır(1)", "5.artır()", "[1].fazla()", "[1].fazla([5])", "5 |> artır", "[1, 2].eşle(artır)", "[1, 2].eşle(x => x.artır())",
                    "artır_daş(1, 1)", "1.artır_daş(1)", "Nokta(2).kat(3)", "[7].ekle_yaz()ıp", "ekle_yaz([8])", "[1].ekle_yaz()ince(ekle_yaz)",
                    "arac.artır(3)", "arac.B", "[n.artır() her n için [1, 2]]"]
        ana = ('kullan "yarim" y olarak\ndene\n    hata_fırlat("ana")\n    kullan "arac"\nyakala h\n    yaz(h)\n'
               + "".join(f"dene\n    yaz({i})\nyakala h\n    yaz(h)\n" for i in ifadeler))
        gec = ('işlev g(n) = n.artır() + arac.artır(n) + artır(n)\nişlev s()\n    arac.B = [2]\ndene\n    yaz(g(4))\nyakala h\n    yaz(h)\n'
               'dene\n    yaz(5.artır())\nyakala h\n    yaz(h)\ndene\n    s()\nyakala h\n    yaz(h)\nyaz(uzunluk([1]))\n'
               'kullan "arac"\nkullan "ortu"\nyaz(g(4), 5.artır(), uzunluk([1]), [2].uzunluk())\ns()\nyaz(arac.B)\n')
        yarida_kalan = 'dene\n    kullan "kopan"\nyakala h\n    yaz(h)\nyaz(arac.artır(1))\n'

        def yuklenen(kod):
            return re.sub(r'    hata_fırlat\("(?:yarıda|yine|ana)"\)\n', "", kod)
        vakalar = [("yuklenmemis", ana), ("gec", gec), ("zincir_iletisi", 'kullan "yarim" y olarak\nyaz(1, y.k.artır(1))\n'),
                   ("nokta_iletisi", 'kullan "yarim"\nyaz(1, 5.artır())\n'), ("yarida_kalan", yarida_kalan)]
        with tempfile.TemporaryDirectory(prefix="petek_yuklenmemis_") as td, tempfile.TemporaryDirectory(prefix="petek_yuklenen_") as td2:
            ortak = {"arac.bal": arac, "ortu.bal": "işlev uzunluk(l) = 99\n", "kopan.bal": 'kullan "arac"\nhata_fırlat("koptu")\n'}
            for klasor, dosyalar in ((td, {**ortak, "yarim.bal": yarim}), (td2, {**ortak, "yarim.bal": yuklenen(yarim)})):
                for ad, kod in dosyalar.items():
                    with open(os.path.join(klasor, ad), "w", encoding="utf-8") as f:
                        f.write(kod)
            sonuclar = _vakalari_isle(td, [(ad, kod, "ayni") for ad, kod in vakalar])
            sonuclar += _vakalari_isle(td2, [("yuklenen", yuklenen(ana), "ayni")])
        for ad, _beklenen, yorum, kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, yorum)
        ciktilar = {ad: yorum for ad, _b, yorum, _k in sonuclar}
        self.assertEqual(ciktilar["yuklenmemis"][1].count("Modülde 'k' ögesi bulunamadı."), 4)
        self.assertEqual(ciktilar["yuklenmemis"][1].count("nesnesinde nitelik erişimi yapılamaz."), 9)
        self.assertNotIn("bulunamadı", ciktilar["yuklenen"][1])
        self.assertNotIn("tanımlanmamış", ciktilar["yuklenen"][1])
        self.assertIn("y.k", ciktilar["zincir_iletisi"][1])

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yuklenmemis_dosyada_yerlesik_adli_islev(self):
        """'dene' içinde yüklenen dosya yerleşikle aynı adlı bir işlev getiriyorsa: dosya yüklendiyse yorumlayıcıdaki gibi
        çalışır; yüklenemediyse yorumlayıcı yerleşiği çağırır, derlenmiş program açıkça durur ('dene' de yakalamaz)."""
        baslik = 'dene\n    {}kullan "ortu"\nyakala h\n    yaz(h)\n'
        govdeler = {"duz": "yaz(uzunluk([1]))\n", "nokta": "yaz([1].uzunluk())\n", "deger": "yaz([[1]].eşle(uzunluk))\n",
                    "ortaklik": "yaz(uzunluk_daş([1], [2]))\n", "ortaklik_nokta": "yaz([1].uzunluk_daş([2]))\n",
                    "dene": "dene\n    yaz(uzunluk([1]))\nyakala h\n    yaz(h)\n"}
        with tempfile.TemporaryDirectory(prefix="petek_ortulen_") as td:
            with open(os.path.join(td, "ortu.bal"), "w", encoding="utf-8") as f:
                f.write("işlev uzunluk(l) = 99\n")
            vakalar = [(f"{ad}_{durum}", baslik.format(ek) + g, durum) for ad, g in govdeler.items()
                       for durum, ek in (("yuklu", ""), ("yuklenmemis", 'hata_fırlat("x")\n    '))]
            sonuclar = _vakalari_isle(td, vakalar, kipler=((),))
        for ad, durum, yorum, kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(yorum[0], 0, yorum[1])
                    if durum == "yuklu":
                        self.assertEqual(c, yorum)
                    else:
                        self.assertEqual(c[0], 1)
                        self.assertIn("'uzunluk' işlevini getiren kovan yüklenmedi", c[1])

    @staticmethod
    def _ret(yol, kod):
        """Derleme reddi: (ileti, satır, dosya, ipucu); derlenirse None."""
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.tur_cikarimi import TurCikarimHatasi
        try:
            c_uret_egitim_ayrintili(kod, dosya_adi=yol)
        except TurCikarimHatasi as h:
            return h.mesaj, h.satir, h.dosya_adi, h.ipucu
        return None

    ONCE_KULLANIM = [
        ("islev", "yaz(f(1))\nişlev f(x) = x\n", "'f' işlevini tanımından önce çağırıyorsun.", 1),
        # Başka işlevin ya da çalışmayabilen dalın üzerinden kullanım derlenir: ad çalışırken yorumlayıcıdaki gibi tanımsızdır
        ("islev_uzerinden", "işlev g() = f(1)\nyaz(g())\nişlev f(x) = x\n", None, None),
        ("kalip", "x = 1\nk = K()\nkalıp K:\n    x = 1\n", "'K' kalıbını tanımından önce çağırıyorsun.", 2),
        # Derlenince yerleşik yerine programın kendi işlevi çağrılırdı
        ("yerlesik_adi", "yaz(mutlak(-5))\nişlev mutlak(x) = x\n", "'mutlak' işlevi tanımlandığı satırdan önce kullanılıyor", 1),
        ("ufcs", "yaz(5.f())\nişlev f(x) = x\n", "'f' işlevini tanımından önce çağırıyorsun.", 1),
        ("yoksa_eger", "a = 2\neğer a == 1 ise\n    yaz(1)\nyoksa eğer a == 2 ise\n    yaz(f(1))\nişlev f(x) = x\n", None, None),
        ("secim_dali", 'a = 2\na değerine göre\n    2 ise yaz(f(1))\n    değilse yaz(0)\nişlev f(x) = x\n', None, None),
        ("ortulen_sabit", "yaz(pi)\npi = 5\nyaz(pi)\n", "yerleşik sabit 'pi' gölgelenmeden önce okunuyor", 1),
        # Parametre, küme kurucu değişkeni, alan ve başka nesnenin niteliği aynı adlı işlevi kullanmaz
        ("parametre", "işlev g(f) = f + 1\nyaz(g(1), [f her f için [1]], (f => f)(2))\nişlev f(x) = x\n", None, None),
        ("alan", "kalıp K:\n    f = 1\nk = K()\nyaz(k.f)\nişlev f(x) = x\n", None, None),
    ]

    def test_tek_dosyadaki_gibi_reddedilir(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        vakalar = [(ad, kod, ileti, satir) for ad, kod, ileti, satir in self.ONCE_KULLANIM]
        vakalar += [(ad, kod, ..., None) for ad, kod, _b in DONGU_AYIRMA_VAKALARI + BELKI_UFCS_VAKALARI]
        ret_sayisi = 0
        with tempfile.TemporaryDirectory(prefix="petek_kovan_ret_") as td:
            ana, kovan = os.path.join(td, "ana.bal"), os.path.join(td, "kovan.bal")
            with open(os.path.join(td, "bos.bal"), "w", encoding="utf-8") as f:
                f.write("# boş\n")
            for ad, kod, ileti, satir in vakalar:
                with self.subTest(ad):
                    with open(kovan, "w", encoding="utf-8") as f:
                        f.write(kod)
                    tek = self._ret(ana, kod)
                    if ileti is None:
                        self.assertIsNone(tek)
                    elif ileti is not ...:
                        self.assertIn(ileti, tek[0])
                        self.assertEqual(tek[1:3], (satir, None))
                    # Aynı kod yüklenen dosyada ve başka bir dosyayı yükleyen ana programda (satırlar bir kayar)
                    yuklenen = self._ret(ana, 'kullan "kovan"\n')
                    kullanan = self._ret(ana, 'kullan "bos"\n' + kod)
                    if tek is None:
                        self.assertIsNone(yuklenen)
                        self.assertIsNone(kullanan)
                        continue
                    ret_sayisi += 1
                    self.assertEqual(yuklenen, (tek[0], tek[1], kovan, tek[3]))
                    self.assertEqual((kullanan[1], kullanan[2], kullanan[3]), (tek[1] + 1, None, tek[3]))
                    self.assertEqual(kullanan[0], re.sub(r"Satır (\d+)", lambda m: f"Satır {int(m[1]) + 1}", tek[0]))
        self.assertGreater(ret_sayisi, len(self.ONCE_KULLANIM))

    def test_kovana_ozgu_retler(self):
        """Yorumlayıcıda çalışan ama birleşik programda karşılığı olmayan kullanımlar sessizce değişmez, reddedilir."""
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        yakala = 'dene\n    hata_fırlat("x")\nyakala h\n    {}\n    yaz(h)\n'
        vakalar = [
            ("yakala bloğunda aynı adlı takma ad", yakala.format('kullan "kovan" h olarak'), "aynı adlı yeni bir modül adı bildiriliyor"),
            ("yakala bloğunda aynı adlı öge", yakala.format('kullan "kovan"'), "hata değişkeniyle aynı adlı bir öge aktarıyor"),
            ("yakala bloğunda aynı adlı dosya", yakala.format('kullan "h"'), "aynı adlı yeni bir modül adı bildiriliyor"),
            ("kovanın işlevini blokta yeniden tanımlama", 'kullan "kovan"\ndene\n    işlev f(x) = x\nyakala e\n    yaz(e)\nyaz(f(3))\n', "'f' adı hem modülden aktarılıyor"),
            ("döngü içinde kalıp", 'kullan "kovan" m olarak\nher i içinde [1]\n    kalıp K:\n        x = 1\n', "döngünün içinde tanımlanan kalıp"),
            ("akış ekinin döndürdüğü modül", 'kullan "kovan" m olarak\ny = m.f(5)ıp\n', "modül nesnesi değer olarak kullanılamaz"),
            # 'kullan'dan önce yerleşik, sonra kovanın işlevi çağrılırdı
            ("yerleşik adlı işlev, önce", 'işlev g(l) = uzunluk(l)\nyaz(g([1]))\nkullan "ortu"\n', "'kullan' satırından önce kullanılıyor"),
            ("yerleşik adlı işlev, önce nokta", 'yaz([1].uzunluk())\nkullan "ortu"\n', "'kullan' satırından önce kullanılıyor"),
        ]
        with tempfile.TemporaryDirectory(prefix="petek_kovan_ret_") as td:
            for ad, kod in (("kovan.bal", "h = 3\nişlev f(x) = x + 1\n"), ("h.bal", "x = 1\n"), ("ortu.bal", "işlev uzunluk(l) = 99\n")):
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            ana = os.path.join(td, "ana.bal")
            for ad, kod, ileti in vakalar:
                with self.subTest(ad):
                    self.assertIn(ileti, self._ret(ana, kod)[0])
            # Yüklenen dosya programın işlevlerini çağıramaz: başta art arda yazılan 'kullan'lar çalışma anı denetimi istemez
            from petek.c_arka_uc import c_uret_egitim_ayrintili
            govde = 'işlev g(n) = n.f() + uzunluk([n])\nyaz(g(1), kovan.f(2))\n'
            self.assertNotIn("u005fhazir", c_uret_egitim_ayrintili('kullan "ortu"\nkullan "kovan"\n' + govde, dosya_adi=ana)[0])
            self.assertIn("u005fhazir", c_uret_egitim_ayrintili('yaz(1)\nkullan "ortu"\nkullan "kovan"\n' + govde, dosya_adi=ana)[0])


class TestAyniAdiGetirenKovanlarDerleme(unittest.TestCase):
    """Aynı adı birden çok 'kullan' getirirse sonra yüklenen geçerlidir; derlenince de yorumlayıcıdaki gibi (2026-12-23).
    Eskiden iki kovanın ortak bir kovanı kullanması bile derlemeyi "'ikile' adı hem modülden aktarılıyor hem başka bir
    tanımda kullanılıyor" iletisiyle durduruyordu."""

    IKI = 'kullan "k0"\nkullan "k1"\n'
    ORTAK_DOSYALAR = {
        "ortak.bal": '''SAYAÇ = 0
LİSTE = [1, 2]
sabit EK = 10
işlev artır(n)
    SAYAÇ += n
    döndür SAYAÇ
işlev ikile(x) = x * 2
işlev böl(x)
    döndür 8 / x
kalıp Nokta:
    x = 0
    y = 0
    işlev uzak(o) = mutlak(bu.x - o.x) + mutlak(bu.y - o.y)
MERKEZ = Nokta(5, 5)
''',
        "k0.bal": 'kullan "ortak"\nişlev say0() = artır(1)\nişlev nokta0(a) = Nokta(a, 0)\nişlev f0(x) = x.ikile() + EK\n',
        "k1.bal": 'kullan "ortak"\nişlev say1() = artır(100)\nişlev nokta1(a) = Nokta(a, 1)\nişlev f1(x) = ikile(x) - EK\n',
        "t0.bal": 'kullan "ortak" o olarak\nişlev tsay0() = o.artır(1)\nişlev tnokta0(a) = o.Nokta(a, 0)\n',
        "t1.bal": 'kullan "ortak" o olarak\nişlev tsay1() = o.artır(100)\nişlev tnokta1(a) = o.Nokta(a, 1)\n',
        "u0.bal": IKI + "işlev g0(x) = f0(x) + f1(x) + artır(1)\n",
        "u1.bal": 'kullan "k1"\nkullan "k0"\nU = say0() + say1() + artır(1)\nişlev g1(x) = f0(x) + f1(x) + artır(1)\n',
    }
    # Her 'kullan' ortak kovanı baştan yükler: sayaçlar, listeler ve kalıplar ayrıdır; yalın adlar son yüklenendir
    ORTAK_PROGRAMLAR = [
        ("yalin", '''işlev önce(n) = ikile(n) + n.ikile() + artır(1)
kullan "k0"
işlev arada(n) = ortak.ikile(n)
kalıp Z:
    n = ikile(5)
kullan "k1"
yaz(say0(), say0(), say1(), artır(5), k1.artır(5), k0.artır(5), ortak.artır(1), önce(1), arada(4), Z().n)
yaz(f0(1), f1(1), ikile(5), 5.ikile(), ikile_daş(3, 3), ikile_daş(3, 4), k0.ikile(6))
yaz(SAYAÇ, ortak.SAYAÇ, k0.SAYAÇ, k1.SAYAÇ, EK, ortak.EK)
SAYAÇ = 50
k0.ortak.SAYAÇ = 3
LİSTE.ekle(9)
yaz(artır(1), SAYAÇ, k0.ortak.SAYAÇ, ortak.SAYAÇ, LİSTE, k0.LİSTE, k1.LİSTE, ortak.LİSTE)
a = Nokta(1, 2)
yaz(a.uzak(nokta1(5)), nokta0(1).uzak(k0.Nokta(4, 4)), nokta0(2).uzak(a), a, tür(nokta0(1)))
MERKEZ.x = 6
yaz(MERKEZ.x, k1.MERKEZ.x, k0.MERKEZ.x, ortak.MERKEZ.uzak(nokta1(5)))
MERKEZ = nokta1(9)
yaz(MERKEZ, k1.MERKEZ)
işlev x2(n) = n.x * 2
yaz(x2(nokta0(3)), x2(nokta1(4)), [Nokta(7, 7), nokta1(8)][1].x)
f = x => ikile(x) + artır(1)
işlev gölge(ikile) = ikile + 1
yaz(f(1), f(2), eşle([1, 2], ikile), eşle([3], x => ortak.ikile(x)), gölge(1))
yaz(böl(4))
yaz(k0.böl(0))
'''),
        ("takma", '''kullan "t0"
kullan "t1"
işlev h(n) = o.ikile(n) + o.artır(1)
işlev ata(k)
    o.SAYAÇ = k
    t0.o.SAYAÇ = k + 1
yaz(tsay0(), tsay0(), tsay1(), o.artır(1), h(1), t0.o.artır(1), t1.o.artır(1))
ata(40)
yaz(o.SAYAÇ, o.artır(1), t0.o.SAYAÇ, t1.o.SAYAÇ)
yaz(tnokta0(1).uzak(tnokta1(5)), o.Nokta(1, 1).uzak(tnokta0(3)))
yaz(o.olmayan)
'''),
        ("karisik", '''kullan "k0"
kullan "ortak"
kullan "t1"
kullan "k1" b olarak
kullan "ortak" z olarak
yaz(artır(1), say0(), tsay1(), b.say1(), z.artır(5), o.artır(1), b.ortak.artır(1), b.artır(1), ortak.artır(1))
yaz(SAYAÇ, z.SAYAÇ, b.SAYAÇ)
'''),
        ("iki_kez", '''yaz("başla")
kullan "ortak" m olarak
kullan "ortak" m olarak
kullan "ortak"
kullan "ortak"
yaz(m.artır(1), artır(5), ortak.artır(1), m.SAYAÇ, SAYAÇ, ortak.SAYAÇ, m.ikile(3), MERKEZ.x)
'''),
        ("derin", '''kullan "u0"
kullan "u1"
yaz(U, g0(1), g1(1), ikile(1), say0(), say1(), artır(1))
yaz(u0.artır(1), u1.k0.artır(1), u0.k1.ortak.artır(1), u0.ortak.artır(1), k1.artır(1), ortak.artır(1), MERKEZ.x)
'''),
        ("gec", '''işlev h(n) = ikile(n) + ortak.artır(1)
işlev h2(n) = n.ikile()
işlev h3(n) = Nokta(n, n).x
dene
    yaz(h(1))
yakala e
    yaz(e)
dene
    yaz(h2(1))
yakala e
    yaz(e)
dene
    yaz(h3(1))
yakala e
    yaz(e)
''' + IKI + "yaz(h(1), h2(1), h3(1), say0(), say1(), artır(1))\n"),
        ("dene_icinde", '''dene
    kullan "u0"
yakala h
    yaz(h)
yaz(g0(1), ikile(1), artır(1), ortak.artır(1), k0.artır(1))
'''),
        ("dene_icinde_kopan", '''dene
    hata_fırlat("koptu")
    kullan "u0"
yakala h
    yaz(h)
dene
    yaz(ikile(1))
yakala h
    yaz(h)
yaz(1.ikile())
'''),
    ]
    AYRI_DOSYALAR = {
        "a.bal": '''işlev selam(x) = "a{x}"
işlev yalnız_a() = 1
işlev uzunluk(l) = 100
işlev topla2(x) = x
D = 1
T = [1]
N = 5
kalıp Kutu:
    x = 0
    işlev ad() = "a"
işlev değişkene(x) = x
işlevE = 3
işlev kalıba(x) = x
kalıp işleve:
    x = 0
işlev araç(x) = x
b = 7
''',
        "b.bal": '''işlev selam(x) = "b{x}"
işlev yalnız_b() = 2
işlev uzunluk(l) = 200
işlev topla2(x, y) = x + y
D = 2
T = "iki"
kalıp Kutu:
    x = 0
    işlev ad() = "b"
değişkene = 4
işlev işlevE(x) = x * 3
kalıp kalıba:
    x = 0
işlev işleve(x) = -x
işlev a(x) = x
''',
        "araç.bal": "işlev f(x) = x * 3\nişlev selam(x) = 0\n",
        "içeren.bal": 'kullan "a"\nkullan "b"\nişlev iç(x) = selam(x) + x.selam() + metin(uzunluk([])) + T\n',
        "ç1.bal": "X = 1\nişlev f1() = X\n",
        "ç2.bal": "X = 2\nişlev f2() = X\n",
    }
    AYRI_PROGRAMLAR = [
        ("ab", '''işlev h(x) = selam(x) + x.selam()
işlev u(l) = uzunluk(l) + l.uzunluk()
kullan "a"
kullan "b"
yaz(selam(1), b.selam(1), 5.selam(), h(2), eşle([1, 2], selam), selam_daş(1, 1), yalnız_a(), yalnız_b())
yaz(uzunluk([1]), [1].uzunluk(), u([1]), b.uzunluk([1]), topla2(1, 2), D, N, Kutu(1).ad(), b.Kutu(1).ad())
yaz(değişkene + 1, işlevE(2), 2.işlevE(), kalıba(6).x, işleve(7), a(8), 8.a(), b.değişkene, T, b.T)
T = "üç"
yaz(T, b.T)
'''),
        ("ba", '''kullan "b"
kullan "a"
yaz(selam(1), a.selam(1), 5.selam(), uzunluk([1]), [1].uzunluk(), topla2(1), D, T[0], Kutu(1).ad())
yaz(değişkene(1), 1.değişkene(), işlevE + 1, kalıba(6), işleve(7).x, b + 1, a.D)
yaz(topla2(1, 2))
'''),
        ("kovan_adi", 'kullan "a"\nkullan "araç"\nyaz(araç.f(2), selam(1), a.selam(1), a.araç(5))\n'),
        ("kovan_adi_ters", 'kullan "araç"\nkullan "a"\nyaz(araç(2), 2.araç(), f(2), selam(1))\n'),
        ("takma_ad", '''kullan "a" m olarak
kullan "b" m olarak
kullan "araç" selam olarak
yaz(m.selam(1), m.D, selam.f(2))
yaz(m.yalnız_a())
'''),
        ("modul_disi", 'kullan "a" m olarak\nişlev dış(x) = 1\nm.dış() olmazsa h => yaz(h)\ndene\n    yaz(m.toplam([1]))\nyakala h\n    yaz(h)\n'
                       'işlev f(toplam)\n    döndür m.toplam([2])\ndene\n    yaz(f(3))\nyakala h\n    yaz(h)\nyaz(m.en_büyük([1]))\n'),
        ("uc_kez", 'kullan "a"\nkullan "b"\nkullan "a"\nyaz(selam(1), a.selam(2), değişkene(1), T, b)\n'),
        ("kovan_icinde", 'kullan "içeren"\nkullan "a"\nyaz(selam(1), iç(2), içeren.selam(3), içeren.b.selam(4), içeren.T, T, D)\n'),
        # Aralarında çalışan satır olsa da ortak adı olmayan kovanlar ve aynı türden değişkenler derlenir
        ("ara", 'kullan "ç1"\nyaz(X, f1())\nkullan "ç2"\nyaz(X, f1(), f2())\n'),
    ]

    def _ayni(self, dosyalar, programlar):
        with tempfile.TemporaryDirectory(prefix="petek_ayni_ad_") as td:
            for ad, kod in dosyalar.items():
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            sonuclar = _vakalari_isle(td, [(ad, kod, "ayni") for ad, kod in programlar])
        for ad, _beklenen, yorum, kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, yorum)
        return {ad: yorum for ad, _b, yorum, _k in sonuclar}

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_ortak_kovan(self):
        ciktilar = self._ayni(self.ORTAK_DOSYALAR, self.ORTAK_PROGRAMLAR)
        self.assertEqual(ciktilar["yalin"][1].splitlines()[0], "1 2 102 107 112 117 118 123 8 10")
        self.assertRegex(ciktilar["yalin"][1], r"ortak\.bal - Satır 9, Sütun 14\n  Sıfıra bölme hatası")
        self.assertEqual(ciktilar["karisik"], (0, "1 2 102 202 207 208 209 210 211\n0 211 0"))
        self.assertEqual(ciktilar["derin"], (0, "204 107 108 2 105 205 206\n207 208 209 210 211 212 5"))
        self.assertIn("'ikile' adında bir değişken veya işlev tanımlanmamış.", ciktilar["gec"][1])

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_sonra_yuklenen_gecerli(self):
        ciktilar = self._ayni(self.AYRI_DOSYALAR, self.AYRI_PROGRAMLAR)
        self.assertEqual(ciktilar["ab"][1].splitlines()[0], 'b1 b1 b5 b2b2 ["b1", "b2"] doğru 1 2')
        self.assertEqual(ciktilar["ba"][1].splitlines()[0], "a1 a1 a5 100 100 1 1 1 a")
        self.assertIn("Modülde 'yalnız_a' ögesi bulunamadı.", ciktilar["takma_ad"][1])
        self.assertEqual(ciktilar["modul_disi"][1].splitlines()[:3],
                         ["Modülde 'dış' ögesi bulunamadı.", "Modülde 'toplam' ögesi bulunamadı.", "Modülde 'toplam' ögesi bulunamadı."])
        self.assertIn("'en_büyük' modülün dışında tanımlı: başına modülün adını yazma, en_büyük(...).", ciktilar["modul_disi"][1])

    def test_retler(self):
        """Adın hangi kovandan geleceği çalışma anında belli oluyorsa ya da ad programın kendi tanımıyla çakışıyorsa
        program sessizce değişmez, satırıyla reddedilir; yüklenen dosyada da öyle."""
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        ara = "'{}' adını birden çok 'kullan' getiriyor, aralarında da çalışan bir satır ya da 'dene' var"
        kosullu = "'selam' adı bu 'kullan'dan önce de tanımlı, yüklenen kovan ona yalnızca kimi durumda değer veriyor"
        cakisma = "'selam' adı hem modülden aktarılıyor hem başka bir tanımda kullanılıyor"
        vakalar = [
            ("çalışan satır", 'kullan "a"\nSINIR = 10\nkullan "b"\nyaz(selam(SINIR))\n', ara.format("selam"), 3),
            ("işlev iki kez kullanıyor", 'işlev h() = selam(1)\nkullan "a"\nyaz(h())\nkullan "b"\nyaz(h())\n', ara.format("selam"), 4),
            ("takma ad", 'kullan "a" m olarak\nyaz(m.selam(1))\nkullan "b" m olarak\nyaz(m.selam(1))\n', ara.format("m"), 3),
            ("dene, ikisi de içinde", 'dene\n    kullan "a"\n    kullan "b"\nyakala h\n    yaz(h)\n', ara.format("selam"), 3),
            ("dene, ikincisi içinde", 'kullan "a"\ndene\n    kullan "b"\nyakala h\n    yaz(h)\n', ara.format("selam"), 3),
            ("dene, ilki içinde", 'dene\n    kullan "a"\nyakala h\n    yaz(h)\nkullan "b"\n', ara.format("selam"), 5),
            ("yakalada yedek kovan", 'dene\n    kullan "a"\nyakala h\n    kullan "b"\n', ara.format("selam"), 4),
            ("değişken, sonra işlev", 'kullan "d"\nyaz(selam)\nkullan "a"\n', ara.format("selam"), 3),
            ("işlev, sonra değişken", 'kullan "a"\nyaz(1)\nkullan "d"\n', ara.format("selam"), 3),
            ("işlev, sonra koşullu", 'kullan "a"\nkullan "k"\nyaz(1)\n', kosullu, 2),
            ("değişken, sonra koşullu", 'kullan "d"\nkullan "k"\nselam += 1\n', kosullu, 2),
            ("kovan adı, sonra koşullu", 'kullan "a" selam olarak\nkullan "k"\n', kosullu, 2),
            # Derlenmiş program 9 yazıyordu, yorumlayıcı kovanın verdiği değeri
            ("kendi değişkeni, sonra koşullu", 'selam = 9\nkullan "k"\nyaz(selam)\n', kosullu, 2),
            ("kendi döngüsü, sonra koşullu", 'her selam içinde [1]\n    yaz(selam)\nkullan "k"\n', kosullu, 3),
            ("kendi işlevi, sonra koşullu", 'işlev selam(x) = x\nkullan "k"\nyaz(selam(1))\n', kosullu, 2),
            ("dene içinde, sonra koşullu", 'dene\n    selam = 9\n    kullan "k"\nyakala h\n    yaz(h)\n', kosullu, 3),
            ("kendi işlevi", 'kullan "a"\nkullan "b"\nişlev selam(x) = x\n', cakisma, 1),
            ("kendi değişkeni", 'kullan "a"\nselam = 5\nyaz(selam)\n', cakisma, 1),
            ("sonraki kovanın değişkenine atama", 'kullan "a"\nkullan "d"\nselam += 1\n', cakisma, 1),
            ("kendi değişkeni takma adla", 'kullan "a" m olarak\nkullan "b" m olarak\nm = 5\n',
             "'m' adı hem modül hem değişken, işlev veya kalıp olarak kullanılamaz", 1),
            ("farklı türden değişken, arada satır", 'kullan "d"\nyaz(selam)\nkullan "e"\n', f"'selam' önce tam (Satır 1), sonra {DERIN_LISTE_TURU} oluyor", 3),
        ]
        ret = TestYuklenenDosyaninKoduDerleme._ret
        with tempfile.TemporaryDirectory(prefix="petek_ayni_ad_ret_") as td:
            ana, kovan = os.path.join(td, "ana.bal"), os.path.join(td, "kovan.bal")
            for ad, kod in (("a", 'işlev selam(x) = "a{x}"\n'), ("b", 'işlev selam(x) = "b{x}"\n'), ("d", "selam = 1\n"),
                            ("e", f"selam = {DERIN_LISTE}\n"), ("k", "eğer rastgele(1, 2) == 1 ise\n    selam = 2\n")):
                with open(os.path.join(td, ad + ".bal"), "w", encoding="utf-8") as f:
                    f.write(kod)
            for ad, kod, ileti, satir in vakalar:
                with self.subTest(ad):
                    h = ret(ana, kod)
                    self.assertIn(ileti, h[0])
                    self.assertEqual(h[1:3], (satir, None))
                    self.assertIn("k olarak" if ileti == kosullu or "birden çok" in ileti else "petek program.bal", h[3])
                    with open(kovan, "w", encoding="utf-8") as f:
                        f.write(kod)
                    self.assertEqual(ret(ana, 'kullan "kovan"\n')[1:], (satir, kovan, h[3]))
            # Koşullu ad önce geldiyse sonraki tanım kesindir
            for kod in ('kullan "k"\nkullan "a"\nyaz(selam(1))\n', 'kullan "k"\nselam = 9\nyaz(selam)\n',
                        'kullan "k"\nişlev selam(x) = x\nyaz(selam(1))\n', 'yaz(1)\nkullan "k"\nher selam içinde [1]\n    yaz(selam)\n'):
                with self.subTest(kod):
                    self.assertIsNone(ret(ana, kod))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_iki_yuklemenin_kaliplari_ayridir(self):
        """Aynı ortak kovandan iki yoldan gelen kalıp tek türdür (derlenir); farklı dosyanın aynı adlı kalıbı ayrıdır."""
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        ret = TestYuklenenDosyaninKoduDerleme._ret
        with tempfile.TemporaryDirectory(prefix="petek_ayni_ad_kalip_") as td:
            for ad, kod in self.ORTAK_DOSYALAR.items():
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            ana = os.path.join(td, "ana.bal")
            for kod in ("l = [nokta0(1), nokta1(2)]\nyaz(l[0].x, l[1].x)\n", "a = nokta0(1)\na = nokta1(2)\nyaz(a.x)\n",
                        "l = [nokta0(1), 5]\nyaz(l[1])\n", "l = [nokta0(1), {1: 2}]\nyaz(l[1])\n"):
                with self.subTest("ortak_tur", kod=kod):
                    self.assertIsNone(ret(ana, self.IKI + kod))
            h = ret(ana, self.IKI + f"l = [nokta0(1), {DERIN_LISTE}]\nyaz(l[1])\n")
            self.assertIn("Nokta", h[0])
            self.assertNotIn("her 'kullan' kovanı yeniden yükler", h[3])
            self.assertIn("petek program.bal", h[3])

        # Araya deyim girse de aynı kovanın yeniden bağlanması, döngü/işlev içi takma adlı kullan, dene geri alma
        ek_dosyalar = {
            "sayac.bal": 'yaz("yuk")\ndeğişken n = 0\nsabit ÜST = 6\nişlev artır()\n    n += 1\n    döndür n\n',
            "okuyan.bal": 'yaz("bas")\nsabit A = 1\nveri = dosya_oku("v_k1.txt")\nyaz("bit")\n',
        }
        ek_prog = [
            ("yeniden_bagla", 'kullan "sayac"\nartır()\nyaz(n)\nn = 50\nyaz(artır(), n)\nkullan "sayac"\nyaz(n)\n'),
            ("canli_ve_sabit", 'kullan "sayac" s olarak\nyaz(s.n)\ns.artır()\ns.n = 10\nyaz(s.artır(), s.n)\ndene\n    s.ÜST = 3\nyakala h\n    yaz(s.ÜST)\n'),
            ("dongu_ve_islev", 'her i içinde 1 .. 3\n    kullan "sayac" y olarak\n    y.artır()\nişlev f()\n    kullan "sayac" z olarak\n    döndür z.artır()\nyaz(f(), f())\n'),
            ("dene_geri_al", 'eğer dosya_var_mı("v_k1.txt") ise\n    dosya_sil("v_k1.txt")\ndene\n    kullan "okuyan" o olarak\nyakala h\n    yaz("hata")\ndosya_yaz("v_k1.txt", "bal")\nkullan "okuyan" o olarak\nkullan "okuyan" p olarak\nyaz(o.veri, p.veri, o.A)\ndosya_sil("v_k1.txt")\n'),
        ]
        self._ayni(ek_dosyalar, ek_prog)


class TestAltmisDortBitSabitiDerleme(unittest.TestCase):
    """64 bite sığmayan tam sayı sabiti derlemede açıkça reddedilir (2026-12-23). Eskiden C derleyicisi onu sessizce başka
    bir sayıya çeviriyordu: yaz(9223372036854775808) -> -9223372036854775808."""

    EN_BUYUK, SIGMAYAN = 2 ** 63 - 1, 2 ** 63  # en küçük sayının (-SIGMAYAN) eksisiz yazılışı da sığmaz
    SIGANLAR = f'''a = -{SIGMAYAN}
yaz(a, a + 1, a == -{SIGMAYAN}, {EN_BUYUK}, - {SIGMAYAN}, -({SIGMAYAN}))
yaz([-{SIGMAYAN}, 1], {{"a": -{SIGMAYAN}}}, "{{-{SIGMAYAN}}}", -{SIGMAYAN} + 0.5, -{SIGMAYAN} .. -{EN_BUYUK})
işlev f(n = -{SIGMAYAN}) = n
yaz(f(), f(3), {SIGMAYAN}.0, 1e19)
a değerine göre
    -{SIGMAYAN} ise yaz("en küçük")
    değilse yaz("başka")
işlev çağrılmayan() = {SIGMAYAN}
'''
    # '#' yerine sabit yazılır
    SIGMAYANLAR = [
        "yaz(#)", "yaz(-#0)", "yaz(+#)", "a = #\nyaz(a)", "sabit A = #\nyaz(A)", "yaz([1, #])", 'yaz({"a": #})', "yaz({#: 1})",
        "yaz(küme([#]))", "yaz(1)\nyaz(\"{#}\")", "işlev f(a = #) = a\nyaz(f())", "işlev f(a) = a\n\nyaz(f(a: #))",
        "kalıp P:\n    a = 1\n    b = #\nyaz(P().a)", "f = (x => x + #)\nyaz(f(1))", "işlev f()\n    döndür #\nyaz(f())",
        "1 .. # arası her i için\n    dur", "# kez tekrarla\n    dur", "yaz([1, 2][0:#])", "yaz(bit_ve(5, #))", "yaz(5 < #)",
        "a = 1\na değerine göre\n    # ise yaz(1)\n    değilse yaz(2)", "a = 1\na değerine göre\n    1 .. # ise yaz(1)\n    değilse yaz(2)",
        "yaz(# + 0.5)", "a = 1.5\na = #\nyaz(a)", "a = 1\na += #\nyaz(a)", "a = 1\nyaz(a == 1 ise # değilse 2)",
        "eğer yanlış ise\n    yaz(#)", "dene\n    yaz(#)\nyakala h\n    yaz(h)",
    ]

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_sigan_sabitler(self):
        with tempfile.TemporaryDirectory(prefix="petek_sabit64_") as td:
            [(_ad, _b, yorum, kipler)] = _vakalari_isle(td, [("sigan", self.SIGANLAR, "ayni")])
        for kip, (d_rc, d_cikti), c in kipler:
            with self.subTest(kip=kip):
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(c, yorum)
        self.assertIn("en küçük", yorum[1])

    def test_sigmayan_sabitler(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        ret = TestYuklenenDosyaninKoduDerleme._ret
        for kod in self.SIGMAYANLAR:
            with self.subTest(kod):
                sabit = str(self.SIGMAYAN) + ("0" if "#0" in kod else "")
                satir = kod[:kod.index("#")].count("\n") + 1
                ileti, h_satir, dosya, ipucu = ret("ana.bal", kod.replace("#", str(self.SIGMAYAN)) + "\n")
                self.assertEqual((ileti, h_satir, dosya), (f"tam sayı sabiti 64 bit sınırını aşıyor: {sabit}", satir, None))
                self.assertIn("petek program.bal", ipucu)

    def test_yuklenen_dosyadaki_sabit(self):
        sys.path.insert(0, os.path.dirname(PETEK_DIZINI))
        with tempfile.TemporaryDirectory(prefix="petek_sabit64_") as td:
            ana, kovan = os.path.join(td, "ana.bal"), os.path.join(td, "kovan.bal")
            with open(kovan, "w", encoding="utf-8") as f:
                f.write(f"işlev küçük() = 1\n\nişlev büyük()\n    döndür {self.SIGMAYAN}\n")
            ret = TestYuklenenDosyaninKoduDerleme._ret
            self.assertEqual(ret(ana, 'kullan "kovan"\nyaz(büyük())\n')[:3], (f"tam sayı sabiti 64 bit sınırını aşıyor: {self.SIGMAYAN}", 4, kovan))
            self.assertIsNone(ret(ana, 'kullan "kovan"\nyaz(küçük())\n'))


# (ad, kod): alan varsayılanı bir çağrıdan ya da değişkenden gelen liste, sözlük, küme ya da nesne. Her örnek kendi
# kopyasını alır; yorumlayıcının çıktısı beklenendir.
ALAN_VARSAYILANI_VAKALARI = [
    ("islevden_sayi", 'işlev ver()\n    döndür 5\nkalıp Oda\n    n = ver()\nyaz(Oda().n, Oda(7).n)\n'),
    ("islevden_nesne", 'kalıp Kutu\n    en = 1\n    işlev alan()\n        döndür bu.en * 2\nişlev yeni(n = 4)\n    k = Kutu()\n'
     '    k.en = n\n    döndür k\nkalıp Oda\n    kutu = yeni()\n    kutular = [yeni(2), yeni(3)]\n    işlev toplam_alan()\n'
     '        t = 0\n        her k içinde bu.kutular\n            t += k.alan()\n        döndür t\na = Oda()\nb = Oda(yeni(9))\n'
     'a.kutu.en = 50\nyaz(a.kutu.alan(), b.kutu.alan(), Oda().kutu.alan(), a.toplam_alan())\n'),
    ("ortak_kume", 'ortak = {1, 2}\nişlev ver()\n    döndür ortak\nkalıp K\n    a = ver()\n    b = ortak\nx = K()\nekle(x.a, 3)\n'
     'ekle(x.b, 4)\nyaz(ortak, x.a, x.b, K().a, K().b)\n'),
    ("ortak_liste", 'ortak = [[1], [2, 3]]\nişlev ver()\n    döndür ortak\nkalıp K\n    a = ver()\n    b = a\n    c = ortak\nx = K()\n'
     'ekle(x.a[0], 9)\nx.b[1][0] = 7\nyaz(ortak, x.a, x.b, x.c)\nyaz(K().a)\n'),
    ("ortak_sozluk_ve_bos", 'ortak = {"x": [1]}\nişlev ver(n)\n    eğer n > 0 ise\n        döndür ortak\n    döndür boş\n'
     'kalıp K\n    a = ver(1)\n    b = ver(0)\nx = K()\nx.a["x"][0] = 5\nyaz(ortak, x.a, x.b)\n'),
    ("ortak_nesne", 'kalıp Düğüm\n    ad = "kök"\n    alt = []\n    işlev ekle_alt(d)\n        ekle(bu.alt, d)\n        döndür bu\n'
     'kök = Düğüm("ortak")\nişlev ver()\n    döndür kök\nkalıp Ağaç\n    k = ver()\n    n = 0\na = Ağaç()\na.k.ekle_alt(Düğüm("bir"))\n'
     'a.k.ad = "değişti"\nyaz(kök.ad, uzunluk(kök.alt), a.k.ad, uzunluk(a.k.alt), a.k.alt[0].ad)\nb = Ağaç(kök, 3)\n'
     'b.k.ad = "paylaşılan"\nyaz(kök.ad, b.n)\n'),
    ("dongusel_nesne", 'kalıp D\n    ad = ""\n    es = boş\na = D("a")\nb = D("b", a)\na.es = b\nişlev ver()\n    döndür a\n'
     'kalıp K\n    d = ver()\nk = K()\nyaz(k.d.ad, k.d.es.ad, k.d.es.es.ad, k.d.es.es == k.d)\nk.d.es.ad = "değişti"\nyaz(b.ad)\n'),
    ("her_ornekte_cagrilir", 'sayaç = 0\nişlev ver()\n    sayaç += 1\n    döndür [sayaç]\nkalıp K\n    a = ver()\n'
     'yaz(K().a, K().a, K([9]).a, sayaç)\n'),
    ("taze_ifadeler", 'kalıp K\n    a = [1, 2]\n    b = a + [3]\n    c = a[0:1]\n    d = sırala([3, 1])\n    e = ters(a)\n'
     '    f = böl("a b", " ")\n    g = kopya(a)\n    h = a ise a yoksa [0]\nk = K()\nekle(k.a, 5)\n'
     'yaz(k.a, k.b, k.c, k.d, k.e, k.f, k.g, k.h)\n'),
    ("icteki_ortak", 'taban = {"r": [1]}\nkalıp K\n    s = taban\n    t = [taban, taban]\n    işlev oku_r()\n        döndür bu.s["r"]\n'
     'k = K()\nekle(k.oku_r(), 2)\nyaz(taban, k.s, k.t)\nekle(k.t[0]["r"], 8)\nyaz(taban, k.t)\n'),
]


class TestDonguCozmeVeAlanVarsayilaniDerleme(unittest.TestCase):
    """2026-12-24: 'her (x, y) içinde ...' derlenir; alan varsayılanı çağrıdan ya da değişkenden gelen liste, sözlük, küme
    ya da nesne olabilir (eskiden 'henüz derlenemiyor' derdi, kümeyi ise bütün örnekler sessizce paylaşırdı); metotta 'bu.'
    olmadan yazılan üye ve metnin içindeki aynı tırnak yorumlayıcıdaki iletiyi verir."""

    def _ayni(self, vakalar):
        with tempfile.TemporaryDirectory(prefix="petek_cozme_") as td:
            for ad, _b, (r_rc, r_cikti), sonuclar in _vakalari_isle(td, vakalar):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c[1], r_cikti)
                        self.assertEqual(c[0] != 0, r_rc != 0)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_dongude_cozme(self):
        from petek.tests.test_cevirici import DONGU_COZME_VAKALARI
        self._ayni([(ad, kod, None) for ad, kod, _c, _i, _p, derlenir in DONGU_COZME_VAKALARI if derlenir])
        with tempfile.TemporaryDirectory(prefix="petek_cozme_ret_") as td:
            kalan = [(ad, kod, derlenir) for ad, kod, _c, _i, _p, derlenir in DONGU_COZME_VAKALARI if not derlenir]
            for ad, derlenir, (_r_rc, r_cikti), sonuclar in _vakalari_isle(td, kalan, kipler=((),)):
                (_kip, (d_rc, d_cikti), c), = sonuclar
                with self.subTest(ad):
                    if derlenir is False:   # sözdizimi hatası: derleyici aynı iletiyle durur
                        self.assertNotEqual(d_rc, 0)
                        self.assertEqual(d_cikti, r_cikti)
                    elif d_rc:              # derleyicinin tür sınırı (karışık türde öğe, türü belli olmayan boş liste ...)
                        self.assertNotIn("_öğe_", d_cikti)
                        self.assertRegex(d_cikti, "henüz derlenemiyor|Bu programda hata var|Petek (Denetim|Çalışma Zamanı) Hatası")
                    else:
                        self.assertEqual(c[1], r_cikti)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_alan_varsayilani(self):
        self._ayni([(ad, kod, None) for ad, kod in ALAN_VARSAYILANI_VAKALARI])

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_unutulan_bu_ipucu(self):
        from petek.tests.test_cevirici import KALIP_UYESI_VAKALARI
        self._ayni([(ad, kod, None) for ad, kod, _i, derlenir in KALIP_UYESI_VAKALARI if derlenir])

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_nokta_ipuclari_ve_alan_baslangici(self):
        """2026-12-24: noktayla yazılan yanlış ad derlenmiş programda da aynı ileti ve ipucuyla durur. Alanın başlangıç değeri önceki
        alanı 'bu.ad' ile de okur; sırası gelmemiş alan (eskiden sessizce 0) ve 'bu'nun öteki kullanımları açıkça reddedilir.
        Kalıp noktayla da çağrılır (eskiden "nitelik erişimi yapılamaz" diye dururdu)."""
        from petek.tests.test_cevirici import ALAN_BASLANGICI_VAKALARI, CAGRI_HEDEFI_VAKALARI, NOKTA_VAKALARI, OZEL_AD_VAKALARI
        vakalar = [(v[0], v[1], v[-1]) for v in NOKTA_VAKALARI + ALAN_BASLANGICI_VAKALARI + CAGRI_HEDEFI_VAKALARI]
        self._ayni([(ad, kod, None) for ad, kod, derlenir in vakalar if derlenir] + [(v[0], v[1], None) for v in OZEL_AD_VAKALARI])
        with tempfile.TemporaryDirectory(prefix="petek_alan_ret_") as td:
            kalan = [(ad, kod, None) for ad, kod, derlenir in vakalar if not derlenir]
            for ad, _b, (_r_rc, r_cikti), ((_kip, (d_rc, d_cikti), _c),) in _vakalari_isle(td, kalan, kipler=((),)):
                with self.subTest(ad):
                    self.assertNotEqual(d_rc, 0)
                    if "Bu program henüz derlenemiyor: " not in d_cikti:   # yorumlayıcı da o satırda duruyor
                        satir = re.search(r"Bu programda hata var \(Satır (\d+)\)", d_cikti)[1]
                        self.assertIn(f" - Satır {satir}, ", r_cikti)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_satir_sonu(self):
        """2026-12-24: ';' ile ayrılan deyimler derlenir; süren satır derlemede de aynı ileti ve ipucuyla durur."""
        from petek.tests.test_cevirici import SATIR_SONU_GECERLI, SATIR_SONU_VAKALARI
        self._ayni([(f"gecerli{i}", kod, None) for i, (kod, _c) in enumerate(SATIR_SONU_GECERLI[:6])])
        with tempfile.TemporaryDirectory(prefix="petek_satir_sonu_") as td:
            for ad, _b, (r_rc, r_cikti), ((_kip, (d_rc, d_cikti), _c),) in _vakalari_isle(
                    td, [(f"vaka{i}", SATIR_SONU_VAKALARI[i][0], None) for i in range(0, len(SATIR_SONU_VAKALARI), 12)],
                    kipler=((),)):
                with self.subTest(ad):
                    self.assertNotEqual((r_rc, d_rc), (0, 0))
                    self.assertEqual(d_cikti, r_cikti)

    def test_yan_yana_derleme(self):
        """Aynı süreçte aynı anda derlenen programlar birbirinin tür çıkarımını etkilemez (2026-12-24): eskiden biri ötekine
        'türler kesin turda değişti' iç hatası verdirebiliyordu."""
        import sys
        from concurrent.futures import ThreadPoolExecutor
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        kodlar = [kod for _ad, kod in ALAN_VARSAYILANI_VAKALARI] * 3
        tek = {kod: c_uret_egitim_ayrintili(kod, dosya_adi="<test>") for kod in set(kodlar)}
        eski = sys.getswitchinterval()
        sys.setswitchinterval(1e-5)
        try:
            with ThreadPoolExecutor(max_workers=8) as havuz:
                sonuclar = list(havuz.map(lambda kod: c_uret_egitim_ayrintili(kod, dosya_adi="<test>"), kodlar))
        finally:
            sys.setswitchinterval(eski)
        self.assertEqual([kod for kod, s in zip(kodlar, sonuclar) if s != tek[kod]], [])

    def test_ic_tirnak(self):
        from petek.tests.test_cevirici import IC_TIRNAK_VAKALARI
        with tempfile.TemporaryDirectory(prefix="petek_ic_tirnak_") as td:
            hatali = [(ad, kod, None) for ad, kod, konum, _c in IC_TIRNAK_VAKALARI if konum]
            for ad, _b, (_r_rc, r_cikti), ((_k, (d_rc, d_cikti), _c),) in _vakalari_isle(td, hatali, kipler=((),)):
                with self.subTest(ad):
                    self.assertNotEqual(d_rc, 0)
                    self.assertEqual(d_cikti, r_cikti)

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_alan_varsayilani_asan_ubsan(self):
        """Kopyalama kodu bellek hatasız ve uyarısız derlenir."""
        from concurrent.futures import ThreadPoolExecutor
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_alan_asan_") as td:
            def isle(vaka):
                ad, kod = vaka
                bal, cf, bf = (os.path.join(td, ad + u) for u in (".bal", ".c", ""))
                with open(bal, "w", encoding="utf-8") as fh:
                    fh.write(kod)
                c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(c_kod)
                cmd = [C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                       "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                       "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"] + (["-lmpdec"] if mpdec else [])
                comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if comp.returncode:
                    return ad, comp.stderr, None, None
                run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                return ad, "", _temizle(run.stdout + run.stderr), _yorumla(bal)[1]
            from petek.tests.test_cevirici import ALAN_BASLANGICI_VAKALARI
            vakalar = ALAN_VARSAYILANI_VAKALARI + [("bas_" + v[0], v[1]) for v in ALAN_BASLANGICI_VAKALARI if v[-1]]
            with ThreadPoolExecutor(max_workers=8) as havuz:
                for ad, derleme, cikti, beklenen in havuz.map(isle, vakalar):
                    with self.subTest(ad):
                        self.assertEqual(derleme, "")
                        self.assertEqual(cikti, beklenen)


class TestYerlesikAdliDegiskenDerleme(unittest.TestCase):
    """2026-12-24: adı yerleşik bir işlevinki olan değişken ('toplam = 0') ve üst düzeyde sonradan bağlanan ada işlevden
    atama derlenmiş programda da yorumlayıcıdaki gibidir; izlenemeyen durum açıkça reddedilir ya da çalışırken durur."""

    # Kovan: kendi 'toplam' ve 'say' değişkenleri var; ikinci kovan yerleşikleri kullanıyor
    KOVANLAR = {
        "say_kovan.bal": "toplam = 0\nsay = 5\nişlev ekle_say(n)\n    toplam = toplam + n\n    döndür toplam\n"
                         "işlev dizi_topla(l)\n    t = 0\n    her x içinde l\n        t += x\n    döndür t\n",
        "duz_kovan.bal": "işlev özet(l)\n    döndür [toplam(l), en_büyük(l), uzunluk(l)]\nişlev sonra_oku()\n    döndür ayar\n"
                         "işlev ayarla(n)\n    ayar = n\n    döndür ayar\n",
    }
    PROGRAMLAR = [
        ("takma_adla", 'kullan "say_kovan" s olarak\nyaz(s.ekle_say(3), s.ekle_say(4))\nyaz(s.toplam, s.say)\nyaz(toplam([1, 2, 3]))\n'
                       "yaz(s.dizi_topla([1, 2]))\n"),
        ("takma_adsiz", 'kullan "say_kovan"\nyaz(ekle_say(3), ekle_say(4))\nyaz(toplam, say)\ntoplam += 1\nyaz(toplam)\n'),
        ("kovan_yerlesigi_kullanir", 'kullan "duz_kovan"\ntoplam = 7\nuzunluk = 9\nyaz(toplam, uzunluk)\nyaz(özet([1, 2, 3]))\n'),
        ("takma_adli_kovan_etkilenmez", 'kullan "duz_kovan" d olarak\ntoplam = 7\nyaz(toplam)\nyaz(d.özet([1, 2, 3]))\n'),
        ("sonradan_baglanan", 'kullan "duz_kovan"\nyaz(ayarla(4))\nayar = 1\nyaz(ayarla(6), ayar)\nyaz(sonra_oku())\n'),
        ("sonradan_baglanan_takma_ad", 'kullan "duz_kovan" d olarak\nyaz(d.ayarla(4))\nayar = 1\nyaz(d.ayarla(6), ayar)\n'),
        ("degisken_cagrilamaz", 'kullan "say_kovan"\nyaz(toplam([1, 2]))\n'),
        ("dongu_degiskeni", 'kullan "say_kovan" s olarak\nişlev f(l)\n    toplam = 0\n    her x içinde l\n        toplam += x\n'
                            "    döndür toplam\nyaz(f([1, 2, 3]), toplam([4]), s.ekle_say(1))\nher toplam içinde [5, 6]\n"
                            "    yaz(toplam)\nyaz(toplam)\n"),
    ]

    def _vakalar(self, derlenir):
        from petek.tests.test_cevirici import ISLEV_KAPSAMI_VAKALARI, ISLEV_METNI_VAKALARI, YERLESIK_AD_VAKALARI
        return [(ad, kod, None) for ad, kod, _c, _i, d in YERLESIK_AD_VAKALARI + ISLEV_KAPSAMI_VAKALARI + ISLEV_METNI_VAKALARI
                if d is derlenir]

    def _ayni(self, vakalar, dosyalar=()):
        with tempfile.TemporaryDirectory(prefix="petek_yerlesik_ad_") as td:
            for ad, kod in dict(dosyalar).items():
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            for ad, _b, yorum, kipler in _vakalari_isle(td, vakalar):
                for kip, (d_rc, d_cikti), c in kipler:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual((c[0] != 0, c[1]), (yorum[0] != 0, yorum[1]))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_ayni_sonuc(self):
        self._ayni(self._vakalar(True))

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_kovanlar(self):
        self._ayni([(ad, kod, None) for ad, kod in self.PROGRAMLAR], self.KOVANLAR)

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_sessiz_fark_yok(self):
        """Derleyicinin izleyemediği vakalar: ya açık ret ya da derlenmiş programa özgü açık durma; sessiz fark yok."""
        with tempfile.TemporaryDirectory(prefix="petek_yerlesik_ad_ret_") as td:
            for ad, _b, (_r_rc, r_cikti), ((_k, (d_rc, d_cikti), c),) in _vakalari_isle(td, self._vakalar(None), kipler=((),)):
                with self.subTest(ad):
                    if d_rc:
                        self.assertRegex(d_cikti, "henüz derlenemiyor|Bu programda hata var|Petek (Denetim|Çalışma Zamanı) Hatası")
                    elif c[1] != r_cikti:
                        self.assertNotEqual(c[0], 0)
                        self.assertIn("erlenmiş program", c[1])

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_asan_ubsan(self):
        """Bağlı mı denetimleri ve işlevin kendi değişkenleri bellek hatasız ve uyarısız derlenir."""
        from concurrent.futures import ThreadPoolExecutor
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        with tempfile.TemporaryDirectory(prefix="petek_yerlesik_ad_asan_") as td:
            def isle(vaka):
                ad, kod, _b = vaka
                bal, cf, bf = (os.path.join(td, ad + u) for u in (".bal", ".c", ""))
                with open(bal, "w", encoding="utf-8") as fh:
                    fh.write(kod)
                c_kod, mpdec = c_uret_egitim_ayrintili(kod, dosya_adi=bal)
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(c_kod)
                cmd = [C_DERLEYICI, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                       "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-address-use-after-scope",
                       "-fno-optimize-sibling-calls", cf, "-o", bf, "-lm"] + (["-lmpdec"] if mpdec else [])
                comp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if comp.returncode:
                    return ad, comp.stderr, None, None
                run = subprocess.run([bf], capture_output=True, text=True, timeout=60)
                return ad, "", _temizle(run.stdout + run.stderr), _yorumla(bal)[1]
            with ThreadPoolExecutor(max_workers=8) as havuz:
                for ad, derleme, cikti, beklenen in havuz.map(isle, self._vakalar(True)):
                    with self.subTest(ad):
                        self.assertEqual(derleme, "")
                        self.assertEqual(cikti, beklenen)


class TestDortMotorVakalariDerleme(unittest.TestCase):
    """test_cevirici.DORT_MOTOR_VAKALARI: derlenmiş program yorumlayıcıdaki çıktıyı, iletiyi ve ipucunu verir; kesin yanlış
    olan program derlenirken aynı iletiyle durur, 'yorumlayıcıda çalıştır' diye yanlış yere göndermez."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_derlenmis_program_ayni(self):
        from petek.tests.test_cevirici import DORT_MOTOR_VAKALARI
        with tempfile.TemporaryDirectory(prefix="petek_dort_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(v[0], v[1], None) for v in DORT_MOTOR_VAKALARI if v[6] is True]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual((c[0] != 0, c[1]), (y[0] != 0, y[1]))

    def test_derleme_iletisi(self):
        from petek.tests.test_cevirici import DORT_MOTOR_VAKALARI
        beklenen = {v[0]: v[3:6] for v in DORT_MOTOR_VAKALARI}
        with tempfile.TemporaryDirectory(prefix="petek_dort_ret_") as td:
            kalan = [(v[0], v[1], v[6]) for v in DORT_MOTOR_VAKALARI if v[6] is not True]
            for ad, derleme, (_r_rc, r_cikti), ((_kip, (d_rc, d_cikti), _c),) in _vakalari_isle(td, kalan, kipler=((),)):
                with self.subTest(ad):
                    self.assertNotEqual(d_rc, 0)
                    if derleme is None:
                        _ret_dogrula(self, os.path.join(td, ad + ".bal"), d_cikti)
                    elif d_cikti != r_cikti:  # sözdizimi hatası yorumlayıcının çıktısıyla aynıdır
                        ileti, ipucu, satir = beklenen[ad]
                        self.assertIn(f"Bu programda hata var (Satır {satir}): {ileti}\n", d_cikti)
                        self.assertIn(ipucu or "Bu işlem yorumlayıcıda da hata verir.", d_cikti)

    def test_denetleyicinin_bildirdigi_ama_calisan_program(self):
        """Denetleyicinin hata bildirdiği ama yorumlayıcının bitirdiği program da derlenir: bildirimiyle çelişen değer (bildirime
        yalnız denetleyici bakar) ve yakalanan tanımsız addan sonra gelen, yerleşiğe verilen boş olabilen değer."""
        programlar = [
            ("bildirim", 'değişken x: tam = "a"\ndeğişken y: metin = 5\ndeğişken l: metin dizisi = 7\nkalıp K\n    puan: tam = "b"\n'
                         "yaz(x, y, l, K().puan)\n", "a 5 7 b"),
            ("yakalanan", "dene\n    yaz(olmayan)\nyakala h\n    yaz(h)\nişlev f(n)\n    eğer n > 5 ise döndür {1, 2}\n    döndür boş\n"
                          "yaz(hepsi_mi(f(7), x => x > 0))\n", "'olmayan' adında bir değişken veya işlev tanımlanmamış.\ndoğru"),
        ]
        with tempfile.TemporaryDirectory(prefix="petek_bildirim_") as td:
            for ad, beklenen, yorum, ((_kip, derleme, calisma),) in _vakalari_isle(td, programlar, kipler=((),)):
                with self.subTest(ad):
                    self.assertEqual(yorum, (0, beklenen))
                    self.assertEqual(derleme[0], 0, derleme[1])
                    self.assertEqual(calisma, (0, beklenen))

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_sozlesme_yuklenen_dosyada_ve_sozlesmesiz(self):
        """Yüklenen dosyadaki 'olmalı' kendi dosyasının satırıyla durur ve yakalanabilir; '--sözleşmesiz' ikisindekini de
        kaldırır (koşul ve ileti hesaplanmaz)."""
        kovan = 'işlev kök(x)\n    x >= 0 olmalı "eksi sayı: {x}"\n    döndür x * 2\nişlev boy(l)\n    uzunluk(l) > 0 olmalı\n    döndür uzunluk(l)\n'
        ana = ('kullan "say" s olarak\nişlev ileti()\n    yaz("ileti hesaplandı")\n    döndür "olmadı"\nyaz(s.kök(4))\ndene\n    yaz(s.kök(-1))\n'
               'yakala h\n    yaz("yakalandı:", h)\ndene\n    s.kök(3) > 7 olmalı ileti()\nyakala h\n    yaz(h)\nyaz(s.boy([]))\n')
        with tempfile.TemporaryDirectory(prefix="petek_sozlesme_") as td:
            for ad, kod in (("say", kovan), ("ana", ana)):
                with open(os.path.join(td, ad + ".bal"), "w", encoding="utf-8") as f:
                    f.write(kod)
            yol, ikili = os.path.join(td, "ana.bal"), os.path.join(td, "ana")
            beklenen = _yorumla(yol)
            self.assertIn("8\nyakalandı: eksi sayı: -1\nileti hesaplandı\nolmadı\n", beklenen[1])
            self.assertIn("say.bal - Satır 5", beklenen[1])
            for bayraklar in ((), ("--hızlı-gerçek",)):
                with self.subTest(bayraklar=bayraklar):
                    d_rc, d_cikti = _derle(yol, ikili, *bayraklar)
                    self.assertEqual(d_rc, 0, d_cikti)
                    r_rc, r_cikti = _calistir(ikili)
                    self.assertEqual((r_rc != 0, r_cikti), (True, beklenen[1]))
            d_rc, d_cikti = _derle(yol, ikili, "--sözleşmesiz")
            self.assertEqual(d_rc, 0, d_cikti)
            self.assertEqual(_calistir(ikili), (0, "8\n-2\n0"))


class TestKesinAlanlar(unittest.TestCase):
    """2026-12-30: her nesnede bulunan alanın varlığı tutulmaz ve okunurken sınanmaz; ötekilerin oluşma sırası tutulur."""

    def _bayraklar(self, kurucu, ek=""):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        govde = "".join(f"        {s}\n" for s in kurucu.split("\n"))
        c = c_uret_egitim_ayrintili(f"kalıp N\n    işlev kur(p = 1)\n{govde}    işlev m()\n        döndür bu.x\n"
                                    f"n = N()\n{ek}yaz(n.x, n)\n")[0]
        return sorted(set(re.findall(r"^    (?:bool|int32_t) var_(\w+);", c, re.M)))

    def test_kurucuda_kesin_olusan_alan_bayraksiz(self):
        for kurucu in ("bu.x = p\nbu.y = bu.x + 1\nbu.f = q => bu.y + q", "eğer p > 0 ise yaz(p)\nbu.x, bu.y = 1, 2",
                       "eğer p == 1\n    bu.x = 1\ndeğilse\n    bu.x = 2\nbu.y = 3", "bu.x = 1\nyaz(bu)\nbu.x = 2"):
            with self.subTest(kurucu):
                self.assertEqual(self._bayraklar(kurucu), [])

    def test_olmayabilen_alan_bayrakli(self):
        for kurucu, ek, beklenen in (
                ("bu.x = 1\neğer p == 1 ise bu.y = 2", "", ["y"]),
                ("yaz(bu)\nbu.x = 1", "", ["x"]),
                ("bu.y = bu.m()\nbu.x = 1", "", ["x", "y"]),
                ("eğer p == 0 ise döndür\nbu.x = 1", "", ["x"]),
                ("l = [bu]\nbu.x = 1", "", ["x"]),
                ('t = "{bu}"\nbu.x = 1', "", ["x"]),
                ("bu.x = 1", "n.y = 2\n", ["y"])):
            with self.subTest(kurucu):
                self.assertEqual(self._bayraklar(kurucu, ek), beklenen)


class TestAstEkAlanKoruma(unittest.TestCase):
    """Tür çıkarımı sonrasında AST düğümlerine __init__ dışında eklenen ve Dugum/Tur taşıyan her alan
    gezgin listelerinde (_SONRASI_EK_DUGUM_ALANLARI, _AST_GEZ_EK_ALANLAR) ya da gerekçeli atlama kümelerinde
    (_SONRASI_EK_ATLA, _AST_GEZ_ATLA) bulunmalıdır."""

    def test_tur_cikarimi_sonrasi_ek_alanlar_listelerde(self):
        import glob
        from petek.ayristirici import Dugum
        from petek.calisma import _dugum_alanlari
        from petek.hata import PetekHatasi
        from petek.tur_cikarimi import Tur, TurCikarimHatasi, _SONRASI_EK_DUGUM_ALANLARI, _SONRASI_EK_ATLA
        from petek.c_arka_uc import CEgitimUretici, c_uret_egitim_ayrintili
        from petek.tests import test_cevirici as tc_mod

        def icerik_turleri(v, gorulen=None):
            if isinstance(v, Dugum):
                return True, False
            if isinstance(v, Tur):
                return False, True
            if isinstance(v, (list, tuple, dict, set)):
                if gorulen is None:
                    gorulen = set()
                vid = id(v)
                if vid in gorulen:
                    return False, False
                gorulen.add(vid)
                d_var = t_var = False
                it = v.values() if isinstance(v, dict) else v
                for x in it:
                    d, t = icerik_turleri(x, gorulen)
                    d_var = d_var or d
                    t_var = t_var or t
                    if d_var and t_var:
                        break
                return d_var, t_var
            return False, False

        programlar = []
        for y in sorted(glob.glob(os.path.join(PETEK_DIZINI, "ornekler", "*.bal"))):
            with open(y, encoding="utf-8") as f:
                programlar.append((os.path.basename(y), f.read(), y))
        for ad, kod in AYNI_PROGRAMLAR:
            programlar.append((f"AYNI:{ad}", kod, "<kod>"))
        for v in (
            *GIRDILI_PROGRAMLAR,
            *TUZAK_PROGRAMLAR,
            *TestIncelemeTuru2Derleme.AYNI,
            *DONGU_AYIRMA_VAKALARI,
            *BELKI_UFCS_VAKALARI,
            *ALAN_VARSAYILANI_VAKALARI,
        ):
            programlar.append((str(v[0]), v[1], "<kod>"))
        for ad, kod in (
            ("KUME", KUME_DERLEME_KOD),
            ("KESIR", KESIR_DERLEME_KOD),
            ("KESIR_ONDALIK", KESIR_ONDALIK_KOD),
            ("GRAFIK", GRAFIK_DERLEME_KOD),
            ("CSV", CSV_DERLEME_KOD),
            ("KIYAS_ESITLIK", KIYAS_ESITLIK_KODU),
            ("KIYAS_METIN", KIYAS_METIN_KODU),
            ("akis_dinamik_hedef", "işlev ekle1(x):\n    döndür x + 1\nişlev sec():\n    döndür ekle1\nyaz(sec()(5)ip)\n"),
            ("ortaklik_adli_ifade", "işlev olc(x, carpan = 1):\n    döndür x * carpan\nişlev k():\n    döndür 2\nyaz(olc_daş(3, 3, carpan: k()))\n"),
        ):
            programlar.append((ad, kod, "<kod>"))
        for tablo_adi in (
            "YENI_SOZDIZIMI_VAKALARI", "DORT_MOTOR_VAKALARI", "YAKALA_YEREL_VAKALARI",
            "ZINCIR_VAKALARI", "NOKTA_VAKALARI", "CAGRI_HEDEFI_VAKALARI",
            "KOPYA_VAKALARI", "YERLESIK_AD_VAKALARI", "DONGU_COZME_VAKALARI",
            "KALIP_UYESI_VAKALARI", "KUME_KURUCU_VAKALARI", "SURESINCE_VAKALARI",
            "ISLEV_KAPSAMI_VAKALARI", "ISLEV_METNI_VAKALARI", "OZEL_AD_VAKALARI",
            "ALAN_BASLANGICI_VAKALARI",
        ):
            for v in getattr(tc_mod, tablo_adi):
                programlar.append((f"{tablo_adi}:{v[0]}", v[1], "<kod>"))

        # Listeler ile atlama kümeleri çelişmemeli
        for sinif, alanlar in _SONRASI_EK_DUGUM_ALANLARI.items():
            cakisan = set(alanlar) & _SONRASI_EK_ATLA
            self.assertFalse(cakisan, f"{sinif.__name__}: {sorted(cakisan)} hem _SONRASI_EK_DUGUM_ALANLARI hem _SONRASI_EK_ATLA'da")
        for sinif, alanlar in CEgitimUretici._AST_GEZ_EK_ALANLAR.items():
            cakisan = set(alanlar) & CEgitimUretici._AST_GEZ_ATLA
            self.assertFalse(cakisan, f"{sinif.__name__}: {sorted(cakisan)} hem _AST_GEZ_EK_ALANLAR hem _AST_GEZ_ATLA'da")

        astler = []
        eski_init = CEgitimUretici.__init__

        def yakala_init(u_self, ast, *a, **kw):
            astler.append(ast)
            return eski_init(u_self, ast, *a, **kw)

        init_onbellek = {}
        eksikler = {}
        derlenen = 0
        dugum_sayisi = 0
        CEgitimUretici.__init__ = yakala_init
        try:
            for _ad, kod, dosya in programlar:
                astler.clear()
                try:
                    c_uret_egitim_ayrintili(kod, dosya_adi=dosya)
                except (PetekHatasi, TurCikarimHatasi):
                    continue
                derlenen += 1
                gorulen = set()

                def gez(x):
                    nonlocal dugum_sayisi
                    if isinstance(x, Dugum):
                        nid = id(x)
                        if nid in gorulen:
                            return
                        gorulen.add(nid)
                        dugum_sayisi += 1
                        sinif = type(x)
                        init_alanlar = init_onbellek.get(sinif)
                        if init_alanlar is None:
                            init_alanlar = init_onbellek[sinif] = frozenset(_dugum_alanlari(sinif))
                        for ad, deger in vars(x).items():
                            if ad not in init_alanlar:
                                d_var, t_var = icerik_turleri(deger)
                                if d_var:
                                    if ad not in _SONRASI_EK_DUGUM_ALANLARI.get(sinif, ()) and ad not in _SONRASI_EK_ATLA:
                                        anahtar = (sinif.__name__, ad, "_SONRASI_EK_DUGUM_ALANLARI")
                                        eksikler[anahtar] = (
                                            f"{sinif.__name__}.{ad} (Dugum taşıyor) "
                                            f"tur_cikarimi._SONRASI_EK_DUGUM_ALANLARI[{sinif.__name__}] listesine "
                                            f"ya da gerekçesiyle tur_cikarimi._SONRASI_EK_ATLA kümesine eklenmeli"
                                        )
                                if d_var or t_var:
                                    if ad not in CEgitimUretici._AST_GEZ_EK_ALANLAR.get(sinif, ()) and ad not in CEgitimUretici._AST_GEZ_ATLA:
                                        tur_etiket = "Dugum/Tur" if (d_var and t_var) else ("Dugum" if d_var else "Tur")
                                        anahtar = (sinif.__name__, ad, "_AST_GEZ_EK_ALANLAR")
                                        eksikler[anahtar] = (
                                            f"{sinif.__name__}.{ad} ({tur_etiket} taşıyor) "
                                            f"c_arka_uc.CEgitimUretici._AST_GEZ_EK_ALANLAR[{sinif.__name__}] listesine "
                                            f"ya da gerekçesiyle CEgitimUretici._AST_GEZ_ATLA kümesine eklenmeli"
                                        )
                            gez(deger)
                    elif isinstance(x, (list, tuple, set)):
                        for y in x:
                            gez(y)
                    elif isinstance(x, dict):
                        for y in x.values():
                            gez(y)

                for ast in astler:
                    gez(ast)
        finally:
            CEgitimUretici.__init__ = eski_init

        self.assertGreater(derlenen, 400)
        self.assertGreater(dugum_sayisi, 10000)
        self.assertEqual(
            sorted(eksikler.values()),
            [],
            "Listelenmemiş AST ek alan(lar)ı bulundu:\n  " + "\n  ".join(sorted(eksikler.values())),
        )


class TestKucukEksiklerDerleme(unittest.TestCase):
    """2026-12-27: hep boş kalan kap, aralık kurucuda sayaç/ön ayırma, e/f hata iletisi, taşma parantezi."""

    def test_hep_bos_kap_derlenir_ve_yan_etki_bir_kez(self):
        kod = (
            'say = 0\n'
            'işlev bos_al()\n    say += 1\n    döndür []\n'
            'işlev isle(m = {})\n    m içinden her k, v için\n        yaz(baytlar(k), baytlar(v))\n    döndür uzunluk(m)\n'
            'işlev f(m)\n    döndür baytlar(m)\n'
            'her x içinde bos_al()\n    yaz(baytlar(x))\n'
            'yaz(isle(), isle({"a": "b"}), say, [baytlar(x) her x için bos_al() içinde], say, süz([], x => uzunluk(x) > 0), eşle([], f))\n'
        )
        with tempfile.TemporaryDirectory() as td:
            bal, exe = os.path.join(td, "p.bal"), os.path.join(td, "p")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            ry = _yorumla(bal)
            rc, out = _derle(bal, exe)
            self.assertEqual(rc, 0, out)
            rd = subprocess.run([exe], capture_output=True, text=True, timeout=30)
            self.assertEqual((rd.returncode, _temizle(rd.stdout)), ry)

    def test_aralik_kurucu_sayac_on_ayirma_ve_sinirlar(self):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        c_kod, _ = c_uret_egitim_ayrintili("yaz(uzunluk([0 her i için 1 .. 100 içinde]))\n")
        ana_c = c_kod.split("int main(", 1)[1]
        self.assertNotIn("p_egitim_aralik(", ana_c)
        self.assertIn("p_egitim_aralik_adet(", ana_c)
        kod = (
            'yaz([i * 2 her i için 1 .. 5 içinde])\n'
            'yaz([i her i için 1 .. 6 içinde eğer i % 2 == 0])\n'
            'yaz({i % 3 her i için 1 .. 6 içinde})\n'
            'yaz({i: i * i her i için aralık(5, 1, -2) içinde})\n'
            'yaz([i her i için 5 .. 1 içinde], [i her i için aralık(1, 5, -1) içinde])\n'
            'yaz([i her i için aralık(9223372036854775806, 9223372036854775807, 1) içinde])\n'
            'dene\n    yaz([i her i için aralık(1, 5, 0) içinde])\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(uzunluk([0 her i için 1 .. 1000000000000000 içinde]))\nyakala h\n    yaz(h)\n'
        )
        with tempfile.TemporaryDirectory() as td:
            bal, exe = os.path.join(td, "a.bal"), os.path.join(td, "a")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            ry = _yorumla(bal)
            rc, out = _derle(bal, exe)
            self.assertEqual(rc, 0, out)
            rd = subprocess.run([exe], capture_output=True, text=True, timeout=30)
            self.assertEqual((rd.returncode, _temizle(rd.stdout)), ry)
            self.assertEqual(rd.stderr, "")

    def test_tasma_iletisinde_oncelik_parantezi(self):
        vakalar = [
            ("n = 40\nyaz((-7) ** n)\n", "Tam sayı 64 bit sınırını aştı: (-7) ** 40"),
            ("a = 9223372036854775807\nb = -1\nyaz(a - b)\n", "Tam sayı 64 bit sınırını aştı: 9223372036854775807 - (-1)"),
        ]
        for idx, (kod, beklenen) in enumerate(vakalar):
            with self.subTest(idx=idx):
                with tempfile.TemporaryDirectory() as td:
                    bal, exe = os.path.join(td, "t.bal"), os.path.join(td, "t")
                    with open(bal, "w", encoding="utf-8") as fh:
                        fh.write(kod)
                    rc, out = _derle(bal, exe)
                    self.assertEqual(rc, 0, out)
                    rd = subprocess.run([exe], capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(rd.returncode, 0)
                    self.assertIn(beklenen, _temizle(rd.stdout + rd.stderr))

    def test_kisa_ve_esle_arguman_hatasi_program_hatasi_olarak_bildirilir(self):
        for kod in (
            "topla2 = (a, b) => a + b\nyaz(topla2(1))\n",
            "işlev iki(a, b)\n    döndür a + b\nyaz(eşle([1, 2], iki))\n",
        ):
            with self.subTest(kod):
                with tempfile.TemporaryDirectory() as td:
                    bal, exe = os.path.join(td, "e.bal"), os.path.join(td, "e")
                    with open(bal, "w", encoding="utf-8") as fh:
                        fh.write(kod)
                    rc, out = _derle(bal, exe)
                    self.assertNotEqual(rc, 0)
                    self.assertIn("Bu programda hata var", out)
                    self.assertNotIn("henüz derlenemiyor", out)

# Hiç doldurulmayan kabın öğesinin türü belli olmaz: eskiden 'tam' sayıldığı için bu programlar "'metin' ile 'tam'
# toplanamaz" gibi iletilerle reddediliyordu.
BILINMEYEN_OGE_VAKALARI = [
    ("karsilikli_ozyineleme",
     'kalıp D\n'
     '    işlev kur(bu, ad)\n'
     '        bu.ad = ad\n'
     '        bu.c = []\n'
     'işlev a(d)\n'
     '    döndür "a" + d.ad + (uzunluk(d.c) > 0 ise b(d.c[0]) yoksa "")\n'
     'işlev b(d)\n'
     '    eğer uzunluk(d.c) == 0 ise\n'
     '        döndür "b" + d.ad\n'
     '    döndür "b" + a(d.c[0]) + d.ad\n'
     'yaz(a(D("x")))\n',
     "ayni"),
    ("bos_sozluk_ve_ata",
     'kalıp D\n'
     '    işlev kur(bu, ad)\n'
     '        bu.ad = ad\n'
     '        bu.c = []\n'
     '        bu.s = {}\n'
     '        bu.ata = boş\n'
     'işlev a(d, sev)\n'
     '    eğer d == boş ise\n'
     '        döndür "-"\n'
     '    değişken m = "a" + d.ad + a(d.ata, sev + 1)\n'
     '    her k, v içinde d.s\n'
     '        m = m + k + b(v, sev + 1)\n'
     '    döndür m + b(d, sev)\n'
     'işlev b(d, sev)\n'
     '    değişken m = ""\n'
     '    her x içinde d.c\n'
     '        m += a(x, sev + 1) + metin(sev)\n'
     '    eğer uzunluk(d.c) > 1 ve d.c[0].ad < d.c[1].ad ise\n'
     '        m += d.c[0].ad.büyük_harf()\n'
     '    döndür m + "b"\n'
     'yaz(a(D("x"), 0))\n',
     "ayni"),
    ("bos_yigin",
     'kalıp Y\n'
     '    işlev kur(bu)\n'
     '        bu.y = []\n'
     '    işlev al(bu)\n'
     '        eğer uzunluk(bu.y) == 0 ise\n'
     '            hata_fırlat("yığın boş")\n'
     '        döndür bu.y.çıkar()\n'
     '    işlev ust(bu, v = boş)\n'
     '        döndür uzunluk(bu.y) == 0 ise v yoksa bu.y[-1]\n'
     'işlev kat(x)\n'
     '    döndür "s:" + x + "."\n'
     'değişken y = Y()\n'
     'yaz(y.ust())\n'
     'dene\n'
     '    yaz(kat(y.al()))\n'
     'yakala h\n'
     '    yaz(h)\n'
     'değişken c = {}\n'
     'dene\n'
     '    yaz(kat(c["yok"]))\n'
     'yakala h\n'
     '    yaz("anahtar yok")\n',
     "ayni"),
    ("hep_bos_alan",
     'kalıp D\n'
     '    işlev kur(bu, ad)\n'
     '        bu.ad = ad\n'
     '        bu.n = boş\n'
     'işlev ad(d)\n'
     '    döndür d.ad.büyük_harf() + "!"\n'
     'işlev f(d)\n'
     '    eğer d.n == boş ise\n'
     '        döndür "son"\n'
     '    döndür ad(d.n) + f(d.n)\n'
     'işlev g(d)\n'
     '    döndür d.n != boş ise ad(d.n) yoksa "yok"\n'
     'işlev h(d)\n'
     '    eğer d.n ise\n'
     '        d.n.ad = "z"\n'
     '        döndür ad(d.n)\n'
     '    döndür "h"\n'
     'değişken d = D("q")\n'
     'yaz(f(d), g(d))\n'
     'yaz(h(d))\n',
     "ayni"),
    ("bos_alana_atama",
     'kalıp D\n'
     '    işlev kur(bu)\n'
     '        bu.n = boş\n'
     'işlev y(x)\n'
     '    yaz("y", x)\n'
     '    döndür x\n'
     'işlev al(d)\n'
     '    yaz("al")\n'
     '    döndür d.n\n'
     'değişken d = D()\n'
     'dene\n'
     '    al(d).a = y(1)\n'
     'yakala e\n'
     '    yaz(e)\n'
     'dene\n'
     '    al(d).a += y(2)\n'
     'yakala e\n'
     '    yaz(e)\n'
     'd.n.b = y(3)\n'
     'yaz("gelmez")\n',
     "ayni"),
    ("her_islem",
     'kalıp S\n'
     '    işlev kur(bu)\n'
     '        bu.l = []\n'
     '        bu.s = {}\n'
     '        bu.k = küme([])\n'
     'kalıp P\n'
     '    işlev kur(bu, x, y = 1)\n'
     '        bu.x = x\n'
     '        bu.y = y\n'
     '    işlev topla(bu, o)\n'
     '        döndür bu.x + o.x\n'
     'işlev f(a, b = 2)\n'
     '    döndür a.x * b\n'
     'işlev uz(p)\n'
     '    döndür "<" + p.x + ">" + metin(p.y)\n'
     'değişken s = S()\n'
     'değişken o = P(3)\n'
     'her e içinde s.l\n'
     '    yaz(o.topla(e), f(e), f(e, b: 5), f(a: e), e.f(), uz(e))\n'
     '    yaz("a" + e, e + "a", e * 2, 2 - e, e < 3, -e, e == 2, e / 2, [1] + e, e ve 1)\n'
     '    yaz(P(e).x, P(e, y: 3).y, P(x: e))\n'
     '    yaz("{e} {e.x}", e.x.y, e[0], e[0] + "z", uzunluk(e), metin(e) + "q")\n'
     '    e.x = 3\n'
     '    e[0] = 2\n'
     '    s.l.ekle(e)\n'
     'yaz([uz(e) her e için s.l içinde], [uz(e) + "k" her e için s.l içinde eğer f(e) > 2])\n'
     'yaz(o.topla(P(4)), f(o))\n'
     'dene\n'
     '    yaz(uz(s.l[0]))\n'
     'yakala h\n'
     '    yaz(h)\n'
     'dene\n'
     '    yaz(uz(s.s["a"]) + "x")\n'
     'yakala h\n'
     '    yaz(h)\n',
     "ayni"),
    ("yerlesikler",
     'kalıp S\n'
     '    işlev kur(bu)\n'
     '        bu.l = []\n'
     '        bu.s = {}\n'
     '        bu.n = boş\n'
     'işlev g(d, k)\n'
     '    eğer d == boş ise\n'
     '        döndür "-"\n'
     '    değişken m = g(d.n, k)\n'
     '    her a, b içinde d.s\n'
     '        m = m + a.küçük_harf() + b.büyük_harf()\n'
     '        m += [a, b].birleştir(" ") + a.böl(",")[0] + a.değiştir("x", "y")\n'
     '    her e içinde d.l\n'
     '        m += e.büyük_harf() + metin(yuvarla(e)) + metin(mutlak(e))\n'
     '        m += metin(toplam(e.liste)) + metin(en_büyük(e, 3)) + tür(e) + e.kırp()\n'
     '        m += e.ad.büyük_harf()\n'
     '    döndür m\n'
     'yaz(g(S(), 1))\n'
     'değişken s = S()\n'
     'yaz([a + "x" her a için s.s içinde])\n'
     'dene\n'
     '    yaz(s.l[0].büyük_harf())\n'
     'yakala h\n'
     '    yaz(h)\n',
     "ayni"),
]


class TestBilinmeyenOgeDerleme(unittest.TestCase):
    """2026-12-28: programın hiç doldurmadığı liste ya da sözlük alanının öğesiyle çağrı ve işlem, hep boş kalan alana
    nitelik ataması. Öğe hesaplanırken yorumlayıcının hatası verilir; sonrası hiç çalışmaz."""

    @unittest.skipUnless(_MPDEC_VAR, "libmpdec-dev bulunamadı (kurulum: sudo apt-get install libmpdec-dev)")
    def test_yorumlayici_ile_ayni(self):
        with tempfile.TemporaryDirectory(prefix="petek_bilinmeyen_oge_") as td:
            sonuclar = _vakalari_isle(td, BILINMEYEN_OGE_VAKALARI)
        for ad, _beklenen, yorum, kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, yorum)
                    self.assertNotIn("İç Hata", c[1])

    def test_gercek_tur_hatasi_gizlenmez(self):
        """İkinci deneme, öğesi bilinen kaptaki tür uyuşmazlığını kabul etmez; ileti programın kendi satırını gösterir."""
        from petek.c_arka_uc import c_uret_egitim
        from petek.tur_cikarimi import TurCikarimHatasi
        kod = 'işlev f(x)\n    döndür "a" + x\nbos_liste = []\nher b içinde bos_liste\n    yaz(f(b))\nyaz(f(3))\n'
        with self.assertRaises(TurCikarimHatasi) as h:
            c_uret_egitim(kod)
        self.assertEqual(h.exception.satir, 2)



def _tur_korumali_rastgele_program(r):
    """Parametresinin türünü sınayan işlevler, her türden değerle: dalların çoğu o türde çalışmaz, kimi tür hatası verir."""
    degerler = {"sayı": ("3", "0", "7.5"), "metin": ('"ab"', '""'), "dizi": ("[1, 2]", '["a"]', "[]", "[[1], [2, 3]]"),
                "sözlük": ('{"a": 1}', '{"a": "z"}'), "mantık": ("doğru", "yanlış"), "boş": ("boş",)}
    sinama = {"sayı": "sayı_mı", "metin": "metin_mi", "dizi": "dizi_mi", "sözlük": "sözlük_mü", "mantık": "mantık_mı", "boş": "boş_mu"}
    islemler = {"sayı": ("x + 1", "mutlak(x)", "-x", "x > 2"), "metin": ('x + "!"', "büyük_harf(x)", "ters(x)", "x[0:1]"),
                "dizi": ("uzunluk(x)", "x + x", "[o her o için x]", "x[0]"), "sözlük": ("anahtarlar(x)", 'x["a"]', '"a" x içinde'),
                "mantık": ("değil x", "x == 1"), "boş": ('"boştu"', "0")}
    turler = list(degerler)

    def kosul(tur, d=0):
        k = r.random()
        if d < 2 and k < 0.3:
            return f"({kosul(tur, d + 1)} {r.choice(('ve', 'veya'))} {kosul(r.choice(turler), d + 1)})"
        if k < 0.4:
            return f'tür(x) ["{tur}", "{r.choice(turler)}"] içinde'
        return r.choice((f'tür(x) == "{tur}"', f't == "{tur}"', f"{sinama[tur]}(x)", f"{sinama[tur]}(x)", f"değil {sinama[tur]}(x)"))

    def ifade(tur):
        return f"metin({r.choice(islemler[tur if r.random() < 0.8 else r.choice(turler)])})"

    def govde(b, derinlik):
        for tur in r.sample(turler, r.randint(2, 3)):
            k = r.random()
            if k < 0.2:
                s.append(f"{b}s.ekle({kosul(tur)} ise {ifade(tur)} yoksa {ifade(r.choice(turler))})")
            elif k < 0.35:
                s.extend((f"{b}eğer {kosul(tur)} ise v = {ifade(tur)}", f"{b}dene", f"{b}    s.ekle(v)", f"{b}yakala h", f"{b}    s.ekle(h)"))
            elif k < 0.5:
                s.extend((f"{b}tür(x) değerine göre", f'{b}    "{tur}" ise', f"{b}        s.ekle({ifade(tur)})",
                          f"{b}    değilse", f"{b}        s.ekle({ifade(r.choice(turler))})"))
            else:
                s.extend((f"{b}eğer {kosul(tur)} ise", f"{b}    s.ekle({ifade(tur)})"))
                if derinlik and r.random() < 0.5:
                    govde(b + "    ", derinlik - 1)
                if r.random() < 0.3:
                    s.append(f"{b}    döndür [s, {ifade(tur)}]")

    s = ["işlev f(x)", "    s = []", "    t = tür(x)"]
    govde("    ", 2)
    s.append('    döndür [s, ""]')
    for tur in turler:
        s.extend(("dene", f"    yaz(f({r.choice(degerler[tur])}))", "yakala h", '    yaz("hata:", h)'))
    return "\n".join(s) + "\n"


class TestTurKorumasiDerleme(unittest.TestCase):
    """2026-12-29: türden belli olan koşulun çalışmayacak dalı çözümlenmez ve üretilmez; koşullu yerdeki kesin hata tuzak ve
    uyarı olur (ortak vakalar: TUR_KORUMA_VAKALARI)."""

    @staticmethod
    def _uret(kod):
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        uyarilar = []
        return c_uret_egitim_ayrintili(kod, uyarilar=uyarilar, renkli=False)[0], uyarilar

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_programlar_yorumlayici_ile_ayni(self):
        import random
        r = random.Random(20261229)
        derlenen = 0
        with tempfile.TemporaryDirectory(prefix="petek_tur_korumasi_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, [(f"r{i}", _tur_korumali_rastgele_program(r), None) for i in range(40)]):
                for kip, (d_rc, _d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        if d_rc:  # açık ret
                            continue
                        derlenen += 1
                        self.assertEqual(c, y)
        self.assertGreater(derlenen, 60)

    def test_calismayan_dal_uretilmez(self):
        kod, uyarilar = self._uret("işlev f(x)\n    eğer metin_mi(x) ise\n        döndür x - 987651\n    döndür sayı_mı(x) ise x + 987652 yoksa x[987653]\nyaz(f(3))\n")
        self.assertEqual([n in kod for n in ("987651LL", "987652LL", "987653LL")], [False, True, False])
        self.assertEqual(uyarilar, [])

    def test_uyari(self):
        """Çalışırsa kesin hata verecek satır bir kez bildirilir; aynı satır başka türle hatasızsa bildirilmez."""
        for ad, kod, satirlar in (
                ("koşullu", 'yaş = 5\neğer yaş > 10 ise\n    yaz(yaş + "a")\nyaz("bitti")\n', [3]),
                ("dene", 'dene\n    yaz(5[0])\nyakala h\n    yaz(h)\n', [2]),
                ("işlev", 'işlev f(x)\n    döndür x - 1\neğer 1 > 2 ise f("a")\n', [2]),
                ("iki örnek", 'işlev f(x)\n    döndür x - 1\ndene\n    yaz(f("a"))\nyakala h\n    yaz(f(3))\n', []),
                ("çıkıştan sonra", 'yaz("a")\nçıkış()\nyaz(-"a")\n', [3]),
                # metodun adı bir yerleşikle aynı ve alıcı boş da olabiliyor: hata yalnız boşken çıkar, satır çalışan satırdır
                ("alıcı boş olabilir", 'kalıp D\n    n = 0\n    sol = boş\n    işlev ekle(x)\n        eğer bu.sol == boş ise bu.sol = D(x)\n'
                                       '        değilse bu.sol.ekle(x)\nk = D(5)\nk.ekle(3)\nk.ekle(1)\nyaz(k)\n', [])):
            with self.subTest(ad):
                _kod, uyarilar = self._uret(kod)
                self.assertEqual([int(re.search(r"Satır (\d+)", u).group(1)) for u in uyarilar], satirlar, uyarilar)
                for u in uyarilar:
                    self.assertIn("Bu satır çalışırsa hata verir: ", u)

    def test_kesin_calisan_hata_derlemeyi_durdurur(self):
        from petek.tur_cikarimi import TurCikarimHatasi
        for ad, kod, satir, ileti in (
                ("işlem", 'yaş = 5\nyaz("önce")\nyaz(yaş + "a")\n', 3, "Metin ile sayı doğrudan toplanamaz."),
                ("sıra", "işlev f(x)\n    döndür x[0]\nyaz(f(5))\n", 2, "sayı türünde indeks erişimi yapılamaz."),
                ("yerleşik", "yaz(json_çöz(5))\n", 1, "JSON çözme işlemi için metin gereklidir, sayı verildi."),
                ("yerleşik 2", "yaz(csv_çöz(5))\n", 1, "'csv_çöz' işlevi metin bekler, sayı verildi."),
                ("döngü", "işlev f(x)\n    döndür x\nher i içinde f(5)\n    yaz(i)\n", 3, "'sayı' üzerinde döngü kurulamaz.")):
            with self.subTest(ad):
                with self.assertRaises(TurCikarimHatasi) as h:
                    self._uret(kod)
                self.assertTrue(h.exception.kesin)
                self.assertEqual((h.exception.satir, h.exception.mesaj), (satir, ileti))


def _siralama_rastgele_deger(r, derinlik=0, mod="normal", sabit_der=None):
    """Rastgele liste karşılaştırma/sıralama programı için Petek değeri (iç içe dizi, Türkçe metin, kesir, mantık, boş)."""
    if mod == "kesir" and sabit_der is None:
        sabit_der = r.choice([1, 2])
    if (sabit_der is not None and derinlik >= sabit_der) or (sabit_der is None and (derinlik > 1 or (derinlik > 0 and r.random() < 0.65))):
        secenek = r.choice(["tam", "gercek", "mantik", "metin", "bos"]) if mod == "normal" else mod
        if secenek == "tam":
            return str(r.randint(-5, 5))
        if secenek == "gercek":
            return r.choice(["-1.5", "0.0", "0.5", "1.0", "2.5"])
        if secenek == "kesir":
            return r.choice(["kesir(1, 2)", "kesir(3, 2)", "kesir(-1, 3)", "kesir(2, 1)", "1", "0"])
        if secenek == "mantik":
            return r.choice(["doğru", "yanlış"])
        if secenek == "bos":
            return "boş"
        return '"' + r.choice(["c", "ç", "d", "g", "ğ", "ı", "i", "o", "ö", "s", "ş", "u", "ü", "a", "Ç", "Ş", "ca", "ça"]) + '"'
    uzunluk = r.randint(0, 3)
    return "[" + ", ".join(_siralama_rastgele_deger(r, derinlik + 1, mod=mod, sabit_der=sabit_der) for _ in range(uzunluk)) + "]"


def _siralama_rastgele_toplu_program(tohum, adet=22):
    import random
    r = random.Random(tohum)
    satirlar = []
    for k in range(adet):
        satirlar.append("dene")
        sec = r.random()
        if sec < 0.45:
            op = r.choice(["<", "<=", ">", ">="])
            ma = "kesir" if r.random() < 0.2 else "normal"
            mb = "kesir" if r.random() < 0.2 else "normal"
            a, b = _siralama_rastgele_deger(r, 0, mod=ma), _siralama_rastgele_deger(r, 0, mod=mb)
            satirlar.append(f'    yaz("P{k}", {a} {op} {b})')
        elif sec < 0.75:
            hom_mod = r.choice(["metin", "tam", "gercek", "mantik", "kesir"])
            el_say = r.randint(0, 4)
            ic_mod = "kesir" if hom_mod == "kesir" else ("normal" if r.random() < 0.4 else hom_mod)
            ogeler = [
                "[" + ", ".join(_siralama_rastgele_deger(r, 2, mod=(ic_mod if (i % 2 == 0 or ic_mod == "kesir") else "normal")) for i in range(r.randint(0, 3))) + "]"
                for _ in range(el_say)
            ]
            ters = ", ters: doğru" if r.random() < 0.3 else ""
            fn = r.choice(["sırala", "en_büyük", "en_küçük"])
            arg_ek = ters if fn == "sırala" else ""
            satirlar.append(f'    yaz("P{k}", {fn}([{", ".join(ogeler)}]{arg_ek}))')
        else:
            ogeler = []
            for _ in range(r.randint(1, 4)):
                m = r.choice(["c", "ç", "d", "Şen", "Can", "Çetin", "iğ", "ış"])
                ogeler.append(f'[{r.randint(-3, 3)}, "{m}", {r.randint(0, 2)}]')
            satirlar.append(f'    yaz("P{k}", sırala([{", ".join(ogeler)}], x => [x[0], x[1], -x[2]]))')
        satirlar.extend(("yakala h", f'    yaz("H{k}", h)'))
    return "\n".join(satirlar) + "\n"


class TestSiralamaVeMantikDerleme(unittest.TestCase):
    """Listelerin sırası, mantık değeriyle hesap ve yerleşiklerin sonradan derlenen biçimleri (basamağı değişken yuvarla,
    başlangıç değerli toplam ve çarpım, metin alan en_büyük, boş olabilen biçimle): derlenmiş program ↔ yorumlayıcı."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_degisken_basamak_baslangic_degeri_ve_en_uc(self):
        kod = (
            'işlev b(x)\n    eğer x < 0 ise döndür boş\n    döndür x\n'
            'işlev bmetin(x)\n    eğer x < 0 ise döndür boş\n    döndür "merhaba"\n'
            'n1 = 2; n2 = 2.0; n3 = kesir(4, 2); n4 = doğru; n5 = b(1); n6 = b(-1)\n'
            'yaz(yuvarla(1.2345, n1), yuvarla(1.2345, n2), yuvarla(1.2345, n3), yuvarla(3.6, 0), yuvarla(3.6, n5))\n'
            'dene\n    yaz(yuvarla(1.5, n4))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(yuvarla(1.5, n6))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(yuvarla(1.5, 1.5))\nyakala h\n    yaz(h)\n'
            'yaz(toplam([], 5), toplam([1, 2], 0.5), toplam([1, 2], kesir(1, 2)), çarpım([], 7), çarpım([2, 3], 0.5), çarpım([2, 3], kesir(1, 4)))\n'
            'yaz(toplam([kesir(1, 2)], 3), toplam([kesir(1, 2), kesir(1, 2)], kesir(1, 4)), toplam({kesir(1, 2), kesir(1, 3)}, 1))\n'
            'yaz(en_büyük(["ç", "d", "c"]), en_küçük(["ç", "d", "c"]), en_büyük([doğru, yanlış]), en_küçük([doğru, yanlış]))\n'
            'yaz(en_büyük("çdc"), en_küçük("çdc"), en_büyük({1, 9, 3}), en_küçük({1, 9, 3}), en_büyük("ab", "ç"), en_küçük("ab", "ç"))\n'
            'yaz(en_büyük(3, doğru), en_küçük(0, doğru))\n'
            'dene\n    yaz(en_büyük([]))\nyakala h\n    yaz(h)\n'
            'yaz(biçimle(bmetin(1), genişlik: 9), biçimle(b(3.1415), n1))\n'
            'dene\n    yaz(biçimle(b(-1), 2))\nyakala h\n    yaz(h)\n'
            'v = json_çöz("[[2], [1], \\{\\"a\\": 1\\}]")\n'
            'v2 = v[:2]\nsıralan(v2)\nyaz(v2)\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_yerlesik_bicim_") as td:
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("bicimler", kod, None)])
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_kosullu_tuzaklar_ve_iletiler(self):
        from petek.tur_cikarimi import TurCikarimHatasi
        from petek.c_arka_uc import c_uret_egitim
        with self.assertRaises(TurCikarimHatasi):
            c_uret_egitim("yaz(toplam([doğru]))\n")

        kod = (
            'işlev b(x)\n    eğer x < 0 ise döndür boş\n    döndür x\n'
            'v = json_çöz("[1, \\"x\\", [3, 1, 2], \\{\\"k\\": 2\\}]")\n'
            'dene\n    yaz(say({1, 2}))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(say({1, 2}, boş))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(say({1, 2}, b(-1)))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz({3, v[2]})\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(küme(v[2]))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(v[2] v[2] içinde)\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(kesir([3, 1, 2], boş))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(kesir(["b"], b(-1)))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(kes_böl(v[1], 2))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(kes_kalan(v[1], 2))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(yakın_mı(v[1], 1))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(bit_ve(v[1], 1))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(sola_kaydır(v[1], 1))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(logaritma(10, v[1]))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(en_büyük(v, 2))\nyakala h\n    yaz(h)\n'
            'dene\n    yaz(en_küçük(v, 2))\nyakala h\n    yaz(h)\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_kosullu_tuzak_") as td:
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("tuzak", kod, None)])
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_cikis_kodu(self):
        """Çıkış kodu çalışma anı değeri, boş olabilen değer ya da kesir olabilir; yanlış türde yorumlayıcının iletisi verilir."""
        bas = ("işlev v(x, n)\n    eğer n > 0 ise\n        döndür boş\n    döndür x\n"
               'sonuçlar = [{"kod": 3, "ad": "a"}, "x", kesir(4, 2), 1.5, doğru, boş, [1]]\n')
        vakalar = [("sozluk", bas + 'çıkış(sonuçlar[0]["kod"])\n', 3), ("kesir", bas + "çıkış(sonuçlar[2])\n", 2), ("belki", bas + "çıkış(v(5, 0))\n", 5),
                   ("metin", bas + 'yaz(1)\nçıkış("ab")\n', 1), ("belki_bos", bas + "çıkış(v(5, 1))\n", 1), ("belki_metin", bas + 'çıkış(v("a", 0))\n', 1),
                   *((f"tur{i}", bas + f"dene\n    çıkış(sonuçlar[{i}])\nyakala h\n    yaz(h)\nçıkış(sonuçlar[{i}])\n", 1) for i in (1, 3, 4, 5, 6))]
        with tempfile.TemporaryDirectory(prefix="petek_cikis_") as td:
            for ad, kod, y, sonuclar in _vakalari_isle(td, vakalar):
                self.assertEqual(y[0], kod, y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_islev_olmayan_ifadenin_cagrisi(self):
        """Koşullu yerde derlenir, ileti ve yer yorumlayıcıdakiyle aynıdır (')ince(5)' ekinde işleyicinin yeri)."""
        bas = "işlev f(x)\n    döndür x\nişlev belki(x)\n    eğer x > 0 ise\n        döndür x\nn = 5\nl = [1]\n"
        cagrilar = ("f(5)ince(n)", "f(5)ince([1, 2])", "f(5)ince(\n        belki(0))", "belki(1)ince(l[0])", "[1, 2](0)", '"a{n}"(1)', "l[0](1)(2)",
                    "belki(0)(1)", "(n + 1)()", "{1, 2}(1)", "f(5)(yaz(1))", "(x => x)(1)(2)", "[x her x için l](1)", "boş(1)")
        vakalar = [(f"c{i}", f'{bas}yaz("önce")\neğer argümanlar().uzunluk() == 0 ise\n    yaz({c})\n', None) for i, c in enumerate(cagrilar)]
        with tempfile.TemporaryDirectory(prefix="petek_cagri_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, vakalar):
                self.assertEqual(y[0], 1, y[1])
                self.assertIn("bir işlev değildir", y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)
        from petek.c_arka_uc import c_uret_egitim
        from petek.tur_cikarimi import TurCikarimHatasi
        for c in ("[1, 2](0)", "f(5)ince(3)", "(n + 1)()"):
            with self.subTest(c), self.assertRaisesRegex(TurCikarimHatasi, "Çağrılan değer bir işlev değildir"):
                c_uret_egitim(f"{bas}yaz({c})\n")

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_degeri_hic_olusmayan_ifadeden_sonrasi(self):
        """Hep hata fırlatan çağrıdan, tanımlanmamış addan ya da boş listenin öğesinden sonrasına sıra gelmez: oradaki hata derlemeyi
        durdurmaz. Çalışması kesin olmayan yerdeki (kısa işlevin gövdesi, 've'nin sağı) böyle bir ifade sonrasını etkilemez."""
        bas = 'işlev dur(x)\n    hata_fırlat("durdu {x}")\nkalıp K\n    a = 1\n    işlev dur()\n        hata_fırlat("k")\nl = [1, 2]\nb = []\nyaz("önce")\n'
        olenler = ("l2 = [1, dur(2)]", "x = {1: dur(1)}", "yaz(dur(1) + 1)", "yaz(l[dur(0)])", "her x içinde dur(1)\n    yaz(x)", "eğer dur(1) > 1 ise\n    yaz(1)",
                   "x = olmayan(3)", "x = [olmayanAd]", "k = K()\ny = [k.dur()]", "yaz(b[0])", "x = 5\nx.topla = dur(3)", "dur(1)(l[0])",
                   # Değeri hiç oluşmayan argümanla yerleşik çağrısına sıra gelmez: argüman sayısı ve türleri önemli değildir
                   "x = json_çöz(dur(1))", "x = [1]\nx = dizi(dur(1))", "yaz(arksinüs(dur(1), 5))", "yaz(büyük_harf(3, dur(1)))", "yaz(dur(1).json_çöz())")
        vakalar = [(f"o{i}", f'{bas}{d}\nyaz(l["0"])\nyaz("a" - 1)\n', None) for i, d in enumerate(olenler)]
        with tempfile.TemporaryDirectory(prefix="petek_olen_") as td:
            for ad, _b, y, sonuclar in _vakalari_isle(td, vakalar):
                self.assertEqual(y[0], 1, y[1])
                self.assertIn("önce", y[1])
                self.assertNotIn("tamsayı olmalıdır", y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad=ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)
        from petek.c_arka_uc import c_uret_egitim
        from petek.tur_cikarimi import TurCikarimHatasi
        for d in ("f = x => dur(x)", "x = l[0] > 5 ve dur(1)", "x = [dur(i) her i için b]"):
            with self.subTest(d), self.assertRaisesRegex(TurCikarimHatasi, "İndeks bir tamsayı olmalıdır"):
                c_uret_egitim(f'{bas}{d}\nyaz(l["0"])\n')

    def test_ogeye_atamada_kesin_hata(self):
        """'x[i] = v' ve 'x[i] += v' bu türlerle hep duruyorsa derlemede yorumlayıcının iletisi, ipucu ve yeriyle bildirilir."""
        from petek.c_arka_uc import c_uret_egitim
        from petek.tests.test_cevirici import _hata_ipucu
        from petek.tur_cikarimi import TurCikarimHatasi
        bas = "işlev f(a)\n    döndür a\nişlev v(a, n)\n    eğer n > 0 ise\n        döndür boş\n    döndür a\nkalıp K\n    a = 1\n"
        hedefler = ("boş", "5", "1.5", '"abc"', "{1, 2}", "f", "K()", "K", "[1, 2, 3]", "doğru", '{"a": 1}', "v(5, 0)", "[[1, 2], 5][0]", "[]")
        siralar = ("1", '"a"', "1.0", "boş", "[1]", "v(1, 0)", 'v("a", 0)', '[1, "a"][0]', "f", "doğru")
        kesin = 0
        for h, i, islec in itertools.product(hedefler, siralar, ("=", "+=")):
            kod = f"{bas}x = {h}\ni = {i}\nx[i] {islec} 7\n"
            with self.subTest(hedef=h, sira=i, islec=islec):
                try:
                    c_uret_egitim(kod)
                except TurCikarimHatasi as hata:
                    kesin += 1
                    self.assertTrue(hata.kesin, hata)
                    self.assertEqual((hata.mesaj, hata.ipucu, hata.satir), _hata_ipucu("yorumlayici", kod)[1:])
        self.assertGreater(kesin, 150)

    def test_numarali_yerlesige_yanlis_turde_arguman(self):
        """Kapı, istek ve süreç numarasının türü yanlışsa yorumlayıcının iletisi verilir. Öteki argümanın iletisi numaraya bağlıdır:
        türü baştan yanlışsa program derlenirken reddedilir."""
        cagrilar = ("http_dinle(X)", "http_bekle(X, 1)", 'http_başlık(X, "a")', "http_gövde(X)", 'http_yanıtla(X, 200, "a")', "http_kapat(X)",
                    'süreç_yaz(X, "a")', "süreç_oku(X)", "süreç_girdiyi_kapat(X)", "süreç_bitir(X, 1)")
        kod = "".join(f"dene\n    yaz({c.replace('X', d)})\nyakala h\n    yaz(h)\n" for c in cagrilar for d in ('"a"', "doğru", "[1]"))
        kod += 'her v içinde ["a", doğru, [1], {"a": 1}, boş]\n' + "".join(f"    dene\n        yaz({c.replace('X', 'v')})\n    yakala h\n        yaz(h)\n" for c in cagrilar)
        with tempfile.TemporaryDirectory(prefix="petek_numara_") as td:
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("numara", kod, None)])
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                with self.subTest(kip=kip):
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual(c, y)
        from petek.c_arka_uc import c_uret_egitim
        from petek.tur_cikarimi import TurCikarimHatasi
        for cagri in ('http_yanıtla(1, "200", "a")', "http_başlık(1, 5)", "süreç_yaz(1, 5)", 'süreç_oku(1, "a")'):
            with self.subTest(cagri), self.assertRaisesRegex(TurCikarimHatasi, " burada .* ister, .* verildi"):
                c_uret_egitim(f"dene\n    yaz({cagri})\nyakala h\n    yaz(h)\n")

    def test_toplamda_kesir_ile_gercek_sayi(self):
        """Kesirle toplanan gerçek sayı çalışırken tamsayı çıkarsa yorumlayıcının sonucu kesirdir, çıkmazsa gerçek sayıdır:
        sonucun türü çalışma anında belli olur."""
        kod = (
            'v = json_çöz("[1, 2, false, 0]")\nk = [kesir(1, 2), kesir(1, 3)]\nyaz(toplam(k, 0.5), çarpım([1.5, 2.5], kesir(1, 2)))\n'
            "yaz(toplam(k, v[3]), çarpım(v[:2], kesir(1, 2)), toplam(k, 2 ** 2), toplam(k, 1.0 + v[0]), toplam([0.25, 0.5], k[0]))\n"
            "x = çarpım(k, 3.0)\nyaz(x, tür(x), x == kesir(1, 2), x + 1)\n"
            "dene\n    yaz(toplam(k, v[2]))\nyakala h\n    yaz(h)\n"
        )
        with tempfile.TemporaryDirectory(prefix="petek_kesir_toplam_") as td:
            (_ad, _b, y, sonuclar), = _vakalari_isle(td, [("toplam", kod, None)], kipler=((),))
            self.assertEqual(y[0], 0, y[1])
            for kip, (d_rc, d_cikti), c in sonuclar:
                self.assertEqual(d_rc, 0, d_cikti)
                self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_ayrac_ve_bayt_listesi_calisma_ani_degeri(self):
        """csv_çöz ayracı ve bayt listesi çalışma anında belli olur; derleme dosya_bayt_yaz'ın iletilerini dosya yazmadan toplar."""
        kod = (
            'v = [[80, 101, 116.0], {1, 2}, "ab.bin", boş, [1, 256], [1, "a"], [1, doğru], [1, boş], [1.5], [kesir(130, 2)], [], ";", 5]\n'
            "her x içinde v\n"
            '    dene\n        yaz(csv_çöz("a;b,c\\n1;2,3", x))\n    yakala h\n        yaz(h)\n'
            "    dene\n        yaz(bayttan_metin(x))\n    yakala h\n        yaz(h)\n"
            '    dene\n        yaz(dosya_bayt_yaz("ab.bin", x), dosya_bayt_oku("ab.bin"))\n    yakala h\n        yaz(h)\n'
            "    dene\n        yaz(dosya_bayt_yaz(x, x))\n    yakala h\n        yaz(h)\n"
            'dosya_sil("ab.bin")\n'
        )
        with tempfile.TemporaryDirectory(prefix="petek_bayt_") as td:
            yol, ikili = os.path.join(td, "p.bal"), os.path.join(td, "p")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            y = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=60, cwd=td)
            d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili], capture_output=True, text=True, timeout=180, cwd=td)
            self.assertEqual((y.returncode, d.returncode), (0, 0), y.stderr + d.stdout + d.stderr)
            self.assertEqual(sorted(os.listdir(td)), ["p", "p.bal"])
            c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, cwd=td)
            self.assertEqual((c.returncode, c.stdout), (0, y.stdout))

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yerlesik_tek_basina_c_sozdizimi(self):
        """Her yerleşik programda tek başınayken de derlenir: üretilen C, yardımcılarının bildirimini kendisi getirir."""
        import concurrent.futures
        from petek.c_arka_uc import c_uret_egitim
        ornekler = [
            "yaz(1)", "yazdır(1)", "yaz(uzunluk([1]))", "a=[1]; ekle(a,2); yaz(a)",
            'a=[1,2]; yaz(çıkar(a), a)', "a=[1,2]; sil(a,0); yaz(a)", 'yaz(al({"a":1},"a",0))',
            'yaz(anahtarlar({"a":1}))', 'yaz(değerler({"a":1}))', "yaz(eşle([1], x=>x+1))",
            "yaz(süz([1,2], x=>x>1))", "a=[1,2]; süzül(a, x=>x>1); yaz(a)", "yaz(hepsi_mi([1]))",
            "yaz(herhangi_mi([1]))", "yaz(toplam([1]))", "yaz(toplam([1], 2))", "yaz(en_büyük([1,2]))",
            "yaz(en_büyük(1, 2))", "yaz(en_küçük([1,2]))", "yaz(en_küçük(1, 2))", "yaz(mutlak(-1))",
            "yaz(mutlak(doğru))", "yaz(karekök(4))", "yaz(çift_mi(2))", "yaz(tek_mi(3))",
            'yaz(boş_mu(boş))', 'yaz(değer_al("1"))', "yaz(metin(1))", "yaz(mantık(1))",
            'yaz(sayı("1"))', "yaz(dizi(1,2))", "yaz(liste(1,2))", "yaz(sözlük())",
            "yaz(aralık(1,3))", "yaz(rastgele(1, 5))", "yaz(tür(1))", 'doğrula(doğru, "ok")',
            'dene\n    hata_fırlat("x")\nyakala h\n    yaz(h)', "yaz(ters([1,2]))",
            "yaz(ekli([1],2))", 'yaz(kırp(" a "))', 'yaz(böl("a,b", ","))',
            'yaz(birleştir(["a","b"], ","))', 'yaz(değiştir("ab", "a", "c"))',
            'yaz(başlar_mı("ab", "a"))', 'yaz(biter_mi("ab", "b"))', 'yaz(bul("ab", "b"))',
            "yaz(yuvarla(1.5))", "yaz(yuvarla(1.5, 1))", "yaz(ortalama([1,2]))",
            "yaz(çarpım([2,3]))", "yaz(çarpım([2,3], 2))", "yaz(taban(1.5))", "yaz(tavan(1.5))",
            "yaz(pozitif_mi(1))", "yaz(negatif_mi(-1))", "yaz(asal_mı(7))", "yaz(tam_mı(1.0))",
            'yaz(sayı_mı(1))', 'yaz(metin_mi("a"))', "yaz(dizi_mi([]))", "yaz(sözlük_mü({}))",
            "yaz(mantık_mı(doğru))", "yaz(sırala([2,1]))", "a=[2,1]; sıralan(a); yaz(a)",
            'yaz(büyük_harf("a"))', 'yaz(küçük_harf("A"))', 'yaz(ek("ev", "de"))',
            'yaz(içerir_mi("ab", "a"))', "yaz(sayı_yaz(kesir(1,2)))", "yaz(sayı_okunuşu(kesir(1,2)))",
            'yaz(yazıdan_sayı("bir"))', "yaz(tekil([1,1]))", "a=[1,1]; tekilleş(a); yaz(a)",
            "a=[1]; terslen(a); yaz(a)", "a=[1]; temizlen(a); yaz(a)",
            'yaz(bayt_sayısı("a"))', 'yaz(baytlar("a"))', 'yaz(karakter_sayısı("a"))',
            'yaz(karakterler("a"))', "yaz(bayttan_metin([65]))",
            "yaz(sinüs(0), kosinüs(0), tanjant(0), arksinüs(0), arkkosinüs(1), arktanjant(1))",
            "yaz(ln(1), logaritma(10), üstel(0))", "yaz(yakın_mı(1.0, 1.0))",
            "yaz(kes_böl(7, 2), kes_kalan(7, 2))",
            "yaz(bit_ve(3, 1), bit_veya(1, 2), bit_özel_veya(3, 1), bit_değil(0), sola_kaydır(1, 2), sağa_kaydır(4, 1))",
            "yaz(zaman(), tarih(), zaman_damgası())", "bekle(0)", "yaz(kopya([1]))",
            "yaz(say([1,1], 1))", "yaz(grupla([1,2], x=>x%2))",
            "yaz(kesir(1,2), pay(kesir(1,2)), payda(kesir(1,2)), kesir_mi(kesir(1,2)))",
            "yaz(küme([1,2]), küme_mi(küme([1])), birleşim({1},{2}), kesişim({1},{1}), fark({1,2},{1}), alt_küme_mi({1},{1,2}))",
            'yaz(json_çöz("[1]"), json_metin([1]))', 'yaz(csv_çöz("a,b\\n1,2"))',
            "yaz(biçimle(1.5, 1))", "dene\n    çıkış(kesir(1,2))\nyakala h\n    yaz(h)",
            'hata_yaz("x")', "yaz(argümanlar())", 'yaz(ortam_al("PATH"))',
            'yaz(dosya_var_mı("/nonexistent"))', "yaz(grafik_çiz([1,2]))",
            "yaz(doğru < 2.5, kesir(1, 2) >= doğru)",
        ]
        with tempfile.TemporaryDirectory(prefix="petek_tekli_c_") as td:
            c_yollari = []
            for i, kod in enumerate(ornekler):
                yol = os.path.join(td, f"y{i}.c")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(c_uret_egitim(kod + "\n"))
                c_yollari.append((kod, yol))

            def denetle_c(item):
                kod, yol = item
                r = subprocess.run([C_DERLEYICI, "-std=c11", "-fsyntax-only", "-Werror=implicit-function-declaration", yol],
                                   capture_output=True, text=True, timeout=30)
                return kod, r.returncode, r.stderr

            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as havuz:
                for kod, rc, err in havuz.map(denetle_c, c_yollari):
                    with self.subTest(kod=kod):
                        self.assertEqual(rc, 0, err)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_liste_karsilastirma_ve_siralama(self):
        """En az 300 rastgele karşılaştırma/sıralama/en_büyük senaryosu (15 toplu program) yorumlayıcıyla birebir aynı."""
        toplam_senaryo = 0
        with tempfile.TemporaryDirectory(prefix="petek_rastgele_sira_") as td:
            partiler = []
            for i in range(15):
                partiler.append((f"s{i}", _siralama_rastgele_toplu_program(20261230 + i, 22), None))
                toplam_senaryo += 22
            self.assertGreaterEqual(toplam_senaryo, 300)
            for ad, _b, y, sonuclar in _vakalari_isle(td, partiler):
                self.assertEqual(y[0], 0, y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_rastgele_karisik_deger_ve_kaliplar(self):
        """En az 300 rastgele karma kalıp, işlev, küme, kesir ve karışık kap senaryosu (15 toplu program)
        yorumlayıcıyla birebir aynı sonucu verir."""
        toplam_senaryo = 0
        with tempfile.TemporaryDirectory(prefix="petek_rastgele_karisik_") as td:
            partiler = []
            for i in range(15):
                partiler.append((f"k{i}", _karisik_deger_rastgele_toplu_program(20261231 + i, 22), None))
                toplam_senaryo += 22
            self.assertGreaterEqual(toplam_senaryo, 300)
            for ad, _b, y, sonuclar in _vakalari_isle(td, partiler):
                self.assertEqual(y[0], 0, y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)


def _karisik_deger_rastgele_toplu_program(tohum, adet=22):
    """2–4 kalıplı, ortak/ayrık alan ve metotlu, işlev ve küme değerli, kesir ve karma listeli/sözlüklü rastgele program üretir."""
    import random
    r = random.Random(tohum)
    kalip_say = r.randint(2, 4)
    adlar = [f"Tur{tohum}_{i}" for i in range(kalip_say)]
    satirlar = []
    for i, kad in enumerate(adlar):
        satirlar.append(f"kalıp {kad}:")
        satirlar.append(f"    ortak = {i + 1}")
        if i % 2 == 0 or r.random() < 0.5:
            satirlar.append(f"    ozel = {(i + 1) * 10}")
        if i == 0:
            satirlar.append("    işlev olcum(bu, k = 1):")
            satirlar.append("        döndür bu.ortak * 10 + k")
        elif i == 1:
            satirlar.append("    işlev olcum(bu, k = 2, ek = 5):")
            satirlar.append("        döndür bu.ortak * 100 + k + ek")
        elif i % 2 == 0:
            satirlar.append("    işlev olcum(bu, k = 3):")
            satirlar.append("        döndür bu.ortak + k")
        satirlar.append(f"    işlev sadece_{i}(bu, v = 2):")
        satirlar.append("        döndür bu.ortak + v")
    satirlar.append("işlev dis_art(x, n = 1):\n    döndür x + n")
    satirlar.append(f"karma_liste = [{', '.join(a + '()' for a in adlar)}, {{1, 2}}, dis_art, (x, n = 3) => x * n, kesir(1, 2), \"metin\"]")
    satirlar.append(f'karma_sozluk = {{"k": {adlar[0]}(), "f": dis_art, "s": {{"a", "b"}}, "o": kesir(2, 3)}}')
    for k in range(adet):
        satirlar.append("dene")
        sec = r.random()
        if sec < 0.30:
            idx = r.randrange(len(adlar))
            op = r.choice(["olcum()", "olcum(k: 4)", "ortak", "ozel", f"sadece_{idx}()", f"sadece_{idx}(v: 7)"])
            satirlar.append(f'    nesneler = [{", ".join(a + "(" + str(j + k % 3) + ")" for j, a in enumerate(adlar))}]')
            satirlar.append(f'    hedef = nesneler[{r.randrange(len(adlar))}]')
            if r.random() < 0.35:
                satirlar.append(f'    hedef.ortak += {r.randint(1, 5)}')
            satirlar.append(f'    yaz("K{k}", hedef.{op}, nesneler[0].ortak)')
        elif sec < 0.55:
            idx = r.randrange(5 + len(adlar))
            el = f"karma_liste[{idx}]"
            eylem = r.choice([f"{el}(4)", f"{el}(n: 5, x: 2)" if idx == len(adlar) + 1 else f"{el}(4)", f"{el}.ortak", f"{el}.olcum()", f"metin({el})", f"tür({el})"])
            satirlar.append(f'    yaz("K{k}", {eylem})')
        elif sec < 0.80:
            kf = r.choice([
                f'kopya_s = kopya(karma_sozluk["s"]); kopya_s.ekle("y"); yaz("K{k}", birleşim(kopya_s, {{"a", "z"}}) == {{"a", "b", "y", "z"}}, "b" içinde kopya_s, uzunluk(kopya_s))',
                f'yeni_k = {{1, 2}}; k2 = karma_liste[{len(adlar)}]; yaz("K{k}", kesişim(yeni_k, k2), fark(k2, {{1}}), alt_küme_mi({{1}}, k2), sırala(k2), toplam(k2))',
                f'oran = karma_sozluk["o"]; yaz("K{k}", oran + 1, 2 * oran, pay(oran), payda(oran), oran == kesir(2, 3), oran < 1)',
            ])
            satirlar.append("    " + kf)
        else:
            satirlar.append('    k2 = kopya(karma_sozluk)')
            satirlar.append(f'    yaz("K{k}", k2["f"](10), k2["k"].ortak, k2["f"](n: 2, x: 3))')
        satirlar.extend(("yakala h", f'    yaz("H{k}", h)'))
    return "\n".join(satirlar) + "\n"


# Arıların süresine, sırasına ve programın bitişine bağlı programlar: (ad, kod, çıkış kodu, çıktı). Tarayıcıda arı başlatıldığı
# yerde bittiği için ortak tabloda (test_cevirici.ARI_VAKALARI) değildirler.
ARI_ZAMAN_VAKALARI = [
    ("aynı süre bekleyenler başladıkları sırayla uyanır",
     'başlayan, sıra = [], []\nişlev uyu(n, s)\n    ekle(başlayan, n)\n    bekle(s)\n    ekle(sıra, n)\n10 kez tekrarla\n    başlayan, sıra = [], []\n'
     '    l = [arı başlat uyu(n, 0.02) her n için [1, 2, 3, 4] içinde]\n    her a içinde l\n        a.bekle()\n    yaz(sıra == başlayan, uzunluk(sıra))\n'
     'sıra = []\nl = [arı başlat uyu(n, 0.4 - n * 0.1) her n için [1, 2, 3] içinde]\nbekle(0.5)\nyaz(sıra)\n',
     0, "doğru 4\n" * 10 + "[3, 2, 1]"),
    ("dolu kuyruğa koyan arı yer açılmasını bekler",
     'kuyruk = petek_kuyruğu(2)\nişlev üretici(ad, n)\n    1 .. n arası her i için\n        kuyruk.koy([ad, i])\n    döndür n\n'
     'arılar = [arı başlat üretici("a{i}", 5) her i için 1 .. 3]\nalınan = [kuyruk.al() her i için 1 .. 15]\n'
     'yaz([a.bekle() her a için arılar], kuyruk.boş_mu(), [x[1] her x için alınan eğer x[0] == "a2"])\n',
     0, "[5, 5, 5] doğru [1, 2, 3, 4, 5]"),
    ("süresi dolan bekleyiş ve ana program biterken uçan arı",
     'işlev uzun()\n    bekle(90)\n    yaz("hiç yazılmaz")\na = arı başlat uzun()\nyaz(a.bekle(0.01), a.bitti_mi(), a.sonuç(), a)\n',
     0, "boş yanlış boş <Arı uzun [uçuyor...]>"),
    ("hatayla biten programda uçan arı", 'işlev dön()\n    n = 0\n    doğru iken\n        n += 1\narı başlat dön()\nbekle(0.02)\nyaz(1 / 0)\n',
     1, None),
    ("kendi işinin bitmesini bekleyen arı", 'a = boş\nişlev kendini()\n    bekle(0.05)\n    döndür a.bekle()\na = arı başlat kendini()\nyaz(a.bekle())\n', 1, None),
    ("arıdan çıkış programı bitirir",
     'kalıp Kutu\n    ad: metin\n    işlev bırakılınca()\n        yaz("bırakıldı", bu.ad)\nişlev işle(x)\n    Kutu("arı") süresince k\n'
     '        dene\n            x == 1 ise çıkış(4)\n        yakala h\n            yaz("yakalanmaz")\n    döndür x\n'
     'yaz((arı başlat işle(0)).bekle())\narı başlat işle(1)\nbekle(90)\nyaz("buraya gelinmez")\n',
     4, "bırakıldı arı\n0\nbırakıldı arı"),
    ("arıda hatalı çıkış kodu", 'işlev f(k)\n    çıkış(k)\ndene\n    (arı başlat f("ab")).bekle()\nyakala h\n    yaz(h)\n(arı başlat f(260)).bekle()\n',
     4, "'çıkış' kodu bir tam sayı olmalıdır."),
]


@unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
class TestAriDerleme(unittest.TestCase):
    """'arı başlat', arı_başlat ve petek_kuyruğu derlenmiş programda (ortak çıktı vakaları: TestDortMotorVakalariDerleme)."""

    def test_sure_sira_ve_program_sonu(self):
        """Uçan arı beklenseydi koşular 90 sn sürer, süre sınırına takılırdı."""
        with tempfile.TemporaryDirectory(prefix="petek_ari_") as td:
            for ad, (kod, cikti), y, sonuclar in _vakalari_isle(td, [(v[0], v[1], v[2:]) for v in ARI_ZAMAN_VAKALARI]):
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)
                        self.assertEqual(c, (kod, y[1] if cikti is None else cikti))

    def test_yuklenen_dosyada(self):
        """Yüklenen dosyanın başlattığı arının ve kuyruğun hatası kendi dosyasının satırıyla görünür."""
        kovan = ('işlev böl_(a, b)\n    döndür a / b\nişlev başlat_(b)\n    döndür arı başlat böl_(1, b)\nkalıp İşçi\n    ad = "x"\n    işlev çalış(n)\n'
                 '        n > 2 ise\n            hata_fırlat("{bu.ad} yoruldu")\n        döndür n\nişlev kuyruktan(k)\n    döndür k.al(yanlış, "x")\n'
                 'işlev süre(a)\n    döndür a.bekle("y")\n')
        bas = 'kullan "is" m olarak\n'
        with tempfile.TemporaryDirectory(prefix="petek_ari_kovan_") as td:
            with open(os.path.join(td, "is.bal"), "w", encoding="utf-8") as f:
                f.write(kovan)
            for ad, _b, y, sonuclar in _vakalari_isle(td, [
                ("islev", bas + "yaz(m.başlat_(2).bekle())\nb = m.başlat_(0)\nb.bekle()\n", None),
                ("metot", bas + 'i = m.İşçi("Maya")\nyaz((arı başlat i.çalış(1)).bekle(), (arı başlat m.böl_(9, 3)).bekle())\n(arı başlat i.çalış(3)).bekle()\n', None),
                ("sure", bas + 'm.süre(arı başlat uzunluk("abc"))\n', None),
                ("kuyruk", bas + "m.kuyruktan(petek_kuyruğu())\n", None),
            ]):
                self.assertIn("is.bal - Satır", y[1])
                for kip, (d_rc, d_cikti), c in sonuclar:
                    with self.subTest(ad, kip=kip):
                        self.assertEqual(d_rc, 0, d_cikti)
                        self.assertEqual(c, y)

    def test_girdi_bekleyen_ari_kapanisi_tutmaz(self):
        """Program biterken bir arı 'oku'da bekliyorsa süreç yine de hemen kapanır."""
        kod = 'işlev sor()\n    döndür oku("> ")\narı başlat sor()\nbekle(0.05)\nyaz("bitti")\n'
        with tempfile.TemporaryDirectory(prefix="petek_ari_oku_") as td:
            yol, ikili = os.path.join(td, "a.bal"), os.path.join(td, "a")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertEqual(d_rc, 0, d_cikti)
            for komut in ([ikili], [sys.executable, ANA, yol], [sys.executable, ANA, "--hızlı", yol]):
                with self.subTest(komut[-1], motor=len(komut)):
                    with subprocess.Popen(komut, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                        try:
                            self.assertEqual(p.wait(timeout=30), 0)
                        finally:
                            p.kill()
                        self.assertEqual((p.stdout.read().decode(), p.stderr.read()), ("> bitti\n", b""))

    def test_acik_ret(self):
        bas = 'işlev kare(x)\n    döndür x * x\na = arı başlat kare(5)\n'
        with tempfile.TemporaryDirectory(prefix="petek_ari_ret_") as td:
            for ad, kod, ileti in (
                ("anahtar", bas + "s = {}\ns[a] = 1\n", "sözlük anahtarı olarak arı_görevi türü kullanılamaz (Satır 5)"),
                ("oge", bas + "k = {a}\n", "küme elemanı olarak arı_görevi türü kullanılamaz"),
                ("ayni_ad", bas + "işlev f(kare, x)\n    döndür arı başlat x.kare()\nyaz(f(y => y, 5).bekle())\n", "arıda '.kare(...)' çağrısı: 'kare' burada bir değişkenin de adı"),
            ):
                with self.subTest(ad):
                    yol = os.path.join(td, ad + ".bal")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    self.assertEqual(_yorumla(yol)[0], 0)
                    d_rc, d_cikti = _derle(yol, os.path.join(td, ad))
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor: " + ileti, d_cikti)


if __name__ == "__main__":
    unittest.main()
