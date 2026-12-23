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
import unicodedata
import traceback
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
    KURUCU_ADLARI,
)
from petek.hata import PetekHatasi, CalismaZamaniHatasi, DogrulamaHatasi, ZamanAsimiHatasi, istisna_turkce, ic_hata_mi, ic_hata_isaretle
from petek.yerlesik import (
    varsayilan_ortami_olustur, turkce_tur_adi, YERLESIK_PARAMETRELERI, _VARSAYILAN_YOK,
    GUVENLI_MODDA_KAPALI, _YERLESIK_ADLAR, yerlesik_kopya, _YERLESIK_BASLANGIC
)
from petek.calisma import (
    AriGorevi, PetekKuyrugu, _kalan_sure, SistemSonuc, sonuc_turlerini_ayir,
    parametreleri_bagla as _p_parametreleri_bagla, kurucu_alanlari_bagla,
    tanimsiz_ad_hatasi, kapali_islev, kisitlamalari_uygula, kapsam_uyarisi_yaz, modul_yukle, genis_veri_yigininda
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
        return f"<bağlı metot {getattr(self.islev, '__name__', 'metot')}>"


class _p_OrnekNesnesi:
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
        raise _c.nitelik_bulunamadi_hatasi(self.kalip.ad, ad, mevcut, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)

    def nitelik_ata(self, ad, deger):
        self.nitelikler[ad] = deger
        return deger

    def __eq__(self, other):
        if self is other:
            return True
        if type(other) is not _p_OrnekNesnesi:
            return False
        return self.kalip is other.kalip and self.nitelikler == other.nitelikler

    def __hash__(self):
        # Değişebilir: küme elemanı ya da sözlük anahtarı olamaz. Yerel sözlük sabiti/kurucusu bu hatayı
        # doğrudan verir; ileti yorumlayıcıdaki gibi kalıbın adını taşısın (hücre<Ad>).
        raise TypeError(f"unhashable type: '{turkce_tur_adi(self)}'")

    def __repr__(self):
        alanlar = [f"{k}={_c.deger_temsil(v)}" for k, v in self.nitelikler.items()]
        return f"{self.kalip.ad}({', '.join(alanlar)})"


class _p_KalipNesnesi:
    """Petek kalıp tanımı nesnesi."""
    def __init__(self, ad, alan_adlari, alan_kurucu_fn, metotlar, dosya_adi="<kod>", kaynak_kod=""):
        self.ad = ad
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
    sarmal._petek_islev = True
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
                ipucu="Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."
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


def _p_cagir(hedef, hedef_adi, args, adli_args=None, satir=0, dosya_adi="<kod>", kaynak_kod="", yerlesik_param_ara=True, alici_adi=None, ortam=None, nitelik_mi=False):
    """İşlev çağırma denetleyicisi. nitelik_mi: hedef bir nitelik değeridir (x.ad(), 'ince(x.ad)'), düz ad değil."""
    if isinstance(hedef, _p_OrtaklikIslevi):
        return _p_ortaklik_islev_cagir(
            hedef.hedef_adi, hedef.kok, hedef.kok_fn, list(args), adli_args=adli_args,
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ufcs=False, ortam=ortam
        )
    if not callable(hedef):
        raise CalismaZamaniHatasi(
            f"'{hedef_adi}' bir işlev değildir ({turkce_tur_adi(hedef)} türünde).",
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu=_c.islev_degil_ipucu(None if nitelik_mi else hedef_adi)
        )

    adli_args = adli_args or []
    if hasattr(hedef, "_petek_islev") or isinstance(hedef, _p_KalipNesnesi):
        # Kullanıcı işlevi / kalıbı: yorumlayıcıdaki gibi hata, oluştuğu iç düğümün satırında kalır;
        # konumsuz hataya çağrı satırı yazılmaz (cevir_ve_calistir en içteki çevrilmiş satırı eşler).
        try:
            return hedef(*args, _adli_argumanlar=adli_args, _satir=satir)
        except RecursionError:
            raise CalismaZamaniHatasi(
                f"'{hedef_adi}' işlevi kendini çok fazla çağırdı, program durduruldu.",
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu="Durma koşulu eksik olabilir mi? Özyinelemeli işlev, kendini yeniden çağırmadan önce bir taban koşulu (örneğin n <= 1) içermelidir."
            ) from None
    kod_nesnesi = getattr(hedef, "__code__", None)
    if kod_nesnesi is not None and kod_nesnesi.co_filename == dosya_adi and getattr(hedef, "__name__", "") == "<lambda>":
        # Varsayılansız kısa işlev (=>) düz Python lambda'sına çevrilir; yorumlayıcıdaki 'isimsiz'
        # kullanıcı işlevi gibi davranmalı: parametre hataları onun iletisiyle, gövde hataları kendi satırında.
        n = kod_nesnesi.co_argcount
        if adli_args or len(args) != n:
            parametreler = [guvensiz_ad_orijinal(v) for v in kod_nesnesi.co_varnames[:n]]
            baglanan = _p_parametreleri_bagla(
                "isimsiz", parametreler, {}, args, adli_args,
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, is_kalip=False,
            )
            args = [baglanan[p] for p in parametreler]
        try:
            return hedef(*args)
        except RecursionError:
            raise CalismaZamaniHatasi(
                f"'{hedef_adi}' işlevi kendini çok fazla çağırdı, program durduruldu.",
                satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu="Durma koşulu eksik olabilir mi? Özyinelemeli işlev, kendini yeniden çağırmadan önce bir taban koşulu (örneğin n <= 1) içermelidir."
            ) from None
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
                raise _c.yerlesik_cagri_hatasi_isle(
                    hedef, hedef_adi, sirali, kwargs={}, te=te,
                    satir=satir, sutun=0, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                    alici_ifadesi=alici_adi
                ) from None

        # Standart Python callable
        kwargs = {}
        for k, v, _, _ in adli_args:
            kwargs[guvenli_ad(k)] = v
        try:
            return hedef(*args, **kwargs)
        except TypeError as te:
            raise _c.yerlesik_cagri_hatasi_isle(
                hedef, hedef_adi, args, kwargs, te=te,
                satir=satir, sutun=0, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                alici_ifadesi=alici_adi
            ) from None

    except RecursionError:
        mesaj, ipucu = _c.derinlik_siniri_iletisi(hedef_adi)
        raise CalismaZamaniHatasi(mesaj, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ipucu=ipucu) from None
    except PetekHatasi as ph:
        if ph.satir is None or ph.satir == 0:
            ph.satir = satir
        if not ph.dosya_adi or ph.dosya_adi == "<kod>":
            ph.dosya_adi = dosya_adi
        if not ph.kaynak_kod:
            ph.kaynak_kod = kaynak_kod
        raise ph


def _p_cagrilabilir(hedef, hedef_adi, satir=0, dosya_adi="<kod>", kaynak_kod=""):
    """Çağrının hedefi argümanlar hesaplanmadan önce denetlenir (yorumlayıcıdaki sıra): çağrılamıyorsa argümanların yan
    etkileri ve hataları görünmeden durulur. Çevirici bu denetimi yalnız yeniden bağlanabilen adlarda ve ad olmayan
    hedeflerde üretir (bkz. _yeniden_baglanan_adlar). Ortaklık sarmalayıcısını _p_cagir çözer."""
    if callable(hedef) or isinstance(hedef, _p_OrtaklikIslevi):
        return hedef
    raise CalismaZamaniHatasi(
        f"'{hedef_adi}' bir işlev değildir ({turkce_tur_adi(hedef)} türünde).",
        satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
        ipucu=_c.islev_degil_ipucu(hedef_adi)
    )


class _p_NitelikPlani:
    """x.ad(...)'da ad x'in niteliği değilse çözümün sonucu (UFCS ya da ortaklık); bkz. _p_nitelik_hedef."""
    __slots__ = ("tur", "fn", "alici", "kok")

    def __init__(self, tur, fn, alici, kok=None):
        self.tur = tur  # "ufcs", "ortaklik_alan", "ortaklik_islev"
        self.fn = fn
        self.alici = alici
        self.kok = kok


def _p_nitelik_hedef(alici, ad, ufcs_bulucu, satir=0, dosya_adi="<kod>", kaynak_kod="", alici_adi=None, kok_bulucu=None):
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
        raise CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; {alici_str}["{ad}"](...) yaz.',
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu="Sözlükte nokta çağrısı yalnızca yerleşik veya tanımlı işlevler (UFCS) içindir."
        )

    try:
        hedef = _c.nitelik_al(alici, ad)
    except CalismaZamaniHatasi as nitelik_hatasi:
        try:
            ufcs_fn = ufcs_bulucu()
        except NameError:
            ufcs_fn = None
        if ufcs_fn is not _P_YOK and callable(ufcs_fn):
            return _p_NitelikPlani("ufcs", ufcs_fn, alici)
        kok = _c.ortaklik_koku(ad)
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
        if ad == "eklen":
            raise _c.tanimsiz_ad_hatasi(
                ad, satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, cagri_mi=True
            )
        if nitelik_hatasi.satir is None or nitelik_hatasi.satir == 0:
            nitelik_hatasi.satir = satir
        if not nitelik_hatasi.dosya_adi or nitelik_hatasi.dosya_adi == "<kod>":
            nitelik_hatasi.dosya_adi = dosya_adi
        if not nitelik_hatasi.kaynak_kod:
            nitelik_hatasi.kaynak_kod = kaynak_kod
        raise nitelik_hatasi
    if not callable(hedef):
        raise CalismaZamaniHatasi(
            f"'{ad}' bir işlev değildir ({turkce_tur_adi(hedef)} türünde).",
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu=_c.islev_degil_ipucu()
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
        raise CalismaZamaniHatasi(
            f'Sözlükte nokta erişimi desteklenmiyor; {alici_str}["{ad}"] yaz.',
            satir=satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu="Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."
        )
    try:
        return _c.nitelik_al(nesne, ad)
    except CalismaZamaniHatasi as e:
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
            ipucu="Nokta erişimi yalnızca kalıp alanları, metotlar ve modüller içindir."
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


def _p_yikici_cagir(nesne):
    """Süresince bloğu çıkışında nesnenin bırakılınca/birakilinca veya kapat metodunu çağırır."""
    if isinstance(nesne, _p_OrnekNesnesi):
        for y_ad in ("bırakılınca", "birakilinca"):
            if y_ad in nesne.kalip.metotlar:
                _p_BagliMetot(nesne, nesne.kalip.metotlar[y_ad])()
                return
    elif hasattr(nesne, "kapat") and callable(nesne.kapat):
        nesne.kapat()


def _alt_modul_calistir(bulunan, kaynak):
    modul_cevirici = PythonCevirici(dosya_adi=bulunan, kaynak_kod=kaynak)
    py_kod, _ = modul_cevirici.cevir_metin(kaynak)
    modul_globals = modul_cevirici.hazirla_ortam()
    baslangic = dict(modul_globals)
    code_obj = compile(py_kod, bulunan, "exec")
    exec(code_obj, modul_globals)
    sonuc = {}
    for k, v in modul_globals.items():
        if k in ("__builtins__", "_p", "_c", "__name__", "__file__", "__doc__"):
            continue
        if k.startswith("_pvar_"):
            orijinal_ad = guvensiz_ad_orijinal(k)
            sonuc[orijinal_ad] = v
        elif k not in baslangic or baslangic[k] is not v:
            if not k.startswith("_"):
                sonuc[k] = v
    return sonuc


def _p_modul_kullan(hedef_str, globals_dict, satir=0, dosya_adi="<kod>", kaynak_kod="", guvenli_mod=False, bitis_zamani=None, sutun=0, iceri_aktar=True, sabit_denetle=None):
    """'kullan' deyimini yürütür (sabit_denetle(ad): yorumlayıcıdaki gibi sabitin üzerine ad bağlanmasını reddeder)."""
    modul_sozluk, baglanacak_adlar = modul_yukle(
        hedef=hedef_str,
        alt_calistir_fn=_alt_modul_calistir,
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        satir=satir,
        sutun=sutun,
        guvenli_mod=guvenli_mod,
        bitis_zamani=bitis_zamani,
    )
    if iceri_aktar:
        if sabit_denetle is not None:
            for ad in [*modul_sozluk.keys(), *baglanacak_adlar]:
                sabit_denetle(ad)
        for k, v in modul_sozluk.items():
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
    def __init__(self, dosya_adi="<kod>", kaynak_kod="", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None):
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
        self.uyari_akisi = uyari_akisi
        self.guvenli_mod = guvenli_mod
        self.zaman_siniri = zaman_siniri
        self.bitis_zamani = time.monotonic() + zaman_siniri if zaman_siniri is not None else None
        self.verilen_uyarilar = set()
        self.sabitler = set()
        self.modul_sozluk = None
        self.yerlesik_baslangic = {}
        # 'örnekler:' blokları: (işlev adı, sıra, satır, sol/ifade thunk'ı, sağ thunk ya da None); 'petek test' çalıştırır
        self.ornekler = []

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

    def golge_uyarisi(self, ad, anahtar, satir):
        """Gölgelenen ad yerel bildirilmeden düz atanıyor: dıştaki değişken varsa uyarır (yorumlayıcının
        _kapsam_uyarisi_denetle kuralı; ilk hâlindeki yerleşik dıştaki değişken sayılmaz)."""
        if anahtar not in self.modul_sozluk:
            return
        if ad in self.yerlesik_baslangic and self.modul_sozluk[anahtar] is self.yerlesik_baslangic[ad]:
            return
        self.kapsam_uyarisi(ad, satir)

    def sabit_tanimla(self, ad):
        self.sabitler.add(ad)

    def sabit_denetle_kume(self, kume, ad, satir=0, sutun=0):
        if ad in kume:
            raise CalismaZamaniHatasi(
                f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                satir=satir, sutun=sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Sabit olarak tanımlanan değerler sabittir."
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
        )

    def sozlesme_hatasi(self, mesaj=None, satir=0, sutun=0):
        if mesaj is None:
            metin = "Sözleşme sağlanmadı."
        elif isinstance(mesaj, str):
            metin = mesaj
        else:
            metin = _c.metne(mesaj)
        raise DogrulamaHatasi(
            metin, satir=satir, sutun=sutun,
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
        self.global_bildirilenler = set()
        self.nonlocal_bildirilenler = set()
        self.uyari_verilecekler = set()
        self.degisken_bildirimleri = set()  # yalnız 'değişken x' / 'sabit x'
        self.diger_tanimlar = set()         # işlev/kalıp adı, yakala, süresince, kullan takma adı
        self.yerel_sabitler = set()         # bu kapsamda 'sabit' olarak bildirilen adlar
        self.sabit_kume_adi = None          # işlev/metot yerel sabit kümesi Python adı (_p_sab_N)
        self.hedef_kapsamlar = {}           # düz atama/döngü ad -> atamanın hedeflediği üst _Kapsam
        self.golge = {}                     # gölgeleyen yerel ad -> Python adı (_pg_x); bkz. _golge_analizi
        self.golge_kuresel = set()          # bildirimden önce dıştakine yazılabilen gölge adlar ('global')
        if ebeveyn is not None:
            ebeveyn.cocuklar.append(self)


class _KapsamAnalizcisi:
    """AST'yi tarayarak fonksiyon içi atamaların global/nonlocal durumlarını belirler."""
    def __init__(self):
        self.kok_kapsam = _Kapsam("MODUL")
        self.mevcut = self.kok_kapsam
        self.islev_kapsamlari = {}  # IslevTanimDugumu -> _Kapsam
        self.sabit_adlar = set()    # Programda 'sabit' olarak bildirilen adlar
        # Gölge analizi sonuçları (id(düğüm) ile): (gölge Python adı, koşullu mu, dıştaki Python adı)
        self.golge_okumalar = {}    # id(DegiskenDugumu | NitelikErisimDugumu) -> (_pg_x, koşullu, x)
        self.ortaklik_kok_okumalar = {}  # id(IslevCagrisiDugumu) -> (_pg_kok, koşullu, kok)
        self.golge_yazmalar = {}    # id(atama/döngü düğümü) -> {ad: (_pg_x, koşullu, x)}
        self.golge_bildirimler = {} # id(DegiskenTanimDugumu) -> _pg_x
        self.golge_ret = None       # (satır, sütun, ileti[, ipucu]): --hızlı'da desteklenmeyen kullanım
        # 'yakala h' hata değişkeni bloğa yereldir (bkz. _YakalaGezici): blokta ayrı bir Python adına eşlenir
        self.yakala_adlari = {}     # id(DeneDugumu) -> hata değişkeninin Python adı (_pyk1_h)
        self.yakala_yazmalar = {}   # id(AtamaDugumu) -> o Python adı (yakala bloğunda hata değişkenine atama)
        self._yakala_aktif = frozenset()  # analiz sırasında: içinde bulunulan yakala bloklarının hata adları

    def analiz_et(self, ast):
        self._ziyaret(ast)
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
            else:
                self._ziyaret(dugum.hedef)
            self._ziyaret(dugum.deger)

        elif isinstance(dugum, (IcinDugumu, HerDugumu)):
            ad1 = getattr(dugum, "degisken_adi", None)
            if ad1:
                self.mevcut.atamalar.add(ad1)
            ad2 = getattr(dugum, "degisken_adi2", None)
            if ad2:
                self.mevcut.atamalar.add(ad2)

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
            for v in dugum.varsayilanlar.values():
                if isinstance(v, Dugum):
                    self._ziyaret(v)

            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            for p in dugum.parametreler:
                yeni.acik_tanimlar.add(p)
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
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            for p in dugum.parametreler:
                yeni.acik_tanimlar.add(p)
            self.islev_kapsamlari[dugum] = yeni

            eski = self.mevcut
            self.mevcut = yeni
            self._ziyaret(dugum.govde)
            self.mevcut = eski

        elif isinstance(dugum, KalipTanimDugumu):
            self.mevcut.acik_tanimlar.add(dugum.ad)
            self.mevcut.diger_tanimlar.add(dugum.ad)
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
            # Hata değişkeni yakala bloğuna yereldir (yorumlayici.YakalaOrtami): ona bloktaki atamalar bu kapsamın
            # ataması sayılmaz (global/nonlocal bildirimi ve kapsam uyarısı doğurmaz); çeviride ayrı ada eşlenir
            eski_yakala = self._yakala_aktif
            if dugum.hata_degiskeni:
                self._yakala_aktif = eski_yakala | {dugum.hata_degiskeni}
            for d in dugum.yakala_govde:
                self._ziyaret(d)
            self._yakala_aktif = eski_yakala

        elif isinstance(dugum, SuresinceDugumu):
            self._ziyaret(dugum.kaynak)
            self.mevcut.acik_tanimlar.add(dugum.ad)
            self.mevcut.diger_tanimlar.add(dugum.ad)
            for d in dugum.govde:
                self._ziyaret(d)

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
            yeni.acik_tanimlar.add(dugum.degisken_adi)
            eski = self.mevcut
            self.mevcut = yeni
            if dugum.kosul is not None:
                self._ziyaret(dugum.kosul)
            self._ziyaret(dugum.ifade)
            self.mevcut = eski
        elif isinstance(dugum, SozlukUreticiDugumu):
            self._ziyaret(dugum.koleksiyon)
            yeni = _Kapsam("ISLEV", ebeveyn=self.mevcut)
            yeni.acik_tanimlar.add(dugum.degisken_adi)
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

    def _cozumle(self, kapsam):
        """Kapsamdaki atamaları inceleyerek global/nonlocal bağlamlarını kurar."""
        if kapsam.tur == "ISLEV":
            for ad in kapsam.atamalar:
                if ad in kapsam.acik_tanimlar:
                    continue  # yerel açık tanım

                # Üst kapsamlarda var mı?
                ust = kapsam.ebeveyn
                hedef_ust = None
                while ust is not None:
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
                    if hedef_ust.tur == "MODUL":
                        kapsam.global_bildirilenler.add(ad)
                    else:
                        kapsam.nonlocal_bildirilenler.add(ad)

    @staticmethod
    def _dista_tanimli_mi(kapsam, ad):
        ust = kapsam.ebeveyn
        while ust is not None:
            if ad in ust.acik_tanimlar or ad in ust.atamalar:
                return True
            ust = ust.ebeveyn
        return False

    def _golge_analizi(self):
        """'değişken x' ile dıştaki (küresel ya da yerleşik) x'i gölgeleyen işlevde, yerel kesin bildirilmeden
        önceki kullanımlar. Yorumlayıcıda yerel bildirilene dek x dıştakini gösterir: okuma dıştakini okur, düz
        atama ve döngü dıştakine yazar (dıştaki yoksa yerel oluşur). Python'da ise x bütün işlevde yerel olurdu
        (okuma 'tanımlanmamış' hatası, yazma sessizce yerele). Böyle adlar ayrı bir yerelle (_pg_x, başta _p_YOK)
        çevrilir. Yalnız üst düzey işlev ve metotlarda; iç içe işlevde ya da iç işlevden yazmada çeviri açıkça
        reddedilir. Bütün kullanımları bildirimden sonra gelen adların çevirisi değişmez."""
        for dugum, kapsam in self.islev_kapsamlari.items():
            if not isinstance(dugum, IslevTanimDugumu):
                continue
            adaylar = {
                ad for ad in kapsam.degisken_bildirimleri - set(dugum.parametreler) - kapsam.diger_tanimlar - {"bu", "kendisi"}
                if ad in _YERLESIK_ADLAR or self._dista_tanimli_mi(kapsam, ad)
            }
            if not adaylar:
                continue
            gezici = _GolgeGezici(self, adaylar)
            gezici.blok(dugum.govde, frozenset(), frozenset(), False)
            kosullular = [(d, ad) for d, ad, kosullu in gezici.okumalar + gezici.yazmalar if kosullu]
            golgeler = {ad for _d, ad in kosullular}
            if not golgeler:
                continue
            ic_yazmalar = [(d, ad) for d, ad in gezici.ic_yazmalar if ad in golgeler]
            if kapsam.ebeveyn is not self.kok_kapsam or ic_yazmalar:
                if self.golge_ret is None:
                    if ic_yazmalar:
                        d, ad = ic_yazmalar[0]
                        neden = (f"iç içe bir işlev, dıştaki işlevde 'değişken {ad}' bildiriminden önce de kullanılan "
                                 f"'{ad}' değişkenine yazıyor")
                    else:
                        d, ad = min(kosullular, key=lambda t: (getattr(t[0], "satir", 0) or 0, getattr(t[0], "sutun", 0) or 0))
                        neden = f"'{ad}' iç içe bir işlevde 'değişken {ad}' bildiriminden önce dıştaki '{ad}' olarak kullanılıyor"
                    self.golge_ret = (getattr(d, "satir", 0) or 0, getattr(d, "sutun", 0) or 0, neden)
                continue
            for ad in golgeler:
                kapsam.golge[ad] = "_pg_" + guvenli_ad(ad)
            for d, ad, kosullu in gezici.okumalar:
                if ad in golgeler:
                    if isinstance(d, tuple) and len(d) == 2 and d[1] == "ortaklik_kok":
                        self.ortaklik_kok_okumalar[id(d[0])] = (kapsam.golge[ad], kosullu, guvenli_ad(ad))
                    else:
                        self.golge_okumalar[id(d)] = (kapsam.golge[ad], kosullu, guvenli_ad(ad))
            for d, ad, kosullu in gezici.yazmalar:
                if ad in golgeler:
                    self.golge_yazmalar.setdefault(id(d), {})[ad] = (kapsam.golge[ad], kosullu, guvenli_ad(ad))
                    if kosullu:
                        kapsam.golge_kuresel.add(ad)
            for d in gezici.bildirimler:
                if d.ad in golgeler:
                    self.golge_bildirimler[id(d)] = kapsam.golge[d.ad]


class _GolgeGezici:
    """Bir işlev gövdesinde aday adların kullanımlarını, o noktada yerelin kesin bildirilmiş olup olmadığıyla
    toplar (A kümesi: dallarda kesişim; döngü gövdesindeki bildirimler döngüden sonraya taşınmaz). İç içe
    işlev ve kısa işlev gövdeleri oluşturuldukları noktadaki A ile değerlendirilir (yerel bildirimi geri
    alınamaz; sonradan çağrılsalar da en az o kadarı bildirilmiştir). Erişilemeyen deyimler de gezilir:
    çeviride hepsi yazılır ve adın her kullanımı aynı Python adına eşlenmelidir."""

    def __init__(self, analizci, adaylar):
        self.analizci = analizci
        self.adaylar = adaylar
        self.okumalar = []     # (DegiskenDugumu, ad, koşullu)
        self.yazmalar = []     # (AtamaDugumu | IcinDugumu | HerDugumu, ad, koşullu)
        self.bildirimler = []  # DegiskenTanimDugumu
        self.ic_yazmalar = []  # (düğüm, ad): iç içe işlevden bu işlevin yereline yazma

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
        if not self._aday(ad, bagli):
            return
        if ic:
            self.ic_yazmalar.append((d, ad))
        else:
            self.yazmalar.append((d, ad, ad not in A))

    def _ic_islev(self, d, A, bagli):
        k = self.analizci.islev_kapsamlari.get(d)
        ic_bagli = set(bagli) | set(d.parametreler) | {"bu", "kendisi"}
        if k is not None:
            ic_bagli |= k.acik_tanimlar
            ic_bagli |= k.atamalar - k.global_bildirilenler - k.nonlocal_bildirilenler
        for v in (d.varsayilanlar or {}).values():
            self.ifade(v, A, bagli, True)
        self.blok(d.govde, A, frozenset(ic_bagli), True)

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
                self._yaz(d, d.hedef.ad, A, bagli, ic)
                return A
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
            self._yaz(d, d.degisken_adi, A, bagli, ic)
            self.blok(d.govde, A, bagli, ic)
            return A
        if isinstance(d, HerDugumu):
            self.ifade(d.dizi_ifadesi, A, bagli, ic)
            for ad in (d.degisken_adi, d.degisken_adi2):
                if ad:
                    self._yaz(d, ad, A, bagli, ic)
            self.blok(d.govde, A, bagli, ic)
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
            return self.blok(d.govde, A, bagli, ic)
        if isinstance(d, IslevTanimDugumu):
            self._ic_islev(d, A, bagli)
            return A
        if isinstance(d, KalipTanimDugumu):
            alan_adlari = set()
            for a in d.alanlar:
                h = a.hedef if isinstance(a, AtamaDugumu) else (a.ifade if isinstance(a, IfadeDeyimiDugumu) else a)
                ad = getattr(h, "ad", None)
                if ad:
                    alan_adlari.add(ad)
            alan_bagli = bagli | alan_adlari
            for a in d.alanlar:
                self.ifade(getattr(a, "deger", None), A, alan_bagli, True)
            for m in d.metotlar:
                self._ic_islev(m, A, bagli)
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
                self.okumalar.append((e, e.ad, e.ad not in A))
            return
        if isinstance(e, KisaIslevDugumu):
            for v in (getattr(e, "varsayilanlar", None) or {}).values():
                self.ifade(v, A, bagli, True)
            self.ifade(e.govde, A, bagli | frozenset(e.parametreler), True)
            return
        if isinstance(e, ListeUreticiDugumu):
            self.ifade(e.koleksiyon, A, bagli, ic)
            ic_bagli = bagli | {e.degisken_adi}
            self.ifade(e.kosul, A, ic_bagli, ic)
            self.ifade(e.ifade, A, ic_bagli, ic)
            return
        if isinstance(e, SozlukUreticiDugumu):
            self.ifade(e.koleksiyon, A, bagli, ic)
            ic_bagli = bagli | {e.degisken_adi}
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
                    self.okumalar.append((e.hedef, e.hedef.nitelik, e.hedef.nitelik not in A))
                kok = _c.ortaklik_koku(e.hedef.nitelik)
                if kok is not None and self._aday(kok, bagli):
                    self.okumalar.append(((e, "ortaklik_kok"), kok, kok not in A))
            elif isinstance(e.hedef, DegiskenDugumu):
                kok = _c.ortaklik_koku(e.hedef.ad)
                if kok is not None and self._aday(kok, bagli):
                    self.okumalar.append(((e, "ortaklik_kok"), kok, kok not in A))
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


class _YakalaGezici:
    """'yakala h' bloğunun hata değişkeni bloğa yereldir (yorumlayici.YakalaOrtami): dıştaki aynı adlı değişkene
    dokunmaz, bloktan sonra görünmez ve bloğun her çalışmasında yeniden bağlanır. Çeviride yalnız kendi bloğunda
    ayrı bir Python adına (_pyk1_h) eşlenir: okumalar golge_okumalar / ortaklik_kok_okumalar'a (koşulsuz),
    atamalar yakala_yazmalar'a yazılır. Açıkça reddedilenler: bloktaki iç işlev, kısa işlev, kalıp ya da varsayılan
    değer hata değişkenine erişirse (yorumlayıcıda her çalışmanın kendi değerini yakalar, Python'da bütün
    çalışmalar tek değişkeni paylaşırdı) ve blokta hata değişkeniyle aynı adla yeni bildirim yapılırsa.
    esle: bu işlev düzeyindeki etkin hata adları (ad -> Python adı); dis: dış düzeydekiler (erişim reddedilir)."""

    _ERISIM_IPUCU = ("Yorumlayıcıda bu işlev bloğun o çalışmasındaki iletiyi saklar; programı yorumlayıcıyla "
                     "çalıştır (petek program.bal).")
    _BILDIRIM_IPUCU = "Bu bildirime başka bir ad ver ya da programı yorumlayıcıyla çalıştır (petek program.bal)."

    def __init__(self, analizci):
        self.analizci = analizci
        self.sayac = 0

    def _ret(self, d, neden, ipucu):
        if self.analizci.golge_ret is None:
            self.analizci.golge_ret = (getattr(d, "satir", 0) or 0, getattr(d, "sutun", 0) or 0, neden, ipucu)

    def _bildirim(self, d, ad, esle, dis, tur):
        if ad and (ad in esle or ad in dis):
            self._ret(d, f"'yakala {ad}' bloğunda hata değişkeniyle aynı adlı yeni bir {tur} bildiriliyor",
                      self._BILDIRIM_IPUCU)

    def _oku(self, d, ad, esle, dis, kayit, anahtar):
        if ad in esle:
            kayit[anahtar] = (esle[ad], False, guvenli_ad(ad))
        elif ad in dis:
            self._ret(d, f"'yakala {ad}' bloğunda tanımlanan bir iç işlev ya da kısa işlev hata değişkenini kullanıyor",
                      self._ERISIM_IPUCU)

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
        self.blok(d.govde, {}, self._disarida(esle, dis, d.parametreler))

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
            self.blok(d.govde, esle, dis)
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
            self.blok(d.govde, esle, dis)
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
                self.sayac += 1
                yk = f"_pyk{self.sayac}_{guvenli_ad(ad)}"
                self.analizci.yakala_adlari[id(d)] = yk
                self.blok(d.yakala_govde, {**esle, ad: yk}, frozenset(dis) - {ad})
            else:
                self.blok(d.yakala_govde, esle, dis)
            return
        if isinstance(d, SuresinceDugumu):
            self.ifade(d.kaynak, esle, dis)
            self._bildirim(d, d.ad, esle, dis, "süresince değişkeni")
            self.blok(d.govde, esle, dis)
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
            for v in (getattr(e, "varsayilanlar", None) or {}).values():
                self.ifade(v, {}, self._disarida(esle, dis))
            self.ifade(e.govde, {}, self._disarida(esle, dis, e.parametreler))
            return
        if isinstance(e, (ListeUreticiDugumu, SozlukUreticiDugumu)):
            self.ifade(e.koleksiyon, esle, dis)
            ic_esle = {k: v for k, v in esle.items() if k != e.degisken_adi}
            ic_dis = frozenset(dis) - {e.degisken_adi}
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

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None):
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

    def _secim_kosulu(self, hedef_var, desen):
        """Seçim dalı deseni için Python koşul kodu (desenler sırayla, ilk eşleşmede durur)."""
        parcalar = []
        for tek in secim_desenleri(desen):
            if isinstance(tek, AralikDeseniDugumu):
                bas = self._ifade_uret(tek.baslangic)
                bit = self._ifade_uret(tek.bitis)
                parcalar.append(f"_c.secim_aralik_eslesir_mi({hedef_var}, {bas}, {bit})")
            else:
                parcalar.append(f"({hedef_var} == {self._ifade_uret(tek)})")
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

    def hazirla_ortam(self):
        """Çevrilmiş kodun çalışacağı modül ortamını ve yerleşikleri hazırlar."""
        _p = _P_CalismaOrtami(
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            uyari_akisi=self.uyari_akisi,
            guvenli_mod=self.guvenli_mod,
            zaman_siniri=self.zaman_siniri
        )
        ortam = {
            "__name__": "__main__",
            "__file__": self.dosya_adi,
            "__builtins__": {"__build_class__": __build_class__},
            "_p": _p,
            "_c": _c,
            "_p_YOK": _P_YOK,
            "_p_yakala_araliklari": tuple(self.yakala_araliklari),
        }
        _p.modul_sozluk = ortam

        # Yerleşik Petek işlevlerini modül düzeyine yükle
        yerlesikler = varsayilan_ortami_olustur()
        kisitlamalari_uygula(yerlesikler, guvenli_mod=self.guvenli_mod, bitis_zamani=_p.bitis_zamani)
        _p.yerlesik_baslangic = dict(yerlesikler)

        for ad, deger in yerlesikler.items():
            ortam[ad] = deger

        return ortam

    def cevir_metin(self, kaynak_kod):
        """Metin halindeki Petek kodunu sözcük ve sözdizim çözümleyiciden geçirip çevirir."""
        cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=self.dosya_adi)
        kaynak_kod = cozumleyici.kaynak_kod
        self.kaynak_kod = kaynak_kod
        belirtecler = cozumleyici.belirtecleri_al()
        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=self.dosya_adi, kaynak_kod=kaynak_kod)
        ast = ayristirici.ayristir()
        return self.cevir(ast)

    def cevir(self, ast):
        """AST'yi Python koduna çevirir; (python_kodu, satir_haritasi) döndürür."""
        _c.bos_aralik_taramasi(ast, dosya_adi=self.dosya_adi, uyari_akisi=self.uyari_akisi)
        self.satirlar = []
        self.satir_haritasi = {}
        self.girinti = 0

        # Kapsam analizini çalıştır
        self.kapsam_analizcisi = _KapsamAnalizcisi()
        self.kapsam_analizcisi.analiz_et(ast)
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
        self._satir_ekle("globals().update(_hbo(__file__ if '__file__' in locals() else '<kod>'))")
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
                if self.mevcut_kapsam and d.hedef.ad in self.mevcut_kapsam.uyari_verilecekler:
                    self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.hedef.ad)}, {satir})", petek_satir=satir)

                golge = self._golge_yazma(d, d.hedef.ad)
                if golge is not None and golge[1]:
                    gad, _k, kad = golge
                    if d.islec == "=":
                        self._golge_ata_satirlari(d.hedef.ad, gad, kad, val, satir, sutun)
                    else:
                        # Eski değer yerelden ya da (yerel yoksa) dıştakinden okunur ve oraya yazılır
                        op = d.islec[:-1]
                        yerel_sabit = self._sabit_denetle_kodu(d.hedef.ad, satir, sutun, yalniz_mevcut=True)
                        kuresel_sabit = self._kuresel_sabit_denetle_kodu(d.hedef.ad, satir, sutun)
                        self._satir_ekle(f"if {gad} is not _p_YOK:", petek_satir=satir)
                        self.girinti += 1
                        self._satir_ekle(f"_pg_deger = _c.islem({gad}, {repr(op)}, {val})", petek_satir=satir)
                        if yerel_sabit:
                            self._satir_ekle(yerel_sabit, petek_satir=satir)
                        self._satir_ekle(f"{gad} = _pg_deger", petek_satir=satir)
                        self.girinti -= 1
                        self._satir_ekle("else:", petek_satir=satir)
                        self.girinti += 1
                        self._satir_ekle(f"_pg_deger = _c.islem({kad}, {repr(op)}, {val})", petek_satir=satir)
                        if kuresel_sabit:
                            self._satir_ekle(kuresel_sabit, petek_satir=satir)
                        self._satir_ekle(f"{kad} = _pg_deger", petek_satir=satir)
                        self.girinti -= 1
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
                    if sabit_k:
                        self._satir_ekle(f"_p_ata_v = _c.islem({ad_guvenli}, {repr(op)}, {val})", petek_satir=satir)
                        self._satir_ekle(sabit_k, petek_satir=satir)
                        self._satir_ekle(f"{ad_guvenli} = _p_ata_v", petek_satir=satir)
                    else:
                        self._satir_ekle(f"{ad_guvenli} = _c.islem({ad_guvenli}, {repr(op)}, {val})", petek_satir=satir)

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
                self._golge_ata_satirlari(d.degisken_adi, golge[0], golge[2], "_pg_oge", satir, sutun)
            elif sabit_k:
                self._satir_ekle(f"for _p_iter_{var} in _c.aralik_degerleri({bas}, {bit}, {adim}):", petek_satir=satir)
                self.girinti += 1
                self._satir_ekle(sabit_k, petek_satir=satir)
                if uyari_mi:
                    self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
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
                        self._golge_ata_satirlari(ad, g[0], g[2], kaynak, satir, sutun)
                        continue
                    sk = self._sabit_denetle_kodu(ad, satir, sutun, yalniz_mevcut=(g is not None))
                    if sk:
                        self._satir_ekle(sk, petek_satir=satir)
                    if self.mevcut_kapsam and ad in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(ad)}, {satir})", petek_satir=satir)
                    self._satir_ekle(f"{g[0] if g is not None else guvenli_ad(ad)} = {kaynak}", petek_satir=satir)
            elif d.degisken_adi2:
                v1 = g1[0] if g1 is not None else guvenli_ad(d.degisken_adi)
                v2 = g2[0] if g2 is not None else guvenli_ad(d.degisken_adi2)
                s1 = self._sabit_denetle_kodu(d.degisken_adi, satir, sutun, yalniz_mevcut=(g1 is not None))
                s2 = self._sabit_denetle_kodu(d.degisken_adi2, satir, sutun, yalniz_mevcut=(g2 is not None))
                if s1 or s2:
                    self._satir_ekle(f"for _p_iter_{v1}, _p_iter_{v2} in _c.gez_ikili({dizi}):", petek_satir=satir)
                    self.girinti += 1
                    if s1:
                        self._satir_ekle(s1, petek_satir=satir)
                    if s2:
                        self._satir_ekle(s2, petek_satir=satir)
                    if self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
                    if self.mevcut_kapsam and d.degisken_adi2 in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi2)}, {satir})", petek_satir=satir)
                    self._satir_ekle(f"{v1} = _p_iter_{v1}", petek_satir=satir)
                    self._satir_ekle(f"{v2} = _p_iter_{v2}", petek_satir=satir)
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
                    self._satir_ekle(s1, petek_satir=satir)
                    if self.mevcut_kapsam and d.degisken_adi in self.mevcut_kapsam.uyari_verilecekler:
                        self._satir_ekle(f"_p.kapsam_uyarisi({repr(d.degisken_adi)}, {satir})", petek_satir=satir)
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
                self._satir_ekle(f"_p.sozlesme_hatasi(None, satir={satir}, sutun={sutun})", petek_satir=satir)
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
                    self._blok_uret(d.varsayilan)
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

            fn_adi = guvenli_ad(d.ad)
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
            self._satir_ekle(f"{fn_adi}._petek_islev = True")
            self._satir_ekle("")
            self.mevcut_kapsam = eski_kapsam

        elif isinstance(d, KalipTanimDugumu):
            self._kalip_uret(d)

        elif isinstance(d, SuresinceDugumu):
            kaynak_kod = self._ifade_uret(d.kaynak)
            ad_guv = guvenli_ad(d.ad)
            self._satir_ekle(f"{ad_guv} = {kaynak_kod}", petek_satir=satir)
            self._satir_ekle("try:", petek_satir=satir)
            self._blok_uret(d.govde)
            self._satir_ekle("finally:", petek_satir=satir)
            self.girinti += 1
            self._satir_ekle(f"_p.yikici_cagir({ad_guv})", petek_satir=satir)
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
                takma = guvenli_ad(d.takma_ad)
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
        hedef = k if yalniz_mevcut else k.hedef_kapsamlar.get(ad, k)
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
        """Bu atama/döngü düğümünün 'ad' için gölge kaydı: None ya da (gölge Python adı, koşullu mu, dıştaki ad)."""
        return (self.kapsam_analizcisi.golge_yazmalar.get(id(d)) or {}).get(ad)

    def _golge_ata_satirlari(self, ad, gad, kad, deger_kodu, satir, sutun=0, uyari=True):
        """Gölgelenen 'ad' yerel bildirilmeden düz atanıyor (yorumlayıcının Ortam.ata kuralı): yerel varsa yerele,
        yoksa dıştakine (değer hesaplanmadan önce kapsam uyarısıyla); dıştaki de yoksa yerel oluşur. uyari=False:
        yakala değişkeni (yorumlayıcı orada kapsam uyarısı vermez)."""
        if uyari:
            self._satir_ekle(f"if {gad} is _p_YOK: _p.golge_uyarisi({repr(ad)}, {repr(kad)}, {satir})", petek_satir=satir)
        self._satir_ekle(f"_pg_deger = {deger_kodu}", petek_satir=satir)
        yerel_sabit = self._sabit_denetle_kodu(ad, satir, sutun, yalniz_mevcut=True)
        kuresel_sabit = self._kuresel_sabit_denetle_kodu(ad, satir, sutun)
        self._satir_ekle(f"if {gad} is not _p_YOK:", petek_satir=satir)
        self.girinti += 1
        if yerel_sabit:
            self._satir_ekle(yerel_sabit, petek_satir=satir)
        self._satir_ekle(f"{gad} = _pg_deger", petek_satir=satir)
        self.girinti -= 1
        self._satir_ekle(f"elif {repr(kad)} in _p.modul_sozluk:", petek_satir=satir)
        self.girinti += 1
        if kuresel_sabit:
            self._satir_ekle(kuresel_sabit, petek_satir=satir)
        self._satir_ekle(f"{kad} = _pg_deger", petek_satir=satir)
        self.girinti -= 1
        self._satir_ekle("else:", petek_satir=satir)
        self.girinti += 1
        self._satir_ekle(f"{gad} = _pg_deger", petek_satir=satir)
        self.girinti -= 1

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
        # yerel tanımlar (bileşik atama dahil), önceki alan yerel ad olarak okunur, henüz tanımlanmamış ad
        # dıştakine düşer; en sonda tanımlanan yereller kopyalanarak niteliklere yazılır.
        self._satir_ekle("def _alan_kurucu(ornek):")
        self.girinti += 1
        self._satir_ekle("bu = ornek")
        self._satir_ekle("kendisi = ornek")
        alan_yerel = {ad: "_pa_" + guvenli_ad(ad) for ad in alan_adlari}
        eklenen_okumalar = []
        if alan_yerel and self.kapsam_analizcisi is not None:
            gezici = _GolgeGezici(self.kapsam_analizcisi, set(alan_yerel))
            gezici.blok(d.alanlar, frozenset(), frozenset(), False)
            for okuma, ad, _kosullu in gezici.okumalar:
                if id(okuma) not in self.kapsam_analizcisi.golge_okumalar:
                    self.kapsam_analizcisi.golge_okumalar[id(okuma)] = (alan_yerel[ad], True, guvenli_ad(ad))
                    eklenen_okumalar.append(id(okuma))
        for yerel in alan_yerel.values():
            self._satir_ekle(f"{yerel} = _p_YOK")
        for alan_d in d.alanlar:
            if isinstance(alan_d, DegiskenTanimDugumu):
                val = self._ifade_uret(alan_d.deger) if alan_d.deger else "None"
                self._satir_ekle(f"{alan_yerel[alan_d.ad]} = {val}")
            elif isinstance(alan_d, AtamaDugumu) and isinstance(alan_d.hedef, DegiskenDugumu):
                yerel = alan_yerel[alan_d.hedef.ad]
                val = self._ifade_uret(alan_d.deger)
                if alan_d.islec == "=":
                    self._satir_ekle(f"{yerel} = {val}")
                else:
                    eski = f"({yerel} if {yerel} is not _p_YOK else {guvenli_ad(alan_d.hedef.ad)})"
                    self._satir_ekle(f"{yerel} = _c.islem({eski}, {repr(alan_d.islec[:-1])}, {val})")
            else:
                self._deyim_uret(alan_d)
        for ad, yerel in alan_yerel.items():
            self._satir_ekle(f"if {yerel} is not _p_YOK:")
            self._satir_ekle(f"    ornek.nitelikler[{repr(ad)}] = _p.kopya({yerel})")
        if not d.alanlar:
            self._satir_ekle("pass")
        for anahtar in eklenen_okumalar:
            del self.kapsam_analizcisi.golge_okumalar[anahtar]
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
                self._satir_ekle("bu = _ornek_bu")
                self._satir_ekle("kendisi = _ornek_bu")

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
            self._satir_ekle(f"metotlar[{repr(m.ad)}] = {m_fn_adi}")

        self._satir_ekle(
            f"return _p.KalipNesnesi({repr(d.ad)}, {repr(alan_adlari)}, _alan_kurucu, metotlar, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
        )
        self.girinti -= 1
        self._satir_ekle(f"{kalip_adi} = {fabrika_adi}()", petek_satir=satir)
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
            var_kod = guvenli_ad(d.degisken_adi)
            kol_kod = self._ifade_uret(d.koleksiyon)
            if getattr(d, "kume", False):
                # {ifade her x için ...}: üreteç öğeleri sırayla kümeye ekler (hata ilk değişmez olmayan öğede)
                kosul_ek = f" if _c.dogru_mu({self._ifade_uret(d.kosul)})" if d.kosul is not None else ""
                return f"_c.Kume({ifade_kod} for {var_kod} in _c.gez({kol_kod}){kosul_ek})"
            if d.kosul is not None:
                kosul_kod = self._ifade_uret(d.kosul)
                return f"[{ifade_kod} for {var_kod} in _c.gez({kol_kod}) if _c.dogru_mu({kosul_kod})]"
            return f"[{ifade_kod} for {var_kod} in _c.gez({kol_kod})]"

        elif isinstance(d, SozlukUreticiDugumu):
            anahtar_kod = self._ifade_uret(d.anahtar)
            deger_kod = self._ifade_uret(d.deger)
            var_kod = guvenli_ad(d.degisken_adi)
            kol_kod = self._ifade_uret(d.koleksiyon)
            if d.kosul is not None:
                kosul_kod = self._ifade_uret(d.kosul)
                return f"{{{anahtar_kod}: {deger_kod} for {var_kod} in _c.gez({kol_kod}) if _c.dogru_mu({kosul_kod})}}"
            return f"{{{anahtar_kod}: {deger_kod} for {var_kod} in _c.gez({kol_kod})}}"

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
            ciftler = [f"{self._ifade_uret(k)}: {self._ifade_uret(v)}" for k, v in d.ciftler]
            return "{" + ", ".join(ciftler) + "}"

        elif isinstance(d, KumeDugumu):
            return f"_c.Kume([{', '.join(self._ifade_uret(e) for e in d.elemanlar)}])"

        elif isinstance(d, DegiskenDugumu):
            golge = self.kapsam_analizcisi.golge_okumalar.get(id(d)) if self.kapsam_analizcisi else None
            if golge is not None:
                # Gölge ad: yerel bildirildiyse yerel, değilse dıştaki (yorumlayıcıdaki ortam zinciri araması)
                gad, kosullu, kad = golge
                return f"({gad} if {gad} is not _p_YOK else {kad})" if kosullu else gad
            return guvenli_ad(d.ad)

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
            if golge is not None:
                gad, kosullu, kad = golge
                ufcs_ad = f"({gad} if {gad} is not _p_YOK else {kad})" if kosullu else gad
            else:
                ufcs_ad = guvenli_ad(ad)
            ufcs_ifade = f"(lambda: {ufcs_ad})"
            kok = _c.ortaklik_koku(ad)
            kok_ek = ""
            if kok is not None:
                kg = self.kapsam_analizcisi.ortaklik_kok_okumalar.get(id(d)) if self.kapsam_analizcisi else None
                if kg is not None:
                    kgad, kkos, kkad = kg
                    kok_ad_py = f"({kgad} if {kgad} is not _p_YOK else {kkad})" if kkos else kgad
                else:
                    kok_ad_py = guvenli_ad(kok)
                kok_ek = f", (lambda: {kok_ad_py})"
            alici_adi = getattr(d.hedef.hedef, "ad", None)
            alici_adi_repr = repr(alici_adi) if alici_adi else "None"

            def nitelik_cagrisi(alici_ifadesi):
                # Yorumlayıcıdaki sıra: alıcı, adın çözümü (nitelik, UFCS, ortaklık; yoksa ya da çağrılamıyorsa hata),
                # ancak ondan sonra argümanlar
                hedef = (f"_p.nitelik_hedef({alici_ifadesi}, {repr(ad)}, {ufcs_ifade}, {d.satir}, _p.dosya_adi, "
                         f"_p.kaynak_kod, {alici_adi_repr}{kok_ek})")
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
            if kg is not None:
                kgad, kkos, kkad = kg
                kok_ad_py = f"({kgad} if {kgad} is not _p_YOK else {kkad})" if kkos else kgad
            else:
                kok_ad_py = guvenli_ad(kok)
            hedef_kod = f"_p.ortaklik_hedef_coz((lambda: {hedef_kod}), (lambda: {kok_ad_py}), {repr(hedef_adi)}, {repr(kok)})"
        if not self._dogrudan_cagrilabilir_mi(d.hedef):
            # Yorumlayıcıdaki sıra: hedef argümanlardan önce denetlenir (çağrılamıyorsa argümanlar hesaplanmaz)
            hedef_kod = f"_p.cagrilabilir({hedef_kod}, {repr(hedef_adi)}, {d.satir}, _p.dosya_adi, _p.kaynak_kod)"
        if akis_dugum is not None:
            kalan_args = "[" + ", ".join(["_p_av"] + konumsal_args[1:]) + "]"
            ic = f"_p.cagir(_p_ah, {repr(hedef_adi)}, {kalan_args}, {adli_str}, satir={d.satir}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"
            return f"((lambda _p_ah: (lambda _p_av: ({ic}, _p_av)[1])({konumsal_args[0]}))({hedef_kod}))"
        return f"_p.cagir({hedef_kod}, {repr(hedef_adi)}, {args_str}, {adli_str}, satir={d.satir}, dosya_adi=_p.dosya_adi, kaynak_kod=_p.kaynak_kod)"


