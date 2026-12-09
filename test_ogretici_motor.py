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

MEVCUT_DIZIN = Path(__file__).resolve().parent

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
from petek.test_cevirici import YENI_SOZDIZIMI_VAKALARI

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
        return dugum if anahtar in ("satir", "sutun") else {"tam": str(dugum)}
    if isinstance(dugum, Decimal):
        return {"ondalik": str(dugum)}
    if isinstance(dugum, (list, tuple)):
        return [_py_ast_json(x) for x in dugum]
    if isinstance(dugum, dict):
        return {k: _py_ast_json(v, k) for k, v in dugum.items()}
    if isinstance(dugum, ayristirici.Dugum):
        sonuc = {"_dugum": type(dugum).__name__}
        for k, v in vars(dugum).items():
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
        for (ad, kod), js_r in zip(ornekler, js_sonuclar):
            if not js_r.get("destek", True):
                neden = js_r.get("neden", "")
                self.assertNotIn("iç motor hatası", neden, f"[{ad}] iç motor hatası: {neden}")
                if red_yasak:
                    self.fail(f"[{ad}] desteklenmeli ama reddedildi: {neden}")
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
            self.assertEqual(py_r["cikti"], js_r["cikti"], f"[{ad}] cikti farkı\nPY: {py_r['cikti']!r}\nJS: {js_r['cikti']!r}")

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

    def test_02_dokumantasyon_ve_oyun_alani_ornekleri_esitligi(self):
        """Tüm 7 dokümantasyon örneği ve tüm 6 web oyun alanı örneği çevrimdışı motorda birebir çalışır."""
        ornekler = [(f"dok:{k}", d["ornek_kod"]) for k, d in ogretici.DOKUMANTASYON.items()]
        ornekler += [(f"web:{k}", v["kod"]) for k, v in web.ORNEKLER.items()]
        self._denklik_dogrula(ornekler, red_yasak=True, rastgele_izin=True)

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
        ornekler += [(f"dok:{k}", d["ornek_kod"]) for k, d in ogretici.DOKUMANTASYON.items()]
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
            ("kesirli_us", "yazdır(2 ** 0.5)\n"),
            ("desteklenmeyen_yerlesik", "yazdır(sinüs(1))\n"),
            ("anahtarli_siralama", "yazdır(sırala([1, 2, 3], x => -x))\n"),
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
  location: { protocol: "file:", pathname: "/docs/ogretici.html", href: "" },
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
        from petek.test_petek import BICIMLE_KOD, BICIMLE_HATALARI
        kodlar = [BICIMLE_KOD] + [k for k, _ in BICIMLE_HATALARI[:4]]
        self._denklik_dogrula([(f"bicimle_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_19_kume_denkligi_ve_ast(self):
        """Küme türü çevrimdışı motorda yorumlayıcıyla birebir (json_metin(küme) açıkça reddedilir); AST de aynı."""
        from petek.test_petek import KUME_KOD, KUME_HATALARI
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
        from petek.test_petek import KESIR_KOD, KESIR_HATALARI
        kodlar = [KESIR_KOD] + [k for k, _ in KESIR_HATALARI]
        self._denklik_dogrula([(f"kesir_{i}", k) for i, k in enumerate(kodlar)], red_yasak=True)

    def test_21_grafik_denkligi(self):
        """grafik_çiz düz metin olduğu için çevrimdışı motorda birebir; csv_oku güvenli kipte aynı iletiyle kapalı."""
        from petek.test_petek import GRAFIK_KOD, GRAFIK_HATALARI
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

if __name__ == "__main__":
    unittest.main()
