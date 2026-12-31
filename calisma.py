"""
Petek Programlama Dili - Çalışma Zamanı Anlamı ve İşlemleri (calisma.py)

Bu modül dilin çalışma zamanı işlem mantığını (operatörler, sıra/dilim erişimi,
döngü aralıkları, doğruluk ve tür dönüştürme) tek bir yerde toplar.
Hem yorumlayıcı (yorumlayici.py) hem de Petek -> Python çevirici bu modülü kullanır.
AST düğümlerine bağımlı DEĞİLDİR, yalnızca saf değerler üzerinde çalışır.
"""

import os
import sys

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

import bisect
import itertools
import operator
import time
import threading
import weakref
import queue
import math
import struct
import types
import difflib
import inspect
import re
from decimal import Decimal, Context, ROUND_HALF_UP, InvalidOperation, DivisionByZero, Overflow as DecimalOverflow
from fractions import Fraction
from petek.hata import CalismaZamaniHatasi, TasmaHatasi, IndeksHatasi, AnahtarHatasi, en_yakin_oner, en_yakin_aday, oneri_cumlesi, turkce_kok_adaylari, INGILIZCE_SOZLUK, INGILIZCE_CAGRILAR, istisna_turkce, renkli_mi, boya
from petek.belirtec import turkce_kucuk, ascii_katla
from petek.ayristirici import genis_c_yigini


# ---------------------------------------------------------------------------
# Ekrana yazma
# ---------------------------------------------------------------------------

# Ekrana (sys.stdout) yazan bütün yerleşikler ekrana_yaz'ı kullanır ve yazacaklarını tek parça verir; tek write
# çağrısının yazdığı satır, aynı anda yazan arıların satırlarıyla karışmaz. Python 3.13'ten eski sürümlerde bu
# yetmez: TextIOWrapper.write iş parçacıkları arasında güvenli değildir, iç tampon boşaltılırken araya giren
# yazma kaybolur ve sonraki boşaltmada çıktıya başlatılmamış baytlar karışır (CPython gh-118138, gh-119506;
# 3.11 ve 3.12'ye sonraki ara sürümlerde taşındı; boruya yazarken 3.10'da görüldü). O sürümlerde yazmalar
# ortak bir kilitle sıraya girer; 3.13 ve sonrasında kilit alınmaz (yazma başına ek yük olmasın).
_EKRAN_KILIDI = threading.Lock()
_EKRAN_KILIDI_GEREKLI = sys.version_info < (3, 13)


def ekrana_yaz(metin):
    """Metni ekrana tek parça yazar."""
    if _EKRAN_KILIDI_GEREKLI:
        with _EKRAN_KILIDI:
            sys.stdout.write(metin)
    else:
        sys.stdout.write(metin)


def hataya_yaz(metin):
    """Metni standart hataya (sys.stderr) tek parça yazar."""
    if _EKRAN_KILIDI_GEREKLI:
        with _EKRAN_KILIDI:
            sys.stderr.write(metin)
    else:
        sys.stderr.write(metin)


# ---------------------------------------------------------------------------
# Modül Nesnesi ve Kovan Tablosu (program başına tek yükleme)
# ---------------------------------------------------------------------------

_MODUL_YOK = object()
_CEVIRICI_IC_ADLAR = frozenset({
    "__builtins__", "_p", "_c", "__name__", "__file__", "__doc__",
    "_p_YOK", "_p_yakala_araliklari",
})


class ModulNesnesi(dict):
    """'kullan ... olarak' veya dahili kovanlarla yüklenen modüllerin canlı ad alanı nesnesi.

    depo verildiğinde kovanın gerçek ortam sözlüğünü canlı olarak yansıtır:
    okuma güncel değeri verir, yazma kovanın değişkenini değiştirir ve sabitleri korur.
    """
    def __init__(self, baslangic=None, *, depo=None, sabitler=None, yerlesikler=None,
                 ad_cevir=None, anahtar_cevir=None, kayit=None, tablo=None):
        super().__init__()
        if baslangic is not None and depo is None:
            super().update(baslangic)
        self._depo = depo
        self._sabitler = sabitler
        self._yerlesikler = yerlesikler if yerlesikler is not None else {}
        self._ad_cevir = ad_cevir
        self._anahtar_cevir = anahtar_cevir
        self._kayit = kayit
        self._tablo = tablo

    def bagla(self, depo, sabitler, yerlesikler, ad_cevir=None, anahtar_cevir=None):
        """Canlı modül nesnesini kovanın çalışma ortamına bağlar (kovan gövdesi çalışmadan önce)."""
        self._depo = depo
        self._sabitler = sabitler
        self._yerlesikler = yerlesikler if yerlesikler is not None else {}
        self._ad_cevir = ad_cevir
        self._anahtar_cevir = anahtar_cevir
        return self

    def _var_mi_ve_al(self, ad):
        if self._depo is None:
            if dict.__contains__(self, ad):
                return True, dict.__getitem__(self, ad)
            return False, None
        k = ad if self._ad_cevir is None else self._ad_cevir(ad)
        v = self._depo.get(k, _MODUL_YOK)
        if v is _MODUL_YOK:
            return False, None
        if ad in self._yerlesikler and self._yerlesikler[ad] is v:
            return False, None
        return True, v

    def _gorunen_sozluk(self):
        if self._depo is None:
            return dict(super().items())
        yerlesikler = self._yerlesikler
        if self._ad_cevir is None:
            return {
                k: v for k, v in list(self._depo.items())
                if k not in yerlesikler or yerlesikler[k] is not v
            }
        anahtar_cevir = self._anahtar_cevir
        sonuc = {}
        for k, v in list(self._depo.items()):
            if k in _CEVIRICI_IC_ADLAR:
                continue
            if k.startswith("_"):
                if k.startswith(("_pvar_", "_pkesme_")):
                    ad = anahtar_cevir(k)
                    if ad not in yerlesikler or yerlesikler[ad] is not v:
                        sonuc[ad] = v
                continue
            if k not in yerlesikler or yerlesikler[k] is not v:
                sonuc[k] = v
        return sonuc

    def uye_oku(self, ad):
        var, deger = self._var_mi_ve_al(ad)
        if var:
            return deger
        if self._kayit is not None and self._kayit.durum == "yukleniyor":
            yigin = self._tablo._etkin_yigin() if self._tablo is not None else []
            gy = self._kayit.gercek_yol
            if gy in yigin:
                bas = len(yigin) - 1 - yigin[::-1].index(gy)
                zincir = [os.path.basename(y) for y in [*yigin[bas:], gy]]
            else:
                zincir = [self._kayit.dosya_kisa, self._kayit.dosya_kisa]
            hata = CalismaZamaniHatasi(
                f"'{ad}' henüz tanımlanmadı: '{self._kayit.dosya_kisa}' hâlâ yükleniyor.",
                ipucu=f"{' → '.join(zincir)} birbirini yüklüyor. Ortak tanımları ayrı bir dosyaya al ya da kullanımı bir işlevin içine taşı.",
            )
            hata.yukleniyor_hatasi = True
            raise hata
        raise CalismaZamaniHatasi(f"Modülde '{ad}' ögesi bulunamadı.", ipucu=modul_ogesi_onerisi(ad, self.keys()))

    def uye_yaz(self, ad, deger):
        if self._depo is None:
            dict.__setitem__(self, ad, deger)
            return deger
        if self._sabitler is not None and ad in self._sabitler:
            raise CalismaZamaniHatasi(
                f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                ipucu=SABIT_IPUCU,
            )
        k = ad if self._ad_cevir is None else self._ad_cevir(ad)
        self._depo[k] = deger
        return deger

    def __contains__(self, ad):
        if self._depo is None:
            return dict.__contains__(self, ad)
        return isinstance(ad, str) and self._var_mi_ve_al(ad)[0]

    def __getitem__(self, ad):
        if self._depo is None:
            return dict.__getitem__(self, ad)
        if isinstance(ad, str):
            var, v = self._var_mi_ve_al(ad)
            if var:
                return v
        raise KeyError(ad)

    def __setitem__(self, ad, deger):
        self.uye_yaz(ad, deger)

    def get(self, ad, default=None):
        if self._depo is None:
            return dict.get(self, ad, default)
        if isinstance(ad, str):
            var, v = self._var_mi_ve_al(ad)
            if var:
                return v
        return default

    def keys(self):
        return dict.keys(self) if self._depo is None else self._gorunen_sozluk().keys()

    def values(self):
        return dict.values(self) if self._depo is None else self._gorunen_sozluk().values()

    def items(self):
        return dict.items(self) if self._depo is None else self._gorunen_sozluk().items()

    def __iter__(self):
        return dict.__iter__(self) if self._depo is None else iter(self._gorunen_sozluk())

    def __len__(self):
        return dict.__len__(self) if self._depo is None else len(self._gorunen_sozluk())

    def __bool__(self):
        return len(self) > 0

    def __eq__(self, other):
        if self is other:
            return True
        if self._depo is not None:
            if isinstance(other, ModulNesnesi):
                if other._depo is not None:
                    return self._depo is other._depo
                return self._gorunen_sozluk() == dict(other)
            if isinstance(other, dict):
                return self._gorunen_sozluk() == other
            return False
        return super().__eq__(other)


class Kume:
    """Petek kümesi (karar: 2026-12-05): matematikteki küme. Elemanlar sözlük anahtarı gibi değişmez değerlerdir
    (sayı, metin, mantık, boş); aynı eleman bir kez bulunur. Ekleme sırası korunur, böylece yazdırma ve yineleme
    bütün motorlarda aynıdır; eşitlik sıradan bağımsızdır. Yazdırma: {1, 2, 3}, boş küme: küme()."""
    __slots__ = ("ogeler",)
    __hash__ = None  # değişebilir: küme elemanı ya da sözlük anahtarı olamaz

    def __init__(self, ogeler=()):
        self.ogeler = {}
        for x in ogeler:
            self.ekle(x)

    def ekle(self, x):
        try:
            self.ogeler[x] = None
        except TypeError:
            raise CalismaZamaniHatasi(
                f"Kümeye {turkce_tur_adi(x)} türünde eleman eklenemez.",
                ipucu="Küme elemanları sayı, metin, mantık ya da boş gibi değişmez değerler olmalıdır."
            ) from None

    def var_mi(self, x):
        try:
            return x in self.ogeler
        except TypeError:
            raise CalismaZamaniHatasi(
                f"Kümede {turkce_tur_adi(x)} türünde eleman aranamaz.",
                ipucu="Küme elemanları sayı, metin, mantık ya da boş gibi değişmez değerler olmalıdır."
            ) from None

    def __iter__(self):
        return iter(list(self.ogeler))  # anlık görüntü: döngüde ekleme/çıkarma yinelemeyi bozmaz

    def __len__(self):
        return len(self.ogeler)

    def __eq__(self, other):
        if not isinstance(other, Kume):
            return NotImplemented
        return len(self.ogeler) == len(other.ogeler) and all(x in other.ogeler for x in self.ogeler)


KUME_ISLEM_IPUCU = "Kümelerde birleşim(A, B), kesişim(A, B) ve fark(A, B) kullanılır."


