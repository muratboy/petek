"""
Petek Programlama Dili - Hata Yönetimi ve Türkçe Hata Raporlama Modülü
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

import difflib
import functools


def renkli_mi(akis=None):
    """Petek'in kendi iletileri (hata, uyarı, bilgi, sınav ve denetim sonuçları, kabuk) bu akışa renkli mi yazılır?
    NO_COLOR boş değilse hayır, FORCE_COLOR boş değilse evet (ikisi birden ayarlıysa NO_COLOR geçerli); ikisi de
    yoksa akış (varsayılan: standart hata) bir terminalse ve TERM 'dumb' değilse evet. Programın kendi çıktısına
    dokunulmaz. Derlenmiş programların çalışma anı (C p_renkli, Assembly _p_renkli) aynı kuralı uygular."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if os.environ.get("TERM") == "dumb":
        return False
    akis = sys.stderr if akis is None else akis
    try:
        return bool(akis.isatty())
    except (AttributeError, ValueError, OSError):  # isatty'siz ya da kapanmış akış
        return False


def renk(kod, renkli=True):
    """ANSI renk kodu ('1;31' kalın kırmızı, '0' sıfırlama ...); renksiz çıktıda boş metin."""
    return f"\033[{kod}m" if renkli else ""


def boya(metin, kod, renkli=True):
    """metin'i ANSI renk koduyla boyar; renksiz çıktıda olduğu gibi döndürür."""
    return f"\033[{kod}m{metin}\033[0m" if renkli else metin


def renksiz(metin):
    """Petek'in kullanıcı verisi taşımayan sabit renkli metninden (kabuk tanıtımı, yardım) ANSI renk kodlarını atar."""
    import re
    return re.sub(r"\033\[[0-9;]*m", "", metin)


class DosyaSatiri(int):
    """'kullan' ile yüklenen dosyadaki bir satırın numarası: sayı gibi davranır, hangi dosyanın satırı olduğunu da bilir.
    Derleyici yüklenen dosyaları ana programla tek ağaçta işler; bir düğümün satırıyla verilen her ileti böylece
    doğru dosyayı gösterir. Toplama ve çıkarma (biçimli metnin içindeki ifadenin satırı) aynı dosyada kalır."""

    def __new__(cls, satir, dosya_adi, kaynak_kod=None):
        s = super().__new__(cls, satir)
        s.dosya_adi = dosya_adi
        s.kaynak_kod = kaynak_kod
        return s

    def __add__(self, n):
        return DosyaSatiri(int(self) + n, self.dosya_adi, self.kaynak_kod)

    def __sub__(self, n):
        return DosyaSatiri(int(self) - n, self.dosya_adi, self.kaynak_kod)

    def __deepcopy__(self, _bellek):
        return self  # int gibi değişmez


def satirlari_dosyaya_bagla(belirtecler, dosya_adi, kaynak_kod):
    """Yüklenen dosyanın belirteçlerine (dolayısıyla düğümlerine) hangi dosyadan geldiklerini işler."""
    son = None
    for b in belirtecler:
        if son is None or b.satir != son:
            son = DosyaSatiri(b.satir, dosya_adi, kaynak_kod)
        b.satir = son
    return belirtecler


def satir_yeri(satir):
    """Satırın iletideki yazımı: 'Satır 5'; yüklenen dosyanınsa hata başlığındaki gibi '<yol>/kovan.bal - Satır 5'."""
    dosya = getattr(satir, "dosya_adi", None)
    return f"{dosya} - Satır {satir}" if dosya else f"Satır {satir}"


class PetekHatasi(Exception):
    """Petek dilindeki tüm hataların temel sınıfı."""
    # Tanınmayan bir Python istisnasından çevrildiyse doğru: 'dene' ve 'olmazsa' yakalamaz (ic_hata_mi, ic_hata_isaretle)
    ic_hata = False
    # Kalıp örneği olmayan alıcıda 'x.ad' hatası (calisma.nitelik_al): ipucunu motor ekler (calisma.nokta_ipucu)
    nokta_ipucu_alir = False

    def __init__(self, mesaj, satir=None, sutun=None, dosya_adi=None, kaynak_kod=None, ipucu=None):
        self.mesaj = mesaj
        self.satir = satir
        self.sutun = sutun
        # Dosyası verilmeyen hata, satırı yüklenen bir dosyadan geliyorsa o dosyanındır (DosyaSatiri)
        self.dosya_adi = dosya_adi or getattr(satir, "dosya_adi", None) or "<kod>"
        self.kaynak_kod = kaynak_kod or getattr(satir, "kaynak_kod", None)
        self.ipucu = ipucu
        super().__init__(mesaj)

    @property
    def ipucu(self):
        """İpucu metni ya da None. İşlev verildiyse ilk okunduğunda hesaplanır: 'dene' ile yakalanan hatanın ipucu
        gösterilmez, öneri araması boşuna yapılmaz."""
        if callable(self._ipucu):
            self._ipucu = self._ipucu()
        return self._ipucu

    @ipucu.setter
    def ipucu(self, deger):
        self._ipucu = deger

    def bicimlendir(self, renkli=True):
        """Hatayı başlık, ileti, kaynak satırı ve ipucuyla biçimlendirir; renkli=False ise ANSI renk kodsuz
        (terminale yazan çağıran renkli_mi(akış) verir)."""
        tur_adi = {
            "SozcukHatasi": "Sözcük Hatası",
            "SozdizimHatasi": "Sözdizim Hatası",
            "CalismaZamaniHatasi": "Çalışma Zamanı Hatası",
            "DogrulamaHatasi": "Doğrulama Hatası",
            "DenetimHatasi": "Denetim Hatası",
            "ZamanAsimiHatasi": "Zaman Aşımı",
            "TasmaHatasi": "Taşma Hatası",
            "SozlesmeHatasi": "Sözleşme Hatası",
            "IndeksHatasi": "İndeks Hatası",
            "AnahtarHatasi": "Anahtar Hatası",
            "PetekHatasi": "Hatası",
        }.get(self.__class__.__name__, self.__class__.__name__)

        baslik = f"🐝 [Petek {tur_adi}] {self.dosya_adi}"
        if self.satir is not None:
            baslik += f" - Satır {self.satir}"
            if self.sutun is not None and self.sutun > 0:
                baslik += f", Sütun {self.sutun}"

        cikti = [boya(baslik, "1;33", renkli), f"  {boya(self.mesaj, '1', renkli)}"]

        if self.kaynak_kod and self.satir is not None:
            satirlar = self.kaynak_kod.splitlines()
            if 0 < self.satir <= len(satirlar):
                kod_satiri = satirlar[self.satir - 1]
                satir_no = f"{self.satir} | "
                cikti.append(f"  {boya(satir_no, '36', renkli)}{kod_satiri}")
                if self.sutun is not None and self.sutun > 0:
                    bosluk = " " * (len(satir_no) + self.sutun - 1)
                    cikti.append(f"  {bosluk}{boya('^', '1;33', renkli)}")

        if self.ipucu:
            cikti.append(f"  {boya('🍯 Petek İpucu:', '1;32', renkli)} {self.ipucu}")

        return "\n".join(cikti)


