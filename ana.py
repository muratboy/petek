#!/usr/bin/env python3
"""
Petek Programlama Dili - Ana Komut Satırı Arayüzü (CLI)

Kullanım:
  python3 ana.py                     -> Etkileşimli Kabuğu (REPL) başlatır
  python3 ana.py program.bal         -> Belirtilen Petek kaynak dosyasını (.bal) çalıştırır
  python3 ana.py --hızlı program.bal -> Python'a çevirip hızlı çalıştırır (ASCII: --hizli)
  python3 ana.py program.bal --hızlı -> Bayrak sırasından bağımsız hızlı çalıştırma
  python3 ana.py --izle program.bal  -> Adım adım izleme moduyla çalıştırır
  python3 ana.py python program.bal  -> Programın Python karşılığını standart çıktıya yazar
  python3 ana.py --python program.bal-> Programın Python karşılığını standart çıktıya yazar
  python3 ana.py test [hedef ...]    -> Sınav/test dosyalarını bulur ve çalıştırır (veya: --test)
  python3 ana.py test --hızlı [...]  -> Hızlı modda sınavları çalıştırır (veya: --hizli)
  python3 ana.py test d.bal::test_ad -> Dosyada yalnız adı verilen sınav işlevini çalıştırır
  python3 ana.py test --json [...]   -> Sonuçları tek satır JSON yazar (editör Test Gezgini)
  python3 ana.py defter ders.defter  -> Defterin kod gözlerini çalıştırır, çıktıları dosyaya yazar (--html: HTML sayfası)
  python3 ana.py web [port]          -> Web sunucusu ve oyun alanını başlatır (varsayılan: 8080)
  python3 ana.py html [hedef]        -> Bağımsız tek dosya HTML oyun alanı üretir
  python3 ana.py ogretici [port]     -> Etkileşimli Öğreticiyi web arayüzünde başlatır (veya: tutorial)
  python3 ana.py ogretici --html [h] -> Bağımsız tek dosya HTML öğretici üretir (varsayılan: docs/ogretici.html)
  python3 ana.py lsp                 -> Dil Sunucusu (LSP / Language Server) başlatır (veya: --lsp)
  python3 ana.py -v, --sürüm         -> Sürüm bilgisini gösterir (Petek 0.8.0)
  python3 ana.py -h, --help, yardım  -> Türkçe yardım metnini gösterir
"""

import sys
import os
import argparse
import fnmatch
import re
import shlex
import difflib
import contextlib
import functools
import io
import json
import time
try:
    import termios
except ImportError:  # Windows
    termios = None

# Paket adından bağımsız önyükleme: 'petek' paketini sys.modules'a kaydet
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

from petek import __version__
from petek.belirtec import SozcukCozumleyici, kip_belirle
from petek.ayristirici import SozdizimCozumleyici
from petek.yorumlayici import Yorumlayici, beklenmeyen_hatayi_cevir
from petek.cevirici import cevir, cevir_ve_calistir, petek_hatasi_yap
from petek.hata import (PetekHatasi, DonusIadesi, KirKontrolu, DevamKontrolu, istisna_turkce, dosya_hatasi_satiri, ilk_harf_kucuk, renkli_mi, boya,
                        en_yakin_aday, uzerine_yazma_engeli)
from petek.kabuk import kabuk_baslat
from petek import calisma


YARDIM_METNI = f"""Petek Programlama Dili - Ana Komut Satırı Arayüzü (CLI) [Sürüm {__version__}]

Kullanım:
  petek                             -> Etkileşimli Kabuğu (REPL) başlatır
  petek <dosya.bal>                 -> Belirtilen Petek kaynak dosyasını çalıştırır
  petek --hızlı <dosya.bal>         -> Python'a çevirip hızlı çalıştırır (veya: --hizli)
  petek <dosya.bal> --hızlı         -> Bayrak sırasından bağımsız hızlı çalıştırma
  petek <dosya.bal> -- --seçenek    -> '--' sonrasındaki her şeyi programa verir (programda: argümanlar())
  petek --izle <dosya.bal>          -> Adım adım izleme moduyla çalıştırır
  petek <dosya.bal> --izle          -> Bayrak sırasından bağımsız izleme modu
  petek --python <dosya.bal>        -> Programın Python karşılığını standart çıktıya yazar
  petek python <dosya.bal>          -> Programın Python karşılığını standart çıktıya yazar
  petek test [hedef ...]            -> Sınav/test dosyalarını bulur ve çalıştırır (veya: --test, sınav)
  petek test --hızlı [hedef ...]    -> Hızlı modda sınavları çalıştırır (veya: --hizli)
  petek test dosya.bal::test_ad     -> Dosyada yalnız adı verilen sınav işlevini çalıştırır
  petek test --json [hedef ...]     -> Sonuçları tek satır JSON yazar (editör Test Gezgini)
  petek defter <ders.defter>        -> Defterin bütün kod gözlerini çalıştırır, çıktıları dosyaya yazar
  petek defter <ders.defter> --html [-o sayfa.html] -> Defteri tek dosya, çevrimdışı etkileşimli HTML sayfasına çevirir
  petek web [port]                  -> Web sunucusu ve oyun alanını başlatır (varsayılan: 8080)
  petek html [hedef]                -> Bağımsız tek dosya HTML oyun alanı üretir
  petek ogretici [port]             -> Etkileşimli Öğreticiyi web arayüzünde başlatır (veya: tutorial)
  petek ogretici --html [hedef]     -> Bağımsız tek dosya HTML öğretici üretir (varsayılan: docs/ogretici.html)
  petek lsp                         -> Dil Sunucusu (LSP) modunda başlatır (veya: --lsp)
  petek denetle [hedef ...]         -> Statik tür ve anlam denetimi yapar (veya: --denetle)
  petek derle <dosya.bal> [-o çıktı] [--hedef=c|asm] [--asm] [--c] [--yalnızca-asm] [--sözleşmesiz] [--hızlı-gerçek] -> yerel ikiliye derler (veya: --derle); --hızlı-gerçek: gerçek sayılar double (çok hızlı, son basamaklar yorumlayıcıdan ayrılabilir)
  petek -v, --version, --sürüm      -> Dilin sürümünü gösterir (Petek {__version__})
  petek -h, --help, yardım          -> Bu yardım metnini gösterir
"""


# argparse'ın İngilizce hata iletileri -> Türkçe (bilinmeyen bir ileti olduğu gibi geçer)
_ARGPARSE_ILETILERI = (
    (r"unrecognized arguments: (.+)", "Tanınmayan seçenek/argüman: {0}"),
    (r"argument ([^:]+): expected one argument", "'{0}' seçeneği bir değer bekliyor."),
    (r"argument ([^:]+): expected at most one argument", "'{0}' seçeneği en çok bir değer alır."),
    (r"argument ([^:]+): expected at least one argument", "'{0}' seçeneği en az bir değer bekliyor."),
    (r"argument ([^:]+): invalid choice: (.+?) \(choose from (.+)\)", "'{0}' için geçersiz değer: {1} (seçenekler: {2})."),
    (r"argument ([^:]+): ignored explicit argument (.+)", "'{0}' seçeneği değer almaz ({1} verildi)."),
    (r"argument ([^:]+): invalid \w+ value: (.+)", "'{0}' için geçersiz değer: {1}."),
    (r"argument ([^:]+): not allowed with argument (.+)", "'{0}' seçeneği '{1}' ile birlikte kullanılamaz."),
    (r"the following arguments are required: (.+)", "Şu argümanlar gerekli: {0}."),
)


def argparse_iletisi_turkce(message):
    import re
    for desen, kalip in _ARGPARSE_ILETILERI:
        m = re.fullmatch(desen, message.strip())
        if m:
            return kalip.format(*m.groups())
    return message


