"""
Petek Dili Kesin Program Hataları

İşlenenlerinin türü belli olan bir işlem her değerde hata veriyorsa ('1 + "a"', '5[0]', '[0] * 3') program hatasıdır.
'petek denetle' ve 'petek derle' bunu aynı yoldan anlar: ayrı bir kural tablosu yoktur; çalışma anının kendi işlevi
(calisma.islem, sira_al, gez …) türlerin temsilci değerleriyle çalıştırılır. Hepsi aynı iletiyle duruyorsa o ileti ve
ipucu, çalışma anında görüleceği gibi bildirilir.
"""

import copy
import inspect
from decimal import Decimal
from fractions import Fraction
from itertools import product

from petek.ayristirici import BosDugumu, ListeDugumu, MantikDugumu, MetinDugumu, SayiDugumu, TekTerimliIslemDugumu
from petek.calisma import Kume, islem, parametreleri_bagla, yerlesik_cagri_hatasi_isle
from petek.hata import PetekHatasi
from petek.yerlesik import YERLESIK_PARAMETRELERI, _VARSAYILAN_YOK

SABIT_YOK = object()


def sabit_degeri(d):
    """Program çalışmadan değeri belli ifade (sayı, metin, mantık, boş, işaretli sayı, bunlardan liste); değilse SABIT_YOK.
    Kesin hata iletisi çalışma anındaki gibi kullanıcının değerleriyle üretilsin diye."""
    if isinstance(d, (SayiDugumu, MetinDugumu, MantikDugumu)):
        return d.deger
    if isinstance(d, BosDugumu):
        return None
    if isinstance(d, TekTerimliIslemDugumu) and d.islec in ("-", "+") and isinstance(d.ifade, SayiDugumu) \
            and not isinstance(d.ifade.deger, bool):
        return -d.ifade.deger if d.islec == "-" else d.ifade.deger
    if isinstance(d, ListeDugumu):
        ogeler = [sabit_degeri(e) for e in d.elemanlar]
        return SABIT_YOK if any(o is SABIT_YOK for o in ogeler) else ogeler
    return SABIT_YOK


def temsilciler(tur):
    """Türün temsilci değerleri, her çağrıda taze; temsil edilemeyen türde None. tur: değerin çalışma anındaki tür adı
    (calisma.turkce_tur_adi) ya da sayıyı ayıran 'tam' / 'gerçek'. Tek öğeli liste yoktur: liste çarpımı ipucu değere göre
    değişmesin (değer bilinmiyorsa genel örnek gösterilir). Sözlük ve kümede 'boş' da vardır: tek değerli 'boş' türünün
    temsilcisi hiçbirinde bulunmasaydı k.çıkar(boş) her zaman hatalı görünürdü."""
    tamlar, gercekler = [0, 3, -2], [Decimal("1.5"), Decimal("2.0"), Decimal("-0.5"), Decimal("0.0")]
    if tur == "tam":
        return tamlar
    if tur == "gerçek":
        return gercekler
    if tur == "sayı":
        return tamlar + gercekler
    if tur == "kesir":
        return [Fraction(1, 2), Fraction(-3, 4), Fraction(2, 1)]  # tam değerli kesir metni tekrarlar
    if tur == "mantık":
        return [True, False]
    if tur == "metin":
        return ["", "ab", "3"]
    if tur == "boş":
        return [None]
    if tur == "dizi":
        return [[], [1, 2], ["a", "b"]]
    if tur == "sözlük":
        return [{}, {"a": 1, None: 1}]
    if tur == "küme":
        return [Kume(), Kume([1, None])]
    if tur == "işlev":
        return [islem, _ornek_islev]
    if tur == "kalıp":
        return kalip_degeri_ornekleri()
    if tur in YERLESIK_NESNE_TURLERI:
        return yerlesik_nesne_ornekleri(tur)
    return None


def _ornek_islev(x):
    """Kullanıcı işlevini temsil eder: metni yerleşiğinkinden ayrıdır, iletisine işlevin metni giren hata kesin sayılmaz."""
    return x


_ornek_islev._petek_islev = "örnek(x)"


def kalip_degeri_ornekleri(kaliplar=(("Birinci", ()), ("İkinci", ()))):
    """Kalıbın kendisini ('f = Nokta') temsil eden örnekler; kaliplar: (adı, metotlarının adları). Hangi kalıp olduğu
    bilinmiyorsa adları ayrı iki örnek: iletisi ada bağlı hata kesin sayılmaz."""
    from petek.yorumlayici import KalipNesnesi
    return [KalipNesnesi(ad, [], dict.fromkeys(metotlar, islem), None, None) for ad, metotlar in kaliplar]


def kalip_ornegi(ad):
    """'ad' kalıbının nesnesini temsil eden örnek. Alanı yoktur; kalıbın içine bakan deneme iç hata verir ve kesin sayılmaz."""
    from types import SimpleNamespace
    from petek.yorumlayici import OrnekNesnesi
    return OrnekNesnesi(SimpleNamespace(ad=ad))


