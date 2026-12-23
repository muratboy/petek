"""
Petek Programlama Dili - Etkileşimli Kabuk (REPL)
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

import atexit

try:
    import readline
except ImportError:
    readline = None

from petek.belirtec import SozcukCozumleyici, BelirtecTuru, turkce_kucuk
from petek.ayristirici import SozdizimCozumleyici
from petek.yorumlayici import Yorumlayici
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
_BLOK_DALI_BAS_KELIMELER = ('değilse', 'degilse', 'yoksa', 'yakala', 'aksilik')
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


def blok_derinligi(metin):
    """Girdi henüz bitmediyse (açık blok, parantez, metin ya da yorum) 1, tamamsa 0 döndürür."""
    if not any(s.strip() and not s.strip().startswith('#') for s in metin.splitlines()):
        return 0

    # 1. Sözcük çözümleme: yalnız kapanmamış metin/yorum devam satırı ister; öteki sözcük hataları
    #    (ör. '2 ^ 3') boş satır beklemeden hemen gösterilir.
    try:
        belirtecler = SozcukCozumleyici(metin).belirtecleri_al()
    except PetekHatasi as e:
        return 1 if str(getattr(e, "mesaj", "")).startswith(
            ("Kapatılmamış metin", "Kapatılmamış çok satırlı metin", "Kapatılmamış çok satırlı yorum")
        ) else 0
    except Exception:
        return 0
    anlamli = [b for b in belirtecler if b.tur not in _GORUNMEZ_BELIRTECLER]
    if not anlamli:
        return 0

    # 2. Satır sonu ya da dal başı blok açıyor mu? Belirteçlere bakılır: metnin içindeki ':' veya
    #    'yap' (ör. yazdır("a:"), x = "test_yap") blok açmaz.
    son = anlamli[-1]
    ilk = next(b for b in anlamli if b.satir == son.satir)
    if son.tur == BelirtecTuru.IKI_NOKTA or _belirtec_kelimesi(son) in _BLOK_ACAN_SON_KELIMELER:
        return 1
    # Çok satırlı şart ifadesi başlatıcı: tek '=' ile biten satır ('==', '!=', '<=', '>=' ayrı belirteçtir)
    if son.tur == BelirtecTuru.ATAMA:
        return 1
    if _belirtec_kelimesi(ilk) in _BLOK_DALI_BAS_KELIMELER:
        return 1

    # 3. Açık parantez derinliği
    acik_p = sum(1 for b in belirtecler if b.tur in (BelirtecTuru.SOL_PARANTEZ, BelirtecTuru.SOL_KOSELI, BelirtecTuru.SOL_SUSLU))
    kapali_p = sum(1 for b in belirtecler if b.tur in (BelirtecTuru.SAG_PARANTEZ, BelirtecTuru.SAG_KOSELI, BelirtecTuru.SAG_SUSLU))
    if acik_p > kapali_p:
        return 1

    # 4. Ayrıştırıcı denetimi: eksik blok gövdesi ya da yarım çok satırlı ifade devam satırı ister
    try:
        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<kabuk>", kaynak_kod=metin)
        ayristirici.ayristir()
    except Exception as e:
        mesaj = getattr(e, 'mesaj', str(e))
        if (
            'girintili bir satır bekleniyordu' in mesaj
            or 'Çok satırlı şart ifadesinde' in mesaj
            or 'Değer üreten seçim ifadesinde en az bir durum' in mesaj
        ):
            return 1

    return 0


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


def kabuk_baslat():
    """Etkileşimli Petek REPL oturumunu başlatır."""
    _gecmisi_hazirla()
    print(BANNER if renkli_mi(sys.stdout) else renksiz(BANNER))

    yorumlayici = Yorumlayici(dosya_adi="<kabuk>")
    oturum_degiskenleri = set(yorumlayici.ortam.degerler.keys())

    tampon = []

    while True:
        try:
            if not tampon:
                istem = _istem_al(ana=True)
            else:
                istem = _istem_al(ana=False)

            satir = input(istem)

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
                    import os
                    os.system('cls' if os.name == 'nt' else 'clear')
                    continue
                if komut in (".değişkenler", ".degiskenler"):
                    kullanici_degiskenleri = {
                        k: v for k, v in yorumlayici.ortam.degerler.items()
                        if k not in oturum_degiskenleri
                    }
                    if not kullanici_degiskenleri:
                        print(f"  {boya('(Henüz tanımlanmış bir değişken yok)', '90', renkli_mi(sys.stdout))}")
                    else:
                        for k, v in kullanici_degiskenleri.items():
                            print(f"  {boya(k, '36', renkli_mi(sys.stdout))} = {deger_metinlestir(v)}")
                    continue

            if not satir.strip() and tampon and not _acik_metin_veya_yorum_mu("\n".join(tampon)):
                tam_kod = "\n".join(tampon)
                tampon.clear()
            else:
                tampon.append(satir)
                tam_kod = "\n".join(tampon)
                if blok_derinligi(tam_kod) > 0:
                    continue
                tampon.clear()
            if not tam_kod.strip():
                continue

            try:
                cozumleyici = SozcukCozumleyici(tam_kod, dosya_adi="<kabuk>")
                tam_kod = cozumleyici.kaynak_kod
                belirtecler = cozumleyici.belirtecleri_al()

                ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<kabuk>", kaynak_kod=tam_kod)
                ast = ayristirici.ayristir()

                yorumlayici.kaynak_kod = tam_kod
                sonuc = yorumlayici.yorumla(ast)

                # Eğer bir ifade deyimi doğrudan değer ürettiyse (örn: 5 + 3), sonucu göster
                if sonuc is not None:
                    print(f"{boya('=>', '1;35', renkli_mi(sys.stdout))} {deger_metinlestir(sonuc)}")

            except PetekHatasi as yh:
                print(yh.bicimlendir(renkli_mi(sys.stdout)))
            except Exception as e:
                print(f"{boya('[Beklenmeyen Sistem Hatası]', '1;31', renkli_mi(sys.stdout))} {istisna_turkce(e)}")

        except (KeyboardInterrupt, EOFError):
            print(f"\n{boya('Program sonlandırıldı. Görüşmek üzere!', '1;33', renkli_mi(sys.stdout))}")
            break