class TurkceArgumentParser(argparse.ArgumentParser):
    """Bilinmeyen bayraklarda ve sözdizim hatalarında Türkçe hata mesajı veren argüman ayrıştırıcı."""

    def error(self, message):
        turkce_mesaj = argparse_iletisi_turkce(message)
        print(f"{boya('[Hata]', '1;31', renkli_mi())} {turkce_mesaj}", file=sys.stderr)
        print("Yardım için: python3 ana.py --help", file=sys.stderr)
        sys.exit(2)


def _hata_bas(metin):
    """Hata iletisini standart hataya (stderr) yazar. Programın o ana dek yazdıklarıyla sırası karışmasın diye
    önce standart çıktıyı boşaltır; böylece çıktı bir dosyaya ya da başka bir programa yönlendirildiğinde
    hata iletisi ona karışmaz."""
    sys.stdout.flush()
    print(metin, file=sys.stderr)


def _bulunamayan_dosya_ipucu(yol, sonraki=()):
    """Bulunamayan program dosyası için öneri: eksik '.bal', yanlış yazılmış alt komut ya da dosya adı (yoksa None).
    sonraki: komut satırında yoldan sonra gelen argümanlar ('petek çalıştır p.bal')."""
    if os.path.isfile(yol + ".bal"):
        return f"Bunu mu demek istedin: '{yol}.bal'?"
    if re.fullmatch(r"\w+", yol):
        komut = en_yakin_aday(yol, list(_ALT_KOMUTLAR))
        if komut:
            return f"Bunu mu demek istedin: 'petek {komut}'?"
        if sonraki and sonraki[0].endswith(".bal") and os.path.isfile(sonraki[0]):
            return f"Programı çalıştırmak için dosyanın adını yazman yeter: petek {_kabukta_yazimi(sonraki[0])}"
    klasor, ad = os.path.split(yol)
    try:
        adaylar = {d[:-4]: d for d in os.listdir(klasor or ".") if d.endswith(".bal")}
    except OSError:
        return None
    yakin = en_yakin_aday(ad[:-4] if ad.endswith(".bal") else ad, list(adaylar))
    return f"Bunu mu demek istedin: '{os.path.join(klasor, adaylar[yakin])}'?" if yakin else None


def _dosya_yok(yol, sonraki=()):
    """Bulunamayan dosyanın iletisini ve önerisini yazıp 1 koduyla çıkar."""
    _hata_bas(f"{boya('[Hata]', '1;31', renkli_mi())} '{yol}' dosyası bulunamadı.")
    ipucu = _bulunamayan_dosya_ipucu(yol, sonraki)
    if ipucu:
        _hata_bas(f"  {boya('🍯 Petek İpucu:', '1;32', renkli_mi())} {ipucu}")
    sys.exit(1)


def dosya_oku(dosya_yolu, sonraki=()):
    if not os.path.exists(dosya_yolu):
        _dosya_yok(dosya_yolu, sonraki)

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        _hata_bas(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', dosya_yolu, e, renkli_mi())}")
        sys.exit(1)


def dosya_calistir(dosya_yolu, izle=False, betik_argumanlari=None):
    """Verilen .bal dosyasını okur ve yorumlayıcı ile çalıştırır."""
    kaynak_kod = dosya_oku(dosya_yolu, betik_argumanlari or ())

    from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
    engellendi, cikti, cikis_kodu, s_ast = sistem_kipi_calistirma_oncesi_denetle(
        kaynak_kod, dosya_adi=dosya_yolu, hizli=False, ast_ver=True, renkli=renkli_mi()
    )
    if engellendi:
        if cikti:
            _hata_bas(cikti)
        sys.exit(cikis_kodu)
    elif cikti:
        print(cikti, file=sys.stderr)

    from petek.yerlesik import betik_argumanlarini_ayarla
    onceki_arg = betik_argumanlarini_ayarla(betik_argumanlari)
    calisma.aridan_cikis = _hemen_bitir if _komut_satirinda else None
    try:
        if s_ast is not None:
            from petek.yorumlayici import SistemYorumlayici
            yorumlayici = SistemYorumlayici(dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod, izle=izle)
            yorumlayici.yorumla(s_ast)
        else:
            cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_yolu)
            kaynak_kod = cozumleyici.kaynak_kod
            belirtecler = cozumleyici.belirtecleri_al()

            ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod)
            ast = ayristirici.ayristir()

            yorumlayici = Yorumlayici(dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod, izle=izle)
            yorumlayici.yorumla(ast)

    except PetekHatasi as yh:
        _hata_bas(yh.bicimlendir(renkli_mi()))
        _hata_ayikla_dokumu(yh)
        sys.exit(1)
    except KeyboardInterrupt:
        _hata_bas(f"\n{boya('[Durduruldu]', '1;33', renkli_mi())} Program kullanıcı tarafından iptal edildi.")
        sys.exit(130)
    except Exception as e:
        if os.environ.get("PETEK_HATA_AYIKLA"):
            raise
        _hata_bas(beklenmeyen_hatayi_cevir(e, dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod).bicimlendir(renkli_mi()))
        sys.exit(1)
    finally:
        betik_argumanlarini_ayarla(onceki_arg)


def _hata_ayikla_dokumu(hata):
    """PETEK_HATA_AYIKLA=1 iken Türkçe iletiye çevrilmiş hatanın altındaki Python istisnasının dökümünü
    stderr'e yazar (yerleşik ya da işlem içindeki iç hata da 'Anahtar bulunamadı ...' gibi sıradan bir
    çalışma hatası olarak görünür; döküm onun Python kaynağını gösterir)."""
    if not os.environ.get("PETEK_HATA_AYIKLA"):
        return
    gorulen = set()
    ic = hata
    while ic is not None and id(ic) not in gorulen:
        gorulen.add(id(ic))
        ic = ic.__cause__ or ic.__context__
        if ic is not None and not isinstance(ic, (PetekHatasi, DonusIadesi, KirKontrolu, DevamKontrolu)):
            import traceback
            sys.stdout.flush()
            print("\n[PETEK_HATA_AYIKLA] Bu hatanın altındaki Python istisnası:", file=sys.stderr)
            traceback.print_exception(type(ic), ic, ic.__traceback__, file=sys.stderr)
            return


def dosya_hizli_calistir(dosya_yolu, betik_argumanlari=None):
    """Verilen .bal dosyasını Python'a çevirir ve hızlı çalıştırır."""
    kaynak_kod = dosya_oku(dosya_yolu, betik_argumanlari or ())

    from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
    engellendi, cikti, cikis_kodu = sistem_kipi_calistirma_oncesi_denetle(kaynak_kod, dosya_adi=dosya_yolu, hizli=True,
                                                                         renkli=renkli_mi())
    if engellendi:
        if cikti:
            _hata_bas(cikti)
        sys.exit(cikis_kodu)

    from petek.yerlesik import betik_argumanlarini_ayarla
    onceki_arg = betik_argumanlarini_ayarla(betik_argumanlari)
    calisma.aridan_cikis = _hemen_bitir if _komut_satirinda else None
    try:
        cevir_ve_calistir(kaynak_kod, dosya_adi=dosya_yolu)
    except PetekHatasi as yh:
        _hata_bas(yh.bicimlendir(renkli_mi()))
        _hata_ayikla_dokumu(yh)
        sys.exit(1)
    except KeyboardInterrupt:
        _hata_bas(f"\n{boya('[Durduruldu]', '1;33', renkli_mi())} Program kullanıcı tarafından iptal edildi.")
        sys.exit(130)
    except Exception as e:
        if os.environ.get("PETEK_HATA_AYIKLA"):
            raise
        _hata_bas(f"{boya('[Kritik Sistem Hatası]', '1;31', renkli_mi())} {istisna_turkce(e)}")
        sys.exit(1)
    finally:
        betik_argumanlarini_ayarla(onceki_arg)


