"""
Derleme hattı: işlevin içinde 'işlev' ile tanımlanan işlevler ('petek derle').

Yorumlayıcıda iç işlev, dıştakinin her çalışmasında o çalışmanın değişkenlerini gören yeni bir değerdir. Derleyicinin bütün
işlev düzeneği (türe göre örnek, yerel değişkenler, kesin atama) üst düzey işlevler içindir; bu geçiş iç işlevi dıştakinden
hemen önce, benzersiz adlı ($icN_ad) bir üst düzey işlev yapar. Dıştakinden okuduğu ya da değiştirdiği değişkenler
('yakalama') çağrıda gösterici olarak geçer: '=>' ile yakalanan değişkenler gibi bellekte kutudadırlar, iki işlev de aynı
değişkeni görür. Tanımın yerinde IcIslevIsaretiDugumu kalır; tur_cikarimi iç işlevin yalnız tanımından ve yakaladığı
değişkenler değer aldıktan sonra kullanıldığını denetler.

Tanım her çalıştığında yeni bir değer olduğundan, değer olarak da kullanılan iç işlevin (ve döngüdeki işlevin) bir kimlik
değişkeni ($kmN_ad) vardır: tanımın yerinde yeni bir kimlik alır, '==' onu karşılaştırır.

Yorumlayıcıdaki anlamı böyle taşınamayan iç işlev yerinde kalır ve nedeni ('ic_ret') derlemede ret iletisi olur.
"""

from petek.ayristirici import (
    AtamaDugumu, CokluAtamaDugumu, DegiskenDugumu, DegiskenTanimDugumu, DeneDugumu, Dugum, HerDugumu, IcinDugumu, IkenDugumu,
    IslevCagrisiDugumu, IslevTanimDugumu, KalipTanimDugumu, KezTekrarlaDugumu, KisaIslevDugumu, KullanDugumu, ListeUreticiDugumu,
    NitelikErisimDugumu, OlanaKadarDugumu, OlmazsaDugumu, OrneklerDugumu, ProgramDugumu, SayiDugumu, SozlukUreticiDugumu,
    SurekliTekrarlaDugumu, KURUCU_ADLARI,
)
from petek.calisma import _dugum_alanlari, ortaklik_koku

_DONGULER = (HerDugumu, IcinDugumu, IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)


