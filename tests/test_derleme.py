"""Tür çıkarımlı derleme testleri (tür yazılmamış eğitim kodu → yerel ikili).

Her programda yorumlayıcının çıktısı ile derlenmiş ikilinin çıktısı birebir aynı olmalıdır.
Derlenemeyen yapılar açık "henüz derlenemiyor" iletisiyle reddedilmelidir; hiçbir durumda
yanlış çıktı ya da C derleyici hatası kabul edilmez.
"""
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


def _yorumla(yol, girdi=""):
    # Hata iletisi standart hataya, standart çıktı boşaltıldıktan sonra yazılır: ikisi art arda terminaldeki görünümdür
    r = subprocess.run([sys.executable, ANA, yol], capture_output=True, text=True, timeout=60, input=girdi)
    return r.returncode, _temizle(r.stdout + _uyarisiz(r.stderr))


def _derle(yol, ikili):
    d = subprocess.run([sys.executable, ANA, "derle", yol, "-o", ikili], capture_output=True, text=True, timeout=180,
                       stdin=subprocess.DEVNULL)
    return d.returncode, _temizle(d.stdout + d.stderr)


def _calistir(ikili, girdi=""):
    c = subprocess.run([ikili], capture_output=True, text=True, timeout=60, input=girdi)
    return c.returncode, _temizle(c.stdout + _uyarisiz(c.stderr))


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
        'yazdır(say([1, 2, 3]), say("çiçek"), say({"a": 1, "b": 2}), say([1, 2], boş), say({"a": 1}, boş))\n'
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

