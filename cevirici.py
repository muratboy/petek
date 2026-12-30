"""
Petek Programlama Dili - Python Kaynak Kodu Çevirici (cevirici.py)

Petek Soyut Sözdizim Ağacını (AST) okunabilir, saf Python kaynak koduna çevirir.
Üretilen kod, dilin çalışma zamanı anlamını petek.calisma ve yerleşik işlevlerle paylaşır.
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

import time
import builtins
import difflib
import keyword
import re
import threading
import unicodedata
from decimal import Decimal

import petek.calisma as _c
from petek.belirtec import turkce_kucuk, ascii_katla, SozcukCozumleyici
from petek.ayristirici import (
    Dugum, SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, ListeDugumu, SozlukDugumu,
    DegiskenDugumu, IkiTerimliIslemDugumu, TekTerimliIslemDugumu,
    IslevCagrisiDugumu, EngelliCagriDugumu, AkisCagriDugumu, ZincirCagriDugumu, AdliArgumanDugumu, IndeksErisimDugumu, DilimDugumu,
    AtamaDugumu, DegiskenTanimDugumu, EgerDugumu, IkenDugumu, KezTekrarlaDugumu,
    OlanaKadarDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu, BicimliMetinDugumu,
    IcindeDugumu, SecimDugumu, KullanDugumu, DeneDugumu, NitelikErisimDugumu,
    KalipTanimDugumu, SuresinceDugumu, AriGorevDugumu, KisaIslevDugumu, IslevTanimDugumu, DondurDugumu,
    HataDondurDugumu, SozlesmeDugumu, KirDugumu,
    DevamDugumu, IfadeDeyimiDugumu, ProgramDugumu, ListeUreticiDugumu, SozlukUreticiDugumu, YoksaDugumu,
    OlmazsaDugumu, KosulIfadesiDugumu, SozdizimCozumleyici,
    CokluAtamaDugumu, CokluAtamaOgesiDugumu, coklu_atama_acilimi,
    AralikDeseniDugumu, CokluDesenDugumu, SecimIfadesiDugumu, secim_desenleri, OrneklerDugumu, KumeDugumu,
    KURUCU_ADLARI, kalip_alan_adlari,
)
from petek.hata import PetekHatasi, CalismaZamaniHatasi, DogrulamaHatasi, ZamanAsimiHatasi, istisna_turkce, ic_hata_mi, ic_hata_isaretle
from petek.kesin_hata import SABIT_YOK, sabit_degeri
from petek.yerlesik import (
    varsayilan_ortami_olustur, turkce_tur_adi, YERLESIK_PARAMETRELERI, _VARSAYILAN_YOK,
    GUVENLI_MODDA_KAPALI, _YERLESIK_ADLAR, yerlesik_kopya, _YERLESIK_BASLANGIC, ISLEV_CAGIRAN_YERLESIKLER
)
from petek.calisma import (
    AriGorevi, PetekKuyrugu, _kalan_sure, SistemSonuc, sonuc_turlerini_ayir,
    parametreleri_bagla as _p_parametreleri_bagla, kurucu_alanlari_bagla,
    tanimsiz_ad_hatasi, kapali_islev, kisitlamalari_uygula, kapsam_uyarisi_yaz, modul_yukle, modul_yolu_coz, genis_veri_yigininda, KovanTablosu, ModulNesnesi
)


# Python anahtar kelimeleri ve çevirici özel adları
PYTHON_KEYWORDS = set(keyword.kwlist) | {
    "match", "case", "_", "type"
}
PYTHON_BUILTINS = set(dir(builtins))


def guvenli_ad(ad):
    """Python anahtar kelimeleri, builtins veya dahili ön eklerle çakışan adları güvenli hâle getirir."""
    if "'" in ad:
        # Sözcük çözümleyicinin üleştirme belirteci (2'şer, 10'ar) döngü dışında ad olarak kalabilir: Python adı olamaz
        return "_pkesme_" + ad.replace("'", "_", 1)
    if ad in PYTHON_KEYWORDS or ad in PYTHON_BUILTINS or ad.startswith("_") or ad == "__build_class__":
        return f"_pvar_{ad}"
    return ad


def guvensiz_ad_orijinal(ad):
    """guvenli_ad tarafından dönüştürülmüş adı orijinaline çevirir."""
    if ad.startswith("_pkesme_"):
        return ad[8:].replace("_", "'", 1)
    if ad.startswith("_pvar_"):
        return ad[6:]
    if ad.endswith("_") and (ad[:-1] in PYTHON_KEYWORDS or ad[:-1] in PYTHON_BUILTINS):
        return ad[:-1]
    return ad


def _kapali_islev(ad):
    return kapali_islev(ad)


# ---------------------------------------------------------------------------
# Çevirici Çalışma Zamanı Yardımcıları (Runtime Helpers)
# ---------------------------------------------------------------------------

# Kalıp kurucusu olarak aranan metot adları (sırayla; tek kaynak ayristirici.KURUCU_ADLARI)
_KURUCU_ADLARI = KURUCU_ADLARI


class _p_BagliMetot:
    """Örneğe bağlı metot çağrısı."""
    _petek_islev = True

    def __init__(self, ornek, islev):
        self.ornek = ornek
        self.islev = islev

    def __call__(self, *args, **kwargs):
        if getattr(self.islev, "_has_bu", False):
            return self.islev(self.ornek, *args, **kwargs)
        else:
            return self.islev(*args, _ornek_bu=self.ornek, **kwargs)

    def __repr__(self):
        return f"<bağlı metot {guvensiz_ad_orijinal(self.islev.__name__.removeprefix('_metot_'))}>"


class _p_OrnekNesnesi(_c.OrnekTabani):
    """Kalıptan üretilen hücre örneği."""
    def __init__(self, kalip):
        self.kalip = kalip
        self.nitelikler = {}

    def nitelik_getir(self, ad, satir=None, dosya_adi=None, kaynak_kod=None):
        if ad in self.nitelikler:
            return self.nitelikler[ad]
        if ad in self.kalip.metotlar:
            return _p_BagliMetot(self, self.kalip.metotlar[ad])
        mevcut = list(self.nitelikler.keys()) + list(self.kalip.metotlar.keys())
        raise _c.nitelik_bulunamadi_hatasi(self.kalip.ad, ad, mevcut, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                                           olusmamis=ad in self.kalip.alan_adlari)

    def nitelik_ata(self, ad, deger):
        self.nitelikler[ad] = deger
        return deger

    def __hash__(self):
        # Değişebilir: küme elemanı ya da sözlük anahtarı olamaz. Yerel sözlük sabiti/kurucusu bu hatayı
        # doğrudan verir; ileti yorumlayıcıdaki gibi kalıbın adını taşısın (hücre<Ad>).
        raise TypeError(f"unhashable type: '{turkce_tur_adi(self)}'")


class _p_KalipNesnesi:
    """Petek kalıp tanımı nesnesi."""
    def __init__(self, ad, alan_adlari, alan_kurucu_fn, metotlar, dosya_adi="<kod>", kaynak_kod="", eklenen_alanlar=()):
        self.ad = ad
        self.eklenen_alanlar = eklenen_alanlar
        self.alan_adlari = alan_adlari
        self.alan_kurucu_fn = alan_kurucu_fn
        self.metotlar = metotlar
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod

    def __call__(self, *argumanlar, _adli_argumanlar=None, _satir=0, _sutun=0, **kwargs):
        adli_argumanlar = list(_adli_argumanlar or [])
        for k, v in kwargs.items():
            adli_argumanlar.append((guvensiz_ad_orijinal(k), v, _satir, _sutun))

        ornek = _p_OrnekNesnesi(self)
        if self.alan_kurucu_fn:
            self.alan_kurucu_fn(ornek)

        kurucu = None
        for k_ad in _KURUCU_ADLARI:
            if k_ad in self.metotlar:
                kurucu = self.metotlar[k_ad]
                break

        if kurucu:
            # Nesne konumsal argüman olarak geçmez: alıcısı yazılmamış kurucu ('kur(x)') da çalışır; açıkça
            # yazılmış alıcı ('kur(bu, x)') parametre sayısına katılmaz (yorumlayıcıdaki gibi)
            kurucu(*argumanlar, _adli_argumanlar=adli_argumanlar, _satir=_satir, _ornek_bu=ornek, _kurucu=True)
        else:
            # Kendiliğinden kurucu: alanlar tek kaynaktan (calisma.py) bağlanır
            baglanan = kurucu_alanlari_bagla(
                kalip_adi=self.ad,
                alan_adlari=self.alan_adlari,
                argumanlar=argumanlar,
                adli_argumanlar=adli_argumanlar,
                satir=_satir,
                sutun=_sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod
            )
            ornek.nitelikler.update(baglanan)

        return ornek

    def __repr__(self):
        return f"<kalıp {self.ad}>"


def _p_kisa_islev(govde_fn, parametreler, varsayilan_hesaplayicilar, satir=0, dosya_adi="<kod>", kaynak_kod=""):
    """Kısa işlevler (=>) için çağrı anında varsayılan hesaplama ve parametre bağlama desteği."""
    def sarmal(*_args, _adli_argumanlar=None, _satir=satir, **_kwargs):
        adli = list(_adli_argumanlar or []) + [(k, v, _satir, 0) for k, v in _kwargs.items()]
        baglanan = _p_parametreleri_bagla(
            "isimsiz",
            parametreler,
            varsayilan_hesaplayicilar,
            _args,
            adli,
            satir=_satir,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak_kod,
            is_kalip=False,
        )
        return govde_fn(**{guvenli_ad(p): baglanan[p] for p in parametreler})
    sarmal._petek_islev = f"isimsiz({', '.join(parametreler)})"
    return sarmal


class _p_OrtaklikIslevi:
    """<işlev>_daş(...) ortaklık çağrısını sarmalayan iç yardımcı."""
    def __init__(self, kok_fn, hedef_adi, kok):
        self.kok_fn = kok_fn
        self.hedef_adi = hedef_adi
        self.kok = kok


def _p_ortaklik_hedef_coz(hedef_bulucu, kok_bulucu, hedef_adi, kok):
    try:
        h = hedef_bulucu()
        if h is not _P_YOK:
            return h
    except NameError:
        pass
    try:
        kf = kok_bulucu()
    except NameError:
        kf = _P_YOK
    if kf is not _P_YOK and callable(kf):
        return _p_OrtaklikIslevi(kf, hedef_adi, kok)
    return hedef_bulucu()


def _p_ortaklik_alan_cagir(hedef_adi, kok, alici, args, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod=""):
    adli_args = adli_args or []
    if adli_args:
        mesaj, ipucu = _c.ortaklik_hata_bilgisi("alan_adli", hedef_adi, kok)
        raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu)
    if len(args) < 1:
        mesaj, ipucu = _c.ortaklik_hata_bilgisi("alan_eksik", hedef_adi, kok)
        raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu)
    v0 = alici.nitelikler[kok]
    for bi in args:
        if isinstance(bi, dict) and not isinstance(bi, _c.ModulNesnesi):
            raise CalismaZamaniHatasi(
                f'Sözlükte nokta erişimi desteklenmiyor; sözlük["{kok}"] yaz.',
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu=_c.NOKTA_ERISIMI_IPUCU
            )
        try:
            vi = _c.nitelik_al(bi, kok)
        except CalismaZamaniHatasi as e:
            if not e.satir:
                e.satir = satir
            if not e.dosya_adi or e.dosya_adi == "<kod>":
                e.dosya_adi = dosya_adi
            if not e.kaynak_kod:
                e.kaynak_kod = kaynak_kod
            raise
        if not _c.islem(v0, "==", vi):
            return False
    return True


def _p_ortaklik_islev_cagir(hedef_adi, kok, kok_fn, adaylar, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod="", ufcs=False, ortam=None):
    adli_args = adli_args or []
    if len(adaylar) < 2:
        mesaj, ipucu = _c.ortaklik_hata_bilgisi("islev_eksik", hedef_adi, kok, ufcs=ufcs)
        raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu)
    v0 = _p_cagir(kok_fn, kok, [adaylar[0]], adli_args=adli_args, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, yerlesik_param_ara=True, ortam=ortam)
    for aday in adaylar[1:]:
        vi = _p_cagir(kok_fn, kok, [aday], adli_args=adli_args, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, yerlesik_param_ara=True, ortam=ortam)
        if not _c.islem(v0, "==", vi):
            return False
    return True


def _hata_yeri(tb):
    """İzdeki en içteki çevrilmiş çerçevenin (Petek satırı, çalışma ortamı _p) ikilisi; yoksa (None, None). Her kovan kendi
    ortamıyla çalışır: hata, onu çağıran programın değil oluştuğu dosyanın satırına bağlanır."""
    cerceveler = []
    while tb is not None:
        ortam = tb.tb_frame.f_globals.get("_p")
        if isinstance(ortam, _P_CalismaOrtami):
            cerceveler.append((ortam, tb.tb_lineno))
        tb = tb.tb_next
    for ortam, py_satir in reversed(cerceveler):
        harita = ortam.satir_haritasi
        if py_satir not in harita:  # eşlenmemiş yardımcı satır: en yakın önceki eşlenmiş satır
            py_satir = max((p for p in harita if p <= py_satir), default=None)
        if py_satir is not None:
            return harita[py_satir], ortam
    return None, None


def _konumu_tamamla(ph, satir, dosya_adi, kaynak_kod):
    """Eksik konumlu Petek hatasına yerini yazar: izde çevrilmiş kod varsa (kovan işlevinin ya da yerleşiğin geri çağırdığı
    işlevin içi) orası, yoksa verilen yer (yerleşiğin çağrısı, ana program)."""
    dosya_belli = bool(ph.dosya_adi) and ph.dosya_adi != "<kod>"
    if ph.satir and dosya_belli and ph.kaynak_kod:
        return ph
    p_satir, yer = _hata_yeri(ph.__traceback__)
    if yer is not None:
        satir, dosya_adi, kaynak_kod = p_satir, yer.dosya_adi, yer.kaynak_kod
    if dosya_belli and ph.dosya_adi != dosya_adi:
        return ph  # hata kendi dosyasını söylüyor (ör. çevrilemeyen kovan): başka dosyanın satırı yazılmaz
    ph.satir = ph.satir or satir
    ph.dosya_adi = dosya_adi
    ph.kaynak_kod = ph.kaynak_kod or kaynak_kod
    return ph


def _baglama_hatasi_mi(tb):
    """Hata, izin (tb) ilk çerçevesinin yaptığı çağrının parametre bağlamasından mı? Yeri çağrıdır, çağrılan işlevin dosyası
    değil. İçerideki başka bir çağrının (_p_cagir) hatası ve varsayılan değerin ifadesindeki hata kendi yerinde kalır."""
    tb = tb and tb.tb_next
    while tb is not None and tb.tb_frame.f_code is not _p_cagir.__code__:
        if tb.tb_next is None:
            return tb.tb_frame.f_code is _p_parametreleri_bagla.__code__
        tb = tb.tb_next
    return False


def _duz_kisa_islev_mi(islev):
    """Varsayılansız kısa işlev (=>) düz Python lambda'sına çevrilir; programınki de kovanınki de tanınır (_p yalnız çevrilmiş
    kodun ortamındadır)."""
    return getattr(islev, "__name__", "") == "<lambda>" and "_p" in islev.__globals__


def _duz_kisa_islev_parametreleri(islev):
    kod_nesnesi = islev.__code__
    return [guvensiz_ad_orijinal(v) for v in kod_nesnesi.co_varnames[:kod_nesnesi.co_argcount]]


def islev_imzasi(islev):
    """Çevrilmiş kullanıcı işlevinin metindeki imzası ('iki_kat(n)', 'isimsiz(x)'); yerleşikte None."""
    if _duz_kisa_islev_mi(islev):
        return f"isimsiz({', '.join(_duz_kisa_islev_parametreleri(islev))})"
    return getattr(islev, "_petek_islev", None)


def _duz_kisa_islev_bagla(islev, args, adli_args, satir, dosya_adi, kaynak_kod):
    """Düz lambda'nın argümanlarını parametre sırasına koyar; uymuyorlarsa yorumlayıcıdaki 'isimsiz' işlevin hatasını verir."""
    parametreler = _duz_kisa_islev_parametreleri(islev)
    baglanan = _p_parametreleri_bagla(
        "isimsiz", parametreler, {}, args, adli_args,
        satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, is_kalip=False,
    )
    return [baglanan[p] for p in parametreler]


def _geri_cagri_hatasi(te, args, satir, dosya_adi, kaynak_kod):
    """Yerleşiğin geri çağırdığı işlevden (l.eşle(f)) gelen TypeError'ı ayıklar: gövdede oluşan hata kendi satırına bağlanmak
    üzere olduğu gibi, düz lambda'nın yanlış sayıda argümanla çağrılması yorumlayıcının parametre hatası olarak fırlatılır.
    Yerleşiğin kendi hatasında sessizce döner."""
    if _hata_yeri(te.__traceback__)[1] is not None:
        raise te
    ileti = str(te)
    if "<lambda>()" not in ileti:
        return
    fazla = re.search(r"takes (\d+) positional arguments? but (\d+)", ileti)
    eksikler = re.findall(r"'([^']+)'", ileti)
    for islev in args:
        if _duz_kisa_islev_mi(islev):
            n = islev.__code__.co_argcount
            if fazla and int(fazla[1]) == n:
                _duz_kisa_islev_bagla(islev, [None] * int(fazla[2]), [], satir, dosya_adi, kaynak_kod)
            elif eksikler and eksikler == list(islev.__code__.co_varnames[:n][-len(eksikler):]):
                _duz_kisa_islev_bagla(islev, [None] * (n - len(eksikler)), [], satir, dosya_adi, kaynak_kod)


def _p_cagir(hedef, hedef_adi, args, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod="", yerlesik_param_ara=True, alici_adi=None, ortam=None, nitelik_mi=False):
    """İşlev çağırma denetleyicisi. nitelik_mi: hedef bir nitelik değeridir (x.ad(), 'ince(x.ad)'), düz ad değil."""
    if isinstance(hedef, _p_OrtaklikIslevi):
        return _p_ortaklik_islev_cagir(
            hedef.hedef_adi, hedef.kok, hedef.kok_fn, list(args), adli_args=adli_args,
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ufcs=False, ortam=ortam
        )
    if not callable(hedef):
        raise CalismaZamaniHatasi(
            _c.islev_degil_iletisi(hedef_adi, turkce_tur_adi(hedef)),
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu=_c.islev_degil_ipucu(None if nitelik_mi else hedef_adi, turkce_tur_adi(hedef), not args and not adli_args)
        )

    adli_args = adli_args or []
    if hasattr(hedef, "_petek_islev") or isinstance(hedef, _p_KalipNesnesi):
        # Kullanıcı işlevi / kalıbı: yorumlayıcıdaki gibi hata, oluştuğu iç düğümün satırında kalır;
        # konumsuz hataya çağrı satırı yazılmaz (petek_hatasi_yap en içteki çevrilmiş satırı eşler).
        try:
            return hedef(*args, _adli_argumanlar=adli_args, _satir=satir)
        except RecursionError:
            mesaj, ipucu = _c.ozyineleme_iletisi(hedef_adi)
            raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu) from None
        except PetekHatasi as ph:
            if _baglama_hatasi_mi(ph.__traceback__):  # kovandaki işleve yanlış argüman: çağıran dosyanın satırı
                ph.dosya_adi, ph.kaynak_kod = dosya_adi, kaynak_kod
            raise
    if _duz_kisa_islev_mi(hedef):
        # Yorumlayıcıdaki 'isimsiz' kullanıcı işlevi gibi davranmalı: parametre hataları onun iletisiyle, gövde
        # hataları kendi satırında.
        if adli_args or len(args) != hedef.__code__.co_argcount:
            args = _duz_kisa_islev_bagla(hedef, args, adli_args, satir, dosya_adi, kaynak_kod)
        try:
            return hedef(*args)
        except RecursionError:
            mesaj, ipucu = _c.ozyineleme_iletisi(hedef_adi)
            raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu) from None
    try:
        # Yerleşik işlev veya standart Python işlevi
        bilgi = getattr(hedef, "_petek_bilgi", None)
        if bilgi is None and yerlesik_param_ara and not hasattr(hedef, "__self__") and hedef_adi in YERLESIK_PARAMETRELERI:
            bilgi = (hedef_adi, YERLESIK_PARAMETRELERI[hedef_adi])

        if bilgi is not None:
            islev_gercek_adi, param_listesi = bilgi
            if hedef_adi in getattr(hedef, "_petek_adlari", ()):  # iletide çağrıdaki ad (yorumlayici._hedefi_cagir)
                islev_gercek_adi = hedef_adi
            parametreler = [p[0] for p in param_listesi]
            varsayilanlar = {p[0]: (lambda v=p[1]: v) for p in param_listesi if p[1] is not _VARSAYILAN_YOK}

            baglanan = _p_parametreleri_bagla(
                islev_adi=islev_gercek_adi,
                parametreler=parametreler,
                varsayilan_hesaplayicilar=varsayilanlar,
                argumanlar=args,
                adli_argumanlar=adli_args,
                satir=satir,
                dosya_adi=dosya_adi,
                kaynak_kod=kaynak_kod,
                is_kalip=False
            )
            sirali = [baglanan[p] for p in parametreler]
            try:
                return hedef(*sirali)
            except TypeError as te:
                _geri_cagri_hatasi(te, sirali, satir, dosya_adi, kaynak_kod)
                raise _c.yerlesik_cagri_hatasi_isle(
                    hedef, hedef_adi, sirali, kwargs={}, te=te,
                    satir=satir, sutun=0, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                    alici_ifadesi=alici_adi
                ) from None

        # Parametre adları tablosu olmayan yerleşik (yaz, kesir ...)
        if adli_args:
            raise CalismaZamaniHatasi(
                f"'{hedef_adi}' yerleşik işlevi adlı argüman desteklemiyor.",
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
            )
        try:
            return hedef(*args)
        except TypeError as te:
            _geri_cagri_hatasi(te, args, satir, dosya_adi, kaynak_kod)
            raise _c.yerlesik_cagri_hatasi_isle(
                hedef, hedef_adi, args, kwargs={}, te=te,
                satir=satir, sutun=0, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                alici_ifadesi=alici_adi
            ) from None

    except RecursionError:
        mesaj, ipucu = _c.derinlik_siniri_iletisi(hedef_adi)
        raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu) from None
    except PetekHatasi as ph:
        if isinstance(ph.__cause__, TypeError):  # yerleşik (sırala) işlevden gelen TypeError'ı kendi iletisiyle örttü
            _geri_cagri_hatasi(ph.__cause__, [*args, *(a[1] for a in adli_args)], satir, dosya_adi, kaynak_kod)
        if _baglama_hatasi_mi(ph.__traceback__.tb_next):  # yerleşik, işlevi (l.eşle(f)) yanlış sayıda argümanla çağırdı
            ph.satir, ph.dosya_adi, ph.kaynak_kod = satir, dosya_adi, kaynak_kod
        raise _konumu_tamamla(ph, satir, dosya_adi, kaynak_kod)


def _p_cagrilabilir(hedef, hedef_adi, satir=0, dosya_adi="<kod>", kaynak_kod="", bos_cagri=False):
    """Çağrının hedefi argümanlar hesaplanmadan önce denetlenir (yorumlayıcıdaki sıra): çağrılamıyorsa argümanların yan
    etkileri ve hataları görünmeden durulur. Çevirici bu denetimi yalnız yeniden bağlanabilen adlarda ve ad olmayan
    hedeflerde üretir (bkz. _yeniden_baglanan_adlar). Ortaklık sarmalayıcısını _p_cagir çözer."""
    if callable(hedef) or isinstance(hedef, _p_OrtaklikIslevi):
        return hedef
    raise CalismaZamaniHatasi(
        _c.islev_degil_iletisi(hedef_adi, turkce_tur_adi(hedef)),
        satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        ipucu=_c.islev_degil_ipucu(hedef_adi, turkce_tur_adi(hedef), bos_cagri)
    )


class _p_NitelikPlani:
    """x.ad(...)'da ad x'in niteliği değilse çözümün sonucu (UFCS ya da ortaklık); bkz. _p_nitelik_hedef."""
    __slots__ = ("tur", "fn", "alici", "kok")

    def __init__(self, tur, fn, alici, kok=None):
        self.tur = tur  # "ufcs", "ortaklik_alan", "ortaklik_islev"
        self.fn = fn
        self.alici = alici
        self.kok = kok