class IcIslevIsaretiDugumu(Dugum):
    """İç işlevin tanımlandığı yer: 'tanim' bu noktadan sonra kullanılabilir."""
    tanim = None  # sınıf alanı: AST gezginleri (_dugum_alanlari) buradan işlevin gövdesine inmez, onu üst düzeyde görür

    def __init__(self, tanim, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.tanim = tanim

    def __repr__(self):
        return f"İçİşlevİşareti({self.tanim.ad})"


class _Ret(Exception):
    pass


class _Duzey:
    """Dıştaki işlev ya da onun içindeki bir işlev."""
    def __init__(self, fn, ust=None, metot=False):
        self.fn, self.ust = fn, ust
        self.parametreler = set(fn.parametreler or ()) | ({"bu", "kendisi"} if metot else set())
        self.bildirilen, self.sabitler, self.atanan = set(), set(), set()
        self.yerel = set()        # bu işlevin kendi değişkenleri
        self.belirsiz = set()     # dosya düzeyinde de bulunan, 'değişken'siz atanan adlar
        self.icler = {}           # ad -> _Duzey
        self.tanim_golgesi = frozenset()
        self.kullanim = []        # (düğüm, iç işlevin düzeyi, o noktada başka değere bağlı adlar)
        self.dogrudan = set()     # (ad, sahip düzey)
        self.dugumler = {}        # kendi değişkeni -> [(düğüm, alan)]: ailede onu anan bütün yerler
        self.sabit_adlar = {"bu", "kendisi"}  # iç adı değiştirilemeyenler
        self.gerek = set()        # ("degisken", ad, sahip) | ("islev", düzey, sahip)
        self.deger = False        # iç işlevin adı çağrılmadan da okunuyor mu (değer olarak)

    def hepsi(self):
        yield self
        for ic in self.icler.values():
            yield from ic.hepsi()


def _cocuklar(x):
    for alan in _dugum_alanlari(type(x)):
        deger = getattr(x, alan, None)
        if isinstance(deger, (Dugum, list, tuple, dict)):
            yield deger


def _kimlik_ver(fn, ad, gorunen_adlar, sayac):
    """Tanımı birden çok kez çalışabilen işleve kimlik değişkeni verir; döndürür: değişkene yeni kimlik koyan atama."""
    sayac[0] += 1
    fn.kimlik_degiskeni = f"$km{sayac[0]}_{ad}"
    gorunen_adlar[fn.kimlik_degiskeni] = ad
    yer = {"satir": fn.satir, "sutun": fn.sutun}
    deger = SayiDugumu(0, **yer)
    deger.yeni_kimlik = True
    return AtamaDugumu(DegiskenDugumu(fn.kimlik_degiskeni, **yer), deger, **yer)


def _ic_tanim_var_mi(x):
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        return any(_ic_tanim_var_mi(y) for y in x)
    if not isinstance(x, Dugum):
        return False
    return isinstance(x, IslevTanimDugumu) or any(_ic_tanim_var_mi(y) for y in _cocuklar(x))


def _bildirimleri_topla(duzey, x, golge=frozenset()):
    """İşlevin gövdesindeki atamalar ve doğrudan içindeki işlev tanımları (onların gövdesine inmeden)."""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        for y in x:
            _bildirimleri_topla(duzey, y, golge)
        return
    if not isinstance(x, Dugum) or isinstance(x, (KisaIslevDugumu, OrneklerDugumu)):
        return
    if isinstance(x, (KalipTanimDugumu, KullanDugumu)):
        raise _Ret("aynı işlevin içinde 'kalıp' tanımı ya da 'kullan' da var")
    if isinstance(x, IslevTanimDugumu):
        if x.ad in duzey.icler:
            raise _Ret(f"'{x.ad}' aynı işlevin içinde birden fazla kez tanımlanıyor")
        ic = duzey.icler[x.ad] = _Duzey(x, duzey)
        ic.tanim_golgesi = golge
        return
    if isinstance(x, DeneDugumu):
        _bildirimleri_topla(duzey, x.dene_govde, golge)
        _bildirimleri_topla(duzey, x.yakala_govde, golge | {x.hata_degiskeni} if x.hata_degiskeni else golge)
        return
    if isinstance(x, DegiskenTanimDugumu):
        duzey.bildirilen.add(x.ad)
        if x.sabit:
            duzey.sabitler.add(x.ad)
    elif isinstance(x, AtamaDugumu) and isinstance(x.hedef, DegiskenDugumu):
        if x.hedef.ad not in golge:
            duzey.atanan.add(x.hedef.ad)
    elif isinstance(x, CokluAtamaDugumu):
        adlar = {h.ad for h in x.hedefler if isinstance(h, DegiskenDugumu)}
        if x.degisken_tanimi:
            duzey.bildirilen |= adlar
        else:
            duzey.atanan |= adlar - golge
    elif isinstance(x, (HerDugumu, IcinDugumu)):
        duzey.atanan.update(a for a in (x.degisken_adi, getattr(x, "degisken_adi2", None)) if a)
    for y in _cocuklar(x):
        _bildirimleri_topla(duzey, y, golge)


def _kapsamlari_kur(duzey, ust_adlar, gorunen):
    fn = duzey.fn
    _bildirimleri_topla(duzey, fn.govde)
    duzey.yerel = duzey.parametreler | duzey.bildirilen
    ustler = []
    u = duzey.ust
    while u is not None:
        ustler.append(u)
        u = u.ust
    for ad in duzey.atanan - duzey.yerel:
        sahip = next((u for u in ustler if ad in u.yerel or ad in u.icler or ad in u.belirsiz), None)
        if sahip is not None:
            if ad in sahip.icler:
                raise _Ret(f"'{ad}' işlevinin adına başka bir değer atanıyor")
            if ad in sahip.sabitler:
                raise _Ret(f"dıştaki işlevin '{ad}' sabitine atama yapılıyor")
            duzey.dogrudan.add((ad, sahip))
        elif ad in ust_adlar:
            if not ustler:
                duzey.belirsiz.add(ad)
        else:
            duzey.yerel.add(ad)
    # 'değişken x' dıştaki x'i örter: bildirimden önce yorumlayıcı dıştakini görür (tur_cikarimi denetler)
    fn.ic_ortulen = {ad for ad in duzey.bildirilen for u in ustler
                     if any(a in u.yerel or a in u.icler or a in u.belirsiz for a in (ad, gorunen.get(ad, ad)))}
    ortak = set(duzey.icler) & (duzey.yerel | duzey.belirsiz | {a for a, _s in duzey.dogrudan})
    if ortak:
        raise _Ret(f"'{sorted(ortak)[0]}' hem iç işlevin hem de bir değişkenin adı")
    for ic in duzey.icler.values():
        _kapsamlari_kur(ic, ust_adlar, gorunen)


def _kullanimlari_coz(duzey, x, golge, varsayilan=False):
    """Gövdedeki adların hangi işlevin değişkeni ya da hangi iç işlev olduğu. golge: '=>' parametresi, kurucu değişkeni,
    'yakala' değişkeni gibi yalnız bu noktada geçerli adlar."""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        for y in x:
            _kullanimlari_coz(duzey, y, golge, varsayilan)
        return
    if not isinstance(x, Dugum):
        return

    def ad_coz(ad, dugum, alan="ad", cagri=False):
        if ad in golge:
            if alan != "ad" or not isinstance(dugum, DegiskenDugumu):
                duzey.sabit_adlar.add(ad)
            return
        d = duzey
        while d is not None:
            if ad in d.icler:
                if dugum is None:
                    raise _Ret(f"'{ad}' adı noktayla da kullanılıyor (x.{ad})")
                if varsayilan:
                    raise _Ret(f"varsayılan değer dıştaki işlevin içindeki '{ad}' işlevini kullanıyor")
                duzey.kullanim.append((dugum, d.icler[ad], golge))
                d.icler[ad].deger |= not cagri
                return
            if ad in d.belirsiz and (d is not duzey or varsayilan):
                raise _Ret(f"'{ad}' işlevin dışında da var; yerel olması için dıştaki işlevde 'değişken {ad} = ...' yaz")
            if ad in d.yerel:
                if varsayilan:
                    raise _Ret(f"varsayılan değer dıştaki işlevin '{ad}' değişkenini kullanıyor")
                if d is not duzey:
                    duzey.dogrudan.add((ad, d))
                if dugum is None:
                    d.sabit_adlar.add(ad)
                else:
                    d.dugumler.setdefault(ad, []).append((dugum, alan))
                return
            if ad in d.tanim_golgesi:
                raise _Ret(f"'yakala' ya da 'süresince' bloğunun değişkeni '{ad}' iç işlevde kullanılıyor")
            d = d.ust

    cagri = isinstance(x, IslevCagrisiDugumu) and isinstance(x.hedef, DegiskenDugumu)
    if cagri or isinstance(x, DegiskenDugumu):
        okunan = x.hedef if cagri else x
        ad_coz(okunan.ad, okunan, cagri=cagri)
        kok = ortaklik_koku(okunan.ad)
        if kok:
            ad_coz(kok, None)
        if cagri:
            _kullanimlari_coz(duzey, x.argumanlar, golge, varsayilan)
        return
    if isinstance(x, IslevTanimDugumu):
        ic = duzey.icler[x.ad]
        _kullanimlari_coz(duzey, x.varsayilanlar, golge, varsayilan=True)
        _kullanimlari_coz(ic, x.govde, frozenset())
        return
    if isinstance(x, OrneklerDugumu):
        return
    if isinstance(x, NitelikErisimDugumu):
        for ad in (x.nitelik, ortaklik_koku(x.nitelik)):
            if ad:
                ad_coz(ad, None)
        _kullanimlari_coz(duzey, x.hedef, golge, varsayilan)
        return
    if isinstance(x, KisaIslevDugumu):
        _kullanimlari_coz(duzey, x.varsayilanlar, golge, varsayilan)
        _kullanimlari_coz(duzey, x.govde, golge | set(x.parametreler or ()), varsayilan)
        return
    if isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
        _kullanimlari_coz(duzey, x.koleksiyon, golge, varsayilan)
        ic_golge = golge | set(x.degiskenler)
        for alan in ("kosul", "ifade", "anahtar", "deger"):
            _kullanimlari_coz(duzey, getattr(x, alan, None), ic_golge, varsayilan)
        return
    if isinstance(x, OlmazsaDugumu):
        _kullanimlari_coz(duzey, x.sol, golge, varsayilan)
        _kullanimlari_coz(duzey, x.sag, golge | {x.hata_adi} if x.kip == "yakala" and x.hata_adi else golge, varsayilan)
        return
    if isinstance(x, DeneDugumu):
        _kullanimlari_coz(duzey, x.dene_govde, golge)
        _kullanimlari_coz(duzey, x.yakala_govde, golge | {x.hata_degiskeni} if x.hata_degiskeni else golge)
        return
    if isinstance(x, DegiskenTanimDugumu):
        ad_coz(x.ad, x)
    elif isinstance(x, (HerDugumu, IcinDugumu)):
        for alan in ("degisken_adi", "degisken_adi2"):
            if getattr(x, alan, None):
                ad_coz(getattr(x, alan), x, alan)
    for y in _cocuklar(x):
        _kullanimlari_coz(duzey, y, golge, varsayilan)


def _gerekleri_bul(duzeyler):
    """Her iç işlevin çağrılabilmesi için dıştaki işlevlerde değer almış olması gereken değişkenler ve tanımlanmış olması
    gereken iç işlevler; çağırdığı iç işlevlerinkiler dahil."""
    for d in duzeyler:
        d.gerek = {("degisken", ad, sahip) for ad, sahip in d.dogrudan}
    degisti = True
    while degisti:
        degisti = False
        for d in duzeyler:
            yeni = set(d.gerek)
            for _dugum, ic, _golge in d.kullanim:
                yeni |= {g for g in ic.gerek | {("islev", ic, ic.ust)} if g[2] is not d}
            if len(yeni) != len(d.gerek):
                d.gerek, degisti = yeni, True


def _yakalama(duzey):
    return {ad for tur, ad, _s in duzey.gerek if tur == "degisken"}


def _aileyi_kur(fn, ust_adlar, metot, gorunen):
    kok = _Duzey(fn, metot=metot)
    _kapsamlari_kur(kok, ust_adlar, gorunen)
    _kullanimlari_coz(kok, fn.govde, frozenset())
    _gerekleri_bul(list(kok.hepsi()))
    return kok


def _cakisan_adlar(kok):
    """Yakalanan ama iç içe işlevlerin birinde başka bir değişkenin de adı olan adlar: [(ad, sahip düzey)]."""
    adlar = set()
    for d in kok.hepsi():
        yakalama = [ad for tur, ad, _s in d.gerek if tur == "degisken"]
        adlar |= {ad for ad in yakalama if yakalama.count(ad) > 1 or ad in d.yerel}
        for _dugum, ic, golge in d.kullanim:
            adlar |= _yakalama(ic) & golge
    sahipler = {(ad, s) for d in kok.hepsi() for tur, ad, s in d.gerek if tur == "degisken" and ad in adlar}
    sira = {d: i for i, d in enumerate(kok.hepsi())}
    return sorted(sahipler, key=lambda a: (sira[a[1]], a[0]))


def _aileyi_coz(fn, ust_adlar, metot, gorunen_adlar, sayac, yeni_adlar):
    kok = _aileyi_kur(fn, ust_adlar, metot, gorunen_adlar)
    cakisan = _cakisan_adlar(kok)
    for ad, sahip in cakisan:
        # Yakalanan değişken gösterici olarak geçerken adıyla bulunur: benzersiz bir iç ad ($kN_x) alır
        if ad in sahip.sabit_adlar:
            raise _Ret(f"'{gorunen_adlar.get(ad, ad)}' adı iç içe işlevlerde birden çok değişkenin adı; birine başka bir ad ver")
        sayac[0] += 1
        ic_ad = f"$k{sayac[0]}_{ad}"
        gorunen_adlar[ic_ad] = gorunen_adlar.get(ad, ad)
        yeni_adlar.add(ic_ad)
        for dugum, alan in sahip.dugumler.get(ad, ()):
            setattr(dugum, alan, ic_ad)
        if ad in sahip.parametreler:
            # Parametrenin adı imzada kalır (adlı argüman, işlevin yazımı); gövde kopyasını kullanır
            f = sahip.fn
            yer = {"satir": f.satir, "sutun": f.sutun}
            f.govde.insert(0, DegiskenTanimDugumu(ic_ad, DegiskenDugumu(ad, **yer), **yer))
    if cakisan:
        kok = _aileyi_kur(fn, ust_adlar, metot, gorunen_adlar)
        if _cakisan_adlar(kok):
            raise _Ret("aynı ad iç içe işlevlerde birden çok değişkenin adı; değişkenlere farklı adlar ver")
    kimlikliler = [d for d in kok.hepsi() if d.deger]
    for d in kimlikliler:
        d.fn.kimlik_atamasi = _kimlik_ver(d.fn, d.fn.ad, gorunen_adlar, sayac)
        d.dogrudan.add((d.fn.kimlik_degiskeni, d.ust))
    if kimlikliler:
        _gerekleri_bul(list(kok.hepsi()))
    for d in kok.hepsi():
        if d is not kok and _yakalama(d) & {"bu", "kendisi"} and fn.ad in KURUCU_ADLARI:
            raise _Ret("kurucunun içinde 'bu' nesnesini kullanıyor")
    return kok


def _isaretle(deyimler):
    """Gövdedeki (bloklar dahil) iç işlev tanımlarının yerine işaret koyar."""
    if isinstance(deyimler, Dugum):
        for y in _cocuklar(deyimler):
            _isaretle(y)
    elif isinstance(deyimler, dict):
        _isaretle(list(deyimler.values()))
    elif isinstance(deyimler, (list, tuple)):
        for i in range(len(deyimler) - 1, -1, -1):
            d = deyimler[i]
            if isinstance(d, IslevTanimDugumu):
                deyimler[i] = IcIslevIsaretiDugumu(d, satir=d.satir, sutun=d.sutun)
                if getattr(d, "kimlik_atamasi", None) is not None:
                    deyimler.insert(i, d.kimlik_atamasi)
                    d.kimlik_atamasi = None
            else:
                _isaretle(d)


def _dosya_tanimlarini_bul(deyimler, ust_deyim=None, golge=frozenset(), dongude=False):
    """Dosya düzeyindeki işlev ve kalıp tanımları, bloklardakiler dahil (işlev, kısa işlev ve kalıp gövdelerine inmeden):
    (deyim listesi, sıra, onu içeren üst düzey deyim, çevreleyen 'yakala' değişkenleri, döngünün içinde mi)."""
    if isinstance(deyimler, dict):
        deyimler = list(deyimler.values())
    if isinstance(deyimler, (list, tuple)):
        for i, d in enumerate(deyimler):
            if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
                yield deyimler, i, ust_deyim or d, golge, dongude
            else:
                yield from _dosya_tanimlarini_bul(d, ust_deyim or d, golge, dongude)
    elif isinstance(deyimler, DeneDugumu):
        yield from _dosya_tanimlarini_bul(deyimler.dene_govde, ust_deyim, golge, dongude)
        yield from _dosya_tanimlarini_bul(deyimler.yakala_govde, ust_deyim,
                                          golge | {deyimler.hata_degiskeni} if deyimler.hata_degiskeni else golge, dongude)
    elif isinstance(deyimler, Dugum) and not isinstance(deyimler, (KisaIslevDugumu, OrneklerDugumu)):
        for y in _cocuklar(deyimler):
            yield from _dosya_tanimlarini_bul(y, ust_deyim, golge, dongude or isinstance(deyimler, _DONGULER))


def _ad_gecisleri(x, okuma, baglanan):
    """x'in içindeki bütün adlar: okunan DegiskenDugumu'lar 'okuma'ya, ada değer veren ya da adı örten her yer
    (atama, parametre, döngü, kurucu ve 'yakala' değişkeni, kalıbın alanı) 'baglanan'a; tanımların kendi adları dışında."""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        for y in x:
            _ad_gecisleri(y, okuma, baglanan)
        return
    if not isinstance(x, Dugum):
        return
    if isinstance(x, DegiskenDugumu):
        okuma.append(x)
        return
    if isinstance(x, AtamaDugumu) and isinstance(x.hedef, DegiskenDugumu):
        baglanan.add(x.hedef.ad)
    elif isinstance(x, CokluAtamaDugumu):
        baglanan.update(h.ad for h in x.hedefler if isinstance(h, DegiskenDugumu))
    elif isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)):
        baglanan.update(x.degiskenler)
    elif isinstance(x, DegiskenTanimDugumu):
        baglanan.add(x.ad)
    if isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
        baglanan.update(x.parametreler or ())
    for alan in ("degisken_adi", "degisken_adi2", "hata_degiskeni", "hata_adi"):
        ad = getattr(x, alan, None)
        if isinstance(ad, str):
            baglanan.add(ad)
    for y in _cocuklar(x):
        _ad_gecisleri(y, okuma, baglanan)


