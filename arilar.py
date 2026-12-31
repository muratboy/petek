"""
Derleme hattı: işçi arılar ve kuyruk ('petek derle').

'arı başlat f(x)', arı_başlat(f, x) ve petek_kuyruğu() tür çıkarımının ve C üretecinin tanıdığı yapılara indirilir: arı ile
kuyruk, Petek'le yazılmış iki gizli kalıbın ($Arı, $Kuyruk) nesnesidir; her 'arı başlat' yeri de bir gizli işlevin ($arıN)
çağrısı olur. İşlev, çağrının hedefini ve argümanlarını parametre olarak alır (yorumlayıcıdaki gibi arıyı başlatan yanda
hesaplanırlar), çağrının kendisini '=>' içinde arıya bırakır:

    işlev $arı1($d0, $d1)
        $a = $Arı("kare")
        p_ari_ucur($a, () => $a.$yerleştir(kare($d0, $d1)))
        döndür $a

Hedefi değer olan çağrıda (arı başlat f(x), arı başlat x.kare()) ilk argüman p_ari_hedefi(f)'dir: çağrılamayan hedef,
yorumlayıcıdaki gibi arı başlamadan ve argümanlar hesaplanmadan bildirilir.

Böylece sonucun türü, varsayılan ve adlı argümanlar, hata yerleri, karışık türler ve çalışma anı değerleri için ayrı bir
düzenek gerekmez. İş parçacıkları C çalışma zamanındadır (c_arka_uc.C_ARILAR); CYardimcisiDugumu onun çağrısıdır.
"""

import copy
import re

from petek.ayristirici import (
    AdliArgumanDugumu, AriGorevDugumu, AtamaDugumu, BosDugumu, DegiskenDugumu, DegiskenTanimDugumu, DeneDugumu, DondurDugumu,
    Dugum, EngelliCagriDugumu, HerDugumu, IcinDugumu, IfadeDeyimiDugumu, IslevCagrisiDugumu, IslevTanimDugumu, KalipTanimDugumu,
    KisaIslevDugumu, KosulIfadesiDugumu, ListeUreticiDugumu, MantikDugumu, MetinDugumu, NitelikErisimDugumu, OlmazsaDugumu,
    ProgramDugumu, SayiDugumu, SozlukUreticiDugumu,
)
from petek.calisma import _dugum_alanlari, hal_eki_parametre_esle

# Gizli kodun hataları, onu çağıran satırda görünür (c_arka_uc.P_CAGRI_YERI)
CAGRI_YERI = -1
# arı_başlat(f, x) çağrısının yeri belli olmayan hatası (yanlış sayıda argüman), sonucu bekleyen satırda görünür
BEKLE_YERI = -2

ARI, KUYRUK = "$Arı", "$Kuyruk"

# gizli_ad -> $ad: kullanıcının yazamayacağı adlar. p_… : C yardımcısı.
_KAYNAK = '''
kalıp gizli_Arı
    gizli_ad = ""
    gizli_no = 0
    gizli_getiri = []

    işlev gizli_yerleştir(x)
        bu.gizli_getiri = [x]
        döndür 0

    işlev gizli_bekle()
        p_ari_bekle(bu.gizli_no, p_ari_suresi(boş))
        döndür bu.gizli_getiri[0]

    işlev bekle(zaman_aşımı = boş)
        p_ari_bekle(bu.gizli_no, p_ari_suresi(zaman_aşımı)) ise
            döndür bu.gizli_getiri[0]
        döndür boş

    işlev bitti_mi()
        döndür p_ari_bitti(bu.gizli_no)

    işlev sonuç()
        p_ari_sonuclu(bu.gizli_no) ise
            döndür bu.gizli_getiri[0]
        döndür boş

kalıp gizli_Kuyruk
    gizli_göz = 0
    gizli_öğeler = []
    gizli_baş = 0

    işlev koy(değer)
        bu.gizli_göz > 0 ve p_kuyruk_boyu(bu.gizli_öğeler, bu.gizli_baş) >= bu.gizli_göz iken
            p_ari_olay_bekle(p_ari_bitisi(p_ari_suresi(boş)))
        ekle(bu.gizli_öğeler, değer)
        p_ari_olay()
        döndür değer

    işlev gizli_çek()
        değer = bu.gizli_öğeler[bu.gizli_baş]
        bu.gizli_baş = p_kuyruk_ilerle(bu.gizli_öğeler, bu.gizli_baş)
        p_ari_olay()
        döndür değer

    işlev gizli_al()
        p_kuyruk_boyu(bu.gizli_öğeler, bu.gizli_baş) == 0 iken
            p_ari_olay_bekle(p_ari_bitisi(p_ari_suresi(boş)))
        döndür bu.gizli_çek()

    işlev al(bekle = doğru, zaman_aşımı = boş)
        bitiş = p_ari_bitisi(p_ari_suresi(zaman_aşımı))
        p_kuyruk_boyu(bu.gizli_öğeler, bu.gizli_baş) == 0 iken
            bekle ise
                p_ari_olay_bekle(bitiş) ise
                    devam
            döndür boş
        döndür bu.gizli_çek()

    işlev boyut()
        döndür p_kuyruk_boyu(bu.gizli_öğeler, bu.gizli_baş)

    işlev boş_mu()
        döndür p_kuyruk_boyu(bu.gizli_öğeler, bu.gizli_baş) == 0
'''

