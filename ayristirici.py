"""
Petek Programlama Dili - Soyut Sözdizim Ağacı (AST) ve Sözdizim Çözümleyici (Parser)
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

import contextlib
import re
import threading
import unicodedata
from petek.belirtec import (
    Belirtec,
    BelirtecTuru,
    turkce_kucuk,
    ascii_katla,
    SozcukCozumleyici,
    KACIS_SUSLU,
    YUMUSAK_KELIMELER,
    SERT_KELIMELER,
    ULESTIRME_SOZLUGU,
    gizli_oge_adi,
    kip_belirle,
)
from petek.hata import SozdizimHatasi, SozcukHatasi, ARA_SOZCUK_IPUCLARI, BAS_SOZCUK_IPUCLARI, TUR_SOZCUKLERI, INGILIZCE_SOZLUK, INGILIZCE_CAGRILAR

# Her iç içe yapı ve her Petek çağrısı birkaç Python çerçevesi harcar; varsayılan 1000 sınırı ~65 iç içe parantezde
# tükenir. Ayrıştırıcı ve bütün motorlar aynı sınırla çalışır: derinlik davranışı çağrı sırasına bağlı kalmaz.
PYTHON_OZYINELEME_SINIRI = 20000

# Python 3.12'den önce her çerçeve C yığınından da harcar (3.10'da ~1 KB: 20000 çerçeve ~20 MB, 3.11'de ~10 MB).
# 8 MB'lık olağan yığın özyineleme sınırından önce dolunca süreç ileti vermeden çöküyordu. Yığın yalnız adres alanıdır;
# dokunulmayan sayfalar belleğe yansımaz. Python 3.12+ C yığınını kendisi denetler, orada hiçbir şey değiştirilmez.
C_YIGINI_BOYU = 64 << 20 if sys.version_info < (3, 12) else 0
_yigin_boyu_kilidi = threading.Lock()


def ozyineleme_sinirini_yukselt():
    if sys.getrecursionlimit() < PYTHON_OZYINELEME_SINIRI:
        if C_YIGINI_BOYU:
            _ana_yigini_genislet()
        sys.setrecursionlimit(PYTHON_OZYINELEME_SINIRI)


def _ana_yigini_genislet():
    """Ana iş parçacığının yığın sınırını yükseltir (yığın çalışırken büyür). Windows'ta sınır programın dosyasında yazılıdır."""
    try:
        import resource
        yumusak, kati = resource.getrlimit(resource.RLIMIT_STACK)
        hedef = C_YIGINI_BOYU if kati == resource.RLIM_INFINITY else min(C_YIGINI_BOYU, kati)
        if yumusak != resource.RLIM_INFINITY and yumusak < hedef:
            resource.setrlimit(resource.RLIMIT_STACK, (hedef, kati))
    except (ImportError, ValueError, OSError):
        pass


@contextlib.contextmanager
def genis_c_yigini():
    """Bu blokta başlatılan iş parçacıkları (arılar, 'petek web' istekleri) da özyineleme sınırına yetecek yığın alır."""
    if not C_YIGINI_BOYU:
        yield
        return
    with _yigin_boyu_kilidi:
        try:
            eski = threading.stack_size(C_YIGINI_BOYU)
        except (ValueError, RuntimeError):  # platform bu boyu ya da ayarı kabul etmiyor
            eski = None
        try:
            yield
        finally:
            if eski is not None:
                threading.stack_size(eski)

_RAKAM_ULESTIRME_RE = re.compile(r"^(\d+)'(?:şer|er|şar|ar|ser|sar)$")

# Eğitim kipinde kalıp kurucusu olarak aranan metot adları (sırayla; bütün motorlar bu tabloyu kullanır).
# Bir kalıpta bunlardan yalnız biri tanımlanabilir. Sistem kipinde kurucu yalnız 'kur'dur.
KURUCU_ADLARI = ("kur", "başlat", "baslat")

ESKI_DILIM_ILETISI = "Dilim artık Python'daki gibi ':' ile yazılır; bitiş hariçtir."
ESKI_DILIM_GENEL_IPUCU = "Eski '[a .. b]' yerine '[a:b + 1]' yaz (bitiş hariç); adım için '[a:b:k]', ters çevirmek için '[::-1]'."
BUYUK_ESIT_IPUCU = "'Büyük ya da eşit' `>=` ile yazılır; `=>` kısa işlev içindir: x => x * 2"
KOSULDA_ESIT_IPUCU = "Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir."
# 'x l içinde' sorusundan sonra gelebilenler (bir işlenen değil): '[...] içinde' böyle sürerse '[' indeks değildir
UYELIK_SONU = frozenset((
    BelirtecTuru.ISE, BelirtecTuru.DEGIL, BelirtecTuru.DEGILSE, BelirtecTuru.IKEN, BelirtecTuru.VE, BelirtecTuru.VEYA,
    BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU, BelirtecTuru.VIRGUL, BelirtecTuru.IKI_NOKTA,
    BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU,
))
SOZLESME_IPUCU = "`olmalı` sözcüğünden önce koşul, sonra istersen hata iletisi yazılır: x == 5 olmalı \"x beş değil\""
_KOSUL_ISLECLERI = ("==", "!=", "<", "<=", ">", ">=", "ve", "veya")
DURUM_IPUCU = 'Durum `ise` ya da `:` ile yazılır: 1 ise yaz("bir")'
COK_BOYUT_IPUCU = "Çok boyutlu (iç içe) listede her boyut ayrı köşeli parantezle yazılır: m[1][2] (önce satır, sonra sütun)."


_SONEK_SAYI_RE = re.compile(r"^(?P<bas>.*\S)\s*(?P<isaret>[-+])\s*(?P<n>\d+)$")


def _tam_sayi_metni_mi(metin):
    return re.fullmatch(r"-?\d+", metin) is not None


def _tek_terim_mi(metin):
    """Metnin üst düzeyinde (parantez/tırnak dışında) boşluk yoksa tek terimdir (ör. 'uzunluk(l)', 'i')."""
    derinlik = 0
    tirnak = None
    for ch in metin:
        if tirnak:
            if ch == tirnak:
                tirnak = None
        elif ch in "\"'":
            tirnak = ch
        elif ch in "([{":
            derinlik += 1
        elif ch in ")]}":
            derinlik -= 1
        elif ch.isspace() and derinlik == 0:
            return False
    return True


def _bir_kaydir(metin, fark):
    """İfade metnine fark (+1/-1) ekler; 'x - 1' + 1 -> 'x', 'i + 1' + 1 -> 'i + 2' (yalnız tek terim + sayı ise)."""
    m = _SONEK_SAYI_RE.match(metin)
    if m and _tek_terim_mi(m.group("bas")):
        n = int(m.group("n")) * (1 if m.group("isaret") == "+" else -1) + fark
        if n == 0:
            return m.group("bas")
        return f"{m.group('bas')} {'+' if n > 0 else '-'} {abs(n)}"
    return f"{metin} {'+' if fark > 0 else '-'} 1"


def eski_dilim_onerisi(bas, bit, adim):
    """Eski iki ucu dahil 'l[bas .. bit adım k]' dilimini yeni yarı açık ':' yazımına çevirir.

    bas/bit: kaynaktaki metin ('' = verilmemiş); adim: metin ya da None. Yön bilinemezse None döner.
    Ortak kural (ogretici_motor.js: eskiDilimOnerisi ile birebir): artan yönde bitiş bir artar (-1 ise sona kadar),
    azalan yönde bir azalır (0 ise başa kadar); ifade bitişlere ' + 1' / ' - 1' eklenir.
    """
    yon = 1
    if adim is not None:
        if not _tam_sayi_metni_mi(adim):
            return None
        yon = -1 if int(adim) < 0 else 1
    if bit == "":
        yeni_bit = ""
    elif _tam_sayi_metni_mi(bit):
        n = int(bit)
        if yon > 0:
            yeni_bit = "" if n == -1 else str(n + 1)
        else:
            yeni_bit = "" if n == 0 else str(n - 1)
    else:
        yeni_bit = _bir_kaydir(bit, 1 if yon > 0 else -1)
    yeni = f"[{bas}:{yeni_bit}"
    if adim is not None:
        yeni += f":{adim}"
    return yeni + "]"


_IP_EKI_UNLULERI = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü",
                    "A": "ı", "I": "ı", "O": "u", "U": "u", "E": "i", "İ": "i", "Ö": "ü", "Ü": "ü"}


def ip_eki_onerisi(ad):
    """Çağrı sonu '-ıp' ekinin adın son ünlüsüne uyan biçimi: sırala -> yıp, ekle -> yip, kur -> up, böl -> üp.

    Ad ünlüyle bitiyorsa 'y' kaynaştırma ünsüzü gelir. Adda ünlü yoksa None. ogretici_motor.js: ipEkiOnerisi ile birebir.
    """
    son_unlu = next((h for h in reversed(ad) if h in _IP_EKI_UNLULERI), None)
    if son_unlu is None:
        return None
    return ("y" if ad[-1] in _IP_EKI_UNLULERI else "") + _IP_EKI_UNLULERI[son_unlu] + "p"


INGILIZCE_ANAHTAR_KELIMELER = {
    "if": "`eğer ... ise`",
    "elif": "`değilse eğer ... ise`",
    "else": "`değilse`",
    "while": "`... iken` (ör. `x > 0 iken`)",
    "for": "`liste içinden her x için` ya da `1 .. 10 arası her i için`",
    "def": "`işlev ad(...)`",
    "return": "`döndür`",
    "import": "`kullan`",
    "class": "`kalıp`",
    "try": "`dene`",
    "except": "`yakala`",
    "break": "`kır`",
    "continue": "`devam`",
}


# -------------------------------------------------------------
# AST (Soyut Sözdizim Ağacı) Düğümleri
# -------------------------------------------------------------

class Dugum:
    """Tüm AST düğümlerinin temel sınıfı."""
    def __init__(self, satir=0, sutun=0):
        self.satir = satir
        self.sutun = sutun