def _serbest_mi(x, ad):
    """'ad', x'in içinde dışarıdaki değişken olarak geçebilir mi? Parametre, kurucu ve 'yakala' değişkeni kendi yerinde örter."""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        return any(_serbest_mi(y, ad) for y in x)
    if not isinstance(x, Dugum):
        return False
    if isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
        return _serbest_mi(x.varsayilanlar, ad) or (ad not in (x.parametreler or ()) and _serbest_mi(x.govde, ad))
    if isinstance(x, (ListeUreticiDugumu, SozlukUreticiDugumu)) and ad in x.degiskenler:
        return _serbest_mi(x.koleksiyon, ad)
    if isinstance(x, DeneDugumu) and x.hata_degiskeni == ad:
        return _serbest_mi(x.dene_govde, ad)
    if isinstance(x, OlmazsaDugumu) and x.kip == "yakala" and x.hata_adi == ad:
        return _serbest_mi(x.sol, ad)
    return (isinstance(x, (DegiskenDugumu, DegiskenTanimDugumu)) and x.ad == ad
            or isinstance(x, (HerDugumu, IcinDugumu)) and ad in (x.degisken_adi, getattr(x, "degisken_adi2", None))
            or any(_serbest_mi(y, ad) for y in _cocuklar(x)))


def _disi_degistirenler(x, yerel, sonuc):
    """İşlev ve metot gövdelerinde 'değişken' yazılmadan değer verilen adlar (döngü değişkenleri dahil), o noktada kesin yerel
    olanlar (parametre, bildirilmiş değişken, 'yakala' değişkeni) dışında: dosya düzeyinde o adda bir işlev ya da kalıp varsa
    yorumlayıcı dosya düzeyindeki değişkeni değiştirir. yerel: kesin yerel adlar, işlevlerin dışında None."""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        yerel = None if yerel is None else set(yerel)  # bloktaki bildirim yalnız bloğun kalanında kesindir
        for y in x:
            _disi_degistirenler(y, yerel, sonuc)
        return
    if not isinstance(x, Dugum) or isinstance(x, (KisaIslevDugumu, OrneklerDugumu)):
        return
    if isinstance(x, IslevTanimDugumu):
        _disi_degistirenler(x.govde, (yerel or set()) | set(x.parametreler or ()), sonuc)
        return
    if yerel is not None:
        if isinstance(x, DegiskenTanimDugumu):
            yerel.add(x.ad)
        elif isinstance(x, (AtamaDugumu, CokluAtamaDugumu)):
            hedefler = x.hedefler if isinstance(x, CokluAtamaDugumu) else [x.hedef]
            adlar = {h.ad for h in hedefler if isinstance(h, DegiskenDugumu)}
            (yerel if getattr(x, "degisken_tanimi", False) else sonuc).update(adlar - yerel)
        elif isinstance(x, (HerDugumu, IcinDugumu)):
            sonuc.update({x.degisken_adi, getattr(x, "degisken_adi2", None)} - yerel - {None})
    if isinstance(x, DeneDugumu):
        _disi_degistirenler(x.dene_govde, yerel, sonuc)
        _disi_degistirenler(x.yakala_govde, None if yerel is None else yerel | {x.hata_degiskeni}, sonuc)
        return
    for y in _cocuklar(x):
        _disi_degistirenler(y, yerel, sonuc)


