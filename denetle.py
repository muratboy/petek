"""
Petek Programlama Dili - Statik Tür ve Anlam Denetleyicisi ("petek denetle")

PGÖ 0002 yol haritası ve PGÖ 0003 Aşama A & B1 kararları doğrultusunda:
- Kod çalıştırmaz, yalnızca AST üzerinde yürür.
- İki kip desteklenir:
  1. Eğitim Kipi (# kip: eğitim veya varsayılan):
     - Kademeli tür yaklaşımı (gradual typing), dinamik değişkenlerde sıfır yanlış alarm.
     - AST düğümlerine ek statik tür notu yazılmaz (sıfır maliyet).
  2. Sistem Kipi (# kip: sistem):
     - Kesin statik tür denetimi; kademeli tür ve 'herhangi' / 'sayı' türleri yasaktır.
     - HER ifade düğümüne aşağıdaki iki alan yazılır (Aşama B2 ve Aşama C için zorunlu):
         dugum.statik_tur: Kanonik tür metni.
           Örnekler: "tam32", "tam64", "doğal8", "gerçek64", "mantık", "metin", "karakter",
                     "tam32 dizisi", "belki tam32", "8 doğal8", "kesit doğal8", kalıp adı.
         dugum.ortuk_donusum: Yalnızca ifadenin kullanıldığı yerde örtük tür dönüşümü
           varsa yazılır (örn. 3.14 * r ifadesinde r için ortuk_donusum = "gerçek64").
"""

import sys
import os
import copy
import difflib
import functools
import math
import re
from collections import Counter, namedtuple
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

from petek.belirtec import SozcukCozumleyici, turkce_kucuk, ascii_katla, kip_belirle
from petek.ayristirici import (
    SozdizimCozumleyici,
    IC_TIRNAK_IPUCU,
    ic_tirnak_supheleri,
    kalip_alan_adlari,
    KURUCU_ADLARI,
    Dugum,
    KumeDugumu,
    SayiDugumu,
    MetinDugumu,
    MantikDugumu,
    BosDugumu,
    ListeDugumu,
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
    IslevTanimDugumu,
    KisaIslevDugumu,
    DondurDugumu,
    HataDondurDugumu,
    SozlesmeDugumu,
    KirDugumu,
    DevamDugumu,
    SecimDugumu,
    KullanDugumu,
    DeneDugumu,
    NitelikErisimDugumu,
    KalipTanimDugumu,
    SuresinceDugumu,
    AriGorevDugumu,
    BicimliMetinDugumu,
    IcindeDugumu,
    ListeUreticiDugumu,
    SozlukUreticiDugumu,
    YoksaDugumu,
    OlmazsaDugumu,
    KosulIfadesiDugumu,
    ProgramDugumu,
    TurDugumu,
    IfadeDeyimiDugumu,
    TemelTurDugumu,
    BelkiTurDugumu,
    SabitDiziTurDugumu,
    KesitTurDugumu,
    DiziTurDugumu,
    JenerikTurDugumu,
    CokluAtamaDugumu,
    CokluAtamaOgesiDugumu,
    coklu_atama_acilimi,
    AralikDeseniDugumu,
    CokluDesenDugumu,
    SecimIfadesiDugumu,
    secim_desenleri,
    tek_aralikli_liste_mi,
)
from petek.hata import CalismaZamaniHatasi, PetekHatasi, DenetimHatasi, INGILIZCE_SOZLUK, INGILIZCE_CAGRILAR, dosya_hatasi, dosya_hatasi_satiri, en_yakin_aday, oneri_cumlesi, renkli_mi, boya, satirlari_dosyaya_bagla
from petek.calisma import (
    arguman_adini_coz, hal_eki_parametre_esle, parametreleri_bagla, SABIT_GENISLIK_ARALIKLARI,
    SISTEM_TAMSAYI_TURLERI, sonuc_turlerini_ayir, sozluk_turlerini_ayir,
    tur_bayt_boyutu_ve_hizalamasi, DIL_SABITLERI_ONERI, kalip_uyesi_ipucu, ozel_ad_ipucu, olusmamis_alan_ipucu, tirnak_ipucu,
    ortaklik_koku, ortaklik_hata_bilgisi, islev_degil_ipucu, islev_degil_iletisi, modul_disi_ipucu, nokta_ipucu,
    SABIT_IPUCU, KENDINI_YUKLEME_IPUCU, _gercek_dosya_yolu,
    Kume, islem, tekli, icinde, sira_al, sira_ata, sira_coz, dilim, gez, aralik_degerleri, tekrar_sayisi, turkce_tur_adi,
    nitelik_al, nitelik_ata,
    NOKTA_ERISIMI_IPUCU, NOKTA_CAGRISI_IPUCU, SOZLUK_NOKTA_CAGRISI_IPUCU, YERLESIK_NESNE_UYELERI, BOS_IPUCU,
    SISTEM_ORTAKLIK_HATA_MESAJI, SISTEM_ORTAKLIK_HATA_IPUCU,
)
from petek.kesin_hata import (
    SABIT_YOK, YERLESIK_NESNE_TURLERI, kalip_ornekleri, kesin_hata, sabit_degeri, temsilciler, yerlesik_hatasi, yerlesik_nesne_ornekleri,
)
from petek.yerlesik import (
    _YERLESIK_ADLAR,
    YERLESIK_PARAMETRELERI,
    YERLESIK_DONUS_TURLERI,
    _VARSAYILAN_YOK,
    deger_temsil,
    deneme_ortami_olustur,
    yerlesik_ekli,
)


TAMSAYI_TURLERI = SISTEM_TAMSAYI_TURLERI

# Argümanlarından başka bir şeye dokunmayan, program işlevi çağırmayan yerleşikler: argümanlarının türü belliyse örnek
# değerlerle çalıştırılıp her zaman hata verip vermedikleri görülür (Denetleyici._yerlesigi_denetle)
_DENENEN_YERLESIKLER = frozenset(map(ascii_katla, (
    "al", "alt_küme_mi", "anahtarlar", "aralık", "arkkosinüs", "arksinüs", "arktanjant", "asal_mı", "bayt_sayısı", "baytlar", "bayttan_metin", "başlar_mı", "birleşim", "birleştir", "bul",
    "bit_değil", "bit_ve", "bit_veya", "bit_özel_veya", "biter_mi", "biçimle", "böl", "büyük_harf", "çarpım", "çift_mi", "çıkar",
    "çizim_kaydet", "ekrana_çiz", "geri", "git", "ileri", "petek_çiz", "renk", "sağa_dön", "sola_dön",
    "değerler", "değiştir", "ekle", "ekli", "en_büyük", "en_küçük", "eşle", "fark", "grupla", "hepsi_mi", "herhangi_mi", "içerir_mi",
    "json_metin",
    "karakter_sayısı", "karakterler",
    "karekök", "kes_böl", "kes_kalan", "kesir", "kesişim", "kosinüs", "küçük_harf", "küme", "kırp", "ln", "logaritma", "mutlak", "negatif_mi",
    "ortalama", "pay", "payda", "petek_kuyruğu", "pozitif_mi", "say", "sayı", "sayı_okunuşu", "sayı_yaz", "sağa_kaydır", "sil", "sinüs", "sola_kaydır",
    "sırala", "sıralan", "taban", "tanjant", "tavan", "tek_mi", "tekil", "tekilleş", "temizle", "temizlen", "ters", "terslen", "toplam",
    "süz", "süzül", "uzunluk", "yakın_mı", "yazıdan_sayı", "yuvarla", "üstel",
)))
_SAYISAL_TURLER = ("sayı", "kesir", "mantık")
# Liste veren yerleşiklerin öğe türü ('her i içinde 1 .. 10' de aralık(1, 10) çağrısıdır)
_YERLESIK_OGE_TURLERI = {ascii_katla(ad): tur for ad, tur in {
    "aralık": "tam", "baytlar": "tam", "dosya_bayt_oku": "tam",
    "argümanlar": "metin", "böl": "metin", "karakterler": "metin", "klasör_listele": "metin",
}.items()}


@functools.lru_cache(maxsize=None)
def _yerlesik_ortami():
    return deneme_ortami_olustur()


def _kucuk_mu(deger):
    """Değişmezin kendisi denenebilir mi? Büyük sayı ya da uzun metin, denerken belleği doldurabilir ('"a" * 10000000000')."""
    if isinstance(deger, (list, str)):
        return len(deger) <= 100 and (isinstance(deger, str) or all(map(_kucuk_mu, deger)))
    return deger is None or -1000 <= deger <= 1000


class _DoluSozluk(dict):
    """Her anahtarı bulunan sözlük: okumada yalnız anahtarın türü denenir."""
    def __missing__(self, anahtar):
        return 0


# ASCII ve eşanlamlı normalleştirme
TUR_TAKMA_ADLAR = {
    "tam": "tam64",
    "doğal": "doğal64",
    "gerçek": "gerçek64",
    "bayt": "doğal8",
    "dogal": "doğal64",
    "dogal8": "doğal8",
    "dogal16": "doğal16",
    "dogal32": "doğal32",
    "dogal64": "doğal64",
    "gercek": "gerçek64",
    "gercek32": "gerçek32",
    "gercek64": "gerçek64",
    "sayi": "sayı",
    "mantik": "mantık",
    "karakter": "karakter",
    "harf": "karakter",
}


def tur_adi_norm(tur_adi):
    """Tür adını küçük harfe ve kanonik takma adına dönüştürür."""
    if not tur_adi:
        return "herhangi"
    kucuk = turkce_kucuk(str(tur_adi).strip())
    return TUR_TAKMA_ADLAR.get(kucuk, TUR_TAKMA_ADLAR.get(ascii_katla(kucuk), kucuk))


def deger_turu(tur):
    """Çıkarılan türün çalışma anındaki adı (calisma.turkce_tur_adi); değer kalıp örneği, kalıp, modül ya da boş olabiliyorsa None."""
    norm = tur_adi_norm(tur)
    if norm in TAMSAYI_TURLERI or norm in ("sayı", "gerçek32", "gerçek64"):
        return "sayı"
    if norm in ("işlev", "yerleşik"):
        return "işlev"
    if norm.endswith(" dizisi") or norm.startswith("dizi["):
        return "dizi"
    if norm.startswith("sözlük[") or norm.endswith(" sözlüğü"):
        return "sözlük"
    return norm if norm in ("metin", "mantık", "dizi", "küme", "sözlük", "kesir") else None


def derinlikli_virgul_bol(s):
    parcalar = []
    suan = []
    derinlik = 0
    for ch in s:
        if ch in "[(":
            derinlik += 1
            suan.append(ch)
        elif ch in "])":
            derinlik -= 1
            suan.append(ch)
        elif ch == "," and derinlik == 0:
            parcalar.append("".join(suan).strip())
            suan = []
        else:
            suan.append(ch)
    if suan:
        parcalar.append("".join(suan).strip())
    return parcalar


def en_yakin_oner(ad, adaylar):
    """Verilen ad için adaylar arasından en yakın adı bulur: yorumlayıcının ipucuyla aynı ölçüt (hata.en_yakin_aday;
    Türkçe gövde, ASCII katlama, asıl yazım). Adaylar sıralanır ki eşit puanda sonuç koşudan koşuya değişmesin."""
    if not adaylar:
        return None
    return _en_yakin_sirali(ad, tuple(sorted(a for a in adaylar if isinstance(a, str))))


@functools.lru_cache(maxsize=512)
def _en_yakin_sirali(ad, adaylar):
    """en_yakin_aday'ın önbellekli biçimi (adaylar: sıralı demet). Dil sunucusu her değişiklikte bütün dosyayı yeniden
    denetler; aynı tanımsız ad aynı adaylarla tekrar tekrar sorulur. Anahtar aday kümesinin kendisini (yani kapsamı)
    da içerir: başka kapsamdaki aynı ad başka öneri alabilir, ona eski sonuç verilmez."""
    return en_yakin_aday(ad, adaylar)


def _belirgin_duzeltme_mi(ad, ipucu):
    """İpucu, adın yanlış yazıldığını neredeyse kesin gösteriyor mu? Yakın ad önerisinde iki ad bir iki harf dışında aynı olmalı."""
    oneri = re.fullmatch(r"(?:'[^']*' tanımlı değil\. )?Bunu mu demek istedin: '([^']+)'\?", ipucu)
    if oneri is None:
        return True
    a, b = (ascii_katla(turkce_kucuk(x)) for x in (ad, oneri[1]))
    return abs(len(a) - len(b)) <= 1 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


@functools.lru_cache(maxsize=256)
def _nokta_ipucu_bul(ad, islevler, kaliplar, cagri_mi, sozluk_mu, degisken_mi):
    """nokta_ipucu'nun önbellekli biçimi (bkz. _en_yakin_sirali)."""
    return nokta_ipucu(ad, islevler, kaliplar, cagri_mi, sozluk_mu, degisken_mi)


class Sembol:
    """Kapsam içindeki bir değişken, sabit veya parametre kaydı."""
    # Eğitim kipinde:
    deger = None        # değeri bilinen adın (PI) değeri
    tahmini_tur = None  # türü bildirilmemiş adın gösterdiği değerin türü
    cagri = 0           # ad bağlandığında gövdesinde kaç çağrı yapılmıştı (bkz. Kapsam.oynak)
    belki_yok = False   # ad bağlanmamış da olabilir: sabitliği ve bildirilen türü, ona verilen yeni değeri bağlamaz
    bilinen = None      # değeri artık bilinmeyen adın bilindiği son sembol (döngünün ilk turundaki ya da çağrıdan önceki)
    cagrilabilir = None # değişkene atanmış kısa işlev / işlev / kalıp sembolü (argüman sayısı denetimi için)

    def __init__(self, ad, tur=None, sabit=False, dugum=None, satir=0, sutun=0, rol=None, degisir=False, yerel_kesit_kaynagi=None, bolge_derinligi=0):
        self.ad = ad
        self.tur = tur  # TurDugumu veya str veya None
        self.sabit = sabit
        self.dugum = dugum
        self.satir = satir
        self.sutun = sutun
        self.rol = rol  # "parametre", "bu", "dongu", "kuresel", "yerel", "suresince"
        self.degisir = degisir
        self.yerel_kesit_kaynagi = yerel_kesit_kaynagi
        self.bolge_derinligi = bolge_derinligi

    def degisik(self, **alanlar):
        """Verilen alanları değişmiş kopyası."""
        yeni = copy.copy(self)
        for alan, deger in alanlar.items():
            setattr(yeni, alan, deger)
        return yeni

    def turu_bildirilmis_mi(self):
        """Bildirilen tür (TurDugumu) adda kalır; metin olan tür, adın o anda gösterdiği değerindir."""
        return isinstance(self.tur, TurDugumu)

    def degeri_bilinmeyen(self):
        """Ada bu arada başka değer verilmiş olabilir: bildirilen türü ve sabitliği kalır, gerisi bilinmez."""
        if self.sabit or self.turu_bildirilmis_mi():
            return self
        yeni = Sembol(self.ad)
        yeni.bilinen = self.bilinen or self
        return yeni


class IslevSembolu(Sembol):
    """Kapsam içindeki bir işlev kaydı."""
    def __init__(self, ad, parametreler, govde, varsayilanlar=None, donus_turu=None, parametre_turleri=None, satir=0, sutun=0, parametre_degisir=None):
        super().__init__(ad, tur="işlev", sabit=True, satir=satir, sutun=sutun)
        self.parametreler = parametreler
        self.govde = govde
        self.varsayilanlar = varsayilanlar or {}
        self.donus_turu = donus_turu
        self.parametre_turleri = parametre_turleri or {}
        self.parametre_degisir = parametre_degisir or {}
        self.zorunlu_parametre_sayisi = len(self.parametreler) - len(self.varsayilanlar)
        self.maks_parametre_sayisi = len(self.parametreler)
        self.kovan = None  # eğitim kipinde 'kullan' ile gelen işlevin kovanı (KovanUyeleri)
        self.yerlesik = None  # değişkende duran yerleşiğin adı (f = yuvarla)


@functools.lru_cache(maxsize=None)
def _yerlesik_islev_sembolu(ad):
    """Değişkene verilen yerleşiğin (f = yuvarla) imzası; parametre tablosunda değilse None. Adı, iletilerdeki asıl adıdır."""
    asil, parametreler = getattr(_yerlesik_ortami().get(ad), "_petek_bilgi", None) or (None, ())
    if asil is None:
        return None
    sembol = IslevSembolu(asil, [p for p, _v in parametreler], None, {p: None for p, v in parametreler if v is not _VARSAYILAN_YOK})
    sembol.yerlesik = asil
    return sembol


def tum_kaliplar_degistiren_metotlari_analiz_et(kaliplar_dict, islevler_dict=None):
    """
    Kalıpların alan türlerini de takip ederek metotların değiştiren (mutating)
    olup olmadığını statik olarak ve geçişli (fixed point) çıkarır (T4 kuralı).
    """
    DEGISIKLIK_YERLESIKLERI = {
        "ekle", "çıkar", "cikar", "sil", "sıralan", "siralan",
        "terslen", "temizlen", "süzül", "suzul", "tekilleş", "tekilles"
    }
    islevler_dict = islevler_dict or {}

    kalip_alan_turleri = {}
    for k_ad, k_sem in kaliplar_dict.items():
        kalip_alan_turleri[k_ad] = {}
        for alan in k_sem.alanlar:
            a_ad = getattr(alan, 'ad', None) or (alan.hedef.ad if hasattr(alan, 'hedef') and hasattr(alan.hedef, 'ad') else None)
            if not a_ad:
                continue
            cozulmus = getattr(k_sem, 'cozulmus_alan_turleri', {}).get(a_ad)
            st = getattr(alan, 'statik_tur', None)
            tur_dugumu = getattr(alan, 'tur', None)
            if cozulmus and cozulmus not in ("herhangi", "hata"):
                kalip_alan_turleri[k_ad][a_ad] = kanonik_tur_adi(cozulmus)
            elif st and st not in ("herhangi", "hata"):
                kalip_alan_turleri[k_ad][a_ad] = kanonik_tur_adi(st)
            elif tur_dugumu:
                tur_str = kanonik_tur_adi(tur_dugumu.metin() if hasattr(tur_dugumu, 'metin') else str(tur_dugumu))
                kalip_alan_turleri[k_ad][a_ad] = tur_str

    degistirenler = {k_ad: set() for k_ad in kaliplar_dict}
    bagimliliklar = {k_ad: {m_ad: set() for m_ad in k_sem.metotlar} for k_ad, k_sem in kaliplar_dict.items()}

    def _yol_turu(yol_listesi, baslangic_kalip):
        suan_kalip = baslangic_kalip
        for segment in yol_listesi:
            alanlar = kalip_alan_turleri.get(suan_kalip, {})
            tur = alanlar.get(segment)
            if not tur or tur not in kaliplar_dict:
                return None
            suan_kalip = tur
        return suan_kalip

    def _yol_cikart(dugum):
        segments = []
        cur = dugum
        while cur is not None:
            if isinstance(cur, DegiskenDugumu):
                return cur.ad, segments
            elif isinstance(cur, NitelikErisimDugumu):
                segments.insert(0, cur.nitelik)
                cur = cur.hedef
            elif isinstance(cur, IndeksErisimDugumu):
                cur = cur.hedef
            else:
                return None, []
        return None, []

    for k_ad, k_sem in kaliplar_dict.items():
        for m_ad, m_dugum in k_sem.metotlar.items():
            gorulen = set()

            def _tara(d):
                if d is None or id(d) in gorulen:
                    return
                gorulen.add(id(d))

                if isinstance(d, AtamaDugumu):
                    kok, yol = _yol_cikart(d.hedef)
                    if kok in ("bu", "kendisi"):
                        degistirenler[k_ad].add(m_ad)

                elif isinstance(d, IslevCagrisiDugumu):
                    if isinstance(d.hedef, DegiskenDugumu):
                        fn_ham = d.hedef.ad
                        fn_ad = turkce_kucuk(fn_ham)
                        if fn_ad in DEGISIKLIK_YERLESIKLERI and d.argumanlar:
                            kok, yol = _yol_cikart(d.argumanlar[0])
                            if kok in ("bu", "kendisi"):
                                degistirenler[k_ad].add(m_ad)
                        elif fn_ham in islevler_dict:
                            f_sem = islevler_dict[fn_ham]
                            p_deg = getattr(f_sem, "parametre_degisir", {}) or {}
                            if p_deg:
                                for idx, arg in enumerate(d.argumanlar):
                                    if isinstance(arg, AdliArgumanDugumu):
                                        p_es = hal_eki_parametre_esle(arg.ad, f_sem.parametreler)
                                        arg_v = arg.deger
                                    elif idx < len(f_sem.parametreler):
                                        p_es = f_sem.parametreler[idx]
                                        arg_v = arg
                                    else:
                                        p_es, arg_v = None, arg
                                    if p_es and p_deg.get(p_es, False):
                                        kok, _ = _yol_cikart(arg_v)
                                        if kok in ("bu", "kendisi"):
                                            degistirenler[k_ad].add(m_ad)
                    elif isinstance(d.hedef, NitelikErisimDugumu):
                        metot_ismi = d.hedef.nitelik
                        fn_ad = turkce_kucuk(metot_ismi)
                        kok, yol = _yol_cikart(d.hedef.hedef)
                        if kok in ("bu", "kendisi"):
                            if fn_ad in DEGISIKLIK_YERLESIKLERI:
                                degistirenler[k_ad].add(m_ad)
                            elif metot_ismi in islevler_dict and islevler_dict[metot_ismi].parametreler:
                                f_sem = islevler_dict[metot_ismi]
                                p0 = f_sem.parametreler[0]
                                if getattr(f_sem, "parametre_degisir", {}).get(p0, False):
                                    degistirenler[k_ad].add(m_ad)
                            else:
                                if not yol:
                                    bagimliliklar[k_ad][m_ad].add((k_ad, metot_ismi))
                                else:
                                    hedef_kalip = _yol_turu(yol, k_ad)
                                    if hedef_kalip:
                                        bagimliliklar[k_ad][m_ad].add((hedef_kalip, metot_ismi))

                for v in vars(d).values():
                    if isinstance(v, Dugum):
                        _tara(v)
                    elif isinstance(v, (list, tuple)):
                        for item in v:
                            if isinstance(item, Dugum):
                                _tara(item)

            for deyim in m_dugum.govde:
                _tara(deyim)

    degisti = True
    while degisti:
        degisti = False
        for k_ad, metotlar_map in bagimliliklar.items():
            for m_ad, hedef_cagrilar in metotlar_map.items():
                if m_ad not in degistirenler[k_ad]:
                    for hedef_k, hedef_m in hedef_cagrilar:
                        if hedef_m in degistirenler.get(hedef_k, set()):
                            degistirenler[k_ad].add(m_ad)
                            degisti = True
                            break

    for k_ad, k_sem in kaliplar_dict.items():
        k_sem.degistiren_metotlar = degistirenler[k_ad]


def kalip_degistiren_metotlari_analiz_et(metotlar_dict):
    """
    Kalıp metotlarının 'bu' veya alanlarını değiştirip değiştirmediğini
    statik olarak çıkarır (T4 kuralı).
    """
    degistirenler = set()
    bu_uzerinde_cagrilar = {}

    DEGISIKLIK_YERLESIKLERI = {
        "ekle", "çıkar", "cikar", "sil", "sıralan", "siralan",
        "terslen", "temizlen", "süzül", "suzul", "tekilleş", "tekilles"
    }

    def _kok_ad(dugum):
        cur = dugum
        while cur is not None:
            if isinstance(cur, DegiskenDugumu):
                return cur.ad
            elif isinstance(cur, (NitelikErisimDugumu, IndeksErisimDugumu)):
                cur = cur.hedef
            else:
                return None
        return None

    for m_ad, m_dugum in metotlar_dict.items():
        bu_uzerinde_cagrilar[m_ad] = set()
        gorulen = set()

        def _tara(d):
            if d is None or id(d) in gorulen:
                return
            gorulen.add(id(d))
            if isinstance(d, AtamaDugumu):
                kok = _kok_ad(d.hedef)
                if kok in ("bu", "kendisi"):
                    degistirenler.add(m_ad)
            elif isinstance(d, IslevCagrisiDugumu):
                if isinstance(d.hedef, DegiskenDugumu):
                    fn_ad = turkce_kucuk(d.hedef.ad)
                    if fn_ad in DEGISIKLIK_YERLESIKLERI and d.argumanlar:
                        kok = _kok_ad(d.argumanlar[0])
                        if kok in ("bu", "kendisi"):
                            degistirenler.add(m_ad)
                elif isinstance(d.hedef, NitelikErisimDugumu):
                    fn_ad = turkce_kucuk(d.hedef.nitelik)
                    kok = _kok_ad(d.hedef.hedef)
                    if kok in ("bu", "kendisi"):
                        if fn_ad in DEGISIKLIK_YERLESIKLERI:
                            degistirenler.add(m_ad)
                        else:
                            bu_uzerinde_cagrilar[m_ad].add(d.hedef.nitelik)
            for v in vars(d).values():
                if isinstance(v, Dugum):
                    _tara(v)
                elif isinstance(v, (list, tuple)):
                    for item in v:
                        if isinstance(item, Dugum):
                            _tara(item)

        for deyim in m_dugum.govde:
            _tara(deyim)

    degisti = True
    while degisti:
        degisti = False
        for m_ad, cagrilar in bu_uzerinde_cagrilar.items():
            if m_ad not in degistirenler:
                if any(c in degistirenler for c in cagrilar):
                    degistirenler.add(m_ad)
                    degisti = True

    return degistirenler


class KalipSembolu(Sembol):
    """Kapsam içindeki bir kalıp kaydı."""
    def __init__(
        self,
        ad,
        alanlar,
        metotlar,
        satir=0,
        sutun=0,
        sikisik=False,
        orijinal_ad=None,
        modul_kimlik=None,
        sablon_adi=None,
        sablon_modul_kimlik=None,
        somut_tur_arglari=None,
    ):
        super().__init__(ad, tur="kalıp", sabit=True, satir=satir, sutun=sutun)
        self.orijinal_ad = orijinal_ad or ad
        self.modul_kimlik = modul_kimlik
        self.sablon_adi = sablon_adi
        self.sablon_modul_kimlik = sablon_modul_kimlik
        self.somut_tur_arglari = list(somut_tur_arglari) if somut_tur_arglari else []
        self.alanlar = alanlar  # list of DegiskenTanimDugumu / AtamaDugumu
        self.cozulmus_alan_turleri = {}
        self.metotlar = {m.ad: m for m in metotlar}
        self.sikisik = bool(sikisik)
        self.yikici_ad = None
        for m in metotlar:
            if ascii_katla(turkce_kucuk(m.ad)) == "birakilinca":
                self.yikici_ad = m.ad
                break
        self.degistiren_metotlar = kalip_degistiren_metotlari_analiz_et(self.metotlar)


class GenelKalipSembolu(Sembol):
    """Derleme zamanında monomorflaştırılacak genel kalıp şablonu ('kalıp Kutu[T]')."""
    def __init__(self, ad, dugum, tur_parametreleri, tanim_kapsami, tanim_denetleyici=None, modul_kimlik=None, modul_obj=None, acik=False):
        super().__init__(ad, tur="genel_kalıp", sabit=True, dugum=dugum, satir=dugum.satir, sutun=dugum.sutun)
        self.tur_parametreleri = list(tur_parametreleri)
        self.tanim_kapsami = tanim_kapsami
        self.tanim_denetleyici = tanim_denetleyici
        self.modul_kimlik = modul_kimlik
        self.modul_obj = modul_obj
        self.acik = bool(acik)


class GenelIslevSembolu(Sembol):
    """Derleme zamanında monomorflaştırılacak genel işlev şablonu ('işlev kimlik[T](...)')."""
    def __init__(self, ad, dugum, tur_parametreleri, tanim_kapsami, tanim_denetleyici=None, modul_kimlik=None, modul_obj=None, acik=False):
        super().__init__(ad, tur="genel_işlev", sabit=True, dugum=dugum, satir=dugum.satir, sutun=dugum.sutun)
        self.tur_parametreleri = list(tur_parametreleri)
        self.tanim_kapsami = tanim_kapsami
        self.tanim_denetleyici = tanim_denetleyici
        self.modul_kimlik = modul_kimlik
        self.modul_obj = modul_obj
        self.acik = bool(acik)


class YuklenenModul:
    """Sistem kipinde yüklenip denetlenmiş bir modülün meta verileri ve AST'si."""
    def __init__(
        self,
        yol,
        kimlik,
        kisa_ad,
        kaynak_kod,
        ast,
        kapsam,
        acik_adlar,
        gizli_adlar,
        sabit_adlar,
        bagimliliklar,
    ):
        self.yol = yol
        self.kimlik = kimlik
        self.kisa_ad = kisa_ad
        self.kaynak_kod = kaynak_kod
        self.ast = ast
        self.kapsam = kapsam
        self.acik_adlar = set(acik_adlar)
        self.gizli_adlar = set(gizli_adlar)
        self.sabit_adlar = set(sabit_adlar)
        self.bagimliliklar = dict(bagimliliklar)


class ModulSembolu(Sembol):
    """Kapsam içindeki 'kullan \"...\" olarak m' modül ad alanı sembolü."""
    def __init__(self, ad, modul, satir=0, sutun=0):
        super().__init__(ad, tur=f"modül<{modul.kisa_ad}>", sabit=True, satir=satir, sutun=sutun, rol="modul")
        self.modul = modul


class KovanUyeleri(dict):
    """Eğitim kipinde bir 'kullan' satırının ya da kovanın verdiği adlar: {ad: Sembol}."""
    eksik = False             # bilinmeyen adlar da gelebilir (kovan bulunamadı, okunamadı ya da adı çalışırken hesaplanıyor)
    ad = None                 # kovanın kısa adı
    yol = None                # kovanın dosyası
    hata = None               # kovan yüklenemiyorsa (ileti, ipucu)
    deyimler = ()             # kovanın ağacı
    kendini_yukleme = False   # dosyanın doğrudan kendini yüklemesi
    dairesel_zincir = None    # dairesel yükleme zinciri: ["a.bal", "b.bal", "a.bal"] ya da None


# Gövdedeki bir deyimin ada bağladığı sembol. sira: gövdenin kaçıncı deyiminde; kesin: koşul, döngü, seçim ya da 'dene'
# bloğunda değil; kullan: adı getiren KullanDugumu ya da None
Baglanti = namedtuple("Baglanti", "sira sembol kesin kullan")


def _basit_deger_sembolu(ad, deger, satir=0, sutun=0, rol=None, sabit=False, tur=None, dugum=None):
    """Kovan ön taraması için: sağ tarafı değişmez/kısa işlevse tahminî türünü veya çağrılabilir imzasını çıkarır."""
    s = Sembol(ad, tur=tur, sabit=sabit, dugum=dugum, satir=satir, sutun=sutun, rol=rol)
    if deger is None or tur is not None:
        return s
    if isinstance(deger, SayiDugumu) or (
        isinstance(deger, TekTerimliIslemDugumu) and deger.islec in ("-", "+") and isinstance(deger.ifade, SayiDugumu)
    ):
        s.tahmini_tur = "sayı"
    elif isinstance(deger, (MetinDugumu, BicimliMetinDugumu)):
        s.tahmini_tur = "metin"
    elif isinstance(deger, MantikDugumu):
        s.tahmini_tur = "mantık"
    elif isinstance(deger, BosDugumu):
        s.tahmini_tur = "boş"
    elif isinstance(deger, ListeDugumu) or (isinstance(deger, ListeUreticiDugumu) and not getattr(deger, "kume", False)):
        s.tahmini_tur = "dizi"
    elif isinstance(deger, KumeDugumu) or (isinstance(deger, ListeUreticiDugumu) and getattr(deger, "kume", False)):
        s.tahmini_tur = "küme"
    elif isinstance(deger, (SozlukDugumu, SozlukUreticiDugumu)):
        s.tahmini_tur = "sözlük"
    elif isinstance(deger, KisaIslevDugumu):
        s.tahmini_tur = "işlev"
        s.cagrilabilir = IslevSembolu(
            "isimsiz", list(deger.parametreler), deger.govde,
            dict(getattr(deger, "varsayilanlar", None) or {}), satir=deger.satir, sutun=deger.sutun,
        )
    return s


def tanim_sembolu(d):
    """İşlev, kalıp ya da değişken tanımının sembolü (eğitim kipi); başka deyimde None. İşlevin ve kalıbın adı da sıradan
    bir değişkendir, sonradan başka bir değer alabilir; yalnız 'sabit' ile tanımlanan ad sabittir."""
    if isinstance(d, IslevTanimDugumu):
        sembol = IslevSembolu(d.ad, d.parametreler, d.govde, d.varsayilanlar, d.donus_turu, d.parametre_turleri, d.satir, d.sutun)
    elif isinstance(d, KalipTanimDugumu):
        sembol = KalipSembolu(d.ad, d.alanlar, d.metotlar, d.satir, d.sutun)
    elif isinstance(d, DegiskenTanimDugumu):
        return _basit_deger_sembolu(d.ad, d.deger, satir=d.satir, sutun=d.sutun, sabit=d.sabit, tur=d.tur, dugum=d)
    else:
        return None
    sembol.sabit = False
    return sembol


def _tanim_kimligi(s):
    """Denetimde birbirinin yerini tutan semboller (aynı imzalı işlevler, aynı türde bildirilmiş değişkenler) aynı kimliği verir."""
    if isinstance(s, IslevSembolu):
        return (
            "işlev", s.yerlesik, tuple(s.parametreler), tuple(s.varsayilanlar),
            tuple((p, t.metin()) for p, t in s.parametre_turleri.items()),
            s.donus_turu and (s.donus_turu.metin(), id(s.kovan)),
        )
    if isinstance(s, KalipSembolu):
        return id(s.alanlar)
    if s.tur == "modül":
        return id(s.modul_uyeleri)
    return s.sabit, s.turu_bildirilmis_mi(), s.tur.metin() if s.turu_bildirilmis_mi() else s.tur, s.deger


def ayni_tanim(a, b):
    return a is b or (type(a) is type(b) and _tanim_kimligi(a) == _tanim_kimligi(b))


def tek_sembol(ad, adaylar):
    """Adın gösteriyor olabileceği semboller birbirinin yerini tutuyorsa o tanım; yoksa türü ve parametreleri bilinmeyen sembol.
    Adaylardaki None, adın hiç bağlanmamış da olabileceğini söyler (Sembol.belki_yok): okunabiliyorsa öteki adaylardandır."""
    baglananlar = [s for s in adaylar if s is not None]
    sembol = min(baglananlar, key=lambda s: s.cagri)
    if not all(ayni_tanim(sembol, s) for s in baglananlar):
        return Sembol(ad)
    if len(baglananlar) < len(adaylar) or any(s.belki_yok for s in baglananlar):
        sembol = sembol.degisik(belki_yok=True)
    if any(s.tahmini_tur != sembol.tahmini_tur for s in baglananlar):
        sembol = sembol.degisik(tahmini_tur=None)
    if sembol.cagrilabilir is not None:
        ilk_k = _tanim_kimligi(sembol.cagrilabilir)
        if any(s.cagrilabilir is None or _tanim_kimligi(s.cagrilabilir) != ilk_k for s in baglananlar):
            sembol = sembol.degisik(cagrilabilir=None)
    return sembol


def govde_deyimleri(deyimler, kesin=True, yakalar=()):
    """Gövdenin deyimleri, bloklarının içindekilerle birlikte metindeki sırayla: (deyim, kesin mi, yakalar). Kendi kapsamı
    olan iç işlevlere girmez. kesin: koşul, döngü, seçim ya da 'dene' bloğunda değil; yakalar: içinde bulunduğu 'yakala' ve
    'süresince' bloklarının başındaki adlar (o bloğa yereldir)."""
    for d in deyimler or ():
        if isinstance(d, CokluAtamaDugumu):
            for acilmis in coklu_atama_acilimi(d):
                yield acilmis, kesin, yakalar
            continue
        yield d, kesin, yakalar
        if isinstance(d, (IcinDugumu, HerDugumu, IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu)):
            bloklar = (d.govde,)
        elif isinstance(d, EgerDugumu):
            bloklar = (d.govde, *(g for _, g in d.degilse_egerler), d.degilse_govde)
        elif isinstance(d, SecimDugumu):
            bloklar = (*(g for _, g in d.durumlar), d.varsayilan)
        elif isinstance(d, DeneDugumu):
            yield from govde_deyimleri(d.dene_govde, False, yakalar)
            yield from govde_deyimleri(d.yakala_govde, False, (*yakalar, d.hata_degiskeni))
            continue
        elif isinstance(d, SuresinceDugumu):  # blok bir kez, koşulsuz çalışır
            yield from govde_deyimleri(d.govde, kesin, (*yakalar, d.ad))
            continue
        else:
            continue
        for blok in bloklar:
            yield from govde_deyimleri(blok, False, yakalar)


_YALIN_DEGERLER = frozenset((int, str, bool, float, type(None)))  # düğüm alanlarında alt ağaç taşımayan değerler


def agac_dugumleri(kok, girilmeyen=()):
    """Ağacın bütün düğümleri; 'girilmeyen' sınıfından düğümler ve altları atlanır."""
    yigin = [kok]
    while yigin:
        d = yigin.pop()
        if isinstance(d, girilmeyen):
            continue
        if isinstance(d, Dugum):
            yield d
            yigin += [v for v in vars(d).values() if v.__class__ not in _YALIN_DEGERLER]
        elif isinstance(d, dict):
            yigin += d.values()
        elif isinstance(d, (list, tuple)):
            yigin += d


def atama_hedefleri(kok):
    """Ağacın her yerinde (işlev gövdeleri dahil) atanan değişken adları, 'nesne.ad = …' ile atanan nitelikler ve kalıp adları."""
    adlar, nitelikler, kaliplar = set(), set(), set()
    for d in agac_dugumleri(kok):
        hedefler = ()
        if isinstance(d, AtamaDugumu):
            hedefler = (d.hedef,)
        elif isinstance(d, CokluAtamaDugumu) and not d.degisken_tanimi:
            hedefler = d.hedefler
        elif isinstance(d, (IcinDugumu, HerDugumu)):
            adlar.update((d.degisken_adi, getattr(d, "degisken_adi2", None)))
        elif isinstance(d, KalipTanimDugumu):
            kaliplar.add(d.ad)
        for h in hedefler:
            if isinstance(h, DegiskenDugumu):
                adlar.add(h.ad)
            elif isinstance(h, NitelikErisimDugumu):
                nitelikler.add(h.nitelik)
    return adlar, nitelikler, kaliplar


def gecen_adlar(d):
    """Deyimin çağırıyor ya da bir yere veriyor olabileceği işlev adları: okunan değişkenler ve nitelikler (5.kare()). Tanımladığı
    işlev ve kalıpların içi sayılmaz."""
    dugumler = agac_dugumleri(d, girilmeyen=(IslevTanimDugumu, KalipTanimDugumu))
    return {x.ad if isinstance(x, DegiskenDugumu) else x.nitelik for x in dugumler if isinstance(x, (DegiskenDugumu, NitelikErisimDugumu))}


def disa_atananlar(islev):
    """İşlevin (içindeki işlevlerle birlikte) atadığı ve kendi yereli olduğu kesin olmayan adlar: böyle bir ad işlevin dışında
    bağlıysa atama dıştakini değiştirir."""
    yereller, adlar = set(islev.parametreler), set()
    for d, kesin, yakalar in govde_deyimleri(islev.govde):
        atanan = ()
        if isinstance(d, AtamaDugumu) and isinstance(d.hedef, DegiskenDugumu):
            atanan = (d.hedef.ad,)
        elif isinstance(d, (IcinDugumu, HerDugumu)):
            atanan = (d.degisken_adi, getattr(d, "degisken_adi2", None))
        elif isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)):
            atanan = set().union(*map(disa_atananlar, d.metotlar if isinstance(d, KalipTanimDugumu) else (d,)))
        adlar.update(ad for ad in atanan if ad and ad not in yereller and ad not in yakalar)
        if kesin and isinstance(d, (DegiskenTanimDugumu, IslevTanimDugumu, KalipTanimDugumu)):
            yereller.add(d.ad)
    return adlar


class Kapsam:
    """Hiyerarşik sembol tablosu ve görünürlük yönetimi."""
    # Eğitim kipinde program ve işlev gövdeleri (Denetleyici._govde_ziyaret):
    deyimler = ()            # gövdenin deyimleri
    baglar = KovanUyeleri()  # gövdenin bağladığı bütün adlar: {ad: [Baglanti]}
    sira = 0                 # gövdenin o anda denetlenen deyimi
    eksik = False            # şimdiye dek yüklenen kovanlar bilinmeyen adlar da getirmiş olabilir
    oynak = frozenset()      # başka işlevlerin de değer verebildiği adlar: gösterdikleri değer her çağrıda değişebilir
    cagri = 0                # gövdede şimdiye dek yapılan, programın bir işlevini çalıştırabilecek çağrılar
    degisen = None           # koşullu bir bloktayken: {blokta bağlanan ad: [önceden bu gövdede gösterdiği, önceden görünen, bağlandığı semboller...]}
    blok = None              # o anda denetlenen koşullu bloğun deyimleri
    dongu = None             # döngüdeyken: en dıştaki döngünün deyimleri
    atlanabilir = False      # o anda denetlenen ifade, bloğu çalışırken hiç hesaplanmayabilir ('ve'nin sağı gibi)
    olusacak_alanlar = None  # kalıbın alanlarının kapsamıysa: yazıldıkları satırda oluşan alanlar

    def __init__(self, parent=None, is_kalip=False, is_islev=False, islev_sembolu=None, bolge_derinligi=None):
        self.parent = parent
        self.is_kalip = is_kalip
        self.is_islev = is_islev
        self.islev_sembolu = islev_sembolu
        if bolge_derinligi is not None:
            self.bolge_derinligi = bolge_derinligi
        elif is_islev or parent is None:
            self.bolge_derinligi = 0
        else:
            self.bolge_derinligi = getattr(parent, "bolge_derinligi", 0)
        self.semboller = {}

    def tanimla(self, ad, sembol):
        if ad in self.oynak:
            sembol = sembol.degisik(cagri=self.cagri)
        if self.degisen is not None:
            if ad not in self.degisen:
                self.degisen[ad] = [self.semboller.get(ad), self.bul(ad)]
            self.degisen[ad].append(sembol)
        self.semboller[ad] = sembol

    def bul(self, ad, icten=False):
        """icten: ad, bu gövdedeki bir işlevin içinden aranıyor. Orası sonra çalışır; gövdenin aşağısında bağlananı da görebilir."""
        sembol = self.semboller.get(ad)
        if icten and ad in self.baglar:
            sembol = self._sonra_gorulen(ad, sembol)
        if sembol is None:
            return self.parent.bul(ad, icten or self.is_islev or self.is_kalip) if self.parent else None
        if ad in self.oynak and (icten or sembol.cagri < self.cagri):
            return sembol.degeri_bilinmeyen()
        return sembol

    def _sonra_gorulen(self, ad, simdiki):
        sonrakiler = [b for b in self.baglar[ad] if b.sira >= self.sira]
        if simdiki is not None:
            return tek_sembol(ad, [simdiki, *(b.sembol for b in sonrakiler)])
        if all(b.sembol.rol == "atama" for b in sonrakiler):
            # 'x = 5' dıştaki x'i günceller; dışta yoksa bu gövdede yeni değişken açar
            dis = self.parent.bul(ad, True) if self.parent else None
            return dis or (sonrakiler[0].sembol if sonrakiler else None)
        adaylar = [b.sembol for b in sonrakiler]
        if not any(b.kesin and b.sira < self._ilk_cagri for b in sonrakiler):
            # İşlev, adı bağlayan satırdan önce de çağrılabiliyor: o zaman dıştakini görür ya da ad hiç bağlı değildir
            adaylar.append(self.parent.bul(ad, True) if self.parent else None)
        return tek_sembol(ad, adaylar)

    @functools.cached_property
    def _ilk_cagri(self):
        """Gövdenin, tanımladığı işlevlerden birini çalıştırabilecek ilk deyiminin sırası."""
        islevler = {ad for ad, baglantilar in self.baglar.items() if any(isinstance(b.sembol, (IslevSembolu, KalipSembolu)) for b in baglantilar)}
        return next((i for i, d in enumerate(self.deyimler) if gecen_adlar(d) & islevler), len(self.deyimler))

    def _govde(self):
        """Bulunulan işlev, kalıp ya da program gövdesinin kapsamı."""
        k = self
        while k.parent and not (k.is_islev or k.is_kalip):
            k = k.parent
        return k

    def sonraki_kullan(self, ad):
        """Görünmeyen adı bu gövdenin aşağısındaki bir 'kullan' getiriyorsa o satır, yoksa None."""
        return next((b.kullan for b in self._govde().baglar.get(ad, ()) if b.kullan), None)

    def sonra_mi_calisir(self):
        """İşlevin, kısa işlevin ya da kalıbın içi: yazıldığı anda değil, çağrılınca çalışır."""
        return self._govde().parent is not None

    def eksik_mi(self, icten=False):
        """Görünmeyen bir ad, adları bilinmeyen bir kovandan geliyor olabilir mi? (icten: bkz. bul)"""
        if self.eksik or (icten and self.baglar.eksik):
            return True
        return self.parent is not None and self.parent.eksik_mi(icten or self.is_islev or self.is_kalip)

    def tek_tanimli_mi(self, ad):
        """Ad, bağlandığı gövdede baştan sona aynı tanımı mı gösteriyor?"""
        k = self
        while k.parent and ad not in k.semboller and ad not in k.baglar:
            k = k.parent
        baglantilar = k.baglar.get(ad, ())
        return all(ayni_tanim(baglantilar[0].sembol, b.sembol) for b in baglantilar)

    def yerel_var_mi(self, ad):
        return ad in self.semboller

    def tum_gorunur_adlar(self):
        adlar = set(self.semboller) | set(self.baglar)
        if self.parent:
            adlar.update(self.parent.tum_gorunur_adlar())
        return adlar

    def en_yakin_islev(self):
        if self.is_islev and self.islev_sembolu:
            return self.islev_sembolu
        if self.parent:
            return self.parent.en_yakin_islev()
        return None

    def islev_icinde_mi(self):
        if self.is_islev:
            return True
        if self.parent:
            return self.parent.islev_icinde_mi()
        return False


class DenetimNotu:
    """Kullanıcıya sunulan kanonik biçim veya tavsiye notu / uyarısı (hata değildir)."""
    def __init__(self, mesaj, satir=None, sutun=None, dosya_adi=None, kaynak_kod=None, ipucu=None, seviye="not"):
        self.mesaj = mesaj
        self.satir = satir
        self.sutun = sutun
        self.dosya_adi = dosya_adi or "<kod>"
        self.kaynak_kod = kaynak_kod
        self.ipucu = ipucu
        self.seviye = seviye  # "not" veya "uyarı"

    def bicimlendir(self, renkli=True):
        if self.seviye == "uyarı":
            baslik = f"⚠️ [Petek Denetim Uyarısı] {self.dosya_adi}"
            renk_kodu = "1;33"
        else:
            baslik = f"💡 [Petek Denetim Notu] {self.dosya_adi}"
            renk_kodu = "1;36"

        if self.satir is not None:
            baslik += f" - Satır {self.satir}"
            if self.sutun is not None and self.sutun > 0:
                baslik += f", Sütun {self.sutun}"

        cikti = [boya(baslik, renk_kodu, renkli), f"  {boya(self.mesaj, '1', renkli)}"]

        if self.kaynak_kod and self.satir is not None:
            satirlar = self.kaynak_kod.splitlines()
            if 0 < self.satir <= len(satirlar):
                kod_satiri = satirlar[self.satir - 1]
                satir_no = f"{self.satir} | "
                cikti.append(f"  {boya(satir_no, '36', renkli)}{kod_satiri}")
                if self.sutun is not None and self.sutun > 0:
                    bosluk = " " * (len(satir_no) + self.sutun - 1)
                    cikti.append(f"  {bosluk}{boya('^', renk_kodu, renkli)}")

        if self.ipucu:
            cikti.append(f"  {boya('🍯 Petek İpucu:', '1;32', renkli)} {self.ipucu}")

        return "\n".join(cikti)


class Denetleyici:
    """Petek Statik AST Denetleyicisi."""

    def __init__(self, dosya_adi="<kod>", kaynak_kod=""):
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod
        self.hatalar = []
        self.notlar = []
        self.kuresel_kapsam = self._kuresel_kapsam_olustur()
        self._kovanlar = {}         # eğitim kipinde okunan kovanlar: {gerçek yol: KovanUyeleri}
        self._kovan_yigini = []     # okunmakta olan dosyaların gerçek yolları (dairesel 'kullan' tespiti)
        self._dairesel_uyarilar = set()
        self._modul_kaliplari = {}  # 'kovan.Kalıp' türlerinin kalıpları
        self._dinamik_kalip_nitelikleri = set()
        self._kalip_adlari = set()  # programdaki ve okunan kovanlardaki bütün kalıplar
        self._cagri_hedefi = None  # ziyaret edilen çağrının hedef düğümü: tanımsızsa dil sabitleri önerilmez
        self._coklu_turler = []  # çoklu atama açılımında her hedefin (tür, değer) tahmini
        self._blok_adlari = {}  # bkz. _baglama_sayilari
        self._tahminle = False  # tür çıkarımı, türü bildirilmemiş adlarda o anda gösterdikleri değerin türünü verir
        self._islem_turleri = {}  # denetlenen işlemlerin sonuç türü: {id(düğüm): (düğüm, (tür, değer))}
        self._yakalaniyor = 0  # kaç 'dene' bloğunun ya da 'olmazsa' ifadesinin içinde

    def _kuresel_kapsam_olustur(self):
        """Program başlarken bağlı olan adlar. Hepsi sıradan değişkendir: program aynı ada başka bir değer verebilir."""
        k = Kapsam()
        for ad in _YERLESIK_ADLAR:
            k.tanimla(ad, Sembol(ad, tur="yerleşik"))
        for ad in ("pi", "PI"):
            k.tanimla(ad, Sembol(ad, tur="sayı").degisik(deger=math.pi))
        return k

    def _oneri_adaylari(self, ad, kapsam, cagri_mi=False):
        """Tanımsız ad önerisinin adayları, yorumlayıcıdaki gibi: görünen adlar (yereller dahil) ve değer konumunda
        calisma.DIL_SABITLERI_ONERI. Öteki dil sözcükleri ('yok', ASCII eşler) çalışma anında ad olmadığından önerilmez;
        gövdenin aşağısında bağlanan ad da kendi yerine önerilmez."""
        adaylar = kapsam.tum_gorunur_adlar() - {ad}
        if not cagri_mi:
            adaylar |= set(DIL_SABITLERI_ONERI)
        return adaylar

    def hata_ekle(self, mesaj, satir=0, sutun=0, ipucu=None, bildirim=False):
        """bildirim: değer, adın bildirilen türüne uymuyor. Yorumlayıcı tür bildirimlerini denetlemez, program orada çalışır."""
        h = DenetimHatasi(
            mesaj=mesaj,
            satir=satir,
            sutun=sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu
        )
        h.bildirim = bildirim
        self.hatalar.append(h)

    def not_ekle(self, mesaj, satir=0, sutun=0, ipucu=None, seviye="not"):
        n = DenetimNotu(
            mesaj=mesaj,
            satir=satir,
            sutun=sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu=ipucu,
            seviye=seviye
        )
        self.notlar.append(n)

    # Ekrana yazan işlevin adları: bu adla değişken tanımlamak işlevin üstünü örter ('yaz = 30' sonrası yaz("x") çalışmaz)
    _YAZ_ADLARI = ("yaz", "yazdır", "yazdir")

    def _ad_golgesi_uyar(self, ad, tur, d, sembol):
        """Ada değer verilince çağrılamaz olan işlevi bildirir. tur: verilen değerin türü; sembol: adın o ana dek gösterdiği."""
        sembol = sembol and (sembol.bilinen or sembol)
        if sembol is not None and sembol.tur == "yerleşik" and ad in self._YAZ_ADLARI:
            mesaj = f"'{ad}' adlı değişken, ekrana yazan '{ad}' işlevinin üstünü örtüyor; bu kapsamda {ad}(...) artık ekrana yazmaz."
        elif isinstance(sembol, (IslevSembolu, KalipSembolu)) and tur not in (None, "herhangi", "işlev", "kalıp", "yerleşik", "modül"):
            tanim = "kalıbının" if isinstance(sembol, KalipSembolu) else "işlevinin"
            mesaj = f"'{ad}' {tanim} adına başka bir değer veriyorsun; bundan sonra {ad}(...) çağrılamaz."
        elif sembol is not None and sembol.tur == "modül" and tur not in ("modül", "boş"):
            mesaj = f"'{ad}' kovanının adına başka bir değer veriyorsun; bundan sonra {ad} o kovanı göstermez."
        else:
            return
        self.not_ekle(mesaj, satir=d.satir, sutun=d.sutun, ipucu=f"Değişkene başka bir ad ver; örneğin '{ad}_değeri'.", seviye="uyarı")

    def _degersiz_atamayi_uyar(self, ad, d, kapsam):
        """'ad = yaz("Adın?")': ekrana yazan işlev değer döndürmez."""
        cagri = d.deger
        if (isinstance(cagri, IslevCagrisiDugumu) and isinstance(cagri.hedef, DegiskenDugumu) and cagri.hedef.ad in self._YAZ_ADLARI
                and self._tahminli_tur(cagri, kapsam)[0] == "boş"):
            self.not_ekle(f"'{cagri.hedef.ad}' ekrana yazar, bir değer döndürmez; '{ad}' her zaman boş olur.", satir=d.satir, sutun=d.sutun,
                          ipucu="Kullanıcıdan metin almak için oku(...), sayı almak için sayı_oku(...) kullan.", seviye="uyarı")

    # -------------------------------------------------------------------------
    # Tür Uyumluluk ve Aralık Kontrolü
    # -------------------------------------------------------------------------
    def tur_metni(self, tur_obj):
        if tur_obj is None:
            return "herhangi"
        if isinstance(tur_obj, TurDugumu):
            return tur_obj.metin()
        return str(tur_obj)

    def kanonik_kontrol(self, tur_obj, satir=0, sutun=0):
        if isinstance(tur_obj, TurDugumu):
            uygun, kanonik_ad = tur_obj.kanonik_mi()
            if not uygun:
                self.not_ekle(
                    f"'{tur_obj.metin()}' yerine kanonik '{kanonik_ad}' biçimini kullanabilirsin.",
                    satir=satir or tur_obj.satir,
                    sutun=sutun or tur_obj.sutun,
                    ipucu=f"Tek düzeyli dizilerde '{kanonik_ad}' tamlama biçimi önerilir."
                )

    def tur_uyumlu_mu(self, hedef_tur_obj, kaynak_tur_str, kaynak_deger=None, kaynak_dugum=None, kapsam=None):
        """
        hedef_tur_obj: TurDugumu veya str
        kaynak_tur_str: str (örn. 'tam', 'metin', 'mantık', 'boş', 'herhangi', 'sözlük', 'tam32 dizisi')
        kaynak_deger: değişmez değeri biliniyorsa int, float, str vb.
        kaynak_dugum: AST düğümü (varsa)
        kapsam: Kapsam nesnesi (varsa)
        Döndürür: (uyumlu_mu: bool, hata_mesaji: str or None, ipucu: str or None)
        """
        if hedef_tur_obj is None:
            return True, None, None

        hedef_str = self.tur_metni(hedef_tur_obj)
        hedef_norm = tur_adi_norm(hedef_str)
        kaynak_norm = tur_adi_norm(kaynak_tur_str)

        # 1. 'herhangi' veya bilinmeyen tür dinamiktir, her zaman uyumludur
        if hedef_norm == "herhangi" or kaynak_norm == "herhangi":
            return True, None, None

        # 2. 'belki T' (opsiyonel) kontrolü
        is_belki = isinstance(hedef_tur_obj, BelkiTurDugumu) or hedef_norm.startswith("belki ")
        if is_belki:
            if kaynak_norm == "boş":
                return True, None, None
            # Belki'nin içindeki asıl hedef türü çıkar
            alt_hedef = hedef_tur_obj.hedef_tur if isinstance(hedef_tur_obj, BelkiTurDugumu) else hedef_norm[6:].strip()
            alt_kaynak = kaynak_norm[6:].strip() if kaynak_norm.startswith("belki ") else kaynak_tur_str
            return self.tur_uyumlu_mu(alt_hedef, alt_kaynak, kaynak_deger, kaynak_dugum, kapsam)

        # 2b. 'Sonuç[T, H]' kontrolü (eğitim kipinde T veya Sonuç[T, H] uyumlu)
        hedef_sonuc = sonuc_turlerini_ayir(hedef_str)
        if hedef_sonuc is not None:
            kaynak_sonuc = sonuc_turlerini_ayir(kaynak_tur_str)
            if kaynak_sonuc is not None:
                return True, None, None
            return self.tur_uyumlu_mu(hedef_sonuc[0], kaynak_tur_str, kaynak_deger, kaynak_dugum, kapsam)

        # Hedef 'belki' DEĞİLSE ve kaynak 'boş' ise kesin hata
        if kaynak_norm == "boş":
            return False, f"boş değeri yalnızca 'belki {hedef_str}' türüne verilebilir.", f"Değerin boş olabilmesini istiyorsan türü 'belki {hedef_str}' olarak bildirmelisin."

        # 3. Sabit boyutlu dizi kontrolü: "N T" (örn. "4 bayt", "8 tam32")
        is_sabit_dizi = isinstance(hedef_tur_obj, SabitDiziTurDugumu)
        sabit_boyut = None
        sabit_eleman_tur = None
        if is_sabit_dizi:
            sabit_boyut = hedef_tur_obj.boyut
            sabit_eleman_tur = hedef_tur_obj.eleman_turu
        else:
            m = re.match(r"^(\d+)\s+(.+)$", hedef_str.strip())
            if m:
                sabit_boyut = int(m.group(1))
                sabit_eleman_tur = m.group(2).strip()

        if sabit_boyut is not None:
            if isinstance(kaynak_dugum, ListeDugumu):
                verilen_boyut = len(kaynak_dugum.elemanlar)
                if verilen_boyut != sabit_boyut:
                    return False, f"'{hedef_str}' türü {sabit_boyut} eleman bekliyor, ancak {verilen_boyut} eleman verildi.", None
                if sabit_eleman_tur:
                    for e in kaynak_dugum.elemanlar:
                        e_tur, e_val = self.ifade_turu_ve_degeri_cikar(e, kapsam)
                        if e_tur and e_tur != "herhangi":
                            uyumlu, msg, ipucu = self.tur_uyumlu_mu(sabit_eleman_tur, e_tur, e_val, e, kapsam)
                            if not uyumlu:
                                if "aralığın dışındadır" in str(msg) or "ondalıklı" in str(msg):
                                    return False, msg, ipucu
                                return False, f"Dizi elemanı '{self.tur_metni(sabit_eleman_tur)}' türünde olmalı, fakat '{e_tur}' türünde verildi.", ipucu
                return True, None, None

            # Liste değişmezi değilse: dinamik dizi / kesit / herhangi kabul edilir
            if kaynak_norm in ("dizi", "kesit bayt") or kaynak_norm.endswith(" dizisi") or kaynak_norm.startswith("dizi["):
                return True, None, None
            if kaynak_norm == "herhangi":
                return True, None, None
            return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None

        # 4. Sözlük türleri denetimi: "sözlük", "sözlük[K, V]"
        is_hedef_sozluk = (isinstance(hedef_tur_obj, JenerikTurDugumu) and tur_adi_norm(hedef_tur_obj.ad) == "sözlük") or hedef_norm.startswith("sözlük[") or hedef_norm == "sözlük"
        if is_hedef_sozluk:
            hedef_k_tur = None
            hedef_v_tur = None
            if isinstance(hedef_tur_obj, JenerikTurDugumu) and len(hedef_tur_obj.parametreler) >= 2:
                hedef_k_tur = hedef_tur_obj.parametreler[0]
                hedef_v_tur = hedef_tur_obj.parametreler[1]
            elif hedef_norm.startswith("sözlük[") and hedef_norm.endswith("]"):
                parcalar = derinlikli_virgul_bol(hedef_norm[7:-1])
                if len(parcalar) >= 2:
                    hedef_k_tur = parcalar[0]
                    hedef_v_tur = parcalar[1]

            is_kaynak_sozluk = isinstance(kaynak_dugum, SozlukDugumu) or kaynak_norm.startswith("sözlük[") or kaynak_norm == "sözlük"
            if not is_kaynak_sozluk:
                return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None

            # Eğer kaynak doğrudan bir sözlük değişmezi (SozlukDugumu) ise çiftleri denetle
            if isinstance(kaynak_dugum, SozlukDugumu):
                if hedef_k_tur or hedef_v_tur:
                    for k_dugum, v_dugum in kaynak_dugum.ciftler:
                        if hedef_k_tur:
                            k_tur, k_val = self.ifade_turu_ve_degeri_cikar(k_dugum, kapsam)
                            if k_tur and k_tur != "herhangi":
                                uyumlu, msg, ipucu = self.tur_uyumlu_mu(hedef_k_tur, k_tur, k_val, k_dugum, kapsam)
                                if not uyumlu:
                                    if "aralığın dışındadır" in str(msg) or "ondalıklı" in str(msg):
                                        return False, msg, ipucu
                                    return False, f"Sözlük anahtarı '{self.tur_metni(hedef_k_tur)}' türünde olmalı, fakat '{k_tur}' türünde verildi.", ipucu
                        if hedef_v_tur:
                            v_tur, v_val = self.ifade_turu_ve_degeri_cikar(v_dugum, kapsam)
                            if v_tur and v_tur != "herhangi":
                                uyumlu, msg, ipucu = self.tur_uyumlu_mu(hedef_v_tur, v_tur, v_val, v_dugum, kapsam)
                                if not uyumlu:
                                    if "aralığın dışındadır" in str(msg) or "ondalıklı" in str(msg):
                                        return False, msg, ipucu
                                    return False, f"Sözlük değeri '{self.tur_metni(hedef_v_tur)}' türünde olmalı, fakat '{v_tur}' türünde verildi.", ipucu
                return True, None, None

            # Kaynak değişken veya çağrı ise:
            if kaynak_norm.startswith("sözlük[") and kaynak_norm.endswith("]") and (hedef_k_tur and hedef_v_tur):
                parcalar = derinlikli_virgul_bol(kaynak_norm[7:-1])
                if len(parcalar) >= 2:
                    k_uyumlu, _, _ = self.tur_uyumlu_mu(hedef_k_tur, parcalar[0], None, None, kapsam)
                    v_uyumlu, _, _ = self.tur_uyumlu_mu(hedef_v_tur, parcalar[1], None, None, kapsam)
                    if not (k_uyumlu and v_uyumlu):
                        return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None
            return True, None, None

        # 5. Dizi türleri denetimi: "T dizisi", "dizi[T]", "dizi", "kesit T"
        is_hedef_dizi = isinstance(hedef_tur_obj, DiziTurDugumu) or (isinstance(hedef_tur_obj, JenerikTurDugumu) and tur_adi_norm(hedef_tur_obj.ad) == "dizi") or hedef_norm.endswith(" dizisi") or hedef_norm.startswith("dizi[") or hedef_norm == "dizi" or isinstance(hedef_tur_obj, KesitTurDugumu) or hedef_norm.startswith("kesit ")
        if is_hedef_dizi:
            hedef_eleman_tur = None
            if isinstance(hedef_tur_obj, DiziTurDugumu):
                hedef_eleman_tur = hedef_tur_obj.eleman_turu
            elif isinstance(hedef_tur_obj, JenerikTurDugumu) and hedef_tur_obj.parametreler:
                hedef_eleman_tur = hedef_tur_obj.parametreler[0]
            elif isinstance(hedef_tur_obj, KesitTurDugumu):
                hedef_eleman_tur = hedef_tur_obj.hedef_tur
            elif hedef_norm.endswith(" dizisi"):
                hedef_eleman_tur = hedef_norm[:-7].strip()
            elif hedef_norm.startswith("dizi[") and hedef_norm.endswith("]"):
                hedef_eleman_tur = hedef_norm[5:-1].strip()
            elif hedef_norm.startswith("kesit "):
                hedef_eleman_tur = hedef_norm[6:].strip()

            is_kaynak_dizi = isinstance(kaynak_dugum, ListeDugumu) or kaynak_norm.endswith(" dizisi") or kaynak_norm.startswith("dizi[") or kaynak_norm in ("dizi", "kesit bayt")
            if not is_kaynak_dizi:
                return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None

            # Eğer kaynak doğrudan bir liste değişmezi (ListeDugumu) ise elemanlarını denetle
            if isinstance(kaynak_dugum, ListeDugumu):
                if hedef_eleman_tur:
                    for e in kaynak_dugum.elemanlar:
                        e_tur, e_val = self.ifade_turu_ve_degeri_cikar(e, kapsam)
                        if e_tur and e_tur != "herhangi":
                            uyumlu, msg, ipucu = self.tur_uyumlu_mu(hedef_eleman_tur, e_tur, e_val, e, kapsam)
                            if not uyumlu:
                                if "aralığın dışındadır" in str(msg) or "ondalıklı" in str(msg):
                                    return False, msg, ipucu
                                return False, f"Dizi elemanı '{self.tur_metni(hedef_eleman_tur)}' türünde olmalı, fakat '{e_tur}' türünde değer verildi.", ipucu
                return True, None, None

            # Kaynak değişken veya çağrı ise:
            kaynak_eleman_tur = None
            if kaynak_norm.endswith(" dizisi"):
                kaynak_eleman_tur = kaynak_norm[:-7].strip()
            elif kaynak_norm.startswith("dizi[") and kaynak_norm.endswith("]"):
                kaynak_eleman_tur = kaynak_norm[5:-1].strip()

            if hedef_eleman_tur and kaynak_eleman_tur and kaynak_eleman_tur != "herhangi":
                return self.tur_uyumlu_mu(hedef_eleman_tur, kaynak_eleman_tur, None, None, kapsam)

            return True, None, None

        # 6. Sabit genişlikli tamsayılar ve değişmez aralık kontrolü
        if hedef_norm in SABIT_GENISLIK_ARALIKLARI:
            min_v, max_v = SABIT_GENISLIK_ARALIKLARI[hedef_norm]

            # Ondalıklı değişmez verilmişse tamsayı türüne verilemez
            if kaynak_norm in ("sayı", "gerçek", "gerçek32", "gerçek64") and kaynak_deger is not None:
                if isinstance(kaynak_deger, (float, Decimal)) and kaynak_deger % 1 != 0:
                    return False, f"'{hedef_str}' tamsayı türüne ondalıklı ({kaynak_deger}) değer atayamazsın.", "Ondalıklı sayıyı tamsayıya çevirmek için 'tam(...)' kullanabilirsin."

            # Tam sayı değişmezi aralık denetimi
            if kaynak_deger is not None and isinstance(kaynak_deger, (int, Decimal)):
                val = int(kaynak_deger)
                if not (min_v <= val <= max_v):
                    return False, f"'{hedef_str}' türü {min_v} ile {max_v} arasında değer alabilir; {val} bu aralığın dışındadır.", None
                return True, None, None

            # Değer bilinmiyorsa ve kaynak bir tamsayı türü ise uyumlu
            if kaynak_norm in TAMSAYI_TURLERI:
                return True, None, None

            # sayı -> tam32: değer bilinmiyorsa HATA DEĞİL (en fazla dinamik uyarı, kabul kuralı gereği hata yok)
            if kaynak_norm in ("sayı", "gerçek", "gerçek32", "gerçek64"):
                return True, None, None

        # 7. Sayı genel türü kontrolü
        if hedef_norm in ("sayı", "gerçek", "gerçek64"):
            if kaynak_norm in TAMSAYI_TURLERI or kaynak_norm in ("sayı", "gerçek", "gerçek32", "gerçek64"):
                return True, None, None

        if hedef_norm == "gerçek32":
            if kaynak_norm in TAMSAYI_TURLERI or kaynak_norm in ("sayı", "gerçek", "gerçek32", "gerçek64"):
                return True, None, None

        # 8. Kümeler: öğe türü iki yanda da biliniyorsa o da uyumlu olmalıdır
        if all(re.fullmatch(r"küme(\[.*\])?", n) for n in (hedef_norm, kaynak_norm)):
            if "[" not in hedef_norm or "[" not in kaynak_norm:
                return True, None, None
            return self.tur_uyumlu_mu(hedef_norm[5:-1], kaynak_norm[5:-1], None, None, kapsam)

        # 9. İki yoldan gelen aynı kalıp aynı türdür; farklı dosyaların aynı adlı kalıpları farklı türdür
        if kapsam is not None:
            hedef_kalip = self._tur_kalibi(hedef_str, kapsam)
            kaynak_kalip = self._tur_kalibi(kaynak_tur_str, kapsam)
            if hedef_kalip is not None and kaynak_kalip is not None:
                if ayni_tanim(hedef_kalip, kaynak_kalip):
                    return True, None, None
                return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None

        # 10. Doğrudan normalleştirilmiş ad eşitliği ('m.Nokta', kovanından yalın adıyla da alınmış olabilir)
        if hedef_norm.rsplit(".", 1)[-1] == kaynak_norm.rsplit(".", 1)[-1]:
            return True, None, None

        return False, f"'{hedef_str}' türü bekleniyordu, fakat '{kaynak_tur_str}' türünde değer verildi.", None

    # -------------------------------------------------------------------------
    # Tür ve Değer Çıkarımı
    # -------------------------------------------------------------------------
    def _kovan_kalibi(self, kovan_adi, kalip):
        """Kovandaki kalıbın tür adı: 'kovan.Kalıp'; o ad daha önce başka bir kalıba verildiyse bilinmez."""
        tur = f"{kovan_adi}.{kalip.ad}"
        return tur if ayni_tanim(self._modul_kaliplari.setdefault(tur, kalip), kalip) else "herhangi"

    @staticmethod
    def _kovanda_kalip_bul(kovan, tur_str):
        """Bir kovan içinde 'Nokta' ya da 'k.Nokta' biçimindeki kalıp sembolünü bulur."""
        if "." not in tur_str:
            sem = kovan.get(tur_str)
            return sem if isinstance(sem, KalipSembolu) else None
        parcalar = tur_str.split(".")
        cur = kovan
        for p in parcalar[:-1]:
            uye = cur.get(p)
            cur = getattr(uye, "modul_uyeleri", None) if uye is not None else None
            if cur is None:
                return None
        sem = cur.get(parcalar[-1])
        return sem if isinstance(sem, KalipSembolu) else None

    def _donus_turu(self, islev, kapsam):
        """İşlevin bildirdiği dönüş türü. Kovandan gelen işlevinki kovanındaki kalıptır; programdaki aynı adlı kalıp olmayabilir."""
        tur = islev.donus_turu.metin()
        if islev.kovan is not None:
            kalip = self._kovanda_kalip_bul(islev.kovan, tur)
            gorunen = self._tur_kalibi(tur, kapsam)
            if isinstance(kalip, KalipSembolu) and not (gorunen and ayni_tanim(kalip, gorunen)):
                kalip_kovan = getattr(kalip, "kovan", None) or islev.kovan
                return self._kovan_kalibi(kalip_kovan.ad, kalip)
            if isinstance(gorunen, KalipSembolu) and not isinstance(kalip, KalipSembolu):
                return "herhangi"
        return tur

    def ifade_turu_ve_degeri_cikar(self, dugum, kapsam):
        """AST düğümünün türünü ve varsa değişmez değerini çıkarır."""
        if dugum is None:
            return "boş", None

        if isinstance(dugum, SayiDugumu):
            deger = dugum.deger
            if isinstance(deger, (int, Decimal)):
                if isinstance(deger, Decimal) and deger != deger.to_integral_value():
                    return "sayı", float(deger)
                if isinstance(deger, float) and deger % 1 != 0:
                    return "sayı", deger
                return "tam", int(deger)
            return "tam", int(deger)

        if isinstance(dugum, (MetinDugumu, BicimliMetinDugumu)):
            val = getattr(dugum, "deger", None)
            return "metin", val

        if isinstance(dugum, MantikDugumu):
            return "mantık", dugum.deger

        if isinstance(dugum, BosDugumu):
            return "boş", None

        if isinstance(dugum, ListeDugumu):
            if not dugum.elemanlar:
                return "herhangi dizisi", None
            eleman_turleri = [self.ifade_turu_ve_degeri_cikar(e, kapsam)[0] for e in dugum.elemanlar]
            tekil_turler = set(eleman_turleri)
            if len(tekil_turler) == 1:
                t = eleman_turleri[0]
                if t and t != "herhangi":
                    return f"{t} dizisi", None
            return "herhangi dizisi", None

        if isinstance(dugum, SozlukDugumu):
            if not dugum.ciftler:
                return "sözlük", None
            k_turler = {self.ifade_turu_ve_degeri_cikar(k, kapsam)[0] for k, _ in dugum.ciftler}
            v_turler = {self.ifade_turu_ve_degeri_cikar(v, kapsam)[0] for _, v in dugum.ciftler}
            if len(k_turler) == 1 and len(v_turler) == 1:
                kt = list(k_turler)[0]
                vt = list(v_turler)[0]
                if kt != "herhangi" and vt != "herhangi":
                    return f"sözlük[{kt}, {vt}]", None
            return "sözlük", None

        if isinstance(dugum, SozlukUreticiDugumu):
            return "sözlük", None

        if isinstance(dugum, ListeUreticiDugumu):
            return "küme" if dugum.kume else "herhangi dizisi", None

        if isinstance(dugum, KumeDugumu):
            return "küme", None

        if isinstance(dugum, (DilimDugumu, IndeksErisimDugumu)):
            tur, _ = self.ifade_turu_ve_degeri_cikar(dugum.hedef, kapsam)
            return tur if deger_turu(tur) in ("metin", "dizi" if isinstance(dugum, DilimDugumu) else "metin") else "herhangi", None

        if isinstance(dugum, KisaIslevDugumu):
            return "işlev", None

        if isinstance(dugum, DegiskenDugumu):
            sembol = kapsam.bul(dugum.ad)
            if sembol and sembol.tur:
                if isinstance(sembol.tur, TurDugumu):
                    return sembol.tur.metin(), None
                return sembol.tur, sembol.deger
            if self._tahminle and sembol and sembol.tahmini_tur != "boş":  # boş bırakılan ad sonradan dolmuş olabilir
                return sembol.tahmini_tur or "herhangi", None
            return "herhangi", None

        if self._tahminle and id(dugum) in self._islem_turleri:
            return self._islem_turleri[id(dugum)][1]

        if isinstance(dugum, IkiTerimliIslemDugumu):
            islec = dugum.islec
            if islec in ("==", "!=", "<", "<=", ">", ">="):
                return "mantık", None
            sol_tur, sol_val = self.ifade_turu_ve_degeri_cikar(dugum.sol, kapsam)
            sag_tur, sag_val = self.ifade_turu_ve_degeri_cikar(dugum.sag, kapsam)
            if islec in ("ve", "veya"):  # sonuç, iki işlenenden biridir
                return sol_tur if sol_tur == sag_tur else "herhangi", None
            if islec == "/":  # işlenenlerden biri kesirse sonuç da kesirdir
                return "sayı" if {deger_turu(sol_tur), deger_turu(sag_tur)} <= {"sayı", "mantık"} else "herhangi", None
            if islec == "**" and not (isinstance(sag_val, int) and sag_val >= 0):
                sol_tur = "sayı" if deger_turu(sol_tur) == deger_turu(sag_tur) == "sayı" else sol_tur  # 2 ** -1 = 0.5
            if islec == "+" and (tur_adi_norm(sol_tur) == "metin" or tur_adi_norm(sag_tur) == "metin"):
                return "metin", None
            if tur_adi_norm(sol_tur) in TAMSAYI_TURLERI and tur_adi_norm(sag_tur) in TAMSAYI_TURLERI:
                # İkisi de sabit tamsayıysa değer hesaplanabilir
                if sol_val is not None and sag_val is not None and islec in ("+", "-", "*"):
                    try:
                        if islec == "+":
                            return "tam", sol_val + sag_val
                        if islec == "-":
                            return "tam", sol_val - sag_val
                        if islec == "*":
                            return "tam", sol_val * sag_val
                    except Exception:
                        pass
                return "tam", None
            if tur_adi_norm(sol_tur) in ("sayı", "gerçek", "gerçek32", "gerçek64") or tur_adi_norm(sag_tur) in ("sayı", "gerçek", "gerçek32", "gerçek64"):
                return "sayı", None
            return "herhangi", None

        if isinstance(dugum, TekTerimliIslemDugumu):
            if dugum.islec == "değil":
                return "mantık", None
            alt_tur, alt_val = self.ifade_turu_ve_degeri_cikar(dugum.ifade, kapsam)
            if deger_turu(alt_tur) == "mantık":
                return "tam", None  # -doğru = -1
            if dugum.islec == "-" and isinstance(alt_val, (int, float, Decimal)):
                return alt_tur, -alt_val
            return alt_tur, None

        if isinstance(dugum, IcindeDugumu):
            return "mantık", None

        if isinstance(dugum, YoksaDugumu):
            sol_tur, _ = self.ifade_turu_ve_degeri_cikar(dugum.sol, kapsam)
            if sol_tur and sol_tur != "boş":
                sol_norm = tur_adi_norm(sol_tur)
                if sol_norm.startswith("belki "):
                    return sol_norm[6:].strip(), None
                return sol_tur, None
            sag_tur, sag_val = self.ifade_turu_ve_degeri_cikar(dugum.sag, kapsam)
            return sag_tur, sag_val

        if isinstance(dugum, OlmazsaDugumu):
            sol_tur, _ = self.ifade_turu_ve_degeri_cikar(dugum.sol, kapsam)
            sonuc_p = sonuc_turlerini_ayir(sol_tur)
            if sonuc_p is not None:
                return sonuc_p[0], None
            if dugum.kip == "dondur":
                return sol_tur, None
            if dugum.kip == "varsayilan" and dugum.sag is not None:
                sag_tur, _ = self.ifade_turu_ve_degeri_cikar(dugum.sag, kapsam)
                if sol_tur == sag_tur and sol_tur != "herhangi":
                    return sol_tur, None
                return "herhangi", None
            return "herhangi", None

        if isinstance(dugum, IslevCagrisiDugumu):
            if isinstance(dugum.hedef, DegiskenDugumu):
                ad = dugum.hedef.ad
                sembol = kapsam.bul(ad)
                # Programdaki aynı adlı işlev, kalıp ya da değişken yerleşiğin üstünü örter: tür onundur
                tur = self._cagri_turu(ad, sembol, dugum.argumanlar[:1], kapsam)
                if tur is not None:
                    return tur, None
                if isinstance(sembol, KalipSembolu):
                    return ad, None
                if sembol is None:
                    kok = ortaklik_koku(ad)
                    if kok is not None and self._ortaklik_kok_var_mi(kok, kapsam):
                        return "mantık", None
            elif isinstance(dugum.hedef, NitelikErisimDugumu):
                n_ad = dugum.hedef.nitelik
                mod_uyeler = self._modul_uyeleri_bul(dugum.hedef.hedef, kapsam)
                if mod_uyeler is not None:
                    uye = mod_uyeler.get(n_ad)
                    if n_ad in self._dinamik_kalip_nitelikleri:
                        return "herhangi", None
                    if isinstance(uye, KalipSembolu):
                        kalip_kovan = getattr(uye, "kovan", None) or mod_uyeler
                        return self._kovan_kalibi(kalip_kovan.ad or self._modul_adi(dugum.hedef.hedef), uye), None
                    if isinstance(uye, IslevSembolu) and uye.donus_turu:
                        return self._donus_turu(uye, kapsam), None
                kok = ortaklik_koku(n_ad)
                if kok is not None and kapsam.bul(n_ad) is None:
                    alici_sem = self._alici_kalip_sembolu(dugum.hedef.hedef, kapsam)
                    if isinstance(alici_sem, KalipSembolu):
                        alan_adlari = self._alan_adlari(alici_sem)
                        if n_ad not in alan_adlari and n_ad not in alici_sem.metotlar and kok in alan_adlari:
                            return "mantık", None
                    if self._ortaklik_kok_var_mi(kok, kapsam):
                        return "mantık", None
                elif self._alici_turu(dugum.hedef.hedef, kapsam) is not None:  # x.f(a) = f(x, a)
                    return self._cagri_turu(n_ad, kapsam.bul(n_ad), [dugum.hedef.hedef], kapsam) or "herhangi", None
            return "herhangi", None

        if isinstance(dugum, EngelliCagriDugumu):
            cagri_tur, _ = self.ifade_turu_ve_degeri_cikar(dugum.cagri, kapsam)
            if not cagri_tur or cagri_tur in ("herhangi", "boş") or tur_adi_norm(cagri_tur).startswith("belki "):
                return cagri_tur or "herhangi", None
            return f"belki {cagri_tur}", None

        if isinstance(dugum, AkisCagriDugumu):
            cagri = dugum.cagri
            if isinstance(cagri.hedef, NitelikErisimDugumu):
                return self.ifade_turu_ve_degeri_cikar(cagri.hedef.hedef, kapsam)
            for a in cagri.argumanlar:
                if not isinstance(a, AdliArgumanDugumu):
                    return self.ifade_turu_ve_degeri_cikar(a, kapsam)
            return "herhangi", None

        if isinstance(dugum, ZincirCagriDugumu):
            return "herhangi", None

        if isinstance(dugum, AriGorevDugumu):
            return "herhangi" if isinstance(dugum.cagri, EngelliCagriDugumu) else "arı_görevi", None

        if isinstance(dugum, CokluAtamaOgesiDugumu):
            turler = self._coklu_turler[-1][self._tahminle] if self._coklu_turler else ()
            if dugum.sira < len(turler):
                return turler[dugum.sira]
            return "herhangi", None

        return "herhangi", None

    def _cagri_turu(self, ad, sembol, ilk_arguman, kapsam):
        """Yerleşik ya da dönüş türü bildirilmiş işlevin verdiği değerin türü; bilinmiyorsa None."""
        if isinstance(sembol, IslevSembolu):
            return self._donus_turu(sembol, kapsam) if sembol.donus_turu else None
        if sembol is None or sembol.tur != "yerleşik":
            return None
        if ad == "mutlak" and deger_turu(self.ifade_turu_ve_degeri_cikar(*ilk_arguman, kapsam)[0] if ilk_arguman else None) != "sayı":
            return None  # kesrin mutlak değeri kesirdir
        return YERLESIK_DONUS_TURLERI.get(ad)

    def _alici_turu(self, alici, kapsam):
        """Kalıp örneği, kalıp ya da modül olmadığı kesin olan alıcının çalışma anındaki tür adı ('dizi', 'sayı' …); yoksa None.
        'boş' da bilinmez: boş bırakılan ad, dolduktan sonra çalışan bir dalda okunuyor olabilir."""
        tur, _ = self._tahminli_tur(alici, kapsam)
        return None if tur in self._kalip_adlari else deger_turu(tur)

    def _yerlesik_nesne(self, alici, kapsam):
        """Arı görevi ya da petek kuyruğu olduğu belli olan alıcının tür adı; yoksa None. Üyelerini nitelik_al bilir."""
        tur = self._tahminli_tur(alici, kapsam)[0]
        return tur if tur in YERLESIK_NESNE_TURLERI else None

    def _tahminli_tur(self, dugum, kapsam):
        """İfadenin (türü, varsa değişmez değeri); türü bildirilmemiş adlarda o anda gösterdikleri değerin türüyle."""
        dis, self._tahminle = self._tahminle, True
        try:
            return self.ifade_turu_ve_degeri_cikar(dugum, kapsam)
        finally:
            self._tahminle = dis

    # -------------------------------------------------------------------------
    # Kesin işlem hataları: çalışma anının kendi işlevi, türü belli işlenenlerin örnek değerleriyle denenir (kesin_hata)
    # -------------------------------------------------------------------------
    def _islenen_turu(self, dugum, kapsam):
        """İşlenenin tür adı (_alici_turu). Kalıbı bilinen nesne ('hücre') ve her zaman boş olan değişmez ya da çağrı da
        ('yaz(1) + 2') bilinir."""
        if isinstance(dugum, (BosDugumu, IslevCagrisiDugumu)) and self._tahminli_tur(dugum, kapsam)[0] == "boş":
            return "boş"
        tur = self._alici_turu(dugum, kapsam) or self._yerlesik_nesne(dugum, kapsam)
        return "hücre" if tur is None and self._alici_kalip_sembolu(dugum, kapsam) is not None else tur

    def _ornekler(self, dugum, kapsam):
        """İfadenin alabileceği değerlerin örnekleri: küçük değişmezde değerin kendisi, türü bilinende türün temsilcileri; yoksa
        None."""
        deger = sabit_degeri(dugum) if not isinstance(dugum, ListeDugumu) or len(dugum.elemanlar) <= 100 else SABIT_YOK
        if deger is not SABIT_YOK and _kucuk_mu(deger):
            return [deger]
        tur = self._islenen_turu(dugum, kapsam)
        return kalip_ornekleri(self._alici_kalip_sembolu(dugum, kapsam).ad) if tur == "hücre" else temsilciler(tur)

    def _sira_ornekleri(self, dugum, kapsam):
        """Sıra ya da dilim sınırı olan ifadenin örnekleri. Yalnız türü denenir: tam sayı olabilen değerin sınırların dışında
        kalıp kalmadığına bakılmaz; türü bilinmeyen de tam sayı sayılır."""
        if dugum is None:
            return [None]
        deger = sabit_degeri(dugum)
        if isinstance(deger, Decimal) and deger != deger.to_integral_value():
            return [deger]
        tur = self._islenen_turu(dugum, kapsam)
        return [0] if tur in (None, "sayı", "kesir") else temsilciler(tur)

    def _kapsayici_ornekleri(self, dugum, kapsam):
        """Sırayla ya da anahtarla okunan değerin örnekleri: uzunluğu ve anahtarları bilinmediğinden dolu sayılır."""
        tur = self._alici_turu(dugum, kapsam)
        dolu = {"dizi": [[1, 2]], "metin": ["ab"], "sözlük": [_DoluSozluk()]}
        return dolu.get(tur) or self._ornekler(dugum, kapsam)

    def _kesinse_bildir(self, d, islev, *ornekler):
        """islev (calisma.islem, sira_al …) işlenenlerin bütün örneklerinde aynı iletiyle duruyorsa hatayı d'nin yerinde bildirir.
        Örneği None olan işlenenin türü bilinmiyordur. 'dene' bloğunda ve 'olmazsa'nın solunda program hatayı kendisi yakalar."""
        hata = None if self._yakalaniyor else kesin_hata(islev, *ornekler)
        if hata is not None:
            self.hata_ekle(mesaj=hata[0], satir=d.satir, sutun=d.sutun, ipucu=hata[1])
        return hata is not None

    def _islemi_denetle(self, d, sol, islec, sag, kapsam):
        """İki işlenenli işlem ve bileşik atama (calisma.islem). Hata bildirdiyse True."""
        if islec in ("==", "!=", "ve", "veya") or self._yakalaniyor:
            return False
        sol_tur, sag_tur = self._islenen_turu(sol, kapsam), self._islenen_turu(sag, kapsam)
        if sag_tur in _SAYISAL_TURLER and sol_tur in (None, *_SAYISAL_TURLER):  # sayılarda yalnız sıfıra bölme her zaman hatadır
            bolen = self._tahminli_tur(sag, kapsam)[1]
            sifir_mi = islec in ("/", "//", "%") and bolen == 0 and not isinstance(bolen, float)
            return sifir_mi and self._kesinse_bildir(d, lambda a: islem(a, islec, 0), temsilciler(sol_tur or "tam"))
        if sol_tur and sag_tur:
            return self._kesinse_bildir(d, lambda a, b: islem(a, islec, b), self._ornekler(sol, kapsam), self._ornekler(sag, kapsam))
        bilinen = sol_tur or sag_tur
        if bilinen in (None, *_SAYISAL_TURLER) or islec not in ("-", "/", "//", "%", "**"):
            return False
        # Yalnız sayılarla yapılan işlem, öteki işlenen ne olursa olsun hatadır: iletide türü yazılamaz, ipucu sayıyla denenince çıkandır
        ornekler = self._ornekler(sol if sol_tur else sag, kapsam)
        _, ipucu = kesin_hata(lambda a: islem(a, islec, 1), ornekler)
        self.hata_ekle(mesaj=f"'{islec}' işlemi yalnızca sayılar arasında yapılabilir ('{turkce_tur_adi(ornekler[0])}' verildi).",
                       satir=d.satir, sutun=d.sutun, ipucu=ipucu)
        return True

    def _sonucunu_sakla(self, d, hatali, kapsam):
        """Denetlenen işlemin sonuç türü: uzun işlem zincirinde tür her adımda baştan çıkarılmaz. Hatalı işlemin sonucu yoktur."""
        self._islem_turleri.pop(id(d), None)
        self._islem_turleri[id(d)] = d, (("herhangi", None) if hatali else self._tahminli_tur(d, kapsam))

    def _dongu_kaynagini_denetle(self, d, kaynak, kapsam):
        """'her'in üzerinde döndüğü değer."""
        if self._alici_turu(kaynak, kapsam) not in ("dizi", "metin", "sözlük", "küme"):
            self._kesinse_bildir(d, gez, self._ornekler(kaynak, kapsam))

    def _anahtari_denetle(self, d, anahtar, kapsam, islev=lambda k: sira_ata({}, k, 0)):
        """Sözlük anahtarı ya da (islev) küme öğesi değişmez bir değer olmalıdır."""
        if self._alici_turu(anahtar, kapsam) in ("dizi", "sözlük", "küme"):
            self._kesinse_bildir(d, islev, self._ornekler(anahtar, kapsam))

    def _sira_atamasini_denetle(self, d, kapsam):
        """'x[i] = …' ve 'x[i] += …' (d: AtamaDugumu; çoklu atamanın açılımında da)."""
        def ata(hedef, sira, *deger):
            if d.islec != "=" and not isinstance(hedef, dict):
                eski = sira_al(hedef, sira)
                if deger and isinstance(hedef, str):  # harfle işlem atamadan önce durabilir
                    islem(eski, d.islec[:-1], *deger)
            sira_ata(hedef, sira, 0)

        ornekler = [self._kapsayici_ornekleri(d.hedef.hedef, kapsam), self._sira_ornekleri(d.hedef.indeks, kapsam)]
        if d.islec != "=" and self._islenen_turu(d.deger, kapsam):
            ornekler.append(self._ornekler(d.deger, kapsam))
        self._kesinse_bildir(d, ata, *ornekler)

    # Bir koleksiyonun her öğesini tek argümanla geri çağıran yerleşikler: ascii ad -> (koleksiyon parametresi, işlev parametresi)
    _GERI_CAGRI_YERLESIKLERI = {
        "esle": ("dizi", "işlev"),
        "suz": ("dizi", "işlev"),
        "suzul": ("dizi", "işlev"),
        "sirala": ("dizi", "anahtar"),
        "siralan": ("dizi", "anahtar"),
        "grupla": ("dizi", "anahtar"),
        "say": ("dizi", "ölçüt"),
        "hepsi_mi": ("dizi", "ölçüt"),
        "herhangi_mi": ("dizi", "ölçüt"),
        "en_buyuk": ("dizi", "anahtar"),
        "en_kucuk": ("dizi", "anahtar"),
    }

    @staticmethod
    def _dolu_koleksiyon_mu(dugum, kapsam):
        """İfadenin çalışma anında en az bir öğe içerdiği kesin mi? Boş olabilecek koleksiyonda geri çağrı hiç çalışmaz."""
        if isinstance(dugum, (ListeDugumu, KumeDugumu)):
            return len(dugum.elemanlar) > 0
        if isinstance(dugum, MetinDugumu):
            return len(dugum.deger) > 0
        if isinstance(dugum, BicimliMetinDugumu):
            return any(isinstance(p, str) and len(p) > 0 for p in dugum.parcalar)
        if isinstance(dugum, IslevCagrisiDugumu) and isinstance(dugum.hedef, DegiskenDugumu) \
                and ascii_katla(dugum.hedef.ad) == "aralik" and len(dugum.argumanlar) in (2, 3):
            degerler = [sabit_degeri(a) for a in dugum.argumanlar]
            if all(isinstance(v, int) and not isinstance(v, bool) for v in degerler):
                bas, bit = degerler[0], degerler[1]
                adim = degerler[2] if len(degerler) == 3 else 1
                return (adim > 0 and bas <= bit) or (adim < 0 and bas >= bit)
        if isinstance(dugum, DegiskenDugumu):
            sem = kapsam.bul(dugum.ad)
            if sem is not None and isinstance(sem.deger, str) and len(sem.deger) > 0:
                return True
        return False

    def _cagrilabilir_cikar(self, dugum, kapsam):
        """İfade imzası bilinen bir işlev, kısa işlev ya da kalıpsa onu döndürür; yoksa None."""
        if isinstance(dugum, KisaIslevDugumu):
            return IslevSembolu(
                "isimsiz", list(dugum.parametreler), dugum.govde,
                dict(getattr(dugum, "varsayilanlar", None) or {}), satir=dugum.satir, sutun=dugum.sutun,
            )
        if isinstance(dugum, DegiskenDugumu):
            s = kapsam.bul(dugum.ad)
            if isinstance(s, (IslevSembolu, KalipSembolu)):
                return s
            if s is not None and s.cagrilabilir is not None:
                return s.cagrilabilir
            if s is not None and s.tur == "yerleşik":
                return _yerlesik_islev_sembolu(dugum.ad)
        if isinstance(dugum, NitelikErisimDugumu):
            mod = self._modul_uyeleri_bul(dugum.hedef, kapsam)
            if mod is not None:
                if dugum.nitelik in self._dinamik_kalip_nitelikleri:
                    return None
                u = mod.get(dugum.nitelik)
                if isinstance(u, (IslevSembolu, KalipSembolu)):
                    return u
                if u is not None and u.cagrilabilir is not None:
                    return u.cagrilabilir
        return None

    def _geri_cagri_denetle(self, ad, d, argumanlar, kapsam):
        """eşle/süz/sırala/... çağrısında koleksiyon kesinlikle boş değilse verilen işlevin 1 argümanla çağrılabilirliğini denetler."""
        if self._yakalaniyor:
            return
        bilgi = self._GERI_CAGRI_YERLESIKLERI.get(ascii_katla(ad))
        if bilgi is None:
            return
        kol_param, fn_param = bilgi
        konumsal = [a for a in argumanlar if not isinstance(a, AdliArgumanDugumu)]
        adli = [a for a in argumanlar if isinstance(a, AdliArgumanDugumu)]
        kol_dugum = konumsal[0] if konumsal else None
        fn_dugum = konumsal[1] if len(konumsal) >= 2 else None
        for a in adli:
            p_adi, _ = arguman_adini_coz(a.ad, [kol_param, fn_param, "ters"])
            if p_adi == kol_param:
                kol_dugum = a.deger
            elif p_adi == fn_param:
                fn_dugum = a.deger
        if kol_dugum is None or fn_dugum is None or not self._dolu_koleksiyon_mu(kol_dugum, kapsam):
            return
        hedef = self._cagrilabilir_cikar(fn_dugum, kapsam)
        if hedef is not None:
            kalip_mi = False
            if isinstance(hedef, KalipSembolu):
                kurucu = next((hedef.metotlar[k] for k in KURUCU_ADLARI if k in hedef.metotlar), None)
                kalip_mi = kurucu is None
                f_ad = hedef.ad if kalip_mi else kurucu.ad
                parametreler, varsayilanlar = (kalip_alan_adlari(hedef, eklenenler=False), ()) if kalip_mi else (kurucu.parametreler, kurucu.varsayilanlar)
                if not kalip_mi and parametreler and parametreler[0] in ("bu", "kendisi"):
                    parametreler = parametreler[1:]
            else:
                f_ad, parametreler, varsayilanlar = hedef.ad, hedef.parametreler, hedef.varsayilanlar
            try:
                parametreleri_bagla(f_ad, parametreler, dict.fromkeys(varsayilanlar), [None], [], d.satir, d.sutun, is_kalip=kalip_mi)
            except CalismaZamaniHatasi as h:
                self.hata_ekle(mesaj=h.mesaj, satir=h.satir, sutun=h.sutun, ipucu=h.ipucu)
            return
        if isinstance(fn_dugum, DegiskenDugumu):
            sem = kapsam.bul(fn_dugum.ad)
            if sem is not None and sem.tur == "yerleşik":
                islev = _yerlesik_ortami().get(fn_dugum.ad)
                if islev is not None:
                    import inspect
                    try:
                        inspect.signature(islev).bind(None)
                    except TypeError:
                        # İşlev tek argümanla çağrılamaz: gövdesine sıra gelmez, iletisi geri çağıran yerleşiğindir
                        hata = yerlesik_hatasi(_yerlesik_ortami()[ad], ad, [[[0]], [islev]])
                        if hata is not None:
                            self.hata_ekle(mesaj=hata[0], satir=d.satir, sutun=d.sutun, ipucu=hata[1])
                    except ValueError:
                        pass

    def _yerlesigi_denetle(self, ad, d, argumanlar, kapsam):
        """Yerleşik işlevin çağrısı: argümanlarının türü belliyse ve hiçbir değerde çalışmıyorsa bildirir. argumanlar: 'x.f(a)'
        yazımında alıcıyla birlikte."""
        self._geri_cagri_denetle(ad, d, argumanlar, kapsam)
        adli_mi = any(isinstance(a, AdliArgumanDugumu) for a in argumanlar)
        if adli_mi and not self._yakalaniyor and ad not in YERLESIK_PARAMETRELERI \
                and getattr(_yerlesik_ortami().get(ad), "_petek_bilgi", None) is None:
            self.hata_ekle(f"'{ad}' yerleşik işlevi adlı argüman desteklemiyor.", satir=d.satir, sutun=d.sutun)
        if self._yakalaniyor or ascii_katla(ad) not in _DENENEN_YERLESIKLER or adli_mi:
            return
        sabitler = [sabit_degeri(a) for a in argumanlar]
        if any(s is SABIT_YOK or not _kucuk_mu(s) for s in sabitler):
            ornekler = [temsilciler(self._islenen_turu(a, kapsam)) for a in argumanlar]
        else:
            ornekler = [[s] for s in sabitler]
        if None in ornekler:
            return
        islev = _yerlesik_ortami().get(ad)
        alici = getattr(d.hedef.hedef, "ad", None) if isinstance(d.hedef, NitelikErisimDugumu) else None
        hata = yerlesik_hatasi(islev, ad, ornekler, alici) if islev is not None else None
        if hata is not None:
            self.hata_ekle(mesaj=hata[0], satir=d.satir, sutun=d.sutun, ipucu=hata[1])

    # -------------------------------------------------------------------------
    # AST Denetim Ziyaretleri
    # -------------------------------------------------------------------------
    def denetle(self, ast):
        """Programı yorumlayıcının çalıştırdığı sırayla denetler: ad, onu bağlayan deyimden sonra tanımlıdır. Sonra çalışan
        işlev gövdeleri aşağıda bağlanan adları da görür (Kapsam.baglar)."""
        deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else (ast if isinstance(ast, list) else [ast])
        self._atanan_adlar, nitelikler, kaliplar = atama_hedefleri(deyimler)
        self._dinamik_kalip_nitelikleri |= nitelikler
        self._kalip_adlari |= kaliplar
        ana_gy = _gercek_dosya_yolu(self.dosya_adi)
        if ana_gy is not None:
            self._kovan_yigini.append(ana_gy)
        try:
            self._govde_ziyaret(deyimler, self.kuresel_kapsam)
        finally:
            if ana_gy is not None and self._kovan_yigini and self._kovan_yigini[-1] == ana_gy:
                self._kovan_yigini.pop()
        return self.hatalar, self.notlar

    # -------------------------------------------------------------------------
    # 'kullan' ve gövdelerin bağladığı adlar
    # -------------------------------------------------------------------------
    def _baglananlar(self, deyimler, dosya_adi, atanan):
        """Deyimlerin ve bloklarındakilerin bağladığı adlar, metindeki sırayla: (deyim, kesin mi, {ad: sembol}).
        atanan: dosyada atanan adlar (bkz. _kullan_adlari)."""
        for d, kesin, yakalar in govde_deyimleri(deyimler):
            tanim = tanim_sembolu(d)
            if tanim is not None:
                gelen = {d.ad: tanim}
            elif isinstance(d, AtamaDugumu) and d.islec == "=" and isinstance(d.hedef, DegiskenDugumu):
                gelen = {d.hedef.ad: _basit_deger_sembolu(d.hedef.ad, d.deger, satir=d.satir, sutun=d.sutun, rol="atama")}
            elif isinstance(d, (IcinDugumu, HerDugumu)):
                gelen = {ad: Sembol(ad, rol="atama") for ad in (d.degisken_adi, getattr(d, "degisken_adi2", None)) if ad}
                kesin = False
            elif isinstance(d, KullanDugumu):
                gelen = self._kullan_adlari(d, dosya_adi, atanan)
            else:
                continue
            for ad in yakalar:
                gelen.pop(ad, None)
            yield d, kesin, gelen

    def _baglantilar(self, deyimler, dosya_adi, atanan):
        """Gövdenin bağladığı adlar: {ad: [Baglanti]}."""
        baglar = KovanUyeleri()
        for sira, deyim in enumerate(deyimler):
            for d, kesin, gelen in self._baglananlar((deyim,), dosya_adi, atanan):
                kullan = d if isinstance(d, KullanDugumu) else None
                if kullan:
                    baglar.eksik = baglar.eksik or gelen.eksik
                    if gelen.hata and kesin and baglar.hata is None:
                        baglar.hata = d.satir, *gelen.hata
                    if gelen.dairesel_zincir and baglar.dairesel_zincir is None:
                        baglar.dairesel_zincir = gelen.dairesel_zincir
                for ad, sembol in gelen.items():
                    baglantilar = baglar.setdefault(ad, [])
                    son = baglantilar[-1] if baglantilar else None
                    if son and son.kesin and not son.kullan and isinstance(d, AtamaDugumu) and (son.sembol.sabit or son.sembol.turu_bildirilmis_mi()):
                        continue  # atama, adın sabitliğini ve bildirilen türünü değiştirmez
                    if son and sembol.rol == son.sembol.rol == "atama":  # art arda atamalar birbirinin yerini tutar
                        if kesin:
                            birlesik = sembol
                        elif son.sembol.tahmini_tur == sembol.tahmini_tur and son.sembol.cagrilabilir == sembol.cagrilabilir:
                            birlesik = sembol
                        else:
                            birlesik = Sembol(ad, rol="atama")
                        baglantilar[-1] = Baglanti(sira, birlesik, kesin or son.kesin, None)
                    else:
                        baglantilar.append(Baglanti(sira, sembol, kesin, kullan))
        return baglar

    def _kullan_hedefi(self, d, dosya_adi):
        """'kullan' satırının kovanı: (takma ad verilmezse bağlanan kısa adları, üyeleri)."""
        kisa_adlar, uyeler = (), KovanUyeleri()
        uyeler.eksik = True
        if isinstance(d.hedef, MetinDugumu):
            hedef = d.hedef.deger.strip()
            if hedef in ("cizim", "çizim"):
                kisa_adlar, uyeler = ("cizim", "çizim"), self._cizim_uyeleri()
            else:
                from petek.calisma import modul_yolu_coz, modul_bulunamadi_ipucu
                yol = modul_yolu_coz(hedef, dosya_adi)
                kisa_adlar = (os.path.splitext(os.path.basename((yol or hedef).rstrip("/\\")))[0],)
                if yol:
                    gy = os.path.realpath(yol)
                    cagiran_gy = _gercek_dosya_yolu(dosya_adi)
                    if cagiran_gy is not None and cagiran_gy == gy:
                        uyeler.hata = (f"'{os.path.basename(gy)}' kendini yükleyemez: zaten çalışıyor.", KENDINI_YUKLEME_IPUCU)
                        uyeler.kendini_yukleme = True
                    elif gy in self._kovan_yigini:
                        bas = len(self._kovan_yigini) - 1 - self._kovan_yigini[::-1].index(gy)
                        zincir = [os.path.basename(y) for y in [*self._kovan_yigini[bas:], gy]]
                        mevcut = self._kovanlar.get(gy)
                        uyeler = KovanUyeleri(mevcut) if mevcut is not None else KovanUyeleri()
                        uyeler.ad, uyeler.yol = kisa_adlar[0], yol
                        uyeler.eksik = True
                        uyeler.dairesel_zincir = zincir
                    else:
                        uyeler = self._kovan_uyeleri(yol, hedef)
                else:
                    uyeler.hata = (f"'{hedef}' kovanı (modülü) bulunamadı.",
                                   modul_bulunamadi_ipucu(hedef))
        return kisa_adlar, uyeler

    def _kullan_adlari(self, d, dosya_adi, atanan):
        """'kullan' satırının bağladığı adlar. Takma adsız 'kullan'da adlar o andaki değerleriyle sıradan değişken olarak
        kopyalanır; takma ad ve kovan adı ise kovanın canlı ad alanını (sabitleri dahil) gösterir."""
        kisa_adlar, uyeler = self._kullan_hedefi(d, dosya_adi)
        gelen = KovanUyeleri(() if d.takma_ad else {ad: s.degisik(sabit=False) for ad, s in uyeler.items()})
        gelen.eksik, gelen.hata = uyeler.eksik and not d.takma_ad, uyeler.hata
        gelen.kendini_yukleme = uyeler.kendini_yukleme
        gelen.dairesel_zincir = uyeler.dairesel_zincir
        for ad in (d.takma_ad,) if d.takma_ad else kisa_adlar:
            gelen[ad] = Sembol(ad, tur="modül", satir=d.satir, sutun=d.sutun)
            gelen[ad].modul_uyeleri = uyeler
        for ad in atanan & gelen.keys():
            gelen[ad] = Sembol(ad).degisik(bilinen=gelen[ad])
        return gelen

    def _cizim_uyeleri(self):
        if "cizim" not in self._kovanlar:
            from petek.cizim import KOVAN_ADLARI
            self._kovanlar["cizim"] = KovanUyeleri(
                {ad: Sembol(ad, tur="yerleşik") for ad in (*KOVAN_ADLARI, *map(ascii_katla, KOVAN_ADLARI))}
            )
        return self._kovanlar["cizim"]

    def _kovan_uyeleri(self, yol, hedef):
        """Kovan dosyası yüklenince kalan üst düzey adlar. Kovan çalıştırılmaz; içindeki hatalar bildirilmez."""
        anahtar = os.path.realpath(yol)
        if anahtar in self._kovanlar:
            return self._kovanlar[anahtar]
        uyeler = self._kovanlar[anahtar] = KovanUyeleri()
        uyeler.ad, uyeler.yol = os.path.splitext(os.path.basename(yol))[0], yol
        uyeler.eksik = True  # okunması sürerken: birbirini yükleyen kovanlar buraya geri gelir

        def yuklenemiyor(satir, mesaj, ipucu):
            yer = os.path.basename(yol) + (f" - Satır {satir}" if satir else "")
            return f"'{hedef}' kovanı yüklenemiyor ({yer}): {mesaj}", ipucu

        try:
            with open(yol, "r", encoding="utf-8") as fh:
                sc = SozcukCozumleyici(fh.read(), dosya_adi=yol)
            deyimler = SozdizimCozumleyici(sc.belirtecleri_al(), dosya_adi=yol, kaynak_kod=sc.kaynak_kod).ayristir().deyimler
        except PetekHatasi as ph:
            uyeler.hata = yuklenemiyor(ph.satir, ph.mesaj, ph.ipucu)
            return uyeler
        except (OSError, UnicodeDecodeError) as e:
            uyeler.hata = dosya_hatasi("kovanı (modülü) okunamadı", hedef, e)
            return uyeler
        except Exception:  # çözümleyicinin beklenmeyen hatası denetimi durdurmaz; kovanın adları bilinmez
            return uyeler

        uyeler.deyimler = deyimler
        atanan, nitelikler, kaliplar = atama_hedefleri(deyimler)
        self._dinamik_kalip_nitelikleri |= nitelikler
        self._kalip_adlari |= kaliplar
        kovan_oynak = set()
        for d, _, _ in govde_deyimleri(deyimler):
            if isinstance(d, IslevTanimDugumu):
                kovan_oynak |= disa_atananlar(d)
            elif isinstance(d, KalipTanimDugumu):
                kovan_oynak.update(*map(disa_atananlar, d.metotlar))
        self._kovan_yigini.append(anahtar)
        try:
            baglar = self._baglantilar(deyimler, yol, atanan)
            # İşlev içindeki 'kullan'lardan da yığına geri dönen dairesel bağları yakala
            if baglar.dairesel_zincir is None:
                from petek.calisma import modul_yolu_coz
                for dugum in agac_dugumleri(deyimler):
                    if isinstance(dugum, KullanDugumu) and isinstance(dugum.hedef, MetinDugumu):
                        alt_y = modul_yolu_coz(dugum.hedef.deger.strip(), yol)
                        if alt_y:
                            alt_gy = os.path.realpath(alt_y)
                            if alt_gy in self._kovan_yigini and alt_gy != anahtar:
                                bas = len(self._kovan_yigini) - 1 - self._kovan_yigini[::-1].index(alt_gy)
                                baglar.dairesel_zincir = [os.path.basename(y) for y in [*self._kovan_yigini[bas:], alt_gy]]
                                break
        finally:
            self._kovan_yigini.pop()
        for ad, baglantilar in baglar.items():
            son_kesin = max((i for i, b in enumerate(baglantilar) if b.kesin), default=0)
            sembol = tek_sembol(ad, [b.sembol for b in baglantilar[son_kesin:]])
            if ad in kovan_oynak and not sembol.sabit:
                # Kovanın kendi işlevleri bu değişkeni değiştirebilir: 'm.ad' sonraki çağrılarda değişebilir
                sembol = sembol.degeri_bilinmeyen()
            elif ad in atanan and isinstance(sembol, (IslevSembolu, KalipSembolu)):
                sembol = Sembol(ad)
            elif isinstance(sembol, (IslevSembolu, KalipSembolu)) and getattr(sembol, "kovan", None) is None:
                sembol.kovan = uyeler
            uyeler[ad] = sembol
        uyeler.eksik = baglar.eksik
        uyeler.dairesel_zincir = baglar.dairesel_zincir
        if baglar.hata:
            uyeler.hata = yuklenemiyor(*baglar.hata)
        return uyeler

    def _ziyaret_Kullan(self, d, kapsam):
        self._ziyaret(d.hedef, kapsam)
        gelen = self._kullan_adlari(d, self.dosya_adi, self._atanan_adlar)
        # Koşullu blokta ya da işlevde yüklenemeyen kovan sorun olmayabilir (dene ... yakala ile isteğe bağlı kovan)
        kosulsuz = kapsam.degisen is None and not kapsam.sonra_mi_calisir() and not self._yakalaniyor
        if gelen.hata and kosulsuz and self.dosya_adi not in ("<kod>", "<test>", None, ""):
            self.hata_ekle(mesaj=gelen.hata[0], satir=d.satir, sutun=d.sutun, ipucu=gelen.hata[1])
        elif gelen.kendini_yukleme and not self._yakalaniyor and self.dosya_adi not in ("<kod>", "<test>", None, ""):
            self.not_ekle(mesaj=gelen.hata[0], satir=d.satir, sutun=d.sutun, ipucu=gelen.hata[1], seviye="uyarı")
        if gelen.dairesel_zincir:
            anahtar = (d.satir, tuple(gelen.dairesel_zincir))
            if anahtar not in self._dairesel_uyarilar:
                self._dairesel_uyarilar.add(anahtar)
                self.not_ekle(
                    mesaj=f"Dairesel 'kullan' ({' → '.join(gelen.dairesel_zincir)}): dosya ikinci kez çalıştırılmaz.",
                    satir=d.satir,
                    sutun=d.sutun,
                    ipucu="Ortak tanımları ayrı bir dosyaya al ya da kullanımı bir işlevin içine taşı.",
                    seviye="uyarı",
                )
        kapsam.eksik = kapsam.eksik or gelen.eksik
        for ad, sembol in gelen.items():
            kapsam.tanimla(ad, sembol)

    def _kullandan_once_bildir(self, ad, d, kapsam):
        """Görünmeyen adı aşağıdaki bir 'kullan' satırı getiriyorsa onu söyleyen hatayı ekler."""
        kullan = kapsam.sonraki_kullan(ad)
        if kullan is None:
            return False
        kovan = f' "{kullan.hedef.deger}"' if isinstance(kullan.hedef, MetinDugumu) else ""
        self.hata_ekle(
            mesaj=f"'{ad}' adını, onu getiren 'kullan' satırından önce kullanıyorsun.",
            satir=d.satir, sutun=d.sutun,
            ipucu=f"'kullan{kovan}' satırını (satır {kullan.satir}) bu satırın üstüne taşı."
        )
        return True

    def _blok_ziyaret(self, deyimler, kapsam):
        for d in deyimler:
            self._ziyaret(d, kapsam)

    def _govde_ziyaret(self, deyimler, kapsam, disa_atanan=()):
        """Program ya da işlev gövdesi (eğitim kipi). disa_atanan: işlevin, dışında bağlıysa dıştakini değiştiren atamalarının adları."""
        kapsam.deyimler = deyimler
        kapsam.baglar = self._baglantilar(deyimler, self.dosya_adi, self._atanan_adlar)
        def degisken_mi(sembol):
            return sembol is not None and sembol.tur != "yerleşik"  # yerleşiğin adına atama işlevde yeni değişken açar

        oynak = {ad for ad in disa_atanan if degisken_mi(kapsam.parent.bul(ad, True))}
        for d, _, _ in govde_deyimleri(deyimler):
            if isinstance(d, IslevTanimDugumu):
                oynak |= disa_atananlar(d)
            elif isinstance(d, KalipTanimDugumu):
                oynak.update(*map(disa_atananlar, d.metotlar))
        kapsam.oynak = {ad for ad in oynak if ad not in _YERLESIK_ADLAR or degisken_mi(kapsam.bul(ad, True))}
        for sira, d in enumerate(deyimler):
            kapsam.sira = sira
            self._ziyaret(d, kapsam)

    def _kosullu_ziyaret(self, dallar, kapsam, tam=False, yarida=False, ilk=(), hata_adi=None):
        """Koşul, seçim, döngü ya da 'dene' blokları (eğitim kipi): [(önce hesaplanan koşul ya da None, blok)]. En çok biri, 'tam'
        ise mutlaka biri çalışır. Blok kapsam açmaz ama çalışmamış da olabilir: bağladığı adın sonrasında neyi gösterdiği, gelinebilecek
        bütün yollarda aynıysa bilinir. yarida: blok yarıda bırakılıp sonrasına geçilebilir (döngü, 'dene'); ilk: blok başlarken
        bağlanan semboller; hata_adi: 'yakala' ya da 'süresince' bloğuna yerel ad, bloktan sonra eskiden gösterdiğini gösterir."""
        dis = kapsam.degisen, kapsam.blok, kapsam.atlanabilir
        yollar = {}  # {ad: (önceden bu gövdede gösterdiği, önceden görünen, [her dalın sonunda gösterdiği], [bütün bağlandıkları])}
        for kosul, blok in dallar:
            self._atlanabilir_ziyaret(kosul, kapsam)
            kapsam.degisen, kapsam.blok, kapsam.atlanabilir = {}, blok, False
            for sembol in ilk:
                kapsam.tanimla(sembol.ad, sembol)
            self._blok_ziyaret(blok, kapsam)
            degisen = kapsam.degisen
            kapsam.degisen, kapsam.blok, kapsam.atlanabilir = dis
            for ad, (yerel, gorunen, *baglananlar) in degisen.items():
                son = kapsam.semboller.pop(ad)  # öteki dallar bu dalın bağladığını görmez
                if yerel is not None:
                    kapsam.semboller[ad] = yerel
                if ad != hata_adi:
                    *_, sonlar, hepsi = yollar.setdefault(ad, (yerel, gorunen, [], []))
                    sonlar.append(son)
                    hepsi += baglananlar
        for ad, (yerel, gorunen, sonlar, hepsi) in yollar.items():
            adaylar = hepsi if yarida else sonlar
            if yarida or not (tam and len(sonlar) == len(dallar)):
                adaylar = [gorunen, yerel and gorunen, *adaylar]  # yerel yoksa ad bu gövdede hâlâ bağlanmamış olabilir
            sembol = kapsam.semboller[ad] = tek_sembol(ad, adaylar)
            if kapsam.degisen is not None:
                kapsam.degisen.setdefault(ad, [yerel, gorunen]).extend((*hepsi, sembol))

    def _dongu_ziyaret(self, govde, kapsam, degiskenler=()):
        """Döngü gövdesi. İlk turdan sonra adlar, gövdenin önceki turlarda bağladıklarını da gösterebilir."""
        ilk = {}
        for d, _, gelen in self._baglananlar(govde, self.dosya_adi, self._atanan_adlar):
            if isinstance(d, KullanDugumu):
                kapsam.eksik = kapsam.eksik or gelen.eksik
            for ad, sembol in gelen.items():
                onceki = ilk.get(ad) or kapsam.bul(ad)
                if onceki is None:
                    continue  # ilk kez döngüde bağlanıyor (bkz. _onceki_turdan_mi)
                if not onceki.belki_yok and ((onceki.sabit and ad in kapsam.semboller) or (sembol.rol == "atama" and (onceki.sabit or onceki.turu_bildirilmis_mi()))):
                    continue  # döngüdeki satır adın tanımını değiştirmez
                yerel = kapsam.semboller.get(ad)
                ilk[ad] = tek_sembol(ad, [onceki, yerel and onceki, sembol if ad not in kapsam.oynak else Sembol(ad)])
                ilk[ad] = ilk[ad].degisik(bilinen=onceki.bilinen or onceki)
        kapsam.cagri += 1  # gövdedeki çağrılar önceki turlarda yapılmış olabilir
        dis, kapsam.dongu = kapsam.dongu, kapsam.dongu or govde
        self._kosullu_ziyaret([(None, govde)], kapsam, yarida=True, ilk=(*ilk.values(), *degiskenler))
        kapsam.dongu = dis

    def _atlanabilir_ziyaret(self, d, kapsam):
        """Bulunduğu blok çalışırken her zaman hesaplanmayan ya da hatası yakalanan ifade ('ve'nin sağı, koşul ifadesinin dalları)."""
        govde = kapsam._govde()
        dis, govde.atlanabilir = govde.atlanabilir, True
        self._ziyaret(d, kapsam)
        govde.atlanabilir = dis

    def _onceki_turdan_mi(self, ad, kapsam):
        """Henüz bağlanmamış görünen ad, döngünün önceki bir turunda bağlanmış olabilir mi? Bağlandığı yere bu okumadan geçmeden
        varılabiliyorsa evet; okumayla aynı blokta, okumadan sonra bağlanıyorsa ilk okuma her zaman hatadır."""
        govde = kapsam._govde()
        if govde.dongu is None:
            return False
        return self._baglama_sayilari(govde.dongu)[ad] > (0 if govde.atlanabilir else self._baglama_sayilari(govde.blok)[ad])

    def _baglama_sayilari(self, blok):
        """Bloktaki kaç deyimin hangi adı bağladığı: {ad: sayı}. Blok bir kez taranır."""
        if id(blok) not in self._blok_adlari:
            self._blok_adlari[id(blok)] = Counter(ad for _, _, gelen in self._baglananlar(blok, self.dosya_adi, self._atanan_adlar) for ad in gelen)
        return self._blok_adlari[id(blok)]

    def _gorunmeyen_olabilir_mi(self, ad, kapsam):
        """Görünmeyen ad yine de bağlı olabilir mi? Bilinmeyen adlar getiren bir kovandan ya da döngünün önceki bir turundan gelir."""
        return kapsam.eksik_mi() or self._onceki_turdan_mi(ad, kapsam)

    def _sonraki_tanim(self, ad, kapsam):
        """Çalışma sırası gelmiş üst düzey kodda henüz bağlanmamış adı programın aşağısında bağlayan deyimin sembolü; yoksa None."""
        if kapsam.sonra_mi_calisir():
            return None
        return next((b.sembol for b in self.kuresel_kapsam.baglar.get(ad, ()) if b.kesin and not b.kullan), None)

    def _ziyaret(self, d, kapsam):
        if d is None:
            return

        if isinstance(d, DegiskenTanimDugumu):
            self._ziyaret_DegiskenTanim(d, kapsam)
        elif isinstance(d, IfadeDeyimiDugumu):
            self._ziyaret(d.ifade, kapsam)
        elif isinstance(d, AtamaDugumu):
            self._ziyaret_Atama(d, kapsam)
        elif isinstance(d, CokluAtamaDugumu):
            self._ziyaret_CokluAtama(d, kapsam)
        elif isinstance(d, CokluAtamaOgesiDugumu):
            pass
        elif isinstance(d, SecimIfadesiDugumu):
            self._ziyaret(d.hedef, kapsam)
            self._yinelenen_dallari_uyar(d.durumlar)
            for desen, deger in d.durumlar:
                self._atlanabilir_ziyaret(desen, kapsam)
                self._atlanabilir_ziyaret(deger, kapsam)
            self._atlanabilir_ziyaret(d.varsayilan, kapsam)
        elif isinstance(d, CokluDesenDugumu):
            for desen in d.desenler:
                self._ziyaret(desen, kapsam)
        elif isinstance(d, AralikDeseniDugumu):
            self._ziyaret(d.baslangic, kapsam)
            self._ziyaret(d.bitis, kapsam)
            self._secim_araligi_denetle(d, kapsam)
        elif isinstance(d, IslevTanimDugumu):
            self._ziyaret_IslevTanim(d, kapsam)
        elif isinstance(d, KalipTanimDugumu):
            self._ziyaret_KalipTanim(d, kapsam)
        elif isinstance(d, DondurDugumu):
            self._ziyaret_Dondur(d, kapsam)
        elif isinstance(d, HataDondurDugumu):
            if d.deger:
                self._ziyaret(d.deger, kapsam)
        elif isinstance(d, SozlesmeDugumu):
            self._ziyaret(d.kosul, kapsam)
            self._atlanabilir_ziyaret(d.mesaj, kapsam)
        elif isinstance(d, IslevCagrisiDugumu):
            self._ziyaret_IslevCagrisi(d, kapsam)
            govde = kapsam._govde()
            if govde.oynak and self._program_calistirir_mi(d, kapsam):
                govde.cagri += 1
        elif isinstance(d, EngelliCagriDugumu):
            self._ziyaret(d.kosul, kapsam)
            self._atlanabilir_ziyaret(d.cagri, kapsam)
        elif isinstance(d, AkisCagriDugumu):
            self._ziyaret(d.cagri, kapsam)
            if not isinstance(d.cagri.hedef, NitelikErisimDugumu) and not any(
                not isinstance(a, AdliArgumanDugumu) for a in d.cagri.argumanlar
            ):
                self.hata_ekle(
                    mesaj=f"'){d.ek}' eki için çağrıda en az bir alıcı veya konumsal argüman bulunmalıdır.",
                    satir=d.satir,
                    sutun=d.sutun,
                    ipucu=f"Örnek: liste.ekle(x){d.ek} veya ekle(liste, x){d.ek}"
                )
        elif isinstance(d, ZincirCagriDugumu):
            self._ziyaret(d.cagri, kapsam)
            eski_ch = getattr(self, "_cagri_hedefi", None)
            self._cagri_hedefi = d.isleyici
            try:
                self._atlanabilir_ziyaret(d.isleyici, kapsam)
            finally:
                self._cagri_hedefi = eski_ch
            kapsam._govde().cagri += 1  # işleyici de çağrılır
        elif isinstance(d, DegiskenDugumu):
            self._ziyaret_Degisken(d, kapsam)
        elif isinstance(d, EgerDugumu):
            self._ziyaret_Eger(d, kapsam)
        elif isinstance(d, (IkenDugumu, OlanaKadarDugumu)):
            self._ziyaret(d.kosul, kapsam)
            self._dongu_ziyaret(d.govde, kapsam)
        elif isinstance(d, KezTekrarlaDugumu):
            self._ziyaret(d.adet, kapsam)
            self._kesinse_bildir(d, tekrar_sayisi, self._ornekler(d.adet, kapsam))
            self._dongu_ziyaret(d.govde, kapsam)
        elif isinstance(d, SurekliTekrarlaDugumu):
            self._dongu_ziyaret(d.govde, kapsam)
        elif isinstance(d, IcinDugumu):
            self._ziyaret_Icin(d, kapsam)
        elif isinstance(d, HerDugumu):
            self._ziyaret_Her(d, kapsam)
        elif isinstance(d, ListeUreticiDugumu):
            self._ziyaret_ListeUretici(d, kapsam)
        elif isinstance(d, SozlukUreticiDugumu):
            self._ziyaret_SozlukUretici(d, kapsam)
        elif isinstance(d, SecimDugumu):
            self._ziyaret_Secim(d, kapsam)
        elif isinstance(d, DeneDugumu):
            self._ziyaret_Dene(d, kapsam)
        elif isinstance(d, KullanDugumu):
            self._ziyaret_Kullan(d, kapsam)
        elif isinstance(d, AriGorevDugumu):
            (d.cagri.cagri if isinstance(d.cagri, EngelliCagriDugumu) else d.cagri).arida = True
            self._ziyaret(d.cagri, kapsam)
        elif isinstance(d, SuresinceDugumu):
            self._ziyaret_Suresince(d, kapsam)
        elif isinstance(d, IkiTerimliIslemDugumu):
            self._ziyaret(d.sol, kapsam)
            if d.islec in ("ve", "veya"):
                self._atlanabilir_ziyaret(d.sag, kapsam)
            else:
                self._ziyaret(d.sag, kapsam)
            self._sonucunu_sakla(d, self._islemi_denetle(d, d.sol.sag if d.zincirli else d.sol, d.islec, d.sag, kapsam), kapsam)
        elif isinstance(d, TekTerimliIslemDugumu):
            self._ziyaret(d.ifade, kapsam)
            hatali = d.islec in ("-", "+") and self._alici_turu(d.ifade, kapsam) not in _SAYISAL_TURLER \
                and self._kesinse_bildir(d, lambda a: tekli(d.islec, a), self._ornekler(d.ifade, kapsam))
            self._sonucunu_sakla(d, hatali, kapsam)
        elif isinstance(d, IndeksErisimDugumu):
            self._ziyaret(d.hedef, kapsam)
            self._ziyaret(d.indeks, kapsam)
            if not getattr(d, "uzaklik_mi", False):
                self._kesinse_bildir(d, sira_al, self._kapsayici_ornekleri(d.hedef, kapsam), self._sira_ornekleri(d.indeks, kapsam))
        elif isinstance(d, DilimDugumu):
            self._ziyaret(d.hedef, kapsam)
            if d.baslangic:
                self._ziyaret(d.baslangic, kapsam)
            if d.bitis:
                self._ziyaret(d.bitis, kapsam)
            if d.adim:
                self._ziyaret(d.adim, kapsam)
            bas, bit, adim = (self._sira_ornekleri(s, kapsam) for s in (d.baslangic, d.bitis, d.adim))
            if adim == [0] and sabit_degeri(d.adim) != 0:
                adim = [1]  # değeri bilinmeyen adım 0 sayılmaz
            self._kesinse_bildir(d, dilim, self._ornekler(d.hedef, kapsam) or [[1, 2]], bas, bit, adim)
        elif isinstance(d, NitelikErisimDugumu):
            self._ziyaret(d.hedef, kapsam)
            self._nitelik_denetle(d, kapsam)
        elif isinstance(d, (ListeDugumu, KumeDugumu)):
            if tek_aralikli_liste_mi(d):
                self.not_ekle("Köşeli parantez içindeki aralık tek öğe sayılır; sayılar o öğenin içinde kalır.",
                              satir=d.satir, sutun=d.sutun, seviye="uyarı",
                              ipucu="Aralık zaten bir listedir, köşeli parantezi kaldır: 1 .. 5. İç içe liste istiyorsan [aralık(1, 5)] yaz.")
            for e in d.elemanlar:
                self._ziyaret(e, kapsam)
                if isinstance(d, KumeDugumu):
                    self._anahtari_denetle(e, e, kapsam, Kume().ekle)
        elif isinstance(d, SozlukDugumu):
            gorulen_anahtarlar = {}
            for k, v in d.ciftler:
                self._ziyaret(k, kapsam)
                self._ziyaret(v, kapsam)
                self._anahtari_denetle(d, k, kapsam)
                k_val = sabit_degeri(k)
                if k_val is not SABIT_YOK:
                    try:
                        hash(k_val)
                    except TypeError:
                        k_val = SABIT_YOK
                if k_val is not SABIT_YOK:
                    if k_val in gorulen_anahtarlar:
                        ilk_satir = gorulen_anahtarlar[k_val]
                        self.not_ekle(
                            f"Sözlükte {deger_temsil(k_val)} anahtarı zaten {ilk_satir}. satırda verilmiş; son verilen geçerli olur.",
                            satir=k.satir, sutun=k.sutun,
                            ipucu="Yinelenen anahtarlardan birini kaldır veya adını değiştir.",
                            seviye="uyarı",
                        )
                    else:
                        gorulen_anahtarlar[k_val] = k.satir
        elif isinstance(d, YoksaDugumu):
            self._ziyaret(d.sol, kapsam)
            self._atlanabilir_ziyaret(d.sag, kapsam)
        elif isinstance(d, OlmazsaDugumu):
            self._yakalaniyor += 1
            self._atlanabilir_ziyaret(d.sol, kapsam)
            self._yakalaniyor -= 1
            if d.kip == "dondur":
                if not kapsam.islev_icinde_mi():
                    self.hata_ekle(
                        mesaj="'olmazsa döndür' yalnızca işlev içinde kullanılabilir.",
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu="Üst düzeyde varsayılan değer ('olmazsa değer') veya hata yakalama ('olmazsa h => ...') kullan."
                    )
            elif d.kip == "yakala":
                ic_kapsam = Kapsam(parent=kapsam)
                ic_kapsam.tanimla(d.hata_adi, Sembol(d.hata_adi, tur="metin", sabit=True, dugum=d, satir=d.satir, sutun=d.sutun))
                self._atlanabilir_ziyaret(d.sag, ic_kapsam)
            else:
                self._atlanabilir_ziyaret(d.sag, kapsam)
        elif isinstance(d, KosulIfadesiDugumu):
            for i, (k, v) in enumerate(d.dallar):
                (self._atlanabilir_ziyaret if i else self._ziyaret)(k, kapsam)
                self._atlanabilir_ziyaret(v, kapsam)
            self._atlanabilir_ziyaret(d.varsayilan, kapsam)
        elif isinstance(d, IcindeDugumu):
            self._ziyaret(d.eleman, kapsam)
            self._ziyaret(d.koleksiyon, kapsam)
            self._kesinse_bildir(d, icinde, self._ornekler(d.eleman, kapsam) or [0], self._ornekler(d.koleksiyon, kapsam))
        elif isinstance(d, KisaIslevDugumu):
            for v_dugumu in getattr(d, "varsayilanlar", {}).values():
                if isinstance(v_dugumu, Dugum):
                    self._ziyaret(v_dugumu, Kapsam(parent=kapsam, is_islev=True))
            ic_kapsam = Kapsam(parent=kapsam, is_islev=True)
            for p in d.parametreler:
                ic_kapsam.tanimla(p, Sembol(p, tur="herhangi"))
            self._ziyaret(d.govde, ic_kapsam)
        elif isinstance(d, BicimliMetinDugumu):
            for p in d.parcalar:
                if isinstance(p, Dugum):
                    self._ziyaret(p, kapsam)

    def _ziyaret_DegiskenTanim(self, d, kapsam):
        if d.tur:
            self.kanonik_kontrol(d.tur, d.satir, d.sutun)

        if d.deger is not None:
            self._ziyaret(d.deger, kapsam)
            if d.tur:
                kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(d.deger, kapsam)
                uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(d.tur, kaynak_tur, kaynak_val, d.deger, kapsam)
                if not uyumlu:
                    if "boş değeri yalnızca" in str(hata_mesaji) or "aralığın dışındadır" in str(hata_mesaji) or "ondalıklı" in str(hata_mesaji) or "eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji):
                        mesaj = hata_mesaji
                    else:
                        mesaj = f"'{d.ad}' değişkenini '{self.tur_metni(d.tur)}' olarak bildirdin, fakat '{kaynak_tur}' türünde değer atıyorsun."
                    self.hata_ekle(
                        mesaj=mesaj,
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=ipucu, bildirim=True
                    )

        mevcut = kapsam.semboller.get(d.ad)
        if self._sabit_atama_denetle(mevcut, d, "yeni bir değişken tanımlayabilirsin"):
            return
        sembol = Sembol(d.ad, tur=d.tur, sabit=d.sabit, dugum=d, satir=d.satir, sutun=d.sutun)
        tur, _ = self._tahminli_tur(d.deger, kapsam) if d.deger is not None else (None, None)
        self._degersiz_atamayi_uyar(d.ad, d, kapsam)
        if d.tur is None:
            sembol.tahmini_tur = tur if tur != "herhangi" else None
        if d.deger is not None:
            sembol.cagrilabilir = self._cagrilabilir_cikar(d.deger, kapsam)
        if not kapsam.is_kalip:
            self._ad_golgesi_uyar(d.ad, tur, d, mevcut or (kapsam.bul(d.ad) if d.ad in self._YAZ_ADLARI else None))
        kapsam.tanimla(d.ad, sembol)

    def _ziyaret_Atama(self, d, kapsam):
        self._ziyaret(d.deger, kapsam)

        if isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            sembol = kapsam.semboller.get(ad) if (kapsam.is_kalip and d.islec == "=") else kapsam.bul(ad)
            if sembol is None and d.islec != "=":
                self._gorunmeyeni_bildir(ad, d, kapsam)
            elif d.islec != "=" and sembol.tur in ("yerleşik", "işlev", "kalıp"):
                self.hata_ekle(
                    mesaj=f"'{ad}' burada bir {'kalıbın' if sembol.tur == 'kalıp' else 'işlevin'} adı; '{d.islec}' ile değiştirilemez.",
                    satir=d.satir,
                    sutun=d.sutun,
                    ipucu=f"Bu adı değişken olarak kullanıyorsan önce '=' ile bir başlangıç değeri ver: {ad} = 0"
                )
            elif self._sabit_atama_denetle(sembol, d, "yeni bir değişken tanımlayabilirsin"):
                pass
            elif d.islec != "=" and self._islemi_denetle(d, d.hedef, d.islec[:-1], d.deger, kapsam):
                pass
            elif sembol is not None and sembol.turu_bildirilmis_mi() and not sembol.belki_yok:
                kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(d.deger, kapsam)
                if d.islec != "=":
                    kaynak_val = None  # 'x += -5': atanan değer sağ taraf değil, işlemin sonucudur
                uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(sembol.tur, kaynak_tur, kaynak_val, d.deger, kapsam)
                if not uyumlu:
                    if "boş değeri yalnızca" in str(hata_mesaji) or "aralığın dışındadır" in str(hata_mesaji) or "ondalıklı" in str(hata_mesaji) or "eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji):
                        mesaj = hata_mesaji
                    else:
                        mesaj = f"'{ad}' değişkeni '{self.tur_metni(sembol.tur)}' türünde, fakat '{kaynak_tur}' türünde değer atıyorsun."
                    self.hata_ekle(
                        mesaj=mesaj,
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=ipucu, bildirim=True
                    )
            else:
                deger = d.deger if d.islec == "=" else IkiTerimliIslemDugumu(d.hedef, d.islec[:-1], d.deger, d.satir, d.sutun)
                tur, _ = self._tahminli_tur(deger, kapsam)
                self._ad_golgesi_uyar(ad, tur, d, sembol)
                if d.islec == "=":
                    self._degersiz_atamayi_uyar(ad, d, kapsam)
                yeni_sem = Sembol(ad, dugum=d, satir=d.satir, sutun=d.sutun)
                yeni_sem.tahmini_tur = tur if tur != "herhangi" else None
                if d.islec == "=":
                    yeni_sem.cagrilabilir = self._cagrilabilir_cikar(d.deger, kapsam)
                kapsam.tanimla(ad, yeni_sem)
        else:
            if isinstance(d.hedef, NitelikErisimDugumu):
                self._dinamik_kalip_nitelikleri.add(d.hedef.nitelik)
                if d.islec == "=":
                    ust_sem = self._alici_kalip_sembolu(d.hedef.hedef, kapsam)
                    if isinstance(ust_sem, KalipSembolu):
                        alan_turleri = getattr(ust_sem, "alan_turleri", None)
                        if alan_turleri is not None and d.hedef.nitelik in alan_turleri:
                            yeni_tur, _ = self.ifade_turu_ve_degeri_cikar(d.deger, kapsam)
                            if yeni_tur != alan_turleri[d.hedef.nitelik]:
                                alan_turleri.pop(d.hedef.nitelik, None)
                self._ziyaret(d.hedef.hedef, kapsam)
                if d.islec != "=":
                    self._nitelik_denetle(d.hedef, kapsam, yazma=False)
                self._nitelik_denetle(d.hedef, kapsam, yazma=True)
            elif isinstance(d.hedef, IndeksErisimDugumu) and not getattr(d.hedef, "uzaklik_mi", False):
                self._ziyaret(d.hedef.hedef, kapsam)
                self._ziyaret(d.hedef.indeks, kapsam)
                self._sira_atamasini_denetle(d, kapsam)
            else:
                self._ziyaret(d.hedef, kapsam)

    def _ziyaret_CokluAtama(self, d, kapsam):
        """Önce bütün sağ taraf, sonra hedefler soldan sağa (yorumlayıcıyla aynı sıra); her hedef
        sıradan atama/tanım kurallarıyla (sabit koruması, kapsam, erken kullanım) denetlenir."""
        for deger in d.degerler:
            self._ziyaret(deger, kapsam)
        if len(d.degerler) == len(d.hedefler):
            turler = [self.ifade_turu_ve_degeri_cikar(v, kapsam) for v in d.degerler], [self._tahminli_tur(v, kapsam) for v in d.degerler]
        else:
            turler = (), ()
            kaynak = d.degerler[0]
            if isinstance(kaynak, ListeDugumu) and len(kaynak.elemanlar) != len(d.hedefler):
                n = len(kaynak.elemanlar)
                self.hata_ekle(
                    mesaj=f"Çözülecek listede {n} öğe var, ancak {len(d.hedefler)} hedef verildi.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Sol tarafta tam {n} hedef yaz veya liste uzunluğunu denetle.",
                )
            elif isinstance(kaynak, MetinDugumu) and len(kaynak.deger) != len(d.hedefler):
                n = len(kaynak.deger)
                self.hata_ekle(
                    mesaj=f"Çözülecek metinde {n} karakter var, ancak {len(d.hedefler)} hedef verildi.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Sol tarafta tam {n} hedef yaz veya metin uzunluğunu denetle.",
                )
            elif isinstance(kaynak, (SayiDugumu, MantikDugumu, BosDugumu, SozlukDugumu)):
                tur_adi = {SayiDugumu: "sayı", MantikDugumu: "mantık", BosDugumu: "boş", SozlukDugumu: "sözlük"}[type(kaynak)]
                self.hata_ekle(
                    mesaj=f"{tur_adi} türü çoklu atamada çözülemez.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu="Çoklu atamada sağ taraf virgüllü değerler (a, b = 1, 2) ya da uygun uzunlukta bir liste/metin olmalıdır.",
                )
            elif self._alici_turu(kaynak, kapsam) not in ("dizi", "metin"):  # uzunluk bilinmez, tür belli
                self._kesinse_bildir(d, lambda v: sira_coz(v, len(d.hedefler)), self._ornekler(kaynak, kapsam))
        self._coklu_turler.append(turler)
        try:
            for deyim in coklu_atama_acilimi(d):
                self._ziyaret(deyim, kapsam)
        finally:
            self._coklu_turler.pop()

    def _secim_araligi_denetle(self, d, kapsam):
        """Seçim aralığının iki ucu da sayı ya da ikisi de metin olmalıdır (değişmez uçlar için)."""
        def uc_turu(dugum):
            if isinstance(dugum, MantikDugumu):
                return "mantık"
            if isinstance(dugum, (MetinDugumu, BicimliMetinDugumu)):
                return "metin"
            if isinstance(dugum, SayiDugumu) or (
                isinstance(dugum, TekTerimliIslemDugumu) and dugum.islec == "-" and isinstance(dugum.ifade, SayiDugumu)
            ):
                return "sayı"
            return None
        bas, bit = uc_turu(d.baslangic), uc_turu(d.bitis)
        if "mantık" in (bas, bit) or (bas and bit and bas != bit):
            self.hata_ekle(
                mesaj="Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.",
                satir=d.satir, sutun=d.sutun,
                ipucu='Örnek: 85 .. 100 veya "a" .. "z"',
            )

    def _ziyaret_IslevTanim(self, d, kapsam, ust_kapsama_ekle=True):
        if d.donus_turu:
            self.kanonik_kontrol(d.donus_turu, d.satir, d.sutun)

        for p_adi, p_tur in d.parametre_turleri.items():
            self.kanonik_kontrol(p_tur, d.satir, d.sutun)

        cagri_kapsami = Kapsam(parent=kapsam, is_islev=True)  # varsayılan değerler her çağrıda hesaplanır
        for p_adi, v_dugumu in d.varsayilanlar.items():
            self._ziyaret(v_dugumu, cagri_kapsami)
            if p_adi in d.parametre_turleri:
                p_tur = d.parametre_turleri[p_adi]
                kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(v_dugumu, cagri_kapsami)
                uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(p_tur, kaynak_tur, kaynak_val, v_dugumu, cagri_kapsami)
                if not uyumlu:
                    mesaj = hata_mesaji if ("eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji)) else f"'{d.ad}' işlevinin '{p_adi}' varsayılan değeri '{self.tur_metni(p_tur)}' türüyle uyumsuz."
                    self.hata_ekle(
                        mesaj=mesaj,
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=ipucu, bildirim=True
                    )

        islev_sembolu = tanim_sembolu(d)
        if ust_kapsama_ekle and not self._sabit_atama_denetle(kapsam.semboller.get(d.ad), d, "işleve başka bir ad verebilirsin"):
            kapsam.tanimla(d.ad, islev_sembolu)

        # İşlev içi yerel kapsam
        yerel_kapsam = Kapsam(parent=kapsam, is_islev=True, islev_sembolu=islev_sembolu)
        for p in d.parametreler:
            p_tur = d.parametre_turleri.get(p, None)
            if p_tur is None and not ust_kapsama_ekle and p in ("bu", "kendisi"):
                ust_bu = kapsam.bul(p)
                if ust_bu is not None:
                    p_tur = ust_bu.tur
            yerel_kapsam.tanimla(p, Sembol(p, tur=p_tur, satir=d.satir, sutun=d.sutun))

        self._govde_ziyaret(d.govde, yerel_kapsam, disa_atananlar(d))

    def _ziyaret_KalipTanim(self, d, kapsam):
        kalip_sembolu = tanim_sembolu(d)
        if not self._sabit_atama_denetle(kapsam.semboller.get(d.ad), d, "kalıba başka bir ad verebilirsin"):
            kapsam.tanimla(d.ad, kalip_sembolu)

        alan_kapsami = Kapsam(parent=kapsam, is_kalip=True)
        alan_kapsami.olusacak_alanlar = kalip_alan_adlari(d, eklenenler=False)
        alan_kapsami.tanimla("bu", Sembol("bu", tur=d.ad, dugum=d))
        alan_kapsami.tanimla("kendisi", Sembol("kendisi", tur=d.ad))

        gorulen_uyeler = {}
        for alan in d.alanlar:
            a_ad = None
            if isinstance(alan, DegiskenTanimDugumu):
                a_ad = alan.ad
            elif isinstance(alan, AtamaDugumu) and alan.islec == "=" and isinstance(alan.hedef, DegiskenDugumu):
                a_ad = alan.hedef.ad
            elif isinstance(alan, IfadeDeyimiDugumu) and isinstance(alan.ifade, DegiskenDugumu):
                a_ad = alan.ifade.ad
            if a_ad is not None:
                if a_ad in gorulen_uyeler:
                    ilk_tur, ilk_satir = gorulen_uyeler[a_ad]
                    self.not_ekle(
                        f"'{d.ad}' kalıbında '{a_ad}' {ilk_tur} zaten {ilk_satir}. satırda tanımlanmış; son tanım öncekini örter.",
                        satir=alan.satir, sutun=alan.sutun,
                        ipucu="Yinelenen üyeyi kaldır veya başka bir ad ver.",
                        seviye="uyarı",
                    )
                else:
                    gorulen_uyeler[a_ad] = ("alanı", alan.satir)
            self._ziyaret(alan, alan_kapsami)

        kalip_sembolu.alan_turleri = {}
        for a_ad, a_sem in alan_kapsami.semboller.items():
            if a_ad in ("bu", "kendisi"):
                continue
            a_tur = a_sem.tur if isinstance(a_sem.tur, str) and a_sem.tur != "herhangi" else a_sem.tahmini_tur
            if isinstance(a_tur, str) and a_tur != "herhangi":
                kalip_sembolu.alan_turleri[a_ad] = a_tur

        # Metot gövdelerinde kalıp alanları ve diğer metotlar çıplak adla görünmez (yalnız bu.<ad>);
        # böylece yerleşiklerle aynı adlı alan/metotlar (ör. 'işlev sil(k)' içinde 'sil(s, k)') gölgelenmez.
        for metot in d.metotlar:
            if metot.ad in gorulen_uyeler:
                ilk_tur, ilk_satir = gorulen_uyeler[metot.ad]
                self.not_ekle(
                    f"'{d.ad}' kalıbında '{metot.ad}' {ilk_tur} zaten {ilk_satir}. satırda tanımlanmış; son tanım öncekini örter.",
                    satir=metot.satir, sutun=metot.sutun,
                    ipucu="Yinelenen üyeyi kaldır veya başka bir ad ver.",
                    seviye="uyarı",
                )
            else:
                gorulen_uyeler[metot.ad] = ("metodu", metot.satir)
            metot_ust = Kapsam(parent=kapsam, is_kalip=True)
            metot_ust.tanimla("bu", Sembol("bu", tur=d.ad, dugum=d))
            metot_ust.tanimla("kendisi", Sembol("kendisi", tur=d.ad))
            self._ziyaret_IslevTanim(metot, metot_ust, ust_kapsama_ekle=False)

    def _ziyaret_Dondur(self, d, kapsam):
        if d.deger:
            self._ziyaret(d.deger, kapsam)

        islev = kapsam.en_yakin_islev()
        if islev and islev.donus_turu:
            hedef_tur = islev.donus_turu
            if d.deger is None or isinstance(d.deger, BosDugumu):
                is_belki = isinstance(hedef_tur, BelkiTurDugumu) or tur_adi_norm(self.tur_metni(hedef_tur)).startswith("belki ")
                if not is_belki:
                    self.hata_ekle(
                        mesaj=f"'{islev.ad}' işlevi '{self.tur_metni(hedef_tur)}' döndürmeli, fakat boş değer döndürüyorsun.",
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=f"İşlevin boş değer de döndürebilmesini istiyorsan dönüş türünü 'belki {self.tur_metni(hedef_tur)}' olarak bildirmelisin.",
                        bildirim=True
                    )
            else:
                kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(d.deger, kapsam)
                uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(hedef_tur, kaynak_tur, kaynak_val, d.deger, kapsam)
                if not uyumlu:
                    if "boş değeri yalnızca" in str(hata_mesaji) or "eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji):
                        mesaj = hata_mesaji
                    else:
                        mesaj = f"'{islev.ad}' işlevi '{self.tur_metni(hedef_tur)}' döndürmeli, fakat '{kaynak_tur}' türünde değer döndürüyorsun."
                    self.hata_ekle(
                        mesaj=mesaj,
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=ipucu, bildirim=True
                    )

    def _tur_kalibi(self, tur, kapsam):
        """Tür adının gösterdiği kalıp ('Nokta' ya da 'm.Nokta'). Ad birden çok tanıma bağlanıyorsa bilinmez."""
        sembol = self._modul_kaliplari.get(tur)
        if sembol is not None:
            return sembol if isinstance(sembol, KalipSembolu) else None
        if isinstance(tur, str) and "." in tur:
            parcalar = tur.split(".")
            cur_sem = kapsam.bul(parcalar[0])
            cur = getattr(cur_sem, "modul_uyeleri", None) if cur_sem is not None else None
            for p in parcalar[1:-1]:
                if cur is None:
                    return None
                uye = cur.get(p)
                cur = getattr(uye, "modul_uyeleri", None) if uye is not None else None
            if cur is not None:
                sem = cur.get(parcalar[-1])
                return sem if isinstance(sem, KalipSembolu) else None
            return None
        sembol = kapsam.bul(tur) if kapsam.tek_tanimli_mi(tur) else None
        return sembol if isinstance(sembol, KalipSembolu) else None

    def _alici_kalip_sembolu(self, alici_dugum, kapsam):
        alici_tur, _ = self.ifade_turu_ve_degeri_cikar(alici_dugum, kapsam)
        if isinstance(alici_tur, str) and alici_tur != "herhangi":
            alici_sem = self._tur_kalibi(alici_tur, kapsam)
            if alici_sem is not None:
                return alici_sem
        if isinstance(alici_dugum, DegiskenDugumu):
            deg_sem = kapsam.bul(alici_dugum.ad)
            tahmin = deg_sem.tahmini_tur if deg_sem else None
            if isinstance(tahmin, str):
                ks = self._tur_kalibi(tahmin, kapsam)
                if ks is not None:
                    return ks
        if isinstance(alici_dugum, NitelikErisimDugumu):
            ust_sem = self._alici_kalip_sembolu(alici_dugum.hedef, kapsam)
            if isinstance(ust_sem, KalipSembolu):
                alan_tur = getattr(ust_sem, "alan_turleri", {}).get(alici_dugum.nitelik)
                if isinstance(alan_tur, str) and alan_tur != "herhangi":
                    return self._tur_kalibi(alan_tur, kapsam)
        return None

    def _ortaklik_kok_var_mi(self, kok, kapsam):
        return bool(kok) and (kapsam.bul(kok) is not None or kok in kapsam._govde().baglar)

    @staticmethod
    def _alan_adlari(kalip):
        """Kalıp sembolünün gövdesinde bildirilen alanlar."""
        return {
            getattr(a, "ad", None) or (a.hedef.ad if hasattr(a, "hedef") and hasattr(a.hedef, "ad") else None)
            for a in kalip.alanlar
        } - {None}

    def _kalip_uyesi_denetle(self, kalip, ad, d, kapsam):
        """Kalıbı bilinen örnekte olmayan alan ya da metodu bildirir."""
        alanlar = self._alan_adlari(kalip)
        if self._olusmamis_alan_mi(d.hedef, ad, kapsam):
            self.hata_ekle(mesaj=f"'{ad}' alanını oluşmadan okuyorsun.", satir=d.satir, sutun=d.sutun, ipucu=olusmamis_alan_ipucu(ad))
            return
        if ad in alanlar or ad in kalip.metotlar or ad in self._dinamik_kalip_nitelikleri or self._gorunmeyen_olabilir_mi(ad, kapsam):
            return
        oneri = en_yakin_oner(ad, sorted(alanlar | set(kalip.metotlar)))
        self.hata_ekle(
            mesaj=f"'{kalip.ad}' kalıbında '{ad}' adında bir alan veya metot bulunamadı.",
            satir=d.satir,
            sutun=d.sutun,
            ipucu=oneri_cumlesi(oneri) if oneri else None,
        )

    @staticmethod
    def _olusmamis_alan_mi(alici, ad, kapsam):
        """Alanın başlangıç değerindeki 'bu.ad' daha aşağıda oluşacak bir alanı mı okuyor? Sonra da çalışabilen kısa işlevin içi ve
        başlangıç değerlerinden birinde metot çağrılan kalıp (metot alanı daha önce oluşturabilir) kesin sayılmaz."""
        if not isinstance(alici, DegiskenDugumu) or alici.ad not in ("bu", "kendisi"):
            return False
        while not kapsam.is_kalip:
            if kapsam.is_islev or kapsam.parent is None:
                return False
            kapsam = kapsam.parent
        if ad not in (kapsam.olusacak_alanlar or ()) or ad in kapsam.semboller:
            return False
        kalip = kapsam.semboller["bu"].dugum
        metotlar = {m.ad for m in kalip.metotlar}
        return not any(isinstance(n, NitelikErisimDugumu) and n.nitelik in metotlar for n in agac_dugumleri(kalip.alanlar))

    @functools.cached_property
    def _nitelik_adlari(self):
        """Türü bilinmeyen değerin noktayla okunabilecek adları: (kalıpların üyeleri, bütün adlar). Program ve yüklediği bütün
        kovanlar taranır; bir kovan okunamıyorsa hangi adların bulunduğu bilinmez: None."""
        uyeler, adlar = set(), set(YERLESIK_NESNE_UYELERI)
        bekleyen, taranan = [(self.kuresel_kapsam.deyimler, self.dosya_adi)], set()
        while bekleyen:
            deyimler, dosya_adi = bekleyen.pop()
            for d in agac_dugumleri(deyimler):
                if isinstance(d, KalipTanimDugumu):
                    uyeler.update(kalip_alan_adlari(d), (m.ad for m in d.metotlar))
                elif isinstance(d, DegiskenDugumu) and d.ad == "kullan":
                    return None  # kullan(yol): kovan çalışırken belli olur
                elif isinstance(d, KullanDugumu):
                    _, kovan = self._kullan_hedefi(d, dosya_adi)
                    if kovan.eksik or kovan.hata:
                        return None
                    if id(kovan) not in taranan:
                        taranan.add(id(kovan))
                        adlar.update(kovan)
                        bekleyen.append((kovan.deyimler, kovan.yol))
        uyeler |= self._dinamik_kalip_nitelikleri
        return uyeler, adlar | uyeler

    def _nokta_ipucu(self, ad, kapsam, cagri_mi, sozluk_mu=False, uyeler=frozenset()):
        """Çalışma anındaki ipucu (calisma.nokta_ipucu). uyeler: alıcının kalıbı bilinmiyorsa önerilebilecek üyeler."""
        gorunen = {a: kapsam.bul(a) for a in kapsam.tum_gorunur_adlar()}
        islevler = {a for a, s in gorunen.items() if s is not None and (s.tur == "yerleşik" or isinstance(s, (IslevSembolu, KalipSembolu)))}
        kaliplar = sorted(a for a, s in gorunen.items() if isinstance(s, KalipSembolu) and ad in (s.metotlar if cagri_mi else self._alan_adlari(s)))
        return _nokta_ipucu_bul(ad, frozenset(islevler | uyeler), tuple(kaliplar), cagri_mi, sozluk_mu, gorunen.get(ad) is not None)

    def _modul_uyeleri_bul(self, dugum, kapsam):
        """'m', 'u.alt', 'u.a.b' gibi bir ifadenin gösterdiği KovanUyeleri (değilse None)."""
        if isinstance(dugum, DegiskenDugumu):
            sem = kapsam.bul(dugum.ad)
            return getattr(sem, "modul_uyeleri", None) if sem is not None else None
        if isinstance(dugum, NitelikErisimDugumu):
            ust = self._modul_uyeleri_bul(dugum.hedef, kapsam)
            if ust is not None:
                uye = ust.get(dugum.nitelik)
                return getattr(uye, "modul_uyeleri", None) if uye is not None else None
        return None

    @classmethod
    def _modul_adi(cls, dugum):
        if isinstance(dugum, DegiskenDugumu):
            return dugum.ad
        if isinstance(dugum, NitelikErisimDugumu):
            ust = cls._modul_adi(dugum.hedef)
            return f"{ust}.{dugum.nitelik}" if ust else dugum.nitelik
        return ""

    def _nitelik_denetle(self, d, kapsam, yazma=False):
        """'x.ad' okuması ya da (yazma) 'x.ad = …': modülde üye, kalıp örneğinde alan ya da metot olmalı; öteki değerlerin niteliği yoktur."""
        ad, alici = d.nitelik, d.hedef
        modul = self._modul_uyeleri_bul(alici, kapsam)
        if modul is not None:
            if yazma:
                uye = modul.get(ad)
                if not self._yakalaniyor and uye is not None and uye.sabit and not uye.belki_yok:
                    self.hata_ekle(
                        mesaj=f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu=SABIT_IPUCU,
                    )
                return
            if ad not in modul and not modul.eksik and ad not in self._dinamik_kalip_nitelikleri:
                oneri = en_yakin_oner(ad, list(modul))
                self.hata_ekle(
                    mesaj=f"'{self._modul_adi(alici)}' modülünde '{ad}' adında bir üye bulunamadı.",
                    satir=d.satir,
                    sutun=d.sutun,
                    ipucu=oneri_cumlesi(oneri) if oneri else None,
                )
            return
        kalip = self._alici_kalip_sembolu(alici, kapsam)
        if kalip is not None:
            if not yazma:
                self._kalip_uyesi_denetle(kalip, ad, d, kapsam)
            return
        nesne = self._yerlesik_nesne(alici, kapsam)
        if nesne:
            self._kesinse_bildir(d, (lambda n: nitelik_ata(n, ad, 0)) if yazma else (lambda n: nitelik_al(n, ad)), yerlesik_nesne_ornekleri(nesne))
            return
        tur = self._alici_turu(alici, kapsam)
        if tur is not None:
            if tur == "sözlük":
                mesaj = f'Sözlükte nokta erişimi desteklenmiyor; {getattr(alici, "ad", None) or "sözlük"}["{ad}"] yaz.'
            else:
                mesaj = f"'{tur}' {'nesnesine nitelik ataması' if yazma else 'nesnesinde nitelik erişimi'} yapılamaz."
            ipucu = (BOS_IPUCU if tur == "boş" else NOKTA_ERISIMI_IPUCU if yazma else
                     self._nokta_ipucu(ad, kapsam, False, tur == "sözlük"))
            self.hata_ekle(mesaj=mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
        elif not yazma:
            self._bilinmeyen_niteligi_bildir(d, kapsam, cagri_mi=False)

    def _bilinmeyen_niteligi_bildir(self, d, kapsam, cagri_mi):
        """Alıcının (d.hedef) türü bilinmiyor ama 'ad' hiçbir değerin üyesi değilse bildirir. İşlevin alıcısı programı yükleyen
        dosyadan gelen bir nesne olabilir: orada yalnız belirgin bir düzeltme varsa, uyarı olarak."""
        ad, alici = d.nitelik, d.hedef
        if isinstance(alici, DegiskenDugumu) and (alici.ad in ("bu", "kendisi") or kapsam.bul(alici.ad) is None):
            return
        if self._nitelik_adlari is None or ad in self._nitelik_adlari[1]:
            return
        ipucu = self._nokta_ipucu(ad, kapsam, cagri_mi, uyeler=self._nitelik_adlari[0])
        genel = ipucu in (NOKTA_CAGRISI_IPUCU, NOKTA_ERISIMI_IPUCU)
        if genel and not cagri_mi:
            oneri = en_yakin_oner(ad, sorted(self._nitelik_adlari[0]))
            ipucu = oneri_cumlesi(oneri) if oneri else f'{ipucu} Sözlükteki değer için {getattr(alici, "ad", None) or "sözlük"}["{ad}"] yaz.'
            genel = not oneri
        yer = {"satir": d.satir, "sutun": d.sutun, "ipucu": ipucu}
        mesaj = f"'{ad}' adında bir {'işlev ya da metot' if cagri_mi else 'alan'} tanımlanmamış."
        if not kapsam.sonra_mi_calisir():
            self.hata_ekle(mesaj, **yer)
        elif not genel and _belirgin_duzeltme_mi(ad, ipucu):
            self.not_ekle(mesaj, **yer, seviye="uyarı")

    def _cagrilamayani_bildir(self, ad, sembol, d, kapsam, cagri=None, modul_uyesi=False):
        """Çağrılan adın gösterdiği değer işlev değilse bildirir. cagri: düz çağrının düğümü (x()); noktalı çağrıda None."""
        if kapsam.eksik_mi():
            return False  # adları bilinmeyen kovan bu adı da bağlamış olabilir
        tur = sembol.tahmini_tur if sembol.tur in (None, "herhangi") else self.tur_metni(sembol.tur)
        if tur != "modül":
            tur = None if tur in self._kalip_adlari else deger_turu(tur)
        if tur in (None, "işlev"):
            return False
        self.hata_ekle(
            mesaj=f"'{ad}' bir işlev değildir ({tur} türünde).",
            satir=d.satir,
            sutun=d.sutun,
            ipucu=islev_degil_ipucu(None if modul_uyesi else ad, tur, not cagri.argumanlar, getattr(cagri, "arida", False))
            if cagri else self._nokta_ipucu(ad, kapsam, cagri_mi=True),
        )
        return True

    def _argumanlari_denetle(self, d, sembol, alici=0):
        """Çağrının argümanlarını çalışma anının işlevi bağlar (calisma.parametreleri_bagla); eksik, fazla, yinelenen ya da adı
        yanlış argüman onun iletisiyle bildirilir. sembol: çağrılan işlev, metot ya da kalıp; YERLESIK_PARAMETRELERI'ndeki
        yerleşikte adı, arının ve kuyruğun metodunda _petek_bilgi'si. alici: argümanlardan önce verilen alıcının sayısı
        ('x.f(a)': 1)."""
        kalip_mi = False
        if isinstance(sembol, KalipSembolu):
            kurucu = next((sembol.metotlar[k] for k in KURUCU_ADLARI if k in sembol.metotlar), None)
            kalip_mi = kurucu is None
            ad = sembol.ad if kalip_mi else kurucu.ad
            parametreler, varsayilanlar = (kalip_alan_adlari(sembol, eklenenler=False), ()) if kalip_mi else (kurucu.parametreler, kurucu.varsayilanlar)
            if not kalip_mi and parametreler and parametreler[0] in ("bu", "kendisi"):
                parametreler = parametreler[1:]
        elif isinstance(sembol, (IslevSembolu, IslevTanimDugumu)):
            ad, parametreler, varsayilanlar = sembol.ad, sembol.parametreler, sembol.varsayilanlar
        else:
            ad, bilgi = sembol if isinstance(sembol, tuple) else (sembol, YERLESIK_PARAMETRELERI[sembol])
            parametreler, varsayilanlar = [p for p, _ in bilgi], [p for p, v in bilgi if v is not _VARSAYILAN_YOK]
        adli = [(a.ad, None, a.satir, a.sutun) for a in d.argumanlar if isinstance(a, AdliArgumanDugumu)]
        try:
            parametreleri_bagla(ad, parametreler, dict.fromkeys(varsayilanlar), [None] * (alici + len(d.argumanlar) - len(adli)), adli,
                                d.satir, d.sutun, is_kalip=kalip_mi)
        except CalismaZamaniHatasi as h:
            self.hata_ekle(mesaj=h.mesaj, satir=h.satir, sutun=h.sutun, ipucu=h.ipucu)
            return False
        return True

    def _nokta_cagrisini_denetle(self, d, kapsam):
        """Kalıp örneği olduğu bilinmeyen alıcıda 'x.ad(…)': 'ad' görünen bir işlev değilse ve alıcının üyesi olamıyorsa hatadır."""
        ad, alici = d.hedef.nitelik, d.hedef.hedef
        nesne = self._yerlesik_nesne(alici, kapsam)
        uye_hatasi = kesin_hata(lambda n: nitelik_al(n, ad), yerlesik_nesne_ornekleri(nesne)) if nesne else None
        if nesne and not uye_hatasi:
            self._argumanlari_denetle(d, nitelik_al(yerlesik_nesne_ornekleri(nesne)[0], ad)._petek_bilgi)
            return
        tur = nesne or self._alici_turu(alici, kapsam)
        # x.alan_daş(y) iki nesnenin 'alan' değerini karşılaştırır: üye olan, adın köküdür
        uye_olabilir = self._nitelik_adlari is None or not self._nitelik_adlari[1].isdisjoint((ad, ortaklik_koku(ad)))
        if tur is None and uye_olabilir:
            return
        sembol = kapsam.bul(ad)
        if sembol is not None:
            if self._cagrilamayani_bildir(ad, sembol, d.hedef, kapsam):
                return
            yerlesik_mi = sembol.tur == "yerleşik"
            tanim_mi = isinstance(sembol, (IslevSembolu, KalipSembolu))
            if tur is not None and (tanim_mi or sembol.cagrilabilir is not None or (yerlesik_mi and ad in YERLESIK_PARAMETRELERI)) \
                    and not self._argumanlari_denetle(d, ad if yerlesik_mi else (sembol if tanim_mi else sembol.cagrilabilir), alici=1):
                return
            if yerlesik_mi:
                self._yerlesigi_denetle(ad, d, [alici, *d.argumanlar], kapsam)
            return
        if (self._gorunmeyen_olabilir_mi(ad, kapsam) or self._tanimindan_once_cagri(ad, d, kapsam)
                or self._kullandan_once_bildir(ad, d.hedef, kapsam)):
            return
        if tur is None:
            self._bilinmeyen_niteligi_bildir(d.hedef, kapsam, cagri_mi=True)
            return
        if uye_hatasi:
            self._kesinse_bildir(d.hedef, lambda n: nitelik_al(n, ad), yerlesik_nesne_ornekleri(nesne))
            return
        if tur == "sözlük":
            mesaj = f'Sözlükte nokta erişimi desteklenmiyor; {getattr(alici, "ad", None) or "sözlük"}["{ad}"](...) yaz.'
        elif tur == "boş" or uye_olabilir:
            mesaj = f"'{tur}' nesnesinde nitelik erişimi yapılamaz."
        else:
            mesaj = f"'{ad}' adında bir işlev ya da metot tanımlanmamış."
        self.hata_ekle(mesaj=mesaj, satir=d.hedef.satir or d.satir, sutun=d.hedef.sutun or d.sutun,
                       ipucu=BOS_IPUCU if tur == "boş" else self._nokta_ipucu(ad, kapsam, True, tur == "sözlük"))

    def _program_calistirir_mi(self, d, kapsam):
        """Çağrı sürerken programın bir işlevi çalışabilir mi? Yerleşik işlev, ona işlev verilmedikçe çalıştırmaz."""
        sembol = kapsam.bul(d.hedef.ad) if isinstance(d.hedef, DegiskenDugumu) else None
        if sembol is None or sembol.tur != "yerleşik":
            return True
        degerler = (a.deger if isinstance(a, AdliArgumanDugumu) else a for a in d.argumanlar)
        return any(self.ifade_turu_ve_degeri_cikar(v, kapsam)[0] in ("herhangi", "işlev", "kalıp") for v in degerler) or self._arilar_var_mi

    @functools.cached_property
    def _arilar_var_mi(self):
        """Program arka planda arı çalıştırıyor mu? Arının işlevi, program 'bekle' gibi bir çağrıdayken de çalışır."""
        return any(isinstance(d, AriGorevDugumu) or (isinstance(d, DegiskenDugumu) and d.ad in ("arı_başlat", "ari_baslat"))
                   for d in agac_dugumleri(self.kuresel_kapsam.deyimler))

    def _tanimindan_once_cagri(self, ad, d, kapsam):
        """Çağrılan ad programın aşağısında tanımlanan bir işlev ya da kalıpsa ve henüz bağlanmadıysa bildirir."""
        tanim = self._sonraki_tanim(ad, kapsam)
        if not isinstance(tanim, (IslevSembolu, KalipSembolu)):
            return False
        kalip_mi = isinstance(tanim, KalipSembolu)
        self.hata_ekle(
            mesaj=f"'{ad}' {'kalıbını' if kalip_mi else 'işlevini'} tanımından önce çağırıyorsun.",
            satir=d.satir, sutun=d.sutun,
            ipucu=f"{'Kalıp' if kalip_mi else 'İşlev'} tanımını çağrının üstüne taşı."
        )
        return True

    def _ziyaret_IslevCagrisi(self, d, kapsam):
        if isinstance(d.hedef, NitelikErisimDugumu):
            # UFCS çağrısı (örn. s.uzunluk()) sözlükte nokta erişimi sayılmaz; yalnız alıcıyı ziyaret et
            self._ziyaret(d.hedef.hedef, kapsam)
        else:
            eski_ch = getattr(self, "_cagri_hedefi", None)
            self._cagri_hedefi = d.hedef
            try:
                self._ziyaret(d.hedef, kapsam)
            finally:
                self._cagri_hedefi = eski_ch
        for arg in d.argumanlar:
            if isinstance(arg, AdliArgumanDugumu):
                self._ziyaret(arg.deger, kapsam)
            else:
                self._ziyaret(arg, kapsam)

        if isinstance(d.hedef, NitelikErisimDugumu):
            n_ad = d.hedef.nitelik
            mod_uyeler = self._modul_uyeleri_bul(d.hedef.hedef, kapsam)
            if mod_uyeler is not None:
                uye = mod_uyeler.get(n_ad)
                if n_ad in self._dinamik_kalip_nitelikleri:
                    return  # 'm.f = ...' üyeyi değiştirebilir ya da ekleyebilir
                if uye is None:
                    if mod_uyeler.eksik:
                        return
                    # Modül bir ad alanıdır: dışarıdaki aynı adlı işlev modülün kendisiyle çağrılmaz
                    dis = kapsam.bul(n_ad)
                    if dis is not None and (isinstance(dis, (IslevSembolu, KalipSembolu)) or dis.tur == "yerleşik"):
                        ipucu = modul_disi_ipucu(n_ad)
                    else:
                        oneri = en_yakin_oner(n_ad, list(mod_uyeler))
                        ipucu = oneri_cumlesi(oneri) if oneri else None
                    self.hata_ekle(
                        mesaj=f"'{self._modul_adi(d.hedef.hedef)}' modülünde '{n_ad}' adında bir üye bulunamadı.",
                        satir=d.hedef.satir or d.satir,
                        sutun=d.hedef.sutun or d.sutun,
                        ipucu=ipucu,
                    )
                    return
                if isinstance(uye, (IslevSembolu, KalipSembolu)):
                    self._argumanlari_denetle(d, uye)
                elif getattr(uye, "cagrilabilir", None) is not None:
                    self._argumanlari_denetle(d, uye.cagrilabilir)
                else:
                    self._cagrilamayani_bildir(n_ad, uye, d, kapsam, cagri=d, modul_uyesi=True)
                return
            if ascii_katla(turkce_kucuk(n_ad)) == "eklen" and kapsam.bul(n_ad) is None:
                alici_sem = self._alici_kalip_sembolu(d.hedef.hedef, kapsam)
                kalip_metodu_mu = isinstance(alici_sem, KalipSembolu) and n_ad in alici_sem.metotlar
                if not kalip_metodu_mu:
                    self.hata_ekle(
                        mesaj="'eklen' işlevi 0.7.0 sürümünde kaldırıldı.",
                        satir=d.satir,
                        sutun=d.sutun,
                        ipucu="Diziyi yerinde değiştirmek için 'ekle(dizi, öğe)', yeni dizi üretmek için 'ekli(dizi, öğe)' kullan."
                    )
                return
            alici_sem = self._alici_kalip_sembolu(d.hedef.hedef, kapsam)
            kok = ortaklik_koku(n_ad)
            if kok is not None and kapsam.bul(n_ad) is None:
                if isinstance(alici_sem, KalipSembolu):
                    alan_adlari = self._alan_adlari(alici_sem)
                    if n_ad not in alan_adlari and n_ad not in alici_sem.metotlar and kok in alan_adlari:
                        adli_arglar = [a for a in d.argumanlar if isinstance(a, AdliArgumanDugumu)]
                        konumsal_sayisi = sum(1 for a in d.argumanlar if not isinstance(a, AdliArgumanDugumu))
                        if adli_arglar:
                            mesaj, ipucu = ortaklik_hata_bilgisi("alan_adli", n_ad, kok)
                            self.hata_ekle(mesaj=mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
                        elif konumsal_sayisi < 1:
                            mesaj, ipucu = ortaklik_hata_bilgisi("alan_eksik", n_ad, kok)
                            self.hata_ekle(mesaj=mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
                        return
                if self._ortaklik_kok_var_mi(kok, kapsam):
                    konumsal_sayisi = sum(1 for a in d.argumanlar if not isinstance(a, AdliArgumanDugumu))
                    if 1 + konumsal_sayisi < 2:
                        mesaj, ipucu = ortaklik_hata_bilgisi("islev_eksik", n_ad, kok, ufcs=True)
                        self.hata_ekle(mesaj=mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
                    return
            if not isinstance(alici_sem, KalipSembolu):
                self._nokta_cagrisini_denetle(d, kapsam)
            elif n_ad in self._dinamik_kalip_nitelikleri or n_ad in self._alan_adlari(alici_sem):
                pass  # çağrılan, alanın o andaki değeridir
            elif n_ad in alici_sem.metotlar:
                metot = alici_sem.metotlar[n_ad]
                self._argumanlari_denetle(d, metot, alici=int(metot.parametreler[:1] in (["bu"], ["kendisi"])))
            elif kapsam.bul(n_ad) is None:
                self._kalip_uyesi_denetle(alici_sem, n_ad, d.hedef, kapsam)
            elif isinstance(kapsam.bul(n_ad), IslevSembolu):
                self._argumanlari_denetle(d, kapsam.bul(n_ad), alici=1)
            return

        if not isinstance(d.hedef, DegiskenDugumu):
            if isinstance(d.hedef, KisaIslevDugumu):
                self._argumanlari_denetle(
                    d,
                    IslevSembolu("isimsiz", list(d.hedef.parametreler), d.hedef.govde, dict(getattr(d.hedef, "varsayilanlar", None) or {})),
                )
            else:
                tur = self._alici_turu(d.hedef, kapsam)  # adsız hedef: 2(3 + 4), l[0](1)
                if tur not in (None, "işlev"):
                    self.hata_ekle(mesaj=islev_degil_iletisi("işlev", tur), satir=d.satir, sutun=d.sutun,
                                   ipucu=islev_degil_ipucu(None, tur, not d.argumanlar, getattr(d, "arida", False)))
        else:
            islev_adi = d.hedef.ad
            sembol = kapsam.bul(islev_adi)
            if sembol is None and (self._gorunmeyen_olabilir_mi(islev_adi, kapsam) or self._tanimindan_once_cagri(islev_adi, d, kapsam)):
                return
            if sembol is not None and self._cagrilamayani_bildir(islev_adi, sembol, d, kapsam, cagri=d):
                return

            adli_arglar = [a for a in d.argumanlar if isinstance(a, AdliArgumanDugumu)]
            if isinstance(sembol, KalipSembolu):
                self._argumanlari_denetle(d, sembol)
            # Kullanıcı tanımlı işlev denetimi
            elif isinstance(sembol, IslevSembolu):
                self._argumanlari_denetle(d, sembol)
                # Parametre tür denetimi
                for idx, arg in enumerate(d.argumanlar):
                    if not isinstance(arg, AdliArgumanDugumu) and idx < len(sembol.parametreler):
                        p_adi = sembol.parametreler[idx]
                        if p_adi in sembol.parametre_turleri:
                            p_tur = sembol.parametre_turleri[p_adi]
                            kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(arg, kapsam)
                            uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(p_tur, kaynak_tur, kaynak_val, arg, kapsam)
                            if not uyumlu:
                                mesaj = hata_mesaji if ("eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji)) else f"'{islev_adi}' işlevinin '{p_adi}' parametresi '{self.tur_metni(p_tur)}' türünde, fakat '{kaynak_tur}' türünde değer verdin."
                                self.hata_ekle(
                                    mesaj=mesaj,
                                    satir=arg.satir,
                                    sutun=arg.sutun,
                                    ipucu=ipucu, bildirim=True
                                )
                    elif isinstance(arg, AdliArgumanDugumu):
                        p_adi, _ = arguman_adini_coz(arg.ad, sembol.parametreler)
                        if p_adi and p_adi in sembol.parametre_turleri:
                            p_tur = sembol.parametre_turleri[p_adi]
                            kaynak_tur, kaynak_val = self.ifade_turu_ve_degeri_cikar(arg.deger, kapsam)
                            uyumlu, hata_mesaji, ipucu = self.tur_uyumlu_mu(p_tur, kaynak_tur, kaynak_val, arg.deger, kapsam)
                            if not uyumlu:
                                mesaj = hata_mesaji if ("eleman bekliyor" in str(hata_mesaji) or "Dizi elemanı" in str(hata_mesaji) or "Sözlük anahtarı" in str(hata_mesaji) or "Sözlük değeri" in str(hata_mesaji)) else f"'{islev_adi}' işlevinin '{p_adi}' parametresi '{self.tur_metni(p_tur)}' türünde, fakat '{kaynak_tur}' türünde değer verdin."
                                self.hata_ekle(
                                    mesaj=mesaj,
                                    satir=arg.satir,
                                    sutun=arg.sutun,
                                    ipucu=ipucu, bildirim=True
                                )

            # Yerleşik işlev denetimi
            elif sembol is not None and sembol.cagrilabilir is not None:
                if self._argumanlari_denetle(d, sembol.cagrilabilir) and getattr(sembol.cagrilabilir, "yerlesik", None):
                    self._yerlesigi_denetle(sembol.cagrilabilir.yerlesik, d, d.argumanlar, kapsam)
            elif islev_adi in YERLESIK_PARAMETRELERI and (sembol is None or sembol.tur == "yerleşik"):
                if self._argumanlari_denetle(d, islev_adi) and sembol is not None:
                    self._yerlesigi_denetle(islev_adi, d, d.argumanlar, kapsam)
            elif sembol is not None and sembol.tur == "yerleşik":
                self._yerlesigi_denetle(islev_adi, d, d.argumanlar, kapsam)
            elif sembol is None:
                kok = ortaklik_koku(islev_adi)
                if kok is not None and self._ortaklik_kok_var_mi(kok, kapsam):
                    if kapsam.bul(kok) is None and self._tanimindan_once_cagri(kok, d, kapsam):
                        return
                    if len(d.argumanlar) - len(adli_arglar) < 2:
                        mesaj, ipucu = ortaklik_hata_bilgisi("islev_eksik", islev_adi, kok, ufcs=False)
                        self.hata_ekle(mesaj=mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
                    kok_sem = kapsam.bul(kok)
                    if isinstance(kok_sem, IslevSembolu):
                        gecerli_paramlar = list(kok_sem.parametreler)
                        for a in adli_arglar:
                            eslesen, ipucu = arguman_adini_coz(a.ad, gecerli_paramlar, islev_adi=kok, tur_adi="işlevinde")
                            if eslesen is None:
                                self.hata_ekle(
                                    mesaj=f"'{kok}' işlevinde '{a.ad}' adında bir parametre yok.",
                                    satir=a.satir,
                                    sutun=a.sutun,
                                    ipucu=ipucu
                                )
                    elif kok in YERLESIK_PARAMETRELERI:
                        gecerli_paramlar = [p for p, _ in YERLESIK_PARAMETRELERI[kok]]
                        for a in adli_arglar:
                            eslesen, ipucu = arguman_adini_coz(a.ad, gecerli_paramlar, islev_adi=kok, tur_adi="yerleşik işlevinde")
                            if eslesen is None:
                                self.hata_ekle(
                                    mesaj=f"'{kok}' yerleşik işlevinde '{a.ad}' adında bir parametre yok.",
                                    satir=a.satir,
                                    sutun=a.sutun,
                                    ipucu=ipucu
                                )

    def _ziyaret_Degisken(self, d, kapsam):
        if kapsam.bul(d.ad) is None:
            self._gorunmeyeni_bildir(d.ad, d, kapsam)

    def _gorunmeyeni_bildir(self, ad, d, kapsam):
        """Okunduğu yerde bağlı olmayan ad: yine de bağlı olabiliyorsa sessiz kalır, yoksa nedenini söyleyen hatayı ekler."""
        cagri_mi = d is self._cagri_hedefi
        if self._gorunmeyen_olabilir_mi(ad, kapsam) or (cagri_mi and self._ortaklik_kok_var_mi(ortaklik_koku(ad), kapsam)):
            return
        tanim = self._sonraki_tanim(ad, kapsam)
        if isinstance(tanim, (IslevSembolu, KalipSembolu)):
            if not cagri_mi:  # çağrıyı _tanimindan_once_cagri bildirir
                kalip_mi = isinstance(tanim, KalipSembolu)
                self.hata_ekle(
                    mesaj=f"'{ad}' {'kalıbını' if kalip_mi else 'işlevini'} tanımından önce kullanıyorsun.",
                    satir=d.satir,
                    sutun=d.sutun,
                    ipucu=f"{'Kalıp' if kalip_mi else 'İşlev'} tanımını bu satırın üstüne taşı."
                )
            return
        if tanim is not None:
            self.hata_ekle(
                mesaj=f"'{ad}' değişkenini tanımından önce kullanıyorsun.",
                satir=d.satir,
                sutun=d.sutun,
                ipucu="Değişken tanımını bu satırın üstüne taşı."
            )
            return
        if self._kullandan_once_bildir(ad, d, kapsam):
            return

        ad_kucuk = turkce_kucuk(ad)
        ad_ascii = ascii_katla(ad_kucuk)

        if ad_ascii == "eklen":
            self.hata_ekle(
                mesaj="'eklen' işlevi 0.7.0 sürümünde kaldırıldı.",
                satir=d.satir,
                sutun=d.sutun,
                ipucu="Diziyi yerinde değiştirmek için 'ekle(dizi, öğe)', yeni dizi üretmek için 'ekli(dizi, öğe)' kullan."
            )
            return

        from petek.yerlesik import EGITIMDE_YASAK_SISTEM_DONUSUMLERI, SISTEM_SAR_DOY_ISLEVLERI

        if ad_kucuk in EGITIMDE_YASAK_SISTEM_DONUSUMLERI or ad_ascii in EGITIMDE_YASAK_SISTEM_DONUSUMLERI:
            self.hata_ekle(
                mesaj=f"'{ad}' dönüşümü yalnızca sistem kipinde var.",
                satir=d.satir,
                sutun=d.sutun,
                ipucu="Dosyanın başına '# kip: sistem' yaz."
            )
            return

        if ad_kucuk in SISTEM_SAR_DOY_ISLEVLERI or ad_ascii in SISTEM_SAR_DOY_ISLEVLERI:
            self.hata_ekle(
                mesaj=f"'{ad}' işlevi yalnızca sistem kipinde var.",
                satir=d.satir,
                sutun=d.sutun,
                ipucu="Dosyanın başına '# kip: sistem' yaz."
            )
            return

        ipucu = self._uye_ipucu(ad, kapsam) or ozel_ad_ipucu(ad, cagri_mi)
        if ipucu:
            pass
        elif ad_ascii in INGILIZCE_SOZLUK or (cagri_mi and ad_ascii in INGILIZCE_CAGRILAR):
            ipucu = f"İngilizce '{ad}' yerine Türkçe '{INGILIZCE_SOZLUK.get(ad_ascii) or INGILIZCE_CAGRILAR[ad_ascii]}' kullanmalısın."
        else:
            oneri = en_yakin_oner(ad, self._oneri_adaylari(ad, kapsam, cagri_mi=d is self._cagri_hedefi))
            ipucu = oneri_cumlesi(oneri) if oneri else None if cagri_mi else tirnak_ipucu(ad)

        self.hata_ekle(
            mesaj=f"'{ad}' adında bir değişken ya da işlev tanımlanmamış.",
            satir=d.satir,
            sutun=d.sutun,
            ipucu=ipucu
        )

    @staticmethod
    def _uye_ipucu(ad, kapsam):
        """Metottaki ya da alanın başlangıç değerindeki tanımsız ad, kalıbın üyesiyse nedenini söyleyen ipucu."""
        while kapsam is not None and not kapsam.is_kalip:
            kapsam = kapsam.parent
        if kapsam is None:
            return None
        kalip = kapsam.semboller["bu"].dugum
        alanlar = kalip_alan_adlari(kalip) if kapsam.olusacak_alanlar is None else kapsam.olusacak_alanlar
        return kalip_uyesi_ipucu(ad, alanlar, {m.ad for m in kalip.metotlar}, alan_baslangici=kapsam.olusacak_alanlar is not None)

    def _ziyaret_Eger(self, d, kapsam):
        self._ziyaret(d.kosul, kapsam)
        dallar = [(None, d.govde), *d.degilse_egerler] + [(None, d.degilse_govde)] * bool(d.degilse_govde)
        self._kosullu_ziyaret(dallar, kapsam, tam=bool(d.degilse_govde))

    def _sabit_atama_denetle(self, sembol, d, oneri):
        """sembol: değer verilen adın o anda gösterdiği. Sabitse bildirir."""
        if sembol is None or not sembol.sabit or sembol.belki_yok:
            return False
        self.hata_ekle(
            mesaj=f"Sabit olarak tanımlanmış '{sembol.ad}' değerini değiştiremezsin.",
            satir=d.satir,
            sutun=d.sutun,
            ipucu=f"'{sembol.ad}' sabitini değiştirmek yerine {oneri}."
        )
        return True

    def _dongu_degiskenleri(self, d, kapsam, turler):
        """Döngünün her turda değer verdiği adların sembolleri. turler: {ad: tur}. Sıradan atamadır; sabite değer verilemez."""
        semboller = []
        for ad, tur in turler.items():
            onceki = kapsam.bul(ad)
            if not self._sabit_atama_denetle(onceki, d, "farklı bir değişken adı kullan"):
                self._ad_golgesi_uyar(ad, tur, d, onceki if ad not in self._YAZ_ADLARI else None)
                semboller.append(Sembol(ad, tur=tur, satir=d.satir, sutun=d.sutun))
        return semboller

    def _ziyaret_Icin(self, d, kapsam):
        self._ziyaret(d.baslangic, kapsam)
        self._ziyaret(d.bitis, kapsam)
        if d.adim:
            self._ziyaret(d.adim, kapsam)
        sinirlar = [s for s in (d.baslangic, d.bitis, d.adim) if s is not None]
        self._kesinse_bildir(d, aralik_degerleri, *(self._ornekler(s, kapsam) or [1] for s in sinirlar))

        self._dongu_ziyaret(d.govde, kapsam, self._dongu_degiskenleri(d, kapsam, {d.degisken_adi: "tam"}))

    def _ziyaret_Her(self, d, kapsam):
        self._ziyaret(d.dizi_ifadesi, kapsam)
        self._dongu_kaynagini_denetle(d, d.dizi_ifadesi, kapsam)

        self._dongu_ziyaret(d.govde, kapsam, self._dongu_degiskenleri(d, kapsam, self._oge_adi_turleri(d, d.dizi_ifadesi, kapsam)))

    def _oge_adi_turleri(self, d, kaynak, kapsam):
        """'her x' / 'her i, x' adlarının türleri (döngü ve küme/sözlük kurucu)."""
        oge = self._oge_turu(kaynak, kapsam)
        if not d.degisken_adi2:
            return {d.degisken_adi: oge}
        # listede ve metinde ilk ad sıradır; sözlükte ise anahtardır
        sirali = self._alici_turu(kaynak, kapsam) in ("metin", "dizi", "küme")
        return {d.degisken_adi: "tam" if sirali else "herhangi", d.degisken_adi2: oge}

    def _oge_turu(self, kaynak, kapsam):
        """Üzerinde dönülen değerin öğelerinin türü. Değişkendeki listenin öğeleri sonradan değişmiş olabilir: bilinmez."""
        if self._alici_turu(kaynak, kapsam) == "metin":
            return "metin"
        if isinstance(kaynak, IslevCagrisiDugumu) and self._alici_turu(kaynak, kapsam) == "dizi":
            ad = getattr(kaynak.hedef, "ad", None) or getattr(kaynak.hedef, "nitelik", None)
            sembol = ad and kapsam.bul(ad)
            if sembol and sembol.tur == "yerleşik":
                return _YERLESIK_OGE_TURLERI.get(ascii_katla(ad), "herhangi")
        tur = tur_adi_norm(self.ifade_turu_ve_degeri_cikar(kaynak, kapsam)[0])
        if tur.endswith(" dizisi"):
            return tur[:-7].strip()
        return tur[5:-1].strip() if tur.startswith("dizi[") and tur.endswith("]") else "herhangi"

    def _ziyaret_ListeUretici(self, d, kapsam):
        self._ziyaret(d.koleksiyon, kapsam)
        self._dongu_kaynagini_denetle(d, d.koleksiyon, kapsam)
        uretici_kapsami = Kapsam(parent=kapsam)
        for ad, tur in self._oge_adi_turleri(d, d.koleksiyon, kapsam).items():
            uretici_kapsami.tanimla(ad, Sembol(ad, tur=tur, satir=d.satir, sutun=d.sutun))
        self._atlanabilir_ziyaret(d.kosul, uretici_kapsami)
        self._atlanabilir_ziyaret(d.ifade, uretici_kapsami)
        if d.kume:
            self._anahtari_denetle(d.ifade, d.ifade, uretici_kapsami, Kume().ekle)

    def _ziyaret_SozlukUretici(self, d, kapsam):
        self._ziyaret(d.koleksiyon, kapsam)
        self._dongu_kaynagini_denetle(d, d.koleksiyon, kapsam)
        uretici_kapsami = Kapsam(parent=kapsam)
        for ad, tur in self._oge_adi_turleri(d, d.koleksiyon, kapsam).items():
            uretici_kapsami.tanimla(ad, Sembol(ad, tur=tur, satir=d.satir, sutun=d.sutun))
        self._atlanabilir_ziyaret(d.kosul, uretici_kapsami)
        self._atlanabilir_ziyaret(d.anahtar, uretici_kapsami)
        self._atlanabilir_ziyaret(d.deger, uretici_kapsami)
        self._anahtari_denetle(d, d.anahtar, uretici_kapsami)

    def _yinelenen_dallari_uyar(self, durumlar):
        """'değerine göre' / 'seç' dallarında yinelenen sabit desenleri uyarır (ilk yazılan satırla)."""
        gorulen = {}
        for durum_val, _ in durumlar:
            for desen in secim_desenleri(durum_val):
                if isinstance(desen, AralikDeseniDugumu):
                    bas, bit = sabit_degeri(desen.baslangic), sabit_degeri(desen.bitis)
                    if bas is SABIT_YOK or bit is SABIT_YOK:
                        continue
                    try:
                        anahtar = ("aralik", bas, bit)
                        hash(anahtar)
                    except TypeError:
                        continue
                    if anahtar in gorulen:
                        self.not_ekle(
                            f"'değerine göre' içinde {deger_temsil(bas)} .. {deger_temsil(bit)} aralığı zaten {gorulen[anahtar]}. satırda var; bu dala hiçbir zaman ulaşılmaz.",
                            satir=desen.satir, sutun=desen.sutun,
                            ipucu="Yinelenen dalı kaldır veya farklı bir değer kullan.",
                            seviye="uyarı",
                        )
                    else:
                        gorulen[anahtar] = desen.satir
                else:
                    val = sabit_degeri(desen)
                    if val is SABIT_YOK:
                        continue
                    try:
                        anahtar = ("deger", val)
                        hash(anahtar)
                    except TypeError:
                        continue
                    if anahtar in gorulen:
                        self.not_ekle(
                            f"'değerine göre' içinde {deger_temsil(val)} dalı zaten {gorulen[anahtar]}. satırda var; bu dala hiçbir zaman ulaşılmaz.",
                            satir=desen.satir, sutun=desen.sutun,
                            ipucu="Yinelenen dalı kaldır veya farklı bir değer kullan.",
                            seviye="uyarı",
                        )
                    else:
                        gorulen[anahtar] = desen.satir

    def _ziyaret_Secim(self, d, kapsam):
        self._ziyaret(d.hedef, kapsam)
        self._yinelenen_dallari_uyar(d.durumlar)
        dallar = [*d.durumlar] + [(None, d.varsayilan)] * bool(d.varsayilan)
        self._kosullu_ziyaret(dallar, kapsam, tam=bool(d.varsayilan))

    def _ziyaret_Dene(self, d, kapsam):
        self._yakalaniyor += 1
        self._kosullu_ziyaret([(None, d.dene_govde)], kapsam, yarida=True)
        self._yakalaniyor -= 1
        # Hata değişkeni 'yakala' bloğuna yereldir ('olmazsa h =>' gibi): dıştaki aynı adlı değişkeni (sabit de olsa) gölgeler.
        # Bloktaki başka atamalar bulunduğu kapsamda kalır.
        ad = d.hata_degiskeni
        ilk = [Sembol(ad, tur="metin", satir=d.satir, sutun=d.sutun)] if ad else []
        self._kosullu_ziyaret([(None, d.yakala_govde)], kapsam, ilk=ilk, hata_adi=ad)

    def _ziyaret_Suresince(self, d, kapsam):
        self._ziyaret(d.kaynak, kapsam)
        # Kaynağın adı, 'yakala' bloğunun hata değişkeni gibi bloğa yereldir; bloktaki başka atamalar bulunduğu kapsamda kalır.
        kaynak = Sembol(d.ad, dugum=d, satir=d.satir, sutun=d.sutun)
        tur, _ = self._tahminli_tur(d.kaynak, kapsam)
        kaynak.tahmini_tur = tur if tur != "herhangi" else None
        self._kosullu_ziyaret([(None, d.govde)], kapsam, tam=True, ilk=[kaynak], hata_adi=d.ad)
        kapsam._govde().cagri += 1  # blok biterken kaynağın 'bırakılınca' metodu çalışır


# =============================================================================
# Sistem Kipi Statik Tür ve Anlam Denetleyicisi (Aşama B1)
# =============================================================================

from petek.yerlesik import (
    SISTEM_YERLESIKLERI,
    SISTEM_DONUSUMLERI,
    SISTEM_SAR_DOY_ISLEVLERI,
    SISTEM_BIT_ISLEVLERI,
    EGITIMDE_YASAK_SISTEM_DONUSUMLERI,
)

if "ekli" not in SISTEM_YERLESIKLERI:
    SISTEM_YERLESIKLERI["ekli"] = {
        "parametreler": [("d", "T dizisi", _VARSAYILAN_YOK), ("x", "T", _VARSAYILAN_YOK)],
        "donus": "d_ile_ayni"
    }

import petek.yorumlayici
if not hasattr(petek.yorumlayici.SistemYorumlayici, "_ekli_yamandi"):
    _eski_sistem_ortami_kur = petek.yorumlayici.SistemYorumlayici._sistem_ortami_kur
    def _yeni_sistem_ortami_kur(self):
        _eski_sistem_ortami_kur(self)
        self.ortam.tanimla("ekli", yerlesik_ekli)
    petek.yorumlayici.SistemYorumlayici._sistem_ortami_kur = _yeni_sistem_ortami_kur
    petek.yorumlayici.SistemYorumlayici._ekli_yamandi = True

SISTEM_TAMSAYI_TURLERI = {
    "tam8", "tam16", "tam32", "tam64",
    "doğal8", "doğal16", "doğal32", "doğal64",
    "boyut"
}
SISTEM_GERCEK_TURLERI = {"gerçek32", "gerçek64"}
SISTEM_SAYI_TURLERI = SISTEM_TAMSAYI_TURLERI | SISTEM_GERCEK_TURLERI
SISTEM_SKALER_TURLERI = SISTEM_TAMSAYI_TURLERI | SISTEM_GERCEK_TURLERI | {"mantık", "karakter", "metin"}


def dizi_turu_mu(tur):
    """Kanonik tür bir dizi mi? 'belki T dizisi' boş olabilen bir dizidir, dizi gibi kullanılamaz."""
    return tur.endswith(" dizisi") and not tur.startswith("belki ")


def dizi_ogesi_turu(tur, dugum, arka_uc):
    """ekle/ekli/çıkar alıcısının öğe türü. 'dizi[belki T]' ile 'belki T dizisi'nin kanonik adı aynı olduğundan
    arka uçlar öğeleri belki olan diziyi açıkça reddeder."""
    if tur.startswith("belki "):
        raise PetekHatasi(f"{arka_uc} arka ucunda henüz desteklenmiyor: öğeleri 'belki' türünde olan dizi", satir=dugum.satir, sutun=dugum.sutun)
    return tur[:-7].strip() if dizi_turu_mu(tur) else "tam64"


def kanonik_tur_adi(tur_adi):
    """Tür adını kanonik biçime dönüştürür."""
    if not tur_adi:
        return "herhangi"
    s = str(tur_adi).strip()
    takma_esler = {
        "tam": "tam64",
        "doğal": "doğal64",
        "dogal": "doğal64",
        "gerçek": "gerçek64",
        "gercek": "gerçek64",
        "bayt": "doğal8",
        "harf": "karakter",
        "mantık": "mantık",
        "mantik": "mantık",
        "metin": "metin",
        "karakter": "karakter",
        "boyut": "boyut",
        "dogal8": "doğal8",
        "dogal16": "doğal16",
        "dogal32": "doğal32",
        "dogal64": "doğal64",
        "gercek32": "gerçek32",
        "gercek64": "gerçek64",
        "bölge": "Bölge",
        "bolge": "Bölge",
    }
    kucuk = turkce_kucuk(s)
    if kucuk in takma_esler:
        return takma_esler[kucuk]
    if kucuk.endswith(" dizisi"):
        el = kanonik_tur_adi(s[:-7].strip())
        return f"{el} dizisi"
    if kucuk.startswith("dizi[") and kucuk.endswith("]"):
        el = kanonik_tur_adi(s[5:-1].strip())
        return f"{el} dizisi"
    if kucuk.startswith("kesit "):
        el = kanonik_tur_adi(s[6:].strip())
        return f"kesit {el}"
    if kucuk.startswith("belki "):
        el = kanonik_tur_adi(s[6:].strip())
        return f"belki {el}"
    sonuc_p = sonuc_turlerini_ayir(s)
    if sonuc_p is not None:
        t_el = kanonik_tur_adi(sonuc_p[0])
        h_el = kanonik_tur_adi(sonuc_p[1])
        return f"Sonuç[{t_el}, {h_el}]"
    sozluk_p = sozluk_turlerini_ayir(s)
    if sozluk_p is not None:
        k_el = kanonik_tur_adi(sozluk_p[0])
        v_el = kanonik_tur_adi(sozluk_p[1])
        return f"sözlük[{k_el}, {v_el}]"
    if kucuk in ("sözlük", "sozluk"):
        return "sözlük"
    m = re.match(r"^(\d+)\s+(.+)$", s)
    if m:
        n = m.group(1)
        el = kanonik_tur_adi(m.group(2).strip())
        return f"{n} {el}"
    return s


def tamsayi_ortuk_donusur_mu(s_tur, t_tur):
    """R1: S türü T'ye yalnızca T, S'nin bütün değerlerini tutabiliyorsa örtük dönüşür."""
    s = kanonik_tur_adi(s_tur)
    t = kanonik_tur_adi(t_tur)
    if s == t:
        return True
    if t == "boyut":
        return s in ("doğal8", "doğal16", "doğal32")
    if s == "boyut":
        return t == "doğal64"
    if s in SABIT_GENISLIK_ARALIKLARI and t in SABIT_GENISLIK_ARALIKLARI:
        s_min, s_max = SABIT_GENISLIK_ARALIKLARI[s]
        t_min, t_max = SABIT_GENISLIK_ARALIKLARI[t]
        return t_min <= s_min and s_max <= t_max
    return False


def ortuk_donusur_mu(kaynak_tur, hedef_tur):
    """Genel örtük tür dönüşüm kuralı."""
    if not kaynak_tur or not hedef_tur:
        return False
    k = kanonik_tur_adi(kaynak_tur)
    h = kanonik_tur_adi(hedef_tur)
    if k == h:
        return True
    # R1: tam sayılar arası
    if k in SISTEM_TAMSAYI_TURLERI and h in SISTEM_TAMSAYI_TURLERI:
        return tamsayi_ortuk_donusur_mu(k, h)
    # R2: tamdan gerçeğe
    if k in SISTEM_TAMSAYI_TURLERI and h in SISTEM_GERCEK_TURLERI:
        return True
    # R4: gerçek32 -> gerçek64 örtük
    if k == "gerçek32" and h == "gerçek64":
        return True
    # Dizi -> kesit dönüşümü
    if k.endswith(" dizisi") and h.startswith("kesit "):
        return k[:-7].strip() == h[6:].strip()
    m_sabit = re.match(r"^(\d+)\s+(.+)$", k)
    if m_sabit and h.startswith("kesit "):
        return m_sabit.group(2).strip() == h[6:].strip()
    # belki T bağlamında T -> belki T veya belki T -> belki T2
    if h.startswith("belki "):
        alt_h = h[6:].strip()
        if k.startswith("belki "):
            return ortuk_donusur_mu(k[6:].strip(), alt_h)
        return ortuk_donusur_mu(k, alt_h)
    # Sonuç[T, H] bağlamında: Sonuç[T1, H1] -> Sonuç[T2, H2] veya T1 -> Sonuç[T2, H2]
    h_sonuc = sonuc_turlerini_ayir(h)
    if h_sonuc is not None:
        ht, hh = h_sonuc
        k_sonuc = sonuc_turlerini_ayir(k)
        if k_sonuc is not None:
            kt, kh = k_sonuc
            return ortuk_donusur_mu(kt, ht) and ortuk_donusur_mu(kh, hh)
        return ortuk_donusur_mu(k, ht)
    # sözlük türleri tam eşleşmeli
    if k.startswith("sözlük[") and h.startswith("sözlük["):
        return k == h
    return False


def ortak_aritmetik_turu(tur1, tur2):
    """
    R6: İkili aritmetik ve karşılaştırma için ortak tür bulur.
    Dönüş: (ortak_tur, tur1_donusum, tur2_donusum)
    """
    t1 = kanonik_tur_adi(tur1)
    t2 = kanonik_tur_adi(tur2)
    if t1 not in SISTEM_SAYI_TURLERI or t2 not in SISTEM_SAYI_TURLERI:
        return None, None, None
    if t1 == t2:
        return t1, None, None

    if t1 in SISTEM_TAMSAYI_TURLERI and t2 in SISTEM_TAMSAYI_TURLERI:
        if tamsayi_ortuk_donusur_mu(t1, t2):
            return t2, t2, None
        if tamsayi_ortuk_donusur_mu(t2, t1):
            return t1, None, t1
        return None, None, None

    if t1 in SISTEM_GERCEK_TURLERI or t2 in SISTEM_GERCEK_TURLERI:
        if t1 == "gerçek32" and t2 == "gerçek32":
            return "gerçek32", None, None
        if t1 == "gerçek32" and t2 in SISTEM_TAMSAYI_TURLERI:
            return "gerçek32", None, "gerçek32"
        if t2 == "gerçek32" and t1 in SISTEM_TAMSAYI_TURLERI:
            return "gerçek32", "gerçek32", None
        d1 = "gerçek64" if t1 != "gerçek64" else None
        d2 = "gerçek64" if t2 != "gerçek64" else None
        return "gerçek64", d1, d2

    return None, None, None


def sabit_deger_hesapla(dugum):
    """
    AST düğümünün yalnızca değişmezlerden oluşan sabit değerini hesaplar.
    Dönüş: (değer, ondalıklı_mı) veya hata kodu veya None.
    """
    if isinstance(dugum, SayiDugumu):
        s_val = str(dugum.deger)
        if isinstance(dugum.deger, Decimal) or "." in s_val or "e" in s_val.lower():
            return float(dugum.deger), True
        return int(dugum.deger), False

    if isinstance(dugum, TekTerimliIslemDugumu):
        alt = sabit_deger_hesapla(dugum.ifade)
        if alt is not None and isinstance(alt, tuple):
            val, ondalik = alt
            if dugum.islec == "-":
                return -val, ondalik
            if dugum.islec == "+":
                return val, ondalik

    if isinstance(dugum, IkiTerimliIslemDugumu):
        s1 = sabit_deger_hesapla(dugum.sol)
        s2 = sabit_deger_hesapla(dugum.sag)
        if isinstance(s1, tuple) and isinstance(s2, tuple):
            v1, o1 = s1
            v2, o2 = s2
            ondalik = o1 or o2
            op = dugum.islec
            try:
                if op == "+":
                    return v1 + v2, ondalik
                elif op == "-":
                    return v1 - v2, ondalik
                elif op == "*":
                    return v1 * v2, ondalik
                elif op == "/":
                    if v2 == 0:
                        return "SIFIR_BOLME"
                    return v1 / v2, True
                elif op == "//":
                    if v2 == 0:
                        return "SIFIR_BOLME"
                    return v1 // v2, False
                elif op == "%":
                    if v2 == 0:
                        return "SIFIR_BOLME"
                    return v1 % v2, False
                elif op == "**":
                    if not ondalik and v2 < 0:
                        return "NEGATIF_US"
                    return v1 ** v2, ondalik
            except Exception:
                return None

    if isinstance(dugum, IslevCagrisiDugumu):
        islev_adi = getattr(dugum.hedef, "ad", None) or getattr(dugum.hedef, "nitelik", None)
        if islev_adi:
            islev_kucuk = turkce_kucuk(islev_adi)
            if islev_kucuk in ("bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya") and len(dugum.argumanlar) == 2:
                s1 = sabit_deger_hesapla(dugum.argumanlar[0])
                s2 = sabit_deger_hesapla(dugum.argumanlar[1])
                if isinstance(s1, tuple) and isinstance(s2, tuple) and not s1[1] and not s2[1]:
                    if islev_kucuk == "bit_ve": return s1[0] & s2[0], False
                    if islev_kucuk == "bit_veya": return s1[0] | s2[0], False
                    if islev_kucuk in ("bit_özel_veya", "bit_ozel_veya"): return s1[0] ^ s2[0], False
            elif islev_kucuk in ("bit_değil", "bit_degil") and len(dugum.argumanlar) == 1:
                s1 = sabit_deger_hesapla(dugum.argumanlar[0])
                if isinstance(s1, tuple) and not s1[1]:
                    return -s1[0] - 1, False
    return None


def monomorf_tur_parcasi(tur_str):
    """Bir kanonik türü monomorflaştırılmış somut ad bileşenine dönüştürür."""
    k = kanonik_tur_adi(tur_str)
    if k == "Bölge":
        return "Bolge"
    if k.endswith(" dizisi"):
        return f"dizi_{monomorf_tur_parcasi(k[:-7].strip())}"
    if k.startswith("kesit "):
        return f"kesit_{monomorf_tur_parcasi(k[6:].strip())}"
    if k.startswith("belki "):
        return f"belki_{monomorf_tur_parcasi(k[6:].strip())}"
    sp = sonuc_turlerini_ayir(k)
    if sp is not None:
        return f"sonuc_{monomorf_tur_parcasi(sp[0])}_{monomorf_tur_parcasi(sp[1])}"
    sp_s = sozluk_turlerini_ayir(k)
    if sp_s is not None:
        return f"sozluk_{monomorf_tur_parcasi(sp_s[0])}_{monomorf_tur_parcasi(sp_s[1])}"
    m = re.match(r"^(\d+)\s+(.+)$", k)
    if m:
        return f"sabit{m.group(1)}_{monomorf_tur_parcasi(m.group(2).strip())}"
    temel_map = {
        "tam8": "tam8", "tam16": "tam16", "tam32": "tam32", "tam64": "tam64",
        "doğal8": "dogal8", "doğal16": "dogal16", "doğal32": "dogal32", "doğal64": "dogal64",
        "boyut": "boyut", "gerçek32": "gercek32", "gerçek64": "gercek64",
        "mantık": "mantik", "karakter": "karakter", "metin": "metin",
    }
    if k in temel_map:
        return temel_map[k]
    return k.replace(".", "_m_")


def monomorf_ad_uret(sablon_ad, tur_arglari):
    """Deterministik somut kalıp/işlev kısa adı üretir (örn. 'Kutu__tam32', 'Cift__tam32__metin')."""
    parcalar = [monomorf_tur_parcasi(t) for t in tur_arglari]
    return sablon_ad + "__" + "__".join(parcalar)


def tur_metninden_dugum(tur_str, satir=0, sutun=0):
    """Bir tür metnini (örn. 'tam32 dizisi', 'Kutu__tam32', 'mat.Vektor') TurDugumu AST'sine çevirir."""
    s = str(tur_str).strip()
    try:
        sc = SozcukCozumleyici(s, dosya_adi="<tür>")
        belirtecler = sc.belirtecleri_al()
        ayr = SozdizimCozumleyici(belirtecler, dosya_adi="<tür>", kaynak_kod=s)
        t_dugum = ayr._tur_ifadesi()
        t_dugum.satir = satir
        t_dugum.sutun = sutun
        return t_dugum
    except Exception:
        return TemelTurDugumu(s, satir=satir, sutun=sutun)


def tur_dugumu_ikame(tur_dugumu, esleme):
    """TurDugumu içindeki tüm tür parametrelerini özyinelemeli olarak somut türlerle ikame eder."""
    if tur_dugumu is None:
        return None
    if isinstance(tur_dugumu, TemelTurDugumu):
        if tur_dugumu.ad in esleme:
            return tur_metninden_dugum(esleme[tur_dugumu.ad], satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
        return TemelTurDugumu(tur_dugumu.ad, satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    if isinstance(tur_dugumu, BelkiTurDugumu):
        return BelkiTurDugumu(tur_dugumu_ikame(tur_dugumu.hedef_tur, esleme), satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    if isinstance(tur_dugumu, KesitTurDugumu):
        return KesitTurDugumu(tur_dugumu_ikame(tur_dugumu.hedef_tur, esleme), satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    if isinstance(tur_dugumu, DiziTurDugumu):
        return DiziTurDugumu(tur_dugumu_ikame(tur_dugumu.eleman_turu, esleme), satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    if isinstance(tur_dugumu, SabitDiziTurDugumu):
        return SabitDiziTurDugumu(tur_dugumu.boyut, tur_dugumu_ikame(tur_dugumu.eleman_turu, esleme), satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    if isinstance(tur_dugumu, JenerikTurDugumu):
        yeni_p = [tur_dugumu_ikame(p, esleme) for p in tur_dugumu.parametreler]
        return JenerikTurDugumu(tur_dugumu.ad, yeni_p, satir=tur_dugumu.satir, sutun=tur_dugumu.sutun)
    return copy.deepcopy(tur_dugumu)


def tur_metni_ikame(tur_str, esleme):
    """Metin biçimindeki bir tür ifadesinde tür parametrelerini somut türlerle ikame eder."""
    dugum = tur_metninden_dugum(tur_str)
    return tur_dugumu_ikame(dugum, esleme).metin()


def ast_ikame_et(dugum, esleme):
    """Şablon AST düğümünü derin kopyalar ve içindeki bütün tür parametrelerini esleme ile ikame eder."""
    klon = copy.deepcopy(dugum)

    def _uygula(n):
        if n is None:
            return None
        if isinstance(n, TurDugumu):
            return tur_dugumu_ikame(n, esleme)
        if isinstance(n, DegiskenTanimDugumu):
            if n.tur is not None:
                n.tur = tur_dugumu_ikame(n.tur, esleme)
            if n.deger is not None:
                n.deger = _uygula(n.deger)
            return n
        if isinstance(n, IslevTanimDugumu):
            n.tur_parametreleri = []
            if n.parametre_turleri:
                n.parametre_turleri = {
                    p_ad: tur_dugumu_ikame(p_t, esleme) if p_t is not None else None
                    for p_ad, p_t in n.parametre_turleri.items()
                }
            if n.donus_turu is not None:
                n.donus_turu = tur_dugumu_ikame(n.donus_turu, esleme)
            if n.varsayilanlar:
                n.varsayilanlar = {k: _uygula(v) for k, v in n.varsayilanlar.items()}
            n.govde = [_uygula(d) for d in n.govde]
            return n
        if isinstance(n, KalipTanimDugumu):
            n.tur_parametreleri = []
            n.alanlar = [_uygula(a) for a in n.alanlar]
            n.metotlar = [_uygula(m) for m in n.metotlar]
            return n
        if isinstance(n, IslevCagrisiDugumu):
            if getattr(n, "tur_argumanlari", None):
                n.tur_argumanlari = [tur_metni_ikame(ta, esleme) for ta in n.tur_argumanlari]
            # bayt_boyutu(T) veya bayt_boyutu(Kutu[T]) içi tür parametresi ikamesi
            if (
                isinstance(n.hedef, DegiskenDugumu)
                and ascii_katla(turkce_kucuk(n.hedef.ad)) == "bayt_boyutu"
                and len(n.argumanlar) == 1
            ):
                arg0 = n.argumanlar[0]
                if isinstance(arg0, TurDugumu):
                    n.argumanlar[0] = tur_dugumu_ikame(arg0, esleme)
                    return n
                if isinstance(arg0, DegiskenDugumu) and arg0.ad in esleme:
                    n.argumanlar[0] = tur_metninden_dugum(esleme[arg0.ad], satir=arg0.satir, sutun=arg0.sutun)
                    return n
                if (
                    isinstance(arg0, IndeksErisimDugumu)
                    and isinstance(arg0.indeks, DegiskenDugumu)
                    and arg0.indeks.ad in esleme
                    and isinstance(arg0.hedef, (DegiskenDugumu, NitelikErisimDugumu))
                ):
                    h_ad = arg0.hedef.ad if isinstance(arg0.hedef, DegiskenDugumu) else (
                        f"{arg0.hedef.hedef.ad}.{arg0.hedef.nitelik}" if isinstance(arg0.hedef.hedef, DegiskenDugumu) else None
                    )
                    if h_ad:
                        n.argumanlar[0] = tur_metninden_dugum(
                            f"{h_ad}[{esleme[arg0.indeks.ad]}]", satir=arg0.satir, sutun=arg0.sutun
                        )
                        return n
            # T(x) gibi tür dönüşümü / kurucu çağrısı ikamesi
            if isinstance(n.hedef, DegiskenDugumu) and n.hedef.ad in esleme:
                hedef_t = esleme[n.hedef.ad]
                if " " not in hedef_t and "[" not in hedef_t and "." not in hedef_t:
                    n.hedef.ad = hedef_t
            n.hedef = _uygula(n.hedef)
            n.argumanlar = [_uygula(a) for a in n.argumanlar]
            return n
        if isinstance(n, Dugum):
            for k, v in list(vars(n).items()):
                if isinstance(v, Dugum):
                    setattr(n, k, _uygula(v))
                elif isinstance(v, list):
                    yeni_liste = []
                    for oge in v:
                        if isinstance(oge, Dugum):
                            yeni_liste.append(_uygula(oge))
                        elif isinstance(oge, tuple):
                            yeni_liste.append(tuple(
                                [_uygula(x) for x in el] if isinstance(el, list) else (_uygula(el) if isinstance(el, Dugum) else el)
                                for el in oge
                            ))
                        else:
                            yeni_liste.append(oge)
                    setattr(n, k, yeni_liste)
                elif isinstance(v, dict):
                    setattr(n, k, {dk: (_uygula(dv) if isinstance(dv, Dugum) else dv) for dk, dv in v.items()})
            return n
        return n

    return _uygula(klon)


class SistemDenetleyici(Denetleyici):
    """
    Sistem Kipi Statik Tür ve Anlam Denetleyicisi (Aşama B1).
    - Kesin statik tür denetimi; kademeli tür yok.
    - HER ifade düğümüne kanonik 'statik_tur' yazar.
    - Örtük dönüşüm varsa 'ortuk_donusum' alanına hedef kanonik türü yazar.
    - Sistem kipi kuralları R1-R14 ve Bölüm 3 yasaklarını uygular.
    """

    SOZLUK_ANAHTAR_TURLERI = SISTEM_TAMSAYI_TURLERI | {"metin", "karakter", "mantık"}

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", _modul_durumu=None, _modul_kimlik=None):
        super().__init__(dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
        self.gecisli_kuresel_yazma = {}
        self.kuresel_dbt_adlari = set()
        self._modul_kimlik = _modul_kimlik
        self._modul_baglantilari = {}  # takma_ad -> YuklenenModul
        self._on_tanim_asamasinda = False
        if _modul_durumu is None:
            _modul_durumu = {
                "onbellek": {},       # abspath -> YuklenenModul
                "yukleniyor": [],     # [(abspath, kisa_ad), ...]
                "topolojik": [],      # [YuklenenModul, ...]
                "kimlik_sayaci": {},  # base -> count
                "kaliplar": {},       # kanonik_kalip_adi -> KalipSembolu
                "monomorf_kaliplar": {},      # (mk, sablon_ad, tuple(turler)) -> (KalipTanimDugumu, KalipSembolu, modul_obj)
                "monomorf_kalip_sirasi": [],  # [anahtar, ...]
                "monomorf_islevler": {},      # (mk, sablon_ad, tuple(turler)) -> (IslevTanimDugumu, IslevSembolu, modul_obj)
                "monomorf_islev_sirasi": [],  # [anahtar, ...]
                "monomorf_ad_kullanim": {},   # (mk, kisa_ad) -> anahtar
                "bekleyen_kalip_govdeleri": [],  # [(denetleyici, somut_d, tanim_kapsami, anahtar), ...]
                "monomorf_derinlik": 0,
            }
        self._modul_durumu = _modul_durumu

    def _kalip_bul(self, tur_str, kapsam=None):
        """Yerel kapsamdan veya yüklü modül kayıtlarından KalipSembolu bulur."""
        if not tur_str:
            return None
        if kapsam is not None:
            sem = kapsam.bul(tur_str)
            if isinstance(sem, KalipSembolu):
                return sem
        return self._modul_durumu["kaliplar"].get(tur_str)

    def _kalip_alan_turu(self, kalip_sembol, alan, kapsam=None):
        """Kalıp alanının çözülmüş kanonik türünü döndürür."""
        a_ad = getattr(alan, "ad", None) or (alan.hedef.ad if hasattr(alan, "hedef") and hasattr(alan.hedef, "ad") else None)
        if a_ad and a_ad in getattr(kalip_sembol, "cozulmus_alan_turleri", {}):
            return kalip_sembol.cozulmus_alan_turleri[a_ad]
        if getattr(alan, "statik_tur", None) and alan.statik_tur not in ("herhangi", "hata"):
            return alan.statik_tur
        if getattr(alan, "tur", None) is not None:
            return self._tur_coz(self.tur_metni(alan.tur), kapsam or self.kuresel_kapsam, dugum=alan)
        return "herhangi"

    def _tur_coz(self, tur_str, kapsam, dugum=None, hata_ver=True):
        """Nitelikli modül tür adlarını (m.Vektor) ve yerel modül kalıplarını kanonik türe çözer."""
        if not tur_str:
            return "herhangi"
        s = str(tur_str).strip()
        kucuk = turkce_kucuk(s)
        if kucuk.endswith(" dizisi"):
            return f"{self._tur_coz(s[:-7].strip(), kapsam, dugum=dugum, hata_ver=hata_ver)} dizisi"
        if kucuk.startswith("dizi[") and s.endswith("]"):
            return f"{self._tur_coz(s[s.index('[') + 1:-1].strip(), kapsam, dugum=dugum, hata_ver=hata_ver)} dizisi"
        if kucuk.startswith("kesit "):
            return f"kesit {self._tur_coz(s[6:].strip(), kapsam, dugum=dugum, hata_ver=hata_ver)}"
        if kucuk.startswith("belki "):
            return f"belki {self._tur_coz(s[6:].strip(), kapsam, dugum=dugum, hata_ver=hata_ver)}"
        sp_sonuc = sonuc_turlerini_ayir(s)
        if sp_sonuc is not None:
            t_el = self._tur_coz(sp_sonuc[0], kapsam, dugum=dugum, hata_ver=hata_ver)
            h_el = self._tur_coz(sp_sonuc[1], kapsam, dugum=dugum, hata_ver=hata_ver)
            return f"Sonuç[{t_el}, {h_el}]"
        sp_sozluk = sozluk_turlerini_ayir(s)
        if sp_sozluk is not None:
            k_el = self._tur_coz(sp_sozluk[0], kapsam, dugum=dugum, hata_ver=hata_ver)
            v_el = self._tur_coz(sp_sozluk[1], kapsam, dugum=dugum, hata_ver=hata_ver)
            return f"sözlük[{k_el}, {v_el}]"
        m_arr = re.match(r"^(\d+)\s+(.+)$", s)
        if m_arr:
            return f"{m_arr.group(1)} {self._tur_coz(m_arr.group(2).strip(), kapsam, dugum=dugum, hata_ver=hata_ver)}"

        # Genel kalıp örneklemesi: Kutu[tam32], Cift[tam32, metin], Kutu[Kutu[tam32]], m.Yigin[tam32]
        if "[" in s and s.endswith("]"):
            ilk_kose = s.index("[")
            bas_ad = s[:ilk_kose].strip()
            ic_str = s[ilk_kose + 1:-1].strip()
            ham_arglar = derinlikli_virgul_bol(ic_str) if ic_str else []
            return self._genel_kalip_tur_coz(bas_ad, ham_arglar, kapsam, dugum=dugum, hata_ver=hata_ver)

        # Nitelikli modül türü: m.Vektor
        if "." in s:
            if s in self._modul_durumu["kaliplar"]:
                return s
            parcalar = s.split(".", 1)
            mod_ad, tip_ad = parcalar[0].strip(), parcalar[1].strip()
            mod_sem = kapsam.bul(mod_ad) if kapsam is not None else None
            if isinstance(mod_sem, ModulSembolu):
                mod = mod_sem.modul
                if tip_ad in mod.gizli_adlar:
                    if hata_ver and dugum is not None:
                        self.hata_ekle(
                            f"'{mod.kisa_ad}' modülündeki '{tip_ad}' dışa açık değil; modülde 'açık' ile işaretlemelisin.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    return "hata"
                if tip_ad not in mod.acik_adlar:
                    if hata_ver and dugum is not None:
                        self.hata_ekle(
                            f"'{mod.kisa_ad}' modülünde '{tip_ad}' adında bir tanım yok.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=en_yakin_oner(tip_ad, mod.acik_adlar)
                        )
                    return "hata"
                hedef_sem = mod.kapsam.bul(tip_ad)
                if isinstance(hedef_sem, KalipSembolu):
                    return hedef_sem.ad
                if isinstance(hedef_sem, GenelKalipSembolu):
                    if hata_ver and dugum is not None:
                        self.hata_ekle(
                            f"'{mod.kisa_ad}.{tip_ad}' genel bir kalıptır; tür argümanlarını belirtmelisin (örn. {mod_ad}.{tip_ad}[tam32]).",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    return "hata"
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{mod.kisa_ad}.{tip_ad}' bir kalıp/tür değil.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return "hata"
            if hata_ver and dugum is not None:
                self.hata_ekle(
                    f"'{mod_ad}' adında bir modül yüklü değil.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            return "hata"

        k = kanonik_tur_adi(s)
        if kapsam is not None:
            yerel_sem = kapsam.bul(k)
            if isinstance(yerel_sem, KalipSembolu):
                return yerel_sem.ad
            if isinstance(yerel_sem, GenelKalipSembolu):
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{k}' genel bir kalıptır; tür argümanlarını belirtmelisin (örn. {k}[tam32]).",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return "hata"
        return k

    # -------------------------------------------------------------------------
    # PGÖ 0003 K8: Derleme Zamanı Monomorflaştırma (Genel Kalıplar ve İşlevler)
    # -------------------------------------------------------------------------
    def _monomorf_benzersiz_kisa_ad(self, mk, sablon_ad, tur_arglari, anahtar):
        temel = monomorf_ad_uret(sablon_ad, tur_arglari)
        kullanim = self._modul_durumu["monomorf_ad_kullanim"]
        aday = temel
        sayac = 2
        while (mk, aday) in kullanim and kullanim[(mk, aday)] != anahtar:
            aday = f"{temel}_{sayac}"
            sayac += 1
        kullanim[(mk, aday)] = anahtar
        return aday

    def _degistiren_metotlari_guncelle(self):
        kaliplar_dict = dict(self._modul_durumu["kaliplar"])
        for ad, sem in self.kuresel_kapsam.semboller.items():
            if isinstance(sem, KalipSembolu):
                kaliplar_dict[sem.ad] = sem
                kaliplar_dict[ad] = sem
        islevler_dict = {ad: sem for ad, sem in self.kuresel_kapsam.semboller.items() if isinstance(sem, IslevSembolu)}
        for _anahtar, (_fn_d, fn_sem, _mod) in self._modul_durumu["monomorf_islevler"].items():
            islevler_dict[fn_sem.ad] = fn_sem
        if kaliplar_dict:
            tum_kaliplar_degistiren_metotlari_analiz_et(kaliplar_dict, islevler_dict=islevler_dict)

    def _genel_tur_argumanlarini_coz(self, sablon, ham_tur_arglar, kapsam, dugum=None, hata_ver=True, kalip_mi=True):
        """Verilen açık tür argümanlarını sayı ve geçerlilik açısından denetleyip kanonik türlere çözer."""
        etiket = "kalıbı" if kalip_mi else "işlevi"
        beklenen_n = len(sablon.tur_parametreleri)
        verilen_n = len(ham_tur_arglar)
        if verilen_n != beklenen_n:
            if hata_ver and dugum is not None:
                self.hata_ekle(
                    f"'{sablon.ad}' genel {etiket} {beklenen_n} tür parametresi bekliyor, {verilen_n} verildi.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu=f"Örnek: {sablon.ad}[{', '.join('tam32' for _ in sablon.tur_parametreleri)}]"
                )
            return None

        cozulmus = []
        for ham in ham_tur_arglar:
            ham_s = str(ham).strip()
            if ham_s == "herhangi":
                if hata_ver and dugum is not None:
                    self.hata_ekle("Sistem kipinde 'herhangi' (dinamik tür) kullanılamaz.", satir=dugum.satir, sutun=dugum.sutun)
                return None
            if ham_s == "sayı" or tur_adi_norm(ham_s) == "sayı":
                if hata_ver and dugum is not None:
                    self.hata_ekle("Sistem kipinde 'sayı' türü yok; 'tam64' ya da 'gerçek64' gibi kesin bir tür seç.", satir=dugum.satir, sutun=dugum.sutun)
                return None
            coz = self._tur_coz(ham_s, kapsam, dugum=dugum, hata_ver=hata_ver)
            if not coz or coz in ("hata", "herhangi", "yok"):
                return None
            if not self._tur_gecerli_mi(coz, kapsam):
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{sablon.ad}' genel {etiket} için bilinmeyen tür argümanı: '{ham_s}'.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return None
            self._sozluk_turu_denetle(coz, kapsam, dugum)
            cozulmus.append(coz)
        return cozulmus

    def _genel_kalip_tur_coz(self, bas_ad, ham_arglar, kapsam, dugum=None, hata_ver=True):
        """'Kutu[tam32]', 'Cift[tam32, metin]', 'm.Yigin[tam32]' tür ifadesini somutlaştırır."""
        bas_low = ascii_katla(turkce_kucuk(bas_ad))
        if bas_low == "sonuc":
            if hata_ver and dugum is not None:
                self.hata_ekle(
                    f"'Sonuç' türü tam olarak 2 tür parametresi (Sonuç[T, H]) bekliyor, {len(ham_arglar)} verildi.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            return "hata"
        if bas_low == "sozluk":
            if hata_ver and dugum is not None:
                self.hata_ekle(
                    f"'sözlük' türü tam olarak 2 tür parametresi (sözlük[A, D]) bekliyor, {len(ham_arglar)} verildi.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            return "hata"

        sablon = None
        if "." in bas_ad:
            mod_ad, tip_ad = bas_ad.split(".", 1)
            mod_ad, tip_ad = mod_ad.strip(), tip_ad.strip()
            mod_sem = kapsam.bul(mod_ad) if kapsam is not None else None
            if not isinstance(mod_sem, ModulSembolu):
                if hata_ver and dugum is not None:
                    self.hata_ekle(f"'{mod_ad}' adında bir modül yüklü değil.", satir=dugum.satir, sutun=dugum.sutun)
                return "hata"
            mod = mod_sem.modul
            if tip_ad in mod.gizli_adlar:
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{mod.kisa_ad}' modülündeki '{tip_ad}' dışa açık değil; modülde 'açık' ile işaretlemelisin.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return "hata"
            if tip_ad not in mod.acik_adlar:
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{mod.kisa_ad}' modülünde '{tip_ad}' adında bir tanım yok.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu=en_yakin_oner(tip_ad, mod.acik_adlar)
                    )
                return "hata"
            hedef_sem = mod.kapsam.bul(tip_ad)
            if isinstance(hedef_sem, GenelKalipSembolu):
                sablon = hedef_sem
            elif isinstance(hedef_sem, KalipSembolu):
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{mod_ad}.{tip_ad}' genel bir kalıp değil; tür argümanı alamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return "hata"
            else:
                if hata_ver and dugum is not None:
                    self.hata_ekle(f"'{mod.kisa_ad}.{tip_ad}' bir kalıp/tür değil.", satir=dugum.satir, sutun=dugum.sutun)
                return "hata"
        else:
            hedef_sem = kapsam.bul(bas_ad) if kapsam is not None else None
            if isinstance(hedef_sem, GenelKalipSembolu):
                sablon = hedef_sem
            elif isinstance(hedef_sem, KalipSembolu):
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{bas_ad}' genel bir kalıp değil; tür argümanı alamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                return "hata"
            else:
                if hata_ver and dugum is not None:
                    self.hata_ekle(
                        f"'{bas_ad}' adında bir genel kalıp tanımlanmamış.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu=en_yakin_oner(bas_ad, kapsam.tum_gorunur_adlar()) if kapsam else None
                    )
                return "hata"

        cozulmus_arglar = self._genel_tur_argumanlarini_coz(
            sablon, ham_arglar, kapsam, dugum=dugum, hata_ver=hata_ver, kalip_mi=True
        )
        if cozulmus_arglar is None:
            return "hata"

        somut_sem = self._genel_kalip_somutlastir(sablon, cozulmus_arglar, cagri_dugumu=dugum)
        return somut_sem.ad if somut_sem is not None else "hata"

    def _genel_kalip_somutlastir(self, sablon, tur_arglari, cagri_dugumu=None):
        """Genel kalıp şablonunu verilen somut tür argümanlarıyla monomorflaştırır ve tam denetimden geçirir."""
        mk = sablon.modul_kimlik
        anahtar = (mk, sablon.ad, tuple(tur_arglari))
        onbellek = self._modul_durumu["monomorf_kaliplar"]
        if anahtar in onbellek:
            return onbellek[anahtar][1]

        if self._modul_durumu["monomorf_derinlik"] >= 32:
            sat = getattr(cagri_dugumu, "satir", sablon.satir) if cagri_dugumu else sablon.satir
            sut = getattr(cagri_dugumu, "sutun", sablon.sutun) if cagri_dugumu else sablon.sutun
            self.hata_ekle(
                f"'{sablon.ad}' genel kalıbının somutlaştırma derinliği sınırı (32) aşıldı; sonsuz tür özyinelemesi olabilir.",
                satir=sat, sutun=sut
            )
            return None

        somut_kisa_ad = self._monomorf_benzersiz_kisa_ad(mk, sablon.ad, tur_arglari, ("kalip",) + anahtar)
        kanonik_ad = f"{mk}.{somut_kisa_ad}" if mk else somut_kisa_ad
        esleme = dict(zip(sablon.tur_parametreleri, tur_arglari))

        somut_d = ast_ikame_et(sablon.dugum, esleme)
        somut_d.ad = somut_kisa_ad
        somut_d.kanonik_ad = kanonik_ad
        somut_d.gorunen_ad = sablon.ad
        somut_d.tur_parametreleri = []
        somut_d.sikisik = bool(getattr(sablon.dugum, "sikisik", False))
        somut_d.acik = bool(sablon.acik)

        # Metotlarda açıkça yazılan ilk 'bu' ya da 'kendisi' parametresi somut kalıp türündedir
        for m in somut_d.metotlar:
            if m.parametreler and m.parametreler[0] in ("bu", "kendisi"):
                if m.parametreler[0] not in m.parametre_turleri or m.parametre_turleri[m.parametreler[0]] is None:
                    m.parametre_turleri[m.parametreler[0]] = TemelTurDugumu(somut_kisa_ad, satir=m.satir, sutun=m.sutun)

        kalip_sembolu = KalipSembolu(
            kanonik_ad,
            alanlar=somut_d.alanlar,
            metotlar=somut_d.metotlar,
            satir=somut_d.satir,
            sutun=somut_d.sutun,
            sikisik=somut_d.sikisik,
            orijinal_ad=sablon.ad,
            modul_kimlik=mk,
            sablon_adi=sablon.ad,
            sablon_modul_kimlik=mk,
            somut_tur_arglari=list(tur_arglari),
        )

        # Özyinelemeli/döngüsel tür başvurularını desteklemek için gövde denetiminden ÖNCE kaydet
        onbellek[anahtar] = (somut_d, kalip_sembolu, sablon.modul_obj)
        self._modul_durumu["monomorf_kalip_sirasi"].append(anahtar)
        self._modul_durumu["kaliplar"][kanonik_ad] = kalip_sembolu
        sablon.tanim_kapsami.tanimla(somut_kisa_ad, kalip_sembolu)
        if sablon.modul_obj is not None and sablon.acik:
            sablon.modul_obj.acik_adlar.add(somut_kisa_ad)

        tanim_denet = sablon.tanim_denetleyici or self
        eski_h = len(tanim_denet.hatalar)
        eski_n = len(tanim_denet.notlar)
        self._modul_durumu["monomorf_derinlik"] += 1
        try:
            # Alanların çözülmüş türlerini önceden doldur
            for alan in somut_d.alanlar:
                a_ad = getattr(alan, "ad", None) or (alan.hedef.ad if hasattr(alan, "hedef") and hasattr(alan.hedef, "ad") else None)
                a_tur_d = getattr(alan, "tur", None)
                if a_ad and a_tur_d is not None:
                    cozulmus = tanim_denet._tur_coz(tanim_denet.tur_metni(a_tur_d), sablon.tanim_kapsami, dugum=alan, hata_ver=True)
                    kalip_sembolu.cozulmus_alan_turleri[a_ad] = cozulmus
                    alan.statik_tur = cozulmus

            # Metot imzalarını önceden çöz
            for m in somut_d.metotlar:
                mp = {}
                for p_adi in m.parametreler:
                    if p_adi in ("bu", "kendisi"):
                        mp[p_adi] = kanonik_ad
                    elif p_adi in m.parametre_turleri and m.parametre_turleri[p_adi] is not None:
                        mp[p_adi] = tanim_denet._tur_coz(tanim_denet.tur_metni(m.parametre_turleri[p_adi]), sablon.tanim_kapsami, dugum=m, hata_ver=False)
                    else:
                        mp[p_adi] = None
                m.cozulmus_param_turleri = mp
                m.cozulmus_donus_turu = (
                    tanim_denet._tur_coz(tanim_denet.tur_metni(m.donus_turu), sablon.tanim_kapsami, dugum=m, hata_ver=False)
                    if m.donus_turu else None
                )

            if self._on_tanim_asamasinda:
                self._modul_durumu["bekleyen_kalip_govdeleri"].append((tanim_denet, somut_d, sablon.tanim_kapsami))
            else:
                tanim_denet._ziyaret_KalipTanim(somut_d, sablon.tanim_kapsami)
                self._degistiren_metotlari_guncelle()
        finally:
            self._modul_durumu["monomorf_derinlik"] -= 1
            if tanim_denet is not self:
                if len(tanim_denet.hatalar) > eski_h:
                    self.hatalar.extend(tanim_denet.hatalar[eski_h:])
                if len(tanim_denet.notlar) > eski_n:
                    self.notlar.extend(tanim_denet.notlar[eski_n:])

        return kalip_sembolu

    def _bekleyen_monomorf_kaliplari_denetle(self):
        """Ön tanım aşamasında oluşturulan monomorf kalıpların gövde ve metotlarını tam denetler."""
        kuyruk = self._modul_durumu["bekleyen_kalip_govdeleri"]
        while kuyruk:
            tanim_denet, somut_d, tanim_kapsami = kuyruk.pop(0)
            eski_h = len(tanim_denet.hatalar)
            eski_n = len(tanim_denet.notlar)
            tanim_denet._ziyaret_KalipTanim(somut_d, tanim_kapsami)
            if tanim_denet is not self:
                if len(tanim_denet.hatalar) > eski_h:
                    self.hatalar.extend(tanim_denet.hatalar[eski_h:])
                if len(tanim_denet.notlar) > eski_n:
                    self.notlar.extend(tanim_denet.notlar[eski_n:])
        self._degistiren_metotlari_guncelle()

    def _genel_islev_somutlastir(self, sablon, tur_arglari, cagri_dugumu=None):
        """Genel işlev şablonunu verilen somut tür argümanlarıyla monomorflaştırır ve tam denetimden geçirir."""
        mk = sablon.modul_kimlik
        anahtar = (mk, sablon.ad, tuple(tur_arglari))
        onbellek = self._modul_durumu["monomorf_islevler"]
        if anahtar in onbellek:
            return onbellek[anahtar][1]

        if self._modul_durumu["monomorf_derinlik"] >= 32:
            sat = getattr(cagri_dugumu, "satir", sablon.satir) if cagri_dugumu else sablon.satir
            sut = getattr(cagri_dugumu, "sutun", sablon.sutun) if cagri_dugumu else sablon.sutun
            self.hata_ekle(
                f"'{sablon.ad}' genel işlevinin somutlaştırma derinliği sınırı (32) aşıldı; sonsuz tür özyinelemesi olabilir.",
                satir=sat, sutun=sut
            )
            return None

        somut_kisa_ad = self._monomorf_benzersiz_kisa_ad(mk, sablon.ad, tur_arglari, ("islev",) + anahtar)
        esleme = dict(zip(sablon.tur_parametreleri, tur_arglari))

        somut_d = ast_ikame_et(sablon.dugum, esleme)
        somut_d.ad = somut_kisa_ad
        somut_d.orijinal_ad = sablon.ad
        somut_d.tur_parametreleri = []
        somut_d.acik = bool(sablon.acik)

        tanim_denet = sablon.tanim_denetleyici or self
        eski_h = len(tanim_denet.hatalar)
        eski_n = len(tanim_denet.notlar)
        self._modul_durumu["monomorf_derinlik"] += 1
        try:
            # İmzayı önceden çöz ve kaydet (özyinelemeli genel işlev çağrıları için!)
            p_turleri = {}
            for p_adi in somut_d.parametreler:
                if p_adi in somut_d.parametre_turleri and somut_d.parametre_turleri[p_adi] is not None:
                    p_turleri[p_adi] = tanim_denet._tur_coz(
                        tanim_denet.tur_metni(somut_d.parametre_turleri[p_adi]),
                        sablon.tanim_kapsami, dugum=somut_d, hata_ver=True
                    )
                else:
                    p_turleri[p_adi] = None
            donus_kanonik = (
                tanim_denet._tur_coz(
                    tanim_denet.tur_metni(somut_d.donus_turu),
                    sablon.tanim_kapsami, dugum=somut_d, hata_ver=True
                )
                if somut_d.donus_turu else None
            )
            somut_d.cozulmus_param_turleri = dict(p_turleri)
            somut_d.cozulmus_donus_turu = donus_kanonik

            islev_sembolu = IslevSembolu(
                ad=somut_kisa_ad,
                parametreler=somut_d.parametreler,
                govde=somut_d.govde,
                varsayilanlar=somut_d.varsayilanlar,
                donus_turu=donus_kanonik,
                parametre_turleri=p_turleri,
                satir=somut_d.satir,
                sutun=somut_d.sutun,
                parametre_degisir=getattr(somut_d, "parametre_degisir", {}),
            )

            onbellek[anahtar] = (somut_d, islev_sembolu, sablon.modul_obj)
            self._modul_durumu["monomorf_islev_sirasi"].append(anahtar)
            sablon.tanim_kapsami.tanimla(somut_kisa_ad, islev_sembolu)
            if sablon.modul_obj is not None and sablon.acik:
                sablon.modul_obj.acik_adlar.add(somut_kisa_ad)

            # Gövdeyi tam statik denetimden geçir
            tanim_denet._ziyaret_IslevTanim(somut_d, sablon.tanim_kapsami)
            if any(getattr(somut_d, "parametre_degisir", {}).values()):
                self._degistiren_metotlari_guncelle()
        finally:
            self._modul_durumu["monomorf_derinlik"] -= 1
            if tanim_denet is not self:
                if len(tanim_denet.hatalar) > eski_h:
                    self.hatalar.extend(tanim_denet.hatalar[eski_h:])
                if len(tanim_denet.notlar) > eski_n:
                    self.notlar.extend(tanim_denet.notlar[eski_n:])

        return islev_sembolu

    def _sablon_kalip_kimlik_bul(self, kalip_ad_str, sablon_kapsam):
        """Bir tür kalıbındaki 'Kutu' veya 'm.Kutu' adının (modul_kimlik, sablon_ad) çiftini bulur."""
        if "." in kalip_ad_str:
            mod_ad, tip_ad = kalip_ad_str.split(".", 1)
            mod_sem = sablon_kapsam.bul(mod_ad.strip()) if sablon_kapsam else None
            if isinstance(mod_sem, ModulSembolu):
                sem = mod_sem.modul.kapsam.bul(tip_ad.strip())
                if isinstance(sem, GenelKalipSembolu):
                    return (sem.modul_kimlik, sem.ad)
            return None
        sem = sablon_kapsam.bul(kalip_ad_str) if sablon_kapsam else None
        if isinstance(sem, GenelKalipSembolu):
            return (sem.modul_kimlik, sem.ad)
        return None

    def _tur_kalibi_esle(self, kalip_tur, somut_tur, tur_param_set, cikarilan, kapsam, sablon_kapsam):
        """Bir şablon tür düğümünü (T, T dizisi, kesit T, belki T, Kutu[T], Sonuç[T, H], sözlük[A, D]) somut türle eşleştirir."""
        if kalip_tur is None or not somut_tur or somut_tur in ("hata", "herhangi", "yok", "boş"):
            return True
        somut_k = kanonik_tur_adi(somut_tur)

        if isinstance(kalip_tur, TemelTurDugumu):
            if kalip_tur.ad in tur_param_set:
                if kalip_tur.ad not in cikarilan:
                    cikarilan[kalip_tur.ad] = somut_k
                    return True
                mevcut = cikarilan[kalip_tur.ad]
                if mevcut == somut_k:
                    return True
                if ortuk_donusur_mu(somut_k, mevcut):
                    return True
                if ortuk_donusur_mu(mevcut, somut_k):
                    cikarilan[kalip_tur.ad] = somut_k
                    return True
                return False
            return True

        if isinstance(kalip_tur, DiziTurDugumu):
            if somut_k.endswith(" dizisi"):
                return self._tur_kalibi_esle(kalip_tur.eleman_turu, somut_k[:-7].strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            return True

        if isinstance(kalip_tur, KesitTurDugumu):
            if somut_k.startswith("kesit "):
                return self._tur_kalibi_esle(kalip_tur.hedef_tur, somut_k[6:].strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            if somut_k.endswith(" dizisi"):
                return self._tur_kalibi_esle(kalip_tur.hedef_tur, somut_k[:-7].strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            m_arr = re.match(r"^\d+\s+(.+)$", somut_k)
            if m_arr:
                return self._tur_kalibi_esle(kalip_tur.hedef_tur, m_arr.group(1).strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            return True

        if isinstance(kalip_tur, BelkiTurDugumu):
            if somut_k.startswith("belki "):
                return self._tur_kalibi_esle(kalip_tur.hedef_tur, somut_k[6:].strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            return self._tur_kalibi_esle(kalip_tur.hedef_tur, somut_k, tur_param_set, cikarilan, kapsam, sablon_kapsam)

        if isinstance(kalip_tur, SabitDiziTurDugumu):
            m_arr = re.match(r"^(\d+)\s+(.+)$", somut_k)
            if m_arr and int(m_arr.group(1)) == kalip_tur.boyut:
                return self._tur_kalibi_esle(kalip_tur.eleman_turu, m_arr.group(2).strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
            return True

        if isinstance(kalip_tur, JenerikTurDugumu):
            ad_norm = ascii_katla(turkce_kucuk(kalip_tur.ad))
            if ad_norm == "dizi" and len(kalip_tur.parametreler) == 1:
                if somut_k.endswith(" dizisi"):
                    return self._tur_kalibi_esle(kalip_tur.parametreler[0], somut_k[:-7].strip(), tur_param_set, cikarilan, kapsam, sablon_kapsam)
                return True
            if ad_norm == "sonuc" and len(kalip_tur.parametreler) == 2:
                sp = sonuc_turlerini_ayir(somut_k)
                if sp is not None:
                    r1 = self._tur_kalibi_esle(kalip_tur.parametreler[0], sp[0], tur_param_set, cikarilan, kapsam, sablon_kapsam)
                    r2 = self._tur_kalibi_esle(kalip_tur.parametreler[1], sp[1], tur_param_set, cikarilan, kapsam, sablon_kapsam)
                    return r1 and r2
                return True
            if ad_norm == "sozluk" and len(kalip_tur.parametreler) == 2:
                sp = sozluk_turlerini_ayir(somut_k)
                if sp is not None:
                    r1 = self._tur_kalibi_esle(kalip_tur.parametreler[0], sp[0], tur_param_set, cikarilan, kapsam, sablon_kapsam)
                    r2 = self._tur_kalibi_esle(kalip_tur.parametreler[1], sp[1], tur_param_set, cikarilan, kapsam, sablon_kapsam)
                    return r1 and r2
                return True
            kal_sem = self._kalip_bul(somut_k, kapsam)
            if isinstance(kal_sem, KalipSembolu) and kal_sem.sablon_adi:
                beklenen_kimlik = self._sablon_kalip_kimlik_bul(kalip_tur.ad, sablon_kapsam)
                if (
                    beklenen_kimlik == (kal_sem.sablon_modul_kimlik, kal_sem.sablon_adi)
                    and len(kalip_tur.parametreler) == len(kal_sem.somut_tur_arglari)
                ):
                    ok = True
                    for kp, sa in zip(kalip_tur.parametreler, kal_sem.somut_tur_arglari):
                        if not self._tur_kalibi_esle(kp, sa, tur_param_set, cikarilan, kapsam, sablon_kapsam):
                            ok = False
                    return ok
        return True

    def _genel_tur_cikar(self, sablon, param_adlari, param_turleri, ham_argumanlar, kapsam, beklenen_tur=None, donus_turu=None, kalip_mi=False, cagri_dugumu=None):
        """Örtük çağrılarda argüman ifadelerinden (ve varsa beklenen türden) genel tür parametrelerini çıkarır."""
        tur_param_set = set(sablon.tur_parametreleri)
        cikarilan = {}

        # 0. Önce beklenen_tur doğrudan aynı genel kalıbın somutlaştırılmış türüyse ondan al
        # (örn. değişken k: Kutu[tam32] = Kutu(42) veya değişken y: Yigin[tam32] = Yigin())
        if kalip_mi and beklenen_tur:
            bek_k = kanonik_tur_adi(beklenen_tur)
            if bek_k.startswith("belki "):
                bek_k = bek_k[6:].strip()
            elif sp := sonuc_turlerini_ayir(bek_k):
                bek_k = sp[0]
            bek_sem = self._kalip_bul(bek_k, kapsam)
            if (
                isinstance(bek_sem, KalipSembolu)
                and bek_sem.sablon_adi == sablon.ad
                and bek_sem.sablon_modul_kimlik == sablon.modul_kimlik
                and len(bek_sem.somut_tur_arglari) == len(sablon.tur_parametreleri)
            ):
                return list(bek_sem.somut_tur_arglari)

        # Argümanları parametrelere eşle
        eslesenler = []  # [(p_adi, arg_val)]
        bagli_p = set()
        for idx, arg in enumerate(ham_argumanlar):
            if isinstance(arg, AdliArgumanDugumu):
                p_adi = hal_eki_parametre_esle(arg.ad, param_adlari)
                if p_adi and p_adi not in bagli_p:
                    bagli_p.add(p_adi)
                    eslesenler.append((p_adi, arg.deger))
            elif idx < len(param_adlari):
                p_adi = param_adlari[idx]
                if p_adi not in bagli_p:
                    bagli_p.add(p_adi)
                    eslesenler.append((p_adi, arg))

        def _degismez_mi(ifade):
            if isinstance(ifade, SayiDugumu):
                return True
            if isinstance(ifade, TekTerimliIslemDugumu) and ifade.islec in ("-", "+") and isinstance(ifade.ifade, SayiDugumu):
                return True
            return False

        def _tursuz_bos_kap_mi(ifade):
            if isinstance(ifade, BosDugumu):
                return True
            if isinstance(ifade, ListeDugumu) and not ifade.elemanlar:
                return True
            if isinstance(ifade, SozlukDugumu) and not ifade.ciftler:
                return True
            return False

        # Geçiş 1: Değişmez olmayan ifadelerden tür çıkar (örn. esit_mi(x32, 10) -> tam32)
        # Geçiş 2: Sayısal değişmezlerden kalan tür parametrelerini çıkar
        for gecis in (1, 2):
            for p_adi, arg_val in eslesenler:
                if _tursuz_bos_kap_mi(arg_val):
                    continue
                is_lit = _degismez_mi(arg_val)
                if gecis == 1 and is_lit:
                    continue
                if gecis == 2 and not is_lit:
                    continue
                p_tur_dugum = param_turleri.get(p_adi)
                if p_tur_dugum is None:
                    continue
                # Tür çıkarım yoklamasında hataları çoğaltma; asıl çağrı denetimi kesin hataları üretecek
                eski_h = len(self.hatalar)
                eski_n = len(self.notlar)
                arg_tur = self.cikar_tur(arg_val, kapsam)
                del self.hatalar[eski_h:]
                del self.notlar[eski_n:]
                if hasattr(arg_val, "ortuk_donusum"):
                    arg_val.ortuk_donusum = None
                if gecis == 2 and isinstance(p_tur_dugum, TemelTurDugumu) and p_tur_dugum.ad in cikarilan:
                    continue
                self._tur_kalibi_esle(p_tur_dugum, arg_tur, tur_param_set, cikarilan, kapsam, sablon.tanim_kapsami)

        # Eksik kalan tür parametresi varsa dönüş türü + beklenen_tur üzerinden çıkarım dene
        if not kalip_mi and donus_turu is not None and beklenen_tur:
            if any(tp not in cikarilan for tp in sablon.tur_parametreleri):
                self._tur_kalibi_esle(donus_turu, beklenen_tur, tur_param_set, cikarilan, kapsam, sablon.tanim_kapsami)

        eksikler = [tp for tp in sablon.tur_parametreleri if tp not in cikarilan]
        if eksikler:
            etiket = "kalıbı" if kalip_mi else "işlevi"
            sat = getattr(cagri_dugumu, "satir", sablon.satir) if cagri_dugumu else sablon.satir
            sut = getattr(cagri_dugumu, "sutun", sablon.sutun) if cagri_dugumu else sablon.sutun
            self.hata_ekle(
                f"'{sablon.ad}' genel {etiket} için '{eksikler[0]}' tür parametresi argümanlardan çıkarılamadı.",
                satir=sat, sutun=sut,
                ipucu=f"Açık tür argümanı belirt: {sablon.ad}[{', '.join('tam32' for _ in sablon.tur_parametreleri)}](...)"
            )
            return None

        return [cikarilan[tp] for tp in sablon.tur_parametreleri]

    def _sozluk_anahtar_turu_gecerli_mi(self, k_tur):
        if not k_tur or k_tur in ("hata", "herhangi"):
            return True
        return kanonik_tur_adi(k_tur) in self.SOZLUK_ANAHTAR_TURLERI

    def _sozluk_turu_denetle(self, tur_str, kapsam, dugum):
        """Tür ifadesi içindeki tüm 'sözlük[A, D]' anahtar/değer tür kurallarını denetler."""
        if not tur_str or tur_str in ("hata", "herhangi", "yok"):
            return
        t = kanonik_tur_adi(tur_str)
        if t.startswith("belki "):
            self._sozluk_turu_denetle(t[6:].strip(), kapsam, dugum)
            return
        if t.startswith("kesit "):
            self._sozluk_turu_denetle(t[6:].strip(), kapsam, dugum)
            return
        if t.endswith(" dizisi"):
            self._sozluk_turu_denetle(t[:-7].strip(), kapsam, dugum)
            return
        if sp := sonuc_turlerini_ayir(t):
            self._sozluk_turu_denetle(sp[0], kapsam, dugum)
            self._sozluk_turu_denetle(sp[1], kapsam, dugum)
            return
        if m := re.match(r"^(\d+)\s+(.+)$", t):
            self._sozluk_turu_denetle(m.group(2).strip(), kapsam, dugum)
            return
        if sp_s := sozluk_turlerini_ayir(t):
            a_tur, d_tur = sp_s
            if not self._sozluk_anahtar_turu_gecerli_mi(a_tur):
                self.hata_ekle(
                    f"'{a_tur}' türü sözlük anahtarı olarak kullanılamaz; yalnızca 'metin', tamsayı/doğal türler, 'karakter' veya 'mantık' anahtar olabilir.",
                    satir=getattr(dugum, "satir", 0), sutun=getattr(dugum, "sutun", 0),
                    ipucu="Geçerli anahtar türleri: metin, tam8..tam64, doğal8..doğal64, bayt, boyut, karakter, mantık."
                )
            if d_tur == "Bölge":
                self.hata_ekle(
                    "'Bölge' türü sözlük değeri olarak saklanamaz.",
                    satir=getattr(dugum, "satir", 0), sutun=getattr(dugum, "sutun", 0)
                )
            self._sozluk_turu_denetle(d_tur, kapsam, dugum)

    def dbt_mi(self, tur_str, kapsam=None):
        """Değiştirilebilir bileşik tür (DBT) mü?"""
        if not tur_str or tur_str in ("herhangi", "hata", "boş", "bos", "yok"):
            return False
        tur_str = kanonik_tur_adi(tur_str)
        if tur_str.startswith("belki "):
            return self.dbt_mi(tur_str[6:].strip(), kapsam)
        if tur_str.endswith(" dizisi") or tur_str == "dizi":
            return True
        if re.match(r"^\d+\s+", tur_str):
            return True
        if tur_str.startswith("sözlük[") or tur_str == "sözlük":
            return True
        if tur_str.startswith("kesit "):
            return False  # kesit salt okunurdur, DBT değildir
        if sonuc_turlerini_ayir(tur_str) is not None:
            return False  # Sonuç[T, H] değişmez kanaldır; değer çıkarma kopya/değer üretir
        if self._kalip_bul(tur_str, kapsam) is not None:
            return True
        return False

    def dbt_sozcukleri(self, tur_str):
        """Hata mesajları için türün Türkçe ek ve sözcük biçimini döndürür."""
        tur_str = kanonik_tur_adi(tur_str) if tur_str else ""
        if tur_str.startswith("belki "):
            tur_str = tur_str[6:].strip()
        if tur_str.endswith(" dizisi") or tur_str == "dizi" or re.match(r"^\d+\s+", tur_str):
            return "dizisini", "diziyi"
        if tur_str.startswith("sözlük[") or tur_str == "sözlük":
            return "sözlüğünü", "sözlüğü"
        return "kalıbını", "kalıbı"

    def taze_mi(self, dugum, kapsam=None):
        """Taze değer mi?"""
        if dugum is None or isinstance(dugum, (BosDugumu, SayiDugumu, MetinDugumu, MantikDugumu)):
            return True
        if isinstance(dugum, IslevCagrisiDugumu):
            fn_ad = None
            if isinstance(dugum.hedef, DegiskenDugumu):
                fn_ad = turkce_kucuk(dugum.hedef.ad)
            elif isinstance(dugum.hedef, NitelikErisimDugumu):
                fn_ad = turkce_kucuk(dugum.hedef.nitelik)

            # Taze sayılan yerleşikler:
            if fn_ad in ("kopya", "karakterler", "baytlar", "dizi_yap", "değer_al", "deger_al", "hata_al", "bölge", "bolge", "al", "anahtarlar", "değerler", "degerler"):
                return True
            if getattr(dugum, "modul_cagrisi", None) is not None:
                _, _, mod_uye = dugum.modul_cagrisi
                if isinstance(mod_uye, (IslevSembolu, KalipSembolu)):
                    return True
            if getattr(dugum, "monomorf_hedef", None) is not None:
                return True
            if fn_ad == "ekli":
                eklenen_oge = None
                if isinstance(dugum.hedef, NitelikErisimDugumu):
                    if dugum.argumanlar:
                        eklenen_oge = dugum.argumanlar[0]
                elif len(dugum.argumanlar) > 1:
                    eklenen_oge = dugum.argumanlar[1]
                if eklenen_oge is not None:
                    oge_val = eklenen_oge.deger if isinstance(eklenen_oge, AdliArgumanDugumu) else eklenen_oge
                    if self.dbt_mi(getattr(oge_val, "statik_tur", None), kapsam):
                        return self.taze_mi(oge_val, kapsam)
                return True

            st = getattr(dugum, "statik_tur", None)
            if self.dbt_mi(st, kapsam):
                if fn_ad in SISTEM_YERLESIKLERI or fn_ad in ("çıkar", "cikar", "en_büyük", "en_buyuk", "en_küçük", "en_kucuk"):
                    return False
                ham_ad = getattr(dugum.hedef, "ad", None) or getattr(dugum.hedef, "nitelik", None)
                sem = None
                if kapsam:
                    if ham_ad: sem = kapsam.bul(ham_ad)
                    if not sem and fn_ad: sem = kapsam.bul(fn_ad)
                if isinstance(sem, (IslevSembolu, KalipSembolu)):
                    return True
                return False
            return True
        if isinstance(dugum, ListeDugumu):
            for el in dugum.elemanlar:
                el_tur = getattr(el, "statik_tur", None)
                if self.dbt_mi(el_tur, kapsam) and not self.taze_mi(el, kapsam):
                    return False
            return True
        if isinstance(dugum, SozlukDugumu):
            for k, v in dugum.ciftler:
                k_tur = getattr(k, "statik_tur", None)
                if self.dbt_mi(k_tur, kapsam) and not self.taze_mi(k, kapsam):
                    return False
                v_tur = getattr(v, "statik_tur", None)
                if self.dbt_mi(v_tur, kapsam) and not self.taze_mi(v, kapsam):
                    return False
            return True
        if isinstance(dugum, DilimDugumu):
            st = getattr(dugum, "statik_tur", None)
            el_tur = None
            if st and st.startswith("kesit "):
                el_tur = st[6:].strip()
            elif hasattr(dugum, "hedef"):
                h_tur = getattr(dugum.hedef, "statik_tur", None)
                if h_tur:
                    if h_tur.endswith(" dizisi"):
                        el_tur = h_tur[:-7].strip()
                    elif re.match(r"^\d+\s+(.+)$", h_tur):
                        el_tur = re.match(r"^\d+\s+(.+)$", h_tur).group(1).strip()
            if el_tur and self.dbt_mi(el_tur, kapsam):
                return False
            return True
        if isinstance(dugum, KosulIfadesiDugumu):
            # Alanlar: dallar (koşul, değer) çiftleri ve varsayilan
            return all(self.taze_mi(deger, kapsam) for _kosul, deger in dugum.dallar) and self.taze_mi(dugum.varsayilan, kapsam)
        if isinstance(dugum, YoksaDugumu):
            return self.taze_mi(dugum.sol, kapsam) and self.taze_mi(dugum.sag, kapsam)
        if isinstance(dugum, OlmazsaDugumu):
            if dugum.kip == "dondur":
                return True
            if dugum.kip == "yakala" and isinstance(dugum.sag, HataDondurDugumu):
                return True
            if dugum.sag is not None:
                st = getattr(dugum, "statik_tur", None)
                if self.dbt_mi(st, kapsam):
                    return self.taze_mi(dugum.sag, kapsam)
            return True
        return False

    def ifade_metni(self, dugum):
        """Hata mesajında ifadenin gösterimi."""
        if isinstance(dugum, DegiskenDugumu):
            return dugum.ad
        if isinstance(dugum, NitelikErisimDugumu):
            return f"{self.ifade_metni(dugum.hedef)}.{dugum.nitelik}"
        if isinstance(dugum, IndeksErisimDugumu):
            return f"{self.ifade_metni(dugum.hedef)}[...]"
        if isinstance(dugum, DilimDugumu):
            return f"{self.ifade_metni(dugum.hedef)}[...]"
        return "<ifade>"

    def kok_sembol(self, hedef_dugum, kapsam):
        """Hedef ifadenin kök değişkenini ve sembolünü bulur (modül üyeleri dahil)."""
        cur = hedef_dugum
        while cur is not None:
            if isinstance(cur, DegiskenDugumu):
                return cur, kapsam.bul(cur.ad)
            elif isinstance(cur, NitelikErisimDugumu):
                if isinstance(cur.hedef, DegiskenDugumu):
                    m_sem = kapsam.bul(cur.hedef.ad)
                    if isinstance(m_sem, ModulSembolu):
                        mod = m_sem.modul
                        if cur.nitelik in mod.acik_adlar:
                            return cur, mod.kapsam.bul(cur.nitelik)
                        return cur, None
                cur = cur.hedef
            elif isinstance(cur, IndeksErisimDugumu):
                cur = cur.hedef
            else:
                return None, None
        return None, None

    def _ifade_koku(self, dugum):
        cur = dugum
        while cur is not None:
            if isinstance(cur, DegiskenDugumu):
                return cur.ad
            elif isinstance(cur, (NitelikErisimDugumu, IndeksErisimDugumu, DilimDugumu)):
                cur = cur.hedef
            elif isinstance(cur, AdliArgumanDugumu):
                cur = cur.deger
            else:
                return None
        return None

    def _ifadedeki_degisken_kokleri(self, dugum):
        """Verilen ifade ağacında başvurulan bütün değişken adlarını küme olarak döndürür."""
        kokler = set()
        gorulen = set()
        def _gez(n):
            if n is None or id(n) in gorulen:
                return
            gorulen.add(id(n))
            if isinstance(n, DegiskenDugumu):
                kokler.add(n.ad)
                return
            if isinstance(n, IslevCagrisiDugumu):
                # İşlev çağrısının hedefi bir değişkense (işlev adı), değişken kökü sayma;
                # nitelik erişimiyse alıcıyı gez
                if isinstance(n.hedef, NitelikErisimDugumu):
                    _gez(n.hedef.hedef)
                for a in n.argumanlar:
                    _gez(a.deger if isinstance(a, AdliArgumanDugumu) else a)
                return
            for v in vars(n).values():
                if isinstance(v, Dugum):
                    _gez(v)
                elif isinstance(v, (list, tuple)):
                    for item in v:
                        if isinstance(item, Dugum):
                            _gez(item)
        _gez(dugum)
        return kokler

    def _yerel_kesit_kaynagi_bul(self, ifade, kapsam):
        """
        Verilen ifade yerel bir diziden (N T veya T dizisi) üretilen bir kesit görünümüyse
        veya yerel bir diziye bağlı bir kesit değişkeniyse kaynak yerel değişkenin adını döndürür.
        """
        if ifade is None:
            return None
        if isinstance(ifade, DilimDugumu):
            kok_d, sem = self.kok_sembol(ifade.hedef, kapsam)
            if sem:
                if getattr(sem, "yerel_kesit_kaynagi", None):
                    return sem.yerel_kesit_kaynagi
                if sem.rol == "yerel" and sem.tur and (sem.tur.endswith(" dizisi") or re.match(r"^\d+\s+", sem.tur)):
                    return sem.ad
            return None
        if isinstance(ifade, DegiskenDugumu):
            sem = kapsam.bul(ifade.ad)
            if sem:
                if getattr(sem, "yerel_kesit_kaynagi", None):
                    return sem.yerel_kesit_kaynagi
                if sem.rol == "yerel" and sem.tur and (sem.tur.endswith(" dizisi") or re.match(r"^\d+\s+", sem.tur)):
                    return sem.ad
            return None
        if isinstance(ifade, KosulIfadesiDugumu):
            for _k, deger in ifade.dallar:
                k_ad = self._yerel_kesit_kaynagi_bul(deger, kapsam)
                if k_ad:
                    return k_ad
            return self._yerel_kesit_kaynagi_bul(ifade.varsayilan, kapsam)
        if isinstance(ifade, YoksaDugumu):
            return self._yerel_kesit_kaynagi_bul(ifade.sol, kapsam) or self._yerel_kesit_kaynagi_bul(ifade.sag, kapsam)
        return None

    def _govde_kuresele_yazar_mi(self, govde, kuresel_ad):
        DEGISIKLIK_YERLESIKLERI = {
            "ekle", "çıkar", "cikar", "sil", "sıralan", "siralan",
            "terslen", "temizlen", "süzül", "suzul", "tekilleş", "tekilles"
        }
        gorulen = set()
        yazar = False
        def _tara(n):
            nonlocal yazar
            if yazar or n is None or id(n) in gorulen:
                return
            gorulen.add(id(n))
            if isinstance(n, AtamaDugumu):
                if self._ifade_koku(n.hedef) == kuresel_ad:
                    yazar = True
                    return
            elif isinstance(n, IslevCagrisiDugumu):
                if isinstance(n.hedef, DegiskenDugumu):
                    c_ad = n.hedef.ad
                    c_norm = turkce_kucuk(c_ad)
                    if c_norm in DEGISIKLIK_YERLESIKLERI and n.argumanlar:
                        if self._ifade_koku(n.argumanlar[0]) == kuresel_ad:
                            yazar = True
                            return
                    f_sem = self.kuresel_kapsam.bul(c_ad)
                    if isinstance(f_sem, IslevSembolu) and getattr(f_sem, "parametre_degisir", None):
                        for idx, arg in enumerate(n.argumanlar):
                            if isinstance(arg, AdliArgumanDugumu):
                                p_es = hal_eki_parametre_esle(arg.ad, f_sem.parametreler)
                                arg_v = arg.deger
                            elif idx < len(f_sem.parametreler):
                                p_es = f_sem.parametreler[idx]
                                arg_v = arg
                            else:
                                p_es, arg_v = None, arg
                            if p_es and f_sem.parametre_degisir.get(p_es, False) and self._ifade_koku(arg_v) == kuresel_ad:
                                yazar = True
                                return
                    if kuresel_ad in self.gecisli_kuresel_yazma.get(c_ad, set()):
                        yazar = True
                        return
                elif isinstance(n.hedef, NitelikErisimDugumu):
                    m_ad = n.hedef.nitelik
                    m_norm = turkce_kucuk(m_ad)
                    if m_norm not in ("uzunluk", "al", "kopya", "anahtarlar", "değerler", "degerler", "boş_mu", "bos_mu"):
                        if self._ifade_koku(n.hedef.hedef) == kuresel_ad:
                            yazar = True
                            return
                    if kuresel_ad in self.gecisli_kuresel_yazma.get(m_ad, set()):
                        yazar = True
                        return
            for v in vars(n).values():
                if isinstance(v, Dugum):
                    _tara(v)
                elif isinstance(v, (list, tuple)):
                    for item in v:
                        if isinstance(item, Dugum):
                            _tara(item)
        for d in govde:
            _tara(d)
            if yazar:
                break
        return yazar

    def _kuresel_kapsam_olustur(self):
        k = Kapsam()
        for ad, bilgi in SISTEM_YERLESIKLERI.items():
            k.tanimla(ad, Sembol(ad, tur="yerleşik", sabit=False))
        for ad in ("doğru", "yanlış", "dogru", "yanlis", "boş", "bos", "bu", "kendisi"):
            k.tanimla(ad, Sembol(ad, tur="sabit", sabit=True))
        return k

    def _kuresel_cakisma_analizi(self, deyimler):
        """
        D3 Küresel çakışma kuralı:
        İşlevlerin ve metotların geçişli yazma kümesini çıkarır.
        Argüman, alıcı ve döngü kaynağı olarak küresel DBT denetlenir.
        """
        self.kuresel_dbt_adlari = set()
        for d in deyimler:
            if isinstance(d, DegiskenTanimDugumu):
                t_str = self.tur_metni(d.tur) if d.tur else None
                if not t_str and d.deger is not None:
                    t_str = getattr(d.deger, "statik_tur", None)
                if t_str and self.dbt_mi(t_str, self.kuresel_kapsam):
                    self.kuresel_dbt_adlari.add(d.ad)

        DEGISIKLIK_YERLESIKLERI = {
            "ekle", "çıkar", "cikar", "sil", "sıralan", "siralan",
            "terslen", "temizlen", "süzül", "suzul", "tekilleş", "tekilles"
        }

        def _kok(dugum):
            cur = dugum
            while cur is not None:
                if isinstance(cur, DegiskenDugumu):
                    return cur.ad
                elif isinstance(cur, (NitelikErisimDugumu, IndeksErisimDugumu)):
                    cur = cur.hedef
                else:
                    return None
            return None

        islev_listesi = []
        for d in deyimler:
            if isinstance(d, IslevTanimDugumu):
                if getattr(d, "tur_parametreleri", None):
                    continue
                islev_listesi.append((d.ad, d.govde, set(d.parametreler)))
            elif isinstance(d, KalipTanimDugumu):
                if getattr(d, "tur_parametreleri", None):
                    continue
                for m in d.metotlar:
                    p_set = set(m.parametreler) | {"bu", "kendisi"}
                    islev_listesi.append((f"{d.ad}.{m.ad}", m.govde, p_set))
                    islev_listesi.append((m.ad, m.govde, p_set))

        dogrudan_yazilanlar = {fn: set() for fn, _, _ in islev_listesi}
        cagrilan_islevler = {fn: set() for fn, _, _ in islev_listesi}

        for fn_ad, govde, param_adlari in islev_listesi:
            gorulen = set()
            yerel_adlar = set(param_adlari)

            def _yerel_topla(n):
                if n is None:
                    return
                if isinstance(n, DegiskenTanimDugumu):
                    yerel_adlar.add(n.ad)
                for v in vars(n).values():
                    if isinstance(v, Dugum):
                        _yerel_topla(v)
                    elif isinstance(v, (list, tuple)):
                        for item in v:
                            if isinstance(item, Dugum):
                                _yerel_topla(item)

            for deyim in govde:
                _yerel_topla(deyim)

            def _tara(n):
                if n is None or id(n) in gorulen:
                    return
                gorulen.add(id(n))

                if isinstance(n, AtamaDugumu):
                    kok = _kok(n.hedef)
                    if kok and kok in self.kuresel_dbt_adlari and kok not in yerel_adlar:
                        dogrudan_yazilanlar[fn_ad].add(kok)

                elif isinstance(n, IslevCagrisiDugumu):
                    if isinstance(n.hedef, DegiskenDugumu):
                        c_ad = n.hedef.ad
                        c_norm = turkce_kucuk(c_ad)
                        cagrilan_islevler[fn_ad].add(c_ad)
                        if c_norm in DEGISIKLIK_YERLESIKLERI and n.argumanlar:
                            kok = _kok(n.argumanlar[0])
                            if kok and kok in self.kuresel_dbt_adlari and kok not in yerel_adlar:
                                dogrudan_yazilanlar[fn_ad].add(kok)
                        f_sem = self.kuresel_kapsam.bul(c_ad)
                        if isinstance(f_sem, IslevSembolu) and getattr(f_sem, "parametre_degisir", None):
                            for idx, arg in enumerate(n.argumanlar):
                                if isinstance(arg, AdliArgumanDugumu):
                                    p_es = hal_eki_parametre_esle(arg.ad, f_sem.parametreler)
                                    arg_v = arg.deger
                                elif idx < len(f_sem.parametreler):
                                    p_es = f_sem.parametreler[idx]
                                    arg_v = arg
                                else:
                                    p_es, arg_v = None, arg
                                if p_es and f_sem.parametre_degisir.get(p_es, False):
                                    kok = _kok(arg_v)
                                    if kok and kok in self.kuresel_dbt_adlari and kok not in yerel_adlar:
                                        dogrudan_yazilanlar[fn_ad].add(kok)
                    elif isinstance(n.hedef, NitelikErisimDugumu):
                        m_ad = n.hedef.nitelik
                        m_norm = turkce_kucuk(m_ad)
                        cagrilan_islevler[fn_ad].add(m_ad)
                        if m_norm not in ("uzunluk", "al", "kopya", "anahtarlar", "değerler", "degerler", "boş_mu", "bos_mu"):
                            kok = _kok(n.hedef.hedef)
                            if kok and kok in self.kuresel_dbt_adlari and kok not in yerel_adlar:
                                dogrudan_yazilanlar[fn_ad].add(kok)

                for v in vars(n).values():
                    if isinstance(v, Dugum):
                        _tara(v)
                    elif isinstance(v, (list, tuple)):
                        for item in v:
                            if isinstance(item, Dugum):
                                _tara(item)

            for deyim in govde:
                _tara(deyim)

        gecisli = {fn: set(y) for fn, y in dogrudan_yazilanlar.items()}
        degisti = True
        while degisti:
            degisti = False
            for fn, cagrilar in cagrilan_islevler.items():
                for c in cagrilar:
                    hedef_yaz = gecisli.get(c, set())
                    if not hedef_yaz.issubset(gecisli[fn]):
                        gecisli[fn] |= hedef_yaz
                        degisti = True

        self.gecisli_kuresel_yazma = gecisli

    def denetle(self, ast):
        if isinstance(ast, ProgramDugumu):
            # 1. Aşama: Üst-düzey modülleri önce yükle (tür bildirimlerinde m.Kalıp çözülebilsin)
            for d in ast.deyimler:
                if isinstance(d, KullanDugumu):
                    self._modul_yukle_ve_denetle(d, self.kuresel_kapsam)
            # 2. Aşama: İşlev ve kalıp ön tanımları
            self._on_tanim_asamasinda = True
            try:
                self._on_tanimlari_topla(ast.deyimler, self.kuresel_kapsam)
            finally:
                self._on_tanim_asamasinda = False
            self._bekleyen_monomorf_kaliplari_denetle()
            self._kuresel_cakisma_analizi(ast.deyimler)
            self._blok_ziyaret(ast.deyimler, self.kuresel_kapsam)
            self._bekleyen_monomorf_kaliplari_denetle()
            ast.yuklenen_moduller = list(self._modul_durumu["topolojik"])
            ast.modul_baglantilari = dict(self._modul_baglantilari)
            ast.tum_kaliplar = dict(self._modul_durumu["kaliplar"])
            ast.monomorf_kaliplar = [
                (self._modul_durumu["monomorf_kaliplar"][k][0], self._modul_durumu["monomorf_kaliplar"][k][2])
                for k in self._modul_durumu["monomorf_kalip_sirasi"]
            ]
            ast.monomorf_islevler = [
                (self._modul_durumu["monomorf_islevler"][k][0], self._modul_durumu["monomorf_islevler"][k][2])
                for k in self._modul_durumu["monomorf_islev_sirasi"]
            ]
        else:
            self._ziyaret(ast, self.kuresel_kapsam)
        if not self.hatalar:
            self._tamlik_denetle(ast)
        return self.hatalar, self.notlar

    def _tamlik_denetle(self, ast):
        IFADE_DUSENLER = {
            "SayiDugumu", "MetinDugumu", "BicimliMetinDugumu", "MantikDugumu", "BosDugumu",
            "ListeDugumu", "YoksaDugumu", "OlmazsaDugumu", "KosulIfadesiDugumu", "SozlukDugumu", "IcindeDugumu",
            "DegiskenDugumu", "TekTerimliIslemDugumu", "IkiTerimliIslemDugumu", "IslevCagrisiDugumu",
            "DilimDugumu", "IndeksErisimDugumu", "NitelikErisimDugumu"
        }
        gorulen = set()

        def _gez(n):
            if n is None or id(n) in gorulen:
                return
            gorulen.add(id(n))
            if isinstance(n, (KalipTanimDugumu, IslevTanimDugumu)) and getattr(n, "tur_parametreleri", None):
                return
            if isinstance(n, Dugum):
                cn = type(n).__name__
                if cn in IFADE_DUSENLER:
                    t = getattr(n, "statik_tur", None)
                    if t is None or t == "herhangi":
                        self.hata_ekle(
                            "Sistem kipinde bu ifadenin türü belirlenemedi.",
                            satir=n.satir, sutun=n.sutun
                        )
                for k_f, v in vars(n).items():
                    if k_f in ("modul", "modul_uye", "modul_cagrisi", "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar"):
                        continue
                    _gez(v)
            elif isinstance(n, (list, tuple)):
                for item in n:
                    _gez(item)
            elif isinstance(n, dict):
                for v in n.values():
                    _gez(v)

        _gez(ast)
        for mk_d, _mod in (getattr(ast, "monomorf_kaliplar", None) or []):
            _gez(mk_d)
        for mi_d, _mod in (getattr(ast, "monomorf_islevler", None) or []):
            _gez(mi_d)

    def _on_tanimlari_topla(self, deyimler, kapsam):
        tanimli_en_ust = {}
        for d in deyimler:
            if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, DegiskenTanimDugumu)):
                ad = d.ad
                su_an_tur = "işlev" if isinstance(d, IslevTanimDugumu) else ("kalıp" if isinstance(d, KalipTanimDugumu) else "değişken")
                if ad in tanimli_en_ust:
                    eski_tur, eski_dugum = tanimli_en_ust[ad]
                    if "işlev" in (eski_tur, su_an_tur) or "kalıp" in (eski_tur, su_an_tur):
                        self.hata_ekle(
                            f"'{ad}' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır.",
                            satir=d.satir, sutun=d.sutun
                        )
                else:
                    tanimli_en_ust[ad] = (su_an_tur, d)

        # Önce kalıpları (somut ve genel şablonları) kaydet ki işlev/kalıp alan türleri ileri referansları çözebilsin
        for d in deyimler:
            if isinstance(d, KalipTanimDugumu):
                tur_paramlar = getattr(d, "tur_parametreleri", None) or []
                if tur_paramlar:
                    gorulen_tp = set()
                    for tp in tur_paramlar:
                        if tp in gorulen_tp:
                            self.hata_ekle(
                                f"'{d.ad}' genel kalıbında '{tp}' tür parametresi birden fazla tanımlanmış.",
                                satir=d.satir, sutun=d.sutun
                            )
                        gorulen_tp.add(tp)
                    genel_sem = GenelKalipSembolu(
                        ad=d.ad,
                        dugum=d,
                        tur_parametreleri=tur_paramlar,
                        tanim_kapsami=kapsam,
                        tanim_denetleyici=self,
                        modul_kimlik=self._modul_kimlik,
                        acik=bool(getattr(d, "acik", False)),
                    )
                    kapsam.tanimla(d.ad, genel_sem)
                    continue

                kanonik_kalip_ad = f"{self._modul_kimlik}.{d.ad}" if self._modul_kimlik else d.ad
                kalip_sembolu = KalipSembolu(
                    kanonik_kalip_ad,
                    alanlar=d.alanlar,
                    metotlar=d.metotlar,
                    satir=d.satir,
                    sutun=d.sutun,
                    sikisik=getattr(d, "sikisik", False),
                    orijinal_ad=d.ad,
                    modul_kimlik=self._modul_kimlik,
                )
                d.kanonik_ad = kanonik_kalip_ad
                # Metotlarda açıkça yazılan ilk 'bu' ya da 'kendisi' parametresi örtük kalıp türündedir (Madde 8)
                for m in d.metotlar:
                    if m.parametreler and m.parametreler[0] in ("bu", "kendisi"):
                        if m.parametreler[0] not in m.parametre_turleri or m.parametre_turleri[m.parametreler[0]] is None:
                            m.parametre_turleri[m.parametreler[0]] = TemelTurDugumu(d.ad, satir=m.satir, sutun=m.sutun)
                kapsam.tanimla(d.ad, kalip_sembolu)
                self._modul_durumu["kaliplar"][kanonik_kalip_ad] = kalip_sembolu

        # Somut kalıp alanlarının çözülmüş türlerini doldur
        for d in deyimler:
            if isinstance(d, KalipTanimDugumu) and not getattr(d, "tur_parametreleri", None):
                k_sem = kapsam.bul(d.ad)
                if isinstance(k_sem, KalipSembolu):
                    for alan in d.alanlar:
                        a_ad = getattr(alan, "ad", None) or (alan.hedef.ad if hasattr(alan, "hedef") and hasattr(alan.hedef, "ad") else None)
                        a_tur_d = getattr(alan, "tur", None)
                        if a_ad and a_tur_d is not None:
                            cozulmus = self._tur_coz(self.tur_metni(a_tur_d), kapsam, dugum=alan, hata_ver=False)
                            k_sem.cozulmus_alan_turleri[a_ad] = cozulmus
                            alan.statik_tur = cozulmus

        for d in deyimler:
            if isinstance(d, IslevTanimDugumu):
                tur_paramlar = getattr(d, "tur_parametreleri", None) or []
                if tur_paramlar:
                    gorulen_tp = set()
                    for tp in tur_paramlar:
                        if tp in gorulen_tp:
                            self.hata_ekle(
                                f"'{d.ad}' genel işlevinde '{tp}' tür parametresi birden fazla tanımlanmış.",
                                satir=d.satir, sutun=d.sutun
                            )
                        gorulen_tp.add(tp)
                    genel_f_sem = GenelIslevSembolu(
                        ad=d.ad,
                        dugum=d,
                        tur_parametreleri=tur_paramlar,
                        tanim_kapsami=kapsam,
                        tanim_denetleyici=self,
                        modul_kimlik=self._modul_kimlik,
                        acik=bool(getattr(d, "acik", False)),
                    )
                    kapsam.tanimla(d.ad, genel_f_sem)
                    continue

                p_turleri = {}
                for p_adi in d.parametreler:
                    if p_adi in d.parametre_turleri and d.parametre_turleri[p_adi] is not None:
                        tur_metni = self.tur_metni(d.parametre_turleri[p_adi])
                        kanonik = self._tur_coz(tur_metni, kapsam, dugum=d, hata_ver=False)
                        p_turleri[p_adi] = kanonik
                    else:
                        p_turleri[p_adi] = None

                donus_kanonik = self._tur_coz(self.tur_metni(d.donus_turu), kapsam, dugum=d, hata_ver=False) if d.donus_turu else None
                d.cozulmus_param_turleri = dict(p_turleri)
                d.cozulmus_donus_turu = donus_kanonik

                islev_sembolu = IslevSembolu(
                    ad=d.ad,
                    parametreler=d.parametreler,
                    govde=d.govde,
                    varsayilanlar=d.varsayilanlar,
                    donus_turu=donus_kanonik,
                    parametre_turleri=p_turleri,
                    satir=d.satir,
                    sutun=d.sutun,
                    parametre_degisir=getattr(d, "parametre_degisir", {})
                )
                kapsam.tanimla(d.ad, islev_sembolu)

        kaliplar_dict = dict(self._modul_durumu["kaliplar"])
        for ad, sem in kapsam.semboller.items():
            if isinstance(sem, KalipSembolu):
                kaliplar_dict[sem.ad] = sem
                kaliplar_dict[ad] = sem
        islevler_dict = {ad: sem for ad, sem in kapsam.semboller.items() if isinstance(sem, IslevSembolu)}
        if kaliplar_dict:
            tum_kaliplar_degistiren_metotlari_analiz_et(kaliplar_dict, islevler_dict=islevler_dict)

    def _islev_deger_donduruyor_mu(self, govde):
        if not govde:
            return False
        deyimler = govde if isinstance(govde, list) else [govde]
        for d in deyimler:
            if isinstance(d, DondurDugumu) and d.deger is not None:
                return True
            if isinstance(d, HataDondurDugumu):
                return True
            if isinstance(d, EgerDugumu):
                if self._islev_deger_donduruyor_mu(d.govde):
                    return True
                for _, dg in d.degilse_egerler:
                    if self._islev_deger_donduruyor_mu(dg):
                        return True
                if d.degilse_govde and self._islev_deger_donduruyor_mu(d.degilse_govde):
                    return True
            elif isinstance(d, (IkenDugumu, OlanaKadarDugumu, KezTekrarlaDugumu, SurekliTekrarlaDugumu, IcinDugumu, HerDugumu, SuresinceDugumu)):
                if self._islev_deger_donduruyor_mu(d.govde):
                    return True
            elif isinstance(d, SecimDugumu):
                for _, dg in d.durumlar:
                    if self._islev_deger_donduruyor_mu(dg):
                        return True
                if d.varsayilan and self._islev_deger_donduruyor_mu(d.varsayilan):
                    return True
        return False

    def _ziyaret(self, d, kapsam):
        if d is None:
            return
        tur_adi = type(d).__name__
        tur_kisa = tur_adi[:-6] if tur_adi.endswith("Dugumu") else tur_adi
        metot = getattr(self, f"_ziyaret_{tur_kisa}", None) or getattr(self, f"_ziyaret_{tur_adi}", None)
        if metot:
            metot(d, kapsam)
        else:
            # İfade düğümleri cikar_tur ile işlenir
            self.cikar_tur(d, kapsam)

    def cikar_tur(self, dugum, kapsam, beklenen_tur=None, deger_olarak=True):
        if dugum is None:
            return "yok"

        tur = self._cikar_tur_ham(dugum, kapsam, beklenen_tur, deger_olarak)
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and tur != beklenen_norm and ortuk_donusur_mu(tur, beklenen_norm):
            dugum.ortuk_donusum = beklenen_norm
        return tur

    def _cikar_tur_ham(self, dugum, kapsam, beklenen_tur=None, deger_olarak=True):
        if isinstance(dugum, SayiDugumu):
            return self._tur_Sayi(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, MetinDugumu):
            return self._tur_Metin(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, MantikDugumu):
            return self._tur_Mantik(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, BosDugumu):
            return self._tur_Bos(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, DegiskenDugumu):
            return self._tur_Degisken(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, TekTerimliIslemDugumu):
            return self._tur_TekTerimli(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, IkiTerimliIslemDugumu):
            return self._tur_IkiTerimli(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, YoksaDugumu):
            return self._tur_Yoksa(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, OlmazsaDugumu):
            return self._tur_Olmazsa(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, KosulIfadesiDugumu):
            return self._tur_KosulIfadesi(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, BicimliMetinDugumu):
            return self._tur_BicimliMetin(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, ListeDugumu):
            return self._tur_Liste(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, KumeDugumu):
            self._ziyaret_Kume(dugum, kapsam)
            return "hata"
        if isinstance(dugum, IcindeDugumu):
            return self._tur_Icinde(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, KisaIslevDugumu):
            return self._tur_KisaIslev(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, ListeUreticiDugumu):
            return self._tur_ListeUretici(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, SozlukUreticiDugumu):
            return self._tur_SozlukUretici(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, SozlukDugumu):
            return self._tur_Sozluk(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, IslevCagrisiDugumu):
            return self._tur_IslevCagrisi(dugum, kapsam, beklenen_tur, deger_olarak)
        if isinstance(dugum, EngelliCagriDugumu):
            return self._tur_EngelliCagri(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, AkisCagriDugumu):
            return self._tur_AkisCagri(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, ZincirCagriDugumu):
            return self._tur_ZincirCagri(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, SecimIfadesiDugumu):
            return self._tur_SecimIfadesi(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, IndeksErisimDugumu):
            return self._tur_IndeksErisim(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, DilimDugumu):
            return self._tur_Dilim(dugum, kapsam, beklenen_tur)
        if isinstance(dugum, NitelikErisimDugumu):
            return self._tur_NitelikErisim(dugum, kapsam, beklenen_tur)

        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _tur_Sayi(self, dugum, kapsam, beklenen_tur):
        s_val = str(dugum.deger)
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if isinstance(dugum.deger, Decimal) or "." in s_val or "e" in s_val.lower():
            tur = "gerçek32" if beklenen_norm == "gerçek32" else "gerçek64"
            dugum.statik_tur = tur
            return tur
        else:
            val = int(dugum.deger)
            if beklenen_norm:
                if beklenen_norm in SISTEM_GERCEK_TURLERI:
                    tur = beklenen_norm
                    dugum.statik_tur = tur
                    return tur
                elif beklenen_norm in SISTEM_TAMSAYI_TURLERI:
                    min_v, max_v = SABIT_GENISLIK_ARALIKLARI[beklenen_norm]
                    if val < min_v or val > max_v:
                        self.hata_ekle(
                            f"{val}, '{beklenen_tur}' aralığına ({min_v} .. {max_v}) sığmaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    tur = beklenen_norm
                    dugum.statik_tur = tur
                    return tur
                elif beklenen_norm.startswith("belki "):
                    alt = beklenen_norm[6:].strip()
                    return self._tur_Sayi(dugum, kapsam, beklenen_tur=alt)
                elif sonuc_turlerini_ayir(beklenen_norm) is not None:
                    alt_t, _ = sonuc_turlerini_ayir(beklenen_norm)
                    return self._tur_Sayi(dugum, kapsam, beklenen_tur=alt_t)

            tur = "tam64"
            min_v, max_v = SABIT_GENISLIK_ARALIKLARI["tam64"]
            if val < min_v or val > max_v:
                self.hata_ekle(
                    f"{val}, 'tam64' aralığına ({min_v} .. {max_v}) sığmaz.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            dugum.statik_tur = tur
            return tur

    def _tur_Metin(self, dugum, kapsam, beklenen_tur):
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
            beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
        if len(dugum.deger) == 1 and beklenen_norm == "karakter":
            dugum.statik_tur = "karakter"
            dugum.ortuk_donusum = "karakter"
            return "karakter"
        dugum.statik_tur = "metin"
        return "metin"

    def _tur_Mantik(self, dugum, kapsam, beklenen_tur):
        dugum.statik_tur = "mantık"
        return "mantık"

    def _tur_Bos(self, dugum, kapsam, beklenen_tur):
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
            beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
        if beklenen_norm and beklenen_norm.startswith("belki "):
            dugum.statik_tur = beklenen_norm
            return beklenen_norm
        dugum.statik_tur = "boş"
        self.hata_ekle(
            "boş değeri yalnızca 'belki TÜR' türüne verilebilir.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Değerin boş olabilmesini istiyorsan türü 'belki ...' olarak bildirmelisin."
        )
        return "boş"

    def _tur_Degisken(self, dugum, kapsam, beklenen_tur):
        ad = dugum.ad
        sembol = kapsam.bul(ad)
        if sembol is None:
            self.hata_ekle(
                f"'{ad}' adında bir değişken ya da işlev tanımlanmamış.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu=en_yakin_oner(ad, kapsam.tum_gorunur_adlar())
            )
            dugum.statik_tur = "hata"
            return "hata"

        if isinstance(sembol, (IslevSembolu, GenelIslevSembolu)):
            self.hata_ekle(
                "Sistem kipinde işlevi değer olarak geçirme henüz desteklenmiyor.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            dugum.statik_tur = "hata"
            return "hata"

        if isinstance(sembol, GenelKalipSembolu):
            self.hata_ekle(
                f"'{ad}' genel bir kalıptır; doğrudan değer olarak kullanılamaz.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            dugum.statik_tur = "hata"
            return "hata"

        if isinstance(sembol, ModulSembolu):
            dugum.statik_tur = sembol.tur
            return sembol.tur

        tur = sembol.tur
        dugum.statik_tur = tur
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and tur != beklenen_norm and ortuk_donusur_mu(tur, beklenen_norm):
            dugum.ortuk_donusum = beklenen_norm
        return tur

    def _tur_TekTerimli(self, dugum, kapsam, beklenen_tur):
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and beklenen_norm.startswith("belki "):
            beklenen_norm = beklenen_norm[6:].strip()
        elif beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
            beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
        if dugum.islec == "-":
            if isinstance(dugum.ifade, SayiDugumu):
                s_val = str(dugum.ifade.deger)
                if isinstance(dugum.ifade.deger, Decimal) or "." in s_val or "e" in s_val.lower():
                    tur = "gerçek32" if beklenen_norm == "gerçek32" else "gerçek64"
                    dugum.statik_tur = tur
                    dugum.ifade.statik_tur = tur
                    return tur
                else:
                    val = -int(dugum.ifade.deger)
                    if beklenen_norm:
                        if beklenen_norm in SISTEM_GERCEK_TURLERI:
                            tur = beklenen_norm
                        elif beklenen_norm in SISTEM_TAMSAYI_TURLERI:
                            min_v, max_v = SABIT_GENISLIK_ARALIKLARI[beklenen_norm]
                            if val < min_v or val > max_v:
                                self.hata_ekle(
                                    f"{val}, '{beklenen_tur}' aralığına ({min_v} .. {max_v}) sığmaz.",
                                    satir=dugum.satir, sutun=dugum.sutun
                                )
                            tur = beklenen_norm
                        else:
                            tur = "tam64"
                    else:
                        tur = "tam64"
                        min_v, max_v = SABIT_GENISLIK_ARALIKLARI["tam64"]
                        if val < min_v or val > max_v:
                            self.hata_ekle(
                                f"{val}, 'tam64' aralığına ({min_v} .. {max_v}) sığmaz.",
                                satir=dugum.satir, sutun=dugum.sutun
                            )
                    dugum.statik_tur = tur
                    dugum.ifade.statik_tur = tur
                    return tur
            else:
                ic_tur = self.cikar_tur(dugum.ifade, kapsam, beklenen_tur=beklenen_tur)
                if ic_tur not in SISTEM_SAYI_TURLERI:
                    self.hata_ekle(
                        f"Tekli '-' işleci yalnızca sayı türlerinde kullanılabilir; '{ic_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                elif ic_tur.startswith("doğal") or ic_tur in ("bayt", "boyut"):
                    self.hata_ekle(
                        f"'{ic_tur}' türünde tekli eksi (-) kullanılamaz; doğal sayılar negatif olamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                dugum.statik_tur = ic_tur
                return ic_tur
        elif dugum.islec == "+":
            ic_tur = self.cikar_tur(dugum.ifade, kapsam, beklenen_tur=beklenen_tur)
            if ic_tur not in SISTEM_SAYI_TURLERI:
                self.hata_ekle(
                    f"Tekli '+' işleci yalnızca sayı türlerinde kullanılabilir; '{ic_tur}' verildi.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            dugum.statik_tur = ic_tur
            return ic_tur
        elif dugum.islec in ("değil", "!"):
            ic_tur = self.cikar_tur(dugum.ifade, kapsam, beklenen_tur="mantık")
            if ic_tur != "mantık":
                self.hata_ekle(
                    f"Sistem kipinde koşul 'mantık' türünde olmalı; '{ic_tur}' verdin.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="x != 0 yaz."
                )
            dugum.statik_tur = "mantık"
            return "mantık"
        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _tur_IkiTerimli(self, dugum, kapsam, beklenen_tur):
        op = dugum.islec
        sabit_sonuc = sabit_deger_hesapla(dugum)
        if sabit_sonuc == "SIFIR_BOLME":
            self.hata_ekle(
                "Sıfıra bölme hatası: bölen sıfır olamaz.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="Bölenin sıfırdan farklı bir değer olduğundan emin ol."
            )
        elif sabit_sonuc == "NEGATIF_US":
            self.hata_ekle(
                "Tam sayı tabanında negatif üs kullanılamaz.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="Gerçek sayı bölmesi veya pozitif üs kullan."
            )
        elif op in ("/", "//", "%"):
            # R10: Bölen değişmez 0 ise, bölünen sabit olmasa da hata ver (Madde 13)
            s2 = sabit_deger_hesapla(dugum.sag)
            if isinstance(s2, tuple) and s2[0] == 0:
                self.hata_ekle(
                    "Sıfıra bölme hatası: bölen sıfır olamaz.",
                    satir=dugum.sag.satir, sutun=dugum.sag.sutun,
                    ipucu="Bölenin sıfırdan farklı bir değer olduğundan emin ol."
                )

        if op in ("+", "-", "*", "//", "%"):
            beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
            if beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
                beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
            elif beklenen_norm and beklenen_norm.startswith("belki "):
                beklenen_norm = beklenen_norm[6:].strip()
            if beklenen_norm in SISTEM_SAYI_TURLERI:
                sol_tur = self.cikar_tur(dugum.sol, kapsam, beklenen_tur=beklenen_norm)
                sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur=beklenen_norm)
            else:
                sol_sabit = isinstance(dugum.sol, SayiDugumu)
                sag_sabit = isinstance(dugum.sag, SayiDugumu)
                if sol_sabit and not sag_sabit:
                    sag_tur = self.cikar_tur(dugum.sag, kapsam)
                    sol_tur = self.cikar_tur(dugum.sol, kapsam, beklenen_tur=sag_tur)
                elif sag_sabit and not sol_sabit:
                    sol_tur = self.cikar_tur(dugum.sol, kapsam)
                    sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur=sol_tur)
                else:
                    sol_tur = self.cikar_tur(dugum.sol, kapsam)
                    sag_tur = self.cikar_tur(dugum.sag, kapsam)

            if sol_tur.startswith("belki ") or sag_tur.startswith("belki "):
                b_tur = sol_tur if sol_tur.startswith("belki ") else sag_tur
                self.hata_ekle(
                    f"'{b_tur}' değeri doğrudan kullanılamaz; önce boşluğunu ele al: x boşsa 0.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu=f"'{b_tur}' değerini boşsa işleciyle aç: x boşsa 0"
                )
                dugum.statik_tur = "hata"
                return "hata"

            if op == "+":
                if sol_tur == "metin" and sag_tur == "metin":
                    dugum.statik_tur = "metin"
                    return "metin"
                elif sol_tur == "metin" or sag_tur == "metin":
                    self.hata_ekle(
                        "Metin ile sayı doğrudan toplanamaz.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu="metin(x) kullan."
                    )
                    dugum.statik_tur = "metin"
                    return "metin"

            ortak, d1, d2 = ortak_aritmetik_turu(sol_tur, sag_tur)
            if ortak is None:
                self.hata_ekle(
                    f"'{sol_tur}' ile '{sag_tur}' türleri doğrudan birlikte kullanılamaz; ikisi de ötekinin bütün değerlerini tutamaz.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="Birini açıkça dönüştür: tam64(a) + tam64(b)"
                )
                dugum.statik_tur = "hata"
                return "hata"

            if d1:
                dugum.sol.ortuk_donusum = d1
            if d2:
                dugum.sag.ortuk_donusum = d2

            if isinstance(sabit_sonuc, tuple) and not sabit_sonuc[1] and ortak in SISTEM_TAMSAYI_TURLERI:
                val = sabit_sonuc[0]
                min_v, max_v = SABIT_GENISLIK_ARALIKLARI[ortak]
                if val < min_v or val > max_v:
                    self.hata_ekle(
                        f"{val}, '{ortak}' aralığına ({min_v} .. {max_v}) sığmaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )

            dugum.statik_tur = ortak
            return ortak

        elif op == "/":
            sol_tur = self.cikar_tur(dugum.sol, kapsam)
            sag_tur = self.cikar_tur(dugum.sag, kapsam)

            if sol_tur == "gerçek32" and sag_tur == "gerçek32":
                sonuc_tur = "gerçek32"
            else:
                sonuc_tur = "gerçek64"
                if sol_tur != "gerçek64":
                    dugum.sol.ortuk_donusum = "gerçek64"
                if sag_tur != "gerçek64":
                    dugum.sag.ortuk_donusum = "gerçek64"

            dugum.statik_tur = sonuc_tur
            return sonuc_tur

        elif op == "**":
            sol_tur = self.cikar_tur(dugum.sol, kapsam, beklenen_tur=beklenen_tur)
            sag_tur = self.cikar_tur(dugum.sag, kapsam)

            if sol_tur in SISTEM_TAMSAYI_TURLERI:
                if sag_tur not in SISTEM_TAMSAYI_TURLERI and sag_tur not in SISTEM_GERCEK_TURLERI:
                    self.hata_ekle(
                        f"Üs tam türünde olmalıdır; '{sag_tur}' verildi.",
                        satir=dugum.sag.satir, sutun=dugum.sag.sutun
                    )
                s2 = sabit_deger_hesapla(dugum.sag)
                if isinstance(s2, tuple) and s2[0] < 0:
                    self.hata_ekle(
                        "Tam sayı tabanında negatif üs kullanılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu="Gerçek sayı bölmesi veya pozitif üs kullan."
                    )
                if sag_tur in SISTEM_GERCEK_TURLERI:
                    sonuc_tur = "gerçek32" if sag_tur == "gerçek32" else "gerçek64"
                else:
                    sonuc_tur = sol_tur

                if isinstance(sabit_sonuc, tuple) and not sabit_sonuc[1] and sonuc_tur in SISTEM_TAMSAYI_TURLERI:
                    val = sabit_sonuc[0]
                    min_v, max_v = SABIT_GENISLIK_ARALIKLARI[sonuc_tur]
                    if val < min_v or val > max_v:
                        self.hata_ekle(
                            f"{val}, '{sonuc_tur}' aralığına ({min_v} .. {max_v}) sığmaz.",
                            satir=dugum.satir, sutun=dugum.satir
                        )

                dugum.statik_tur = sonuc_tur
                return sonuc_tur
            elif sol_tur in SISTEM_GERCEK_TURLERI or sag_tur in SISTEM_GERCEK_TURLERI:
                sonuc_tur = "gerçek32" if sol_tur == "gerçek32" and sag_tur == "gerçek32" else "gerçek64"
                dugum.statik_tur = sonuc_tur
                return sonuc_tur
            else:
                self.hata_ekle(
                    "Üs alma işlemi yalnızca sayı türleri ile yapılabilir.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
                dugum.statik_tur = "hata"
                return "hata"

        elif op in ("==", "!=", "<", "<=", ">", ">="):
            if getattr(dugum, "zincirli", False):
                self.hata_ekle(
                    "Sistem kipinde zincirli karşılaştırma desteklenmiyor.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="Karşılaştırmaları 've' ile bağla: a < b ve b < c"
                )
                dugum.statik_tur = "mantık"
                return "mantık"
            # BosDugumu kontrolü: belki T ile boş karşılaştırması (Madde 3)
            if isinstance(dugum.sag, BosDugumu):
                sol_tur = self.cikar_tur(dugum.sol, kapsam)
                if sol_tur.startswith("belki "):
                    self.cikar_tur(dugum.sag, kapsam, beklenen_tur=sol_tur)
                    dugum.statik_tur = "mantık"
                    return "mantık"
            elif isinstance(dugum.sol, BosDugumu):
                sag_tur = self.cikar_tur(dugum.sag, kapsam)
                if sag_tur.startswith("belki "):
                    self.cikar_tur(dugum.sol, kapsam, beklenen_tur=sag_tur)
                    dugum.statik_tur = "mantık"
                    return "mantık"

            # Değişmez uyarlaması (Sayılar ve karakter değişmezleri) (Madde 9)
            sol_sabit = isinstance(dugum.sol, SayiDugumu) or (isinstance(dugum.sol, MetinDugumu) and len(dugum.sol.deger) == 1)
            sag_sabit = isinstance(dugum.sag, SayiDugumu) or (isinstance(dugum.sag, MetinDugumu) and len(dugum.sag.deger) == 1)
            if sol_sabit and not sag_sabit:
                sag_tur = self.cikar_tur(dugum.sag, kapsam)
                sol_tur = self.cikar_tur(dugum.sol, kapsam, beklenen_tur=sag_tur)
            elif sag_sabit and not sol_sabit:
                sol_tur = self.cikar_tur(dugum.sol, kapsam)
                sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur=sol_tur)
            else:
                sol_tur = self.cikar_tur(dugum.sol, kapsam)
                sag_tur = self.cikar_tur(dugum.sag, kapsam)

            if (sol_tur.startswith("belki ") and sag_tur == "boş") or (sag_tur.startswith("belki ") and sol_tur == "boş"):
                dugum.statik_tur = "mantık"
                return "mantık"

            if op in ("==", "!="):
                if sol_tur.endswith(" dizisi") or sol_tur.startswith("kesit ") or re.match(r"^\d+\s+", sol_tur):
                    self.hata_ekle(
                        "Sistem kipinde dizi veya kalıp karşılaştırması henüz desteklenmiyor.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "mantık"
                    return "mantık"
                if sol_tur in SISTEM_GERCEK_TURLERI or sag_tur in SISTEM_GERCEK_TURLERI:
                    self.not_ekle(
                        "Gerçek sayıları == ile karşılaştırmak yanıltıcı olabilir (0.1 + 0.2 == 0.3 yanlış çıkar).",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu="yakın_mı(a, b) kullan.",
                        seviye="uyarı"
                    )

            if (sol_tur in SISTEM_TAMSAYI_TURLERI or sol_tur in SISTEM_GERCEK_TURLERI) and \
               (sag_tur in SISTEM_TAMSAYI_TURLERI or sag_tur in SISTEM_GERCEK_TURLERI):
                ortak, d1, d2 = ortak_aritmetik_turu(sol_tur, sag_tur)
                if ortak is None:
                    self.hata_ekle(
                        f"'{sol_tur}' ile '{sag_tur}' türleri doğrudan karşılaştırılamaz; ikisi de ötekinin bütün değerlerini tutamaz.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu="Birini açıkça dönüştür: tam64(a) == tam64(b)"
                    )
                else:
                    if d1: dugum.sol.ortuk_donusum = d1
                    if d2: dugum.sag.ortuk_donusum = d2
            elif sol_tur == sag_tur:
                pass
            else:
                self.hata_ekle(
                    f"'{sol_tur}' ile '{sag_tur}' türleri birbiriyle karşılaştırılamaz.",
                    satir=dugum.satir, sutun=dugum.sutun
                )

            dugum.statik_tur = "mantık"
            return "mantık"

        elif op in ("ve", "veya"):
            sol_tur = self.cikar_tur(dugum.sol, kapsam, beklenen_tur="mantık")
            sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur="mantık")
            if sol_tur != "mantık":
                self.hata_ekle(
                    f"Sistem kipinde koşul 'mantık' türünde olmalı; '{sol_tur}' verdin.",
                    satir=dugum.sol.satir, sutun=dugum.sol.sutun,
                    ipucu="x != 0 yaz."
                )
            if sag_tur != "mantık":
                self.hata_ekle(
                    f"Sistem kipinde koşul 'mantık' türünde olmalı; '{sag_tur}' verdin.",
                    satir=dugum.sag.satir, sutun=dugum.sag.sutun,
                    ipucu="x != 0 yaz."
                )
            dugum.statik_tur = "mantık"
            return "mantık"

        elif op == "boşsa":
            return self._tur_Yoksa(dugum, kapsam, beklenen_tur)

        elif op in ("->", "|>"):
            self.hata_ekle(
                "Sistem kipinde boru hattı (->) henüz desteklenmiyor.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            dugum.statik_tur = "hata"
            return "hata"

        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _tur_Yoksa(self, dugum, kapsam, beklenen_tur):
        sol_tur = self.cikar_tur(dugum.sol, kapsam)
        if not sol_tur.startswith("belki "):
            self.hata_ekle(
                f"'boşsa' işlecinin sol tarafı 'belki T' türünde olmalıdır; '{sol_tur}' verdin.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            alt_tur = sol_tur
        else:
            alt_tur = sol_tur[6:].strip()

        sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur=alt_tur)
        if not ortuk_donusur_mu(sag_tur, alt_tur):
            self.hata_ekle(
                f"'boşsa' varsayılan değeri '{alt_tur}' türünde olmalı; '{sag_tur}' verdin.",
                satir=dugum.sag.satir, sutun=dugum.sag.sutun
            )

        dugum.statik_tur = alt_tur
        return alt_tur

    def _tur_Olmazsa(self, dugum, kapsam, beklenen_tur):
        sol_tur = self.cikar_tur(dugum.sol, kapsam)
        if sol_tur.startswith("belki "):
            self.hata_ekle(
                f"'olmazsa' işlecinin sol tarafı 'Sonuç[T, H]' türünde olmalıdır; '{sol_tur}' verdin.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="Yokluk için 'boşsa' kullan, 'olmazsa' yalnızca 'Sonuç[T, H]' içindir."
            )
            if dugum.sag is not None and not isinstance(dugum.sag, HataDondurDugumu):
                if dugum.kip == "yakala":
                    yk = Kapsam(parent=kapsam)
                    yk.tanimla(dugum.hata_adi, Sembol(dugum.hata_adi, tur="hata", sabit=True, rol="yerel"))
                    self.cikar_tur(dugum.sag, yk)
                else:
                    self.cikar_tur(dugum.sag, kapsam)
            dugum.statik_tur = "hata"
            return "hata"

        parcalar = sonuc_turlerini_ayir(sol_tur)
        if parcalar is None:
            self.hata_ekle(
                f"'olmazsa' işlecinin sol tarafı 'Sonuç[T, H]' türünde olmalıdır; '{sol_tur}' verdin.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="'olmazsa' yalnızca 'Sonuç[T, H]' döndüren ifadelerle kullanılabilir."
            )
            if dugum.sag is not None and not isinstance(dugum.sag, HataDondurDugumu):
                if dugum.kip == "yakala":
                    yk = Kapsam(parent=kapsam)
                    yk.tanimla(dugum.hata_adi, Sembol(dugum.hata_adi, tur="hata", sabit=True, rol="yerel"))
                    self.cikar_tur(dugum.sag, yk)
                else:
                    self.cikar_tur(dugum.sag, kapsam)
            dugum.statik_tur = "hata"
            return "hata"

        t_tur, h_tur = parcalar
        dugum.sol_sonuc_turu = sol_tur

        if dugum.kip == "varsayilan":
            sag_tur = self.cikar_tur(dugum.sag, kapsam, beklenen_tur=t_tur)
            if not ortuk_donusur_mu(sag_tur, t_tur):
                self.hata_ekle(
                    f"'olmazsa' varsayılan değeri '{t_tur}' türünde olmalı; '{sag_tur}' verdin.",
                    satir=dugum.sag.satir, sutun=dugum.sag.sutun
                )
        elif dugum.kip == "dondur":
            islev = kapsam.en_yakin_islev()
            donus_turu = getattr(islev, "donus_turu", None) if islev else None
            ust_parcalar = sonuc_turlerini_ayir(donus_turu)
            if islev is None or ust_parcalar is None:
                self.hata_ekle(
                    "'olmazsa döndür' yalnızca dönüş türü 'Sonuç[T, H]' olan bir işlev içinde kullanılabilir.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="İşlev imzasını 'Sonuç[T, H] döndürür:' biçiminde tanımla veya 'olmazsa varsayılan' kullan."
                )
            else:
                _, h2_tur = ust_parcalar
                dugum.hedef_sonuc_turu = donus_turu
                if not ortuk_donusur_mu(h_tur, h2_tur):
                    self.hata_ekle(
                        f"'olmazsa döndür' hata türü '{h_tur}', üst işlevin hata türü '{h2_tur}' ile uyumsuz.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu="Hatayı dönüştürmek için 'olmazsa e => hata döndür ...' kullan."
                    )
                if kapsam.bolge_derinligi > 0:
                    self._bolge_kacis_denetle(dugum.sol, h_tur, kapsam, 0, dugum)
        elif dugum.kip == "yakala":
            yakala_kapsam = Kapsam(parent=kapsam)
            yakala_kapsam.tanimla(
                dugum.hata_adi,
                Sembol(dugum.hata_adi, tur=h_tur, sabit=True, satir=dugum.satir, sutun=dugum.sutun, rol="yerel")
            )
            dugum.hata_turu = h_tur
            if isinstance(dugum.sag, HataDondurDugumu):
                self._ziyaret_HataDondur(dugum.sag, yakala_kapsam)
                dugum.hedef_sonuc_turu = getattr(dugum.sag, "sonuc_turu", None)
            else:
                sag_tur = self.cikar_tur(dugum.sag, yakala_kapsam, beklenen_tur=t_tur)
                if not ortuk_donusur_mu(sag_tur, t_tur):
                    self.hata_ekle(
                        f"'olmazsa {dugum.hata_adi} => ...' ifadesi '{t_tur}' türünde olmalı; '{sag_tur}' verdin.",
                        satir=dugum.sag.satir, sutun=dugum.sag.sutun
                    )

        dugum.statik_tur = t_tur
        return t_tur

    def _tur_KosulIfadesi(self, dugum, kapsam, beklenen_tur):
        for kosul, _ in dugum.dallar:
            k_tur = self.cikar_tur(kosul, kapsam, beklenen_tur="mantık")
            if k_tur != "mantık":
                self.hata_ekle(
                    f"Sistem kipinde koşul 'mantık' türünde olmalı; '{k_tur}' verdin.",
                    satir=kosul.satir, sutun=kosul.sutun,
                    ipucu="x != 0 yaz."
                )

        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm:
            for _, deger in dugum.dallar:
                self.cikar_tur(deger, kapsam, beklenen_tur=beklenen_norm)
            if dugum.varsayilan:
                self.cikar_tur(dugum.varsayilan, kapsam, beklenen_tur=beklenen_norm)
            dugum.statik_tur = beklenen_norm
            return beklenen_norm
        else:
            tum_ifadeler = [deger for _, deger in dugum.dallar]
            if dugum.varsayilan:
                tum_ifadeler.append(dugum.varsayilan)

            if not tum_ifadeler:
                dugum.statik_tur = "yok"
                return "yok"

            ortak = self.cikar_tur(tum_ifadeler[0], kapsam)
            for ifa in tum_ifadeler[1:]:
                t = self.cikar_tur(ifa, kapsam, beklenen_tur=ortak)
                if t == ortak:
                    continue
                ort, _, _ = ortak_aritmetik_turu(ortak, t)
                if ort:
                    ortak = ort
                elif ortuk_donusur_mu(t, ortak):
                    pass
                elif ortuk_donusur_mu(ortak, t):
                    ortak = t
                else:
                    self.hata_ekle(
                        f"Koşul ifadesi dalları uyumsuz türlerde: '{ortak}' ve '{t}'.",
                        satir=ifa.satir, sutun=ifa.sutun
                    )

            dugum.statik_tur = ortak
            return ortak

    def _tur_BicimliMetin(self, dugum, kapsam, beklenen_tur):
        for p in dugum.parcalar:
            if isinstance(p, Dugum):
                self.cikar_tur(p, kapsam)
        dugum.statik_tur = "metin"
        return "metin"

    def _tur_Liste(self, dugum, kapsam, beklenen_tur):
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
            beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
        elif beklenen_norm and beklenen_norm.startswith("belki "):
            beklenen_norm = beklenen_norm[6:].strip()
        beklenen_el = None
        sabit_len = None

        if beklenen_norm:
            if beklenen_norm.endswith(" dizisi"):
                beklenen_el = beklenen_norm[:-7].strip()
            elif re.match(r"^\d+\s+", beklenen_norm):
                m = re.match(r"^(\d+)\s+(.+)$", beklenen_norm)
                sabit_len = int(m.group(1))
                beklenen_el = m.group(2).strip()
                if len(dugum.elemanlar) != sabit_len:
                    self.hata_ekle(
                        f"'{beklenen_tur}' türü {sabit_len} eleman bekliyor, ancak {len(dugum.elemanlar)} eleman verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )

        if not dugum.elemanlar:
            if beklenen_el is not None:
                tur = beklenen_norm
            else:
                self.hata_ekle(
                    "Türü belirlenemeyen boş dizi; tür bildirimi yapmalısın.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="değişken d: tam32 dizisi = []"
                )
                tur = "hata"
            dugum.statik_tur = tur
            return tur

        ilk_el_tur = self.cikar_tur(dugum.elemanlar[0], kapsam, beklenen_tur=beklenen_el)
        ortak_el = ilk_el_tur
        for el in dugum.elemanlar[1:]:
            e_tur = self.cikar_tur(el, kapsam, beklenen_tur=beklenen_el or ortak_el)
            if e_tur != ortak_el:
                ort, _, _ = ortak_aritmetik_turu(ortak_el, e_tur)
                if ort:
                    ortak_el = ort
                else:
                    self.hata_ekle(
                        f"Dizi elemanları uyumsuz türlerde: '{ortak_el}' ve '{e_tur}'.",
                        satir=el.satir, sutun=el.sutun
                    )

        if sabit_len is not None:
            tur = f"{sabit_len} {ortak_el}"
        else:
            tur = f"{ortak_el} dizisi"
        dugum.statik_tur = tur
        return tur

    def _tur_Icinde(self, dugum, kapsam, beklenen_tur):
        kol_tur = self.cikar_tur(dugum.koleksiyon, kapsam)
        sp_s = sozluk_turlerini_ayir(kol_tur)
        if sp_s is not None:
            k_tur = sp_s[0]
            el_tur = self.cikar_tur(dugum.eleman, kapsam, beklenen_tur=k_tur)
            if not ortuk_donusur_mu(el_tur, k_tur):
                self.hata_ekle(
                    f"Sözlük anahtarı '{k_tur}' türünde olmalı; '{el_tur}' verdin.",
                    satir=dugum.eleman.satir, sutun=dugum.eleman.sutun
                )
        else:
            self.cikar_tur(dugum.eleman, kapsam)
        dugum.statik_tur = "mantık"
        return "mantık"

    def _tur_KisaIslev(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde kısa işlev (=>) henüz desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_ListeUretici(self, dugum, kapsam, beklenen_tur):
        if getattr(dugum, "kume", False):
            self.hata_ekle("Sistem kipinde küme desteklenmiyor.", satir=dugum.satir, sutun=dugum.sutun,
                           ipucu="Sistem kipinde dizi kullan.")
            dugum.statik_tur = "hata"
            return "hata"
        self.hata_ekle(
            "Sistem kipinde liste üretici henüz desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_SozlukUretici(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde sözlük kurucu desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Sistem kipinde boş sözlük açıp döngüyle doldur."
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_EngelliCagri(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde çağrı engelleme eki (')ma'/'me') desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Koşullu çağrı için 'eğer değil <koşul> ise:' kullan."
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_AkisCagri(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde çağrı sonu akış eki (')ıp'/')ip') desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Sistem kipinde çağrıyı ayrı deyim olarak yazıp nesneyi açıkça kullan."
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_ZincirCagri(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde çağrı sonu zincirleme eki (')ince(...)') desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Sistem kipinde 'belki' değerini 'eğer x != boş ise:' ile denetle."
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _tur_SecimIfadesi(self, dugum, kapsam, beklenen_tur):
        self.hata_ekle(
            "Sistem kipinde değer üreten seçim ifadesi desteklenmiyor.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu="Sistem kipinde seçim deyimi veya 'ise ... yoksa' kullan."
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _ziyaret_Kume(self, d, kapsam):
        self.hata_ekle("Sistem kipinde küme desteklenmiyor.", satir=d.satir, sutun=d.sutun,
                       ipucu="Sistem kipinde dizi kullan.")

    def _ziyaret_Ornekler(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde örnekler bloğu desteklenmiyor.",
            satir=d.satir, sutun=d.sutun,
            ipucu="Sınavları 'işlev test_...' biçiminde yaz."
        )

    def _ziyaret_CokluAtama(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde çoklu atama desteklenmiyor.",
            satir=d.satir, sutun=d.sutun,
            ipucu="Sistem kipinde atamaları ayrı satırlarda yaz."
        )
        if d.degisken_tanimi:  # sonraki kullanımlar ardışık 'tanımlanmamış' hatası vermesin
            for hedef in d.hedefler:
                kapsam.tanimla(hedef.ad, Sembol(hedef.ad, tur="hata", sabit=d.sabit, satir=hedef.satir, sutun=hedef.sutun))

    def _tur_Sozluk(self, dugum, kapsam, beklenen_tur):
        beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
        if beklenen_norm and sonuc_turlerini_ayir(beklenen_norm) is not None:
            beklenen_norm = sonuc_turlerini_ayir(beklenen_norm)[0]
        elif beklenen_norm and beklenen_norm.startswith("belki "):
            beklenen_norm = beklenen_norm[6:].strip()
        beklenen_k = None
        beklenen_v = None
        sp_bek = sozluk_turlerini_ayir(beklenen_norm) if beklenen_norm else None
        if sp_bek is not None:
            beklenen_k, beklenen_v = sp_bek

        if not dugum.ciftler:
            if beklenen_k is not None and beklenen_v is not None:
                self._sozluk_turu_denetle(beklenen_norm, kapsam, dugum)
                dugum.statik_tur = beklenen_norm
                return beklenen_norm
            else:
                self.hata_ekle(
                    "Türü belirlenemeyen boş sözlük; tür bildirimi yapmalısın.",
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu="değişken s: sözlük[metin, tam32] = {}"
                )
                dugum.statik_tur = "hata"
                return "hata"

        if beklenen_k is not None and beklenen_v is not None:
            for k, v in dugum.ciftler:
                kt = self.cikar_tur(k, kapsam, beklenen_tur=beklenen_k)
                vt = self.cikar_tur(v, kapsam, beklenen_tur=beklenen_v)
                if not ortuk_donusur_mu(kt, beklenen_k):
                    self.hata_ekle(
                        f"Sözlük anahtarı '{beklenen_k}' türünde olmalı; '{kt}' verdin.",
                        satir=k.satir, sutun=k.sutun
                    )
                if not ortuk_donusur_mu(vt, beklenen_v):
                    self.hata_ekle(
                        f"Sözlük değeri '{beklenen_v}' türünde olmalı; '{vt}' verdin.",
                        satir=v.satir, sutun=v.sutun
                    )
            dugum.statik_tur = beklenen_norm
            return beklenen_norm
        else:
            k0, v0 = dugum.ciftler[0]
            kt0 = self.cikar_tur(k0, kapsam)
            vt0 = self.cikar_tur(v0, kapsam)
            ortak_k = kt0
            ortak_v = vt0
            for k, v in dugum.ciftler[1:]:
                kt = self.cikar_tur(k, kapsam, beklenen_tur=ortak_k)
                vt = self.cikar_tur(v, kapsam, beklenen_tur=ortak_v)
                if kt != ortak_k:
                    ort, _, _ = ortak_aritmetik_turu(ortak_k, kt)
                    if ort:
                        ortak_k = ort
                    else:
                        self.hata_ekle(f"Sözlük anahtarları uyumsuz türlerde: '{ortak_k}' ve '{kt}'.", satir=k.satir, sutun=k.sutun)
                if vt != ortak_v:
                    ort, _, _ = ortak_aritmetik_turu(ortak_v, vt)
                    if ort:
                        ortak_v = ort
                    else:
                        self.hata_ekle(f"Sözlük değerleri uyumsuz türlerde: '{ortak_v}' ve '{vt}'.", satir=v.satir, sutun=v.sutun)
            tur = f"sözlük[{ortak_k}, {ortak_v}]"
            self._sozluk_turu_denetle(tur, kapsam, dugum)
            dugum.statik_tur = tur
            return tur

    def _tur_IndeksErisim(self, dugum, kapsam, beklenen_tur):
        hedef_tur = self.cikar_tur(dugum.hedef, kapsam)
        uzaklik_mi = bool(getattr(dugum, "uzaklik_mi", False))

        sp_s = sozluk_turlerini_ayir(hedef_tur)
        if sp_s is not None:
            if uzaklik_mi:
                self.hata_ekle(
                    "Sözlük üzerinde 'uzaklık:' kullanılamaz; anahtar ile erişim yapmalısın.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
                self.cikar_tur(dugum.indeks, kapsam)
                dugum.statik_tur = "hata"
                return "hata"
            k_tur, v_tur = sp_s
            indeks_tur = self.cikar_tur(dugum.indeks, kapsam, beklenen_tur=k_tur)
            if not ortuk_donusur_mu(indeks_tur, k_tur):
                self.hata_ekle(
                    f"Sözlük anahtarı '{k_tur}' türünde olmalıdır; '{indeks_tur}' verildi.",
                    satir=dugum.indeks.satir, sutun=dugum.indeks.sutun
                )
            dugum.statik_tur = v_tur
            return v_tur

        indeks_tur = self.cikar_tur(dugum.indeks, kapsam)
        if hedef_tur == "metin":
            self.hata_ekle(
                "Sistem kipinde metin doğrudan indekslenemez.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="m.baytlar() ya da m.karakterler() kullanmalısın."
            )
            dugum.statik_tur = "karakter"
            return "karakter"

        if indeks_tur not in SISTEM_TAMSAYI_TURLERI:
            self.hata_ekle(
                f"Dizi {'uzaklığı' if uzaklik_mi else 'indeksi'} tam sayı olmalıdır; '{indeks_tur}' verildi.",
                satir=dugum.indeks.satir, sutun=dugum.indeks.sutun
            )

        if hedef_tur.endswith(" dizisi"):
            el_tur = hedef_tur[:-7].strip()
            dugum.statik_tur = el_tur
            return el_tur
        elif hedef_tur.startswith("kesit "):
            el_tur = hedef_tur[6:].strip()
            dugum.statik_tur = el_tur
            return el_tur
        elif re.match(r"^\d+\s+", hedef_tur):
            el_tur = re.match(r"^\d+\s+(.+)$", hedef_tur).group(1).strip()
            dugum.statik_tur = el_tur
            return el_tur

        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _tur_Dilim(self, dugum, kapsam, beklenen_tur):
        hedef_tur = self.cikar_tur(dugum.hedef, kapsam)
        if dugum.baslangic:
            self.cikar_tur(dugum.baslangic, kapsam)
        if dugum.bitis:
            self.cikar_tur(dugum.bitis, kapsam)
        if dugum.adim is not None:
            self.cikar_tur(dugum.adim, kapsam)
            self.hata_ekle(
                "Sistem kipinde adımlı dilim desteklenmiyor.",
                satir=dugum.adim.satir, sutun=dugum.adim.sutun,
                ipucu="Adımsız dilim (d[a:b]) kullan ya da öğeleri döngüyle seç."
            )

        if hedef_tur == "metin":
            self.hata_ekle(
                "Sistem kipinde metin doğrudan dilimlenemez.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="m.baytlar() ya da m.karakterler() kullanmalısın."
            )
            dugum.statik_tur = "kesit doğal8"
            return "kesit doğal8"

        if hedef_tur.endswith(" dizisi"):
            el_tur = hedef_tur[:-7].strip()
            sonuc = f"kesit {el_tur}"
            dugum.statik_tur = sonuc
            return sonuc
        elif hedef_tur.startswith("kesit "):
            dugum.statik_tur = hedef_tur
            return hedef_tur
        elif re.match(r"^\d+\s+", hedef_tur):
            el_tur = re.match(r"^\d+\s+(.+)$", hedef_tur).group(1).strip()
            sonuc = f"kesit {el_tur}"
            dugum.statik_tur = sonuc
            return sonuc

        dugum.statik_tur = "kesit herhangi"
        return "kesit herhangi"

    def _tur_NitelikErisim(self, dugum, kapsam, beklenen_tur):
        if isinstance(dugum.hedef, DegiskenDugumu):
            mod_sem = kapsam.bul(dugum.hedef.ad)
            if isinstance(mod_sem, ModulSembolu):
                dugum.hedef.statik_tur = mod_sem.tur
                uye_sem = self._modul_uye_denetle(mod_sem, dugum.nitelik, dugum)
                if uye_sem is None:
                    dugum.statik_tur = "hata"
                    return "hata"
                if isinstance(uye_sem, (IslevSembolu, GenelIslevSembolu)):
                    self.hata_ekle(
                        "Sistem kipinde işlevi değer olarak geçirme henüz desteklenmiyor.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                if isinstance(uye_sem, (KalipSembolu, GenelKalipSembolu)):
                    dugum.modul_uye = (mod_sem.modul, dugum.nitelik, uye_sem)
                    dugum.statik_tur = "kalıp"
                    return "kalıp"
                dugum.modul_uye = (mod_sem.modul, dugum.nitelik, uye_sem)
                tur = uye_sem.tur
                dugum.statik_tur = tur
                beklenen_norm = kanonik_tur_adi(beklenen_tur) if beklenen_tur else None
                if beklenen_norm and tur != beklenen_norm and ortuk_donusur_mu(tur, beklenen_norm):
                    dugum.ortuk_donusum = beklenen_norm
                return tur

        nesne_tur = self.cikar_tur(dugum.hedef, kapsam)
        if nesne_tur == "sözlük" or nesne_tur.startswith("sözlük["):
            self.hata_ekle(
                "Sözlük alanlarına nokta ile erişilemez.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu=f"s['{dugum.nitelik}'] yazmalısın."
            )
            dugum.statik_tur = "herhangi"
            return "herhangi"

        kalip_sembol = self._kalip_bul(nesne_tur, kapsam)
        if isinstance(kalip_sembol, KalipSembolu):
            for alan in kalip_sembol.alanlar:
                a_ad = getattr(alan, 'ad', None) or (alan.hedef.ad if hasattr(alan, 'hedef') and hasattr(alan.hedef, 'ad') else None)
                if a_ad == dugum.nitelik:
                    a_tur = self._kalip_alan_turu(kalip_sembol, alan, kapsam)
                    dugum.statik_tur = a_tur
                    return a_tur

        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _tur_IslevCagrisi(self, dugum, kapsam, beklenen_tur, deger_olarak):
        if isinstance(dugum.hedef, NitelikErisimDugumu):
            nesne = dugum.hedef.hedef
            metot_adi = dugum.hedef.nitelik
            metot_norm = turkce_kucuk(metot_adi)

            # Modül işlevi veya modül kalıp kurucusu çağrısı: m.topla(...), m.Vektor(...), m.Yigin[tam32](), m.kimlik[metin]("x")
            if isinstance(nesne, DegiskenDugumu):
                mod_sem = kapsam.bul(nesne.ad)
                if isinstance(mod_sem, ModulSembolu):
                    nesne.statik_tur = mod_sem.tur
                    uye_sem = self._modul_uye_denetle(mod_sem, metot_adi, dugum)
                    if uye_sem is None:
                        for arg in dugum.argumanlar:
                            self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                        dugum.hedef.statik_tur = "hata"
                        dugum.statik_tur = "hata"
                        return "hata"

                    acik_tur_arglar = list(getattr(dugum, "tur_argumanlari", None) or [])
                    if isinstance(uye_sem, GenelIslevSembolu):
                        if acik_tur_arglar:
                            tur_arglari = self._genel_tur_argumanlarini_coz(
                                uye_sem, acik_tur_arglar, kapsam, dugum=dugum, hata_ver=True, kalip_mi=False
                            )
                        else:
                            tur_arglari = self._genel_tur_cikar(
                                uye_sem,
                                list(uye_sem.dugum.parametreler),
                                dict(uye_sem.dugum.parametre_turleri),
                                dugum.argumanlar,
                                kapsam,
                                beklenen_tur=beklenen_tur,
                                donus_turu=uye_sem.dugum.donus_turu,
                                kalip_mi=False,
                                cagri_dugumu=dugum,
                            )
                        if tur_arglari is None:
                            for arg in dugum.argumanlar:
                                self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                            dugum.hedef.statik_tur = "hata"
                            dugum.statik_tur = "hata"
                            return "hata"
                        somut_f = self._genel_islev_somutlastir(uye_sem, tur_arglari, cagri_dugumu=dugum)
                        if somut_f is None:
                            dugum.hedef.statik_tur = "hata"
                            dugum.statik_tur = "hata"
                            return "hata"
                        uye_sem = somut_f
                        metot_adi = somut_f.ad
                        dugum.hedef.nitelik = somut_f.ad
                        dugum.orijinal_tur_argumanlari = acik_tur_arglar
                        dugum.tur_argumanlari = []
                        dugum.monomorf_hedef = somut_f.ad
                    elif isinstance(uye_sem, GenelKalipSembolu):
                        if acik_tur_arglar:
                            tur_arglari = self._genel_tur_argumanlarini_coz(
                                uye_sem, acik_tur_arglar, kapsam, dugum=dugum, hata_ver=True, kalip_mi=True
                            )
                        else:
                            kur_m = next((m for m in uye_sem.dugum.metotlar if m.ad == "kur"), None)
                            if kur_m is not None:
                                p_adlar = [p for idx, p in enumerate(kur_m.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                                p_turler = {p: kur_m.parametre_turleri.get(p) for p in p_adlar}
                            else:
                                p_adlar = []
                                p_turler = {}
                                for alan in uye_sem.dugum.alanlar:
                                    a_ad = getattr(alan, "ad", None)
                                    if a_ad:
                                        p_adlar.append(a_ad)
                                        p_turler[a_ad] = getattr(alan, "tur", None)
                            tur_arglari = self._genel_tur_cikar(
                                uye_sem,
                                p_adlar,
                                p_turler,
                                dugum.argumanlar,
                                kapsam,
                                beklenen_tur=beklenen_tur,
                                donus_turu=None,
                                kalip_mi=True,
                                cagri_dugumu=dugum,
                            )
                        if tur_arglari is None:
                            for arg in dugum.argumanlar:
                                self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                            dugum.hedef.statik_tur = "hata"
                            dugum.statik_tur = "hata"
                            return "hata"
                        somut_k = self._genel_kalip_somutlastir(uye_sem, tur_arglari, cagri_dugumu=dugum)
                        if somut_k is None:
                            dugum.hedef.statik_tur = "hata"
                            dugum.statik_tur = "hata"
                            return "hata"
                        uye_sem = somut_k
                        somut_kisa = somut_k.ad.split(".", 1)[1] if "." in somut_k.ad else somut_k.ad
                        metot_adi = somut_kisa
                        dugum.hedef.nitelik = somut_kisa
                        dugum.orijinal_tur_argumanlari = acik_tur_arglar
                        dugum.tur_argumanlari = []
                        dugum.monomorf_hedef = somut_k.ad
                    elif acik_tur_arglar:
                        tur_et = "kalıp" if isinstance(uye_sem, KalipSembolu) else "işlev"
                        self.hata_ekle(
                            f"'{mod_sem.ad}.{metot_adi}' genel bir {tur_et} değil; tür argümanı alamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )

                    dugum.modul_cagrisi = (mod_sem.modul, metot_adi, uye_sem)
                    if isinstance(uye_sem, IslevSembolu):
                        dugum.hedef.statik_tur = "işlev"
                        self._cagri_argumanlarini_bagla_ve_denetle(
                            cagri_dugumu=dugum,
                            hedef_adi=f"{mod_sem.ad}.{metot_adi}",
                            hedef_turu_etiketi="işlev",
                            param_adlari=list(uye_sem.parametreler),
                            param_turleri=dict(uye_sem.parametre_turleri),
                            varsayilanlar=dict(uye_sem.varsayilanlar),
                            param_degisir=dict(getattr(uye_sem, "parametre_degisir", {}) or {}),
                            ham_argumanlar=dugum.argumanlar,
                            kapsam=kapsam,
                        )
                        donus = uye_sem.donus_turu
                        if not donus or donus == "yok":
                            if deger_olarak:
                                self.hata_ekle(
                                    f"Sistem kipinde değer döndürmeyen '{mod_sem.ad}.{metot_adi}' işlevinin sonucu bir değer olarak kullanılamaz.",
                                    satir=dugum.satir, sutun=dugum.sutun
                                )
                            dugum.statik_tur = "yok"
                            return "yok"
                        dugum.statik_tur = donus
                        return donus
                    elif isinstance(uye_sem, KalipSembolu):
                        dugum.hedef.statik_tur = "kalıp"
                        alan_sirasi = []
                        alan_sozlugu = {}
                        alan_varsayilanlari = {}
                        for alan in uye_sem.alanlar:
                            a_ad = getattr(alan, 'ad', None) or (alan.hedef.ad if hasattr(alan, 'hedef') and hasattr(alan.hedef, 'ad') else None)
                            a_tur = self._kalip_alan_turu(uye_sem, alan, mod_sem.modul.kapsam)
                            if a_ad:
                                alan_sirasi.append((a_ad, a_tur))
                                alan_sozlugu[a_ad] = a_tur
                                if getattr(alan, 'deger', None) is not None:
                                    alan_varsayilanlari[a_ad] = alan.deger
                        kur_metot = uye_sem.metotlar.get("kur")
                        if kur_metot:
                            param_adlari = [p for idx, p in enumerate(kur_metot.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                            coz_p = getattr(kur_metot, "cozulmus_param_turleri", {}) or {}
                            param_turleri = {}
                            for p_adi in param_adlari:
                                if p_adi in coz_p and coz_p[p_adi]:
                                    param_turleri[p_adi] = coz_p[p_adi]
                                else:
                                    p_tur = kur_metot.parametre_turleri.get(p_adi)
                                    param_turleri[p_adi] = self._tur_coz(self.tur_metni(p_tur), mod_sem.modul.kapsam) if p_tur else alan_sozlugu.get(p_adi)
                            self._cagri_argumanlarini_bagla_ve_denetle(
                                cagri_dugumu=dugum,
                                hedef_adi=uye_sem.orijinal_ad,
                                hedef_turu_etiketi="kurucu",
                                param_adlari=param_adlari,
                                param_turleri=param_turleri,
                                varsayilanlar=getattr(kur_metot, "varsayilanlar", {}) or {},
                                param_degisir=getattr(kur_metot, "parametre_degisir", {}) or {},
                                ham_argumanlar=dugum.argumanlar,
                                kapsam=kapsam,
                            )
                        else:
                            param_adlari = [a_ad for a_ad, _ in alan_sirasi]
                            self._cagri_argumanlarini_bagla_ve_denetle(
                                cagri_dugumu=dugum,
                                hedef_adi=uye_sem.orijinal_ad,
                                hedef_turu_etiketi="kalıp",
                                param_adlari=param_adlari,
                                param_turleri=alan_sozlugu,
                                varsayilanlar=alan_varsayilanlari,
                                param_degisir={},
                                ham_argumanlar=dugum.argumanlar,
                                kapsam=kapsam,
                                kurucu_kalip_adi=uye_sem.ad,
                            )
                        dugum.statik_tur = uye_sem.ad
                        return uye_sem.ad
                    else:
                        self.hata_ekle(
                            f"'{mod_sem.ad}.{metot_adi}' çağrılabilir bir işlev veya kalıp değil.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                        dugum.hedef.statik_tur = "hata"
                        dugum.statik_tur = "hata"
                        return "hata"

            nesne_tur = self.cikar_tur(nesne, kapsam)

            if nesne_tur == "Bölge":
                if metot_norm in ("sıfırla", "sifirla"):
                    if dugum.argumanlar:
                        self.hata_ekle(
                            f"'Bölge.{metot_adi}' argüman almaz, {len(dugum.argumanlar)} verildi.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "yok"
                    return "yok"
                elif metot_norm in ("kullanılan", "kullanilan"):
                    if dugum.argumanlar:
                        self.hata_ekle(
                            f"'Bölge.{metot_adi}' argüman almaz, {len(dugum.argumanlar)} verildi.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "tam64"
                    return "tam64"
                elif metot_norm == "aktif_mi":
                    if dugum.argumanlar:
                        self.hata_ekle(
                            f"'Bölge.{metot_adi}' argüman almaz, {len(dugum.argumanlar)} verildi.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "mantık"
                    return "mantık"

            if nesne_tur == "metin":
                if metot_norm in ("bayt_sayısı", "bayt_sayisi"):
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "tam64"
                    return "tam64"
                elif metot_norm == "baytlar":
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "kesit doğal8"
                    return "kesit doğal8"
                elif metot_norm in ("karakter_sayısı", "karakter_sayisi"):
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "tam64"
                    return "tam64"
                elif metot_norm == "karakterler":
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "karakter dizisi"
                    return "karakter dizisi"

            if nesne_tur.endswith(" dizisi") or nesne_tur.startswith("kesit ") or re.match(r"^\d+\s+", nesne_tur):
                if metot_norm == "uzunluk":
                    dugum.hedef.statik_tur = "metot"
                    dugum.statik_tur = "tam64"
                    return "tam64"
                elif metot_norm == "ekle":
                    dugum.hedef.statik_tur = "metot"
                    kok_d, sembol = self.kok_sembol(nesne, kapsam)
                    if sembol and sembol.sabit:
                        self.hata_ekle(
                            f"'{sembol.ad}' bir sabittir, değeri değiştirilemez.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                        self.hata_ekle(
                            f"'{sembol.ad}' parametresi salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    elif sembol and sembol.rol == "dongu":
                        self.hata_ekle(
                            f"'{sembol.ad}' döngü değişkeni salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    if re.match(r"^\d+\s+", nesne_tur):
                        self.hata_ekle(
                            "Sabit boyutlu diziye 'ekle' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif nesne_tur.startswith("kesit "):
                        self.hata_ekle(
                            "kesit salt okunurdur; 'ekle' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif nesne_tur.endswith(" dizisi"):
                        el_tur = nesne_tur[:-7].strip()
                        if dugum.argumanlar:
                            x_tur = self.cikar_tur(dugum.argumanlar[0], kapsam, beklenen_tur=el_tur)
                            if not ortuk_donusur_mu(x_tur, el_tur):
                                self.hata_ekle(
                                    f"Diziye '{el_tur}' türünde eleman eklenebilir; '{x_tur}' verdin.",
                                    satir=dugum.argumanlar[0].satir, sutun=dugum.argumanlar[0].sutun
                                )
                            if self.dbt_mi(x_tur, kapsam) and not self.taze_mi(dugum.argumanlar[0], kapsam):
                                val_ad = self.ifade_metni(dugum.argumanlar[0])
                                soz, soz_y = self.dbt_sozcukleri(x_tur)
                                self.hata_ekle(
                                    f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                    satir=dugum.argumanlar[0].satir, sutun=dugum.argumanlar[0].sutun,
                                    ipucu=f"Kopya için: {val_ad}.kopya()"
                                )
                            if sembol and getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                                self._bolge_kacis_denetle(dugum.argumanlar[0], x_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), dugum)
                    dugum.statik_tur = "yok"
                    return "yok"
                elif metot_norm in ("çıkar", "cikar"):
                    dugum.hedef.statik_tur = "metot"
                    kok_d, sembol = self.kok_sembol(nesne, kapsam)
                    if sembol and sembol.sabit:
                        self.hata_ekle(
                            f"'{sembol.ad}' bir sabittir, değeri değiştirilemez.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                        self.hata_ekle(
                            f"'{sembol.ad}' parametresi salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    elif sembol and sembol.rol == "dongu":
                        self.hata_ekle(
                            f"'{sembol.ad}' döngü değişkeni salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    if re.match(r"^\d+\s+", nesne_tur):
                        self.hata_ekle(
                            "Sabit boyutlu diziden 'çıkar' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                        dugum.statik_tur = "hata"
                        return "hata"
                    elif nesne_tur.startswith("kesit "):
                        self.hata_ekle(
                            "kesit salt okunurdur; 'çıkar' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                        dugum.statik_tur = "hata"
                        return "hata"
                    elif nesne_tur.endswith(" dizisi"):
                        el_tur = nesne_tur[:-7].strip()
                        dugum.statik_tur = el_tur
                        return el_tur
                    dugum.statik_tur = "herhangi"
                    return "herhangi"
                elif metot_norm == "ekli":
                    dugum.hedef.statik_tur = "metot"
                    if re.match(r"^\d+\s+", nesne_tur):
                        self.hata_ekle(
                            "Sabit boyutlu diziye 'ekli' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif nesne_tur.startswith("kesit "):
                        self.hata_ekle(
                            "kesit salt okunurdur; 'ekli' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif nesne_tur.endswith(" dizisi"):
                        el_tur = nesne_tur[:-7].strip()
                        if dugum.argumanlar:
                            x_tur = self.cikar_tur(dugum.argumanlar[0], kapsam, beklenen_tur=el_tur)
                            if not ortuk_donusur_mu(x_tur, el_tur):
                                self.hata_ekle(
                                    f"Diziye '{el_tur}' türünde eleman eklenebilir; '{x_tur}' verdin.",
                                    satir=dugum.argumanlar[0].satir, sutun=dugum.argumanlar[0].sutun
                                )
                            if self.dbt_mi(x_tur, kapsam) and not self.taze_mi(dugum.argumanlar[0], kapsam):
                                val_ad = self.ifade_metni(dugum.argumanlar[0])
                                soz, soz_y = self.dbt_sozcukleri(x_tur)
                                self.hata_ekle(
                                    f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                    satir=dugum.argumanlar[0].satir, sutun=dugum.argumanlar[0].sutun,
                                    ipucu=f"Kopya için: {val_ad}.kopya()"
                                )
                    dugum.statik_tur = nesne_tur
                    return nesne_tur

            kalip_sembol = self._kalip_bul(nesne_tur, kapsam)
            if isinstance(kalip_sembol, KalipSembolu) and metot_adi in kalip_sembol.metotlar:
                dugum.hedef.statik_tur = "metot"
                metot_degistiriyor = metot_adi in getattr(kalip_sembol, "degistiren_metotlar", set())
                if metot_degistiriyor:
                    kok_d, sembol = self.kok_sembol(nesne, kapsam)
                    if sembol and sembol.sabit:
                        self.hata_ekle(
                            f"'{sembol.ad}' bir sabittir, değeri değiştirilemez.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                        self.hata_ekle(
                            f"'{sembol.ad}' parametresi salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    elif sembol and sembol.rol == "dongu":
                        self.hata_ekle(
                            f"'{sembol.ad}' döngü değişkeni salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )

                # D3 Küresel çakışma kuralı
                m_keys = [f"{kalip_sembol.ad}.{metot_adi}", metot_adi]
                written = set()
                for mk in m_keys:
                    written |= self.gecisli_kuresel_yazma.get(mk, set())
                kok_nesne = self._ifade_koku(nesne)
                if kok_nesne and kok_nesne in self.kuresel_dbt_adlari and kok_nesne in written:
                    self.hata_ekle(
                        f"'{kok_nesne}' hem argüman olarak veriliyor hem de çağrılan işlev içinde değiştiriliyor.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                for arg in dugum.argumanlar:
                    arg_val = arg.deger if isinstance(arg, AdliArgumanDugumu) else arg
                    kok_arg = self._ifade_koku(arg_val)
                    if kok_arg and kok_arg in self.kuresel_dbt_adlari and kok_arg in written:
                        self.hata_ekle(
                            f"'{kok_arg}' hem argüman olarak veriliyor hem de çağrılan işlev içinde değiştiriliyor.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )

                m_dugum = kalip_sembol.metotlar[metot_adi]
                param_adlari = [p for idx, p in enumerate(m_dugum.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                coz_p = getattr(m_dugum, "cozulmus_param_turleri", {}) or {}
                param_turleri = {}
                for p_adi in param_adlari:
                    if p_adi in coz_p and coz_p[p_adi]:
                        param_turleri[p_adi] = coz_p[p_adi]
                    else:
                        p_tur = m_dugum.parametre_turleri.get(p_adi)
                        param_turleri[p_adi] = self._tur_coz(self.tur_metni(p_tur), kapsam) if p_tur else None
                self._cagri_argumanlarini_bagla_ve_denetle(
                    cagri_dugumu=dugum,
                    hedef_adi=metot_adi,
                    hedef_turu_etiketi="metot",
                    param_adlari=param_adlari,
                    param_turleri=param_turleri,
                    varsayilanlar=getattr(m_dugum, "varsayilanlar", {}) or {},
                    param_degisir=getattr(m_dugum, "parametre_degisir", {}) or {},
                    ham_argumanlar=dugum.argumanlar,
                    kapsam=kapsam,
                    metot_alici=nesne,
                    metot_degistiriyor=metot_degistiriyor,
                )
                coz_d = getattr(m_dugum, "cozulmus_donus_turu", None)
                donus = coz_d if coz_d else (self._tur_coz(self.tur_metni(m_dugum.donus_turu), kapsam) if m_dugum.donus_turu else "yok")
                dugum.statik_tur = donus
                return donus

            # Sistem kipinde kalıp alanı ortaklık çağrısı (_daş) reddi (doğrudan UFCS tanımı yoksa)
            kok_alan = ortaklik_koku(metot_adi)
            if (
                kok_alan is not None
                and isinstance(kalip_sembol, KalipSembolu)
                and any(getattr(a, "ad", None) == kok_alan for a in kalip_sembol.alanlar)
                and kapsam.bul(metot_adi) is None
                and metot_norm not in SISTEM_YERLESIKLERI
                and metot_adi not in SISTEM_YERLESIKLERI
            ):
                for arg in dugum.argumanlar:
                    self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                self.hata_ekle(
                    SISTEM_ORTAKLIK_HATA_MESAJI,
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                )
                dugum.statik_tur = "hata"
                return "hata"

            # UFCS: x.f(a, b) -> f(x, a, b) olarak dene (Madde 7)
            tum_args = [nesne] + dugum.argumanlar
            return self._islev_cagrisi_denetle(
                islev_adi=metot_adi,
                argumanlar=tum_args,
                dugum=dugum,
                kapsam=kapsam,
                beklenen_tur=beklenen_tur,
                deger_olarak=deger_olarak,
                hedef_dugum=dugum.hedef
            )

        elif isinstance(dugum.hedef, DegiskenDugumu):
            return self._islev_cagrisi_denetle(
                islev_adi=dugum.hedef.ad,
                argumanlar=dugum.argumanlar,
                dugum=dugum,
                kapsam=kapsam,
                beklenen_tur=beklenen_tur,
                deger_olarak=deger_olarak,
                hedef_dugum=dugum.hedef
            )

        dugum.statik_tur = "herhangi"
        return "herhangi"

    def _islev_cagrisi_denetle(self, islev_adi, argumanlar, dugum, kapsam, beklenen_tur, deger_olarak, hedef_dugum):
        islev_norm = turkce_kucuk(islev_adi)

        if islev_norm in ("sayı", "sayi"):
            self.hata_ekle(
                "Sistem kipinde 'sayı()' yerleşiği yok.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu="gerçek64(x) ya da tam64(x) kullan."
            )
            if hedef_dugum: hedef_dugum.statik_tur = "yerleşik"
            dugum.statik_tur = "hata"
            return "hata"

        sembol_once = kapsam.bul(islev_adi)
        if not isinstance(sembol_once, (IslevSembolu, KalipSembolu, GenelIslevSembolu, GenelKalipSembolu)) and (islev_norm in SISTEM_YERLESIKLERI or islev_adi in SISTEM_YERLESIKLERI):
            if getattr(dugum, "tur_argumanlari", None):
                self.hata_ekle(
                    f"'{islev_adi}' yerleşiği genel bir işlev değil; tür argümanı alamaz.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
            y_bilgi = SISTEM_YERLESIKLERI.get(islev_norm, SISTEM_YERLESIKLERI.get(islev_adi))
            if hedef_dugum: hedef_dugum.statik_tur = "yerleşik"

            if y_bilgi.get("donusum"):
                if argumanlar:
                    self.cikar_tur(argumanlar[0], kapsam)
                dugum.statik_tur = y_bilgi["donus"]
                return y_bilgi["donus"]

            if islev_norm in ("bölge", "bolge"):
                if argumanlar:
                    self.hata_ekle(
                        f"'Bölge()' argüman almaz, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                dugum.statik_tur = "Bölge"
                return "Bölge"

            if islev_norm == "bayt_boyutu":
                return self._bayt_boyutu_denetle(dugum, argumanlar, kapsam)

            if islev_norm == "kopya":
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'kopya' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg_tur = self.cikar_tur(argumanlar[0], kapsam)
                dugum.statik_tur = arg_tur
                return arg_tur

            if islev_norm in ("değer_al", "deger_al"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg_tur = self.cikar_tur(argumanlar[0], kapsam)
                sonuc_p = sonuc_turlerini_ayir(arg_tur)
                if arg_tur.startswith("belki "):
                    ic_tur = arg_tur[6:].strip()
                    dugum.statik_tur = ic_tur
                    return ic_tur
                if sonuc_p is not None:
                    ic_tur = sonuc_p[0]
                    dugum.statik_tur = ic_tur
                    return ic_tur
                self.hata_ekle(
                    f"'{islev_adi}' işlevi yalnızca 'belki T' veya 'Sonuç[T, H]' türünde değerlerle kullanılabilir; '{arg_tur}' verildi.",
                    satir=dugum.satir, sutun=dugum.sutun
                )
                dugum.statik_tur = arg_tur
                return arg_tur

            if islev_norm in ("hatalı_mı", "hatali_mi"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg_tur = self.cikar_tur(argumanlar[0], kapsam)
                if sonuc_turlerini_ayir(arg_tur) is None:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi yalnızca 'Sonuç[T, H]' türünde değerlerle kullanılabilir; '{arg_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                dugum.statik_tur = "mantık"
                return "mantık"

            if islev_norm == "hata_al":
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'hata_al' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg_tur = self.cikar_tur(argumanlar[0], kapsam)
                sonuc_p = sonuc_turlerini_ayir(arg_tur)
                if sonuc_p is None:
                    self.hata_ekle(
                        f"'hata_al' işlevi yalnızca 'Sonuç[T, H]' türünde değerlerle kullanılabilir; '{arg_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                h_tur = sonuc_p[1]
                dugum.statik_tur = h_tur
                return h_tur

            if islev_norm in ("boş_mu", "bos_mu"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                self.cikar_tur(argumanlar[0], kapsam)
                dugum.statik_tur = "mantık"
                return "mantık"

            if islev_norm == "dizi_yap":
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'dizi_yap' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                k_tur = self.cikar_tur(argumanlar[0], kapsam)
                if k_tur.startswith("kesit "):
                    el_tur = k_tur[6:].strip()
                elif k_tur.endswith(" dizisi"):
                    el_tur = k_tur[:-7].strip()
                elif m := re.match(r"^\d+\s+(.+)$", k_tur):
                    el_tur = m.group(1).strip()
                else:
                    self.hata_ekle(
                        f"'dizi_yap' yalnızca kesit veya dizi üzerinde çalışır; '{k_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                sonuc_tur = f"{el_tur} dizisi"
                dugum.statik_tur = sonuc_tur
                return sonuc_tur

            if islev_norm == "dilim":
                if len(argumanlar) != 3:
                    self.hata_ekle(
                        f"'dilim' işlevi 3 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                h_tur = self.cikar_tur(argumanlar[0], kapsam)
                self.cikar_tur(argumanlar[1], kapsam)
                self.cikar_tur(argumanlar[2], kapsam)
                if h_tur == "metin":
                    dugum.statik_tur = "metin"
                    return "metin"
                elif h_tur.endswith(" dizisi"):
                    sonuc = f"kesit {h_tur[:-7].strip()}"
                    dugum.statik_tur = sonuc
                    return sonuc
                elif h_tur.startswith("kesit "):
                    dugum.statik_tur = h_tur
                    return h_tur
                elif m := re.match(r"^\d+\s+(.+)$", h_tur):
                    sonuc = f"kesit {m.group(1).strip()}"
                    dugum.statik_tur = sonuc
                    return sonuc
                dugum.statik_tur = "metin"
                return "metin"

            if islev_norm in ("çıkar", "cikar", "sil", "sıralan", "siralan", "terslen", "temizlen", "süzül", "suzul", "tekilleş", "tekilles"):
                if argumanlar:
                    kok_d, sembol = self.kok_sembol(argumanlar[0], kapsam)
                    if sembol and sembol.sabit:
                        self.hata_ekle(
                            f"'{sembol.ad}' bir sabittir, değeri değiştirilemez.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                        self.hata_ekle(
                            f"'{sembol.ad}' parametresi salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    elif sembol and sembol.rol == "dongu":
                        self.hata_ekle(
                            f"'{sembol.ad}' döngü değişkeni salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )

            if islev_norm == "temizlen":
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'temizlen' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                d_tur = self.cikar_tur(argumanlar[0], kapsam)
                if re.match(r"^\d+\s+", d_tur):
                    self.hata_ekle(
                        "Sabit boyutlu dizide 'temizlen' yapılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                elif d_tur.startswith("kesit "):
                    self.hata_ekle(
                        "kesit salt okunurdur; 'temizlen' yapılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                elif not d_tur.endswith(" dizisi") and sozluk_turlerini_ayir(d_tur) is None and d_tur != "hata":
                    self.hata_ekle(
                        f"'temizlen' yalnızca dinamik dizi veya sözlük üzerinde çalışır; '{d_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                dugum.statik_tur = "yok"
                return "yok"

            if islev_norm == "al":
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'al' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                s_tur = self.cikar_tur(argumanlar[0], kapsam)
                sp_s = sozluk_turlerini_ayir(s_tur)
                if sp_s is None:
                    self.hata_ekle(
                        f"'al' işlevi yalnızca sözlük üzerinde çalışır; '{s_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    self.cikar_tur(argumanlar[1], kapsam)
                    dugum.statik_tur = "hata"
                    return "hata"
                k_tur, v_tur = sp_s
                a_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=k_tur)
                if not ortuk_donusur_mu(a_tur, k_tur):
                    self.hata_ekle(
                        f"Sözlük anahtarı '{k_tur}' türünde olmalıdır; '{a_tur}' verildi.",
                        satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                    )
                sonuc_tur = f"belki {v_tur}"
                dugum.statik_tur = sonuc_tur
                return sonuc_tur

            if islev_norm == "sil":
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'sil' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                s_tur = self.cikar_tur(argumanlar[0], kapsam)
                sp_s = sozluk_turlerini_ayir(s_tur)
                if sp_s is None:
                    self.hata_ekle(
                        f"'sil' işlevi yalnızca sözlük üzerinde çalışır; '{s_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    self.cikar_tur(argumanlar[1], kapsam)
                    dugum.statik_tur = "mantık"
                    return "mantık"
                k_tur, _v_tur = sp_s
                a_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=k_tur)
                if not ortuk_donusur_mu(a_tur, k_tur):
                    self.hata_ekle(
                        f"Sözlük anahtarı '{k_tur}' türünde olmalıdır; '{a_tur}' verildi.",
                        satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                    )
                dugum.statik_tur = "mantık"
                return "mantık"

            if islev_norm == "anahtarlar":
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'anahtarlar' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                s_tur = self.cikar_tur(argumanlar[0], kapsam)
                sp_s = sozluk_turlerini_ayir(s_tur)
                if sp_s is None:
                    self.hata_ekle(
                        f"'anahtarlar' işlevi yalnızca sözlük üzerinde çalışır; '{s_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                sonuc_tur = f"{sp_s[0]} dizisi"
                dugum.statik_tur = sonuc_tur
                return sonuc_tur

            if islev_norm in ("değerler", "degerler"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                s_tur = self.cikar_tur(argumanlar[0], kapsam)
                sp_s = sozluk_turlerini_ayir(s_tur)
                if sp_s is None:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi yalnızca sözlük üzerinde çalışır; '{s_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                sonuc_tur = f"{sp_s[1]} dizisi"
                dugum.statik_tur = sonuc_tur
                return sonuc_tur

            if islev_norm in ("çıkar", "cikar"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                d_tur = self.cikar_tur(argumanlar[0], kapsam)
                if re.match(r"^\d+\s+", d_tur):
                    self.hata_ekle(
                        "Sabit boyutlu diziden 'çıkar' yapılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                elif d_tur.startswith("kesit "):
                    self.hata_ekle(
                        "kesit salt okunurdur; 'çıkar' yapılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                elif d_tur.endswith(" dizisi"):
                    el_tur = d_tur[:-7].strip()
                    dugum.statik_tur = el_tur
                    return el_tur
                dugum.statik_tur = "herhangi"
                return "herhangi"

            if islev_norm == "uzunluk":
                if argumanlar:
                    arg_tur = self.cikar_tur(argumanlar[0], kapsam)
                    if arg_tur == "metin":
                        self.hata_ekle(
                            "Sistem kipinde metnin uzunluğu belirsiz: bayt mı karakter mi?",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu="m.bayt_sayısı() ya da m.karakter_sayısı() yaz ('çiçek' 5 karakter, 7 bayttır)."
                        )
                dugum.statik_tur = "tam64"
                return "tam64"

            if islev_norm == "ekle":
                if len(argumanlar) >= 2:
                    kok_d, sembol = self.kok_sembol(argumanlar[0], kapsam)
                    if sembol and sembol.sabit:
                        self.hata_ekle(
                            f"'{sembol.ad}' bir sabittir, değeri değiştirilemez.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                        self.hata_ekle(
                            f"'{sembol.ad}' parametresi salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    elif sembol and sembol.rol == "dongu":
                        self.hata_ekle(
                            f"'{sembol.ad}' döngü değişkeni salt okunur.",
                            satir=dugum.satir, sutun=dugum.sutun,
                            ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                        )
                    d_tur = self.cikar_tur(argumanlar[0], kapsam)
                    if re.match(r"^\d+\s+", d_tur):
                        self.hata_ekle(
                            "Sabit boyutlu diziye 'ekle' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif d_tur.startswith("kesit "):
                        self.hata_ekle(
                            "kesit salt okunurdur; 'ekle' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif d_tur.endswith(" dizisi"):
                        el_tur = d_tur[:-7].strip()
                        x_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=el_tur)
                        if not ortuk_donusur_mu(x_tur, el_tur):
                            self.hata_ekle(
                                f"Diziye '{el_tur}' türünde eleman eklenebilir; '{x_tur}' verdin.",
                                satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                            )
                        if self.dbt_mi(x_tur, kapsam) and not self.taze_mi(argumanlar[1], kapsam):
                            val_ad = self.ifade_metni(argumanlar[1])
                            soz, soz_y = self.dbt_sozcukleri(x_tur)
                            self.hata_ekle(
                                f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                satir=argumanlar[1].satir, sutun=argumanlar[1].sutun,
                                ipucu=f"Kopya için: {val_ad}.kopya()"
                            )
                        if sembol and getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                            self._bolge_kacis_denetle(argumanlar[1], x_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), dugum)
                dugum.statik_tur = "yok"
                return "yok"

            if islev_norm == "ekli":
                if len(argumanlar) >= 2:
                    d_tur = self.cikar_tur(argumanlar[0], kapsam)
                    if re.match(r"^\d+\s+", d_tur):
                        self.hata_ekle(
                            "Sabit boyutlu diziye 'ekli' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif d_tur.startswith("kesit "):
                        self.hata_ekle(
                            "kesit salt okunurdur; 'ekli' yapılamaz.",
                            satir=dugum.satir, sutun=dugum.sutun
                        )
                    elif d_tur.endswith(" dizisi"):
                        el_tur = d_tur[:-7].strip()
                        x_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=el_tur)
                        if not ortuk_donusur_mu(x_tur, el_tur):
                            self.hata_ekle(
                                f"Diziye '{el_tur}' türünde eleman eklenebilir; '{x_tur}' verdin.",
                                satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                            )
                        if self.dbt_mi(x_tur, kapsam) and not self.taze_mi(argumanlar[1], kapsam):
                            val_ad = self.ifade_metni(argumanlar[1])
                            soz, soz_y = self.dbt_sozcukleri(x_tur)
                            self.hata_ekle(
                                f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                satir=argumanlar[1].satir, sutun=argumanlar[1].sutun,
                                ipucu=f"Kopya için: {val_ad}.kopya()"
                            )
                    dugum.statik_tur = d_tur
                    return d_tur
                dugum.statik_tur = "hata"
                return "hata"

            if islev_norm == "mutlak":
                if argumanlar:
                    x_tur = self.cikar_tur(argumanlar[0], kapsam)
                    dugum.statik_tur = x_tur
                    return x_tur
                dugum.statik_tur = "tam64"
                return "tam64"

            if islev_norm in ("en_büyük", "en_buyuk", "en_küçük", "en_kucuk"):
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg0_sabit = isinstance(argumanlar[0], SayiDugumu)
                arg1_sabit = isinstance(argumanlar[1], SayiDugumu)
                if arg0_sabit and not arg1_sabit:
                    b_tur = self.cikar_tur(argumanlar[1], kapsam)
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=b_tur)
                elif arg1_sabit and not arg0_sabit:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=a_tur)
                else:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=beklenen_tur)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=beklenen_tur)
                if a_tur not in SISTEM_SAYI_TURLERI or b_tur not in SISTEM_SAYI_TURLERI:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi yalnızca sayı türleriyle kullanılabilir; '{a_tur}' ve '{b_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                ortak, d1, d2 = ortak_aritmetik_turu(a_tur, b_tur)
                if ortak is None:
                    self.hata_ekle(
                        f"'{islev_adi}' argümanlarının türleri uyumsuz: '{a_tur}' ve '{b_tur}'.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                if d1: argumanlar[0].ortuk_donusum = d1
                if d2: argumanlar[1].ortuk_donusum = d2
                dugum.statik_tur = ortak
                return ortak

            if islev_norm in ("kes_böl", "kes_bol", "kes_kalan") or islev_norm in SISTEM_SAR_DOY_ISLEVLERI:
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg0_sabit = isinstance(argumanlar[0], SayiDugumu)
                arg1_sabit = isinstance(argumanlar[1], SayiDugumu)
                if arg0_sabit and not arg1_sabit:
                    b_tur = self.cikar_tur(argumanlar[1], kapsam)
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=b_tur)
                elif arg1_sabit and not arg0_sabit:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=a_tur)
                else:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=beklenen_tur)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=beklenen_tur)
                if a_tur not in SISTEM_TAMSAYI_TURLERI or b_tur not in SISTEM_TAMSAYI_TURLERI:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi yalnızca tam sayı türleriyle kullanılabilir; '{a_tur}' ve '{b_tur}' verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                ortak, d1, d2 = ortak_aritmetik_turu(a_tur, b_tur)
                if ortak is None:
                    self.hata_ekle(
                        f"'{islev_adi}' argümanlarının türleri uyumsuz: '{a_tur}' ve '{b_tur}'.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                if d1: argumanlar[0].ortuk_donusum = d1
                if d2: argumanlar[1].ortuk_donusum = d2
                dugum.statik_tur = ortak
                return ortak

            # Bit işlemleri
            if islev_norm in ("bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya"):
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                arg0_sabit = isinstance(argumanlar[0], SayiDugumu)
                arg1_sabit = isinstance(argumanlar[1], SayiDugumu)
                if arg0_sabit and not arg1_sabit:
                    b_tur = self.cikar_tur(argumanlar[1], kapsam)
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=b_tur)
                elif arg1_sabit and not arg0_sabit:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=a_tur)
                else:
                    a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=beklenen_tur)
                    b_tur = self.cikar_tur(argumanlar[1], kapsam, beklenen_tur=beklenen_tur)

                a_tam_mi = a_tur in SISTEM_TAMSAYI_TURLERI or a_tur == "boyut"
                b_tam_mi = b_tur in SISTEM_TAMSAYI_TURLERI or b_tur == "boyut"

                if not a_tam_mi:
                    self.hata_ekle(
                        f"'{islev_adi}' işlemi yalnızca tam sayı türleriyle yapılabilir; '{a_tur}' verildi.",
                        satir=argumanlar[0].satir, sutun=argumanlar[0].sutun
                    )
                if not b_tam_mi:
                    self.hata_ekle(
                        f"'{islev_adi}' işlemi yalnızca tam sayı türleriyle yapılabilir; '{b_tur}' verildi.",
                        satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                    )
                if not (a_tam_mi and b_tam_mi):
                    dugum.statik_tur = "hata"
                    return "hata"

                ortak, d1, d2 = ortak_aritmetik_turu(a_tur, b_tur)
                if ortak is None or (ortak not in SISTEM_TAMSAYI_TURLERI and ortak != "boyut"):
                    self.hata_ekle(
                        f"'{a_tur}' ile '{b_tur}' türleri doğrudan birlikte kullanılamaz; ikisi de ötekinin bütün değerlerini tutamaz.",
                        satir=dugum.satir, sutun=dugum.sutun,
                        ipucu=f"Birini açıkça dönüştür: {islev_adi}(...)"
                    )
                    dugum.statik_tur = a_tur
                    return a_tur

                if d1:
                    argumanlar[0].ortuk_donusum = d1
                if d2:
                    argumanlar[1].ortuk_donusum = d2
                dugum.statik_tur = ortak
                return ortak

            if islev_norm in ("bit_değil", "bit_degil"):
                if len(argumanlar) != 1:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 1 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=beklenen_tur)
                a_tam_mi = a_tur in SISTEM_TAMSAYI_TURLERI or a_tur == "boyut"
                if not a_tam_mi:
                    self.hata_ekle(
                        f"'{islev_adi}' işlemi yalnızca tam sayı türleriyle yapılabilir; '{a_tur}' verildi.",
                        satir=argumanlar[0].satir, sutun=argumanlar[0].sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                dugum.statik_tur = a_tur
                return a_tur

            if islev_norm in ("sola_kaydır", "sola_kaydir", "sağa_kaydır", "saga_kaydir"):
                if len(argumanlar) != 2:
                    self.hata_ekle(
                        f"'{islev_adi}' işlevi 2 argüman bekliyor, {len(argumanlar)} verildi.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                    dugum.statik_tur = "hata"
                    return "hata"
                a_tur = self.cikar_tur(argumanlar[0], kapsam, beklenen_tur=beklenen_tur)
                n_tur = self.cikar_tur(argumanlar[1], kapsam)
                a_tam_mi = a_tur in SISTEM_TAMSAYI_TURLERI or a_tur == "boyut"
                n_tam_mi = n_tur in SISTEM_TAMSAYI_TURLERI or n_tur == "boyut"
                if not a_tam_mi:
                    self.hata_ekle(
                        f"'{islev_adi}' işlemi yalnızca tam sayı türleriyle yapılabilir; '{a_tur}' verildi.",
                        satir=argumanlar[0].satir, sutun=argumanlar[0].sutun
                    )
                if not n_tam_mi:
                    self.hata_ekle(
                        f"Kaydırma miktarı tam sayı türünde olmalıdır; '{n_tur}' verildi.",
                        satir=argumanlar[1].satir, sutun=argumanlar[1].sutun
                    )
                if not (a_tam_mi and n_tam_mi):
                    dugum.statik_tur = "hata"
                    return "hata"

                w = 8 if "8" in a_tur or a_tur == "bayt" else (16 if "16" in a_tur else (32 if "32" in a_tur else 64))
                s2 = sabit_deger_hesapla(argumanlar[1])
                if isinstance(s2, tuple) and not s2[1]:
                    n_sabit = s2[0]
                    if n_sabit < 0 or n_sabit >= w:
                        self.hata_ekle(
                            f"Geçersiz kaydırma miktarı: {n_sabit}. '{a_tur}' ({w} bit) için kaydırma miktarı 0 .. {w - 1} aralığında olmalı.",
                            satir=argumanlar[1].satir, sutun=argumanlar[1].sutun,
                            ipucu="Kaydırma miktarını türün bit genişliği içinde tut."
                        )
                dugum.statik_tur = a_tur
                return a_tur

            for arg in argumanlar:
                if isinstance(arg, AdliArgumanDugumu):
                    self.cikar_tur(arg.deger, kapsam)
                else:
                    self.cikar_tur(arg, kapsam)

            don = y_bilgi.get("donus", "yok")
            dugum.statik_tur = don
            return don

        sembol = kapsam.bul(islev_adi)
        acik_tur_arglar = list(getattr(dugum, "tur_argumanlari", None) or [])

        if isinstance(sembol, GenelIslevSembolu):
            if acik_tur_arglar:
                tur_arglari = self._genel_tur_argumanlarini_coz(
                    sembol, acik_tur_arglar, kapsam, dugum=dugum, hata_ver=True, kalip_mi=False
                )
            else:
                tur_arglari = self._genel_tur_cikar(
                    sembol,
                    list(sembol.dugum.parametreler),
                    dict(sembol.dugum.parametre_turleri),
                    argumanlar,
                    kapsam,
                    beklenen_tur=beklenen_tur,
                    donus_turu=sembol.dugum.donus_turu,
                    kalip_mi=False,
                    cagri_dugumu=dugum,
                )
            if tur_arglari is None:
                for arg in argumanlar:
                    self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                if hedef_dugum:
                    hedef_dugum.statik_tur = "hata"
                dugum.statik_tur = "hata"
                return "hata"
            somut_f = self._genel_islev_somutlastir(sembol, tur_arglari, cagri_dugumu=dugum)
            if somut_f is None:
                if hedef_dugum:
                    hedef_dugum.statik_tur = "hata"
                dugum.statik_tur = "hata"
                return "hata"
            sembol = somut_f
            islev_adi = somut_f.ad
            if isinstance(dugum.hedef, DegiskenDugumu):
                dugum.hedef.ad = somut_f.ad
            elif isinstance(dugum.hedef, NitelikErisimDugumu):
                dugum.hedef.nitelik = somut_f.ad
            dugum.orijinal_tur_argumanlari = acik_tur_arglar
            dugum.tur_argumanlari = []
            dugum.monomorf_hedef = somut_f.ad

        elif isinstance(sembol, GenelKalipSembolu):
            if acik_tur_arglar:
                tur_arglari = self._genel_tur_argumanlarini_coz(
                    sembol, acik_tur_arglar, kapsam, dugum=dugum, hata_ver=True, kalip_mi=True
                )
            else:
                kur_m = next((m for m in sembol.dugum.metotlar if m.ad == "kur"), None)
                if kur_m is not None:
                    p_adlar = [p for idx, p in enumerate(kur_m.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                    p_turler = {p: kur_m.parametre_turleri.get(p) for p in p_adlar}
                else:
                    p_adlar = []
                    p_turler = {}
                    for alan in sembol.dugum.alanlar:
                        a_ad = getattr(alan, "ad", None)
                        if a_ad:
                            p_adlar.append(a_ad)
                            p_turler[a_ad] = getattr(alan, "tur", None)
                tur_arglari = self._genel_tur_cikar(
                    sembol,
                    p_adlar,
                    p_turler,
                    argumanlar,
                    kapsam,
                    beklenen_tur=beklenen_tur,
                    donus_turu=None,
                    kalip_mi=True,
                    cagri_dugumu=dugum,
                )
            if tur_arglari is None:
                for arg in argumanlar:
                    self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                if hedef_dugum:
                    hedef_dugum.statik_tur = "hata"
                dugum.statik_tur = "hata"
                return "hata"
            somut_k = self._genel_kalip_somutlastir(sembol, tur_arglari, cagri_dugumu=dugum)
            if somut_k is None:
                if hedef_dugum:
                    hedef_dugum.statik_tur = "hata"
                dugum.statik_tur = "hata"
                return "hata"
            sembol = somut_k
            somut_kisa = somut_k.ad.split(".", 1)[1] if "." in somut_k.ad else somut_k.ad
            islev_adi = somut_kisa
            if isinstance(dugum.hedef, DegiskenDugumu):
                dugum.hedef.ad = somut_kisa
            elif isinstance(dugum.hedef, NitelikErisimDugumu):
                dugum.hedef.nitelik = somut_kisa
            dugum.orijinal_tur_argumanlari = acik_tur_arglar
            dugum.tur_argumanlari = []
            dugum.monomorf_hedef = somut_k.ad

        elif acik_tur_arglar and isinstance(sembol, (IslevSembolu, KalipSembolu)):
            tur_et = "kalıp" if isinstance(sembol, KalipSembolu) else "işlev"
            self.hata_ekle(
                f"'{islev_adi}' genel bir {tur_et} değil; tür argümanı alamaz.",
                satir=dugum.satir, sutun=dugum.sutun
            )

        if isinstance(sembol, IslevSembolu):
            if hedef_dugum: hedef_dugum.statik_tur = "işlev"

            # D3 Küresel çakışma kuralı
            written = self.gecisli_kuresel_yazma.get(sembol.ad, set())
            for arg in argumanlar:
                arg_val = arg.deger if isinstance(arg, AdliArgumanDugumu) else arg
                kok_arg = self._ifade_koku(arg_val)
                if kok_arg and kok_arg in self.kuresel_dbt_adlari and kok_arg in written:
                    self.hata_ekle(
                        f"'{kok_arg}' hem argüman olarak veriliyor hem de çağrılan işlev içinde değiştiriliyor.",
                        satir=arg_val.satir, sutun=arg_val.sutun
                    )

            self._cagri_argumanlarini_bagla_ve_denetle(
                cagri_dugumu=dugum,
                hedef_adi=islev_adi,
                hedef_turu_etiketi="işlev",
                param_adlari=list(sembol.parametreler),
                param_turleri=dict(sembol.parametre_turleri),
                varsayilanlar=dict(sembol.varsayilanlar),
                param_degisir=dict(getattr(sembol, "parametre_degisir", {}) or {}),
                ham_argumanlar=argumanlar,
                kapsam=kapsam,
            )

            donus = sembol.donus_turu
            if not donus or donus == "yok":
                if deger_olarak:
                    self.hata_ekle(
                        f"Sistem kipinde değer döndürmeyen '{islev_adi}' işlevinin sonucu bir değer olarak kullanılamaz.",
                        satir=dugum.satir, sutun=dugum.sutun
                    )
                dugum.statik_tur = "yok"
                return "yok"
            dugum.statik_tur = donus
            return donus

        elif isinstance(sembol, KalipSembolu):
            if hedef_dugum: hedef_dugum.statik_tur = "kalıp"
            alan_sirasi = []
            alan_sozlugu = {}
            alan_varsayilanlari = {}
            for alan in sembol.alanlar:
                a_ad = getattr(alan, 'ad', None) or (alan.hedef.ad if hasattr(alan, 'hedef') and hasattr(alan.hedef, 'ad') else None)
                a_tur = self._kalip_alan_turu(sembol, alan, kapsam) if getattr(alan, 'tur', None) else None
                if a_ad:
                    alan_sirasi.append((a_ad, a_tur))
                    alan_sozlugu[a_ad] = a_tur
                    if getattr(alan, 'deger', None) is not None:
                        alan_varsayilanlari[a_ad] = alan.deger

            kur_metot = sembol.metotlar.get("kur")
            if kur_metot:
                param_adlari = [p for idx, p in enumerate(kur_metot.parametreler) if not (idx == 0 and p in ("bu", "kendisi"))]
                coz_p = getattr(kur_metot, "cozulmus_param_turleri", {}) or {}
                param_turleri = {}
                for p_adi in param_adlari:
                    if p_adi in coz_p and coz_p[p_adi]:
                        param_turleri[p_adi] = coz_p[p_adi]
                    else:
                        p_tur = kur_metot.parametre_turleri.get(p_adi)
                        param_turleri[p_adi] = self._tur_coz(self.tur_metni(p_tur), kapsam) if p_tur else alan_sozlugu.get(p_adi)
                self._cagri_argumanlarini_bagla_ve_denetle(
                    cagri_dugumu=dugum,
                    hedef_adi=sembol.ad,
                    hedef_turu_etiketi="kurucu",
                    param_adlari=param_adlari,
                    param_turleri=param_turleri,
                    varsayilanlar=getattr(kur_metot, "varsayilanlar", {}) or {},
                    param_degisir=getattr(kur_metot, "parametre_degisir", {}) or {},
                    ham_argumanlar=argumanlar,
                    kapsam=kapsam,
                    kurucu_kalip_adi=sembol.ad,
                )
            else:
                param_adlari = [a_ad for a_ad, _ in alan_sirasi]
                self._cagri_argumanlarini_bagla_ve_denetle(
                    cagri_dugumu=dugum,
                    hedef_adi=sembol.ad,
                    hedef_turu_etiketi="kalıp",
                    param_adlari=param_adlari,
                    param_turleri=alan_sozlugu,
                    varsayilanlar=alan_varsayilanlari,
                    param_degisir={},
                    ham_argumanlar=argumanlar,
                    kapsam=kapsam,
                    kurucu_kalip_adi=sembol.ad,
                )

            dugum.statik_tur = sembol.ad
            return sembol.ad

        if islev_adi in _YERLESIK_ADLAR or islev_norm in _YERLESIK_ADLAR:
            self.hata_ekle(
                f"'{islev_adi}' yerleşiği sistem kipinde desteklenmiyor.",
                satir=dugum.satir, sutun=dugum.sutun,
                # Eğitim kipindeki 'yaz' sistem kipinde yok (sistem kipi donduruldu; orada ekrana yalnız 'yazdır' yazar)
                ipucu="Sistem kipinde ekrana yazmak için yazdır(...) kullan." if islev_norm == "yaz" else None,
            )
            dugum.statik_tur = "hata"
            return "hata"

        kok = ortaklik_koku(islev_adi)
        if kok is not None:
            kok_norm = turkce_kucuk(kok)
            kok_sem = kapsam.bul(kok)
            if (
                isinstance(kok_sem, (IslevSembolu, KalipSembolu, GenelIslevSembolu, GenelKalipSembolu))
                or kok_norm in SISTEM_YERLESIKLERI
                or kok in SISTEM_YERLESIKLERI
                or kok in _YERLESIK_ADLAR
                or kok_norm in _YERLESIK_ADLAR
            ):
                for arg in argumanlar:
                    self.cikar_tur(arg.deger if isinstance(arg, AdliArgumanDugumu) else arg, kapsam)
                self.hata_ekle(
                    SISTEM_ORTAKLIK_HATA_MESAJI,
                    satir=dugum.satir, sutun=dugum.sutun,
                    ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                )
                dugum.statik_tur = "hata"
                return "hata"

        self.hata_ekle(
            f"'{islev_adi}' adında bir değişken ya da işlev tanımlanmamış.",
            satir=dugum.satir, sutun=dugum.sutun,
            ipucu=en_yakin_oner(islev_adi, kapsam.tum_gorunur_adlar())
        )
        dugum.statik_tur = "hata"
        return "hata"

    def _cagri_argumanlarini_bagla_ve_denetle(
        self,
        cagri_dugumu,
        hedef_adi,
        hedef_turu_etiketi,
        param_adlari,
        param_turleri,
        varsayilanlar,
        param_degisir,
        ham_argumanlar,
        kapsam,
        metot_alici=None,
        metot_degistiriyor=False,
        kurucu_kalip_adi=None,
    ):
        """
        Sistem kipinde işlev, metot ve kalıp kurucusu çağrılarında:
        - Konumsal, adlı ve Türkçe hal ekli argümanları (hal_eki_parametre_esle) serbest sırada eşler.
        - Eksik zorunlu argümanları, fazla argümanları, bilinmeyen adlı argümanları ve çift atamaları denetler.
        - 'değişir' parametrelerde sol-değer, değiştirilebilirlik ve ayrık hedef (takma ad) kurallarını denetler.
        """
        baglanan = {}  # p_adi -> (arg_val, arg_dugum)
        fazla_konumsal = False
        adli_goruldu = False

        for idx, arg in enumerate(ham_argumanlar):
            if isinstance(arg, AdliArgumanDugumu):
                adli_goruldu = True
                p_adi = hal_eki_parametre_esle(arg.ad, param_adlari)
                if p_adi is None:
                    if hedef_turu_etiketi == "kalıp":
                        self.hata_ekle(
                            f"'{hedef_adi}' kalıbında '{arg.ad}' adında bir alan yok.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                    elif hedef_turu_etiketi == "kurucu":
                        self.hata_ekle(
                            f"'{hedef_adi}' kurucusunda '{arg.ad}' adında bir parametre yok.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                    elif hedef_turu_etiketi == "metot":
                        self.hata_ekle(
                            f"'{hedef_adi}' metodunda '{arg.ad}' adında bir parametre yok.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                    else:
                        self.hata_ekle(
                            f"'{hedef_adi}' işlevinde '{arg.ad}' adında bir parametre yok.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                    self.cikar_tur(arg.deger, kapsam)
                else:
                    arg.cozulmus_parametre = p_adi
                    if p_adi in baglanan:
                        self.hata_ekle(
                            f"'{hedef_adi}' çağrısında '{p_adi}' parametresine birden fazla değer verildi.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                        self.cikar_tur(arg.deger, kapsam, beklenen_tur=param_turleri.get(p_adi))
                    else:
                        baglanan[p_adi] = (arg.deger, arg)
            else:
                if idx < len(param_adlari):
                    p_adi = param_adlari[idx]
                    if p_adi in baglanan:
                        self.hata_ekle(
                            f"'{hedef_adi}' çağrısında '{p_adi}' parametresine birden fazla değer verildi.",
                            satir=arg.satir, sutun=arg.sutun
                        )
                        self.cikar_tur(arg, kapsam, beklenen_tur=param_turleri.get(p_adi))
                    else:
                        baglanan[p_adi] = (arg, arg)
                else:
                    fazla_konumsal = True
                    self.cikar_tur(arg, kapsam)

        etiket_soz = {
            "işlev": "işlevi",
            "metot": "metodu",
            "kurucu": "kurucusu",
            "kalıp": "kalıbı",
        }.get(hedef_turu_etiketi, "işlevi")

        zorunlu_paramlar = [
            p for p in param_adlari
            if p not in varsayilanlar or bool(param_degisir.get(p, False))
        ]
        eksik_paramlar = [p for p in zorunlu_paramlar if p not in baglanan]

        if fazla_konumsal or len(ham_argumanlar) > len(param_adlari):
            self.hata_ekle(
                f"'{hedef_adi}' {etiket_soz} {len(param_adlari)} argüman bekliyor, {len(ham_argumanlar)} verildi.",
                satir=cagri_dugumu.satir, sutun=cagri_dugumu.sutun
            )
        elif eksik_paramlar:
            self.hata_ekle(
                f"'{hedef_adi}' {etiket_soz} {len(zorunlu_paramlar)} argüman bekliyor, {len(baglanan)} verildi ('{eksik_paramlar[0]}' eksik).",
                satir=cagri_dugumu.satir, sutun=cagri_dugumu.sutun
            )

        # Tür, 'değişir' sol-değer ve DBT tazelik denetimleri
        for p_adi in param_adlari:
            if p_adi not in baglanan:
                continue
            arg_val, _arg_dugum = baglanan[p_adi]
            p_tur = param_turleri.get(p_adi)
            is_deg = bool(param_degisir.get(p_adi, False))
            arg_tur = self.cikar_tur(arg_val, kapsam, beklenen_tur=p_tur)

            if is_deg:
                # 'değişir' parametrede örtük genişletme/kesit dönüşümü yapılamaz; birebir tür eşleşmesi gerekir
                if p_tur and arg_tur != "hata" and kanonik_tur_adi(arg_tur) != kanonik_tur_adi(p_tur):
                    self.hata_ekle(
                        f"'{hedef_adi}' {etiket_soz}nin 'değişir' '{p_adi}' parametresi '{p_tur}' türünde, fakat '{arg_tur}' türünde hedef verdin.",
                        satir=arg_val.satir, sutun=arg_val.sutun
                    )
                if hasattr(arg_val, "ortuk_donusum"):
                    arg_val.ortuk_donusum = None

                # Sol-değer ve değiştirilebilirlik denetimi
                kok_d, kok_sem = self.kok_sembol(arg_val, kapsam)
                if not isinstance(arg_val, (DegiskenDugumu, IndeksErisimDugumu, NitelikErisimDugumu)) or kok_sem is None:
                    self.hata_ekle(
                        f"'{hedef_adi}' {etiket_soz}nin 'değişir' '{p_adi}' parametresine yalnızca değiştirilebilir bir değişken, dizi elemanı veya kalıp alanı verilebilir; geçici değer verilemez.",
                        satir=arg_val.satir, sutun=arg_val.sutun
                    )
                else:
                    # Ara düğümlerde kesit veya sözlük/metin kontrolü
                    kesit_mi = False
                    cur = arg_val
                    while isinstance(cur, (IndeksErisimDugumu, NitelikErisimDugumu)):
                        if isinstance(cur, IndeksErisimDugumu):
                            h_tur = getattr(cur.hedef, "statik_tur", "") or ""
                            if h_tur.startswith("kesit "):
                                kesit_mi = True
                                break
                        cur = cur.hedef
                    if kesit_mi:
                        self.hata_ekle(
                            f"kesit salt okunurdur; elemanı 'değişir' '{p_adi}' parametresine verilemez.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                    elif kok_sem.sabit:
                        self.hata_ekle(
                            f"'{kok_sem.ad}' bir sabittir; 'değişir' '{p_adi}' parametresine verilemez.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                    elif kok_sem.rol == "parametre" and not getattr(kok_sem, "degisir", False):
                        self.hata_ekle(
                            f"'{kok_sem.ad}' parametresi salt okunurdur; 'değişir' '{p_adi}' parametresine verilemez.",
                            satir=arg_val.satir, sutun=arg_val.sutun,
                            ipucu=f"'{kok_sem.ad}' parametresini de 'değişir' olarak bildirmelisin."
                        )
                    elif kok_sem.rol == "dongu":
                        self.hata_ekle(
                            f"'{kok_sem.ad}' döngü değişkeni salt okunurdur; 'değişir' '{p_adi}' parametresine verilemez.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
            else:
                if p_tur and not ortuk_donusur_mu(arg_tur, p_tur):
                    if hedef_turu_etiketi == "kalıp":
                        self.hata_ekle(
                            f"'{hedef_adi}' kalıbının '{p_adi}' alanı '{p_tur}' türünde, fakat '{arg_tur}' türünde değer atıyorsun.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                    elif hedef_turu_etiketi == "kurucu":
                        self.hata_ekle(
                            f"'{hedef_adi}' kurucusunun '{p_adi}' parametresi '{p_tur}' türünde, fakat '{arg_tur}' türünde değer verdin.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                    elif hedef_turu_etiketi == "metot":
                        self.hata_ekle(
                            f"'{hedef_adi}' metodunun '{p_adi}' parametresi '{p_tur}' türünde, fakat '{arg_tur}' türünde değer verdin.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                    else:
                        self.hata_ekle(
                            f"'{hedef_adi}' işlevinin '{p_adi}' parametresi '{p_tur}' türünde, fakat '{arg_tur}' türünde değer verdin.",
                            satir=arg_val.satir, sutun=arg_val.sutun
                        )
                elif kurucu_kalip_adi and p_tur and self.dbt_mi(p_tur, kapsam) and not self.taze_mi(arg_val, kapsam):
                    val_ad = self.ifade_metni(arg_val)
                    soz, soz_y = self.dbt_sozcukleri(p_tur)
                    self.hata_ekle(
                        f"'{val_ad}' {soz} '{p_adi}' alanına bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                        satir=arg_val.satir, sutun=arg_val.sutun,
                        ipucu=f"Kopya için: {val_ad}.kopya()"
                    )

        # Ayrık Hedef / Takma Ad Kuralı:
        # Aynı çağrıda 'değişir' bir parametreye verilen argümanın kök değişkeni,
        # aynı çağrıdaki başka herhangi bir argümanın kök değişkeniyle aynı olamaz.
        tum_bagli_arglar = []
        if metot_alici is not None:
            tum_bagli_arglar.append(("bu", metot_alici, bool(metot_degistiriyor)))
        for p_adi in param_adlari:
            if p_adi in baglanan:
                arg_val, _ = baglanan[p_adi]
                tum_bagli_arglar.append((p_adi, arg_val, bool(param_degisir.get(p_adi, False))))

        raporlanan_kokler = set()
        for i, (p_i, arg_i, deg_i) in enumerate(tum_bagli_arglar):
            if not deg_i:
                continue
            kok_i = self._ifade_koku(arg_i)
            if not kok_i or kok_i in raporlanan_kokler:
                continue
            for j, (p_j, arg_j, _deg_j) in enumerate(tum_bagli_arglar):
                if i == j:
                    continue
                kok_j = self._ifade_koku(arg_j)
                if kok_j == kok_i or kok_i in self._ifadedeki_degisken_kokleri(arg_j):
                    raporlanan_kokler.add(kok_i)
                    self.hata_ekle(
                        f"Aynı çağrıda '{kok_i}' değişkeni hem 'değişir' '{p_i}' parametresine hem de '{p_j}' argümanına verilemez (ayrık hedef / takma ad yasağı).",
                        satir=arg_i.satir, sutun=arg_i.sutun
                    )
                    break

    def _ziyaret_IfadeDeyimi(self, d, kapsam):
        tur = self.cikar_tur(d.ifade, kapsam, deger_olarak=False)
        if sonuc_turlerini_ayir(tur) is not None:
            self.hata_ekle(
                f"'{tur}' türündeki sonuç göz ardı edilemez; hatayı ele almalısın.",
                satir=d.satir, sutun=d.sutun,
                ipucu="Sonucu bir değişkene ata ya da 'olmazsa' ile aç (örn. ... olmazsa döndür)."
            )

    def _ziyaret_Sozlesme(self, d, kapsam):
        k_tur = self.cikar_tur(d.kosul, kapsam, beklenen_tur="mantık")
        if k_tur != "mantık":
            self.hata_ekle(
                f"Sistem kipinde sözleşme ('olmalı') koşulu 'mantık' türünde olmalı; '{k_tur}' verdin.",
                satir=d.kosul.satir, sutun=d.kosul.sutun,
                ipucu="Örnek: payda != 0 olmalı"
            )
        if d.mesaj is not None:
            m_tur = self.cikar_tur(d.mesaj, kapsam, beklenen_tur="metin")
            if m_tur != "metin":
                self.hata_ekle(
                    f"Sözleşme ('olmalı') iletisi 'metin' türünde olmalı; '{m_tur}' verdin.",
                    satir=d.mesaj.satir, sutun=d.mesaj.sutun,
                    ipucu='Örnek: payda != 0 olmalı "Bölen sıfır olamaz"'
                )

    def _ziyaret_HataDondur(self, d, kapsam):
        islev = kapsam.en_yakin_islev()
        if islev is None:
            self.hata_ekle(
                "'hata döndür' yalnızca bir işlevin içinde kullanılabilir.",
                satir=d.satir, sutun=d.sutun
            )
            self.cikar_tur(d.deger, kapsam)
            return
        donus_turu = getattr(islev, "donus_turu", None)
        parcalar = sonuc_turlerini_ayir(donus_turu)
        if parcalar is None:
            self.hata_ekle(
                f"'hata döndür' yalnızca dönüş türü 'Sonuç[T, H]' olan bir işlevde kullanılabilir; '{islev.ad}' işlevi '{donus_turu or 'yok'}' döndürüyor.",
                satir=d.satir, sutun=d.sutun,
                ipucu="İşlev imzasını 'Sonuç[T, H] döndürür:' biçiminde tanımla."
            )
            self.cikar_tur(d.deger, kapsam)
            return
        _, h_tur = parcalar
        d.sonuc_turu = donus_turu
        e_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=h_tur)
        if not ortuk_donusur_mu(e_tur, h_tur):
            self.hata_ekle(
                f"'{islev.ad}' işlevinin hata türü '{h_tur}', fakat '{e_tur}' türünde hata döndürüyorsun.",
                satir=d.deger.satir, sutun=d.deger.sutun
            )
        if kapsam.bolge_derinligi > 0:
            self._bolge_kacis_denetle(d.deger, e_tur, kapsam, 0, d)

    def _ziyaret_DegiskenTanim(self, d, kapsam):
        # D2 Gölgeleme ve yeniden tanımlama yasağı
        if kapsam.yerel_var_mi(d.ad):
            self.hata_ekle(
                f"'{d.ad}' adı bu kapsamda zaten tanımlı; aynı adla yeniden tanımlanamaz.",
                satir=d.satir, sutun=d.sutun
            )
        else:
            dis_sembol = kapsam.bul(d.ad)
            if dis_sembol and dis_sembol.tur != "yerleşik" and d.ad not in ("doğru", "yanlış", "dogru", "yanlis", "boş", "bos", "bu", "kendisi"):
                self.hata_ekle(
                    f"'{d.ad}' adı dış kapsamda zaten tanımlı; sistem kipinde iç blokta aynı adla yeni değişken tanımlanamaz.",
                    satir=d.satir, sutun=d.sutun
                )

        rol = "kuresel" if kapsam == self.kuresel_kapsam else "yerel"
        if d.tur:
            t_str = self.tur_metni(d.tur)
            if t_str == "herhangi":
                self.hata_ekle("Sistem kipinde 'herhangi' (dinamik tür) kullanılamaz.", satir=d.satir, sutun=d.sutun)
            elif t_str == "sayı" or tur_adi_norm(t_str) == "sayı":
                self.hata_ekle("Sistem kipinde 'sayı' türü yok; 'tam64' ya da 'gerçek64' gibi kesin bir tür seç.", satir=d.satir, sutun=d.sutun)

            bildirilen_kanonik = self._tur_coz(t_str, kapsam, dugum=d)
            self._sozluk_turu_denetle(bildirilen_kanonik, kapsam, d)
            d.statik_tur = bildirilen_kanonik
            if d.deger is not None:
                deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=bildirilen_kanonik)
                if not ortuk_donusur_mu(deger_tur, bildirilen_kanonik):
                    self.hata_ekle(
                        f"'{d.ad}' değişkenini '{t_str}' olarak bildirdin, fakat '{deger_tur}' türünde değer atıyorsun.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"Açık dönüştürme gerekebilir: {t_str}(...)"
                    )
                elif self.dbt_mi(bildirilen_kanonik, kapsam) and not self.taze_mi(d.deger, kapsam):
                    val_ad = self.ifade_metni(d.deger)
                    soz, soz_y = self.dbt_sozcukleri(bildirilen_kanonik)
                    self.hata_ekle(
                        f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"Kopya için: {val_ad}.kopya()"
                    )
            else:
                if not bildirilen_kanonik.startswith("belki "):
                    self.hata_ekle(
                        f"Sistem kipinde '{d.ad}' değişkenine ilk değer vermelisin.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"değişken {d.ad}: {t_str} = 0"
                    )

            yerel_kaynak = self._yerel_kesit_kaynagi_bul(d.deger, kapsam) if ("kesit " in bildirilen_kanonik) else None
            kapsam.tanimla(d.ad, Sembol(d.ad, tur=bildirilen_kanonik, sabit=d.sabit, dugum=d, satir=d.satir, sutun=d.sutun, rol=rol, yerel_kesit_kaynagi=yerel_kaynak, bolge_derinligi=kapsam.bolge_derinligi))
        else:
            if d.deger is not None:
                deger_tur = self.cikar_tur(d.deger, kapsam)
                if deger_tur in ("herhangi", "hata") or (isinstance(deger_tur, str) and deger_tur.startswith("modül<")):
                    self.hata_ekle(
                        f"Sistem kipinde '{d.ad}' değişkeninin türü belirlenemiyor; açık tür bildirimi yapmalısın.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"değişken {d.ad}: tam32 = ..."
                    )
                else:
                    self._sozluk_turu_denetle(deger_tur, kapsam, d)
                    if self.dbt_mi(deger_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                        val_ad = self.ifade_metni(d.deger)
                        soz, soz_y = self.dbt_sozcukleri(deger_tur)
                        self.hata_ekle(
                            f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {val_ad}.kopya()"
                        )
                d.statik_tur = deger_tur
                yerel_kaynak = self._yerel_kesit_kaynagi_bul(d.deger, kapsam) if (deger_tur and "kesit " in deger_tur) else None
                kapsam.tanimla(d.ad, Sembol(d.ad, tur=deger_tur, sabit=d.sabit, dugum=d, satir=d.satir, sutun=d.sutun, rol=rol, yerel_kesit_kaynagi=yerel_kaynak, bolge_derinligi=kapsam.bolge_derinligi))
            else:
                self.hata_ekle(
                    f"Sistem kipinde '{d.ad}' değişkeninin türü belirlenemiyor; açık tür bildirimi yapmalısın.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"değişken {d.ad}: tam32 = 0"
                )

    def _ziyaret_Atama(self, d, kapsam):
        if isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            sembol = kapsam.bul(ad)
            if sembol is None:
                self.hata_ekle(
                    f"'{ad}' adında bir değişken ya da işlev tanımlanmamış.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=en_yakin_oner(ad, kapsam.tum_gorunur_adlar())
                )
                return

            if sembol.sabit:
                self.hata_ekle(
                    f"'{ad}' bir sabittir, değeri değiştirilemez.",
                    satir=d.satir, sutun=d.sutun
                )
                return

            if sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                self.hata_ekle(
                    f"'{ad}' parametresi salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {ad}.kopya()"
                )
                return

            if sembol.rol == "dongu":
                self.hata_ekle(
                    f"'{ad}' döngü değişkeni salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {ad}.kopya()"
                )
                return

            hedef_tur = sembol.tur
            d.hedef.statik_tur = hedef_tur

            if d.islec != "=":
                if d.islec == "/=" and hedef_tur in SISTEM_TAMSAYI_TURLERI:
                    self.hata_ekle(
                        f"Bileşik atama sonucunda '{hedef_tur}' türüne 'gerçek64' atanamaz.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu="Tam bölme için x = x // 2 yaz"
                    )
                deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=hedef_tur)
                ortak, _, _ = ortak_aritmetik_turu(hedef_tur, deger_tur)
                if ortak and not ortuk_donusur_mu(ortak, hedef_tur):
                    self.hata_ekle(
                        f"Bileşik atama sonucunda '{hedef_tur}' türüne '{ortak}' atanamaz.",
                        satir=d.satir, sutun=d.sutun
                    )
            else:
                deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=hedef_tur)
                if not ortuk_donusur_mu(deger_tur, hedef_tur):
                    self.hata_ekle(
                        f"'{ad}' değişkeni '{hedef_tur}' türünde, fakat '{deger_tur}' türünde değer atıyorsun.",
                        satir=d.satir, sutun=d.sutun
                    )
                elif self.dbt_mi(hedef_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                    val_ad = self.ifade_metni(d.deger)
                    soz, soz_y = self.dbt_sozcukleri(hedef_tur)
                    self.hata_ekle(
                        f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"Kopya için: {val_ad}.kopya()"
                    )
                if hedef_tur and "kesit " in hedef_tur:
                    kaynak_kesit = self._yerel_kesit_kaynagi_bul(d.deger, kapsam)
                    if kaynak_kesit:
                        sembol.yerel_kesit_kaynagi = kaynak_kesit
                if getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                    self._bolge_kacis_denetle(d.deger, deger_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), d)

        elif isinstance(d.hedef, IndeksErisimDugumu):
            kok_d, sembol = self.kok_sembol(d.hedef, kapsam)
            if sembol and sembol.sabit:
                self.hata_ekle(
                    f"'{sembol.ad}' bir sabittir, elemanları değiştirilemez.",
                    satir=d.satir, sutun=d.sutun
                )
                return
            elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                self.hata_ekle(
                    f"'{sembol.ad}' parametresi salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                )
                return
            elif sembol and sembol.rol == "dongu":
                self.hata_ekle(
                    f"'{sembol.ad}' döngü değişkeni salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                )
                return

            dizi_tur = self.cikar_tur(d.hedef.hedef, kapsam)
            uzaklik_mi = bool(getattr(d.hedef, "uzaklik_mi", False))
            sp_s = sozluk_turlerini_ayir(dizi_tur)
            if sp_s is not None:
                if uzaklik_mi:
                    self.hata_ekle(
                        "Sözlük üzerinde 'uzaklık:' kullanılamaz; anahtar ile atama yapmalısın.",
                        satir=d.satir, sutun=d.sutun
                    )
                    self.cikar_tur(d.hedef.indeks, kapsam)
                    self.cikar_tur(d.deger, kapsam)
                    d.hedef.statik_tur = "hata"
                    return
                k_tur, v_tur = sp_s
                indeks_tur = self.cikar_tur(d.hedef.indeks, kapsam, beklenen_tur=k_tur)
                if not ortuk_donusur_mu(indeks_tur, k_tur):
                    self.hata_ekle(
                        f"Sözlük anahtarı '{k_tur}' türünde olmalı; '{indeks_tur}' verdin.",
                        satir=d.hedef.indeks.satir, sutun=d.hedef.indeks.sutun
                    )
                d.hedef.statik_tur = v_tur
                if d.islec != "=":
                    if d.islec == "/=" and v_tur in SISTEM_TAMSAYI_TURLERI:
                        self.hata_ekle(
                            f"Bileşik atama sonucunda '{v_tur}' türüne 'gerçek64' atanamaz.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu="Tam bölme için //= kullan."
                        )
                    deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=v_tur)
                    if d.islec == "+=" and v_tur == "metin" and deger_tur == "metin":
                        pass
                    else:
                        ortak, _, _ = ortak_aritmetik_turu(v_tur, deger_tur)
                        if ortak is None:
                            self.hata_ekle(
                                f"'{v_tur}' ve '{deger_tur}' türleri '{d.islec}' bileşik atamasında kullanılamaz.",
                                satir=d.satir, sutun=d.sutun
                            )
                        elif not ortuk_donusur_mu(ortak, v_tur):
                            self.hata_ekle(
                                f"Bileşik atama sonucunda '{v_tur}' türüne '{ortak}' atanamaz.",
                                satir=d.satir, sutun=d.sutun
                            )
                    if d.islec in ("/=", "//=", "%="):
                        s2 = sabit_deger_hesapla(d.deger)
                        if isinstance(s2, tuple) and s2[0] == 0:
                            self.hata_ekle(
                                "Sıfıra bölme hatası: bölen sıfır olamaz.",
                                satir=d.deger.satir, sutun=d.deger.sutun,
                                ipucu="Bölenin sıfırdan farklı bir değer olduğundan emin ol."
                            )
                else:
                    deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=v_tur)
                    if not ortuk_donusur_mu(deger_tur, v_tur):
                        self.hata_ekle(
                            f"Sözlük elemanı '{v_tur}' türünde olmalı, fakat '{deger_tur}' türünde değer atıyorsun.",
                            satir=d.satir, sutun=d.sutun
                        )
                    elif self.dbt_mi(v_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                        val_ad = self.ifade_metni(d.deger)
                        soz, soz_y = self.dbt_sozcukleri(v_tur)
                        self.hata_ekle(
                            f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {val_ad}.kopya()"
                        )
                if sembol and getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                    self._bolge_kacis_denetle(d.deger, deger_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), d)
                    self._bolge_kacis_denetle(d.hedef.indeks, indeks_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), d)
            elif dizi_tur == "metin":
                self.hata_ekle(
                    "Sistem kipinde metin doğrudan indekslenemez.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu="m.baytlar() ya da m.karakterler() kullanmalısın."
                )
                self.cikar_tur(d.hedef.indeks, kapsam)
                self.cikar_tur(d.deger, kapsam)
                d.hedef.statik_tur = "karakter"
            elif dizi_tur.startswith("kesit "):
                self.hata_ekle(
                    "kesit salt okunurdur; öğe atanamaz.",
                    satir=d.satir, sutun=d.sutun
                )
                self.cikar_tur(d.hedef.indeks, kapsam)
                self.cikar_tur(d.deger, kapsam)
                d.hedef.statik_tur = dizi_tur[6:].strip()
            elif dizi_tur.endswith(" dizisi") or re.match(r"^\d+\s+", dizi_tur):
                el_tur = dizi_tur[:-7].strip() if dizi_tur.endswith(" dizisi") else re.match(r"^\d+\s+(.+)$", dizi_tur).group(1).strip()
                indeks_tur = self.cikar_tur(d.hedef.indeks, kapsam)
                if indeks_tur not in SISTEM_TAMSAYI_TURLERI:
                    self.hata_ekle(
                        f"Dizi indeksi tam sayı olmalıdır; '{indeks_tur}' verildi.",
                        satir=d.hedef.indeks.satir, sutun=d.hedef.indeks.sutun
                    )
                d.hedef.statik_tur = el_tur
                if d.islec != "=":
                    if d.islec == "/=" and el_tur in SISTEM_TAMSAYI_TURLERI:
                        self.hata_ekle(
                            f"Bileşik atama sonucunda '{el_tur}' türüne 'gerçek64' atanamaz.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu="Tam bölme için x = x // 2 yaz"
                        )
                    deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=el_tur)
                    ortak, _, _ = ortak_aritmetik_turu(el_tur, deger_tur)
                    if ortak and not ortuk_donusur_mu(ortak, el_tur):
                        self.hata_ekle(
                            f"Bileşik atama sonucunda '{el_tur}' türüne '{ortak}' atanamaz.",
                            satir=d.satir, sutun=d.sutun
                        )
                else:
                    deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=el_tur)
                    if not ortuk_donusur_mu(deger_tur, el_tur):
                        self.hata_ekle(
                            f"Dizi elemanı '{el_tur}' türünde olmalı, fakat '{deger_tur}' türünde değer atıyorsun.",
                            satir=d.satir, sutun=d.sutun
                        )
                    elif self.dbt_mi(el_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                        val_ad = self.ifade_metni(d.deger)
                        soz, soz_y = self.dbt_sozcukleri(el_tur)
                        self.hata_ekle(
                            f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {val_ad}.kopya()"
                        )
                    if sembol and getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                        self._bolge_kacis_denetle(d.deger, deger_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), d)
            else:
                self.cikar_tur(d.hedef.indeks, kapsam)
                self.cikar_tur(d.deger, kapsam)
                d.hedef.statik_tur = "herhangi"

        elif isinstance(d.hedef, NitelikErisimDugumu):
            # Doğrudan modül değişkeni ataması: m.sayac = ... veya m.sayac += ...
            if isinstance(d.hedef.hedef, DegiskenDugumu):
                mod_sem = kapsam.bul(d.hedef.hedef.ad)
                if isinstance(mod_sem, ModulSembolu):
                    d.hedef.hedef.statik_tur = mod_sem.tur
                    uye_sem = self._modul_uye_denetle(mod_sem, d.hedef.nitelik, d)
                    if uye_sem is None:
                        self.cikar_tur(d.deger, kapsam)
                        d.hedef.statik_tur = "hata"
                        return
                    if isinstance(uye_sem, (IslevSembolu, KalipSembolu)):
                        self.hata_ekle(
                            f"'{mod_sem.ad}.{d.hedef.nitelik}' üzerine atama yapılamaz.",
                            satir=d.satir, sutun=d.sutun
                        )
                        self.cikar_tur(d.deger, kapsam)
                        d.hedef.statik_tur = "hata"
                        return
                    if uye_sem.sabit:
                        self.hata_ekle(
                            f"'{mod_sem.ad}.{d.hedef.nitelik}' bir sabittir, değeri değiştirilemez.",
                            satir=d.satir, sutun=d.sutun
                        )
                        self.cikar_tur(d.deger, kapsam)
                        d.hedef.statik_tur = uye_sem.tur
                        return
                    d.hedef.modul_uye = (mod_sem.modul, d.hedef.nitelik, uye_sem)
                    hedef_tur = uye_sem.tur
                    d.hedef.statik_tur = hedef_tur
                    if d.islec != "=":
                        if d.islec == "/=" and hedef_tur in SISTEM_TAMSAYI_TURLERI:
                            self.hata_ekle(
                                f"Bileşik atama sonucunda '{hedef_tur}' türüne 'gerçek64' atanamaz.",
                                satir=d.satir, sutun=d.sutun,
                                ipucu="Tam bölme için //= kullan."
                            )
                        deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=hedef_tur)
                        ortak, _, _ = ortak_aritmetik_turu(hedef_tur, deger_tur)
                        if ortak and not ortuk_donusur_mu(ortak, hedef_tur):
                            self.hata_ekle(
                                f"Bileşik atama sonucunda '{hedef_tur}' türüne '{ortak}' atanamaz.",
                                satir=d.satir, sutun=d.sutun
                            )
                    else:
                        deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=hedef_tur)
                        if not ortuk_donusur_mu(deger_tur, hedef_tur):
                            self.hata_ekle(
                                f"'{mod_sem.ad}.{d.hedef.nitelik}' değişkeni '{hedef_tur}' türünde, fakat '{deger_tur}' türünde değer atıyorsun.",
                                satir=d.satir, sutun=d.sutun
                            )
                        elif self.dbt_mi(hedef_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                            val_ad = self.ifade_metni(d.deger)
                            soz, soz_y = self.dbt_sozcukleri(hedef_tur)
                            self.hata_ekle(
                                f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                satir=d.satir, sutun=d.sutun,
                                ipucu=f"Kopya için: {val_ad}.kopya()"
                            )
                        if kapsam.bolge_derinligi > 0:
                            self._bolge_kacis_denetle(d.deger, deger_tur, kapsam, 0, d)
                    return

            kok_d, sembol = self.kok_sembol(d.hedef, kapsam)
            if sembol and sembol.sabit:
                self.hata_ekle(
                    f"'{sembol.ad}' bir sabittir, alanları değiştirilemez.",
                    satir=d.satir, sutun=d.sutun
                )
                return
            elif sembol and sembol.rol == "parametre" and not getattr(sembol, "degisir", False):
                self.hata_ekle(
                    f"'{sembol.ad}' parametresi salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                )
                return
            elif sembol and sembol.rol == "dongu":
                self.hata_ekle(
                    f"'{sembol.ad}' döngü değişkeni salt okunur.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = {sembol.ad}.kopya()"
                )
                return

            nesne_tur = self.cikar_tur(d.hedef.hedef, kapsam)
            if nesne_tur == "sözlük" or nesne_tur.startswith("sözlük["):
                self.hata_ekle(
                    "Sözlük alanlarına nokta ile erişilemez.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"s['{d.hedef.nitelik}'] yazmalısın."
                )
                self.cikar_tur(d.deger, kapsam)
                d.hedef.statik_tur = "herhangi"
            else:
                kalip_sembol = self._kalip_bul(nesne_tur, kapsam)
                if isinstance(kalip_sembol, KalipSembolu):
                    alan_bulundu = False
                    for alan in kalip_sembol.alanlar:
                        a_ad = getattr(alan, 'ad', None) or (alan.hedef.ad if hasattr(alan, 'hedef') and hasattr(alan.hedef, 'ad') else None)
                        if a_ad == d.hedef.nitelik:
                            alan_bulundu = True
                            a_tur = self._kalip_alan_turu(kalip_sembol, alan, kapsam)
                            d.hedef.statik_tur = a_tur
                            if d.islec != "=":
                                if d.islec == "/=" and a_tur in SISTEM_TAMSAYI_TURLERI:
                                    self.hata_ekle(
                                        f"Bileşik atama sonucunda '{a_tur}' türüne 'gerçek64' atanamaz.",
                                        satir=d.satir, sutun=d.sutun,
                                        ipucu="Tam bölme için x = x // 2 yaz"
                                    )
                                deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=a_tur)
                                ortak, _, _ = ortak_aritmetik_turu(a_tur, deger_tur)
                                if ortak and not ortuk_donusur_mu(ortak, a_tur):
                                    self.hata_ekle(
                                        f"Bileşik atama sonucunda '{a_tur}' türüne '{ortak}' atanamaz.",
                                        satir=d.satir, sutun=d.sutun
                                    )
                            else:
                                deger_tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=a_tur)
                                if not ortuk_donusur_mu(deger_tur, a_tur):
                                    self.hata_ekle(
                                        f"'{kalip_sembol.ad}' kalıbının '{d.hedef.nitelik}' alanı '{a_tur}' türünde, fakat '{deger_tur}' türünde değer atıyorsun.",
                                        satir=d.satir, sutun=d.sutun
                                    )
                                elif self.dbt_mi(a_tur, kapsam) and not self.taze_mi(d.deger, kapsam):
                                    val_ad = self.ifade_metni(d.deger)
                                    soz, soz_y = self.dbt_sozcukleri(a_tur)
                                    self.hata_ekle(
                                        f"'{val_ad}' {soz} başka bir ada bağlayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                        satir=d.satir, sutun=d.sutun,
                                        ipucu=f"Kopya için: {val_ad}.kopya()"
                                    )
                                if sembol and getattr(sembol, "bolge_derinligi", 0) < kapsam.bolge_derinligi:
                                    self._bolge_kacis_denetle(d.deger, deger_tur, kapsam, getattr(sembol, "bolge_derinligi", 0), d)
                            break
                    if not alan_bulundu:
                        self.hata_ekle(
                            f"'{kalip_sembol.ad}' kalıbında '{d.hedef.nitelik}' adında bir alan yok.",
                            satir=d.satir, sutun=d.sutun
                        )
                        self.cikar_tur(d.deger, kapsam)
                        d.hedef.statik_tur = "herhangi"
                else:
                    self.cikar_tur(d.deger, kapsam)
                    d.hedef.statik_tur = "herhangi"

    def _ziyaret_IslevTanim(self, d, kapsam):
        if getattr(d, "tur_parametreleri", None):
            return
        is_metot = kapsam.is_kalip
        kalip_adi = None
        if is_metot:
            bu_sem = kapsam.bul("bu")
            if bu_sem:
                kalip_adi = bu_sem.tur

        p_turleri = {}
        for idx, p_adi in enumerate(d.parametreler):
            if idx == 0 and is_metot and p_adi in ("bu", "kendisi"):
                if p_adi in d.parametre_turleri and d.parametre_turleri[p_adi] is not None:
                    p_turleri[p_adi] = self._tur_coz(self.tur_metni(d.parametre_turleri[p_adi]), kapsam, dugum=d)
                else:
                    p_turleri[p_adi] = kalip_adi
                continue

            if p_adi not in d.parametre_turleri or d.parametre_turleri[p_adi] is None:
                self.hata_ekle(
                    f"Sistem kipinde '{p_adi}' parametresine tür belirtmelisin.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"{p_adi}: tam32"
                )
                p_turleri[p_adi] = "herhangi"
            else:
                p_tur = self.tur_metni(d.parametre_turleri[p_adi])
                if p_tur == "herhangi":
                    self.hata_ekle("Sistem kipinde 'herhangi' (dinamik tür) kullanılamaz.", satir=d.satir, sutun=d.sutun)
                elif p_tur == "sayı" or tur_adi_norm(p_tur) == "sayı":
                    self.hata_ekle("Sistem kipinde 'sayı' türü yok; 'tam64' ya da 'gerçek64' gibi kesin bir tür seç.", satir=d.satir, sutun=d.sutun)
                coz_p = self._tur_coz(p_tur, kapsam, dugum=d)
                self._sozluk_turu_denetle(coz_p, kapsam, d)
                p_turleri[p_adi] = coz_p

        deger_donuyor = self._islev_deger_donduruyor_mu(d.govde)
        if deger_donuyor and not d.donus_turu:
            self.hata_ekle(
                f"'{d.ad}' işlevi değer döndürüyor, dönüş türü belirtmelisin.",
                satir=d.satir, sutun=d.sutun,
                ipucu=f"{d.ad}(...) tam32 döndürür:"
            )

        coz_donus = None
        if d.donus_turu:
            d_tur = self.tur_metni(d.donus_turu)
            if d_tur == "herhangi":
                self.hata_ekle("Sistem kipinde 'herhangi' (dinamik tür) kullanılamaz.", satir=d.satir, sutun=d.sutun)
            elif d_tur == "sayı" or tur_adi_norm(d_tur) == "sayı":
                self.hata_ekle("Sistem kipinde 'sayı' türü yok; 'tam64' ya da 'gerçek64' gibi kesin bir tür seç.", satir=d.satir, sutun=d.sutun)
            coz_donus = self._tur_coz(d_tur, kapsam, dugum=d)
            self._sozluk_turu_denetle(coz_donus, kapsam, d)

        d.cozulmus_param_turleri = dict(p_turleri)
        d.cozulmus_donus_turu = coz_donus
        if is_metot:
            islev_sembolu = IslevSembolu(
                ad=d.ad,
                parametreler=d.parametreler,
                govde=d.govde,
                varsayilanlar=d.varsayilanlar,
                donus_turu=coz_donus,
                parametre_turleri=dict(p_turleri),
                satir=d.satir,
                sutun=d.sutun,
                parametre_degisir=getattr(d, "parametre_degisir", {})
            )
        else:
            islev_sembolu = kapsam.bul(d.ad)
            if isinstance(islev_sembolu, IslevSembolu):
                islev_sembolu.parametre_turleri = dict(p_turleri)
                islev_sembolu.donus_turu = coz_donus
        islev_kapsami = Kapsam(parent=kapsam, is_islev=True, islev_sembolu=islev_sembolu)

        p_degisir = getattr(d, "parametre_degisir", {}) or {}
        for idx, p_adi in enumerate(d.parametreler):
            p_tur = p_turleri.get(p_adi, "herhangi")
            rol = "bu" if (idx == 0 and is_metot and p_adi in ("bu", "kendisi")) else "parametre"
            is_deg = bool(p_degisir.get(p_adi, False))
            islev_kapsami.tanimla(p_adi, Sembol(p_adi, tur=p_tur, satir=d.satir, sutun=d.sutun, rol=rol, degisir=is_deg))

        # Varsayılan parametreler parametre türüne göre denetlensin (Madde 11)
        if d.varsayilanlar:
            for p_adi, v_dugumu in d.varsayilanlar.items():
                p_tur = p_turleri.get(p_adi)
                v_tur = self.cikar_tur(v_dugumu, islev_kapsami, beklenen_tur=p_tur)
                if p_tur and not ortuk_donusur_mu(v_tur, p_tur):
                    self.hata_ekle(
                        f"'{d.ad}' işlevinin '{p_adi}' parametresinin varsayılan değeri '{p_tur}' türünde olmalı, fakat '{v_tur}' verildi.",
                        satir=v_dugumu.satir, sutun=v_dugumu.sutun
                    )

        self._blok_ziyaret(d.govde, islev_kapsami)

    def _ziyaret_Dondur(self, d, kapsam):
        islev_sembolu = kapsam.en_yakin_islev()
        if d.deger:
            beklenen = getattr(islev_sembolu, "donus_turu", None) if islev_sembolu else None
            tur = self.cikar_tur(d.deger, kapsam, beklenen_tur=beklenen)
            if beklenen and beklenen != "yok":
                if not ortuk_donusur_mu(tur, beklenen):
                    self.hata_ekle(
                        f"'{islev_sembolu.ad if islev_sembolu else 'işlev'}' işlevi '{beklenen}' döndürmeli; '{tur}' döndürüyorsun.",
                        satir=d.satir, sutun=d.sutun
                    )
            # B2: Yerel sabit boyutlu diziden (N T) veya yerel diziden üretilen kesit görünümünün
            # veya yerel bir diziye bağlı kesit değişkeninin döndürülmesini reddet.
            if (tur and "kesit " in tur) or (beklenen and "kesit " in beklenen):
                yerel_kaynak = self._yerel_kesit_kaynagi_bul(d.deger, kapsam)
                if yerel_kaynak:
                    self.hata_ekle(
                        f"Yerel '{yerel_kaynak}' dizisinden üretilen 'kesit' görünümü işlevden dışarı döndürülemez; işlev bittiğinde yerel dizi geçersiz olur.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"Kesit yerine dizi döndür veya '{yerel_kaynak}.kopya()' kullan."
                    )
            # Bölge kaçış engeli (K14): arena-bağımlı değerler yerel Bölge dışına döndürülemez
            if kapsam.bolge_derinligi > 0:
                self._bolge_kacis_denetle(d.deger, tur, kapsam, 0, d)
            # T3 Dönüş Kuralı:
            if self.dbt_mi(tur, kapsam):
                if self.taze_mi(d.deger, kapsam):
                    pass
                elif isinstance(d.deger, DegiskenDugumu):
                    sem = kapsam.bul(d.deger.ad)
                    if sem and sem.rol == "yerel":
                        pass
                    elif sem and sem.rol == "parametre":
                        self.hata_ekle(
                            f"'{d.deger.ad}' parametresi doğrudan döndürülemez; iki ad aynı değeri gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {d.deger.ad}.kopya()"
                        )
                    elif sem and sem.rol == "kuresel":
                        self.hata_ekle(
                            f"'{d.deger.ad}' küresel değişkeni doğrudan döndürülemez; iki ad aynı değeri gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {d.deger.ad}.kopya()"
                        )
                    else:
                        self.hata_ekle(
                            f"'{d.deger.ad}' doğrudan döndürülemez; iki ad aynı değeri gösterirdi.",
                            satir=d.satir, sutun=d.sutun,
                            ipucu=f"Kopya için: {d.deger.ad}.kopya()"
                        )
                else:
                    val_ad = self.ifade_metni(d.deger)
                    self.hata_ekle(
                        f"'{val_ad}' doğrudan döndürülemez; iki ad aynı değeri gösterirdi.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu=f"Kopya için: {val_ad}.kopya()"
                    )

    def _ziyaret_KalipTanim(self, d, kapsam):
        if getattr(d, "tur_parametreleri", None):
            return
        kalip_sembolu = kapsam.bul(d.ad)
        kanonik_kalip_ad = kalip_sembolu.ad if isinstance(kalip_sembolu, KalipSembolu) else getattr(d, "kanonik_ad", d.ad)
        for oge in d.alanlar:
            if isinstance(oge, (DegiskenTanimDugumu, AtamaDugumu)):
                ad = oge.ad if hasattr(oge, 'ad') else (oge.hedef.ad if hasattr(oge.hedef, 'ad') else str(oge.hedef))
                tur_dugumu = getattr(oge, 'tur', None)
                if not tur_dugumu:
                    self.hata_ekle(
                        f"Sistem kipinde kalıp alanları türlü olmalıdır: '{ad}'",
                        satir=oge.satir, sutun=oge.sutun,
                        ipucu=f"{ad}: tam32 = 0"
                    )
                beklenen = self._tur_coz(self.tur_metni(tur_dugumu), kapsam, dugum=oge) if tur_dugumu else None
                if beklenen:
                    self._sozluk_turu_denetle(beklenen, kapsam, oge)
                    oge.statik_tur = beklenen
                    if isinstance(kalip_sembolu, KalipSembolu):
                        kalip_sembolu.cozulmus_alan_turleri[ad] = beklenen
                if getattr(oge, 'deger', None) is not None:
                    deger_tur = self.cikar_tur(oge.deger, kapsam, beklenen_tur=beklenen)
                    if beklenen:
                        if not ortuk_donusur_mu(deger_tur, beklenen):
                            self.hata_ekle(
                                f"'{ad}' alanı '{beklenen}' türünde, fakat '{deger_tur}' türünde değer atıyorsun.",
                                satir=oge.satir, sutun=oge.sutun
                            )
                        elif self.dbt_mi(beklenen, kapsam) and not self.taze_mi(oge.deger, kapsam):
                            val_ad = self.ifade_metni(oge.deger)
                            soz, soz_y = self.dbt_sozcukleri(beklenen)
                            self.hata_ekle(
                                f"'{val_ad}' {soz} kalıp alanı varsayılanı olarak doğrudan atayamazsın; iki ad aynı {soz_y} gösterirdi.",
                                satir=oge.satir, sutun=oge.sutun,
                                ipucu=f"Kopya için: {val_ad}.kopya()"
                            )

        kalip_kapsami = Kapsam(parent=kapsam, is_kalip=True)
        kalip_kapsami.tanimla("bu", Sembol("bu", tur=kanonik_kalip_ad, satir=d.satir, sutun=d.sutun))
        kalip_kapsami.tanimla("kendisi", Sembol("kendisi", tur=kanonik_kalip_ad, satir=d.satir, sutun=d.sutun))
        yikici_goruldu = False
        for m in d.metotlar:
            if ascii_katla(turkce_kucuk(m.ad)) == "birakilinca":
                if yikici_goruldu:
                    self.hata_ekle(
                        f"'{d.ad}' kalıbında birden fazla 'bırakılınca()' yıkıcı metodu tanımlanamaz.",
                        satir=m.satir, sutun=m.satir
                    )
                yikici_goruldu = True
                gercek_paramlar = [
                    p for idx, p in enumerate(m.parametreler)
                    if not (idx == 0 and p in ("bu", "kendisi"))
                ]
                if gercek_paramlar:
                    self.hata_ekle(
                        f"'{d.ad}.{m.ad}' yıkıcı metodu parametre alamaz.",
                        satir=m.satir, sutun=m.sutun,
                        ipucu="Yıkıcı metot parametresiz olmalıdır: işlev bırakılınca():"
                    )
                if m.donus_turu is not None and kanonik_tur_adi(self.tur_metni(m.donus_turu)) != "yok":
                    self.hata_ekle(
                        f"'{d.ad}.{m.ad}' yıkıcı metodu değer döndüremez.",
                        satir=m.satir, sutun=m.sutun,
                        ipucu="Yıkıcı metodun dönüş türü belirtilmemelidir: işlev bırakılınca():"
                    )
            p_turleri = {}
            for p_adi in m.parametreler:
                if p_adi in m.parametre_turleri and m.parametre_turleri[p_adi] is not None:
                    p_turleri[p_adi] = self._tur_coz(self.tur_metni(m.parametre_turleri[p_adi]), kapsam, dugum=m, hata_ver=False)
                else:
                    p_turleri[p_adi] = None
            donus_kanonik = self._tur_coz(self.tur_metni(m.donus_turu), kapsam, dugum=m, hata_ver=False) if m.donus_turu else None
            m.cozulmus_param_turleri = dict(p_turleri)
            m.cozulmus_donus_turu = donus_kanonik
        self._blok_ziyaret(d.metotlar, kalip_kapsami)

    def _ziyaret_Eger(self, d, kapsam):
        k_tur = self.cikar_tur(d.kosul, kapsam, beklenen_tur="mantık")
        if k_tur != "mantık":
            self.hata_ekle(
                f"Sistem kipinde koşul 'mantık' türünde olmalı; '{k_tur}' verdin.",
                satir=d.kosul.satir, sutun=d.kosul.sutun,
                ipucu="x != 0 yaz."
            )
        self._blok_ziyaret(d.govde, Kapsam(parent=kapsam))
        for d_kosul, d_govde in d.degilse_egerler:
            dk_tur = self.cikar_tur(d_kosul, kapsam, beklenen_tur="mantık")
            if dk_tur != "mantık":
                self.hata_ekle(
                    f"Sistem kipinde koşul 'mantık' türünde olmalı; '{dk_tur}' verdin.",
                    satir=d_kosul.satir, sutun=d_kosul.sutun,
                    ipucu="x != 0 yaz."
                )
            self._blok_ziyaret(d_govde, Kapsam(parent=kapsam))
        if d.degilse_govde:
            self._blok_ziyaret(d.degilse_govde, Kapsam(parent=kapsam))

    def _ziyaret_Iken(self, d, kapsam):
        k_tur = self.cikar_tur(d.kosul, kapsam, beklenen_tur="mantık")
        if k_tur != "mantık":
            self.hata_ekle(
                f"Sistem kipinde koşul 'mantık' türünde olmalı; '{k_tur}' verdin.",
                satir=d.kosul.satir, sutun=d.kosul.sutun,
                ipucu="x != 0 yaz."
            )
        self._blok_ziyaret(d.govde, Kapsam(parent=kapsam))

    def _ziyaret_OlanaKadar(self, d, kapsam):
        k_tur = self.cikar_tur(d.kosul, kapsam, beklenen_tur="mantık")
        if k_tur != "mantık":
            self.hata_ekle(
                f"Sistem kipinde koşul 'mantık' türünde olmalı; '{k_tur}' verdin.",
                satir=d.kosul.satir, sutun=d.kosul.sutun,
                ipucu="x != 0 yaz."
            )
        self._blok_ziyaret(d.govde, Kapsam(parent=kapsam))

    def _ziyaret_KezTekrarla(self, d, kapsam):
        # KezTekrarlaDugumu.adet (Madde 1a)
        tur = self.cikar_tur(d.adet, kapsam)
        if tur not in SISTEM_TAMSAYI_TURLERI:
            self.hata_ekle(
                f"Kez tekrarla döngüsünde sayı tam türünde olmalıdır; '{tur}' verdin.",
                satir=d.satir, sutun=d.sutun
            )
        self._blok_ziyaret(d.govde, Kapsam(parent=kapsam))

    def _ziyaret_SurekliTekrarla(self, d, kapsam):
        self._blok_ziyaret(d.govde, Kapsam(parent=kapsam))

    def _ziyaret_Icin(self, d, kapsam):
        # Aralık döngüsü değişkeni (R5/R6, Madde 5)
        bas_sabit = isinstance(d.baslangic, SayiDugumu)
        bit_sabit = isinstance(d.bitis, SayiDugumu)

        if bas_sabit and not bit_sabit:
            bit_tur = self.cikar_tur(d.bitis, kapsam)
            bas_tur = self.cikar_tur(d.baslangic, kapsam, beklenen_tur=bit_tur)
        elif bit_sabit and not bas_sabit:
            bas_tur = self.cikar_tur(d.baslangic, kapsam)
            bit_tur = self.cikar_tur(d.bitis, kapsam, beklenen_tur=bas_tur)
        else:
            bas_tur = self.cikar_tur(d.baslangic, kapsam)
            bit_tur = self.cikar_tur(d.bitis, kapsam)

        if bas_tur not in SISTEM_TAMSAYI_TURLERI:
            self.hata_ekle(f"Aralık başlangıcı tam sayı olmalıdır; '{bas_tur}' verildi.", satir=d.baslangic.satir, sutun=d.baslangic.sutun)
        if bit_tur not in SISTEM_TAMSAYI_TURLERI:
            self.hata_ekle(f"Aralık bitişi tam sayı olmalıdır; '{bit_tur}' verildi.", satir=d.bitis.satir, sutun=d.bitis.sutun)

        ortak, _, _ = ortak_aritmetik_turu(bas_tur, bit_tur)
        if not ortak:
            self.hata_ekle(f"Aralık uçları birbiriyle uyumsuz: '{bas_tur}' ve '{bit_tur}'.", satir=d.satir, sutun=d.sutun)
            degisken_tur = "tam64"
        else:
            degisken_tur = ortak

        if d.adim:
            adim_tur = self.cikar_tur(d.adim, kapsam, beklenen_tur=degisken_tur)
            if adim_tur not in SISTEM_TAMSAYI_TURLERI:
                self.hata_ekle(f"Aralık adımı tam sayı olmalıdır; '{adim_tur}' verildi.", satir=d.adim.satir, sutun=d.adim.sutun)

        dis_sem = kapsam.bul(d.degisken_adi)
        if dis_sem and dis_sem.tur != "yerleşik" and d.degisken_adi not in ("doğru", "yanlış", "dogru", "yanlis", "boş", "bos", "bu", "kendisi"):
            self.hata_ekle(
                f"'{d.degisken_adi}' adı dış kapsamda zaten tanımlı; sistem kipinde iç blokta aynı adla yeni değişken tanımlanamaz.",
                satir=d.satir, sutun=d.sutun
            )

        dongu_kapsami = Kapsam(parent=kapsam)
        dongu_kapsami.tanimla(d.degisken_adi, Sembol(d.degisken_adi, tur=degisken_tur, satir=d.satir, sutun=d.sutun, rol="dongu"))
        self._blok_ziyaret(d.govde, dongu_kapsami)

    def _ziyaret_Her(self, d, kapsam):
        for ad_var in (d.degisken_adi, d.degisken_adi2):
            if not ad_var: continue
            dis_sem = kapsam.bul(ad_var)
            if dis_sem and dis_sem.tur != "yerleşik" and ad_var not in ("doğru", "yanlış", "dogru", "yanlis", "boş", "bos", "bu", "kendisi"):
                self.hata_ekle(
                    f"'{ad_var}' adı dış kapsamda zaten tanımlı; sistem kipinde iç blokta aynı adla yeni değişken tanımlanamaz.",
                    satir=d.satir, sutun=d.sutun
                )

        # D3 Küresel çakışma kuralı
        kok_dizi = self._ifade_koku(d.dizi_ifadesi)
        if kok_dizi and kok_dizi in self.kuresel_dbt_adlari:
            if self._govde_kuresele_yazar_mi(d.govde, kok_dizi):
                self.hata_ekle(
                    f"'{kok_dizi}' hem döngü kaynağı hem de döngü içinde değiştiriliyor.",
                    satir=d.satir, sutun=d.sutun
                )

        dizi_tur = self.cikar_tur(d.dizi_ifadesi, kapsam)
        sp_s = sozluk_turlerini_ayir(dizi_tur)
        if sp_s is not None:
            k_tur, v_tur = sp_s
            dongu_kapsami = Kapsam(parent=kapsam)
            if d.degisken_adi2:
                dongu_kapsami.tanimla(d.degisken_adi, Sembol(d.degisken_adi, tur=k_tur, satir=d.satir, sutun=d.sutun, rol="dongu"))
                dongu_kapsami.tanimla(d.degisken_adi2, Sembol(d.degisken_adi2, tur=v_tur, satir=d.satir, sutun=d.sutun, rol="dongu"))
            else:
                dongu_kapsami.tanimla(d.degisken_adi, Sembol(d.degisken_adi, tur=k_tur, satir=d.satir, sutun=d.sutun, rol="dongu"))
            self._blok_ziyaret(d.govde, dongu_kapsami)
            return

        if dizi_tur == "metin":
            self.hata_ekle(
                "Sistem kipinde metin üzerinde doğrudan döngü kurulamaz.",
                satir=d.satir, sutun=d.sutun,
                ipucu="m.baytlar() ya da m.karakterler() üzerinde döngü kurmalısın."
            )
            eleman_turu = "karakter"
        elif dizi_tur.endswith(" dizisi"):
            eleman_turu = dizi_tur[:-7].strip()
        elif dizi_tur.startswith("kesit "):
            eleman_turu = dizi_tur[6:].strip()
        elif re.match(r"^\d+\s+", dizi_tur):
            eleman_turu = re.match(r"^\d+\s+(.+)$", dizi_tur).group(1).strip()
        else:
            eleman_turu = "herhangi"

        dongu_kapsami = Kapsam(parent=kapsam)
        if d.degisken_adi2:
            # her i, x içinde d: i sıra no (tam64), x eleman
            dongu_kapsami.tanimla(d.degisken_adi, Sembol(d.degisken_adi, tur="tam64", satir=d.satir, sutun=d.sutun, rol="dongu"))
            dongu_kapsami.tanimla(d.degisken_adi2, Sembol(d.degisken_adi2, tur=eleman_turu, satir=d.satir, sutun=d.sutun, rol="dongu"))
        else:
            dongu_kapsami.tanimla(d.degisken_adi, Sembol(d.degisken_adi, tur=eleman_turu, satir=d.satir, sutun=d.sutun, rol="dongu"))
        self._blok_ziyaret(d.govde, dongu_kapsami)

    def _ziyaret_Secim(self, d, kapsam):
        hedef_tur = self.cikar_tur(d.hedef, kapsam)
        for durum_degeri, durum_govde in d.durumlar:
            if isinstance(durum_degeri, (AralikDeseniDugumu, CokluDesenDugumu)):
                self.hata_ekle(
                    "Sistem kipinde seçimde aralık veya çoklu desen desteklenmiyor.",
                    satir=durum_degeri.satir, sutun=durum_degeri.sutun,
                    ipucu="Sistem kipinde tekil değer durumları veya 'eğer' kullan."
                )
                self._blok_ziyaret(durum_govde, Kapsam(parent=kapsam))
                continue
            durum_tur = self.cikar_tur(durum_degeri, kapsam, beklenen_tur=hedef_tur)
            uyumlu = False
            if hedef_tur == durum_tur:
                uyumlu = True
            elif (hedef_tur in SISTEM_TAMSAYI_TURLERI or hedef_tur in SISTEM_GERCEK_TURLERI) and \
                 (durum_tur in SISTEM_TAMSAYI_TURLERI or durum_tur in SISTEM_GERCEK_TURLERI):
                ortak, _, _ = ortak_aritmetik_turu(hedef_tur, durum_tur)
                if ortak:
                    uyumlu = True
            elif ortuk_donusur_mu(durum_tur, hedef_tur):
                uyumlu = True

            if not uyumlu:
                self.hata_ekle(
                    f"Seçim durumu hedef türü '{hedef_tur}' ile karşılaştırılamaz; '{durum_tur}' verildi.",
                    satir=durum_degeri.satir, sutun=durum_degeri.sutun
                )
            self._blok_ziyaret(durum_govde, Kapsam(parent=kapsam))
        if d.varsayilan:
            self._blok_ziyaret(d.varsayilan, Kapsam(parent=kapsam))

    def _modul_uye_denetle(self, mod_sem, uye_adi, dugum):
        """Modül üyesinin varlığını ve 'açık' görünürlüğünü denetler; geçerliyse sembolü döndürür."""
        mod = mod_sem.modul
        if uye_adi in mod.gizli_adlar:
            self.hata_ekle(
                f"'{mod.kisa_ad}' modülündeki '{uye_adi}' dışa açık değil; modülde 'açık' ile işaretlemelisin.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            return None
        if uye_adi not in mod.acik_adlar:
            self.hata_ekle(
                f"'{mod.kisa_ad}' modülünde '{uye_adi}' adında bir tanım yok.",
                satir=dugum.satir, sutun=dugum.sutun,
                ipucu=en_yakin_oner(uye_adi, mod.acik_adlar)
            )
            return None
        return mod.kapsam.bul(uye_adi)

    def _modul_kimlik_uret(self, kisa_ad):
        """Modül için C/Assembly güvenli ve program çapında benzersiz kimlik üretir."""
        temiz = ascii_katla(turkce_kucuk(kisa_ad))
        temiz = re.sub(r"[^a-z0-9_]", "_", temiz).strip("_") or "mod"
        if temiz[0].isdigit():
            temiz = "m_" + temiz
        sayac = self._modul_durumu["kimlik_sayaci"]
        n = sayac.get(temiz, 0) + 1
        sayac[temiz] = n
        return temiz if n == 1 else f"{temiz}_{n}"

    def _modul_yukle_ve_denetle(self, d, kapsam):
        """Sistem kipinde 'kullan \"...\" olarak m' deyimini yükler, denetler ve ad alanına bağlar."""
        d._modul_islendi = True
        if not d.takma_ad:
            if isinstance(d.hedef, MetinDugumu):
                d.hedef.statik_tur = "metin"
            self.hata_ekle(
                "Sistem kipinde modüller genel kapsama dökülemez; ad çakışmalarını önlemek için 'kullan ... olarak ...' yazmalısın.",
                satir=d.satir, sutun=d.sutun,
                ipucu='kullan "modul" olarak m'
            )
            return None

        if not isinstance(d.hedef, MetinDugumu):
            self.hata_ekle(
                "Sistem kipinde 'kullan' hedefi sabit bir modül adı/yolu olmalıdır.",
                satir=d.satir, sutun=d.sutun,
                ipucu='kullan "mat" olarak m'
            )
            return None

        d.hedef.statik_tur = "metin"
        hedef_str = d.hedef.deger.strip()

        if self.dosya_adi and self.dosya_adi not in ("<kod>", "<test>"):
            if os.path.dirname(self.dosya_adi):
                ana_dizin = os.path.dirname(os.path.abspath(self.dosya_adi))
            elif os.path.exists(self.dosya_adi):
                ana_dizin = os.path.dirname(os.path.abspath(self.dosya_adi))
            else:
                ana_dizin = os.getcwd()
        else:
            ana_dizin = os.getcwd()

        adaylar = []
        if os.path.isabs(hedef_str):
            adaylar.extend([hedef_str, hedef_str + ".bal"] if not hedef_str.endswith(".bal") else [hedef_str])
        else:
            yol1 = os.path.join(ana_dizin, hedef_str)
            if hedef_str.endswith(".bal"):
                adaylar.append(yol1)
            else:
                adaylar.extend([yol1 + ".bal", yol1])

        bulunan = None
        for y in adaylar:
            if os.path.isfile(y):
                bulunan = os.path.abspath(y)
                break

        if not bulunan:
            beklenen_dosya = hedef_str if hedef_str.endswith(".bal") else f"{hedef_str}.bal"
            self.hata_ekle(
                f"'{hedef_str}' modülü bulunamadı.",
                satir=d.satir, sutun=d.sutun,
                ipucu=f"Aranan dosya: {os.path.join(ana_dizin, beklenen_dosya)}"
            )
            return None

        kisa_ad = os.path.splitext(os.path.basename(bulunan))[0]

        # Döngüsel içe aktarım kontrolü
        yigin = self._modul_durumu["yukleniyor"]
        # Kök dosyayı da döngü kontrolüne dahil et
        kok_yol = os.path.abspath(self.dosya_adi) if (self.dosya_adi and self.dosya_adi not in ("<kod>", "<test>") and os.path.isfile(self.dosya_adi)) else None
        if not yigin and kok_yol:
            yigin.append((kok_yol, os.path.splitext(os.path.basename(kok_yol))[0]))
            kok_eklendi = True
        else:
            kok_eklendi = False

        try:
            for idx, (y_yol, _y_ad) in enumerate(yigin):
                if y_yol == bulunan:
                    zincir = " -> ".join([ad for _, ad in yigin[idx:]] + [kisa_ad])
                    self.hata_ekle(
                        f"Döngüsel modül içe aktarımı tespit edildi: {zincir}.",
                        satir=d.satir, sutun=d.sutun,
                        ipucu="Ortak tanımları ayrı bir modüle taşıyarak döngüyü kırabilirsin."
                    )
                    return None

            # Önbellekte varsa (elmas / diamond bağımlılık) doğrudan yeniden kullan
            onbellek = self._modul_durumu["onbellek"]
            if bulunan in onbellek:
                modul = onbellek[bulunan]
                if kapsam.yerel_var_mi(d.takma_ad):
                    self.hata_ekle(
                        f"'{d.takma_ad}' adı bu kapsamda zaten tanımlı; aynı adla yeniden tanımlanamaz.",
                        satir=d.satir, sutun=d.sutun
                    )
                else:
                    kapsam.tanimla(d.takma_ad, ModulSembolu(d.takma_ad, modul, satir=d.satir, sutun=d.sutun))
                self._modul_baglantilari[d.takma_ad] = modul
                d.modul = modul
                return modul

            try:
                with open(bulunan, "r", encoding="utf-8") as f:
                    mod_kaynak = f.read()
            except Exception as e:
                mesaj, ipucu = dosya_hatasi("kovanı (modülü) okunamadı", hedef_str, e)
                self.hata_ekle(mesaj, satir=d.satir, sutun=d.sutun, ipucu=ipucu)
                return None

            try:
                mod_kip, _ = kip_belirle(mod_kaynak, dosya_adi=bulunan)
            except PetekHatasi as ph:
                self.hatalar.append(ph)
                return None

            if mod_kip != "sistem":
                self.hata_ekle(
                    f"'{kisa_ad}' modülü sistem kipinde değil ('# kip: sistem' eksik); sistem kipinde eğitim modülü içe aktarılamaz.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu=f"'{os.path.basename(bulunan)}' dosyasının ilk satırına '# kip: sistem' ekle."
                )
                return None

            try:
                sc = SozcukCozumleyici(mod_kaynak, dosya_adi=bulunan)
                mod_kaynak = sc.kaynak_kod
                belirtecler = satirlari_dosyaya_bagla(sc.belirtecleri_al(), bulunan, mod_kaynak)
                ayr = SozdizimCozumleyici(belirtecler, dosya_adi=bulunan, kaynak_kod=mod_kaynak)
                mod_ast = ayr.ayristir()
            except PetekHatasi as ph:
                self.hatalar.append(ph)
                return None

            kimlik = self._modul_kimlik_uret(kisa_ad)
            yigin.append((bulunan, kisa_ad))
            try:
                alt_denetleyici = SistemDenetleyici(
                    dosya_adi=bulunan,
                    kaynak_kod=mod_kaynak,
                    _modul_durumu=self._modul_durumu,
                    _modul_kimlik=kimlik,
                )
                alt_hatalar, alt_notlar = alt_denetleyici.denetle(mod_ast)
            finally:
                yigin.pop()

            self.hatalar.extend(alt_hatalar)
            self.notlar.extend(alt_notlar)

            acik_adlar = set()
            gizli_adlar = set()
            sabit_adlar = set()
            if isinstance(mod_ast, ProgramDugumu):
                for md in mod_ast.deyimler:
                    if isinstance(md, (IslevTanimDugumu, KalipTanimDugumu, DegiskenTanimDugumu)):
                        if getattr(md, "acik", False):
                            acik_adlar.add(md.ad)
                        else:
                            gizli_adlar.add(md.ad)
                        if isinstance(md, DegiskenTanimDugumu) and md.sabit:
                            sabit_adlar.add(md.ad)

            modul = YuklenenModul(
                yol=bulunan,
                kimlik=kimlik,
                kisa_ad=kisa_ad,
                kaynak_kod=mod_kaynak,
                ast=mod_ast,
                kapsam=alt_denetleyici.kuresel_kapsam,
                acik_adlar=acik_adlar,
                gizli_adlar=gizli_adlar,
                sabit_adlar=sabit_adlar,
                bagimliliklar=alt_denetleyici._modul_baglantilari,
            )
            # Modül içindeki genel şablonlara ve modül içinde üretilmiş monomorf kayıtlara YuklenenModul nesnesini bağla
            for _s_ad, _sem in modul.kapsam.semboller.items():
                if isinstance(_sem, (GenelKalipSembolu, GenelIslevSembolu)):
                    _sem.modul_obj = modul
            for _m_key, (_md, _msem, _mobj) in list(self._modul_durumu["monomorf_kaliplar"].items()):
                if _m_key[0] == kimlik and _mobj is None:
                    self._modul_durumu["monomorf_kaliplar"][_m_key] = (_md, _msem, modul)
                    if getattr(_md, "acik", False):
                        modul.acik_adlar.add(_md.ad)
            for _m_key, (_md, _msem, _mobj) in list(self._modul_durumu["monomorf_islevler"].items()):
                if _m_key[0] == kimlik and _mobj is None:
                    self._modul_durumu["monomorf_islevler"][_m_key] = (_md, _msem, modul)
                    if getattr(_md, "acik", False):
                        modul.acik_adlar.add(_md.ad)
            onbellek[bulunan] = modul
            self._modul_durumu["topolojik"].append(modul)

            if kapsam.yerel_var_mi(d.takma_ad):
                self.hata_ekle(
                    f"'{d.takma_ad}' adı bu kapsamda zaten tanımlı; aynı adla yeniden tanımlanamaz.",
                    satir=d.satir, sutun=d.sutun
                )
            else:
                kapsam.tanimla(d.takma_ad, ModulSembolu(d.takma_ad, modul, satir=d.satir, sutun=d.sutun))
            self._modul_baglantilari[d.takma_ad] = modul
            d.modul = modul
            return modul
        finally:
            if kok_eklendi and yigin:
                yigin.pop()

    def _ziyaret_Kullan(self, d, kapsam):
        if getattr(d, "_modul_islendi", False):
            return
        if kapsam != self.kuresel_kapsam:
            self.hata_ekle(
                "Sistem kipinde 'kullan' deyimi yalnızca dosyanın üst düzeyinde kullanılabilir.",
                satir=d.satir, sutun=d.sutun
            )
            return
        self._modul_yukle_ve_denetle(d, kapsam)

    def _ziyaret_Dene(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde dene/yakala yok; hata durumlarını koşullarla denetle.",
            satir=d.satir, sutun=d.sutun
        )

    def _ziyaret_AriGorev(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde arı/kuyruk henüz yok.",
            satir=d.satir, sutun=d.sutun
        )

    def _ziyaret_KisaIslev(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde kısa işlev (=>) henüz desteklenmiyor.",
            satir=d.satir, sutun=d.sutun
        )

    def _ziyaret_ListeUretici(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde liste üretici henüz desteklenmiyor.",
            satir=d.satir, sutun=d.sutun
        )

    def _ziyaret_SozlukUretici(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde sözlük kurucu desteklenmiyor.",
            satir=d.satir, sutun=d.sutun,
            ipucu="Sistem kipinde boş sözlük açıp döngüyle doldur."
        )

    def _ziyaret_EngelliCagri(self, d, kapsam):
        self.hata_ekle(
            "Sistem kipinde çağrı engelleme eki (')ma'/'me') desteklenmiyor.",
            satir=d.satir, sutun=d.sutun,
            ipucu="Koşullu çağrı için 'eğer değil <koşul> ise:' kullan."
        )

    def _ziyaret_Kir(self, d, kapsam):
        pass

    def _ziyaret_Devam(self, d, kapsam):
        pass

    def _kaliplar_haritasi(self, kapsam):
        sonuc = dict(self._modul_durumu["kaliplar"])
        cur = kapsam
        while cur is not None:
            for ad, sem in cur.semboller.items():
                if isinstance(sem, KalipSembolu):
                    sonuc[sem.ad] = sem
                    if ad not in sonuc:
                        sonuc[ad] = sem
            cur = cur.parent
        return sonuc

    def _bilinen_temel_tur_mu(self, ad):
        k = ascii_katla(turkce_kucuk(str(ad).strip()))
        return k in {
            "tam8", "tam16", "tam32", "tam64", "tam",
            "dogal8", "dogal16", "dogal32", "dogal64", "dogal",
            "bayt", "boyut",
            "gercek32", "gercek64", "gercek",
            "mantik", "karakter", "harf", "metin", "bolge",
        }

    def _tur_gecerli_mi(self, tur_str, kapsam):
        k = self._tur_coz(tur_str, kapsam, hata_ver=False)
        if not k or k in ("hata", "herhangi", "yok"):
            return False
        if self._bilinen_temel_tur_mu(k):
            return True
        if k.startswith("belki "):
            return self._tur_gecerli_mi(k[6:].strip(), kapsam)
        if k.startswith("kesit "):
            return self._tur_gecerli_mi(k[6:].strip(), kapsam)
        if k.endswith(" dizisi"):
            return self._tur_gecerli_mi(k[:-7].strip(), kapsam)
        if sp := sonuc_turlerini_ayir(k):
            return self._tur_gecerli_mi(sp[0], kapsam) and self._tur_gecerli_mi(sp[1], kapsam)
        if sp_s := sozluk_turlerini_ayir(k):
            return self._sozluk_anahtar_turu_gecerli_mi(sp_s[0]) and self._tur_gecerli_mi(sp_s[1], kapsam)
        if m := re.match(r"^(\d+)\s+(.+)$", k):
            return self._tur_gecerli_mi(m.group(2).strip(), kapsam)
        return self._kalip_bul(k, kapsam) is not None

    def _bayt_boyutu_denetle(self, dugum, argumanlar, kapsam):
        if len(argumanlar) != 1:
            self.hata_ekle(
                f"'bayt_boyutu' 1 argüman bekliyor, {len(argumanlar)} verildi.",
                satir=dugum.satir, sutun=dugum.sutun
            )
            dugum.statik_tur = "tam64"
            dugum.hesaplanan_bayt_boyutu = 0
            return "tam64"

        arg = argumanlar[0]
        hedef_tur = None
        tur_arg_mi = False

        if isinstance(arg, TurDugumu):
            hedef_tur = self._tur_coz(self.tur_metni(arg), kapsam, dugum=arg)
            tur_arg_mi = True
            if hedef_tur != "hata" and not self._tur_gecerli_mi(hedef_tur, kapsam):
                self.hata_ekle(
                    f"'bayt_boyutu' için bilinmeyen tür: '{hedef_tur}'.",
                    satir=arg.satir, sutun=arg.sutun
                )
        elif isinstance(arg, NitelikErisimDugumu) and isinstance(arg.hedef, DegiskenDugumu) and isinstance(kapsam.bul(arg.hedef.ad), ModulSembolu):
            mod_sem = kapsam.bul(arg.hedef.ad)
            arg.hedef.statik_tur = mod_sem.tur
            uye_sem = self._modul_uye_denetle(mod_sem, arg.nitelik, arg)
            if isinstance(uye_sem, KalipSembolu):
                hedef_tur = uye_sem.ad
                arg.statik_tur = "tür"
                tur_arg_mi = True
            elif uye_sem is not None:
                hedef_tur = uye_sem.tur
                arg.statik_tur = uye_sem.tur
                tur_arg_mi = False
            else:
                hedef_tur = "hata"
                arg.statik_tur = "hata"
                tur_arg_mi = True
        elif isinstance(arg, DegiskenDugumu):
            sem = kapsam.bul(arg.ad)
            if sem is not None and not isinstance(sem, (KalipSembolu, IslevSembolu)) and sem.tur != "yerleşik":
                hedef_tur = self.cikar_tur(arg, kapsam)
                tur_arg_mi = False
            elif isinstance(sem, KalipSembolu):
                hedef_tur = sem.ad
                arg.statik_tur = "tür"
                tur_arg_mi = True
            elif self._bilinen_temel_tur_mu(arg.ad):
                hedef_tur = kanonik_tur_adi(arg.ad)
                arg.statik_tur = "tür"
                tur_arg_mi = True
            else:
                hedef_tur = self.cikar_tur(arg, kapsam)
                tur_arg_mi = False
        elif isinstance(arg, IndeksErisimDugumu) and not getattr(arg, "uzaklik_mi", False) and isinstance(arg.indeks, DegiskenDugumu):
            # bayt_boyutu(Kutu[Nokta]) veya bayt_boyutu(m.Kutu[Nokta]) gibi tek tanımlayıcılı genel tür argümanları
            genel_bas_ad = None
            if isinstance(arg.hedef, DegiskenDugumu):
                h_sem = kapsam.bul(arg.hedef.ad)
                if isinstance(h_sem, GenelKalipSembolu):
                    genel_bas_ad = arg.hedef.ad
            elif (
                isinstance(arg.hedef, NitelikErisimDugumu)
                and isinstance(arg.hedef.hedef, DegiskenDugumu)
                and isinstance(kapsam.bul(arg.hedef.hedef.ad), ModulSembolu)
            ):
                m_sem = kapsam.bul(arg.hedef.hedef.ad)
                u_sem = m_sem.modul.kapsam.bul(arg.hedef.nitelik)
                if isinstance(u_sem, GenelKalipSembolu):
                    genel_bas_ad = f"{arg.hedef.hedef.ad}.{arg.hedef.nitelik}"
            if genel_bas_ad is not None:
                hedef_tur = self._tur_coz(f"{genel_bas_ad}[{arg.indeks.ad}]", kapsam, dugum=arg)
                arg.statik_tur = "tür"
                arg.hedef.statik_tur = "tür"
                arg.indeks.statik_tur = "tür"
                if isinstance(arg.hedef, NitelikErisimDugumu):
                    arg.hedef.hedef.statik_tur = "tür"
                tur_arg_mi = True
            else:
                hedef_tur = self.cikar_tur(arg, kapsam)
                tur_arg_mi = False
        else:
            hedef_tur = self.cikar_tur(arg, kapsam)
            tur_arg_mi = False

        kaliplar = self._kaliplar_haritasi(kapsam)
        boyut, _ = tur_bayt_boyutu_ve_hizalamasi(hedef_tur, kaliplar=kaliplar)
        dugum.hesaplanan_bayt_boyutu = boyut
        dugum.bayt_boyutu_turu = hedef_tur
        dugum.bayt_boyutu_tur_mu = tur_arg_mi
        dugum.statik_tur = "tam64"
        return "tam64"

    def _arena_bagimli_tur_mu(self, tur_str, kapsam, _ziyaret=None):
        if not tur_str or tur_str in ("herhangi", "hata", "boş", "bos", "yok"):
            return False
        t = kanonik_tur_adi(tur_str)
        if t in ("metin", "sözlük", "Bölge") or t.endswith(" dizisi") or t.startswith("kesit ") or t.startswith("sözlük["):
            return True
        if t.startswith("belki "):
            return self._arena_bagimli_tur_mu(t[6:].strip(), kapsam, _ziyaret)
        sp = sonuc_turlerini_ayir(t)
        if sp is not None:
            return self._arena_bagimli_tur_mu(sp[0], kapsam, _ziyaret) or self._arena_bagimli_tur_mu(sp[1], kapsam, _ziyaret)
        m = re.match(r"^(\d+)\s+(.+)$", t)
        if m:
            return self._arena_bagimli_tur_mu(m.group(2).strip(), kapsam, _ziyaret)
        if _ziyaret is None:
            _ziyaret = set()
        if t in _ziyaret:
            return False
        sem = self._kalip_bul(t, kapsam)
        if isinstance(sem, KalipSembolu):
            yeni_z = _ziyaret | {t}
            for alan in sem.alanlar:
                a_tur = self._kalip_alan_turu(sem, alan, kapsam)
                if self._arena_bagimli_tur_mu(a_tur, kapsam, yeni_z):
                    return True
            return False
        return False

    def _bolge_icinde_olusturuldu_mu(self, dugum, kapsam, hedef_derinlik):
        """Verilen ifadenin hedef_derinlik dışındaki bir Bölge'de ayrılan arena belleğine bağlı olup olmadığını denetler."""
        if dugum is None:
            return False
        if isinstance(dugum, DegiskenDugumu):
            sem = kapsam.bul(dugum.ad)
            if sem is not None and getattr(sem, "bolge_derinligi", 0) <= hedef_derinlik:
                return False
            return True
        if isinstance(dugum, NitelikErisimDugumu):
            return self._bolge_icinde_olusturuldu_mu(dugum.hedef, kapsam, hedef_derinlik)
        if isinstance(dugum, IndeksErisimDugumu):
            return self._bolge_icinde_olusturuldu_mu(dugum.hedef, kapsam, hedef_derinlik)
        if isinstance(dugum, KosulIfadesiDugumu):
            return any(self._bolge_icinde_olusturuldu_mu(v, kapsam, hedef_derinlik) for _, v in dugum.dallar) or self._bolge_icinde_olusturuldu_mu(dugum.varsayilan, kapsam, hedef_derinlik)
        if isinstance(dugum, YoksaDugumu):
            return self._bolge_icinde_olusturuldu_mu(dugum.sol, kapsam, hedef_derinlik) or self._bolge_icinde_olusturuldu_mu(dugum.sag, kapsam, hedef_derinlik)
        if isinstance(dugum, OlmazsaDugumu):
            return self._bolge_icinde_olusturuldu_mu(dugum.sol, kapsam, hedef_derinlik) or (
                dugum.sag is not None and not isinstance(dugum.sag, HataDondurDugumu) and self._bolge_icinde_olusturuldu_mu(dugum.sag, kapsam, hedef_derinlik)
            )
        # Liste, Sözlük, Dilim, BiçimliMetin, Metin, İşlem (+), İşlevÇağrısı vb. bölge içinde üretilir
        return True

    def _bolge_kacis_denetle(self, deger_dugumu, deger_turu, kapsam, hedef_derinlik, konum_dugumu):
        if kapsam.bolge_derinligi <= hedef_derinlik:
            return
        if not self._arena_bagimli_tur_mu(deger_turu, kapsam):
            return
        if self._bolge_icinde_olusturuldu_mu(deger_dugumu, kapsam, hedef_derinlik):
            self.hata_ekle(
                "Bu değer yerel bir bellek bölgesinde (Bölge) ayrıldı; bölge kapandığında geçersiz olur.",
                satir=konum_dugumu.satir,
                sutun=konum_dugumu.sutun,
                ipucu="Bölge dışına yalnızca skaler değerler (tam, gerçek, mantık, skaler kalıp/sabit dizi) çıkarılabilir."
            )

    def _ziyaret_Suresince(self, d, kapsam):
        kaynak_tur = self.cikar_tur(d.kaynak, kapsam)
        kaynak_norm = kanonik_tur_adi(kaynak_tur)
        bolge_mi = (kaynak_norm == "Bölge")

        if not bolge_mi:
            kal_sem = self._kalip_bul(kaynak_norm, kapsam)
            if not (isinstance(kal_sem, KalipSembolu) and kal_sem.yikici_ad):
                self.hata_ekle(
                    f"'süresince' yalnızca 'Bölge' veya 'bırakılınca()' metoduna sahip bir kalıp ile kullanılabilir; '{kaynak_norm}' verildi.",
                    satir=d.satir, sutun=d.sutun,
                    ipucu="Kalıba 'işlev bırakılınca():' ekle veya 'Bölge() süresince b:' kullan."
                )
            elif not self.taze_mi(d.kaynak, kapsam):
                val_ad = self.ifade_metni(d.kaynak)
                self.hata_ekle(
                    f"'{val_ad}' kaynağı 'süresince' bloğuna doğrudan bağlanamaz; çift bırakma (double-drop) oluşurdu.",
                    satir=d.kaynak.satir, sutun=d.kaynak.sutun,
                    ipucu=f"Kaynağı doğrudan oluştur (örn. {kaynak_norm}(...) süresince {d.ad}:) veya '{val_ad}.kopya()' kullan."
                )

        # D2 gölgeleme / yeniden tanımlama denetimi
        if kapsam.yerel_var_mi(d.ad):
            self.hata_ekle(
                f"'{d.ad}' adı bu kapsamda zaten tanımlı; aynı adla yeniden tanımlanamaz.",
                satir=d.satir, sutun=d.sutun
            )
        else:
            dis_sem = kapsam.bul(d.ad)
            if dis_sem and dis_sem.tur != "yerleşik" and d.ad not in ("doğru", "yanlış", "dogru", "yanlis", "boş", "bos", "bu", "kendisi"):
                self.hata_ekle(
                    f"'{d.ad}' adı dış kapsamda zaten tanımlı; sistem kipinde iç blokta aynı adla yeni değişken tanımlanamaz.",
                    satir=d.satir, sutun=d.sutun
                )

        yeni_derinlik = kapsam.bolge_derinligi + (1 if bolge_mi else 0)
        blok_kapsam = Kapsam(parent=kapsam, bolge_derinligi=yeni_derinlik)
        blok_kapsam.tanimla(
            d.ad,
            Sembol(
                d.ad,
                tur=kaynak_norm,
                sabit=False,
                dugum=d,
                satir=d.satir,
                sutun=d.sutun,
                rol="suresince",
                bolge_derinligi=yeni_derinlik,
            )
        )
        d.kaynak_turu = kaynak_norm
        self._blok_ziyaret(d.govde, blok_kapsam)


def _guvenli_kipte_yasak_kullan(dugum):
    """Güvenli kipte (web oyun alanı) yüklenemeyecek ilk 'kullan' düğümünü döndürür; yalnız dahili 'cizim' serbesttir."""
    if isinstance(dugum, KullanDugumu):
        h = dugum.hedef
        ad = h.deger if isinstance(h, MetinDugumu) else (h.ad if isinstance(h, DegiskenDugumu) else None)
        if not (isinstance(ad, str) and ad.strip() in ("cizim", "çizim")):
            return dugum
    alt = dugum.__dict__.values() if isinstance(dugum, Dugum) else (dugum if isinstance(dugum, (list, tuple)) else ())
    for d in alt:
        if isinstance(d, (Dugum, list, tuple)):
            bulunan = _guvenli_kipte_yasak_kullan(d)
            if bulunan is not None:
                return bulunan
    return None


def sistem_kipi_calistirma_oncesi_denetle(kaynak_kod, dosya_adi="<kod>", hizli=False, ast_ver=False, guvenli_mod=False,
                                         renkli=True):
    """
    Sistem kipindeki programlar için çalıştırma öncesi statik denetim geçidi.
    renkli: iletiler ANSI renkli mi biçimlendirilsin (terminale yazan çağıran renkli_mi(akış) verir).
    guvenli_mod: web oyun alanı; 'cizim' dışındaki 'kullan' denetimden ÖNCE reddedilir (diske hiç dokunulmaz).
    Dönüş:
      ast_ver=False -> (engellendi: bool, cikti_metni: str or None, cikis_kodu: int)
      ast_ver=True  -> (engellendi: bool, cikti_metni: str or None, cikis_kodu: int, ast: Dugum or None)
    """
    try:
        kip, _ = kip_belirle(kaynak_kod, dosya_adi=dosya_adi)
    except PetekHatasi as ph:
        res = (True, ph.bicimlendir(renkli), 1)
        return (*res, None) if ast_ver else res

    if kip != "sistem":
        res = (False, None, 0)
        return (*res, None) if ast_ver else res

    if hizli:
        res = (True, "Sistem kipi şimdilik yalnızca yorumlayıcıyla çalışır; --hızlı olmadan çalıştır.", 1)
        return (*res, None) if ast_ver else res

    if guvenli_mod:
        try:
            ham_ast = SozdizimCozumleyici(
                SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi).belirtecleri_al(),
                dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
            ).ayristir()
        except PetekHatasi as ph:
            res = (True, ph.bicimlendir(renkli), 1)
            return (*res, None) if ast_ver else res
        yasak = _guvenli_kipte_yasak_kullan(ham_ast)
        if yasak is not None:
            h = yasak.hedef
            ad = h.deger if isinstance(h, MetinDugumu) else (h.ad if isinstance(h, DegiskenDugumu) else "?")
            from petek.hata import CalismaZamaniHatasi
            hata = CalismaZamaniHatasi(
                f"Web oyun alanında '{ad}' kovanı yüklenemez; yalnızca dahili \"cizim\" kovanı kullanılabilir.",
                satir=yasak.satir or None, sutun=yasak.sutun or None, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu="Kendi .bal kovanlarını bilgisayarında çalıştır: python3 ana.py program.bal",
            )
            res = (True, hata.bicimlendir(renkli), 1)
            return (*res, None) if ast_ver else res

    hatalar, notlar, ast = denetle_kaynak(kaynak_kod, dosya_adi=dosya_adi, ast_dondur=True)
    if hatalar:
        tum = sorted(notlar + hatalar, key=lambda t: (t.satir or 0, t.sutun or 0))
        metin = "\n".join(t.bicimlendir(renkli) for t in tum)
        res = (True, metin, 1)
        return (*res, None) if ast_ver else res
    else:
        uyari_metin = ("\n".join(t.bicimlendir(renkli) for t in notlar)) if notlar else None
        res = (False, uyari_metin, 0)
        return (*res, ast) if ast_ver else res


# -----------------------------------------------------------------------------
# Dışa Aktarılan Yardımcılar ve CLI Çalıştırıcısı
# -----------------------------------------------------------------------------
def denetle_kaynak(kaynak_kod, dosya_adi="<kod>", ast_dondur=False):
    """Kaynak kodu ayrıştırır ve statik denetimden geçirir. (hatalar, notlar) veya (hatalar, notlar, ast) döner."""
    try:
        kip, _ = kip_belirle(kaynak_kod, dosya_adi=dosya_adi)
    except PetekHatasi as ph:
        return ([ph], [], None) if ast_dondur else ([ph], [])

    try:
        cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_adi)
        kaynak_kod = cozumleyici.kaynak_kod
        belirtecler = cozumleyici.belirtecleri_al()
        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
        ast = ayristirici.ayristir()
    except PetekHatasi as ph:
        return ([ph], [], None) if ast_dondur else ([ph], [])

    if kip == "sistem":
        denetleyici = SistemDenetleyici(dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)
    else:
        denetleyici = Denetleyici(dosya_adi=dosya_adi, kaynak_kod=kaynak_kod)

    hatalar, notlar = denetleyici.denetle(ast)
    for b in ic_tirnak_supheleri(belirtecler):
        denetleyici.not_ekle(
            "Bu metin kapanmamış '{' ile bitiyor; {...} bölümünde metnin kendi tırnağı kullanılmış olabilir.",
            satir=b.satir, sutun=b.bitis_sutun, ipucu=IC_TIRNAK_IPUCU, seviye="uyarı"
        )
    if ast_dondur:
        return hatalar, notlar, ast
    return hatalar, notlar


def dosyalari_topla(hedefler):
    """Verilen dosya ya da dizin listesindeki tüm .bal dosyalarını bulur."""
    atlanacaklar = {".git", "__pycache__", ".venv", "venv", "node_modules", "build", "dist"}
    bulunanlar = []
    if not hedefler:
        hedefler = ["."]

    for h in hedefler:
        if os.path.isfile(h):
            if h.endswith(".bal") or not os.path.splitext(h)[1]:
                bulunanlar.append(os.path.normpath(h))
        elif os.path.isdir(h):
            for kok, dizinler, dosyalar in os.walk(h):
                dizinler[:] = sorted([d for d in dizinler if d not in atlanacaklar])
                for f in sorted(dosyalar):
                    if f.endswith(".bal"):
                        bulunanlar.append(os.path.normpath(os.path.join(kok, f)))

    tekil = []
    gorulen = set()
    for yol in bulunanlar:
        if yol not in gorulen:
            gorulen.add(yol)
            tekil.append(yol)
    return tekil


def denetle_cli(hedefler):
    """
    'petek denetle' alt komutunu yürütür.
    Hata varsa 1, yalnızca not varsa veya tertemizse 0 döndürür.
    """
    dosyalar = dosyalari_topla(hedefler)
    if not dosyalar:
        print(f"{boya('[Bilgi]', '1;33', renkli_mi(sys.stdout))} Denetlenecek .bal dosyası bulunamadı.")
        return 0

    toplam_hata = 0
    toplam_not = 0
    tum_tanilamalar = []

    for dosya_yolu in dosyalar:
        try:
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                kaynak_kod = f.read()
        except Exception as e:
            print(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', dosya_yolu, e, renkli_mi())}", file=sys.stderr)
            toplam_hata += 1
            continue

        hatalar, notlar = denetle_kaynak(kaynak_kod, dosya_adi=dosya_yolu)
        toplam_not += len(notlar)
        toplam_hata += len(hatalar)
        dosya_tanilamalari = sorted(notlar + hatalar, key=lambda t: (t.satir or 0, t.sutun or 0))
        tum_tanilamalar.extend(dosya_tanilamalari)

    # Bütün tanılamalar sırayla basılsın
    cikis_akisi = sys.stderr if toplam_hata > 0 else sys.stdout
    for t in tum_tanilamalar:
        print(t.bicimlendir(renkli_mi(cikis_akisi)), file=cikis_akisi)
    cikis_akisi.flush()

    # Özet satırı en sonda gelsin
    if toplam_hata == 0:
        if toplam_not == 0:
            print(f"{boya('✓ Denetim: hata yok', '1;32', renkli_mi(sys.stdout))}")
        else:
            print(f"{boya(f'✓ Denetim: hata yok, {toplam_not} not', '1;32', renkli_mi(sys.stdout))}")
        sys.stdout.flush()
        return 0
    else:
        not_eki = f", {toplam_not} not" if toplam_not > 0 else ""
        hata_kelimesi = "hata" if toplam_hata == 1 else "hata"
        print(f"{boya(f'✗ {toplam_hata} {hata_kelimesi}{not_eki}', '1;31', renkli_mi())}", file=sys.stderr)
        sys.stderr.flush()
        return 1