class SozcukHatasi(PetekHatasi):
    """Sözcük çözümleme (Lexer) aşamasındaki hatalar."""
    pass


class SozdizimHatasi(PetekHatasi):
    """Sözdizim çözümleme (Parser) aşamasındaki hatalar."""
    pass


class CalismaZamaniHatasi(PetekHatasi):
    """Çalışma zamanı (Runtime) aşamasındaki hatalar."""
    pass


class DogrulamaHatasi(CalismaZamaniHatasi):
    """Doğrulama (assert) başarısızlığı hatası."""
    pass


class TasmaHatasi(CalismaZamaniHatasi):
    """Sistem kipinde tamsayı veya dönüşüm taşması hatası (Tuzak / Trap)."""
    pass


class SozlesmeHatasi(CalismaZamaniHatasi):
    """Sistem kipinde sözleşme ('olmalı') ihlali hatası (Tuzak / Trap)."""
    pass


class IndeksHatasi(CalismaZamaniHatasi):
    """Dizi veya kesit uzaklık/indeks sınır aşımı hatası (Tuzak / Trap)."""
    pass


class AnahtarHatasi(CalismaZamaniHatasi):
    """Sözlükte bulunmayan anahtara erişim hatası (Tuzak / Trap)."""
    pass


class DenetimHatasi(PetekHatasi):
    """Petek statik denetim (petek denetle) hatası."""
    pass


class ZamanAsimiHatasi(PetekHatasi):
    """Programın izin verilen çalışma süresini aşması (web oyun alanı). 'dene' ile yakalanamaz."""
    pass


class DonusIadesi(Exception):
    """İşlevden değer döndürmek için kullanılan iç kontrol mekanizması."""
    def __init__(self, deger):
        self.deger = deger


class KirKontrolu(Exception):
    """Döngü kırmak (break) için kullanılan iç kontrol mekanizması."""
    pass


class DevamKontrolu(Exception):
    """Döngü devam ettirmek (continue) için kullanılan iç kontrol mekanizması."""
    pass


# İngilizce/Python alışkanlıkları sözlüğü (A4a)
INGILIZCE_SOZLUK = {
    "print": "yaz",
    "input": "oku",
    "len": "uzunluk",
    "range": "aralık",
    "str": "metin",
    "int": "sayı",
    "float": "sayı",
    "bool": "mantık",
    "list": "dizi",
    "dict": "sözlük",
    "type": "tür",
    "append": "ekle",
    "sorted": "sırala",
    "abs": "mutlak",
    "round": "yuvarla",
    "open": "dosya_oku",
    "true": "doğru",
    "false": "yanlış",
    "none": "boş",
    "null": "boş",
    "pass": "boş",
    "self": "bu",
    "else": "değilse",
    "default": "değilse",
}

# Yalnız çağrılan adda bakılan karşılıklar (max(l), m.upper(), l.length): 'max' ya da 'count' adında bir değişken
# unutulmuş olabileceğinden düz değer okumasında kullanılmaz. Anlamı ya da argüman sırası farklı olan imzasıyla yazılır.
INGILIZCE_CAGRILAR = {
    "upper": "büyük_harf", "uppercase": "büyük_harf", "touppercase": "büyük_harf",
    "lower": "küçük_harf", "lowercase": "küçük_harf", "tolowercase": "küçük_harf",
    "strip": "kırp", "trim": "kırp",
    "split": "böl", "join": "birleştir(dizi, ayraç)", "replace": "değiştir",
    "startswith": "başlar_mı", "endswith": "biter_mi", "contains": "içerir_mi", "includes": "içerir_mi",
    "find": "bul", "index": "bul", "indexof": "bul",
    "add": "ekle", "push": "ekle", "pop": "çıkar",
    "remove": "sil(koleksiyon, sıra)", "delete": "sil(koleksiyon, sıra)",
    "clear": "temizlen", "copy": "kopya", "count": "say", "unique": "tekil",
    "sort": "sıralan", "reverse": "terslen", "reversed": "ters",
    "keys": "anahtarlar", "values": "değerler", "get": "al",
    "map": "eşle", "filter": "süz", "any": "herhangi_mi", "all": "hepsi_mi",
    "length": "uzunluk", "size": "uzunluk",
    "sum": "toplam", "max": "en_büyük", "min": "en_küçük", "mean": "ortalama", "average": "ortalama",
    "set": "küme", "union": "birleşim", "intersection": "kesişim", "difference": "fark",
    "sqrt": "karekök", "floor": "taban", "ceil": "tavan", "sin": "sinüs", "cos": "kosinüs", "tan": "tanjant",
    "asin": "arksinüs", "acos": "arkkosinüs", "atan": "arktanjant", "atan2": "arktanjant(dikey, yatay)",
    "arcsin": "arksinüs", "arccos": "arkkosinüs", "arctan": "arktanjant",
    "log": "ln(sayı)", "log10": "logaritma(sayı)", "log2": "logaritma(sayı, 2)", "exp": "üstel(sayı)",
    "random": "rastgele", "randint": "rastgele", "format": "biçimle",
    "write": "yaz", "println": "yaz", "printf": "yaz", "sleep": "bekle", "exit": "çıkış", "quit": "çıkış",
}

# Biten deyimin ya da değerin ardından satır sürüyorsa ('a and b', 'x eşittir 5', 'let x = 5') ayrıştırıcının ipucu.
# Anahtarlar küçük harfli; {0} yazılan sözcüğün, {1} ardından gelenin yerine geçer. ASCII'ye katlanarak aranmaz: 'iş', 'is' değildir.
# Değerin ardından gelen sözcük: işleç ya da bağlaç yerine yazılmıştır.
ARA_SOZCUK_IPUCLARI = {
    sozcuk: "Petek'te `{0}` yerine `" + karsilik + "` yazılır."
    for karsilik, sozcukler in {
        "ve": "and", "veya": "or yada veyahut", "ise": "then", "yoksa": "else", "içinde": "in", "olarak": "as",
        "==": "is eşit esit eşittir esittir eşitse esitse",
        ">": "büyük buyuk büyüktür buyuktur büyükse buyukse", "<": "küçük kucuk küçüktür kucuktur küçükse kucukse",
        "+": "artı arti", "-": "eksi", "*": "çarpı carpi", "/": "bölü bolu", "%": "mod",
    }.items() for sozcuk in sozcukler.split()
}
ARA_SOZCUK_IPUCLARI["ya"] = "Petek'te `ya da` yerine `veya` yazılır."
ARA_SOZCUK_IPUCLARI["if"] = "Koşul başa yazılır: `koşul ise yaz(1)`. Koşula bağlı değer `koşul ise a yoksa b` biçimindedir."
ARA_SOZCUK_IPUCLARI.update(dict.fromkeys(("kere", "defa"), "Tekrar için `5 kez tekrarla`, çarpma için `*` yazılır."))
ARA_SOZCUK_IPUCLARI.update(dict.fromkeys(("den", "dan", "ten", "tan"), "Sayı aralığı `1 .. 10 arası her i için` biçiminde yazılır."))
# Ardından bir ad ya da değer gelen ilk sözcük: başka dillerin bildirimleri
BAS_SOZCUK_IPUCLARI = {
    "let": "Petek'te `{0}` yazılmaz: `{1} = ...` ya da `değişken {1} = ...`.",
    "var": "Petek'te `{0}` yazılmaz: `{1} = ...` ya da `değişken {1} = ...`.",
    "const": "Petek'te `{0}` yerine `sabit` yazılır: `sabit {1} = ...`.",
    **dict.fromkeys(("int", "float", "double", "str", "string", "char", "bool", "boolean", "auto"),
                    "Değişkenin türü önüne yazılmaz: `{1} = ...` yeter."),
    **dict.fromkeys(("function", "func", "fn", "fun", "void"), "İşlev `işlev ad(x)` biçiminde tanımlanır."),
    **dict.fromkeys(("from", "include", "require", "using"), "Kovan ya da dosya `kullan \"ad\"` ile yüklenir."),
    **dict.fromkeys(("switch", "match"), "Seçim `x değerine göre:` biçiminde yazılır."),
    **dict.fromkeys(("raise", "throw"), "Hata vermek için `hata_fırlat(\"ileti\")` kullan."),
    **dict.fromkeys(("global", "nonlocal"), "`{0}` gerekmez: işlevin içindeki atama, dışarıdaki aynı adlı değişkeni değiştirir."),
    "not": "Petek'te `{0}` yerine `değil` yazılır: değil {1}",
    "lambda": "Kısa işlev `x => x * 2` biçiminde yazılır.",
    "del": "Öğe silmek için `sil(koleksiyon, sıra)` kullan.",
    "assert": "Koşulu sınamak için `doğrula(koşul)` kullan.",
}