def _p_nitelik_hedef(alici, ad, ufcs_bulucu, satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, kok_bulucu=None, bos_cagri=False):
    """Nitelik çağrısının (x.ad(...)) hedefini argümanlar hesaplanmadan önce çözer (yorumlayıcıdaki sıra): niteliğin
    çağrılabilir değeri ya da _p_NitelikPlani (UFCS, ortaklık). Bulunamazsa ya da çağrılamıyorsa yorumlayıcının hatasını
    argümanlara geçmeden verir. Çağrıyı _p_nitelik_hedefi_cagir yapar."""
    if isinstance(alici, dict) and not isinstance(alici, _c.ModulNesnesi):
        # 9.1: Sözlükte nokta çağrısı yalnızca görünür UFCS işlevleri içindir
        try:
            ufcs_fn = ufcs_bulucu()
        except NameError:
            ufcs_fn = None
        if ufcs_fn is not _P_YOK and callable(ufcs_fn):
            return _p_NitelikPlani("ufcs", ufcs_fn, alici)
        kok = _c.ortaklik_koku(ad)
        if kok is not None and kok_bulucu is not None:
            try:
                kok_fn = kok_bulucu()
            except NameError:
                kok_fn = None
            if kok_fn is not _P_YOK and callable(kok_fn):
                return _p_NitelikPlani("ortaklik_islev", kok_fn, alici, kok)
        if ad == "eklen":
            raise _c.tanimsiz_ad_hatasi(
                ad, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, cagri_mi=True
            )
        alici_str = alici_adi or "sözlük"
        hata = CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; {alici_str}["{ad}"](...) yaz.',
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
        )
        hata.nokta = (ad, alici, True)
        raise hata

    try:
        hedef = _c.nitelik_al(alici, ad)
    except CalismaZamaniHatasi as nitelik_hatasi:
        try:
            ufcs_fn = ufcs_bulucu()
        except NameError:
            ufcs_fn = None
        modul_mu = type(alici) is _c.ModulNesnesi  # ad alanı: dışarıdaki işlev modülün kendisiyle çağrılmaz
        if ufcs_fn is not _P_YOK and callable(ufcs_fn):
            if not modul_mu:
                return _p_NitelikPlani("ufcs", ufcs_fn, alici)
            if not getattr(nitelik_hatasi, "yukleniyor_hatasi", False):
                nitelik_hatasi.ipucu = _c.modul_disi_ipucu(ad)
        kok = _c.ortaklik_koku(ad) if not modul_mu else None
        if kok is not None:
            if isinstance(alici, _p_OrnekNesnesi) and kok in alici.nitelikler:
                return _p_NitelikPlani("ortaklik_alan", None, alici, kok)
            if kok_bulucu is not None:
                try:
                    kok_fn = kok_bulucu()
                except NameError:
                    kok_fn = None
                if kok_fn is not _P_YOK and callable(kok_fn):
                    return _p_NitelikPlani("ortaklik_islev", kok_fn, alici, kok)
        if ad == "eklen" and not modul_mu:
            raise _c.tanimsiz_ad_hatasi(
                ad, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, cagri_mi=True
            )
        if nitelik_hatasi.satir is None or nitelik_hatasi.satir == 0:
            nitelik_hatasi.satir = satir
        if not nitelik_hatasi.dosya_adi or nitelik_hatasi.dosya_adi == "<kod>":
            nitelik_hatasi.dosya_adi = dosya_adi
        if not nitelik_hatasi.kaynak_kod:
            nitelik_hatasi.kaynak_kod = kaynak_kod
        if nitelik_hatasi.nokta_ipucu_alir:
            nitelik_hatasi.nokta = (ad, alici, True)
        raise nitelik_hatasi
    if not callable(hedef):
        raise CalismaZamaniHatasi(
            _c.islev_degil_iletisi(ad, turkce_tur_adi(hedef)),
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu=_c.islev_degil_ipucu(tur=turkce_tur_adi(hedef), bos_cagri=bos_cagri)
        )
    return hedef


def _p_nitelik_hedefi_cagir(hedef, ad, args, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, ortam=None):
    """_p_nitelik_hedef'in çözdüğü hedefi hesaplanmış argümanlarla çağırır."""
    if type(hedef) is _p_NitelikPlani:
        if hedef.tur == "ufcs":
            return _p_cagir(
                hedef.fn, ad, [hedef.alici] + list(args), adli_args=adli_args,
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                yerlesik_param_ara=True, alici_adi=alici_adi, ortam=ortam
            )
        if hedef.tur == "ortaklik_alan":
            return _p_ortaklik_alan_cagir(
                ad, hedef.kok, hedef.alici, list(args), adli_args=adli_args,
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
            )
        return _p_ortaklik_islev_cagir(
            ad, hedef.kok, hedef.fn, [hedef.alici] + list(args), adli_args=adli_args,
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ufcs=True, ortam=ortam
        )
    return _p_cagir(
        hedef, ad, args, adli_args=adli_args,
        satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        yerlesik_param_ara=False, alici_adi=alici_adi, ortam=ortam, nitelik_mi=True
    )


def _p_nitelik_cagir(alici, ad, ufcs_bulucu, args, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, ortam=None, kok_bulucu=None):
    """Nitelik çağrısı ve UFCS (Evrensel İşlev Çağrısı) denetleyicisi; argümanlar hesaplanmış gelir. Önceden üretilmiş
    (--python) kod için korunur; çevirici artık _p_nitelik_hedef ile _p_nitelik_hedefi_cagir üretir."""
    hedef = _p_nitelik_hedef(alici, ad, ufcs_bulucu, satir, dosya_adi, kaynak_kod, alici_adi, kok_bulucu)
    return _p_nitelik_hedefi_cagir(hedef, ad, args, adli_args, satir, dosya_adi, kaynak_kod, alici_adi, ortam)


def _p_nitelik_al(nesne, ad, satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, ortam=None):
    """Nitelik okuma denetleyicisi."""
    if isinstance(nesne, dict) and not isinstance(nesne, _c.ModulNesnesi):
        alici_str = alici_adi or "sözlük"
        hata = CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; {alici_str}["{ad}"] yaz.',
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
        )
        hata.nokta = (ad, nesne, False)
        raise hata
    try:
        return _c.nitelik_al(nesne, ad)
    except CalismaZamaniHatasi as e:
        if e.nokta_ipucu_alir:
            e.nokta = (ad, nesne, False)
        if e.satir is None or e.satir == 0:
            e.satir = satir
        if not e.dosya_adi or e.dosya_adi == "<kod>":
            e.dosya_adi = dosya_adi
        if not e.kaynak_kod:
            e.kaynak_kod = kaynak_kod
        raise e


def _p_nitelik_ata(nesne, ad, deger, islec="=", satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, ortam=None):
    """Nitelik atama denetleyicisi."""
    if isinstance(nesne, dict) and not isinstance(nesne, _c.ModulNesnesi):
        alici_str = alici_adi or "sözlük"
        raise CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; {alici_str}["{ad}"] yaz.',
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu=_c.NOKTA_ERISIMI_IPUCU
        )
    def konumla(e):
        if e.satir is None or e.satir == 0:
            e.satir = satir
        if not e.dosya_adi or e.dosya_adi == "<kod>":
            e.dosya_adi = dosya_adi
        if not e.kaynak_kod:
            e.kaynak_kod = kaynak_kod
        return e

    # Sağ taraf (thunk) konumlama dışında hesaplanır: içindeki çağrılarda oluşan hata kendi satırında kalır
    if islec == "=":
        yeni = deger()
    else:
        try:
            eski = _c.nitelik_al(nesne, ad)
        except CalismaZamaniHatasi as e:
            raise konumla(e)
        d = deger()
        try:
            yeni = _c.islem(eski, islec[:-1], d)
        except CalismaZamaniHatasi as e:
            raise konumla(e)
    try:
        return _c.nitelik_ata(nesne, ad, yeni)
    except CalismaZamaniHatasi as e:
        raise konumla(e)


def _p_sira_bilesik_ata(koleksiyon, sira, deger, islec, satir=0, dosya_adi="<kod>", kaynak_kod="", uzaklik_mi=False):
    """Liste veya sözlük sırasına/uzaklığına bileşik atama (+=, -=, vb.).

    deger bir thunk'tır: yorumlayıcıdaki gibi önce eski değer okunur (hata varsa o verilir), sonra sağ taraf."""
    if uzaklik_mi:
        eski = _c.uzaklik_al(koleksiyon, sira)
        yeni = _c.islem(eski, islec, deger())
        _c.uzaklik_ata(koleksiyon, sira, yeni)
        return yeni
    if isinstance(koleksiyon, dict):
        if not _c.icinde(sira, koleksiyon):  # değişmez olmayan anahtarda yorumlayıcıyla aynı Türkçe hata
            raise CalismaZamaniHatasi(
                f"'{_c.metne(sira)}' anahtarı sözlükte bulunmadığından '{islec}=' işlemi yapılamaz.",
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
            )
        eski = koleksiyon[sira]
    else:
        eski = _c.sira_al(koleksiyon, sira)

    yeni = _c.islem(eski, islec, deger())
    _c.sira_ata(koleksiyon, sira, yeni)
    return yeni


def _p_sozluk_kur(*ciftler):
    """Sözlüğü yorumlayıcının sırasıyla kurar: anahtar, değer, ekleme (bkz. _kurma_sirasi_gozlenir_mi)."""
    s = {}
    for anahtar, deger in ciftler:
        k = anahtar()
        v = deger()
        s[k] = v
    return s


def _p_kume_kur(*ogeler):
    """Kümeyi yorumlayıcının sırasıyla kurar: her öğe hesaplanır hesaplanmaz eklenir."""
    kume = _c.Kume()
    for oge in ogeler:
        kume.ekle(oge())
    return kume


def _yan_etkisiz_mi(d):
    """Hesaplanması gözlenemeyen ifade: değişken ya da sabit (sayı, metin, mantık, boş, bunlardan liste)."""
    if isinstance(d, ListeDugumu):
        return all(_yan_etkisiz_mi(e) for e in d.elemanlar)
    return isinstance(d, DegiskenDugumu) or sabit_degeri(d) is not SABIT_YOK


def _kurma_sirasi_gozlenir_mi(ciftler):
    """Sözlük (anahtar, değer) ya da küme (öğe,) kurucusunda, eklenirken hata verebilen bir anahtardan sonra yan etkisi ya da
    kendi hatası olabilen bir ifade var mı? Python'un kurucusu önce bütün ifadeleri hesaplar, yorumlayıcı her çifti
    hesapladığı anda ekler; fark yalnız bu durumda görünür."""
    hatali_olabilir = False
    for cift in ciftler:
        if hatali_olabilir and not all(_yan_etkisiz_mi(x) for x in cift):
            return True
        if not isinstance(cift[0], (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, BicimliMetinDugumu)):
            hatali_olabilir = True
    return False