def blok_islevlerini_cikar(kok, gorunen_adlar, atanan_adlar, sayac, erken_kullanilanlar):
    """Dosya düzeyindeki bir blokta (koşul, döngü, 'dene') tanımlanan, birden çok kez tanımlanan, adına (dosya düzeyinde ya da
    bir işlevin içinden) başka değer de verilen ya da tanımından önce kullanılabilecek (erken_kullanilanlar) işlevleri ve
    kalıpları (yerinde) benzersiz adlı ($bN_ad) üst düzey tanım yapar; yerinde 'ad = $bN_ad' ataması kalır. Yorumlayıcıda da
    tanım, çalıştığında o adın değişkenine yeni bir işlev ya da kalıp koyar: hangi tanımın geçerli olduğu ve adın o anda
    tanımlı olup olmadığı değişken kurallarıyla bulunur.

    Adın tek tanımı varsa tanımdan sonra kesin çalışan yerler (aynı bloğun kalanı, tanımın kendi gövdesi) onu doğrudan adıyla
    kullanır: bu çağrılarda işlev, öteki üst düzey işlevler gibi her türle ayrı ayrı kullanılabilir.

    Döngüdeki kalıp yerinde kalır (reddedilir): her turda yeni bir kalıptır, nesneleri öncekilerin nesnelerine eşit değildir."""
    if not isinstance(kok, ProgramDugumu):
        return
    yerler = list(_dosya_tanimlarini_bul(kok.deyimler))
    sayilar = _tanim_sayilari(yerler)
    atanan = atanan_adlar(kok.deyimler)
    _disi_degistirenler(kok.deyimler, None, atanan)
    adlar = {liste[i].ad for liste, i, ust, *_ in yerler if ust is not liste[i] or sayilar[liste[i].ad] > 1 or liste[i].ad in atanan}
    if adlar:
        _tanimlari_cikar(kok, yerler, adlar, gorunen_adlar, sayac)
    adlar = erken_kullanilanlar(kok.deyimler)
    if adlar:
        _tanimlari_cikar(kok, list(_dosya_tanimlarini_bul(kok.deyimler)), adlar, gorunen_adlar, sayac)


