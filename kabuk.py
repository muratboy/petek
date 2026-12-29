"""
Petek Programlama Dili - Etkileşimli Kabuk (REPL)
"""

import sys
import os
import re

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

import atexit

try:
    import readline
except ImportError:
    readline = None

from petek.belirtec import SozcukCozumleyici, BelirtecTuru, turkce_kucuk, gizli_ad_mi
from petek.ayristirici import BosDugumu, EgerDugumu, IfadeDeyimiDugumu, KalipTanimDugumu, KosulIfadesiDugumu, SozdizimCozumleyici
from petek.yorumlayici import Yorumlayici
from petek.calisma import KovanTablosu
from petek.yerlesik import deger_metinlestir
from petek.hata import PetekHatasi, istisna_turkce, renkli_mi, boya, renksiz

SURUM = "0.8.0"

BANNER = f"""\033[1;33m
   ___   
  /   \\   \033[1;32mPetek Programlama Dili\033[1;33m [.bal] [Sürüm {SURUM}]
 | 🐝  |  \033[0;37mAltıgen hücreler, bal gibi kodlar.\033[1;33m
  \\___/   \033[0;36mYardım: .yardım | Çıkış: .çıkış\033[0m
"""

YARDIM_METNI = """\033[1mKullanılabilir Kabuk Komutları:\033[0m
  \033[33m.yardım\033[0m      - Bu yardım mesajını gösterir.
  \033[33m.örnekler\033[0m    - Temel Petek dili örneklerini listeler.
  \033[33m.değişkenler\033[0m - Tanımlı değişkenlerini listeler.
  \033[33m.temizle\033[0m     - Ekranı temizler.
  \033[33m.çıkış\033[0m       - Kabuktan çıkar.

\033[1mTemel Sözdizimi İpuçları (Girinti Tabanlı):\033[0m
  • Değişken atama:  \033[32mx = 10\033[0m veya \033[32mdeğişken isim = "Deniz"\033[0m
  • Dizi ve Sözlük:  \033[32mnotlar = [85, 90]\033[0m, \033[32mbilgi = {"ad": "Ali"}\033[0m
  • Ekrana yazma:    \033[32myaz("Merhaba", isim)\033[0m
  • Koşul:           \033[32meğer x > 5 ise\033[0m (\033[32meğer\033[0m yazmak isteğe bağlı)
  • Döngü:           \033[32m1 .. 5 arası her i için\033[0m
  • Dizi Gezinme:    \033[32mher eleman içinde dizi\033[0m
"""

ORNEKLER_METNI = """\033[1mHızlı Kod Örnekleri (.bal):\033[0m

1) \033[36mKoşul Yapısı (Girinti ile):\033[0m
   eğer puan >= 70 ise
       yaz("Başarılı!")
   değilse
       yaz("Daha çok çalışmalısın.")

2) \033[36mAralık Döngüsü:\033[0m
   1 .. 5 arası her i için
       yaz("Petek gözü:", i)

3) \033[36mSözlük ve Gezinme:\033[0m
   değişken kisi = {"ad": "Zeynep", "yaş": 16}
   yaz(kisi["ad"], kisi["yaş"])
"""


_BLOK_ACAN_SON_KELIMELER = ('yap', 'ise', 'için', 'icin', 'tekrarla', 'iken', 'dene', 'göre', 'gore')
_BLOK_SURDUREN_BAS_KELIMELER = ('değilse', 'degilse', 'yoksa', 'yakala', 'aksilik', 'örnekler', 'ornekler')
_GORUNMEZ_BELIRTECLER = (BelirtecTuru.YENI_SATIR, BelirtecTuru.GIRINTI, BelirtecTuru.CIKINTI, BelirtecTuru.DOSYA_SONU)


def _belirtec_kelimesi(b):
    """Anahtar kelime/ad belirtecinin küçük harfli metni; metin ve sayı değişmezleri kelime sayılmaz."""
    if b.tur in (BelirtecTuru.METIN, BelirtecTuru.SAYI):
        return None
    return turkce_kucuk(str(b.deger))


