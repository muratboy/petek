"""
test_editor.py - Petek VS Code Editör Eklentisi Doğrulama Testleri

Bu modül, editor/vscode-petek altındaki JSON dosyalarını, sözdizimi tanımlarını,
dil yapılandırmasını ve Petek çekirdek belirteç/yerleşik fonksiyonlarıyla
olan uyumunu denetler.
"""

import json
import os
import shutil
import subprocess
import sys
import unittest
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

from petek.belirtec import ANAHTAR_KELIMELER
from petek.yerlesik import varsayilan_ortami_olustur


class TestEditorVSCode(unittest.TestCase):
    """Petek VS Code eklenti dosyalarının doğrulama testleri."""

    @classmethod
    def setUpClass(cls):
        cls.editor_dir = MEVCUT_DIZIN / "editor" / "vscode-petek"
        cls.package_json_path = cls.editor_dir / "package.json"
        cls.lang_config_path = cls.editor_dir / "language-configuration.json"
        cls.grammar_path = cls.editor_dir / "syntaxes" / "petek.tmLanguage.json"

    def test_json_dosyalari_var_ve_gecerli(self):
        """Üç JSON dosyasının da var olduğunu ve geçerli JSON biçiminde olduğunu doğrular."""
        for dosya_yolu in [self.package_json_path, self.lang_config_path, self.grammar_path]:
            self.assertTrue(dosya_yolu.is_file(), f"Dosya bulunamadı: {dosya_yolu}")
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                try:
                    veri = json.load(f)
                    self.assertIsInstance(veri, dict, f"{dosya_yolu.name} kök nesnesi sözlük olmalı.")
                except json.JSONDecodeError as e:
                    self.fail(f"{dosya_yolu.name} geçerli JSON değil: {e}")

    def test_package_json_yapisi_ve_uzantisi(self):
        """package.json dosyasının doğru alanları ve .bal uzantısını içerdiğini doğrular."""
        with open(self.package_json_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)

        self.assertEqual(pkg.get("name"), "petek-dili")
        self.assertEqual(pkg.get("displayName"), "Petek")
        self.assertEqual(pkg.get("publisher"), "petek")
        self.assertEqual(pkg.get("version"), "0.1.0")
        self.assertIn("engines", pkg)
        self.assertEqual(pkg["engines"].get("vscode"), "^1.80.0")

        contributes = pkg.get("contributes", {})
        self.assertIn("languages", contributes)
        languages = contributes["languages"]
        self.assertIsInstance(languages, list)
        self.assertGreater(len(languages), 0)

        petek_lang = languages[0]
        self.assertEqual(petek_lang.get("id"), "petek")
        self.assertIn("Petek", petek_lang.get("aliases", []))
        self.assertIn("petek", petek_lang.get("aliases", []))
        self.assertIn(".bal", petek_lang.get("extensions", []))
        self.assertEqual(petek_lang.get("configuration"), "./language-configuration.json")

        self.assertIn("grammars", contributes)
        grammars = contributes["grammars"]
        self.assertIsInstance(grammars, list)
        self.assertGreater(len(grammars), 0)

        petek_grammar = grammars[0]
        self.assertEqual(petek_grammar.get("language"), "petek")
        self.assertEqual(petek_grammar.get("scopeName"), "source.petek")
        self.assertEqual(petek_grammar.get("path"), "./syntaxes/petek.tmLanguage.json")

    def test_language_configuration_kurallari(self):
        """language-configuration.json dosyasının yorum, ayraç ve girinti kurallarını doğrular."""
        with open(self.lang_config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)

        # Yorum kuralları
        comments = cfg.get("comments", {})
        self.assertEqual(comments.get("lineComment"), "#")
        self.assertEqual(comments.get("blockComment"), ["/*", "*/"])

        # Parantez çiftleri
        brackets = cfg.get("brackets", [])
        self.assertIn(["{", "}"], brackets)
        self.assertIn(["[", "]"], brackets)
        self.assertIn(["(", ")"], brackets)

        # Otomatik tamamlama çiftleri
        auto_closing = [pair.get("open") for pair in cfg.get("autoClosingPairs", []) if isinstance(pair, dict)]
        for ch in ["{", "[", "(", "\"", "'"]:
            self.assertIn(ch, auto_closing, f"'{ch}' autoClosingPairs içinde bulunamadı.")

        # Girinti kuralı (: veya yap veya ise ile biten satırlar)
        indent_rules = cfg.get("indentationRules", {})
        increase_indent = indent_rules.get("increaseIndentPattern", "")
        on_enter = cfg.get("onEnterRules", [])

        girinti_hedef = (
            all(kelime in increase_indent for kelime in [":", "yap", "ise"])
            or any(
                all(kelime in rule.get("beforeText", "") for kelime in [":", "yap", "ise"])
                for rule in on_enter
            )
        )
        self.assertTrue(girinti_hedef, "Girinti kuralında ':', 'yap' ve 'ise' bulunmalıdır.")

    def test_anahtar_kelimeler_gramerde_mevcut(self):
        """belirtec.py içindeki ANAHTAR_KELIMELER sözlüğünün her anahtarının grammar dosyasında geçtiğini doğrular."""
        with open(self.grammar_path, "r", encoding="utf-8") as f:
            grammar_metin = f.read()

        eksik_anahtarlar = []
        for anahtar in ANAHTAR_KELIMELER:
            if anahtar not in grammar_metin:
                eksik_anahtarlar.append(anahtar)

        self.assertEqual(
            eksik_anahtarlar,
            [],
            f"Şu anahtar kelimeler grammar dosyasında bulunamadı: {eksik_anahtarlar}"
        )

    def test_yerlesik_fonksiyonlar_gramerde_mevcut(self):
        """yerlesik.py varsayilan_ortami_olustur() içindeki tüm çağrılabilir yerleşiklerin grammar dosyasında geçtiğini doğrular."""
        with open(self.grammar_path, "r", encoding="utf-8") as f:
            grammar_metin = f.read()

        env = varsayilan_ortami_olustur()
        eksik_yerlesikler = []
        for ad, deger in env.items():
            if callable(deger):
                if ad not in grammar_metin:
                    eksik_yerlesikler.append(ad)

        self.assertEqual(
            eksik_yerlesikler,
            [],
            f"Şu yerleşik fonksiyonlar grammar dosyasında bulunamadı: {eksik_yerlesikler}"
        )

    def test_duzenli_ifadeler_ve_kelime_sinirlari(self):
        """Grammar içindeki tüm match/begin/end düzenli ifadelerinin boş olmadığını ve \b içermediğini doğrular."""
        with open(self.grammar_path, "r", encoding="utf-8") as f:
            grammar = json.load(f)

        regex_kaliplari = []

        def kaliplari_topla(dugum):
            if isinstance(dugum, dict):
                for anahtar, deger in dugum.items():
                    if anahtar in ("match", "begin", "end") and isinstance(deger, str):
                        regex_kaliplari.append((anahtar, deger))
                    else:
                        kaliplari_topla(deger)
            elif isinstance(dugum, list):
                for eleman in dugum:
                    kaliplari_topla(eleman)

        kaliplari_topla(grammar)
        self.assertGreater(len(regex_kaliplari), 0, "Grammar dosyasında hiçbir düzenli ifade bulunamadı.")

        # regex modülü varsa derleme testi, yoksa boş olmama kontrolü
        has_regex = False
        try:
            import regex
            has_regex = True
        except ImportError:
            pass

        for anahtar, kalip in regex_kaliplari:
            self.assertTrue(len(kalip.strip()) > 0, f"{anahtar} boş olamaz.")
            # Türkçe harfler için \b kullanılmamalı kuralı
            self.assertNotIn(
                r"\b",
                kalip,
                f"Düzenli ifadede '\\b' tespit edildi, yerine (?<![\\p{{L}}\\p{{N}}_]) kullanılmalı: {kalip}"
            )
            if has_regex:
                try:
                    regex.compile(kalip)
                except Exception as e:
                    self.fail(f"Geçersiz regex kalıbı ({anahtar}): {kalip} - Hata: {e}")

    def test_package_json_lsp_istemci_alanlari(self):
        """package.json dosyasının LSP istemcisi ve yapılandırma alanlarını doğrulama."""
        with open(self.package_json_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)

        # Temel eklenti giriş noktası ve dille tetiklenme
        self.assertEqual(pkg.get("main"), "./extension.js")
        self.assertEqual(pkg.get("activationEvents"), ["onLanguage:petek", "onNotebook:petek-defter",
                                                       "workspaceContains:**/*.bal", "workspaceContains:**/*.defter"])

        # Sıfır bağımlılık kuralı: dependencies alanı bulunmamalı
        self.assertNotIn("dependencies", pkg, "Sıfır bağımlılık kuralı: package.json 'dependencies' içeremez.")

        # contributes.configuration alanları
        contributes = pkg.get("contributes", {})
        self.assertIn("configuration", contributes, "contributes.configuration tanımlanmalıdır.")
        cfg = contributes["configuration"]
        props = cfg.get("properties", {})

        # petek.sunucu.komut
        self.assertIn("petek.sunucu.komut", props)
        komut_prop = props["petek.sunucu.komut"]
        self.assertEqual(komut_prop.get("type"), "array")
        self.assertEqual(komut_prop.get("default"), ["petek", "lsp"])

        # petek.denetim
        self.assertIn("petek.denetim", props)
        denetim_prop = props["petek.denetim"]
        self.assertEqual(denetim_prop.get("type"), "boolean")
        self.assertEqual(denetim_prop.get("default"), True)

        # petek.sunucu.etkin
        self.assertIn("petek.sunucu.etkin", props)
        etkin_prop = props["petek.sunucu.etkin"]
        self.assertEqual(etkin_prop.get("type"), "boolean")
        self.assertEqual(etkin_prop.get("default"), True)

    def test_lsp_istemci_js_testleri(self):
        """Node.js mevcutsa editor/vscode-petek/test/istemci.test.js dosyasını çalıştırır."""
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("Sistemde Node.js yürütülebilir dosyası bulunamadı, JS testleri atlanıyor.")

        test_dosyasi = self.editor_dir / "test" / "istemci.test.js"
        self.assertTrue(test_dosyasi.is_file(), f"JS test dosyası bulunamadı: {test_dosyasi}")

        sonuc = subprocess.run(
            [node_bin, str(test_dosyasi)],
            capture_output=True,
            text=True,
            timeout=60
        )
        self.assertEqual(
            sonuc.returncode,
            0,
            f"JS testleri başarısız oldu (çıkış kodu: {sonuc.returncode}):\nSTDOUT:\n{sonuc.stdout}\nSTDERR:\n{sonuc.stderr}"
        )

    def test_defter_js_testleri(self):
        """Node.js mevcutsa defter görünümü (defter.js) testlerini çalıştırır: biçim, serileştirici, gerçek 'petek defter --json'."""
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("Sistemde Node.js yürütülebilir dosyası bulunamadı, JS testleri atlanıyor.")
        test_dosyasi = self.editor_dir / "test" / "defter.test.js"
        ortam = dict(os.environ, PETEK_PYTHON=sys.executable)
        sonuc = subprocess.run([node_bin, str(test_dosyasi)], capture_output=True, text=True, timeout=180, env=ortam)
        self.assertEqual(sonuc.returncode, 0, f"Defter JS testleri başarısız:\nSTDOUT:\n{sonuc.stdout}\nSTDERR:\n{sonuc.stderr}")

    def test_package_json_defter_katkilari(self):
        """.defter defter türü, denetleyici etkinleştirmesi ve 'Petek: Yeni Defter' komutu."""
        with open(self.package_json_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)
        defterler = pkg["contributes"].get("notebooks", [])
        self.assertEqual(len(defterler), 1)
        self.assertEqual(defterler[0]["type"], "petek-defter")
        self.assertEqual(defterler[0]["selector"], [{"filenamePattern": "*.defter"}])
        komutlar = {k["command"] for k in pkg["contributes"]["commands"]}
        self.assertIn("petek.defterOlustur", komutlar)
        self.assertIn({"command": "petek.defterOlustur", "group": "notebook"}, pkg["contributes"]["menus"]["file/newFile"])
        # .defter dosyası Gezgin'de kendi simgesiyle görünür (simgeyi dil katkısı verir); metin olarak açılınca
        # anlatım Markdown, ```petek gözleri Petek renklendirmesiyle
        diller = {d["id"]: d for d in pkg["contributes"]["languages"]}
        self.assertEqual(diller["petek-defter"]["extensions"], [".defter"])
        self.assertEqual(diller["petek-defter"]["icon"],
                         {"light": "./images/defter-ikon.svg", "dark": "./images/defter-ikon.svg"})
        self.assertIn("<svg", (self.editor_dir / "images" / "defter-ikon.svg").read_text(encoding="utf-8"))
        gramer = next(g for g in pkg["contributes"]["grammars"] if g["language"] == "petek-defter")
        self.assertEqual(gramer["embeddedLanguages"], {"meta.embedded.block.petek": "petek"})
        with open(self.editor_dir / gramer["path"], encoding="utf-8") as f:
            defter_gramer = json.load(f)
        self.assertEqual(defter_gramer["scopeName"], gramer["scopeName"])
        self.assertEqual(defter_gramer["patterns"], [{"include": "#petek-gozu"}, {"include": "text.html.markdown"}])
        goz = defter_gramer["repository"]["petek-gozu"]
        self.assertIn("(petek)", goz["begin"])
        self.assertEqual(goz["patterns"][0]["contentName"], "meta.embedded.block.petek")
        self.assertEqual(goz["patterns"][0]["patterns"], [{"include": "source.petek"}])
        # extension.js aynı türü kaydeder ve defter gözlerini dil sunucusuna göndermez
        js = (self.editor_dir / "defter.js").read_text(encoding="utf-8")
        self.assertIn("const DEFTER_TURU = 'petek-defter';", js)
        self.assertNotIn("require('vscode')", js)
        ext = (self.editor_dir / "extension.js").read_text(encoding="utf-8")
        self.assertIn("vscode-notebook-cell", ext)
        self.assertNotIn("languageId !== 'petek'", ext)

    def test_sinav_gezgini_js_testleri(self):
        """Node.js mevcutsa Test Gezgini (sinav.js) testlerini çalıştırır: keşif ve gerçek 'petek test --json' koşusu."""
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("Sistemde Node.js yürütülebilir dosyası bulunamadı, JS testleri atlanıyor.")
        test_dosyasi = self.editor_dir / "test" / "sinav.test.js"
        ortam = dict(os.environ, PETEK_PYTHON=sys.executable)
        sonuc = subprocess.run([node_bin, str(test_dosyasi)], capture_output=True, text=True, timeout=180, env=ortam)
        self.assertEqual(sonuc.returncode, 0, f"Test Gezgini JS testleri başarısız:\nSTDOUT:\n{sonuc.stdout}\nSTDERR:\n{sonuc.stderr}")

    def test_snippets_komutlar_ve_dil_yapilandirmasi_gelistirmeleri(self):
        """Snippets, komutlar, menüler, anlamsal renklendirme ayarı, wordPattern ve folding doğrulaması."""
        with open(self.package_json_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)

        contributes = pkg["contributes"]
        snippets_cfg = contributes.get("snippets", [])
        self.assertTrue(any(s.get("language") == "petek" and s.get("path") == "./snippets/petek.json" for s in snippets_cfg))

        snippets_path = self.editor_dir / "snippets" / "petek.json"
        self.assertTrue(snippets_path.is_file())
        with open(snippets_path, "r", encoding="utf-8") as f:
            snippets = json.load(f)
        self.assertGreaterEqual(len(snippets), 10)
        for ad, icerik in snippets.items():
            self.assertIn("prefix", icerik, ad)
            self.assertIn("body", icerik, ad)

        # Her parçacık varsayılan değerleriyle açılınca geçerli Petek kodu olmalı (boş yer tutucuya 'boş' yazılır)
        import re
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici

        def ac(metin):
            onceki = None
            while onceki != metin:
                onceki = metin
                metin = re.sub(r"\$\{\d+:([^${}]*)\}", r"\1", metin)
            return re.sub(r"\$\{\d+\}|\$\d+", "boş", metin)

        for ad, icerik in snippets.items():
            with self.subTest(parcacik=ad):
                kod = ac("\n".join(icerik["body"])).replace("\t", "    ") + "\n"
                belirtecler = SozcukCozumleyici(kod).belirtecleri_al()
                SozdizimCozumleyici(belirtecler, kaynak_kod=kod).ayristir()

        komut_adlari = {c["command"] for c in contributes.get("commands", [])}
        for beklenen in (
            "petek.dosyaCalistir",
            "petek.dosyaHizliCalistir",
            "petek.dosyaDenetle",
            "petek.dosyaDerle",
            "petek.sunucuYenidenBaslat",
            "petek.kabukAc",
            "petek.ogreticiAc",
            "petek.derlenebilirlikAyrinti",
        ):
            self.assertIn(beklenen, komut_adlari)
        # Test Gezgini hiçbir .bal açılmadan sınavları listeleyebilsin
        self.assertIn("workspaceContains:**/*.bal", pkg.get("activationEvents", []))

        props = contributes["configuration"]["properties"]
        self.assertIn("petek.anlamsalRenklendirme", props)
        self.assertEqual(props["petek.anlamsalRenklendirme"].get("default"), True)
        self.assertEqual(props["petek.derlenebilirlikGostergesi"].get("default"), True)

        with open(self.lang_config_path, "r", encoding="utf-8") as f:
            lcfg = json.load(f)
        self.assertIn("çğıöşü", lcfg.get("wordPattern", ""))
        self.assertTrue(lcfg.get("folding", {}).get("offSide"))
        self.assertIn("decreaseIndentPattern", lcfg.get("indentationRules", {}))

    def test_gramer_gelistirilmis_kapsamlar(self):
        """Geliştirilmiş TextMate gramerinin yeni kapsamları ve Petek 0.7.0 yapılarını içerdiğini doğrular."""
        with open(self.grammar_path, "r", encoding="utf-8") as f:
            metin = f.read()
        gramer = json.loads(metin)

        repo = gramer.get("repository", {})
        for depo_anahtari in (
            "distributive-numbers",
            "string-interpolation",
            "import-statement",
            "function-parameters",
            "variable-declaration",
            "lambda-parameters",
            "type-annotation",
            "member-access",
            "comment-tags",
        ):
            self.assertIn(depo_anahtari, repo)

        for parca in (
            "meta.format.suffix.petek",
            "variable.other.property.petek",
            "entity.name.function.method.petek",
            "variable.parameter.petek",
            "storage.type.function.arrow.petek",
            "support.constant.math.petek",
            "değişir",
            "PI",
            "==|!=|<=|>=|<|>",
        ):
            self.assertIn(parca, metin)

    def test_lsp_cok_modullu_belgede_sahte_modul_hatasi_yok(self):
        """LSP, denetleyiciye ham 'file://' adresi yerine dosya yolunu verir: 'kullan "tur"' belgenin klasöründe bulunur
        (ham adresle yol '<cwd>/file:/...' olup sahte 'modül bulunamadı' tanıları çıkıyordu)."""
        from petek import lsp as lsp_modulu

        self.assertEqual(lsp_modulu._uri_dosya_yolu("file:///ev/a%C5%9F%20b.bal"), "/ev/aş b.bal")
        self.assertEqual(lsp_modulu._uri_dosya_yolu("untitled:Adsız-1"), "untitled:Adsız-1")
        yol = str(MEVCUT_DIZIN / "oz_derleyici" / "belirtec.bal")
        sunucu = lsp_modulu.PetekDilSunucusu()
        uri = Path(yol).as_uri()
        with open(yol, encoding="utf-8") as f:
            sunucu.belgeler[uri] = f.read()
        yayinlanan = []
        eski = sunucu.bildirim_gonder
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
        try:
            sunucu.tani_yayinla(uri)
        finally:
            sunucu.bildirim_gonder = eski
        tanilar = [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]
        self.assertFalse([t for t in tanilar if "modülü bulunamadı" in t["message"]], tanilar[:3])

    def test_lsp_kullan_ile_gelen_adlar(self):
        """Düzenleyici 'dene' içindeki 'kullan'ın getirdiği adları tanır; 'kullan'dan önceki kullanımı kendi
        satırında gösterir. Kovan dosyası değişince belge yeni hâline göre denetlenir (2026-12-23)."""
        import tempfile
        from petek import lsp as lsp_modulu

        def tanilar(kod):
            sunucu.belgeler[uri] = kod
            yayinlanan.clear()
            sunucu.tani_yayinla(uri)
            return [(t["range"]["start"]["line"], t["message"]) for y, p in yayinlanan
                    if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]

        sunucu, yayinlanan = lsp_modulu.PetekDilSunucusu(), []
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
        with tempfile.TemporaryDirectory(prefix="petek_lsp_kullan_") as td:
            uri = Path(td, "ana.bal").as_uri()
            Path(td, "kovan.bal").write_text("N = 1\nişlev f(x) = x\n", encoding="utf-8")
            gecerli = 'dene\n    kullan "kovan"\nyakala h\n    yaz(h)\nyaz(f(N))\nN = 5\n'
            self.assertEqual(tanilar(gecerli), [])
            (satir, ileti), = tanilar('yaz(N)\nkullan "kovan"\n')
            self.assertEqual(satir, 0)
            self.assertIn("'N' adını, onu getiren 'kullan' satırından önce kullanıyorsun.", ileti)
            Path(td, "kovan.bal").write_text("N = 1\nişlev f(x, y) = x\n", encoding="utf-8")
            (satir, ileti), = tanilar(gecerli)
            self.assertEqual(satir, 4)
            self.assertIn("'y' parametresine değer verilmedi.", ileti)

    def test_lsp_dilim_ve_cok_boyut_hizli_duzeltmeleri(self):
        """Eski '[a .. b]' dilimi ve 'm[1, 2]' tanıları, ipucundaki öneriyi uygulayan hızlı düzeltme sunar (2026-12-01)."""
        from petek import lsp as lsp_modulu

        sunucu = lsp_modulu.PetekDilSunucusu()
        sonuc = {}
        for kod in ("l = [1, 2, 3]\nyazdır(l[ 0 .. uzunluk(l) - 1 ], 1)\n",
                    "m = [[1, 2], [3, 4]]\nyazdır(\"[a, b]\", m[1, f(2, 3)])\n"):
            uri = "file:///hizli_duzeltme.bal"
            sunucu.belgeler[uri] = kod
            yayinlanan = []
            eski_bildirim = sunucu.bildirim_gonder
            sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
            try:
                sunucu.tani_yayinla(uri)
            finally:
                sunucu.bildirim_gonder = eski_bildirim
            tanilar = [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]
            self.assertEqual(len(tanilar), 1, tanilar)
            eylemler = sunucu.textDocument_codeAction({
                "textDocument": {"uri": uri},
                "range": {"start": {"line": 0, "character": 0}, "end": {"line": 2, "character": 0}},
                "context": {"diagnostics": tanilar},
            })
            self.assertEqual(len(eylemler), 1, eylemler)
            duzenleme = eylemler[0]["edit"]["changes"][uri][0]
            satir = kod.splitlines()[duzenleme["range"]["start"]["line"]]
            sonuc[kod] = (satir[:duzenleme["range"]["start"]["character"]] + duzenleme["newText"]
                          + satir[duzenleme["range"]["end"]["character"]:])
        self.assertEqual(list(sonuc.values()), ["yazdır(l[0:uzunluk(l)], 1)", 'yazdır("[a, b]", m[1][f(2, 3)])'])

    def test_lsp_derlenebilirlik_istegi(self):
        """'petek/derlenebilirlik' özel isteği: derleyicinin kendi açık ret kararı (satırıyla), sistem kipi, sözdizimi
        hatası; C derleyicisi çağrılmaz, stdout'a (JSON-RPC akışı) hiçbir şey sızmaz, aynı metin önbellekten döner."""
        import contextlib
        import io
        from petek.lsp import PetekDilSunucusu

        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(), cikti_akisi=io.BytesIO())
        istek = lambda uri: sunucu.petek_derlenebilirlik({"textDocument": {"uri": uri}})
        sunucu.belgeler["file:///tmp/a.bal"] = "değişken x = 2\nyazdır(x ** 10)\n"
        sunucu.belgeler["file:///tmp/b.bal"] = 'yazdır(1)\ndeğişken s = {1: "a", "b": 2}\n'
        sunucu.belgeler["file:///tmp/c.bal"] = "# kip: sistem\nişlev ana() -> tam32:\n    döndür 0\n"
        sunucu.belgeler["file:///tmp/d.bal"] = "yazdır((1\n"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            a, b, c, d = (istek(f"file:///tmp/{h}.bal") for h in "abcd")
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(a, {"durum": "derlenebilir"})
        self.assertEqual(b["durum"], "derlenemez")
        self.assertEqual(b["satir"], 2)
        self.assertTrue(b["neden"])
        self.assertEqual(c["durum"], "sistem")
        self.assertEqual(d["durum"], "hatali")
        # Kesin program hatası ('[0] * 3'): derleyicinin eksiği değil, "derlenemez" denmez
        sunucu.belgeler["file:///tmp/e.bal"] = "yazdır(1)\nyazdır([0] * 3)\n"
        e = istek("file:///tmp/e.bal")
        self.assertEqual((e["durum"], e["satir"], e["neden"]), ("hatali", 2, "'dizi' ile 'sayı' çarpılamaz."))
        self.assertEqual(istek("file:///tmp/yok.bal"), {"durum": "bilinmiyor"})
        self.assertIs(istek("file:///tmp/b.bal"), b)  # önbellek
        sunucu.belgeler["file:///tmp/b.bal"] = "yazdır(1)\n"
        self.assertEqual(istek("file:///tmp/b.bal"), {"durum": "derlenebilir"})

    def test_lsp_derlenebilirlik_yuklenen_dosyadaki_neden(self):
        """Derlenemezliğin nedeni 'kullan' ile yüklenen dosyadaysa sonuç o dosyayı da verir; dosya düzelince ana belge
        değişmese de sonuç değişir (önbellek yalnız başka dosya yüklemeyen programa)."""
        import io
        import tempfile
        from pathlib import Path
        from petek.lsp import PetekDilSunucusu

        with tempfile.TemporaryDirectory(prefix="petek_lsp_modul_") as td:
            kovan, ana = Path(td, "kovan.bal"), Path(td, "ana.bal")
            sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(), cikti_akisi=io.BytesIO())
            sunucu.belgeler[ana.as_uri()] = 'kullan "kovan"\nyaz(k(1))\n'

            def istek(icerik):
                kovan.write_text(icerik, encoding="utf-8")
                sonuc = sunucu.petek_derlenebilirlik({"textDocument": {"uri": ana.as_uri()}})
                return tuple(sonuc.get(a) for a in ("durum", "dosya", "satir"))

            self.assertEqual(istek('işlev k(a)\n    döndür {1: "a", "b": 2}\n'), ("derlenemez", str(kovan), 2))
            self.assertEqual(istek("işlev k(a)\n    döndür [0] * 3\n"), ("hatali", str(kovan), 2))
            self.assertEqual(istek("işlev k(a)\n    döndür = a\n"), ("hatali", str(kovan), 2))
            self.assertEqual(istek("işlev k(a) = a\n"), ("derlenebilir", None, None))
            sunucu.belgeler[ana.as_uri()] = 'kullan "kovan"\nyaz([0] * 3)\n'
            self.assertEqual(istek("işlev k(a) = a\n"), ("hatali", None, 2))

    def test_lsp_anlamsal_renklendirme_tanima_git_ve_imza_yardimi(self):
        """LSP semantik belirteçler, tanıma git (definition), imza yardımı ve üye hover doğrulaması."""
        from petek.lsp import PetekDilSunucusu, SEMANTIK_TURLER, SEMANTIK_NITELEYICILER

        sunucu = PetekDilSunucusu()
        uri = "file:///gelismis.bal"
        kod = (
            'sabit ORAN = 2\n'
            'kalıp Kovan:\n'
            '    ad = "Yayla"\n'
            '    işlev rapor(ek_not):\n'
            '        döndür bu.ad + ek_not\n'
            'işlev hesapla(taban, carpan = ORAN):\n'
            '    döndür taban * carpan\n'
            'k = Kovan()\n'
            'yazdır(k.rapor("!"), hesapla(5, 3), k.ad, PI)\n'
        )
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)

        # 1. Semantic Tokens
        sem = sunucu.textDocument_semanticTokens_full({"textDocument": {"uri": uri}})
        veri = sem["data"]
        self.assertGreater(len(veri), 0)
        self.assertEqual(len(veri) % 5, 0)

        # Göreli diziyi (satir, sutun, uz, tur, mod) listesine çöz
        cozulen = []
        s, c = 0, 0
        for i in range(0, len(veri), 5):
            ds, dc, uz, tur, mod = veri[i:i + 5]
            s += ds
            c = c + dc if ds == 0 else dc
            satir_m = kod.splitlines()[s]
            cozulen.append((s, satir_m[c:c + uz], SEMANTIK_TURLER[tur], mod))

        # Sabit ORAN readonly olmalı, Kovan class, rapor method, ek_not parameter, ad property, yazdır defaultLibrary
        self.assertTrue(any(ad == "ORAN" and tur == "variable" and (mod & 2) for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "Kovan" and tur == "class" for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "rapor" and tur == "method" for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "ek_not" and tur == "parameter" for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "ad" and tur == "property" for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "yazdır" and tur == "function" and (mod & 4) for _, ad, tur, mod in cozulen), cozulen)
        self.assertTrue(any(ad == "PI" and tur == "variable" and (mod & 6) == 6 for _, ad, tur, mod in cozulen), cozulen)

        # 2. Go to Definition (k.rapor -> satır 3, k.ad -> satır 2, hesapla -> satır 5)
        son_satir = kod.splitlines()[8]
        def_rapor = sunucu.textDocument_definition({
            "textDocument": {"uri": uri},
            "position": {"line": 8, "character": son_satir.index("rapor") + 1},
        })
        self.assertIsNotNone(def_rapor)
        self.assertEqual(def_rapor["range"]["start"]["line"], 3)

        def_ad = sunucu.textDocument_definition({
            "textDocument": {"uri": uri},
            "position": {"line": 8, "character": son_satir.index("k.ad") + 2},
        })
        self.assertIsNotNone(def_ad)
        self.assertEqual(def_ad["range"]["start"]["line"], 2)

        def_hesapla = sunucu.textDocument_definition({
            "textDocument": {"uri": uri},
            "position": {"line": 8, "character": son_satir.index("hesapla") + 2},
        })
        self.assertIsNotNone(def_hesapla)
        self.assertEqual(def_hesapla["range"]["start"]["line"], 5)

        # 3. Üye Hover (k.ad ve k.rapor)
        hov_rapor = sunucu.textDocument_hover({
            "textDocument": {"uri": uri},
            "position": {"line": 8, "character": son_satir.index("rapor") + 1},
        })
        self.assertIsNotNone(hov_rapor)
        self.assertIn("Kovan.rapor", hov_rapor["contents"]["value"])

        # 4. Signature Help (hesapla(5, |) -> activeParameter == 1)
        sig = sunucu.textDocument_signatureHelp({
            "textDocument": {"uri": uri},
            "position": {"line": 8, "character": son_satir.index("3)")},
        })
        self.assertIsNotNone(sig)
        self.assertEqual(sig["activeParameter"], 1)
        self.assertIn("hesapla", sig["signatures"][0]["label"])

    def test_tema_ikon_ve_semantik_kapsamlar(self):
        """Özel Bal Peteği temaları, SVG simge, semanticTokenScopes, gramer eklentileri ve JS-Python semantik uyumu."""
        from petek.lsp import SEMANTIK_TURLER, SEMANTIK_NITELEYICILER

        with open(self.package_json_path, "r", encoding="utf-8") as f:
            pkg = json.load(f)
        contributes = pkg["contributes"]

        # Dil simgesi ve SVG dosyası
        dil_ikon = contributes["languages"][0].get("icon", {})
        self.assertEqual(dil_ikon.get("light"), "./images/petek-ikon.svg")
        self.assertEqual(dil_ikon.get("dark"), "./images/petek-ikon.svg")
        svg_yolu = self.editor_dir / "images" / "petek-ikon.svg"
        self.assertTrue(svg_yolu.is_file())
        self.assertIn("<svg", svg_yolu.read_text(encoding="utf-8"))

        # Eklenti simgesi: PNG (eklenti paketleyicisi SVG kabul etmez), kare, en az 128 piksel
        self.assertEqual(pkg.get("icon"), "images/eklenti-ikon.png")
        png = (self.editor_dir / pkg["icon"]).read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        genislik, yukseklik = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
        self.assertEqual(genislik, yukseklik)
        self.assertGreaterEqual(genislik, 128)

        # Özel Koyu & Açık temalar
        temalar = contributes.get("themes", [])
        tema_yollari = {t.get("path") for t in temalar}
        self.assertIn("./themes/petek-koyu-tema.json", tema_yollari)
        self.assertIn("./themes/petek-acik-tema.json", tema_yollari)
        for t in temalar:
            t_dosya = (self.editor_dir / t["path"]).resolve()
            self.assertTrue(t_dosya.is_file(), t["path"])
            with open(t_dosya, "r", encoding="utf-8") as f:
                t_veri = json.load(f)
            self.assertTrue(t_veri.get("semanticHighlighting"))
            self.assertIn("colors", t_veri)
            self.assertIn("semanticTokenColors", t_veri)
            self.assertIn("tokenColors", t_veri)
            self.assertGreater(len(t_veri["tokenColors"]), 15)

        # semanticTokenScopes & petek.satirIciIpuclari ayarı
        sem_kapsamlar = contributes.get("semanticTokenScopes", [])
        self.assertTrue(any(s.get("language") == "petek" for s in sem_kapsamlar))
        petek_scopes = next(s["scopes"] for s in sem_kapsamlar if s.get("language") == "petek")
        for beklenen in ("type", "parameter", "variable.readonly", "function.defaultLibrary"):
            self.assertIn(beklenen, petek_scopes)

        props = contributes["configuration"]["properties"]
        self.assertIn("petek.satirIciIpuclari", props)
        self.assertEqual(props["petek.satirIciIpuclari"].get("default"), True)

        # language-configuration colorizedBracketPairs
        with open(self.lang_config_path, "r", encoding="utf-8") as f:
            lcfg = json.load(f)
        self.assertIn(["{", "}"], lcfg.get("colorizedBracketPairs", []))

        # Gramerde yeni kurallar (belge yorumu, sözlük anahtarı, adlandırılmış argüman, 0.7.0 eklen)
        with open(self.grammar_path, "r", encoding="utf-8") as f:
            g_metin = f.read()
        gramer = json.loads(g_metin)
        repo = gramer.get("repository", {})
        for kural in ("dict-key", "named-argument", "deprecated-070"):
            self.assertIn(kural, repo)
        for kapsam in (
            "comment.line.documentation.petek",
            "comment.block.documentation.petek",
            "support.type.property-name.petek",
            "invalid.deprecated.petek",
        ):
            self.assertIn(kapsam, g_metin)

        # lsp.py ve extension.js semantik token tablo eşitliği
        ext_metin = (self.editor_dir / "extension.js").read_text(encoding="utf-8")
        import re as _re
        m_tur = _re.search(r"const\s+SEMANTIK_TURLER\s*=\s*\[(.*?)\];", ext_metin, _re.S)
        m_nit = _re.search(r"const\s+SEMANTIK_NITELEYICILER\s*=\s*\[(.*?)\];", ext_metin, _re.S)
        self.assertIsNotNone(m_tur)
        self.assertIsNotNone(m_nit)
        js_turler = _re.findall(r"'([^']+)'", m_tur.group(1))
        js_nitler = _re.findall(r"'([^']+)'", m_nit.group(1))
        self.assertEqual(js_turler, SEMANTIK_TURLER)
        self.assertEqual(js_nitler, SEMANTIK_NITELEYICILER)

    def test_lsp_vurgulama_basvuru_yeniden_adlandirma_ve_kapsam(self):
        """DocumentHighlight, References, kapsam-duyarlı Rename, kalıp üyesi Rename ve hover kapsam ayrımı."""
        from petek.lsp import PetekDilSunucusu

        sunucu = PetekDilSunucusu()
        uri = "file:///kapsam_test.bal"
        kod = (
            "işlev topla(a, b):\n"
            "    döndür a + b\n"
            "değişken a = 10\n"
            "yazdır(a)\n"
            "kalıp Kovan:\n"
            '    ad = "Yayla"\n'
            "    işlev goster():\n"
            "        döndür bu.ad\n"
            "k = Kovan()\n"
            "yazdır(k.ad)\n"
        )
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)

        # 1. Yerel parametre 'a' (satır 1): yalnız satır 0 ve 1'i vurgular/yeniden adlandırır
        hl_param = sunucu.textDocument_documentHighlight({
            "textDocument": {"uri": uri},
            "position": {"line": 1, "character": 11},
        })
        self.assertEqual([h["range"]["start"]["line"] for h in hl_param], [0, 1])
        self.assertEqual([h["kind"] for h in hl_param], [3, 2])  # Write, Read

        ren_param = sunucu.textDocument_rename({
            "textDocument": {"uri": uri},
            "position": {"line": 1, "character": 11},
            "newName": "sol",
        })
        self.assertIsNotNone(ren_param)
        self.assertEqual([e["range"]["start"]["line"] for e in ren_param["changes"][uri]], [0, 1])

        # 2. Modül değişkeni 'a' (satır 3): yalnız satır 2 ve 3'ü vurgular (topla parametresine dokunmaz)
        refs_mod = sunucu.textDocument_references({
            "textDocument": {"uri": uri},
            "position": {"line": 3, "character": 7},
            "context": {"includeDeclaration": True},
        })
        self.assertEqual([r["range"]["start"]["line"] for r in refs_mod], [2, 3])

        refs_sadece_okuma = sunucu.textDocument_references({
            "textDocument": {"uri": uri},
            "position": {"line": 3, "character": 7},
            "context": {"includeDeclaration": False},
        })
        self.assertEqual([r["range"]["start"]["line"] for r in refs_sadece_okuma], [3])

        # Hover kapsam ayrımı: satır 1 -> parametre, satır 3 -> modül değişkeni (tür tahminiyle)
        hov_p = sunucu.textDocument_hover({
            "textDocument": {"uri": uri},
            "position": {"line": 1, "character": 11},
        })
        self.assertIn("(parametre)", hov_p["contents"]["value"])
        hov_m = sunucu.textDocument_hover({
            "textDocument": {"uri": uri},
            "position": {"line": 3, "character": 7},
        })
        self.assertIn("değişken a: tam", hov_m["contents"]["value"])

        # 3. Kalıp alanı 'ad' yeniden adlandırma: alan tanımı (5), bu.ad (7), k.ad (9)
        prep_ad = sunucu.textDocument_prepareRename({
            "textDocument": {"uri": uri},
            "position": {"line": 9, "character": 9},
        })
        self.assertIsNotNone(prep_ad)
        self.assertEqual(prep_ad["placeholder"], "ad")

        ren_ad = sunucu.textDocument_rename({
            "textDocument": {"uri": uri},
            "position": {"line": 9, "character": 9},
            "newName": "isim",
        })
        self.assertIsNotNone(ren_ad)
        self.assertEqual([e["range"]["start"]["line"] for e in ren_ad["changes"][uri]], [5, 7, 9])

        # 4. Yerleşik 'yazdır' ve anahtar kelime yeniden adlandırılamaz
        self.assertIsNone(sunucu.textDocument_prepareRename({
            "textDocument": {"uri": uri},
            "position": {"line": 3, "character": 2},
        }))
        self.assertIsNone(sunucu.textDocument_rename({
            "textDocument": {"uri": uri},
            "position": {"line": 2, "character": 1},
            "newName": "yenisi",
        }))

    def test_lsp_yakala_degiskeni_bloga_yerel(self):
        """'yakala h' hata değişkeni bloğa yereldir: dıştaki 'h'nin kullanımları yakala gövdesine girmez; hata
        değişkeninin bildirimi ('yakala h' satırı) ve bloktaki kullanımları ayrı bir değişkendir; iç içe aynı adlı
        yakala kendi değişkenidir. Anlamsal vurgulama bildirimi 'yakala' satırında işaretler."""
        from petek.lsp import PetekDilSunucusu

        sunucu = PetekDilSunucusu()
        uri = "file:///yakala_kapsam.bal"
        kod = (
            'h = "dış"\n'           # 0
            "dene\n"                # 1
            '    x = sayı("a")\n'   # 2
            "yakala h\n"            # 3
            "    yazdır(h)\n"       # 4
            '    h = h + "!"\n'     # 5
            "    dene\n"            # 6
            "        x = 1\n"       # 7
            "    yakala h\n"        # 8
            "        yazdır(h)\n"   # 9
            "yazdır(h)\n"           # 10
        )
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)

        def vurgu(satir, sutun):
            return [(v["range"]["start"]["line"], v["range"]["start"]["character"], v["kind"])
                    for v in sunucu.textDocument_documentHighlight({
                        "textDocument": {"uri": uri}, "position": {"line": satir, "character": sutun}})]

        dis = [(0, 0, 3), (10, 7, 2)]
        self.assertEqual(vurgu(0, 0), dis)
        self.assertEqual(vurgu(10, 7), dis)
        blok = [(3, 7, 3), (4, 11, 2), (5, 4, 3), (5, 8, 2)]
        self.assertEqual(vurgu(3, 7), blok)
        self.assertEqual(vurgu(5, 8), blok)
        self.assertEqual(vurgu(9, 15), [(8, 11, 3), (9, 15, 2)])

        degisim = sunucu.textDocument_rename({
            "textDocument": {"uri": uri}, "position": {"line": 4, "character": 11}, "newName": "ileti"})
        self.assertEqual(sorted((e["range"]["start"]["line"], e["range"]["start"]["character"])
                                for e in degisim["changes"][uri]), [(3, 7), (4, 11), (5, 4), (5, 8)])

        # Anlamsal vurgulama: 'yakala h' (satır 3, sütun 7) bildirim olarak işaretlenir
        veri = sunucu.textDocument_semanticTokens_full({"textDocument": {"uri": uri}})["data"]
        satir = sutun = 0
        bildirimler = []
        for i in range(0, len(veri), 5):
            satir += veri[i]
            sutun = veri[i + 1] if veri[i] else sutun + veri[i + 1]
            if veri[i + 4] & 1:
                bildirimler.append((satir, sutun))
        self.assertIn((3, 7), bildirimler)
        self.assertIn((8, 11), bildirimler)

    def test_lsp_hizli_duzeltme_satir_ici_ipucu_bicimlendirme_ve_yorum_hover(self):
        """CodeAction (quick fix), InlayHint, DocumentFormatting, belge yorumu Hover ve type semantik belirteci."""
        from petek.lsp import PetekDilSunucusu, SEMANTIK_TURLER

        sunucu = PetekDilSunucusu()

        # 1. Hızlı Düzeltmeler (Code Actions)
        uri_qf = "file:///qf.bal"
        kod_qf = (
            "eklen(d, 1)\n"
            "x = s.a\n"
            "print(1)\n"
            "yazdirr(1)\n"
        )
        sunucu.belgeler[uri_qf] = kod_qf
        tanilar = [
            {
                "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 5}},
                "message": "'eklen' işlevi 0.7.0 sürümünde kaldırıldı. Yerinde eklemek için 'ekle', yeni dizi için 'ekli' kullan.",
            },
            {
                "range": {"start": {"line": 1, "character": 4}, "end": {"line": 1, "character": 7}},
                "message": 'Sözlükte nokta erişimi desteklenmiyor; s["a"] yaz.',
            },
            {
                "range": {"start": {"line": 2, "character": 0}, "end": {"line": 2, "character": 5}},
                "message": "İngilizce 'print' yerine Türkçe 'yaz' kullanmalısın.",
            },
            {
                "range": {"start": {"line": 3, "character": 0}, "end": {"line": 3, "character": 7}},
                "message": "'yazdirr' adında bir değişken ya da işlev tanımlanmamış. Bunu mu demek istedin: 'yazdır'?",
            },
        ]
        eylemler = sunucu.textDocument_codeAction({
            "textDocument": {"uri": uri_qf},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 4, "character": 0}},
            "context": {"diagnostics": tanilar},
        })
        yeni_metinler = [
            e["edit"]["changes"][uri_qf][0]["newText"]
            for e in eylemler
        ]
        self.assertIn("ekle", yeni_metinler)
        self.assertIn("ekli", yeni_metinler)
        self.assertIn('s["a"]', yeni_metinler)
        self.assertIn("yaz", yeni_metinler)
        self.assertIn("yazdır", yeni_metinler)
        self.assertEqual(len(eylemler), 5)

        # 2. Satır İçi İpuçları (Inlay Hints), Belge Yorumlu Hover ve 'type' Semantik Belirteci
        uri_ih = "file:///ipucu.bal"
        kod_ih = (
            "## İki sayıyı çarpar ve döndürür.\n"
            "işlev carp(taban: tam32, kat: tam32) tam32 döndürür:\n"
            "    döndür taban * kat\n"
            "değişken sonuc = 42\n"
            "değişken kat = 3\n"
            "yazdır(carp(5, kat), carp(5, 7))\n"
        )
        sunucu.belgeler[uri_ih] = kod_ih
        sunucu.ast_onbellegi[uri_ih] = sunucu._belge_ast_al(uri_ih)

        ipuclari = sunucu.textDocument_inlayHint({
            "textDocument": {"uri": uri_ih},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 10, "character": 0}},
        })
        etiketler = [h["label"] for h in ipuclari]
        self.assertIn(": tam", etiketler)
        self.assertIn("taban:", etiketler)
        self.assertIn("kat:", etiketler)
        # carp(5, kat) çağrısında ikinci argüman zaten 'kat' olduğundan yalnız bir 'kat:' (carp(5, 7) için) olmalı
        self.assertEqual(etiketler.count("kat:"), 1)

        # Belge yorumlu Hover
        hov_fn = sunucu.textDocument_hover({
            "textDocument": {"uri": uri_ih},
            "position": {"line": 5, "character": 8},
        })
        self.assertIsNotNone(hov_fn)
        self.assertIn("İki sayıyı çarpar ve döndürür.", hov_fn["contents"]["value"])

        # Semantic Tokens: 'tam32' -> 'type'
        sem = sunucu.textDocument_semanticTokens_full({"textDocument": {"uri": uri_ih}})
        veri = sem["data"]
        cozulen = []
        s, c = 0, 0
        for i in range(0, len(veri), 5):
            ds, dc, uz, tur, mod = veri[i:i + 5]
            s += ds
            c = c + dc if ds == 0 else dc
            cozulen.append((kod_ih.splitlines()[s][c:c + uz], SEMANTIK_TURLER[tur]))
        self.assertTrue(any(ad == "tam32" and tur == "type" for ad, tur in cozulen), cozulen)

        # 3. Belge Biçimlendirme (Formatting)
        uri_fmt = "file:///bicim.bal"
        kirli = (
            'değişken x=1  \n'
            '\tyazdır( "a=b,c",x,2\'şer ) # a=1\n'
            '/* blok x=1 */\n'
        )
        sunucu.belgeler[uri_fmt] = kirli
        duz = sunucu.textDocument_formatting({
            "textDocument": {"uri": uri_fmt},
            "options": {"tabSize": 4, "insertSpaces": True},
        })
        self.assertEqual(len(duz), 1)
        temiz = duz[0]["newText"]
        self.assertEqual(
            temiz,
            'değişken x = 1\n'
            '    yazdır("a=b,c", x, 2\'şer)  # a=1\n'
            '/* blok x=1 */\n'
        )


    def test_lsp_coklu_atama_ve_secim_desenleri(self):
        """Çoklu atama hedefleri sembol/tanım olur; seçim deseni ve seçim ifadesi içindeki adlar başvuru,
        yeniden adlandırma ve anlamsal renklendirmede bulunur (LSP ağacı _lsp_icin_ac ile açılır)."""
        from petek.lsp import PetekDilSunucusu, SEMANTIK_TURLER

        sunucu = PetekDilSunucusu()
        uri = "file:///yeni_sozdizimi.bal"
        kod = (
            'değişken ilk, ikinci = 1, 2\n'
            'ilk, ikinci = ikinci, ilk\n'
            'parça, kalan = [3, 4]\n'
            'esik = 10\n'
            'not_harfi = ilk değerine göre:\n'
            '    1 .. esik ise "az"\n'
            '    ikinci, 99 ise "iki"\n'
            '    değilse "çok"\n'
            'kalan değerine göre:\n'
            '    1 .. esik ise yazdır(parça)\n'
            'yazdır(not_harfi, parça, kalan)\n'
        )
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)
        satirlar = kod.splitlines()

        def konum(satir, kelime):
            return {"textDocument": {"uri": uri}, "position": {"line": satir, "character": satirlar[satir].index(kelime) + 1}}

        semboller = [s["name"] for s in sunucu.textDocument_documentSymbol({"textDocument": {"uri": uri}})]
        self.assertEqual(semboller, ["ilk", "ikinci", "parça", "kalan", "esik", "not_harfi"])
        self.assertEqual(sunucu.textDocument_definition(konum(10, "kalan"))["range"]["start"], {"line": 2, "character": 7})
        self.assertEqual(sunucu.textDocument_definition(konum(5, "esik"))["range"]["start"], {"line": 3, "character": 0})

        basvurular = sunucu.textDocument_references({**konum(0, "ikinci"), "context": {"includeDeclaration": True}})
        self.assertEqual(
            [(b["range"]["start"]["line"], b["range"]["start"]["character"]) for b in basvurular],
            [(0, 14), (1, 5), (1, 14), (6, 4)],
        )
        degisim = sunucu.textDocument_rename({**konum(3, "esik"), "newName": "sınır"})
        konumlar = sorted((e["range"]["start"]["line"], e["range"]["start"]["character"]) for e in list(degisim["changes"].values())[0])
        self.assertEqual(konumlar, [(3, 0), (5, 9), (9, 9)])

        veri = sunucu.textDocument_semanticTokens_full({"textDocument": {"uri": uri}})["data"]
        cozulen, s, c = [], 0, 0
        for i in range(0, len(veri), 5):
            ds, dc, uz, tur, _mod = veri[i:i + 5]
            s += ds
            c = c + dc if ds == 0 else dc
            cozulen.append((s, satirlar[s][c:c + uz], SEMANTIK_TURLER[tur]))
        for beklenen in [(5, "esik", "variable"), (6, "ikinci", "variable"), (9, "parça", "variable"), (2, "kalan", "variable")]:
            self.assertIn(beklenen, cozulen)

    def test_engelli_cagri_lsp_ve_textmate(self):
        """Çağrı engelleme eki ')ma'/'me' için LSP gölgeleme koruması, vurgulama/başvuru/inlayHint/biçimlendirme ve TextMate kuralı."""
        import re
        from petek.lsp import PetekDilSunucusu, SEMANTIK_TURLER

        # 1. TextMate dilbilgisi doğrulaması
        dilbilgisi_yolu = self.editor_dir / "syntaxes" / "petek.tmLanguage.json"
        with open(dilbilgisi_yolu, encoding="utf-8") as f:
            gramer = json.load(f)
        inc_list = [p.get("include") for p in gramer["patterns"]]
        self.assertIn("#call-guard", inc_list)
        self.assertLess(inc_list.index("#call-guard"), inc_list.index("#function-call"))
        kural = gramer["repository"]["call-guard"]
        self.assertNotIn(r"\b", kural["match"])
        self.assertEqual(kural["captures"]["1"]["name"], "keyword.control.conditional.petek")
        rgx = re.compile(kural["match"])
        self.assertIsNotNone(rgx.search("vur()ma(yas < 18)"))
        self.assertIsNotNone(rgx.search("kaydet(a)me(a == boş)"))
        self.assertIsNone(rgx.search("ma(yas < 18)"))
        self.assertIsNone(rgx.search("vur() ma(yas < 18)"))
        self.assertIsNone(rgx.search("vur()MA(yas < 18)"))

        # 2. LSP gölgeleme koruması (değişken ma & işlev ma varken) + tüm LSP özellikleri
        sunucu = PetekDilSunucusu()
        uri = "file:///engelli.bal"
        kod = (
            "değişken ma = 10\n"
            "işlev me(a, b):\n"
            "    döndür a + b\n"
            "kalıp Oyuncu:\n"
            "    mermi = 5\n"
            "    işlev vur(hedef, guc):\n"
            "        döndür bu.mermi\n"
            "değişken oyuncu = Oyuncu()\n"
            "değişken sonuc = Oyuncu()ma(ma == 0)\n"
            "oyuncu.vur(1, 2)ma(oyuncu.mermi == 0)\n"
            "me(1, 2)me(ma < 5)\n"
        )
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)

        # Hover: satır 9 'oyuncu.vur(1, 2)ma(...)' içindeki 'ma' (sütun 16) özel balon vermeli, değişken ma değil!
        hov_ek = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 9, "character": 16}})
        self.assertIsNotNone(hov_ek)
        self.assertIn("Çağrı Engelleme Eki", hov_ek["contents"]["value"])
        self.assertNotIn("değişken ma", hov_ek["contents"]["value"])

        # Hover: satır 8 'sonuc' üzerinde ': belki Oyuncu' türü gösterilmeli
        hov_sonuc = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 8, "character": 10}})
        self.assertIsNotNone(hov_sonuc)
        self.assertIn("belki Oyuncu", hov_sonuc["contents"]["value"])

        # Definition: ')ma(' üzerinde None dönmeli (değişken ma'ya zıplamamalı)
        self.assertIsNone(sunucu.textDocument_definition({"textDocument": {"uri": uri}, "position": {"line": 9, "character": 16}}))
        # Ama koşul içindeki gerçek 'ma' (satır 8, 'ma == 0' -> sütun 28) tanıma gitmeli!
        def_ma = sunucu.textDocument_definition({"textDocument": {"uri": uri}, "position": {"line": 8, "character": 28}})
        self.assertIsNotNone(def_ma)
        self.assertEqual(def_ma["range"]["start"]["line"], 0)

        # SignatureHelp: 'me(1, 2)me(' içi None dönmeli (işlev me'nin imzası gelmemeli); 'me(' içi işlev me'yi göstermeli!
        sig_ek = sunucu.textDocument_signatureHelp({"textDocument": {"uri": uri}, "position": {"line": 10, "character": 11}})
        self.assertIsNone(sig_ek)
        sig_fn = sunucu.textDocument_signatureHelp({"textDocument": {"uri": uri}, "position": {"line": 10, "character": 3}})
        self.assertIsNotNone(sig_fn)
        self.assertIn("işlev me(", sig_fn["signatures"][0]["label"])

        # DocumentHighlight / References / PrepareRename: ')ma(' üzerinde boş/None
        self.assertEqual(sunucu.textDocument_documentHighlight({"textDocument": {"uri": uri}, "position": {"line": 9, "character": 16}}), [])
        self.assertIsNone(sunucu.textDocument_prepareRename({"textDocument": {"uri": uri}, "position": {"line": 9, "character": 16}}))

        # uye_tara: 'mermi' ve 'vur' engelli çağrı içinde bulunmalı!
        hl_mermi = sunucu.textDocument_documentHighlight({"textDocument": {"uri": uri}, "position": {"line": 4, "character": 5}})
        mermi_satirlari = {h["range"]["start"]["line"] for h in hl_mermi}
        self.assertIn(9, mermi_satirlari)
        hl_vur = sunucu.textDocument_documentHighlight({"textDocument": {"uri": uri}, "position": {"line": 5, "character": 10}})
        vur_satirlari = {h["range"]["start"]["line"] for h in hl_vur}
        self.assertIn(9, vur_satirlari)

        # ad_tara: 'ma' değişkeni engelli çağrı koşulunda bulunmalı ama ')ma(' ekini içermemeli!
        hl_ma = sunucu.textDocument_documentHighlight({"textDocument": {"uri": uri}, "position": {"line": 0, "character": 10}})
        ma_konumlar = {(h["range"]["start"]["line"], h["range"]["start"]["character"]) for h in hl_ma}
        self.assertIn((8, 28), ma_konumlar)
        self.assertIn((10, 11), ma_konumlar)
        self.assertNotIn((9, 16), ma_konumlar)

        # SemanticTokens: engelli çağrı içindeki 'oyuncu', 'vur', 'mermi', 'me', 'ma' belirteç almalı
        sem = sunucu.textDocument_semanticTokens_full({"textDocument": {"uri": uri}})
        veri = sem["data"]
        satirlar = kod.splitlines()
        satir_9_adlar = []
        s_i, c_i = 0, 0
        for idx in range(0, len(veri), 5):
            ds, dc, uz, tur, mod = veri[idx:idx + 5]
            s_i += ds
            c_i = c_i + dc if ds == 0 else dc
            if s_i == 9:
                satir_9_adlar.append((satirlar[s_i][c_i:c_i + uz], SEMANTIK_TURLER[tur]))
        self.assertTrue(any(ad == "vur" and tur == "method" for ad, tur in satir_9_adlar), satir_9_adlar)
        self.assertTrue(any(ad == "mermi" and tur == "property" for ad, tur in satir_9_adlar), satir_9_adlar)

        # InlayHint: ': belki Oyuncu' ve 'hedef:'/'guc:' parametre ipuçları engelli çağrıda görünmeli
        hints = sunucu.textDocument_inlayHint({
            "textDocument": {"uri": uri},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 15, "character": 0}},
        })
        hint_etiketler = [h["label"] for h in hints]
        self.assertIn(": belki Oyuncu", hint_etiketler)
        self.assertIn("hedef:", hint_etiketler)
        self.assertIn("guc:", hint_etiketler)

        # Formatting: bitişik )ma( / )me( korunmalı
        uri_f = "file:///eng_fmt.bal"
        sunucu.belgeler[uri_f] = "vur( a )ma( yas==18 )\nkaydet(isim,yas)me(isim==boş)\n"
        duz = sunucu.textDocument_formatting({"textDocument": {"uri": uri_f}, "options": {"tabSize": 4, "insertSpaces": True}})
        self.assertEqual(duz[0]["newText"], "vur(a)ma(yas == 18)\nkaydet(isim, yas)me(isim == boş)\n")
        # Üç karakterli atama işleçleri ortasından bölünmemeli
        sunucu.belgeler[uri_f] = "x**=2\ny//=3\nz*=x**2\n"
        duz = sunucu.textDocument_formatting({"textDocument": {"uri": uri_f}, "options": {"tabSize": 4, "insertSpaces": True}})
        self.assertEqual(duz[0]["newText"], "x **= 2\ny //= 3\nz *= x**2\n")

    def test_ortaklik_cagrisi_lsp_hover_ve_tanilama(self):
        from petek.lsp import PetekDilSunucusu
        sunucu = PetekDilSunucusu()
        uri = "file:///ortaklik.bal"
        kod = (
            'kalıp Kutu:\n'
            '    renk = ""\n'
            'işlev kare(x):\n'
            '    döndür x * x\n'
            'işlev arkadaş(a, b):\n'
            '    döndür a + b\n'
            'k1 = Kutu("mavi")\n'
            'k2 = Kutu("mavi")\n'
            'a = k1.renk_daş(k2)\n'
            'b = kare_deş(2, -2)\n'
            'c = uzunluk_daş("ab", "cd")\n'
            'd = arkadaş(1, 2)\n'
            'yazdır(a, b, c, d)\n'
        )
        sunucu.belgeler[uri] = kod
        yayinlanan = []
        eski = sunucu.bildirim_gonder
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
        try:
            sunucu.tani_yayinla(uri)
        finally:
            sunucu.bildirim_gonder = eski
        tanilar = [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]
        self.assertEqual([t["message"] for t in tanilar], [])

        h_alan = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 8, "character": 8}})
        self.assertIsNotNone(h_alan)
        self.assertIn("Kalıp Alanı Ortaklık Çağrısı", h_alan["contents"]["value"])
        self.assertIn("Kutu.renk", h_alan["contents"]["value"])

        h_fn = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 9, "character": 5}})
        self.assertIsNotNone(h_fn)
        self.assertIn("Ölçüt Ortaklık Çağrısı", h_fn["contents"]["value"])
        self.assertIn("kare", h_fn["contents"]["value"])

        h_yer = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 10, "character": 6}})
        self.assertIsNotNone(h_yer)
        self.assertIn("Ölçüt Ortaklık Çağrısı", h_yer["contents"]["value"])
        self.assertIn("uzunluk", h_yer["contents"]["value"])

        # Doğrudan tanımlı işlev önceliği korunur
        h_ark = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 11, "character": 6}})
        self.assertIsNotNone(h_ark)
        self.assertIn("işlev arkadaş(a, b)", h_ark["contents"]["value"])
        self.assertNotIn("Ortaklık Çağrısı", h_ark["contents"]["value"])

    def test_olmazsa_egitim_lsp_hover_ve_tanilama(self):
        from petek.lsp import PetekDilSunucusu
        sunucu = PetekDilSunucusu()
        uri = "file:///olmazsa_eg.bal"
        kod = (
            'h = "dis"\n'
            'a = sayı("42") olmazsa 0\n'
            'b = (10 // 0) olmazsa h => "hata: {h}"\n'
            'işlev f(s):\n'
            '    x = sayı(s) olmazsa döndür\n'
            '    döndür x\n'
            'yazdır(h, a, b, f("3"))\n'
        )
        sunucu.belgeler[uri] = kod
        yayinlanan = []
        eski = sunucu.bildirim_gonder
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
        try:
            sunucu.tani_yayinla(uri)
        finally:
            sunucu.bildirim_gonder = eski
        tanilar = [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]
        self.assertEqual([t["message"] for t in tanilar], [])

        hov = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 1, "character": 17}})
        self.assertIsNotNone(hov)
        self.assertIn("Tek Satır Hata Ele Alma", hov["contents"]["value"])

        # Dıştaki 'h' vurgusu 'olmazsa h => ...' içindeki gölge 'h'yi kapsamamalı
        hl = sunucu.textDocument_documentHighlight({"textDocument": {"uri": uri}, "position": {"line": 0, "character": 0}})
        satirlar = {x["range"]["start"]["line"] for x in hl}
        self.assertIn(0, satirlar)
        self.assertIn(6, satirlar)
        self.assertNotIn(2, satirlar)

        # 'olmazsa' anahtar kelime tablosunda yok (bağlamda tanınan ad); yine de tamamlamada önerilir
        tamamlama = sunucu.textDocument_completion({"textDocument": {"uri": uri}, "position": {"line": 1, "character": 0}})
        self.assertIn("olmazsa", {oge["label"] for oge in tamamlama["items"]})

    def test_baglamsal_sozcukler_onerilir_ve_aciklanir(self):
        """Yalnız yerinde özel anlam taşıyan sözcükler ('olmalı', 'süresince', 'örnekler', 'döndürür') tamamlamada
        önerilir ve üzerine gelince açıklanır; kullanıcının aynı adlı değişkeni kendi bilgisini gösterir (2026-12-24)."""
        from petek.lsp import BAGLAMSAL_KELIMELER, PetekDilSunucusu
        sunucu = PetekDilSunucusu()
        uri = "file:///baglamsal.bal"
        for sozcuk in BAGLAMSAL_KELIMELER:
            with self.subTest(sozcuk):
                sunucu.belgeler[uri] = sozcuk[:3]
                ogeler = sunucu.textDocument_completion({"textDocument": {"uri": uri}, "position": {"line": 0, "character": 3}})
                self.assertIn(sozcuk, {oge["label"] for oge in ogeler["items"]})
        sunucu.belgeler[uri] = ('işlev kare(x: tam) tam döndürür\n    x > 0 olmalı "artı olmalı"\n    döndür x * x\n'
                                "örnekler\n    kare(3) == 9\n")
        for satir, sutun, baslik in ((0, 26, "Dönüş Türü"), (1, 12, "Sözleşme"), (3, 2, "Örnekler Bloğu")):
            with self.subTest(baslik):
                bilgi = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": satir, "character": sutun}})
                self.assertIn(baslik, bilgi["contents"]["value"])
        sunucu.belgeler[uri] = "örnekler = 3\nyaz(örnekler)\n"
        bilgi = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 1, "character": 6}})
        self.assertIn("değişken örnekler", bilgi["contents"]["value"])

    def test_lsp_kaynak_dizinini_bildirir(self):
        """initialize yanıtı sunucunun Python kaynak dizinini bildirir: VS Code istemcisi oradaki .py dosyaları
        değişince (Petek güncellendi) dil sunucusunu kendiliğinden yeniden başlatır."""
        from petek.lsp import PetekDilSunucusu
        sonuc = PetekDilSunucusu().initialize({})
        dizin = Path(sonuc["capabilities"]["experimental"]["petekKaynakDizini"])
        self.assertTrue((dizin / "lsp.py").is_file())
        self.assertEqual(dizin.resolve(), MEVCUT_DIZIN)
        self.assertIn("petekKaynakDizini", (self.editor_dir / "extension.js").read_text(encoding="utf-8"))

    def test_cagri_sonu_ekleri_textmate_ve_lsp(self):
        import re
        from petek.lsp import PetekDilSunucusu
        dilbilgisi_yolu = self.editor_dir / "syntaxes" / "petek.tmLanguage.json"
        with open(dilbilgisi_yolu, encoding="utf-8") as f:
            gramer = json.load(f)
        inc_list = [p.get("include") for p in gramer["patterns"]]
        self.assertIn("#call-suffix", inc_list)
        self.assertLess(inc_list.index("#call-suffix"), inc_list.index("#function-call"))
        pats = gramer["repository"]["call-suffix"]["patterns"]
        rgx_zincir = re.compile(pats[0]["match"])
        rgx_akis = re.compile(pats[1]["match"].replace(r"\p{L}\p{N}", r"\w"))
        self.assertIsNotNone(rgx_zincir.search("bul(id)unca(selamla)"))
        self.assertIsNotNone(rgx_zincir.search("bul(id)yince(f)"))
        self.assertIsNone(rgx_zincir.search("unca(selamla)"))
        for ek in ("ıp", "ip", "up", "üp", "yıp", "yip", "yup", "yüp"):
            self.assertIsNotNone(rgx_akis.search(f"liste.ekle(1){ek}.ekle(2)"), ek)
        self.assertIsNone(rgx_akis.search("ıp = 5"))
        self.assertIsNone(rgx_akis.search("f(1)ipek"))
        self.assertIsNone(rgx_akis.search("liste.ekle(1)arak"))  # eski ek artık yok

        sunucu = PetekDilSunucusu()
        uri = "file:///cagri_sonu.bal"
        kod = (
            'yip = 5\n'
            'işlev ince(x):\n'
            '    döndür x\n'
            'işlev bul(k):\n'
            '    döndür k\n'
            'l = [1].ekle(yip)yip\n'
            'r = bul(2)ince(ince)\n'
            'yazdır(l, r)\n'
        )
        sunucu.belgeler[uri] = kod
        yayinlanan = []
        eski = sunucu.bildirim_gonder
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))
        try:
            sunucu.tani_yayinla(uri)
        finally:
            sunucu.bildirim_gonder = eski
        tanilar = [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]
        self.assertEqual([t["message"] for t in tanilar], [])

        # Hover: )yip ve )ince( kendi açıklamalarını döndürür
        h_akis = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 5, "character": 18}})
        self.assertIsNotNone(h_akis)
        self.assertIn("Akış Sürdürme Eki", h_akis["contents"]["value"])
        h_ince = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 6, "character": 11}})
        self.assertIsNotNone(h_ince)
        self.assertIn("Zincirleme Eki", h_ince["contents"]["value"])

        # Definition / PrepareRename: ek konumunda None, gerçek 'yip' değişkeninde tanım
        self.assertIsNone(sunucu.textDocument_definition({"textDocument": {"uri": uri}, "position": {"line": 5, "character": 18}}))
        self.assertIsNone(sunucu.textDocument_prepareRename({"textDocument": {"uri": uri}, "position": {"line": 6, "character": 11}}))
        def_yip = sunucu.textDocument_definition({"textDocument": {"uri": uri}, "position": {"line": 5, "character": 14}})
        self.assertIsNotNone(def_yip)
        self.assertEqual(def_yip["range"]["start"]["line"], 0)
        # SignatureHelp: bul(2)ince( içinde işlev 'ince' imzası gelmemeli
        self.assertIsNone(sunucu.textDocument_signatureHelp({"textDocument": {"uri": uri}, "position": {"line": 6, "character": 15}}))

    def _duzeltme_uygula(self, sunucu, uri, kod, tani):
        """Tanının tercih edilen hızlı düzeltmesini metne uygular."""
        eylemler = sunucu.textDocument_codeAction({"textDocument": {"uri": uri}, "range": tani["range"],
                                                   "context": {"diagnostics": [tani]}})
        self.assertEqual(len(eylemler), 1, eylemler)
        (degisiklik,), = eylemler[0]["edit"]["changes"].values()
        satirlar = kod.split("\n")
        bas, son = degisiklik["range"]["start"], degisiklik["range"]["end"]
        s = satirlar[bas["line"]].encode("utf-16-le")
        satirlar[bas["line"]] = (s[:2 * bas["character"]] + degisiklik["newText"].encode("utf-16-le") + s[2 * son["character"]:]).decode("utf-16-le")
        return eylemler[0]["title"], "\n".join(satirlar)

    def test_lsp_unutulan_bu_ve_kovan_uyesi_duzeltmesi(self):
        """Metotta 'bu.' olmadan yazılan üyeye 'bu.' ekleyen, kovanda ya da kalıpta yanlış yazılan üye adını düzelten hızlı
        düzeltme (2026-12-24): düzeltilen program tanısız kalır."""
        import tempfile
        from petek import lsp as lsp_modulu

        sunucu, yayinlanan = lsp_modulu.PetekDilSunucusu(), []
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))

        def tanilar(kod):
            sunucu.belgeler[uri] = kod
            yayinlanan.clear()
            sunucu.tani_yayinla(uri)
            return [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]

        vakalar = [
            ("kalıp Kutu\n    en = 1\n    işlev alan()\n        döndür \"🐝\" + metin(en)\nyaz(Kutu().alan())\n",
             "'bu.en' olarak düzelt", '        döndür "🐝" + metin(bu.en)'),
            ("kalıp Kutu\n    işlev kare() = 5\n    işlev iki()\n        döndür kare() * 2\nyaz(Kutu().iki())\n",
             "'bu.kare' olarak düzelt", "        döndür bu.kare() * 2"),
            ('kullan "kovan" k olarak\nyaz(k.kesk(3))\n', "'kesik' olarak düzelt", "yaz(k.kesik(3))"),
            ('kullan "kovan" k olarak\nyaz(k.SINR)\n', "'SINIR' olarak düzelt", "yaz(k.SINIR)"),
        ]
        with tempfile.TemporaryDirectory(prefix="petek_lsp_uye_") as td:
            uri = Path(td, "ana.bal").as_uri()
            Path(td, "kovan.bal").write_text("SINIR = 4\nişlev kesik(x) = x\n", encoding="utf-8")
            for kod, baslik, satir in vakalar:
                with self.subTest(baslik=baslik):
                    tani, = tanilar(kod)
                    gelen, yeni = self._duzeltme_uygula(sunucu, uri, kod, tani)
                    self.assertEqual(gelen, baslik)
                    self.assertIn(satir, yeni.split("\n"))
                    self.assertEqual(tanilar(yeni), [])

    def test_lsp_nokta_duzeltmeleri(self):
        """Noktayla yazılan yanlış ad (2026-12-24): İngilizce ad, yazım yanlışı, unutulan parantez ve sözlükte nokta için hızlı
        düzeltme; önerilen düzeltmeden sonra program tanısız kalır. Argüman sırası değişen karşılıkta düzeltme önerilmez."""
        from petek.lsp import PetekDilSunucusu

        sunucu, yayinlanan, uri = PetekDilSunucusu(), [], "file:///nokta.bal"
        sunucu.bildirim_gonder = lambda yontem, parametreler: yayinlanan.append((yontem, parametreler))

        def tanilar(kod):
            sunucu.belgeler[uri] = kod
            yayinlanan.clear()
            sunucu.tani_yayinla(uri)
            return [t for y, p in yayinlanan if y == "textDocument/publishDiagnostics" for t in p["diagnostics"]]

        for kod, baslik, satir in [
            ('l = [1]\nyaz("🐝", l.uzunluk)\n', "'.uzunluk()' olarak düzelt (işlevi çağırır)", 'yaz("🐝", l.uzunluk())'),
            ("l = [1]\nyaz(l.length)\n", "Türkçe 'uzunluk()' olarak değiştir", "yaz(l.uzunluk())"),
            ("l = [1]\nl.append(3)\n", "Türkçe 'ekle' olarak değiştir", "l.ekle(3)"),
            ("işlev f(x)\n    döndür x.length()\nyaz(f([1]))\n", "Türkçe 'uzunluk' olarak değiştir", "    döndür x.uzunluk()"),
            ("l = [1]\nyaz(l.uzunlk())\n", "'uzunluk' olarak düzelt", "yaz(l.uzunluk())"),
            ("yaz(max([1, 2]))\n", "Türkçe 'en_büyük' olarak değiştir", "yaz(en_büyük([1, 2]))"),
            ('s = {"ad": x => x + 1}\nyaz(s.ad(3))\n', 's["ad"] biçimine çevir', 'yaz(s["ad"](3))'),
        ]:
            with self.subTest(baslik=baslik, kod=kod):
                tani, = tanilar(kod)
                gelen, yeni = self._duzeltme_uygula(sunucu, uri, kod, tani)
                self.assertEqual(gelen, baslik)
                self.assertIn(satir, yeni.split("\n"))
                self.assertEqual(tanilar(yeni), [])
        for kod in ('yaz(", ".join(["a"]))\n', "l = [1]\nl.remove(1)\n", "yaz(yeni(3))\n"):
            with self.subTest(kod=kod):
                tani, = tanilar(kod)
                self.assertEqual(sunucu.textDocument_codeAction({"textDocument": {"uri": uri}, "range": tani["range"],
                                                                 "context": {"diagnostics": [tani]}}), [])
        # Sözlükte iki anlam da olabilir: anahtar okuması önde, işlev çağrısı seçenek
        kod = 's = {"ad": 1}\nyaz(s.uzunluk)\n'
        tani, = tanilar(kod)
        eylemler = sunucu.textDocument_codeAction({"textDocument": {"uri": uri}, "range": tani["range"], "context": {"diagnostics": [tani]}})
        self.assertEqual([(e["title"], e["isPreferred"]) for e in eylemler],
                         [("'.uzunluk()' olarak düzelt (işlevi çağırır)", False), ('s["uzunluk"] biçimine çevir', True)])

    def test_lsp_dongude_cozme(self):
        """'her (x, y) içinde l': çözülen adlar sıradan değişkendir (başvuru, yeniden adlandırma, renklendirme); öğenin iç
        adı hiçbir yanıtta görünmez."""
        from petek.lsp import PetekDilSunucusu, SEMANTIK_TURLER

        kod = ("noktalar = [[1, 2], [3, 4]]\nher (gen, yük) içinde noktalar\n    alan = gen * yük\n    yaz(alan)\n"
               "işlev f(l)\n    her i, (p, q) içinde l\n        yaz(i, p, q)\nf(noktalar)\nyaz(gen)\n")
        sunucu, uri = PetekDilSunucusu(), "file:///cozme.bal"
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)
        belge = {"textDocument": {"uri": uri}}

        def konumlu(satir, sutun, **ek):
            return {**belge, "position": {"line": satir, "character": sutun}, **ek}

        basvurular = sunucu.textDocument_references(konumlu(1, 5, context={"includeDeclaration": True}))
        self.assertEqual([r["range"]["start"]["line"] for r in basvurular], [1, 2, 8])
        yeniden = sunucu.textDocument_rename(konumlu(5, 12, newName="sol"))
        self.assertEqual([(e["range"]["start"]["line"], e["range"]["start"]["character"]) for e in yeniden["changes"][uri]],
                         [(5, 12), (6, 15)])
        yanitlar = [basvurular, yeniden, sunucu.textDocument_documentSymbol(belge),
                    sunucu.textDocument_inlayHint({**belge, "range": {"start": {"line": 0, "character": 0}, "end": {"line": 9, "character": 0}}})]
        for satir, sutun in ((1, 5), (1, 10), (2, 11), (3, 4), (5, 12), (6, 8), (8, 4)):
            yanitlar += [sunucu.textDocument_completion(konumlu(satir, sutun)), sunucu.textDocument_hover(konumlu(satir, sutun)),
                         sunucu.textDocument_documentHighlight(konumlu(satir, sutun))]
        self.assertNotIn("_öğe_", json.dumps(yanitlar, ensure_ascii=False))
        veri, satirlar, s, c, renkli = sunucu.textDocument_semanticTokens_full(belge)["data"], kod.split("\n"), 0, 0, []
        for i in range(0, len(veri), 5):
            ds, dc, uz, tur, _mod = veri[i:i + 5]
            s, c = s + ds, c + dc if ds == 0 else dc
            renkli.append((s, satirlar[s][c:c + uz], SEMANTIK_TURLER[tur]))
        for ad in ("gen", "yük"):
            self.assertIn((1, ad, "variable"), renkli)