def _tanim_sayilari(yerler):
    sayilar = {}
    for liste, i, *_ in yerler:
        sayilar[liste[i].ad] = sayilar.get(liste[i].ad, 0) + 1
    return sayilar


def _tanimlari_cikar(kok, yerler, adlar, gorunen_adlar, sayac):
    """blok_islevlerini_cikar'ın işi: 'adlar'ın bütün tanımları (yerler: _dosya_tanimlarini_bul)."""
    sayilar, tasinan = _tanim_sayilari(yerler), []
    for liste, i, ust, golge, dongude in yerler:
        fn = liste[i]
        if fn.ad not in adlar:
            continue
        if dongude and isinstance(fn, KalipTanimDugumu) or fn.ad in golge or any(_serbest_mi(fn, ad) for ad in golge):
            fn.dongude = dongude
            adlar.discard(fn.ad)  # desteklenmeyen_yapilari_denetle ya da yakala_degiskenlerini_yerellestir reddeder
            continue
        tasinan.append((liste, i, fn, ust, dongude))
    baglanan = set()
    _ad_gecisleri(kok.deyimler, [], baglanan)
    deyimler, tanimlar, kimlikler = list(kok.deyimler), {}, []
    for liste, i, fn, ust, dongude in tasinan:
        if fn.ad not in adlar:
            continue
        ad = fn.ad
        sayac[0] += 1
        ic_ad = f"$b{sayac[0]}_{ad}"
        gorunen_adlar[ic_ad] = ad
        if sayilar[ad] == 1 and ad not in baglanan:
            okuma = []
            _ad_gecisleri([fn, *liste[i + 1:]], okuma, set())
            for dugum in okuma:
                if dugum.ad == ad:
                    dugum.ad = ic_ad
        yer = {"satir": fn.satir, "sutun": fn.sutun}
        fn.gorunen_ad, fn.ad = ad, ic_ad
        liste[i] = AtamaDugumu(DegiskenDugumu(ad, **yer), DegiskenDugumu(ic_ad, **yer), **yer)
        liste[i].tanim_yeri = True
        tanimlar.setdefault(id(ust), []).append(fn)
        if dongude:
            kimlikler.append((liste, i, _kimlik_ver(fn, ad, gorunen_adlar, sayac)))
    for liste, i, atama in reversed(kimlikler):
        liste.insert(i, atama)
    sonuc = []
    for eski, yeni in zip(deyimler, kok.deyimler):
        sonuc.extend(tanimlar.get(id(eski), ()))
        sonuc.append(yeni)
    kok.deyimler[:] = sonuc