class SayiDugumu(Dugum):
    def __init__(self, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deger = deger

    def __repr__(self):
        return f"Sayı({self.deger})"


class MetinDugumu(Dugum):
    def __init__(self, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deger = deger

    def __repr__(self):
        return f"Metin({repr(self.deger)})"


class MantikDugumu(Dugum):
    def __init__(self, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deger = deger  # True veya False

    def __repr__(self):
        return f"Mantık({'doğru' if self.deger else 'yanlış'})"


class BosDugumu(Dugum):
    def __init__(self, satir=0, sutun=0):
        super().__init__(satir, sutun)

    def __repr__(self):
        return "Boş()"


class ListeDugumu(Dugum):
    def __init__(self, elemanlar, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.elemanlar = elemanlar

    def __repr__(self):
        return f"Liste({self.elemanlar})"


class ListeUreticiDugumu(Dugum):
    """Küme kurucu: [ifade her x için koleksiyon (eğer koşul)] liste; kume=True ise {ifade her x için ...} küme
    (karar: 2026-12-06) — öğeler sırayla eklenir, aynı öğe bir kez bulunur. 'her i, x için' iki adla döner
    (degisken_adi2; 'her i, x içinde ...' döngüsü gibi sıra ve öğe, sözlükte anahtar ve değer)."""
    def __init__(self, ifade, degisken_adi, koleksiyon, kosul=None, satir=0, sutun=0, kume=False, degisken_adi2=None):
        super().__init__(satir, sutun)
        self.ifade = ifade
        self.degisken_adi = degisken_adi
        self.koleksiyon = koleksiyon
        self.kosul = kosul
        self.kume = kume
        self.degisken_adi2 = degisken_adi2

    @property
    def degiskenler(self):
        """Kurucunun bağladığı adlar: (x,) ya da (i, x)."""
        return (self.degisken_adi,) if self.degisken_adi2 is None else (self.degisken_adi, self.degisken_adi2)

    def __repr__(self):
        kosul_str = f" eğer {self.kosul}" if self.kosul is not None else ""
        ac, kapa = ("{", "}") if self.kume else ("[", "]")
        return f"ListeÜretici({ac}{self.ifade} her {', '.join(self.degiskenler)} için {self.koleksiyon}{kosul_str}{kapa})"


class SozlukUreticiDugumu(Dugum):
    """Sözlük kurucu: {anahtar: değer her x için koleksiyon (eğer koşul)} veya Türkçe SOV biçimi."""
    def __init__(self, anahtar, deger, degisken_adi, koleksiyon, kosul=None, satir=0, sutun=0, degisken_adi2=None):
        super().__init__(satir, sutun)
        self.anahtar = anahtar
        self.deger = deger
        self.degisken_adi = degisken_adi
        self.koleksiyon = koleksiyon
        self.kosul = kosul
        self.degisken_adi2 = degisken_adi2

    degiskenler = ListeUreticiDugumu.degiskenler

    def __repr__(self):
        kosul_str = f" eğer {self.kosul}" if self.kosul is not None else ""
        return f"SözlükÜretici({{{self.anahtar}: {self.deger} her {', '.join(self.degiskenler)} için {self.koleksiyon}{kosul_str}}})"


class YoksaDugumu(Dugum):
    def __init__(self, sol, sag, satir=0, sutun=0, eski_yoksa=False, ornek_kod=""):
        super().__init__(satir, sutun)
        self.sol = sol
        self.sag = sag
        self.eski_yoksa = eski_yoksa
        self.ornek_kod = ornek_kod

    def __repr__(self):
        islec = "yoksa" if self.eski_yoksa else "boşsa"
        return f"Yoksa({self.sol} {islec} {self.sag})"


class OlmazsaDugumu(Dugum):
    """Sonuç[T, H] hata kanalı açma/iletme işleci ('olmazsa', 'olmazsa döndür', 'olmazsa e => ...')."""
    def __init__(self, sol, kip, sag=None, hata_adi=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.sol = sol
        self.kip = kip  # 'varsayilan' | 'dondur' | 'yakala'
        self.sag = sag
        self.hata_adi = hata_adi

    def __repr__(self):
        if self.kip == "dondur":
            return f"Olmazsa({self.sol} olmazsa döndür)"
        if self.kip == "yakala":
            return f"Olmazsa({self.sol} olmazsa {self.hata_adi} => {self.sag})"
        return f"Olmazsa({self.sol} olmazsa {self.sag})"


class KosulIfadesiDugumu(Dugum):
    def __init__(self, dallar, varsayilan, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.dallar = dallar  # list of (kosul_dugumu, deger_dugumu)
        self.varsayilan = varsayilan  # deger_dugumu

    def __repr__(self):
        return f"Koşulİfadesi({len(self.dallar)} dal, varsayılan={self.varsayilan})"


class SozlukDugumu(Dugum):
    def __init__(self, ciftler, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ciftler = ciftler  # [(anahtar_dugumu, deger_dugumu), ...]

    def __repr__(self):
        return f"Sözlük({len(self.ciftler)} çift)"


class KumeDugumu(Dugum):
    """Küme değişmezi {1, 2, 3} (matematikteki yazım); boş küme 'küme()' ile kurulur ({} boş sözlüktür)."""
    def __init__(self, elemanlar, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.elemanlar = elemanlar

    def __repr__(self):
        return f"Küme({len(self.elemanlar)} eleman)"


class DegiskenDugumu(Dugum):
    def __init__(self, ad, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ad = ad

    def __repr__(self):
        return f"Değişken({self.ad})"


class IkiTerimliIslemDugumu(Dugum):
    # Zincirli karşılaştırmanın ikinci ve sonraki halkası (a < b < c): yalnız bu düğümlerde örnek özniteliği olarak
    # atanır; öteki düğümler sınıf değerini okur (sıcak döngüde getattr varsayılanı yerine doğrudan alan okuma)
    zincirli = False

    def __init__(self, sol, islec, sag, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.sol = sol
        self.islec = islec
        self.sag = sag

    def __repr__(self):
        return f"İkiTerimli({self.sol} {self.islec} {self.sag})"


class TekTerimliIslemDugumu(Dugum):
    def __init__(self, islec, ifade, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.islec = islec
        self.ifade = ifade

    def __repr__(self):
        return f"TekTerimli({self.islec} {self.ifade})"


class IslevCagrisiDugumu(Dugum):
    def __init__(self, hedef, argumanlar, satir=0, sutun=0, tur_argumanlari=None):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.argumanlar = argumanlar
        self.tur_argumanlari = list(tur_argumanlari) if tur_argumanlari else []

    def __repr__(self):
        t_str = f"[{', '.join(self.tur_argumanlari)}]" if self.tur_argumanlari else ""
        return f"Çağrı({self.hedef}{t_str}({self.argumanlar}))"


class EngelliCagriDugumu(Dugum):
    def __init__(self, cagri, kosul, ek, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.cagri = cagri
        self.kosul = kosul
        self.ek = ek

    def __repr__(self):
        return f"EngelliÇağrı({self.cagri}{self.ek}({self.kosul}))"


class AkisCagriDugumu(Dugum):
    """Çağrı sonu yan etki / akış sürdürme eki: çağrı(...)ıp / ip / up / üp / yıp / yip / yup / yüp."""
    def __init__(self, cagri, ek, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.cagri = cagri
        self.ek = ek

    def __repr__(self):
        return f"AkışÇağrı({self.cagri}{self.ek})"


class ZincirCagriDugumu(Dugum):
    """Çağrı sonu boş-olmayan sonuç zincirleme eki: çağrı(...)ince(işleyici)."""
    def __init__(self, cagri, isleyici, ek, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.cagri = cagri
        self.isleyici = isleyici
        self.ek = ek

    def __repr__(self):
        return f"ZincirÇağrı({self.cagri}{self.ek}({self.isleyici}))"


class AdliArgumanDugumu(Dugum):
    def __init__(self, ad, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ad = ad
        self.deger = deger

    def __repr__(self):
        return f"AdlıArgüman({self.ad}: {self.deger})"


class IndeksErisimDugumu(Dugum):
    def __init__(self, hedef, indeks, satir=0, sutun=0, uzaklik_mi=False):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.indeks = indeks
        self.uzaklik_mi = bool(uzaklik_mi)

    def __repr__(self):
        if self.uzaklik_mi:
            return f"İndeks({self.hedef}[uzaklık: {self.indeks}])"
        return f"İndeks({self.hedef}[{self.indeks}])"


class DilimDugumu(Dugum):
    def __init__(self, hedef, baslangic, bitis, adim, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.baslangic = baslangic  # Dugum veya None
        self.bitis = bitis
        self.adim = adim

    def __repr__(self):
        adim_str = f" adım {self.adim}" if self.adim is not None else ""
        return f"Dilim({self.hedef}[{self.baslangic} .. {self.bitis}{adim_str}])"


class AtamaDugumu(Dugum):
    def __init__(self, hedef, deger, islec="=", satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.deger = deger
        self.islec = islec

    def __repr__(self):
        return f"Atama({self.hedef} {self.islec} {self.deger})"


class CokluAtamaDugumu(Dugum):
    """Çoklu atama ve sıra çözme: a, b = b, a | ilk, ikinci = liste | değişken a, b = 1, 2."""
    def __init__(self, hedefler, degerler, degisken_tanimi=False, sabit=False, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedefler = hedefler
        self.degerler = degerler
        self.degisken_tanimi = bool(degisken_tanimi)
        self.sabit = bool(sabit)

    def __repr__(self):
        on = ("Sabit" if self.sabit else "Değişken") if self.degisken_tanimi else ""
        return f"{on}ÇokluAtama({len(self.hedefler)} hedef, {len(self.degerler)} değer)"


class CokluAtamaOgesiDugumu(Dugum):
    """Çoklu atama açılımında, önceden hesaplanmış sağ taraf değerlerinin 'sira'. öğesi (0 tabanlı; yer tutucu)."""
    def __init__(self, sira, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.sira = sira

    def __repr__(self):
        return f"ÇokluAtamaÖğesi({self.sira})"


def coklu_atama_acilimi(d):
    """Çoklu atamayı, değerler önceden hesaplanmış sayılarak, sıradan atama/tanım deyimlerine açar (önbellekli).
    Yorumlayıcıyla aynı sıra: önce bütün sağ taraf, sonra hedefler soldan sağa (indeks/nitelik hedefi o anda okunur)."""
    acilim = getattr(d, "_acilim", None)
    if acilim is None:
        acilim = []
        for i, hedef in enumerate(d.hedefler):
            oge = CokluAtamaOgesiDugumu(i, satir=hedef.satir, sutun=hedef.sutun)
            if d.degisken_tanimi:
                acilim.append(DegiskenTanimDugumu(hedef.ad, oge, sabit=d.sabit, satir=hedef.satir, sutun=hedef.sutun))
            else:
                acilim.append(AtamaDugumu(hedef, oge, "=", satir=hedef.satir, sutun=hedef.sutun))
        d._acilim = acilim
    return acilim


class DegiskenTanimDugumu(Dugum):
    def __init__(self, ad, deger, sabit=False, tur=None, satir=0, sutun=0, acik=False):
        super().__init__(satir, sutun)
        self.ad = ad
        self.deger = deger
        self.sabit = sabit
        self.tur = tur
        self.acik = bool(acik)

    def __repr__(self):
        tur_etiket = "Sabit" if self.sabit else "Değişken"
        on = "Açık" if self.acik else ""
        tur_bilgisi = f": {self.tur.metin()}" if self.tur else ""
        return f"{on}{tur_etiket}Tanım({self.ad}{tur_bilgisi} = {self.deger})"


class TurDugumu(Dugum):
    """Tüm tür bildirim düğümlerinin temel sınıfı."""
    def metin(self):
        raise NotImplementedError

    def kanonik_ad(self):
        return self.metin()

    def kanonik_mi(self):
        """Bu tür ifadesi kanonik kurala uyuyor mu? (değilse (False, kanonik_ad) döner)"""
        return True, self.metin()


class TemelTurDugumu(TurDugumu):
    """Temel tür veya tanımlayıcı/kalıp adı (örn: tam32, metin, Nokta)."""
    def __init__(self, ad, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ad = ad

    def metin(self):
        return self.ad

    def __repr__(self):
        return f"Tür({self.ad})"


class BelkiTurDugumu(TurDugumu):
    """Yokluk (opsiyonel) sarmalayıcısı: belki T."""
    def __init__(self, hedef_tur, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef_tur = hedef_tur

    def metin(self):
        return f"belki {self.hedef_tur.metin()}"

    def kanonik_mi(self):
        uygun, kanonik_alt = self.hedef_tur.kanonik_mi()
        if not uygun:
            return False, f"belki {kanonik_alt}"
        return True, self.metin()

    def __repr__(self):
        return f"BelkiTür({self.hedef_tur})"


class SabitDiziTurDugumu(TurDugumu):
    """Sabit boyutlu dizi: N T (örn. 8 bayt)."""
    def __init__(self, boyut, eleman_turu, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.boyut = boyut
        self.eleman_turu = eleman_turu

    def metin(self):
        return f"{self.boyut} {self.eleman_turu.metin()}"

    def kanonik_mi(self):
        uygun, kanonik_alt = self.eleman_turu.kanonik_mi()
        if not uygun:
            return False, f"{self.boyut} {kanonik_alt}"
        return True, self.metin()

    def __repr__(self):
        return f"SabitDiziTür({self.boyut} {self.eleman_turu})"


class KesitTurDugumu(TurDugumu):
    """Dizi kesiti: kesit T (örn. kesit bayt)."""
    def __init__(self, hedef_tur, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef_tur = hedef_tur

    def metin(self):
        return f"kesit {self.hedef_tur.metin()}"

    def kanonik_mi(self):
        uygun, kanonik_alt = self.hedef_tur.kanonik_mi()
        if not uygun:
            return False, f"kesit {kanonik_alt}"
        return True, self.metin()

    def __repr__(self):
        return f"KesitTür({self.hedef_tur})"


class DiziTurDugumu(TurDugumu):
    """Dinamik dizi (tamlama biçimi): T dizisi (örn. tam32 dizisi)."""
    def __init__(self, eleman_turu, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.eleman_turu = eleman_turu

    def metin(self):
        return f"{self.eleman_turu.metin()} dizisi"

    def kanonik_mi(self):
        uygun, kanonik_alt = self.eleman_turu.kanonik_mi()
        if not uygun:
            return False, f"{kanonik_alt} dizisi"
        return True, self.metin()

    def __repr__(self):
        return f"DiziTür({self.eleman_turu} dizisi)"


class JenerikTurDugumu(TurDugumu):
    """Parametrik tür: AD[T1, T2...] (örn. sözlük[metin, tam32], dizi[tam32], Kutu[tam32])."""
    def __init__(self, ad, parametreler, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ad = ad
        self.parametreler = parametreler

    def metin(self):
        p_str = ", ".join(p.metin() for p in self.parametreler)
        return f"{self.ad}[{p_str}]"

    def kanonik_mi(self):
        ad_norm = ascii_katla(turkce_kucuk(self.ad))
        if ad_norm == "dizi" and len(self.parametreler) == 1:
            alt = self.parametreler[0]
            if not isinstance(alt, (JenerikTurDugumu, DiziTurDugumu)):
                return False, f"{alt.metin()} dizisi"
            return True, self.metin()
        return True, self.metin()

    def __repr__(self):
        return f"JenerikTür({self.metin()})"


class EgerDugumu(Dugum):
    def __init__(self, kosul, govde, degilse_egerler=None, degilse_govde=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kosul = kosul
        self.govde = govde
        self.degilse_egerler = degilse_egerler or []  # list of (kosul, govde)
        self.degilse_govde = degilse_govde or []

    def __repr__(self):
        return f"Eğer({self.kosul}, gövde={len(self.govde)})"


class IkenDugumu(Dugum):
    def __init__(self, kosul, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kosul = kosul
        self.govde = govde

    def __repr__(self):
        return f"İken({self.kosul}, gövde={len(self.govde)})"


class KezTekrarlaDugumu(Dugum):
    def __init__(self, adet, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.adet = adet
        self.govde = govde

    def __repr__(self):
        return f"KezTekrarla({self.adet}, gövde={len(self.govde)})"


class OlanaKadarDugumu(Dugum):
    def __init__(self, kosul, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kosul = kosul
        self.govde = govde

    def __repr__(self):
        return f"OlanaKadar({self.kosul}, gövde={len(self.govde)})"


class SurekliTekrarlaDugumu(Dugum):
    def __init__(self, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.govde = govde

    def __repr__(self):
        return f"SürekliTekrarla(gövde={len(self.govde)})"


class IcinDugumu(Dugum):
    def __init__(self, degisken_adi, baslangic, bitis, adim, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.degisken_adi = degisken_adi
        self.baslangic = baslangic
        self.bitis = bitis
        self.adim = adim
        self.govde = govde

    def __repr__(self):
        return f"İçin({self.degisken_adi} = {self.baslangic}..{self.bitis}, gövde={len(self.govde)})"


class BicimliMetinDugumu(Dugum):
    def __init__(self, parcalar, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.parcalar = parcalar  # list of str or Dugum

    def __repr__(self):
        return f"BiçimliMetin({len(self.parcalar)} parça)"


class IcindeDugumu(Dugum):
    def __init__(self, eleman, koleksiyon, degil=False, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.eleman = eleman
        self.koleksiyon = koleksiyon
        self.degil = degil

    def __repr__(self):
        islec = "içinde değil" if self.degil else "içinde"
        return f"Üyelik({self.eleman} {islec} {self.koleksiyon})"


class AralikDeseniDugumu(Dugum):
    """Seçim dalında kapalı aralık deseni: 85 .. 100 veya "a" .. "z"."""
    def __init__(self, baslangic, bitis, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.baslangic = baslangic
        self.bitis = bitis

    def __repr__(self):
        return f"AralıkDeseni({self.baslangic} .. {self.bitis})"


class CokluDesenDugumu(Dugum):
    """Seçim dalında virgüllü çoklu desen: "muaf", "izinli" veya 1 .. 5, 10."""
    def __init__(self, desenler, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.desenler = desenler

    def __repr__(self):
        return f"ÇokluDesen({len(self.desenler)} desen)"


def secim_desenleri(desen):
    """Seçim dalı desenini tekil desen listesine açar."""
    return desen.desenler if isinstance(desen, CokluDesenDugumu) else [desen]


class SecimDugumu(Dugum):
    def __init__(self, hedef, durumlar, varsayilan=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.durumlar = durumlar  # list of (desen_dugumu, [deyimler])
        self.varsayilan = varsayilan or []  # list of deyimler

    def __repr__(self):
        return f"Seçim({self.hedef}, {len(self.durumlar)} durum)"


class SecimIfadesiDugumu(Dugum):
    """Değer üreten seçim ifadesi: sonuç = x değerine göre: ..."""
    def __init__(self, hedef, durumlar, varsayilan, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.durumlar = durumlar      # list of (desen_dugumu, deger_ifadesi)
        self.varsayilan = varsayilan  # Dugum

    def __repr__(self):
        return f"Seçimİfadesi({self.hedef}, {len(self.durumlar)} durum)"


class KullanDugumu(Dugum):
    def __init__(self, hedef, takma_ad=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.takma_ad = takma_ad

    def __repr__(self):
        if self.takma_ad:
            return f"Kullan({self.hedef} olarak {self.takma_ad})"
        return f"Kullan({self.hedef})"


class DeneDugumu(Dugum):
    def __init__(self, dene_govde, hata_degiskeni, yakala_govde, satir=0, sutun=0, hata_satir=None, hata_sutun=None):
        super().__init__(satir, sutun)
        self.dene_govde = dene_govde
        self.hata_degiskeni = hata_degiskeni
        self.yakala_govde = yakala_govde
        # 'yakala h' satırındaki hata değişkeninin konumu (ad yazılmadıysa None; örtük ad 'hata')
        self.hata_satir = hata_satir
        self.hata_sutun = hata_sutun

    def __repr__(self):
        return f"Dene(hata={self.hata_degiskeni})"


class NitelikErisimDugumu(Dugum):
    def __init__(self, hedef, nitelik, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.hedef = hedef
        self.nitelik = nitelik

    def __repr__(self):
        return f"Nitelik({self.hedef}.{self.nitelik})"


class KalipTanimDugumu(Dugum):
    def __init__(self, ad, alanlar, metotlar, satir=0, sutun=0, sikisik=False, acik=False, tur_parametreleri=None, eklenen_alanlar=None):
        super().__init__(satir, sutun)
        self.ad = ad
        self.alanlar = alanlar  # list of Deyim
        self.metotlar = metotlar  # list of IslevTanimDugumu
        self.eklenen_alanlar = list(eklenen_alanlar) if eklenen_alanlar else []  # metotlarda 'bu.ad = …' ile atanan adlar
        self.sikisik = bool(sikisik)
        self.acik = bool(acik)
        self.tur_parametreleri = list(tur_parametreleri) if tur_parametreleri else []

    def __repr__(self):
        on = ("Açık" if self.acik else "") + ("Sıkışık" if self.sikisik else "")
        tp = f"[{', '.join(self.tur_parametreleri)}]" if self.tur_parametreleri else ""
        return f"{on}KalıpTanım({self.ad}{tp}, {len(self.alanlar)} alan, {len(self.metotlar)} metot)"


def kalip_alan_adlari(d, eklenenler=True):
    """Kalıbın alan adları: gövdesinde bildirilenler, ardından (eklenenler) metotlarında 'bu.ad = …' ile eklenenler."""
    adlar = []
    for a in d.alanlar:
        a = a.ifade if isinstance(a, IfadeDeyimiDugumu) else a.hedef if isinstance(a, AtamaDugumu) else a
        if isinstance(a, (DegiskenDugumu, DegiskenTanimDugumu)) and a.ad not in adlar:
            adlar.append(a.ad)
    return adlar + [ad for ad in d.eklenen_alanlar if ad not in adlar] if eklenenler else adlar


class SuresinceDugumu(Dugum):
    """Zarf-fiil RAII bloğu: <kaynak> süresince <ad>: <govde> [son]"""
    def __init__(self, kaynak, ad, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kaynak = kaynak
        self.ad = ad
        self.govde = govde

    def __repr__(self):
        return f"Süresince({self.kaynak} süresince {self.ad})"


class AriGorevDugumu(Dugum):
    """cagri: IslevCagrisiDugumu ya da onu engelleyen EngelliCagriDugumu ('arı başlat f', 'arı başlat f()' olarak kurulur)."""
    def __init__(self, cagri, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.cagri = cagri

    @property
    def ari_adi(self):
        """Arının görünen adı: çağrılan işlevin ya da metodun adı."""
        hedef = (self.cagri.cagri if isinstance(self.cagri, EngelliCagriDugumu) else self.cagri).hedef
        return getattr(hedef, "ad", None) or getattr(hedef, "nitelik", None) or "işçi_arı"

    def __repr__(self):
        return f"ArıGörev({self.cagri})"


class HerDugumu(Dugum):
    def __init__(self, degisken_adi, dizi_ifadesi, govde, degisken_adi2=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.degisken_adi = degisken_adi
        self.degisken_adi2 = degisken_adi2
        self.dizi_ifadesi = dizi_ifadesi
        self.govde = govde

    def __repr__(self):
        ikili = f", {self.degisken_adi2}" if self.degisken_adi2 else ""
        return f"Her({self.degisken_adi}{ikili} içinde {self.dizi_ifadesi})"


class IslevTanimDugumu(Dugum):
    def __init__(self, ad, parametreler, govde, varsayilanlar=None, donus_turu=None, parametre_turleri=None, satir=0, sutun=0, parametre_degisir=None, acik=False, tur_parametreleri=None):
        super().__init__(satir, sutun)
        self.ad = ad
        self.parametreler = parametreler
        self.govde = govde
        self.varsayilanlar = varsayilanlar or {}
        self.donus_turu = donus_turu
        self.parametre_turleri = parametre_turleri or {}
        self.parametre_degisir = parametre_degisir or {}
        self.acik = bool(acik)
        self.tur_parametreleri = list(tur_parametreleri) if tur_parametreleri else []

    def __repr__(self):
        donus_str = f" {self.donus_turu.metin()} döndürür" if self.donus_turu else ""
        on = "Açık" if self.acik else ""
        tp = f"[{', '.join(self.tur_parametreleri)}]" if self.tur_parametreleri else ""
        return f"{on}İşlevTanım({self.ad}{tp}({', '.join(self.parametreler)}){donus_str})"


class KisaIslevDugumu(Dugum):
    """İsimsiz işlev: n => n * 2 veya (a, b) => a + b"""
    def __init__(self, parametreler, govde, varsayilanlar=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.parametreler = parametreler
        self.govde = govde  # tek bir ifade
        self.varsayilanlar = varsayilanlar or {}

    def __repr__(self):
        return f"KısaİşlevTanım(({', '.join(self.parametreler)}) => {self.govde})"


class DondurDugumu(Dugum):
    def __init__(self, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deger = deger

    def __repr__(self):
        return f"Döndür({self.deger})"


class HataDondurDugumu(Dugum):
    """Hata dönüşü: hata döndür <değer>"""
    def __init__(self, deger, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deger = deger

    def __repr__(self):
        return f"HataDöndür({self.deger})"


class SozlesmeDugumu(Dugum):
    """Sözleşme deyimi: <koşul> olmalı [mesaj]"""
    def __init__(self, kosul, mesaj=None, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kosul = kosul
        self.mesaj = mesaj

    def __repr__(self):
        if self.mesaj is not None:
            return f"Sözleşme({self.kosul} olmalı {self.mesaj})"
        return f"Sözleşme({self.kosul} olmalı)"


class KirDugumu(Dugum):
    def __init__(self, satir=0, sutun=0):
        super().__init__(satir, sutun)

    def __repr__(self):
        return "Kır()"


class DevamDugumu(Dugum):
    def __init__(self, satir=0, sutun=0):
        super().__init__(satir, sutun)

    def __repr__(self):
        return "Devam()"


class IfadeDeyimiDugumu(Dugum):
    def __init__(self, ifade, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ifade = ifade

    def __repr__(self):
        return f"İfadeDeyimi({self.ifade})"


class OrneklerDugumu(Dugum):
    """En dış düzeydeki bir işlev tanımının hemen ardından gelen 'örnekler:' bloğu (Pyret'teki 'where:').
    Normal çalışmada hiçbir şey yapmaz; 'petek test' her ifadeyi ayrı bir sınav olarak çalıştırır."""
    def __init__(self, islev_adi, ifadeler, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.islev_adi = islev_adi
        self.ifadeler = ifadeler

    def __repr__(self):
        return f"Örnekler({self.islev_adi}, {self.ifadeler})"


class ProgramDugumu(Dugum):
    def __init__(self, deyimler, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.deyimler = deyimler

    def __repr__(self):
        return f"Program({len(self.deyimler)} deyim)"


# -------------------------------------------------------------
# Sözdizim Çözümleyici (Parser)
# -------------------------------------------------------------

def _suslu_bitisi(metin, i):
    """metin[i] konumundaki '{' ayracını kapatan '}' indeksi (içteki metinler atlanır); kapanmıyorsa None."""
    derinlik = 1
    tirnak = None
    kacis = False
    for j in range(i + 1, len(metin)):
        c = metin[j]
        if tirnak:
            if kacis:
                kacis = False
            elif c == '\\':
                kacis = True
            elif c == tirnak:
                tirnak = None
        elif c in ('"', "'"):
            tirnak = c
        elif c == '{':
            derinlik += 1
        elif c == '}':
            derinlik -= 1
            if derinlik == 0:
                return j
    return None


def _essiz_ayraclar(metin):
    """Metnin eşsiz süslü ayraçları: (kapanmayan son '{' sonrası, açılmamış ilk '}' öncesi); olmayanın yeri None."""
    acik = kapali = None
    i = 0
    while i < len(metin):
        c = metin[i]
        if c in "{}" and metin[i + 1:i + 2] == c:
            i += 2
            continue
        if c == "{":
            bitis = _suslu_bitisi(metin, i)
            if bitis is not None:
                i = bitis + 1
                continue
            acik = metin[i + 1:]
        elif c == "}" and kapali is None:
            kapali = metin[:i]
        i += 1
    return acik, kapali


IC_TIRNAK_ILETISI = "Metnin içindeki {...} bölümünde metnin kendi tırnağı kullanılamaz."
IC_TIRNAK_IPUCU = "Aynı tırnak metni orada bitirir. İçeride öteki tırnağı kullan: \"{kişi['ad']}\""
_IFADE_BASI = re.compile(r"\s*[\w(\[-]")
_ACIK_CAGRI = re.compile(r"\w[(\[][^()\[\]]*$")   # 'birleştir(l, ' ya da 'liste['


def ic_tirnakla_bolunmus_mu(belirtecler, i):
    """i. belirteç, {...} bölümüne kendi tırnağı yazıldığı için erken bitmiş bir metin mi: "{kişi["ad"]}"? Metin ifade
    gibi sürerken kapanmamış '{' ile bitiyor ve aynı satırdaki sonraki bir metinde bunun '}' ayracı duruyorsa evet."""
    b = belirtecler[i]
    if b.tur != BelirtecTuru.METIN or "{" not in b.deger or getattr(b, "uclu_tirnak", False):
        return False
    acik = _essiz_ayraclar(b.deger)[0]
    if acik is None or not _IFADE_BASI.match(acik):
        return False
    for j in range(i + 1, len(belirtecler)):
        s = belirtecler[j]
        if s.satir != b.satir or s.tur == BelirtecTuru.YENI_SATIR:
            return False
        if s.tur == BelirtecTuru.METIN and "}" in s.deger and not getattr(s, "uclu_tirnak", False):
            if _essiz_ayraclar(s.deger)[1] is not None:
                return True
    return False


def ic_tirnak_supheleri(belirtecler):
    """Sözdizimi geçerli ama {...} bölümünde kendi tırnağı yazılmış görünen metinler: "{birleştir(l, ", ")}" iki ayrı
    argümandır. İlk metin kapanmamış bir çağrı ya da indeksle bitmeli, ayracı virgülden sonraki metinde kapanmalı.
    Belirteç listesi döner."""
    supheli = []
    for i, b in enumerate(belirtecler[:-2]):
        v, s = belirtecler[i + 1], belirtecler[i + 2]
        if b.tur != BelirtecTuru.METIN or v.tur != BelirtecTuru.VIRGUL or s.tur != BelirtecTuru.METIN:
            continue
        if not ic_tirnakla_bolunmus_mu(belirtecler, i):
            continue
        acik, kapali = _essiz_ayraclar(b.deger)[0], _essiz_ayraclar(s.deger)[1]
        m = _ACIK_CAGRI.search(acik)
        if m and kapali is not None:
            ac, kapa = "()" if m.group()[1] == "(" else "[]"
            if kapali.count(kapa) > kapali.count(ac):
                supheli.append(b)
    return supheli


def degilseyi_ayir(belirtecler):
    """Koşulun ardından aynı satırda gelen 'değilse', 'değil ise' demektir ('x == 5 değilse', '"Gül" l içinde değilse'): iki
    belirtece ayrılmış yeni liste döner. Satır başındaki, 'ise'den ya da ':'den sonraki 'değilse' ise öteki dalı başlatır."""
    T = BelirtecTuru
    ayrilacak = []
    for i, b in enumerate(belirtecler):
        if b.tur != T.DEGILSE or i == 0 or b.satir != belirtecler[i - 1].satir or turkce_kucuk(str(b.deger)) == "yoksa":
            continue
        derinlik, j = 0, i - 1
        while j >= 0:
            tur = belirtecler[j].tur
            if tur in (T.SAG_PARANTEZ, T.SAG_KOSELI, T.SAG_SUSLU):
                derinlik += 1
            elif tur in (T.SOL_PARANTEZ, T.SOL_KOSELI, T.SOL_SUSLU):
                derinlik -= 1
            if derinlik < 0 or (derinlik == 0 and tur in (T.ISE, T.IKI_NOKTA, T.DEGILSE, T.EGER, T.YENI_SATIR, T.GIRINTI, T.CIKINTI)):
                break
            j -= 1
        if j < i - 1 and (j < 0 or belirtecler[j].tur not in (T.ISE, T.IKI_NOKTA)):
            ayrilacak.append(i)
    if not ayrilacak:
        return belirtecler
    yeni = list(belirtecler)
    for i in reversed(ayrilacak):
        b = yeni[i]
        yeni[i:i + 1] = [Belirtec(T.DEGIL, "değil", b.satir, b.sutun), Belirtec(T.ISE, "ise", b.satir, b.sutun + 5)]
    return yeni


def tek_aralikli_liste_mi(dugum):
    """'[1 .. 5]': '..' ile yazılmış aralığın kendisini tek öğe olarak tutan liste ('[aralık(1, 5)]' bilerek yazılmış sayılır)."""
    if type(dugum) is not ListeDugumu or len(dugum.elemanlar) != 1:
        return False
    o = dugum.elemanlar[0]
    return (type(o) is IslevCagrisiDugumu and type(o.hedef) is DegiskenDugumu and o.hedef.ad == "aralık"
            and (o.satir, o.sutun) == (o.hedef.satir, o.hedef.sutun))


class SozdizimCozumleyici:
    def __init__(self, belirtecler, dosya_adi="<kod>", kaynak_kod=""):
        self.belirtecler = degilseyi_ayir(belirtecler)
        self.dosya_adi = dosya_adi
        self.kaynak_kod = unicodedata.normalize("NFC", kaynak_kod) if kaynak_kod else ""
        self.indeks = 0
        self._dongu_derinligi = 0
        self._eklenen_alanlar = []  # ayrıştırılan kalıbın metotlarında 'bu.ad = …' ile atanan adlar
        self._islev_derinligi = 0
        self._parantez_derinligi = 0
        self._koleksiyon_derinligi = None  # 'içinde'den önceki koleksiyon okunurken bulunulan parantez derinliği
        self._aralik_ifadesi_engeli = False
        self._kosul_ifadesi_engeli = False
        self._yoksa_engeli = False
        self._sistem_kipi = None
        self._bicimli_metin_ici = False  # "{...}" içindeki ifade için açılan alt çözümleyici mi?

    _GORUNMEZ_BELIRTEC_ADLARI = {
        "dosya sonu": "Dosya sonu", "ifadenin sonu": "İfadenin sonu",
        "satır sonu": "Satır sonu", "girinti": "Girinti",
    }

    def _belirtec_gosterimi(self, b, cumle_basi=False):
        """Hata iletisinde belirtecin gösterimi: görünür belirteç tırnak içinde, satır/dosya sonu sözle anlatılır."""
        if b.tur == BelirtecTuru.DOSYA_SONU:
            ad = "ifadenin sonu" if self._bicimli_metin_ici else "dosya sonu"
        elif b.tur == BelirtecTuru.YENI_SATIR and b.deger != ";":
            ad = "satır sonu"
        elif b.tur in (BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI):
            ad = "girinti"
        else:
            return f"'{b.deger}'"
        return self._GORUNMEZ_BELIRTEC_ADLARI[ad] if cumle_basi else ad

    def _sistem_kipinde_mi(self):
        """Kaynak '# kip: sistem' bildirimiyle başlıyor mu? ('uzaklık:' erişimi yalnız sistem kipinde vardır.)"""
        if self._sistem_kipi is None:
            try:
                self._sistem_kipi = bool(self.kaynak_kod) and kip_belirle(self.kaynak_kod)[0] == "sistem"
            except Exception:
                self._sistem_kipi = False
        return self._sistem_kipi

    def _kaynak_arasi(self, bas_b, bit_b):
        """İki belirteç arasındaki kaynak metni (aynı satırdaysa), değilse None."""
        if not self.kaynak_kod or bas_b.satir != bit_b.satir or not bas_b.satir or not bas_b.sutun or not bit_b.sutun:
            return None
        satirlar = self.kaynak_kod.splitlines()
        if bas_b.satir > len(satirlar):
            return None
        return satirlar[bas_b.satir - 1][bas_b.sutun - 1:bit_b.sutun - 1].strip()

    def _eski_dilim_hatasi(self, koseli_b):
        """'[a .. b]' eski (iki ucu dahil) dilim yazımını sonuna kadar okuyup somut öneriyle sözdizimi hatası verir."""
        nn_b = self._ilerle()  # '..'
        eski_engel = self._aralik_ifadesi_engeli
        bit_bas_b = self._mevcut()
        if not self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI, BelirtecTuru.ADIM) and self._ulestirme_degeri_al() is None:
            self._aralik_ifadesi_engeli = True
            try:
                self._ifade()
            finally:
                self._aralik_ifadesi_engeli = eski_engel
        bit_son_b = self._mevcut()
        adim_metni = None
        ulestirme = self._ulestirme_degeri_al()
        if self._eslesiyor_mu(BelirtecTuru.ADIM):
            self._ilerle()
            adim_bas_b = self._mevcut()
            self._aralik_ifadesi_engeli = True
            try:
                self._ifade()
            finally:
                self._aralik_ifadesi_engeli = eski_engel
            adim_metni = self._kaynak_arasi(adim_bas_b, self._mevcut())
            if adim_metni is None:
                adim_metni = ""
        elif ulestirme is not None:
            self._ilerle()
            adim_metni = str(ulestirme)
        kapanis_b = self._mevcut()
        ipucu = ESKI_DILIM_GENEL_IPUCU
        if kapanis_b.tur == BelirtecTuru.SAG_KOSELI:
            bas = self._kaynak_arasi(koseli_b, nn_b)
            bit = self._kaynak_arasi(bit_bas_b, bit_son_b)
            eski = self._kaynak_arasi(koseli_b, kapanis_b)
            if bas is not None and bas.startswith("["):
                bas = bas[1:].strip()
            if eski is not None and eski.startswith("["):
                eski = eski[1:].strip()
            if None not in (bas, bit, eski) and adim_metni != "":
                oneri = eski_dilim_onerisi(bas, bit, adim_metni)
                if oneri is not None:
                    ipucu = f"'[{eski}]' yerine '{oneri}' yaz."
        raise SozdizimHatasi(
            ESKI_DILIM_ILETISI,
            satir=nn_b.satir,
            sutun=nn_b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu,
        )

    def _mevcut(self):
        if self.indeks < len(self.belirtecler):
            return self.belirtecler[self.indeks]
        return self.belirtecler[-1]

    def _onceki(self):
        if self.indeks > 0:
            return self.belirtecler[self.indeks - 1]
        return self.belirtecler[0]

    def _sonraki(self, kac=1):
        hedef = self.indeks + kac
        if hedef < len(self.belirtecler):
            return self.belirtecler[hedef]
        return self.belirtecler[-1]

    def _eslesiyor_mu(self, *turler):
        belirtecler, i = self.belirtecler, self.indeks  # en sık çağrılan yardımcı: _mevcut() yerinde açılmıştır
        return (belirtecler[i] if i < len(belirtecler) else belirtecler[-1]).tur in turler

    def _ilerle(self):
        b = self._mevcut()
        if self.indeks < len(self.belirtecler) - 1:
            self.indeks += 1
        return b

    def _tuket(self, tur, hata_mesaji, ipucu=None):
        if self._eslesiyor_mu(tur):
            return self._ilerle()
        mevcut = self._mevcut()
        raise SozdizimHatasi(
            mesaj=hata_mesaji,
            satir=mevcut.satir,
            sutun=mevcut.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )

    def _kapanis_tuket(self, tur, hata_mesaji, acan_b, ipucu=None):
        """acan_b ile açılan ayracın kapanışını tüketir. Kapanış yerine satır bitmişse kapanmayan ayracın satırını, aynı
        satırda başka bir şey gelmişse araya yazılması unutulanı (yoksa ipucu'nu) gösterir."""
        if self._eslesiyor_mu(tur):
            return self._ilerle()
        b = self._mevcut()
        if b.tur == BelirtecTuru.DOSYA_SONU or b.tur in self._ACAN_AYRAC or b.satir != self._onceki().satir:
            ipucu = None if self._bicimli_metin_ici else f"{acan_b.satir}. satırda açılan '{acan_b.deger}' kapatılmamış."
        else:
            ipucu = self._yan_yana_ipucu(ayrac_ipucu=ipucu)
        return self._tuket(tur, hata_mesaji, ipucu)

    _SATIR_BITIRENLER = (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU)
    _ACAN_AYRAC = {BelirtecTuru.SAG_PARANTEZ: "(", BelirtecTuru.SAG_KOSELI: "[", BelirtecTuru.SAG_SUSLU: "{"}
    _ATAMA_ISLECLERI = (
        BelirtecTuru.ATAMA, BelirtecTuru.ARTI_ATAMA, BelirtecTuru.EKSI_ATAMA, BelirtecTuru.CARPI_ATAMA,
        BelirtecTuru.BOLU_ATAMA, BelirtecTuru.TAM_BOLU_ATAMA, BelirtecTuru.MOD_ATAMA, BelirtecTuru.US_ATAMA,
    )

    def _deyim_sonunu_dogrula(self):
        """Her deyim kendi satırındadır ya da ';' ile ayrılır. Satırın kalanı eskiden sessizce ayrı bir deyim sayılırdı:
        'yaz "Merhaba"' hiçbir şey yazmaz, 'x = 5 3' x'e 5 verirdi. Dondurulmuş sistem kipinde denetlenmez."""
        if (self._eslesiyor_mu(*self._SATIR_BITIRENLER) or self._onceki().tur in self._SATIR_BITIRENLER
                or self._sistem_kipinde_mi()):
            return
        raise self._satir_suruyor_hatasi("Her deyim kendi satırına yazılır ya da ';' ile ayrılır; arada bir işleç ya da virgül de "
                                         "unutulmuş olabilir.")

    def _baslik_sonunu_dogrula(self, ipucu):
        """Blok başlığının (eğer x > 3, her x içinde l) ardından aynı satırda başka bir şey gelemez."""
        if not (self._eslesiyor_mu(*self._SATIR_BITIRENLER, BelirtecTuru.GIRINTI, BelirtecTuru.SON)
                or self._onceki().satir != self._mevcut().satir or self._sistem_kipinde_mi()):
            raise self._satir_suruyor_hatasi(ipucu, baslik=True)

    def _satir_suruyor_hatasi(self, ipucu, baslik=False):
        """Deyim ya da başlık bitti ama satır sürüyor: neyin unutulduğunu anlatan hata; belirgin değilse genel ipucu."""
        b, s = self._mevcut(), self._sonraki(1)
        if b.tur in self._ACAN_AYRAC:
            ozel = f"Bu '{b.deger}' fazladan: karşılığı olan bir '{self._ACAN_AYRAC[b.tur]}' yok."
        elif b.tur == BelirtecTuru.VIRGUL:
            ozel = self._ondalik_virgul_ipucu(b) or "Birden çok değer köşeli parantezle liste olarak yazılır: [1, 2]"
        elif baslik and b.tur == BelirtecTuru.SOL_SUSLU:
            ozel = "Bloklar süslü parantezle değil, alt satırdan başlayan girintiyle (4 boşluk) yazılır."
        elif baslik and s.tur in self._ATAMA_ISLECLERI:
            ozel = None  # 'her x içinde l y = x': gövde aynı satırda
        else:
            ozel = self._yan_yana_ipucu()
        gosterim = "bir metin" if b.tur == BelirtecTuru.METIN else self._belirtec_gosterimi(b)
        return SozdizimHatasi(
            mesaj=f"Satırın burada bitmesi bekleniyordu, ama {gosterim} geldi.",
            satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ozel or ipucu
        )

    def _girinti_hatasi(self, onceki, govde_bitti=False):
        """Blok başlatmayan bir satırdan (deyim: onceki) sonra daha içeriden başlayan satır. En üst düzeyde eskiden sessizce kabul
        edilirdi: 'eğer x > 5 ise yaz("a")' satırının altına içeriden yazılan ikinci satır koşula bağlı sanılır, hep çalışırdı."""
        b = self._mevcut()
        ifade = onceki.ifade if isinstance(onceki, IfadeDeyimiDugumu) else None
        if govde_bitti or isinstance(onceki, (EgerDugumu, IslevTanimDugumu)):
            ipucu = "Önceki satırın gövdesi kendi satırında bitti. Birden çok satırlık bloğun ilk deyimi de alt satıra yazılır."
        elif isinstance(ifade, IcindeDugumu) or isinstance(ifade, IkiTerimliIslemDugumu) and ifade.islec in _KOSUL_ISLECLERI:
            ipucu = "Önceki satır bir koşulsa sonuna `ise` yaz: x > 3 ise"
        else:
            ipucu = ("Satırı öncekiyle aynı hizaya getir; girinti yalnızca blok başlatan satırdan (eğer, her, iken, işlev, "
                     "kalıp ...) sonra artar.")
        return SozdizimHatasi(
            mesaj="Beklenmeyen girinti: bu satır öncekinden daha içeride, ama yeni bir blok başlamadı.",
            satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu
        )

    def _ondalik_virgul_ipucu(self, b):
        """'3,5' yazımı için ipucu; virgülün iki yanında bitişik sayı yoksa None."""
        o, s = self._onceki(), self._sonraki(1)
        if (o.satir == b.satir == s.satir and o.tur == s.tur == BelirtecTuru.SAYI and s.sutun == b.sutun + 1):
            return f"Ondalık sayılarda virgül yerine nokta kullanılır: {o.deger}.{s.deger}"
        return None

    def _soldaki_terim(self, sag):
        """sag indeksinin hemen solunda biten terimin ('x', 'bu.ad', 'l[0]', 'f(2).ekle') ilk belirtecinin indeksi ve
        kaynaktaki metni; solda terim yoksa (None, None)."""
        i = sag - 1
        while i >= 0:
            if self.belirtecler[i].tur in self._ACAN_AYRAC:
                derinlik = 0
                while i >= 0:
                    t = self.belirtecler[i].tur
                    derinlik += (t in self._ACAN_AYRAC) - (t in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU))
                    if derinlik == 0:
                        break
                    i -= 1
                if i > 0 and (self._ad_belirteci_mi(self.belirtecler[i - 1]) or self.belirtecler[i - 1].tur in self._ACAN_AYRAC):
                    i -= 1  # 'l[0]', 'f(2)': ayracın önündeki terim
                    continue
            elif i > 1 and self.belirtecler[i - 1].tur == BelirtecTuru.NOKTA:
                i -= 2
                continue
            elif not (self._ad_belirteci_mi(self.belirtecler[i]) or self.belirtecler[i].tur in (BelirtecTuru.SAYI, BelirtecTuru.METIN)):
                return None, None
            break
        if i < 0:
            return None, None
        bas, son = self.belirtecler[i], self.belirtecler[sag]
        metin = self._kaynak_arasi(bas, son)
        if not metin or "\t" in self.kaynak_kod.splitlines()[bas.satir - 1]:
            metin = str(self.belirtecler[sag - 1].deger) if self._ad_belirteci_mi(self.belirtecler[sag - 1]) else "x"
        return i, metin

    def _ad_belirteci_mi(self, b):
        return b.tur not in (BelirtecTuru.METIN, BelirtecTuru.SAYI) and self._ad_mi(b)

    def _yan_yana_ipucu(self, ayrac_ipucu=None):
        """Biten bir değerin hemen ardından, aynı satırda gelen belirteç için ipucu: unutulan parantezi, işleci ya da başka
        dilden alışılan yazımı gösterir ('yaz "a"', 'd boş ise', 'a and b', 'öğrenci sayısı = 5'). Belirgin bir neden
        yoksa None; parantez içinde (ayrac_ipucu verildiğinde) o ipucu."""
        from petek.calisma import ozel_ad_ipucu
        from petek.yerlesik import _YERLESIK_BASLANGIC
        T, islev_mi = BelirtecTuru, self._islev_adi_mi
        o, b, s = self._onceki(), self._mevcut(), self._sonraki(1)
        if b.tur == T.KISA_ISLEV:
            return BUYUK_ESIT_IPUCU
        if self._her_mi():
            return "Küme kurucu köşeli parantezle yazılır: [x * 10 her x için sayılar içinde]"
        if b.tur == T.EGER:
            return ARA_SOZCUK_IPUCLARI["if"]
        b_ad = self._ad_belirteci_mi(b)
        sayi = self._kaynak_arasi(o, b) if o.tur == T.SAYI and b_ad else None
        if sayi and b.sutun == o.sutun + len(sayi):  # '2x'
            return f"Çarpma için araya '*' yaz: {sayi} * {b.deger}"
        deger_mi = b.tur in (T.SAYI, T.METIN, T.DOGRU, T.YANLIS, T.BOS)
        goster = '"..."' if b.tur == T.METIN else str(b.deger)
        bas, terim = self._soldaki_terim(self.indeks)
        ad = str(o.deger) if bas is not None and self._ad_belirteci_mi(o) else None  # noktalıysa son parçası
        kucuk = turkce_kucuk(ad) if ad else None
        noktali = ad is not None and self.belirtecler[self.indeks - 2].tur == T.NOKTA and self.indeks > 1
        deyim_basi = ad is not None and (bas == 0 or self.belirtecler[bas - 1].tur in (
            *self._SATIR_BITIRENLER, T.GIRINTI, T.ISE, T.DEGILSE, T.IKI_NOKTA, T.DEGISKEN, T.SABIT))
        # 'öğrenci sayısı = 5', 'let x = 5'
        if b_ad and deyim_basi and not noktali and s.tur in self._ATAMA_ISLECLERI:
            if kucuk in BAS_SOZCUK_IPUCLARI:
                return BAS_SOZCUK_IPUCLARI[kucuk].format(ad, b.deger)
            if kucuk in TUR_SOZCUKLERI:
                return (f"Adlarda boşluk olmaz: tek bir adsa `{ad}_{b.deger} {s.deger} ...` yaz; `{ad}` türüyse önüne yazılmaz, "
                        f"`{b.deger} {s.deger} ...` yeter.")
            return f"Adlarda boşluk olmaz; sözcükleri '_' ile birleştir: {ad}_{b.deger} {s.deger} ..."
        # 'x: tam = 5'
        if b.tur == T.IKI_NOKTA and deyim_basi and not noktali and self._ad_belirteci_mi(s):
            return f"Türüyle tanımlamak için başına `değişken` yaz: değişken {ad}: {s.deger} = ..."
        # 'case 1: yaz(1)'
        onceki = self.belirtecler[bas - 1] if b.tur == T.IKI_NOKTA and bas else None
        if onceki and self._ad_belirteci_mi(onceki) and turkce_kucuk(str(onceki.deger)) in ("case", "when"):
            return DURUM_IPUCU
        # 'a and b', 'x eşittir 5', 'a ya da b'
        sozcuk = turkce_kucuk(str(b.deger)) if b_ad else None
        if sozcuk in ("olmalı", "olmali"):  # 'x = 5 olmalı'
            return SOZLESME_IPUCU
        if sozcuk in ARA_SOZCUK_IPUCLARI and (sozcuk != "ya" or turkce_kucuk(str(s.deger)) == "da"):
            return ARA_SOZCUK_IPUCLARI[sozcuk].format(b.deger)
        # 'vur() ma(yaş < 18)', 'vur()MA(...)'
        if o.tur == T.SAG_PARANTEZ and sozcuk in self._TUM_CAGRI_SONU_EKLER:
            kuyruk = "(koşul)" if sozcuk in ("ma", "me") else "(...)" if sozcuk in self._ZINCIR_EKLER else ""
            return f"Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır: vur(){sozcuk}{kuyruk}"
        # 'x değil 5'
        if o.tur == T.DEGIL and (deger_mi or b_ad):
            sol = self._soldaki_terim(self.indeks - 1)[1]
            if islev_mi(sol):  # 'yaz değil doğru'
                return f"İşlev çağrısı parantezle yazılır: {sol}(değil {goster})"
            return f"'Eşit değil' `!=` ile yazılır: {sol or 'x'} != {goster}"
        # 'd boş ise', 'd boş değil', 'x 5 iken'
        islec = "!=" if s.tur == T.DEGIL else "=="
        karsilastirma = f"Karşılaştırma `{islec}` ile yazılır: {terim or 'x'} {islec} {goster}"
        if deger_mi and s.tur in (T.DEGIL, T.ISE, T.IKEN, T.VE, T.VEYA, T.OLANA):
            return karsilastirma
        if ad and (deger_mi or b_ad or b.tur == T.SOL_SUSLU):
            if b.tur == T.METIN and kucuk in ("f", "r", "b", "u", "fr", "rf") and b.sutun == o.sutun + len(ad):
                return f"Metnin önüne '{ad}' yazılmaz: {{ad}} gibi yer tutucular her metinde çalışır."
            if kucuk in BAS_SOZCUK_IPUCLARI and not noktali:
                return BAS_SOZCUK_IPUCLARI[kucuk].format(ad, goster)
            if b_ad and kucuk in ("yeni", "new"):
                return ozel_ad_ipucu(ad)
            # 'yaz "a"', 'l.ekle 5', 'print x'; satır başında olmayan 'liste yaz(1)' ise ayrı bir deyimin başıdır
            if deyim_basi or not (b_ad and s.tur == T.SOL_PARANTEZ):
                tek = f"({goster})" if s.tur in self._SATIR_BITIRENLER else "(...)"
                turkce = INGILIZCE_SOZLUK.get(kucuk) or INGILIZCE_CAGRILAR.get(ascii_katla(kucuk))
                if turkce:
                    ing_ipucu = f"Petek'te `{ad}` yerine `{turkce}` kullanılır"
                    if not callable(_YERLESIK_BASLANGIC.get(turkce)):
                        return ing_ipucu + "."
                    return f"{ing_ipucu}; işlev çağrısı parantezle yazılır: {terim[:-len(ad)]}{turkce}{tek}"
                if noktali or islev_mi(ad):
                    return f"İşlev çağrısı parantezle yazılır: {terim}{tek}"
        # 'x çift_mi', '"Merhaba" yaz'
        if b_ad and s.tur != T.SOL_PARANTEZ and islev_mi(b.deger):
            return f"İşlev çağrısı parantezle yazılır: {b.deger}({terim or '...'})"
        if b.tur in (T.BOS, T.DOGRU, T.YANLIS):
            return karsilastirma
        if ad and not noktali and b_ad and s.tur != T.SOL_PARANTEZ:
            tek_ad = f"tek bir adsa sözcükleri '_' ile birleştir: {ad}_{b.deger}"
            if ayrac_ipucu:
                return f"{ayrac_ipucu} İkisi {tek_ad}"
            return f"Adlarda boşluk olmaz; ikisi {tek_ad}. Bir işlevi çağırıyorsan parantez kullan: {ad}({b.deger})"
        if ayrac_ipucu:
            return ayrac_ipucu
        if ad and deger_mi:
            if deyim_basi:
                return f"Değer vermek için `{terim} = {goster}`, işlev çağırmak için `{terim}({goster})` yaz."
            return f"Arada bir işleç eksik; bir işlevi çağırıyorsan parantez kullan: {terim}({goster})"
        if o.tur == b.tur == T.METIN:
            return "Metinleri birleştirmek için araya `+` koy."
        return None

    def _islev_adi_mi(self, ad):
        """ad yerleşik bir işlevin ya da bu dosyada 'işlev ad' ile tanımlanan bir işlevin adı mı?"""
        from petek.yerlesik import _YERLESIK_BASLANGIC
        return callable(_YERLESIK_BASLANGIC.get(ad)) or any(
            x.tur == BelirtecTuru.ISLEV and y.deger == ad for x, y in zip(self.belirtecler, self.belirtecler[1:]))

    def _yeni_satirlari_atla(self):
        while self._eslesiyor_mu(BelirtecTuru.YENI_SATIR):
            self._ilerle()

    def _ifade_kosulsuz(self):
        """'ise' anahtar kelimesini ifade düzeyinde tüketmeden ifade okur."""
        eski = self._kosul_ifadesi_engeli
        self._kosul_ifadesi_engeli = True
        try:
            return self._ifade()
        finally:
            self._kosul_ifadesi_engeli = eski

    def _ifade_yoksasiz(self):
        """'yoksa' boş-birleştirme operatörünü parantez dışında devre dışı bırakarak ifade okur."""
        eski = self._yoksa_engeli
        self._yoksa_engeli = True
        try:
            return self._ifade()
        finally:
            self._yoksa_engeli = eski

    def _yumusak_ad_cagrisi_mi(self):
        """Satır başındaki yumuşak kelime yapı başlatmıyor, değişken adı mı? Ardından '.' gelen kelime hep addır; '['
        yalnız köşeli ayraçla sürmeyen yapılarda (döngü, her, hücre) kesindir: 'üret [1, 2]' bir liste üretir."""
        b = self._mevcut()
        if turkce_kucuk(str(b.deger)) not in YUMUSAK_KELIMELER:
            return False
        if self._sonraki(1).tur == BelirtecTuru.NOKTA:
            return True
        return (self._sonraki(1).tur == BelirtecTuru.SOL_KOSELI
                and b.tur in (BelirtecTuru.DONGU, BelirtecTuru.HER, BelirtecTuru.HUCRE))

    def _satirda_ise_var_mi(self, deyim_baglami=False):
        """Mevcut konumdan satır sonuna kadar parantez/köşeli/süslü dışında 'ise' olup olmadığını denetler."""
        if deyim_baglami and not self._yumusak_ad_cagrisi_mi():
            if self._eslesiyor_mu(
                BelirtecTuru.DEGISKEN, BelirtecTuru.SABIT, BelirtecTuru.DONDUR,
                BelirtecTuru.KIR, BelirtecTuru.DEVAM, BelirtecTuru.IKEN,
                BelirtecTuru.ICIN, BelirtecTuru.DONGU, BelirtecTuru.HER,
                BelirtecTuru.SEC, BelirtecTuru.DENE, BelirtecTuru.KULLAN,
                BelirtecTuru.KALIP, BelirtecTuru.HUCRE,
            ):
                return False
            if self._islev_tanimi_mi():
                return False
            if self._eslesiyor_mu(BelirtecTuru.SUREKLI) and self._sonraki(1).tur == BelirtecTuru.TEKRARLA:
                return False
            if self._atama_hedefi_mi() or self._coklu_atama_hedefi_mi():
                return False
            if self._hata_dondur_mu():
                return False
            if self._sikisik_kalip_mi():
                return False
            if self._acik_tanim_mi():
                return False

        idx = self.indeks
        derinlik = 0
        acici_turler = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici_turler = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)
        while idx < len(self.belirtecler):
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
                break
            if b.tur in acici_turler:
                derinlik += 1
            elif b.tur in kapatici_turler:
                derinlik -= 1
                if derinlik < 0:
                    break
            elif derinlik == 0 and b.tur == BelirtecTuru.ISE:
                return True
            idx += 1
        return False

    def _cok_satirli_kosul_basliyor_mu(self):
        """Mevcut konumda yeni satır(lar) ardından GIRINTI geliyorsa True döndürür."""
        if not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR):
            return False
        idx = self.indeks
        while idx < len(self.belirtecler) and self.belirtecler[idx].tur == BelirtecTuru.YENI_SATIR:
            idx += 1
        return idx < len(self.belirtecler) and self.belirtecler[idx].tur == BelirtecTuru.GIRINTI

    def _secim_ifadesi_turu(self):
        """Mevcut konumda değer üreten 'seç <hedef>:' veya '<hedef> [değerine] göre:' ifadesi başlıyor mu?"""
        n = len(self.belirtecler)
        if self.indeks >= n:
            return None

        acici = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)

        # 1) Ön ekli 'seç <hedef> [:]\n    ...'
        if self._eslesiyor_mu(BelirtecTuru.SEC):
            idx = self.indeks + 1
            derinlik = 0
            hedef_var = False
            while idx < n:
                b = self.belirtecler[idx]
                if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU) and derinlik == 0:
                    break
                if b.tur in acici:
                    derinlik += 1
                    hedef_var = True
                elif b.tur in kapatici:
                    derinlik -= 1
                    if derinlik < 0:
                        return None
                elif derinlik == 0:
                    if b.tur == BelirtecTuru.IKI_NOKTA:
                        idx += 1
                        break
                    hedef_var = True
                idx += 1
            if hedef_var and derinlik == 0 and idx < n and self.belirtecler[idx].tur == BelirtecTuru.YENI_SATIR:
                while idx < n and self.belirtecler[idx].tur == BelirtecTuru.YENI_SATIR:
                    idx += 1
                if idx < n and self.belirtecler[idx].tur in (BelirtecTuru.GIRINTI, BelirtecTuru.SON):
                    return "sec"
            return None

        # 2) Son ekli '<hedef> [değerine] göre [:]\n    ...'
        islec_turleri = (
            BelirtecTuru.ARTI, BelirtecTuru.EKSI, BelirtecTuru.CARPI, BelirtecTuru.BOLU,
            BelirtecTuru.TAM_BOLU, BelirtecTuru.MOD, BelirtecTuru.US,
            BelirtecTuru.ESIT, BelirtecTuru.ESIT_DEGIL, BelirtecTuru.KUCUK, BelirtecTuru.KUCUK_ESIT,
            BelirtecTuru.BUYUK, BelirtecTuru.BUYUK_ESIT, BelirtecTuru.VE, BelirtecTuru.VEYA,
            BelirtecTuru.DEGIL, BelirtecTuru.BOSSA, BelirtecTuru.OK, BelirtecTuru.BORU,
            BelirtecTuru.VIRGUL, BelirtecTuru.ATAMA, BelirtecTuru.ISE, BelirtecTuru.IKI_NOKTA,
        )
        idx = self.indeks
        derinlik = 0
        while idx < n:
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU) and derinlik == 0:
                break
            if b.tur in acici:
                derinlik += 1
            elif b.tur in kapatici:
                derinlik -= 1
                if derinlik < 0:
                    return None
            elif derinlik == 0 and b.tur == BelirtecTuru.GORE and idx > self.indeks:
                prev = self.belirtecler[idx - 1]
                if prev.tur == BelirtecTuru.DEGERINE:
                    if idx - 1 > self.indeks and self.belirtecler[idx - 2].tur not in islec_turleri:
                        return "gore"
                elif prev.tur not in islec_turleri:
                    sonraki = idx + 1
                    if sonraki < n and self.belirtecler[sonraki].tur == BelirtecTuru.IKI_NOKTA:
                        sonraki += 1
                    if sonraki < n and self.belirtecler[sonraki].tur == BelirtecTuru.YENI_SATIR:
                        while sonraki < n and self.belirtecler[sonraki].tur == BelirtecTuru.YENI_SATIR:
                            sonraki += 1
                        if sonraki < n and self.belirtecler[sonraki].tur in (BelirtecTuru.GIRINTI, BelirtecTuru.SON):
                            return "gore"
            idx += 1
        return None

    def _deger_ifadesi(self):
        """Tek satırlık ifade, çok satırlı şart ifadesi veya değer üreten seçim ifadesi okur."""
        if self._cok_satirli_kosul_basliyor_mu():
            return self._cok_satirli_kosul_ifadesi()
        secim_turu = self._secim_ifadesi_turu()
        if secim_turu == "sec":
            b_sec = self._ilerle()  # 'seç'
            hedef = self._ifade_kosulsuz()
            return self._secim_ifadesi(hedef, b_sec.satir, b_sec.sutun)
        if secim_turu == "gore":
            hedef = self._ifade_kosulsuz()
            if self._eslesiyor_mu(BelirtecTuru.DEGERINE):
                self._ilerle()
            self._tuket(BelirtecTuru.GORE, "'değerine' kelimesinden sonra 'göre' bekleniyordu.")
            return self._secim_ifadesi(hedef, hedef.satir, hedef.sutun)
        return self._ifade()

    def _cok_satirli_kosul_ifadesi(self):
        """Girintili çok satırlı değer üreten şart ifadesini ('koşul ise değer ... yoksa değer') ayrıştırır."""
        self._yeni_satirlari_atla()
        b_girinti = self._tuket(
            BelirtecTuru.GIRINTI,
            "Çok satırlı şart ifadesi için girintili dallar bekleniyordu."
        )
        bas_satir = b_girinti.satir
        bas_sutun = b_girinti.sutun

        dallar = []
        varsayilan = None

        self._yeni_satirlari_atla()
        while not self._eslesiyor_mu(BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
            if varsayilan is not None:
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Çok satırlı şart ifadesinde 'yoksa'/'değilse' dalından sonra başka dal gelemez.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod
                )

            if self._eslesiyor_mu(BelirtecTuru.DEGILSE):
                self._ilerle()  # 'yoksa' veya 'değilse'
                if self._eslesiyor_mu(BelirtecTuru.EGER) or self._satirda_ise_var_mi(deyim_baglami=False):
                    if self._eslesiyor_mu(BelirtecTuru.EGER):
                        self._ilerle()
                    k = self._ifade_kosulsuz()
                    self._tuket(
                        BelirtecTuru.ISE,
                        "Çok satırlı şart ifadesinde her koşuldan sonra 'ise' bekleniyordu."
                    )
                    if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.OK):
                        self._ilerle()
                    v = self._ifade_yoksasiz()
                    dallar.append((k, v))
                else:
                    if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.OK):
                        self._ilerle()
                    varsayilan = self._ifade()
            else:
                if self._eslesiyor_mu(BelirtecTuru.EGER):
                    self._ilerle()
                k = self._ifade_kosulsuz()
                self._tuket(
                    BelirtecTuru.ISE,
                    "Çok satırlı şart ifadesinde her koşuldan sonra 'ise' bekleniyordu."
                )
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.OK):
                    self._ilerle()
                v = self._ifade_yoksasiz()
                dallar.append((k, v))

            if not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj=f"Çok satırlı şart ifadesi dalından sonra yeni satır bekleniyordu, '{mevcut.deger}' bulundu.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod
                )
            self._yeni_satirlari_atla()

        if self._eslesiyor_mu(BelirtecTuru.CIKINTI):
            self._ilerle()

        if not dallar or varsayilan is None:
            raise SozdizimHatasi(
                mesaj="Çok satırlı şart ifadesinde en az bir 'koşul ise değer' dalı ve sonunda 'yoksa'/'değilse' dalı bulunmalıdır.",
                satir=bas_satir,
                sutun=bas_sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu='Örnek:\n    puan >= 85 ise "Pekiyi"\n    yoksa "Diğer"'
            )

        return KosulIfadesiDugumu(dallar, varsayilan, satir=bas_satir, sutun=bas_sutun)

    def _parcali_islev_govdesi_mi(self):
        """Mevcut GIRINTI bloğunun parçalı/ifade odaklı işlev gövdesi ('k ise v ... yoksa v') olup olmadığını denetler."""
        if not self._eslesiyor_mu(BelirtecTuru.GIRINTI):
            return False

        acici_turler = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici_turler = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)
        yasak_turler = (
            BelirtecTuru.DONDUR,
            BelirtecTuru.KIR,
            BelirtecTuru.DEVAM,
            BelirtecTuru.DEGISKEN,
            BelirtecTuru.SABIT,
            BelirtecTuru.KULLAN,
            BelirtecTuru.IKEN,
            BelirtecTuru.DENE,
            BelirtecTuru.SEC,
            BelirtecTuru.KALIP,
            BelirtecTuru.HUCRE,
            BelirtecTuru.ISLEV,
            BelirtecTuru.ATAMA,
            BelirtecTuru.ARTI_ATAMA,
            BelirtecTuru.EKSI_ATAMA,
            BelirtecTuru.CARPI_ATAMA,
            BelirtecTuru.BOLU_ATAMA,
            BelirtecTuru.TAM_BOLU_ATAMA,
            BelirtecTuru.MOD_ATAMA,
            BelirtecTuru.US_ATAMA,
        )

        idx = self.indeks + 1
        n = len(self.belirtecler)
        derinlik = 0
        satirlar = []
        ilk_tur = None
        son_tur = None
        ise_var = False

        while idx < n:
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
                break
            if b.tur == BelirtecTuru.GIRINTI:
                return False

            if b.tur == BelirtecTuru.YENI_SATIR and derinlik == 0:
                if ilk_tur is not None:
                    if son_tur == BelirtecTuru.IKI_NOKTA:
                        return False
                    satirlar.append((ilk_tur, son_tur, ise_var))
                    ilk_tur = None
                    son_tur = None
                    ise_var = False
                idx += 1
                continue

            if b.tur != BelirtecTuru.YENI_SATIR:
                if ilk_tur is None:
                    ilk_tur = b.tur
                son_tur = b.tur

            if b.tur in acici_turler:
                derinlik += 1
            elif b.tur in kapatici_turler:
                derinlik -= 1
                if derinlik < 0:
                    return False
            elif derinlik == 0:
                if b.tur in yasak_turler:
                    return False
                if b.tur == BelirtecTuru.TANIMLAYICI and ascii_katla(turkce_kucuk(str(b.deger))) == "olmali":
                    return False
                if b.tur == BelirtecTuru.ISE:
                    ise_var = True

            idx += 1

        if ilk_tur is not None:
            if son_tur == BelirtecTuru.IKI_NOKTA:
                return False
            satirlar.append((ilk_tur, son_tur, ise_var))

        if derinlik != 0 or len(satirlar) < 2:
            return False

        for _, _, satir_ise_var in satirlar[:-1]:
            if not satir_ise_var:
                return False

        son_ilk_tur, _, son_ise_var = satirlar[-1]
        if son_ilk_tur != BelirtecTuru.DEGILSE or son_ise_var:
            return False

        return True

    # -------------------------------------------------------------
    # Ana Giriş Noktası
    # -------------------------------------------------------------
    def ayristir(self):
        ozyineleme_sinirini_yukselt()
        try:
            self._son_belirtecini_reddet()
            deyimler = []
            self._yeni_satirlari_atla()

            while not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
                if self._eslesiyor_mu(BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI):
                    if deyimler and self._eslesiyor_mu(BelirtecTuru.GIRINTI) and not self._sistem_kipinde_mi():
                        raise self._girinti_hatasi(deyimler[-1])  # programın tümü içeriden başlayabilir
                    self._ilerle()
                    continue
                if self._ornekler_basi_mi():
                    deyimler.append(self._ornekler_blogu(deyimler[-1] if deyimler else None))
                    self._yeni_satirlari_atla()
                    continue
                deyim = self._deyim()
                if deyim:
                    deyimler.append(deyim)
                self._deyim_sonunu_dogrula()
                self._yeni_satirlari_atla()
        except RecursionError:
            b = self._mevcut()
            raise SozdizimHatasi(
                mesaj="Program çok derin iç içe yapılar içeriyor; ayrıştırıcının derinlik sınırı aşıldı.",
                satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="İç içe parantezleri ya da blokları azalt; uzun ifadeleri ara değişkenlere böl."
            ) from None
        except SozdizimHatasi as h:
            satirlar = (h.satir, self._onceki().satir)
            if any(b.satir in satirlar and ic_tirnakla_bolunmus_mu(self.belirtecler, i) for i, b in enumerate(self.belirtecler)):
                h.ipucu = IC_TIRNAK_IPUCU
            raise

        return ProgramDugumu(deyimler)

    def _ic_tirnagi_reddet(self, b):
        """"{kişi["ad"]}": metin "{kişi[" ile biter, ardından gelen ad ya da metin aynı satırda ayrı bir deyim sayılırdı ve
        program sessizce yanlış çıktı verirdi. Metnin hemen ardından işleçsiz bir ad, sayı ya da metin (ya da iki metin
        arasına boşluksuz sıkışmış bir anahtar kelime) geliyorsa reddeder."""
        s, s2 = self._sonraki(1), self._sonraki(2)
        bitisik = s.satir == b.satir and s.sutun == b.bitis_sutun + 1 and s2.tur == BelirtecTuru.METIN \
            and s2.sutun == s.sutun + len(str(s.deger))
        if (bitisik or s.tur in (BelirtecTuru.TANIMLAYICI, BelirtecTuru.SAYI, BelirtecTuru.METIN)) \
                and ic_tirnakla_bolunmus_mu(self.belirtecler, self.indeks):
            raise SozdizimHatasi(
                mesaj=IC_TIRNAK_ILETISI, satir=b.satir, sutun=b.bitis_sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=IC_TIRNAK_IPUCU
            )

    def _ornekler_basi_mi(self):
        """Satır bir 'örnekler:' bloğu mu başlatıyor? ('örnekler' + isteğe bağlı ':' + satır sonu + girinti)"""
        b = self._mevcut()
        if b.tur != BelirtecTuru.TANIMLAYICI or ascii_katla(turkce_kucuk(str(b.deger))) != "ornekler":
            return False
        s1 = self._sonraki(1)
        if s1.tur == BelirtecTuru.IKI_NOKTA:
            s2 = self._sonraki(2)
            return s2.tur == BelirtecTuru.YENI_SATIR and s2.deger != ";"
        return s1.tur == BelirtecTuru.YENI_SATIR and s1.deger != ";" and self._sonraki(2).tur == BelirtecTuru.GIRINTI

    def _ornekler_blogu(self, onceki):
        """'örnekler:' bloğu: en dış düzeyde, bir işlev tanımının hemen ardından; her satır sınanacak bir ifade."""
        b = self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        if not isinstance(onceki, IslevTanimDugumu):
            raise SozdizimHatasi(
                mesaj="`örnekler` bloğu bir işlev tanımından hemen sonra gelmeli.",
                satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Örnek: 'işlev kare(x) = x * x' satırının altına 'örnekler:' yaz, girintili satırlara 'kare(3) == 9' gibi beklentiler ekle."
            )
        ifadeler = []
        for d in self._blok(ornekler=True):
            if not isinstance(d, IfadeDeyimiDugumu):
                raise SozdizimHatasi(
                    mesaj="`örnekler` bloğuna yalnızca sınanacak ifadeler yazılır (ör. kare(3) == 9).",
                    satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu="Atama ya da döngü gibi deyimleri işlevin içine ya da bir sınav işlevine (işlev test_...) taşı."
                )
            ifadeler.append(d.ifade)
        return OrneklerDugumu(onceki.ad, ifadeler, satir=b.satir, sutun=b.sutun)

    def _son_hatasi(self, b):
        return SozdizimHatasi(
            mesaj="'son' artık kullanılmıyor: bloklar Python'daki gibi yalnız girintiyle biter.",
            satir=b.satir,
            sutun=b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Bu 'son' kelimesini sil; bloğun bittiğini girintiyi geri alarak göster. "
                  "Boş bir blok gerekiyorsa içine yalnızca 'boş' yaz."
        )

    def _son_belirtecini_reddet(self):
        """'son' blok kapatıcısı dilden kaldırıldı (karar: 2026-11-27): bloklar Python'daki gibi yalnız
        girintiyle biter. Eski kod sessizce farklı çalışmasın diye satırda tek başına duran 'son' (eski blok kapatıcı;
        başka anlamı yok) taşıma ipucuyla açık hata verir. 'son' yumuşak anahtar kelime olarak değişken adı olabilir
        ('son = 5', 'yazdır(son)', 'x.son'); blok başlığından hemen sonra gelen 'son' (_blok) da aynı hatayı verir."""
        satir_basi = (BelirtecTuru.YENI_SATIR, BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI)
        satir_sonu = (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU)
        n = len(self.belirtecler)
        for i, b in enumerate(self.belirtecler):
            if b.tur != BelirtecTuru.SON:
                continue
            basta = i == 0 or self.belirtecler[i - 1].tur in satir_basi
            sonda = i + 1 >= n or self.belirtecler[i + 1].tur in satir_sonu
            if basta and sonda:
                raise self._son_hatasi(b)

    # -------------------------------------------------------------
    # Bağlamsal (Yumuşak) ve Sert Anahtar Kelime Yardımcıları
    # -------------------------------------------------------------
    def _ad_mi(self, b=None):
        """Belirtecin bir ad (tanımlayıcı veya yumuşak anahtar kelime) olup olmadığını kontrol eder."""
        if b is None:
            b = self._mevcut()
        kelime = turkce_kucuk(str(b.deger))
        if kelime in SERT_KELIMELER:
            return False
        if kelime in YUMUSAK_KELIMELER:
            return True
        return b.tur == BelirtecTuru.TANIMLAYICI

    def _sert_kelime_mi(self, b=None):
        """Belirtecin sert (her zaman ayrılmış) bir anahtar kelime olup olmadığını kontrol eder."""
        if b is None:
            b = self._mevcut()
        kelime = turkce_kucuk(str(b.deger))
        return kelime in SERT_KELIMELER

    def _sert_kelime_hatasi(self, b):
        """Sert bir anahtar kelime ad olarak kullanılmaya çalışıldığında sözdizim hatası fırlatır."""
        raise SozdizimHatasi(
            mesaj=f"`{b.deger}` Petek'in özel bir kelimesi, ad olarak kullanılamaz. Başka bir ad seç (ör. `{b.deger}_`).",
            satir=b.satir,
            sutun=b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod
        )

    def _basibos_dal_hatasi(self, b):
        """Bağlı olduğu bloktan kopmuş 'değilse', 'yoksa', 'yakala' ya da 'ise' ile başlayan satırın hatası."""
        sahip = "bir koşula"
        ipucu = f"`{b.deger}`, bağlı olduğu koşulun bloğundan hemen sonra ve o koşulla aynı hizada yazılır; arada başka deyim olmaz."
        if b.tur == BelirtecTuru.ISE:
            ipucu = f"Koşul ile `{b.deger}` aynı satırda yazılır: x > 3 {b.deger}"
        elif b.tur == BelirtecTuru.YAKALA:
            sahip = "bir `dene` bloğuna"
            ipucu = f"`{b.deger}`, `dene` bloğundan hemen sonra ve onunla aynı hizada yazılır; arada başka deyim olmaz."
        raise SozdizimHatasi(mesaj=f"`{b.deger}` burada {sahip} bağlı değil.", satir=b.satir, sutun=b.sutun,
                             dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu)

    def _ad_tuket(self, hata_mesaji=None, ipucu=None):
        """Bir ad (tanımlayıcı veya yumuşak kelime) tüketir. Sert kelime gelirse özel hata verir."""
        b = self._mevcut()
        if self._sert_kelime_mi(b):
            self._sert_kelime_hatasi(b)
        if self._ad_mi(b):
            return self._ilerle()
        if hata_mesaji is None:
            hata_mesaji = f"{self._belirtec_gosterimi(b, cumle_basi=True)} yerine bir ad bekleniyordu."
        raise SozdizimHatasi(
            mesaj=hata_mesaji,
            satir=b.satir,
            sutun=b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )

    def _tek_atama_hedefi_tara(self, baslangic_idx):
        """Verilen konumdan başlayarak tek bir atama hedefini (x, x.y, x[i]) tarar; geçersizse -1 döner."""
        n = len(self.belirtecler)
        if baslangic_idx >= n:
            return -1

        b0 = self.belirtecler[baslangic_idx]
        kelime0 = turkce_kucuk(str(b0.deger))
        if not (self._ad_mi(b0) or kelime0 in SERT_KELIMELER):
            return -1

        idx = baslangic_idx + 1
        while idx < n:
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
                break
            if b.tur == BelirtecTuru.NOKTA:
                idx += 1
                if idx >= n:
                    return -1
                b_sonraki = self.belirtecler[idx]
                kelime_sonraki = turkce_kucuk(str(b_sonraki.deger))
                if not (self._ad_mi(b_sonraki) or kelime_sonraki in SERT_KELIMELER):
                    return -1
                idx += 1
            elif b.tur == BelirtecTuru.SOL_KOSELI:
                derinlik = 0
                while idx < n:
                    curr = self.belirtecler[idx]
                    if curr.tur in (BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_SUSLU):
                        derinlik += 1
                    elif curr.tur in (BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_SUSLU):
                        derinlik -= 1
                        if derinlik == 0:
                            idx += 1
                            break
                    elif curr.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU):
                        return -1
                    idx += 1
                if derinlik != 0:
                    return -1
            else:
                break
        return idx

    def _atama_hedefi_mi(self, baslangic_idx=None):
        """Mevcut konumun bir atama deyimi (x =, x.y =, x[0] =, vb.) başlatıp başlatmadığını kontrol eder."""
        if baslangic_idx is None:
            baslangic_idx = self.indeks

        idx = self._tek_atama_hedefi_tara(baslangic_idx)
        if idx < 0 or idx >= len(self.belirtecler):
            return False

        b_islec = self.belirtecler[idx]
        atama_islecleri = (
            BelirtecTuru.ATAMA,
            BelirtecTuru.ARTI_ATAMA,
            BelirtecTuru.EKSI_ATAMA,
            BelirtecTuru.CARPI_ATAMA,
            BelirtecTuru.BOLU_ATAMA,
            BelirtecTuru.TAM_BOLU_ATAMA,
            BelirtecTuru.MOD_ATAMA,
            BelirtecTuru.US_ATAMA,
        )
        return b_islec.tur in atama_islecleri

    def _coklu_atama_hedefi_mi(self, baslangic_idx=None):
        """Mevcut konumun çoklu atama (a, b = ..., d[1], d[2] = ...) başlatıp başlatmadığını kontrol eder."""
        if baslangic_idx is None:
            baslangic_idx = self.indeks
        n = len(self.belirtecler)
        idx = self._tek_atama_hedefi_tara(baslangic_idx)
        if idx < 0 or idx >= n or self.belirtecler[idx].tur != BelirtecTuru.VIRGUL:
            return False
        hedef_sayisi = 1
        while idx < n and self.belirtecler[idx].tur == BelirtecTuru.VIRGUL:
            idx += 1
            idx = self._tek_atama_hedefi_tara(idx)
            if idx < 0:
                return False
            hedef_sayisi += 1
        if hedef_sayisi < 2 or idx >= n:
            return False
        atama_islecleri = (
            BelirtecTuru.ATAMA,
            BelirtecTuru.ARTI_ATAMA,
            BelirtecTuru.EKSI_ATAMA,
            BelirtecTuru.CARPI_ATAMA,
            BelirtecTuru.BOLU_ATAMA,
            BelirtecTuru.TAM_BOLU_ATAMA,
            BelirtecTuru.MOD_ATAMA,
            BelirtecTuru.US_ATAMA,
        )
        return self.belirtecler[idx].tur in atama_islecleri

    def _islev_basligi_mi(self, idx):
        """Verilen konumda 'işlev ad(...)' veya genel 'işlev ad[T, ...](...)' başlığı var mı?"""
        n = len(self.belirtecler)
        if idx >= n or self.belirtecler[idx].tur != BelirtecTuru.ISLEV:
            return False
        if idx + 2 >= n:
            return False
        ad_b = self.belirtecler[idx + 1]
        kelime = turkce_kucuk(str(ad_b.deger))
        if not (self._ad_mi(ad_b) or kelime in SERT_KELIMELER):
            return False
        sonraki_b = self.belirtecler[idx + 2]
        if sonraki_b.tur == BelirtecTuru.SOL_PARANTEZ:
            return True
        if sonraki_b.tur == BelirtecTuru.SOL_KOSELI:
            j = idx + 3
            derinlik = 1
            while j < n and derinlik > 0:
                t = self.belirtecler[j].tur
                if t == BelirtecTuru.SOL_KOSELI:
                    derinlik += 1
                elif t == BelirtecTuru.SAG_KOSELI:
                    derinlik -= 1
                elif t in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU):
                    return False
                j += 1
            return derinlik == 0 and j < n and self.belirtecler[j].tur == BelirtecTuru.SOL_PARANTEZ
        return False

    def _islev_tanimi_mi(self):
        """Mevcut konumun bir işlev tanımı (işlev ad(...), işlev ad[T](...), görev ad(...), vb.) başlatıp başlatmadığını kontrol eder."""
        return self._islev_basligi_mi(self.indeks)

    def _ulestirme_degeri_al(self, b=None):
        """Belirteç bir üleştirme ifadesi ('ikişer', 'ucer', '2\\'şer' vb.) ise tam sayı değerini, değilse None döndürür."""
        if b is None:
            b = self._mevcut()
        if b.tur != BelirtecTuru.TANIMLAYICI:
            return None
        kelime = turkce_kucuk(str(b.deger))
        if kelime in ULESTIRME_SOZLUGU:
            return ULESTIRME_SOZLUGU[kelime]
        m = _RAKAM_ULESTIRME_RE.match(kelime)
        if m:
            return int(m.group(1))
        return None

    def _adim_veya_ulestirme_tuket(self, ifade_okuyucu=None):
        """'adım <ifade>' veya üleştirme ('ikişer', '2\\'şer') belirtecini tüketip AST düğümü döndürür; yoksa None."""
        if ifade_okuyucu is None:
            ifade_okuyucu = self._ifade
        if self._eslesiyor_mu(BelirtecTuru.ADIM):
            self._ilerle()
            return ifade_okuyucu()
        b = self._mevcut()
        ulestirme = self._ulestirme_degeri_al(b)
        if ulestirme is not None:
            self._ilerle()
            return SayiDugumu(ulestirme, satir=b.satir, sutun=b.sutun)
        return None

    def _satirda_her_oncesi_adim_var_mi(self):
        """Aynı satırda, parantez dışında, 'her' kelimesinden önce 'adım' var mı ('arası 2 adım her i için')?"""
        idx = self.indeks
        derinlik = 0
        while idx < len(self.belirtecler):
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU, BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI):
                return False
            if b.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU):
                derinlik += 1
            elif b.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU):
                derinlik -= 1
            elif derinlik == 0:
                if b.tur == BelirtecTuru.ADIM:
                    return True
                if b.tur in (BelirtecTuru.HER, BelirtecTuru.ICIN) or turkce_kucuk(str(b.deger)) == "her":
                    return False
            idx += 1
        return False

    def _satirda_aralik_dongusu_var_mi(self):
        """Parantez dışında '..' sonrasında aynı satırda 'arası', 'her' veya 'için' olup olmadığını denetler."""
        if self._parantez_derinligi > 0:
            return False
        idx = self.indeks + 1
        derinlik = 0
        acici_turler = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici_turler = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)
        while idx < len(self.belirtecler):
            b = self.belirtecler[idx]
            if b.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU, BelirtecTuru.CIKINTI):
                break
            if b.tur in acici_turler:
                derinlik += 1
            elif b.tur in kapatici_turler:
                derinlik -= 1
                if derinlik < 0:
                    break
            elif derinlik == 0:
                if b.tur in (BelirtecTuru.ICINDEN, BelirtecTuru.ICINDE):
                    return False
                if b.tur in (BelirtecTuru.ARASI, BelirtecTuru.HER, BelirtecTuru.ICIN):
                    return True
                if b.tur == BelirtecTuru.TANIMLAYICI and turkce_kucuk(str(b.deger)) == "her":
                    return True
            idx += 1
        return False

    # -------------------------------------------------------------
    # Deyimler (Statements)
    # -------------------------------------------------------------
    def _deyim(self):
        self._yeni_satirlari_atla()

        if self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
            return None

        b = self._mevcut()

        if self._ornekler_basi_mi():  # en dış düzeydeki 'örnekler:' bloğunu ayristir() yakalar; burası iç bloklar
            raise SozdizimHatasi(
                mesaj="`örnekler` bloğu yalnızca en dış düzeydeki bir işlev tanımından sonra yazılabilir.",
                satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="'örnekler:' satırını girintisiz yaz ve işlev tanımının hemen altına koy."
            )

        # Atama kontrolü: satır başında çoklu atama (a, b = ...) veya tekli atama (x =, x.y =, x[0] =)
        if self._coklu_atama_hedefi_mi():
            return self._coklu_atama_deyimi()

        if self._atama_hedefi_mi():
            if self._sert_kelime_mi(b):
                self._sert_kelime_hatasi(b)
            return self._atama_veya_ifade()

        # Yumuşak kelimeyle adlandırılmış değişken üzerinde çağrı: döngü.ekle(4), seç.f(), döngü[0].ekle(4)
        if self._yumusak_ad_cagrisi_mi():
            return self._atama_veya_ifade()

        # Satır başında İngilizce anahtar kelime kontrolü (A4b)
        if b.tur == BelirtecTuru.TANIMLAYICI:
            kelime = turkce_kucuk(b.deger)
            if kelime in INGILIZCE_ANAHTAR_KELIMELER:
                satir_basi = (
                    self.indeks == 0
                    or self._onceki().satir != b.satir
                    or self._onceki().tur in (BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI, BelirtecTuru.YENI_SATIR)
                )
                if satir_basi and self._sonraki(1).tur != BelirtecTuru.ATAMA:
                    karsilik = INGILIZCE_ANAHTAR_KELIMELER[kelime]
                    raise SozdizimHatasi(
                        mesaj=f"Petek'te `{b.deger}` yerine {karsilik} yazılır.",
                        satir=b.satir,
                        sutun=b.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod
                    )

        # Bağlamsal 'açık' / 'acik' dışa aktarım niteleyicisi (PGÖ 0003 K12)
        if self._acik_tanim_mi():
            self._ilerle()  # 'açık' / 'acik'
            if self._eslesiyor_mu(BelirtecTuru.DEGISKEN, BelirtecTuru.SABIT):
                dugum = self._degisken_tanimi()
            elif self._eslesiyor_mu(BelirtecTuru.ISLEV):
                dugum = self._islev_tanimi()
            elif self._sikisik_kalip_mi():
                self._ilerle()  # 'sıkışık' / 'sikisik'
                dugum = self._kalip_tanimi(sikisik=True)
            else:
                dugum = self._kalip_tanimi()
            dugum.acik = True
            return dugum

        # Değişken veya Sabit Tanımı
        if self._eslesiyor_mu(BelirtecTuru.DEGISKEN, BelirtecTuru.SABIT):
            return self._degisken_tanimi()

        # Eğer
        if self._eslesiyor_mu(BelirtecTuru.EGER):
            return self._eger_deyimi()

        # İken (while döngüsü)
        if self._eslesiyor_mu(BelirtecTuru.IKEN):
            return self._iken_deyimi()

        # Sürekli Tekrarla (sürekli tekrarla:)
        if self._eslesiyor_mu(BelirtecTuru.SUREKLI) and self._sonraki(1).tur == BelirtecTuru.TEKRARLA:
            return self._surekli_tekrarla_deyimi()

        # Döngü / İçin (aralık döngüsü)
        if self._eslesiyor_mu(BelirtecTuru.ICIN, BelirtecTuru.DONGU):
            if not self._atama_hedefi_mi():
                return self._icin_deyimi()

        # Her (eski döngü sözdizimi: her x içinde liste yap)
        if self._eslesiyor_mu(BelirtecTuru.HER) or (self._eslesiyor_mu(BelirtecTuru.TANIMLAYICI) and turkce_kucuk(str(self._mevcut().deger)) == "her"):
            if not self._atama_hedefi_mi():
                return self._her_deyimi()

        # İşlev / Fonksiyon Tanımı
        if self._eslesiyor_mu(BelirtecTuru.ISLEV):
            if self._islev_tanimi_mi():
                return self._islev_tanimi()
            if self._sert_kelime_mi(b):
                self._sert_kelime_hatasi(b)
            return self._atama_veya_ifade()

        # Hata döndür (bağlamsal: 'hata döndür <ifade>')
        if self._hata_dondur_mu():
            return self._hata_dondur_deyimi()

        # Döndür
        if self._eslesiyor_mu(BelirtecTuru.DONDUR):
            if not self._atama_hedefi_mi():
                return self._dondur_deyimi()

        # Kır (break)
        if self._eslesiyor_mu(BelirtecTuru.KIR):
            b = self._ilerle()
            if self._dongu_derinligi <= 0:
                raise SozdizimHatasi(
                    mesaj="`kır` yalnızca bir döngünün içinde kullanılabilir.",
                    satir=b.satir,
                    sutun=b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod
                )
            return KirDugumu(satir=b.satir, sutun=b.sutun)

        # Devam (continue)
        if self._eslesiyor_mu(BelirtecTuru.DEVAM):
            b = self._ilerle()
            if self._dongu_derinligi <= 0:
                raise SozdizimHatasi(
                    mesaj="`devam` yalnızca bir döngünün içinde kullanılabilir.",
                    satir=b.satir,
                    sutun=b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod
                )
            return DevamDugumu(satir=b.satir, sutun=b.sutun)

        # Seçim (seç <ifade>:)
        if self._eslesiyor_mu(BelirtecTuru.SEC):
            if not self._atama_hedefi_mi():
                self._ilerle()
                hedef = self._ifade()
                return self._secim_deyimi(hedef)

        # Hata Yakalama (dene ... yakala / aksilik olursa)
        if self._eslesiyor_mu(BelirtecTuru.DENE):
            return self._dene_deyimi()

        # Kullan (modül/kovan yükleme: kullan "dosya.bal" veya kullan modul)
        if self._eslesiyor_mu(BelirtecTuru.KULLAN):
            return self._kullan_deyimi()

        # Sıkışık Kalıp Tanımı (bağlamsal: sıkışık kalıp Ad:)
        if self._sikisik_kalip_mi():
            self._ilerle()  # 'sıkışık' / 'sikisik'
            return self._kalip_tanimi(sikisik=True)

        # Kalıp / Hücre Tanımı (Class/Model)
        if self._eslesiyor_mu(BelirtecTuru.KALIP, BelirtecTuru.HUCRE):
            if not self._atama_hedefi_mi():
                return self._kalip_tanimi()

        # Arı Görevi (Eşzamanlılık: arı başlat f() veya arı f())
        if self._eslesiyor_mu(BelirtecTuru.ARI) and self._sonraki_ari_cagrisi_mi():
            return self._ari_deyimi()

        if self._eslesiyor_mu(BelirtecTuru.DEGILSE, BelirtecTuru.ISE, BelirtecTuru.YAKALA):
            self._basibos_dal_hatasi(b)

        # Atama veya İfade Deyimi
        return self._atama_veya_ifade()

    def _tur_ifadesi(self):
        """Tür ifadesini ayrıştırır:
        TÜR := TEMEL | "belki" TÜR | "kesit" TÜR | SAYI TÜR | TÜR "dizisi" | AD "[" TÜR {"," TÜR} "]"
        """
        b = self._mevcut()
        b_val = turkce_kucuk(str(b.deger))
        b_ascii = ascii_katla(b_val)

        if b_ascii == "belki":
            self._ilerle()
            hedef = self._tur_ifadesi()
            return BelkiTurDugumu(hedef, satir=b.satir, sutun=b.sutun)

        if b_ascii == "kesit":
            self._ilerle()
            hedef = self._tur_ifadesi()
            return KesitTurDugumu(hedef, satir=b.satir, sutun=b.sutun)

        if b.tur == BelirtecTuru.SAYI:
            if "." in str(b.deger):
                raise SozdizimHatasi(
                    mesaj=f"Sabit dizi boyutu tamsayı olmalıdır, '{b.deger}' geçersiz.",
                    satir=b.satir,
                    sutun=b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                )
            self._ilerle()
            boyut = int(b.deger)
            eleman_turu = self._tur_ifadesi()
            return SabitDiziTurDugumu(boyut, eleman_turu, satir=b.satir, sutun=b.sutun)

        if not (self._ad_mi(b) or b.tur in (BelirtecTuru.TANIMLAYICI,)):
            raise SozdizimHatasi(
                mesaj=f"Geçerli bir tür adı bekleniyordu, ancak {self._belirtec_gosterimi(b)} bulundu.",
                satir=b.satir,
                sutun=b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Örnek türler: tam32, metin, tam32 dizisi, sözlük[metin, tam32]"
            )

        b_ad = self._ilerle()
        ad = b_ad.deger
        while self._eslesiyor_mu(BelirtecTuru.NOKTA):
            self._ilerle()
            b_parca = self._ad_tuket(
                "Tür adında '.' sonrasında bir kalıp/tür adı bekleniyordu.",
                "Örnek: m.Vektor"
            )
            ad = f"{ad}.{b_parca.deger}"

        if self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
            self._ilerle()
            parametreler = []
            if not self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                while True:
                    p_tur = self._tur_ifadesi()
                    parametreler.append(p_tur)
                    if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                        self._ilerle()
                        if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                            break
                    else:
                        break
            self._tuket(BelirtecTuru.SAG_KOSELI, "Tür parametre listesini kapatmak için ']' bekleniyordu.")
            kok_tur = JenerikTurDugumu(ad, parametreler, satir=b_ad.satir, sutun=b_ad.sutun)
        else:
            kok_tur = TemelTurDugumu(ad, satir=b_ad.satir, sutun=b_ad.sutun)

        # Tamlama biçimi: TÜR "dizisi"
        while True:
            if (self._ad_mi() or self._mevcut().tur == BelirtecTuru.TANIMLAYICI) and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "dizisi":
                b_dizi = self._ilerle()
                kok_tur = DiziTurDugumu(kok_tur, satir=b_dizi.satir, sutun=b_dizi.sutun)
            else:
                break

        return kok_tur

    def _satirda_dondurur_var_mi(self):
        """Mevcut satırda (blok başlamadan önce) 'döndürür' / 'dondurur' bağlamsal anahtarı var mı?"""
        idx = self.indeks
        derinlik = 0
        acici_turler = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici_turler = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)
        kesici_turler = (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU, BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI)
        while idx < len(self.belirtecler):
            b = self.belirtecler[idx]
            if b.tur in kesici_turler and derinlik == 0:
                break
            if b.tur in acici_turler:
                derinlik += 1
            elif b.tur in kapatici_turler:
                derinlik -= 1
            elif derinlik == 0:
                if ascii_katla(turkce_kucuk(str(b.deger))) == "dondurur":
                    return True
            idx += 1
        return False

    def _coklu_atama_degerleri_oku(self, hedef_sayisi, esit_b):
        """Çoklu atamada '=' sonrasındaki virgüllü değer listesini veya tekli sıra ifadesini okur."""
        ilk = self._deger_ifadesi()
        if not self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            return [ilk]
        degerler = [ilk]
        while self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            self._ilerle()
            degerler.append(self._ifade())
        if len(degerler) != hedef_sayisi:
            raise SozdizimHatasi(
                mesaj=f"Çoklu atamada sol tarafta {hedef_sayisi} hedef, sağ tarafta {len(degerler)} değer var.",
                satir=esit_b.satir,
                sutun=esit_b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Her hedef için bir değer yaz veya sağ tarafa tek bir liste/metin ver.",
            )
        return degerler

    def _eklenen_alan_not_et(self, hedef):
        """Kalıbın içinde 'bu.ad = …' ataması nesneye alan ekler."""
        if isinstance(hedef, NitelikErisimDugumu) and isinstance(hedef.hedef, DegiskenDugumu) and hedef.hedef.ad in ("bu", "kendisi") \
                and hedef.nitelik not in self._eklenen_alanlar:
            self._eklenen_alanlar.append(hedef.nitelik)

    def _coklu_atama_deyimi(self):
        """a, b = b, a | d[1], d[2] = d[2], d[1] | ilk, ikinci = liste deyimini ayrıştırır."""
        hedefler = []
        while True:
            b_hedef = self._mevcut()
            if self._sert_kelime_mi(b_hedef):
                self._sert_kelime_hatasi(b_hedef)
            hedef = self._cagri_ve_indeks()
            if not isinstance(hedef, (DegiskenDugumu, IndeksErisimDugumu, NitelikErisimDugumu)):
                raise SozdizimHatasi(
                    mesaj="Geçersiz atama hedefi.",
                    satir=b_hedef.satir,
                    sutun=b_hedef.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Yalnızca bir değişkene, nesne özelliğine veya dizi/sözlük elemanına atama yapabilirsin.",
                )
            hedefler.append(hedef)
            if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                self._ilerle()
                continue
            break

        islec_b = self._ilerle()
        if islec_b.tur != BelirtecTuru.ATAMA:
            raise SozdizimHatasi(
                mesaj="Çoklu atamada yalnızca '=' kullanılabilir.",
                satir=islec_b.satir,
                sutun=islec_b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Bileşik atamaları ayrı satırlarda yaz: a += 1; b += 2",
            )
        degerler = self._coklu_atama_degerleri_oku(len(hedefler), islec_b)
        for hedef in hedefler:
            self._eklenen_alan_not_et(hedef)
        return CokluAtamaDugumu(hedefler, degerler, degisken_tanimi=False, sabit=False, satir=islec_b.satir, sutun=islec_b.sutun)

    def _degisken_tanimi(self):
        b_tur = self._ilerle()
        sabit = (b_tur.tur == BelirtecTuru.SABIT)

        ad_b = self._ad_tuket(
            f"'{b_tur.deger}' ifadesinden sonra bir değişken adı bekleniyordu.",
            "Örnek: değişken sayı = 10"
        )

        # Çoklu değişken / sabit tanımı: değişken a, b = 1, 2 | sabit a, b = liste
        if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            hedefler = [DegiskenDugumu(ad_b.deger, satir=ad_b.satir, sutun=ad_b.sutun)]
            while self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                self._ilerle()
                sonraki_ad = self._ad_tuket(
                    "Virgülden sonra bir değişken adı bekleniyordu.",
                    "Örnek: değişken a, b = 1, 2",
                )
                hedefler.append(DegiskenDugumu(sonraki_ad.deger, satir=sonraki_ad.satir, sutun=sonraki_ad.sutun))
            if not self._eslesiyor_mu(BelirtecTuru.ATAMA):
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Çoklu değişken tanımında '=' ile başlangıç değeri verilmelidir.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Örnek: değişken a, b = 1, 2 veya değişken ilk, ikinci = liste",
                )
            esit_b = self._ilerle()
            degerler = self._coklu_atama_degerleri_oku(len(hedefler), esit_b)
            return CokluAtamaDugumu(hedefler, degerler, degisken_tanimi=True, sabit=sabit, satir=b_tur.satir, sutun=b_tur.sutun)

        tur = None
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
            tur = self._tur_ifadesi()

        deger = None
        if self._eslesiyor_mu(BelirtecTuru.ATAMA):
            self._ilerle()
            deger = self._deger_ifadesi()
        elif sabit:
            raise SozdizimHatasi(
                mesaj=f"'{ad_b.deger}' sabiti için başlangıç değeri atanmalıdır.",
                satir=ad_b.satir,
                sutun=ad_b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Sabitler boş bırakılamaz. Örnek: sabit PI: gerçek64 = 3.14"
            )

        return DegiskenTanimDugumu(ad_b.deger, deger, sabit=sabit, tur=tur, satir=b_tur.satir, sutun=b_tur.sutun)

    def _eger_govde_oku(self, bitiriciler, tek_satir_izni=True):
        """'eğer'/'koşul ise' dalının gövdesini okur (çok satırlı blok veya tek satırlık koruyucu deyim).
        (govde_listesi, blok_acildi_mi) çifti döndürür."""
        if (
            not tek_satir_izni
            or self._eslesiyor_mu(BelirtecTuru.YENI_SATIR, BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU)
        ):
            self._baslik_sonunu_dogrula("Koşuldan sonra `ise` yazılır: eğer x > 3 ise yaz(x)")
            self._yeni_satirlari_atla()
            return self._blok(bitiriciler=bitiriciler), True

        eski_yoksa = self._yoksa_engeli
        if BelirtecTuru.DEGILSE in bitiriciler:
            self._yoksa_engeli = True
        try:
            tek_deyim = self._deyim()
        finally:
            self._yoksa_engeli = eski_yoksa
        return ([tek_deyim] if tek_deyim is not None else []), False

    def _kosulu_dogrula(self, kosul):
        """Koşul bir karşılaştırma olmalı: 'x = 3' atamadır, 'x => 3' ise her zaman doğru sayılan bir kısa işlevdir."""
        if self._eslesiyor_mu(BelirtecTuru.ATAMA):
            b_atama = self._ilerle()
            raise SozdizimHatasi(
                mesaj="Koşulda '=' kullanılamaz.",
                satir=b_atama.satir,
                sutun=b_atama.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="'Küçük ya da eşit' `<=` ile yazılır." if self._eslesiyor_mu(BelirtecTuru.KUCUK) else KOSULDA_ESIT_IPUCU
            )
        if isinstance(kosul, KisaIslevDugumu) and not self._sistem_kipinde_mi():
            raise SozdizimHatasi(
                mesaj="Koşulda '=>' kullanılamaz.",
                satir=kosul.satir,
                sutun=kosul.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu=BUYUK_ESIT_IPUCU
            )

    def _eger_devam_ayristir(self, kosul, bas_satir, bas_sutun):
        """Koşul ifadesi okunduktan sonra 'ise'/':' gövde ve 'değilse'/'yoksa' dallarını ayrıştırır."""
        self._kosulu_dogrula(kosul)

        # 'ise' ve/veya ':' opsiyonel kabul edilir; tek satırlık gövde için en az biri gerekir
        ayirici_var = False
        if self._eslesiyor_mu(BelirtecTuru.ISE):
            self._ilerle()
            ayirici_var = True
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
            ayirici_var = True

        govde, blok_acildi = self._eger_govde_oku(
            bitiriciler=[BelirtecTuru.DEGILSE],
            tek_satir_izni=ayirici_var
        )

        degilse_egerler = []
        degilse_govde = []

        while True:
            if not self._eslesiyor_mu(BelirtecTuru.DEGILSE):
                bak_idx = self.indeks
                while bak_idx < len(self.belirtecler) and self.belirtecler[bak_idx].tur == BelirtecTuru.YENI_SATIR:
                    bak_idx += 1
                if bak_idx < len(self.belirtecler) and self.belirtecler[bak_idx].tur == BelirtecTuru.DEGILSE:
                    self._yeni_satirlari_atla()
                else:
                    break

            self._ilerle()  # 'değilse' veya 'yoksa'

            # 1) değilse eğer <kosul> [ise] [:]
            if self._eslesiyor_mu(BelirtecTuru.EGER):
                self._ilerle()  # 'eğer'
                d_kosul = self._ifade_kosulsuz()
                self._kosulu_dogrula(d_kosul)
                d_ayirici_var = False
                if self._eslesiyor_mu(BelirtecTuru.ISE):
                    self._ilerle()
                    d_ayirici_var = True
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                    d_ayirici_var = True
                d_govde, dal_blok = self._eger_govde_oku(
                    bitiriciler=[BelirtecTuru.DEGILSE],
                    tek_satir_izni=d_ayirici_var
                )
                blok_acildi = blok_acildi or dal_blok
                degilse_egerler.append((d_kosul, d_govde))
            # 2) doğrudan değilse: / yoksa: bloğu
            elif self._eslesiyor_mu(
                BelirtecTuru.IKI_NOKTA,
                BelirtecTuru.YENI_SATIR,
                BelirtecTuru.GIRINTI,
                BelirtecTuru.CIKINTI,
                BelirtecTuru.DOSYA_SONU,
            ):
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                degilse_govde, dal_blok = self._eger_govde_oku(bitiriciler=[])
                blok_acildi = blok_acildi or dal_blok
                break
            # 3) aynı satırda 'koşul ise ...' dalı ('yoksa puan >= 70 ise:' veya 'değilse puan >= 70 ise yazdır(...)')
            elif self._satirda_ise_var_mi(deyim_baglami=True):
                d_kosul = self._ifade_kosulsuz()
                self._kosulu_dogrula(d_kosul)
                if self._eslesiyor_mu(BelirtecTuru.ISE):
                    self._ilerle()
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                d_govde, dal_blok = self._eger_govde_oku(bitiriciler=[BelirtecTuru.DEGILSE])
                blok_acildi = blok_acildi or dal_blok
                degilse_egerler.append((d_kosul, d_govde))
            else:
                # tek satırlık değilse/yoksa deyimi: 'değilse yazdır("Kaldı")' veya 'yoksa döndür 0'
                degilse_govde, dal_blok = self._eger_govde_oku(bitiriciler=[])
                blok_acildi = blok_acildi or dal_blok
                break

        if blok_acildi:
            self._yeni_satirlari_atla()

        return EgerDugumu(kosul, govde, degilse_egerler, degilse_govde, satir=bas_satir, sutun=bas_sutun)

    def _eger_deyimi(self):
        b_eger = self._ilerle()
        kosul = self._ifade_kosulsuz()
        return self._eger_devam_ayristir(kosul, b_eger.satir, b_eger.sutun)

    def _iken_deyimi(self):
        b_iken = self._ilerle()
        kosul = self._ifade()
        self._kosulu_dogrula(kosul)

        # 'yap' ve/veya ':' opsiyonel
        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return IkenDugumu(kosul, govde, satir=b_iken.satir, sutun=b_iken.sutun)

    def _surekli_tekrarla_deyimi(self):
        b_surekli = self._ilerle()
        self._tuket(
            BelirtecTuru.TEKRARLA,
            "'sürekli' kelimesinden sonra 'tekrarla' bekleniyordu.",
            "Örnek: sürekli tekrarla:"
        )
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return SurekliTekrarlaDugumu(govde, satir=b_surekli.satir, sutun=b_surekli.sutun)

    def _icin_deyimi(self):
        b_icin = self._ilerle()

        degisken_b = self._ad_tuket(
            "'için' döngüsünde döngü değişkeni adı bekleniyordu.",
            "Örnek: için i = 1 .. 10 yap"
        )

        self._tuket(
            BelirtecTuru.ATAMA,
            f"'{degisken_b.deger}' değişkeninden sonra '=' bekleniyordu.",
            "Örnek: için i = 1 .. 10"
        )

        eski_engel = self._aralik_ifadesi_engeli
        self._aralik_ifadesi_engeli = True
        try:
            baslangic = self._ifade()
        finally:
            self._aralik_ifadesi_engeli = eski_engel

        self._tuket(
            BelirtecTuru.NOKTA_NOKTA,
            "Aralık belirtmek için '..' bekleniyordu.",
            "Örnek: 1 .. 10"
        )

        eski_engel = self._aralik_ifadesi_engeli
        self._aralik_ifadesi_engeli = True
        try:
            bitis = self._ifade()
        finally:
            self._aralik_ifadesi_engeli = eski_engel

        adim = self._adim_veya_ulestirme_tuket()

        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return IcinDugumu(degisken_b.deger, baslangic, bitis, adim, govde, satir=b_icin.satir, sutun=b_icin.sutun)

    def _dongu_degiskeni(self, mesaj, ipucu):
        """Liste döngüsünün değişkeni: ad ya da öğeyi çözen '(x, y)'. (ad, iletide gösterimi, çözme deyimi | None) döner.
        'her (x, y) içinde l', 'her öğe içinde l' döngüsünün gövdesine 'x, y = öğe' ile başlamaktır: öğe gizli bir adla
        bağlanır, çözme deyimi gövdenin başına eklenir; kurallar ve hatalar çoklu atamanınkilerdir."""
        if not self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
            b_ad = self._ad_tuket(mesaj, ipucu)
            return b_ad.deger, b_ad.deger, None
        b = self._ilerle()
        ornek = "Örnek: her (x, y) içinde noktalar"
        hedefler = []
        while True:
            b_ad = self._ad_tuket("Döngüde çözülen öğenin parçası için bir değişken adı bekleniyordu.", ornek)
            hedefler.append(DegiskenDugumu(b_ad.deger, satir=b_ad.satir, sutun=b_ad.sutun))
            if not self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                break
            self._ilerle()
        self._tuket(BelirtecTuru.SAG_PARANTEZ, "Döngüde çözülen adların listesini kapatmak için ')' bekleniyordu.", ornek)
        if len(hedefler) == 1:
            raise SozdizimHatasi(
                mesaj="Döngüde parantez içinde en az iki ad olmalıdır.",
                satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=f"Öğeyi çözmeyeceksen parantezsiz yaz: her {hedefler[0].ad} içinde … ({ornek[0].lower()}{ornek[1:]})"
            )
        gizli = gizli_oge_adi(b.satir, b.sutun)
        cozme = CokluAtamaDugumu(hedefler, [DegiskenDugumu(gizli, satir=b.satir, sutun=b.sutun)], satir=b.satir, sutun=b.sutun)
        return gizli, "(" + ", ".join(h.ad for h in hedefler) + ")", cozme

    def _ucuncu_ad_denetle(self, adlar=None):
        """Virgülle yazılan iki ad öğenin sırasıyla kendisidir; üçüncüsü ('her x, y, z içinde l') öğenin parçalarını ayırmak
        içindir ve hata verir. adlar: döngüde yazılan iki adın gösterimi (küme kurucuda None)."""
        b, i = self._mevcut(), self.indeks
        if b.tur != BelirtecTuru.VIRGUL:
            return
        if adlar is None:
            yapi, ipucu = "Küme kurucuda", "Öğenin parçaları için öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]"
        else:
            while self._tur_at(i) == BelirtecTuru.VIRGUL and self._ad_mi(self.belirtecler[i + 1]):
                adlar.append(self.belirtecler[i + 1].deger)
                i += 2
            yazim = "(x, y) içinde noktalar" if any(a.startswith("(") for a in adlar) else f"({', '.join(adlar)})"
            yapi, ipucu = "Döngüde", f"Öğenin parçalarına ad vermek için parantez kullan: her {yazim}"
        raise SozdizimHatasi(
            mesaj=f"{yapi} virgülle en çok iki ad yazılır: sıra ve öğe (sözlükte anahtar ve değer).",
            satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu
        )

    def _her_deyimi(self):
        # 'her eleman içinde liste yap ... son'
        b_her = self._ilerle()  # 'her' tanımlayıcısı

        ad, gosterim, cozme = self._dongu_degiskeni(
            "'her' kelimesinden sonra bir döngü değişkeni adı bekleniyordu.",
            "Örnek: her eleman içinde meyveler yap"
        )

        ad2 = cozme2 = None
        if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            self._ilerle()
            ilk = gosterim
            ad2, gosterim, cozme2 = self._dongu_degiskeni(
                "Virgülden sonra ikinci döngü değişkeni adı bekleniyordu.",
                "Örnek: her anahtar, değer içinde kovan yap"
            )
            self._ucuncu_ad_denetle([ilk, gosterim])

        if self._eslesiyor_mu(BelirtecTuru.ICINDE, BelirtecTuru.ICINDEN):
            self._ilerle()
        else:
            self._tuket(
                BelirtecTuru.ICINDE,
                f"'{gosterim}' sonrasında 'içinde' kelimesi bekleniyordu.",
                "Örnek: her eleman içinde dizi"
            )

        dizi_ifadesi = self._ifade()

        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return HerDugumu(
            ad,
            dizi_ifadesi,
            [c for c in (cozme, cozme2) if c is not None] + govde,
            degisken_adi2=ad2,
            satir=b_her.satir,
            sutun=b_her.sutun
        )

    def _egitimde_genel_tanim_hatasi(self, b_anahtar, ad_b, tanim):
        """Eğitim kipinde 'kalıp Kutu[T]:' / 'işlev kimlik[T](x):' hatası: tür parametreleri yalnız sistem kipindedir.
        (Eğitim kipinde 'ad[i](...)' her zaman indeks + çağrıdır; genel tanım kabul edilseydi çağrısı yazılamazdı.)"""
        b_ac = self._mevcut()
        if tanim == "kalıp":
            ornek = f"{b_anahtar.deger} {ad_b.deger}:"
            ek = "alanlar her türden değeri tutabilir."
        else:
            ornek = f"{b_anahtar.deger} {ad_b.deger}(...)"
            ek = "parametreler her türden değeri alabilir."
        return SozdizimHatasi(
            mesaj=f"Tür parametreli (genel) {tanim} yalnız sistem kipinde yazılır.",
            satir=b_ac.satir,
            sutun=b_ac.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=f"Köşeli ayraçları kaldır: '{ornek}'. Eğitim kipinde tür yazılmaz; {ek}"
        )

    def _ikinci_kurucu_denetle(self, metotlar, metot):
        """Eğitim kipinde bir kalıbın tek kurucusu olur: 'kur', 'başlat', 'baslat' adlarından yalnız biri tanımlanır.
        (Sistem kipinde kurucu yalnız 'kur'dur; orada 'başlat' sıradan bir metottur.)"""
        if metot.ad not in KURUCU_ADLARI or self._sistem_kipinde_mi():
            return
        for onceki in metotlar:
            if onceki.ad in KURUCU_ADLARI and onceki.ad != metot.ad:
                raise SozdizimHatasi(
                    mesaj=f"Bir kalıbın tek kurucusu olur: '{onceki.ad}' ve '{metot.ad}' birlikte tanımlanamaz.",
                    satir=metot.satir,
                    sutun=metot.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Kurucuyu tek metotta topla: '{metot.ad}' metodunun işini '{onceki.ad}' içine taşı "
                          f"ya da ona başka bir ad ver."
                )

    def _tur_parametreleri_oku(self):
        """'[T]' veya '[A, B]' genel tür parametre listesini ayrıştırır."""
        b_ac = self._tuket(BelirtecTuru.SOL_KOSELI, "Tür parametre listesi için '[' bekleniyordu.")
        parametreler = []
        if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
            raise SozdizimHatasi(
                mesaj="Tür parametre listesi boş olamaz.",
                satir=b_ac.satir,
                sutun=b_ac.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="En az bir tür parametresi yaz (örn. kalıp Kutu[T]: veya işlev kimlik[T](x: T) T döndürür:)."
            )
        while True:
            tp = self._ad_tuket(
                "Tür parametresi adı bekleniyordu.",
                "Örnek: [T] veya [A, B]"
            )
            parametreler.append(tp.deger)
            if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                self._ilerle()
                if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                    break
            else:
                break
        self._tuket(BelirtecTuru.SAG_KOSELI, "Tür parametre listesini kapatmak için ']' bekleniyordu.")
        return parametreler

    def _islev_tanimi(self):
        b_islev = self._ilerle()

        ad_b = self._ad_tuket(
            f"'{b_islev.deger}' kelimesinden sonra işlev adı bekleniyordu.",
            f"Örnek: {b_islev.deger} topla(a, b)"
        )

        tur_parametreleri = []
        if self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
            if not self._sistem_kipinde_mi():
                raise self._egitimde_genel_tanim_hatasi(b_islev, ad_b, "işlev")
            tur_parametreleri = self._tur_parametreleri_oku()

        parantez_b = self._tuket(
            BelirtecTuru.SOL_PARANTEZ,
            f"İşlev adından ('{ad_b.deger}') sonra '(' bekleniyordu."
        )

        parametreler = []
        varsayilanlar = {}
        parametre_turleri = {}
        parametre_degisir = {}
        varsayilan_basladi = False
        if not self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
            while True:
                self._degisken_arguman_reddet()
                p = self._parametre_adi(parametreler)
                p_adi = p.deger
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                    if (
                        (self._ad_mi() or self._mevcut().tur == BelirtecTuru.TANIMLAYICI)
                        and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "degisir"
                        and self._sonraki(1).tur not in (
                            BelirtecTuru.VIRGUL,
                            BelirtecTuru.SAG_PARANTEZ,
                            BelirtecTuru.ATAMA,
                            BelirtecTuru.YENI_SATIR,
                            BelirtecTuru.DOSYA_SONU,
                        )
                    ):
                        self._ilerle()
                        parametre_degisir[p_adi] = True
                    parametre_turleri[p_adi] = self._tur_ifadesi()

                if self._eslesiyor_mu(BelirtecTuru.ATAMA):
                    self._ilerle()
                    varsayilanlar[p_adi] = self._ifade()
                    varsayilan_basladi = True
                else:
                    if varsayilan_basladi:
                        raise SozdizimHatasi(
                            mesaj=f"Varsayılan değeri olan parametrelerden sonra varsayılan değeri olmayan parametre ('{p_adi}') gelemez.",
                            satir=p.satir,
                            sutun=p.sutun,
                            dosya_adi=self.dosya_adi,
                            kaynak_kod=self.kaynak_kod,
                            ipucu="Varsayılan değeri olan parametreleri parametre listesinin sonuna yazmalısın."
                        )
                parametreler.append(p_adi)

                if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                    self._ilerle()
                    if self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                        break
                else:
                    break

        self._kapanis_tuket(BelirtecTuru.SAG_PARANTEZ, "Parametre listesini kapatmak için ')' bekleniyordu.", parantez_b,
                            "Parametrelerin arasına ',' konur.")

        # '->' KULLANILMAZ: Öneri 5.6 gereği '->' yalnızca veri akışı içindir.
        if self._eslesiyor_mu(BelirtecTuru.OK):
            b_ok = self._ilerle()
            raise SozdizimHatasi(
                mesaj="Petek'te dönüş türü '->' ile belirtilmez.",
                satir=b_ok.satir,
                sutun=b_ok.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Dönüş türü için '... tam32 döndürür:' biçimini kullanmalısın (ör. işlev topla(a: tam32) tam32 döndürür:)."
            )

        donus_turu = None
        if self._satirda_dondurur_var_mi():
            donus_turu = self._tur_ifadesi()
            b_dondurur = self._mevcut()
            if ascii_katla(turkce_kucuk(str(b_dondurur.deger))) == "dondurur":
                self._ilerle()
            else:
                raise SozdizimHatasi(
                    mesaj="Dönüş türünden sonra 'döndürür' kelimesi bekleniyordu.",
                    satir=b_dondurur.satir,
                    sutun=b_dondurur.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Örnek: işlev topla(a: tam32, b: tam32) tam32 döndürür:"
                )

        if self._eslesiyor_mu(BelirtecTuru.ATAMA):
            b_atama = self._ilerle()
            eski_derinlik = self._dongu_derinligi
            self._dongu_derinligi = 0
            try:
                deger = self._deger_ifadesi()
            finally:
                self._dongu_derinligi = eski_derinlik
            govde = [DondurDugumu(deger, satir=b_atama.satir, sutun=b_atama.sutun)]
            return IslevTanimDugumu(
                ad_b.deger, parametreler, govde,
                varsayilanlar=varsayilanlar,
                donus_turu=donus_turu,
                parametre_turleri=parametre_turleri,
                satir=b_islev.satir, sutun=b_islev.sutun,
                parametre_degisir=parametre_degisir,
                tur_parametreleri=tur_parametreleri,
            )

        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        eski_derinlik = self._dongu_derinligi
        self._dongu_derinligi = 0
        self._islev_derinligi += 1
        try:
            if self._eslesiyor_mu(BelirtecTuru.GIRINTI) and self._parcali_islev_govdesi_mi():
                kosul_ifadesi = self._cok_satirli_kosul_ifadesi()
                govde = [DondurDugumu(kosul_ifadesi, satir=kosul_ifadesi.satir, sutun=kosul_ifadesi.sutun)]
            else:
                govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi = eski_derinlik
            self._islev_derinligi -= 1

        self._yeni_satirlari_atla()

        return IslevTanimDugumu(
            ad_b.deger, parametreler, govde,
            varsayilanlar=varsayilanlar,
            donus_turu=donus_turu,
            parametre_turleri=parametre_turleri,
            satir=b_islev.satir, sutun=b_islev.sutun,
            parametre_degisir=parametre_degisir,
            tur_parametreleri=tur_parametreleri,
        )

    def _hata_dondur_mu(self):
        """Mevcut konumda aynı satırda bağlamsal 'hata döndür' / 'hata dondur' başlıyor mu?"""
        b = self._mevcut()
        sonraki = self._sonraki(1)
        return (
            b.tur == BelirtecTuru.TANIMLAYICI
            and ascii_katla(turkce_kucuk(str(b.deger))) == "hata"
            and sonraki.tur == BelirtecTuru.DONDUR
            and ascii_katla(turkce_kucuk(str(sonraki.deger))) == "dondur"
            and sonraki.satir == b.satir
        )

    def _islev_disi_dondur_hatasi(self, b, metin):
        if self._islev_derinligi <= 0:
            raise SozdizimHatasi(
                mesaj=f"`{metin}` yalnızca bir işlevin içinde kullanılabilir.",
                satir=b.satir,
                sutun=b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Değer döndürmek için önce bir işlev tanımla; örnek: işlev kare(x) = x * x"
            )

    def _hata_dondur_deyimi(self):
        b_hata = self._ilerle()  # 'hata'
        self._islev_disi_dondur_hatasi(b_hata, "hata döndür")
        self._ilerle()           # 'döndür' / 'dondur'
        if self._eslesiyor_mu(BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU) or (
            self._yoksa_engeli and self._eslesiyor_mu(BelirtecTuru.DEGILSE)
        ):
            raise SozdizimHatasi(
                mesaj="'hata döndür' deyiminden sonra bir hata değeri bekleniyordu.",
                satir=b_hata.satir,
                sutun=b_hata.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu='Örnek: hata döndür "Sıfıra bölünemez"'
            )
        deger = self._ifade()
        return HataDondurDugumu(deger, satir=b_hata.satir, sutun=b_hata.sutun)

    def _dondur_deyimi(self):
        b_dondur = self._ilerle()
        self._islev_disi_dondur_hatasi(b_dondur, str(b_dondur.deger))
        deger = None
        # Çok satırlı girintili şart ifadesi: döndür\n    n <= 1 ise 1\n    yoksa ...
        if self._cok_satirli_kosul_basliyor_mu():
            deger = self._cok_satirli_kosul_ifadesi()
        # Satır sonu değilse veya DOSYA_SONU değilse bir ifade dönüyor demektir
        elif not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU) and not (
            self._yoksa_engeli and self._eslesiyor_mu(BelirtecTuru.DEGILSE)
        ):
            deger = self._deger_ifadesi()
        return DondurDugumu(deger, satir=b_dondur.satir, sutun=b_dondur.sutun)

    def _blok(self, bitiriciler=None, ornekler=False):
        bitiriciler = bitiriciler or []
        self._yeni_satirlari_atla()

        girintili = False
        if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
            self._ilerle()
            girintili = True
        elif not any(self._eslesiyor_mu(b) for b in bitiriciler):
            if self._eslesiyor_mu(BelirtecTuru.SON):
                raise self._son_hatasi(self._mevcut())  # 'işlev f() son' gibi eski tek satırlık boş blok
            self._baslik_sonunu_dogrula("Bloğun içi alt satırdan başlar ve girintiyle (4 boşluk) yazılır.")
            raise SozdizimHatasi(
                mesaj="Bloğun başlangıcında girintili bir satır bekleniyordu.",
                satir=self._mevcut().satir,
                sutun=self._mevcut().sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Petek dilinde blok içi kodlar girinti (4 boşluk) ile yazılmalıdır."
            )

        deyimler = []
        while not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
            if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
                break
            if not girintili and any(self._eslesiyor_mu(b) for b in bitiriciler):
                break
            if deyimler and self._eslesiyor_mu(BelirtecTuru.GIRINTI):
                raise self._girinti_hatasi(None if ornekler else deyimler[-1])

            deyim = self._deyim()
            if deyim:
                deyimler.append(deyim)
            self._deyim_sonunu_dogrula()
            self._yeni_satirlari_atla()

        if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
            self._ilerle()

        self._yeni_satirlari_atla()
        return deyimler

    def _aralik_dongusu_deyimi(self, baslangic):
        b_nokta = self._ilerle()  # '..'
        eski_engel = self._aralik_ifadesi_engeli
        self._aralik_ifadesi_engeli = True
        try:
            bitis = self._ifade()
        finally:
            self._aralik_ifadesi_engeli = eski_engel

        # Asıl biçim (karar: 2026-11-27): 2 .. 10 arası 2 adım her çift için.
        # Eski yerler de kabul edilir:
        # 1. ihtimal: 1 .. 10 (adım 2 | ikişer) [arası] her i için
        adim = self._adim_veya_ulestirme_tuket()

        # 'arası' veya 'arasında' isteğe bağlıdır
        arasi_var = False
        if self._eslesiyor_mu(BelirtecTuru.ARASI):
            self._ilerle()
            arasi_var = True

        # 2. ihtimal: 1 .. 10 arası (adım 2 | ikişer) her i için
        if adim is None:
            adim = self._adim_veya_ulestirme_tuket()

        # Asıl biçim: 1 .. 10 arası <ifade> adım her i için
        if adim is None and arasi_var and self._satirda_her_oncesi_adim_var_mi():
            adim = self._ifade()
            self._tuket(
                BelirtecTuru.ADIM,
                "Adım değerinden sonra 'adım' kelimesi bekleniyordu.",
                "Örnek: 2 .. 10 arası 2 adım her çift için"
            )

        # 'her' bekleniyor
        if self._eslesiyor_mu(BelirtecTuru.HER) or turkce_kucuk(str(self._mevcut().deger)) == "her":
            self._ilerle()
        else:
            hata_mesaji = (
                f"{self._belirtec_gosterimi(self._mevcut(), cumle_basi=True)} yerine 'her' kelimesi bekleniyordu."
                if arasi_var
                else "Aralık döngüsünde 'arası' veya 'her' kelimesi bekleniyordu."
            )
            raise SozdizimHatasi(
                mesaj=hata_mesaji,
                satir=self._mevcut().satir,
                sutun=self._mevcut().sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Örnek: 1 .. 5 arası her i için: (adımlı: 2 .. 10 arası 2 adım her çift için:)"
            )

        degisken_b = self._ad_tuket(
            "'her' kelimesinden sonra döngü değişkeni adı bekleniyordu.",
            "Örnek: 1 .. 5 arası her i için yap"
        )

        self._tuket(
            BelirtecTuru.ICIN,
            f"'{degisken_b.deger}' değişkeninden sonra 'için' kelimesi bekleniyordu.",
            "Örnek: 1 .. 5 arası her i için yap"
        )

        # 3. ihtimal: 1 .. 10 arası her i için (adım 2 | ikişer) yap
        if adim is None:
            adim = self._adim_veya_ulestirme_tuket()

        # İsteğe bağlı 'yap' ve/veya ':'
        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return IcinDugumu(degisken_b.deger, baslangic, bitis, adim, govde, satir=baslangic.satir, sutun=baslangic.sutun)

    def _dizi_dongusu_deyimi(self, dizi_ifadesi):
        b_icinden = self._ilerle()  # 'içinden' veya 'içinde'

        # 'her' bekleniyor
        if self._eslesiyor_mu(BelirtecTuru.HER) or turkce_kucuk(str(self._mevcut().deger)) == "her":
            self._ilerle()
        else:
            raise SozdizimHatasi(
                mesaj=f"{self._belirtec_gosterimi(self._mevcut(), cumle_basi=True)} yerine 'her' kelimesi bekleniyordu.",
                satir=self._mevcut().satir,
                sutun=self._mevcut().sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Örnek: dizi içinden her eleman için yap"
            )

        ad, gosterim, cozme = self._dongu_degiskeni(
            "'her' kelimesinden sonra döngü değişkeni adı bekleniyordu.",
            "Örnek: dizi içinden her eleman için yap"
        )

        ad2 = cozme2 = None
        if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            self._ilerle()
            ilk = gosterim
            ad2, gosterim, cozme2 = self._dongu_degiskeni(
                "Virgülden sonra ikinci döngü değişkeni adı bekleniyordu.",
                "Örnek: kovan içinden her anahtar, değer için"
            )
            self._ucuncu_ad_denetle([ilk, gosterim])

        self._tuket(
            BelirtecTuru.ICIN,
            f"'{gosterim}' değişkeninden sonra 'için' kelimesi bekleniyordu.",
            "Örnek: dizi içinden her eleman için yap"
        )

        # İsteğe bağlı 'yap' ve/veya ':'
        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return HerDugumu(
            ad,
            dizi_ifadesi,
            [c for c in (cozme, cozme2) if c is not None] + govde,
            degisken_adi2=ad2,
            satir=dizi_ifadesi.satir,
            sutun=dizi_ifadesi.sutun
        )

    def _kez_tekrarla_deyimi(self, adet):
        b_kez = self._ilerle()  # 'kez'
        self._tuket(
            BelirtecTuru.TEKRARLA,
            "'kez' kelimesinden sonra 'tekrarla' bekleniyordu.",
            "Örnek: 4 kez tekrarla:"
        )
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return KezTekrarlaDugumu(adet, govde, satir=adet.satir, sutun=adet.sutun)

    def _olana_kadar_deyimi(self, kosul):
        self._kosulu_dogrula(kosul)
        b_olana = self._ilerle()  # 'olana'
        self._tuket(
            BelirtecTuru.KADAR,
            "'olana' kelimesinden sonra 'kadar' bekleniyordu.",
            "Örnek: x == 5 olana kadar tekrarla:"
        )
        self._tuket(
            BelirtecTuru.TEKRARLA,
            "'kadar' kelimesinden sonra 'tekrarla' bekleniyordu.",
            "Örnek: x == 5 olana kadar tekrarla:"
        )
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return OlanaKadarDugumu(kosul, govde, satir=kosul.satir, sutun=kosul.sutun)

    def _sonradan_iken_deyimi(self, kosul):
        self._kosulu_dogrula(kosul)
        b_iken = self._ilerle()  # 'iken'
        if self._eslesiyor_mu(BelirtecTuru.YAP):
            self._ilerle()
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()
        self._dongu_derinligi += 1
        try:
            govde = self._blok(bitiriciler=[])
        finally:
            self._dongu_derinligi -= 1

        self._yeni_satirlari_atla()

        return IkenDugumu(kosul, govde, satir=kosul.satir, sutun=kosul.sutun)

    def _atama_veya_ifade(self):
        sol_ifade = self._ifade_kosulsuz()

        # 1. Aralık Döngüsü: <baslangic> .. <bitis> arası her <degisken> için [yap] ... son
        if self._eslesiyor_mu(BelirtecTuru.NOKTA_NOKTA):
            return self._aralik_dongusu_deyimi(sol_ifade)

        # 2. Dizi Döngüsü: <dizi> içinden her <degisken> için [yap] ... son
        if self._eslesiyor_mu(BelirtecTuru.ICINDEN, BelirtecTuru.ICINDE):
            return self._dizi_dongusu_deyimi(sol_ifade)

        # 3. Kez Tekrarla: <adet> kez tekrarla [:]
        if self._eslesiyor_mu(BelirtecTuru.KEZ):
            return self._kez_tekrarla_deyimi(sol_ifade)

        # 4. Olana Kadar Tekrarla: <koşul> olana kadar tekrarla [:]
        if self._eslesiyor_mu(BelirtecTuru.OLANA):
            return self._olana_kadar_deyimi(sol_ifade)

        # 5. İken Döngüsü (sonradan iken): <koşul> iken [yap] [:]
        if self._eslesiyor_mu(BelirtecTuru.IKEN):
            return self._sonradan_iken_deyimi(sol_ifade)

        # 6. Seçim / Eşleme Yapısı: <hedef> [değerine] göre:
        if self._eslesiyor_mu(BelirtecTuru.DEGERINE):
            self._ilerle()
            if self._eslesiyor_mu(BelirtecTuru.GORE):
                self._ilerle()
                return self._secim_deyimi(sol_ifade)
        elif self._eslesiyor_mu(BelirtecTuru.GORE):
            self._ilerle()
            return self._secim_deyimi(sol_ifade)

        # 7. Baştaki 'eğer' olmadan koşul deyimi / tek satırlık koruyucu: <koşul> ise ...
        if self._eslesiyor_mu(BelirtecTuru.ISE):
            return self._eger_devam_ayristir(sol_ifade, sol_ifade.satir, sol_ifade.sutun)

        # 7b. Zarf-fiil RAII bloğu: <kaynak> süresince <ad>: ... [son]
        if (
            self._mevcut().tur == BelirtecTuru.TANIMLAYICI
            and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "suresince"
            and self._onceki().satir == self._mevcut().satir
        ):
            return self._suresince_deyimi(sol_ifade)

        # Atama kontrolü: =, +=, -=, *=, /=, //=, %=, **=
        atama_islecleri = (
            BelirtecTuru.ATAMA,
            BelirtecTuru.ARTI_ATAMA,
            BelirtecTuru.EKSI_ATAMA,
            BelirtecTuru.CARPI_ATAMA,
            BelirtecTuru.BOLU_ATAMA,
            BelirtecTuru.TAM_BOLU_ATAMA,
            BelirtecTuru.MOD_ATAMA,
            BelirtecTuru.US_ATAMA,
        )

        if self._eslesiyor_mu(*atama_islecleri):
            islec_b = self._ilerle()

            # Atama hedefi geçerli mi? (Değişken, İndeks veya Nitelik olmalı)
            if not isinstance(sol_ifade, (DegiskenDugumu, IndeksErisimDugumu, NitelikErisimDugumu)):
                raise SozdizimHatasi(
                    mesaj="Geçersiz atama hedefi.",
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Yalnızca bir değişkene, nesne özelliğine veya dizi/sözlük elemanına atama yapabilirsin."
                )

            sag_deger = self._deger_ifadesi()
            if islec_b.tur == BelirtecTuru.ATAMA:
                self._eklenen_alan_not_et(sol_ifade)
            return AtamaDugumu(sol_ifade, sag_deger, islec=islec_b.deger, satir=islec_b.satir, sutun=islec_b.sutun)

        # 8. Sözleşme deyimi: <koşul> olmalı [mesaj] (aynı satırda bağlamsal)
        if (
            self._mevcut().tur == BelirtecTuru.TANIMLAYICI
            and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "olmali"
            and self._onceki().satir == self._mevcut().satir
        ):
            self._kosulu_dogrula(sol_ifade)
            b_olmali = self._ilerle()
            mesaj = None
            if (
                not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU)
                and self._mevcut().satir == b_olmali.satir
                and not (self._yoksa_engeli and self._eslesiyor_mu(BelirtecTuru.DEGILSE))
            ):
                b_mesaj = self._mevcut()
                mesaj = self._ifade()
                if isinstance(mesaj, (SayiDugumu, MantikDugumu, BosDugumu)) and not self._sistem_kipinde_mi():  # 'x olmalı 5'
                    raise SozdizimHatasi(
                        mesaj="`olmalı` sözcüğünden sonra hata iletisi (bir metin) yazılır.",
                        satir=b_mesaj.satir, sutun=b_mesaj.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                        ipucu=SOZLESME_IPUCU
                    )
            return SozlesmeDugumu(sol_ifade, mesaj, satir=b_olmali.satir, sutun=b_olmali.sutun)

        return IfadeDeyimiDugumu(sol_ifade, satir=sol_ifade.satir, sutun=sol_ifade.sutun)

    def _secim_tek_desen_oku(self):
        """Seçim dalında tek bir değer ya da 'bas .. bit' kapalı aralık desenini okur."""
        eski_aralik = self._aralik_ifadesi_engeli
        eski_kosul = self._kosul_ifadesi_engeli
        self._aralik_ifadesi_engeli = True
        self._kosul_ifadesi_engeli = True
        try:
            sol = self._ifade()
            if self._eslesiyor_mu(BelirtecTuru.NOKTA_NOKTA):
                b_nn = self._ilerle()
                bitis = self._ifade()
                if self._eslesiyor_mu(BelirtecTuru.ADIM) or self._ulestirme_degeri_al() is not None:
                    b_adim = self._mevcut()
                    raise SozdizimHatasi(
                        mesaj="Seçim aralığında adım belirtilemez; yalnızca 'başlangıç .. bitiş' yazılır.",
                        satir=b_adim.satir,
                        sutun=b_adim.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu='Örnek: 85 .. 100 ise "Pekiyi"',
                    )
                return AralikDeseniDugumu(sol, bitis, satir=b_nn.satir, sutun=b_nn.sutun)
            return sol
        finally:
            self._aralik_ifadesi_engeli = eski_aralik
            self._kosul_ifadesi_engeli = eski_kosul

    def _durum_okunu_dogrula(self):
        """'1 -> yaz(1)' ve '1 => yaz(1)' başka dillerin durum yazımıdır: '->' akış sayılır, durum gövdesiz kalırdı."""
        T, i, onceki_deger = BelirtecTuru, self.indeks, False
        while self.belirtecler[i].tur not in (T.OK, T.KISA_ISLEV):  # okun solunda yalnız desen: 1, 2 / 1 .. 5 / renk.mavi
            b = self.belirtecler[i]
            deger_mi = b.tur in (T.SAYI, T.METIN, T.DOGRU, T.YANLIS, T.BOS) or self._ad_belirteci_mi(b)
            if deger_mi == onceki_deger and b.tur != T.EKSI or not (deger_mi or b.tur in (T.VIRGUL, T.NOKTA_NOKTA, T.NOKTA, T.EKSI)):
                return
            onceki_deger = deger_mi
            i += 1
        ok, derinlik = self.belirtecler[i], 0
        while self.belirtecler[i].tur not in self._SATIR_BITIRENLER:
            tur = self.belirtecler[i].tur
            derinlik += (tur in (T.SOL_PARANTEZ, T.SOL_KOSELI, T.SOL_SUSLU)) - (tur in self._ACAN_AYRAC)
            if derinlik == 0 and tur in (T.ISE, T.IKI_NOKTA):
                return
            i += 1
        if self.belirtecler[min(i + 1, len(self.belirtecler) - 1)].tur != T.GIRINTI:
            raise SozdizimHatasi(
                mesaj=f"Durumdan sonra '{ok.deger}' kullanılamaz.",
                satir=ok.satir, sutun=ok.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=DURUM_IPUCU
            )

    def _secim_deseni_oku(self):
        """Seçim dalında tekil desen veya virgülle ayrılmış çoklu desen ('1, 2', '1 .. 5, 10') okur."""
        self._durum_okunu_dogrula()
        ilk = self._secim_tek_desen_oku()
        if not self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            return ilk
        desenler = [ilk]
        while self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            self._ilerle()
            desenler.append(self._secim_tek_desen_oku())
        return CokluDesenDugumu(desenler, satir=ilk.satir, sutun=ilk.sutun)

    def _secim_ifadesi(self, hedef, bas_satir, bas_sutun):
        """Değer üreten '<hedef> [değerine] göre:' veya 'seç <hedef>:' ifadesini ayrıştırır."""
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        self._yeni_satirlari_atla()

        if self._eslesiyor_mu(BelirtecTuru.SON):
            raise self._son_hatasi(self._mevcut())
        self._tuket(
            BelirtecTuru.GIRINTI,
            "Değer üreten seçim ifadesinin durumları girintili yazılmalı.",
            'Örnek:\n    sonuç = puan değerine göre:\n        85 .. 100 ise "Pekiyi"\n        değilse "Diğer"',
        )

        durumlar = []
        varsayilan = None
        self._yeni_satirlari_atla()

        while not self._eslesiyor_mu(BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU):
            if varsayilan is not None:
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Değer üreten seçim ifadesinde 'değilse'/'yoksa' dalından sonra başka dal gelemez.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                )

            if self._eslesiyor_mu(BelirtecTuru.DEGILSE):
                self._ilerle()
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                varsayilan = self._deger_ifadesi()
            else:
                if self._eslesiyor_mu(BelirtecTuru.DURUM):
                    self._ilerle()
                desen = self._secim_deseni_oku()
                ayirici_var = False
                if self._eslesiyor_mu(BelirtecTuru.ISE):
                    self._ilerle()
                    ayirici_var = True
                if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                    ayirici_var = True
                if not ayirici_var:
                    mevcut = self._mevcut()
                    raise SozdizimHatasi(
                        mesaj="Değer üreten seçim ifadesinde her durumdan sonra 'ise' veya ':' bekleniyordu.",
                        satir=mevcut.satir,
                        sutun=mevcut.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu='Örnek: 85 .. 100 ise "Pekiyi"',
                    )
                deger_if = self._deger_ifadesi()
                durumlar.append((desen, deger_if))

            if self._onceki().tur != BelirtecTuru.CIKINTI and not self._eslesiyor_mu(
                BelirtecTuru.YENI_SATIR, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU
            ):
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj=f"Seçim ifadesi dalından sonra yeni satır bekleniyordu, '{mevcut.deger}' bulundu.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                )
            self._yeni_satirlari_atla()
            if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
                raise self._girinti_hatasi(None)

        if self._eslesiyor_mu(BelirtecTuru.CIKINTI):
            self._ilerle()

        if not durumlar or varsayilan is None:
            raise SozdizimHatasi(
                mesaj="Değer üreten seçim ifadesinde en az bir durum ve sonunda 'değilse'/'yoksa' dalı bulunmalıdır.",
                satir=bas_satir,
                sutun=bas_sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu='Örnek:\n    sonuç = puan değerine göre:\n        85 .. 100 ise "Pekiyi"\n        değilse "Diğer"',
            )

        return SecimIfadesiDugumu(hedef, durumlar, varsayilan, satir=bas_satir, sutun=bas_sutun)

    def _secim_deyimi(self, hedef):
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        self._yeni_satirlari_atla()

        girintili = False
        if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
            self._ilerle()
            girintili = True
        if not girintili and self._eslesiyor_mu(BelirtecTuru.SON):
            raise self._son_hatasi(self._mevcut())
        if not girintili and not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
            raise SozdizimHatasi(
                mesaj="'değerine göre' durumları girintili yazılmalı.",
                satir=self._mevcut().satir,
                sutun=self._mevcut().sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Bloklar girintiyle biter; durumları 4 boşluk içeride yaz (örnek: x değerine göre / 4 boşluk içeride: 1 ise yaz(\"bir\"))."
            )

        durumlar = []
        varsayilan = []

        while not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
            self._yeni_satirlari_atla()
            if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
                break
            if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
                raise self._girinti_hatasi(None, govde_bitti=True)

            self._durum_basini_dogrula()
            if self._eslesiyor_mu(BelirtecTuru.DEGILSE):
                self._ilerle()
                if self._eslesiyor_mu(BelirtecTuru.OK, BelirtecTuru.IKI_NOKTA):
                    self._ilerle()
                if not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR):
                    tek_deyim = self._deyim()
                    varsayilan = [tek_deyim] if tek_deyim else []
                    self._deyim_sonunu_dogrula()
                else:
                    varsayilan = self._blok(bitiriciler=[])
                self._yeni_satirlari_atla()
                continue

            if self._eslesiyor_mu(BelirtecTuru.DURUM):
                self._ilerle()

            durum_degeri = self._secim_deseni_oku()
            if self._eslesiyor_mu(BelirtecTuru.ISE):
                self._ilerle()
            if self._eslesiyor_mu(BelirtecTuru.OK, BelirtecTuru.IKI_NOKTA):
                self._ilerle()

            if not self._eslesiyor_mu(BelirtecTuru.YENI_SATIR):
                tek_deyim = self._deyim()
                durum_govde = [tek_deyim] if tek_deyim else []
                self._deyim_sonunu_dogrula()
            else:
                durum_govde = self._blok(bitiriciler=[])

            durumlar.append((durum_degeri, durum_govde))
            self._yeni_satirlari_atla()

        if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
            self._ilerle()
        self._yeni_satirlari_atla()

        return SecimDugumu(hedef, durumlar, varsayilan, satir=hedef.satir, sutun=hedef.sutun)

    def _durum_basini_dogrula(self):
        """'1 ise f(); g()': ';' tek satırlık durumu bitirir ve ardından yeni bir durum beklenir. Satırın kalanı bir durum
        değilse nedeni burada söylenir."""
        o, b = self._onceki(), self._mevcut()
        if o.tur != BelirtecTuru.YENI_SATIR or o.deger != ";" or b.tur == BelirtecTuru.DEGILSE or b.tur in self._SATIR_BITIRENLER:
            return
        i = self.indeks
        while self.belirtecler[i].tur not in self._SATIR_BITIRENLER:
            if self.belirtecler[i].tur in (BelirtecTuru.ISE, BelirtecTuru.OK, BelirtecTuru.IKI_NOKTA):
                return
            i += 1
        if self.belirtecler[min(i + 1, len(self.belirtecler) - 1)].tur != BelirtecTuru.GIRINTI:
            raise SozdizimHatasi(
                mesaj="Tek satırlık durumda yalnızca bir deyim olabilir.",
                satir=b.satir, sutun=b.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Birden çok deyimi durumun altındaki satırlara, girintiyle (4 boşluk içeride) yaz."
            )

    def _dene_deyimi(self):
        b_dene = self._ilerle()  # 'dene'
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        self._yeni_satirlari_atla()

        dene_govde = self._blok(bitiriciler=[BelirtecTuru.YAKALA, BelirtecTuru.AKSILIK])
        self._yeni_satirlari_atla()

        hata_degiskeni = "hata"
        hata_satir = hata_sutun = None
        if self._eslesiyor_mu(BelirtecTuru.AKSILIK):
            self._ilerle()
            if self._eslesiyor_mu(BelirtecTuru.OLURSA):
                self._ilerle()
        elif self._eslesiyor_mu(BelirtecTuru.YAKALA):
            self._ilerle()
        else:
            raise SozdizimHatasi(
                mesaj="`dene` bloğundan sonra `yakala` bekleniyordu.",
                satir=b_dene.satir, sutun=b_dene.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Hata olunca çalışacak bloğu `dene` bloğundan hemen sonra ve onunla aynı hizada yaz: yakala hata"
            )

        if not self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU):
            if self._sert_kelime_mi():
                self._sert_kelime_hatasi(self._mevcut())
            elif self._ad_mi():
                b_hata = self._ilerle()
                hata_degiskeni, hata_satir, hata_sutun = b_hata.deger, b_hata.satir, b_hata.sutun

        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        self._yeni_satirlari_atla()

        yakala_govde = self._blok(bitiriciler=[])
        self._yeni_satirlari_atla()

        return DeneDugumu(dene_govde, hata_degiskeni, yakala_govde, satir=b_dene.satir, sutun=b_dene.sutun,
                          hata_satir=hata_satir, hata_sutun=hata_sutun)

    def _kullan_deyimi(self):
        b_kullan = self._ilerle()  # 'kullan'
        s1 = self._sonraki(1)
        s2 = self._sonraki(2)
        yaln_ad = False
        if self._ad_mi():
            if s1.tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU, BelirtecTuru.OLARAK):
                yaln_ad = True
            elif (s1.satir == b_kullan.satir and s2.satir == b_kullan.satir
                  and s2.tur == BelirtecTuru.OLARAK
                  and (self._ad_mi(s1) or self._sert_kelime_mi(s1))):
                yaln_ad = True
        if yaln_ad:
            b_ad = self._ilerle()
            hedef = MetinDugumu(b_ad.deger, satir=b_ad.satir, sutun=b_ad.sutun)
        elif (self._eslesiyor_mu(BelirtecTuru.METIN)
              and s1.satir == b_kullan.satir and s2.satir == b_kullan.satir
              and s2.tur == BelirtecTuru.OLARAK):
            # 'kullan "cizim" ve olarak' gibi durumda 've' ikili işleç olarak tüketilmesin
            hedef = self._atom()
        else:
            hedef = self._ifade()
        takma_ad = None
        if self._eslesiyor_mu(BelirtecTuru.OLARAK):
            self._ilerle()
            b_takma = self._ad_tuket("`'olarak'` ardından geçerli bir ad alanı adı bekleniyordu.")
            takma_ad = b_takma.deger
        elif (self._mevcut().satir == b_kullan.satir
              and self._sonraki(1).satir == b_kullan.satir
              and self._sonraki(1).tur == BelirtecTuru.OLARAK):
            if self._sistem_kipinde_mi():
                b_ol = self._sonraki(1)
                hedef_goster = f'"{hedef.deger}"' if isinstance(hedef, MetinDugumu) else '"modul"'
                takma_goster = str(self._mevcut().deger) if self._ad_mi() else "m"
                raise SozdizimHatasi(
                    f"Sistem kipinde modül takma adı 'kullan {hedef_goster} olarak {takma_goster}' biçiminde yazılır.",
                    satir=b_ol.satir, sutun=b_ol.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu=f"Sistem kipi dondurulmuştur; 'kullan {hedef_goster} olarak {takma_goster}' yaz."
                )
            b_takma = self._ad_tuket("`'olarak'` öncesinde geçerli bir ad alanı adı bekleniyordu.")
            self._ilerle()  # 'olarak'
            takma_ad = b_takma.deger
        return KullanDugumu(hedef, takma_ad=takma_ad, satir=b_kullan.satir, sutun=b_kullan.sutun)

    def _acik_tanim_mi(self):
        """Mevcut konumda bağlamsal 'açık'/'acik' dışa aktarım niteleyicisi başlıyor mu?"""
        b = self._mevcut()
        if b.tur != BelirtecTuru.TANIMLAYICI:
            return False
        if ascii_katla(turkce_kucuk(str(b.deger))) != "acik":
            return False
        sonraki = self._sonraki(1)
        if sonraki.satir != b.satir:
            return False
        if sonraki.tur in (BelirtecTuru.DEGISKEN, BelirtecTuru.SABIT, BelirtecTuru.KALIP, BelirtecTuru.HUCRE):
            return True
        if sonraki.tur == BelirtecTuru.ISLEV:
            return self._islev_basligi_mi(self.indeks + 1)
        if (
            sonraki.tur == BelirtecTuru.TANIMLAYICI
            and ascii_katla(turkce_kucuk(str(sonraki.deger))) == "sikisik"
        ):
            s2 = self._sonraki(2)
            return s2.tur in (BelirtecTuru.KALIP, BelirtecTuru.HUCRE) and s2.satir == b.satir
        return False

    def _sikisik_kalip_mi(self):
        """Mevcut konumda bağlamsal 'sıkışık kalıp' / 'sikisik kalip' tanımı başlıyor mu?"""
        b = self._mevcut()
        if b.tur != BelirtecTuru.TANIMLAYICI:
            return False
        if ascii_katla(turkce_kucuk(str(b.deger))) != "sikisik":
            return False
        sonraki = self._sonraki(1)
        return (
            sonraki.tur in (BelirtecTuru.KALIP, BelirtecTuru.HUCRE)
            and sonraki.satir == b.satir
        )

    def _suresince_deyimi(self, kaynak):
        """'<kaynak> süresince <ad>: ... [son]' zarf-fiil RAII bloğunu ayrıştırır."""
        b_sur = self._ilerle()  # 'süresince' / 'suresince'
        ad_b = self._ad_tuket(
            "'süresince' ardından kaynak için bir değişken adı bekleniyordu.",
            "Örnek: Bölge() süresince b:"
        )
        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()
        self._yeni_satirlari_atla()
        govde = self._blok(bitiriciler=[])
        self._yeni_satirlari_atla()
        return SuresinceDugumu(kaynak, ad_b.deger, govde, satir=b_sur.satir, sutun=b_sur.sutun)

    def _kalip_parantezi_hatasi(self, b_kalip, ad_b, tur_parametreleri):
        """Kalıp adından sonra gelen '(': kalıtım denemesi ('kalıp Kedi(Hayvan):') ya da parantez içinde
        alan listesi ('kalıp Nokta(x, y):'). Girinti hatası yerine kullanıcının yazdığından türetilen yönlendirme."""
        b_ac = self._mevcut()
        baslik = f"{b_kalip.deger} {ad_b.deger}"
        if tur_parametreleri:
            baslik += "[" + ", ".join(tur_parametreleri) + "]"

        # Parantezin içi noktalı bir ad mı (Hayvan, modul.Hayvan)?
        parcalar, j = [], 1
        while self._sonraki(j).tur == BelirtecTuru.TANIMLAYICI:
            parcalar.append(str(self._sonraki(j).deger))
            j += 1
            if self._sonraki(j).tur != BelirtecTuru.NOKTA:
                break
            j += 1
        kalitim = (bool(parcalar) and parcalar[-1][:1].isupper()
                   and self._sonraki(j).tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.VIRGUL))

        sistem = self._sistem_kipinde_mi()  # sistem kipinde alanlar türüyle yazılır ('x: tam32')
        if kalitim:
            ust = ".".join(parcalar)
            alan = turkce_kucuk(parcalar[-1])
            mesaj = "Petek'te kalıtım yok: bir kalıp başka bir kalıptan türetilemez."
            ipucu = (f"Parantezi kaldır: '{baslik}:'. {ust} gerekiyorsa onu bir alan olarak ekle: "
                     + (f"{alan}: {ust}" if sistem else f"{alan} = {ust}()"))
        else:
            ad = parcalar[0] if parcalar and not parcalar[0][:1].isupper() else None
            mesaj = "Kalıp adından sonra parantez gelmez; alanlar kalıbın içinde yazılır."
            ipucu = f"Parantezi kaldır: '{baslik}:'. Alanları kalıbın içinde, her birini ayrı satırda "
            if sistem:
                ipucu += f"türüyle yaz (örn. {ad or 'x'}: tam32)."
            else:
                ipucu += "varsayılan değeriyle yaz" + (f": {ad} = boş" if ad else ".")
        return SozdizimHatasi(
            mesaj=mesaj,
            satir=b_ac.satir,
            sutun=b_ac.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )

    def _kalip_tanimi(self, sikisik=False):
        b_kalip = self._ilerle()  # 'kalıp' veya 'hücre'

        ad_b = self._ad_tuket(
            f"'{b_kalip.deger}' kelimesinden sonra bir kalıp/hücre adı bekleniyordu.",
            "Örnek: kalıp Kovan"
        )

        tur_parametreleri = []
        if self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
            if not self._sistem_kipinde_mi():
                raise self._egitimde_genel_tanim_hatasi(b_kalip, ad_b, "kalıp")
            tur_parametreleri = self._tur_parametreleri_oku()

        if self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
            raise self._kalip_parantezi_hatasi(b_kalip, ad_b, tur_parametreleri)

        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
            self._ilerle()

        self._yeni_satirlari_atla()

        girintili = False
        if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
            self._ilerle()
            girintili = True
        if not girintili and self._eslesiyor_mu(BelirtecTuru.SON):
            raise self._son_hatasi(self._mevcut())
        if not girintili and not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
            raise SozdizimHatasi(
                mesaj="Kalıbın alanları ve metotları girintili yazılmalı.",
                satir=self._mevcut().satir,
                sutun=self._mevcut().sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Bloklar girintiyle biter; alanları ve metotları 4 boşluk içeride yaz."
            )

        alanlar = []
        metotlar = []

        eski_derinlik = self._dongu_derinligi
        self._dongu_derinligi = 0
        eski_eklenen, self._eklenen_alanlar = self._eklenen_alanlar, []
        try:
            while not self._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
                self._yeni_satirlari_atla()
                if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
                    break
                if self._eslesiyor_mu(BelirtecTuru.GIRINTI):
                    raise self._girinti_hatasi(None)

                b_alan = self._mevcut()
                # Tür bildirimli kalıp alanı: ad: TÜR [= ifade]
                if (self._ad_mi(b_alan) or b_alan.tur == BelirtecTuru.TANIMLAYICI) and self._tur_at(self.indeks + 1) == BelirtecTuru.IKI_NOKTA:
                    alan_ad_b = self._ilerle()
                    self._ilerle()  # ':'
                    alan_turu = self._tur_ifadesi()
                    deger = None
                    if self._eslesiyor_mu(BelirtecTuru.ATAMA):
                        self._ilerle()
                        deger = self._deger_ifadesi()
                    alanlar.append(DegiskenTanimDugumu(alan_ad_b.deger, deger, tur=alan_turu, satir=alan_ad_b.satir, sutun=alan_ad_b.sutun))
                elif self._atama_hedefi_mi():
                    if self._sert_kelime_mi(b_alan):
                        self._sert_kelime_hatasi(b_alan)
                    alanlar.append(self._atama_veya_ifade())
                elif self._islev_tanimi_mi():
                    metot = self._islev_tanimi()
                    self._ikinci_kurucu_denetle(metotlar, metot)
                    metotlar.append(metot)
                elif self._eslesiyor_mu(BelirtecTuru.DEGISKEN, BelirtecTuru.SABIT):
                    alanlar.append(self._degisken_tanimi())
                elif self._eslesiyor_mu(BelirtecTuru.KIR):
                    b = self._ilerle()
                    raise SozdizimHatasi(
                        mesaj="`kır` yalnızca bir döngünün içinde kullanılabilir.",
                        satir=b.satir,
                        sutun=b.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod
                    )
                elif self._eslesiyor_mu(BelirtecTuru.DEVAM):
                    b = self._ilerle()
                    raise SozdizimHatasi(
                        mesaj="`devam` yalnızca bir döngünün içinde kullanılabilir.",
                        satir=b.satir,
                        sutun=b.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod
                    )
                else:
                    deyim = self._atama_veya_ifade()
                    if deyim:
                        alanlar.append(deyim)

                self._deyim_sonunu_dogrula()
                self._yeni_satirlari_atla()
        finally:
            self._dongu_derinligi = eski_derinlik
            eklenen, self._eklenen_alanlar = self._eklenen_alanlar, eski_eklenen

        if girintili and self._eslesiyor_mu(BelirtecTuru.CIKINTI):
            self._ilerle()
        self._yeni_satirlari_atla()

        return KalipTanimDugumu(ad_b.deger, alanlar, metotlar, satir=b_kalip.satir, sutun=b_kalip.sutun, sikisik=sikisik, tur_parametreleri=tur_parametreleri, eklenen_alanlar=eklenen)

    def _sonraki_ari_cagrisi_mi(self):
        """Mevcut 'arı' belirtecinin ardından eşzamanlı bir çağrı gelip gelmediğini kontrol eder."""
        if self.indeks + 1 < len(self.belirtecler):
            sonraki = self.belirtecler[self.indeks + 1]
            if sonraki.tur == BelirtecTuru.BASLAT:
                return True
            if self._ad_mi(sonraki) or sonraki.tur == BelirtecTuru.ISLEV:
                if self.indeks + 2 < len(self.belirtecler):
                    return self.belirtecler[self.indeks + 2].tur == BelirtecTuru.SOL_PARANTEZ
        return False

    def _ari_deyimi(self):
        b_ari = self._ilerle()  # 'arı'
        if self._eslesiyor_mu(BelirtecTuru.BASLAT):
            self._ilerle()  # 'başlat'
        cagri = self._ifade()
        ic = cagri.cagri if isinstance(cagri, EngelliCagriDugumu) else cagri
        if not isinstance(ic, IslevCagrisiDugumu):  # 'arı başlat f', 'arı başlat f()' demektir
            cagri = ic = IslevCagrisiDugumu(ic, [], satir=ic.satir, sutun=ic.sutun)
        if isinstance(ic.hedef, NitelikErisimDugumu) and ic.hedef.nitelik == "bekle" and isinstance(ic.hedef.hedef, IslevCagrisiDugumu):
            ad = getattr(ic.hedef.hedef.hedef, "ad", None) or getattr(ic.hedef.hedef.hedef, "nitelik", None) or "işlev"
            raise SozdizimHatasi(
                mesaj=f"Buradaki '.bekle()' arıyı değil, '{ad}(...)' çağrısının sonucunu bekler.",
                satir=ic.hedef.satir, sutun=ic.hedef.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=f"Arının sonucu için arıyı parantez içinde başlat: (arı başlat {ad}(...)).bekle()"
            )
        return AriGorevDugumu(cagri, satir=b_ari.satir, sutun=b_ari.sutun)

    def _satirda_belirtec_var_mi(self, aranan_tur):
        idx = self.indeks
        derinlik = 0
        acici_turler = (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU)
        kapatici_turler = (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU)
        kesici_turler = (
            BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU, BelirtecTuru.ISE, BelirtecTuru.IKI_NOKTA,
            BelirtecTuru.VE, BelirtecTuru.VEYA, BelirtecTuru.VIRGUL,
            BelirtecTuru.ESIT, BelirtecTuru.ESIT_DEGIL,
            BelirtecTuru.KUCUK, BelirtecTuru.KUCUK_ESIT,
            BelirtecTuru.BUYUK, BelirtecTuru.BUYUK_ESIT,
            BelirtecTuru.HER, BelirtecTuru.ICIN, BelirtecTuru.EGER,
            # Atama hedefi ('x = "a" s içinde') sağdaki 'içinde'nin öğesi sanılmasın.
            BelirtecTuru.ATAMA, BelirtecTuru.ARTI_ATAMA, BelirtecTuru.EKSI_ATAMA, BelirtecTuru.CARPI_ATAMA,
            BelirtecTuru.BOLU_ATAMA, BelirtecTuru.TAM_BOLU_ATAMA, BelirtecTuru.MOD_ATAMA, BelirtecTuru.US_ATAMA,
        )
        while idx < len(self.belirtecler):
            b = self.belirtecler[idx]
            if b.tur == BelirtecTuru.DOSYA_SONU:
                break
            if b.tur in acici_turler:
                derinlik += 1
            elif b.tur in kapatici_turler:
                derinlik -= 1
                if derinlik < 0:
                    break
            elif derinlik == 0:
                if b.tur in kesici_turler:
                    break
                if b.tur == aranan_tur:
                    if aranan_tur == BelirtecTuru.ICINDE and idx + 1 < len(self.belirtecler):
                        sonraki = self.belirtecler[idx + 1]
                        if sonraki.tur == BelirtecTuru.HER or (
                            sonraki.tur == BelirtecTuru.TANIMLAYICI and turkce_kucuk(str(sonraki.deger)) == "her"
                        ):
                            break
                    return True
            idx += 1
        return False

    # -------------------------------------------------------------
    # İfadeler (Expressions & Operator Precedence)
    # -------------------------------------------------------------
    def _ifade(self):
        if self._kisa_islev_mi():
            return self._kisa_islev()
        return self._kosul_ifadesi()

    def _tur_at(self, idx):
        if idx < len(self.belirtecler):
            return self.belirtecler[idx].tur
        return BelirtecTuru.DOSYA_SONU

    def _kisa_islev_mi(self):
        """Mevcut konumda 'n => ...' veya '(a, b) => ...' biçiminde isimsiz işlev başlıyor mu?"""
        if self._ad_mi():
            return self._tur_at(self.indeks + 1) == BelirtecTuru.KISA_ISLEV
        if not self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
            return False
        # Parantez kapanışına kadar tara
        derinlik = 0
        idx = self.indeks
        while idx < len(self.belirtecler):
            tur = self.belirtecler[idx].tur
            if tur == BelirtecTuru.SOL_PARANTEZ:
                derinlik += 1
            elif tur == BelirtecTuru.SAG_PARANTEZ:
                derinlik -= 1
                if derinlik == 0:
                    return self._tur_at(idx + 1) == BelirtecTuru.KISA_ISLEV
            elif tur in (BelirtecTuru.YENI_SATIR, BelirtecTuru.DOSYA_SONU):
                return False
            idx += 1
        return False

    def _parametre_adi(self, parametreler):
        """Parametre adını okur. Aynı ad iki kez yazılamaz (sonraki değer öncekini sessizce ezerdi)."""
        p = self._ad_tuket("Parametre adı bekleniyordu.")
        if p.deger in parametreler and not self._sistem_kipinde_mi():
            raise SozdizimHatasi(f"'{p.deger}' parametresi iki kez yazılmış.", satir=p.satir, sutun=p.sutun, dosya_adi=self.dosya_adi,
                                 kaynak_kod=self.kaynak_kod, ipucu="Her parametreye ayrı bir ad ver.")
        return p

    def _kisa_islev(self):
        ilk_b = self._mevcut()
        parametreler = []
        varsayilanlar = {}
        varsayilan_basladi = False
        if self._ad_mi():
            parametreler.append(self._ilerle().deger)
        else:
            self._ilerle()  # '('
            while not self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                self._degisken_arguman_reddet()
                p = self._parametre_adi(parametreler)
                p_adi = p.deger
                if self._eslesiyor_mu(BelirtecTuru.ATAMA):
                    self._ilerle()
                    varsayilanlar[p_adi] = self._ifade()
                    varsayilan_basladi = True
                else:
                    if varsayilan_basladi:
                        raise SozdizimHatasi(
                            mesaj=f"Varsayılan değeri olan parametrelerden sonra varsayılan değeri olmayan parametre ('{p_adi}') gelemez.",
                            satir=p.satir,
                            sutun=p.sutun,
                            dosya_adi=self.dosya_adi,
                            kaynak_kod=self.kaynak_kod,
                            ipucu="Varsayılan değeri olan parametreleri parametre listesinin sonuna yazmalısın."
                        )
                parametreler.append(p_adi)
                if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                    self._ilerle()
            self._ilerle()  # ')'
        self._ilerle()  # '=>'
        govde = self._ifade()
        return KisaIslevDugumu(parametreler, govde, varsayilanlar=varsayilanlar, satir=ilk_b.satir, sutun=ilk_b.sutun)

    def _kosul_ifadesi(self):
        sol = self._boru_hatti()

        if (
            not self._kosul_ifadesi_engeli
            and self._eslesiyor_mu(BelirtecTuru.ISE)
            and self._onceki().satir == self._mevcut().satir
        ):
            b_ise = self._ilerle()  # 'ise'
            dogru_deger = self._ifade_yoksasiz()

            if not self._eslesiyor_mu(BelirtecTuru.DEGILSE):
                mevcut = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Değer üreten 'ise' ifadesinde 'yoksa' veya 'değilse' dalı bekleniyordu.",
                    satir=mevcut.satir,
                    sutun=mevcut.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu='Örnek: yaş >= 18 ise "Yetişkin" yoksa "Çocuk"'
                )

            self._ilerle()  # 'yoksa' veya 'değilse'
            if self._eslesiyor_mu(BelirtecTuru.EGER):
                self._ilerle()

            yanlis_deger = self._ifade()
            if isinstance(yanlis_deger, KosulIfadesiDugumu):
                dallar = [(sol, dogru_deger)] + yanlis_deger.dallar
                return KosulIfadesiDugumu(dallar, yanlis_deger.varsayilan, satir=b_ise.satir, sutun=b_ise.sutun)
            return KosulIfadesiDugumu([(sol, dogru_deger)], yanlis_deger, satir=b_ise.satir, sutun=b_ise.sutun)

        return sol

    def _boru_argumanlari_yerlestir(self, sol_dugum, argumanlar):
        """Boru hattı sağ çağrısında '_' yer tutucusu varsa sol değeri oraya yerleştirir; yoksa başa ekler."""
        yer_tutucu_sayisi = 0
        yeni_argumanlar = []
        for arg in argumanlar:
            if isinstance(arg, DegiskenDugumu) and arg.ad == "_":
                yer_tutucu_sayisi += 1
                if yer_tutucu_sayisi > 1:
                    raise SozdizimHatasi(
                        mesaj="Boru hattı adımında en fazla bir '_' yer tutucusu kullanılabilir.",
                        satir=arg.satir,
                        sutun=arg.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu="Değeri birden fazla kez kullanmak için kısa işlev yaz: x -> (v => topla(v, v))",
                    )
                yeni_argumanlar.append(sol_dugum)
            elif (
                isinstance(arg, AdliArgumanDugumu)
                and isinstance(arg.deger, DegiskenDugumu)
                and arg.deger.ad == "_"
            ):
                yer_tutucu_sayisi += 1
                if yer_tutucu_sayisi > 1:
                    raise SozdizimHatasi(
                        mesaj="Boru hattı adımında en fazla bir '_' yer tutucusu kullanılabilir.",
                        satir=arg.deger.satir,
                        sutun=arg.deger.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu="Değeri birden fazla kez kullanmak için kısa işlev yaz: x -> (v => topla(v, v))",
                    )
                yeni_argumanlar.append(
                    AdliArgumanDugumu(arg.ad, sol_dugum, satir=arg.satir, sutun=arg.sutun)
                )
            else:
                yeni_argumanlar.append(arg)
        if yer_tutucu_sayisi == 0:
            return [sol_dugum] + list(argumanlar)
        return yeni_argumanlar

    def _boru_hatti(self):
        dugum = self._yoksa_ifadesi()

        while self._eslesiyor_mu(BelirtecTuru.OK, BelirtecTuru.BORU):
            islec_b = self._ilerle()
            sag = self._yoksa_ifadesi()

            if isinstance(sag, IslevCagrisiDugumu):
                dugum = IslevCagrisiDugumu(
                    hedef=sag.hedef,
                    argumanlar=self._boru_argumanlari_yerlestir(dugum, sag.argumanlar),
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    tur_argumanlari=sag.tur_argumanlari,
                )
            elif isinstance(sag, EngelliCagriDugumu) and isinstance(sag.cagri, IslevCagrisiDugumu):
                yeni_cagri = IslevCagrisiDugumu(
                    hedef=sag.cagri.hedef,
                    argumanlar=self._boru_argumanlari_yerlestir(dugum, sag.cagri.argumanlar),
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    tur_argumanlari=sag.cagri.tur_argumanlari,
                )
                dugum = EngelliCagriDugumu(
                    cagri=yeni_cagri,
                    kosul=sag.kosul,
                    ek=sag.ek,
                    satir=sag.satir,
                    sutun=sag.sutun,
                )
            elif isinstance(sag, AkisCagriDugumu) and isinstance(sag.cagri, IslevCagrisiDugumu):
                yeni_cagri = IslevCagrisiDugumu(
                    hedef=sag.cagri.hedef,
                    argumanlar=self._boru_argumanlari_yerlestir(dugum, sag.cagri.argumanlar),
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    tur_argumanlari=sag.cagri.tur_argumanlari,
                )
                dugum = AkisCagriDugumu(
                    cagri=yeni_cagri,
                    ek=sag.ek,
                    satir=sag.satir,
                    sutun=sag.sutun,
                )
            elif isinstance(sag, ZincirCagriDugumu) and isinstance(sag.cagri, IslevCagrisiDugumu):
                yeni_cagri = IslevCagrisiDugumu(
                    hedef=sag.cagri.hedef,
                    argumanlar=self._boru_argumanlari_yerlestir(dugum, sag.cagri.argumanlar),
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    tur_argumanlari=sag.cagri.tur_argumanlari,
                )
                dugum = ZincirCagriDugumu(
                    cagri=yeni_cagri,
                    isleyici=sag.isleyici,
                    ek=sag.ek,
                    satir=sag.satir,
                    sutun=sag.sutun,
                )
            elif isinstance(sag, (DegiskenDugumu, KisaIslevDugumu)):
                dugum = IslevCagrisiDugumu(
                    hedef=sag,
                    argumanlar=[dugum],
                    satir=islec_b.satir,
                    sutun=islec_b.sutun
                )
            else:
                raise SozdizimHatasi(
                    mesaj="Akış operatörünün (->) sağ tarafında bir işlev veya işlev çağrısı bekleniyordu.",
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Örnek: veri -> karekök() veya veri -> yaz"
                )

        return dugum

    def _dugum_metni(self, d):
        if d is None:
            return ""
        tur = type(d).__name__
        if tur == "DegiskenDugumu":
            return d.ad
        if tur == "MetinDugumu":
            return f'"{d.deger}"'
        if tur == "SayiDugumu":
            return str(d.deger)
        if tur == "BosDugumu":
            return "boş"
        if tur == "DogruYanlisDugumu":
            return "doğru" if d.deger else "yanlış"
        if tur == "NitelikErisimDugumu":
            return f"{self._dugum_metni(d.hedef)}.{d.nitelik}"
        if tur == "IndeksErisimDugumu":
            return f"{self._dugum_metni(d.hedef)}[{self._dugum_metni(d.indeks)}]"
        if tur == "IslevCagrisiDugumu":
            return f"{self._dugum_metni(d.hedef)}()"
        if tur == "EngelliCagriDugumu":
            return f"{self._dugum_metni(d.cagri)}{d.ek}(...)"
        if tur == "AkisCagriDugumu":
            return f"{self._dugum_metni(d.cagri)}{d.ek}"
        if tur == "ZincirCagriDugumu":
            return f"{self._dugum_metni(d.cagri)}{d.ek}(...)"
        return "değer"

    def _yoksa_ifadesi(self):
        dugum = self._mantiksal_veya()

        while True:
            if self._eslesiyor_mu(BelirtecTuru.BOSSA):
                islec_b = self._ilerle()
                sag = self._mantiksal_veya()
                dugum = YoksaDugumu(dugum, sag, satir=islec_b.satir, sutun=islec_b.sutun, eski_yoksa=False)
            elif (
                self._mevcut().tur == BelirtecTuru.TANIMLAYICI
                and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "olmazsa"
                and (self._onceki().satir == self._mevcut().satir or self._parantez_derinligi > 0)
            ):
                islec_b = self._ilerle()
                if (
                    self._eslesiyor_mu(BelirtecTuru.DONDUR)
                    and ascii_katla(turkce_kucuk(str(self._mevcut().deger))) == "dondur"
                ):
                    self._ilerle()
                    dugum = OlmazsaDugumu(dugum, "dondur", None, None, satir=islec_b.satir, sutun=islec_b.sutun)
                elif self._ad_mi() and self._sonraki(1).tur == BelirtecTuru.KISA_ISLEV:
                    hata_ad_b = self._ilerle()
                    self._ilerle()  # '=>'
                    if self._hata_dondur_mu():
                        sag = self._hata_dondur_deyimi()
                    else:
                        sag = self._ifade()
                    dugum = OlmazsaDugumu(
                        dugum, "yakala", sag, hata_adi=hata_ad_b.deger,
                        satir=islec_b.satir, sutun=islec_b.sutun
                    )
                else:
                    sag = self._mantiksal_veya()
                    dugum = OlmazsaDugumu(
                        dugum, "varsayilan", sag, None,
                        satir=islec_b.satir, sutun=islec_b.sutun
                    )
            elif (
                not self._yoksa_engeli
                and self._eslesiyor_mu(BelirtecTuru.DEGILSE)
                and self._onceki().satir == self._mevcut().satir
                and turkce_kucuk(str(self._mevcut().deger)) == "yoksa"
                and self._sonraki(1).tur not in (
                    BelirtecTuru.IKI_NOKTA,
                    BelirtecTuru.EGER,
                    BelirtecTuru.OK,
                    BelirtecTuru.YENI_SATIR,
                    BelirtecTuru.DOSYA_SONU,
                )
            ):
                islec_b = self._ilerle()
                sag = self._mantiksal_veya()
                ornek_kod = f"{self._dugum_metni(dugum)} boşsa {self._dugum_metni(sag)}"
                raise SozdizimHatasi(
                    mesaj="Boş-birleştirme için 'yoksa' kaldırıldı; bunun yerine 'boşsa' yaz.",
                    satir=islec_b.satir,
                    sutun=islec_b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Örnek: {ornek_kod}",
                )
            else:
                break

        return dugum

    def _mantiksal_veya(self):
        dugum = self._mantiksal_ve()

        while self._eslesiyor_mu(BelirtecTuru.VEYA):
            islec_b = self._ilerle()
            sag = self._mantiksal_ve()
            dugum = IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)

        return dugum

    def _mantiksal_ve(self):
        dugum = self._mantiksal_degil()

        while self._eslesiyor_mu(BelirtecTuru.VE):
            islec_b = self._ilerle()
            sag = self._mantiksal_degil()
            dugum = IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)

        return dugum

    def _mantiksal_degil(self):
        if self._eslesiyor_mu(BelirtecTuru.DEGIL):
            islec_b = self._ilerle()
            ifade = self._mantiksal_degil()
            return TekTerimliIslemDugumu(islec_b.deger, ifade, satir=islec_b.satir, sutun=islec_b.sutun)

        return self._karsilastirma()

    def _karsilastirma(self):
        dugum = self._aralik_ifadesi()

        # 1. Ön takılı içinde: "bal" içinde kovan
        if self._eslesiyor_mu(BelirtecTuru.ICINDE):
            # "içinde"/"icinde" belirtecinden hemen sonra "her" geliyorsa döngü veya küme kurucu başlığıdır, üyelik değildir.
            b_sonraki = self._sonraki(1)
            if b_sonraki.tur == BelirtecTuru.HER or (
                b_sonraki.tur == BelirtecTuru.TANIMLAYICI and turkce_kucuk(str(b_sonraki.deger)) == "her"
            ):
                return dugum
            islec_b = self._ilerle()
            koleksiyon = self._aralik_ifadesi()
            degil = False
            if self._eslesiyor_mu(BelirtecTuru.DEGIL):
                self._ilerle()
                degil = True
            return IcindeDugumu(dugum, koleksiyon, degil=degil, satir=islec_b.satir, sutun=islec_b.sutun)

        # 2. Doğal Türkçe son takılı içinde: "bal" kovan içinde [değil]
        if self._satirda_belirtec_var_mi(BelirtecTuru.ICINDE):
            koleksiyon_b = self._mevcut()
            koleksiyon = self._koleksiyon_ifadesi()
            if self._eslesiyor_mu(BelirtecTuru.ICINDE):
                if tek_aralikli_liste_mi(koleksiyon):
                    raise SozdizimHatasi(
                        "Köşeli parantez içindeki aralık tek öğe sayılır; sayılar o öğenin içinde kalır.",
                        satir=koleksiyon_b.satir, sutun=koleksiyon_b.sutun, dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod, ipucu="Aralıkta aramak için köşeli parantezi kaldır: x 1 .. 5 içinde",
                    )
                islec_b = self._ilerle()
                degil = False
                if self._eslesiyor_mu(BelirtecTuru.DEGIL):
                    self._ilerle()
                    degil = True
                return IcindeDugumu(dugum, koleksiyon, degil=degil, satir=islec_b.satir, sutun=islec_b.sutun)

        karsilastirmalar = (
            BelirtecTuru.ESIT,
            BelirtecTuru.ESIT_DEGIL,
            BelirtecTuru.KUCUK,
            BelirtecTuru.KUCUK_ESIT,
            BelirtecTuru.BUYUK,
            BelirtecTuru.BUYUK_ESIT
        )

        zincir = False
        while self._eslesiyor_mu(*karsilastirmalar):
            islec_b = self._ilerle()
            sag = self._aralik_ifadesi()
            dugum = IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)
            if zincir:
                # Zincirli karşılaştırma (Python'daki gibi): 'a < b < c' = 'a < b ve b < c', b bir kez hesaplanır.
                # İşaretli düğümün solu bir önceki karşılaştırmadır; onun sağ terimi bu karşılaştırmanın sol terimidir.
                dugum.zincirli = True
            zincir = True

        # Genel son-takılı 'değil': ifade değil ('!' hariç, yalnızca Türkçe kelime ve aynı satırda)
        if (
            self._eslesiyor_mu(BelirtecTuru.DEGIL)
            and self._onceki().satir == self._mevcut().satir
            and turkce_kucuk(str(self._mevcut().deger)) in ("değil", "degil")
        ):
            b_degil = self._ilerle()
            dugum = TekTerimliIslemDugumu("değil", dugum, satir=b_degil.satir, sutun=b_degil.sutun)

        return dugum

    def _aralik_ifadesi(self):
        dugum = self._ekleme()

        if (
            not self._aralik_ifadesi_engeli
            and self._eslesiyor_mu(BelirtecTuru.NOKTA_NOKTA)
            and not self._satirda_aralik_dongusu_var_mi()
        ):
            b_nokta = self._ilerle()  # '..'
            bitis = self._ekleme()
            adim = self._adim_veya_ulestirme_tuket(self._ekleme)
            if adim is None:
                adim = SayiDugumu(1, satir=b_nokta.satir, sutun=b_nokta.sutun)
            dugum = IslevCagrisiDugumu(
                DegiskenDugumu("aralık", satir=b_nokta.satir, sutun=b_nokta.sutun),
                [dugum, bitis, adim],
                satir=b_nokta.satir,
                sutun=b_nokta.sutun,
            )

        return dugum

    def _ekleme(self):
        dugum = self._carpma()

        while self._eslesiyor_mu(BelirtecTuru.ARTI, BelirtecTuru.EKSI):
            islec_b = self._ilerle()
            sag = self._carpma()
            dugum = IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)

        return dugum

    def _carpma(self):
        dugum = self._tek_terimli()

        while self._eslesiyor_mu(BelirtecTuru.CARPI, BelirtecTuru.BOLU, BelirtecTuru.TAM_BOLU, BelirtecTuru.MOD):
            islec_b = self._ilerle()
            sag = self._tek_terimli()
            dugum = IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)

        return dugum

    def _tek_terimli(self):
        if self._eslesiyor_mu(BelirtecTuru.EKSI, BelirtecTuru.ARTI):
            islec_b = self._ilerle()
            ifade = self._tek_terimli()
            return TekTerimliIslemDugumu(islec_b.deger, ifade, satir=islec_b.satir, sutun=islec_b.sutun)

        return self._us_alma()

    def _us_alma(self):
        dugum = self._cagri_ve_indeks()

        if self._eslesiyor_mu(BelirtecTuru.US):
            islec_b = self._ilerle()
            # Üs alma sağdan birleşimlidir (sağda tekrar tek_terimli/us_alma çağrılır)
            sag = self._tek_terimli()
            return IkiTerimliIslemDugumu(dugum, islec_b.deger, sag, satir=islec_b.satir, sutun=islec_b.sutun)

        return dugum

    _TEMEL_TUR_ADLARI = {
        "tam8", "tam16", "tam32", "tam64", "tam",
        "dogal8", "dogal16", "dogal32", "dogal64", "dogal",
        "bayt", "boyut", "gercek32", "gercek64", "gercek",
        "mantik", "karakter", "harf", "metin", "bolge",
    }

    def _bayt_boyutu_tur_argumani_mi(self):
        """bayt_boyutu(...) içinde bileşik veya genel tür ifadesi ('4 bayt', 'tam32 dizisi', 'kesit bayt', 'belki tam32', 'Sonuç[...]', 'Cift[bayt, doğal32]') mi başlıyor?"""
        b0 = self._mevcut()
        b1 = self._sonraki(1)
        # 1) Sabit dizi türü: SAYI + tür ('4 bayt', '4 2 bayt')
        if b0.tur == BelirtecTuru.SAYI and b1.tur in (BelirtecTuru.TANIMLAYICI, BelirtecTuru.SAYI):
            b1_low = ascii_katla(turkce_kucuk(str(b1.deger)))
            if b1_low not in ("ve", "veya", "icinde", "bossa", "olmazsa", "ise", "yoksa", "adim"):
                return True
        # 2) 'belki T' veya 'kesit T'
        if b0.tur == BelirtecTuru.TANIMLAYICI:
            b0_low = ascii_katla(turkce_kucuk(str(b0.deger)))
            if b0_low in ("belki", "kesit") and b1.tur in (BelirtecTuru.TANIMLAYICI, BelirtecTuru.SAYI):
                return True
            # 3) Yerleşik jenerik tür: 'Sonuç[...]', 'sözlük[...]', 'dizi[...]'
            if b0_low in ("sonuc", "sozluk", "dizi") and b1.tur == BelirtecTuru.SOL_KOSELI:
                return True
        # 3b) Kullanıcı genel kalıp türü: 'Kutu[tam32]', 'SikisikCift[bayt, doğal32]', 'm.Kutu[tam32]', 'Kutu[Kutu[tam32]]'
        # (Hemen ardından '(' geliyorsa kurucu çağrısı ifadesidir, tür değildir.)
        if self._ad_mi(b0) or b0.tur == BelirtecTuru.TANIMLAYICI:
            kayit_idx = self.indeks
            try:
                t_deneme = self._tur_ifadesi()
                if (
                    isinstance(t_deneme, JenerikTurDugumu)
                    and self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.VIRGUL)
                ):
                    if len(t_deneme.parametreler) >= 2:
                        return True
                    if len(t_deneme.parametreler) == 1:
                        p0 = t_deneme.parametreler[0]
                        if not isinstance(p0, TemelTurDugumu):
                            return True
                        if ascii_katla(turkce_kucuk(p0.ad)) in self._TEMEL_TUR_ADLARI:
                            return True
            except SozdizimHatasi:
                pass
            finally:
                self.indeks = kayit_idx
        # 4) Kapanış ')' öncesi son belirteç 'dizisi' ise (en az 2 belirteç): 'tam32 dizisi', 'Kutu[tam32] dizisi'
        idx = self.indeks
        derinlik = 0
        parcalar = []
        while idx < len(self.belirtecler):
            tok = self.belirtecler[idx]
            if tok.tur in (BelirtecTuru.DOSYA_SONU, BelirtecTuru.YENI_SATIR):
                break
            if tok.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU):
                derinlik += 1
            elif tok.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU):
                if derinlik == 0:
                    break
                derinlik -= 1
            elif derinlik == 0 and tok.tur == BelirtecTuru.VIRGUL:
                break
            if derinlik == 0:
                parcalar.append(tok)
            idx += 1
        if len(parcalar) >= 2:
            son = parcalar[-1]
            if son.tur == BelirtecTuru.TANIMLAYICI and ascii_katla(turkce_kucuk(str(son.deger))) == "dizisi":
                return True
        return False

    def _genel_tur_argumanlari_dene(self):
        """
        Mevcut konum '[' ise ve '[' ardından geçerli virgüllü tür listesi + ']'
        ve HEMEN ARDINDAN '(' geliyorsa tür argümanlarını (list[str]) döndürür
        ve imleci '(' üzerine bırakır. Aksi halde imleci geri alır ve None döndürür.
        """
        if not self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
            return None
        kayit_idx = self.indeks
        try:
            self._ilerle()  # '['
            if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                self.indeks = kayit_idx
                return None
            turler = []
            while True:
                t = self._tur_ifadesi()
                turler.append(t.metin())
                if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                    self._ilerle()
                    if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                        break
                else:
                    break
            if not self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                self.indeks = kayit_idx
                return None
            self._ilerle()  # ']'
            if not self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
                self.indeks = kayit_idx
                return None
            return turler
        except SozdizimHatasi:
            self.indeks = kayit_idx
            return None

    def _cagri_argumanlari_oku(self, dugum, tur_argumanlari=None):
        """'(' ... ')' çağrı argüman listesini okuyup IslevCagrisiDugumu döndürür."""
        parantez_b = self._ilerle()
        self._parantez_derinligi += 1
        eski_engel = self._aralik_ifadesi_engeli
        eski_kosul_engeli = self._kosul_ifadesi_engeli
        eski_yoksa_engeli = self._yoksa_engeli
        self._aralik_ifadesi_engeli = False
        self._kosul_ifadesi_engeli = False
        self._yoksa_engeli = False
        argumanlar = []
        adli_basladi = False
        try:
            if not self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                while True:
                    b = self._mevcut()
                    if (self._ad_mi(b) or self._sert_kelime_mi(b)) and self.indeks + 1 < len(self.belirtecler) and self.belirtecler[self.indeks + 1].tur == BelirtecTuru.IKI_NOKTA:
                        if self._sert_kelime_mi(b) and ascii_katla(turkce_kucuk(str(b.deger))) != "islev":  # eşle(l, işlev: f)
                            self._sert_kelime_hatasi(b)
                        ad_b = self._ilerle()
                        self._ilerle()  # ':'
                        deger = self._ifade()
                        argumanlar.append(AdliArgumanDugumu(ad_b.deger, deger, satir=ad_b.satir, sutun=ad_b.sutun))
                        adli_basladi = True
                    elif (self._ad_mi(b) or self._sert_kelime_mi(b)) and self.indeks + 1 < len(self.belirtecler) and self.belirtecler[self.indeks + 1].tur == BelirtecTuru.ATAMA:
                        ad_b = self._ilerle()
                        esit_b = self._ilerle()
                        deger_metni = self._adli_arguman_deger_metni_bul(esit_b)
                        raise SozdizimHatasi(
                            mesaj="Argüman listesini kapatmak için ')' bekleniyordu.",
                            satir=esit_b.satir,
                            sutun=esit_b.sutun,
                            dosya_adi=self.dosya_adi,
                            kaynak_kod=self.kaynak_kod,
                            ipucu=f"Adlı argüman 'ad: değer' biçiminde yazılır: {ad_b.deger}: {deger_metni}"
                        )
                    else:
                        if adli_basladi:
                            raise SozdizimHatasi(
                                mesaj="Adlı argümanlardan sonra konumsal argüman gelemez.",
                                satir=b.satir,
                                sutun=b.sutun,
                                dosya_adi=self.dosya_adi,
                                kaynak_kod=self.kaynak_kod,
                                ipucu="Konumsal argümanları adlı argümanlardan önce yazmalısın."
                            )
                        if (
                            isinstance(dugum, DegiskenDugumu)
                            and ascii_katla(turkce_kucuk(dugum.ad)) == "bayt_boyutu"
                            and self._bayt_boyutu_tur_argumani_mi()
                        ):
                            argumanlar.append(self._tur_ifadesi())
                        else:
                            argumanlar.append(self._ifade())

                    if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                        self._ilerle()
                        if self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                            break
                    else:
                        break
            sag_p = self._kapanis_tuket(
                BelirtecTuru.SAG_PARANTEZ,
                "Argüman listesini kapatmak için ')' bekleniyordu.",
                parantez_b, "Argümanların arasına ',' konur."
            )
        finally:
            self._parantez_derinligi -= 1
            self._aralik_ifadesi_engeli = eski_engel
            self._kosul_ifadesi_engeli = eski_kosul_engeli
            self._yoksa_engeli = eski_yoksa_engeli
        cagri_dugumu = IslevCagrisiDugumu(
            dugum,
            argumanlar,
            satir=parantez_b.satir,
            sutun=parantez_b.sutun,
            tur_argumanlari=tur_argumanlari,
        )
        return self._engelli_cagri_eki_oku(cagri_dugumu, sag_p)

    _AKIS_EKLER = ("ıp", "ip", "up", "üp", "yıp", "yip", "yup", "yüp")
    _ESKI_AKIS_EKLER = ("arak", "erek", "yarak", "yerek")  # yerine '-ıp' geldi; hedefli hata verilir
    _ZINCIR_EKLER = ("ınca", "ince", "unca", "ünce", "yınca", "yince", "yunca", "yünce", "inca", "yinca", "yunca")
    _TUM_CAGRI_SONU_EKLER = ("ma", "me") + _AKIS_EKLER + _ZINCIR_EKLER

    def _bitisik_engelli_ek_mi(self, sag_p):
        b = self._mevcut()
        return (
            b.tur == BelirtecTuru.TANIMLAYICI
            and b.deger in ("ma", "me")
            and b.satir == sag_p.satir
            and b.sutun == sag_p.sutun + 1
        )

    def _bitisik_cagri_sonu_eki(self, sag_p):
        b = self._mevcut()
        if (
            b.tur == BelirtecTuru.TANIMLAYICI
            and b.deger in self._TUM_CAGRI_SONU_EKLER
            and b.satir == sag_p.satir
            and b.sutun == sag_p.sutun + 1
        ):
            return b.deger
        return None

    def _eski_akis_eki_engeli(self, cagri_dugumu, sag_p):
        """Eski ')arak' / ')erek' / ')yarak' / ')yerek' ekine hedefli hata: çağrının adından ünlü uyumlu '-ıp' önerisi."""
        b = self._mevcut()
        if not (
            b.tur == BelirtecTuru.TANIMLAYICI
            and b.deger in self._ESKI_AKIS_EKLER
            and b.satir == sag_p.satir
            and b.sutun == sag_p.sutun + 1
        ):
            return
        hedef = cagri_dugumu.hedef
        ad = hedef.ad if isinstance(hedef, DegiskenDugumu) else hedef.nitelik if isinstance(hedef, NitelikErisimDugumu) else None
        yeni = ip_eki_onerisi(ad) if ad else None
        if yeni:
            ipucu = f"'{ad}(...){b.deger}' yerine '{ad}(...){yeni}' yaz."
        else:
            ipucu = "Çağrının adının son ünlüsüne göre ')ıp', ')ip', ')up' ya da ')üp' yaz; ad ünlüyle bitiyorsa başına 'y' gelir: 'ekle(x)yip', 'kur()up'."
        raise SozdizimHatasi(
            mesaj=f"'){b.deger}' çağrı sonu eki artık yok; yerine '-ıp' eki kullanılır (ıp/ip/up/üp, ünlüden sonra yıp/yip/yup/yüp).",
            satir=b.satir,
            sutun=b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )

    def _engelli_cagri_eki_oku(self, cagri_dugumu, sag_p):
        ek_aday = self._bitisik_cagri_sonu_eki(sag_p)
        if ek_aday is None:
            self._eski_akis_eki_engeli(cagri_dugumu, sag_p)
            return cagri_dugumu

        # 1) Yan etki / akış sürdürme eki: )ıp / )ip / )up / )üp / )yıp / )yip / )yup / )yüp
        if ek_aday in self._AKIS_EKLER:
            ek_b = self._ilerle()
            ek = ek_b.deger
            sonraki = self._mevcut()
            if (
                sonraki.tur == BelirtecTuru.SOL_PARANTEZ
                and sonraki.satir == ek_b.satir
                and sonraki.sutun == ek_b.sutun + len(ek)
            ):
                raise SozdizimHatasi(
                    mesaj=f"'){ek}' çağrı sonu eki parantezli argüman almaz; argümanları çağrının kendi parantezi içine yaz.",
                    satir=sonraki.satir,
                    sutun=sonraki.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Örnek: liste.ekle(x){ek} veya ekle(liste, x){ek}"
                )
            return AkisCagriDugumu(
                cagri=cagri_dugumu,
                ek=ek,
                satir=ek_b.satir,
                sutun=ek_b.sutun,
            )

        # 2) Boş olmayan sonucu zincirleme eki: )ınca(...) / )ince(...) / ...
        if ek_aday in self._ZINCIR_EKLER:
            ek_b = self._ilerle()
            ek = ek_b.deger
            sol_p = self._mevcut()
            if (
                sol_p.tur != BelirtecTuru.SOL_PARANTEZ
                or sol_p.satir != ek_b.satir
                or sol_p.sutun != ek_b.sutun + len(ek)
            ):
                raise SozdizimHatasi(
                    mesaj=f"'){ek}' çağrı sonu ekinden hemen sonra boşluksuz '(' ve işleyici ifadesi gelmelidir.",
                    satir=ek_b.satir,
                    sutun=ek_b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Örnek: kullanıcı_bul(id){ek}(selamla)"
                )
            self._ilerle()  # '('
            self._parantez_derinligi += 1
            eski_engel = self._aralik_ifadesi_engeli
            eski_kosul_engeli = self._kosul_ifadesi_engeli
            eski_yoksa_engeli = self._yoksa_engeli
            self._aralik_ifadesi_engeli = False
            self._kosul_ifadesi_engeli = False
            self._yoksa_engeli = False
            try:
                if self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                    kapanis = self._mevcut()
                    raise SozdizimHatasi(
                        mesaj=f"'){ek}(...)' çağrı sonu ekinde işleyici ifadesi bekleniyordu.",
                        satir=kapanis.satir,
                        sutun=kapanis.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu=f"Örnek: kullanıcı_bul(id){ek}(selamla)"
                    )
                isleyici = self._ifade()
                if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                    virgul_b = self._mevcut()
                    raise SozdizimHatasi(
                        mesaj=f"'){ek}(...)' çağrı sonu eki tek bir işleyici ifadesi alır.",
                        satir=virgul_b.satir,
                        sutun=virgul_b.sutun,
                        dosya_adi=self.dosya_adi,
                        kaynak_kod=self.kaynak_kod,
                        ipucu=f"Örnek: sayı_bul(k){ek}(x => x * 2)"
                    )
                kapanis_p = self._tuket(
                    BelirtecTuru.SAG_PARANTEZ,
                    f"'){ek}(...)' çağrı sonu ekini kapatmak için ')' bekleniyordu.",
                    f"Örnek: kullanıcı_bul(id){ek}(selamla)"
                )
            finally:
                self._parantez_derinligi -= 1
                self._aralik_ifadesi_engeli = eski_engel
                self._kosul_ifadesi_engeli = eski_kosul_engeli
                self._yoksa_engeli = eski_yoksa_engeli

            if self._bitisik_cagri_sonu_eki(kapanis_p) is not None:
                ikinci_ek = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Aynı çağrıya birden fazla çağrı sonu eki bağlanamaz.",
                    satir=ikinci_ek.satir,
                    sutun=ikinci_ek.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Zincirleme için '->' boru hattı ya da ayrı bir çağrı kullan."
                )

            return ZincirCagriDugumu(
                cagri=cagri_dugumu,
                isleyici=isleyici,
                ek=ek,
                satir=ek_b.satir,
                sutun=ek_b.sutun,
            )

        # 3) Çağrı engelleme eki: )ma(...) / )me(...)
        ek_b = self._ilerle()
        ek = ek_b.deger
        sol_p = self._mevcut()
        if (
            sol_p.tur != BelirtecTuru.SOL_PARANTEZ
            or sol_p.satir != ek_b.satir
            or sol_p.sutun != ek_b.sutun + 2
        ):
            raise SozdizimHatasi(
                mesaj="Çağrı engelleme ekinden (')ma' / ')me') hemen sonra boşluksuz '(' ve koşul gelmelidir.",
                satir=ek_b.satir,
                sutun=ek_b.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu=f"Örnek: vur(){ek}(yaş < 18)"
            )
        self._ilerle()  # '('
        self._parantez_derinligi += 1
        eski_engel = self._aralik_ifadesi_engeli
        eski_kosul_engeli = self._kosul_ifadesi_engeli
        eski_yoksa_engeli = self._yoksa_engeli
        self._aralik_ifadesi_engeli = False
        self._kosul_ifadesi_engeli = False
        self._yoksa_engeli = False
        try:
            if self._eslesiyor_mu(BelirtecTuru.SAG_PARANTEZ):
                kapanis = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Çağrı engelleme ekinde koşul ifadesi bekleniyordu.",
                    satir=kapanis.satir,
                    sutun=kapanis.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Örnek: vur(){ek}(yaş < 18)"
                )
            kosul = self._ifade()
            if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                virgul_b = self._mevcut()
                raise SozdizimHatasi(
                    mesaj="Çağrı engelleme eki tek bir koşul ifadesi alır.",
                    satir=virgul_b.satir,
                    sutun=virgul_b.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Birden fazla koşul için 'veya' / 've' kullanın: vur(){ek}(a veya b)"
                )
            kapanis_p = self._tuket(
                BelirtecTuru.SAG_PARANTEZ,
                "Çağrı engelleme koşulunu kapatmak için ')' bekleniyordu.",
                f"Örnek: vur(){ek}(yaş < 18)"
            )
        finally:
            self._parantez_derinligi -= 1
            self._aralik_ifadesi_engeli = eski_engel
            self._kosul_ifadesi_engeli = eski_kosul_engeli
            self._yoksa_engeli = eski_yoksa_engeli

        ikinci = self._bitisik_cagri_sonu_eki(kapanis_p)
        if ikinci is not None:
            ikinci_ek = self._mevcut()
            if ikinci in ("ma", "me"):
                raise SozdizimHatasi(
                    mesaj="Bir çağrıya birden fazla ')ma' / ')me' eki bağlanamaz.",
                    satir=ikinci_ek.satir,
                    sutun=ikinci_ek.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Birden çok engelleme koşulunu 'veya' ile birleştirin: vur()ma(koşul1 veya koşul2)"
                )
            raise SozdizimHatasi(
                mesaj="Aynı çağrıya birden fazla çağrı sonu eki bağlanamaz.",
                satir=ikinci_ek.satir,
                sutun=ikinci_ek.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu="Zincirleme için '->' boru hattı ya da ayrı bir çağrı kullan."
            )

        return EngelliCagriDugumu(
            cagri=cagri_dugumu,
            kosul=kosul,
            ek=ek,
            satir=ek_b.satir,
            sutun=ek_b.sutun,
        )

    def _koleksiyon_ifadesi(self):
        """'içinde'den önceki koleksiyon: '"a" s ["k"] içinde' ve '[x her x için m [0] içinde]' indekstir, yeni bir
        üyelik sorusunun listesi değil."""
        eski, self._koleksiyon_derinligi = self._koleksiyon_derinligi, self._parantez_derinligi
        try:
            return self._aralik_ifadesi()
        finally:
            self._koleksiyon_derinligi = eski

    def _uyelik_listesi_mi(self):
        """'renk ["mavi", "sarı"] içinde ise': bu '[' indeks değil, üyelik sorusunun listesidir. Kapanıştan sonraki
        'içinde' bir işlenenle sürmez; tek ifadeli '[...]' indeksle karışmasın diye önünde boşluk da aranır."""
        i, derinlik, virgul = self.indeks, 0, False
        while True:
            tur = self.belirtecler[i].tur
            if tur in (BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_SUSLU):
                derinlik += 1
            elif tur in (BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_SUSLU):
                derinlik -= 1
                if derinlik == 0:
                    break
            elif tur == BelirtecTuru.VIRGUL and derinlik == 1:
                virgul = True
            elif tur == BelirtecTuru.DOSYA_SONU:
                return False
            i += 1
        if self._tur_at(i + 1) != BelirtecTuru.ICINDE or self._koleksiyon_derinligi == self._parantez_derinligi or self._sistem_kipinde_mi():
            return False
        sonraki = self.belirtecler[i + 2]
        if sonraki.tur not in UYELIK_SONU and ascii_katla(turkce_kucuk(str(sonraki.deger))) != "olmali":
            return False
        if virgul or i == self.indeks + 1:
            return True
        b, satirlar = self._mevcut(), self.kaynak_kod.splitlines()
        return 0 < b.satir <= len(satirlar) and satirlar[b.satir - 1][b.sutun - 2:b.sutun - 1].isspace()

    def _cagri_ve_indeks(self):
        dugum = self._atom()

        while True:
            # İşlev Çağrısı: hedef(...)
            if self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
                dugum = self._cagri_argumanlari_oku(dugum)

            # Açık Tür Argümanlı Genel Çağrı: hedef[T1, T2](...) veya İndeks Erişimi / Dilimleme: hedef[...]
            # Genel türler yalnız sistem kipindedir; eğitim kipinde 'islevler[i](5)' her zaman indeks + çağrıdır
            # ('f[i](5)' de indekslemeyi sessizce atlamaz).
            elif self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
                if self._uyelik_listesi_mi():
                    return dugum
                if isinstance(dugum, (DegiskenDugumu, NitelikErisimDugumu)) and self._sistem_kipinde_mi():
                    tur_arglar = self._genel_tur_argumanlari_dene()
                    if tur_arglar is not None:
                        dugum = self._cagri_argumanlari_oku(dugum, tur_argumanlari=tur_arglar)
                        continue

                koseli_b = self._ilerle()
                self._parantez_derinligi += 1
                eski_engel = self._aralik_ifadesi_engeli
                eski_kosul_engeli = self._kosul_ifadesi_engeli
                eski_yoksa_engeli = self._yoksa_engeli
                self._kosul_ifadesi_engeli = False
                self._yoksa_engeli = False
                try:
                    # Sistem kipinde donanım ofseti: d[uzaklık: i] / d[uzaklik: i] (eğitim kipinde sıradan dilimdir)
                    b_ic = self._mevcut()
                    if (
                        self._sistem_kipinde_mi()
                        and b_ic.tur == BelirtecTuru.TANIMLAYICI
                        and ascii_katla(turkce_kucuk(str(b_ic.deger))) == "uzaklik"
                        and self._sonraki(1).tur == BelirtecTuru.IKI_NOKTA
                    ):
                        self._ilerle()  # 'uzaklık' / 'uzaklik'
                        self._ilerle()  # ':'
                        self._aralik_ifadesi_engeli = True
                        try:
                            ofset_ifade = self._ifade()
                        finally:
                            self._aralik_ifadesi_engeli = eski_engel
                        self._tuket(
                            BelirtecTuru.SAG_KOSELI,
                            "Uzaklık erişimini kapatmak için ']' bekleniyordu."
                        )
                        dugum = IndeksErisimDugumu(
                            dugum, ofset_ifade, satir=koseli_b.satir, sutun=koseli_b.sutun, uzaklik_mi=True
                        )
                        continue

                    # Python dilimi: [baş]:[bitiş][:[adım]] — yarı açık (bitiş hariç). İndeks: [ifade]
                    baslangic = None
                    if not self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.NOKTA_NOKTA):
                        self._aralik_ifadesi_engeli = True
                        try:
                            baslangic = self._ifade()
                        finally:
                            self._aralik_ifadesi_engeli = eski_engel

                    if self._eslesiyor_mu(BelirtecTuru.NOKTA_NOKTA):
                        self._eski_dilim_hatasi(koseli_b)

                    if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                        self._ilerle()
                        bitis = None
                        adim = None
                        if not self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA, BelirtecTuru.SAG_KOSELI):
                            self._aralik_ifadesi_engeli = True
                            try:
                                bitis = self._ifade()
                            finally:
                                self._aralik_ifadesi_engeli = eski_engel
                        if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                            self._ilerle()
                            if not self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                                self._aralik_ifadesi_engeli = True
                                try:
                                    adim = self._ifade()
                                finally:
                                    self._aralik_ifadesi_engeli = eski_engel
                        self._tuket(
                            BelirtecTuru.SAG_KOSELI,
                            "Dilimlemeyi kapatmak için ']' bekleniyordu.",
                            "Örnek: dizi[0:3] veya metin[:5]"
                        )
                        dugum = DilimDugumu(dugum, baslangic, bitis, adim, satir=koseli_b.satir, sutun=koseli_b.sutun)
                        continue

                    if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                        virgul_b = self._mevcut()
                        sol = self._soldaki_terim(next(i for i, x in enumerate(self.belirtecler) if x is koseli_b))[1]
                        raise SozdizimHatasi(
                            "İndeks erişimini kapatmak için ']' bekleniyordu.",
                            satir=virgul_b.satir,
                            sutun=virgul_b.sutun,
                            dosya_adi=self.dosya_adi,
                            kaynak_kod=self.kaynak_kod,
                            ipucu=(f"İşlev çağrısı parantezle yazılır: {sol}([...])" if self._islev_adi_mi(sol) else COK_BOYUT_IPUCU),
                        )

                    self._kapanis_tuket(BelirtecTuru.SAG_KOSELI, "İndeks erişimini kapatmak için ']' bekleniyordu.", koseli_b)
                    dugum = IndeksErisimDugumu(dugum, baslangic, satir=koseli_b.satir, sutun=koseli_b.sutun)
                finally:
                    self._parantez_derinligi -= 1
                    self._aralik_ifadesi_engeli = eski_engel
                    self._kosul_ifadesi_engeli = eski_kosul_engeli
                    self._yoksa_engeli = eski_yoksa_engeli

            # Nitelik / Metot Erişimi: hedef.nitelik
            elif self._eslesiyor_mu(BelirtecTuru.NOKTA):
                nokta_b = self._ilerle()
                nitelik_b = self._ad_tuket(
                    "Noktadan sonra bir özellik veya metot adı bekleniyordu.",
                    "Örnek: kovan.bal_miktarı veya kovan.bal_ekle()"
                )
                dugum = NitelikErisimDugumu(dugum, nitelik_b.deger, satir=nokta_b.satir, sutun=nokta_b.sutun)

            else:
                break

        return dugum

    def _uretici_cozme_ipucu(self):
        """Küme kurucuda '(x, y)' yok: değişkeni yalın addır."""
        if self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
            return "Küme kurucuda öğe parantezle çözülmez; öğeye ad verip indeksle: [p[0] + p[1] her p için noktalar]"
        return None

    def _uretici_degiskeni(self, ornek):
        """Küme kurucuda 'her' kelimesinden sonrası: değişken adı (ya da 'i, x' gibi iki ad) ve 'için'; (ad, ad2 | None) döner.
        ornek: ipucu; içindeki 'x' yerine yazılan ad gelir."""
        ad = self._ad_tuket("'her' kelimesinden sonra bir değişken adı bekleniyordu.", self._uretici_cozme_ipucu()).deger
        ad2 = None
        if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
            self._ilerle()
            ad2 = self._ad_tuket("Virgülden sonra ikinci değişken adı bekleniyordu.",
                                 self._uretici_cozme_ipucu() or "Örnek: [i * x her i, x için sayılar içinde]").deger
            self._ucuncu_ad_denetle()
        son_ad = ad2 or ad
        ornek = re.sub(r"\bx\b", lambda _: son_ad, ornek)
        if ad2:
            ornek = ornek.replace(f"her {ad2} için", f"her {ad}, {ad2} için")
        self._tuket(BelirtecTuru.ICIN, f"'{son_ad}' değişkeninden sonra 'için' kelimesi bekleniyordu.", f"Örnek: {ornek}")
        self._yeni_satirlari_atla()
        return ad, ad2

    def _her_mi(self):
        return self._eslesiyor_mu(BelirtecTuru.HER) or (
            self._eslesiyor_mu(BelirtecTuru.TANIMLAYICI) and turkce_kucuk(str(self._mevcut().deger)) == "her")

    def _uretici_kuyrugu(self, ilk_ifade, b, kapanis, kapanis_karakteri, kume=False):
        """Küme kurucunun ilk ifadeden sonraki kısmı; kurucu değilse None. İki gösterim:
        1. [ifade her x için koleksiyon (içinde|içinden|arası)? (eğer koşul (ise)?)?]; 'x' yerine 'i, x' de yazılır
        2. [koleksiyon (içindeki|içinden|içinde|arası) her x için (eğer koşul ise)? ifade (eğer koşul)?]
        kapanis ']' (liste) ya da '}' (küme, kume=True)."""
        ornek = "[sayılar içindeki her x için x * 10]" if not kume else "{sayılar içindeki her x için x * 10}"
        ornek_kosul = (f"[sayılar içindeki her x için eğer x > 5 ise x * 10]" if not kume
                       else "{sayılar içindeki her x için eğer x > 5 ise x * 10}")
        # 1. Matematiksel gösterim
        if self._her_mi():
            self._ilerle()  # 'her'
            degisken, degisken2 = self._uretici_degiskeni("{x * 10 her x için sayılar içinde}" if kume else "[x * 10 her x için sayılar içinde]")
            koleksiyon = self._koleksiyon_ifadesi()
            self._yeni_satirlari_atla()
            if self._eslesiyor_mu(BelirtecTuru.ICINDE, BelirtecTuru.ICINDEN, BelirtecTuru.ARASI):
                self._ilerle()
            self._yeni_satirlari_atla()
            kosul = None
            if self._eslesiyor_mu(BelirtecTuru.EGER):
                self._ilerle()
                kosul = self._ifade_kosulsuz()
                self._kosulu_dogrula(kosul)
                if self._eslesiyor_mu(BelirtecTuru.ISE):
                    self._ilerle()
            self._yeni_satirlari_atla()
            self._kapanis_tuket(
                kapanis,
                f"Küme kurucu ifadeyi kapatmak için '{kapanis_karakteri}' bekleniyordu.",
                b
            )
            return ListeUreticiDugumu(
                ilk_ifade, degisken, koleksiyon, kosul=kosul, satir=b.satir, sutun=b.sutun, kume=kume,
                degisken_adi2=degisken2
            )

        # 2. Türkçe SOV gösterimi
        if self._eslesiyor_mu(BelirtecTuru.ICINDEN, BelirtecTuru.ICINDE, BelirtecTuru.ARASI):
            self._ilerle()  # 'içindeki' / 'içinden' / 'içinde' / 'arası'
            self._yeni_satirlari_atla()
            if self._her_mi():
                self._ilerle()
            else:
                raise SozdizimHatasi(
                    mesaj=f"{self._belirtec_gosterimi(self._mevcut(), cumle_basi=True)} yerine 'her' kelimesi bekleniyordu.",
                    satir=self._mevcut().satir,
                    sutun=self._mevcut().sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu=f"Örnek: {ornek}"
                )
            degisken, degisken2 = self._uretici_degiskeni(ornek)
            kosul = None
            if self._eslesiyor_mu(BelirtecTuru.EGER):
                self._ilerle()
                kosul = self._ifade_kosulsuz()
                self._kosulu_dogrula(kosul)
                self._tuket(
                    BelirtecTuru.ISE,
                    "Küme kurucuda ön koşuldan ('eğer ...') sonra 'ise' bekleniyordu.",
                    f"Örnek: {ornek_kosul}"
                )
            self._yeni_satirlari_atla()
            uretici_ifade = self._ifade()
            self._yeni_satirlari_atla()
            sozluk_deger = None
            if kume and self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                self._ilerle()
                self._yeni_satirlari_atla()
                sozluk_deger = self._ifade()
                self._yeni_satirlari_atla()
            if kosul is None and self._eslesiyor_mu(BelirtecTuru.EGER):
                self._ilerle()
                kosul = self._ifade_kosulsuz()
                self._kosulu_dogrula(kosul)
                if self._eslesiyor_mu(BelirtecTuru.ISE):
                    self._ilerle()
            self._yeni_satirlari_atla()
            if sozluk_deger is not None:
                self._kapanis_tuket(
                    kapanis,
                    f"Sözlük kurucu ifadeyi kapatmak için '{kapanis_karakteri}' bekleniyordu.",
                    b
                )
                return SozlukUreticiDugumu(
                    uretici_ifade, sozluk_deger, degisken, ilk_ifade, kosul=kosul, satir=b.satir, sutun=b.sutun,
                    degisken_adi2=degisken2
                )
            self._kapanis_tuket(
                kapanis,
                f"Küme kurucu ifadeyi kapatmak için '{kapanis_karakteri}' bekleniyordu.",
                b
            )
            return ListeUreticiDugumu(
                uretici_ifade, degisken, ilk_ifade, kosul=kosul, satir=b.satir, sutun=b.sutun, kume=kume,
                degisken_adi2=degisken2
            )
        return None

    def _atom(self):
        b = self._mevcut()

        # Sayı
        if self._eslesiyor_mu(BelirtecTuru.SAYI):
            self._ilerle()
            return SayiDugumu(b.deger, satir=b.satir, sutun=b.sutun)

        # Metin (Doğrudan veya Biçimli {ifade})
        if self._eslesiyor_mu(BelirtecTuru.METIN):
            if "{" in b.deger:
                self._ic_tirnagi_reddet(b)
            self._ilerle()
            return self._bicimli_metin_isle(b.deger, b.satir, b.sutun, uclu_tirnak=getattr(b, "uclu_tirnak", False))

        # Mantıksal Değerler
        if self._eslesiyor_mu(BelirtecTuru.DOGRU):
            self._ilerle()
            return MantikDugumu(True, satir=b.satir, sutun=b.sutun)

        if self._eslesiyor_mu(BelirtecTuru.YANLIS):
            self._ilerle()
            return MantikDugumu(False, satir=b.satir, sutun=b.sutun)

        # Boş / Yok
        if self._eslesiyor_mu(BelirtecTuru.BOS):
            self._ilerle()
            return BosDugumu(satir=b.satir, sutun=b.sutun)

        # Arı İfadesi: arı başlat f() veya arı f()
        if self._eslesiyor_mu(BelirtecTuru.ARI) and self._sonraki_ari_cagrisi_mi():
            return self._ari_deyimi()

        # Değişken / Tanımlayıcı
        if self._ad_mi(b):
            self._ilerle()
            return DegiskenDugumu(b.deger, satir=b.satir, sutun=b.sutun)

        if self._sert_kelime_mi(b):
            self._sert_kelime_hatasi(b)

        # Liste Tanımı ([1, 2, 3]) veya Küme Kurucu (List Comprehension)
        if self._eslesiyor_mu(BelirtecTuru.SOL_KOSELI):
            self._ilerle()
            self._parantez_derinligi += 1
            eski_engel = self._aralik_ifadesi_engeli
            eski_kosul_engeli = self._kosul_ifadesi_engeli
            eski_yoksa_engeli = self._yoksa_engeli
            self._aralik_ifadesi_engeli = False
            self._kosul_ifadesi_engeli = False
            self._yoksa_engeli = False
            try:
                elemanlar = []
                self._yeni_satirlari_atla()
                if not self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                    ilk_ifade = self._ifade()
                    self._yeni_satirlari_atla()

                    uretici = self._uretici_kuyrugu(ilk_ifade, b, BelirtecTuru.SAG_KOSELI, "]")
                    if uretici is not None:
                        return uretici

                    elemanlar.append(ilk_ifade)
                    while self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                        self._ilerle()
                        self._yeni_satirlari_atla()
                        if self._eslesiyor_mu(BelirtecTuru.SAG_KOSELI):
                            break  # sondaki fazladan virgüle izin ver: [1, 2,]
                        elemanlar.append(self._ifade())
                        self._yeni_satirlari_atla()
                if [getattr(e, "ad", None) for e in elemanlar] == ["her"]:
                    self._tuket(
                        BelirtecTuru.SAG_KOSELI,
                        "Listeyi kapatmak için ']' bekleniyordu.",
                        "Küme kurucuda önce üretilecek ifade yazılır: [x * 10 her x için sayılar içinde]"
                    )
                else:
                    self._kapanis_tuket(
                        BelirtecTuru.SAG_KOSELI, "Listeyi kapatmak için ']' bekleniyordu.", b, "Öğelerin arasına ',' konur."
                    )
                return ListeDugumu(elemanlar, satir=b.satir, sutun=b.sutun)
            finally:
                self._parantez_derinligi -= 1
                self._aralik_ifadesi_engeli = eski_engel
                self._kosul_ifadesi_engeli = eski_kosul_engeli
                self._yoksa_engeli = eski_yoksa_engeli

        # Sözlük Tanımı: {"isim": "Ali", "yaş": 15}
        if self._eslesiyor_mu(BelirtecTuru.SOL_SUSLU):
            self._ilerle()
            self._parantez_derinligi += 1
            eski_engel = self._aralik_ifadesi_engeli
            eski_kosul_engeli = self._kosul_ifadesi_engeli
            eski_yoksa_engeli = self._yoksa_engeli
            self._aralik_ifadesi_engeli = False
            self._kosul_ifadesi_engeli = False
            self._yoksa_engeli = False
            try:
                ciftler = []
                kume_ogeleri = None  # {1, 2, 3}: ilk öğeden sonra ':' yerine ',' ya da '}' gelirse küme değişmezi
                self._yeni_satirlari_atla()
                if not self._eslesiyor_mu(BelirtecTuru.SAG_SUSLU):
                    while True:
                        self._yeni_satirlari_atla()
                        if self._eslesiyor_mu(BelirtecTuru.SAG_SUSLU):
                            break
                        anahtar = self._ifade()
                        if kume_ogeleri is None and not ciftler:
                            self._yeni_satirlari_atla()
                            uretici = self._uretici_kuyrugu(anahtar, b, BelirtecTuru.SAG_SUSLU, "}", kume=True)
                            if uretici is not None:
                                return uretici
                            if self._eslesiyor_mu(BelirtecTuru.VIRGUL, BelirtecTuru.SAG_SUSLU):
                                kume_ogeleri = []
                        if kume_ogeleri is not None:
                            if self._eslesiyor_mu(BelirtecTuru.IKI_NOKTA):
                                b_iki = self._mevcut()
                                raise SozdizimHatasi(
                                    mesaj="Küme değişmezinde ':' kullanılmaz.",
                                    satir=b_iki.satir, sutun=b_iki.sutun,
                                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                                    ipucu="Küme için yalnız değerleri yaz: {1, 2, 3}; sözlük için her eleman 'anahtar: değer' olmalı."
                                )
                            kume_ogeleri.append(anahtar)
                        else:
                            self._tuket(
                                BelirtecTuru.IKI_NOKTA,
                                "Sözlük elemanında anahtar ile değer arasında ':' bekleniyordu.",
                                "Örnek: {\"isim\": \"Ali\", \"yaş\": 15}"
                            )
                            deger = self._ifade()
                            self._yeni_satirlari_atla()
                            if not ciftler and self._her_mi():
                                self._ilerle()  # 'her'
                                degisken, degisken2 = self._uretici_degiskeni("{x: x * 10 her x için sayılar içinde}")
                                koleksiyon = self._koleksiyon_ifadesi()
                                self._yeni_satirlari_atla()
                                if self._eslesiyor_mu(BelirtecTuru.ICINDE, BelirtecTuru.ICINDEN, BelirtecTuru.ARASI):
                                    self._ilerle()
                                self._yeni_satirlari_atla()
                                kosul = None
                                if self._eslesiyor_mu(BelirtecTuru.EGER):
                                    self._ilerle()
                                    kosul = self._ifade_kosulsuz()
                                    self._kosulu_dogrula(kosul)
                                    if self._eslesiyor_mu(BelirtecTuru.ISE):
                                        self._ilerle()
                                self._yeni_satirlari_atla()
                                self._kapanis_tuket(
                                    BelirtecTuru.SAG_SUSLU,
                                    "Sözlük kurucu ifadeyi kapatmak için '}' bekleniyordu.",
                                    b
                                )
                                return SozlukUreticiDugumu(
                                    anahtar, deger, degisken, koleksiyon, kosul=kosul, satir=b.satir, sutun=b.sutun,
                                    degisken_adi2=degisken2
                                )
                            ciftler.append((anahtar, deger))
                        self._yeni_satirlari_atla()
                        if self._eslesiyor_mu(BelirtecTuru.VIRGUL):
                            self._ilerle()
                            self._yeni_satirlari_atla()
                            if self._eslesiyor_mu(BelirtecTuru.SAG_SUSLU):
                                break
                        else:
                            break
                self._kapanis_tuket(
                    BelirtecTuru.SAG_SUSLU,
                    "Kümeyi kapatmak için '}' bekleniyordu." if kume_ogeleri is not None
                    else "Sözlüğü kapatmak için '}' bekleniyordu.",
                    b, "Öğelerin arasına ',' konur."
                )
                if kume_ogeleri is not None:
                    return KumeDugumu(kume_ogeleri, satir=b.satir, sutun=b.sutun)
                return SozlukDugumu(ciftler, satir=b.satir, sutun=b.sutun)
            finally:
                self._parantez_derinligi -= 1
                self._aralik_ifadesi_engeli = eski_engel
                self._kosul_ifadesi_engeli = eski_kosul_engeli
                self._yoksa_engeli = eski_yoksa_engeli

        # Parantez İçi İfade: ( ... )
        if self._eslesiyor_mu(BelirtecTuru.SOL_PARANTEZ):
            self._ilerle()
            self._parantez_derinligi += 1
            eski_engel = self._aralik_ifadesi_engeli
            eski_kosul_engeli = self._kosul_ifadesi_engeli
            eski_yoksa_engeli = self._yoksa_engeli
            self._aralik_ifadesi_engeli = False
            self._kosul_ifadesi_engeli = False
            self._yoksa_engeli = False
            try:
                ifade = self._ifade()
                self._kosulu_dogrula(None)
                self._kapanis_tuket(BelirtecTuru.SAG_PARANTEZ, "İfadeyi kapatmak için ')' bekleniyordu.", b)
                return ifade
            finally:
                self._parantez_derinligi -= 1
                self._aralik_ifadesi_engeli = eski_engel
                self._kosul_ifadesi_engeli = eski_kosul_engeli
                self._yoksa_engeli = eski_yoksa_engeli

        ipucu = self._beklenmeyen_ipucu(b) or "Burada bir sayı, metin, değişken veya parantezli ifade bekleniyordu."
        raise SozdizimHatasi(
            mesaj=f"Beklenmeyen ifade veya sözcük: {self._belirtec_gosterimi(b)}",
            satir=b.satir,
            sutun=b.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )

    def _beklenmeyen_ipucu(self, b):
        """Bir değer beklenirken gelen belirteç için, başka dillerden alışılan yazımın karşılığı; yoksa None."""
        o = self._onceki()
        i = self.indeks
        bitisik = i > 0 and o.satir == b.satir and b.sutun == o.sutun + len(str(o.deger))
        if b.tur == BelirtecTuru.VIRGUL:
            return self._ondalik_virgul_ipucu(b)
        if b.tur == BelirtecTuru.BUYUK and o.tur == BelirtecTuru.KUCUK and bitisik:  # x <> 3
            return "'Eşit değil' `!=` ile yazılır."
        if b.tur == BelirtecTuru.ATAMA and o.tur in (BelirtecTuru.ESIT, BelirtecTuru.ESIT_DEGIL) and bitisik:  # x === 3
            return f"Karşılaştırma `{o.deger}` ile yazılır."
        if b.tur == BelirtecTuru.BORU and o.tur == BelirtecTuru.BORU and b.deger == o.deger == "|" and bitisik:  # a || b
            return "Koşullar `veya` ile birleştirilir: a veya b"
        if b.tur == BelirtecTuru.TAM_BOLU and (i == 0 or o.tur in (*self._SATIR_BITIRENLER, BelirtecTuru.GIRINTI)):
            return "Açıklama `#` ile yazılır: # açıklama"
        if b.tur in self._SATIR_BITIRENLER and o.tur == BelirtecTuru.ISE:  # x = 5 ise
            return "Koşul yazıyorsan karşılaştırmada `=` değil `==` kullan: x == 5 ise"
        if b.tur in self._SATIR_BITIRENLER and i >= 2 and o.tur in (BelirtecTuru.ARTI, BelirtecTuru.EKSI):  # x++
            oo = self.belirtecler[i - 2]
            if oo.tur == o.tur and oo.satir == o.satir and o.sutun == oo.sutun + 1:
                terim = self._soldaki_terim(i - 2)[1] or "x"
                return f"Bir {'artırmak' if o.tur == BelirtecTuru.ARTI else 'azaltmak'} için `{terim} {o.deger}= 1` yaz."
        return None

    @staticmethod
    def _en_dis_ek_ayraci_bul(expr_metin):
        """
        expr_metin içindeki EN DIŞ düzeydeki (parantez, köşeli parantez, süslü parantez ve tırnak içinde olmayan)
        SON ':' işaretini arar. Bu ':' işaretinden sonra yalnızca harflerden oluşan bir ek geliyorsa
        (sol_ifade, ek_adi) çiftini döndürür; aksi halde None döndürür.
        """
        tirnak = None
        kacis = False
        p_derinlik = 0   # ()
        k_derinlik = 0   # []
        s_derinlik = 0   # {}
        son_kolon = -1

        for idx, ch in enumerate(expr_metin):
            if tirnak:
                if kacis:
                    kacis = False
                elif ch == '\\':
                    kacis = True
                elif ch == tirnak:
                    tirnak = None
            else:
                if ch in ('"', "'"):
                    tirnak = ch
                elif ch == '(':
                    p_derinlik += 1
                elif ch == ')':
                    if p_derinlik > 0:
                        p_derinlik -= 1
                elif ch == '[':
                    k_derinlik += 1
                elif ch == ']':
                    if k_derinlik > 0:
                        k_derinlik -= 1
                elif ch == '{':
                    s_derinlik += 1
                elif ch == '}':
                    if s_derinlik > 0:
                        s_derinlik -= 1
                elif ch == ':':
                    if p_derinlik == 0 and k_derinlik == 0 and s_derinlik == 0:
                        son_kolon = idx

        if son_kolon != -1:
            sol = expr_metin[:son_kolon].strip()
            sag = expr_metin[son_kolon + 1:].strip()
            if sol and sag and sag.isalpha():
                return sol, sag
        return None

    _BICIM_BELIRTECI_DESENI = re.compile(
        r"^(?:[^a-zA-Z0-9_{}\s]?[<>=^])?[+\- ]?#?0?\d*[,_]?(\.\d+)?[bcdeEfFgGnosxX%]?$"
    )
    _BASAMAK_BICIM_DESENI = re.compile(r"^\.(\d+)[fFgGeE]$")

    @classmethod
    def _en_dis_bicim_belirteci_bul(cls, expr_metin):
        """Biçimli metin içinde {x:.2f} / {x:04d} / {ad:>10} gibi yabancı biçim belirtecini yakalar."""
        p_d = k_d = s_d = 0
        tirnak = None
        kacis = False
        son_kolon = -1
        for idx, ch in enumerate(expr_metin):
            if tirnak is not None:
                if kacis:
                    kacis = False
                elif ch == '\\':
                    kacis = True
                elif ch == tirnak:
                    tirnak = None
            else:
                if ch in ('"', "'"):
                    tirnak = ch
                elif ch == '(':
                    p_d += 1
                elif ch == ')':
                    if p_d > 0:
                        p_d -= 1
                elif ch == '[':
                    k_d += 1
                elif ch == ']':
                    if k_d > 0:
                        k_d -= 1
                elif ch == '{':
                    s_d += 1
                elif ch == '}':
                    if s_d > 0:
                        s_d -= 1
                elif ch == ':' and p_d == 0 and k_d == 0 and s_d == 0:
                    son_kolon = idx
        if son_kolon == -1:
            return None
        sol = expr_metin[:son_kolon].strip()
        sag_ham = expr_metin[son_kolon + 1:]
        sag = sag_ham.strip()
        if not sol or not sag or sol[0] in ('"', "'") or sag.isalpha():
            return None
        if not cls._BICIM_BELIRTECI_DESENI.fullmatch(sag):
            return None
        if sag_ham.startswith(" ") and not re.search(r"[.<>=^,%bcdeEfFgGnosxX]", sag):
            return None
        return sol, sag, son_kolon

    def _degisken_arguman_reddet(self):
        """Parametre listesinde *args / **kwargs yazımını hedefli Türkçe ipucuyla reddeder."""
        if self._mevcut().tur in (BelirtecTuru.CARPI, BelirtecTuru.US):
            y_b = self._mevcut()
            yildiz = "**" if y_b.tur == BelirtecTuru.US else "*"
            sonraki = self._sonraki(1)
            ad = str(sonraki.deger) if self._ad_mi(sonraki) else ""
            if yildiz == "*":
                ipucu = "Birden çok değer almak için dizi parametresi kullan: işlev f(değerler) ve çağırırken f([1, 2, 3]) yaz."
            else:
                ipucu = "Adlı seçenekler için sözlük parametresi kullan: işlev f(seçenekler)"
            raise SozdizimHatasi(
                mesaj=f"Petek'te değişken sayıda argüman ('{yildiz}{ad}') desteklenmiyor.",
                satir=y_b.satir, sutun=y_b.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu
            )

    def _bicimli_metin_isle(self, metin, satir, sutun, uclu_tirnak=False):
        """Metin içindeki {ifade} ve {ifade:ek} kalıplarını bulur ve BiçimliMetinDüğümü üretir."""
        if "{" not in metin and "}" not in metin:
            return MetinDugumu(self._kacislari_coz(metin), satir=satir, sutun=sutun)

        parcalar = []
        i = 0
        n = len(metin)
        mevcut_statik = ""

        while i < n:
            ch = metin[i]
            if ch in ('{', '}') and i + 1 < n and metin[i + 1] == ch:
                # {{ -> {   ve   }} -> }
                mevcut_statik += ch
                i += 2
                continue
            elif ch == '{':
                kapat = _suslu_bitisi(metin, i)
                if kapat is None:
                    mevcut_statik += ch
                    i += 1
                else:
                    expr_kod = metin[i + 1:kapat].strip()
                    if not expr_kod:
                        mevcut_statik += "{}"
                        i = kapat + 1
                    else:
                        if mevcut_statik:
                            parcalar.append(mevcut_statik)
                            mevcut_statik = ""

                        ek_bilgi = self._en_dis_ek_ayraci_bul(expr_kod)
                        ham = metin[i + 1:kapat]
                        ham_on = ham[:len(ham) - len(ham.lstrip())]
                        onceki_parca = metin[:i] + "{" + ham_on
                        if "\n" in onceki_parca:
                            ic_satir = satir + onceki_parca.count("\n")
                            bas_sutun = len(onceki_parca.rsplit("\n", 1)[-1]) + 1
                        else:
                            ic_satir = satir
                            bas_sutun = sutun + (3 if uclu_tirnak else 1) + 1 + i + len(ham_on)
                        if ek_bilgi is not None:
                            sol_ifade, ek_adi = ek_bilgi
                            hedef_kod = sol_ifade
                        else:
                            bicim_bilgi = self._en_dis_bicim_belirteci_bul(expr_kod)
                            if bicim_bilgi is not None:
                                b_sol, b_sag, b_kolon = bicim_bilgi
                                bm = self._BASAMAK_BICIM_DESENI.fullmatch(b_sag)
                                if bm:
                                    b_ipucu = f"Biçimlendirmek için biçimle({b_sol}, basamak: {bm.group(1)}) yaz."
                                else:
                                    b_ipucu = f"Biçimlendirmek için biçimle({b_sol}, basamak: 2, genişlik: 10) kullan; ':' metin içinde yalnız Türkçe ekler içindir."
                                raise SozdizimHatasi(
                                    mesaj=f"Metin içinde biçim belirteci (':{b_sag}') desteklenmiyor; ':' yalnız Türkçe ekler içindir.",
                                    satir=ic_satir, sutun=bas_sutun + b_kolon,
                                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                                    ipucu=b_ipucu
                                )
                            hedef_kod = expr_kod
                        alt_cozumleyici = SozcukCozumleyici(hedef_kod, dosya_adi=self.dosya_adi)
                        try:
                            alt_belirtecler = alt_cozumleyici.belirtecleri_al()
                        except SozcukHatasi as sh:
                            if sh.satir == 1 and sh.sutun is not None:
                                sh.sutun = bas_sutun + sh.sutun - 1
                            if sh.satir is not None:
                                sh.satir = ic_satir + sh.satir - 1
                            sh.kaynak_kod = self.kaynak_kod
                            raise
                        # Alt ifadenin konumlarını metnin kaynaktaki yerine taşı (hatalar doğru satırı göstersin)
                        for b in alt_belirtecler:
                            if b.satir == 1:
                                b.sutun = bas_sutun + b.sutun - 1
                            b.satir = ic_satir + b.satir - 1
                        alt_ayristirici = SozdizimCozumleyici(alt_belirtecler, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
                        alt_ayristirici._bicimli_metin_ici = True
                        dugum = alt_ayristirici._ifade()
                        alt_ayristirici._yeni_satirlari_atla()
                        if not alt_ayristirici._eslesiyor_mu(BelirtecTuru.DOSYA_SONU):
                            kalan = alt_ayristirici._mevcut()
                            raise SozdizimHatasi(
                                mesaj=f"Biçimli metin ifadesinde beklenmeyen belirteç: {alt_ayristirici._belirtec_gosterimi(kalan)}.",
                                satir=kalan.satir,
                                sutun=kalan.sutun,
                                dosya_adi=self.dosya_adi,
                                kaynak_kod=self.kaynak_kod,
                                ipucu="Düz süslü parantez yazmak istiyorsan '\\{' veya '{{' kullan."
                            )

                        if ek_bilgi is not None:
                            dugum = IslevCagrisiDugumu(
                                DegiskenDugumu("ek", satir=ic_satir, sutun=bas_sutun),
                                [dugum, MetinDugumu(ek_adi, satir=ic_satir, sutun=bas_sutun)],
                                satir=ic_satir,
                                sutun=bas_sutun
                            )
                        parcalar.append(dugum)
                        i = kapat + 1
            else:
                mevcut_statik += ch
                i += 1

        if mevcut_statik:
            parcalar.append(mevcut_statik)

        parcalar = [self._kacislari_coz(p) if isinstance(p, str) else p for p in parcalar]
        if not parcalar:
            return MetinDugumu("", satir=satir, sutun=sutun)
        if len(parcalar) == 1 and isinstance(parcalar[0], str):
            return MetinDugumu(parcalar[0], satir=satir, sutun=sutun)

        return BicimliMetinDugumu(parcalar, satir=satir, sutun=sutun)

    def _adli_arguman_deger_metni_bul(self, esit_b):
        """f(1, b=2) durumunda ipucu için '=' sonrasındaki değer metnini çıkarır."""
        derinlik = 0
        baslangic_idx = self.indeks
        bitis_b = None
        for i in range(baslangic_idx, len(self.belirtecler)):
            tok = self.belirtecler[i]
            if tok.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU):
                derinlik += 1
            elif tok.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU):
                if derinlik == 0:
                    bitis_b = tok
                    break
                derinlik -= 1
            elif tok.tur == BelirtecTuru.VIRGUL and derinlik == 0:
                bitis_b = tok
                break

        deger_metni = ""
        if bitis_b is not None and self.kaynak_kod:
            satirlar = self.kaynak_kod.splitlines()
            if 0 < esit_b.satir <= len(satirlar):
                kod_satiri = satirlar[esit_b.satir - 1]
                if esit_b.satir == bitis_b.satir:
                    deger_metni = kod_satiri[esit_b.sutun: bitis_b.sutun - 1].strip()

        if not deger_metni and baslangic_idx < len(self.belirtecler):
            ilk_tok = self.belirtecler[baslangic_idx]
            if ilk_tok.tur == BelirtecTuru.METIN:
                deger_metni = f'"{ilk_tok.deger}"'
            elif ilk_tok.deger is not None:
                deger_metni = str(ilk_tok.deger)
            else:
                deger_metni = "..."

        return deger_metni

    @staticmethod
    def _kacislari_coz(metin):
        """Belirteç aşamasında işaretlenen \\{ ve \\} kaçışlarını düz paranteze çevirir."""
        for parantez, yer_tutucu in KACIS_SUSLU.items():
            metin = metin.replace(yer_tutucu, parantez)
        return metin
