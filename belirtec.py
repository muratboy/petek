"""
Petek Programlama Dili - Belirteç (Token) ve Sözcük Çözümleyici (Lexer) Modülü
"""

import sys
import os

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

from enum import Enum, auto
from decimal import Decimal
import difflib
import re
from petek.hata import SozcukHatasi, oneri_cumlesi


def turkce_kucuk(metin):
    """Türkçe büyük/küçük harf dönüşümünü doğru yapar (I -> ı, İ -> i)."""
    if 'Σ' in metin:  # lower() sözcük sonundaki 'Σ'yı başka harfe çevirir; dönüşüm harf harftir
        return ''.join({'I': 'ı', 'İ': 'i'}.get(c, c.lower()) for c in metin)
    return metin.replace('I', 'ı').replace('İ', 'i').lower()


_ASCII_KATLAMA = str.maketrans('çğıöşü', 'cgiosu')


def ascii_katla(metin):
    """Türkçe karakterleri ASCII eşdeğerlerine katlar (ç→c, ğ→g, ı→i, ö→o, ş→s, ü→u)."""
    return turkce_kucuk(str(metin)).translate(_ASCII_KATLAMA)


def gizli_oge_adi(satir, sutun):
    """'her (x, y) içinde l' döngüsünün öğeyi bağladığı ad. Kullanıcı yazmadığı için öneride ve kabukta gösterilmez."""
    return f"_öğe_{satir}_{sutun}"


def gizli_ad_mi(ad):
    return re.fullmatch(r"_öğe_\d+_\d+", ad) is not None


class BelirtecTuru(Enum):
    # Değer Tipleri
    SAYI = auto()
    METIN = auto()
    TANIMLAYICI = auto()

    # Anahtar Kelimeler
    DEGISKEN = auto()       # değişken
    SABIT = auto()          # sabit
    EGER = auto()           # eğer
    ISE = auto()            # ise
    DEGILSE = auto()        # değilse, yoksa
    IKEN = auto()           # iken
    DONGU = auto()          # döngü
    ICIN = auto()           # için
    ICINDE = auto()         # içinde
    ICINDEN = auto()        # içinden
    ARASI = auto()          # arası, arasında
    HER = auto()            # her
    KADAR = auto()          # kadar
    ADIM = auto()           # adım
    KEZ = auto()            # kez
    TEKRARLA = auto()       # tekrarla
    SUREKLI = auto()        # sürekli, surekli
    OLANA = auto()          # olana
    YAP = auto()            # yap
    ISLEV = auto()          # işlev, fonksiyon
    DONDUR = auto()         # döndür
    SON = auto()            # son
    KIR = auto()            # kır (break)
    DEVAM = auto()          # devam (continue)
    DOGRU = auto()          # doğru (True)
    YANLIS = auto()         # yanlış (False)
    BOS = auto()            # boş, yok (None)
    BOSSA = auto()          # boşsa (null-coalescing)
    VE = auto()             # ve
    VEYA = auto()           # veya
    DEGIL = auto()          # değil (not)
    KOVAN = auto()          # kovan
    KULLAN = auto()         # kullan
    OLARAK = auto()         # olarak
    GORE = auto()           # göre, gore
    DEGERINE = auto()       # değerine, degerine
    SEC = auto()            # seç, sec
    DURUM = auto()          # durum
    DENE = auto()           # dene
    YAKALA = auto()         # yakala
    AKSILIK = auto()        # aksilik
    OLURSA = auto()         # olursa
    OK = auto()             # ->
    BORU = auto()           # |>
    KISA_ISLEV = auto()     # => (isimsiz işlev: n => n * 2)
    KALIP = auto()          # kalıp, kalip
    HUCRE = auto()          # hücre, hucre
    BU = auto()             # bu
    KENDISI = auto()        # kendisi
    ARI = auto()            # arı, ari
    BASLAT = auto()         # başlat, baslat

    # İşleçler (Operatörler)
    ARTI = auto()           # +
    EKSI = auto()           # -
    CARPI = auto()          # *
    BOLU = auto()           # /
    TAM_BOLU = auto()       # //
    MOD = auto()            # %
    US = auto()             # ** (üs)

    ATAMA = auto()          # =
    ARTI_ATAMA = auto()     # +=
    EKSI_ATAMA = auto()     # -=
    CARPI_ATAMA = auto()    # *=
    BOLU_ATAMA = auto()     # /=
    TAM_BOLU_ATAMA = auto() # //=
    MOD_ATAMA = auto()      # %=
    US_ATAMA = auto()       # **=

    # Karşılaştırma İşleçleri
    ESIT = auto()           # ==
    ESIT_DEGIL = auto()     # !=
    KUCUK = auto()          # <
    KUCUK_ESIT = auto()     # <=
    BUYUK = auto()          # >
    BUYUK_ESIT = auto()     # >=

    # Noktalama İşaretleri
    SOL_PARANTEZ = auto()   # (
    SAG_PARANTEZ = auto()   # )
    SOL_KOSELI = auto()     # [
    SAG_KOSELI = auto()     # ]
    SOL_SUSLU = auto()      # {
    SAG_SUSLU = auto()      # }
    VIRGUL = auto()         # ,
    IKI_NOKTA = auto()      # :
    NOKTA_NOKTA = auto()    # ..
    NOKTA = auto()          # .

    GIRINTI = auto()        # Girinti (Indent)
    CIKINTI = auto()        # Çıkıntı (Dedent)
    YENI_SATIR = auto()     # \n
    DOSYA_SONU = auto()     # EOF