# 'metin ad = "Ali"': tür adı değişkenin önüne yazılmış olabilir, 'metin_ad' adı da bölünmüş olabilir.
TUR_SOZCUKLERI = ("metin", "sayı", "tam", "ondalık", "gerçek", "mantık", "dizi", "liste", "sözlük", "küme")

_TURKCE_CEKIM_EKLERI = (
    "larından", "lerinden", "lardan", "lerden",
    "larında", "lerinde", "larda", "lerde",
    "larının", "lerinin", "ların", "lerin",
    "larıyla", "leriyle", "larla", "lerle",
    "larını", "lerini", "larına", "lerine",
    "ından", "inden", "undan", "ünden",
    "ında", "inde", "unda", "ünde",
    "ının", "inin", "unun", "ünün",
    "ıyla", "iyle", "uyla", "üyle",
    "ını", "ini", "unu", "ünü",
    "ına", "ine", "una", "üne",
    "ları", "leri", "lari", "lar", "ler",
    "ndan", "nden", "ntan", "nten", "dan", "den", "tan", "ten",
    "nda", "nde", "nta", "nte", "da", "de", "ta", "te",
    "nın", "nin", "nun", "nün", "ın", "in", "un", "ün",
    "yla", "yle", "la", "le",
    "ya", "ye", "yı", "yi", "yu", "yü",
    "sı", "si", "su", "sü",
    "na", "ne",
    "a", "e", "ı", "i", "u", "ü",
)


def _unsuz_sertlestir_adaylari(govde):
    """Ünsüz yumuşamasına uğramış gövdenin sertleşmiş kök adaylarını döndürür."""
    adaylar = []
    if len(govde) >= 3 and govde.endswith("ng"):
        adaylar.append(govde[:-2] + "nk")
    if govde.endswith("b"):
        adaylar.append(govde[:-1] + "p")
    elif govde.endswith("c"):
        adaylar.append(govde[:-1] + "ç")
    elif govde.endswith("d"):
        adaylar.append(govde[:-1] + "t")
    elif govde.endswith("ğ"):
        adaylar.append(govde[:-1] + "k")
    elif govde.endswith("g"):
        adaylar.append(govde[:-1] + "k")
    return adaylar


def turkce_kok_adaylari(kelime):
    """Kelimenin kendisini, çekim ekleri soyulmuş gövdelerini ve ünsüz yumuşaması tersi adaylarını üretir."""
    from petek.belirtec import turkce_kucuk

    if not isinstance(kelime, str):
        return []
    k = turkce_kucuk(kelime.strip())
    if not k:
        return []

    adaylar = []
    gorulen = set()

    def _ekle(s):
        if len(s) >= 2 and s not in gorulen:
            gorulen.add(s)
            adaylar.append(s)

    _ekle(k)
    for ek in _TURKCE_CEKIM_EKLERI:
        if k.endswith(ek):
            govde = k[:-len(ek)]
            if len(govde) >= 2:
                _ekle(govde)
                for sert in _unsuz_sertlestir_adaylari(govde):
                    _ekle(sert)

    return adaylar


_TURKCE_HARFLER = frozenset("çğıöşüÇĞİÖŞÜ")


def _turkce_harfli_mi(ad):
    return any(c in _TURKCE_HARFLER for c in ad)


def _asil_yazimlar(adaylar):
    """Bir adın Türkçe harfli yazımı da adaylar arasındaysa Türkçe harfsiz eş yazımını ('cikar', 'yanlis') atar:
    öneri her zaman asıl yazımla verilir. Ayrıştırıcının döngüde ürettiği gizli ad da önerilmez. Kalanların sırası korunur."""
    from petek.belirtec import gizli_ad_mi

    adaylar = [a for a in adaylar if not (isinstance(a, str) and gizli_ad_mi(a))]
    turkce_katlilar = {_bicimler(a)[1] for a in adaylar if isinstance(a, str) and _turkce_harfli_mi(a)}
    return [a for a in adaylar
            if not (isinstance(a, str) and not _turkce_harfli_mi(a) and _bicimler(a)[1] in turkce_katlilar)]


@functools.lru_cache(maxsize=4096)
def _bicimler(ad):
    """Adın puanlamada kullanılan biçimleri: (küçük harf, ASCII, Türkçe kökler, ASCII kökler). Saf işlevdir ve
    önbellekte tutulur: dil sunucusu her denetimde aynı yüzlerce adayı (yerleşikler, kullanıcının adları) yeniden
    puanlıyor, yazım yanlışı çok olan dosyada denetim süresinin neredeyse tamamı bu hazırlıktı."""
    from petek.belirtec import turkce_kucuk, ascii_katla

    ad_k = turkce_kucuk(ad)
    ad_ascii = ascii_katla(ad)
    kokler_tr = frozenset(turkce_kok_adaylari(ad_k))
    kokler_ascii = frozenset({ascii_katla(x) for x in kokler_tr} | set(turkce_kok_adaylari(ad_ascii)))
    return ad_k, ad_ascii, kokler_tr, kokler_ascii


def _yakinlik_hazirla(aranan):
    """Aranan adın puanlamada kullanılan biçimleri: (ad, küçük harf, ASCII, Türkçe kökler, ASCII kökler)."""
    return (aranan,) + _bicimler(aranan)