# Açık "henüz derlenemiyor" iletisiyle reddedilmesi gerekenler
RED_PROGRAMLAR = [
    # Aşama 3.4 açık retleri (Python TypeError / çapraz bool-sayı / S13 / metin dışı dosya yolu)
    ("a34_icerir_mi_metin_sayi", 'yazdır(içerir_mi("abc", 1))\n'),
    ("a34_icerir_mi_metin_bos", 'yazdır(içerir_mi("abc", boş))\n'),
    ("a34_icerir_mi_mantik_tam_liste", 'yazdır(içerir_mi([1, 2], doğru))\n'),
    ("a34_icerir_mi_mantik_tam_sozluk", 'yazdır(içerir_mi({1: "a"}, doğru))\n'),
    ("a34_icerir_mi_liste_anahtar_sozluk", 'yazdır(içerir_mi({"a": 1}, [1]))\n'),
    ("a34_siralan_s13_uc_arg_mantik", 'değişken l = [3, 1, 2]\nyazdır(sıralan(l, doğru, yanlış))\n'),
    ("a34_dosya_oku_sayi_yol", 'yazdır(dosya_oku(123))\n'),
    # Varsayılanlı metodu/işlevi değer olarak kullanma: işlev değeri sabit sayıda argümanla çağrılır (Aşama 3.2b kapsam dışı)
    ("bagli_metot_varsayilanli", 'kalıp K:\n    a = 1\n    işlev topla(bu, c = 10):\n        döndür bu.a + c\nk = K()\ndeğişken f = k.topla\nyazdır(f())\n'),
    ("tur_degisimi", "değişken x = 5\nx = \"a\"\nyazdır(x)\n"),
    # Bildirimden önceki yazma küresele gider; küresel başka türde olduğundan derlenemez (sessizce yerele yazılmaz)
    ("golge_yazma_tur_farki", "b = 1\nişlev f():\n    b = \"x\"\n    değişken b = \"y\"\n    yazdır(b)\nf()\nyazdır(b)\n"),
    ("karisik_liste", "değişken l = [1, \"a\"]\nyazdır(l)\n"),
    ("karisik_ic_ice_liste", "değişken m = [[1], [\"a\"]]\nyazdır(m)\n"),
    ("kendini_iceren_liste", "değişken l = []\nekle(l, l)\nyazdır(l)\n"),
    ("karsilikli_dongusel_liste", "değişken a = []\ndeğişken b = []\nekle(a, b)\nekle(b, a)\nyazdır(a)\n"),
    ("liste_kucuktur", "yazdır([1, 2] < [1, 3])\n"),
    ("toplam_ic_ice_liste", "yazdır(toplam([[1, 2], [3]]))\n"),
    ("sozluk_karisik_deger", "değişken s = {\"a\": 1, \"b\": \"x\"}\nyazdır(s)\n"),
    ("sozluk_karisik_anahtar", "değişken s = {1: \"a\", \"b\": \"c\"}\nyazdır(s)\n"),
    ("sozluk_kendini_iceren", "değişken s = {}\ns[\"a\"] = s\nyazdır(s)\n"),
    ("sozluk_nokta_erisim", "değişken s = {\"a\": 1}\nyazdır(s.a)\n"),
    ("kalip_ic_ice", "işlev f():\n    kalıp K:\n        x = 1\n    döndür 1\nyazdır(f())\n"),
    ("kalip_dinamik_dis_alan", "kalıp N:\n    x = 1\ndeğişken n = N()\nn.yeni = 2\n"),
    ("kalip_deger_olarak", "kalıp N:\n    x = 1\nyazdır(N)\n"),
    ("kalip_kucuktur", "kalıp N:\n    x = 1\nyazdır(N() < N())\n"),
    ("kalip_dis_liste_varsayilan", "değişken s = [1, 2]\nkalıp K:\n    l = s\nyazdır(K())\n"),
    ("s3_cift_ust_duzey_islev", "işlev f():\n    döndür 1\nişlev f():\n    döndür 2\nyazdır(f())\n"),
    ("s4_ufcs_bildirim_oncesi_golge", "işlev iki(x):\n    döndür x * 2\nişlev dene_f():\n    a = (5).iki()\n    değişken iki = x => x + 100\n    döndür a + (5).iki()\nyazdır(dene_f())\n"),
    ("kendini_iceren_islev", "değişken f = x => x(x)\nyazdır(f(f))\n"),
    ("farkli_param_sayisi_islev", "değişken f = x => x + 1\nf = (a, b) => a + b\nyazdır(f(1))\n"),
    ("islev_kucuktur", "değişken f = x => x\ndeğişken g = x => x\nyazdır(f < g)\n"),
    ("sayiyi_cagir", "değişken x = 5\nyazdır(x(3))\n"),
    # İşlev indekslenemez: 'f[i](5)' eskiden sessizce f(5) gibi çalışıyordu
    ("islev_indeksleme", "işlev f(x):\n    döndür x * 3\ni = 0\nyazdır(f[i](5))\n"),
    ("suzul_metin", "süzül(\"ab\", h => h == \"a\")\n"),
    ("belki_uyumsuz_tur", "değişken x = boş\nx = 5\nx = \"a\"\nyazdır(x)\n"),
    ("bos_kendini_iceren_liste", "değişken l = [boş]\nekle(l, l)\nyazdır(l)\n"),
    ("toplam_belki_listesi", "yazdır(toplam([1, boş]))\n"),
    ("karma_ve_degeri", "değişken x = 5\nyazdır(x ve \"a\")\n"),
    # Aşama 4.1 açık retler
    ("a41_bekle_metin", 'bekle("1")\n'),
    ("a41_say_mantik_sayi_capraz", "yazdır(say([1, 2], doğru))\n"),
    ("a41_grupla_liste_anahtar", "yazdır(grupla([1, 2], x => [x]))\n"),
    ("a41_grupla_sozluk_anahtar", 'yazdır(grupla([1, 2], x => {"a": x}))\n'),
    ("a41_grupla_kalip_anahtar", "kalıp K:\n    v = 1\nyazdır(grupla([1, 2], x => K(x)))\n"),
    ("a41_pi_golge_oncesi_okuma", "yazdır(pi)\ndeğişken pi = 5\nyazdır(pi)\n"),
    ("a41_pi_islev_dogrudan_atama", "işlev f():\n    PI = 3\n    döndür PI\nyazdır(f())\n"),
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
    ("ozyineleme_kuyruk_cagrisi_sonsuz", 'işlev f(n):\n    döndür f(n + 1)\nyazdır(f(0))\n', "yığın sınırı aşıldı"),
    ("tasma_64_bit", "değişken x = 1\n70 kez tekrarla:\n    x *= 2\nyazdır(x)\n", "64 bit"),
    ("negatif_us", "değişken e = -1\nyazdır(2 ** e)\n", "Negatif üs"),
    ("buyuk_gercek_taban_bolme", "değişken b = 10.0 ** 30\nyazdır(b // 1)\n", "64 bit"),
    ("s2_sabit_yeniden_tanim", "sabit x = 1\nsabit x = 2\nyazdır(x)\n", "bir sabittir"),
    ("s2_yerel_sabit_ezme", "işlev f():\n    sabit x = 1\n    değişken x = 2\n    döndür x\nyazdır(f())\n", "bir sabittir"),
    ("s5_metin_tekrar_tasma", 'yazdır("ab" * 4611686018427387904)\n', "derlenmiş programın sınırını aştı"),
    ("s6_sozluk_dongude_degisim", 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n', "sözlük boyutu değiştirilemez"),
    ("s9_sifir_negatif_us", "yazdır(0 ** -1)\n", "Sıfırın negatif kuvveti"),
    ("s10_dongusel_kalip_yazdir", "kalıp Dugum:\n    sonraki = boş\nd = Dugum()\nd.sonraki = d\nyazdır(d)\n", "döngüsel"),
    ("s14_tanimsiz_ufcs_alici_sirasi", "(1 / 0).olmayan()\n", "Sıfıra bölme"),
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
                self.assertIn("henüz derlenemiyor", d_cikti)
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
                    'm.PI = 6.28\n'
                    'yazdır("pi_snap:", m.PI)\n'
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
                ("dongusel_oz", {"ana.bal": 'kullan "ana"\n'}, "döngüsel"),
                ("cizim", {"ana.bal": 'kullan "cizim"\n'}, "arı çizim"),
                ("cizim_tr", {"ana.bal": 'kullan "çizim" olarak c\n'}, "arı çizim"),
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
                ("deger_ufcs", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nyazdır(mm.uzunluk())\n'}, "modül nesnesi değer olarak"),
                ("yeni_oge", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nmm.yeni = 1\n'}, "sonradan yeni öge ekleme"),
                ("islev_ata", {"m.bal": "işlev f():\n    döndür 1\n", "ana.bal": 'kullan "m" olarak mm\nmm.f = 2\n'}, "yeniden atanamaz"),
                ("takma_ezme", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nmm = 5\n'}, "hem modül hem"),
                ("takma_islev_ezme", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nişlev f():\n    mm = 5\nf()\n'}, "yeniden atanamaz"),
                ("cift_takma", {"m.bal": "x = 1\n", "ana.bal": 'kullan "m" olarak mm\nkullan "m" olarak mm\n'}, "birden fazla kez bağlanamaz"),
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
                r_rc, r_cikti = _yorumla(yol)
                c_rc, c_cikti = _calistir(ikili)
                self.assertEqual(c_cikti, r_cikti)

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
                    self.assertIn("henüz derlenemiyor", d_cikti)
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
        ("satir_basi_parantez", 'eğer yanlış ise\n    yazdır("içeride")\n(1 + 2) -> yazdır\n[4, 5] -> yazdır\n'),
    ]
    RED = [
        ("once_cagri_islev", "yazdır(f(1))\nişlev f(x) = x * 2\n", "'f' işlevi tanımlandığı satırdan önce kullanılıyor"),
        ("once_cagri_dolayli", "işlev g() = f(1)\nyazdır(g())\nişlev f(x) = x\n", "'f' işlevi tanımlandığı satırdan önce kullanılıyor"),
        ("once_cagri_kalip", "k = K()\nkalıp K\n    değişken x = 1\n", "'K' kalıbı tanımlandığı satırdan önce kullanılıyor"),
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
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    self.assertIn(parca, d_cikti)
                    self.assertFalse(os.path.exists(ikili))
                    r_rc, r_cikti = _yorumla(yol)
                    self.assertNotEqual(r_rc, 0)
                    self.assertIn("tanımlanmamış", r_cikti)



class TestZincirliKarsilastirmaDerleme(unittest.TestCase):
    """Zincirli karşılaştırma derleme hattında '(a < b) ve (b < c)' biçimine indirgenir; ortadaki terimde çağrı
    varsa açıkça reddedilir (ikinci okuma gözlenebilir olurdu)."""

    @unittest.skipUnless(_MPDEC_VAR and C_DERLEYICI, "libmpdec-dev ya da C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni_ve_cagrida_ret(self):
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
            red = os.path.join(td, "r.bal")
            with open(red, "w", encoding="utf-8") as f:
                f.write("işlev f(n) = n\nyazdır(1 < f(2) < 3)\n")
            d_rc, d_cikti = _derle(red, os.path.join(td, "r_ikili"))
            self.assertNotEqual(d_rc, 0)
            self.assertIn("ortadaki terim bir çağrı içeriyor", d_cikti)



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
KUME_RET_PROGRAMLARI = [
    ("l = [küme([1])]\nd = {e: 2 her e için l}\n", "sözlük anahtarı olarak küme[tam] türü kullanılamaz"),
    ("l = [[1, 2]]\nyazdır({e her e için l})\n", "küme elemanı olarak liste[tam] türü kullanılamaz"),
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

    def test_acik_retler(self):
        with tempfile.TemporaryDirectory(prefix="petek_kume_ret_") as td:
            for i, (kod, ileti) in enumerate(KUME_RET_PROGRAMLARI):
                with self.subTest(kod=kod):
                    yol, ikili = os.path.join(td, f"r{i}.bal"), os.path.join(td, f"r{i}_ikili")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    self.assertIn(ileti, d_cikti)
                    self.assertNotIn("error:", d_cikti)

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
KESIR_RET_PROGRAMLARI = [
    ("yazdır(kesir(1, 2) ** kesir(1, 2))\n", "kesir üs derlemede desteklenmiyor"),
    ("x = kesir(1, 2)\nx = 0.5\nyazdır(x)\n", "önce kesir"),
    ("yazdır([kesir(1, 2), 0.5])\n", "karışık liste türleri: kesir ve gerçek"),
]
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

    def test_acik_retler(self):
        with tempfile.TemporaryDirectory(prefix="petek_kesir_ret_") as td:
            for i, (kod, ileti) in enumerate(KESIR_RET_PROGRAMLARI):
                with self.subTest(kod=kod):
                    _yol, ikili, d = self._derle_calistir(td, f"r{i}", kod)
                    cikti = _temizle(d.stdout + d.stderr)
                    self.assertNotEqual(d.returncode, 0)
                    self.assertIn("henüz derlenemiyor", cikti)
                    self.assertIn(ileti, cikti)
                    self.assertNotIn("error:", cikti)
                    self.assertFalse(os.path.exists(ikili))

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

    def test_sozluk_ya_da_dizi_olmayan_veri_acikca_reddedilir(self):
        with tempfile.TemporaryDirectory(prefix="petek_grafik_ret_") as td:
            yol, ikili = os.path.join(td, "r.bal"), os.path.join(td, "r_ikili")
            with open(yol, "w", encoding="utf-8") as f:
                f.write('grafik_çiz("abc")\n')
            d_rc, d_cikti = _derle(yol, ikili)
            self.assertNotEqual(d_rc, 0)
            self.assertIn("'grafik_çiz' derlemede sözlük ya da dizi bekler", d_cikti)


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
CSV_RET_PROGRAMLARI = [
    ('s = csv_çöz("a,b\\n1,x\\n")\nyazdır(uzunluk(s[0]["b"]))\n', "CSV değeri türünün uzunluğu bulunamaz"),
    ('s = csv_çöz("a,b\\n1,x\\n")\nyazdır(s[0]["a"] + kesir(1, 2))\n', "CSV değeri ile kesir arasında '+' derlemede desteklenmiyor"),
    ('s = csv_çöz("a,b\\n1,x\\n")\nyazdır(s[0]["a"] == doğru)\n', "CSV değeri ile mantık derlemede karşılaştırılamaz"),
    ("yazdır(csv_çöz(5))\n", "'csv_çöz' derlemede metin bekler"),
]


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

    def test_acik_retler(self):
        with tempfile.TemporaryDirectory(prefix="petek_csv_ret_") as td:
            for i, (kod, ileti) in enumerate(CSV_RET_PROGRAMLARI):
                with self.subTest(kod=kod):
                    yol, ikili = os.path.join(td, f"r{i}.bal"), os.path.join(td, f"r{i}_ikili")
                    with open(yol, "w", encoding="utf-8") as f:
                        f.write(kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor", d_cikti)
                    self.assertIn(ileti, d_cikti)
                    self.assertNotIn("error:", d_cikti)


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
            ("yazdır(boş + 1)\n", 1, "'boş' ile 'sayı' toplanamaz.", "'metin()'"),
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
            # Açık ret kalanlar: sonucu değere bağlı işlem (2.0 * "ab" ve kesir(4, 2) * "ab" yorumlayıcıda çalışır) ve
            # türleri başka bir satırdaki çatışma yüzünden güvenilmez işlem (burada l[0] çalışma anında 5'tir)
            capisma = ("l = []\nişlev f()\n    ekle(l, 5)\n1 .. 2 arası her i için\n    eğer i == 2 ise\n"
                       "        yazdır(l[0] % 2)\n        ekle(l, [1])\n    eğer i == 1 ise\n        f()\n")
            for i, kod in enumerate(('x = 2.0\nyazdır(x * "ab")\n', 'k = kesir(4, 2)\nyazdır(k * "ab")\n', capisma)):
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
            # Sonucu değere bağlı olanlar açık ret kalır: 'belki' anahtar (burada boş, yorumlayıcıda çalışır) ve kurucu
            # anahtarı (liste boşsa hiç hesaplanmaz)
            for i, kod in enumerate(("işlev f(b)\n    eğer b ise\n        döndür [1]\n    döndür boş\n"
                                     's = {"x": 1}\nyazdır(f(yanlış) s içinde)\n',
                                     "l = [[1]]\nyazdır({e: 1 her e için l})\n")):
                with self.subTest(kod=kod):
                    yol, ikili = self._yaz(td, f"r{i}", kod)
                    d_rc, d_cikti = _derle(yol, ikili)
                    self.assertNotEqual(d_rc, 0)
                    self.assertIn("henüz derlenemiyor", d_cikti)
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
            # Farklı tür kolları derlemede açıkça reddedilir
            ky, ki = self._yaz(td, "ok_karma", 'yazdır((10 // 0) olmazsa "hata")\n')
            d_rc, d_cikti = _derle(ky, ki)
            self.assertNotEqual(d_rc, 0)
            self.assertIn("henüz derlenemiyor", d_cikti)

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
    """Kalıpta olmayan ad (okuma, çağrı, '_daş' adayı): derlenmiş program yorumlayıcıyla aynı iletiyi, 'Acaba ... mı
    demek istedin?' önerisini ve örnekteki adları verir. Kurucuda koşullu eklenen alanı olan kalıpta öneri çalışma anında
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
                    self.assertIn(f"Acaba '{oneri}' mı demek istedin?", c[1])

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
    bloktaki kısa işlev hata değişkenine erişirse ya da blokta aynı adla bildirim varsa açık ret. Tanımsız ad
    önerisinde hata değişkeni yalnız kendi bloğunda aday (eskiden ana programda her yerde aday sayılıyordu)."""

    @unittest.skipUnless(C_DERLEYICI, "C derleyicisi bulunamadı")
    def test_yorumlayici_ile_ayni_ya_da_acik_ret(self):
        from concurrent.futures import ThreadPoolExecutor
        from petek.tests.test_cevirici import YAKALA_YEREL_VAKALARI, YAKALA_ONERI_VAKALARI
        vakalar = [(ad, kod, ret) for ad, kod, _b, ret in YAKALA_YEREL_VAKALARI]
        # İç içe işlev derlemede desteklenmiyor (yakala'dan bağımsız açık ret)
        vakalar += [(ad, kod, ad == "ic_islev_disarida_tanimli") for ad, kod, _o in YAKALA_ONERI_VAKALARI]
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
                if ret:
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

    with ThreadPoolExecutor(max_workers=8) as havuz:
        return list(havuz.map(isle, vakalar))


# (ad, kod, beklenen): "ayni" derlenir ve iki sayı kipinde yorumlayıcıyla aynı çıktıyı verir; "ret" eskisi gibi
# 'henüz derlenemiyor' ile reddedilir (ad ayrılamaz: döngü dışında geçiyor, iç içe, küresel, kapanış, yerleşik ...).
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
     '    her y içinde [1]\n        yazdır(y)\n    her y içinde [2]\n        yazdır(yx)\nf()\n', "ayni"),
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
     '        yazdır(x)\n    yazdır(x)\nf()\n', "ret"),
    ("ic_ice_ayni_ad", 'işlev f()\n    her x içinde ["a", "b"]\n        her x içinde [1, 2]\n            yazdır(x)\n'
     '        yazdır(x)\nf()\n', "ret"),
    ("kuresel", 'x = 0\nişlev f()\n    her x içinde ["a"]\n        yazdır(x)\n    her x içinde [1]\n        yazdır(x)\n'
     'f()\n', "ret"),
    ("kapanis", 'işlev f()\n    l = []\n    her x içinde [1, 2]\n        l.ekle(() => x)\n    her x içinde ["a"]\n'
     '        yazdır(x)\n    yazdır(l[0]())\nf()\n', "ret"),
    ("islev_ust_duzey_degiskeni_okur", 'her x içinde ["a"]\n    yazdır(x)\nher x içinde [1]\n    yazdır(x)\n'
     'işlev g()\n    yazdır(x)\ng()\n', "ret"),
    ("kaynakta_onceki_deger", 'işlev f()\n    her x içinde [[1, 2], [3]]\n        yazdır(x)\n    her x içinde x\n'
     '        yazdır(x)\nf()\n', "ret"),
    ("yerlesik_ad", 'işlev f()\n    her uzunluk içinde ["a"]\n        yazdır(uzunluk)\n    her uzunluk içinde [1]\n'
     '        yazdır(uzunluk)\nf()\n', "ret"),
]


class TestDonguDegiskeniAyirmaDerleme(unittest.TestCase):
    """Aynı adı farklı türlerle bağlayan döngüler: ad yalnız döngü gövdelerinde kullanılıyorsa derleyici her döngünün
    değişkenini ayrı bir iç ada ($dN_x) çevirir ve program derlenir; derlenmiş program iki sayı kipinde yorumlayıcıyla
    aynı çıktıyı verir (tanımsız ad önerisi dahil). Ad ayrılamıyorsa (döngüden sonra okunuyor, iç içe, küresel,
    kapanış, yerleşik ...) eski davranış sürer: aynı türde aynı çıktı, farklı türde açık ret."""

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
        self.assertIn("Acaba 'y' mı demek istedin?", oneriler["oneri_islevde"])
        self.assertIn("Acaba 'ad' mı demek istedin?", oneriler["oneri_ana_programda"])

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
            "oneri_islevde": {"$d1_x", "$d2_x", "$d3_y", "$d4_y"},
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
               '        yazdır(x)\n    her x içinde [5]\n        yazdır(x * 2)\ng()\nher k içinde ["q"]\n'
               '    yazdır(k)\nher k içinde [6]\n    yazdır(k * 3)\nyazdır(kx)\n')
        kuresel = ('x = 0\nişlev say()\n    her x içinde [1]\n        yazdır(x)\n    her x içinde ["z"]\n'
                   '        yazdır(x)\n')
        with tempfile.TemporaryDirectory(prefix="petek_dongu_ayir_modul_") as td:
            with open(os.path.join(td, "araclar.bal"), "w", encoding="utf-8") as f:
                f.write(modul)
            with open(os.path.join(td, "kuresel.bal"), "w", encoding="utf-8") as f:
                f.write(kuresel)
            sonuclar = _vakalari_isle(td, [
                ("ana", ana, "ayni"),
                ("ana_kuresel", 'kullan "kuresel" olarak k\nk.say()\n', "ret"),
            ])
        for ad, beklenen, (r_rc, r_cikti), kipler in sonuclar:
            for kip, (d_rc, d_cikti), c in kipler:
                with self.subTest(ad, kip=kip):
                    if beklenen == "ret":
                        self.assertNotEqual(d_rc, 0)
                        self.assertIn("henüz derlenemiyor", d_cikti)
                        continue
                    self.assertEqual(d_rc, 0, d_cikti)
                    self.assertEqual((c[0], c[1]), (r_rc, r_cikti))
                    self.assertIn("Acaba 'k' mı demek istedin?", r_cikti)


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
     '    eğer n > 0 ise\n        döndür K()\n    döndür boş\nyazdır(al(1).ölç())\nyazdır(al(0).ölç())\n',
     'ret:iki dalın türü uyuşmalı'),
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
    ('bos_dali_derlenemez',
     'kalıp Yığın:\n    öğeler = []\n    işlev uzunluk()\n        döndür uzunluk(bu.öğeler)\n    işlev ekle(x)\n'
     '        bu.öğeler.ekle(x)\nişlev al(n)\n    eğer n > 0 ise\n        döndür Yığın()\n    döndür boş\n'
     'işlev arg(v)\n    yazdır("arg " + metin(v))\n    döndür v\ndeğişken y = al(1)\ny.ekle(arg(3))\n'
     'yazdır(y.uzunluk())\nyazdır(al(0).ekle(arg(9)))\n',
     'ret:ekle(boş, …) çağrılır ve bu dal derlenemiyor'),
]

class TestBosOlabilenAlicidaUfcsDerleme(unittest.TestCase):
    """Boş olabilen kalıp alıcısında aynı adlı kullanıcı işlevi ya da yerleşikle çakışan metot çağrısı: derleyici alıcıyı
    bir kez hesaplar; boşsa UFCS dalını (yerleşiğin boşla her değerde verdiği hata yorumlayıcının iletisiyle çalışma anı
    tuzağıdır), değilse metodu çalıştırır. Sonuç aynı adlı değişkenin atanmışlığına bağlıysa (yerel/küresel değişken,
    işlev tutan değişken, kalıp), dalların türü uyuşmuyorsa ya da boş dalı derlenemiyorsa açıkça reddedilir."""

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
        self.assertIn("'say' işlevi dizi, metin veya sözlük bekliyor, boş verildi.", yorum["takma_adli_modul"][1])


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
         "Acaba 'sıra' mı demek istedin?"),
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
                          "6: İndeks sınırların dışında: 5", "7: 'işlev' bir işlev değildir (boş türünde).",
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


if __name__ == "__main__":
    unittest.main()