def _p_yikici_cagir(nesne, satir=0, dosya_adi="<kod>", kaynak_kod=""):
    """Süresince bloğu çıkışında nesnenin bırakılınca/birakilinca veya kapat metodunu çağırır."""
    if isinstance(nesne, _p_OrnekNesnesi):
        for y_ad in ("bırakılınca", "birakilinca"):
            if y_ad in nesne.kalip.metotlar:
                _p_cagir(_p_BagliMetot(nesne, nesne.kalip.metotlar[y_ad]), y_ad, [], satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
                return
    elif hasattr(nesne, "kapat") and callable(nesne.kapat):
        nesne.kapat()


def _alt_modul_calistir(bulunan, kaynak, modul, kovanlar=None, kovan_tablosu=None, uyari_akisi=None, guvenli_mod=False, zaman_siniri=None, bitis_zamani=None):
    with _KOVAN_KILIDI:
        modul_cevirici, code_obj = _kovan_cevirisi(bulunan, kaynak, {} if kovanlar is None else kovanlar, uyari_akisi=uyari_akisi)
    modul_globals = modul_cevirici.hazirla_ortam(
        kovan_tablosu=kovan_tablosu, uyari_akisi=uyari_akisi,
        guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri, bitis_zamani=bitis_zamani,
    )
    _mp = modul_globals["_p"]
    modul.bagla(
        modul_globals, _mp.sabitler, _mp.yerlesik_baslangic,
        ad_cevir=guvenli_ad, anahtar_cevir=guvensiz_ad_orijinal,
    )
    exec(code_obj, modul_globals)
    return modul


def _p_modul_kullan(hedef_str, globals_dict, satir=0, dosya_adi="<kod>", kaynak_kod="", guvenli_mod=False, bitis_zamani=None, sutun=0, iceri_aktar=True, sabit_denetle=None, kovanlar=None, kovan_tablosu=None, uyari_akisi=None, zaman_siniri=None):
    """'kullan' deyimini yürütür (sabit_denetle(ad): yorumlayıcıdaki gibi sabitin üzerine ad bağlanmasını reddeder)."""
    modul_sozluk, baglanacak_adlar = modul_yukle(
        hedef=hedef_str,
        alt_calistir_fn=lambda bulunan, kaynak, modul: _alt_modul_calistir(
            bulunan, kaynak, modul, kovanlar=kovanlar, kovan_tablosu=kovan_tablosu,
            uyari_akisi=uyari_akisi, guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri, bitis_zamani=bitis_zamani,
        ),
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        satir=satir,
        sutun=sutun,
        guvenli_mod=guvenli_mod,
        bitis_zamani=bitis_zamani,
        kovan_tablosu=kovan_tablosu,
    )
    if iceri_aktar:
        ogeler = list(modul_sozluk.items())
        if sabit_denetle is not None:
            for ad in [*(k for k, _ in ogeler), *baglanacak_adlar]:
                sabit_denetle(ad)
        for k, v in ogeler:
            globals_dict[guvenli_ad(k)] = v
        for ad in baglanacak_adlar:
            globals_dict[guvenli_ad(ad)] = modul_sozluk
    return modul_sozluk


def _p_ari_baslat(islev, argumanlar=None, ad="işçi_arı", adli=None, satir=0, dosya_adi="<kod>", kaynak_kod=""):
    if adli:  # yorumlayıcıdaki gibi: adlı argüman yalnız kullanıcı işlevine/kalıbına/metoduna verilebilir
        if not (hasattr(islev, "_petek_islev") or isinstance(islev, (_p_KalipNesnesi, _p_BagliMetot))):
            raise CalismaZamaniHatasi(
                "'arı başlat' ile yerleşik işleve adlı argüman verilemez.",
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu="Argümanları sırasıyla ver ya da yerleşiği kendi işlevinin içinden çağır.",
            )
        hedef = islev
        islev = lambda *konumsal: hedef(*konumsal, _adli_argumanlar=adli, _satir=satir)
    return AriGorevi(islev, argumanlar or [], ad=ad)


class _p_HataDonus(Exception):
    """İfade konumundan ('olmazsa döndür' / 'olmazsa e => hata döndür ...') işlev hata dönüşü."""
    def __init__(self, sonuc):
        self.sonuc = sonuc


def _p_hata_dondur_ifade(deger):
    raise _p_HataDonus(SistemSonuc(False, None, deger))


def _p_olmazsa_varsayilan(sol_fn, sag_fn):
    try:
        sol = sol_fn()
    except (SystemExit, KeyboardInterrupt, _p_HataDonus, ZamanAsimiHatasi, BrokenPipeError):
        raise
    except Exception as e:
        if ic_hata_mi(e):
            raise  # tanınmayan iç hata yakalanmaz (yorumlayıcıyla aynı)
        return sag_fn()
    if isinstance(sol, SistemSonuc):
        if sol.basarili:
            return sol.deger
        return sag_fn()
    return sol


def _p_olmazsa_dondur(sol_fn, islevde=True, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
    if not islevde:
        raise CalismaZamaniHatasi(
            "'olmazsa döndür' yalnızca işlev içinde kullanılabilir.",
            satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu="Üst düzeyde varsayılan değer ('olmazsa değer') veya hata yakalama ('olmazsa h => ...') kullan."
        )
    try:
        sol = sol_fn()
    except (SystemExit, KeyboardInterrupt, _p_HataDonus, ZamanAsimiHatasi, BrokenPipeError):
        raise
    except Exception as e:
        if ic_hata_mi(e):
            raise
        raise _p_HataDonus(None)
    if isinstance(sol, SistemSonuc):
        if sol.basarili:
            return sol.deger
        raise _p_HataDonus(SistemSonuc(False, None, sol.hata))
    return sol


def _p_olmazsa_yakala(sol_fn, yakala_fn):
    try:
        sol = sol_fn()
    except (SystemExit, KeyboardInterrupt, _p_HataDonus, ZamanAsimiHatasi, BrokenPipeError):
        raise
    except Exception as e:
        if ic_hata_mi(e):
            raise
        return yakala_fn(_c.hata_metni(e))
    if isinstance(sol, SistemSonuc):
        if sol.basarili:
            return sol.deger
        return yakala_fn(sol.hata)
    return sol


def _p_kisa_olmazsa(fn):
    try:
        return fn()
    except _p_HataDonus as hd:
        return hd.sonuc


def _p_akis_hata(ek, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
    raise CalismaZamaniHatasi(
        f"'){ek}' eki için çağrıda en az bir alıcı veya konumsal argüman bulunmalıdır.",
        satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        ipucu=f"Örnek: liste.ekle(x){ek} veya ekle(liste, x){ek}"
    )


def _p_zincir_cagir(sonuc, isleyici_fn, hedef_adi, satir=0, dosya_adi="<kod>", kaynak_kod="", ortam=None, nitelik_mi=False):
    if sonuc is None:
        return None
    fn = isleyici_fn()
    return _p_cagir(
        fn, hedef_adi, [sonuc], adli_args=[],
        satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        yerlesik_param_ara=True, ortam=ortam, nitelik_mi=nitelik_mi
    )


def _p_sonuc_sarmala(deger):
    if isinstance(deger, SistemSonuc):
        return deger
    return SistemSonuc(True, deger, None)


# Gölge yerelin (bkz. _KapsamAnalizcisi._golge_analizi) henüz bildirilmediğini gösteren işaret
_P_YOK = object()


class _P_CalismaOrtami:
    """Üretilen Python kodunun çıplak yerleşiklere ihtiyaç duymadan çalıştığı yardımcı nesne."""
    def __init__(self, dosya_adi="<kod>", kaynak_kod="", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None, bitis_zamani=None, kovan_tablosu=None):
        self.c = _c
        self.Decimal = Decimal
        self.CalismaZamaniHatasi = CalismaZamaniHatasi
        self.DogrulamaHatasi = DogrulamaHatasi
        self.PetekHatasi = PetekHatasi
        self.ZamanAsimiHatasi = ZamanAsimiHatasi
        self.SistemSonuc = SistemSonuc
        self.HataDonus = _p_HataDonus
        self.hata_dondur_ifade = _p_hata_dondur_ifade
        self.olmazsa_varsayilan = _p_olmazsa_varsayilan
        self.olmazsa_dondur = lambda sol_fn, islevde=True, satir=0, sutun=0: _p_olmazsa_dondur(
            sol_fn, islevde=islevde, satir=satir, sutun=sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
        )
        self.olmazsa_yakala = _p_olmazsa_yakala
        self.kisa_olmazsa = _p_kisa_olmazsa
        self.akis_hata = lambda ek, satir=0, sutun=0: _p_akis_hata(ek, satir=satir, sutun=sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
        self.zincir_cagir = lambda sonuc, isleyici_fn, hedef_adi, satir=0, nitelik_mi=False: _p_zincir_cagir(
            sonuc, isleyici_fn, hedef_adi, satir=satir, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ortam=self,
            nitelik_mi=nitelik_mi
        )
        self.sonuc_sarmala = _p_sonuc_sarmala
        self.cagir = lambda *a, **k: _p_cagir(*a, ortam=self, **k)
        self.nitelik_cagir = lambda *a, **k: _p_nitelik_cagir(*a, ortam=self, **k)
        # Yorumlayıcıdaki sıra: çağrının hedefi argümanlardan önce çözülür ve denetlenir (üretilen kod konumsal geçer)
        self.cagrilabilir = _p_cagrilabilir
        self.nitelik_hedef = _p_nitelik_hedef
        self.nitelik_hedefi_cagir = _p_nitelik_hedefi_cagir
        self.ortaklik_hedef_coz = _p_ortaklik_hedef_coz
        self.parametreleri_bagla = _p_parametreleri_bagla
        self.nitelik_al = lambda *a, **k: _p_nitelik_al(*a, ortam=self, **k)
        self.nitelik_ata = lambda *a, **k: _p_nitelik_ata(*a, ortam=self, **k)
        self.sira_bilesik_ata = _p_sira_bilesik_ata
        self.yikici_cagir = _p_yikici_cagir
        self.KalipNesnesi = _p_KalipNesnesi
        self.OrnekNesnesi = _p_OrnekNesnesi
        self.BagliMetot = _p_BagliMetot
        self.ari_baslat = _p_ari_baslat
        self.kisa_islev = _p_kisa_islev
        self.kopya = yerlesik_kopya
        self.hata_metni = _c.hata_metni
        self.ic_hata_mi = ic_hata_mi
        self.range = range
        self.list = list
        self.set = set
        self.Exception = Exception
        self.SystemExit = SystemExit
        self.KeyboardInterrupt = KeyboardInterrupt
        self.BrokenPipeError = BrokenPipeError
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod
        self.satir_haritasi = {}         # Python satırı -> Petek satırı (bkz. _hata_yeri)
        self.cagri_hedef_adlari = set()  # (Petek satırı, ad): çağrı hedefi olarak yazılmış adlar (tanımsız ad önerisi)
        self.uyari_akisi = uyari_akisi
        self.guvenli_mod = guvenli_mod
        self.zaman_siniri = zaman_siniri
        if bitis_zamani is not None:
            self.bitis_zamani = bitis_zamani
        else:
            self.bitis_zamani = time.monotonic() + zaman_siniri if zaman_siniri is not None else None
        self.verilen_uyarilar = set()
        self.sabitler = set()
        self.modul_sozluk = None
        self.yerlesik_baslangic = {}
        self.kovan_tablosu = kovan_tablosu if kovan_tablosu is not None else KovanTablosu()
        self._ana_kayit = None
        # 'örnekler:' blokları: (işlev adı, sıra, satır, sol/ifade thunk'ı, sağ thunk ya da None); 'petek test' çalıştırır
        self.ornekler = []

    def _canli_modul(self):
        return ModulNesnesi(
            depo=self.modul_sozluk,
            sabitler=self.sabitler,
            yerlesikler=self.yerlesik_baslangic,
            ad_cevir=guvenli_ad,
            anahtar_cevir=guvensiz_ad_orijinal,
        )

    def ana_programi_kaydet(self):
        if self._ana_kayit is None:
            self._ana_kayit = self.kovan_tablosu.ana_program_baslat(self.dosya_adi, self._canli_modul())
        return self._ana_kayit

    def ana_programi_bitir(self, basarili=True):
        if self._ana_kayit is not None:
            kayit, self._ana_kayit = self._ana_kayit, None
            self.kovan_tablosu.ana_program_bitir(kayit, basarili=basarili)

    def kullanimdan_kalkma_uyarisi(self, anahtar, ileti, ipucu=None, satir=None):
        _c.kullanimdan_kalkma_uyarisi(
            anahtar=anahtar,
            ileti=ileti,
            ipucu=ipucu,
            dosya_adi=self.dosya_adi,
            satir=satir,
            uyari_akisi=self.uyari_akisi,
            verilen_uyarilar=self.verilen_uyarilar
        )

    def kapsam_uyarisi(self, ad, satir):
        anahtar = (self.dosya_adi, satir, ad)
        if anahtar in self.verilen_uyarilar:
            return
        self.verilen_uyarilar.add(anahtar)
        kapsam_uyarisi_yaz(ad, dosya_adi=self.dosya_adi, satir=satir, uyari_akisi=self.uyari_akisi)

    def ustte_var_mi(self, ad, anahtar):
        """Üst düzeyde o anda 'ad' değişkeni var mı? İlk hâlindeki yerleşik değişken sayılmaz (yorumlayici.Ortam.ata)."""
        return anahtar in self.modul_sozluk and not (
            ad in self.yerlesik_baslangic and self.modul_sozluk[anahtar] is self.yerlesik_baslangic[ad])

    def golge_uyarisi(self, ad, anahtar, satir):
        """Gölgelenen ad yerel bildirilmeden düz atanıyor: dıştaki değişken varsa uyarır (yorumlayıcının
        _kapsam_uyarisi_denetle kuralı)."""
        if self.ustte_var_mi(ad, anahtar):
            self.kapsam_uyarisi(ad, satir)

    def sabit_tanimla(self, ad):
        self.sabitler.add(ad)

    def sabit_denetle_kume(self, kume, ad, satir=0, sutun=0):
        if ad in kume:
            raise CalismaZamaniHatasi(
                f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                satir=satir, sutun=sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=_c.SABIT_IPUCU
            )

    def sabit_denetle(self, ad, satir=0, sutun=0):
        self.sabit_denetle_kume(self.sabitler, ad, satir=satir, sutun=sutun)

    def modul_kullan(self, hedef_str, satir=0, iceri_aktar=True, sutun=0):
        return _p_modul_kullan(
            hedef_str, self.modul_sozluk, satir=satir, sutun=sutun,
            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
            guvenli_mod=self.guvenli_mod, bitis_zamani=self.bitis_zamani,
            iceri_aktar=iceri_aktar,
            sabit_denetle=lambda ad: self.sabit_denetle(ad, satir, sutun),
            kovanlar=self.kovanlar,
            kovan_tablosu=self.kovan_tablosu,
            uyari_akisi=self.uyari_akisi,
            zaman_siniri=self.zaman_siniri,
        )

    def sozlesme_hatasi(self, mesaj="Sözleşme sağlanmadı.", satir=0, sutun=0):
        raise DogrulamaHatasi(
            mesaj if isinstance(mesaj, str) else _c.metne(mesaj), satir=satir, sutun=sutun,
            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
        )


def hazirla_bagimsiz_ortam(dosya_adi="<kod>", guvenli_mod=False, zaman_siniri=None):
    """Bağımsız Python olarak çalıştırılan çevrilmiş kod için ortam sözlüğü üretir."""
    cevirici = PythonCevirici(dosya_adi=dosya_adi, guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri)
    return cevirici.hazirla_ortam()



# ---------------------------------------------------------------------------
# Kapsam Analizcisi (Scope Analyzer)
# ---------------------------------------------------------------------------

class _Kapsam:
    """Kapsam hiyerarşisi düğümü."""
    def __init__(self, tur="MODUL", ebeveyn=None):
        self.tur = tur  # "MODUL", "ISLEV", "KALIP"
        self.ebeveyn = ebeveyn
        self.cocuklar = []
        self.acik_tanimlar = set()  # 'değişken x', 'sabit x', parametreler
        self.atamalar = set()       # 'x = ...', 'x += ...', döngü 'for x in ...'
        self.duz_atamalar = set()   # bileşik atama dışındakiler: ad dışarıda yoksa yerel değişken açarlar
        self.global_bildirilenler = set()
        self.nonlocal_bildirilenler = set()
        self.uyari_verilecekler = set()
        self.degisken_bildirimleri = set()  # yalnız 'değişken x' / 'sabit x'
        self.diger_tanimlar = set()         # işlev/kalıp adı, kullan takma adı
        self.islev_adlari = set()           # bu kapsamda tanımlanan işlevler
        self.yerel_sabitler = set()         # bu kapsamda 'sabit' olarak bildirilen adlar
        self.sabit_kume_adi = None          # işlev/metot yerel sabit kümesi Python adı (_p_sab_N)
        self.hedef_kapsamlar = {}           # düz atama/döngü ad -> atamanın hedeflediği üst _Kapsam
        self.ic_yazilanlar = set()          # iç işlevlerin bu kapsamı hedefleyerek yazdığı adlar
        self.golge = {}                     # gölgeleyen yerel ad -> Python adı (_pg_N_x); bkz. _golge_analizi
        self.golge_kuresel = set()          # bildirimden önce dıştakine yazılabilen gölge adlar ('global')
        self.golge_ust = {}                 # iç işlevin yazdığı ad -> dıştaki işlevlerin gölgeleri, içten dışa ('nonlocal')
        self.golge_zincirler = {}           # koşullu yazılan ad -> ([(kapsam, gad), ...], taban_kapsam)
        self.parametreler = set()           # işlevin kendi parametreleri (girişte kesin bağlı)
        self.kimlik = 0                     # işlev kapsamının benzersiz numarası
        if ebeveyn is not None:
            ebeveyn.cocuklar.append(self)


def _ust_duzey_adlari(deyimler, kovan_adlari):
    """Üst düzey deyimlerin bağladığı adlar: {ad: kesin mi}. Koşul, döngü, seçim ve dene bloklarındaki bağlama
    gerçekleşmeyebilir (kesin değil). 'yakala' ve 'süresince' değişkenleri kendi bloğundadır, dışarı ad vermez."""
    adlar = {}
    yigin = [(d, True, frozenset()) for d in deyimler]
    while yigin:
        d, kesin, yakalar = yigin.pop()  # yakalar: içinde bulunulan yakala ve süresince bloklarının değişkenleri
        gelen, bloklar = {}, ()
        if isinstance(d, (DegiskenTanimDugumu, IslevTanimDugumu, KalipTanimDugumu)):
            gelen = {d.ad: True}
        elif isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                gelen = {d.hedef.ad: True}
        elif isinstance(d, CokluAtamaDugumu):
            yigin.extend((s, kesin, yakalar) for s in coklu_atama_acilimi(d))
        elif isinstance(d, KullanDugumu):
            gelen = {d.takma_ad: True} if d.takma_ad else kovan_adlari(d)
        elif isinstance(d, (IcinDugumu, HerDugumu)):
            gelen = {d.degisken_adi: False, getattr(d, "degisken_adi2", None): False}
            bloklar = (d.govde,)
        elif isinstance(d, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
            bloklar = (d.govde,)
        elif isinstance(d, EgerDugumu):
            bloklar = (d.govde, *(g for _k, g in d.degilse_egerler), d.degilse_govde)
        elif isinstance(d, SecimDugumu):
            bloklar = (*(g for _v, g in d.durumlar), d.varsayilan)
        elif isinstance(d, DeneDugumu):
            bloklar = (d.dene_govde,)
            yigin.extend((a, False, yakalar | {d.hata_degiskeni}) for a in d.yakala_govde)
        elif isinstance(d, SuresinceDugumu):
            yigin.extend((a, kesin, yakalar | {d.ad}) for a in d.govde)
        for ad, k in gelen.items():
            if ad and ad not in yakalar:
                adlar[ad] = adlar.get(ad, False) or (kesin and k)
        for govde in bloklar:
            yigin.extend((a, False, yakalar) for a in govde or ())
    return adlar


class _Kovan:
    """Programın baktığı bir kovan dosyası. Kayıtları (gerçek yol -> _Kovan) ana program ve bütün kovanları paylaşır
    (PythonCevirici.kovanlar)."""
    __slots__ = ("metin", "agac", "adlar", "kullandiklari", "ceviri", "tamam")

    def __init__(self, metin, agac):
        self.metin = metin
        self.agac = agac         # (işlenmiş kaynak, AST)
        self.adlar = {}          # takma adsız 'kullan'ın programa getireceği adlar: {ad: kesin mi}
        self.kullandiklari = {}  # adlarına bakılan 'kullan' hedefi -> dosyası (bulunamadıysa None)
        self.ceviri = None       # (çevirici, kod nesnesi); ilk yüklenişte kurulur
        self.tamam = False       # adlar geçişli olarak toplandı mı (dairesel geri dönüşte False)


_KOVAN_KILIDI = threading.Lock()  # arılar aynı kovanı aynı anda çevirebilir


def _kovan_metni(yol):
    """Dosyanın metni; okunamıyorsa None (hatayı 'kullan' çalışırken verir)."""
    try:
        with open(yol, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def _kovan_kaydi(yol, metin, kovanlar):
    """Dosyanın kaydı; ilk kez bakılıyorsa ya da metni değiştiyse ayrıştırıp yenisini kurar."""
    gy = os.path.realpath(yol)
    kayit = kovanlar.get(gy)
    if kayit is None or kayit.metin != metin:
        if kayit is not None:
            kovanlar.clear()
        # Önce dosyanın kendi üst düzey adları yazılır: dairesel takma adsız 'kullan' bu adları belirsiz olarak görür
        agac = _ayristir(metin, yol)
        kayit = kovanlar[gy] = _Kovan(metin, agac)
        kayit.adlar.update(_ust_duzey_adlari(agac[1].deyimler, lambda _d: {}))
        kayit.adlar[os.path.splitext(os.path.basename(yol))[0]] = True
        kayit.adlar.update(_ust_duzey_adlari(agac[1].deyimler, lambda d: _kovan_adlari(d.hedef, yol, kovanlar)))
        kayit.tamam = True
    return kayit


def _kovan_adlari(hedef, dosya_adi, kovanlar):
    """dosya_adi'ndaki takma adsız 'kullan'ın programa getireceği adlar: {ad: kesin mi} (dosyanın üst düzey adları ve
    kovanın kısa adı; yorumlayici._modul_yukle). Bulunamayan, okunamayan ya da ayrıştırılamayan dosyanın adları bilinmez:
    hatayı 'kullan' çalışırken verir. kovanlar None ise dosyalara bakılmaz (güvenli mod)."""
    if not isinstance(hedef, MetinDugumu):
        return {}
    hedef_str = hedef.deger.strip()
    if hedef_str in ("cizim", "çizim"):
        return {"cizim": True, "çizim": True}  # çizim işlevleri 'kullan' olmadan da yerleşik addır
    if kovanlar is None:
        return {}
    yol = modul_yolu_coz(hedef_str, dosya_adi)
    gy_cagiran = os.path.realpath(dosya_adi) if dosya_adi and os.path.exists(dosya_adi) else None
    gy_hedef = os.path.realpath(yol) if yol else None
    if gy_cagiran in kovanlar:
        kovanlar[gy_cagiran].kullandiklari[hedef_str] = gy_hedef
    if gy_hedef is not None and gy_hedef in kovanlar and not kovanlar[gy_hedef].tamam:
        # Dairesel 'kullan': dosya henüz tamamlanmadığından adları belirsiz (kesin=False) sayılır
        return {ad: False for ad in kovanlar[gy_hedef].adlar}
    metin = None if yol is None else _kovan_metni(yol)
    if metin is None:
        return {}
    try:
        return _kovan_kaydi(yol, metin, kovanlar).adlar
    except (PetekHatasi, RecursionError):
        return {}


def _kovan_guncel_mi(yol, kovanlar):
    """Çevrilmiş kovanın doğrudan ya da dolaylı olarak adlarını aldığı dosyalar çevrildiği andaki gibi mi?"""
    gy = os.path.realpath(yol)
    if gy not in kovanlar:
        return False
    yigin, bakilan = [gy], {gy}
    while yigin:
        bakan = yigin.pop()
        for hedef, alt in kovanlar[bakan].kullandiklari.items():
            coz = modul_yolu_coz(hedef, bakan)
            coz_gy = os.path.realpath(coz) if coz else None
            if coz_gy != alt:
                return False
            if alt is not None and alt not in bakilan:
                if alt not in kovanlar or _kovan_metni(alt) != kovanlar[alt].metin:
                    return False
                bakilan.add(alt)
                yigin.append(alt)
    return True


def _kovan_cevirisi(yol, metin, kovanlar, uyari_akisi=None):
    """Yüklenen kovanın (çevirici, kod nesnesi) ikilisi."""
    gy = os.path.realpath(yol)
    kayit = kovanlar.get(gy)
    if kayit is not None and kayit.ceviri is not None and not _kovan_guncel_mi(yol, kovanlar):
        kovanlar.clear()
    kayit = _kovan_kaydi(yol, metin, kovanlar)
    if kayit.ceviri is None:
        cevirici = PythonCevirici(dosya_adi=yol, kaynak_kod=metin, uyari_akisi=uyari_akisi, kovanlar=kovanlar)
        kod = _programi_derle(cevirici, *kayit.agac)
        cevirici.satirlar = cevirici.kapsam_analizcisi = cevirici.mevcut_kapsam = None  # yalnız çeviri sürerken gerekir
        kayit.ceviri = cevirici, kod
    else:
        _c.bos_aralik_taramasi(kayit.agac[1], dosya_adi=yol, uyari_akisi=uyari_akisi)
    return kayit.ceviri


class _KapsamAnalizcisi:
    """AST'yi tarayarak fonksiyon içi atamaların global/nonlocal durumlarını belirler."""
    def __init__(self, kovan_adlari=None):
        self.kovan_adlari = kovan_adlari or (lambda d: {})  # takma adsız KullanDugumu -> {ad: kesin mi}
        self.kullan_adlari = set()    # takma adsız 'kullan' ile üst düzeye gelebilecek adlar
        self.uye_adlari = set()       # kalıpların alan ve metot adları
        # İşlev çalışırken üst düzeyde var olduğu kesin olmayan adlar (işlevin çağrıldığı satırdan sonra ya da koşullu
        # atanan değişken, dene içindeki 'kullan' ...): işlevdeki atamanın hedefi çalışma anında belli olur (bkz.
        # _UstDuzeyGezici, _golge_analizi)
        self.belirsiz_adlar = set()
        self.kok_kapsam = _Kapsam("MODUL")
        self.mevcut = self.kok_kapsam
        self.islev_kapsamlari = {}  # IslevTanimDugumu -> _Kapsam
        self._kapsam_sayaci = 0
        self.sabit_adlar = set()    # Programda 'sabit' olarak bildirilen adlar
        # Gölge analizi sonuçları (id(düğüm) ile): (gölge Python adı, koşullu mu, dıştaki Python adı)
        self.golge_okumalar = {}    # id(DegiskenDugumu | NitelikErisimDugumu) -> adı okuyan Python ifadesi
        self.ortaklik_kok_okumalar = {}  # id(IslevCagrisiDugumu) -> ortaklık kökünü okuyan Python ifadesi
        self.golge_yazmalar = {}    # id(atama/döngü düğümü) -> {ad: (_pg_x, koşullu)}
        self.golge_bildirimler = {} # id(DegiskenTanimDugumu) -> _pg_x
        self.golge_ret = None       # (satır, sütun, ileti[, ipucu]): --hızlı'da desteklenmeyen kullanım
        # 'yakala h' ve 'süresince k' değişkenleri bloğa yereldir (bkz. _YakalaGezici): blokta ayrı bir Python adına eşlenir
        self.yakala_adlari = {}     # id(DeneDugumu | SuresinceDugumu) -> değişkenin Python adı (_pyk1_h)
        self.kisa_sarma = {}        # id(KisaIslevDugumu) -> döngüdeki bloktan değeriyle yakaladığı değişkenlerin Python adları
        self.yakala_yazmalar = {}   # id(AtamaDugumu) -> o Python adı (blokta blok değişkenine atama)
        self._yakala_aktif = frozenset()  # analiz sırasında: içinde bulunulan bu blokların değişkenleri

    def analiz_et(self, ast):
        self._ziyaret(ast)
        kok = self.kok_kapsam
        ust_adlar = kok.acik_tanimlar | kok.atamalar | self.kullan_adlari
        kesin = _UstDuzeyGezici(self, ust_adlar).yuru(ast.deyimler if isinstance(ast, ProgramDugumu) else [ast])
        self.belirsiz_adlar = ust_adlar - kesin
        kok.acik_tanimlar |= self.kullan_adlari & kesin
        sayac = 0
        for kapsam in self.islev_kapsamlari.values():
            if kapsam.yerel_sabitler:
                sayac += 1
                kapsam.sabit_kume_adi = f"_p_sab_{sayac}"
            self._cozumle(kapsam)
        self._golge_analizi()
        _YakalaGezici(self).blok(ast.deyimler if isinstance(ast, ProgramDugumu) else [ast], {}, frozenset())

    def _ziyaret(self, dugum):
        if dugum is None:
            return

        if isinstance(dugum, ProgramDugumu):
            for d in dugum.deyimler:
                self._ziyaret(d)

        elif isinstance(dugum, DegiskenTanimDugumu):
            self.mevcut.acik_tanimlar.add(dugum.ad)
            self.mevcut.degisken_bildirimleri.add(dugum.ad)
            if dugum.sabit:
                self.sabit_adlar.add(dugum.ad)
                self.mevcut.yerel_sabitler.add(dugum.ad)
            self._ziyaret(dugum.deger)

        elif isinstance(dugum, AtamaDugumu):
            if isinstance(dugum.hedef, DegiskenDugumu):
                if dugum.hedef.ad not in self._yakala_aktif:
                    self.mevcut.atamalar.add(dugum.hedef.ad)
                    if dugum.islec == "=":
                        self.mevcut.duz_atamalar.add(dugum.hedef.ad)
            else:
                self._ziyaret(dugum.hedef)
            self._ziyaret(dugum.deger)

        elif isinstance(dugum, (IcinDugumu, HerDugumu)):
            for ad in (getattr(dugum, "degisken_adi", None), getattr(dugum, "degisken_adi2", None)):
                if ad:
                    self.mevcut.atamalar.add(ad)
                    self.mevcut.duz_atamalar.add(ad)

            for alt in (getattr(dugum, "baslangic", None), getattr(dugum, "bitis", None),
                        getattr(dugum, "adim", None), getattr(dugum, "dizi_ifadesi", None)):
                if alt:
                    self._ziyaret(alt)
            for d in getattr(dugum, "govde", []):
                self._ziyaret(d)

        elif isinstance(dugum, IslevTanimDugumu):
            # Fonksiyon adı mevcut kapsamda tanımlanır; varsayılan ifadeler çevre kapsamda çözülür
            self.mevcut.acik_tanimlar.add(dugum.ad)
            self.mevcut.diger_tanimlar.add(dugum.ad)
            self.mevcut.islev_adlari.add(dugum.ad)
            for v in dugum.varsayilanlar.values():
                if isinstance(v, Dugum):
                    self._ziyaret(v)

            self._kapsam_sayaci += 1
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            yeni.kimlik = self._kapsam_sayaci
            for p in dugum.parametreler:
                yeni.acik_tanimlar.add(p)
                yeni.parametreler.add(p)
            self.islev_kapsamlari[dugum] = yeni

            eski, eski_yakala = self.mevcut, self._yakala_aktif
            self.mevcut, self._yakala_aktif = yeni, frozenset()
            for d in dugum.govde:
                self._ziyaret(d)
            self.mevcut, self._yakala_aktif = eski, eski_yakala

        elif isinstance(dugum, KisaIslevDugumu):
            for v in getattr(dugum, "varsayilanlar", {}).values():
                if isinstance(v, Dugum):
                    self._ziyaret(v)
            self._kapsam_sayaci += 1
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            yeni.kimlik = self._kapsam_sayaci
            for p in dugum.parametreler:
                yeni.acik_tanimlar.add(p)
                yeni.parametreler.add(p)
            self.islev_kapsamlari[dugum] = yeni

            eski = self.mevcut
            self.mevcut = yeni
            self._ziyaret(dugum.govde)
            self.mevcut = eski

        elif isinstance(dugum, KalipTanimDugumu):
            self.mevcut.acik_tanimlar.add(dugum.ad)
            self.mevcut.diger_tanimlar.add(dugum.ad)
            self.uye_adlari.update(kalip_alan_adlari(dugum), (m.ad for m in dugum.metotlar))
            for a in dugum.alanlar:
                if isinstance(a, (DegiskenTanimDugumu, AtamaDugumu)):
                    self._ziyaret(a.deger)
                else:
                    self._ziyaret(a)
            for m in dugum.metotlar:
                self._ziyaret(m)

        elif isinstance(dugum, EgerDugumu):
            self._ziyaret(dugum.kosul)
            for d in dugum.govde:
                self._ziyaret(d)
            for k, g in dugum.degilse_egerler:
                self._ziyaret(k)
                for d in g:
                    self._ziyaret(d)
            for d in dugum.degilse_govde:
                self._ziyaret(d)

        elif isinstance(dugum, (IkenDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu)):
            kosul = getattr(dugum, "kosul", None) or getattr(dugum, "adet", None)
            if kosul:
                self._ziyaret(kosul)
            for d in dugum.govde:
                self._ziyaret(d)

        elif isinstance(dugum, SecimDugumu):
            self._ziyaret(dugum.hedef)
            for dur_dugumu, govde in dugum.durumlar:
                self._ziyaret(dur_dugumu)
                for d in govde:
                    self._ziyaret(d)
            for d in dugum.varsayilan:
                self._ziyaret(d)

        elif isinstance(dugum, SecimIfadesiDugumu):
            self._ziyaret(dugum.hedef)
            for desen, deger in dugum.durumlar:
                self._ziyaret(desen)
                self._ziyaret(deger)
            self._ziyaret(dugum.varsayilan)

        elif isinstance(dugum, AralikDeseniDugumu):
            self._ziyaret(dugum.baslangic)
            self._ziyaret(dugum.bitis)

        elif isinstance(dugum, CokluDesenDugumu):
            for desen in dugum.desenler:
                self._ziyaret(desen)

        elif isinstance(dugum, CokluAtamaDugumu):
            for deger in dugum.degerler:
                self._ziyaret(deger)
            for s in coklu_atama_acilimi(dugum):
                self._ziyaret(s)

        elif isinstance(dugum, DeneDugumu):
            for d in dugum.dene_govde:
                self._ziyaret(d)
            self._yerel_adli_blok(dugum.hata_degiskeni, dugum.yakala_govde)

        elif isinstance(dugum, SuresinceDugumu):
            self._ziyaret(dugum.kaynak)
            self._yerel_adli_blok(dugum.ad, dugum.govde)

        elif isinstance(dugum, IfadeDeyimiDugumu):
            self._ziyaret(dugum.ifade)
        elif isinstance(dugum, DondurDugumu):
            self._ziyaret(dugum.deger)
        elif isinstance(dugum, HataDondurDugumu):
            self._ziyaret(dugum.deger)
        elif isinstance(dugum, SozlesmeDugumu):
            self._ziyaret(dugum.kosul)
            if dugum.mesaj is not None:
                self._ziyaret(dugum.mesaj)
        elif isinstance(dugum, IkiTerimliIslemDugumu):
            self._ziyaret(dugum.sol)
            self._ziyaret(dugum.sag)
        elif isinstance(dugum, TekTerimliIslemDugumu):
            self._ziyaret(dugum.ifade)
        elif isinstance(dugum, IslevCagrisiDugumu):
            self._ziyaret(dugum.hedef)
            for a in dugum.argumanlar:
                self._ziyaret(a)
        elif isinstance(dugum, EngelliCagriDugumu):
            self._ziyaret(dugum.kosul)
            self._ziyaret(dugum.cagri)
        elif isinstance(dugum, AkisCagriDugumu):
            self._ziyaret(dugum.cagri)
        elif isinstance(dugum, ZincirCagriDugumu):
            self._ziyaret(dugum.cagri)
            self._ziyaret(dugum.isleyici)
        elif isinstance(dugum, AdliArgumanDugumu):
            self._ziyaret(dugum.deger)
        elif isinstance(dugum, IndeksErisimDugumu):
            self._ziyaret(dugum.hedef)
            self._ziyaret(dugum.indeks)
        elif isinstance(dugum, DilimDugumu):
            self._ziyaret(dugum.hedef)
            if dugum.baslangic: self._ziyaret(dugum.baslangic)
            if dugum.bitis: self._ziyaret(dugum.bitis)
            if dugum.adim: self._ziyaret(dugum.adim)
        elif isinstance(dugum, NitelikErisimDugumu):
            self._ziyaret(dugum.hedef)
        elif isinstance(dugum, IcindeDugumu):
            self._ziyaret(dugum.eleman)
            self._ziyaret(dugum.koleksiyon)
        elif isinstance(dugum, BicimliMetinDugumu):
            for p in dugum.parcalar:
                if isinstance(p, Dugum):
                    self._ziyaret(p)
        elif isinstance(dugum, ListeDugumu):
            for e in dugum.elemanlar:
                self._ziyaret(e)
        elif isinstance(dugum, ListeUreticiDugumu):
            self._ziyaret(dugum.koleksiyon)
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            yeni.acik_tanimlar.update(dugum.degiskenler)
            eski = self.mevcut
            self.mevcut = yeni
            if dugum.kosul is not None:
                self._ziyaret(dugum.kosul)
            self._ziyaret(dugum.ifade)
            self.mevcut = eski
        elif isinstance(dugum, SozlukUreticiDugumu):
            self._ziyaret(dugum.koleksiyon)
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            yeni.acik_tanimlar.update(dugum.degiskenler)
            eski = self.mevcut
            self.mevcut = yeni
            if dugum.kosul is not None:
                self._ziyaret(dugum.kosul)
            self._ziyaret(dugum.anahtar)
            self._ziyaret(dugum.deger)
            self.mevcut = eski
        elif isinstance(dugum, YoksaDugumu):
            self._ziyaret(dugum.sol)
            self._ziyaret(dugum.sag)
        elif isinstance(dugum, OlmazsaDugumu):
            self._ziyaret(dugum.sol)
            if dugum.kip == "yakala":
                yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
                yeni.acik_tanimlar.add(dugum.hata_adi)
                eski = self.mevcut
                self.mevcut = yeni
                self._ziyaret(dugum.sag)
                self.mevcut = eski
            elif dugum.sag is not None:
                self._ziyaret(dugum.sag)
        elif isinstance(dugum, KosulIfadesiDugumu):
            for k_d, v_d in dugum.dallar:
                self._ziyaret(k_d)
                self._ziyaret(v_d)
            self._ziyaret(dugum.varsayilan)
        elif isinstance(dugum, SozlukDugumu):
            for k, v in dugum.ciftler:
                self._ziyaret(k)
                self._ziyaret(v)
        elif isinstance(dugum, KumeDugumu):
            for e in dugum.elemanlar:
                self._ziyaret(e)
        elif isinstance(dugum, AriGorevDugumu):
            self._ziyaret(dugum.cagri)
        elif isinstance(dugum, KullanDugumu):
            self._ziyaret(dugum.hedef)
            if getattr(dugum, "takma_ad", None):
                self.mevcut.acik_tanimlar.add(dugum.takma_ad)
                self.mevcut.diger_tanimlar.add(dugum.takma_ad)
            elif self.mevcut is self.kok_kapsam:
                self.kullan_adlari.update(self.kovan_adlari(dugum))

    def _yerel_adli_blok(self, ad, deyimler):
        """'yakala h' ve 'süresince k' bloğu: değişkeni bloğa yereldir (yorumlayici.YakalaOrtami), ona bloktaki atamalar bu
        kapsamın ataması sayılmaz (global/nonlocal bildirimi ve kapsam uyarısı doğurmaz); çeviride ayrı ada eşlenir."""
        eski = self._yakala_aktif
        if ad:
            self._yakala_aktif = eski | {ad}
        for d in deyimler:
            self._ziyaret(d)
        self._yakala_aktif = eski

    def _cozumle(self, kapsam):
        """Kapsamdaki atamaları inceleyerek global/nonlocal bağlamlarını kurar. Üst düzeyde o anda olmayabilecek ada
        (belirsiz_adlar) düz atamanın hedefi burada değil çalışma anında belli olur (bkz. _golge_analizi)."""
        if kapsam.tur == "ISLEV":
            for ad in kapsam.atamalar:
                if ad in kapsam.acik_tanimlar:
                    continue  # yerel açık tanım

                # Üst kapsamlarda var mı?
                ust = kapsam.ebeveyn
                hedef_ust = None
                while ust is not None:
                    if ust.tur == "MODUL" and ad in self.belirsiz_adlar and (ad in kapsam.duz_atamalar or ad in _YERLESIK_ADLAR):
                        break
                    if ad in ust.acik_tanimlar:
                        hedef_ust = ust
                        break
                    elif ad in ust.atamalar:
                        hedef_ust = ust
                        if ust.tur == "MODUL":
                            break
                    ust = ust.ebeveyn

                if hedef_ust is not None:
                    kapsam.uyari_verilecekler.add(ad)
                    kapsam.hedef_kapsamlar[ad] = hedef_ust
                    hedef_ust.ic_yazilanlar.add(ad)
                    if hedef_ust.tur == "MODUL":
                        kapsam.global_bildirilenler.add(ad)
                    else:
                        kapsam.nonlocal_bildirilenler.add(ad)

    def _dista_tanimli_mi(self, kapsam, ad, yalniz_islevler=False):
        ust = kapsam.ebeveyn
        while ust is not None and not (yalniz_islevler and ust is self.kok_kapsam):
            if ad in ust.acik_tanimlar or ad in ust.atamalar:
                return True
            ust = ust.ebeveyn
        return ad in self.belirsiz_adlar and not yalniz_islevler

    def _golge_zinciri(self, kapsam, ad):
        """kapsam içinden 'ad' için görünen gölge zinciri ve taban kapsamı: ([(k, gad), ...], taban).
        Zincir boşsa kapsam 'ad' için normal Python bağlamını kullanır."""
        if ad in kapsam.parametreler or ad in ("bu", "kendisi"):
            return [], None
        if ad not in kapsam.golge and (ad in kapsam.acik_tanimlar or (ad in kapsam.atamalar and ad not in kapsam.hedef_kapsamlar)):
            return [], None
        zincir = []
        u = kapsam
        while u is not None and u.tur != "MODUL":
            if ad in u.parametreler:
                return (zincir, u) if zincir else ([], None)
            if ad in u.golge:
                zincir.append((u, u.golge[ad]))
            elif u is not kapsam and (ad in u.acik_tanimlar or (ad in u.atamalar and ad not in u.hedef_kapsamlar)):
                return (zincir, u) if zincir else ([], None)
            u = u.ebeveyn
        return (zincir, self.kok_kapsam) if zincir else ([], None)

    def _golge_analizi(self):
        """'değişken x' ile dıştaki (küresel, üst işlev ya da yerleşik) x'i gölgeleyen işlevde, yerel kesin
        bildirilmeden önceki kullanımlar. Yorumlayıcıda yerel bildirilene dek x en yakın bağlı dış kapsamı gösterir:
        okuma onu okur, düz atama ve döngü ona yazar (hiçbir yerde yoksa yerel oluşur). Python'da ise x bütün
        işlevde yerel olurdu (okuma 'tanımlanmamış' hatası, yazma sessizce yerele ya da yanlış dış kapsama).
        Böyle adlar her kapsama özel bir yerelle (_pg_N_x, başta _p_YOK) çevrilir; çok düzeyli iç içe işlevlerde
        (3+ düzey, döngü, koşullu bildirim, +=, okuma) bağlı olan en içteki gölge, hiçbiri bağlı değilse dıştaki
        parametre ya da küresel ad kullanılır. Bütün kullanımları bildirimden sonra gelen adların çevirisi değişmez."""
        islevler = [(d, k) for d, k in self.islev_kapsamlari.items() if isinstance(d, IslevTanimDugumu)]
        golgeli = set()  # (kapsam, ad): kendi gölge yuvası (_pg_N_ad) gereken kapsamlar

        # Aşama 1a: kendi yerelini bildirmeden önce (doğrudan ya da iç işlevde) kullanan kapsamlar
        for dugum, kapsam in islevler:
            bildirilen = (kapsam.degisken_bildirimleri | kapsam.islev_adlari | kapsam.diger_tanimlar) \
                - kapsam.parametreler - {"bu", "kendisi"}
            adaylar = {ad for ad in bildirilen if ad in _YERLESIK_ADLAR or self._dista_tanimli_mi(kapsam, ad)}
            distakiler = kapsam.atamalar - kapsam.acik_tanimlar - kapsam.hedef_kapsamlar.keys()
            adaylar |= distakiler & self.belirsiz_adlar
            yerlesikler = (distakiler & _YERLESIK_ADLAR) - adaylar
            yereller = ((kapsam.ic_yazilanlar - _YERLESIK_ADLAR) | yerlesikler) - adaylar \
                - kapsam.parametreler - {"bu", "kendisi"}
            if not adaylar and not yereller:
                continue
            gezici = _GolgeGezici(self, adaylar | yereller, yereller)
            gezici.blok(dugum.govde, frozenset(), frozenset(), ())
            for _d, ad, kosullu, _ic in gezici.okumalar:
                if kosullu and (ad in adaylar or ad in yerlesikler):
                    golgeli.add((kapsam, ad))
            for d, ad, kosullu, ic in gezici.yazmalar:
                if ad in yereller:
                    kosullu = kosullu and bool(ic) and (getattr(d, "islec", "=") == "=" or ad in yerlesikler)
                if kosullu:
                    golgeli.add((kapsam, ad))

        if not golgeli:
            return

        # Aşama 1b: sabit noktalı yayılım — üstte aynı adı yerel bağlayan kapsamlar (parametre hariç) ve
        # gölgeli üst kapsamdan düşüp kendi yerelini açabilecek alt kapsamlar da gölge yuvası alır
        degisti = True
        while degisti:
            degisti = False
            for k, ad in list(golgeli):
                u = k.ebeveyn
                while u is not None and u.tur != "MODUL":
                    if ad in u.parametreler:
                        break
                    if ad in u.acik_tanimlar or (ad in u.atamalar and ad not in u.hedef_kapsamlar):
                        if (u, ad) not in golgeli:
                            golgeli.add((u, ad))
                            degisti = True
                    u = u.ebeveyn
            for _dugum, k in islevler:
                for ad in k.atamalar:
                    if (k, ad) in golgeli or ad in k.parametreler or ad in ("bu", "kendisi"):
                        continue
                    if ad in k.acik_tanimlar:
                        continue
                    if ad not in k.duz_atamalar and ad not in _YERLESIK_ADLAR:
                        continue
                    u = k.ebeveyn
                    ust_golge = False
                    param_var = False
                    while u is not None and u.tur != "MODUL":
                        if ad in u.parametreler:
                            param_var = True
                            break
                        if (u, ad) in golgeli:
                            ust_golge = True
                        elif ad in u.acik_tanimlar or (ad in u.atamalar and ad not in u.hedef_kapsamlar):
                            break
                        u = u.ebeveyn
                    if ust_golge and not param_var:
                        golgeli.add((k, ad))
                        degisti = True

        # Aşama 2: gölge yuvalarını ata ve her işlevin yalnız kendi gövdesindeki okuma/yazma/bildirimleri eşle
        for k, ad in golgeli:
            k.golge[ad] = f"_pg_{k.kimlik}_{guvenli_ad(ad)}"
            k.global_bildirilenler.discard(ad)
            k.nonlocal_bildirilenler.discard(ad)
            k.uyari_verilecekler.discard(ad)

        tum_golge_adlar = {ad for _, ad in golgeli}
        for dugum, kapsam in islevler:
            izlenen = {}
            for ad in tum_golge_adlar:
                zincir, taban = self._golge_zinciri(kapsam, ad)
                if zincir:
                    izlenen[ad] = (zincir, taban)
            if not izlenen:
                continue
            gezici = _GolgeGezici(self, set(izlenen), yalniz_kendi=True)
            gezici.blok(dugum.govde, frozenset(), frozenset(), ())

            for d, ad, kosullu, _ic in gezici.okumalar:
                zincir, _taban = izlenen[ad]
                if ad in kapsam.golge and not kosullu:
                    ifade = kapsam.golge[ad]
                else:
                    ifade = _ilk_bagli([gad for _, gad in zincir], guvenli_ad(ad))
                if isinstance(d, tuple) and len(d) == 2 and d[1] == "ortaklik_kok":
                    self.ortaklik_kok_okumalar[id(d[0])] = ifade
                else:
                    self.golge_okumalar[id(d)] = ifade

            for d, ad, kosullu, _ic in gezici.yazmalar:
                zincir, taban = izlenen[ad]
                kapsam.global_bildirilenler.discard(ad)
                kapsam.nonlocal_bildirilenler.discard(ad)
                kapsam.uyari_verilecekler.discard(ad)
                dinamik = kosullu or ad not in kapsam.golge
                if not dinamik:
                    self.golge_yazmalar.setdefault(id(d), {})[ad] = (kapsam.golge[ad], False)
                else:
                    self.golge_yazmalar.setdefault(id(d), {})[ad] = (zincir[0][1], True)
                    kapsam.golge_zincirler[ad] = (zincir, taban)
                    ust_adlar = [gad for u, gad in zincir if u is not kapsam]
                    if taban is not self.kok_kapsam:
                        ust_adlar.append(guvenli_ad(ad))
                    else:
                        kapsam.golge_kuresel.add(ad)
                    if ust_adlar:
                        kapsam.golge_ust[ad] = ust_adlar

            for d in gezici.bildirimler:
                ad = d.takma_ad if isinstance(d, KullanDugumu) else d.ad
                if ad in kapsam.golge:
                    self.golge_bildirimler[id(d)] = kapsam.golge[ad]


def _ilk_bagli(golgeler, distaki):
    """Gölge adların (içten dışa) ilk bağlı olanını, hiçbiri bağlı değilse dıştaki adı okuyan Python ifadesi."""
    for gad in reversed(golgeler):
        distaki = f"({gad} if {gad} is not _p_YOK else {distaki})"
    return distaki


class _GolgeGezici:
    """Bir işlev gövdesinde aday adların kullanımlarını, o noktada yerelin kesin bildirilmiş olup olmadığıyla
    toplar (A kümesi: dallarda kesişim; döngü gövdesindeki bildirimler döngüden sonraya taşınmaz). İç içe
    işlev ve kısa işlev gövdeleri oluşturuldukları noktadaki A ile değerlendirilir (yerel bildirimi geri
    alınamaz; sonradan çağrılsalar da en az o kadarı bildirilmiştir). Erişilemeyen deyimler de gezilir:
    çeviride hepsi yazılır ve adın her kullanımı aynı Python adına eşlenmelidir. ic: gezilen iç işlevlerin
    kapsamları, içten dışa (incelenen işlevin kendi deyimlerinde boş). yereller: dışarıda olmayan adaylar; işlevin
    kendi ataması bunları bildirim gibi oluşturur."""

    def __init__(self, analizci, adaylar, yereller=frozenset(), yalniz_kendi=False):
        self.analizci = analizci
        self.adaylar = adaylar
        self.yereller = yereller
        self.yalniz_kendi = yalniz_kendi
        self.okumalar = []     # (DegiskenDugumu, ad, koşullu, ic)
        self.yazmalar = []     # (AtamaDugumu | IcinDugumu | HerDugumu, ad, koşullu, ic)
        self.bildirimler = []  # DegiskenTanimDugumu | IslevTanimDugumu | KalipTanimDugumu | KullanDugumu

    @staticmethod
    def _kesisim(dallar):
        canli = [a for a in dallar if a is not None]
        if not canli:
            return None
        sonuc = canli[0]
        for a in canli[1:]:
            sonuc = sonuc & a
        return sonuc

    def _aday(self, ad, bagli):
        return ad in self.adaylar and ad not in bagli

    def blok(self, deyimler, A, bagli, ic):
        """Bloktan sonraki A; blok kesin sonlanıyorsa (döndür/kır/devam) None."""
        sonuc = A
        for d in deyimler or ():
            sonra = self.deyim(d, A, bagli, ic)
            if sonra is None:
                sonuc = None
            else:
                A = sonra
                if sonuc is not None:
                    sonuc = A
        return sonuc

    def _yaz(self, d, ad, A, bagli, ic):
        """Atamadan sonraki A."""
        if not self._aday(ad, bagli):
            return A
        if not ic and ad in self.yereller and getattr(d, "islec", "=") == "=":
            A = A | {ad}
        self.yazmalar.append((d, ad, ad not in A, ic))
        return A

    def _ic_islev(self, d, A, bagli, ic):
        for v in (d.varsayilanlar or {}).values():
            self.ifade(v, A, bagli, ic)
        if self.yalniz_kendi:
            return
        k = self.analizci.islev_kapsamlari[d]
        ic_bagli = set(bagli) | set(d.parametreler) | {"bu", "kendisi"} | k.acik_tanimlar
        ic_bagli |= k.atamalar - k.global_bildirilenler - k.nonlocal_bildirilenler
        self.blok(d.govde, A, frozenset(ic_bagli), (k, *ic))

    def deyim(self, d, A, bagli, ic):
        if isinstance(d, CokluAtamaDugumu):
            for deger in d.degerler:
                self.ifade(deger, A, bagli, ic)
            for s in coklu_atama_acilimi(d):
                A = self.deyim(s, A, bagli, ic)
            return A
        if isinstance(d, DegiskenTanimDugumu):
            self.ifade(d.deger, A, bagli, ic)
            if not ic and self._aday(d.ad, bagli):
                self.bildirimler.append(d)
                return A | {d.ad}
            return A
        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                if d.islec != "=":
                    self.ifade(d.hedef, A, bagli, ic)
                self.ifade(d.deger, A, bagli, ic)
                return self._yaz(d, d.hedef.ad, A, bagli, ic)
            self.ifade(d.hedef, A, bagli, ic)
            self.ifade(d.deger, A, bagli, ic)
            return A
        if isinstance(d, EgerDugumu):
            self.ifade(d.kosul, A, bagli, ic)
            dallar = [self.blok(d.govde, A, bagli, ic)]
            for k, g in d.degilse_egerler:
                self.ifade(k, A, bagli, ic)
                dallar.append(self.blok(g, A, bagli, ic))
            dallar.append(self.blok(d.degilse_govde, A, bagli, ic) if d.degilse_govde else A)
            return self._kesisim(dallar)
        if isinstance(d, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu)):
            self.ifade(getattr(d, "kosul", None), A, bagli, ic)
            self.ifade(getattr(d, "adet", None), A, bagli, ic)
            self.blok(d.govde, A, bagli, ic)
            return A
        if isinstance(d, IcinDugumu):
            for x in (d.baslangic, d.bitis, d.adim):
                self.ifade(x, A, bagli, ic)
            self.blok(d.govde, self._yaz(d, d.degisken_adi, A, bagli, ic), bagli, ic)
            return A
        if isinstance(d, HerDugumu):
            self.ifade(d.dizi_ifadesi, A, bagli, ic)
            govde_A = A
            for ad in (d.degisken_adi, d.degisken_adi2):
                if ad:
                    govde_A = self._yaz(d, ad, govde_A, bagli, ic)
            self.blok(d.govde, govde_A, bagli, ic)
            return A
        if isinstance(d, SecimDugumu):
            self.ifade(d.hedef, A, bagli, ic)
            dallar = []
            for v, g in d.durumlar:
                self.ifade(v, A, bagli, ic)
                dallar.append(self.blok(g, A, bagli, ic))
            dallar.append(self.blok(d.varsayilan, A, bagli, ic) if d.varsayilan else A)
            return self._kesisim(dallar)
        if isinstance(d, (DondurDugumu, HataDondurDugumu)):
            self.ifade(d.deger, A, bagli, ic)
            return None
        if isinstance(d, (KirDugumu, DevamDugumu)):
            return None
        if isinstance(d, DeneDugumu):
            dene_sonu = self.blok(d.dene_govde, A, bagli, ic)
            # Hata değişkeni yakala bloğuna yereldir: blokta dıştaki aynı adı göstermez. Hata dene gövdesinin her
            # noktasında olabilir: yakala gövdesinin A'sı dene'den önceki
            yakala_bagli = bagli | {d.hata_degiskeni} if d.hata_degiskeni else bagli
            return self._kesisim([dene_sonu, self.blok(d.yakala_govde, A, yakala_bagli, ic)])
        if isinstance(d, SuresinceDugumu):
            self.ifade(d.kaynak, A, bagli, ic)
            return self.blok(d.govde, A, bagli | {d.ad}, ic)
        if isinstance(d, IslevTanimDugumu):
            if not ic and self._aday(d.ad, bagli):
                self.bildirimler.append(d)
                A = A | {d.ad}  # gövdesi tanımlandıktan sonra çalışır
            self._ic_islev(d, A, bagli, ic)
            return A
        if isinstance(d, KalipTanimDugumu):
            if not ic and self._aday(d.ad, bagli):
                self.bildirimler.append(d)
                A = A | {d.ad}
            for a in d.alanlar:
                self.ifade(getattr(a, "deger", None), A, bagli, ic)
            for m in d.metotlar:
                self._ic_islev(m, A, bagli, ic)
            return A
        if isinstance(d, KullanDugumu):
            self.ifade(d.hedef, A, bagli, ic)
            if not ic and getattr(d, "takma_ad", None) and self._aday(d.takma_ad, bagli):
                self.bildirimler.append(d)
                A = A | {d.takma_ad}
            return A
        # İfade deyimi, sözleşme, kullan, arı görevi ve öteki deyimlerin ifadeleri
        self.ifade(d, A, bagli, ic)
        return A

    def ifade(self, e, A, bagli, ic):
        if e is None:
            return
        if isinstance(e, (list, tuple)):
            for x in e:
                self.ifade(x, A, bagli, ic)
            return
        if not isinstance(e, Dugum):
            return
        if isinstance(e, DegiskenDugumu):
            if self._aday(e.ad, bagli):
                self.okumalar.append((e, e.ad, e.ad not in A, ic))
            return
        if isinstance(e, KisaIslevDugumu):
            for v in (getattr(e, "varsayilanlar", None) or {}).values():
                self.ifade(v, A, bagli, ic)
            self.ifade(e.govde, A, bagli | frozenset(e.parametreler), ic)
            return
        if isinstance(e, ListeUreticiDugumu):
            self.ifade(e.koleksiyon, A, bagli, ic)
            ic_bagli = bagli | set(e.degiskenler)
            self.ifade(e.kosul, A, ic_bagli, ic)
            self.ifade(e.ifade, A, ic_bagli, ic)
            return
        if isinstance(e, SozlukUreticiDugumu):
            self.ifade(e.koleksiyon, A, bagli, ic)
            ic_bagli = bagli | set(e.degiskenler)
            self.ifade(e.kosul, A, ic_bagli, ic)
            self.ifade(e.anahtar, A, ic_bagli, ic)
            self.ifade(e.deger, A, ic_bagli, ic)
            return
        if isinstance(e, OlmazsaDugumu):
            self.ifade(e.sol, A, bagli, ic)
            self.ifade(e.sag, A, bagli | {e.hata_adi} if (e.kip == "yakala" and e.hata_adi) else bagli, ic)
            return
        if isinstance(e, IslevCagrisiDugumu):
            self.ifade(e.hedef, A, bagli, ic)
            if isinstance(e.hedef, NitelikErisimDugumu):
                if self._aday(e.hedef.nitelik, bagli):
                    self.okumalar.append((e.hedef, e.hedef.nitelik, e.hedef.nitelik not in A, ic))
                kok = _c.ortaklik_koku(e.hedef.nitelik)
                if kok is not None and self._aday(kok, bagli):
                    self.okumalar.append(((e, "ortaklik_kok"), kok, kok not in A, ic))
            elif isinstance(e.hedef, DegiskenDugumu):
                kok = _c.ortaklik_koku(e.hedef.ad)
                if kok is not None and self._aday(kok, bagli):
                    self.okumalar.append(((e, "ortaklik_kok"), kok, kok not in A, ic))
            for a in e.argumanlar:
                self.ifade(a.deger if isinstance(a, AdliArgumanDugumu) else a, A, bagli, ic)
            return
        if isinstance(e, EngelliCagriDugumu):
            self.ifade(e.kosul, A, bagli, ic)
            self.ifade(e.cagri, A, bagli, ic)
            return
        if isinstance(e, AkisCagriDugumu):
            self.ifade(e.cagri, A, bagli, ic)
            return
        if isinstance(e, ZincirCagriDugumu):
            self.ifade(e.cagri, A, bagli, ic)
            self.ifade(e.isleyici, A, bagli, ic)
            return
        for alan in ("sol", "sag", "ifade", "hedef", "indeks", "eleman", "koleksiyon", "kosul", "varsayilan",
                     "deger", "baslangic", "bitis", "adim", "cagri", "mesaj", "elemanlar", "parcalar", "desenler"):
            self.ifade(getattr(e, alan, None), A, bagli, ic)
        for alan in ("dallar", "ciftler", "durumlar"):
            for k, v in getattr(e, alan, None) or ():
                self.ifade(k, A, bagli, ic)
                self.ifade(v, A, bagli, ic)


class _UstDuzeyGezici(_GolgeGezici):
    """Üst düzeyi çalışma sırasıyla yürür ve bu dosyanın işlevlerinin çalışabileceği her noktada (çağrılar ve dosyanın sonu:
    kovanın işlevlerini onu yükleyen program, sınav işlevlerini 'petek test' çağırır) kesin bağlı olan adları bulur.
    Yalnız bunlara işlev içinden atama derleme anında üst düzeye bağlanır; ötekilerin hedefi çalışma anında belli olur."""

    def __init__(self, analizci, ust_adlar):
        super().__init__(analizci, frozenset())
        self.bagli_adlar = ust_adlar | analizci.uye_adlari  # programda başka anlam kazanan yerleşik adları
        self.kesin = ust_adlar

    def yuru(self, deyimler):
        self._islev_calisabilir(self.blok(deyimler, frozenset(), frozenset(), ()))
        return self.kesin

    def _islev_calisabilir(self, A):
        if A is not None:
            self.kesin = self.kesin & A

    # Değeri yerleşik bir işlevin kendisi olamayan ifadeler
    _ISLEV_OLMAYANLAR = (SayiDugumu, MetinDugumu, BicimliMetinDugumu, MantikDugumu, BosDugumu, ListeDugumu, SozlukDugumu, KumeDugumu,
                         ListeUreticiDugumu, SozlukUreticiDugumu, IkiTerimliIslemDugumu, TekTerimliIslemDugumu, KisaIslevDugumu)

    def _yaz(self, d, ad, A, bagli, ic):
        """'say = say' gibi bir atamadan sonra ad hâlâ yerleşiktir (yorumlayici.Ortam.yerlesik_mi): kesin değişken sayılmaz."""
        if ad in _YERLESIK_ADLAR and not (isinstance(d, IcinDugumu) or isinstance(getattr(d, "deger", None), self._ISLEV_OLMAYANLAR)):
            return A
        return A | {ad}

    def deyim(self, d, A, bagli, ic):
        if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
            return A | {d.ad}  # gövde, varsayılan değerler ve alanlar çağrılınca çalışır
        sonra = super().deyim(d, A, bagli, ic)
        if isinstance(d, DegiskenTanimDugumu):
            return self._yaz(d, d.ad, A, bagli, ic)
        if isinstance(d, KullanDugumu):
            return A | ({d.takma_ad} if getattr(d, "takma_ad", None) else {ad for ad, kesin in self.analizci.kovan_adlari(d).items() if kesin})
        if isinstance(d, SuresinceDugumu):
            self._islev_calisabilir(sonra)  # blok biterken yıkıcı metot çağrılır
        return sonra

    def ifade(self, e, A, bagli, ic):
        if isinstance(e, KisaIslevDugumu):
            return  # gövdesi çağrılınca çalışır
        super().ifade(e, A, bagli, ic)
        hedef = e.isleyici if isinstance(e, ZincirCagriDugumu) else getattr(e, "hedef", None)
        if isinstance(e, AriGorevDugumu):
            self._islev_calisabilir(A)
        elif isinstance(e, (IslevCagrisiDugumu, ZincirCagriDugumu)):
            ad = getattr(hedef, "nitelik" if isinstance(hedef, NitelikErisimDugumu) else "ad", None)
            if ad not in _YERLESIK_ADLAR or ad in self.bagli_adlar or ad in ISLEV_CAGIRAN_YERLESIKLER:
                self._islev_calisabilir(A)


class _YakalaGezici:
    """'yakala h' bloğunun hata değişkeni ve 'süresince k' bloğunun değişkeni bloğa yereldir (yorumlayici.YakalaOrtami):
    dıştaki aynı adlı değişkene dokunmaz, bloktan sonra görünmez ve bloğun her çalışmasında yeniden bağlanır. Çeviride
    yalnız kendi bloğunda ayrı bir Python adına (_pyk1_h) eşlenir: okumalar golge_okumalar / ortaklik_kok_okumalar'a
    (koşulsuz), atamalar yakala_yazmalar'a yazılır. Yorumlayıcıda bloğun her çalışmasının kendi değişkeni vardır, Python'da
    bütün çalışmalar tek değişkeni paylaşır: kısa işlev değişkeni döngüde olmayan blokta doğrudan, döngüdeki blokta (blokta
    ona atama yoksa) oluştuğu andaki değeriyle yakalar (kisa_sarma). Açıkça reddedilenler: döngüdeki blokta atanan değişkeni
    kullanan kısa işlev; değişkene erişen iç işlev ya da kalıp; blokta onunla aynı adla yeni bildirim.
    esle: bu işlev düzeyindeki etkin adlar (ad -> Python adı); dis: dış düzeydekiler (erişim reddedilir)."""

    _ERISIM_IPUCU = ("Yorumlayıcıda bu işlev bloğun o çalışmasındaki {deger} saklar; programı yorumlayıcıyla "
                     "çalıştır (petek program.bal).")
    _BILDIRIM_IPUCU = "Bu bildirime başka bir ad ver ya da programı yorumlayıcıyla çalıştır (petek program.bal)."

    def __init__(self, analizci):
        self.analizci = analizci
        self.sayac = 0
        self.suresinceler = set()  # 'süresince' değişkeni olan adlar (iletiler için; ötekiler 'yakala')
        self.dongu = 0             # bu işlev düzeyinde kaç döngünün içinde
        self.dongudekiler = {}     # döngüdeki bloğun değişkeni (Python adı) -> blokta ona atama var mı
        self.okunanlar = set()

    @classmethod
    def _ataniyor_mu(cls, x, ad):
        if isinstance(x, dict):
            x = list(x.values())
        if isinstance(x, (list, tuple)):
            return any(cls._ataniyor_mu(y, ad) for y in x)
        if not isinstance(x, Dugum):
            return False
        hedefler = x.hedefler if isinstance(x, CokluAtamaDugumu) else [x.hedef] if isinstance(x, AtamaDugumu) else ()
        return (any(isinstance(h, DegiskenDugumu) and h.ad == ad for h in hedefler)
                or any(cls._ataniyor_mu(getattr(x, alan, None), ad) for alan in _c._dugum_alanlari(type(x))))

    def _yerel_blok(self, d, ad, deyimler, esle, dis):
        self.sayac += 1
        yk = f"_pyk{self.sayac}_{guvenli_ad(ad)}"
        self.analizci.yakala_adlari[id(d)] = yk
        if self.dongu:
            self.dongudekiler[yk] = self._ataniyor_mu(deyimler, ad)
        (self.suresinceler.add if isinstance(d, SuresinceDugumu) else self.suresinceler.discard)(ad)
        self.blok(deyimler, {**esle, ad: yk}, frozenset(dis) - {ad})

    def _ret(self, d, neden, ipucu):
        if self.analizci.golge_ret is None:
            self.analizci.golge_ret = (getattr(d, "satir", 0) or 0, getattr(d, "sutun", 0) or 0, neden, ipucu)

    def _bildirim(self, d, ad, esle, dis, tur):
        if ad and (ad in esle or ad in dis):
            blok = f"'süresince {ad}' bloğunda blok" if ad in self.suresinceler else f"'yakala {ad}' bloğunda hata"
            self._ret(d, f"{blok} değişkeniyle aynı adlı yeni bir {tur} bildiriliyor", self._BILDIRIM_IPUCU)

    def _oku(self, d, ad, esle, dis, kayit, anahtar):
        if ad in esle:
            kayit[anahtar] = esle[ad]
            self.okunanlar.add(esle[ad])
        elif ad in dis:
            blok, degisken, deger = (("süresince", "blok", "değeri") if ad in self.suresinceler else ("yakala", "hata", "iletiyi"))
            self._ret(d, f"'{blok} {ad}' bloğunda tanımlanan bir iç işlev ya da kısa işlev {degisken} değişkenini kullanıyor",
                      self._ERISIM_IPUCU.format(deger=deger))

    @staticmethod
    def _disarida(esle, dis, bagli=()):
        """İç işleve geçerken: bu düzeyin hata adları da dış olur; iç işlevin kendi parametreleri onları gölgeler."""
        return (frozenset(dis) | frozenset(esle)) - frozenset(bagli)

    def blok(self, deyimler, esle, dis):
        for d in deyimler or ():
            self.deyim(d, esle, dis)

    def _ic_islev(self, d, esle, dis):
        for v in (d.varsayilanlar or {}).values():
            if isinstance(v, Dugum):
                self.ifade(v, {}, self._disarida(esle, dis))
        eski, self.dongu = self.dongu, 0
        self.blok(d.govde, {}, self._disarida(esle, dis, d.parametreler))
        self.dongu = eski

    def _dongu_govdesi(self, d, esle, dis):
        self.dongu += 1
        self.blok(d.govde, esle, dis)
        self.dongu -= 1

    def _kisa_islev(self, e, esle, dis):
        ic_esle = {k: v for k, v in esle.items() if not self.dongudekiler.get(v)}
        ic_dis = self._disarida([k for k in esle if k not in ic_esle], dis)
        eski, self.okunanlar = self.okunanlar, set()
        for v in (getattr(e, "varsayilanlar", None) or {}).values():
            self.ifade(v, ic_esle, ic_dis)
        self.ifade(e.govde, {k: v for k, v in ic_esle.items() if k not in e.parametreler}, ic_dis - set(e.parametreler))
        degeriyle = sorted(self.okunanlar & set(self.dongudekiler))
        if degeriyle:
            self.analizci.kisa_sarma[id(e)] = degeriyle
        self.okunanlar |= eski

    def deyim(self, d, esle, dis):
        if isinstance(d, CokluAtamaDugumu):
            for deger in d.degerler:
                self.ifade(deger, esle, dis)
            for s in coklu_atama_acilimi(d):
                self.deyim(s, esle, dis)
            return
        if isinstance(d, DegiskenTanimDugumu):
            self.ifade(d.deger, esle, dis)
            self._bildirim(d, d.ad, esle, dis, "sabit" if d.sabit else "değişken")
            return
        if isinstance(d, AtamaDugumu):
            if isinstance(d.hedef, DegiskenDugumu):
                ad = d.hedef.ad
                if d.islec != "=":
                    self.ifade(d.hedef, esle, dis)
                self.ifade(d.deger, esle, dis)
                if ad in esle:
                    self.analizci.yakala_yazmalar[id(d)] = esle[ad]
                else:
                    self._oku(d, ad, esle, dis, {}, None)
                return
            self.ifade(d.hedef, esle, dis)
            self.ifade(d.deger, esle, dis)
            return
        if isinstance(d, (IcinDugumu, HerDugumu)):
            for x in (getattr(d, "baslangic", None), getattr(d, "bitis", None), getattr(d, "adim", None),
                      getattr(d, "dizi_ifadesi", None)):
                self.ifade(x, esle, dis)
            for ad in (getattr(d, "degisken_adi", None), getattr(d, "degisken_adi2", None)):
                self._bildirim(d, ad, esle, dis, "döngü değişkeni")
            self._dongu_govdesi(d, esle, dis)
            return
        if isinstance(d, EgerDugumu):
            self.ifade(d.kosul, esle, dis)
            self.blok(d.govde, esle, dis)
            for k, g in d.degilse_egerler:
                self.ifade(k, esle, dis)
                self.blok(g, esle, dis)
            self.blok(d.degilse_govde, esle, dis)
            return
        if isinstance(d, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu)):
            self.ifade(getattr(d, "kosul", None), esle, dis)
            self.ifade(getattr(d, "adet", None), esle, dis)
            self._dongu_govdesi(d, esle, dis)
            return
        if isinstance(d, SecimDugumu):
            self.ifade(d.hedef, esle, dis)
            for v, g in d.durumlar:
                self.ifade(v, esle, dis)
                self.blok(g, esle, dis)
            self.blok(d.varsayilan, esle, dis)
            return
        if isinstance(d, DeneDugumu):
            self.blok(d.dene_govde, esle, dis)
            ad = d.hata_degiskeni
            if ad:
                self._yerel_blok(d, ad, d.yakala_govde, esle, dis)
            else:
                self.blok(d.yakala_govde, esle, dis)
            return
        if isinstance(d, SuresinceDugumu):
            self.ifade(d.kaynak, esle, dis)
            self._yerel_blok(d, d.ad, d.govde, esle, dis)
            return
        if isinstance(d, IslevTanimDugumu):
            self._bildirim(d, d.ad, esle, dis, "işlev")
            self._ic_islev(d, esle, dis)
            return
        if isinstance(d, KalipTanimDugumu):
            self._bildirim(d, d.ad, esle, dis, "kalıp")
            alan_adlari = set()
            for a in d.alanlar:
                h = a.hedef if isinstance(a, AtamaDugumu) else (a.ifade if isinstance(a, IfadeDeyimiDugumu) else a)
                if getattr(h, "ad", None):
                    alan_adlari.add(h.ad)
            for a in d.alanlar:
                self.ifade(getattr(a, "deger", None), {}, self._disarida(esle, dis, alan_adlari))
            for m in d.metotlar:
                self._ic_islev(m, esle, dis)
            return
        if isinstance(d, KullanDugumu):
            self._bildirim(d, getattr(d, "takma_ad", None) or getattr(d.hedef, "ad", None), esle, dis, "modül adı")
            return
        # İfade deyimi, döndür, sözleşme, arı görevi ve öteki deyimlerin ifadeleri
        self.ifade(d, esle, dis)

    def ifade(self, e, esle, dis):
        if e is None or not (esle or dis):
            return  # ifadelerde deyim (dolayısıyla yeni yakala bloğu) olmaz
        if isinstance(e, (list, tuple)):
            for x in e:
                self.ifade(x, esle, dis)
            return
        if not isinstance(e, Dugum):
            return
        if isinstance(e, DegiskenDugumu):
            self._oku(e, e.ad, esle, dis, self.analizci.golge_okumalar, id(e))
            return
        if isinstance(e, KisaIslevDugumu):
            self._kisa_islev(e, esle, dis)
            return
        if isinstance(e, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            self.ifade(e.koleksiyon, esle, dis)
            ic_esle = {k: v for k, v in esle.items() if k not in e.degiskenler}
            ic_dis = frozenset(dis) - set(e.degiskenler)
            for alan in ("kosul", "ifade", "anahtar", "deger"):
                self.ifade(getattr(e, alan, None), ic_esle, ic_dis)
            return
        if isinstance(e, OlmazsaDugumu):
            self.ifade(e.sol, esle, dis)
            if e.kip == "yakala" and e.hata_adi:
                self.ifade(e.sag, {k: v for k, v in esle.items() if k != e.hata_adi}, frozenset(dis) - {e.hata_adi})
            else:
                self.ifade(e.sag, esle, dis)
            return
        if isinstance(e, IslevCagrisiDugumu):
            self.ifade(e.hedef, esle, dis)
            kok = None
            if isinstance(e.hedef, NitelikErisimDugumu):
                self._oku(e.hedef, e.hedef.nitelik, esle, dis, self.analizci.golge_okumalar, id(e.hedef))
                kok = _c.ortaklik_koku(e.hedef.nitelik)
            elif isinstance(e.hedef, DegiskenDugumu):
                kok = _c.ortaklik_koku(e.hedef.ad)
            if kok is not None:
                self._oku(e, kok, esle, dis, self.analizci.ortaklik_kok_okumalar, id(e))
            for a in e.argumanlar:
                self.ifade(a.deger if isinstance(a, AdliArgumanDugumu) else a, esle, dis)
            return
        if isinstance(e, ZincirCagriDugumu):
            self.ifade(e.cagri, esle, dis)
            self.ifade(e.isleyici, esle, dis)
            return
        for alan in ("sol", "sag", "ifade", "hedef", "indeks", "eleman", "koleksiyon", "kosul", "varsayilan",
                     "deger", "baslangic", "bitis", "adim", "cagri", "mesaj", "elemanlar", "parcalar", "desenler"):
            self.ifade(getattr(e, alan, None), esle, dis)
        for alan in ("dallar", "ciftler", "durumlar"):
            for k, v in getattr(e, alan, None) or ():
                self.ifade(k, esle, dis)
                self.ifade(v, esle, dis)


# ---------------------------------------------------------------------------
# Python Çevirici Sınıfı (PythonCevirici)
# ---------------------------------------------------------------------------

def _yeniden_baglanan_adlar(ast):
    """Programda işlev ya da kalıp tanımı dışında bir yolla bağlanan adlar (atama, bildirim, parametre, döngü ve kurucu
    değişkeni, yakala ve olmazsa adı, süresince, kullan takma adı): bu adla yapılan çağrının hedefi çalışma anında
    çağrılamayan bir değer olabilir, argümanlardan önce denetlenir (_p.cagrilabilir). Takma adsız 'kullan' modülün
    adlarını getirdiğinden adlar bilinemez: None (bütün hedefler denetlenir)."""
    adlar = {"bu", "kendisi"}
    yigin = [ast]
    while yigin:
        x = yigin.pop()
        if isinstance(x, (list, tuple)):
            yigin.extend(x)
            continue
        if isinstance(x, dict):
            yigin.extend(x.values())
            continue
        if not isinstance(x, Dugum):
            continue
        if isinstance(x, KullanDugumu) and not getattr(x, "takma_ad", None):
            return None
        if isinstance(x, (AtamaDugumu, CokluAtamaDugumu)):
            for h in (x.hedefler if isinstance(x, CokluAtamaDugumu) else (x.hedef,)):
                if isinstance(h, DegiskenDugumu):
                    adlar.add(h.ad)
                elif isinstance(h, str):
                    adlar.add(h)
        elif isinstance(x, (IslevTanimDugumu, KisaIslevDugumu)):
            adlar.update(p for p in (x.parametreler or ()) if isinstance(p, str))
        if not isinstance(x, (IslevTanimDugumu, KalipTanimDugumu, DegiskenDugumu)):
            for alan in ("ad", "degisken_adi", "degisken_adi2", "hata_degiskeni", "hata_adi", "takma_ad"):
                a = getattr(x, alan, None)
                if isinstance(a, str):
                    adlar.add(a)
        for alan in _c._dugum_alanlari(type(x)):
            alt = getattr(x, alan, None)
            if isinstance(alt, (Dugum, list, tuple, dict)):
                yigin.append(alt)
    return adlar


class PythonCevirici:
    """Petek AST düğümlerini Python kaynak koduna çevirir."""

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None, kovanlar=None):
        self.dosya_adi = dosya_adi
        self.kaynak_kod = unicodedata.normalize("NFC", kaynak_kod) if kaynak_kod else ""
        self.uyari_akisi = uyari_akisi
        self.guvenli_mod = guvenli_mod
        self.zaman_siniri = zaman_siniri
        self.satirlar = []
        self.satir_haritasi = {}  # py_satir_no (1-indexed) -> petek_satir_no
        self.girinti = 0
        self.kapsam_analizcisi = None
        self.mevcut_kapsam = None
        self.cagri_hedef_adlari = set()
        self.yakala_araliklari = []  # (ilk, son Python satırı, Petek adı): yakala gövdeleri (tanımsız ad önerisi için)
        self._secim_sayaci = 0
        self._coklu_sayaci = 0
        self._coklu_gecici = None
        self._islev_icinde_derinlik = 0
        self._ifade_satiri = 0  # çevrilen ifadenin bağlı olduğu Petek satırı (bkz. _ifade_uret)
        self.yeniden_baglanan_adlar = None  # bkz. _yeniden_baglanan_adlar (None: bütün çağrı hedefleri denetlenir)
        self.kovanlar = {} if kovanlar is None else kovanlar  # yol -> _Kovan

    def _secim_kosulu(self, hedef_var, desen):
        """Seçim dalı deseni için Python koşul kodu (desenler sırayla, ilk eşleşmede durur)."""
        parcalar = []
        for tek in secim_desenleri(desen):
            if isinstance(tek, AralikDeseniDugumu):
                bas = self._ifade_uret(tek.baslangic)
                bit = self._ifade_uret(tek.bitis)
                parcalar.append(f"_c.secim_aralik_eslesir_mi({hedef_var}, {bas}, {bit})")
            else:
                sabit = isinstance(tek, self._SATIRSIZ_IFADELER)
                parcalar.append(f"({hedef_var} == {self._ifade_uret(tek)})" if sabit else f"_c.esit_mi({hedef_var}, {self._ifade_uret(tek)})")
        return parcalar[0] if len(parcalar) == 1 else "(" + " or ".join(parcalar) + ")"

    def _girinti_str(self):
        return "    " * self.girinti

    def _satir_ekle(self, metin="", petek_satir=None):
        """Python kaynak koduna bir satır ekler ve satır eşlemesini günceller."""
        if not metin:
            self.satirlar.append("")
            return

        # Çok satırlı ifadelerin (şart/seçim ifadesi) parçaları '\x00<satır>\x00' ile işaretlenir; parantez
        # içinde fiziksel satır sonuna dönüşür ki parçadaki hata kendi Petek satırına bağlansın.
        parcalar = metin.split("\x00")
        satir_metni = self._girinti_str() + parcalar[0]
        self.satirlar.append(satir_metni)
        py_no = len(self.satirlar)
        if petek_satir is not None and petek_satir > 0:
            self.satir_haritasi[py_no] = petek_satir
        for i in range(1, len(parcalar) - 1, 2):
            self.satirlar.append(self._girinti_str() + "    " + parcalar[i + 1])
            self.satir_haritasi[len(self.satirlar)] = int(parcalar[i])

    @staticmethod
    def _satirli(kod, dugum):
        """İfade parçasını kaynak düğümünün Petek satırına bağlayan işaret (bkz. _satir_ekle)."""
        satir = getattr(dugum, "satir", 0) or 0
        return f"\x00{satir}\x00{kod}" if satir > 0 else kod

    def hazirla_ortam(self, kovan_tablosu=None, uyari_akisi=None, guvenli_mod=None, zaman_siniri=None, bitis_zamani=None):
        """Çevrilmiş kodun çalışacağı modül ortamını ve yerleşikleri hazırlar."""
        g_mod = self.guvenli_mod if guvenli_mod is None else guvenli_mod
        z_sinir = self.zaman_siniri if zaman_siniri is None else zaman_siniri
        u_akis = self.uyari_akisi if uyari_akisi is None else uyari_akisi
        _p = _P_CalismaOrtami(
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            uyari_akisi=u_akis,
            guvenli_mod=g_mod,
            zaman_siniri=z_sinir,
            bitis_zamani=bitis_zamani,
            kovan_tablosu=kovan_tablosu,
        )
        ortam = {
            "__name__": "__main__",
            "__file__": self.dosya_adi,
            "__builtins__": {"__build_class__": __build_class__},
            "_p": _p,
            "_c": _c,
            "_p_YOK": _P_YOK,
            "_p_sozluk_kur": _p_sozluk_kur,
            "_p_kume_kur": _p_kume_kur,
            "_p_yakala_araliklari": tuple(self.yakala_araliklari),
        }
        _p.modul_sozluk = ortam
        _p.satir_haritasi = self.satir_haritasi
        _p.cagri_hedef_adlari = self.cagri_hedef_adlari
        _p.kovanlar = self.kovanlar

        # Yerleşik Petek işlevlerini modül düzeyine yükle
        yerlesikler = varsayilan_ortami_olustur()
        kisitlamalari_uygula(yerlesikler, guvenli_mod=g_mod, bitis_zamani=_p.bitis_zamani)
        _p.yerlesik_baslangic = dict(yerlesikler)

        for ad, deger in yerlesikler.items():
            ortam[ad] = deger

        return ortam

    def cevir_metin(self, kaynak_kod):
        """Metin halindeki Petek kodunu sözcük ve sözdizim çözümleyiciden geçirip çevirir."""
        self.kaynak_kod, ast = _ayristir(kaynak_kod, self.dosya_adi)
        return self.cevir(ast)

    def cevir(self, ast):
        """AST'yi Python koduna çevirir; (python_kodu, satir_haritasi) döndürür."""
        _c.bos_aralik_taramasi(ast, dosya_adi=self.dosya_adi, uyari_akisi=self.uyari_akisi)
        self.satirlar = []
        self.satir_haritasi = {}
        self.girinti = 0

        # Kapsam analizini çalıştır
        kovanlar = None if self.guvenli_mod else self.kovanlar
        ana_gy = None
        if kovanlar is not None and self.dosya_adi and self.dosya_adi not in ("<kod>", "<test>", "<kabuk>") and os.path.isfile(self.dosya_adi):
            ana_gy = os.path.realpath(self.dosya_adi)
            if ana_gy not in kovanlar:
                ana_k = kovanlar[ana_gy] = _Kovan(self.kaynak_kod, (self.kaynak_kod, ast))
                deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else [ast]
                ana_k.adlar.update(_ust_duzey_adlari(deyimler, lambda _d: {}))
                ana_k.adlar[os.path.splitext(os.path.basename(self.dosya_adi))[0]] = True
        self.kapsam_analizcisi = _KapsamAnalizcisi(lambda d: _kovan_adlari(d.hedef, self.dosya_adi, kovanlar))
        self.kapsam_analizcisi.analiz_et(ast)
        if ana_gy is not None and ana_gy in kovanlar and not kovanlar[ana_gy].tamam:
            kovanlar[ana_gy].adlar.update({ad: True for ad in self.kapsam_analizcisi.kullan_adlari})
            kovanlar[ana_gy].tamam = True
        self.mevcut_kapsam = self.kapsam_analizcisi.kok_kapsam
        self.yeniden_baglanan_adlar = _yeniden_baglanan_adlar(ast)
        if self.kapsam_analizcisi.golge_ret is not None:
            r_satir, r_sutun, neden, *r_ipucu = self.kapsam_analizcisi.golge_ret
            raise CalismaZamaniHatasi(
                f"Bu kullanım --hızlı kipinde henüz desteklenmiyor: {neden}.",
                satir=r_satir, sutun=r_sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=r_ipucu[0] if r_ipucu else
                "Programı yorumlayıcıyla çalıştır (petek program.bal) ya da iç değişkene başka bir ad ver."
            )

        # 1. Başlık ve Güvenli Çalışma Başlatıcısı
        dosya_ifade = (
            repr(os.path.abspath(self.dosya_adi))
            if self.dosya_adi and self.dosya_adi not in ("<kod>", "<test>", "<kabuk>")
            else "__file__ if '__file__' in locals() else '<kod>'"
        )
        self._satir_ekle("#!/usr/bin/env python3")
        self._satir_ekle("# -*- coding: utf-8 -*-")
        self._satir_ekle('"""Petek Programlama Dili -> Python Çevrilmiş Kod"""')
        self._satir_ekle("try:")
        self.girinti += 1
        self._satir_ekle("_p")
        self.girinti -= 1
        self._satir_ekle("except NameError:")
        self.girinti += 1
        self._satir_ekle("from petek.cevirici import hazirla_bagimsiz_ortam as _hbo")
        self._satir_ekle(f"globals().update(_hbo({dosya_ifade}))")
        self._satir_ekle("_p.modul_sozluk = globals()")  # 'kullan "m"' kovanın adlarını buraya yazar
        self._satir_ekle("_p.ana_programi_kaydet()")
        self.girinti -= 1
        self._satir_ekle("_c = _p.c")
        self._satir_ekle("")
        self._satir_ekle("# --- Petek Programı Başlangıcı ---")
        self._satir_ekle("")

        # 2. Gövdeyi Çevir
        if isinstance(ast, ProgramDugumu):
            for deyim in ast.deyimler:
                self._deyim_uret(deyim)
        else:
            self._deyim_uret(ast)
        self._satir_ekle("_p.ana_programi_bitir()")

        python_kod = "\n".join(self.satirlar) + "\n"
        return python_kod, self.satir_haritasi

    # -----------------------------------------------------------------------
    # Deyim Üreteçleri
    # -----------------------------------------------------------------------

    def _deyim_uret(self, d):
        # Deyimin ifadeleri deyimin satırına göre çevrilir: başka satırdaki alt ifade kendi satırına bağlanır
        onceki = self._ifade_satiri
        self._ifade_satiri = getattr(d, "satir", 0) or onceki
        try:
            self._deyim_uret_ic(d)
        finally:
            self._ifade_satiri = onceki

    def _deyim_uret_ic(self, d):
        if d is None:
            return

        satir = getattr(d, "satir", 0)

        if isinstance(d, CokluAtamaDugumu):
            self._coklu_sayaci += 1
            gecici = f"_p_cok_{self._coklu_sayaci}"
            if len(d.degerler) == 1:
                kaynak = self._ifade_uret(d.degerler[0])
                self._satir_ekle(f"{gecici} = _c.sira_coz({kaynak}, {len(d.hedefler)})", petek_satir=satir)
            else:
                degerler = ", ".join(self._ifade_uret(v) for v in d.degerler)
                self._satir_ekle(f"{gecici} = [{degerler}]", petek_satir=satir)
            eski = self._coklu_gecici
            self._coklu_gecici = gecici
            try:
                for s in coklu_atama_acilimi(d):
                    self._deyim_uret(s)
            finally:
                self._coklu_gecici = eski
            return

        if isinstance(d, DegiskenTanimDugumu):
            ad = self.kapsam_analizcisi.golge_bildirimler.get(id(d)) or guvenli_ad(d.ad)
            val = self._ifade_uret(d.deger) if d.deger is not None else "None"
            sutun = getattr(d, "sutun", 0)
            sabit_k = self._sabit_denetle_kodu(d.ad, satir, sutun, yalniz_mevcut=True)
            if sabit_k:
                self._satir_ekle(f"_p_tanim_v = {val}", petek_satir=satir)
                self._satir_ekle(sabit_k, petek_satir=satir)
                if d.sabit:
                    self._satir_ekle(self._sabit_ekle_kodu(d.ad), petek_satir=satir)
                self._satir_ekle(f"{ad} = _p_tanim_v", petek_satir=satir)
            else:
                self._satir_ekle(f"{ad} = {val}", petek_satir=satir)
                if d.sabit:
                    self._satir_ekle(self._sabit_ekle_kodu(d.ad), petek_satir=satir)

        elif isinstance(d, AtamaDugumu):
            val = self._ifade_uret(d.deger)
            if isinstance(d.hedef, DegiskenDugumu):
                yk = self.kapsam_analizcisi.yakala_yazmalar.get(id(d))
                if yk is not None:
                    # yakala bloğunun kendi hata değişkeni (bloğa yerel): kapsam uyarısı ve sabit denetimi yok
                    if d.islec == "=":
                        self._satir_ekle(f"{yk} = {val}", petek_satir=satir)
                    else:
                        self._satir_ekle(f"{yk} = _c.islem({yk}, {repr(d.islec[:-1])}, {val})", petek_satir=satir)
                    return
                ad_guvenli = guvenli_ad(d.hedef.ad)
                sutun = getattr(d.hedef, "sutun", 0)
                if d.islec == "=" and self.mevcut_kapsam and d.hedef.ad in self.mevcut_kapsam.uyari_verilecekler:
                    self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.hedef.ad)}, {satir})", petek_satir=satir)

                golge = self._golge_yazma(d, d.hedef.ad)
                if golge is not None and golge[1]:
                    self._golge_ata_satirlari(d.hedef.ad, val, satir, sutun, d.islec)
                    return
                if golge is not None:
                    ad_guvenli = golge[0]

                sabit_k = self._sabit_denetle_kodu(d.hedef.ad, satir, sutun, yalniz_mevcut=(golge is not None))
                if d.islec == "=":
                    if sabit_k:
                        self._satir_ekle(f"_p_ata_v = {val}", petek_satir=satir)
                        self._satir_ekle(sabit_k, petek_satir=satir)
                        self._satir_ekle(f"{ad_guvenli} = _p_ata_v", petek_satir=satir)
                    else:
                        self._satir_ekle(f"{ad_guvenli} = {val}", petek_satir=satir)
                else:
                    op = d.islec[:-1]
                    eski = self.kapsam_analizcisi.golge_okumalar.get(id(d.hedef)) or ad_guvenli
                    if sabit_k:
                        self._satir_ekle(f"_p_ata_v = _c.islem({eski}, {repr(op)}, {val})", petek_satir=satir)
                        self._satir_ekle(sabit_k, petek_satir=satir)
                        self._satir_ekle(f"{ad_guvenli} = _p_ata_v", petek_satir=satir)
                    else:
                        self._satir_ekle(f"{ad_guvenli} = _c.islem({eski}, {repr(op)}, {val})", petek_satir=satir)

            elif isinstance(d.hedef, NitelikErisimDugumu):
                nesne = self._ifade_uret(d.hedef.hedef)
                alici_adi = getattr(d.hedef.hedef, "ad", None)
                alici_adi_repr = repr(alici_adi) if alici_adi else "None"
                # Sağ taraf thunk: yorumlayıcıda sözlük denetimi ve (bileşikte) eski değerin okunması sağ taraftan önce gelir
                self._satir_ekle(
                    f"_p.nitelik_ata({nesne}, {repr(d.hedef.nitelik)}, lambda: {val}, {repr(d.islec)}, {satir}, _p.dosya_adi, _p.kaynak_kod, alici_adi={alici_adi_repr})",
                    petek_satir=satir
                )

            elif isinstance(d.hedef, IndeksErisimDugumu):
                koleksiyon = self._ifade_uret(d.hedef.hedef)
                indeks = self._ifade_uret(d.hedef.indeks)
                uzaklik_mi = bool(getattr(d.hedef, "uzaklik_mi", False))
                if d.islec == "=":
                    fn_ad = "_c.uzaklik_ata" if uzaklik_mi else "_c.sira_ata"
                    self._satir_ekle(f"{fn_ad}({koleksiyon}, {indeks}, {val})", petek_satir=satir)
                else:
                    op = d.islec[:-1]
                    self._satir_ekle(
                        f"_p.sira_bilesik_ata({koleksiyon}, {indeks}, lambda: {val}, {repr(op)}, {satir}, _p.dosya_adi, _p.kaynak_kod, uzaklik_mi={repr(uzaklik_mi)})",
                        petek_satir=satir
                    )
            else:
                raise NotImplementedError(f"Bu yapı henüz Python'a çevrilemiyor: AtamaHedefi<{type(d.hedef).__name__}>")

        elif isinstance(d, IfadeDeyimiDugumu):
            ifade_kod = self._ifade_uret(d.ifade)
            self._satir_ekle(ifade_kod, petek_satir=satir)

        elif isinstance(d, EgerDugumu):
            kosul = self._ifade_uret(d.kosul)
            self._satir_ekle(f"if _c.dogru_mu({kosul}):", petek_satir=satir)
            self._blok_uret(d.govde)
            for k, g in d.degilse_egerler:
                k_kod = self._ifade_uret(k)
                k_satir = getattr(k, "satir", satir)
                self._satir_ekle(f"elif _c.dogru_mu({k_kod}):", petek_satir=k_satir)
                self._blok_uret(g)
            if d.degilse_govde:
                self._satir_ekle("else:", petek_satir=satir)
                self._blok_uret(d.degilse_govde)

        elif isinstance(d, IcinDugumu):
            bas = self._ifade_uret(d.baslangic)
            bit = self._ifade_uret(d.bitis)
            adim = self._ifade_uret(d.adim) if d.adim else "1"
            var = guvenli_ad(d.degisken_adi)
            golge = self._golge_yazma(d, d.degisken_adi)
            if golge is not None and not golge[1]:
                var = golge[0]
            sutun = getattr(d, "sutun", 0)
            sabit_k = self._sabit_denetle_kodu(d.degisken_adi, satir, sutun, yalniz_mevcut=(golge is not None))
            uyari_mi = bool(self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler)
            if golge is not None and golge[1]:
                # Gölge döngü değişkeni, yerel bildirilmeden: her adımda Ortam.ata kuralı (yerel ya da dıştaki)
                self._satir_ekle(f"for _pg_oge in _c.aralik_degerleri({bas}, {bit}, {adim}):", petek_satir=satir)
                self.girinti += 1
                self._golge_ata_satirlari(d.degisken_adi, "_pg_oge", satir, sutun)
            elif sabit_k:
                self._satir_ekle(f"for _p_iter_{var} in _c.aralik_degerleri({bas}, {bit}, {adim}):", petek_satir=satir)
                self.girinti += 1
                if uyari_mi:
                    self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
                self._satir_ekle(sabit_k, petek_satir=satir)
                self._satir_ekle(f"{var} = _p_iter_{var}", petek_satir=satir)
            else:
                self._satir_ekle(f"for {var} in _c.aralik_degerleri({bas}, {bit}, {adim}):", petek_satir=satir)
                self.girinti += 1
                if uyari_mi:
                    self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
            if not d.govde:
                self._satir_ekle("pass")
            else:
                for deyim in d.govde:
                    self._deyim_uret(deyim)
            self.girinti -= 1

        elif isinstance(d, HerDugumu):
            dizi = self._ifade_uret(d.dizi_ifadesi)
            sutun = getattr(d, "sutun", 0)
            g1 = self._golge_yazma(d, d.degisken_adi)
            g2 = self._golge_yazma(d, d.degisken_adi2) if d.degisken_adi2 else None
            if (g1 is not None and g1[1]) or (g2 is not None and g2[1]):
                # Gölge döngü değişkeni, yerel bildirilmeden: her adımda Ortam.ata kuralı (yerel ya da dıştaki)
                if d.degisken_adi2:
                    self._satir_ekle(f"for _pg_oge, _pg_oge2 in _c.gez_ikili({dizi}):", petek_satir=satir)
                else:
                    self._satir_ekle(f"for _pg_oge in _c.gez({dizi}):", petek_satir=satir)
                self.girinti += 1
                for ad, g, kaynak in ((d.degisken_adi, g1, "_pg_oge"), (d.degisken_adi2, g2, "_pg_oge2")):
                    if not ad:
                        continue
                    if g is not None and g[1]:
                        self._golge_ata_satirlari(ad, kaynak, satir, sutun)
                        continue
                    sk = self._sabit_denetle_kodu(ad, satir, sutun, yalniz_mevcut=(g is not None))
                    if self.mevcut_kapsam and ad in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(ad)}, {satir})", petek_satir=satir)
                    if sk:
                        self._satir_ekle(sk, petek_satir=satir)
                    self._satir_ekle(f"{g[0] if g is not None else guvenli_ad(ad)} = {kaynak}", petek_satir=satir)
            elif d.degisken_adi2:
                v1 = g1[0] if g1 is not None else guvenli_ad(d.degisken_adi)
                v2 = g2[0] if g2 is not None else guvenli_ad(d.degisken_adi2)
                s1 = self._sabit_denetle_kodu(d.degisken_adi, satir, sutun, yalniz_mevcut=(g1 is not None))
                s2 = self._sabit_denetle_kodu(d.degisken_adi2, satir, sutun, yalniz_mevcut=(g2 is not None))
                if s1 or s2:
                    self._satir_ekle(f"for _p_iter_{v1}, _p_iter_{v2} in _c.gez_ikili({dizi}):", petek_satir=satir)
                    self.girinti += 1
                    for ad, v, sk in ((d.degisken_adi, v1, s1), (d.degisken_adi2, v2, s2)):
                        if self.mevcut_kapsam and ad in self.mevcut_kapsam.uyari_verilecekler:
                            self._satir_ekle(f"_p.kapsam_uyarisi({repr(ad)}, {satir})", petek_satir=satir)
                        if sk:
                            self._satir_ekle(sk, petek_satir=satir)
                        self._satir_ekle(f"{v} = _p_iter_{v}", petek_satir=satir)
                else:
                    self._satir_ekle(f"for {v1}, {v2} in _c.gez_ikili({dizi}):", petek_satir=satir)
                    self.girinti += 1
                    if self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
                    if self.mevcut_kapsam and d.degisken_adi2 in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi2)}, {satir})", petek_satir=satir)
            else:
                v1 = g1[0] if g1 is not None else guvenli_ad(d.degisken_adi)
                s1 = self._sabit_denetle_kodu(d.degisken_adi, satir, sutun, yalniz_mevcut=(g1 is not None))
                if s1:
                    self._satir_ekle(f"for _p_iter_{v1} in _c.gez({dizi}):", petek_satir=satir)
                    self.girinti += 1
                    if self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
                    self._satir_ekle(s1, petek_satir=satir)
                    self._satir_ekle(f"{v1} = _p_iter_{v1}", petek_satir=satir)
                else:
                    self._satir_ekle(f"for {v1} in _c.gez({dizi}):", petek_satir=satir)
                    self.girinti += 1
                    if self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)

            if not d.govde:
                self._satir_ekle("pass")
            else:
                for deyim in d.govde:
                    self._deyim_uret(deyim)
            self.girinti -= 1

        elif isinstance(d, IkenDugumu):
            kosul = self._ifade_uret(d.kosul)
            self._satir_ekle(f"while _c.dogru_mu({kosul}):", petek_satir=satir)
            self._blok_uret(d.govde)

        elif isinstance(d, KezTekrarlaDugumu):
            adet = self._ifade_uret(d.adet)
            self._satir_ekle(f"for _ in _p.range(_c.tekrar_sayisi({adet})):", petek_satir=satir)
            self._blok_uret(d.govde)

        elif isinstance(d, OlanaKadarDugumu):
            kosul = self._ifade_uret(d.kosul)
            self._satir_ekle(f"while not _c.dogru_mu({kosul}):", petek_satir=satir)
            self._blok_uret(d.govde)

        elif isinstance(d, SurekliTekrarlaDugumu):
            self._satir_ekle("while True:", petek_satir=satir)
            self._blok_uret(d.govde)

        elif isinstance(d, KirDugumu):
            self._satir_ekle("break", petek_satir=satir)

        elif isinstance(d, DevamDugumu):
            self._satir_ekle("continue", petek_satir=satir)

        elif isinstance(d, DondurDugumu):
            if d.deger is not None:
                val = self._ifade_uret(d.deger)
                if getattr(self, "_aktif_islev_sonuc_sarmala", False):
                    self._satir_ekle(f"return _p.sonuc_sarmala({val})", petek_satir=satir)
                else:
                    self._satir_ekle(f"return {val}", petek_satir=satir)
            else:
                self._satir_ekle("return None", petek_satir=satir)

        elif isinstance(d, HataDondurDugumu):
            val = self._ifade_uret(d.deger)
            self._satir_ekle(f"return _p.SistemSonuc(False, None, {val})", petek_satir=satir)

        elif isinstance(d, SozlesmeDugumu):
            sutun = getattr(d, "sutun", 0)
            kosul = self._ifade_uret(d.kosul)
            self._satir_ekle(f"if not _c.dogru_mu({kosul}):", petek_satir=satir)
            self.girinti += 1
            if d.mesaj is not None:
                msg_kod = self._ifade_uret(d.mesaj)
                self._satir_ekle(f"_p.sozlesme_hatasi({msg_kod}, satir={satir}, sutun={sutun})", petek_satir=satir)
            else:
                self._satir_ekle(f"_p.sozlesme_hatasi(satir={satir}, sutun={sutun})", petek_satir=satir)
            self.girinti -= 1

        elif isinstance(d, SecimDugumu):
            self._secim_sayaci = getattr(self, "_secim_sayaci", 0) + 1
            secim_var = f"_secim_hedef_{self._secim_sayaci}"
            hedef = self._ifade_uret(d.hedef)
            self._satir_ekle(f"{secim_var} = {hedef}", petek_satir=satir)
            ilk = True
            for dur_dugumu, govde in d.durumlar:
                dur_kod = self._secim_kosulu(secim_var, dur_dugumu)
                dur_satir = getattr(dur_dugumu, "satir", satir)
                if ilk:
                    self._satir_ekle(f"if {dur_kod}:", petek_satir=dur_satir)
                    ilk = False
                else:
                    self._satir_ekle(f"elif {dur_kod}:", petek_satir=dur_satir)
                self._blok_uret(govde)

            if d.varsayilan:
                if ilk:
                    # Hiç durum yoksa doğrudan varsayılan
                    for deyim in d.varsayilan:
                        self._deyim_uret(deyim)
                else:
                    self._satir_ekle("else:", petek_satir=satir)
                    self._blok_uret(d.varsayilan)

        elif isinstance(d, DeneDugumu):
            sutun = getattr(d, "sutun", 0)
            self._satir_ekle("try:", petek_satir=satir)
            self._blok_uret(d.dene_govde)
            self._satir_ekle("except (_p.SystemExit, _p.KeyboardInterrupt, _p.HataDonus, _p.ZamanAsimiHatasi, _p.BrokenPipeError):", petek_satir=satir)
            self.girinti += 1
            self._satir_ekle("raise")
            self.girinti -= 1
            self._satir_ekle("except _p.Exception as _e:", petek_satir=satir)
            self.girinti += 1
            # Tanınmayan iç hata ('Beklenmeyen iç hata') yakalanmaz, program durur (hata.ic_hata_mi)
            self._satir_ekle("if _p.ic_hata_mi(_e): raise", petek_satir=satir)
            self._yakala_govdesi_uret(d, "_p.hata_metni(_e)", satir)
            self.girinti -= 1

        elif isinstance(d, IslevTanimDugumu):
            fn_sabit = self._sabit_denetle_kodu(d.ad, satir, getattr(d, "sutun", 0), yalniz_mevcut=True)
            if fn_sabit:
                self._satir_ekle(fn_sabit, petek_satir=satir)
            fn_kapsam = self.kapsam_analizcisi.islev_kapsamlari.get(d)
            eski_kapsam = self.mevcut_kapsam

            # Varsayılan değer lambdaları: tanımlandığı çevre kapsamda oluşturulur (kendi yerel/parametrelerini değil dıştakini görür)
            varsayilan_parcalar = []
            for p, v in d.varsayilanlar.items():
                if isinstance(v, Dugum):
                    v_kod = self._ifade_uret(v)
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {v_kod})")
                else:
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {repr(v)})")
            if varsayilan_parcalar:
                self._vars_sayaci = getattr(self, "_vars_sayaci", 0) + 1
                vars_ad = f"_p_vars_{self._vars_sayaci}"
                self._satir_ekle(f"{vars_ad} = {{{', '.join(varsayilan_parcalar)}}}", petek_satir=satir)
            else:
                vars_ad = "{}"

            self.mevcut_kapsam = fn_kapsam

            fn_adi = self.kapsam_analizcisi.golge_bildirimler.get(id(d)) or guvenli_ad(d.ad)
            self._satir_ekle(f"def {fn_adi}(*_args, _adli_argumanlar=None, _satir={satir}, **_kwargs):", petek_satir=satir)
            self.girinti += 1

            # global / nonlocal bildirimleri
            if fn_kapsam:
                for g in sorted(fn_kapsam.global_bildirilenler):
                    self._satir_ekle(f"global {guvenli_ad(g)}")
                for nl in sorted(fn_kapsam.nonlocal_bildirilenler):
                    self._satir_ekle(f"nonlocal {guvenli_ad(nl)}")
                self._golge_girisi(fn_kapsam)
                if fn_kapsam.sabit_kume_adi:
                    self._satir_ekle(f"{fn_kapsam.sabit_kume_adi} = _p.set()")

            # Parametreleri bağla
            self._satir_ekle(
                f"_adli_argumanlar = _p.list(_adli_argumanlar or []) + [(k, v, _satir, 0) for k, v in _kwargs.items()]"
            )
            self._satir_ekle(
                f"_baglanan = _p.parametreleri_bagla({repr(d.ad)}, {repr(d.parametreler)}, {vars_ad}, _args, _adli_argumanlar, satir=_satir, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
            )
            for p in d.parametreler:
                self._satir_ekle(f"{guvenli_ad(p)} = _baglanan[{repr(p)}]")

            eski_sonuc_sarmala = getattr(self, "_aktif_islev_sonuc_sarmala", False)
            d_donus = getattr(d, "donus_turu", None)
            self._aktif_islev_sonuc_sarmala = bool(d_donus is not None and sonuc_turlerini_ayir(d_donus.metin()) is not None)
            self._islev_icinde_derinlik += 1
            try:
                if not d.govde:
                    self._satir_ekle("return None")
                else:
                    self._satir_ekle("try:")
                    self.girinti += 1
                    for deyim in d.govde:
                        self._deyim_uret(deyim)
                    self._satir_ekle("return None")
                    self.girinti -= 1
                    self._satir_ekle("except _p.HataDonus as _p_hd:")
                    self.girinti += 1
                    self._satir_ekle("return _p_hd.sonuc")
                    self.girinti -= 1
            finally:
                self._islev_icinde_derinlik -= 1
            self._aktif_islev_sonuc_sarmala = eski_sonuc_sarmala

            self.girinti -= 1
            self._satir_ekle(f"{fn_adi}._petek_islev = {d.ad + '(' + ', '.join(d.parametreler) + ')'!r}")
            self._satir_ekle("")
            self.mevcut_kapsam = eski_kapsam

        elif isinstance(d, KalipTanimDugumu):
            self._kalip_uret(d)

        elif isinstance(d, SuresinceDugumu):
            yk = self.kapsam_analizcisi.yakala_adlari[id(d)]
            self._satir_ekle(f"_p_kaynak{yk} = {yk} = {self._ifade_uret(d.kaynak)}", petek_satir=satir)
            self._satir_ekle("try:", petek_satir=satir)
            ilk_satir = len(self.satirlar) + 1
            self._blok_uret(d.govde)
            self.yakala_araliklari.append((ilk_satir, len(self.satirlar), d.ad))
            self._satir_ekle("finally:", petek_satir=satir)
            self.girinti += 1
            self._satir_ekle(f"_p.yikici_cagir(_p_kaynak{yk}, {satir}, _p.dosya_adi, _p.kaynak_kod)", petek_satir=satir)
            self.girinti -= 1

        elif isinstance(d, OrneklerDugumu):
            # Normal çalışmada hesaplanmaz: her ifade thunk olarak kaydedilir, 'petek test' modül bitince çağırır
            for sira, e in enumerate(d.ifadeler, 1):
                if isinstance(e, IkiTerimliIslemDugumu) and e.islec == "==" and not e.zincirli:
                    kod = f"(lambda: {self._ifade_uret(e.sol)}), (lambda: {self._ifade_uret(e.sag)})"
                else:
                    kod = f"(lambda: {self._ifade_uret(e)}), None"
                self._satir_ekle(f"_p.ornekler.append(({d.islev_adi!r}, {sira}, {e.satir}, {kod}))", petek_satir=e.satir)

        elif isinstance(d, KullanDugumu):
            hedef = self._ifade_uret(d.hedef)
            sutun = getattr(d, "sutun", 0)
            if getattr(d, "takma_ad", None):
                takma = self.kapsam_analizcisi.golge_bildirimler.get(id(d)) or guvenli_ad(d.takma_ad)
                self._satir_ekle(f"_p_kullanilan = _p.modul_kullan({hedef}, satir={satir}, iceri_aktar=False, sutun={sutun})", petek_satir=satir)
                t_sabit = self._sabit_denetle_kodu(d.takma_ad, satir, sutun, yalniz_mevcut=True)
                if t_sabit:
                    self._satir_ekle(t_sabit, petek_satir=satir)
                self._satir_ekle(f"{takma} = _p_kullanilan", petek_satir=satir)
            elif self.mevcut_kapsam is not None and self.mevcut_kapsam.tur != "MODUL":
                # Yorumlayıcı modülün adlarını işlevin yerel kapsamına bağlar; Python'da yerel adlar önceden bilinmeli
                raise NotImplementedError("Bu yapı henüz Python'a çevrilemiyor: işlev içinde takma adsız 'kullan'")
            else:
                self._satir_ekle(f"_p.modul_kullan({hedef}, satir={satir}, sutun={sutun})", petek_satir=satir)

        else:
            raise NotImplementedError(f"Bu yapı henüz Python'a çevrilemiyor: {type(d).__name__}")

    def _zincir_uret(self, d):
        """Zincirli karşılaştırma: 'a < b < c' -> (_c.islem(A, '<', (_pzN := B)) and _c.islem(_pzN, '<', C)).
        Her terim bir kez ve soldan sağa hesaplanır; bir halka yanlışsa sağındakiler hesaplanmaz (yorumlayıcıdaki gibi)."""
        halkalar = []
        n = d
        while isinstance(n, IkiTerimliIslemDugumu) and getattr(n, "zincirli", False):
            halkalar.append((n.islec, n.sag))
            n = n.sol
        halkalar.append((n.islec, n.sag))
        halkalar.reverse()
        sol_kod = self._ifade_uret(n.sol)
        parcalar = []
        for i, (islec, terim) in enumerate(halkalar):
            sag_kod = self._ifade_uret(terim)
            if i < len(halkalar) - 1:
                self._zincir_sayac = getattr(self, "_zincir_sayac", 0) + 1
                gecici = f"_pz{self._zincir_sayac}"
                parcalar.append(f"_c.islem({sol_kod}, {islec!r}, ({gecici} := {sag_kod}))")
                sol_kod = gecici
            else:
                parcalar.append(f"_c.islem({sol_kod}, {islec!r}, {sag_kod})")
        return "(" + " and ".join(parcalar) + ")"

    def _sabit_ekle_kodu(self, ad):
        k = self.mevcut_kapsam
        if k is not None and k.tur != "MODUL" and k.sabit_kume_adi:
            return f"{k.sabit_kume_adi}.add({repr(ad)})"
        return f"_p.sabit_tanimla({repr(ad)})"

    def _kuresel_sabit_denetle_kodu(self, ad, satir, sutun):
        kok = self.kapsam_analizcisi.kok_kapsam if self.kapsam_analizcisi else None
        if kok is not None and ad in kok.yerel_sabitler:
            return f"_p.sabit_denetle({repr(ad)}, {satir}, {sutun})"
        return None

    def _sabit_denetle_kodu(self, ad, satir, sutun, yalniz_mevcut=False):
        k = self.mevcut_kapsam
        if k is None:
            return None
        hedef = k if yalniz_mevcut and (ad in k.golge or ad not in k.golge_ust) else k.hedef_kapsamlar.get(ad, k)
        if ad not in hedef.yerel_sabitler:
            return None
        if hedef.tur == "MODUL":
            return f"_p.sabit_denetle({repr(ad)}, {satir}, {sutun})"
        if hedef.sabit_kume_adi:
            return f"_p.sabit_denetle_kume({hedef.sabit_kume_adi}, {repr(ad)}, {satir}, {sutun})"
        return None

    def _golge_girisi(self, kapsam):
        """Gölge adlar (bkz. _KapsamAnalizcisi._golge_analizi): dıştakine yazılabilenler 'global', yereller 'henüz yok'."""
        for ad in sorted(kapsam.golge_kuresel):
            self._satir_ekle(f"global {guvenli_ad(ad)}")
        for ad in sorted(kapsam.golge_ust):
            self._satir_ekle(f"nonlocal {', '.join(kapsam.golge_ust[ad])}")
        for ad in sorted(kapsam.golge):
            self._satir_ekle(f"{kapsam.golge[ad]} = _p_YOK")

    def _yakala_govdesi_uret(self, d, deger_kodu, satir):
        """yakala gövdesi. Hata değişkeni bloğa yereldir (yorumlayici.YakalaOrtami): kapsam analizinin verdiği ayrı
        Python adına (_pyk1_h) bağlanır; dıştaki aynı adlı değişkene (sabit de olsa) dokunulmaz, uyarı verilmez.
        Gövdenin Python satır aralığı kaydedilir: tanımsız ad önerisi hata değişkenini yalnız orada aday sayar."""
        yk = self.kapsam_analizcisi.yakala_adlari.get(id(d)) if d.hata_degiskeni else None
        if yk is None:
            self.girinti -= 1
            self._blok_uret(d.yakala_govde)
            self.girinti += 1
            return
        self._satir_ekle(f"{yk} = {deger_kodu}", petek_satir=satir)
        ilk = len(self.satirlar) + 1
        for deyim in d.yakala_govde:
            self._deyim_uret(deyim)
        if len(self.satirlar) >= ilk:
            self.yakala_araliklari.append((ilk, len(self.satirlar), d.hata_degiskeni))

    def _golge_yazma(self, d, ad):
        """Bu atama/döngü düğümünün 'ad' için gölge kaydı: None ya da (gölge Python adı, koşullu mu)."""
        return (self.kapsam_analizcisi.golge_yazmalar.get(id(d)) or {}).get(ad)

    def _golge_ata_satirlari(self, ad, deger_kodu, satir, sutun=0, islec="="):
        """Gölgelenen 'ad'a, yerelinin bildirildiği kesin olmayan yerde atama (yorumlayıcının Ortam.ata kuralı): bağlı
        olan en içteki yerele, hiçbiri bağlı değilse dıştaki parametreye ya da küresele yazılır. Düz atamada kapsam
        uyarısı değer hesaplanmadan önce verilir ve dıştaki de yoksa bu işlevde yerel oluşur; bileşik atama eski
        değeri yazacağı yerden okur."""
        k = self.mevcut_kapsam
        kad = guvenli_ad(ad)
        zincir, taban = k.golge_zincirler[ad]
        kendi = k.golge.get(ad)
        ust_slotlar = [(u, gad) for u, gad in zincir if u is not k]
        taban_modul = taban is self.kapsam_analizcisi.kok_kapsam

        if islec == "=":
            if not taban_modul:
                uyari = f"_p.kapsam_uyarisi({repr(ad)}, {satir})"
            else:
                uyari = f"_p.golge_uyarisi({repr(ad)}, {repr(kad)}, {satir})"
                if ust_slotlar:
                    bagli = " or ".join(f"{gad} is not _p_YOK" for _, gad in ust_slotlar)
                    uyari = f"_p.kapsam_uyarisi({repr(ad)}, {satir}) if ({bagli}) else {uyari}"
            if kendi:
                self._satir_ekle(f"if {kendi} is _p_YOK: {uyari}", petek_satir=satir)
            else:
                self._satir_ekle(uyari, petek_satir=satir)
            self._satir_ekle(f"_pg_deger = {deger_kodu}", petek_satir=satir)

        def _kapsam_sabit(u):
            if ad in u.yerel_sabitler and u.sabit_kume_adi:
                return f"_p.sabit_denetle_kume({u.sabit_kume_adi}, {repr(ad)}, {satir}, {sutun})"
            return None

        def dal(kosul, hedef, sabit_denetimi=None, okunan=None):
            self._satir_ekle(kosul, petek_satir=satir)
            self.girinti += 1
            if islec != "=":
                self._satir_ekle(f"_pg_deger = _c.islem({okunan or hedef}, {repr(islec[:-1])}, {deger_kodu})", petek_satir=satir)
            if sabit_denetimi:
                self._satir_ekle(sabit_denetimi, petek_satir=satir)
            self._satir_ekle(f"{hedef} = _pg_deger", petek_satir=satir)
            self.girinti -= 1

        for i, (u, gad) in enumerate(zincir):
            dal(f"{'elif' if i else 'if'} {gad} is not _p_YOK:", gad, _kapsam_sabit(u))
        if not taban_modul:
            dal("else:", kad, _kapsam_sabit(taban))
        else:
            kuresel_sabit = self._kuresel_sabit_denetle_kodu(ad, satir, sutun)
            if ad in _YERLESIK_ADLAR:
                dal(f"elif _p.ustte_var_mi({ad!r}, {kad!r}):", kad, kuresel_sabit)
                dal("else:", kendi, okunan=kad)
            elif islec == "=":
                dal(f"elif {repr(kad)} in _p.modul_sozluk:", kad, kuresel_sabit)
                dal("else:", kendi)
            else:
                dal("else:", kad, kuresel_sabit)

    def _blok_uret(self, deyimler):
        self.girinti += 1
        if not deyimler:
            self._satir_ekle("pass")
        else:
            for d in deyimler:
                self._deyim_uret(d)
        self.girinti -= 1

    def _kalip_uret(self, d):
        satir = getattr(d, "satir", 0)
        k_sabit = self._sabit_denetle_kodu(d.ad, satir, getattr(d, "sutun", 0), yalniz_mevcut=True)
        if k_sabit:
            self._satir_ekle(k_sabit, petek_satir=satir)
        kalip_adi = guvenli_ad(d.ad)

        # Alan adlarını çıkar
        alan_adlari = []
        for alan_d in d.alanlar:
            if isinstance(alan_d, AtamaDugumu):
                if isinstance(alan_d.hedef, DegiskenDugumu):
                    if alan_d.hedef.ad not in alan_adlari:
                        alan_adlari.append(alan_d.hedef.ad)
            elif isinstance(alan_d, DegiskenTanimDugumu):
                if alan_d.ad not in alan_adlari:
                    alan_adlari.append(alan_d.ad)
            elif isinstance(alan_d, IfadeDeyimiDugumu) and isinstance(alan_d.ifade, DegiskenDugumu):
                if alan_d.ifade.ad not in alan_adlari:
                    alan_adlari.append(alan_d.ifade.ad)

        # Kalıp kurucu fabrika fonksiyonu
        fabrika_adi = f"_kalip_kurucu_{kalip_adi}"
        self._satir_ekle(f"def {fabrika_adi}():", petek_satir=satir)
        self.girinti += 1

        # Alan kurucu fonksiyon. Yorumlayıcıdaki gibi alanlar kendi yerel ortamlarında sırayla çalışır: atama
        # yerel tanımlar (bileşik atama dahil), önceki alan yerel ad olarak ya da 'bu.alan' diye okunur, henüz
        # tanımlanmamış ad dıştakine düşer; en sonda nesne her alanın kendi kopyasını alır.
        self._satir_ekle("def _alan_kurucu(ornek):")
        self.girinti += 1
        self._satir_ekle("bu = ornek")
        self._satir_ekle("kendisi = ornek")
        alan_yerel = {ad: "_pa_" + guvenli_ad(ad) for ad in alan_adlari}
        eklenen_okumalar = []
        if alan_yerel and self.kapsam_analizcisi is not None:
            gezici = _GolgeGezici(self.kapsam_analizcisi, set(alan_yerel))
            gezici.blok(d.alanlar, frozenset(), frozenset(), ())
            for okuma, ad, *_ in gezici.okumalar:
                eski = self.kapsam_analizcisi.golge_okumalar.get(id(okuma))
                self.kapsam_analizcisi.golge_okumalar[id(okuma)] = _ilk_bagli([alan_yerel[ad]], eski or guvenli_ad(ad))
                eklenen_okumalar.append((id(okuma), eski))
        for yerel in alan_yerel.values():
            self._satir_ekle(f"{yerel} = _p_YOK")
        for alan_d in d.alanlar:
            if isinstance(alan_d, DegiskenTanimDugumu):
                val = self._ifade_uret(alan_d.deger) if alan_d.deger else "None"
                self._satir_ekle(f"{alan_yerel[alan_d.ad]} = ornek.nitelikler[{alan_d.ad!r}] = {val}")
            elif isinstance(alan_d, AtamaDugumu) and isinstance(alan_d.hedef, DegiskenDugumu):
                yerel = alan_yerel[alan_d.hedef.ad]
                val = self._ifade_uret(alan_d.deger)
                if alan_d.islec != "=":
                    eski = f"({yerel} if {yerel} is not _p_YOK else {guvenli_ad(alan_d.hedef.ad)})"
                    val = f"_c.islem({eski}, {repr(alan_d.islec[:-1])}, {val})"
                self._satir_ekle(f"{yerel} = ornek.nitelikler[{alan_d.hedef.ad!r}] = {val}")
            else:
                self._deyim_uret(alan_d)
        for ad, yerel in alan_yerel.items():
            self._satir_ekle(f"if {yerel} is not _p_YOK:")
            self._satir_ekle(f"    ornek.nitelikler[{repr(ad)}] = _p.kopya(ornek.nitelikler[{repr(ad)}])")
        if not d.alanlar:
            self._satir_ekle("pass")
        for anahtar, eski in eklenen_okumalar:
            if eski is None:
                del self.kapsam_analizcisi.golge_okumalar[anahtar]
            else:
                self.kapsam_analizcisi.golge_okumalar[anahtar] = eski
        self.girinti -= 1

        # Metotlar
        self._satir_ekle("metotlar = {}")
        for m in d.metotlar:
            m_kapsam = self.kapsam_analizcisi.islev_kapsamlari.get(m)
            eski_kapsam = self.mevcut_kapsam

            varsayilan_parcalar = []
            for p, v in m.varsayilanlar.items():
                if isinstance(v, Dugum):
                    v_kod = self._ifade_uret(v)
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {v_kod})")
                else:
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {repr(v)})")
            if varsayilan_parcalar:
                self._vars_sayaci = getattr(self, "_vars_sayaci", 0) + 1
                m_vars_ad = f"_p_vars_{self._vars_sayaci}"
                self._satir_ekle(f"{m_vars_ad} = {{{', '.join(varsayilan_parcalar)}}}")
            else:
                m_vars_ad = "{}"

            self.mevcut_kapsam = m_kapsam

            has_bu = bool(m.parametreler and m.parametreler[0] in ("bu", "kendisi"))
            m_fn_adi = f"_metot_{guvenli_ad(m.ad)}"
            self._satir_ekle(f"def {m_fn_adi}(*_args, _adli_argumanlar=None, _satir=0, _ornek_bu=None, _kurucu=False, **_kwargs):")
            self.girinti += 1

            # global / nonlocal bildirimleri
            if m_kapsam:
                for g in sorted(m_kapsam.global_bildirilenler):
                    self._satir_ekle(f"global {guvenli_ad(g)}")
                for nl in sorted(m_kapsam.nonlocal_bildirilenler):
                    self._satir_ekle(f"nonlocal {guvenli_ad(nl)}")
                self._golge_girisi(m_kapsam)
                if m_kapsam.sabit_kume_adi:
                    self._satir_ekle(f"{m_kapsam.sabit_kume_adi} = _p.set()")

            if not has_bu:
                self._satir_ekle("if _ornek_bu is not None:  # 'Kalıp.metot(...)' çağrısında 'bu' tanımsızdır")
                self._satir_ekle("    bu = kendisi = _ornek_bu")

            self._satir_ekle(
                f"_adli_argumanlar = _p.list(_adli_argumanlar or []) + [(k, v, _satir, 0) for k, v in _kwargs.items()]"
            )
            bagla_kodu = (f"_p.parametreleri_bagla({repr(m.ad)}, {repr(m.parametreler)}, {m_vars_ad}, _args, _adli_argumanlar, "
                          f"satir=_satir, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)")
            if has_bu and m.ad in _KURUCU_ADLARI:
                # Kurucu olarak çağrıldıysa açık alıcı sayılmaz: 'kur(bu, x)' için ileti 'kur(x)' der
                self._satir_ekle("if _kurucu:")
                self._satir_ekle(
                    f"    _baglanan = _p.parametreleri_bagla({repr(m.ad)}, {repr(m.parametreler[1:])}, {m_vars_ad}, _args, "
                    f"_adli_argumanlar, satir=_satir, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
                )
                self._satir_ekle(f"    _baglanan[{repr(m.parametreler[0])}] = _ornek_bu")
                self._satir_ekle("else:")
                self._satir_ekle(f"    _baglanan = {bagla_kodu}")
            else:
                self._satir_ekle(f"_baglanan = {bagla_kodu}")
            for p in m.parametreler:
                self._satir_ekle(f"{guvenli_ad(p)} = _baglanan[{repr(p)}]")
            if has_bu:
                # Açık alıcının öbür adı da nesneyi gösterir; o ad ayrıca parametreyse parametre kazanır (yorumlayıcıdaki gibi)
                diger = "kendisi" if m.parametreler[0] == "bu" else "bu"
                if diger not in m.parametreler:
                    self._satir_ekle(f"{diger} = {guvenli_ad(m.parametreler[0])}")

            eski_sonuc_sarmala = getattr(self, "_aktif_islev_sonuc_sarmala", False)
            m_donus = getattr(m, "donus_turu", None)
            self._aktif_islev_sonuc_sarmala = bool(m_donus is not None and sonuc_turlerini_ayir(m_donus.metin()) is not None)
            self._islev_icinde_derinlik += 1
            try:
                if not m.govde:
                    self._satir_ekle("return None")
                else:
                    self._satir_ekle("try:")
                    self.girinti += 1
                    for deyim in m.govde:
                        self._deyim_uret(deyim)
                    self._satir_ekle("return None")
                    self.girinti -= 1
                    self._satir_ekle("except _p.HataDonus as _p_hd:")
                    self.girinti += 1
                    self._satir_ekle("return _p_hd.sonuc")
                    self.girinti -= 1
            finally:
                self._islev_icinde_derinlik -= 1
            self._aktif_islev_sonuc_sarmala = eski_sonuc_sarmala
            self.girinti -= 1
            self.mevcut_kapsam = eski_kapsam
            self._satir_ekle(f"{m_fn_adi}._has_bu = {repr(has_bu)}")
            self._satir_ekle(f"{m_fn_adi}._petek_islev = {m.ad + '(' + ', '.join(m.parametreler) + ')'!r}")
            self._satir_ekle(f"metotlar[{repr(m.ad)}] = {m_fn_adi}")

        self._satir_ekle(
            f"return _p.KalipNesnesi({repr(d.ad)}, {repr(alan_adlari)}, _alan_kurucu, metotlar, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod"
            + (f", eklenen_alanlar={d.eklenen_alanlar!r})" if d.eklenen_alanlar else ")")
        )
        self.girinti -= 1
        hedef_kalip = self.kapsam_analizcisi.golge_bildirimler.get(id(d)) or kalip_adi
        self._satir_ekle(f"{hedef_kalip} = {fabrika_adi}()", petek_satir=satir)
        self._satir_ekle("")

    # -----------------------------------------------------------------------
    # İfade Üreteçleri
    # -----------------------------------------------------------------------

    _SATIRSIZ_IFADELER = (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu)

    def _ifade_uret(self, d):
        """Alt ifade içinde bulunduğu ifadeden (ya da deyimden) başka bir Petek satırındaysa parantez içinde kendi
        fiziksel satırına yazılır (bkz. _satir_ekle): çok satırlı liste, sözlük, çağrı ve üç tırnaklı metindeki hata
        yorumlayıcıdaki gibi kendi satırında gösterilir. Hata veremeyen sabitler bağlanmaz."""
        satir = getattr(d, "satir", 0) or 0
        onceki = self._ifade_satiri
        if not satir or not onceki or satir == onceki or isinstance(d, self._SATIRSIZ_IFADELER):
            return self._ifade_uret_ic(d)
        self._ifade_satiri = satir
        try:
            # Ardından üst ifadenin kalanı yine üst ifadenin satırına bağlanır: '(a\n + 1 / 0)'
            return f"(\x00{satir}\x00{self._ifade_uret_ic(d)}\x00{onceki}\x00)"
        finally:
            self._ifade_satiri = onceki

    def _uretici_dongusu(self, d):
        """Küme/sözlük kurucunun Python döngüsü: 'for x in _c.gez(l)' ya da 'for i, x in _c.gez_ikili(l)'."""
        adlar = ", ".join(guvenli_ad(ad) for ad in d.degiskenler)
        return f"for {adlar} in _c.{'gez' if d.degisken_adi2 is None else 'gez_ikili'}({self._ifade_uret(d.koleksiyon)})"

    def _ifade_uret_ic(self, d):
        if d is None:
            return "None"

        if isinstance(d, SayiDugumu):
            if isinstance(d.deger, Decimal):
                return f"_p.Decimal({repr(str(d.deger))})"
            return repr(d.deger)

        elif isinstance(d, MetinDugumu):
            return repr(d.deger)

        elif isinstance(d, MantikDugumu):
            return "True" if d.deger else "False"

        elif isinstance(d, BosDugumu):
            return "None"

        elif isinstance(d, ListeDugumu):
            elemanlar = [self._ifade_uret(e) for e in d.elemanlar]
            return f"[{', '.join(elemanlar)}]"

        elif isinstance(d, ListeUreticiDugumu):
            ifade_kod = self._ifade_uret(d.ifade)
            dongu = self._uretici_dongusu(d)
            if getattr(d, "kume", False):
                # {ifade her x için ...}: üreteç öğeleri sırayla kümeye ekler (hata ilk değişmez olmayan öğede)
                kosul_ek = f" if _c.dogru_mu({self._ifade_uret(d.kosul)})" if d.kosul is not None else ""
                return f"_c.Kume({ifade_kod} {dongu}{kosul_ek})"
            if d.kosul is not None:
                kosul_kod = self._ifade_uret(d.kosul)
                return f"[{ifade_kod} {dongu} if _c.dogru_mu({kosul_kod})]"
            return f"[{ifade_kod} {dongu}]"

        elif isinstance(d, SozlukUreticiDugumu):
            anahtar_kod = self._ifade_uret(d.anahtar)
            deger_kod = self._ifade_uret(d.deger)
            dongu = self._uretici_dongusu(d)
            if d.kosul is not None:
                kosul_kod = self._ifade_uret(d.kosul)
                return f"{{{anahtar_kod}: {deger_kod} {dongu} if _c.dogru_mu({kosul_kod})}}"
            return f"{{{anahtar_kod}: {deger_kod} {dongu}}}"

        elif isinstance(d, YoksaDugumu):
            sol_kod = self._ifade_uret(d.sol)
            sag_kod = self._ifade_uret(d.sag)
            return f"((lambda _p_v: _p_v if _p_v is not None else {sag_kod})({sol_kod}))"

        elif isinstance(d, OlmazsaDugumu):
            sol_kod = self._ifade_uret(d.sol)
            if d.kip == "dondur":
                islevde = self._islev_icinde_derinlik > 0
                return f"_p.olmazsa_dondur(lambda: ({sol_kod}), {repr(islevde)}, {getattr(d, 'satir', 0)}, {getattr(d, 'sutun', 0)})"
            elif d.kip == "varsayilan":
                sag_kod = self._ifade_uret(d.sag)
                return f"_p.olmazsa_varsayilan(lambda: ({sol_kod}), lambda: ({sag_kod}))"
            elif d.kip == "yakala":
                h_ad = guvenli_ad(d.hata_adi)
                if isinstance(d.sag, HataDondurDugumu):
                    sag_kod = self._ifade_uret(d.sag.deger)
                    return f"_p.olmazsa_yakala(lambda: ({sol_kod}), lambda {h_ad}: _p.hata_dondur_ifade({sag_kod}))"
                sag_kod = self._ifade_uret(d.sag)
                return f"_p.olmazsa_yakala(lambda: ({sol_kod}), lambda {h_ad}: ({sag_kod}))"
            return sol_kod

        elif isinstance(d, KosulIfadesiDugumu):
            sonuc = self._satirli(self._ifade_uret(d.varsayilan), d.varsayilan)
            for k_d, v_d in reversed(d.dallar):
                k_kod = self._satirli(f"_c.dogru_mu({self._ifade_uret(k_d)})", k_d)
                v_kod = self._satirli(self._ifade_uret(v_d), v_d)
                sonuc = f"({v_kod} if {k_kod} else {sonuc})"
            return sonuc

        elif isinstance(d, SecimIfadesiDugumu):
            self._secim_sayaci += 1
            h = f"_p_sech_{self._secim_sayaci}"
            hedef_kod = self._satirli(self._ifade_uret(d.hedef), d.hedef)
            sonuc = self._satirli(self._ifade_uret(d.varsayilan), d.varsayilan)
            for desen, v_d in reversed(d.durumlar):
                v_kod = self._satirli(self._ifade_uret(v_d), v_d)
                sonuc = f"({v_kod} if {self._satirli(self._secim_kosulu(h, desen), desen)} else {sonuc})"
            return f"((lambda {h}: {sonuc})({hedef_kod}))"

        elif isinstance(d, CokluAtamaOgesiDugumu):
            return f"{self._coklu_gecici}[{d.sira}]"

        elif isinstance(d, SozlukDugumu):
            if _kurma_sirasi_gozlenir_mi(d.ciftler):
                parcalar = [f"(lambda: {self._ifade_uret(k)}, lambda: {self._ifade_uret(v)})" for k, v in d.ciftler]
                return f"_p_sozluk_kur({', '.join(parcalar)})"
            ciftler = [f"{self._ifade_uret(k)}: {self._ifade_uret(v)}" for k, v in d.ciftler]
            return "{" + ", ".join(ciftler) + "}"

        elif isinstance(d, KumeDugumu):
            if _kurma_sirasi_gozlenir_mi([(e,) for e in d.elemanlar]):
                return f"_p_kume_kur({', '.join(f'lambda: {self._ifade_uret(e)}' for e in d.elemanlar)})"
            return f"_c.Kume([{', '.join(self._ifade_uret(e) for e in d.elemanlar)}])"

        elif isinstance(d, DegiskenDugumu):
            # Gölge ad: yerel bildirildiyse yerel, değilse dıştaki (yorumlayıcıdaki ortam zinciri araması)
            golge = self.kapsam_analizcisi.golge_okumalar.get(id(d)) if self.kapsam_analizcisi else None
            return golge or guvenli_ad(d.ad)

        elif isinstance(d, TekTerimliIslemDugumu):
            val = self._ifade_uret(d.ifade)
            return f"_c.tekli({repr(d.islec)}, {val})"

        elif isinstance(d, IkiTerimliIslemDugumu):
            if getattr(d, "zincirli", False):
                return self._zincir_uret(d)
            sol = self._ifade_uret(d.sol)
            sag = self._ifade_uret(d.sag)
            if d.islec == "ve":
                return f"({sol} and {sag})"
            elif d.islec == "veya":
                return f"({sol} or {sag})"
            else:
                return f"_c.islem({sol}, {repr(d.islec)}, {sag})"

        elif isinstance(d, IcindeDugumu):
            el = self._ifade_uret(d.eleman)
            kol = self._ifade_uret(d.koleksiyon)
            if d.degil:
                return f"(not _c.icinde({el}, {kol}))"
            return f"_c.icinde({el}, {kol})"

        elif isinstance(d, IndeksErisimDugumu):
            hedef = self._ifade_uret(d.hedef)
            indeks = self._ifade_uret(d.indeks)
            if getattr(d, "uzaklik_mi", False):
                return f"_c.uzaklik_al({hedef}, {indeks})"
            return f"_c.sira_al({hedef}, {indeks})"

        elif isinstance(d, DilimDugumu):
            hedef = self._ifade_uret(d.hedef)
            bas = self._ifade_uret(d.baslangic) if d.baslangic else "None"
            bit = self._ifade_uret(d.bitis) if d.bitis else "None"
            adm = self._ifade_uret(d.adim) if d.adim else "None"
            return f"_c.dilim({hedef}, {bas}, {bit}, {adm})"

        elif isinstance(d, NitelikErisimDugumu):
            hedef = self._ifade_uret(d.hedef)
            alici_adi = getattr(d.hedef, "ad", None)
            alici_adi_repr = repr(alici_adi) if alici_adi else "None"
            return f"_p.nitelik_al({hedef}, {repr(d.nitelik)}, {d.satir}, _p.dosya_adi, _p.kaynak_kod, alici_adi={alici_adi_repr})"

        elif isinstance(d, BicimliMetinDugumu):
            parcalar = []
            for p in d.parcalar:
                if isinstance(p, str):
                    parcalar.append(repr(p))
                else:
                    p_val = self._ifade_uret(p)
                    parcalar.append(f"_c.metne({p_val})")
            return f"(''.join([{', '.join(parcalar)}]))"

        elif isinstance(d, KisaIslevDugumu):
            sarma = self.kapsam_analizcisi.kisa_sarma.pop(id(d), None) if self.kapsam_analizcisi else None
            if sarma:
                adlar = ", ".join(sarma)
                try:
                    return f"(lambda {adlar}: {self._ifade_uret(d)})({adlar})"
                finally:
                    self.kapsam_analizcisi.kisa_sarma[id(d)] = sarma
            # n => n * 2 veya (a, b = n) => a + b
            self._islev_icinde_derinlik += 1
            try:
                govde_kod = self._ifade_uret(d.govde)
            finally:
                self._islev_icinde_derinlik -= 1
            if "_p.olmazsa_dondur(" in govde_kod:
                govde_kod = f"_p.kisa_olmazsa(lambda: ({govde_kod}))"
            params = [guvenli_ad(p) for p in d.parametreler]
            params_str = ", ".join(params)
            varsayilanlar = getattr(d, "varsayilanlar", {}) or {}

            # Hızlı yol: Varsayılanı olmayan kısa işlevler düz Python lambda üretir
            if not varsayilanlar:
                if params_str:
                    return f"(lambda {params_str}: {govde_kod})"
                return f"(lambda: {govde_kod})"

            inner_lambda = f"(lambda {params_str}: {govde_kod})"
            varsayilan_parcalar = []
            for p, v in varsayilanlar.items():
                if isinstance(v, Dugum):
                    v_kod = self._ifade_uret(v)
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {v_kod})")
                else:
                    varsayilan_parcalar.append(f"{repr(p)}: (lambda: {repr(v)})")
            vars_dict_str = "{" + ", ".join(varsayilan_parcalar) + "}"

            return (
                f"_p.kisa_islev({inner_lambda}, {repr(d.parametreler)}, {vars_dict_str}, "
                f"satir={getattr(d, 'satir', 0)}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
            )

        elif isinstance(d, AriGorevDugumu):
            cagri = d.cagri
            engelli_kosul = None
            if isinstance(cagri, EngelliCagriDugumu):
                engelli_kosul = self._ifade_uret(cagri.kosul)
                cagri = cagri.cagri
            if isinstance(cagri, IslevCagrisiDugumu):
                hedef_kod = self._ifade_uret(cagri.hedef)
                args, adlilar = [], []
                for a in cagri.argumanlar:  # soldan sağa hesaplanır (yorumlayıcıdaki gibi)
                    if isinstance(a, AdliArgumanDugumu):
                        adlilar.append(f"({repr(a.ad)}, {self._ifade_uret(a.deger)}, {a.satir}, {a.sutun})")
                    else:
                        args.append(self._ifade_uret(a))
                ad = getattr(cagri.hedef, "ad", None) or "işçi_arı"
                args_str = "[" + ", ".join(args) + "]"
                if adlilar:
                    baslat_kod = (f"_p.ari_baslat({hedef_kod}, {args_str}, {repr(str(ad))}, adli=[{', '.join(adlilar)}], "
                                  f"satir={getattr(d, 'satir', 0)}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)")
                else:
                    baslat_kod = f"_p.ari_baslat({hedef_kod}, {args_str}, {repr(str(ad))})"
            else:
                hedef_kod = self._ifade_uret(cagri)
                ad = getattr(cagri, "ad", None) or "işçi_arı"
                baslat_kod = f"_p.ari_baslat({hedef_kod}, [], {repr(str(ad))})"
            if engelli_kosul is not None:
                return f"(None if _c.dogru_mu({engelli_kosul}) else {baslat_kod})"
            return baslat_kod

        elif isinstance(d, EngelliCagriDugumu):
            kosul_kod = self._ifade_uret(d.kosul)
            cagri_kod = self._ifade_uret(d.cagri)
            return f"(None if _c.dogru_mu({kosul_kod}) else {cagri_kod})"

        elif isinstance(d, AkisCagriDugumu):
            return self._islev_cagrisi_uret(d.cagri, akis_dugum=d)

        elif isinstance(d, ZincirCagriDugumu):
            if isinstance(d.isleyici, DegiskenDugumu):
                self.cagri_hedef_adlari.add((d.isleyici.satir, d.isleyici.ad))
            cagri_kod = self._ifade_uret(d.cagri)
            isleyici_kod = self._ifade_uret(d.isleyici)
            hedef_adi = getattr(d.isleyici, "ad", None) or getattr(d.isleyici, "nitelik", None) or "işlev"
            # Düz ad değilse (x.ad, ifade) 'bir işlev değildir' ipucu yerleşik örtmesinden söz etmez
            ek = "" if isinstance(d.isleyici, DegiskenDugumu) else ", nitelik_mi=True"
            return f"_p.zincir_cagir({cagri_kod}, lambda: ({isleyici_kod}), {repr(hedef_adi)}, satir={d.satir}{ek})"

        elif isinstance(d, IslevCagrisiDugumu):
            return self._islev_cagrisi_uret(d)

        else:
            raise NotImplementedError(f"Bu yapı henüz Python'a çevrilemiyor: {type(d).__name__}")

    def _dogrudan_cagrilabilir_mi(self, hedef):
        """Çağrının hedefi okunduğunda ya çağrılabilir bir değer ya da tanımsız ad hatası mı: programda yalnız işlev ya
        da kalıp tanımıyla bağlanan (ya da hiç bağlanmayan) ve sabit değerli bir yerleşiği adlandırmayan ad. Öyleyse
        argüman öncesi denetim (_p.cagrilabilir) gerekmez; sık çağrılan işlev ve yerleşiklerde ek iş olmaz."""
        if not isinstance(hedef, DegiskenDugumu) or self.yeniden_baglanan_adlar is None:
            return False
        if hedef.ad in self.yeniden_baglanan_adlar:
            return False
        deger = _YERLESIK_BASLANGIC.get(hedef.ad, _P_YOK)
        return deger is _P_YOK or callable(deger)

    def _islev_cagrisi_uret(self, d, akis_dugum=None):
        if isinstance(d.hedef, DegiskenDugumu):
            self.cagri_hedef_adlari.add((d.satir, d.hedef.ad))
        konumsal_args = []
        adli_args = []
        for arg in d.argumanlar:
            if isinstance(arg, AdliArgumanDugumu):
                val = self._ifade_uret(arg.deger)
                adli_args.append(f"({repr(arg.ad)}, {val}, {arg.satir}, {arg.sutun})")
            else:
                konumsal_args.append(self._ifade_uret(arg))

        args_str = "[" + ", ".join(konumsal_args) + "]"
        adli_str = "[" + ", ".join(adli_args) + "]"

        if isinstance(d.hedef, NitelikErisimDugumu):
            alici_kod = self._ifade_uret(d.hedef.hedef)
            ad = d.hedef.nitelik
            golge = self.kapsam_analizcisi.golge_okumalar.get(id(d.hedef)) if self.kapsam_analizcisi else None
            ufcs_ifade = f"(lambda: {golge or guvenli_ad(ad)})"
            kok = _c.ortaklik_koku(ad)
            kok_ek = ""
            if kok is not None:
                kg = self.kapsam_analizcisi.ortaklik_kok_okumalar.get(id(d)) if self.kapsam_analizcisi else None
                kok_ek = f", (lambda: {kg or guvenli_ad(kok)})"
            alici_adi = getattr(d.hedef.hedef, "ad", None)
            alici_adi_repr = repr(alici_adi) if alici_adi else "None"
            bos_ek = "" if d.argumanlar else ", bos_cagri=True"

            def nitelik_cagrisi(alici_ifadesi):
                # Yorumlayıcıdaki sıra: alıcı, adın çözümü (nitelik, UFCS, ortaklık; yoksa ya da çağrılamıyorsa hata),
                # ancak ondan sonra argümanlar
                hedef = (f"_p.nitelik_hedef({alici_ifadesi}, {repr(ad)}, {ufcs_ifade}, {d.satir}, _p.dosya_adi, "
                         f"_p.kaynak_kod, {alici_adi_repr}{kok_ek}{bos_ek})")
                return (f"_p.nitelik_hedefi_cagir({hedef}, {repr(ad)}, {args_str}, {adli_str}, {d.satir}, "
                        f"_p.dosya_adi, _p.kaynak_kod, {alici_adi_repr}, _p)")

            if akis_dugum is not None:
                return f"((lambda _p_av: ({nitelik_cagrisi('_p_av')}, _p_av)[1])({alici_kod}))"
            return nitelik_cagrisi(alici_kod)

        if akis_dugum is not None and not konumsal_args:
            return f"_p.akis_hata({repr(akis_dugum.ek)}, {akis_dugum.satir}, {akis_dugum.sutun})"

        hedef_kod = self._ifade_uret(d.hedef)
        hedef_adi = getattr(d.hedef, "ad", None) or getattr(d.hedef, "nitelik", None) or "işlev"
        kok = _c.ortaklik_koku(d.hedef.ad) if isinstance(d.hedef, DegiskenDugumu) else None
        if kok is not None:
            kg = self.kapsam_analizcisi.ortaklik_kok_okumalar.get(id(d)) if self.kapsam_analizcisi else None
            hedef_kod = f"_p.ortaklik_hedef_coz((lambda: {hedef_kod}), (lambda: {kg or guvenli_ad(kok)}), {repr(hedef_adi)}, {repr(kok)})"
        if not self._dogrudan_cagrilabilir_mi(d.hedef):
            # Yorumlayıcıdaki sıra: hedef argümanlardan önce denetlenir (çağrılamıyorsa argümanlar hesaplanmaz)
            bos_ek = "" if d.argumanlar else ", bos_cagri=True"
            hedef_kod = f"_p.cagrilabilir({hedef_kod}, {repr(hedef_adi)}, {d.satir}, _p.dosya_adi, _p.kaynak_kod{bos_ek})"
        if akis_dugum is not None:
            kalan_args = "[" + ", ".join(["_p_av"] + konumsal_args[1:]) + "]"
            ic = f"_p.cagir(_p_ah, {repr(hedef_adi)}, {kalan_args}, {adli_str}, satir={d.satir}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
            return f"((lambda _p_ah: (lambda _p_av: ({ic}, _p_av)[1])({konumsal_args[0]}))({hedef_kod}))"
        return f"_p.cagir({hedef_kod}, {repr(hedef_adi)}, {args_str}, {adli_str}, satir={d.satir}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"