class TestLspYerelAdlarVeKovanUyeleri(unittest.TestCase):
    """2026-12-24: tamamlama, açıklama, imza yardımı ve tanıma gitme; parametreleri, işlevlerin ve blokların içinde bağlanan
    adları, iç işlevleri ve 'kullan' ile yüklenen kovanın üyelerini de bilir."""

    KOVAN = ("# İki sayının ortalaması.\nişlev ortalama(a, b = 2)\n    döndür (a + b) / 2\nişlev _iç(x) = x\nEŞİK = 3\n"
             "kalıp Nokta\n    x = 0\n")
    KOD = ('kullan "kovan1" kv olarak\nkullan "kovan1"\ngenel = 1\nişlev hesapla(ilk_sayı, son_sayı)\n'
           "    toplam_değer = ilk_sayı + son_sayı\n    her sıra içinde 1 .. 3\n        ara_değer = sıra * 2\n        yaz(ara_değer)\n"
           "    işlev içteki(çarpan)\n        dene\n            döndür çarpan * toplam_değer\n        yakala hata_metni\n            yaz(hata_metni)\n"
           "    genel = genel + 1\n    döndür içteki(2)\neğer genel == 1 ise\n    blokta = 5\nyaz(kv.ortalama(1, 2), blokta)\n")

    def setUp(self):
        import tempfile
        from petek.lsp import PetekDilSunucusu
        td = tempfile.TemporaryDirectory(prefix="petek_lsp_yerel_")
        self.addCleanup(td.cleanup)
        Path(td.name, "kovan1.bal").write_text(self.KOVAN, encoding="utf-8")
        self.kovan_uri = Path(td.name, "kovan1.bal").as_uri()
        self.sunucu, self.uri = PetekDilSunucusu(), Path(td.name, "ana.bal").as_uri()
        self.sunucu.bildirim_gonder = lambda *a: None
        self.ac(self.KOD)

    def ac(self, kod):
        self.kod = kod
        self.sunucu.textDocument_didOpen({"textDocument": {"uri": self.uri, "text": kod}})

    def yer(self, satir, parca, icinde=1):
        """1 tabanlı satırda 'parca'nın 'icinde'. karakterinden sonrası"""
        return {"textDocument": {"uri": self.uri}, "position": {"line": satir - 1, "character": self.kod.split("\n")[satir - 1].index(parca) + icinde}}

    def tamamla(self, satir, parca, icinde=1):
        return {o["label"]: o for o in self.sunucu.textDocument_completion(self.yer(satir, parca, icinde))["items"]}

    def tanim(self, satir, parca, icinde=1):
        t = self.sunucu.textDocument_definition(self.yer(satir, parca, icinde))
        return t and (t["uri"], t["range"]["start"]["line"] + 1, t["range"]["start"]["character"])

    def test_tamamlama(self):
        o = self.tamamla(8, "yaz(ara", 0)
        self.assertEqual([o[ad]["detail"] for ad in ("ilk_sayı", "toplam_değer", "sıra", "ara_değer", "içteki")],
                         ["parametre", "değişken", "değişken", "değişken", "işlev (çarpan)"])
        self.assertNotIn("çarpan", o)
        self.assertNotIn("hata_metni", o)
        self.assertEqual(o["ortalama"]["detail"], "işlev (a, b = ...)")
        self.assertTrue({"genel", "blokta", "EŞİK", "Nokta", "kv", "hesapla"} <= set(o))
        self.assertNotIn("_iç", o)
        o = self.tamamla(13, "yaz(hata", 0)
        self.assertTrue({"çarpan", "hata_metni", "toplam_değer"} <= set(o))
        o = self.tamamla(18, "yaz(kv", 0)
        self.assertIn("blokta", o)
        self.assertNotIn("toplam_değer", o)
        self.assertEqual(set(self.tamamla(18, "kv.", 3)), {"ortalama", "EŞİK", "Nokta"})

    def test_tanima_git_aciklama_ve_imza(self):
        for satir, parca, icinde, beklenen in (
            (5, "ilk_sayı", 1, (self.uri, 4, 14)), (8, "ara_değer", 1, (self.uri, 7, 8)), (11, "toplam_değer", 1, (self.uri, 5, 4)),
            (13, "hata_metni", 1, (self.uri, 12, 15)), (14, "genel + ", 1, (self.uri, 3, 0)), (15, "içteki", 1, (self.uri, 9, 10)),
            (18, "blokta", 1, (self.uri, 17, 4)), (18, "ortalama", 1, (self.kovan_uri, 2, 6)),
        ):
            with self.subTest(satir=satir, parca=parca):
                self.assertEqual(self.tanim(satir, parca, icinde), beklenen)

        def aciklama(satir, parca):
            return self.sunucu.textDocument_hover(self.yer(satir, parca))["contents"]["value"]
        self.assertIn("(parametre) ilk_sayı", aciklama(5, "ilk_sayı"))
        self.assertIn("değişken ara_değer", aciklama(8, "ara_değer"))
        self.assertIn("işlev içteki(çarpan)", aciklama(15, "içteki"))
        self.assertIn("işlev kv.ortalama(a, b = ...)\n```\n\nİki sayının ortalaması.", aciklama(18, "ortalama"))
        for satir, parca, imza, sira in ((18, "1, 2", "işlev kv.ortalama(a, b = ...)", 1), (15, "2)", "işlev içteki(çarpan)", 0)):
            y = self.sunucu.textDocument_signatureHelp(self.yer(satir, parca, 4 if sira else 1))
            self.assertEqual((y["signatures"][0]["label"], y["activeParameter"]), (imza, sira))

    def test_kovan_degisince_yeniden_okunur(self):
        self.assertNotIn("yeni_işlev", self.tamamla(18, "kv.", 3))
        yol = Path(self.kovan_uri[7:]) if os.name != "nt" else None
        if yol is None:
            self.skipTest("dosya adresi")
        yol.write_text(self.KOVAN + "işlev yeni_işlev() = 1\n", encoding="utf-8")
        self.assertIn("yeni_işlev", self.tamamla(18, "kv.", 3))

    def test_suresince(self):
        """'süresince k': k'nin kullanımları yalnız bloktadır, blokta atanan ad dışarıda da aynı değişkendir."""
        self.ac('kalıp Kutu\n    ad = "a"\nk = 7\nKutu() süresince k\n    iç = 5\n    yaz(k.ad, iç)\n    k = 9\nyaz(iç, k)\n')

        def kullanimlar(satir, parca, icinde=0):
            r = self.sunucu.textDocument_references({**self.yer(satir, parca, icinde), "context": {"includeDeclaration": True}})
            return [x["range"]["start"]["line"] + 1 for x in r]
        self.assertEqual(kullanimlar(6, "k.ad"), [4, 6, 7])
        self.assertEqual(kullanimlar(8, "k)"), [3, 8])
        self.assertEqual(kullanimlar(8, "iç"), [5, 6, 8])
        self.assertEqual(set(self.tamamla(6, "k.", 2)), {"ad"})
        self.assertEqual(self.tanim(6, "k.ad", 0), (self.uri, 4, 17))

    def test_kullan_bir_kez_lsp_tanilari(self):
        """LSP: dairesel 'kullan' uyarısı, kendini yükleme hatası, m.SABİT = ... hatası, iki yoldan gelen aynı kalıp."""
        import tempfile
        from petek.lsp import PetekDilSunucusu

        with tempfile.TemporaryDirectory(prefix="petek_lsp_k1_") as td:
            def tani_al(dosya_adi, kod):
                yol = Path(td, dosya_adi)
                yol.write_text(kod, encoding="utf-8")
                sunucu = PetekDilSunucusu()
                bildirilen = []
                sunucu.bildirim_gonder = lambda yontem, params: bildirilen.append((yontem, params))
                uri = yol.as_uri()
                sunucu.textDocument_didOpen({"textDocument": {"uri": uri, "text": kod}})
                for y, p in reversed(bildirilen):
                    if y == "textDocument/publishDiagnostics" and p["uri"] == uri:
                        return sunucu, uri, p["diagnostics"]
                return sunucu, uri, []

            # 1. Dairesel uyarı
            Path(td, "a.bal").write_text('kullan "b" b olarak\nişlev f() = 1\n', encoding="utf-8")
            Path(td, "b.bal").write_text('kullan "a" a olarak\nişlev g() = a.f()\n', encoding="utf-8")
            _, _, diags = tani_al("ana_d.bal", 'kullan "a" a olarak\nyaz(a.f())\n')
            self.assertFalse(any(d["severity"] == 1 for d in diags), diags)
            self.assertTrue(any(d["severity"] == 2 and "dosya ikinci kez çalıştırılmaz" in d["message"] for d in diags), diags)

            # 2. Kendini yükleme hatası
            _, _, diags = tani_al("ana_k.bal", 'kullan "ana_k"\n')
            self.assertTrue(any(d["severity"] == 1 and "kendini yükleyemez" in d["message"] for d in diags), diags)

            # 3. m.SABİT = ... hatası + tamamlama/hover sabit etiketi
            Path(td, "sayac.bal").write_text("değişken n = 0\nsabit ÜST = 6\n", encoding="utf-8")
            s_srv, s_uri, diags = tani_al("ana_s.bal", 'kullan "sayac" s olarak\ns.ÜST = 3\n')
            self.assertTrue(any(d["severity"] == 1 and "bir sabittir" in d["message"] for d in diags), diags)
            tam = {o["label"]: o for o in s_srv.textDocument_completion({
                "textDocument": {"uri": s_uri}, "position": {"line": 1, "character": 2}
            })["items"]}
            self.assertEqual(tam["ÜST"]["detail"], "sabit")

            # 4. İki yoldan gelen aynı kalıp aynı türdür (0 hata)
            Path(td, "kutu.bal").write_text("kalıp Kutu:\n    x = 0\nişlev yap(v) Kutu döndürür\n    döndür Kutu(v)\n", encoding="utf-8")
            Path(td, "sarmal.bal").write_text('kullan "kutu" k olarak\nişlev sarmal_yap(v) k.Kutu döndürür\n    döndür k.yap(v)\n', encoding="utf-8")
            _, _, diags = tani_al(
                "ana_t.bal",
                'kullan "kutu" k olarak\nkullan "sarmal" s olarak\nişlev al(c: k.Kutu)\n    yaz(c.x)\nal(s.sarmal_yap(2))\n',
            )
            self.assertEqual([d for d in diags if d["severity"] == 1], [])


if __name__ == "__main__":
    unittest.main()