def _kok_puani(hazir, aday):
    """Birinci aşama: ortak kök (çekim eki almış sözcük) varsa karşılaştırılabilir puan, yoksa None."""
    _aranan, aranan_k, aranan_ascii, aranan_kokler_tr, aranan_kokler_ascii = hazir
    aday_k, aday_ascii, aday_kokler_tr, aday_kokler_ascii = _bicimler(aday)

    ortak_tr = aranan_kokler_tr & aday_kokler_tr
    ortak_ascii = aranan_kokler_ascii & aday_kokler_ascii
    if not (ortak_tr or ortak_ascii):
        return None
    tum_ortak = ortak_tr | ortak_ascii
    maks_kok_uzunluk = max(len(x) for x in tum_ortak)
    dogrudan_kok_mu = (aday_k in aranan_kokler_tr) or (aday_ascii in aranan_kokler_ascii)
    tr_eslesme_mi = bool(ortak_tr)
    benzerlik_tr = difflib.SequenceMatcher(None, aranan_k, aday_k).ratio()
    benzerlik_ascii = difflib.SequenceMatcher(None, aranan_ascii, aday_ascii).ratio()
    return (
        maks_kok_uzunluk,
        1 if dogrudan_kok_mu else 0,
        1 if tr_eslesme_mi else 0,
        benzerlik_tr,
        benzerlik_ascii,
    )


def _yazim_olcer(hazir):
    """İkinci aşamanın (yazım hatası) ölçeri: benzerlik hem yazıldığı gibi hem de Türkçe harfler katlanarak ölçülür
    ('yass' -> 'yaş'). olc(aday, esik) oranı esiğe ulaşıyorsa döndürür, ulaşmıyorsa None. Aranan ad bir kez
    hazırlanır ve oranın iki ucuz üst sınırı (difflib'in real_quick_ratio ve quick_ratio'su, get_close_matches'teki
    gibi) esiğin altında kalan adayın oranı hiç hesaplanmaz: sonuç aynı, aday başına maliyet çok küçük."""
    aranan, _aranan_k, aranan_ascii, _ktr, _kascii = hazir
    ham = difflib.SequenceMatcher(None)
    ham.set_seq2(aranan)
    katli = difflib.SequenceMatcher(None)
    katli.set_seq2(aranan_ascii)

    def olc(aday, esik):
        oran = 0.0
        for olcer, bicim in ((ham, aday), (katli, _bicimler(aday)[1])):
            olcer.set_seq1(bicim)
            if olcer.real_quick_ratio() >= esik and olcer.quick_ratio() >= esik:
                oran = max(oran, olcer.ratio())
        return oran if oran >= esik else None

    return olc


# Yazım hatası önerisinin en küçük benzerlik oranı: altında kalan adlar ilgisizdir ('artır' -> 'tarih' 0.6, 'ozel' -> 'sözlük' 0.6)
YAZIM_ESIGI = 0.7


def en_yakin_aday(aranan, adaylar):
    """Yazım hatalarında ve çekim eki almış sözcüklerde en yakın değişken/işlev adını bulur (yoksa None).
    Eşit puanda büyük ad kazanır: sonuç adayların sırasına bağlı değildir (yorumlayıcıda bir kümeden gelirler)."""
    if not aranan or not adaylar:
        return None
    adaylar = _asil_yazimlar(adaylar)
    hazir = _yakinlik_hazirla(aranan)

    en_iyi_aday = None
    en_iyi_puan = None

    for aday in adaylar:
        if not isinstance(aday, str) or not aday:
            continue
        puan = _kok_puani(hazir, aday)
        if puan is not None and (en_iyi_puan is None or (puan, aday) > (en_iyi_puan, en_iyi_aday)):
            en_iyi_puan = puan
            en_iyi_aday = aday

    if en_iyi_aday is not None:
        return en_iyi_aday

    # Yazım hatası: benzerlik hem yazıldığı gibi hem de Türkçe harfler katlanarak ölçülür ('yass' -> 'yaş').
    # Yön ve eşitlik kuralı difflib.get_close_matches'inki: eşit puanda büyük ad kazanır. Esik o ana dek bulunan en
    # iyi oran: ondan küçük oranlı aday kazanamaz, oranı da hesaplanmaz.
    olc = _yazim_olcer(hazir)
    en_iyi = None
    for aday in adaylar:
        if not isinstance(aday, str) or not aday:
            continue
        oran = olc(aday, YAZIM_ESIGI if en_iyi is None else en_iyi[0])
        if oran is not None and (en_iyi is None or (oran, aday) > en_iyi):
            en_iyi = (oran, aday)
    return en_iyi[1] if en_iyi else None


def en_yakin_aday_sirasi(aranan, adaylar):
    """en_yakin_aday'ın adayların her alt kümesi için geçerli sıralaması: [(aday, ikizler), ...].
    adaylar'ın herhangi bir A alt kümesinde en_yakin_aday(aranan, A), sıradaki ilk adaydır öyle ki aday A'dadır ve
    ikizlerinden (Türkçe harfli eş yazımları; _asil_yazimlar onlar varken harfsiz yazımı atar) hiçbiri A'da değildir.
    Derleyici, yalnız bazı alanları bulunan kalıp örneğinin önerisini çalışma anında bununla seçer."""
    from petek.belirtec import ascii_katla

    if not aranan:
        return []
    hazir = _yakinlik_hazirla(aranan)
    tekil = list(dict.fromkeys(a for a in adaylar if isinstance(a, str) and a))
    turkce = [a for a in tekil if _turkce_harfli_mi(a)]

    def ikizler(aday):
        if _turkce_harfli_mi(aday):
            return []
        k = ascii_katla(aday)
        return [t for t in turkce if ascii_katla(t) == k]

    olc = _yazim_olcer(hazir)
    birinci, ikinci = [], []
    for aday in tekil:
        puan = _kok_puani(hazir, aday)
        if puan is not None:
            birinci.append((puan, aday))
        else:
            oran = olc(aday, YAZIM_ESIGI)
            if oran is not None:
                ikinci.append((oran, aday))
    birinci.sort(reverse=True)
    ikinci.sort(reverse=True)
    return [(a, ikizler(a)) for _p, a in birinci] + [(a, ikizler(a)) for _o, a in ikinci]


def oneri_cumlesi(aday):
    """Yazım hatası önerisinin cümlesi. Ad sondadır: soru eki (mı/mi/mu/mü) ada göre değişmek zorunda kalmaz."""
    return f"Bunu mu demek istedin: '{aday}'?"


def en_yakin_oner(aranan, adaylar):
    """En yakın adı Türkçe öneri cümlesi olarak döndürür (yoksa None)."""
    aday = en_yakin_aday(aranan, adaylar)
    if aday is None:
        return None
    return f"'{aranan}' tanımlı değil. {oneri_cumlesi(aday)}"


# -------------------------------------------------------------
# Python ve işletim sistemi hatalarının Türkçe karşılıkları
# -------------------------------------------------------------
# Kullanıcıya hiçbir zaman ham İngilizce Python/OS iletisi gösterilmez: bilinen durumlar Türkçeye çevrilir,
# bilinmeyenler "Beklenmeyen iç hata (...)" çerçevesiyle (hata bildirimi için teknik ayrıntıyla) verilir.
# Dosya hatası tablosu C çalışma anına da aynen üretilir (c_arka_uc.c_sistem_hatasi_kodu); iki taraf aynı iletiyi verir.

import errno as _errno
import re as _re

