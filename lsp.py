"""
Petek Programlama Dili - Dil Sunucusu (Language Server Protocol - LSP) Modülü
JSON-RPC 2.0 üzerinden çalışan hafif, sıfır bağımlılıklı Petek Dil Sunucusu.

Desteklenen LSP Yetenekleri:
- Tanılama (Diagnostics / textDocument/publishDiagnostics):
  - Ayrıştırma (sözdizim) hataları ('petek' kaynağı, Severity 1).
  - Statik tür ve kural denetimi ('petek denetle' kaynağı; hata: Severity 1, uyarı: Severity 2, not: Severity 3).
    (initializationOptions: {"denetim": false} ile devre dışı bırakılabilir).
- Tamamlama (Completion / textDocument/completion): Anahtar kelimeler, yerleşikler, belge içi ve imlecin yerindeki yerel adlar,
  'kullan' ile yüklenen kovanların üyeleri.
- Bilgi Balonu (Hover / textDocument/hover): İşlev imzaları, sabitler, yerleşikler ve dokümantasyon bilgileri.
- Belge Sembolleri (DocumentSymbol / textDocument/documentSymbol): İşlev, kalıp (metot/alan), sabit, değişken hiyerarşisi.
- Yaşam Döngüsü: initialize, initialized, shutdown, exit, didOpen, didChange, didClose.
"""

import sys
import os
import json
import re
import io
import pathlib
import contextlib

if "petek" not in sys.modules:
    import importlib.util
    _dizin = os.path.dirname(os.path.abspath(__file__))
    _init = os.path.join(_dizin, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[_dizin])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

from petek import __version__
from petek.belirtec import SozcukCozumleyici, ANAHTAR_KELIMELER, turkce_kucuk, ascii_katla, gizli_ad_mi
from petek.ayristirici import (
    Dugum,
    KURUCU_ADLARI,
    SozdizimCozumleyici,
    ProgramDugumu,
    IslevTanimDugumu,
    KisaIslevDugumu,
    KalipTanimDugumu,
    DegiskenTanimDugumu,
    AtamaDugumu,
    IslevCagrisiDugumu,
    EngelliCagriDugumu,
    AkisCagriDugumu,
    ZincirCagriDugumu,
    AdliArgumanDugumu,
    NitelikErisimDugumu,
    IndeksErisimDugumu,
    DilimDugumu,
    IfadeDeyimiDugumu,
    EgerDugumu,
    IkenDugumu,
    KezTekrarlaDugumu,
    OlanaKadarDugumu,
    SurekliTekrarlaDugumu,
    IcinDugumu,
    HerDugumu,
    SecimDugumu,
    DeneDugumu,
    SuresinceDugumu,
    DondurDugumu,
    HataDondurDugumu,
    SozlesmeDugumu,
    IkiTerimliIslemDugumu,
    TekTerimliIslemDugumu,
    IcindeDugumu,
    BicimliMetinDugumu,
    ListeDugumu,
    ListeUreticiDugumu,
    SozlukUreticiDugumu,
    SozlukDugumu,
    YoksaDugumu,
    OlmazsaDugumu,
    KosulIfadesiDugumu,
    AriGorevDugumu,
    KullanDugumu,
    MetinDugumu,
    SayiDugumu,
    MantikDugumu,
    BosDugumu,
    DegiskenDugumu,
    TemelTurDugumu,
    BelkiTurDugumu,
    SabitDiziTurDugumu,
    KesitTurDugumu,
    DiziTurDugumu,
    JenerikTurDugumu,
    CokluAtamaDugumu,
    AralikDeseniDugumu,
    CokluDesenDugumu,
    SecimIfadesiDugumu,
    coklu_atama_acilimi,
)
from petek.calisma import _dugum_alanlari, ortaklik_koku
from petek.yerlesik import varsayilan_ortami_olustur, YERLESIK_PARAMETRELERI, _VARSAYILAN_YOK, _VERILMEDI
from petek.hata import PetekHatasi, istisna_turkce, ilk_harf_kucuk
from petek import cizim
from petek.denetle import denetle_kaynak, govde_deyimleri, Denetleyici, IslevSembolu, KalipSembolu


def _lsp_icin_ac(ast):
    """LSP gezicileri için yeni yapıları onların tanıdığı düğümlere açar (yerinde; konumlar korunur).

    Bu ağaç çalıştırılmaz; yalnızca adlar, kapsam, başvurular ve tür tahmini için gezilir:
    çoklu atama sıradan atama/tanım deyimlerine (tekli değerler doğrudan, liste/metin çözmede değer bir
    ifade deyimi), değer üreten seçim ifadesi koşul ifadesine, aralık ve çoklu desen iki terimli işleme açılır.
    """
    def desen_ac(desen):
        if isinstance(desen, AralikDeseniDugumu):
            return IkiTerimliIslemDugumu(ac(desen.baslangic), "<=", ac(desen.bitis), satir=desen.satir, sutun=desen.sutun)
        if isinstance(desen, CokluDesenDugumu):
            sonuc = desen_ac(desen.desenler[0])
            for d in desen.desenler[1:]:
                sonuc = IkiTerimliIslemDugumu(sonuc, "veya", desen_ac(d), satir=desen.satir, sutun=desen.sutun)
            return sonuc
        return ac(desen)

    def coklu_ac(d):
        if len(d.degerler) == len(d.hedefler):
            deyimler = []
            for hedef, deger in zip(d.hedefler, d.degerler):
                deger = ac(deger)
                if d.degisken_tanimi:
                    deyimler.append(DegiskenTanimDugumu(hedef.ad, deger, sabit=d.sabit, satir=hedef.satir, sutun=hedef.sutun))
                else:
                    deyimler.append(AtamaDugumu(ac(hedef), deger, "=", satir=hedef.satir, sutun=hedef.sutun))
            return deyimler
        kaynak = d.degerler[0]
        return [IfadeDeyimiDugumu(ac(kaynak), satir=kaynak.satir, sutun=kaynak.sutun)] + [ac(s) for s in coklu_atama_acilimi(d)]

    def ac(dugum):
        if isinstance(dugum, list):
            sonuc = []
            for x in dugum:
                if isinstance(x, CokluAtamaDugumu):
                    sonuc.extend(coklu_ac(x))
                else:
                    sonuc.append(ac(x))
            return sonuc
        if isinstance(dugum, tuple):
            return tuple(ac(x) for x in dugum)
        if isinstance(dugum, dict):
            return {k: ac(v) for k, v in dugum.items()}
        if not isinstance(dugum, Dugum):
            return dugum
        if isinstance(dugum, SecimIfadesiDugumu):
            dallar = []
            for i, (desen, deger) in enumerate(dugum.durumlar):
                kosul = desen_ac(desen)
                if i == 0:
                    kosul = IkiTerimliIslemDugumu(ac(dugum.hedef), "==", kosul, satir=dugum.satir, sutun=dugum.sutun)
                dallar.append((kosul, ac(deger)))
            return KosulIfadesiDugumu(dallar, ac(dugum.varsayilan), satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SecimDugumu):
            dugum.hedef = ac(dugum.hedef)
            dugum.durumlar = [(desen_ac(desen), ac(govde)) for desen, govde in dugum.durumlar]
            dugum.varsayilan = ac(dugum.varsayilan)
            return dugum
        for alan in _dugum_alanlari(type(dugum)):
            deger = getattr(dugum, alan, None)
            if isinstance(deger, (Dugum, list, tuple, dict)):
                setattr(dugum, alan, ac(deger))
        return dugum

    return ac(ast)


def _uri_dosya_yolu(uri):
    """LSP 'file://' belge adresini dosya sistemi yoluna çevirir. Denetleyici 'kullan "modül"' dosyasını belgenin
    klasöründe arar; ham adres verilince yol '<cwd>/file:/...' biçiminde bozulup sahte 'modül bulunamadı' hatası çıkıyordu."""
    if isinstance(uri, str) and uri.startswith("file:"):
        from urllib.parse import urlparse, unquote
        yol = unquote(urlparse(uri).path)
        if os.name == "nt" and re.match(r"^/[A-Za-z]:", yol):
            yol = yol[1:]
        return yol or uri
    return uri


SEMANTIK_TURLER = [
    "namespace",  # 0: modül takma adı
    "class",      # 1: kalıp / hücre
    "function",   # 2: işlev / yerleşik
    "method",     # 3: kalıp metodu
    "property",   # 4: kalıp alanı / nitelik
    "parameter",  # 5: işlev / metot / kısa işlev parametresi
    "variable",   # 6: değişken / sabit
    "type",       # 7: tür açıklaması
]

SEMANTIK_NITELEYICILER = [
    "declaration",     # bit 0 (1)
    "readonly",        # bit 1 (2)
    "defaultLibrary",  # bit 2 (4)
]


# Yalnız yerinde özel anlam taşıyan, başka yerde ad olabilen sözcükler (anahtar kelime tablosunda yoktur): tamamlamada
# önerilir, üzerine gelince açıklanır
BAGLAMSAL_KELIMELER = {
    "olmazsa": (
        "```petek\nifade olmazsa varsayılan\nifade olmazsa h => kurtarma\nifade olmazsa döndür\n```\n\n"
        "**Tek Satır Hata Ele Alma (`olmazsa`)**\n\n"
        "Sol ifade hata vermeden çalışırsa sonucu döner; çalışma hatası oluşursa (`dene/yakala` ile aynı "
        "sözleşmeyle) varsayılan değeri üretir, `h` sabitini hata metnine bağlar veya işlevden `boş` döndürür "
        "(sistem kipinde `Sonuç[T, H]` açma işlecidir)."
    ),
    "olmalı": (
        "```petek\nkoşul olmalı\nkoşul olmalı \"ileti\"\n```\n\n"
        "**Sözleşme (`olmalı`)**\n\n"
        "Koşul doğru değilse program iletiyi yazıp durur; `dene/yakala` ile yakalanabilir. İleti yalnız gerektiğinde "
        "hesaplanır. `petek derle --sözleşmesiz` bu satırları derlenen programa koymaz."
    ),
    "süresince": (
        "```petek\nkaynak süresince ad\n    ...\n```\n\n"
        "**Kaynak Bloğu (`süresince`)**\n\n"
        "Kaynağı `ad` ile yalnız bu blokta kullandırır; blok hatayla ya da `döndür` ile bitse bile kaynağın "
        "`bırakılınca()` metodu çağrılır."
    ),
    "örnekler": (
        "```petek\nişlev kare(x) = x * x\nörnekler\n    kare(3) == 9\n```\n\n"
        "**Örnekler Bloğu (`örnekler`)**\n\n"
        "Hemen üstündeki işlevden ne beklendiğini yazar. Örnekler `petek test` ile sınanır, program çalışırken çalışmaz."
    ),
    "döndürür": (
        "```petek\nişlev topla(a: tam, b: tam) tam döndürür\n    döndür a + b\n```\n\n"
        "**Dönüş Türü (`döndürür`)**\n\n"
        "İşlevin hangi türde değer döndürdüğünü bildirir."
    ),
}


CIZIM_ISLEVLERI = {
    "ileri": ("mesafe=50", "Arıyı mevcut yönde belirtilen adım kadar ileri taşır ve çizer."),
    "geri": ("mesafe=50", "Arıyı ters yönde belirtilen adım kadar geri taşır ve çizer."),
    "sağa_dön": ("derece=60", "Arıyı saat yönünde belirtilen açı kadar döndürür."),
    "saga_don": ("derece=60", "Arıyı saat yönünde belirtilen açı kadar döndürür."),
    "sola_dön": ("derece=60", "Arıyı saatin tersi yönünde belirtilen açı kadar döndürür."),
    "sola_don": ("derece=60", "Arıyı saatin tersi yönünde belirtilen açı kadar döndürür."),
    "petek_çiz": ("kenar=40", "Mevcut konumda düzenli altıgen petek hücresi çizer."),
    "petek_ciz": ("kenar=40", "Mevcut konumda düzenli altıgen petek hücresi çizer."),
    "renk": ("renk_adi", "Çizim rengini ayarlar (bal, altın, sarı, turuncu, siyah, kırmızı vb.)."),
    "kalem_kaldır": ("", "Kalemi kaldırır; arı hareket ederken çizgi çizilmez."),
    "kalem_kaldir": ("", "Kalemi kaldırır; arı hareket ederken çizgi çizilmez."),
    "kalem_indir": ("", "Kalemi indirir; arı hareket ederken çizgi çizilir."),
    "git": ("x, y", "Arıyı doğrudan belirtilen (x, y) koordinatlarına taşır."),
    "konum": ("", "Arının mevcut (x, y) koordinatlarını liste olarak döndürür."),
    "açı": ("", "Arının mevcut yön açısını (derece) döndürür."),
    "aci": ("", "Arının mevcut yön açısını (derece) döndürür."),
    "çizim_kaydet": ("dosya='petek.svg'", "Tüm çizimi SVG dosyası olarak kaydeder."),
    "cizim_kaydet": ("dosya='petek.svg'", "Tüm çizimi SVG dosyası olarak kaydeder."),
    "ekrana_çiz": ("gen=45, yuk=18", "Çizimi terminalde ASCII karakterlerle gösterir."),
    "ekrana_ciz": ("gen=45, yuk=18", "Çizimi terminalde ASCII karakterlerle gösterir."),
    "çizim_temizle": ("", "Çizim tuvalini ve arı konumunu sıfırlar."),
    "cizim_temizle": ("", "Çizim tuvalini ve arı konumunu sıfırlar."),
    "çizim_svg": ("", "Çizimin SVG metin çıktısını döndürür."),
    "cizim_svg": ("", "Çizimin SVG metin çıktısını döndürür."),
}


def python_sutun_to_utf16(satir_metni: str, py_col: int) -> int:
    """Python karakter indeksini (0-tabanlı) UTF-16 kod birimi ofsetine dönüştürür."""
    if not satir_metni or py_col <= 0:
        return 0
    py_col = min(py_col, len(satir_metni))
    return len(satir_metni[:py_col].encode("utf-16-le")) // 2


def utf16_sutun_to_python(satir_metni: str, utf16_col: int) -> int:
    """UTF-16 kod birimi ofsetini Python karakter indeksine (0-tabanlı) dönüştürür."""
    if not satir_metni or utf16_col <= 0:
        return 0
    u16_sayac = 0
    for idx, ch in enumerate(satir_metni):
        if u16_sayac >= utf16_col:
            return idx
        u16_sayac += 2 if ord(ch) > 0xFFFF else 1
    return len(satir_metni)


def _koseli_parantez_araligi(satir_metni: str, sutun: int):
    """Verilen sütunu kapsayan '[' ... ']' çiftinin (baş, son) Python indekslerini döndürür (son dahil); yoksa None.

    Metinler (tırnak içi) ve iç içe parantezler atlanır.
    """
    tirnak = None
    yigin = []
    eslesme = {}
    for i, ch in enumerate(satir_metni):
        if tirnak:
            if ch == tirnak:
                tirnak = None
            continue
        if ch in "\"'":
            tirnak = ch
        elif ch == "#":
            break
        elif ch in "([{":
            yigin.append((ch, i))
        elif ch in ")]}" and yigin:
            ac, bas = yigin.pop()
            if ac == "[" and ch == "]":
                eslesme[bas] = i
    adaylar = [(b, e) for b, e in eslesme.items() if b < sutun <= e]
    if not adaylar:
        return None
    return max(adaylar)  # en içteki


def _ust_duzey_virgulle_bol(metin: str) -> list:
    """Metni parantez/tırnak dışındaki virgüllerden böler."""
    parcalar, derinlik, tirnak, bas = [], 0, None, 0
    for i, ch in enumerate(metin):
        if tirnak:
            if ch == tirnak:
                tirnak = None
        elif ch in "\"'":
            tirnak = ch
        elif ch in "([{":
            derinlik += 1
        elif ch in ")]}":
            derinlik -= 1
        elif ch == "," and derinlik == 0:
            parcalar.append(metin[bas:i])
            bas = i + 1
    parcalar.append(metin[bas:])
    return [p.strip() for p in parcalar]


def _ad_konumu_bul(satir_metni: str, ad: str, baslangic_sutun: int = 0) -> tuple:
    """Satır içinde 'ad' tanımlayıcısının Python karakter sınırlarını (start, end) bulur.
    Öncelikle tam sözcük eşleşmesi arar."""
    if not satir_metni or not ad:
        return baslangic_sutun, baslangic_sutun + len(ad or "")

    kalip = re.compile(rf'(?<![a-zA-Z0-9_\u00c0-\u024f]){re.escape(ad)}(?![a-zA-Z0-9_\u00c0-\u024f])')
    m = kalip.search(satir_metni, baslangic_sutun)
    if m:
        return m.start(), m.end()

    # baslangic_sutun'dan sonra bulamazsa satırın başından da dene
    m_tam = kalip.search(satir_metni)
    if m_tam:
        return m_tam.start(), m_tam.end()

    idx = satir_metni.find(ad, baslangic_sutun)
    if idx != -1:
        return idx, idx + len(ad)
    idx = satir_metni.find(ad)
    if idx != -1:
        return idx, idx + len(ad)

    return baslangic_sutun, baslangic_sutun + len(ad)


class _AkisOkuyucu:
    """Metin (str) veya bayt (bytes) tabanlı akışlardan güvenli biçimde bayt okuyan yardımcı."""

    def __init__(self, akis):
        self.akis = akis
        self.is_text = isinstance(akis, io.TextIOBase)

    def bayt_oku(self, n):
        if n <= 0:
            return b""
        if self.is_text:
            s = self.akis.read(n)
            return s.encode("utf-8") if s else b""
        else:
            b = self.akis.read(n)
            return b if b is not None else b""

    def satir_oku(self):
        """\\r\\n veya \\n ile biten bir başlık satırını bayt olarak okur."""
        tampon = bytearray()
        while True:
            if self.is_text:
                ch = self.akis.read(1)
                if not ch:
                    return bytes(tampon) if tampon else None
                b = ch.encode("utf-8")
            else:
                b = self.akis.read(1)
                if not b:
                    return bytes(tampon) if tampon else None
            tampon.extend(b)
            if tampon.endswith(b"\r\n") or tampon.endswith(b"\n"):
                return bytes(tampon)
            if len(tampon) > 65536:
                return bytes(tampon)


MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB
_PARSE_HATASI = object()


