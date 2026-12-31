"""
test_ogretici_motor.py - Petek Çevrimdışı Güvenli Motor (ogretici_motor.js) Denklik Testleri

Temel güvence: çevrimdışı tarayıcı motoru bir programı ya başvuru yorumlayıcısıyla
(web.petek_kodu_calistir) BİREBİR aynı sonuçla çalıştırır (basarili, cikti, hata, cizim_svg)
ya da 'destek: false' ile açıkça reddeder; asla sessizce farklı çıktı ya da iç motor hatası vermez.
"""

import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

MEVCUT_DIZIN = Path(__file__).resolve().parent.parent

if "petek" not in sys.modules:
    import importlib.util
    _init = MEVCUT_DIZIN / "__init__.py"
    if _init.exists():
        _spec = importlib.util.spec_from_file_location("petek", str(_init), submodule_search_locations=[str(MEVCUT_DIZIN)])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

from petek import ayristirici, belirtec, hata, ogretici, web
from petek.tests.test_cevirici import YENI_SOZDIZIMI_VAKALARI
from petek.tests.test_ornekler import ari_sirasini_duzenle

NODE = shutil.which("node")


def _node_toplu_calistir(motor_js, kodlar, islev="calistir"):
    """Verilen kod listesini tek bir Node.js sürecinde PetekMotoru.<islev> ile çalıştırır."""
    betik = motor_js + f"""
const fs = require("fs");
const girdiler = JSON.parse(fs.readFileSync(0, "utf8"));
const sonuclar = girdiler.map(kod => globalThis.PetekMotoru.{islev}(kod));
process.stdout.write(JSON.stringify(sonuclar));
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(betik)
        tf_yol = tf.name
    try:
        proc = subprocess.run(
            [NODE, tf_yol],
            input=json.dumps(kodlar, ensure_ascii=False),
            text=True,
            capture_output=True,
            timeout=120,
        )
    finally:
        os.unlink(tf_yol)
    if proc.returncode != 0:
        raise AssertionError(f"Node.js hata kodu {proc.returncode}:\n{proc.stderr[:2000]}")
    return json.loads(proc.stdout)


def _py_ast_json(dugum, anahtar=None):
    """Python AST düğümünü ogretici_motor.js:ayristirJson ile aynı JSON şemasına dönüştürür."""
    if dugum is None or isinstance(dugum, (bool, str)):
        return dugum
    if isinstance(dugum, int):
        konum = anahtar in ("satir", "sutun") or (anahtar or "").endswith(("_satir", "_sutun"))
        return dugum if konum else {"tam": str(dugum)}
    if isinstance(dugum, Decimal):
        return {"ondalik": str(dugum)}
    if isinstance(dugum, (list, tuple)):
        return [_py_ast_json(x) for x in dugum]
    if isinstance(dugum, dict):
        return {k: _py_ast_json(v, k) for k, v in dugum.items()}
    if isinstance(dugum, ayristirici.Dugum):
        sonuc = {"_dugum": type(dugum).__name__}
        for k, v in vars(dugum).items():
            if isinstance(v, ayristirici.TurDugumu) or k == "parametre_turleri":
                v = {} if k == "parametre_turleri" else None  # motor tür bildirimini ayrıştırır, ağaçta tutmaz
            sonuc[k] = _py_ast_json(v, k)
        return sonuc
    return repr(dugum)


def _rastgele_program_uret(rnd):
    """Çevrimdışı motor denkliğini sınamak için deterministik rastgele eğitim programı üretir."""
    sayilar = ["a", "b", "çay"]
    metinler = ["m", "şu"]
    listeler = ["l"]
    satirlar = [
        f"değişken a = {rnd.randint(-4, 10)}",
        f"değişken b = {rnd.choice(['0.5', '2.5', '0.1', '3', '-2', '1.25'])}",
        f"değişken çay = {rnd.randint(1, 7)}",
        "değişken m = " + rnd.choice(['"arı"', '"Çam"', '"İzmir"', '""']),
        "değişken şu = " + rnd.choice(['"bal"', '"çiçek"', '"a b"']),
        f"değişken l = [{', '.join(str(rnd.randint(-3, 9)) for _ in range(rnd.randint(1, 4)))}]",
        'değişken s = {"x": 1, "y": 2}',
        "işlev hesap(p, q = 2):",
        "    eğer p > q ise:",
        "        döndür p * 2 - q",
        "    değilse:",
        "        döndür p + q",
    ]
    def sayi_if(d=0):
        r = rnd.random()
        if d > 1 or r < 0.4:
            return rnd.choice(sayilar + [str(rnd.randint(-3, 8)), "0.5", "1.5"])
        if r < 0.75:
            op = rnd.choice(["+", "-", "*", "//", "%", "/"])
            return f"({sayi_if(d + 1)} {op} {sayi_if(d + 1)})"
        if r < 0.88:
            return f"hesap({sayi_if(d + 1)})"
        return f"uzunluk({rnd.choice(['l', 'm', 's'])})"

    for _ in range(rnd.randint(4, 8)):
        k = rnd.random()
        if k < 0.22:
            satirlar.append(f"{rnd.choice(sayilar)} {rnd.choice(['=', '+=', '-='])} {sayi_if()}")
        elif k < 0.36:
            satirlar.append(f"yazdır({sayi_if()}, {rnd.choice(metinler)}, l)")
        elif k < 0.48:
            satirlar.append(f"ekle(l, {sayi_if()})")
        elif k < 0.60:
            satirlar.append(f"yazdır(l[{rnd.choice(['0', '-1'])}], l[0:2], sırala(l))")
        elif k < 0.72:
            satirlar.append(f"yazdır([x * 2 her x için l içinde eğer x > 0], {rnd.choice(metinler)} < {rnd.choice(metinler)})")
        elif k < 0.84:
            satirlar.append('s["z"] = ' + sayi_if())
            satirlar.append('yazdır(s, "z" içinde s)')
        else:
            bas, bit = rnd.randint(1, 3), rnd.randint(2, 5)
            satirlar.append(f"{bas} .. {bit} arası her k için:")
            satirlar.append("    a += k")
    satirlar.append('yazdır(a, b, çay, m, l, s, "{a:den}")')
    return "\n".join(satirlar) + "\n"


@unittest.skipUnless(NODE, "Node.js kurulu değil; çevrimdışı JS motoru testleri atlandı.")
class TestOgreticiMotor(unittest.TestCase):
    """ogretici_motor.js ≡ web.petek_kodu_calistir denklik ve güvenlik testleri."""

    @classmethod
    def setUpClass(cls):
        cls.motor_js = ogretici.motor_js_uret()

    def _denklik_dogrula(self, ornekler, red_yasak=False, rastgele_izin=False):
        kodlar = [kod for _, kod in ornekler]
        js_sonuclar = _node_toplu_calistir(self.motor_js, kodlar, islev="calistir")
        reddedilen = 0
        for (ad, kod), js_r in zip(ornekler, js_sonuclar):
            if not js_r.get("destek", True):
                neden = js_r.get("neden", "")
                self.assertNotIn("iç motor hatası", neden, f"[{ad}] iç motor hatası: {neden}")
                if red_yasak:
                    self.fail(f"[{ad}] desteklenmeli ama reddedildi: {neden}")
                reddedilen += 1
                continue
            py_r = web.petek_kodu_calistir(kod)
            if js_r.get("zaman_asimi") or "Zaman Aşımı" in py_r["hata"]:
                continue
            self.assertEqual(py_r["basarili"], js_r["basarili"], f"[{ad}] basarili farkı\nPY: {py_r}\nJS: {js_r}")
            self.assertEqual(py_r["hata"], js_r["hata"], f"[{ad}] hata farkı\nPY: {py_r['hata']!r}\nJS: {js_r['hata']!r}")
            self.assertEqual(py_r["cizim_svg"], js_r["cizim_svg"], f"[{ad}] cizim_svg farkı")
            if js_r.get("rastgele") and rastgele_izin:
                self.assertEqual(len(py_r["cikti"].splitlines()), len(js_r["cikti"].splitlines()), f"[{ad}] rastgele satır sayısı farkı")
                continue
            py_cikti, js_cikti = py_r["cikti"], js_r["cikti"]
            if "arı başlat" in kod:
                # Yorumlayıcıda arılar iş parçacığıdır: satırlarının sırası zamanlamaya bağlıdır
                py_cikti, js_cikti = ("\n".join(ari_sirasini_duzenle(c.split("\n"))) for c in (py_cikti, js_cikti))
            self.assertEqual(py_cikti, js_cikti, f"[{ad}] cikti farkı\nPY: {py_r['cikti']!r}\nJS: {js_r['cikti']!r}")
        return reddedilen

    def test_01_oniki_ders_cozumu_esitligi(self):
        """12 etkileşimli dersin çözümleri çevrimdışı motorda başvuruyla birebir aynı çalışır."""
        dersler = [(d["id"], d["cozum_kodu"]) for d in ogretici.DERSLER]
        self.assertGreaterEqual(len(dersler), 12)
        self._denklik_dogrula(dersler, red_yasak=True)

        # 6. ders özellikle doğrulanır (eski kırık motorda tırnaklar ve sıralama bozuktu)
        ders_06 = next(d["cozum_kodu"] for d in ogretici.DERSLER if d["id"] == "ders_06")
        js_r = _node_toplu_calistir(self.motor_js, [ders_06])[0]
        self.assertTrue(js_r["basarili"])
        self.assertEqual(
            js_r["cikti"],
            'İlk çiçek: Lavanta\nSıralı liste: ["Akasya", "Kekik", "Kestane", "Lavanta"]',
        )

    def test_02_rehber_ve_oyun_alani_ornekleri_esitligi(self):
        """Web oyun alanı örneklerinin hepsi çevrimdışı motorda birebir çalışır; Rehber'in (docs/ belgeleri)
        'Editörde Dene' örnekleri ya birebir çalışır ya da açıkça reddedilir (sistem kipi, trigonometri gibi)."""
        web_ornekleri = [(f"web:{k}", v["kod"]) for k, v in web.ORNEKLER.items()]
        self._denklik_dogrula(web_ornekleri, red_yasak=True, rastgele_izin=True)
        # Çevrimdışı motorda arıların sırası belirlidir: her arı, başlatıldığı yerde sonuna kadar çalışır
        arilar = _node_toplu_calistir(self.motor_js, [web.ORNEKLER["arilar"]["kod"]])[0]["cikti"]
        self.assertEqual([s.split()[1] for s in arilar.splitlines() if s.startswith("📦")], ["Maya", "Vızvız"])
        rehber = [(f"rehber:{k}", kod) for k, kod in ogretici.rehber_ornekleri()]
        self.assertGreater(len(rehber), 70)
        reddedilen = self._denklik_dogrula(rehber, red_yasak=False, rastgele_izin=True)
        # Yayımlanan öğreticide 'Editörde Dene' çoğunlukla çalışmalı (bugün 101 örneğin hepsi çalışıyor)
        self.assertLessEqual(reddedilen, len(rehber) // 20, "Rehber örneklerinin çoğu çevrimdışı motorda reddediliyor")

    def test_03_ornekler_dizini_denkligi(self):
        """ornekler/*.bal dosyaları ya başvuruyla birebir aynı sonucu verir ya da açıkça reddedilir."""
        ornekler = []
        for yol in sorted(glob.glob(str(MEVCUT_DIZIN / "ornekler" / "*.bal"))):
            with open(yol, encoding="utf-8") as f:
                ornekler.append((os.path.basename(yol), f.read()))
        self.assertGreater(len(ornekler), 0)
        self._denklik_dogrula(ornekler, red_yasak=False, rastgele_izin=True)

    def test_04_ast_esitligi(self):
        """Çevrimdışı motorun sözdizim çözümleyicisi Python AST'siyle satır/sütun dahil birebir aynı ağacı üretir."""
        ornekler = [(f"ders:{d['id']}", d["cozum_kodu"]) for d in ogretici.DERSLER]
        ornekler += [(f"web:{k}", v["kod"]) for k, v in web.ORNEKLER.items()]
        ornekler += [
            ("kume_ve_ulestirme", "yazdır([x ** 2 her x için 1 .. 10 ikişer eğer x > 3])\n"),
            ("parcali_ve_kosul", 'işlev f(p):\n    p >= 50 ise "geçti"\n    yoksa "kaldı"\nyazdır(f(60), boş boşsa 7)\n'),
            ("bicimli_ek", 'a = 15\nyazdır("{a:den} fazla {{süslü}}")\n'),
            ("kisa_islev_boru", "yazdır(5 -> (x => x * 2) -> (x => x + 1))\n"),
            ("adim_asil_bicim", "2 .. 10 arası 2 adım her çift için\n    yazdır(çift)\ndeğişken k = 3\n10 .. 1 arası -k adım her i için\n    yazdır(i)\n1 .. 7 arası (k - 1) adım her j için:\n    yazdır(j)\n1 .. 5 adım 2 arası her a için\n    yazdır(a)\n1 .. 5 arası adım 2 her b için\n    yazdır(b)\n1 .. 5 arası her c için adım 2\n    yazdır(c)\n1 .. 6 arası üçer her d için\n    yazdır(d)\n"),
        ]
        js_sonuclar = _node_toplu_calistir(self.motor_js, [k for _, k in ornekler], islev="ayristirJson")
        for (ad, kod), js_r in zip(ornekler, js_sonuclar):
            self.assertNotIn("ic_hata", js_r, f"[{ad}] AST iç hata: {js_r}")
            self.assertNotIn("destek_disi", js_r, f"[{ad}] AST destek dışı: {js_r}")
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = ayristirici.SozdizimCozumleyici(
                sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=sc.kaynak_kod
            ).ayristir()
            self.assertEqual(_py_ast_json(py_ast), js_r["ast"], f"[{ad}] AST uyuşmazlığı")

        # Rehber örnekleri: çevrimdışı motorun bilerek reddettiği yazımlar (sistem kipi) dışında
        # birebir aynı ağaç; bilerek sözdizimi hatası gösteren örnekte iki çözümleyici de hata verir
        rehber = ogretici.rehber_ornekleri()
        denetlenen = 0
        js_sonuclar = _node_toplu_calistir(self.motor_js, [k for _, k in rehber], islev="ayristirJson")
        for (ad, kod), js_r in zip(rehber, js_sonuclar):
            self.assertNotIn("ic_hata", js_r, f"[rehber:{ad}] AST iç hata: {js_r}")
            if "destek_disi" in js_r:
                continue
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            if "hata" in js_r:
                with self.assertRaises(hata.PetekHatasi, msg=f"[rehber:{ad}] yalnız JS hata verdi: {js_r['hata']}"):
                    ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>",
                                                    kaynak_kod=sc.kaynak_kod).ayristir()
                continue
            py_ast = ayristirici.SozdizimCozumleyici(
                sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=sc.kaynak_kod
            ).ayristir()
            self.assertEqual(_py_ast_json(py_ast), js_r["ast"], f"[rehber:{ad}] AST uyuşmazlığı")
            denetlenen += 1
        self.assertGreater(denetlenen, 70)

    def test_05_dil_ve_kose_durumlari_esitligi(self):
        """Ondalık, Türkçe sıralama/ek, 1-tabanlı dilim, kalıp, JSON, kuyruk, hata ve uyarı denkliği."""
        koseler = [
            ("ondalik_kesinlik", "yazdır(0.1 + 0.2 == 0.3, 1 / 3, -7.5 // 2, -7.5 % 2, karekök(2), yuvarla(2.5), yuvarla(3.5))"),
            ("bool_sayi", 'yazdır(sayı(doğru), sayı(yanlış), doğru + 1, yanlış < doğru, doğru == 1.0, sayı("3,14"))'),
            ("yazidan_sayi", 'yazdır(sayı("kırk iki"), sayı("eksi üç tam yüzde beş"), sayı("iki virgül sıfır beş"), sayı("onda yedi"))'),
            ("turkce_sira_ek", 'yazdır(sırala(["z", "ç", "c", "ğ", "g", "ı", "i", "I", "İ", "ş", "s"]), ek(15, "den"), ek("kitap", "i"), ek("saat", "e"), ek("Ankara", "e"))'),
            ("sifir_tabanli_dilim_emoji", 'm = "a🐝b🍯c"\nyazdır(m[1], m[-2], m[1:4], m[::-1], uzunluk(m))'),
            ("kalip_ve_kapanis", 'kalıp P:\n    x = 1\n    y = 2\np = P(y: 9)\nişlev sayac(n):\n    işlev art():\n        n = n + 1\n        döndür n\n    döndür art\ns = sayac(5)\nyazdır(p, s(), s())'),
            ("hal_eki_ve_ufcs", 'işlev aktar(kaynak, hedef):\n    döndür "{kaynak}->{hedef}"\nyazdır(aktar(hedefe: "B", kaynaktan: "A"), "  İSTANBUL ".kırp().küçük_harf())'),
            ("kume_kurucu_iki_bicim", "s = [1, 2, 3, 4]\nyazdır([x ** 2 her x için s içinde eğer x > 2], [s içindeki her x için eğer x > 2 ise x ** 2])"),
            ("json_ve_kuyruk", 'k = petek_kuyruğu()\nk.koy(json_metin({"ad": "İğne", "v": [1, 2.5, doğru, boş]}, 2))\nc = json_çöz(k.al())\nyazdır(c["ad"], c["v"], k.bos_mu(), k.boyut(), k.al(yanlış))'),
            ("cizim_ve_svg", 'çizim_temizle()\nrenk("mavi")\nileri(30)\nsola_dön(45)\nileri(20)\ngit(5, -10)\nyazdır(konum(), açı())'),
            ("cizim_buyuk_olcek", 'git(1000, 600)\ngit(-800, -400)\nrenk("#00ff88")\n1 .. 40 arası her i için\n    ileri(i * 7)\n    sağa_dön(59)\nyazdır(konum())'),
            ("cizim_yatay_dikey", 'kalem_kaldır()\ngit(30, 0)\nkalem_indir()\ngeri(60)\nsola_dön(90)\npetek_çiz(12.5)\nyazdır(açı())'),
            ("dene_yakala_dogrula", 'dene:\n    doğrula(yanlış, "beklenen pat")\nyakala h:\n    yazdır("yakalandı:", h)'),
            ("hata_kosulda_atama", "eğer x = 5 ise:\n    yazdır(1)"),
            ("hata_virgullu_ondalik", "x = 3,5"),
            ("hata_sira_uzunluk", "yazdır([1, 2][0], [1, 2][2])"),
            ("hata_turkce_oneri", "değişken çiçek = 5\nyazdır(çiçeği)"),
            ("hata_ingilizce_anahtar", "if 1 == 1:\n    yazdır(1)"),
            ("hata_sabit_degismez", "sabit s = 1\ns = 2"),
            ("hata_kapali_dosya", 'dosya_oku("a.txt")'),
            ("uyari_kapsam_ve_bos_aralik", "x = 1\nişlev f():\n    x = 2\nf()\n5 .. 1 arası her i için:\n    yazdır(i)\nyazdır(x)"),
            ("hata_sozluk_nokta_okuma", 's = {"a": 1}\nyazdır(s.a)'),
            ("hata_sozluk_nokta_atama", 's = {"a": 1}\ns.a = 2'),
            ("hata_sozluk_nokta_cagri", 's = {"f": x => x}\nyazdır(s.f(1))'),
            ("hata_eski_yoksa_kaldirildi", 'yazdır(boş yoksa 7)'),
            ("hata_eklen_kaldirildi", 'l = [1]\neklen(l, 2)'),
            ("hata_eklen_ufcs_kaldirildi", 'l = [1]\nl.eklen(2)'),
            # rastgele_fark2 (2026-11-25): boş metne ek (Python'da "" in "aeı..." doğrudur) ve konumlu sözlük hatası
            ("ek_bos_metin", 'şu = ""\nyazdır("{şu:le}|{şu:den}|{şu:i}|{şu:in}|{şu:e}|{şu:ler}")'),
            ("hata_sozluk_bilesik_eksik_anahtar", 's = {"x": 1}\ns["y"] += 1'),
            ("bilesik_atama_eski_deger_once", 'l = [1]\nişlev f():\n    l[0] = 100\n    döndür 1\nl[0] += f()\nyazdır(l)'),
            # Kullanıcı kararları (2026-11-27): 'son' yok, bloklar girintiyle biter; adım 'arası N adım'
            ("adim_asil_bicim_ve_eski_yerler", "2 .. 10 arası 2 adım her çift için\n    yazdır(çift)\ndeğişken k = 3\n10 .. 1 arası -k adım her i için\n    yazdır(i)\n1 .. 7 arası (k - 1) adım her j için:\n    yazdır(j)\n1 .. 5 adım 2 arası her a için\n    yazdır(a)\n1 .. 5 arası adım 2 her b için\n    yazdır(b)\n1 .. 5 arası her c için adım 2\n    yazdır(c)\n1 .. 6 arası üçer her d için\n    yazdır(d)\n"),
            ("hata_son_kaldirildi", "eğer doğru ise\n    yazdır(1)\nson"),
            ("hata_son_tek_satir_bos_islev", "işlev f() son"),
            ("son_yumusak_ad", "son = [4, 5][-1]\nyazdır(son + 1)"),
            ("bos_blok_bos_ile", "eğer doğru ise\n    boş\nyazdır(1)"),
            ("hata_girintisiz_secim", "x = 1\nx değerine göre\n1 ise yazdır(1)"),
            ("uyari_degisken_negatif_adim_ve_ipuclari", "değişken k = 2\n10 .. 1 arası -k adım her i için:\n    yazdır(i)\n5 .. 1 arası her j için:\n    yazdır(j)\nyazdır(aralık(4, 2))"),
        ]
        self._denklik_dogrula(koseler, red_yasak=True)

    def test_06_desteklenmeyenler_acikca_reddedilir(self):
        """Desteklenmeyen yapılar asla yanlış çıktı vermez; açık uyarı ile reddedilir."""
        reddedilecekler = [
            ("sistem_kipi", "# kip: sistem\ndeğişken x: tam32 = 1\nyazdır(x)\n"),
            ("ondalik_alt_tasma", "yazdır(0.1 ** 1000010 > 0)\n"),
            ("desteklenmeyen_yerlesik", "yazdır(bayttan_metin([65]))\n"),
            ("desteklenmeyen_yerlesik_geri_cagir", "yazdır(eşle([[65], [66]], bayttan_metin))\n"),
            ("saat_ve_tarih", "yazdır(tarih(), zaman())\n"),
            ("bos_kuyruk_bekle", "k = petek_kuyruğu()\nyazdır(k.al())\n"),
            ("dolu_kuyruk_bekle", "k = petek_kuyruğu(1)\nk.koy(1)\nk.koy(2)\n"),
            ("gecersiz_json", 'json_çöz("{bozuk")\n'),
            ("ascii_disi_siralama", 'yazdır("α" < "β")\n'),
        ]
        js_sonuclar = _node_toplu_calistir(self.motor_js, [k for _, k in reddedilecekler])
        for (ad, _), js_r in zip(reddedilecekler, js_sonuclar):
            self.assertFalse(js_r["basarili"], f"[{ad}] basarili=False olmalı")
            self.assertFalse(js_r.get("destek", True), f"[{ad}] destek=False ile reddedilmeli: {js_r}")
            self.assertNotIn("iç motor hatası", js_r.get("neden", ""), f"[{ad}] iç motor hatası olmamalı")
            self.assertIn("Çevrimdışı motor bu programı çalıştıramıyor", js_r["hata"])

    def test_07_html_dosyalari_gomulu_motor_calisir(self):
        """docs/ogretici.html ve petek_oyun_alani.html içindeki gömülü motorlar file:// gibi çalışır."""
        ders_06 = next(d["cozum_kodu"] for d in ogretici.DERSLER if d["id"] == "ders_06")
        vm_betigi = """
const vm = require("vm");
const fs = require("fs");
const veri = JSON.parse(fs.readFileSync(0, "utf8"));
function saplama() {
  const f = function () { return saplama(); };
  return new Proxy(f, {
    get: (t, k) => (k === Symbol.toPrimitive ? () => "" : (k === "length" ? 0 : (k === "then" ? undefined : saplama()))),
    set: () => true, apply: () => saplama(), construct: () => saplama(),
  });
}
const ctx = {
  console, document: saplama(),
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  navigator: saplama(), fetch: () => Promise.reject(new Error("offline")),
  setTimeout: () => 0, clearTimeout: () => 0, setInterval: () => 0, clearInterval: () => 0,
  requestAnimationFrame: () => 0, alert: () => {},
  addEventListener: () => {}, removeEventListener: () => {},
  location: { protocol: "file:", pathname: "/docs/ogretici.html", href: "", hash: "" },
  history: saplama(), URL: URL,
};
ctx.window = ctx; ctx.globalThis = ctx;
vm.createContext(ctx);
for (let i = 0; i < veri.scripts.length; i++) {
  vm.runInContext(veri.scripts[i], ctx, { filename: "script_" + i + ".js" });
}
const fn = ctx.yerelPetekCalistir || ctx.PetekMotoru.calistir;
process.stdout.write(JSON.stringify(veri.kodlar.map(k => fn(k))));
"""
        kodlar = [ders_06, "yazdır(0.1 + 0.2 == 0.3)", "işlev f(x) = x + 1\nyazdır(f(1)ma(doğru), f(1)me(yanlış))"]
        beklenenler = [web.petek_kodu_calistir(k) for k in kodlar]

        for yol in (MEVCUT_DIZIN / "docs" / "ogretici.html", MEVCUT_DIZIN / "petek_oyun_alani.html"):
            icerik = yol.read_text(encoding="utf-8")
            scripts = re.findall(r"<script[^>]*>(.*?)</script>", icerik, flags=re.S | re.I)
            self.assertEqual(len(scripts), 2, f"{yol.name} 2 script bloğu içermeli")
            proc = subprocess.run(
                [NODE, "-e", vm_betigi],
                input=json.dumps({"scripts": scripts, "kodlar": kodlar}, ensure_ascii=False),
                text=True,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, f"{yol.name} VM hatası:\n{proc.stderr}")
            sonuclar = json.loads(proc.stdout)
            for py_r, js_r in zip(beklenenler, sonuclar):
                self.assertEqual(py_r["basarili"], js_r["basarili"], yol.name)
                self.assertEqual(py_r["cikti"], js_r["cikti"], yol.name)
                self.assertEqual(py_r["hata"], js_r["hata"], yol.name)

    def test_08_rastgele_diferansiyel_denklik(self):
        """Sabit tohumlu 60 rastgele eğitim programında 0 fark ve 0 iç motor hatası."""
        ornekler = [(f"rand_{i}", _rastgele_program_uret(random.Random(20261124 + i))) for i in range(60)]
        self._denklik_dogrula(ornekler, red_yasak=False)

    def test_09_s2_s6_s9_s13_denetim_denkligi(self):
        """Denetim bulguları (S2, S6, S9, S13) için çevrimdışı JS motoru ≡ başvuru yorumlayıcısı."""
        programlar = [
            ("s2_sabit_yeniden", "sabit x = 1\nsabit x = 2\n"),
            ("s2_yerel_sabit_degisken", "işlev f():\n    sabit x = 1\n    değişken x = 2\nf()\n"),
            ("s2_yerel_sabit_yalitim", "işlev f():\n    sabit x = 10\n    döndür x\nişlev g():\n    x = 20\n    döndür x\nyazdır(f(), g())\n"),
            ("s6_sozluk_degisim", 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n'),
            ("s6_sozluk_kir", 's = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n    kır\nyazdır(uzunluk(s))\n'),
            ("s9_sifir_neg_tam", "yazdır(0 ** -1)\n"),
            ("s9_sifir_neg_ondalik", "yazdır(0.0 ** -1.0)\n"),
            ("s13_sirala_kisayol", "yazdır(sırala([1, 3, 2], doğru), sırala([1, 3, 2], ters: doğru))\n"),
            ("s13_sirala_uc_arg_hata", "yazdır(sırala([1, 3, 2], doğru, yanlış))\n"),
        ]
        self._denklik_dogrula(programlar, red_yasak=True)

    def test_10_engelli_cagri_denkligi_ve_ast(self):
        """Çağrı engelleme eki ')ma'/'me' için çevrimdışı JS motoru ≡ başvuru yorumlayıcısı (çalışma + hata + AST)."""
        programlar = [
            (
                "eng_temel_kisa_devre",
                'log = []\n'
                'işlev vur(h):\n    ekle(log, h)\n    döndür 7\n'
                'işlev k_y():\n    ekle(log, "k")\n    döndür yanlış\n'
                'yazdır(vur("a")ma(doğru), vur("b")me(yanlış), vur(1 / 0)ma(doğru), olmayan_fn()ma(doğru), boş.metot()me(1), vur("c")ma(k_y()))\n'
                'yazdır(log)\n',
            ),
            (
                "eng_kalip_ufcs_adli_boru_kapanis_dene",
                'kalıp K:\n    m = 0\n    işlev v(a, b = 2):\n        döndür a + b + bu.m\n'
                'işlev iki(x) = x * 2\n'
                'k = K(m: 0)\n'
                'r1 = k.v(1, b: 3)ma(k.m == 0)\n'
                'k.m = 5\n'
                'r2 = k.v(b: 3, a: 1)me(k.m == 0)\n'
                'r3 = (4).iki()ma(yanlış)\n'
                'r4 = (4).iki()ma(doğru) boşsa 99\n'
                'x = boş\n'
                'r5 = x |> iki()me(x == boş)\n'
                'r6 = 6 |> iki()ma(yanlış)\n'
                'f = t => iki(t)ma(t < 5)\n'
                'r7 = "{iki(3)ma(doğru)}|{iki(3)ma(yanlış)}"\n'
                'ma = 4\n'
                'işlev me(v) = v + ma\n'
                'yazdır(r1, r2, r3, r4, r5, r6, f(2), f(6), r7, ma, me(3)ma(yanlış), me(3)me(doğru))\n'
                'dene\n    yazdır(iki(1 / 0)ma(doğru))\nyakala e\n    yazdır("H")\n',
            ),
            (
                "eng_ari_baslat",
                'say = 0\n'
                'işlev isci(x):\n    say += 1\n    döndür x + 1\n'
                'g1 = arı başlat isci(5)ma(doğru)\n'
                'g2 = arı başlat isci(5)ma(yanlış)\n'
                'yazdır(g1, g2.bekle(), say)\n',
            ),
            ("eng_hata_bosluk_sol_p", "vur()ma (doğru)\n"),
            ("eng_hata_parantezsiz", "vur()me\n"),
            ("eng_hata_bos_kosul", "vur()ma()\n"),
            ("eng_hata_virgul", "vur()me(a, b)\n"),
            ("eng_hata_cift_zincir", "vur()ma(a)me(b)\n"),
            ("eng_hata_atama", "vur()ma(doğru) = 1\n"),
        ]
        self._denklik_dogrula(programlar, red_yasak=True)

        # Python AST ≡ JS AST birebir doğrulaması
        ast_kodlar = [
            "vur()ma(yas < 18)\n",
            "oyuncu.vur(hedef, guc: 2)me(oyuncu.mermi == 0)\n",
            "isim |> kaydet(20)me(isim == boş)\n",
            "arı başlat vur(1)ma(kosul)\n",
        ]
        js_astler = _node_toplu_calistir(self.motor_js, ast_kodlar, islev="ayristirJson")
        for kod, js_ast in zip(ast_kodlar, js_astler):
            self.assertNotIn("ic_hata", js_ast, f"JS AST iç hata: {js_ast}")
            self.assertNotIn("destek_disi", js_ast, f"JS AST destek dışı: {js_ast}")
            coz = belirtec.SozcukCozumleyici(kod)
            py_ast = ayristirici.SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
            self.assertEqual(js_ast["ast"], _py_ast_json(py_ast), f"AST farkı ({kod!r})")


    def test_11_yeni_sozdizimi_denkligi_ve_ast(self):
        """';' ayırıcı, çoklu atama, seçim aralık/çoklu deseni, değer üreten seçim ifadesi ve boru '_' için
        çevrimdışı JS motoru ≡ başvuru yorumlayıcısı (çıktı, hata iletisi, satır/sütun) ve Python AST ≡ JS AST."""
        self._denklik_dogrula(YENI_SOZDIZIMI_VAKALARI, red_yasak=True)

        ayristirilabilir = []
        for ad, kod in YENI_SOZDIZIMI_VAKALARI:
            coz = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            try:
                py_ast = ayristirici.SozdizimCozumleyici(
                    coz.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=coz.kaynak_kod
                ).ayristir()
            except hata.PetekHatasi:
                continue
            ayristirilabilir.append((ad, kod, _py_ast_json(py_ast)))
        self.assertGreater(len(ayristirilabilir), 50)
        js_astler = _node_toplu_calistir(self.motor_js, [k for _, k, _ in ayristirilabilir], islev="ayristirJson")
        for (ad, _kod, py_json), js_r in zip(ayristirilabilir, js_astler):
            self.assertNotIn("ic_hata", js_r, f"[{ad}] AST iç hata: {js_r}")
            self.assertEqual(js_r.get("ast"), py_json, f"[{ad}] AST uyuşmazlığı")

    def test_12_turkce_hata_iletileri_denkligi(self):
        """Çalışma anı hataları Türkçe (2026-11-30): Python'un sürüme bağlı İngilizce iletileri yüzünden eskiden
        çevrimdışı motorun açıkça reddettiği durumlar artık aynı Türkçe iletiyle (ipucu dahil) çalışır."""
        vakalar = [
            ("buyuk_harf_bos", "büyük_harf(boş)"),
            ("kucuk_harf_sayi", "yazdır(küçük_harf(5))"),
            ("icerir_metin_sayi", 'yazdır(içerir_mi("abc", 5))'),
            ("sozluk_anahtar_dizi", "s = {}\ns[[1]] = 2"),
            ("icinde_sozluk_dizi", 'yazdır([1] içinde {"a": 1})'),
            ("icerir_sozluk_dizi", 'yazdır(içerir_mi({"a": 1}, [1]))'),
            ("cikar_sozluk_dizi", 'yazdır(çıkar({"a": 1}, [1]))'),
            ("dene_yakala", 'dene\n    büyük_harf([1])\nyakala e\n    yazdır("yakalandı:", e)'),
            ("bilesik_atama_dizi_anahtar", "değişken s = {}\ns[[1]] += 1"),
            ("sozluk_okuma_dizi_anahtar", 's = {"a": 1}\nyazdır(s[[1]])'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_13_python_dilimi_ve_yonlendiren_ipuclari(self):
        """Python dilimi l[a:b:k] (2026-12-01): iki motor aynı sonucu ve AST'yi verir; eski '[a .. b]' dilimi,
        'm[1, 2]' ve '[0] * 3' için yönlendiren ipuçları (öneri metni dahil) birebir aynıdır."""
        vakalar = [
            ("dilim_temel", 'l = [10, 20, 30, 40, 50]\nyazdır(l[1:3], l[:2], l[3:], l[:], l[::-1], l[::2], l[-2:], l[1:-1], l[4:0:-1])'),
            ("dilim_metin_ve_bos_uc", 'm = "çağrı şen"\nb = boş\nyazdır(m[0:3], m[-3:], m[::-1], m[b:2], m[1:b], m[10:20])'),
            ("dilim_uzaklik_adi", "uzaklık = 1\nl = [1, 2, 3]\nyazdır(l[uzaklık:3], l[uzaklık: 2])"),
            ("dilim_adim_sifir", "l = [1, 2]\nyazdır(l[0:2:0])"),
            ("eski_dilim_sabit", "l = [1, 2, 3]\nyazdır(l[1 .. 2])"),
            ("eski_dilim_son", "l = [1, 2, 3]\nyazdır(l[0 .. -1], 1)"),
            ("eski_dilim_ters", "l = [1, 2, 3]\nyazdır(l[.. adım -1])"),
            ("eski_dilim_ulestirme", "l = [1, 2, 3, 4, 5]\nyazdır(l[0 .. 4 ikişer])"),
            ("eski_dilim_ifade", "l = [1, 2, 3]\nyazdır(l[0 .. uzunluk(l) - 1])"),
            ("eski_dilim_degisken_adim", "l = [1, 2, 3]\nk = 1\nyazdır(l[0 .. 2 adım k])"),
            ("cok_boyut_virgul", "m = [[1, 2], [3, 4]]\nyazdır(m[1, 0])"),
            ("liste_carpimi", "yazdır([0] * 3)"),
            ("liste_carpimi_ters", 'yazdır(4 * [" "])'),
            ("liste_carpimi_genel", "yazdır([1, 2] * 2)"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        kodlar = ["l = [1, 2, 3]\nyazdır(l[1:], l[:2], l[::-1], l[0:3:2], l[a:b:c])\n", "m = [[1]]\nyazdır(m[0][0:1])\n"]
        js_sonuclar = _node_toplu_calistir(self.motor_js, kodlar, islev="ayristirJson")
        for kod, js_r in zip(kodlar, js_sonuclar):
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir()
            self.assertEqual(js_r.get("ast"), _py_ast_json(py_ast), kod)

    def test_14_inceleme_turu2_denkligi(self):
        """2026-12-04 incelemesinin düzeltmeleri çevrimdışı motorda birebir: Petek biçimli ipuçları, görünmez
        belirteçler, sabit üzerine tanım konumu, bu/kendisi, satır başı parantez, mantık değerinin metin biçimi."""
        kodlar = [
            's = {"a": 1, "b": 2}\nyazdır(s["c"])\n',
            "s = {doğru: 1, boş: 2}\nyazdır(s[yanlış])\n",
            "s = {1.5: 1, 2.25: 3}\nçıkar(s, 7.5)\n",
            "kalıp N\n    değişken x = 0\n    işlev f()\n        döndür 1\nn = N()\nyazdır(n.y)\n",
            "s = {doğru: 1}\ns[yanlış] += 1\n",
            'kullan "cizim"\nrenk(doğru)\n',
            "x = \n", "x = (1 +\n", 'yazdır("{1 +}")\n', "l = [1]\nl içinden\n",
            "sabit f = 1\nişlev f()\n    döndür 2\n",
            "sabit K = 1\nkalıp K\n    değişken x = 1\n",
            'sabit cizim = 1\nkullan "cizim"\n',
            "kalıp K\n    değişken x = 1\n    işlev f(bu)\n        döndür kendisi.x\nyazdır(K().f())\n",
            "kalıp K\n    değişken x = 1\n    işlev f(kendisi)\n        döndür bu.x\nyazdır(K().f())\n",
            "kalıp K\n    değişken x = 1\n    işlev f(bu, kendisi)\n        döndür bu.x + kendisi\nyazdır(K().f(10))\n",
            "kalıp K\n    değişken x = 1\n    işlev f(a, kendisi)\n        döndür bu.x + a + kendisi\nyazdır(K().f(10, 100))\n",
            'eğer yanlış ise\n    yazdır("içeride")\n(1 + 2) -> yazdır\n[4, 5] -> yazdır\n',
            "döndür 5\n",  # ('hata döndür' sistem kipi yapısıdır; çevrimdışı motor onu açıkça reddeder)
            'yazdır(sayı(doğru), tür(sayı(doğru)), sayı(yanlış))\nyazdır(ek(doğru, "den"), ek(boş, "de"))\n'
            'yazdır(doğru içinde "doğru söz", boş içinde "boşluk")\n'
            'yazdır(böl("a1b1c", 1), birleştir(["x", "y"], doğru))\n'
            'yazdır(değiştir("a1a", 1, 2), başlar_mı("doğru!", doğru), biter_mi("hep boş", boş))\n',
        ]
        self._denklik_dogrula([(f"inceleme2_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_15_zincirli_karsilastirma_denkligi_ve_ast(self):
        """Zincirli karşılaştırma çevrimdışı motorda yorumlayıcıyla birebir; AST'deki 'zincirli' işareti de aynı."""
        kodlar = [
            "x = 50\nyazdır(0 < x < 10, 10 > 5 > 1, 1 < 2 < 3 < 4, 1 < 3 < 2 < 4, 1 == 1 != 2)\n",
            'işlev f(n)\n    yazdır("f", n)\n    döndür n\nyazdır(f(1) < f(2) < f(3))\nyazdır(f(3) < f(2) < f(10))\n',
            "yazdır((1 < 2) == doğru)\nl = [3, 7, 1]\nyazdır([x her x için l içinde eğer 2 < x < 8])\n",
            'yazdır(1 < 2 < "a")\n',
        ]
        self._denklik_dogrula([(f"zincir_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)
        for kod in kodlar:
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir()
            self.assertEqual(js_r.get("ast"), _py_ast_json(py_ast), kod)

    def test_16_rakam_ayraci_denkligi(self):
        """Rakam ayracı ve hatalı yazımları çevrimdışı motorda yorumlayıcıyla birebir."""
        kodlar = [
            "yazdır(1_000_000, 3.141_592, 1_0 + 2_0, -2_5, 0.000_1)\n1 .. 1_0 arası 3 adım her i için\n    yazdır(i)\n",
            "yazdır(1__000)\n", "yazdır(1_000_)\n", "x = 5_kat\n", "yazdır(2'şer)\n",
        ]
        self._denklik_dogrula([(f"ayrac_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_17_islev_ornekleri_denkligi_ve_ast(self):
        """'örnekler:' bloğu çevrimdışı motorda da atlanır; ayrıştırma hataları ve AST yorumlayıcıyla birebir."""
        kodlar = [
            'işlev kare(x)\n    döndür x * x\nörnekler:\n    kare(3) == 9\n    0 < kare(2) < 5\n'
            'işlev selam(ad) = "Merhaba {ad}"\nornekler\n    selam("Ali") == "Merhaba Ali"\nyazdır(kare(4))\n',
            "x = 1\nörnekler:\n    x == 1\n",
            "işlev f()\n    örnekler:\n        f() == 1\n",
            "işlev f() = 1\nörnekler:\n    y = 2\n",
            "örnekler = [1, 2]\nyazdır(örnekler)\n",
        ]
        self._denklik_dogrula([(f"ornekler_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)
        js_r = _node_toplu_calistir(self.motor_js, [kodlar[0]], islev="ayristirJson")[0]
        sc = belirtec.SozcukCozumleyici(kodlar[0], dosya_adi="<oyun_alanı>")
        py_ast = ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kodlar[0]).ayristir()
        self.assertEqual(js_r.get("ast"), _py_ast_json(py_ast))

    def test_18_bicimle_denkligi(self):
        """biçimle çevrimdışı motorda yorumlayıcıyla birebir (28 basamağı aşan quantize açıkça reddedilir)."""
        from petek.tests.test_petek import BICIMLE_KOD, BICIMLE_HATALARI
        kodlar = [BICIMLE_KOD] + [k for k, _ in BICIMLE_HATALARI[:4]]
        self._denklik_dogrula([(f"bicimle_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_19_kume_denkligi_ve_ast(self):
        """Küme türü çevrimdışı motorda yorumlayıcıyla birebir (json_metin(küme) açıkça reddedilir); AST de aynı."""
        from petek.tests.test_petek import KUME_KOD, KUME_HATALARI
        kodlar = [KUME_KOD] + [k for k, _ in KUME_HATALARI]
        self._denklik_dogrula([(f"kume_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)
        for kod in ("A = {1, 2, 3}\nyazdır(A)\n", "yazdır({1, 2: 3})\n"):
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            try:
                py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir())
            except hata.PetekHatasi:
                py_ast = None
            self.assertEqual(js_r.get("ast"), py_ast, kod)

    def test_20_kesir_denkligi(self):
        """Kesin kesir aritmetiği çevrimdışı motorda yorumlayıcıyla birebir (anahtar eşitliği ve sıralama dahil)."""
        from petek.tests.test_petek import KESIR_KOD, KESIR_HATALARI
        kodlar = [KESIR_KOD] + [k for k, _ in KESIR_HATALARI]
        self._denklik_dogrula([(f"kesir_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_21_grafik_denkligi(self):
        """grafik_çiz düz metin olduğu için çevrimdışı motorda birebir; csv_oku güvenli kipte aynı iletiyle kapalı."""
        from petek.tests.test_petek import GRAFIK_KOD, GRAFIK_HATALARI
        kodlar = [GRAFIK_KOD] + [k for k, _ in GRAFIK_HATALARI] + ['csv_oku("veri.csv")\n']
        self._denklik_dogrula([(f"grafik_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_22_kume_kurucu_denkligi_ve_ast(self):
        """Küme kurucu {ifade her x için ...} çevrimdışı motorda yorumlayıcıyla birebir; AST (kume bayrağı) de aynı."""
        kodlar = [
            'yazdır({x % 3 her x için 1 .. 10 arası}, {x her x için [3, 1, 3] içinde eğer x > 0}, {h her h için "arı" içinde})\n'
            'yazdır({["a", "b", "a"] içindeki her h için h + "!"}, {[1, 2, 3] içindeki her x için eğer x > 1 ise x % 2})\n'
            'k = {x * x her x için küme([-2, 2, 3]) içinde}\nyazdır(k, tür(k), uzunluk(k), {x her x için [] içinde}, {}, {1, 2})\n',
            "yazdır({[x] her x için [1, 2] içinde})\n",
            "yazdır({x her x için [1] içinde)\n",
        ]
        self._denklik_dogrula([(f"kume_kurucu_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)
        for kod in kodlar[:2] + ["yazdır([x her x için 1 .. 3 arası], [[1] içindeki her y için y])\n"]:
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir())
            self.assertEqual(js_r.get("ast"), py_ast, kod)

    def test_23_atamada_son_takili_icinde_denkligi_ve_ast(self):
        """Var olan hedefe atamada son takılı 'içinde' çevrimdışı motorda yorumlayıcıyla birebir; AST de aynı."""
        from petek.tests.test_petek import ICINDE_ATAMA_KOD, ICINDE_ATAMA_HATALARI
        kodlar = [ICINDE_ATAMA_KOD] + [k for k, _ in ICINDE_ATAMA_HATALARI]
        self._denklik_dogrula([(f"icinde_atama_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)
        for kod in kodlar:
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            try:
                py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir())
            except hata.PetekHatasi:
                py_ast = None
            self.assertEqual(js_r.get("ast"), py_ast, kod)

    def test_24_kiyas_bulgulari_denkligi(self):
        """Kıyas bulguları: sıfırın üssü ondalık toplamada (bulgu 9; Mandelbrot eskiden hiç çalışmıyordu) ve uzun metinde
        indeks/dilim (bulgu 2) çevrimdışı motorda yorumlayıcıyla birebir; 80 bin harflik metinde döngü doğrusal."""
        import time
        from petek.tests.test_derleme import KIYAS_METIN_KODU
        sifir = """z = 0.0
1 .. 12 arası her i için
    z = z * z
yazdır(z, z + 1.5, z == 0)
w = 0.0
1 .. 25 arası her i için
    w = w * w
yazdır(w, w + 1.5, 1.5 + w, w - 2.25, w == 0, w < 1, -w)
"""
        mandelbrot = """# Mandelbrot: sıkı döngüde gerçek sayı aritmetiği ve karşılaştırma (ondalık ile double farkını da gösterir).
sabit N = 20

içeride = 0
sağlama = 0
0 .. N - 1 arası her y için
    ci = 2.0 * y / N - 1.0
    0 .. N - 1 arası her x için
        cr = 2.0 * x / N - 1.5
        zr = 0.0
        zi = 0.0
        i = 0
        kaçtı = yanlış
        iken i < 50
            tr = zr * zr - zi * zi + cr
            zi = 2.0 * zr * zi + ci
            zr = tr
            eğer zr * zr + zi * zi > 4.0 ise
                kaçtı = doğru
                kır
            i += 1
        eğer değil kaçtı ise
            içeride += 1
            sağlama = (sağlama * 31 + x * 7 + y) % 1000000007
yazdır("{N}x{N}: {içeride} nokta içeride, sağlama {sağlama}")
"""
        emoji = """d = "a🐝b🍯ş" * 2000
değişken say = 0
0 .. uzunluk(d) - 1 arası her i için
    eğer d[i] == "🐝" ise
        say += 1
yazdır(uzunluk(d), say, d[1], d[-2], d[3:7], d[::-997])
"""
        self._denklik_dogrula([("sifir_us", sifir), ("mandelbrot", mandelbrot), ("uzun_metin", KIYAS_METIN_KODU),
                               ("vekil_cift", emoji)], red_yasak=True)
        hiz = """d = "çalışkan arı " * 6154
değişken say = 0
0 .. uzunluk(d) - 1 arası her i için
    eğer d[i] == "ş" ise
        say += 1
değişken k = 0
0 .. 20000 arası her i için
    eğer d[i:i + 5] == "arı ç" ise
        k += 1
yazdır(uzunluk(d), say, k)
"""
        t0 = time.monotonic()
        js_r = _node_toplu_calistir(self.motor_js, [hiz])[0]
        self.assertTrue(js_r["basarili"], js_r)
        self.assertEqual(js_r["cikti"], "80002 6154 1538")
        self.assertLess(time.monotonic() - t0, 15)  # eskiden her s[i] metni baştan diziye çeviriyordu (yarım dakikayı aşıyordu)

    def test_25_buyuk_tam_sayi_denkligi(self):
        """Bulgu 6 (karar 2026-12-12): 4300 basamaktan uzun tam sayılar (yazdırma, sayı(), json_çöz, kaynakta
        sayı, json_metin) yorumlayıcıyla birebir; motor Python'un sınırını artık taklit edip reddetmiyor."""
        from petek.tests.test_petek import TestKiyasBulgulari
        self._denklik_dogrula([("buyuk_tam", TestKiyasBulgulari.BUYUK_TAM_SAYI_KODU)], red_yasak=True)
        self._denklik_dogrula([(ifade, f"yaz({ifade})\n") for ifade, _boy in TestKiyasBulgulari.COK_BUYUK_USLER]
                              + [("sinirin_alti", TestKiyasBulgulari.US_SINIRININ_ALTI)], red_yasak=True)

    def test_26_eksik_yerlesikler_ve_adim_siniri(self):
        """Bulgu 8 (karar 2026-12-12): eşle, süz, asal_mı, sayı_yaz ile anahtarlı sırala/en_büyük/en_küçük çevrimdışı
        motorda yorumlayıcıyla birebir (geri çağrılan kullanıcı işlevi ve bağlı metot; hata, argüman eksikliği, yan etki,
        doğruluk, Türkçe okunuş). Yerleşik ya da kalıp değeri işlev olarak verilirse açık ret. Adım sınırı çağırana açık."""
        metot = ('kalıp Sayaç:\n    işlev kur(bu, n):\n        bu.n = n\n    işlev ekle(bu, x):\n        döndür bu.n + x\n'
                 's = Sayaç(100)\nyazdır(eşle([1, 2], s.ekle))\n')
        ogrenciler = ('ö = [{"ad": "Şule", "not": 70}, {"ad": "Ali", "not": 90}, {"ad": "Çağrı", "not": 70}, {"ad": "Zeki", "not": 85}]\n'
                      'yazdır(eşle(sırala(ö, x => x["not"]), x => x["ad"]), eşle(sırala(ö, x => x["not"], doğru), x => x["ad"]))\n'
                      'yazdır(eşle(sırala(ö, anahtar: x => x["ad"]), x => x["ad"]), sırala(["ccc", "a", "bb", "dd"], m => uzunluk(m)))\n'
                      'yazdır(en_büyük(ö, x => x["not"])["ad"], en_küçük(ö, anahtar: x => x["not"])["ad"], en_büyük(3, 5))\n')
        vakalar = [
            ("esle", 'k = 5\nişlev ekle_k(n)\n    döndür n + k\n'
                     'yazdır(eşle([1, 2, 3], n => n * 10), eşle("çay", h => h + h), eşle(küme([3, 1]), x => x + 1), eşle([1, 2], ekle_k))\n'
                     'yazdır(eşle([1, 2], (a, b = 10) => a + b), eşle([1, 2], a => eşle([10, 20], b => a * b)), [5, 6].süz(x => x > 5))\n'
                     'l = [1, 2, 3]\nyazdır(eşle(l, x => ekle(l, x)), l)\n'),
            ("esle_metot", metot),
            ("esle_hata", 'yazdır(eşle([1, 2], n => n + "a"))\n'),
            ("esle_eksik_arguman", 'yazdır(eşle([1, 2], (a, b) => a + b))\n'),
            ("esle_sozluk", 'yazdır(eşle({"a": 1}, x => x))\n'),
            ("esle_islev_degil", 'yazdır(süz([1], 5))\n'),
            ("suz", 'yazdır(süz([0, 1, "", "a", [], [0], boş, 0.0, 2.5, kesir(0, 1), {}, {"a": 1}], x => x))\n'
                    'yazdır(süz("merhaba dünya", h => h içinde "aeıioöuü"))\n'),
            ("asal", 'yazdır(eşle([-7, 0, 1, 2, 3, 4, 9, 25, 97, 100, 7919, 1000000007], n => asal_mı(n)))\n'
                     'yazdır(asal_mı(97.0), asal_mı(97.5), asal_mı(kesir(194, 2)), asal_mı(999999999989), asal_mı(9007199254740881))\n'
                     'yazdır(asal_mı(9007199254740993 * 3), asal_mı(2 ** 64 + 1))\n'),
            ("asal_hata", 'yazdır(asal_mı(doğru))\n'),
            ("sayi_yaz", '[0, -15, 1001, 1100000, 123456789, 10 ** 18, 999999999999999999999, 3.5, -0.25, 1.000001, 0.5 * 2, '
                         '1 / 3, 1234.5678, kesir(3, 4), kesir(-7, 4), kesir(1, 1000), kesir(5, 6), kesir(4, 2), kesir(1, 30), '
                         'kesir(1, 40), kesir(1, 60), kesir(1, 90), kesir(3, 1000000)] içinden her n için\n    yazdır(sayı_yaz(n))\n'),
            ("sayi_yaz_sinir", 'yazdır(sayı_yaz(10 ** 21))\n'),
            ("sayi_yaz_kucuk", 'yazdır(sayı_yaz(0.0000000000000001))\n'),
            ("anahtarli", ogrenciler),
            ("anahtar_karisik", 'yazdır(sırala([1, 2, 3], x => x == 2 ise "a" yoksa x))\n'),
            ("anahtar_hata", 'yazdır(sırala([1, 2], x => x + "a"))\n'),
            ("en_uc_bos", 'yazdır(en_büyük([], x => x))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        # Desteklenmeyen yerleşik başka bir yerleşiğe işlev olarak verildiğinde açık ret (sessiz fark yok)
        js_r = _node_toplu_calistir(self.motor_js, ['yazdır(eşle([[65], [66]], bayttan_metin))\n'])[0]
        self.assertFalse(js_r["destek"], js_r)
        self.assertIn("desteklenmiyor", js_r["neden"])
        # Adım sınırı: varsayılan 4 milyon; çağıran küçültebilir ya da kaldırabilir
        betik = self.motor_js + """
const k = "t = 0\\n1 .. 3000 arası her i için\\n    t += i\\nyazdır(t)\\n";
const M = globalThis.PetekMotoru;
const s = [M.calistir(k), M.calistir(k, { adimSiniri: 500 }), M.calistir(k, { adimSiniri: Infinity }),
           M.gozleriCalistir([k], { adimSiniri: 500 })[0], M.calistir(k, { adimSiniri: -1 })];
process.stdout.write(JSON.stringify(s.map(r => [r.cikti, !!r.zaman_asimi])));
"""
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(betik)
            yol = tf.name
        try:
            proc = subprocess.run([NODE, yol], capture_output=True, text=True, timeout=60)
        finally:
            os.unlink(yol)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), [["4501500", False], ["", True], ["4501500", False], ["", True],
                                                   ["4501500", False]])

    def test_27_ad_onerisi_ve_kalitim_denkligi(self):
        """Ad önerisi asıl yazımla ve Türkçe harfler katlanarak ('yass' -> 'yaş', 'cikr' -> 'çıkar'); kalıp adından
        sonra parantez (kalıtım denemesi ya da parantezde alan) girinti hatası yerine yönlendiren iletiyle. İki motor birebir."""
        vakalar = [
            ("oneri_yas", "yaş = 12\nyazdır(yass)\n"),
            ("oneri_cikar", "l = [3, 1]\ncikr(l, 0)\n"),
            ("oneri_sayilar", "sayılar = [1]\nyazdır(sayilr)\n"),
            ("oneri_meyve", 'meyve = "Elma"\nyazdır(meyvve)\n'),
            ("oneri_yok", "yazdır(Merhaba)\n"),
            ("kalitim", 'kalıp Hayvan:\n    ad = ""\n\nkalıp Kedi(Hayvan):\n    ses = "miyav"\n'),
            ("kalitim_noktali", "hücre Kedi(modul.Hayvan, Evcil)\n    x = 1\n"),
            ("parantezde_alan", "kalıp Nokta(x, y):\n    boş\n"),
            ("bos_parantez", "kalıp Nokta():\n    x = 0\n"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_28_kapsamdaki_adlar_ve_dil_sabitleri_onerisi_denkligi(self):
        """Değer konumunda dil sabitleri de aday ('dogr' -> 'doğru'), çağrı hedefinde değil ('dogr(5)' -> 'doğrula');
        işlev içinde yereller, parametreler, kapanış, metotta 'bu'/'kendisi' de aday. İki motor birebir."""
        from petek.tests.test_petek import TestAdOnerisiVeKalitim
        vakalar = [(f"kapsam_{i}", kod) for i, (kod, _a, _o) in enumerate(TestAdOnerisiVeKalitim.KAPSAM_VAKALARI)]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_29_yeni_ekler_denkligi(self):
        """Sıra (:inci), üleştirme (:şer), nitelik (:li) ve yokluk (:siz) ekleri ve hata ipucu: iki motor birebir."""
        from petek.tests.test_petek import TestYeniTurkceEkler
        self._denklik_dogrula([
            ("yeni_ekler", TestYeniTurkceEkler.ORNEK_KOD),
            ("yeni_ek_hata", 'yazdır(ek(5, "xyz"))\n'),
        ], red_yasak=True)

    def test_30_ortaklik_cagrisi_denkligi(self):
        """Ölçüt ve alan ortaklığı çağrısı (<ad>_daş/_deş/_taş/_teş): iki motor birebir."""
        from petek.tests.test_petek import TestOrtaklikCagrisi
        self._denklik_dogrula([
            ("ortaklik_ana", TestOrtaklikCagrisi.ORNEK_KOD),
            ("ortaklik_eksik_islev", 'uzunluk_daş("tek")\n'),
            ("ortaklik_eksik_ufcs", '"tek".uzunluk_daş()\n'),
            ("ortaklik_eksik_alan", 'kalıp K:\n    x = 1\nk = K(1)\nk.x_daş()\n'),
            ("ortaklik_adli_alan", 'kalıp K:\n    x = 1\nk = K(1)\nk.x_daş(k, ekstra: 1)\n'),
            ("ortaklik_kapanis", 'işlev uret(k):\n    f = x => x % k\n    döndür (a, b) => f_daş(a, b)\ng = uret(4)\nyazdır(g(5, 9), g(5, 6))\n'),
        ], red_yasak=True)

    def test_31_olmazsa_denkligi_ve_ast(self):
        """Eğitim kipinde 'olmazsa' (varsayılan, h => ..., döndür): AST ve çalışma iki motorda birebir."""
        from petek.tests.test_petek import TestEgitimOlmazsa
        ast_kod = (
            'a = sayı(x) olmazsa 0\n'
            'b = dosya_oku(y) olmazsa h => "Hata: {h}"\n'
            'işlev f(s):\n'
            '    v = sayı(s) olmazsa döndür\n'
            '    döndür v olmazsa 1 boşsa 2\n'
        )
        js_r = _node_toplu_calistir(self.motor_js, [ast_kod], islev="ayristirJson")[0]
        sc = belirtec.SozcukCozumleyici(ast_kod, dosya_adi="<oyun_alanı>")
        py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=ast_kod).ayristir())
        self.assertEqual(js_r.get("ast"), py_ast, ast_kod)
        self._denklik_dogrula([
            ("olmazsa_ana", TestEgitimOlmazsa.ORNEK_KOD),
            ("olmazsa_ust_duzey_hata", 'x = sayı("abc") olmazsa döndür\n'),
            ("olmazsa_ust_duzey_basarili", 'x = 1 olmazsa döndür\n'),
        ], red_yasak=True)

    def test_32_cagri_sonu_ekleri_denkligi_ve_ast(self):
        """Çağrı sonu ekleri ()ıp ailesi ve )ince(...)): AST, çalışma ve hatalar iki motorda birebir; eski )arak ailesine aynı öneri."""
        from petek.tests.test_petek import TestCagriSonuEkleri
        ast_kod = (
            'a = liste.ekle(1)yip.ekle(2)üp\n'
            'b = [1] -> ekle(2)yup\n'
            'c = bul(id)unca(selamla)\n'
            'd = (id -> bul()yince(x => x * 2)) boşsa 0\n'
        )
        js_r = _node_toplu_calistir(self.motor_js, [ast_kod], islev="ayristirJson")[0]
        sc = belirtec.SozcukCozumleyici(ast_kod, dosya_adi="<oyun_alanı>")
        py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=ast_kod).ayristir())
        self.assertEqual(js_r.get("ast"), py_ast, ast_kod)
        self._denklik_dogrula([
            ("cagri_sonu_ana", TestCagriSonuEkleri.ORNEK_KOD),
            ("cagri_sonu_ip_parantez", "f(1)ıp(2)\n"),
            ("cagri_sonu_zincir_bosluk", "f(1)ince (g)\n"),
            ("cagri_sonu_zincir_cift", "f(1)ince(g)up\n"),
            ("cagri_sonu_ma_ip", "f(1)ma(doğru)ip\n"),
            ("cagri_sonu_ip_argsiz", "işlev f():\n    döndür 1\nf()ıp\n"),
            ("cagri_sonu_eski_ekle", "l = [1].ekle(2)yerek\n"),
            ("cagri_sonu_eski_nitelik", "l = [1]\nl.ekle(2)arak\n"),
            ("cagri_sonu_eski_kur", "işlev kur(a):\n    döndür a\nk = kur([1])arak\n"),
            ("cagri_sonu_eski_buyuk_harf", "kalıp Kutu:\n    x = 0\nk = Kutu(1)yarak\nm = SİL(1)erek\n"),
            ("cagri_sonu_eski_unlusuz", "k = f2([1])erek\n"),
            ("cagri_sonu_eski_degisken_adi", "arak = 1\nerek = arak + 1\nyazdır([arak, erek])\n"),
        ], red_yasak=True)

    def test_33_yerlesik_ve_kalip_geri_cagirma(self):
        """Yerleşik ve kalıp değerlerinin başka yerleşiklere işlev olarak verilmesi iki motorda birebir."""
        kalip_kod = (
            'kalıp Nokta:\n    x = 0\n'
            'kalıp Cift:\n    x = 0\n    y = 0\n'
            'kalıp Kur:\n    işlev kur(bu, x, y = 10):\n        bu.x = x\n        bu.y = y\n'
            'yazdır(eşle([1, 2], Nokta))\n'
            'yazdır(eşle([3, 4], Cift))\n'
            'yazdır(eşle([5, 6], Kur))\n'
        )
        vakalar = [
            ("yerlesik_esle",
             'yazdır(eşle(["ab", "c", "şeker"], uzunluk))\n'
             'yazdır(eşle(["a", "i", "ı"], büyük_harf))\n'
             'yazdır(eşle([1.23, 4.56], yuvarla))\n'
             'yazdır(eşle(["1/2", "3/4"], kesir))\n'
             'yazdır(eşle(["10", "20,5"], sayı))\n'
             'yazdır(eşle(["a b", "c  d"], böl))\n'
             'yazdır(eşle([1, 2], yazdır))\n'
             'yazdır(eşle([1, 2], dizi))\n'
             'yazdır(eşle(["a", "b"], biçimle))\n'
             'yazdır(eşle([[1, 2], [3]], toplam))\n'
             'yazdır(eşle([[3, 1], [2]], sırala))\n'
             'yazdır(eşle([10, 20], ileri))\n'
             'yazdır(eşle([], bayttan_metin))\n'),
            ("yerlesik_suz_sirala_en_uc",
             'yazdır(süz([1, 2, 3, 4, 5], çift_mi))\n'
             'yazdır(sırala(["bbb", "a", "cc"], anahtar: uzunluk))\n'
             'yazdır(sırala(["bbb", "a", "cc"], uzunluk, doğru))\n'
             'yazdır(en_büyük(["a", "bbb", "cc"], anahtar: uzunluk))\n'
             'yazdır(en_küçük(["a", "bbb", "cc"], anahtar: uzunluk))\n'
             'yazdır(grupla(["aa", "b", "cc", "d"], uzunluk))\n'
             'yazdır(hepsi_mi([2, 4, 6], çift_mi), herhangi_mi([2, 4, 5], tek_mi))\n'
             'yazdır(say([1, 2, 3, 4], çift_mi))\n'),
            ("kalip_esle", kalip_kod),
            ("hata_fazla_sozluk", 'yazdır(eşle([1, 2], sözlük))\n'),
            ("hata_fazla_konum", 'yazdır(eşle([1, 2], konum))\n'),
            ("hata_eksik_ek", 'yazdır(eşle([1, 2], ek))\n'),
            ("hata_eksik_kes_bol", 'yazdır(eşle([1, 2], kes_böl))\n'),
            ("hata_eksik_iki_degistir", 'yazdır(eşle(["a"], değiştir))\n'),
            ("hata_eksik_rastgele", 'yazdır(eşle([1], rastgele))\n'),
            ("hata_ic_uzunluk", 'yazdır(eşle([1, 2], uzunluk))\n'),
            ("hata_ic_dogrula", 'yazdır(eşle([doğru, yanlış], doğrula))\n'),
            ("hata_ic_firlat", 'yazdır(eşle([1], hata_fırlat))\n'),
            ("hata_kapali_dosya", 'yazdır(eşle([1], dosya_oku))\n'),
            ("hata_kalip_kur_eksik",
             'kalıp K:\n    işlev kur(bu, a, b):\n        bu.a = a\n        bu.b = b\n'
             'yazdır(eşle([1, 2], K))\n'),
            ("hata_kalip_sifir_alan",
             'kalıp Sifir:\n    boş\n'
             'yazdır(eşle([1], Sifir))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_34_saf_yerlesikler_denkligi(self):
        """15 saf yerleşik (liste/koleksiyon, UTF-8/karakter, kes_böl/kes_kalan/yakın_mı) iki motorda birebir."""
        vakalar = [
            ("grupla",
             'yazdır(grupla([1, 2, 3, 4, 5], x => x % 2))\n'
             'yazdır(grupla("ababa", h => h))\n'
             'yazdır(grupla(küme([1, 2, 3]), x => x % 2))\n'
             'yazdır([1, 2, 3, 4].grupla(çift_mi))\n'
             'yazdır(grupla([1, doğru, 0, yanlış], x => x))\n'),
            ("grupla_hata_anahtar", 'yazdır(grupla([1, 2], x => [x]))\n'),
            ("grupla_hata_islev", 'yazdır(grupla([1, 2], 5))\n'),
            ("grupla_hata_sozluk", 'yazdır(grupla({"a": 1}, x => x))\n'),
            ("hepsi_herhangi",
             'yazdır(hepsi_mi([]), herhangi_mi([]))\n'
             'yazdır(hepsi_mi([1, 2, "a"]), hepsi_mi([1, 0, 2]))\n'
             'yazdır(herhangi_mi([0, "", boş]), herhangi_mi([0, "", 1]))\n'
             'yazdır(hepsi_mi([2, 4, 6], x => x % 2 == 0), hepsi_mi([2, 3, 6], x => x % 2 == 0))\n'
             'yazdır(herhangi_mi([1, 3, 5], x => x % 2 == 0), herhangi_mi([1, 4, 5], x => x % 2 == 0))\n'
             'yazdır(hepsi_mi("abc", h => h != "x"), herhangi_mi(küme([0, 1])))\n'
             'iz = []\n'
             'işlev bak(x):\n    ekle(iz, x)\n    döndür x > 0\n'
             'yazdır(hepsi_mi([1, 0, 2], bak), iz)\n'
             'iz2 = []\n'
             'işlev bak2(x):\n    ekle(iz2, x)\n    döndür x > 0\n'
             'yazdır(herhangi_mi([0, 1, 2], bak2), iz2)\n'),
            ("hepsi_hata_islev", 'yazdır(hepsi_mi([], 5))\n'),
            ("herhangi_hata_sozluk", 'yazdır(herhangi_mi({"a": 1}))\n'),
            ("say",
             'yazdır(say([1, 2, 3]), say("şeker"), say({"a": 1, "b": 2}))\n'
             'kullan çizim\n'
             'yazdır(say(çizim))\n'
             'yazdır(say([1, 2, 1, 1.0, kesir(2, 2), doğru, yanlış, 0], 1))\n'
             'yazdır(say([1, doğru, 0, yanlış], doğru))\n'
             'yazdır(say([[1, 2], [3], [1, 2]], [1, 2]))\n'
             'yazdır(say([1, 2, 3, 4], x => x > 2), say([1, 2, 3, 4], çift_mi))\n'
             'yazdır(say("aaaa", "aa"), say("😀a", ""), say("", ""), say("merhaba", 5))\n'
             'yazdır(say("merhaba", h => h == "a"), say(küme([1, 2, 3]), 2))\n'
             'yazdır(say([1, boş, 2], boş))\n'),
            ("say_hata_kume", 'yazdır(say(küme([1, 2])))\n'),
            ("say_hata_sayi", 'yazdır(say(42))\n'),
            ("tekil_tekilles",
             'yazdır(tekil([1, 2, 1, 1.0, kesir(2, 2), doğru, 0, 0.0, yanlış, boş, boş, "a", "a"]))\n'
             'yazdır(tekil([[1, 2], [1, 2], {"a": 1}, {"a": 1}, küme([1, 2]), küme([2, 1])]))\n'
             'kalıp K:\n    x = 1\n    işlev m(bu):\n        döndür bu.x\n'
             'k1 = K()\nk2 = K()\nk3 = K()\nk3.x = 2\n'
             'yazdır(uzunluk(tekil([k1, k1, k2, k3])), uzunluk(tekil([k1.m, k1.m])))\n'
             'l = [3, 1, 3, 2, 1]\n'
             'r = tekilleş(l)\n'
             'ekle(r, 9)\n'
             'yazdır(l, r)\n'
             'l2 = [2, 2, 1]\n'
             'yazdır(l2.tekilles(), l2)\n'),
            ("tekil_hata", 'yazdır(tekil("abc"))\n'),
            ("tekilles_hata", 'yazdır(tekilleş("abc"))\n'),
            ("siralan_suzul",
             'a = ["çilek", "armut", "ceviz", "ıspanak", "incir"]\n'
             'r = sıralan(a)\n'
             'ekle(r, "muz")\n'
             'yazdır(a, r)\n'
             'b = ["bbb", "a", "cc"]\n'
             'yazdır(b.siralan(anahtar: uzunluk, ters: doğru), b)\n'
             'c = [1, 2, 3, 4, 5, 6]\n'
             'rs = süzül(c, çift_mi)\n'
             'ekle(rs, 8)\n'
             'yazdır(c, rs)\n'
             'd = [1, 2, 3]\n'
             'yazdır(d.suzul(x => x > 1), d)\n'),
            ("siralan_hata_metin", 'yazdır(sıralan("abc"))\n'),
            ("suzul_hata_metin", 'yazdır(süzül("abc", x => doğru))\n'),
            ("suzul_hata_islev", 'yazdır(süzül([1, 2], 5))\n'),
            ("bayt_karakter",
             '["", "abc", "şeker", "çiçek", "İ₺", "🐝😀"] içinden her m için\n'
             '    yazdır(bayt_sayısı(m), bayt_sayisi(m), baytlar(m), karakter_sayısı(m), karakter_sayisi(m), karakterler(m))\n'
             's = "şeker"\n'
             'k = karakterler(s)\n'
             'ekle(k, "!")\n'
             'yazdır(karakterler(s), k)\n'),
            ("bayt_sayisi_hata", 'yazdır(bayt_sayısı(123))\n'),
            ("baytlar_hata", 'yazdır(baytlar([1]))\n'),
            ("karakter_sayisi_hata", 'yazdır(karakter_sayısı(boş))\n'),
            ("karakterler_hata", 'yazdır(karakterler(doğru))\n'),
            ("kes_bol_kalan",
             '[[7, 2], [-7, 2], [7, -2], [-7, -2], [0, 5], [6.0, 2.0], [kesir(6, 2), kesir(4, 2)], [10 ** 30 + 7, -3]] içinden her c için\n'
             '    yazdır(kes_böl(c[0], c[1]), kes_bol(c[0], c[1]), kes_kalan(c[0], c[1]))\n'),
            ("kes_bol_hata_kesirli", 'yazdır(kes_böl(6.5, 2))\n'),
            ("kes_bol_hata_kesir", 'yazdır(kes_böl(kesir(1, 2), 1))\n'),
            ("kes_bol_hata_mantik", 'yazdır(kes_böl(doğru, 2))\n'),
            ("kes_bol_hata_sifir", 'yazdır(kes_böl(5, 0))\n'),
            ("kes_kalan_hata_tur", 'yazdır(kes_kalan("a", 2))\n'),
            ("kes_kalan_hata_kume", 'yazdır(kes_kalan(küme([1]), küme([2])))\n'),
            ("yakin_mi",
             'yazdır(yakın_mı(0.1 + 0.2, 0.3), yakin_mi(1.0, 1.0000000005), yakın_mı(1.0, 1.00000001))\n'
             'yazdır(yakın_mı(1.0, 1.05, 0.1), yakın_mı(1.0, 1.05, tolerans: 0.01))\n'
             'yazdır(yakın_mı(1 / 3, kesir(1, 3)), yakın_mı(1 / 3, kesir(1, 3), 0))\n'
             'yazdır(yakın_mı(-1000000000, -1000000000.5), yakın_mı(10 ** 40, 10 ** 40 + 1, 0))\n'
             'yazdır(yakın_mı(1, 1, -0.1), yakın_mı(doğru, 1), yakın_mı(0, yanlış))\n'),
            ("yakin_mi_hata_a", 'yazdır(yakın_mı("a", 1))\n'),
            ("yakin_mi_hata_tol", 'yazdır(yakın_mı(1, 1, "0.1"))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_35_yabanci_sozdizimi_ve_kalip_esitligi(self):
        """Bulgu 12 (yabancı yazım ipuçları) ve Bulgu 16 (kalıp yapısal eşitliği) iki motorda birebir."""
        from petek.tests.test_petek import TestKalipYapisalEsitlik
        vakalar = [
            ("taban_hex", "yazdır(0xFF)\n"),
            ("taban_bin", "yazdır(0b1010)\n"),
            ("taban_oct", "yazdır(0o17)\n"),
            ("taban_bozuk", "yazdır(0xGG)\n"),
            ("bicim_belirteci_f", 'x = 3.14\nyazdır("{x:.2f}")\n'),
            ("bicim_belirteci_hiza", 'ad = "Ali"\nyazdır("{ad:>10}")\n'),
            ("json_suslu_korunur", 'v = json_çöz("{\\"x\\": 1}")\n'),
            ("degisken_arg_tek", "işlev topla(*sayılar):\n    döndür sayılar\n"),
            ("degisken_arg_cift", "işlev ayar(**sec):\n    döndür sec\n"),
            ("degisken_arg_kisa", "f = (*a) => a\n"),
            ("kalip_esitlik_ana", TestKalipYapisalEsitlik.ORNEK_KOD),
            ("kalip_sozluk_anahtari", 'kalıp N:\n    x = 1\ns = {N(1): 10}\n'),
            ("kalip_kume_elemani", 'kalıp N:\n    x = 1\nk = {N(1)}\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_36_al_uclu_sozluk_kurucu_bilimsel_ve_ast(self):
        """al(), üç tırnaklı çok satırlı metin, sözlük kurucu ve bilimsel gösterim Python ≡ JS (çıktı, hata ve AST)."""
        from petek.tests.test_petek import TestAlUcluSozlukKurucuBilimsel
        vakalar = [
            ("ana_paket", TestAlUcluSozlukKurucuBilimsel.ORNEK_KOD),
            ("al_hata_tur", 'al([1, 2], 0)\n'),
            ("al_hata_anahtar", 'al({"a": 1}, [1])\n'),
            ("al_geri_cagir", 's = {"a": 1, "b": 2}\nyazdır(eşle(["a", "c"], k => al(s, k, 0)))\n'),
            ("kuyruk_al", 'k = petek_kuyruğu()\nk.koy(7)\nyazdır(k.al())\n'),
            ("sozluk_kurucu_hata_anahtar", 's = {[x]: x her x için [1] içinde}\n'),
            ("sozluk_kurucu_hata_kapanis", 's = {k: k her k için 1 .. 3 arası\n'),
            ("uclu_kapanmamis", 'm = """merhaba\ndünya\n'),
            ("uclu_ic_hata", 'm = """ilk\n  {1 + @}\n"""\n'),
            ("uclu_bicim_hatasi", 'x = 3.14\nm = """ilk\n  {x:.2f}\n"""\n'),
            ("bilimsel_bozuk_altcizgi", 'x = 1e2_\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        ast_kodlari = [
            'yazdır(1e3, 2.5e-3, 1E+5, 1_000e-2)\n',
            'x = 5\nyazdır("""iki\n{x} satır""", \'\'\'tek\n{x:de}\'\'\')\n',
            'yazdır({k: k * k her k için 1 .. 3 arası}, {k: k her k için [1, 2] içinde eğer k > 1})\n',
            'yazdır({1 .. 3 arası her x için x: x + 1}, {[1, 2] içindeki her x için eğer x > 1 ise x: x * 2})\n',
        ]
        for kod in ast_kodlari:
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir())
            self.assertEqual(js_r.get("ast"), py_ast, kod)

    def test_37_indeks_sonrasi_cagri_kurucu_ve_genel_tanim(self):
        """'islevler[i](5)' indeks + çağrıdır (AST ve çalışma), kurucu/parametre sayısı iletileri ve eğitim kipinde
        genel tanım ('kalıp Kutu[T]:') sözdizimi hatası: iki motor birebir, JS reddetmez."""
        from petek.tests.test_cevirici import TestCeviriciKurucuVeIndeksCagrisi
        vakalar = [(ad, kod) for ad, (kod, _b) in TestCeviriciKurucuVeIndeksCagrisi.VAKALAR.items()]
        vakalar += [
            ("genel_kalip", "kalıp Kutu[T]:\n    deger = 0\nk = Kutu[tam](5)\n"),
            ("genel_hucre", "hücre Cift[A, B]:\n    a = 0\n"),
            ("genel_islev", "işlev kimlik[T](x):\n    döndür x\nyazdır(kimlik(1))\n"),
            ("nitelik_indeks_cagri", "kalıp K:\n    l = boş\nk = K()\nk.l = [(x) => x + 1]\nyazdır(k.l[0](1), [[(x) => x * 3]][0][0](2))\n"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        for kod in ("yazdır(islevler[i](5), s[\"a\"](1), m.l[0](2)(3))\n", "x = f[i](5)[0]\n"):
            js_r = _node_toplu_calistir(self.motor_js, [kod], islev="ayristirJson")[0]
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=kod).ayristir())
            self.assertEqual(js_r.get("ast"), py_ast, kod)

    def test_38_nitelik_onerisi_ve_tek_kurucu(self):
        """Kalıpta olmayan özellik/metot için 'Bunu mu demek istedin: ...?' önerisi ve örnekteki adlar; bir kalıpta
        iki kurucu adı ('kur' + 'başlat') sözdizimi hatası, 'oluştur' sıradan metot: iki motor birebir, JS reddetmez."""
        from petek.tests.test_cevirici import NITELIK_ONERI_VAKALARI
        vakalar = [(ad, kod) for ad, kod, _o in NITELIK_ONERI_VAKALARI]
        vakalar += [
            ("iki_kurucu", "kalıp K:\n    işlev kur(x):\n        bu.a = x\n    işlev başlat(x):\n        bu.a = x\n"),
            ("baslat_iki_yazim", "kalıp K:\n    işlev başlat():\n        bu.a = 1\n    işlev baslat():\n        bu.a = 2\n"),
            ("olustur_siradan", "kalıp K:\n    a = 0\n    işlev oluştur(x):\n        bu.a = x\n        döndür bu\n"
                                "k = K(3)\nyazdır(k.a, k.oluştur(5).a)\n"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_39_yakala_degiskeni_bloga_yerel(self):
        """'yakala h' hata değişkeni bloğa yereldir (dış değişken korunur, bloktan sonra tanımsız, her çalışmada taze,
        bloktaki kısa işlev kendi çalışmasının iletisini saklar) ve tanımsız ad önerisinde yalnız kendi bloğunda
        adaydır: çevrimdışı motor yorumlayıcıyla birebir; --hızlı'nın reddettiklerini de çalıştırır. AST'de hata
        değişkeninin konumu (hata_satir/hata_sutun) aynı."""
        from petek.tests.test_cevirici import YAKALA_YEREL_VAKALARI, YAKALA_ONERI_VAKALARI
        vakalar = [(ad, kod) for ad, kod, _b, _r in YAKALA_YEREL_VAKALARI]
        vakalar += [(ad, kod) for ad, kod, _o in YAKALA_ONERI_VAKALARI]
        self._denklik_dogrula(vakalar, red_yasak=True)
        kodlar = ['dene\n    x = 1\nyakala h\n    yazdır(h)\n', 'dene\n    x = 1\nyakala\n    yazdır(hata)\n']
        for kod, js_r in zip(kodlar, _node_toplu_calistir(self.motor_js, kodlar, islev="ayristirJson")):
            self.assertNotIn("ic_hata", js_r, js_r)
            sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
            py_ast = ayristirici.SozdizimCozumleyici(
                sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=sc.kaynak_kod
            ).ayristir()
            self.assertEqual(_py_ast_json(py_ast), js_r["ast"])

    def test_40_ek_turkce_kurallari_denkligi(self):
        """ek() Türkçe kuralları (tek heceliler, ünlü düşmesi, kısaltmalar, özel adlarda çokluk): iki motor birebir."""
        from petek.tests.test_petek import TestEkTurkceKurallari
        self._denklik_dogrula([
            ("ek_turkce", TestEkTurkceKurallari.ORNEK_KOD),
            ("ek_metin_ici", 'x = "şehir"\ny = "TDK"\nz = "Ahmet"\nyazdır("{x:e} {y:in} {z:ler} {x:i}")\n'),
        ], red_yasak=True)

    def test_41_ek_tablolari_yerlesik_ile_ayni(self):
        """Tarayıcı motorundaki ek sözcük tabloları yerlesik.py'dekilerle aynı (C çalışma anı onlardan üretilir)."""
        from petek import yerlesik as y
        kaynak = (MEVCUT_DIZIN / "ogretici_motor.js").read_text(encoding="utf-8")
        for js_ad, py_kume in (("YUMUSAMAYAN", y._YUMUSAMAYAN_KELIMELER),
                               ("YUMUSAYAN_TEK_HECELI", y._YUMUSAYAN_TEK_HECELILER),
                               ("INCE_EK_ALAN", y._INCE_EK_ALAN_KELIMELER),
                               ("UNLU_DUSUREN", y._UNLU_DUSUREN_KELIMELER),
                               ("SOZCUK_SONU_UNSUZ_CIFTLERI", y._SOZCUK_SONU_UNSUZ_CIFTLERI)):
            with self.subTest(js_ad):
                m = re.search(rf"const {js_ad} = new Set\(\[(.*?)\]\);", kaynak, re.S)
                self.assertIsNotNone(m)
                ogeler = re.findall(r'"([^"]*)"', m.group(1))
                self.assertEqual(len(ogeler), len(set(ogeler)), "yinelenen öğe")
                self.assertEqual(set(ogeler), py_kume)
        m = re.search(r'const KISALTMA_HARFLERI = new Set\(kp\("([^"]*)"\)\);', kaynak)
        self.assertEqual(frozenset(m.group(1)), y._KISALTMA_HARFLERI)
        m = re.search(r"const HARF_ADI_OZEL = \{(.*?)\};", kaynak)
        self.assertEqual(dict(re.findall(r'(\w+): "([^"]*)"', m.group(1))), y._HARF_ADI_OZEL)

    def test_42_yaz_ve_yazdir_ayni_islev(self):
        """'yaz' ekrana yazmanın asıl adı, 'yazdır'/'yazdir' eş adı: iki motor birebir; kullanıcının 'yaz' tanımı
        yerleşiği gölgeler."""
        self._denklik_dogrula([
            ("yaz_temel", 'yaz("bal", 1, 2.5, doğru, boş, [1, 2])\nyaz()\nyazdır("eş")\nyazdir("ascii")\n'
                          '10 -> yaz\n"nokta".yaz()\nf = yaz\nf("değer")\nyaz(yaz("iç"))\n'),
            ("yaz_kullanici", 'işlev yaz(x)\n    yazdır("<" + metin(x) + ">")\nyaz(5)\n5 -> yaz\n'),
            ("yaz_degisken", 'yaz = 30\nyazdır(yaz)\n'),
        ], red_yasak=True)

    def test_43_ders_desenleri_tarayicida_da_gecer(self):
        """Ders doğrulamasının kod desenleri tarayıcıda bayraksız 'new RegExp' ile de sınanır (orada \\w ve \\b
        yalnız ASCII). Her çözüm ve güncel ya da eş anlamlı yazımla yazılmış çözümler iki tarafta da geçer."""
        secenekler = [
            ("ders_01", 'yazdır("Merhaba Petek!")\n# yorum\n'),
            ("ders_04", 'sicaklik = 28\ndurum = "aktif"\nsicaklik > 25 ise:\n    yazdır("Kovan havalandırılmalı")\n'
                        'değilse:\n    yazdır("Kovan sıcaklığı normal")\ndurum değerine göre:\n'
                        '    "aktif" ise:\n        yazdır("Kovan faal durumda")\n    değilse:\n        yazdır("Kovan dinleniyor")\n'),
            ("ders_05", '1 .. 5 arası her sayı için:\n    yaz(sayı * 2)\n3 kez tekrarla:\n    yaz("Vızzz!")\n'),
            ("ders_07", 'görev ucle_carp(n):\n    ver n * 3\ngörev bir_ekle(n):\n    ver n + 1\n'
                        '5 -> ucle_carp -> bir_ekle -> yazdır\n'),
            ("ders_08", 'kalıp Petek:\n    tip = "Genel"\n    doluluk = 0\n    işlev doldur(miktar)\n'
                        '        bu.doluluk += miktar\n        döndür bu.doluluk\np = Petek("Süzme")\np.doldur(30)\n'
                        'yaz("Petek tipi:", p.tip, "Doluluk:", p.doluluk)\n'),
            ("ders_08", 'kalıp Petek:\n    tip = "Genel"\n    doluluk = 0\n    görev kur(bu, tip):\n        bu.tip = tip\n'
                        '    görev doldur(bu, miktar):\n        bu.doluluk += miktar\n        ver bu.doluluk\n'
                        'p = Petek("Süzme")\np.doldur(30)\nyazdır("Petek tipi:", p.tip, "Doluluk:", p.doluluk)\n'),
            ("ders_10", 'kullan "cizim" olarak cz\ncz.çizim_temizle()\ncz.renk("mavi")\ncz.ileri(50)\n'
                        'yaz("Modül başarıyla kullanıldı")\n'),
            ("ders_10", 'kullan cizim cz olarak\ncz.çizim_temizle()\ncz.renk("mavi")\ncz.ileri(50)\n'
                        'yaz("Modül başarıyla kullanıldı")\n'),
            ("ders_11", 'dene\n    x = sayı("gecersiz")\naksilik olursa h\n    yaz("Hata yakalandı!")\n'
                        'işlev nektar() = "Bal hazır"\na = arı başlat nektar()\nyaz(a.bekle())\n'),
        ]
        dersler = {d["id"]: d for d in ogretici.DERSLER}
        vakalar = [(d["id"], d["cozum_kodu"]) for d in ogretici.DERSLER] + secenekler
        for ders_id, kod in vakalar:
            with self.subTest(ders=ders_id, kod=kod[:40]):
                sonuc = ogretici.ogretici_kodu_dogrula(ders_id, kod)
                self.assertTrue(sonuc["gecti"], sonuc["mesaj"])
        if not NODE:
            self.skipTest("node yok")
        girdiler = [[dersler[i]["dogrulama"].get("kod_desenleri", []), kod] for i, kod in vakalar]
        betik = """
const fs = require("fs");
const girdiler = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(girdiler.map(([desenler, kod]) => desenler.filter(d => !new RegExp(d).test(kod)))));
"""
        proc = subprocess.run([NODE, "-e", betik], input=json.dumps(girdiler, ensure_ascii=False), text=True,
                              capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for (ders_id, kod), tutmayan in zip(vakalar, json.loads(proc.stdout)):
            self.assertEqual(tutmayan, [], f"{ders_id}: tarayıcıda tutmayan desen\n{kod}")

    def test_44_trigonometri_denkligi(self):
        """sinüs, kosinüs ve tanjant çevrimdışı motorda Python başvuru yorumlayıcısıyla birebir aynıdır."""
        vakalar = [
            ("trig_temel",
             'yaz(sinüs(0), sinüs(30), sinüs(90), sinüs(-30))\n'
             'yaz(kosinüs(0), kosinüs(60), kosinüs(180), kosinüs(-60))\n'
             'yaz(tanjant(0), tanjant(45), tanjant(-45))\n'
             'yaz(sinüs(kesir(90, 3)), kosinüs(60.0), PI)\n'
             'yaz(eşle([0, 30, 90], sinüs))\n'),
            ("trig_hata", 'yaz(sinüs("30"))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_44b_logaritma_ve_ustel_denkligi(self):
        """ln, logaritma ve üstel çevrimdışı motorda Python başvuru yorumlayıcısıyla birebir aynıdır."""
        vakalar = [
            ("logaritma_ve_ustel",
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
             '    i += 1\n'),
            ("logaritma_golgeleme", 'ln = 5\nişlev logaritma(x)\n    döndür x * 2\nyaz(ln, logaritma(4))\n'),
            ("logaritma_metin", 'yaz(logaritma("100"))\n'),
            ("logaritma_taban_metin", 'yaz(logaritma(100, "10"))\n'),
            ("ustel_metin", 'yaz(üstel("1"))\n'),
            ("ln_tasma", 'yaz(ln(10 ** 400))\n'),
            ("ln_dar", 'yaz(ln(1 / 10.0 ** 400))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_44c_ters_trigonometri_denkligi(self):
        """arksinüs, arkkosinüs ve arktanjant çevrimdışı motorda Python başvuru yorumlayıcısıyla birebir aynıdır."""
        vakalar = [
            ("ters_trigonometri",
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
             '    i += 1\n'),
            ("arksinus_metin", 'yaz(arksinüs("1"))\n'),
            ("arktanjant_metin", 'yaz(arktanjant(1, "1"))\n'),
            ("arktanjant_tasma", 'yaz(arktanjant(10 ** 400))\n'),
            ("arksinus_golgeleme", 'arksinüs = 5\nişlev arktanjant(x)\n    döndür x * 2\nyaz(arksinüs, arktanjant(4))\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_44d_matematik_son_basamak(self):
        """Matematik işlevleri son basamağa kadar yorumlayıcıdaki sonucu verir (json_metin sayının bütün basamaklarını yazar);
        çok küçük ve çok büyük değerlerde de. Beklenenler sabittir: sınama bilgisayarın matematik kitaplığına bağlı kalmaz."""
        beklenen = (
            ("sinüs(240), sinüs(1), sinüs(-37.5), sinüs(5e-40), sinüs(123456789), sinüs(1e22), sinüs(359.999)",
             "[-0.8660254037844384, 0.01745240643728351, -0.6087614290087207, 8.726646259971647e-42, -0.1564344648352744, -0.029746237434271357, -1.745329251903459e-05]"),
            ("kosinüs(240), kosinüs(1), kosinüs(89.9999999), kosinüs(7e17), kosinüs(3e-12)",
             "[-0.5000000000000004, 0.9998476951563913, 1.7453292757187862e-09, -0.18224051015680745, 1]"),
            ("tanjant(330), tanjant(1), tanjant(89.9999999), tanjant(1.234e-25), tanjant(-200.75)",
             "[-0.5773502691896265, 0.017455064928217585, 572957787.3425436, 2.1537362969610025e-27, -0.37886610869531406]"),
            ("arksinüs(0.3), arksinüs(-0.999999), arksinüs(1e-300), arksinüs(1 - 1e-5), arkkosinüs(0.3), arkkosinüs(-0.7), arkkosinüs(1e-300)",
             "[17.457603123722095, -89.91897152479233, 5.729577951308232e-299, 89.74376527084115, 72.54239687627792, 134.42700400080568, 90]"),
            ("arktanjant(2.5), arktanjant(3, 7), arktanjant(-3, -7), arktanjant(1e-300, 3), arktanjant(2, 1e-300), arktanjant(1e300, -5e-324), arktanjant(7e-20)",
             "[68.19859051364818, 23.19859051364819, -156.80140948635182, 1.909859317102744e-299, 90, 90, 4.010704565915763e-18]"),
            ("ln(2), ln(1e-300), ln(123456789), ln(1 + 1e-5), logaritma(2), logaritma(0.0123), logaritma(1e22), logaritma(3, 2), logaritma(2, 3), logaritma(0.7, 7.5)",
             "[0.6931471805599453, -690.7755278982137, 18.63140176616802, 9.999950000398841e-06, 0.3010299956639812, -1.9100948885606022, 22, 1.584962500721156, 0.6309297535714574, -0.17701841741382748]"),
            ("üstel(2.7), üstel(-30.5), üstel(0.0001), üstel(-740), üstel(1e-300)",
             "[14.879731724872837, 5.675685232632723e-14, 1.0001000050001667, 4.2e-322, 1]"),
        )
        sonuclar = _node_toplu_calistir(self.motor_js, [f"yaz(json_metin([{ifadeler}]))\n" for ifadeler, _ in beklenen])
        for (ifadeler, degerler), r in zip(beklenen, sonuclar):
            with self.subTest(ifadeler):
                self.assertEqual((r["cikti"], r["hata"]), (degerler, ""))

    def test_44e_us_alma_denkligi(self):
        """Ondalık, kesirli ve eksi üs çevrimdışı motorda yorumlayıcıdaki 28 basamağın hepsini verir (ikinci sütun 12. basamaktan
        sonrasıdır). Eskiden yalnız 28 basamağa tam sığan kuvvetler hesaplanıyordu."""
        vakalar = [
            ("us_genel",
             "yaz(2 ** 0.5, 1000 * 1.045 ** 12, 3 ** -2, 4 ** 0.5, 2.25 ** 0.5, 10 ** -3, 27 ** (1 / 3), 1.10 ** 2, (-1.5) ** 3, (-3) ** -3)\n"
             "yaz(2 ** 0.5 == 1.414213562373095048801688724, 1.000000000000000000000000063 ** 0.5 == 1.000000000000000000000000032, 160004000025 ** 2.5)\n"
             "yaz(1 ** 0.5, 0 ** 2.5, 7 ** 0.0, 0.5 ** 10000000, 2 ** kesir(1, 2), kesir(1, 4) ** 0.5, 12345678901234567890123456789012345 ** 0.5, tür(4 ** 0.5))\n"
             "her a içinde [2, 3.7, 0.2, 1.045, 12.5, 0.999, 123456.789, 0.000321, 1 / 3]\n"
             "    her b içinde [0.5, -0.5, 1.5, 2.75, 0.1, -3.2, 7, -5, 11.0, kesir(2, 3)]\n"
             "        x = a ** b\n"
             "        yaz(a, b, x, (x - taban(x * 10 ** 6) / 10 ** 6) * 10 ** 12)\n"),
            ("us_hatalari",
             "işlev dene_(f)\n    dene\n        yaz(f())\n    yakala h\n        yaz(h)\n"
             "dene_(() => (-8) ** 0.5)\ndene_(() => 0 ** -1)\ndene_(() => 0 ** -0.5)\ndene_(() => 0 ** 0.0)\ndene_(() => 1.5 ** 10000000)\n"
             "dene_(() => 0.5 ** -4000000.5)\ndene_(() => 1.5 ** \"2\")\n"),
            ("us_hatanin_yeri", "yaz(1.5 ** 10000000)\n"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_45_kullan_ad_olarak_denkligi(self):
        """kullan <modül> <ad> olarak ve eski kullan <modül> olarak <ad> Python ≡ JS AST ve çalışma denkliği."""
        vakalar = [
            ("kullan_tirnakli_yeni",
             'kullan "cizim" cz olarak\ncz.çizim_temizle()\ncz.ileri(25)\nyaz(cz.konum())\n'),
            ("kullan_yalin_yeni",
             'kullan cizim cz olarak\ncz.çizim_temizle()\ncz.ileri(15)\nyaz(cz.konum())\n'),
            ("kullan_eski_uyum",
             'kullan "cizim" olarak cz\ncz.çizim_temizle()\ncz.ileri(10)\nyaz(cz.konum())\n'),
            ("kullan_hata_sert", 'kullan "cizim" ve olarak\n'),
            ("kullan_hata_sayi", 'kullan "cizim" 123 olarak\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)


    def test_46_kopya_cagrilabilir_ve_kalip_islev_alani(self):
        """kopya() işlev, bağlı metot ve kalıp değerlerini aynen döndürür (Python _kopya_ic ile birebir)."""
        vakalar = [
            ("kopya_islev_kalip",
             'işlev iki_kat(x) = x * 2\n'
             'kalıp Kutu:\n'
             '    fn = iki_kat\n'
             'k = Kutu()\n'
             'k2 = kopya(k)\n'
             'f = kopya(iki_kat)\n'
             'yaz(k.fn(4), k2.fn(5), f(6), k == k2)\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)

    def test_47_sistem_yerlesikleri_tarayicida_reddedilir(self):
        """Yeni sistem yerleşikleri çevrimdışı tarayıcı motorunda açıkça reddedilir (uygulama eklenmez)."""
        # bayttan_metin: güvenli modda kapalı değil ama çevrimdışı motorda açıkça 'desteklenmiyor' döner
        js_bm = _node_toplu_calistir(self.motor_js, ['yaz(bayttan_metin([65]))\n'])[0]
        self.assertFalse(js_bm["destek"])
        self.assertIn("desteklenmiyor", js_bm["neden"])
        # OS / dosya / süreç yerleşikleri: web.petek_kodu_calistir ile birebir aynı kapalı hatası
        kapalilar = [
            ("sys_bayt_oku", 'dosya_bayt_oku("a.bin")\n'),
            ("sys_bayt_yaz", 'dosya_bayt_yaz("a.bin", [1])\n'),
            ("sys_klasor_listele", 'klasör_listele(".")\n'),
            ("sys_klasor_olustur", 'klasör_oluştur("x")\n'),
            ("sys_dosya_bilgisi", 'dosya_bilgisi("a.bin")\n'),
            ("sys_dosya_kopyala", 'dosya_kopyala("a", "b")\n'),
            ("sys_dosya_tasi", 'dosya_taşı("a", "b")\n'),
            ("sys_sembolik_bag_olustur", 'sembolik_bağ_oluştur("a", "b")\n'),
            ("sys_sembolik_bag_oku", 'sembolik_bağ_oku("a")\n'),
            ("sys_argumanlar", 'argümanlar()\n'),
            ("sys_ortam_al", 'ortam_al("PATH")\n'),
            ("sys_cikis", 'çıkış(0)\n'),
            ("sys_hata_yaz", 'hata_yaz("x")\n'),
            ("sys_komut", 'komut_çalıştır(["true"])\n'),
            ("sys_süreç_başlat", 'süreç_başlat(["true"])\n'),
            ("sys_süreç_yaz", 'süreç_yaz(1, "a")\n'),
            ("sys_süreç_oku", 'süreç_oku(1)\n'),
            ("sys_süreç_girdiyi_kapat", 'süreç_girdiyi_kapat(1)\n'),
            ("sys_süreç_bitir", 'süreç_bitir(1)\n'),
            ("sys_http_dinle", 'http_dinle(0)\n'),
            ("sys_http_bekle", 'http_bekle(1)\n'),
            ("sys_http_baslik", 'http_başlık(1, "a")\n'),
            ("sys_http_govde", 'http_gövde(1)\n'),
            ("sys_http_yanit_basligi", 'http_yanıt_başlığı(1, "a", "b")\n'),
            ("sys_http_yanitla", 'http_yanıtla(1, 200)\n'),
            ("sys_http_dosya_gonder", 'http_dosya_gönder(1, "a")\n'),
            ("sys_http_kapat", 'http_kapat(1)\n'),
        ]
        self._denklik_dogrula(kapalilar, red_yasak=True)

    def test_47b_bul(self):
        """bul (2026-12-28): metinde karakter, dizide öğe sırası; yoksa boş. Emoji bir karakterdir (JS'de iki birim)."""
        self._denklik_dogrula([
            ("bul_metin", 'm = "🐝 çiçek 🐝 arı"\nyazdır(bul(m, "🐝"), bul(m, "🐝", 1), bul(m, "arı"), m.bul("ç", 3), bul(m, "yok"), '
                          'bul(m, ""), bul(m, "", 13), bul(m, "", 14), bul(m, "a", 4 / 2))\n'),
            ("bul_dizi", 'l = [3, 5, "a", 5, [1], boş, doğru]\nyazdır(bul(l, 5), l.bul(5, 2), bul(l, 5.0), bul(l, "a"), bul(l, [1]), '
                         'bul(l, boş), bul(l, 9), bul(l, 3, 40), bul([], 1), bul(koleksiyon: l, aranan: 5, başlangıç: 2))\n'),
            ("bul_tur", 'bul({"a": 1}, "a")\n'),
            ("bul_parca", 'bul("a1", 1)\n'),
            ("bul_eksi", 'bul("abc", "a", -1)\n'),
            ("bul_kesirli", 'bul([1], 1, 0.5)\n'),
            ("bul_ingilizce", '"abc".find("b")\n'),
        ], red_yasak=True)

    def test_48_yerlesik_iletisinde_cagrilan_ad(self):
        """Türkçe adlı yerleşiğin bağlama iletisi tarayıcıda da iç ASCII adı göstermez (2026-12-23): çağrıdaki ad
        yerleşiğin adlarından biriyse o, değilse Türkçe asıl ad; yorumlayıcıyla birebir aynı."""
        vakalar = [
            ("en_kucuk_turkce", "yazdır(en_küçük(4, 7, 1))"),
            ("en_kucuk_ascii", "yazdır(en_kucuk(4, 7, 1))"),
            ("en_kucuk_ufcs", "yazdır([4, 7].en_küçük(1, 2))"),
            ("en_kucuk_degisken", "f = en_küçük\nyazdır(f(4, 7, 1))"),
            ("en_kucuk_adli", "yazdır(en_küçük([4, 7], sayı: 1))"),
            ("buyuk_harf_eksik", "yazdır(büyük_harf())"),
            ("cikar", "l = [1, 2]\nyazdır(çıkar(l, 0, 1))"),
            ("sil", "l = [1, 2]\nyazdır(sil(l, 0, 1))"),
            ("sil_degisken", "f = sil\nl = [1]\nyazdır(f(l, 0, 1))"),
            ("sayi_yaz_degisken", "f = sayı_yaz\nyazdır(f(1, 2))"),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        js = _node_toplu_calistir(self.motor_js, [kod for _, kod in vakalar])
        for (ad, kod), r in zip(vakalar, js):
            with self.subTest(ad=ad):
                if ad != "en_kucuk_ascii":
                    self.assertNotIn("en_kucuk", r["hata"])
                self.assertNotIn("sayi_okunusu", r["hata"])
        self.assertIn("'çıkar' işlevi", js[8]["hata"])
        self.assertIn("'sayı_okunuşu' işlevi", js[9]["hata"])

    def test_49_yerlesigi_ortulen_ad_cagrisinda_ipucu(self):
        """Yerleşikle aynı adlı değişken çağrılınca tarayıcıda da ipucu yerleşiğin üstünün örtüldüğünü söyler
        (2026-12-23); nitelik, liste öğesi, yerleşik olmayan ad ve pi değerin türüne göre ipucu alır. Boş işlev değeri ve tanımsız
        adla nokta çağrısı argümanlara geçmeden durur; yorumlayıcıyla birebir aynı."""
        sec = "işlev seç(k)\n    eğer k ise\n        döndür (x, y) => x\n    döndür boş\n"
        vakalar = [
            ("yaz_sayi", "yaz = 30\nyaz(1)"),
            ("uzunluk_sayi", "uzunluk = 5\nyazdır(uzunluk([1, 2]))"),
            ("islevde_yerel", 'işlev f()\n    büyük_harf = "a"\n    döndür büyük_harf("b")\nyaz(f())'),
            ("parametre", "işlev f(uzunluk)\n    döndür uzunluk([1])\nyaz(f(3))"),
            ("ascii_ad", "en_kucuk = 3\nyaz(en_kucuk([1, 2]))"),
            ("zincir_ad", "yaz = 30\nl = [1]\nl.ekle(2)ince(yaz)"),
            ("bos_degisken", "uzunluk = boş\nuzunluk(1)"),
            ("yerlesik_degil", "x = 5\nx(1)"),
            ("sabit_pi", "yaz(pi(1))"),
            ("liste_ogesi", "l = [5]\nl[0](1)"),
            ("nitelik", "kalıp K:\n    uzunluk = 5\nk = K()\nk.uzunluk(1)"),
            ("zincir_nitelik", "kalıp K:\n    uzunluk = 5\nk = K()\nl = [1]\nl.ekle(2)ince(k.uzunluk)"),
            ("bos_islev_arguman", sec + 'f = seç(yanlış)\nl = [1]\nyaz("önce")\nf(l, yaz("argüman"))'),
            ("bos_islev_ufcs", sec + 'f = seç(yanlış)\nl = [1]\nyaz("önce")\nl.f(yaz("argüman"))'),
            ("sozluk_nokta", 's = {"a": 1}\ns.yok_böyle(yaz("argüman"))'),
            ("dizi_tanimsiz_metot", 'l = [1]\nl.yok_böyle(yaz("argüman"))'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        js = _node_toplu_calistir(self.motor_js, [kod for _, kod in vakalar])
        self.assertIn("'uzunluk' adlı değişken yerleşik 'uzunluk' işlevinin üstünü örtüyor.", js[1]["hata"])
        self.assertIn("Çarpma için araya '*' yaz: 2 * (x + 1)", js[7]["hata"])
        for r in js[12:]:
            self.assertNotIn("argüman\n", r["cikti"])

    def test_50_zincir_nitelik_isleyicisi_ve_hedef_argumanlardan_once(self):
        """Zincirde nitelikle verilen işleyici (a()ince(x.ad)) değer olarak okunur: kalıpta yoksa, alıcı kalıp örneği
        değilse ya da boşsa nitelik hatası, aynı adlı işlev olsa da (UFCS yok). Çağrılamayan hedef argümanlardan önce
        denetlenir. Derleyici ve --hızlı da aynı (2026-12-23); tarayıcı motoru yorumlayıcıyla birebir."""
        ust = 'işlev f(a, b)\n    döndür "işlev"\n'
        vakalar = [
            ("zincir_kalipta_yok", ust + 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nyaz([1].ekle(2)ince(k.f))'),
            ("zincir_metin", ust + 'm = "abc"\nyaz("önce")\nyaz([1].ekle(2)ince(m.f))'),
            ("zincir_sozluk", ust + 's = {"a": 1}\nyaz("önce")\nyaz([1].ekle(2)ince(s.f))'),
            ("zincir_bos_alici", 'işlev metot(a, b)\n    döndür "işlev"\nkalıp K:\n    a = 1\n    işlev metot(bu, x)\n'
             '        döndür "metot"\nişlev seç(b)\n    eğer b ise\n        döndür K(1)\n    döndür boş\n'
             'yaz([1].ekle(2)ince(seç(doğru).metot))\nyaz([1].ekle(2)ince(seç(yanlış).metot))'),
            ("zincir_yerlesik_adi", 'l = [1, 2]\nyaz("önce")\nyaz([1].ekle(2)ince(l.uzunluk))'),
            ("zincir_eklen", 'l = [1, 2]\nyaz("önce")\nyaz([1].ekle(2)ince(l.eklen))'),
            ("zincir_alan_islev", 'kalıp Kutu:\n    işle = boş\nkutu = Kutu((x) => uzunluk(x) + 100)\n'
             'yaz([1].ekle(2)ince(kutu.işle))'),
            ("hedef_parametre", 'işlev u(f)\n    döndür f(yaz("argüman"))\nyaz("önce")\nu(5)'),
            ("hedef_kalip_sayi_alani", 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nk.a(yaz("argüman"))'),
            ("hedef_indeks", 'l = [5]\nyaz("önce")\nl[0](yaz("argüman"))'),
            ("hedef_cagri_sonucu", 'işlev g()\n    döndür 5\nyaz("önce")\ng()(yaz("argüman"))'),
            ("hedef_akis", 'f = boş\nyaz("önce")\nyaz(f(yaz("argüman"))ıp)'),
            ("hedef_kalipta_yok", 'kalıp K:\n    a = 1\nk = K(1)\nyaz("önce")\nk.bulunmayan(yaz("argüman"))'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        js = _node_toplu_calistir(self.motor_js, [kod for _, kod in vakalar])
        self.assertIn("'K' nesnesinde 'f' adında bir özellik veya metot bulunamadı.", js[0]["hata"])
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; s["f"] yaz.', js[2]["hata"])
        self.assertEqual(js[3]["cikti"].strip(), "metot")
        self.assertIn("'boş' nesnesinde nitelik erişimi yapılamaz.", js[3]["hata"])
        self.assertEqual(js[6]["cikti"].strip(), "102")
        for r in js[:6]:
            self.assertNotIn("işlev", r["cikti"])
        for r in js[7:]:
            self.assertEqual(r["cikti"].strip(), "önce")

    def _ast_dogrula(self, vakalar):
        """İki ayrıştırıcı aynı ağacı kurar; programı biri reddediyorsa öteki de reddeder."""
        js_sonuclar = _node_toplu_calistir(self.motor_js, [kod for _, kod in vakalar], islev="ayristirJson")
        for (ad, kod), js_r in zip(vakalar, js_sonuclar):
            with self.subTest(ad):
                sc = belirtec.SozcukCozumleyici(kod, dosya_adi="<oyun_alanı>")
                try:
                    py_ast = _py_ast_json(ayristirici.SozdizimCozumleyici(
                        sc.belirtecleri_al(), dosya_adi="<oyun_alanı>", kaynak_kod=sc.kaynak_kod).ayristir())
                except hata.PetekHatasi:
                    py_ast = None
                self.assertNotIn("ic_hata", js_r)
                self.assertEqual(js_r.get("ast"), py_ast)

    def test_51_dongude_cozme_ic_tirnak_ve_kalip_uyesi(self):
        """2026-12-24: 'her (x, y) içinde ...', metnin {…} bölümünde metnin kendi tırnağı ve metotta unutulan 'bu.';
        çıktı, ileti, konum, ipucu ve ağaç yorumlayıcıyla birebir."""
        from petek.tests.test_cevirici import DONGU_COZME_VAKALARI, IC_TIRNAK_VAKALARI, KALIP_UYESI_VAKALARI
        for vakalar in (DONGU_COZME_VAKALARI, IC_TIRNAK_VAKALARI, KALIP_UYESI_VAKALARI):
            vakalar = [(v[0], v[1]) for v in vakalar]
            self._denklik_dogrula(vakalar, red_yasak=True)
            self._ast_dogrula(vakalar)
        # Döngünün iç adı öneride görünmez
        kod = 'her (x, y) içinde [[1, 2]]\n    yaz(_öğe_1_4)\n'
        self._denklik_dogrula([("gizli_ad", kod)], red_yasak=True)
        self.assertNotIn("demek istedin", _node_toplu_calistir(self.motor_js, [kod])[0]["hata"])

    def test_52_bit_islemleri(self):
        """bit_ve, bit_veya, bit_özel_veya, bit_değil, sola_kaydır ve sağa_kaydır tarayıcıda da çalışır (2026-12-24):
        eksi ve büyük sayılar, kaydırma sınırları, değişkenden ve UFCS ile çağrı, hata iletileri yorumlayıcıyla birebir."""
        sayilar = "[0, 1, -1, 5, -8, 255, 2 ** 31, -(2 ** 31), 2 ** 53 + 1, 2 ** 64 - 1, -(2 ** 70)]"
        ikili = "".join(f"    yaz([{ad}(a, b) her b için {sayilar}])\n" for ad in ("bit_ve", "bit_veya", "bit_özel_veya"))
        vakalar = [
            ("ikili", f"her a içinde {sayilar}\n{ikili}"),
            ("degil", f"yaz([bit_değil(a) her a için {sayilar}])\n"),
            ("kaydirma", f"her a içinde {sayilar}\n    yaz([sola_kaydır(a, n) her n için [0, 1, 7, 64]])\n"
                         "    yaz([sağa_kaydır(a, n) her n için [0, 1, 7, 64, 100]])\n"),
            ("ascii_ve_ufcs", "yaz(bit_degil(5), sola_kaydir(3, 2), (12).bit_ve(10), (1).sola_kaydır(4))\n"),
            ("degiskenden", "f = bit_özel_veya\nyaz(f(6, 3), eşle([1, 2, 3], bit_değil))\n"),
            ("tam_deger_ondalik", "yaz(bit_ve(6.0, 3))\n"),
        ]
        vakalar += [(f"hata_{i}", kod) for i, kod in enumerate([
            "yaz(bit_ve(1.5, 2))\n", 'yaz(bit_veya("a", 2))\n', "yaz(bit_özel_veya(boş, 2))\n", "yaz(bit_değil([1]))\n",
            "yaz(sola_kaydır(1, -1))\n", "yaz(sağa_kaydır(1, -1))\n", "yaz(sola_kaydır(1, 1.5))\n",
            "yaz(sola_kaydır(1, 10 ** 9))\n", "yaz(sağa_kaydır(1, 10 ** 9))\n", "yaz(bit_ve(1))\n", "yaz(bit_değil(1, 2))\n",
            "yaz(bit_ve(doğru, 1))\n",
        ])]
        self._denklik_dogrula(vakalar, red_yasak=True)
        js = _node_toplu_calistir(self.motor_js, ["yaz(bit_ve(12, 10), bit_veya(12, 10), bit_özel_veya(12, 10), bit_değil(12), "
                                                  "sola_kaydır(3, 4), sağa_kaydır(-9, 1))\n"])[0]
        self.assertEqual(js["cikti"], "8 14 6 -13 48 -5")

    def test_53_kovan_iletileri(self):
        """Yüklenen modülde olmayan ad için yakın ad önerisi tarayıcıda da yorumlayıcıdaki gibi (2026-12-24)."""
        vakalar = [
            ("yakin_islev", 'kullan "cizim" c olarak\nc.ilerii(5)\n'),
            ("yakin_deger", 'kullan "cizim" c olarak\nyaz(c.konm)\n'),
            ("uzak_ad", 'kullan "cizim" c olarak\nc.bambaşka(2)\n'),
            ("yakala", 'kullan "cizim" c olarak\ndene\n    yaz(c.konm)\nyakala h\n    yaz(h)\n'),
        ]
        self._denklik_dogrula(vakalar, red_yasak=True)
        js = _node_toplu_calistir(self.motor_js, [kod for _, kod in vakalar])
        self.assertIn("Bunu mu demek istedin: 'ileri'?", js[0]["hata"])
        self.assertNotIn("demek istedin", js[2]["hata"])

    def test_54_yerlesik_adli_degisken_ve_kume_kurucu(self):
        """2026-12-24: adı yerleşik bir işlevinki olan değişkenler, işlevlerin metni ve küme kurucu ipuçları tarayıcıda da
        yorumlayıcıdaki gibi; 2026-12-30: 'süresince' bloğu da."""
        from petek.tests.test_cevirici import (
            ISLEV_KAPSAMI_VAKALARI, ISLEV_METNI_VAKALARI, KUME_KURUCU_VAKALARI, SURESINCE_VAKALARI, YERLESIK_AD_VAKALARI
        )
        for vakalar in (YERLESIK_AD_VAKALARI, ISLEV_KAPSAMI_VAKALARI, ISLEV_METNI_VAKALARI, KUME_KURUCU_VAKALARI, SURESINCE_VAKALARI):
            vakalar = [(v[0], v[1]) for v in vakalar]
            self._denklik_dogrula(vakalar, red_yasak=True)
            self._ast_dogrula(vakalar)

    def test_55_nokta_ipuclari_alan_baslangici_ve_kopya(self):
        """2026-12-24: noktayla yazılan yanlış adın ipucu, alanın başlangıç değerinde önceki alan, 'yeni' ve kalıp dışında 'bu';
        ortak ve kendini içeren yapıların kopyası ve eşit puanlı ad önerisi (eskiden motor bunları reddederdi)."""
        from petek.tests.test_cevirici import (
            ALAN_BASLANGICI_VAKALARI, CAGRI_HEDEFI_VAKALARI, KOPYA_VAKALARI, NOKTA_VAKALARI, OZEL_AD_VAKALARI,
        )
        for vakalar in (NOKTA_VAKALARI, ALAN_BASLANGICI_VAKALARI, OZEL_AD_VAKALARI, KOPYA_VAKALARI, CAGRI_HEDEFI_VAKALARI):
            self._denklik_dogrula([(v[0], v[1]) for v in vakalar], red_yasak=True)
        self._denklik_dogrula([("esit_puan", "kapıda = 1\nkapıla = 2\nyaz(kapıya)\n"),
                               ("esit_puan_ters", "kapıla = 1\nkapıda = 2\nyaz(kapıya)\n")], red_yasak=True)

    def test_56_satir_sonu_ve_yazim_ipuclari(self):
        """2026-12-24: süren satırın hatası, başka dillerden alışılan yazımların ve karakterlerin ipucu tarayıcıda da aynı."""
        from petek.tests.test_cevirici import SATIR_SONU_GECERLI, SATIR_SONU_VAKALARI, sozcuk_ve_karakter_ipuclari
        vakalar = SATIR_SONU_VAKALARI + SATIR_SONU_GECERLI + sozcuk_ve_karakter_ipuclari()
        self._denklik_dogrula([(v[0], v[0]) for v in vakalar], red_yasak=True)

    def test_57_dort_motorun_ortak_vakalari(self):
        """2026-12-24: 'koşul değilse', beklenmeyen girinti, kopuk dallar, 'olmalı', işlenen ipuçları, 'x [1, 2] içinde',
        zincirli karşılaştırma ve öğe türü sonradan belli olan kaplar tarayıcıda da yorumlayıcıdaki gibi; ağaç da aynı."""
        from petek.tests.test_cevirici import DORT_MOTOR_VAKALARI
        vakalar = [(v[0], v[1]) for v in DORT_MOTOR_VAKALARI]
        self._denklik_dogrula(vakalar, red_yasak=True)
        self._ast_dogrula(vakalar)

    def test_58_kip_yorum_kurali(self):
        """Girintili, satır içi ve ilk koddan sonra tanınmayan '# kip:' sıradan yorumdur; ilk koddan sonra girintisiz
        bilinen kip adı ('sistem'/'eğitim'/'egitim') hata verir (tarayıcı motoru da kip_belirle ile aynı)."""
        gecerli = [
            'işlev f(kip)\n    # kip: 0 veya 1\n    döndür kip\nyaz(f(1))\n',
            'x = 1 # kip: sistem\nyaz(x)\n',
            'x = 1\n# kip: aciklama\nyaz(x)\n',
        ]
        for r in _node_toplu_calistir(self.motor_js, gecerli):
            self.assertTrue(r["destek"], r)
            self.assertEqual(r["hata"], "", r)
            self.assertEqual(r["cikti"], "1")
        for r in _node_toplu_calistir(self.motor_js, ['x = 1\n# kip: sistem\n', 'x = 1\n# kip: eğitim\n']):
            self.assertTrue(r["destek"], r)
            self.assertIn("Kip bildirimi dosyanın başında, ilk koddan önce olmalı.", r["hata"] or "")
        for r in _node_toplu_calistir(self.motor_js, ['# kip: sistm\n']):
            self.assertTrue(r["destek"], r)
            self.assertIn("Bilinmeyen kip 'sistm'", r["hata"] or "")

    def test_59_ilk_satirin_girintisi(self):
        """Çıktının yalnız sonundaki boşluklar kırpılır: ilk satırın girintisi ve baştaki boş satır programındır."""
        uyarili = "x = 5\nişlev f()\n    x = 3\nf()\n"
        vakalar = [
            ("piramit", 'yaz("  *")\nyaz(" ***")\nyaz("*****")\n', "  *\n ***\n*****"),
            ("bas_ve_son_bos_satir", 'yaz("")\nyaz("  a  ")\nyaz("")\n', "\n  a"),
            ("yalniz_bosluk", 'yaz("   ")\n', ""),
            ("yalniz_uyari", uyarili, "🐝 [Petek Uyarısı]"),
            ("cikti_ve_uyari", uyarili + 'yaz("  a")\n', "  a\n\n🐝 [Petek Uyarısı]"),
        ]
        self._denklik_dogrula([(ad, kod) for ad, kod, _ in vakalar], red_yasak=True)
        for ad, kod, bas in vakalar:
            with self.subTest(ad):
                cikti = web.petek_kodu_calistir(kod)["cikti"]
                self.assertEqual(cikti.partition("[Petek Uyarısı]")[0], bas.partition("[Petek Uyarısı]")[0])

    def test_60_oturum_kalici_cagri(self):
        """PetekMotoru.oturum: programı bir kez ayrıştırıp kalıcı oturumda işlev çağırır, durumu korur ve sıfırlar."""
        betik = (
            "const vm = require('vm');\n"
            "const fs = require('fs');\n"
            "const ctx = { console };\n"
            "vm.createContext(ctx);\n"
            "vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);\n"
            "const kod = `\n"
            "sayac = 0\n"
            "işlev baslat(ad)\n"
            "    sayac += 1\n"
            "    döndür {\"ad\": ad, \"puan\": 10, \"oran\": 1.5}\n"
            "işlev guncelle(d, artis)\n"
            "    d[\"puan\"] = d[\"puan\"] + artis[\"p\"]\n"
            "    d[\"oran\"] = d[\"oran\"] + artis[\"o\"]\n"
            "    sayac += 1\n"
            "    döndür d\n"
            "işlev durum_sayac()\n"
            "    döndür sayac\n"
            "`;\n"
            "const ot = ctx.PetekMotoru.oturum(kod);\n"
            "if (!ot.basarili) throw new Error(ot.hata);\n"
            "const r0 = ot.cagir('baslat', ['Lokum']);\n"
            "const r1 = ot.cagir('guncelle', [r0.deger, { p: 5, o: 0.25 }]);\n"
            "const r2 = ot.cagir('durum_sayac', []);\n"
            "const eksik = ot.cagir('yok_islev', []);\n"
            "ot.sifirla();\n"
            "const r3 = ot.cagir('durum_sayac', []);\n"
            "console.log(JSON.stringify({ r1: r1.js(), r1j: r1.json(), s1: r2.js(), eksikOk: !eksik.basarili, s2: r3.js() }));\n"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(self.motor_js)
            motor_yol = tf.name
        try:
            p = subprocess.run(["node", "-e", betik, motor_yol], capture_output=True, text=True, check=True)
        finally:
            os.unlink(motor_yol)
        out = json.loads(p.stdout)
        self.assertEqual(out["r1"], {"ad": "Lokum", "puan": 15, "oran": 1.75})
        self.assertEqual(json.loads(out["r1j"]), {"ad": "Lokum", "puan": 15, "oran": 1.75})
        self.assertEqual(out["s1"], 2)
        self.assertTrue(out["eksikOk"])
        self.assertEqual(out["s2"], 0)


if __name__ == "__main__":
    unittest.main()