# Yöntemlerin yorumlayıcının da tanıdığı öteki adları (calisma.nitelik_al)
_TAKMA_ADLAR = {
    ARI: {"bittiMi": "bitti_mi", "sonuc": "sonuç"},
    KUYRUK: {"ekle": "koy", "getir": "al", "uzunluk": "boyut", "bos_mu": "boş_mu", "bosMu": "boş_mu", "boşMu": "boş_mu"},
}
# Kalıbın nesnesinin görünen türü (calisma.turkce_tur_adi)
YERLESIK_NESNE_TURLERI = {ARI: "arı_görevi", KUYRUK: "petek_kuyruğu"}
# Argümansız çağrısının sonucu hiç boş olmayan yöntemler: a.bekle() -> a.$bekle()
ARGUMANSIZ_YONTEMLER = {"bekle": "$bekle", "al": "$al", "getir": "$al"}


class CYardimcisiDugumu(Dugum):
    """C çalışma zamanının bir yardımcısını çağıran ifade; yalnız gizli kodda bulunur."""
    cagrilan = None  # p_ari_hedefi: 'arı başlat x.ad(…)'da x.ad

    def __init__(self, ad, argumanlar, satir=0, sutun=0):
        super().__init__(satir, sutun)
        self.ad = ad
        self.argumanlar = argumanlar

    def __repr__(self):
        return f"CYardımcısı({self.ad}({self.argumanlar}))"


def _yuru(x, islev):
    """x'in içindeki her düğümü islev(düğüm, deyim mi) sonucuyla değiştirir (içtekiler önce)."""
    def ac(y, deyim=False):
        if isinstance(y, Dugum):
            for alan in _dugum_alanlari(type(y)):
                deger = getattr(y, alan, None)
                if isinstance(deger, (Dugum, list, tuple, dict)):  # kısa işlevin gövdesi ifadedir
                    setattr(y, alan, ac(deger, isinstance(deger, list) and (alan == "deyimler" or alan.endswith("govde"))))
            return islev(y, deyim)
        if isinstance(y, list):
            y[:] = [ac(z, deyim) for z in y]
        elif isinstance(y, tuple):  # (koşul, gövde): demetin içindeki liste deyimlerdir
            return tuple(ac(z, isinstance(z, list)) for z in y)
        elif isinstance(y, dict):
            for k in y:
                y[k] = ac(y[k])
        return y
    return ac(x)


def _gizli_kaliplar():
    """_KAYNAK'ın düğümleri; her programda yeni bir kopya."""
    global _KALIPLAR
    if _KALIPLAR is None:
        from petek.ayristirici import SozdizimCozumleyici
        from petek.belirtec import SozcukCozumleyici

        def ad_cevir(ad):
            return "$" + ad[len("gizli_"):] if ad.startswith("gizli_") else ad

        def cevir(d, _deyim):
            for alan in ("ad", "nitelik"):
                if isinstance(getattr(d, alan, None), str):
                    setattr(d, alan, ad_cevir(getattr(d, alan)))
            if isinstance(d, KalipTanimDugumu):
                d.eklenen_alanlar = [ad_cevir(a) for a in d.eklenen_alanlar]
                d.yerlesik_nesne = d.gorunen_ad = YERLESIK_NESNE_TURLERI[d.ad]
                d.takma_adlar = _TAKMA_ADLAR[d.ad]
            if isinstance(d, IslevCagrisiDugumu) and isinstance(d.hedef, DegiskenDugumu):
                if d.hedef.ad.startswith("p_"):
                    return CYardimcisiDugumu(d.hedef.ad, d.argumanlar, satir=CAGRI_YERI, sutun=CAGRI_YERI)
                d.hedef_yerlesik = True  # kullanıcı aynı adlı işlev tanımlamış olabilir
            d.satir = d.sutun = CAGRI_YERI
            d.gizli = True
            return d

        coz = SozcukCozumleyici(_KAYNAK, dosya_adi="<arı>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<arı>", kaynak_kod=coz.kaynak_kod).ayristir()
        _KALIPLAR = _yuru(ast, cevir).deyimler
    return copy.deepcopy(_KALIPLAR)