def dosya_python_yaz(dosya_yolu):
    """Verilen .bal dosyasının Python karşılığını standart çıktıya basar."""
    kaynak_kod = dosya_oku(dosya_yolu)
    try:
        if kip_belirle(kaynak_kod, dosya_adi=dosya_yolu)[0] == "sistem":
            print("Sistem kipindeki program Python'a çevrilemez; 'petek program.bal' ile çalıştır ya da "
                  "'petek derle program.bal' ile derle.", file=sys.stderr)
            sys.exit(1)
        py_kod, _ = cevir(kaynak_kod, dosya_adi=dosya_yolu)
        print(py_kod, end="")
    except PetekHatasi as yh:
        print(yh.bicimlendir(renkli_mi()), file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"{boya('[Çeviri Hatası]', '1;31', renkli_mi())} {istisna_turkce(e)}", file=sys.stderr)
        sys.exit(1)


TEST_KALIPLARI = (
    "test_*.bal",
    "testler_*.bal",
    "sinav_*.bal",
    "sınav_*.bal",
    "*_test.bal",
    "*_sinav.bal",
    "*_sınav.bal",
)
ATLANACAK_DIZINLER = {".git", "__pycache__", ".venv", "venv", "node_modules", "build", "dist"}


def ansi_temizle(metin: str) -> str:
    """ANSI renk ve kontrol kodlarını temizler."""
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", metin)


def cikti_duzenle(metin: str) -> str:
    """ANSI kodlarını temizler ve satır sonu boşluklarını kırpar."""
    temiz = ansi_temizle(metin)
    satirlar = [satir.rstrip() for satir in temiz.splitlines()]
    if not satirlar:
        return ""
    return "\n".join(satirlar) + "\n"


def test_dosyalarini_bul(hedefler):
    """
    Verilen dosya/dizin hedeflerine göre sınav dosyalarını bulur ve sıralı döndürür.
    Hedef verilmezse '.' dizinini tarar.
    Var olmayan bir hedef varsa (None, hata_mesaji) döndürür.
    """
    if not hedefler:
        hedefler = ["."]

    adaylar = []
    for hedef in hedefler:
        if not os.path.exists(hedef):
            return None, f"Test hedefi bulunamadı: '{hedef}'"

        if os.path.isfile(hedef):
            adaylar.append(os.path.normpath(hedef))
        elif os.path.isdir(hedef):
            for kok, dizinler, dosyalar in os.walk(hedef):
                dizinler[:] = sorted([d for d in dizinler if d not in ATLANACAK_DIZINLER])
                for dosya in sorted(dosyalar):
                    if not dosya.endswith(".bal"):
                        continue
                    tam_yol = os.path.join(kok, dosya)
                    kok_yol, _ = os.path.splitext(tam_yol)
                    beklenen_var = os.path.isfile(kok_yol + ".beklenen")
                    kalip_uyuyor = any(fnmatch.fnmatch(dosya, k) for k in TEST_KALIPLARI)
                    if kalip_uyuyor or beklenen_var or _ornek_blogu_var_mi(tam_yol):
                        adaylar.append(os.path.normpath(tam_yol))

    # Tekilleştir ve sıralı tut
    tekil = []
    gorulen = set()
    for yol in adaylar:
        if yol not in gorulen:
            gorulen.add(yol)
            tekil.append(yol)

    return tekil, None


_ORNEK_BLOGU_RE = re.compile(r"^(?:örnekler|ornekler)[ \t]*:?[ \t]*(?:#.*)?$", re.MULTILINE)


def _ornek_blogu_var_mi(yol):
    """Dosyada en dış düzeyde bir 'örnekler:' bloğu var mı? (dizin taramasında sınav dosyası sayılır)"""
    try:
        with open(yol, "r", encoding="utf-8", errors="replace") as f:
            return _ORNEK_BLOGU_RE.search(f.read()) is not None
    except OSError:
        return False


def _ornek_sinavlari(ast, yorumlayici, modul_globals):
    """'örnekler:' ifadelerini sınav olarak döndürür: (işlev adı, sıra, satır, sütun, çalıştır).
    çalıştır() -> (sol değer, sağ değer ya da _YOK, geçti mi); '==' ise iki yan ayrı hesaplanır (beklenen/bulunan)."""
    from petek.ayristirici import OrneklerDugumu, IkiTerimliIslemDugumu
    from petek.calisma import dogru_mu, islem, hata_metni
    sinavlar = []
    if modul_globals is not None:  # --hızlı: çevirici her ifadeyi thunk olarak kaydetti
        for islev_adi, sira, satir, sol_fn, sag_fn in getattr(modul_globals.get("_p"), "ornekler", []):
            def calistir(sol_fn=sol_fn, sag_fn=sag_fn):
                try:
                    if sag_fn is None:
                        deger = sol_fn()
                        return deger, _YOK, dogru_mu(deger)
                    sol = sol_fn()
                    sag = sag_fn()
                    return sol, sag, dogru_mu(islem(sol, "==", sag))
                except PetekHatasi:
                    raise
                except Exception as e:
                    raise PetekHatasi(hata_metni(e)) from None
            sinavlar.append((islev_adi, sira, satir, None, calistir))
        return sinavlar
    if ast is None or yorumlayici is None:
        return sinavlar
    for d in ast.deyimler:
        if not isinstance(d, OrneklerDugumu):
            continue
        for sira, e in enumerate(d.ifadeler, 1):
            def calistir(e=e):
                try:
                    if isinstance(e, IkiTerimliIslemDugumu) and e.islec == "==" and not e.zincirli:
                        sol = yorumlayici.yorumla(e.sol)
                        sag = yorumlayici.yorumla(e.sag)
                        return sol, sag, dogru_mu(yorumlayici._islem_uygula(sol, "==", sag, e))
                    deger = yorumlayici.yorumla(e)
                    return deger, _YOK, dogru_mu(deger)
                except PetekHatasi:
                    raise
                except Exception as e2:
                    raise PetekHatasi(istisna_turkce(e2)) from None
            sinavlar.append((d.islev_adi, sira, e.satir, e.sutun, calistir))
    return sinavlar


_YOK = object()


def _hizli_sinav(islev, ortam):
    """--hızlı'da sınav işlevi çevrilmiş programın dışından çağrılır: hatası burada Petek hatasına çevrilir (yorumlayıcıdaki
    gibi satırı ve ipucuyla). ortam: programın çalışma ortamı (_p)."""
    def calistir():
        try:
            return islev()
        except Exception as e:
            raise petek_hatasi_yap(e, ortam) from None
    return calistir


def _hata_kaydi(hata, dosya_yolu):
    """Sınav sonucunda bir hatanın makine okunur kaydı (editör Test Gezgini için)."""
    if isinstance(hata, PetekHatasi):
        dosya = hata.dosya_adi if hata.dosya_adi and hata.dosya_adi != "<kod>" else dosya_yolu
        return {
            "ileti": hata.mesaj,
            "ipucu": hata.ipucu or None,
            "dosya": os.path.abspath(dosya) if os.path.exists(dosya) else dosya,
            "satir": hata.satir or None,
            "sutun": hata.sutun or None,
            "metin": ansi_temizle(hata.bicimlendir()),
        }
    return {"ileti": str(hata), "ipucu": None, "dosya": os.path.abspath(dosya_yolu),
            "satir": None, "sutun": None, "metin": str(hata)}


def testleri_calistir(hedefler, hizli=False, json_cikti=False):
    """
    Sınav/test dosyalarını bulur, sırayla çalıştırır ve sonuçları raporlar.
    Başarı durumunda 0, başarısızlık durumunda 1 döndürür.
    Hedef 'dosya.bal::test_ad' biçiminde verilirse o dosyada yalnız adı verilen sınav işlevleri çalışır.
    json_cikti: insan için çıktı yerine sonuçlar tek satır JSON olarak yazılır (editör Test Gezgini).
    """
    if json_cikti:
        kayit = {"surum": 1, "dosyalar": [], "hata": None}
        with contextlib.redirect_stdout(io.StringIO()):
            kod = _testleri_calistir(hedefler, hizli, kayit)
        print(json.dumps(kayit, ensure_ascii=False))
        return kod
    return _testleri_calistir(hedefler, hizli, None)