_TEMEL_ANAHTAR_KELIMELER = {
    "değişken": BelirtecTuru.DEGISKEN,
    "sabit": BelirtecTuru.SABIT,
    "eğer": BelirtecTuru.EGER,
    "ise": BelirtecTuru.ISE,
    "değilse": BelirtecTuru.DEGILSE,
    "yoksa": BelirtecTuru.DEGILSE,
    "iken": BelirtecTuru.IKEN,
    "döngü": BelirtecTuru.DONGU,
    "için": BelirtecTuru.ICIN,
    "içinde": BelirtecTuru.ICINDE,
    "içinden": BelirtecTuru.ICINDEN,
    "içindeki": BelirtecTuru.ICINDEN,
    "arası": BelirtecTuru.ARASI,
    "arasında": BelirtecTuru.ARASI,
    "her": BelirtecTuru.HER,
    "kadar": BelirtecTuru.KADAR,
    "adım": BelirtecTuru.ADIM,
    "kez": BelirtecTuru.KEZ,
    "tekrarla": BelirtecTuru.TEKRARLA,
    "sürekli": BelirtecTuru.SUREKLI,
    "olana": BelirtecTuru.OLANA,
    "yap": BelirtecTuru.YAP,
    "işlev": BelirtecTuru.ISLEV,
    "fonksiyon": BelirtecTuru.ISLEV,
    "döndür": BelirtecTuru.DONDUR,
    "son": BelirtecTuru.SON,
    "kır": BelirtecTuru.KIR,
    "devam": BelirtecTuru.DEVAM,
    "doğru": BelirtecTuru.DOGRU,
    "yanlış": BelirtecTuru.YANLIS,
    "boş": BelirtecTuru.BOS,
    "yok": BelirtecTuru.BOS,
    "boşsa": BelirtecTuru.BOSSA,
    "ve": BelirtecTuru.VE,
    "veya": BelirtecTuru.VEYA,
    "değil": BelirtecTuru.DEGIL,
    "kovan": BelirtecTuru.KOVAN,
    "kullan": BelirtecTuru.KULLAN,
    "olarak": BelirtecTuru.OLARAK,
    "göre": BelirtecTuru.GORE,
    "değerine": BelirtecTuru.DEGERINE,
    "seç": BelirtecTuru.SEC,
    "durum": BelirtecTuru.DURUM,
    "dene": BelirtecTuru.DENE,
    "yakala": BelirtecTuru.YAKALA,
    "aksilik": BelirtecTuru.AKSILIK,
    "olursa": BelirtecTuru.OLURSA,

    # Kalıp ve Nesne Yapısı
    "kalıp": BelirtecTuru.KALIP,
    "hücre": BelirtecTuru.HUCRE,
    "bu": BelirtecTuru.BU,
    "kendisi": BelirtecTuru.KENDISI,

    # Eşzamanlılık (Arı Görevleri)
    "arı": BelirtecTuru.ARI,
    "başlat": BelirtecTuru.BASLAT,

    # İşlev Alternatifleri
    "görev": BelirtecTuru.ISLEV,
    "eylem": BelirtecTuru.ISLEV,
    "işlem": BelirtecTuru.ISLEV,

    # Dönüş Alternatifleri
    "ver": BelirtecTuru.DONDUR,
    "üret": BelirtecTuru.DONDUR,
}

ANAHTAR_KELIMELER = {}
for _k, _tur in _TEMEL_ANAHTAR_KELIMELER.items():
    ANAHTAR_KELIMELER[_k] = _tur
    ANAHTAR_KELIMELER[ascii_katla(_k)] = _tur


# Yumuşak (bağlamsal) anahtar kelimeler
# Yalnızca yapının beklendiği konumda anahtar kelimedir; başka her yerde sıradan ad olarak kullanılabilir.
_TEMEL_YUMUSAK_KELIMELER = {
    "son",
    "adım",
    "kadar",
    "kez",
    "tekrarla",
    "sürekli",
    "olana",
    "her",
    "arası",
    "arasında",
    "yap",
    "döngü",
    "görev",
    "eylem",
    "işlem",
    "fonksiyon",
    "ver",
    "üret",
    "seç",
    "durum",
    "göre",
    "değerine",
    "kovan",
    "hücre",
    "arı",
    "başlat",
    "aksilik",
    "olursa",
    "bu",
    "kendisi",
    "olarak",
    "döndürür",
}
YUMUSAK_KELIMELER = {es for k in _TEMEL_YUMUSAK_KELIMELER for es in (k, ascii_katla(k))}


