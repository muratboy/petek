"""
Petek Programlama Dili - Eğitim Kipi Tür Çıkarımı (tur_cikarimi.py)

Tür yazılmamış eğitim kodunun türlerini derleme için çıkarır. Kurallar:
- Her değişkenin (her işlev örneğinde) tek bir türü vardır; akışa bakılmaz. Bir değişkene hem tam
  hem gerçek atanırsa gerçek olur ve bütün okumalar bu son türü görür (C değişkeni tek türlüdür).
- Bir listenin öğe türü birleşebilen bir hücrede tutulur (union-find). Aynı liste nesnesini
  gösterebilecek bütün değerler (b = a, işlev argümanı ve parametresi, dönüş değeri) aynı hücreyi
  paylaşır; listeye gerçek eklenirse bütün takma adlar gerçek listesi olur (yorumlayıcıdaki
  başvuru anlamı).
- İşlevler argüman türlerinin her birleşimi için ayrı örneklenir (monomorflaştırma). Her örneğin
  düğüm notları ayrı tutulur; kod üretimi bir örneği üretmeden önce onun notlarını geri yükler.
- Çıkarım, hiçbir tür genişlemeyene dek bütün program üzerinde tekrarlanır (sabit nokta). Ara
  turlarda bilinmeyen tür (BosTur) emicidir ve hatalar ertelenir; ardından kesin tur çalışır:
  hatalar yükseltilir ve düğüm notları son türlerle yazılır.
- Desteklenmeyen bir yapı sessizce varsayılan türe düşmez; açık "henüz derlenemiyor" iletisiyle
  reddedilir.
"""

import sys
import os
import copy
import unicodedata
from decimal import Decimal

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

from petek.ayristirici import (
    Dugum,
    SayiDugumu,
    MetinDugumu,
    MantikDugumu,
    BosDugumu,
    ListeDugumu,
    KumeDugumu,
    ListeUreticiDugumu,
    SozlukUreticiDugumu,
    YoksaDugumu,
    OlmazsaDugumu,
    KosulIfadesiDugumu,
    SozlukDugumu,
    DegiskenDugumu,
    IkiTerimliIslemDugumu,
    TekTerimliIslemDugumu,
    IslevCagrisiDugumu,
    EngelliCagriDugumu,
    AkisCagriDugumu,
    ZincirCagriDugumu,
    AdliArgumanDugumu,
    IndeksErisimDugumu,
    DilimDugumu,
    AtamaDugumu,
    DegiskenTanimDugumu,
    EgerDugumu,
    IkenDugumu,
    KezTekrarlaDugumu,
    OlanaKadarDugumu,
    SurekliTekrarlaDugumu,
    IcinDugumu,
    HerDugumu,
    BicimliMetinDugumu,
    IcindeDugumu,
    SecimDugumu,
    KullanDugumu,
    DeneDugumu,
    NitelikErisimDugumu,
    KalipTanimDugumu,
    SuresinceDugumu,
    AriGorevDugumu,
    OrneklerDugumu,
    IslevTanimDugumu,
    KisaIslevDugumu,
    DondurDugumu,
    HataDondurDugumu,
    KirDugumu,
    DevamDugumu,
    ProgramDugumu,
    IfadeDeyimiDugumu,
    TemelTurDugumu,
    DiziTurDugumu,
    JenerikTurDugumu,
    BelkiTurDugumu,
    CokluAtamaDugumu,
    AralikDeseniDugumu,
    CokluDesenDugumu,
    SecimIfadesiDugumu,
    KURUCU_ADLARI,
)
from petek.belirtec import turkce_kucuk, ascii_katla
from petek.calisma import ortaklik_koku, ortaklik_hata_bilgisi


class TuzakDugumu(Dugum):
    """Derleme anında bilinen çalışma anı tuzağı (bulunamayan modül, modülde olmayan öge vb.)."""
    def __init__(self, mesaj, ipucu=None, tur_adi="Çalışma Zamanı Hatası", satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.mesaj = mesaj
        self.ipucu = ipucu
        self.tur_adi = tur_adi


class OrtaklikGeciciDugumu(Dugum):
    """Ortaklık çağrısı (<ad>_daş) sentetik iç çağrılarında önceden hesaplanan argüman yer tutucusu."""
    def __init__(self, satir=0, sutun=0):
        super().__init__(satir, sutun)

    def __repr__(self):
        return f"Tuzak({self.mesaj!r})"


class ModulBlokDugumu(Dugum):
    """Genişletilmiş bir modülün başlatma gövdesini kendi kaynak dosya bağlamında yürütür."""
    def __init__(self, kaynak_id, mod_id, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kaynak_id = kaynak_id
        self.mod_id = mod_id
        self.govde = govde

    def __repr__(self):
        return f"ModülBlok(kaynak={self.kaynak_id}, mod={self.mod_id}, {len(self.govde)} deyim)"


class ModulBilgisi:
    """Genişletilen bir .bal modülünün dışa aktarım tablosu."""
    def __init__(self, mod_id, kaynak_id, kisa_ad, dosya_yolu, onek):
        self.mod_id = mod_id
        self.kaynak_id = kaynak_id
        self.kisa_ad = kisa_ad
        self.dosya_yolu = dosya_yolu
        self.onek = onek
        # uye_adi -> ("degisken", snap_ad, ic_ad)
        #          | ("kosullu_degisken", ic_ad)
        #          | ("islev", gercek_ad, fn_dugum)
        #          | ("kalip", gercek_ad, kalip_dugum)
        #          | ("modul", alt_ModulBilgisi)
        self.uyeler = {}


class TurCikarimHatasi(Exception):
    """
    Tür çıkarımı sırasında karşılaşılan veya desteklenmeyen yapılarda
    kullanıcıya verilen açık ret hatası.
    """
    def __init__(self, mesaj, satir=None, sutun=None, ipucu=None, kesin=False):
        self.mesaj = mesaj
        self.satir = satir
        self.sutun = sutun
        # kesin: derleyicinin eksiği değil, program hatası (yorumlayıcı da bu işlemi yaparken aynı iletiyle durur);
        # ileti ve ipucu yorumlayıcınınkidir, "yorumlayıcıda çalıştır" önerilmez.
        self.kesin = kesin
        if not ipucu and "CSV değeri" in mesaj:
            ipucu = "Değeri önce sayı(...) ya da metin(...) ile dönüştür ya da yorumlayıcıda çalıştır: petek program.bal"
        self.ipucu = ipucu if kesin else (ipucu or "Yorumlayıcıda çalıştırabilirsin: petek program.bal")
        super().__init__(mesaj)

    def bicimlendir(self):
        if self.kesin:
            konum = f" (Satır {self.satir})" if self.satir else ""
            ipucu = self.ipucu or "Bu işlem yorumlayıcıda da hata verir."
            return f"Bu programda hata var{konum}: {self.mesaj}\nİpucu: {ipucu}"
        konum = f" (Satır {self.satir})" if self.satir else ""
        return f"Bu program henüz derlenemiyor: {self.mesaj}{konum}\nİpucu: {self.ipucu}"


# -----------------------------------------------------------------------------
# Tür Temsilleri
# -----------------------------------------------------------------------------

class Tur:
    def c_tur(self):
        raise NotImplementedError

    def etiket(self):
        raise NotImplementedError


class TamTur(Tur):
    def __repr__(self):
        return "tam"

    def __eq__(self, other):
        return isinstance(other, TamTur)

    def __hash__(self):
        return hash("tam")

    def c_tur(self):
        return "int64_t"

    def etiket(self):
        return "tam"


class GercekTur(Tur):
    def __repr__(self):
        return "gerçek"

    def __eq__(self, other):
        return isinstance(other, GercekTur)

    def __hash__(self):
        return hash("gercek")

    def c_tur(self):
        return "p_gercek"  # çalışma anında: double (--hızlı-gerçek) ya da p_sayi (tam | libmpdec ondalık)

    def etiket(self):
        return "gercek"


class KesirTur(Tur):
    """Kesin kesir (Python Fraction) ya da tam sayı (Python int) taşıyan değer: C'de p_kesir {p, q}; q == 0 tam
    sayı p, q >= 1 sadeleşmiş kesir p/q. tam ile kesir birleşince kesir olur (değer çalışma anında kendi türünü,
    tam ya da kesir, korur); kesir ile gerçek aynı değerde birleşemez (açık ret)."""
    def __repr__(self):
        return "kesir"

    def __eq__(self, other):
        return isinstance(other, KesirTur)

    def __hash__(self):
        return hash("kesir")

    def c_tur(self):
        return "p_kesir"

    def etiket(self):
        return "kesir"


class MantikTur(Tur):
    def __repr__(self):
        return "mantık"

    def __eq__(self, other):
        return isinstance(other, MantikTur)

    def __hash__(self):
        return hash("mantik")

    def c_tur(self):
        return "bool"

    def etiket(self):
        return "mantik"


class MetinTur(Tur):
    def __repr__(self):
        return "metin"

    def __eq__(self, other):
        return isinstance(other, MetinTur)

    def __hash__(self):
        return hash("metin")

    def c_tur(self):
        return "const char*"

    def etiket(self):
        return "metin"


class BosTur(Tur):
    """Henüz bilinmeyen tür (örn. hiç doldurulmayan [] listesinin öğesi). Ara turlarda emicidir;
    kesin turdan sonra kalırsa (yalnız boş listeden gelen değerler) tam sayılır."""
    def __repr__(self):
        return "bilinmiyor"

    def __eq__(self, other):
        return isinstance(other, BosTur)

    def __hash__(self):
        return hash("bos")

    def c_tur(self):
        return "int64_t"

    def etiket(self):
        return "tam"


class BosDegerTur(Tur):
    """Petek'in gerçek 'boş' (None) değer türü: boş sabiti, değersiz değişken, değersiz işlev dönüşü."""
    def __repr__(self):
        return "boş"

    def __eq__(self, other):
        return isinstance(other, BosDegerTur)

    def __hash__(self):
        return hash("bos_deger")

    def c_tur(self):
        return "uint8_t"

    def etiket(self):
        return "bos"


BosDondurTur = BosDegerTur


class BelkiTur(Tur):
    """boş olabilen somut değer türü: belki[T] (içinde asla BelkiTur, BosDegerTur ya da BosTur olmaz)."""
    def __init__(self, ic_tur):
        self.ic_tur = ic_tur

    def __repr__(self):
        return f"belki[{self.ic_tur}]"

    def __eq__(self, other):
        return isinstance(other, BelkiTur) and self.ic_tur == other.ic_tur

    def __hash__(self):
        return hash(("belki", self.ic_tur))

    def c_tur(self):
        return f"p_belki_{self.ic_tur.etiket()}"

    def etiket(self):
        return f"belki_{self.ic_tur.etiket()}"


class DegerTur(Tur):
    """Çalışma anında boş, sayı ya da metin olabilen skaler değer (CSV alanı: csv_oku/csv_çöz). C'de p_deger {tür, sayı,
    metin}; işlemler yorumlayıcının calisma.islem kuralını çalışma anında izler, tür uyuşmazlığında aynı iletiyle durur.
    boş, tam, gerçek ve metinle birleşince değer olur; başka türlerle birleşemez (açık ret)."""
    def __repr__(self):
        return "CSV değeri"

    def __eq__(self, other):
        return isinstance(other, DegerTur)

    def __hash__(self):
        return hash("deger")

    def c_tur(self):
        return "p_deger"

    def etiket(self):
        return "deger"


def belki_yap(tur):
    """Bir türü idempotent olarak belki[T] yapar (BosDegerTur / BelkiTur aynen kalır)."""
    if isinstance(tur, (BosDegerTur, BelkiTur, DegerTur)):
        return tur
    if tur is None or isinstance(tur, BosTur):
        return BosDegerTur()
    return BelkiTur(tur)


def belkisiz(tur):
    """BelkiTur(T) -> T, öteki türler aynen."""
    return tur.ic_tur if isinstance(tur, BelkiTur) else tur


class TurHucresi:
    """Birleşebilen tür değişkeni (union-find). Aynı liste nesnesini gösterebilecek değerler aynı
    hücreyi paylaşır; hücrenin türü genişleyince bütün takma adlar onu görür."""
    degisim = 0  # Herhangi bir hücre ya da tür tablosu değiştikçe artar; sabit nokta bununla izlenir.

    __slots__ = ("ebeveyn", "tur")

    def __init__(self, tur=None):
        self.ebeveyn = None
        self.tur = tur if tur is not None else BosTur()

    def kok(self):
        h = self
        while h.ebeveyn is not None:
            h = h.ebeveyn
        # Yol sıkıştırma
        k = self
        while k.ebeveyn is not None and k.ebeveyn is not h:
            sonraki = k.ebeveyn
            k.ebeveyn = h
            k = sonraki
        return h

    def coz(self):
        return self.kok().tur

    def genislet(self, tur, dugum=None):
        if tur is None:
            return
        k = self.kok()
        _kendini_icerme_denetle(tur, k, dugum)
        yeni = tur_birlestir(k.tur, tur, dugum=dugum)
        if not ayni_tur(k.tur, yeni):
            k.tur = yeni
            TurHucresi.degisim += 1

    def birlestir(self, diger, dugum=None):
        a, b = self.kok(), diger.kok()
        if a is b:
            return
        _kendini_icerme_denetle(b.tur, a, dugum)
        _kendini_icerme_denetle(a.tur, b, dugum)
        yeni = tur_birlestir(a.tur, b.tur, dugum=dugum)
        b.ebeveyn = a
        a.tur = yeni
        TurHucresi.degisim += 1


def _kendini_icerme_denetle(tur, kok, dugum, derinlik=0):
    """Bir liste, sözlük ya da işlev türü kendini (doğrudan ya da iç içe) içeremez: sonsuz tür olurdu."""
    if derinlik > 16:
        raise TurCikarimHatasi("16 kattan derin iç içe tür derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
    if isinstance(tur, BelkiTur):
        _kendini_icerme_denetle(tur.ic_tur, kok, dugum, derinlik)
    elif isinstance(tur, ListeTur):
        if tur.hucre.kok() is kok:
            raise TurCikarimHatasi("kendini içeren liste derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(tur.hucre.kok().tur, kok, dugum, derinlik + 1)
    elif isinstance(tur, SozlukTur):
        sh = tur.hucre.kok()
        if sh is kok or sh.anahtar_hucre.kok() is kok or sh.deger_hucre.kok() is kok:
            raise TurCikarimHatasi("kendini içeren sözlük derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(sh.anahtar_hucre.kok().tur, kok, dugum, derinlik + 1)
        _kendini_icerme_denetle(sh.deger_hucre.kok().tur, kok, dugum, derinlik + 1)
    elif isinstance(tur, IslevTur):
        ih = tur.hucre.kok()
        if ih is kok:
            raise TurCikarimHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        for ph in ih.param_hucreleri:
            if ph.kok() is kok:
                raise TurCikarimHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
            _kendini_icerme_denetle(ph.kok().tur, kok, dugum, derinlik + 1)
        if ih.donus_hucresi.kok() is kok:
            raise TurCikarimHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(ih.donus_hucresi.kok().tur, kok, dugum, derinlik + 1)


def anahtar_olabilir_mi(tur):
    """Sözlük anahtarı / küme elemanı olarak karma (hash) alınabilen tür mü? (tam, gerçek, kesir, metin, mantık, boş ve belki hali)"""
    ic = belkisiz(tur)
    return isinstance(ic, (BosTur, TamTur, GercekTur, KesirTur, MantikTur, MetinTur, BosDegerTur, DegerTur))



def _kalip_c_parca(ad):
    return "".join(
        ch if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") else f"_u{ord(ch):04x}"
        for ch in ad
    )


class KalipBilgisi:
    """Eğitim derleyicisinde bir 'kalıp' / 'hücre' tanımının çıkarılan alan ve metot bilgileri."""
    def __init__(self, dugum):
        self.dugum = dugum
        self.ad = dugum.ad
        self.gorunen_ad = getattr(dugum, "gorunen_ad", None) or dugum.ad
        self.modul_id = getattr(dugum, "modul_id", 0)
        self.kaynak_id = getattr(dugum, "kaynak_id", 0)
        self.bildirilen_alanlar = []         # [(alan_adi, deger_dugumu, deyim, bildirilen_tur)]
        self.bildirilen_alan_adlari = []     # [alan_adi, ...]
        self.kurucu_alan_adlari = []         # kurucuda bu.x = ... ile eklenen bildirilmemiş alanlar
        self.tum_alan_adlari = []            # bildirilen + kurucu (Python nitelik ekleme sırası)
        self.alan_turleri = {}               # alan_adi -> Tur
        self.alan_satirlari = {}             # alan_adi -> ilk satır
        self.metotlar = {}                   # metot_adi -> IslevTanimDugumu
        self.kurucu = None                   # IslevTanimDugumu veya None
        self.alan_notlari = {}               # alan varsayılan düğümlerine düşülen notlar
        self.eksik_adlari = []               # programda okunan ama kalıpta olmayan adlar (çalışma anı hatası + öneri)


class KalipTur(Tur):
    """Bir kalıptan üretilen nesne türü (C'de arena işaretçisi: p_kalip_<Ad>*)."""
    def __init__(self, ad, bilgi=None):
        self.ad = ad
        self.bilgi = bilgi

    @property
    def gorunen_ad(self):
        return self.bilgi.gorunen_ad if self.bilgi is not None else self.ad

    def __repr__(self):
        return self.gorunen_ad

    def __eq__(self, other):
        return isinstance(other, KalipTur) and self.ad == other.ad

    def __hash__(self):
        return hash(("kalip", self.ad))

    def etiket(self):
        return f"kalip_{_kalip_c_parca(self.ad)}"

    def c_tur(self):
        return f"p_{self.etiket()}*"


class SozlukHucresi:
    """Birleşebilen sözlük anahtar/değer hücre çifti (union-find)."""
    __slots__ = ("ebeveyn", "anahtar_hucre", "deger_hucre")

    def __init__(self, anahtar=None, deger=None):
        self.ebeveyn = None
        self.anahtar_hucre = anahtar if isinstance(anahtar, TurHucresi) else TurHucresi(anahtar)
        self.deger_hucre = deger if isinstance(deger, TurHucresi) else TurHucresi(deger)

    def kok(self):
        h = self
        while h.ebeveyn is not None:
            h = h.ebeveyn
        k = self
        while k.ebeveyn is not None and k.ebeveyn is not h:
            sonraki = k.ebeveyn
            k.ebeveyn = h
            k = sonraki
        return h

    def birlestir(self, diger, dugum=None):
        a, b = self.kok(), diger.kok()
        if a is b:
            return
        a.anahtar_hucre.birlestir(b.anahtar_hucre, dugum)
        a.deger_hucre.birlestir(b.deger_hucre, dugum)
        b.ebeveyn = a
        TurHucresi.degisim += 1


class SozlukTur(Tur):
    """Tek türlü anahtar/değer sözlük türü: sözlük[A, D]."""
    def __init__(self, anahtar=None, deger=None):
        if isinstance(anahtar, SozlukHucresi):
            self.hucre = anahtar
        else:
            self.hucre = SozlukHucresi(anahtar, deger)

    @property
    def anahtar_turu(self):
        return self.hucre.kok().anahtar_hucre.coz()

    @property
    def deger_turu(self):
        return self.hucre.kok().deger_hucre.coz()

    def __repr__(self):
        return f"sözlük[{self.anahtar_turu}, {self.deger_turu}]"

    def __eq__(self, other):
        return (
            isinstance(other, SozlukTur)
            and self.anahtar_turu == other.anahtar_turu
            and self.deger_turu == other.deger_turu
        )

    def __hash__(self):
        return hash("sozluk")

    def etiket(self):
        return f"sozluk_{self.anahtar_turu.etiket()}__v_{self.deger_turu.etiket()}"

    def c_tur(self):
        return f"p_{self.etiket()}*"


class KayitSozlukTur(Tur):
    """Sabit anahtarlı sistem yerleşik sözlüğü (dosya_bilgisi, komut_sonucu).
    Çalışma anında sözlük gibi davranır (tür='sözlük', yaz, ==, uzunluk, anahtarlar, içinde, al, [])."""
    def __init__(self, ad, alanlar):
        self.ad = ad
        self.alanlar = alanlar  # ((anahtar_str, c_alan_adi, tur), ...)

    def alan_bul(self, anahtar):
        for a, c_ad, tur in self.alanlar:
            if a == anahtar:
                return c_ad, tur
        return None

    def __repr__(self):
        return f"sözlük({self.ad})"

    def __eq__(self, other):
        return isinstance(other, KayitSozlukTur) and self.ad == other.ad

    def __hash__(self):
        return hash(("kayit_sozluk", self.ad))

    def etiket(self):
        return f"kayit_{self.ad}"

    def c_tur(self):
        return f"p_kayit_{self.ad}*"


DOSYA_BILGISI_TUR = KayitSozlukTur("dosya_bilgisi", (
    ("boyut", "boyut", TamTur()),
    ("değiştirilme", "degistirilme", GercekTur()),
    ("klasör_mü", "klasor_mu", MantikTur()),
))

KOMUT_SONUCU_TUR = KayitSozlukTur("komut_sonucu", (
    ("kod", "kod", TamTur()),
    ("çıktı", "cikti", MetinTur()),
    ("hata", "hata", MetinTur()),
))


class IslevImzaHucresi:
    """Birleşebilen işlev imzası (union-find). Aynı değişkene, listeye ya da parametreye akan işlev
    değerleri aynı imza hücresini paylaşır."""
    __slots__ = ("ebeveyn", "param_hucreleri", "donus_hucresi", "kaynaklar")

    def __init__(self, param_sayisi):
        self.ebeveyn = None
        self.param_hucreleri = [TurHucresi() for _ in range(param_sayisi)]
        self.donus_hucresi = TurHucresi()
        self.kaynaklar = []

    def kok(self):
        h = self
        while h.ebeveyn is not None:
            h = h.ebeveyn
        k = self
        while k.ebeveyn is not None and k.ebeveyn is not h:
            sonraki = k.ebeveyn
            k.ebeveyn = h
            k = sonraki
        return h

    def kaynak_ekle(self, kaynak):
        k = self.kok()
        if kaynak not in k.kaynaklar:
            k.kaynaklar.append(kaynak)
            TurHucresi.degisim += 1

    def birlestir(self, diger, dugum=None):
        a, b = self.kok(), diger.kok()
        if a is b:
            return
        if len(a.param_hucreleri) != len(b.param_hucreleri):
            raise TurCikarimHatasi(
                f"farklı parametre sayılı işlevler birleştirilemez ({len(a.param_hucreleri)} ve {len(b.param_hucreleri)})",
                satir=getattr(dugum, "satir", None),
            )
        for pa, pb in zip(a.param_hucreleri, b.param_hucreleri):
            pa.birlestir(pb, dugum)
        a.donus_hucresi.birlestir(b.donus_hucresi, dugum)
        for kyn in b.kaynaklar:
            if kyn not in a.kaynaklar:
                a.kaynaklar.append(kyn)
        b.ebeveyn = a
        TurHucresi.degisim += 1


class IslevTur(Tur):
    """Birinci sınıf işlev / kapanış türü: (T1, T2) => R."""
    def __init__(self, param_sayisi_veya_hucre):
        if isinstance(param_sayisi_veya_hucre, IslevImzaHucresi):
            self.hucre = param_sayisi_veya_hucre
        else:
            self.hucre = IslevImzaHucresi(param_sayisi_veya_hucre)

    @property
    def param_sayisi(self):
        return len(self.hucre.kok().param_hucreleri)

    @property
    def param_turleri(self):
        return tuple(h.coz() for h in self.hucre.kok().param_hucreleri)

    @property
    def donus_turu(self):
        return self.hucre.kok().donus_hucresi.coz()

    def __repr__(self):
        ps = ", ".join(str(t) for t in self.param_turleri)
        return f"işlev({ps}) => {self.donus_turu}"

    def __eq__(self, other):
        return (
            isinstance(other, IslevTur)
            and self.param_turleri == other.param_turleri
            and self.donus_turu == other.donus_turu
        )

    def __hash__(self):
        return hash(("islev", self.param_sayisi))

    def etiket(self):
        pt = self.param_turleri
        p_ek = "_".join(t.etiket() for t in pt) if pt else "yok"
        return f"islev_{len(pt)}_{p_ek}__d_{self.donus_turu.etiket()}"

    def c_tur(self):
        return f"p_{self.etiket()}*"


class ListeTur(Tur):
    def __init__(self, eleman=None):
        if isinstance(eleman, TurHucresi):
            self.hucre = eleman
        else:
            self.hucre = TurHucresi(eleman if eleman is not None else BosTur())

    @property
    def eleman_turu(self):
        return self.hucre.coz()

    def __repr__(self):
        return f"liste[{self.eleman_turu}]"

    def __eq__(self, other):
        return isinstance(other, ListeTur) and self.eleman_turu == other.eleman_turu

    def __hash__(self):
        return hash("liste")  # hücre genişleyebilir; karma sabit kalmalı

    def _oge_etiketi(self):
        return self.eleman_turu.etiket()

    def c_tur(self):
        return f"p_liste_{self._oge_etiketi()}*"

    def etiket(self):
        return f"liste_{self._oge_etiketi()}"


class KumeTur(Tur):
    """Tek türlü küme: küme[T] (calisma.Kume: ekleme sıralı, eşitliği sırasız). Öğe türü listeler gibi birleşebilen bir
    hücrededir: aynı küme nesnesini gösterebilecek değerler (b = a, argüman, dönüş) aynı hücreyi paylaşır."""
    def __init__(self, eleman=None):
        if isinstance(eleman, TurHucresi):
            self.hucre = eleman
        else:
            self.hucre = TurHucresi(eleman if eleman is not None else BosTur())

    @property
    def eleman_turu(self):
        return self.hucre.coz()

    def __repr__(self):
        return f"küme[{self.eleman_turu}]"

    def __eq__(self, other):
        return isinstance(other, KumeTur) and self.eleman_turu == other.eleman_turu

    def __hash__(self):
        return hash("kume")

    def etiket(self):
        return f"kume_{self.eleman_turu.etiket()}"

    def c_tur(self):
        return f"p_{self.etiket()}*"


class KumeListesiDugumu(Dugum):
    """Kod üretiminde kümenin anlık liste görüntüsü (yorumlayıcıda list(küme)): kümeyi dizi gibi gezen yerleşiklere
    (toplam, sırala, eşle ...) verilir. Tür çıkarımından sonra kurulur; türü kümeyle öğe hücresini paylaşan listedir."""
    def __init__(self, ifade, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ifade = ifade

    def __repr__(self):
        return f"KümeListesi({self.ifade!r})"


# Kümeyi Python'daki gibi list(küme) ile dizi olarak gezen yerleşikler (yerlesik._dizi_ogeleri, toplam ...): ilk argüman
KUME_LISTE_YERLESIKLERI = {
    "toplam", "carpim", "ortalama", "en_buyuk", "en_kucuk", "sirala", "esle", "suz", "say", "grupla",
    "hepsi_mi", "herhangi_mi",
}


def _negatif_sabit_mi(e):
    """-1, -2 gibi negatif tam sayı sabiti mi?"""
    return (isinstance(e, TekTerimliIslemDugumu) and e.islec == "-" and isinstance(e.ifade, SayiDugumu)
            and isinstance(e.ifade.deger, int) and e.ifade.deger > 0)


def ayni_tur(a, b):
    """Tablo değişikliği izlemek için: aynı nesne, aynı hücreli liste/sözlük/işlev ya da eşit temel tür."""
    if a is b:
        return True
    if isinstance(a, BelkiTur) and isinstance(b, BelkiTur):
        return ayni_tur(a.ic_tur, b.ic_tur)
    if isinstance(a, ListeTur) and isinstance(b, ListeTur):
        return a.hucre.kok() is b.hucre.kok()
    if isinstance(a, KumeTur) and isinstance(b, KumeTur):
        return a.hucre.kok() is b.hucre.kok()
    if isinstance(a, SozlukTur) and isinstance(b, SozlukTur):
        return a.hucre.kok() is b.hucre.kok()
    if isinstance(a, IslevTur) and isinstance(b, IslevTur):
        return a.hucre.kok() is b.hucre.kok()
    if isinstance(a, (ListeTur, KumeTur, SozlukTur, IslevTur)) or isinstance(b, (ListeTur, KumeTur, SozlukTur, IslevTur)):
        return False
    return a == b


SAYI_TURLERI = (TamTur, GercekTur)
# Kesir de sayıdır; ama gerçekle aynı değerde birleşemediği için SAYI_TURLERI'ne girmez (her kullanım yeri ayrıca ele alır)
KESIRLI_SAYI_TURLERI = (TamTur, GercekTur, KesirTur)


def tur_birlestir(t1, t2, dugum=None, degisken_adi=None, satir1=None, satir2=None):
    """
    İki türü birleştirir (değer akışı):
    - Biri bilinmiyorsa diğeri döner.
    - Biri boş (BosDegerTur) ya da belki[T] ise sonuç belki[birleşik_iç_tür] olur.
    - İki liste: öğe hücreleri birleşir (takma ad), aynı liste türü döner.
    - İki işlev: imza hücreleri birleşir, aynı işlev türü döner.
    - tam ile gerçek birleşirse gerçek olur.
    - Aksi halde TurCikarimHatasi fırlatılır.
    """
    if t1 is None or isinstance(t1, BosTur):
        return t2 if t2 is not None else t1
    if t2 is None or isinstance(t2, BosTur):
        return t1
    if isinstance(t1, DegerTur) or isinstance(t2, DegerTur):
        diger = belkisiz(t2 if isinstance(t1, DegerTur) else t1)
        if isinstance(diger, (DegerTur, TamTur, GercekTur, MetinTur, BosDegerTur)):
            return t1 if isinstance(t1, DegerTur) else t2
    if isinstance(t1, BosDegerTur) and isinstance(t2, BosDegerTur):
        return t1
    if isinstance(t1, BosDegerTur):
        return belki_yap(t2)
    if isinstance(t2, BosDegerTur):
        return belki_yap(t1)
    if isinstance(t1, BelkiTur) and isinstance(t2, BelkiTur):
        ic = tur_birlestir(t1.ic_tur, t2.ic_tur, dugum=dugum, degisken_adi=degisken_adi, satir1=satir1, satir2=satir2)
        return t1 if ayni_tur(ic, t1.ic_tur) else BelkiTur(ic)
    if isinstance(t1, BelkiTur):
        ic = tur_birlestir(t1.ic_tur, t2, dugum=dugum, degisken_adi=degisken_adi, satir1=satir1, satir2=satir2)
        return t1 if ayni_tur(ic, t1.ic_tur) else BelkiTur(ic)
    if isinstance(t2, BelkiTur):
        ic = tur_birlestir(t1, t2.ic_tur, dugum=dugum, degisken_adi=degisken_adi, satir1=satir1, satir2=satir2)
        return t2 if ayni_tur(ic, t2.ic_tur) else BelkiTur(ic)
    if isinstance(t1, ListeTur) and isinstance(t2, ListeTur):
        t1.hucre.birlestir(t2.hucre, dugum)
        return t1
    if isinstance(t1, KumeTur) and isinstance(t2, KumeTur):
        t1.hucre.birlestir(t2.hucre, dugum)
        return t1
    if isinstance(t1, SozlukTur) and isinstance(t2, SozlukTur):
        t1.hucre.birlestir(t2.hucre, dugum)
        return t1
    if isinstance(t1, IslevTur) and isinstance(t2, IslevTur):
        t1.hucre.birlestir(t2.hucre, dugum)
        return t1
    if t1 == t2:
        return t1
    if isinstance(t1, KesirTur) and isinstance(t2, TamTur):
        return t1
    if isinstance(t2, KesirTur) and isinstance(t1, TamTur):
        return t2
    if isinstance(t1, SAYI_TURLERI) and isinstance(t2, SAYI_TURLERI):
        return GercekTur()

    satir = getattr(dugum, "satir", 0) if dugum else (satir2 or satir1 or 0)
    if degisken_adi and satir1 and satir2:
        raise TurCikarimHatasi(
            f"'{degisken_adi}' önce {t1}, sonra {t2} oluyor (Satır {satir1} ve {satir2})",
            satir=satir2
        )
    if degisken_adi:
        raise TurCikarimHatasi(f"'{degisken_adi}' için uyumsuz türler: {t1} ve {t2}", satir=satir)
    raise TurCikarimHatasi(f"uyumsuz türler: {t1} ve {t2}", satir=satir)


def ast_tur_coz(tur_dugumu):
    """Eğer AST'de tür bildirimi (x: tam, x: belki tam) varsa bunu Tur nesnesine dönüştürür."""
    if tur_dugumu is None:
        return None
    if isinstance(tur_dugumu, TemelTurDugumu):
        ad = ascii_katla(turkce_kucuk(tur_dugumu.ad))
        if ad in ("tam", "tam64", "tam32", "tam16", "tam8", "sayi"):
            return TamTur()
        if ad in ("gercek", "gercek64", "gercek32", "ondalik"):
            return GercekTur()
        if ad == "kesir":
            return KesirTur()
        if ad == "mantik":
            return MantikTur()
        if ad in ("metin", "yazi", "karakter"):
            return MetinTur()
        if ad in ("bos", "yok"):
            return BosDegerTur()
    elif isinstance(tur_dugumu, BelkiTurDugumu):
        alt = ast_tur_coz(tur_dugumu.hedef_tur)
        return belki_yap(alt)
    elif isinstance(tur_dugumu, DiziTurDugumu):
        alt = ast_tur_coz(tur_dugumu.eleman_turu)
        return ListeTur(alt or TamTur())
    elif isinstance(tur_dugumu, JenerikTurDugumu):
        ad = ascii_katla(turkce_kucuk(tur_dugumu.ad))
        if ad in ("liste", "dizi") and len(tur_dugumu.parametreler) == 1:
            alt = ast_tur_coz(tur_dugumu.parametreler[0])
            return ListeTur(alt or TamTur())
        if ad == "sozluk" and len(tur_dugumu.parametreler) == 2:
            ka = ast_tur_coz(tur_dugumu.parametreler[0])
            kd = ast_tur_coz(tur_dugumu.parametreler[1])
            return SozlukTur(ka or MetinTur(), kd or TamTur())
    raise TurCikarimHatasi(f"tür bildirimi derlemede desteklenmiyor: {getattr(tur_dugumu, 'ad', tur_dugumu)}",
                           satir=getattr(tur_dugumu, "satir", None))


# -----------------------------------------------------------------------------
# Desteklenmeyen Yapıların Taraması
# -----------------------------------------------------------------------------

DESTEKLENMEYEN_YERLESIKLER = {
    "cizim_temizle": "arı çizim modülü derlemede desteklenmiyor",
    "renk": "arı çizim modülü derlemede desteklenmiyor",
    "petek_ciz": "arı çizim modülü derlemede desteklenmiyor",
    "saga_don": "arı çizim modülü derlemede desteklenmiyor",
    "sola_don": "arı çizim modülü derlemede desteklenmiyor",
    "ekrana_ciz": "arı çizim modülü derlemede desteklenmiyor",
    "cizim_kaydet": "arı çizim modülü derlemede desteklenmiyor",
    "json_coz": "json işlemleri derlemede desteklenmiyor",
    "json_metin": "json işlemleri derlemede desteklenmiyor",
}

# Yan etkisiz yerleşikler: argümanlarındaki çağrılar dışında durumu değiştirmezler (değerlendirme sırası için).
SAF_YERLESIKLER = {
    "uzunluk", "toplam", "en_buyuk", "en_kucuk", "mutlak", "karekok",
    "cift_mi", "tek_mi", "metin", "sayi", "aralik", "bos_mu", "deger_al",
    "anahtarlar", "degerler", "al",
    "bayt_sayisi", "baytlar", "bayttan_metin", "karakter_sayisi", "karakterler",
    "sinus", "kosinus", "tanjant", "yakin_mi", "kes_bol", "kes_kalan",
    "bit_ve", "bit_veya", "bit_ozel_veya", "bit_degil", "sola_kaydir", "saga_kaydir",
    "kopya", "kesir", "pay", "payda", "kesir_mi", "kume", "birlesim", "kesisim", "fark", "alt_kume_mi", "kume_mi",
}

# Gölgeleme olmadığında yerleşik sabit olarak çözülen adlar (yerlesik.py satır 1558 ile birebir)
_YERLESIK_SABITLER = {
    "PI": Decimal("3.141592653589793"),
    "pi": Decimal("3.141592653589793"),
}


def _sabit_tam_degeri(d):
    """Düğüm bir tam sayı sabitiyse (ya da eksi işaretli sabit) değerini, değilse None döndürür."""
    if isinstance(d, SayiDugumu) and isinstance(d.deger, int) and not isinstance(d.deger, bool):
        return d.deger
    if isinstance(d, TekTerimliIslemDugumu) and d.islec in ("-", "+") and isinstance(d.ifade, SayiDugumu) \
            and isinstance(d.ifade.deger, int) and not isinstance(d.ifade.deger, bool):
        return -d.ifade.deger if d.islec == "-" else d.ifade.deger
    return None


_SABIT_YOK = object()


def _sabit_degeri(d):
    """Derleme anında değeri belli sabit ifade (sayı, metin, mantık, boş, işaretli sayı, sabitlerden liste); değilse
    _SABIT_YOK. Kesin hata iletisi yorumlayıcıdaki gibi kullanıcının değerleriyle üretilsin diye."""
    if isinstance(d, (SayiDugumu, MetinDugumu, MantikDugumu)):
        return d.deger
    if isinstance(d, BosDugumu):
        return None
    if isinstance(d, TekTerimliIslemDugumu) and d.islec in ("-", "+") and isinstance(d.ifade, SayiDugumu) \
            and not isinstance(d.ifade.deger, bool):
        return -d.ifade.deger if d.islec == "-" else d.ifade.deger
    if isinstance(d, ListeDugumu):
        ogeler = [_sabit_degeri(e) for e in d.elemanlar]
        return _SABIT_YOK if any(o is _SABIT_YOK for o in ogeler) else ogeler
    return _SABIT_YOK


def _tur_temsilcileri(tur):
    """Bir türün yorumlayıcıdaki temsilci değerleri (her çağrıda taze); temsil edilemeyen türde None. Tek öğeli liste
    yoktur: liste çarpımı ipucu değere göre değişmesin (değer bilinmiyorsa genel örnek gösterilir)."""
    from fractions import Fraction
    from petek.calisma import Kume
    if isinstance(tur, TamTur):
        return [0, 3, -2]
    if isinstance(tur, GercekTur):
        return [Decimal("1.5"), Decimal("2.0"), Decimal("-0.5"), Decimal("0.0")]
    if isinstance(tur, KesirTur):
        return [Fraction(1, 2), Fraction(-3, 4), Fraction(2, 1)]  # tam değerli kesir metni tekrarlar
    if isinstance(tur, MantikTur):
        return [True, False]
    if isinstance(tur, MetinTur):
        return ["", "ab", "3"]
    if isinstance(tur, BosDegerTur):
        return [None]
    if isinstance(tur, ListeTur):
        return [[], [1, 2], ["a", "b"]]
    if isinstance(tur, SozlukTur):
        return [{}, {"a": 1}]
    if isinstance(tur, KumeTur):
        return [Kume(), Kume([1])]
    return None


def _deneme_temsilcileri(tur):
    """Yerleşik ve sözlük anahtarı denemeleri için temsilciler: _tur_temsilcileri + kalıp örneği (alansız; kalıbın
    içine bakan bir deneme iç hata verir ve kesin sayılmaz). İşleçlerde kullanılmaz."""
    if isinstance(tur, KalipTur):
        from types import SimpleNamespace
        from petek.yorumlayici import OrnekNesnesi
        return [OrnekNesnesi(SimpleNamespace(ad=tur.gorunen_ad))]
    return _tur_temsilcileri(tur)


def _kesin_hata(islev, sol_degerleri, sag_degerleri):
    """islev(a, b) bütün değer çiftlerinde aynı iletiyle Petek hatası veriyorsa (ileti, ipucu); bir çift bile
    çalışıyorsa ya da iletiler ayrışıyorsa None. İpucu çiftler arasında aynı değilse ipucusuz döner."""
    from petek.hata import PetekHatasi
    if not sol_degerleri or not sag_degerleri:
        return None
    iletiler, ipuclari = set(), set()
    for i in range(len(sol_degerleri)):
        for j in range(len(sag_degerleri)):
            a, b = copy.deepcopy(sol_degerleri[i]), copy.deepcopy(sag_degerleri[j])
            try:
                islev(a, b)
            except PetekHatasi as e:
                iletiler.add(e.mesaj)
                ipuclari.add(e.ipucu)
                continue
            except Exception:
                return None
            return None
    if len(iletiler) != 1:
        return None
    return iletiler.pop(), (ipuclari.pop() if len(ipuclari) == 1 else None)


_YERLESIK_DENEME_BILINMIYOR = object()


def _yerlesik_dene(f, hedef_adi, argumanlar, alici_ifadesi=None):
    """Yerleşiği yorumlayıcının çağırdığı yoldan çalıştırır (yorumlayici._hedefi_cagir: _petek_bilgi bağlaması,
    TypeError çevirisi). Petek hatasında (ileti, ipucu, hata sınıfının adı), başarıda None, başka istisnada
    _YERLESIK_DENEME_BILINMIYOR."""
    from petek.calisma import parametreleri_bagla, yerlesik_cagri_hatasi_isle
    from petek.hata import PetekHatasi
    from petek.yerlesik import YERLESIK_PARAMETRELERI, _VARSAYILAN_YOK
    bilgi = getattr(f, "_petek_bilgi", None)
    if bilgi is None and hedef_adi in YERLESIK_PARAMETRELERI:
        bilgi = (hedef_adi, YERLESIK_PARAMETRELERI[hedef_adi])
    try:
        if bilgi is not None:
            gercek_ad, param_listesi = bilgi
            if hedef_adi in getattr(f, "_petek_adlari", ()):  # iletide çağrıdaki ad (yorumlayici._hedefi_cagir)
                gercek_ad = hedef_adi
            parametreler = [p[0] for p in param_listesi]
            thunklar = {p[0]: (lambda v=p[1]: v) for p in param_listesi if p[1] is not _VARSAYILAN_YOK}
            baglanan = parametreleri_bagla(islev_adi=gercek_ad, parametreler=parametreler,
                                           varsayilan_hesaplayicilar=thunklar, argumanlar=argumanlar, is_kalip=False)
            argumanlar = [baglanan[p] for p in parametreler]
        try:
            f(*argumanlar)
        except TypeError as te:
            raise yerlesik_cagri_hatasi_isle(f, hedef_adi, argumanlar, kwargs={}, te=te,
                                             alici_ifadesi=alici_ifadesi) from None
    except PetekHatasi as e:
        return e.mesaj, e.ipucu, type(e).__name__
    except Exception:
        return _YERLESIK_DENEME_BILINMIYOR
    return None


def statik_bagla(islev_adi, parametreler, varsayilanli, n_konumsal, adlilar, satir, sutun, is_kalip=False, zorunlu=None):
    """Bir çağrının parametre bağlamasını derleme anında calisma.parametreleri_bagla'nın kendisiyle yapar: yer tutucu
    argümanlar ve hesaplanma sırasını kaydeden varsayılan thunk'larıyla. Böylece bağlama, hata iletisi/ipucu/konumu
    ve varsayılanların hesaplanma sırası yorumlayıcıyla birebir aynıdır. adlilar: kaynak sırasıyla [(ad, satir, sutun)].
    Döndürür (baglanan, varsayilan_sirasi, hata): baglanan {param: ("konumsal", i) | ("adli", j) | ("varsayilan", p)}
    ya da None; varsayilan_sirasi hesaplanan varsayılanlı parametreler; hata None ya da (mesaj, ipucu, satir, sutun)."""
    from petek.calisma import parametreleri_bagla
    from petek.hata import CalismaZamaniHatasi
    sira = []

    def thunk_yap(p):
        def thunk():
            sira.append(p)
            return ("varsayilan", p)
        return thunk

    try:
        baglanan = parametreleri_bagla(
            islev_adi, list(parametreler), {p: thunk_yap(p) for p in varsayilanli},
            [("konumsal", i) for i in range(n_konumsal)],
            [(ad, ("adli", j), s, su) for j, (ad, s, su) in enumerate(adlilar)],
            satir=satir, sutun=sutun, is_kalip=is_kalip, zorunlu_denetle=zorunlu)
    except CalismaZamaniHatasi as h:
        return None, sira, (h.mesaj, h.ipucu, h.satir, h.sutun)
    return baglanan, sira, None


def _yerlesik_varsayilan_dugumu(deger, satir, sutun):
    """YERLESIK_PARAMETRELERI tablo varsayılanının (None, mantık, tam/ondalık sayı, metin) sabit düğüm karşılığı."""
    if deger is None:
        return BosDugumu(satir=satir, sutun=sutun)
    if isinstance(deger, bool):
        return MantikDugumu(deger, satir=satir, sutun=sutun)
    if isinstance(deger, int):
        if deger < 0:
            return TekTerimliIslemDugumu("-", SayiDugumu(-deger, satir=satir, sutun=sutun), satir=satir, sutun=sutun)
        return SayiDugumu(deger, satir=satir, sutun=sutun)
    if isinstance(deger, Decimal):
        if deger < 0:
            return TekTerimliIslemDugumu("-", SayiDugumu(-deger, satir=satir, sutun=sutun), satir=satir, sutun=sutun)
        return SayiDugumu(deger, satir=satir, sutun=sutun)
    if isinstance(deger, str):
        return MetinDugumu(deger, satir=satir, sutun=sutun)
    return None


# İç yerleşikler (yalnız derleme hattının indirgemesi üretir): '$' tanımlayıcıda geçersiz olduğundan kullanıcı kodu
# bu adları yazamaz, öneri listelerine de girmezler.
IC_COZ_DENETLE = "$çöz"
IC_ARALIK_ESLES = "$aralık"


def yeni_sozdizimini_indirge(kok):
    """Derleme hattına özgü (yerinde): çoklu atama, desenli seçim deyimi ve değer üreten seçim ifadesini
    derleyicinin bildiği yapılara indirger. Konumlar korunur; hesaplanma sırası yorumlayıcıyla aynıdır.
      a, b = x, y          -> $çN_1 = x; $çN_2 = y; a = $çN_1; b = $çN_2
      a, b = kaynak        -> $çN = kaynak; $çöz($çN, 2); a = $çN[1]; b = $çN[2]
      h değerine göre (desenli)   -> $sN = h; eğer <desen> ise ... yoksa eğer <desen> ise ... değilse ...
      r = h değerine göre: ...    -> $sN = h; r = <desen> ise v1 yoksa ... (şart ifadesi)
    Değer üreten seçim bir deyimin bütün değeriyse ('x =', 'değişken x =', 'döndür', çoklu atama kaynağı) hedef
    deyimden önce geçiciye alınır; yorumlayıcı bu deyimlerde değeri ilk iş olarak hesapladığından sıra aynıdır ve
    bellek ayrılmaz. Öteki yerlerde (bir dalın değeri yine seçimse, 'l[i] =', 'x +=') hemen çağrılan kısa işleve
    indirgenir: ($sN => <şart ifadesi>)(h). Desen koşulu: tek değer '$sN == v', aralık '$aralık($sN, bas, bit)',
    çoklu desen 'veya' zinciri (sırayla, ilk eşleşmede durur). Geçici adlar '$' içerdiği için kullanıcı adlarıyla
    çakışmaz."""
    from petek.calisma import _dugum_alanlari
    sayac = [0]

    def yeni_no():
        sayac[0] += 1
        return sayac[0]

    def degisken(ad, konum):
        return DegiskenDugumu(ad, satir=konum.satir, sutun=konum.sutun)

    def desen_kosulu(hedef_ad, desen):
        if isinstance(desen, CokluDesenDugumu):
            sonuc = desen_kosulu(hedef_ad, desen.desenler[0])
            for alt in desen.desenler[1:]:
                sonuc = IkiTerimliIslemDugumu(sonuc, "veya", desen_kosulu(hedef_ad, alt), satir=alt.satir, sutun=alt.sutun)
            return sonuc
        if isinstance(desen, AralikDeseniDugumu):
            return IslevCagrisiDugumu(
                degisken(IC_ARALIK_ESLES, desen), [degisken(hedef_ad, desen), desen.baslangic, desen.bitis],
                satir=desen.satir, sutun=desen.sutun,
            )
        return IkiTerimliIslemDugumu(degisken(hedef_ad, desen), "==", desen, satir=desen.satir, sutun=desen.sutun)

    def coklu_ac(d):
        no = yeni_no()
        deyimler = []
        if len(d.degerler) == len(d.hedefler):
            okuyucular = []
            for i, deger in enumerate(d.degerler, 1):
                ad = f"$ç{no}_{i}"
                deyimler.append(AtamaDugumu(degisken(ad, deger), deger, "=", satir=deger.satir, sutun=deger.sutun))
                okuyucular.append(lambda h, ad=ad: degisken(ad, h))
        else:
            ad = f"$ç{no}"
            kaynak = d.degerler[0]
            deyimler.append(AtamaDugumu(degisken(ad, kaynak), kaynak, "=", satir=kaynak.satir, sutun=kaynak.sutun))
            denetim = IslevCagrisiDugumu(
                degisken(IC_COZ_DENETLE, d), [degisken(ad, d), SayiDugumu(len(d.hedefler), satir=d.satir, sutun=d.sutun)],
                satir=d.satir, sutun=d.sutun,
            )
            deyimler.append(IfadeDeyimiDugumu(denetim, satir=d.satir, sutun=d.sutun))
            okuyucular = [
                lambda h, i=i: IndeksErisimDugumu(degisken(ad, h), SayiDugumu(i, satir=h.satir, sutun=h.sutun), satir=h.satir, sutun=h.sutun)
                for i in range(len(d.hedefler))
            ]
        for hedef, oku in zip(d.hedefler, okuyucular):
            if d.degisken_tanimi:
                deyimler.append(DegiskenTanimDugumu(hedef.ad, oku(hedef), sabit=d.sabit, satir=hedef.satir, sutun=hedef.sutun))
            else:
                deyimler.append(AtamaDugumu(hedef, oku(hedef), "=", satir=hedef.satir, sutun=hedef.sutun))
        return deyimler

    def desenli_mi(d):
        return isinstance(d, SecimDugumu) and any(
            isinstance(desen, (AralikDeseniDugumu, CokluDesenDugumu)) for desen, _g in d.durumlar
        )

    def secim_ac(d):
        ad = f"$s{yeni_no()}"
        on = AtamaDugumu(degisken(ad, d.hedef), d.hedef, "=", satir=d.hedef.satir, sutun=d.hedef.sutun)
        dallar = [(desen_kosulu(ad, desen), govde) for desen, govde in d.durumlar]
        eger = EgerDugumu(dallar[0][0], dallar[0][1], degilse_egerler=dallar[1:],
                          degilse_govde=list(d.varsayilan or []), satir=d.satir, sutun=d.sutun)
        return [on, eger]

    def secim_kosul_ifadesi(e, ad):
        dallar = [(desen_kosulu(ad, desen), deger) for desen, deger in e.durumlar]
        return KosulIfadesiDugumu(dallar, e.varsayilan, satir=e.satir, sutun=e.sutun)

    def secim_ifadesi_ac(e):
        ad = f"$s{yeni_no()}"
        islev = KisaIslevDugumu([ad], secim_kosul_ifadesi(e, ad), satir=e.satir, sutun=e.sutun)
        return IslevCagrisiDugumu(islev, [e.hedef], satir=e.satir, sutun=e.sutun)

    def secim_one_alinabilir_mi(x):
        if isinstance(x, AtamaDugumu):
            return x.islec == "=" and isinstance(x.hedef, DegiskenDugumu) and isinstance(x.deger, SecimIfadesiDugumu)
        return isinstance(x, (DegiskenTanimDugumu, DondurDugumu)) and isinstance(x.deger, SecimIfadesiDugumu)

    def deyim_ac(x):
        """Tek deyimi indirger; birden çok deyime açılabildiği için liste döndürür."""
        if isinstance(x, OrneklerDugumu):
            return []  # 'örnekler:' derlenmiş programda çalışmaz (yalnız 'petek test')
        if isinstance(x, CokluAtamaDugumu):
            return [y for d in coklu_ac(x) for y in deyim_ac(d)]
        if desenli_mi(x):
            return [y for d in secim_ac(x) for y in deyim_ac(d)]
        if secim_one_alinabilir_mi(x):
            e = x.deger
            ad = f"$s{yeni_no()}"
            on = AtamaDugumu(degisken(ad, e.hedef), ac(e.hedef), "=", satir=e.hedef.satir, sutun=e.hedef.sutun)
            x.deger = secim_kosul_ifadesi(e, ad)
            return [on, ac(x)]
        return [ac(x)]

    def cagri_iceriyor(x):
        if isinstance(x, (IslevCagrisiDugumu, EngelliCagriDugumu, AkisCagriDugumu, ZincirCagriDugumu, AriGorevDugumu)):
            return True
        if isinstance(x, (list, tuple)):
            return any(cagri_iceriyor(y) for y in x)
        if isinstance(x, Dugum):
            return any(cagri_iceriyor(getattr(x, alan, None)) for alan in _dugum_alanlari(type(x)))
        return False

    def zincir_ac(d):
        """Zincirli karşılaştırma: 'a < b < c' -> '(a < b) ve (b < c)'. Ortadaki terimler çağrı içermez (içerirse
        açık ret): ikinci kez okunmaları gözlenemez; hesaplanma sırası ve kısa devre yorumlayıcıyla aynıdır."""
        halkalar = []
        n = d
        while isinstance(n, IkiTerimliIslemDugumu) and getattr(n, "zincirli", False):
            halkalar.append(n)
            n = n.sol
        halkalar.append(n)
        halkalar.reverse()  # halkalar[i]: i. karşılaştırmanın işleci ve konumu
        terimler = [ac(n.sol)] + [ac(h.sag) for h in halkalar]
        for orta in terimler[1:-1]:
            if cagri_iceriyor(orta):
                raise TurCikarimHatasi(
                    "zincirli karşılaştırmada ortadaki terim bir çağrı içeriyor (derlemede desteklenmiyor)",
                    satir=d.satir, sutun=d.sutun,
                    ipucu="Ortadaki değeri önce bir değişkene ata: t = f(x) sonra 0 < t < 10",
                )
        sonuc = None
        for i, h in enumerate(halkalar):
            sol = terimler[i] if i == 0 else copy.deepcopy(terimler[i])
            k = IkiTerimliIslemDugumu(sol, h.islec, terimler[i + 1], satir=h.satir, sutun=h.sutun)
            sonuc = k if sonuc is None else IkiTerimliIslemDugumu(sonuc, "ve", k, satir=h.satir, sutun=h.sutun)
        return sonuc

    def ac(dugum):
        if isinstance(dugum, IkiTerimliIslemDugumu) and getattr(dugum, "zincirli", False):
            return zincir_ac(dugum)
        if isinstance(dugum, list):
            yeni = []
            for x in dugum:
                if isinstance(x, Dugum):
                    yeni.extend(deyim_ac(x))
                else:
                    yeni.append(ac(x))
            dugum[:] = yeni
            return dugum
        if isinstance(dugum, tuple):
            return tuple(ac(x) for x in dugum)
        if isinstance(dugum, dict):
            for k in list(dugum):
                dugum[k] = ac(dugum[k])
            return dugum
        if not isinstance(dugum, Dugum):
            return dugum
        for alan in _dugum_alanlari(type(dugum)):
            deger = getattr(dugum, alan, None)
            if isinstance(deger, (Dugum, list, tuple, dict)):
                setattr(dugum, alan, ac(deger))
        if isinstance(dugum, SecimIfadesiDugumu):
            return secim_ifadesi_ac(dugum)
        return dugum

    return ac(kok)


def desteklenmeyen_yapilari_denetle(ast):
    """AST'de derlemede henüz desteklenmeyen yapıların olup olmadığını denetler."""
    ust_duzey = set(ast.deyimler) if isinstance(ast, ProgramDugumu) else set()
    golgelenen = set()

    def adlari_topla(d):
        if d is None:
            return
        if isinstance(d, IslevTanimDugumu):
            golgelenen.add(d.ad)
            golgelenen.update(d.parametreler or ())
        elif isinstance(d, KisaIslevDugumu):
            golgelenen.update(d.parametreler or ())
        elif isinstance(d, KalipTanimDugumu):
            golgelenen.add(d.ad)
        elif isinstance(d, DegiskenTanimDugumu):
            golgelenen.add(d.ad)
        elif isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu):
            golgelenen.add(d.hedef.ad)
        elif isinstance(d, IcinDugumu) and d.degisken_adi:
            golgelenen.add(d.degisken_adi)
        elif isinstance(d, HerDugumu):
            if d.degisken_adi:
                golgelenen.add(d.degisken_adi)
            if d.degisken_adi2:
                golgelenen.add(d.degisken_adi2)
        for attr in dir(d):
            if attr.startswith("_"):
                continue
            val = getattr(d, attr)
            if isinstance(val, Dugum):
                adlari_topla(val)
            elif isinstance(val, list):
                for item in val:
                    if isinstance(item, Dugum):
                        adlari_topla(item)
                    elif isinstance(item, tuple):
                        for alt in item:
                            if isinstance(alt, Dugum):
                                adlari_topla(alt)
                            elif isinstance(alt, list):
                                for x in alt:
                                    if isinstance(x, Dugum):
                                        adlari_topla(x)

    adlari_topla(ast)

    def ziyaret(d):
        if d is None:
            return
        if isinstance(d, KalipTanimDugumu) and d not in ust_duzey:
            raise TurCikarimHatasi("iç içe kalıp tanımı derlemede henüz desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, HataDondurDugumu):
            raise TurCikarimHatasi("'hata döndür' derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, KullanDugumu):
            raise TurCikarimHatasi("koşul, döngü veya işlev içinde 'kullan' derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, AriGorevDugumu):
            raise TurCikarimHatasi("arı/kuyruk eşzamanlılığı derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, SuresinceDugumu):
            raise TurCikarimHatasi("süresince derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, IslevCagrisiDugumu) and isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            if ad == "kullan" and ad not in golgelenen:
                raise TurCikarimHatasi("ifade olarak 'kullan(...)' çağrısı derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
            if ad and ad not in golgelenen and ascii_katla(turkce_kucuk(ad)) in DESTEKLENMEYEN_YERLESIKLER:
                raise TurCikarimHatasi(DESTEKLENMEYEN_YERLESIKLER[ascii_katla(turkce_kucuk(ad))], satir=d.satir, sutun=d.sutun)

        # Çocuk düğümleri gez
        for attr in dir(d):
            if attr.startswith("_"):
                continue
            val = getattr(d, attr)
            if isinstance(val, Dugum):
                ziyaret(val)
            elif isinstance(val, list):
                for item in val:
                    if isinstance(item, Dugum):
                        ziyaret(item)
                    elif isinstance(item, tuple):
                        for sub in item:
                            if isinstance(sub, Dugum):
                                ziyaret(sub)
            elif isinstance(val, dict):
                for item in val.values():
                    if isinstance(item, Dugum):
                        ziyaret(item)

    ziyaret(ast)


def _kullanilan_adlar(d, adlar):
    """Düğümde geçen değişken adlarını ve nitelik/UFCS adlarını toplar (kapsam gözetmeden; ihtiyatlı)."""
    if d is None:
        return adlar
    if isinstance(d, DegiskenDugumu):
        adlar.add(d.ad)
        kok = ortaklik_koku(d.ad)
        if kok:
            adlar.add(kok)
    elif isinstance(d, NitelikErisimDugumu):
        adlar.add(d.nitelik)
        kok = ortaklik_koku(d.nitelik)
        if kok:
            adlar.add(kok)
    for attr in dir(d):
        if attr.startswith("_"):
            continue
        val = getattr(d, attr)
        if isinstance(val, Dugum):
            _kullanilan_adlar(val, adlar)
        elif isinstance(val, (list, tuple)):
            for item in val:
                if isinstance(item, Dugum):
                    _kullanilan_adlar(item, adlar)
                elif isinstance(item, (list, tuple)):
                    for alt in item:
                        if isinstance(alt, Dugum):
                            _kullanilan_adlar(alt, adlar)
        elif isinstance(val, dict):
            for item in val.values():
                if isinstance(item, Dugum):
                    _kullanilan_adlar(item, adlar)
    return adlar


def tanimdan_once_kullanimi_denetle(ast):
    """Yorumlayıcı üst düzey işlev ve kalıp tanımını ancak o satıra gelince yapar; derlenmiş programda ise bütün
    tanımlar baştan hazırdır. Tanımından önce (doğrudan ya da o noktada çağrılabilecek işlevler üzerinden)
    kullanılan üst düzey işlev/kalıp derlemede açıkça reddedilir; aksi hâlde yorumlayıcının 'tanımlanmamış'
    hatası verdiği program derlenince sessizce çalışırdı. Denetim ihtiyatlıdır: kapsam gözetmez, ölü dalları da sayar."""
    if not isinstance(ast, ProgramDugumu):
        return
    tanim_sira = {}
    govdeler = {}
    for i, d in enumerate(ast.deyimler):
        if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)) and d.ad not in tanim_sira:
            tanim_sira[d.ad] = i
            govdeler[d.ad] = d
    if not tanim_sira:
        return
    tanimli = set(tanim_sira)
    bagimli = {ad: _kullanilan_adlar(g, set()) & tanimli for ad, g in govdeler.items()}
    for i, d in enumerate(ast.deyimler):
        if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
            continue
        gorulen = set()
        yigin = sorted(_kullanilan_adlar(d, set()) & tanimli)
        while yigin:
            ad = yigin.pop()
            if ad in gorulen:
                continue
            gorulen.add(ad)
            if tanim_sira[ad] > i:
                tur_adi = "kalıbı" if isinstance(govdeler[ad], KalipTanimDugumu) else "işlevi"
                raise TurCikarimHatasi(
                    f"'{ad}' {tur_adi} tanımlandığı satırdan önce kullanılıyor; yorumlayıcıda burada '{ad}' henüz tanımlanmamıştır",
                    satir=getattr(d, "satir", None), sutun=getattr(d, "sutun", None),
                    ipucu=f"'{ad}' tanımını kullanıldığı yerden önceye taşı.",
                )
            yigin.extend(sorted(bagimli[ad] - gorulen))


def yan_etkili_mi(e):
    """İfadenin değerlendirilmesi program durumunu değiştirebilir mi? (kullanıcı işlevi, ekle, çıkar ...)
    Değerlendirme sırasının yorumlayıcıdaki gibi soldan sağa kalması için kod üreticisi kullanır."""
    if e is None or not isinstance(e, Dugum):
        return False
    if isinstance(e, (TuzakDugumu, OlmazsaDugumu)):
        return True
    if isinstance(e, EngelliCagriDugumu):
        return yan_etkili_mi(e.kosul) or yan_etkili_mi(e.cagri)
    if isinstance(e, (AkisCagriDugumu, ZincirCagriDugumu)):
        return True
    if isinstance(e, IslevCagrisiDugumu):
        cagri = getattr(e, "cagri_turu", None)
        if cagri in ("kullanici_islevi", "kalip_kur", "kalip_metot", "kalip_alan_cagri", "islev_degeri"):
            return True
        ad = None
        if isinstance(e.hedef, DegiskenDugumu):
            ad = e.hedef.ad
        elif isinstance(e.hedef, NitelikErisimDugumu):
            ad = e.hedef.nitelik
        if ad is None or ascii_katla(turkce_kucuk(ad)) not in SAF_YERLESIKLER:
            return True
    for attr in ("sol", "sag", "ifade", "hedef", "indeks", "eleman", "koleksiyon", "kosul", "varsayilan", "deger",
                 "baslangic", "bitis", "adim"):
        alt = getattr(e, attr, None)
        if isinstance(alt, Dugum) and yan_etkili_mi(alt):
            return True
    # KisaIslevDugumu'nun oluşturulması yan etkisizdir (gövde çağrıldığında çalışır)
    if isinstance(e, KisaIslevDugumu):
        return False
    for attr in ("argumanlar", "elemanlar", "parcalar"):
        for alt in getattr(e, attr, None) or ():
            if isinstance(alt, Dugum) and yan_etkili_mi(alt):
                return True
    for attr in ("dallar", "ciftler"):
        for k, v in getattr(e, attr, None) or ():
            if yan_etkili_mi(k) or yan_etkili_mi(v):
                return True
    return False


_YERLESIK_ADLARI = None


def yerlesik_adlari():
    """Eğitim kipinin yerleşik ad kümesi (ASCII katlanmış); yorumlayıcının kök ortamındaki adlar."""
    global _YERLESIK_ADLARI
    if _YERLESIK_ADLARI is None:
        from petek.yerlesik import varsayilan_ortami_olustur
        _YERLESIK_ADLARI = frozenset(ascii_katla(turkce_kucuk(a)) for a in varsayilan_ortami_olustur())
    return _YERLESIK_ADLARI


def tanimsiz_ileti(ad, adaylar, cagri_mi=False):
    """Yorumlayıcının 'tanımlanmamış ad' iletisi ve ipucu (calisma.tanimsiz_ad_hatasi ile aynı metin)."""
    from petek.calisma import tanimsiz_ad_hatasi
    h = tanimsiz_ad_hatasi(ad, list(adaylar), cagri_mi=cagri_mi)
    return h.mesaj, h.ipucu


def sira_serbest_mi(e):
    """Değerlendirme sırası hiç fark etmez mi? (sabit, denetimsiz değişken okuması ya da bunlardan liste)
    Öteki ifadeler çalışma anında durabilir (taşma, sınır dışı sıra, sıfıra bölme ...): iki ya da daha çok
    böyle işlenen yorumlayıcıdaki gibi soldan sağa değerlendirilmeli ki önce soldaki hata görünsün."""
    if isinstance(e, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu)):
        return True
    if isinstance(e, DegiskenDugumu):
        return getattr(e, "okuma_denetimi", None) is None and getattr(e, "modul_hazir_kontrol", None) is None
    if isinstance(e, ListeDugumu):
        return all(sira_serbest_mi(x) for x in e.elemanlar)
    if isinstance(e, SozlukDugumu):
        return all(sira_serbest_mi(k) and sira_serbest_mi(v) for k, v in e.ciftler)
    return False


def yakala_atamasi(d):
    """dene/yakala: yorumlayıcı hatanın iletisini (calisma.hata_metni) yakala değişkenine Ortam.ata ile, yani düz
    atama kuralıyla bağlar (işlevde aynı adlı küresel varsa ona yazar). Tür çıkarımı, kesin atama analizi ve kod
    üretimi bunu düğüme bağlı tek bir yapay atama olarak görür; değer düğümü yakala_iletisi ile işaretlidir (kod
    üretiminde o dene'nin çerçevesindeki ileti). '_' önekli öznitelik: genel yürüyücüler onu ayrıca gezmez."""
    a = getattr(d, "_yakala_atamasi", None)
    if a is None:
        deger = MetinDugumu("", satir=d.satir, sutun=d.sutun)
        deger.yakala_iletisi = True
        a = AtamaDugumu(DegiskenDugumu(d.hata_degiskeni, satir=d.satir, sutun=d.sutun), deger, "=", satir=d.satir, sutun=d.sutun)
        d._yakala_atamasi = a
    return a


def yakala_degiskenlerini_yerellestir(kok, gorunen_adlar):
    """'yakala h' hata değişkeni bloğuna yereldir (yorumlayici.YakalaOrtami): dıştaki aynı adlı değişkene (sabit de
    olsa) dokunmaz, bloktan sonra görünmez. Derleme hattında (yerinde, indirgemeden önce) her yakala bloğunun hata
    değişkeni ve bloktaki kullanımları benzersiz bir iç ada ($yN_h) çevrilir: tür çıkarımı, kesin atama analizi ve
    kod üretimi onu ayrı bir değişken görür. gorunen_adlar (degisken_gorunen_adlari) iletilerde asıl adı verir; '$'
    önekli ad öneri listelerine girmez (blok içinde _da_yakala_adlari ile eklenir). Açık ret (TurCikarimHatasi):
    bloktaki kısa işlev, iç işlev ya da kalıp hata değişkenine erişirse (yorumlayıcıda bloğun her çalışmasının
    kendi değerini yakalar) ve blokta hata değişkeniyle aynı adla yeni bildirim yapılırsa.
    esle: bu düzeydeki etkin hata adları (ad -> iç ad); dis: dış düzeydekiler (erişim reddedilir)."""
    from petek.calisma import _dugum_alanlari, ortaklik_koku
    sayac = [0]

    def gorunen(ad):
        return gorunen_adlar.get(ad, ad)

    def ret_erisim(d, ad):
        raise TurCikarimHatasi(
            f"'yakala {gorunen(ad)}' bloğunda tanımlanan bir iç işlev ya da kısa işlev hata değişkenini kullanıyor "
            f"(derlemede desteklenmiyor)",
            satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0),
            ipucu="Yorumlayıcıda bu işlev bloğun o çalışmasındaki iletiyi saklar; yorumlayıcıda çalıştırabilirsin: petek program.bal",
        )

    def bildirim(d, ad, esle, dis, tur):
        if ad and (ad in esle or ad in dis):
            raise TurCikarimHatasi(
                f"'yakala {gorunen(ad)}' bloğunda hata değişkeniyle aynı adlı yeni bir {tur} bildiriliyor (derlemede desteklenmiyor)",
                satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0),
                ipucu="Bu bildirime başka bir ad ver.",
            )

    def ad_kullanimi(d, ad, esle, dis):
        """Yeniden yazılamayan ad kullanımı (UFCS metot adı, '_daş' kökü): yalnız hata değişkeniyse reddedilir."""
        if ad in esle or ad in dis:
            raise TurCikarimHatasi(
                f"'yakala {gorunen(ad)}' bloğunda '{gorunen(ad)}' adı işlev olarak kullanılıyor (derlemede desteklenmiyor)",
                satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0),
                ipucu="Hata değişkenine başka bir ad ver.",
            )

    def disari(esle, dis, bagli=()):
        """İç işleve/kısa işleve geçerken: bu düzeyin hata adları da dış olur; iç işlevin kendi adları gölgeler."""
        return (frozenset(dis) | frozenset(esle)) - frozenset(bagli)

    def daralt(esle, dis, ad):
        return {k: v for k, v in esle.items() if k != ad}, frozenset(dis) - {ad}

    def gez(x, esle, dis):
        if isinstance(x, (list, tuple)):
            for y in x:
                gez(y, esle, dis)
            return
        if isinstance(x, dict):
            for y in x.values():
                gez(y, esle, dis)
            return
        if not isinstance(x, Dugum):
            return
        if isinstance(x, DegiskenDugumu):
            if x.ad in esle:
                x.ad = esle[x.ad]
            elif x.ad in dis:
                ret_erisim(x, x.ad)
            return
        if isinstance(x, DeneDugumu):
            gez(x.dene_govde, esle, dis)
            ad = x.hata_degiskeni
            if ad:
                sayac[0] += 1
                ic_ad = f"$y{sayac[0]}_{ad}"
                gorunen_adlar[ic_ad] = gorunen(ad)
                x.hata_degiskeni = ic_ad
                if getattr(x, "_yakala_atamasi", None) is not None:
                    x._yakala_atamasi.hedef.ad = ic_ad
                gez(x.yakala_govde, {**esle, ad: ic_ad}, frozenset(dis) - {ad})
            else:
                gez(x.yakala_govde, esle, dis)
            return
        if isinstance(x, DegiskenTanimDugumu):
            gez(x.deger, esle, dis)
            bildirim(x, x.ad, esle, dis, "sabit" if x.sabit else "değişken")
            return
        if isinstance(x, CokluAtamaDugumu) and x.degisken_tanimi:
            gez(x.degerler, esle, dis)
            for h in x.hedefler:
                bildirim(h, getattr(h, "ad", None), esle, dis, "sabit" if x.sabit else "değişken")
            return
        if isinstance(x, (IcinDugumu, HerDugumu)):
            for ad in (getattr(x, "degisken_adi", None), getattr(x, "degisken_adi2", None)):
                bildirim(x, ad, esle, dis, "döngü değişkeni")
        elif isinstance(x, SuresinceDugumu):
            bildirim(x, x.ad, esle, dis, "süresince değişkeni")
        elif isinstance(x, KullanDugumu):
            bildirim(x, getattr(x, "takma_ad", None) or getattr(x.hedef, "ad", None), esle, dis, "modül adı")
            return
        elif isinstance(x, IslevTanimDugumu):
            bildirim(x, x.ad, esle, dis, "işlev")
            gez(x.varsayilanlar, {}, disari(esle, dis))
            gez(x.govde, {}, disari(esle, dis, x.parametreler))
            return
        elif isinstance(x, KalipTanimDugumu):
            bildirim(x, x.ad, esle, dis, "kalıp")
            for a in x.alanlar:
                gez(getattr(a, "deger", None), {}, disari(esle, dis))
            for m in x.metotlar:
                gez(m.varsayilanlar, {}, disari(esle, dis))
                gez(m.govde, {}, disari(esle, dis, m.parametreler))
            return
        elif isinstance(x, KisaIslevDugumu):
            gez(getattr(x, "varsayilanlar", None), {}, disari(esle, dis))
            gez(x.govde, {}, disari(esle, dis, x.parametreler))
            return
        elif isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            gez(x.koleksiyon, esle, dis)
            i_esle, i_dis = daralt(esle, dis, x.degisken_adi)
            for alan in ("kosul", "ifade", "anahtar", "deger"):
                gez(getattr(x, alan, None), i_esle, i_dis)
            return
        elif isinstance(x, OlmazsaDugumu):
            gez(x.sol, esle, dis)
            if x.kip == "yakala" and x.hata_adi:
                gez(x.sag, *daralt(esle, dis, x.hata_adi))
            else:
                gez(x.sag, esle, dis)
            return
        elif isinstance(x, IslevCagrisiDugumu) and (esle or dis):
            if isinstance(x.hedef, NitelikErisimDugumu):
                ad_kullanimi(x.hedef, x.hedef.nitelik, esle, dis)
                kok = ortaklik_koku(x.hedef.nitelik)
            else:
                kok = ortaklik_koku(x.hedef.ad) if isinstance(x.hedef, DegiskenDugumu) else None
            if kok is not None:
                ad_kullanimi(x, kok, esle, dis)
        for alan in _dugum_alanlari(type(x)):
            deger = getattr(x, alan, None)
            if isinstance(deger, (Dugum, list, tuple, dict)):
                gez(deger, esle, dis)

    gez(kok, {}, frozenset())
    return kok


def dongu_degiskenlerini_ayir(kok, gorunen_adlar, kullan_adlari=None):
    """Yorumlayıcıda döngü değişkeni sıradan bir değişkendir (işlevde yerel, ana programda küresel; döngüden sonra da
    durur); tür çıkarımı ise değişken başına tek tür tutar. Aynı adı farklı türlerle bağlayan döngüler ('her x içinde
    adlar' ... 'her x içinde sayılar') bu yüzden derlenemiyordu. Derleme hattında (yerinde, yakala yerelleştirmesinden
    sonra) bir birimde (ana program, işlev ya da metot) aynı adı bağlayan en az iki döngü varsa ve ad yalnız bu
    döngülerin gövdelerinde kullanılıyorsa her döngünün değişkeni ve gövdesindeki kullanımları benzersiz bir iç ada
    ($dN_x) çevrilir: gözlenebilir davranış aynıdır, türler ayrışır. Ad şu durumlarda olduğu gibi kalır (eski davranış):
    döngü gövdeleri dışında geçiyor (döngü kaynağı ve sınırları dahil), aynı adı bağlayan döngüler iç içe, başka
    bildirimi var (değişken/sabit, parametre, süresince, kullan), bir iç işlev, kısa işlev ya da kalıp onu anıyor, UFCS
    metot adı ya da ortaklık ('_daş') kökü, yerleşik, üst düzey işlev/kalıp adı ya da 'kullan' ile o modüle gelen ad
    (kullan_adlari: mod_id -> adlar). İşlevdeki ad ayrıca kendi modülünün (ana programın) üst düzeyinde geçmemeli (yoksa
    küreseli değiştirebilir); ana programdaki ad ana programın hiçbir işlevinde, metodunda, kısa işlevinde, kalıbında ya
    da varsayılan değerinde geçmemeli (çağrılan işlev küreseli değiştirip okuyabilir). Küme kurucu değişkeni ve
    'olmazsa h =>' adı kendi kapsamında gölgeler; modül gövdelerindeki döngülere dokunulmaz. gorunen_adlar iletilerde
    asıl adı verir. Döndürür: oluşturulan iç adlar."""
    from petek.calisma import _dugum_alanlari, ortaklik_koku
    if not isinstance(kok, ProgramDugumu):
        return set()
    kullan_adlari = kullan_adlari or {}

    class Birim:
        def __init__(self, mod_id, parametreler=()):
            self.mod_id = mod_id
            self.parametreler = set(parametreler)
            self.donguler = {}      # ad -> [(döngü, alan)]
            self.kullanimlar = {}   # (id(döngü), ad) -> o döngünün değişkenini anan DegiskenDugumu'lar
            self.adlar = set()      # birimde geçen adlar (gölgelenen kullanımlar hariç)
            self.disarida = set()   # bir döngü gövdesine bağlanamayan kullanımlar
            self.yasak = set()      # ayrılamayan adlar

    ust = Birim(0)
    islevler = []
    ust_adlar = {0: ust.adlar}   # mod_id -> modülün (ana programın) üst düzeyinde geçen adlar
    ic_adlar = {}                # mod_id -> işlev, metot, kısa işlev, kalıp ve varsayılan değerlerde geçen bütün adlar
    tanim_adlari = set()         # üst düzey işlev ve kalıp adları

    def tum_adlar(x, kume):
        """Andığı ya da bağladığı bütün adlar (iç tanımlar için; ihtiyatlı)."""
        if isinstance(x, (list, tuple)):
            for y in x:
                tum_adlar(y, kume)
        elif isinstance(x, dict):
            for y in x.values():
                tum_adlar(y, kume)
        elif isinstance(x, Dugum):
            for alan in ("ad", "degisken_adi", "degisken_adi2", "hata_degiskeni", "hata_adi", "takma_ad"):
                a = getattr(x, alan, None)
                if isinstance(a, str):
                    kume.add(a)
                    kume.add(ortaklik_koku(a))
            if isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
                kume.update(p for p in (x.parametreler or ()) if isinstance(p, str))
            if isinstance(x, IslevCagrisiDugumu) and isinstance(x.hedef, NitelikErisimDugumu):
                kume.add(x.hedef.nitelik)
                kume.add(ortaklik_koku(x.hedef.nitelik))
            for alan in _dugum_alanlari(type(x)):
                deger = getattr(x, alan, None)
                if isinstance(deger, (Dugum, list, tuple, dict)):
                    tum_adlar(deger, kume)
        kume.discard(None)
        return kume

    def yasakla(birim, ad):
        if ad:
            birim.adlar.add(ad)
            birim.yasak.add(ad)

    def islev_birimi(fn, mod_id, metot=False):
        birim = Birim(mod_id, fn.parametreler or ())
        if metot:
            birim.parametreler |= {"bu", "kendisi"}
        ic = ic_adlar.setdefault(mod_id, set())
        ic.update(tum_adlar(fn.varsayilanlar, set()))
        gez(fn.govde, birim, {}, frozenset())
        ic.update(birim.adlar | birim.yasak | birim.parametreler)
        islevler.append(birim)

    def gez(x, birim, etkin, golge):
        """etkin: ad -> bu noktayı gövdesinde içeren (o adı bağlayan) en içteki döngü; golge: gölgelenen adlar."""
        if isinstance(x, (list, tuple)):
            for y in x:
                gez(y, birim, etkin, golge)
            return
        if isinstance(x, dict):
            for y in x.values():
                gez(y, birim, etkin, golge)
            return
        if not isinstance(x, Dugum):
            return
        if isinstance(x, DegiskenDugumu):
            yasakla(birim, ortaklik_koku(x.ad))
            if x.ad in golge:
                return
            birim.adlar.add(x.ad)
            dongu = etkin.get(x.ad)
            if dongu is None:
                birim.disarida.add(x.ad)
            else:
                birim.kullanimlar.setdefault((id(dongu), x.ad), []).append(x)
            return
        if isinstance(x, (HerDugumu, IcinDugumu)):
            if isinstance(x, HerDugumu):
                gez(x.dizi_ifadesi, birim, etkin, golge)
                baglar = (("degisken_adi", x.degisken_adi), ("degisken_adi2", x.degisken_adi2))
            else:
                gez([x.baslangic, x.bitis, x.adim], birim, etkin, golge)
                baglar = (("degisken_adi", x.degisken_adi),)
            ic_etkin = dict(etkin)
            for alan, ad in baglar:
                if not ad:
                    continue
                birim.adlar.add(ad)
                if ad in etkin or ad in golge or ic_etkin.get(ad) is x:
                    birim.yasak.add(ad)  # iç içe aynı adlı döngü, gölgelenen ad ya da 'her x, x'
                birim.donguler.setdefault(ad, []).append((x, alan))
                ic_etkin[ad] = x
            gez(x.govde, birim, ic_etkin, golge)
            return
        if isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            gez(x.koleksiyon, birim, etkin, golge)
            ic_golge = golge | {x.degisken_adi}
            for alan in ("kosul", "ifade", "anahtar", "deger"):
                gez(getattr(x, alan, None), birim, etkin, ic_golge)
            return
        if isinstance(x, OlmazsaDugumu):
            gez(x.sol, birim, etkin, golge)
            gez(x.sag, birim, etkin, (golge | {x.hata_adi}) if (x.kip == "yakala" and x.hata_adi) else golge)
            return
        if isinstance(x, DegiskenTanimDugumu):
            yasakla(birim, x.ad)
            gez(x.deger, birim, etkin, golge)
            return
        if isinstance(x, CokluAtamaDugumu) and x.degisken_tanimi:
            for h in x.hedefler:
                yasakla(birim, getattr(h, "ad", None))
            gez(x.degerler, birim, etkin, golge)
            return
        if isinstance(x, KullanDugumu):
            yasakla(birim, getattr(x, "takma_ad", None) or getattr(x.hedef, "ad", None))
            return
        if isinstance(x, ModulBlokDugumu):
            # Modülün üst düzeyi: adları o modülün işlevlerini sınırlar, döngülerine dokunulmaz
            mb = Birim(x.mod_id)
            gez(x.govde, mb, {}, frozenset())
            ust_adlar.setdefault(x.mod_id, set()).update(mb.adlar | mb.yasak)
            return
        if isinstance(x, IslevTanimDugumu) and birim is ust:
            tanim_adlari.add(x.ad)
            islev_birimi(x, getattr(x, "modul_id", 0) or 0)
            return
        if isinstance(x, KalipTanimDugumu) and birim is ust:
            tanim_adlari.add(x.ad)
            mod_id = getattr(x, "modul_id", 0) or 0
            ic_adlar.setdefault(mod_id, set()).update(tum_adlar(x.alanlar, set()))
            for m in x.metotlar or ():
                islev_birimi(m, getattr(m, "modul_id", mod_id) or 0, metot=True)
            return
        if isinstance(x, (IslevTanimDugumu, KalipTanimDugumu, KisaIslevDugumu)):
            # İç tanım: andığı ya da bağladığı her ad bu birimde ayrılamaz
            adlar = tum_adlar(x, set())
            ic_adlar.setdefault(birim.mod_id, set()).update(adlar)
            birim.yasak.update(adlar)
            return
        if isinstance(x, SuresinceDugumu):
            yasakla(birim, x.ad)
        elif isinstance(x, DeneDugumu):
            yasakla(birim, x.hata_degiskeni)
        elif isinstance(x, IslevCagrisiDugumu) and isinstance(x.hedef, NitelikErisimDugumu):
            yasakla(birim, x.hedef.nitelik)
            yasakla(birim, ortaklik_koku(x.hedef.nitelik))
        for alan in _dugum_alanlari(type(x)):
            deger = getattr(x, alan, None)
            if isinstance(deger, (Dugum, list, tuple, dict)):
                gez(deger, birim, etkin, golge)

    gez(kok.deyimler, ust, {}, frozenset())

    def ayrilabilir(birim, ad):
        return (len(birim.donguler[ad]) >= 2 and ad not in birim.disarida and ad not in birim.yasak
                and ad not in birim.parametreler and ad not in tanim_adlari
                and ad not in kullan_adlari.get(birim.mod_id, ()) and ad not in _YERLESIK_SABITLER
                and ad not in ("bu", "kendisi") and ascii_katla(turkce_kucuk(ad)) not in yerlesik_adlari())

    sayac = [0]
    ayrilan = set()

    def ayir(birim, ad):
        for dongu, alan in birim.donguler[ad]:
            sayac[0] += 1
            ic_ad = f"$d{sayac[0]}_{ad}"
            gorunen_adlar[ic_ad] = gorunen_adlar.get(ad, ad)
            setattr(dongu, alan, ic_ad)
            for d in birim.kullanimlar.get((id(dongu), ad), ()):
                d.ad = ic_ad
            ayrilan.add(ic_ad)

    for birim in islevler:
        for ad in sorted(birim.donguler):
            if ad not in ust_adlar.get(birim.mod_id, ()) and ayrilabilir(birim, ad):
                ayir(birim, ad)
    for ad in sorted(ust.donguler):
        if ad not in ic_adlar.get(0, ()) and ayrilabilir(ust, ad):
            ayir(ust, ad)
    return ayrilan


def _kesin_doner_mi(deyimler, notlar=None):
    """Bir deyim listesi her yoldan kesinlikle 'döndür', yerleşik 'hata_fırlat' ya da kırmasız sonsuz döngüyle çıkar mı?"""
    for d in deyimler or ():
        if isinstance(d, DondurDugumu):
            return True
        if (notlar is not None and isinstance(d, IfadeDeyimiDugumu)
                and isinstance(d.ifade, IslevCagrisiDugumu)
                and notlar.get(d.ifade, {}).get("cagri_turu") in ("yerlesik_hata_firlat", "yerlesik_cikis")):
            return True
        if isinstance(d, EgerDugumu):
            if (d.degilse_govde and _kesin_doner_mi(d.govde, notlar)
                    and all(_kesin_doner_mi(g, notlar) for _k, g in (d.degilse_egerler or ()))
                    and _kesin_doner_mi(d.degilse_govde, notlar)):
                return True
        elif isinstance(d, SecimDugumu):
            if (d.varsayilan
                    and all(_kesin_doner_mi(g, notlar) for _v, g in (d.durumlar or ()))
                    and _kesin_doner_mi(d.varsayilan, notlar)):
                return True
        elif isinstance(d, SurekliTekrarlaDugumu):
            if not _kendi_kir_var_mi(d.govde):
                return True
        elif isinstance(d, DeneDugumu):
            # Hata dene gövdesinin her noktasında yakala'ya geçirebilir: ikisi de kesin dönmeli
            if _kesin_doner_mi(d.dene_govde, notlar) and _kesin_doner_mi(d.yakala_govde, notlar):
                return True
    return False


def _kendi_kir_var_mi(deyimler):
    """İç döngülere girmeden bu blokta 'kır' var mı?"""
    for d in deyimler or ():
        if isinstance(d, KirDugumu):
            return True
        if isinstance(d, EgerDugumu):
            if _kendi_kir_var_mi(d.govde) or any(_kendi_kir_var_mi(g) for _k, g in (d.degilse_egerler or ())) or _kendi_kir_var_mi(d.degilse_govde):
                return True
        elif isinstance(d, SecimDugumu):
            if any(_kendi_kir_var_mi(g) for _v, g in (d.durumlar or ())) or _kendi_kir_var_mi(d.varsayilan):
                return True
        elif isinstance(d, DeneDugumu):
            if _kendi_kir_var_mi(d.dene_govde) or _kendi_kir_var_mi(d.yakala_govde):
                return True
    return False


# -----------------------------------------------------------------------------
# Monomorfik İşlev Örneği
# -----------------------------------------------------------------------------

class IslevOrnegi:
    def __init__(self, orijinal_dugum, param_turleri, anahtar, ad_override=None, param_adlari=None,
                 kalip_bilgisi=None, kurucu_mu=False, ek_kendisi=None):
        self.orijinal_dugum = orijinal_dugum
        self.ad = ad_override if ad_override is not None else orijinal_dugum.ad
        self.param_adlari = list(param_adlari) if param_adlari is not None else list(orijinal_dugum.parametreler)
        self.kalip_bilgisi = kalip_bilgisi
        self.kurucu_mu = kurucu_mu
        self.ek_kendisi = ek_kendisi  # örn. kur(bu, ...) içinde ek 'kendisi' ya da implicit self için 'kendisi'
        self.anahtar = anahtar
        # Örneğin anahtarındaki (çağrı yerindeki) argüman türleri; C imzası bunlarla kurulur.
        self.param_turleri = tuple(param_turleri)
        self.c_fonk_adi = None  # kod üretici atar
        self.donus_hucresi = TurHucresi()
        self.yerel_turler = {}
        self.yerel_satirlar = {}
        self.notlar = {}  # düğüm -> {alan: değer}: bu örneğe özgü kod üretim notları
        self.cozuluyor = False
        self.analiz_turu = -1
        # Eğitim kapsam kuralı: işlev içinde 'değişken' ile bildirilmemiş, parametre olmayan
        # ve modül düzeyinde de bulunan bir ada atama, küresel değişkeni günceller.
        self.yerel_bildirimler = set()
        self.kuresel_adlar = set()
        self.kutulu_yereller = set()  # iç => kapanışları tarafından yakalanan yereller

    @property
    def donus_turu(self):
        return self.donus_hucresi.coz()


class KisaIslevOrnegi:
    """Bir KisaIslevDugumu'nun belirli bir dış bağlamdaki örneği (kapanış)."""
    def __init__(self, no, dugum, imza_hucresi, ust_ornek, dis_ic_cerceveler):
        self.no = no
        self.dugum = dugum
        self.imza_hucresi = imza_hucresi
        self.ust_ornek = ust_ornek  # None | IslevOrnegi | KisaIslevOrnegi
        # Kısa işlev oluşturulduğu anda dışarıda açık olan iç kapsamlar (küme kurucu / üst kısa işlev):
        # [(sahip, ad -> tur)]
        self.dis_ic_cerceveler = list(dis_ic_cerceveler)
        self.param_turleri = ()
        self.donus_turu = BosTur()
        self.yakalananlar = {}  # ad -> tur (kendi ortam struct'ına giren kutulu dış değişkenler)
        self.kutulu_paramlar = set()  # içindeki başka bir => tarafından yakalanan kendi parametreleri
        self.notlar = {}  # düğüm -> {alan: değer}
        self.c_fonk_adi = f"p_kisa_{no}"
        self.c_ortam_adi = f"p_ortam_{no}"
        self.cozuluyor = False
        self.analiz_turu = -1

    @property
    def imza(self):
        return IslevTur(self.imza_hucresi.kok())


# -----------------------------------------------------------------------------
# Tür Çıkarıcı Analiz Motoru
# -----------------------------------------------------------------------------

class TurCikarici:
    AZAMI_TUR = 40

    def __init__(self, ast, kaynak_kod="", dosya_adi="<kod>"):
        self.ast = ast
        self.kaynak_kod = kaynak_kod
        self.dosya_adi = dosya_adi

        # Çok dosyalı modül sistemi (Aşama 3.5)
        ana_kod_norm = unicodedata.normalize("NFC", kaynak_kod) if kaynak_kod else ""
        self.kaynak_dosyalari = [(dosya_adi, ana_kod_norm.splitlines() if ana_kod_norm else [])]
        self._kaynak_indeks = {(dosya_adi, ana_kod_norm): 0}
        self.modul_sayac = 0
        self.ic_modul_sembolleri = set()
        self.modul_adlari_haritasi = {}     # mod_id -> o modüldeki üst düzey değişken adları (+ erişilen snap'ler)
        self.modul_ufcs_haritasi = {}       # mod_id -> {orijinal_ad: gercek_ad}
        self.modul_aday_gorunen = {}        # mod_id -> öneri adayları (görünen adlar)
        self.degisken_gorunen_adlari = {}   # ic_ad -> görünen ad (hata/sabit iletileri için)
        self.dongu_ic_adlari = set()        # ayrılan döngü değişkenleri ($dN_x): önerilerde görünen adla yer alır
        self.modul_kullan_adlari = {}       # mod_id -> 'kullan' ile o modüle (ana programa) gelen modül ve öğe adları
        self.modul_hazir_bayraklari = {}    # mod_id -> "__pmod_N__hazir" (koşullu/geç yüklenenler)
        self.aktif_modul_id = 0
        self._da_modul_id = 0

        # Global (ana program) kapsamı
        self.global_turler = {}  # degisken_adi -> Tur
        self.global_satirlar = {}  # degisken_adi -> ilk atama satırı (hata iletileri için)
        self.global_sabitler = set()
        self.yerel_sabitler = {}  # islev/metot adı -> 'sabit' olarak bildirilen yerel adlar

        # İşlevler ve kalıplar
        self.islev_tanimlari = {}  # ad -> IslevTanimDugumu
        self.islev_ornekleri = {}  # (ad, etiketler) -> IslevOrnegi
        self.kalip_bilgileri = {}  # ad -> KalipBilgisi
        self.metot_tanimlari = {}  # "Kalip.metot" -> (KalipBilgisi, IslevTanimDugumu, bool kurucu_mu)
        self.kullanilan_kaliplar = set()
        self.bagli_metot_referanslari = {}  # (kalip_ad, metot_ad, imza_etiketi) -> (KalipBilgisi, fn, ornek, IslevTur)
        self.aktif_islev_ornegi = None

        # Kısa işlevler (=>) ve birinci sınıf işlev değerleri
        self.islev_hucreleri = {}        # (baglam_anahtar, dugum) -> IslevImzaHucresi
        self.kisa_ornekleri = {}         # (baglam_anahtar, dugum) -> KisaIslevOrnegi
        self.kullanilan_kisa_ornekleri = set()
        self.kisa_sayac = 0
        self.aktif_kisa_ornegi = None
        self.kutulu_kumeler = set()      # yakalanan döngü değişkenli ListeUreticiDugumu'ları
        self.adli_islev_referanslari = {}  # (fn.ad, imza_etiketi) -> (fn, ornek, IslevTur)
        # Aşama 3.2b: çağrılarda hesaplanan varsayılan parametre ifadeleri (id -> düğüm; küresel bağlamda tiplenir)
        self.kullanilan_varsayilanlar = {}

        # Yeni liste / sözlük üreten düğümlerin turlar boyunca aynı kalan hücreleri
        self.hucreler = {}
        self.sozluk_hucreleri = {}
        # Küme kurucu ve kısa işlev parametreleri gibi iç kapsamlar: [(sahip, {ad: tur})], en içteki sonda
        self.ic_kapsamlar = []
        self._aktif_dondur_turleri = None

        # Modül (ana program) düzeyinde atanan bütün adlar; işlev içi atamaların kapsamı için
        self.modul_adlari = set()

        self.tur_no = 0
        self.kesin = False
        self.bekleyen_kesin = None  # kesin turda bildirilmeyi bekleyen program hatası (_kesin_hatayi_beklet)
        self._saf_yerlesik_cagrilari = {}  # kesin turda id(çağrı) -> (ad, argüman türleri) (_kesin_yerlesik_hatasi)
        self.bilinmeyen_tam = False
        self.hatalar = []
        self.kullanilan_ornekler = set()

    # ------------------------------------------------------------------
    # Yardımcılar
    # ------------------------------------------------------------------

    @staticmethod
    def _atanan_adlari_topla(deyimler, yalniz_bildirim=False):
        """Bir deyim listesinde atanan adları toplar (iç içe bloklar dahil, işlev tanımları hariç).
        yalniz_bildirim=True ise yalnızca 'değişken'/'sabit' bildirimleri toplanır."""
        adlar = set()

        def gez(liste):
            for d in liste or ():
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, OrneklerDugumu)):
                    continue
                if isinstance(d, DegiskenTanimDugumu):
                    adlar.add(d.ad)
                elif not yalniz_bildirim:
                    if isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu):
                        adlar.add(d.hedef.ad)
                    elif isinstance(d, IcinDugumu):
                        adlar.add(d.degisken_adi)
                    elif isinstance(d, HerDugumu):
                        adlar.add(d.degisken_adi)
                        if d.degisken_adi2:
                            adlar.add(d.degisken_adi2)
                if isinstance(d, EgerDugumu):
                    gez(d.govde)
                    for _k, g in d.degilse_egerler or ():
                        gez(g)
                    gez(d.degilse_govde)
                elif isinstance(d, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu)):
                    gez(d.govde)
                elif isinstance(d, SecimDugumu):
                    for _v, g in d.durumlar or ():
                        gez(g)
                    gez(d.varsayilan)
                elif isinstance(d, DeneDugumu):
                    gez(d.dene_govde)
                    if not yalniz_bildirim:
                        adlar.add(d.hata_degiskeni)
                    gez(d.yakala_govde)
                elif isinstance(d, ModulBlokDugumu):
                    gez(d.govde)

        gez(deyimler)
        return adlar

    def _kuresel_gorunur_mu(self, ad):
        """Etkin modül (aktif_modul_id) bu küresel/işlev/kalıp adını görebilir mi?"""
        if self.aktif_modul_id == 0:
            return True
        return ad in self.ic_modul_sembolleri

    def _kuresel_mi(self, ad):
        """Etkin işlev içinde bu ada yapılan atama küresel değişkene mi gider? (eğitim kuralı)"""
        o = self.aktif_islev_ornegi
        if o is None or ad in o.yerel_bildirimler:
            return False
        mod_id = getattr(o.orijinal_dugum, "modul_id", 0)
        if mod_id != 0 and ad not in self.ic_modul_sembolleri:
            return False
        return ad in self.modul_adlari

    def _aktif_baglam_anahtari(self):
        if self.aktif_kisa_ornegi is not None:
            return ("kisa", self.aktif_kisa_ornegi.no)
        if self.aktif_islev_ornegi is not None:
            return ("islev", self.aktif_islev_ornegi.anahtar)
        return None

    @staticmethod
    def _dis_islev_ornegi(kisa_ornegi):
        u = kisa_ornegi.ust_ornek
        while isinstance(u, KisaIslevOrnegi):
            u = u.ust_ornek
        return u  # IslevOrnegi veya None

    def _not(self, dugum, alan, deger):
        """Kod üretimi için düğüme not düşer; işlev ya da kısa işlev örneği içindeyse örneğe özgü saklar."""
        setattr(dugum, alan, deger)
        o = self.aktif_kisa_ornegi if self.aktif_kisa_ornegi is not None else self.aktif_islev_ornegi
        if o is not None:
            o.notlar.setdefault(dugum, {})[alan] = deger

    def _tabloya_isle(self, tablo, satirlar, ad, tur, satir, dugum=None):
        if tur is None:
            return
        eski = tablo.get(ad)
        try:
            yeni = tur_birlestir(eski, tur, dugum=dugum)
        except TurCikarimHatasi:
            ilk = satirlar.get(ad)
            g_ad = self.degisken_gorunen_adlari.get(ad, ad)
            if ilk and satir and ilk != satir:
                raise TurCikarimHatasi(f"'{g_ad}' önce {eski} (Satır {ilk}), sonra {tur} oluyor (Satır {satir})", satir=satir)
            raise TurCikarimHatasi(f"'{g_ad}' için uyumsuz türler: {eski} ve {tur}", satir=satir)
        if ad not in satirlar:
            satirlar[ad] = satir
        if eski is None or not ayni_tur(eski, yeni):
            tablo[ad] = yeni
            TurHucresi.degisim += 1

    def _degiskene_tur_ata(self, ad, tur, satir, dugum=None):
        """Değişkene tür kaydı: etkin işlevin yereline ya da (eğitim kuralıyla) küresele."""
        o = self.aktif_islev_ornegi
        if o is not None and not self._kuresel_mi(ad):
            if (
                ad in _YERLESIK_SABITLER
                and not isinstance(dugum, DegiskenTanimDugumu)
                and ad not in o.yerel_bildirimler
                and ad not in o.param_adlari
            ):
                raise TurCikarimHatasi(
                    f"işlev içinde yerleşik '{ad}' sabitine doğrudan atama derlemede desteklenmiyor "
                    f"(yerel için 'değişken {ad} = ...' yaz)",
                    satir=satir,
                )
            self._tabloya_isle(o.yerel_turler, o.yerel_satirlar, ad, tur, satir, dugum)
        else:
            if o is not None:
                o.kuresel_adlar.add(ad)
            self._tabloya_isle(self.global_turler, self.global_satirlar, ad, tur, satir, dugum)

    def _yakala_zinciri(self, kisa_ornegi, hedef_sahip, ad, tur):
        """kisa_ornegi'nden hedef_sahip'e kadar olan bütün ara kısa işlevlere ad yakalamasını işler."""
        cur = kisa_ornegi
        while isinstance(cur, KisaIslevOrnegi) and cur is not hedef_sahip:
            eski = cur.yakalananlar.get(ad)
            if eski is None or not ayni_tur(eski, tur):
                cur.yakalananlar[ad] = tur
                TurHucresi.degisim += 1
            cur = cur.ust_ornek

    def _adli_islev_turu_al(self, fn, dugum):
        """Bir kullanıcı işlevinin (fn) değer olarak kullanıldığı yer için IslevTur döndürür."""
        if fn.varsayilanlar:
            raise TurCikarimHatasi("varsayılan değerli işlevi değer olarak kullanma derlemede henüz desteklenmiyor", satir=getattr(dugum, "satir", None))
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        h = self.islev_hucreleri.get(anahtar)
        if h is None:
            h = IslevImzaHucresi(len(fn.parametreler))
            self.islev_hucreleri[anahtar] = h
            TurHucresi.degisim += 1
        h.kaynak_ekle(("adli", fn))
        if dugum is not None:
            self._not(dugum, "adli_islev_hedef", fn)
        return IslevTur(h)

    def _degisken_turu_bul(self, ad, dugum=None):
        if dugum is not None and getattr(dugum, "yerlesik_sabit_deger", None) is not None:
            self._not(dugum, "yerlesik_sabit_deger", None)
        k = self.aktif_kisa_ornegi
        if k is None:
            for _sahip, kapsam in reversed(self.ic_kapsamlar):
                if ad in kapsam:
                    return kapsam[ad]
            o = self.aktif_islev_ornegi
            if o is not None and ad in o.yerel_turler:
                return o.yerel_turler[ad]
        else:
            # Kısa işlev içinde: önce kendi/dış iç kapsamlar (kendi parametreleri, küme kurucular, üst kısa işlevler)
            for sahip, kapsam in reversed(self.ic_kapsamlar):
                if ad in kapsam:
                    tur = kapsam[ad]
                    # Kendi parametresi ya da kendi gövdesi içindeki küme kurucu / olmazsa ise yakalama gerekmez
                    if sahip is k or (isinstance(sahip, (ListeUreticiDugumu, SozlukUreticiDugumu, OlmazsaDugumu)) and all(s is not sahip for s, _ in k.dis_ic_cerceveler)):
                        return tur
                    # Dış kısa işlev parametresi ya da dış küme kurucu / olmazsa: kutula ve yakala
                    if isinstance(sahip, KisaIslevOrnegi):
                        if ad not in sahip.kutulu_paramlar:
                            sahip.kutulu_paramlar.add(ad)
                            TurHucresi.degisim += 1
                    elif isinstance(sahip, (ListeUreticiDugumu, SozlukUreticiDugumu, OlmazsaDugumu)):
                        if sahip not in self.kutulu_kumeler:
                            self.kutulu_kumeler.add(sahip)
                            TurHucresi.degisim += 1
                    self._yakala_zinciri(k, sahip, ad, tur)
                    return tur
            dis_fn = self._dis_islev_ornegi(k)
            if dis_fn is not None and ad in dis_fn.yerel_turler:
                tur = dis_fn.yerel_turler[ad]
                if ad not in dis_fn.kutulu_yereller:
                    dis_fn.kutulu_yereller.add(ad)
                    TurHucresi.degisim += 1
                self._yakala_zinciri(k, dis_fn, ad, tur)
                return tur

        if self._kuresel_gorunur_mu(ad):
            if ad in self.global_turler:
                return self.global_turler[ad]
            if ad in self.islev_tanimlari:
                return self._adli_islev_turu_al(self.islev_tanimlari[ad], dugum)
            if ad in self.kalip_bilgileri:
                raise TurCikarimHatasi(
                    f"kalıp '{self.kalip_bilgileri[ad].gorunen_ad}' değer olarak derlemede henüz desteklenmiyor",
                    satir=getattr(dugum, "satir", None),
                )
        if ad in _YERLESIK_SABITLER:
            if dugum is not None:
                self._not(dugum, "yerlesik_sabit_deger", _YERLESIK_SABITLER[ad])
            return GercekTur()
        if self.kesin:
            satir = getattr(dugum, "satir", None)
            if ascii_katla(turkce_kucuk(ad)) in yerlesik_adlari():
                raise TurCikarimHatasi(f"yerleşik '{ad}' değer olarak derlemede henüz desteklenmiyor", satir=satir)
            # Hiçbir yerde tanımlı olmayan ad: yorumlayıcıdaki gibi okunduğu anda çalışma hatası
            if dugum is not None:
                dugum.okuma_denetimi = "tanimsiz"
        return BosTur()

    def _yeni_liste(self, dugum, eleman_turu=None):
        """Yeni liste üreten düğüm için turlar boyunca aynı kalan hücreli liste türü."""
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        h = self.hucreler.get(anahtar)
        if h is None:
            h = TurHucresi()
            self.hucreler[anahtar] = h
        if eleman_turu is not None:
            h.genislet(eleman_turu, dugum)
        return ListeTur(h)

    def _yeni_kume(self, dugum, eleman_turu=None):
        """Yeni küme üreten düğüm için turlar boyunca aynı kalan hücreli küme türü (öğeler karma alınabilir olmalı)."""
        anahtar = (self._aktif_baglam_anahtari(), dugum, "kume")
        h = self.hucreler.get(anahtar)
        if h is None:
            h = TurHucresi()
            self.hucreler[anahtar] = h
        if eleman_turu is not None:
            self._kume_elemani_denetle(eleman_turu, dugum)
            h.genislet(eleman_turu, dugum)
        return KumeTur(h)

    @staticmethod
    def _kume_elemani_denetle(tur, dugum):
        if not anahtar_olabilir_mi(tur):
            raise TurCikarimHatasi(f"küme elemanı olarak {tur} türü kullanılamaz (yalnız sayı, metin, mantık, boş)",
                                   satir=getattr(dugum, "satir", None))

    def _yeni_sozluk(self, dugum, anahtar_turu=None, deger_turu=None):
        """Yeni sözlük üreten düğüm için turlar boyunca aynı kalan hücreli sözlük türü."""
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        sh = self.sozluk_hucreleri.get(anahtar)
        if sh is None:
            sh = SozlukHucresi()
            self.sozluk_hucreleri[anahtar] = sh
        kok = sh.kok()
        if anahtar_turu is not None:
            kok.anahtar_hucre.genislet(anahtar_turu, dugum)
        if deger_turu is not None:
            kok.deger_hucre.genislet(deger_turu, dugum)
        return SozlukTur(sh)

    def _kopya_turu(self, dugum, tur, yol=()):
        """kopya(x) için liste ve sözlüklere bağımsız (taze) hücreler oluşturan derin dönüş türü."""
        if tur is None or isinstance(tur, (BosTur, TamTur, GercekTur, MetinTur, MantikTur, BosDegerTur, IslevTur, KalipTur)):
            return tur
        if isinstance(tur, BelkiTur):
            return BelkiTur(self._kopya_turu(dugum, tur.ic_tur, yol + ("b",)))
        if isinstance(tur, KumeTur):
            anahtar = (self._aktif_baglam_anahtari(), dugum, yol + ("k",))
            h = self.hucreler.get(anahtar)
            if h is None:
                h = TurHucresi()
                self.hucreler[anahtar] = h
            if not self._bilinmiyor_mu(tur.eleman_turu):
                h.genislet(tur.eleman_turu, dugum)
            return KumeTur(h)
        if isinstance(tur, ListeTur):
            yeni_elem = self._kopya_turu(dugum, tur.eleman_turu, yol + ("l",))
            anahtar = (self._aktif_baglam_anahtari(), dugum, yol)
            h = self.hucreler.get(anahtar)
            if h is None:
                h = TurHucresi()
                self.hucreler[anahtar] = h
            if not self._bilinmiyor_mu(yeni_elem):
                h.genislet(yeni_elem, dugum)
            return ListeTur(h)
        if isinstance(tur, SozlukTur):
            yeni_a = self._kopya_turu(dugum, tur.anahtar_turu, yol + ("sa",))
            yeni_d = self._kopya_turu(dugum, tur.deger_turu, yol + ("sd",))
            anahtar = (self._aktif_baglam_anahtari(), dugum, yol)
            sh = self.sozluk_hucreleri.get(anahtar)
            if sh is None:
                sh = SozlukHucresi()
                self.sozluk_hucreleri[anahtar] = sh
            kok = sh.kok()
            if not self._bilinmiyor_mu(yeni_a):
                kok.anahtar_hucre.genislet(yeni_a, dugum)
            if not self._bilinmiyor_mu(yeni_d):
                kok.deger_hucre.genislet(yeni_d, dugum)
            return SozlukTur(sh)
        return tur

    def _bilinmiyor_mu(self, tur):
        return tur is None or isinstance(tur, BosTur)

    def _tam_baglami(self, tur, ne, dugum):
        """Tam sayı beklenen yer (sıra, aralık, tekrar sayısı): tam ya da gerçek (veya bunların belki hali)
        kabul edilir; gerçek değer tam değerli mi, belki değer boş mu çalışma anında denetlenir."""
        ic = belkisiz(tur)
        if self._bilinmiyor_mu(ic) or isinstance(ic, SAYI_TURLERI):
            return
        raise TurCikarimHatasi(f"{ne} bir tam sayı olmalı, {tur} verildi", satir=getattr(dugum, "satir", None))

    # ------------------------------------------------------------------
    # Ana akış
    # ------------------------------------------------------------------

    def _kaliplari_kaydet(self):
        """Üst düzey KalipTanimDugumu'larını doğrular, alanları ve metotları kaydeder."""
        for d in self.ast.deyimler:
            if not isinstance(d, KalipTanimDugumu):
                continue
            if getattr(d, "tur_parametreleri", None):
                raise TurCikarimHatasi(f"genel kalıp ({d.ad}[...]) eğitim derlemesinde desteklenmiyor", satir=d.satir, sutun=d.sutun)
            if getattr(d, "sikisik", False):
                raise TurCikarimHatasi("sıkışık kalıp yalnızca sistem kipinde desteklenir", satir=d.satir, sutun=d.sutun)
            if d.ad in self.kalip_bilgileri or d.ad in self.islev_tanimlari:
                raise TurCikarimHatasi(f"'{d.ad}' adı birden fazla kez tanımlanamaz", satir=d.satir, sutun=d.sutun)
            kb = KalipBilgisi(d)
            for stmt in d.alanlar:
                if isinstance(stmt, BosDugumu) or (isinstance(stmt, IfadeDeyimiDugumu) and isinstance(stmt.ifade, BosDugumu)):
                    continue
                if isinstance(stmt, AtamaDugumu) and stmt.islec == "=" and isinstance(stmt.hedef, DegiskenDugumu):
                    alan_ad, deger_d, b_tur = stmt.hedef.ad, stmt.deger, None
                elif isinstance(stmt, DegiskenTanimDugumu):
                    alan_ad, deger_d, b_tur = stmt.ad, stmt.deger, ast_tur_coz(stmt.tur)
                else:
                    raise TurCikarimHatasi(f"'{d.ad}' kalıbı içinde bu alan tanımı derlemede desteklenmiyor", satir=getattr(stmt, "satir", d.satir))
                kb.bildirilen_alanlar.append((alan_ad, deger_d, stmt, b_tur))
                if alan_ad not in kb.bildirilen_alan_adlari:
                    kb.bildirilen_alan_adlari.append(alan_ad)
            for m in d.metotlar:
                if getattr(m, "parametre_degisir", None) and any(m.parametre_degisir.values()):
                    raise TurCikarimHatasi("'değişir' parametresi yalnızca sistem kipinde desteklenir", satir=m.satir, sutun=m.sutun)
                kb.metotlar[m.ad] = m
            for kur_ad in KURUCU_ADLARI:
                if kur_ad in kb.metotlar:
                    kb.kurucu = kb.metotlar[kur_ad]
                    break
            for m_ad, m in kb.metotlar.items():
                self.metot_tanimlari[f"{d.ad}.{m_ad}"] = (kb, m, m is kb.kurucu)
            if kb.kurucu is not None:
                self._kurucu_alanlarini_bul(kb, kb.kurucu.govde)
            kb.tum_alan_adlari = list(kb.bildirilen_alan_adlari) + list(kb.kurucu_alan_adlari)
            for alan_ad in kb.tum_alan_adlari:
                kb.alan_turleri[alan_ad] = BosTur()
            self.kalip_bilgileri[d.ad] = kb

    @staticmethod
    def _kurucu_alanlarini_bul(kb, deyimler):
        """Kurucu gövdesinde bu.<alan> = ... ya da kendisi.<alan> = ... ile eklenen bildirilmemiş alanları bulur."""
        def gez(liste):
            for s in liste or ():
                if isinstance(s, AtamaDugumu) and isinstance(s.hedef, NitelikErisimDugumu):
                    if isinstance(s.hedef.hedef, DegiskenDugumu) and s.hedef.hedef.ad in ("bu", "kendisi"):
                        alan = s.hedef.nitelik
                        if alan not in kb.bildirilen_alan_adlari and alan not in kb.kurucu_alan_adlari:
                            kb.kurucu_alan_adlari.append(alan)
                elif isinstance(s, EgerDugumu):
                    gez(s.govde)
                    for _k, g in s.degilse_egerler or ():
                        gez(g)
                    gez(s.degilse_govde)
                elif isinstance(s, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu)):
                    gez(s.govde)
                elif isinstance(s, SecimDugumu):
                    for _v, g in s.durumlar or ():
                        gez(g)
                    gez(s.varsayilan)
                elif isinstance(s, DeneDugumu):
                    gez(s.dene_govde)
                    gez(s.yakala_govde)
        gez(deyimler)

    def _taze_deger_mi(self, e):
        """Kalıp varsayılan alanında yerlesik_kopya gerektirmeden her örnekte taze üretilen ifade mi?"""
        if e is None or isinstance(e, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu)):
            return True
        if isinstance(e, ListeDugumu):
            return all(self._taze_deger_mi(x) for x in e.elemanlar)
        if isinstance(e, SozlukDugumu):
            return all(self._taze_deger_mi(k) and self._taze_deger_mi(v) for k, v in e.ciftler)
        if isinstance(e, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            return True
        if isinstance(e, IkiTerimliIslemDugumu) and e.islec == "..":
            return True
        if isinstance(e, IslevCagrisiDugumu) and getattr(e, "cagri_turu", None) in ("kalip_kur", "yerlesik_aralik"):
            return True
        return False

    def _kalip_alan_varsayilanlarini_analiz_et(self):
        """Tüm kalıp alan varsayılan ifadelerini yerel alan kapsamıyla analiz eder."""
        for kb in self.kalip_bilgileri.values():
            yerel = {"bu": KalipTur(kb.ad, kb), "kendisi": KalipTur(kb.ad, kb)}
            eski_ic = self.ic_kapsamlar
            eski_mod = self.aktif_modul_id
            self.ic_kapsamlar = [(kb, yerel)]
            self.aktif_modul_id = kb.modul_id
            try:
                for alan_ad, deger_d, stmt, b_tur in kb.bildirilen_alanlar:
                    if deger_d is None:
                        t = BosDegerTur()
                    elif self.kesin:
                        t = self._ifade_analiz_et(deger_d)
                    else:
                        try:
                            t = self._ifade_analiz_et(deger_d)
                        except TurCikarimHatasi as h:
                            self.hatalar.append(h)
                            continue
                    if b_tur is not None:
                        t = tur_birlestir(b_tur, t, dugum=stmt, degisken_adi=f"{kb.gorunen_ad}.{alan_ad}")
                    t_ic = belkisiz(t)
                    if isinstance(t_ic, IslevTur) and not isinstance(deger_d, DegiskenDugumu):
                        raise TurCikarimHatasi(f"'{kb.gorunen_ad}.{alan_ad}' kalıp varsayılan alanında kısa işlev derlemede desteklenmiyor", satir=stmt.satir)
                    if isinstance(t_ic, (ListeTur, SozlukTur, KalipTur)) and not self._taze_deger_mi(deger_d):
                        raise TurCikarimHatasi(f"'{kb.gorunen_ad}.{alan_ad}' kalıp varsayılan alanında dış koleksiyon/nesne kopyalaması derlemede henüz desteklenmiyor", satir=stmt.satir)
                    self._tabloya_isle(kb.alan_turleri, kb.alan_satirlari, alan_ad, t, stmt.satir, stmt)
                    yerel[alan_ad] = kb.alan_turleri[alan_ad]
            finally:
                self.ic_kapsamlar = eski_ic
                self.aktif_modul_id = eski_mod

    @staticmethod
    def _metot_param_bilgisi(fn, kurucu_mu=False):
        """Metodun kullanıcıya açık parametre sayısı, iç parametre ad listesi ve ek 'bu'/'kendisi' takma adını döndürür."""
        # Alıcı açıkça 'bu' ya da 'kendisi' diye yazılsa da öbür ad da nesneyi gösterir (yorumlayıcıdaki gibi);
        # aynı ad ayrıca parametreyse parametre kazanır, takma ad kurulmaz.
        if fn.parametreler and fn.parametreler[0] in ("bu", "kendisi"):
            p_adlari = list(fn.parametreler)
            ek = "kendisi" if fn.parametreler[0] == "bu" else "bu"
            return len(fn.parametreler) - 1, p_adlari, (None if ek in fn.parametreler else ek)
        return len(fn.parametreler), ["bu"] + list(fn.parametreler), (None if "kendisi" in fn.parametreler else "kendisi")

    def _ornek_etiket_anahtari(self, tur):
        """Sabit nokta turlarında henüz çözülmemiş BosTur hücrelerinin (örn. a = [])
        somut TamTur örnekleriyle (örn. gecir([10])) çarpışmaması için anahtar üretir."""
        if self.bilinmeyen_tam or self.kesin:
            return tur.etiket()
        if isinstance(tur, BosTur):
            return "__bos_tur"
        if isinstance(tur, BelkiTur):
            return f"belki_{self._ornek_etiket_anahtari(tur.ic_tur)}"
        if isinstance(tur, ListeTur):
            e = tur.eleman_turu
            if isinstance(e, BosTur):
                return f"liste___bos_{id(tur.hucre.kok())}"
            return f"liste_{self._ornek_etiket_anahtari(e)}"
        if isinstance(tur, KumeTur):
            e = tur.eleman_turu
            if isinstance(e, BosTur):
                return f"kume___bos_{id(tur.hucre.kok())}"
            return f"kume_{self._ornek_etiket_anahtari(e)}"
        if isinstance(tur, SozlukTur):
            sh = tur.hucre.kok()
            ak = (f"__bos_{id(sh.anahtar_hucre.kok())}"
                  if isinstance(tur.anahtar_turu, BosTur)
                  else self._ornek_etiket_anahtari(tur.anahtar_turu))
            dk = (f"__bos_{id(sh.deger_hucre.kok())}"
                  if isinstance(tur.deger_turu, BosTur)
                  else self._ornek_etiket_anahtari(tur.deger_turu))
            return f"sozluk_{ak}__{dk}"
        return tur.etiket()

    def _metot_ornek_al(self, kb, fn, arg_turleri, dugum, kurucu_mu=False):
        """Bir kalıp metodunun/kurucusunun (bu + arg_turleri) için monomorfik IslevOrnegi'ni döndürür."""
        _n, p_adlari, ek_kendisi = self._metot_param_bilgisi(fn, kurucu_mu=kurucu_mu)
        tam_arglar = [KalipTur(kb.ad, kb)] + list(arg_turleri)
        etiketler = tuple(self._ornek_etiket_anahtari(t) for t in tam_arglar)
        metot_ad = f"{kb.ad}.{fn.ad}"
        anahtar = (metot_ad, etiketler)
        ornek = self.islev_ornekleri.get(anahtar)
        if ornek is None:
            ornek = IslevOrnegi(
                fn, tam_arglar, anahtar,
                ad_override=metot_ad, param_adlari=p_adlari,
                kalip_bilgisi=kb, kurucu_mu=kurucu_mu, ek_kendisi=ek_kendisi,
            )
            self.islev_ornekleri[anahtar] = ornek
            TurHucresi.degisim += 1
        else:
            for p, a in zip(p_adlari, tam_arglar):
                if isinstance(belkisiz(a), (ListeTur, SozlukTur, IslevTur)):
                    self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, p, a, dugum.satir, dugum)
        self.kullanilan_ornekler.add(anahtar)
        self._islev_ornegi_analiz_et(ornek)
        return ornek

    def _bagli_metot_turu_al(self, kb, fn, dugum):
        """o.metot değer ifadesi (bağlı metot) için IslevTur döndürür."""
        if fn.varsayilanlar:
            # İşlev değeri sabit sayıda argümanla çağrılır; yorumlayıcı eksik argümanda varsayılanı uygular
            raise TurCikarimHatasi("varsayılan değerli metodu değer olarak kullanma derlemede henüz desteklenmiyor",
                                   satir=getattr(dugum, "satir", None))
        n_user, _p_adlari, _ek = self._metot_param_bilgisi(fn, kurucu_mu=False)
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        h = self.islev_hucreleri.get(anahtar)
        if h is None:
            h = IslevImzaHucresi(n_user)
            self.islev_hucreleri[anahtar] = h
            TurHucresi.degisim += 1
        h.kaynak_ekle(("bagli_metot", (kb, fn)))
        self._not(dugum, "bagli_metot_hedef", (kb, fn))
        return IslevTur(h)

    # ------------------------------------------------------------------
    # Aşama 3.5: Üst düzey 'kullan' AST genişletme ve modül bağlama
    # ------------------------------------------------------------------

    def _kaynak_kaydet(self, dosya_yolu, norm_kaynak):
        anahtar = (dosya_yolu, norm_kaynak)
        if anahtar in self._kaynak_indeks:
            return self._kaynak_indeks[anahtar]
        kid = len(self.kaynak_dosyalari)
        satirlar = norm_kaynak.splitlines() if norm_kaynak else []
        self.kaynak_dosyalari.append((dosya_yolu, satirlar))
        self._kaynak_indeks[anahtar] = kid
        return kid

    @staticmethod
    def _modul_yolu_coz(hedef_str, dosya_adi):
        """calisma.modul_yolu_coz ile birebir aynı dosya arama sırası."""
        from petek.calisma import modul_yolu_coz
        return modul_yolu_coz(hedef_str, dosya_adi)

    @staticmethod
    def _yasak_kullan_denetle(deyimler):
        """Üst düzey ve üst düzey dene/yakala dışındaki (koşul/döngü/işlev/kalıp içi) KullanDugumu'larını reddeder."""
        def alt_ara(d):
            if d is None:
                return
            if isinstance(d, KullanDugumu):
                raise TurCikarimHatasi(
                    "koşul, döngü veya işlev içinde 'kullan' derlemede desteklenmiyor",
                    satir=d.satir, sutun=d.sutun,
                )
            if isinstance(d, Dugum):
                for attr in dir(d):
                    if attr.startswith("_"):
                        continue
                    val = getattr(d, attr)
                    if isinstance(val, Dugum):
                        alt_ara(val)
                    elif isinstance(val, list):
                        for item in val:
                            if isinstance(item, Dugum):
                                alt_ara(item)
                            elif isinstance(item, tuple):
                                for sub in item:
                                    if isinstance(sub, Dugum):
                                        alt_ara(sub)
                                    elif isinstance(sub, list):
                                        for x in sub:
                                            if isinstance(x, Dugum):
                                                alt_ara(x)
                    elif isinstance(val, dict):
                        for item in val.values():
                            if isinstance(item, Dugum):
                                alt_ara(item)

        def ust_gez(liste):
            for s in liste or ():
                if isinstance(s, KullanDugumu):
                    continue
                if isinstance(s, DeneDugumu):
                    ust_gez(s.dene_govde)
                    ust_gez(s.yakala_govde)
                else:
                    alt_ara(s)

        ust_gez(deyimler)

    @staticmethod
    def _ust_duzey_kullan_var_mi(deyimler):
        for s in deyimler or ():
            if isinstance(s, KullanDugumu):
                return True
            if isinstance(s, DeneDugumu):
                if TurCikarici._ust_duzey_kullan_var_mi(s.dene_govde) or TurCikarici._ust_duzey_kullan_var_mi(s.yakala_govde):
                    return True
        return False

    @staticmethod
    def _basit_kesin_atanan(deyimler):
        """Bir modülün üst düzey deyimleri sonunda kesinlikle atanmış değişken adlarını hesaplar."""
        def blok(liste, A):
            mevcut = A
            erisilir = True
            for d in liste or ():
                sonra = deyim(d, mevcut)
                if sonra is None:
                    erisilir = False
                else:
                    mevcut = sonra
            return mevcut if erisilir else None

        def kesisim(kumeler):
            er = [k for k in kumeler if k is not None]
            if not er:
                return None
            r = er[0]
            for k in er[1:]:
                r = r & k
            return r

        def deyim(d, A):
            if isinstance(d, DegiskenTanimDugumu):
                return A | {d.ad}
            if isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu):
                return A | {d.hedef.ad}
            if isinstance(d, TuzakDugumu):
                return None
            if isinstance(d, ModulBlokDugumu):
                return blok(d.govde, A)
            if isinstance(d, EgerDugumu):
                dallar = [blok(d.govde, A)]
                for _k, g in d.degilse_egerler or ():
                    dallar.append(blok(g, A))
                dallar.append(blok(d.degilse_govde, A) if d.degilse_govde else A)
                return kesisim(dallar)
            if isinstance(d, SecimDugumu):
                dallar = [blok(g, A) for _v, g in d.durumlar or ()]
                dallar.append(blok(d.varsayilan, A) if d.varsayilan else A)
                return kesisim(dallar)
            if isinstance(d, DeneDugumu):
                ds = blok(d.dene_govde, A)
                ys = blok(d.yakala_govde, A | {d.hata_degiskeni})
                return kesisim([ds, ys])
            return A

        sonuc = blok(deyimler, frozenset())
        return sonuc if sonuc is not None else frozenset()

    @staticmethod
    def _modul_tum_snapleri(mb, gorulen=None):
        """Bir ModulBilgisi ve alt modüllerindeki tüm snap değişken adlarını toplar."""
        if gorulen is None:
            gorulen = set()
        if mb.mod_id in gorulen:
            return set()
        gorulen.add(mb.mod_id)
        adlar = set()
        for uye in mb.uyeler.values():
            if uye[0] == "degisken":
                adlar.add(uye[1])
            elif uye[0] == "modul":
                adlar.update(TurCikarici._modul_tum_snapleri(uye[1], gorulen))
        return adlar

    def _modul_zinciri_coz(self, e, moduller, tanimli_yerel, belki_yerel):
        """m veya m.alt.uye biçimindeki modül erişimini çözümler; modül erişimi değilse None döndürür."""
        if isinstance(e, DegiskenDugumu):
            ad = e.ad
            if ad in tanimli_yerel:
                return None
            if ad in belki_yerel:
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü gölgeliyor (derlemede desteklenmiyor)",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in moduller:
                return ("modul", moduller[ad], ad, moduller[ad])
            return None
        if isinstance(e, NitelikErisimDugumu):
            ust = self._modul_zinciri_coz(e.hedef, moduller, tanimli_yerel, belki_yerel)
            if ust is None or ust[0] != "modul":
                return None
            mb = ust[1]
            kok_ad = ust[2]
            kok_mb = ust[3]
            ad = e.nitelik
            if ad in mb.uyeler:
                uye = mb.uyeler[ad]
                if uye[0] == "modul":
                    return ("modul", uye[1], kok_ad, kok_mb)
                return (uye[0], uye, kok_mb, kok_ad)
            return ("eksik", ad, kok_mb, kok_ad)
        return None

    def _hazir_ekle(self, dugum, mb, gorunen_ad, cagri_mi, guvenli_moduller):
        """Koşullu/geç yüklenmiş bir modüle erişimde çalışma anı hazır bayrağı kontrolünü ekler."""
        if mb.mod_id in self.modul_hazir_bayraklari and mb.mod_id not in guvenli_moduller:
            dugum.modul_hazir_kontrol = (self.modul_hazir_bayraklari[mb.mod_id], gorunen_ad, cagri_mi)

    def _ifade_yeniden_yaz(self, e, baglam, tanimli_yerel, belki_yerel):
        """Tek bir ifade düğümünü modül öneki ve modül erişim çözümlemesine göre yeniden yazar."""
        if e is None:
            return None
        if isinstance(e, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, TuzakDugumu)):
            return e

        moduller = baglam["moduller"]
        ciplak = baglam["ciplak"]
        kosullu_ciplak = baglam["kosullu_ciplak"]
        onek = baglam["onek"]
        kendi_deg = baglam["kendi_deg"]
        kendi_isl = baglam["kendi_isl"]
        kendi_kal = baglam["kendi_kal"]
        guvenli_mod = baglam["guvenli_mod"]

        if isinstance(e, DegiskenDugumu):
            ad = e.ad
            if ad in tanimli_yerel:
                return e
            if ad in belki_yerel:
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü/aktarılan adı gölgeliyor (derlemede desteklenmiyor)",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in moduller:
                raise TurCikarimHatasi(
                    "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in ciplak:
                uye_t, gercek_ad, _dug, kaynak_mb = ciplak[ad]
                e.ad = gercek_ad
                self._hazir_ekle(e, kaynak_mb, ad, False, guvenli_mod)
                return e
            if onek and ad in kendi_isl:
                e.ad = kendi_isl[ad]
                return e
            if onek and ad in kendi_kal:
                e.ad = kendi_kal[ad]
                return e
            if onek and ad in kendi_deg:
                e.ad = onek + ad
                return e
            if ad in kosullu_ciplak and ad not in kendi_deg:
                raise TurCikarimHatasi(
                    f"modülde koşullu tanımlanan '{ad}' ögesine erişim derlemede desteklenmiyor",
                    satir=e.satir, sutun=e.sutun,
                )
            return e

        if isinstance(e, NitelikErisimDugumu):
            res = self._modul_zinciri_coz(e, moduller, tanimli_yerel, belki_yerel)
            if res is None:
                e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
                return e
            tur = res[0]
            if tur == "modul":
                raise TurCikarimHatasi(
                    "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                    satir=e.satir, sutun=e.sutun,
                )
            if tur == "degisken":
                _k, snap_ad, _ic_ad = res[1]
                mb, kok_ad = res[2], res[3]
                yeni = DegiskenDugumu(snap_ad, satir=e.satir, sutun=e.sutun)
                yeni.cagri_gorunen_ad = e.nitelik
                self._hazir_ekle(yeni, mb, kok_ad, False, guvenli_mod)
                return yeni
            if tur in ("islev", "kalip"):
                _k, gercek_ad, _dug = res[1]
                mb, kok_ad = res[2], res[3]
                yeni = DegiskenDugumu(gercek_ad, satir=e.satir, sutun=e.sutun)
                self._hazir_ekle(yeni, mb, kok_ad, False, guvenli_mod)
                return yeni
            if tur == "kosullu_degisken":
                raise TurCikarimHatasi(
                    f"modülde koşullu tanımlanan '{e.nitelik}' ögesine erişim derlemede desteklenmiyor",
                    satir=e.satir, sutun=e.sutun,
                )
            # tur == "eksik"
            eksik_ad = res[1]
            mb, kok_ad = res[2], res[3]
            tuzak = TuzakDugumu(f"Modülde '{eksik_ad}' ögesi bulunamadı.", satir=e.satir, sutun=e.sutun)
            self._hazir_ekle(tuzak, mb, kok_ad, False, guvenli_mod)
            return tuzak

        if isinstance(e, IslevCagrisiDugumu):
            yeni_arglar = []
            for a in e.argumanlar:
                if isinstance(a, AdliArgumanDugumu):
                    a.deger = self._ifade_yeniden_yaz(a.deger, baglam, tanimli_yerel, belki_yerel)
                    yeni_arglar.append(a)
                else:
                    yeni_arglar.append(self._ifade_yeniden_yaz(a, baglam, tanimli_yerel, belki_yerel))
            e.argumanlar = yeni_arglar

            if isinstance(e.hedef, DegiskenDugumu):
                ad = e.hedef.ad
                if ad in tanimli_yerel:
                    return e
                if ad in belki_yerel:
                    raise TurCikarimHatasi(
                        f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü/aktarılan adı gölgeliyor (derlemede desteklenmiyor)",
                        satir=e.hedef.satir, sutun=e.hedef.sutun,
                    )
                if ad in moduller:
                    raise TurCikarimHatasi(
                        "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                        satir=e.satir, sutun=e.sutun,
                    )
                if ad == "kullan" and ad not in kendi_deg and ad not in kendi_isl and ad not in ciplak:
                    raise TurCikarimHatasi(
                        "ifade olarak 'kullan(...)' çağrısı derlemede desteklenmiyor",
                        satir=e.satir, sutun=e.sutun,
                    )
                if ad in ciplak:
                    _k, gercek_ad, _dug, kaynak_mb = ciplak[ad]
                    e.hedef.ad = gercek_ad
                    self._hazir_ekle(e.hedef, kaynak_mb, ad, True, guvenli_mod)
                    return e
                if onek and ad in kendi_isl:
                    e.hedef.ad = kendi_isl[ad]
                    return e
                if onek and ad in kendi_kal:
                    e.hedef.ad = kendi_kal[ad]
                    return e
                if onek and ad in kendi_deg:
                    e.hedef.ad = onek + ad
                    return e
                return e

            if isinstance(e.hedef, NitelikErisimDugumu):
                res = self._modul_zinciri_coz(e.hedef, moduller, tanimli_yerel, belki_yerel)
                if res is None:
                    e.hedef.hedef = self._ifade_yeniden_yaz(e.hedef.hedef, baglam, tanimli_yerel, belki_yerel)
                    return e
                tur = res[0]
                if tur == "modul":
                    raise TurCikarimHatasi(
                        "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                        satir=e.satir, sutun=e.sutun,
                    )
                if tur == "degisken":
                    _k, snap_ad, _ic_ad = res[1]
                    mb, kok_ad = res[2], res[3]
                    yeni_h = DegiskenDugumu(snap_ad, satir=e.hedef.satir, sutun=e.hedef.sutun)
                    yeni_h.cagri_gorunen_ad = e.hedef.nitelik
                    self._hazir_ekle(yeni_h, mb, kok_ad, False, guvenli_mod)
                    e.hedef = yeni_h
                    return e
                if tur in ("islev", "kalip"):
                    _k, gercek_ad, _dug = res[1]
                    mb, kok_ad = res[2], res[3]
                    yeni_h = DegiskenDugumu(gercek_ad, satir=e.hedef.satir, sutun=e.hedef.sutun)
                    self._hazir_ekle(yeni_h, mb, kok_ad, False, guvenli_mod)
                    e.hedef = yeni_h
                    return e
                if tur == "kosullu_degisken":
                    raise TurCikarimHatasi(
                        f"modülde koşullu tanımlanan '{e.hedef.nitelik}' ögesine erişim derlemede desteklenmiyor",
                        satir=e.hedef.satir, sutun=e.hedef.sutun,
                    )
                # tur == "eksik": yorumlayıcıda aynı adda yerleşik/işlev varsa UFCS m'yi değer olarak geçirirdi
                eksik_ad = res[1]
                mb, kok_ad = res[2], res[3]
                norm_ek = ascii_katla(turkce_kucuk(eksik_ad))
                if (
                    eksik_ad in tanimli_yerel
                    or eksik_ad in kendi_isl
                    or eksik_ad in kendi_deg
                    or eksik_ad in ciplak
                    or norm_ek in yerlesik_adlari()
                ):
                    raise TurCikarimHatasi(
                        "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                        satir=e.satir, sutun=e.sutun,
                    )
                tuzak = TuzakDugumu(
                    f"Modülde '{eksik_ad}' ögesi bulunamadı.",
                    satir=e.hedef.satir, sutun=e.hedef.sutun,
                )
                self._hazir_ekle(tuzak, mb, kok_ad, False, guvenli_mod)
                return tuzak

            e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            return e

        if isinstance(e, ListeDugumu):
            e.elemanlar = [self._ifade_yeniden_yaz(x, baglam, tanimli_yerel, belki_yerel) for x in e.elemanlar]
            return e
        if isinstance(e, SozlukDugumu):
            e.ciftler = [
                (
                    self._ifade_yeniden_yaz(k, baglam, tanimli_yerel, belki_yerel),
                    self._ifade_yeniden_yaz(v, baglam, tanimli_yerel, belki_yerel),
                )
                for k, v in e.ciftler
            ]
            return e
        if isinstance(e, ListeUreticiDugumu):
            e.koleksiyon = self._ifade_yeniden_yaz(e.koleksiyon, baglam, tanimli_yerel, belki_yerel)
            ic_ty = tanimli_yerel | {e.degisken_adi}
            ic_by = belki_yerel | {e.degisken_adi}
            if e.kosul is not None:
                e.kosul = self._ifade_yeniden_yaz(e.kosul, baglam, ic_ty, ic_by)
            e.ifade = self._ifade_yeniden_yaz(e.ifade, baglam, ic_ty, ic_by)
            return e
        if isinstance(e, SozlukUreticiDugumu):
            e.koleksiyon = self._ifade_yeniden_yaz(e.koleksiyon, baglam, tanimli_yerel, belki_yerel)
            ic_ty = tanimli_yerel | {e.degisken_adi}
            ic_by = belki_yerel | {e.degisken_adi}
            if e.kosul is not None:
                e.kosul = self._ifade_yeniden_yaz(e.kosul, baglam, ic_ty, ic_by)
            e.anahtar = self._ifade_yeniden_yaz(e.anahtar, baglam, ic_ty, ic_by)
            e.deger = self._ifade_yeniden_yaz(e.deger, baglam, ic_ty, ic_by)
            return e
        if isinstance(e, KisaIslevDugumu):
            e.modul_id = baglam["mod_id"]
            e.kaynak_id = baglam["kaynak_id"]
            if e.varsayilanlar:
                e.varsayilanlar = {
                    p: self._ifade_yeniden_yaz(v, baglam, tanimli_yerel, belki_yerel)
                    for p, v in e.varsayilanlar.items()
                }
            ic_ty = tanimli_yerel | set(e.parametreler)
            ic_by = belki_yerel | set(e.parametreler)
            e.govde = self._ifade_yeniden_yaz(e.govde, baglam, ic_ty, ic_by)
            return e
        if isinstance(e, YoksaDugumu):
            e.sol = self._ifade_yeniden_yaz(e.sol, baglam, tanimli_yerel, belki_yerel)
            e.sag = self._ifade_yeniden_yaz(e.sag, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, OlmazsaDugumu):
            e.sol = self._ifade_yeniden_yaz(e.sol, baglam, tanimli_yerel, belki_yerel)
            if e.sag is not None:
                if e.kip == "yakala" and e.hata_adi:
                    e.sag = self._ifade_yeniden_yaz(e.sag, baglam, tanimli_yerel | {e.hata_adi}, belki_yerel | {e.hata_adi})
                else:
                    e.sag = self._ifade_yeniden_yaz(e.sag, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, KosulIfadesiDugumu):
            e.dallar = [
                (
                    self._ifade_yeniden_yaz(k, baglam, tanimli_yerel, belki_yerel),
                    self._ifade_yeniden_yaz(v, baglam, tanimli_yerel, belki_yerel),
                )
                for k, v in e.dallar
            ]
            e.varsayilan = self._ifade_yeniden_yaz(e.varsayilan, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, IkiTerimliIslemDugumu):
            e.sol = self._ifade_yeniden_yaz(e.sol, baglam, tanimli_yerel, belki_yerel)
            e.sag = self._ifade_yeniden_yaz(e.sag, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, TekTerimliIslemDugumu):
            e.ifade = self._ifade_yeniden_yaz(e.ifade, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, IndeksErisimDugumu):
            e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            e.indeks = self._ifade_yeniden_yaz(e.indeks, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, DilimDugumu):
            e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            if e.baslangic is not None:
                e.baslangic = self._ifade_yeniden_yaz(e.baslangic, baglam, tanimli_yerel, belki_yerel)
            if e.bitis is not None:
                e.bitis = self._ifade_yeniden_yaz(e.bitis, baglam, tanimli_yerel, belki_yerel)
            if e.adim is not None:
                e.adim = self._ifade_yeniden_yaz(e.adim, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, BicimliMetinDugumu):
            e.parcalar = [
                self._ifade_yeniden_yaz(p, baglam, tanimli_yerel, belki_yerel) if isinstance(p, Dugum) else p
                for p in e.parcalar
            ]
            return e
        if isinstance(e, IcindeDugumu):
            e.eleman = self._ifade_yeniden_yaz(e.eleman, baglam, tanimli_yerel, belki_yerel)
            e.koleksiyon = self._ifade_yeniden_yaz(e.koleksiyon, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, AdliArgumanDugumu):
            e.deger = self._ifade_yeniden_yaz(e.deger, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, EngelliCagriDugumu):
            e.kosul = self._ifade_yeniden_yaz(e.kosul, baglam, tanimli_yerel, belki_yerel)
            e.cagri = self._ifade_yeniden_yaz(e.cagri, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, AkisCagriDugumu):
            e.cagri = self._ifade_yeniden_yaz(e.cagri, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, ZincirCagriDugumu):
            e.cagri = self._ifade_yeniden_yaz(e.cagri, baglam, tanimli_yerel, belki_yerel)
            e.isleyici = self._ifade_yeniden_yaz(e.isleyici, baglam, tanimli_yerel, belki_yerel)
            return e
        return e

    def _hedef_ad_yeniden_yaz(self, ad, d, baglam, tanimli_yerel, belki_yerel):
        """Atama/döngü/yakala hedef değişken adını kontrol eder ve gerekirse önekler."""
        if ad in tanimli_yerel:
            return ad
        if ad in belki_yerel:
            raise TurCikarimHatasi(
                f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü/aktarılan adı gölgeliyor (derlemede desteklenmiyor)",
                satir=d.satir, sutun=d.sutun,
            )
        if ad in baglam["moduller"]:
            raise TurCikarimHatasi(
                f"modül adı '{ad}' yeniden atanamaz (derlemede desteklenmiyor)",
                satir=d.satir, sutun=d.sutun,
            )
        if ad in baglam["ciplak"]:
            raise TurCikarimHatasi(
                f"modülden aktarılan '{ad}' işlevi/kalıbı yeniden atanamaz (derlemede desteklenmiyor)",
                satir=d.satir, sutun=d.sutun,
            )
        if baglam["onek"] and ad in baglam["kendi_deg"]:
            return baglam["onek"] + ad
        return ad

    def _deyimleri_yeniden_yaz(self, deyimler, baglam, tanimli_yerel, belki_yerel):
        """Deyim listesini yeniden yazar; güncellenen (deyimler, tanimli_yerel, belki_yerel) döndürür."""
        sonuc = []
        ty, by = tanimli_yerel, belki_yerel
        mod_ve_ciplak = set(baglam["moduller"]) | set(baglam["ciplak"])

        for d in deyimler or ():
            if d is None or isinstance(d, (ModulBlokDugumu, TuzakDugumu, KirDugumu, DevamDugumu)):
                sonuc.append(d)
                continue

            if isinstance(d, DegiskenTanimDugumu):
                if d.deger is not None:
                    d.deger = self._ifade_yeniden_yaz(d.deger, baglam, ty, by)
                ad = d.ad
                if baglam["ic_islev"]:
                    if ad in mod_ve_ciplak:
                        ty = ty | {ad}
                        by = by | {ad}
                    elif baglam["onek"] and ad in baglam["kendi_deg"] and ad not in baglam["param_set"]:
                        d.ad = baglam["onek"] + ad
                else:
                    if ad in mod_ve_ciplak:
                        raise TurCikarimHatasi(
                            f"'{ad}' adı hem modülden aktarılıyor hem yeniden tanımlanıyor (derlemede desteklenmiyor)",
                            satir=d.satir, sutun=d.sutun,
                        )
                    if baglam["onek"] and ad in baglam["kendi_deg"]:
                        d.ad = baglam["onek"] + ad
                sonuc.append(d)
                continue

            if isinstance(d, AtamaDugumu):
                d.deger = self._ifade_yeniden_yaz(d.deger, baglam, ty, by)
                if isinstance(d.hedef, DegiskenDugumu):
                    d.hedef.ad = self._hedef_ad_yeniden_yaz(d.hedef.ad, d, baglam, ty, by)
                    sonuc.append(d)
                    continue
                if isinstance(d.hedef, IndeksErisimDugumu):
                    d.hedef.hedef = self._ifade_yeniden_yaz(d.hedef.hedef, baglam, ty, by)
                    d.hedef.indeks = self._ifade_yeniden_yaz(d.hedef.indeks, baglam, ty, by)
                    sonuc.append(d)
                    continue
                if isinstance(d.hedef, NitelikErisimDugumu):
                    res = self._modul_zinciri_coz(d.hedef, baglam["moduller"], ty, by)
                    if res is None:
                        d.hedef.hedef = self._ifade_yeniden_yaz(d.hedef.hedef, baglam, ty, by)
                        sonuc.append(d)
                        continue
                    tur = res[0]
                    if tur == "degisken":
                        _k, snap_ad, _ic_ad = res[1]
                        mb, kok_ad = res[2], res[3]
                        yeni_h = DegiskenDugumu(snap_ad, satir=d.hedef.satir, sutun=d.hedef.sutun)
                        self._hazir_ekle(yeni_h, mb, kok_ad, False, baglam["guvenli_mod"])
                        d.hedef = yeni_h
                        sonuc.append(d)
                        continue
                    if tur == "kosullu_degisken":
                        raise TurCikarimHatasi(
                            f"modülde koşullu tanımlanan '{d.hedef.nitelik}' ögesine atama derlemede desteklenmiyor",
                            satir=d.satir, sutun=d.sutun,
                        )
                    if tur in ("islev", "kalip", "modul"):
                        raise TurCikarimHatasi(
                            f"modüldeki '{d.hedef.nitelik}' işlevi, kalıbı veya alt modülü yeniden atanamaz (derlemede desteklenmiyor)",
                            satir=d.satir, sutun=d.sutun,
                        )
                    # tur == "eksik"
                    if d.islec == "=":
                        raise TurCikarimHatasi(
                            "modüle sonradan yeni öge ekleme derlemede desteklenmiyor",
                            satir=d.satir, sutun=d.sutun,
                        )
                    eksik_ad = res[1]
                    mb, kok_ad = res[2], res[3]
                    tuzak = TuzakDugumu(f"Modülde '{eksik_ad}' ögesi bulunamadı.", satir=d.satir, sutun=d.sutun)
                    self._hazir_ekle(tuzak, mb, kok_ad, False, baglam["guvenli_mod"])
                    sonuc.append(tuzak)
                    continue
                sonuc.append(d)
                continue

            if isinstance(d, EgerDugumu):
                d.kosul = self._ifade_yeniden_yaz(d.kosul, baglam, ty, by)
                d.govde, ty1, by1 = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by)
                ty_list, by_birlesik = [ty1], by1
                yeni_de = []
                for k, g in d.degilse_egerler or ():
                    k = self._ifade_yeniden_yaz(k, baglam, ty, by)
                    g, ty_i, by_i = self._deyimleri_yeniden_yaz(g, baglam, ty, by)
                    yeni_de.append((k, g))
                    ty_list.append(ty_i)
                    by_birlesik = by_birlesik | by_i
                d.degilse_egerler = yeni_de
                if d.degilse_govde:
                    d.degilse_govde, ty_e, by_e = self._deyimleri_yeniden_yaz(d.degilse_govde, baglam, ty, by)
                    ty_list.append(ty_e)
                    by_birlesik = by_birlesik | by_e
                else:
                    ty_list.append(ty)
                yeni_ty = ty_list[0]
                for t_k in ty_list[1:]:
                    yeni_ty = yeni_ty & t_k
                ty, by = yeni_ty, by_birlesik
                sonuc.append(d)
                continue

            if isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
                d.kosul = self._ifade_yeniden_yaz(d.kosul, baglam, ty, by)
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by | dg)
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, KezTekrarlaDugumu):
                d.adet = self._ifade_yeniden_yaz(d.adet, baglam, ty, by)
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by | dg)
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, SurekliTekrarlaDugumu):
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by | dg)
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, IcinDugumu):
                d.baslangic = self._ifade_yeniden_yaz(d.baslangic, baglam, ty, by)
                d.bitis = self._ifade_yeniden_yaz(d.bitis, baglam, ty, by)
                if d.adim is not None:
                    d.adim = self._ifade_yeniden_yaz(d.adim, baglam, ty, by)
                d.degisken_adi = self._hedef_ad_yeniden_yaz(d.degisken_adi, d, baglam, ty, by)
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by | dg)
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, HerDugumu):
                d.dizi_ifadesi = self._ifade_yeniden_yaz(d.dizi_ifadesi, baglam, ty, by)
                d.degisken_adi = self._hedef_ad_yeniden_yaz(d.degisken_adi, d, baglam, ty, by)
                if d.degisken_adi2:
                    d.degisken_adi2 = self._hedef_ad_yeniden_yaz(d.degisken_adi2, d, baglam, ty, by)
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, baglam, ty, by | dg)
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, SecimDugumu):
                d.hedef = self._ifade_yeniden_yaz(d.hedef, baglam, ty, by)
                ty_list, by_birlesik = [], by
                yeni_dur = []
                for v, g in d.durumlar or ():
                    v = self._ifade_yeniden_yaz(v, baglam, ty, by)
                    g, ty_i, by_i = self._deyimleri_yeniden_yaz(g, baglam, ty, by)
                    yeni_dur.append((v, g))
                    ty_list.append(ty_i)
                    by_birlesik = by_birlesik | by_i
                d.durumlar = yeni_dur
                if d.varsayilan:
                    d.varsayilan, ty_v, by_v = self._deyimleri_yeniden_yaz(d.varsayilan, baglam, ty, by)
                    ty_list.append(ty_v)
                    by_birlesik = by_birlesik | by_v
                else:
                    ty_list.append(ty)
                yeni_ty = ty_list[0]
                for t_k in ty_list[1:]:
                    yeni_ty = yeni_ty & t_k
                ty, by = yeni_ty, by_birlesik
                sonuc.append(d)
                continue

            if isinstance(d, DeneDugumu):
                d.dene_govde, ty_d, by_d = self._deyimleri_yeniden_yaz(d.dene_govde, baglam, ty, by)
                d.hata_degiskeni = self._hedef_ad_yeniden_yaz(d.hata_degiskeni, d, baglam, ty, by | by_d)
                d.yakala_govde, ty_y, by_y = self._deyimleri_yeniden_yaz(d.yakala_govde, baglam, ty, by | by_d)
                ty = ty_d & ty_y
                by = by_d | by_y
                sonuc.append(d)
                continue

            if isinstance(d, DondurDugumu):
                if d.deger is not None:
                    d.deger = self._ifade_yeniden_yaz(d.deger, baglam, ty, by)
                sonuc.append(d)
                continue

            if isinstance(d, IfadeDeyimiDugumu):
                d.ifade = self._ifade_yeniden_yaz(d.ifade, baglam, ty, by)
                sonuc.append(d)
                continue

            sonuc.append(d)

        return sonuc, ty, by

    def _islev_yeniden_yaz(self, fn, baglam, metot_mu=False):
        fn.gorunen_ad = getattr(fn, "gorunen_ad", None) or fn.ad
        fn.modul_id = baglam["mod_id"]
        fn.kaynak_id = baglam["kaynak_id"]
        if not metot_mu and baglam["onek"]:
            fn.ad = baglam["onek"] + fn.ad
        # Varsayılan parametreler tanım (modül) ortamında hesaplanır, parametreleri görmez
        if fn.varsayilanlar:
            yeni_v = {}
            for p, vd in fn.varsayilanlar.items():
                nv = self._ifade_yeniden_yaz(vd, baglam, frozenset(), frozenset())
                if isinstance(nv, Dugum):
                    nv.modul_id = baglam["mod_id"]
                    nv.kaynak_id = baglam["kaynak_id"]
                yeni_v[p] = nv
            fn.varsayilanlar = yeni_v
        param_set = frozenset(fn.parametreler) | (frozenset(("bu", "kendisi")) if metot_mu else frozenset())
        fn_baglam = dict(baglam)
        fn_baglam["ic_islev"] = True
        fn_baglam["param_set"] = param_set
        fn.govde, _ty, _by = self._deyimleri_yeniden_yaz(fn.govde, fn_baglam, param_set, param_set)

    def _kalip_yeniden_yaz(self, kal, baglam):
        kal.gorunen_ad = getattr(kal, "gorunen_ad", None) or kal.ad
        kal.modul_id = baglam["mod_id"]
        kal.kaynak_id = baglam["kaynak_id"]
        if baglam["onek"]:
            kal.ad = baglam["onek"] + kal.ad
        alan_ic = frozenset(("bu", "kendisi"))
        for stmt in kal.alanlar:
            if isinstance(stmt, AtamaDugumu) and stmt.islec == "=" and isinstance(stmt.hedef, DegiskenDugumu):
                stmt.deger = self._ifade_yeniden_yaz(stmt.deger, baglam, alan_ic, alan_ic)
                alan_ic = alan_ic | {stmt.hedef.ad}
            elif isinstance(stmt, DegiskenTanimDugumu):
                if stmt.deger is not None:
                    stmt.deger = self._ifade_yeniden_yaz(stmt.deger, baglam, alan_ic, alan_ic)
                alan_ic = alan_ic | {stmt.ad}
        for m in kal.metotlar:
            self._islev_yeniden_yaz(m, baglam, metot_mu=True)

    def _dosya_genislet(self, deyimler, dosya_adi, mod_id, kaynak_id, onek, aktif_yigin):
        """Tek bir dosyayı (ana program veya yüklenen modül) özyinelemeli olarak genişletir."""
        self._yasak_kullan_denetle(deyimler)

        # 1. Dosyanın kendi üst düzey tanım ve değişken adları
        kendi_isl_dugum = {}
        kendi_kal_dugum = {}
        for d in deyimler:
            if isinstance(d, IslevTanimDugumu):
                if d.ad in kendi_isl_dugum:
                    raise TurCikarimHatasi(
                        f"'{d.ad}' işlevi birden fazla kez tanımlanamaz (derlemede desteklenmiyor)",
                        satir=d.satir, sutun=d.sutun,
                    )
                kendi_isl_dugum[d.ad] = d
            elif isinstance(d, KalipTanimDugumu):
                if d.ad in kendi_kal_dugum or d.ad in kendi_isl_dugum:
                    raise TurCikarimHatasi(
                        f"'{d.ad}' adı birden fazla kez tanımlanamaz",
                        satir=d.satir, sutun=d.sutun,
                    )
                kendi_kal_dugum[d.ad] = d

        kendi_deg = set(self._atanan_adlari_topla(deyimler))
        for ad in sorted(set(kendi_kal_dugum) & kendi_deg):
            raise TurCikarimHatasi(
                f"'{ad}' hem kalıp hem değişken olarak kullanılamaz",
                satir=kendi_kal_dugum[ad].satir,
            )
        for ad in sorted(set(kendi_isl_dugum) & kendi_deg):
            raise TurCikarimHatasi(
                f"'{ad}' hem işlev hem değişken olarak kullanılamaz (derlemede desteklenmiyor)",
                satir=kendi_isl_dugum[ad].satir,
            )

        kendi_isl_harita = {ad: onek + ad for ad in kendi_isl_dugum}
        kendi_kal_harita = {ad: onek + ad for ad in kendi_kal_dugum}

        hoisted_tanimlar = []
        tum_moduller = {}         # ad -> ModulBilgisi
        tum_ciplak = {}           # ad -> ("islev" | "kalip", gercek_ad, dugum, kaynak_mb)
        tum_kosullu_ciplak = set()
        once_calisan = [False]

        def kullan_genislet(kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod):
            if not isinstance(kd.hedef, MetinDugumu):
                raise TurCikarimHatasi(
                    "dinamik adla 'kullan' derlemede desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            hedef_str = str(kd.hedef.deger).strip()
            if hedef_str in ("cizim", "çizim"):
                raise TurCikarimHatasi(
                    "arı çizim modülü derlemede desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            bulunan_yol = self._modul_yolu_coz(hedef_str, dosya_adi)
            if not bulunan_yol:
                return [
                    TuzakDugumu(
                        f"'{hedef_str}' kovanı (modülü) bulunamadı.",
                        ipucu=f"Aranan dosya: {hedef_str}.bal",
                        satir=kd.satir, sutun=kd.sutun,
                    )
                ]
            kanonik = os.path.realpath(bulunan_yol)
            if kanonik in aktif_yigin:
                raise TurCikarimHatasi(
                    "döngüsel 'kullan' derlemede desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )

            from petek.belirtec import SozcukCozumleyici, kip_belirle
            from petek.ayristirici import SozdizimCozumleyici

            try:
                with open(bulunan_yol, "r", encoding="utf-8") as fh:
                    ham_kaynak = fh.read()
            except (OSError, UnicodeDecodeError) as hata:
                # yorumlayıcıdaki gibi (calisma.kullan_modul_yukle) 'kullan' noktasında Türkçe tuzak
                from petek.hata import dosya_hatasi
                mesaj, ipucu = dosya_hatasi("kovanı (modülü) okunamadı", hedef_str, hata)
                return [TuzakDugumu(mesaj, ipucu=ipucu, satir=kd.satir, sutun=kd.sutun)]
            alt_coz = SozcukCozumleyici(ham_kaynak, dosya_adi=bulunan_yol)
            norm_kaynak = alt_coz.kaynak_kod
            kip, _kip_satir = kip_belirle(norm_kaynak)
            if kip == "sistem":
                raise TurCikarimHatasi(
                    "sistem kipi modülü eğitim derlemesinde desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            alt_bel = alt_coz.belirtecleri_al()
            alt_ayr = SozdizimCozumleyici(alt_bel, dosya_adi=bulunan_yol, kaynak_kod=norm_kaynak)
            alt_ast = alt_ayr.ayristir()

            alt_kaynak_id = self._kaynak_kaydet(bulunan_yol, norm_kaynak)
            self.modul_sayac += 1
            alt_mod_id = self.modul_sayac
            alt_onek = f"__pmod_{alt_mod_id}__"
            kisa_ad = os.path.splitext(os.path.basename(bulunan_yol))[0]

            alt_tanimlar, alt_deyimler, alt_bilgi = self._dosya_genislet(
                alt_ast.deyimler, bulunan_yol, alt_mod_id, alt_kaynak_id, alt_onek, aktif_yigin | {kanonik}
            )
            hoisted_tanimlar.extend(alt_tanimlar)

            # Koşullu (dene içinde) ya da çalıştırılabilir deyimlerden sonra yüklenen modüller için hazır bayrağı
            if dene_icinde or once_calisan[0]:
                hazir_ad = f"{alt_onek}hazir"
                self.modul_hazir_bayraklari[alt_mod_id] = hazir_ad
                self.ic_modul_sembolleri.add(hazir_ad)
                alt_deyimler.append(
                    DegiskenTanimDugumu(
                        hazir_ad, MantikDugumu(True, satir=kd.satir, sutun=kd.sutun),
                        sabit=False, satir=kd.satir, sutun=kd.sutun,
                    )
                )

            blok = ModulBlokDugumu(alt_kaynak_id, alt_mod_id, alt_deyimler, satir=kd.satir, sutun=kd.sutun)
            cikti_deyimler = [blok]

            bag_ad = kd.takma_ad if kd.takma_ad else kisa_ad
            if kd.takma_ad is None:
                # Çıplak kullan: dışa aktarılan tüm üyeler doğrudan ana kapsama bağlanır (bag_ad hariç, o modül ad alanı olur)
                for u_ad, uye in alt_bilgi.uyeler.items():
                    if u_ad == bag_ad:
                        continue
                    u_tur = uye[0]
                    if u_tur in ("islev", "kalip"):
                        if (
                            u_ad in kendi_isl_dugum
                            or u_ad in kendi_kal_dugum
                            or u_ad in kendi_deg
                            or u_ad in tum_moduller
                            or u_ad in tum_ciplak
                        ):
                            raise TurCikarimHatasi(
                                f"'{u_ad}' adı hem modülden aktarılıyor hem başka bir tanımda kullanılıyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                            )
                        kayit = (u_tur, uye[1], uye[2], alt_bilgi)
                        aktif_cip[u_ad] = kayit
                        tum_ciplak[u_ad] = kayit
                    elif u_tur == "modul":
                        if (
                            u_ad in kendi_isl_dugum
                            or u_ad in kendi_kal_dugum
                            or u_ad in kendi_deg
                            or u_ad in tum_moduller
                            or u_ad in tum_ciplak
                        ):
                            raise TurCikarimHatasi(
                                f"'{u_ad}' modül adı başka bir tanımla çakışıyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                            )
                        aktif_mod[u_ad] = uye[1]
                        tum_moduller[u_ad] = uye[1]
                    elif u_tur == "degisken":
                        _k, _snap_ad, ic_ad = uye
                        if (
                            u_ad in kendi_isl_dugum
                            or u_ad in kendi_kal_dugum
                            or u_ad in tum_moduller
                            or u_ad in tum_ciplak
                        ):
                            raise TurCikarimHatasi(
                                f"'{u_ad}' değişkeni aynı adlı işlev, kalıp veya modülle çakışıyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                            )
                        kendi_deg.add(u_ad)
                        hedef_ad = onek + u_ad
                        if onek:
                            self.ic_modul_sembolleri.add(hedef_ad)
                            self.degisken_gorunen_adlari[hedef_ad] = u_ad
                        cikti_deyimler.append(
                            DegiskenTanimDugumu(
                                hedef_ad,
                                DegiskenDugumu(ic_ad, satir=kd.satir, sutun=kd.sutun),
                                sabit=False, satir=kd.satir, sutun=kd.sutun,
                            )
                        )
                    elif u_tur == "kosullu_degisken":
                        aktif_kcip.add(u_ad)
                        tum_kosullu_ciplak.add(u_ad)

            # Modül ad alanı bağlama ('takma_ad' ya da çıplak kullanımda 'kisa_ad')
            if bag_ad in tum_moduller:
                raise TurCikarimHatasi(
                    f"'{bag_ad}' modül adı birden fazla kez bağlanamaz (derlemede desteklenmiyor)",
                    satir=kd.satir, sutun=kd.sutun,
                )
            if (
                bag_ad in kendi_isl_dugum
                or bag_ad in kendi_kal_dugum
                or bag_ad in kendi_deg
                or bag_ad in tum_ciplak
            ):
                raise TurCikarimHatasi(
                    f"'{bag_ad}' adı hem modül hem değişken, işlev veya kalıp olarak kullanılamaz (derlemede desteklenmiyor)",
                    satir=kd.satir, sutun=kd.sutun,
                )
            aktif_mod[bag_ad] = alt_bilgi
            tum_moduller[bag_ad] = alt_bilgi
            guvenli_mod.add(alt_mod_id)
            for _u_ad, uye in alt_bilgi.uyeler.items():
                if uye[0] == "degisken":
                    self.degisken_gorunen_adlari[uye[1]] = bag_ad
            return cikti_deyimler

        # 2. Üst düzey (ve üst düzey dene) deyimlerini sırayla genişlet ve yeniden yaz
        def ust_blok_genislet(liste, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod):
            cikti = []
            for d in liste or ():
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, OrneklerDugumu)):
                    continue
                if isinstance(d, KullanDugumu):
                    cikti.extend(kullan_genislet(d, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod))
                    once_calisan[0] = True
                    continue
                if isinstance(d, DeneDugumu):
                    d_mod = dict(aktif_mod)
                    d_cip = dict(aktif_cip)
                    d_kcip = set(aktif_kcip)
                    d_guv = set(guvenli_mod)
                    d.dene_govde = ust_blok_genislet(d.dene_govde, True, d_mod, d_cip, d_kcip, d_guv)

                    # dene içinde yüklenen modüller yakala'da ve sonrasında hazir kontrolüyle görülebilir
                    y_mod = dict(aktif_mod)
                    y_mod.update(d_mod)
                    y_cip = dict(aktif_cip)
                    y_cip.update(d_cip)
                    y_kcip = aktif_kcip | d_kcip
                    y_guv = set(guvenli_mod)
                    baglam_h = {
                        "mod_id": mod_id, "kaynak_id": kaynak_id, "onek": onek,
                        "moduller": y_mod, "ciplak": y_cip, "kosullu_ciplak": y_kcip,
                        "kendi_deg": kendi_deg, "kendi_isl": kendi_isl_harita, "kendi_kal": kendi_kal_harita,
                        "guvenli_mod": y_guv, "ic_islev": False, "param_set": frozenset(),
                    }
                    d.hata_degiskeni = self._hedef_ad_yeniden_yaz(d.hata_degiskeni, d, baglam_h, frozenset(), frozenset())
                    d.yakala_govde = ust_blok_genislet(d.yakala_govde, True, y_mod, y_cip, y_kcip, y_guv)

                    aktif_mod.update(d_mod)
                    aktif_mod.update(y_mod)
                    aktif_cip.update(d_cip)
                    aktif_cip.update(y_cip)
                    aktif_kcip.update(d_kcip | y_kcip)
                    cikti.append(d)
                    once_calisan[0] = True
                    continue

                once_calisan[0] = True
                baglam_s = {
                    "mod_id": mod_id, "kaynak_id": kaynak_id, "onek": onek,
                    "moduller": aktif_mod, "ciplak": aktif_cip, "kosullu_ciplak": aktif_kcip,
                    "kendi_deg": kendi_deg, "kendi_isl": kendi_isl_harita, "kendi_kal": kendi_kal_harita,
                    "guvenli_mod": guvenli_mod, "ic_islev": False, "param_set": frozenset(),
                }
                yeni_s, _ty, _by = self._deyimleri_yeniden_yaz([d], baglam_s, frozenset(), frozenset())
                cikti.extend(yeni_s)
            return cikti

        calisan_deyimler = ust_blok_genislet(deyimler, False, {}, {}, set(), set())

        # 3. Dosyanın kendi üst düzey işlev ve kalıplarını dosya geneli modül bağlamıyla yeniden yaz
        fn_guvenli_mod = {mb.mod_id for mb in tum_moduller.values() if mb.mod_id not in self.modul_hazir_bayraklari}
        baglam_tanim = {
            "mod_id": mod_id, "kaynak_id": kaynak_id, "onek": onek,
            "moduller": tum_moduller, "ciplak": tum_ciplak, "kosullu_ciplak": tum_kosullu_ciplak,
            "kendi_deg": kendi_deg, "kendi_isl": kendi_isl_harita, "kendi_kal": kendi_kal_harita,
            "guvenli_mod": fn_guvenli_mod, "ic_islev": False, "param_set": frozenset(),
        }
        kendi_tanimlar = []
        for fn in kendi_isl_dugum.values():
            self._islev_yeniden_yaz(fn, baglam_tanim, metot_mu=False)
            if onek:
                self.ic_modul_sembolleri.add(fn.ad)
            kendi_tanimlar.append(fn)
        for kal in kendi_kal_dugum.values():
            self._kalip_yeniden_yaz(kal, baglam_tanim)
            if onek:
                self.ic_modul_sembolleri.add(kal.ad)
            kendi_tanimlar.append(kal)

        # 4. Bu dosya bir modülse anlık görüntü (snapshot) değişkenlerini ve ModulBilgisi'ni üret
        bilgi = None
        if mod_id != 0:
            kisa_ad = os.path.splitext(os.path.basename(dosya_adi))[0]
            bilgi = ModulBilgisi(mod_id, kaynak_id, kisa_ad, dosya_adi, onek)
            kesin_atanan = self._basit_kesin_atanan(calisan_deyimler)
            for v in sorted(kendi_deg):
                ic_ad = onek + v
                self.ic_modul_sembolleri.add(ic_ad)
                self.degisken_gorunen_adlari[ic_ad] = v
                if ic_ad in kesin_atanan:
                    snap_ad = f"{onek}snap_{v}"
                    self.ic_modul_sembolleri.add(snap_ad)
                    calisan_deyimler.append(
                        DegiskenTanimDugumu(
                            snap_ad, DegiskenDugumu(ic_ad, satir=0, sutun=0),
                            sabit=False, satir=0, sutun=0,
                        )
                    )
                    bilgi.uyeler[v] = ("degisken", snap_ad, ic_ad)
                else:
                    bilgi.uyeler[v] = ("kosullu_degisken", ic_ad)
            for orijinal_ad, fn in kendi_isl_dugum.items():
                bilgi.uyeler[orijinal_ad] = ("islev", fn.ad, fn)
            for orijinal_ad, kal in kendi_kal_dugum.items():
                bilgi.uyeler[orijinal_ad] = ("kalip", kal.ad, kal)
            for orijinal_ad, (u_tur, g_ad, dug, _kmb) in tum_ciplak.items():
                if orijinal_ad not in bilgi.uyeler:
                    bilgi.uyeler[orijinal_ad] = (u_tur, g_ad, dug)
            for m_ad, alt_b in tum_moduller.items():
                bilgi.uyeler[m_ad] = ("modul", alt_b)

        # 5. Kapsam yalıtımı, UFCS ve öneri tablolarını kaydet
        kendi_kuresel_kume = {onek + v for v in kendi_deg}
        for mb in tum_moduller.values():
            kendi_kuresel_kume.update(self._modul_tum_snapleri(mb))
        self.modul_adlari_haritasi[mod_id] = kendi_kuresel_kume

        ufcs_h = {}
        if mod_id != 0:
            for ad in kendi_isl_dugum:
                ufcs_h[ad] = onek + ad
            for ad in kendi_deg:
                ufcs_h[ad] = onek + ad
        for ad, (u_tur, g_ad, _dug, _kmb) in tum_ciplak.items():
            if u_tur == "islev" and ad not in ufcs_h:
                ufcs_h[ad] = g_ad
        self.modul_ufcs_haritasi[mod_id] = ufcs_h

        self.modul_aday_gorunen[mod_id] = (
            set(kendi_deg)
            | set(kendi_isl_dugum)
            | set(kendi_kal_dugum)
            | set(tum_moduller)
            | set(tum_ciplak)
        )
        self.modul_kullan_adlari[mod_id] = set(tum_moduller) | set(tum_ciplak)

        return hoisted_tanimlar + kendi_tanimlar, calisan_deyimler, bilgi

    def _modulleri_genislet(self):
        """Ana programdaki üst düzey (ve üst düzey dene içindeki) 'kullan' deyimlerini genişletir."""
        if not isinstance(self.ast, ProgramDugumu):
            return
        self._yasak_kullan_denetle(self.ast.deyimler)
        if not self._ust_duzey_kullan_var_mi(self.ast.deyimler):
            return
        aktif_yigin = set()
        if self.dosya_adi and os.path.exists(self.dosya_adi):
            aktif_yigin.add(os.path.realpath(self.dosya_adi))
        tanimlar, calisan_deyimler, _bilgi = self._dosya_genislet(
            self.ast.deyimler, self.dosya_adi, mod_id=0, kaynak_id=0, onek="", aktif_yigin=aktif_yigin
        )
        self.ast.deyimler = tanimlar + calisan_deyimler

    def cikar(self):
        """
        Tür çıkarımını yürütür:
        0. Üst düzey 'kullan' modülleri genişletilir ve bağlanır.
        1. Desteklenmeyen yapılar reddedilir; işlev/kalıp tanımları ve modül adları toplanır.
        2. Ana program (ve çağrılan işlev/metot örnekleri) hiçbir tür değişmeyene dek yeniden analiz edilir.
        3. Kesin tur: hatalar yükseltilir, notlar son türlerle yazılır.
        4. Kullanılmayan işlev örnekleri atılır; bilinmeyen türler tam sayılır.
        """
        self._modulleri_genislet()
        yakala_degiskenlerini_yerellestir(self.ast, self.degisken_gorunen_adlari)
        self.dongu_ic_adlari = dongu_degiskenlerini_ayir(self.ast, self.degisken_gorunen_adlari, self.modul_kullan_adlari)
        yeni_sozdizimini_indirge(self.ast)
        desteklenmeyen_yapilari_denetle(self.ast)
        tanimdan_once_kullanimi_denetle(self.ast)

        for d in self.ast.deyimler:
            if isinstance(d, IslevTanimDugumu):
                if d.ad in self.islev_tanimlari:
                    raise TurCikarimHatasi(f"'{d.ad}' işlevi birden fazla kez tanımlanamaz (derlemede desteklenmiyor)", satir=d.satir)
                self.islev_tanimlari[d.ad] = d
        self._kaliplari_kaydet()
        self.modul_adlari = self._atanan_adlari_topla(self.ast.deyimler)
        cakisan = set(self.kalip_bilgileri) & self.modul_adlari
        if cakisan:
            ad = sorted(cakisan)[0]
            raise TurCikarimHatasi(f"'{ad}' hem kalıp hem değişken olarak kullanılamaz", satir=self.kalip_bilgileri[ad].dugum.satir)
        cakisan_islev = set(self.islev_tanimlari) & self.modul_adlari
        if cakisan_islev:
            ad = sorted(cakisan_islev)[0]
            raise TurCikarimHatasi(f"'{ad}' hem işlev hem değişken olarak kullanılamaz (derlemede desteklenmiyor)", satir=self.islev_tanimlari[ad].satir)

        # 1. aşama: türü bilinmeyen argümanlı çağrılar bekletilir (geçici örnek açılmaz).
        # 2. aşama: sabit noktada hâlâ bilinmeyen (yalnız boş listeden gelen) argümanlar tam sayılır.
        for asama in (False, True):
            self.bilinmeyen_tam = asama
            for _ in range(self.AZAMI_TUR):
                once = TurHucresi.degisim
                self._tur_calistir()
                if TurHucresi.degisim == once:
                    break
            else:
                raise TurCikarimHatasi("türler kararlı hale gelmedi (çok fazla tür genişlemesi)")

        self.kesin = True
        self.bekleyen_kesin = None
        once = TurHucresi.degisim
        self._tur_calistir()
        if self.bekleyen_kesin is not None:
            # Kesin turda başka hiçbir hata çıkmadı: türler tutarlı, bu satır yorumlayıcıda da hata verir
            raise self.bekleyen_kesin
        if TurHucresi.degisim != once:
            raise TurCikarimHatasi("türler kesin turda değişti (iç hata)")

        self.islev_ornekleri = {k: v for k, v in self.islev_ornekleri.items() if k in self.kullanilan_ornekler}
        self.kisa_ornekleri = {k: v for k, v in self.kisa_ornekleri.items() if k in self.kullanilan_kisa_ornekleri}
        self._sonlandir()
        self._atama_analizi()
        return self

    def _tur_calistir(self):
        self.tur_no += 1
        self.hatalar = []
        self.kullanilan_ornekler = set()
        self.kullanilan_kisa_ornekleri = set()
        self.kullanilan_kaliplar = set()
        self.aktif_islev_ornegi = None
        self.aktif_kisa_ornegi = None
        self.aktif_modul_id = 0
        self.ic_kapsamlar = []
        self._kalip_alan_varsayilanlarini_analiz_et()
        self._govde_analiz_et([d for d in self.ast.deyimler if not isinstance(d, (IslevTanimDugumu, KalipTanimDugumu))])
        self._islev_kaynaklarini_analiz_et()

    def _islev_kaynaklarini_analiz_et(self):
        """Kullanılan tüm IslevImzaHucresi kaynaklarını (kısa işlevler ve değer olarak geçilen adlı işlevler) analiz eder."""
        islenen = set()
        degisti = True
        while degisti:
            degisti = False
            kokler = []
            gorulen = set()
            for anahtar, h in list(self.islev_hucreleri.items()):
                # Yalnız bu turda ulaşılan kısa işlevlerin / ana program ya da kullanılan işlev bağlamlarının hücreleri
                k = h.kok()
                if id(k) not in gorulen:
                    gorulen.add(id(k))
                    kokler.append(k)
            for k in kokler:
                # Kökün canlı bir kaynağı var mı?
                canli = [
                    kyn for kyn in k.kaynaklar
                    if kyn[0] in ("adli", "bagli_metot") or any(ko is kyn[1] for ka, ko in self.kisa_ornekleri.items() if ka in self.kullanilan_kisa_ornekleri)
                ]
                if not canli:
                    continue
                p_turler = [ph.coz() for ph in k.param_hucreleri]
                if any(self._bilinmiyor_mu(t) for t in p_turler):
                    if not self.bilinmeyen_tam:
                        continue
                    for ph in k.param_hucreleri:
                        if self._bilinmiyor_mu(ph.coz()):
                            ph.genislet(TamTur())
                    p_turler = [ph.coz() for ph in k.param_hucreleri]
                for kyn in canli:
                    islem_anahtari = (id(k), kyn)
                    if islem_anahtari in islenen:
                        continue
                    islenen.add(islem_anahtari)
                    degisti = True
                    tur_k, nesne = kyn
                    if tur_k == "adli":
                        if self.kesin:
                            ornek = self._ornek_al(nesne, p_turler, nesne)
                            k.donus_hucresi.genislet(ornek.donus_turu, nesne)
                        else:
                            try:
                                ornek = self._ornek_al(nesne, p_turler, nesne)
                                k.donus_hucresi.genislet(ornek.donus_turu, nesne)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)
                    elif tur_k == "bagli_metot":
                        kb_bm, fn_bm = nesne
                        if self.kesin:
                            ornek = self._metot_ornek_al(kb_bm, fn_bm, p_turler, fn_bm, kurucu_mu=False)
                            k.donus_hucresi.genislet(ornek.donus_turu, fn_bm)
                        else:
                            try:
                                ornek = self._metot_ornek_al(kb_bm, fn_bm, p_turler, fn_bm, kurucu_mu=False)
                                k.donus_hucresi.genislet(ornek.donus_turu, fn_bm)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)
                    elif tur_k == "kisa":
                        if self.kesin:
                            self._kisa_islev_analiz_et(nesne, p_turler)
                            k.donus_hucresi.genislet(nesne.donus_turu, nesne.dugum)
                        else:
                            try:
                                self._kisa_islev_analiz_et(nesne, p_turler)
                                k.donus_hucresi.genislet(nesne.donus_turu, nesne.dugum)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)

    def _kisa_islev_analiz_et(self, kisa_ornegi, param_turleri):
        if kisa_ornegi.cozuluyor or kisa_ornegi.analiz_turu == self.tur_no:
            return
        kisa_ornegi.analiz_turu = self.tur_no
        eski_islev = self.aktif_islev_ornegi
        eski_kisa = self.aktif_kisa_ornegi
        eski_ic = self.ic_kapsamlar
        eski_mod = self.aktif_modul_id
        eski_dt = self._aktif_dondur_turleri
        kisa_ornegi.cozuluyor = True
        kisa_ornegi.param_turleri = tuple(param_turleri)
        self.aktif_islev_ornegi = self._dis_islev_ornegi(kisa_ornegi)
        self.aktif_kisa_ornegi = kisa_ornegi
        self.aktif_modul_id = getattr(kisa_ornegi.dugum, "modul_id", 0)
        kisa_dt = []
        self._aktif_dondur_turleri = kisa_dt
        # Dış iç çerçevelerin güncel türlerini + kendi parametrelerini kapsam yığınına koy
        kendi_paramlar = dict(zip(kisa_ornegi.dugum.parametreler, param_turleri))
        self.ic_kapsamlar = list(kisa_ornegi.dis_ic_cerceveler) + [(kisa_ornegi, kendi_paramlar)]
        try:
            donus = self._ifade_analiz_et(kisa_ornegi.dugum.govde)
            for dt, _s in kisa_dt:
                donus = dt if donus is None else tur_birlestir(donus, dt, dugum=kisa_ornegi.dugum)
            if donus is not None:
                if not ayni_tur(kisa_ornegi.donus_turu, donus):
                    kisa_ornegi.donus_turu = donus
                    TurHucresi.degisim += 1
        finally:
            kisa_ornegi.cozuluyor = False
            self.aktif_islev_ornegi = eski_islev
            self.aktif_kisa_ornegi = eski_kisa
            self.ic_kapsamlar = eski_ic
            self.aktif_modul_id = eski_mod
            self._aktif_dondur_turleri = eski_dt

    def _sonlandir(self):
        """Hiç belirlenemeyen (yalnız boş listeden gelen) türler tam sayılır; adlı işlev trampoline'ları toplanır."""
        for tablo in [self.global_turler] + [o.yerel_turler for o in self.islev_ornekleri.values()] + [kb.alan_turleri for kb in self.kalip_bilgileri.values()]:
            for ad, tur in list(tablo.items()):
                if isinstance(tur, BosTur):
                    tablo[ad] = TamTur()
        for o in self.islev_ornekleri.values():
            if isinstance(o.donus_turu, BosTur):
                o.donus_hucresi.genislet(TamTur())
        # Kullanılan adlı işlev ve bağlı metot referanslarını (trampoline üretimi için) kesinleştir
        self.adli_islev_referanslari = {}
        self.bagli_metot_referanslari = {}
        gorulen_kok = set()
        for h in self.islev_hucreleri.values():
            k = h.kok()
            if id(k) in gorulen_kok:
                continue
            gorulen_kok.add(id(k))
            for tur_k, nesne in k.kaynaklar:
                if tur_k == "adli":
                    p_turler = tuple(TamTur() if self._bilinmiyor_mu(ph.coz()) else ph.coz() for ph in k.param_hucreleri)
                    etiketler = tuple(t.etiket() for t in p_turler)
                    ornek = self.islev_ornekleri.get((nesne.ad, etiketler))
                    if ornek is not None:
                        it = IslevTur(k)
                        self.adli_islev_referanslari[(nesne.ad, it.etiket())] = (nesne, ornek, it)
                elif tur_k == "bagli_metot":
                    kb_bm, fn_bm = nesne
                    p_turler = tuple(TamTur() if self._bilinmiyor_mu(ph.coz()) else ph.coz() for ph in k.param_hucreleri)
                    tam_etiketler = (KalipTur(kb_bm.ad, kb_bm).etiket(),) + tuple(t.etiket() for t in p_turler)
                    ornek = self.islev_ornekleri.get((f"{kb_bm.ad}.{fn_bm.ad}", tam_etiketler))
                    if ornek is not None:
                        it = IslevTur(k)
                        self.bagli_metot_referanslari[(kb_bm.ad, fn_bm.ad, it.etiket())] = (kb_bm, fn_bm, ornek, it)

    def _govde_analiz_et(self, deyimler, dondur_turleri=None):
        for d in deyimler or ():
            if self.kesin:
                self._deyim_analiz_et(d, dondur_turleri)
            else:
                try:
                    self._deyim_analiz_et(d, dondur_turleri)
                except TurCikarimHatasi as h:
                    self.hatalar.append(h)

    def _ornek_al(self, fn, arg_turleri, dugum):
        etiketler = tuple(self._ornek_etiket_anahtari(t) for t in arg_turleri)
        anahtar = (fn.ad, etiketler)
        ornek = self.islev_ornekleri.get(anahtar)
        if ornek is None:
            ornek = IslevOrnegi(fn, arg_turleri, anahtar)
            self.islev_ornekleri[anahtar] = ornek
            TurHucresi.degisim += 1
        else:
            # Aynı örneği kullanan bütün çağrılarda liste/sözlük/işlev argümanı parametreyle aynı hücreyi paylaşır
            for p, a in zip(fn.parametreler, arg_turleri):
                if isinstance(belkisiz(a), (ListeTur, SozlukTur, IslevTur)):
                    self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, p, a, dugum.satir, dugum)
        self.kullanilan_ornekler.add(anahtar)
        self._islev_ornegi_analiz_et(ornek)
        return ornek

    def _islev_ornegi_analiz_et(self, ornek):
        """Bir işlev örneğinin gövdesini analiz eder (her turda bir kez; özyinelemede o anki dönüş türüyle)."""
        if ornek.cozuluyor or ornek.analiz_turu == self.tur_no:
            return
        ornek.analiz_turu = self.tur_no
        eski_aktif = self.aktif_islev_ornegi
        eski_kisa = self.aktif_kisa_ornegi
        eski_ic = self.ic_kapsamlar
        eski_mod = self.aktif_modul_id
        self.aktif_islev_ornegi = ornek
        self.aktif_kisa_ornegi = None
        self.ic_kapsamlar = []
        self.aktif_modul_id = getattr(ornek.orijinal_dugum, "modul_id", 0)
        ornek.cozuluyor = True
        try:
            fn = ornek.orijinal_dugum
            ek_set = {ornek.ek_kendisi} if ornek.ek_kendisi else set()
            ornek.yerel_bildirimler = set(ornek.param_adlari) | ek_set | self._atanan_adlari_topla(fn.govde, yalniz_bildirim=True)
            for p, t in zip(ornek.param_adlari, ornek.param_turleri):
                self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, p, t, fn.satir, fn)
            if ornek.ek_kendisi and ornek.kalip_bilgisi is not None:
                self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, ornek.ek_kendisi, KalipTur(ornek.kalip_bilgisi.ad, ornek.kalip_bilgisi), fn.satir, fn)
            dondur_turleri = []
            eski_dt = self._aktif_dondur_turleri
            self._aktif_dondur_turleri = dondur_turleri
            try:
                self._govde_analiz_et(fn.govde, dondur_turleri)
            finally:
                self._aktif_dondur_turleri = eski_dt
            if ornek.kurucu_mu:
                ornek.donus_hucresi.genislet(BosDegerTur())
            else:
                if not _kesin_doner_mi(fn.govde, ornek.notlar):
                    dondur_turleri.append((BosDegerTur(), fn.satir))
                if not dondur_turleri:
                    ornek.donus_hucresi.genislet(BosDegerTur())
                else:
                    for t, _s in dondur_turleri:
                        ornek.donus_hucresi.genislet(t)
        finally:
            ornek.cozuluyor = False
            self.aktif_islev_ornegi = eski_aktif
            self.aktif_kisa_ornegi = eski_kisa
            self.ic_kapsamlar = eski_ic
            self.aktif_modul_id = eski_mod

    # ------------------------------------------------------------------
    # Deyimler
    # ------------------------------------------------------------------

    def _deyim_analiz_et(self, d, dondur_turleri=None):
        if d is None or isinstance(d, TuzakDugumu):
            return

        if isinstance(d, ModulBlokDugumu):
            eski_mod = self.aktif_modul_id
            self.aktif_modul_id = d.mod_id
            try:
                self._govde_analiz_et(d.govde, dondur_turleri)
            finally:
                self.aktif_modul_id = eski_mod
            return

        if isinstance(d, DegiskenTanimDugumu):
            deger_turu = self._ifade_analiz_et(d.deger) if d.deger is not None else BosDegerTur()
            bildirilen = ast_tur_coz(d.tur)
            if bildirilen is not None:
                deger_turu = tur_birlestir(bildirilen, deger_turu, dugum=d, degisken_adi=d.ad)
            self._deger_tasiyabilir_mi(deger_turu, d)
            self._degiskene_tur_ata(d.ad, deger_turu, d.satir, dugum=d)
            if d.sabit:
                if self.aktif_islev_ornegi is None:
                    self.global_sabitler.add(d.ad)
                else:
                    self.yerel_sabitler.setdefault(self.aktif_islev_ornegi.ad, set()).add(d.ad)
            return

        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                ad = d.hedef.ad
                if d.islec == "=":
                    deger_turu = self._ifade_analiz_et(d.deger)
                else:
                    mevcut = self._ifade_analiz_et(d.hedef)  # bileşik atamada hedef önce okunur
                    sag = self._ifade_analiz_et(d.deger)
                    deger_turu = self._iki_terimli_islem_turu(mevcut, d.islec[:-1], sag, d)
                    self._not(d, "bilesik_tur", deger_turu)
                self._deger_tasiyabilir_mi(deger_turu, d)
                self._degiskene_tur_ata(ad, deger_turu, d.satir, dugum=d)
                return
            if isinstance(d.hedef, IndeksErisimDugumu):
                hedef_turu = self._ifade_analiz_et(d.hedef.hedef)
                hedef_ic = belkisiz(hedef_turu)
                idx_turu = self._ifade_analiz_et(d.hedef.indeks)
                if isinstance(hedef_ic, KayitSozlukTur):
                    raise TurCikarimHatasi(
                        f"'{hedef_ic.ad}' sözlüğünde alan değiştirme derlemede desteklenmiyor",
                        satir=d.satir,
                    )
                if isinstance(hedef_ic, SozlukTur):
                    if not anahtar_olabilir_mi(idx_turu):
                        from petek.calisma import sira_ata
                        kesin = None if isinstance(hedef_turu, BelkiTur) else \
                            self._kesin_anahtar_hatasi(idx_turu, lambda k: sira_ata({}, k, 0), d)
                        if kesin is None or not self.kesin:
                            raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {idx_turu} türü kullanılamaz", satir=d.satir)
                        self._ifade_analiz_et(d.deger)
                        self._kesin_hatayi_beklet(kesin)
                        return
                    kok = hedef_ic.hucre.kok()
                    kok.anahtar_hucre.genislet(idx_turu, d)
                    sag = self._ifade_analiz_et(d.deger)
                    if d.islec == "=":
                        yeni = sag
                    else:
                        eski = hedef_ic.deger_turu
                        yeni = self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, d)
                        self._not(d, "bilesik_tur", yeni)
                    self._deger_tasiyabilir_mi(yeni, d)
                    kok.deger_hucre.genislet(yeni, d)
                    return
                self._tam_baglami(idx_turu, "Dizi sırası", d)
                if not self._bilinmiyor_mu(hedef_ic) and not isinstance(hedef_ic, ListeTur):
                    # Metin değişmez, sayıya sıra ile atanmaz: yorumlayıcıda da kesin hata (onun iletisiyle)
                    from petek.calisma import sira_ata
                    sonuc = _kesin_hata(lambda h, i: sira_ata(h, i, 0), _tur_temsilcileri(hedef_ic), [0])
                    if sonuc is not None:
                        kesin = TurCikarimHatasi(sonuc[0], satir=d.satir, sutun=d.sutun, ipucu=sonuc[1], kesin=True)
                        if not self.kesin:
                            raise kesin
                        self._ifade_analiz_et(d.deger)
                        self._kesin_hatayi_beklet(kesin)
                        return
                if isinstance(hedef_ic, MetinTur):
                    raise TurCikarimHatasi("metnin bir harfine atama yapılamaz (metinler değiştirilemez)", satir=d.satir)
                if not self._bilinmiyor_mu(hedef_ic) and not isinstance(hedef_ic, ListeTur):
                    raise TurCikarimHatasi(f"yalnızca liste ve sözlüklere sıra/anahtar ile atama yapılabilir, {hedef_turu} verildi", satir=d.satir)
                sag = self._ifade_analiz_et(d.deger)
                if d.islec == "=":
                    yeni = sag
                else:
                    eski = hedef_ic.eleman_turu if isinstance(hedef_ic, ListeTur) else BosTur()
                    yeni = self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, d)
                    self._not(d, "bilesik_tur", yeni)
                self._deger_tasiyabilir_mi(yeni, d)
                if isinstance(hedef_ic, ListeTur):
                    hedef_ic.hucre.genislet(yeni, d)
                return
            if isinstance(d.hedef, NitelikErisimDugumu):
                hedef_turu = self._ifade_analiz_et(d.hedef.hedef)
                hedef_ic = belkisiz(hedef_turu)
                if not isinstance(hedef_ic, KalipTur):
                    if self._bilinmiyor_mu(hedef_ic):
                        self._ifade_analiz_et(d.deger)
                        return
                    raise TurCikarimHatasi(f"nitelik ataması ('.{d.hedef.nitelik}') yalnızca kalıp nesnelerinde desteklenir, {hedef_turu} verildi", satir=d.satir)
                kb = self.kalip_bilgileri[hedef_ic.ad]
                alan = d.hedef.nitelik
                if alan not in kb.alan_turleri:
                    raise TurCikarimHatasi(f"'{kb.gorunen_ad}' kalıbında '{alan}' alanı kalıp gövdesinde ya da kurucuda tanımlı değil", satir=d.satir)
                sag = self._ifade_analiz_et(d.deger)
                if d.islec == "=":
                    yeni = sag
                else:
                    eski = kb.alan_turleri[alan]
                    yeni = self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, d)
                    self._not(d, "bilesik_tur", yeni)
                self._deger_tasiyabilir_mi(yeni, d)
                self._tabloya_isle(kb.alan_turleri, kb.alan_satirlari, alan, yeni, d.satir, d)
                return
            raise TurCikarimHatasi("bu atama biçimi derlemede henüz desteklenmiyor", satir=d.satir)

        if isinstance(d, EgerDugumu):
            self._kosul_analiz_et(d.kosul)
            self._govde_analiz_et(d.govde, dondur_turleri)
            for k, g in d.degilse_egerler:
                self._kosul_analiz_et(k)
                self._govde_analiz_et(g, dondur_turleri)
            self._govde_analiz_et(d.degilse_govde, dondur_turleri)
            return

        if isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
            self._kosul_analiz_et(d.kosul)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, KezTekrarlaDugumu):
            self._tam_baglami(self._ifade_analiz_et(d.adet), "Tekrar sayısı", d)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, SurekliTekrarlaDugumu):
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, IcinDugumu):
            self._tam_baglami(self._ifade_analiz_et(d.baslangic), "Döngü başlangıcı", d)
            self._tam_baglami(self._ifade_analiz_et(d.bitis), "Döngü bitişi", d)
            if d.adim is not None:
                self._tam_baglami(self._ifade_analiz_et(d.adim), "Döngü adımı", d)
            self._degiskene_tur_ata(d.degisken_adi, TamTur(), d.satir, dugum=d)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, HerDugumu):
            kol_turu = self._ifade_analiz_et(d.dizi_ifadesi)
            kol_ic = belkisiz(kol_turu)
            if isinstance(kol_ic, SozlukTur):
                if d.degisken_adi2:
                    self._degiskene_tur_ata(d.degisken_adi, kol_ic.anahtar_turu, d.satir, dugum=d)
                    self._degiskene_tur_ata(d.degisken_adi2, kol_ic.deger_turu, d.satir, dugum=d)
                else:
                    self._degiskene_tur_ata(d.degisken_adi, kol_ic.anahtar_turu, d.satir, dugum=d)
                self._govde_analiz_et(d.govde, dondur_turleri)
                return
            if isinstance(kol_ic, MetinTur):
                elem_tur = MetinTur()  # metin üzerinde harf harf yineleme
            elif isinstance(kol_ic, (ListeTur, KumeTur)):
                elem_tur = kol_ic.eleman_turu  # kümede ekleme sırasıyla, anlık görüntü üzerinde
            elif self._bilinmiyor_mu(kol_ic):
                elem_tur = BosTur()
            else:
                raise TurCikarimHatasi(f"döngü koleksiyonu bir liste, sözlük ya da metin olmalıdır, {kol_turu} verildi", satir=d.satir)
            if d.degisken_adi2:
                self._degiskene_tur_ata(d.degisken_adi, TamTur(), d.satir, dugum=d)
                self._degiskene_tur_ata(d.degisken_adi2, elem_tur, d.satir, dugum=d)
            else:
                self._degiskene_tur_ata(d.degisken_adi, elem_tur, d.satir, dugum=d)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, SecimDugumu):
            hedef_turu = self._ifade_analiz_et(d.hedef)
            for durum_val, durum_govde in d.durumlar:
                t = self._ifade_analiz_et(durum_val)
                self._esitlik_uyumu(hedef_turu, t, durum_val, ayrik_serbest=True)
                self._govde_analiz_et(durum_govde, dondur_turleri)
            self._govde_analiz_et(d.varsayilan, dondur_turleri)
            return

        if isinstance(d, DeneDugumu):
            self._govde_analiz_et(d.dene_govde, dondur_turleri)
            self._deyim_analiz_et(yakala_atamasi(d), dondur_turleri)
            self._govde_analiz_et(d.yakala_govde, dondur_turleri)
            return

        if isinstance(d, DondurDugumu):
            if self.aktif_islev_ornegi is None:
                raise TurCikarimHatasi("'döndür' yalnızca işlev içinde kullanılabilir", satir=d.satir)
            val_tur = self._ifade_analiz_et(d.deger) if d.deger is not None else BosDegerTur()
            if not self.aktif_islev_ornegi.kurucu_mu and dondur_turleri is not None:
                dondur_turleri.append((val_tur, d.satir))
            return

        if isinstance(d, (KirDugumu, DevamDugumu)):
            return

        if isinstance(d, IfadeDeyimiDugumu):
            self._ifade_analiz_et(d.ifade)
            return

        if isinstance(d, IslevTanimDugumu):
            raise TurCikarimHatasi("iç içe işlev tanımı derlemede henüz desteklenmiyor", satir=d.satir)

        raise TurCikarimHatasi(f"bu deyim derlemede henüz desteklenmiyor ({type(d).__name__})", satir=getattr(d, "satir", None))

    def _deger_tasiyabilir_mi(self, tur, dugum):
        """Artık 'boş' dahil bütün türler birinci sınıf değer olarak taşınabilir."""
        return

    def _kosul_analiz_et(self, e):
        """Koşul: her tür doğruluk değeriyle kullanılabilir (boş, 0, "", [] yanlış sayılır). Koşuldaki 've'/'veya'
        yalnız doğruluk değeri olarak kullanıldığından işlenenlerin türü farklı olabilir ("x ve y > 2")."""
        if isinstance(e, IkiTerimliIslemDugumu) and e.islec in ("ve", "veya"):
            self._kosul_analiz_et(e.sol)
            self._kosul_analiz_et(e.sag)
            self._not(e, "cikarilan_tur", MantikTur())
            self._not(e, "kosul_baglami", True)
            return MantikTur()
        t = self._ifade_analiz_et(e)
        self._deger_tasiyabilir_mi(t, e)
        return t

    def _esitlik_uyumu(self, sol, sag, dugum, ayrik_serbest=False):
        """'==' karşılaştırmasının derlenebilir olup olmadığı. ayrik_serbest: '==' / '!=' ve seçim; türleri kesin ayrık
        işlenenler ('1 == "a"') yorumlayıcıdaki gibi hata değil, her zaman yanlıştır (kod üretimi sabite indirger)."""
        if self._bilinmiyor_mu(sol) or self._bilinmiyor_mu(sag):
            return
        if isinstance(sol, BosDegerTur) or isinstance(sag, BosDegerTur):
            return
        sol_ic, sag_ic = belkisiz(sol), belkisiz(sag)
        if self._bilinmiyor_mu(sol_ic) or self._bilinmiyor_mu(sag_ic):
            return
        if isinstance(sol_ic, KESIRLI_SAYI_TURLERI) and isinstance(sag_ic, KESIRLI_SAYI_TURLERI):
            return
        if isinstance(sol_ic, DegerTur) or isinstance(sag_ic, DegerTur):
            diger = sag_ic if isinstance(sol_ic, DegerTur) else sol_ic
            if isinstance(diger, (DegerTur, TamTur, GercekTur, MetinTur)):
                return
            raise TurCikarimHatasi(f"CSV değeri ile {diger} derlemede karşılaştırılamaz", satir=getattr(dugum, "satir", None),
                                   ipucu="Değeri önce sayı(...) ya da metin(...) ile dönüştür.")
        if isinstance(sol_ic, MetinTur) and isinstance(sag_ic, MetinTur):
            return
        if isinstance(sol_ic, MantikTur) and isinstance(sag_ic, MantikTur):
            return
        if isinstance(sol_ic, ListeTur) and isinstance(sag_ic, ListeTur):
            self._esitlik_uyumu(sol_ic.eleman_turu, sag_ic.eleman_turu, dugum, ayrik_serbest)
            return
        if isinstance(sol_ic, KumeTur) and isinstance(sag_ic, KumeTur):
            tur_birlestir(sol_ic, sag_ic, dugum=dugum)
            return
        if isinstance(sol_ic, SozlukTur) and isinstance(sag_ic, SozlukTur):
            self._esitlik_uyumu(sol_ic.anahtar_turu, sag_ic.anahtar_turu, dugum)
            self._esitlik_uyumu(sol_ic.deger_turu, sag_ic.deger_turu, dugum, ayrik_serbest)
            return
        if isinstance(sol_ic, KayitSozlukTur) and isinstance(sag_ic, KayitSozlukTur):
            if sol_ic.ad == sag_ic.ad:
                return
            if ayrik_serbest:
                return
            raise TurCikarimHatasi(f"farklı türler karşılaştırılamaz: '{sol}' ve '{sag}'", satir=getattr(dugum, "satir", None))
        if isinstance(sol_ic, IslevTur) and isinstance(sag_ic, IslevTur):
            return
        if isinstance(sol_ic, KalipTur) and isinstance(sag_ic, KalipTur):
            return
        if ayrik_serbest and self._kesin_ayrik_mi(sol, sag):
            return
        raise TurCikarimHatasi(f"farklı türler karşılaştırılamaz: '{sol}' ve '{sag}'", satir=getattr(dugum, "satir", None))

    @staticmethod
    def _kesin_ayrik_mi(t1, t2):
        """İki türün çalışma anında hiçbir değer çifti için Python '==' ile eşit olamayacağı kesin mi?"""
        if isinstance(t1, BosTur) or isinstance(t2, BosTur):
            return False
        bos1 = isinstance(t1, (BosDegerTur, BelkiTur))
        bos2 = isinstance(t2, (BosDegerTur, BelkiTur))
        if bos1 and bos2:
            return False
        ic1, ic2 = belkisiz(t1), belkisiz(t2)
        if isinstance(ic1, BosTur) or isinstance(ic2, BosTur):
            return False
        if isinstance(ic1, DegerTur) or isinstance(ic2, DegerTur):
            return False  # değer boş, sayı ya da metin olabilir
        if isinstance(ic1, BosDegerTur) or isinstance(ic2, BosDegerTur):
            return True
        if (isinstance(ic1, MantikTur) and isinstance(ic2, KESIRLI_SAYI_TURLERI)) or (
            isinstance(ic2, MantikTur) and isinstance(ic1, KESIRLI_SAYI_TURLERI)
        ):
            return False

        def _aile(t):
            if isinstance(t, KESIRLI_SAYI_TURLERI):
                return "sayi"
            if isinstance(t, MetinTur):
                return "metin"
            if isinstance(t, MantikTur):
                return "mantik"
            if isinstance(t, ListeTur):
                return "liste"
            if isinstance(t, KumeTur):
                return "kume"
            if isinstance(t, (SozlukTur, KayitSozlukTur)):
                return "sozluk"
            if isinstance(t, KalipTur):
                return "kalip"
            if isinstance(t, IslevTur):
                return "islev"
            return None

        a1, a2 = _aile(ic1), _aile(ic2)
        return a1 is not None and a2 is not None and a1 != a2

    # ------------------------------------------------------------------
    # İfadeler
    # ------------------------------------------------------------------

    def _ifade_analiz_et(self, e):
        """İfade türünü çıkarır ve e.cikarilan_tur notuna kaydeder."""
        if e is None:
            return None
        tur = self._ifade_turu_hesapla(e)
        self._not(e, "cikarilan_tur", tur)
        return tur

    def _ifade_turu_hesapla(self, e):
        if isinstance(e, SayiDugumu):
            if isinstance(e.deger, bool):
                return MantikTur()
            if isinstance(e.deger, int):
                return TamTur()
            if isinstance(e.deger, float):
                return GercekTur()
            if isinstance(e.deger, Decimal):
                # Sözcük çözümleyici tam sayıyı int verir; Decimal sabit (2.0, 1e3, 1e0) yorumlayıcıda ondalıktır.
                return GercekTur()
            raise TurCikarimHatasi(f"tanınmayan sayı değeri: {e.deger!r}", satir=e.satir)

        if isinstance(e, MetinDugumu):
            return MetinTur()

        if isinstance(e, MantikDugumu):
            return MantikTur()

        if isinstance(e, BosDugumu):
            return BosDegerTur()

        if isinstance(e, TuzakDugumu):
            return BosTur()

        if isinstance(e, YoksaDugumu):
            sol_t = self._ifade_analiz_et(e.sol)
            sag_t = self._ifade_analiz_et(e.sag)
            if isinstance(sol_t, (BosDegerTur, BosTur)):
                return sag_t
            if isinstance(sol_t, BelkiTur):
                return tur_birlestir(sol_t.ic_tur, sag_t, dugum=e)
            if isinstance(sol_t, DegerTur):
                return tur_birlestir(sol_t, sag_t, dugum=e)
            return sol_t

        if isinstance(e, KisaIslevDugumu):
            if e.varsayilanlar:
                raise TurCikarimHatasi("varsayılan değerli kısa işlev derlemede henüz desteklenmiyor", satir=e.satir)
            anahtar = (self._aktif_baglam_anahtari(), e)
            h = self.islev_hucreleri.get(anahtar)
            if h is None:
                h = IslevImzaHucresi(len(e.parametreler))
                self.islev_hucreleri[anahtar] = h
                TurHucresi.degisim += 1
            ko = self.kisa_ornekleri.get(anahtar)
            ust = self.aktif_kisa_ornegi if self.aktif_kisa_ornegi is not None else self.aktif_islev_ornegi
            if ko is None:
                ko = KisaIslevOrnegi(self.kisa_sayac, e, h, ust, self.ic_kapsamlar)
                self.kisa_sayac += 1
                self.kisa_ornekleri[anahtar] = ko
                TurHucresi.degisim += 1
            else:
                ko.dis_ic_cerceveler = list(self.ic_kapsamlar)
            h.kaynak_ekle(("kisa", ko))
            self.kullanilan_kisa_ornekleri.add(anahtar)
            self._not(e, "kisa_ornegi", ko)
            return IslevTur(h)

        if isinstance(e, DegiskenDugumu):
            return self._degisken_turu_bul(e.ad, e)

        if isinstance(e, ListeDugumu):
            lst = self._yeni_liste(e)
            for el in e.elemanlar:
                t = self._ifade_analiz_et(el)
                self._deger_tasiyabilir_mi(t, el)
                try:
                    lst.hucre.genislet(t, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık liste türleri: {lst.eleman_turu} ve {t}", satir=e.satir)
            return lst

        if isinstance(e, SozlukDugumu):
            sz = self._yeni_sozluk(e)
            kok = sz.hucre.kok()
            for kd, vd in e.ciftler:
                kt = self._ifade_analiz_et(kd)
                if not anahtar_olabilir_mi(kt):
                    from petek.calisma import sira_ata
                    kesin = self._kesin_anahtar_hatasi(kt, lambda k: sira_ata({}, k, 0), e)
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {kt} türü kullanılamaz", satir=getattr(kd, "satir", e.satir))
                    self._ifade_analiz_et(vd)
                    self._kesin_hatayi_beklet(kesin)
                    continue
                try:
                    kok.anahtar_hucre.genislet(kt, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık sözlük anahtar türleri: {sz.anahtar_turu} ve {kt}", satir=e.satir)
                vt = self._ifade_analiz_et(vd)
                try:
                    kok.deger_hucre.genislet(vt, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık sözlük değer türleri: {sz.deger_turu} ve {vt}", satir=e.satir)
            return sz

        if isinstance(e, ListeUreticiDugumu):
            # [ifade her x için koleksiyon (eğer kosul)]
            kol_turu = self._ifade_analiz_et(e.koleksiyon)
            kol_ic = belkisiz(kol_turu)
            if isinstance(kol_ic, (ListeTur, KumeTur)):
                elem_turu = kol_ic.eleman_turu
            elif isinstance(kol_ic, SozlukTur):
                elem_turu = kol_ic.anahtar_turu
            elif isinstance(kol_ic, MetinTur):
                elem_turu = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                elem_turu = BosTur()
            else:
                raise TurCikarimHatasi(f"küme kurucunun kaynağı bir liste, sözlük ya da metin olmalıdır, {kol_turu} verildi", satir=e.satir)
            self.ic_kapsamlar.append((e, {e.degisken_adi: elem_turu}))
            try:
                if e.kosul is not None:
                    self._kosul_analiz_et(e.kosul)
                sonuc_elem_turu = self._ifade_analiz_et(e.ifade)
            finally:
                self.ic_kapsamlar.pop()
            self._deger_tasiyabilir_mi(sonuc_elem_turu, e)
            if getattr(e, "kume", False):
                return self._yeni_kume(e, sonuc_elem_turu)  # {ifade her x için ...}
            return self._yeni_liste(e, sonuc_elem_turu)

        if isinstance(e, SozlukUreticiDugumu):
            kol_turu = self._ifade_analiz_et(e.koleksiyon)
            kol_ic = belkisiz(kol_turu)
            if isinstance(kol_ic, (ListeTur, KumeTur)):
                elem_turu = kol_ic.eleman_turu
            elif isinstance(kol_ic, SozlukTur):
                elem_turu = kol_ic.anahtar_turu
            elif isinstance(kol_ic, MetinTur):
                elem_turu = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                elem_turu = BosTur()
            else:
                raise TurCikarimHatasi(f"sözlük kurucunun kaynağı bir liste, sözlük ya da metin olmalıdır, {kol_turu} verildi", satir=e.satir)
            sz = self._yeni_sozluk(e)
            kok = sz.hucre.kok()
            self.ic_kapsamlar.append((e, {e.degisken_adi: elem_turu}))
            try:
                if e.kosul is not None:
                    self._kosul_analiz_et(e.kosul)
                kt = self._ifade_analiz_et(e.anahtar)
                if not anahtar_olabilir_mi(kt):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {kt} türü kullanılamaz", satir=getattr(e.anahtar, "satir", e.satir))
                vt = self._ifade_analiz_et(e.deger)
                self._deger_tasiyabilir_mi(vt, e.deger)
            finally:
                self.ic_kapsamlar.pop()
            try:
                kok.anahtar_hucre.genislet(kt, e)
            except TurCikarimHatasi:
                raise TurCikarimHatasi(f"karışık sözlük anahtar türleri: {sz.anahtar_turu} ve {kt}", satir=e.satir)
            try:
                kok.deger_hucre.genislet(vt, e)
            except TurCikarimHatasi:
                raise TurCikarimHatasi(f"karışık sözlük değer türleri: {sz.deger_turu} ve {vt}", satir=e.satir)
            return sz

        if isinstance(e, KosulIfadesiDugumu):
            # ort >= 80 ise "başarılı" yoksa "çalışmalı"
            sonuc_turu = None
            for k, d in e.dallar:
                self._kosul_analiz_et(k)
                dt = self._ifade_analiz_et(d)
                self._deger_tasiyabilir_mi(dt, d)
                sonuc_turu = tur_birlestir(sonuc_turu, dt, dugum=e)
            vt = self._ifade_analiz_et(e.varsayilan)
            self._deger_tasiyabilir_mi(vt, e.varsayilan)
            return tur_birlestir(sonuc_turu, vt, dugum=e)

        if isinstance(e, BicimliMetinDugumu):
            for p in e.parcalar:
                if isinstance(p, Dugum):
                    t = self._ifade_analiz_et(p)
                    self._deger_tasiyabilir_mi(t, p)
            return MetinTur()

        if isinstance(e, IndeksErisimDugumu):
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            idx_turu = self._ifade_analiz_et(e.indeks)
            if isinstance(hedef_ic, KayitSozlukTur):
                if isinstance(e.indeks, MetinDugumu):
                    bul = hedef_ic.alan_bul(e.indeks.deger)
                    if bul is not None:
                        return bul[1]
                    self._not(e, "kayit_anahtar_yok", e.indeks.deger)
                    return BosTur()
                raise TurCikarimHatasi(
                    f"'{hedef_ic.ad}' sözlüğünde dinamik anahtar erişimi derlemede desteklenmiyor; sabit anahtar kullan",
                    satir=e.satir,
                )
            if isinstance(hedef_ic, SozlukTur):
                if not anahtar_olabilir_mi(idx_turu):
                    from petek.calisma import sira_al
                    kesin = None if isinstance(hedef_turu, BelkiTur) else \
                        self._kesin_anahtar_hatasi(idx_turu, lambda k: sira_al({"a": 1}, k), e)
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {idx_turu} türü kullanılamaz", satir=e.satir)
                    self._kesin_hatayi_beklet(kesin)
                    return hedef_ic.deger_turu
                hedef_ic.hucre.kok().anahtar_hucre.genislet(idx_turu, e)
                return hedef_ic.deger_turu
            self._tam_baglami(idx_turu, "Sıra", e)
            if isinstance(hedef_ic, ListeTur):
                return hedef_ic.eleman_turu
            if isinstance(hedef_ic, MetinTur):
                return MetinTur()
            if self._bilinmiyor_mu(hedef_ic):
                return BosTur()
            raise TurCikarimHatasi(f"sıra ile erişim yalnızca liste, sözlük ve metinlerde desteklenir, {hedef_turu} verildi", satir=e.satir)

        if isinstance(e, DilimDugumu):
            # calisma.dilim: 0'dan başlayan, iki ucu dahil; sonuç yeni liste (taze hücre) ya da metin. Sınırların
            # türü çalışma anında yorumlayıcının iletisiyle denetlenir (boş sınır verilmemiş sayılır).
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            for x in (e.baslangic, e.bitis, e.adim):
                if x is not None:
                    self._ifade_analiz_et(x)
            if isinstance(hedef_ic, ListeTur):
                return self._yeni_liste(e, hedef_ic.eleman_turu)
            if isinstance(hedef_ic, MetinTur):
                return MetinTur()
            if self._bilinmiyor_mu(hedef_ic):
                return self._yeni_liste(e)
            raise TurCikarimHatasi(f"dilimleme derlemede yalnızca liste ve metinlerle desteklenir, {hedef_turu} verildi", satir=e.satir)

        if isinstance(e, IcindeDugumu):
            elem_t = self._ifade_analiz_et(e.eleman)
            kol_t = self._ifade_analiz_et(e.koleksiyon)
            kol_ic = belkisiz(kol_t)
            if isinstance(kol_ic, MetinTur):
                elem_ic = belkisiz(elem_t)
                if not (self._bilinmiyor_mu(elem_ic) or isinstance(elem_ic, (MetinTur, BosDegerTur))):
                    raise TurCikarimHatasi(f"metnin içinde yalnızca metin aranabilir, {elem_t} verildi", satir=e.satir)
            elif isinstance(kol_ic, ListeTur):
                self._esitlik_uyumu(elem_t, kol_ic.eleman_turu, e)
            elif isinstance(kol_ic, SozlukTur):
                if not anahtar_olabilir_mi(elem_t):
                    from petek.calisma import icinde
                    kesin = None if isinstance(kol_t, BelkiTur) else \
                        self._kesin_anahtar_hatasi(elem_t, lambda k: icinde(k, {"a": 1}), e)
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {elem_t} türü aranamaz", satir=e.satir)
                    self._kesin_hatayi_beklet(kesin)
                    return MantikTur()
                self._esitlik_uyumu(elem_t, kol_ic.anahtar_turu, e)
            elif isinstance(kol_ic, KayitSozlukTur):
                if not anahtar_olabilir_mi(elem_t):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {elem_t} türü aranamaz", satir=e.satir)
            elif isinstance(kol_ic, KumeTur):
                if not anahtar_olabilir_mi(elem_t):
                    from petek.calisma import icinde, Kume
                    kesin = None if isinstance(kol_t, BelkiTur) else \
                        self._kesin_anahtar_hatasi(elem_t, lambda k: icinde(k, Kume([1])), e)
                    if kesin is not None and self.kesin:
                        self._kesin_hatayi_beklet(kesin)
                        return MantikTur()
                    if kesin is not None:
                        raise kesin
                self._kume_elemani_denetle(elem_t, e)
                if not self._kesin_ayrik_mi(elem_t, kol_ic.eleman_turu):
                    kol_ic.hucre.genislet(elem_t, e)
            elif not self._bilinmiyor_mu(kol_ic):
                raise TurCikarimHatasi(f"'içinde' yalnızca liste, sözlük ve metinlerde desteklenir, {kol_t} verildi", satir=e.satir)
            return MantikTur()

        if isinstance(e, TekTerimliIslemDugumu):
            if e.islec in ("değil", "degil", "!"):
                self._kosul_analiz_et(e.ifade)  # işlenen yalnız doğruluk değeri olarak kullanılır
                return MantikTur()
            alt_tur = self._ifade_analiz_et(e.ifade)
            alt_ic = belkisiz(alt_tur)
            if e.islec in ("-", "+"):
                if isinstance(alt_ic, DegerTur):
                    return GercekTur()  # sayı değilse yorumlayıcının iletisiyle durur (calisma.tekli)
                if isinstance(alt_ic, KESIRLI_SAYI_TURLERI) or self._bilinmiyor_mu(alt_ic):
                    return alt_ic if not self._bilinmiyor_mu(alt_ic) else BosTur()
                raise TurCikarimHatasi(f"'{e.islec}' işlemi yalnızca sayılar için geçerlidir", satir=e.satir)
            raise TurCikarimHatasi(f"bilinmeyen tek terimli işleç: {e.islec}", satir=e.satir)

        if isinstance(e, IkiTerimliIslemDugumu):
            sol_tur = self._ifade_analiz_et(e.sol)
            sag_tur = self._ifade_analiz_et(e.sag)
            return self._iki_terimli_islem_turu(sol_tur, e.islec, sag_tur, e)

        if isinstance(e, IslevCagrisiDugumu):
            self._saf_yerlesik_cagrilari.pop(id(e), None)
            try:
                return self._islev_cagrisi_analiz_et(e)
            except TurCikarimHatasi as h:
                kesin = None if (h.kesin or not self.kesin) else self._kesin_yerlesik_hatasi(e)
                if kesin is None:
                    raise
                self._kesin_hatayi_beklet(kesin)
                return None

        if isinstance(e, EngelliCagriDugumu):
            self._kosul_analiz_et(e.kosul)
            cagri_t = self._ifade_analiz_et(e.cagri)
            self._deger_tasiyabilir_mi(cagri_t, e.cagri)
            return belki_yap(cagri_t)

        if isinstance(e, AkisCagriDugumu):
            cagri = e.cagri
            if isinstance(cagri.hedef, NitelikErisimDugumu):
                v_ifade = cagri.hedef.hedef
                v_tur = self._ifade_analiz_et(v_ifade)
                sentetik = getattr(e, "_akis_sentetik", None)
                if sentetik is None:
                    gecici_v = OrtaklikGeciciDugumu(satir=v_ifade.satir, sutun=v_ifade.sutun)
                    yeni_hedef = NitelikErisimDugumu(gecici_v, cagri.hedef.nitelik, satir=cagri.hedef.satir, sutun=cagri.hedef.sutun)
                    sc = IslevCagrisiDugumu(yeni_hedef, list(cagri.argumanlar), satir=cagri.satir, sutun=cagri.sutun, tur_argumanlari=cagri.tur_argumanlari)
                    sentetik = (None, gecici_v, sc)
                    e._akis_sentetik = sentetik
                gecici_h, gecici_v, sc = sentetik
                self._not(gecici_v, "ortaklik_gecici_tur", v_tur)
                self._not(gecici_v, "cikarilan_tur", v_tur)
                self._ifade_analiz_et(sc)
                self._not(e, "akis_tuzak", False)
                self._not(e, "akis_v_ifade", v_ifade)
                self._not(e, "akis_h_ifade", None)
                self._not(e, "akis_gecici_v", gecici_v)
                self._not(e, "akis_gecici_h", None)
                self._not(e, "akis_sentetik_cagri", sc)
                return v_tur
            pos_idx = next((i for i, a in enumerate(cagri.argumanlar) if not isinstance(a, AdliArgumanDugumu)), None)
            if pos_idx is None:
                for a in cagri.argumanlar:
                    self._ifade_analiz_et(a.deger if isinstance(a, AdliArgumanDugumu) else a)
                self._not(e, "akis_tuzak", True)
                return BosTur()
            dinamik_h = not isinstance(cagri.hedef, DegiskenDugumu)
            h_tur = self._ifade_analiz_et(cagri.hedef) if dinamik_h else None
            v_ifade = cagri.argumanlar[pos_idx]
            v_tur = self._ifade_analiz_et(v_ifade)
            sentetik = getattr(e, "_akis_sentetik", None)
            if sentetik is None:
                gecici_h = OrtaklikGeciciDugumu(satir=cagri.hedef.satir, sutun=cagri.hedef.sutun) if dinamik_h else None
                gecici_v = OrtaklikGeciciDugumu(satir=v_ifade.satir, sutun=v_ifade.sutun)
                yeni_args = list(cagri.argumanlar)
                yeni_args[pos_idx] = gecici_v
                sc = IslevCagrisiDugumu(gecici_h if dinamik_h else cagri.hedef, yeni_args, satir=cagri.satir, sutun=cagri.sutun, tur_argumanlari=cagri.tur_argumanlari)
                sentetik = (gecici_h, gecici_v, sc)
                e._akis_sentetik = sentetik
            gecici_h, gecici_v, sc = sentetik
            if gecici_h is not None:
                self._not(gecici_h, "ortaklik_gecici_tur", h_tur)
                self._not(gecici_h, "cikarilan_tur", h_tur)
            self._not(gecici_v, "ortaklik_gecici_tur", v_tur)
            self._not(gecici_v, "cikarilan_tur", v_tur)
            self._ifade_analiz_et(sc)
            self._not(e, "akis_tuzak", False)
            self._not(e, "akis_v_ifade", v_ifade)
            self._not(e, "akis_h_ifade", cagri.hedef if dinamik_h else None)
            self._not(e, "akis_gecici_v", gecici_v)
            self._not(e, "akis_gecici_h", gecici_h)
            self._not(e, "akis_sentetik_cagri", sc)
            return v_tur

        if isinstance(e, ZincirCagriDugumu):
            cagri_t = self._ifade_analiz_et(e.cagri)
            self._deger_tasiyabilir_mi(cagri_t, e.cagri)
            if isinstance(cagri_t, BosTur):
                return BosTur()
            if isinstance(cagri_t, BosDegerTur):
                self._not(e, "zincir_kip", "daima_bos")
                self._not(e, "zincir_gecici", None)
                self._not(e, "zincir_cagri", None)
                return BosDegerTur()
            belki_mi = isinstance(cagri_t, BelkiTur)
            deger_mi = isinstance(cagri_t, DegerTur)
            ic_t = cagri_t.ic_tur if belki_mi else cagri_t
            sentetik = getattr(e, "_zincir_sentetik", None)
            if sentetik is None:
                gecici_s = OrtaklikGeciciDugumu(satir=e.cagri.satir, sutun=e.cagri.sutun)
                sc = IslevCagrisiDugumu(e.isleyici, [gecici_s], satir=e.satir, sutun=e.sutun)
                # Yorumlayıcı 'bir işlev değildir' hatasını işleyicinin konumunda verir (öteki hatalar zincirin konumunda)
                sc.zincir_isleyici_cagrisi = True
                sentetik = (gecici_s, sc)
                e._zincir_sentetik = sentetik
            gecici_s, sc = sentetik
            self._not(gecici_s, "ortaklik_gecici_tur", ic_t)
            self._not(gecici_s, "cikarilan_tur", ic_t)
            fn_ret = self._ifade_analiz_et(sc)
            self._deger_tasiyabilir_mi(fn_ret, sc)
            self._not(e, "zincir_kip", "belki" if belki_mi else ("deger" if deger_mi else "dolu"))
            self._not(e, "zincir_gecici", gecici_s)
            self._not(e, "zincir_cagri", sc)
            return belki_yap(fn_ret) if (belki_mi or deger_mi) else fn_ret

        if isinstance(e, OlmazsaDugumu):
            if e.kip == "dondur":
                if self.aktif_islev_ornegi is None and self.aktif_kisa_ornegi is None:
                    self._not(e, "olmazsa_ust_duzey_tuzak", True)
                    return BosTur()
                self._not(e, "olmazsa_ust_duzey_tuzak", False)
                sol_t = self._ifade_analiz_et(e.sol)
                self._deger_tasiyabilir_mi(sol_t, e.sol)
                if self.aktif_kisa_ornegi is not None:
                    if self._aktif_dondur_turleri is not None:
                        self._aktif_dondur_turleri.append((BosDegerTur(), e.satir))
                elif self.aktif_islev_ornegi is not None and not self.aktif_islev_ornegi.kurucu_mu:
                    if self._aktif_dondur_turleri is not None:
                        self._aktif_dondur_turleri.append((BosDegerTur(), e.satir))
                return sol_t
            sol_t = self._ifade_analiz_et(e.sol)
            self._deger_tasiyabilir_mi(sol_t, e.sol)
            if e.kip == "varsayilan":
                sag_t = self._ifade_analiz_et(e.sag)
                self._deger_tasiyabilir_mi(sag_t, e.sag)
                return tur_birlestir(sol_t, sag_t, dugum=e)
            if e.kip == "yakala":
                self.ic_kapsamlar.append((e, {e.hata_adi: MetinTur()}))
                try:
                    sag_t = self._ifade_analiz_et(e.sag)
                finally:
                    self.ic_kapsamlar.pop()
                self._deger_tasiyabilir_mi(sag_t, e.sag)
                return tur_birlestir(sol_t, sag_t, dugum=e)
            raise TurCikarimHatasi(f"desteklenmeyen 'olmazsa' kipi: {e.kip}", satir=e.satir)

        if isinstance(e, NitelikErisimDugumu):
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            if isinstance(hedef_ic, KalipTur):
                kb = self.kalip_bilgileri[hedef_ic.ad]
                if e.nitelik in kb.alan_turleri:
                    self._not(e, "nitelik_turu", "kalip_alan")
                    return kb.alan_turleri[e.nitelik]
                if e.nitelik in kb.metotlar:
                    self._not(e, "nitelik_turu", "bagli_metot")
                    return self._bagli_metot_turu_al(kb, kb.metotlar[e.nitelik], e)
                # Yorumlayıcıdaki gibi okunduğu anda çalışma hatası (ileti, öneri ve örnekteki adlar aynı)
                return self._nitelik_yok_notla(e, kb)
            if self._bilinmiyor_mu(hedef_ic):
                return BosTur()
            raise TurCikarimHatasi(f"nitelik erişimi ('.{e.nitelik}') derlemede henüz desteklenmiyor", satir=e.satir)

        if isinstance(e, KumeDugumu):
            km = self._yeni_kume(e)
            for el in e.elemanlar:
                t = self._ifade_analiz_et(el)
                if not anahtar_olabilir_mi(t):
                    from petek.calisma import Kume
                    kesin = self._kesin_anahtar_hatasi(t, lambda k: Kume([k]), e)
                    if kesin is not None and self.kesin:
                        self._kesin_hatayi_beklet(kesin)
                        continue
                    if kesin is not None:
                        raise kesin
                self._kume_elemani_denetle(t, el)
                try:
                    km.hucre.genislet(t, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık küme türleri: {km.eleman_turu} ve {t}", satir=e.satir)
            return km

        if isinstance(e, KumeListesiDugumu):
            kt = self._ifade_analiz_et(e.ifade)
            return ListeTur(kt.hucre) if isinstance(kt, KumeTur) else kt
        if isinstance(e, OrtaklikGeciciDugumu):
            return getattr(e, "ortaklik_gecici_tur", BosTur())
        raise TurCikarimHatasi(f"bu ifade derlemede henüz desteklenmiyor ({type(e).__name__})", satir=getattr(e, "satir", None))

    _KESIN_HATA_ISLECLERI = ("+", "-", "*", "/", "//", "%", "**", "<", "<=", ">", ">=")

    def _nitelik_yok_notla(self, e, kb):
        """Kalıpta olmayan ad okunuyor ya da çağrılıyor (e: NitelikErisimDugumu): yorumlayıcıda o an çalışma hatasıdır.
        Kurucuda sonradan eklenen alanı olmayan kalıpta ipucu sabittir; varsa C çalışma anı örnekteki alanlardan kurar."""
        self._not(e, "nitelik_turu", "nitelik_yok")
        self._not(e, "nitelik_yok_kalip", kb)
        if e.nitelik not in kb.eksik_adlari:
            kb.eksik_adlari.append(e.nitelik)
        return BosTur()

    def _kesin_hatayi_beklet(self, hata):
        """Kesin turda program hatası hemen bildirilmez: türler ancak programın geri kalanı tutarlıysa güvenilirdir
        (başka bir yerdeki tür çatışması, bu satırdaki türleri de yanlış gösterebilir). Tur sonuna kadar başka hata
        çıkmazsa ilk bekleyen bildirilir; çıkarsa o hata (açık ret) bildirilir."""
        if self.bekleyen_kesin is None:
            self.bekleyen_kesin = hata

    def _iki_terimli_islem_turu(self, sol, islec, sag, dugum):
        try:
            return self._iki_terimli_islem_turu_ic(sol, islec, sag, dugum)
        except TurCikarimHatasi as h:
            if self.kesin and not h.kesin and islec in self._KESIN_HATA_ISLECLERI:
                kesin = self._kesin_islem_hatasi(sol, islec, sag, dugum)
                if kesin is not None:
                    self._kesin_hatayi_beklet(kesin)
                    # Çözümleme sürsün: sonuç türü bilinmiyor (karşılaştırmada mantık)
                    return MantikTur() if islec in ("<", "<=", ">", ">=") else None
            raise

    @staticmethod
    def _kesin_anahtar_hatasi(kt, islev, dugum):
        """Anahtar olamayan kesin tür (liste, sözlük, küme, kalıp örneği; 'belki' değil) yorumlayıcıda her değerde
        hata verir: islev(anahtar) ile onun iletisi ve ipucuyla kesin hata; değilse None (derleyicinin eksiği)."""
        if not isinstance(kt, (KalipTur, ListeTur, SozlukTur, KumeTur)):
            return None
        sonuc = _kesin_hata(lambda k, _: islev(k), _deneme_temsilcileri(kt), [None])
        if sonuc is None:
            return None
        return TurCikarimHatasi(sonuc[0], satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
                                ipucu=sonuc[1], kesin=True)

    @staticmethod
    def _kesin_islem_hatasi(sol, islec, sag, dugum):
        """Derleyicinin reddettiği işlem yorumlayıcıda da her değerde hata veriyorsa (ör. '[0] * 3', '1 + "a"')
        yorumlayıcının iletisi ve ipucuyla kesin hata; değere bağlıysa ya da çalışıyorsa None (derleyicinin eksiği)."""
        from petek.calisma import islem
        sol_d = _sabit_degeri(getattr(dugum, "sol", None)) if isinstance(dugum, IkiTerimliIslemDugumu) else _SABIT_YOK
        sag_d = _sabit_degeri(getattr(dugum, "sag", None)) if isinstance(dugum, IkiTerimliIslemDugumu) else _SABIT_YOK
        sol_l = [sol_d] if sol_d is not _SABIT_YOK else _tur_temsilcileri(sol)
        sag_l = [sag_d] if sag_d is not _SABIT_YOK else _tur_temsilcileri(sag)
        sonuc = _kesin_hata(lambda a, b: islem(a, islec, b), sol_l, sag_l)
        if sonuc is None:
            return None
        return TurCikarimHatasi(sonuc[0], satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
                                ipucu=sonuc[1], kesin=True)

    def _kesin_yerlesik_hatasi(self, dugum):
        """Derleyicinin reddettiği saf yerleşik çağrısı (ör. 'al(liste, 0)', 'uzunluk(1, 2)') yorumlayıcıda da her değerde
        aynı iletiyle hata veriyorsa yorumlayıcının iletisi ve ipucuyla kesin hata; değere bağlıysa ya da çalışıyorsa None."""
        from itertools import product
        kayit = self._saf_yerlesik_cagrilari.pop(id(dugum), None)
        if kayit is None:
            return None
        hedef_adi, arg_turleri = kayit
        self._yerlesik_bilgisi(hedef_adi)  # yerleşik ortamını hazırlar
        f = self._YERLESIK_ORTAMI.get(hedef_adi)
        temsilciler = [_deneme_temsilcileri(t) for t in arg_turleri]
        if f is None or any(t is None for t in temsilciler):
            return None
        alici = getattr(dugum.hedef.hedef, "ad", None) if isinstance(dugum.hedef, NitelikErisimDugumu) else None
        iletiler, ipuclari, siniflar, sayi = set(), set(), set(), 0
        for secim in product(*[range(len(t)) for t in temsilciler]):
            sayi += 1
            if sayi > 256:
                return None
            # Her denemede taze temsilciler: yerleşik argümanını değiştirebilir
            sonuc = _yerlesik_dene(f, hedef_adi, [copy.deepcopy(temsilciler[i][j]) for i, j in enumerate(secim)], alici)
            if sonuc is None or sonuc is _YERLESIK_DENEME_BILINMIYOR:
                return None
            iletiler.add(sonuc[0])
            ipuclari.add(sonuc[1])
            siniflar.add(sonuc[2])
        if len(iletiler) != 1:
            return None
        h = TurCikarimHatasi(iletiler.pop(), satir=dugum.satir, sutun=dugum.sutun,
                             ipucu=ipuclari.pop() if len(ipuclari) == 1 else None, kesin=True)
        # Yorumlayıcının hata sınıfı (başlığı belirler): boş alıcının UFCS dalı bu hatayı çalışma anında atar
        h.calisma_sinifi = siniflar.pop() if len(siniflar) == 1 else None
        return h

    def _iki_terimli_islem_turu_ic(self, sol, islec, sag, dugum):
        satir = getattr(dugum, "satir", 0)
        for t in (sol, sag):
            self._deger_tasiyabilir_mi(t, dugum)
        if self.bilinmeyen_tam:
            # 2. aşama ve kesin turda bilinmeyen yalnız boş listeden gelebilir: tam sayılır (varsayılan sabit
            # noktadan önce etkin olmalı, yoksa kesin turda hücreler genişler)
            sol = TamTur() if self._bilinmiyor_mu(sol) else sol
            sag = TamTur() if self._bilinmiyor_mu(sag) else sag
        bilinmeyen = self._bilinmiyor_mu(sol) or self._bilinmiyor_mu(sag)

        # Karşılaştırma işleçleri
        if islec in ("==", "!="):
            self._esitlik_uyumu(sol, sag, dugum, ayrik_serbest=True)
            return MantikTur()
        if (isinstance(sol, DegerTur) or isinstance(sag, DegerTur)) and islec not in ("ve", "veya", ".."):
            return self._deger_islem_turu(sol, islec, sag, dugum)
        if islec in ("<", "<=", ">", ">="):
            if isinstance(sol, BosDegerTur) or isinstance(sag, BosDegerTur):
                raise TurCikarimHatasi(f"'boş' ile '{islec}' karşılaştırması yapılamaz", satir=satir)
            sol_ic, sag_ic = belkisiz(sol), belkisiz(sag)
            if isinstance(sol_ic, ListeTur) or isinstance(sag_ic, ListeTur):
                raise TurCikarimHatasi(f"listeler arası '{islec}' karşılaştırması derlemede henüz desteklenmiyor", satir=satir)
            if isinstance(sol_ic, SozlukTur) or isinstance(sag_ic, SozlukTur):
                raise TurCikarimHatasi(f"sözlükler '{islec}' ile karşılaştırılamaz", satir=satir)
            if isinstance(sol_ic, KumeTur) or isinstance(sag_ic, KumeTur):
                raise TurCikarimHatasi(f"kümeler '{islec}' ile karşılaştırılamaz (alt_küme_mi kullan)", satir=satir)
            if isinstance(sol_ic, IslevTur) or isinstance(sag_ic, IslevTur):
                raise TurCikarimHatasi(f"işlevler '{islec}' ile karşılaştırılamaz", satir=satir)
            if isinstance(sol_ic, KalipTur) or isinstance(sag_ic, KalipTur):
                raise TurCikarimHatasi(f"kalıp nesneleri '{islec}' ile karşılaştırılamaz", satir=satir)
            self._esitlik_uyumu(sol_ic, sag_ic, dugum)
            return MantikTur()

        # Mantıksal işleçler: yorumlayıcıdaki gibi işlenenlerden birini döndürür ("0 veya 5" -> 5)
        if islec in ("ve", "veya"):
            return tur_birlestir(sol, sag, dugum=dugum)

        # Aralık işleci (..): yeni tam listesi
        if islec == "..":
            self._tam_baglami(sol, "Aralık başlangıcı", dugum)
            self._tam_baglami(sag, "Aralık bitişi", dugum)
            return self._yeni_liste(dugum, TamTur())

        if isinstance(sol, BosDegerTur) or isinstance(sag, BosDegerTur):
            raise TurCikarimHatasi(f"'boş' ile '{islec}' işlemi yapılamaz", satir=satir)
        sol, sag = belkisiz(sol), belkisiz(sag)

        if bilinmeyen:
            # Ara turda bilinmeyen işlenen: sonucu da bilinmiyor say (liste birleştirme ayrı)
            if islec == "+" and (isinstance(sol, ListeTur) or isinstance(sag, ListeTur)):
                lst = self._yeni_liste(dugum)
                for t in (sol, sag):
                    if isinstance(t, ListeTur):
                        lst.hucre.genislet(t.eleman_turu, dugum)
                return lst
            if islec == "/" and not (isinstance(sol, KesirTur) or isinstance(sag, KesirTur)):
                return GercekTur()
            return BosTur()

        if isinstance(sol, KesirTur) or isinstance(sag, KesirTur):
            return self._kesir_islem_turu(sol, islec, sag, dugum)

        if islec == "+":
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                return TamTur()
            if isinstance(sol, SAYI_TURLERI) and isinstance(sag, SAYI_TURLERI):
                return GercekTur()
            if isinstance(sol, MetinTur) and isinstance(sag, MetinTur):
                return MetinTur()
            if isinstance(sol, ListeTur) and isinstance(sag, ListeTur):
                # Yeni liste: iki kaynağın öğe türlerini taşır, kaynaklarla takma ad değildir
                lst = self._yeni_liste(dugum)
                lst.hucre.genislet(sol.eleman_turu, dugum)
                lst.hucre.genislet(sag.eleman_turu, dugum)
                return lst
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' toplanamaz", satir=satir)

        if islec in ("-", "*"):
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                return TamTur()
            if isinstance(sol, SAYI_TURLERI) and isinstance(sag, SAYI_TURLERI):
                return GercekTur()
            if islec == "*" and ((isinstance(sol, MetinTur) and isinstance(sag, TamTur)) or (isinstance(sol, TamTur) and isinstance(sag, MetinTur))):
                return MetinTur()
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' arasında '{islec}' işlemi yapılamaz", satir=satir)

        if islec == "/":
            if isinstance(sol, SAYI_TURLERI) and isinstance(sag, SAYI_TURLERI):
                return GercekTur()
            raise TurCikarimHatasi(f"bölme (/) yalnızca sayılar arasında yapılabilir, '{sol}' ve '{sag}' verildi", satir=satir)

        if islec == "//":
            # Yorumlayıcı: tam bölme her zaman tam sayı verir (int(math.floor(a / b)))
            if isinstance(sol, SAYI_TURLERI) and isinstance(sag, SAYI_TURLERI):
                return TamTur()
            raise TurCikarimHatasi("'//' işlemi yalnızca sayılar arasında yapılabilir", satir=satir)

        if islec in ("%", "**"):
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                # 2 ** -1: yorumlayıcıda negatif üs ondalık verir; sabit negatif üs gerçek sayılır
                if islec == "**" and _negatif_sabit_mi(getattr(dugum, "sag", None) if isinstance(dugum, IkiTerimliIslemDugumu) else getattr(dugum, "deger", None)):
                    return GercekTur()
                return TamTur()
            if isinstance(sol, SAYI_TURLERI) and isinstance(sag, SAYI_TURLERI):
                return GercekTur()
            raise TurCikarimHatasi(f"'{islec}' işlemi yalnızca sayılar arasında yapılabilir", satir=satir)

        raise TurCikarimHatasi(f"bilinmeyen iki terimli işleç: {islec}", satir=satir)

    def _deger_islem_turu(self, sol, islec, sag, dugum):
        """CSV değeri (boş | sayı | metin) içeren işlem: calisma.islem çalışma anında izlenir. Sonuç türü başarı
        durumunda belli olan işlemlerde durağandır (sayıyla '+' gerçek, metinle '+' metin ...), ötekilerde değer."""
        satir = getattr(dugum, "satir", 0)
        for t in (sol, sag):
            if not isinstance(belkisiz(t), (DegerTur, TamTur, GercekTur, MetinTur, BosDegerTur)) and not self._bilinmiyor_mu(t):
                raise TurCikarimHatasi(f"CSV değeri ile {t} arasında '{islec}' derlemede desteklenmiyor", satir=satir,
                                       ipucu="Değeri önce sayı(...) ya da metin(...) ile dönüştür.")
        if islec in ("<", "<=", ">", ">="):
            return MantikTur()
        diger = sag if isinstance(sol, DegerTur) else sol
        d_ic = belkisiz(diger)
        if islec == "//":
            return TamTur()
        if islec in ("-", "/", "%", "**"):
            return GercekTur()
        if islec == "+":
            if isinstance(d_ic, (TamTur, GercekTur)):
                return GercekTur()
            if isinstance(d_ic, MetinTur):
                return MetinTur()
            return DegerTur()
        if islec == "*":
            if isinstance(d_ic, MetinTur):
                return MetinTur()
            return DegerTur()  # metin * tam değerli sayı metni tekrarlar
        raise TurCikarimHatasi(f"bilinmeyen iki terimli işleç: {islec}", satir=satir)

    @staticmethod
    def _kesir_islem_turu(sol, islec, sag, dugum):
        """calisma._kesir_islem: kesir ile kesir/tam kesin sonuç verir (kesir), kesir ile gerçek gerçek sayı verir;
        '//' her zaman tam sayıdır. Tam ya da kesir tabana kesir üs derlemede desteklenmez: sonuç üssün değerine göre
        kesir ya da gerçek olurdu."""
        satir = getattr(dugum, "satir", 0)
        if not (isinstance(sol, KESIRLI_SAYI_TURLERI) and isinstance(sag, KESIRLI_SAYI_TURLERI)):
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' arasında '{islec}' işlemi yapılamaz", satir=satir)
        gercekli = isinstance(sol, GercekTur) or isinstance(sag, GercekTur)
        if islec == "//":
            return TamTur()
        if islec == "**" and isinstance(sag, KesirTur) and not gercekli:
            raise TurCikarimHatasi("kesir üs derlemede desteklenmiyor (sonucun türü üssün değerine bağlı)", satir=satir,
                                   ipucu="Üssü tam sayı yap ya da yorumlayıcıda çalıştır: petek program.bal")
        if islec in ("+", "-", "*", "/", "%", "**"):
            return GercekTur() if gercekli else KesirTur()
        raise TurCikarimHatasi(f"bilinmeyen iki terimli işleç: {islec}", satir=satir)

    def _degisken_mevcut_mu(self, ad):
        """Ad yerel / iç kapsam / dış işlev / küresel değişken olarak mevcut mu? (kullanıcı işlevi hariç)"""
        for _sahip, kapsam in reversed(self.ic_kapsamlar):
            if ad in kapsam:
                return True
        o = self.aktif_islev_ornegi
        if o is not None and ad in o.yerel_turler:
            return True
        if self.aktif_kisa_ornegi is not None:
            dis_fn = self._dis_islev_ornegi(self.aktif_kisa_ornegi)
            if dis_fn is not None and ad in dis_fn.yerel_turler:
                return True
        return self._kuresel_gorunur_mu(ad) and ad in self.global_turler

    def _islev_degeri_cagri_analiz_et(self, dugum, hedef_dugum, arg_dugumleri, arg_turleri):
        hedef_turu = self._ifade_analiz_et(hedef_dugum)
        hedef_ic = belkisiz(hedef_turu)
        if isinstance(hedef_ic, IslevTur):
            if len(arg_turleri) != hedef_ic.param_sayisi:
                raise TurCikarimHatasi(
                    f"işlev {hedef_ic.param_sayisi} argüman bekliyor, {len(arg_turleri)} verildi",
                    satir=dugum.satir,
                )
            kok = hedef_ic.hucre.kok()
            for ph, at in zip(kok.param_hucreleri, arg_turleri):
                ph.genislet(at, dugum)
            self._not(dugum, "cagri_turu", "islev_degeri")
            self._not(dugum, "hedef_islev_turu", hedef_turu)
            return hedef_ic.donus_turu
        if self._bilinmiyor_mu(hedef_ic):
            self._not(dugum, "cagri_turu", "islev_degeri_bos")
            return BosTur()
        raise TurCikarimHatasi(f"'{hedef_turu}' türü işlev gibi çağrılamaz", satir=dugum.satir)

    # ------------------------------------------------------------------
    # Aşama 3.2b: adlı argümanlar ve varsayılan parametreler (calisma.parametreleri_bagla ile birebir)
    # ------------------------------------------------------------------

    def _varsayilan_turu(self, d):
        """Varsayılan parametre ifadesi işlevin TANIM ortamında hesaplanır (yorumlayıcıda kapanis_ortami): üst düzey işlev
        ve kalıp metotlarında küresel bağlam. Parametreleri ve yerelleri görmez; her çağrıda yeniden hesaplanır."""
        eski = (self.aktif_islev_ornegi, self.aktif_kisa_ornegi, self.ic_kapsamlar, self.aktif_modul_id)
        self.aktif_islev_ornegi, self.aktif_kisa_ornegi, self.ic_kapsamlar = None, None, []
        self.aktif_modul_id = getattr(d, "modul_id", 0)
        try:
            t = self._ifade_analiz_et(d)
            self._deger_tasiyabilir_mi(t, d)
        finally:
            self.aktif_islev_ornegi, self.aktif_kisa_ornegi, self.ic_kapsamlar, self.aktif_modul_id = eski
        self.kullanilan_varsayilanlar[id(d)] = d
        return t

    def _baglama_plani(self, dugum, islev_adi, parametreler, varsayilanlar, alici_sayisi=0, is_kalip=False, zorunlu=None):
        """Çağrının parametre bağlama planı (adlı argüman, eksik argüman, varsayılan). alici_sayisi: kaynakların önünde,
        ayrıca hesaplanan konumsal alıcı (UFCS alıcısı ya da açık 'bu' parametreli metodun örneği).
        Plan: kaynaklar (kaynak sırasıyla hesaplanacak argüman ifadeleri); parametre (param başına ("alici", None) |
        ("kaynak", i) | ("varsayilan", düğüm) | ("bos", None)); varsayilan_sirasi (hesaplanma sırasıyla varsayılan
        düğümleri); hata (None ya da yorumlayıcının iletisi, ipucu, satırı, sütunu)."""
        varsayilanlar = varsayilanlar or {}
        kaynaklar, konumsal, adli_idx, adlilar = [], [("alici", None)] * alici_sayisi, [], []
        for a in dugum.argumanlar:
            if isinstance(a, AdliArgumanDugumu):
                adli_idx.append(len(kaynaklar))
                adlilar.append((a.ad, a.satir, a.sutun))
                kaynaklar.append(a.deger)
            else:
                konumsal.append(("kaynak", len(kaynaklar)))
                kaynaklar.append(a)
        varsayilanli = [p for p in parametreler if p in varsayilanlar]
        baglanan, sira, hata = statik_bagla(islev_adi, parametreler, varsayilanli, len(konumsal), adlilar,
                                            dugum.satir, dugum.sutun, is_kalip=is_kalip, zorunlu=zorunlu)
        parametre = []
        for p in parametreler:
            k = (baglanan or {}).get(p)
            if k is None:
                parametre.append(("bos", None))
            elif k[0] == "konumsal":
                parametre.append(konumsal[k[1]])
            elif k[0] == "adli":
                parametre.append(("kaynak", adli_idx[k[1]]))
            else:
                parametre.append(("varsayilan", varsayilanlar[p]))
        return {"kaynaklar": kaynaklar, "parametre": parametre,
                "varsayilan_sirasi": [varsayilanlar[p] for p in sira], "hata": hata}

    def _plan_kaynak_turleri(self, plan):
        turler = [self._ifade_analiz_et(a) for a in plan["kaynaklar"]]
        for t, a in zip(turler, plan["kaynaklar"]):
            self._deger_tasiyabilir_mi(t, a)
        return turler

    def _plan_parametre_turleri(self, plan, kaynak_turleri, alici_turu=None):
        """Plana göre parametre başına bağlanan tür (alıcı, argüman ya da varsayılanın türü; bağlanmayan: None).
        Hata durumunda hatadan önce hesaplanan varsayılanlar da (kod üretimi için) tiplenir."""
        for d in plan["varsayilan_sirasi"]:
            self._varsayilan_turu(d)
        turler = []
        for k, v in plan["parametre"]:
            if k == "alici":
                turler.append(alici_turu)
            elif k == "kaynak":
                turler.append(kaynak_turleri[v])
            elif k == "varsayilan":
                turler.append(self._varsayilan_turu(v))
            else:
                turler.append(None)
        return turler

    @staticmethod
    def _sade_cagri_mi(dugum, n_parametre):
        """Adlı argümansız ve argüman sayısı parametre sayısına eşit çağrı (bağlama planına gerek yok)."""
        return not any(isinstance(a, AdliArgumanDugumu) for a in dugum.argumanlar) and len(dugum.argumanlar) == n_parametre

    _YERLESIK_ORTAMI = None

    @classmethod
    def _yerlesik_bilgisi(cls, ad):
        """Yorumlayıcının yerleşik işlev nesnesindeki _petek_bilgi (bağlama adı, [(param, tablo varsayılanı)]); yoksa None.
        Bağlama adı yorumlayıcının iletilerindeki gibi çağrıdaki addır (ör. en_kucuk, sil; yorumlayici._hedefi_cagir)."""
        if cls._YERLESIK_ORTAMI is None:
            from petek.yerlesik import varsayilan_ortami_olustur
            cls._YERLESIK_ORTAMI = varsayilan_ortami_olustur()
        f = cls._YERLESIK_ORTAMI.get(ad)
        bilgi = getattr(f, "_petek_bilgi", None) if f is not None else None
        if bilgi is not None and ad in getattr(f, "_petek_adlari", ()):
            bilgi = (ad, bilgi[1])
        return bilgi

    @classmethod
    def _yerlesik_varsayilani_dusurulebilir(cls, ad, i, deger):
        """Sondaki verilmemiş parametre çağrıdan düşürülebilir mi: yorumlayıcı tablo varsayılanını açıkça geçer; Python
        işlevinin kendi varsayılanı aynıysa sonuç değişmez."""
        import inspect
        f = (cls._YERLESIK_ORTAMI or {}).get(ad)
        if f is None:
            return False
        try:
            ps = [p for p in inspect.signature(f).parameters.values()
                  if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
        except (TypeError, ValueError):
            return False
        if i >= len(ps) or ps[i].default is inspect.Parameter.empty:
            return False
        return type(ps[i].default) is type(deger) and ps[i].default == deger

    @staticmethod
    def _sabit_ifade_mi(d):
        if isinstance(d, (SayiDugumu, MantikDugumu, BosDugumu, MetinDugumu, OrtaklikGeciciDugumu)):
            return True
        return isinstance(d, TekTerimliIslemDugumu) and d.islec in ("-", "+") and isinstance(d.ifade, SayiDugumu)

    def _yerlesik_adli_bagla(self, dugum, hedef_adi, arg_dugumleri):
        """Adlı argümanlı yerleşik çağrısı: yorumlayıcıdaki gibi _petek_bilgi (tablo varsayılanları) ile bağlar ve konumsal
        düğümlere çevirir (aradaki verilmemiş parametrelere tablo varsayılanı sabiti). Bağlama hatasında None döner ve
        düğüm 'baglama_hatasi' olur (argümanlar hesaplandıktan sonra yorumlayıcının iletisiyle durur)."""
        ufcs = isinstance(dugum.hedef, NitelikErisimDugumu)
        bilgi = self._yerlesik_bilgisi(hedef_adi)
        if bilgi is None:
            from petek.yerlesik import YERLESIK_PARAMETRELERI
            if hedef_adi in YERLESIK_PARAMETRELERI:
                bilgi = (hedef_adi, YERLESIK_PARAMETRELERI[hedef_adi])
        if bilgi is None:
            plan = {"kaynaklar": list(arg_dugumleri[1:] if ufcs else arg_dugumleri), "parametre": [], "varsayilan_sirasi": [],
                    "hata": (f"'{hedef_adi}' yerleşik işlevi adlı argüman desteklemiyor.", None, dugum.satir, dugum.sutun)}
            self._not(dugum, "baglama", plan)
            self._not(dugum, "cagri_turu", "baglama_hatasi")
            return None
        from petek.yerlesik import _VARSAYILAN_YOK
        b_ad, b_params = bilgi
        parametreler = [p for p, _v in b_params]
        varsayilanlar = {p: v for p, v in b_params if v is not _VARSAYILAN_YOK}
        plan = self._baglama_plani(dugum, b_ad, parametreler, varsayilanlar, alici_sayisi=1 if ufcs else 0)
        self._not(dugum, "baglama", plan)
        if plan["hata"] is not None:
            self._not(dugum, "cagri_turu", "baglama_hatasi")
            return None
        verilen = [i for i, (k, _v) in enumerate(plan["parametre"]) if k in ("alici", "kaynak")]
        son = max(verilen) if verilen else -1
        konumsal, kaynak_sirasi = [], []
        for i, (k, v) in enumerate(plan["parametre"]):
            if k == "alici":
                konumsal.append(dugum.hedef.hedef)
                kaynak_sirasi.append(-1)
            elif k == "kaynak":
                konumsal.append(plan["kaynaklar"][v])
                kaynak_sirasi.append(v)
            elif k == "varsayilan" and not (i > son and self._yerlesik_varsayilani_dusurulebilir(hedef_adi, i, v)):
                nd = _yerlesik_varsayilan_dugumu(v, dugum.satir, dugum.sutun)
                if nd is None:
                    raise TurCikarimHatasi(f"'{hedef_adi}' için '{parametreler[i]}' varsayılanı derlemede desteklenmiyor", satir=dugum.satir)
                konumsal.append(nd)
        # Yorumlayıcı argümanları kaynak sırasıyla hesaplar; parametre sırası bunu sabit olmayan ifadeler arasında
        # değiştiriyorsa (yan etki / hata sırası) açıkça reddet
        if kaynak_sirasi != sorted(kaynak_sirasi):
            sabit_olmayan = [j for j in kaynak_sirasi if j >= 0 and not self._sabit_ifade_mi(plan["kaynaklar"][j])]
            if len(sabit_olmayan) > 1:
                raise TurCikarimHatasi(f"'{hedef_adi}' çağrısında adlı argümanların sırası derlemede henüz desteklenmiyor "
                                       "(argümanları parametre sırasıyla yaz)", satir=dugum.satir)
        self._not(dugum, "yerlesik_argumanlari", konumsal)
        return konumsal

    def _islev_cagrisi_analiz_et(self, dugum):
        """İşlev çağrısını çözümler: kalıp kurucu/metot, yerel/küresel işlev değişkeni, kullanıcı işlevi, yerleşikler, dinamik ifade."""
        adli_var = any(isinstance(a, AdliArgumanDugumu) for a in dugum.argumanlar)

        # Kalıp örnekleme: Kalip(a, b) (yerel değişken gölgelemiyorsa)
        if isinstance(dugum.hedef, DegiskenDugumu) and self._kuresel_gorunur_mu(dugum.hedef.ad) and dugum.hedef.ad in self.kalip_bilgileri:
            ad = dugum.hedef.ad
            yerel_var = any(ad in k for _s, k in self.ic_kapsamlar) or (
                self.aktif_islev_ornegi is not None and ad in self.aktif_islev_ornegi.yerel_turler
            )
            if not yerel_var and self.aktif_kisa_ornegi is not None:
                dis_fn = self._dis_islev_ornegi(self.aktif_kisa_ornegi)
                yerel_var = dis_fn is not None and ad in dis_fn.yerel_turler
            if not yerel_var:
                kb = self.kalip_bilgileri[ad]
                self.kullanilan_kaliplar.add(ad)
                kur = kb.kurucu
                # Yorumlayıcı (KalipNesnesi): önce alan varsayılanları, sonra bağlama. Açık kurucu: parametreleri ('bu'
                # hariç) ve varsayılanlarıyla, işlev adı kurucunun adı; kendiliğinden kurucu: alanlar, kalıp kipi.
                if kur is not None:
                    kparams = list(kur.parametreler[1:]) if (kur.parametreler and kur.parametreler[0] in ("bu", "kendisi")) \
                        else list(kur.parametreler)
                    plan = self._baglama_plani(dugum, kur.ad, kparams, kur.varsayilanlar)
                else:
                    plan = self._baglama_plani(dugum, kb.gorunen_ad, list(kb.bildirilen_alan_adlari), None, is_kalip=True)
                kaynak_turleri = self._plan_kaynak_turleri(plan)
                arg_turleri = self._plan_parametre_turleri(plan, kaynak_turleri)
                self._not(dugum, "baglama", plan)
                self._not(dugum, "hedef_kalip", kb)
                if plan["hata"] is not None:
                    self._not(dugum, "cagri_turu", "baglama_hatasi")
                    return KalipTur(ad, kb)
                if kur is not None:
                    if not self.bilinmeyen_tam and any(self._bilinmiyor_mu(t) for t in arg_turleri):
                        self._not(dugum, "cagri_turu", "kalip_kur")
                        return KalipTur(ad, kb)
                    arg_turleri = [TamTur() if self._bilinmiyor_mu(t) else t for t in arg_turleri]
                    ornek = self._metot_ornek_al(kb, kur, arg_turleri, dugum, kurucu_mu=True)
                    self._not(dugum, "cagri_turu", "kalip_kur")
                    self._not(dugum, "secilen_ornek", ornek)
                else:
                    for alan_ad, (k, v) in zip(kb.bildirilen_alan_adlari, plan["parametre"]):
                        if k == "kaynak":
                            a = plan["kaynaklar"][v]
                            self._tabloya_isle(kb.alan_turleri, kb.alan_satirlari, alan_ad, kaynak_turleri[v], a.satir, a)
                    self._not(dugum, "cagri_turu", "kalip_kur")
                    self._not(dugum, "secilen_ornek", None)
                return KalipTur(ad, kb)

        # Kalıp üzerinde metot veya işlev alanı çağrısı: o.metot(a, b) / o.fn(a, b) (UFCS'ten öncelikli)
        ufcs_kalip = None   # alıcı kalıp örneğiyse onun bilgisi: UFCS işlevi de yoksa yorumlayıcı nitelik hatası verir
        if isinstance(dugum.hedef, NitelikErisimDugumu):
            alici_turu = self._ifade_analiz_et(dugum.hedef.hedef)
            alici_ic = belkisiz(alici_turu)
            # a()ince(x.ad): yorumlayıcı işleyiciyi değer olarak okur (calisma.nitelik_al): yalnız kalıbın alanı ya da
            # metodu; UFCS, ortaklık ve sözlükte nokta çağrısı yok, öteki alıcılarda nitelik hatası
            zincir_nitelik = getattr(dugum, "zincir_isleyici_cagrisi", False)
            # belki_ufcs_dali: boş olabilen alıcıdaki çakışan çağrının boş dalı (yalnız UFCS; bkz. _belki_ufcs_analiz_et)
            if isinstance(alici_ic, KalipTur) and not getattr(dugum, "belki_ufcs_dali", False):
                kb = self.kalip_bilgileri[alici_ic.ad]
                m_ad = dugum.hedef.nitelik
                if not zincir_nitelik and isinstance(alici_turu, BelkiTur) and (m_ad in kb.alan_turleri or m_ad in kb.metotlar):
                    # Alıcı boşsa yorumlayıcı niteliği bulamaz, aynı adlı çağrılabilir değeri UFCS ile çağırır
                    hedef = self._belki_ufcs_hedefi(m_ad)
                    if hedef is not None:
                        return self._belki_ufcs_analiz_et(dugum, kb, m_ad, alici_turu, hedef)
                if m_ad in kb.alan_turleri:
                    # Öncelik 1: örnek alanı (işlev tutuyorsa çağır)
                    if adli_var:
                        raise TurCikarimHatasi("adlı argümanla işlev değeri (kalıp alanındaki işlev) çağrısı derlemede "
                                               "henüz desteklenmiyor", satir=dugum.satir)
                    arg_dugumleri = list(dugum.argumanlar)
                    arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]
                    alan_turu = kb.alan_turleri[m_ad]
                    self._not(dugum.hedef, "cikarilan_tur", alan_turu)
                    self._not(dugum.hedef, "nitelik_turu", "kalip_alan")
                    res = self._islev_degeri_cagri_analiz_et(dugum, dugum.hedef, arg_dugumleri, arg_turleri)
                    if getattr(dugum, "cagri_turu", None) == "islev_degeri":
                        self._not(dugum, "cagri_turu", "kalip_alan_cagri")
                    return res
                if m_ad in kb.metotlar:
                    # Öncelik 2: kalıp metodu
                    fn_m = kb.metotlar[m_ad]
                    # Yorumlayıcı (BagliMetot): açık 'bu' parametreli metotta parametre listesi 'bu' dahildir ve örnek ilk
                    # konumsal argümandır (iletiler de onu sayar); değilse 'bu' hariç.
                    has_bu = bool(fn_m.parametreler and fn_m.parametreler[0] in ("bu", "kendisi"))
                    plan = self._baglama_plani(dugum, fn_m.ad, list(fn_m.parametreler), fn_m.varsayilanlar,
                                               alici_sayisi=1 if has_bu else 0)
                    kaynak_turleri = self._plan_kaynak_turleri(plan)
                    p_turleri = self._plan_parametre_turleri(plan, kaynak_turleri, alici_turu=alici_turu)
                    self._not(dugum, "baglama", plan)
                    if plan["hata"] is not None:
                        self._not(dugum, "cagri_turu", "baglama_hatasi")
                        self._not(dugum, "hedef_kalip", kb)
                        return BosTur()
                    arg_turleri = p_turleri[1:] if has_bu else p_turleri
                    if not self.bilinmeyen_tam and any(self._bilinmiyor_mu(t) for t in arg_turleri):
                        self._not(dugum, "cagri_turu", "kalip_metot")
                        self._not(dugum, "hedef_kalip", kb)
                        return BosTur()
                    arg_turleri = [TamTur() if self._bilinmiyor_mu(t) else t for t in arg_turleri]
                    ornek = self._metot_ornek_al(kb, fn_m, arg_turleri, dugum, kurucu_mu=False)
                    self._not(dugum, "cagri_turu", "kalip_metot")
                    self._not(dugum, "hedef_kalip", kb)
                    self._not(dugum, "secilen_ornek", ornek)
                    if ornek.cozuluyor and isinstance(ornek.donus_turu, BosTur):
                        return BosTur()
                    return ornek.donus_turu
                if zincir_nitelik:
                    # Kalıpta bu adda alan ya da metot yok: yorumlayıcının nitelik hatası (öneriyle; alıcı boşsa
                    # 'boş' nesnesinde ...), aynı adlı işlev olsa da
                    self._nitelik_yok_notla(dugum.hedef, kb)
                    self._not(dugum, "cagri_turu", "nitelik_yok")
                    return BosTur()
                kok_alan = ortaklik_koku(m_ad)
                if kok_alan is not None and kok_alan in kb.alan_turleri and not self._dogrudan_cagrilabilir_mi(m_ad, ufcs=True):
                    return self._ortaklik_alan_analiz_et(dugum, kb, kok_alan, alici_turu)
                ufcs_kalip = kb
            elif zincir_nitelik and not self._bilinmiyor_mu(alici_ic):
                # Kalıp örneği olmayan alıcıda x.ad değer olarak okunamaz: alıcı hesaplanır, x.ad'ın konumunda nitelik
                # hatası (sözlükte nokta erişiminin kendi iletisi); kod üretimi _alici_nitelik_tuzagi
                self._not(dugum, "cagri_turu", "zincir_nitelik_tuzak")
                return BosTur()
            # Öncelik 3: UFCS (p.çift_mi() -> çift_mi(p))
            hedef_adi = dugum.hedef.nitelik
            arg_dugumleri = [dugum.hedef.hedef] + [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [alici_turu] + [self._ifade_analiz_et(a) for a in arg_dugumleri[1:]]
            dinamik = False
        elif isinstance(dugum.hedef, DegiskenDugumu):
            hedef_adi = dugum.hedef.ad
            arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]
            dinamik = False
        else:
            hedef_adi = None
            arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]
            dinamik = True

        def adli_islev_degeri_reddi():
            if adli_var:
                raise TurCikarimHatasi("adlı argümanla işlev değeri (kapanış, => ya da değişkendeki işlev) çağrısı derlemede "
                                       "henüz desteklenmiyor", satir=dugum.satir)

        if dinamik:
            adli_islev_degeri_reddi()
            return self._islev_degeri_cagri_analiz_et(dugum, dugum.hedef, arg_dugumleri, arg_turleri)

        # Yerel / iç kapsam değişkeni (parametre, kapanış değişkeni) aynı adlı kullanıcı işlevini ve yerleşiği gölgeler (UFCS dahil)
        yerel_var = any(hedef_adi in k for _s, k in self.ic_kapsamlar) or (
            self.aktif_islev_ornegi is not None and hedef_adi in self.aktif_islev_ornegi.yerel_turler
        )
        if not yerel_var and self.aktif_kisa_ornegi is not None:
            dis_fn = self._dis_islev_ornegi(self.aktif_kisa_ornegi)
            yerel_var = dis_fn is not None and hedef_adi in dis_fn.yerel_turler
        if yerel_var:
            adli_islev_degeri_reddi()
            if isinstance(dugum.hedef, DegiskenDugumu):
                hedef_deg = dugum.hedef
            else:
                hedef_deg = getattr(dugum, "ufcs_islev_hedef", None)
                if hedef_deg is None or hedef_deg.ad != hedef_adi:
                    hedef_deg = DegiskenDugumu(hedef_adi, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun)
                hedef_deg.cagri_hedefi = True
                self._not(dugum, "ufcs_islev_hedef", hedef_deg)
            return self._islev_degeri_cagri_analiz_et(dugum, hedef_deg, arg_dugumleri, arg_turleri)

        if isinstance(dugum.hedef, NitelikErisimDugumu):
            ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
            if ufcs_map and hedef_adi in ufcs_map:
                hedef_adi = ufcs_map[hedef_adi]

        norm_ad = ascii_katla(turkce_kucuk(hedef_adi))

        # 1. Kullanıcı işlevi (yorumlayıcıdaki gibi aynı adlı yerleşiği gölgeler)
        if self._kuresel_gorunur_mu(hedef_adi) and hedef_adi in self.islev_tanimlari:
            fn = self.islev_tanimlari[hedef_adi]
            for t, a in zip(arg_turleri, arg_dugumleri):
                self._deger_tasiyabilir_mi(t, a)
            if adli_var or len(arg_turleri) != len(fn.parametreler):
                # Adlı/eksik/fazla argüman: yorumlayıcının bağlaması (varsayılanlar tanım ortamında, hatalar birebir)
                ufcs = isinstance(dugum.hedef, NitelikErisimDugumu)
                fn_gorunen = getattr(fn, "gorunen_ad", None) or fn.ad
                plan = self._baglama_plani(dugum, fn_gorunen, list(fn.parametreler), fn.varsayilanlar, alici_sayisi=1 if ufcs else 0)
                p_turleri = self._plan_parametre_turleri(plan, arg_turleri[1:] if ufcs else arg_turleri,
                                                         alici_turu=arg_turleri[0] if ufcs else None)
                self._not(dugum, "baglama", plan)
                if plan["hata"] is not None:
                    self._not(dugum, "cagri_turu", "baglama_hatasi")
                    return BosTur()
                arg_turleri = p_turleri
            else:
                self._not(dugum, "baglama", None)
            if not self.bilinmeyen_tam and any(self._bilinmiyor_mu(t) for t in arg_turleri):
                # Argüman türü henüz bilinmiyor: örnek açmadan bekle (sonraki turda belli olur)
                self._not(dugum, "cagri_turu", "kullanici_islevi")
                return BosTur()
            arg_turleri = [TamTur() if self._bilinmiyor_mu(t) else t for t in arg_turleri]
            ornek = self._ornek_al(fn, arg_turleri, dugum)
            self._not(dugum, "cagri_turu", "kullanici_islevi")
            self._not(dugum, "secilen_ornek", ornek)
            if ornek.cozuluyor and isinstance(ornek.donus_turu, BosTur):
                # Özyinelemede dönüş türü henüz bilinmiyor
                return BosTur()
            return ornek.donus_turu

        # Küresel değişken (değişken f = x => x * 2; f(3) veya UFCS x.f())
        if self._kuresel_gorunur_mu(hedef_adi) and hedef_adi in self.global_turler:
            adli_islev_degeri_reddi()
            if isinstance(dugum.hedef, DegiskenDugumu):
                hedef_deg = dugum.hedef
            else:
                hedef_deg = getattr(dugum, "ufcs_islev_hedef", None)
                if hedef_deg is None or hedef_deg.ad != hedef_adi:
                    hedef_deg = DegiskenDugumu(hedef_adi, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun)
                hedef_deg.cagri_hedefi = True
            self._not(dugum, "ufcs_islev_hedef", hedef_deg)
            return self._islev_degeri_cagri_analiz_et(dugum, hedef_deg, arg_dugumleri, arg_turleri)

        if norm_ad not in yerlesik_adlari() and norm_ad not in DESTEKLENMEYEN_YERLESIKLER:
            ufcs = isinstance(dugum.hedef, NitelikErisimDugumu)
            kok = ortaklik_koku(hedef_adi)
            if kok is not None and self._kok_cagrilabilir_mi(kok):
                return self._ortaklik_islev_analiz_et(dugum, hedef_adi, kok, ufcs, arg_turleri)
            if ufcs and isinstance(belkisiz(arg_turleri[0]), (SozlukTur, KayitSozlukTur)) and dugum.hedef.nitelik != "eklen":
                # Yorumlayıcı alıcıyı hesaplar, argümanlara geçmeden x.ad'ın konumunda durur (kod üretimi; döngü
                # değişkeninin iç adı yerine görünen adı). 'eklen': tanımsız ad iletisi (aşağıda)
                alici_adi = getattr(dugum.hedef.hedef, "ad", None)
                alici_adi = self.degisken_gorunen_adlari.get(alici_adi, alici_adi) or "sözlük"
                self._not(dugum, "cagri_turu", "sozluk_nokta_tuzak")
                self._not(
                    dugum,
                    "sozluk_nokta_tuzak",
                    (
                        f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{dugum.hedef.nitelik}"](...) yaz.',
                        "Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir.",
                    ),
                )
                return BosTur()

        if adli_var:
            konumsal = self._yerlesik_adli_bagla(dugum, hedef_adi, arg_dugumleri)
            if konumsal is None:
                return BosTur()
            arg_dugumleri = konumsal
            arg_turleri = [self._ifade_analiz_et(a) for a in konumsal]
        else:
            self._not(dugum, "yerlesik_argumanlari", None)

        if self.kesin and norm_ad in SAF_YERLESIKLER:
            # Derleyici reddederse yorumlayıcının kendisiyle denenir (_kesin_yerlesik_hatasi)
            self._saf_yerlesik_cagrilari[id(dugum)] = (hedef_adi, list(arg_turleri))

        for t, a in zip(arg_turleri, arg_dugumleri):
            self._deger_tasiyabilir_mi(t, a)

        def arg_sayisi(*gecerli):
            if len(arg_turleri) not in gecerli:
                raise TurCikarimHatasi(f"'{hedef_adi}' için argüman sayısı uygun değil ({len(arg_turleri)} verildi)", satir=dugum.satir)

        kume_listesi = (norm_ad in KUME_LISTE_YERLESIKLERI and arg_turleri and isinstance(arg_turleri[0], KumeTur)
                        and not (norm_ad in ("en_buyuk", "en_kucuk") and len(arg_turleri) != 1))
        self._not(dugum, "kume_listesi", kume_listesi)
        if kume_listesi:
            arg_turleri = [ListeTur(arg_turleri[0].hucre)] + list(arg_turleri[1:])

        if norm_ad in ("yaz", "yazdir"):
            self._not(dugum, "cagri_turu", "yerlesik_yazdir")
            return BosDegerTur()

        if norm_ad == "hata_yaz":
            self._not(dugum, "cagri_turu", "yerlesik_hata_yaz")
            return BosDegerTur()

        if norm_ad == "bos_mu":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_bos_mu")
            return MantikTur()

        if hedef_adi == IC_COZ_DENETLE:
            # Çoklu atamada çözme: kaynak dizi ya da metin olmalı, uzunluk çalışma anında denetlenir
            k_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(k_ic) or isinstance(k_ic, (ListeTur, MetinTur))):
                raise TurCikarimHatasi(f"çoklu atamada {arg_turleri[0]} türü çözülemez (yalnız dizi ve metin)", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "ic_coz_denetle")
            return BosDegerTur()

        if hedef_adi == IC_ARALIK_ESLES:
            # Seçim aralığı: uçların ve hedefin türü derleme anında bellidir (belki türleri desteklenmez)
            if any(isinstance(t, BelkiTur) for t in arg_turleri):
                raise TurCikarimHatasi("seçim aralığında boş olabilen değer derlemede desteklenmiyor", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "ic_aralik_esles")
            return MantikTur()

        if norm_ad == "deger_al":
            arg_sayisi(1)
            t = arg_turleri[0]
            self._not(dugum, "cagri_turu", "yerlesik_deger_al")
            if isinstance(t, BosDegerTur):
                return BosTur()
            return belkisiz(t)

        if norm_ad == "uzunluk":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (MetinTur, ListeTur, SozlukTur, KayitSozlukTur, KumeTur))):
                raise TurCikarimHatasi(f"{t} türünün uzunluğu bulunamaz", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_uzunluk")
            return TamTur()

        if norm_ad == "ekle":
            arg_sayisi(2)
            liste_tur, elem_tur = arg_turleri
            liste_ic = belkisiz(liste_tur)
            if isinstance(liste_ic, KumeTur):
                self._kume_elemani_denetle(elem_tur, dugum)
                liste_ic.hucre.genislet(elem_tur, dugum)
            elif isinstance(liste_ic, ListeTur):
                liste_ic.hucre.genislet(elem_tur, dugum)
            elif not self._bilinmiyor_mu(liste_ic):
                raise TurCikarimHatasi(f"'ekle' bir liste ister, {liste_tur} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_ekle")
            return liste_ic

        if norm_ad in ("cikar", "sil"):
            arg_sayisi(1, 2)
            kol_tur = arg_turleri[0]
            kol_ic = belkisiz(kol_tur)
            self._not(dugum, "cagri_turu", "yerlesik_cikar")
            if isinstance(kol_ic, KumeTur):
                # yerlesik_cikar: kümeden elemanı siler ve aranan değeri döndürür; yoksa yorumlayıcının iletisiyle durur
                if len(arg_turleri) != 2:
                    raise TurCikarimHatasi(f"'{hedef_adi}' kümede derlemede çıkarılacak elemanla kullanılır", satir=dugum.satir)
                self._kume_elemani_denetle(arg_turleri[1], dugum)
                kol_ic.hucre.genislet(arg_turleri[1], dugum)
                return arg_turleri[1]
            if isinstance(kol_ic, SozlukTur):
                if len(arg_turleri) == 2:
                    if not anahtar_olabilir_mi(arg_turleri[1]):
                        raise TurCikarimHatasi(f"sözlük anahtarı olarak {arg_turleri[1]} türü kullanılamaz", satir=dugum.satir)
                    kol_ic.hucre.kok().anahtar_hucre.genislet(arg_turleri[1], dugum)
                else:
                    kol_ic.hucre.kok().anahtar_hucre.genislet(TamTur(), dugum)
                return kol_ic.deger_turu
            if len(arg_turleri) == 2:
                self._tam_baglami(arg_turleri[1], "Dizi sırası", dugum)
            if isinstance(kol_ic, ListeTur):
                return kol_ic.eleman_turu
            if self._bilinmiyor_mu(kol_ic):
                return BosTur()
            raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca liste ve sözlükle desteklenir, {kol_tur} verildi", satir=dugum.satir)

        if norm_ad == "al":
            arg_sayisi(2, 3)
            t_soz = arg_turleri[0]
            s_ic = belkisiz(t_soz)
            t_anah = arg_turleri[1]
            t_vars = arg_turleri[2] if len(arg_turleri) == 3 else BosDegerTur()
            self._not(dugum, "cagri_turu", "yerlesik_al")
            if isinstance(s_ic, KayitSozlukTur):
                if isinstance(arg_dugumleri[1], MetinDugumu):
                    bul = s_ic.alan_bul(arg_dugumleri[1].deger)
                    if bul is not None:
                        self._not(dugum, "al_kesin_yok", False)
                        return bul[1]
                    self._not(dugum, "al_kesin_yok", True)
                    return t_vars
                raise TurCikarimHatasi(
                    f"'al' '{s_ic.ad}' sözlüğünde sabit anahtar ister",
                    satir=dugum.satir,
                )
            if isinstance(s_ic, SozlukTur):
                if not anahtar_olabilir_mi(t_anah):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {t_anah} türü kullanılamaz", satir=dugum.satir)
                ka_tur = s_ic.anahtar_turu
                if isinstance(ka_tur, BosTur) or self._kesin_ayrik_mi(t_anah, ka_tur) or (
                    isinstance(t_anah, BosDegerTur) and not isinstance(ka_tur, (BosDegerTur, BelkiTur))
                ):
                    self._not(dugum, "al_kesin_yok", True)
                    return t_vars
                self._esitlik_uyumu(t_anah, ka_tur, dugum)
                self._not(dugum, "al_kesin_yok", False)
                return tur_birlestir(s_ic.deger_turu, t_vars, dugum=dugum)
            if self._bilinmiyor_mu(s_ic):
                if not anahtar_olabilir_mi(t_anah):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {t_anah} türü kullanılamaz", satir=dugum.satir)
                self._not(dugum, "al_kesin_yok", True)
                return t_vars
            raise TurCikarimHatasi(f"'{hedef_adi}' ilk argüman olarak sözlük ister, {t_soz} verildi", satir=dugum.satir)

        if norm_ad in ("anahtarlar", "degerler"):
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if isinstance(t_ic, KayitSozlukTur):
                if norm_ad == "anahtarlar":
                    return self._yeni_liste(dugum, MetinTur())
                raise TurCikarimHatasi(f"'değerler' karma türlü '{t_ic.ad}' sözlüğünde derlemede desteklenmiyor", satir=dugum.satir)
            if isinstance(t_ic, SozlukTur):
                return self._yeni_liste(dugum, t_ic.anahtar_turu if norm_ad == "anahtarlar" else t_ic.deger_turu)
            if self._bilinmiyor_mu(t_ic):
                return self._yeni_liste(dugum, BosTur())
            raise TurCikarimHatasi(f"'{hedef_adi}' bir sözlük ister, {t} verildi", satir=dugum.satir)

        if norm_ad == "toplam":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", "yerlesik_toplam")
            if isinstance(t_ic, ListeTur):
                et = t_ic.eleman_turu
                if self._bilinmiyor_mu(et):
                    return BosTur() if not self.bilinmeyen_tam else TamTur()
                if isinstance(et, KESIRLI_SAYI_TURLERI):
                    return et
                raise TurCikarimHatasi(f"'toplam' işlevi yalnızca sayılarla çalışır, {et} verildi", satir=dugum.satir)
            if self._bilinmiyor_mu(t_ic):
                return BosTur()
            raise TurCikarimHatasi(f"'toplam' bir sayı listesi ister, {t} verildi", satir=dugum.satir)

        if norm_ad in ("en_buyuk", "en_kucuk"):
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if len(arg_turleri) == 1:
                t = arg_turleri[0]
                t_ic = belkisiz(t)
                if isinstance(t_ic, ListeTur):
                    et = t_ic.eleman_turu
                    if self._bilinmiyor_mu(et):
                        return BosTur() if not self.bilinmeyen_tam else TamTur()
                    if isinstance(et, KESIRLI_SAYI_TURLERI):
                        return et
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayı listesiyle desteklenir", satir=dugum.satir)
                if self._bilinmiyor_mu(t_ic):
                    return BosTur()
                raise TurCikarimHatasi(f"'{hedef_adi}' tek bir liste ya da iki sayı alır", satir=dugum.satir)
            if len(arg_turleri) != 2:
                raise TurCikarimHatasi(
                    f"'{hedef_adi}' tek bir liste ya da iki sayı alır; {len(arg_turleri)} argüman verildi", satir=dugum.satir)
            sonuc = None
            for t in arg_turleri:
                if self._bilinmiyor_mu(t):
                    if not self.bilinmeyen_tam:
                        return BosTur()
                    t = TamTur()
                if not isinstance(t, KESIRLI_SAYI_TURLERI):
                    raise TurCikarimHatasi(f"'{hedef_adi}' sayı ya da tek bir liste ister, {t} verildi", satir=dugum.satir)
                sonuc = tur_birlestir(sonuc, t, dugum=dugum)
            return sonuc

        if norm_ad == "mutlak":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi("mutlak değer için bir sayı gereklidir", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_mutlak")
            return t_ic

        if norm_ad == "karekok":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi("karekök için bir sayı gereklidir", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_karekok")
            return GercekTur()

        if norm_ad in ("cift_mi", "tek_mi"):
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' bir sayı ister, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MantikTur()

        if norm_ad == "metin":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_metin")
            return MetinTur()

        if norm_ad == "sayi":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", "yerlesik_sayi")
            if self._bilinmiyor_mu(t_ic):
                return BosTur()
            if isinstance(t_ic, SAYI_TURLERI):
                return t_ic
            if isinstance(t_ic, (MetinTur, KesirTur, DegerTur)):
                # yerlesik_sayi gibi: noktasız metin tam, noktalı metin ondalık (çalışma anında etiketli); kesir
                # _kesir_ondalik ile gerçek sayı olur (kalansızsa tam); CSV değeri sayıysa kendisi, metinse çözülür
                return GercekTur()
            raise TurCikarimHatasi(f"{t} türü derlemede sayıya dönüştürülemiyor", satir=dugum.satir)

        if norm_ad == "kesir":
            # yerlesik_kesir: kesir(sayı | "3/4"), kesir(pay, payda); tür hataları çalışma anında yorumlayıcının iletisiyle
            arg_sayisi(1, 2)
            if len(arg_turleri) == 1:
                t_ic = belkisiz(arg_turleri[0])
                if isinstance(t_ic, (IslevTur, KalipTur)):
                    raise TurCikarimHatasi(f"'kesir' derlemede sayı ya da metin bekler, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_kesir")
            return KesirTur()

        if norm_ad in ("pay", "payda"):
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if isinstance(t_ic, (IslevTur, KalipTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede sayı bekler, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return TamTur()

        if norm_ad == "kesir_mi":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_kesir_mi")
            return MantikTur()

        if norm_ad == "kume":
            # yerlesik_kume: küme(), küme(dizi | metin | sözlük | küme); yeni küme (kaynakla öğe hücresi paylaşılmaz)
            arg_sayisi(0, 1)
            self._not(dugum, "cagri_turu", "yerlesik_kume")
            if not arg_turleri:
                return self._yeni_kume(dugum)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if isinstance(t, BosDegerTur):
                return self._yeni_kume(dugum)  # küme(boş) boş kümedir (kaynak verilmemiş sayılır)
            if isinstance(t, BelkiTur):
                raise TurCikarimHatasi("'küme' boş olabilen değerle derlemede desteklenmiyor", satir=dugum.satir)
            if isinstance(t_ic, (ListeTur, KumeTur)):
                return self._yeni_kume(dugum, None if self._bilinmiyor_mu(t_ic.eleman_turu) else t_ic.eleman_turu)
            if isinstance(t_ic, MetinTur):
                return self._yeni_kume(dugum, MetinTur())
            if isinstance(t_ic, SozlukTur):
                return self._yeni_kume(dugum, None if self._bilinmiyor_mu(t_ic.anahtar_turu) else t_ic.anahtar_turu)
            if self._bilinmiyor_mu(t_ic):
                return self._yeni_kume(dugum)
            raise TurCikarimHatasi(f"'küme' derlemede dizi, metin, sözlük ya da küme bekler, {t} verildi", satir=dugum.satir)

        if norm_ad in ("birlesim", "kesisim", "fark", "alt_kume_mi"):
            arg_sayisi(2)
            a_t, b_t = arg_turleri
            for t in (a_t, b_t):
                if not (isinstance(t, KumeTur) or self._bilinmiyor_mu(t)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede iki küme ister, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if not (isinstance(a_t, KumeTur) and isinstance(b_t, KumeTur)):
                return MantikTur() if norm_ad == "alt_kume_mi" else self._yeni_kume(dugum)
            if norm_ad == "birlesim":
                # Yeni küme iki kaynağın öğe türlerini taşır; kaynaklar birbirine takma ad olmaz
                km = self._yeni_kume(dugum)
                for t in (a_t, b_t):
                    if not self._bilinmiyor_mu(t.eleman_turu):
                        km.hucre.genislet(t.eleman_turu, dugum)
                return km
            # A'nın öğeleri B'de aranır: iki küme aynı öğe türünde tutulur (tam ile gerçek gibi temsil genişlemesi)
            tur_birlestir(a_t, b_t, dugum=dugum)
            if norm_ad == "alt_kume_mi":
                return MantikTur()
            return self._yeni_kume(dugum, None if self._bilinmiyor_mu(a_t.eleman_turu) else a_t.eleman_turu)

        if norm_ad == "kume_mi":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_kume_mi")
            return MantikTur()

        if norm_ad in ("csv_oku", "csv_coz"):
            # Başlık satırı anahtar olan sözlüklerin dizisi; alanlar boş, sayı ya da metin (değer türü)
            arg_sayisi(1, 2)
            if not (isinstance(arg_turleri[0], MetinTur) or self._bilinmiyor_mu(arg_turleri[0])):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede metin bekler, {arg_turleri[0]} verildi", satir=dugum.satir)
            if len(arg_turleri) > 1 and not isinstance(arg_turleri[1], (MetinTur, BosDegerTur, BosTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' ayracı derlemede metin olmalı, {arg_turleri[1]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return self._yeni_liste(dugum, self._yeni_sozluk(dugum, MetinTur(), DegerTur()))

        if norm_ad == "grafik_ciz":
            # yerlesik_grafik_ciz(veri, genişlik=40, başlık=boş): sözlük ya da dizi; değer türü hataları çalışma anında
            arg_sayisi(1, 2, 3)
            v_t = arg_turleri[0]
            if not (isinstance(v_t, (ListeTur, SozlukTur)) or self._bilinmiyor_mu(v_t)):
                raise TurCikarimHatasi(f"'grafik_çiz' derlemede sözlük ya da dizi bekler, {v_t} verildi", satir=dugum.satir)
            if len(arg_turleri) > 1:
                g_t = arg_turleri[1]
                if not (isinstance(belkisiz(g_t), KESIRLI_SAYI_TURLERI) or isinstance(g_t, BosDegerTur)
                        or self._bilinmiyor_mu(g_t)):
                    raise TurCikarimHatasi(f"'grafik_çiz' genişliği derlemede sayı olmalı, {g_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_grafik_ciz")
            return BosDegerTur()

        if norm_ad in ("oku", "girdi", "sayi_oku"):
            # yerlesik_oku: input(str(mesaj)); istem metin ya da tam olabilir (str(tam) yazımı aynı)
            arg_sayisi(0, 1)
            if arg_turleri and not (self._bilinmiyor_mu(arg_turleri[0]) or isinstance(arg_turleri[0], (MetinTur, TamTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' istemi derlemede metin ya da tam sayı olmalı, {arg_turleri[0]} verildi", satir=dugum.satir)
            if norm_ad == "sayi_oku":
                self._not(dugum, "cagri_turu", "yerlesik_sayi_oku")
                return GercekTur()  # yerlesik_sayi gibi: tam ya da ondalık
            self._not(dugum, "cagri_turu", "yerlesik_oku")
            return MetinTur()

        if norm_ad == "rastgele":
            arg_sayisi(2)
            for t in arg_turleri:
                self._tam_baglami(t, "'rastgele' sınırı", dugum)
            self._not(dugum, "cagri_turu", "yerlesik_rastgele")
            return TamTur()

        if norm_ad == "aralik":
            arg_sayisi(2, 3)
            for i, t in enumerate(arg_turleri):
                self._tam_baglami(t, "Aralık parametresi", dugum)
            self._not(dugum, "cagri_turu", "yerlesik_aralik")
            return self._yeni_liste(dugum, TamTur())

        if norm_ad in ("esle", "suz", "suzul"):
            arg_sayisi(2)
            kol_t, fn_t = arg_turleri
            kol_ic, fn_ic = belkisiz(kol_t), belkisiz(fn_t)
            if norm_ad == "suzul":
                if isinstance(kol_ic, ListeTur):
                    elem = kol_ic.eleman_turu
                elif self._bilinmiyor_mu(kol_ic):
                    elem = BosTur()
                else:
                    raise TurCikarimHatasi(f"'süzül' yalnızca liste ile çalışır, {kol_t} verildi", satir=dugum.satir)
            else:
                if isinstance(kol_ic, ListeTur):
                    elem = kol_ic.eleman_turu
                elif isinstance(kol_ic, MetinTur):
                    elem = MetinTur()
                elif self._bilinmiyor_mu(kol_ic):
                    elem = BosTur()
                else:
                    raise TurCikarimHatasi(f"'{hedef_adi}' liste ya da metin ister, {kol_t} verildi", satir=dugum.satir)
            if isinstance(fn_ic, IslevTur):
                if fn_ic.param_sayisi != 1:
                    raise TurCikarimHatasi(f"'{hedef_adi}' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi", satir=dugum.satir)
                fn_ic.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
                donus_elem = fn_ic.donus_turu
            elif self._bilinmiyor_mu(fn_ic):
                donus_elem = BosTur()
            else:
                raise TurCikarimHatasi(f"'{hedef_adi}' ikinci argüman olarak işlev ister, {fn_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad == "esle":
                return self._yeni_liste(dugum, donus_elem)
            if norm_ad == "suz":
                return self._yeni_liste(dugum, elem)
            return kol_ic

        if norm_ad in ("hepsi_mi", "herhangi_mi"):
            arg_sayisi(1, 2)
            kol_t = arg_turleri[0]
            kol_ic = belkisiz(kol_t)
            if isinstance(kol_ic, ListeTur):
                elem = kol_ic.eleman_turu
            elif isinstance(kol_ic, MetinTur):
                elem = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                elem = BosTur()
            else:
                raise TurCikarimHatasi(f"'{hedef_adi}' liste ya da metin ister, {kol_t} verildi", satir=dugum.satir)
            if len(arg_turleri) == 2 and not isinstance(arg_turleri[1], BosDegerTur):
                fn_t = arg_turleri[1]
                fn_ic = belkisiz(fn_t)
                if isinstance(fn_ic, IslevTur):
                    if fn_ic.param_sayisi != 1:
                        raise TurCikarimHatasi(f"'{hedef_adi}' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi", satir=dugum.satir)
                    fn_ic.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
                elif not self._bilinmiyor_mu(fn_ic):
                    raise TurCikarimHatasi(f"'{hedef_adi}' ikinci argüman olarak işlev ister, {fn_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MantikTur()

        # ---- Aşama 3.1b: sırala, büyük_harf, küçük_harf ----
        if norm_ad == "sirala":
            arg_sayisi(1, 2, 3)
            kol_t = arg_turleri[0]
            kol_ic = belkisiz(kol_t)
            if isinstance(kol_ic, ListeTur):
                elem = kol_ic.eleman_turu
            elif isinstance(kol_ic, MetinTur):
                elem = MetinTur()
            elif isinstance(kol_ic, SozlukTur) or self._bilinmiyor_mu(kol_ic):
                elem = BosTur()
            else:
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede liste ya da metinle desteklenir, {kol_t} verildi", satir=dugum.satir)
            anahtar_fn = None
            if len(arg_turleri) >= 2:
                t2 = arg_turleri[1]
                if isinstance(t2, MantikTur) and len(arg_turleri) == 2:
                    pass  # sırala(l, doğru): ikinci argüman ters bayrağıdır
                elif isinstance(t2, IslevTur):
                    if t2.param_sayisi != 1:
                        raise TurCikarimHatasi(f"'{hedef_adi}' anahtarı tek parametreli bir işlev olmalı, {t2.param_sayisi} parametreli verildi", satir=dugum.satir)
                    t2.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
                    anahtar_fn = t2
                elif isinstance(t2, BosDegerTur) or self._bilinmiyor_mu(t2):
                    pass
                else:
                    raise TurCikarimHatasi(f"'{hedef_adi}' ikinci argümanı derlemede işlev ya da mantık değeri olmalı, {t2} verildi", satir=dugum.satir)
            sirali_tur = anahtar_fn.donus_turu if anahtar_fn is not None else elem
            if not (self._bilinmiyor_mu(sirali_tur) or isinstance(sirali_tur, (TamTur, GercekTur, KesirTur, MetinTur, MantikTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayı, metin ya da mantık değerlerine göre sıralayabilir, {sirali_tur} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_sirala")
            return self._yeni_liste(dugum, elem if not isinstance(kol_ic, SozlukTur) else None)

        if norm_ad in ("buyuk_harf", "kucuk_harf"):
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, MetinTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca metinle desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MetinTur()

        if norm_ad == "ek":
            # Aşama 3.1c: Türkçe ses uyumuyla ek; ayrıştırıcı "{x:den}" parçasını da ek(x, "den") çağrısına çevirir
            arg_sayisi(2)
            t_deger, t_ad = belkisiz(arg_turleri[0]), belkisiz(arg_turleri[1])
            if not (self._bilinmiyor_mu(t_deger) or isinstance(t_deger, (TamTur, GercekTur, KesirTur, MetinTur, MantikTur, BosDegerTur, DegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayı, metin ya da mantık değerine ek getirir, {arg_turleri[0]} verildi", satir=dugum.satir)
            if not (self._bilinmiyor_mu(t_ad) or isinstance(t_ad, MetinTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede ek adı olarak yalnızca metin alır, {arg_turleri[1]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_ek")
            return MetinTur()

        # ---- Aşama 3.1a: basit yerleşikler (yerlesik.py ile birebir; tür ya da sabit gerekiyorsa açık ret) ----
        if norm_ad == "tur":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_tur")
            return MetinTur()

        if norm_ad == "dogrula":
            arg_sayisi(1, 2)
            self._not(dugum, "cagri_turu", "yerlesik_dogrula")
            return BosDegerTur()

        if norm_ad == "hata_firlat":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_hata_firlat")
            return BosDegerTur()

        if norm_ad in ("ters", "ekli"):
            arg_sayisi(1) if norm_ad == "ters" else arg_sayisi(2)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad == "ters" and isinstance(t_ic, MetinTur):
                return MetinTur()
            if isinstance(t_ic, ListeTur):
                sonuc = self._yeni_liste(dugum, t_ic.eleman_turu)
                if norm_ad == "ekli":
                    sonuc.hucre.genislet(arg_turleri[1], dugum)
                return sonuc
            if self._bilinmiyor_mu(t_ic):
                return self._yeni_liste(dugum, arg_turleri[1] if norm_ad == "ekli" else None)
            raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca liste{' ve metin' if norm_ad == 'ters' else ''}le desteklenir, {t} verildi", satir=dugum.satir)

        if norm_ad == "kirp":
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, MetinTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca metinle desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_kirp")
            return MetinTur()

        if norm_ad == "bicimle":
            arg_sayisi(1, 2, 3, 4)
            if isinstance(arg_turleri[0], BelkiTur):
                raise TurCikarimHatasi("'biçimle' boş olabilen değerle derlemede desteklenmiyor", satir=dugum.satir)
            beklenen = (None, (TamTur, BosDegerTur), (TamTur,), (MetinTur, BosDegerTur))
            adlar = (None, "basamağı", "genişliği", "hizala değeri")
            for i in range(1, len(arg_turleri)):
                t = arg_turleri[i]
                if not (self._bilinmiyor_mu(t) or isinstance(t, beklenen[i])):
                    raise TurCikarimHatasi(f"'biçimle' {adlar[i]} derlemede {t} türüyle desteklenmiyor", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_bicimle")
            return MetinTur()

        if norm_ad == "yuvarla":
            arg_sayisi(1, 2)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            basamak = 0
            if len(arg_dugumleri) == 2:
                basamak = _sabit_tam_degeri(arg_dugumleri[1])
                if basamak is None:
                    raise TurCikarimHatasi("'yuvarla' basamağı derlemede sabit bir tam sayı olmalı", satir=dugum.satir)
                if not -1000 <= basamak <= 1000:
                    raise TurCikarimHatasi("'yuvarla' basamağı derlemede -1000 ile 1000 arasında olmalı", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_yuvarla")
            self._not(dugum, "yuvarla_basamak", basamak)
            return TamTur() if basamak <= 0 else GercekTur()

        if norm_ad in ("ortalama", "carpim"):
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if isinstance(t_ic, ListeTur):
                et = t_ic.eleman_turu
                if self._bilinmiyor_mu(et):
                    return GercekTur() if norm_ad == "ortalama" else (BosTur() if not self.bilinmeyen_tam else TamTur())
                if isinstance(et, KesirTur):
                    return et  # kesir listesinin ortalaması da kesirdir (toplam / uzunluk)
                if isinstance(et, SAYI_TURLERI):
                    return GercekTur() if norm_ad == "ortalama" else et
                raise TurCikarimHatasi(f"'{hedef_adi}' işlevi yalnızca sayılarla çalışır, {et} verildi", satir=dugum.satir)
            if self._bilinmiyor_mu(t_ic):
                return GercekTur() if norm_ad == "ortalama" else BosTur()
            raise TurCikarimHatasi(f"'{hedef_adi}' bir sayı listesi ister, {t} verildi", satir=dugum.satir)

        if norm_ad in ("taban", "tavan"):
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return TamTur()

        if norm_ad in ("pozitif_mi", "negatif_mi", "asal_mi"):
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MantikTur()

        if norm_ad in ("tam_mi", "sayi_mi", "metin_mi", "dizi_mi", "sozluk_mu", "mantik_mi"):
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MantikTur()

        if norm_ad in ("bol", "birlestir", "degistir", "baslar_mi", "biter_mi"):
            beklenen = {"bol": (1, 2), "birlestir": (1, 2), "degistir": (3,), "baslar_mi": (2,), "biter_mi": (2,)}[norm_ad]
            arg_sayisi(*beklenen)
            ilk = belkisiz(arg_turleri[0])
            # Python str(ayraç/parça) ile metne çevirir: metin ve tam sayı birebir; başkaları derlemede reddedilir
            for t, a in zip(arg_turleri[1:], arg_dugumleri[1:]):
                t2 = belkisiz(t)
                bos_olabilir = norm_ad == "bol"
                if not (self._bilinmiyor_mu(t2) or isinstance(t2, MetinTur) or (isinstance(t2, TamTur) and norm_ad != "bol")
                        or (bos_olabilir and isinstance(t, BosDegerTur))):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca metin (ya da tam sayı) parçalarla desteklenir, {t} verildi", satir=a.satir)
                if isinstance(t, BelkiTur) and norm_ad != "bol":
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede boş olabilen parçayla desteklenmiyor", satir=a.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad == "birlestir":
                if not (self._bilinmiyor_mu(ilk) or isinstance(ilk, ListeTur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' bir liste ister, {arg_turleri[0]} verildi", satir=dugum.satir)
                return MetinTur()
            if norm_ad in ("baslar_mi", "biter_mi"):
                return MantikTur()
            if not (self._bilinmiyor_mu(ilk) or isinstance(ilk, MetinTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca metinle desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            if norm_ad == "bol":
                return self._yeni_liste(dugum, MetinTur())
            return MetinTur()

        # ---- Aşama 3.4: içerir_mi, sayı_yaz, yazıdan_sayı, tekil/tekilleş, terslen/temizlen/sıralan, dosya_* ----
        if norm_ad == "icerir_mi":
            arg_sayisi(2)
            hedef_t, aranan_t = arg_turleri[0], arg_turleri[1]
            hedef_ic = belkisiz(hedef_t)
            if isinstance(hedef_ic, MetinTur):
                if not (self._bilinmiyor_mu(aranan_t) or isinstance(aranan_t, MetinTur)):
                    raise TurCikarimHatasi(
                        f"metnin içinde yalnızca metin aranabilir, {aranan_t} verildi",
                        satir=dugum.satir,
                    )
            elif isinstance(hedef_ic, ListeTur):
                elem_t = hedef_ic.eleman_turu
                if not self._bilinmiyor_mu(elem_t) and not self._kesin_ayrik_mi(aranan_t, elem_t):
                    self._esitlik_uyumu(aranan_t, elem_t, dugum)
            elif isinstance(hedef_ic, KayitSozlukTur):
                if not anahtar_olabilir_mi(aranan_t):
                    raise TurCikarimHatasi(
                        f"sözlük anahtarı olarak {aranan_t} türü aranamaz",
                        satir=dugum.satir,
                    )
            elif isinstance(hedef_ic, SozlukTur):
                if not anahtar_olabilir_mi(aranan_t):
                    raise TurCikarimHatasi(
                        f"sözlük anahtarı olarak {aranan_t} türü aranamaz",
                        satir=dugum.satir,
                    )
                anahtar_t = hedef_ic.anahtar_turu
                if not self._bilinmiyor_mu(anahtar_t) and not self._kesin_ayrik_mi(aranan_t, anahtar_t):
                    self._esitlik_uyumu(aranan_t, anahtar_t, dugum)
            self._not(dugum, "cagri_turu", "yerlesik_icerir_mi")
            return MantikTur()

        if norm_ad in ("sayi_yaz", "sayi_okunusu"):
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_sayi_yaz")
            return MetinTur()

        if norm_ad == "yazidan_sayi":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_yazidan_sayi")
            return GercekTur()

        if norm_ad in ("tekil", "tekilles"):
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if isinstance(t_ic, ListeTur):
                if norm_ad == "tekil":
                    return self._yeni_liste(dugum, t_ic.eleman_turu)
                return t_ic
            if self._bilinmiyor_mu(t_ic):
                return self._yeni_liste(dugum) if norm_ad == "tekil" else BosTur()
            return self._yeni_liste(dugum)

        if norm_ad == "terslen":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", "yerlesik_terslen")
            if isinstance(t_ic, ListeTur):
                return t_ic
            if self._bilinmiyor_mu(t_ic):
                return BosTur()
            return self._yeni_liste(dugum)

        if norm_ad == "temizlen":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", "yerlesik_temizlen")
            if isinstance(t_ic, (ListeTur, SozlukTur)):
                return t_ic
            if self._bilinmiyor_mu(t_ic):
                return BosTur()
            return self._yeni_liste(dugum)

        if norm_ad == "siralan":
            arg_sayisi(1, 2, 3)
            kol_t = arg_turleri[0]
            kol_ic = belkisiz(kol_t)
            self._not(dugum, "cagri_turu", "yerlesik_siralan")
            if isinstance(kol_ic, ListeTur):
                elem = kol_ic.eleman_turu
            elif self._bilinmiyor_mu(kol_ic):
                elem = BosTur()
            else:
                return self._yeni_liste(dugum)
            anahtar_fn = None
            if len(arg_turleri) >= 2:
                t2 = arg_turleri[1]
                if isinstance(t2, MantikTur) and (len(arg_turleri) == 2 or isinstance(arg_turleri[2], BosDegerTur)):
                    pass
                elif isinstance(t2, IslevTur):
                    if t2.param_sayisi != 1:
                        raise TurCikarimHatasi(
                            f"'{hedef_adi}' anahtarı tek parametreli bir işlev olmalı, {t2.param_sayisi} parametreli verildi",
                            satir=dugum.satir,
                        )
                    t2.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
                    anahtar_fn = t2
                elif isinstance(t2, BosDegerTur) or self._bilinmiyor_mu(t2):
                    pass
                else:
                    raise TurCikarimHatasi(
                        f"'{hedef_adi}' ikinci argümanı derlemede işlev ya da mantık değeri olmalı, {t2} verildi",
                        satir=dugum.satir,
                    )
            sirali_tur = anahtar_fn.donus_turu if anahtar_fn is not None else elem
            if not (self._bilinmiyor_mu(sirali_tur) or isinstance(sirali_tur, (TamTur, GercekTur, KesirTur, MetinTur, MantikTur))):
                raise TurCikarimHatasi(
                    f"'{hedef_adi}' derlemede yalnızca sayı, metin ya da mantık değerlerine göre sıralayabilir, {sirali_tur} verildi",
                    satir=dugum.satir,
                )
            return kol_ic if isinstance(kol_ic, ListeTur) else BosTur()

        if norm_ad in ("dosya_oku", "dosya_yaz", "dosya_ekle", "dosya_var_mi", "dosya_sil", "petek_oku", "petek_yaz"):
            kanonik_dosya = {"petek_oku": "dosya_oku", "petek_yaz": "dosya_yaz"}.get(norm_ad, norm_ad)
            if kanonik_dosya in ("dosya_yaz", "dosya_ekle"):
                arg_sayisi(2)
            else:
                arg_sayisi(1)
            yol_t = arg_turleri[0]
            yol_ic = belkisiz(yol_t)
            if kanonik_dosya != "dosya_var_mi":
                if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                    raise TurCikarimHatasi(
                        f"'{hedef_adi}' dosya yolu olarak metin ister, {yol_t} verildi",
                        satir=dugum.satir,
                    )
            self._not(dugum, "cagri_turu", f"yerlesik_{kanonik_dosya}")
            return MetinTur() if kanonik_dosya == "dosya_oku" else MantikTur()

        # ---- Sistem yerleşikleri: ikili dosya, klasör, bilgi, kopyala/taşı, süreç, dış komut ----
        if norm_ad == "dosya_bayt_oku":
            arg_sayisi(1)
            yol_t = arg_turleri[0]
            yol_ic = belkisiz(yol_t)
            if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' dosya yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_dosya_bayt_oku")
            return self._yeni_liste(dugum, TamTur())

        if norm_ad == "dosya_bayt_yaz":
            arg_sayisi(2)
            yol_t, bayt_t = arg_turleri[0], arg_turleri[1]
            yol_ic, bayt_ic = belkisiz(yol_t), belkisiz(bayt_t)
            if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' dosya yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            if not (self._bilinmiyor_mu(bayt_ic) or isinstance(bayt_ic, (ListeTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' bayt listesi ister, {bayt_t} verildi", satir=dugum.satir)
            if isinstance(bayt_ic, ListeTur):
                el_ic = belkisiz(bayt_ic.eleman_turu)
                if not (self._bilinmiyor_mu(el_ic) or isinstance(el_ic, SAYI_TURLERI)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' tam sayı bayt listesi ister, {bayt_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_dosya_bayt_yaz")
            return MantikTur()

        if norm_ad == "bayttan_metin":
            arg_sayisi(1)
            bayt_t = arg_turleri[0]
            bayt_ic = belkisiz(bayt_t)
            if not (self._bilinmiyor_mu(bayt_ic) or isinstance(bayt_ic, (ListeTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' bayt listesi ister, {bayt_t} verildi", satir=dugum.satir)
            if isinstance(bayt_ic, ListeTur):
                el_ic = belkisiz(bayt_ic.eleman_turu)
                if not (self._bilinmiyor_mu(el_ic) or isinstance(el_ic, SAYI_TURLERI)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' tam sayı bayt listesi ister, {bayt_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_bayttan_metin")
            return MetinTur()

        if norm_ad == "klasor_listele":
            arg_sayisi(0, 1)
            if arg_turleri:
                yol_t = arg_turleri[0]
                yol_ic = belkisiz(yol_t)
                if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                    raise TurCikarimHatasi(f"'{hedef_adi}' klasör yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_klasor_listele")
            return self._yeni_liste(dugum, MetinTur())

        if norm_ad == "klasor_olustur":
            arg_sayisi(1)
            yol_t = arg_turleri[0]
            yol_ic = belkisiz(yol_t)
            if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' klasör yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_klasor_olustur")
            return MantikTur()

        if norm_ad == "dosya_bilgisi":
            arg_sayisi(1)
            yol_t = arg_turleri[0]
            yol_ic = belkisiz(yol_t)
            if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' dosya yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_dosya_bilgisi")
            return DOSYA_BILGISI_TUR

        if norm_ad in ("dosya_kopyala", "dosya_tasi"):
            arg_sayisi(2)
            for yol_t in arg_turleri:
                yol_ic = belkisiz(yol_t)
                if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                    raise TurCikarimHatasi(f"'{hedef_adi}' dosya yolu olarak metin ister, {yol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return MantikTur()

        if norm_ad == "argumanlar":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_argumanlar")
            return self._yeni_liste(dugum, MetinTur())

        if norm_ad == "ortam_al":
            arg_sayisi(1, 2)
            ad_t = arg_turleri[0]
            ad_ic = belkisiz(ad_t)
            if not (self._bilinmiyor_mu(ad_ic) or isinstance(ad_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' ortam değişkeni adı olarak metin ister, {ad_t} verildi", satir=dugum.satir)
            t_vars = arg_turleri[1] if len(arg_turleri) == 2 else BosDegerTur()
            self._not(dugum, "cagri_turu", "yerlesik_ortam_al")
            return tur_birlestir(MetinTur(), t_vars, dugum=dugum)

        if norm_ad == "cikis":
            arg_sayisi(0, 1)
            if arg_turleri:
                k_t = arg_turleri[0]
                k_ic = belkisiz(k_t)
                if not (self._bilinmiyor_mu(k_ic) or isinstance(k_ic, KESIRLI_SAYI_TURLERI)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' çıkış kodu olarak tam sayı ister, {k_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_cikis")
            return BosDegerTur()

        if norm_ad == "komut_calistir":
            arg_sayisi(1, 2)
            k_t = arg_turleri[0]
            k_ic = belkisiz(k_t)
            if not (self._bilinmiyor_mu(k_ic) or isinstance(k_ic, (ListeTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' metin listesi ister, {k_t} verildi", satir=dugum.satir)
            if isinstance(k_ic, ListeTur):
                el_ic = belkisiz(k_ic.eleman_turu)
                if not (self._bilinmiyor_mu(el_ic) or isinstance(el_ic, MetinTur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' metin listesi ister, {k_t} verildi", satir=dugum.satir)
            if len(arg_turleri) == 2:
                z_t = arg_turleri[1]
                z_ic = belkisiz(z_t)
                if not (self._bilinmiyor_mu(z_ic) or isinstance(z_ic, (TamTur, GercekTur, KesirTur, BosDegerTur))):
                    raise TurCikarimHatasi(f"'{hedef_adi}' zaman aşımı olarak sayı ister, {z_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_komut_calistir")
            return KOMUT_SONUCU_TUR

        # ---- Aşama 4.1: metin kodlama, trigonometri, yakın_mı, kes_*, bit_*, zaman/bekle, kopya/say/grupla ----
        if norm_ad in ("bayt_sayisi", "baytlar", "karakter_sayisi", "karakterler"):
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad in ("bayt_sayisi", "karakter_sayisi"):
                return TamTur()
            return self._yeni_liste(dugum, TamTur() if norm_ad == "baytlar" else MetinTur())

        if norm_ad in ("sinus", "kosinus", "tanjant"):
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return GercekTur()

        if norm_ad == "yakin_mi":
            arg_sayisi(2, 3)
            for i, t in enumerate(arg_turleri):
                t_ic = belkisiz(t)
                bos_izin = (i < 2)
                if not (
                    self._bilinmiyor_mu(t_ic)
                    or isinstance(t_ic, KESIRLI_SAYI_TURLERI)
                    or (bos_izin and isinstance(t, BosDegerTur))
                ):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayılarla desteklenir, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_yakin_mi")
            return MantikTur()

        if norm_ad in ("kes_bol", "kes_kalan"):
            arg_sayisi(2)
            for t in arg_turleri:
                t_ic = belkisiz(t)
                if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI) or isinstance(t, BosDegerTur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayılarla desteklenir, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return TamTur()

        if norm_ad in ("bit_ve", "bit_veya", "bit_ozel_veya", "bit_degil", "sola_kaydir", "saga_kaydir"):
            arg_sayisi(1) if norm_ad == "bit_degil" else arg_sayisi(2)
            for t in arg_turleri:
                t_ic = belkisiz(t)
                if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, SAYI_TURLERI) or isinstance(t, BosDegerTur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayılarla desteklenir, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            return TamTur()

        if norm_ad == "zaman":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_zaman")
            return MetinTur()

        if norm_ad == "tarih":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_tarih")
            return MetinTur()

        if norm_ad == "zaman_damgasi":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_zaman_damgasi")
            return GercekTur()

        if norm_ad == "bekle":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI) or isinstance(t, BosDegerTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_bekle")
            return BosDegerTur()

        if norm_ad == "kopya":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_kopya")
            return self._kopya_turu(dugum, arg_turleri[0])

        if norm_ad == "say":
            arg_sayisi(1, 2)
            kol_t = arg_turleri[0]
            kol_ic = belkisiz(kol_t)
            if len(arg_turleri) == 1 or isinstance(arg_turleri[1], BosDegerTur):
                self._not(dugum, "cagri_turu", "yerlesik_say")
                return TamTur()
            olcut_t = arg_turleri[1]
            olcut_ic = belkisiz(olcut_t)
            if isinstance(olcut_ic, IslevTur):
                if isinstance(kol_ic, ListeTur):
                    elem = kol_ic.eleman_turu
                elif isinstance(kol_ic, MetinTur):
                    elem = MetinTur()
                elif isinstance(kol_ic, (SozlukTur, BosDegerTur)) or self._bilinmiyor_mu(kol_ic):
                    elem = BosTur()
                else:
                    raise TurCikarimHatasi(f"'say' liste ya da metin ister, {kol_t} verildi", satir=dugum.satir)
                if olcut_ic.param_sayisi != 1:
                    raise TurCikarimHatasi(
                        f"'say' tek parametreli bir işlev ister, {olcut_ic.param_sayisi} parametreli verildi",
                        satir=dugum.satir,
                    )
                if not isinstance(kol_ic, (SozlukTur, BosDegerTur)):
                    olcut_ic.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
            elif isinstance(kol_ic, ListeTur):
                elem_t = kol_ic.eleman_turu
                if not self._bilinmiyor_mu(elem_t) and not self._kesin_ayrik_mi(olcut_ic, elem_t):
                    self._esitlik_uyumu(olcut_ic, elem_t, dugum)
            elif isinstance(kol_ic, (MetinTur, SozlukTur, BosDegerTur)) or self._bilinmiyor_mu(kol_ic):
                pass
            else:
                raise TurCikarimHatasi(f"'say' liste ya da metin ister, {kol_t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_say")
            return TamTur()

        if norm_ad == "grupla":
            arg_sayisi(2)
            kol_t, fn_t = arg_turleri[0], arg_turleri[1]
            kol_ic, fn_ic = belkisiz(kol_t), belkisiz(fn_t)
            if isinstance(kol_ic, ListeTur):
                elem = kol_ic.eleman_turu
            elif isinstance(kol_ic, MetinTur):
                elem = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                elem = BosTur()
            else:
                raise TurCikarimHatasi(f"'grupla' liste ya da metin ister, {kol_t} verildi", satir=dugum.satir)
            if isinstance(fn_ic, IslevTur):
                if fn_ic.param_sayisi != 1:
                    raise TurCikarimHatasi(
                        f"'grupla' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi",
                        satir=dugum.satir,
                    )
                fn_ic.hucre.kok().param_hucreleri[0].genislet(elem, dugum)
                k_tur = fn_ic.donus_turu
            elif self._bilinmiyor_mu(fn_ic):
                k_tur = BosTur()
            else:
                raise TurCikarimHatasi(f"'grupla' ikinci argüman olarak işlev ister, {fn_t} verildi", satir=dugum.satir)
            k_ic = belkisiz(k_tur)
            if not (self._bilinmiyor_mu(k_ic) or isinstance(k_ic, (TamTur, GercekTur, MetinTur, MantikTur, BosDegerTur))):
                raise TurCikarimHatasi(
                    f"'grupla' anahtar türü olarak {k_tur} derlemede desteklenmiyor",
                    satir=dugum.satir,
                )
            self._not(dugum, "cagri_turu", "yerlesik_grupla")
            grup_liste = self._yeni_liste((dugum, "grupla_liste"), elem)
            return self._yeni_sozluk(dugum, anahtar_turu=k_tur, deger_turu=grup_liste)

        if norm_ad in DESTEKLENMEYEN_YERLESIKLER:
            raise TurCikarimHatasi(DESTEKLENMEYEN_YERLESIKLER[norm_ad], satir=dugum.satir)
        if norm_ad in yerlesik_adlari():
            raise TurCikarimHatasi(f"'{hedef_adi}' işlevi derlemede henüz desteklenmiyor", satir=dugum.satir)
        # Hiçbir yerde tanımlı olmayan işlev: yorumlayıcıdaki gibi çağrıldığı anda çalışma hatası
        if ufcs_kalip is not None:
            # Kalıp örneğinde o adda alan, metot ya da UFCS işlevi yok: yorumlayıcının nitelik hatası (öneriyle)
            self._nitelik_yok_notla(dugum.hedef, ufcs_kalip)
            self._not(dugum, "cagri_turu", "nitelik_yok")
            return BosTur()
        self._not(dugum, "cagri_turu", "tanimsiz")
        return BosTur()

    def _yerel_tur_bul(self, ad):
        for _s, k in reversed(self.ic_kapsamlar):
            if ad in k:
                return k[ad]
        if self.aktif_islev_ornegi is not None and ad in self.aktif_islev_ornegi.yerel_turler:
            return self.aktif_islev_ornegi.yerel_turler[ad]
        if self.aktif_kisa_ornegi is not None:
            dis_fn = self._dis_islev_ornegi(self.aktif_kisa_ornegi)
            if dis_fn is not None and ad in dis_fn.yerel_turler:
                return dis_fn.yerel_turler[ad]
        return None

    def _dogrudan_cagrilabilir_mi(self, ad, ufcs=False):
        yt = self._yerel_tur_bul(ad)
        if yt is not None:
            return isinstance(belkisiz(yt), (IslevTur, BosTur)) if ufcs else True
        hedef_adi = ad
        ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
        if ufcs_map and hedef_adi in ufcs_map:
            hedef_adi = ufcs_map[hedef_adi]
        if self._kuresel_gorunur_mu(hedef_adi):
            if hedef_adi in self.islev_tanimlari or hedef_adi in self.kalip_bilgileri:
                return True
            if hedef_adi in self.global_turler:
                gt = self.global_turler[hedef_adi]
                return isinstance(belkisiz(gt), (IslevTur, BosTur)) if ufcs else True
        norm_ad = ascii_katla(turkce_kucuk(hedef_adi))
        return norm_ad in yerlesik_adlari() or norm_ad in DESTEKLENMEYEN_YERLESIKLER

    def _belki_ufcs_hedefi(self, ad):
        """Boş olabilen kalıp alıcısında 'o.ad(...)': alıcı boşsa yorumlayıcı niteliği bulamaz, ortamda aynı adla
        çağrılabilir değer arar (yerel, küresel, kullanıcı işlevi, kalıp, yerleşik); bulursa UFCS ile çağırır, bulamazsa
        "'boş' nesnesinde nitelik erişimi yapılamaz" der. None: çağrılabilir ad yok (C'de nitelik tuzağı); "islev" /
        "yerlesik": boş dalı o kullanıcı işlevine / yerleşiğe UFCS olarak derlenir; "desteksiz": sonuç değişkenin o an
        atanmış olmasına ya da tuttuğu değere bağlı (aynı adlı değişken işlevle birlikte, işlev tutan değişken, kalıp)."""
        hedef_adi = ad
        ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
        if ufcs_map and hedef_adi in ufcs_map:
            hedef_adi = ufcs_map[hedef_adi]
        gorunur = self._kuresel_gorunur_mu(hedef_adi)
        degiskenler = []
        yt = self._yerel_tur_bul(ad)
        if yt is not None:
            degiskenler.append(yt)
        if gorunur and hedef_adi in self.global_turler:
            degiskenler.append(self.global_turler[hedef_adi])
        if gorunur and hedef_adi in self.kalip_bilgileri:
            return "desteksiz"
        norm_ad = ascii_katla(turkce_kucuk(hedef_adi))
        islev_var = gorunur and hedef_adi in self.islev_tanimlari
        yerlesik_var = norm_ad in yerlesik_adlari() or norm_ad in DESTEKLENMEYEN_YERLESIKLER
        if degiskenler:
            # Atanmış değişken adı gölgeler (işlev tutmuyorsa nitelik hatası); atanmamışsa arama aynı adlı işleve sürer
            if islev_var or yerlesik_var or any(isinstance(belkisiz(t), IslevTur) for t in degiskenler):
                return "desteksiz"
            return None
        if islev_var:
            return "islev"  # kullanıcı işlevi aynı adlı yerleşiği gölgeler
        return "yerlesik" if yerlesik_var else None

    def _belki_ufcs_analiz_et(self, dugum, kb, m_ad, alici_turu, hedef):
        """Boş olabilen kalıp alıcısında aynı adlı işlev/yerleşikle çakışan 'o.m(...)' çağrısı. Yorumlayıcı: alıcı boş
        değilse kalıbın metodu/alanı, boşsa (nitelik bulunamaz) m(o, ...) UFCS. Alıcı bir kez hesaplanır; iki dal, alıcının
        yerine değerini tutan geçici düğümlü (OrtaklikGeciciDugumu) sentetik çağrılarla çözümlenir: dolu dalda alıcı kalıp
        örneği; boş dalda yalnız UFCS (belki_ufcs_dali), alıcı kullanıcı işlevine boş olabilen kalıp, yerleşiğe 'boş' olarak
        geçer. Yerleşiğin boşla her değerde verdiği hata o dalda yorumlayıcının iletisiyle çalışma anı tuzağı olur; dal başka
        nedenle derlenemiyorsa açıkça reddedilir (dal hiç çalışmayabilir: programın kesin hatası sayılmaz)."""
        from petek.calisma import _dugum_alanlari

        def ret(neden):
            return TurCikarimHatasi(
                f"boş olabilen '{kb.gorunen_ad}' üzerinde '.{m_ad}()' çağrısı derlemede desteklenmiyor: {neden}", satir=dugum.satir
            )

        def kisa_islev_var(x):
            # Kısa işlev argümanı iki dalda ayrı ayrı çözümlenirdi
            if isinstance(x, KisaIslevDugumu):
                return True
            if isinstance(x, Dugum):
                return any(kisa_islev_var(getattr(x, a, None)) for a in _dugum_alanlari(type(x)))
            if isinstance(x, (list, tuple)):
                return any(kisa_islev_var(y) for y in x)
            return False

        if hedef not in ("islev", "yerlesik"):
            raise ret("alıcı boşken sonuç aynı adlı değişkene ya da kalıba bağlı")
        if kisa_islev_var(dugum.argumanlar):
            raise ret("kısa işlev argümanı alıcı boşken aynı adlı işleve geçer")
        bos_ret = ret(f"alıcı boşsa {m_ad}(boş{', …' if dugum.argumanlar else ''}) çağrılır ve bu dal derlenemiyor")
        sentetik = getattr(dugum, "_belki_ufcs_sentetik", None)
        if sentetik is None:
            n, a = dugum.hedef, dugum.hedef.hedef
            gecici_dolu = OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun)
            gecici_bos = OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun)
            dolu_c, bos_c = (
                IslevCagrisiDugumu(NitelikErisimDugumu(g, n.nitelik, satir=n.satir, sutun=n.sutun), list(dugum.argumanlar),
                                   satir=dugum.satir, sutun=dugum.sutun, tur_argumanlari=dugum.tur_argumanlari)
                for g in (gecici_dolu, gecici_bos)
            )
            bos_c.belki_ufcs_dali = True
            sentetik = (gecici_dolu, gecici_bos, dolu_c, bos_c)
            dugum._belki_ufcs_sentetik = sentetik
        gecici_dolu, gecici_bos, dolu_c, bos_c = sentetik
        bos_alici = alici_turu if hedef == "islev" else BosDegerTur()
        for g, t in ((gecici_dolu, alici_turu.ic_tur), (gecici_bos, bos_alici)):
            self._not(g, "ortaklik_gecici_tur", t)
            self._not(g, "cikarilan_tur", t)
        # Kesin turda dalların kesin hataları ayrı izlenir; ortak argümanlardaki kesin hata iki dalda da çıkar (programın)
        kayitli = self.bekleyen_kesin
        self.bekleyen_kesin = None
        try:
            dolu_t = self._ifade_analiz_et(dolu_c)
        finally:
            dolu_kesin = self.bekleyen_kesin
            self.bekleyen_kesin = kayitli if kayitli is not None else dolu_kesin
        kayitli = self.bekleyen_kesin
        self.bekleyen_kesin = None
        try:
            bos_t = self._ifade_analiz_et(bos_c)
            bos_kesin = self.bekleyen_kesin
        except TurCikarimHatasi:
            if self.kesin:
                raise bos_ret from None
            bos_t = bos_kesin = None  # ilk turlarda dalın hatası beklenir; karar kesin turda verilir
        finally:
            self.bekleyen_kesin = kayitli
        tuzak = None
        if bos_kesin is not None and dolu_kesin is None:
            if (hedef == "yerlesik" and getattr(bos_kesin, "calisma_sinifi", None) == "CalismaZamaniHatasi"
                    and (bos_kesin.satir, bos_kesin.sutun) == (bos_c.satir, bos_c.sutun)):
                tuzak = (bos_kesin.mesaj, bos_kesin.ipucu)
                bos_t = None
            else:
                raise bos_ret
        try:
            sonuc = tur_birlestir(dolu_t, bos_t, dugum=dugum)
        except TurCikarimHatasi:
            raise TurCikarimHatasi(
                f"boş olabilen '{kb.gorunen_ad}' üzerinde '.{m_ad}()' çağrısı alıcı boş değilken {dolu_t}, boşken {bos_t} veriyor "
                "(derlemede iki dalın türü uyuşmalı)",
                satir=dugum.satir,
            ) from None
        self._not(dugum, "cagri_turu", "belki_ufcs")
        self._not(dugum, "belki_ufcs", sentetik)
        self._not(dugum, "belki_ufcs_tuzak", tuzak)
        return sonuc

    def _kok_cagrilabilir_mi(self, kok):
        yt = self._yerel_tur_bul(kok)
        if yt is not None:
            return isinstance(belkisiz(yt), (IslevTur, BosTur))
        kok_hedef = kok
        ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
        if ufcs_map and kok_hedef in ufcs_map:
            kok_hedef = ufcs_map[kok_hedef]
        if self._kuresel_gorunur_mu(kok_hedef):
            if kok_hedef in self.islev_tanimlari or kok_hedef in self.kalip_bilgileri:
                return True
            if kok_hedef in self.global_turler:
                return isinstance(belkisiz(self.global_turler[kok_hedef]), (IslevTur, BosTur))
        norm_kok = ascii_katla(turkce_kucuk(kok_hedef))
        return norm_kok in yerlesik_adlari() or norm_kok in DESTEKLENMEYEN_YERLESIKLER

    def _ortaklik_alan_analiz_et(self, dugum, kb, kok, alici_turu):
        konumsal = []
        konumsal_turler = []
        adli = []
        for a in dugum.argumanlar:
            if isinstance(a, AdliArgumanDugumu):
                self._ifade_analiz_et(a.deger)
                adli.append(a)
            else:
                konumsal.append(a)
                konumsal_turler.append(self._ifade_analiz_et(a))
        if isinstance(alici_turu, BelkiTur) and self._kok_cagrilabilir_mi(kok):
            raise TurCikarimHatasi(
                f"boş olabilen '{kb.ad}' üzerinde küresel/yerleşik adla çakışan '.{dugum.hedef.nitelik}()' çağrısı derlemede desteklenmiyor",
                satir=dugum.satir,
            )
        if adli:
            mesaj, ipucu = ortaklik_hata_bilgisi("alan_adli", dugum.hedef.nitelik, kok)
            self._not(dugum, "cagri_turu", "ortaklik_tuzak")
            self._not(dugum, "ortaklik_tuzak", (mesaj, ipucu))
            self._not(dugum, "ortaklik_alici_belki", isinstance(alici_turu, BelkiTur))
            return MantikTur()
        if len(konumsal) < 1:
            mesaj, ipucu = ortaklik_hata_bilgisi("alan_eksik", dugum.hedef.nitelik, kok)
            self._not(dugum, "cagri_turu", "ortaklik_tuzak")
            self._not(dugum, "ortaklik_tuzak", (mesaj, ipucu))
            self._not(dugum, "ortaklik_alici_belki", isinstance(alici_turu, BelkiTur))
            return MantikTur()
        v0_tur = kb.alan_turleri[kok]
        for b_dugum, bt in zip(konumsal, konumsal_turler):
            bt_ic = belkisiz(bt)
            if isinstance(bt_ic, KalipTur):
                kb_i = self.kalip_bilgileri[bt_ic.ad]
                if kok in kb_i.alan_turleri:
                    self._esitlik_uyumu(v0_tur, kb_i.alan_turleri[kok], dugum, ayrik_serbest=True)
                elif kok not in kb_i.metotlar and kok not in kb_i.eksik_adlari:
                    kb_i.eksik_adlari.append(kok)  # o adayda okunduğu anda nitelik hatası (öneriyle)
        self._not(dugum, "cagri_turu", "ortaklik_alan")
        self._not(dugum, "ortaklik_kok", kok)
        self._not(dugum, "hedef_kalip", kb)
        return MantikTur()

    def _ortaklik_islev_analiz_et(self, dugum, hedef_adi, kok, ufcs, tum_arg_turleri):
        aday_dugumleri = []
        aday_turleri = []
        adli_dugumler = []
        adli_turleri = []
        if ufcs:
            aday_dugumleri.append(dugum.hedef.hedef)
            aday_turleri.append(tum_arg_turleri[0])
            kalan_turler = tum_arg_turleri[1:]
        else:
            kalan_turler = tum_arg_turleri
        for a, t in zip(dugum.argumanlar, kalan_turler):
            if isinstance(a, AdliArgumanDugumu):
                adli_dugumler.append(a)
                adli_turleri.append(t)
            else:
                aday_dugumleri.append(a)
                aday_turleri.append(t)
        if len(aday_dugumleri) < 2:
            mesaj, ipucu = ortaklik_hata_bilgisi("islev_eksik", hedef_adi, kok, ufcs=ufcs)
            self._not(dugum, "cagri_turu", "ortaklik_tuzak")
            self._not(dugum, "ortaklik_tuzak", (mesaj, ipucu))
            return MantikTur()
        kok_hedef = kok
        if self._yerel_tur_bul(kok) is None:
            ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
            if ufcs_map and kok_hedef in ufcs_map:
                kok_hedef = ufcs_map[kok_hedef]
        key = (kok_hedef, len(aday_dugumleri), tuple(a.ad for a in adli_dugumler))
        sentetik = getattr(dugum, "_ortaklik_sentetik", None)
        if sentetik is None or sentetik[0] != key:
            aday_yer = [OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun) for a in aday_dugumleri]
            adli_yer = [
                None if isinstance(a.deger, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu))
                else OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun)
                for a in adli_dugumler
            ]
            cagrilar = []
            for py in aday_yer:
                h_deg = DegiskenDugumu(kok_hedef, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun)
                args_i = [py] + [
                    AdliArgumanDugumu(a.ad, a.deger if y is None else y, satir=a.satir, sutun=a.sutun)
                    for a, y in zip(adli_dugumler, adli_yer)
                ]
                cagrilar.append(IslevCagrisiDugumu(h_deg, args_i, satir=dugum.satir, sutun=dugum.sutun))
            sentetik = (key, aday_yer, adli_yer, cagrilar)
            dugum._ortaklik_sentetik = sentetik
        _, aday_yer, adli_yer, cagrilar = sentetik
        for py, t in zip(aday_yer, aday_turleri):
            self._not(py, "ortaklik_gecici_tur", t)
            self._not(py, "cikarilan_tur", t)
        for ay, t in zip(adli_yer, adli_turleri):
            if ay is not None:
                self._not(ay, "ortaklik_gecici_tur", t)
                self._not(ay, "cikarilan_tur", t)
        sonuc_turleri = [self._ifade_analiz_et(c) for c in cagrilar]
        for st in sonuc_turleri[1:]:
            self._esitlik_uyumu(sonuc_turleri[0], st, dugum, ayrik_serbest=True)
        self._not(dugum, "cagri_turu", "ortaklik_islev")
        self._not(dugum, "ortaklik_kok", kok)
        self._not(dugum, "ortaklik_ufcs", ufcs)
        self._not(dugum, "ortaklik_aday_yer", aday_yer)
        self._not(dugum, "ortaklik_adli_yer", adli_yer)
        self._not(dugum, "ortaklik_cagrilar", cagrilar)
        return MantikTur()

    # ------------------------------------------------------------------
    # Kesin atama analizi: atanmamış okuma, gölgeleme, erken küresel atama
    # ------------------------------------------------------------------

    def _atama_analizi(self):
        """Her okumanın o noktada kesin atanmış bir değişkeni görüp görmediğini bulur (türden bağımsız).
        Görmeyen okumalar çalışma anında denetlenir ve yorumlayıcının 'tanımlanmamış' hatasını verir; bu
        değişkenler 'atandı' bayrağı taşır. Notlar:
          dugum.okuma_denetimi: None | "yerel" | "kuresel" | "golge" | "tanimsiz"
          dugum.tanimsiz_mesaj / tanimsiz_ipucu: yorumlayıcının iletisi
          dugum.kuresel_yazma_denetimi: işlevde, henüz tanımlanmamış olabilecek bir küresele atama
        """
        self.kuresel_bayrak = set()
        self.yerel_bayrak = {}    # işlev/metot adı -> bayraklı yerel adlar
        self.golge_adlari = {}    # işlev/metot adı -> 'değişken' ile bildirilmiş ve modül düzeyinde de olan yereller
        self.dis_islev_golgeleri = {}  # işlev/metot adı -> 'değişken' ile bildirilmiş ve dıştaki işlev/kalıp/yerleşiği gölgeleyen adlar
        self._da_kapsam = None
        self._da_olasi = set()    # işlevde metin sırasıyla şimdiye dek atanmış yereller (tanımsız ad önerisi için)
        self._da_yakala_adlari = []  # içinde bulunulan yakala bloklarının hata değişkenleri (görünen ad; öneri adayı)
        self._da_modul_id = 0
        self._yerlesik_adaylar = set()
        try:
            from petek.yerlesik import varsayilan_ortami_olustur
            self._yerlesik_adaylar = set(varsayilan_ortami_olustur())
        except Exception:
            pass
        self._tum_adaylar = set(self.global_turler) | set(self.islev_tanimlari) | set(self.kalip_bilgileri) | self._yerlesik_adaylar

        # 1. Ana program: bütün adlar küresel. İlk kullanıcı işlevi/kalıp çağrısından önce kesin atanmış
        #    küreseller işlevlerin ve alan varsayılanlarının içinde denetimsiz okunabilir.
        A = frozenset()
        self.guvenli_kureseller = None

        def ust_adim_yuru(liste, mevcut_A):
            for d in liste or ():
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, OrneklerDugumu)):
                    continue
                if isinstance(d, ModulBlokDugumu):
                    eski_m = self._da_modul_id
                    self._da_modul_id = d.mod_id
                    try:
                        mevcut_A = ust_adim_yuru(d.govde, mevcut_A)
                    finally:
                        self._da_modul_id = eski_m
                    continue
                if self.guvenli_kureseller is None and self._kullanici_cagrisi_var_mi(d):
                    self.guvenli_kureseller = mevcut_A
                sonra = self._da_deyim(d, mevcut_A)
                if sonra is not None:
                    mevcut_A = sonra
            return mevcut_A

        A = ust_adim_yuru(self.ast.deyimler, A)
        if self.guvenli_kureseller is None:
            self.guvenli_kureseller = A

        # 1b. Kalıp alan varsayılanları: önce gelen alanlar yerel kapsamda, dış değişkenler küresel
        for kb in self.kalip_bilgileri.values():
            if kb.ad not in self.kullanilan_kaliplar:
                continue
            alan_ic = {"bu", "kendisi"}
            self._da_modul_id = kb.modul_id
            self._da_kapsam = (f"__kalip_alan_{kb.ad}", set())
            self._da_olasi = set()
            self.golge_adlari[f"__kalip_alan_{kb.ad}"] = set()
            self.yerel_bayrak[f"__kalip_alan_{kb.ad}"] = set()
            for alan_ad, deger_d, _stmt, _bt in kb.bildirilen_alanlar:
                if deger_d is not None:
                    self._da_ifade(deger_d, frozenset(), frozenset(alan_ic))
                alan_ic.add(alan_ad)

        # 2. Canlı işlevler ve kalıp metotları (türden bağımsız: her tanım bir kez)
        for ad in sorted({o.ad for o in self.islev_ornekleri.values()}):
            if ad in self.islev_tanimlari:
                fn = self.islev_tanimlari[ad]
                param_adlari = list(fn.parametreler)
                ek_set = set()
            else:
                _kb, fn, kurucu_mu = self.metot_tanimlari[ad]
                _n, param_adlari, ek_k = self._metot_param_bilgisi(fn, kurucu_mu=kurucu_mu)
                ek_set = {ek_k} if ek_k else set()
            fn_mod_id = getattr(fn, "modul_id", 0)
            self._da_modul_id = fn_mod_id
            kendi_mod_adlari = self.modul_adlari_haritasi.get(fn_mod_id, self.modul_adlari) if self.modul_sayac > 0 else self.modul_adlari
            bildirilen = self._atanan_adlari_topla(fn.govde, yalniz_bildirim=True)
            atanan = self._atanan_adlari_topla(fn.govde)
            ilk_adlar = set(param_adlari) | ek_set
            yereller = ilk_adlar | bildirilen | (atanan - kendi_mod_adlari)
            self.golge_adlari[ad] = (bildirilen - ilk_adlar) & kendi_mod_adlari
            if self.modul_sayac > 0:
                dis_adlar = self.modul_aday_gorunen.get(fn_mod_id, set()) | yerlesik_adlari()
            else:
                dis_adlar = set(self.islev_tanimlari) | set(self.kalip_bilgileri) | yerlesik_adlari()
            self.dis_islev_golgeleri[ad] = {
                a for a in (bildirilen - ilk_adlar) - kendi_mod_adlari
                if a in dis_adlar or ascii_katla(turkce_kucuk(a)) in dis_adlar
            }
            self.yerel_bayrak[ad] = set()
            self._da_kapsam = (ad, yereller)
            self._da_olasi = set()
            self._da_blok(fn.govde, frozenset(ilk_adlar))
        # 3. Çağrılarda hesaplanan varsayılan parametre ifadeleri (Aşama 3.2b): tanım ortamında (küresel bağlam) ve her
        #    çağrıda hesaplanır; küresel okumalar işlev gövdesindeki gibi denetlenir
        for d in self.kullanilan_varsayilanlar.values():
            self._da_modul_id = getattr(d, "modul_id", 0)
            anahtar = f"__varsayilan_{id(d)}"
            self.golge_adlari[anahtar] = set()
            self.yerel_bayrak[anahtar] = set()
            self._da_kapsam = (anahtar, set())
            self._da_olasi = set()
            self._da_ifade(d, frozenset())
        self._da_kapsam = None
        self._da_modul_id = 0

    def _kullanici_cagrisi_var_mi(self, d):
        bulundu = [False]

        def gez(n):
            if bulundu[0] or n is None:
                return
            if isinstance(n, IslevCagrisiDugumu) and getattr(n, "cagri_turu", None) in (
                "kullanici_islevi", "kalip_kur", "kalip_metot", "kalip_alan_cagri",
                "islev_degeri", "yerlesik_esle", "yerlesik_suz",
                "yerlesik_suzul", "yerlesik_hepsi_mi", "yerlesik_herhangi_mi",
                "yerlesik_sirala",  # anahtar işlevi (sırala(l, f)) kullanıcı kodu çalıştırır
                "yerlesik_siralan",  # anahtar işlevi (sıralan(l, f)) kullanıcı kodu çalıştırır
                "yerlesik_say",  # ölçüt işlevi (say(l, f)) kullanıcı kodu çalıştırır
                "yerlesik_grupla",  # anahtar işlevi (grupla(l, f)) kullanıcı kodu çalıştırır
            ):
                bulundu[0] = True
                return
            if isinstance(n, Dugum):
                for alan in dir(n):
                    if alan.startswith("_"):
                        continue
                    gez(getattr(n, alan, None))
            elif isinstance(n, (list, tuple)):
                for x in n:
                    gez(x)
        gez(d)
        return bulundu[0]

    @staticmethod
    def _kesisim(kumeler):
        erisilen = [k for k in kumeler if k is not None]
        if not erisilen:
            return None
        sonuc = erisilen[0]
        for k in erisilen[1:]:
            sonuc = sonuc & k
        return sonuc

    def _da_blok(self, deyimler, A):
        """Bloktan sonra kesin atanmış adlar; blok sonu erişilemezse (döndür/kır/devam) None."""
        mevcut = A
        erisilir = True
        izle = self._da_kapsam is not None  # ana programda A küreseldir, öneri için izlenmez
        if izle:
            self._da_olasi |= A
        for d in deyimler or ():
            sonra = self._da_deyim(d, mevcut)
            if sonra is None:
                erisilir = False
            else:
                mevcut = sonra
                if izle:
                    self._da_olasi |= sonra
        return mevcut if erisilir else None

    def _da_deyim(self, d, A):
        if isinstance(d, TuzakDugumu):
            self._hazir_notla(d)
            return None
        if isinstance(d, ModulBlokDugumu):
            eski_m = self._da_modul_id
            self._da_modul_id = d.mod_id
            try:
                return self._da_blok(d.govde, A)
            finally:
                self._da_modul_id = eski_m
        if isinstance(d, DegiskenTanimDugumu):
            self._da_ifade(d.deger, A)
            return A | {d.ad}
        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                self._hazir_notla(d.hedef)
                if d.islec != "=":
                    self._da_okuma(d.hedef, A)
                self._da_ifade(d.deger, A)
                self._da_yazma(d, d.hedef.ad)
                if self._da_golge_yazma(d, d.hedef.ad, A):
                    return A
                return A | {d.hedef.ad}
            self._da_ifade(getattr(d.hedef, "hedef", None), A)
            self._da_ifade(getattr(d.hedef, "indeks", None), A)
            self._da_ifade(d.deger, A)
            return A
        if isinstance(d, EgerDugumu):
            self._da_ifade(d.kosul, A)
            dallar = [self._da_blok(d.govde, A)]
            for k, g in d.degilse_egerler:
                self._da_ifade(k, A)
                dallar.append(self._da_blok(g, A))
            dallar.append(self._da_blok(d.degilse_govde, A) if d.degilse_govde else A)
            return self._kesisim(dallar)
        if isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
            self._da_ifade(d.kosul, A)
            self._da_blok(d.govde, A)
            return A
        if isinstance(d, KezTekrarlaDugumu):
            self._da_ifade(d.adet, A)
            self._da_blok(d.govde, A)
            return A
        if isinstance(d, SurekliTekrarlaDugumu):
            self._da_blok(d.govde, A)
            return A
        if isinstance(d, IcinDugumu):
            for x in (d.baslangic, d.bitis, d.adim):
                self._da_ifade(x, A)
            self._da_yazma(d, d.degisken_adi)
            golge = self._da_golge_yazma(d, d.degisken_adi, A)
            self._da_blok(d.govde, A if golge else A | {d.degisken_adi})
            return A
        if isinstance(d, HerDugumu):
            self._da_ifade(d.dizi_ifadesi, A)
            adlar = {d.degisken_adi} | ({d.degisken_adi2} if d.degisken_adi2 else set())
            for a in adlar:
                self._da_yazma(d, a)
            golgeler = {a for a in adlar if self._da_golge_yazma(d, a, A)}
            self._da_blok(d.govde, A | (adlar - golgeler))
            return A
        if isinstance(d, SecimDugumu):
            self._da_ifade(d.hedef, A)
            dallar = []
            for v, g in d.durumlar:
                self._da_ifade(v, A)
                dallar.append(self._da_blok(g, A))
            dallar.append(self._da_blok(d.varsayilan, A) if d.varsayilan else A)
            return self._kesisim(dallar)
        if isinstance(d, DeneDugumu):
            # Hata dene gövdesinin her noktasında olabilir: yakala, dene'den önceki kesin atanmışlarla başlar
            dene_sonu = self._da_blok(d.dene_govde, A)
            yakala_basi = self._da_deyim(yakala_atamasi(d), A)
            # Bloğa yerel hata değişkeni ($yN_h) tanımsız ad önerisinde yalnız bu blokta aday (görünen adıyla)
            self._da_yakala_adlari.append(self.degisken_gorunen_adlari.get(d.hata_degiskeni, d.hata_degiskeni))
            try:
                yakala_sonu = self._da_blok(d.yakala_govde, yakala_basi)
            finally:
                self._da_yakala_adlari.pop()
            return self._kesisim([dene_sonu, yakala_sonu])
        if isinstance(d, DondurDugumu):
            self._da_ifade(d.deger, A)
            return None
        if isinstance(d, (KirDugumu, DevamDugumu)):
            return None
        if isinstance(d, IfadeDeyimiDugumu):
            self._da_ifade(d.ifade, A)
            return A
        return A

    def _da_ifade(self, e, A, ic=frozenset()):
        if e is None or not isinstance(e, Dugum):
            return
        if isinstance(e, TuzakDugumu):
            self._hazir_notla(e)
            return
        if isinstance(e, DegiskenDugumu):
            self._hazir_notla(e)
            if e.ad not in ic and getattr(e, "adli_islev_hedef", None) is None and getattr(e, "yerlesik_sabit_deger", None) is None:
                self._da_okuma(e, A, ic)
            return
        if isinstance(e, KisaIslevDugumu):
            self._da_ifade(e.govde, A, ic | set(e.parametreler))
            return
        if isinstance(e, ListeUreticiDugumu):
            self._da_ifade(e.koleksiyon, A, ic)
            ic2 = ic | {e.degisken_adi}
            self._da_ifade(e.kosul, A, ic2)
            self._da_ifade(e.ifade, A, ic2)
            return
        if isinstance(e, SozlukUreticiDugumu):
            self._da_ifade(e.koleksiyon, A, ic)
            ic2 = ic | {e.degisken_adi}
            self._da_ifade(e.kosul, A, ic2)
            self._da_ifade(e.anahtar, A, ic2)
            self._da_ifade(e.deger, A, ic2)
            return
        if isinstance(e, EngelliCagriDugumu):
            self._da_ifade(e.kosul, A, ic)
            self._da_ifade(e.cagri, A, ic)
            return
        if isinstance(e, AkisCagriDugumu):
            if getattr(e, "akis_tuzak", False):
                for a in e.cagri.argumanlar:
                    self._da_ifade(a.deger if isinstance(a, AdliArgumanDugumu) else a, A, ic)
                return
            h_if = getattr(e, "akis_h_ifade", None)
            if h_if is not None:
                self._da_ifade(h_if, A, ic)
            v_if = getattr(e, "akis_v_ifade", None)
            if v_if is not None:
                self._da_ifade(v_if, A, ic)
            sc = getattr(e, "akis_sentetik_cagri", None)
            if sc is not None:
                self._da_ifade(sc, A, ic)
            return
        if isinstance(e, ZincirCagriDugumu):
            self._da_ifade(e.cagri, A, ic)
            sc = getattr(e, "zincir_cagri", None)
            if sc is not None:
                self._da_ifade(sc, A, ic)
            return
        if isinstance(e, OlmazsaDugumu):
            self._da_ifade(e.sol, A, ic)
            if e.sag is not None:
                ic2 = ic | {e.hata_adi} if (e.kip == "yakala" and e.hata_adi) else ic
                self._da_ifade(e.sag, A, ic2)
            return
        if isinstance(e, IslevCagrisiDugumu):
            ct = getattr(e, "cagri_turu", None)
            if isinstance(e.hedef, DegiskenDugumu):
                self._hazir_notla(e.hedef)
            if ct == "tanimsiz":
                ad = getattr(e.hedef, "ad", None) or getattr(e.hedef, "nitelik", "?")
                ad_g = self.degisken_gorunen_adlari.get(ad, ad)
                e.tanimsiz_mesaj, e.tanimsiz_ipucu = tanimsiz_ileti(
                    ad_g, (self._temiz_adaylar(self._tum_adaylar) | self._yerel_oneri_adlari(A, ic, olasi=True)) - {ad, ad_g},
                    cagri_mi=True
                )
            if ct == "kalip_kur":
                pass
            elif ct in ("ortaklik_alan", "ortaklik_tuzak", "sozluk_nokta_tuzak", "zincir_nitelik_tuzak"):
                if isinstance(e.hedef, NitelikErisimDugumu):
                    self._da_ifade(e.hedef.hedef, A, ic)
            elif ct == "ortaklik_islev":
                if isinstance(e.hedef, NitelikErisimDugumu):
                    self._da_ifade(e.hedef.hedef, A, ic)
                for ci in getattr(e, "ortaklik_cagrilar", None) or ():
                    if getattr(ci, "cagri_turu", None) == "islev_degeri" and isinstance(ci.hedef, DegiskenDugumu):
                        ci.hedef.cagri_hedefi = True
                        self._da_ifade(ci.hedef, A, ic)
            elif isinstance(e.hedef, NitelikErisimDugumu):
                self._da_ifade(e.hedef.hedef, A, ic)
                ufcs_h = getattr(e, "ufcs_islev_hedef", None)
                if ufcs_h is not None:
                    self._da_ifade(ufcs_h, A, ic)
            elif ct == "islev_degeri" or not isinstance(e.hedef, DegiskenDugumu):
                if isinstance(e.hedef, DegiskenDugumu):
                    # Yorumlayıcı çağrı hedefini cagri_mi=True ile okur ("tırnak içine al" ipucu verilmez)
                    e.hedef.cagri_hedefi = True
                self._da_ifade(e.hedef, A, ic)
            for a in e.argumanlar:
                self._da_ifade(a.deger if isinstance(a, AdliArgumanDugumu) else a, A, ic)
            return
        for alan in ("sol", "sag", "ifade", "hedef", "indeks", "eleman", "koleksiyon", "kosul", "varsayilan", "deger",
                     "baslangic", "bitis", "adim"):
            alt = getattr(e, alan, None)
            if isinstance(alt, Dugum):
                self._da_ifade(alt, A, ic)
        for alan in ("elemanlar", "parcalar"):
            for alt in getattr(e, alan, None) or ():
                if isinstance(alt, Dugum):
                    self._da_ifade(alt, A, ic)
        for alan in ("dallar", "ciftler"):
            for k, v in getattr(e, alan, None) or ():
                self._da_ifade(k, A, ic)
                self._da_ifade(v, A, ic)

    def _temiz_adaylar(self, adaylar):
        """Çok dosyalı programda öneri listesinden iç __pmod_* adlarını ayıklar ve etkin modülün adlarını verir; tek
        dosyada '$' önekli iç adları ayıklar, ayrılan döngü değişkenlerini ($dN_x) görünen adlarıyla verir."""
        if self.modul_sayac == 0:
            return {self.degisken_gorunen_adlari.get(a, a) if a in self.dongu_ic_adlari else a
                    for a in adaylar if a in self.dongu_ic_adlari or not str(a).startswith("$")}
        return {a for a in self.modul_aday_gorunen.get(self._da_modul_id, set()) | self._yerlesik_adaylar
                if not str(a).startswith("$")}

    def _hazir_notla(self, d):
        hk = getattr(d, "modul_hazir_kontrol", None)
        if hk is None:
            return
        _hazir_ad, gorunen_ad, cagri_mi = hk
        d.modul_hazir_mesaj, d.modul_hazir_ipucu = tanimsiz_ileti(
            gorunen_ad, self._temiz_adaylar(self._tum_adaylar), cagri_mi=cagri_mi
        )

    def _yerel_oneri_adlari(self, A, ic, olasi=False):
        """Tanımsız ad önerisinde yorumlayıcının yerel ortamındaki adlar: işlev, metot ya da alan varsayılanı içinde
        kesin atanmış yereller ve parametreler (metotta 'bu' ve 'kendisi' dahil); her yerde iç bağlı adlar (kısa işlev
        parametresi, küme kurucu değişkeni, önceki alanlar). olasi: hiç tanımlanmamış adda (yazım hatası) metin sırasında
        şimdiye dek atanmış yereller de (döngü bitse de döngü değişkeni): yorumlayıcının ortamında çoğunlukla vardır.
        Koşullu atanmış yerelin okunmasında değil: hata ancak atayan dal çalışmadıysa çıkar. Ana programda A küreseldir,
        küreseller adaylarda zaten var."""
        if self._da_kapsam is None:
            adlar = set(ic)
        else:
            adlar = set(A) | set(ic) | (self._da_olasi if olasi else set())
        return ({self.degisken_gorunen_adlari.get(a, a) for a in adlar
                 if a in self.dongu_ic_adlari or not str(a).startswith("$")}
                | set(self._da_yakala_adlari))

    def _tanimsiz_notla(self, e, adaylar, A, ic, olasi=False):
        gorunen = self.degisken_gorunen_adlari.get(e.ad, e.ad)
        adaylar = (self._temiz_adaylar(adaylar) | self._yerel_oneri_adlari(A, ic, olasi)) - {e.ad, gorunen}
        e.tanimsiz_mesaj, e.tanimsiz_ipucu = tanimsiz_ileti(gorunen, adaylar, cagri_mi=getattr(e, "cagri_hedefi", False))

    def _da_okuma(self, e, A, ic=frozenset()):
        ad = e.ad
        if getattr(e, "okuma_denetimi", None) == "tanimsiz":
            self._tanimsiz_notla(e, self._tum_adaylar, A, ic, olasi=True)
            return
        e.okuma_denetimi = None
        kapsam = self._da_kapsam
        if kapsam is None:
            # Ana program: bütün adlar küresel
            if ad in A or ad not in self.global_turler:
                return
            if ad in _YERLESIK_SABITLER:
                raise TurCikarimHatasi(
                    f"yerleşik sabit '{ad}' gölgelenmeden önce okunuyor (derlemede desteklenmiyor)",
                    satir=getattr(e, "satir", None),
                )
            e.okuma_denetimi = "kuresel"
            self.kuresel_bayrak.add(ad)
            self._tanimsiz_notla(e, (set(A) | set(self.islev_tanimlari) | (self._tum_adaylar - set(self.global_turler))), A, ic)
            return
        fn_ad, yereller = kapsam
        kuresel_adaylar = set(self.guvenli_kureseller) | set(self.islev_tanimlari) | set(self.kalip_bilgileri) | (self._tum_adaylar - set(self.global_turler))
        if ad in yereller:
            if ad in A:
                return
            if ad in self.golge_adlari[fn_ad]:
                # Yerel henüz atanmadıysa yorumlayıcı küreseli okur
                e.okuma_denetimi = "golge"
                self.yerel_bayrak[fn_ad].add(ad)
                e.golge_kuresel_denetimi = ad not in self.guvenli_kureseller
                if e.golge_kuresel_denetimi:
                    if ad in _YERLESIK_SABITLER:
                        raise TurCikarimHatasi(
                            f"yerleşik sabit '{ad}' gölgelenmeden önce okunuyor (derlemede desteklenmiyor)",
                            satir=getattr(e, "satir", None),
                        )
                    self.kuresel_bayrak.add(ad)
                self._tanimsiz_notla(e, kuresel_adaylar, A, ic)
                return
            if ad in self.dis_islev_golgeleri.get(fn_ad, ()):
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde 'değişken {ad}' bildiriminden önce dıştaki işlev/yerleşiği gölgeleyerek kullanılıyor (derlemede desteklenmiyor)",
                    satir=getattr(e, "satir", None),
                )
            e.okuma_denetimi = "yerel"
            self.yerel_bayrak[fn_ad].add(ad)
            self._tanimsiz_notla(e, kuresel_adaylar, A, ic)
            return
        if ad in self.guvenli_kureseller or ad not in self.global_turler:
            return
        if ad in _YERLESIK_SABITLER:
            raise TurCikarimHatasi(
                f"yerleşik sabit '{ad}' gölgelenmeden önce okunuyor (derlemede desteklenmiyor)",
                satir=getattr(e, "satir", None),
            )
        e.okuma_denetimi = "kuresel"
        self.kuresel_bayrak.add(ad)
        self._tanimsiz_notla(e, kuresel_adaylar, A, ic)

    def _da_yazma(self, d, ad):
        """İşlev içinde, ilk işlev çağrısından önce kesin atanmamış bir küresele atama: yorumlayıcıda o anda
        küresel yoksa atama yerel kalır; derlenmiş program bu durumda açıkça durur."""
        kapsam = self._da_kapsam
        if kapsam is None:
            return
        fn, yereller = kapsam
        if ad in yereller or ad in self.guvenli_kureseller or ad not in self.global_turler:
            return
        if not hasattr(d, "kuresel_yazma_denetimi") or d.kuresel_yazma_denetimi is None:
            d.kuresel_yazma_denetimi = set()
        d.kuresel_yazma_denetimi.add(ad)
        self.kuresel_bayrak.add(ad)

    def _da_golge_yazma(self, d, ad, A):
        """'değişken ad' ile küreseli gölgeleyen işlevde, yerel kesin bildirilmeden yazma (düz/bileşik atama,
        döngü değişkeni). Yorumlayıcıda (Ortam.ata) yerel o anda yoksa yazma küresele gider; küresel de yoksa
        yerel oluşur. Not: d.golge_yazma[ad] = küreselin tanımlı olup olmadığı çalışma anında denetlenmeli mi.
        Yazmadan sonra yerel kesin atanmış sayılmaz."""
        kapsam = self._da_kapsam
        if kapsam is None or ad in A:
            return False
        fn_ad, _yereller = kapsam
        if ad not in self.golge_adlari.get(fn_ad, ()):
            return False
        if getattr(d, "golge_yazma", None) is None:
            d.golge_yazma = {}
        denetim = ad not in self.guvenli_kureseller
        d.golge_yazma[ad] = denetim
        self.yerel_bayrak[fn_ad].add(ad)
        if denetim:
            self.kuresel_bayrak.add(ad)
        return True