def _testleri_calistir(hedefler, hizli, kayit):
    islev_suzgeci = {}   # normpath(dosya) -> {işlev adları}; dosya ayrıca bütün olarak verildiyse süzgeç yok
    tam_dosyalar = set()
    duz_hedefler = []
    for hedef in (hedefler or []):
        dosya_kismi, ayrac, islev_kismi = hedef.rpartition("::")
        if ayrac and islev_kismi and os.path.isfile(dosya_kismi):
            islev_suzgeci.setdefault(os.path.normpath(dosya_kismi), set()).add(islev_kismi)
            duz_hedefler.append(dosya_kismi)
        else:
            if os.path.isfile(hedef):
                tam_dosyalar.add(os.path.normpath(hedef))
            duz_hedefler.append(hedef)

    dosyalar, hata = test_dosyalarini_bul(duz_hedefler if hedefler else hedefler)
    if hata:
        if kayit is not None:
            kayit["hata"] = hata
        print(f"{boya('[Hata]', '1;31', renkli_mi())} {hata}", file=sys.stderr)
        return 1

    if not dosyalar:
        print(f"{boya('[Bilgi]', '1;33', renkli_mi(sys.stdout))} Hiçbir sınav/test dosyası bulunamadı.")
        return 1

    from petek.cevirici import guvensiz_ad_orijinal
    from petek.yorumlayici import KullaniciIslevi

    toplam_gecen = 0
    toplam_kalan = 0

    print(f"🐝 {boya('[Petek Sınav Çalıştırıcısı]', '1', renkli_mi(sys.stdout))}" + (" (Hızlı Mod)" if hizli else ""))

    for dosya_yolu in dosyalar:
        suzgec = None if dosya_yolu in tam_dosyalar else islev_suzgeci.get(dosya_yolu)
        dosya_kaydi = {"dosya": os.path.abspath(dosya_yolu), "durum": "gecti", "hata": None, "beklenen": None,
                       "cikti": "", "sure_ms": 0.0, "sinavlar": []}
        if kayit is not None:
            kayit["dosyalar"].append(dosya_kaydi)
        dosya_baslangic = time.perf_counter()
        try:
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                kaynak_kod = f.read()
        except Exception as e:
            toplam_kalan += 1
            dosya_kaydi["durum"] = "kaldi"
            ileti = dosya_hatasi_satiri("dosyası okunamadı", dosya_yolu, e)
            dosya_kaydi["hata"] = _hata_kaydi(Exception(ileti.split("\n", 1)[0]), dosya_yolu)
            print(f"{boya(f'  ✗ {dosya_yolu}', '1;31', renkli_mi(sys.stdout))}")
            print(f"    {ileti}")
            continue

        from petek.denetle import sistem_kipi_calistirma_oncesi_denetle
        # Sistem kipi çeviricide (--hızlı) henüz yok; sınavlarda sistem kipi dosyası yorumlayıcıyla çalışır.
        engellendi, cikti, cikis_kodu, s_ast = sistem_kipi_calistirma_oncesi_denetle(
            kaynak_kod, dosya_adi=dosya_yolu, hizli=False, ast_ver=True, renkli=renkli_mi(sys.stdout)
        )
        if engellendi:
            toplam_kalan += 1
            dosya_kaydi["durum"] = "kaldi"
            dosya_kaydi["hata"] = _hata_kaydi(Exception(ansi_temizle(cikti or "Sistem kipi denetimi geçmedi.")), dosya_yolu)
            print(f"{boya(f'  ✗ {dosya_yolu}', '1;31', renkli_mi(sys.stdout))}")
            if cikti:
                print(f"    {cikti}")
            continue

        stdout_buf = io.StringIO()
        ust_duzey_hata = None
        ust_duzey_istisna = None
        yorumlayici_nesnesi = None
        modul_globals = None
        ast = None

        if hizli and s_ast is None:
            try:
                with contextlib.redirect_stdout(stdout_buf):
                    modul_globals = cevir_ve_calistir(kaynak_kod, dosya_adi=dosya_yolu, ortam_dondur=True)
            except PetekHatasi as ph:
                ust_duzey_hata = ph.bicimlendir(renkli_mi(sys.stdout))
                ust_duzey_istisna = ph
            except Exception as e:
                ust_duzey_hata = f"Çalışma Zamanı Hatası: {istisna_turkce(e)}"
                ust_duzey_istisna = Exception(ust_duzey_hata)
        else:
            try:
                if s_ast is not None:
                    from petek.yorumlayici import SistemYorumlayici
                    yorumlayici_nesnesi = SistemYorumlayici(dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod)
                    with contextlib.redirect_stdout(stdout_buf):
                        yorumlayici_nesnesi.yorumla(s_ast)
                else:
                    cozumleyici = SozcukCozumleyici(kaynak_kod, dosya_adi=dosya_yolu)
                    kaynak_kod = cozumleyici.kaynak_kod
                    belirtecler = cozumleyici.belirtecleri_al()
                    ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod)
                    ast = ayristirici.ayristir()
                    yorumlayici_nesnesi = Yorumlayici(dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod)
                    with contextlib.redirect_stdout(stdout_buf):
                        yorumlayici_nesnesi.yorumla(ast)
            except PetekHatasi as ph:
                ust_duzey_hata = ph.bicimlendir(renkli_mi(sys.stdout))
                ust_duzey_istisna = ph
            except Exception as e:
                ust_duzey_hata = f"Çalışma Zamanı Hatası: {istisna_turkce(e)}"
                ust_duzey_istisna = Exception(ust_duzey_hata)

        # .beklenen kontrolü
        beklenen_hatasi = None
        kok_yol, _ = os.path.splitext(dosya_yolu)
        beklenen_dosyasi = kok_yol + ".beklenen"
        if os.path.isfile(beklenen_dosyasi):
            try:
                with open(beklenen_dosyasi, "r", encoding="utf-8") as f:
                    beklenen_metin = f.read()
                alinan_metin = stdout_buf.getvalue()
                beklenen_duzenli = cikti_duzenle(beklenen_metin)
                alinan_duzenli = cikti_duzenle(alinan_metin)
                if beklenen_duzenli != alinan_duzenli:
                    diff = "".join(difflib.unified_diff(
                        beklenen_duzenli.splitlines(keepends=True),
                        alinan_duzenli.splitlines(keepends=True),
                        fromfile=f"{beklenen_dosyasi} (beklenen)",
                        tofile=f"{dosya_yolu} (alınan çıktı)"
                    ))
                    beklenen_hatasi = f"Çıktı beklenen dosya ile uyuşmuyor:\n{diff}"
                    dosya_kaydi["beklenen"] = {"beklenen": beklenen_duzenli, "alinan": alinan_duzenli,
                                               "beklenen_dosyasi": os.path.abspath(beklenen_dosyasi)}
            except Exception as e:
                beklenen_hatasi = f"Beklenen dosyası karşılaştırılamadı: {ilk_harf_kucuk(istisna_turkce(e))}"

        dosya_kaydi["cikti"] = ansi_temizle(stdout_buf.getvalue())
        if ust_duzey_hata or beklenen_hatasi:
            toplam_kalan += 1
            dosya_kaydi["durum"] = "kaldi"
            if ust_duzey_istisna is not None:
                dosya_kaydi["hata"] = _hata_kaydi(ust_duzey_istisna, dosya_yolu)
            elif beklenen_hatasi and dosya_kaydi["beklenen"] is None:
                dosya_kaydi["hata"] = _hata_kaydi(Exception(beklenen_hatasi), dosya_yolu)
            dosya_kaydi["sure_ms"] = round((time.perf_counter() - dosya_baslangic) * 1000, 2)
            print(f"{boya(f'  ✗ {dosya_yolu}', '1;31', renkli_mi(sys.stdout))}")
            if ust_duzey_hata:
                for line in ust_duzey_hata.splitlines():
                    print(f"    {line}")
            if beklenen_hatasi:
                for line in beklenen_hatasi.splitlines():
                    print(f"    {line}")
            continue

        # Test işlevlerini bul
        test_islevleri = []
        if hizli and modul_globals:
            for ad, val in list(modul_globals.items()):
                if callable(val) and getattr(val, "_petek_islev", False):
                    orig = guvensiz_ad_orijinal(ad)
                    if orig.startswith("test_") or orig.startswith("sına_") or orig.startswith("sina_"):
                        test_islevleri.append((orig, _hizli_sinav(val, modul_globals["_p"])))
        elif yorumlayici_nesnesi:
            # Parametre isteyen sınav işlevinin hatası (çağıran satır yok) tanım satırını gösterir
            tanim_satirlari = {getattr(d, "ad", None): d.satir for d in (s_ast or ast).deyimler}
            for ad, val in list(yorumlayici_nesnesi._ana_ortam.degerler.items()):
                if isinstance(val, KullaniciIslevi):
                    islev_adi = getattr(val, "ad", ad)
                    if islev_adi.startswith("test_") or islev_adi.startswith("sına_") or islev_adi.startswith("sina_"):
                        test_islevleri.append((islev_adi, functools.partial(val, satir=tanim_satirlari.get(ad, 0))))

        ornekler = _ornek_sinavlari(ast, yorumlayici_nesnesi, modul_globals if hizli else None)
        bulunamayanlar = []
        if suzgec is not None:
            bulunan_adlar = {ad for ad, _ in test_islevleri} | {o[0] for o in ornekler} | {f"{o[0]} örneği {o[1]}" for o in ornekler}
            bulunamayanlar = sorted(suzgec - bulunan_adlar)
            test_islevleri = [(ad, fn) for ad, fn in test_islevleri if ad in suzgec]
            ornekler = [o for o in ornekler if o[0] in suzgec or f"{o[0]} örneği {o[1]}" in suzgec]

        if ornekler:
            from petek.calisma import deger_temsil
            from petek.hata import CalismaZamaniHatasi
            satirlar = kaynak_kod.splitlines()
            for islev_adi, sira, satir, sutun, calistir in ornekler:
                ad = f"{islev_adi} örneği {sira}"
                fn_buf = io.StringIO()
                sinav_kaydi = {"ad": ad, "durum": "gecti", "hata": None, "cikti": "", "sure_ms": 0.0}
                dosya_kaydi["sinavlar"].append(sinav_kaydi)
                sinav_baslangic = time.perf_counter()
                kaynak_satiri = satirlar[satir - 1].strip() if satir and 0 < satir <= len(satirlar) else ""
                ileti = None
                try:
                    with contextlib.redirect_stdout(fn_buf):
                        sol, sag, gecti = calistir()
                    if not gecti:
                        if sag is _YOK:
                            ileti = f"Örnek sağlanmadı: sonuç {deger_temsil(sol)}."
                        else:
                            ileti = f"Örnek sağlanmadı: beklenen {deger_temsil(sag)}, bulunan {deger_temsil(sol)}."
                except PetekHatasi as ph:
                    ileti = ph.mesaj
                if ileti is None:
                    toplam_gecen += 1
                    print(f"{boya(f'  ✓ {dosya_yolu}::{ad}', '1;32', renkli_mi(sys.stdout))}")
                else:
                    toplam_kalan += 1
                    sinav_kaydi["durum"] = "kaldi"
                    hata_nesnesi = CalismaZamaniHatasi(ileti, satir=satir, sutun=sutun, dosya_adi=dosya_yolu, kaynak_kod=kaynak_kod)
                    sinav_kaydi["hata"] = _hata_kaydi(hata_nesnesi, dosya_yolu)
                    print(f"{boya(f'  ✗ {dosya_yolu}::{ad}', '1;31', renkli_mi(sys.stdout))}")
                    print(f"    Satır {satir}: {kaynak_satiri}")
                    print(f"    {ileti}")
                sinav_kaydi["cikti"] = ansi_temizle(fn_buf.getvalue())
                sinav_kaydi["sure_ms"] = round((time.perf_counter() - sinav_baslangic) * 1000, 2)

        if not test_islevleri and not ornekler and suzgec is None:
            # İşlev yoksa dosyanın kendisi 1 testtir ve geçti
            toplam_gecen += 1
            print(f"{boya(f'  ✓ {dosya_yolu}', '1;32', renkli_mi(sys.stdout))}")
        else:
            # Her test işlevini bağımsız çalıştır
            for islev_adi, islev_nesnesi in test_islevleri:
                fn_buf = io.StringIO()
                sinav_kaydi = {"ad": islev_adi, "durum": "gecti", "hata": None, "cikti": "", "sure_ms": 0.0}
                dosya_kaydi["sinavlar"].append(sinav_kaydi)
                sinav_baslangic = time.perf_counter()
                try:
                    with contextlib.redirect_stdout(fn_buf):
                        islev_nesnesi()
                    toplam_gecen += 1
                    print(f"{boya(f'  ✓ {dosya_yolu}::{islev_adi}', '1;32', renkli_mi(sys.stdout))}")
                except PetekHatasi as ph:
                    toplam_kalan += 1
                    print(f"{boya(f'  ✗ {dosya_yolu}::{islev_adi}', '1;31', renkli_mi(sys.stdout))}")
                    if not ph.dosya_adi or ph.dosya_adi == "<kod>":
                        ph.dosya_adi = dosya_yolu
                    if not ph.kaynak_kod:
                        ph.kaynak_kod = kaynak_kod
                    sinav_kaydi["durum"] = "kaldi"
                    sinav_kaydi["hata"] = _hata_kaydi(ph, dosya_yolu)
                    for line in ph.bicimlendir(renkli_mi(sys.stdout)).splitlines():
                        print(f"    {line}")
                except Exception as e:
                    toplam_kalan += 1
                    sinav_kaydi["durum"] = "kaldi"
                    sinav_kaydi["hata"] = _hata_kaydi(Exception(f"Beklenmeyen Hata: {istisna_turkce(e)}"), dosya_yolu)
                    print(f"{boya(f'  ✗ {dosya_yolu}::{islev_adi}', '1;31', renkli_mi(sys.stdout))}")
                    print(f"    Beklenmeyen Hata: {istisna_turkce(e)}")
                sinav_kaydi["cikti"] = ansi_temizle(fn_buf.getvalue())
                sinav_kaydi["sure_ms"] = round((time.perf_counter() - sinav_baslangic) * 1000, 2)
            for islev_adi in bulunamayanlar:
                toplam_kalan += 1
                ileti = f"'{islev_adi}' sınav işlevi bulunamadı."
                dosya_kaydi["sinavlar"].append({"ad": islev_adi, "durum": "kaldi", "cikti": "", "sure_ms": 0.0,
                                                "hata": _hata_kaydi(Exception(ileti), dosya_yolu)})
                print(f"{boya(f'  ✗ {dosya_yolu}::{islev_adi}', '1;31', renkli_mi(sys.stdout))}")
                print(f"    {ileti}")
        if any(s["durum"] != "gecti" for s in dosya_kaydi["sinavlar"]):
            dosya_kaydi["durum"] = "kaldi"
        dosya_kaydi["sure_ms"] = round((time.perf_counter() - dosya_baslangic) * 1000, 2)

    toplam_sinav = toplam_gecen + toplam_kalan
    if kayit is not None:
        kayit["gecen"], kayit["kalan"] = toplam_gecen, toplam_kalan
    print()
    print("=" * 60)
    if toplam_kalan == 0 and toplam_gecen > 0:
        print(f"{boya(f'✓ Sınav Sonucu: {toplam_gecen} geçti, {toplam_kalan} kaldı (Toplam: {toplam_sinav})', '1;32', renkli_mi(sys.stdout))}")
        print("=" * 60)
        return 0
    else:
        print(f"{boya(f'✗ Sınav Sonucu: {toplam_gecen} geçti, {toplam_kalan} kaldı (Toplam: {toplam_sinav})', '1;31', renkli_mi(sys.stdout))}")
        print("=" * 60)
        return 1