# Sert (her zaman ayrılmış) anahtar kelimeler
# Ad (değişken, işlev adı, parametre vb.) olarak kullanılamazlar.
_TEMEL_SERT_KELIMELER = {
    "eğer",
    "ise",
    "değilse",
    "yoksa",
    "iken",
    "için",
    "içinde",
    "içinden",
    "içindeki",
    "ve",
    "veya",
    "değil",
    "doğru",
    "yanlış",
    "boş",
    "yok",
    "boşsa",
    "işlev",
    "döndür",
    "kır",
    "devam",
    "dene",
    "yakala",
    "kalıp",
    "değişken",
    "sabit",
    "kullan",
}
SERT_KELIMELER = {es for k in _TEMEL_SERT_KELIMELER for es in (k, ascii_katla(k))}


# Dilde yeri olmayan karakterlerin ipuçları: çoğu, bir web sayfasından ya da belgeden yapıştırılan koddan gelir.
GORUNMEZ_KARAKTERLER = "\u00a0\u00ad\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a" \
    "\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u202f\u205f\u2060\u3000\ufeff"
GORUNMEZ_IPUCU = "Başka bir yerden yapıştırılan kodda olur: bu karakteri sil, gerekiyorsa yerine klavyeden boşluk yaz."
KARAKTER_IPUCLARI = {
    **dict.fromkeys("“”„‟«»", "Metin düz tırnakla yazılır: \"Merhaba\". Kıvrık tırnak, başka bir yerden yapıştırılan kodda olur."),
    **dict.fromkeys("‘’‚‛´", "Metin düz tırnakla yazılır: 'Merhaba'. Kıvrık tırnak, başka bir yerden yapıştırılan kodda olur."),
    **dict.fromkeys("‐‑‒–—−", "Eksi işareti klavyedeki `-` ile yazılır."),
    "`": "Metin çift ya da tek tırnakla yazılır; değerler \"{ad}\" gibi yerleştirilir.",
    "&": "Koşullar `ve` ile birleştirilir: a ve b. Bit düzeyinde ve için bit_ve(a, b) kullan.",
    "?": "Koşula bağlı değer `koşul ise a yoksa b` biçiminde yazılır.",
    "~": "Bit düzeyinde değil için bit_değil(a) kullan.",
    "\\": "Satırı bölmek için ters bölü gerekmez: uzun ifadeyi parantez içine al.",
    "$": "Adların önüne `$` yazılmaz.",
    "×": "Çarpma `*` ile yazılır.", "÷": "Bölme `/` ile yazılır.", "√": "Karekök için karekök(x) kullan.",
    "≥": "'Büyük ya da eşit' `>=` ile yazılır.", "≤": "'Küçük ya da eşit' `<=` ile yazılır.", "≠": "'Eşit değil' `!=` ile yazılır.",
    "→": "Akış `->` ile yazılır.", "…": "Aralık iki noktayla yazılır: 1 .. 10",
}


# Kelime tabanlı üleştirme sözlüğü (bağlamsal adım kısayolu; TANIMLAYICI olarak kalır)
_TEMEL_ULESTIRME_SOZLUGU = {
    "birer": 1, "ikişer": 2, "üçer": 3, "dörder": 4, "beşer": 5,
    "altışar": 6, "yedişer": 7, "sekizer": 8, "dokuzar": 9, "onar": 10,
    "yirmişer": 20, "otuzar": 30, "kırkar": 40, "ellişer": 50,
    "altmışar": 60, "yetmişer": 70, "seksener": 80, "doksanar": 90,
    "yüzer": 100, "biner": 1000,
}

ULESTIRME_SOZLUGU = {}
for _uk, _ud in _TEMEL_ULESTIRME_SOZLUGU.items():
    ULESTIRME_SOZLUGU[_uk] = _ud
    ULESTIRME_SOZLUGU[ascii_katla(_uk)] = _ud


# Metinde \{ ve \} ile kaçırılmış süslü parantezlerin yer tutucuları (Unicode özel kullanım alanı)
KACIS_SUSLU = {'{': '\uE000', '}': '\uE001'}


class Belirtec:
    """Tek bir sözcük belirteci."""
    def __init__(self, tur, deger, satir, sutun):
        self.tur = tur
        self.deger = deger
        self.satir = satir
        self.sutun = sutun

    def __repr__(self):
        return f"Belirtec({self.tur.name}, {repr(self.deger)}, satır={self.satir}, sütun={self.sutun})"


import textwrap
import unicodedata