# ---------------------------------------------------------------------------
# Çalıştırma ve Hata Yönetimi Fonksiyonları
# ---------------------------------------------------------------------------

def _yakala_adaylari(tb):
    """Tanımsız ad önerisinde yakala değişkenleri (bkz. _YakalaGezici): yorumlayıcıda yalnız bloğun kendi kodunda
    ve orada tanımlanan iç işlev/kısa işlevlerde görünürler. Çevrilmiş kodun çerçevelerinde sözcüksel zincir
    izlenir: en içteki çerçevenin hata satırı, dıştakilerin ise içteki kodun tanımlandığı satır bir yakala
    gövdesinin Python satır aralığına düşüyorsa (aralıklar her çevrilmiş modülün kendi ortamında) o bloğun hata
    değişkeni adaydır."""
    cerceveler = []
    while tb is not None:
        if not tb.tb_frame.f_code.co_filename.endswith(".py"):
            cerceveler.append((tb.tb_frame, tb.tb_lineno))
        tb = tb.tb_next
    adlar = set()
    ic_kod = None
    for cerceve, satir in reversed(cerceveler):
        if ic_kod is not None:
            if not any(c is ic_kod for c in cerceve.f_code.co_consts):
                continue  # içteki kodu çağıran başka bir işlev: sözcüksel ebeveyn daha dışta olabilir
            satir = ic_kod.co_firstlineno
        for ilk, son, ad in cerceve.f_globals.get("_p_yakala_araliklari", ()):
            if ilk <= satir <= son:
                adlar.add(ad)
        if cerceve.f_code.co_name == "<module>":
            break
        ic_kod = cerceve.f_code
    return adlar