def _acik_metin_veya_yorum_mu(metin):
    """Kaynakta kapatılmamış metin veya çok satırlı yorum varsa True döner."""
    try:
        SozcukCozumleyici(metin).belirtecleri_al()
        return False
    except PetekHatasi as e:
        return str(getattr(e, "mesaj", "")).startswith(
            ("Kapatılmamış metin", "Kapatılmamış çok satırlı metin", "Kapatılmamış çok satırlı yorum")
        )
    except Exception:
        return False


def _girinti(satir):
    return len(satir) - len(satir.lstrip())


def girdi_durumu(metin):
    """Kabuk girdisinin durumu: 'eksik' (devam satırı şart: açık blok başı, parantez, metin ya da yorum),
    'blok' (çalışabilir ama son satırı bir bloğun içinde, blok sürebilir) ya da 'tamam' (hemen çalışır)."""
    if not any(s.strip() and not s.strip().startswith('#') for s in metin.splitlines()):
        return "tamam"

    # 1. Sözcük çözümleme: yalnız kapanmamış metin/yorum devam satırı ister; öteki sözcük hataları
    #    (ör. '2 ^ 3') boş satır beklemeden hemen gösterilir.
    try:
        belirtecler = SozcukCozumleyici(metin).belirtecleri_al()
    except PetekHatasi as e:
        return "eksik" if str(getattr(e, "mesaj", "")).startswith(
            ("Kapatılmamış metin", "Kapatılmamış çok satırlı metin", "Kapatılmamış çok satırlı yorum")
        ) else "tamam"
    except Exception:
        return "tamam"
    anlamli = [b for b in belirtecler if b.tur not in _GORUNMEZ_BELIRTECLER]
    if not anlamli:
        return "tamam"

    # 2. Satır sonu blok açıyor mu? Belirteçlere bakılır: metnin içindeki ':' veya
    #    'yap' (ör. yazdır("a:"), x = "test_yap") blok açmaz.
    son = anlamli[-1]
    if son.tur == BelirtecTuru.IKI_NOKTA or _belirtec_kelimesi(son) in _BLOK_ACAN_SON_KELIMELER:
        return "eksik"
    # Çok satırlı şart ifadesi başlatıcı: tek '=' ile biten satır ('==', '!=', '<=', '>=' ayrı belirteçtir)
    if son.tur == BelirtecTuru.ATAMA:
        return "eksik"
    # İşlevin altındaki tek sözcüklük 'örnekler' satırı da blok başıdır
    if (_belirtec_kelimesi(son) in ('örnekler', 'ornekler') and son.satir != anlamli[0].satir
            and all(b is son or b.satir != son.satir for b in anlamli)):
        return "eksik"

    # 3. Açık parantez derinliği
    acik_p = sum(1 for b in belirtecler if b.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU))
    kapali_p = sum(1 for b in belirtecler if b.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU))
    if acik_p > kapali_p:
        return "eksik"

    # Sözcük çözümleyici dosya sonunda açık blokları kapatır: sondaki çıkıntı sayısı, son satırın içinde
    # bulunduğu blok sayısıdır (girintili yapıştırılan kodda ilk satırın kendi girintisi sayılmaz).
    acik_blok = 0
    while belirtecler[-2 - acik_blok].tur == BelirtecTuru.CIKINTI:
        acik_blok += 1
    if _girinti(next(s for s in metin.splitlines() if s.strip())):
        acik_blok -= 1

    # 4. Ayrıştırıcı denetimi: eksik blok gövdesi ya da yarım çok satırlı ifade devam satırı ister
    try:
        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<kabuk>", kaynak_kod=metin)
        deyimler = ayristirici.ayristir().deyimler
    except Exception as e:
        mesaj = getattr(e, 'mesaj', str(e))
        # Blok başlığından sonra girintisiz bir satır yazılmışsa hata kesindir, devam satırı düzeltmez.
        govde_eksik = 'girintili bir satır bekleniyordu' in mesaj and not any(
            (b.satir, b.sutun) == (e.satir, e.sutun) for b in anlamli)
        if (
            govde_eksik
            or 'Çok satırlı şart ifadesinde' in mesaj
            or 'Değer üreten seçim ifadesinde en az bir durum' in mesaj
            or (acik_blok > 0 and '`yakala` bekleniyordu' in mesaj)
        ):
            return "eksik"
        return "tamam"

    # 'kalıp K' tek başına boş kalıptır, ama alanları genellikle alt satırlarda gelir
    if deyimler and isinstance(deyimler[-1], KalipTanimDugumu) and not (deyimler[-1].alanlar or deyimler[-1].metotlar):
        return "blok"
    return "blok" if acik_blok > 0 else "tamam"