# ---------------------------------------------------------------------------
# Çalıştırma ve Hata Yönetimi Fonksiyonları
# ---------------------------------------------------------------------------

def _petek_satir_bul(satir_haritasi, tb, dosya_adi):
    """Traceback nesnesinden çevrilmiş dosyadaki satırı bulup Petek satırına eşler."""
    if not tb:
        return None

    frames = traceback.extract_tb(tb)
    # En içten geriye doğru çevrilen dosyaya ait ilk frame'i ara
    for frame in reversed(frames):
        if frame.filename == dosya_adi or frame.filename == "<string>" or os.path.basename(frame.filename) == os.path.basename(dosya_adi):
            py_lineno = frame.lineno
            if py_lineno in satir_haritasi:
                return satir_haritasi[py_lineno]
            # En yakın önceki satırı bul
            oncekiler = [p for p in satir_haritasi.keys() if p <= py_lineno]
            if oncekiler:
                return satir_haritasi[max(oncekiler)]

    return None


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


def _yerel_adlar_bul(tb):
    """NameError anında çevrilmiş kodun en içteki çerçevesindeki yerel adlar: yorumlayıcı tanımsız ad önerisinde
    yerelleri ve parametreleri de aday sayar. Petek'in kendi .py modüllerinin çerçeveleri atlanır. İçteki kodun
    (kısa işlev, iç işlev, Python 3.12 öncesinde küme kurucu) sözcüksel ebeveyni yığında daha dışta duruyorsa onun
    yerelleri de katılır: yorumlayıcıda kapanış ortamı odur (kısa işlevi başka bir işlev çağırmış olsa da). Alan
    kurucusunda kurulmuş alanlar (_pa_x) asıl adlarıyla sayılır, çevirinin 'ornek' parametresi sayılmaz."""
    cerceveler = []
    while tb is not None:
        if not tb.tb_frame.f_code.co_filename.endswith(".py"):
            cerceveler.append(tb.tb_frame)
        tb = tb.tb_next
    adlar = set()
    ic_kod = None
    for cerceve in reversed(cerceveler):
        kod_adi = cerceve.f_code.co_name
        if kod_adi == "<module>":
            break
        if ic_kod is not None and not any(c is ic_kod for c in cerceve.f_code.co_consts):
            continue  # içteki kodu çağıran başka bir işlev: sözcüksel ebeveyn daha dışta olabilir
        ic_kod = cerceve.f_code
        for k, v in list(cerceve.f_locals.items()):
            if k.startswith("_pa_"):
                if v is not _P_YOK:
                    adlar.add(guvensiz_ad_orijinal(k[4:]))
                continue
            ad = guvensiz_ad_orijinal(k)
            if not ad.startswith(("_", ".")) and not (kod_adi == "_alan_kurucu" and ad == "ornek"):
                adlar.add(ad)
    return adlar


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