def _sozcuksel_cerceveler(tb):
    """Hata anında çevrilmiş kodun en içteki çerçevesi ve yığında duran sözcüksel ebeveynleri (içten dışa). İçteki kodun
    (kısa işlev, iç işlev, Python 3.12 öncesinde küme kurucu) ebeveyni yorumlayıcıdaki kapanış ortamıdır (kısa işlevi
    başka bir işlev çağırmış olsa da). Petek'in kendi .py modüllerinin çerçeveleri atlanır."""
    cerceveler = []
    while tb is not None:
        if not tb.tb_frame.f_code.co_filename.endswith(".py"):
            cerceveler.append(tb.tb_frame)
        tb = tb.tb_next
    ic_kod = None
    for cerceve in reversed(cerceveler):
        if cerceve.f_code.co_name == "<module>":
            break
        if ic_kod is not None and not any(c is ic_kod for c in cerceve.f_code.co_consts):
            continue  # içteki kodu çağıran başka bir işlev: sözcüksel ebeveyn daha dışta olabilir
        ic_kod = cerceve.f_code
        yield cerceve


def _uye_ipucu_bul(tb, ad):
    """Metottaki ya da alanın başlangıç değerindeki tanımsız ad, nesnenin üyesiyse nedenini söyleyen ipucu (Ortam._uye_ipucu)."""
    for cerceve in _sozcuksel_cerceveler(tb):
        kalip = getattr(cerceve.f_locals.get("bu"), "kalip", None)
        if isinstance(kalip, _p_KalipNesnesi):
            if cerceve.f_code.co_name == "_alan_kurucu":
                return _c.kalip_uyesi_ipucu(ad, kalip.alan_adlari, kalip.metotlar, alan_baslangici=True)
            return _c.kalip_uyesi_ipucu(ad, [*kalip.alan_adlari, *kalip.eklenen_alanlar], kalip.metotlar)
    return None