def blok_derinligi(metin):
    """Girdi henüz bitmediyse (açık blok, parantez, metin ya da yorum) 1, tamamsa 0 döndürür."""
    return 0 if girdi_durumu(metin) == "tamam" else 1


def _blogu_bitirir_mi(tampon, satir):
    """Bloğun başlığı ile aynı hizada başlayan yeni bir deyim bloğu bitirir; dal ve yorum satırları sürdürür."""
    if _girinti(satir) > _girinti(tampon[0]) or satir.lstrip().startswith(('#', '/*')):
        return False
    kelime = re.match(r"\w*", satir.lstrip()).group()
    return turkce_kucuk(kelime) not in _BLOK_SURDUREN_BAS_KELIMELER


_gecmis_yuklendi = False


def _istem_al(ana=True):
    """Readline etkinken ve girdi terminal iken ANSI kodlarını \\001...\\002 ile sarar; çıktı renksizse
    (renkli_mi) düz istem."""
    if not renkli_mi(sys.stdout):
        return "petek> " if ana else "  bal> "
    if readline is not None:
        try:
            if sys.stdin and sys.stdin.isatty():
                return "\001\033[1;33m\002petek>\001\033[0m\002 " if ana else "\001\033[1;36m\002  bal> \001\033[0m\002 "
        except Exception:
            pass
    return "\033[1;33mpetek>\033[0m " if ana else "\033[1;36m  bal> \033[0m "


def _gecmisi_hazirla():
    """Yalnızca etkileşimli tty oturumlarında REPL geçmişini yükler ve çıkışta kaydeder."""
    global _gecmis_yuklendi
    if _gecmis_yuklendi or readline is None:
        return
    try:
        if not sys.stdin.isatty():
            return
    except Exception:
        return

    gecmis_dosyasi = os.path.expanduser("~/.petek_gecmis")
    try:
        readline.set_history_length(1000)
        if os.path.exists(gecmis_dosyasi):
            readline.read_history_file(gecmis_dosyasi)
    except OSError:
        pass

    def _gecmisi_kaydet():
        try:
            readline.set_history_length(1000)
            readline.write_history_file(gecmis_dosyasi)
        except OSError:
            pass

    atexit.register(_gecmisi_kaydet)
    _gecmis_yuklendi = True


def _degerini_veren(d):
    """Dalları tek ifade olan koşul deyimi ('x > 3 ise "büyük" yoksa "küçük"') kabukta koşullu ifade sayılır, değeri
    gösterilir. Öteki deyimler olduğu gibi döner."""
    if not isinstance(d, EgerDugumu):
        return d
    dallar = [(d.kosul, d.govde), *d.degilse_egerler]
    if d.degilse_govde:
        dallar.append((None, d.degilse_govde))
    if not all(len(g) == 1 and isinstance(g[0], IfadeDeyimiDugumu) for _kosul, g in dallar):
        return d
    degerler = [(kosul, g[0].ifade) for kosul, g in dallar if kosul is not None]
    varsayilan = d.degilse_govde[0].ifade if d.degilse_govde else BosDugumu(satir=d.satir, sutun=d.sutun)
    return IfadeDeyimiDugumu(KosulIfadesiDugumu(degerler, varsayilan, satir=d.satir, sutun=d.sutun), satir=d.satir, sutun=d.sutun)