def _arguman_ayristirici_olustur():
    parser = TurkceArgumentParser(
        prog="petek",
        description="Petek Programlama Dili - Ana Komut Satırı Arayüzü (CLI)",
        add_help=False,
        allow_abbrev=False,  # kısaltma, programa verilmek istenen seçeneği Petek komutuna çevirirdi ('--te' -> '--test')
    )
    parser.add_argument("-h", "--help", "--yardım", "--yardim", action="store_true", dest="help")
    parser.add_argument("-v", "--version", "--sürüm", "--surum", action="store_true", dest="version")
    parser.add_argument("--hızlı", "--hizli", action="store_true", dest="hizli")
    parser.add_argument("--izle", action="store_true", dest="izle")
    parser.add_argument("--python", action="store_true", dest="python")
    parser.add_argument("--web", action="store_true", dest="web")
    parser.add_argument("--html", action="store_true", dest="html")
    parser.add_argument("--ogretici", "--öğretici", "--tutorial", action="store_true", dest="ogretici")
    parser.add_argument("--lsp", action="store_true", dest="lsp")
    parser.add_argument("--test", "--sınav", "--sinav", action="store_true", dest="test")
    parser.add_argument("--json", action="store_true", dest="json")
    parser.add_argument("--denetle", action="store_true", dest="denetle")
    parser.add_argument("--derle", action="store_true", dest="derle")
    parser.add_argument("-o", "--çıktı", "--cikti", dest="cikti", default=None)
    parser.add_argument("--hedef", dest="hedef", choices=("c", "asm"), default=None)
    parser.add_argument("--asm", action="store_true", dest="hedef_asm")
    parser.add_argument("--yalnızca-asm", "--yalnizca-asm", action="store_true", dest="yalnizca_asm")
    parser.add_argument("--c", action="store_true", dest="yalnizca_c")
    parser.add_argument("--sozlesmesiz", "--sözleşmesiz", action="store_true", dest="sozlesmesiz")
    parser.add_argument("--hızlı-gerçek", "--hizli-gercek", action="store_true", dest="hizli_gercek")
    parser.add_argument("kalan", nargs="*")
    return parser