# errno adı -> (açıklama, ipucu ya da None); açıklama "'yol' dosyası okunamadı: <açıklama>." kalıbına oturur.
ERRNO_ACIKLAMALARI = (
    ("EPERM", "işleme izin verilmedi", "Dosyanın izinlerini denetle ya da iznin olan bir konum kullan."),
    ("ENOENT", "böyle bir dosya ya da klasör yok", "Yolun ve içindeki klasörlerin var olduğundan emin ol."),
    ("EIO", "giriş/çıkış hatası", None),
    ("ENXIO", "böyle bir aygıt ya da adres yok", None),
    ("EBADF", "geçersiz dosya tanımlayıcısı", None),
    ("EAGAIN", "kaynak geçici olarak kullanılamıyor", None),
    ("ENOMEM", "bellek yetersiz", None),
    ("EACCES", "erişim izni yok", "Dosyanın izinlerini denetle ya da iznin olan bir konum kullan."),
    ("EBUSY", "aygıt ya da kaynak meşgul", None),
    ("EEXIST", "dosya zaten var", None),
    ("EXDEV", "dosya başka bir aygıta taşınamaz", None),
    ("ENODEV", "böyle bir aygıt yok", None),
    ("ENOTDIR", "yolun bir parçası klasör değil", "Yoldaki klasör adlarını denetle."),
    ("EISDIR", "bu bir klasör, dosya değil", "Klasörün içindeki bir dosyanın yolunu ver."),
    ("EINVAL", "geçersiz argüman", None),
    ("ENFILE", "sistemde çok fazla açık dosya var", None),
    ("EMFILE", "çok fazla açık dosya var", None),
    ("ETXTBSY", "dosya kullanımda", None),
    ("EFBIG", "dosya çok büyük", None),
    ("ENOSPC", "aygıtta boş yer kalmadı", "Diskte yer aç ya da başka bir konum kullan."),
    ("ESPIPE", "bu dosyada konum değiştirilemez", None),
    ("EROFS", "dosya sistemi salt okunur", "Yazılabilir bir konum (ör. kendi klasörün) kullan."),
    ("EMLINK", "çok fazla bağ var", None),
    ("EPIPE", "bağlantının öteki ucu kapandı", None),
    ("ENAMETOOLONG", "dosya adı çok uzun", None),
    ("ENOTEMPTY", "klasör boş değil", None),
    ("ELOOP", "çok fazla sembolik bağ var", None),
    ("EDQUOT", "disk kotası aşıldı", "Diskte yer aç ya da başka bir konum kullan."),
    ("EINTR", "işlem kesintiye uğradı", None),
    ("ECONNREFUSED", "bağlantı reddedildi", None),
    ("ECONNRESET", "bağlantı öteki taraftan kesildi", None),
    ("EADDRINUSE", "adres zaten kullanımda", None),
    ("ETIMEDOUT", "bağlantı zaman aşımına uğradı", None),
    ("EADDRNOTAVAIL", "istenen adres kullanılamıyor", None),
    ("EHOSTUNREACH", "makineye ulaşılamıyor", None),
    ("ENETUNREACH", "ağa ulaşılamıyor", None),
)
_ERRNO_TABLOSU = {}
for _ad, _aciklama, _ipucu in ERRNO_ACIKLAMALARI:
    _kod = getattr(_errno, _ad, None)
    if _kod is not None:
        _ERRNO_TABLOSU.setdefault(_kod, (_aciklama, _ipucu))

UTF8_DEGIL_ACIKLAMASI = "içerik UTF-8 biçiminde değil"
UTF8_DEGIL_IPUCU = "Dosyayı UTF-8 kodlamasıyla kaydet (düzenleyicinde 'Farklı Kaydet' → 'UTF-8')."
NUL_ACIKLAMASI = "metin boş karakter (NUL) içeremez"  # dosya yolu ve komut argümanı


def sistem_hatasi_aciklamasi(kod):
    """errno kodunun Türkçe açıklaması; tabloda yoksa 'sistem hatası (kod N)'."""
    kayit = _ERRNO_TABLOSU.get(kod)
    return kayit[0] if kayit else f"sistem hatası (kod {kod})"


def dosya_hatasi(eylem, yol, hata):
    """(mesaj, ipucu): "'yol' <eylem>: <açıklama>." — eylem ör. 'dosyası okunamadı', 'dosyasına yazılamadı'.

    hata bir OSError, UnicodeDecodeError ya da errno kodu (int) olabilir. C çalışma anı (p_dosya_hata)
    aynı kalıbı ve aynı tabloyu kullanır."""
    if isinstance(hata, UnicodeDecodeError):
        return f"'{yol}' {eylem}: {UTF8_DEGIL_ACIKLAMASI}.", UTF8_DEGIL_IPUCU
    kod = hata if isinstance(hata, int) else getattr(hata, "errno", None)
    if kod is None:
        return f"'{yol}' {eylem}: {ilk_harf_kucuk(istisna_turkce(hata))}", None
    aciklama, ipucu = _ERRNO_TABLOSU.get(kod, (f"sistem hatası (kod {kod})", None))
    return f"'{yol}' {eylem}: {aciklama}.", ipucu


# Python tür adları -> Petek tür adları (TypeError/AttributeError iletilerini çevirirken)
_PY_TUR_ADLARI = {
    "int": "sayı", "float": "sayı", "Decimal": "sayı", "complex": "karmaşık sayı",
    "str": "metin", "list": "dizi", "dict": "sözlük", "bool": "mantık", "NoneType": "boş", "None": "boş",
    "Fraction": "kesir", "tuple": "demet", "set": "küme", "frozenset": "küme", "Kume": "küme", "bytes": "bayt dizisi", "bytearray": "bayt dizisi",
    "function": "işlev", "builtin_function_or_method": "işlev", "method": "işlev", "KullaniciIslevi": "işlev",
    "BagliMetot": "işlev", "OrnekNesnesi": "hücre", "_SistemOrnekNesnesi": "hücre", "_p_OrnekNesnesi": "hücre", "KalipNesnesi": "kalıp",
    "_p_KalipNesnesi": "kalıp", "ModulNesnesi": "modül", "AriGorevi": "arı_görevi", "PetekKuyrugu": "petek_kuyruğu",
    "range": "aralık", "generator": "üreteç",
}


def _py_tur(ad):
    ad = ad.strip().strip("'\"")
    return _PY_TUR_ADLARI.get(ad) or _PY_TUR_ADLARI.get(ad.rsplit(".", 1)[-1]) or ad


