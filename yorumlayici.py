"""
Petek Programlama Dili - Yorumlayıcı (Interpreter) ve Çalışma Zamanı Ortamı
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

import time
import math
import threading
import unicodedata
from petek.ayristirici import (
    SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, ListeDugumu, SozlukDugumu, DegiskenDugumu,
    IkiTerimliIslemDugumu, TekTerimliIslemDugumu, IslevCagrisiDugumu, EngelliCagriDugumu, IndeksErisimDugumu,
    AtamaDugumu, DegiskenTanimDugumu, EgerDugumu, IkenDugumu, IcinDugumu, HerDugumu, IslevTanimDugumu,
    DondurDugumu, IfadeDeyimiDugumu, BicimliMetinDugumu, IcindeDugumu, AralikDeseniDugumu, CokluDesenDugumu,
    SecimDugumu, secim_desenleri, KullanDugumu, DeneDugumu, NitelikErisimDugumu, KalipTanimDugumu,
    SuresinceDugumu, DilimDugumu, KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu, AdliArgumanDugumu,
    YoksaDugumu, OlmazsaDugumu, KosulIfadesiDugumu, Dugum, ozyineleme_sinirini_yukselt, KURUCU_ADLARI
)
from petek.hata import (
    PetekHatasi, CalismaZamaniHatasi, DogrulamaHatasi, SozlesmeHatasi, ZamanAsimiHatasi, DonusIadesi,
    KirKontrolu, DevamKontrolu, istisna_turkce, ic_hata_mi, ic_hata_isaretle, renkli_mi, boya
)
from petek.calisma import (
    islem, tekli, dogru_mu, icinde, secim_aralik_eslesir_mi, sira_coz, sira_al, sira_ata, uzaklik_al,
    uzaklik_ata, dilim, metne, gez, gez_ikili, aralik_degerleri, tekrar_sayisi, nitelik_al,
    nitelik_ata, hata_metni, SistemSonuc, SistemBolge, sonuc_turlerini_ayir, SistemModulNesnesi,
    sistem_anahtar_hatasi, Kume, AriGorevi, PetekKuyrugu, parametreleri_bagla as _calisma_parametreleri_bagla,
    kurucu_alanlari_bagla, hal_eki_parametre_esle, tanimsiz_ad_hatasi, kalip_uyesi_ipucu, nitelik_bulunamadi_hatasi, nokta_hatasi_ipucu,
    NOKTA_ERISIMI_IPUCU, SABIT_IPUCU, SOZLUK_NOKTA_CAGRISI_IPUCU, derinlik_siniri_iletisi, ozyineleme_iletisi, kapali_islev,
    islev_degil_iletisi, islev_degil_ipucu, modul_disi_ipucu,
    kisitlamalari_uygula, kapsam_uyarisi_yaz, modul_yukle, KovanTablosu, ortaklik_koku, ortaklik_hata_bilgisi,
    SISTEM_ORTAKLIK_HATA_MESAJI, SISTEM_ORTAKLIK_HATA_IPUCU, yerlesik_cagri_hatasi_isle, bos_aralik_taramasi,
    kullanimdan_kalkma_uyarisi, ModulNesnesi, sistem_tekli_islem, sistem_donustur, hazirla_sistem_islem,
    sistem_sarmal_topla, sistem_sarmal_cikar, sistem_sarmal_carp, sistem_doygun_topla, sistem_doygun_cikar,
    sistem_doygun_carp, sistem_kes_bol, sistem_kes_kalan, sistem_mutlak, sistem_karekok, sistem_yakin_mi,
    sistem_bit_ve, sistem_bit_veya, sistem_bit_ozel_veya, sistem_bit_degil, sistem_sola_kaydir,
    sistem_saga_kaydir, deger_metinlestir_sistem, gercek32_yuvarla, SISTEM_GERCEK_TURLERI,
    karakter as SistemKarakter, genis_veri_yigininda
)
from petek.yerlesik import (
    varsayilan_ortami_olustur, turkce_tur_adi, deger_metinlestir, deger_temsil, YERLESIK_PARAMETRELERI,
    _VARSAYILAN_YOK, yerlesik_kopya, _YERLESIK_ADLAR, SISTEM_DONUSUMLERI,
    SISTEM_SAR_DOY_ISLEVLERI, yerlesik_oku, yerlesik_ekle, yerlesik_cikar, yerlesik_dogrula, yerlesik_bos_mu
)

# Adım adım izlemede yok sayılacak yerleşik adlar ve bileşik deyim AST türleri
BILESIK_DEYIMLER = (
    EgerDugumu, IkenDugumu, IcinDugumu, HerDugumu, SecimDugumu, DeneDugumu,
    IslevTanimDugumu, KalipTanimDugumu, SuresinceDugumu,
    KezTekrarlaDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu
)

# Adım adım görselleştirici için bellek kaydı üst sınırı
MAKS_IZLE_ADIMI = 500
# Bir adımda saklanan konsol çıktısı (karakter; uzunsa sonu tutulur)
IZLE_CIKTI_SINIRI = 4000

# Ortam aramasında 'bulunamadı' durumunu None (boş) değerinden ayırmak için işaretçi
_BULUNAMADI = object()


class _IsParcacigiDurumu(threading.local):
    """Yorumlayıcının iş parçacığına özel durumu: etkin ortam ve işlev derinliği. Her arı kendi değerlerini
    görür; bir arı işlev içindeyken ana programın üst düzey denetimleri ('olmazsa döndür') etkilenmez."""
    derinlik = 0


class Ortam:
    """Değişkenlerin ve kapsamların (scope) tutulduğu ortam nesnesi."""
    def __init__(self, ebeveyn=None, yerel_atama=False, ad=None):
        self.degerler = {}
        self.sabitler = set()
        self.ebeveyn = ebeveyn
        self.yerel_atama = yerel_atama
        self.yerlesikler = None  # kök ortamda yerleşik adların ilk değerleri (bkz. yerlesikleri_belirle)
        self.ad = ad or ("Küresel" if ebeveyn is None else "Yerel")

    def yerlesikleri_belirle(self):
        """Ortamdaki adları yerleşik sayar: program üst düzeyde yeniden tanımlamadıkça bunlar değişken değildir."""
        self.yerlesikler = dict(self.degerler)

    def yerlesik_mi(self, ad):
        """Bu ortamdaki 'ad' hâlâ yerleşiği mi gösteriyor (program ona başka değer vermedi mi)?"""
        return self.yerlesikler is not None and ad in self.yerlesikler and self.degerler[ad] is self.yerlesikler[ad]

    def tanimla(self, ad, deger, sabit=False, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
        """Mevcut kapsamda yeni değişken tanımlar."""
        if ad in self.sabitler:
            raise CalismaZamaniHatasi(
                f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu=SABIT_IPUCU
            )
        self.degerler[ad] = deger
        if sabit:
            self.sabitler.add(ad)

    def ata(self, ad, deger, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
        """Var olan bir değişkenin değerini günceller veya yoksa oluşturur (yerleşik ad dıştaki değişken sayılmaz:
        işlevde 'toplam = 0' yerel değişken açar, öteki işlevlerin 'toplam(...)' çağrısı bozulmaz)."""
        if ad in self.sabitler:
            raise CalismaZamaniHatasi(
                f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                ipucu=SABIT_IPUCU
            )

        if self.yerel_atama:
            self.degerler[ad] = deger
            return

        if ad in self.degerler:
            self.degerler[ad] = deger
            return

        if self.ebeveyn is not None:
            # Ebeveyn zincirinde var mı?
            mevcut_ortam = self.ebeveyn
            while mevcut_ortam is not None:
                if ad in mevcut_ortam.sabitler:
                    raise CalismaZamaniHatasi(
                        f"'{ad}' bir sabittir, değeri sonradan değiştirilemez.",
                        satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod,
                        ipucu=SABIT_IPUCU
                    )
                if ad in mevcut_ortam.degerler:
                    if mevcut_ortam.yerlesik_mi(ad):
                        break
                    mevcut_ortam.degerler[ad] = deger
                    return
                mevcut_ortam = mevcut_ortam.ebeveyn

        # Hiçbir yerde yoksa doğrudan bu kapsamda oluşturulur
        self.degerler[ad] = deger

    def getir(self, ad, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod="", cagri_mi=False):
        """Değişkenin değerini kapsam zincirinde arar ve döndürür."""
        ortam = self
        while ortam is not None:
            if ad in ortam.degerler:
                return ortam.degerler[ad]
            ortam = ortam.ebeveyn

        # Tanımsız değişken hatası ve ipucu: adaylar aramanın başladığı kapsamdan toplanır (yereller ve parametreler dahil)
        tum_adaylar = self.tum_degiskenleri_al()
        raise tanimsiz_ad_hatasi(
            ad,
            tum_adaylar,
            satir=satir,
            sutun=sutun,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak_kod,
            cagri_mi=cagri_mi,
            uye_ipucu=self._uye_ipucu(ad)
        )

    def _uye_ipucu(self, ad):
        """Metottaki ya da alanın başlangıç değerindeki tanımsız ad, nesnenin alanı ya da metoduysa nedenini söyleyen ipucu."""
        ortam = self
        while ortam is not None and "bu" not in ortam.degerler:
            ortam = ortam.ebeveyn
        kalip = getattr(ortam.degerler["bu"], "kalip", None) if ortam is not None else None
        if kalip is None:
            return None
        if ortam.yerel_atama:  # alanın başlangıç değeri
            return kalip_uyesi_ipucu(ad, kalip.alan_adlari, kalip.metotlar, alan_baslangici=True)
        return kalip_uyesi_ipucu(ad, [*kalip.alan_adlari, *kalip.eklenen_alanlar], kalip.metotlar)

    def bul_veya_yok(self, ad, varsayilan=None):
        """Değişkenin değerini hata fırlatmadan kapsam zincirinde arar; yoksa varsayilan döndürür."""
        mevcut = self
        while mevcut is not None:
            if ad in mevcut.degerler:
                return mevcut.degerler[ad]
            mevcut = mevcut.ebeveyn
        return varsayilan

    def gorunen_degerler(self):
        """Kapsam zincirinde görünen adlar ve değerleri (içteki kapsam dıştakini örter)."""
        degerler, ortam = {}, self
        while ortam is not None:
            degerler = {**ortam.degerler, **degerler}
            ortam = ortam.ebeveyn
        return degerler

    def tum_degiskenleri_al(self):
        """Kapsam zincirindeki tüm değişken ve işlev adlarını listeler."""
        isimler = set(self.degerler.keys())
        if self.ebeveyn is not None:
            isimler.update(self.ebeveyn.tum_degiskenleri_al())
        return list(isimler)


class YakalaOrtami(Ortam):
    """'yakala h' ve 'süresince k' bloklarının kapsamı: yalnız o değişkeni tutar (bloğa yerel; dıştaki aynı adlı
    değişkene dokunmaz, bloktan sonra görünmez). Bloklar kapsam açmadığından başka adların tanımı ve ataması bir üst
    kapsamın kuralıyla yapılır. Bu blokta oluşturulan kapanışlar blok değişkenini görür."""
    gecirgen = True

    def __init__(self, ebeveyn, ad, deger, blok="yakala"):
        super().__init__(ebeveyn=ebeveyn, ad=blok)
        self.degerler[ad] = deger

    def tanimla(self, ad, deger, sabit=False, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
        if ad in self.degerler:
            return super().tanimla(ad, deger, sabit, satir, sutun, dosya_adi, kaynak_kod)
        return self.ebeveyn.tanimla(ad, deger, sabit, satir, sutun, dosya_adi, kaynak_kod)

    def ata(self, ad, deger, satir=0, sutun=0, dosya_adi="<kod>", kaynak_kod=""):
        if ad in self.degerler:
            return super().ata(ad, deger, satir, sutun, dosya_adi, kaynak_kod)
        return self.ebeveyn.ata(ad, deger, satir, sutun, dosya_adi, kaynak_kod)


class KullaniciIslevi:
    """Petek dilinde tanımlanan kullanıcı işlevi nesnesi."""
    def __init__(self, ad, parametreler, govde, kapanis_ortami, yorumlayici, varsayilanlar=None, parametre_degisir=None, sonuc_sarmala=False):
        self.ad = ad
        self.parametreler = parametreler
        self.govde = govde
        self.kapanis_ortami = kapanis_ortami
        self.yorumlayici = yorumlayici
        self.varsayilanlar = varsayilanlar or {}
        self.parametre_degisir = parametre_degisir or {}
        self.sonuc_sarmala = sonuc_sarmala
        # RAII çerçeveleri yalnız SistemYorumlayici'da var; her çağrıda hasattr sormamak için bir kez bak.
        self._raii_acik = hasattr(yorumlayici, "_raii_cerceve_ac")
        self._varsayilan_thunks = self._thunklari_olustur()

    def _thunklari_olustur(self):
        thunks = {}
        for p, v in self.varsayilanlar.items():
            if isinstance(v, Dugum):
                def make_thunk(dugum=v):
                    eski_ortam = self.yorumlayici.ortam
                    try:
                        self.yorumlayici.ortam = self.kapanis_ortami
                        return self.yorumlayici.yorumla(dugum)
                    finally:
                        self.yorumlayici.ortam = eski_ortam
                thunks[p] = make_thunk
            else:
                thunks[p] = v
        return thunks

    def __call__(self, *argumanlar, adli_argumanlar=None, satir=0, sutun=0, geri_yazicilar=None, ornek=None):
        return self._cagir(argumanlar, adli_argumanlar, satir, sutun, geri_yazicilar, None, ornek)

    def _cagir(self, argumanlar, adli_argumanlar=None, satir=0, sutun=0, geri_yazicilar=None, cagiran=None, ornek=None,
               kurucu=False):
        """İşlev, metot ve kurucu çağrılarının tek gövdesi (RAII çerçevesi ve Sonuç sarmalaması hepsinde aynı).
        ornek: metot ya da kurucunun nesnesi ('bu'/'kendisi'). kurucu: açıkça yazılmış alıcı parametresi
        ('kur(bu, x)') sayılmaz; iletiler 'kur(x)' der (derleyici ve tarayıcı motoruyla birebir).
        cagiran: çağrıyı yapan yorumlayıcı (satir ve sutun onun dosyasındadır; kovandaki işleve yanlış argüman
        verilince hata çağıran satırı gösterir)."""
        adli_argumanlar = adli_argumanlar or []
        parametreler = self.parametreler
        varsayilanlar = self._varsayilan_thunks
        if ornek is None:
            kapsam_adi = f"işlev {self.ad}"
        elif kurucu:
            kapsam_adi = f"kurucu {self.ad}"
            if parametreler and parametreler[0] in ('bu', 'kendisi'):
                parametreler = parametreler[1:]
                varsayilanlar = {k: v for k, v in varsayilanlar.items() if k != self.parametreler[0]}
        else:
            kapsam_adi = f"metot {self.ad}"

        if cagiran is None:
            cagiran = self.yorumlayici
        baglanan = _calisma_parametreleri_bagla(
            islev_adi=self.ad,
            parametreler=parametreler,
            varsayilan_hesaplayicilar=varsayilanlar,
            argumanlar=argumanlar,
            adli_argumanlar=adli_argumanlar,
            satir=satir,
            sutun=sutun,
            dosya_adi=cagiran.dosya_adi,
            kaynak_kod=cagiran.kaynak_kod,
            is_kalip=False
        )

        yeni_ortam = Ortam(ebeveyn=self.kapanis_ortami, ad=kapsam_adi)
        if ornek is not None:
            # Metot: alıcı 'bu' ya da 'kendisi' diye açıkça yazılsa da iki ad da nesneyi gösterir (parametre adı önce gelir)
            yeni_ortam.tanimla("bu", ornek)
            yeni_ortam.tanimla("kendisi", ornek)
        for param_adi in parametreler:
            yeni_ortam.tanimla(param_adi, baglanan[param_adi])

        yorumlayici = self.yorumlayici
        eski_ortam = yorumlayici.ortam
        raii_acik = self._raii_acik
        tuzak_mi = False
        yorumlayici._yerel.derinlik += 1
        try:
            yorumlayici.ortam = yeni_ortam
            if raii_acik:
                yorumlayici._raii_cerceve_ac(is_islev=True)
            if not yorumlayici.izle and not yorumlayici.izle_kaydi:
                for deyim in self.govde:
                    yorumlayici.yorumla(deyim)
            else:
                for deyim in self.govde:
                    yorumlayici.calistir(deyim)
        except DonusIadesi as donus:
            if self.sonuc_sarmala and not isinstance(donus.deger, SistemSonuc):
                return SistemSonuc(True, donus.deger, None)
            return donus.deger
        except Exception:
            tuzak_mi = True
            raise
        finally:
            yorumlayici._yerel.derinlik -= 1
            try:
                if raii_acik:
                    yorumlayici._raii_cerceve_kapat(calistir=not tuzak_mi)
            finally:
                # Bir yıkıcı hata verse de çağıranın ortamı geri gelir
                yorumlayici.ortam = eski_ortam
            if geri_yazicilar:
                for p_adi, yaz_fn in geri_yazicilar.items():
                    if yaz_fn is not None and p_adi in yeni_ortam.degerler:
                        yaz_fn(yeni_ortam.degerler[p_adi])

        return None

    def __repr__(self):
        return f"<işlev {self.ad}({', '.join(self.parametreler)})>"


class KalipNesnesi:
    """Petek dilinde 'kalıp' veya 'hücre' ile tanımlanan sınıf nesnesi."""
    def __init__(self, ad, alan_deyimleri, metotlar, kapanis_ortami, yorumlayici, gorunen_ad=None, eklenen_alanlar=()):
        self.ad = ad
        self.gorunen_ad = gorunen_ad or ad
        self.alan_deyimleri = alan_deyimleri
        self.eklenen_alanlar = eklenen_alanlar
        self.metotlar = metotlar
        self.kapanis_ortami = kapanis_ortami
        self.yorumlayici = yorumlayici

        # Tanım sırasına göre alan adlarını çıkar
        self.alan_adlari = []
        self._deyim_alanlari = [self._deyimden_alan_adi(d) for d in self.alan_deyimleri]
        for ad_alan in self._deyim_alanlari:
            if ad_alan and ad_alan not in self.alan_adlari:
                self.alan_adlari.append(ad_alan)

    def _deyimden_alan_adi(self, deyim):
        if isinstance(deyim, AtamaDugumu):
            if isinstance(deyim.hedef, DegiskenDugumu):
                return deyim.hedef.ad
        elif isinstance(deyim, DegiskenTanimDugumu):
            return deyim.ad
        elif isinstance(deyim, IfadeDeyimiDugumu):
            if isinstance(deyim.ifade, DegiskenDugumu):
                return deyim.ifade.ad
        elif isinstance(deyim, DegiskenDugumu):
            return deyim.ad
        return None

    def __call__(self, *argumanlar, adli_argumanlar=None, satir=0, sutun=0):
        return self._cagir(argumanlar, adli_argumanlar, satir, sutun)

    def _cagir(self, argumanlar, adli_argumanlar=None, satir=0, sutun=0, cagiran=None):
        adli_argumanlar = adli_argumanlar or []
        sistem_mi = isinstance(self.yorumlayici, SistemYorumlayici)
        ornek = _SistemOrnekNesnesi(self) if sistem_mi else OrnekNesnesi(self)

        eski_ortam = self.yorumlayici.ortam
        ornek_ortami = Ortam(ebeveyn=self.kapanis_ortami, yerel_atama=True, ad=f"kalıp {self.ad}")
        ornek_ortami.tanimla("bu", ornek)
        ornek_ortami.tanimla("kendisi", ornek)

        degerler, nitelikler = ornek_ortami.degerler, ornek.nitelikler
        try:
            self.yorumlayici.ortam = ornek_ortami
            for deyim, alan in zip(self.alan_deyimleri, self._deyim_alanlari):
                self.yorumlayici.calistir(deyim)
                if alan in degerler and not sistem_mi:
                    nitelikler[alan] = degerler[alan]  # sonraki alanların başlangıç değeri 'bu.<alan>' diye de okuyabilir
            for k, v in degerler.items():
                if k not in ("bu", "kendisi"):
                    nitelikler[k] = yerlesik_kopya(nitelikler.get(k, v))
        finally:
            self.yorumlayici.ortam = eski_ortam

        kurucu = None
        # Sistem kipinde kurucu yalnız 'kur'dur (C, Assembly ve denetleyici ile aynı); 'başlat' sıradan metottur
        for kur_adi in (("kur",) if sistem_mi else KURUCU_ADLARI):
            if kur_adi in self.metotlar:
                kurucu = self.metotlar[kur_adi]
                break

        if kurucu:
            if isinstance(kurucu, KullaniciIslevi):
                kurucu._cagir(argumanlar, adli_argumanlar, satir, sutun, None, cagiran, ornek, True)
            else:
                kurucu(ornek, *argumanlar, satir=satir, sutun=sutun)
        else:
            # Kendiliğinden kurucu: alanlar tek kaynaktan (calisma.py) bağlanır
            if cagiran is None:
                cagiran = self.yorumlayici
            baglanan = kurucu_alanlari_bagla(
                kalip_adi=self.ad,
                alan_adlari=self.alan_adlari,
                argumanlar=argumanlar,
                adli_argumanlar=adli_argumanlar,
                satir=satir,
                sutun=sutun,
                dosya_adi=cagiran.dosya_adi,
                kaynak_kod=cagiran.kaynak_kod
            )
            ornek.nitelikler.update(baglanan)

        return ornek

    def __repr__(self):
        return f"<kalıp {self.ad}>"


class OrnekNesnesi:
    """Bir kalıptan üretilen hücre örneği nesnesi."""
    def __init__(self, kalip):
        self.kalip = kalip
        self.nitelikler = {}

    def nitelik_getir(self, ad, satir=None, sutun=None, dosya_adi=None, kaynak_kod=None):
        if ad in self.nitelikler:
            return self.nitelikler[ad]

        if ad in self.kalip.metotlar:
            return BagliMetot(self, self.kalip.metotlar[ad])

        raise nitelik_bulunamadi_hatasi(
            self.kalip.ad, ad, list(self.nitelikler.keys()) + list(self.kalip.metotlar.keys()),
            satir=satir, sutun=sutun, dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, olusmamis=ad in self.kalip.alan_adlari
        )

    def nitelik_ata(self, ad, deger):
        self.nitelikler[ad] = deger
        return deger

    def __eq__(self, other):
        if self is other:
            return True
        if type(other) is not OrnekNesnesi:
            return False
        return self.kalip is other.kalip and self.nitelikler == other.nitelikler

    __hash__ = None

    def __repr__(self):
        alanlar = [f"{k}={deger_temsil(v)}" for k, v in self.nitelikler.items()]
        kal_ad = getattr(self.kalip, "gorunen_ad", None) or self.kalip.ad
        return f"{kal_ad}({', '.join(alanlar)})"

    def __deepcopy__(self, memo):
        yeni = type(self)(self.kalip)
        memo[id(self)] = yeni
        import copy
        for k, v in self.nitelikler.items():
            yeni.nitelikler[k] = copy.deepcopy(v, memo)
        return yeni


class _SistemOrnekNesnesi(OrnekNesnesi):
    """Sistem kipinde (dondurulmuş katman) kimlik eşitliğini ve karma değerini korur."""
    __eq__ = object.__eq__
    __hash__ = object.__hash__


class BagliMetot:
    """Örneğe bağlı metot (örneği ilk argüman olarak 'bu' parametresine geçirir)."""
    def __init__(self, ornek, islev):
        self.ornek = ornek
        self.islev = islev

    def __call__(self, *argumanlar, adli_argumanlar=None, satir=0, sutun=0, geri_yazicilar=None):
        return self._cagir(argumanlar, adli_argumanlar, satir, sutun, geri_yazicilar)

    def _cagir(self, argumanlar, adli_argumanlar=None, satir=0, sutun=0, geri_yazicilar=None, cagiran=None):
        if not isinstance(self.islev, KullaniciIslevi):
            return self.islev(*argumanlar)

        params = self.islev.parametreler
        if params and params[0] in ('bu', 'kendisi'):
            return self.islev._cagir((self.ornek, *argumanlar), adli_argumanlar, satir, sutun, geri_yazicilar, cagiran, self.ornek)
        # Alıcısı yazılmamış metot ('işlev f(x)'): aynı gövde, nesne yalnız 'bu'/'kendisi' olarak bağlanır
        return self.islev._cagir(argumanlar, adli_argumanlar, satir, sutun, geri_yazicilar, cagiran, self.ornek)

    def __repr__(self):
        return f"<bağlı metot {self.islev.ad}>"


class Yorumlayici:
    """AST düğümlerini yorumlayan ve yürüten sınıf."""
    def __init__(self, dosya_adi="<kod>", kaynak_kod="", ortam=None, guvenli_mod=False, zaman_siniri=None, izle=False, uyari_akisi=None, izle_kaydi=False, cikti_okuyucu=None, bitis_zamani=None, kovan_tablosu=None):
        """guvenli_mod: dosya, klavye, sistem ve dış modül işlevlerini kapatır (web oyun alanı).
        zaman_siniri: saniye; aşılırsa program ZamanAsimiHatasi ile durdurulur.
        bitis_zamani: verilirse süre ondan sayılır (kovan yorumlayıcısı ana programın süresini paylaşır)."""
        self.dosya_adi = dosya_adi
        self.kaynak_kod = unicodedata.normalize("NFC", kaynak_kod) if kaynak_kod else ""
        self.guvenli_mod = guvenli_mod
        self.zaman_siniri = zaman_siniri
        self.izle = izle
        self.izle_kaydi = izle_kaydi
        self.izle_adimlari = []
        self.izle_sinir_asildi = False
        self._cikti_okuyucu = cikti_okuyucu
        self.uyari_akisi = uyari_akisi
        self._verilen_uyarilar = set()
        self._kaynak_satirlari = self.kaynak_kod.splitlines() if self.kaynak_kod else []
        if bitis_zamani is not None:
            self._bitis_zamani = bitis_zamani
        else:
            self._bitis_zamani = time.monotonic() + zaman_siniri if zaman_siniri else None
        self._yerel = _IsParcacigiDurumu()
        ozyineleme_sinirini_yukselt()
        if ortam is not None:
            init_ortam = ortam
            if guvenli_mod or self._bitis_zamani is not None:
                # Dışarıdan verilen ortam da kısıtlanır: yerleşikler kök ortamda olabilir, zincirin tamamı
                o = init_ortam
                while o is not None:
                    self._kisitlamalari_uygula(o.degerler)
                    o = o.ebeveyn
        else:
            init_ortam = Ortam()
            for ad, deger in varsayilan_ortami_olustur().items():
                init_ortam.tanimla(ad, deger)
            init_ortam.tanimla("kullan", lambda hedef: self._modul_yukle(hedef, iceri_aktar=False))
            self._kisitlamalari_uygula(init_ortam.degerler)
            init_ortam.yerlesikleri_belirle()
        self._ana_ortam = init_ortam
        self._yerel.ortam = init_ortam
        self._dagitim_onbellegi = {}
        self._kovanlar = {}  # gerçek yol -> (metin, işlenmiş kaynak, AST); ana program ve bütün kovanları paylaşır
        self._kovan_tablosu = kovan_tablosu if kovan_tablosu is not None else KovanTablosu()

    def _nokta_ipucu(self, ad, alici, cagri_mi):
        """'x.ad' hatasının ipucu; öneri araması yalnız hata gösterilirken yapılır (hata.PetekHatasi.ipucu)."""
        ortam = self.ortam
        return lambda: nokta_hatasi_ipucu(ad, alici, ortam.gorunen_degerler(), cagri_mi)

    def _nokta_hatasi(self, hata, d, alici, cagri_mi):
        """nitelik_al'ın hatasına x.ad düğümünün (d) konumunu, kalıp örneği olmayan alıcıda ipucunu ekler."""
        if hata.nokta_ipucu_alir:
            hata.ipucu = self._nokta_ipucu(d.nitelik, alici, cagri_mi)
        return self._konum_ekle(hata, d)

    def _nitelik_oku(self, d, nesne):
        """x.ad (d) okuması; nesne: alıcının değeri."""
        if isinstance(nesne, dict) and not isinstance(nesne, ModulNesnesi):
            alici_adi = getattr(d.hedef, "ad", None) or "sözlük"
            raise self._konum_ekle(
                CalismaZamaniHatasi(
                    f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{d.nitelik}"] yaz.',
                    ipucu=self._nokta_ipucu(d.nitelik, nesne, cagri_mi=False)
                ),
                d
            )
        try:
            return nitelik_al(nesne, d.nitelik)
        except CalismaZamaniHatasi as e:
            raise self._nokta_hatasi(e, d, nesne, cagri_mi=False)

    def _konum_ekle(self, hata, d):
        """Konumsuz çalışma zamanı hatasına AST düğümünün konum bilgilerini ekler."""
        if isinstance(hata, PetekHatasi):
            if hata.satir is None and hasattr(d, 'satir'):
                hata.satir = d.satir
            if hata.sutun is None and hasattr(d, 'sutun'):
                hata.sutun = d.sutun
            if hata.dosya_adi == "<kod>" and self.dosya_adi:
                hata.dosya_adi = self.dosya_adi
            if hata.kaynak_kod is None and self.kaynak_kod:
                hata.kaynak_kod = self.kaynak_kod
        return hata

    def _kapsam_uyarisi_ver(self, ad, satir):
        kapsam_uyarisi_yaz(ad, dosya_adi=self.dosya_adi, satir=satir, uyari_akisi=self.uyari_akisi)

    def _kullanimdan_kalkma_uyarisi(self, anahtar, ileti, ipucu=None, satir=None):
        kullanimdan_kalkma_uyarisi(
            anahtar=anahtar,
            ileti=ileti,
            ipucu=ipucu,
            dosya_adi=self.dosya_adi,
            satir=satir,
            uyari_akisi=self.uyari_akisi,
            verilen_uyarilar=self._verilen_uyarilar
        )

    def _kapsam_uyarisi_denetle(self, ad, satir):
        """İşlev/metot gövdesinde dış kapsamdaki değişkene düz atama yapıldığında uyarır."""
        ortam = self.ortam
        while getattr(ortam, 'gecirgen', False):
            if ad in ortam.degerler:
                return  # 'yakala' ya da 'süresince' bloğunun kendi değişkeni
            ortam = ortam.ebeveyn
        if ortam is self._ana_ortam:
            return
        if getattr(ortam, 'yerel_atama', False):
            return
        if ad in ortam.degerler:
            return

        # Dış kapsamlardan birinde var mı?
        disarida_var = False
        mevcut = ortam.ebeveyn
        while mevcut is not None:
            if ad in mevcut.degerler:
                disarida_var = not mevcut.yerlesik_mi(ad)
                break
            mevcut = mevcut.ebeveyn
        if not disarida_var:
            return

        anahtar = (self.dosya_adi, satir, ad)
        if anahtar in self._verilen_uyarilar:
            return
        self._verilen_uyarilar.add(anahtar)
        self._kapsam_uyarisi_ver(ad, satir)

    def _kapali_islev(self, ad):
        return kapali_islev(ad)

    def _kisitlamalari_uygula(self, degerler):
        """Güvenli modda tehlikeli işlevleri kapatır; zaman sınırında bekleyen işlevleri sınıra bağlar."""
        kisitlamalari_uygula(degerler, guvenli_mod=self.guvenli_mod, bitis_zamani=self._bitis_zamani)

    @property
    def ortam(self):
        if not hasattr(self._yerel, 'ortam'):
            self._yerel.ortam = self._ana_ortam
        return self._yerel.ortam

    @ortam.setter
    def ortam(self, val):
        self._yerel.ortam = val

    def yorumla(self, dugum):
        """Bir AST düğümünü yürütür ve sonucunu döndürür."""
        if dugum is None:
            return None

        if self._bitis_zamani is not None and time.monotonic() > self._bitis_zamani:
            raise ZamanAsimiHatasi(
                f"Program {self.zaman_siniri} saniyelik çalışma süresini aştı ve durduruldu.",
                satir=getattr(dugum, 'satir', None), sutun=getattr(dugum, 'sutun', None),
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Sonsuz bir döngü ya da hiç bitmeyen bir bekleme (bekle, kuyruk.al) olabilir mi? "
                      "'iken' döngüsünün koşulunun bir noktada yanlış olduğundan emin ol."
            )

        dugum_turu = type(dugum)
        metot = self._dagitim_onbellegi.get(dugum_turu)
        if metot is None:
            tur_adi = dugum_turu.__name__
            metot = getattr(type(self), f"_ziyaret_{tur_adi}", None)
            if metot is None:
                raise CalismaZamaniHatasi(
                    f"Desteklenmeyen AST düğümü: {tur_adi}",
                    satir=getattr(dugum, 'satir', 0),
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                )
            # Arı iş parçacıkları aynı yorumlayıcıyı paylaştığından CPython'da sözlük get/set işlemleri atomiktir; kilit gerekmez.
            self._dagitim_onbellegi[dugum_turu] = metot

        return metot(self, dugum)

    def _izle_yazdir(self, metin):
        """İzleme satırını renkli çıktıda (renkli_mi: terminal, NO_COLOR/FORCE_COLOR) soluk renkle, değilse renksiz basar."""
        print(boya(metin, "2", renkli_mi(sys.stdout)))

    def _izle_degisiklikleri_bas(self):
        """Mevcut kapsamda yeni oluşan veya değeri değişen kullanıcı değişkenlerini basar."""
        ortam = self.ortam
        son_degerler = getattr(ortam, '_izle_son_degerler', None)
        if son_degerler is None:
            son_degerler = {}
            ortam._izle_son_degerler = son_degerler

        degisiklikler = []
        for ad, deger in list(ortam.degerler.items()):
            if ad in _YERLESIK_ADLAR or callable(deger):
                continue

            temsil = deger_temsil(deger)
            if ad not in son_degerler or son_degerler[ad] != temsil:
                son_degerler[ad] = temsil
                kirpilmis = temsil[:40]
                degisiklikler.append(f"{ad} = {kirpilmis}")

        if degisiklikler:
            self._izle_yazdir("      ⟶ " + ", ".join(degisiklikler))

    def _deger_ozeti(self, deger):
        """Web görselleştirici için veri yapılarının yapısal özetini üretir."""
        if isinstance(deger, list):
            return {
                "bicim": "liste",
                "uzunluk": len(deger),
                "ogeler": [
                    {
                        "indeks": i,  # 0 tabanlı indeks (izleyici '[0]' gösterir)
                        "deger": deger_temsil(x)[:60],
                        "tur": turkce_tur_adi(x)
                    }
                    for i, x in enumerate(deger[:20])
                ]
            }
        elif isinstance(deger, dict):
            return {
                "bicim": "sozluk",
                "uzunluk": len(deger),
                "ciftler": [
                    {
                        "anahtar": deger_temsil(k)[:40],
                        "deger": deger_temsil(v)[:60],
                        "tur": turkce_tur_adi(v)
                    }
                    for k, v in list(deger.items())[:20]
                ]
            }
        elif isinstance(deger, OrnekNesnesi):
            return {
                "bicim": "hucre",
                "kalip": deger.kalip.ad,
                "alanlar": [
                    {
                        "ad": k,
                        "deger": deger_temsil(v)[:60],
                        "tur": turkce_tur_adi(v)
                    }
                    for k, v in list(deger.nitelikler.items())[:20]
                ]
            }
        return {"bicim": "ilkel"}

    def _kapsamlari_yakala(self):
        """Mevcut ortam zincirindeki tüm kapsam ve değişkenlerin anlık görüntüsünü alır."""
        zincir = []
        mevcut = self.ortam
        while mevcut is not None:
            zincir.append(mevcut)
            mevcut = mevcut.ebeveyn
        zincir.reverse()

        kapsamlar = []
        for ort in zincir:
            son_degerler = getattr(ort, '_izle_kayit_son_degerler', None)
            if son_degerler is None:
                son_degerler = {}
                ort._izle_kayit_son_degerler = son_degerler

            degiskenler = []
            bu_nesnesi = ort.degerler.get("bu")
            for ad, deger in list(ort.degerler.items()):
                if ad in _YERLESIK_ADLAR:
                    continue
                if callable(deger) and not isinstance(deger, OrnekNesnesi):
                    continue
                if ad == "kendisi" and bu_nesnesi is not None and deger is bu_nesnesi:
                    continue

                temsil = deger_temsil(deger)
                degisti = (ad not in son_degerler or son_degerler[ad] != temsil)
                son_degerler[ad] = temsil

                degiskenler.append({
                    "ad": ad,
                    "tur": turkce_tur_adi(deger),
                    "temsil": temsil[:120],
                    "sabit": (ad in ort.sabitler),
                    "degisti": degisti,
                    "detay": self._deger_ozeti(deger)
                })

            kapsamlar.append({
                "ad": getattr(ort, "ad", "Kapsam"),
                "kuresel": (ort is self._ana_ortam),
                "degiskenler": degiskenler
            })

        return kapsamlar

    def _izle_adimi_kaydet(self, satir_no, kaynak_satiri):
        """Görselleştirici için tek bir yürütme adımını kaydeder."""
        if len(self.izle_adimlari) >= MAKS_IZLE_ADIMI:
            self.izle_sinir_asildi = True
            return
        cikti = self._cikti_okuyucu() if self._cikti_okuyucu else ""
        if len(cikti) > IZLE_CIKTI_SINIRI:
            # Adımın konsolu terminal gibi en son yazılanı gösterir (baştaki 4000 karakterde donmaz)
            cikti = "…" + cikti[-(IZLE_CIKTI_SINIRI - 1):]
        self.izle_adimlari.append({
            "adim": len(self.izle_adimlari) + 1,
            "satir": satir_no,
            "kod": kaynak_satiri,
            "cikti": cikti,
            "kapsamlar": self._kapsamlari_yakala()
        })

    def calistir(self, dugum):
        if not self.izle and not self.izle_kaydi:
            return self.yorumla(dugum)

        satir_no = getattr(dugum, 'satir', None)
        if not satir_no:
            return self.yorumla(dugum)

        kaynak_satiri = ""
        if self._kaynak_satirlari and 1 <= satir_no <= len(self._kaynak_satirlari):
            kaynak_satiri = self._kaynak_satirlari[satir_no - 1].strip()[:50]

        if self.izle:
            self._izle_yazdir(f"🔍 {satir_no:>3} │ {kaynak_satiri}")

        if isinstance(dugum, BILESIK_DEYIMLER):
            if isinstance(dugum, (IslevTanimDugumu, KalipTanimDugumu)):
                sonuc = self.yorumla(dugum)
                if self.izle_kaydi:
                    self._izle_adimi_kaydet(satir_no, kaynak_satiri)
                return sonuc
            else:
                if self.izle_kaydi:
                    self._izle_adimi_kaydet(satir_no, kaynak_satiri)
                return self.yorumla(dugum)

        try:
            return self.yorumla(dugum)
        finally:
            if self.izle:
                self._izle_degisiklikleri_bas()
            if self.izle_kaydi:
                self._izle_adimi_kaydet(satir_no, kaynak_satiri)

    # -------------------------------------------------------------
    # Ziyaretçi (Visitor) Metotları: Değerler
    # -------------------------------------------------------------
    def _canli_modul(self):
        return ModulNesnesi(
            depo=self._ana_ortam.degerler,
            sabitler=self._ana_ortam.sabitler,
            yerlesikler=self._ana_ortam.yerlesikler,
        )

    def _ziyaret_ProgramDugumu(self, d):
        bos_aralik_taramasi(d, dosya_adi=self.dosya_adi, uyari_akisi=self.uyari_akisi)
        ana_kayit = self._kovan_tablosu.ana_program_baslat(self.dosya_adi, self._canli_modul())
        basarili = False
        try:
            # Deyimler büyük bir veri yığını parçasında çalışır: özyineleme parça sınırında gidip gelip
            # her çağrıda bellek eşlemesin (calisma.genis_veri_yigininda)
            sonuc = genis_veri_yigininda(self._program_deyimlerini_calistir, d.deyimler)
            basarili = True
            return sonuc
        except (PetekHatasi, DonusIadesi, KirKontrolu, DevamKontrolu, BrokenPipeError):
            raise
        except Exception as e:
            # Beklenmeyen Python istisnası (bellek, derinlik, ondalık taşma...): ham İngilizce ileti yerine
            # Türkçe ileti ve traceback'teki en derin yorumla(dugum) çerçevesinin konumu
            raise beklenmeyen_hatayi_cevir(e, self) from e
        finally:
            self._kovan_tablosu.ana_program_bitir(ana_kayit, basarili=basarili)

    def _program_deyimlerini_calistir(self, deyimler):
        sonuc = None
        for deyim in deyimler:
            sonuc = self.calistir(deyim)
        return sonuc

    def _ziyaret_SayiDugumu(self, d):
        return d.deger

    def _ziyaret_MetinDugumu(self, d):
        return d.deger

    def _ziyaret_BicimliMetinDugumu(self, d):
        sonuc = []
        for p in d.parcalar:
            if isinstance(p, str):
                sonuc.append(p)
            else:
                deger = self.yorumla(p)
                sonuc.append(deger_metinlestir(deger))
        return "".join(sonuc)

    def _ziyaret_MantikDugumu(self, d):
        return d.deger

    def _ziyaret_BosDugumu(self, d):
        return None

    def _ziyaret_ListeDugumu(self, d):
        return [self.yorumla(e) for e in d.elemanlar]

    def _ziyaret_ListeUreticiDugumu(self, d):
        koleksiyon = self.yorumla(d.koleksiyon)
        ad2 = d.degisken_adi2
        try:
            ogeler = gez(koleksiyon) if ad2 is None else gez_ikili(koleksiyon)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

        kume_mi = getattr(d, "kume", False)  # {ifade her x için ...}: öğeler sırayla kümeye eklenir
        sonuc = Kume() if kume_mi else []
        uretici_ortami = Ortam(ebeveyn=self.ortam, ad="küme kurucu")
        eski_ortam = self.ortam
        try:
            self.ortam = uretici_ortami
            for eleman in ogeler:
                if ad2 is None:
                    uretici_ortami.tanimla(d.degisken_adi, eleman)
                else:
                    uretici_ortami.tanimla(d.degisken_adi, eleman[0])
                    uretici_ortami.tanimla(ad2, eleman[1])
                if d.kosul is not None:
                    if not dogru_mu(self.yorumla(d.kosul)):
                        continue
                if kume_mi:
                    deger = self.yorumla(d.ifade)
                    try:
                        sonuc.ekle(deger)
                    except CalismaZamaniHatasi as h:
                        raise self._konum_ekle(h, d.ifade)
                else:
                    sonuc.append(self.yorumla(d.ifade))
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        finally:
            self.ortam = eski_ortam
        return sonuc

    def _ziyaret_SozlukUreticiDugumu(self, d):
        koleksiyon = self.yorumla(d.koleksiyon)
        ad2 = d.degisken_adi2
        try:
            ogeler = gez(koleksiyon) if ad2 is None else gez_ikili(koleksiyon)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

        sonuc = {}
        uretici_ortami = Ortam(ebeveyn=self.ortam, ad="sözlük kurucu")
        eski_ortam = self.ortam
        try:
            self.ortam = uretici_ortami
            for eleman in ogeler:
                if ad2 is None:
                    uretici_ortami.tanimla(d.degisken_adi, eleman)
                else:
                    uretici_ortami.tanimla(d.degisken_adi, eleman[0])
                    uretici_ortami.tanimla(ad2, eleman[1])
                if d.kosul is not None:
                    if not dogru_mu(self.yorumla(d.kosul)):
                        continue
                anahtar = self.yorumla(d.anahtar)
                deger = self.yorumla(d.deger)
                try:
                    sonuc[anahtar] = deger
                except TypeError:
                    raise CalismaZamaniHatasi(
                        f"Sözlük anahtarı olarak {turkce_tur_adi(anahtar)} türü kullanılamaz.",
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                        ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
                    ) from None
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        finally:
            self.ortam = eski_ortam
        return sonuc

    def _ziyaret_YoksaDugumu(self, d):
        sol = self.yorumla(d.sol)
        if sol is not None:
            return sol
        return self.yorumla(d.sag)

    def _ziyaret_KosulIfadesiDugumu(self, d):
        for kosul_d, deger_d in d.dallar:
            if dogru_mu(self.yorumla(kosul_d)):
                return self.yorumla(deger_d)
        return self.yorumla(d.varsayilan)

    def _secim_deseni_eslesir_mi(self, hedef_deger, desen):
        for tek in secim_desenleri(desen):
            if isinstance(tek, AralikDeseniDugumu):
                bas = self.yorumla(tek.baslangic)
                bit = self.yorumla(tek.bitis)
                try:
                    if secim_aralik_eslesir_mi(hedef_deger, bas, bit):
                        return True
                except CalismaZamaniHatasi as e:
                    raise self._konum_ekle(e, tek)
            else:
                if hedef_deger == self.yorumla(tek):
                    return True
        return False

    def _ziyaret_SecimIfadesiDugumu(self, d):
        hedef_deger = self.yorumla(d.hedef)
        for desen, deger_d in d.durumlar:
            if self._secim_deseni_eslesir_mi(hedef_deger, desen):
                return self.yorumla(deger_d)
        return self.yorumla(d.varsayilan)

    def _ziyaret_SozlukDugumu(self, d):
        sozluk = {}
        for anahtar_d, deger_d in d.ciftler:
            anahtar = self.yorumla(anahtar_d)
            deger = self.yorumla(deger_d)
            try:
                sozluk[anahtar] = deger
            except TypeError:
                raise CalismaZamaniHatasi(
                    f"Sözlük anahtarı olarak {turkce_tur_adi(anahtar)} türü kullanılamaz.",
                    satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
                )
        return sozluk

    def _ziyaret_IcindeDugumu(self, d):
        eleman = self.yorumla(d.eleman)
        koleksiyon = self.yorumla(d.koleksiyon)
        try:
            bulundu = icinde(eleman, koleksiyon)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

        return not bulundu if d.degil else bulundu

    def _ziyaret_DegiskenDugumu(self, d, cagri_mi=False):
        return self.ortam.getir(
            d.ad, satir=d.satir, sutun=d.sutun,
            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
            cagri_mi=cagri_mi
        )

    # -------------------------------------------------------------
    # Ziyaretçi Metotları: İşlemler
    # -------------------------------------------------------------
    def _ziyaret_TekTerimliIslemDugumu(self, d):
        deger = self.yorumla(d.ifade)
        try:
            return tekli(d.islec, deger)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_IkiTerimliIslemDugumu(self, d):
        # Kısa devre mantıksal işlemler (ve / veya)
        if d.islec == 've':
            sol = self.yorumla(d.sol)
            if not sol:
                return sol
            return self.yorumla(d.sag)

        if d.islec == 'veya':
            sol = self.yorumla(d.sol)
            if sol:
                return sol
            return self.yorumla(d.sag)

        if d.zincirli:
            return self._zincir_degerlendir(d)[0]

        sol = self.yorumla(d.sol)
        sag = self.yorumla(d.sag)
        return self._islem_uygula(sol, d.islec, sag, d)

    def _ziyaret_OrneklerDugumu(self, d):
        """'örnekler:' bloğu normal çalışmada hesaplanmaz; 'petek test' ifadeleri modül bittikten sonra çalıştırır."""
        return None

    def _ziyaret_KumeDugumu(self, d):
        """Küme değişmezi {1, 2, 3}: öğeler soldan sağa hesaplanır; değişmez olmayan öğe konumlu hata verir."""
        kume = Kume()
        for e in d.elemanlar:
            deger = self.yorumla(e)
            try:
                kume.ekle(deger)
            except CalismaZamaniHatasi as h:
                raise self._konum_ekle(h, e)
        return kume

    def _zincir_degerlendir(self, d):
        """Zincirli karşılaştırma ('a < b < c'): her terim bir kez ve soldan sağa hesaplanır; bir halka yanlışsa
        sağındaki terimler hesaplanmaz (Python'daki gibi). (sonuç, son terimin değeri) döndürür."""
        if d.zincirli:
            onceki, sol = self._zincir_degerlendir(d.sol)
            if not dogru_mu(onceki):
                return onceki, None
        else:
            sol = self.yorumla(d.sol)
        sag = self.yorumla(d.sag)
        return self._islem_uygula(sol, d.islec, sag, d), sag

    def _islem_uygula(self, sol, islec, sag, d):
        """İki değere işleci uygular; d hata konumunu verir (+=, -= gibi atamalar da bunu kullanır)."""
        try:
            return islem(sol, islec, sag)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        except (ArithmeticError, RecursionError) as e:  # ondalık taşma, çok derin yapı karşılaştırması
            raise ic_hata_isaretle(CalismaZamaniHatasi(
                istisna_turkce(e), satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
            ), e) from None

    # -------------------------------------------------------------
    # Ziyaretçi Metotları: Çağrı ve İndeks
    # -------------------------------------------------------------
    def _sol_deger_oku_ve_yazici_olustur(self, dugum, onceden_deger=_BULUNAMADI):
        """
        Verilen sol-değer AST düğümünü (DegiskenDugumu, IndeksErisimDugumu, NitelikErisimDugumu)
        bir kez değerlendirerek (mevcut_deger, geri_yaz_fn) çiftini döndürür.
        """
        cagiran_ortam = self.ortam
        if isinstance(dugum, DegiskenDugumu):
            ad = dugum.ad
            deger = onceden_deger if onceden_deger is not _BULUNAMADI else self.yorumla(dugum)
            def _yaz(yeni_deger):
                cagiran_ortam.ata(
                    ad, yeni_deger, satir=dugum.satir, sutun=dugum.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                )
            return deger, _yaz
        elif isinstance(dugum, IndeksErisimDugumu):
            koleksiyon = self.yorumla(dugum.hedef)
            indeks = self.yorumla(dugum.indeks)
            uzaklik_mi = bool(getattr(dugum, "uzaklik_mi", False))
            try:
                deger = uzaklik_al(koleksiyon, indeks) if uzaklik_mi else sira_al(koleksiyon, indeks)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, dugum)
            def _yaz(yeni_deger):
                if uzaklik_mi:
                    uzaklik_ata(koleksiyon, indeks, yeni_deger)
                else:
                    sira_ata(koleksiyon, indeks, yeni_deger)
            return deger, _yaz
        elif isinstance(dugum, NitelikErisimDugumu):
            nesne = self.yorumla(dugum.hedef)
            nitelik = dugum.nitelik
            deger = self._nitelik_oku(dugum, nesne)
            def _yaz(yeni_deger):
                nitelik_ata(nesne, nitelik, yeni_deger)
            return deger, _yaz
        else:
            deger = onceden_deger if onceden_deger is not _BULUNAMADI else self.yorumla(dugum)
            return deger, None

    def _argumanlari_degerlendir(self, d):
        konumsal = []
        adli = []
        for arg in d.argumanlar:
            if isinstance(arg, AdliArgumanDugumu):
                adli.append((arg.ad, self.yorumla(arg.deger), arg.satir, arg.sutun))
            else:
                konumsal.append(self.yorumla(arg))
        return konumsal, adli

    def _ortaklik_alan_cagir(self, hedef_adi, kok, alici, konumsal, adli, d):
        if adli:
            mesaj, ipucu = ortaklik_hata_bilgisi("alan_adli", hedef_adi, kok)
            raise CalismaZamaniHatasi(mesaj, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu)
        if len(konumsal) < 1:
            mesaj, ipucu = ortaklik_hata_bilgisi("alan_eksik", hedef_adi, kok)
            raise CalismaZamaniHatasi(mesaj, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu)
        v0 = alici.nitelikler[kok]
        for bi in konumsal:
            if isinstance(bi, dict) and not isinstance(bi, ModulNesnesi):
                raise CalismaZamaniHatasi(
                    f'Sözlükte nokta erişimi desteklenmiyor; sözlük["{kok}"] yaz.',
                    satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu=NOKTA_ERISIMI_IPUCU
                )
            try:
                vi = nitelik_al(bi, kok)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)
            if not islem(v0, "==", vi):
                return False
        return True

    def _ortaklik_islev_cagir(self, hedef_adi, kok, kok_fn, adaylar, adli, d, ufcs=False):
        if len(adaylar) < 2:
            mesaj, ipucu = ortaklik_hata_bilgisi("islev_eksik", hedef_adi, kok, ufcs=ufcs)
            raise CalismaZamaniHatasi(mesaj, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=ipucu)
        v0 = self._hedefi_cagir(kok_fn, kok, [adaylar[0]], adli, d, yerlesik_param_ara=True)
        for aday in adaylar[1:]:
            vi = self._hedefi_cagir(kok_fn, kok, [aday], adli, d, yerlesik_param_ara=True)
            if not islem(v0, "==", vi):
                return False
        return True

    def _ziyaret_IslevCagrisiDugumu(self, d, onceden_alici=_BULUNAMADI, yakalanan_ilk=None):
        ufcs_alici = _BULUNAMADI
        ufcs_yazici = None
        yerlesik_param_ara = True
        if isinstance(d.hedef, DegiskenDugumu):
            hedef_adi = d.hedef.ad
            bulunan = self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI)
            if bulunan is _BULUNAMADI:
                kok = ortaklik_koku(hedef_adi)
                if kok is not None:
                    kok_fn = self.ortam.bul_veya_yok(kok, _BULUNAMADI)
                    if kok_fn is not _BULUNAMADI and callable(kok_fn):
                        if isinstance(self, SistemYorumlayici):
                            raise CalismaZamaniHatasi(
                                SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                            )
                        konumsal, adli = self._argumanlari_degerlendir(d)
                        if yakalanan_ilk is not None and konumsal:
                            yakalanan_ilk.append(konumsal[0])
                        return self._ortaklik_islev_cagir(hedef_adi, kok, kok_fn, konumsal, adli, d, ufcs=False)
                hedef = self._ziyaret_DegiskenDugumu(d.hedef, cagri_mi=True)
            else:
                hedef = bulunan
        elif isinstance(d.hedef, NitelikErisimDugumu):
            if onceden_alici is not _BULUNAMADI:
                alici, ufcs_yazici = onceden_alici, None
            else:
                alici, ufcs_yazici = self._sol_deger_oku_ve_yazici_olustur(d.hedef.hedef)
            hedef_adi = d.hedef.nitelik
            if isinstance(alici, dict) and not isinstance(alici, ModulNesnesi):
                # 9.1: Sözlükte nokta çağrısı yalnızca görünür UFCS işlevleri içindir
                ufcs_fn = self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI)
                if ufcs_fn is not _BULUNAMADI and callable(ufcs_fn):
                    hedef = ufcs_fn
                    ufcs_alici = alici
                    yerlesik_param_ara = True
                else:
                    kok = ortaklik_koku(hedef_adi)
                    kok_fn = self.ortam.bul_veya_yok(kok, _BULUNAMADI) if kok is not None else _BULUNAMADI
                    if kok is not None and kok_fn is not _BULUNAMADI and callable(kok_fn):
                        if isinstance(self, SistemYorumlayici):
                            raise CalismaZamaniHatasi(
                                SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                            )
                        konumsal, adli = self._argumanlari_degerlendir(d)
                        return self._ortaklik_islev_cagir(hedef_adi, kok, kok_fn, [alici] + konumsal, adli, d, ufcs=True)
                    if hedef_adi == "eklen":
                        raise tanimsiz_ad_hatasi(
                            hedef_adi, satir=d.hedef.satir, sutun=d.hedef.sutun,
                            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, cagri_mi=True
                        )
                    alici_adi = getattr(d.hedef.hedef, "ad", None) or "sözlük"
                    raise self._konum_ekle(
                        CalismaZamaniHatasi(
                            f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{hedef_adi}"](...) yaz.',
                            ipucu=self._nokta_ipucu(hedef_adi, alici, cagri_mi=True)
                        ),
                        d.hedef
                    )
            else:
                try:
                    hedef = nitelik_al(alici, hedef_adi)
                    yerlesik_param_ara = False
                except CalismaZamaniHatasi as nitelik_hatasi:
                    ufcs_fn = self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI)
                    if type(alici) is ModulNesnesi:  # ad alanı: dışarıdaki işlev modülün kendisiyle çağrılmaz
                        if not getattr(nitelik_hatasi, "yukleniyor_hatasi", False) and ufcs_fn is not _BULUNAMADI and callable(ufcs_fn):
                            nitelik_hatasi.ipucu = modul_disi_ipucu(hedef_adi)
                        raise self._konum_ekle(nitelik_hatasi, d.hedef)
                    if ufcs_fn is not _BULUNAMADI and callable(ufcs_fn):
                        hedef = ufcs_fn
                        ufcs_alici = alici
                        yerlesik_param_ara = True
                    else:
                        kok = ortaklik_koku(hedef_adi)
                        if kok is not None:
                            if isinstance(alici, OrnekNesnesi) and kok in alici.nitelikler:
                                if isinstance(self, SistemYorumlayici):
                                    raise CalismaZamaniHatasi(
                                        SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                                        dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                                    )
                                konumsal, adli = self._argumanlari_degerlendir(d)
                                return self._ortaklik_alan_cagir(hedef_adi, kok, alici, konumsal, adli, d)
                            kok_fn = self.ortam.bul_veya_yok(kok, _BULUNAMADI)
                            if kok_fn is not _BULUNAMADI and callable(kok_fn):
                                if isinstance(self, SistemYorumlayici):
                                    raise CalismaZamaniHatasi(
                                        SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                                        dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                                    )
                                konumsal, adli = self._argumanlari_degerlendir(d)
                                return self._ortaklik_islev_cagir(hedef_adi, kok, kok_fn, [alici] + konumsal, adli, d, ufcs=True)
                        if hedef_adi == "eklen":
                            raise tanimsiz_ad_hatasi(
                                hedef_adi, satir=d.hedef.satir, sutun=d.hedef.sutun,
                                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, cagri_mi=True
                            )
                        raise self._nokta_hatasi(nitelik_hatasi, d.hedef, alici, cagri_mi=True)
        else:
            hedef = self.yorumla(d.hedef)
            hedef_adi = getattr(d.hedef, 'ad', 'işlev')

        if not callable(hedef):
            raise CalismaZamaniHatasi(
                islev_degil_iletisi(hedef_adi, turkce_tur_adi(hedef)),
                satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=islev_degil_ipucu(hedef_adi if isinstance(d.hedef, DegiskenDugumu) else None, turkce_tur_adi(hedef),
                                        not d.argumanlar)
            )

        k_islev = hedef.islev if isinstance(hedef, BagliMetot) else (hedef if isinstance(hedef, KullaniciIslevi) else None)
        p_degisir = getattr(k_islev, "parametre_degisir", None) if k_islev else None
        geri_yazicilar = None
        adli_argumanlar = []
        if not p_degisir:
            # Hızlı yol: 'değişir' parametresi yok (eğitim kipindeki bütün işlevler ve yerleşikler);
            # geri yazıcı ve hal eki eşlemesi gerekmez.
            konumsal_argumanlar = [] if ufcs_alici is _BULUNAMADI else [ufcs_alici]
            for arg in d.argumanlar:
                if isinstance(arg, AdliArgumanDugumu):
                    adli_argumanlar.append((arg.ad, self.yorumla(arg.deger), arg.satir, arg.sutun))
                else:
                    konumsal_argumanlar.append(self.yorumla(arg))
        else:
            if isinstance(hedef, BagliMetot) and k_islev.parametreler and k_islev.parametreler[0] in ("bu", "kendisi"):
                hedef_paramlar = list(k_islev.parametreler[1:])
            else:
                hedef_paramlar = list(k_islev.parametreler)

            geri_yazicilar = {}
            pos_idx = 0
            if ufcs_alici is not _BULUNAMADI:
                konumsal_argumanlar = [ufcs_alici]
                if hedef_paramlar and p_degisir.get(hedef_paramlar[0], False) and ufcs_yazici is not None:
                    geri_yazicilar[hedef_paramlar[0]] = ufcs_yazici
                pos_idx = 1
            else:
                konumsal_argumanlar = []

            for arg in d.argumanlar:
                if isinstance(arg, AdliArgumanDugumu):
                    cozulen_p = hal_eki_parametre_esle(arg.ad, hedef_paramlar) if hedef_paramlar else None
                    if cozulen_p and p_degisir.get(cozulen_p, False):
                        val, yaz_fn = self._sol_deger_oku_ve_yazici_olustur(arg.deger)
                        if yaz_fn is not None:
                            geri_yazicilar[cozulen_p] = yaz_fn
                    else:
                        val = self.yorumla(arg.deger)
                    adli_argumanlar.append((arg.ad, val, arg.satir, arg.sutun))
                else:
                    cozulen_p = hedef_paramlar[pos_idx] if pos_idx < len(hedef_paramlar) else None
                    pos_idx += 1
                    if cozulen_p and p_degisir.get(cozulen_p, False):
                        val, yaz_fn = self._sol_deger_oku_ve_yazici_olustur(arg)
                        if yaz_fn is not None:
                            geri_yazicilar[cozulen_p] = yaz_fn
                    else:
                        val = self.yorumla(arg)
                    konumsal_argumanlar.append(val)

        if yakalanan_ilk is not None and konumsal_argumanlar:
            yakalanan_ilk.append(konumsal_argumanlar[0])

        # Kullanıcı işlevi / bağlı metotta *args (CALL_FUNCTION_EX) ve tp_call kullanmadan doğrudan _cagir çağrısı:
        # CPython 3.12'nin 1500'lük C özyineleme sınırına (Py_C_RECURSION_LIMIT) takılmadan saf Python çerçevesinde ilerler.
        if isinstance(hedef, (KullaniciIslevi, BagliMetot)):
            try:
                return hedef._cagir(konumsal_argumanlar, adli_argumanlar, d.satir, d.sutun, geri_yazicilar, self)
            except RecursionError:
                raise self._ozyineleme_hatasi(d) from None

        return self._hedefi_cagir(hedef, hedef_adi, konumsal_argumanlar, adli_argumanlar, d,
                                  yerlesik_param_ara=yerlesik_param_ara, geri_yazicilar=geri_yazicilar)

    def _hedefi_cagir(self, hedef, hedef_adi, konumsal_argumanlar, adli_argumanlar, d, yerlesik_param_ara=True, geri_yazicilar=None):
        if isinstance(hedef, (KullaniciIslevi, BagliMetot)):
            try:
                return hedef._cagir(konumsal_argumanlar, adli_argumanlar, d.satir, d.sutun, geri_yazicilar, self)
            except RecursionError:
                raise self._ozyineleme_hatasi(d) from None
        elif isinstance(hedef, KalipNesnesi):
            try:
                return hedef._cagir(konumsal_argumanlar, adli_argumanlar, d.satir, d.sutun, self)
            except RecursionError:
                raise self._ozyineleme_hatasi(d) from None
        else:
            # Dahili Python işlevi / Yerleşik işlev
            bilgi = getattr(hedef, "_petek_bilgi", None)
            if bilgi is None and yerlesik_param_ara and hedef_adi in YERLESIK_PARAMETRELERI:
                bilgi = (hedef_adi, YERLESIK_PARAMETRELERI[hedef_adi])

            if bilgi is not None:
                islev_gercek_adi, param_listesi = bilgi
                if hedef_adi in getattr(hedef, "_petek_adlari", ()):  # iletide çağrıdaki ad (ör. en_kucuk, sil)
                    islev_gercek_adi = hedef_adi
                parametreler = [p[0] for p in param_listesi]
                varsayilan_thunks = {p[0]: (lambda v=p[1]: v) for p in param_listesi if p[1] is not _VARSAYILAN_YOK}

                baglanan = _calisma_parametreleri_bagla(
                    islev_adi=islev_gercek_adi,
                    parametreler=parametreler,
                    varsayilan_hesaplayicilar=varsayilan_thunks,
                    argumanlar=konumsal_argumanlar,
                    adli_argumanlar=adli_argumanlar,
                    satir=d.satir,
                    sutun=d.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    is_kalip=False
                )
                sirali_arglar = [baglanan[p] for p in parametreler]
                try:
                    return hedef(*sirali_arglar)
                except RecursionError:
                    raise self._ozyineleme_hatasi(d, yerlesik=True) from None
                except BrokenPipeError:  # çıktı borusu kapandı: program durur, 'dene' ile yakalanmaz
                    raise
                except PetekHatasi as hata:
                    if not hata.satir:
                        hata.satir, hata.sutun = d.satir, d.sutun
                        hata.dosya_adi, hata.kaynak_kod = self.dosya_adi, self.kaynak_kod
                    raise
                except TypeError as te:
                    alici_ifadesi = getattr(getattr(d.hedef, 'hedef', None), 'ad', None) if isinstance(d.hedef, NitelikErisimDugumu) else None
                    raise yerlesik_cagri_hatasi_isle(
                        hedef, hedef_adi, sirali_arglar, kwargs={}, te=te,
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                        alici_ifadesi=alici_ifadesi
                    ) from None
                except Exception as e:
                    raise ic_hata_isaretle(CalismaZamaniHatasi(
                        istisna_turkce(e),
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                    ), e) from None
            else:
                if adli_argumanlar:
                    raise CalismaZamaniHatasi(
                        f"'{hedef_adi}' yerleşik işlevi adlı argüman desteklemiyor.",
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                    )
                try:
                    return hedef(*konumsal_argumanlar)
                except RecursionError:
                    raise self._ozyineleme_hatasi(d, yerlesik=True) from None
                except BrokenPipeError:  # çıktı borusu kapandı: program durur, 'dene' ile yakalanmaz
                    raise
                except PetekHatasi as hata:
                    if not hata.satir:
                        hata.satir, hata.sutun = d.satir, d.sutun
                        hata.dosya_adi, hata.kaynak_kod = self.dosya_adi, self.kaynak_kod
                    raise
                except TypeError as te:
                    alici_ifadesi = getattr(getattr(d.hedef, 'hedef', None), 'ad', None) if isinstance(d.hedef, NitelikErisimDugumu) else None
                    raise yerlesik_cagri_hatasi_isle(
                        hedef, hedef_adi, konumsal_argumanlar, kwargs={}, te=te,
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                        alici_ifadesi=alici_ifadesi
                    ) from None
                except Exception as e:
                    raise ic_hata_isaretle(CalismaZamaniHatasi(
                        istisna_turkce(e),
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                    ), e) from None

    def _ziyaret_EngelliCagriDugumu(self, d):
        if dogru_mu(self.yorumla(d.kosul)):
            return None
        return self.yorumla(d.cagri)

    def _ziyaret_AkisCagriDugumu(self, d):
        cagri = d.cagri
        if isinstance(cagri.hedef, NitelikErisimDugumu):
            v = self.yorumla(cagri.hedef.hedef)
            self._ziyaret_IslevCagrisiDugumu(cagri, onceden_alici=v)
            return v
        if not any(not isinstance(a, AdliArgumanDugumu) for a in cagri.argumanlar):
            raise CalismaZamaniHatasi(
                f"'){d.ek}' eki için çağrıda en az bir alıcı veya konumsal argüman bulunmalıdır.",
                satir=d.satir, sutun=d.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=f"Örnek: liste.ekle(x){d.ek} veya ekle(liste, x){d.ek}"
            )
        yakalanan = []
        self._ziyaret_IslevCagrisiDugumu(cagri, yakalanan_ilk=yakalanan)
        return yakalanan[0]

    def _ziyaret_ZincirCagriDugumu(self, d):
        sonuc = self.yorumla(d.cagri)
        if sonuc is None:
            return None
        if isinstance(d.isleyici, DegiskenDugumu):
            isleyici = self._ziyaret_DegiskenDugumu(d.isleyici, cagri_mi=True)
        else:
            isleyici = self.yorumla(d.isleyici)
        hedef_adi = getattr(d.isleyici, "ad", None) or getattr(d.isleyici, "nitelik", "işlev")
        if not callable(isleyici):
            raise CalismaZamaniHatasi(
                islev_degil_iletisi(hedef_adi, turkce_tur_adi(isleyici)),
                satir=d.isleyici.satir, sutun=d.isleyici.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu=islev_degil_ipucu(hedef_adi if isinstance(d.isleyici, DegiskenDugumu) else None, turkce_tur_adi(isleyici))
            )
        return self._hedefi_cagir(isleyici, hedef_adi, [sonuc], [], d, yerlesik_param_ara=True)

    def _ozyineleme_hatasi(self, d, yerlesik=False):
        ad = getattr(d.hedef, 'ad', None) or getattr(d.hedef, 'nitelik', None) or "işlev"
        mesaj, ipucu = derinlik_siniri_iletisi(ad) if yerlesik else ozyineleme_iletisi(ad)
        return CalismaZamaniHatasi(mesaj, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi,
                                   kaynak_kod=self.kaynak_kod, ipucu=ipucu)

    def _ziyaret_KisaIslevDugumu(self, d):
        govde = [DondurDugumu(d.govde, satir=d.satir, sutun=d.sutun)]
        return KullaniciIslevi(
            ad="isimsiz",
            parametreler=d.parametreler,
            govde=govde,
            kapanis_ortami=self.ortam,
            yorumlayici=self,
            varsayilanlar=getattr(d, 'varsayilanlar', {})
        )

    def _ziyaret_DilimDugumu(self, d):
        hedef = self.yorumla(d.hedef)
        baslangic = self.yorumla(d.baslangic) if d.baslangic is not None else None
        bitis = self.yorumla(d.bitis) if d.bitis is not None else None
        adim = self.yorumla(d.adim) if d.adim is not None else None
        try:
            return dilim(hedef, baslangic, bitis, adim)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_IndeksErisimDugumu(self, d):
        hedef = self.yorumla(d.hedef)
        indeks = self.yorumla(d.indeks)
        try:
            if getattr(d, "uzaklik_mi", False):
                return uzaklik_al(hedef, indeks)
            return sira_al(hedef, indeks)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_NitelikErisimDugumu(self, d):
        return self._nitelik_oku(d, self.yorumla(d.hedef))

    # -------------------------------------------------------------
    # Ziyaretçi Metotları: Deyimler ve Akış Kontrolü
    # -------------------------------------------------------------
    def _ziyaret_AtamaDugumu(self, d):
        # Değişkene atama
        if isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            if d.islec == '=':
                self._kapsam_uyarisi_denetle(ad, d.satir)
                yeni_deger = self.yorumla(d.deger)
            else:
                eski_deger = self.ortam.getir(
                    ad, satir=d.hedef.satir, sutun=d.hedef.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                )
                deger = self.yorumla(d.deger)
                yeni_deger = self._bilesik_atama_degeri(eski_deger, d, deger)

            self.ortam.ata(
                ad, yeni_deger, satir=d.satir, sutun=d.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
            )
            return yeni_deger

        # Nesne niteliğine atama: hedef.nitelik = deger
        elif isinstance(d.hedef, NitelikErisimDugumu):
            nesne = self.yorumla(d.hedef.hedef)
            nitelik = d.hedef.nitelik

            if isinstance(nesne, dict) and not isinstance(nesne, ModulNesnesi):
                alici_adi = getattr(d.hedef.hedef, "ad", None) or "sözlük"
                raise self._konum_ekle(
                    CalismaZamaniHatasi(
                        f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{nitelik}"] yaz.',
                        ipucu=NOKTA_ERISIMI_IPUCU
                    ),
                    d
                )

            try:
                if d.islec == '=':
                    deger = self.yorumla(d.deger)
                    return nitelik_ata(nesne, nitelik, deger)
                else:
                    eski_deger = nitelik_al(nesne, nitelik)
                    deger = self.yorumla(d.deger)
                    yeni_deger = self._bilesik_atama_degeri(eski_deger, d, deger)
                    return nitelik_ata(nesne, nitelik, yeni_deger)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)

        # Liste veya Sözlük elemanına atama: hedef[indeks] = deger
        elif isinstance(d.hedef, IndeksErisimDugumu):
            koleksiyon = self.yorumla(d.hedef.hedef)
            indeks = self.yorumla(d.hedef.indeks)
            uzaklik_mi = bool(getattr(d.hedef, "uzaklik_mi", False))

            if isinstance(koleksiyon, dict) and not uzaklik_mi:
                if d.islec == '=':
                    yeni_deger = self.yorumla(d.deger)
                else:
                    try:
                        var_mi = icinde(indeks, koleksiyon)  # değişmez olmayan anahtarda Türkçe hata
                    except CalismaZamaniHatasi as e:
                        raise self._konum_ekle(e, d)
                    if not var_mi:
                        raise self._konum_ekle(CalismaZamaniHatasi(
                            f"'{metne(indeks)}' anahtarı sözlükte bulunmadığından '{d.islec}' işlemi yapılamaz.",
                            satir=d.satir
                        ), d)
                    eski = koleksiyon[indeks]
                    deger = self.yorumla(d.deger)
                    yeni_deger = self._bilesik_atama_degeri(eski, d, deger)
                try:
                    sira_ata(koleksiyon, indeks, yeni_deger)
                    return yeni_deger
                except CalismaZamaniHatasi as e:
                    raise self._konum_ekle(e, d)

            if d.islec == '=':
                yeni_deger = self.yorumla(d.deger)
            else:
                try:
                    eski = uzaklik_al(koleksiyon, indeks) if uzaklik_mi else sira_al(koleksiyon, indeks)
                except CalismaZamaniHatasi as e:
                    raise self._konum_ekle(e, d)
                deger = self.yorumla(d.deger)
                yeni_deger = self._bilesik_atama_degeri(eski, d, deger)

            try:
                if uzaklik_mi:
                    uzaklik_ata(koleksiyon, indeks, yeni_deger)
                else:
                    sira_ata(koleksiyon, indeks, yeni_deger)
                return yeni_deger
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)

    def _bilesik_atama_degeri(self, eski_deger, d, deger):
        """x += 1 gibi atamalarda yeni değeri '+', '-', '*', '/', '//', '%' işlemlerinin kurallarıyla hesaplar."""
        if d.islec not in ('+=', '-=', '*=', '/=', '//=', '%='):
            raise CalismaZamaniHatasi(f"Geçersiz atama işleci: {d.islec}", satir=d.satir)
        return self._islem_uygula(eski_deger, d.islec[:-1], deger, d)

    def _ziyaret_DegiskenTanimDugumu(self, d):
        deger = self.yorumla(d.deger) if d.deger is not None else None
        self.ortam.tanimla(
            d.ad, deger, sabit=d.sabit,
            satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
        )
        return deger

    def _ziyaret_CokluAtamaDugumu(self, d):
        if len(d.degerler) == 1:
            ham = self.yorumla(d.degerler[0])
            try:
                degerler = sira_coz(ham, len(d.hedefler))
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)
        else:
            degerler = [self.yorumla(v) for v in d.degerler]

        for hedef, val in zip(d.hedefler, degerler):
            if d.degisken_tanimi:
                self.ortam.tanimla(
                    hedef.ad, val, sabit=d.sabit,
                    satir=hedef.satir, sutun=hedef.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                )
            elif isinstance(hedef, DegiskenDugumu):
                self._kapsam_uyarisi_denetle(hedef.ad, hedef.satir)
                self.ortam.ata(
                    hedef.ad, val,
                    satir=hedef.satir, sutun=hedef.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                )
            elif isinstance(hedef, NitelikErisimDugumu):
                nesne = self.yorumla(hedef.hedef)
                nitelik = hedef.nitelik
                if isinstance(nesne, dict) and not isinstance(nesne, ModulNesnesi):
                    alici_adi = getattr(hedef.hedef, "ad", None) or "sözlük"
                    raise self._konum_ekle(
                        CalismaZamaniHatasi(
                            f'Sözlükte nokta erişimi desteklenmiyor; {alici_adi}["{nitelik}"] yaz.',
                            ipucu=NOKTA_ERISIMI_IPUCU
                        ),
                        hedef,
                    )
                try:
                    nitelik_ata(nesne, nitelik, val)
                except CalismaZamaniHatasi as e:
                    raise self._konum_ekle(e, hedef)
            elif isinstance(hedef, IndeksErisimDugumu):
                koleksiyon = self.yorumla(hedef.hedef)
                indeks = self.yorumla(hedef.indeks)
                uzaklik_mi = bool(getattr(hedef, "uzaklik_mi", False))
                try:
                    if uzaklik_mi:
                        uzaklik_ata(koleksiyon, indeks, val)
                    else:
                        sira_ata(koleksiyon, indeks, val)
                except CalismaZamaniHatasi as e:
                    raise self._konum_ekle(e, hedef)
        return None

    def _ziyaret_EgerDugumu(self, d):
        kosul_sonucu = self.yorumla(d.kosul)
        if dogru_mu(kosul_sonucu):
            for deyim in d.govde:
                self.calistir(deyim)
            return

        for ek_kosul, ek_govde in d.degilse_egerler:
            if dogru_mu(self.yorumla(ek_kosul)):
                for deyim in ek_govde:
                    self.calistir(deyim)
                return

        for deyim in d.degilse_govde:
            self.calistir(deyim)

    def _ziyaret_IkenDugumu(self, d):
        while dogru_mu(self.yorumla(d.kosul)):
            try:
                for deyim in d.govde:
                    self.calistir(deyim)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_KezTekrarlaDugumu(self, d):
        try:
            adet = tekrar_sayisi(self.yorumla(d.adet))
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        if adet <= 0:
            return
        for _ in range(adet):
            try:
                for deyim in d.govde:
                    self.calistir(deyim)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_OlanaKadarDugumu(self, d):
        while not dogru_mu(self.yorumla(d.kosul)):
            try:
                for deyim in d.govde:
                    self.calistir(deyim)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_SurekliTekrarlaDugumu(self, d):
        while True:
            if self._bitis_zamani is not None and time.monotonic() > self._bitis_zamani:
                raise ZamanAsimiHatasi(
                    f"Program {self.zaman_siniri} saniyelik çalışma süresini aştı ve durduruldu.",
                    satir=d.satir, sutun=d.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu="'sürekli tekrarla' döngüsünden çıkmak için `kır` kullanabilirsin."
                )
            try:
                for deyim in d.govde:
                    self.calistir(deyim)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_IcinDugumu(self, d):
        baslangic = self.yorumla(d.baslangic)
        bitis = self.yorumla(d.bitis)
        adim = self.yorumla(d.adim) if d.adim is not None else 1

        try:
            aralik = aralik_degerleri(baslangic, bitis, adim)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

        deg_adi = d.degisken_adi
        d_satir = d.satir
        d_sutun = d.sutun
        d_dosya = self.dosya_adi
        d_kod = self.kaynak_kod
        ortam = self.ortam

        for deger in aralik:
            self._kapsam_uyarisi_denetle(deg_adi, d_satir)
            ortam.ata(deg_adi, deger, d_satir, d_sutun, d_dosya, d_kod)
            try:
                for deyim in d.govde:
                    self.calistir(deyim)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_HerDugumu(self, d):
        koleksiyon = self.yorumla(d.dizi_ifadesi)

        if getattr(d, 'degisken_adi2', None) is not None:
            try:
                ogeler = gez_ikili(koleksiyon)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)

            try:
                for k, v in ogeler:
                    self._kapsam_uyarisi_denetle(d.degisken_adi, d.satir)
                    self.ortam.ata(d.degisken_adi, k, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
                    self._kapsam_uyarisi_denetle(d.degisken_adi2, d.satir)
                    self.ortam.ata(d.degisken_adi2, v, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
                    try:
                        for deyim in d.govde:
                            self.calistir(deyim)
                    except DevamKontrolu:
                        continue
                    except KirKontrolu:
                        break
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)
        else:
            try:
                ogeler = gez(koleksiyon)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)

            try:
                for eleman in ogeler:
                    self._kapsam_uyarisi_denetle(d.degisken_adi, d.satir)
                    self.ortam.ata(d.degisken_adi, eleman, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
                    try:
                        for deyim in d.govde:
                            self.calistir(deyim)
                    except DevamKontrolu:
                        continue
                    except KirKontrolu:
                        break
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)

    def _ziyaret_SecimDugumu(self, d):
        hedef_deger = self.yorumla(d.hedef)
        eslesti = False

        for durum_desen, govde in d.durumlar:
            if self._secim_deseni_eslesir_mi(hedef_deger, durum_desen):
                eslesti = True
                for deyim in govde:
                    self.calistir(deyim)
                break

        if not eslesti and d.varsayilan:
            for deyim in d.varsayilan:
                self.calistir(deyim)

    def _ziyaret_DeneDugumu(self, d):
        try:
            for deyim in d.dene_govde:
                self.calistir(deyim)
        except (DonusIadesi, KirKontrolu, DevamKontrolu, ZamanAsimiHatasi, BrokenPipeError):
            raise  # BrokenPipeError: çıktı borusu kapandı, program durur ('dene' ile yakalanmaz)
        except Exception as e:
            if ic_hata_mi(e):
                raise  # tanınmayan iç hata ('Beklenmeyen iç hata'): yakala bloğunda kaybolmasın, program durur
            self._yakala_govdesini_calistir(d, hata_metni(e))

    def _yakala_govdesini_calistir(self, d, hata_mesaji):
        """Hata değişkeni bloğa yereldir ('olmazsa h =>' gibi): yalnız onu tutan bir kapsamda çalışılır."""
        eski = self.ortam
        self.ortam = YakalaOrtami(eski, d.hata_degiskeni, hata_mesaji)
        try:
            for deyim in d.yakala_govde:
                self.calistir(deyim)
        finally:
            self.ortam = eski

    def _ziyaret_KullanDugumu(self, d):
        hedef = self.yorumla(d.hedef)
        takma_ad = getattr(d, "takma_ad", None)
        return self._modul_yukle(hedef, satir=d.satir, sutun=d.sutun, iceri_aktar=True, takma_ad=takma_ad)

    def _alt_modul_calistir(self, bulunan_yol, kaynak, modul):
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici

        gercek_yol = os.path.realpath(bulunan_yol)
        kayit = self._kovanlar.get(gercek_yol)
        if kayit is None or kayit[0] != kaynak:
            alt_cozumleyici = SozcukCozumleyici(kaynak, dosya_adi=bulunan_yol)
            alt_belirtecler = alt_cozumleyici.belirtecleri_al()
            alt_ayristirici = SozdizimCozumleyici(alt_belirtecler, dosya_adi=bulunan_yol, kaynak_kod=alt_cozumleyici.kaynak_kod)
            kayit = self._kovanlar[gercek_yol] = (kaynak, alt_cozumleyici.kaynak_kod, alt_ayristirici.ayristir())
        _, kaynak, alt_ast = kayit

        # Kovan, ana programın güvenli kipini, süre sınırını ve kovan tablosunu paylaşır
        alt_yorumlayici = Yorumlayici(
            dosya_adi=bulunan_yol, kaynak_kod=kaynak, uyari_akisi=self.uyari_akisi,
            guvenli_mod=self.guvenli_mod, zaman_siniri=self.zaman_siniri, bitis_zamani=self._bitis_zamani,
            kovan_tablosu=self._kovan_tablosu,
        )
        alt_yorumlayici._kovanlar = self._kovanlar
        # Canlı ad alanı kovan çalışmadan önce bağlanır (dairesel 'kullan' o ana kadarki adları görür)
        modul.bagla(
            alt_yorumlayici._ana_ortam.degerler,
            alt_yorumlayici._ana_ortam.sabitler,
            alt_yorumlayici._ana_ortam.yerlesikler,
        )
        alt_yorumlayici.yorumla(alt_ast)
        return modul

    def _modul_yukle(self, hedef, satir=0, sutun=0, iceri_aktar=False, takma_ad=None):
        modul_sozluk, baglanacak_adlar = modul_yukle(
            hedef=hedef,
            alt_calistir_fn=self._alt_modul_calistir,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            satir=satir,
            sutun=sutun,
            guvenli_mod=self.guvenli_mod,
            bitis_zamani=self._bitis_zamani,
            kovan_tablosu=self._kovan_tablosu,
        )
        konum = dict(satir=satir, sutun=sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
        if takma_ad:
            self.ortam.tanimla(takma_ad, modul_sozluk, **konum)
        elif iceri_aktar:
            for k, v in modul_sozluk.items():
                self.ortam.tanimla(k, v, **konum)
            for ad in baglanacak_adlar:
                self.ortam.tanimla(ad, modul_sozluk, **konum)
        return modul_sozluk

    def _ziyaret_IslevTanimDugumu(self, d):
        donus_t = getattr(d, 'donus_turu', None)
        coz_donus = getattr(d, 'cozulmus_donus_turu', None) or (donus_t.metin() if donus_t is not None else "")
        sonuc_sarmala = bool(coz_donus and sonuc_turlerini_ayir(coz_donus) is not None)
        islev = KullaniciIslevi(
            ad=d.ad,
            parametreler=d.parametreler,
            govde=d.govde,
            kapanis_ortami=self.ortam,
            yorumlayici=self,
            varsayilanlar=getattr(d, 'varsayilanlar', {}),
            parametre_degisir=getattr(d, 'parametre_degisir', {}),
            sonuc_sarmala=sonuc_sarmala,
        )
        self.ortam.tanimla(d.ad, islev, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
        return islev

    def _ziyaret_DondurDugumu(self, d):
        deger = self.yorumla(d.deger) if d.deger is not None else None
        raise DonusIadesi(deger)

    def _ziyaret_HataDondurDugumu(self, d):
        deger = self.yorumla(d.deger)
        raise DonusIadesi(SistemSonuc(False, None, deger))

    def _ziyaret_SozlesmeDugumu(self, d):
        if not dogru_mu(self.yorumla(d.kosul)):
            if d.mesaj is not None:
                m_val = self.yorumla(d.mesaj)
                mesaj = m_val if isinstance(m_val, str) else metne(m_val)
            else:
                mesaj = "Sözleşme sağlanmadı."
            raise DogrulamaHatasi(
                mesaj,
                satir=d.satir,
                sutun=d.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
            )
        return None

    def _ziyaret_OlmazsaDugumu(self, d):
        if d.kip == "dondur" and self._yerel.derinlik == 0:
            raise CalismaZamaniHatasi(
                "'olmazsa döndür' yalnızca işlev içinde kullanılabilir.",
                satir=d.satir, sutun=d.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Üst düzeyde varsayılan değer ('olmazsa değer') veya hata yakalama ('olmazsa h => ...') kullan."
            )
        try:
            sol = self.yorumla(d.sol)
        except (DonusIadesi, KirKontrolu, DevamKontrolu, ZamanAsimiHatasi, BrokenPipeError):
            raise
        except Exception as e:
            if ic_hata_mi(e):
                raise  # 'dene' gibi: tanınmayan iç hata yakalanmaz
            hata_mesaji = hata_metni(e)
            if d.kip == "dondur":
                raise DonusIadesi(None)
            if d.kip == "varsayilan":
                return self.yorumla(d.sag)
            if d.kip == "yakala":
                yeni_ortam = Ortam(ebeveyn=self.ortam, ad="olmazsa")
                yeni_ortam.tanimla(d.hata_adi, hata_mesaji, sabit=True)
                eski_ortam = self.ortam
                try:
                    self.ortam = yeni_ortam
                    return self.yorumla(d.sag)
                finally:
                    self.ortam = eski_ortam
            raise
        if isinstance(sol, SistemSonuc):
            if sol.basarili:
                return sol.deger
            if d.kip == "dondur":
                raise DonusIadesi(SistemSonuc(False, None, sol.hata))
            if d.kip == "varsayilan":
                return self.yorumla(d.sag)
            if d.kip == "yakala":
                yeni_ortam = Ortam(ebeveyn=self.ortam, ad="olmazsa")
                yeni_ortam.tanimla(d.hata_adi, sol.hata, sabit=True)
                eski_ortam = self.ortam
                try:
                    self.ortam = yeni_ortam
                    return self.yorumla(d.sag)
                finally:
                    self.ortam = eski_ortam
        return sol

    def _ziyaret_KirDugumu(self, d):
        raise KirKontrolu()

    def _ziyaret_DevamDugumu(self, d):
        raise DevamKontrolu()

    def _ziyaret_IfadeDeyimiDugumu(self, d):
        return self.yorumla(d.ifade)

    def _ziyaret_KalipTanimDugumu(self, d):
        metotlar = {}
        for m in d.metotlar:
            m_donus = getattr(m, 'donus_turu', None)
            m_coz_donus = getattr(m, 'cozulmus_donus_turu', None) or (m_donus.metin() if m_donus is not None else "")
            m_sonuc_sarmala = bool(m_coz_donus and sonuc_turlerini_ayir(m_coz_donus) is not None)
            metot_islevi = KullaniciIslevi(
                ad=m.ad,
                parametreler=m.parametreler,
                govde=m.govde,
                kapanis_ortami=self.ortam,
                yorumlayici=self,
                varsayilanlar=getattr(m, 'varsayilanlar', {}),
                parametre_degisir=getattr(m, 'parametre_degisir', {}),
                sonuc_sarmala=m_sonuc_sarmala,
            )
            metotlar[m.ad] = metot_islevi

        kalip_nesnesi = KalipNesnesi(
            ad=d.ad,
            alan_deyimleri=d.alanlar,
            metotlar=metotlar,
            kapanis_ortami=self.ortam,
            yorumlayici=self,
            gorunen_ad=getattr(d, 'gorunen_ad', None),
            eklenen_alanlar=d.eklenen_alanlar,
        )
        self.ortam.tanimla(d.ad, kalip_nesnesi, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
        return kalip_nesnesi

    def _ziyaret_AriGorevDugumu(self, d):
        cagri = d.cagri
        if isinstance(cagri, EngelliCagriDugumu):
            if dogru_mu(self.yorumla(cagri.kosul)):
                return None
            cagri = cagri.cagri
        if isinstance(cagri, IslevCagrisiDugumu):
            islev = self.yorumla(cagri.hedef)
            argumanlar, adlilar = [], []
            for a in cagri.argumanlar:  # soldan sağa, ana iş parçacığında hesaplanır
                if isinstance(a, AdliArgumanDugumu):
                    adlilar.append((a.ad, self.yorumla(a.deger), a.satir, a.sutun))
                else:
                    argumanlar.append(self.yorumla(a))
            ad = getattr(cagri.hedef, 'ad', 'işçi_arı')
            if adlilar:
                if not isinstance(islev, (KullaniciIslevi, BagliMetot, KalipNesnesi)):
                    raise CalismaZamaniHatasi(
                        "'arı başlat' ile yerleşik işleve adlı argüman verilemez.",
                        satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                        ipucu="Argümanları sırasıyla ver ya da yerleşiği kendi işlevinin içinden çağır.",
                    )
                hedef_islev = islev
                islev = lambda *konumsal: hedef_islev(*konumsal, adli_argumanlar=adlilar)
        else:
            islev = self.yorumla(cagri)
            argumanlar = []
            ad = getattr(cagri, 'ad', 'işçi_arı')

        gorev = AriGorevi(islev, argumanlar, ad=str(ad), bitis_zamani=self._bitis_zamani)
        return gorev

    def _ziyaret_SuresinceDugumu(self, d):
        kaynak = self.yorumla(d.kaynak)
        eski_ortam = self.ortam
        try:
            self.ortam = YakalaOrtami(eski_ortam, d.ad, kaynak, blok="süresince")
            for deyim in d.govde:
                self.calistir(deyim)
        finally:
            self.ortam = eski_ortam
            if isinstance(kaynak, OrnekNesnesi):
                for y_ad in ("bırakılınca", "birakilinca"):
                    if y_ad in kaynak.kalip.metotlar:
                        BagliMetot(kaynak, kaynak.kalip.metotlar[y_ad])._cagir((), None, d.satir, d.sutun, None, self)
                        break
            elif isinstance(kaynak, SistemBolge):
                kaynak.kapat()


# -----------------------------------------------------------------------------
# Sistem Kipi Yorumlayıcısı (Aşama B2)
# -----------------------------------------------------------------------------

# Sistem kipinde yerleşik olarak ele alınan çağrı adları (bir kez kurulur)
_SISTEM_OZEL_CAGRI_ADLARI = frozenset(
    {
        "tür", "tur", "bayt_boyutu", "Bölge", "Bolge",
        "sıfırla", "sifirla", "kullanılan", "kullanilan", "aktif_mi",
        "kes_böl", "kes_bol", "kes_kalan",
        "bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya",
        "bit_değil", "bit_degil", "sola_kaydır", "sola_kaydir", "sağa_kaydır", "saga_kaydir",
        "mutlak", "karekök", "karekok", "yakın_mı", "yakin_mi",
        "bayt_sayısı", "bayt_sayisi", "karakter_sayısı", "karakter_sayisi",
        "baytlar", "karakterler", "en_büyük", "en_buyuk", "en_küçük", "en_kucuk",
        "uzunluk", "yazdır", "yazdir", "ekle", "ekli", "kopya", "dizi_yap",
        "al", "sil", "anahtarlar", "değerler", "degerler", "temizlen",
    }
    | set(SISTEM_SAR_DOY_ISLEVLERI)
    | set(SISTEM_DONUSUMLERI)
)


class SistemYorumlayici(Yorumlayici):
    """
    Petek Sistem Kipi (# kip: sistem) Başvuru Yorumlayıcısı.
    Eğitim kipi yorumlayıcısını kesinlikle etkilemez ve yavaşlatmaz.
    İşlem ve veri semantiği calisma.py'deki saf işlevlerden alınır.
    """
    IFADE_DUGUMLERI = (
        SayiDugumu, MetinDugumu, MantikDugumu, BosDugumu, ListeDugumu, SozlukDugumu,
        DegiskenDugumu, IkiTerimliIslemDugumu, TekTerimliIslemDugumu,
        IslevCagrisiDugumu, IndeksErisimDugumu, DilimDugumu, BicimliMetinDugumu,
        IcindeDugumu, YoksaDugumu, OlmazsaDugumu, KosulIfadesiDugumu, NitelikErisimDugumu
    )

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", ortam=None, guvenli_mod=False, zaman_siniri=None, izle=False, uyari_akisi=None, izle_kaydi=False, cikti_okuyucu=None):
        self._raii_yigini = []
        self._aktif_bolgeler = []
        super().__init__(
            dosya_adi=dosya_adi, kaynak_kod=kaynak_kod, ortam=ortam,
            guvenli_mod=guvenli_mod, zaman_siniri=zaman_siniri, izle=izle,
            uyari_akisi=uyari_akisi, izle_kaydi=izle_kaydi, cikti_okuyucu=cikti_okuyucu
        )
        if ortam is None:
            self._sistem_ortami_kur()

    def _nokta_ipucu(self, ad, alici, cagri_mi):
        if not isinstance(alici, dict):
            return None
        return SOZLUK_NOKTA_CAGRISI_IPUCU if cagri_mi else NOKTA_ERISIMI_IPUCU

    def _ziyaret_EngelliCagriDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde çağrı engelleme eki (')ma'/'me') desteklenmiyor.",
            satir=d.satir,
            sutun=d.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Koşullu çağrı için 'eğer değil <koşul> ise:' kullan."
        )

    def _ziyaret_AkisCagriDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde çağrı sonu akış eki (')ıp'/')ip') desteklenmiyor.",
            satir=d.satir,
            sutun=d.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde çağrıyı ayrı deyim olarak yazıp nesneyi açıkça kullan."
        )

    def _ziyaret_ZincirCagriDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde çağrı sonu zincirleme eki (')ince(...)') desteklenmiyor.",
            satir=d.satir,
            sutun=d.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde 'belki' değerini 'eğer x != boş ise:' ile denetle."
        )

    def _ziyaret_SecimIfadesiDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde değer üreten seçim ifadesi desteklenmiyor.",
            satir=d.satir,
            sutun=d.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde seçim deyimi veya 'ise ... yoksa' kullan."
        )

    def _ziyaret_CokluAtamaDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde çoklu atama desteklenmiyor.",
            satir=d.satir,
            sutun=d.sutun,
            dosya_adi=self.dosya_adi,
            kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde atamaları ayrı satırlarda yaz."
        )

    def _bolge_bayt_ekle(self, bayt):
        if self._aktif_bolgeler and bayt > 0:
            for b in self._aktif_bolgeler:
                b.ekle_bayt(bayt)

    def _yikici_metot_bul(self, nesne):
        if isinstance(nesne, OrnekNesnesi):
            for y_ad in ("bırakılınca", "birakilinca"):
                if y_ad in nesne.kalip.metotlar:
                    return nesne.kalip.metotlar[y_ad]
        return None

    def _raii_cerceve_ac(self, is_islev=False):
        self._raii_yigini.append({"is_islev": is_islev, "kayitlar": []})

    def _raii_birak(self, nesne):
        if nesne is None:
            return
        if isinstance(nesne, SistemBolge):
            nesne.kapat()
            for idx in range(len(self._aktif_bolgeler) - 1, -1, -1):
                if self._aktif_bolgeler[idx] is nesne:
                    self._aktif_bolgeler.pop(idx)
                    break
            return
        yikici = self._yikici_metot_bul(nesne)
        if yikici is not None:
            BagliMetot(nesne, yikici)()

    def _raii_cerceve_kapat(self, calistir=True):
        if not self._raii_yigini:
            return
        cerceve = self._raii_yigini.pop()
        if not calistir:
            return
        for kayit in reversed(cerceve["kayitlar"]):
            if kayit["tasindi"]:
                continue
            obj = kayit["nesne"] if kayit["nesne"] is not None else kayit["ortam"].degerler.get(kayit["ad"])
            self._raii_birak(obj)

    def _raii_tasindi_isaretle(self, ad, deger):
        for cerceve in reversed(self._raii_yigini):
            for kayit in reversed(cerceve["kayitlar"]):
                if not kayit["suresince"] and not kayit["tasindi"] and kayit["ad"] == ad:
                    mevcut_val = kayit["ortam"].degerler.get(ad)
                    if mevcut_val is deger:
                        kayit["tasindi"] = True
                        return
            if cerceve["is_islev"]:
                break

    def _raii_blok_calistir(self, deyimler, ortam_kur=True, mevcut_ortam=None):
        eski_ortam = self.ortam
        if mevcut_ortam is not None:
            blok_ortam = mevcut_ortam
        elif ortam_kur:
            blok_ortam = Ortam(ebeveyn=eski_ortam, ad="blok")
        else:
            blok_ortam = eski_ortam
        self._raii_cerceve_ac(is_islev=False)
        tuzak_mi = False
        try:
            self.ortam = blok_ortam
            for deyim in deyimler:
                self.calistir(deyim)
        except (DonusIadesi, KirKontrolu, DevamKontrolu):
            raise
        except Exception:
            tuzak_mi = True
            raise
        finally:
            try:
                self._raii_cerceve_kapat(calistir=not tuzak_mi)
            finally:
                self.ortam = eski_ortam

    def _yeni_sistem_ortami(self):
        from petek.yerlesik import yerlesik_ekli
        init_ortam = Ortam()

        # Sistem G/Ç ve temel yerleşikler
        init_ortam.tanimla("yazdır", self._sistem_yazdir)
        init_ortam.tanimla("yazdir", self._sistem_yazdir)
        init_ortam.tanimla("girdi", yerlesik_oku)
        init_ortam.tanimla("metin", self._sistem_metin)
        init_ortam.tanimla("tür", self._sistem_tur)
        init_ortam.tanimla("tur", self._sistem_tur)
        init_ortam.tanimla("uzunluk", self._sistem_uzunluk)
        init_ortam.tanimla("kopya", yerlesik_kopya)
        init_ortam.tanimla("ekle", yerlesik_ekle)
        init_ortam.tanimla("ekli", yerlesik_ekli)
        init_ortam.tanimla("çıkar", yerlesik_cikar)
        init_ortam.tanimla("cikar", yerlesik_cikar)
        init_ortam.tanimla("temizlen", self._sistem_temizlen)
        init_ortam.tanimla("al", self._sistem_al)
        init_ortam.tanimla("sil", self._sistem_sil)
        init_ortam.tanimla("anahtarlar", self._sistem_anahtarlar)
        init_ortam.tanimla("değerler", self._sistem_degerler)
        init_ortam.tanimla("degerler", self._sistem_degerler)
        init_ortam.tanimla("dizi_yap", lambda k: yerlesik_kopya(list(k)))
        init_ortam.tanimla("boş_mu", yerlesik_bos_mu)
        init_ortam.tanimla("bos_mu", yerlesik_bos_mu)
        init_ortam.tanimla("değer_al", self._sistem_deger_al)
        init_ortam.tanimla("deger_al", self._sistem_deger_al)
        init_ortam.tanimla("hatalı_mı", self._sistem_hatali_mi)
        init_ortam.tanimla("hatali_mi", self._sistem_hatali_mi)
        init_ortam.tanimla("hata_al", self._sistem_hata_al)

        # K6 Metin API
        init_ortam.tanimla("bayt_sayısı", lambda m: len(m.encode("utf-8")))
        init_ortam.tanimla("bayt_sayisi", lambda m: len(m.encode("utf-8")))
        init_ortam.tanimla("karakter_sayısı", lambda m: len(m))
        init_ortam.tanimla("karakter_sayisi", lambda m: len(m))
        init_ortam.tanimla("baytlar", lambda m: list(m.encode("utf-8")))
        init_ortam.tanimla("karakterler", lambda m: [SistemKarakter(c) for c in m])
        init_ortam.tanimla("dilim", dilim)
        init_ortam.tanimla("tam_çöz", self._sistem_tam_coz)
        init_ortam.tanimla("tam_coz", self._sistem_tam_coz)
        init_ortam.tanimla("gerçek_çöz", self._sistem_gercek_coz)
        init_ortam.tanimla("gercek_coz", self._sistem_gercek_coz)

        # Kayan nokta ve tamsayı aritmetik
        init_ortam.tanimla("yakın_mı", sistem_yakin_mi)
        init_ortam.tanimla("yakin_mi", sistem_yakin_mi)
        init_ortam.tanimla("kes_böl", lambda a, b: sistem_kes_bol(a, b, "tam64"))
        init_ortam.tanimla("kes_bol", lambda a, b: sistem_kes_bol(a, b, "tam64"))
        init_ortam.tanimla("kes_kalan", lambda a, b: sistem_kes_kalan(a, b, "tam64"))
        init_ortam.tanimla("mutlak", lambda x: sistem_mutlak(x, "tam64"))
        init_ortam.tanimla("karekök", sistem_karekok)
        init_ortam.tanimla("karekok", sistem_karekok)
        init_ortam.tanimla("en_büyük", lambda a, b: a if a >= b else b)
        init_ortam.tanimla("en_buyuk", lambda a, b: a if a >= b else b)
        init_ortam.tanimla("en_küçük", lambda a, b: a if a <= b else b)
        init_ortam.tanimla("en_kucuk", lambda a, b: a if a <= b else b)
        init_ortam.tanimla("doğrula", yerlesik_dogrula)
        init_ortam.tanimla("dogrula", yerlesik_dogrula)

        # Sarmal ve doygun yerleşikleri
        sar_doy_map = {
            "sarmal_topla": lambda a, b: sistem_sarmal_topla(a, b, "tam64"),
            "sarmal_çıkar": lambda a, b: sistem_sarmal_cikar(a, b, "tam64"),
            "sarmal_cikar": lambda a, b: sistem_sarmal_cikar(a, b, "tam64"),
            "sarmal_çarp": lambda a, b: sistem_sarmal_carp(a, b, "tam64"),
            "sarmal_carp": lambda a, b: sistem_sarmal_carp(a, b, "tam64"),
            "doygun_topla": lambda a, b: sistem_doygun_topla(a, b, "tam64"),
            "doygun_çıkar": lambda a, b: sistem_doygun_cikar(a, b, "tam64"),
            "doygun_cikar": lambda a, b: sistem_doygun_cikar(a, b, "tam64"),
            "doygun_çarp": lambda a, b: sistem_doygun_carp(a, b, "tam64"),
            "doygun_carp": lambda a, b: sistem_doygun_carp(a, b, "tam64"),
        }
        for k, fn in sar_doy_map.items():
            init_ortam.tanimla(k, fn)

        # Bit yerleşikleri
        bit_map = {
            "bit_ve": lambda a, b: sistem_bit_ve(a, b, "tam64"),
            "bit_veya": lambda a, b: sistem_bit_veya(a, b, "tam64"),
            "bit_özel_veya": lambda a, b: sistem_bit_ozel_veya(a, b, "tam64"),
            "bit_ozel_veya": lambda a, b: sistem_bit_ozel_veya(a, b, "tam64"),
            "bit_değil": lambda a: sistem_bit_degil(a, "tam64"),
            "bit_degil": lambda a: sistem_bit_degil(a, "tam64"),
            "sola_kaydır": lambda a, n: sistem_sola_kaydir(a, n, "tam64"),
            "sola_kaydir": lambda a, n: sistem_sola_kaydir(a, n, "tam64"),
            "sağa_kaydır": lambda a, n: sistem_saga_kaydir(a, n, "tam64"),
            "saga_kaydir": lambda a, n: sistem_saga_kaydir(a, n, "tam64"),
        }
        for k, fn in bit_map.items():
            init_ortam.tanimla(k, fn)

        # Tür dönüşümleri
        for d_ad in SISTEM_DONUSUMLERI:
            init_ortam.tanimla(d_ad, lambda x, _t=d_ad: sistem_donustur(x, _t))

        self._kisitlamalari_uygula(init_ortam.degerler)
        return init_ortam

    def _sistem_ortami_kur(self):
        init_ortam = self._yeni_sistem_ortami()
        self._ana_ortam = init_ortam
        self._yerel.ortam = init_ortam

    def _sistem_al(self, sozluk, anahtar):
        if anahtar in sozluk:
            val = yerlesik_kopya(sozluk[anahtar])
            if isinstance(val, (list, dict)) or isinstance(val, OrnekNesnesi):
                self._bolge_bayt_ekle(24)
            return val
        return None

    def _sistem_sil(self, sozluk, anahtar):
        if anahtar in sozluk:
            del sozluk[anahtar]
            return True
        return False

    def _sistem_temizlen(self, koleksiyon):
        if isinstance(koleksiyon, (list, dict)):
            koleksiyon.clear()
        return None

    def _sistem_anahtarlar(self, sozluk):
        res = list(sozluk.keys())
        self._bolge_bayt_ekle(24 + max(16, len(res) * 8))
        return res

    def _sistem_degerler(self, sozluk):
        res = [yerlesik_kopya(v) for v in sozluk.values()]
        self._bolge_bayt_ekle(24 + max(16, len(res) * 8))
        return res

    def _ziyaret_KullanDugumu(self, d):
        takma = getattr(d, "takma_ad", None)
        if takma:
            return self.ortam.bul_veya_yok(takma, None)
        return None

    def _ziyaret_ProgramDugumu(self, d):
        bos_aralik_taramasi(d, dosya_adi=self.dosya_adi, uyari_akisi=self.uyari_akisi)
        monomorf_kaliplar = getattr(d, "monomorf_kaliplar", None) or []
        monomorf_islevler = getattr(d, "monomorf_islevler", None) or []

        # 0. Aşama: Bağımlı sistem modüllerini topolojik sırayla bir kez yürüt
        yuklenen_moduller = getattr(d, "yuklenen_moduller", None) or []
        if yuklenen_moduller and self.guvenli_mod:
            raise CalismaZamaniHatasi(
                "Web oyun alanında dış kovan yüklenemez; yalnızca dahili \"cizim\" kovanı kullanılabilir.",
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Kendi .bal kovanlarını bilgisayarında çalıştır: python3 ana.py program.bal",
            )
        if yuklenen_moduller:
            calisan_moduller = {}
            for mod in yuklenen_moduller:
                mod_ortam = self._yeni_sistem_ortami()
                for takma, bag_mod in mod.bagimliliklar.items():
                    mod_ortam.tanimla(takma, calisan_moduller[bag_mod.yol], sabit=True)
                eski_ortam = self.ortam
                eski_dosya = self.dosya_adi
                eski_kaynak = self.kaynak_kod
                try:
                    self.ortam = mod_ortam
                    self.dosya_adi = mod.yol
                    self.kaynak_kod = mod.kaynak_kod
                    for md in mod.ast.deyimler:
                        if isinstance(md, (IslevTanimDugumu, KalipTanimDugumu)):
                            if getattr(md, "tur_parametreleri", None):
                                continue
                            self.yorumla(md)
                    for mk_d, m_obj in monomorf_kaliplar:
                        if m_obj is mod:
                            self.yorumla(mk_d)
                    for mi_d, m_obj in monomorf_islevler:
                        if m_obj is mod:
                            self.yorumla(mi_d)
                    for md in mod.ast.deyimler:
                        if isinstance(md, (KullanDugumu, IslevTanimDugumu, KalipTanimDugumu)):
                            continue
                        self.calistir(md)
                finally:
                    self.ortam = eski_ortam
                    self.dosya_adi = eski_dosya
                    self.kaynak_kod = eski_kaynak
                calisan_moduller[mod.yol] = SistemModulNesnesi(
                    kisa_ad=mod.kisa_ad,
                    ortam=mod_ortam,
                    acik_adlar=mod.acik_adlar,
                    gizli_adlar=mod.gizli_adlar,
                    sabit_adlar=mod.sabit_adlar,
                )
            for takma, bag_mod in (getattr(d, "modul_baglantilari", None) or {}).items():
                self.ortam.tanimla(takma, calisan_moduller[bag_mod.yol], sabit=True)

        # 1. Aşama: En üst düzeydeki bütün somut işlev ve kalıp tanımlarını (ve monomorfları) önceden tanımla
        for deyim in d.deyimler:
            if isinstance(deyim, (IslevTanimDugumu, KalipTanimDugumu)):
                if getattr(deyim, "tur_parametreleri", None):
                    continue
                self.yorumla(deyim)
        for mk_d, m_obj in monomorf_kaliplar:
            if m_obj is None:
                self.yorumla(mk_d)
        for mi_d, m_obj in monomorf_islevler:
            if m_obj is None:
                self.yorumla(mi_d)
        # 2. Aşama: Deyimleri sırayla çalıştır (en üst düzey RAII çerçevesi ile)
        self._raii_cerceve_ac(is_islev=True)
        sonuc = None
        tuzak_mi = False
        try:
            for deyim in d.deyimler:
                if isinstance(deyim, (KullanDugumu, IslevTanimDugumu, KalipTanimDugumu)):
                    continue
                sonuc = self.calistir(deyim)
        except Exception:
            tuzak_mi = True
            raise
        finally:
            self._raii_cerceve_kapat(calistir=not tuzak_mi)
        return sonuc

    def yorumla(self, dugum):
        if dugum is None:
            return None

        if type(dugum) is IkiTerimliIslemDugumu and dugum.zincirli:
            return self._ziyaret_IkiTerimliIslemDugumu(dugum)  # açık ret (denetleyicisiz doğrudan AST'de de)
        if isinstance(dugum, self.IFADE_DUGUMLERI):
            tur = getattr(dugum, "statik_tur", None)
            if tur is None or tur == "herhangi":
                raise CalismaZamaniHatasi(
                    f"İç Hata: Sistem kipinde '{type(dugum).__name__}' ifadesinin statik_tur notu yok.",
                    satir=getattr(dugum, "satir", 0), sutun=getattr(dugum, "sutun", 0),
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                )

        deger = super().yorumla(dugum)

        if hasattr(dugum, "ortuk_donusum") and dugum.ortuk_donusum:
            deger = sistem_donustur(deger, dugum.ortuk_donusum)

        return deger

    def _ziyaret_SayiDugumu(self, d):
        tur = getattr(d, 'statik_tur', None)
        if tur in ("gerçek32", "gercek32"):
            return gercek32_yuvarla(float(d.deger))
        elif tur in SISTEM_GERCEK_TURLERI:
            return float(d.deger)
        else:
            return int(d.deger)

    def _ziyaret_MetinDugumu(self, d):
        if getattr(d, "statik_tur", None) == "karakter" and len(d.deger) == 1:
            return SistemKarakter(d.deger)
        return str(d.deger)

    def _ziyaret_TekTerimliIslemDugumu(self, d):
        deger = self.yorumla(d.ifade)
        try:
            return sistem_tekli_islem(d.islec, deger, getattr(d, 'statik_tur', 'tam64'))
        except PetekHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_KumeDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde küme desteklenmiyor.",
            satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde dizi kullan.",
        )

    def _ziyaret_SozlukUreticiDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde sözlük kurucu desteklenmiyor.",
            satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
            ipucu="Sistem kipinde boş sözlük açıp döngüyle doldur.",
        )

    def _ziyaret_OrneklerDugumu(self, d):
        raise CalismaZamaniHatasi(
            "Sistem kipinde örnekler bloğu desteklenmiyor.",
            satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
            ipucu="Sınavları 'işlev test_...' biçiminde yaz.",
        )

    def _ziyaret_IkiTerimliIslemDugumu(self, d):
        if getattr(d, "zincirli", False):
            raise CalismaZamaniHatasi(
                "Sistem kipinde zincirli karşılaştırma desteklenmiyor.",
                satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                ipucu="Karşılaştırmaları 've' ile bağla: a < b ve b < c",
            )
        if d.islec == 've':
            sol = self.yorumla(d.sol)
            if not sol:
                return sol
            return self.yorumla(d.sag)

        if d.islec == 'veya':
            sol = self.yorumla(d.sol)
            if sol:
                return sol
            return self.yorumla(d.sag)

        sol = self.yorumla(d.sol)
        sag = self.yorumla(d.sag)
        return self._islem_uygula(sol, d.islec, sag, d)

    def _islem_uygula(self, sol, islec, sag, d):
        sonuc_turu = getattr(d, 'statik_tur', None)
        if sonuc_turu is None and hasattr(d, 'hedef'):
            sonuc_turu = getattr(d.hedef, 'statik_tur', None)
        if sonuc_turu is None:
            sonuc_turu = "tam64"

        fn = getattr(d, "_hizli_islem", None)
        if fn is None:
            fn = hazirla_sistem_islem(islec, sonuc_turu)
            d._hizli_islem = fn

        try:
            res = fn(sol, sag)
            if islec == '+' and isinstance(res, str) and self._aktif_bolgeler:
                self._bolge_bayt_ekle(max(16, len(res.encode("utf-8")) + 1))
            return res
        except PetekHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_BicimliMetinDugumu(self, d):
        sonuc = []
        for p in d.parcalar:
            if isinstance(p, str):
                sonuc.append(p)
            else:
                deger = self.yorumla(p)
                sonuc.append(deger_metinlestir_sistem(deger))
        res = "".join(sonuc)
        self._bolge_bayt_ekle(max(16, len(res.encode("utf-8")) + 1))
        return res

    def _ziyaret_ListeDugumu(self, d):
        res = [self.yorumla(e) for e in d.elemanlar]
        self._bolge_bayt_ekle(24 + max(16, len(res) * 8))
        return res

    def _ziyaret_SozlukDugumu(self, d):
        res = {}
        for k_dugum, v_dugum in d.ciftler:
            k = self.yorumla(k_dugum)
            v = self.yorumla(v_dugum)
            res[k] = v
        self._bolge_bayt_ekle(48 + max(32, len(res) * 24))
        return res

    def _ziyaret_IndeksErisimDugumu(self, d):
        hedef = self.yorumla(d.hedef)
        indeks = self.yorumla(d.indeks)
        uzaklik_mi = bool(getattr(d, "uzaklik_mi", False))
        if isinstance(hedef, dict) and not uzaklik_mi:
            if indeks in hedef:
                return hedef[indeks]
            raise sistem_anahtar_hatasi(
                indeks, satir=d.satir, sutun=d.sutun,
                dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
            )
        try:
            if uzaklik_mi:
                return uzaklik_al(hedef, indeks)
            return sira_al(hedef, indeks)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)

    def _ziyaret_DegiskenTanimDugumu(self, d):
        deger = self.yorumla(d.deger) if d.deger is not None else None
        self.ortam.tanimla(d.ad, deger, sabit=d.sabit)
        if isinstance(deger, SistemBolge):
            self._aktif_bolgeler.append(deger)
        if self._raii_yigini:
            if isinstance(deger, SistemBolge) or (isinstance(deger, OrnekNesnesi) and self._yikici_metot_bul(deger) is not None):
                self._raii_yigini[-1]["kayitlar"].append({
                    "ad": d.ad, "ortam": self.ortam, "tasindi": False,
                    "suresince": False, "nesne": None,
                })
        return deger

    def _ziyaret_DondurDugumu(self, d):
        tasinan_ad = d.deger.ad if isinstance(d.deger, DegiskenDugumu) else None
        deger = self.yorumla(d.deger) if d.deger is not None else None
        if tasinan_ad is not None:
            hedef_obj = deger.deger if (isinstance(deger, SistemSonuc) and deger.basarili) else deger
            if isinstance(hedef_obj, OrnekNesnesi) and self._yikici_metot_bul(hedef_obj) is not None:
                self._raii_tasindi_isaretle(tasinan_ad, hedef_obj)
        raise DonusIadesi(deger)

    def _ziyaret_SuresinceDugumu(self, d):
        kaynak = self.yorumla(d.kaynak)
        eski_ortam = self.ortam
        yeni_ortam = Ortam(ebeveyn=eski_ortam, ad="süresince")
        yeni_ortam.tanimla(d.ad, kaynak)
        bolge_mi = isinstance(kaynak, SistemBolge)
        if bolge_mi:
            self._aktif_bolgeler.append(kaynak)
        self._raii_cerceve_ac(is_islev=False)
        self._raii_yigini[-1]["kayitlar"].append({
            "ad": d.ad, "ortam": yeni_ortam, "tasindi": False,
            "suresince": True, "nesne": kaynak,
        })
        tuzak_mi = False
        try:
            self.ortam = yeni_ortam
            for deyim in d.govde:
                self.calistir(deyim)
        except (DonusIadesi, KirKontrolu, DevamKontrolu):
            raise
        except Exception:
            tuzak_mi = True
            raise
        finally:
            try:
                self._raii_cerceve_kapat(calistir=not tuzak_mi)
            finally:
                if bolge_mi and self._aktif_bolgeler and self._aktif_bolgeler[-1] is kaynak:
                    self._aktif_bolgeler.pop()
                self.ortam = eski_ortam

    def _ziyaret_EgerDugumu(self, d):
        if dogru_mu(self.yorumla(d.kosul)):
            self._raii_blok_calistir(d.govde)
            return
        for ek_kosul, ek_govde in d.degilse_egerler:
            if dogru_mu(self.yorumla(ek_kosul)):
                self._raii_blok_calistir(ek_govde)
                return
        if d.degilse_govde:
            self._raii_blok_calistir(d.degilse_govde)

    def _ziyaret_IkenDugumu(self, d):
        while dogru_mu(self.yorumla(d.kosul)):
            try:
                self._raii_blok_calistir(d.govde)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_KezTekrarlaDugumu(self, d):
        try:
            adet = tekrar_sayisi(self.yorumla(d.adet))
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        if adet <= 0:
            return
        for _ in range(adet):
            try:
                self._raii_blok_calistir(d.govde)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_OlanaKadarDugumu(self, d):
        while not dogru_mu(self.yorumla(d.kosul)):
            try:
                self._raii_blok_calistir(d.govde)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_SurekliTekrarlaDugumu(self, d):
        while True:
            if self._bitis_zamani is not None and time.monotonic() > self._bitis_zamani:
                raise ZamanAsimiHatasi(
                    f"Program {self.zaman_siniri} saniyelik çalışma süresini aştı ve durduruldu.",
                    satir=d.satir, sutun=d.sutun,
                    dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod,
                    ipucu="'sürekli tekrarla' döngüsünden çıkmak için `kır` kullanabilirsin."
                )
            try:
                self._raii_blok_calistir(d.govde)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_IcinDugumu(self, d):
        baslangic = self.yorumla(d.baslangic)
        bitis = self.yorumla(d.bitis)
        adim = self.yorumla(d.adim) if d.adim is not None else 1
        try:
            aralik = aralik_degerleri(baslangic, bitis, adim)
        except CalismaZamaniHatasi as e:
            raise self._konum_ekle(e, d)
        for deger in aralik:
            dongu_ortam = Ortam(ebeveyn=self.ortam, ad="için")
            dongu_ortam.tanimla(d.degisken_adi, deger)
            try:
                self._raii_blok_calistir(d.govde, mevcut_ortam=dongu_ortam)
            except DevamKontrolu:
                continue
            except KirKontrolu:
                break

    def _ziyaret_HerDugumu(self, d):
        koleksiyon = self.yorumla(d.dizi_ifadesi)
        if getattr(d, 'degisken_adi2', None) is not None:
            try:
                ogeler = gez_ikili(koleksiyon)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)
            for k, v in ogeler:
                dongu_ortam = Ortam(ebeveyn=self.ortam, ad="her")
                dongu_ortam.tanimla(d.degisken_adi, k)
                dongu_ortam.tanimla(d.degisken_adi2, v)
                try:
                    self._raii_blok_calistir(d.govde, mevcut_ortam=dongu_ortam)
                except DevamKontrolu:
                    continue
                except KirKontrolu:
                    break
        else:
            try:
                ogeler = gez(koleksiyon)
            except CalismaZamaniHatasi as e:
                raise self._konum_ekle(e, d)
            for eleman in ogeler:
                dongu_ortam = Ortam(ebeveyn=self.ortam, ad="her")
                dongu_ortam.tanimla(d.degisken_adi, eleman)
                try:
                    self._raii_blok_calistir(d.govde, mevcut_ortam=dongu_ortam)
                except DevamKontrolu:
                    continue
                except KirKontrolu:
                    break

    def _ziyaret_SecimDugumu(self, d):
        hedef_deger = self.yorumla(d.hedef)
        for durum_degeri_dugumu, govde in d.durumlar:
            if isinstance(durum_degeri_dugumu, (AralikDeseniDugumu, CokluDesenDugumu)):
                raise CalismaZamaniHatasi(
                    "Sistem kipinde seçimde aralık veya çoklu desen desteklenmiyor.",
                    satir=durum_degeri_dugumu.satir,
                    sutun=durum_degeri_dugumu.sutun,
                    dosya_adi=self.dosya_adi,
                    kaynak_kod=self.kaynak_kod,
                    ipucu="Sistem kipinde tekil değer durumları veya 'eğer' kullan."
                )
            durum_degeri = self.yorumla(durum_degeri_dugumu)
            if hedef_deger == durum_degeri:
                self._raii_blok_calistir(govde)
                return
        if d.varsayilan:
            self._raii_blok_calistir(d.varsayilan)

    def _ziyaret_AtamaDugumu(self, d):
        if isinstance(d.hedef, DegiskenDugumu):
            ad = d.hedef.ad
            if d.islec == '=':
                val = self.yorumla(d.deger)
                eski_var = self.ortam.bul_veya_yok(ad, _BULUNAMADI)
                if eski_var is not val and (
                    isinstance(eski_var, SistemBolge)
                    or (isinstance(eski_var, OrnekNesnesi) and self._yikici_metot_bul(eski_var) is not None)
                ):
                    self._raii_birak(eski_var)
                if isinstance(val, SistemBolge) and val is not eski_var:
                    self._aktif_bolgeler.append(val)
            else:
                eski = self.ortam.getir(ad, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
                sag = self.yorumla(d.deger)
                val = self._islem_uygula(eski, d.islec[:-1], sag, d.hedef)

            self.ortam.ata(ad, val, satir=d.satir, sutun=d.sutun, dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod)
            return val

        elif isinstance(d.hedef, NitelikErisimDugumu):
            nesne = self.yorumla(d.hedef.hedef)
            nitelik = d.hedef.nitelik
            if d.islec == '=':
                val = self.yorumla(d.deger)
            else:
                eski = nitelik_al(nesne, nitelik)
                sag = self.yorumla(d.deger)
                val = self._islem_uygula(eski, d.islec[:-1], sag, d.hedef)

            try:
                return nitelik_ata(nesne, nitelik, val)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        elif isinstance(d.hedef, IndeksErisimDugumu):
            koleksiyon = self.yorumla(d.hedef.hedef)
            indeks = self.yorumla(d.hedef.indeks)
            uzaklik_mi = bool(getattr(d.hedef, "uzaklik_mi", False))
            if isinstance(koleksiyon, dict) and not uzaklik_mi:
                if d.islec == '=':
                    val = self.yorumla(d.deger)
                    if indeks not in koleksiyon:
                        self._bolge_bayt_ekle(24)
                else:
                    if indeks not in koleksiyon:
                        raise sistem_anahtar_hatasi(
                            indeks, satir=d.satir, sutun=d.sutun,
                            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod
                        )
                    eski = koleksiyon[indeks]
                    sag = self.yorumla(d.deger)
                    val = self._islem_uygula(eski, d.islec[:-1], sag, d.hedef)
                sira_ata(koleksiyon, indeks, val)
                return val

            if d.islec == '=':
                val = self.yorumla(d.deger)
            else:
                try:
                    eski = uzaklik_al(koleksiyon, indeks) if uzaklik_mi else sira_al(koleksiyon, indeks)
                except PetekHatasi as e:
                    raise self._konum_ekle(e, d)
                sag = self.yorumla(d.deger)
                val = self._islem_uygula(eski, d.islec[:-1], sag, d.hedef)

            try:
                if uzaklik_mi:
                    uzaklik_ata(koleksiyon, indeks, val)
                else:
                    sira_ata(koleksiyon, indeks, val)
                return val
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        return super()._ziyaret_AtamaDugumu(d)

    def _ziyaret_IslevCagrisiDugumu(self, d):
        _SISTEM_OZEL_ADLAR = _SISTEM_OZEL_CAGRI_ADLARI
        hedef_adi = None
        ufcs_alici = None
        if isinstance(d.hedef, DegiskenDugumu):
            hedef_adi = d.hedef.ad
            # Kullanıcının aynı adla tanımladığı işlev/kalıp yerleşiği gölgeler (C ve Assembly arka uçlarıyla birebir)
            if hedef_adi not in _SISTEM_OZEL_ADLAR or isinstance(
                    self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI), (KullaniciIslevi, KalipNesnesi)):
                if self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI) is _BULUNAMADI:
                    kok = ortaklik_koku(hedef_adi)
                    if kok is not None and (kok in _SISTEM_OZEL_ADLAR or self.ortam.bul_veya_yok(kok, _BULUNAMADI) is not _BULUNAMADI):
                        raise CalismaZamaniHatasi(
                            SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                        )
                return super()._ziyaret_IslevCagrisiDugumu(d)
        elif isinstance(d.hedef, NitelikErisimDugumu):
            hedef_adi = d.hedef.nitelik
            if hedef_adi not in _SISTEM_OZEL_ADLAR:
                kok = ortaklik_koku(hedef_adi)
                if kok is not None and kok in _SISTEM_OZEL_ADLAR and self.ortam.bul_veya_yok(hedef_adi, _BULUNAMADI) is _BULUNAMADI:
                    alici_s = self.yorumla(d.hedef.hedef)
                    if not (isinstance(alici_s, OrnekNesnesi) and (hedef_adi in alici_s.nitelikler or hedef_adi in alici_s.kalip.metotlar)):
                        raise CalismaZamaniHatasi(
                            SISTEM_ORTAKLIK_HATA_MESAJI, satir=d.satir, sutun=d.sutun,
                            dosya_adi=self.dosya_adi, kaynak_kod=self.kaynak_kod, ipucu=SISTEM_ORTAKLIK_HATA_IPUCU
                        )
                    # Alıcı bir kez hesaplanır ('yeni().f()' nesneyi iki kez kurmasın)
                    return super()._ziyaret_IslevCagrisiDugumu(d, onceden_alici=alici_s)
                return super()._ziyaret_IslevCagrisiDugumu(d)
            # Kalıp metodu veya modül çağrısı mı yoksa UFCS / Bölge metodu mu?
            alici = self.yorumla(d.hedef.hedef)
            if isinstance(alici, SistemModulNesnesi):
                return super()._ziyaret_IslevCagrisiDugumu(d, onceden_alici=alici)
            if isinstance(alici, OrnekNesnesi) and hedef_adi in alici.kalip.metotlar:
                # Normal kalıp metodu, super sevk etsin (alıcı yeniden hesaplanmaz)
                return super()._ziyaret_IslevCagrisiDugumu(d, onceden_alici=alici)
            ufcs_alici = alici

        # Bölge() kurucusu ve metotları
        if hedef_adi in ("Bölge", "Bolge") and ufcs_alici is None:
            return SistemBolge()

        if isinstance(ufcs_alici, SistemBolge):
            if hedef_adi in ("sıfırla", "sifirla"):
                ufcs_alici.sifirla()
                return None
            if hedef_adi in ("kullanılan", "kullanilan"):
                return ufcs_alici.kullanilan()
            if hedef_adi == "aktif_mi":
                return ufcs_alici.aktif_mi()

        # bayt_boyutu(T) / bayt_boyutu(expr) / x.bayt_boyutu()
        if hedef_adi == "bayt_boyutu":
            if ufcs_alici is None and not getattr(d, "bayt_boyutu_tur_mu", False) and d.argumanlar:
                self.yorumla(d.argumanlar[0])
            return int(getattr(d, "hesaplanan_bayt_boyutu", 8))

        # Sözlük yerleşikleri (al, sil, anahtarlar, değerler, temizlen)
        if hedef_adi in ("al", "sil", "anahtarlar", "değerler", "degerler", "temizlen"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            if hedef_adi == "al":
                return self._sistem_al(args[0], args[1])
            if hedef_adi == "sil":
                return self._sistem_sil(args[0], args[1])
            if hedef_adi == "anahtarlar":
                return self._sistem_anahtarlar(args[0])
            if hedef_adi in ("değerler", "degerler"):
                return self._sistem_degerler(args[0])
            if hedef_adi == "temizlen":
                return self._sistem_temizlen(args[0])

        # Arena bayt muhasebesi gerektiren yerleşikler (ekle, ekli, kopya, dizi_yap)
        if hedef_adi in ("ekle", "ekli", "kopya", "dizi_yap"):
            if self._aktif_bolgeler:
                self._bolge_bayt_ekle(16)
            if ufcs_alici is not None:
                args = [ufcs_alici] + [self.yorumla(a) for a in d.argumanlar]
                if hedef_adi == "ekle":
                    return yerlesik_ekle(*args)
                if hedef_adi == "ekli":
                    from petek.yerlesik import yerlesik_ekli
                    return yerlesik_ekli(*args)
                if hedef_adi == "kopya":
                    return yerlesik_kopya(args[0])
                if hedef_adi == "dizi_yap":
                    return yerlesik_kopya(list(args[0]))
            return super()._ziyaret_IslevCagrisiDugumu(d)

        # Eğer sıradan kullanıcı değişken/işlev/metot adı Bölge metot adlarıyla çakışırsa super'a devret
        if hedef_adi in ("sıfırla", "sifirla", "kullanılan", "kullanilan", "aktif_mi"):
            return super()._ziyaret_IslevCagrisiDugumu(d)

        # tür / tur
        if hedef_adi in ("tür", "tur"):
            if ufcs_alici is not None:
                return getattr(d.hedef.hedef, "statik_tur", "bilinmeyen")
            if d.argumanlar:
                arg_d = d.argumanlar[0]
                if isinstance(arg_d, AdliArgumanDugumu):
                    arg_d = arg_d.deger
                return getattr(arg_d, "statik_tur", "bilinmeyen")
            return "yok"

        # Sarmal ve doygun yerleşikleri
        if hedef_adi in SISTEM_SAR_DOY_ISLEVLERI:
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            a, b = args[0], args[1]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                if hedef_adi == "sarmal_topla": return sistem_sarmal_topla(a, b, tur)
                if hedef_adi in ("sarmal_çıkar", "sarmal_cikar"): return sistem_sarmal_cikar(a, b, tur)
                if hedef_adi in ("sarmal_çarp", "sarmal_carp"): return sistem_sarmal_carp(a, b, tur)
                if hedef_adi == "doygun_topla": return sistem_doygun_topla(a, b, tur)
                if hedef_adi in ("doygun_çıkar", "doygun_cikar"): return sistem_doygun_cikar(a, b, tur)
                if hedef_adi in ("doygun_çarp", "doygun_carp"): return sistem_doygun_carp(a, b, tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # Tür dönüşümleri
        if hedef_adi in SISTEM_DONUSUMLERI:
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', hedef_adi)
            try:
                return sistem_donustur(args[0], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # kes_böl / kes_kalan
        if hedef_adi in ("kes_böl", "kes_bol"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_kes_bol(args[0], args[1], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        if hedef_adi == "kes_kalan":
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_kes_kalan(args[0], args[1], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # Bit işlemleri
        if hedef_adi in ("bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                if hedef_adi == "bit_ve": return sistem_bit_ve(args[0], args[1], tur)
                if hedef_adi == "bit_veya": return sistem_bit_veya(args[0], args[1], tur)
                if hedef_adi in ("bit_özel_veya", "bit_ozel_veya"): return sistem_bit_ozel_veya(args[0], args[1], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        if hedef_adi in ("bit_değil", "bit_degil"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_bit_degil(args[0], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        if hedef_adi in ("sola_kaydır", "sola_kaydir"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_sola_kaydir(args[0], args[1], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        if hedef_adi in ("sağa_kaydır", "saga_kaydir"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_saga_kaydir(args[0], args[1], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # mutlak
        if hedef_adi == "mutlak":
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tur = getattr(d, 'statik_tur', 'tam64')
            try:
                return sistem_mutlak(args[0], tur)
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # karekök
        if hedef_adi in ("karekök", "karekok"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            try:
                return sistem_karekok(args[0])
            except PetekHatasi as e:
                raise self._konum_ekle(e, d)

        # yakın_mı
        if hedef_adi in ("yakın_mı", "yakin_mi"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            tol = args[2] if len(args) > 2 else 1e-9
            return sistem_yakin_mi(args[0], args[1], tol)

        # Metin API
        if hedef_adi in ("bayt_sayısı", "bayt_sayisi"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return len(args[0].encode("utf-8"))

        if hedef_adi in ("karakter_sayısı", "karakter_sayisi"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return len(args[0])

        if hedef_adi == "baytlar":
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return list(args[0].encode("utf-8"))

        if hedef_adi == "karakterler":
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return [SistemKarakter(c) for c in args[0]]

        # en_büyük / en_küçük
        if hedef_adi in ("en_büyük", "en_buyuk"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return args[0] if args[0] >= args[1] else args[1]

        if hedef_adi in ("en_küçük", "en_kucuk"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return args[0] if args[0] <= args[1] else args[1]

        # uzunluk
        if hedef_adi == "uzunluk":
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            kol = args[0]
            if isinstance(kol, (list, dict)):
                return len(kol)
            raise self._konum_ekle(CalismaZamaniHatasi(f"Sistem kipinde {turkce_tur_adi(kol)} uzunluğu alınamaz."), d)

        # yazdır
        if hedef_adi in ("yazdır", "yazdir"):
            args = ([ufcs_alici] if ufcs_alici is not None else []) + [self.yorumla(a) for a in d.argumanlar]
            return self._sistem_yazdir(*args)

        return super()._ziyaret_IslevCagrisiDugumu(d)

    def _sistem_yazdir(self, *args):
        cikti = " ".join(deger_metinlestir_sistem(a) for a in args)
        print(cikti)
        return None

    def _sistem_metin(self, val):
        return deger_metinlestir_sistem(val)

    def _sistem_tur(self, val):
        return turkce_tur_adi(val)

    def _sistem_uzunluk(self, kol):
        if isinstance(kol, (list, dict)):
            return len(kol)
        raise CalismaZamaniHatasi(f"Sistem kipinde {turkce_tur_adi(kol)} uzunluğu alınamaz.")

    def _ziyaret_SozlesmeDugumu(self, d):
        if not self.yorumla(d.kosul):
            if d.mesaj is not None:
                m_val = self.yorumla(d.mesaj)
                mesaj = m_val if isinstance(m_val, str) else deger_metinlestir_sistem(m_val)
            else:
                mesaj = "Sözleşme sağlanmadı."
            raise SozlesmeHatasi(
                mesaj,
                satir=d.satir,
                sutun=d.sutun,
                dosya_adi=self.dosya_adi,
                kaynak_kod=self.kaynak_kod,
                ipucu='Sözleşme ("olmalı") ihlali programcı hatasını gösterir.',
            )
        return None

    def _ziyaret_HataDondurDugumu(self, d):
        deger = self.yorumla(d.deger)
        raise DonusIadesi(SistemSonuc(False, None, yerlesik_kopya(deger)))

    def _ziyaret_OlmazsaDugumu(self, d):
        sol = self.yorumla(d.sol)
        if isinstance(sol, SistemSonuc):
            if sol.basarili:
                return yerlesik_kopya(sol.deger)
            if d.kip == "dondur":
                hata_val = sol.hata
                hedef_tur = getattr(d, "hedef_sonuc_turu", None)
                if hedef_tur:
                    parcalar = sonuc_turlerini_ayir(hedef_tur)
                    if parcalar is not None:
                        hata_val = sistem_donustur(hata_val, parcalar[1])
                raise DonusIadesi(SistemSonuc(False, None, yerlesik_kopya(hata_val)))
            if d.kip == "varsayilan":
                return self.yorumla(d.sag)
            if d.kip == "yakala":
                yeni_ortam = Ortam(ebeveyn=self.ortam, ad="olmazsa")
                yeni_ortam.tanimla(d.hata_adi, yerlesik_kopya(sol.hata), sabit=True)
                eski_ortam = self.ortam
                try:
                    self.ortam = yeni_ortam
                    return self.yorumla(d.sag)
                finally:
                    self.ortam = eski_ortam
        return sol

    def _sistem_deger_al(self, val):
        if isinstance(val, SistemSonuc):
            if not val.basarili:
                raise CalismaZamaniHatasi(
                    "Hatalı bir 'Sonuç' değerinden 'değer_al' ile değer alınamaz.",
                    ipucu="Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
                )
            return yerlesik_kopya(val.deger)
        if val is None:
            raise CalismaZamaniHatasi(
                "'boş' olan bir 'belki' değerinden 'değer_al' ile değer alınamaz.",
                ipucu="Önce 'boş_mu(x)' ile denetle ya da 'x boşsa varsayılan' kullan."
            )
        return val

    def _sistem_hatali_mi(self, val):
        if isinstance(val, SistemSonuc):
            return not val.basarili
        return False

    def _sistem_hata_al(self, val):
        if isinstance(val, SistemSonuc):
            if val.basarili:
                raise CalismaZamaniHatasi(
                    "Başarılı bir 'Sonuç' değerinden 'hata_al' ile hata alınamaz.",
                    ipucu="Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
                )
            return yerlesik_kopya(val.hata)
        raise CalismaZamaniHatasi(
            "Başarılı bir 'Sonuç' değerinden 'hata_al' ile hata alınamaz.",
            ipucu="Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
        )

    def _sistem_tam_coz(self, m):
        import re as _re
        if not isinstance(m, str) or not _re.fullmatch(r"[+-]?[0-9]+", m):
            return None
        val = int(m)
        if not (-9223372036854775808 <= val <= 9223372036854775807):
            return None
        return val

    def _sistem_gercek_coz(self, m):
        import re as _re
        if not isinstance(m, str) or not _re.fullmatch(r"[+-]?([0-9]+([.,][0-9]*)?|[.,][0-9]+)", m):
            return None
        try:
            val = float(m.replace(",", "."))
            if math.isnan(val) or math.isinf(val):
                return None
            return val
        except Exception:
            return None




_YORUMLA_KODLARI = frozenset({Yorumlayici.yorumla.__code__, SistemYorumlayici.yorumla.__code__})


def beklenmeyen_hatayi_cevir(e, yorumlayici=None, dosya_adi=None, kaynak_kod=None):
    """Beklenmeyen bir Python istisnasını Türkçe iletili CalismaZamaniHatasi'na çevirir.

    Konum, traceback'teki en derin yorumla(dugum) çerçevesinden alınır; bu yalnız hata yolunda çalışır,
    normal yürütmeye ek yük getirmez."""
    dugum, sahip = None, yorumlayici
    tb = e.__traceback__
    while tb is not None:
        cerceve = tb.tb_frame
        if cerceve.f_code in _YORUMLA_KODLARI:
            yereller = cerceve.f_locals
            aday = yereller.get("dugum")
            if getattr(aday, "satir", None):
                dugum, sahip = aday, yereller.get("self", sahip)
        tb = tb.tb_next
    return ic_hata_isaretle(CalismaZamaniHatasi(
        istisna_turkce(e),
        satir=getattr(dugum, "satir", None), sutun=getattr(dugum, "sutun", None),
        dosya_adi=getattr(sahip, "dosya_adi", None) or dosya_adi,
        kaynak_kod=getattr(sahip, "kaynak_kod", None) or kaynak_kod,
    ), e)