def _yerel_adlar_bul(tb):
    """NameError anındaki yerel adlar: yorumlayıcı tanımsız ad önerisinde yerelleri ve parametreleri de aday sayar. Alan
    kurucusunda kurulmuş alanlar (_pa_x) asıl adlarıyla sayılır, çevirinin 'ornek' parametresi sayılmaz."""
    adlar = set()
    for cerceve in _sozcuksel_cerceveler(tb):
        kod_adi = cerceve.f_code.co_name
        for k, v in list(cerceve.f_locals.items()):
            if k.startswith("_pa_"):
                if v is not _P_YOK:
                    adlar.add(guvensiz_ad_orijinal(k[4:]))
                continue
            ad = guvensiz_ad_orijinal(k)
            if not ad.startswith(("_", ".")) and not (kod_adi == "_alan_kurucu" and ad == "ornek"):
                adlar.add(ad)
    return adlar


def _gorunen_degerler(tb, yer):
    """Hata anında görünen adlar ve değerleri: çevrilmiş çerçevelerin yerelleri (içteki önce), sonra dosyanın üst düzeyi."""
    degerler = {}
    for cerceve in _sozcuksel_cerceveler(tb):
        for k, v in list(cerceve.f_locals.items()):
            ad = guvensiz_ad_orijinal(k[4:] if k.startswith("_pa_") else k)
            if v is not _P_YOK and not ad.startswith(("_", ".")):
                degerler.setdefault(ad, v)
    for k, v in list(yer.modul_sozluk.items()):
        if not k.startswith("_"):
            degerler.setdefault(guvensiz_ad_orijinal(k), v)
    return degerler