def _calistir(yorumlayici, tam_kod):
    """Kabuğa yazılan kodu çalıştırır; değer üreten ifadenin sonucunu ve hataları gösterir."""
    try:
        cozumleyici = SozcukCozumleyici(tam_kod, dosya_adi="<kabuk>")
        tam_kod = cozumleyici.kaynak_kod
        belirtecler = cozumleyici.belirtecleri_al()

        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<kabuk>", kaynak_kod=tam_kod)
        ast = ayristirici.ayristir()
        ast.deyimler[-1:] = map(_degerini_veren, ast.deyimler[-1:])

        yorumlayici.kaynak_kod = tam_kod
        sonuc = yorumlayici.yorumla(ast)

        # Eğer bir ifade deyimi doğrudan değer ürettiyse (örn: 5 + 3), sonucu göster; atama ve tanım sessizdir
        if sonuc is not None and isinstance(ast.deyimler[-1], IfadeDeyimiDugumu):
            print(f"{boya('=>', '1;35', renkli_mi(sys.stdout))} {deger_metinlestir(sonuc)}")

    except PetekHatasi as yh:
        print(yh.bicimlendir(renkli_mi(sys.stdout)))
    except KeyboardInterrupt:
        print(f"\n{boya('[Durduruldu]', '1;33', renkli_mi(sys.stdout))} Program kullanıcı tarafından iptal edildi.")
    except Exception as e:
        print(f"{boya('[Beklenmeyen Sistem Hatası]', '1;31', renkli_mi(sys.stdout))} {istisna_turkce(e)}")


def kabuk_baslat():
    """Etkileşimli Petek REPL oturumunu başlatır."""
    _gecmisi_hazirla()
    print(BANNER if renkli_mi(sys.stdout) else renksiz(BANNER))

    yorumlayici = Yorumlayici(dosya_adi="<kabuk>", kovan_tablosu=KovanTablosu(etkilesimli=True))
    oturum_degiskenleri = set(yorumlayici.ortam.degerler.keys())

    tampon = []
    durum = "tamam"

    while True:
        try:
            satir = input(_istem_al(ana=not tampon))

            # Boş satır girdiyi, yeni bir deyim bloğu bitirir
            if tampon and (not _acik_metin_veya_yorum_mu("\n".join(tampon)) if not satir.strip()
                           else durum == "blok" and _blogu_bitirir_mi(tampon, satir)):
                tam_kod = "\n".join(tampon)
                tampon.clear()
                _calistir(yorumlayici, tam_kod)
                if not satir.strip():
                    continue

            # Kabuk özel komutları (sadece tampon boşken)
            if not tampon:
                komut = turkce_kucuk(satir.strip())
                if komut in (".çıkış", ".cikis", "çıkış", "cikis", "exit", "quit"):
                    print(f"{boya('Görüşmek üzere! 🐝', '1;33', renkli_mi(sys.stdout))}")
                    break
                if komut in (".yardım", ".yardim", "yardım", "yardim"):
                    print(YARDIM_METNI if renkli_mi(sys.stdout) else renksiz(YARDIM_METNI))
                    continue
                if komut in (".örnekler", ".ornekler"):
                    print(ORNEKLER_METNI if renkli_mi(sys.stdout) else renksiz(ORNEKLER_METNI))
                    continue
                if komut in (".temizle", "clear"):
                    os.system('cls' if os.name == 'nt' else 'clear')
                    continue
                if komut in (".değişkenler", ".degiskenler"):
                    kullanici_degiskenleri = {
                        k: v for k, v in yorumlayici.ortam.degerler.items()
                        if k not in oturum_degiskenleri and not gizli_ad_mi(k)
                    }
                    if not kullanici_degiskenleri:
                        print(f"  {boya('(Henüz tanımlanmış bir değişken yok)', '90', renkli_mi(sys.stdout))}")
                    else:
                        for k, v in kullanici_degiskenleri.items():
                            print(f"  {boya(k, '36', renkli_mi(sys.stdout))} = {deger_metinlestir(v)}")
                    continue

            tampon.append(satir)
            tam_kod = "\n".join(tampon)
            durum = girdi_durumu(tam_kod)
            if durum != "tamam":
                continue
            tampon.clear()
            if tam_kod.strip():
                _calistir(yorumlayici, tam_kod)

        except KeyboardInterrupt:
            if tampon:  # yarım kalan girdiden vazgeçilir, oturum sürer
                tampon.clear()
                print()
                continue
            print(f"\n{boya('Program sonlandırıldı. Görüşmek üzere!', '1;33', renkli_mi(sys.stdout))}")
            break
        except EOFError:
            if tampon and durum == "blok":
                print()
                _calistir(yorumlayici, "\n".join(tampon))
            print(f"\n{boya('Program sonlandırıldı. Görüşmek üzere!', '1;33', renkli_mi(sys.stdout))}")
            break