# İlk sözcük olarak yazılan alt komutlar
_ALT_KOMUTLAR = {
    "defter": "defter", "web": "web", "oyun_alani": "web", "oyun_alanı": "web", "ogretici": "ogretici", "öğretici": "ogretici",
    "tutorial": "ogretici", "html-ogretici": "ogretici", "ogretici-html": "ogretici", "html": "html", "disa_aktar": "html", "lsp": "lsp",
    "denetle": "denetle", "derle": "derle", "test": "test", "sınav": "test", "sinav": "test", "python": "python",
}

# Yalnız belli komutlarda anlamı olan seçenekler (args alanı, yazılışı, komutlar; "" = program çalıştırma)
_SECENEK_KOMUTLARI = (
    ("hizli", "--hızlı", ("", "test")),
    ("izle", "--izle", ("",)),
    ("json", "--json", ("test", "defter")),
    ("html", "--html", ("html", "ogretici", "defter")),
    ("cikti", "-o", ("derle", "defter")),
    ("hedef", "--hedef", ("derle",)),
    ("hedef_asm", "--asm", ("derle",)),
    ("yalnizca_asm", "--yalnızca-asm", ("derle",)),
    ("yalnizca_c", "--c", ("derle",)),
    ("sozlesmesiz", "--sözleşmesiz", ("derle",)),
    ("hizli_gercek", "--hızlı-gerçek", ("derle",)),
)

# Tek başına bir komut olan bayraklar, _ana'daki öncelik sırasıyla
_KOMUT_BAYRAKLARI = ("web", "ogretici", "html", "lsp", "denetle", "derle", "test", "python")

# Komutun en çok aldığı konumsal argüman ('derle dosya.bal'); burada olmayan komut sınırsızdır ya da kendisi denetler
_EN_COK_ARGUMAN = {"web": 1, "ogretici": 1, "html": 1, "lsp": 0, "derle": 1, "python": 1}


def _komut_adi(args):
    """Komut satırının alt komutu ('derle', 'test' …); program çalıştırılıyorsa ''. İlk sözcük bayraktan önce gelir."""
    kalan = args.kalan
    ilk = kalan[0] if kalan else ""
    if ilk.endswith(".defter") or (_ALT_KOMUTLAR.get(ilk) == "html" and len(kalan) > 1 and kalan[1].endswith(".defter")):
        return "defter"
    if ilk in _ALT_KOMUTLAR:
        return _ALT_KOMUTLAR[ilk]
    return next((ad for ad in _KOMUT_BAYRAKLARI if getattr(args, ad)), "")


def _komut_satiri_hatasi(ileti, *ipuclari):
    """Komut satırı hatasını ve düzeltme ipuçlarını yazar; kullanım hatasının çıkış kodunu (2) döndürür."""
    print(f"{boya('[Hata]', '1;31', renkli_mi())} {ileti}", file=sys.stderr)
    for ipucu in ipuclari:
        if ipucu:
            print(f"  {boya('🍯 Petek İpucu:', '1;32', renkli_mi())} {ipucu}", file=sys.stderr)
    print("Yardım için: python3 ana.py --help", file=sys.stderr)
    return 2


def _kabukta_yazimi(arguman):
    """Argümanın kabukta yazılacak hâli: boşluk ya da özel karakter varsa tırnaklı."""
    return arguman if re.fullmatch(r"[\w@%+=:,./~-]+", arguman) else shlex.quote(arguman)


def _programa_secenek_ipucu(argv):
    """Seçenek '.bal' dosyasından sonra yazıldıysa programa vermenin yolu: 'petek p.bal -- --x' (yoksa None)."""
    yer = next((i for i, a in enumerate(argv) if a.endswith(".bal")), None)
    if yer is None:
        return None
    petekin = [a for a in argv if a in ("--hızlı", "--hizli", "--izle")]
    programin = [a for a in argv[yer + 1:] if a not in petekin and a != "--"]
    if not any(a.startswith("-") for a in programin):
        return None
    return "Programa seçenek vermek için araya '--' koy: " + " ".join(
        ["petek", *petekin, _kabukta_yazimi(argv[yer]), "--", *map(_kabukta_yazimi, programin)])


def _komut_satirini_dogrula(parser, args, taninmayan, argv):
    """Tanınmayan seçeneği, komutla ilgisi olmayan seçeneği ve fazla argümanı sessizce yok saymaz: ileti yazıp 2 döndürür;
    komut satırı düzgünse None."""
    komut, kalan = _komut_adi(args), args.kalan
    program_ipucu = _programa_secenek_ipucu(argv) if kalan and kalan[0].endswith(".bal") else None
    taninmayan = [a for a in taninmayan if a.startswith("-")] or taninmayan
    if taninmayan:
        adlar = {s.lstrip("-"): s for e in parser._actions for s in e.option_strings if s.startswith("--")}
        yakin = en_yakin_aday(taninmayan[0].split("=", 1)[0].lstrip("-"), list(adlar))
        return _komut_satiri_hatasi(argparse_iletisi_turkce("unrecognized arguments: " + " ".join(taninmayan)),
                                    f"Bunu mu demek istedin: '{adlar[yakin]}'?" if yakin else None, program_ipucu)
    if args.help or args.version or (kalan and kalan[0] in ("yardım", "yardim")):
        return None
    baska = next((ad for ad in _KOMUT_BAYRAKLARI if ad not in (komut, "html") and getattr(args, ad)), None)
    if baska:
        return _komut_satiri_hatasi(f"'petek {komut}' ile '--{baska}' birlikte kullanılamaz; tek komut yaz.", program_ipucu)
    for alan, yazilis, komutlar in _SECENEK_KOMUTLARI:
        if getattr(args, alan) and komut not in komutlar:
            nerede = f"'petek {komut}' ile" if komut else "program çalıştırırken"
            yerler = [f"'petek {k}'" if k else "program çalıştırma" for k in komutlar]
            yerler = " ve ".join([", ".join(yerler[:-1])] * (len(yerler) > 1) + yerler[-1:])
            return _komut_satiri_hatasi(f"'{yazilis}' seçeneği {nerede} kullanılmaz; {yerler} içindir.", program_ipucu)
    en_cok = _EN_COK_ARGUMAN.get(komut)
    if en_cok is not None:
        arguman = kalan[1:] if kalan and kalan[0] in _ALT_KOMUTLAR else kalan
        if komut == "ogretici" and arguman[:1] == ["html"]:
            arguman = arguman[1:]
        if len(arguman) > en_cok:
            return _komut_satiri_hatasi(f"Fazla argüman: {' '.join(map(_kabukta_yazimi, arguman[en_cok:]))} "
                                        f"('petek {komut}' {'tek argüman alır' if en_cok else 'argüman almaz'}).")
    return None