class SistemModulNesnesi(ModulNesnesi):
    """Sistem kipinde 'kullan ... olarak m' ile yüklenen yalıtılmış modül ad alanı nesnesi."""
    def __init__(self, kisa_ad, ortam, acik_adlar, gizli_adlar=None, sabit_adlar=None):
        super().__init__()
        self.kisa_ad = kisa_ad
        self.ortam = ortam
        self.acik_adlar = set(acik_adlar)
        self.gizli_adlar = set(gizli_adlar or ())
        self.sabit_adlar = set(sabit_adlar or ())

    def uye_oku(self, ad, satir=None, sutun=None, dosya_adi="<kod>", kaynak_kod=""):
        if ad in self.acik_adlar and ad in self.ortam.degerler:
            return self.ortam.degerler[ad]
        if ad in self.gizli_adlar:
            raise CalismaZamaniHatasi(
                f"'{self.kisa_ad}' modülündeki '{ad}' dışa açık değil; modülde 'açık' ile işaretlemelisin.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            )
        raise CalismaZamaniHatasi(
            f"'{self.kisa_ad}' modülünde '{ad}' adında bir tanım yok.",
            satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        )

    def uye_yaz(self, ad, deger, satir=None, sutun=None, dosya_adi="<kod>", kaynak_kod=""):
        if ad in self.gizli_adlar:
            raise CalismaZamaniHatasi(
                f"'{self.kisa_ad}' modülündeki '{ad}' dışa açık değil; modülde 'açık' ile işaretlemelisin.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            )
        if ad not in self.acik_adlar:
            raise CalismaZamaniHatasi(
                f"'{self.kisa_ad}' modülünde '{ad}' adında bir tanım yok.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            )
        if ad in self.sabit_adlar:
            raise CalismaZamaniHatasi(
                f"'{self.kisa_ad}.{ad}' bir sabittir, değeri değiştirilemez.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            )
        self.ortam.degerler[ad] = deger
        return deger

    def nitelik_getir(self, ad):
        return self.uye_oku(ad)

    def nitelik_ata(self, ad, deger):
        return self.uye_yaz(ad, deger)


def sistem_anahtar_hatasi(anahtar, satir=None, sutun=None, dosya_adi="<kod>", kaynak_kod=""):
    """Sistem kipinde sözlükte bulunmayan anahtar için standart AnahtarHatasi tuzağı üretir."""
    k_str = deger_metinlestir_sistem(anahtar)
    return AnahtarHatasi(
        f"'{k_str}' anahtarı sözlükte bulunamadı.",
        satir=satir if satir else None,
        sutun=sutun if sutun else None,
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        ipucu="Önce 'k s içinde' veya 's.al(k)' ile denetleyebilirsin.",
    )


class SistemSonuc:
    """Sonuç[T, H] hata kanalı değeri: başarılı bir değer (T) ya da hata değeri (H) taşır."""
    __slots__ = ("basarili", "deger", "hata")

    def __init__(self, basarili, deger=None, hata=None):
        self.basarili = bool(basarili)
        self.deger = deger
        self.hata = hata

    def __eq__(self, other):
        if isinstance(other, SistemSonuc):
            return (
                self.basarili == other.basarili
                and self.deger == other.deger
                and self.hata == other.hata
            )
        return False

    def __repr__(self):
        if self.basarili:
            return f"Tamam({deger_metinlestir_sistem(self.deger)})"
        return f"Hata({deger_metinlestir_sistem(self.hata)})"


class SistemBolge:
    """Sistem kipinde 'Bölge' (arena / bölge bellek ayırıcısı) çalışma zamanı temsili."""
    __slots__ = ("aktif", "kullanilan_bayt")

    def __init__(self):
        self.aktif = True
        self.kullanilan_bayt = 0

    def ekle_bayt(self, bayt):
        if self.aktif and bayt > 0:
            self.kullanilan_bayt += int(bayt)

    def sifirla(self):
        self.kullanilan_bayt = 0

    def kullanilan(self):
        return self.kullanilan_bayt if self.aktif else 0

    def aktif_mi(self):
        return self.aktif

    def kapat(self):
        self.kullanilan_bayt = 0
        self.aktif = False

    def __repr__(self):
        durum = "açık" if self.aktif else "kapalı"
        return f"Bölge({durum}, kullanılan={self.kullanilan_bayt})"


_SKALER_BAYT_HIZA = {
    "tam8": (1, 1),
    "doğal8": (1, 1),
    "dogal8": (1, 1),
    "bayt": (1, 1),
    "mantık": (1, 1),
    "mantik": (1, 1),
    "tam16": (2, 2),
    "doğal16": (2, 2),
    "dogal16": (2, 2),
    "tam32": (4, 4),
    "doğal32": (4, 4),
    "dogal32": (4, 4),
    "gerçek32": (4, 4),
    "gercek32": (4, 4),
    "karakter": (4, 4),
    "harf": (4, 4),
    "tam64": (8, 8),
    "tam": (8, 8),
    "doğal64": (8, 8),
    "dogal64": (8, 8),
    "doğal": (8, 8),
    "dogal": (8, 8),
    "gerçek64": (8, 8),
    "gercek64": (8, 8),
    "gerçek": (8, 8),
    "gercek": (8, 8),
    "boyut": (8, 8),
}


def _kalip_alanlarini_coz(kalip_obj):
    """KalipSembolu, KalipTanimDugumu veya (alanlar, sikisik) demetinden (alanlar, sikisik) çıkarır."""
    if kalip_obj is None:
        return None, False
    if isinstance(kalip_obj, tuple) and len(kalip_obj) == 2:
        return list(kalip_obj[0]), bool(kalip_obj[1])
    sikisik = bool(getattr(kalip_obj, "sikisik", False))
    alanlar_raw = getattr(kalip_obj, "alanlar", None)
    if isinstance(alanlar_raw, dict):
        return [(ad, tur) for ad, tur in alanlar_raw.items()], sikisik
    if isinstance(alanlar_raw, (list, tuple)):
        sonuc = []
        for a in alanlar_raw:
            if isinstance(a, tuple) and len(a) >= 2:
                sonuc.append((a[0], a[1]))
            else:
                a_ad = getattr(a, "ad", "")
                t_obj = getattr(a, "tur", None)
                if t_obj is None:
                    t_obj = getattr(a, "tur_ek_bilgisi", None)
                if getattr(a, "statik_tur", None) and a.statik_tur not in ("herhangi", "hata"):
                    a_tur = a.statik_tur
                elif t_obj is not None and hasattr(t_obj, "metin"):
                    a_tur = t_obj.metin()
                elif getattr(getattr(a, "deger", None), "statik_tur", None):
                    a_tur = a.deger.statik_tur
                else:
                    a_tur = "tam64"
                sonuc.append((a_ad, a_tur))
        return sonuc, sikisik
    return None, sikisik


def _norm_duzen_turu(tur_str):
    """Bayt düzeni hesabı için tür adını sadeleştirir."""
    if not isinstance(tur_str, str):
        return ""
    s = tur_str.strip()
    if not s:
        return ""
    low = ascii_katla(turkce_kucuk(s))
    if low == "bolge":
        return "Bölge"
    if low in ("metin",):
        return "metin"
    if low in _SKALER_BAYT_HIZA:
        return low
    if low.startswith("kesit "):
        return "kesit " + s[6:].strip()
    if low.startswith("belki "):
        return "belki " + s[6:].strip()
    if low.endswith(" dizisi"):
        return s[:-7].strip() + " dizisi"
    if low.startswith("dizi[") and s.endswith("]"):
        return s[s.index("[") + 1:-1].strip() + " dizisi"
    return s


def kalip_duzeni_hesapla(alanlar, sikisik=False, kaliplar=None, _ziyaret=None):
    """
    Kalıp alanlarının bellek düzenini System V x86-64 / C11 doğal hizalamasına
    (sikisik=False) veya sıfır dolgulu sıkışık düzene (sikisik=True) göre hesaplar.
    Dönüş: (toplam_boyut, hizalamasi, [(alan_adi, alan_turu, ofset, boyut), ...])
    """
    ofset = 0
    maks_hiza = 1
    yerlesim = []
    for alan_adi, alan_tur in alanlar:
        boy, hiza = tur_bayt_boyutu_ve_hizalamasi(alan_tur, kaliplar=kaliplar, _ziyaret=_ziyaret)
        if not sikisik and hiza > 1:
            ofset = ((ofset + hiza - 1) // hiza) * hiza
            if hiza > maks_hiza:
                maks_hiza = hiza
        yerlesim.append((alan_adi, alan_tur, ofset, boy))
        ofset += boy
    if sikisik:
        return ofset, 1, yerlesim
    toplam = ((ofset + maks_hiza - 1) // maks_hiza) * maks_hiza if ofset > 0 else 0
    return toplam, maks_hiza, yerlesim


def tur_bayt_boyutu_ve_hizalamasi(tur, kaliplar=None, _ziyaret=None):
    """
    Üç motorun (SistemYorumlayici, C11, x86-64 ASM) tek kaynağı olarak
    herhangi bir sistem kipi türünün (bayt_boyutu, hizalama) çiftini döndürür.
    """
    if _ziyaret is None:
        _ziyaret = set()
    s = _norm_duzen_turu(tur)
    if not s:
        return (8, 8)
    if s in _SKALER_BAYT_HIZA:
        return _SKALER_BAYT_HIZA[s]
    if s == "metin" or s.startswith("kesit "):
        return (16, 8)
    if s.endswith(" dizisi"):
        return (24, 8)
    if sozluk_turlerini_ayir(s) is not None:
        return (48, 8)
    if s == "Bölge":
        return (32, 8)
    if s.startswith("belki "):
        alt = s[6:].strip()
        toplam, hiza, _ = kalip_duzeni_hesapla(
            [("var_mi", "mantık"), ("deger", alt)],
            sikisik=False,
            kaliplar=kaliplar,
            _ziyaret=_ziyaret,
        )
        return (toplam, hiza)
    sp = sonuc_turlerini_ayir(s)
    if sp is not None:
        t_tur, h_tur = sp
        toplam, hiza, _ = kalip_duzeni_hesapla(
            [("basarili", "mantık"), ("deger", t_tur), ("hata", h_tur)],
            sikisik=False,
            kaliplar=kaliplar,
            _ziyaret=_ziyaret,
        )
        return (toplam, hiza)
    m_arr = re.match(r"^(\d+)\s+(.+)$", s)
    if m_arr:
        n = int(m_arr.group(1))
        elem_tur = m_arr.group(2).strip()
        eb, eh = tur_bayt_boyutu_ve_hizalamasi(elem_tur, kaliplar=kaliplar, _ziyaret=_ziyaret)
        return (n * eb, eh)
    if kaliplar and s in kaliplar and s not in _ziyaret:
        alanlar, sikisik = _kalip_alanlarini_coz(kaliplar[s])
        if alanlar is not None:
            yeni_ziyaret = _ziyaret | {s}
            toplam, hiza, _ = kalip_duzeni_hesapla(
                alanlar, sikisik=sikisik, kaliplar=kaliplar, _ziyaret=yeni_ziyaret
            )
            return (toplam, hiza)
    return (8, 8)


def sonuc_turlerini_ayir(tur_str):
    """'Sonuç[T, H]' veya 'Sonuc[T, H]' biçimindeki türü (T, H) ikilisine ayırır; değilse None döner."""
    if not isinstance(tur_str, str):
        return None
    s = tur_str.strip()
    low = ascii_katla(turkce_kucuk(s))
    if not (low.startswith("sonuc[") and s.endswith("]")):
        return None
    ic = s[s.index("[") + 1:-1]
    parcalar = []
    derinlik = 0
    bas = 0
    for i, ch in enumerate(ic):
        if ch in "[({":
            derinlik += 1
        elif ch in "])}":
            derinlik -= 1
        elif ch == "," and derinlik == 0:
            parcalar.append(ic[bas:i].strip())
            bas = i + 1
    parcalar.append(ic[bas:].strip())
    if len(parcalar) != 2 or not parcalar[0] or not parcalar[1]:
        return None
    return parcalar[0], parcalar[1]


def sozluk_turlerini_ayir(tur_str):
    """'sözlük[A, D]' veya 'sozluk[A, D]' biçimindeki türü (A, D) ikilisine ayırır; değilse None döner."""
    if not isinstance(tur_str, str):
        return None
    s = tur_str.strip()
    low = ascii_katla(turkce_kucuk(s))
    if not (low.startswith("sozluk[") and s.endswith("]")):
        return None
    ic = s[s.index("[") + 1:-1]
    parcalar = []
    derinlik = 0
    bas = 0
    for i, ch in enumerate(ic):
        if ch in "[({":
            derinlik += 1
        elif ch in "])}":
            derinlik -= 1
        elif ch == "," and derinlik == 0:
            parcalar.append(ic[bas:i].strip())
            bas = i + 1
    parcalar.append(ic[bas:].strip())
    if len(parcalar) != 2 or not parcalar[0] or not parcalar[1]:
        return None
    return parcalar[0], parcalar[1]


# ---------------------------------------------------------------------------
# Türkçe Alfabe ve Sıralama
# ---------------------------------------------------------------------------

TURKCE_ALFABE = "abcçdefgğhıijklmnoöpqrsştuüvwxyz"
_ALFABE_SIRASI = {harf: sira for sira, harf in enumerate(TURKCE_ALFABE)}
_SAPKALI_HARFLER = {"â": "a", "î": "i", "û": "u"}

_ASCII_SIRA_TABLOSU = tuple(
    (1, _ALFABE_SIRASI["ı" if chr(i) == "I" else chr(i).lower()])
    if ("ı" if chr(i) == "I" else chr(i).lower()) in _ALFABE_SIRASI
    else (0, ord("ı" if chr(i) == "I" else chr(i).lower()))
    for i in range(128)
)


def turkce_sira_anahtari(metin):
    """Metinleri Türkçe alfabe sırasıyla karşılaştırmak için anahtar üretir (c < ç < d, ı < i, o < ö)."""
    if metin.isascii():
        return (tuple(_ASCII_SIRA_TABLOSU[ord(c)] for c in metin), metin)
    birincil = []
    for harf in turkce_kucuk(metin):
        harf = _SAPKALI_HARFLER.get(harf, harf)
        if harf in _ALFABE_SIRASI:
            birincil.append((1, _ALFABE_SIRASI[harf]))
        else:
            birincil.append((2 if harf.isalpha() else 0, ord(harf)))
    return (tuple(birincil), metin)


def sira_anahtari(deger):
    """Sıralama anahtarı: metin Türkçe sıra anahtarına, dizinin öğeleri kendi sıra anahtarlarına çevrilir."""
    if isinstance(deger, str):
        return turkce_sira_anahtari(deger)
    if isinstance(deger, list):
        return [sira_anahtari(x) for x in deger]
    return deger


# ---------------------------------------------------------------------------
# Birbirini gösteren yapılar (graf, üst bağlantılı ağaç, çift bağlı liste)
# ---------------------------------------------------------------------------

# Dizi, sözlük ve nesne, içindekilere bakılarak karşılaştırılır ve yazdırılır. Yapılar birbirini gösteriyorsa bu özyineleme
# bitmez. Böyle bir yapıya ilk kez rastlanınca (özyineleme sınırı dolunca) _dongulu_yapi açılır ve yapılar bundan sonra
# yapisal_esit ile _DonguluYazici'dan geçer. Sonuçlar aynıdır; anahtar yalnız hız içindir (döngüsüz yapıda Python'un kendi
# karşılaştırması daha hızlıdır).
_dongulu_yapi = False
_YAPI_TURLERI = {list, dict}  # OrnekTabani kendi alt sınıflarını ekler
TEMEL_TURLER = frozenset({str, int, Decimal, bool, type(None)})


def _dongulu_yapiyi_ac():
    global _dongulu_yapi
    _dongulu_yapi = True


class OrnekTabani:
    """Kalıp örneklerinin (yorumlayıcıda OrnekNesnesi, --hızlı'da _p_OrnekNesnesi) ortak yanı: alan alan eşitlik, yazdırma."""

    def __init_subclass__(cls):
        if cls.__eq__ is OrnekTabani.__eq__:  # sistem kipindeki örneğin eşitliği kimliktir
            _YAPI_TURLERI.add(cls)

    def __eq__(self, other):
        if self is other:
            return True
        if type(other) is not type(self) or self.kalip is not other.kalip:
            return False
        return yapisal_esit(self, other) if _dongulu_yapi else self.nitelikler == other.nitelikler

    def __repr__(self):
        return metne(self)

    def kalip_adi(self):
        return getattr(self.kalip, "gorunen_ad", None) or self.kalip.ad


def yapi_mi(deger):
    """Dizi, sözlük ya da kalıp örneği mi? (Yalnız bunlar içindekilere bakılarak karşılaştırılır, döngü oluşturabilir.)"""
    return type(deger) in _YAPI_TURLERI


def esit_mi(sol, sag):
    """Dilin '==' işleci."""
    if not _dongulu_yapi or type(sol) not in _YAPI_TURLERI:
        try:
            return sol == sag
        except RecursionError:
            _dongulu_yapiyi_ac()
    return yapisal_esit(sol, sag)


def yapisal_esit(sol, sag):
    """İki yapı eşit mi? Her çift bir kez karşılaştırılır: yeniden karşılaşılan çift, bir fark bulunmadıkça eşittir. Özyineleme
    yoktur; birbirini gösteren ve çok derin yapılar da karşılaştırılır."""
    bekleyen, gorulen = [(sol, sag)], set()
    while bekleyen:
        a, b = bekleyen.pop()
        cift = (id(a), id(b))
        if a is b or cift in gorulen:
            continue
        gorulen.add(cift)
        tur = type(a)
        if tur not in _YAPI_TURLERI:
            if a != b:
                return False
            continue
        if type(b) is not tur:
            return False
        if tur is not list and tur is not dict:
            if a.kalip is not b.kalip:
                return False
            a, b = a.nitelikler, b.nitelikler
        if len(a) != len(b):
            return False
        if tur is list:
            ciftler = zip(a, b)
        else:
            if a.keys() != b.keys():
                return False
            ciftler = ((v, b[k]) for k, v in a.items())
        for x, y in ciftler:
            if type(x) in _YAPI_TURLERI:
                bekleyen.append((x, y))
            elif x is not y and x != y:
                return False
    return True


def dizide_bul(dizi, aranan, baslangic=0):
    """Öğenin dizideki ilk sırası (başlangıçtan sonra); yoksa None."""
    if type(aranan) in TEMEL_TURLER:
        try:
            return dizi.index(aranan, baslangic)
        except ValueError:
            return None
    if not _dongulu_yapi:  # list.index bulamadığı değeri iletisi için metne çevirir: büyük yapıda yavaştır
        try:
            return operator.indexOf(itertools.islice(dizi, baslangic, None) if baslangic else dizi, aranan) + baslangic
        except ValueError:
            return None
        except RecursionError:
            _dongulu_yapiyi_ac()
    for i in range(baslangic, len(dizi)):
        if yapisal_esit(dizi[i], aranan):
            return i
    return None


def _ilk_fark(sol, sag):
    """İki dizinin baştan ilk farklı öğe çifti (ikisi de dizi ise onların içindeki); fark yoksa uzunlukları."""
    derinlik = 0
    while isinstance(sol, list) and isinstance(sag, list):
        derinlik += 1
        if derinlik > 200:  # fark, kendini içeren dizinin döngüsünde olabilir
            raise RecursionError
        i, n = 0, 16
        while (x := sol[i:i + n]) == (y := sag[i:i + n]) and x:  # eşit parçalar Python'un kendi hızında geçilir
            i += n
            n = min(2 * n, 4096)
        for a, b in zip(x, y):
            if a is not b and a != b:
                sol, sag = a, b
                break
        else:
            return len(sol), len(sag)
    return sol, sag


def _ilk_fark_dongulu(sol, sag):
    """_ilk_fark'ın kendini içeren ve çok derin dizilerdeki yolu: her çift bir kez incelenir."""
    gorulen = {(id(sol), id(sag))}
    bekleyen = [(sol, sag, iter(zip(sol, sag)))]
    while bekleyen:
        x, y, ciftler = bekleyen[-1]
        for a, b in ciftler:
            if type(a) is list and type(b) is list:
                cift = (id(a), id(b))
                if a is not b and cift not in gorulen:
                    gorulen.add(cift)
                    bekleyen.append((a, b, iter(zip(a, b))))
                    break
            elif not esit_mi(a, b):
                return a, b
        else:
            if len(x) != len(y):
                return len(x), len(y)
            bekleyen.pop()
    return len(sol), len(sag)


def sira_cifti(sol, sag):
    """sol ile sag'ın sırasını belirleyen çift: dizilerde baştan ilk farklı öğe çifti (ikisi de dizi ise onların içindeki),
    fark yoksa uzunluklar; iki metin Türkçe sıra anahtarına çevrilir. Öğeler gerektikçe okunur: uzun dizi bütünüyle
    çevrilmez, kendini içeren dizi de karşılaştırılır."""
    if isinstance(sol, list) and isinstance(sag, list):
        ilk_fark = _ilk_fark_dongulu if _dongulu_yapi else _ilk_fark
        try:
            sol, sag = ilk_fark(sol, sag)
        except RecursionError:
            _dongulu_yapiyi_ac()
            sol, sag = _ilk_fark_dongulu(sol, sag)
    if isinstance(sol, str) and isinstance(sag, str):
        return turkce_sira_anahtari(sol), turkce_sira_anahtari(sag)
    return sol, sag


class SiraCifti:
    """Kendini içeren dizinin sıralama anahtarı (sira_anahtari bitmezdi): öğeler karşılaştırıldıkça okunur."""
    __slots__ = ("deger",)

    def __init__(self, deger):
        self.deger = deger

    def __lt__(self, oteki):
        a, b = sira_cifti(self.deger, oteki.deger)
        return a < b


# ---------------------------------------------------------------------------
# Tür ve Sayı Dönüşüm Yardımcıları
# ---------------------------------------------------------------------------

def turkce_tur_adi(deger):
    """Değerin Türkçe tür adını döndürür."""
    if deger is None:
        return "boş"
    if isinstance(deger, bool):
        return "mantık"
    if isinstance(deger, (int, float, Decimal)):
        return "sayı"
    if isinstance(deger, Fraction):
        return "kesir"
    if isinstance(deger, str):
        return "metin"
    if isinstance(deger, list):
        return "dizi"
    if isinstance(deger, Kume):
        return "küme"
    if isinstance(deger, ModulNesnesi):
        return "modül"
    if isinstance(deger, dict):
        return "sözlük"
    if isinstance(deger, SistemSonuc):
        return "sonuç"
    if isinstance(deger, SistemBolge):
        return "Bölge"
    tur_adi = type(deger).__name__
    # _p_ önekli adlar: çeviricinin (--hızlı) aynı nesneleri
    if tur_adi in ("OrnekNesnesi", "_SistemOrnekNesnesi", "_p_OrnekNesnesi"):
        kalip_ad = getattr(getattr(deger, "kalip", None), "ad", "bilinmeyen")
        return f"hücre<{kalip_ad}>"
    if tur_adi in ("KalipNesnesi", "_p_KalipNesnesi"):
        return "kalıp"
    if tur_adi == "AriGorevi":
        return "arı_görevi"
    if tur_adi == "PetekKuyrugu":
        return "petek_kuyruğu"
    if callable(deger):
        return "işlev"
    return tur_adi


def tamsayiya_donustur(val):
    """Eğer val tam sayı veya tam değerli Decimal/float/kesir ise int döndürür, değilse None."""
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, Fraction):
        return val.numerator if val.denominator == 1 else None
    if isinstance(val, float):
        try:
            if val.is_integer():
                return int(val)
        except (ValueError, OverflowError):
            return None
        return None
    if isinstance(val, Decimal):
        try:
            if val == int(val):
                return int(val)
        except (InvalidOperation, ValueError, OverflowError):
            return None
    return None


# İşlemi olanaksız kılan değerin ipuçları (tarayıcı motoru _motor_verisi, derlenen program c_arka_uc üzerinden aynı metni verir)
ISLEV_ISLENEN_IPUCU = ("İşlevin sonucunu kullanmak için onu parantezle çağır: ad(...). Bu adı değişken olarak kullanıyorsan "
                       "önce '=' ile bir başlangıç değeri ver.")
BOS_IPUCU = ("Değer boş: aranan şey bulunamamış ya da işlevde 'döndür' unutulmuş olabilir. "
             "Önce 'x != boş' ile denetle ya da 'x boşsa varsayılan' yaz.")
SAYIYA_CEVIR_IPUCU = "Metni sayıya çevirmek için sayı(...) kullan; sayı okurken oku yerine sayı_oku kullan."
METNE_CEVIR_IPUCU = 'Metne çevirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"'
METIN_SAYI_TOPLAMA_IPUCU = ('Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; '
                            'toplamak için metni sayı(...) ile çevir.')
LISTE_TOPLAMA_IPUCU = "Listeye öğe eklemek için ekle(liste, öğe) ya da liste + [öğe] yaz."
SIRA_METIN_IPUCU = ("Listede ve metinde öğeler sıra numarasıyla alınır, ilkinin sırası 0'dır; metin anahtar yalnızca sözlükte "
                    "kullanılır. Metindeki sayıyı sayı(...) ile çevir.")
SIRA_HEDEF_IPUCU = "İndeks erişimi listeler, metinler ve sözlükler için desteklenir."
GEZ_IPUCU = "'her' döngüsü yalnızca liste, sözlük, küme veya metinler üzerinde çalışır."
GEZ_SAYI_IPUCU = "Belirli sayıda dönmek için aralık yaz: 'her i içinde 1 .. 5'; yalnız yinelemek için: '5 kez tekrarla'."


def tur_ipucu(adlar, ipucu=None):
    """Sayı beklenen yere (işlenen, döngü sınırı, sıra, argüman) gelen değerlerin tür adları kümesinden ipucu: parantezi
    unutulmuş çağrı, boş değer, sayıya çevrilmemiş metin; hiçbiri değilse verilen ipucu. ogretici_motor.js ile birebir."""
    if "işlev" in adlar:
        return ISLEV_ISLENEN_IPUCU
    if "boş" in adlar:
        return BOS_IPUCU
    if ipucu is None and "metin" in adlar and adlar <= {"metin", "sayı", "kesir"}:
        return SAYIYA_CEVIR_IPUCU
    return ipucu


def islenen_ipucu(*degerler, ipucu=None):
    """tur_ipucu'nun değerlerle çağrılan hâli."""
    return tur_ipucu({turkce_tur_adi(d) for d in degerler}, ipucu)


def sayi_beklenir(mesaj, *degerler):
    """Sayı bekleyen yerleşik işlevin argüman hatası (ipucu değerlerin türünden)."""
    return CalismaZamaniHatasi(mesaj, ipucu=islenen_ipucu(*degerler))


def sayi_mi_kontrol(sol, sag, islec):
    """sol ve sag değerlerinin sayı olup olmadığını denetler."""
    if not isinstance(sol, (int, Decimal, Fraction)) or not isinstance(sag, (int, Decimal, Fraction)):
        raise CalismaZamaniHatasi(
            f"'{islec}' işlemi yalnızca sayılar arasında yapılabilir ('{turkce_tur_adi(sol)}' ve '{turkce_tur_adi(sag)}' verildi).",
            ipucu=KUME_ISLEM_IPUCU if isinstance(sol, Kume) and isinstance(sag, Kume) else islenen_ipucu(sol, sag)
        )


_SAYI_BAGLAMI = Context(prec=15, rounding=ROUND_HALF_UP)


def sayi_metinlestir(d):
    """Decimal veya int sayıyı en çok 15 anlamlı basamakla metne dönüştürür."""
    if isinstance(d, int):
        return str(d)
    if not isinstance(d, Decimal):
        d = Decimal(str(d))

    if d == 0:
        return "0"

    d15 = _SAYI_BAGLAMI.create_decimal(d)
    if d15 == 0:
        return "0"
    d_norm = d15.normalize(_SAYI_BAGLAMI)
    sign, digits, exp = d_norm.as_tuple()

    if not digits:
        return "0"

    s = "".join(str(digit) for digit in digits)
    if exp >= 0:
        s = s + "0" * exp
    elif -exp < len(digits):
        nokta = len(digits) + exp
        s = s[:nokta] + "." + s[nokta:]
    else:
        s = "0." + "0" * (-exp - len(digits)) + s

    if sign:
        s = "-" + s
    return s


def deger_temsil(deger):
    """Bir değeri dizi/sözlük içindeki hâliyle gösterir: metinler Petek'teki gibi çift tırnaklı."""
    return metne(deger) if not isinstance(deger, str) else _tirnakli(deger)


def _tirnakli(metin):
    kacisli = metin.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{kacisli}"'


def metne(deger):
    """Herhangi bir Petek değerini ekrana basılacak güzel Türkçe metne dönüştürür."""
    tur = type(deger)
    if tur is str:
        return deger
    if tur not in _YAPI_TURLERI:
        return _metne(deger)
    if not _dongulu_yapi:
        try:
            return _metne(deger)
        except RecursionError:
            _dongulu_yapiyi_ac()
    return _DonguluYazici().yaz(deger)


def _temsil(deger):
    return _tirnakli(deger) if isinstance(deger, str) else _metne(deger)


def _metne(deger):
    if type(deger) is int:
        return str(deger)
    if deger is True:
        return "doğru"
    if deger is False:
        return "yanlış"
    if deger is None:
        return "boş"
    if isinstance(deger, SistemSonuc):
        if deger.basarili:
            return f"Tamam({metne(deger.deger)})"
        return f"Hata({metne(deger.hata)})"
    if isinstance(deger, list):
        return "[" + ", ".join(_temsil(x) for x in deger) + "]"
    if isinstance(deger, dict):
        ciftler = [f"{_temsil(k)}: {_temsil(v)}" for k, v in deger.items()]
        return "{" + ", ".join(ciftler) + "}"
    if isinstance(deger, OrnekTabani):
        return f"{deger.kalip_adi()}({', '.join(f'{k}={_temsil(v)}' for k, v in deger.nitelikler.items())})"
    if isinstance(deger, Kume):
        return "{" + ", ".join(_temsil(x) for x in deger.ogeler) + "}" if deger.ogeler else "küme()"
    if isinstance(deger, (int, Decimal)):
        return sayi_metinlestir(deger)
    if isinstance(deger, Fraction):
        return f"{deger.numerator}/{deger.denominator}" if deger.denominator != 1 else str(deger.numerator)
    if isinstance(deger, float):
        return sayi_metinlestir(Decimal(str(deger)))
    if isinstance(deger, (types.FunctionType, types.BuiltinFunctionType, types.MethodType)):
        from petek.cevirici import islev_imzasi
        imza = islev_imzasi(deger)  # --hızlı'da kullanıcı işlevi de Python işlevidir
        return f"<işlev {imza}>" if imza else "<yerleşik işlev>"
    return str(deger)


# Geriye uyumluluk için takma ad
deger_metinlestir = metne


class _DonguluYazici:
    """Birbirini gösteren yapıları yazdırır. Üstünde olunan nesne ile içinde kısaltma geçen, yazılmış nesne yeniden açılmaz;
    ilk metin ya da sayı alanıyla kısaltılır: Şehir(ad="Konya", ...). Araya nesne girmeden kendine dönen dizi [...],
    sözlük {"ad": "Konya", ...} olur. Döngüsüz yapının metni _metne'ninkiyle aynıdır."""
    __slots__ = ("yol", "nesne", "kisalan", "nesne_kisa", "kap_kisa")

    def __init__(self):
        self.yol = {}           # üstünde olunan yapı -> ona girilirken üstte olan nesne sayısı
        self.nesne = 0
        self.kisalan = set()    # yazılmış, yeniden karşılaşılınca kısaltılacak yapılar
        self.nesne_kisa = self.kap_kisa = 0

    def yaz(self, deger):
        tur, kimlik = type(deger), id(deger)
        if tur not in _YAPI_TURLERI:
            return _temsil(deger)
        kap = tur is list or tur is dict
        onceki = self.yol.get(kimlik)
        if kimlik in self.kisalan or onceki is not None and (not kap or onceki == self.nesne):
            if kap:
                self.kap_kisa += 1
            self.nesne_kisa += 1
            return self._kisa(deger, tur)
        n = self.kap_kisa if kap else self.nesne_kisa
        self.yol[kimlik] = self.nesne
        if tur is list:
            sonuc = "[" + ", ".join([self.yaz(x) for x in deger]) + "]"
        elif tur is dict:
            sonuc = "{" + ", ".join([f"{_temsil(k)}: {self.yaz(v)}" for k, v in deger.items()]) + "}"
        else:
            self.nesne += 1
            alanlar = ", ".join([f"{k}={self.yaz(v)}" for k, v in deger.nitelikler.items()])
            self.nesne -= 1
            sonuc = f"{deger.kalip_adi()}({alanlar})"
        if onceki is None:
            del self.yol[kimlik]
        else:
            self.yol[kimlik] = onceki
        if n != (self.kap_kisa if kap else self.nesne_kisa):
            self.kisalan.add(kimlik)
        return sonuc

    @staticmethod
    def _kisa(deger, tur):
        if tur is list:
            return "[...]"
        alanlar = deger if tur is dict else deger.nitelikler
        ilk = next((k for k, v in alanlar.items() if type(v) in _KISALTMADA_KALAN), None)
        govde = "..." if ilk is None else f"{_temsil(ilk)}: {_temsil(alanlar[ilk])}, ..." if tur is dict else f"{ilk}={_temsil(alanlar[ilk])}, ..."
        return f"{{{govde}}}" if tur is dict else f"{deger.kalip_adi()}({govde})"


_KISALTMADA_KALAN = (str, int, Decimal, Fraction)


# ---------------------------------------------------------------------------
# Türkçe Sayı Okuma ve Yazma (Öneri 11.1)
# ---------------------------------------------------------------------------

_SAYI_BIRLER = ("", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz")
_SAYI_ONLAR = ("", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan")
_SAYI_OLCEKLER = ("", "bin", "milyon", "milyar", "trilyon", "katrilyon", "kentilyon")

_KESIR_OLCEKLERI = {
    1: "onda",
    2: "yüzde",
    3: "binde",
    4: "on binde",
    5: "yüz binde",
    6: "milyonda",
    7: "on milyonda",
    8: "yüz milyonda",
    9: "milyarda",
    10: "on milyarda",
    11: "yüz milyarda",
    12: "trilyonda",
    13: "on trilyonda",
    14: "yüz trilyonda",
    15: "katrilyonda",
}

_YAZIDAN_BIRLER = {
    "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5,
    "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
}
_YAZIDAN_ONLAR = {
    "on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50,
    "altmis": 60, "yetmis": 70, "seksen": 80, "doksan": 90,
}
_YAZIDAN_OLCEKLER = {
    "bin": 10 ** 3,
    "milyon": 10 ** 6,
    "milyar": 10 ** 9,
    "trilyon": 10 ** 12,
    "katrilyon": 10 ** 15,
    "kentilyon": 10 ** 18,
}
_YAZIDAN_KESIR_TEK = {
    "onda": 1,
    "yuzde": 2,
    "binde": 3,
    "milyonda": 6,
    "milyarda": 9,
    "trilyonda": 12,
    "katrilyonda": 15,
}
_YAZIDAN_KESIR_IKILI = {
    ("on", "binde"): 4,
    ("yuz", "binde"): 5,
    ("on", "milyonda"): 7,
    ("yuz", "milyonda"): 8,
    ("on", "milyarda"): 10,
    ("yuz", "milyarda"): 11,
    ("on", "trilyonda"): 13,
    ("yuz", "trilyonda"): 14,
}


def _uclu_grubu_yaziya_cevir(n):
    """1..999 arasındaki üç basamaklı sayıyı Türkçe metne çevirir."""
    parcalar = []
    y = n // 100
    o = (n // 10) % 10
    b = n % 10
    if y == 1:
        parcalar.append("yüz")
    elif y > 1:
        parcalar.append(_SAYI_BIRLER[y])
        parcalar.append("yüz")
    if o > 0:
        parcalar.append(_SAYI_ONLAR[o])
    if b > 0:
        parcalar.append(_SAYI_BIRLER[b])
    return " ".join(parcalar)


def _pozitif_tamsayi_yaziya_cevir(n):
    """0 veya pozitif bir tam sayıyı Türkçe okunuşuna çevirir."""
    if n == 0:
        return "sıfır"
    gruplar = []
    idx = 0
    temp = n
    while temp > 0:
        if idx >= len(_SAYI_OLCEKLER):
            raise CalismaZamaniHatasi("Sayı okunuşu için basamak sınırı aşıldı.")
        k = temp % 1000
        if k > 0:
            if idx == 1 and k == 1:
                gruplar.append("bin")
            else:
                okunus = _uclu_grubu_yaziya_cevir(k)
                olcek = _SAYI_OLCEKLER[idx]
                gruplar.append(f"{okunus} {olcek}" if olcek else okunus)
        temp //= 1000
        idx += 1
    gruplar.reverse()
    return " ".join(gruplar)


def sayiyi_yaziya_cevir(deger):
    """Bir sayıyı (int, Decimal, float veya kesir) Türkçe yazılışına çevirir."""
    if isinstance(deger, Fraction):
        if deger.denominator == 1:
            deger = deger.numerator
        else:
            # Kesir paydasıyla okunur: 3/4 "dörtte üç", 7/4 "dörtte yedi".
            payda = _pozitif_tamsayi_yaziya_cevir(deger.denominator)
            son = payda.split()[-1]
            unlu = next((c for c in reversed(son) if c in "aeıioöuü"), "e")
            ek = ("t" if son[-1] in "fstkçşhp" else "d") + ("a" if unlu in "aıou" else "e")
            sonuc = f"{payda}{ek} {_pozitif_tamsayi_yaziya_cevir(abs(deger.numerator))}"
            return f"eksi {sonuc}" if deger < 0 else sonuc
    if isinstance(deger, bool) or not isinstance(deger, (int, float, Decimal)):
        raise sayi_beklenir(f"'sayı_okunuşu' işlevi bir sayı bekliyor, {turkce_tur_adi(deger)} verildi.", deger)

    if isinstance(deger, float):
        if math.isnan(deger) or math.isinf(deger):
            raise CalismaZamaniHatasi("Geçersiz sayı değeri metne dönüştürülemez.")
        deger = Decimal(str(deger))
    elif isinstance(deger, Decimal):
        if deger.is_nan() or deger.is_infinite():
            raise CalismaZamaniHatasi("Geçersiz sayı değeri metne dönüştürülemez.")

    tam_deger = tamsayiya_donustur(deger)
    if tam_deger is not None:
        if tam_deger == 0:
            return "sıfır"
        negatif = tam_deger < 0
        metin_tam = _pozitif_tamsayi_yaziya_cevir(abs(tam_deger))
        return f"eksi {metin_tam}" if negatif else metin_tam

    # Ondalıklı sayı
    negatif = deger < 0
    mutlak_metin = sayi_metinlestir(abs(deger))
    if "." not in mutlak_metin:
        tam_kisim = int(mutlak_metin)
        sonuc = _pozitif_tamsayi_yaziya_cevir(tam_kisim)
        return f"eksi {sonuc}" if (negatif and tam_kisim != 0) else sonuc

    tam_str, kesir_str = mutlak_metin.split(".", 1)
    kesir_str = kesir_str.rstrip("0")
    if not kesir_str:
        tam_kisim = int(tam_str)
        sonuc = _pozitif_tamsayi_yaziya_cevir(tam_kisim)
        return f"eksi {sonuc}" if (negatif and tam_kisim != 0) else sonuc

    basamak_sayisi = len(kesir_str)
    if basamak_sayisi not in _KESIR_OLCEKLERI:
        raise CalismaZamaniHatasi("Ondalık basamak sayısı okunuş sınırını aşıyor.")

    tam_okunus = _pozitif_tamsayi_yaziya_cevir(int(tam_str))
    kesir_olcegi = _KESIR_OLCEKLERI[basamak_sayisi]
    kesir_okunus = _pozitif_tamsayi_yaziya_cevir(int(kesir_str))
    sonuc = f"{tam_okunus} tam {kesir_olcegi} {kesir_okunus}"
    return f"eksi {sonuc}" if negatif else sonuc


def _kelimelerden_pozitif_tamsayi(kelimeler, orijinal_metin):
    """ASCII katlanmış Türkçe sayı kelimeleri dizisini tam sayıya çevirir."""
    if not kelimeler:
        raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")

    if kelimeler == ["sifir"]:
        return 0
    if "sifir" in kelimeler:
        raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")

    toplam = 0
    son_olcek = float("inf")
    grup_degeri = 0
    asama = 0  # 0: grup başı, 1: yüzler sonrası, 2: onlar sonrası, 3: birler sonrası
    bekleyen_birlik = None

    for k in kelimeler:
        if k in _YAZIDAN_BIRLER:
            if asama == 0 and bekleyen_birlik is None:
                bekleyen_birlik = _YAZIDAN_BIRLER[k]
            elif asama in (1, 2) and bekleyen_birlik is None:
                grup_degeri += _YAZIDAN_BIRLER[k]
                asama = 3
            else:
                raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
        elif k == "yuz":
            if asama == 0:
                carpan = bekleyen_birlik if bekleyen_birlik is not None else 1
                bekleyen_birlik = None
                grup_degeri += carpan * 100
                asama = 1
            else:
                raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
        elif k in _YAZIDAN_ONLAR:
            if bekleyen_birlik is not None or asama not in (0, 1):
                raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
            grup_degeri += _YAZIDAN_ONLAR[k]
            asama = 2
        elif k in _YAZIDAN_OLCEKLER:
            if bekleyen_birlik is not None:
                grup_degeri += bekleyen_birlik
                bekleyen_birlik = None
                asama = 3
            olcek = _YAZIDAN_OLCEKLER[k]
            if olcek >= son_olcek:
                raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
            if grup_degeri == 0:
                if k == "bin":
                    grup_degeri = 1
                else:
                    raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
            toplam += grup_degeri * olcek
            son_olcek = olcek
            grup_degeri = 0
            asama = 0
        else:
            raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")

    if bekleyen_birlik is not None:
        grup_degeri += bekleyen_birlik

    return toplam + grup_degeri


def _kesir_olcegi_ayristir(kelimeler, orijinal_metin):
    """Kesir ölçeğini ('onda', 'yüzde', 'on binde' vb.) ve kalan pay kelimelerini döndürür."""
    if not kelimeler:
        raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
    if len(kelimeler) >= 2 and (kelimeler[0], kelimeler[1]) in _YAZIDAN_KESIR_IKILI:
        basamak = _YAZIDAN_KESIR_IKILI[(kelimeler[0], kelimeler[1])]
        kalan = kelimeler[2:]
    elif kelimeler[0] in _YAZIDAN_KESIR_TEK:
        basamak = _YAZIDAN_KESIR_TEK[kelimeler[0]]
        kalan = kelimeler[1:]
    else:
        raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
    if not kalan:
        raise CalismaZamaniHatasi(f"'{orijinal_metin}' geçerli bir Türkçe sayı okunuşu değil.")
    return basamak, kalan


def yazidan_sayiya_cevir(metin):
    """Türkçe sayı okunuşunu (veya ASCII katlanmış halini) int ya da Decimal değere çevirir."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'yazıdan_sayı' işlevi bir metin bekliyor, {turkce_tur_adi(metin)} verildi."
        )

    katlanmis = ascii_katla(metin.strip())
    if not katlanmis:
        raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")

    kelimeler = katlanmis.split()
    negatif = False
    if kelimeler[0] == "eksi":
        negatif = True
        kelimeler = kelimeler[1:]
    elif kelimeler[0] == "arti":
        kelimeler = kelimeler[1:]

    if not kelimeler:
        raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")

    # 1. '... tam <kesir_ölçeği> ...' biçimi
    if "tam" in kelimeler:
        if kelimeler.count("tam") > 1:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        idx = kelimeler.index("tam")
        tam_kelimeler = kelimeler[:idx]
        kesir_kelimeler = kelimeler[idx + 1:]
        if not tam_kelimeler or not kesir_kelimeler:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        tam_deger = _kelimelerden_pozitif_tamsayi(tam_kelimeler, metin)
        basamak, pay_kelimeler = _kesir_olcegi_ayristir(kesir_kelimeler, metin)
        pay_deger = _kelimelerden_pozitif_tamsayi(pay_kelimeler, metin)
        if pay_deger >= 10 ** basamak:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        sonuc = Decimal(tam_deger) + (Decimal(pay_deger) / Decimal(10 ** basamak))
        return -sonuc if negatif else sonuc

    # 2. '... virgül ...' veya '... nokta ...' biçimi
    ayirici = None
    if "virgul" in kelimeler and "nokta" in kelimeler:
        raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
    if "virgul" in kelimeler:
        ayirici = "virgul"
    elif "nokta" in kelimeler:
        ayirici = "nokta"

    if ayirici is not None:
        if kelimeler.count(ayirici) > 1:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        idx = kelimeler.index(ayirici)
        tam_kelimeler = kelimeler[:idx]
        kesir_kelimeler = kelimeler[idx + 1:]
        if not tam_kelimeler or not kesir_kelimeler:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        tam_deger = _kelimelerden_pozitif_tamsayi(tam_kelimeler, metin)

        # Baştaki 'sıfır' kelimelerini say (ör. 'üç virgül sıfır beş' -> 3.05)
        sifir_sayisi = 0
        while sifir_sayisi < len(kesir_kelimeler) and kesir_kelimeler[sifir_sayisi] == "sifir":
            sifir_sayisi += 1

        kalan_kesir = kesir_kelimeler[sifir_sayisi:]
        if not kalan_kesir:
            sonuc = Decimal(tam_deger)
        else:
            try:
                pay_deger = _kelimelerden_pozitif_tamsayi(kalan_kesir, metin)
                kesir_str = ("0" * sifir_sayisi) + str(pay_deger)
            except CalismaZamaniHatasi:
                # Tek tek rakam okunuşu (ör. 'üç virgül bir dört' -> 3.14)
                rakamlar = []
                for rk in kesir_kelimeler:
                    if rk == "sifir":
                        rakamlar.append("0")
                    elif rk in _YAZIDAN_BIRLER:
                        rakamlar.append(str(_YAZIDAN_BIRLER[rk]))
                    else:
                        raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
                kesir_str = "".join(rakamlar)
            sonuc = Decimal(f"{tam_deger}.{kesir_str}")
        return -sonuc if negatif else sonuc

    # 3. Doğrudan kesir ölçeğiyle başlayan biçim ('onda beş', 'yüzde yirmi beş' vb.)
    if (
        kelimeler[0] in _YAZIDAN_KESIR_TEK
        or (len(kelimeler) >= 2 and (kelimeler[0], kelimeler[1]) in _YAZIDAN_KESIR_IKILI)
    ):
        basamak, pay_kelimeler = _kesir_olcegi_ayristir(kelimeler, metin)
        pay_deger = _kelimelerden_pozitif_tamsayi(pay_kelimeler, metin)
        if pay_deger >= 10 ** basamak:
            raise CalismaZamaniHatasi(f"'{metin}' geçerli bir Türkçe sayı okunuşu değil.")
        sonuc = Decimal(pay_deger) / Decimal(10 ** basamak)
        return -sonuc if negatif else sonuc

    # 4. Tam sayı biçimi
    tam_deger = _kelimelerden_pozitif_tamsayi(kelimeler, metin)
    return -tam_deger if (negatif and tam_deger != 0) else tam_deger


# ---------------------------------------------------------------------------
# Temel İşleçler (Tekli, İki Terimli, Doğruluk, Üyelik)
# ---------------------------------------------------------------------------

def dogru_mu(deger):
    """Koşullarda kullanılan doğruluk kuralı."""
    return bool(deger)


def tekli(islec, deger):
    """Tekli eksi (-), artı (+) veya değil/! işlemini uygular."""
    if islec == '-':
        if not isinstance(deger, (int, Decimal, Fraction)):
            raise CalismaZamaniHatasi(
                f"Eksi işareti (-) yalnızca sayılar için geçerlidir, {turkce_tur_adi(deger)} verildi.",
                ipucu=islenen_ipucu(deger)
            )
        return -deger

    if islec == '+':
        if not isinstance(deger, (int, Decimal, Fraction)):
            raise CalismaZamaniHatasi(
                f"Artı işareti (+) yalnızca sayılar için geçerlidir, {turkce_tur_adi(deger)} verildi.",
                ipucu=islenen_ipucu(deger)
            )
        return deger

    if islec in ('değil', '!', 'degil'):
        return not bool(deger)

    raise CalismaZamaniHatasi(f"Bilinmeyen tek terimli işleç: {islec}")


def icinde(eleman, koleksiyon):
    """'içinde' operatörü kontrolü."""
    if isinstance(koleksiyon, dict):
        try:
            return eleman in koleksiyon
        except TypeError:
            raise CalismaZamaniHatasi(
                f"Sözlük anahtarı olarak {turkce_tur_adi(eleman)} türü kullanılamaz.",
                ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
            ) from None
    elif isinstance(koleksiyon, list):
        return eleman in koleksiyon if type(eleman) in TEMEL_TURLER else dizide_bul(koleksiyon, eleman) is not None
    elif isinstance(koleksiyon, Kume):
        return koleksiyon.var_mi(eleman)
    elif isinstance(koleksiyon, str):
        return metne(eleman) in koleksiyon  # Petek'in metin biçimi (doğru, boş, 2.5), Python str() değil
    else:
        raise CalismaZamaniHatasi(
            f"'{turkce_tur_adi(koleksiyon)}' üzerinde 'içinde' kontrolü yapılamaz.",
            ipucu="'içinde' operatörü yalnızca sözlük, dizi veya metinler için geçerlidir."
        )


_KESIR_YOK = object()


def _kesir_ondalik(x):
    """Kesri gerçek sayıya çevirir ('/' ile aynı: kalansızsa tam, değilse 28 basamaklı ondalık)."""
    if type(x) is Fraction:
        return islem(x.numerator, '/', x.denominator)
    return x


_US_BIT_SINIRI = 2 ** 28  # üs almanın tam sonucu en çok bu kadar ikili basamaklı olabilir (yaklaşık 80 milyon ondalık basamak)
US_IPUCU = "Art arda üs almada önce sağdaki hesaplanır: a ** b ** c, a ** (b ** c) demektir."


def us_sinirini_denetle(taban, us):
    """Sonucu yüz milyonlarca basamaklı üs alma (9 ** 9 ** 9) hesaplanmadan hata verir: yoksa program yanıt vermeden
    bütün belleği doldurur. taban: tam sayı (kesirde pay ile paydanın büyüğü); us >= 0."""
    if us <= 64 or -2 < taban < 2:
        return
    ikili = math.log2(abs(taban)) * us if us < 10 ** 15 else math.inf
    if ikili <= _US_BIT_SINIRI:
        return
    basamak = ikili * math.log10(2)
    for sinir, birim in ((10 ** 9, "milyon"), (10 ** 12, "milyar"), (10 ** 15, "trilyon")):
        if basamak < sinir:
            uzunluk = f"yaklaşık {int(basamak / (sinir // 1000))} {birim}"
            break
    else:
        uzunluk = "trilyonlarca"
    raise CalismaZamaniHatasi(f"Üs almanın sonucu çok büyük: {uzunluk} basamaklı bir sayı.", ipucu=US_IPUCU)


def _kesir_islem(sol, islec, sag):
    """Kesirli işlemler (karar: 2026-12-05): kesir ile kesir/tam kesin sonuç verir (kesir kalır); kesir ile gerçek
    sayı gerçek sayı verir. Sayı olmayan işlenende _KESIR_YOK: olağan hata iletisi 'kesir' tür adıyla üretilir."""
    if islec in ('==', '!='):
        return _KESIR_YOK  # Python sayı eşitliği: kesir(1, 2) == 0.5
    if not (isinstance(sol, (int, Decimal, Fraction)) and isinstance(sag, (int, Decimal, Fraction))):
        return _KESIR_YOK
    if islec in ('<', '<=', '>', '>='):  # Python'un kesir/ondalık/tam karşılaştırması kesindir
        if islec == '<':
            return sol < sag
        if islec == '<=':
            return sol <= sag
        if islec == '>':
            return sol > sag
        return sol >= sag
    if isinstance(sol, Decimal) or isinstance(sag, Decimal):
        return islem(_kesir_ondalik(sol), islec, _kesir_ondalik(sag))
    a, b = Fraction(sol), Fraction(sag)
    if islec == '+':
        return a + b
    if islec == '-':
        return a - b
    if islec == '*':
        return a * b
    if islec == '/':
        if b == 0:
            raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bir sayı 0'a bölünemez.")
        return a / b
    if islec == '//':
        if b == 0:
            raise CalismaZamaniHatasi("Sıfıra bölme hatası.")
        return a // b
    if islec == '%':
        if b == 0:
            raise CalismaZamaniHatasi("Sıfıra göre mod alınamaz.")
        return a % b
    if islec == '**':
        if b.denominator == 1:
            if a == 0 and b < 0:
                raise CalismaZamaniHatasi("Sıfırın negatif kuvveti alınamaz.")
            us_sinirini_denetle(max(abs(a.numerator), a.denominator), abs(b.numerator))
            return a ** b.numerator
        return islem(_kesir_ondalik(a), '**', _kesir_ondalik(b))
    return _KESIR_YOK


def islem(sol, islec, sag):
    """İki değere belirtilen işleci uygular (+, -, *, /, //, %, ^, ==, !=, <, <=, >, >=)."""
    if type(sol) is Fraction or type(sag) is Fraction:
        sonuc = _kesir_islem(sol, islec, sag)
        if sonuc is not _KESIR_YOK:
            return sonuc
    # Hızlı yol (fast-path): Toplama işlemi
    if islec == '+':
        if type(sol) is int and type(sag) is int:
            return sol + sag
        if isinstance(sol, (int, Decimal)) and isinstance(sag, (int, Decimal)):
            return Decimal(sol) + Decimal(sag)
        if isinstance(sol, str) and isinstance(sag, str):
            return sol + sag
        if isinstance(sol, str) or isinstance(sag, str):
            tur = turkce_tur_adi(sag if isinstance(sol, str) else sol)
            raise CalismaZamaniHatasi(
                f"Metin ile {tur} doğrudan toplanamaz.",
                ipucu=islenen_ipucu(sol, sag, ipucu=METIN_SAYI_TOPLAMA_IPUCU if tur in ("sayı", "kesir") else METNE_CEVIR_IPUCU)
            )
        if isinstance(sol, list) and isinstance(sag, list):
            return sol + sag
        raise CalismaZamaniHatasi(
            f"'{turkce_tur_adi(sol)}' ile '{turkce_tur_adi(sag)}' toplanamaz.",
            ipucu=KUME_ISLEM_IPUCU if isinstance(sol, Kume) and isinstance(sag, Kume)
            else islenen_ipucu(sol, sag, ipucu=LISTE_TOPLAMA_IPUCU if isinstance(sol, list) or isinstance(sag, list) else None)
        )

    # Eşitlik ve Eşitsizlik
    if islec == '==':
        return esit_mi(sol, sag) if type(sol) in _YAPI_TURLERI else sol == sag
    if islec == '!=':
        return not (esit_mi(sol, sag) if type(sol) in _YAPI_TURLERI else sol == sag)

    # Çıkarma (-)
    if islec == '-':
        sayi_mi_kontrol(sol, sag, '-')
        if type(sol) is int and type(sag) is int:
            return sol - sag
        return Decimal(sol) - Decimal(sag)

    # Çarpma (*)
    if islec == '*':
        if isinstance(sol, (int, Decimal)) and isinstance(sag, (int, Decimal)):
            if type(sol) is int and type(sag) is int:
                return sol * sag
            return Decimal(sol) * Decimal(sag)
        t_sag = tamsayiya_donustur(sag)
        if isinstance(sol, str) and t_sag is not None:
            try:
                return sol * t_sag
            except (OverflowError, MemoryError):
                raise CalismaZamaniHatasi("Metin tekrarı çok büyük; bellek sınırı aşıldı.")
        t_sol = tamsayiya_donustur(sol)
        if isinstance(sag, str) and t_sol is not None:
            try:
                return sag * t_sol
            except (OverflowError, MemoryError):
                raise CalismaZamaniHatasi("Metin tekrarı çok büyük; bellek sınırı aşıldı.")
        raise CalismaZamaniHatasi(
            f"'{turkce_tur_adi(sol)}' ile '{turkce_tur_adi(sag)}' çarpılamaz.",
            ipucu=islenen_ipucu(sol, sag, ipucu=liste_carpimi_ipucu(sol, sag))
        )

    # Bölme (/)
    if islec == '/':
        sayi_mi_kontrol(sol, sag, '/')
        if sag == 0:
            raise CalismaZamaniHatasi(
                "Sıfıra bölme hatası: Bir sayı 0'a bölünemez."
            )
        if type(sol) is int and type(sag) is int:
            if sol % sag == 0:
                return sol // sag
            return Decimal(sol) / Decimal(sag)
        d_sol = Decimal(sol) if isinstance(sol, int) else sol
        d_sag = Decimal(sag) if isinstance(sag, int) else sag
        sonuc = d_sol / d_sag
        if sonuc == int(sonuc):
            return int(sonuc)
        return sonuc

    # Tam Bölme (//)
    if islec == '//':
        sayi_mi_kontrol(sol, sag, '//')
        if sag == 0:
            raise CalismaZamaniHatasi("Sıfıra bölme hatası.")
        if type(sol) is int and type(sag) is int:
            return sol // sag
        d_sol = Decimal(sol) if isinstance(sol, int) else sol
        d_sag = Decimal(sag) if isinstance(sag, int) else sag
        return int(math.floor(d_sol / d_sag))

    # Mod / Kalan (%)
    if islec == '%':
        sayi_mi_kontrol(sol, sag, '%')
        if sag == 0:
            raise CalismaZamaniHatasi("Sıfıra göre mod alınamaz.")
        if type(sol) is int and type(sag) is int:
            return sol % sag
        d_sol = Decimal(sol) if isinstance(sol, int) else sol
        d_sag = Decimal(sag) if isinstance(sag, int) else sag
        bolum = math.floor(d_sol / d_sag)
        kalan = d_sol - (bolum * d_sag)
        if kalan == int(kalan):
            return int(kalan)
        return kalan

    # Üs Alma (^)
    if islec == '**':
        sayi_mi_kontrol(sol, sag, '**')
        if type(sol) is int and type(sag) is int and sag >= 0:
            if sag > 64:
                us_sinirini_denetle(sol, sag)
            return sol ** sag
        d_sol = Decimal(sol) if isinstance(sol, int) else sol
        d_sag = Decimal(sag) if isinstance(sag, int) else sag
        if d_sol == 0 and d_sag < 0:
            raise CalismaZamaniHatasi("Sıfırın negatif kuvveti alınamaz.")
        if d_sag == 0:
            return 1  # Decimal 0 ** 0'ı tanımsız sayar; tam sayılarda da 1'dir
        try:
            sonuc = d_sol ** d_sag
        except DivisionByZero:
            raise CalismaZamaniHatasi("Sıfırın negatif kuvveti alınamaz.")
        except DecimalOverflow:
            raise CalismaZamaniHatasi("Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).")
        except (InvalidOperation, OverflowError):
            raise CalismaZamaniHatasi("Karmaşık sayı sonuçları desteklenmiyor.")
        if not sonuc.is_finite():
            raise CalismaZamaniHatasi("Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).")
        if sonuc == int(sonuc):
            return int(sonuc)
        return sonuc

    # Karşılaştırma İşleçleri (<, <=, >, >=)
    if islec in ('<', '<=', '>', '>='):
        tur_sol = turkce_tur_adi(sol)
        tur_sag = turkce_tur_adi(sag)
        if tur_sol != tur_sag and type(sol) != type(sag) and not (isinstance(sol, (int, Decimal)) and isinstance(sag, (int, Decimal))):
            raise CalismaZamaniHatasi(
                f"Farklı türler karşılaştırılamaz: '{tur_sol}' ve '{tur_sag}'.",
                ipucu=islenen_ipucu(sol, sag)
            )
        karsilas_sol, karsilas_sag = sira_cifti(sol, sag) if isinstance(sol, (str, list)) else (sol, sag)
        try:
            if islec == '<':
                return karsilas_sol < karsilas_sag
            if islec == '<=':
                return karsilas_sol <= karsilas_sag
            if islec == '>':
                return karsilas_sol > karsilas_sag
            if islec == '>=':
                return karsilas_sol >= karsilas_sag
        except TypeError:
            if tur_sol == tur_sag:
                raise CalismaZamaniHatasi(
                    f"'{tur_sol}' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.",
                    ipucu="Alt küme için alt_küme_mi(A, B) kullan." if tur_sol == "küme" else islenen_ipucu(sol, sag)
                )
            raise CalismaZamaniHatasi(
                f"Farklı türler karşılaştırılamaz: '{tur_sol}' ve '{tur_sag}'."
            )

    raise CalismaZamaniHatasi(f"Bilinmeyen iki terimli işleç: {islec}")


def liste_carpimi_ipucu(sol, sag):
    """'[0] * 3' gibi liste çarpımı için küme kurucuya yönlendiren ipucu (ogretici_motor.js ile birebir); değilse None."""
    if isinstance(sag, list) and not isinstance(sol, list):
        sol, sag = sag, sol
    if not isinstance(sol, list) or isinstance(sag, (list, str, dict)) or isinstance(sag, bool):
        return None
    adet = tamsayiya_donustur(sag)
    if len(sol) == 1 and adet is not None:
        ornek = f"[{metne([sol[0]])[1:-1]} her i için 1 .. {adet} içinde]"
    else:
        ornek = "[0 her i için 1 .. 3 içinde]"
    return (f"Petek'te liste çarpımı yoktur. Aynı değerle dolu liste için küme kurucu kullan: {ornek} "
            "(her eleman ayrı üretilir); listeleri art arda eklemek için '+' kullan.")


def _aralik_sayi_mi(deger):
    """Seçim aralığı için sayı kontrolü: tam, ondalık ve kesir (karar: 2026-12-06); mantık/bool hariç."""
    return isinstance(deger, (int, Decimal, Fraction)) and not isinstance(deger, bool)


def secim_aralik_eslesir_mi(hedef, bas, bit):
    """
    Seçim ('değerine göre' / 'seç') dalında 'bas .. bit' kapalı aralık eşleşmesini denetler.
    İki uç da sayı (bool hariç) ya da ikisi de metin olmalıdır; aksi hâlde hata fırlatır.
    Hedefin türü aralığın türüyle uyuşmuyorsa hata fırlatmaz, False döndürür.
    """
    if _aralik_sayi_mi(bas) and _aralik_sayi_mi(bit):
        if _aralik_sayi_mi(hedef):
            return bas <= hedef and hedef <= bit
        return False
    if isinstance(bas, str) and isinstance(bit, str):
        if isinstance(hedef, str):
            k_h = turkce_sira_anahtari(hedef)
            return turkce_sira_anahtari(bas) <= k_h <= turkce_sira_anahtari(bit)
        return False
    raise CalismaZamaniHatasi(
        "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.",
        ipucu='Örnek: 85 .. 100 veya "a" .. "z"',
    )


def sira_coz(deger, hedef_sayisi):
    """Çoklu atamada tek bir liste veya metin değerini hedef_sayisi adet öğeye çözer."""
    if isinstance(deger, list):
        if len(deger) != hedef_sayisi:
            raise CalismaZamaniHatasi(
                f"Çözülecek listede {len(deger)} öğe var, ancak {hedef_sayisi} hedef verildi.",
                ipucu=f"Sol tarafta tam {len(deger)} hedef yaz veya liste uzunluğunu denetle.",
            )
        return list(deger)
    if isinstance(deger, str):
        if len(deger) != hedef_sayisi:
            raise CalismaZamaniHatasi(
                f"Çözülecek metinde {len(deger)} karakter var, ancak {hedef_sayisi} hedef verildi.",
                ipucu=f"Sol tarafta tam {len(deger)} hedef yaz veya metin uzunluğunu denetle.",
            )
        return list(deger)
    raise CalismaZamaniHatasi(
        f"{turkce_tur_adi(deger)} türü çoklu atamada çözülemez.",
        ipucu="Çoklu atamada sağ taraf virgüllü değerler (a, b = 1, 2) ya da uygun uzunlukta bir liste/metin olmalıdır.",
    )


# ---------------------------------------------------------------------------
# Sıra (İndeks) ve Dilim İşlemleri
# ---------------------------------------------------------------------------

def _sira_numarasi(sira):
    t_indeks = tamsayiya_donustur(sira)
    if t_indeks is None:
        raise CalismaZamaniHatasi(
            f"İndeks bir tamsayı olmalıdır, {turkce_tur_adi(sira)} verildi.",
            ipucu=SIRA_METIN_IPUCU if isinstance(sira, str) else islenen_ipucu(sira)
        )
    return t_indeks


def sira_al(hedef, sira):
    """0'dan başlayan indeks (negatifse sondan) veya sözlük anahtarı ile öğe okur."""
    # Sözlük erişimi
    if isinstance(hedef, dict):
        try:
            return hedef[sira]
        except KeyError:
            raise CalismaZamaniHatasi(
                f"Sözlükte '{metne(sira)}' anahtarı bulunamadı.",
                ipucu=f"Mevcut anahtarlar: {metne(list(hedef.keys()))}"
            )
        except TypeError:
            raise CalismaZamaniHatasi(
                f"Sözlük anahtarı olarak {turkce_tur_adi(sira)} türü kullanılamaz.",
                ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
            ) from None

    if not isinstance(hedef, (list, str)):
        raise CalismaZamaniHatasi(
            f"{turkce_tur_adi(hedef)} türünde indeks erişimi yapılamaz.",
            ipucu=BOS_IPUCU if hedef is None else SIRA_HEDEF_IPUCU
        )
    indeks = _sira_numarasi(sira)

    try:
        return hedef[indeks]
    except IndexError:
        uzunluk = len(hedef)
        if uzunluk == 0:
            ipucu = "Dizi boş, hiç eleman yok." if isinstance(hedef, list) else "Metin boş"
        else:
            ipucu = f"Uzunluk {uzunluk}; geçerli indeksler 0 ile {uzunluk - 1} arası (sondan: -1 ile -{uzunluk})."
        raise CalismaZamaniHatasi(
            f"İndeks sınırların dışında: {indeks}",
            ipucu=ipucu
        )


def sira_ata(hedef, sira, deger):
    """0'dan başlayan indeks (negatifse sondan) veya sözlük anahtarı ile öğe atar."""
    if isinstance(hedef, dict):
        try:
            hedef[sira] = deger
            return deger
        except TypeError:
            raise CalismaZamaniHatasi(
                f"Sözlük anahtarı olarak {turkce_tur_adi(sira)} türü kullanılamaz.",
                ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
            ) from None

    if not isinstance(hedef, list):
        raise CalismaZamaniHatasi(
            f"Yalnızca liste veya sözlük elemanlarına atama yapılabilir ({turkce_tur_adi(hedef)} verilemez).",
            ipucu=BOS_IPUCU if hedef is None else None
        )
    indeks = _sira_numarasi(sira)

    try:
        hedef[indeks] = deger
        return deger
    except IndexError:
        uzunluk = len(hedef)
        if uzunluk == 0:
            ipucu = "Dizi boş, hiç eleman yok."
        else:
            ipucu = f"Uzunluk {uzunluk}; geçerli indeksler 0 ile {uzunluk - 1} arası (sondan: -1 ile -{uzunluk})."
        raise CalismaZamaniHatasi(
            f"Liste boyutu aşıldı: indeks {indeks}",
            ipucu=ipucu
        )


def uzaklik_al(hedef, uzaklik):
    """0'dan başlayan donanım uzaklığı (ofset) ile dizi/kesit öğesi okur (0 <= off < len)."""
    t_off = tamsayiya_donustur(uzaklik)
    if t_off is None:
        raise CalismaZamaniHatasi(
            f"Uzaklık bir tamsayı olmalıdır, {turkce_tur_adi(uzaklik)} verildi."
        )
    if not isinstance(hedef, list):
        raise CalismaZamaniHatasi(
            f"{turkce_tur_adi(hedef)} türünde uzaklık erişimi yapılamaz.",
            ipucu="Uzaklık erişimi yalnızca diziler ve kesitler için desteklenir."
        )
    uzunluk = len(hedef)
    if t_off < 0 or t_off >= uzunluk:
        raise IndeksHatasi(
            f"Dizi uzaklığı sınır dışında: uzaklık {t_off}, dizi uzunluğu {uzunluk}.",
            ipucu="Uzaklık 0 ile uzunluk - 1 arasında olmalıdır."
        )
    return hedef[t_off]


def uzaklik_ata(hedef, uzaklik, deger):
    """0'dan başlayan donanım uzaklığı (ofset) ile dizi öğesine yazar (0 <= off < len)."""
    if not isinstance(hedef, list):
        raise CalismaZamaniHatasi(
            f"Yalnızca dizi elemanlarına uzaklık ile atama yapılabilir ({turkce_tur_adi(hedef)} verilemez)."
        )
    t_off = tamsayiya_donustur(uzaklik)
    if t_off is None:
        raise CalismaZamaniHatasi("Uzaklık bir tamsayı olmalıdır.")
    uzunluk = len(hedef)
    if t_off < 0 or t_off >= uzunluk:
        raise IndeksHatasi(
            f"Dizi uzaklığı sınır dışında: uzaklık {t_off}, dizi uzunluğu {uzunluk}.",
            ipucu="Uzaklık 0 ile uzunluk - 1 arasında olmalıdır."
        )
    hedef[t_off] = deger
    return deger


def dilim(hedef, bas=None, bit=None, adim=None):
    """Python'daki gibi yarı açık dilim: hedef[bas:bit:adim] (0 tabanlı, negatifler sondan, bitiş hariç; boş = verilmemiş)."""
    for parca in (bas, bit, adim):
        if parca is not None:
            t_deger = tamsayiya_donustur(parca)
            if t_deger is None:
                raise CalismaZamaniHatasi(
                    f"Dilim sınırları tamsayı olmalıdır, {turkce_tur_adi(parca)} verildi.",
                    ipucu=islenen_ipucu(parca)
                )

    baslangic = tamsayiya_donustur(bas) if bas is not None else None
    bitis = tamsayiya_donustur(bit) if bit is not None else None
    adim_val = tamsayiya_donustur(adim) if adim is not None else None

    if not isinstance(hedef, (list, str)):
        raise CalismaZamaniHatasi(
            f"{turkce_tur_adi(hedef)} türünde dilimleme yapılamaz.",
            ipucu=BOS_IPUCU if hedef is None else "Dilimleme dizi ve metinler için geçerlidir. Örnek: dizi[0:3]"
        )
    if adim_val == 0:
        raise CalismaZamaniHatasi("Dilim adımı 0 olamaz.")

    return hedef[slice(baslangic, bitis, adim_val)]


# ---------------------------------------------------------------------------
# Döngü Yardımcıları (gez, gez_ikili, aralik_degerleri, tekrar_sayisi)
# ---------------------------------------------------------------------------

def _sozluk_gez(sozluk, ikili=False):
    """Sözlük üzerinde döner; döngü sırasında sözlük boyutu değişirse Türkçe çalışma zamanı hatası verir."""
    it = iter(sozluk.items()) if ikili else iter(sozluk)
    while True:
        try:
            oge = next(it)
        except StopIteration:
            break
        except RuntimeError:
            raise CalismaZamaniHatasi("Döngü sırasında sözlük boyutu değiştirilemez.") from None
        yield oge


def _gez_hatasi(koleksiyon):
    tur = turkce_tur_adi(koleksiyon)
    return CalismaZamaniHatasi(f"'{tur}' üzerinde döngü kurulamaz.",
                               ipucu=BOS_IPUCU if tur == "boş" else GEZ_SAYI_IPUCU if tur == "sayı" else GEZ_IPUCU)


def gez(koleksiyon):
    """'her' döngüsünün üzerinde döneceği öğeler (liste -> elemanlar, metin -> harfler, sözlük -> anahtarlar,
    küme -> elemanlar, ekleme sırasıyla)."""
    if isinstance(koleksiyon, Kume):
        return iter(koleksiyon)
    if not isinstance(koleksiyon, (list, str, dict)):
        raise _gez_hatasi(koleksiyon)
    if isinstance(koleksiyon, dict):
        return _sozluk_gez(koleksiyon, ikili=False)
    return iter(koleksiyon)


def gez_ikili(koleksiyon):
    """'her k, v' döngüsünün üzerinde döneceği ikililer (liste/metin/küme: 0'dan başlayan sıra ve öğe)."""
    if isinstance(koleksiyon, Kume):
        return enumerate(list(koleksiyon.ogeler))
    if not isinstance(koleksiyon, (list, str, dict)):
        raise _gez_hatasi(koleksiyon)
    if isinstance(koleksiyon, dict):
        return _sozluk_gez(koleksiyon, ikili=True)
    elif isinstance(koleksiyon, (list, tuple, str)):
        return enumerate(koleksiyon)


def aralik_degerleri(bas, bit, adim=1):
    """'a .. b adım k arası' döngüsünün ürettiği değerler (dahil aralık, lazy range)."""
    if adim is None:
        adim = 1

    t_bas = tamsayiya_donustur(bas)
    t_bit = tamsayiya_donustur(bit)
    t_adm = tamsayiya_donustur(adim)

    if t_bas is None or t_bit is None or t_adm is None:
        raise CalismaZamaniHatasi("Döngü aralık değerleri tamsayı olmalıdır.", ipucu=islenen_ipucu(bas, bit, adim))

    baslangic, bitis, adim = t_bas, t_bit, t_adm

    if adim == 0:
        raise CalismaZamaniHatasi("Döngü adımı 0 olamaz.")

    if baslangic <= bitis and adim > 0:
        return range(baslangic, bitis + 1, adim)
    elif baslangic >= bitis and adim < 0:
        return range(baslangic, bitis - 1, adim)
    else:
        return range(0)


def tekrar_sayisi(n):
    """'N kez tekrarla' için tam sayı denetimi ve tekrar sayısı."""
    t_adet = tamsayiya_donustur(n)
    if t_adet is None:
        raise CalismaZamaniHatasi("Tekrar sayısı tam sayı olmalı.", ipucu=islenen_ipucu(n))
    return max(0, t_adet)


# ---------------------------------------------------------------------------
# Nitelik Okuma ve Atama İşlemleri
# ---------------------------------------------------------------------------

SABIT_IPUCU = "Değeri değişecekse tanımından `sabit` sözcüğünü kaldır, değişmeyecekse yeni değere başka bir ad ver."
NOKTA_ERISIMI_IPUCU = "Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."
NOKTA_CAGRISI_IPUCU = "Nokta çağrısı yalnızca kalıp metotları ve tanımlı işlevler içindir: 'x.f(a)', 'f(x, a)' demektir."
SOZLUK_NOKTA_CAGRISI_IPUCU = "Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir."


def nitelik_al(nesne, ad):
    """Nesneden izin verilen kurallarla nitelik okur."""
    tur = type(nesne).__name__
    if hasattr(nesne, "nitelik_getir"):
        return nesne.nitelik_getir(ad)
    elif tur in ("KalipNesnesi", "_p_KalipNesnesi") or (hasattr(nesne, "metotlar") and hasattr(nesne, "alan_adlari")):
        if ad in nesne.metotlar:
            return nesne.metotlar[ad]
        raise CalismaZamaniHatasi(f"'{nesne.ad}' kalıbında '{ad}' metodu bulunamadı.")
    elif tur == "AriGorevi":
        if ad == "bekle":
            return nesne.bekle
        elif ad in ("bitti_mi", "bittiMi"):
            return nesne.bitti_mi
        elif ad in ("sonuç", "sonuc"):
            return nesne.sonuc
        raise CalismaZamaniHatasi(
            f"Arı görevinde '{ad}' özelliği bulunamadı. (Kullanılabilir: bekle, bitti_mi, sonuç)"
        )
    elif tur == "PetekKuyrugu":
        if ad in ("koy", "ekle"):
            return nesne.koy
        elif ad in ("al", "getir"):
            return nesne.al
        elif ad in ("boyut", "uzunluk"):
            return nesne.boyut
        elif ad in ("bos_mu", "bosMu", "boş_mu", "boşMu"):
            return nesne.bos_mu
        raise CalismaZamaniHatasi(
            f"Petek kuyruğunda '{ad}' özelliği bulunamadı. (Kullanılabilir: koy, al, boyut, boş_mu)"
        )
    elif isinstance(nesne, ModulNesnesi):
        return nesne.uye_oku(ad)
    elif isinstance(nesne, dict):
        raise CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; sözlük["{ad}"] yaz.',
            ipucu=NOKTA_ERISIMI_IPUCU
        )
    else:
        hata = CalismaZamaniHatasi(f"'{turkce_tur_adi(nesne)}' nesnesinde nitelik erişimi yapılamaz.",
                                   ipucu=BOS_IPUCU if nesne is None else None)
        hata.nokta_ipucu_alir = nesne is not None  # boş alıcıda sorun ad değil değerdir
        raise hata


# Kalıp örneği olmayan nesnelerin (arı görevi, petek kuyruğu) nitelik_al'ın tanıdığı üyeleri
YERLESIK_NESNE_UYELERI = ("bekle", "bitti_mi", "bittiMi", "sonuç", "sonuc", "koy", "ekle", "al", "getir", "boyut",
                          "uzunluk", "bos_mu", "bosMu", "boş_mu", "boşMu")


def nitelik_ata(nesne, ad, deger):
    """Nesneye izin verilen kurallarla nitelik atar."""
    if hasattr(nesne, "nitelik_ata"):
        return nesne.nitelik_ata(ad, deger)
    elif isinstance(nesne, ModulNesnesi):
        return nesne.uye_yaz(ad, deger)
    elif isinstance(nesne, dict):
        raise CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; sözlük["{ad}"] yaz.',
            ipucu=NOKTA_ERISIMI_IPUCU
        )
    else:
        raise CalismaZamaniHatasi(f"'{turkce_tur_adi(nesne)}' nesnesine nitelik ataması yapılamaz.",
                                  ipucu=BOS_IPUCU if nesne is None else None)


# ---------------------------------------------------------------------------
# Hata Metni Dönüşümü
# ---------------------------------------------------------------------------

def hata_metni(istisna):
    """Bir istisnadan (Exception) Petek yakala bloğuna aktarılacak hata metnini üretir."""
    if isinstance(istisna, CalismaZamaniHatasi):
        return istisna.mesaj
    if isinstance(istisna, NameError):
        ad = getattr(istisna, "name", None)
        if not ad:
            m = re.search(r"name '([^']+)' is not defined", str(istisna))
            if not m:
                m = re.search(r"free variable '([^']+)'", str(istisna))
            if not m:
                m = re.search(r"cannot access (?:free variable |local variable )?'([^']+)'", str(istisna))
            if not m:
                m = re.search(r"'([^']+)'", str(istisna))
            ad = m.group(1) if m else "bilinmeyen"
        if ad.startswith("_pvar_"):
            ad = ad[6:]
        elif ad.endswith("_") and (ad[:-1] in ("match", "case", "type") or ad[:-1].startswith("_")):
            ad = ad[:-1]
        return f"'{ad}' adında bir değişken veya işlev tanımlanmamış."
    return istisna_turkce(istisna)


# ---------------------------------------------------------------------------
# Eşzamanlılık ve Kuyruk Nesneleri
# ---------------------------------------------------------------------------

def _kalan_sure(bitis_zamani):
    """Bitiş zamanına kalan saniye; zaman sınırı yoksa None."""
    if bitis_zamani is None:
        return None
    return max(0.0, bitis_zamani - time.monotonic())


def _bekleme_siniri(sure, bitis_zamani):
    """Arıyı ya da kuyruğu bekleme süresi: her sayı olur, eksi süre beklemez, boşsa sınırsızdır; programın süre sınırını aşmaz."""
    kalan = _kalan_sure(bitis_zamani)
    if sure is None:
        return kalan
    if not isinstance(sure, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Bekleme süresi bir sayı olmalıdır.", sure)
    try:
        saniye = min(max(0.0, float(sure)), threading.TIMEOUT_MAX)
    except OverflowError:
        saniye = threading.TIMEOUT_MAX
    return saniye if kalan is None else min(saniye, kalan)


def genis_veri_yigininda(islev, *argumanlar):
    """islev(*argumanlar)'ı büyük bir CPython veri yığını parçasının içinde çalıştırır (açıklama aşağıda)."""
    return islev(*argumanlar)


# CPython 3.11+ Python çerçevelerini iş parçacığı başına 16 KB'lık "veri yığını" parçalarında tutar ve bir parçanın ilk
# çerçevesi dönünce parçayı hemen bırakır (munmap). Özyineleme derinliği bir parça sınırında gidip geldikçe her geçişte
# parça yeniden eşlenir: yorumlayıcıda fib(27) 2 sn'yi aşan sistem süresi harcıyordu ve hangi programın sınıra denk
# geleceği çağrı başına çerçeve düzeniyle değişiyordu. Bu çerçevenin değer yığını (~550 KB) CPython'u 1 MB'lık
# bir parça ayırmaya zorlar; program onun üstünde çalışır ve ~490 KB yığın derinliğine dek parça sınırına değmez. Bayt kodu
# bu alanı kullanmaz, dokunulmayan sayfalar belleğe (RSS) yansımaz. Python 3.10'da veri yığını yoktur; zararsızdır.
genis_veri_yigininda.__code__ = genis_veri_yigininda.__code__.replace(co_stacksize=70000)


def arinin_isi(islev):
    """arı_başlat'a verilen işlev. Yerleşik işleve yanlış argüman verilirse ileti doğrudan çağrıdakiyle aynı olur."""
    if not callable(islev):
        raise CalismaZamaniHatasi(
            f"'arı_başlat' işlevinin ilk argümanı bir işlev olmalıdır, {turkce_tur_adi(islev)} verildi.",
            ipucu="İşlevi parantezsiz ver, argümanlarını ardından yaz: arı_başlat(topla, 2, 3)"
        )
    ad, parametreler = getattr(islev, "_petek_bilgi", None) or (None, ())
    if ad is None:
        return islev
    adlar = [p for p, _v in parametreler]
    varsayilanlar = {p: (lambda v=v: v) for p, v in parametreler if v is not _get_varsayilan_yok()}

    def yerlesik_isi(*argumanlar):
        baglanan = parametreleri_bagla(ad, adlar, varsayilanlar, argumanlar, [])
        return islev(*[baglanan[p] for p in adlar])
    return yerlesik_isi


ARI_BASLAMADI = "Yeni arı başlatılamadı: aynı anda çok fazla arı uçuyor."
ARI_BASLAMADI_IPUCU = "Yenisini başlatmadan önce uçanların işini bitirmesini bekle: arı.bekle()"
ARI_KENDISI = "Arı kendi işinin bitmesini bekleyemez."
ARI_KENDISI_IPUCU = "'bekle' çağrısını arıyı başlatan yere yaz."

# Arının çağırdığı çıkış(kod) bütün programı bitirir: komut satırı (ana.py) buraya süreci bitiren işlevi koyar. Boşken (kabuk,
# defter, sınama) istek arının hatası gibi saklanır, 'bekle' ile bekleyene geçer.
aridan_cikis = None
_ARI_IS_PARCACIGI = "petek-arısı"


def ari_uciyor_mu():
    """İşini bitirmemiş arı var mı?"""
    return any(t.name == _ARI_IS_PARCACIGI for t in threading.enumerate())


_uyku_kilidi = threading.Lock()
_uyuyanlar = []  # [uyanacağı an, sıra no, Event]: bekle(saniye) içindekiler, uyanma sırasıyla
_uyku_no = itertools.count()


def dinlen(saniye):
    """bekle(saniye). Arılar uçarken aynı anlarda uyanacaklardan önce beklemeye başlayan önce sürer."""
    if not ari_uciyor_mu():
        time.sleep(saniye)
        return
    ben = [time.monotonic() + saniye, next(_uyku_no), threading.Event()]
    with _uyku_kilidi:
        bisect.insort(_uyuyanlar, ben)
    try:
        time.sleep(saniye)
        while True:
            with _uyku_kilidi:
                if _uyuyanlar[0] is ben:
                    break
                ben[2].clear()
            ben[2].wait()
    finally:
        with _uyku_kilidi:
            _uyuyanlar.remove(ben)
            if _uyuyanlar:
                _uyuyanlar[0][2].set()


class AriGorevi:
    """Eşzamanlı çalışan arka plan işçi arı görevi."""
    def __init__(self, hedef_islev, argumanlar=None, ad=None, bitis_zamani=None):
        self.hedef_islev = hedef_islev
        self.argumanlar = argumanlar or []
        self.ad = ad or "İşçi Arı"
        self._bitis_zamani = bitis_zamani
        self._sonuc = None
        self._hata = None
        self._bitti = False
        # Kural 8: arıyı başlatan iş parçacığının etkin kovan tablolarındaki ataları ve yükleme yığını aktarılır;
        # yüklenmekte olan kovana erişimde kilitlenme yerine 6. kural uygulanır.
        me = threading.get_ident()
        self._ari_kalitim = [
            (t, t._ata_tidler_al() | {me}, tuple(t._etkin_yigin()))
            for t in list(_aktif_tablolar_al())
        ]
        self._thread = threading.Thread(target=self._calistir, name=_ARI_IS_PARCACIGI, daemon=True)
        try:
            with genis_c_yigini():
                self._thread.start()
        except RuntimeError:  # adres alanı kısıtlı (ulimit -v): olağan yığınla dene
            try:
                self._thread.start()
            except RuntimeError:
                raise CalismaZamaniHatasi(ARI_BASLAMADI, ipucu=ARI_BASLAMADI_IPUCU) from None

    def _calistir(self):
        for t, ata_tidler, ata_yollar in self._ari_kalitim:
            t._yerel.ata_tidler = ata_tidler
            t._yerel.ata_yollar = ata_yollar
            t._yerel.yollar = []
            _aktif_tablolar_al().add(t)
        try:
            self._sonuc = genis_veri_yigininda(self.hedef_islev, *self.argumanlar)
        except SystemExit as e:
            if aridan_cikis is not None:
                aridan_cikis(e.code)
            self._hata = e
        except Exception as e:
            self._hata = e
        finally:
            for t, _, _ in self._ari_kalitim:
                _aktif_tablolar_al().discard(t)
            self._bitti = True

    def bekle(self, zaman_asimi=None):
        """Arının kovana dönmesini ve sonucunu getirmesini bekler."""
        if self._thread is threading.current_thread():
            raise CalismaZamaniHatasi(ARI_KENDISI, ipucu=ARI_KENDISI_IPUCU)
        self._thread.join(timeout=_bekleme_siniri(zaman_asimi, self._bitis_zamani))
        if self._hata is not None:
            raise self._hata
        return self._sonuc

    def bitti_mi(self):
        return self._bitti

    def sonuc(self):
        return self._sonuc

    def __deepcopy__(self, memo):  # kopyalanan dizi ya da nesne aynı arıyı gösterir (işlev gibi)
        return self

    def __repr__(self):
        durum = "tamamlandı" if self._bitti else "uçuyor..."
        return f"<Arı {self.ad} [{durum}]>"


class PetekKuyrugu:
    """Arılar arasında iş parçacığı güvenli veri aktarım peteği."""
    def __init__(self, kapasite=0, bitis_zamani=None):
        goz = tamsayiya_donustur(kapasite)
        if goz is None:
            raise sayi_beklenir("Kuyruğun kapasitesi bir tam sayı olmalıdır.", kapasite)
        self._kuyruk = queue.Queue(maxsize=goz)
        self._bitis_zamani = bitis_zamani

    def koy(self, oge):
        try:
            self._kuyruk.put(oge, timeout=_kalan_sure(self._bitis_zamani))
        except queue.Full:
            # Yalnızca zaman sınırı dolarken olur; sıradaki adımda zaman aşımı hatası verilir
            return None
        return oge

    def ekle(self, oge):
        return self.koy(oge)

    def al(self, bekle=True, zaman_asimi=None):
        sinir = _bekleme_siniri(zaman_asimi, self._bitis_zamani)
        try:
            return self._kuyruk.get(block=dogru_mu(bekle), timeout=sinir)
        except queue.Empty:
            return None

    def bos_mu(self):
        return self._kuyruk.empty()

    def boyut(self):
        return self._kuyruk.qsize()

    def __deepcopy__(self, memo):  # kopyalanan nesne aynı kuyruğu gösterir: arılar arasında paylaşılan şey odur
        return self

    def __repr__(self):
        return f"<Petek kuyruğu göz_sayısı={self._kuyruk.qsize()}>"


# ---------------------------------------------------------------------------
# Parametre Bağlama ve Kendiliğinden Kurucu (Öneri 7.3)
# ---------------------------------------------------------------------------

_yerlesik_varsayilan_yok = None

def _get_varsayilan_yok():
    global _yerlesik_varsayilan_yok
    if _yerlesik_varsayilan_yok is None:
        try:
            from petek.yerlesik import _VARSAYILAN_YOK
            _yerlesik_varsayilan_yok = _VARSAYILAN_YOK
        except ImportError:
            _yerlesik_varsayilan_yok = object()
    return _yerlesik_varsayilan_yok


# ---------------------------------------------------------------------------
# Parametre Bağlama ve Ad Çözme (İşlev ve Kalıp Çağrıları İçin Tek Anlam Kaynağı)
# ---------------------------------------------------------------------------

def hal_eki_parametre_esle(arg_ad, parametreler):
    """
    Çağrı yerindeki bir argüman adını (örn. 'kaynaktan', 'hedefe', 'diziye', 'noktayı'),
    işlev veya kalıp parametre listesiyle ('kaynak' veya 'kaynaktan', 'hedef' veya 'hedefe' vb.)
    eşleştirir. Eşleşen parametre adını veya eşleşme yoksa None döndürür.
    """
    if not isinstance(arg_ad, str):
        return None
    param_listesi = list(parametreler or ())
    if not param_listesi:
        return None

    # 1. Birebir eşleşme
    if arg_ad in param_listesi:
        return arg_ad

    # 2. ASCII katlama ile eşleştir
    katlanmis = ascii_katla(arg_ad)
    eslesmeler = [p for p in param_listesi if ascii_katla(p) == katlanmis]
    if eslesmeler:
        return eslesmeler[0]

    # 3. Hal eki / morfolojik kök adayları ile eşleştir (Öneri 11.1 + iki yönlü kök eşleme)
    kucuk_esleme = {turkce_kucuk(p): p for p in param_listesi}
    ascii_esleme = {}
    kok_kucuk_esleme = {}
    kok_ascii_esleme = {}
    for p in param_listesi:
        ak = ascii_katla(p)
        if ak not in ascii_esleme:
            ascii_esleme[ak] = p
        for p_kok in turkce_kok_adaylari(p):
            kok_kucuk_esleme.setdefault(p_kok, p)
            kok_ascii_esleme.setdefault(ascii_katla(p_kok), p)
        for p_ak_kok in turkce_kok_adaylari(ak):
            kok_ascii_esleme.setdefault(p_ak_kok, p)

    kok_adaylari = turkce_kok_adaylari(arg_ad)
    for kok in kok_adaylari:
        if kok in kucuk_esleme:
            return kucuk_esleme[kok]

    ascii_kokler = [ascii_katla(k) for k in kok_adaylari] + turkce_kok_adaylari(katlanmis)
    for ak_kok in ascii_kokler:
        if ak_kok in ascii_esleme:
            return ascii_esleme[ak_kok]

    # 4. İki yönlü kök eşleşmesi (parametre hal ekli tanımlanmışsa: örn. param 'kaynaktan', çağrı 'kaynak' veya 'kaynağa')
    arg_kucuk = turkce_kucuk(arg_ad)
    if arg_kucuk in kok_kucuk_esleme:
        return kok_kucuk_esleme[arg_kucuk]
    if katlanmis in kok_ascii_esleme:
        return kok_ascii_esleme[katlanmis]

    for kok in kok_adaylari:
        if kok in kok_kucuk_esleme:
            return kok_kucuk_esleme[kok]
    for ak_kok in ascii_kokler:
        if ak_kok in kok_ascii_esleme:
            return kok_ascii_esleme[ak_kok]

    return None


def arguman_adini_coz(arg_ad, parametreler, islev_adi=None, tur_adi=None):
    """
    Adlı argümanın (arg_ad) parametre listesindeki (parametreler) karşılığını çözer.
    Eşleşme sırası:
    1. Birebir eşleşme
    2. ASCII katlama (büyük/küçük harf ve Türkçe harf toleransı)
    3. Hal eki / morfolojik kök adayları (örn. 'bitişe' -> 'bitiş', 'elemanı' -> 'eleman')

    Döndürür: (eslesen_parametre, ipucu)
    Eşleşme varsa: (hedef_p, None)
    Eşleşme yoksa: (None, ipucu_metni)
    """
    param_listesi = list(parametreler)
    eslesen = hal_eki_parametre_esle(arg_ad, param_listesi)
    if eslesen is not None:
        return eslesen, None

    # Eşleşme bulunamadı, ipucu üret
    benzerler = difflib.get_close_matches(arg_ad, param_listesi, n=1, cutoff=0.5)
    if not benzerler:
        katlanmis_harita = {ascii_katla(p): p for p in param_listesi}
        m = difflib.get_close_matches(ascii_katla(arg_ad), list(katlanmis_harita.keys()), n=1, cutoff=0.5)
        if m:
            benzerler = [katlanmis_harita[m[0]]]

    if benzerler:
        ipucu = f"Parametreler: {', '.join(param_listesi)}. {oneri_cumlesi(benzerler[0])}"
    else:
        if islev_adi:
            tur_str = f" {tur_adi}" if tur_adi else " işlevinin"
            ipucu = f"'{islev_adi}'{tur_str} parametreleri: {', '.join(param_listesi)}"
        else:
            ipucu = f"Geçerli parametreler: {', '.join(param_listesi)}"

    return None, ipucu


def parametreleri_bagla(
    islev_adi,
    parametreler,
    varsayilan_hesaplayicilar=None,
    argumanlar=(),
    adli_argumanlar=(),
    satir=0,
    sutun=0,
    dosya_adi="<kod>",
    kaynak_kod="",
    is_kalip=False,
    zorunlu_denetle=None,
    konumsal_argumanlar=None,
    varsayilanlar=None,
    cagri_satir=None,
    cagri_sutun=None,
):
    """
    Petek işlev ve kurucu çağrıları için tek parametre bağlama kaynağı.
    Konumsal ve adlı argümanları parametrelere eşleştirir, varsayılanları
    hesaplayıcılar (thunk) aracılığıyla değerlendirir ve hata kontrollerini yürütür.
    AST düğümlerine bağımlı DEĞİLDİR.
    """
    if konumsal_argumanlar is not None and not argumanlar:
        argumanlar = konumsal_argumanlar
    if varsayilanlar is not None and varsayilan_hesaplayicilar is None:
        varsayilan_hesaplayicilar = varsayilanlar
    elif varsayilan_hesaplayicilar is None:
        varsayilan_hesaplayicilar = {}

    if cagri_satir is not None:
        satir = cagri_satir
    if cagri_sutun is not None:
        sutun = cagri_sutun

    if zorunlu_denetle is None:
        zorunlu_denetle = not is_kalip

    beklenen_sayi = len(parametreler)
    verilen_konumsal = len(argumanlar)

    # Sıcak yol: Adlı argüman yok ve konumsal argüman sayısı parametre sayısıyla tam eşleşiyor
    if not adli_argumanlar and verilen_konumsal == beklenen_sayi:
        return dict(zip(parametreler, argumanlar))

    tur_adi = "kalıbının" if is_kalip else "işlevinin"
    verilen_toplam = verilen_konumsal + len(adli_argumanlar)

    # 1. Fazla konumsal argüman denetimi
    if verilen_konumsal > beklenen_sayi:
        if is_kalip:
            raise CalismaZamaniHatasi(
                f"'{islev_adi}' kalıbı en fazla {beklenen_sayi} parametre kabul ediyor, ancak {verilen_toplam} verildi.",
                satir=satir,
                sutun=sutun,
                dosya_adi=dosya_adi,
                kaynak_kod=kaynak_kod,
                ipucu=f"Parametreler: {', '.join(parametreler)}"
            )
        else:
            raise CalismaZamaniHatasi(
                f"'{islev_adi}' işlevi {beklenen_sayi} parametre bekliyor, ancak {verilen_toplam} verildi.",
                satir=satir,
                sutun=sutun,
                dosya_adi=dosya_adi,
                kaynak_kod=kaynak_kod,
                ipucu=f"İşlevin tanımı: {islev_adi}({', '.join(parametreler)})"
            )

    baglanan = {}
    atananlar = set()

    # 2. Konumsal argümanları eşleştir
    for i in range(verilen_konumsal):
        p_ad = parametreler[i]
        baglanan[p_ad] = argumanlar[i]
        atananlar.add(p_ad)

    # 3. Adlı argümanları eşleştir
    if adli_argumanlar:
        for adli in adli_argumanlar:
            arg_ad = adli[0]
            deger = adli[1]
            arg_sat = adli[2] if len(adli) > 2 else 0
            arg_sut = adli[3] if len(adli) > 3 else 0

            sat = arg_sat or satir
            sut = arg_sut or sutun

            hedef_p, ipucu = arguman_adini_coz(arg_ad, parametreler, islev_adi=islev_adi, tur_adi=tur_adi)

            # Bilinmeyen parametre adı
            if hedef_p is None:
                raise CalismaZamaniHatasi(
                    f"'{islev_adi}' {tur_adi} '{arg_ad}' adlı bir parametresi yok.",
                    satir=sat,
                    sutun=sut,
                    dosya_adi=dosya_adi,
                    kaynak_kod=kaynak_kod,
                    ipucu=ipucu
                )

            # Aynı parametreye birden fazla değer verilmesi
            if hedef_p in atananlar:
                raise CalismaZamaniHatasi(
                    f"'{islev_adi}' {tur_adi} '{hedef_p}' parametresine birden fazla değer verildi.",
                    satir=sat,
                    sutun=sut,
                    dosya_adi=dosya_adi,
                    kaynak_kod=kaynak_kod,
                    ipucu=f"Parametreler: {', '.join(parametreler)}"
                )

            baglanan[hedef_p] = deger
            atananlar.add(hedef_p)

    # 4. Kalan parametrelerin varsayılan değerlerini değerlendir veya eksik hatası ver
    varsayilan_yok = _get_varsayilan_yok()
    for p in parametreler:
        if p not in atananlar:
            if p in varsayilan_hesaplayicilar:
                hesaplayici = varsayilan_hesaplayicilar[p]
                if hesaplayici is not varsayilan_yok:
                    baglanan[p] = hesaplayici() if callable(hesaplayici) else hesaplayici
                    atananlar.add(p)
                    continue

            if zorunlu_denetle:
                raise CalismaZamaniHatasi(
                    f"'{p}' parametresine değer verilmedi.",
                    satir=satir,
                    sutun=sutun,
                    dosya_adi=dosya_adi,
                    kaynak_kod=kaynak_kod,
                    ipucu=f"'{islev_adi}' {tur_adi} parametreleri: {', '.join(parametreler)}"
                )

    return baglanan


def kurucu_alanlari_bagla(
    kalip_adi,
    alan_adlari,
    argumanlar=(),
    adli_argumanlar=(),
    satir=0,
    sutun=0,
    dosya_adi="<kod>",
    kaynak_kod=""
):
    """Kalıpların kendiliğinden kurucusu için alan bağlama işlevi."""
    return parametreleri_bagla(
        islev_adi=kalip_adi,
        parametreler=alan_adlari,
        varsayilan_hesaplayicilar=None,
        argumanlar=argumanlar,
        adli_argumanlar=adli_argumanlar,
        satir=satir,
        sutun=sutun,
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        is_kalip=True,
        zorunlu_denetle=False
    )


# ---------------------------------------------------------------------------
# Tanımsız Ad Hatası ve Güvenli Mod / Kapsam / Modül Yardımcıları
# ---------------------------------------------------------------------------

# Web oyun alanı gibi güvenli modda kapatılan, dosyaya / klavyeye / sisteme erişen işlevler
_TEMEL_GUVENLI_MODDA_KAPALI = {
    "dosya_oku", "dosya_yaz", "dosya_ekle", "dosya_var_mı", "dosya_sil",
    "dosya_bayt_oku", "dosya_bayt_yaz", "dosya_bilgisi", "dosya_kopyala", "dosya_taşı",
    "sembolik_bağ_oluştur", "sembolik_bağ_oku",
    "klasör_listele", "klasör_oluştur",
    "argümanlar", "ortam_al", "çıkış", "hata_yaz", "komut_çalıştır",
    "süreç_başlat", "süreç_yaz", "süreç_oku", "süreç_girdiyi_kapat", "süreç_bitir",
    "http_dinle", "http_bekle", "http_başlık", "http_gövde", "http_yanıt_başlığı", "http_yanıtla", "http_dosya_gönder", "http_kapat",
    "petek_oku", "petek_yaz", "çizim_kaydet", "temizle", "oku", "girdi",
    "sayı_oku", "csv_oku",
}
GUVENLI_MODDA_KAPALI = {es for ad in _TEMEL_GUVENLI_MODDA_KAPALI for es in (ad, ascii_katla(ad))}


# Ad önerisinde değer konumunda aday olan dil sabitleri: anahtar kelime olduklarından ortamda ad olarak bulunmazlar
# ('dogr' -> 'doğru'). Çağrılamadıkları için çağrı hedefinde önerilmezler ('dogr(5)' -> 'doğrula').
DIL_SABITLERI_ONERI = ("doğru", "yanlış", "boş")


def nitelik_bulunamadi_ipucu(ad, mevcut):
    """Kalıp örneğinde bulunmayan özellik/metot ipucu: varsa en yakın ad önerisi ve örnekteki adların listesi
    (yorumlayıcı, --hızlı, derleyici ve tarayıcı motoru aynı metni üretir)."""
    ipucu = f"Mevcut özellikler: {metne(list(mevcut))}"
    oneri = en_yakin_aday(ad, mevcut)
    return ipucu if oneri is None else f"{oneri_cumlesi(oneri)} {ipucu}"


def modul_ogesi_onerisi(ad, adlar):
    """Modülde bulunmayan öge için en yakın adın öneri cümlesi (yoksa None). Adlar sıralanır: eşit puanda öneri,
    derleyicinin bildiği ad sırasına bağlı kalmaz."""
    oneri = en_yakin_aday(ad, sorted(a for a in adlar if isinstance(a, str)))
    return None if oneri is None else oneri_cumlesi(oneri)


def modul_disi_ipucu(ad):
    """'m.ad(...)' çağrısının ipucu: 'ad' modülde yok, ama modülün dışında o adda görünen bir işlev var. Modül bir ad
    alanıdır; UFCS onu öteki değerler gibi ilk argüman yapıp dışarıdaki işlevi çağırmaz."""
    return f"'{ad}' modülün dışında tanımlı: başına modülün adını yazma, {ad}(...)."


def nitelik_bulunamadi_hatasi(kalip_adi, ad, mevcut, satir=None, sutun=None, dosya_adi=None, kaynak_kod=None, olusmamis=False):
    """'Kişi' nesnesinde 'yass' adında bir özellik veya metot bulunamadı. + öneri ve mevcut adlar.
    mevcut: örneğin alanları (eklenme sırasıyla), ardından kalıbın metotları. olusmamis: ad kalıbın alanı, ama nesne
    kurulurken sırası gelmeden okundu."""
    return CalismaZamaniHatasi(
        f"'{kalip_adi}' nesnesinde '{ad}' adında bir özellik veya metot bulunamadı.",
        satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        ipucu=olusmamis_alan_ipucu(ad) if olusmamis else nitelik_bulunamadi_ipucu(ad, mevcut)
    )


def olusmamis_alan_ipucu(ad):
    """Nesne kurulurken henüz oluşmamış alanı okuyan başlangıç değerinin ipucu."""
    return f"'{ad}' alanı burada henüz oluşmadı: alan, başlangıç değeri verildiği satırda oluşur ({ad} = ...)."


def kalip_uyesi_ipucu(ad, alanlar, metotlar, alan_baslangici=False):
    """Metot içinde 'bu.' yazılmadan kullanılan alan ya da metot adının ipucu; kalıbın böyle bir üyesi yoksa None.
    alan_baslangici: ad, bir alanın başlangıç değerinde geçiyor (önceki alanlar orada yalın adla da okunur)."""
    if ad in metotlar:
        return f"'{ad}' bu kalıbın metodu; {'' if alan_baslangici else 'metot içinde '}'bu.{ad}(...)' diye çağrılır."
    if ad in alanlar:
        return olusmamis_alan_ipucu(ad) if alan_baslangici else f"'{ad}' bu kalıbın alanı; metot içinde 'bu.{ad}' diye yazılır."
    return None


def ozel_ad_ipucu(ad, cagri_mi=False):
    """Kalıplarla ilgili özel sözcüklerin tanımsız ad ipucu: 'k = yeni Kişi()' ve kalıbın dışında kullanılan 'bu'; yoksa None."""
    if turkce_kucuk(ad) in ("yeni", "new") and not cagri_mi:
        return f"Nesne oluştururken '{ad}' yazılmaz: kalıbı işlev gibi çağırmak yeter, örneğin k = Kişi()."
    if ad in ("bu", "kendisi"):
        return f"'{ad}', kalıbın metotlarında nesnenin kendisini gösterir; kalıbın dışında tanımlı değildir."
    return None


def ingilizce_ipucu(ad, cagri_mi=False):
    """Başka dillerden alışılmış adın Petek karşılığı ("Petek'te `len` yerine `uzunluk` kullanılır."); yoksa None."""
    kucuk = turkce_kucuk(ad)
    if kucuk in INGILIZCE_SOZLUK:
        return f"Petek'te `{kucuk}` yerine `{INGILIZCE_SOZLUK[kucuk]}` kullanılır."
    karsilik = INGILIZCE_CAGRILAR.get(ascii_katla(kucuk)) if cagri_mi else None
    return karsilik and f"Petek'te `{ad}` yerine `{karsilik}` kullanılır."


def nokta_ipucu(ad, islevler, kaliplar=(), cagri_mi=True, sozluk_mu=False, degisken_mi=False):
    """Kalıp örneği olmayan alıcıda bulunamayan 'x.ad(...)' ya da (cagri_mi=False) 'x.ad'ın ipucu; yorumlayıcı, --hızlı,
    derleyici, denetleyici ve tarayıcı motoru aynı metni üretir. islevler: o noktada görünen çağrılabilir adlar; kaliplar:
    'ad' adlı metodu (okumada alanı) olan görünen kalıplar; degisken_mi: ad, işlev tutmayan bir değişkenin adı."""
    genel = SOZLUK_NOKTA_CAGRISI_IPUCU if sozluk_mu and cagri_mi else NOKTA_CAGRISI_IPUCU if cagri_mi else NOKTA_ERISIMI_IPUCU
    kucuk = ascii_katla(turkce_kucuk(ad))
    karsilik = INGILIZCE_SOZLUK.get(kucuk) or INGILIZCE_CAGRILAR.get(kucuk)
    if not cagri_mi and ad in islevler:
        oneri = f"'{ad}' bir işlev: noktadan sonra parantezle çağrılır, '.{ad}()'."
    elif kaliplar:
        k = sorted(f"'{kalip}'" for kalip in set(kaliplar))
        uye = "metodu" if cagri_mi else "alanı"
        oneri = (f"'{ad}', {k[0]} kalıbının {uye}: noktadan önce bu kalıptan bir nesne olmalı." if len(k) == 1 else
                 f"'{ad}', {', '.join(k[:-1])} ve {k[-1]} kalıplarının {uye}: noktadan önce bu kalıplardan bir nesne olmalı.")
    elif degisken_mi or ad in islevler:   # derleyicide görünen işlev değişkeni hata anında işlev tutmuyordur
        oneri = islev_degil_ipucu(ad) if cagri_mi and islev_degil_ipucu(ad) != islev_degil_ipucu() else None
    elif karsilik in islevler or (karsilik and "(" in karsilik):
        oneri = f"Petek'te `{ad}` yerine `{karsilik}{'' if cagri_mi or '(' in karsilik else '()'}` kullanılır."
    else:
        oneri = en_yakin_oner(ad, sorted(islevler)) if cagri_mi else None
    if oneri is None:
        return genel
    return f"{oneri} {genel}" if sozluk_mu else oneri


def nokta_hatasi_ipucu(ad, alici, gorunen, cagri_mi=True):
    """nokta_ipucu'nun çalışma anı hâli. gorunen: hatanın oluştuğu yerde görünen adlar ve değerleri."""
    sozluk_mu = isinstance(alici, dict)
    if sozluk_mu and ad in alici:  # s.ad yerine s["ad"]: iletinin önerdiği yazım doğru
        return SOZLUK_NOKTA_CAGRISI_IPUCU if cagri_mi else NOKTA_ERISIMI_IPUCU

    def uyeler(kalip):
        return kalip.metotlar if cagri_mi else [*kalip.alan_adlari, *kalip.eklenen_alanlar]

    return nokta_ipucu(
        ad, {a for a, deger in gorunen.items() if callable(deger)},
        [getattr(k, "gorunen_ad", None) or k.ad for k in gorunen.values()
         if hasattr(k, "metotlar") and hasattr(k, "alan_adlari") and ad in uyeler(k)],
        cagri_mi, sozluk_mu, degisken_mi=ad in gorunen
    )


def tirnak_ipucu(ad):
    """Benzeri de olmayan tanımsız adın ipucu: s[ad] ve {ad: 1} yazımında tırnak unutulmuş olabilir."""
    return f'Bunu metin olarak yazmak istediysen tırnak içine al: "{ad}"'


def tanimsiz_ad_hatasi(ad, adaylar=None, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod="", cagri_mi=False, uye_ipucu=None):
    """Tanımsız ad için Türkçe ipuçları ve öneriler içeren CalismaZamaniHatasi nesnesi üretir.
    uye_ipucu: ad, içinde bulunulan metodun kalıbında bir üyeyse kalip_uyesi_ipucu'nun ipucu."""
    ad_kucuk = turkce_kucuk(ad)
    ad_ascii = ascii_katla(ad_kucuk)

    from petek.yerlesik import EGITIMDE_YASAK_SISTEM_DONUSUMLERI, SISTEM_SAR_DOY_ISLEVLERI

    if ad_kucuk == "eklen":
        return CalismaZamaniHatasi(
            "'eklen' işlevi 0.7.0 sürümünde kaldırıldı.",
            satir=satir if satir else None,
            sutun=sutun if sutun else None,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak_kod,
            ipucu="Liste değil eleman eklenir ('liste eklendi' denmez). Yerinde eklemek için 'ekle(l, x)' ya da 'l.ekle(x)', yeni kopya için 'ekli(l, x)' yaz."
        )

    if ad_kucuk in EGITIMDE_YASAK_SISTEM_DONUSUMLERI or ad_ascii in EGITIMDE_YASAK_SISTEM_DONUSUMLERI:
        return CalismaZamaniHatasi(
            f"'{ad}' dönüşümü yalnızca sistem kipinde var.",
            satir=satir if satir else None,
            sutun=sutun if sutun else None,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak_kod,
            ipucu="Dosyanın başına '# kip: sistem' yaz."
        )

    if ad_kucuk in SISTEM_SAR_DOY_ISLEVLERI or ad_ascii in SISTEM_SAR_DOY_ISLEVLERI:
        return CalismaZamaniHatasi(
            f"'{ad}' işlevi yalnızca sistem kipinde var.",
            satir=satir if satir else None,
            sutun=sutun if sutun else None,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak_kod,
            ipucu="Dosyanın başına '# kip: sistem' yaz."
        )

    ipucu = uye_ipucu or ozel_ad_ipucu(ad, cagri_mi) or ingilizce_ipucu(ad, cagri_mi)
    if not ipucu:
        if adaylar:
            if not cagri_mi:
                adaylar = list(adaylar) + [s for s in DIL_SABITLERI_ONERI if s not in adaylar]
            ipucu = en_yakin_oner(ad, adaylar)
        if not ipucu and not cagri_mi:
            ipucu = tirnak_ipucu(ad)

    return CalismaZamaniHatasi(
        f"'{ad}' adında bir değişken veya işlev tanımlanmamış.",
        satir=satir if satir else None,
        sutun=sutun if sutun else None,
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        ipucu=ipucu
    )


def ozyineleme_iletisi(ad):
    """Kullanıcı işlevi Python özyineleme sınırını doldurdu: (ileti, ipucu); yorumlayıcı ve --hızlı aynı."""
    return (f"'{ad}' işlevi kendini çok fazla çağırdı, program durduruldu.",
            "Durma koşulu eksik olabilir mi? Özyinelemeli işlev, kendini yeniden çağırmadan önce "
            "'eğer n <= 1 ise döndür 1' gibi bir bitiş durumunu denetlemelidir.")


def derinlik_siniri_iletisi(ad):
    """Yerleşik işlev çalışırken Python özyineleme sınırı doldu: (ileti, ipucu). Genellikle çok derin iç içe
    bir yapıdır (yazdırma, karşılaştırma); kullanıcının işlevi kendini çağırmadığı için 'kendini çok fazla
    çağırdı' denmez. Yerleşik üzerinden dönen özyineleme (ör. işlevi kendini 'eşle' ile çağıran) de buraya düşer."""
    return (f"'{ad}' çalışırken iç içe yapı ya da çağrı derinliği sınırı aşıldı, program durduruldu.",
            "Çok derin iç içe bir liste ya da sözlük, ya da kendini durmadan çağıran bir işlev olabilir. "
            "Yapıyı daha az iç içe kur ya da özyinelemenin durma koşulunu denetle.")


# Çağrılan değerin türüne göre: 2(x + 1) çarpma, liste(0) öğe okuma sanılmıştır
ISLEV_DEGIL_IPUCLARI = {
    "sayı": "Çarpma için araya '*' yaz: 2 * (x + 1)",
    "kesir": "Çarpma için araya '*' yaz: 2 * (x + 1)",
    "dizi": "Öğeye köşeli parantezle erişilir: liste[0]",
    "metin": "Karaktere köşeli parantezle erişilir: metin[0]",
    "sözlük": 'Değere köşeli parantezle erişilir: sözlük["anahtar"]',
    "boş": BOS_IPUCU,
}


BOS_CAGRI_IPUCU = "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır."
ARI_HEDEFI_IPUCU = "Arı bir işlevi çalıştırır: arı başlat kare(5)"


def islev_degil_iletisi(ad, tur):
    """İşlev olmayan değerin çağrılması (dört motorda aynı). Adsız hedefte (l[0](1), f()(2)) ad yerine "işlev" gelir."""
    return f"Çağrılan değer bir işlev değildir ({tur} türünde)." if ad == "işlev" else f"'{ad}' bir işlev değildir ({tur} türünde)."


def islev_degil_ipucu(ad=None, tur=None, bos_cagri=False, arida=False):
    """"'<ad>' bir işlev değildir" hatasının ipucu (yorumlayıcı, --hızlı, petek derle ve tarayıcı motoru aynı). Düz adla
    çağrılan değer (nitelik değil) yerleşik bir işlevin adını taşıyorsa (yaz = 30 sonra yaz(1)) yerleşiğin üstünü örter.
    tur: çağrılan değerin tür adı; bos_cagri: argümansız çağrı (x(), k.alan()); arida: 'arı başlat x()'."""
    if ad is not None:
        from petek.yerlesik import _YERLESIK_BASLANGIC
        if callable(_YERLESIK_BASLANGIC.get(ad)):
            return (f"'{ad}' adlı değişken yerleşik '{ad}' işlevinin üstünü örtüyor. "
                    f"Değişkene başka bir ad ver; örneğin '{ad}_değeri'.")
    if arida and tur != "boş":
        return ARI_HEDEFI_IPUCU
    if bos_cagri and tur != "boş":
        return BOS_CAGRI_IPUCU
    return ISLEV_DEGIL_IPUCLARI.get(tur, "Yalnızca tanımlı işlevleri çağırabilirsin.")


ORTAKLIK_SONEKLERI = ("_daş", "_deş", "_taş", "_teş", "_das", "_des", "_tas", "_tes")

SISTEM_ORTAKLIK_HATA_MESAJI = "Ortaklık çağrısı ('_daş' / '_deş' / '_taş' / '_teş') sistem kipinde desteklenmiyor."
SISTEM_ORTAKLIK_HATA_IPUCU = "Sistem kipinde karşılaştırmayı açıkça yaz: f(a) == f(b) veya a.alan == b.alan."


def ortaklik_koku(ad):
    """'<ad>_daş/_deş/_taş/_teş' (ve ASCII eşleri) biçimindeyse en az 1 karakterlik '<ad>' kökünü döndürür; yoksa None."""
    if not ad:
        return None
    for ek in ORTAKLIK_SONEKLERI:
        if ad.endswith(ek) and len(ad) > len(ek):
            return ad[:-len(ek)]
    return None


def ortaklik_hata_bilgisi(tur, hedef_adi, kok, ufcs=False):
    """Ortaklık çağrısı hata (mesaj, ipucu) çiftini tek kaynaktan döndürür."""
    if tur == "alan_adli":
        return (
            f"'{hedef_adi}' alan ortaklığı çağrısında adlı argüman kullanılamaz.",
            f"Örnek: nesne.{kok}_daş(diğer)"
        )
    if tur == "alan_eksik":
        return (
            f"'{hedef_adi}' en az 1 karşılaştırılacak değer bekler.",
            f"Örnek: nesne.{kok}_daş(diğer)"
        )
    ornek = f"a.{kok}_daş(b)" if ufcs else f"{kok}_daş(a, b)"
    return (
        f"'{hedef_adi}' en az 2 karşılaştırılacak değer bekler.",
        f"Örnek: {ornek}"
    )


def kapali_islev(ad):
    """Güvenli modda engellenen işlevler için çağrıldığında hata veren sarmalayıcı döndürür."""
    def kapali(*argumanlar, **kwargs):
        raise CalismaZamaniHatasi(
            f"'{ad}' işlevi web oyun alanında güvenlik nedeniyle kapalıdır.",
            ipucu="Dosya, klavye ve sistem işlevlerini bilgisayarında çalıştır: python3 ana.py program.bal"
        )
    return kapali


def kisitlamalari_uygula(degerler, guvenli_mod=False, bitis_zamani=None):
    """Güvenli modda tehlikeli işlevleri kapatır; zaman sınırında bekleyen işlevleri sınıra bağlar."""
    if guvenli_mod:
        for ad in GUVENLI_MODDA_KAPALI:
            if ad in degerler:
                degerler[ad] = kapali_islev(ad)

    if bitis_zamani is None:
        return

    def sinirli_bekle(saniye):
        if not isinstance(saniye, (int, float, Decimal, Fraction)):
            raise sayi_beklenir("Bekleme süresi bir sayı olmalıdır.", saniye)
        dinlen(min(max(0, float(saniye)), _kalan_sure(bitis_zamani)))

    def sinirli_kuyruk(kapasite=0):
        return PetekKuyrugu(kapasite=kapasite, bitis_zamani=bitis_zamani)

    def sinirli_ari(islev, *argumanlar):
        return AriGorevi(arinin_isi(islev), list(argumanlar), bitis_zamani=bitis_zamani)

    for ad, islev in (
        ("bekle", sinirli_bekle),
        ("petek_kuyruğu", sinirli_kuyruk), ("petek_kuyrugu", sinirli_kuyruk), ("petek", sinirli_kuyruk),
        ("arı_başlat", sinirli_ari), ("ari_baslat", sinirli_ari),
    ):
        if ad in degerler:
            degerler[ad] = islev


def kullanimdan_kalkma_uyarisi(
    anahtar,
    ileti,
    ipucu=None,
    dosya_adi="<kod>",
    satir=None,
    uyari_akisi=None,
    verilen_uyarilar=None,
    renkli=None,
):
    """
    Kullanımdan kalkan (deprecated) dil yapıları için tek ve ortak uyarı mekanizması.
    Her (dosya_adi, satir, anahtar) üçlüsü için yalnızca bir kez uyarı verir.
    """
    dosya = dosya_adi or "<kod>"
    satir_str = f" - Satır {satir}" if satir is not None else ""
    dedup = (dosya, satir, anahtar)
    if verilen_uyarilar is not None:
        if dedup in verilen_uyarilar:
            return
        verilen_uyarilar.add(dedup)
    akisi = uyari_akisi if uyari_akisi is not None else sys.stderr
    r = renkli_mi(akisi) if renkli is None else renkli
    baslik = boya(f"🐝 [Petek Uyarısı] {dosya}{satir_str}", "1;33", r)
    mesaj = f"  {boya(ileti, '1', r)}"
    satirlar = [baslik, mesaj]
    if ipucu:
        satirlar.append(f"  {boya('🍯 Petek İpucu:', '1;32', r)} {ipucu}")
    print("\n".join(satirlar), file=akisi)


def kapsam_uyarisi_yaz(ad, dosya_adi="<kod>", satir=None, uyari_akisi=None, renkli=None):
    """Kapsam uyarısını biçimlendirip akışa (veya sys.stderr'e) yazar; renkli verilmezse akışa göre (renkli_mi)."""
    dosya = dosya_adi or "<kod>"
    satir_str = f" - Satır {satir}" if satir is not None else ""
    akisi = uyari_akisi if uyari_akisi is not None else sys.stderr
    r = renkli_mi(akisi) if renkli is None else renkli
    baslik = boya(f"🐝 [Petek Uyarısı] {dosya}{satir_str}", "1;33", r)
    ileti = f"'{ad}' işlevin dışında tanımlı; bu atama dıştaki değişkeni değiştiriyor."
    mesaj = f"  {boya(ileti, '1', r)}"
    ipucu = (f"  {boya('🍯 Petek İpucu:', '1;32', r)} Yalnızca işlevin içinde kullanılacak yeni bir değişken için "
             f"'değişken {ad} = ...' yaz.")
    print(f"{baslik}\n{mesaj}\n{ipucu}", file=akisi)


def tuzak_uyarisi_yaz(ileti, ipucu, dosya_adi="<kod>", satir=None, uyari_akisi=None, renkli=None):
    """'petek derle' uyarısı: belki hiç çalışmayacak bir satır çalışırsa her değerde hata verecek."""
    akisi = uyari_akisi if uyari_akisi is not None else sys.stderr
    r = renkli_mi(akisi) if renkli is None else renkli
    satir_str = f" - Satır {satir}" if satir is not None else ""
    print(f"{boya(f'🐝 [Petek Uyarısı] {dosya_adi}{satir_str}', '1;33', r)}\n"
          f"  {boya(f'Bu satır çalışırsa hata verir: {ileti}', '1', r)}"
          + (f"\n  {boya('🍯 Petek İpucu:', '1;32', r)} {ipucu}" if ipucu else ""), file=akisi)


def modul_yolu_coz(hedef_str, dosya_adi="<kod>"):
    """
    Bir 'kullan' hedefinin .bal dosyasını tek bir arama sırasıyla bulur:
    1. 'kullan' satırının bulunduğu dosyanın klasöründe: <hedef>, <hedef>.bal, <hedef>/<son_parça>.bal
    2. Çalışma klasöründe: <hedef>, <hedef>.bal, <hedef>/<son_parça>.bal
    3. PETEK_YOL ortam değişkenindeki klasörlerde (ayraç os.pathsep): aynı üç aday.
    Mutlak yollarda yalnız verilen yolun adayları aranır. Bulunan dosya yolunu ya da None döndürür.
    """
    hedef = str(hedef_str).strip()
    if not hedef:
        return None

    def _adaylar(taban):
        temel = os.path.join(taban, hedef) if taban else hedef
        liste = [temel]
        if not hedef.endswith(".bal"):
            liste.append(temel + ".bal")
            son = os.path.basename(hedef.rstrip("/\\"))
            if son:
                liste.append(os.path.join(temel, son + ".bal"))
        return liste

    aranacak_yollar = []
    if os.path.isabs(hedef):
        aranacak_yollar.extend(_adaylar(""))
    else:
        if dosya_adi and dosya_adi not in ("<kod>", "<test>") and (
            os.path.exists(dosya_adi) or os.path.dirname(dosya_adi)
        ):
            ana_dizin = os.path.dirname(os.path.abspath(dosya_adi))
        else:
            ana_dizin = os.getcwd()
        aranacak_yollar.extend(_adaylar(ana_dizin))
        aranacak_yollar.extend(_adaylar(""))
        petek_yol = os.environ.get("PETEK_YOL", "")
        if petek_yol:
            for dizin in petek_yol.split(os.pathsep):
                dizin = dizin.strip()
                if dizin:
                    aranacak_yollar.extend(_adaylar(dizin))

    for y in aranacak_yollar:
        if os.path.isfile(y):
            return y
    return None


def modul_bulunamadi_ipucu(hedef_str):
    """Bulunamayan 'kullan' hedefinin aranan dosya adı ve arandığı yerler (modul_yolu_coz sırası)."""
    hedef = str(hedef_str).strip()
    dosya = hedef if hedef.endswith(".bal") else hedef + ".bal"
    if os.path.isabs(hedef):
        return f"Aranan dosya: {dosya}"
    return (f"Aranan dosya: {dosya}. Önce bu 'kullan' satırının bulunduğu dosyanın klasörüne, sonra çalışma klasörüne "
            "ve PETEK_YOL klasörlerine bakılır.")


# Bu iş parçacığında şu anda aktif yükleme yapan KovanTablosu örnekleri (WeakSet: biten program sızmaz)
_AKTIF_TABLOLAR = threading.local()
# Ayrı dosyaların iç içe yükleme zinciri sınırı (dairesel yüklemeler 6. kuralla hemen biter)
KOVAN_DERINLIK_SINIRI = 200
_SANAL_DOSYALAR = frozenset({"<kod>", "<test>", "<kabuk>"})


def _aktif_tablolar_al():
    ws = getattr(_AKTIF_TABLOLAR, "set", None)
    if ws is None:
        ws = _AKTIF_TABLOLAR.set = weakref.WeakSet()
    return ws


def _gercek_dosya_yolu(dosya_adi):
    """Gerçek bir dosya yoluysa çözülmüş gerçek yolunu (simge bağları çözülür), sanal adsa None döndürür."""
    if not dosya_adi or dosya_adi in _SANAL_DOSYALAR or str(dosya_adi).startswith("göz "):
        return None
    if os.path.isfile(dosya_adi):
        return os.path.realpath(dosya_adi)
    return None


def _dosya_metni_sessiz(yol):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


class _KovanKaydi:
    __slots__ = (
        "gercek_yol", "kaynak_yol", "dosya_kisa", "ad", "modul",
        "durum", "sahip_tid", "bitti", "metin", "bagimliliklar",
    )

    def __init__(self, gercek_yol, kaynak_yol, modul, sahip_tid, metin=None):
        self.gercek_yol = gercek_yol
        self.kaynak_yol = kaynak_yol
        self.dosya_kisa = os.path.basename(gercek_yol)
        self.ad = os.path.splitext(self.dosya_kisa)[0]
        self.modul = modul
        self.durum = "yukleniyor"  # "yukleniyor" | "tamam" | "hatali"
        self.sahip_tid = sahip_tid
        self.bitti = threading.Event()
        self.metin = metin
        self.bagimliliklar = {}    # hedef_str -> alt gercek_yol (etkileşimli kipte yenileme için)


class KovanTablosu:
    """Bir program çalışmasının kovan tablosu: her dosya çözülmüş gerçek yoluyla program başına bir kez yüklenir.

    etkilesimli=True (kabuk ve defter): kullanıcının yazdığı 'kullan', dosyanın ya da onun yüklediği dosyaların
    metni son yüklemeden beri değiştiyse yeniden yükler; değişmediyse aynı kovanı paylaşır.
    """
    def __init__(self, etkilesimli=False):
        self.etkilesimli = etkilesimli
        self._kilit = threading.Lock()
        self._yerel = threading.local()
        self._kayitlar = {}   # gercek_yol -> _KovanKaydi
        self._bekleyen = {}   # tid -> beklenen _KovanKaydi

    def _yigin_al(self):
        return self._yerel.__dict__.setdefault("yollar", [])

    def _ata_yigin_al(self):
        return getattr(self._yerel, "ata_yollar", ())

    def _ata_tidler_al(self):
        return getattr(self._yerel, "ata_tidler", frozenset())

    def _etkin_yigin(self):
        ata = self._ata_yigin_al()
        yerel = self._yigin_al()
        return [*ata, *yerel] if ata else list(yerel)

    def _yigina_ekle(self, gercek_yol):
        y = self._yigin_al()
        y.append(gercek_yol)
        _aktif_tablolar_al().add(self)

    def _yigindan_cikar(self, gercek_yol=None):
        y = self._yigin_al()
        if y and (gercek_yol is None or y[-1] == gercek_yol):
            y.pop()
        if not y and not self._ata_yigin_al():
            _aktif_tablolar_al().discard(self)

    def ana_program_baslat(self, dosya_adi, modul):
        """Ana programı tabloya ve yükleme yığınına kaydeder (Kural 1). Dosya zaten tablodaysa None döner."""
        gercek_yol = _gercek_dosya_yolu(dosya_adi)
        if gercek_yol is None:
            return None
        with self._kilit:
            if gercek_yol in self._kayitlar:
                return None
            kayit = _KovanKaydi(gercek_yol, dosya_adi, modul, threading.get_ident())
            modul._kayit = kayit
            modul._tablo = self
            self._kayitlar[gercek_yol] = kayit
        self._yigina_ekle(gercek_yol)
        return kayit

    def ana_program_bitir(self, kayit, basarili=True):
        """Ana programın üst düzey çalışması bitince kaydı günceller ve yığından çıkarır."""
        if kayit is None:
            return
        self._yigindan_cikar(kayit.gercek_yol)
        with self._kilit:
            if basarili:
                kayit.durum = "tamam"
            else:
                kayit.durum = "hatali"
                if self._kayitlar.get(kayit.gercek_yol) is kayit:
                    del self._kayitlar[kayit.gercek_yol]
            kayit.bitti.set()

    def _kilitlenir_mi(self, me, ata_tidler, kayit):
        """Bu iş parçacığı kayit'ı beklerse kilitlenme (kendi, ata ya da çapraz döngü) oluşur mu?"""
        kendim = ata_tidler | {me}
        hedef_tid = kayit.sahip_tid
        gorulen = set()
        while hedef_tid is not None and hedef_tid not in gorulen:
            if hedef_tid in kendim:
                return True
            gorulen.add(hedef_tid)
            beklenen = self._bekleyen.get(hedef_tid)
            if beklenen is None:
                break
            hedef_tid = beklenen.sahip_tid
        return False

    def _eskimisleri_temizle(self, gercek_yol):
        """Etkileşimli kipte (kabuk/defter) gercek_yol ya da onun yüklediği dosyalardan metni değişenleri
        ve onlara bağlı olanları tablodan çıkarır (değişmeyenler paylaşılır)."""
        with self._kilit:
            if gercek_yol not in self._kayitlar:
                return
            ulasilan = {}
            kuyruk = [gercek_yol]
            while kuyruk:
                yol = kuyruk.pop()
                if yol in ulasilan:
                    continue
                k = self._kayitlar.get(yol)
                if k is None or k.durum != "tamam":
                    continue
                ulasilan[yol] = (k.kaynak_yol, k.metin, dict(k.bagimliliklar))
                for alt_yol in k.bagimliliklar.values():
                    if alt_yol not in ulasilan:
                        kuyruk.append(alt_yol)

        eskimis = set()
        for yol, (kaynak_yol, metin, bagimliliklar) in ulasilan.items():
            if metin is not None and _dosya_metni_sessiz(yol) != metin:
                eskimis.add(yol)
                continue
            for hedef, alt_gy in bagimliliklar.items():
                yeni = modul_yolu_coz(hedef, kaynak_yol)
                yeni_gy = os.path.realpath(yeni) if yeni else None
                if yeni_gy != alt_gy:
                    eskimis.add(yol)
                    break

        if not eskimis:
            return
        degisti = True
        while degisti:
            degisti = False
            for yol, (_, _, bagimliliklar) in ulasilan.items():
                if yol not in eskimis and any(alt in eskimis for alt in bagimliliklar.values()):
                    eskimis.add(yol)
                    degisti = True

        with self._kilit:
            for yol in eskimis:
                k = self._kayitlar.get(yol)
                if k is not None and k.durum == "tamam":
                    del self._kayitlar[yol]


KENDINI_YUKLEME_IPUCU = (
    "Programı baştan başlatmak için kodu bir işleve koyup yeniden çağır ya da 'iken' döngüsü kullan."
)


def modul_yukle(
    hedef,
    alt_calistir_fn,
    dosya_adi="<kod>",
    kaynak_kod="",
    satir=0,
    sutun=0,
    guvenli_mod=False,
    bitis_zamani=None,
    kovan_tablosu=None,
):
    """
    Modül yükleme mantığını yürütür (tek kaynak: yorumlayıcı ve --hızlı bunu kullanır).
    - 'cizim'/'çizim' dahili kovanını yükleyip kisitlamalari_uygula çalıştırır;
    - güvenli modda dış kovanları engeller;
    - .bal dosyasını çözülmüş gerçek yoluyla (simge bağları çözülür) KovanTablosu'nda arar:
      * doğrudan kendini yükleme: açık hata;
      * daha önce yüklenmişse çalıştırmaz, aynı canlı ModulNesnesi'ni verir;
      * yüklenmekteyse (dairesel veya ata iş parçacığı): çalıştırmaz, aynı canlı ModulNesnesi'ni verir;
      * başka bir arı yüklüyorsa kilitlenmeden bittiğini bekler;
      * yükleme hatayla yarıda kalırsa dosya yüklenmemiş sayılır;
      * ayrı dosyaların iç içe zinciri KOVAN_DERINLIK_SINIRI'nda (200) durur.
    Dönüş: (modul_sozluk, baglanacak_adlar) (cizim için ['cizim', 'çizim'], .bal için [modul_kisa_ad]).
    """
    hedef_str = str(hedef).strip()

    # Dahili modül: cizim / çizim
    if hedef_str in ("cizim", "çizim"):
        from petek import cizim
        temel_cizim_sozluk = {ad: getattr(cizim, ascii_katla(ad)) for ad in cizim.KOVAN_ADLARI}
        cizim_sozluk = ModulNesnesi(temel_cizim_sozluk)
        for ad, fn in temel_cizim_sozluk.items():
            cizim_sozluk[ascii_katla(ad)] = fn
        kisitlamalari_uygula(cizim_sozluk, guvenli_mod=guvenli_mod, bitis_zamani=bitis_zamani)
        return cizim_sozluk, ["cizim", "çizim"]

    konum = dict(
        satir=satir if satir else None,
        sutun=sutun if sutun else None,
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
    )

    if guvenli_mod:
        raise CalismaZamaniHatasi(
            f"Web oyun alanında '{hedef_str}' kovanı yüklenemez; yalnızca dahili \"cizim\" kovanı kullanılabilir.",
            ipucu="Kendi .bal kovanlarını bilgisayarında çalıştır: python3 ana.py program.bal",
            **konum,
        )

    bulunan_yol = modul_yolu_coz(hedef_str, dosya_adi)
    if not bulunan_yol:
        raise CalismaZamaniHatasi(
            f"'{hedef_str}' kovanı (modülü) bulunamadı.",
            ipucu=modul_bulunamadi_ipucu(hedef_str),
            **konum,
        )

    gercek_yol = os.path.realpath(bulunan_yol)
    modul_kisa_ad = os.path.splitext(os.path.basename(bulunan_yol))[0]

    # Kural 6: dosyanın doğrudan kendini yüklemesi
    cagiran_gercek = _gercek_dosya_yolu(dosya_adi)
    if cagiran_gercek is not None and cagiran_gercek == gercek_yol:
        raise CalismaZamaniHatasi(
            f"'{os.path.basename(gercek_yol)}' kendini yükleyemez: zaten çalışıyor.",
            ipucu=KENDINI_YUKLEME_IPUCU,
            **konum,
        )

    if kovan_tablosu is None:
        kovan_tablosu = KovanTablosu()

    # Kural 7: kabuk ve defterde kullanıcının yazdığı 'kullan' değişmiş dosyaları yeniler
    if kovan_tablosu.etkilesimli and not kovan_tablosu._etkin_yigin():
        kovan_tablosu._eskimisleri_temizle(gercek_yol)

    # Etkileşimli kipte geçişli değişiklik denetimi için bağımlılığı kaydet
    if kovan_tablosu.etkilesimli:
        yigin_mevcut = kovan_tablosu._yigin_al()
        if yigin_mevcut:
            with kovan_tablosu._kilit:
                ust_kayit = kovan_tablosu._kayitlar.get(yigin_mevcut[-1])
                if ust_kayit is not None:
                    ust_kayit.bagimliliklar[hedef_str] = gercek_yol

    me = threading.get_ident()
    ata_tidler = kovan_tablosu._ata_tidler_al()
    while True:
        beklenecek = None
        with kovan_tablosu._kilit:
            kayit = kovan_tablosu._kayitlar.get(gercek_yol)
            if kayit is not None:
                if kayit.durum == "tamam":
                    return kayit.modul, [modul_kisa_ad]
                if kayit.durum == "yukleniyor":
                    if kovan_tablosu._kilitlenir_mi(me, ata_tidler, kayit):
                        return kayit.modul, [modul_kisa_ad]
                    kovan_tablosu._bekleyen[me] = kayit
                    beklenecek = kayit
            else:
                if len(kovan_tablosu._etkin_yigin()) >= KOVAN_DERINLIK_SINIRI:
                    raise CalismaZamaniHatasi(
                        f"Kovan yükleme derinliği sınırı ({KOVAN_DERINLIK_SINIRI}) aşıldı.",
                        ipucu=f"İç içe {KOVAN_DERINLIK_SINIRI}'den fazla kovan zincirleme yüklenemez.",
                        **konum,
                    )
                modul = ModulNesnesi(tablo=kovan_tablosu)
                kayit = _KovanKaydi(gercek_yol, bulunan_yol, modul, me)
                modul._kayit = kayit
                kovan_tablosu._kayitlar[gercek_yol] = kayit
                break

        try:
            kalan = _kalan_sure(bitis_zamani)
            if not beklenecek.bitti.wait(timeout=kalan):
                if bitis_zamani is not None and time.monotonic() > bitis_zamani:
                    from petek.hata import ZamanAsimiHatasi
                    raise ZamanAsimiHatasi(
                        "Program çalışma süresini aştı ve durduruldu.",
                        **konum,
                    )
        finally:
            with kovan_tablosu._kilit:
                if kovan_tablosu._bekleyen.get(me) is beklenecek:
                    del kovan_tablosu._bekleyen[me]

    kovan_tablosu._yigina_ekle(gercek_yol)
    basarili = False
    try:
        try:
            with open(bulunan_yol, "r", encoding="utf-8") as f:
                kaynak = f.read()
        except (OSError, UnicodeDecodeError) as e:
            from petek.hata import dosya_hatasi
            mesaj, ipucu = dosya_hatasi("kovanı (modülü) okunamadı", hedef_str, e)
            raise CalismaZamaniHatasi(mesaj, ipucu=ipucu, **konum) from None
        kayit.metin = kaynak
        sonuc = alt_calistir_fn(bulunan_yol, kaynak, modul)
        if isinstance(sonuc, dict) and modul._depo is None:
            modul.update(sonuc)
        basarili = True
        return modul, [modul_kisa_ad]
    finally:
        kovan_tablosu._yigindan_cikar(gercek_yol)
        with kovan_tablosu._kilit:
            if basarili:
                kayit.durum = "tamam"
            else:
                kayit.durum = "hatali"
                if kovan_tablosu._kayitlar.get(gercek_yol) is kayit:
                    del kovan_tablosu._kayitlar[gercek_yol]
            kayit.bitti.set()


# ---------------------------------------------------------------------------
# Yerleşik Çağrı Hatası Denetimi (TypeError Ayıklama ve Çatı İpucu)
# ---------------------------------------------------------------------------

CATI_YERINDE_HARITASI = {
    "temizle": "temizlen",
    "sırala": "sıralan",
    "sirala": "siralan",
    "süz": "süzül",
    "suz": "suzul",
    "tekil": "tekilleş",
    "tekilles": "tekilles",
    "ters": "terslen",
}


def imza_parametre_adi(ad):
    """Parametre tablosunda olmayan yerleşiğin (arı_başlat) parametresinin iletideki adı."""
    return "işlev" if ad == "islev" else ad


def _geri_cagri_baglama_hatasi(te, argumanlar, **yer):
    """Yerleşiğe verilen yerleşik işlev (eşle(l, bit_ve)) bir öğeyle çağrılamıyorsa doğrudan çağrıdaki parametre hatası; değilse None."""
    from petek.yerlesik import _VARSAYILAN_YOK
    if not re.search(r"\(\) (?:takes|missing) \d+ ", str(te)):
        return None
    for islev in argumanlar:
        ad, parametreler = getattr(islev, "_petek_bilgi", None) or (None, ())
        if ad is not None:
            varsayilanlar = {p: (lambda v=v: v) for p, v in parametreler if v is not _VARSAYILAN_YOK}
            try:
                parametreleri_bagla(ad, [p for p, _v in parametreler], varsayilanlar, [None], [], **yer)
            except CalismaZamaniHatasi as hata:
                return hata
    return None


def yerlesik_cagri_hatasi_isle(
    hedef,
    hedef_adi,
    args,
    kwargs=None,
    te=None,
    satir=None,
    sutun=None,
    dosya_adi="<kod>",
    kaynak_kod="",
    alici_ifadesi=None
):
    """
    Yerleşik işlev çağrısında fırlatılan TypeError'ın çağrı sınırında mı (argüman uyuşmazlığı)
    yoksa işlevin gövdesinde mi olduğunu inspect.signature ile ayırt eder.
    Çağrı sınırındaysa Türkçe Petek hatası ve varsa çatı ipucu üretir.
    """
    kwargs = kwargs or {}
    sinirda = False
    sig = None
    try:
        sig = inspect.signature(hedef)
        try:
            sig.bind(*args, **kwargs)
        except TypeError:
            sinirda = True
    except (ValueError, TypeError):
        sinirda = False

    if not sinirda or sig is None:
        from petek.hata import istisna_turkce
        return _geri_cagri_baglama_hatasi(te, args, satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod) or CalismaZamaniHatasi(
            istisna_turkce(te) if te else "Tür hatası: işlem bu türdeki değerlerle yapılamaz.",
            satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
        )

    params = list(sig.parameters.values())
    tum_pozisyonel = [p for p in params if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
    zorunlu_params = [p for p in tum_pozisyonel if p.default is inspect.Parameter.empty]
    varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)

    verilen_sayi = len(args) + len(kwargs)
    beklenen_sayi = len(tum_pozisyonel)

    beklenmeyen_kw = [k for k in kwargs if k not in sig.parameters]
    if beklenmeyen_kw:
        mesaj = f"'{hedef_adi}' işlevinin '{beklenmeyen_kw[0]}' adlı bir parametresi yok."
    elif beklenen_sayi == 0 and not varargs:
        mesaj = f"'{hedef_adi}' işlevi argüman almaz, {verilen_sayi} argüman verildi."
    elif len(args) > beklenen_sayi and not varargs:
        mesaj = f"'{hedef_adi}' işlevi en fazla {beklenen_sayi} parametre kabul ediyor, ancak {verilen_sayi} verildi."
    elif len(args) < len(zorunlu_params):
        eksik = imza_parametre_adi(zorunlu_params[len(args)].name)
        mesaj = f"'{eksik}' parametresine değer verilmedi."
    else:
        mesaj = f"'{hedef_adi}' işlevi {beklenen_sayi} parametre bekliyor, ancak {verilen_sayi} verildi."

    # UFCS ile koleksiyon çağrıldıysa ipucu ver
    ipucu = None
    if args and isinstance(args[0], (list, dict, set, str)):
        koleksiyon = args[0]
        yerinde_ad = CATI_YERINDE_HARITASI.get(hedef_adi)
        if not yerinde_ad:
            try:
                from petek.yerlesik import YERLESIK_PARAMETRELERI
            except ImportError:
                YERLESIK_PARAMETRELERI = {}
            for ek in ("n", "l", "len", "leş", "les"):
                aday = hedef_adi + ek
                if aday in YERLESIK_PARAMETRELERI:
                    yerinde_ad = aday
                    break

        if yerinde_ad:
            koleksiyon_adi = "Listeyi" if isinstance(koleksiyon, list) else ("Sözlüğü" if isinstance(koleksiyon, dict) else "Koleksiyonu")
            eylem = "boşaltmak" if "temiz" in hedef_adi else "değiştirmek"
            alici_ad = alici_ifadesi or "l"
            ipucu = f"{koleksiyon_adi} yerinde {eylem} için {alici_ad}.{yerinde_ad}() yaz."

    return CalismaZamaniHatasi(
        mesaj,
        satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        ipucu=ipucu
    )


# ---------------------------------------------------------------------------
# Boş Aralık Uyarısı (B2)
# ---------------------------------------------------------------------------

def bos_aralik_uyarisi_yaz(baslangic, bitis, dosya_adi="<kod>", satir=None, uyari_akisi=None, aralik_cagrisi=False,
                          renkli=None):
    """Başlangıç > Bitiş olan sabit sayı aralığı için uyarı yazar; renkli verilmezse akışa göre (renkli_mi)."""
    dosya = dosya_adi or "<kod>"
    satir_str = f" - Satır {satir}" if satir is not None else ""
    akisi = uyari_akisi if uyari_akisi is not None else sys.stderr
    r = renkli_mi(akisi) if renkli is None else renkli
    baslik = boya(f"🐝 [Petek Uyarısı] {dosya}{satir_str}", "1;33", r)
    ileti = f"{baslangic} .. {bitis} boş bir aralıktır."
    mesaj = f"  {boya(ileti, '1', r)}"
    geri_sayim = (f"aralık({baslangic}, {bitis}, -1)" if aralik_cagrisi
                  else f"{baslangic} .. {bitis} arası -1 adım her i için")
    ipucu = f"  {boya('🍯 Petek İpucu:', '1;32', r)} Geri saymak için '{geri_sayim}' ya da 'ters({bitis} .. {baslangic})' yaz."
    print(f"{baslik}\n{mesaj}\n{ipucu}", file=akisi)


def _sayi_degerini_al(dugum):
    """Bir AST düğümünün sabit sayı değerini döner (değilse None)."""
    if dugum is None:
        return None
    tur = type(dugum).__name__
    if tur == "SayiDugumu":
        return dugum.deger
    if tur == "TekTerimliIslemDugumu" and dugum.islec == "-":
        if type(dugum.ifade).__name__ == "SayiDugumu":
            return -dugum.ifade.deger
    return None


_DUGUM_ALANLARI = {}


def _dugum_alanlari(sinif):
    """Bir AST düğüm sınıfının (ve atalarının) __init__ içinde atadığı alan adları.

    Düğümün `__dict__`'ine ya da `vars()`'ına dokunmak örnek sözlüğünü somutlaştırır ve
    yorumlayıcının sıcak döngüsündeki her `d.alan` okumasını yavaşlatır (CPython 3.14,
    hiz.bal: ~%15). Bu yüzden alanlar sınıf başına bir kez `__init__` kodunun ad
    tablosundan (`co_names`) öğrenilir ve `getattr` ile okunur. AST alanlarının hepsi
    `__init__` içinde atanır (ayristirici.py); bunu test_cevirici.py denetler.
    """
    alanlar = _DUGUM_ALANLARI.get(sinif)
    if alanlar is None:
        adlar = []
        for ata in sinif.__mro__:
            kod = getattr(ata.__dict__.get("__init__"), "__code__", None)
            for ad in (kod.co_names if kod is not None else ()):
                if ad not in adlar and not ad.startswith("__") and not hasattr(sinif, ad):
                    adlar.append(ad)
        alanlar = _DUGUM_ALANLARI[sinif] = tuple(adlar)
    return alanlar


def bos_aralik_taramasi(ast, dosya_adi="<kod>", uyari_akisi=None, renkli=None):
    """
    AST içinde sabit sayı aralıklarını tarar.
    Başlangıç > Bitiş ve açık negatif adım yoksa uyarı verir.
    """
    if ast is None:
        return

    # Bir programda birçok kez yüklenen kovanın ağacı ortaktır: bir kez taranır, uyarısı her yüklemede verilir
    araliklar = getattr(ast, "_bos_araliklar", None)
    if araliklar is None:
        araliklar = ast._bos_araliklar = _bos_araliklari_bul(ast)
    for baslangic, bitis, satir, aralik_cagrisi in araliklar:
        bos_aralik_uyarisi_yaz(baslangic, bitis, dosya_adi=dosya_adi, satir=satir, uyari_akisi=uyari_akisi,
                               aralik_cagrisi=aralik_cagrisi, renkli=renkli)


def _bos_araliklari_bul(ast):
    """AST'deki boş sabit aralıklar, satır başına ilki: [(başlangıç, bitiş, satır, 'aralık' çağrısı mı)]."""
    bulunan = []
    uyarilan_satirlar = set()
    gorulen = set()
    _ATLA_ALANLAR = {
        "satir", "sutun", "kaynak_kod",
        "modul", "modul_uye", "modul_cagrisi",
        "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar",
        "monomorf_kaliplar", "monomorf_islevler",
    }

    def denetle(bas_d, bit_d, adm_d, satir, aralik_cagrisi=False):
        if satir in uyarilan_satirlar:
            return
        b_val = _sayi_degerini_al(bas_d)
        e_val = _sayi_degerini_al(bit_d)
        if b_val is not None and e_val is not None and b_val > e_val:
            # Adım yoksa ya da sabit ve negatif değilse boştur; değişkenle verilen adım (-k) bilinemez, uyarılmaz
            adm_val = _sayi_degerini_al(adm_d)
            if adm_d is None or (adm_val is not None and adm_val >= 0):
                uyarilan_satirlar.add(satir)
                bulunan.append((b_val, e_val, satir, aralik_cagrisi))

    def gez(node):
        if node is None:
            return
        if isinstance(node, (str, int, float, bool, bytes)):
            return
        nid = id(node)
        if nid in gorulen:
            return
        gorulen.add(nid)
        if isinstance(node, (list, tuple, set)):
            for item in node:
                gez(item)
            return
        if isinstance(node, dict):
            for v in node.values():
                gez(v)
            return

        tur = type(node).__name__
        if tur == "IcinDugumu":
            denetle(getattr(node, "baslangic", None), getattr(node, "bitis", None), getattr(node, "adim", None), getattr(node, "satir", None))
        elif tur == "IslevCagrisiDugumu":
            hedef_ad = getattr(getattr(node, "hedef", None), "ad", None)
            args = getattr(node, "argumanlar", ())
            if hedef_ad in ("aralık", "aralik") and len(args) >= 2:
                adm = args[2] if len(args) > 2 else None
                denetle(args[0], args[1], adm, getattr(node, "satir", None), aralik_cagrisi=True)

        for ad in _dugum_alanlari(type(node)):
            if ad not in _ATLA_ALANLAR:
                gez(getattr(node, ad, None))

    gez(ast)
    return bulunan


# ---------------------------------------------------------------------------
# Sistem Kipi (Aşama B2) Saf İşlemleri ve Semantik Motoru
# ---------------------------------------------------------------------------

SABIT_GENISLIK_ARALIKLARI = {
    "tam8": (-128, 127),
    "tam16": (-32768, 32767),
    "tam32": (-2147483648, 2147483647),
    "tam64": (-9223372036854775808, 9223372036854775807),
    "tam": (-9223372036854775808, 9223372036854775807),
    "doğal8": (0, 255),
    "bayt": (0, 255),
    "doğal16": (0, 65535),
    "doğal32": (0, 4294967295),
    "doğal64": (0, 18446744073709551615),
    "doğal": (0, 18446744073709551615),
    "boyut": (0, 18446744073709551615),
}
SISTEM_TAMSAYI_TURLERI = set(SABIT_GENISLIK_ARALIKLARI.keys())
SISTEM_GERCEK_TURLERI = {"gerçek", "gerçek32", "gerçek64", "gercek", "gercek32", "gercek64"}


class gercek32(float):
    """IEEE 754 float32 tek duyarlıklı kayan nokta belirteci."""
    pass


def gercek32_yuvarla(x):
    """float değerini IEEE 754 float32 (single precision) değerine yuvarlar."""
    if isinstance(x, (int, float, Decimal)):
        fx = float(x)
    elif isinstance(x, str):
        fx = float(x.strip().replace(",", "."))
    else:
        raise CalismaZamaniHatasi(f"'{turkce_tur_adi(x)}' gerçek32 türüne dönüştürülemez.")

    if math.isnan(fx):
        return gercek32(float("nan"))
    if math.isinf(fx):
        return gercek32(float("-inf") if fx < 0 else float("inf"))

    try:
        val = struct.unpack("f", struct.pack("f", fx))[0]
        return gercek32(val)
    except OverflowError:
        return gercek32(float("-inf") if fx < 0 else float("inf"))


def gercek_metinlestir_sistem(x, tur=None):
    """
    Sistem kipi için gerçek sayı yazdırma biçimi (C ile uyumlu):
    - gerçek64: en kısa geri dönüşlü ondalık (Python repr).
      - Tam değerliyse ".0" olmadan yazılır: 2.0 -> "2", -0.0 -> "-0".
      - Bilimsel gösterim Python repr'deki gibidir ("1e+16").
    - gerçek32: float32'de geri dönüşlü en kısa ondalık (0.1 -> "0.1").
    - Sonsuz: "sonsuz" ve "-sonsuz". NaN: "belirsiz".
    """
    fx = float(x)
    if math.isnan(fx):
        return "belirsiz"
    if math.isinf(fx):
        return "-sonsuz" if fx < 0 else "sonsuz"

    is_g32 = (tur in ("gerçek32", "gercek32")) or isinstance(x, gercek32)
    if is_g32:
        if fx == 0.0:
            return "-0" if math.copysign(1.0, fx) < 0 else "0"
        m = None
        for p in range(1, 10):
            cand = "%.*g" % (p, fx)
            try:
                if gercek32_yuvarla(float(cand)) == fx:
                    m = cand
                    break
            except Exception:
                pass
        if m is None:
            m = "%.9g" % fx
        if "e" not in m and "." in m:
            m = m.rstrip("0").rstrip(".")
        return m

    # gerçek64
    if fx == 0.0:
        return "-0" if math.copysign(1.0, fx) < 0 else "0"
    m = repr(fx)
    if "e" in m:
        return m
    if m.endswith(".0"):
        m = m[:-2]
    return m


def _sistem_temsil(deger):
    """Kap (dizi/sözlük) içindeki öğe: metin ve karakter eğitim kipindeki gibi tırnaklı (deger_temsil)."""
    if isinstance(deger, str):
        return deger_temsil(deger)
    return deger_metinlestir_sistem(deger)


def deger_metinlestir_sistem(deger):
    """Sistem kipi için değer metinleştirme (yazdır ve biçimli metin tek kaynak)."""
    if deger is None:
        return "boş"
    if isinstance(deger, SistemSonuc):
        if deger.basarili:
            return f"Tamam({deger_metinlestir_sistem(deger.deger)})"
        return f"Hata({deger_metinlestir_sistem(deger.hata)})"
    if isinstance(deger, bool):
        return "doğru" if deger else "yanlış"
    if isinstance(deger, int):
        return str(deger)
    if isinstance(deger, float):
        return gercek_metinlestir_sistem(deger)
    if isinstance(deger, str):
        return deger
    if isinstance(deger, list):
        return "[" + ", ".join(_sistem_temsil(x) for x in deger) + "]"
    if isinstance(deger, dict):
        ciftler = [f"{_sistem_temsil(k)}: {_sistem_temsil(v)}" for k, v in deger.items()]
        return "{" + ", ".join(ciftler) + "}"
    tur_adi = type(deger).__name__
    if tur_adi in ("OrnekNesnesi", "_SistemOrnekNesnesi"):
        alanlar = [f"{k}={deger_metinlestir_sistem(v)}" for k, v in deger.nitelikler.items()]
        kal_ad = getattr(deger.kalip, "gorunen_ad", None) or deger.kalip.ad
        return f"{kal_ad}({', '.join(alanlar)})"
    return str(deger)


def sistem_islem(sol, islec, sag, sonuc_turu):
    """Sistem kipinde iki terimli işlemleri tür kuralları ve taşma denetimiyle yürütür."""
    # Karşılaştırma işleçleri
    if islec in ('==', '!=', '<', '<=', '>', '>='):
        if isinstance(sol, float) or isinstance(sag, float):
            fsol = float(sol)
            fsag = float(sag)
            if islec == '==': return fsol == fsag
            if islec == '!=': return fsol != fsag
            if islec == '<':  return fsol < fsag
            if islec == '<=': return fsol <= fsag
            if islec == '>':  return fsol > fsag
            if islec == '>=': return fsol >= fsag
        if islec == '==': return sol == sag
        if islec == '!=': return sol != sag
        if islec == '<':  return sol < sag
        if islec == '<=': return sol <= sag
        if islec == '>':  return sol > sag
        if islec == '>=': return sol >= sag

    # Mantık işleçleri
    if islec == 've': return sol and sag
    if islec == 'veya': return sol or sag

    # Metin birleştirme
    if islec == '+':
        if isinstance(sol, str) and isinstance(sag, str):
            return sol + sag

    # Tamsayı işlemleri
    if sonuc_turu in SABIT_GENISLIK_ARALIKLARI:
        alt, ust = SABIT_GENISLIK_ARALIKLARI[sonuc_turu]
        if islec == '+':
            res = sol + sag
        elif islec == '-':
            res = sol - sag
        elif islec == '*':
            res = sol * sag
        elif islec == '//':
            if sag == 0:
                raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
            if alt < 0 and sol == alt and sag == -1:
                raise TasmaHatasi(
                    f"Taşma: {sol} // {sag} = {sol // sag}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                    ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                )
            res = sol // sag
        elif islec == '%':
            if sag == 0:
                raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
            if alt < 0 and sol == alt and sag == -1:
                res = 0
            else:
                res = sol % sag
        elif islec == '**':
            if sag < 0:
                raise CalismaZamaniHatasi(
                    "Negatif üs hatası: Sistem kipinde tam sayı üssü negatif olamaz.",
                    ipucu="Pozitif bir üs kullan veya gerçek sayıya dönüştür."
                )
            if sol == 0:
                res = 1 if sag == 0 else 0
            elif sol == 1:
                res = 1
            elif sol == -1:
                res = 1 if sag % 2 == 0 else -1
            else:
                if sag > 64:
                    raise TasmaHatasi(
                        f"Taşma: {sol} ^ {sag}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."
                    )
                res = sol ** sag
        else:
            raise CalismaZamaniHatasi(f"Geçersiz tamsayı işleci: '{islec}'")

        if not (alt <= res <= ust):
            raise TasmaHatasi(
                f"Taşma: {sol} {islec} {sag} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
            )
        return res

    # Gerçek sayı işlemleri
    if sonuc_turu in SISTEM_GERCEK_TURLERI:
        a = float(sol)
        b = float(sag)
        if islec == '/':
            if b == 0.0:
                raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
            res = a / b
        elif islec == '+':
            res = a + b
        elif islec == '-':
            res = a - b
        elif islec == '*':
            res = a * b
        elif islec == '//':
            if b == 0.0:
                raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
            res = a // b
        elif islec == '%':
            if b == 0.0:
                raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
            res = a % b
        elif islec == '**':
            res = a ** b
        else:
            raise CalismaZamaniHatasi(f"Geçersiz gerçek sayı işleci: '{islec}'")

        if sonuc_turu in ("gerçek32", "gercek32"):
            return gercek32_yuvarla(res)
        return res

    raise CalismaZamaniHatasi(f"Sistem kipinde desteklenmeyen işlem türü: '{sonuc_turu}'")


def sistem_tekli_islem(islec, deger, sonuc_turu):
    """Sistem kipinde tekli işlemleri (- ve değil) yürütür."""
    if islec == '-':
        if sonuc_turu in SABIT_GENISLIK_ARALIKLARI:
            alt, ust = SABIT_GENISLIK_ARALIKLARI[sonuc_turu]
            res = -deger
            if not (alt <= res <= ust):
                raise TasmaHatasi(
                    f"Taşma: -({deger}) = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                    ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."
                )
            return res
        elif sonuc_turu in ("gerçek32", "gercek32"):
            return gercek32_yuvarla(-float(deger))
        elif sonuc_turu in SISTEM_GERCEK_TURLERI:
            return -float(deger)
        else:
            raise CalismaZamaniHatasi(f"Geçersiz tekli eksi türü: '{sonuc_turu}'")
    elif islec == 'değil':
        return not deger
    raise CalismaZamaniHatasi(f"Geçersiz tekli işleç: '{islec}'")


class karakter(str):
    """Sistem kipi karakter nesnesi (tek Unicode skaler değeri)."""
    pass


_SISTEM_TAM_METIN_RE = re.compile(r"^[ \t]*[+-]?[0-9]+[ \t]*$")
_SISTEM_GERCEK_METIN_RE = re.compile(r"^[ \t]*[+-]?([0-9]+([.,][0-9]*)?|[.,][0-9]+)[ \t]*$")


def sistem_donustur(deger, hedef_tur):
    """Sistem kipinde açık veya örtük tür dönüşümlerini yürütür."""
    hedef_ham = str(hedef_tur).strip()
    sonuc_parcalari = sonuc_turlerini_ayir(hedef_ham)
    if sonuc_parcalari is not None:
        t_tur, h_tur = sonuc_parcalari
        if isinstance(deger, SistemSonuc):
            if deger.basarili:
                return SistemSonuc(True, sistem_donustur(deger.deger, t_tur), None)
            return SistemSonuc(False, None, sistem_donustur(deger.hata, h_tur))
        return SistemSonuc(True, sistem_donustur(deger, t_tur), None)

    k_tur = turkce_kucuk(hedef_ham)
    if k_tur.startswith("belki "):
        if deger is None:
            return None
        return sistem_donustur(deger, hedef_ham[6:].strip())

    kanonik_esleme = {
        "tam": "tam64", "doğal": "doğal64", "dogal": "doğal64",
        "gerçek": "gerçek64", "gercek": "gerçek64", "bayt": "doğal8",
        "harf": "karakter", "dogal8": "doğal8", "dogal16": "doğal16",
        "dogal32": "doğal32", "dogal64": "doğal64", "gercek32": "gerçek32",
        "gercek64": "gerçek64", "mantik": "mantık"
    }
    hedef = kanonik_esleme.get(k_tur, k_tur)

    if hedef in SABIT_GENISLIK_ARALIKLARI:
        alt, ust = SABIT_GENISLIK_ARALIKLARI[hedef]
        if isinstance(deger, karakter):
            val = ord(deger)
        elif isinstance(deger, bool):
            val = 1 if deger else 0
        elif isinstance(deger, int):
            val = deger
        elif isinstance(deger, float):
            if math.isnan(deger) or math.isinf(deger):
                raise TasmaHatasi(
                    f"Belirsiz veya sonsuz gerçek sayı '{hedef_tur}' türüne dönüştürülemez.",
                    ipucu="Geçerli bir gerçek sayı kullan."
                )
            val = math.trunc(deger)
        elif isinstance(deger, str):
            if not _SISTEM_TAM_METIN_RE.match(deger):
                raise TasmaHatasi(
                    f"'{deger}', '{hedef_tur}' türüne dönüştürülemez.",
                    ipucu="Geçerli bir sayı metni ver."
                )
            val = int(deger)
        else:
            raise CalismaZamaniHatasi(f"'{turkce_tur_adi(deger)}' türü '{hedef_tur}' türüne dönüştürülemez.")

        if not (alt <= val <= ust):
            raise TasmaHatasi(
                f"{val}, '{hedef_tur}' aralığına ({alt} .. {ust}) sığmaz.",
                ipucu="Değeri önce denetle ya da daha geniş bir tür seç."
            )
        return val

    elif hedef in ("gerçek64", "gerçek"):
        if isinstance(deger, (int, float, Decimal)):
            return float(deger)
        elif isinstance(deger, str):
            if not _SISTEM_GERCEK_METIN_RE.match(deger):
                raise TasmaHatasi(
                    f"'{deger}', '{hedef_tur}' türüne dönüştürülemez.",
                    ipucu="Geçerli bir sayı metni ver."
                )
            temiz = deger.strip().replace(",", ".")
            try:
                return float(temiz)
            except OverflowError:
                return float("-inf") if temiz.startswith("-") else float("inf")
        elif isinstance(deger, bool):
            return 1.0 if deger else 0.0
        else:
            raise CalismaZamaniHatasi(f"'{turkce_tur_adi(deger)}' gerçek64 türüne dönüştürülemez.")

    elif hedef == "gerçek32":
        if isinstance(deger, (int, float, Decimal)):
            return gercek32_yuvarla(float(deger))
        elif isinstance(deger, str):
            if not _SISTEM_GERCEK_METIN_RE.match(deger):
                raise TasmaHatasi(
                    f"'{deger}', '{hedef_tur}' türüne dönüştürülemez.",
                    ipucu="Geçerli bir sayı metni ver."
                )
            temiz = deger.strip().replace(",", ".")
            try:
                return gercek32_yuvarla(float(temiz))
            except OverflowError:
                return gercek32(float("-inf") if temiz.startswith("-") else float("inf"))
        elif isinstance(deger, bool):
            return gercek32_yuvarla(1.0 if deger else 0.0)
        else:
            raise CalismaZamaniHatasi(f"'{turkce_tur_adi(deger)}' gerçek32 türüne dönüştürülemez.")

    elif hedef == "karakter":
        if isinstance(deger, int):
            if not (0 <= deger <= 0x10FFFF) or (0xD800 <= deger <= 0xDFFF):
                raise CalismaZamaniHatasi(
                    f"{deger} geçerli bir Unicode karakter kodu değildir.",
                    ipucu="0 ile 0x10FFFF arasında ve vekil aralığı (0xD800-0xDFFF) dışında bir kod noktası ver."
                )
            return karakter(chr(deger))
        elif isinstance(deger, str):
            if len(deger) != 1:
                raise CalismaZamaniHatasi(
                    f"'{deger}' tek bir karakter değil; karakter() yalnızca tek karakterlik metinleri kabul eder."
                )
            return karakter(deger)
        else:
            raise CalismaZamaniHatasi(f"'{turkce_tur_adi(deger)}' karakter türüne dönüştürülemez.")

    elif hedef == "metin":
        return deger_metinlestir_sistem(deger)

    elif hedef == "mantık":
        return bool(deger)

    return deger


def sistem_sarmal_topla(a, b, tur):
    """İkinin tümleyeni modüler sarmal toplama."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (0, 0))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) + int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_sarmal_cikar(a, b, tur):
    """İkinin tümleyeni modüler sarmal çıkarma."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (0, 0))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) - int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_sarmal_carp(a, b, tur):
    """İkinin tümleyeni modüler sarmal çarpma."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (0, 0))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) * int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_doygun_topla(a, b, tur):
    """Tür aralığının uç sınırına sabitlenen doygun toplama."""
    alt, ust = SABIT_GENISLIK_ARALIKLARI[tur]
    val = int(a) + int(b)
    return max(alt, min(ust, val))


def sistem_doygun_cikar(a, b, tur):
    """Tür aralığının uç sınırına sabitlenen doygun çıkarma."""
    alt, ust = SABIT_GENISLIK_ARALIKLARI[tur]
    val = int(a) - int(b)
    return max(alt, min(ust, val))


def sistem_doygun_carp(a, b, tur):
    """Tür aralığının uç sınırına sabitlenen doygun çarpma."""
    alt, ust = SABIT_GENISLIK_ARALIKLARI[tur]
    val = int(a) * int(b)
    return max(alt, min(ust, val))


def sistem_kes_bol(a, b, tur="tam64"):
    """Sıfıra doğru kesen tamsayı bölme (C / donanım idiv)."""
    if b == 0:
        raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
    alt, ust = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    if alt < 0 and a == alt and b == -1:
        raise TasmaHatasi(
            f"Taşma: kes_böl({a}, {b}), '{tur}' aralığının ({alt} .. {ust}) dışında.",
            ipucu="Daha geniş bir tür kullan."
        )
    isaret = -1 if (a < 0) ^ (b < 0) else 1
    res = (abs(a) // abs(b)) * isaret
    if not (alt <= res <= ust):
        raise TasmaHatasi(f"Taşma: kes_böl({a}, {b}) = {res}, '{tur}' aralığının ({alt} .. {ust}) dışında.")
    return res


def sistem_kes_kalan(a, b, tur="tam64"):
    """Sıfıra doğru kesen tamsayı mod/kalan."""
    if b == 0:
        raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
    alt, ust = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    if alt < 0 and a == alt and b == -1:
        return 0
    isaret = -1 if (a < 0) ^ (b < 0) else 1
    bolum = (abs(a) // abs(b)) * isaret
    res = a - (bolum * b)
    if not (alt <= res <= ust):
        raise TasmaHatasi(f"Taşma: kes_kalan({a}, {b}) = {res}, '{tur}' aralığının ({alt} .. {ust}) dışında.")
    return res


def sistem_mutlak(x, tur="tam64"):
    """Mutlak değer; taşma durumunda tuzak tetikler."""
    if isinstance(x, float):
        return abs(x)
    alt, ust = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    res = abs(x)
    if not (alt <= res <= ust):
        raise TasmaHatasi(
            f"Taşma: mutlak({x}) = {res}, '{tur}' aralığının ({alt} .. {ust}) dışında.",
            ipucu="Daha geniş bir tür kullan."
        )
    return res


def sistem_karekok(x):
    """Karekök; negatif sayılarda tuzak tetikler."""
    fx = float(x)
    if fx < 0.0:
        raise CalismaZamaniHatasi("Geçersiz işlem: Negatif sayının karekökü alınamaz.", ipucu="Pozitif bir sayı ver.")
    return math.sqrt(fx)


def sistem_yakin_mi(a, b, tolerans=1e-9):
    """Kayan noktalı yakınlık testi."""
    return abs(float(a) - float(b)) <= float(tolerans)


# ---------------------------------------------------------------------------
# Bit İşlemleri (Eğitim ve Sistem Kipi)
# ---------------------------------------------------------------------------

TAM_SAYI_IPUCU = "Argümanların tam sayı olduğundan emin ol."


def tam_argumanlar(ad, *degerler):
    """Yalnız tam sayılarla çalışan yerleşiğin argümanları: önce hepsinin sayı, sonra hepsinin tam olduğuna bakılır (6.0 ve 6/1
    tamdır; mantık değeri sayı sayılmaz)."""
    for d in degerler:
        if isinstance(d, bool) or not isinstance(d, (int, float, Decimal, Fraction)):
            raise CalismaZamaniHatasi(f"'{ad}' yalnızca tam sayılarla çalışır, {turkce_tur_adi(d)} verildi.",
                                      ipucu=islenen_ipucu(d) or TAM_SAYI_IPUCU)
    tamlar = [tamsayiya_donustur(d) for d in degerler]
    if None in tamlar:
        raise CalismaZamaniHatasi(f"'{ad}' yalnızca tam sayılarla çalışır, kesirli değer verildi.", ipucu=TAM_SAYI_IPUCU)
    return tamlar


def egitim_bit_ve(a, b):
    a_tam, b_tam = tam_argumanlar("bit_ve", a, b)
    return a_tam & b_tam


def egitim_bit_veya(a, b):
    a_tam, b_tam = tam_argumanlar("bit_veya", a, b)
    return a_tam | b_tam


def egitim_bit_ozel_veya(a, b):
    a_tam, b_tam = tam_argumanlar("bit_özel_veya", a, b)
    return a_tam ^ b_tam


def egitim_bit_degil(a):
    a_tam, = tam_argumanlar("bit_değil", a)
    return -a_tam - 1


def egitim_sola_kaydir(a, n):
    a_tam, n_tam = tam_argumanlar("sola_kaydır", a, n)
    if n_tam < 0 or n_tam > 1024:
        raise CalismaZamaniHatasi(
            f"Kaydırma miktarı 0 ile 1024 arasında olmalıdır ({n_tam} verildi).",
            ipucu="Geçerli bir kaydırma miktarı girin."
        )
    return a_tam << n_tam


def egitim_saga_kaydir(a, n):
    a_tam, n_tam = tam_argumanlar("sağa_kaydır", a, n)
    if n_tam < 0 or n_tam > 1024:
        raise CalismaZamaniHatasi(
            f"Kaydırma miktarı 0 ile 1024 arasında olmalıdır ({n_tam} verildi).",
            ipucu="Geçerli bir kaydırma miktarı girin."
        )
    return a_tam >> n_tam


def sistem_bit_ve(a, b, tur="tam64"):
    """Sistem kipi bit_ve: iki tümleyen bit örüntüsü üzerinde AND."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) & int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_bit_veya(a, b, tur="tam64"):
    """Sistem kipi bit_veya: iki tümleyen bit örüntüsü üzerinde OR."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) | int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_bit_ozel_veya(a, b, tur="tam64"):
    """Sistem kipi bit_özel_veya: iki tümleyen bit örüntüsü üzerinde XOR."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    maske = (1 << w) - 1
    ham = (int(a) ^ int(b)) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_bit_degil(a, tur="tam64"):
    """Sistem kipi bit_değil: tamN'de -a - 1; doğalN'de (2^N - 1) - a."""
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    is_isaretli = alt < 0
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    if is_isaretli:
        return -int(a) - 1
    return ((1 << w) - 1) - int(a)


def sistem_sola_kaydir(a, n, tur="tam64"):
    """Sistem kipi sola_kaydır: taşan bitler atılır; n < 0 veya n >= w tuzaktır."""
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    n_val = int(n)
    if n_val < 0 or n_val >= w:
        raise TasmaHatasi(
            f"Geçersiz kaydırma miktarı: {n_val}. '{tur}' ({w} bit) için kaydırma miktarı 0 .. {w - 1} aralığında olmalıdır.",
            ipucu="Kaydırma miktarını türün bit genişliği içinde tut."
        )
    alt, _ = SABIT_GENISLIK_ARALIKLARI.get(tur, (-9223372036854775808, 9223372036854775807))
    is_isaretli = alt < 0
    maske = (1 << w) - 1
    ham = (int(a) << n_val) & maske
    if is_isaretli and ham >= (1 << (w - 1)):
        ham -= (1 << w)
    return ham


def sistem_saga_kaydir(a, n, tur="tam64"):
    """Sistem kipi sağa_kaydır: tamN'de aritmetik, doğalN'de mantıksal; n < 0 veya n >= w tuzaktır."""
    w = 8 if "8" in tur or tur == "bayt" else (16 if "16" in tur else (32 if "32" in tur else 64))
    n_val = int(n)
    if n_val < 0 or n_val >= w:
        raise TasmaHatasi(
            f"Geçersiz kaydırma miktarı: {n_val}. '{tur}' ({w} bit) için kaydırma miktarı 0 .. {w - 1} aralığında olmalıdır.",
            ipucu="Kaydırma miktarını türün bit genişliği içinde tut."
        )
    return int(a) >> n_val


def hazirla_sistem_islem(islec, sonuc_turu):
    """AST işlem düğümü için önbelleklenebilir saf işlem fonksiyonu üretir."""
    if islec in ('==', '!=', '<', '<=', '>', '>='):
        if islec == '==': return lambda a, b: a == b
        if islec == '!=': return lambda a, b: a != b
        if islec == '<':  return lambda a, b: a < b
        if islec == '<=': return lambda a, b: a <= b
        if islec == '>':  return lambda a, b: a > b
        if islec == '>=': return lambda a, b: a >= b

    if islec == 've': return lambda a, b: a and b
    if islec == 'veya': return lambda a, b: a or b

    if islec == '+' and sonuc_turu == 'metin':
        return lambda a, b: str(a) + str(b)

    if sonuc_turu in SABIT_GENISLIK_ARALIKLARI:
        alt, ust = SABIT_GENISLIK_ARALIKLARI[sonuc_turu]
        if islec == '+':
            def op_topla(a, b):
                res = a + b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} + {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_topla

        elif islec == '-':
            def op_cikar(a, b):
                res = a - b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} - {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_cikar

        elif islec == '*':
            def op_carp(a, b):
                res = a * b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} * {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_carp

        elif islec == '//':
            def op_bol(a, b):
                if b == 0:
                    raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
                if alt < 0 and a == alt and b == -1:
                    raise TasmaHatasi(
                        f"Taşma: {a} // {b} = {a // b}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                res = a // b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} // {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_bol

        elif islec == '%':
            def op_kalan(a, b):
                if b == 0:
                    raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
                if alt < 0 and a == alt and b == -1:
                    res = 0
                else:
                    res = a % b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} % {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_kalan

        elif islec == '**':
            def op_us(a, b):
                if b < 0:
                    raise CalismaZamaniHatasi(
                        "Negatif üs hatası: Sistem kipinde tam sayı üssü negatif olamaz.",
                        ipucu="Pozitif bir üs kullan veya gerçek sayıya dönüştür."
                    )
                if a == 0:
                    res = 1 if b == 0 else 0
                elif a == 1:
                    res = 1
                elif a == -1:
                    res = 1 if b % 2 == 0 else -1
                else:
                    if b > 64:
                        raise TasmaHatasi(
                            f"Taşma: {a} ^ {b}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                            ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."
                        )
                    res = a ** b
                if not (alt <= res <= ust):
                    raise TasmaHatasi(
                        f"Taşma: {a} ^ {b} = {res}, '{sonuc_turu}' aralığının ({alt} .. {ust}) dışında.",
                        ipucu="Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
                    )
                return res
            return op_us

    elif sonuc_turu in SISTEM_GERCEK_TURLERI:
        is_g32 = sonuc_turu in ("gerçek32", "gercek32")
        if islec == '/':
            def op_gbol(a, b):
                fa, fb = float(a), float(b)
                if fb == 0.0:
                    raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.", ipucu="Bölenin 0 olmadığını denetle.")
                res = fa / fb
                return gercek32_yuvarla(res) if is_g32 else res
            return op_gbol

        elif islec == '+':
            return (lambda a, b: gercek32_yuvarla(float(a) + float(b))) if is_g32 else (lambda a, b: float(a) + float(b))
        elif islec == '-':
            return (lambda a, b: gercek32_yuvarla(float(a) - float(b))) if is_g32 else (lambda a, b: float(a) - float(b))
        elif islec == '*':
            return (lambda a, b: gercek32_yuvarla(float(a) * float(b))) if is_g32 else (lambda a, b: float(a) * float(b))
        elif islec == '//':
            def op_gflr(a, b):
                fb = float(b)
                if fb == 0.0:
                    raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.")
                res = float(a) // fb
                return gercek32_yuvarla(res) if is_g32 else res
            return op_gflr
        elif islec == '%':
            def op_gmod(a, b):
                fb = float(b)
                if fb == 0.0:
                    raise CalismaZamaniHatasi("Sıfıra bölme hatası: Bölen 0 olamaz.")
                res = float(a) % fb
                return gercek32_yuvarla(res) if is_g32 else res
            return op_gmod
        elif islec == '**':
            return (lambda a, b: gercek32_yuvarla(float(a) ** float(b))) if is_g32 else (lambda a, b: float(a) ** float(b))

    return lambda a, b: sistem_islem(a, islec, b, sonuc_turu)