def kalip_ornekleri(ad):
    """İki farklı alan düzeniyle kalıp temsilcileri: tür adına dayalı hatalar aynı, değere/biçime bağlılar ayrışır."""
    from types import SimpleNamespace
    from petek.yorumlayici import OrnekNesnesi
    kalip = SimpleNamespace(ad=ad)
    o1 = OrnekNesnesi(kalip)
    o2 = OrnekNesnesi(kalip)
    o2.nitelikler["_"] = 1
    return [o1, o2]


YERLESIK_NESNE_TURLERI = ("arı_görevi", "petek_kuyruğu")


def yerlesik_nesne_ornekleri(tur_adi):
    """Arı görevi ya da kuyruk nesnesini temsil eden iki örnek (arı uçurulmaz)."""
    from types import SimpleNamespace
    from petek.calisma import AriGorevi, PetekKuyrugu
    if tur_adi == "petek_kuyruğu":
        bos, dolu = PetekKuyrugu(), PetekKuyrugu()
        dolu.koy(1)
        return [bos, dolu]
    ornekler = []
    for ad, sonuc in (("birinci", None), ("ikinci", 1)):
        a = AriGorevi.__new__(AriGorevi)
        a.ad, a._sonuc, a._hata, a._bitti, a._bitis_zamani = ad, sonuc, None, True, None
        a._thread = SimpleNamespace(join=lambda timeout=None: None)
        ornekler.append(a)
    return ornekler


def kesin_hata(islev, *deger_listeleri):
    """islev(a, b …) değerlerin bütün birleşimlerinde aynı iletiyle Petek hatası veriyorsa (ileti, ipucu); biri bile
    çalışıyorsa, iletiler ayrışıyorsa ya da işlev başka bir hatayla duruyorsa None. İpucu birleşimler arasında aynı
    değilse ipucusuz döner."""
    if not all(deger_listeleri):
        return None
    iletiler, ipuclari = set(), set()
    for degerler in product(*deger_listeleri):
        try:
            islev(*map(copy.deepcopy, degerler))  # işlev argümanını değiştirebilir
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


_BILINMIYOR = object()


def _yerlesik_dene(f, hedef_adi, argumanlar, alici_ifadesi=None, calistir=True):
    """Yerleşiği yorumlayıcının çağırdığı yoldan çalıştırır (yorumlayici._hedefi_cagir: _petek_bilgi bağlaması,
    TypeError çevirisi). Petek hatasında (ileti, ipucu, hata sınıfının adı), başarıda None, başka istisnada
    _BILINMIYOR. calistir=False: argümanları yalnız bağlar."""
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
        if not calistir and (bilgi is not None or f is None):
            return None
        try:
            if not calistir:  # arı_başlat(işlev, …): sayısı değişen argümanlar
                inspect.signature(f).bind(*argumanlar)
                return None
            f(*argumanlar)
        except TypeError as te:
            raise yerlesik_cagri_hatasi_isle(f, hedef_adi, argumanlar, kwargs={}, te=te,
                                             alici_ifadesi=alici_ifadesi) from None
    except PetekHatasi as e:
        return e.mesaj, e.ipucu, type(e).__name__
    except Exception:
        return _BILINMIYOR
    return None


def yerlesik_hatasi(f, ad, deger_listeleri, alici_ifadesi=None, calistir=True):
    """Yerleşik f, argüman değerlerinin bütün birleşimlerinde aynı iletiyle hata veriyorsa (ileti, ipucu, hata sınıfının adı
    ya da None); biri bile çalışıyorsa, belirsizse ya da birleşim 256'yı aşıyorsa None. calistir=False: f çalıştırılmaz,
    yalnız argümanları bağlanır (dosya yazan, bekleyen, ekrana yazan yerleşikler)."""
    if all(deger_listeleri):
        baglama = _yerlesik_dene(f, ad, [d[0] for d in deger_listeleri], alici_ifadesi, calistir=False)
        if baglama is not None and baglama is not _BILINMIYOR:
            return baglama  # argüman sayısı uymuyor: değerlerin önemi yok
    iletiler, ipuclari, siniflar = set(), set(), set()
    for sira, degerler in enumerate(product(*deger_listeleri)):
        if sira >= 256:
            return None
        sonuc = _yerlesik_dene(f, ad, [copy.deepcopy(d) for d in degerler], alici_ifadesi, calistir)  # yerleşik argümanını değiştirebilir
        if sonuc is None or sonuc is _BILINMIYOR:
            return None
        iletiler.add(sonuc[0])
        ipuclari.add(sonuc[1])
        siniflar.add(sonuc[2])
    if len(iletiler) != 1:
        return None
    return iletiler.pop(), ipuclari.pop() if len(ipuclari) == 1 else None, siniflar.pop() if len(siniflar) == 1 else None