_KALIPLAR = None
_ARI_OLABILIR = re.compile(r"\b(?:arı|ari)\b|\bar[ıi]_ba[şs]lat\b|\bpetek(?:_kuyru[ğg]u)?\b")


def ari_olabilir_mi(satirlar):
    """Kaynakta arı ya da kuyruk geçiyor olabilir mi? (açıklama ve metinler de sayılır)"""
    return any(_ARI_OLABILIR.search(s) for s in satirlar)


def ari_deyimlerini_hazirla(ast):
    """Tek başına satırdaki 'arı başlat f()' ifade deyimi olur; arının görünen adı, 'kullan' geçişi işlevlerin adını
    değiştirmeden alınır."""
    def islev(d, deyim):
        if not isinstance(d, AriGorevDugumu):
            return d
        d.gorunen_ari_adi = d.ari_adi
        return IfadeDeyimiDugumu(d, satir=d.satir, sutun=d.sutun) if deyim else d
    _yuru(ast, islev)


def _yerel_adlar(d, atanan_adlar):
    """Düğümün kendi içinde bağladığı adlar."""
    if isinstance(d, IslevTanimDugumu):
        return {*d.parametreler, "bu", "kendisi", *atanan_adlar(d.govde), *getattr(d, "yakalama", ())}
    if isinstance(d, KisaIslevDugumu):
        return set(d.parametreler)
    if isinstance(d, (ListeUreticiDugumu, SozlukUreticiDugumu)):
        return set(d.degiskenler)
    if isinstance(d, OlmazsaDugumu) and d.hata_adi:
        return {d.hata_adi}
    if isinstance(d, DeneDugumu) and d.hata_degiskeni:
        return {d.hata_degiskeni}
    return ()