def _html_hedefi_engeli(hedef, komut, argv):
    """HTML üreten komut başka bir dosyanın (çoğu zaman programın kendisinin) üzerine yazmaz: ileti yazıp 1 döndürür, uygunsa None."""
    engel = uzerine_yazma_engeli(hedef, "html")
    if engel is None:
        return None
    _hata_bas(f"{boya('[Hata]', '1;31', renkli_mi())} {engel}")
    for ipucu in (f"'petek {komut}' bir HTML dosyası üretir; hedefin adını .html uzantısıyla ver: petek {komut} sayfa.html",
                  _programa_secenek_ipucu(argv)):
        if ipucu:
            _hata_bas(f"  {boya('🍯 Petek İpucu:', '1;32', renkli_mi())} {ipucu}")
    return 1


def _port_coz(metin):
    """Komut satırındaki bağlantı noktası (1-65535); geçersizse Türkçe hata basıp None döndürür."""
    if metin.isascii() and metin.isdigit() and 1 <= int(metin) <= 65535:
        return int(metin)
    print(f"{boya('[Hata]', '1;31', renkli_mi())} Geçersiz port numarası: '{metin}' (1 ile 65535 arasında bir tam sayı olmalı).", file=sys.stderr)
    return None


def _stdout_kapandi():
    """Çıktı borusu kapandı (ör. 'petek program.bal | head'): Python'un kapanışta bastığı İngilizce
    'Exception ignored ... BrokenPipeError' uyarısını önlemek için stdout'u /dev/null'a yönlendir."""
    try:
        bos = os.open(os.devnull, os.O_WRONLY)
        os.dup2(bos, sys.stdout.fileno())
    except (OSError, ValueError, AttributeError):
        pass


_komut_satirinda = False  # Petek kendi sürecinde mi çalışıyor (sınamalar main([...]) ile aynı süreçte çağırır)
_uc_birim = None  # uç birimin baştaki ayarları


def _hemen_bitir(kod):
    """Süreci hemen bitirir: uçan arılar beklenmez. Python'un olağan kapanışı, o sırada yazan bir arı çıktının kilidini
    tutuyorsa İngilizce 'Fatal Python error' iletisiyle çöker."""
    for akis in (sys.stdout, sys.stderr):
        try:
            akis.flush()
        except (OSError, ValueError, AttributeError):
            pass
    if _uc_birim is not None:  # 'oku' satır düzenleyicisi beklerken uç birim yankısız kalmasın
        try:
            if termios.tcgetattr(0) != _uc_birim:
                termios.tcsetattr(0, termios.TCSANOW, _uc_birim)
        except (OSError, termios.error):
            pass
    if not isinstance(kod, int):
        kod = 0 if kod is None else 1
    os._exit(kod & 0xFF if -(2 ** 63) <= kod < 2 ** 63 else 0xFF)


def main(argv=None):
    """Komut satırı giriş noktası. Program biterken hâlâ uçan arılar varsa süreç hemen biter."""
    global _komut_satirinda, _uc_birim
    if argv is not None:
        return _iletili_ana(argv)
    _komut_satirinda = True
    if termios is not None:
        try:
            _uc_birim = termios.tcgetattr(0)
        except (OSError, termios.error):
            pass
    try:
        kod = _iletili_ana(None)
    except SystemExit as e:
        if not calisma.ari_uciyor_mu():
            raise
        kod = e.code
    if calisma.ari_uciyor_mu():
        _hemen_bitir(kod)
    return kod


def _iletili_ana(argv):
    """Beklenmeyen durumlar da (Ctrl+C, kapanan boru, iç hata) Türkçe iletilir."""
    try:
        kod = _ana(argv)
        sys.stdout.flush()
        return kod
    except BrokenPipeError:
        _stdout_kapandi()
        return 1
    except SystemExit:
        try:
            sys.stdout.flush()
        except BrokenPipeError:
            _stdout_kapandi()
        raise
    except KeyboardInterrupt:
        try:
            print(f"\n{boya('[Durduruldu]', '1;33', renkli_mi())} İşlem kullanıcı tarafından iptal edildi.", file=sys.stderr)
        except Exception:
            pass
        return 130
    except OSError as e:  # ortam sorunu (izin, dosya, bağlantı noktası...): iç hata değil
        if os.environ.get("PETEK_HATA_AYIKLA"):
            raise
        print(f"{boya('[Hata]', '1;31', renkli_mi())} {istisna_turkce(e)}", file=sys.stderr)
        return 1
    except Exception as e:
        if os.environ.get("PETEK_HATA_AYIKLA"):
            raise
        print(f"{boya('[Petek İç Hatası]', '1;31', renkli_mi())} {istisna_turkce(e)}", file=sys.stderr)
        print("  Bu bir Petek hatası olabilir; ayrıntı için PETEK_HATA_AYIKLA=1 ile yeniden çalıştır.", file=sys.stderr)
        return 1