def cevir(ast_veya_kaynak, dosya_adi="<kod>", kaynak_kod="", guvenli_mod=False, zaman_siniri=None):
    """Petek AST'sini veya metnini Python kaynak koduna çevirir."""
    if isinstance(ast_veya_kaynak, str):
        cevirici = PythonCevirici(
            dosya_adi=dosya_adi, kaynak_kod=ast_veya_kaynak,
            guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri
        )
        return cevirici.cevir_metin(ast_veya_kaynak)
    else:
        cevirici = PythonCevirici(
            dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri
        )
        return cevirici.cevir(ast_veya_kaynak)


# --hızlı'nın henüz çeviremediği yapıların kullanıcıya gösterilen adları
_HIZLI_DESTEKSIZ_YAPILAR = {"AriGorevDugumu": "arı başlat (eşzamanlı arı görevi)"}


def _ayristir(metin, dosya_adi):
    """(işlenmiş kaynak, AST)"""
    cozumleyici = SozcukCozumleyici(metin, dosya_adi=dosya_adi)
    belirtecler = cozumleyici.belirtecleri_al()
    return cozumleyici.kaynak_kod, SozdizimCozumleyici(
        belirtecler, dosya_adi=dosya_adi, kaynak_kod=cozumleyici.kaynak_kod).ayristir()