_TUR_HATASI_KALIPLARI = (
    (r"(?:argument of type )?'([\w.]+)'(?: object)? is not iterable", lambda m: f"'{_py_tur(m[1])}' türündeki değer üzerinde gezinilemez."),
    (r"'([\w.]+)' object is not subscriptable", lambda m: f"'{_py_tur(m[1])}' türündeki değere sıra (indeks) ile erişilemez."),
    (r"'([\w.]+)' object is not callable", lambda m: f"'{_py_tur(m[1])}' türündeki değer işlev gibi çağrılamaz."),
    (r"object of type '([\w.]+)' has no len\(\)", lambda m: f"'{_py_tur(m[1])}' türündeki değerin uzunluğu yoktur."),
    (r"unhashable type: '([\w.<>]+)'", lambda m: f"Sözlük anahtarı olarak {_py_tur(m[1])} türü kullanılamaz."),
    (r"unsupported operand type\(s\) for ([^:]+): '([\w.]+)' and '([\w.]+)'",
     lambda m: f"'{m[1].strip()}' işlemi '{_py_tur(m[2])}' ile '{_py_tur(m[3])}' arasında yapılamaz."),
    (r"bad operand type for unary (\S+): '([\w.]+)'", lambda m: f"'{m[1]}' işlemi '{_py_tur(m[2])}' türüne uygulanamaz."),
    (r"'(\S+)' not supported between instances of '([\w.]+)' and '([\w.]+)'",
     lambda m: f"'{m[1]}' karşılaştırması '{_py_tur(m[2])}' ile '{_py_tur(m[3])}' arasında yapılamaz."),
    (r'can only concatenate (\w+) \(not "([\w.]+)"\) to \w+',
     lambda m: f"'{_py_tur(m[1])}' türüne yalnız '{_py_tur(m[1])}' eklenebilir ('{_py_tur(m[2])}' verildi)."),
    (r"can't multiply sequence by non-int of type '([\w.]+)'",
     lambda m: f"Dizi ya da metin yalnız tam sayıyla çarpılabilir ('{_py_tur(m[1])}' verildi)."),
    (r"'in <string>' requires string as left operand, not ([\w.]+)",
     lambda m: f"Metnin içinde yalnız metin aranabilir ('{_py_tur(m[1])}' verildi)."),
    (r"\w+\(\) argument must be [^']*, not '([\w.]+)'", lambda m: f"Bu işlem bir sayı ya da metin bekler ('{_py_tur(m[1])}' verildi)."),
    (r"takes (\d+) positional arguments? but (\d+) (?:was|were) given", lambda m: f"İşlev {m[1]} argüman alır, {m[2]} verildi."),
    (r"missing \d+ required (?:positional |keyword-only )?arguments?: (.+)",
     lambda m: f"Eksik argüman: {_re.sub(',? and ', ' ve ', m[1])}."),
    (r"got an unexpected keyword argument '(\w+)'", lambda m: f"Beklenmeyen adlı argüman: '{m[1]}'."),
    (r"got multiple values for argument '(\w+)'", lambda m: f"'{m[1]}' argümanı birden fazla kez verildi."),
    (r"'([\w.]+)' object does not support item assignment", lambda m: f"'{_py_tur(m[1])}' türündeki değerin öğeleri değiştirilemez."),
    (r"'([\w.]+)' object cannot be interpreted as an integer", lambda m: f"'{_py_tur(m[1])}' türündeki değer tam sayı yerine kullanılamaz."),
    (r"indices must be integers(?: or slices)?, not ([\w.]+)", lambda m: f"Sıra (indeks) tam sayı olmalıdır ('{_py_tur(m[1])}' verildi)."),
    (r"Object of type ([\w.<>' ]+) is not JSON serializable", lambda m: "Bu türdeki değer JSON metnine dönüştürülemez."),
    (r"keys must be str, int, float, bool or None, not ([\w.]+)",
     lambda m: f"JSON'da sözlük anahtarı olarak '{_py_tur(m[1])}' türü kullanılamaz."),
)

_DEGER_HATASI_KALIPLARI = (
    (r"math domain error", lambda m: "Matematik tanım hatası: işlem bu değer için tanımlı değil."),
    (r"could not convert string to float: (.+)", lambda m: f"{m[1]} sayıya çevrilemez."),
    (r"invalid literal for int\(\) with base \d+: (.+)", lambda m: f"{m[1]} tam sayıya çevrilemez."),
    (r"Exceeds the limit \((\d+)(?: digits)?\)",
     lambda m: f"Sayı çok fazla basamak içeriyor (oyun alanında en çok {m[1]} basamak; bilgisayarındaki petek komutunda bu sınır yok)."),
    (r"empty separator", lambda m: "Ayraç boş olamaz."),
    (r"substring not found", lambda m: "Aranan metin bulunamadı."),
    (r"embedded null (?:byte|character)", lambda m: f"{ilk_harf_buyuk(NUL_ACIKLAMASI)}."),
    (r"Circular reference detected", lambda m: "Yapı kendini içeriyor (döngüsel başvuru)."),
    (r"chr\(\) arg not in range", lambda m: "Karakter kodu 0 ile 1114111 arasında olmalıdır."),
    (r"negative shift count", lambda m: "Kaydırma miktarı negatif olamaz."),
    (r"sleep length must be non-negative", lambda m: "Bekleme süresi negatif olamaz."),
    (r"empty range (?:in|for) randrange", lambda m: "Rastgele sayı aralığı boş (alt sınır üst sınırdan büyük)."),
    (r"(?:max|min)\(\) (?:arg is an empty sequence|iterable argument is empty)",
     lambda m: "Boş dizide en büyük ya da en küçük öğe bulunamaz."),
    (r"(.+) is not in list", lambda m: f"{m[1]} dizide bulunamadı."),
    (r"too many values to unpack", lambda m: "Çözülecek değer sayısı hedef sayısından fazla."),
    (r"not enough values to unpack", lambda m: "Çözülecek değer sayısı hedef sayısından az."),
    (r"I/O operation on closed file", lambda m: "Kapalı bir dosya üzerinde işlem yapılamaz."),
    (r"cannot convert float NaN to integer", lambda m: "Tanımsız (NaN) bir sayı tam sayıya çevrilemez."),
)

_TASMA_HATASI_KALIPLARI = (
    (r"int too large to convert to float", lambda m: "Sayı, gerçek sayıya çevrilemeyecek kadar büyük."),
    (r"cannot convert float infinity to integer", lambda m: "Sonsuz bir sayı tam sayıya çevrilemez."),
    (r"math range error|Numerical result out of range|Result too large", lambda m: "Sonuç sayı sınırlarının dışında (taşma)."),
    (r"cannot fit '\w+' into an index-sized integer", lambda m: "Sayı, sıra (indeks) olarak kullanılamayacak kadar büyük."),
    (r"repeated (?:string|bytes) (?:is|are) too long", lambda m: "Metin tekrarı çok büyük; bellek sınırı aşıldı."),
)

_JSON_ILETILERI = (
    ("Expecting value", "bir değer bekleniyordu"),
    ("Expecting property name enclosed in double quotes", "çift tırnak içinde bir anahtar adı bekleniyordu"),
    ("Expecting ':' delimiter", "':' bekleniyordu"),
    ("Expecting ',' delimiter", "',' bekleniyordu"),
    ("Illegal trailing comma before end of object", "nesnenin sonunda fazladan virgül var"),
    ("Illegal trailing comma before end of array", "dizinin sonunda fazladan virgül var"),
    ("Extra data", "değerden sonra fazladan veri var"),
    ("Unterminated string starting at", "metin kapatılmamış"),
    ("Invalid control character", "metinde geçersiz denetim karakteri var"),
    ("Invalid \\uXXXX escape", "geçersiz \\uXXXX kaçış dizisi"),
    ("Invalid \\escape", "geçersiz kaçış dizisi"),
)