def ic_islevleri_cikar(kok, gorunen_adlar, atanan_adlar, sayac):
    """Üst düzey işlevlerin ve kalıp metotlarının içindeki işlevleri (yerinde) üst düzeye taşır; derleme hattının ilk
    geçişidir, her dosya için ayrı çalışır. atanan_adlar: TurCikarici._atanan_adlari_topla; sayac: dosyalar arasında
    ortak [son numara]. Döndürür: değişkenlere verilen iç adlar ($kN_x).

    Taşınan işlevin alanları: ust_islev (içinde tanımlandığı işlev), yakalama (sıralı değişken adları), ic_gerek
    [(sahip işlev, değişken adı ya da iç işlev)], ic_kapsam (dıştaki işlevlerin adları) ve
    ic_kapsam_islevleri (bunların iç işlev olanları; ikisi de yazım önerileri için)."""
    if not isinstance(kok, ProgramDugumu):
        return set()
    ust_adlar = None
    yeni_adlar = set()
    sonuc = []
    for deyim in kok.deyimler:
        if isinstance(deyim, IslevTanimDugumu):
            islevler = [(deyim, False)]
        elif isinstance(deyim, KalipTanimDugumu):
            islevler = [(m, True) for m in deyim.metotlar or ()]
        else:
            islevler = []
        for fn, metot in islevler:
            if not _ic_tanim_var_mi(fn.govde):
                continue
            if ust_adlar is None:
                ust_adlar = atanan_adlar(kok.deyimler)
            try:
                aile = _aileyi_coz(fn, ust_adlar, metot, gorunen_adlar, sayac, yeni_adlar)
            except _Ret as ret:
                fn.ic_ret = str(ret)
                continue
            for d in aile.hepsi():
                _isaretle(d.fn.govde)
                for dugum, ic, _golge in d.kullanim:
                    dugum.ad = ("$ic", ic)
            for d in aile.hepsi():
                if d is aile:
                    continue
                f = d.fn
                sayac[0] += 1
                f.gorunen_ad = f.ad
                f.ad = f"$ic{sayac[0]}_{f.ad}"
                gorunen_adlar[f.ad] = f.gorunen_ad
                f.ust_islev = d.ust.fn
                f.yakalama = sorted(_yakalama(d))
                f.ic_gerek = [(d.ust.fn, f)] + [(s.fn, ad if tur == "degisken" else ad.fn) for tur, ad, s in d.gerek if ad is not d]
                kapsam, u, f.ic_kapsam_islevleri = set(), d.ust, set()
                while u is not None:
                    f.ic_kapsam_islevleri |= set(u.icler) - kapsam
                    kapsam |= u.yerel | set(u.icler)
                    u = u.ust
                f.ic_kapsam = kapsam - {"bu", "kendisi"} if not metot else kapsam
            for d in aile.hepsi():
                d.fn.ic_yakalanan = {ad for a in aile.hepsi() for tur, ad, s in a.gerek if tur == "degisken" and s is d}
                for dugum, ic, _golge in d.kullanim:
                    dugum.ad = ic.fn.ad
            sonuc.extend(d.fn for d in aile.hepsi() if d is not aile)
        sonuc.append(deyim)
    kok.deyimler[:] = sonuc
    return yeni_adlar
