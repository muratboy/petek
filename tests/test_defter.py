"""Petek defteri (.defter) testleri: biçim, çalıştırma anlamı, CLI, Markdown/HTML üreteci ve
Python ≡ JS denkliği (biçim: editor/vscode-petek/defter.js, çalıştırma: ogretici_motor.js gozleriCalistir)."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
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

from petek import defter, ogretici
from petek.defter import Goz, ayristir, yaz, gozleri_calistir, md_html

NODE = shutil.which("node")
ANA = str(MEVCUT_DIZIN / "ana.py")
DEFTER_JS = str(MEVCUT_DIZIN / "editor" / "vscode-petek" / "defter.js")
ORNEK_DEFTER = MEVCUT_DIZIN / "ornekler" / "defter_tanitim.defter"


def _cli(*argumanlar, girdi=None, cwd=None):
    return subprocess.run([sys.executable, ANA, *argumanlar], input=girdi, capture_output=True, text=True,
                          timeout=120, cwd=cwd, env=dict(os.environ, PYTHONIOENCODING="utf-8"))


def _node(betik, girdi):
    sonuc = subprocess.run([NODE, "-e", betik], input=json.dumps(girdi, ensure_ascii=False), capture_output=True,
                           text=True, timeout=120)
    if sonuc.returncode != 0:
        raise AssertionError(f"node hatası:\n{sonuc.stderr}")
    return json.loads(sonuc.stdout)


# ---------------------------------------------------------------------------------------------
# Biçim
# ---------------------------------------------------------------------------------------------
class TestDefterBicimi(unittest.TestCase):
    def test_gozler_ve_cikti(self):
        metin = ("# Başlık\n\nAnlatım.\n\n```petek\nx = 5\nyazdır(x)\n```\n\n```çıktı\n5\n```\n\nArada.\n\n"
                 "```petek\nyazdır(1)\n```\n")
        self.assertEqual(ayristir(metin), [
            Goz("anlatim", "# Başlık\n\nAnlatım."),
            Goz("kod", "x = 5\nyazdır(x)", "5"),
            Goz("anlatim", "Arada."),
            Goz("kod", "yazdır(1)"),
        ])
        self.assertEqual(yaz(ayristir(metin)), metin)

    def test_baska_citler_ve_girinti_anlatimdir(self):
        metin = "````md\n```petek\ngöz değil\n```\n````\n\n   ```petek\ngirintili\n```\n\n~~~petek\ny = 1\n~~~\n"
        g = ayristir(metin)
        self.assertEqual([x.tur for x in g], ["anlatim", "kod"])
        self.assertIn("göz değil", g[0].kaynak)
        self.assertIn("   ```petek", g[0].kaynak)
        self.assertEqual(g[1], Goz("kod", "y = 1"))

    def test_cikti_yalniz_hemen_ardindan(self):
        g = ayristir("```petek\na\n```\n\nmetin\n\n```çıktı\nsahte\n```\n")
        self.assertEqual(g[0], Goz("kod", "a"))
        self.assertEqual(g[1].tur, "anlatim")

    def test_crlf_bom_kapanmamis(self):
        self.assertEqual(ayristir("﻿```petek\r\na\r\n```\r\n"), [Goz("kod", "a")])
        self.assertEqual(ayristir("```petek\na\nb"), [Goz("kod", "a\nb")])
        self.assertEqual(ayristir(""), [])
        self.assertEqual(yaz([]), "")

    def test_yazma_kacislari(self):
        gozler = [
            Goz("anlatim", "Örnek:\n\n```petek\nx = 1\n```"),
            Goz("kod", "a = 1", ""),
            Goz("anlatim", "```çıktı\nsahte\n```"),
            Goz("kod", "b\n```\nc", "````x"),
            Goz("anlatim", "kapanmamış\n```bal\nkod"),
        ]
        metin = yaz(gozler)
        self.assertIn("\n ```petek\nx = 1", metin)         # anlatımdaki ```petek göz sayılmasın
        self.assertIn("\n ```çıktı\nsahte", metin)         # önceki gözün çıktısı sanılmasın
        self.assertIn("````petek\nb\n```\nc\n````", metin)  # içerikteki çit kesmesin
        self.assertIn("`````çıktı\n````x\n`````", metin)
        self.assertTrue(metin.endswith("kapanmamış\n```bal\nkod\n```\n"))
        geri = ayristir(metin)
        self.assertEqual([(g.kaynak, g.cikti) for g in geri if g.tur == "kod"], [("a = 1", None), ("b\n```\nc", "````x")])
        self.assertEqual(yaz(geri), metin)

    def test_rastgele_gidis_donus(self):
        """Rastgele gözler: yazılıp okununca kod ve çıktı korunur; ikinci yazma ilkine eşittir."""
        rnd = random.Random(20261212)
        parcalar = ["", " ", "a", "yazdır(1)", "```", "````", "~~~", "```petek", "```çıktı", "   ```", "    ```",
                    "\t", "x = `y`", "```bal", "~~~petek", "- madde", "# başlık", "çıktı", "\r", "ç ı ğ"]
        for _ in range(400):
            gozler = []
            for _ in range(rnd.randint(0, 6)):
                metin = "\n".join(rnd.choice(parcalar) for _ in range(rnd.randint(0, 5)))
                if rnd.random() < 0.5:
                    cikti = "\n".join(rnd.choice(parcalar) for _ in range(rnd.randint(0, 3))) if rnd.random() < 0.7 else None
                    gozler.append(Goz("kod", metin, cikti))
                else:
                    gozler.append(Goz("anlatim", metin))
            yazili = yaz(gozler)
            geri = ayristir(yazili)
            norm = lambda s: s.replace("\r\n", "\n").replace("\r", "\n")
            beklenen = [(norm(g.kaynak), norm(g.cikti) if g.cikti else None) for g in gozler if g.tur == "kod"]
            self.assertEqual([(g.kaynak, g.cikti or None) for g in geri if g.tur == "kod"], beklenen, repr(yazili))
            self.assertEqual(yaz(geri), yazili, repr(yazili))


@unittest.skipUnless(NODE, "Node.js kurulu değil; defter.js denkliği atlandı.")
class TestDefterBicimiJsDenkligi(unittest.TestCase):
    """editor/vscode-petek/defter.js defterAyristir / defterYaz ≡ defter.ayristir / yaz."""

    def test_rastgele_belgeler(self):
        rnd = random.Random(1212)
        satirlar = ["", "  ", "metin", "```petek", "```çıktı", "``` petek uzun", "~~~petek", "~~~", "```", "````",
                    "   ```petek", "    ```petek", "```Petek", "```çıktı", "``` `", "```python", "yazdır(1)",
                    "\t", " ", "ç", "```petek\r", "x y", "````çıktı", "> ```petek"]
        belgeler = []
        for _ in range(500):
            belge = "\n".join(rnd.choice(satirlar) for _ in range(rnd.randint(0, 14)))
            if rnd.random() < 0.2:
                belge = belge.replace("\n", "\r\n")
            if rnd.random() < 0.1:
                belge = "﻿" + belge
            belgeler.append(belge + ("\n" if rnd.random() < 0.6 else ""))
        betik = (f"const d = require({json.dumps(DEFTER_JS)});"
                 "const g = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                 "process.stdout.write(JSON.stringify(g.map((m) => { const a = d.defterAyristir(m); return [a, d.defterYaz(a)]; })));")
        js = _node(betik, belgeler)
        for belge, (js_gozler, js_yazili) in zip(belgeler, js):
            py = ayristir(belge)
            self.assertEqual([g.sozluk() for g in py], js_gozler, repr(belge))
            self.assertEqual(yaz(py), js_yazili, repr(belge))


# ---------------------------------------------------------------------------------------------
# Çalıştırma anlamı
# ---------------------------------------------------------------------------------------------
class TestDefterCalistirma(unittest.TestCase):
    def test_ortak_ortam_ve_hata_sonrasi_devam(self):
        s = gozleri_calistir(["x = 5\nyazdır(x * 2)", "yazdır(y)", "yazdır(x + 1)"])
        self.assertEqual(s[0], {"cikti": "10", "hata": ""})
        self.assertIn("göz 2 - Satır 1", s[1]["hata"])
        self.assertEqual(s[2], {"cikti": "6", "hata": ""})

    def test_hata_tanimlandigi_goze_gore(self):
        s = gozleri_calistir(["işlev böl(a, b)\n    döndür a / b", "yazdır(böl(1, 0))"])
        self.assertIn("göz 1 - Satır 2", s[1]["hata"])
        self.assertIn("döndür a / b", s[1]["hata"])

    def test_sozdizimi_hatasi_yalniz_kendi_gozunde(self):
        s = gozleri_calistir(["yazdır(", "yazdır(2)"])
        self.assertIn("Sözdizim Hatası] göz 1", s[0]["hata"])
        self.assertEqual(s[1]["cikti"], "2")

    def test_ciktidan_once_yazilanlar_korunur_uyarilar_eklenir(self):
        s = gozleri_calistir(["yazdır(1)\nyazdır(2)\nyazdır(1 / 0)"])
        self.assertEqual(s[0]["cikti"], "1\n2")
        self.assertIn("Sıfıra bölme", s[0]["hata"])
        uyari = gozleri_calistir(["5 .. 1 arası her i için\n    yazdır(i)"])[0]
        self.assertIn("Petek Uyarısı", uyari["cikti"])
        self.assertNotIn("\x1b[", uyari["cikti"])
        self.assertEqual(defter.cikti_birlestir(s[0]), "1\n2\n" + s[0]["hata"])

    def test_yerlesik_adli_degisken(self):
        """Yerleşiğin adını taşıyan değişken gözler arasında yaşar; işlevdeki aynı adlı değişken yerleşiği bozmaz."""
        s = gozleri_calistir(["işlev f(l)\n    toplam = 0\n    her x içinde l\n        toplam += x\n    döndür toplam",
                              "yazdır(f([1, 2]), toplam([3]))", "toplam += 1", "toplam = 5", "toplam += 1\nyazdır(toplam)"])
        self.assertEqual([g["cikti"] for g in s], ["", "3 3", "", "", "6"])
        self.assertIn("önce '=' ile bir başlangıç değeri ver", s[2]["hata"])
        self.assertEqual([bool(g["hata"]) for g in s], [False, False, True, False, False])

    def test_klavye_temizle_ve_sistem_kipi(self):
        s = gozleri_calistir(['ad = oku("Adın?")', "girdi()", "sayı_oku()", "yazdır(1)\ntemizle()\nyazdır(2)",
                              "# kip: sistem\nyazdır(1)"])
        self.assertIn("Defterde klavyeden okunamaz: 'oku'", s[0]["hata"])
        self.assertIn("'girdi'", s[1]["hata"])
        self.assertIn("'sayı_oku'", s[2]["hata"])
        self.assertEqual(s[3], {"cikti": "2", "hata": ""})
        self.assertIn("'# kip: sistem' kullanılamaz", s[4]["hata"])

    def test_cikti_siniri(self):
        s = gozleri_calistir(['1 .. 60000 arası her i için\n    yazdır("x")'])[0]
        self.assertTrue(s["cikti"].endswith(defter.KESIK_ISARETI))
        self.assertEqual(len(s["cikti"]), defter.CIKTI_SINIRI + len(defter.KESIK_ISARETI))

    def test_calisma_klasoru_ve_kullan(self):
        eski = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            Path(d, "veri.txt").write_text("merhaba", encoding="utf-8")
            Path(d, "yardimci.bal").write_text("işlev ikiyle(x)\n    döndür x * 2\n", encoding="utf-8")
            s = gozleri_calistir(['yazdır(dosya_oku("veri.txt"))', 'kullan "yardimci"\nyazdır(ikiyle(21))'], dizin=d)
            self.assertEqual([x["cikti"] for x in s], ["merhaba", "42"], s)
        self.assertEqual(os.getcwd(), eski)

    def test_defteri_calistir_ciktilari_yazar(self):
        gozler = ayristir("A\n\n```petek\nyazdır(1)\n```\n\n```çıktı\neski\n```\n\n```petek\nx = 1\n```\n")
        defter.defteri_calistir(gozler)
        self.assertEqual([g.cikti for g in gozler if g.tur == "kod"], ["1", None])


@unittest.skipUnless(NODE, "Node.js kurulu değil; gozleriCalistir denkliği atlandı.")
class TestDefterCalistirmaJsDenkligi(unittest.TestCase):
    """ogretici_motor.js gozleriCalistir ≡ defter.gozleri_calistir (çevrimdışı HTML sayfası VS Code ile aynı sonucu verir)."""

    @classmethod
    def setUpClass(cls):
        cls.motor = ogretici.motor_js_uret()
        cls.gecici = tempfile.TemporaryDirectory()
        cls.motor_yolu = os.path.join(cls.gecici.name, "motor.js")
        Path(cls.motor_yolu).write_text(cls.motor, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.gecici.cleanup()

    def _karsilastir(self, vakalar):
        betik = (f"const m = require({json.dumps(self.motor_yolu)});"
                 "const v = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                 "process.stdout.write(JSON.stringify(v.map((k) => m.gozleriCalistir(k))));")
        js_hepsi = _node(betik, vakalar)
        destekli = 0
        for kaynaklar, js in zip(vakalar, js_hepsi):
            py = gozleri_calistir(kaynaklar)
            self.assertEqual(len(py), len(js))
            for i, (a, b) in enumerate(zip(py, js)):
                if not b.get("destek", True):
                    self.assertNotIn("iç motor hatası", b.get("neden", ""), b)
                    continue
                destekli += 1
                self.assertEqual((a["cikti"], a["hata"]), (b["cikti"], b["hata"]), f"{kaynaklar} göz {i + 1}")
        return destekli

    def test_anlam_vakalari(self):
        vakalar = [
            ["x = 5\nyazdır(x * 2)\nişlev böl(a, b)\n    döndür a / b", "yazdır(böl(1, 0))", "yazdır(x)"],
            ["kalıp Nokta\n    x = 1 / 0", "n = Nokta()", 'yazdır("son")'],
            ["yazdır(", "yazdır(1)", "y = tanımsız + 1", "yazdır(y)"],
            ['ad = oku("?")', "girdi()", "sayı_oku()", "yazdır(1)\ntemizle()\nyazdır(2)", "temizle(1)"],
            ["sabit a = 1", "a = 2", "yazdır(a)"],
            ["işlev f(n)\n    eğer n == 0 ise döndür 0\n    döndür f(n - 1)", "yazdır(f(200))"],
            ["s = 0\n1 .. 10 arası her i için\n    s += i", "yazdır(s)", "yazdır([i * i her i için 1 .. 5 arası])"],
            ["5 .. 1 arası her i için\n    yazdır(i)", "yazdır(1)\nyazdır(1 / 0)"],
            ["işlev f()\n    temizle = 3\n    döndür temizle", "yazdır(f())"],
            ['1 .. 60000 arası her i için\n    yazdır("x")'],
            # Adı yerleşik bir işlevinki olan değişken: ilk göze kadar yerleşik, işlevde atanırsa işlevin yereli
            ["işlev f(l)\n    toplam = 0\n    her x içinde l\n        toplam += x\n    döndür toplam", "yazdır(f([1, 2]), toplam([3]))",
             "toplam += 1", "toplam = 5", "yazdır(toplam, f([4]))", "toplam += 1\nyazdır(toplam)", "yazdır(toplam([1]))"],
        ]  # dosya işlevleri kasıtlı olarak farklı: tarayıcıda kapalı (test_js_acik_retleri)
        self.assertGreaterEqual(self._karsilastir(vakalar), 25)

    def test_ornek_defter(self):
        kaynaklar = [g.kaynak for g in ayristir(ORNEK_DEFTER.read_text(encoding="utf-8")) if g.tur == "kod"]
        self.assertEqual(self._karsilastir([kaynaklar]), len(kaynaklar))

    def test_js_acik_retleri(self):
        betik = (f"const m = require({json.dumps(self.motor_yolu)});"
                 "const v = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                 "process.stdout.write(JSON.stringify(m.gozleriCalistir(v)));")
        js = _node(betik, ["# kip: sistem\nyazdır(1)", "yazdır(2)"])
        self.assertFalse(js[0]["destek"])
        self.assertIn("petek defter", js[0]["hata"])
        self.assertEqual(js[1], {"cikti": "", "hata": "", "destek": False, "neden": "önceki göz çevrimdışı motorda çalıştırılamadı"})
        js = _node(betik, ['dosya_oku("a.txt")'])
        self.assertIn("tarayıcıda çalışan defterde kullanılamaz", js[0]["hata"])


# ---------------------------------------------------------------------------------------------
# Komut satırı
# ---------------------------------------------------------------------------------------------
class TestDefterCli(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.dizin = Path(self.gecici.name)
        self.yol = self.dizin / "ders.defter"
        self.yol.write_text("# Ders\n\n```petek\nyazdır(6 * 7)\n```\n\n```petek\nyazdır(z)\n```\n", encoding="utf-8")

    def tearDown(self):
        self.gecici.cleanup()

    def test_ciktilari_yazar_ve_tekrar_degistirmez(self):
        r = _cli("defter", str(self.yol))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2 göz çalıştı, çıktılar güncellendi", r.stdout)
        self.assertIn("✗ göz 2:", r.stdout)
        metin = self.yol.read_text(encoding="utf-8")
        self.assertIn("```çıktı\n42\n```", metin)
        self.assertIn("göz 2 - Satır 1", metin)
        zaman = self.yol.stat().st_mtime_ns
        r = _cli("defter", str(self.yol))
        self.assertIn("çıktılar zaten günceldi", r.stdout)
        self.assertEqual(self.yol.stat().st_mtime_ns, zaman)

    def test_dogrudan_dosya_adi(self):
        r = _cli(str(self.yol))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[Petek Defter]", r.stdout)

    def test_html(self):
        once = self.yol.read_text(encoding="utf-8")
        hedef = self.dizin / "sayfa.html"
        r = _cli("defter", str(self.yol), "--html", "-o", str(hedef))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.yol.read_text(encoding="utf-8"), once, "--html defteri değiştirmez")
        sayfa = hedef.read_text(encoding="utf-8")
        self.assertIn("<title>Ders</title>", sayfa)
        self.assertIn("gozleriCalistir", sayfa)
        self.assertIn(">42</pre>", sayfa)
        # 'petek html ders.defter' oyun alanını defterin üzerine yazmaz, defterin HTML'ini üretir
        r = _cli("html", str(self.yol))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.yol.read_text(encoding="utf-8"), once)
        self.assertTrue((self.dizin / "ders.html").exists())

    VEKIL = '# Ders\n\nNotlarım.\n\n```petek\nyaz(ortam_al("PETEK_BOZUK"))\n```\n'

    def test_yazilamayan_cikti_defteri_bosaltmaz(self):
        """2026-12-24: UTF-8'e çevrilemeyen çıktıda defter boş bir dosyaya dönüşüyordu."""
        self.yol.write_text(self.VEKIL, encoding="utf-8")
        for ek in ((), ("--html",)):
            with self.subTest(ek=ek):
                with unittest.mock.patch.dict(os.environ, {"PETEK_BOZUK": "\udcff"}):  # UTF-8 olmayan bayt
                    r = _cli("defter", str(self.yol), *ek)
                self.assertEqual((r.returncode, r.stdout), (1, ""))
                self.assertIn("eşi olmayan vekil karakter (U+DCFF)", r.stderr)
                self.assertEqual(self.yol.read_text(encoding="utf-8"), self.VEKIL)
        self.assertEqual([p.name for p in self.dizin.iterdir()], ["ders.defter"])

    def test_calisirken_degisen_defter_ezilmez(self):
        """Gözler çalışırken kaydedilen değişikliğin üzerine yazılmaz."""
        self.yol.write_text('```petek\ndosya_ekle("ders.defter", "\\nYeni notum.\\n")\nyaz(1)\n```\n', encoding="utf-8")
        r = _cli("defter", str(self.yol))
        self.assertEqual(r.returncode, 1)
        self.assertIn("gözler çalışırken değişti; çıktılar yazılmadı.", r.stderr)
        self.assertTrue(self.yol.read_text(encoding="utf-8").endswith("yaz(1)\n```\n\nYeni notum.\n"))

    @unittest.skipUnless(os.name == "posix", "POSIX dosya izinleri gerekli")
    def test_bag_ve_izin_korunur(self):
        self.yol.chmod(0o640)
        bag = self.dizin / "bag.defter"
        bag.symlink_to(self.yol)
        r = _cli("defter", str(bag))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(bag.is_symlink())
        self.assertIn("```çıktı\n42\n```", self.yol.read_text(encoding="utf-8"))
        self.assertEqual(self.yol.stat().st_mode & 0o777, 0o640)
        self.assertEqual(sorted(p.name for p in self.dizin.iterdir()), ["bag.defter", "ders.defter"])

    def test_json_kipi(self):
        r = _cli("defter", "--json", girdi=json.dumps({"gozler": ["x = 2", "yazdır(x * 21)", "yazdır(ç)"]}))
        self.assertEqual(r.returncode, 0, r.stderr)
        sonuc = json.loads(r.stdout)
        self.assertEqual(sonuc["surum"], 1)
        self.assertEqual(sonuc["gozler"][:2], [{"cikti": "", "hata": ""}, {"cikti": "42", "hata": ""}])
        self.assertIn("göz 3", sonuc["gozler"][2]["hata"])
        self.assertTrue(r.stdout.isascii())
        r = _cli("defter", "--json", girdi=json.dumps({"gozler": ['yazdır(dosya_oku("veri.txt"))'], "dizin": str(self.dizin)}))
        self.assertIn("bulunamadı", json.loads(r.stdout)["gozler"][0]["hata"])
        (self.dizin / "veri.txt").write_text("içerik", encoding="utf-8")
        r = _cli("defter", "--json", girdi=json.dumps({"gozler": ['yazdır(dosya_oku("veri.txt"))'], "dizin": str(self.dizin)}))
        self.assertEqual(json.loads(r.stdout)["gozler"][0]["cikti"], "içerik")

    def test_hatali_kullanim(self):
        r = _cli("defter", "--json", girdi="bozuk")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Defter isteği okunamadı", r.stderr)
        self.assertEqual(_cli("defter").returncode, 1)
        r = _cli("defter", str(self.dizin / "yok.defter"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("bulunamadı", r.stderr)
        r = _cli("defter", str(MEVCUT_DIZIN / "ornekler" / "01_merhaba.bal"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("uzantı .defter olmalı", r.stderr)

    def test_yardim_metninde(self):
        self.assertIn("petek defter <ders.defter>", _cli("--help").stdout)

    def test_ornek_defter_guncel(self):
        """ornekler/defter_tanitim.defter çalıştırılınca değişmez (çıktılar güncel)."""
        metin = ORNEK_DEFTER.read_text(encoding="utf-8")
        gozler = ayristir(metin)
        defter.defteri_calistir(gozler, dizin=str(ORNEK_DEFTER.parent))
        self.assertEqual(yaz(gozler), metin, "Örnek defter eski: python3 ana.py defter ornekler/defter_tanitim.defter")


# ---------------------------------------------------------------------------------------------
# Markdown ve HTML
# ---------------------------------------------------------------------------------------------
class TestDefterHtml(unittest.TestCase):
    def test_markdown(self):
        h = md_html("# Başlık *e*\n\n**k** _e_ degisken_adi `a_b`\n\n- bir\n- iki\n\n1. sıra\n\n> alıntı\n\n"
                    "| a | b |\n|:--|--:|\n| 1 | 2 |\n\n```petek\nx = 1 < 2\n```\n\n---")
        for parca in ("<h1>Başlık <em>e</em></h1>", "<strong>k</strong> <em>e</em> degisken_adi <code>a_b</code>",
                      "<ul><li>bir</li><li>iki</li></ul>", "<ol><li>sıra</li></ol>", "<blockquote><p>alıntı</p></blockquote>",
                      '<th style="text-align:left">a</th>', '<td style="text-align:right">2</td>',
                      '<pre><code class="dil-petek">x = 1 &lt; 2</code></pre>', "<hr>"):
            self.assertIn(parca, h)

    def test_markdown_guvenli(self):
        h = md_html('<script>alert(1)</script> [a](javascript:alert(1)) [b](https://o.org/x_y_z) ![r](" onerror="x)')
        self.assertNotIn("<script>", h)
        self.assertNotIn('href="javascript', h)
        self.assertIn('<a href="https://o.org/x_y_z">b</a>', h)
        self.assertNotIn("onerror=\"", h)

    def test_sayfa(self):
        gozler = [Goz("anlatim", "# Başlık <b>"), Goz("kod", 'yazdır("__MOTOR__ </textarea>")', "eski"),
                  Goz("kod", "yazdır(2)")]
        sayfa = defter.html_uret(gozler, "Başlık <b>", [{"cikti": "</pre>", "hata": ""}, {"cikti": "", "hata": "hata <x>"}])
        self.assertIn("<title>Başlık &lt;b&gt;</title>", sayfa)
        self.assertEqual(sayfa.count("<script>"), 2)
        self.assertIn("&quot;__MOTOR__ &lt;/textarea&gt;&quot;", sayfa)
        self.assertIn("&lt;/pre&gt;", sayfa)
        self.assertIn('<span class="hata">hata &lt;x&gt;</span>', sayfa)
        self.assertNotIn("</script", ogretici.motor_js_uret())


if __name__ == "__main__":
    unittest.main()