_PYTHON_SOZDIZIM_SINIRLARI = (
    ("too many statically nested blocks", "çok fazla iç içe blok var"),
    ("too many levels of indentation", "çok fazla iç içe blok var"),
    # Çevrilen kodda her işlem ayrı parantez açar: '1 + 1 + ... + 1' gibi uzun bir ifade de bu sınıra takılır
    ("too many nested parentheses", "ifade çok uzun ya da çok iç içe"),
    ("too many nested f-strings", "çok fazla iç içe biçimli metin var"),
)


def ilk_harf_buyuk(metin):
    """Türkçe kurala göre ilk harfi büyütür (i -> İ, ı -> I)."""
    if not metin:
        return metin
    ilk = {"i": "İ", "ı": "I"}.get(metin[0], metin[0].upper())
    return ilk + metin[1:]


def ilk_harf_kucuk(metin):
    """Türkçe kurala göre ilk harfi küçültür (İ -> i, I -> ı); cümle ortasına iç ileti yerleştirirken."""
    if not metin or metin[1:2].isupper():  # "JSON'da ...", "UTF-8 ..."
        return metin
    ilk = {"İ": "i", "I": "ı"}.get(metin[0], metin[0].lower())
    return ilk + metin[1:]


def _kaliptan_cevir(kaliplar, metin):
    for desen, uret in kaliplar:
        m = _re.search(desen, metin)
        if m:
            return ilk_harf_buyuk(uret(m))
    return None


# json_çöz'ün Python'dan ayrıldığı iki yer (üç motorda ve derlenmiş programda aynı ileti): Python'un json'ı bunları kabul eder,
# ama NaN Petek'te bir sayı değildir, tek başına vekil de yazdırılabilen bir karakter değildir
JSON_SAYISIZ_ILETISI = "Geçersiz JSON metni: JSON'da NaN, Infinity ve -Infinity değerleri yoktur."
JSON_VEKIL_ILETISI = "Geçersiz JSON metni: \\uD800 - \\uDFFF kaçış dizileri yalnızca çift olarak (\\uD83D\\uDE00) bir karakter gösterir."


def json_hatasi_turkce(e):
    """json.JSONDecodeError -> 'bir değer bekleniyordu (satır 1, sütun 1)'."""
    msg = getattr(e, "msg", "") or str(e)
    satir, sutun = getattr(e, "lineno", None), getattr(e, "colno", None)
    # Sondaki fazladan virgülü ('[1,]') Python 3.13 virgülün yerinde, öncekiler kapanan ayraçta başka iletiyle bildirir
    for ing, son, yeni in (("Expecting value", "]", "Illegal trailing comma before end of array"),
                           ("Expecting property name", "}", "Illegal trailing comma before end of object")):
        if msg.startswith(ing) and e.doc[e.pos:e.pos + 1] == son:
            onceki = e.doc[:e.pos].rstrip(" \t\n\r")
            if onceki.endswith(","):
                yer = len(onceki) - 1
                msg, satir, sutun = yeni, onceki.count("\n") + 1, yer - onceki.rfind("\n")
    tr = next((karsilik for ing, karsilik in _JSON_ILETILERI if msg.startswith(ing)), "biçim hatası")
    return f"{tr} (satır {satir}, sütun {sutun})" if satir is not None else tr


def istisna_turkce(e):
    """Herhangi bir Python istisnası için kullanıcıya gösterilecek Türkçe ileti."""
    ileti = _bilinen_istisna_iletisi(e)
    if ileti is not None:
        return ileti
    ad = type(e).__name__
    metin = str(e)
    return f"Beklenmeyen iç hata ({ad}: {metin})." if metin else f"Beklenmeyen iç hata ({ad})."


def ic_hata_mi(e):
    """'dene' ve 'olmazsa' bu istisnayı yakalamaz mı? Tanınmayan bir iç hata ('Beklenmeyen iç hata ...') programı
    durdurur: yorumlayıcının kendi hatası kullanıcının yakala bloğunda kaybolmasın, görünsün ve bildirilebilsin.
    Petek'in çalışma hataları ve Türkçeye çevrilen bilinen hatalar (sıfıra bölme, dönüşüm, dosya, özyineleme, bellek,
    --hızlı'da tanımsız ad...) yakalanır. Tarayıcı motoru (yalnız PHata) ve derlenmiş program (yalnız Petek tuzakları)
    aynı sınırı çizer."""
    if isinstance(e, PetekHatasi):
        return e.ic_hata
    if isinstance(e, NameError):  # --hızlı'da tanımsız ad (calisma.hata_metni Türkçeye çevirir)
        return False
    return _bilinen_istisna_iletisi(e) is None


def ic_hata_isaretle(hata, kaynak):
    """İletisi istisna_turkce(kaynak)'tan gelen Petek hatasını, kaynak tanınmayan bir iç hataysa iç hata olarak
    işaretler ('dene' yakalamasın); hatayı döndürür: raise ic_hata_isaretle(CalismaZamaniHatasi(...), e) from None"""
    hata.ic_hata = ic_hata_mi(kaynak)
    return hata


def _bilinen_istisna_iletisi(e):
    """istisna_turkce'nin tanıdığı istisnalar için Türkçe ileti; tanınmayan (iç) hata için None."""
    import decimal
    import json
    if isinstance(e, PetekHatasi):
        return e.mesaj
    metin = str(e)
    if isinstance(e, KeyboardInterrupt):
        return "Program kullanıcı tarafından durduruldu."
    if isinstance(e, RecursionError):
        return "İç içe çağrı ya da yapı derinliği sınırı aşıldı."
    if isinstance(e, MemoryError):
        return "Bellek yetersiz: program kullanılabilir belleği tüketti."
    if isinstance(e, EOFError):
        return "Girdi akışı kapandı (okunacak satır kalmadı)."
    if isinstance(e, json.JSONDecodeError):
        return f"Geçersiz JSON metni: {json_hatasi_turkce(e)}."
    if isinstance(e, decimal.DecimalException):
        if isinstance(e, decimal.DivisionByZero):
            return "Sıfıra bölme hatası: bölen sıfır olamaz."
        if isinstance(e, decimal.Overflow):
            return "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız)."
        if isinstance(e, decimal.ConversionSyntax):
            return "Değer sayıya çevrilemez."
        if isinstance(e, decimal.DivisionUndefined):
            return "Tanımsız işlem: sıfır sıfıra bölünemez."
        return "Geçersiz sayı işlemi: sonuç tanımsız ya da gerçek sayı duyarlığının (28 basamak) dışında."
    if isinstance(e, ZeroDivisionError):
        return "Sıfıra bölme hatası: bölen sıfır olamaz."
    if isinstance(e, UnicodeDecodeError):
        return f"Veri UTF-8 olarak çözülemedi (bayt konumu {e.start})."
    if isinstance(e, UnicodeEncodeError):
        if "surrogate" in metin:
            kod = ord(e.object[e.start]) if e.object and e.start < len(e.object) else 0
            return f"Metin yazılamadı: eşi olmayan vekil karakter (U+{kod:04X}) içeriyor."
        return "Metin UTF-8 olarak kodlanamadı."
    if isinstance(e, TimeoutError) and getattr(e, "errno", None) is None:
        return "İşlem zaman aşımına uğradı."
    if type(e).__name__ == "TimeoutExpired":  # subprocess.TimeoutExpired
        return f"Komut {getattr(e, 'timeout', '?')} saniyede tamamlanamadı (zaman aşımı)."
    if isinstance(e, OSError):
        kod = getattr(e, "errno", None)
        aciklama = sistem_hatasi_aciklamasi(kod) if kod is not None else "sistem hatası"
        yol = getattr(e, "filename", None)
        aciklama = ilk_harf_buyuk(aciklama)
        return f"{aciklama}: '{yol}'." if yol is not None else f"{aciklama}."
    if isinstance(e, SyntaxError):
        for ing, tr in _PYTHON_SOZDIZIM_SINIRLARI:
            if ing in metin:
                return f"Program --hızlı kipinde çalıştırılamıyor: {tr} (Python sınırı). Programı --hızlı olmadan çalıştır."
        return f"Python'a çevrilen kod derlenemedi (iç hata: {getattr(e, 'msg', metin)})."
    if isinstance(e, OverflowError):
        return _kaliptan_cevir(_TASMA_HATASI_KALIPLARI, metin) or "Sayı taşması: değer çok büyük."
    if isinstance(e, ValueError):
        return _kaliptan_cevir(_DEGER_HATASI_KALIPLARI, metin) or f"Geçersiz değer ({metin})."
    if isinstance(e, TypeError):
        return _kaliptan_cevir(_TUR_HATASI_KALIPLARI, metin) or f"Tür hatası: işlem bu türdeki değerlerle yapılamaz ({metin})."
    if isinstance(e, AttributeError):
        m = _re.search(r"'([\w.]+)' object has no attribute '(\w+)'", metin)
        if m:
            return f"'{_py_tur(m[1])}' türündeki değerin '{m[2]}' özelliği yok."
        return f"Böyle bir özellik yok ({metin})."
    if isinstance(e, KeyError):
        return f"Anahtar bulunamadı: {metin}."
    if isinstance(e, IndexError):
        return "Sıra (indeks) aralığın dışında."
    if isinstance(e, RuntimeError) and "changed size during iteration" in metin:
        return "Koleksiyon gezinilirken boyutu değiştirildi."
    if metin and _re.search(r"[çğıöşüÇĞİÖŞÜ]", metin):
        return metin  # Petek'in kendi (Türkçe) iç iletisi, ör. NotImplementedError("Bu yapı henüz ...")
    if isinstance(e, NotImplementedError):
        return "Bu özellik henüz desteklenmiyor."
    return None