def arilari_indir(ast, atanan_adlar, gorunen_adlar, yerlesik_mi, norm, hata):
    """Programdaki arıları ve kuyrukları indirir (ast yerinde değişir); hiç yoksa False. 'kullan' genişletmesinden sonra
    çalışır: dosya düzeyindeki işlevlerin adları artık tektir. atanan_adlar(deyimler), yerlesik_mi(ad), norm(ad): tür
    çıkarımının işlevleri; gorunen_adlar: iç adların iletilerdeki karşılığı; hata: atılacak hatanın sınıfı."""
    ust = {d.ad: d for d in ast.deyimler if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu))}
    kuresel = atanan_adlar(ast.deyimler)
    islevler, var = [], [False]

    def ayni_ad_mi(h, yerel):
        """Ad, arının gizli işlevinde de aynı şeyi gösteriyor mu? (dosya düzeyindeki işlev ya da kalıp, yerleşik)"""
        if not isinstance(h, DegiskenDugumu) or h.ad in yerel or h.ad in kuresel or getattr(h, "modul_hazir_kontrol", None):
            return False
        tanim = ust.get(h.ad)
        if tanim is None:
            return yerlesik_mi(h.ad)
        return getattr(tanim, "ust_islev", None) is None and not getattr(tanim, "kimlik_degiskeni", None)

    def ari(e, cagri, ad, yerel, islevden=False):
        parametreler, degerler = [], []

        def tasi(d, sabit_kalir=True):
            if sabit_kalir and isinstance(d, (SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu)):
                return d
            parametreler.append(f"$d{len(islevler) + 1}_{len(parametreler)}")
            degerler.append(d)
            yeni = DegiskenDugumu(parametreler[-1], satir=d.satir, sutun=d.sutun)
            if isinstance(d, DegiskenDugumu):
                gorunen_adlar[yeni.ad] = gorunen_adlar.get(d.ad, d.ad)
                yeni.cagri_gorunen_ad = getattr(d, "cagri_gorunen_ad", None)
            else:
                yeni.cagri_gorunen_ad = "işlev"
            return yeni

        yer = {"satir": cagri.satir, "sutun": cagri.sutun}
        h, argumanlar, denetim = cagri.hedef, cagri.argumanlar, []
        if islevden:
            h, argumanlar = argumanlar[0], argumanlar[1:]
        if ayni_ad_mi(h, yerel):
            hedef = h
        else:
            cagrilan = None
            if isinstance(h, NitelikErisimDugumu) and not islevden:
                cagrilan = NitelikErisimDugumu(h.hedef, h.nitelik, satir=h.satir, sutun=h.sutun)
                cagrilan.yerel_ad = h.nitelik in yerel
                h.hedef, hedef = tasi(h.hedef, False), h
            else:
                hedef = tasi(h, False)
            if islevden:  # arı_başlat(f, x) olağan bir çağrıdır: f'ye argümanlar hesaplandıktan sonra bakılır
                denetim = [IfadeDeyimiDugumu(CYardimcisiDugumu("p_ari_islevi", [copy.copy(hedef)], **yer), **yer)]
            else:
                degerler[0] = CYardimcisiDugumu("p_ari_hedefi", degerler[:1], **yer)
                degerler[0].cagrilan = cagrilan
        ic_yer = {"satir": BEKLE_YERI, "sutun": BEKLE_YERI} if islevden else yer
        ic = IslevCagrisiDugumu(hedef, [
            AdliArgumanDugumu(a.ad, tasi(a.deger), satir=a.satir, sutun=a.sutun) if isinstance(a, AdliArgumanDugumu) else tasi(a)
            for a in argumanlar], **ic_yer)
        ic.hedefi_denetlendi = True
        a = DegiskenDugumu("$a", **yer)
        kapanis = KisaIslevDugumu([], IslevCagrisiDugumu(NitelikErisimDugumu(a, "$yerleştir", **yer), [ic], **yer), **yer)
        ucur = CYardimcisiDugumu("p_ari_ucur", [a, kapanis], **yer)
        ucur.islevden = islevden
        fn = IslevTanimDugumu(f"$arı{len(islevler) + 1}", parametreler, denetim + [
            AtamaDugumu(a, IslevCagrisiDugumu(DegiskenDugumu(ARI, **yer), [MetinDugumu(ad, **yer)], **yer), "=", **yer),
            IfadeDeyimiDugumu(ucur, **yer), DondurDugumu(a, **yer)], **yer)
        fn.modul_id, fn.kaynak_id = kapanis.modul_id, kapanis.kaynak_id = getattr(e, "ari_yeri", (0, 0))
        fn.gizli = True
        islevler.append(fn)
        var[0] = True
        return IslevCagrisiDugumu(DegiskenDugumu(fn.ad, **yer), degerler, **yer)

    def yerlesik_cagrisi(d, yerel):
        """d, kullanıcının aynı adla örtmediği arı_başlat ya da petek_kuyruğu çağrısıysa yerleşiğin adı."""
        ad = getattr(d.hedef, "ad", None) if isinstance(d.hedef, DegiskenDugumu) else None
        if ad is None or ad in yerel or ad in kuresel or ad in ust or norm(ad) not in ("ari_baslat", "petek_kuyrugu", "petek"):
            return None
        return norm(ad)

    def kuyruk(d):
        args = d.argumanlar
        if len(args) > 1 or args and isinstance(args[0], AdliArgumanDugumu) and not hal_eki_parametre_esle(args[0].ad, ["kapasite"]):
            return d  # argümanların yanlışını yerleşik çağrısının denetimi bildirir
        yer = {"satir": d.satir, "sutun": d.sutun}
        var[0] = True
        return IslevCagrisiDugumu(DegiskenDugumu(KUYRUK, **yer), [
            CYardimcisiDugumu("p_kuyruk_gozu", [getattr(a, "deger", a) if isinstance(a, AdliArgumanDugumu) else a], **yer)
            for a in args], **yer)

    def cevir(d, yerel):
        if isinstance(d, AriGorevDugumu):
            kosul, cagri = None, d.cagri
            if isinstance(cagri, EngelliCagriDugumu):
                kosul, cagri = cagri.kosul, cagri.cagri
            if not isinstance(cagri, IslevCagrisiDugumu):  # kovanda olmayan ögenin tuzağı: arı başlamadan durur
                return cagri
            yeni = ari(d, cagri, d.gorunen_ari_adi, yerel)
            if kosul is None:
                return yeni
            return KosulIfadesiDugumu([(kosul, BosDugumu(satir=d.satir, sutun=d.sutun))], yeni, satir=d.satir, sutun=d.sutun)
        if isinstance(d, IslevCagrisiDugumu):
            ad = yerlesik_cagrisi(d, yerel)
            if ad in ("petek_kuyrugu", "petek"):
                return kuyruk(d)
            if ad == "ari_baslat" and d.argumanlar and not any(isinstance(a, AdliArgumanDugumu) for a in d.argumanlar):
                return ari(d, d, "İşçi Arı", yerel, islevden=True)
        return d

    def gez(x, yerel):
        if isinstance(x, Dugum):
            yeni = _yerel_adlar(x, atanan_adlar)
            ic = yerel | set(yeni) if yeni else yerel
            for alan in _dugum_alanlari(type(x)):
                deger = getattr(x, alan, None)
                if isinstance(deger, (Dugum, list, tuple, dict)):
                    setattr(x, alan, gez(deger, ic))
            return cevir(x, yerel)
        if isinstance(x, list):
            x[:] = [gez(y, yerel) for y in x]
        elif isinstance(x, tuple):
            return tuple(gez(y, yerel) for y in x)
        elif isinstance(x, dict):
            for k in x:
                x[k] = gez(x[k], yerel)
        return x

    gez(ast, frozenset())
    if not var[0]:
        return False
    ast.deyimler[:0] = _gizli_kaliplar() + islevler
    return True