def _programi_derle(cevirici, kaynak_kod, ast):
    """Ayrıştırılmış Petek kaynağını (ana program ya da kovan; bkz. _ayristir) Python'a çevirip kod nesnesine derler.
    --hızlı'nın ve Python derleyicisinin sınırlarına takılan kaynak, kendi dosya adını taşıyan açık bir hatayla geri çevrilir."""
    dosya_adi = cevirici.dosya_adi
    cevirici.kaynak_kod = kaynak_kod
    try:
        py_kod, satir_haritasi = cevirici.cevir(ast)
    except RecursionError:
        raise CalismaZamaniHatasi(
            "Program --hızlı kipinde çalıştırılamıyor: kod çok derin iç içe.",
            dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu="Programı --hızlı olmadan çalıştır."
        ) from None
    except NotImplementedError as e:
        # Çeviricinin henüz desteklemediği yapı: açık ret (iç hata değil); yorumlayıcı bu programı çalıştırır
        ad = str(e).rsplit(": ", 1)[-1]
        ad = _HIZLI_DESTEKSIZ_YAPILAR.get(ad, ad)
        raise CalismaZamaniHatasi(
            f"Bu yapı --hızlı kipinde henüz desteklenmiyor: {ad}.",
            dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu="Programı --hızlı olmadan çalıştır."
        ) from None
    try:
        return compile(py_kod, dosya_adi, "exec")
    except (SyntaxError, RecursionError, MemoryError) as e:
        # Python derleyicisinin iç sınırları (ör. en çok 20 iç içe blok): yorumlayıcı bu programı çalıştırabilir
        mesaj = istisna_turkce(e) if isinstance(e, SyntaxError) else \
            "Program --hızlı kipinde çalıştırılamıyor: kod Python için çok derin iç içe. Programı --hızlı olmadan çalıştır."
        satir = getattr(e, "lineno", None)
        raise CalismaZamaniHatasi(
            mesaj, satir=satir_haritasi.get(satir) if satir else None, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
        ) from None


def petek_hatasi_yap(e, ana):
    """Çevrilmiş koddan çıkan istisnayı Petek hatasına çevirir (PetekHatasi'nın yalnız eksik konumunu tamamlar). ana: ana
    programın çalışma ortamı (_p). Konum ve ad önerileri hatanın oluştuğu dosyadan gelir; yorumlayıcıdaki gibi, kovan
    işlevindeki hata kovanın satırını gösterir."""
    if isinstance(e, PetekHatasi):
        nokta = getattr(e, "nokta", None)
        if nokta is not None:  # x.ad hatasının ipucu ancak gösterilirken hesaplanır (yorumlayici._nokta_ipucu)
            ad, alici, cagri_mi = nokta
            gorunen = _gorunen_degerler(e.__traceback__, _hata_yeri(e.__traceback__)[1] or ana)
            e.ipucu = _c.nokta_hatasi_ipucu(ad, alici, gorunen, cagri_mi)
        return _konumu_tamamla(e, None, ana.dosya_adi, ana.kaynak_kod)
    tb = e.__traceback__
    p_satir, yer = _hata_yeri(tb)
    yer = yer or ana
    konum = dict(satir=p_satir, dosya_adi=yer.dosya_adi, kaynak_kod=yer.kaynak_kod)

    if isinstance(e, NameError):
        ad = getattr(e, 'name', None)
        if not ad:
            m = re.search(r"name '([^']+)' is not defined", str(e))
            if not m:
                m = re.search(r"free variable '([^']+)'", str(e))
            if not m:
                m = re.search(r"cannot access (?:free variable |local variable )?'([^']+)'", str(e))
            if not m:
                m = re.search(r"'([^']+)'", str(e))
            ad = m.group(1) if m else "bilinmeyen"
        ad_orig = guvensiz_ad_orijinal(ad)
        cagri_mi = (p_satir, ad_orig) in yer.cagri_hedef_adlari
        adaylar = [guvensiz_ad_orijinal(k) for k in yer.modul_sozluk.keys() if not k.startswith("_")]
        adaylar += sorted((_yerel_adlar_bul(tb) | _yakala_adaylari(tb)) - set(adaylar))
        return tanimsiz_ad_hatasi(ad_orig, adaylar, cagri_mi=cagri_mi, uye_ipucu=_uye_ipucu_bul(tb, ad_orig), **konum)

    if isinstance(e, ZeroDivisionError):
        return CalismaZamaniHatasi("Sıfıra bölme hatası: Bir sayı 0'a bölünemez.", **konum)

    # Değiştirilemeyen anahtar hatası buraya yalnız yerel sözlük sabiti/kurucusundan gelir (öbür yollar _c'de)
    anahtar_hatasi = isinstance(e, TypeError) and str(e).startswith("unhashable type")
    return ic_hata_isaretle(CalismaZamaniHatasi(
        istisna_turkce(e),
        ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır." if anahtar_hatasi else None,
        **konum
    ), e)


def cevir_ve_calistir(kaynak_kod, dosya_adi="<kod>", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None, ortam_dondur=False):
    """Petek kaynak kodunu Python'a çevirir ve çalıştırır; hataları yakalayıp Petek biçiminde fırlatır."""
    cevirici = PythonCevirici(
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        uyari_akisi=uyari_akisi,
        guvenli_mod=guvenli_mod,
        zaman_siniri=zaman_siniri
    )
    code_obj = _programi_derle(cevirici, *_ayristir(kaynak_kod, dosya_adi))
    modul_globals = cevirici.hazirla_ortam()
    _p = modul_globals["_p"]
    _p.ana_programi_kaydet()
    basarili = False
    try:
        # Büyük veri yığını parçasında: özyineleme parça sınırında gidip gelip bellek eşlemesin (calisma)
        genis_veri_yigininda(exec, code_obj, modul_globals)
        basarili = True
    except Exception as e:
        raise petek_hatasi_yap(e, _p) from None
    finally:
        _p.ana_programi_bitir(basarili=basarili)
    return modul_globals if ortam_dondur else None