def dosya_hatasi_satiri(eylem, yol, hata, renkli=True):
    """Komut satırı araçları için: Türkçe dosya iletisi (+ varsa ipucu satırı). Bulunamayan dosya ayrı iletilir."""
    if isinstance(hata, FileNotFoundError):
        return f"'{yol}' dosyası bulunamadı."
    mesaj, ipucu = dosya_hatasi(eylem, yol, hata)
    return mesaj + (f"\n  {boya('🍯 Petek İpucu:', '1;32', renkli)} {ipucu}" if ipucu else "")


# Derlenmiş programın ilk baytları: ELF (Linux), PE (Windows), Mach-O (macOS)
_PROGRAM_IMZALARI = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce",
                     b"\xca\xfe\xba\xbe")


def uzerine_yazma_engeli(yol, tur):
    """Çıktı üreten komutlar kullanıcının dosyasını silmesin: 'yol' Petek kaynak dosyası adıysa ya da var olan ve başka türden
    bir dosyaysa Türkçe neden, yazılabilirse None. tur: 'html', 'program' (derlenmiş ikili), 'uretilen' (C ya da Assembly).
    Boş dosyanın ve /dev/null gibi özel dosyaların üzerine yazılabilir."""
    uzanti = os.path.splitext(yol)[1].lower()
    if uzanti in (".bal", ".defter"):
        return f"'{yol}' bir Petek {'programının' if uzanti == '.bal' else 'defterinin'} adı; çıktı onun üzerine yazılmaz."
    if tur == "program" and os.path.isdir(yol):
        return f"'{yol}' adında bir klasör var; derlenen program bu ada yazılamaz."
    try:
        if not os.path.isfile(yol) or os.path.getsize(yol) == 0:
            return None
        with open(yol, "rb") as f:
            bas = f.read(512)
    except OSError:
        return None  # yazma denemesi nedeni kendisi bildirir
    if tur == "html":
        uygun = uzanti in (".html", ".htm") or bas.lstrip(b"\xef\xbb\xbf \t\r\n").lower().startswith((b"<!doctype html", b"<html"))
        beklenen = "bir HTML dosyası"
    elif tur == "program":
        uygun, beklenen = bas.startswith(_PROGRAM_IMZALARI), "derlenmiş bir program"
    else:
        uygun, beklenen = b"Petek" in bas.split(b"\n", 1)[0], "Petek'in ürettiği bir dosya"
    return None if uygun else f"'{yol}' zaten var ve {beklenen} değil; üzerine yazılmadı."


def _cikti_klasoru_engeli(yol):
    """Çıktının yazılacağı klasör yoksa ya da yazılamıyorsa Türkçe neden (bağlayıcı bunu en sonda, İngilizce söylüyordu)."""
    klasor = os.path.dirname(yol)
    if klasor and not os.path.isdir(klasor):
        return f"'{klasor}' klasörü yok; derlenen program '{yol}' yoluna yazılamaz."
    if not os.path.exists(yol) and not os.access(klasor or ".", os.W_OK):
        return f"'{klasor or '.'}' klasörüne yazma izni yok; derlenen program '{yol}' yoluna yazılamaz."
    return None


def derleme_ciktisi_engeli(dosya_yolu, ikili_yolu, uretilen_yolu=None, renkli=True):
    """'petek derle' çıktılarının (ikili ve varsa üretilen C/Assembly dosyası) yazılmasını engelleyen neden ve ipucu,
    hazır ileti olarak; engel yoksa None."""
    engel = ikili_yolu and _cikti_klasoru_engeli(ikili_yolu)
    ipucu = f"Çıktı için başka bir ad ver: petek derle {dosya_yolu} -o <ad>"
    uzanti = os.path.splitext(ikili_yolu or "")[1].lower()
    if not engel and uzanti in (".c", ".s"):
        # '-o p.c' yazan genellikle üretilen kaynağı ister; '--c' ile aynı ad olursa C derleyicisi kendi girdisini ezecekti
        secenek = "--c" if uzanti == ".c" else "--yalnızca-asm"
        engel = f"'{ikili_yolu}' derlenen programın adı olamaz: '{uzanti}' {'C' if uzanti == '.c' else 'Assembly'} kaynağının uzantısıdır."
        ipucu = f"Üretilen kaynağı görmek için: petek derle {dosya_yolu} {secenek}. Programın adı için: -o <ad>"
    if not engel and ikili_yolu:
        engel = uzerine_yazma_engeli(ikili_yolu, "program")
    if not engel and uretilen_yolu:
        engel = uzerine_yazma_engeli(uretilen_yolu, "uretilen")
        ipucu = f"Üretilen kod bu ada yazılır; önce '{uretilen_yolu}' dosyasını yeniden adlandır ya da taşı."
    return f"{boya('[Hata]', '1;31', renkli)} {engel}\n  {boya('🍯 Petek İpucu:', '1;32', renkli)} {ipucu}" if engel else None
