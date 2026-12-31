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
import re
import copy
import itertools
import threading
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
    SozlesmeDugumu,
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
    kalip_alan_adlari,
    AralikDeseniDugumu,
    CokluDesenDugumu,
    SecimIfadesiDugumu,
    KURUCU_ADLARI,
)
from petek import cizim
from petek.hata import satir_yeri, satirlari_dosyaya_bagla
from petek.belirtec import turkce_kucuk, ascii_katla, gizli_ad_mi
from petek.calisma import (
    _dugum_alanlari, kalip_uyesi_ipucu, modul_bulunamadi_ipucu, modul_disi_ipucu,
    modul_ogesi_onerisi, ortaklik_koku, ortaklik_hata_bilgisi, KENDINI_YUKLEME_IPUCU,
)
from petek.arilar import ARGUMANSIZ_YONTEMLER, CYardimcisiDugumu, ari_deyimlerini_hazirla, ari_olabilir_mi, arilari_indir
from petek.ic_islev import IcIslevIsaretiDugumu, blok_islevlerini_cikar, ic_islevleri_cikar
from petek.kesin_hata import (
    SABIT_YOK, kalip_degeri_ornekleri, kalip_ornegi, kalip_ornekleri, kesin_hata, sabit_degeri, temsilciler, yerlesik_hatasi,
    yerlesik_nesne_ornekleri,
)
from petek.yerlesik import _YERLESIK_BASLANGIC, ISLEV_CAGIRAN_YERLESIKLER


class TuzakDugumu(Dugum):
    """Derleme anında bilinen çalışma anı tuzağı (bulunamayan modül, modülde olmayan öge vb.)."""
    def __init__(self, mesaj, ipucu=None, tur_adi="Çalışma Zamanı Hatası", satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.mesaj = mesaj
        self.ipucu = ipucu
        self.tur_adi = tur_adi

    def __repr__(self):
        return f"Tuzak({self.mesaj!r})"


class OrtaklikGeciciDugumu(Dugum):
    """Önceden hesaplanan alıcı ya da argümanın sentetik iç çağrılardaki yer tutucusu (x.<ad>_daş(y), çalışma anı
    değerinde x.f() …). kaynak: yerini tuttuğu ifade; değişkense adı iletiler için saklanır."""
    def __init__(self, satir=0, sutun=0, kaynak=None):
        super().__init__(satir, sutun)
        self.alici_adi = kaynak.ad if isinstance(kaynak, DegiskenDugumu) else getattr(kaynak, "alici_adi", None)


class SuresinceBlokDugumu(DeneDugumu):
    """İndirgenmiş 'kaynak süresince ad' bloğu (suresince_bloklarini_indir): kaynağın değeri bir iç değişkendedir ($rN). Ad,
    'yakala h' değişkeni gibi bloğuna yereldir; geçişler onu gövdesi 'yakala'da olan bir 'dene' gibi görür. Blok hep çalışır
    ve nasıl biterse bitsin kaynağın 'bırakılınca' metodu çağrılır."""
    def __init__(self, kaynak, ad, govde, satir=0, sutun=0):
        super().__init__([], ad, govde, satir, sutun)
        self.kaynak = kaynak


class ModulBlokDugumu(Dugum):
    """Genişletilmiş bir modülün tek başlatma gövdesini kendi kaynak dosya bağlamında tanımlar."""
    def __init__(self, kaynak_id, mod_id, govde, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.kaynak_id = kaynak_id
        self.mod_id = mod_id
        self.govde = govde

    def __repr__(self):
        return f"ModülBlok(kaynak={self.kaynak_id}, mod={self.mod_id}, {len(self.govde)} deyim)"


class ModulYukleDugumu(Dugum):
    """Bir modülün tek başlatma işlevini (ilk ulaşan 'kullan'da bir kez çalışır) çağırır."""
    def __init__(self, mod_id, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.mod_id = mod_id

    def __repr__(self):
        return f"ModülYükle(mod={self.mod_id})"


class ModulBilgisi:
    """Genişletilen bir .bal modülünün dışa aktarım tablosu (program başına tek örnek)."""
    def __init__(self, mod_id, kaynak_id, kisa_ad, dosya_yolu, onek):
        self.mod_id = mod_id
        self.kaynak_id = kaynak_id
        self.kisa_ad = kisa_ad
        self.dosya_yolu = dosya_yolu
        self.onek = onek
        # uye_adi -> ("degisken", ic_ad)
        #          | ("kosullu_degisken", ic_ad)
        #          | ("islev", gercek_ad, fn_dugum)
        #          | ("kalip", gercek_ad, kalip_dugum)
        #          | ("modul", alt_ModulBilgisi)
        self.uyeler = {}
        # Koşullu 'kullan'dan gelen üye -> var olması için çalışmış olması gereken bağlama kimlikleri (bag_id)
        self.kosullar = {}


class TurCikarimHatasi(Exception):
    """
    Tür çıkarımı sırasında karşılaşılan veya desteklenmeyen yapılarda
    kullanıcıya verilen açık ret hatası.
    """
    def __init__(self, mesaj, satir=None, sutun=None, ipucu=None, kesin=False):
        # Yüklenen dosyalardaki adlar birleşik programda '__pmod_N__' önekiyle tutulur; iletide yazıldıkları gibi görünür
        mesaj = re.sub(r"__pmod_\d+__", "", mesaj)
        self.mesaj = mesaj
        self.satir = satir
        self.sutun = sutun
        # kesin: derleyicinin eksiği değil, program hatası (yorumlayıcı da bu işlemi yaparken aynı iletiyle durur);
        # ileti ve ipucu yorumlayıcınınkidir, "yorumlayıcıda çalıştır" önerilmez.
        self.kesin = kesin
        if not ipucu and "çalışma anı değeri" in mesaj:
            ipucu = "Değeri önce sayı(...) ya da metin(...) ile dönüştür ya da yorumlayıcıda çalıştır: petek program.bal"
            if " liste" in mesaj and mesaj.endswith(" verildi"):
                ipucu = "Öğeleri önce çevir, örneğin [sayı(x) her x için liste]; ya da yorumlayıcıda çalıştır: petek program.bal"
        self.ipucu = ipucu if kesin else (ipucu or "Yorumlayıcıda çalıştırabilirsin: petek program.bal")
        super().__init__(mesaj)

    @property
    def dosya_adi(self):
        """Hata 'kullan' ile yüklenen bir dosyadaysa o dosyanın yolu, ana programdaysa None."""
        return getattr(self.satir, "dosya_adi", None)

    def bicimlendir(self):
        konum = f" ({satir_yeri(self.satir)})" if self.satir else ""
        if self.kesin:
            ipucu = self.ipucu or "Bu işlem yorumlayıcıda da hata verir."
            return f"Bu programda hata var{konum}: {self.mesaj}\nİpucu: {ipucu}"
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
    """Türü çalışma anında belli olan değer: boş, sayı, metin, mantık, dizi (liste[değer]) ya da sözlük (sözlük[metin, değer]).
    csv_oku/csv_çöz alanları, json_çöz sonucu ve karışık türlü dizi/sözlük öğeleri böyledir. C'de p_deger; işlemler
    yorumlayıcının calisma.islem, sira_al, gez ... kurallarını çalışma anında izler, tür uyuşmazlığında aynı iletiyle durur.
    deger_olabilir_mi türleriyle birleşince değer olur; başka türlerle birleşemez (açık ret)."""
    def __repr__(self):
        return "çalışma anı değeri"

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


class _DegisimSayaci(threading.local):
    """Herhangi bir hücre ya da tür tablosu değiştikçe artar; sabit nokta bununla izlenir. İş parçacığına özeldir: aynı süreçte
    yan yana derlenen programlar birbirinin sabit noktasını bozmaz."""
    sayi = 0
    tc = None


DEGISIM = _DegisimSayaci()


class _KendiniIcermeHatasi(TurCikarimHatasi):
    """Liste, sözlük ya da işlev türü kendini içeriyor: öğesi çalışma anı değeri olursa içermez."""


class TurHucresi:
    """Birleşebilen tür değişkeni (union-find). Aynı liste nesnesini gösterebilecek değerler aynı
    hücreyi paylaşır; hücrenin türü genişleyince bütün takma adlar onu görür."""
    __slots__ = ("ebeveyn", "tur", "no")
    _sayac = 0

    def __init__(self, tur=None):
        TurHucresi._sayac += 1
        self.no = TurHucresi._sayac  # kuruluş sırası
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
        try:
            _kendini_icerme_denetle(tur, k, dugum)
        except _KendiniIcermeHatasi:
            gorulen = {id(k)}
            if deger_olabilir_mi(k.tur, gorulen=gorulen) and deger_olabilir_mi(tur, gorulen=gorulen):
                eski = k.tur
                if not ayni_tur(eski, DegerTur()):
                    k.tur = DegerTur()
                    DEGISIM.sayi += 1
                    degere_cevir(eski, dugum, gorulen=gorulen)
                degere_cevir(tur, dugum, gorulen=gorulen)
                return
            raise
        yeni = tur_birlestir(k.tur, tur, dugum=dugum)
        if not ayni_tur(k.tur, yeni):
            k.tur = yeni
            DEGISIM.sayi += 1

    def birlestir(self, diger, dugum=None):
        a, b = self.kok(), diger.kok()
        if a is b:
            return
        try:
            _kendini_icerme_denetle(b.tur, a, dugum)
            _kendini_icerme_denetle(a.tur, b, dugum)
        except _KendiniIcermeHatasi:
            gorulen = {id(a), id(b)}
            if deger_olabilir_mi(a.tur, gorulen=gorulen) and deger_olabilir_mi(b.tur, gorulen=gorulen):
                eski_a, eski_b = a.tur, b.tur
                if b.no < a.no:
                    a, b = b, a
                a.tur = DegerTur()
                b.ebeveyn = a
                DEGISIM.sayi += 1
                degere_cevir(eski_a, dugum, gorulen=gorulen)
                degere_cevir(eski_b, dugum, gorulen=gorulen)
                return
            raise
        yeni = tur_birlestir(a.tur, b.tur, dugum=dugum)
        # Eski hücre kök kalır: türü bilinmeyen listenin işlev örneği anahtarı kökünden gelir (_ornek_etiket_anahtari);
        # kök, örneğin kendi yereline geçseydi her turda yeni bir örnek açılırdı
        if b.no < a.no:
            a, b = b, a
        b.ebeveyn = a
        a.tur = yeni
        DEGISIM.sayi += 1

    def kat(self, tur, dugum=None):
        """genislet; türler birleşmiyorsa ama ikisi de çalışma anı değeri olabiliyorsa ({"ad": "Ayşe", "yaş": 12}, [1, "a"])
        hücrenin türü çalışma anı değeri olur."""
        try:
            self.genislet(tur, dugum)
        except TurCikarimHatasi:
            if not (deger_olabilir_mi(self.coz()) and deger_olabilir_mi(tur)):
                raise
            self.genislet(DegerTur(), dugum)
            self.genislet(tur, dugum)

    def kat_birlestir(self, diger, dugum=None):
        """birlestir; türler birleşmiyorsa kat'taki gibi ortak tür çalışma anı değeri olur."""
        try:
            self.birlestir(diger, dugum)
        except TurCikarimHatasi:
            if not (deger_olabilir_mi(self.coz()) and deger_olabilir_mi(diger.coz())):
                raise
            self.genislet(DegerTur(), dugum)
            diger.genislet(DegerTur(), dugum)
            self.birlestir(diger, dugum)


def _kendini_icerme_denetle(tur, kok, dugum, derinlik=0):
    """Bir liste, sözlük ya da işlev türü kendini (doğrudan ya da iç içe) içeremez: sonsuz tür olurdu."""
    if derinlik > 16:
        raise TurCikarimHatasi("16 kattan derin iç içe tür derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
    if isinstance(tur, BelkiTur):
        _kendini_icerme_denetle(tur.ic_tur, kok, dugum, derinlik)
    elif isinstance(tur, ListeTur):
        if tur.hucre.kok() is kok:
            raise _KendiniIcermeHatasi("kendini içeren liste derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(tur.hucre.kok().tur, kok, dugum, derinlik + 1)
    elif isinstance(tur, SozlukTur):
        sh = tur.hucre.kok()
        if sh is kok or sh.anahtar_hucre.kok() is kok or sh.deger_hucre.kok() is kok:
            raise _KendiniIcermeHatasi("kendini içeren sözlük derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(sh.anahtar_hucre.kok().tur, kok, dugum, derinlik + 1)
        _kendini_icerme_denetle(sh.deger_hucre.kok().tur, kok, dugum, derinlik + 1)
    elif isinstance(tur, IslevTur):
        ih = tur.hucre.kok()
        if ih is kok:
            raise _KendiniIcermeHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        for ph in ih.param_hucreleri:
            if ph.kok() is kok:
                raise _KendiniIcermeHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
            _kendini_icerme_denetle(ph.kok().tur, kok, dugum, derinlik + 1)
        if ih.donus_hucresi.kok() is kok:
            raise _KendiniIcermeHatasi("kendini içeren işlev türü derlemede desteklenmiyor", satir=getattr(dugum, "satir", None))
        _kendini_icerme_denetle(ih.donus_hucresi.kok().tur, kok, dugum, derinlik + 1)


def deger_olabilir_mi(tur, derinlik=0, gorulen=None):
    """Çalışma anı değerine (DegerTur) dönüşebilen tür mü? Dizi, sözlük, küme, kesir, kalıp ve işlev dahil."""
    ic = belkisiz(tur)
    if derinlik > 16:
        return False
    if gorulen is None:
        gorulen = set()
    if isinstance(ic, ListeTur):
        hk = id(ic.hucre.kok())
        if hk in gorulen:
            return True
        gorulen = gorulen | {hk}
        return deger_olabilir_mi(ic.eleman_turu, derinlik + 1, gorulen)
    if isinstance(ic, KumeTur):
        hk = id(ic.hucre.kok())
        if hk in gorulen:
            return True
        gorulen = gorulen | {hk}
        return deger_olabilir_mi(ic.eleman_turu, derinlik + 1, gorulen)
    if isinstance(ic, SozlukTur):
        sh = ic.hucre.kok()
        dhk = id(sh.deger_hucre.kok())
        if id(sh) in gorulen:
            return True
        gorulen = gorulen | {id(sh)}
        if dhk in gorulen:
            return True
        gorulen = gorulen | {dhk}
        return deger_olabilir_mi(ic.deger_turu, derinlik + 1, gorulen)
    return isinstance(ic, (BosTur, TamTur, GercekTur, KesirTur, MantikTur, MetinTur, BosDegerTur, DegerTur, KalipTur, IslevTur))


def _deger_etiket_isle(ad):
    tc = DEGISIM.tc
    if tc is not None and ad not in tc.deger_etiketleri:
        tc.deger_etiketleri.add(ad)
        DEGISIM.sayi += 1


def deger_anahtar_turu(tur=None):
    """Çalışma anı değeri olan sözlüklerin ortak anahtar türü. tur: böyle bir sözlüğe giren anahtarın türü; metin değilse
    ({"ad": "x", "puanlar": {1: 10}}) programdaki bütün bu sözlüklerin anahtarı çalışma anı değeri olur ("anahtar" etiketi)."""
    if tur is not None and not isinstance(tur, (BosTur, MetinTur)):
        _deger_etiket_isle("anahtar")
    tc = DEGISIM.tc
    return DegerTur() if tc is not None and "anahtar" in tc.deger_etiketleri else MetinTur()


def degere_cevir(tur, dugum=None, gorulen=None):
    """deger_olabilir_mi türünü DegerTur'a hazırlar: dizi, sözlük ve kümenin öğe hücreleri değer olur; kalıp, kesir ve
    işlev işaretçi/değer olarak taşınır."""
    ic = belkisiz(tur)
    if gorulen is None:
        gorulen = set()
    if isinstance(ic, ListeTur):
        hk = id(ic.hucre.kok())
        if hk not in gorulen:
            gorulen.add(hk)
            if not ayni_tur(ic.hucre.coz(), DegerTur()):
                ic.hucre.genislet(DegerTur(), dugum)
    elif isinstance(ic, KumeTur):
        _deger_etiket_isle("kume")
        hk = id(ic.hucre.kok())
        if hk not in gorulen:
            gorulen.add(hk)
            if not ayni_tur(ic.hucre.coz(), DegerTur()):
                ic.hucre.genislet(DegerTur(), dugum)
    elif isinstance(ic, SozlukTur):
        kok = ic.hucre.kok()
        sk = id(kok)
        if sk not in gorulen:
            gorulen.add(sk)
            kok.anahtar_hucre.genislet(deger_anahtar_turu(kok.anahtar_hucre.coz()), dugum)
            if not ayni_tur(kok.deger_hucre.coz(), DegerTur()):
                kok.deger_hucre.genislet(DegerTur(), dugum)
    elif isinstance(ic, KesirTur):
        _deger_etiket_isle("kesir")
    elif isinstance(ic, IslevTur):
        _deger_etiket_isle("islev")
        if not ic.hucre.kok().degerde:
            ic.hucre.kok().degerde = True
            DEGISIM.sayi += 1
        for kb in ic.hucre.kaliplar():
            if kb is not None:
                _deger_etiket_isle("sinif")
                if not kb.kendisi_degerde:
                    kb.kendisi_degerde = True
                    DEGISIM.sayi += 1
        kok = ic.hucre.kok()
        ik = id(kok)
        if ik not in gorulen:
            gorulen.add(ik)
            for ph in kok.param_hucreleri:
                if deger_olabilir_mi(ph.coz()) and not ayni_tur(ph.coz(), DegerTur()):
                    ph.genislet(DegerTur(), dugum)
            if deger_olabilir_mi(kok.donus_hucresi.coz()) and not ayni_tur(kok.donus_hucresi.coz(), DegerTur()):
                kok.donus_hucresi.genislet(DegerTur(), dugum)
            eksik = set()
            for tur_k, kyn in kok.kaynaklar:
                if tur_k == "kisa" and kyn.dugum.varsayilanlar:
                    eksik.update(i for i, p in enumerate(kyn.dugum.parametreler) if p in kyn.dugum.varsayilanlar)
            if eksik:
                kok.eksik_ekle(eksik)
    elif isinstance(ic, KalipTur):
        _deger_etiket_isle("kalip")
        if ic.bilgi is not None and not ic.bilgi.degerde:
            ic.bilgi.degerde = True
            DEGISIM.sayi += 1
    return DegerTur()


def anahtar_olabilir_mi(tur):
    """Sözlük anahtarı / küme elemanı olarak karma (hash) alınabilen tür mü? (tam, gerçek, kesir, metin, mantık, boş, işlev,
    kalıbın kendisi ve belki hali)"""
    ic = belkisiz(tur)
    return isinstance(ic, (BosTur, TamTur, GercekTur, KesirTur, MantikTur, MetinTur, BosDegerTur, DegerTur, IslevTur))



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
        self.yerlesik_nesne = getattr(dugum, "yerlesik_nesne", None)  # arı ve kuyruğun gizli kalıbı (arilar.py): görünen türü
        self.modul_id = getattr(dugum, "modul_id", 0)
        self.kaynak_id = getattr(dugum, "kaynak_id", 0)
        self.bildirilen_alanlar = []         # [(alan_adi, deger_dugumu, deyim, bildirilen_tur)]
        self.bildirilen_alan_adlari = []     # [alan_adi, ...]
        self.olmayabilen_alanlar = []        # her nesnede bulunduğu kesin olmayan eklenmiş alanlar (kurucunun bir dalında, metotta, dışarıda)
        self.tum_alan_adlari = []            # bildirilen + kurucuda kesin oluşan (bu sırayla) + olmayabilen (sırası çalışırken belli olur)
        self.alan_turleri = {}               # alan_adi -> Tur
        self.alan_satirlari = {}             # alan_adi -> ilk satır
        self.metotlar = {}                   # metot_adi -> IslevTanimDugumu
        self.kurucu = None                   # IslevTanimDugumu veya None
        self.alan_notlari = {}               # alan varsayılan düğümlerine düşülen notlar
        self.kutulu_alanlar = set()          # başlangıç değerlerindeki => kapanışlarının yakaladığı önceki alanlar
        self.eksik_adlari = []               # programda okunan ama kalıpta olmayan adlar (çalışma anı hatası + öneri)
        self.degerde = False                 # çalışma anı değerinde (p_deger) taşınabilir aday kalıp mı
        self.kendisi_degerde = False         # kalıbın kendisi (f = Nokta) çalışma anı değerine giriyor mu
        self.alicisiz_metotlar = {}          # kalıbın adıyla okunan metot (Nokta.oluştur) -> üst düzey işlev kopyasının adı

    @property
    def nesne_turu(self):
        """Nesnesinin çalışma anındaki tür adı (calisma.turkce_tur_adi)."""
        return self.yerlesik_nesne or f"hücre<{self.gorunen_ad}>"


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
        a.anahtar_hucre.kat_birlestir(b.anahtar_hucre, dugum)
        a.deger_hucre.birlestir(b.deger_hucre, dugum)
        b.ebeveyn = a
        DEGISIM.sayi += 1


class SozlukTur(Tur):
    """Anahtar/değer sözlük türü: sözlük[A, D]. Türü karışık anahtarlar ({"a": 1, 2: 3}) çalışma anı değeridir."""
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
    """Sabit anahtarlı sistem yerleşik sözlüğü (dosya_bilgisi, komut_sonucu, http_istegi).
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

HTTP_ISTEGI_TUR = KayitSozlukTur("http_istegi", (
    ("no", "no", TamTur()),
    ("yöntem", "yontem", MetinTur()),
    ("yol", "yol", MetinTur()),
    ("sorgu", "sorgu", MetinTur()),
))


# HTTP sunucusu yerleşikleri: en az argüman sayısı ve argüman türleri
HTTP_YERLESIKLERI = {
    "http_dinle": (0, ("tam",)),
    "http_bekle": (1, ("tam", "sayı")),
    "http_baslik": (2, ("tam", "metin")),
    "http_govde": (1, ("tam",)),
    "http_yanit_basligi": (3, ("tam", "metin", "metin")),
    "http_yanitla": (2, ("tam", "tam", "içerik", "metin")),
    "http_dosya_gonder": (2, ("tam", "metin", "metin")),
    "http_kapat": (1, ("tam",)),
}


# Dış program yerleşikleri (surec.py): en az argüman sayısı ve argüman türleri
SUREC_YERLESIKLERI = {
    "komut_calistir": (1, ("metin listesi", "sayı", "metin")),
    "surec_baslat": (1, ("metin listesi",)),
    "surec_yaz": (2, ("tam", "metin")),
    "surec_oku": (1, ("tam", "sayı")),
    "surec_girdiyi_kapat": (1, ("tam",)),
    "surec_bitir": (1, ("tam", "sayı")),
}

# İlk argümanı kapı, istek ya da süreç numarası olan yerleşikler: ileti denemesinde çalıştırılmaz. Yorumlayıcı önce numaranın
# türüne bakar; iletisi yalnız o yanlışsa baştan bellidir.
NUMARALI_YERLESIKLER = {*HTTP_YERLESIKLERI, "surec_yaz", "surec_oku", "surec_girdiyi_kapat", "surec_bitir"}


class IslevImzaHucresi:
    """Birleşebilen işlev imzası (union-find). Aynı değişkene, listeye ya da parametreye akan işlev
    değerleri aynı imza hücresini paylaşır."""
    __slots__ = ("ebeveyn", "param_hucreleri", "donus_hucresi", "kaynaklar", "eksikler", "degerde")

    def __init__(self, param_sayisi):
        self.ebeveyn = None
        self.param_hucreleri = [TurHucresi() for _ in range(param_sayisi)]
        self.donus_hucresi = TurHucresi()
        self.kaynaklar = []
        self.eksikler = set()  # en az bir çağrıda verilmeyen (varsayılanı hesaplanan) parametrelerin sıraları
        self.degerde = False  # çalışma anı değerine giriyor mu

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
            DEGISIM.sayi += 1

    def eksik_ekle(self, siralar):
        k = self.kok()
        if not k.eksikler.issuperset(siralar):
            k.eksikler.update(siralar)
            DEGISIM.sayi += 1

    def kaliplar(self):
        """Değerin her kaynağı için kalıbı ('f = Nokta'); kaynak işlevse None."""
        return [getattr(ko.dugum, "kalip_degeri", None) if tur == "kisa" else None for tur, ko in self.kok().kaynaklar]

    def kalip_mi(self):
        """Değer kalıbın kendisi mi? Kaynaklar ikisini de içeriyorsa None."""
        turler = {kb is not None for kb in self.kaliplar()}
        return False if not turler else turler.pop() if len(turler) == 1 else None

    def birlestir(self, diger, dugum=None):
        a, b = self.kok(), diger.kok()
        if a is b:
            return
        if a.kaynaklar and b.kaynaklar and a.kalip_mi() != b.kalip_mi():
            raise TurCikarimHatasi("kalıp ile işlev birleştirilemez", satir=getattr(dugum, "satir", None))
        if len(a.param_hucreleri) != len(b.param_hucreleri):
            raise TurCikarimHatasi(
                f"farklı parametre sayılı işlevler birleştirilemez ({len(a.param_hucreleri)} ve {len(b.param_hucreleri)})",
                satir=getattr(dugum, "satir", None),
            )
        for pa, pb in zip(a.param_hucreleri, b.param_hucreleri):
            pa.kat_birlestir(pb, dugum)
        a.donus_hucresi.kat_birlestir(b.donus_hucresi, dugum)
        for kyn in b.kaynaklar:
            if kyn not in a.kaynaklar:
                a.kaynaklar.append(kyn)
        a.eksikler |= b.eksikler
        a.degerde = a.degerde or b.degerde
        b.ebeveyn = a
        DEGISIM.sayi += 1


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

    @property
    def kalip_mi(self):
        return self.hucre.kalip_mi()

    def __repr__(self):
        if self.kalip_mi:
            return "kalıp"
        turler = self.param_turleri
        if turler and all(isinstance(t, BosTur) for t in turler):  # henüz çağrılmamış işlev
            return f"{len(turler)} parametreli işlev"
        return f"işlev({', '.join(str(t) for t in turler)}) => {self.donus_turu}"

    def __eq__(self, other):
        return (
            isinstance(other, IslevTur)
            and self.param_turleri == other.param_turleri
            and self.donus_turu == other.donus_turu
            and self.kalip_mi == other.kalip_mi
        )

    def __hash__(self):
        return hash(("islev", self.param_sayisi))

    def etiket(self):
        pt = self.param_turleri
        p_ek = "_".join(t.etiket() for t in pt) if pt else "yok"
        return f"{'kalipd' if self.kalip_mi else 'islev'}_{len(pt)}_{p_ek}__d_{self.donus_turu.etiket()}"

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


class DegereDugumu(Dugum):
    """Kod üretiminde çalışma anı değerine çevrilen işlenen: yerleşiğin baştan belli türüyle almadığı argüman ("degere_args" notu,
    birleşim(k, boş olabilen küme)) ya da anahtar ("degere_alan" notu, s[boş olabilen dizi]). Tür çıkarımından sonra kurulur."""
    def __init__(self, ifade, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ifade = ifade

    def __repr__(self):
        return f"Değere({self.ifade!r})"


# Kümeyi Python'daki gibi list(küme) ile dizi olarak gezen yerleşikler (yerlesik._dizi_ogeleri, toplam ...): ilk argüman
KUME_LISTE_YERLESIKLERI = {
    "toplam", "carpim", "ortalama", "en_buyuk", "en_kucuk", "sirala", "esle", "suz", "say", "grupla",
    "hepsi_mi", "herhangi_mi",
}


# Yerleşiklerin çalışma anı değeri (DegerTur) olarak verilebilen argümanları. Değer çağrıdan önce çalışma anında açılır;
# uymayan türde yorumlayıcının kendi iletisiyle durulur (c_arka_uc._degerli_cagri). Beklentiler:
#   "metin" metin · "metin?" metin ya da boş · "metne" her değer, ekrana yazılan haliyle · "metne?" onun boşu boş bırakanı ·
#   "yalnız metin" metin değilse boş
#   "sayı" sayı (yerleşik kabul ediyorsa mantık da) · "sayı?" sayı ya da boş · "dizi" dizi · "öğeler" dizi ya da metnin
#   harfleri · "küme öğeleri" ayrıca sözlüğün anahtarları, boşta hiçbiri · "sayılar" / "metinler" öğeleri sayı / metin olan dizi · "değer" değerin kendisi (öteki argüman da değere çevrilir)
DEGER_BEKLENTILERI = {
    **dict.fromkeys(("buyuk_harf", "kucuk_harf", "kirp", "bayt_sayisi", "baytlar", "karakter_sayisi", "karakterler",
                     "yazidan_sayi", "csv_coz", "csv_oku", "dosya_oku", "petek_oku", "dosya_yaz", "petek_yaz", "dosya_ekle",
                     "dosya_sil", "dosya_bayt_oku", "klasor_listele", "klasor_olustur", "dosya_bilgisi",
                     "sembolik_bag_oku", "ortam_al"), ("metin",)),
    **dict.fromkeys(("dosya_kopyala", "dosya_tasi", "sembolik_bag_olustur"), ("metin", "metin")),
    "dosya_bayt_yaz": ("metin", "dizi"),
    "dosya_var_mi": ("yalnız metin",),
    "bol": ("metin", "metne?"),
    "degistir": ("metin", "metne", "metne"),
    "birlestir": ("dizi", "metne"),
    "baslar_mi": ("yalnız metin", "metne"),
    "biter_mi": ("yalnız metin", "metne"),
    "ek": (None, "metne"),
    **dict.fromkeys(("oku", "girdi", "sayi_oku"), ("metne",)),
    **dict.fromkeys(("yuvarla", "mutlak", "karekok", "taban", "tavan", "sinus", "kosinus", "tanjant", "arksinus", "arkkosinus", "ln", "ustel", "cift_mi",
                     "tek_mi", "pozitif_mi", "negatif_mi", "asal_mi", "pay", "payda", "sayi_yaz", "sayi_okunusu", "bit_degil", "bekle", "cikis"),
                    ("sayı",)),
    **dict.fromkeys(("logaritma", "arktanjant", "kes_bol", "kes_kalan", "bit_ve", "bit_veya", "bit_ozel_veya", "sola_kaydir",
                     "saga_kaydir"), ("sayı", "sayı")),
    "yakin_mi": ("sayı", "sayı", "sayı"),
    **dict.fromkeys(("toplam", "carpim"), ("sayılar", "sayı")),
    "ortalama": ("sayılar",),
    **dict.fromkeys(("terslen", "tekil", "tekilles", "ekli", "bayttan_metin"), ("dizi",)),
    "suzul": ("dizi", "işlev"),
    **dict.fromkeys(("esle", "suz", "grupla"), ("öğeler", "işlev")),
    **dict.fromkeys(("hepsi_mi", "herhangi_mi"), ("öğeler", "işlev?")),
    **dict.fromkeys(("ters", "temizlen"), ("değer",)),
    "kume": ("küme öğeleri",),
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


def tur_birlestir_degerle(t1, t2, dugum=None):
    """tur_birlestir; türler birleşmiyorsa ama ikisi de çalışma anı değeri olabiliyorsa (x = 5, sonra x = "beş") sonuç
    çalışma anı değeridir. Değişken, kalıp alanı, dönüş değeri ve dallı ifadeler içindir."""
    try:
        return tur_birlestir(t1, t2, dugum=dugum)
    except TurCikarimHatasi:
        if not (deger_olabilir_mi(t1) and deger_olabilir_mi(t2)):
            raise
        degere_cevir(t1, dugum)
        return degere_cevir(t2, dugum)


SAYI_TURLERI = (TamTur, GercekTur)
ISLEM_SAYI_TURLERI = (TamTur, GercekTur, MantikTur)
# Kesir de sayıdır; ama gerçekle aynı değerde birleşemediği için SAYI_TURLERI'ne girmez (her kullanım yeri ayrıca ele alır)
KESIRLI_SAYI_TURLERI = (TamTur, GercekTur, KesirTur)
# Büyüklüğü küçüklüğü olmayan, yalnız eşitliği sorulabilen türler
SIRASIZ_TURLER = (SozlukTur, KayitSozlukTur, KumeTur, KalipTur, IslevTur)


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
        diger = t2 if isinstance(t1, DegerTur) else t1
        if deger_olabilir_mi(diger):
            degere_cevir(diger, dugum)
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

# Arı çizimi (cizim.py): yerleşiğin en az ve en çok argüman sayısı, sonucunun türü ("konum": [x, y] dizisi)
CIZIM_YERLESIKLERI = {
    **dict.fromkeys(("ileri", "geri", "petek_ciz"), (0, 1, "konum")), "git": (2, 2, "konum"), "konum": (0, 0, "konum"),
    **dict.fromkeys(("saga_don", "sola_don"), (0, 1, GercekTur)), "aci": (0, 0, GercekTur),
    "renk": (1, 1, MetinTur), "cizim_kaydet": (0, 1, MetinTur), "cizim_svg": (0, 0, MetinTur),
    **dict.fromkeys(("kalem_kaldir", "kalem_indir"), (0, 0, MantikTur)),
    "ekrana_ciz": (0, 2, BosDegerTur), "cizim_temizle": (0, 0, BosDegerTur),
}

# Yan etkisiz yerleşikler: argümanlarındaki çağrılar dışında durumu değiştirmezler (değerlendirme sırası için).
SAF_YERLESIKLER = {
    "uzunluk", "toplam", "en_buyuk", "en_kucuk", "mutlak", "karekok",
    "cift_mi", "tek_mi", "metin", "sayi", "aralik", "bos_mu", "deger_al",
    "anahtarlar", "degerler", "al",
    "bayt_sayisi", "baytlar", "bayttan_metin", "karakter_sayisi", "karakterler",
    "sinus", "kosinus", "tanjant", "arksinus", "arkkosinus", "arktanjant", "ln", "logaritma", "ustel", "yakin_mi", "kes_bol", "kes_kalan",
    "bit_ve", "bit_veya", "bit_ozel_veya", "bit_degil", "sola_kaydir", "saga_kaydir",
    "kopya", "kesir", "pay", "payda", "kesir_mi", "kume", "birlesim", "kesisim", "fark", "alt_kume_mi", "kume_mi",
    "mantik", "dizi", "liste", "sozluk",
}

# Dış dünyaya dokunmayan yerleşikler: derleyicinin reddettiği çağrı, türlerin temsilcileriyle yorumlayıcının kendi işlevinde
# denenebilir (_kesin_yerlesik_hatasi). Argümanını değiştirenler de olur: deneme kopyayladır. İşlev çağıranlarda (eşle, süz …)
# türü doğru toplulukların temsilcileri arasında boş olan da vardır: ona işlev çağrılmaz, çağrı çalışmış sayılır.
DENENEBILIR_YERLESIKLER = SAF_YERLESIKLER | {
    "buyuk_harf", "kucuk_harf", "kirp", "temizle", "temizlen", "bol", "birlestir", "degistir", "bul", "konum", "say",
    "icerir_mi", "baslar_mi", "biter_mi", "bicimle", "ters", "terslen", "sirala", "siralan", "tekil", "tekilles",
    "ek", "ekle", "ekli", "sil", "cikar", "carpim", "ortalama", "yuvarla", "taban", "tavan", "asal_mi", "pozitif_mi",
    "negatif_mi", "json_coz", "json_metin", "csv_coz", "sayi_okunusu", "yazidan_sayi",
    "esle", "suz", "suzul", "grupla", "hepsi_mi", "herhangi_mi", "rastgele",
    "tur", "tam_mi", "sayi_mi", "metin_mi", "mantik_mi", "dizi_mi", "sozluk_mu",
    *cizim.ARGUMANLI_ISLEVLER,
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


def _tur_temsilcileri(tur):
    """Bir türün yorumlayıcıdaki temsilci değerleri (kesin_hata.temsilciler); temsil edilemeyen türde None."""
    for sinif, ad in ((TamTur, "tam"), (GercekTur, "gerçek"), (KesirTur, "kesir"), (MantikTur, "mantık"), (MetinTur, "metin"),
                      (BosDegerTur, "boş"), (ListeTur, "dizi"), (SozlukTur, "sözlük"), (KumeTur, "küme")):
        if isinstance(tur, sinif):
            return temsilciler(ad)
    return None


def tur_adi_sabiti(t):
    """calisma.turkce_tur_adi'nin derleme anında bilinen karşılığı (BelkiTur/KesirTur/DegerTur/BosTur için None)."""
    if isinstance(t, (TamTur, GercekTur)):
        return "sayı"
    if isinstance(t, MetinTur):
        return "metin"
    if isinstance(t, MantikTur):
        return "mantık"
    if isinstance(t, ListeTur):
        return "dizi"
    if isinstance(t, (SozlukTur, KayitSozlukTur)):
        return "sözlük"
    if isinstance(t, KumeTur):
        return "küme"
    if isinstance(t, KalipTur):
        return t.bilgi.nesne_turu if t.bilgi is not None else f"hücre<{t.gorunen_ad}>"
    if isinstance(t, IslevTur):
        return {True: "kalıp", False: "işlev"}.get(t.kalip_mi)
    if isinstance(t, BosDegerTur):
        return "boş"
    return None


def olasi_tur_adlari(t):
    """t türündeki bir değerin çalışma anında alabileceği tür adları; hiçbir şey bilinmiyorsa None."""
    if isinstance(t, BelkiTur):
        ic = olasi_tur_adlari(t.ic_tur)
        return None if ic is None else ic | {"boş"}
    if isinstance(t, KesirTur):
        return frozenset(("sayı", "kesir"))
    ad = tur_adi_sabiti(t)
    return None if ad is None else frozenset((ad,))


# Tür sınayan yerleşikler (cagri_turu -> doğru verdiği tür adları)
_TUR_SINAMALARI = {
    "yerlesik_sayi_mi": frozenset(("sayı", "kesir")), "yerlesik_metin_mi": frozenset(("metin",)),
    "yerlesik_dizi_mi": frozenset(("dizi",)), "yerlesik_sozluk_mu": frozenset(("sözlük",)),
    "yerlesik_mantik_mi": frozenset(("mantık",)), "yerlesik_kume_mi": frozenset(("küme",)),
    "yerlesik_kesir_mi": frozenset(("kesir",)),
}


def _deneme_temsilcileri(tur):
    """Yerleşik ve sözlük anahtarı denemeleri için temsilciler: _tur_temsilcileri + kalıp örnekleri."""
    if not isinstance(tur, KalipTur):
        return _tur_temsilcileri(tur)
    nesne = tur.bilgi is not None and tur.bilgi.yerlesik_nesne
    return yerlesik_nesne_ornekleri(nesne) if nesne else kalip_ornekleri(tur.gorunen_ad)


def yerlesik_islec_hatasi(islec, tur_adi):
    """Yerleşik bir işlevle tur_adi türünde bir değer arasındaki işlemin yorumlayıcıdaki hatası: (ileti, ipucu).
    Başlangıç değeri verilmemiş 'toplam += x' için."""
    from petek.calisma import islem
    deger = kalip_ornegi(tur_adi[len("hücre<"):-1]) if tur_adi.startswith("hücre<") else temsilciler(tur_adi)[0]
    hata = kesin_hata(lambda a: islem(islem, islec, a), [deger])
    assert hata is not None, f"işlev {islec} {tur_adi} hata vermedi"
    return hata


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
IC_SOZLESME = "$olmalı"


def yeni_sozdizimini_indirge(kok, sozlesmesiz=False):
    """Derleme hattına özgü (yerinde): çoklu atama, desenli seçim deyimi, değer üreten seçim ifadesi ve sözleşmeyi
    derleyicinin bildiği yapılara indirger. Konumlar korunur; hesaplanma sırası yorumlayıcıyla aynıdır.
      a, b = x, y          -> $çN_1 = x; $çN_2 = y; a = $çN_1; b = $çN_2
      a, b = kaynak        -> $çN = kaynak; $çöz($çN, 2); a = $çN[1]; b = $çN[2]
      h değerine göre (desenli)   -> $sN = h; eğer <desen> ise ... yoksa eğer <desen> ise ... değilse ...
      r = h değerine göre: ...    -> $sN = h; r = <desen> ise v1 yoksa ... (şart ifadesi)
      k olmalı m           -> eğer değil k ise $olmalı(m)   (m yalnız k sağlanmazsa hesaplanır; sozlesmesiz ise atılır)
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
        if isinstance(x, SozlesmeDugumu):
            if sozlesmesiz:
                return []
            ileti = x.mesaj if x.mesaj is not None else MetinDugumu("Sözleşme sağlanmadı.", satir=x.satir, sutun=x.sutun)
            tuzak = IslevCagrisiDugumu(degisken(IC_SOZLESME, x), [ileti], satir=x.satir, sutun=x.sutun)
            kosul = TekTerimliIslemDugumu("değil", x.kosul, satir=x.kosul.satir, sutun=x.kosul.sutun)
            return deyim_ac(EgerDugumu(kosul, [IfadeDeyimiDugumu(tuzak, satir=x.satir, sutun=x.sutun)], satir=x.satir, sutun=x.sutun))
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
        """Zincirli karşılaştırma: 'a < b < c' -> '(a < b) ve (b < c)'; hesaplanma sırası ve kısa devre yorumlayıcıyla
        aynıdır. Çağrı içeren ortadaki terim bir kez hesaplanır: C kodu değerini ilk okunuşunda tutar (_zincir_yazilan),
        sağdaki karşılaştırma onu okur (_zincir_okunan); ötekilerin ikinci kez okunması gözlenemez."""
        halkalar = []
        n = d
        while isinstance(n, IkiTerimliIslemDugumu) and getattr(n, "zincirli", False):
            halkalar.append(n)
            n = n.sol
        halkalar.append(n)
        halkalar.reverse()  # halkalar[i]: i. karşılaştırmanın işleci ve konumu
        terimler = [ac(n.sol)] + [ac(h.sag) for h in halkalar]
        sonuc, tutulan = None, []
        for i, h in enumerate(halkalar):
            sol = terimler[i]
            if i > 0:
                sol = copy.deepcopy(terimler[i])
                if cagri_iceriyor(sol):
                    ad = f"_zt{yeni_no()}"
                    setattr(sol, "_zincir_okunan", ad)
                    setattr(terimler[i], "_zincir_yazilan", ad)
                    tutulan.append(terimler[i])
            k = IkiTerimliIslemDugumu(sol, h.islec, terimler[i + 1], satir=h.satir, sutun=h.sutun)
            sonuc = k if sonuc is None else IkiTerimliIslemDugumu(sonuc, "ve", k, satir=h.satir, sutun=h.sutun)
        if tutulan:
            setattr(sonuc, "_zincir_tutulan", tutulan)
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


_SIRALI_DUGUM_ALANLARI = {}


def _sirali_dugum_alanlari(sinif):
    alanlar = _SIRALI_DUGUM_ALANLARI.get(sinif)
    if alanlar is None:
        alanlar = _SIRALI_DUGUM_ALANLARI[sinif] = tuple(sorted(_dugum_alanlari(sinif)))
    return alanlar


_SONRASI_EK_DUGUM_ALANLARI = {
    DegiskenDugumu: ("adli_islev_hedef", "yerlesik_sarmal"),
    NitelikErisimDugumu: ("bagli_metot_hedef", "deger_okuma_dallari", "yerlesik_sarmal"),
    AkisCagriDugumu: ("akis_h_ifade", "akis_sentetik_cagri", "akis_v_ifade"),
    ZincirCagriDugumu: ("zincir_cagri",),
    IslevCagrisiDugumu: (
        "belki_ufcs", "kalip_ufcs", "ortaklik_cagrilar", "ufcs_islev_hedef", "yerlesik_argumanlari",
        "deger_kalip_dallari", "deger_ufcs_dali",
    ),
    SuresinceBlokDugumu: ("birakma_dallari",),
}

# _SONRASI_EK_DUGUM_ALANLARI gezginlerinin (_kullanici_cagrisi_var_mi ve _dene_icinde_atananlar) bilerek atladığı,
# __init__ dışında eklenen ve içinde Dugum taşıyan alanlar:
# - akis_gecici_*, zincir_gecici, ortaklik_*_yer: yalnız yaprak OrtaklikGeciciDugumu taşır (çağrı/'olmazsa' içermez)
# - baglama: sözlük; kaynaklar zaten argumanlar'da, varsayilan_sirasi ayrı p_varsayilan_* C işlevinde üretilir
# - kesir_varyantlari: çağrının aynı hedefli ve argümanlı hâlleri
# - _* önbellek/iç kopyalar: düğümleri açık alanlarda ya da AST çocuklarında zaten var (_yakala_atamasi sabit metin)
_SONRASI_EK_ATLA = frozenset((
    "akis_gecici_h", "akis_gecici_v", "zincir_gecici",
    "ortaklik_aday_yer", "ortaklik_adli_yer", "baglama",
    "deger_arg_geciciler", "deger_atama_dallari",
    "_akis_sentetik", "_zincir_sentetik", "_belki_ufcs_sentetik",
    "_kalip_ufcs_sentetik", "_ortaklik_sentetik", "_deger_okuma_sentetik",
    "_deger_cagri_sentetik", "_yakala_atamasi", "_birakma_sentetik", "_zincir_tutulan", "kesir_varyantlari", "_kesir_varyant_dugumleri",
    "_alicisiz_okuma",
    # işlenenleri düğümün kendi çocuklarıdır
    "kesin_tuzak", "hedef_tuzak", "_harf_islemi", "yerlesik_cagrisi", "_yerlesik_deger_sentetik",
    "onceden_hesaplanan", "_yerlesik_sira_sentetik",
    "cagrilan",  # 'arı başlat x.ad()': alıcısı düğümün argümanıdır (arilar.CYardimcisiDugumu)
    # Üst düzeyde zaten gezilen işlev tanımlarına göndermeler (ic_islev.py; varsayılanlı işlevin değer sarmalı)
    "tanim", "ust_islev", "ic_gerek", "islev_degeri",
))


BIRAKMA_ADLARI = ("bırakılınca", "birakilinca")


def suresince_bloklarini_indir(x, gorunen_adlar, sayac):
    """Deyim listelerindeki 'kaynak süresince ad' bloklarını (yerinde) '$rN = kaynak' ataması ve SuresinceBlokDugumu yapar."""
    if isinstance(x, (list, tuple, dict)):
        for y in list(x.values() if isinstance(x, dict) else x):
            suresince_bloklarini_indir(y, gorunen_adlar, sayac)
        if isinstance(x, list):
            for i in reversed([i for i, y in enumerate(x) if isinstance(y, SuresinceDugumu)]):
                d = x[i]
                sayac[0] += 1
                ad = f"$r{sayac[0]}"
                gorunen_adlar[ad] = d.ad
                yer = {"satir": d.satir, "sutun": d.sutun}
                x[i:i + 1] = [AtamaDugumu(DegiskenDugumu(ad, **yer), d.kaynak, "=", **yer),
                              SuresinceBlokDugumu(DegiskenDugumu(ad, **yer), d.ad, d.govde, **yer)]
    elif isinstance(x, Dugum):
        for alan in _dugum_alanlari(type(x)):
            suresince_bloklarini_indir(getattr(x, alan, None), gorunen_adlar, sayac)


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
        for attr in _dugum_alanlari(type(d)):
            val = getattr(d, attr, None)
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
            if getattr(d, "dongude", False):
                raise TurCikarimHatasi(f"döngünün içinde tanımlanan kalıp ('{d.ad}') derlenmiyor", satir=d.satir, sutun=d.sutun,
                                       ipucu="Kalıbın tanımını döngünün önüne taşı.")
            raise TurCikarimHatasi("iç içe kalıp tanımı derlemede henüz desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, HataDondurDugumu):
            raise TurCikarimHatasi("'hata döndür' derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, KullanDugumu):
            raise TurCikarimHatasi("koşul, döngü veya işlev içinde 'kullan' derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, AriGorevDugumu):
            raise TurCikarimHatasi("arı/kuyruk eşzamanlılığı derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)
        if isinstance(d, IslevCagrisiDugumu) and isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            if ad == "kullan" and ad not in golgelenen:
                raise TurCikarimHatasi("ifade olarak 'kullan(...)' çağrısı derlemede desteklenmiyor", satir=d.satir, sutun=d.sutun)

        # Çocuk düğümleri gez (alfabetik sırada: hata sırası dir() ile aynı kalır)
        for attr in _sirali_dugum_alanlari(type(d)):
            val = getattr(d, attr, None)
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


def _kullanilan_adlar(d, adlar, onek="", golge=frozenset()):
    """Düğümde geçen değişken adlarını ve UFCS ile çağrılabilecek nitelik adlarını toplar (ihtiyatlı: ölü dallar da
    sayılır). golge: içinde bulunulan işlev, kısa işlev, küme kurucu ya da 'olmazsa h =>' kapsamının bağladığı adlar;
    dıştaki aynı adlı işlevi örttüklerinden sayılmazlar. onek: yüklenen dosyanın kendi adlarının öneki ('kullan'
    genişletmesi nitelik ve ortaklık adlarını öneklemez). Başka dosyanın kodu ve 'örnekler:' sayılmaz."""
    from petek.calisma import _dugum_alanlari
    if isinstance(d, (list, tuple)):
        for x in d:
            _kullanilan_adlar(x, adlar, onek, golge)
        return adlar
    if isinstance(d, dict):
        for x in d.values():
            _kullanilan_adlar(x, adlar, onek, golge)
        return adlar
    if not isinstance(d, Dugum) or isinstance(d, (ModulBlokDugumu, OrneklerDugumu)) or getattr(d, "tanim_yeri", False):
        return adlar
    if getattr(d, "ortulen_yerlesik", None):
        adlar.add(d.ortulen_yerlesik)  # x.uzunluk(): 'kullan'dan gelen, yerleşikle aynı adlı işlev

    def cagrilabilir(ad):
        adlar.update(onek + a for a in (ad, ortaklik_koku(ad)) if a and a not in golge)

    if isinstance(d, DegiskenDugumu):
        if d.ad not in golge:
            adlar.add(d.ad)
        kok = ortaklik_koku(d.ad)
        if kok:
            cagrilabilir(kok)
        return adlar
    if isinstance(d, IslevCagrisiDugumu) and isinstance(d.hedef, NitelikErisimDugumu):
        cagrilabilir(d.hedef.nitelik)
    ic_golge = golge
    ic_alanlar = ()
    if isinstance(d, (IslevTanimDugumu, KisaIslevDugumu)):
        ic_golge, ic_alanlar = golge | set(d.parametreler or ()), ("govde",)
    elif isinstance(d, (ListeUreticiDugumu, SozlukUreticiDugumu)):
        ic_golge, ic_alanlar = golge | set(d.degiskenler), ("kosul", "ifade", "anahtar", "deger")
    elif isinstance(d, OlmazsaDugumu) and d.kip == "yakala" and d.hata_adi:
        ic_golge, ic_alanlar = golge | {d.hata_adi}, ("sag",)
    elif isinstance(d, KalipTanimDugumu):
        # Alan adı dıştaki aynı adlı işlevi kullanmaz; yalnız varsayılan değeri hesaplanır
        _kullanilan_adlar([getattr(a, "deger", None) for a in d.alanlar or ()], adlar, onek, golge)
        return _kullanilan_adlar(d.metotlar, adlar, onek, golge)
    for alan in _dugum_alanlari(type(d)):
        deger = getattr(d, alan, None)
        if deger and isinstance(deger, (Dugum, list, tuple, dict)):
            _kullanilan_adlar(deger, adlar, onek, ic_golge if alan in ic_alanlar else golge)
    return adlar


def _erken_kullanimlar(deyimler, onek=""):
    """Yorumlayıcı üst düzey işlev ve kalıp tanımını ancak o satıra gelince yapar; derlenmiş programda ise bütün tanımlar
    baştan hazırdır. Tanımından önce (doğrudan ya da o noktada çağrılabilecek işlevler üzerinden) kullanılan adlar:
    (ad, kullanan deyim, tanımı | 'kullan'ın getirdiği işlevin örttüğü yerleşiğin adı). İhtiyatlıdır: ölü dalları da sayar.
    deyimler: tek bir dosyanın üst düzey deyimleri, yazıldıkları sırayla; onek: dosyanın adlarının öneki."""
    tanim_sira = {}
    govdeler = {}
    ortulen = {}
    for i, d in enumerate(deyimler):
        if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)) and d.ad not in tanim_sira:
            tanim_sira[d.ad] = i
            govdeler[d.ad] = d
        for ad, gorunen in (getattr(d, "ortulen_yerlesikler", None) or {}).items():
            tanim_sira[ad] = i
            ortulen[ad] = gorunen
    if not tanim_sira:
        return
    # Değişkenin ('ad = $bN_ad') o ana dek çalışmış olabilecek tanımları
    degiskenler = {}
    if any(ad.startswith(onek + "$b") for ad in tanim_sira):
        for d in deyimler:
            for x in _dugumleri_gez(d):
                if getattr(x, "tanim_yeri", False):
                    degiskenler.setdefault(x.hedef.ad, set()).add(x.deger.ad)
    tanimli = set(tanim_sira) | set(degiskenler)
    bagimli = {}
    for i, d in enumerate(deyimler[:max(tanim_sira.values())]):  # son tanımdan sonraki deyim hiçbirini erken kullanamaz
        if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
            continue
        gorulen = set()
        yigin = sorted(_kullanilan_adlar(d, set(), onek) & tanimli)
        while yigin:
            ad = yigin.pop()
            if ad in gorulen:
                continue
            gorulen.add(ad)
            if ad in degiskenler:
                yigin.extend(sorted(ic for ic in degiskenler[ad] - gorulen if tanim_sira[ic] <= i))
            elif tanim_sira[ad] > i:
                yield ad, d, ortulen.get(ad) or govdeler[ad]
            elif ad not in ortulen:
                if ad not in bagimli:
                    bagimli[ad] = _kullanilan_adlar(govdeler[ad], set(), onek) & tanimli
                yigin.extend(sorted(bagimli[ad] - gorulen))


def _hemen_kullanilan_adlar(d):
    """Deyim çalışınca kesin okunan adlar (UFCS nitelikleri dahil): kısa işleve ve koşullu işlenenlere inilmez."""
    if isinstance(d, (list, tuple)):
        return {ad for x in d for ad in _hemen_kullanilan_adlar(x)}
    if not isinstance(d, Dugum) or isinstance(d, (
            KisaIslevDugumu, KosulIfadesiDugumu, OlmazsaDugumu, YoksaDugumu, SecimIfadesiDugumu, ListeUreticiDugumu,
            SozlukUreticiDugumu)) or isinstance(d, IkiTerimliIslemDugumu) and d.islec in ("ve", "veya"):
        return set()
    if isinstance(d, DegiskenDugumu):
        return {d.ad}
    adlar = {d.hedef.nitelik} if isinstance(d, IslevCagrisiDugumu) and isinstance(d.hedef, NitelikErisimDugumu) else set()
    for alan in _dugum_alanlari(type(d)):
        adlar |= _hemen_kullanilan_adlar(getattr(d, alan, None))
    return adlar


def erken_kullanilanlar(deyimler):
    """Tanımından önce kullanılabilecek işlev ve kalıplar: blok_islevlerini_cikar değişken yapar, çalışırken yorumlayıcıdaki gibi
    tanımsızdır ya da değildir. Dışarıda kalan ikisi reddedilir: kesin çalışan düz bir deyimin doğrudan kullandığı ad (programın
    hatasıdır, derlerken bildirilir) ve yerleşik işlev adı (tanımdan önce yerleşiği gösterir)."""
    adlar, kesin = set(), set()
    for ad, d, _tanim in _erken_kullanimlar(deyimler):
        if ad.startswith("$") or yerlesik_norm(ad) in yerlesik_adlari():
            continue
        adlar.add(ad)
        if isinstance(d, (IfadeDeyimiDugumu, AtamaDugumu, CokluAtamaDugumu, DegiskenTanimDugumu)) and ad in _hemen_kullanilan_adlar(d):
            kesin.add(ad)
    return adlar - kesin


def tanimdan_once_kullanimi_denetle(deyimler, onek=""):
    """Tanımından önce kullanılabilecek üst düzey işlev/kalıp hâlâ varsa derlemede açıkça reddedilir; aksi hâlde yorumlayıcının
    'tanımlanmamış' hatası verdiği program derlenince sessizce çalışırdı. 'kullan' genişletmesi tanımları birleşik programın
    başına taşıdığından çok dosyalı programda her dosya genişletilirken denetlenir (onek: dosyanın adlarının öneki)."""
    for ad, d, tanim in _erken_kullanimlar(deyimler, onek):
        if isinstance(tanim, str):
            raise TurCikarimHatasi(
                f"'{tanim}' yerleşiği, aynı adlı işlevi getiren 'kullan' satırından önce kullanılıyor; bu satırda "
                "yerleşik, sonrasında kovanın işlevi çağrılır (derlemede desteklenmiyor)",
                satir=getattr(d, "satir", None), sutun=getattr(d, "sutun", None),
                ipucu="'kullan' satırını programın başına al ya da kovanı takma adla yükle: kullan \"kovan\" k olarak",
            )
        tur_adi = "kalıbı" if isinstance(tanim, KalipTanimDugumu) else "işlevi"
        gorunen = getattr(tanim, "gorunen_ad", None) or ad[len(onek):]
        raise TurCikarimHatasi(
            f"'{gorunen}' {tur_adi} tanımlandığı satırdan önce kullanılıyor; yorumlayıcıda burada '{gorunen}' henüz tanımlanmamıştır",
            satir=getattr(d, "satir", None), sutun=getattr(d, "sutun", None),
            ipucu=f"'{gorunen}' tanımını kullanıldığı yerden önceye taşı.",
        )


def yan_etkili_mi(e):
    """İfadenin değerlendirilmesi program durumunu değiştirebilir mi? (kullanıcı işlevi, ekle, çıkar ...)
    Değerlendirme sırasının yorumlayıcıdaki gibi soldan sağa kalması için kod üreticisi kullanır."""
    if e is None or not isinstance(e, Dugum):
        return False
    if isinstance(e, (TuzakDugumu, OlmazsaDugumu, CYardimcisiDugumu)):
        return True
    if isinstance(e, EngelliCagriDugumu):
        return yan_etkili_mi(e.kosul) or yan_etkili_mi(e.cagri)
    if isinstance(e, (AkisCagriDugumu, ZincirCagriDugumu)):
        return True
    if isinstance(e, IslevCagrisiDugumu):
        cagri = getattr(e, "cagri_turu", None)
        if cagri in ("kullanici_islevi", "kalip_kur", "kalip_metot", "kalip_alan_cagri", "islev_degeri",
                     "yerlesik_en_buyuk_anahtar", "yerlesik_en_kucuk_anahtar"):
            return True
        ad = None
        if isinstance(e.hedef, DegiskenDugumu):
            ad = e.hedef.ad
        elif isinstance(e.hedef, NitelikErisimDugumu):
            ad = e.hedef.nitelik
        if ad is None or yerlesik_norm(ad) not in SAF_YERLESIKLER:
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


_YERLESIK_YAZIMLARI = {a: ascii_katla(turkce_kucuk(a)) for a in _YERLESIK_BASLANGIC}  # yorumlayıcının kök ortamındaki adlar
_YERLESIK_ADLARI = frozenset(_YERLESIK_YAZIMLARI.values())
# 'kullan "çizim"' kovanının üyeleri yerleşik işlevlerin kendisidir. Derlenen programda bu önekle tutulurlar: dosyadaki aynı adlı
# işlev (işlev ileri(n)) çizim.ileri'yi örtmez. Öneki iletilerden TurCikarimHatasi siler.
CIZIM_ONEKI = "__pmod_0__"
CIZIM_KOVANI = {ad: CIZIM_ONEKI + ad for k in cizim.KOVAN_ADLARI for ad in (k, ascii_katla(k))}
_YERLESIK_YAZIMLARI.update({ic: _YERLESIK_YAZIMLARI[ad] for ad, ic in CIZIM_KOVANI.items()})


def yerlesik_adlari():
    """Eğitim kipinin yerleşik ad kümesi (ASCII katlanmış)."""
    return _YERLESIK_ADLARI


def yerlesik_norm(ad):
    """Adın yerleşik tablolarındaki (ASCII katlanmış) karşılığı. Yorumlayıcının tanımadığı yazımda (YAZ, en_buyük) adın
    kendisi: hiçbir yerleşiğe eşlenmez, program yorumlayıcıdaki gibi tanımsız ad hatasıyla durur."""
    return _YERLESIK_YAZIMLARI.get(ad, ad)


def tanimsiz_ileti(ad, adaylar, cagri_mi=False, uye_ipucu=None):
    """Yorumlayıcının 'tanımlanmamış ad' iletisi ve ipucu (calisma.tanimsiz_ad_hatasi ile aynı metin)."""
    from petek.calisma import tanimsiz_ad_hatasi
    h = tanimsiz_ad_hatasi(ad, list(adaylar), cagri_mi=cagri_mi, uye_ipucu=uye_ipucu)
    return h.mesaj, h.ipucu


def ortulen_yerlesik_iletisi(ad):
    """'kullan'dan gelen işlev yerleşikle aynı adlı ve dosyası yüklenmemiş: yorumlayıcı yerleşiği çağırır, derlenmiş programda
    ise çağrı kovanın işlevine bağlıdır. Program yanlış işlevi çağırmak yerine durur ('dene' yakalamaz: "derlenmiş program")."""
    return (f"'{ad}' işlevini getiren kovan yüklenmedi: yorumlayıcı burada yerleşik '{ad}' işlevini çağırır, derlenmiş program çağıramaz.",
            "Kovanı takma adla yükle (kullan \"kovan\" k olarak) ya da programı yorumlayıcıda çalıştır: petek program.bal")


def sira_serbest_mi(e):
    """Değerlendirme sırası hiç fark etmez mi? (sabit, denetimsiz değişken okuması ya da bunlardan liste)
    Öteki ifadeler çalışma anında durabilir (taşma, sınır dışı sıra, sıfıra bölme ...): iki ya da daha çok
    böyle işlenen yorumlayıcıdaki gibi soldan sağa değerlendirilmeli ki önce soldaki hata görünsün."""
    if getattr(e, "kesin_tuzak", None) is not None:
        return False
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
    üretiminde o dene'nin çerçevesindeki ileti). 'süresince k' bloğunda değer kaynaktır. '_' önekli öznitelik: genel
    yürüyücüler onu ayrıca gezmez."""
    a = getattr(d, "_yakala_atamasi", None)
    if a is None:
        if isinstance(d, SuresinceBlokDugumu):
            deger = d.kaynak
        else:
            deger = MetinDugumu("", satir=d.satir, sutun=d.sutun)
            deger.yakala_iletisi = True
        a = AtamaDugumu(DegiskenDugumu(d.hata_degiskeni, satir=d.satir, sutun=d.sutun), deger, "=", satir=d.satir, sutun=d.sutun)
        d._yakala_atamasi = a
    return a


def yakala_degiskenlerini_yerellestir(kok, gorunen_adlar, sayac=None):
    """'yakala h' hata değişkeni bloğuna yereldir (yorumlayici.YakalaOrtami): dıştaki aynı adlı değişkene (sabit de
    olsa) dokunmaz, bloktan sonra görünmez. Derleme hattında (yerinde, indirgemeden önce) her yakala bloğunun hata
    değişkeni ve bloktaki kullanımları benzersiz bir iç ada ($yN_h) çevrilir: tür çıkarımı, kesin atama analizi ve
    kod üretimi onu ayrı bir değişken görür. Her dosyada 'kullan' genişletmesinden önce çalışır (sayac: dosyaların
    ortak sayacı): hata değişkeni dosyanın kendi adlarından sayılmaz, 'm.öğe' ile dışarıdan da görünmez.
    gorunen_adlar (degisken_gorunen_adlari) iletilerde asıl adı verir; '$' önekli ad öneri listelerine girmez (blok
    içinde _da_yakala_adlari ile eklenir). Yorumlayıcıda bloğun her çalışmasının kendi değişkeni vardır, kısa işlev onu
    yakalar: döngüde olmayan blokta değişken tektir; işlevin içindeki döngüde değişken her girişte yeni kutuya alınır
    (taze_kutu notu). Açık ret (TurCikarimHatasi): dosya düzeyindeki döngüde bloktaki kısa işlev, her yerde iç işlev ya
    da kalıp hata değişkenine erişirse ve blokta hata değişkeniyle aynı adla yeni bildirim yapılırsa.
    esle: bu düzeydeki etkin hata adları (ad -> iç ad); dis: dış düzeydekiler (erişim reddedilir)."""
    from petek.calisma import _dugum_alanlari, ortaklik_koku
    sayac = [0] if sayac is None else sayac

    suresinceler = set()  # 'süresince' bloğunun değişkeni olan adlar (iletiler için; ötekiler 'yakala')
    yer = [False, 0]      # işlevin içinde mi, o düzeyde kaç döngünün içinde
    dongudekiler = set()  # dosya düzeyindeki döngüde bağlanan iç adlar: kısa işlev yakalayamaz

    def gorunen(ad):
        return gorunen_adlar.get(ad, ad)

    def blok(ad):
        """İletiler için: (bloğun başlığı, değişkenin türü, sakladığı şey)."""
        return (f"'süresince {gorunen(ad)}'", "blok", "değeri") if ad in suresinceler else (f"'yakala {gorunen(ad)}'", "hata", "iletiyi")

    def ret_erisim(d, ad):
        baslik, degisken, saklanan = blok(ad)
        ipucu = (f"Yorumlayıcıda bu işlev bloğun o çalışmasındaki {saklanan} saklar; " + (
            "döngüyü bir işlevin içine yazarsan derlenir." if dongudekiler else "yorumlayıcıda çalıştırabilirsin: petek program.bal"))
        raise TurCikarimHatasi(
            f"{baslik} bloğunda tanımlanan bir iç işlev ya da kısa işlev {degisken} değişkenini kullanıyor "
            f"(derlemede desteklenmiyor)", satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0), ipucu=ipucu,
        )

    def bildirim(d, ad, esle, dis, tur):
        if ad and (ad in esle or ad in dis):
            baslik, degisken, _saklanan = blok(ad)
            raise TurCikarimHatasi(
                f"{baslik} bloğunda {degisken} değişkeniyle aynı adlı yeni bir {tur} bildiriliyor (derlemede desteklenmiyor)",
                satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0),
                ipucu="Bu bildirime başka bir ad ver.",
            )

    def ad_kullanimi(d, ad, esle, dis):
        """Yeniden yazılamayan ad kullanımı (UFCS metot adı, '_daş' kökü): yalnız hata değişkeniyse reddedilir."""
        if ad in esle or ad in dis:
            baslik, degisken, _saklanan = blok(ad)
            raise TurCikarimHatasi(
                f"{baslik} bloğunda '{gorunen(ad)}' adı işlev olarak kullanılıyor (derlemede desteklenmiyor)",
                satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0),
                ipucu=f"{'Blok' if degisken == 'blok' else 'Hata'} değişkenine başka bir ad ver.",
            )

    def disari(esle, dis, bagli=()):
        """İç işleve/kısa işleve geçerken: bu düzeyin hata adları da dış olur; iç işlevin kendi adları gölgeler."""
        return (frozenset(dis) | frozenset(esle)) - frozenset(bagli)

    def daralt(esle, dis, *adlar):
        return {k: v for k, v in esle.items() if k not in adlar}, frozenset(dis) - set(adlar)

    def gez(x, esle, dis):
        if isinstance(x, (IslevTanimDugumu, KalipTanimDugumu, IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu)):
            eski = list(yer)
            yer[:] = [True, 0] if isinstance(x, (IslevTanimDugumu, KalipTanimDugumu)) else [yer[0], yer[1] + 1]
            try:
                gez_ic(x, esle, dis)
            finally:
                yer[:] = eski
        else:
            gez_ic(x, esle, dis)

    def gez_ic(x, esle, dis):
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
                (suresinceler.add if isinstance(x, SuresinceBlokDugumu) else suresinceler.discard)(ad)
                sayac[0] += 1
                ic_ad = f"$y{sayac[0]}_{ad}"
                gorunen_adlar[ic_ad] = gorunen(ad)
                x.hata_degiskeni = ic_ad
                if yer[1]:
                    x.taze_kutu = True
                    if not yer[0]:
                        dongudekiler.add(ic_ad)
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
        elif isinstance(x, KullanDugumu):
            ad = x.takma_ad
            if not ad and isinstance(x.hedef, MetinDugumu):
                ad = os.path.splitext(os.path.basename(str(x.hedef.deger).strip()))[0]
            bildirim(x, ad, esle, dis, "modül adı")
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
            i_esle = {k: v for k, v in esle.items() if v not in dongudekiler}
            i_dis = disari([k for k in esle if k not in i_esle], dis)
            gez(getattr(x, "varsayilanlar", None), i_esle, i_dis)
            gez(x.govde, *daralt(i_esle, i_dis, *x.parametreler))
            return
        elif isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            gez(x.koleksiyon, esle, dis)
            i_esle, i_dis = daralt(esle, dis, *x.degiskenler)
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


def islev_yerellerini_ayir(kok, gorunen_adlar, atanan_adlar):
    """Yorumlayıcıda işlev içindeki atama, o anda aynı adlı bir küresel varsa onu değiştirir, yoksa yerel oluşturur. Ana
    programda işlevin son çağrısından sonra bağlanan bir ad ('göster(adlar)' ... 'her ad içinde sayılar') o işlev
    çalışırken hiç yoktur: işlevin aynı adlı değişkeni kesin yereldir. Derleme hattında (yerinde, 'kullan'
    genişletmesinden sonra, döngü değişkenleri ayrılmadan önce) böyle adlar işlevde benzersiz bir iç ada ($iN_x) çevrilir:
    türleri küreselinkinden bağımsız olur. Öteki adların hedefini çalışma anı belirler (TurCikarici.kosullu_yereller).
    atanan_adlar: TurCikarici._atanan_adlari_topla. Döndürür: oluşturulan iç adlar."""
    if not isinstance(kok, ProgramDugumu):
        return set()

    def gez(x, ziyaret):
        """Her düğümde ziyaret(düğüm) çağrılır; doğru dönerse altına inilmez."""
        if isinstance(x, Dugum):
            if not ziyaret(x):
                for alan in _dugum_alanlari(type(x)):
                    val = getattr(x, alan, None)
                    if isinstance(val, (Dugum, list, tuple, dict)):
                        gez(val, ziyaret)
        elif isinstance(x, (list, tuple)):
            for y in x:
                if isinstance(y, (Dugum, list, tuple, dict)):
                    gez(y, ziyaret)
        elif isinstance(x, dict):
            for y in x.values():
                if isinstance(y, (Dugum, list, tuple, dict)):
                    gez(y, ziyaret)

    ust, islevler = [], []   # islevler: (işlev ya da metot, onu çalıştıran çağrıların adları)
    govdeler = {}     # işlev, metot ya da kalıp adı -> o adla çağrılınca çalışan düğümler
    for d in kok.deyimler:
        if isinstance(d, IslevTanimDugumu):
            islevler.append((d, (d.ad,)))
            govdeler.setdefault(d.ad, []).extend((d.varsayilanlar, d.govde))
        elif isinstance(d, KalipTanimDugumu):
            govdeler.setdefault(d.ad, []).append(d.alanlar)
            for metot in d.metotlar or ():
                islevler.append((metot, (metot.ad, d.ad) if metot.ad in KURUCU_ADLARI else (metot.ad,)))
                govdeler.setdefault(metot.ad, []).extend((metot.varsayilanlar, metot.govde))
                if metot.ad in KURUCU_ADLARI:
                    govdeler[d.ad].extend((metot.varsayilanlar, metot.govde))
        elif not isinstance(d, OrneklerDugumu):
            ust.append(d)

    ust_adlar = atanan_adlar(ust)
    islev_adaylari = []
    for fn, cagri_adlari in islevler:
        if getattr(fn, "modul_id", 0):
            continue
        adaylar = (atanan_adlar(fn.govde) - atanan_adlar(fn.govde, yalniz_bildirim=True)
                   - set(fn.parametreler or ()) - {"bu", "kendisi"} - set(getattr(fn, "yakalama", ()))) & ust_adlar
        if adaylar:
            islev_adaylari.append((fn, cagri_adlari, adaylar))
    if not islev_adaylari:
        return set()

    deger_olanlar = set()  # değer olarak anılan ya da bir kısa işlevin içinden çağrılan adlar: sonra her yerden çalışabilir
    parca_onbellek = {}    # id(parça) -> (adlar, deger_olanlar); kurucu gövdeleri iki kez gezilmez

    def cagrilanlar(x, kisa_islevde=False):
        """x çalışırken doğrudan çağrılan adlar (deger_olanlar'ı da toplar)."""
        if not kisa_islevde and isinstance(x, (list, dict)):
            anahtar = id(x)
            hazir = parca_onbellek.get(anahtar)
            if hazir is not None:
                deger_olanlar.update(hazir[1])
                return hazir[0]
        adlar = set()
        yerel_degerler = set()

        def ziyaret(n):
            if isinstance(n, IslevCagrisiDugumu) and isinstance(n.hedef, (DegiskenDugumu, NitelikErisimDugumu)):
                duz = isinstance(n.hedef, DegiskenDugumu)
                ad = n.hedef.ad if duz else n.hedef.nitelik
                (yerel_degerler if kisa_islevde else adlar).update((ad, ortaklik_koku(ad)))
                gez((None if duz else n.hedef.hedef, n.argumanlar), ziyaret)
                return True
            if isinstance(n, KisaIslevDugumu):
                yerel_degerler.update(cagrilanlar([n.govde, n.varsayilanlar] if n.varsayilanlar else n.govde, True))
                return True
            if isinstance(n, (DegiskenDugumu, NitelikErisimDugumu)):
                yerel_degerler.add(n.ad if isinstance(n, DegiskenDugumu) else n.nitelik)
            elif isinstance(n, (ZincirCagriDugumu, AriGorevDugumu)):
                adlar.add("işlev değeri")
            elif isinstance(n, SuresinceBlokDugumu):
                adlar.update(BIRAKMA_ADLARI)
            return False

        gez(x, ziyaret)
        deger_olanlar.update(yerel_degerler)
        if not kisa_islevde and isinstance(x, (list, dict)):
            parca_onbellek[id(x)] = (adlar, yerel_degerler)
        return adlar

    cizge = {}
    for ad, parcalar in govdeler.items():
        birlesik = set()
        for parca in parcalar:
            if parca:
                birlesik.update(cagrilanlar(parca))
        cizge[ad] = birlesik
    ust_cagrilari = [cagrilanlar(d) for d in ust]
    # Adıyla hiç çağrılmayan işlev (ör. yıkıcı metot) da her yerden çalışabilir sayılır
    deger_olanlar |= set(govdeler) - set().union(*cizge.values(), *ust_cagrilari)
    son_cagri = {}         # işlev ya da metot adı -> onu çalıştırabilen son üst düzey deyimin sırası
    for sira, adlar in enumerate(ust_cagrilari):
        # Kod çalıştırmayan yerleşikler dışında her çağrı bir işlev değerini de çalıştırabilir
        if any(ad and (ad in govdeler or ad in ISLEV_CAGIRAN_YERLESIKLER or not callable(_YERLESIK_BASLANGIC.get(ad))) for ad in adlar):
            adlar = adlar | deger_olanlar
        bekleyen, gorulen = list(adlar), set()
        while bekleyen:
            ad = bekleyen.pop()
            if ad in govdeler and ad not in gorulen:
                gorulen.add(ad)
                son_cagri[ad] = sira
                bekleyen.extend(cizge[ad])
    sayac = 0
    ayrilan = set()
    for fn, cagri_adlari, adaylar in islev_adaylari:
        son = max(son_cagri.get(ad, -1) for ad in cagri_adlari)
        # Son çağrıyı içeren düz atama hedefini çağrı bitince bağlar; döngü ya da 'eğer'in gövdesindekiler daha önce bağlı olabilir
        duz_atama = son >= 0 and (isinstance(ust[son], (AtamaDugumu, DegiskenTanimDugumu)) or (
            isinstance(ust[son], CokluAtamaDugumu) and all(isinstance(h, DegiskenDugumu) for h in ust[son].hedefler)))
        adaylar -= atanan_adlar(ust[:son if duz_atama else son + 1])
        for ad in sorted(adaylar):
            dugumler, engel = [], []

            def ziyaret(x, ad=ad, dugumler=dugumler, engel=engel):
                if isinstance(x, DegiskenDugumu):
                    if x.ad == ad:
                        dugumler.append((x, "ad"))
                    elif ortaklik_koku(x.ad) == ad:
                        engel.append(x)
                elif isinstance(x, (HerDugumu, IcinDugumu, ListeUreticiDugumu, SozlukUreticiDugumu)):
                    dugumler.extend((x, alan) for alan in ("degisken_adi", "degisken_adi2") if getattr(x, alan, None) == ad)
                elif isinstance(x, IslevCagrisiDugumu) and isinstance(x.hedef, NitelikErisimDugumu):
                    if ad in (x.hedef.nitelik, ortaklik_koku(x.hedef.nitelik)):
                        engel.append(x)
                elif isinstance(x, KisaIslevDugumu):
                    if ad in x.parametreler:
                        engel.append(x)
                elif isinstance(x, OlmazsaDugumu):
                    if x.hata_adi == ad:
                        engel.append(x)
                elif isinstance(x, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                    engel.append(x)

            gez(fn.govde, ziyaret)
            if engel:
                continue  # yeniden adlandırılamayan bir kullanım var
            sayac += 1
            ic_ad = f"$i{sayac}_{ad}"
            gorunen_adlar[ic_ad] = gorunen_adlar.get(ad, ad)
            for x, alan in dugumler:
                setattr(x, alan, ic_ad)
            ayrilan.add(ic_ad)
    return ayrilan


def dongu_degiskenlerini_ayir(kok, gorunen_adlar, kullan_adlari=None):
    """Yorumlayıcıda döngü değişkeni sıradan bir değişkendir (işlevde yerel, ana programda küresel; döngüden sonra da
    durur); tür çıkarımı ise değişken başına tek tür tutar. Aynı adı farklı türlerle bağlayan döngüler ('her x içinde
    adlar' ... 'her x içinde sayılar') bu yüzden derlenemiyordu. Derleme hattında (yerinde, yakala yerelleştirmesinden
    sonra) bir birimde (ana program, işlev ya da metot) aynı adı bağlayan en az iki döngü varsa ve ad yalnız bu
    döngülerin gövdelerinde kullanılıyorsa her döngünün değişkeni ve gövdesindeki kullanımları benzersiz bir iç ada
    ($dN_x) çevrilir: gözlenebilir davranış aynıdır, türler ayrışır. Ad şu durumlarda olduğu gibi kalır (eski davranış):
    döngü gövdeleri dışında geçiyor (döngü kaynağı ve sınırları dahil), aynı adı bağlayan döngüler iç içe, başka
    bildirimi var (değişken/sabit, parametre, süresince, kullan), bir iç işlev, kısa işlev ya da kalıp onu anıyor, UFCS
    metot adı ya da ortaklık ('_daş') kökü, yerleşik sabit, üst düzey işlev/kalıp adı ya da 'kullan' ile o modüle gelen ad
    (kullan_adlari: mod_id -> adlar). İşlevdeki ad ayrıca kendi modülünün (ana programın) üst düzeyinde geçmemeli (yoksa
    küreseli değiştirebilir); ana programdaki ad ana programın hiçbir işlevinde, metodunda, kısa işlevinde, kalıbında ya
    da varsayılan değerinde geçmemeli (çağrılan işlev küreseli değiştirip okuyabilir). 'kullan' ile yüklenen dosyanın
    üst düzeyi de ana program gibi bir birimdir: adları öneklidir, yerleşik ve UFCS adlarıyla asıl adları karşılaştırılır.
    'her (x, y) içinde l' döngüsünün gövde başında çözülen adları da döngü değişkenidir. Küme kurucu değişkeni ve
    'olmazsa h =>' adı kendi kapsamında gölgeler. gorunen_adlar iletilerde asıl adı verir.
    Döndürür: oluşturulan iç adlar."""
    from petek.calisma import _dugum_alanlari, ortaklik_koku
    if not isinstance(kok, ProgramDugumu):
        return set()
    kullan_adlari = kullan_adlari or {}

    class Birim:
        def __init__(self, mod_id, parametreler=()):
            self.mod_id = mod_id
            self.parametreler = set(parametreler)
            self.donguler = {}      # ad -> [(döngü, alan ya da çözülen adda None)]
            self.kullanimlar = {}   # (id(döngü), ad) -> o döngünün değişkenini anan DegiskenDugumu'lar
            self.adlar = set()      # birimde geçen adlar (gölgelenen kullanımlar hariç)
            self.disarida = set()   # bir döngü gövdesine bağlanamayan kullanımlar
            self.yasak = set()      # ayrılamayan adlar

    ust = Birim(0)
    islevler = []
    moduller = []                # 'kullan' ile yüklenen dosyaların üst düzeyleri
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
        # İç işlevle ortak değişkenler (ic_islev.py) iki işlevde de aynı adı taşır
        birim.yasak.update(getattr(fn, "yakalama", ()))
        birim.yasak.update(getattr(fn, "ic_yakalanan", ()))
        ic = ic_adlar.setdefault(mod_id, set())
        ic.update(tum_adlar(fn.varsayilanlar, set()))
        gez(fn.govde, birim, {}, frozenset())
        ic.update(birim.adlar | birim.yasak | birim.parametreler)
        islevler.append(birim)

    def cozulen_adlar(dongu):
        """'her (x, y) içinde l': gövdenin başındaki 'x, y = gizli öğe' atamasının adları."""
        ilk = dongu.govde[0] if dongu.govde else None
        if not isinstance(ilk, CokluAtamaDugumu) or len(ilk.degerler) != 1 or not isinstance(ilk.degerler[0], DegiskenDugumu):
            return []
        oge = ilk.degerler[0].ad
        return [h.ad for h in ilk.hedefler] if gizli_ad_mi(gorunen_adlar.get(oge, oge)) else []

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
                baglar = [("degisken_adi", x.degisken_adi), ("degisken_adi2", x.degisken_adi2)]
                baglar += [(None, ad) for ad in cozulen_adlar(x)]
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
            ic_golge = golge | set(x.degiskenler)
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
            mb = Birim(x.mod_id)
            gez(x.govde, mb, {}, frozenset())
            ust_adlar.setdefault(x.mod_id, set()).update(mb.adlar | mb.yasak)
            moduller.append(mb)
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
        if isinstance(x, DeneDugumu):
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
        asil = gorunen_adlar.get(ad, ad)
        return (len(birim.donguler[ad]) >= 2 and ad not in birim.disarida and birim.yasak.isdisjoint((ad, asil))
                and ad not in birim.parametreler and ad not in tanim_adlari
                and asil not in kullan_adlari.get(birim.mod_id, ()) and asil not in _YERLESIK_SABITLER
                and ad not in ("bu", "kendisi"))

    sayac = [0]
    ayrilan = set()

    def ayir(birim, ad):
        for dongu, alan in birim.donguler[ad]:
            sayac[0] += 1
            ic_ad = f"$d{sayac[0]}_{ad}"
            gorunen_adlar[ic_ad] = gorunen_adlar.get(ad, ad)
            if alan:
                setattr(dongu, alan, ic_ad)
            for d in birim.kullanimlar.get((id(dongu), ad), ()):
                d.ad = ic_ad
            ayrilan.add(ic_ad)

    for birim in islevler:
        for ad in sorted(birim.donguler):
            if ad not in ust_adlar.get(birim.mod_id, ()) and ayrilabilir(birim, ad):
                ayir(birim, ad)
    for birim in [ust] + moduller:
        ic = ic_adlar.get(birim.mod_id, set())
        for ad in sorted(birim.donguler):
            if ic.isdisjoint((ad, gorunen_adlar.get(ad, ad))) and ayrilabilir(birim, ad):
                ayir(birim, ad)
    return ayrilan


def _dugumleri_gez(x):
    """Ağaçtaki bütün düğümler (üretici)."""
    from petek.calisma import _dugum_alanlari
    yigin = [x]
    while yigin:
        x = yigin.pop()
        if isinstance(x, dict):
            yigin.extend(x.values())
        elif isinstance(x, (list, tuple)):
            yigin.extend(x)
        elif isinstance(x, Dugum):
            yield x
            yigin.extend(getattr(x, alan, None) for alan in _dugum_alanlari(type(x)))


def _cikis_iceriyor(x):
    from petek.calisma import _dugum_alanlari
    if isinstance(x, (list, tuple)):
        return any(_cikis_iceriyor(y) for y in x)
    if not isinstance(x, Dugum) or isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
        return False
    if isinstance(x, (DondurDugumu, KirDugumu, DevamDugumu, OlmazsaDugumu)):
        return True
    if isinstance(x, IslevCagrisiDugumu) and isinstance(x.hedef, DegiskenDugumu) and (
            x.hedef.ad == IC_SOZLESME or yerlesik_norm(x.hedef.ad) in ("cikis", "hata_firlat")):
        return True
    return any(_cikis_iceriyor(getattr(x, alan, None)) for alan in _dugum_alanlari(type(x)))


def _baglama_sayilari(kok):
    """Ağaçta her adın kaç yerde bağlandığı: atama, bildirim, döngü/kurucu değişkeni, parametre, hata değişkeni."""
    from petek.calisma import _dugum_alanlari
    sayilar = {}

    def say(*adlar):
        for ad in adlar:
            if isinstance(ad, str):
                sayilar[ad] = sayilar.get(ad, 0) + 1

    def gez(x):
        if isinstance(x, dict):
            x = list(x.values())
        if isinstance(x, (list, tuple)):
            for y in x:
                gez(y)
        elif isinstance(x, Dugum):
            if isinstance(x, AtamaDugumu) and isinstance(x.hedef, DegiskenDugumu):
                say(x.hedef.ad)
            elif isinstance(x, DegiskenTanimDugumu):
                say(x.ad)
            elif isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
                say(*x.parametreler)
            for alan in ("degisken_adi", "degisken_adi2", "hata_degiskeni", "hata_adi"):
                say(getattr(x, alan, None))
            say(*(getattr(x, "degiskenler", None) or ()))
            for alan in _dugum_alanlari(type(x)):
                gez(getattr(x, alan, None))

    gez(kok)
    return sayilar


def _not_oku(notlar, dugum, alan):
    """Düğümün kod üretim notu; notlar None ise (ana program) düğümün kendisinden."""
    return getattr(dugum, alan, None) if notlar is None else notlar.get(dugum, {}).get(alan)


def dal_secimi(dallar, varsayilan, sonuc_al):
    """'eğer' zincirinin çalışabilecek dalları: ([(koşul, gövde, sonuç)], varsayılan gövde ya da None).
    sonuc_al(koşul): koşulun derleme anında bilinen sonucu (True/False) ya da None. Koşulu hep yanlış olan dalın gövdesi
    None olur (koşulu yine hesaplanır); hep doğru olan dal zinciri kapatır, sonrakiler ve varsayılan atılır."""
    secilen = []
    for kosul, govde in dallar:
        sonuc = sonuc_al(kosul)
        secilen.append((kosul, None if sonuc is False else govde, sonuc))
        if sonuc is True:
            return secilen, None
    return secilen, varsayilan


def _deyim_dallari(d):
    """EgerDugumu/SecimDugumu'nun (koşul ya da durum, gövde) dalları ve varsayılan gövdesi."""
    if isinstance(d, EgerDugumu):
        return [(d.kosul, d.govde), *(d.degilse_egerler or ())], d.degilse_govde
    return list(d.durumlar or ()), d.varsayilan


def _kesin_cikar_mi(deyimler, notlar=None, atlama=False, statik=True):
    """Bir deyim listesi her yoldan kesinlikle 'döndür', 'hata_fırlat', hiç dönmeyen işlev ya da kırmasız sonsuz döngüyle çıkar mı?
    atlama: 'kır' ve 'devam' da çıkış sayılır. statik=False: türden bilinen koşullar (statik_kosul) göz ardı edilir."""
    def cikar(liste):
        return _kesin_cikar_mi(liste, notlar, atlama, statik)

    def sonuc_al(kosul):
        return _not_oku(notlar, kosul, "statik_kosul") if statik else None

    for d in deyimler or ():
        if isinstance(d, DondurDugumu) or (atlama and isinstance(d, (KirDugumu, DevamDugumu))):
            return True
        if isinstance(d, IfadeDeyimiDugumu) and isinstance(d.ifade, IslevCagrisiDugumu) and (
                _not_oku(notlar, d.ifade, "cagri_turu") in ("yerlesik_hata_firlat", "yerlesik_cikis", "ic_sozlesme")
                or _not_oku(notlar, d.ifade, "hic_donmez")):
            return True
        if isinstance(d, (EgerDugumu, SecimDugumu)):
            dallar, varsayilan = dal_secimi(*_deyim_dallari(d), sonuc_al)
            if (dallar and dallar[-1][2] is True or cikar(varsayilan)) and all(g is None or cikar(g) for _k, g, _s in dallar):
                return True
        elif isinstance(d, SurekliTekrarlaDugumu):
            if not _kendi_kir_var_mi(d.govde, sonuc_al):
                return True
        elif isinstance(d, DeneDugumu):
            # Hata dene gövdesinin her noktasında yakala'ya geçirebilir: ikisi de kesin dönmeli. 'süresince' bloğu hep çalışır
            if cikar(d.yakala_govde) and (isinstance(d, SuresinceBlokDugumu) or cikar(d.dene_govde)):
                return True
    return False


def _kendi_kir_var_mi(deyimler, sonuc_al):
    """İç döngülere girmeden bu blokta (çalışabilecek dallarda) 'kır' var mı?"""
    for d in deyimler or ():
        if isinstance(d, KirDugumu):
            return True
        if isinstance(d, (EgerDugumu, SecimDugumu)):
            dallar, varsayilan = dal_secimi(*_deyim_dallari(d), sonuc_al)
            if any(_kendi_kir_var_mi(g, sonuc_al) for _k, g, _s in dallar) or _kendi_kir_var_mi(varsayilan, sonuc_al):
                return True
        elif isinstance(d, DeneDugumu):
            if _kendi_kir_var_mi(d.dene_govde, sonuc_al) or _kendi_kir_var_mi(d.yakala_govde, sonuc_al):
                return True
    return False


# -----------------------------------------------------------------------------
# Monomorfik İşlev Örneği
# -----------------------------------------------------------------------------

class _YakalananTablo(dict):
    """İç işlevin yerel tablosu: yakalanan adlar dıştaki işlevin tablosunda okunup yazılır; gezinme (items, values) yalnız
    işlevin kendi yerellerini verir."""
    def __init__(self, yakalama, ust):
        super().__init__()
        self.yakalama, self.ust = yakalama, ust

    def __contains__(self, ad):
        return ad in self.ust if ad in self.yakalama else super().__contains__(ad)

    def __getitem__(self, ad):
        return self.ust[ad] if ad in self.yakalama else super().__getitem__(ad)

    def get(self, ad, varsayilan=None):
        return self.ust.get(ad, varsayilan) if ad in self.yakalama else super().get(ad, varsayilan)

    def __setitem__(self, ad, deger):
        if ad in self.yakalama:
            self.ust[ad] = deger
        else:
            super().__setitem__(ad, deger)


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
        self.hic_donmez = False  # her çağrısı 'hata_fırlat' ya da 'çıkış' ile biten işlev
        # Eğitim kapsam kuralı: işlev içinde 'değişken' ile bildirilmemiş, parametre olmayan
        # ve modül düzeyinde de bulunan bir ada atama, küresel değişkeni günceller.
        self.yerel_bildirimler = set()
        self.kuresel_adlar = set()
        self.kutulu_yereller = set()  # iç => kapanışları tarafından yakalanan yereller
        self.ust_ornek = None  # iç işlevde (ic_islev.py) içinde tanımlandığı işlevin örneği

    def ust_ornege_bagla(self, ust_ornek):
        """İç işlev örneği: yakaladığı değişkenlerin türü ve kutusu dıştaki örneğindir."""
        self.ust_ornek = ust_ornek
        yakalama = frozenset(self.orijinal_dugum.yakalama)
        self.kutulu_yereller |= yakalama
        self.yerel_turler = _YakalananTablo(yakalama, ust_ornek.yerel_turler)
        self.yerel_satirlar = _YakalananTablo(yakalama, ust_ornek.yerel_satirlar)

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
        self.reddedildi = False  # _yerlesik_bicimini_coz

    @property
    def imza(self):
        return IslevTur(self.imza_hucresi.kok())


# -----------------------------------------------------------------------------
# Tür Çıkarıcı Analiz Motoru
# -----------------------------------------------------------------------------

class TurCikarici:
    AZAMI_TUR = 40

    def __init__(self, ast, kaynak_kod="", dosya_adi="<kod>", sozlesmesiz=False, bilinmeyen_bekler=False, kayit_deger=False):
        self.ast = ast
        self.kaynak_kod = kaynak_kod
        self.dosya_adi = dosya_adi
        self.sozlesmesiz = sozlesmesiz  # '--sözleşmesiz': 'olmalı' deyimleri koddan çıkarılır

        # Çok dosyalı modül sistemi (Aşama 3.5)
        ana_kod_norm = unicodedata.normalize("NFC", kaynak_kod) if kaynak_kod else ""
        self.kaynak_dosyalari = [(dosya_adi, ana_kod_norm.splitlines() if ana_kod_norm else [])]
        self._kaynak_indeks = {(dosya_adi, ana_kod_norm): 0}
        self.modul_sayac = 0
        self.bag_sayac = 0
        self.yuklenen_dosyalar = {}         # kanonik_yol -> ModulBilgisi (her dosya program başına tek örnek)
        self.modul_bloklari = {}            # mod_id -> ModulBlokDugumu
        self.ic_modul_sembolleri = set()
        self.modul_adlari_haritasi = {}     # mod_id -> o modüldeki üst düzey değişken adları (+ erişilen modül değişkenleri)
        self.modul_ufcs_haritasi = {}       # mod_id -> {orijinal_ad: gercek_ad}
        self.modul_aday_gorunen = {}        # mod_id -> öneri adayları (görünen adlar)
        self.degisken_gorunen_adlari = {}   # ic_ad -> görünen ad (hata/sabit iletileri için)
        self.dongu_ic_adlari = set()        # ayrılan işlev ve döngü değişkenleri ($iN_x, $dN_x): önerilerde görünen adla yer alır
        self.ic_islev_sayaci = [0]          # iç işlevlerin üst düzey adları ($icN_ad), dosyalar arasında benzersiz
        self.yakala_sayaci = [0]            # 'yakala h' değişkenlerinin iç adları ($yN_h) dosyalar arasında da benzersiz
        self.suresince_sayaci = [0]         # 'süresince' bloklarının kaynakları ($rN)
        self.modul_kullan_adlari = {}       # mod_id -> 'kullan' ile o modüle (ana programa) gelen modül ve öğe adları
        self.modul_hazir_bayraklari = {}    # bag_id -> "__pmod_b_N__hazir" (koşullu/geç bağlananlar)
        self.modul_ad_kosullari = {}        # mod_id -> {'kullan'dan gelen ad: çalışmış olması gereken bag_id'ler}
        self.modul_guvenli_kureseller = {}  # mod_id -> o modülün ilk çağrısından önce kesin atanmış küreselleri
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
        # "kesir", "kume", "islev", "sinif" (kalıbın kendisi), "kalip", "anahtar" (metin olmayan sözlük anahtarı), "bicim" (başka
        # argümanlarla da çağrılabilen yerleşik)
        self.deger_etiketleri = set()
        self.deger_cagri_bicimleri = set()  # çalışma anı işlevlerine yapılan çağrılar: (konumlu sayısı, adlı argümanların adları)
        self.yerlesik_bicimleri = {}  # (yerleşik, verilen parametrelerin sıraları) -> kısa işlev (_yerlesik_bicimlerini_analiz_et)
        self.metot_tanimlari = {}  # "Kalip.metot" -> (KalipBilgisi, IslevTanimDugumu, bool kurucu_mu)
        self.kullanilan_kaliplar = set()
        self.bagli_metot_referanslari = {}  # (kalip_ad, metot_ad, imza_etiketi) -> (KalipBilgisi, fn, ornek, IslevTur)
        self.aktif_islev_ornegi = None

        # Kısa işlevler (=>) ve birinci sınıf işlev değerleri
        self.islev_hucreleri = {}        # (baglam_anahtar, dugum) -> IslevImzaHucresi
        self.kisa_ornekleri = {}         # (baglam_anahtar, dugum) -> KisaIslevOrnegi
        self._yerlesik_sarmallari = {}   # id(ad düğümü) -> (ad düğümü, sarmalayan kısa işlev) (_yerlesik_deger_turu)
        self._baglanan_ad_kumeleri = {}
        self.kullanilan_kisa_ornekleri = set()
        self.kisa_sayac = 0
        self.aktif_kisa_ornegi = None
        self.kutulu_kumeler = set()      # yakalanan döngü değişkenli ListeUreticiDugumu'ları
        self.adli_islev_referanslari = {}  # (fn.ad, imza_etiketi) -> (fn, ornek, IslevTur)
        # Aşama 3.2b: çağrılarda hesaplanan varsayılan parametre ifadeleri (id -> düğüm; küresel bağlamda tiplenir)
        self.kullanilan_varsayilanlar = {}
        self.kullanilan_kisa_varsayilanlar = set()  # hesaplanabilen '=>' varsayılanları (id)
        self._sahip_nolari = {}             # iç işlevi olan işlev örneğinin anahtarı -> sıra (iç işlevin örnek anahtarında)
        self._islev_sarmallari = {}         # id(düğüm) -> (düğüm, varsayılanlı işlevin değer sarmalı)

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
        self.statik_kosul_var = False  # türden bilinen koşul bulundu mu (bkz. _statik_kosul)
        self.sabit_metinler = {}  # (işlev örneği ya da None, ad) -> tek yerde tür adıyla atanan değişkenin değeri
        self._baglama_sayilari = {}
        self.kosullu = False  # çözümlenen yer koşullu mu: belki hiç çalışmaz ya da hatası yakalanır (bkz. _kesin_tuzak)
        self.kesin_tuzak_var = False
        self._cikis_onbellegi = {}
        self.tuzak_uyarilari = {}  # kesin turda düğüm -> [ileti, bu düğümü tuzaksız çözümleyen örnek var mı]
        self.uyarisiz_dal = False  # çözümlenen dal alıcının o anki değerine bağlı: hatası satır için uyarı değildir
        self.bekleyen_kesin = None  # kesin turda bildirilmeyi bekleyen program hatası (_kesin_hatayi_beklet)
        self.acilan_belkiler = {}  # _acilan_tur'un boş olabilen türleri ve işlev türü: C tanımları üretilsin
        self._yerlesik_cagrilari = {}  # kesin turda id(çağrı) -> (ad, argüman türleri, denenebilir mi) (_kesin_yerlesik_hatasi)
        self.bilinmeyen_tam = False
        # Türü hiç belli olmayan değer yalnız hiç doldurulmayan kaptan gelir ve hesaplanırken tuzak atar. Olağan yol onu
        # tam sayar; bu yüzden derleme başarısız olursa (bilinmeyen_sayildi) ikinci deneme bilinmeyen_bekler ile yapılır:
        # böyle argümanlı çağrı örnek açmaz, işlemde öteki işlenenin türü sayılır.
        self.bilinmeyen_bekler = bilinmeyen_bekler
        self.bilinmeyen_sayildi = False
        # dosya_bilgisi, komut_çalıştır ve http_bekle sonucunun alanları bellidir (KayitSozlukTur) ve yalnız sabit anahtarla
        # okunur. Programda onunla başka bir iş yapılıyorsa ikinci deneme kayit_deger ile yapılır: sonuç olağan bir sözlüktür.
        self.kayit_deger = kayit_deger
        self.kayit_var = False
        self.degere_argumanlar = {}  # (bağlam, yerleşik çağrısı) -> çalışma anı değerine çevrilen argümanların sıraları
        self.degere_retleri = {}  # (bağlam, yerleşik çağrısı) -> argümanları çevrilmeden önceki ret
        self.denetlenecek_retler = []  # kesin çalışacak yerdekiler: denetleyici orada kesin hata buluyorsa o bildirilir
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
                elif isinstance(d, CokluAtamaDugumu):
                    # Yalnız 'kullan' genişletmesinde görülür: indirgeme sonradan tekli atamalara açar
                    if d.degisken_tanimi or not yalniz_bildirim:
                        adlar.update(h.ad for h in d.hedefler if isinstance(h, DegiskenDugumu))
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
            yeni = tur_birlestir_degerle(eski, tur, dugum=dugum)
        except TurCikarimHatasi:
            ilk = satirlar.get(ad)
            g_ad = self.degisken_gorunen_adlari.get(ad, ad)
            ilk_dosya, dosya = (getattr(s, "dosya_adi", self.dosya_adi) for s in (ilk, satir))
            if ilk and satir and (ilk != satir or ilk_dosya != dosya):
                # Son atamanın yerini bicimlendir yazar; ilkinin dosyası yalnız ondan farklıysa yazılır
                ilk_yer = f"Satır {ilk}" if ilk_dosya == dosya else f"{ilk_dosya} - Satır {ilk}"
                raise TurCikarimHatasi(f"'{g_ad}' önce {eski} ({ilk_yer}), sonra {tur} oluyor", satir=satir)
            raise TurCikarimHatasi(f"'{g_ad}' için uyumsuz türler: {eski} ve {tur}", satir=satir)
        if ad not in satirlar:
            satirlar[ad] = satir
        if eski is None or not ayni_tur(eski, yeni):
            tablo[ad] = yeni
            DEGISIM.sayi += 1

    def _degiskene_tur_ata(self, ad, tur, satir, dugum=None):
        """Değişkene tür kaydı: etkin işlevin yereline ya da (eğitim kuralıyla) küresele."""
        o = self.aktif_islev_ornegi
        if o is not None and not self._kuresel_mi(ad):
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
                DEGISIM.sayi += 1
            cur = cur.ust_ornek

    def _adli_islev_turu_al(self, fn, dugum):
        """Bir kullanıcı işlevinin (fn) değer olarak kullanıldığı yer için IslevTur döndürür."""
        if (fn.varsayilanlar or getattr(fn, "ust_islev", None) is not None or getattr(fn, "kimlik_degiskeni", None)) and dugum is not None:
            return self._islev_sarmali_turu(fn, dugum)
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        h = self.islev_hucreleri.get(anahtar)
        if h is None:
            h = IslevImzaHucresi(len(fn.parametreler))
            self.islev_hucreleri[anahtar] = h
            DEGISIM.sayi += 1
        h.kaynak_ekle(("adli", fn))
        if dugum is not None:
            self._not(dugum, "adli_islev_hedef", fn)
        return IslevTur(h)

    def _islev_sarmali_turu(self, fn, dugum):
        """Değer olarak kullanılan varsayılan değerli işlev, iç işlev ya da döngüdeki işlev (fn): '(x, n = 2) => fn(x, n)' sarmalı gibi
        çözümlenir. Varsayılanlar fn'in tanım ortamında hesaplanır; değerin görünüşü ve kimliği fn'inkidir. İç işlevin
        yakaladığı değişkenleri sarmal yakalar."""
        kayit = self._islev_sarmallari.get(id(dugum))
        if kayit is None or kayit[0] is not dugum or kayit[1].islev_degeri is not fn:
            yer = {"satir": dugum.satir, "sutun": dugum.sutun}
            adlar = [f"$a_{p}" for p in fn.parametreler]
            for a, p in zip(adlar, fn.parametreler):
                self.degisken_gorunen_adlari.setdefault(a, p)
            sarmal = KisaIslevDugumu(
                adlar, IslevCagrisiDugumu(DegiskenDugumu(fn.ad, **yer), [DegiskenDugumu(a, **yer) for a in adlar], **yer),
                varsayilanlar={f"$a_{p}": d for p, d in fn.varsayilanlar.items()}, **yer)
            sarmal.kaynak_id = getattr(dugum, "kaynak_id", 0)
            sarmal.modul_id = self.aktif_modul_id
            sarmal.islev_degeri = fn
            self._islev_sarmallari[id(dugum)] = kayit = (dugum, sarmal)
        self._not(dugum, "yerlesik_sarmal", kayit[1])
        return self._ifade_analiz_et(kayit[1])

    def _metot_sarmali_turu(self, kb, fn, dugum):
        """Değer olarak kullanılan varsayılan değerli metot (o.fn): '(o => ((x, n = 2) => o.fn(x, n)))(alıcı)' gibi
        çözümlenir. Alıcı, değer okunurken bir kez hesaplanıp geçici düğümle verilir (C üreteci)."""
        kayit = self._islev_sarmallari.get((id(dugum), kb.ad))
        if kayit is None or kayit[0] is not dugum or kayit[2] is not fn:
            yer = {"satir": dugum.satir, "sutun": dugum.sutun}
            paramlar = fn.parametreler[1:] if fn.parametreler[:1] in (["bu"], ["kendisi"]) else fn.parametreler
            for p in paramlar:
                self.degisken_gorunen_adlari.setdefault(f"$a_{p}", p)
            sarmal = KisaIslevDugumu(
                [f"$a_{p}" for p in paramlar],
                IslevCagrisiDugumu(NitelikErisimDugumu(DegiskenDugumu("$alici", **yer), fn.ad, **yer),
                                   [DegiskenDugumu(f"$a_{p}", **yer) for p in paramlar], **yer),
                varsayilanlar={f"$a_{p}": d for p, d in fn.varsayilanlar.items()}, **yer)
            sarmal.islev_degeri, sarmal.bagli_metot = fn, True
            dis = KisaIslevDugumu(["$alici"], sarmal, **yer)
            for k in (sarmal, dis):
                k.kaynak_id = getattr(dugum, "kaynak_id", 0)
                k.modul_id = self.aktif_modul_id
            cagri = IslevCagrisiDugumu(dis, [OrtaklikGeciciDugumu(**yer)], **yer)
            self._islev_sarmallari[(id(dugum), kb.ad)] = kayit = (dugum, cagri, fn)
        alici_turu = KalipTur(kb.ad, kb)
        self._not(kayit[1].argumanlar[0], "ortaklik_gecici_tur", alici_turu)
        self._not(kayit[1].argumanlar[0], "cikarilan_tur", alici_turu)
        self._not(dugum, "yerlesik_sarmal", kayit[1])
        return self._ifade_analiz_et(kayit[1])

    def _alicisiz_metotlari_kaydet(self):
        """Kalıbın adıyla okunan metotlar (Nokta.oluştur(5)): alıcısı olmayan, parametreleri yazıldığı gibi olan sıradan
        birer işlev ($mN_ad). Gövdesi metodunkinin kopyasıdır: 'bu' parametre değilse orada tanımsızdır."""
        if not self.kalip_bilgileri:
            return
        ic_islevliler = {id(d.ust_islev) for d in self.ast.deyimler if getattr(d, "ust_islev", None) is not None}
        for e in list(_dugumleri_gez(self.ast)):
            kb = self.kalip_bilgileri.get(e.hedef.ad) if isinstance(e, NitelikErisimDugumu) and isinstance(e.hedef, DegiskenDugumu) else None
            fn = kb.metotlar.get(e.nitelik) if kb is not None else None
            if fn is None or fn.ad in kb.alicisiz_metotlar or id(fn) in ic_islevliler:
                continue
            kopya = copy.deepcopy(fn)
            kopya.ad = kb.alicisiz_metotlar[fn.ad] = f"$m{len(self.islev_tanimlari) + 1}_{fn.ad}"
            kopya.gorunen_ad = fn.ad
            self.degisken_gorunen_adlari[kopya.ad] = fn.ad
            self.islev_tanimlari[kopya.ad] = kopya
            self.ic_modul_sembolleri.add(kopya.ad)
            self.ast.deyimler.insert(self.ast.deyimler.index(kb.dugum) + 1, kopya)

    def _dogrudan_kalip(self, d):
        """d (yerel değişkenin gölgelemediği) bir kalıbın adıysa o kalıp, değilse None."""
        if not isinstance(d, DegiskenDugumu) or d.ad not in self.kalip_bilgileri or not self._kuresel_gorunur_mu(d.ad) \
                or any(d.ad in kapsam for _sahip, kapsam in self.ic_kapsamlar):
            return None
        o = self.aktif_islev_ornegi if self.aktif_kisa_ornegi is None else self._dis_islev_ornegi(self.aktif_kisa_ornegi)
        return None if o is not None and d.ad in o.yerel_turler else self.kalip_bilgileri[d.ad]

    def _alicisiz_metot(self, n):
        """n (Nokta.oluştur) bir kalıbın adıyla okunan metotsa onun üst düzey işlevini okuyan düğüm, değilse None."""
        kb = self._dogrudan_kalip(n.hedef)
        if kb is None or n.nitelik not in kb.metotlar:
            return None
        ad = kb.alicisiz_metotlar.get(n.nitelik)
        if ad is None:
            raise TurCikarimHatasi(f"içinde işlev tanımlanan '{n.nitelik}' metodunu kalıbın adıyla ('{kb.gorunen_ad}.{n.nitelik}') "
                                   "kullanma derlemede desteklenmiyor", satir=n.satir)
        okuma = getattr(n, "_alicisiz_okuma", None)
        if okuma is None:
            okuma = n._alicisiz_okuma = DegiskenDugumu(ad, satir=n.satir, sutun=n.sutun)
        return okuma

    @staticmethod
    def _dolayli_metodu_reddet(alici_turu, n):
        """n (f.oluştur), f kalıbın kendisini tutan bir değer: metodu hangi kalıbınkiyse o ancak çalışırken belli olur."""
        if isinstance(alici_turu, IslevTur):
            for kb in alici_turu.hucre.kaliplar():
                if kb is not None and n.nitelik in kb.metotlar:
                    raise TurCikarimHatasi(
                        f"'{n.nitelik}' metodu kalıbın adıyla okunmadıkça derlenmiyor", satir=n.satir,
                        ipucu=f"Kalıbın adını yaz: {kb.gorunen_ad}.{n.nitelik}; ya da yorumlayıcıda çalıştır: petek program.bal")

    def _kalip_degeri_turu(self, kb, dugum):
        """Değer olarak kullanılan kalıp (f = Nokta): '(x, y) => Nokta(x, y)' sarmalı gibi çözümlenir. Kendiliğinden
        kurucuda parametreler alanlardır, verilmeyen (varsayılanı None yazılan) alan başlangıç değerinde kalır. Nesne
        kurucunun varsayılanlarından önce oluşur (C üreteci); değerin görünüşü ve kimliği kalıbındır."""
        self.kullanilan_kaliplar.add(kb.ad)
        kayit = self._islev_sarmallari.get(id(dugum))
        if kayit is None or kayit[0] is not dugum or getattr(kayit[1], "kalip_degeri", None) is not kb:
            yer, kur = {"satir": dugum.satir, "sutun": dugum.sutun}, kb.kurucu
            if kur is None:
                paramlar, varsayilanlar = list(kb.bildirilen_alan_adlari), dict.fromkeys(kb.bildirilen_alan_adlari)
            else:
                paramlar = kur.parametreler[1:] if kur.parametreler[:1] in (["bu"], ["kendisi"]) else list(kur.parametreler)
                varsayilanlar = kur.varsayilanlar
            for p in paramlar:
                self.degisken_gorunen_adlari.setdefault(f"$a_{p}", p)
            sarmal = KisaIslevDugumu(
                [f"$a_{p}" for p in paramlar],
                IslevCagrisiDugumu(DegiskenDugumu(kb.ad, **yer), [DegiskenDugumu(f"$a_{p}", **yer) for p in paramlar], **yer),
                varsayilanlar={f"$a_{p}": d for p, d in varsayilanlar.items()}, **yer)
            sarmal.kaynak_id = getattr(dugum, "kaynak_id", 0)
            sarmal.modul_id = self.aktif_modul_id
            sarmal.kalip_degeri, sarmal.islev_degeri = kb, kur
            self._islev_sarmallari[id(dugum)] = kayit = (dugum, sarmal)
        self._not(dugum, "yerlesik_sarmal", kayit[1])
        return self._ifade_analiz_et(kayit[1])

    @staticmethod
    def _kaynak_imzasi(kaynak):
        """İşlev değeri kaynağının yorumlayıcıdaki (adı, parametre adları, varsayılanlı parametreleri); yerleşikte None."""
        tur, nesne = kaynak
        if tur == "kisa":
            d = nesne.dugum
            if getattr(d, "yerlesik_degeri", None):
                return None
            kb = getattr(d, "kalip_degeri", None)
            if kb is not None:
                paramlar = [p[len("$a_"):] for p in d.parametreler]
                return kb.kurucu.ad if kb.kurucu is not None else kb.gorunen_ad, paramlar, [
                    p for p in paramlar if f"$a_{p}" in d.varsayilanlar]
            fn = getattr(d, "islev_degeri", None) or d
        else:
            fn = nesne if tur == "adli" else nesne[1]
        paramlar = list(fn.parametreler)
        bagli = tur == "bagli_metot" or tur == "kisa" and getattr(d, "bagli_metot", False)
        if bagli and paramlar and paramlar[0] in ("bu", "kendisi"):
            return None
        ad = getattr(fn, "gorunen_ad", None) or getattr(fn, "ad", "isimsiz")
        return ad, paramlar, [p for p in paramlar if p in (fn.varsayilanlar or {})]

    def _eksik_cagri(self, islev_turu, verilen):
        """İşlev değeri baştaki 'verilen' argümanla çağrılabiliyorsa (kalan parametreleri her kaynağında varsayılanlıysa)
        eksikleri not eder."""
        kok = islev_turu.hucre.kok()
        n = len(kok.param_hucreleri)
        if n == verilen:
            return True
        if n < verilen or not kok.kaynaklar:
            return False
        for kyn in kok.kaynaklar:
            imza = self._kaynak_imzasi(kyn)
            if imza is None or any(p not in imza[2] for p in imza[1][verilen:]):
                return False
        kok.eksik_ekle(range(verilen, n))
        return True

    def _islev_degeri_plani(self, dugum, islev_turu, alici_sayisi):
        """İşlev değerinin adlı, eksik ya da fazla argümanlı çağrısı: parametre başına argümanın sırası (verilmeyen: None).
        Bağlama değerin olabileceği her işlevde aynı değilse None: çalışma anında bağlanır. Hepsi aynı hatayı verirse program
        hatasıdır."""
        kok = islev_turu.hucre.kok()
        adlilar, konumsal, adli_sira = [], list(range(alici_sayisi)), []
        for i, a in enumerate(dugum.argumanlar, alici_sayisi):
            if isinstance(a, AdliArgumanDugumu):
                adlilar.append((a.ad, a.satir, a.sutun))
                adli_sira.append(i)
            else:
                konumsal.append(i)
        planlar, hatalar = [], []
        for kyn in kok.kaynaklar:
            imza = self._kaynak_imzasi(kyn)
            if imza is None:
                return None
            kb = getattr(kyn[1].dugum, "kalip_degeri", None) if kyn[0] == "kisa" else None
            baglanan, _sira, hata = statik_bagla(*imza, len(konumsal), adlilar, dugum.satir, dugum.sutun,
                                                 is_kalip=kb is not None and kb.kurucu is None)
            if hata is not None:
                hatalar.append(hata)
                continue
            plan = []
            for p in imza[1]:
                k, i = baglanan[p]
                plan.append(konumsal[i] if k == "konumsal" else adli_sira[i] if k == "adli" else None)
            planlar.append(plan)
        if hatalar and not planlar and not self.kosullu and all(h == hatalar[0] for h in hatalar):
            ileti, ipucu, satir, sutun = hatalar[0]
            raise TurCikarimHatasi(ileti, satir=satir, sutun=sutun, ipucu=ipucu, kesin=True)
        if hatalar or not planlar or any(p != planlar[0] for p in planlar):
            return None
        kok.eksik_ekle([i for i, a in enumerate(planlar[0]) if a is None])
        return planlar[0]

    def _baglanan_adlar(self):
        """Bulunulan işlevde ve işlevlerin dışında bağlanan (atanan, tanımlanan, parametre olan) adlar."""
        islev = getattr(self.aktif_islev_ornegi, "orijinal_dugum", None)
        adlar = self._baglanan_ad_kumeleri.get(id(islev))
        if adlar is None:
            adlar = self._baglanan_ad_kumeleri[id(islev)] = set(islev.parametreler or ()) if islev is not None else set()
            yigin = [self.ast] + ([islev.govde] if islev is not None else [])
            while yigin:
                x = yigin.pop()
                if isinstance(x, (list, tuple)):
                    yigin.extend(x)
                elif isinstance(x, dict):
                    yigin.extend(x.values())
                elif isinstance(x, Dugum):
                    if isinstance(x, (IslevTanimDugumu, KalipTanimDugumu, DegiskenTanimDugumu)):
                        adlar.add(x.ad)
                    if isinstance(x, (IslevTanimDugumu, KalipTanimDugumu)):
                        continue  # başka işlevin yerelleri, kalıbın alanları
                    if isinstance(x, KisaIslevDugumu):
                        adlar.update(x.parametreler or ())
                    for alan in ("degisken_adi", "degisken_adi2", "hata_degiskeni", "hata_adi", "takma_ad"):
                        a = getattr(x, alan, None)
                        if isinstance(a, str):
                            adlar.add(a)
                    if isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
                        adlar.update(x.degiskenler)
                    hedef = getattr(x, "hedef", None)
                    if isinstance(x, AtamaDugumu) and isinstance(hedef, DegiskenDugumu):
                        adlar.add(hedef.ad)
                    if isinstance(x, CokluAtamaDugumu):
                        adlar.update(getattr(h, "ad", h) for h in x.hedefler if isinstance(getattr(h, "ad", h), str))
                    yigin.extend(getattr(x, alan, None) for alan in _dugum_alanlari(type(x)))
        return adlar

    @staticmethod
    def _yerlesik_imzasi(f):
        """Yerleşiğin (f) parametrelerinin adları, zorunlu olanların sayısı (hep öndekiler) ve istenen sayıda argüman alıp
        almadığı. Parametre tablosunda olmayan (yaz, dizi, sözlük) adlı argüman almaz: adların yerinde None."""
        import inspect
        bilgi = getattr(f, "_petek_bilgi", None)
        if bilgi is not None:
            from petek.yerlesik import _VARSAYILAN_YOK
            return [p for p, _v in bilgi[1]], sum(1 for _p, v in bilgi[1] if v is _VARSAYILAN_YOK), False
        try:
            ps = list(inspect.signature(f).parameters.values())
        except (TypeError, ValueError):
            return None
        zorunlu = sum(1 for p in ps if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                      and p.default is inspect.Parameter.empty)
        return None, zorunlu, any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in ps)

    def _yerlesik_bicimlerini_analiz_et(self):
        """Çalışma anı değeri olan yerleşik (komutlar = {"yuvarla": yuvarla}) programdaki çalışma anı çağrılarının verdiği
        argümanlarla (komutlar[ad](1.256, 2)) da derlenir: her biçim için, parametreleri verilenler olan bir kısa işlev.
        Bağlanamayan çağrı çalışırken yorumlayıcının iletisiyle durur (c_arka_uc._yerlesik_bicim_kodlari)."""
        for ko in [ko for anahtar, ko in self.kisa_ornekleri.items() if anahtar in self.kullanilan_kisa_ornekleri]:
            sarmal = ko.dugum
            if getattr(sarmal, "kesin_arg_sayisi", True) or not ko.imza_hucresi.kok().degerde:
                continue
            _deger_etiket_isle("bicim")
            for konumlu, adlar in sorted(self.deger_cagri_bicimleri):
                verilen = None if not adlar and konumlu == len(sarmal.parametreler) else self._yerlesik_bicimi(sarmal, konumlu, adlar)
                if verilen is not None:
                    d = self.yerlesik_bicimleri.get((sarmal.yerlesik_degeri, verilen)) or self._yerlesik_bicim_dugumu(sarmal, verilen)
                    degere_cevir(self._ifade_analiz_et(d), d)

    @staticmethod
    def _yerlesik_bicimi(sarmal, konumlu, adlar):
        """Yerleşik böyle çağrılınca verilen parametrelerinin sıraları; argümanlar bağlanamıyorsa None."""
        ad, parametreler, zorunlu, cok = sarmal.yerlesik_imzasi
        if parametreler is None:
            return tuple(range(konumlu)) if cok and not adlar and konumlu >= zorunlu else None
        baglanan, _sira, hata = statik_bagla(ad, parametreler, parametreler[zorunlu:], konumlu, [(a, 0, 0) for a in adlar], 0, 0)
        return None if hata is not None else tuple(i for i, p in enumerate(parametreler) if baglanan[p][0] != "varsayilan")

    def _yerlesik_bicim_dugumu(self, sarmal, verilen):
        ad, parametreler, _zorunlu, _cok = sarmal.yerlesik_imzasi
        yer = {"satir": sarmal.satir, "sutun": sarmal.sutun}
        adlar = [f"yerlesik_arg{i + 1}" for i in verilen]
        argumanlar = [DegiskenDugumu(a, **yer) for a in adlar]
        argumanlar = [a if i == sira else AdliArgumanDugumu(parametreler[i], a, **yer) for sira, (i, a) in enumerate(zip(verilen, argumanlar))]
        cagri = IslevCagrisiDugumu(DegiskenDugumu(ad, **yer), argumanlar, **yer)
        cagri.hedef_yerlesik = True
        d = self.yerlesik_bicimleri[sarmal.yerlesik_degeri, verilen] = KisaIslevDugumu(adlar, cagri, **yer)
        d.kaynak_id, d.modul_id = getattr(sarmal, "kaynak_id", 0), 0
        d.yerlesik_degeri, d.yerlesik_bicimi = sarmal.yerlesik_degeri, verilen
        return d

    def _yerlesik_deger_turu(self, ad, dugum):
        """Değer olarak kullanılan yerleşik (eşle(adlar, büyük_harf), f = uzunluk): 'x => büyük_harf(x)' gibi derlenir.
        Farkları: hata, işlevin çağrıldığı yerde görünür (yorumlayıcıda yerleşik doğrudan çağrılır), yazdırılışı
        '<yerleşik işlev>' ve kimliği yerleşiğin kendisidir (_yerlesik_deger_kodu). Sarmalanamıyorsa None."""
        kayit = self._yerlesik_sarmallari.get(id(dugum))
        if kayit is None:
            if ad in self._baglanan_adlar():
                return None
            self._yerlesik_bilgisi(ad)  # yerleşik ortamını hazırlar
            f = self._YERLESIK_ORTAMI.get(ad)
            imza = self._yerlesik_imzasi(f) if callable(f) else None
            if imza is None:
                return None
            parametreler, zorunlu, cok = imza
            yer = {"satir": dugum.satir, "sutun": dugum.sutun}
            # Zorunlu parametreleriyle; hepsi isteğe bağlıysa (yaz, oku) tek argümanla
            adlar = [f"yerlesik_arg{i + 1}" for i in range(zorunlu or (1 if parametreler or cok else 0))]
            sarmal = KisaIslevDugumu(
                adlar, IslevCagrisiDugumu(DegiskenDugumu(ad, **yer), [DegiskenDugumu(a, **yer) for a in adlar], **yer), **yer)
            sarmal.kaynak_id = getattr(dugum, "kaynak_id", 0)
            sarmal.modul_id = self.aktif_modul_id
            # Aynı işlevin bütün adları (büyük_harf, buyuk_harf) tek kimliktir
            sarmal.yerlesik_degeri = min(a for a, g in self._YERLESIK_ORTAMI.items() if g is f)
            sarmal.yerlesik_imzasi = (getattr(f, "_petek_bilgi", (ad,))[0], *imza)
            sarmal.kesin_arg_sayisi = parametreler is not None and zorunlu == len(parametreler)
            self._yerlesik_sarmallari[id(dugum)] = kayit = (dugum, sarmal)
        self._not(dugum, "yerlesik_sarmal", kayit[1])
        return self._ifade_analiz_et(kayit[1])

    def _degisken_turu_bul(self, ad, dugum=None):
        if dugum is not None and getattr(dugum, "yerlesik_sabit_deger", None) is not None:
            self._not(dugum, "yerlesik_sabit_deger", None)
        if dugum is not None and getattr(dugum, "yerlesik_sarmal", None) is not None:
            self._not(dugum, "yerlesik_sarmal", None)
        k = self.aktif_kisa_ornegi
        if k is None:
            for sahip, kapsam in reversed(self.ic_kapsamlar):
                if ad in kapsam:
                    if isinstance(sahip, KalipBilgisi):
                        self._baslangicta_bu_reddet(ad, dugum)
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
                            DEGISIM.sayi += 1
                    elif isinstance(sahip, KalipBilgisi):
                        self._baslangicta_bu_reddet(ad, dugum)
                        if ad not in sahip.kutulu_alanlar:
                            sahip.kutulu_alanlar.add(ad)
                            DEGISIM.sayi += 1
                    elif isinstance(sahip, (ListeUreticiDugumu, SozlukUreticiDugumu, OlmazsaDugumu)):
                        if sahip not in self.kutulu_kumeler:
                            self.kutulu_kumeler.add(sahip)
                            DEGISIM.sayi += 1
                    self._yakala_zinciri(k, sahip, ad, tur)
                    return tur
            dis_fn = self._dis_islev_ornegi(k)
            if dis_fn is not None and ad in dis_fn.yerel_turler:
                tur = dis_fn.yerel_turler[ad]
                if ad not in dis_fn.kutulu_yereller:
                    dis_fn.kutulu_yereller.add(ad)
                    DEGISIM.sayi += 1
                self._yakala_zinciri(k, dis_fn, ad, tur)
                return tur

        if self._kuresel_gorunur_mu(ad):
            if ad in self.global_turler:
                return self.global_turler[ad]
            if ad in self.islev_tanimlari:
                return self._adli_islev_turu_al(self.islev_tanimlari[ad], dugum)
            if ad in self.kalip_bilgileri:
                return self._kalip_degeri_turu(self.kalip_bilgileri[ad], dugum)
        if self.statik_kosul_var and self._olu_yereli_kaydet(ad):
            return BosTur()
        if ad in _YERLESIK_SABITLER:
            if dugum is not None:
                self._not(dugum, "yerlesik_sabit_deger", _YERLESIK_SABITLER[ad])
            return GercekTur()
        yerlesik_mi = yerlesik_norm(ad) in yerlesik_adlari()
        if yerlesik_mi and dugum is not None:
            t = self._yerlesik_deger_turu(ad, dugum)
            if t is not None:
                return t
        if self.kesin:
            satir = getattr(dugum, "satir", None)
            if yerlesik_mi:
                raise TurCikarimHatasi(
                    f"yerleşik '{ad}' burada değer olarak derlenemiyor", satir=satir,
                    ipucu=f"Kısa işlevle yaz: x => {ad}(x); ya da yorumlayıcıda çalıştır: petek program.bal")
            # Hiçbir yerde tanımlı olmayan ad: yorumlayıcıdaki gibi okunduğu anda çalışma hatası (ana programda yalnız
            # türü yüzünden hiç çalışmayacak bir dalda atanan ad da böyledir)
            if dugum is not None:
                dugum.okuma_denetimi = "tanimsiz"
        return BosTur()

    def _olu_yereller(self, ornek):
        """İşlevin, bu örnekte yalnız çalışmayacak dallarda atanan (tabloda türü olmayan) yerelleri."""
        fn = ornek.orijinal_dugum
        kuresel = self.modul_adlari_haritasi.get(getattr(fn, "modul_id", 0), self.modul_adlari) if self.modul_sayac else self.modul_adlari
        return {ad for ad in self._atanan_adlari_topla(fn.govde)
                if ad not in ornek.yerel_turler and (ad in ornek.yerel_bildirimler or ad not in kuresel)}

    def _olu_yereli_kaydet(self, ad):
        """Okunan ad etkin işlevin hiç atanmayacak bir yereliyse türü bilinmeyen değişken olarak tabloya girer: okuma,
        'atandı' bayrağıyla yorumlayıcıdaki gibi 'tanımlanmamış' hatası verir."""
        ornek = self.aktif_islev_ornegi if self.aktif_kisa_ornegi is None else self._dis_islev_ornegi(self.aktif_kisa_ornegi)
        if ornek is None or ad not in self._olu_yereller(ornek):
            return False
        ornek.yerel_turler[ad] = BosTur()
        DEGISIM.sayi += 1
        return True

    @staticmethod
    def _baslangicta_bu_reddet(ad, dugum):
        """Alanın başlangıç değerinde 'bu'yu değer olarak kullanma (metot çağrısı, kısa işlevde yakalama ...): nesnenin henüz
        oluşmamış alanlarını da gösterir. Yalnız önceki alanın okunması derlenir (_onceki_alan_turu)."""
        if ad in ("bu", "kendisi"):
            raise TurCikarimHatasi(
                f"alanın başlangıç değerinde '{ad}' yalnız önceki bir alanı okumak için kullanılabilir ('{ad}.alan'); "
                "metot çağrısı, kısa işlev içi ve nesnenin kendisi derlemede desteklenmiyor",
                satir=getattr(dugum, "satir", None))

    def _onceki_alan_turu(self, e):
        """Başlangıç değerindeki 'bu.alan': önceki alansa onun türü (kod üretimi alanın yerelini okur). Başlangıç değerinde
        değilse None."""
        if self.aktif_kisa_ornegi is not None:
            return None
        for sahip, kapsam in reversed(self.ic_kapsamlar):
            if e.hedef.ad in kapsam:
                if not isinstance(sahip, KalipBilgisi):
                    return None
                if e.nitelik in kapsam:
                    self._not(e, "nitelik_turu", "onceki_alan")
                    return kapsam[e.nitelik]
                if e.nitelik not in sahip.metotlar:
                    raise TurCikarimHatasi(
                        f"'{e.hedef.ad}.{e.nitelik}' burada henüz yok: başlangıç değeri yalnız kendinden önceki alanları okuyabilir", satir=e.satir)
                return None
        return None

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
            self._kumeye_kat(KumeTur(h), eleman_turu, dugum, denetle=not getattr(dugum, "kume", False))
        return KumeTur(h)

    def _anahtar_turu(self, tur, dugum):
        """Sözlük anahtarı ya da küme öğesi olan değerin türü: işlev ve kalıp (f = Nokta) çalışma anı değeri olarak saklanır.
        Hatası değere bağlı olan (boş olabilen dizi; kurucuda dizi) da öyledir: program oraya gelirse iletiyle durur."""
        if not isinstance(belkisiz(tur), IslevTur) and (anahtar_olabilir_mi(tur) or not deger_olabilir_mi(tur)):
            return tur
        self._degere_kat(tur, "sözlük anahtarı ya da küme öğesi", dugum)
        return DegerTur()

    def _kumeye_kat(self, kume_turu, tur, dugum, denetle=True):
        """Kümeye giren (ya da kümede aranan) öğenin türü."""
        if denetle or not deger_olabilir_mi(tur):
            self._kume_elemani_denetle(tur, dugum)
        kume_turu.hucre.kat(self._anahtar_turu(tur, dugum), dugum)
        if isinstance(kume_turu.eleman_turu, DegerTur):
            _deger_etiket_isle("kume")

    def _kumeleri_birlestir(self, a, b, dugum):
        """Öğeleri birbirinde aranan iki küme aynı öğe türünü taşır ({1, "a"} == {"a", 1}, kesişim(a, b))."""
        a.hucre.kat_birlestir(b.hucre, dugum)
        if isinstance(a.eleman_turu, DegerTur):
            _deger_etiket_isle("kume")

    @staticmethod
    def _kume_elemani_denetle(tur, dugum):
        if not anahtar_olabilir_mi(tur):
            raise TurCikarimHatasi(f"küme elemanı olarak {tur} türü kullanılamaz (yalnız sayı, metin, mantık, boş)",
                                   satir=getattr(dugum, "satir", None))

    def _kayit_turu(self, dugum, kayit):
        """dosya_bilgisi, komut_çalıştır ve http_bekle sonucunun türü (bkz. kayit_deger)."""
        if self.kayit_deger:
            return self._yeni_sozluk(dugum, MetinTur(), DegerTur())
        self.kayit_var = True
        return kayit

    def _yeni_sozluk(self, dugum, anahtar_turu=None, deger_turu=None):
        """Yeni sözlük üreten düğüm için turlar boyunca aynı kalan hücreli sözlük türü."""
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        sh = self.sozluk_hucreleri.get(anahtar)
        if sh is None:
            sh = SozlukHucresi()
            self.sozluk_hucreleri[anahtar] = sh
        kok = sh.kok()
        if anahtar_turu is not None:
            kok.anahtar_hucre.kat(anahtar_turu, dugum)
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

    def _uretici_ad_turleri(self, e, kol_turu, kurucu):
        """Küme/sözlük kurucunun döngü değişkenlerinin türleri: {x: öğe} ya da 'her i, x' için {i: sıra, x: öğe} (sözlükte
        {k: anahtar, v: değer}). 'her x, x' yazılmışsa döngüdeki gibi ikincisi geçerlidir."""
        kol_ic = belkisiz(kol_turu)
        ikili = e.degisken_adi2 is not None
        if isinstance(kol_ic, SozlukTur):
            turler = [kol_ic.anahtar_turu, kol_ic.deger_turu]
        elif isinstance(kol_ic, DegerTur):
            turler = [DegerTur(), DegerTur()] if ikili else [DegerTur()]
        else:
            if isinstance(kol_ic, (ListeTur, KumeTur)):
                oge = kol_ic.eleman_turu
            elif isinstance(kol_ic, MetinTur):
                oge = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                oge = BosTur()
            else:
                raise TurCikarimHatasi(f"{kurucu} kurucunun kaynağı bir liste, sözlük ya da metin olmalıdır, {kol_turu} verildi", satir=e.satir)
            # Türü hiç belli olmayan kap sözlük de olabilir: anahtarı tam sayılmaz (bkz. bilinmeyen_bekler)
            sira = BosTur() if self.bilinmeyen_bekler and self._bilinmiyor_mu(kol_ic) else TamTur()
            turler = [sira, oge] if ikili else [oge]
        return dict(zip(e.degiskenler, turler))

    def _hep_bos_kap_mi(self, tur):
        """Öğe (sözlükte anahtar ya da değer) türü henüz belirlenememiş liste/sözlük/küme:
        o ana dek hiç doldurulmamıştır (sabit noktada hâlâ böyleyse her zaman boştur)."""
        ic = belkisiz(tur)
        if isinstance(ic, (ListeTur, KumeTur)):
            return isinstance(ic.eleman_turu, BosTur)
        if isinstance(ic, SozlukTur):
            return isinstance(ic.anahtar_turu, BosTur) or isinstance(ic.deger_turu, BosTur)
        return False

    def _tam_baglami(self, tur, ne, dugum):
        """Tam sayı beklenen yer (sıra, aralık, tekrar sayısı): tam, gerçek ya da kesir (veya bunların belki hali)
        kabul edilir; gerçek ve kesir tam değerli mi, belki değer boş mu çalışma anında denetlenir."""
        ic = belkisiz(tur)
        if self._bilinmiyor_mu(ic) or isinstance(ic, (*KESIRLI_SAYI_TURLERI, DegerTur)):
            return
        raise TurCikarimHatasi(f"{ne} bir tam sayı olmalı, {tur} verildi", satir=getattr(dugum, "satir", None))

    def _deger_beklentileri(self, norm_ad, arg_turleri):
        """Çağrının argümanlarından beklenenler ve açılacak olanlar: her argüman için DEGER_BEKLENTILERI adı ya da None."""
        n = len(arg_turleri)
        if not n:
            return (), ()
        ilk = belkisiz(arg_turleri[0])
        degerli = [isinstance(t, DegerTur) for t in arg_turleri]
        kesir_degerde = "kesir" in self.deger_etiketleri
        if kesir_degerde and norm_ad in ("pay", "payda"):
            return (), (None,) * n
        if kesir_degerde and norm_ad in ("toplam", "carpim", "ortalama") and (
            any(degerli) or (isinstance(ilk, ListeTur) and isinstance(ilk.eleman_turu, DegerTur))
        ):
            return (), (None,) * n
        if norm_ad in ("en_buyuk", "en_kucuk"):
            bek = ("öğeler", None) if n == 1 or isinstance(belkisiz(arg_turleri[1]), (IslevTur, BosDegerTur)) else ("değer", "değer")
        elif norm_ad in ("sirala", "siralan"):
            # sırala(l, doğru): üçüncü argüman yoksa ya da boşsa ikinci, sırayı ters çeviren mantık da olabilir
            bek = ("öğeler" if norm_ad == "sirala" else "dizi",
                   "anahtar" if n < 3 or isinstance(arg_turleri[2], (BosDegerTur, BelkiTur, DegerTur)) else "işlev?")
        elif norm_ad == "bul":
            bek = ("değer", "değer", None) if degerli[0] else (None, "metin", None) if isinstance(ilk, MetinTur) else ()
        elif norm_ad == "icerir_mi":
            bek = (None, "metin") if isinstance(ilk, MetinTur) else ()
        elif norm_ad == "say":
            if n == 2 and isinstance(belkisiz(arg_turleri[1]), IslevTur):
                bek = ("öğeler", None)
            else:
                # Çalışma anı ölçütü işlev de olabilir: sayma çalışma anında ölçütün türüne göre yapılır
                bek = ("değer", "değer") if degerli[0] or (n == 2 and degerli[1] and "islev" in self.deger_etiketleri) else ()
        elif norm_ad in HTTP_YERLESIKLERI or norm_ad in SUREC_YERLESIKLERI:
            turler = (HTTP_YERLESIKLERI.get(norm_ad) or SUREC_YERLESIKLERI[norm_ad])[1]
            bek = tuple({"tam": "sayı?", "sayı": "sayı?", "metin": "metin?", "metin listesi": "metinler"}.get(t) for t in turler)
        else:
            bek = DEGER_BEKLENTILERI.get(norm_ad, ())
        bek = (tuple(bek) + (None,) * n)[:n]
        if bek[:2] == ("değer", "değer") and any(degerli):
            return bek, bek
        return bek, tuple(
            b if d or (b in ("sayılar", "metinler") and isinstance(belkisiz(t), ListeTur) and isinstance(belkisiz(t).eleman_turu, DegerTur)) else None
            for b, d, t in zip(bek, degerli, arg_turleri))

    def _degerleri_ac(self, dugum, norm_ad, hedef_adi, arg_turleri):
        """Çalışma anı değeri verilen yerleşik argümanlarının açılmış türleri; beklentiler "deger_ac" notuna yazılır."""
        beklenen, bek = self._deger_beklentileri(norm_ad, arg_turleri)
        self._not(dugum, "deger_beklenen", beklenen)
        self._not(dugum, "deger_ac", bek if any(bek) else None)
        if not any(bek):
            return arg_turleri
        if any(isinstance(t, BelkiTur) and isinstance(t.ic_tur, KumeTur) for t in arg_turleri):
            _deger_etiket_isle("kume")  # hata tablosu onun türünü de sorar (c_arka_uc._tablo_degeri)
        sonuc = []
        for i, (b, t) in enumerate(zip(bek, arg_turleri)):
            if b == "değer" and not isinstance(t, DegerTur):
                self._degere_kat(t, f"'{hedef_adi}' argümanı", dugum)
            sonuc.append(t if b is None or (b == "değer" and self._bilinmiyor_mu(t)) else self._acilan_tur(dugum, i, b))
        return sonuc

    def _acilan_tur(self, dugum, i, beklenti):
        if beklenti in ("metin", "metne"):
            return MetinTur()
        if beklenti in ("metin?", "metne?", "yalnız metin"):
            return self.acilan_belkiler.setdefault("metin", BelkiTur(MetinTur()))
        if beklenti == "sayı":
            return GercekTur()
        if beklenti == "sayı?":
            return self.acilan_belkiler.setdefault("sayı", BelkiTur(GercekTur()))
        if beklenti == "değer":
            return DegerTur()
        if beklenti in ("işlev", "işlev?", "anahtar"):
            _deger_etiket_isle("islev")
            tur = self.acilan_belkiler.get("işlev")
            if tur is None:
                tur = self.acilan_belkiler["işlev"] = IslevTur(1)
                for h in (*tur.hucre.param_hucreleri, tur.hucre.donus_hucresi):
                    h.genislet(DegerTur(), dugum)
            return tur
        oge = {"sayılar": GercekTur, "metinler": MetinTur}.get(beklenti, DegerTur)()
        return self._yeni_liste((dugum, "deger_ac", i), oge)

    def _degere_kat(self, tur, ne, dugum):
        """tur'u çalışma anı değerine hazırlar (degere_cevir); dönüşemiyorsa açık ret."""
        if self._bilinmiyor_mu(tur):
            return
        if not deger_olabilir_mi(tur):
            raise TurCikarimHatasi(
                f"{ne} derlemede çalışma anı değerine dönüştürülemiyor: {tur}", satir=getattr(dugum, "satir", None),
                ipucu="Çalışma anı değeri boş, sayı, metin, mantık, dizi ya da sözlük olabilir. "
                      "Yorumlayıcıda çalıştırabilirsin: petek program.bal")
        degere_cevir(tur, dugum)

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
            for oteki, m_ad in getattr(d, "takma_adlar", {}).items():
                kb.metotlar[oteki] = kb.metotlar[m_ad]
            for kur_ad in KURUCU_ADLARI:
                if kur_ad in kb.metotlar:
                    kb.kurucu = kb.metotlar[kur_ad]
                    break
            for m_ad, m in kb.metotlar.items():
                self.metot_tanimlari[f"{d.ad}.{m_ad}"] = (kb, m, m is kb.kurucu)
            var = self._kesin_alanlar(kb)
            # Metotla aynı adlı alan ancak kesinse baştan bilinir; öteki, atandığı yerde açıkça reddedilir
            kb.olmayabilen_alanlar = [a for a in d.eklenen_alanlar if a not in var and a not in kb.metotlar]
            kb.tum_alan_adlari = var + kb.olmayabilen_alanlar
            for alan_ad in kb.tum_alan_adlari:
                kb.alan_turleri[alan_ad] = BosTur()
            self.kalip_bilgileri[d.ad] = kb

    @staticmethod
    def _kesin_alanlar(kb):
        """Kurucu bitince her nesnede bulunan alanlar, oluşma sırasıyla: bildirilenler ve kurucunun en üst düzeyinde (ya da
        bir 'eğer'in bütün dallarında) nesne başka yere verilmeden, alan okunmadan önce 'bu.alan = …' ile atananlar."""
        if kb.kurucu is None:
            return list(kb.bildirilen_alan_adlari)
        paramlar = kb.kurucu.parametreler
        alicilar = {"bu", "kendisi"}.difference(paramlar[1:] if paramlar[:1] in (["bu"], ["kendisi"]) else paramlar)

        def temiz(x, var):
            """x yalnız oluşmuş alanlara dokunuyor; nesneyi başka yere vermiyor, kurucudan çıkmıyor."""
            dugumler = list(_dugumleri_gez(x))
            alan_alicilari = {id(d.hedef) for d in dugumler if isinstance(d, NitelikErisimDugumu) and d.nitelik in var}
            return alicilar.isdisjoint(_baglama_sayilari(x)) and not any(
                isinstance(d, (DondurDugumu, OlmazsaDugumu))
                or isinstance(d, DegiskenDugumu) and d.ad in alicilar and id(d) not in alan_alicilari for d in dugumler)

        def blok(deyimler, var):
            """(blokta kesin oluşan alanlar eklenmiş var, ardına bakılır mı)"""
            for s in deyimler or ():
                if isinstance(s, AtamaDugumu) and s.islec == "=" and isinstance(s.hedef, NitelikErisimDugumu) \
                        and isinstance(s.hedef.hedef, DegiskenDugumu) and s.hedef.hedef.ad in alicilar:
                    if not temiz(s.deger, var):
                        return var, False
                    if s.hedef.nitelik not in var:
                        var = var + [s.hedef.nitelik]
                elif isinstance(s, EgerDugumu) and s.degilse_govde:
                    dallar = [blok(g, var) for g in (s.govde, *(g for _k, g in s.degilse_egerler or ()), s.degilse_govde)]
                    if not temiz([s.kosul, *(k for k, _g in s.degilse_egerler or ())], var) or not dallar[0][1] \
                            or any(dal != dallar[0] for dal in dallar):
                        return var, False
                    var = dallar[0][0]
                elif not temiz(s, var):
                    return var, False
            return var, True

        return blok(kb.kurucu.govde, list(kb.bildirilen_alan_adlari))[0]

    @staticmethod
    def _alan_ekle(kb, alan):
        """Kalıbın metotlarında geçmeyen alan nesneye dışarıdan ekleniyor (o.alan = …)."""
        kb.olmayabilen_alanlar.append(alan)
        kb.tum_alan_adlari.append(alan)
        kb.alan_turleri[alan] = BosTur()
        DEGISIM.sayi += 1

    def taze_deger_mi(self, e):
        """Kalıp varsayılan alanında yerlesik_kopya gerektirmeden her örnekte taze üretilen ifade mi?"""
        if e is None or isinstance(e, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, KumeDugumu)):
            return True
        if isinstance(e, ListeDugumu):
            return all(self.taze_deger_mi(x) for x in e.elemanlar)
        if isinstance(e, SozlukDugumu):
            return all(self.taze_deger_mi(k) and self.taze_deger_mi(v) for k, v in e.ciftler)
        if isinstance(e, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            return True
        if isinstance(e, IkiTerimliIslemDugumu) and e.islec == "..":
            return True
        if isinstance(e, IslevCagrisiDugumu) and getattr(e, "cagri_turu", None) in ("kalip_kur", "kalip_ufcs", "yerlesik_aralik"):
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
            DEGISIM.sayi += 1
        else:
            for p, a in zip(p_adlari, tam_arglar):
                if isinstance(belkisiz(a), (ListeTur, SozlukTur, KumeTur, IslevTur)):
                    self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, p, a, dugum.satir, dugum)
        self.kullanilan_ornekler.add(anahtar)
        self._islev_ornegi_analiz_et(ornek)
        return ornek

    def _bagli_metot_turu_al(self, kb, fn, dugum):
        """o.metot değer ifadesi (bağlı metot) için IslevTur döndürür."""
        if fn.varsayilanlar:
            return self._metot_sarmali_turu(kb, fn, dugum)
        n_user, _p_adlari, _ek = self._metot_param_bilgisi(fn, kurucu_mu=False)
        anahtar = (self._aktif_baglam_anahtari(), dugum)
        h = self.islev_hucreleri.get(anahtar)
        if h is None:
            h = IslevImzaHucresi(n_user)
            self.islev_hucreleri[anahtar] = h
            DEGISIM.sayi += 1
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
        """Üst düzey ve üst düzey dene/yakala dışında takma adsız 'kullan' deyimlerini reddeder.
        Koşul, döngü ve işlev içindeki takma adlı 'kullan \"m\" k olarak' derlenir."""
        def alt_ara(d):
            if d is None:
                return
            if isinstance(d, KullanDugumu):
                if d.takma_ad is None:
                    raise TurCikarimHatasi(
                        "koşul, döngü veya işlev içinde takma adsız 'kullan' derlemede desteklenmiyor",
                        satir=d.satir, sutun=d.sutun,
                        ipucu='Takma adla yaz: kullan "kovan" k olarak',
                    )
                return
            if isinstance(d, Dugum):
                for attr in _sirali_dugum_alanlari(type(d)):
                    val = getattr(d, attr, None)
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
        """Programın herhangi bir yerinde (üst düzey, blok ya da işlev içinde) KullanDugumu var mı?"""
        def ara(d):
            if d is None:
                return False
            if isinstance(d, KullanDugumu):
                return True
            if isinstance(d, Dugum):
                for attr in _sirali_dugum_alanlari(type(d)):
                    val = getattr(d, attr, None)
                    if isinstance(val, Dugum):
                        if ara(val):
                            return True
                    elif isinstance(val, list):
                        for item in val:
                            if isinstance(item, Dugum) and ara(item):
                                return True
                            elif isinstance(item, tuple):
                                for sub in item:
                                    if isinstance(sub, Dugum) and ara(sub):
                                        return True
                                    elif isinstance(sub, list):
                                        for x in sub:
                                            if isinstance(x, Dugum) and ara(x):
                                                return True
                    elif isinstance(val, dict):
                        for item in val.values():
                            if isinstance(item, Dugum) and ara(item):
                                return True
            return False

        return any(ara(s) for s in deyimler or ())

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
            if isinstance(d, CokluAtamaDugumu):
                return A | {h.ad for h in d.hedefler if isinstance(h, DegiskenDugumu)}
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
                ys = blok(d.yakala_govde, A | {d.hata_degiskeni})
                return ys if isinstance(d, SuresinceBlokDugumu) else kesisim([blok(d.dene_govde, A), ys])
            return A

        sonuc = blok(deyimler, frozenset())
        return sonuc if sonuc is not None else frozenset()

    @staticmethod
    def _modul_tum_degiskenleri(mb, gorulen=None):
        """Bir ModulBilgisi ve alt modüllerindeki tüm canlı değişken iç adlarını toplar."""
        if gorulen is None:
            gorulen = set()
        if mb.mod_id in gorulen:
            return set()
        gorulen.add(mb.mod_id)
        adlar = set()
        for uye in mb.uyeler.values():
            if uye[0] in ("degisken", "kosullu_degisken"):
                adlar.add(uye[1])
            elif uye[0] == "modul":
                adlar.update(TurCikarici._modul_tum_degiskenleri(uye[1], gorulen))
        return adlar

    def _modul_zinciri_coz(self, e, baglam, tanimli_yerel, belki_yerel):
        """m veya m.alt.uye biçimindeki modül erişimini (tür, üye, yükleme denetimleri) olarak çözümler; modül erişimi
        değilse None döndürür. Modülde olmayan öge: ("eksik", (ad, öneri cümlesi ya da None), denetimler)."""
        if isinstance(e, DegiskenDugumu):
            ad = e.ad
            if ad in tanimli_yerel:
                return None
            if ad in belki_yerel:
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü gölgeliyor (derlemede desteklenmiyor)",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in baglam.get("fn_kosullu_mod", ()):
                raise TurCikarimHatasi(
                    f"işlev içinde koşul, döngü veya 'dene' bloğunda bağlanan '{ad}' takma adının blok dışında kullanımı derlemede desteklenmiyor",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in baglam["moduller"]:
                return ("modul", baglam["moduller"][ad], self._yukleme_denetimleri(e, ad, baglam))
            return None
        if isinstance(e, NitelikErisimDugumu):
            ust = self._modul_zinciri_coz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            if ust is None or ust[0] != "modul":
                return None
            _tur, mb, denetimler = ust
            ad = e.nitelik
            # Üyesi, yüklenmemiş olabilecek bir dosyadan geliyor: o dosyadan gelen öteki adlar da öneride aday olmaz
            denetimler = denetimler + [
                (m, "öge", ad, modul_ogesi_onerisi(ad, [k for k in mb.uyeler if m not in mb.kosullar.get(k, ())]), e.satir, e.sutun)
                for m in mb.kosullar.get(ad, ())
            ]
            if ad in mb.uyeler:
                uye = mb.uyeler[ad]
                return ("modul", uye[1], denetimler) if uye[0] == "modul" else (uye[0], uye, denetimler)
            return ("eksik", (ad, modul_ogesi_onerisi(ad, mb.uyeler)), denetimler)
        return None

    @staticmethod
    def _modul_disi_islev_mi(ad, baglam, tanimli_yerel):
        """Modülde bulunmayan 'ad', modülün dışında görünen bir işlev ya da kalıp mı? (m.ad(...) çağrısının ipucu)"""
        if ad in tanimli_yerel or ad in baglam["kendi_deg"]:
            return False
        if ad in baglam["ciplak"]:
            return baglam["ciplak"][ad][0] in ("islev", "kalip")
        return ad in baglam["kendi_isl"] or ad in baglam["kendi_kal"] or yerlesik_norm(ad) in yerlesik_adlari()

    def _bekleyen_moduller(self, ad, ad_kosullari, guvenli_moduller):
        """'kullan'dan gelen adın bağlı olması için yüklenmiş olması gereken, bu noktada yüklendiği kesin olmayan modüller."""
        return [m for m in ad_kosullari.get(ad, ()) if m in self.modul_hazir_bayraklari and m not in guvenli_moduller]

    def _yukleme_denetimleri(self, dugum, ad, baglam, cagri_mi=False):
        """'kullan'dan gelen ada erişimin çalışma anı denetimleri: dosya henüz yüklenmediyse (kullan daha sonra ya da 'dene'
        içinde yarıda kaldıysa) ad yorumlayıcıda tanımsızdır ya da aynı adlı yerleşiktir. Denetim: (mod_id, "ad" |
        "yerleşik" | "öge", ad, çağrı hedefi mi ("öge"de öneri cümlesi), satır, sütun)."""
        bekleyen = self._bekleyen_moduller(ad, baglam["ad_kosullari"], baglam["guvenli_mod"])
        if not bekleyen:
            return bekleyen
        tur = "yerleşik" if yerlesik_norm(ad) in yerlesik_adlari() else "ad"
        return [(m, tur, ad, cagri_mi, dugum.satir, dugum.sutun) for m in bekleyen]

    def _nokta_cagrilarini_notla(self, hedefler, ad_kosullari, ciplak):
        """x.f(...), x.f_daş(...) ve f_daş(...) çağrılarında f 'kullan'dan gelebilir ('kullan' çağrıdan sonra da yazılabilir:
        dosya genişletildikten sonra bakılır). Yüklenmemiş olabilirse x.f'de alıcının nitelik hatası (kod üretimi), f_daş'ta
        tanımsız ad denetimi eklenir. hedefler: [(çağrı hedefi düğümü, o noktada yüklendiği kesin olan modüller)]."""
        for h, guvenli in hedefler:
            nokta_mi = isinstance(h, NitelikErisimDugumu)
            yazilan = h.nitelik if nokta_mi else h.ad
            ad = yazilan if nokta_mi and yazilan in ad_kosullari else ortaklik_koku(yazilan)
            bekleyen = self._bekleyen_moduller(ad, ad_kosullari, guvenli)
            if not bekleyen:
                continue
            yerlesik_mi = yerlesik_norm(ad) in yerlesik_adlari()
            if yerlesik_mi and ad in ciplak:
                h.ortulen_yerlesik = ciplak[ad][1]
            if nokta_mi:
                h.ufcs_yukleme = ([self.modul_hazir_bayraklari[m] for m in bekleyen], ad if yerlesik_mi else None)
            else:
                h.modul_hazir_kontrol = [
                    (m, "yerleşik" if yerlesik_mi else "ad", ad if yerlesik_mi else yazilan, True, h.satir, h.sutun) for m in bekleyen
                ]

    @staticmethod
    def _hazir_ekle(dugum, denetimler):
        """Koşullu/geç yüklenmiş bir modüle erişimde çalışma anı hazır bayrağı denetimlerini ekler."""
        if denetimler:
            dugum.modul_hazir_kontrol = denetimler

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

        if isinstance(e, AriGorevDugumu):
            e.ari_yeri = baglam["mod_id"], baglam["kaynak_id"]
            e.cagri = self._ifade_yeniden_yaz(e.cagri, baglam, tanimli_yerel, belki_yerel)
            return e

        if isinstance(e, DegiskenDugumu):
            ad = e.ad
            if ad in tanimli_yerel:
                return e
            if ad in belki_yerel:
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde koşullu 'değişken {ad}' bildirimiyle modülü/aktarılan adı gölgeliyor (derlemede desteklenmiyor)",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in baglam.get("fn_kosullu_mod", ()):
                raise TurCikarimHatasi(
                    f"işlev içinde koşul, döngü veya 'dene' bloğunda bağlanan '{ad}' takma adının blok dışında kullanımı derlemede desteklenmiyor",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in moduller:
                raise TurCikarimHatasi(
                    "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                    satir=e.satir, sutun=e.sutun,
                )
            if ad in ciplak:
                self._hazir_ekle(e, self._yukleme_denetimleri(e, ad, baglam))
                e.ad = ciplak[ad][1]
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
            res = self._modul_zinciri_coz(e, baglam, tanimli_yerel, belki_yerel)
            if res is None:
                e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
                return e
            tur, uye, denetimler = res
            if tur == "modul":
                raise TurCikarimHatasi(
                    "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                    satir=e.satir, sutun=e.sutun,
                )
            if tur == "degisken":
                yeni = DegiskenDugumu(uye[1], satir=e.satir, sutun=e.sutun)
                yeni.cagri_gorunen_ad = e.nitelik
                self._hazir_ekle(yeni, denetimler)
                return yeni
            if tur in ("islev", "kalip"):
                yeni = DegiskenDugumu(uye[1], satir=e.satir, sutun=e.sutun)
                self._hazir_ekle(yeni, denetimler)
                return yeni
            if tur == "kosullu_degisken":
                raise TurCikarimHatasi(
                    f"modülde koşullu tanımlanan '{e.nitelik}' ögesine erişim derlemede desteklenmiyor",
                    satir=e.satir, sutun=e.sutun,
                )
            # tur == "eksik"
            tuzak = TuzakDugumu(f"Modülde '{uye[0]}' ögesi bulunamadı.", ipucu=uye[1], satir=e.satir, sutun=e.sutun)
            self._hazir_ekle(tuzak, denetimler)
            return tuzak

        if isinstance(e, IslevCagrisiDugumu):
            e.ari_yeri = baglam["mod_id"], baglam["kaynak_id"]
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
                    self._hazir_ekle(e.hedef, self._yukleme_denetimleri(e.hedef, ad, baglam, cagri_mi=True))
                    e.hedef.ad = ciplak[ad][1]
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
                if ortaklik_koku(ad) is not None and ortaklik_koku(ad) not in tanimli_yerel:
                    baglam["nokta_cagrilari"].append((e.hedef, frozenset(baglam["guvenli_mod"])))
                return e

            if isinstance(e.hedef, NitelikErisimDugumu):
                res = self._modul_zinciri_coz(e.hedef, baglam, tanimli_yerel, belki_yerel)
                if res is None:
                    e.hedef.hedef = self._ifade_yeniden_yaz(e.hedef.hedef, baglam, tanimli_yerel, belki_yerel)
                    if e.hedef.nitelik not in tanimli_yerel and ortaklik_koku(e.hedef.nitelik) not in tanimli_yerel:
                        baglam["nokta_cagrilari"].append((e.hedef, frozenset(baglam["guvenli_mod"])))
                    return e
                tur, uye, denetimler = res
                if tur == "modul":
                    raise TurCikarimHatasi(
                        "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                        satir=e.satir, sutun=e.sutun,
                    )
                if tur == "degisken":
                    yeni_h = DegiskenDugumu(uye[1], satir=e.hedef.satir, sutun=e.hedef.sutun)
                    yeni_h.cagri_gorunen_ad = e.hedef.nitelik
                    self._hazir_ekle(yeni_h, denetimler)
                    e.hedef = yeni_h
                    return e
                if tur in ("islev", "kalip"):
                    yeni_h = DegiskenDugumu(uye[1], satir=e.hedef.satir, sutun=e.hedef.sutun)
                    self._hazir_ekle(yeni_h, denetimler)
                    e.hedef = yeni_h
                    return e
                if tur == "kosullu_degisken":
                    raise TurCikarimHatasi(
                        f"modülde koşullu tanımlanan '{e.hedef.nitelik}' ögesine erişim derlemede desteklenmiyor",
                        satir=e.hedef.satir, sutun=e.hedef.sutun,
                    )
                # tur == "eksik": modül bir ad alanıdır, dışarıdaki aynı adlı işlev modülün kendisiyle çağrılmaz
                eksik_ad, oneri = uye
                if self._modul_disi_islev_mi(eksik_ad, baglam, tanimli_yerel):
                    oneri = modul_disi_ipucu(eksik_ad)
                tuzak = TuzakDugumu(
                    f"Modülde '{eksik_ad}' ögesi bulunamadı.", ipucu=oneri,
                    satir=e.hedef.satir, sutun=e.hedef.sutun,
                )
                self._hazir_ekle(tuzak, denetimler)
                return tuzak

            e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            return e

        if isinstance(e, (ListeDugumu, KumeDugumu)):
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
            ic_ty = tanimli_yerel | set(e.degiskenler)
            ic_by = belki_yerel | set(e.degiskenler)
            if e.kosul is not None:
                e.kosul = self._ifade_yeniden_yaz(e.kosul, baglam, ic_ty, ic_by)
            e.ifade = self._ifade_yeniden_yaz(e.ifade, baglam, ic_ty, ic_by)
            return e
        if isinstance(e, SozlukUreticiDugumu):
            e.koleksiyon = self._ifade_yeniden_yaz(e.koleksiyon, baglam, tanimli_yerel, belki_yerel)
            ic_ty = tanimli_yerel | set(e.degiskenler)
            ic_by = belki_yerel | set(e.degiskenler)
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
        if isinstance(e, SecimIfadesiDugumu):
            e.hedef = self._ifade_yeniden_yaz(e.hedef, baglam, tanimli_yerel, belki_yerel)
            e.durumlar = [
                (
                    self._ifade_yeniden_yaz(desen, baglam, tanimli_yerel, belki_yerel),
                    self._ifade_yeniden_yaz(deger, baglam, tanimli_yerel, belki_yerel),
                )
                for desen, deger in e.durumlar
            ]
            e.varsayilan = self._ifade_yeniden_yaz(e.varsayilan, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, AralikDeseniDugumu):
            e.baslangic = self._ifade_yeniden_yaz(e.baslangic, baglam, tanimli_yerel, belki_yerel)
            e.bitis = self._ifade_yeniden_yaz(e.bitis, baglam, tanimli_yerel, belki_yerel)
            return e
        if isinstance(e, CokluDesenDugumu):
            e.desenler = [self._ifade_yeniden_yaz(x, baglam, tanimli_yerel, belki_yerel) for x in e.desenler]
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
            if self._modul_zinciri_coz(e.cagri.hedef, baglam, tanimli_yerel, belki_yerel) is not None:
                # 'm.f(x)ıp' alıcıyı, yani modülün kendisini döndürür
                raise TurCikarimHatasi(
                    "modül nesnesi değer olarak kullanılamaz; yalnızca 'm.öğe' erişimi derlenebilir",
                    satir=e.satir, sutun=e.sutun,
                )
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
            if d is None or isinstance(d, (ModulBlokDugumu, ModulYukleDugumu, TuzakDugumu, KirDugumu, DevamDugumu)):
                sonuc.append(d)
                continue

            if isinstance(d, KullanDugumu):
                # _yasak_kullan_denetle burada yalnızca takma adlı 'kullan'a izin verir
                if baglam["ic_islev"]:
                    takma = d.takma_ad
                    if takma in ty or takma in by or takma in baglam["param_set"] or takma in baglam.get("fn_atanan", ()):
                        raise TurCikarimHatasi(
                            f"'{takma}' işlev içinde hem yerel değişken/parametre hem modül takma adı olarak kullanılamaz (derlemede desteklenmiyor)",
                            satir=d.satir, sutun=d.sutun,
                        )
                    alt_bilgi, tuzak = baglam["kullan_yukle"](d)
                    if tuzak is not None:
                        sonuc.extend(tuzak)
                        continue
                    if takma in baglam["fn_yerel_mod"] and baglam["moduller"][takma].mod_id != alt_bilgi.mod_id:
                        raise TurCikarimHatasi(
                            f"'{takma}' takma adı aynı işlev içinde farklı kovanlara bağlanamaz (derlemede desteklenmiyor)",
                            satir=d.satir, sutun=d.sutun,
                        )
                    baglam["fn_moduller"].append(alt_bilgi)
                    baglam["moduller"][takma] = alt_bilgi
                    baglam["fn_yerel_mod"].add(takma)
                    baglam["fn_kosullu_mod"].discard(takma)
                    baglam["ad_kosullari"].pop(takma, None)
                    mod_ve_ciplak = set(baglam["moduller"]) | set(baglam["ciplak"])
                    sonuc.append(ModulYukleDugumu(alt_bilgi.mod_id, satir=d.satir, sutun=d.sutun))
                else:
                    yeni_d = baglam["ust_takma_kullan"](d, baglam["guvenli_mod"])
                    sonuc.extend(yeni_d)
                    mod_ve_ciplak = set(baglam["moduller"]) | set(baglam["ciplak"])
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
                    res = self._modul_zinciri_coz(d.hedef, baglam, ty, by)
                    if res is None:
                        d.hedef.hedef = self._ifade_yeniden_yaz(d.hedef.hedef, baglam, ty, by)
                        sonuc.append(d)
                        continue
                    tur, uye, denetimler = res
                    if tur == "degisken":
                        yeni_h = DegiskenDugumu(uye[1], satir=d.hedef.satir, sutun=d.hedef.sutun)
                        self._hazir_ekle(yeni_h, denetimler)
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
                    tuzak = TuzakDugumu(f"Modülde '{uye[0]}' ögesi bulunamadı.", ipucu=uye[1], satir=d.satir, sutun=d.sutun)
                    self._hazir_ekle(tuzak, denetimler)
                    sonuc.append(tuzak)
                    continue
                sonuc.append(d)
                continue

            if isinstance(d, CokluAtamaDugumu):
                # Yorumlayıcıdaki sıra: önce bütün değerler, sonra hedefler soldan sağa. Her hedef, değeri olmayan
                # bir tekli atama ya da bildirim olarak yazılır: öneklenme, gölgeleme ve 'm.öğe' kuralları aynıdır.
                d.degerler = [self._ifade_yeniden_yaz(v, baglam, ty, by) for v in d.degerler]
                hedefler = []
                for h in d.hedefler:
                    if d.degisken_tanimi:
                        tek = DegiskenTanimDugumu(h.ad, None, sabit=d.sabit, satir=h.satir, sutun=h.sutun)
                    else:
                        tek = AtamaDugumu(h, None, "=", satir=h.satir, sutun=h.sutun)
                    _tek, ty, by = self._deyimleri_yeniden_yaz([tek], baglam, ty, by)
                    if d.degisken_tanimi:
                        h.ad = tek.ad
                    else:
                        h = tek.hedef
                    hedefler.append(h)
                d.hedefler = hedefler
                sonuc.append(d)
                continue

            if isinstance(d, EgerDugumu):
                d.kosul = self._ifade_yeniden_yaz(d.kosul, baglam, ty, by)
                ty_list, by_birlesik = [], by
                yeni_fn_modlar = []
                def _dal_baglam():
                    b = dict(baglam)
                    b["guvenli_mod"] = set(baglam["guvenli_mod"])
                    if baglam["ic_islev"]:
                        b["moduller"] = dict(baglam["moduller"])
                        b["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                        b["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                        b["ad_kosullari"] = dict(baglam["ad_kosullari"])
                    return b
                b1 = _dal_baglam()
                d.govde, ty1, by1 = self._deyimleri_yeniden_yaz(d.govde, b1, ty, by)
                ty_list.append(ty1)
                by_birlesik = by_birlesik | by1
                if baglam["ic_islev"]:
                    yeni_fn_modlar.append(b1)
                yeni_de = []
                for k, g in d.degilse_egerler or ():
                    k = self._ifade_yeniden_yaz(k, baglam, ty, by)
                    bi = _dal_baglam()
                    g, ty_i, by_i = self._deyimleri_yeniden_yaz(g, bi, ty, by)
                    yeni_de.append((k, g))
                    ty_list.append(ty_i)
                    by_birlesik = by_birlesik | by_i
                    if baglam["ic_islev"]:
                        yeni_fn_modlar.append(bi)
                d.degilse_egerler = yeni_de
                if d.degilse_govde:
                    be = _dal_baglam()
                    d.degilse_govde, ty_e, by_e = self._deyimleri_yeniden_yaz(d.degilse_govde, be, ty, by)
                    ty_list.append(ty_e)
                    by_birlesik = by_birlesik | by_e
                    if baglam["ic_islev"]:
                        yeni_fn_modlar.append(be)
                else:
                    ty_list.append(ty)
                if baglam["ic_islev"]:
                    for bd in yeni_fn_modlar:
                        for ad in bd["fn_yerel_mod"] - baglam["fn_yerel_mod"]:
                            baglam["fn_kosullu_mod"].add(ad)
                        baglam["fn_kosullu_mod"] |= bd["fn_kosullu_mod"]
                yeni_ty = ty_list[0]
                for t_k in ty_list[1:]:
                    yeni_ty = yeni_ty & t_k
                ty, by = yeni_ty, by_birlesik
                sonuc.append(d)
                continue

            if isinstance(d, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu)):
                if isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
                    d.kosul = self._ifade_yeniden_yaz(d.kosul, baglam, ty, by)
                elif isinstance(d, KezTekrarlaDugumu):
                    d.adet = self._ifade_yeniden_yaz(d.adet, baglam, ty, by)
                elif isinstance(d, IcinDugumu):
                    d.baslangic = self._ifade_yeniden_yaz(d.baslangic, baglam, ty, by)
                    d.bitis = self._ifade_yeniden_yaz(d.bitis, baglam, ty, by)
                    if d.adim is not None:
                        d.adim = self._ifade_yeniden_yaz(d.adim, baglam, ty, by)
                    d.degisken_adi = self._hedef_ad_yeniden_yaz(d.degisken_adi, d, baglam, ty, by)
                elif isinstance(d, HerDugumu):
                    d.dizi_ifadesi = self._ifade_yeniden_yaz(d.dizi_ifadesi, baglam, ty, by)
                    d.degisken_adi = self._hedef_ad_yeniden_yaz(d.degisken_adi, d, baglam, ty, by)
                    if d.degisken_adi2:
                        d.degisken_adi2 = self._hedef_ad_yeniden_yaz(d.degisken_adi2, d, baglam, ty, by)
                dg = (self._atanan_adlari_topla(d.govde, yalniz_bildirim=True) & mod_ve_ciplak) if baglam["ic_islev"] else set()
                bd = dict(baglam)
                bd["guvenli_mod"] = set(baglam["guvenli_mod"])
                if baglam["ic_islev"]:
                    bd["moduller"] = dict(baglam["moduller"])
                    bd["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                    bd["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                    bd["ad_kosullari"] = dict(baglam["ad_kosullari"])
                d.govde, _ty, by_g = self._deyimleri_yeniden_yaz(d.govde, bd, ty, by | dg)
                if baglam["ic_islev"]:
                    for ad in bd["fn_yerel_mod"] - baglam["fn_yerel_mod"]:
                        baglam["fn_kosullu_mod"].add(ad)
                    baglam["fn_kosullu_mod"] |= bd["fn_kosullu_mod"]
                by = by | by_g | dg
                sonuc.append(d)
                continue

            if isinstance(d, SecimDugumu):
                d.hedef = self._ifade_yeniden_yaz(d.hedef, baglam, ty, by)
                ty_list, by_birlesik = [], by
                yeni_fn_modlar = []
                yeni_dur = []
                for v, g in d.durumlar or ():
                    v = self._ifade_yeniden_yaz(v, baglam, ty, by)
                    bi = dict(baglam)
                    bi["guvenli_mod"] = set(baglam["guvenli_mod"])
                    if baglam["ic_islev"]:
                        bi["moduller"] = dict(baglam["moduller"])
                        bi["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                        bi["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                        bi["ad_kosullari"] = dict(baglam["ad_kosullari"])
                    g, ty_i, by_i = self._deyimleri_yeniden_yaz(g, bi, ty, by)
                    yeni_dur.append((v, g))
                    ty_list.append(ty_i)
                    by_birlesik = by_birlesik | by_i
                    if baglam["ic_islev"]:
                        yeni_fn_modlar.append(bi)
                d.durumlar = yeni_dur
                if d.varsayilan:
                    bv = dict(baglam)
                    bv["guvenli_mod"] = set(baglam["guvenli_mod"])
                    if baglam["ic_islev"]:
                        bv["moduller"] = dict(baglam["moduller"])
                        bv["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                        bv["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                        bv["ad_kosullari"] = dict(baglam["ad_kosullari"])
                    d.varsayilan, ty_v, by_v = self._deyimleri_yeniden_yaz(d.varsayilan, bv, ty, by)
                    ty_list.append(ty_v)
                    by_birlesik = by_birlesik | by_v
                    if baglam["ic_islev"]:
                        yeni_fn_modlar.append(bv)
                else:
                    ty_list.append(ty)
                if baglam["ic_islev"]:
                    for bd in yeni_fn_modlar:
                        for ad in bd["fn_yerel_mod"] - baglam["fn_yerel_mod"]:
                            baglam["fn_kosullu_mod"].add(ad)
                        baglam["fn_kosullu_mod"] |= bd["fn_kosullu_mod"]
                yeni_ty = ty_list[0]
                for t_k in ty_list[1:]:
                    yeni_ty = yeni_ty & t_k
                ty, by = yeni_ty, by_birlesik
                sonuc.append(d)
                continue

            if isinstance(d, DeneDugumu):
                if isinstance(d, SuresinceBlokDugumu):
                    d.kaynak = self._ifade_yeniden_yaz(d.kaynak, baglam, ty, by)
                bd1 = dict(baglam)
                bd1["guvenli_mod"] = set(baglam["guvenli_mod"])
                if baglam["ic_islev"]:
                    bd1["moduller"] = dict(baglam["moduller"])
                    bd1["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                    bd1["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                    bd1["ad_kosullari"] = dict(baglam["ad_kosullari"])
                d.dene_govde, ty_d, by_d = self._deyimleri_yeniden_yaz(d.dene_govde, bd1, ty, by)
                bd2 = dict(baglam)
                bd2["guvenli_mod"] = set(baglam["guvenli_mod"])
                if baglam["ic_islev"]:
                    bd2["moduller"] = dict(baglam["moduller"])
                    bd2["fn_yerel_mod"] = set(baglam["fn_yerel_mod"])
                    bd2["fn_kosullu_mod"] = set(baglam["fn_kosullu_mod"])
                    bd2["ad_kosullari"] = dict(baglam["ad_kosullari"])
                    for ad in bd1["fn_yerel_mod"] - baglam["fn_yerel_mod"]:
                        bd2["fn_kosullu_mod"].add(ad)
                    bd2["fn_kosullu_mod"] |= bd1["fn_kosullu_mod"]
                d.yakala_govde, ty_y, by_y = self._deyimleri_yeniden_yaz(d.yakala_govde, bd2, ty, by | by_d)
                if baglam["ic_islev"]:
                    for bd in (bd1, bd2):
                        for ad in bd["fn_yerel_mod"] - baglam["fn_yerel_mod"]:
                            baglam["fn_kosullu_mod"].add(ad)
                        baglam["fn_kosullu_mod"] |= bd["fn_kosullu_mod"]
                ty = ty_y if isinstance(d, SuresinceBlokDugumu) else ty_d & ty_y
                by = by_d | by_y
                sonuc.append(d)
                continue

            if isinstance(d, DondurDugumu):
                if d.deger is not None:
                    d.deger = self._ifade_yeniden_yaz(d.deger, baglam, ty, by)
                sonuc.append(d)
                continue

            if isinstance(d, SozlesmeDugumu):
                d.kosul = self._ifade_yeniden_yaz(d.kosul, baglam, ty, by)
                if d.mesaj is not None:
                    d.mesaj = self._ifade_yeniden_yaz(d.mesaj, baglam, ty, by)
                sonuc.append(d)
                continue

            if isinstance(d, IfadeDeyimiDugumu):
                if isinstance(d.ifade, AkisCagriDugumu) and \
                        self._modul_zinciri_coz(d.ifade.cagri.hedef, baglam, ty, by) is not None:
                    d.ifade = d.ifade.cagri  # 'm.f(x)ıp': dönen modül kullanılmıyor, düz çağrıyla aynı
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
        param_set |= frozenset(getattr(fn, "yakalama", ()))  # iç işlev: dıştaki işlevin değişkenleri
        fn_baglam = dict(baglam)
        fn_baglam["ic_islev"] = True
        fn_baglam["param_set"] = param_set
        fn_baglam["moduller"] = dict(baglam["moduller"])
        fn_baglam["ad_kosullari"] = dict(baglam["ad_kosullari"])
        fn_baglam["guvenli_mod"] = set(baglam["guvenli_mod"])
        fn_baglam["fn_yerel_mod"] = set()
        fn_baglam["fn_kosullu_mod"] = set()
        fn_baglam["fn_atanan"] = self._atanan_adlari_topla(fn.govde)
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
        """Tek bir dosyayı (ana program veya yüklenen modül) özyinelemeli olarak genişletir.
        Her gerçek dosya program başına tek mod_id ve tek başlatma işlevi alır (Kural 1-2)."""
        self._yasak_kullan_denetle(deyimler)
        mevcut_kanonik = os.path.realpath(dosya_adi) if dosya_adi and os.path.exists(dosya_adi) else None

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

        # 'yakala h' değişkenleri ($yN_h) bloklarına yereldir, dosyanın adı değildir
        kendi_deg = {ad for ad in self._atanan_adlari_topla(deyimler) if not ad.startswith("$")}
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
        dosya_adlari = kendi_deg | set(kendi_isl_dugum) | set(kendi_kal_dugum)  # 'kullan'dan gelenler hariç

        hoisted_tanimlar = []
        tum_moduller = {}         # ad -> ModulBilgisi
        tum_ciplak = {}           # ad -> ("islev" | "kalip", gercek_ad, dugum)
        tum_kosullu_ciplak = set()
        fn_moduller = []          # işlev/metot içindeki takma adlı 'kullan'larla erişilen modüller
        ad_kosullari = {}         # 'kullan'dan gelen ad -> bağlı olması için çalışmış olması gereken bag_id'ler
        ad_hazir_id = {}          # (ad, hedef_kimlik) -> paylaşılan bag_id (aynı bağlama birden çok yerde yapılırsa)
        kesin_moduller = set()    # dosya sonuna gelindiğinde çalıştığı kesin olan bag_id'ler (üst düzeyde, 'dene' dışında)
        nokta_cagrilari = []      # hedefi 'kullan'dan gelen bir işlev olabilecek çağrılar (_nokta_cagrilarini_notla)
        once_calisan = [0]        # üst düzeyde şimdiye dek geçilen çalışan deyim sayısı
        baglama_sirasi = {}       # 'kullan'dan gelen ad -> ilk bağlandığındaki once_calisan
        degisken_kopyalari = {}   # 'kullan'dan gelen değişken adı -> (o sıradaki once_calisan, değerini bağlayan deyim)
        dusen_kopyalar = set()    # hiç okunmadan sonraki 'kullan'ın aynı adlı değişkeniyle ezilen bağlamalar (id)
        gecilen_adlar = set()     # dosyanın şimdiye dek geçilen deyim ve tanımlarının bağladığı adlar
        yakala_adlari = []        # içinde bulunulan üst düzey yakala bloklarının hata değişkenleri

        def hazir_bayragi_al(anahtar, kd):
            """Aynı (ad, hedef) bağlaması için tek hazır bayrağı (bag_id, atama_dugumu) üretir veya var olanı verir."""
            bag_id = ad_hazir_id.get(anahtar)
            if bag_id is None:
                self.bag_sayac += 1
                bag_id = self.bag_sayac
                ad_hazir_id[anahtar] = bag_id
                hazir_ad = f"__pmod_b_{bag_id}__hazir"
                self.modul_hazir_bayraklari[bag_id] = hazir_ad
                self.ic_modul_sembolleri.add(hazir_ad)
            else:
                hazir_ad = self.modul_hazir_bayraklari[bag_id]
            atama = DegiskenTanimDugumu(
                hazir_ad, MantikDugumu(True, satir=kd.satir, sutun=kd.sutun),
                sabit=False, satir=kd.satir, sutun=kd.sutun,
            )
            return bag_id, atama

        def kullan_hedefini_yukle(kd):
            """KullanDugumu hedefini çözümler; her kanonik dosyayı program başına bir kez genişletir.
            Dönüş: (ModulBilgisi, None) ya da (None, [TuzakDugumu])."""
            if not isinstance(kd.hedef, MetinDugumu):
                raise TurCikarimHatasi(
                    "dinamik adla 'kullan' derlemede desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            hedef_str = str(kd.hedef.deger).strip()
            if hedef_str in ("cizim", "çizim"):
                return cizim_kovani(), None
            bulunan_yol = self._modul_yolu_coz(hedef_str, dosya_adi)
            if not bulunan_yol:
                return None, [
                    TuzakDugumu(
                        f"'{hedef_str}' kovanı (modülü) bulunamadı.",
                        ipucu=modul_bulunamadi_ipucu(hedef_str),
                        satir=kd.satir, sutun=kd.sutun,
                    )
                ]
            kanonik = os.path.realpath(bulunan_yol)
            if mevcut_kanonik is not None and kanonik == mevcut_kanonik:
                return None, [
                    TuzakDugumu(
                        f"'{os.path.basename(kanonik)}' kendini yükleyemez: zaten çalışıyor.",
                        ipucu=KENDINI_YUKLEME_IPUCU,
                        satir=kd.satir, sutun=kd.sutun,
                    )
                ]
            if kanonik in aktif_yigin:
                raise TurCikarimHatasi(
                    "döngüsel 'kullan' derlemede desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            mevcut_bilgi = self.yuklenen_dosyalar.get(kanonik)
            if mevcut_bilgi is not None:
                return mevcut_bilgi, None

            from petek.belirtec import SozcukCozumleyici, kip_belirle
            from petek.ayristirici import SozdizimCozumleyici

            try:
                with open(bulunan_yol, "r", encoding="utf-8") as fh:
                    ham_kaynak = fh.read()
            except (OSError, UnicodeDecodeError) as hata:
                from petek.hata import dosya_hatasi
                mesaj, ipucu = dosya_hatasi("kovanı (modülü) okunamadı", hedef_str, hata)
                return None, [TuzakDugumu(mesaj, ipucu=ipucu, satir=kd.satir, sutun=kd.sutun)]
            alt_coz = SozcukCozumleyici(ham_kaynak, dosya_adi=bulunan_yol)
            norm_kaynak = alt_coz.kaynak_kod
            kip, _kip_satir = kip_belirle(norm_kaynak, dosya_adi=bulunan_yol)
            if kip == "sistem":
                raise TurCikarimHatasi(
                    "sistem kipi modülü eğitim derlemesinde desteklenmiyor",
                    satir=kd.satir, sutun=kd.sutun,
                )
            alt_bel = satirlari_dosyaya_bagla(alt_coz.belirtecleri_al(), bulunan_yol, norm_kaynak)
            alt_ayr = SozdizimCozumleyici(alt_bel, dosya_adi=bulunan_yol, kaynak_kod=norm_kaynak)
            alt_ast = alt_ayr.ayristir()
            self._ic_islevleri_cikar(alt_ast)
            yakala_degiskenlerini_yerellestir(alt_ast, self.degisken_gorunen_adlari, self.yakala_sayaci)

            alt_kaynak_id = self._kaynak_kaydet(bulunan_yol, norm_kaynak)
            self.modul_sayac += 1
            alt_mod_id = self.modul_sayac
            alt_onek = f"__pmod_{alt_mod_id}__"

            alt_tanimlar, alt_deyimler, alt_bilgi = self._dosya_genislet(
                alt_ast.deyimler, bulunan_yol, alt_mod_id, alt_kaynak_id, alt_onek, aktif_yigin | {kanonik}
            )
            blok = ModulBlokDugumu(alt_kaynak_id, alt_mod_id, alt_deyimler, satir=kd.satir, sutun=kd.sutun)
            self.modul_bloklari[alt_mod_id] = blok
            self.yuklenen_dosyalar[kanonik] = alt_bilgi
            hoisted_tanimlar.extend(alt_tanimlar)
            hoisted_tanimlar.append(blok)
            return alt_bilgi, None

        def cizim_kovani():
            """'kullan "çizim"': dosyası olmayan kovan; üyeleri yerleşik işlevlerdir."""
            bilgi = self.yuklenen_dosyalar.get("çizim")
            if bilgi is None:
                self.modul_sayac += 1
                bilgi = self.yuklenen_dosyalar["çizim"] = ModulBilgisi(self.modul_sayac, 0, "çizim", None, None)
                bilgi.uyeler = {ad: ("islev", ic_ad, None) for ad, ic_ad in CIZIM_KOVANI.items()}
                self.modul_bloklari[bilgi.mod_id] = blok = ModulBlokDugumu(0, bilgi.mod_id, [])
                hoisted_tanimlar.append(blok)
            return bilgi

        def onceki_adi_birak(ad, kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, yeni_bag=None):
            """Adı daha önce başka bir 'kullan' da getirdiyse o bağlantıyı siler: yorumlayıcıdaki gibi sonra yüklenen geçerlidir.
            Aynı kovanın aynı işlev/kalıp/modülünü yeniden bağlamak araya deyim ya da 'dene' girse de geçerlidir (tek örnek).
            Farklı tanımlara bağlanan 'kullan'ların arasına çalışan deyim ya da 'dene' girdiyse açıkça reddedilir.
            Dönüş: True ise aynı bağlama yinelenmektedir (mevcut koşullar korunabilir)."""
            if yeni_bag is not None:
                tur_y = yeni_bag[0]
                if tur_y == "modul" and ad in tum_moduller and tum_moduller[ad].mod_id == yeni_bag[1]:
                    return True
                if tur_y in ("islev", "kalip") and ad in tum_ciplak and tum_ciplak[ad][1] == yeni_bag[1]:
                    return True
            sira = baglama_sirasi.setdefault(ad, once_calisan[0])
            if (dene_icinde or sira != once_calisan[0]) and (ad in tum_moduller or ad in tum_ciplak or ad in kendi_deg):
                raise TurCikarimHatasi(
                    f"'{ad}' adını birden çok 'kullan' getiriyor, aralarında da çalışan bir satır ya da 'dene' var (derlemede desteklenmiyor)",
                    satir=kd.satir, sutun=kd.sutun,
                    ipucu="'kullan' satırlarını art arda yaz ya da kovanlardan birini başka bir takma adla yükle: kullan \"kovan\" k olarak",
                )
            for tablo in (aktif_mod, aktif_cip, tum_moduller, tum_ciplak, ad_kosullari):
                tablo.pop(ad, None)
            for kume in (aktif_kcip, tum_kosullu_ciplak, kendi_deg):
                kume.discard(ad)
            return False

        def kullan_genislet(kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod):
            alt_bilgi, tuzak = kullan_hedefini_yukle(kd)
            if tuzak is not None:
                return tuzak
            alt_mod_id = alt_bilgi.mod_id
            kisa_ad = alt_bilgi.kisa_ad

            cikti_deyimler = [ModulYukleDugumu(alt_mod_id, satir=kd.satir, sutun=kd.sutun)]
            kd.ortulen_yerlesikler = {}
            bayrak_gerekli = bool(dene_icinde or once_calisan[0])
            eklenen_bayraklar = set()

            def bayrak_ekle(anahtar):
                bid, atama = hazir_bayragi_al(anahtar, kd)
                if bid not in eklenen_bayraklar:
                    eklenen_bayraklar.add(bid)
                    cikti_deyimler.append(atama)
                return bid

            bag_ad = kd.takma_ad if kd.takma_ad else kisa_ad
            cizim_mi = alt_bilgi.dosya_yolu is None
            if cizim_mi and kd.takma_ad is None:
                # Üyeler takma adsız 'kullan'dan önce de aynı yerleşik işlevlerdir: yalnız dosyanın o ada daha önce verdiği değer değişir
                for u_ad in alt_bilgi.uyeler:
                    if u_ad in gecilen_adlar or u_ad in baglama_sirasi or u_ad in yakala_adlari:
                        raise TurCikarimHatasi(
                            f"'{u_ad}' adı bu 'kullan'dan önce de tanımlı, çizim kovanı onu yerleşik işleve çevirir (derlemede desteklenmiyor)",
                            satir=kd.satir, sutun=kd.sutun, ipucu="Kovanı takma adla yükle: kullan \"çizim\" ç olarak",
                        )
            elif kd.takma_ad is None:
                # Çıplak kullan: dışa aktarılan tüm üyeler doğrudan ana kapsama bağlanır (bag_ad hariç, o modül ad alanı olur)
                for u_ad, uye in alt_bilgi.uyeler.items():
                    if u_ad == bag_ad:
                        continue
                    if u_ad in yakala_adlari:
                        raise TurCikarimHatasi(
                            f"'yakala {u_ad}' bloğunda 'kullan' hata değişkeniyle aynı adlı bir öge aktarıyor (derlemede desteklenmiyor)",
                            satir=kd.satir, sutun=kd.sutun,
                            ipucu="Hata değişkenine başka bir ad ver ya da kovanı takma adla yükle: kullan \"kovan\" k olarak",
                        )
                    u_tur = uye[0]
                    if u_tur in ("islev", "kalip", "modul"):
                        if u_ad in dosya_adlari:
                            raise TurCikarimHatasi(
                                f"'{u_ad}' modül adı başka bir tanımla çakışıyor (derlemede desteklenmiyor)" if u_tur == "modul" else
                                f"'{u_ad}' adı hem modülden aktarılıyor hem başka bir tanımda kullanılıyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                            )
                        hedef_kimlik = uye[1].mod_id if u_tur == "modul" else uye[1]
                        ayni = onceki_adi_birak(
                            u_ad, kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip,
                            yeni_bag=(u_tur, hedef_kimlik),
                        )
                        alt_kos = alt_bilgi.kosullar.get(u_ad, ())
                        if ayni:
                            mevcut_kos = ad_kosullari.get(u_ad, ())
                            if mevcut_kos:
                                bid = bayrak_ekle((u_ad, u_tur, hedef_kimlik))
                                guvenli_mod.add(bid)
                        elif bayrak_gerekli:
                            bid = bayrak_ekle((u_ad, u_tur, hedef_kimlik))
                            ad_kosullari[u_ad] = (bid, *alt_kos)
                            guvenli_mod.add(bid)
                        elif alt_kos:
                            ad_kosullari[u_ad] = tuple(alt_kos)
                    if u_tur in ("islev", "kalip"):
                        aktif_cip[u_ad] = uye
                        tum_ciplak[u_ad] = uye
                        if yerlesik_norm(u_ad) in yerlesik_adlari():
                            kd.ortulen_yerlesikler[uye[1]] = u_ad
                    elif u_tur == "modul":
                        aktif_mod[u_ad] = uye[1]
                        tum_moduller[u_ad] = uye[1]
                    elif u_tur == "degisken":
                        _k, ic_ad = uye
                        if u_ad in kendi_isl_dugum or u_ad in kendi_kal_dugum:
                            raise TurCikarimHatasi(
                                f"'{u_ad}' değişkeni aynı adlı işlev, kalıp veya modülle çakışıyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                            )
                        if u_ad not in kendi_deg:
                            onceki_adi_birak(u_ad, kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip)
                            kendi_deg.add(u_ad)
                        baglama_sirasi.setdefault(u_ad, once_calisan[0])
                        hedef_ad = onek + u_ad
                        if onek:
                            self.ic_modul_sembolleri.add(hedef_ad)
                            self.degisken_gorunen_adlari[hedef_ad] = u_ad
                        kopya = DegiskenTanimDugumu(
                            hedef_ad,
                            DegiskenDugumu(ic_ad, satir=kd.satir, sutun=kd.sutun),
                            sabit=False, satir=kd.satir, sutun=kd.sutun,
                        )
                        cikti_deyimler.append(kopya)
                        if not dene_icinde:
                            sira, onceki = degisken_kopyalari.get(u_ad, (None, None))
                            if sira == once_calisan[0]:
                                dusen_kopyalar.add(id(onceki))
                            degisken_kopyalari[u_ad] = (once_calisan[0], kopya)
                    elif u_tur == "kosullu_degisken":
                        if u_ad in baglama_sirasi or u_ad in gecilen_adlar:
                            raise TurCikarimHatasi(
                                f"'{u_ad}' adı bu 'kullan'dan önce de tanımlı, yüklenen kovan ona yalnızca kimi durumda değer veriyor (derlemede desteklenmiyor)",
                                satir=kd.satir, sutun=kd.sutun,
                                ipucu="Kovanı takma adla yükle: kullan \"kovan\" k olarak",
                            )
                        aktif_kcip.add(u_ad)
                        tum_kosullu_ciplak.add(u_ad)

            # Modül ad alanı bağlama ('takma_ad' ya da çıplak kullanımda 'kisa_ad'; çizim kovanının iki yazımı da)
            for bag_ad in ("cizim", "çizim") if cizim_mi and kd.takma_ad is None else (bag_ad,):
                if bag_ad in dosya_adlari:
                    raise TurCikarimHatasi(
                        f"'{bag_ad}' adı hem modül hem değişken, işlev veya kalıp olarak kullanılamaz (derlemede desteklenmiyor)",
                        satir=kd.satir, sutun=kd.sutun,
                    )
                ayni_m = onceki_adi_birak(
                    bag_ad, kd, dene_icinde, aktif_mod, aktif_cip, aktif_kcip,
                    yeni_bag=("modul", alt_mod_id),
                )
                aktif_mod[bag_ad] = alt_bilgi
                tum_moduller[bag_ad] = alt_bilgi
                if ayni_m:
                    mevcut_kos = ad_kosullari.get(bag_ad, ())
                    if mevcut_kos:
                        bid = bayrak_ekle((bag_ad, "modul", alt_mod_id))
                        guvenli_mod.add(bid)
                elif bayrak_gerekli:
                    bid = bayrak_ekle((bag_ad, "modul", alt_mod_id))
                    ad_kosullari[bag_ad] = (bid,)
                    guvenli_mod.add(bid)
            return cikti_deyimler

        def ust_takma_kullan(kd, blok_guvenli_mod):
            """Üst düzeydeki bir koşul/döngü/seçim bloğu içindeki takma adlı 'kullan \"m\" k olarak' deyimini genişletir."""
            alt_bilgi, tuzak = kullan_hedefini_yukle(kd)
            if tuzak is not None:
                return tuzak
            bag_ad = kd.takma_ad
            alt_mod_id = alt_bilgi.mod_id
            if bag_ad in dosya_adlari:
                raise TurCikarimHatasi(
                    f"'{bag_ad}' adı hem modül hem değişken, işlev veya kalıp olarak kullanılamaz (derlemede desteklenmiyor)",
                    satir=kd.satir, sutun=kd.sutun,
                )
            ayni_m = onceki_adi_birak(
                bag_ad, kd, True, ust_aktif_mod, ust_aktif_cip, ust_aktif_kcip,
                yeni_bag=("modul", alt_mod_id),
            )
            ust_aktif_mod[bag_ad] = alt_bilgi
            tum_moduller[bag_ad] = alt_bilgi
            cikti_d = [ModulYukleDugumu(alt_mod_id, satir=kd.satir, sutun=kd.sutun)]
            if ayni_m:
                mevcut_kos = ad_kosullari.get(bag_ad, ())
                if mevcut_kos:
                    bid, atama = hazir_bayragi_al((bag_ad, "modul", alt_mod_id), kd)
                    cikti_d.append(atama)
                    blok_guvenli_mod.add(bid)
            else:
                bid, atama = hazir_bayragi_al((bag_ad, "modul", alt_mod_id), kd)
                cikti_d.append(atama)
                ad_kosullari[bag_ad] = (bid,)
                blok_guvenli_mod.add(bid)
            return cikti_d

        ust_aktif_mod = {}
        ust_aktif_cip = {}
        ust_aktif_kcip = set()

        # 2. Üst düzey (ve üst düzey dene) deyimlerini sırayla genişlet ve yeniden yaz
        def ust_blok_genislet(liste, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod):
            cikti = []
            for d in liste or ():
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, OrneklerDugumu)) and not dene_icinde:
                    gecilen_adlar.add(getattr(d, "ad", None))
                    continue  # dene içindeki tanım yerinde kalır: tek dosyadaki gibi açıkça reddedilir
                if isinstance(d, KullanDugumu):
                    cikti.extend(kullan_genislet(d, dene_icinde, aktif_mod, aktif_cip, aktif_kcip, guvenli_mod))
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
                    yakala_adlari.append(self.degisken_gorunen_adlari.get(d.hata_degiskeni, d.hata_degiskeni))
                    d.yakala_govde = ust_blok_genislet(d.yakala_govde, True, y_mod, y_cip, y_kcip, y_guv)
                    yakala_adlari.pop()

                    aktif_mod.update(d_mod)
                    aktif_mod.update(y_mod)
                    aktif_cip.update(d_cip)
                    aktif_cip.update(y_cip)
                    aktif_kcip.update(d_kcip | y_kcip)
                    cikti.append(d)
                    once_calisan[0] += 1
                    continue

                once_calisan[0] += 1
                gecilen_adlar.update(self._atanan_adlari_topla([d]))
                baglam_s = {
                    "mod_id": mod_id, "kaynak_id": kaynak_id, "onek": onek,
                    "moduller": aktif_mod, "ciplak": aktif_cip, "kosullu_ciplak": aktif_kcip,
                    "kendi_deg": kendi_deg, "kendi_isl": kendi_isl_harita, "kendi_kal": kendi_kal_harita,
                    "guvenli_mod": guvenli_mod, "ic_islev": False, "param_set": frozenset(),
                    "ad_kosullari": ad_kosullari, "nokta_cagrilari": nokta_cagrilari,
                    "kullan_yukle": kullan_hedefini_yukle, "ust_takma_kullan": ust_takma_kullan,
                    "fn_moduller": fn_moduller,
                }
                yeni_s, _ty, _by = self._deyimleri_yeniden_yaz([d], baglam_s, frozenset(), frozenset())
                cikti.extend(yeni_s)
            return cikti

        calisan_deyimler = ust_blok_genislet(deyimler, False, ust_aktif_mod, ust_aktif_cip, ust_aktif_kcip, kesin_moduller)
        calisan_deyimler = [d for d in calisan_deyimler if id(d) not in dusen_kopyalar]

        # 3. Dosyanın kendi üst düzey işlev ve kalıplarını dosya geneli modül bağlamıyla yeniden yaz
        fn_guvenli_mod = set()
        baglam_tanim = {
            "mod_id": mod_id, "kaynak_id": kaynak_id, "onek": onek,
            "moduller": tum_moduller, "ciplak": tum_ciplak, "kosullu_ciplak": tum_kosullu_ciplak,
            "kendi_deg": kendi_deg, "kendi_isl": kendi_isl_harita, "kendi_kal": kendi_kal_harita,
            "guvenli_mod": fn_guvenli_mod, "ic_islev": False, "param_set": frozenset(),
            "ad_kosullari": ad_kosullari, "nokta_cagrilari": nokta_cagrilari,
            "kullan_yukle": kullan_hedefini_yukle, "ust_takma_kullan": ust_takma_kullan,
            "fn_moduller": fn_moduller,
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
        self._nokta_cagrilarini_notla(nokta_cagrilari, ad_kosullari, tum_ciplak)
        tanimdan_once_kullanimi_denetle(deyimler, onek)

        # 4. Bu dosya bir modülse canlı değişkenleri ve ModulBilgisi'ni üret (artık snap kopyası yok)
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
                    bilgi.uyeler[v] = ("degisken", ic_ad)
                else:
                    bilgi.uyeler[v] = ("kosullu_degisken", ic_ad)
            for orijinal_ad, fn in kendi_isl_dugum.items():
                bilgi.uyeler[orijinal_ad] = ("islev", fn.ad, fn)
            for orijinal_ad, kal in kendi_kal_dugum.items():
                bilgi.uyeler[orijinal_ad] = ("kalip", kal.ad, kal)
            for orijinal_ad, uye in tum_ciplak.items():
                bilgi.uyeler.setdefault(orijinal_ad, uye)
            for m_ad, alt_b in tum_moduller.items():
                bilgi.uyeler[m_ad] = ("modul", alt_b)
            for ad in ad_kosullari:
                bekleyen = self._bekleyen_moduller(ad, ad_kosullari, kesin_moduller)
                if bekleyen:
                    bilgi.kosullar[ad] = tuple(bekleyen)

        # 5. Kapsam yalıtımı, UFCS ve öneri tablolarını kaydet
        kendi_kuresel_kume = {onek + v for v in kendi_deg}
        for mb in (*tum_moduller.values(), *fn_moduller):
            kendi_kuresel_kume.update(self._modul_tum_degiskenleri(mb))
        self.modul_adlari_haritasi[mod_id] = kendi_kuresel_kume

        ufcs_h = {}
        if mod_id != 0:
            for ad in (*kendi_isl_dugum, *kendi_kal_dugum, *kendi_deg):
                ufcs_h[ad] = onek + ad
        for ad, uye in tum_ciplak.items():
            ufcs_h.setdefault(ad, uye[1])
        self.modul_ufcs_haritasi[mod_id] = ufcs_h

        self.modul_aday_gorunen[mod_id] = (
            set(kendi_deg)
            | set(kendi_isl_dugum)
            | set(kendi_kal_dugum)
            | set(tum_moduller)
            | set(tum_ciplak)
        )
        self.modul_kullan_adlari[mod_id] = set(tum_moduller) | set(tum_ciplak)
        self.modul_ad_kosullari[mod_id] = ad_kosullari

        return hoisted_tanimlar + kendi_tanimlar, calisan_deyimler, bilgi

    def _modulleri_genislet(self):
        """Ana programdaki 'kullan' deyimlerini genişletir (her gerçek dosya program başına tek örnek)."""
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
        """Tür çıkarımını yürütür."""
        eski_tc = DEGISIM.tc
        DEGISIM.tc = self
        try:
            return self._cikar()
        finally:
            DEGISIM.tc = eski_tc

    def _ic_islevleri_cikar(self, ast):
        ari_deyimlerini_hazirla(ast)
        suresince_bloklarini_indir(ast, self.degisken_gorunen_adlari, self.suresince_sayaci)
        blok_islevlerini_cikar(ast, self.degisken_gorunen_adlari, self._atanan_adlari_topla, self.ic_islev_sayaci, erken_kullanilanlar)
        self.dongu_ic_adlari |= ic_islevleri_cikar(ast, self.degisken_gorunen_adlari, self._atanan_adlari_topla, self.ic_islev_sayaci)

    def _cikar(self):
        """
        Tür çıkarımını yürütür:
        0. Üst düzey 'kullan' modülleri genişletilir ve bağlanır.
        1. Desteklenmeyen yapılar reddedilir; işlev/kalıp tanımları ve modül adları toplanır.
        2. Ana program (ve çağrılan işlev/metot örnekleri) hiçbir tür değişmeyene dek yeniden analiz edilir.
        3. Kesin tur: hatalar yükseltilir, notlar son türlerle yazılır.
        4. Kullanılmayan işlev örnekleri atılır; bilinmeyen türler tam sayılır.
        """
        self._ic_islevleri_cikar(self.ast)
        yakala_degiskenlerini_yerellestir(self.ast, self.degisken_gorunen_adlari, self.yakala_sayaci)
        self._modulleri_genislet()
        self.arilar = isinstance(self.ast, ProgramDugumu) and any(ari_olabilir_mi(s) for _dosya, s in self.kaynak_dosyalari) \
            and arilari_indir(self.ast, self._atanan_adlari_topla, self.degisken_gorunen_adlari,
                              lambda ad: yerlesik_norm(ad) in yerlesik_adlari(), yerlesik_norm, TurCikarimHatasi)
        self.dongu_ic_adlari |= islev_yerellerini_ayir(self.ast, self.degisken_gorunen_adlari, self._atanan_adlari_topla)
        self.dongu_ic_adlari |= dongu_degiskenlerini_ayir(self.ast, self.degisken_gorunen_adlari, self.modul_kullan_adlari)
        yeni_sozdizimini_indirge(self.ast, sozlesmesiz=self.sozlesmesiz)
        if self.modul_sayac:
            # Bu geçişlerin yüklenen dosyaların üst düzeyinde ürettiği iç adlar ($yN_h, $dN_x, $çN, $sN) orada görünür
            self.ic_modul_sembolleri.update(
                ad for ad in self._atanan_adlari_topla(self.ast.deyimler) if ad.startswith("$"))
            self.ic_modul_sembolleri.update(d.ad for d in self.ast.deyimler if getattr(d, "gizli", False))  # arilar.py
        desteklenmeyen_yapilari_denetle(self.ast)
        if isinstance(self.ast, ProgramDugumu):
            tanimdan_once_kullanimi_denetle(self.ast.deyimler)

        for d in self.ast.deyimler:
            if isinstance(d, IslevTanimDugumu):
                if d.ad in self.islev_tanimlari:
                    raise TurCikarimHatasi(f"'{d.ad}' işlevi birden fazla kez tanımlanamaz (derlemede desteklenmiyor)", satir=d.satir)
                self.islev_tanimlari[d.ad] = d
        self._kaliplari_kaydet()
        self._alicisiz_metotlari_kaydet()
        self.modul_adlari = self._atanan_adlari_topla(self.ast.deyimler)
        cakisan = set(self.kalip_bilgileri) & self.modul_adlari
        if cakisan:
            ad = sorted(cakisan)[0]
            raise TurCikarimHatasi(f"'{ad}' hem kalıp hem değişken olarak kullanılamaz", satir=self.kalip_bilgileri[ad].dugum.satir)
        cakisan_islev = set(self.islev_tanimlari) & self.modul_adlari
        if cakisan_islev:
            ad = sorted(cakisan_islev)[0]
            raise TurCikarimHatasi(f"'{ad}' hem işlev hem değişken olarak kullanılamaz (derlemede desteklenmiyor)", satir=self.islev_tanimlari[ad].satir)

        # Bir işlev programı bitirebiliyorsa ana programın her deyimi koşulludur (bkz. _cikabilir_mi)
        self._islevde_cikis_var = any(
            isinstance(x, IslevCagrisiDugumu) and yerlesik_norm(getattr(x.hedef, "ad", "")) == "cikis"
            for d in self.ast.deyimler if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)) for x in _dugumleri_gez(d))

        # 1. aşama: türü bilinmeyen argümanlı çağrılar bekletilir (geçici örnek açılmaz).
        # 2. aşama: sabit noktada hâlâ bilinmeyen (yalnız boş listeden gelen) argümanlar tam sayılır.
        for asama in (False, True):
            self.bilinmeyen_tam = asama
            for _ in range(self.AZAMI_TUR):
                once = DEGISIM.sayi
                self._tur_calistir()
                if DEGISIM.sayi == once:
                    break
            else:
                raise TurCikarimHatasi("türler kararlı hale gelmedi (çok fazla tür genişlemesi)")

        self.kesin = True
        self.bekleyen_kesin = None
        once = DEGISIM.sayi
        self._tur_calistir()
        if self.bekleyen_kesin is not None:
            # Kesin turda başka hiçbir hata çıkmadı: türler tutarlı, bu satır yorumlayıcıda da hata verir
            raise self.bekleyen_kesin
        if DEGISIM.sayi != once:
            raise TurCikarimHatasi("türler kesin turda değişti (iç hata)")

        self.islev_ornekleri = {k: v for k, v in self.islev_ornekleri.items() if k in self.kullanilan_ornekler}
        self.kisa_ornekleri = {k: v for k, v in self.kisa_ornekleri.items() if k in self.kullanilan_kisa_ornekleri and not v.reddedildi}
        self._sonlandir()
        self._atama_analizi()
        return self

    def _tur_calistir(self):
        self.tur_no += 1
        self.hatalar = []
        self.denetlenecek_retler = []
        self.kullanilan_ornekler = set()
        self.kullanilan_kisa_ornekleri = set()
        self.kullanilan_kaliplar = set()
        self.aktif_islev_ornegi = None
        self.aktif_kisa_ornegi = None
        self.aktif_modul_id = 0
        self.ic_kapsamlar = []
        self.tuzak_uyarilari = {}
        self.kosullu = True
        self._kalip_alan_varsayilanlarini_analiz_et()
        self.kosullu = self._islevde_cikis_var
        self._govde_analiz_et([d for d in self.ast.deyimler if not isinstance(d, (IslevTanimDugumu, KalipTanimDugumu))], kes=False, kosullu=False)
        self.kosullu = True
        self._islev_kaynaklarini_analiz_et()

    def _islev_kaynaklarini_analiz_et(self):
        """Kullanılan tüm IslevImzaHucresi kaynaklarını (kısa işlevler ve değer olarak geçilen adlı işlevler) analiz eder."""
        islenen = set()
        degisti = True
        while degisti:
            degisti = False
            self._yerlesik_bicimlerini_analiz_et()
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
                if k.eksikler:
                    for tur_k, ko in canli:
                        if tur_k != "kisa" or (id(k), ko, "varsayilan") in islenen:
                            continue
                        islenen.add((id(k), ko, "varsayilan"))
                        try:
                            self._kisa_varsayilanlari_analiz_et(ko, k)
                        except TurCikarimHatasi as h:
                            if self.kesin:
                                raise
                            self.hatalar.append(h)
                p_turler = [ph.coz() for ph in k.param_hucreleri]
                if any(self._bilinmiyor_mu(t) for t in p_turler):
                    continue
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
                            k.donus_hucresi.kat(ornek.donus_turu, nesne)
                        else:
                            try:
                                ornek = self._ornek_al(nesne, p_turler, nesne)
                                k.donus_hucresi.kat(ornek.donus_turu, nesne)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)
                    elif tur_k == "bagli_metot":
                        kb_bm, fn_bm = nesne
                        if self.kesin:
                            ornek = self._metot_ornek_al(kb_bm, fn_bm, p_turler, fn_bm, kurucu_mu=False)
                            k.donus_hucresi.kat(ornek.donus_turu, fn_bm)
                        else:
                            try:
                                ornek = self._metot_ornek_al(kb_bm, fn_bm, p_turler, fn_bm, kurucu_mu=False)
                                k.donus_hucresi.kat(ornek.donus_turu, fn_bm)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)
                    elif tur_k == "kisa":
                        if getattr(nesne.dugum, "yerlesik_bicimi", None) is not None:
                            self._yerlesik_bicimini_coz(nesne, p_turler, k)
                        elif self.kesin:
                            self._kisa_islev_analiz_et(nesne, p_turler)
                            k.donus_hucresi.kat(nesne.donus_turu, nesne.dugum)
                        else:
                            try:
                                self._kisa_islev_analiz_et(nesne, p_turler)
                                k.donus_hucresi.kat(nesne.donus_turu, nesne.dugum)
                            except TurCikarimHatasi as h:
                                self.hatalar.append(h)

    def _yerlesik_bicimini_coz(self, ko, p_turler, kok):
        """Yerleşiğin bir çağrı biçimi: bu argümanlarla derlenmiyorsa atılır, öyle çağrılırsa program çalışırken açıkça durur."""
        eski, self.uyarisiz_dal, ko.reddedildi = self.uyarisiz_dal, True, False
        try:
            self._kisa_islev_analiz_et(ko, p_turler)
            kok.donus_hucresi.kat(ko.donus_turu, ko.dugum)
        except TurCikarimHatasi:
            ko.reddedildi = True
        finally:
            self.uyarisiz_dal = eski

    def _kisa_varsayilanlari_analiz_et(self, ko, kok):
        """Kısa işlevin çağrılarda verilmeyen parametrelerinin varsayılanları: işlevin oluşturulduğu ortamda (kendi
        parametreleri görünmeden) her çağrıda hesaplanır."""
        islev_degeri = getattr(ko.dugum, "islev_degeri", None)
        eski = (self.aktif_islev_ornegi, self.aktif_kisa_ornegi, self.ic_kapsamlar, self.aktif_modul_id)
        try:
            kb = getattr(ko.dugum, "kalip_degeri", None)
            for i in sorted(kok.eksikler):
                d = ko.dugum.varsayilanlar.get(ko.dugum.parametreler[i])
                if d is None:
                    if kb is not None and kb.kurucu is None:  # alan başlangıç değerinde kalır
                        kok.param_hucreleri[i].kat(kb.alan_turleri.get(kb.bildirilen_alan_adlari[i], BosTur()), ko.dugum)
                    continue
                if islev_degeri is not None:
                    t = self._varsayilan_turu(d)
                else:
                    self.aktif_islev_ornegi, self.aktif_kisa_ornegi = self._dis_islev_ornegi(ko), ko
                    self.ic_kapsamlar = list(ko.dis_ic_cerceveler)
                    self.aktif_modul_id = getattr(ko.dugum, "modul_id", 0)
                    t = self._ifade_analiz_et(d)
                    self._deger_tasiyabilir_mi(t, d)
                    self.kullanilan_kisa_varsayilanlar.add(id(d))
                kok.param_hucreleri[i].kat(t, d)
        finally:
            self.aktif_islev_ornegi, self.aktif_kisa_ornegi, self.ic_kapsamlar, self.aktif_modul_id = eski

    def _kisa_islev_analiz_et(self, kisa_ornegi, param_turleri):
        if kisa_ornegi.cozuluyor or kisa_ornegi.analiz_turu == self.tur_no:
            return
        kisa_ornegi.analiz_turu = self.tur_no
        eski_islev = self.aktif_islev_ornegi
        eski_kisa = self.aktif_kisa_ornegi
        eski_ic = self.ic_kapsamlar
        eski_mod = self.aktif_modul_id
        eski_dt = self._aktif_dondur_turleri
        if getattr(kisa_ornegi.dugum, "yerlesik_degeri", None) and any(isinstance(belkisiz(t), IslevTur) for t in param_turleri):
            # İçeride çağırdığı işlevden sonra hatanın yerini (P_CAGRI_YERI) ancak çalışma anı çağrısı geri yükler
            degere_cevir(kisa_ornegi.imza, kisa_ornegi.dugum)
            return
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
                donus = dt if donus is None else tur_birlestir_degerle(donus, dt, dugum=kisa_ornegi.dugum)
            if donus is not None:
                if not ayni_tur(kisa_ornegi.donus_turu, donus):
                    kisa_ornegi.donus_turu = donus
                    DEGISIM.sayi += 1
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
        for o in self.islev_ornekleri.values() if self.statik_kosul_var else ():
            o.yerel_turler.update((ad, TamTur()) for ad in sorted(self._olu_yereller(o)))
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
                belirsiz_param = any(self._bilinmiyor_mu(ph.coz()) for ph in k.param_hucreleri)
                if tur_k == "adli":
                    if belirsiz_param:
                        it = IslevTur(k)
                        self.adli_islev_referanslari.setdefault((nesne.ad, it.etiket()), (nesne, None, it))
                        continue
                    p_turler = tuple(ph.coz() for ph in k.param_hucreleri)
                    etiketler = tuple(t.etiket() for t in p_turler)
                    ornek = self.islev_ornekleri.get((nesne.ad, etiketler))
                    if ornek is not None:
                        it = IslevTur(k)
                        self.adli_islev_referanslari[(nesne.ad, it.etiket())] = (nesne, ornek, it)
                elif tur_k == "bagli_metot":
                    kb_bm, fn_bm = nesne
                    if belirsiz_param:
                        it = IslevTur(k)
                        self.bagli_metot_referanslari.setdefault((kb_bm.ad, fn_bm.ad, it.etiket()), (kb_bm, fn_bm, None, it))
                        continue
                    p_turler = tuple(ph.coz() for ph in k.param_hucreleri)
                    tam_etiketler = (KalipTur(kb_bm.ad, kb_bm).etiket(),) + tuple(t.etiket() for t in p_turler)
                    ornek = self.islev_ornekleri.get((f"{kb_bm.ad}.{fn_bm.ad}", tam_etiketler))
                    if ornek is not None:
                        it = IslevTur(k)
                        self.bagli_metot_referanslari[(kb_bm.ad, fn_bm.ad, it.etiket())] = (kb_bm, fn_bm, ornek, it)

    def _govde_analiz_et(self, deyimler, dondur_turleri=None, kes=True, kosullu=True):
        """kes: türden bilinen bir koşul yüzünden hep çıkan deyimden (sonrasi_olu) sonrası çözümlenmez. kosullu: gövde
        (dal, döngü, 'dene') çalışmayabilir; işlevin kendi gövdesi çağrıldığı yer kadar koşulludur."""
        eski = self.kosullu
        self.kosullu = eski or kosullu
        try:
            self._deyimleri_analiz_et(deyimler, dondur_turleri, kes)
        finally:
            self.kosullu = eski

    def _deyimleri_analiz_et(self, deyimler, dondur_turleri, kes):
        for d in deyimler or ():
            if self.kesin:
                self._deyim_analiz_et(d, dondur_turleri)
            else:
                try:
                    self._deyim_analiz_et(d, dondur_turleri)
                except TurCikarimHatasi as h:
                    self.hatalar.append(h)
            if kes and self.statik_kosul_var and isinstance(d, (EgerDugumu, SecimDugumu, DeneDugumu, SurekliTekrarlaDugumu)):
                notlar = self.aktif_islev_ornegi.notlar if self.aktif_islev_ornegi is not None else None
                olu = _kesin_cikar_mi([d], notlar, atlama=True) and not _kesin_cikar_mi([d], notlar, atlama=True, statik=False)
                self._not(d, "sonrasi_olu", olu)
                if olu:
                    return
            if not self.kosullu and self._cikabilir_mi(d):
                self.kosullu = True  # sonraki deyimlere hiç sıra gelmeyebilir

    def _birakma_analiz_et(self, d):
        """'süresince' bloğu bitince kaynağın 'bırakılınca' metodu argümansız çağrılır; bu metodu olmayan değere bir şey
        yapılmaz. "birakma_dallari": [(kalıp, alıcının yer tutucusu, çağrı)], kaynağın olabileceği kalıplar için."""
        ic = belkisiz(self._ifade_analiz_et(d.kaynak))
        kaliplar = [self.kalip_bilgileri[ic.ad]] if isinstance(ic, KalipTur) else self._deger_adaylari() if isinstance(ic, DegerTur) else ()
        onbellek = getattr(d, "_birakma_sentetik", None)
        if onbellek is None:
            onbellek = d._birakma_sentetik = {}
        dallar = []
        for kb in kaliplar:
            ad = next((a for a in BIRAKMA_ADLARI if a in kb.metotlar), None)
            if ad is None:
                continue
            if kb.ad not in onbellek:
                yer = {"satir": d.satir, "sutun": d.sutun}
                alici = OrtaklikGeciciDugumu(**yer)
                onbellek[kb.ad] = alici, IslevCagrisiDugumu(NitelikErisimDugumu(alici, ad, **yer), [], **yer)
            alici, cagri = onbellek[kb.ad]
            for alan in ("ortaklik_gecici_tur", "cikarilan_tur"):
                self._not(alici, alan, ic if isinstance(ic, KalipTur) else KalipTur(kb.ad, kb))
            if isinstance(ic, KalipTur):
                self._ifade_analiz_et(cagri)
            else:
                self._kosullu_analiz(cagri)
            dallar.append((kb, alici, cagri))
        self._not(d, "birakma_dallari", dallar)

    def _cikabilir_mi(self, d):
        """Deyim içinde gövdeyi ya da programı bitirebilecek bir şey (döndür, kır, devam, çıkış, hata_fırlat) var mı?"""
        sonuc = self._cikis_onbellegi.get(d)
        if sonuc is None:
            sonuc = self._cikis_onbellegi[d] = _cikis_iceriyor(d)
        return sonuc

    def _dallari_analiz_et(self, d, sonuc_al, govde_analiz_et):
        """Zincirin koşulları sırayla çözümlenir (sonuc_al); türü yüzünden çalışmayacak dalların gövdesine bakılmaz."""
        dallar, varsayilan = _deyim_dallari(d) if isinstance(d, (EgerDugumu, SecimDugumu)) else (d.dallar, d.varsayilan)
        for i, (kosul, govde) in enumerate(dallar):
            sonuc = self._kosullu_analiz(kosul, sonuc_al) if i else sonuc_al(kosul)  # sonraki koşula sıra gelmeyebilir
            if sonuc is not False:
                govde_analiz_et(govde)
            if sonuc is True:
                return
        govde_analiz_et(varsayilan)

    # ------------------------------------------------------------------
    # Türden bilinen koşullar: 'metin_mi(x)', 'tür(x) == "dizi"', 'x == boş' gibi bir sınamanın sonucu o örnekte türden
    # belliyse çalışmayacak dal çözümlenmez ve üretilmez (yorumlayıcı da o dala hiç girmez). Koşul yine hesaplanır.
    # ------------------------------------------------------------------

    def _statik_kosul(self, e):
        """Çözümlenmiş koşulun türden bilinen sonucu (True/False); çalışma anında belli olacaksa None."""
        if isinstance(getattr(e, "cikarilan_tur", None), BosDegerTur):
            return False  # hep boş olan değer koşulda yanlış sayılır
        if isinstance(e, TekTerimliIslemDugumu) and e.islec in ("değil", "degil", "!"):
            ic = self._statik_kosul(e.ifade)
            return None if ic is None else not ic
        if isinstance(e, IkiTerimliIslemDugumu):
            if e.islec in ("ve", "veya"):
                durduran = e.islec == "veya"
                sol = self._statik_kosul(e.sol)
                if sol is durduran:
                    return durduran
                sag = self._statik_kosul(e.sag)
                return sag if sag is durduran or sol is not None else None
            if e.islec in ("==", "!="):
                esit = self._statik_esitlik(e.sol, e.sag)
                return None if esit is None else esit is (e.islec == "==")
            return None
        if isinstance(e, IcindeDugumu):
            ad = self._statik_metin(e.eleman)
            if ad is None or not isinstance(e.koleksiyon, ListeDugumu) or not all(isinstance(x, MetinDugumu) for x in e.koleksiyon.elemanlar):
                return None
            return any(x.deger == ad for x in e.koleksiyon.elemanlar) is not bool(e.degil)
        if isinstance(e, IslevCagrisiDugumu):
            ct = getattr(e, "cagri_turu", None)
            if ct not in ("yerlesik_tam_mi", "yerlesik_bos_mu") and ct not in _TUR_SINAMALARI:
                return None
            tur = getattr(self._tek_arguman(e), "cikarilan_tur", None)
            adlar = olasi_tur_adlari(tur)
            if adlar is None:
                return None
            if ct == "yerlesik_tam_mi":
                return True if isinstance(tur, TamTur) else False if adlar.isdisjoint(("sayı", "kesir")) else None
            if ct == "yerlesik_bos_mu":
                return True if adlar == {"boş"} else False if adlar.isdisjoint(("boş", "metin", "dizi", "sözlük", "küme")) else None
            return self._kume_sinamasi(adlar, _TUR_SINAMALARI[ct])
        return None

    @staticmethod
    def _kume_sinamasi(adlar, aranan):
        return True if adlar <= aranan else False if adlar.isdisjoint(aranan) else None

    @staticmethod
    def _tek_arguman(e):
        """Tek argümanlı yerleşik çağrısının argümanı: f(x), x.f() ya da f(ad: x)."""
        konumsal = getattr(e, "yerlesik_argumanlari", None)
        if konumsal is None:
            konumsal = ([e.hedef.hedef] if isinstance(e.hedef, NitelikErisimDugumu) else []) + list(e.argumanlar)
        return konumsal[0] if len(konumsal) == 1 else None

    def _tur_cagrisi_mi(self, e):
        return isinstance(e, IslevCagrisiDugumu) and getattr(e, "cagri_turu", None) == "yerlesik_tur"

    def _statik_esitlik(self, sol, sag):
        """'==' sonucunun türden bilineni: 'tür(x) == "metin"' (ya da türü tutan değişkenle) ve 'x == boş'."""
        for a, b in ((sol, sag), (sag, sol)):
            if isinstance(b, BosDugumu):
                adlar = olasi_tur_adlari(getattr(a, "cikarilan_tur", None))
                return None if adlar is None else self._kume_sinamasi(adlar, {"boş"})
            if isinstance(b, MetinDugumu):
                if self._tur_cagrisi_mi(a):
                    adlar = olasi_tur_adlari(getattr(self._tek_arguman(a), "cikarilan_tur", None))
                    return None if adlar is None else self._kume_sinamasi(adlar, {b.deger})
                ad = self._statik_metin(a)
                return None if ad is None else ad == b.deger
        return None

    def _statik_metin(self, e):
        """'tür(x)' çağrısının ya da onu tutan, tek yerde atanan değişkenin derleme anında bilinen değeri; yoksa None."""
        if self._tur_cagrisi_mi(e):
            return tur_adi_sabiti(getattr(self._tek_arguman(e), "cikarilan_tur", None))
        if isinstance(e, DegiskenDugumu):
            kapsam = self._sabit_metin_kapsami(e.ad)
            return self.sabit_metinler.get((kapsam, e.ad)) if kapsam is not False else None
        return None

    def _sabit_metni_isle(self, ad, deger):
        """'t = tür(x)': t bütün programda ya da işlevinde yalnız burada bağlanıyorsa değeri izlenir."""
        kapsam = self._sabit_metin_kapsami(ad) if self._tur_cagrisi_mi(deger) else False
        if kapsam is False:
            return
        yeni = self._statik_metin(deger)
        if self.sabit_metinler.get((kapsam, ad)) != yeni:
            self.sabit_metinler[(kapsam, ad)] = yeni
            DEGISIM.sayi += 1

    def _sabit_metin_kapsami(self, ad):
        """Tek bir yerde bağlanan adın kapsamı: işlev örneği ya da (küresel ad) None; birden çok yerde bağlanıyorsa False."""
        ornek = self.aktif_islev_ornegi if self.aktif_kisa_ornegi is None else self._dis_islev_ornegi(self.aktif_kisa_ornegi)
        kok = None
        if ornek is not None:
            kok = ornek.orijinal_dugum
            mod_adlari = self.modul_adlari_haritasi.get(getattr(kok, "modul_id", 0), self.modul_adlari) if self.modul_sayac else self.modul_adlari
            if ad in mod_adlari:
                ornek = kok = None  # küresel değişken: başka işlevler de yazabilir
            elif any(ad in getattr(ic, "yakalama", ()) for ic in self.islev_tanimlari.values()):
                return False
        sayilar = self._baglama_sayilari.get(kok)
        if sayilar is None:
            sayilar = self._baglama_sayilari[kok] = _baglama_sayilari(kok or [self.ast, *self.modul_bloklari.values()])
        return ornek if sayilar.get(ad) == 1 else False

    def _ic_islev_sahibi(self, fn, dugum):
        """Çağrılan iç işlevin (fn) içinde tanımlandığı işlevin örneği; yakalanan değişkenler kutuya alınır."""
        sahip = self.aktif_islev_ornegi if self.aktif_kisa_ornegi is None else self._dis_islev_ornegi(self.aktif_kisa_ornegi)
        etkin = sahip
        while sahip is not None and sahip.orijinal_dugum is not fn.ust_islev:
            sahip = sahip.ust_ornek
        if sahip is None:
            raise TurCikarimHatasi(f"iç işlev '{fn.gorunen_ad}' burada derlenemiyor", satir=getattr(dugum, "satir", None))
        for ad in fn.yakalama:
            tur = sahip.yerel_turler.get(ad)
            if tur is None:
                if any(re.sub(r"^__pmod_\d+__", "", k) == ad for k in sahip.kuresel_adlar):
                    raise TurCikarimHatasi(
                        f"iç işlev '{fn.gorunen_ad}': '{ad}' işlevin dışında da var; yerel olması için dıştaki işlevde "
                        f"'değişken {ad} = ...' yaz", satir=getattr(dugum, "satir", None))
                raise TurCikarimHatasi(
                    f"iç işlev '{fn.gorunen_ad}' burada kullanılırken '{ad}' değişkeninin değeri olmayabilir (derlemede desteklenmiyor)",
                    satir=getattr(dugum, "satir", None), ipucu=self._IC_ISLEV_IPUCU)
            kutu = sahip
            while ad in getattr(kutu.orijinal_dugum, "yakalama", ()):
                kutu = kutu.ust_ornek
            if ad not in kutu.kutulu_yereller:
                kutu.kutulu_yereller.add(ad)
                DEGISIM.sayi += 1
            if self.aktif_kisa_ornegi is not None:
                self._yakala_zinciri(self.aktif_kisa_ornegi, etkin, ad, tur)
        return sahip

    _IC_ISLEV_IPUCU = "Değişkenleri ve iç işlevleri, iç işlevi kullanmadan önce tanımla; ya da yorumlayıcıda çalıştır: petek program.bal"

    def _ornek_al(self, fn, arg_turleri, dugum):
        etiketler = tuple(self._ornek_etiket_anahtari(t) for t in arg_turleri)
        sahip = None
        if getattr(fn, "ust_islev", None) is not None:
            # İç işlev, dıştakinin her örneği için ayrı çözümlenir (yakaladığı değişkenlerin türleri onunkidir)
            sahip = self._ic_islev_sahibi(fn, dugum)
            etiketler = (f"u{self._sahip_nolari.setdefault(sahip.anahtar, len(self._sahip_nolari) + 1)}",) + etiketler
        anahtar = (fn.ad, etiketler)
        ornek = self.islev_ornekleri.get(anahtar)
        if ornek is None:
            ornek = IslevOrnegi(fn, arg_turleri, anahtar)
            if sahip is not None:
                ornek.ust_ornege_bagla(sahip)
            self.islev_ornekleri[anahtar] = ornek
            DEGISIM.sayi += 1
        else:
            # Aynı örneği kullanan bütün çağrılarda liste/sözlük/küme/işlev argümanı parametreyle aynı hücreyi paylaşır
            for p, a in zip(fn.parametreler, arg_turleri):
                if isinstance(belkisiz(a), (ListeTur, SozlukTur, KumeTur, IslevTur)):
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
            ornek.yerel_bildirimler = set(ornek.param_adlari) | ek_set | set(getattr(fn, "yakalama", ())) | self._atanan_adlari_topla(fn.govde, yalniz_bildirim=True)
            for p, t in zip(ornek.param_adlari, ornek.param_turleri):
                self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, p, t, fn.satir, fn)
            if ornek.ek_kendisi and ornek.kalip_bilgisi is not None:
                self._tabloya_isle(ornek.yerel_turler, ornek.yerel_satirlar, ornek.ek_kendisi, KalipTur(ornek.kalip_bilgisi.ad, ornek.kalip_bilgisi), fn.satir, fn)
            dondur_turleri = []
            eski_dt = self._aktif_dondur_turleri
            self._aktif_dondur_turleri = dondur_turleri
            try:
                self._govde_analiz_et(fn.govde, dondur_turleri, kosullu=False)
            finally:
                self._aktif_dondur_turleri = eski_dt
            if ornek.kurucu_mu:
                ornek.donus_hucresi.genislet(BosDegerTur())
            else:
                if not _kesin_cikar_mi(fn.govde, ornek.notlar):
                    dondur_turleri.append((BosDegerTur(), fn.satir))
                ornek.hic_donmez = not dondur_turleri
                if not dondur_turleri:
                    ornek.donus_hucresi.genislet(BosDegerTur())
                else:
                    for t, _s in dondur_turleri:
                        ornek.donus_hucresi.kat(t, None)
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
        if d is None or isinstance(d, (TuzakDugumu, ModulYukleDugumu, IcIslevIsaretiDugumu)):
            return

        if isinstance(d, ModulBlokDugumu):
            eski_mod = self.aktif_modul_id
            self.aktif_modul_id = d.mod_id
            try:
                self._govde_analiz_et(d.govde, dondur_turleri, kes=False, kosullu=False)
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
            self._sabit_metni_isle(d.ad, d.deger)
            if d.sabit:
                if self.aktif_islev_ornegi is None:
                    self.global_sabitler.add(d.ad)
                else:
                    self.yerel_sabitler.setdefault(self.aktif_islev_ornegi.ad, set()).add(d.ad)
            return

        if isinstance(d, AtamaDugumu):
            if self.kesin_tuzak_var:
                self._not(d, "kesin_tuzak", None)
                self._not(d, "hedef_tuzak", None)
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
                self._sabit_metni_isle(ad, d.deger)
                return
            if isinstance(d.hedef, IndeksErisimDugumu):
                hedef_turu = self._ifade_analiz_et(d.hedef.hedef)
                hedef_ic = belkisiz(hedef_turu)
                idx_turu = self._anahtar_islenen(d.hedef, "indeks", self._ifade_analiz_et(d.hedef.indeks), hedef_ic)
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
                        if kesin is not None and self.kosullu:
                            degerler = [d.deger] if d.islec == "=" else []  # 'x op= y' önce hedefi okur
                            for x in degerler:
                                self._ifade_analiz_et(x)
                            self._kesin_tuzak(d, kesin, [d.hedef.hedef, d.hedef.indeks, *degerler], "hedef_tuzak")
                            return
                        if kesin is None or not self.kesin:
                            raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {idx_turu} türü kullanılamaz", satir=d.satir)
                        self._ifade_analiz_et(d.deger)
                        self._kesin_hatayi_beklet(kesin)
                        return
                    kok = hedef_ic.hucre.kok()
                    kok.anahtar_hucre.kat(self._anahtar_turu(idx_turu, d), d)
                    sag = self._ifade_analiz_et(d.deger)
                    if d.islec == "=":
                        yeni = sag
                    else:
                        eski = hedef_ic.deger_turu
                        yeni = self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, d)
                        self._not(d, "bilesik_tur", yeni)
                    self._deger_tasiyabilir_mi(yeni, d)
                    kok.deger_hucre.kat(yeni, d)
                    return
                if isinstance(hedef_ic, DegerTur):
                    self._degere_kat(idx_turu, "sıra ya da anahtar", d)
                    deger_anahtar_turu(idx_turu)  # hedef sözlük de olabilir
                    sag = self._ifade_analiz_et(d.deger)
                    if d.islec == "=":
                        yeni = sag
                    else:
                        yeni = self._iki_terimli_islem_turu(DegerTur(), d.islec[:-1], sag, d)
                        self._not(d, "bilesik_tur", yeni)
                    self._degere_kat(yeni, "atanan öğe", d)
                    return
                if isinstance(hedef_ic, MetinTur) and d.islec != "=":
                    self._harf_islemi_analiz_et(d, hedef_turu)
                    return
                if not self._bilinmiyor_mu(hedef_ic) and not (
                        isinstance(hedef_ic, ListeTur) and (self._bilinmiyor_mu(belkisiz(idx_turu)) or isinstance(belkisiz(idx_turu), (*KESIRLI_SAYI_TURLERI, DegerTur)))):
                    from petek.calisma import sira_al, sira_ata
                    ret = TurCikarimHatasi(f"{idx_turu} türünde sıra ile {hedef_turu} türünde değere atama derlenemiyor", satir=d.satir)
                    if d.islec == "=":
                        self._ifade_analiz_et(d.deger)
                        self._kesin_deger_hatasi(d, lambda h, i: sira_ata(h, i, 0), [hedef_turu, idx_turu],
                                                 [d.hedef.hedef, d.hedef.indeks, d.deger], ret, alan="hedef_tuzak")
                    else:  # 'x op= y' önce hedefi okur
                        self._kesin_deger_hatasi(d, sira_al, [hedef_turu, idx_turu], [d.hedef.hedef, d.hedef.indeks], ret, alan="hedef_tuzak")
                    return
                self._tam_baglami(idx_turu, "Dizi sırası", d)
                sag = self._ifade_analiz_et(d.deger)
                if d.islec == "=":
                    yeni = sag
                else:
                    eski = hedef_ic.eleman_turu if isinstance(hedef_ic, ListeTur) else BosTur()
                    yeni = self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, d)
                    self._not(d, "bilesik_tur", yeni)
                self._deger_tasiyabilir_mi(yeni, d)
                if isinstance(hedef_ic, ListeTur):
                    hedef_ic.hucre.kat(yeni, d)
                return
            if isinstance(d.hedef, NitelikErisimDugumu):
                hedef_turu = self._ifade_analiz_et(d.hedef.hedef)
                hedef_ic = belkisiz(hedef_turu)
                self._not(d, "hedef_deger_kalip", False)  # işlevin öteki örneğinde çalışma anı değeri olabilir
                if isinstance(hedef_ic, DegerTur):
                    adaylar = self._deger_adaylari()
                    if adaylar:
                        self._deger_nitelik_atama_analiz_et(d, adaylar)
                        return
                    if self.kesin:
                        self._deger_nitelik_atama_analiz_et(d, adaylar)
                        return
                    if self.kalip_bilgileri:
                        self._ifade_analiz_et(d.deger)
                        return
                if not isinstance(hedef_ic, KalipTur):
                    if self._bilinmiyor_mu(hedef_ic) or isinstance(hedef_ic, BosDegerTur):
                        # Hep boş kalan alan (d.ust.ad = ...): çalışma anında yorumlayıcının hatası
                        self._ifade_analiz_et(d.deger)
                        return
                    self._nitelik_atama_hatasi(d, hedef_turu, TurCikarimHatasi(
                        f"nitelik ataması ('.{d.hedef.nitelik}') yalnızca kalıp nesnelerinde desteklenir, {hedef_turu} verildi", satir=d.satir))
                    return
                kb = self.kalip_bilgileri[hedef_ic.ad]
                alan = d.hedef.nitelik
                if kb.yerlesik_nesne and not alan.startswith("$"):
                    self._nitelik_atama_hatasi(d, hedef_turu, TurCikarimHatasi(
                        f"{kb.yerlesik_nesne} nesnesine alan eklenemez", satir=d.satir))
                    return
                if alan not in kb.alan_turleri:
                    if alan in kb.metotlar:
                        raise TurCikarimHatasi(f"'{kb.gorunen_ad}' nesnesine '{alan}' metoduyla aynı adlı alan ekleme derlemede "
                                               "henüz desteklenmiyor", satir=d.satir)
                    if d.islec != "=":
                        self._ifade_analiz_et(d.hedef)  # bileşik atama önce okur: yorumlayıcının nitelik hatası
                        return
                    self._alan_ekle(kb, alan)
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
            self._dallari_analiz_et(d, self._kosul_sonucu, lambda g: self._govde_analiz_et(g, dondur_turleri))
            return

        if isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
            if self._kosul_sonucu(d.kosul) is not isinstance(d, OlanaKadarDugumu):
                self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, KezTekrarlaDugumu):
            adet_turu = self._ifade_analiz_et(d.adet)
            try:
                self._tam_baglami(adet_turu, "Tekrar sayısı", d)
            except TurCikarimHatasi as h:
                from petek.calisma import tekrar_sayisi
                self._kesin_deger_hatasi(d, tekrar_sayisi, [adet_turu], [d.adet], h)
                return
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, SurekliTekrarlaDugumu):
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, IcinDugumu):
            sinirlar = [x for x in (d.baslangic, d.bitis, d.adim) if x is not None]
            turler = [self._ifade_analiz_et(x) for x in sinirlar]
            for tur, ne in zip(turler, ("Döngü başlangıcı", "Döngü bitişi", "Döngü adımı")):
                try:
                    self._tam_baglami(tur, ne, d)
                except TurCikarimHatasi as h:
                    from petek.calisma import aralik_degerleri
                    self._kesin_deger_hatasi(d, aralik_degerleri, turler, sinirlar, h)
                    return
            self._degiskene_tur_ata(d.degisken_adi, TamTur(), d.satir, dugum=d)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, HerDugumu):
            kol_turu = self._ifade_analiz_et(d.dizi_ifadesi)
            if self._hep_bos_kap_mi(kol_turu):
                self._not(d, "hep_bos_dongu", True)
                return
            self._not(d, "hep_bos_dongu", False)
            kol_ic = belkisiz(kol_turu)
            if isinstance(kol_ic, SozlukTur):
                if d.degisken_adi2:
                    self._degiskene_tur_ata(d.degisken_adi, kol_ic.anahtar_turu, d.satir, dugum=d)
                    self._degiskene_tur_ata(d.degisken_adi2, kol_ic.deger_turu, d.satir, dugum=d)
                else:
                    self._degiskene_tur_ata(d.degisken_adi, kol_ic.anahtar_turu, d.satir, dugum=d)
                self._govde_analiz_et(d.govde, dondur_turleri)
                return
            if isinstance(kol_ic, DegerTur):
                # Dizi, sözlük ya da metin olduğu çalışma anında belli olur: 'her x' öğe/anahtar/harf, 'her a, b' ikisi de değer
                for ad in ([d.degisken_adi, d.degisken_adi2] if d.degisken_adi2 else [d.degisken_adi]):
                    self._degiskene_tur_ata(ad, DegerTur(), d.satir, dugum=d)
                self._govde_analiz_et(d.govde, dondur_turleri)
                return
            if isinstance(kol_ic, MetinTur):
                elem_tur = MetinTur()  # metin üzerinde harf harf yineleme
            elif isinstance(kol_ic, (ListeTur, KumeTur)):
                elem_tur = kol_ic.eleman_turu  # kümede ekleme sırasıyla, anlık görüntü üzerinde
            elif self._bilinmiyor_mu(kol_ic):
                elem_tur = BosTur()
            else:
                from petek.calisma import gez
                self._kesin_deger_hatasi(d, gez, [kol_turu], [d.dizi_ifadesi], TurCikarimHatasi(
                    f"döngü koleksiyonu bir liste, sözlük ya da metin olmalıdır, {kol_turu} verildi", satir=d.satir))
                return
            if d.degisken_adi2:
                # Türü hiç belli olmayan kap sözlük de olabilir: anahtarı tam sayılmaz (bkz. bilinmeyen_bekler)
                ilk_tur = BosTur() if self.bilinmeyen_bekler and self._bilinmiyor_mu(kol_ic) else TamTur()
                self._degiskene_tur_ata(d.degisken_adi, ilk_tur, d.satir, dugum=d)
                self._degiskene_tur_ata(d.degisken_adi2, elem_tur, d.satir, dugum=d)
            else:
                self._degiskene_tur_ata(d.degisken_adi, elem_tur, d.satir, dugum=d)
            self._govde_analiz_et(d.govde, dondur_turleri)
            return

        if isinstance(d, SecimDugumu):
            hedef_turu = self._ifade_analiz_et(d.hedef)

            def durum_sonucu(durum):
                t = self._ifade_analiz_et(durum)
                self._esitlik_uyumu(hedef_turu, t, durum, ayrik_serbest=True)
                return self._statik_notla(durum, self._statik_esitlik(d.hedef, durum) if isinstance(durum, (MetinDugumu, BosDugumu)) else None)

            self._dallari_analiz_et(d, durum_sonucu, lambda g: self._govde_analiz_et(g, dondur_turleri))
            return

        if isinstance(d, SuresinceBlokDugumu):
            self._deyim_analiz_et(yakala_atamasi(d), dondur_turleri)
            self._birakma_analiz_et(d)
            self._govde_analiz_et(d.yakala_govde, dondur_turleri, kosullu=False)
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
            if not self.aktif_islev_ornegi.kurucu_mu and dondur_turleri is not None and not getattr(d.deger, "hic_donmez", False):
                dondur_turleri.append((val_tur, d.satir))
            return

        if isinstance(d, (KirDugumu, DevamDugumu)):
            return

        if isinstance(d, IfadeDeyimiDugumu):
            self._ifade_analiz_et(d.ifade)
            return

        if isinstance(d, IslevTanimDugumu):
            neden = getattr(getattr(self.aktif_islev_ornegi, "orijinal_dugum", None), "ic_ret", None)
            if neden:
                raise TurCikarimHatasi(f"iç içe işlev tanımı '{d.ad}' derlenemiyor: {neden}", satir=d.satir)
            if d.ad in self.kalip_bilgileri:
                raise TurCikarimHatasi(f"'{d.ad}' hem kalıp hem işlev olarak tanımlanıyor (derlemede desteklenmiyor)", satir=d.satir)
            raise TurCikarimHatasi("koşul, döngü ya da 'dene' içinde iç içe işlev tanımı derlemede henüz desteklenmiyor",
                                   satir=d.satir)

        raise TurCikarimHatasi(f"bu deyim derlemede henüz desteklenmiyor ({type(d).__name__})", satir=getattr(d, "satir", None))

    def _nitelik_atama_hatasi(self, d, hedef_turu, ret):
        """Kalıp nesnesi olmayan değerde 'x.ad = v' (d): sözlükte ve 'x.ad op= v' yazımında v hesaplanmadan durur."""
        from petek.calisma import NOKTA_ERISIMI_IPUCU, nitelik_al, nitelik_ata
        from petek.hata import CalismaZamaniHatasi
        alici, ad = d.hedef.hedef, d.hedef.nitelik
        alici_adi = self.degisken_gorunen_adlari.get(alici.ad, alici.ad) if isinstance(alici, DegiskenDugumu) else "sözlük"

        def dene(nesne):
            if isinstance(nesne, dict):
                raise CalismaZamaniHatasi(f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{ad}"] yaz.', ipucu=NOKTA_ERISIMI_IPUCU)
            if d.islec == "=":
                nitelik_ata(nesne, ad, 0)
            else:
                nitelik_al(nesne, ad)

        islenenler = [alici]
        if d.islec == "=" and not isinstance(belkisiz(hedef_turu), (SozlukTur, KayitSozlukTur)):
            self._ifade_analiz_et(d.deger)
            islenenler.append(d.deger)
        self._kesin_deger_hatasi(d, dene, [hedef_turu], islenenler, ret, alan="hedef_tuzak")

    def _deger_tasiyabilir_mi(self, tur, dugum):
        """Artık 'boş' dahil bütün türler birinci sınıf değer olarak taşınabilir."""
        return

    def _kosul_analiz_et(self, e):
        """Koşul: her tür doğruluk değeriyle kullanılabilir (boş, 0, "", [] yanlış sayılır). Koşuldaki 've'/'veya'
        yalnız doğruluk değeri olarak kullanıldığından işlenenlerin türü farklı olabilir ("x ve y > 2")."""
        if isinstance(e, IkiTerimliIslemDugumu) and e.islec in ("ve", "veya"):
            self._kosul_analiz_et(e.sol)
            if not self._kisa_devre(e):
                self._kosullu_analiz(e.sag, self._kosul_analiz_et)
            self._not(e, "cikarilan_tur", MantikTur())
            self._not(e, "kosul_baglami", True)
            return MantikTur()
        t = self._ifade_analiz_et(e)
        self._deger_tasiyabilir_mi(t, e)
        return t

    def _kosul_sonucu(self, e):
        """Koşulu çözümler; sonucu türden belliyse True/False, değilse None."""
        self._kosul_analiz_et(e)
        return self._statik_notla(e, self._statik_kosul(e))

    def _statik_notla(self, e, sonuc):
        self._not(e, "statik_kosul", sonuc)
        if sonuc is not None:
            self.statik_kosul_var = True
        return sonuc

    def _kisa_devre(self, e):
        """'ve'/'veya'da sol işlenenin sonucu türden belliyse: sağdakine hiç sıra gelmez (True, sağ üretilmez) ya da hep
        gelir (False); belli değilse None."""
        sol = self._statik_kosul(e.sol)
        durum = None if sol is None else sol is (e.islec == "veya")
        self._not(e, "kisa_devre", durum)
        return durum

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
        if isinstance(sol_ic, (*KESIRLI_SAYI_TURLERI, MantikTur)) and isinstance(sag_ic, (*KESIRLI_SAYI_TURLERI, MantikTur)):
            return  # doğru 1'e, yanlış 0'a eşittir
        if isinstance(sol_ic, DegerTur) or isinstance(sag_ic, DegerTur):
            diger = sag_ic if isinstance(sol_ic, DegerTur) else sol_ic
            if deger_olabilir_mi(diger):
                degere_cevir(diger, dugum)
                return
            raise TurCikarimHatasi(f"çalışma anı değeri ile {diger} derlemede karşılaştırılamaz", satir=getattr(dugum, "satir", None),
                                   ipucu="Değeri önce sayı(...) ya da metin(...) ile dönüştür.")
        if isinstance(sol_ic, MetinTur) and isinstance(sag_ic, MetinTur):
            return
        if isinstance(sol_ic, ListeTur) and isinstance(sag_ic, ListeTur):
            self._esitlik_uyumu(sol_ic.eleman_turu, sag_ic.eleman_turu, dugum, ayrik_serbest)
            return
        if isinstance(sol_ic, KumeTur) and isinstance(sag_ic, KumeTur):
            self._kumeleri_birlestir(sol_ic, sag_ic, dugum)
            return
        if isinstance(sol_ic, SozlukTur) and isinstance(sag_ic, SozlukTur):
            sa, ga = sol_ic.anahtar_turu, sag_ic.anahtar_turu
            if not (self._bilinmiyor_mu(sa) or self._bilinmiyor_mu(ga)) and (
                    self._kesin_ayrik_mi(sa, ga) or isinstance(belkisiz(sa), MantikTur) is not isinstance(belkisiz(ga), MantikTur)):
                sol_ic.hucre.kok().anahtar_hucre.kat_birlestir(sag_ic.hucre.kok().anahtar_hucre, dugum)  # {1: 2} == {"a": 2}
            else:
                self._esitlik_uyumu(sa, ga, dugum)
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
        if ayrik_serbest and (self._kesin_ayrik_mi(sol, sag) or self._kesin_ayrik_mi(sol_ic, sag_ic)):
            return  # ikisi de boş olabiliyorsa yalnız ikisi de boşken eşittir
        raise TurCikarimHatasi(f"farklı türler karşılaştırılamaz: '{sol}' ve '{sag}'", satir=getattr(dugum, "satir", None))

    def _sira_uyumu(self, t1, t2, dugum):
        """Sıralanan iki listenin öğe türleri: sırayı ilk farklı çift verir, eşit çiftler '==' ile geçilir. Yalnız eşitliği olan
        türler (sözlük, küme, kalıp, işlev) bu yüzden _esitlik_uyumu ile ortak biçime getirilir; ötekilerin sırası doğrudan üretilir."""
        if self._bilinmiyor_mu(t1) or self._bilinmiyor_mu(t2):
            return
        a, b = belkisiz(t1), belkisiz(t2)
        if isinstance(a, ListeTur) and isinstance(b, ListeTur):
            self._sira_uyumu(a.eleman_turu, b.eleman_turu, dugum)
        elif isinstance(a, DegerTur) or isinstance(b, DegerTur):
            oteki = b if isinstance(a, DegerTur) else a
            if isinstance(oteki, ListeTur):
                self._sira_uyumu(DegerTur(), oteki.eleman_turu, dugum)
            elif isinstance(oteki, SIRASIZ_TURLER):
                self._esitlik_uyumu(t1, t2, dugum, ayrik_serbest=True)
        elif isinstance(a, SIRASIZ_TURLER) and isinstance(b, SIRASIZ_TURLER):
            self._esitlik_uyumu(t1, t2, dugum, ayrik_serbest=True)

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
            return False  # değerin türü çalışma anında belli olur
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

    def _kosullu_analiz(self, e, islev=None):
        """Belki hiç hesaplanmayacak ifadeyi (islev verilmezse _ifade_analiz_et ile) çözümler."""
        eski = self.kosullu
        self.kosullu = True
        try:
            return (islev or self._ifade_analiz_et)(e)
        finally:
            self.kosullu = eski

    def _ifade_analiz_et(self, e):
        """İfade türünü çıkarır ve e.cikarilan_tur notuna kaydeder."""
        if e is None:
            return None
        if self.kesin_tuzak_var:
            self._not(e, "kesin_tuzak", None)
        try:
            tur = self._ifade_turu_hesapla(e)
        except TurCikarimHatasi as h:
            olen = None if getattr(h, "islenenlere_bakildi", False) else self._olen_islenenler(e)
            h.islenenlere_bakildi = True
            if olen is None:
                raise
            self.kesin_tuzak_var, tur = True, BosTur()
            self._not(e, "kesin_tuzak", (h.mesaj, None, e.satir, e.sutun, olen, ()))
        self._not(e, "cikarilan_tur", tur)
        if self.bilinmeyen_tam and not self.kosullu and (isinstance(tur, BosTur) or getattr(e, "kesin_tuzak", None) is not None):
            self.kosullu = True  # değeri hiç oluşmuyor (tanımlanmamış ad, hep hata fırlatan işlev): sonrasına sıra gelmez
        return tur

    def _olen_islenenler(self, e):
        """e'nin işlenenlerinden biri her durumda hatayla duruyorsa ('-liste + 1' yazımında '-liste'; hiç doldurulmayan
        sözlükte 's[0]') ona kadarki işlenenler: e'nin kendisine sıra gelmez, türüne bakılmaz. Yoksa None."""
        if isinstance(e, IkiTerimliIslemDugumu):
            islenenler = [e.sol] if e.islec in ("ve", "veya") else [e.sol, e.sag]
        elif isinstance(e, IslevCagrisiDugumu) and isinstance(e.hedef, NitelikErisimDugumu):
            islenenler = [e.hedef.hedef]
        elif isinstance(e, IslevCagrisiDugumu) and isinstance(e.hedef, DegiskenDugumu) and not self._degisken_mevcut_mu(e.hedef.ad):
            islenenler = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in e.argumanlar]
        elif isinstance(e, IndeksErisimDugumu):
            islenenler = [e.hedef, e.indeks]
        elif isinstance(e, IcindeDugumu):
            islenenler = [e.eleman, e.koleksiyon]
        elif isinstance(e, TekTerimliIslemDugumu):
            islenenler = [e.ifade]
        else:
            return None
        try:
            for i, x in enumerate(islenenler):
                if isinstance(self._ifade_analiz_et(x), BosTur) or getattr(x, "kesin_tuzak", None) is not None or (
                        isinstance(x, NitelikErisimDugumu) and getattr(x, "nitelik_turu", None) in ("nitelik_yok", "nitelik_tuzak")):
                    return tuple(islenenler[:i + 1])
        except TurCikarimHatasi:
            pass
        return None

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
            sag_t = self._kosullu_analiz(e.sag)
            if isinstance(sol_t, (BosDegerTur, BosTur)):
                return sag_t
            if isinstance(sol_t, BelkiTur):
                return tur_birlestir_degerle(sol_t.ic_tur, sag_t, dugum=e)
            if isinstance(sol_t, DegerTur):
                return tur_birlestir(sol_t, sag_t, dugum=e)
            return sol_t

        if isinstance(e, KisaIslevDugumu):
            if e.varsayilanlar and getattr(e, "islev_degeri", None) is None and getattr(e, "kalip_degeri", None) is None:
                for d in e.varsayilanlar.values():
                    ortak = sorted(_kullanilan_adlar(d, set()) & set(e.parametreler))
                    if ortak:
                        ad = self.degisken_gorunen_adlari.get(ortak[0], ortak[0])
                        raise TurCikarimHatasi(
                            f"varsayılan değer, işlevin kendi parametresiyle aynı adlı '{ad}' adını kullanıyor; bu yazım derlenmiyor",
                            satir=getattr(d, "satir", None) or e.satir, sutun=getattr(d, "sutun", None),
                            ipucu="Varsayılan değer işlevin dışındaki değişkeni okur: parametreye başka bir ad ver")
            anahtar = (self._aktif_baglam_anahtari(), e)
            h = self.islev_hucreleri.get(anahtar)
            if h is None:
                h = IslevImzaHucresi(len(e.parametreler))
                self.islev_hucreleri[anahtar] = h
                DEGISIM.sayi += 1
            ko = self.kisa_ornekleri.get(anahtar)
            ust = self.aktif_kisa_ornegi if self.aktif_kisa_ornegi is not None else self.aktif_islev_ornegi
            if ko is None:
                ko = KisaIslevOrnegi(self.kisa_sayac, e, h, ust, self.ic_kapsamlar)
                self.kisa_sayac += 1
                self.kisa_ornekleri[anahtar] = ko
                DEGISIM.sayi += 1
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
                    lst.hucre.kat(t, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık liste türleri: {lst.eleman_turu} ve {t}", satir=e.satir)
            return lst

        if isinstance(e, SozlukDugumu):
            sz = self._yeni_sozluk(e)
            kok = sz.hucre.kok()
            for kd, vd in e.ciftler:
                kt = self._ifade_analiz_et(kd)
                if not anahtar_olabilir_mi(kt) and not (isinstance(kt, BelkiTur) and deger_olabilir_mi(kt)):
                    from petek.calisma import sira_ata
                    kesin = self._kesin_anahtar_hatasi(kt, lambda k: sira_ata({}, k, 0), e)
                    if kesin is not None and self.kosullu:
                        # Çiftler sırayla eklenir: önce bu çiftin değeri de hesaplanır, sonrakilere sıra gelmez
                        self._ifade_analiz_et(vd)
                        i = next(i for i, c in enumerate(e.ciftler) if c[0] is kd)
                        self._kesin_tuzak(e, kesin, [x for cift in e.ciftler[:i + 1] for x in cift])
                        return sz
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {kt} türü kullanılamaz", satir=getattr(kd, "satir", e.satir))
                    self._ifade_analiz_et(vd)
                    self._kesin_hatayi_beklet(kesin)
                    continue
                kok.anahtar_hucre.kat(self._anahtar_turu(kt, kd), e)
                vt = self._ifade_analiz_et(vd)
                try:
                    kok.deger_hucre.kat(vt, e)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık sözlük değer türleri: {sz.deger_turu} ve {vt}", satir=e.satir)
            return sz

        if isinstance(e, ListeUreticiDugumu):
            # [ifade her x için koleksiyon (eğer kosul)]
            kol_turu = self._ifade_analiz_et(e.koleksiyon)
            if self._hep_bos_kap_mi(kol_turu):
                self._not(e, "hep_bos_uretici", True)
                if getattr(e, "kume", False):
                    return self._yeni_kume(e, BosTur())
                return self._yeni_liste(e, BosTur())
            self._not(e, "hep_bos_uretici", False)
            try:
                ad_turleri = self._uretici_ad_turleri(e, kol_turu, "küme")
            except TurCikarimHatasi as h:
                from petek.calisma import gez
                return self._kesin_deger_hatasi(e, gez, [kol_turu], [e.koleksiyon], h,
                                                self._yeni_kume(e, BosTur()) if getattr(e, "kume", False) else self._yeni_liste(e, BosTur()))
            self.ic_kapsamlar.append((e, ad_turleri))
            try:
                # Türü yüzünden hiçbir öğenin geçemeyeceği koşulda öğe ifadesi çözümlenmez: sonuç hep boş kaptır
                olu = e.kosul is not None and self._kosullu_analiz(e.kosul, self._kosul_sonucu) is False
                sonuc_elem_turu = BosTur() if olu else self._kosullu_analiz(e.ifade)
            finally:
                self.ic_kapsamlar.pop()
            self._deger_tasiyabilir_mi(sonuc_elem_turu, e)
            if getattr(e, "kume", False):
                return self._yeni_kume(e, sonuc_elem_turu)  # {ifade her x için ...}
            return self._yeni_liste(e, sonuc_elem_turu)

        if isinstance(e, SozlukUreticiDugumu):
            kol_turu = self._ifade_analiz_et(e.koleksiyon)
            if self._hep_bos_kap_mi(kol_turu):
                self._not(e, "hep_bos_uretici", True)
                return self._yeni_sozluk(e)
            self._not(e, "hep_bos_uretici", False)
            try:
                ad_turleri = self._uretici_ad_turleri(e, kol_turu, "sözlük")
            except TurCikarimHatasi as h:
                from petek.calisma import gez
                return self._kesin_deger_hatasi(e, gez, [kol_turu], [e.koleksiyon], h, self._yeni_sozluk(e))
            sz = self._yeni_sozluk(e)
            kok = sz.hucre.kok()
            self.ic_kapsamlar.append((e, ad_turleri))
            try:
                if e.kosul is not None and self._kosullu_analiz(e.kosul, self._kosul_sonucu) is False:
                    return sz
                kt = self._kosullu_analiz(e.anahtar)
                if not (anahtar_olabilir_mi(kt) or deger_olabilir_mi(kt)):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {kt} türü kullanılamaz", satir=getattr(e.anahtar, "satir", e.satir))
                kt = self._anahtar_turu(kt, e.anahtar)
                vt = self._kosullu_analiz(e.deger)
                self._deger_tasiyabilir_mi(vt, e.deger)
            finally:
                self.ic_kapsamlar.pop()
            kok.anahtar_hucre.kat(kt, e)
            try:
                kok.deger_hucre.genislet(vt, e)
            except TurCikarimHatasi:
                raise TurCikarimHatasi(f"karışık sözlük değer türleri: {sz.deger_turu} ve {vt}", satir=e.satir)
            return sz

        if isinstance(e, KosulIfadesiDugumu):
            # ort >= 80 ise "başarılı" yoksa "çalışmalı"
            sonuc_turu = None

            def deger_isle(d):
                nonlocal sonuc_turu
                dt = self._kosullu_analiz(d)
                self._deger_tasiyabilir_mi(dt, d)
                sonuc_turu = tur_birlestir_degerle(sonuc_turu, dt, dugum=e)

            self._dallari_analiz_et(e, self._kosul_sonucu, deger_isle)
            return sonuc_turu

        if isinstance(e, BicimliMetinDugumu):
            for p in e.parcalar:
                if isinstance(p, Dugum):
                    t = self._ifade_analiz_et(p)
                    self._deger_tasiyabilir_mi(t, p)
            return MetinTur()

        if isinstance(e, IndeksErisimDugumu):
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            if isinstance(hedef_ic, (SozlukTur, KayitSozlukTur)) and getattr(e.hedef, "ad", "").startswith("$ç"):
                # Çoklu atamanın kaynağı sözlük: ondan önceki IC_COZ_DENETLE çağrısı durur, buraya gelinmez
                self.kesin_tuzak_var = True
                self._not(e, "kesin_tuzak", ("sözlük türü çoklu atamada çözülemez.", None, e.satir, e.sutun, (), ()))
                return BosTur()
            idx_turu = self._anahtar_islenen(e, "indeks", self._ifade_analiz_et(e.indeks), hedef_ic)
            if isinstance(hedef_ic, KayitSozlukTur):
                bul = hedef_ic.alan_bul(e.indeks.deger) if isinstance(e.indeks, MetinDugumu) else None
                if bul is not None:
                    return bul[1]
                raise TurCikarimHatasi(
                    f"'{hedef_ic.ad}' sözlüğünde dinamik anahtar erişimi derlemede desteklenmiyor; sabit anahtar kullan",
                    satir=e.satir,
                )
            if isinstance(hedef_ic, SozlukTur):
                if not anahtar_olabilir_mi(idx_turu):
                    from petek.calisma import sira_al
                    kesin = None if isinstance(hedef_turu, BelkiTur) else \
                        self._kesin_anahtar_hatasi(idx_turu, lambda k: sira_al({"a": 1}, k), e)
                    if kesin is not None and self.kosullu:
                        return self._kesin_tuzak(e, kesin, [e.hedef, e.indeks])
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {idx_turu} türü kullanılamaz", satir=e.satir)
                    self._kesin_hatayi_beklet(kesin)
                    return hedef_ic.deger_turu
                idx_turu = self._anahtar_turu(idx_turu, e)
                # Türü sözlükteki anahtarlarınkinden başka olan anahtar ({"a": 1}[0]) hiç bulunamaz
                yok = isinstance(idx_turu, (*KESIRLI_SAYI_TURLERI, MantikTur, MetinTur)) and self._kesin_ayrik_mi(idx_turu, hedef_ic.anahtar_turu)
                self._not(e, "anahtar_hep_yok", yok)
                if not yok:
                    hedef_ic.hucre.kok().anahtar_hucre.kat(idx_turu, e)
                return hedef_ic.deger_turu
            if isinstance(hedef_ic, DegerTur):
                self._degere_kat(idx_turu, "sıra ya da anahtar", e)
                return DegerTur()
            from petek.calisma import sira_al
            if not isinstance(hedef_ic, (ListeTur, MetinTur)) and not self._bilinmiyor_mu(hedef_ic):
                return self._kesin_deger_hatasi(e, lambda h: sira_al(h, 0), [hedef_turu], [e.hedef, e.indeks], TurCikarimHatasi(
                    f"sıra ile erişim yalnızca liste, sözlük ve metinlerde desteklenir, {hedef_turu} verildi", satir=e.satir))
            try:
                self._tam_baglami(idx_turu, "Sıra", e)
            except TurCikarimHatasi as h:
                return self._kesin_deger_hatasi(e, sira_al, [hedef_turu, idx_turu], [e.hedef, e.indeks], h)
            if isinstance(hedef_ic, ListeTur):
                return hedef_ic.eleman_turu
            return MetinTur() if isinstance(hedef_ic, MetinTur) else BosTur()

        if isinstance(e, DilimDugumu):
            # calisma.dilim: 0'dan başlayan, iki ucu dahil; sonuç yeni liste (taze hücre) ya da metin. Sınırların
            # türü çalışma anında yorumlayıcının iletisiyle denetlenir (boş sınır verilmemiş sayılır).
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            sinir_turleri = [None if x is None else self._ifade_analiz_et(x) for x in (e.baslangic, e.bitis, e.adim)]
            if isinstance(hedef_ic, DegerTur):
                return DegerTur()
            if isinstance(hedef_ic, ListeTur):
                return self._yeni_liste(e, hedef_ic.eleman_turu)
            if isinstance(hedef_ic, MetinTur):
                return MetinTur()
            if self._bilinmiyor_mu(hedef_ic):
                return self._yeni_liste(e)
            from petek.calisma import dilim
            sinirlar = [x for x in (e.baslangic, e.bitis, e.adim) if x is not None]
            return self._kesin_deger_hatasi(
                e, dilim, [hedef_turu, *sinir_turleri], [e.hedef, *sinirlar],
                TurCikarimHatasi(f"dilimleme derlemede yalnızca liste ve metinlerle desteklenir, {hedef_turu} verildi", satir=e.satir))

        if isinstance(e, IcindeDugumu):
            elem_t = self._ifade_analiz_et(e.eleman)
            kol_t = self._ifade_analiz_et(e.koleksiyon)
            kol_ic = belkisiz(kol_t)
            elem_t = self._anahtar_islenen(e, "eleman", elem_t, kol_ic)
            if isinstance(kol_ic, DegerTur):
                self._degere_kat(elem_t, "aranan değer", e)
            elif isinstance(kol_ic, MetinTur):
                pass  # aranan değer metne dönüşmüş biçimiyle aranır
            elif isinstance(kol_ic, ListeTur):
                self._esitlik_uyumu(elem_t, kol_ic.eleman_turu, e, ayrik_serbest=True)
            elif isinstance(kol_ic, SozlukTur):
                if not anahtar_olabilir_mi(elem_t):
                    from petek.calisma import icinde
                    kesin = None if isinstance(kol_t, BelkiTur) else \
                        self._kesin_anahtar_hatasi(elem_t, lambda k: icinde(k, {"a": 1}), e)
                    if kesin is not None and self.kosullu:
                        return self._kesin_tuzak(e, kesin, [e.eleman, e.koleksiyon], tur=MantikTur())
                    if kesin is None or not self.kesin:
                        raise kesin or TurCikarimHatasi(f"sözlük anahtarı olarak {elem_t} türü aranamaz", satir=e.satir)
                    self._kesin_hatayi_beklet(kesin)
                    return MantikTur()
                self._esitlik_uyumu(self._anahtar_turu(elem_t, e), kol_ic.anahtar_turu, e, ayrik_serbest=True)
            elif isinstance(kol_ic, KayitSozlukTur):
                if not anahtar_olabilir_mi(elem_t):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {elem_t} türü aranamaz", satir=e.satir)
            elif isinstance(kol_ic, KumeTur):
                if not anahtar_olabilir_mi(elem_t):
                    from petek.calisma import icinde, Kume
                    kesin = None if isinstance(kol_t, BelkiTur) else \
                        self._kesin_anahtar_hatasi(elem_t, lambda k: icinde(k, Kume([1])), e)
                    if kesin is not None and self.kosullu:
                        return self._kesin_tuzak(e, kesin, [e.eleman, e.koleksiyon], tur=MantikTur())
                    if kesin is not None and self.kesin:
                        self._kesin_hatayi_beklet(kesin)
                        return MantikTur()
                    if kesin is not None:
                        raise kesin
                self._kume_elemani_denetle(elem_t, e)
                if not self._kesin_ayrik_mi(elem_t, kol_ic.eleman_turu):
                    self._kumeye_kat(kol_ic, elem_t, e)
            elif not self._bilinmiyor_mu(kol_ic):
                from petek.calisma import icinde
                return self._kesin_deger_hatasi(e, lambda k: icinde(0, k), [kol_t], [e.eleman, e.koleksiyon], TurCikarimHatasi(
                    f"'içinde' yalnızca liste, sözlük ve metinlerde desteklenir, {kol_t} verildi", satir=e.satir), MantikTur(), siralar=(1,))
            return MantikTur()

        if isinstance(e, TekTerimliIslemDugumu):
            if e.islec in ("değil", "degil", "!"):
                self._kosul_analiz_et(e.ifade)  # işlenen yalnız doğruluk değeri olarak kullanılır
                return MantikTur()
            alt_tur = self._ifade_analiz_et(e.ifade)
            alt_ic = belkisiz(alt_tur)
            if e.islec in ("-", "+"):
                if isinstance(alt_ic, DegerTur):
                    # sayı değilse yorumlayıcının iletisiyle durur (calisma.tekli); '+' değeri olduğu gibi bırakır (+doğru: doğru)
                    return DegerTur() if e.islec == "+" or "kesir" in self.deger_etiketleri else GercekTur()
                if isinstance(alt_ic, (*KESIRLI_SAYI_TURLERI, MantikTur)) or self._bilinmiyor_mu(alt_ic):
                    if e.islec == "-" and isinstance(alt_ic, MantikTur):
                        return TamTur()
                    return alt_ic if not self._bilinmiyor_mu(alt_ic) else BosTur()
                from petek.calisma import tekli
                return self._kesin_deger_hatasi(e, lambda a: tekli(e.islec, a), [alt_tur], [e.ifade], TurCikarimHatasi(
                    f"'{e.islec}' işlemi yalnızca sayılar için geçerlidir", satir=e.satir))
            raise TurCikarimHatasi(f"bilinmeyen tek terimli işleç: {e.islec}", satir=e.satir)

        if isinstance(e, IkiTerimliIslemDugumu):
            sol_tur = self._ifade_analiz_et(e.sol)
            if e.islec in ("ve", "veya"):
                if self._kisa_devre(e):
                    return sol_tur
                sag_tur = self._kosullu_analiz(e.sag)
                if e.kisa_devre is False:
                    return sag_tur  # soldaki türü gereği geçer: sonuç hep sağdaki değerdir
            else:
                sag_tur = self._ifade_analiz_et(e.sag)
            return self._iki_terimli_islem_turu(sol_tur, e.islec, sag_tur, e)

        if isinstance(e, IslevCagrisiDugumu):
            self._yerlesik_cagrilari.pop(id(e), None)
            try:
                return self._islev_cagrisi_analiz_et(e)
            except TurCikarimHatasi as h:
                kayit = self._yerlesik_cagrilari.get(id(e))
                if kayit is not None and self.bilinmeyen_tam and any(isinstance(t, BosTur) for t in kayit[1]):
                    # Argümanlardan birinin değeri hiç oluşmuyor: çağrıya sıra gelmez, yanlışlığı önemli değildir
                    self._not(e, "cagri_turu", "bilinmeyen_argumanli")
                    return BosTur()
                kesin, bos_dallari = (None, ()) if h.kesin else self._kesin_yerlesik_hatasi(e)
                if kesin is None:
                    anahtar = (self._aktif_baglam_anahtari(), e)
                    eski = self.degere_argumanlar.get(anahtar, ())
                    if h.kesin or kayit is None or self._kesin_turda_program_hatasi_mi(e):
                        raise
                    secilen = self._degere_cevrilecekler(kayit[1], eski, yerlesik_norm(kayit[0]) in NUMARALI_YERLESIKLER)
                    if not secilen:
                        raise
                    self.degere_argumanlar[anahtar] = (*eski, *secilen)
                    self.degere_retleri.setdefault(anahtar, h)
                    try:
                        return self._ifade_turu_hesapla(e)
                    except TurCikarimHatasi:
                        self.degere_argumanlar[anahtar] = eski
                        raise h from None
                if getattr(e, "ortulen_yerlesik", None) is not None:
                    # Yerleşiğin adını taşıyan değişkenin o an değeri varsa hata başkadır ("bir işlev değildir"): çalışırken belli olur
                    args = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in e.argumanlar]
                    self._not(e, "baglama", {"kaynaklar": args, "parametre": [], "varsayilan_sirasi": [],
                                             "hata": (kesin.mesaj, kesin.ipucu, e.satir, e.sutun)})
                    self._not(e, "cagri_turu", "baglama_hatasi")
                    return BosTur()
                if self.kosullu or bos_dallari:
                    args = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in e.argumanlar]
                    return self._kesin_tuzak(e, kesin, ([e.hedef.hedef] if isinstance(e.hedef, NitelikErisimDugumu) else []) + args,
                                             bos_dallari=bos_dallari)
                self._kesin_hatayi_beklet(kesin)
                return None

        if isinstance(e, EngelliCagriDugumu):
            if self._kosul_sonucu(e.kosul) is True:
                return BosDegerTur()  # koşul türü gereği hep doğru: çağrı hiç yapılmaz
            cagri_t = self._kosullu_analiz(e.cagri)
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
                    yeni_hedef.ufcs_yukleme = getattr(cagri.hedef, "ufcs_yukleme", None)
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
            fn_ret = (self._kosullu_analiz if belki_mi or deger_mi else self._ifade_analiz_et)(sc)  # sonuç boşsa işleyici çağrılmaz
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
            sol_t = self._kosullu_analiz(e.sol)
            self._deger_tasiyabilir_mi(sol_t, e.sol)
            if e.kip == "varsayilan":
                sag_t = self._kosullu_analiz(e.sag)
                self._deger_tasiyabilir_mi(sag_t, e.sag)
                return tur_birlestir_degerle(sol_t, sag_t, dugum=e)
            if e.kip == "yakala":
                self.ic_kapsamlar.append((e, {e.hata_adi: MetinTur()}))
                try:
                    sag_t = self._kosullu_analiz(e.sag)
                finally:
                    self.ic_kapsamlar.pop()
                self._deger_tasiyabilir_mi(sag_t, e.sag)
                return tur_birlestir_degerle(sol_t, sag_t, dugum=e)
            raise TurCikarimHatasi(f"desteklenmeyen 'olmazsa' kipi: {e.kip}", satir=e.satir)

        if isinstance(e, NitelikErisimDugumu):
            if isinstance(e.hedef, DegiskenDugumu) and e.hedef.ad in ("bu", "kendisi"):
                alan_turu = self._onceki_alan_turu(e)
                if alan_turu is not None:
                    return alan_turu
            alicisiz = self._alicisiz_metot(e)
            if alicisiz is not None:
                self._not(e, "nitelik_turu", "alicisiz_metot")
                self._not(e, "yerlesik_sarmal", alicisiz)
                return self._ifade_analiz_et(alicisiz)
            hedef_turu = self._ifade_analiz_et(e.hedef)
            hedef_ic = belkisiz(hedef_turu)
            self._dolayli_metodu_reddet(hedef_ic, e)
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
            if isinstance(hedef_ic, DegerTur):
                adaylar = self._deger_adaylari()
                if adaylar:
                    return self._deger_nitelik_okuma_analiz_et(e, adaylar)
            if self._bilinmiyor_mu(hedef_ic):
                return BosTur()
            # Kalıp örneği olmayan değerde nitelik okunamaz: yorumlayıcıdaki gibi okunduğu anda çalışma hatası
            self._not(e, "nitelik_turu", "nitelik_tuzak")
            return BosTur()

        if isinstance(e, KumeDugumu):
            km = self._yeni_kume(e)
            deger_var = False
            for el in e.elemanlar:
                t = self._ifade_analiz_et(el)
                if not anahtar_olabilir_mi(t):
                    from petek.calisma import Kume
                    kesin = None if deger_var else self._kesin_anahtar_hatasi(t, lambda k: Kume([k]), el)
                    if kesin is not None and self.kosullu:
                        i = next(i for i, x in enumerate(e.elemanlar) if x is el)
                        self._kesin_tuzak(e, kesin, e.elemanlar[:i + 1])
                        return km
                    if kesin is not None and self.kesin:
                        self._kesin_hatayi_beklet(kesin)
                        continue
                    if kesin is not None:
                        raise kesin
                self._kumeye_kat(km, t, el, denetle=not isinstance(t, BelkiTur))
                if isinstance(belkisiz(t), DegerTur):
                    deger_var = True
            return km

        if isinstance(e, KumeListesiDugumu):
            kt = self._ifade_analiz_et(e.ifade)
            return ListeTur(kt.hucre) if isinstance(kt, KumeTur) else kt
        if isinstance(e, OrtaklikGeciciDugumu):
            return getattr(e, "ortaklik_gecici_tur", BosTur())
        if isinstance(e, CYardimcisiDugumu):
            turler = [self._ifade_analiz_et(a) for a in e.argumanlar]
            if e.ad == "p_ari_hedefi":
                return self._ari_hedefi_turu(e, turler[0])
            if e.ad == "p_ari_islevi":
                return self._ari_islevi_turu(e, turler[0])
            return MantikTur() if e.ad in ("p_ari_bekle", "p_ari_bitti", "p_ari_sonuclu", "p_ari_olay_bekle") else TamTur()
        raise TurCikarimHatasi(f"bu ifade derlemede henüz desteklenmiyor ({type(e).__name__})", satir=getattr(e, "satir", None))

    def _ari_hedefi_turu(self, e, tur):
        """arı başlat f(…): f, çağrılabilir mi diye argümanlardan önce denetlenir. arı başlat x.ad(…): x; x.ad'ın denetimini
        kod üretimi kurar ("ari_ufcs" notu: ad, x'in üyesi değilse aynı adlı işlev çağrılır)."""
        ic, n = belkisiz(tur), e.cagrilan
        if self._bilinmiyor_mu(ic):
            return tur
        if n is None:
            return ic if isinstance(ic, (IslevTur, DegerTur)) else self._islev_degil(e, e.argumanlar[0], tur)
        ad, ufcs = n.nitelik, False
        kb = self.kalip_bilgileri[ic.ad] if isinstance(ic, KalipTur) else None
        uye = kb is not None and (ad in kb.alan_turleri or ad in kb.metotlar)
        if not uye or isinstance(tur, BelkiTur):
            harita = self.modul_ufcs_haritasi.get(self.aktif_modul_id) or {}
            for aday in filter(None, (ad, ortaklik_koku(ad))):
                bulunan = self._belki_ufcs_hedefi(aday, (IslevTur, DegerTur))
                if n.yerel_ad or bulunan == "desteksiz" and harita.get(aday, aday) not in self.kalip_bilgileri:
                    raise TurCikarimHatasi(f"arıda '.{ad}(...)' çağrısı: '{ad}' burada bir değişkenin de adı, bu yazım derlenmiyor",
                                           satir=n.satir, sutun=n.sutun, ipucu=f"İşlevi adıyla çağır: arı başlat {ad}(x)")
                ufcs = ufcs or bulunan is not None
        self._not(e, "ari_ufcs", ufcs)
        return ic if uye and not ufcs else tur

    def _ari_islevi_turu(self, e, tur):
        """arı_başlat(f, …) işlevinin başında f'nin denetimi (calisma.arinin_isi)."""
        from petek.calisma import arinin_isi
        if not isinstance(belkisiz(tur), (IslevTur, DegerTur)) and not self._bilinmiyor_mu(tur):
            hata = kesin_hata(arinin_isi, _deneme_temsilcileri(belkisiz(tur)))
            if hata is not None:
                bos = [] if not isinstance(tur, BelkiTur) else [((0,), *kesin_hata(arinin_isi, [None]))]
                return self._kesin_tuzak(e, TurCikarimHatasi(hata[0], satir=e.satir, sutun=e.sutun, ipucu=hata[1], kesin=True),
                                         e.argumanlar, bos_dallari=bos)
        return TamTur()

    _KESIN_HATA_ISLECLERI = ("+", "-", "*", "/", "//", "%", "**", "<", "<=", ">", ">=")

    def _nitelik_yok_notla(self, e, kb):
        """Kalıpta olmayan ad okunuyor ya da çağrılıyor (e: NitelikErisimDugumu): yorumlayıcıda o an çalışma hatasıdır.
        Olmayabilen alanı olmayan kalıpta ipucu sabittir; varsa C çalışma anı nesnedeki alanlardan kurar."""
        self._not(e, "nitelik_turu", "nitelik_yok")
        self._not(e, "nitelik_yok_kalip", kb)
        if e.nitelik not in kb.eksik_adlari:
            kb.eksik_adlari.append(e.nitelik)
        return BosTur()

    def _kesin_hata_dallari(self, dene, turler, siralar=None):
        """Derleyicinin reddettiği işlem bu türlerdeki her değerde yorumlayıcıda da duruyorsa hataları: [(boş işlenenlerin
        sıraları, ileti, ipucu)], sonuncusu boş işlenen yokken. Boş olabilen işlenen hem boş hem dolu denenir. Bir değerle
        çalışıyorsa, iletisi değere bağlıysa ya da karar kesin tura kalıyorsa None. dene(türlerin temsilcileri) -> (ileti,
        ipucu …) ya da None; siralar: türlerin işlenen sıraları (verilmezse baştan; türü None olanın işleneni yoktur)."""
        if not (self.kosullu or self.kesin or any(isinstance(t, BelkiTur) for t in turler)):
            return None
        if siralar is None:
            siralar = [sum(o is not None for o in turler[:i]) for i in range(len(turler))]
        dallar = []
        for secim in itertools.product(*([(True, BosDegerTur()), (False, t.ic_tur)] if isinstance(t, BelkiTur) else [(False, t)] for t in turler)):
            ornekler = [[None] if t is None else self._deger_temsilcileri() if isinstance(t, DegerTur) else self._deger_ornekleri(t)
                        for _bos, t in secim]
            sonuc = dene(ornekler) if all(ornekler) else None
            if sonuc is None:
                return None
            dallar.append((tuple(s for s, (bos, _t) in zip(siralar, secim) if bos), sonuc[0], sonuc[1]))
        return dallar[-1:] if len({d[1:] for d in dallar}) == 1 else dallar

    def _kesin_deger_hatasi(self, dugum, islev, turler, islenenler, ret, tur=None, alan="kesin_tuzak", siralar=None):
        """Derleyicinin reddettiği (ret) işlem, bu türlerdeki her değerde yorumlayıcıda da duruyorsa: koşullu yerde ya da
        ileti bir işlenenin boş olmasına bağlıysa tuzak, kesin turda program hatası; ikisi de değilse ret. Çözümleme
        sürebiliyorsa sonucun türünü döndürür."""
        dallar = self._kesin_hata_dallari(lambda ornekler: kesin_hata(islev, *ornekler), turler, siralar)
        if dallar is None:
            raise ret
        *bos_dallari, (_bos, mesaj, ipucu) = dallar
        hata = TurCikarimHatasi(mesaj, satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
                                ipucu=ipucu, kesin=True)
        if self.kosullu or bos_dallari:
            return self._kesin_tuzak(dugum, hata, islenenler, alan, tur, bos_dallari)
        self._kesin_hatayi_beklet(hata)
        return tur if tur is not None else BosTur()

    @staticmethod
    def _deger_ornekleri(tur):
        """Türün temsilci değerleri (_deneme_temsilcileri), işlev değeri için de; bilinmeyen türde None."""
        if isinstance(tur, IslevTur):
            if tur.kalip_mi:
                return kalip_degeri_ornekleri(sorted({(kb.gorunen_ad, tuple(kb.metotlar)) for kb in tur.hucre.kaliplar()}))
            ad = tur_adi_sabiti(tur)
            return None if ad is None else temsilciler(ad)
        if isinstance(tur, KayitSozlukTur):
            return temsilciler("sözlük")
        return _deneme_temsilcileri(tur)

    def _kesin_tuzak(self, dugum, hata, islenenler=(), alan="kesin_tuzak", tur=None, bos_dallari=()):
        """Koşullu yerdeki kesin hata (yorumlayıcıda da her değerde durur) derlemeyi durdurmaz: o yere hiç gelinmeyebilir ya
        da hata 'dene' ile yakalanabilir. Düğüm işlenenlerini hesaplayıp yorumlayıcının iletisiyle duran bir tuzak olur;
        'petek derle' kullanıcıyı uyarır. İşlemin (iki terimli ya da 'x op= y') işlenenleri koddaki yerindedir.
        bos_dallari: hangi işlenenler boşken iletinin başka olduğu (_kesin_hata_dallari)."""
        self.kesin_tuzak_var = True
        self._not(dugum, alan, (hata.mesaj, hata.ipucu, hata.satir, hata.sutun, tuple(islenenler), tuple(bos_dallari)))
        if self.kesin and not self.uyarisiz_dal:
            self.tuzak_uyarilari[dugum] = (hata.mesaj, hata.ipucu, hata.satir)
        return tur if tur is not None else BosTur()

    def _harf_islemi_analiz_et(self, d, hedef_turu):
        """'metin[i] op= x': yorumlayıcı harfi okur, işlemi yapar, ancak sonra atamada durur. Okuma ile işlem, atamanın yerini
        taşıyan yapay bir ifadedir (_harf_islemi); atamanın tuzağı önce onu hesaplar."""
        from petek.calisma import sira_ata
        islem = getattr(d, "_harf_islemi", None)
        if islem is None:
            yer = {"satir": d.satir, "sutun": d.sutun}
            harf = IndeksErisimDugumu(d.hedef.hedef, d.hedef.indeks, **yer)
            islem = d._harf_islemi = IkiTerimliIslemDugumu(harf, d.islec[:-1], d.deger, **yer)
        self._ifade_analiz_et(islem)
        mesaj, ipucu, satir, sutun = (getattr(islem.sol, "kesin_tuzak", None) or getattr(islem, "kesin_tuzak", None) or
                                      (*kesin_hata(lambda m: sira_ata(m, 0, 0), _tur_temsilcileri(MetinTur()))[:2], d.satir, d.sutun))[:4]
        hata = TurCikarimHatasi(mesaj, satir=satir, sutun=sutun, ipucu=ipucu, kesin=True)
        if self.kosullu or isinstance(hedef_turu, BelkiTur):  # boş hedefte okumanın iletisi başkadır
            self._kesin_tuzak(d, hata, [islem], "hedef_tuzak")
        elif not self.kesin:
            raise hata
        else:
            self._kesin_hatayi_beklet(hata)

    def tuzak_uyarilarini_al(self):
        """Çalışırsa her değerde hata verecek satırlar: [(dosya, satır, ileti, ipucu)]. Aynı yer başka türle çağrılan bir
        örnekte hatasızsa uyarı verilmez: orada tür koruması bulunabilir."""
        uyarilar = {}
        for dugum, (mesaj, ipucu, satir) in self.tuzak_uyarilari.items():
            ornekler = [o.notlar[dugum] for o in (*self.islev_ornekleri.values(), *self.kisa_ornekleri.values()) if dugum in o.notlar]
            if all(n.get("kesin_tuzak") or n.get("hedef_tuzak") for n in ornekler):
                uyarilar.setdefault((getattr(satir, "dosya_adi", None) or self.dosya_adi, satir, mesaj, ipucu), None)
        return list(uyarilar)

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
            dallar = self._kesin_islem_hatasi(sol, islec, sag, dugum) if not h.kesin and islec in self._KESIN_HATA_ISLECLERI else None
            if dallar is None:
                raise
            *bos_dallari, (_bos, mesaj, ipucu) = dallar
            kesin = TurCikarimHatasi(mesaj, satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
                                     ipucu=ipucu, kesin=True)
            tur = MantikTur() if islec in ("<", "<=", ">", ">=") else None
            if self.kosullu or bos_dallari:
                return self._kesin_tuzak(dugum, kesin, tur=tur, bos_dallari=bos_dallari)
            self._kesin_hatayi_beklet(kesin)
            return tur  # çözümleme sürsün: sonuç türü bilinmiyor (karşılaştırmada mantık)

    @staticmethod
    def _kesin_anahtar_hatasi(kt, islev, dugum):
        """Anahtar olamayan kesin tür (liste, sözlük, küme, kalıp örneği; 'belki' değil) yorumlayıcıda her değerde
        hata verir: islev(anahtar) ile onun iletisi ve ipucuyla kesin hata; değilse None (derleyicinin eksiği)."""
        if not isinstance(kt, (KalipTur, ListeTur, SozlukTur, KumeTur)):
            return None
        sonuc = kesin_hata(islev, _deneme_temsilcileri(kt))
        if sonuc is None:
            return None
        return TurCikarimHatasi(sonuc[0], satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
                                ipucu=sonuc[1], kesin=True)

    def _kesin_islem_hatasi(self, sol, islec, sag, dugum):
        """Derleyicinin reddettiği işlem yorumlayıcıda da her değerde hata veriyorsa (ör. '[0] * 3', '1 + "a"')
        yorumlayıcının iletisi ve ipucu (_kesin_hata_dallari); değere bağlıysa ya da çalışıyorsa None (derleyicinin eksiği)."""
        from petek.calisma import islem
        iki = isinstance(dugum, IkiTerimliIslemDugumu)
        sabitler = [sabit_degeri(d) if iki else SABIT_YOK for d in (getattr(dugum, "sol", None), getattr(dugum, "sag", None))]
        return self._kesin_hata_dallari(
            lambda ornekler: kesin_hata(lambda a, b: islem(a, islec, b), *(o if s is SABIT_YOK else [s] for s, o in zip(sabitler, ornekler))),
            [sol, sag])

    def _degere(self, tur, dugum):
        """Türü belli işlenen çalışma anı değeri olarak kullanılır: hazırlanmış türü (degere_cevir)."""
        self.acilan_belkiler.setdefault("değer", DegerTur())  # programda başka çalışma anı değeri olmasa da tanımları gerekir
        return degere_cevir(tur, dugum)

    def _anahtar_islenen(self, dugum, alan, tur, kap):
        """'dugum'un kapta aranan işleneninin (alan: "indeks", "eleman") türü. Boş olabilen dizi, sözlük ya da nesne anahtar olamaz
        ama hata, boş çıkıp çıkmadığına göre değişir: çalışma anı değeri olarak kullanılır ("degere_alan" notu)."""
        cevrilir = (isinstance(kap, (SozlukTur, KayitSozlukTur, KumeTur)) and isinstance(tur, BelkiTur)
                    and not anahtar_olabilir_mi(tur) and deger_olabilir_mi(tur))
        self._not(dugum, "degere_alan", alan if cevrilir else None)
        return self._degere(tur, dugum) if cevrilir else tur

    @staticmethod
    def _degere_cevrilecekler(turler, eski, numarali=False):
        """Derleyicinin türleriyle reddettiği yerleşik çağrısı ('birleşim(k, boş olabilen küme)') çalışma anı değerleriyle yeniden
        denenir: sırada çevrilecek argümanlar. Dizi ve sözlük en sona kalır, çünkü çevrilince öğelerinin türü programın her
        yerinde çalışırken belli olur. eski: çevrilmiş olanlar. numarali: yalnız türü yanlış olan numara (NUMARALI_YERLESIKLER)."""
        kalan = [i for i, t in enumerate(turler) if i not in eski and not isinstance(t, DegerTur) and deger_olabilir_mi(t)]
        if numarali:
            return [i for i in kalan if i == 0 and not isinstance(belkisiz(turler[0]), KESIRLI_SAYI_TURLERI)]
        for once in (lambda t: isinstance(t, BelkiTur), lambda t: not isinstance(t, (ListeTur, SozlukTur, KumeTur))):
            secilen = [i for i in kalan if once(turler[i])]
            if secilen:
                return secilen
        return kalan

    def _kesin_yerlesik_hatasi(self, dugum):
        """Derleyicinin reddettiği yerleşik çağrısı (ör. 'al(liste, 0)', 'uzunluk(1, 2)') yorumlayıcıda da her değerde
        aynı iletiyle hata veriyorsa yorumlayıcının iletisi ve ipucuyla kesin hata ve boş argümanların dalları
        (_kesin_hata_dallari); değere bağlıysa ya da çalışıyorsa None. Dış dünyaya dokunan yerleşik çalıştırılmaz, yalnız
        argüman sayısı denenir ('bekle()', 'dosya_oku("a", 5)')."""
        yok = None, ()
        kayit = self._yerlesik_cagrilari.pop(id(dugum), None)
        if kayit is None:
            return yok
        hedef_adi, arg_turleri, denenebilir = kayit
        self._yerlesik_bilgisi(hedef_adi)  # yerleşik ortamını hazırlar
        f = self._YERLESIK_ORTAMI.get(hedef_adi)
        alici = getattr(dugum.hedef.hedef, "ad", None) if isinstance(dugum.hedef, NitelikErisimDugumu) else None
        siniflar = []

        def dene(ornekler):
            sonuc = yerlesik_hatasi(f, getattr(dugum, "cagrilan_ad", hedef_adi), ornekler, alici, calistir=denenebilir)
            siniflar.append(sonuc and sonuc[2])
            return sonuc

        dallar = None if f is None else self._kesin_hata_dallari(dene, arg_turleri)
        if dallar is None or (len(dallar) > 1 and any(isinstance(a, AdliArgumanDugumu) for a in dugum.argumanlar)):
            return yok  # adlı argümanda türlerin sırası yazılış sırası değildir
        *bos_dallari, (_bos, mesaj, ipucu) = dallar
        h = TurCikarimHatasi(mesaj, satir=dugum.satir, sutun=dugum.sutun, ipucu=ipucu, kesin=True)
        # Yorumlayıcının hata sınıfı (başlığı belirler): boş alıcının UFCS dalı bu hatayı çalışma anında atar
        h.calisma_sinifi = siniflar[-1]
        return h, bos_dallari

    def _kesin_turda_program_hatasi_mi(self, e):
        """Bu türlerle reddedilen çağrı kesin turda programın hatası olarak mı bildirilecek? Öyleyse değere çevrilmez."""
        if self.kosullu or self.kesin:
            return False  # karar verildi: tuzak ya da bekleyen hata olurdu
        kayitli = self.bekleyen_kesin, self.tuzak_uyarilari
        self.kesin, self.bekleyen_kesin, self.tuzak_uyarilari = True, None, {}
        try:
            self._islev_cagrisi_analiz_et(e)
            return self.bekleyen_kesin is not None
        except TurCikarimHatasi as h:
            return h.kesin or self._kesin_yerlesik_hatasi(e)[0] is not None
        finally:
            self.kesin = False
            self.bekleyen_kesin, self.tuzak_uyarilari = kayitli

    def _deger_temsilcileri(self):
        """Çalışma anı değerinin temsilcileri: programda taşıyabildiği her türden bir örnek."""
        turler = ["boş", "tam", "gerçek", "metin", "mantık", "dizi", "sözlük"]
        turler += [ad for etiket, ad in (("kesir", "kesir"), ("kume", "küme")) if etiket in self.deger_etiketleri]
        return [temsilciler(t)[-1] for t in turler]

    def _bilinmeyen_islenen(self, tur, oteki):
        """2. aşamada türü bilinmeyen işlenenin sayıldığı tür (bkz. bilinmeyen_bekler)."""
        if not self._bilinmiyor_mu(tur):
            return tur
        self.bilinmeyen_sayildi = True
        if self.bilinmeyen_bekler:
            if self._bilinmiyor_mu(oteki):
                return tur
            if isinstance(belkisiz(oteki), (MetinTur, ListeTur, SozlukTur, KumeTur)):
                return belkisiz(oteki)
        return TamTur()

    def _bilinmeyen_argumanli_mi(self, arg_turleri):
        """2. aşamada çağrının türü hiç belli olmayan argümanı var ve örnek açılmayacak mı (bkz. bilinmeyen_bekler)."""
        if not self.bilinmeyen_tam or not any(self._bilinmiyor_mu(t) for t in arg_turleri):
            return False
        self.bilinmeyen_sayildi = True
        return self.bilinmeyen_bekler

    def _iki_terimli_islem_turu_ic(self, sol, islec, sag, dugum):
        satir = getattr(dugum, "satir", 0)
        for t in (sol, sag):
            self._deger_tasiyabilir_mi(t, dugum)
        if self.bilinmeyen_tam:
            # 2. aşama ve kesin turda bilinmeyen yalnız boş listeden gelebilir: tam sayılır (varsayılan sabit
            # noktadan önce etkin olmalı, yoksa kesin turda hücreler genişler)
            sol, sag = self._bilinmeyen_islenen(sol, sag), self._bilinmeyen_islenen(sag, sol)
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
            if isinstance(sol_ic, ListeTur) and isinstance(sag_ic, ListeTur):
                self._sira_uyumu(sol_ic.eleman_turu, sag_ic.eleman_turu, dugum)
                return MantikTur()
            if isinstance(sol_ic, (SozlukTur, KayitSozlukTur)) or isinstance(sag_ic, (SozlukTur, KayitSozlukTur)):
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
            return tur_birlestir_degerle(sol, sag, dugum=dugum)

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
                        lst.hucre.kat(t.eleman_turu, dugum)
                return lst
            if islec == "/" and not (isinstance(sol, KesirTur) or isinstance(sag, KesirTur)):
                return GercekTur()
            return BosTur()

        if isinstance(sol, KesirTur) or isinstance(sag, KesirTur):
            return self._kesir_islem_turu(sol, islec, sag, dugum)

        if islec == "+":
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                return TamTur()
            if isinstance(sol, ISLEM_SAYI_TURLERI) and isinstance(sag, ISLEM_SAYI_TURLERI):
                return GercekTur()
            if isinstance(sol, MetinTur) and isinstance(sag, MetinTur):
                return MetinTur()
            if isinstance(sol, ListeTur) and isinstance(sag, ListeTur):
                # Yeni liste: iki kaynağın öğe türlerini taşır, kaynaklarla takma ad değildir
                lst = self._yeni_liste(dugum)
                lst.hucre.kat(sol.eleman_turu, dugum)
                lst.hucre.kat(sag.eleman_turu, dugum)
                return lst
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' toplanamaz", satir=satir)

        if islec in ("-", "*"):
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                return TamTur()
            if isinstance(sol, ISLEM_SAYI_TURLERI) and isinstance(sag, ISLEM_SAYI_TURLERI):
                return GercekTur()
            if islec == "*" and ((isinstance(sol, MetinTur) and isinstance(sag, SAYI_TURLERI)) or (isinstance(sol, SAYI_TURLERI) and isinstance(sag, MetinTur))):
                kat = sabit_degeri(getattr(dugum, "sag" if isinstance(sol, MetinTur) else "sol", None))
                if kat is SABIT_YOK or kat == int(kat):  # gerçek sayı tam değerli olmalı: değişkende çalışırken belli olur
                    return MetinTur()
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' arasında '{islec}' işlemi yapılamaz", satir=satir)

        if islec == "/":
            if isinstance(sol, ISLEM_SAYI_TURLERI) and isinstance(sag, ISLEM_SAYI_TURLERI):
                return GercekTur()
            raise TurCikarimHatasi(f"bölme (/) yalnızca sayılar arasında yapılabilir, '{sol}' ve '{sag}' verildi", satir=satir)

        if islec == "//":
            # Yorumlayıcı: tam bölme her zaman tam sayı verir (int(math.floor(a / b)))
            if isinstance(sol, ISLEM_SAYI_TURLERI) and isinstance(sag, ISLEM_SAYI_TURLERI):
                return TamTur()
            raise TurCikarimHatasi("'//' işlemi yalnızca sayılar arasında yapılabilir", satir=satir)

        if islec in ("%", "**"):
            if isinstance(sol, TamTur) and isinstance(sag, TamTur):
                # 2 ** -1: yorumlayıcıda negatif üs ondalık verir; sabit negatif üs gerçek sayılır
                if islec == "**" and _negatif_sabit_mi(getattr(dugum, "sag", None) if isinstance(dugum, IkiTerimliIslemDugumu) else getattr(dugum, "deger", None)):
                    return GercekTur()
                return TamTur()
            if isinstance(sol, ISLEM_SAYI_TURLERI) and isinstance(sag, ISLEM_SAYI_TURLERI):
                return GercekTur()
            raise TurCikarimHatasi(f"'{islec}' işlemi yalnızca sayılar arasında yapılabilir", satir=satir)

        raise TurCikarimHatasi(f"bilinmeyen iki terimli işleç: {islec}", satir=satir)

    def _toplam_carpim_turu(self, hedef_adi, arg_turleri, dugum):
        """toplam ve çarpım (isteğe bağlı başlangıç değeriyle): öğe ve başlangıç türlerinin birleşimi."""
        t = arg_turleri[0]
        t_ic = belkisiz(t)
        kesir_degerde = "kesir" in self.deger_etiketleri
        if len(arg_turleri) == 2:
            bt = arg_turleri[1]
            bt_ic = belkisiz(bt)
            bt_ok = self._bilinmiyor_mu(bt_ic) or isinstance(bt_ic, KESIRLI_SAYI_TURLERI) or (kesir_degerde and isinstance(bt_ic, DegerTur))
            if isinstance(bt, BosDegerTur) or not bt_ok:
                raise TurCikarimHatasi(f"'{hedef_adi}' işlevi yalnızca sayılarla çalışır, {bt} verildi", satir=dugum.satir)
        else:
            bt_ic = TamTur()
        if kesir_degerde and (isinstance(t_ic, DegerTur) or isinstance(bt_ic, DegerTur) or (isinstance(t_ic, ListeTur) and isinstance(t_ic.eleman_turu, DegerTur))):
            if isinstance(t_ic, ListeTur) and not (self._bilinmiyor_mu(t_ic.eleman_turu) or isinstance(t_ic.eleman_turu, (*KESIRLI_SAYI_TURLERI, DegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' işlevi yalnızca sayılarla çalışır, {t_ic.eleman_turu} verildi", satir=dugum.satir)
            if isinstance(bt_ic, DegerTur):
                self._degere_kat(bt_ic, hedef_adi, dugum)
            return DegerTur()
        if isinstance(t_ic, ListeTur):
            et = belkisiz(t_ic.eleman_turu)  # boş öğede program çalışırken durur
            hep_bos = self._bilinmiyor_mu(et) or isinstance(et, BosDegerTur)
            if not (hep_bos or isinstance(et, KESIRLI_SAYI_TURLERI)):
                raise TurCikarimHatasi(f"'{hedef_adi}' işlevi yalnızca sayılarla çalışır, {et} verildi", satir=dugum.satir)
            if hep_bos:
                if len(arg_turleri) == 1 and isinstance(et, BosDegerTur):
                    return TamTur()
                if len(arg_turleri) == 1:
                    return BosTur() if not self.bilinmeyen_tam else TamTur()
                return bt_ic if not self._bilinmiyor_mu(bt_ic) else (BosTur() if not self.bilinmeyen_tam else TamTur())
            if self._bilinmiyor_mu(bt_ic):
                return et
            gercekli = isinstance(et, GercekTur) or isinstance(bt_ic, GercekTur)
            if isinstance(et, KesirTur) or isinstance(bt_ic, KesirTur):
                if gercekli:  # ara toplam tam değerliyse sonuç kesir, değilse ondalıktır: çalışırken belli olur
                    degere_cevir(KesirTur(), dugum)
                    return DegerTur()
                return KesirTur()
            return GercekTur() if gercekli else TamTur()
        if self._bilinmiyor_mu(t_ic):
            return BosTur() if len(arg_turleri) == 1 else bt_ic
        raise TurCikarimHatasi(f"'{hedef_adi}' bir sayı listesi ister, {t} verildi", satir=dugum.satir)

    def _deger_islem_turu(self, sol, islec, sag, dugum):
        """Çalışma anı değeri (DegerTur) içeren işlem: calisma.islem çalışma anında izlenir. Sonuç türü başarı
        durumunda belli olan işlemlerde durağandır (sayıyla '+' gerçek, metinle '+' metin ...), ötekilerde değer."""
        satir = getattr(dugum, "satir", 0)
        for t in (sol, sag):
            if deger_olabilir_mi(t):
                if not self._bilinmiyor_mu(t):
                    degere_cevir(t, dugum)
            else:
                raise TurCikarimHatasi(f"çalışma anı değeri ile {t} arasında '{islec}' derlemede desteklenmiyor", satir=satir,
                                       ipucu="Değeri önce sayı(...) ya da metin(...) ile dönüştür.")
        if islec in ("<", "<=", ">", ">="):
            return MantikTur()
        diger = sag if isinstance(sol, DegerTur) else sol
        d_ic = belkisiz(diger)
        if islec == "//":
            return TamTur()
        kesir_degerde = "kesir" in self.deger_etiketleri
        if islec in ("-", "/", "%", "**"):
            return DegerTur() if kesir_degerde else GercekTur()
        if islec == "+":
            if isinstance(d_ic, MetinTur):
                return MetinTur()
            if isinstance(d_ic, (TamTur, GercekTur, MantikTur)) and not kesir_degerde:
                return GercekTur()
            return DegerTur()  # iki dizi yeni bir dizi verir ya da kesirli toplama
        if islec == "*":
            if isinstance(d_ic, MetinTur):
                return MetinTur()
            return DegerTur()  # metin * tam değerli sayı metni tekrarlar
        raise TurCikarimHatasi(f"bilinmeyen iki terimli işleç: {islec}", satir=satir)

    @staticmethod
    def _kesir_islem_turu(sol, islec, sag, dugum):
        """calisma._kesir_islem: kesir ile kesir/tam kesin sonuç verir (kesir), kesir ile gerçek gerçek sayı verir;
        '//' her zaman tam sayıdır. Tam ya da kesir tabana kesir üssün sonucu üssün değerine göre
        kesir ya da gerçek olur (çalışma anı değeri)."""
        satir = getattr(dugum, "satir", 0)
        if islec == "*" and isinstance(sag if isinstance(sol, KesirTur) else sol, MetinTur):
            degere_cevir(KesirTur(), dugum)
            return MetinTur()
        if not (isinstance(sol, (*KESIRLI_SAYI_TURLERI, MantikTur)) and isinstance(sag, (*KESIRLI_SAYI_TURLERI, MantikTur))):
            raise TurCikarimHatasi(f"'{sol}' ile '{sag}' arasında '{islec}' işlemi yapılamaz", satir=satir)
        gercekli = isinstance(sol, GercekTur) or isinstance(sag, GercekTur)
        if islec == "//":
            return TamTur()
        if islec == "**" and isinstance(sag, KesirTur) and not gercekli:
            degere_cevir(KesirTur(), dugum)
            return DegerTur()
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

    def _ortulen_yerlesik(self, ad, ufcs=False):
        """Çağrılan ad yerleşik bir işlevin adını taşıyan, işlev tutmayan bir değişkense yerleşiğin adı, değilse None.
        Yorumlayıcı değişkene değer verilene dek bu adla yerleşiği çağırır ('toplam = toplam(l)'), sonra "bir işlev
        değildir" der: derlenmiş program çağrı anında değişkenin değeri olup olmadığına bakar (_da_ortme). Hep değeri olan
        adlarda (parametre, kısa işlev ve küme kurucu değişkeni) None."""
        gorunen = self.degisken_gorunen_adlari.get(ad, ad)
        if not self._yerlesik_islev_adi(ad) or any(ad in k for _s, k in self.ic_kapsamlar):
            return None
        kuresel_ad = self.modul_ufcs_haritasi.get(self.aktif_modul_id, {}).get(gorunen, ad)
        if self._kuresel_gorunur_mu(kuresel_ad) and (kuresel_ad in self.islev_tanimlari or kuresel_ad in self.kalip_bilgileri):
            return None  # yerleşiği zaten kullanıcının işlevi ya da kalıbı örtüyor
        turler = []
        for o in (self.aktif_islev_ornegi, self.aktif_kisa_ornegi and self._dis_islev_ornegi(self.aktif_kisa_ornegi)):
            if o is not None and ad in o.yerel_turler:
                if ad in o.param_adlari:
                    return None
                turler.append(self._degisken_turu_bul(ad))  # kısa işlevde yakalamayı da kaydeder
                break
        if not ufcs:
            kuresel_ad = ad
        if self._kuresel_gorunur_mu(kuresel_ad) and kuresel_ad in self.global_turler:
            turler.append(self.global_turler[kuresel_ad])
        return gorunen if turler and not any(isinstance(belkisiz(t), IslevTur) for t in turler) else None

    @staticmethod
    def _tek_yerlesik(tur):
        """İşlev değeri her zaman aynı yerleşikse (f = yuvarla) onun adı, değilse None."""
        kaynaklar = [k for _tur, k in tur.hucre.kok().kaynaklar] if isinstance(tur, IslevTur) else ()
        if len({getattr(getattr(k, "dugum", None), "yerlesik_degeri", None) for k in kaynaklar}) != 1:
            return None
        return getattr(kaynaklar[0].dugum, "yerlesik_imzasi", (None,))[0] if hasattr(kaynaklar[0], "dugum") else None

    def _yerlesik_deger_cagrisi(self, dugum, ad, hedef_turu, arg_dugumleri, arg_turleri):
        """f(...), f hep aynı yerleşik (ad): o yerleşiğin çağrısı gibi çözümlenir ve üretilir ("yerlesik_cagrisi" notu). x.f()
        yazımında x'in değeri f okunmadan hesaplanır, çağrıda onu bir geçici tutar."""
        onbellek = getattr(dugum, "_yerlesik_deger_sentetik", None)
        if onbellek is None:
            onbellek = dugum._yerlesik_deger_sentetik = {}
        alicilar = arg_dugumleri[:len(arg_dugumleri) - len(dugum.argumanlar)]
        cagri = onbellek.get(ad)
        if cagri is None:
            yer = {"satir": dugum.satir, "sutun": dugum.sutun}
            cagri = onbellek[ad] = IslevCagrisiDugumu(DegiskenDugumu(ad, **yer), [
                OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun, kaynak=a) for a in alicilar] + list(dugum.argumanlar), **yer)
            cagri.hedef_yerlesik = True
            cagri.cagrilan_ad = self._cagrilan_ad(dugum.hedef)
        for gecici, tur in zip(cagri.argumanlar, arg_turleri[:len(alicilar)]):
            self._not(gecici, "ortaklik_gecici_tur", tur)
            self._not(gecici, "cikarilan_tur", tur)
        cagri.arg_turleri_hazir = arg_turleri
        try:
            donus = self._ifade_analiz_et(cagri)
        finally:
            cagri.arg_turleri_hazir = None
        self._not(dugum, "yerlesik_cagrisi", cagri)
        self._not(dugum, "cagri_turu", "islev_degeri")
        self._not(dugum, "hedef_islev_turu", hedef_turu)
        return donus

    def _cagrilan_ad(self, hedef):
        """Çağrılan işlev değerinin yorumlayıcının iletilerindeki adı (yorumlayici._ziyaret_IslevCagrisiDugumu)."""
        if isinstance(hedef, DegiskenDugumu):
            return getattr(hedef, "cagri_gorunen_ad", None) or self.degisken_gorunen_adlari.get(hedef.ad, hedef.ad)
        return hedef.nitelik if isinstance(hedef, NitelikErisimDugumu) else "işlev"

    def _islev_degeri_cagri_analiz_et(self, dugum, hedef_dugum, arg_dugumleri, arg_turleri, hedef_turu=None):
        if hedef_turu is None:
            hedef_turu = self._ifade_analiz_et(hedef_dugum)
        hedef_ic = belkisiz(hedef_turu)
        yerlesik = self._tek_yerlesik(hedef_ic)
        if yerlesik is not None:
            return self._yerlesik_deger_cagrisi(dugum, yerlesik, hedef_turu, arg_dugumleri, arg_turleri)
        self._not(dugum, "yerlesik_cagrisi", None)
        if isinstance(hedef_ic, IslevTur):
            plan = None
            if len(arg_turleri) != hedef_ic.param_sayisi or any(isinstance(a, AdliArgumanDugumu) for a in dugum.argumanlar):
                plan = self._islev_degeri_plani(dugum, hedef_ic, len(arg_dugumleri) - len(dugum.argumanlar))
                if plan is None:
                    # Argümanlar değerin olabileceği her işleve aynı biçimde bağlanmıyor: çalışma anında bağlanır
                    self._degere_kat(hedef_ic, "çağrılan işlev", dugum)
                    hedef_turu = hedef_ic = DegerTur()
            self._not(dugum, "deger_plani", plan)
        if isinstance(hedef_ic, IslevTur):
            kok = hedef_ic.hucre.kok()
            for i, ph in enumerate(kok.param_hucreleri):
                sira = i if plan is None else plan[i]
                if sira is not None:
                    ph.kat(arg_turleri[sira], dugum)
            self._not(dugum, "cagri_turu", "islev_degeri")
            self._not(dugum, "hedef_islev_turu", hedef_turu)
            return hedef_ic.donus_turu
        if isinstance(hedef_ic, DegerTur):
            for t, a in zip(arg_turleri, arg_dugumleri):
                self._degere_kat(t, "işlev argümanı", a)
            adlar = tuple(a.ad for a in dugum.argumanlar if isinstance(a, AdliArgumanDugumu))
            bicim = len(arg_dugumleri) - len(adlar), adlar
            if bicim not in self.deger_cagri_bicimleri:
                self.deger_cagri_bicimleri.add(bicim)
                DEGISIM.sayi += 1
            self._not(dugum, "cagri_turu", "islev_degeri")
            self._not(dugum, "hedef_islev_turu", hedef_turu)
            return DegerTur()
        h = dugum.hedef
        if isinstance(h, NitelikErisimDugumu) and h is not hedef_dugum and ortaklik_koku(h.nitelik) is None and h.nitelik != "eklen":
            # x.ad(...), 'ad' işlev olmayan (ya da hiç değer alamayan) bir değişken: yorumlayıcı argümanlara geçmeden x'in
            # nitelik hatasını verir
            self._not(dugum, "cagri_turu", "alici_nitelik_tuzak")
            return BosTur()
        if self._bilinmiyor_mu(hedef_ic) or getattr(dugum, "hedefi_denetlendi", False):  # arı, hedefi çağrılamazsa başlamaz
            self._not(dugum, "cagri_turu", "islev_degeri_bos")
            return BosTur()
        return self._islev_degil(dugum, h, hedef_turu)

    def _islev_degil(self, dugum, h, hedef_turu):
        """Çağrılan değer (h, türü hedef_turu) işlev değil: yorumlayıcının hatası, argümanlar hesaplanmadan."""
        hedef_ic = belkisiz(hedef_turu)
        ornekler = _deneme_temsilcileri(hedef_ic)
        if ornekler:
            # Yorumlayıcıda da çağrılamayan değer: sorun derleyicinin eksiği değil, programdadır
            from petek.calisma import islev_degil_iletisi, islev_degil_ipucu, turkce_tur_adi
            tur = turkce_tur_adi(ornekler[0])
            uye_adi = getattr(h, "cagri_gorunen_ad", None)  # 'm.x' yerine geçen iç ad
            duz_ad = self.degisken_gorunen_adlari.get(h.ad, h.ad) if isinstance(h, DegiskenDugumu) and not uye_adi else None
            ad = uye_adi or duz_ad or (h.nitelik if isinstance(h, NitelikErisimDugumu) else "işlev")
            yer = h if getattr(dugum, "zincir_isleyici_cagrisi", False) else dugum  # a()ince(5): işleyicinin konumu
            arida = isinstance(dugum, CYardimcisiDugumu)
            hata = TurCikarimHatasi(islev_degil_iletisi(ad, tur), satir=yer.satir, sutun=yer.sutun, kesin=True,
                                    ipucu=islev_degil_ipucu(duz_ad, tur, not dugum.argumanlar, arida))
            bos_dallari = [] if hedef_turu is hedef_ic else [
                ((0,), islev_degil_iletisi(ad, "boş"), islev_degil_ipucu(duz_ad, "boş", not dugum.argumanlar))]
            if self.kosullu or bos_dallari:
                return self._kesin_tuzak(dugum, hata, [h], bos_dallari=bos_dallari)  # argümanlar hesaplanmadan durur
            raise hata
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
            from petek.yerlesik import deneme_ortami_olustur
            cls._YERLESIK_ORTAMI = ortam = deneme_ortami_olustur()
            ortam.update({ic: ortam[ad] for ad, ic in CIZIM_KOVANI.items()})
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
                    "hata": (f"'{getattr(dugum, 'cagrilan_ad', hedef_adi)}' yerleşik işlevi adlı argüman desteklemiyor.", None,
                             dugum.satir, dugum.sutun)}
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
        konumsal, kaynak_sirasi = [], {}  # kaynak_sirasi: konumsal'daki yeri -> yazılış sırası (alıcı: -1)
        for i, (k, v) in enumerate(plan["parametre"]):
            if k == "alici":
                kaynak_sirasi[len(konumsal)] = -1
                konumsal.append(dugum.hedef.hedef)
            elif k == "kaynak":
                kaynak_sirasi[len(konumsal)] = v
                konumsal.append(plan["kaynaklar"][v])
            elif k == "varsayilan" and not (i > son and self._yerlesik_varsayilani_dusurulebilir(hedef_adi, i, v)):
                nd = _yerlesik_varsayilan_dugumu(v, dugum.satir, dugum.sutun)
                if nd is None:
                    raise TurCikarimHatasi(f"'{hedef_adi}' için '{parametreler[i]}' varsayılanı derlemede desteklenmiyor", satir=dugum.satir)
                konumsal.append(nd)
        # Yorumlayıcı argümanları yazıldıkları sırayla hesaplar: parametrelerin sırası sabit olmayanlar arasında bunu
        # değiştiriyorsa değerler önce o sırayla geçicilere alınır
        sirali = [i for i in sorted(kaynak_sirasi, key=kaynak_sirasi.get) if not self._sabit_ifade_mi(konumsal[i])]
        onceden = []
        if sirali != sorted(sirali):
            onbellek = getattr(dugum, "_yerlesik_sira_sentetik", None)
            if onbellek is None:
                onbellek = dugum._yerlesik_sira_sentetik = {}
            for i in sirali:
                ifade, j = konumsal[i], kaynak_sirasi[i]
                if j not in onbellek:
                    onbellek[j] = OrtaklikGeciciDugumu(satir=ifade.satir, sutun=ifade.sutun, kaynak=ifade)
                konumsal[i], tur = onbellek[j], self._ifade_analiz_et(ifade)
                self._not(konumsal[i], "ortaklik_gecici_tur", tur)
                self._not(konumsal[i], "cikarilan_tur", tur)
                onceden.append((konumsal[i], ifade))
        self._not(dugum, "onceden_hesaplanan", onceden or None)
        self._not(dugum, "yerlesik_argumanlari", konumsal)
        return konumsal

    def _islev_cagrisi_analiz_et(self, dugum):
        """İşlev çağrısını çözümler: kalıp kurucu/metot, yerel/küresel işlev değişkeni, kullanıcı işlevi, yerleşikler, dinamik ifade."""
        adli_var = any(isinstance(a, AdliArgumanDugumu) for a in dugum.argumanlar)
        self._not(dugum, "ortulen_yerlesik", None)
        if getattr(dugum, "hedef_yerlesik", False):  # yerleşiği tutan değerin çağrısı: ad değişkenlerde aranmaz
            args = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            turler = getattr(dugum, "arg_turleri_hazir", None)
            return self._yerlesik_cagrisi_analiz_et(
                dugum, dugum.hedef.ad, args, [self._ifade_analiz_et(a) for a in args] if turler is None else turler, adli_var)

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
                    if self._bilinmeyen_argumanli_mi(arg_turleri):
                        self._not(dugum, "cagri_turu", "bilinmeyen_argumanli")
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
            alicisiz = self._alicisiz_metot(dugum.hedef)
            if alicisiz is not None:
                # Nokta.oluştur(5): alıcı bağlanmaz; sıradan işlev çağrısı olarak çözümlenir ve üretilir
                cagri = getattr(dugum, "_kalip_ufcs_sentetik", None)
                if cagri is None or cagri.hedef is not alicisiz:
                    cagri = dugum._kalip_ufcs_sentetik = IslevCagrisiDugumu(
                        alicisiz, list(dugum.argumanlar), satir=dugum.satir, sutun=dugum.sutun)
                donus = self._ifade_analiz_et(cagri)
                self._not(dugum, "cagri_turu", "alicisiz_metot")
                self._not(dugum, "kalip_ufcs", cagri)
                return donus
            alici_turu = self._ifade_analiz_et(dugum.hedef.hedef)
            alici_ic = belkisiz(alici_turu)
            self._dolayli_metodu_reddet(alici_ic, dugum.hedef)
            self._not(dugum, "kendisi_metodu", isinstance(alici_ic, DegerTur) and any(
                kb.kendisi_degerde and dugum.hedef.nitelik in kb.metotlar for kb in self.kalip_bilgileri.values()))
            # a()ince(x.ad): yorumlayıcı işleyiciyi değer olarak okur (calisma.nitelik_al): yalnız kalıbın alanı ya da
            # metodu; UFCS, ortaklık ve sözlükte nokta çağrısı yok, öteki alıcılarda nitelik hatası
            zincir_nitelik = getattr(dugum, "zincir_isleyici_cagrisi", False)
            # belki_ufcs_dali: boş olabilen alıcıdaki çakışan çağrının boş dalı (yalnız UFCS; bkz. _belki_ufcs_analiz_et)
            if isinstance(alici_ic, DegerTur) and not getattr(dugum, "belki_ufcs_dali", False):
                adaylar = self._deger_adaylari()
                if adaylar and (zincir_nitelik or not self._yalniz_ufcs_mi(dugum.hedef.nitelik, adaylar)):
                    return self._deger_nitelik_cagrisi_analiz_et(dugum, adaylar)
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
                    arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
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
                    if kb.yerlesik_nesne and not dugum.argumanlar:
                        fn_m = kb.metotlar.get(ARGUMANSIZ_YONTEMLER.get(m_ad), fn_m)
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
                    if self._bilinmeyen_argumanli_mi(arg_turleri):
                        self._not(dugum, "cagri_turu", "bilinmeyen_argumanli")
                        return BosTur()
                    arg_turleri = [TamTur() if self._bilinmiyor_mu(t) else t for t in arg_turleri]
                    ornek = self._metot_ornek_al(kb, fn_m, arg_turleri, dugum, kurucu_mu=False)
                    self._not(dugum, "cagri_turu", "kalip_metot")
                    self._not(dugum, "hedef_kalip", kb)
                    self._not(dugum, "secilen_ornek", ornek)
                    self._not(dugum, "hic_donmez", ornek.hic_donmez)
                    if ornek.hic_donmez or (ornek.cozuluyor and isinstance(ornek.donus_turu, BosTur)):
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
                if m_ad not in kb.eksik_adlari:
                    kb.eksik_adlari.append(m_ad)
            elif zincir_nitelik and not self._bilinmiyor_mu(alici_ic):
                # Kalıp örneği olmayan alıcıda x.ad değer olarak okunamaz: alıcı hesaplanır, x.ad'ın konumunda nitelik
                # hatası (sözlükte nokta erişiminin kendi iletisi); kod üretimi _alici_nitelik_tuzagi
                self._not(dugum, "cagri_turu", "zincir_nitelik_tuzak")
                return BosTur()
            # Öncelik 3: UFCS (p.çift_mi() -> çift_mi(p))
            hedef_adi = dugum.hedef.nitelik
            arg_dugumleri = [dugum.hedef.hedef] + [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [alici_turu] + [self._ifade_analiz_et(a) for a in arg_dugumleri[1:]]
        elif isinstance(dugum.hedef, DegiskenDugumu):
            hedef_adi = dugum.hedef.ad
            arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]
        else:
            hedef_turu = self._ifade_analiz_et(dugum.hedef)  # f(1)(2): çağrılan, argümanlardan önce hesaplanır
            arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
            arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]
            return self._islev_degeri_cagri_analiz_et(dugum, dugum.hedef, arg_dugumleri, arg_turleri, hedef_turu)

        ortulen = self._ortulen_yerlesik(hedef_adi, isinstance(dugum.hedef, NitelikErisimDugumu))
        self._not(dugum, "ortulen_yerlesik", ortulen)
        if ortulen is not None:
            hedef_adi = ortulen
            self._not(dugum, "ufcs_islev_hedef", None)

        # Yerel / iç kapsam değişkeni (parametre, kapanış değişkeni) aynı adlı kullanıcı işlevini ve yerleşiği gölgeler (UFCS dahil)
        yerel_var = any(hedef_adi in k for _s, k in self.ic_kapsamlar) or (
            self.aktif_islev_ornegi is not None and hedef_adi in self.aktif_islev_ornegi.yerel_turler
        )
        if not yerel_var and self.aktif_kisa_ornegi is not None:
            dis_fn = self._dis_islev_ornegi(self.aktif_kisa_ornegi)
            yerel_var = dis_fn is not None and hedef_adi in dis_fn.yerel_turler
        if yerel_var and ortulen is None:
            if isinstance(dugum.hedef, DegiskenDugumu):
                hedef_deg = dugum.hedef
            else:
                hedef_deg = getattr(dugum, "ufcs_islev_hedef", None)
                if hedef_deg is None or hedef_deg.ad != hedef_adi:
                    hedef_deg = DegiskenDugumu(hedef_adi, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun)
                hedef_deg.cagri_hedefi = True
                self._not(dugum, "ufcs_islev_hedef", hedef_deg)
            return self._islev_degeri_cagri_analiz_et(dugum, hedef_deg, arg_dugumleri, arg_turleri)

        if isinstance(dugum.hedef, NitelikErisimDugumu) and ortulen is None:
            ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
            if ufcs_map and hedef_adi in ufcs_map:
                hedef_adi = ufcs_map[hedef_adi]
            if self._kuresel_gorunur_mu(hedef_adi) and hedef_adi in self.kalip_bilgileri:
                # x.Kalıp(a) = Kalıp(x, a): kalıp da noktayla çağrılabilir; kurucu çağrısı olarak çözümlenir ve üretilir
                kurma = getattr(dugum, "_kalip_ufcs_sentetik", None)
                if kurma is None or kurma.hedef.ad != hedef_adi:
                    kurma = dugum._kalip_ufcs_sentetik = IslevCagrisiDugumu(
                        DegiskenDugumu(hedef_adi, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun),
                        [dugum.hedef.hedef] + list(dugum.argumanlar), satir=dugum.satir, sutun=dugum.sutun)
                kalip_turu = self._ifade_analiz_et(kurma)
                self._not(dugum, "cagri_turu", "kalip_ufcs")
                self._not(dugum, "kalip_ufcs", kurma)
                return kalip_turu

        norm_ad = yerlesik_norm(hedef_adi)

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
            if self._bilinmeyen_argumanli_mi(arg_turleri):
                self._not(dugum, "cagri_turu", "bilinmeyen_argumanli")
                return BosTur()
            arg_turleri = [TamTur() if self._bilinmiyor_mu(t) else t for t in arg_turleri]
            ornek = self._ornek_al(fn, arg_turleri, dugum)
            self._not(dugum, "cagri_turu", "kullanici_islevi")
            self._not(dugum, "secilen_ornek", ornek)
            self._not(dugum, "hic_donmez", ornek.hic_donmez)
            if ornek.hic_donmez or (ornek.cozuluyor and isinstance(ornek.donus_turu, BosTur)):
                # Çağrının değeri yoktur ya da özyinelemede dönüş türü henüz bilinmiyor
                return BosTur()
            return ornek.donus_turu

        # Küresel değişken (değişken f = x => x * 2; f(3) veya UFCS x.f())
        if ortulen is None and self._kuresel_gorunur_mu(hedef_adi) and hedef_adi in self.global_turler:
            if isinstance(dugum.hedef, DegiskenDugumu):
                hedef_deg = dugum.hedef
            else:
                hedef_deg = getattr(dugum, "ufcs_islev_hedef", None)
                if hedef_deg is None or hedef_deg.ad != hedef_adi:
                    hedef_deg = DegiskenDugumu(hedef_adi, satir=dugum.hedef.satir, sutun=dugum.hedef.sutun)
                hedef_deg.cagri_hedefi = True
            self._not(dugum, "ufcs_islev_hedef", hedef_deg)
            return self._islev_degeri_cagri_analiz_et(dugum, hedef_deg, arg_dugumleri, arg_turleri)

        if norm_ad not in yerlesik_adlari():
            ufcs = isinstance(dugum.hedef, NitelikErisimDugumu)
            kok = ortaklik_koku(hedef_adi)
            if kok is not None and self._kok_cagrilabilir_mi(kok):
                return self._ortaklik_islev_analiz_et(dugum, hedef_adi, kok, ufcs, arg_turleri)
            if ufcs and isinstance(belkisiz(arg_turleri[0]), (SozlukTur, KayitSozlukTur)) and dugum.hedef.nitelik != "eklen":
                # Yorumlayıcı alıcıyı hesaplar, argümanlara geçmeden x.ad'ın konumunda durur (kod üretimi:
                # _alici_nitelik_tuzagi). 'eklen': tanımsız ad iletisi (aşağıda)
                self._not(dugum, "cagri_turu", "alici_nitelik_tuzak")
                return BosTur()
            adli_var = False  # hiçbir yerde tanımlı olmayan ad: argümanlar hesaplanmadan 'tanımlanmamış' hatası
        return self._yerlesik_cagrisi_analiz_et(dugum, hedef_adi, arg_dugumleri, arg_turleri, adli_var, ufcs_kalip)

    def _yerlesik_cagrisi_analiz_et(self, dugum, hedef_adi, arg_dugumleri, arg_turleri, adli_var, ufcs_kalip=None):
        norm_ad, hedef_adi = yerlesik_norm(hedef_adi), hedef_adi.removeprefix(CIZIM_ONEKI)
        if adli_var:
            konumsal = self._yerlesik_adli_bagla(dugum, hedef_adi, arg_dugumleri)
            if konumsal is None:
                return BosTur()
            arg_dugumleri = konumsal
            arg_turleri = [self._ifade_analiz_et(a) for a in konumsal]
        else:
            self._not(dugum, "yerlesik_argumanlari", None)
            self._not(dugum, "onceden_hesaplanan", None)

        # Derleyici reddederse yorumlayıcının kendisiyle denenir (_kesin_yerlesik_hatasi)
        self._yerlesik_cagrilari[id(dugum)] = (hedef_adi, list(arg_turleri), norm_ad in DENENEBILIR_YERLESIKLER)

        for t, a in zip(arg_turleri, arg_dugumleri):
            self._deger_tasiyabilir_mi(t, a)

        anahtar = (self._aktif_baglam_anahtari(), dugum)
        cevrilen = set(self.degere_argumanlar.get(anahtar, ()))
        if cevrilen and self.kesin and not self.kosullu:
            self.denetlenecek_retler.append(self.degere_retleri[anahtar])
        if any(isinstance(t, DegerTur) for t in arg_turleri):  # yanındaki boş olabilen sayı ya da metin de değer olarak verilir
            cevrilen |= {i for i, t in enumerate(arg_turleri) if isinstance(t, BelkiTur)
                         and isinstance(t.ic_tur, (*SAYI_TURLERI, KesirTur, MantikTur, MetinTur))}
        self._not(dugum, "degere_args", tuple(sorted(cevrilen)))
        arg_turleri = [self._degere(t, dugum) if i in cevrilen else t for i, t in enumerate(arg_turleri)]
        kume_listesi = (norm_ad in KUME_LISTE_YERLESIKLERI and arg_turleri and isinstance(arg_turleri[0], KumeTur)
                        and not (norm_ad in ("en_buyuk", "en_kucuk") and len(arg_turleri) != 1
                                 and not (isinstance(arg_turleri[1], IslevTur) or isinstance(belkisiz(arg_turleri[1]), BosDegerTur))))
        self._not(dugum, "kume_listesi", kume_listesi)
        if kume_listesi:
            arg_turleri = [ListeTur(arg_turleri[0].hucre)] + list(arg_turleri[1:])

        arg_turleri = self._degerleri_ac(dugum, norm_ad, hedef_adi, arg_turleri)
        kesirliler = self._kesir_varyantlari(dugum, hedef_adi, norm_ad, arg_dugumleri, arg_turleri, ufcs_kalip)
        sonuc = self._yerlesik_analiz_et(dugum, hedef_adi, norm_ad, arg_dugumleri, arg_turleri, ufcs_kalip)
        self._not(dugum, "acilan_sonuc", sonuc if kesirliler else None)
        for vd in kesirliler.values():
            sonuc = tur_birlestir_degerle(sonuc, vd.cikarilan_tur, dugum=dugum)
        return sonuc

    def _kesir_varyantlari(self, dugum, hedef_adi, norm_ad, arg_dugumleri, arg_turleri, ufcs_kalip):
        """Sayı istenen yere çalışma anında kesir de gelebiliyorsa çağrı orada kesirle de çözümlenir (mutlak(v): v kesirse
        sonuç da kesirdir). "kesir_varyantlari" notu ve dönüş: {kesirli argümanların sıraları: çağrının o hâli}."""
        yerler = [i for i, b in enumerate(dugum.deger_ac or ()) if b == "sayı"] if "kesir" in self.deger_etiketleri else []
        onbellek = getattr(dugum, "_kesir_varyant_dugumleri", None)
        if yerler and onbellek is None:
            onbellek = dugum._kesir_varyant_dugumleri = {}
        sonuc = {}
        for secim in (s for n in range(len(yerler), 0, -1) for s in itertools.combinations(yerler, n)):
            vd = onbellek.get(secim)
            if vd is None:
                vd = onbellek[secim] = IslevCagrisiDugumu(dugum.hedef, dugum.argumanlar, satir=dugum.satir, sutun=dugum.sutun)
            turler = [KesirTur() if i in secim else t for i, t in enumerate(arg_turleri)]
            bekleyen, self.bekleyen_kesin = self.bekleyen_kesin, None
            try:
                tur = self._yerlesik_analiz_et(vd, hedef_adi, norm_ad, arg_dugumleri, turler, ufcs_kalip)
                if self.bekleyen_kesin is None:
                    self._not(vd, "cikarilan_tur", tur)
                    sonuc[secim] = vd
            except TurCikarimHatasi:
                pass  # kesirle çalışmayan yerleşik: çalışma anında iletisiyle durur (_deger_hatalari)
            finally:
                self.bekleyen_kesin = bekleyen
        self._not(dugum, "kesir_varyantlari", sonuc or None)
        return sonuc

    def _yerlesik_analiz_et(self, dugum, hedef_adi, norm_ad, arg_dugumleri, arg_turleri, ufcs_kalip):
        """Yerleşik çağrısının (ya da hiçbir yerde tanımlı olmayan adın) sonuç türü ve kod üretiminin notları."""
        def arg_sayisi(*gecerli):
            if len(arg_turleri) not in gecerli:
                raise TurCikarimHatasi(f"'{hedef_adi}' için argüman sayısı uygun değil ({len(arg_turleri)} verildi)", satir=dugum.satir)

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
            if not (self._bilinmiyor_mu(k_ic) or isinstance(k_ic, (ListeTur, MetinTur, DegerTur))):
                from petek.calisma import sira_coz
                return self._kesin_deger_hatasi(dugum, lambda k: sira_coz(k, 2), arg_turleri[:1], arg_dugumleri[:1], TurCikarimHatasi(
                    f"çoklu atamada {arg_turleri[0]} türü çözülemez (yalnız dizi ve metin)", satir=dugum.satir), BosDegerTur())
            self._not(dugum, "cagri_turu", "ic_coz_denetle")
            return BosDegerTur()

        if hedef_adi == IC_SOZLESME:
            self._not(dugum, "cagri_turu", "ic_sozlesme")
            return BosDegerTur()

        if hedef_adi == IC_ARALIK_ESLES:
            if any(isinstance(t, DegerTur) for t in arg_turleri):  # karşılaştırılabilen ötekiler de değere çevrilir
                for t in arg_turleri:
                    if isinstance(belkisiz(t), (*KESIRLI_SAYI_TURLERI, MetinTur)):
                        self._degere(t, dugum)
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
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (MetinTur, ListeTur, SozlukTur, KayitSozlukTur, KumeTur, DegerTur))):
                raise TurCikarimHatasi(f"{t} türünün uzunluğu bulunamaz", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_uzunluk")
            return TamTur()

        if norm_ad == "ekle":
            arg_sayisi(2)
            liste_tur, elem_tur = arg_turleri
            liste_ic = belkisiz(liste_tur)
            if isinstance(liste_ic, KumeTur):
                self._kumeye_kat(liste_ic, elem_tur, dugum)
            elif isinstance(liste_ic, ListeTur):
                liste_ic.hucre.kat(elem_tur, dugum)
            elif isinstance(liste_ic, DegerTur):
                self._degere_kat(elem_tur, f"'{hedef_adi}' ile eklenen öğe", dugum)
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
                self._kumeye_kat(kol_ic, arg_turleri[1], dugum)
                return arg_turleri[1]
            if isinstance(kol_ic, SozlukTur):
                if len(arg_turleri) == 2:
                    if not anahtar_olabilir_mi(arg_turleri[1]):
                        raise TurCikarimHatasi(f"sözlük anahtarı olarak {arg_turleri[1]} türü kullanılamaz", satir=dugum.satir)
                    kol_ic.hucre.kok().anahtar_hucre.kat(self._anahtar_turu(arg_turleri[1], dugum), dugum)
                else:
                    kol_ic.hucre.kok().anahtar_hucre.kat(TamTur(), dugum)
                return kol_ic.deger_turu
            if isinstance(kol_ic, DegerTur):
                if len(arg_turleri) == 2:
                    self._degere_kat(arg_turleri[1], "sıra ya da anahtar", dugum)
                return DegerTur()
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
            if isinstance(s_ic, (SozlukTur, DegerTur)):
                if not anahtar_olabilir_mi(t_anah):
                    raise TurCikarimHatasi(f"sözlük anahtarı olarak {t_anah} türü kullanılamaz", satir=dugum.satir)
                t_anah = self._anahtar_turu(t_anah, dugum)
                ka_tur = deger_anahtar_turu() if isinstance(s_ic, DegerTur) else s_ic.anahtar_turu
                if isinstance(ka_tur, BosTur) or self._kesin_ayrik_mi(t_anah, ka_tur) or (
                    isinstance(t_anah, BosDegerTur) and not isinstance(ka_tur, (BosDegerTur, BelkiTur, DegerTur))
                ):
                    self._not(dugum, "al_kesin_yok", True)
                    return t_vars
                self._esitlik_uyumu(t_anah, ka_tur, dugum)
                self._not(dugum, "al_kesin_yok", False)
                return tur_birlestir_degerle(s_ic if isinstance(s_ic, DegerTur) else s_ic.deger_turu, t_vars, dugum=dugum)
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
            if isinstance(t_ic, DegerTur):
                return self._yeni_liste(dugum, deger_anahtar_turu() if norm_ad == "anahtarlar" else t_ic)
            if isinstance(t_ic, SozlukTur):
                return self._yeni_liste(dugum, t_ic.anahtar_turu if norm_ad == "anahtarlar" else t_ic.deger_turu)
            if self._bilinmiyor_mu(t_ic):
                return self._yeni_liste(dugum, BosTur())
            raise TurCikarimHatasi(f"'{hedef_adi}' bir sözlük ister, {t} verildi", satir=dugum.satir)

        if norm_ad == "toplam":
            arg_sayisi(1, 2)
            self._not(dugum, "cagri_turu", "yerlesik_toplam")
            return self._toplam_carpim_turu(hedef_adi, arg_turleri, dugum)

        if norm_ad in ("en_buyuk", "en_kucuk") and len(arg_turleri) == 2 and isinstance(arg_turleri[1], IslevTur):
            kol_ic, fn_t = belkisiz(arg_turleri[0]), arg_turleri[1]
            if isinstance(kol_ic, ListeTur):
                elem = kol_ic.eleman_turu
            elif isinstance(kol_ic, MetinTur):
                elem = MetinTur()
            elif self._bilinmiyor_mu(kol_ic):
                elem = BosTur()
            else:
                raise TurCikarimHatasi(f"'{hedef_adi}' liste ya da metin ister, {arg_turleri[0]} verildi", satir=dugum.satir)
            if not self._eksik_cagri(fn_t, 1):
                raise TurCikarimHatasi(f"'{hedef_adi}' anahtarı tek parametreli bir işlev olmalı, {fn_t.param_sayisi} parametreli verildi", satir=dugum.satir)
            fn_t.hucre.kok().param_hucreleri[0].kat(elem, dugum)
            olcut = fn_t.donus_turu
            if not (self._bilinmiyor_mu(olcut) or isinstance(belkisiz(olcut), (*KESIRLI_SAYI_TURLERI, MetinTur, MantikTur, ListeTur, DegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayı, metin, mantık ya da dizi değerlerine göre seçebilir, {olcut} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}_anahtar")
            if self._bilinmiyor_mu(elem):
                return BosTur() if not self.bilinmeyen_tam else TamTur()
            return elem

        if norm_ad in ("en_buyuk", "en_kucuk"):
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if len(arg_turleri) == 1 or (len(arg_turleri) == 2 and isinstance(arg_turleri[1], BosDegerTur)):
                t = arg_turleri[0]
                t_ic = belkisiz(t)
                if isinstance(t_ic, ListeTur):
                    et = t_ic.eleman_turu
                    if self._bilinmiyor_mu(et):
                        return BosTur() if not self.bilinmeyen_tam else TamTur()
                    if isinstance(belkisiz(et), (*KESIRLI_SAYI_TURLERI, MetinTur, MantikTur, ListeTur, DegerTur, BosDegerTur)):
                        return et
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede bu öğe türüyle desteklenmiyor: {et}", satir=dugum.satir)
                if isinstance(t_ic, MetinTur):
                    return MetinTur()
                if self._bilinmiyor_mu(t_ic):
                    return BosTur()
                raise TurCikarimHatasi(f"'{hedef_adi}' tek bir liste, metin ya da iki sayı alır", satir=dugum.satir)
            if len(arg_turleri) != 2:
                raise TurCikarimHatasi(
                    f"'{hedef_adi}' tek bir liste ya da iki sayı alır; {len(arg_turleri)} argüman verildi", satir=dugum.satir)
            if all(isinstance(t, DegerTur) for t in arg_turleri):
                return DegerTur()
            if isinstance(belkisiz(arg_turleri[0]), MetinTur) and isinstance(arg_turleri[1], MetinTur):
                return MetinTur()
            if any(isinstance(t, BelkiTur) for t in arg_turleri) and all(isinstance(belkisiz(t), SAYI_TURLERI) for t in arg_turleri):
                arg_turleri = [belkisiz(t) for t in arg_turleri]  # boş olan program çalışırken durdurur
            sonuc = None
            for t in arg_turleri:
                if self._bilinmiyor_mu(t):
                    if not self.bilinmeyen_tam:
                        return BosTur()
                    t = TamTur()
                if not isinstance(t, (*KESIRLI_SAYI_TURLERI, MantikTur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' sayı ya da tek bir liste ister, {t} verildi", satir=dugum.satir)
                sonuc = tur_birlestir_degerle(sonuc, t, dugum=dugum) if sonuc is not None else t
            return sonuc

        if norm_ad == "mutlak":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))):
                raise TurCikarimHatasi("mutlak değer için bir sayı gereklidir", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_mutlak")
            return TamTur() if isinstance(t_ic, MantikTur) else t_ic

        if norm_ad == "karekok":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))):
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
            if isinstance(t_ic, MantikTur):
                return TamTur()
            if isinstance(t_ic, (MetinTur, KesirTur, DegerTur)):
                # yerlesik_sayi gibi: noktasız metin tam, noktalı metin ondalık (çalışma anında etiketli); kesir
                # _kesir_ondalik ile gerçek sayı olur (kalansızsa tam); CSV değeri sayıysa kendisi, metinse çözülür
                return GercekTur()
            raise TurCikarimHatasi(f"{t} türü derlemede sayıya dönüştürülemiyor", satir=dugum.satir)

        if norm_ad == "mantik":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_mantik")
            return MantikTur()

        if norm_ad == "sozluk":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_sozluk")
            return self._yeni_sozluk(dugum)

        if norm_ad in ("dizi", "liste"):
            # yerlesik_dizi: tek argüman dizi ya da kümeyse yeni dizide aynı öğeler, öteki durumlarda [argümanlar]
            self._not(dugum, "cagri_turu", "yerlesik_dizi")
            lst = self._yeni_liste(dugum)
            if len(arg_turleri) == 1:
                t = arg_turleri[0]
                if isinstance(t, BelkiTur) and (isinstance(t.ic_tur, (ListeTur, KumeTur)) or self._bilinmiyor_mu(t.ic_tur)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' boş olabilen diziyle derlemede desteklenmiyor", satir=dugum.satir)
                if isinstance(t, (ListeTur, KumeTur)):
                    arg_turleri = [] if self._bilinmiyor_mu(t.eleman_turu) else [t.eleman_turu]
                elif self._bilinmiyor_mu(t):
                    if self.bilinmeyen_tam:
                        raise TurCikarimHatasi(f"'{hedef_adi}' türü belirlenemeyen değerle derlemede desteklenmiyor", satir=dugum.satir)
                    return lst
            for t in arg_turleri:
                try:
                    lst.hucre.kat(t, dugum)
                except TurCikarimHatasi:
                    raise TurCikarimHatasi(f"karışık liste türleri: {lst.eleman_turu} ve {t}", satir=dugum.satir)
            return lst

        if norm_ad == "kesir":
            # yerlesik_kesir: kesir(sayı | "3/4"), kesir(pay, payda); tür hataları çalışma anında yorumlayıcının iletisiyle
            arg_sayisi(1, 2)
            if len(arg_turleri) == 1 or isinstance(belkisiz(arg_turleri[1]), BosDegerTur):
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
            degerli = isinstance(a_t, DegerTur) or isinstance(b_t, DegerTur)
            for t in (a_t, b_t):
                if not (isinstance(t, (KumeTur, DegerTur)) or self._bilinmiyor_mu(t)):
                    raise TurCikarimHatasi(f"'{hedef_adi}' derlemede iki küme ister, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if degerli:
                return MantikTur() if norm_ad == "alt_kume_mi" else self._yeni_kume(dugum, DegerTur())
            if not (isinstance(a_t, KumeTur) and isinstance(b_t, KumeTur)):
                return MantikTur() if norm_ad == "alt_kume_mi" else self._yeni_kume(dugum)
            if norm_ad == "birlesim":
                # Yeni küme iki kaynağın öğe türlerini taşır; kaynaklar birbirine takma ad olmaz
                km = self._yeni_kume(dugum)
                for t in (a_t, b_t):
                    if not self._bilinmiyor_mu(t.eleman_turu):
                        self._kumeye_kat(km, t.eleman_turu, dugum)
                return km
            # A'nın öğeleri B'de aranır: iki küme aynı öğe türünde tutulur (tam ile gerçek gibi temsil genişlemesi)
            self._kumeleri_birlestir(a_t, b_t, dugum)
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
            if len(arg_turleri) > 1 and not isinstance(belkisiz(arg_turleri[1]), (MetinTur, BosDegerTur, BosTur, DegerTur)):
                raise TurCikarimHatasi(f"'{hedef_adi}' ayracı derlemede metin olmalı, {arg_turleri[1]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            soz = self._yeni_sozluk(dugum, MetinTur(), DegerTur())
            # Sonucun öğe türü sonradan değer olabilir (d["satırlar"] = csv_çöz(m)); çözücü sözlüklerin listesini üretir
            self._not(dugum, "bilesik_tur", ListeTur(soz))
            return self._yeni_liste(dugum, soz)

        if norm_ad == "json_coz":
            arg_sayisi(1)
            if not (self._bilinmiyor_mu(belkisiz(arg_turleri[0])) or isinstance(belkisiz(arg_turleri[0]), (MetinTur, DegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede metin bekler, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_json_coz")
            return DegerTur()

        if norm_ad == "json_metin":
            arg_sayisi(1, 2)
            self._not(dugum, "cagri_turu", "yerlesik_json_metin")
            return MetinTur()

        if norm_ad == "grafik_ciz":
            # yerlesik_grafik_ciz(veri, genişlik=40, başlık=boş): sözlük ya da dizi; değer türü hataları çalışma anında
            arg_sayisi(1, 2, 3)
            v_t = arg_turleri[0]
            if not (isinstance(v_t, (ListeTur, SozlukTur, DegerTur)) or self._bilinmiyor_mu(v_t)):
                raise TurCikarimHatasi(f"'grafik_çiz' derlemede sözlük ya da dizi bekler, {v_t} verildi", satir=dugum.satir)
            if len(arg_turleri) > 1:
                g_t = arg_turleri[1]
                if not (isinstance(belkisiz(g_t), KESIRLI_SAYI_TURLERI) or isinstance(g_t, (BosDegerTur, DegerTur))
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
                if not self._eksik_cagri(fn_ic, 1):
                    raise TurCikarimHatasi(f"'{hedef_adi}' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi", satir=dugum.satir)
                fn_ic.hucre.kok().param_hucreleri[0].kat(elem, dugum)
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
                    if not self._eksik_cagri(fn_ic, 1):
                        raise TurCikarimHatasi(f"'{hedef_adi}' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi", satir=dugum.satir)
                    fn_ic.hucre.kok().param_hucreleri[0].kat(elem, dugum)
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
                    if not self._eksik_cagri(t2, 1):
                        raise TurCikarimHatasi(f"'{hedef_adi}' anahtarı tek parametreli bir işlev olmalı, {t2.param_sayisi} parametreli verildi", satir=dugum.satir)
                    t2.hucre.kok().param_hucreleri[0].kat(elem, dugum)
                    anahtar_fn = t2
                elif isinstance(t2, BosDegerTur) or self._bilinmiyor_mu(t2):
                    pass
                else:
                    raise TurCikarimHatasi(f"'{hedef_adi}' ikinci argümanı derlemede işlev ya da mantık değeri olmalı, {t2} verildi", satir=dugum.satir)
            sirali_tur = anahtar_fn.donus_turu if anahtar_fn is not None else elem
            if not (self._bilinmiyor_mu(sirali_tur) or isinstance(belkisiz(sirali_tur), (TamTur, GercekTur, KesirTur, MetinTur, MantikTur, ListeTur, DegerTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayı, metin, mantık ya da dizi değerlerine göre sıralayabilir, {sirali_tur} verildi", satir=dugum.satir)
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
            if norm_ad == "ters" and isinstance(t_ic, (MetinTur, DegerTur)):
                return t_ic
            if isinstance(t_ic, ListeTur):
                sonuc = self._yeni_liste(dugum, t_ic.eleman_turu)
                if norm_ad == "ekli":
                    sonuc.hucre.kat(arg_turleri[1], dugum)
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
            if len(arg_turleri) >= 2:
                t_b = belkisiz(arg_turleri[1])
                if not (self._bilinmiyor_mu(t_b) or isinstance(t_b, (TamTur, GercekTur, KesirTur, BosDegerTur, DegerTur))):
                    raise TurCikarimHatasi(f"'biçimle' basamağı derlemede {arg_turleri[1]} türüyle desteklenmiyor", satir=dugum.satir)
            beklenen = (None, None, (*KESIRLI_SAYI_TURLERI, DegerTur), (MetinTur, BosDegerTur, DegerTur))
            adlar = (None, "basamağı", "genişliği", "hizala değeri")
            for i in range(2, len(arg_turleri)):
                t = arg_turleri[i]
                if not (self._bilinmiyor_mu(t) or isinstance(belkisiz(t), beklenen[i])):
                    raise TurCikarimHatasi(f"'biçimle' {adlar[i]} derlemede {t} türüyle desteklenmiyor", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_bicimle")
            return MetinTur()

        if norm_ad == "yuvarla":
            arg_sayisi(1, 2)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' derlemede yalnızca sayıyla desteklenir, {arg_turleri[0]} verildi", satir=dugum.satir)
            basamak = 0
            if len(arg_dugumleri) == 2:
                basamak = _sabit_tam_degeri(arg_dugumleri[1])
                if basamak is not None:
                    if not -1000 <= basamak <= 1000:
                        raise TurCikarimHatasi("'yuvarla' basamağı derlemede -1000 ile 1000 arasında olmalı", satir=dugum.satir)
                else:
                    t2_ic = belkisiz(arg_turleri[1])
                    if not (self._bilinmiyor_mu(t2_ic) or isinstance(t2_ic, (*KESIRLI_SAYI_TURLERI, MantikTur, BosDegerTur, DegerTur))):
                        raise TurCikarimHatasi(f"'yuvarla' basamağı tam sayı olmalı, {arg_turleri[1]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_yuvarla")
            self._not(dugum, "yuvarla_basamak", basamak)
            return GercekTur() if basamak is None else (TamTur() if basamak <= 0 else GercekTur())

        if norm_ad == "carpim":
            arg_sayisi(1, 2)
            self._not(dugum, "cagri_turu", "yerlesik_carpim")
            return self._toplam_carpim_turu(hedef_adi, arg_turleri, dugum)

        if norm_ad == "ortalama":
            arg_sayisi(1)
            t = arg_turleri[0]
            t_ic = belkisiz(t)
            self._not(dugum, "cagri_turu", "yerlesik_ortalama")
            if "kesir" in self.deger_etiketleri and (
                isinstance(t_ic, DegerTur) or (isinstance(t_ic, ListeTur) and isinstance(t_ic.eleman_turu, DegerTur))
            ):
                return DegerTur()
            if isinstance(t_ic, ListeTur):
                et = belkisiz(t_ic.eleman_turu)  # boş öğede program çalışırken durur
                if self._bilinmiyor_mu(et) or isinstance(et, BosDegerTur):
                    return GercekTur()
                if isinstance(et, KesirTur):
                    return et  # kesir listesinin ortalaması da kesirdir (toplam / uzunluk)
                if isinstance(et, SAYI_TURLERI):
                    return GercekTur()
                raise TurCikarimHatasi(f"'{hedef_adi}' işlevi yalnızca sayılarla çalışır, {et} verildi", satir=dugum.satir)
            if self._bilinmiyor_mu(t_ic):
                return GercekTur()
            raise TurCikarimHatasi(f"'{hedef_adi}' bir sayı listesi ister, {t} verildi", satir=dugum.satir)

        if norm_ad in ("taban", "tavan"):
            arg_sayisi(1)
            t_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))):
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
            elif isinstance(hedef_ic, DegerTur):
                self._degere_kat(aranan_t, "aranan değer", dugum)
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
                aranan_t, anahtar_t = self._anahtar_turu(aranan_t, dugum), hedef_ic.anahtar_turu
                if not self._bilinmiyor_mu(anahtar_t) and not self._kesin_ayrik_mi(aranan_t, anahtar_t):
                    self._esitlik_uyumu(aranan_t, anahtar_t, dugum)
            elif isinstance(hedef_ic, KumeTur):
                self._kume_elemani_denetle(aranan_t, dugum)
                if not self._kesin_ayrik_mi(aranan_t, hedef_ic.eleman_turu):
                    self._kumeye_kat(hedef_ic, aranan_t, dugum)
            self._not(dugum, "cagri_turu", "yerlesik_icerir_mi")
            return MantikTur()

        if norm_ad == "bul":
            arg_sayisi(2, 3)
            hedef_t, aranan_t = arg_turleri[0], arg_turleri[1]
            hedef_ic = belkisiz(hedef_t)
            if isinstance(hedef_ic, MetinTur):
                if not (self._bilinmiyor_mu(aranan_t) or isinstance(belkisiz(aranan_t), (MetinTur, BosDegerTur))):
                    raise TurCikarimHatasi(f"metnin içinde yalnızca metin aranabilir, {aranan_t} verildi", satir=dugum.satir)
            elif isinstance(hedef_ic, ListeTur):
                elem_t = hedef_ic.eleman_turu
                if not self._bilinmiyor_mu(elem_t) and not self._kesin_ayrik_mi(aranan_t, elem_t):
                    self._esitlik_uyumu(aranan_t, elem_t, dugum)
            elif not (self._bilinmiyor_mu(hedef_ic) or isinstance(hedef_ic, (BosDegerTur, DegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' bir metin ya da liste ister, {hedef_t} verildi", satir=dugum.satir)
            if len(arg_turleri) == 3:
                self._tam_baglami(arg_turleri[2], f"'{hedef_adi}' başlangıcı", dugum)
            self._not(dugum, "cagri_turu", "yerlesik_bul")
            return tur_birlestir(TamTur(), BosDegerTur(), dugum=dugum)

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
            if isinstance(t_ic, KayitSozlukTur):
                raise TurCikarimHatasi(f"'temizlen' '{t_ic.ad}' sözlüğünde derlemede desteklenmiyor", satir=dugum.satir)
            if isinstance(t_ic, (ListeTur, SozlukTur, DegerTur)):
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
                    if not self._eksik_cagri(t2, 1):
                        raise TurCikarimHatasi(
                            f"'{hedef_adi}' anahtarı tek parametreli bir işlev olmalı, {t2.param_sayisi} parametreli verildi",
                            satir=dugum.satir,
                        )
                    t2.hucre.kok().param_hucreleri[0].kat(elem, dugum)
                    anahtar_fn = t2
                elif isinstance(t2, BosDegerTur) or self._bilinmiyor_mu(t2):
                    pass
                else:
                    raise TurCikarimHatasi(
                        f"'{hedef_adi}' ikinci argümanı derlemede işlev ya da mantık değeri olmalı, {t2} verildi",
                        satir=dugum.satir,
                    )
            sirali_tur = anahtar_fn.donus_turu if anahtar_fn is not None else elem
            if not (self._bilinmiyor_mu(sirali_tur) or isinstance(belkisiz(sirali_tur), (TamTur, GercekTur, KesirTur, MetinTur, MantikTur, ListeTur, DegerTur, BosDegerTur))):
                raise TurCikarimHatasi(
                    f"'{hedef_adi}' derlemede yalnızca sayı, metin, mantık ya da dizi değerlerine göre sıralayabilir, {sirali_tur} verildi",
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
            arg_sayisi(1, 2, 3)
            for i, (t, ad_tr) in enumerate(zip(arg_turleri[1:], ("başlangıcı", "adedi"))):
                if not (i == 1 and isinstance(t, BosDegerTur)):
                    self._tam_baglami(t, f"'{hedef_adi}' {ad_tr}", dugum)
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
                if not (self._bilinmiyor_mu(el_ic) or isinstance(el_ic, (*KESIRLI_SAYI_TURLERI, DegerTur))):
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
                if not (self._bilinmiyor_mu(el_ic) or isinstance(el_ic, (*KESIRLI_SAYI_TURLERI, DegerTur))):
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
            return self._kayit_turu(dugum, DOSYA_BILGISI_TUR)

        if norm_ad == "sembolik_bag_oku":
            arg_sayisi(1)
            yol_ic = belkisiz(arg_turleri[0])
            if not (self._bilinmiyor_mu(yol_ic) or isinstance(yol_ic, (MetinTur, BosDegerTur))):
                raise TurCikarimHatasi(f"'{hedef_adi}' dosya yolu olarak metin ister, {arg_turleri[0]} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", "yerlesik_sembolik_bag_oku")
            return tur_birlestir(MetinTur(), BosDegerTur(), dugum=dugum)

        if norm_ad in ("dosya_kopyala", "dosya_tasi", "sembolik_bag_olustur"):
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

        if norm_ad in HTTP_YERLESIKLERI or norm_ad in SUREC_YERLESIKLERI:
            en_az, args_tr = HTTP_YERLESIKLERI.get(norm_ad) or SUREC_YERLESIKLERI[norm_ad]
            arg_sayisi(*range(en_az, len(args_tr) + 1))
            for tur_ad, t in zip(args_tr, arg_turleri):
                t_ic = belkisiz(t)
                if self._bilinmiyor_mu(t_ic) or isinstance(t_ic, BosDegerTur):
                    continue
                if tur_ad == "tam":
                    uygun = isinstance(t_ic, SAYI_TURLERI)
                elif tur_ad == "sayı":
                    uygun = isinstance(t_ic, (TamTur, GercekTur, KesirTur))
                elif tur_ad == "içerik":
                    uygun = isinstance(t_ic, MetinTur) or isinstance(t_ic, ListeTur) and (
                        self._bilinmiyor_mu(belkisiz(t_ic.eleman_turu)) or isinstance(belkisiz(t_ic.eleman_turu), SAYI_TURLERI))
                    tur_ad = "metin ya da bayt listesi"
                elif tur_ad == "metin listesi":
                    uygun = isinstance(t_ic, ListeTur) and (
                        self._bilinmiyor_mu(belkisiz(t_ic.eleman_turu)) or isinstance(belkisiz(t_ic.eleman_turu), MetinTur))
                else:
                    uygun = isinstance(t_ic, MetinTur)
                if not uygun:
                    raise TurCikarimHatasi(f"'{hedef_adi}' burada {tur_ad} ister, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad == "komut_calistir":
                return self._kayit_turu(dugum, KOMUT_SONUCU_TUR)
            if norm_ad in ("http_dinle", "surec_baslat", "surec_bitir"):
                return TamTur()
            if norm_ad == "http_bekle":
                return tur_birlestir(self._kayit_turu(dugum, HTTP_ISTEGI_TUR), BosDegerTur(), dugum=dugum)
            if norm_ad in ("http_baslik", "surec_oku"):
                return tur_birlestir(MetinTur(), BosDegerTur(), dugum=dugum)
            if norm_ad == "http_govde":
                return self._yeni_liste(dugum, TamTur())
            return MantikTur() if norm_ad in ("http_dosya_gonder", "http_kapat") else BosDegerTur()

        # ---- Aşama 4.1: metin kodlama, trigonometri, yakın_mı, kes_*, bit_*, zaman/bekle, kopya/say/grupla ----
        if norm_ad in ("bayt_sayisi", "baytlar", "karakter_sayisi", "karakterler"):
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", f"yerlesik_{norm_ad}")
            if norm_ad in ("bayt_sayisi", "karakter_sayisi"):
                return TamTur()
            return self._yeni_liste(dugum, TamTur() if norm_ad == "baytlar" else MetinTur())

        if norm_ad in ("sinus", "kosinus", "tanjant", "arksinus", "arkkosinus", "arktanjant", "ln", "ustel", "logaritma"):
            arg_sayisi(1, 2 if norm_ad in ("logaritma", "arktanjant") else 1)
            for t in arg_turleri:
                t_ic = belkisiz(t)
                if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))):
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
                    or isinstance(t_ic, (*KESIRLI_SAYI_TURLERI, MantikTur))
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
                if not (self._bilinmiyor_mu(t_ic) or isinstance(t_ic, KESIRLI_SAYI_TURLERI) or isinstance(t, BosDegerTur)):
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

        if norm_ad == "temizle":
            arg_sayisi(0)
            self._not(dugum, "cagri_turu", "yerlesik_temizle")
            return BosDegerTur()

        if norm_ad == "kopya":
            arg_sayisi(1)
            self._not(dugum, "cagri_turu", "yerlesik_kopya")
            return self._kopya_turu(dugum, arg_turleri[0])

        if norm_ad == "say":
            arg_sayisi(1, 2)
            kol_t = arg_turleri[0]
            kol_ic = belkisiz(kol_t)
            if isinstance(kol_ic, KayitSozlukTur):
                raise TurCikarimHatasi(f"'say' '{kol_ic.ad}' sözlüğünde derlemede desteklenmiyor", satir=dugum.satir)
            if len(arg_turleri) == 1:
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
                if not self._eksik_cagri(olcut_ic, 1):
                    raise TurCikarimHatasi(
                        f"'say' tek parametreli bir işlev ister, {olcut_ic.param_sayisi} parametreli verildi",
                        satir=dugum.satir,
                    )
                if not isinstance(kol_ic, (SozlukTur, BosDegerTur)):
                    olcut_ic.hucre.kok().param_hucreleri[0].kat(elem, dugum)
            elif isinstance(kol_ic, ListeTur):
                elem_t = kol_ic.eleman_turu
                if not self._bilinmiyor_mu(elem_t) and not self._kesin_ayrik_mi(olcut_ic, elem_t):
                    self._esitlik_uyumu(olcut_ic, elem_t, dugum)
            elif isinstance(kol_ic, (MetinTur, SozlukTur, BosDegerTur, DegerTur)) or self._bilinmiyor_mu(kol_ic):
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
                if not self._eksik_cagri(fn_ic, 1):
                    raise TurCikarimHatasi(
                        f"'grupla' tek parametreli bir işlev ister, {fn_ic.param_sayisi} parametreli verildi",
                        satir=dugum.satir,
                    )
                fn_ic.hucre.kok().param_hucreleri[0].kat(elem, dugum)
                k_tur = fn_ic.donus_turu
            elif self._bilinmiyor_mu(fn_ic):
                k_tur = BosTur()
            else:
                raise TurCikarimHatasi(f"'grupla' ikinci argüman olarak işlev ister, {fn_t} verildi", satir=dugum.satir)
            if not (anahtar_olabilir_mi(k_tur) or deger_olabilir_mi(k_tur)):
                raise TurCikarimHatasi(
                    f"'grupla' anahtar türü olarak {k_tur} derlemede desteklenmiyor",
                    satir=dugum.satir,
                )
            k_tur = self._anahtar_turu(k_tur, dugum)
            self._not(dugum, "cagri_turu", "yerlesik_grupla")
            grup_liste = self._yeni_liste((dugum, "grupla_liste"), elem)
            return self._yeni_sozluk(dugum, anahtar_turu=k_tur, deger_turu=grup_liste)

        if norm_ad in CIZIM_YERLESIKLERI:
            en_az, en_cok, sonuc = CIZIM_YERLESIKLERI[norm_ad]
            arg_sayisi(*range(en_az, en_cok + 1))
            beklenen, ne = ((MetinTur,), "metin") if norm_ad in ("renk", "cizim_kaydet") else (SAYI_TURLERI, "sayı")
            for t in arg_turleri:
                if not (self._bilinmiyor_mu(t) or isinstance(t, (*beklenen, DegerTur))):  # değere çevrilip yeniden denenir
                    raise TurCikarimHatasi(f"'{hedef_adi}' {ne} ister, {t} verildi", satir=dugum.satir)
            self._not(dugum, "cagri_turu", f"yerlesik_cizim_{norm_ad}")
            return self._yeni_liste(dugum, GercekTur()) if sonuc == "konum" else sonuc()

        if norm_ad in yerlesik_adlari():
            raise TurCikarimHatasi(f"'{hedef_adi}' işlevi derlemede henüz desteklenmiyor", satir=dugum.satir)
        # Hiçbir yerde tanımlı olmayan işlev: yorumlayıcıdaki gibi çağrıldığı anda çalışma hatası
        if ufcs_kalip is not None and hedef_adi != "eklen":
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
        return yerlesik_norm(ad) in yerlesik_adlari()

    def _belki_ufcs_hedefi(self, ad, islev=IslevTur):
        """Boş olabilen kalıp alıcısında 'o.ad(...)': alıcı boşsa yorumlayıcı niteliği bulamaz, ortamda aynı adla
        çağrılabilir değer arar (yerel, küresel, kullanıcı işlevi, kalıp, yerleşik); bulursa UFCS ile çağırır, bulamazsa
        "'boş' nesnesinde nitelik erişimi yapılamaz" der. None: çağrılabilir ad yok (C'de nitelik tuzağı); "islev" /
        "yerlesik": boş dalı o kullanıcı işlevine / yerleşiğe UFCS olarak derlenir; "desteksiz": sonuç değişkenin o an
        atanmış olmasına ya da tuttuğu değere bağlı (aynı adlı değişken işlevle birlikte, işlev tutan değişken, kalıp).
        islev: işlev tutabilen türler."""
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
        norm_ad = yerlesik_norm(ad)
        islev_var = gorunur and hedef_adi in self.islev_tanimlari
        yerlesik_var = norm_ad in yerlesik_adlari()
        if degiskenler:
            # Atanmış değişken adı gölgeler (işlev tutmuyorsa nitelik hatası); atanmamışsa arama aynı adlı işleve sürer
            if islev_var or yerlesik_var or any(isinstance(belkisiz(t), islev) for t in degiskenler):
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
            bos_c.hedef.ufcs_yukleme = getattr(n, "ufcs_yukleme", None)
            sentetik = (gecici_dolu, gecici_bos, dolu_c, bos_c)
            dugum._belki_ufcs_sentetik = sentetik
        gecici_dolu, gecici_bos, dolu_c, bos_c = sentetik
        bos_alici = alici_turu if hedef == "islev" else BosDegerTur()
        for g, t in ((gecici_dolu, alici_turu.ic_tur), (gecici_bos, bos_alici)):
            self._not(g, "ortaklik_gecici_tur", t)
            self._not(g, "cikarilan_tur", t)
        # Kesin turda dalların kesin hataları ayrı izlenir; ortak argümanlardaki kesin hata iki dalda da çıkar (programın)
        kayitli, eski_kosullu = self.bekleyen_kesin, self.kosullu
        self.bekleyen_kesin = None
        try:
            dolu_t = self._ifade_analiz_et(dolu_c)
        finally:
            dolu_kesin, self.kosullu = self.bekleyen_kesin, eski_kosullu
            self.bekleyen_kesin = kayitli if kayitli is not None else dolu_kesin
        kayitli, kayitli_uyari = self.bekleyen_kesin, self.uyarisiz_dal
        self.bekleyen_kesin, self.uyarisiz_dal = None, True
        try:
            bos_t = self._ifade_analiz_et(bos_c)
            bos_kesin = self.bekleyen_kesin
        except TurCikarimHatasi:
            if self.kesin:
                raise bos_ret from None
            bos_t = bos_kesin = None  # ilk turlarda dalın hatası beklenir; karar kesin turda verilir
        finally:
            self.bekleyen_kesin, self.uyarisiz_dal, self.kosullu = kayitli, kayitli_uyari, eski_kosullu
        tuzak = None
        if bos_kesin is not None and dolu_kesin is None:
            if (hedef == "yerlesik" and getattr(bos_kesin, "calisma_sinifi", None) == "CalismaZamaniHatasi"
                    and (bos_kesin.satir, bos_kesin.sutun) == (bos_c.satir, bos_c.sutun)):
                tuzak = (bos_kesin.mesaj, bos_kesin.ipucu)
                bos_t = None
            else:
                raise bos_ret
        try:
            sonuc = tur_birlestir_degerle(dolu_t, bos_t, dugum=dugum)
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

    def _deger_adaylari(self):
        return [kb for kb in self.kalip_bilgileri.values() if kb.degerde]

    def _yalniz_ufcs_mi(self, m_ad, adaylar):
        """Çalışma anı değerinde x.m_ad(...): değer hangi kalıptan olursa olsun ad onun üyesi değil, ama bir işleve, kalıba,
        yerleşiğe ya da değişkene bağlı (ya da ortaklık adı): çağrı öteki alıcılardaki gibi çözülür."""
        dogrudan = m_ad == "eklen" or self._dogrudan_cagrilabilir_mi(m_ad)
        kok = None if dogrudan else ortaklik_koku(m_ad)
        if any(m_ad in kb.alan_turleri or m_ad in kb.metotlar or kok in kb.alan_turleri for kb in adaylar):
            return False
        for kb in adaylar:
            if m_ad not in kb.eksik_adlari:
                kb.eksik_adlari.append(m_ad)  # ad o an işlev tutmuyorsa nitelik hatası (öneriyle)
        return dogrudan or kok is not None and self._kok_cagrilabilir_mi(kok)

    def _deger_nitelik_okuma_analiz_et(self, e, adaylar):
        """Çalışma anı değeri alıcısında o.alan / o.metot okuma: aday kalıpların her birinde statik yol çözülür,
        sonuç türleri tur_birlestir_degerle ile birleşir."""
        onbellek = getattr(e, "_deger_okuma_sentetik", None)
        if onbellek is None:
            onbellek = e._deger_okuma_sentetik = {}
        dallar = []
        for kb in adaylar:
            if e.nitelik in kb.alan_turleri:
                dallar.append((kb, "alan", None, kb.alan_turleri[e.nitelik]))
            elif e.nitelik in kb.metotlar:
                n_dal = onbellek.get(kb.ad)
                if n_dal is None:
                    gecici = OrtaklikGeciciDugumu(satir=e.hedef.satir, sutun=e.hedef.sutun)
                    n_dal = NitelikErisimDugumu(gecici, e.nitelik, satir=e.satir, sutun=e.sutun)
                    onbellek[kb.ad] = n_dal
                t_o = KalipTur(kb.ad, kb)
                self._not(n_dal.hedef, "ortaklik_gecici_tur", t_o)
                self._not(n_dal.hedef, "cikarilan_tur", t_o)
                self._not(n_dal, "nitelik_turu", "bagli_metot")
                t = self._bagli_metot_turu_al(kb, kb.metotlar[e.nitelik], n_dal)
                self._not(n_dal, "cikarilan_tur", t)
                dallar.append((kb, "metot", n_dal, t))
            else:
                if e.nitelik not in kb.eksik_adlari:
                    kb.eksik_adlari.append(e.nitelik)
                dallar.append((kb, "yok", None, None))
        sonuc = BosTur()
        for _kb, _kip, _dal, t in dallar:
            if t is not None:
                sonuc = tur_birlestir_degerle(sonuc, t, dugum=e)
        self._not(e, "nitelik_turu", "deger_kalip_okuma")
        self._not(e, "deger_okuma_dallari", dallar)
        return sonuc

    def _deger_nitelik_atama_analiz_et(self, d, adaylar):
        """Çalışma anı değeri alıcısında o.alan = v / o.alan op= v: tanımlı kalıplarda alan türünü günceller."""
        alan = d.hedef.nitelik
        sag = self._ifade_analiz_et(d.deger)
        dallar = []
        o = self.aktif_kisa_ornegi if self.aktif_kisa_ornegi is not None else self.aktif_islev_ornegi
        aday_konumlari = getattr(d, "_aday_islem_konumlari", None)
        if aday_konumlari is None:
            aday_konumlari = {}
            d._aday_islem_konumlari = aday_konumlari
        for kb in adaylar:
            if d.islec == "=" and alan not in kb.alan_turleri and alan not in kb.metotlar and not self.kesin \
                    and not kb.yerlesik_nesne:
                self._alan_ekle(kb, alan)
            if alan in kb.alan_turleri:
                kb_tuzak = None
                if d.islec == "=":
                    yeni = sag
                else:
                    eski = kb.alan_turleri[alan]
                    konum = aday_konumlari.get(kb.ad)
                    if konum is None:
                        konum = type("_AdayIslemKonumu", (), {"satir": d.satir, "sutun": d.sutun})()
                        aday_konumlari[kb.ad] = konum
                    konum.kesin_tuzak = None
                    if o is not None and konum in o.notlar:
                        o.notlar[konum].pop("kesin_tuzak", None)
                    self.tuzak_uyarilari.pop(konum, None)
                    yeni = self._kosullu_analiz(konum, lambda k, eski=eski: self._iki_terimli_islem_turu(eski, d.islec[:-1], sag, k))
                    kb_tuzak = _not_oku(o.notlar if o is not None else None, konum, "kesin_tuzak")
                self._deger_tasiyabilir_mi(yeni, d)
                self._tabloya_isle(kb.alan_turleri, kb.alan_satirlari, alan, yeni, d.satir, d)
                dallar.append((kb, True, yeni, kb_tuzak))
            else:
                if d.islec != "=" and alan not in kb.eksik_adlari:
                    kb.eksik_adlari.append(alan)
                dallar.append((kb, False, None, None))
        self._not(d, "hedef_deger_kalip", True)
        self._not(d, "deger_atama_dallari", dallar)

    def _deger_nitelik_cagrisi_analiz_et(self, dugum, adaylar):
        """Çalışma anı değeri alıcısında o.m(...): alıcı ve argümanlar bir kez değerlendirilir; her aday kalıp kendi
        imzasına göre bağlanır; kalıpta olmayan ad varsa UFCS ya da çalışma anı nitelik hatası üretilir."""
        n = dugum.hedef
        m_ad = n.nitelik
        zincir_nitelik = getattr(dugum, "zincir_isleyici_cagrisi", False)
        arg_dugumleri = [a.deger if isinstance(a, AdliArgumanDugumu) else a for a in dugum.argumanlar]
        arg_turleri = [self._ifade_analiz_et(a) for a in arg_dugumleri]

        sentetik = getattr(dugum, "_deger_cagri_sentetik", None)
        if sentetik is None:
            arg_geciciler = [OrtaklikGeciciDugumu(satir=a.satir, sutun=a.sutun) for a in arg_dugumleri]
            arg_sablonu = [
                AdliArgumanDugumu(a.ad, g, satir=a.satir, sutun=a.sutun) if isinstance(a, AdliArgumanDugumu) else g
                for a, g in zip(dugum.argumanlar, arg_geciciler)
            ]
            sentetik = (arg_geciciler, arg_sablonu, {}, [None])
            dugum._deger_cagri_sentetik = sentetik
        arg_geciciler, arg_sablonu, kalip_onbellek, ufcs_onbellek = sentetik
        for g, t in zip(arg_geciciler, arg_turleri):
            self._not(g, "ortaklik_gecici_tur", t)
            self._not(g, "cikarilan_tur", t)

        ufcs_hedef = kok = None
        if not zincir_nitelik:
            ufcs_hedef = self._belki_ufcs_hedefi(m_ad, (IslevTur, DegerTur))
            if ufcs_hedef is None:
                kok = ortaklik_koku(m_ad)  # x.alan_daş(y): alanı olan kalıpta alan, öteki değerlerde işlev ortaklığı
                ufcs_hedef = kok and self._belki_ufcs_hedefi(kok, (IslevTur, DegerTur))
        ufcs_aktif = ufcs_hedef in ("islev", "yerlesik")

        def cagri_kur(hedef_ifade, ufcs_dali=False):
            args_kopya = [
                AdliArgumanDugumu(a.ad, a.deger, satir=a.satir, sutun=a.sutun) if isinstance(a, AdliArgumanDugumu) else a
                for a in arg_sablonu
            ]
            c = IslevCagrisiDugumu(
                NitelikErisimDugumu(hedef_ifade, m_ad, satir=n.satir, sutun=n.sutun),
                args_kopya, satir=dugum.satir, sutun=dugum.sutun, tur_argumanlari=dugum.tur_argumanlari
            )
            c.belki_ufcs_dali = ufcs_dali
            c.zincir_isleyici_cagrisi = zincir_nitelik
            c.hedef.ufcs_yukleme = getattr(n, "ufcs_yukleme", None)
            return c

        kalip_dallari = []
        kayitli_kesin = self.bekleyen_kesin
        self.bekleyen_kesin = None
        dolu_kesin = None
        try:
            for kb in adaylar:
                if m_ad in kb.alan_turleri or m_ad in kb.metotlar or kok in kb.alan_turleri:
                    kayit = kalip_onbellek.get(kb.ad)
                    if kayit is None:
                        gecici_kb = OrtaklikGeciciDugumu(satir=n.hedef.satir, sutun=n.hedef.sutun)
                        kayit = kalip_onbellek[kb.ad] = (gecici_kb, cagri_kur(gecici_kb, False))
                    gecici_kb, cagri_kb = kayit
                    kt = KalipTur(kb.ad, kb)
                    self._not(gecici_kb, "ortaklik_gecici_tur", kt)
                    self._not(gecici_kb, "cikarilan_tur", kt)
                    try:
                        # Bu dala yalnız alıcı kb örneğiyse girilir: yöntemin gövdesindeki kesin hata programı durdurmaz
                        bt = self._kosullu_analiz(cagri_kb)
                        kalip_dallari.append((kb, "cagri", cagri_kb, bt))
                    except TurCikarimHatasi as h:
                        if h.kesin:
                            kalip_dallari.append((kb, "tuzak_once", (h.mesaj, h.ipucu, True), None))
                        else:
                            raise
                    if self.bekleyen_kesin is not None and dolu_kesin is None:
                        dolu_kesin = self.bekleyen_kesin
                    self.bekleyen_kesin = None
                elif ufcs_hedef is not None:
                    kalip_dallari.append((kb, "ufcs", None, None))
                else:
                    if m_ad not in kb.eksik_adlari:
                        kb.eksik_adlari.append(m_ad)
                    kalip_dallari.append((kb, "yok", None, None))
        finally:
            self.bekleyen_kesin = kayitli_kesin if kayitli_kesin is not None else dolu_kesin

        ufcs_bilgi = None
        if ufcs_aktif:
            if ufcs_onbellek[0] is None:
                gecici_ufcs = OrtaklikGeciciDugumu(satir=n.hedef.satir, sutun=n.hedef.sutun, kaynak=n.hedef)
                ufcs_onbellek[0] = (gecici_ufcs, cagri_kur(gecici_ufcs, True))
            gecici_ufcs, cagri_ufcs = ufcs_onbellek[0]
            self._not(gecici_ufcs, "ortaklik_gecici_tur", DegerTur())
            self._not(gecici_ufcs, "cikarilan_tur", DegerTur())
            kayitli = self.bekleyen_kesin
            self.bekleyen_kesin = None
            ufcs_t = ufcs_tuzak = None
            try:
                ufcs_t = self._ifade_analiz_et(cagri_ufcs)
                ufcs_kesin = self.bekleyen_kesin
            except TurCikarimHatasi:
                if self.kesin:
                    raise
                ufcs_kesin = None
            finally:
                self.bekleyen_kesin = kayitli
            if ufcs_kesin is not None and getattr(ufcs_kesin, "calisma_sinifi", None) == "CalismaZamaniHatasi":
                ufcs_tuzak = (ufcs_kesin.mesaj, ufcs_kesin.ipucu)
                ufcs_t = None
            ufcs_bilgi = (gecici_ufcs, cagri_ufcs, ufcs_t, ufcs_tuzak)
        elif ufcs_hedef is not None:  # sonuç, aynı adlı değişkenin o anki değerine ya da kalıba bağlı
            ufcs_bilgi = (None, None, None, (f"Derlenmiş programda bu değerde '.{m_ad}()' çağrılamaz: '{kok or m_ad}' aynı zamanda "
                                             "bir değişkenin ya da kalıbın adı.", "Değişkene ya da kalıba başka bir ad ver."))

        sonuc = BosTur()
        for _kb, _kip, _dal, bt in kalip_dallari:
            if bt is not None:
                sonuc = tur_birlestir_degerle(sonuc, bt, dugum=dugum)
        if ufcs_bilgi is not None and ufcs_bilgi[2] is not None:
            sonuc = tur_birlestir_degerle(sonuc, ufcs_bilgi[2], dugum=dugum)
        self._not(dugum, "cagri_turu", "deger_nitelik_cagri")
        self._not(dugum, "deger_arg_geciciler", (arg_dugumleri, arg_turleri, arg_geciciler))
        self._not(dugum, "deger_kalip_dallari", kalip_dallari)
        self._not(dugum, "deger_ufcs_dali", ufcs_bilgi)
        return sonuc

    def _kok_cagrilabilir_mi(self, kok, islev=(IslevTur, BosTur, DegerTur)):
        """Ortaklık adının kökü (f_daş'ta f) işlev olabilir mi? islev: işlev tutabilen değişken türleri."""
        yt = self._yerel_tur_bul(kok)
        if yt is not None:
            return isinstance(belkisiz(yt), islev)
        kok_hedef = kok
        ufcs_map = self.modul_ufcs_haritasi.get(self.aktif_modul_id)
        if ufcs_map and kok_hedef in ufcs_map:
            kok_hedef = ufcs_map[kok_hedef]
        if self._kuresel_gorunur_mu(kok_hedef):
            if kok_hedef in self.islev_tanimlari or kok_hedef in self.kalip_bilgileri:
                return True
            if kok_hedef in self.global_turler:
                return isinstance(belkisiz(self.global_turler[kok_hedef]), islev)
        return yerlesik_norm(kok) in yerlesik_adlari()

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
        if isinstance(alici_turu, BelkiTur) and self._kok_cagrilabilir_mi(kok, (IslevTur, BosTur)):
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
        for bt in konumsal_turler:
            bt_ic = belkisiz(bt)
            adaylar = ([self.kalip_bilgileri[bt_ic.ad]] if isinstance(bt_ic, KalipTur)
                       else self._deger_adaylari() if isinstance(bt_ic, DegerTur) else ())
            for kb_i in adaylar:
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
          dugum.kuresel_yazma_denetimi: işlevde, henüz tanımlanmamış olabilecek bir küresele atama (yalnız işlevin bir
          kısa işlevi o adı kullanıyorsa: derlenmiş program atama anında küresel yoksa açıkça durur; ötekilerde yorumlayıcıdaki
          gibi yerel oluşur, bkz. kosullu_yereller)
        """
        self.kuresel_bayrak = set()
        self.yerel_bayrak = {}    # işlev/metot adı -> bayraklı yerel adlar
        self.golge_adlari = {}    # işlev/metot adı -> 'değişken' ile bildirilmiş ve modül düzeyinde de olan yereller
        self.dis_islev_golgeleri = {}  # işlev/metot adı -> 'değişken' ile bildirilmiş ve dıştaki işlev/kalıp/yerleşiği gölgeleyen adlar
        self.kosullu_yereller = {}  # işlev/metot adı -> bildirilmeden atanan, atama anında küresel yoksa yerel olan adlar
        self._da_kapsam = None
        self._da_islev = None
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
        self._kureselsiz_adaylar = self._tum_adaylar - set(self.global_turler)
        self._da_kuresel_adaylar = None

        # 1. Her yüklenen modülün üst düzey gövdesini DAG sırasıyla bir kez çözümle,
        #    ardından ana programı yürü. İlk kullanıcı çağrısından önce kesin atanmış küreseller güvenli sayılır.
        self.modul_guvenli_kureseller = {}
        modul_kesin_atanan = {}
        modul_cagri_var = {}

        def da_modul(m_id):
            if m_id in modul_kesin_atanan:
                return modul_kesin_atanan[m_id]
            blok = self.modul_bloklari.get(m_id)
            if blok is None:
                modul_kesin_atanan[m_id] = frozenset()
                modul_cagri_var[m_id] = False
                self.modul_guvenli_kureseller[m_id] = frozenset()
                return frozenset()
            eski_m = self._da_modul_id
            eski_k = self._da_kapsam
            self._da_modul_id = m_id
            self._da_kapsam = None
            m_A = frozenset()
            m_guv = None
            cagri = False
            try:
                for st in blok.govde or ():
                    if isinstance(st, ModulYukleDugumu):
                        alt_A = da_modul(st.mod_id)
                        if m_guv is None and modul_cagri_var.get(st.mod_id):
                            m_guv = m_A
                            cagri = True
                        m_A = m_A | alt_A
                        continue
                    if self._kullanici_cagrisi_var_mi(st):
                        cagri = True
                        if m_guv is None:
                            m_guv = m_A
                    sonra = self._da_deyim(st, m_A)
                    if sonra is not None:
                        m_A = sonra
            finally:
                self._da_modul_id = eski_m
                self._da_kapsam = eski_k
            modul_kesin_atanan[m_id] = m_A
            modul_cagri_var[m_id] = cagri
            self.modul_guvenli_kureseller[m_id] = m_A if m_guv is None else m_guv
            return m_A

        self._da_modul_fn = da_modul

        A = frozenset()
        self.guvenli_kureseller = None

        def ust_adim_yuru(liste, mevcut_A):
            for d in liste or ():
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, OrneklerDugumu, ModulBlokDugumu)):
                    continue
                if isinstance(d, ModulYukleDugumu):
                    alt_A = da_modul(d.mod_id)
                    if self.guvenli_kureseller is None and modul_cagri_var.get(d.mod_id):
                        self.guvenli_kureseller = mevcut_A
                    mevcut_A = mevcut_A | alt_A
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
        # Yalnız koşul/döngü/işlev içinden yüklenen modüllerin gövdelerini de çözümle
        for m_id in sorted(self.modul_bloklari):
            da_modul(m_id)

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
            ilk_adlar = set(param_adlari) | ek_set | set(getattr(fn, "yakalama", ()))
            self._da_islev = fn
            fn_guv = self._etkin_guvenli_kureseller()
            kosullu = {a for a in (atanan - bildirilen - ilk_adlar) & kendi_mod_adlari
                       if a not in fn_guv and a in self.global_turler}
            if kosullu:
                kosullu -= self._kisa_islevlerde_gecen(fn.govde)
                for o in self.islev_ornekleri.values():
                    if o.ad == ad:
                        o.yerel_turler.update((a, self.global_turler[a]) for a in sorted(kosullu))
            self.kosullu_yereller[ad] = kosullu
            yereller = ilk_adlar | bildirilen | (atanan - kendi_mod_adlari) | kosullu
            self.golge_adlari[ad] = ((bildirilen - ilk_adlar) & kendi_mod_adlari) | kosullu
            if self.modul_sayac > 0:
                dis_adlar = self.modul_aday_gorunen.get(fn_mod_id, set()) | yerlesik_adlari()
            else:
                dis_adlar = set(self.islev_tanimlari) | set(self.kalip_bilgileri) | yerlesik_adlari()
            self.dis_islev_golgeleri[ad] = {
                a for a in (bildirilen - ilk_adlar) - kendi_mod_adlari
                if a in dis_adlar or yerlesik_norm(a) in dis_adlar
            }
            self.yerel_bayrak[ad] = set()
            self._da_kapsam = (ad, yereller)
            self._da_olasi = set()
            self._da_blok(fn.govde, frozenset(ilk_adlar))
        # 3. Çağrılarda hesaplanan varsayılan parametre ifadeleri (Aşama 3.2b): tanım ortamında (küresel bağlam) ve her
        #    çağrıda hesaplanır; küresel okumalar işlev gövdesindeki gibi denetlenir
        self._da_islev = None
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

    @staticmethod
    def _kisa_islevlerde_gecen(deyimler):
        """Deyimlerdeki kısa işlevlerin gövdelerinde geçen değişken adları."""
        from petek.calisma import _dugum_alanlari
        adlar = set()

        def gez(x, icinde):
            if isinstance(x, dict):
                x = list(x.values())
            if isinstance(x, (list, tuple)):
                for y in x:
                    gez(y, icinde)
            elif isinstance(x, Dugum):
                if icinde and isinstance(x, DegiskenDugumu):
                    adlar.add(x.ad)
                icinde = icinde or isinstance(x, KisaIslevDugumu)
                for alan in _dugum_alanlari(type(x)):
                    gez(getattr(x, alan, None), icinde)

        gez(deyimler, False)
        return adlar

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
                sinif = type(n)
                for alan in _dugum_alanlari(sinif):
                    val = getattr(n, alan, None)
                    if isinstance(val, (Dugum, list, tuple)):
                        gez(val)
                ek = _SONRASI_EK_DUGUM_ALANLARI.get(sinif)
                if ek:
                    for alan in ek:
                        val = getattr(n, alan, None)
                        if isinstance(val, (Dugum, list, tuple)):
                            gez(val)
            elif isinstance(n, (list, tuple)):
                for x in n:
                    if isinstance(x, (Dugum, list, tuple)):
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

    def _da_ic_islev(self, ad, A, dugum):
        """İç işlevin (çağrı ya da değer) kullanıldığı nokta: kendisi, çağırdığı iç işlevler ve yakaladığı değişkenler bu
        işlevde kesin tanımlanmış olmalı (yorumlayıcı onları iç işlev çalışırken arar)."""
        fn = self.islev_tanimlari.get(ad)
        for sahip, gerek in getattr(fn, "ic_gerek", None) or ():
            if sahip is not self._da_islev:
                continue
            gerek_ad = gerek if isinstance(gerek, str) else gerek.ad
            if gerek_ad in A:
                continue
            if isinstance(gerek, str):
                neden = f"burada kullanılırken '{gerek}' değişkeninin değeri olmayabilir"
            elif gerek is fn:
                neden = "tanımlanmadan önce kullanılıyor olabilir"
            else:
                neden = f"burada kullanılırken '{gerek.gorunen_ad}' işlevi tanımlanmamış olabilir"
            raise TurCikarimHatasi(f"iç işlev '{fn.gorunen_ad}' {neden} (derlemede desteklenmiyor)",
                                   satir=getattr(dugum, "satir", None), ipucu=self._IC_ISLEV_IPUCU)

    def _da_ortulen_ic(self, ad, A, satir):
        """İç işlevde 'değişken x' bildiriminden önce x: yorumlayıcı dıştaki işlevin x'ini kullanır."""
        if self._da_kapsam is not None and ad not in A and ad in getattr(self._da_islev, "ic_ortulen", ()):
            raise TurCikarimHatasi(
                f"'{ad}', iç işlevde 'değişken {ad}' bildiriminden önce kullanılıyor; o noktada dıştaki işlevin değişkenidir "
                "(derlemede desteklenmiyor)", satir=satir, ipucu="İç işlevdeki değişkene başka bir ad ver")

    def _da_deyim(self, d, A):
        if isinstance(d, IcIslevIsaretiDugumu):
            return A | {d.tanim.ad}
        if isinstance(d, TuzakDugumu):
            self._hazir_notla(d, A)
            return None
        if isinstance(d, ModulBlokDugumu):
            eski_m = self._da_modul_id
            self._da_modul_id = d.mod_id
            try:
                return self._da_blok(d.govde, A)
            finally:
                self._da_modul_id = eski_m
        if isinstance(d, ModulYukleDugumu):
            alt_A = self._da_modul_fn(d.mod_id)
            return A | alt_A if self._da_kapsam is None else A
        if isinstance(d, DegiskenTanimDugumu):
            self._da_ifade(d.deger, A)
            return A | {d.ad}
        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                self._hazir_notla(d.hedef, A)
                if d.islec != "=":
                    self._da_okuma(d.hedef, A)
                    d.guncelleme_denetimi = (self._da_ortme(d.hedef.ad, A) if self._yerlesik_islev_adi(d.hedef.ad)
                                             and d.hedef.okuma_denetimi is not None else None)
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
            suresince = isinstance(d, SuresinceBlokDugumu)
            for _kb, _alici, cagri in (getattr(d, "birakma_dallari", None) or ()) if suresince else ():
                self._da_ifade(cagri, A)
            dene_sonu = self._da_blok(d.dene_govde, A)
            yakala_basi = self._da_deyim(yakala_atamasi(d), A)
            # Bloğa yerel hata değişkeni ($yN_h) tanımsız ad önerisinde yalnız bu blokta aday (görünen adıyla)
            self._da_yakala_adlari.append(self.degisken_gorunen_adlari.get(d.hata_degiskeni, d.hata_degiskeni))
            try:
                yakala_sonu = self._da_blok(d.yakala_govde, yakala_basi)
            finally:
                self._da_yakala_adlari.pop()
            return yakala_sonu if suresince else self._kesisim([dene_sonu, yakala_sonu])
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
            self._hazir_notla(e, A, ic)
            return
        if isinstance(e, DegiskenDugumu):
            self._hazir_notla(e, A, ic)
            self._da_ic_islev(e.ad, A, e)
            if e.ad not in ic and all(getattr(e, a, None) is None for a in ("adli_islev_hedef", "yerlesik_sabit_deger", "yerlesik_sarmal")):
                self._da_okuma(e, A, ic)
            return
        if isinstance(e, KisaIslevDugumu):
            for d in e.varsayilanlar.values():
                if id(d) in self.kullanilan_kisa_varsayilanlar:
                    self._da_ifade(d, A, ic)
            self._da_ifade(e.govde, A, ic | set(e.parametreler))
            return
        if isinstance(e, ListeUreticiDugumu):
            self._da_ifade(e.koleksiyon, A, ic)
            ic2 = ic | set(e.degiskenler)
            self._da_ifade(e.kosul, A, ic2)
            self._da_ifade(e.ifade, A, ic2)
            return
        if isinstance(e, SozlukUreticiDugumu):
            self._da_ifade(e.koleksiyon, A, ic)
            ic2 = ic | set(e.degiskenler)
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
        if isinstance(e, CYardimcisiDugumu):
            for a in e.argumanlar:
                self._da_ifade(a, A, ic)
            if e.cagrilan is not None:
                e.cagrilan.nokta_adaylari = self._nokta_adaylari(e.cagrilan.nitelik, A, ic, cagri_mi=True)
            return
        if isinstance(e, IslevCagrisiDugumu):
            ct = getattr(e, "cagri_turu", None)
            if ct in ("kalip_ufcs", "alicisiz_metot"):
                if ct == "alicisiz_metot":
                    self._hazir_notla(e.hedef.hedef, A, ic)
                self._da_ifade(e.kalip_ufcs, A, ic)
                return
            if isinstance(e.hedef, DegiskenDugumu):
                self._hazir_notla(e.hedef, A, ic)
                self._da_ic_islev(e.hedef.ad, A, e)
            ufcs = isinstance(e.hedef, NitelikErisimDugumu)
            cagrilan = e.hedef.nitelik if ufcs else getattr(e.hedef, "ad", None)
            if ufcs:
                e.hedef.nokta_adaylari = self._nokta_adaylari(cagrilan, A, ic, cagri_mi=ct != "zincir_nitelik_tuzak",
                                                              yukleme=getattr(e.hedef, "ufcs_yukleme", None))
            if cagrilan not in ic and self._yerlesik_islev_adi(cagrilan):
                e.ortme_denetimi = self._da_ortme(cagrilan, A, ufcs)
            if ct == "tanimsiz" or ct == "ortaklik_islev" and not ufcs:
                ad = getattr(e.hedef, "ad", None) or getattr(e.hedef, "nitelik", "?")
                ad_g = self.degisken_gorunen_adlari.get(ad, ad)
                e.tanimsiz_mesaj, e.tanimsiz_ipucu = tanimsiz_ileti(
                    ad_g, (self._temiz_adaylar(self._tum_adaylar) | self._yerel_oneri_adlari(A, ic, olasi=True)) - {ad, ad_g},
                    cagri_mi=True, uye_ipucu=self._uye_ipucu(ad_g) if isinstance(e.hedef, DegiskenDugumu) else None
                )
            if ct == "kalip_kur":
                pass
            elif ct in ("ortaklik_alan", "ortaklik_tuzak", "alici_nitelik_tuzak", "zincir_nitelik_tuzak"):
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
            elif ct in ("islev_degeri", "islev_degeri_bos") or not isinstance(e.hedef, DegiskenDugumu):
                if isinstance(e.hedef, DegiskenDugumu):
                    # Yorumlayıcı çağrı hedefini cagri_mi=True ile okur ("tırnak içine al" ipucu verilmez)
                    e.hedef.cagri_hedefi = True
                self._da_ifade(e.hedef, A, ic)
            for a in e.argumanlar:
                self._da_ifade(a.deger if isinstance(a, AdliArgumanDugumu) else a, A, ic)
            return
        if isinstance(e, NitelikErisimDugumu) and getattr(e, "nitelik_turu", None) in ("nitelik_tuzak", "deger_kalip_okuma"):
            e.nokta_adaylari = self._nokta_adaylari(e.nitelik, A, ic, cagri_mi=False)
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

    def _nokta_adaylari(self, ad, A, ic, cagri_mi, yukleme=None):
        """'x.ad(...)' ya da (cagri_mi=False) 'x.ad' hatasının ipucu için calisma.nokta_ipucu'nun bilgisi, gerekirse
        hesaplayan işlev olarak: (görünen işlevler, 'ad' adlı üyesi olan görünen kalıplar, ad işlev tutmayan bir değişken mi).
        yukleme: hata, 'ad'ı getiren dosya yüklenmediyse çıkar (ufcs_yukleme); o dosyadan gelen adlar da görünmez."""
        kapsam, modul_id, yakala = self._da_kapsam, self._da_modul_id, list(self._da_yakala_adlari)
        da_islev = self._da_islev if kapsam is not None else None
        yerel = self._yerel_oneri_adlari(A, ic, olasi=True)
        ic_islevler = getattr(da_islev, "ic_kapsam_islevleri", set()) | {
            fn.gorunen_ad for a in A | self._da_olasi if getattr(fn := self.islev_tanimlari.get(a), "ic_gerek", None)}
        eksik = {m for m, bayrak in self.modul_hazir_bayraklari.items() if yukleme is not None and bayrak in yukleme[0]}
        yok = {k for k, gereken in self.modul_ad_kosullari.get(modul_id, {}).items() if not eksik.isdisjoint(gereken)}

        def hesapla():
            harita = self.modul_ufcs_haritasi.get(modul_id) or {}
            if self.modul_sayac == 0:
                gorunen = self._temiz_adaylar(self._tum_adaylar) | yerel
            else:
                gorunen = ((self.modul_aday_gorunen.get(modul_id, set()) | self._yerlesik_adaylar) - yok) | yerel
            yerel_turler = []
            for o in self.islev_ornekleri.values():
                if kapsam is not None and o.ad == kapsam[0]:
                    while o is not None:  # iç işlevde dıştakilerin değişkenleri de
                        yerel_turler.append(o.yerel_turler)
                        o = o.ust_ornek

            def islev_mi(a):
                if a in yerel:
                    if a in ic_islevler:
                        return True
                    turler = [t[a] for t in yerel_turler if a in t]
                    if turler or a in ic or a in yakala:
                        return any(isinstance(belkisiz(t), IslevTur) for t in turler)
                ic_ad = harita.get(a, a)
                if ic_ad in self.global_turler:
                    return isinstance(belkisiz(self.global_turler[ic_ad]), IslevTur)
                return ic_ad in self.islev_tanimlari or ic_ad in self.kalip_bilgileri or callable(_YERLESIK_BASLANGIC.get(a))

            islevler = {a for a in gorunen if islev_mi(a)}
            kaliplar = [kb.gorunen_ad for kb in self.kalip_bilgileri.values() if kb.gorunen_ad in gorunen
                        and ad in (kb.metotlar if cagri_mi else kalip_alan_adlari(kb.dugum))]
            return islevler, kaliplar, ad in gorunen and ad not in islevler

        return hesapla

    def _temiz_adaylar(self, adaylar):
        """Çok dosyalı programda öneri listesinden iç __pmod_* adlarını ayıklar ve etkin modülün adlarını verir; tek
        dosyada '$' önekli iç adları ayıklar, ayrılan değişkenleri ($iN_x, $dN_x) görünen adlarıyla verir."""
        if self.modul_sayac == 0:
            return {self.degisken_gorunen_adlari.get(a, a) if a in self.dongu_ic_adlari else a
                    for a in adaylar if a in self.dongu_ic_adlari or not str(a).startswith("$")}
        return {a for a in self.modul_aday_gorunen.get(self._da_modul_id, set()) | self._yerlesik_adaylar
                if not str(a).startswith("$")}

    def _hazir_notla(self, d, A=frozenset(), ic=frozenset()):
        """Henüz yüklenmemiş olabilecek dosyaya erişimin tuzakları (kod üretimi): [(hazır bayrağı, ileti, ipucu, satır, sütun)].
        Dosya yüklenmediyse ondan gelen öteki adlar da yoktur: öneride aday olmazlar."""
        denetimler = getattr(d, "modul_hazir_kontrol", None)
        if denetimler is None:
            return
        kosullar = self.modul_ad_kosullari.get(self._da_modul_id, {})
        d.modul_hazir_tuzaklari = []
        for mod_id, tur, ad, cagri_mi, satir, sutun in denetimler:
            if tur == "öge":
                ileti = (f"Modülde '{ad}' ögesi bulunamadı.", cagri_mi)   # dördüncü öge burada hazır öneri cümlesidir
            elif tur == "yerleşik":
                ileti = ortulen_yerlesik_iletisi(ad)
            else:
                yok = {k for k, gereken in kosullar.items() if mod_id in gereken}
                ileti = tanimsiz_ileti(
                    ad, ((self._temiz_adaylar(self._tum_adaylar) - yok) | self._yerel_oneri_adlari(A, ic)) - {ad}, cagri_mi=cagri_mi
                )
            d.modul_hazir_tuzaklari.append((self.modul_hazir_bayraklari[mod_id], *ileti, satir, sutun))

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
            adlar |= getattr(self._da_islev, "ic_kapsam", set())  # iç işlev dıştakinin adlarını da görür
        return ({self.degisken_gorunen_adlari.get(a, a) for a in adlar
                 if a in self.dongu_ic_adlari or not str(a).startswith("$") or getattr(self.islev_tanimlari.get(a), "ic_gerek", None)}
                | set(self._da_yakala_adlari))

    def _tanimsiz_notla(self, e, adaylar, A, ic, olasi=False):
        gorunen = self.degisken_gorunen_adlari.get(e.ad, e.ad)
        if self._yerlesik_islev_adi(e.ad) and e.okuma_denetimi != "tanimsiz":
            e.tanimsiz_mesaj = (f"Derlenmiş programda desteklenmiyor: '{gorunen}' değişkenine henüz değer verilmedi "
                                f"(yorumlayıcı burada yerleşik '{gorunen}' işlevini kullanır).")
            e.tanimsiz_ipucu = "Değişkene önce '=' ile bir başlangıç değeri ver ya da yorumlayıcıda çalıştır: petek program.bal"
            return
        adaylar = (self._temiz_adaylar(adaylar) | self._yerel_oneri_adlari(A, ic, olasi)) - {e.ad, gorunen}
        e.tanimsiz_mesaj, e.tanimsiz_ipucu = tanimsiz_ileti(
            gorunen, adaylar, cagri_mi=getattr(e, "cagri_hedefi", False), uye_ipucu=self._uye_ipucu(gorunen))

    def _uye_ipucu(self, ad):
        """Çözümlenen metodun ya da alan başlangıç değerinin kalıbında 'ad' adlı bir üye varsa nedenini söyleyen ipucu."""
        if self._da_kapsam is None:
            return None
        if self._da_kapsam[0].startswith("__kalip_alan_"):
            kb = self.kalip_bilgileri[self._da_kapsam[0][len("__kalip_alan_"):]]
            return kalip_uyesi_ipucu(ad, kb.bildirilen_alan_adlari, kb.metotlar, alan_baslangici=True)
        fn = self._da_islev
        while getattr(fn, "ust_islev", None) is not None:  # metodun içindeki işlev
            fn = fn.ust_islev
        kb = next((kb for kb, m, _kurucu_mu in self.metot_tanimlari.values() if m is fn), None)
        return None if kb is None else kalip_uyesi_ipucu(ad, kalip_alan_adlari(kb.dugum), kb.metotlar)

    def _ortulen_sabiti_denetle(self, e):
        """Küresel değişkenin örttüğü yerleşik sabit (pi), örten atamadan önce okunuyorsa yorumlayıcı sabiti verir."""
        if re.sub(r"^__pmod_\d+__", "", e.ad) in _YERLESIK_SABITLER:
            raise TurCikarimHatasi(
                f"yerleşik sabit '{e.ad}' gölgelenmeden önce okunuyor (derlemede desteklenmiyor)",
                satir=getattr(e, "satir", None),
            )

    def _etkin_guvenli_kureseller(self):
        if self._da_modul_id and self._da_modul_id in self.modul_guvenli_kureseller:
            return self.guvenli_kureseller | self.modul_guvenli_kureseller[self._da_modul_id]
        return self.guvenli_kureseller

    def _da_kuresel_adaylar_al(self):
        adaylar = self._da_kuresel_adaylar
        if adaylar is None:
            adaylar = self._da_kuresel_adaylar = (
                set(self.guvenli_kureseller) | set(self.islev_tanimlari) | set(self.kalip_bilgileri) | self._kureselsiz_adaylar
            )
        return adaylar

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
            self._ortulen_sabiti_denetle(e)
            e.okuma_denetimi = "kuresel"
            self.kuresel_bayrak.add(ad)
            self._tanimsiz_notla(e, set(A) | set(self.islev_tanimlari) | self._kureselsiz_adaylar, A, ic)
            return
        fn_ad, yereller = kapsam
        guv = self._etkin_guvenli_kureseller()
        if ad in yereller:
            if ad in A:
                return
            self._da_ortulen_ic(ad, A, getattr(e, "satir", None))
            if ad in self.golge_adlari[fn_ad]:
                # Yerel henüz atanmadıysa yorumlayıcı küreseli okur
                e.okuma_denetimi = "golge"
                self.yerel_bayrak[fn_ad].add(ad)
                e.golge_kuresel_denetimi = ad not in guv
                if e.golge_kuresel_denetimi:
                    self._ortulen_sabiti_denetle(e)
                    self.kuresel_bayrak.add(ad)
                self._tanimsiz_notla(e, self._da_kuresel_adaylar_al(), A, ic)
                return
            self._ortulen_sabiti_denetle(e)
            if ad in self.dis_islev_golgeleri.get(fn_ad, ()):
                raise TurCikarimHatasi(
                    f"'{ad}' işlev içinde 'değişken {ad}' bildiriminden önce dıştaki işlev/yerleşiği gölgeleyerek kullanılıyor (derlemede desteklenmiyor)",
                    satir=getattr(e, "satir", None),
                )
            e.okuma_denetimi = "yerel"
            self.yerel_bayrak[fn_ad].add(ad)
            self._tanimsiz_notla(e, self._da_kuresel_adaylar_al(), A, ic)
            return
        if ad in guv or ad not in self.global_turler:
            return
        self._ortulen_sabiti_denetle(e)
        e.okuma_denetimi = "kuresel"
        self.kuresel_bayrak.add(ad)
        self._tanimsiz_notla(e, self._da_kuresel_adaylar_al(), A, ic)

    def _yerlesik_islev_adi(self, ad):
        """'ad' (görünen adıyla) yerleşik bir işlevin adını mı taşıyor?"""
        return callable(_YERLESIK_BASLANGIC.get(self.degisken_gorunen_adlari.get(ad, ad)))

    def _da_ortme(self, ad, A, ufcs=False):
        """Yerleşik bir işlevin adını taşıyan değişkenin o anda değeri olup olmadığı nereden anlaşılır: [(ad, yerel mi,
        'atandı' bayrağına bakılmalı mı)], önce işlevin yereli sonra küresel; bu adla değişken yoksa boş liste."""
        denetim = []
        if self._da_kapsam is not None:
            fn_ad, yereller = self._da_kapsam
            if ad in yereller:
                denetim.append((ad, True, ad not in A))
                if ad in A:
                    return denetim
                self.yerel_bayrak[fn_ad].add(ad)
                if ad not in self.golge_adlari[fn_ad]:
                    return denetim
        if ufcs:
            ad = self.modul_ufcs_haritasi.get(self._da_modul_id, {}).get(ad, ad)
        if ad in self.global_turler:
            kesin = ad in (A if self._da_kapsam is None else self._etkin_guvenli_kureseller())
            denetim.append((ad, False, not kesin))
            if not kesin:
                self.kuresel_bayrak.add(ad)
        return denetim

    def _da_yazma(self, d, ad):
        """İşlev içinde, ilk işlev çağrısından önce kesin atanmamış bir küresele atama: yorumlayıcıda o anda
        küresel yoksa atama yerel kalır; derlenmiş program bu durumda açıkça durur."""
        kapsam = self._da_kapsam
        if kapsam is None:
            return
        fn, yereller = kapsam
        if ad in yereller or ad in self._etkin_guvenli_kureseller() or ad not in self.global_turler:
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
        self._da_ortulen_ic(ad, A, getattr(d, "satir", None))
        fn_ad, _yereller = kapsam
        if ad not in self.golge_adlari.get(fn_ad, ()):
            return False
        if getattr(d, "golge_yazma", None) is None:
            d.golge_yazma = {}
        denetim = ad not in self._etkin_guvenli_kureseller()
        d.golge_yazma[ad] = denetim
        self.yerel_bayrak[fn_ad].add(ad)
        if denetim:
            self.kuresel_bayrak.add(ad)
        return True