class SozcukCozumleyici:
    """Kaynak kodu belirteçlerine (token) ayıran sınıf."""
    def __init__(self, kaynak_kod, dosya_adi="<kod>"):
        self.kaynak_kod = unicodedata.normalize("NFC", textwrap.dedent(kaynak_kod))
        self.dosya_adi = dosya_adi
        self.uzunluk = len(self.kaynak_kod)
        self.imlec = 0
        self.satir = 1
        self.sutun = 1
        self.belirtecler = []
        self._yorum_girintisi = {}  # satır -> o satırın başındaki '/* ... */' yorumunun sütunu

    def _mevcut_karakter(self):
        if self.imlec < self.uzunluk:
            return self.kaynak_kod[self.imlec]
        return None

    def _sonraki_karakter(self, kac=1):
        hedef = self.imlec + kac
        if hedef < self.uzunluk:
            return self.kaynak_kod[hedef]
        return None

    def _ilerle(self):
        ch = self._mevcut_karakter()
        self.imlec += 1
        if ch == '\n':
            self.satir += 1
            self.sutun = 1
        elif ch == '\t':
            # Tab durağını 4 boşluğa hizalayalım
            self.sutun += 4 - ((self.sutun - 1) % 4)
        else:
            self.sutun += 1
        return ch

    def belirtecleri_al(self):
        while self._mevcut_karakter() is not None:
            ch = self._mevcut_karakter()

            # Boşluklar (yeni satır hariç)
            if ch in (' ', '\t', '\r'):
                self._ilerle()
                continue

            # Yorum satırları (#)
            if ch == '#':
                while self._mevcut_karakter() is not None and self._mevcut_karakter() != '\n':
                    self._ilerle()
                continue

            # Çok satırlı yorum /* ... */
            if ch == '/' and self._sonraki_karakter() == '*':
                s_satir, s_sutun = self.satir, self.sutun
                self._ilerle()
                self._ilerle()
                kapandi = False
                while self._mevcut_karakter() is not None:
                    if self._mevcut_karakter() == '*' and self._sonraki_karakter() == '/':
                        self._ilerle()
                        self._ilerle()
                        kapandi = True
                        break
                    self._ilerle()
                if not kapandi:
                    raise SozcukHatasi(
                        mesaj="Kapatılmamış çok satırlı yorum ('/*').",
                        satir=s_satir,
                        sutun=s_sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu="Çok satırlı yorumu bitirmek için '*/' eklemeyi unutma."
                    )
                if not (self.belirtecler and self.belirtecler[-1].satir == s_satir):  # '    /* not */ yaz(1)': girinti yorumunkidir
                    self._yorum_girintisi[self.satir] = self._yorum_girintisi.get(s_satir, s_sutun)
                continue

            # Yeni Satır
            if ch == '\n':
                s_satir, s_sutun = self.satir, self.sutun
                self._ilerle()
                # Arka arkaya gelen gerçek yeni satırları teke indirelim (';' sonrası '\n' korunur)
                if not self.belirtecler or self.belirtecler[-1].tur != BelirtecTuru.YENI_SATIR or self.belirtecler[-1].deger != '\n':
                    self.belirtecler.append(Belirtec(BelirtecTuru.YENI_SATIR, '\n', s_satir, s_sutun))
                continue

            # Sayı (Tamsayı veya Ondalıklı); yalnız ASCII rakam ('²'.isdigit() de doğru döner)
            if '0' <= ch <= '9':
                self._sayi_oku()
                continue

            # Tanımlayıcı veya Anahtar Kelime (Türkçe harfler dahil)
            if ch.isalpha() or ch == '_':
                self._tanimlayici_oku()
                continue

            # Metin ("..." veya '...')
            if ch in ('"', "'"):
                self._metin_oku()
                continue

            # İki karakterli veya tek karakterli işleçler
            s_satir, s_sutun = self.satir, self.sutun

            # .. (Aralık)
            if ch == '.' and self._sonraki_karakter() == '.':
                self._ilerle()
                self._ilerle()
                self.belirtecler.append(Belirtec(BelirtecTuru.NOKTA_NOKTA, "..", s_satir, s_sutun))
                continue

            # Nokta .
            if ch == '.':
                self._ilerle()
                self.belirtecler.append(Belirtec(BelirtecTuru.NOKTA, ".", s_satir, s_sutun))
                continue

            # == ve =
            if ch == '=':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.ESIT, "==", s_satir, s_sutun))
                elif self._mevcut_karakter() == '>':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.KISA_ISLEV, "=>", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.ATAMA, "=", s_satir, s_sutun))
                continue

            # !=
            if ch == '!':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.ESIT_DEGIL, "!=", s_satir, s_sutun))
                else:
                    # ! tek başına mantıksal DEĞİL olarak da kullanılabilir
                    self.belirtecler.append(Belirtec(BelirtecTuru.DEGIL, "!", s_satir, s_sutun))
                continue

            # < ve <=
            if ch == '<':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.KUCUK_ESIT, "<=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.KUCUK, "<", s_satir, s_sutun))
                continue

            # > ve >=
            if ch == '>':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.BUYUK_ESIT, ">=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.BUYUK, ">", s_satir, s_sutun))
                continue

            # +, +=
            if ch == '+':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.ARTI_ATAMA, "+=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.ARTI, "+", s_satir, s_sutun))
                continue

            # -, -=, ->
            if ch == '-':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.EKSI_ATAMA, "-=", s_satir, s_sutun))
                elif self._mevcut_karakter() == '>':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.OK, "->", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.EKSI, "-", s_satir, s_sutun))
                continue

            # |, |>
            if ch == '|':
                self._ilerle()
                if self._mevcut_karakter() == '>':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.BORU, "|>", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.BORU, "|", s_satir, s_sutun))
                continue

            # **, **=, *, *= (üs işleci Python'daki gibi '**'; karar: 2026-11-26)
            if ch == '*':
                self._ilerle()
                if self._mevcut_karakter() == '*':
                    self._ilerle()
                    if self._mevcut_karakter() == '=':
                        self._ilerle()
                        self.belirtecler.append(Belirtec(BelirtecTuru.US_ATAMA, "**=", s_satir, s_sutun))
                    else:
                        self.belirtecler.append(Belirtec(BelirtecTuru.US, "**", s_satir, s_sutun))
                elif self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.CARPI_ATAMA, "*=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.CARPI, "*", s_satir, s_sutun))
                continue

            # /, //, //=, /=
            if ch == '/':
                self._ilerle()
                if self._mevcut_karakter() == '/':
                    self._ilerle()
                    if self._mevcut_karakter() == '=':
                        self._ilerle()
                        self.belirtecler.append(Belirtec(BelirtecTuru.TAM_BOLU_ATAMA, "//=", s_satir, s_sutun))
                    else:
                        self.belirtecler.append(Belirtec(BelirtecTuru.TAM_BOLU, "//", s_satir, s_sutun))
                elif self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.BOLU_ATAMA, "/=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.BOLU, "/", s_satir, s_sutun))
                continue

            # %, %=
            if ch == '%':
                self._ilerle()
                if self._mevcut_karakter() == '=':
                    self._ilerle()
                    self.belirtecler.append(Belirtec(BelirtecTuru.MOD_ATAMA, "%=", s_satir, s_sutun))
                else:
                    self.belirtecler.append(Belirtec(BelirtecTuru.MOD, "%", s_satir, s_sutun))
                continue

            # ^: üs işleci artık '**' (sessizce başka anlam verilmez; bit işlemleri adlı yerleşiklerle yapılır)
            if ch == '^':
                self._ilerle()
                raise SozcukHatasi(
                    mesaj="'^' işleci kullanılmıyor; üs almak için Python'daki gibi '**' yaz.",
                    satir=s_satir,
                    sutun=s_sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Örnek: 2 ** 3 sonucu 8'dir. Bit düzeyinde özel veya için bit_özel_veya(a, b) kullan."
                )

            # Parantezler ve Noktalamalar
            noktalama_haritasi = {
                '(': BelirtecTuru.SOL_PARANTEZ,
                ')': BelirtecTuru.SAG_PARANTEZ,
                '[': BelirtecTuru.SOL_KOSELI,
                ']': BelirtecTuru.SAG_KOSELI,
                '{': BelirtecTuru.SOL_SUSLU,
                '}': BelirtecTuru.SAG_SUSLU,
                ',': BelirtecTuru.VIRGUL,
                ':': BelirtecTuru.IKI_NOKTA,
                ';': BelirtecTuru.YENI_SATIR,  # ; noktalı virgül yeni satır gibi davranır
            }

            if ch in noktalama_haritasi:
                self._ilerle()
                self.belirtecler.append(Belirtec(noktalama_haritasi[ch], ch, s_satir, s_sutun))
                continue

            # Tanınmayan Karakter Hatası
            self._ilerle()
            gorunmez = ch in GORUNMEZ_KARAKTERLER
            raise SozcukHatasi(
                mesaj=f"Görünmeyen bir karakter var: U+{ord(ch):04X}" if gorunmez else f"Tanınmayan karakter: '{ch}'",
                satir=s_satir,
                sutun=s_sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu=GORUNMEZ_IPUCU if gorunmez else KARAKTER_IPUCLARI.get(
                    ch, "Bu karakter Petek dilinde geçerli bir sembol değildir; bir metnin parçasıysa tırnak içine al.")
            )

        # Dosya sonu
        self.belirtecler.append(Belirtec(BelirtecTuru.DOSYA_SONU, None, self.satir, self.sutun))
        return self._girintileri_isle(self.belirtecler)

    def _girintileri_isle(self, ham_belirtecler):
        """Girintileri (INDENT) ve çıkıntıları (DEDENT) hesaplayarak belirteç akışına ekler."""
        sonuc = []
        girinti_yigini = [0]
        parantez_derinligi = 0
        satir_baslangici = True

        i = 0
        while i < len(ham_belirtecler):
            b = ham_belirtecler[i]

            if b.tur == BelirtecTuru.YENI_SATIR:
                if parantez_derinligi == 0:
                    sonuc.append(b)
                    # Satır içi ';' yeni deyim ayırır ancak satır başı girintisi başlatmaz
                    if b.deger != ';':
                        satir_baslangici = True
                i += 1
                continue

            if b.tur == BelirtecTuru.DOSYA_SONU:
                # Dosya sonunda açık kalan tüm girintileri kapatalım
                while len(girinti_yigini) > 1:
                    girinti_yigini.pop()
                    sonuc.append(Belirtec(BelirtecTuru.CIKINTI, None, b.satir, b.sutun))
                sonuc.append(b)
                break

            # Parantez içinde değilsek ve yeni bir satırın ilk kod belirtecindeysek
            if satir_baslangici and parantez_derinligi == 0:
                mevcut_girinti = self._yorum_girintisi.get(b.satir, b.sutun) - 1
                onceki_girinti = girinti_yigini[-1]

                if mevcut_girinti > onceki_girinti:
                    girinti_yigini.append(mevcut_girinti)
                    sonuc.append(Belirtec(BelirtecTuru.GIRINTI, None, b.satir, b.sutun))
                elif mevcut_girinti < onceki_girinti:
                    while len(girinti_yigini) > 1 and girinti_yigini[-1] > mevcut_girinti:
                        girinti_yigini.pop()
                        sonuc.append(Belirtec(BelirtecTuru.CIKINTI, None, b.satir, b.sutun))

                    if girinti_yigini[-1] != mevcut_girinti:
                        raise SozcukHatasi(
                            mesaj=f"Hatalı girinti seviyesi ({mevcut_girinti} boşluk). Önceki girinti seviyeleriyle eşleşmiyor.",
                            satir=b.satir,
                            sutun=b.sutun,
                            dosya_adi=self.dosya_adi,
                            kaynak_kod=self.kaynak_kod,
                            ipucu="Petek dilinde girintiler blok yapısını belirler. Her blok için tutarlı sayıda boşluk (örneğin 4 boşluk) kullan."
                        )
                satir_baslangici = False

            # Parantez derinliği takibi (parantez içinde yeni satır ve girintiler blok açmaz). Girinti yukarıda,
            # satırın ilk belirteci açan parantez olsa da hesaplanır: '(1 + 2) -> yazdır()' blok dışına çıkar.
            if b.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU):
                parantez_derinligi += 1
            elif b.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU):
                parantez_derinligi = max(0, parantez_derinligi - 1)

            sonuc.append(b)
            i += 1

        return sonuc

    def _sayi_oku(self):
        s_satir, s_sutun = self.satir, self.sutun
        metin = ""
        ondalikli = False

        while self._mevcut_karakter() is not None:
            ch = self._mevcut_karakter()
            if '0' <= ch <= '9':
                metin += self._ilerle()
            elif ch == '_' and metin and '0' <= metin[-1] <= '9':
                # Rakam ayracı (1_000_000, 3.141_592): yalnız iki rakam arasında, değere katılmaz
                sonraki = self._sonraki_karakter()
                if not (sonraki and '0' <= sonraki <= '9'):
                    raise SozcukHatasi(
                        mesaj="Sayıda '_' yalnızca iki rakam arasında kullanılabilir.",
                        satir=self.satir,
                        sutun=self.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu="Basamakları gruplamak için: 1_000_000 ya da 3.141_592"
                    )
                self._ilerle()
            elif ch == '.' and not ondalikli and self._sonraki_karakter() and '0' <= self._sonraki_karakter() <= '9':
                # .. aralık değilse ve noktadan sonra rakam varsa ondalık sayıdır
                ondalikli = True
                metin += self._ilerle()
            else:
                break

        # Başka dillerden gelen taban sabitleri (0xFF, 0b1010, 0o17) ve bilimsel gösterim (1e3, 2.5e-3)
        ch = self._mevcut_karakter()
        if not ondalikli and metin == "0" and ch in ("x", "X", "b", "B", "o", "O"):
            sonraki = self._sonraki_karakter()
            if sonraki is not None and (sonraki.isalnum() or sonraki == "_"):
                taban_harf = self._ilerle()
                ek = ""
                while self._mevcut_karakter() is not None and (self._mevcut_karakter().isalnum() or self._mevcut_karakter() == "_"):
                    ek += self._ilerle()
                taban, taban_adi = {"x": (16, "onaltılık"), "b": (2, "ikili"), "o": (8, "sekizli")}[taban_harf.lower()]
                ham = f"0{taban_harf}{ek}"
                temiz = ek.replace("_", "")
                try:
                    if not temiz:
                        raise ValueError
                    onluk = int(temiz, taban)
                    ipucu = f"Onluk tabanda yaz: {onluk}"
                except ValueError:
                    ipucu = "Petek'te sayılar onluk tabanda yazılır (ör. 255)."
                raise SozcukHatasi(
                    mesaj=f"Petek'te {taban_adi} sayı sabiti ('{ham}') desteklenmiyor.",
                    satir=s_satir, sutun=s_sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu
                )

        if ch in ("e", "E"):
            p = self.imlec + 1
            if p < self.uzunluk and self.kaynak_kod[p] in ("+", "-"):
                p += 1
            if p < self.uzunluk and "0" <= self.kaynak_kod[p] <= "9":
                ondalikli = True
                metin += self._ilerle()  # e veya E
                if self._mevcut_karakter() in ("+", "-"):
                    metin += self._ilerle()
                us_rakam = ""
                while self._mevcut_karakter() is not None:
                    uch = self._mevcut_karakter()
                    if "0" <= uch <= "9":
                        us_rakam += self._ilerle()
                    elif uch == "_" and us_rakam and "0" <= us_rakam[-1] <= "9":
                        sonraki = self._sonraki_karakter()
                        if not (sonraki and "0" <= sonraki <= "9"):
                            raise SozcukHatasi(
                                mesaj="Sayıda '_' yalnızca iki rakam arasında kullanılabilir.",
                                satir=self.satir,
                                sutun=self.sutun,
                                dosya_adi=self.dosya_adi,
                                kaynak_kod=self.kaynak_kod,
                                ipucu="Basamakları gruplamak için: 1_000_000 ya da 3.141_592"
                            )
                        self._ilerle()
                    else:
                        break
                metin += us_rakam

        if not ondalikli and self._mevcut_karakter() == "'":
            ek_bas = self.imlec + 1
            ek_bit = ek_bas
            while ek_bit < self.uzunluk and (self.kaynak_kod[ek_bit].isalnum() or self.kaynak_kod[ek_bit] == '_'):
                ek_bit += 1
            ek_adayi = self.kaynak_kod[ek_bas:ek_bit]
            if turkce_kucuk(ek_adayi) in ("şer", "er", "şar", "ar", "ser", "sar"):
                for _ in range(1 + len(ek_adayi)):
                    self._ilerle()
                self.belirtecler.append(Belirtec(BelirtecTuru.TANIMLAYICI, f"{metin}'{ek_adayi}", s_satir, s_sutun))
                return

        deger = Decimal(metin) if ondalikli else int(metin)
        self.belirtecler.append(Belirtec(BelirtecTuru.SAYI, deger, s_satir, s_sutun))

    def _tanimlayici_oku(self):
        s_satir, s_sutun = self.satir, self.sutun
        kod, bas, son = self.kaynak_kod, self.imlec, self.imlec
        while son < self.uzunluk and (kod[son].isalnum() or kod[son] == '_'):
            son += 1
        metin = kod[bas:son]
        self.imlec = son
        self.sutun += son - bas

        # Anahtar kelime mi yoksa değişken adı mı?
        kucuk_metin = turkce_kucuk(metin)
        if kucuk_metin in ANAHTAR_KELIMELER:
            tur = ANAHTAR_KELIMELER[kucuk_metin]
            self.belirtecler.append(Belirtec(tur, metin, s_satir, s_sutun))
        else:
            self.belirtecler.append(Belirtec(BelirtecTuru.TANIMLAYICI, metin, s_satir, s_sutun))

    def _metin_oku(self):
        s_satir, s_sutun = self.satir, self.sutun
        tirnak = self._ilerle()  # ' veya "
        uclu_mu = self._mevcut_karakter() == tirnak and self._sonraki_karakter() == tirnak
        if uclu_mu:
            self._ilerle()
            self._ilerle()
        uclu = tirnak * 3
        metin = ""

        kacis = False
        kacis_karakterleri = {
            'n': '\n',
            't': '\t',
            'r': '\r',
            '\\': '\\',
            '"': '"',
            "'": "'"
        }

        while True:
            ch = self._mevcut_karakter()
            if ch is None:
                if uclu_mu:
                    raise SozcukHatasi(
                        mesaj=f"Kapatılmamış çok satırlı metin ifadesi ({uclu} bekleniyordu).",
                        satir=s_satir,
                        sutun=s_sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu=f"Çok satırlı metni açtığın {uclu} işareti ile kapatmayı unuttun mu?"
                    )
                raise SozcukHatasi(
                    mesaj=f"Kapatılmamış metin ifadesi ({tirnak} bekleniyordu).",
                    satir=s_satir,
                    sutun=s_sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Metin satırını açtığın {tirnak} işareti ile kapatmayı unuttun mu?"
                )

            if kacis:
                if uclu_mu and ch == '\n':
                    self._ilerle()
                elif uclu_mu and ch == '\r':
                    self._ilerle()
                    if self._mevcut_karakter() == '\n':
                        self._ilerle()
                elif ch in KACIS_SUSLU:
                    # \{ ve \} işaretlenir: metin içi {ifade} çözümlemesi bunları düz parantez sayar
                    metin += KACIS_SUSLU[ch]
                    self._ilerle()
                else:
                    metin += kacis_karakterleri.get(ch, ch)
                    self._ilerle()
                kacis = False
            elif ch == '\\':
                kacis = True
                self._ilerle()
            elif uclu_mu and ch == tirnak and self._sonraki_karakter(1) == tirnak and self._sonraki_karakter(2) == tirnak:
                self._ilerle()
                self._ilerle()
                self._ilerle()
                break
            elif not uclu_mu and ch == tirnak:
                self._ilerle()  # tırnağı kapat
                break
            elif uclu_mu and ch == '\r':
                self._ilerle()
                if self._mevcut_karakter() == '\n':
                    self._ilerle()
                metin += '\n'
            else:
                metin += self._ilerle()

        b = Belirtec(BelirtecTuru.METIN, metin, s_satir, s_sutun)
        b.bitis_sutun = self.sutun - 1   # kapanış tırnağının sütunu (değerde kaçışlar çözülü, uzunluktan bulunmaz)
        if uclu_mu:
            b.uclu_tirnak = True
        self.belirtecler.append(b)