class PetekDilSunucusu:
    """Petek Programlama Dili için LSP (Language Server Protocol) Sunucusu."""

    def __init__(self, girdi_akisi=None, cikti_akisi=None):
        if girdi_akisi is None:
            girdi_akisi = getattr(sys.stdin, "buffer", sys.stdin)
        if cikti_akisi is None:
            cikti_akisi = getattr(sys.stdout, "buffer", sys.stdout)

        self.girdi_akisi = girdi_akisi
        self.cikti_akisi = cikti_akisi
        self.okuyucu = _AkisOkuyucu(girdi_akisi)

        self.belgeler = {}       # uri -> kaynak_kod (str)
        self.ast_onbellegi = {}   # uri -> ast (list of Dugum)
        self.derlenebilirlik_onbellegi = {}  # uri -> (kaynak_kod, sonuç)
        self.kullan_onbellegi = {}  # uri -> (kullan satırları, {kovan dosyası: damga}, {ad: Sembol})
        self.denetim_aktif = True # initializationOptions ile denetim açılıp kapatılabilir
        self._shutdown = False
        self._durdur = False
        self._cikis_kodu = 0

    # -------------------------------------------------------------
    # JSON-RPC Çerçeveleme (Content-Length)
    # -------------------------------------------------------------
    def mesaji_oku(self):
        """Girdi akışından Content-Length başlıklı JSON-RPC mesajını okur."""
        uzunluk = None
        baslik_okundu = False
        while True:
            satir = self.okuyucu.satir_oku()
            if satir is None:
                # Akış kapandı (EOF)
                return None
            satir_temiz = satir.strip()
            if not satir_temiz:
                if baslik_okundu:
                    break
                else:
                    continue
            baslik_okundu = True
            try:
                satir_str = satir.decode("latin1").strip()
            except Exception:
                continue
            if ":" in satir_str:
                anahtar, deger = satir_str.split(":", 1)
                if anahtar.strip().lower() == "content-length":
                    try:
                        uzunluk = int(deger.strip())
                    except ValueError:
                        uzunluk = -1

        if uzunluk is None or uzunluk < 0:
            self.yanit_gonder(None, hata={"code": -32700, "message": "Ayrıştırma hatası: Eksik veya geçersiz Content-Length"})
            return _PARSE_HATASI

        if uzunluk > MAX_CONTENT_LENGTH:
            self.yanit_gonder(None, hata={"code": -32700, "message": "Ayrıştırma hatası: İstek boyutu 10 MB sınırını aşıyor"})
            return _PARSE_HATASI

        govde_bayt = bytearray()
        while len(govde_bayt) < uzunluk:
            parca = self.okuyucu.bayt_oku(uzunluk - len(govde_bayt))
            if not parca:
                break
            govde_bayt.extend(parca)

        if len(govde_bayt) < uzunluk:
            return None

        try:
            govde_str = govde_bayt.decode("utf-8")
        except UnicodeDecodeError:
            self.yanit_gonder(None, hata={"code": -32700, "message": "Ayrıştırma hatası: Geçersiz UTF-8"})
            return _PARSE_HATASI

        try:
            return json.loads(govde_str)
        except Exception:
            self.yanit_gonder(None, hata={"code": -32700, "message": "Ayrıştırma hatası: Bozuk JSON"})
            return _PARSE_HATASI

    def mesaji_yaz(self, veri):
        """Çıktı akışına Content-Length başlıklı JSON-RPC mesajını yazar."""
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        baslik = f"Content-Length: {len(govde)}\r\n\r\n".encode("latin1")
        tam_mesaj = baslik + govde

        if isinstance(self.cikti_akisi, io.TextIOBase):
            self.cikti_akisi.write(tam_mesaj.decode("latin1"))
        else:
            self.cikti_akisi.write(tam_mesaj)
        self.cikti_akisi.flush()

    def yanit_gonder(self, istek_id, sonuc=None, hata=None):
        mesaj = {
            "jsonrpc": "2.0",
            "id": istek_id,
        }
        if hata is not None:
            mesaj["error"] = hata
        else:
            mesaj["result"] = sonuc
        self.mesaji_yaz(mesaj)

    def bildirim_gonder(self, yontem, parametreler):
        mesaj = {
            "jsonrpc": "2.0",
            "method": yontem,
            "params": parametreler,
        }
        self.mesaji_yaz(mesaj)

    # -------------------------------------------------------------
    # Ana Sunucu Döngüsü ve İleti Dağıtıcı
    # -------------------------------------------------------------
    def calistir(self):
        """Sunucu döngüsünü çalıştırır ve son çıkış kodunu döndürür."""
        while not self._durdur:
            try:
                mesaj = self.mesaji_oku()
                if mesaj is None:
                    break
                if mesaj is _PARSE_HATASI:
                    continue
                self.mesaji_isle(mesaj)
            except Exception:
                pass
        return self._cikis_kodu

    def mesaji_isle(self, mesaj):
        """Gelen JSON-RPC isteğini veya bildirimini ilgili metoda yönlendirir."""
        if not isinstance(mesaj, dict):
            return

        yontem = mesaj.get("method")
        istek_id = mesaj.get("id")
        params = mesaj.get("params", {})

        if yontem == "initialize":
            sonuc = self.initialize(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "initialized":
            self.initialized(params)
        elif yontem == "shutdown":
            self._shutdown = True
            self.yanit_gonder(istek_id, sonuc=None)
        elif yontem == "exit":
            self._durdur = True
            self._cikis_kodu = 0 if self._shutdown else 1
        elif yontem == "textDocument/didOpen":
            self.textDocument_didOpen(params)
        elif yontem == "textDocument/didChange":
            self.textDocument_didChange(params)
        elif yontem == "textDocument/didClose":
            self.textDocument_didClose(params)
        elif yontem == "textDocument/completion":
            sonuc = self.textDocument_completion(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/hover":
            sonuc = self.textDocument_hover(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/documentSymbol":
            sonuc = self.textDocument_documentSymbol(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/definition":
            sonuc = self.textDocument_definition(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/signatureHelp":
            sonuc = self.textDocument_signatureHelp(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/semanticTokens/full":
            sonuc = self.textDocument_semanticTokens_full(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/documentHighlight":
            sonuc = self.textDocument_documentHighlight(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/references":
            sonuc = self.textDocument_references(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/prepareRename":
            sonuc = self.textDocument_prepareRename(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/rename":
            sonuc = self.textDocument_rename(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/codeAction":
            sonuc = self.textDocument_codeAction(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/inlayHint":
            sonuc = self.textDocument_inlayHint(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "textDocument/formatting":
            sonuc = self.textDocument_formatting(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        elif yontem == "petek/derlenebilirlik":
            sonuc = self.petek_derlenebilirlik(params)
            self.yanit_gonder(istek_id, sonuc=sonuc)
        else:
            if istek_id is not None:
                self.yanit_gonder(istek_id, hata={
                    "code": -32601,
                    "message": f"Desteklenmeyen yöntem: '{yontem}'"
                })

    # -------------------------------------------------------------
    # LSP Yaşam Döngüsü Yöntemleri
    # -------------------------------------------------------------
    def initialize(self, params):
        init_opts = params.get("initializationOptions") or {}
        if isinstance(init_opts, dict) and "denetim" in init_opts:
            self.denetim_aktif = bool(init_opts["denetim"])

        return {
            "capabilities": {
                "textDocumentSync": 1,  # Full sync
                "completionProvider": {
                    "triggerCharacters": ["."]
                },
                "hoverProvider": True,
                "documentSymbolProvider": True,
                "definitionProvider": True,
                "signatureHelpProvider": {
                    "triggerCharacters": ["(", ","]
                },
                "documentHighlightProvider": True,
                "referencesProvider": True,
                "renameProvider": {"prepareProvider": True},
                "codeActionProvider": {"codeActionKinds": ["quickfix"]},
                "inlayHintProvider": True,
                "documentFormattingProvider": True,
                "semanticTokensProvider": {
                    "legend": {
                        "tokenTypes": SEMANTIK_TURLER,
                        "tokenModifiers": SEMANTIK_NITELEYICILER,
                    },
                    "full": True,
                },
                # Sunucunun Python kaynak dizini: VS Code istemcisi buradaki .py dosyaları değişince
                # (Petek güncellendi) sunucuyu kendiliğinden yeniden başlatır; eski süreç yanlış hata çizmesin.
                "experimental": {
                    "petekKaynakDizini": os.path.dirname(os.path.abspath(__file__)),
                },
            },
            "serverInfo": {
                "name": "petek-lsp",
                "version": __version__,
            }
        }

    def initialized(self, params):
        pass

    # -------------------------------------------------------------
    # Belge Yönetimi ve Tanılama (Diagnostics)
    # -------------------------------------------------------------
    def textDocument_didOpen(self, params):
        doc = params.get("textDocument", {})
        uri = doc.get("uri", "")
        metin = doc.get("text", "")
        self.belgeler[uri] = metin
        self.tani_yayinla(uri)

    def textDocument_didChange(self, params):
        doc = params.get("textDocument", {})
        uri = doc.get("uri", "")
        changes = params.get("contentChanges", [])
        if changes:
            self.belgeler[uri] = changes[-1].get("text", "")
            self.tani_yayinla(uri)

    def textDocument_didClose(self, params):
        doc = params.get("textDocument", {})
        uri = doc.get("uri", "")
        if uri in self.belgeler:
            del self.belgeler[uri]
        if uri in self.ast_onbellegi:
            del self.ast_onbellegi[uri]
        self.derlenebilirlik_onbellegi.pop(uri, None)
        self.kullan_onbellegi.pop(uri, None)
        self.bildirim_gonder("textDocument/publishDiagnostics", {
            "uri": uri,
            "diagnostics": []
        })

    def _tani_araligi(self, kod, satir, sutun):
        """LSP için 0 tabanlı Range sözlüğü üretir.

        - Satır/sütun 1 tabanlıdır, LSP 0 tabanlıdır.
        - Aralık, başlangıç sütunundaki sözcüğü (Unicode harf, rakam, _) kapsar;
          sözcük yoksa tek karakterdir.
        - Konumlar UTF-16 kod birimi cinsindendir.
        - Satır ya da sütun yoksa veya 0 ise satır başı kullanılır.
        """
        line = max(0, satir - 1) if (satir is not None and satir > 0) else 0
        col = max(0, sutun - 1) if (sutun is not None and sutun > 0) else 0

        satirlar = kod.splitlines()
        satir_metni = satirlar[line] if line < len(satirlar) else ""
        if line < len(satirlar):
            if col < len(satir_metni):
                ch = satir_metni[col]
                if ch.isalnum() or ch == '_':
                    end_col = col
                    while end_col < len(satir_metni) and (satir_metni[end_col].isalnum() or satir_metni[end_col] == '_'):
                        end_col += 1
                else:
                    end_col = col + 1
            else:
                end_col = col + 1
        else:
            end_col = col + 1

        start_u16 = python_sutun_to_utf16(satir_metni, col)
        end_u16 = python_sutun_to_utf16(satir_metni, end_col)

        return {
            "start": {"line": line, "character": start_u16},
            "end": {"line": line, "character": end_u16}
        }

    # -------------------------------------------------------------
    # Petek'e özgü istek: derlenebilirlik
    # -------------------------------------------------------------
    DERLENEBILIRLIK_SATIR_SINIRI = 4000

    def petek_derlenebilirlik(self, params):
        """Özel istek 'petek/derlenebilirlik': belge 'petek derle' ile yerel koda derlenebilir mi?
        C derleyicisi çağrılmaz; tür çıkarımı ve C üretimi denenir (derleyicinin kendi açık ret kararı).
        Sonuç: {durum: derlenebilir|derlenemez|hatali|sistem|atlandi|bilinmiyor, neden, ipucu, satir, sutun}
        (satir/sutun 1 tabanlı); neden 'kullan' ile yüklenen bir dosyadaysa o dosyanın yolu 'dosya' ile verilir.
        Aynı metin için önbellekten döner (başka dosya yükleyen program her istekte denetlenir: o dosya değişmiş olabilir)."""
        uri = (params or {}).get("textDocument", {}).get("uri")
        kod = self.belgeler.get(uri)
        if kod is None:
            return {"durum": "bilinmiyor"}
        onbellek = self.derlenebilirlik_onbellegi.get(uri)
        if onbellek is not None and onbellek[0] == kod:
            return onbellek[1]
        sonuc = self._derlenebilirlik_hesapla(kod, _uri_dosya_yolu(uri))
        if "kullan" not in kod:
            self.derlenebilirlik_onbellegi[uri] = (kod, sonuc)
        return sonuc

    @staticmethod
    def _derlenebilirlik_reddi(durum, h, dosya_adi):
        sonuc = {"durum": durum, "neden": h.mesaj, "ipucu": h.ipucu, "satir": h.satir, "sutun": h.sutun}
        if h.dosya_adi not in (None, "<kod>", dosya_adi):
            sonuc["dosya"] = h.dosya_adi
        return sonuc

    def _derlenebilirlik_hesapla(self, kod, dosya_adi):
        satir_sayisi = kod.count("\n") + 1
        if satir_sayisi > self.DERLENEBILIRLIK_SATIR_SINIRI:
            return {"durum": "atlandi", "neden": f"Belge çok uzun ({satir_sayisi} satır); derlenebilirlik denetimi atlandı."}
        from petek.belirtec import kip_belirle
        try:
            kip, _ = kip_belirle(kod)
        except Exception:
            kip = None
        if kip == "sistem":
            return {"durum": "sistem", "neden": "Sistem kipi dosyası: petek derle sistem kipi arka ucunu kullanır."}
        from petek.c_arka_uc import c_uret_egitim_ayrintili
        from petek.tur_cikarimi import TurCikarimHatasi
        try:
            # Derleyici ön ucu stdout'a yazmamalı (JSON-RPC akışı); sunucu yanıtları kendi akışına yazar.
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                c_uret_egitim_ayrintili(kod, dosya_adi=dosya_adi)
        except TurCikarimHatasi as h:
            # Kesin hata ('[0] * 3' gibi): derleyicinin eksiği değil, program hatası; "yorumlayıcıda çalışır" denmez
            durum = "hatali" if getattr(h, "kesin", False) else "derlenemez"
            return self._derlenebilirlik_reddi(durum, h, dosya_adi)
        except PetekHatasi as h:
            return self._derlenebilirlik_reddi("hatali", h, dosya_adi)
        except RecursionError:
            return {"durum": "atlandi", "neden": "Program derlenebilirlik denetimi için çok derin iç içe."}
        except Exception as e:  # derleyici iç hatası: dil sunucusunu düşürmemeli
            return {"durum": "derlenemez", "neden": f"derleyici iç hatası: {ilk_harf_kucuk(istisna_turkce(e))}"}
        return {"durum": "derlenebilir"}

    def tani_yayinla(self, uri):
        kod = self.belgeler.get(uri, "")
        tanilar = []
        try:
            coz = SozcukCozumleyici(kod, dosya_adi=uri)
            belirtecler = coz.belirtecleri_al()
            ayr = SozdizimCozumleyici(belirtecler, dosya_adi=uri, kaynak_kod=kod)
            ast = _lsp_icin_ac(ayr.ayristir())
            self.ast_onbellegi[uri] = ast
        except PetekHatasi as yh:
            satir_0 = max(0, (yh.satir or 1) - 1)
            sutun_0 = max(0, (yh.sutun or 1) - 1)
            satirlar = kod.splitlines()
            satir_metni = satirlar[satir_0] if satir_0 < len(satirlar) else ""
            satir_uzunluk = len(satir_metni) if satir_0 < len(satirlar) else sutun_0 + 1
            bitis_sutun = max(sutun_0 + 1, satir_uzunluk)

            start_u16 = python_sutun_to_utf16(satir_metni, sutun_0)
            end_u16 = python_sutun_to_utf16(satir_metni, bitis_sutun)

            mesaj = yh.mesaj
            if yh.ipucu:
                mesaj = f"{mesaj} (İpucu: {yh.ipucu})"

            tanilar.append({
                "range": {
                    "start": {"line": satir_0, "character": start_u16},
                    "end": {"line": satir_0, "character": end_u16}
                },
                "severity": 1,
                "source": "petek",
                "message": mesaj
            })
            self.bildirim_gonder("textDocument/publishDiagnostics", {
                "uri": uri,
                "diagnostics": tanilar
            })
            return
        except Exception as e:
            tanilar.append({
                "range": {
                    "start": {"line": 0, "character": 0},
                    "end": {"line": 0, "character": 1}
                },
                "severity": 1,
                "source": "petek",
                "message": istisna_turkce(e)
            })
            self.bildirim_gonder("textDocument/publishDiagnostics", {
                "uri": uri,
                "diagnostics": tanilar
            })
            return

        if self.denetim_aktif:
            try:
                hatalar, notlar = denetle_kaynak(kod, dosya_adi=_uri_dosya_yolu(uri))
            except Exception as exc:
                sys.stderr.write(f"petek denetle istisnası: {istisna_turkce(exc)}\n")
                sys.stderr.flush()
                hatalar, notlar = [], []

            for hata in hatalar:
                mesaj = getattr(hata, "mesaj", str(hata))
                if getattr(hata, "ipucu", None):
                    mesaj = f"{mesaj} (İpucu: {hata.ipucu})"
                aralik = self._tani_araligi(kod, getattr(hata, "satir", None), getattr(hata, "sutun", None))
                tanilar.append({
                    "range": aralik,
                    "severity": 1,
                    "source": "petek denetle",
                    "message": mesaj
                })

            for not_ in notlar:
                mesaj = getattr(not_, "mesaj", str(not_))
                if getattr(not_, "ipucu", None):
                    mesaj = f"{mesaj} (İpucu: {not_.ipucu})"
                seviye = getattr(not_, "seviye", "not")
                severity = 2 if seviye == "uyarı" else 3
                aralik = self._tani_araligi(kod, getattr(not_, "satir", None), getattr(not_, "sutun", None))
                tanilar.append({
                    "range": aralik,
                    "severity": severity,
                    "source": "petek denetle",
                    "message": mesaj
                })

        self.bildirim_gonder("textDocument/publishDiagnostics", {
            "uri": uri,
            "diagnostics": tanilar
        })

    # -------------------------------------------------------------
    # Tamamlama (Completion)
    # -------------------------------------------------------------
    def textDocument_completion(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        line = position.get("line", 0)
        character = position.get("character", 0)

        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        satir_metni_tam = satirlar[line] if line < len(satirlar) else ""
        py_char = utf16_sutun_to_python(satir_metni_tam, character)
        satir_metni = satir_metni_tam[:py_char]

        # 1. Durum: nesne.onek (örn. 'cz.' veya 'cz.il')
        nokta_eslesme = re.search(r'([a-zA-Z0-9_\u00c0-\u024f]+)\.([a-zA-Z0-9_\u00c0-\u024f]*)$', satir_metni)
        if nokta_eslesme:
            nesne_adi = nokta_eslesme.group(1)
            onek = nokta_eslesme.group(2)
            return self._nokta_tamamla(uri, nesne_adi, onek)

        # 2. Durum: genel sembol öneki
        onek_eslesme = re.search(r'([a-zA-Z0-9_\u00c0-\u024f]+)$', satir_metni)
        onek = onek_eslesme.group(1) if onek_eslesme else ""
        return self._genel_tamamla(uri, onek, line)

    def _nokta_tamamla(self, uri, nesne_adi, onek):
        items = []
        gorulen = set()

        def filtrele(ad):
            if not onek:
                return True
            return turkce_kucuk(ad).startswith(turkce_kucuk(onek)) or ascii_katla(ad).startswith(ascii_katla(onek))

        kullan_modulleri = self._belge_kullan_modulleri(uri)
        hedef_modul = kullan_modulleri.get(nesne_adi)

        # Eğer nesne cizim modülü ise veya hedefi 'cizim'/'çizim' olan bir takma ad ise
        if nesne_adi in ("cizim", "çizim") or hedef_modul in ("cizim", "çizim"):
            for ad, (params, aciklama) in CIZIM_ISLEVLERI.items():
                if filtrele(ad) and ad not in gorulen:
                    gorulen.add(ad)
                    items.append({
                        "label": ad,
                        "kind": 3,  # Function
                        "detail": f"işlev {ad}({params})",
                        "documentation": {
                            "kind": "markdown",
                            "value": f"**Çizim İşlevi**\n\n{aciklama}"
                        }
                    })

        # 'kullan' ile yüklenen kovanın üyeleri ('_' ile başlayan iç adlar yalnız öyle yazılmaya başlanınca)
        for ad, uye in (self._kovan_uyeleri(uri, nesne_adi) or {}).items():
            if filtrele(ad) and ad not in gorulen and getattr(uye, "tur", None) != "modül" and (onek.startswith("_") or not ad.startswith("_")):
                gorulen.add(ad)
                items.append(self._kovan_uyesi_onerisi(ad, uye))

        # Belgedeki kalıpların metotları ve alanları (kalıp adı veya örnek değişkeni üzerinden)
        kaliplar = self._belge_kaliplari(uri)
        kalip_ornekleri = self._belge_kalip_ornekleri(uri, kaliplar)
        hedef_kalip = kalip_ornekleri.get(nesne_adi)
        for kalip in kaliplar:
            if kalip.ad == nesne_adi or hedef_modul == kalip.ad or hedef_kalip == kalip.ad:
                for metot in getattr(kalip, "metotlar", []):
                    if filtrele(metot.ad) and metot.ad not in gorulen:
                        gorulen.add(metot.ad)
                        items.append({
                            "label": metot.ad,
                            "kind": 2,  # Method
                            "detail": f"metot {metot.ad}({', '.join(metot.parametreler)})"
                        })
                for alan in getattr(kalip, "alanlar", []):
                    bilgi = self._kalip_alan_bilgisi(alan)
                    if bilgi is not None:
                        a_ad, _, _ = bilgi
                        if filtrele(a_ad) and a_ad not in gorulen:
                            gorulen.add(a_ad)
                            items.append({
                                "label": a_ad,
                                "kind": 5,  # Field
                                "detail": f"alan {a_ad}"
                            })

        return {"isIncomplete": False, "items": items}

    def _genel_tamamla(self, uri, onek, line=None):
        items = []
        gorulen = set()

        def filtrele(ad):
            if not onek:
                return True
            return turkce_kucuk(ad).startswith(turkce_kucuk(onek)) or ascii_katla(ad).startswith(ascii_katla(onek))

        # 0. İmlecin bulunduğu işlevin parametreleri ve değişkenleri
        for ad, (deg, fn) in (self._yerel_tanimlar(uri, line).items() if line is not None else ()):
            if filtrele(ad) and ad not in gorulen:
                gorulen.add(ad)
                islev = isinstance(deg, IslevTanimDugumu)
                sabit = not islev and deg.sabit
                items.append({
                    "label": ad,
                    "kind": 3 if islev else 21 if sabit else 6,
                    "detail": f"işlev ({', '.join(deg.parametreler)})" if islev else "parametre" if fn is not None else "sabit" if sabit else "değişken"
                })

        # 1. Belge içi işlevler
        for islev in self._belge_islevleri(uri):
            if filtrele(islev.ad) and islev.ad not in gorulen:
                gorulen.add(islev.ad)
                items.append({
                    "label": islev.ad,
                    "kind": 3,  # Function
                    "detail": f"işlev ({', '.join(islev.parametreler)})"
                })

        # 2. Belge içi kalıplar
        for kalip in self._belge_kaliplari(uri):
            if filtrele(kalip.ad) and kalip.ad not in gorulen:
                gorulen.add(kalip.ad)
                items.append({
                    "label": kalip.ad,
                    "kind": 7,  # Class
                    "detail": f"kalıp {kalip.ad}"
                })

        # 3. Belge içi değişkenler ve sabitler
        for deg in self._belge_degiskenleri(uri):
            if filtrele(deg.ad) and deg.ad not in gorulen:
                gorulen.add(deg.ad)
                kind = 21 if deg.sabit else 6  # Constant vs Variable
                items.append({
                    "label": deg.ad,
                    "kind": kind,
                    "detail": "sabit" if deg.sabit else "değişken"
                })

        # 4. Belge içi içe aktarma modül / takma adları
        for takma, hedef in self._belge_kullan_modulleri(uri).items():
            if filtrele(takma) and takma not in gorulen:
                gorulen.add(takma)
                items.append({
                    "label": takma,
                    "kind": 9,  # Module
                    "detail": f"modül ({hedef})"
                })
        for ad, uye in self._kullan_sembolleri(uri).items():
            if filtrele(ad) and ad not in gorulen and getattr(uye, "tur", None) != "modül" and (onek.startswith("_") or not ad.startswith("_")):
                gorulen.add(ad)
                items.append(self._kovan_uyesi_onerisi(ad, uye))

        # 5. Yerleşik işlevler ve sabitler
        ortam = varsayilan_ortami_olustur()
        for ad, val in ortam.items():
            if filtrele(ad) and ad not in gorulen:
                gorulen.add(ad)
                if callable(val):
                    p_bilgi = YERLESIK_PARAMETRELERI.get(ad) or YERLESIK_PARAMETRELERI.get(ascii_katla(ad))
                    imza = f"işlev ({self._format_params(p_bilgi)})" if p_bilgi else "işlev"
                    items.append({
                        "label": ad,
                        "kind": 3,
                        "detail": imza
                    })
                else:
                    items.append({
                        "label": ad,
                        "kind": 21,
                        "detail": f"sabit {ad}"
                    })

        # 6. Anahtar kelimeler ('son' ayrılmış ama artık yazılmaz: önerilmez) ve bağlamda tanınan sözcükler
        for kw in [*ANAHTAR_KELIMELER.keys(), *BAGLAMSAL_KELIMELER]:
            if kw == "son":
                continue
            if filtrele(kw) and kw not in gorulen:
                gorulen.add(kw)
                items.append({
                    "label": kw,
                    "kind": 14,  # Keyword
                    "detail": "anahtar kelime"
                })

        return {"isIncomplete": False, "items": items}

    # -------------------------------------------------------------
    # Üzerine Gelme Bilgisi (Hover)
    # -------------------------------------------------------------
    def textDocument_hover(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        line = position.get("line", 0)
        character = position.get("character", 0)

        kelime = self._kelime_al(uri, line, character)
        if not kelime:
            return None

        ek_turu = self._cagri_sonu_ek_turu(uri, line, character)
        if ek_turu == "engelli":
            md = (
                f"```petek\nçağrı(){kelime}(koşul)\n```\n\n"
                "**Çağrı Engelleme Eki (`)ma` / `)me`)**\n\n"
                "Önce `koşul` değerlendirilir. Koşul doğruysa çağrı (alıcı ve argümanlar dahil) "
                "kısa devreyle atlanır ve `boş` döner; yanlışsa çağrı olağan biçimde çalışır."
            )
            return {"contents": {"kind": "markdown", "value": md}}
        if ek_turu == "akis":
            md = (
                f"```petek\nalıcı.işlev(...){kelime}\nişlev(x, ...){kelime}\n```\n\n"
                "**Yan Etki / Akış Sürdürme Eki (`)ıp` / `)ip` / `)up` / `)üp`)**\n\n"
                "Çağrının alıcısı veya ilk konumsal argümanı bir kez hesaplanır, çağrı çalıştırılır, "
                "dönüş değeri atılır ve o ilk değer geri döndürülür."
            )
            return {"contents": {"kind": "markdown", "value": md}}
        if ek_turu == "zincir":
            md = (
                f"```petek\nçağrı(){kelime}(işleyici)\n```\n\n"
                "**Boş-Olmayan Sonuç Zincirleme Eki (`)ince(...)`)**\n\n"
                "Önce iç çağrı çalışır. Sonuç `boş` ise `işleyici` hiç değerlendirilmeden `boş` döner; "
                "`boş` değilse `işleyici(sonuç)` çağrılıp sonucu üretilir."
            )
            return {"contents": {"kind": "markdown", "value": md}}

        # 0. Nokta erişimli üye bilgisi (ör. k.ad, k.rapor, bu.ad, Kovan.rapor)
        alici = self._nokta_alicisi_al(uri, line, character)
        if alici:
            hedef_kalip = self._alici_kalibini_bul(uri, alici, line)
            if hedef_kalip is not None:
                for m in getattr(hedef_kalip, "metotlar", []):
                    if m.ad == kelime or ascii_katla(m.ad) == ascii_katla(kelime):
                        imza = self._islev_imza_metni(m)
                        md = f"```petek\nişlev {hedef_kalip.ad}.{m.ad}({imza})\n```\n\n*`{hedef_kalip.ad}` kalıbının metodu.*"
                        return {"contents": {"kind": "markdown", "value": md}}
                for alan in getattr(hedef_kalip, "alanlar", []):
                    bilgi = self._kalip_alan_bilgisi(alan)
                    if bilgi and (bilgi[0] == kelime or ascii_katla(bilgi[0]) == ascii_katla(kelime)):
                        md = f"```petek\nalan {hedef_kalip.ad}.{bilgi[0]}\n```\n\n*`{hedef_kalip.ad}` kalıbının alanı.*"
                        return {"contents": {"kind": "markdown", "value": md}}
            uye = (self._kovan_uyeleri(uri, alici) or {}).get(kelime)
            if uye is not None:
                return {"contents": {"kind": "markdown", "value": self._kovan_uyesi_aciklamasi(f"{alici}.{kelime}", uye)}}

        # 1. Belge içi işlev (imlecin yerinde görünen yerel ad üst düzeydekini örter)
        satirlar = self.belgeler.get(uri, "").splitlines()
        yerel, en_yakin_fn = self._yerel_tanimlar(uri, line).get(kelime, (None, None))
        islev = self._belge_islev_bul(uri, kelime, line)
        if islev is not None:
            imza = self._islev_imza_metni(islev)
            donus = f" {islev.donus_turu.metin()} döndürür" if getattr(islev, "donus_turu", None) else ""
            belge_yorumu = self._ust_yorum_al(satirlar, getattr(islev, "satir", 0))
            ek = f"\n\n{belge_yorumu}" if belge_yorumu else "\n\n*Belge içi işlev tanımı.*"
            md = f"```petek\nişlev {islev.ad}({imza}){donus}\n```{ek}"
            return {"contents": {"kind": "markdown", "value": md}}

        # 2. Belge içi kalıp
        kalip = self._belge_kalip_bul(uri, kelime) if yerel is None else None
        if kalip is not None:
            alanlar = []
            for a in getattr(kalip, "alanlar", []):
                b = self._kalip_alan_bilgisi(a)
                if b:
                    alanlar.append(b[0])
            metotlar = [m.ad for m in getattr(kalip, "metotlar", [])]
            a_str = f"\n- **Alanlar:** {', '.join(alanlar)}" if alanlar else ""
            m_str = f"\n- **Metotlar:** {', '.join(metotlar)}" if metotlar else ""
            belge_yorumu = self._ust_yorum_al(satirlar, getattr(kalip, "satir", 0))
            ek = f"\n\n{belge_yorumu}" if belge_yorumu else "\n\n*Belge içi kalıp tanımı.*"
            md = f"```petek\nkalıp {kalip.ad}\n```{ek}{a_str}{m_str}"
            return {"contents": {"kind": "markdown", "value": md}}

        # 2b. Çevreleyen işlevin parametresi ya da değişkeni
        if en_yakin_fn is not None:
            p_turler = getattr(en_yakin_fn, "parametre_turleri", None) or {}
            t_ek = ""
            if kelime in p_turler and p_turler[kelime] is not None:
                t_ek = f": {p_turler[kelime].metin()}" if hasattr(p_turler[kelime], "metin") else f": {p_turler[kelime]}"
            md = f"```petek\n(parametre) {kelime}{t_ek}\n```\n\n*`{en_yakin_fn.ad}` işlevinin parametresi.*"
            return {"contents": {"kind": "markdown", "value": md}}

        # 3. Belge içi değişken / sabit
        deg = yerel or self._belge_degisken_bul(uri, kelime)
        if deg is not None:
            tur = "sabit" if deg.sabit else "değişken"
            tur_notu = ""
            if getattr(deg, "tur", None) is not None and hasattr(deg.tur, "metin"):
                tur_notu = f": {deg.tur.metin()}"
            else:
                kalip_adlari = {d.ad for d in self._belge_ast_al(uri) if isinstance(d, KalipTanimDugumu)}
                tahmin = self._ifade_tur_tahmini(getattr(deg, "deger", None), kalip_adlari)
                if tahmin:
                    tur_notu = f": {tahmin}"
            md = f"```petek\n{tur} {deg.ad}{tur_notu}\n```\n\n*Belge içi {tur} tanımı.*"
            return {"contents": {"kind": "markdown", "value": md}}

        # 4. Belge içi içe aktarma takma adı
        moduller = self._belge_kullan_modulleri(uri)
        if kelime in moduller:
            hedef = moduller[kelime]
            md = f"```petek\nkullan \"{hedef}\" {kelime} olarak\n```\n\n*İçe aktarılan modül.*"
            return {"contents": {"kind": "markdown", "value": md}}
        uye = self._kullan_sembolleri(uri).get(kelime)
        if uye is not None:
            return {"contents": {"kind": "markdown", "value": self._kovan_uyesi_aciklamasi(kelime, uye)}}

        # 5. Yerleşik işlev veya sabit
        ortam = varsayilan_ortami_olustur()
        val_bulundu = False
        val = None
        if kelime in ortam:
            val = ortam[kelime]
            val_bulundu = True
        else:
            ascii_ad = ascii_katla(kelime)
            if ascii_ad in ortam:
                val = ortam[ascii_ad]
                val_bulundu = True
        if val_bulundu:
            if callable(val):
                p_bilgi = YERLESIK_PARAMETRELERI.get(kelime) or YERLESIK_PARAMETRELERI.get(ascii_katla(kelime))
                imza = self._format_params(p_bilgi) if p_bilgi else "..."
                doc = (getattr(val, "__doc__", "") or "").strip()
                md = f"```petek\nişlev {kelime}({imza})\n```\n\n**Yerleşik Petek İşlevi**"
                if doc:
                    md += f"\n\n{doc}"
                return {"contents": {"kind": "markdown", "value": md}}
            else:
                md = f"```petek\nsabit {kelime}\n```\n\n**Yerleşik Petek Sabiti**"
                return {"contents": {"kind": "markdown", "value": md}}

        # 6. Arı çizim modülü işlevi
        if kelime in CIZIM_ISLEVLERI:
            params_str, aciklama = CIZIM_ISLEVLERI[kelime]
            md = f"```petek\nişlev {kelime}({params_str})\n```\n\n**Arı Çizim İşlevi**\n\n{aciklama}"
            return {"contents": {"kind": "markdown", "value": md}}

        # 7. Anahtar kelime
        for baglamsal, md in BAGLAMSAL_KELIMELER.items():
            if ascii_katla(baglamsal) == ascii_katla(kelime):
                return {"contents": {"kind": "markdown", "value": md}}
        if kelime in ANAHTAR_KELIMELER or ascii_katla(kelime) in ANAHTAR_KELIMELER:
            md = f"```petek\n(anahtar kelime) {kelime}\n```\n\n*Petek dili anahtar kelimesi.*"
            return {"contents": {"kind": "markdown", "value": md}}

        # 8. Ortaklık çağrısı (<ad>_daş / _deş / _taş / _teş)
        kok = ortaklik_koku(kelime)
        if kok is not None:
            if alici:
                hedef_kalip = self._alici_kalibini_bul(uri, alici, line)
                if hedef_kalip is not None:
                    for alan in getattr(hedef_kalip, "alanlar", []):
                        bilgi = self._kalip_alan_bilgisi(alan)
                        if bilgi and bilgi[0] == kok:
                            md = (
                                f"```petek\n{alici}.{kelime}(diğer, ...) mantık döndürür\n```\n\n"
                                f"**Kalıp Alanı Ortaklık Çağrısı (`{hedef_kalip.ad}.{kok}`)**\n\n"
                                f"`{alici}.{kok}` alanını diğer nesnelerin `.{kok}` alanıyla "
                                f"soldan sağa kısa devreyle karşılaştırır (`==`)."
                            )
                            return {"contents": {"kind": "markdown", "value": md}}
            kok_islev = self._belge_islev_bul(uri, kok)
            if kok_islev is not None:
                imza = self._islev_imza_metni(kok_islev)
                md = (
                    f"```petek\n{kelime}(a, b, ...) mantık döndürür\n```\n\n"
                    f"**Ölçüt Ortaklık Çağrısı (`{kok_islev.ad}({imza})`)**\n\n"
                    f"Her aday için `{kok_islev.ad}(aday, ...)` sonucunu soldan sağa kısa devreyle "
                    f"karşılaştırır; hepsi eşitse `doğru`, aksi hâlde `yanlış` döner."
                )
                return {"contents": {"kind": "markdown", "value": md}}
            kok_deg = self._belge_degisken_bul(uri, kok)
            if kok_deg is not None:
                md = (
                    f"```petek\n{kelime}(a, b, ...) mantık döndürür\n```\n\n"
                    f"**Ölçüt Ortaklık Çağrısı (`{kok_deg.ad}`)**\n\n"
                    f"Her aday için `{kok_deg.ad}(aday, ...)` sonucunu soldan sağa kısa devreyle "
                    f"karşılaştırır; hepsi eşitse `doğru`, aksi hâlde `yanlış` döner."
                )
                return {"contents": {"kind": "markdown", "value": md}}
            kok_val = ortam.get(kok) if kok in ortam else ortam.get(ascii_katla(kok))
            if kok_val is not None and callable(kok_val):
                p_bilgi = YERLESIK_PARAMETRELERI.get(kok) or YERLESIK_PARAMETRELERI.get(ascii_katla(kok))
                imza = self._format_params(p_bilgi) if p_bilgi else "..."
                md = (
                    f"```petek\n{kelime}(a, b, ...) mantık döndürür\n```\n\n"
                    f"**Ölçüt Ortaklık Çağrısı (`{kok}({imza})`)**\n\n"
                    f"Her aday için yerleşik `{kok}` sonucunu soldan sağa kısa devreyle "
                    f"karşılaştırır; hepsi eşitse `doğru`, aksi hâlde `yanlış` döner."
                )
                return {"contents": {"kind": "markdown", "value": md}}

        return None

    # -------------------------------------------------------------
    # Belge Sembolleri (Document Symbols)
    # -------------------------------------------------------------
    def textDocument_documentSymbol(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        ast = self.ast_onbellegi.get(uri)

        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()

        if ast is None:
            try:
                coz = SozcukCozumleyici(kod, dosya_adi=uri)
                ayr = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=uri, kaynak_kod=kod)
                ast = _lsp_icin_ac(ayr.ayristir())
            except Exception:
                ast = None

        deyimler = ast.deyimler if hasattr(ast, "deyimler") else (ast if isinstance(ast, list) else [])
        if not deyimler:
            return []

        def _aralik_yap(satir_0, ad, sutun_0):
            satir_metni = satirlar[satir_0] if satir_0 < len(satirlar) else ""
            py_start, py_end = _ad_konumu_bul(satir_metni, ad, sutun_0)
            u16_start = python_sutun_to_utf16(satir_metni, py_start)
            u16_end = python_sutun_to_utf16(satir_metni, py_end)
            return {
                "start": {"line": satir_0, "character": u16_start},
                "end": {"line": satir_0, "character": u16_end}
            }

        semboller = []
        for dugum in deyimler:
            if isinstance(dugum, IslevTanimDugumu):
                satir_0 = max(0, (dugum.satir or 1) - 1)
                sutun_0 = max(0, (dugum.sutun or 1) - 1)
                ad = dugum.ad
                aralik = _aralik_yap(satir_0, ad, sutun_0)
                semboller.append({
                    "name": ad,
                    "detail": f"işlev ({', '.join(dugum.parametreler)})",
                    "kind": 12,  # Function
                    "range": aralik,
                    "selectionRange": aralik
                })
            elif isinstance(dugum, KalipTanimDugumu):
                satir_0 = max(0, (dugum.satir or 1) - 1)
                sutun_0 = max(0, (dugum.sutun or 1) - 1)
                ad = dugum.ad
                kalip_aralik = _aralik_yap(satir_0, ad, sutun_0)
                cocuklar = []
                for metot in getattr(dugum, "metotlar", []):
                    if isinstance(metot, IslevTanimDugumu):
                        m_satir = max(0, (metot.satir or 1) - 1)
                        m_sutun = max(0, (metot.sutun or 1) - 1)
                        m_aralik = _aralik_yap(m_satir, metot.ad, m_sutun)
                        cocuklar.append({
                            "name": metot.ad,
                            "detail": f"metot ({', '.join(metot.parametreler)})",
                            "kind": 6,  # Method
                            "range": m_aralik,
                            "selectionRange": m_aralik
                        })
                for alan in getattr(dugum, "alanlar", []):
                    bilgi = self._kalip_alan_bilgisi(alan)
                    if bilgi is not None:
                        a_ad, a_sat, a_sut = bilgi
                        a_satir = max(0, (a_sat or 1) - 1)
                        a_sutun = max(0, (a_sut or 1) - 1)
                        a_aralik = _aralik_yap(a_satir, a_ad, a_sutun)
                        cocuklar.append({
                            "name": a_ad,
                            "detail": "alan",
                            "kind": 8,  # Field
                            "range": a_aralik,
                            "selectionRange": a_aralik
                        })
                kalip_sembol = {
                    "name": ad,
                    "detail": f"kalıp ({len(cocuklar)} üye)",
                    "kind": 5,  # Class
                    "range": kalip_aralik,
                    "selectionRange": kalip_aralik
                }
                if cocuklar:
                    kalip_sembol["children"] = cocuklar
                semboller.append(kalip_sembol)
            elif isinstance(dugum, DegiskenTanimDugumu):
                satir_0 = max(0, (dugum.satir or 1) - 1)
                sutun_0 = max(0, (dugum.sutun or 1) - 1)
                ad = dugum.ad
                tur = "sabit" if dugum.sabit else "değişken"
                kind = 14 if dugum.sabit else 13  # Constant vs Variable
                aralik = _aralik_yap(satir_0, ad, sutun_0)
                semboller.append({
                    "name": ad,
                    "detail": tur,
                    "kind": kind,
                    "range": aralik,
                    "selectionRange": aralik
                })
            elif isinstance(dugum, AtamaDugumu) and isinstance(dugum.hedef, DegiskenDugumu) and dugum.islec == "=":
                ad = dugum.hedef.ad
                if not any(s["name"] == ad for s in semboller):
                    satir_0 = max(0, (dugum.hedef.satir or dugum.satir or 1) - 1)
                    sutun_0 = max(0, (dugum.hedef.sutun or dugum.sutun or 1) - 1)
                    aralik = _aralik_yap(satir_0, ad, sutun_0)
                    semboller.append({
                        "name": ad,
                        "detail": "değişken",
                        "kind": 13,  # Variable
                        "range": aralik,
                        "selectionRange": aralik
                    })
            elif isinstance(dugum, KullanDugumu):
                satir_0 = max(0, (dugum.satir or 1) - 1)
                sutun_0 = max(0, (dugum.sutun or 1) - 1)
                hedef_str = dugum.hedef.deger if isinstance(dugum.hedef, MetinDugumu) else (
                    dugum.hedef.ad if isinstance(dugum.hedef, DegiskenDugumu) else str(dugum.hedef)
                )
                ad = dugum.takma_ad or hedef_str
                aralik = _aralik_yap(satir_0, ad, sutun_0)
                semboller.append({
                    "name": ad,
                    "detail": f"kullan {hedef_str}",
                    "kind": 2,  # Module
                    "range": aralik,
                    "selectionRange": aralik
                })

        return semboller

    # -------------------------------------------------------------
    # Yardımcı Yöntemler (AST ve Metin Analizi)
    # -------------------------------------------------------------
    def _format_params(self, p_bilgi):
        if not p_bilgi:
            return ""
        parcalar = []
        for p_ad, p_varsayilan in p_bilgi:
            if p_varsayilan is _VARSAYILAN_YOK:
                parcalar.append(p_ad)
            elif p_varsayilan is _VERILMEDI:
                parcalar.append(f"[{p_ad}]")
            elif p_varsayilan is None:
                parcalar.append(f"{p_ad}=boş")
            elif isinstance(p_varsayilan, bool):
                parcalar.append(f"{p_ad}={'doğru' if p_varsayilan else 'yanlış'}")
            elif isinstance(p_varsayilan, str):
                parcalar.append(f"{p_ad}='{p_varsayilan}'")
            else:
                parcalar.append(f"{p_ad}={p_varsayilan}")
        return ", ".join(parcalar)

    def _kelime_araligi_al(self, uri, line, utf16_character):
        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        if line < 0 or line >= len(satirlar):
            return "", "", -1, -1
        satir = satirlar[line]
        character = utf16_sutun_to_python(satir, utf16_character)
        p = r"[a-zA-Z0-9_\u00c0-\u024f]"
        if character >= len(satir):
            character = len(satir) - 1
        if character < 0:
            return satir, "", -1, -1
        if not re.match(p, satir[character]):
            if character > 0 and re.match(p, satir[character - 1]):
                character -= 1
            else:
                return satir, "", -1, -1
        baslangic = character
        while baslangic > 0 and re.match(p, satir[baslangic - 1]):
            baslangic -= 1
        bitis = character
        while bitis < len(satir) and re.match(p, satir[bitis]):
            bitis += 1
        return satir, satir[baslangic:bitis], baslangic, bitis

    _AKIS_EKLER = ("ıp", "ip", "up", "üp", "yıp", "yip", "yup", "yüp")
    _ZINCIR_EKLER = ("ınca", "ince", "unca", "ünce", "yınca", "yince", "yunca", "yünce", "inca", "yinca", "yunca")

    def _cagri_sonu_ek_turu(self, uri, line, utf16_character):
        satir, kelime, bas, bit = self._kelime_araligi_al(uri, line, utf16_character)
        if bas <= 0 or satir[bas - 1] != ")":
            return None
        if kelime in ("ma", "me") and bit < len(satir) and satir[bit] == "(":
            return "engelli"
        if kelime in self._ZINCIR_EKLER and bit < len(satir) and satir[bit] == "(":
            return "zincir"
        if kelime in self._AKIS_EKLER and (bit >= len(satir) or satir[bit] != "("):
            return "akis"
        return None

    def _engelli_cagri_ek_konumu_mu(self, uri, line, utf16_character):
        return self._cagri_sonu_ek_turu(uri, line, utf16_character) is not None

    def _kelime_al(self, uri, line, utf16_character):
        _, kelime, _, _ = self._kelime_araligi_al(uri, line, utf16_character)
        return kelime

    def _belge_ast_al(self, uri):
        ast = self.ast_onbellegi.get(uri)
        if ast is None:
            kod = self.belgeler.get(uri, "")
            try:
                coz = SozcukCozumleyici(kod, dosya_adi=uri)
                ayr = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=uri, kaynak_kod=kod)
                ast = _lsp_icin_ac(ayr.ayristir())
            except Exception:
                ast = None
        if hasattr(ast, "deyimler"):
            return ast.deyimler
        elif isinstance(ast, list):
            return ast
        return []

    def _belge_islevleri(self, uri):
        ast = self._belge_ast_al(uri)
        islevler = [d for d in ast if isinstance(d, IslevTanimDugumu)]
        if not islevler:
            kod = self.belgeler.get(uri, "")
            for m in re.finditer(r'(?:işlev|fonksiyon|görev|eylem|işlem)\s+([a-zA-Z0-9_\u00c0-\u024f]+)\s*\(([^)]*)\)', kod):
                ad = m.group(1)
                params = [p.strip() for p in m.group(2).split(",") if p.strip()]
                islevler.append(IslevTanimDugumu(ad, params, []))
        return islevler

    def _belge_kaliplari(self, uri):
        ast = self._belge_ast_al(uri)
        kaliplar = [d for d in ast if isinstance(d, KalipTanimDugumu)]
        if not kaliplar:
            kod = self.belgeler.get(uri, "")
            for m in re.finditer(r'(?:kalıp|hücre)\s+([a-zA-Z0-9_\u00c0-\u024f]+)', kod):
                ad = m.group(1)
                kaliplar.append(KalipTanimDugumu(ad, [], []))
        return kaliplar

    @staticmethod
    def _kalip_alan_bilgisi(alan):
        if isinstance(alan, DegiskenTanimDugumu):
            return alan.ad, alan.satir, alan.sutun
        if isinstance(alan, AtamaDugumu) and isinstance(alan.hedef, DegiskenDugumu):
            return alan.hedef.ad, (alan.hedef.satir or alan.satir), (alan.hedef.sutun or alan.sutun)
        if isinstance(alan, IfadeDeyimiDugumu) and isinstance(alan.ifade, DegiskenDugumu):
            return alan.ifade.ad, (alan.ifade.satir or alan.satir), (alan.ifade.sutun or alan.sutun)
        if isinstance(alan, DegiskenDugumu):
            return alan.ad, alan.satir, alan.sutun
        return None

    def _belge_kalip_ornekleri(self, uri, kaliplar=None):
        """'k = Kovan(...)' veya 'değişken k = Kovan(...)' eşlemelerini {k: 'Kovan'} olarak döndürür."""
        if kaliplar is None:
            kaliplar = self._belge_kaliplari(uri)
        kalip_adlari = {k.ad for k in kaliplar}
        if not kalip_adlari:
            return {}
        ornekler = {}
        ast = self._belge_ast_al(uri)
        for d in ast:
            if isinstance(d, DegiskenTanimDugumu) and isinstance(d.deger, IslevCagrisiDugumu) and isinstance(d.deger.hedef, DegiskenDugumu):
                if d.deger.hedef.ad in kalip_adlari:
                    ornekler[d.ad] = d.deger.hedef.ad
            elif isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu) and d.islec == "=":
                if isinstance(d.deger, IslevCagrisiDugumu) and isinstance(d.deger.hedef, DegiskenDugumu):
                    if d.deger.hedef.ad in kalip_adlari:
                        ornekler[d.hedef.ad] = d.deger.hedef.ad
        for d, _, _ in self._butun_deyimler(ast):
            if isinstance(d, SuresinceDugumu) and isinstance(d.kaynak, IslevCagrisiDugumu) and isinstance(d.kaynak.hedef, DegiskenDugumu):
                if d.kaynak.hedef.ad in kalip_adlari:
                    ornekler.setdefault(d.ad, d.kaynak.hedef.ad)
        kod = self.belgeler.get(uri, "")
        for m in re.finditer(r'(?:^|\n)\s*(?:değişken\s+|sabit\s+)?([a-zA-Z_\u00c0-\u024f][a-zA-Z0-9_\u00c0-\u024f]*)\s*=\s*([a-zA-Z_\u00c0-\u024f][a-zA-Z0-9_\u00c0-\u024f]*)\s*\(', kod):
            if m.group(2) in kalip_adlari and m.group(1) not in ornekler:
                ornekler[m.group(1)] = m.group(2)
        return ornekler

    @staticmethod
    def _govde_tanimlari(deyimler):
        """Gövdenin (program ya da işlev) değer verdiği adlar: {ad: DegiskenTanimDugumu}. Bloklar kapsam açmaz: içlerinde
        bağlananlar ve döngü değişkenleri de gövdenindir; 'yakala h' ve 'süresince k' adları bloğa yereldir, burada yoktur."""
        tanimlar = {}
        for d, _, yakalar in govde_deyimleri(deyimler):
            if isinstance(d, DegiskenTanimDugumu):
                yeni = [d]
            elif isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu) and d.islec == "=":
                h = d.hedef
                yeni = [DegiskenTanimDugumu(h.ad, d.deger, sabit=False, satir=h.satir or d.satir, sutun=h.sutun or d.sutun)]
            elif isinstance(d, (IcinDugumu, HerDugumu)):
                yeni = [DegiskenTanimDugumu(ad, None, sabit=False, satir=d.satir, sutun=d.sutun)
                        for ad in (d.degisken_adi, getattr(d, "degisken_adi2", None)) if ad and not gizli_ad_mi(ad)]
            else:
                continue
            for t in yeni:
                if t.ad not in yakalar:
                    tanimlar.setdefault(t.ad, t)
        return tanimlar

    @classmethod
    def _butun_deyimler(cls, deyimler):
        """Programın ve işlevlerinin (metotlar ve iç işlevler dahil) bütün deyimleri: govde_deyimleri'nin üçlüleri."""
        for uclu in govde_deyimleri(deyimler):
            yield uclu
            d = uclu[0]
            for fn in getattr(d, "metotlar", ()) if isinstance(d, KalipTanimDugumu) else (d,) if isinstance(d, IslevTanimDugumu) else ():
                yield from cls._butun_deyimler(fn.govde)

    def _yerel_tanimlar(self, uri, line):
        """line satırında görünen, üst düzeyde olmayan adlar: {ad: (tanım, parametresi olduğu işlev ya da None)}. Kapsayan
        işlevlerin parametreleri, değişkenleri ve iç işlevleri ile içinde bulunulan 'yakala h' ve 'süresince k' bloklarının adları. İşlevde
        'x = 5' dışta bağlı bir x'i değiştirir: öyle ad yerel sayılmaz."""
        satirlar = self.belgeler.get(uri, "").splitlines()
        ust_duzey = self._belge_ast_al(uri)

        def kapsar_mi(satir):
            return bool(satir) and self._blok_satiri_icerir_mi(satirlar, satir - 1, line)

        def blok_adlari(deyimler):
            for d, _, _ in govde_deyimleri(deyimler):
                ad, satir, sutun = ((d.hata_degiskeni, d.hata_satir, d.hata_sutun) if isinstance(d, DeneDugumu)
                                    else (d.ad, d.satir, d.sutun) if isinstance(d, SuresinceDugumu) else (None, None, None))
                if ad and kapsar_mi(satir):
                    deger = d.kaynak if isinstance(d, SuresinceDugumu) else None
                    yerel[ad] = DegiskenTanimDugumu(ad, deger, sabit=False, satir=satir, sutun=sutun), None

        yerel = {}
        blok_adlari(ust_duzey)
        disarida = {d.ad for d in ust_duzey if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu))} | set(self._govde_tanimlari(ust_duzey))
        fn = self._satir_icindeki_islev(uri, line)
        while fn is not None:
            for ad, tanim in self._govde_tanimlari(fn.govde).items():
                if ad not in disarida or any(d is tanim for d, _, _ in govde_deyimleri(fn.govde)):  # ikincisi: 'değişken x = …'
                    yerel[ad] = tanim, None
            yerel.update((d.ad, (d, None)) for d, _, _ in govde_deyimleri(fn.govde) if isinstance(d, IslevTanimDugumu))
            yerel.update((p, (DegiskenTanimDugumu(p, None, sabit=False, satir=fn.satir, sutun=fn.sutun), fn))
                         for p in fn.parametreler if p not in ("bu", "kendisi"))
            blok_adlari(fn.govde)
            disarida |= set(yerel)
            fn = next((d for d, _, _ in govde_deyimleri(fn.govde) if isinstance(d, IslevTanimDugumu) and d is not fn and kapsar_mi(d.satir)), None)
        return yerel

    def _kullan_sembolleri(self, uri):
        """Belgenin 'kullan' satırlarının getirdiği adlar: {ad: Sembol}. Kovanlar çalıştırılmadan, denetleyicinin okuduğu gibi
        okunur; dosyaları değişmedikçe yeniden okunmaz."""
        kullanlar = [d for d, _, _ in govde_deyimleri(self._belge_ast_al(uri)) if isinstance(d, KullanDugumu)]
        if not kullanlar:
            return {}

        def damga(yol):
            try:
                bilgi = os.stat(yol)
                return bilgi.st_mtime_ns, bilgi.st_size
            except OSError:
                return None

        anahtar = [(getattr(d.hedef, "deger", None) or getattr(d.hedef, "ad", None), d.takma_ad) for d in kullanlar]
        onceki = self.kullan_onbellegi.get(uri)
        if onceki and onceki[0] == anahtar and all(damga(yol) == eski for yol, eski in onceki[1].items()):
            return onceki[2]
        semboller, dosya = {}, _uri_dosya_yolu(uri)
        denetleyici = Denetleyici(dosya_adi=dosya)
        if dosya and os.path.isfile(dosya):
            denetleyici._kovan_yigini.append(os.path.realpath(dosya))
        try:
            for d in kullanlar:
                semboller.update(denetleyici._kullan_adlari(d, dosya, frozenset()))
        except Exception as exc:
            sys.stderr.write(f"petek kovan okuma istisnası: {istisna_turkce(exc)}\n")
            return semboller
        finally:
            denetleyici._kovan_yigini.clear()
        okunan = {uyeler.yol: damga(uyeler.yol) for uyeler in denetleyici._kovanlar.values() if uyeler.yol}
        if len({hedef for hedef, _ in anahtar} - {"cizim", "çizim"}) <= len(okunan):  # bulunamayan kovan her istekte yeniden aranır
            self.kullan_onbellegi[uri] = anahtar, okunan, semboller
        return semboller

    def _kovan_uyeleri(self, uri, ad):
        """'ad' bir kovanın adıysa (kullan "…" ad olarak) kovanın üyeleri ({ad: Sembol}); değilse None. 'cizim' ayrıca ele alınır."""
        uyeler = getattr(self._kullan_sembolleri(uri).get(ad), "modul_uyeleri", None)
        return uyeler if getattr(uyeler, "yol", None) else None

    def _kovan_uyesi_onerisi(self, ad, uye):
        if isinstance(uye, IslevSembolu):
            return {"label": ad, "kind": 3, "detail": f"işlev ({self._islev_imza_metni(uye)})"}
        if isinstance(uye, KalipSembolu):
            return {"label": ad, "kind": 7, "detail": f"kalıp {ad}"}
        if getattr(uye, "sabit", False):
            return {"label": ad, "kind": 21, "detail": "sabit"}
        return {"label": ad, "kind": 6, "detail": "değişken"}

    def _kovan_uyesi_aciklamasi(self, ad, uye):
        yorum, kovan = None, getattr(uye, "kovan", None)
        if isinstance(uye, IslevSembolu):
            donus = f" {uye.donus_turu.metin()} döndürür" if getattr(uye, "donus_turu", None) else ""
            baslik = f"işlev {ad}({self._islev_imza_metni(uye)}){donus}"
            if kovan is not None and kovan.yol:
                try:
                    with open(kovan.yol, "r", encoding="utf-8") as fh:
                        yorum = self._ust_yorum_al(fh.read().splitlines(), uye.satir)
                except (OSError, UnicodeDecodeError):
                    pass
        else:
            tur_ad = "kalıp" if isinstance(uye, KalipSembolu) else "sabit" if getattr(uye, "sabit", False) else "değişken"
            baslik = f"{tur_ad} {ad}"
        return f"```petek\n{baslik}\n```\n\n{yorum or '*Kovandan gelen ad.*'}"

    def _belge_degiskenleri(self, uri):
        degiskenler = list(self._govde_tanimlari(self._belge_ast_al(uri)).values())
        gorulen = {d.ad for d in degiskenler}
        if not degiskenler:
            kod = self.belgeler.get(uri, "")
            for m in re.finditer(r'(değişken|sabit)\s+([a-zA-Z0-9_\u00c0-\u024f]+)', kod):
                sabit = m.group(1) == "sabit"
                ad = m.group(2)
                if ad not in gorulen:
                    gorulen.add(ad)
                    degiskenler.append(DegiskenTanimDugumu(ad, None, sabit=sabit))
            for m in re.finditer(r'(?:^|\n)([a-zA-Z_\u00c0-\u024f][a-zA-Z0-9_\u00c0-\u024f]*)\s*=(?!=)', kod):
                ad = m.group(1)
                if ad not in gorulen and ad not in ANAHTAR_KELIMELER:
                    gorulen.add(ad)
                    degiskenler.append(DegiskenTanimDugumu(ad, None, sabit=False))
        return degiskenler

    def _belge_kullan_modulleri(self, uri):
        """uri belgesindeki içe aktarmaları {takma_ad_veya_hedef: hedef_modul} sözlüğü olarak döndürür."""
        sonuclar = {}
        ast = self._belge_ast_al(uri)
        for d in ast:
            if isinstance(d, KullanDugumu):
                hedef_str = d.hedef.deger if isinstance(d.hedef, MetinDugumu) else (
                    d.hedef.ad if isinstance(d.hedef, DegiskenDugumu) else str(d.hedef)
                )
                takma = d.takma_ad or hedef_str
                sonuclar[takma] = hedef_str

        kod = self.belgeler.get(uri, "")
        for m in re.finditer(
            r'kullan[ \t]+(?:"([^"]+)"|\'([^\']+)\'|([a-zA-Z0-9_\u00c0-\u024f]+))'
            r'(?:[ \t]+olarak[ \t]+([a-zA-Z0-9_\u00c0-\u024f]+)|[ \t]+([a-zA-Z0-9_\u00c0-\u024f]+)[ \t]+olarak)?',
            kod,
        ):
            hedef = m.group(1) or m.group(2) or m.group(3)
            takma = m.group(4) or m.group(5) or hedef
            sonuclar[takma] = hedef

        return sonuclar

    def _belge_islev_bul(self, uri, ad, line=None):
        """Belgenin 'ad' işlevi. line: o satırda görünen yerel ad üst düzeydekini örter (iç işlevse o, değilse None)."""
        if line is not None:
            yerel, _ = self._yerel_tanimlar(uri, line).get(ad, (None, None))
            if yerel is not None:
                return yerel if isinstance(yerel, IslevTanimDugumu) else None
        for islev in self._belge_islevleri(uri):
            if islev.ad == ad or ascii_katla(islev.ad) == ascii_katla(ad):
                return islev
        return None

    @staticmethod
    def _kalip_kurucusu(kalip, kod):
        """Kalıbın kurucu metodu: eğitim kipinde KURUCU_ADLARI'ndan tanımlı olan, sistem kipinde yalnız 'kur'."""
        from petek.belirtec import kip_belirle
        try:
            sistem = kip_belirle(kod)[0] == "sistem"
        except Exception:
            sistem = False
        metotlar = {m.ad: m for m in getattr(kalip, "metotlar", [])}
        return next((metotlar[a] for a in (("kur",) if sistem else KURUCU_ADLARI) if a in metotlar), None)

    def _belge_kalip_bul(self, uri, ad):
        for kalip in self._belge_kaliplari(uri):
            if kalip.ad == ad or ascii_katla(kalip.ad) == ascii_katla(ad):
                return kalip
        return None

    def _belge_degisken_bul(self, uri, ad):
        for deg in self._belge_degiskenleri(uri):
            if deg.ad == ad or ascii_katla(deg.ad) == ascii_katla(ad):
                return deg
        return None

    # -------------------------------------------------------------
    # Tanıma Git (Go to Definition)
    # -------------------------------------------------------------
    def _konum_yap(self, uri, satirlar, satir_1, sutun_1, ad):
        satir_0 = max(0, (satir_1 or 1) - 1)
        sutun_0 = max(0, (sutun_1 or 1) - 1)
        satir_metni = satirlar[satir_0] if satir_0 < len(satirlar) else ""
        py_start, py_end = _ad_konumu_bul(satir_metni, ad, sutun_0)
        u16_start = python_sutun_to_utf16(satir_metni, py_start)
        u16_end = python_sutun_to_utf16(satir_metni, py_end)
        return {
            "uri": uri,
            "range": {
                "start": {"line": satir_0, "character": u16_start},
                "end": {"line": satir_0, "character": u16_end},
            },
        }

    def _nokta_alicisi_al(self, uri, line, utf16_char):
        """İmleç 'nesne.uye' içindeki 'uye' üzerindeyse 'nesne' adını döndürür."""
        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        if line < 0 or line >= len(satirlar):
            return None
        satir = satirlar[line]
        ch = utf16_sutun_to_python(satir, utf16_char)
        p = r"[a-zA-Z0-9_\u00c0-\u024f]"
        if ch >= len(satir) or not re.match(p, satir[ch]):
            if ch > 0 and re.match(p, satir[ch - 1]):
                ch -= 1
            else:
                return None
        bas = ch
        while bas > 0 and re.match(p, satir[bas - 1]):
            bas -= 1
        j = bas - 1
        while j >= 0 and satir[j] in (" ", "\t"):
            j -= 1
        if j < 0 or satir[j] != ".":
            return None
        if j > 0 and satir[j - 1] == ".":
            return None
        j -= 1
        while j >= 0 and satir[j] in (" ", "\t"):
            j -= 1
        if j < 0 or not re.match(p, satir[j]):
            return None
        alici_bit = j + 1
        while j >= 0 and re.match(p, satir[j]):
            j -= 1
        return satir[j + 1:alici_bit]

    @staticmethod
    def _blok_satiri_icerir_mi(satirlar, bas_satir_0, line_0, sonraki_satir_0=None):
        """line_0 satırının bas_satir_0'da başlayan blok içinde kalıp kalmadığını denetler."""
        if line_0 < bas_satir_0:
            return False
        if line_0 == bas_satir_0:
            return True
        if sonraki_satir_0 is not None and sonraki_satir_0 <= line_0:
            return False
        if bas_satir_0 < 0 or bas_satir_0 >= len(satirlar):
            return False
        bas_satir = satirlar[bas_satir_0]
        bas_girinti = len(bas_satir) - len(bas_satir.lstrip(" \t"))
        # Bloklar yalnız girintiyle biter ('son' dilden kaldırıldı): başlıktan daha az ya da eşit girintili ilk dolu
        # satır bloğu kapatır.
        for k in range(bas_satir_0 + 1, min(line_0 + 1, len(satirlar))):
            s = satirlar[k]
            temiz = s.strip()
            if not temiz or temiz.startswith("#"):
                continue
            if (len(s) - len(s.lstrip(" \t"))) <= bas_girinti:
                return False
        return True

    def _satir_icindeki_kalip(self, uri, line_0):
        """line_0 satırını gerçekten kapsayan KalipTanimDugumu'nu döndürür."""
        deyimler = self._belge_ast_al(uri)
        satirlar = self.belgeler.get(uri, "").splitlines()
        aday = None
        for idx, d in enumerate(deyimler):
            if not isinstance(d, KalipTanimDugumu):
                continue
            k_sat = max(0, (getattr(d, "satir", 1) or 1) - 1)
            sonraki = None
            if idx + 1 < len(deyimler):
                s_sat = getattr(deyimler[idx + 1], "satir", None)
                if s_sat:
                    sonraki = max(0, s_sat - 1)
            if self._blok_satiri_icerir_mi(satirlar, k_sat, line_0, sonraki):
                if aday is None or k_sat >= max(0, (getattr(aday, "satir", 1) or 1) - 1):
                    aday = d
        return aday

    def _alici_kalibini_bul(self, uri, alici, line_0):
        if alici in ("bu", "kendisi"):
            return self._satir_icindeki_kalip(uri, line_0)
        kaliplar = self._belge_kaliplari(uri)
        for k in kaliplar:
            if k.ad == alici or ascii_katla(k.ad) == ascii_katla(alici):
                return k
        ornekler = self._belge_kalip_ornekleri(uri, kaliplar)
        k_ad = ornekler.get(alici)
        if k_ad:
            return self._belge_kalip_bul(uri, k_ad)
        return None

    def _islev_imza_metni(self, islev):
        parcalar = []
        p_turler = getattr(islev, "parametre_turleri", None) or {}
        varsayilanlar = getattr(islev, "varsayilanlar", None) or {}
        p_degisir = getattr(islev, "parametre_degisir", None) or {}
        for p in getattr(islev, "parametreler", []):
            parca = f"değişir {p}" if p_degisir.get(p) else p
            if p in p_turler and p_turler[p] is not None:
                t_met = p_turler[p].metin() if hasattr(p_turler[p], "metin") else str(p_turler[p])
                parca += f": {t_met}"
            if p in varsayilanlar:
                parca += " = ..."
            parcalar.append(parca)
        return ", ".join(parcalar)

    def textDocument_definition(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        line = position.get("line", 0)
        character = position.get("character", 0)

        kelime = self._kelime_al(uri, line, character)
        if not kelime:
            return None
        if self._engelli_cagri_ek_konumu_mu(uri, line, character):
            return None

        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()

        # 1. Nokta erişimli üye (k.ad, k.rapor, bu.ad, Kovan.rapor)
        alici = self._nokta_alicisi_al(uri, line, character)
        if alici:
            hedef_kalip = self._alici_kalibini_bul(uri, alici, line)
            if hedef_kalip is not None:
                for m in getattr(hedef_kalip, "metotlar", []):
                    if m.ad == kelime or ascii_katla(m.ad) == ascii_katla(kelime):
                        return self._konum_yap(uri, satirlar, m.satir, m.sutun, m.ad)
                for alan in getattr(hedef_kalip, "alanlar", []):
                    bilgi = self._kalip_alan_bilgisi(alan)
                    if bilgi and (bilgi[0] == kelime or ascii_katla(bilgi[0]) == ascii_katla(kelime)):
                        return self._konum_yap(uri, satirlar, bilgi[1], bilgi[2], bilgi[0])
            konum = self._kovan_uyesi_konumu((self._kovan_uyeleri(uri, alici) or {}).get(kelime))
            if konum is not None:
                return konum

        # 2. Çevreleyen işlev / metot içindeki parametre veya yerel değişken
        deyimler = self._belge_ast_al(uri)
        yerel, _ = self._yerel_tanimlar(uri, line).get(kelime, (None, None))
        if yerel is not None:
            return self._konum_yap(uri, satirlar, yerel.satir, yerel.sutun, yerel.ad)

        # 3. Üst düzey işlev
        islev = self._belge_islev_bul(uri, kelime)
        if islev is not None and getattr(islev, "satir", None):
            return self._konum_yap(uri, satirlar, islev.satir, islev.sutun, islev.ad)

        # 4. Üst düzey kalıp
        kalip = self._belge_kalip_bul(uri, kelime)
        if kalip is not None and getattr(kalip, "satir", None):
            return self._konum_yap(uri, satirlar, kalip.satir, kalip.sutun, kalip.ad)

        # 5. Üst düzey değişken / sabit
        deg = self._belge_degisken_bul(uri, kelime)
        if deg is not None and getattr(deg, "satir", None):
            return self._konum_yap(uri, satirlar, deg.satir, deg.sutun, deg.ad)

        # 6. Modül takma adı
        for d in deyimler:
            if isinstance(d, KullanDugumu):
                hedef_str = d.hedef.deger if isinstance(d.hedef, MetinDugumu) else (
                    d.hedef.ad if isinstance(d.hedef, DegiskenDugumu) else ""
                )
                takma = d.takma_ad or hedef_str
                if takma == kelime:
                    return self._konum_yap(uri, satirlar, d.satir, d.sutun, takma)

        # 7. Kısa adsız 'kullan' ile gelen işlev
        return self._kovan_uyesi_konumu(self._kullan_sembolleri(uri).get(kelime))

    def _kovan_uyesi_konumu(self, uye):
        """Kovandan gelen işlevin tanımı, kendi dosyasında; başka üyelerin dosyası bilinmez (None)."""
        kovan = getattr(uye, "kovan", None)
        if kovan is None or not kovan.yol:
            return None
        try:
            with open(kovan.yol, "r", encoding="utf-8") as fh:
                satirlar = fh.read().splitlines()
        except (OSError, UnicodeDecodeError):
            return None
        return self._konum_yap(pathlib.Path(os.path.abspath(kovan.yol)).as_uri(), satirlar, uye.satir, uye.sutun, uye.ad)

    # -------------------------------------------------------------
    # İmza Yardımı (Signature Help)
    # -------------------------------------------------------------
    def textDocument_signatureHelp(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        position = params.get("position", {})
        line = position.get("line", 0)
        character = position.get("character", 0)

        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        if line < 0 or line >= len(satirlar):
            return None
        satir = satirlar[line]
        ch = utf16_sutun_to_python(satir, character)
        onceki = satir[:ch]

        # Aktif en içteki '(' konumunu ve üst düzey virgül sayısını bul
        derinlik = 0
        virgul_sayisi = 0
        acik_parantez = -1
        tirnak = None
        i = len(onceki) - 1
        while i >= 0:
            c = onceki[i]
            if tirnak is not None:
                if c == tirnak and (i == 0 or onceki[i - 1] != "\\"):
                    tirnak = None
            else:
                if c in ('"', "'"):
                    tirnak = c
                elif c in (")", "]", "}"):
                    derinlik += 1
                elif c in ("[", "{"):
                    if derinlik > 0:
                        derinlik -= 1
                elif c == "(":
                    if derinlik == 0:
                        acik_parantez = i
                        break
                    derinlik -= 1
                elif c == "," and derinlik == 0:
                    virgul_sayisi += 1
            i -= 1

        if acik_parantez < 0:
            return None

        if re.search(r'\)(ma|me|ınca|ince|unca|ünce|yınca|yince|yunca|yünce|inca|yinca|yunca)$', onceki[:acik_parantez]):
            return None

        sol = onceki[:acik_parantez].rstrip()
        m_cagri = re.search(r'(?:([a-zA-Z0-9_\u00c0-\u024f]+)\s*\.\s*)?([a-zA-Z_\u00c0-\u024f][a-zA-Z0-9_\u00c0-\u024f]*)$', sol)
        if not m_cagri:
            return None
        alici = m_cagri.group(1)
        fn_adi = m_cagri.group(2)

        imza_etiketi = None
        param_listesi = []
        belgeleme = ""
        aktif_param = virgul_sayisi

        # 1. Alıcı kalıp metodu
        if alici:
            hedef_kalip = self._alici_kalibini_bul(uri, alici, line)
            if hedef_kalip is not None:
                for m in getattr(hedef_kalip, "metotlar", []):
                    if m.ad == fn_adi or ascii_katla(m.ad) == ascii_katla(fn_adi):
                        gosterilen_p = [p for idx, p in enumerate(m.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                        param_listesi = gosterilen_p
                        imza_etiketi = f"{hedef_kalip.ad}.{m.ad}({', '.join(gosterilen_p)})"
                        belgeleme = f"`{hedef_kalip.ad}` kalıbının metodu."
                        break
            uye = (self._kovan_uyeleri(uri, alici) or {}).get(fn_adi)
        else:
            uye = self._kullan_sembolleri(uri).get(fn_adi)

        # 1b. 'kullan' ile gelen işlev
        if imza_etiketi is None and isinstance(uye, IslevSembolu):
            imza_str = self._islev_imza_metni(uye)
            imza_etiketi = f"işlev {alici + '.' if alici else ''}{fn_adi}({imza_str})"
            param_listesi = [p.strip() for p in imza_str.split(",") if p.strip()]
            belgeleme = f"`{uye.kovan.ad}` kovanından." if uye.kovan is not None else ""

        # 2. Belge içi işlev (UFCS dahil)
        if imza_etiketi is None:
            islev = self._belge_islev_bul(uri, fn_adi, line)
            if islev is not None:
                imza_str = self._islev_imza_metni(islev)
                imza_etiketi = f"işlev {islev.ad}({imza_str})"
                param_listesi = [p.strip() for p in imza_str.split(",") if p.strip()]
                belgeleme = "Belge içi işlev."
                if alici:
                    aktif_param += 1

        # 3. Belge içi kalıp kurucusu
        if imza_etiketi is None and not alici:
            kalip = self._belge_kalip_bul(uri, fn_adi)
            if kalip is not None:
                kurucu = self._kalip_kurucusu(kalip, self.belgeler.get(uri, ""))
                if kurucu is not None:
                    gosterilen_p = [p for idx, p in enumerate(kurucu.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                    param_listesi = gosterilen_p
                    imza_etiketi = f"kalıp {kalip.ad}({', '.join(gosterilen_p)})"
                else:
                    alanlar = [b[0] for a in getattr(kalip, "alanlar", []) for b in [self._kalip_alan_bilgisi(a)] if b]
                    param_listesi = alanlar
                    imza_etiketi = f"kalıp {kalip.ad}({', '.join(alanlar)})"
                belgeleme = f"`{kalip.ad}` kalıp kurucusu."

        # 4. Yerleşik işlev (UFCS dahil)
        if imza_etiketi is None:
            p_bilgi = YERLESIK_PARAMETRELERI.get(fn_adi) or YERLESIK_PARAMETRELERI.get(ascii_katla(fn_adi))
            if p_bilgi is not None:
                imza_str = self._format_params(p_bilgi)
                imza_etiketi = f"işlev {fn_adi}({imza_str})"
                param_listesi = [p.strip() for p in imza_str.split(",") if p.strip()]
                ortam = varsayilan_ortami_olustur()
                fn_obj = ortam.get(fn_adi) or ortam.get(ascii_katla(fn_adi))
                belgeleme = (getattr(fn_obj, "__doc__", "") or "").strip() if callable(fn_obj) else ""
                if alici:
                    aktif_param += 1

        # 5. Çizim işlevi
        if imza_etiketi is None and fn_adi in CIZIM_ISLEVLERI:
            p_str, aciklama = CIZIM_ISLEVLERI[fn_adi]
            imza_etiketi = f"işlev {fn_adi}({p_str})"
            param_listesi = [p.strip() for p in p_str.split(",") if p.strip()]
            belgeleme = aciklama

        if imza_etiketi is None:
            return None

        if param_listesi:
            aktif_param = min(aktif_param, len(param_listesi) - 1)
        else:
            aktif_param = 0

        sig = {
            "label": imza_etiketi,
            "parameters": [{"label": p} for p in param_listesi],
        }
        if belgeleme:
            sig["documentation"] = {"kind": "markdown", "value": belgeleme}

        return {
            "signatures": [sig],
            "activeSignature": 0,
            "activeParameter": aktif_param,
        }

    # -------------------------------------------------------------
    # Anlamsal Renklendirme (Semantic Tokens)
    # -------------------------------------------------------------
    def textDocument_semanticTokens_full(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        kod = self.belgeler.get(uri, "")
        if not kod:
            return {"data": []}

        # Taze AST ayrıştır; sözdizimi bozuksa eski önbellekle kaymış token üretme
        try:
            coz = SozcukCozumleyici(kod, dosya_adi=uri)
            ayr = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=uri, kaynak_kod=coz.kaynak_kod)
            ast = _lsp_icin_ac(ayr.ayristir())
        except Exception:
            return {"data": []}

        deyimler = ast.deyimler if hasattr(ast, "deyimler") else (ast if isinstance(ast, list) else [])
        satirlar = kod.splitlines()
        yerlesikler = varsayilan_ortami_olustur()

        T_NS, T_CLASS, T_FUNC, T_METHOD, T_PROP, T_PARAM, T_VAR, T_TYPE = 0, 1, 2, 3, 4, 5, 6, 7
        M_DECL, M_RO, M_STD = 1, 2, 4

        ham_tokenlar = []  # (satir_0, u16_col, u16_len, tur, mod)

        def ekle_konum(satir_1, py_start, py_end, tur, mod=0):
            satir_0 = (satir_1 or 1) - 1
            if satir_0 < 0 or satir_0 >= len(satirlar):
                return
            satir_m = satirlar[satir_0]
            if py_start < 0 or py_end <= py_start or py_end > len(satir_m):
                return
            u16_bas = python_sutun_to_utf16(satir_m, py_start)
            u16_bit = python_sutun_to_utf16(satir_m, py_end)
            if u16_bit > u16_bas:
                ham_tokenlar.append((satir_0, u16_bas, u16_bit - u16_bas, tur, mod))

        def ekle(satir_1, sutun_1, ad, tur, mod=0, nokta_sonrasi=False):
            if not ad:
                return
            satir_0 = (satir_1 or 1) - 1
            if satir_0 < 0 or satir_0 >= len(satirlar):
                return
            satir_m = satirlar[satir_0]
            bas_sut = max(0, (sutun_1 or 1) - 1)
            if nokta_sonrasi:
                kalip_re = re.compile(rf'(?<!\.)\.\s*({re.escape(ad)})(?![a-zA-Z0-9_\u00c0-\u024f])')
                m = kalip_re.search(satir_m, bas_sut) or kalip_re.search(satir_m)
                if m:
                    ekle_konum(satir_1, m.start(1), m.end(1), tur, mod)
                return
            py_start, py_end = _ad_konumu_bul(satir_m, ad, bas_sut)
            if satir_m[py_start:py_end] == ad:
                ekle_konum(satir_1, py_start, py_end, tur, mod)

        kalip_tablosu = {}
        kok_kapsam = {}
        ornek_kaliplar = {}

        for d in deyimler:
            if isinstance(d, KalipTanimDugumu):
                kalip_tablosu[d.ad] = d
                kok_kapsam[d.ad] = (T_CLASS, 0)
            elif isinstance(d, IslevTanimDugumu):
                kok_kapsam[d.ad] = (T_FUNC, 0)
            elif isinstance(d, KullanDugumu):
                hedef_str = d.hedef.deger if isinstance(d.hedef, MetinDugumu) else (
                    d.hedef.ad if isinstance(d.hedef, DegiskenDugumu) else ""
                )
                takma = d.takma_ad or hedef_str
                if takma:
                    kok_kapsam[takma] = (T_NS, 0)
            elif isinstance(d, DegiskenTanimDugumu):
                kok_kapsam[d.ad] = (T_VAR, M_RO if d.sabit else 0)

        kapsamlar = [kok_kapsam]

        def kapsamda_bul(ad):
            for k in reversed(kapsamlar):
                if ad in k:
                    return k[ad]
            return None

        def alici_kalibi(ifade, mevcut_kalip):
            if isinstance(ifade, DegiskenDugumu):
                if ifade.ad in ("bu", "kendisi"):
                    return mevcut_kalip
                if ifade.ad in kalip_tablosu:
                    return kalip_tablosu[ifade.ad]
                k_ad = ornek_kaliplar.get(ifade.ad)
                if k_ad and k_ad in kalip_tablosu:
                    return kalip_tablosu[k_ad]
            elif isinstance(ifade, IslevCagrisiDugumu) and isinstance(ifade.hedef, DegiskenDugumu):
                if ifade.hedef.ad in kalip_tablosu:
                    return kalip_tablosu[ifade.hedef.ad]
            return None

        def paramlari_isaretle(satir_1, sutun_1, parametreler, kisa_mi=False):
            if not parametreler:
                return
            satir_0 = (satir_1 or 1) - 1
            if satir_0 < 0 or satir_0 >= len(satirlar):
                return
            satir_m = satirlar[satir_0]
            bas = max(0, (sutun_1 or 1) - 1)
            if kisa_mi:
                ok_pos = satir_m.find("=>", bas)
                if ok_pos != -1:
                    par_pos = satir_m.find("(", bas, ok_pos)
                    arama_bas = par_pos + 1 if par_pos != -1 else bas
                else:
                    arama_bas = bas
            else:
                par_pos = satir_m.find("(", bas)
                arama_bas = par_pos + 1 if par_pos != -1 else bas
            for p in parametreler:
                if p in ("bu", "kendisi"):
                    continue
                kalip_re = re.compile(rf'(?<![a-zA-Z0-9_\u00c0-\u024f]){re.escape(p)}(?![a-zA-Z0-9_\u00c0-\u024f])')
                m = kalip_re.search(satir_m, arama_bas)
                if m:
                    ekle_konum(satir_1, m.start(), m.end(), T_PARAM, M_DECL)
                    arama_bas = m.end()

        def tur_isaretle(t):
            if t is None:
                return
            if isinstance(t, TemelTurDugumu):
                tur_id = T_CLASS if t.ad in kalip_tablosu else T_TYPE
                ekle(t.satir, t.sutun, t.ad, tur_id, 0)
            elif isinstance(t, JenerikTurDugumu):
                tur_id = T_CLASS if t.ad in kalip_tablosu else T_TYPE
                ekle(t.satir, t.sutun, t.ad, tur_id, 0)
                for p in getattr(t, "parametreler", []):
                    tur_isaretle(p)
            elif isinstance(t, (BelkiTurDugumu, KesitTurDugumu)):
                tur_isaretle(t.hedef_tur)
            elif isinstance(t, (SabitDiziTurDugumu, DiziTurDugumu)):
                tur_isaretle(t.eleman_turu)

        def gez_islev(fn, mevcut_kalip=None):
            tur_fn = T_METHOD if mevcut_kalip is not None else T_FUNC
            ekle(fn.satir, fn.sutun, fn.ad, tur_fn, M_DECL)
            paramlari_isaretle(fn.satir, fn.sutun, getattr(fn, "parametreler", []))
            for t in (getattr(fn, "parametre_turleri", None) or {}).values():
                tur_isaretle(t)
            tur_isaretle(getattr(fn, "donus_turu", None))
            for v in (getattr(fn, "varsayilanlar", None) or {}).values():
                if isinstance(v, Dugum):
                    gez_ifade(v, mevcut_kalip)
            ic_kapsam = {}
            for p in getattr(fn, "parametreler", []):
                if p not in ("bu", "kendisi"):
                    ic_kapsam[p] = (T_PARAM, 0)
            for gd in getattr(fn, "govde", []):
                if isinstance(gd, IslevTanimDugumu):
                    ic_kapsam[gd.ad] = (T_FUNC, 0)
                elif isinstance(gd, DegiskenTanimDugumu):
                    ic_kapsam[gd.ad] = (T_VAR, M_RO if gd.sabit else 0)
            kapsamlar.append(ic_kapsam)
            try:
                for gd in getattr(fn, "govde", []):
                    gez_deyim(gd, mevcut_kalip)
            finally:
                kapsamlar.pop()

        def gez_deyim(d, mevcut_kalip=None):
            if d is None:
                return
            if isinstance(d, IslevTanimDugumu):
                kapsamlar[-1][d.ad] = (T_FUNC, 0)
                gez_islev(d, mevcut_kalip)
            elif isinstance(d, KalipTanimDugumu):
                ekle(d.satir, d.sutun, d.ad, T_CLASS, M_DECL)
                for alan in getattr(d, "alanlar", []):
                    bilgi = self._kalip_alan_bilgisi(alan)
                    if bilgi:
                        ekle(bilgi[1], bilgi[2], bilgi[0], T_PROP, M_DECL)
                    if isinstance(alan, DegiskenTanimDugumu) and getattr(alan, "tur", None) is not None:
                        tur_isaretle(alan.tur)
                    if isinstance(alan, (DegiskenTanimDugumu, AtamaDugumu)) and getattr(alan, "deger", None) is not None:
                        gez_ifade(alan.deger, d)
                for metot in getattr(d, "metotlar", []):
                    gez_islev(metot, d)
            elif isinstance(d, DegiskenTanimDugumu):
                if getattr(d, "tur", None) is not None:
                    tur_isaretle(d.tur)
                if d.deger is not None:
                    gez_ifade(d.deger, mevcut_kalip)
                mod = M_DECL | (M_RO if d.sabit else 0)
                ekle(d.satir, d.sutun, d.ad, T_VAR, mod)
                kapsamlar[-1][d.ad] = (T_VAR, M_RO if d.sabit else 0)
                if isinstance(d.deger, IslevCagrisiDugumu) and isinstance(d.deger.hedef, DegiskenDugumu) and d.deger.hedef.ad in kalip_tablosu:
                    ornek_kaliplar[d.ad] = d.deger.hedef.ad
            elif isinstance(d, AtamaDugumu):
                gez_ifade(d.deger, mevcut_kalip)
                if isinstance(d.hedef, DegiskenDugumu):
                    mevcut = kapsamda_bul(d.hedef.ad)
                    if mevcut is None and d.islec == "=":
                        kapsamlar[-1][d.hedef.ad] = (T_VAR, 0)
                        ekle(d.hedef.satir or d.satir, d.hedef.sutun or d.sutun, d.hedef.ad, T_VAR, M_DECL)
                    elif mevcut is not None:
                        ekle(d.hedef.satir or d.satir, d.hedef.sutun or d.sutun, d.hedef.ad, mevcut[0], mevcut[1])
                    if d.islec == "=" and isinstance(d.deger, IslevCagrisiDugumu) and isinstance(d.deger.hedef, DegiskenDugumu) and d.deger.hedef.ad in kalip_tablosu:
                        ornek_kaliplar[d.hedef.ad] = d.deger.hedef.ad
                else:
                    gez_ifade(d.hedef, mevcut_kalip)
            elif isinstance(d, IfadeDeyimiDugumu):
                gez_ifade(d.ifade, mevcut_kalip)
            elif isinstance(d, EgerDugumu):
                gez_ifade(d.kosul, mevcut_kalip)
                for alt in d.govde:
                    gez_deyim(alt, mevcut_kalip)
                for ek_k, ek_g in d.degilse_egerler:
                    gez_ifade(ek_k, mevcut_kalip)
                    for alt in ek_g:
                        gez_deyim(alt, mevcut_kalip)
                for alt in d.degilse_govde:
                    gez_deyim(alt, mevcut_kalip)
            elif isinstance(d, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
                kosul = getattr(d, "kosul", None) or getattr(d, "adet", None)
                if kosul is not None:
                    gez_ifade(kosul, mevcut_kalip)
                for alt in d.govde:
                    gez_deyim(alt, mevcut_kalip)
            elif isinstance(d, IcinDugumu):
                for parca in (d.baslangic, d.bitis, d.adim):
                    if parca is not None:
                        gez_ifade(parca, mevcut_kalip)
                if d.degisken_adi:
                    if kapsamda_bul(d.degisken_adi) is None:
                        kapsamlar[-1][d.degisken_adi] = (T_VAR, 0)
                    ekle(d.satir, d.sutun, d.degisken_adi, T_VAR, M_DECL)
                for alt in d.govde:
                    gez_deyim(alt, mevcut_kalip)
            elif isinstance(d, HerDugumu):
                gez_ifade(d.dizi_ifadesi, mevcut_kalip)
                for ad in (d.degisken_adi, getattr(d, "degisken_adi2", None)):
                    if ad:
                        if kapsamda_bul(ad) is None:
                            kapsamlar[-1][ad] = (T_VAR, 0)
                        ekle(d.satir, d.sutun, ad, T_VAR, M_DECL)
                for alt in d.govde:
                    gez_deyim(alt, mevcut_kalip)
            elif isinstance(d, SecimDugumu):
                gez_ifade(d.hedef, mevcut_kalip)
                for dur, gov in d.durumlar:
                    gez_ifade(dur, mevcut_kalip)
                    for alt in gov:
                        gez_deyim(alt, mevcut_kalip)
                for alt in d.varsayilan:
                    gez_deyim(alt, mevcut_kalip)
            elif isinstance(d, DeneDugumu):
                for alt in d.dene_govde:
                    gez_deyim(alt, mevcut_kalip)
                gez_adli_blok(d.hata_degiskeni, d.hata_satir, d.hata_sutun, d.yakala_govde, mevcut_kalip)
            elif isinstance(d, SuresinceDugumu):
                gez_ifade(d.kaynak, mevcut_kalip)
                gez_adli_blok(d.ad, d.satir, d.sutun, d.govde, mevcut_kalip)
            elif isinstance(d, (DondurDugumu, HataDondurDugumu)):
                if d.deger is not None:
                    gez_ifade(d.deger, mevcut_kalip)
            elif isinstance(d, SozlesmeDugumu):
                gez_ifade(d.kosul, mevcut_kalip)
                if d.mesaj is not None:
                    gez_ifade(d.mesaj, mevcut_kalip)
            elif isinstance(d, KullanDugumu):
                if d.takma_ad:
                    ekle(d.satir, d.sutun, d.takma_ad, T_NS, M_DECL)
                elif isinstance(d.hedef, DegiskenDugumu):
                    ekle(d.hedef.satir, d.hedef.sutun, d.hedef.ad, T_NS, M_DECL)

        def gez_adli_blok(ad, satir, sutun, govde, mevcut_kalip):
            # 'yakala h' ve 'süresince k': ad bloğa yereldir; blok boyunca tanımlı, sonra dıştaki aynı adlı tanım geri gelir
            ust = kapsamlar[-1]
            onceki = ust.get(ad)
            if ad:
                ust[ad] = (T_VAR, 0)
                if satir:
                    ekle(satir, sutun, ad, T_VAR, M_DECL)
            try:
                for alt in govde:
                    gez_deyim(alt, mevcut_kalip)
            finally:
                if onceki is not None:
                    ust[ad] = onceki
                else:
                    ust.pop(ad, None)

        def gez_ifade(e, mevcut_kalip=None):
            if e is None:
                return
            if isinstance(e, DegiskenDugumu):
                if e.ad in ("bu", "kendisi"):
                    return
                bul = kapsamda_bul(e.ad)
                if bul is not None:
                    ekle(e.satir, e.sutun, e.ad, bul[0], bul[1])
                elif e.ad in yerlesikler or ascii_katla(e.ad) in yerlesikler:
                    val = yerlesikler.get(e.ad, yerlesikler.get(ascii_katla(e.ad)))
                    if callable(val):
                        ekle(e.satir, e.sutun, e.ad, T_FUNC, M_STD)
                    else:
                        ekle(e.satir, e.sutun, e.ad, T_VAR, M_RO | M_STD)
            elif isinstance(e, IslevCagrisiDugumu):
                if isinstance(e.hedef, NitelikErisimDugumu):
                    gez_ifade(e.hedef.hedef, mevcut_kalip)
                    n_ad = e.hedef.nitelik
                    k_alici = alici_kalibi(e.hedef.hedef, mevcut_kalip)
                    if k_alici is not None and any(m.ad == n_ad for m in getattr(k_alici, "metotlar", [])):
                        ekle(e.hedef.satir, e.hedef.sutun, n_ad, T_METHOD, 0, nokta_sonrasi=True)
                    else:
                        bul = kapsamda_bul(n_ad)
                        if bul is not None and bul[0] == T_FUNC:
                            ekle(e.hedef.satir, e.hedef.sutun, n_ad, T_FUNC, 0, nokta_sonrasi=True)
                        elif n_ad in yerlesikler or ascii_katla(n_ad) in yerlesikler:
                            ekle(e.hedef.satir, e.hedef.sutun, n_ad, T_FUNC, M_STD, nokta_sonrasi=True)
                        else:
                            ekle(e.hedef.satir, e.hedef.sutun, n_ad, T_METHOD, 0, nokta_sonrasi=True)
                else:
                    gez_ifade(e.hedef, mevcut_kalip)
                for arg in e.argumanlar:
                    if isinstance(arg, AdliArgumanDugumu):
                        ekle(arg.satir, arg.sutun, arg.ad, T_PARAM, 0)
                        gez_ifade(arg.deger, mevcut_kalip)
                    else:
                        gez_ifade(arg, mevcut_kalip)
            elif isinstance(e, EngelliCagriDugumu):
                gez_ifade(e.cagri, mevcut_kalip)
                gez_ifade(e.kosul, mevcut_kalip)
            elif isinstance(e, AkisCagriDugumu):
                gez_ifade(e.cagri, mevcut_kalip)
            elif isinstance(e, ZincirCagriDugumu):
                gez_ifade(e.cagri, mevcut_kalip)
                gez_ifade(e.isleyici, mevcut_kalip)
            elif isinstance(e, NitelikErisimDugumu):
                gez_ifade(e.hedef, mevcut_kalip)
                k_alici = alici_kalibi(e.hedef, mevcut_kalip)
                if k_alici is not None and any(m.ad == e.nitelik for m in getattr(k_alici, "metotlar", [])):
                    ekle(e.satir, e.sutun, e.nitelik, T_METHOD, 0, nokta_sonrasi=True)
                else:
                    ekle(e.satir, e.sutun, e.nitelik, T_PROP, 0, nokta_sonrasi=True)
            elif isinstance(e, KisaIslevDugumu):
                for v in (getattr(e, "varsayilanlar", None) or {}).values():
                    if isinstance(v, Dugum):
                        gez_ifade(v, mevcut_kalip)
                paramlari_isaretle(e.satir, e.sutun, e.parametreler, kisa_mi=True)
                kapsamlar.append({p: (T_PARAM, 0) for p in e.parametreler})
                try:
                    gez_ifade(e.govde, mevcut_kalip)
                finally:
                    kapsamlar.pop()
            elif isinstance(e, IkiTerimliIslemDugumu):
                gez_ifade(e.sol, mevcut_kalip)
                gez_ifade(e.sag, mevcut_kalip)
            elif isinstance(e, TekTerimliIslemDugumu):
                gez_ifade(e.ifade, mevcut_kalip)
            elif isinstance(e, IcindeDugumu):
                gez_ifade(e.eleman, mevcut_kalip)
                gez_ifade(e.koleksiyon, mevcut_kalip)
            elif isinstance(e, IndeksErisimDugumu):
                gez_ifade(e.hedef, mevcut_kalip)
                gez_ifade(e.indeks, mevcut_kalip)
            elif isinstance(e, DilimDugumu):
                for parca in (e.hedef, e.baslangic, e.bitis, e.adim):
                    gez_ifade(parca, mevcut_kalip)
            elif isinstance(e, ListeDugumu):
                for el in e.elemanlar:
                    gez_ifade(el, mevcut_kalip)
            elif isinstance(e, ListeUreticiDugumu):
                gez_ifade(e.koleksiyon, mevcut_kalip)
                kapsamlar.append({ad: (T_VAR, 0) for ad in e.degiskenler})
                try:
                    for ad in e.degiskenler:
                        ekle(e.satir, e.sutun, ad, T_VAR, M_DECL)
                    gez_ifade(e.kosul, mevcut_kalip)
                    gez_ifade(e.ifade, mevcut_kalip)
                finally:
                    kapsamlar.pop()
            elif isinstance(e, SozlukUreticiDugumu):
                gez_ifade(e.koleksiyon, mevcut_kalip)
                kapsamlar.append({ad: (T_VAR, 0) for ad in e.degiskenler})
                try:
                    for ad in e.degiskenler:
                        ekle(e.satir, e.sutun, ad, T_VAR, M_DECL)
                    gez_ifade(e.kosul, mevcut_kalip)
                    gez_ifade(e.anahtar, mevcut_kalip)
                    gez_ifade(e.deger, mevcut_kalip)
                finally:
                    kapsamlar.pop()
            elif isinstance(e, SozlukDugumu):
                for k, v in e.ciftler:
                    gez_ifade(k, mevcut_kalip)
                    gez_ifade(v, mevcut_kalip)
            elif isinstance(e, BicimliMetinDugumu):
                for p in e.parcalar:
                    if isinstance(p, Dugum):
                        gez_ifade(p, mevcut_kalip)
            elif isinstance(e, YoksaDugumu):
                gez_ifade(e.sol, mevcut_kalip)
                gez_ifade(e.sag, mevcut_kalip)
            elif isinstance(e, OlmazsaDugumu):
                gez_ifade(e.sol, mevcut_kalip)
                if e.kip == "yakala" and e.hata_adi:
                    kapsamlar.append({e.hata_adi: (T_VAR, M_RO)})
                    try:
                        gez_ifade(e.sag, mevcut_kalip)
                    finally:
                        kapsamlar.pop()
                else:
                    gez_ifade(e.sag, mevcut_kalip)
            elif isinstance(e, KosulIfadesiDugumu):
                for k_d, v_d in e.dallar:
                    gez_ifade(k_d, mevcut_kalip)
                    gez_ifade(v_d, mevcut_kalip)
                gez_ifade(e.varsayilan, mevcut_kalip)
            elif isinstance(e, AriGorevDugumu):
                gez_ifade(e.cagri, mevcut_kalip)

        for d in deyimler:
            gez_deyim(d, None)

        # Sırala, çakışmaları ayıkla ve LSP göreli delta dizisini oluştur
        ham_tokenlar.sort(key=lambda t: (t[0], t[1], -t[2]))
        veri = []
        onceki_satir = 0
        onceki_sutun = 0
        son_bitis = (-1, -1)
        for satir_0, bas, uz, tur, mod in ham_tokenlar:
            if satir_0 == son_bitis[0] and bas < son_bitis[1]:
                continue
            d_satir = satir_0 - onceki_satir
            d_sutun = bas - onceki_sutun if d_satir == 0 else bas
            veri.extend([d_satir, d_sutun, uz, tur, mod])
            onceki_satir = satir_0
            onceki_sutun = bas
            son_bitis = (satir_0, bas + uz)

        return {"data": veri}

    # -------------------------------------------------------------
    # Belge Yardımcıları: Üst Yorum, Yakın İşlev, Tür Tahmini
    # -------------------------------------------------------------
    @staticmethod
    def _ust_yorum_al(satirlar, satir_1):
        """Bir tanımın hemen üstündeki ardışık '#' veya '##' yorum satırlarını belge metni olarak döndürür."""
        if not satirlar or not satir_1 or satir_1 <= 1:
            return ""
        idx = satir_1 - 2
        yorumlar = []
        while idx >= 0:
            s = satirlar[idx].strip()
            if s.startswith("#") and not re.match(r"^#\s*kip\s*:", s):
                temiz = re.sub(r"^#+\s?", "", s)
                yorumlar.append(temiz)
                idx -= 1
            else:
                break
        if not yorumlar:
            return ""
        yorumlar.reverse()
        return "\n".join(yorumlar).strip()

    def _satir_icindeki_islev(self, uri, line_0):
        deyimler = self._belge_ast_al(uri)
        satirlar = self.belgeler.get(uri, "").splitlines()
        adaylar = []  # (fn, sonraki_satir_0)
        for idx, d in enumerate(deyimler):
            sonraki_ust = None
            if idx + 1 < len(deyimler):
                s_sat = getattr(deyimler[idx + 1], "satir", None)
                if s_sat:
                    sonraki_ust = max(0, s_sat - 1)
            if isinstance(d, IslevTanimDugumu):
                adaylar.append((d, sonraki_ust))
            elif isinstance(d, KalipTanimDugumu):
                metotlar = getattr(d, "metotlar", [])
                for m_idx, m in enumerate(metotlar):
                    sonraki_m = sonraki_ust
                    if m_idx + 1 < len(metotlar):
                        ms_sat = getattr(metotlar[m_idx + 1], "satir", None)
                        if ms_sat:
                            sonraki_m = max(0, ms_sat - 1)
                    adaylar.append((m, sonraki_m))
        en_yakin = None
        for fn, sonraki in adaylar:
            f_sat = max(0, (getattr(fn, "satir", 1) or 1) - 1)
            if self._blok_satiri_icerir_mi(satirlar, f_sat, line_0, sonraki):
                if en_yakin is None or f_sat >= max(0, (getattr(en_yakin, "satir", 1) or 1) - 1):
                    en_yakin = fn
        return en_yakin

    def _ifade_tur_tahmini(self, dugum, kalip_adlari=None):
        """Sabit ve basit ifadelerden okunabilir tür adı tahmin eder (hover ve satır içi ipuçları için)."""
        if dugum is None:
            return None
        if isinstance(dugum, MantikDugumu):
            return "mantık"
        if isinstance(dugum, SayiDugumu):
            from decimal import Decimal
            return "sayı" if isinstance(dugum.deger, (float, Decimal)) else "tam"
        if isinstance(dugum, (MetinDugumu, BicimliMetinDugumu)):
            return "metin"
        if isinstance(dugum, BosDugumu):
            return "boş"
        if isinstance(dugum, ListeDugumu):
            if dugum.elemanlar:
                ilk_t = self._ifade_tur_tahmini(dugum.elemanlar[0], kalip_adlari)
                if ilk_t and all(self._ifade_tur_tahmini(e, kalip_adlari) == ilk_t for e in dugum.elemanlar[1:]):
                    return f"{ilk_t} dizisi"
            return "dizi"
        if isinstance(dugum, (SozlukDugumu, SozlukUreticiDugumu)):
            return "sözlük"
        if isinstance(dugum, KisaIslevDugumu):
            return "işlev"
        if isinstance(dugum, IslevCagrisiDugumu) and isinstance(dugum.hedef, DegiskenDugumu):
            ad = dugum.hedef.ad
            if kalip_adlari and ad in kalip_adlari:
                return ad
        if isinstance(dugum, EngelliCagriDugumu):
            ic_tahmin = self._ifade_tur_tahmini(dugum.cagri, kalip_adlari)
            if ic_tahmin:
                if ic_tahmin == "boş" or ic_tahmin.startswith("belki "):
                    return ic_tahmin
                return f"belki {ic_tahmin}"
        if isinstance(dugum, AkisCagriDugumu):
            if isinstance(dugum.cagri.hedef, NitelikErisimDugumu):
                return self._ifade_tur_tahmini(dugum.cagri.hedef.hedef, kalip_adlari)
            for a in dugum.cagri.argumanlar:
                if not isinstance(a, AdliArgumanDugumu):
                    return self._ifade_tur_tahmini(a, kalip_adlari)
        return None

    # -------------------------------------------------------------
    # Belge Vurgulama, Tüm Başvurular ve Yeniden Adlandırma
    # (DocumentHighlight, References, PrepareRename, Rename)
    # -------------------------------------------------------------
    def _sembol_kullanimlari_topla(self, uri, line, character):
        """İmleç altındaki sembolün belge içindeki kapsam-duyarlı tüm kullanımlarını döndürür.
        Dönüş: (hedef_ad, [(satir_0, u16_bas, u16_bit, yazma_mi), ...]) veya (None, [])."""
        kelime = self._kelime_al(uri, line, character)
        if not kelime:
            return None, []

        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        if not kod:
            return None, []

        # Anahtar kelimeler ve bu/kendisi yeniden adlandırma/referans hedefi değildir
        if kelime in ("bu", "kendisi") or kelime in ANAHTAR_KELIMELER:
            return None, []
        if self._engelli_cagri_ek_konumu_mu(uri, line, character):
            return None, []

        try:
            coz = SozcukCozumleyici(kod, dosya_adi=uri)
            ayr = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=uri, kaynak_kod=coz.kaynak_kod)
            ast = _lsp_icin_ac(ayr.ayristir())
            deyimler = ast.deyimler if hasattr(ast, "deyimler") else []
        except Exception:
            deyimler = self._belge_ast_al(uri)

        kaliplar = {d.ad: d for d in deyimler if isinstance(d, KalipTanimDugumu)}
        ornek_kaliplar = self._belge_kalip_ornekleri(uri, list(kaliplar.values()))

        # Nokta erişimli kalıp üyesi mi? (k.ad, bu.ad, k.rapor)
        alici = self._nokta_alicisi_al(uri, line, character)
        hedef_kalip = self._alici_kalibini_bul(uri, alici, line) if alici else None
        # İmleç doğrudan kalıp içi alan/metot tanımında mı?
        if hedef_kalip is None:
            for k in kaliplar.values():
                for m in getattr(k, "metotlar", []):
                    if m.ad == kelime and max(0, (m.satir or 1) - 1) == line:
                        hedef_kalip = k
                        break
                if hedef_kalip is None:
                    for a in getattr(k, "alanlar", []):
                        b = self._kalip_alan_bilgisi(a)
                        if b and b[0] == kelime and max(0, (b[1] or 1) - 1) == line:
                            hedef_kalip = k
                            break

        sonuclar = []

        def ekle(satir_1, sutun_1, ad, yazma=False, nokta_sonrasi=False):
            satir_0 = (satir_1 or 1) - 1
            if satir_0 < 0 or satir_0 >= len(satirlar):
                return
            satir_m = satirlar[satir_0]
            bas_sut = max(0, (sutun_1 or 1) - 1)
            if nokta_sonrasi:
                kalip_re = re.compile(rf'(?<!\.)\.\s*({re.escape(ad)})(?![a-zA-Z0-9_\u00c0-\u024f])')
                m = kalip_re.search(satir_m, bas_sut) or kalip_re.search(satir_m)
                if not m:
                    return
                py_s, py_e = m.start(1), m.end(1)
            else:
                py_s, py_e = _ad_konumu_bul(satir_m, ad, bas_sut)
                if satir_m[py_s:py_e] != ad:
                    return
            u16_s = python_sutun_to_utf16(satir_m, py_s)
            u16_e = python_sutun_to_utf16(satir_m, py_e)
            sonuclar.append((satir_0, u16_s, u16_e, yazma))

        # Durum 1: Kalıp alanı / metodu
        if hedef_kalip is not None:
            k_ad = hedef_kalip.ad
            if k_ad in kaliplar:
                hedef_kalip = kaliplar[k_ad]
            for a in getattr(hedef_kalip, "alanlar", []):
                b = self._kalip_alan_bilgisi(a)
                if b and b[0] == kelime:
                    ekle(b[1], b[2], kelime, yazma=True)
            for m in getattr(hedef_kalip, "metotlar", []):
                if m.ad == kelime:
                    ekle(m.satir, m.sutun, kelime, yazma=True)

            def uye_tara(d, aktif_k=None, yazma_hedefi=False):
                if d is None:
                    return
                if isinstance(d, KalipTanimDugumu):
                    for a in getattr(d, "alanlar", []):
                        if isinstance(a, (DegiskenTanimDugumu, AtamaDugumu)):
                            uye_tara(a.deger, d)
                    for m in getattr(d, "metotlar", []):
                        for gd in getattr(m, "govde", []):
                            uye_tara(gd, d)
                elif isinstance(d, IslevTanimDugumu):
                    for v in (getattr(d, "varsayilanlar", None) or {}).values():
                        uye_tara(v, aktif_k)
                    for gd in getattr(d, "govde", []):
                        uye_tara(gd, aktif_k)
                elif isinstance(d, AtamaDugumu):
                    if isinstance(d.hedef, NitelikErisimDugumu):
                        uye_tara(d.hedef, aktif_k, yazma_hedefi=True)
                    else:
                        uye_tara(d.hedef, aktif_k)
                    uye_tara(d.deger, aktif_k)
                elif isinstance(d, NitelikErisimDugumu):
                    uye_tara(d.hedef, aktif_k)
                    if d.nitelik == kelime:
                        eslesti = False
                        if isinstance(d.hedef, DegiskenDugumu):
                            if d.hedef.ad in ("bu", "kendisi") and aktif_k is not None and aktif_k.ad == k_ad:
                                eslesti = True
                            elif d.hedef.ad == k_ad or ornek_kaliplar.get(d.hedef.ad) == k_ad:
                                eslesti = True
                        elif isinstance(d.hedef, IslevCagrisiDugumu) and isinstance(d.hedef.hedef, DegiskenDugumu) and d.hedef.hedef.ad == k_ad:
                            eslesti = True
                        if eslesti:
                            ekle(d.satir, d.sutun, kelime, yazma=yazma_hedefi, nokta_sonrasi=True)
                elif isinstance(d, DegiskenTanimDugumu):
                    uye_tara(d.deger, aktif_k)
                elif isinstance(d, IfadeDeyimiDugumu):
                    uye_tara(d.ifade, aktif_k)
                elif isinstance(d, (DondurDugumu, HataDondurDugumu)):
                    uye_tara(d.deger, aktif_k)
                elif isinstance(d, IslevCagrisiDugumu):
                    uye_tara(d.hedef, aktif_k)
                    for a in d.argumanlar:
                        uye_tara(a.deger if isinstance(a, AdliArgumanDugumu) else a, aktif_k)
                elif isinstance(d, EngelliCagriDugumu):
                    uye_tara(d.cagri, aktif_k)
                    uye_tara(d.kosul, aktif_k)
                elif isinstance(d, AkisCagriDugumu):
                    uye_tara(d.cagri, aktif_k)
                elif isinstance(d, ZincirCagriDugumu):
                    uye_tara(d.cagri, aktif_k)
                    uye_tara(d.isleyici, aktif_k)
                elif isinstance(d, IkiTerimliIslemDugumu):
                    uye_tara(d.sol, aktif_k)
                    uye_tara(d.sag, aktif_k)
                elif isinstance(d, TekTerimliIslemDugumu):
                    uye_tara(d.ifade, aktif_k)
                elif isinstance(d, IndeksErisimDugumu):
                    uye_tara(d.hedef, aktif_k)
                    uye_tara(d.indeks, aktif_k)
                elif isinstance(d, DilimDugumu):
                    for p in (d.hedef, d.baslangic, d.bitis, d.adim):
                        uye_tara(p, aktif_k)
                elif isinstance(d, ListeDugumu):
                    for e in d.elemanlar:
                        uye_tara(e, aktif_k)
                elif isinstance(d, SozlukDugumu):
                    for dk, dv in d.ciftler:
                        uye_tara(dk, aktif_k)
                        uye_tara(dv, aktif_k)
                elif isinstance(d, BicimliMetinDugumu):
                    for p in d.parcalar:
                        if isinstance(p, Dugum):
                            uye_tara(p, aktif_k)
                elif isinstance(d, EgerDugumu):
                    uye_tara(d.kosul, aktif_k)
                    for alt in d.govde:
                        uye_tara(alt, aktif_k)
                    for ek_k, ek_g in d.degilse_egerler:
                        uye_tara(ek_k, aktif_k)
                        for alt in ek_g:
                            uye_tara(alt, aktif_k)
                    for alt in d.degilse_govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
                    uye_tara(getattr(d, "kosul", None) or getattr(d, "adet", None), aktif_k)
                    for alt in d.govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, IcinDugumu):
                    for p in (d.baslangic, d.bitis, d.adim):
                        uye_tara(p, aktif_k)
                    for alt in d.govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, HerDugumu):
                    uye_tara(d.dizi_ifadesi, aktif_k)
                    for alt in d.govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, SecimDugumu):
                    uye_tara(d.hedef, aktif_k)
                    for dur, gov in d.durumlar:
                        uye_tara(dur, aktif_k)
                        for alt in gov:
                            uye_tara(alt, aktif_k)
                    for alt in d.varsayilan:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, DeneDugumu):
                    for alt in d.dene_govde:
                        uye_tara(alt, aktif_k)
                    for alt in d.yakala_govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, SuresinceDugumu):
                    uye_tara(d.kaynak, aktif_k)
                    for alt in d.govde:
                        uye_tara(alt, aktif_k)
                elif isinstance(d, KisaIslevDugumu):
                    uye_tara(d.govde, aktif_k)
                elif isinstance(d, ListeUreticiDugumu):
                    uye_tara(d.koleksiyon, aktif_k)
                    uye_tara(d.kosul, aktif_k)
                    uye_tara(d.ifade, aktif_k)
                elif isinstance(d, SozlukUreticiDugumu):
                    uye_tara(d.koleksiyon, aktif_k)
                    uye_tara(d.kosul, aktif_k)
                    uye_tara(d.anahtar, aktif_k)
                    uye_tara(d.deger, aktif_k)
                elif isinstance(d, (YoksaDugumu, OlmazsaDugumu)):
                    uye_tara(d.sol, aktif_k)
                    uye_tara(d.sag, aktif_k)
                elif isinstance(d, KosulIfadesiDugumu):
                    for dk, dv in d.dallar:
                        uye_tara(dk, aktif_k)
                        uye_tara(dv, aktif_k)
                    uye_tara(d.varsayilan, aktif_k)
                elif isinstance(d, SozlesmeDugumu):
                    uye_tara(d.kosul, aktif_k)
                    uye_tara(d.mesaj, aktif_k)
                elif isinstance(d, IcindeDugumu):
                    uye_tara(d.eleman, aktif_k)
                    uye_tara(d.koleksiyon, aktif_k)

            for d in deyimler:
                uye_tara(d)
        else:
            # Durum 2: Yerel parametre/değişken mi, yoksa modül düzeyinde sembol mü?
            yerel_fn = self._satir_icindeki_islev(uri, line)
            yerel_mi = False
            if yerel_fn is not None:
                if kelime in getattr(yerel_fn, "parametreler", []):
                    yerel_mi = True
                else:
                    for gd in getattr(yerel_fn, "govde", []):
                        if isinstance(gd, DegiskenTanimDugumu) and gd.ad == kelime:
                            yerel_mi = True
                            break

            def param_ekle(fn_dugum, ad):
                satir_0 = (fn_dugum.satir or 1) - 1
                if satir_0 < 0 or satir_0 >= len(satirlar):
                    return
                satir_m = satirlar[satir_0]
                bas = max(0, (fn_dugum.sutun or 1) - 1)
                par_pos = satir_m.find("(", bas)
                arama_bas = par_pos + 1 if par_pos != -1 else bas
                m = re.search(rf'(?<![a-zA-Z0-9_\u00c0-\u024f]){re.escape(ad)}(?![a-zA-Z0-9_\u00c0-\u024f])', satir_m[arama_bas:])
                if m:
                    py_s = arama_bas + m.start()
                    py_e = arama_bas + m.end()
                    sonuclar.append((
                        satir_0,
                        python_sutun_to_utf16(satir_m, py_s),
                        python_sutun_to_utf16(satir_m, py_e),
                        True,
                    ))

            def adli_blok_tara(ad, satir, sutun, govde, bagli_golge):
                # 'yakala h' ve 'süresince k': ad bloğa yerel ayrı bir değişkendir, dıştaki aynı adın kullanımlarına girmez;
                # imleç onun bildiriminde ya da bloktaki bir kullanımındaysa yalnız bu bloğunkiler döner.
                nonlocal blok_secimi
                bas = len(sonuclar)
                aranan = ad == kelime and kelime not in bagli_golge
                if aranan and satir:
                    ekle(satir, sutun, kelime, yazma=True)
                for alt in govde:
                    ad_tara(alt, bagli_golge)
                if aranan:
                    blok_sonuclari = sonuclar[bas:]
                    del sonuclar[bas:]
                    if blok_secimi is None and any(s_ == line and b_ <= character <= e_ for s_, b_, e_, _y in blok_sonuclari):
                        blok_secimi = blok_sonuclari

            def ad_tara(d, bagli_golge=frozenset()):
                if d is None:
                    return
                if isinstance(d, IslevTanimDugumu):
                    if not yerel_mi and d.ad == kelime and kelime not in bagli_golge:
                        ekle(d.satir, d.sutun, kelime, yazma=True)
                    if yerel_mi and d is yerel_fn:
                        if kelime in d.parametreler:
                            param_ekle(d, kelime)
                        for gd in d.govde:
                            ad_tara(gd, frozenset())
                        return
                    for v in (getattr(d, "varsayilanlar", None) or {}).values():
                        ad_tara(v, bagli_golge)
                    yeni_golge = set(bagli_golge) | set(d.parametreler)
                    for gd in d.govde:
                        if isinstance(gd, DegiskenTanimDugumu):
                            yeni_golge.add(gd.ad)
                    for gd in d.govde:
                        ad_tara(gd, frozenset(yeni_golge))
                elif isinstance(d, KalipTanimDugumu):
                    if not yerel_mi and d.ad == kelime and kelime not in bagli_golge:
                        ekle(d.satir, d.sutun, kelime, yazma=True)
                    for a in getattr(d, "alanlar", []):
                        if isinstance(a, (DegiskenTanimDugumu, AtamaDugumu)):
                            ad_tara(a.deger, bagli_golge)
                    for m in getattr(d, "metotlar", []):
                        if yerel_mi and m is yerel_fn:
                            if kelime in m.parametreler:
                                param_ekle(m, kelime)
                            for gd in m.govde:
                                ad_tara(gd, frozenset())
                        else:
                            yeni_golge = set(bagli_golge) | set(m.parametreler)
                            for gd in m.govde:
                                if isinstance(gd, DegiskenTanimDugumu):
                                    yeni_golge.add(gd.ad)
                            for gd in m.govde:
                                ad_tara(gd, frozenset(yeni_golge))
                elif isinstance(d, DegiskenTanimDugumu):
                    ad_tara(d.deger, bagli_golge)
                    if d.ad == kelime and kelime not in bagli_golge:
                        ekle(d.satir, d.sutun, kelime, yazma=True)
                elif isinstance(d, AtamaDugumu):
                    ad_tara(d.deger, bagli_golge)
                    if isinstance(d.hedef, DegiskenDugumu):
                        if d.hedef.ad == kelime and kelime not in bagli_golge:
                            ekle(d.hedef.satir or d.satir, d.hedef.sutun or d.sutun, kelime, yazma=True)
                    else:
                        ad_tara(d.hedef, bagli_golge)
                elif isinstance(d, DegiskenDugumu):
                    if d.ad == kelime and kelime not in bagli_golge:
                        ekle(d.satir, d.sutun, kelime, yazma=False)
                elif isinstance(d, IslevCagrisiDugumu):
                    if isinstance(d.hedef, NitelikErisimDugumu):
                        ad_tara(d.hedef.hedef, bagli_golge)
                        if not yerel_mi and d.hedef.nitelik == kelime and kelime not in bagli_golge:
                            # UFCS çağrısı (örn. x.iki())
                            k_alici = self._alici_kalibini_bul(uri, getattr(d.hedef.hedef, "ad", ""), (d.satir or 1) - 1)
                            if k_alici is None or not any(m.ad == kelime for m in getattr(k_alici, "metotlar", [])):
                                ekle(d.hedef.satir, d.hedef.sutun, kelime, yazma=False, nokta_sonrasi=True)
                    else:
                        ad_tara(d.hedef, bagli_golge)
                    for a in d.argumanlar:
                        ad_tara(a.deger if isinstance(a, AdliArgumanDugumu) else a, bagli_golge)
                elif isinstance(d, EngelliCagriDugumu):
                    ad_tara(d.cagri, bagli_golge)
                    ad_tara(d.kosul, bagli_golge)
                elif isinstance(d, AkisCagriDugumu):
                    ad_tara(d.cagri, bagli_golge)
                elif isinstance(d, ZincirCagriDugumu):
                    ad_tara(d.cagri, bagli_golge)
                    ad_tara(d.isleyici, bagli_golge)
                elif isinstance(d, NitelikErisimDugumu):
                    ad_tara(d.hedef, bagli_golge)
                elif isinstance(d, IfadeDeyimiDugumu):
                    ad_tara(d.ifade, bagli_golge)
                elif isinstance(d, (DondurDugumu, HataDondurDugumu)):
                    ad_tara(d.deger, bagli_golge)
                elif isinstance(d, IkiTerimliIslemDugumu):
                    ad_tara(d.sol, bagli_golge)
                    ad_tara(d.sag, bagli_golge)
                elif isinstance(d, TekTerimliIslemDugumu):
                    ad_tara(d.ifade, bagli_golge)
                elif isinstance(d, IcindeDugumu):
                    ad_tara(d.eleman, bagli_golge)
                    ad_tara(d.koleksiyon, bagli_golge)
                elif isinstance(d, IndeksErisimDugumu):
                    ad_tara(d.hedef, bagli_golge)
                    ad_tara(d.indeks, bagli_golge)
                elif isinstance(d, DilimDugumu):
                    for p in (d.hedef, d.baslangic, d.bitis, d.adim):
                        ad_tara(p, bagli_golge)
                elif isinstance(d, ListeDugumu):
                    for e in d.elemanlar:
                        ad_tara(e, bagli_golge)
                elif isinstance(d, ListeUreticiDugumu):
                    ad_tara(d.koleksiyon, bagli_golge)
                    ic = bagli_golge | set(d.degiskenler)
                    ad_tara(d.kosul, ic)
                    ad_tara(d.ifade, ic)
                elif isinstance(d, SozlukUreticiDugumu):
                    ad_tara(d.koleksiyon, bagli_golge)
                    ic = bagli_golge | set(d.degiskenler)
                    ad_tara(d.kosul, ic)
                    ad_tara(d.anahtar, ic)
                    ad_tara(d.deger, ic)
                elif isinstance(d, SozlukDugumu):
                    for dk, dv in d.ciftler:
                        ad_tara(dk, bagli_golge)
                        ad_tara(dv, bagli_golge)
                elif isinstance(d, BicimliMetinDugumu):
                    for p in d.parcalar:
                        if isinstance(p, Dugum):
                            ad_tara(p, bagli_golge)
                elif isinstance(d, KisaIslevDugumu):
                    for v in (getattr(d, "varsayilanlar", None) or {}).values():
                        ad_tara(v, bagli_golge)
                    ad_tara(d.govde, bagli_golge | frozenset(d.parametreler))
                elif isinstance(d, EgerDugumu):
                    ad_tara(d.kosul, bagli_golge)
                    for alt in d.govde:
                        ad_tara(alt, bagli_golge)
                    for ek_k, ek_g in d.degilse_egerler:
                        ad_tara(ek_k, bagli_golge)
                        for alt in ek_g:
                            ad_tara(alt, bagli_golge)
                    for alt in d.degilse_govde:
                        ad_tara(alt, bagli_golge)
                elif isinstance(d, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
                    ad_tara(getattr(d, "kosul", None) or getattr(d, "adet", None), bagli_golge)
                    for alt in d.govde:
                        ad_tara(alt, bagli_golge)
                elif isinstance(d, IcinDugumu):
                    for p in (d.baslangic, d.bitis, d.adim):
                        ad_tara(p, bagli_golge)
                    if d.degisken_adi == kelime and kelime not in bagli_golge:
                        ekle(d.satir, d.sutun, kelime, yazma=True)
                    for alt in d.govde:
                        ad_tara(alt, bagli_golge)
                elif isinstance(d, HerDugumu):
                    ad_tara(d.dizi_ifadesi, bagli_golge)
                    for ad in (d.degisken_adi, getattr(d, "degisken_adi2", None)):
                        if ad == kelime and kelime not in bagli_golge:
                            ekle(d.satir, d.sutun, kelime, yazma=True)
                    for alt in d.govde:
                        ad_tara(alt, bagli_golge)
                elif isinstance(d, SecimDugumu):
                    ad_tara(d.hedef, bagli_golge)
                    for dur, gov in d.durumlar:
                        ad_tara(dur, bagli_golge)
                        for alt in gov:
                            ad_tara(alt, bagli_golge)
                    for alt in d.varsayilan:
                        ad_tara(alt, bagli_golge)
                elif isinstance(d, DeneDugumu):
                    for alt in d.dene_govde:
                        ad_tara(alt, bagli_golge)
                    adli_blok_tara(d.hata_degiskeni, d.hata_satir, d.hata_sutun, d.yakala_govde, bagli_golge)
                elif isinstance(d, SuresinceDugumu):
                    ad_tara(d.kaynak, bagli_golge)
                    adli_blok_tara(d.ad, d.satir, d.sutun, d.govde, bagli_golge)
                elif isinstance(d, (YoksaDugumu, OlmazsaDugumu)):
                    ad_tara(d.sol, bagli_golge)
                    ic = bagli_golge | ({d.hata_adi} if getattr(d, "kip", None) == "yakala" and getattr(d, "hata_adi", None) else set())
                    ad_tara(d.sag, ic)
                elif isinstance(d, KosulIfadesiDugumu):
                    for dk, dv in d.dallar:
                        ad_tara(dk, bagli_golge)
                        ad_tara(dv, bagli_golge)
                    ad_tara(d.varsayilan, bagli_golge)
                elif isinstance(d, SozlesmeDugumu):
                    ad_tara(d.kosul, bagli_golge)
                    ad_tara(d.mesaj, bagli_golge)
                elif isinstance(d, KullanDugumu):
                    takma = d.takma_ad or (d.hedef.ad if isinstance(d.hedef, DegiskenDugumu) else "")
                    if not yerel_mi and takma == kelime:
                        ekle(d.satir, d.sutun, kelime, yazma=True)
                elif isinstance(d, AriGorevDugumu):
                    ad_tara(d.cagri, bagli_golge)

            blok_secimi = None
            if yerel_mi:
                ad_tara(yerel_fn, frozenset())
            else:
                for d in deyimler:
                    ad_tara(d, frozenset())
            if blok_secimi is not None:
                sonuclar[:] = blok_secimi

        # Tekilleştir ve sırala
        tekil = []
        gorulen = set()
        for item in sorted(sonuclar, key=lambda t: (t[0], t[1], not t[3])):
            anahtar = (item[0], item[1], item[2])
            if anahtar not in gorulen:
                gorulen.add(anahtar)
                tekil.append(item)
        return kelime, tekil

    def textDocument_documentHighlight(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        pos = params.get("position", {})
        _ad, ogeler = self._sembol_kullanimlari_topla(uri, pos.get("line", 0), pos.get("character", 0))
        return [
            {
                "range": {
                    "start": {"line": s, "character": b},
                    "end": {"line": s, "character": e},
                },
                "kind": 3 if yazma else 2,  # 3=Write, 2=Read
            }
            for s, b, e, yazma in ogeler
        ]

    def textDocument_references(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        pos = params.get("position", {})
        include_decl = params.get("context", {}).get("includeDeclaration", True)
        _ad, ogeler = self._sembol_kullanimlari_topla(uri, pos.get("line", 0), pos.get("character", 0))
        sonuc = []
        for s, b, e, yazma in ogeler:
            if not include_decl and yazma:
                continue
            sonuc.append({
                "uri": uri,
                "range": {
                    "start": {"line": s, "character": b},
                    "end": {"line": s, "character": e},
                },
            })
        return sonuc

    def textDocument_prepareRename(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        pos = params.get("position", {})
        line = pos.get("line", 0)
        character = pos.get("character", 0)
        ad, ogeler = self._sembol_kullanimlari_topla(uri, line, character)
        if not ad or not ogeler:
            return None
        # Salt yerleşik ad (belgede hiçbir tanımı yoksa) yeniden adlandırılamaz
        yerlesikler = varsayilan_ortami_olustur()
        if (ad in yerlesikler or ascii_katla(ad) in yerlesikler) and not any(yazma for _, _, _, yazma in ogeler):
            return None
        for s, b, e, _ in ogeler:
            if s == line and b <= character <= e:
                return {
                    "range": {
                        "start": {"line": s, "character": b},
                        "end": {"line": s, "character": e},
                    },
                    "placeholder": ad,
                }
        return None

    def textDocument_rename(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        pos = params.get("position", {})
        yeni_ad = (params.get("newName") or "").strip()
        if not yeni_ad or not re.match(r"^[a-zA-Z_\u00c0-\u024f][a-zA-Z0-9_\u00c0-\u024f]*$", yeni_ad):
            return None
        if yeni_ad in ANAHTAR_KELIMELER:
            return None
        ad, ogeler = self._sembol_kullanimlari_topla(uri, pos.get("line", 0), pos.get("character", 0))
        if not ad or not ogeler:
            return None
        yerlesikler = varsayilan_ortami_olustur()
        if (ad in yerlesikler or ascii_katla(ad) in yerlesikler) and not any(yazma for _, _, _, yazma in ogeler):
            return None
        degisiklikler = [
            {
                "range": {
                    "start": {"line": s, "character": b},
                    "end": {"line": s, "character": e},
                },
                "newText": yeni_ad,
            }
            for s, b, e, _ in ogeler
        ]
        return {"changes": {uri: degisiklikler}}

    # -------------------------------------------------------------
    # Hızlı Düzeltmeler (Code Actions / Quick Fixes)
    # -------------------------------------------------------------
    def textDocument_codeAction(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        kod = self.belgeler.get(uri, "")
        satirlar = kod.splitlines()
        tanilar = params.get("context", {}).get("diagnostics") or []
        eylemler = []

        for tani in tanilar:
            mesaj = tani.get("message", "")
            aralik = tani.get("range")
            if not aralik:
                continue
            s_no = aralik.get("start", {}).get("line", 0)
            if s_no < 0 or s_no >= len(satirlar):
                continue
            satir_m = satirlar[s_no]

            # 1. 0.7.0 eklen -> ekle / ekli
            if "'eklen' işlevi 0.7.0 sürümünde kaldırıldı." in mesaj:
                m_ek = re.search(r'(?<![a-zA-Z0-9_\u00c0-\u024f])eklen(?![a-zA-Z0-9_\u00c0-\u024f])', satir_m)
                if m_ek:
                    r_ek = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, m_ek.start())},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, m_ek.end())},
                    }
                    eylemler.append({
                        "title": "'ekle' olarak düzelt (diziyi yerinde değiştirir)",
                        "kind": "quickfix",
                        "isPreferred": True,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_ek, "newText": "ekle"}]}},
                    })
                    eylemler.append({
                        "title": "'ekli' olarak düzelt (yeni dizi döndürür)",
                        "kind": "quickfix",
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_ek, "newText": "ekli"}]}},
                    })
                continue

            # Çağrılmadan okunan işlev adı: l.uzunluk -> l.uzunluk()
            m_isl = re.search(r"'([^']+)' bir işlev: noktadan sonra parantezle çağrılır", mesaj)
            if m_isl:
                ad = m_isl.group(1)
                py_s, py_e = _ad_konumu_bul(satir_m, ad, utf16_sutun_to_python(satir_m, aralik["start"]["character"]))
                if satir_m[py_s:py_e] == ad:
                    r_isl = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_s)},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_e)},
                    }
                    eylemler.append({
                        "title": f"'.{ad}()' olarak düzelt (işlevi çağırır)",
                        "kind": "quickfix",
                        "isPreferred": "Sözlükte" not in mesaj,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_isl, "newText": f"{ad}()"}]}},
                    })

            # 2. 0.7.0 sözlükte nokta erişimi: s.a -> s["a"]
            m_soz = re.search(r'Sözlükte nokta erişimi desteklenmiyor;\s*([a-zA-Z0-9_\u00c0-\u024f]+)\["([^"]+)"\](?:\(\.\.\.\))?\s*yaz\.', mesaj)
            if m_soz:
                alici_ad, alan_ad = m_soz.group(1), m_soz.group(2)
                m_nokta = re.search(rf'(?<![a-zA-Z0-9_\u00c0-\u024f]){re.escape(alici_ad)}\s*\.\s*{re.escape(alan_ad)}(?![a-zA-Z0-9_\u00c0-\u024f])', satir_m)
                if m_nokta:
                    hedef_metin = f'{alici_ad}["{alan_ad}"]'
                    r_soz = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, m_nokta.start())},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, m_nokta.end())},
                    }
                    eylemler.append({
                        "title": f"{hedef_metin} biçimine çevir",
                        "kind": "quickfix",
                        "isPreferred": True,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_soz, "newText": hedef_metin}]}},
                    })
                continue

            # Eski iki ucu dahil dilim -> Python dilimi: '[1 .. 2]' yerine '[1:3]' (ipucu ayrıştırıcıdan gelir)
            m_dil = re.search(r"'\[[^\n]*\]' yerine '(\[[^\n]*\])' yaz\.", mesaj)
            if "Dilim artık" in mesaj and m_dil:
                py_sutun = utf16_sutun_to_python(satir_m, aralik["start"]["character"])
                ara = _koseli_parantez_araligi(satir_m, py_sutun)
                if ara:
                    r_dil = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, ara[0])},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, ara[1] + 1)},
                    }
                    eylemler.append({
                        "title": f"Python dilimine çevir: {m_dil.group(1)}",
                        "kind": "quickfix",
                        "isPreferred": True,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_dil, "newText": m_dil.group(1)}]}},
                    })
                continue

            # Çok boyutlu erişim: m[1, 2] -> m[1][2]
            if "İndeks erişimini kapatmak için ']' bekleniyordu." in mesaj and "Çok boyutlu" in mesaj:
                py_sutun = utf16_sutun_to_python(satir_m, aralik["start"]["character"])
                ara = _koseli_parantez_araligi(satir_m, py_sutun)
                if ara:
                    parcalar = _ust_duzey_virgulle_bol(satir_m[ara[0] + 1:ara[1]])
                    if len(parcalar) > 1 and all(parcalar):
                        yeni_metin = "".join(f"[{p}]" for p in parcalar)
                        r_cb = {
                            "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, ara[0])},
                            "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, ara[1] + 1)},
                        }
                        eylemler.append({
                            "title": f"{yeni_metin} biçimine çevir",
                            "kind": "quickfix",
                            "isPreferred": True,
                            "diagnostics": [tani],
                            "edit": {"changes": {uri: [{"range": r_cb, "newText": yeni_metin}]}},
                        })
                continue

            # 3. İngilizce -> Türkçe önerisi
            m_ing = (re.search(r"İngilizce '([^']+)' yerine Türkçe '([^']+)' kullanmalısın", mesaj)
                     or re.search(r"Petek'te `([^`]+)` yerine `([^`]+)` kullanılır", mesaj))
            if m_ing and re.search(r"\([^)]", m_ing.group(2)):
                continue  # 'birleştir(dizi, ayraç)': argümanların sırası da değişir, elle düzeltilir
            if m_ing:
                eski, yeni = m_ing.group(1), m_ing.group(2)
                py_s, py_e = _ad_konumu_bul(satir_m, eski, utf16_sutun_to_python(satir_m, aralik["start"]["character"]))
                if satir_m[py_s:py_e] == eski:
                    r_ing = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_s)},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_e)},
                    }
                    eylemler.append({
                        "title": f"Türkçe '{yeni}' olarak değiştir",
                        "kind": "quickfix",
                        "isPreferred": True,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_ing, "newText": yeni}]}},
                    })
                continue

            # Metotta 'bu.' yazılmadan kullanılan alan ya da metot adı
            m_uye = re.search(r"'([^']+)' bu kalıbın (?:alanı|metodu); metot içinde 'bu\.", mesaj)
            if m_uye:
                eski = m_uye.group(1)
                py_s, py_e = _ad_konumu_bul(satir_m, eski, utf16_sutun_to_python(satir_m, aralik["start"]["character"]))
                if satir_m[py_s:py_e] == eski:
                    r_uye = {
                        "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_s)},
                        "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_e)},
                    }
                    eylemler.append({
                        "title": f"'bu.{eski}' olarak düzelt",
                        "kind": "quickfix",
                        "isPreferred": True,
                        "diagnostics": [tani],
                        "edit": {"changes": {uri: [{"range": r_uye, "newText": f"bu.{eski}"}]}},
                    })
                continue

            # 4. Yazım hatası önerisi ("Bunu mu demek istedin: '...'")
            m_yazim = re.search(r"Bunu mu demek istedin: '([^']+)'", mesaj)
            if m_yazim:
                oneri = m_yazim.group(1)
                m_ad = re.search(
                    r"'([^']+)' (?:tanımlı değil\. Bunu mu|adında bir (?:değişken ya da işlev tanımlanmamış|alan tanımlanmamış|"
                    r"üye bulunamadı|alan veya metot bulunamadı))", mesaj
                )
                if m_ad:
                    eski = m_ad.group(1)
                    py_s, py_e = _ad_konumu_bul(satir_m, eski, utf16_sutun_to_python(satir_m, aralik["start"]["character"]))
                    if satir_m[py_s:py_e] == eski:
                        r_y = {
                            "start": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_s)},
                            "end": {"line": s_no, "character": python_sutun_to_utf16(satir_m, py_e)},
                        }
                        eylemler.append({
                            "title": f"'{oneri}' olarak düzelt",
                            "kind": "quickfix",
                            "isPreferred": True,
                            "diagnostics": [tani],
                            "edit": {"changes": {uri: [{"range": r_y, "newText": oneri}]}},
                        })

        return eylemler

    # -------------------------------------------------------------
    # Satır İçi İpuçları (Inlay Hints)
    # -------------------------------------------------------------
    def textDocument_inlayHint(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        kod = self.belgeler.get(uri, "")
        if not kod:
            return []

        req_range = params.get("range") or {}
        bas_satir = req_range.get("start", {}).get("line", 0)
        bit_satir = req_range.get("end", {}).get("line", 10**9)

        try:
            coz = SozcukCozumleyici(kod, dosya_adi=uri)
            ayr = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=uri, kaynak_kod=coz.kaynak_kod)
            ast = _lsp_icin_ac(ayr.ayristir())
            deyimler = ast.deyimler if hasattr(ast, "deyimler") else []
        except Exception:
            return []

        satirlar = kod.splitlines()
        islevler = {d.ad: d for d in deyimler if isinstance(d, IslevTanimDugumu)}
        kaliplar = {d.ad: d for d in deyimler if isinstance(d, KalipTanimDugumu)}
        kalip_adlari = set(kaliplar.keys())
        ornek_kaliplar = self._belge_kalip_ornekleri(uri, list(kaliplar.values()))
        ipuclari = []

        def param_adlari_bul(cagri):
            if isinstance(cagri.hedef, DegiskenDugumu):
                ad = cagri.hedef.ad
                if ad in ("yazdır", "yazdir", "yaz", "dizi", "liste"):
                    return None
                if ad in islevler:
                    return list(islevler[ad].parametreler)
                if ad in kaliplar:
                    k = kaliplar[ad]
                    kurucu = self._kalip_kurucusu(k, kod)
                    if kurucu is not None:
                        return [p for idx, p in enumerate(kurucu.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                    return [b[0] for a in getattr(k, "alanlar", []) for b in [self._kalip_alan_bilgisi(a)] if b]
                p_bilgi = YERLESIK_PARAMETRELERI.get(ad) or YERLESIK_PARAMETRELERI.get(ascii_katla(ad))
                if p_bilgi:
                    return [p for p, _ in p_bilgi]
            elif isinstance(cagri.hedef, NitelikErisimDugumu):
                n_ad = cagri.hedef.nitelik
                alici_ad = getattr(cagri.hedef.hedef, "ad", None)
                k_ad = ornek_kaliplar.get(alici_ad) if alici_ad else None
                if k_ad and k_ad in kaliplar:
                    for m in getattr(kaliplar[k_ad], "metotlar", []):
                        if m.ad == n_ad:
                            return [p for idx, p in enumerate(m.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                if n_ad in islevler:
                    return list(islevler[n_ad].parametreler)[1:]
                p_bilgi = YERLESIK_PARAMETRELERI.get(n_ad) or YERLESIK_PARAMETRELERI.get(ascii_katla(n_ad))
                if p_bilgi and len(p_bilgi) > 1:
                    return [p for p, _ in p_bilgi[1:]]
            return None

        def gez(d):
            if d is None:
                return
            if isinstance(d, DegiskenTanimDugumu):
                sat_0 = (d.satir or 1) - 1
                if d.tur is None and bas_satir <= sat_0 <= bit_satir and 0 <= sat_0 < len(satirlar):
                    tahmin = self._ifade_tur_tahmini(d.deger, kalip_adlari)
                    if tahmin and tahmin != "boş":
                        satir_m = satirlar[sat_0]
                        py_s, py_e = _ad_konumu_bul(satir_m, d.ad, max(0, (d.sutun or 1) - 1))
                        if satir_m[py_s:py_e] == d.ad:
                            ipuclari.append({
                                "position": {"line": sat_0, "character": python_sutun_to_utf16(satir_m, py_e)},
                                "label": f": {tahmin}",
                                "kind": 1,  # Type
                                "paddingLeft": False,
                                "paddingRight": False,
                            })
                gez(d.deger)
            elif isinstance(d, IslevCagrisiDugumu):
                gez(d.hedef)
                p_adlari = param_adlari_bul(d)
                konumsal = [a for a in d.argumanlar if not isinstance(a, AdliArgumanDugumu)]
                if p_adlari and len(konumsal) >= 2:
                    for idx, arg in enumerate(konumsal):
                        if idx >= len(p_adlari):
                            break
                        p_ad = p_adlari[idx]
                        if isinstance(arg, DegiskenDugumu) and arg.ad == p_ad:
                            continue
                        a_sat = (getattr(arg, "satir", 0) or 0) - 1
                        a_sut = (getattr(arg, "sutun", 0) or 0) - 1
                        if bas_satir <= a_sat <= bit_satir and 0 <= a_sat < len(satirlar) and a_sut >= 0:
                            satir_m = satirlar[a_sat]
                            ipuclari.append({
                                "position": {"line": a_sat, "character": python_sutun_to_utf16(satir_m, a_sut)},
                                "label": f"{p_ad}:",
                                "kind": 2,  # Parameter
                                "paddingRight": True,
                            })
                for a in d.argumanlar:
                    gez(a.deger if isinstance(a, AdliArgumanDugumu) else a)
            elif isinstance(d, EngelliCagriDugumu):
                gez(d.cagri)
                gez(d.kosul)
            elif isinstance(d, AkisCagriDugumu):
                gez(d.cagri)
            elif isinstance(d, ZincirCagriDugumu):
                gez(d.cagri)
                gez(d.isleyici)
            elif isinstance(d, IslevTanimDugumu):
                for gd in d.govde:
                    gez(gd)
            elif isinstance(d, KalipTanimDugumu):
                for m in getattr(d, "metotlar", []):
                    gez(m)
            elif isinstance(d, AtamaDugumu):
                gez(d.hedef)
                gez(d.deger)
            elif isinstance(d, IfadeDeyimiDugumu):
                gez(d.ifade)
            elif isinstance(d, (DondurDugumu, HataDondurDugumu)):
                gez(d.deger)
            elif isinstance(d, IkiTerimliIslemDugumu):
                gez(d.sol)
                gez(d.sag)
            elif isinstance(d, TekTerimliIslemDugumu):
                gez(d.ifade)
            elif isinstance(d, EgerDugumu):
                gez(d.kosul)
                for alt in d.govde:
                    gez(alt)
                for ek_k, ek_g in d.degilse_egerler:
                    gez(ek_k)
                    for alt in ek_g:
                        gez(alt)
                for alt in d.degilse_govde:
                    gez(alt)
            elif isinstance(d, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
                gez(getattr(d, "kosul", None) or getattr(d, "adet", None))
                for alt in d.govde:
                    gez(alt)
            elif isinstance(d, (IcinDugumu, HerDugumu)):
                for alt in d.govde:
                    gez(alt)
            elif isinstance(d, ListeDugumu):
                for e in d.elemanlar:
                    gez(e)
            elif isinstance(d, SozlukDugumu):
                for dk, dv in d.ciftler:
                    gez(dk)
                    gez(dv)
            elif isinstance(d, SozlukUreticiDugumu):
                gez(d.koleksiyon)
                gez(d.kosul)
                gez(d.anahtar)
                gez(d.deger)
            elif isinstance(d, BicimliMetinDugumu):
                for p in d.parcalar:
                    if isinstance(p, Dugum):
                        gez(p)
            elif isinstance(d, KisaIslevDugumu):
                gez(d.govde)

        for d in deyimler:
            gez(d)

        return ipuclari

    # -------------------------------------------------------------
    # Belge Biçimlendirme (Document Formatting)
    # -------------------------------------------------------------
    @staticmethod
    def _kod_satiri_bicimlendir(satir, tab_boyutu=4, bosluk_kullan=True):
        """Tek bir Petek kod satırını metinleri ve yorumları koruyarak düzenler."""
        ham = satir.rstrip()
        if not ham:
            return ""

        # Girintiyi koru / sekmeleri dönüştür
        girinti_len = len(ham) - len(ham.lstrip(" \t"))
        ham_girinti = ham[:girinti_len]
        if bosluk_kullan:
            girinti = ham_girinti.replace("\t", " " * tab_boyutu)
        else:
            girinti = ham_girinti
        govde = ham[girinti_len:]

        if govde.startswith("#"):
            return girinti + govde

        # Parçala: metinler, satır içi yorumlar ve kod parçaları
        parcalar = []
        i = 0
        n = len(govde)
        kod_bas = 0
        while i < n:
            ch = govde[i]
            if ch == "#":
                if i > kod_bas:
                    parcalar.append(("kod", govde[kod_bas:i]))
                parcalar.append(("yorum", govde[i:]))
                kod_bas = n
                break
            if ch == "/" and i + 1 < n and govde[i + 1] == "*":
                bit = govde.find("*/", i + 2)
                if bit != -1:
                    if i > kod_bas:
                        parcalar.append(("kod", govde[kod_bas:i]))
                    parcalar.append(("blok_yorum", govde[i:bit + 2]))
                    i = bit + 2
                    kod_bas = i
                    continue
            if ch in ('"', "'"):
                # 2'şer gibi üleştirme sayısındaki tek tırnağı metin sanma
                if ch == "'" and i > 0 and govde[i - 1].isdigit():
                    i += 1
                    continue
                if i > kod_bas:
                    parcalar.append(("kod", govde[kod_bas:i]))
                t_bas = i
                tirnak = ch
                i += 1
                kacis = False
                while i < n:
                    if kacis:
                        kacis = False
                    elif govde[i] == "\\":
                        kacis = True
                    elif govde[i] == tirnak:
                        i += 1
                        break
                    i += 1
                parcalar.append(("metin", govde[t_bas:i]))
                kod_bas = i
                continue
            i += 1
        if kod_bas < n:
            parcalar.append(("kod", govde[kod_bas:]))

        def kod_parca_duzenle(metin):
            # Virgülden önceki gereksiz boşluğu sil, sonra tek boşluk koy
            metin = re.sub(r"\s*,\s*", ", ", metin)
            # İki karakterli/üç karakterli ikili işleçlerin etrafında tek boşluk
            metin = re.sub(r"\s*(\*\*=|//=|==|!=|<=|>=|\+=|-=|\*=|/=|%=|=>|\|>|->)\s*", r" \1 ", metin)
            # Tek '=' etrafında tek boşluk (==, !=, <=, >=, +=, -=, *=, /=, %=, => hariç)
            metin = re.sub(r"(?<![=!<>+\-*/%])\s*=\s*(?![=>])", " = ", metin)
            # Parantez iç kenarlarındaki fazlalık boşlukları temizle
            metin = re.sub(r"\(\s+", "(", metin)
            metin = re.sub(r"\s+\)", ")", metin)
            metin = re.sub(r"\[\s+", "[", metin)
            metin = re.sub(r"\s+\]", "]", metin)
            return metin

        sonuc_parcalar = []
        for idx, (tur, icerik) in enumerate(parcalar):
            if tur == "kod":
                duz = kod_parca_duzenle(icerik)
                # Bir sonraki parça metinse ve kod ',' veya işleçle bitiyorsa boşluğu koru;
                # satır sonuysa sondaki boşluğu kırp
                if idx == len(parcalar) - 1:
                    duz = duz.rstrip()
                elif parcalar[idx + 1][0] == "yorum":
                    duz = duz.rstrip() + "  "
                sonuc_parcalar.append(duz)
            else:
                sonuc_parcalar.append(icerik)

        return (girinti + "".join(sonuc_parcalar)).rstrip()

    def textDocument_formatting(self, params):
        uri = params.get("textDocument", {}).get("uri", "")
        kod = self.belgeler.get(uri, "")
        if not kod:
            return []

        secenekler = params.get("options") or {}
        tab_boyutu = int(secenekler.get("tabSize", 4) or 4)
        bosluk_kullan = bool(secenekler.get("insertSpaces", True))

        satirlar = kod.splitlines()
        yeni_satirlar = []
        blok_yorumda = False
        bos_sayac = 0

        for satir in satirlar:
            if blok_yorumda:
                yeni_satirlar.append(satir.rstrip())
                if "*/" in satir:
                    blok_yorumda = False
                bos_sayac = 0
                continue
            if "/*" in satir and "*/" not in satir:
                yeni_satirlar.append(satir.rstrip())
                blok_yorumda = True
                bos_sayac = 0
                continue

            duz = self._kod_satiri_bicimlendir(satir, tab_boyutu=tab_boyutu, bosluk_kullan=bosluk_kullan)
            if duz == "":
                bos_sayac += 1
                if bos_sayac <= 2:
                    yeni_satirlar.append("")
            else:
                bos_sayac = 0
                yeni_satirlar.append(duz)

        while yeni_satirlar and yeni_satirlar[-1] == "":
            yeni_satirlar.pop()

        yeni_kod = ("\n".join(yeni_satirlar) + "\n") if yeni_satirlar else ""
        if yeni_kod == kod:
            return []

        son_satir_idx = max(0, len(satirlar) - 1)
        son_sutun = python_sutun_to_utf16(satirlar[-1], len(satirlar[-1])) if satirlar else 0
        if kod.endswith("\n"):
            son_satir_idx = len(satirlar)
            son_sutun = 0

        return [{
            "range": {
                "start": {"line": 0, "character": 0},
                "end": {"line": son_satir_idx, "character": son_sutun},
            },
            "newText": yeni_kod,
        }]


def lsp_baslat(girdi_akisi=None, cikti_akisi=None):
    """Petek Dil Sunucusunu başlatır ve son çıkış kodunu döndürür."""
    sunucu = PetekDilSunucusu(girdi_akisi=girdi_akisi, cikti_akisi=cikti_akisi)
    return sunucu.calistir()


if __name__ == "__main__":
    sys.exit(lsp_baslat())