def _ana(argv=None):
    if argv is None:
        argv = sys.argv[1:]

    # Hiçbir argüman verilmediğinde REPL (kabuk) başlat
    if not argv:
        kabuk_baslat()
        return 0

    parser = _arguman_ayristirici_olustur()
    args, taninmayan = parser.parse_known_intermixed_args(argv)
    kullanim_hatasi = _komut_satirini_dogrula(parser, args, taninmayan, argv)
    if kullanim_hatasi is not None:
        return kullanim_hatasi

    # 1. Yardım (-h, --help, yardım, yardim)
    if args.help or (args.kalan and args.kalan[0] in ("yardım", "yardim")):
        print(YARDIM_METNI.strip())
        return 0

    # 2. Sürüm (-v, --version, --sürüm, --surum)
    if args.version:
        print(f"Petek {__version__}")
        return 0

    # 2b. Petek defteri (.defter): 'defter <dosya.defter> [--html [-o sayfa.html]]', 'defter --json' (editör arayüzü).
    #     'petek ders.defter' ve 'petek html ders.defter' de buraya gelir (oyun alanı HTML'i defterin üzerine yazılmasın).
    kalan = list(args.kalan)
    if len(kalan) > 1 and kalan[0] in ("html", "disa_aktar") and kalan[1].endswith(".defter"):
        kalan.pop(0)
        args.html = True
    if kalan and (kalan[0] == "defter" or kalan[0].endswith(".defter")):
        if kalan[0] == "defter":
            kalan.pop(0)
        from petek.defter import defter_cli
        return defter_cli(kalan, html_kipi=args.html, cikti=args.cikti, json_kipi=args.json)

    # 3. Web sunucusu ('web', '--web', 'oyun_alani', 'oyun_alanı' [port])
    if args.web or (args.kalan and args.kalan[0] in ("web", "oyun_alani", "oyun_alanı")):
        from petek.web import sunucu_baslat
        kalan = list(args.kalan)
        if kalan and kalan[0] in ("web", "oyun_alani", "oyun_alanı"):
            kalan.pop(0)
        port = 8080
        if kalan:
            port = _port_coz(kalan[0])
            if port is None:
                sys.exit(1)
        sunucu_baslat(port=port)
        return 0

    # 4. Etkileşimli Öğretici ('ogretici', 'öğretici', 'tutorial', '--ogretici', '--öğretici', '--tutorial')
    is_ogretici = args.ogretici or (args.kalan and args.kalan[0] in ("ogretici", "öğretici", "tutorial"))
    if is_ogretici:
        kalan = list(args.kalan)
        if kalan and kalan[0] in ("ogretici", "öğretici", "tutorial"):
            kalan.pop(0)

        # Bağımsız HTML öğretici üretimi: 'ogretici --html [hedef]'
        if args.html or (kalan and kalan[0] in ("html", "--html")):
            if kalan and kalan[0] in ("html", "--html"):
                kalan.pop(0)
            hedef = kalan[0] if kalan else "docs/ogretici.html"
            engel = _html_hedefi_engeli(hedef, "ogretici --html", argv)
            if engel is not None:
                return engel
            from petek.ogretici import statik_ogretici_olustur
            yol = statik_ogretici_olustur(hedef)
            print(f"🐝 [Petek Öğretici] Bağımsız HTML öğretici oluşturuldu: {yol}")
            return 0

        port = 8080
        if kalan:
            port = _port_coz(kalan[0])
            if port is None:
                sys.exit(1)
        from petek.web import sunucu_baslat
        sunucu_baslat(port=port, baslangic_yolu="/ogretici")
        return 0

    # 5. Bağımsız HTML Öğretici Alt Komutu ('html-ogretici', 'ogretici-html' [hedef])
    if args.kalan and args.kalan[0] in ("html-ogretici", "ogretici-html"):
        kalan = list(args.kalan)
        kalan.pop(0)
        hedef = kalan[0] if kalan else "docs/ogretici.html"
        engel = _html_hedefi_engeli(hedef, "ogretici --html", argv)
        if engel is not None:
            return engel
        from petek.ogretici import statik_ogretici_olustur
        yol = statik_ogretici_olustur(hedef)
        print(f"🐝 [Petek Öğretici] Bağımsız HTML öğretici oluşturuldu: {yol}")
        return 0

    # 6. Bağımsız HTML oyun alanı üretimi ('html', '--html', 'disa_aktar' [hedef])
    if args.html or (args.kalan and args.kalan[0] in ("html", "disa_aktar")):
        from petek.web import statik_oyun_alani_olustur
        kalan = list(args.kalan)
        if kalan and kalan[0] in ("html", "disa_aktar"):
            kalan.pop(0)
        hedef = kalan[0] if kalan else "petek_oyun_alani.html"
        engel = _html_hedefi_engeli(hedef, "html", argv)
        if engel is not None:
            return engel
        yol = statik_oyun_alani_olustur(hedef)
        print(f"🐝 [Petek Web Oyun Alanı] Bağımsız HTML oluşturuldu: {yol}")
        return 0

    # 7. Dil Sunucusu ('lsp', '--lsp')
    if args.lsp or (args.kalan and args.kalan[0] == "lsp"):
        from petek.lsp import lsp_baslat
        return lsp_baslat()

    # 8. Statik Tür ve Anlam Denetleyicisi ('denetle', '--denetle')
    is_denetle = args.denetle or (args.kalan and args.kalan[0] in ("denetle",))
    if is_denetle:
        hedefler = list(args.kalan)
        if hedefler and hedefler[0] in ("denetle",):
            hedefler.pop(0)
        from petek.denetle import denetle_cli
        return denetle_cli(hedefler)

    # 9. C11 veya doğrudan x86-64 Assembly'ye derleme ('derle', '--derle')
    is_derle = args.derle or (args.kalan and args.kalan[0] in ("derle",))
    if is_derle:
        kalan = list(args.kalan)
        if kalan and kalan[0] in ("derle",):
            kalan.pop(0)
        if not kalan:
            print("Kullanım: petek derle <dosya.bal> [-o <çıktı>] [--hedef=c|asm] [--asm] [--c] [--yalnızca-asm] [--sözleşmesiz]", file=sys.stderr)
            return 1
        dosya_yolu = kalan[0]
        if not os.path.exists(dosya_yolu):
            _dosya_yok(dosya_yolu)
        try:
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                icerik = f.read()
        except Exception:
            icerik = ""
        try:
            kip, _ = kip_belirle(icerik, dosya_adi=dosya_yolu)
        except PetekHatasi as ph:  # ör. geçersiz '# kip: ...' bildirimi
            if ph.dosya_adi in (None, "", "<kod>"):
                ph.dosya_adi = dosya_yolu
            if not ph.kaynak_kod:
                ph.kaynak_kod = icerik
            print(ph.bicimlendir(renkli_mi()), file=sys.stderr)
            return 1
        asm_istendi = args.hedef_asm or args.yalnizca_asm or args.hedef == "asm"
        if kip != "sistem":
            if asm_istendi:
                print(f"{boya('[Hata]', '1;31', renkli_mi())} Doğrudan x86-64 Assembly hedefi (--hedef=asm, --asm, --yalnızca-asm) "
                      "yalnızca '# kip: sistem' dosyaları içindir.", file=sys.stderr)
                print("İpucu: Eğitim kipindeki programı Assembly bayrağı olmadan derle: petek derle program.bal", file=sys.stderr)
                return 1
            from petek.c_arka_uc import derle_egitim_cli
            return derle_egitim_cli(dosya_yolu, cikti=args.cikti, c_birak=args.yalnizca_c, hizli_gercek=args.hizli_gercek,
                                    sozlesmesiz=args.sozlesmesiz)

        hedef = "asm" if asm_istendi else "c"
        if hedef == "asm":
            from petek.asm_arka_uc import asm_derle_cli
            return asm_derle_cli(dosya_yolu, cikti=args.cikti, yalnizca_asm=args.yalnizca_asm, sozlesmesiz=args.sozlesmesiz)
        from petek.c_arka_uc import derle_cli
        return derle_cli(dosya_yolu, cikti=args.cikti, yalnizca_c=args.yalnizca_c, sozlesmesiz=args.sozlesmesiz)

    # 10. Sınav/Test çalıştırıcısı ('test', 'sınav', 'sinav', '--test', '--sınav', '--sinav')
    is_test = args.test or (args.kalan and args.kalan[0] in ("test", "sınav", "sinav"))
    if is_test:
        hedefler = list(args.kalan)
        if hedefler and hedefler[0] in ("test", "sınav", "sinav"):
            hedefler.pop(0)
        return testleri_calistir(hedefler, hizli=args.hizli, json_cikti=args.json)

    # 6. Python kodunu basma ('python' <dosya>, '--python' <dosya>, <dosya> '--python')
    if args.python or (args.kalan and args.kalan[0] == "python"):
        kalan = list(args.kalan)
        if kalan and kalan[0] == "python":
            kalan.pop(0)
        if not kalan:
            print("Kullanım: python3 ana.py --python <dosya_adi.bal>", file=sys.stderr)
            sys.exit(1)
        dosya_python_yaz(kalan[0])
        return 0

    # 6. Çevirici ile hızlı çalıştırma ('--hızlı' <dosya>, <dosya> '--hızlı', '--hizli')
    if args.hizli:
        if not args.kalan:
            print("Kullanım: python3 ana.py --hızlı <dosya_adi.bal>", file=sys.stderr)
            sys.exit(1)
        dosya_hizli_calistir(args.kalan[0], betik_argumanlari=args.kalan[1:])
        return 0

    # 7. İzleme moduyla çalıştırma ('--izle' <dosya>, <dosya> '--izle')
    if args.izle:
        if not args.kalan:
            print("Kullanım: python3 ana.py --izle <dosya_adi.bal>", file=sys.stderr)
            sys.exit(1)
        dosya_calistir(args.kalan[0], izle=True, betik_argumanlari=args.kalan[1:])
        return 0

    # 8. Yorumlayıcı ile normal çalıştırma (<dosya>)
    if args.kalan:
        dosya_calistir(args.kalan[0], izle=False, betik_argumanlari=args.kalan[1:])
        return 0

    kabuk_baslat()
    return 0


if __name__ == "__main__":
    sys.exit(main())