def _satir_ici_yorum_baslangici(satir, baslangic_tirnak=None):
    """
    Metin değişmezleri ('...', "...", '''...''', \"\"\"...\"\"\") dışındaki ilk '#' konumunu ve satır sonu
    açık tırnak durumunu (yorum_idx, acik_tirnak) olarak döndürür.
    """
    tirnak = baslangic_tirnak
    if tirnak is None and "#" not in satir and '"' not in satir and "'" not in satir:
        return -1, None
    kacis = False
    idx = 0
    n = len(satir)
    while idx < n:
        ch = satir[idx]
        if tirnak is not None:
            if kacis:
                kacis = False
                idx += 1
            elif ch == "\\":
                kacis = True
                idx += 1
            elif len(tirnak) == 3 and satir[idx:idx + 3] == tirnak:
                tirnak = None
                idx += 3
            elif len(tirnak) == 1 and ch == tirnak:
                tirnak = None
                idx += 1
            else:
                idx += 1
        else:
            if ch in ('"', "'"):
                if satir[idx:idx + 3] == ch * 3:
                    tirnak = ch * 3
                    idx += 3
                else:
                    tirnak = ch
                    idx += 1
            elif ch == "#":
                return idx, None
            else:
                idx += 1
    return -1, tirnak


def kip_belirle(kaynak_kod, dosya_adi="<kod>"):
    """
    Kaynak kodun kipini ve bildirim satırını belirler.
    Dönüş: ("eğitim" | "sistem", satir)
    Bildirim yoksa ("eğitim", 0) döner.
    """
    if not kaynak_kod:
        return "eğitim", 0

    satirlar = kaynak_kod.splitlines()
    kod_goruldu = False
    bulunan_kipler = []  # [(kanonik_kip, satir_no, ham_deger, sutun)]
    blok_yorum_ici = False
    metin_tirnak = None

    for i, satir in enumerate(satirlar, start=1):
        if metin_tirnak is not None:
            _, metin_tirnak = _satir_ici_yorum_baslangici(satir, metin_tirnak)
            continue

        s = satir.strip()
        if not s:
            continue

        if blok_yorum_ici:
            if "*/" not in s:
                continue
            s = s.split("*/", 1)[1].strip()
            blok_yorum_ici = False
        while s.startswith("/*"):  # aynı satırda art arda birden çok blok yorumu olabilir
            if "*/" in s[2:]:
                s = s[2:].split("*/", 1)[1].strip()
            else:
                blok_yorum_ici = True
                s = ""
        if not s:
            continue

        # Satır '#' ile başlıyorsa yorumdur; girintili '# kip:' her yerde sıradan yorumdur
        if s.startswith("#"):
            if satir[0].isspace():
                continue
            m = re.match(r"^#\s*kip\s*:\s*(.*)$", s)
            if m:
                ham_deger = m.group(1).strip()
                # Yalnızca küçük harf kuralı ve geçerli kipler: 'eğitim', 'egitim', 'sistem'
                if ham_deger == "sistem":
                    kanonik_kip = "sistem"
                elif ham_deger in ("eğitim", "egitim"):
                    kanonik_kip = "eğitim"
                else:
                    kanonik_kip = None

                sutun = satir.find("#") + 1
                if kod_goruldu:
                    if kanonik_kip is None:
                        continue  # ilk koddan sonra tanınmayan kip değeri sıradan yorumdur
                    raise SozcukHatasi(
                        mesaj="Kip bildirimi dosyanın başında, ilk koddan önce olmalı.",
                        satir=i,
                        sutun=sutun,
                        kaynak_kod=kaynak_kod,
                        dosya_adi=dosya_adi,
                        ipucu="Kip bildirimini dosyanın ilk kod satırından öncesine taşı."
                    )

                if kanonik_kip is None:
                    adaylar = ["eğitim", "sistem"]
                    eslesmeler = difflib.get_close_matches(ham_deger.lower(), adaylar, n=1, cutoff=0.3)
                    oneri = eslesmeler[0] if eslesmeler else None
                    ipucu = oneri_cumlesi(oneri) if oneri else "Geçerli kipler: eğitim, sistem"
                    raise SozcukHatasi(
                        mesaj=f"Bilinmeyen kip '{ham_deger}'. Geçerli kipler: eğitim, sistem.",
                        satir=i,
                        sutun=sutun,
                        kaynak_kod=kaynak_kod,
                        dosya_adi=dosya_adi,
                        ipucu=ipucu
                    )

                bulunan_kipler.append((kanonik_kip, i, ham_deger, sutun))
            else:
                continue
        else:
            # Kod satırı (satırda kod varken yazılan '# kip:' sıradan yorumdur)
            kod_goruldu = True
            _, metin_tirnak = _satir_ici_yorum_baslangici(s, None)

    if not bulunan_kipler:
        return "eğitim", 0

    ilk_kip = bulunan_kipler[0][0]
    for k, sat, ham, sut in bulunan_kipler[1:]:
        if k != ilk_kip:
            raise SozcukHatasi(
                mesaj=f"Başlıkta birbiriyle çelişen iki kip bildirimi var: '{ilk_kip}' ve '{k}'.",
                satir=sat,
                sutun=sut,
                kaynak_kod=kaynak_kod,
                dosya_adi=dosya_adi,
                ipucu="Dosya başında tek bir kip bildirimi kullanmalısın."
            )

    return bulunan_kipler[0][0], bulunan_kipler[0][1]