def cevir_ve_calistir(kaynak_kod, dosya_adi="<kod>", uyari_akisi=None, guvenli_mod=False, zaman_siniri=None, ortam_dondur=False):
    """Petek kaynak kodunu Python'a çevirir ve çalıştırır; hataları yakalayıp Petek biçiminde fırlatır."""
    cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi)
    kaynak_kod = cozumleyici.kaynak_kod
    belirtecler = cozumleyici.belirtecleri_al()
    ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
    ast = ayristirici.ayristir()

    cevirici = PythonCevirici(
        dosya_adi=dosya_adi,
        kaynak_kod=kaynak_kod,
        uyari_akisi=uyari_akisi,
        guvenli_mod=guvenli_mod,
        zaman_siniri=zaman_siniri
    )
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

    modul_globals = cevirici.hazirla_ortam()
    try:
        code_obj = compile(py_kod, dosya_adi, "exec")
    except (SyntaxError, RecursionError, MemoryError) as e:
        # Python derleyicisinin iç sınırları (ör. en çok 20 iç içe blok): yorumlayıcı bu programı çalıştırabilir
        mesaj = istisna_turkce(e) if isinstance(e, SyntaxError) else \
            "Program --hızlı kipinde çalıştırılamıyor: kod Python için çok derin iç içe. Programı --hızlı olmadan çalıştır."
        satir = getattr(e, "lineno", None)
        raise CalismaZamaniHatasi(
            mesaj, satir=satir_haritasi.get(satir) if satir else None, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
        ) from None
    try:
        # Büyük veri yığını parçasında: özyineleme parça sınırında gidip gelip bellek eşlemesin (calisma)
        genis_veri_yigininda(exec, code_obj, modul_globals)
        if ortam_dondur:
            return modul_globals
        return None
    except PetekHatasi as ph:
        if ph.satir is None or ph.satir == 0:
            tb = sys.exc_info()[2]
            p_satir = _petek_satir_bul(satir_haritasi, tb, dosya_adi)
            if p_satir:
                ph.satir = p_satir
        if not ph.dosya_adi or ph.dosya_adi == "<kod>":
            ph.dosya_adi = dosya_adi
        if not ph.kaynak_kod:
            ph.kaynak_kod = kaynak_kod
        raise ph
    except Exception as e:
        tb = sys.exc_info()[2]
        p_satir = _petek_satir_bul(satir_haritasi, tb, dosya_adi)

        if isinstance(e, NameError):
            ad = getattr(e, 'name', None)
            if not ad:
                import re
                m = re.search(r"name '([^']+)' is not defined", str(e))
                if not m:
                    m = re.search(r"free variable '([^']+)'", str(e))
                if not m:
                    m = re.search(r"cannot access (?:free variable |local variable )?'([^']+)'", str(e))
                if not m:
                    m = re.search(r"'([^']+)'", str(e))
                ad = m.group(1) if m else "bilinmeyen"
            ad_orig = guvensiz_ad_orijinal(ad)
            cagri_mi = (p_satir, ad_orig) in cevirici.cagri_hedef_adlari
            adaylar = [guvensiz_ad_orijinal(k) for k in modul_globals.keys() if not k.startswith("_")]
            adaylar += sorted((_yerel_adlar_bul(tb) | _yakala_adaylari(tb)) - set(adaylar))
            raise tanimsiz_ad_hatasi(
                ad_orig,
                adaylar,
                satir=p_satir,
                dosya_adi=dosya_adi,
                kaynak_kod=kaynak_kod,
                cagri_mi=cagri_mi
            ) from None

        elif isinstance(e, ZeroDivisionError):
            raise CalismaZamaniHatasi(
                "Sıfıra bölme hatası: Bir sayı 0'a bölünemez.",
                satir=p_satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod
            ) from None

        elif isinstance(e, RecursionError):
            raise CalismaZamaniHatasi(
                "'işlev' kendini çok fazla çağırdı, program durduruldu.",
                satir=p_satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu="Durma koşulu eksik olabilir mi? Özyinelemeli işlev, kendini yeniden çağırmadan önce bir taban koşulu içermelidir."
            ) from None

        # Değiştirilemeyen anahtar hatası buraya yalnız yerel sözlük sabiti/kurucusundan gelir (öbür yollar _c'de)
        anahtar_hatasi = isinstance(e, TypeError) and str(e).startswith("unhashable type")
        raise ic_hata_isaretle(CalismaZamaniHatasi(
            istisna_turkce(e),
            satir=p_satir, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır." if anahtar_hatasi else None
        ), e) from None
