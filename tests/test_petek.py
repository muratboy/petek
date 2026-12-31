import unittest
import io
import re
import os
import sys
import unicodedata

if "petek" not in sys.modules:
    import importlib.util
    _dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _init = os.path.join(_dizin, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[_dizin])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

from contextlib import redirect_stdout, redirect_stderr

from petek.belirtec import SozcukCozumleyici, YUMUSAK_KELIMELER, SERT_KELIMELER
from petek.ayristirici import SozdizimCozumleyici
from petek.yorumlayici import Yorumlayici
from petek.kabuk import blok_derinligi
from petek.hata import PetekHatasi, CalismaZamaniHatasi, SozdizimHatasi, ZamanAsimiHatasi, SozcukHatasi, DogrulamaHatasi


def calistir_ve_cikti_al(kod):
    """Verilen Petek kodunu çalıştırır ve standart çıktısını döndürür."""
    f = io.StringIO()
    with redirect_stdout(f):
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        kod = cozumleyici.kaynak_kod
        belirtecler = cozumleyici.belirtecleri_al()
        ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<test>", kaynak_kod=kod)
        ast = ayristirici.ayristir()
        yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        yorumlayici.yorumla(ast)
    return f.getvalue().strip()


class TestPetekDili(unittest.TestCase):

    def test_degiskenler_ve_turkce_karakterler(self):
        kod = """
        değişken yaş = 20
        değişken öğrenci_adı = "Ahmet"
        değişken ışık = doğru
        yazdır(öğrenci_adı, yaş, ışık)
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "Ahmet 20 doğru")

    def test_aritmetik_islemler(self):
        kod = """
        yazdır(10 + 20 * 2)
        yazdır((10 + 20) * 2)
        yazdır(2 ** 3)
        yazdır(17 % 5)
        yazdır(10 // 3)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "50")
        self.assertEqual(cikti[1], "60")
        self.assertEqual(cikti[2], "8")
        self.assertEqual(cikti[3], "2")
        self.assertEqual(cikti[4], "3")

    def test_mantiksal_islemler(self):
        kod = """
        yazdır(doğru ve yanlış)
        yazdır(doğru veya yanlış)
        yazdır(değil yanlış)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "yanlış")
        self.assertEqual(cikti[1], "doğru")
        self.assertEqual(cikti[2], "doğru")

    def test_eger_kosullari(self):
        kod = """
        değişken notu = 75
        eğer notu >= 85 ise
            yazdır("A")
        değilse eğer notu >= 70 ise
            yazdır("B")
        değilse
            yazdır("F")
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "B")

    def test_icin_ve_iken_donguleri(self):
        kod = """
        değişken toplam = 0
        için i = 1 .. 5 yap
            toplam += i
        yazdır(toplam)

        değişken sayac = 3
        iken sayac > 0 yap
            sayac -= 1
        yazdır(sayac)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "15")
        self.assertEqual(cikti[1], "0")

    def test_islevler_ve_kapanis(self):
        kod = """
        işlev topla(a, b)
            döndür a + b
        yazdır(topla(12, 18))
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "30")

    def test_ozyineli_faktoriyel(self):
        kod = """
        işlev faktoriyel(n)
            eğer n <= 1 ise
                döndür 1
            döndür n * faktoriyel(n - 1)
        yazdır(faktoriyel(5))
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "120")

    def test_listeler_ve_indeksleme(self):
        kod = """
        değişken l = [10, 20, 30]
        ekle(l, 40)
        yazdır(uzunluk(l))
        yazdır(l[0])
        yazdır(l[-1])
        l[2] = 99
        yazdır(l[2])
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "4")
        self.assertEqual(cikti[1], "10")
        self.assertEqual(cikti[2], "40")
        self.assertEqual(cikti[3], "99")

    def test_her_dongusu(self):
        kod = """
        değişken kelimeler = ["a", "b", "c"]
        değişken birlesik = ""
        her k içinde kelimeler yap
            birlesik = birlesik + k
        yazdır(birlesik)
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "abc")

    def test_sabit_korumasi(self):
        kod = """
        sabit PI = 3.14
        PI = 5
        """
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al(kod)

    def test_sozdizim_hatasi_girintisiz_blok(self):
        kod = """
        eğer 5 > 2 ise
        yazdır("Merhaba")
        """
        with self.assertRaises(SozdizimHatasi):
            calistir_ve_cikti_al(kod)

    def test_tanimsiz_degisken_onerisi(self):
        kod = """
        değişken meyve = "Elma"
        yazdır(meyvve)
        """
        try:
            calistir_ve_cikti_al(kod)
            self.fail("CalismaZamaniHatasi bekleniyordu.")
        except CalismaZamaniHatasi as h:
            self.assertIn("meyve", h.ipucu)

    def test_yeni_aralik_dongusu(self):
        # Temel 'arası her i için'
        kod = """
        değişken toplam = 0
        1 .. 5 arası her i için
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod), "15")

        # 'yap' ile birlikte
        kod_yap = """
        değişken s = ""
        1 .. 3 arası her x için yap
            s = s + metin(x)
        yazdır(s)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_yap), "123")

        # Adım ile birlikte (önce adım veya sonra adım)
        kod_adim1 = """
        değişken ciftler = ""
        0 .. 6 adım 2 arası her n için
            ciftler = ciftler + metin(n)
        yazdır(ciftler)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_adim1), "0246")

        kod_adim2 = """
        değişken ciftler = ""
        0 .. 6 arası her n için adım 2
            ciftler = ciftler + metin(n)
        yazdır(ciftler)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_adim2), "0246")

    def test_yeni_dizi_dongusu(self):
        # 'dizi içinden her x için'
        kod = """
        değişken meyveler = ["elma", "armut", "muz"]
        değişken birlesik = ""
        meyveler içinden her meyve için
            birlesik = birlesik + meyve + " "
        yazdır(birlesik)
        """
        self.assertEqual(calistir_ve_cikti_al(kod).strip(), "elma armut muz")

        # Doğrudan dizi literali ve 'yap' ile
        kod_literal = """
        değişken toplam = 0
        [10, 20, 30] içinden her sayi için yap
            toplam += sayi
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_literal), "60")

        # 'içindeki' ve 'içinde' varyasyonları
        kod_icindeki = """
        değişken s = ""
        ["a", "b"] içindeki her harf için
            s = s + harf
        yazdır(s)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_icindeki), "ab")

    def test_saf_girinti_bloklari(self):
        # Hiçbir 'son' kelimesi olmadan çalışan saf girinti tabanlı kod
        kod = """
        değişken x = 10
        değişken sonuc = ""

        eğer x > 5:
            sonuc = "büyük"
        değilse:
            sonuc = "küçük"

        yazdır(sonuc)

        işlev topla(a, b):
            döndür a + b

        yazdır(topla(4, 6))

        değişken sayac = 0
        1 .. 4 arası her n için:
            sayac += n

        yazdır(sayac)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "büyük")
        self.assertEqual(cikti[1], "10")
        self.assertEqual(cikti[2], "10")

    def test_sozluk_yapisi(self):
        kod = """
        değişken ogrenci = {
            "ad": "Zeynep",
            "not": 95,
            "sehir": "Ankara"
        }

        yazdır(ogrenci["ad"])
        yazdır(ogrenci["not"])
        yazdır(uzunluk(ogrenci))
        yazdır(tür(ogrenci))

        # Değer güncelleme ve yeni anahtar ekleme
        ogrenci["not"] = 100
        ogrenci["sinif"] = "10-A"
        yazdır(ogrenci["not"])
        yazdır(ogrenci["sinif"])

        # Sözlük üzerinde döngü
        değişken anahtarlar_metni = ""
        ogrenci içinden her k için:
            anahtarlar_metni = anahtarlar_metni + k + " "
        yazdır(anahtarlar_metni)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "Zeynep")
        self.assertEqual(cikti[1], "95")
        self.assertEqual(cikti[2], "3")
        self.assertEqual(cikti[3], "sözlük")
        self.assertEqual(cikti[4], "100")
        self.assertEqual(cikti[5], "10-A")
        self.assertEqual(cikti[6].strip(), "ad not sehir sinif")

    def test_dizi_ve_sozluk_yardimcilari(self):
        kod = """
        değişken d = dizi(1, 2, 3)
        ekle(d, 4)
        değişken cikarilan = çıkar(d, 0)
        yazdır(d)
        yazdır(cikarilan)
        yazdır(tür(d))

        değişken s = {"a": 1, "b": 2}
        yazdır(anahtarlar(s))
        yazdır(değerler(s))
        çıkar(s, "a")
        yazdır(uzunluk(s))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[2, 3, 4]")
        self.assertEqual(cikti[1], "1")
        self.assertEqual(cikti[2], "dizi")
        self.assertEqual(cikti[3], '["a", "b"]')
        self.assertEqual(cikti[4], "[1, 2]")
        self.assertEqual(cikti[5], "1")

    def test_metin_ici_degiskenler(self):
        kod = """
        ad = "Altın Petek"
        arı_sayısı = 1200
        yazdır("Kovan {ad} içinde {arı_sayısı + 300} arı var!")
        """
        cikti = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti, "Kovan Altın Petek içinde 1500 arı var!")

    def test_ikili_dongu_sozluk_ve_dizi(self):
        kod = """
        kovan = {"bal": 40, "polen": 15}
        kovan içinden her k, v için
            yazdır(k, ":", v)

        meyveler = ["elma", "armut"]
        meyveler içinden her sira, eleman için
            yazdır(sira, eleman)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "bal : 40")
        self.assertEqual(cikti[1], "polen : 15")
        self.assertEqual(cikti[2], "0 elma")
        self.assertEqual(cikti[3], "1 armut")

    def test_icinde_uyelik_kontrolu(self):
        kod = """
        kovan = {"bal": 50, "arı": 1000}
        sehirler = ["Rize", "Artvin", "Trabzon"]

        eğer "bal" kovan içinde ise
            yazdır("bal var")

        eğer "polen" kovan içinde değil ise
            yazdır("polen yok")

        eğer "Rize" sehirler içinde ise
            yazdır("Rize kayıtlı")

        eğer "Ankara" sehirler içinde değilse
            yazdır("Ankara listede yok")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "bal var")
        self.assertEqual(cikti[1], "polen yok")
        self.assertEqual(cikti[2], "Rize kayıtlı")
        self.assertEqual(cikti[3], "Ankara listede yok")

    def test_secim_esleme_yapisi(self):
        kod = """
        mevsim = "yaz"
        mevsim değerine göre
            "ilkbahar" ise -> yazdır("Çiçek")
            "yaz" ise      -> yazdır("Bal")
            değilse        -> yazdır("Diğer")

        seç 2:
            1 ise -> yazdır("Bir")
            2 ise -> yazdır("İki")
            değilse -> yazdır("Sonsuz")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "Bal")
        self.assertEqual(cikti[1], "İki")

    def test_boru_hatti_akisi(self):
        kod = """
        işlev iki_katı(x)
            döndür x * 2

        işlev beş_ekle(x)
            döndür x + 5

        10 -> iki_katı -> beş_ekle -> yazdır
        144 -> karekök -> yazdır
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "25")
        self.assertEqual(cikti[1], "12")

    def test_dene_yakala_hata_yonetimi(self):
        kod = """
        dene
            x = 10 / 0
        yakala hata
            yazdır("Yakaladık:", hata)

        dene
            sozluk = {"a": 1}
            yazdır(sozluk["olmayan"])
        aksilik olursa sorun
            yazdır("Aksilik oldu!")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertTrue(cikti[0].startswith("Yakaladık:"))
        self.assertEqual(cikti[1], "Aksilik oldu!")

    def test_ari_cizim_modulu(self):
        kod = """
        çizim_temizle()
        renk("altın")
        ileri(30)
        sağa_dön(60)
        petek_çiz(20)
        yazdır(açı())
        yazdır(konum()[1] > 0)
        dosya = çizim_kaydet("test_petek.svg")
        yazdır(dosya_mevcut_mu: doğru)
        """
        # Test drawing functions in Petek
        kod2 = """
        çizim_temizle()
        renk("altın")
        ileri(30)
        sağa_dön(60)
        petek_çiz(20)
        yazdır(açı())
        """
        cikti = calistir_ve_cikti_al(kod2).splitlines()
        self.assertEqual(cikti[0], "30")

    def test_kovan_modul_sistemi(self):
        kod = """
        kullan "cizim"
        cizim_temizle()
        ileri(10)
        yazdır(açı())
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "90")

    def test_kalip_ve_hucre_nesnesi(self):
        kod = """
        kalıp Kovan:
            bal = 50
            ad = "Bilinmeyen"

            işlev kur(bu, kovan_adi, baslangic_bali):
                bu.ad = kovan_adi
                bu.bal = baslangic_bali

            işlev bal_ekle(bu, miktar):
                bu.bal += miktar
                ver bu.bal

            işlev durum_metni():
                ver "{bu.ad} kovanında {bu.bal} gr bal var."

        k = Kovan("Kafkas", 80)
        yazdır(k.ad)
        yazdır(k.bal)
        yazdır(k.bal_ekle(40))
        yazdır(k.durum_metni())

        hücre Nokta:
            x = 0
            y = 0
            görev kur(x_deger, y_deger):
                bu.x = x_deger
                bu.y = y_deger

        p = Nokta(15, 25)
        yazdır(p.x, p.y)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "Kafkas")
        self.assertEqual(cikti[1], "80")
        self.assertEqual(cikti[2], "120")
        self.assertEqual(cikti[3], "Kafkas kovanında 120 gr bal var.")
        self.assertEqual(cikti[4], "15 25")

    def test_ari_eszamanliligi(self):
        kod = """
        görev bal_uret(petek_id, miktar):
            ver miktar * 10

        is1 = arı başlat bal_uret(1, 5)
        is2 = arı_başlat(bal_uret, 2, 8)

        sonuc1 = is1.bekle()
        sonuc2 = is2.bekle()

        yazdır(sonuc1, sonuc2)

        kuyruk = petek_kuyruğu()
        kuyruk.koy("altın nektar")
        kuyruk.koy("çiçek tozu")
        yazdır(kuyruk.boyut())
        yazdır(kuyruk.al())
        yazdır(kuyruk.al())
        yazdır(kuyruk.bos_mu())
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "50 80")
        self.assertEqual(cikti[1], "2")
        self.assertEqual(cikti[2], "altın nektar")
        self.assertEqual(cikti[3], "çiçek tozu")
        self.assertEqual(cikti[4], "doğru")

    def test_gorev_eylem_islem_ve_ver_uret(self):
        kod = """
        görev topla(a, b):
            ver a + b

        eylem carp(a, b):
            üret a * b

        işlem cikar(a, b):
            döndür a - b

        yazdır(topla(10, 20))
        yazdır(carp(6, 7))
        yazdır(cikar(50, 15))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "30")
        self.assertEqual(cikti[1], "42")
        self.assertEqual(cikti[2], "35")

    def test_kalip_nitelik_atama_ve_coklu_ornekler(self):
        kod = """
        kalıp Sayac:
            değer = 0
            işlev kur(baslangic):
                bu.değer = baslangic
            işlev artır(miktar):
                bu.değer += miktar
                ver bu.değer

        s1 = Sayac(10)
        s2 = Sayac(100)
        s1.artır(5)
        s2.artır(20)
        s1.değer += 1
        yazdır(s1.değer, s2.değer)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "16 120")

    def test_ari_kuyruk_coklu_iletisim(self):
        kod = """
        petek = petek_kuyruğu()

        görev isci(id, miktar):
            için i = 1 .. miktar yap
                petek.koy("arı-{id}-bal-{i}")
            ver "tamamlandı-{id}"

        a1 = arı başlat isci(1, 2)
        a2 = arı başlat isci(2, 2)

        r1 = a1.bekle()
        r2 = a2.bekle()

        yazdır(r1, r2)
        yazdır(petek.boyut())
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "tamamlandı-1 tamamlandı-2")
        self.assertEqual(cikti[1], "4")

    def test_ari_ciktisi_satirlari_karismaz(self):
        # Aynı anda yazan arıların satırları birbirine karışmamalı: yazdır satırı tek çağrıyla yazar
        # (print() metni ve satır sonunu ayrı yazdığından 9000 satırda bir 'B satır 987C satır 1' çıkıyordu).
        import subprocess
        import tempfile
        kod = (
            "görev yaz_dur(ad):\n"
            "    1 .. 5000 arası her i için\n"
            "        yazdır(\"{ad} satır {i}\")\n"
            "    ver 0\n"
            "a = arı başlat yaz_dur(\"A\")\n"
            "b = arı başlat yaz_dur(\"B\")\n"
            "c = arı başlat yaz_dur(\"C\")\n"
            "d = arı başlat yaz_dur(\"D\")\n"
            "a.bekle()\nb.bekle()\nc.bekle()\nd.bekle()\n"
        )
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as klasor:
            yol = os.path.join(klasor, "yaris.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            for kip in ([], ["--hızlı"]):
                with self.subTest(kip=kip):
                    sonuc = subprocess.run([sys.executable, ana, *kip, yol], capture_output=True, text=True,
                                           encoding="utf-8", timeout=120)
                    self.assertEqual(sonuc.returncode, 0, sonuc.stderr)
                    satirlar = sonuc.stdout.split("\n")
                    self.assertEqual(satirlar[-1], "")
                    bozuk = [s for s in satirlar[:-1] if not re.fullmatch(r"[ABCD] satır \d+", s)]
                    self.assertEqual(bozuk, [])
                    self.assertEqual(len(satirlar) - 1, 20000)

    def test_ekrana_yazan_yerlesikler_tek_parca_ve_sirayla_yazar(self):
        # Ekrana yazan yerleşikler (yaz, grafik_çiz, ekrana_çiz) yazacaklarını tek write çağrısıyla verir. Python
        # 3.13'ten eski sürümlerde bu yetmiyor: TextIOWrapper.write iş parçacıkları arasında güvenli değil (CPython
        # gh-119506), araya giren yazma kayboluyor, çıktıya rastgele baytlar karışıyordu (CI'da 3.10'da yukarıdaki
        # test "'utf-8' codec can't decode byte 0xba" ile düştü); o sürümlerde yazmalar ortak kilitle sıraya girer.
        # Yeni Python'da o hata düzeltildiği için kilitli yol zorlanır ve yazma içinde öbür iş parçacıklarına sıra
        # veren yavaş bir akışla yazmaların üst üste binmediği doğrudan ölçülür.
        import contextlib
        import threading
        import time
        from unittest import mock
        from petek import calisma
        from petek.yerlesik import varsayilan_ortami_olustur

        class YavasAkis:
            def __init__(self):
                self.kilit = threading.Lock()
                self.icerde = 0
                self.en_cok = 0
                self.parcalar = []

            def write(self, metin):
                with self.kilit:
                    self.icerde += 1
                    self.en_cok = max(self.en_cok, self.icerde)
                time.sleep(0.0005)  # yazma sürerken öbür iş parçacıklarına sıra ver
                with self.kilit:
                    self.parcalar.append(metin)
                    self.icerde -= 1
                return len(metin)

            def flush(self):
                pass

        ortam = varsayilan_ortami_olustur()
        isler = [
            lambda i: ortam["yaz"]("A", i),
            lambda i: ortam["grafik_çiz"]({"a": i + 1, "b": 2}, 10),
            lambda i: ortam["ekrana_çiz"](),
        ]

        def kos():
            akis = YavasAkis()
            hatalar = []

            def calistir(is_):
                try:
                    for i in range(15):
                        is_(i)
                except Exception as e:  # iş parçacığındaki hata testte görünsün
                    hatalar.append(e)

            with contextlib.redirect_stdout(akis):
                iplikler = [threading.Thread(target=calistir, args=(is_,)) for is_ in isler * 2]
                for t in iplikler:
                    t.start()
                for t in iplikler:
                    t.join()
            return akis, hatalar

        self.assertEqual(calisma._EKRAN_KILIDI_GEREKLI, sys.version_info < (3, 13))
        for kilitli in (False, True):
            with self.subTest(kilitli=kilitli), mock.patch.object(calisma, "_EKRAN_KILIDI_GEREKLI", kilitli):
                akis, hatalar = kos()
                self.assertEqual(hatalar, [])
                self.assertEqual(len(akis.parcalar), 90)  # her çağrı tek yazma
                self.assertEqual(sorted(p for p in akis.parcalar if p.startswith("A ")),
                                 sorted([f"A {i}\n" for i in range(15)] * 2))
                if kilitli:
                    self.assertEqual(akis.en_cok, 1)  # yazma sürerken başka bir iş parçacığı içeri girmedi

    def test_yaz_ekrana_yazmanin_asil_adi(self):
        # 'yaz' ekrana yazmanın asıl adı, 'yazdır' ve 'yazdir' aynı işlevin kalıcı eş adları (iki yolda aynı).
        # Kullanıcının 'yaz' adlı işlevi ya da değişkeni yerleşiği gölgeler; eski programlar bozulmaz.
        import subprocess
        import tempfile
        vakalar = [
            ('yaz("bal", 1, 2.5, doğru, boş, [1, 2])\nyaz()\nyazdır("eş")\nyazdir("ascii")\n10 -> yaz\n'
             '"nokta".yaz()\nf = yaz\nf("değer")\nyaz(yaz("iç"))\n',
             'bal 1 2.5 doğru boş [1, 2]\n\neş\nascii\n10\nnokta\ndeğer\niç\nboş\n'),
            ('işlev yaz(x)\n    yazdır("<" + metin(x) + ">")\nyaz(5)\n5 -> yaz\n', "<5>\n<5>\n"),
            ('yaz = 30\nyazdır(yaz + 1)\n', "31\n"),
        ]
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as klasor:
            yol = os.path.join(klasor, "yaz.bal")
            for kod, beklenen in vakalar:
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                for kip in ([], ["--hızlı"]):
                    with self.subTest(kod=kod[:30], kip=kip):
                        sonuc = subprocess.run([sys.executable, ana, *kip, yol], capture_output=True, text=True,
                                               encoding="utf-8", timeout=60)
                        self.assertEqual(sonuc.returncode, 0, sonuc.stderr)
                        self.assertEqual(sonuc.stdout, beklenen)

    def test_dosya_islemleri(self):
        kod = """
        dosya = "test_gecici_bal.txt"
        dosya_yaz(dosya, "Petek Dili Dosya Testi")
        yazdır(dosya_var_mı(dosya))
        yazdır(dosya_oku(dosya))
        dosya_ekle(dosya, " - Ek Bal")
        yazdır(dosya_oku(dosya))
        dosya_sil(dosya)
        yazdır(dosya_var_mı(dosya))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "doğru")
        self.assertEqual(cikti[1], "Petek Dili Dosya Testi")
        self.assertEqual(cikti[2], "Petek Dili Dosya Testi - Ek Bal")
        self.assertEqual(cikti[3], "yanlış")

    def test_json_islemleri(self):
        kod = """
        veri = {"kovan": "Kaçkar", "arı": 500, "aktif": doğru}
        metin = json_metin(veri)
        cozulmus = json_çöz(metin)
        yazdır(cozulmus["kovan"], cozulmus["arı"], cozulmus["aktif"])
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "Kaçkar 500 doğru")

    def test_logaritma_ve_ustel(self):
        """ln, logaritma ve üstel: tam kuvvetler tam, tanım aralığı dışı açık hata, başka dildeki adlara ipucu."""
        cikti = calistir_ve_cikti_al("""
        yaz(logaritma(1000), logaritma(125, 5), logaritma(1024, taban: 2), ln(1), üstel(0))
        yaz(yuvarla(ln(10), 9), yuvarla(üstel(1), 9), yuvarla(ln(üstel(2.5)), 9), logaritma(243, 3) == 5)
        """).splitlines()
        self.assertEqual(cikti, ["3 3 10 0 1", "2.302585093 2.718281828 2.5 doğru"])
        for kod, ileti in (("ln(0)", "logaritması alınamaz"), ("logaritma(-1)", "logaritması alınamaz"),
                           ("logaritma(5, 1)", "Logaritma tabanı"), ("üstel(710)", "çok büyük"), ('ln("a")', "bir sayı")):
            with self.assertRaises(CalismaZamaniHatasi) as baglam:
                calistir_ve_cikti_al(f"yaz({kod})")
            self.assertIn(ileti, str(baglam.exception), kod)

    def test_ters_trigonometri(self):
        """arksinüs, arkkosinüs, arktanjant: açı derece, bilinen açılar tam, tanım aralığı dışı açık hata, başka dildeki adlara ipucu."""
        cikti = calistir_ve_cikti_al("""
        yaz(arksinüs(0.5), arkkosinüs(0.5), arktanjant(1), arktanjant(1, -1), arktanjant(-1, 0), arksinüs(0.5) == 30)
        yaz(yuvarla(arktanjant(3, 4), 6), yuvarla(arksinüs(sinüs(17)), 9), yuvarla(arkkosinüs(kosinüs(123)), 9))
        """).splitlines()
        self.assertEqual(cikti, ["30 60 45 135 -90 doğru", "36.869898 17 123"])
        for kod, ileti in (("arksinüs(1.5)", "-1 ile 1 arasındaki"), ("arkkosinüs(-2)", "-1 ile 1 arasındaki"), ('arktanjant("a")', "bir sayı"),
                           ("atan2(1, 2)", "arktanjant(dikey, yatay)"), ("asin(1)", "arksinüs")):
            with self.assertRaises(PetekHatasi) as baglam:
                calistir_ve_cikti_al(f"yaz({kod})")
            self.assertIn(ileti, str(baglam.exception) + str(getattr(baglam.exception, "ipucu", "")), kod)

    def test_metin_ve_matematik_fonksiyonlari(self):
        kod = """
        yol = "elma,armut,bal"
        dizi_elemanlar = böl(yol, ",")
        yazdır(uzunluk(dizi_elemanlar))
        yazdır(birleştir(dizi_elemanlar, " - "))
        yazdır(değiştir("arilar ucuyor", "arilar", "arılar"))
        yazdır(kırp("  petek  "))
        yazdır(başlar_mı("kovan1", "kovan"))
        yazdır(biter_mi("kod.bal", ".bal"))
        yazdır(taban(4.9))
        yazdır(tavan(4.1))
        yazdır(yuvarla(sinüs(90), 0))
        yazdır(yuvarla(kosinüs(0), 0))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "3")
        self.assertEqual(cikti[1], "elma - armut - bal")
        self.assertEqual(cikti[2], "arılar ucuyor")
        self.assertEqual(cikti[3], "petek")
        self.assertEqual(cikti[4], "doğru")
        self.assertEqual(cikti[5], "doğru")
        self.assertEqual(cikti[6], "4")
        self.assertEqual(cikti[7], "5")
        self.assertEqual(cikti[8], "1")
        self.assertEqual(cikti[9], "1")

    def test_web_calistirici(self):
        from petek.web import petek_kodu_calistir
        sonuc = petek_kodu_calistir("yazdır('Merhaba Web')\npetek_çiz(30)")
        self.assertTrue(sonuc["basarili"])
        self.assertEqual(sonuc["cikti"], "Merhaba Web")
        self.assertTrue("<svg" in sonuc["cizim_svg"])

        hatali = petek_kodu_calistir("yazdır(olmayan_degisken)")
        self.assertFalse(hatali["basarili"])
        self.assertTrue(len(hatali["hata"]) > 0)

    def test_web_guvenli_mod_ve_zaman_siniri(self):
        import time
        from petek import web
        eski_sinir = web.WEB_ZAMAN_SINIRI
        web.WEB_ZAMAN_SINIRI = 0.3
        try:
            # Sonsuz döngü durdurulur, 'dene' zaman aşımını yakalayamaz
            for kod in ("iken doğru yap\n    x = 1",
                        "iken doğru yap\n    dene\n        x = 1\n    yakala\n        x = 2"):
                sonuc = web.petek_kodu_calistir(kod)
                self.assertFalse(sonuc["basarili"])
                self.assertIn("Zaman Aşımı", sonuc["hata"])

            # Bekleyen işlevler de sınıra uyar
            baslangic = time.monotonic()
            sonuc = web.petek_kodu_calistir("bekle(100)\nk = petek_kuyruğu()\nk.al()")
            self.assertLess(time.monotonic() - baslangic, 3)
            self.assertIn("Zaman Aşımı", sonuc["hata"])

            # Dosya, klavye ve dış kovan erişimi kapalı
            for kod in ('dosya_sil("x.txt")', 'oku("ad? ")', 'çizim_kaydet("x.svg")',
                        'kullan "cizim"\nçizim_kaydet("x.svg")', 'kullan "yardımcı.bal"'):
                sonuc = web.petek_kodu_calistir(kod)
                self.assertFalse(sonuc["basarili"], kod)
                self.assertIn("web oyun alanında", sonuc["hata"].lower())

            # SVG'ye kod sızdırabilecek renkler reddedilir
            sonuc = web.petek_kodu_calistir('renk("\\"/><img src=x onerror=alert(1)>")\nileri(10)')
            self.assertFalse(sonuc["basarili"])
            self.assertNotIn("onerror", sonuc["cizim_svg"])
        finally:
            web.WEB_ZAMAN_SINIRI = eski_sinir

        # Dosya işlevleri yerel çalıştırmada açık kalır
        self.assertEqual(calistir_ve_cikti_al('yazdır(dosya_var_mı("olmayan_dosya.bal"))'), "yanlış")

    def test_metin_birlestirme_turkce_bicim(self):
        kod = """
        yazdır("durum: " + "iyi")
        yazdır({"a": yanlış, "b": "bal"}, ["a", 1.5, boş])
        yazdır(birleştir([doğru, 1.5, "bal"], ","))
        x = 10
        x /= 4
        yazdır(x)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "durum: iyi")
        self.assertEqual(cikti[1], '{"a": yanlış, "b": "bal"} ["a", 1.5, boş]')
        self.assertEqual(cikti[2], "doğru,1.5,bal")
        self.assertEqual(cikti[3], "2.5")

        # Metin ile sayı/mantık/boş doğrudan toplanamaz, hata verir
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('yazdır("durum: " + doğru)')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('yazdır("x" + boş)')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('yazdır("sayı: " + 2.0)')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('s = ""\ns += doğru')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('s = ""\ns += 5')

        # Bileşik atamada da Türkçe hata mesajı
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("x = 5\nx /= 0")

    def test_metin_suslu_parantez_kacisi(self):
        kod = r"""
        a = 7
        yazdır("küme: \{1, 2\}")
        yazdır("{{a}} = {a}")
        yazdır("{a}}}")
        yazdır("yalnız kapanış \}")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "küme: {1, 2}")
        self.assertEqual(cikti[1], "{a} = 7")
        self.assertEqual(cikti[2], "7}")
        self.assertEqual(cikti[3], "yalnız kapanış }")

    def test_ozyineleme_siniri_mesaji(self):
        kod = """
        işlev say(n)
            döndür say(n + 1)
        say(1)
        """
        try:
            calistir_ve_cikti_al(kod)
            self.fail("CalismaZamaniHatasi bekleniyordu.")
        except CalismaZamaniHatasi as h:
            self.assertIn("kendini çok fazla çağırdı", h.mesaj)
            self.assertIn("Durma koşulu", h.ipucu)
            self.assertEqual(h.satir, 3)

        # Bitiş koşulu olan derin özyineleme çalışmaya devam eder
        kod_derin = """
        işlev topla(n)
            eğer n == 0 ise
                döndür 0
            döndür n + topla(n - 1)
        yazdır(topla(800))
        """
        self.assertEqual(calistir_ve_cikti_al(kod_derin), "320400")

    def test_hata_firlatma(self):
        kod = """
        işlev not_kontrol(n)
            eğer n < 0 veya n > 100 ise
                hata_fırlat("Not 0 ile 100 arasında olmalı")
            döndür n

        dene
            not_kontrol(120)
        yakala hata
            yazdır("Yakalandı:", hata)
        yazdır(not_kontrol(85))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "Yakalandı: Not 0 ile 100 arasında olmalı")
        self.assertEqual(cikti[1], "85")

        try:
            calistir_ve_cikti_al('yazdır("başla")\nhata_fırlat("Kovan boş")')
            self.fail("CalismaZamaniHatasi bekleniyordu.")
        except CalismaZamaniHatasi as h:
            self.assertEqual(h.mesaj, "Kovan boş")
            self.assertEqual(h.satir, 2)

    def test_isimsiz_islev_ve_dizi_islevleri(self):
        kod = """
        notlar = [45, 90, 72, 30, 88]
        notlar -> süz(n => n >= 50) -> sırala -> yazdır
        yazdır(eşle(notlar, n => n * 2))
        yazdır(sırala(notlar, doğru))

        topla = (a, b) => a + b
        yazdır(topla(2, 3))

        katsayı = 3
        yazdır(eşle([1, 2], x => x * katsayı))
        5 -> (x => x + 1) -> yazdır

        öğrenciler = [{"ad": "Ali", "not": 70}, {"ad": "Ece", "not": 95}, {"ad": "Can", "not": 82}]
        sıralı = sırala(öğrenciler, ö => ö["not"], doğru)
        yazdır(eşle(sıralı, ö => ö["ad"]))
        yazdır(eşle(["4", "9"], sayı))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[72, 88, 90]")
        self.assertEqual(cikti[1], "[90, 180, 144, 60, 176]")
        self.assertEqual(cikti[2], "[90, 88, 72, 45, 30]")
        self.assertEqual(cikti[3], "5")
        self.assertEqual(cikti[4], "[3, 6]")
        self.assertEqual(cikti[5], "6")
        self.assertEqual(cikti[6], '["Ece", "Can", "Ali"]')
        self.assertEqual(cikti[7], "[4, 9]")

        for hatali in ('süz([1, 2], 5)', 'sırala([1, "a"])', 'eşle({"a": 1}, x => x)'):
            with self.assertRaises(CalismaZamaniHatasi):
                calistir_ve_cikti_al(hatali)

    def test_turkce_alfabe_siralamasi(self):
        kod = """
        kelimeler = ["zeytin", "çilek", "ceviz", "ıhlamur", "incir", "öğle", "Şeker", "su", "dut", "üzüm", "ugur", "İzmir", "Ilgaz"]
        yazdır(sırala(kelimeler))
        yazdır("çam" < "dağ", "ceviz" < "çilek", "ılgın" < "incir", "zeytin" > "üzüm")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(
            cikti[0],
            '["ceviz", "çilek", "dut", "ıhlamur", "Ilgaz", "incir", "İzmir", "öğle", "su", "Şeker", "ugur", "üzüm", "zeytin"]'
        )
        self.assertEqual(cikti[1], "doğru doğru doğru doğru")

    def test_dilimleme(self):
        kod = """
        m = [10, 20, 30, 40, 50]
        yazdır(m[1:3])
        yazdır(m[:2], m[3:], m[:])
        yazdır(m[-1::-1], m[-2:])
        yazdır("merhaba"[0:3])
        i = 1
        yazdır(m[i:i + 2])
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[20, 30]")
        self.assertEqual(cikti[1], "[10, 20] [40, 50] [10, 20, 30, 40, 50]")
        self.assertEqual(cikti[2], "[50, 40, 30, 20, 10] [40, 50]")
        self.assertEqual(cikti[3], "mer")
        self.assertEqual(cikti[4], "[20, 30]")

        for hatali in ('s = {"a": 1}\nyazdır(s[1:3])', 'yazdır([1, 2][1:1.5])', 'yazdır([1, 2][1:3:0])'):
            with self.assertRaises(CalismaZamaniHatasi):
                calistir_ve_cikti_al(hatali)

    def _calistir_ve_izle(self, kod, izle=True):
        f = io.StringIO()
        with redirect_stdout(f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            belirtecler = cozumleyici.belirtecleri_al()
            ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi="<test>", kaynak_kod=kod)
            ast = ayristirici.ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod, izle=izle)
            yorumlayici.yorumla(ast)
        return f.getvalue()

    def test_adim_adim_izleme_modu(self):
        # (a) x = 5 / x += 2 / yazdır(x) programında "🔍", "x = 5", "x = 7" ve "7" görünür
        kod_a = """
        x = 5
        x += 2
        yazdır(x)
        """
        cikti_a = self._calistir_ve_izle(kod_a, izle=True)
        self.assertIn("🔍", cikti_a)
        self.assertIn("x = 5", cikti_a)
        self.assertIn("x = 7", cikti_a)
        self.assertIn("7", cikti_a)

        # (b) bir döngüde döngü değişkeninin değiştiği görünür
        kod_b = """
        toplam = 0
        1 .. 3 arası her i için
            toplam += i
        """
        cikti_b = self._calistir_ve_izle(kod_b, izle=True)
        self.assertIn("i = 1", cikti_b)
        self.assertIn("i = 2", cikti_b)
        self.assertIn("i = 3", cikti_b)

        # (c) izle=False iken hiç "🔍" yoktur
        cikti_c = self._calistir_ve_izle(kod_a, izle=False)
        self.assertNotIn("🔍", cikti_c)
        self.assertNotIn("⟶", cikti_c)
        self.assertEqual(cikti_c.strip(), "7")

        # (d) yerleşik işlevler (yazdır vb.) değişken satırında görünmez
        kod_d = """
        yazdır("deneme")
        """
        cikti_d = self._calistir_ve_izle(kod_d, izle=True)
        self.assertNotIn("yazdır =", cikti_d)
        self.assertNotIn("kullan =", cikti_d)

    def test_adim_adim_izleme_detaylar(self):
        # Liste elemanı güncelleme ve kırpma kontrolü
        kod = """
        sayılar = [10, 20]
        sayılar[0] = 99
        uzun_metin = "0123456789012345678901234567890123456789extra"
        """
        cikti = self._calistir_ve_izle(kod, izle=True)
        self.assertIn("sayılar = [99, 20]", cikti)
        # 40 karakterde kırpılmış olmalı
        self.assertIn('"012345678901234567890123456789012345678', cikti)
        self.assertNotIn("extra", cikti)

    def test_kapsam_uyarisi_dis_degisken_atama(self):
        # işlev içinde dış değişkene `=` uyarı verir (stderr yakala, "dışında tanımlı" geçsin) ve değer yine değişir
        kod = """
        toplam = 10
        işlev arttır():
            toplam = 25
        arttır()
        yazdır(toplam)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        self.assertEqual(out_f.getvalue().strip(), "25")
        err_cikti = err_f.getvalue()
        self.assertIn("dışında tanımlı", err_cikti)
        self.assertIn("bu atama dıştaki değişkeni değiştiriyor", err_cikti)

    def test_kapsam_uyarisi_degisken_tanimi_uyari_vermez(self):
        # `değişken x = ...` uyarı vermez
        kod = """
        x = 10
        işlev yerel():
            değişken x = 50
            x = 60
        yerel()
        yazdır(x)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        self.assertEqual(out_f.getvalue().strip(), "10")
        self.assertEqual(err_f.getvalue(), "")

    def test_kapsam_uyarisi_bilesik_atama_uyari_vermez(self):
        # `+=` uyarı vermez
        kod = """
        sayac = 5
        işlev ekle():
            sayac += 3
        ekle()
        yazdır(sayac)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        self.assertEqual(out_f.getvalue().strip(), "8")
        self.assertEqual(err_f.getvalue(), "")

    def test_kapsam_uyarisi_ana_kapsamda_yok(self):
        # ana kapsamda uyarı yok
        kod = """
        a = 1
        a = 2
        1 .. 3 arası her a için:
            yazdır(a)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        self.assertEqual(err_f.getvalue(), "")

    def test_kapsam_uyarisi_dongude_tek_uyari(self):
        # aynı satır döngüde 1 kez uyarır
        kod = """
        dış_toplam = 0
        işlev test_dongusu():
            1 .. 5 arası her i için:
                dış_toplam = i
        test_dongusu()
        """
        err_f = io.StringIO()
        with redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        err_cikti = err_f.getvalue()
        # "dışında tanımlı" ifadesi yalnızca 1 kez geçmeli
        self.assertEqual(err_cikti.count("dışında tanımlı"), 1)

    def test_kapsam_uyarisi_dongu_degiskeni(self):
        # işlev içindeki `için`/`her` döngü değişkeni dışarıda tanımlıysa uyarı verir
        kod = """
        i = 100
        işlev test_icin():
            1 .. 3 arası her i için:
                yazdır(i)
        test_icin()
        yazdır("son:", i)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        self.assertIn("dışında tanımlı", err_f.getvalue())
        self.assertEqual(err_f.getvalue().count("dışında tanımlı"), 1)
        self.assertIn("son: 3", out_f.getvalue())

    def test_kalip_alani_distaki_degiskeni_degistirmez(self):
        # kalıp alanı dıştaki aynı adlı değişkeni değiştirmez
        kod = """
        ad = "Dışarıdaki Ad"
        kalıp Kovan:
            ad = "Kovan Adı"
            bal = 50

        k = Kovan()
        yazdır(ad)
        yazdır(k.ad)
        """
        err_f = io.StringIO()
        out_f = io.StringIO()
        with redirect_stdout(out_f), redirect_stderr(err_f):
            cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
            yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
            yorumlayici.yorumla(ast)
        satirlar = out_f.getvalue().strip().splitlines()
        self.assertEqual(satirlar[0], "Dışarıdaki Ad")
        self.assertEqual(satirlar[1], "Kovan Adı")
        # Kalıp alan tanımları sırasında da kapsam uyarısı basılmamalı
        self.assertEqual(err_f.getvalue(), "")

    def test_metin_toplama_hatalari_ve_ipucu(self):
        # "a" + 1, "a" + doğru, "a" + boş hata verir; ipucu değerin türüne göre
        for sol, sag, parca in [('"a"', '1', "metin("), ('"a"', '1', "sayı("), ('"a"', 'doğru', "metin("), ('"a"', 'boş', "boşsa")]:
            kod = f"{sol} + {sag}"
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
                ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
                yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
                yorumlayici.yorumla(ast)
            hata = ctx.exception
            self.assertIn("Metin ile", hata.mesaj)
            self.assertIn("doğrudan toplanamaz", hata.mesaj)
            self.assertIsNotNone(hata.ipucu)
            self.assertIn(parca, hata.ipucu)

    def test_a1_kosulda_tek_esittir(self):
        # 1. eğer x = 5 ise
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al("eğer x = 5 ise:\n    yazdır(1)")
        hata = ctx.exception
        self.assertEqual(hata.sutun, 8)
        self.assertIn("Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir.", hata.ipucu)

        # 2. değilse eğer x = 5 ise
        kod = "eğer x == 1:\n    yazdır(1)\ndeğilse eğer x = 5 ise:\n    yazdır(5)"
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        hata = ctx.exception
        self.assertEqual(hata.sutun, 16)
        self.assertIn("Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir.", hata.ipucu)

        # 3. iken x = 5 yap
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al("iken x = 5 yap:\n    yazdır(5)")
        hata = ctx.exception
        self.assertEqual(hata.sutun, 8)
        self.assertIn("Karşılaştırmak için `==` yaz; tek `=` bir değişkene değer vermek içindir.", hata.ipucu)

    def test_a2_ondalik_virgul(self):
        # Hatalı: x = 3,5
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al("x = 3,5")
        hata = ctx.exception
        self.assertEqual(hata.mesaj, "Satırın burada bitmesi bekleniyordu, ama ',' geldi.")
        self.assertEqual(hata.ipucu, "Ondalık sayılarda virgül yerine nokta kullanılır: 3.5")

        # Geçerli: yazdır(3,5)
        cikti = calistir_ve_cikti_al("yazdır(3,5)")
        self.assertEqual(cikti, "3 5")

        # Önü veya arkası sayı olmayan beklenmeyen virgül
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(", 5")
        self.assertNotEqual(ctx.exception.ipucu, "Ondalık sayılarda virgül yerine nokta kullanılır: .5")

    def test_a3_tirnaksiz_metin(self):
        # Değer olarak tanımsız ad: yazdır(Merhaba)
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("yazdır(Merhaba)")
        hata = ctx.exception
        self.assertEqual(hata.ipucu, 'Bunu metin olarak yazmak istediysen tırnak içine al: "Merhaba"')

        # Çağrılan işlevin adı ise bu ipucu verilmemeli: Merhaba()
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("Merhaba()")
        self.assertIsNone(ctx.exception.ipucu)

        # Benzer değişken varsa tırnaksız metin değil yazım önerisi verilmeli
        kod = "meyve = \"Elma\"\nyazdır(meyvve)"
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("meyve", ctx.exception.ipucu)
        self.assertIn("demek istedin", ctx.exception.ipucu)

    def test_a4a_ingilizce_python_sozlugu(self):
        test_durumlari = [
            ("print('merhaba')", "print", "yaz"),
            ("x = input('ad:')", "input", "oku"),
            ("x = len([1, 2])", "len", "uzunluk"),
            ("x = range(5)", "range", "aralık"),
            ("x = str(5)", "str", "metin"),
            ("x = int('5')", "int", "sayı"),
            ("x = float('3.5')", "float", "sayı"),
            ("x = bool(1)", "bool", "mantık"),
            ("x = list()", "list", "dizi"),
            ("x = dict()", "dict", "sözlük"),
            ("x = type(5)", "type", "tür"),
            ("x = sorted([3, 1])", "sorted", "sırala"),
            ("x = abs(-5)", "abs", "mutlak"),
            ("x = round(3.6)", "round", "yuvarla"),
            ("x = open('dosya')", "open", "dosya_oku"),
            ("x = true", "true", "doğru"),
            ("x = false", "false", "yanlış"),
            ("x = none", "none", "boş"),
            ("x = null", "null", "boş"),
            ("x = self", "self", "bu"),
        ]
        for kod, ing, turk in test_durumlari:
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            beklenen_ipucu = f"Petek'te `{ing}` yerine `{turk}` kullanılır."
            self.assertEqual(ctx.exception.ipucu, beklenen_ipucu, f"Kod için ipucu hatalı: {kod}")

    def test_a4b_satir_basi_ingilizce_anahtar_kelimeler(self):
        durumlar = [
            ("if x > 2:", "if", "`eğer ... ise`"),
            ("elif x == 1:", "elif", "`değilse eğer ... ise`"),
            ("else:\n    yazdır(1)", "else", "`değilse`"),
            ("while x > 0:", "while", "`... iken` (ör. `x > 0 iken`)"),
            ("for i in [1, 2]:", "for", "`liste içinden her x için` ya da `1 .. 10 arası her i için`"),
            ("def topla(a, b):", "def", "`işlev ad(...)`"),
            ("return 5", "return", "`döndür`"),
            ("import os", "import", "`kullan`"),
            ("class Kovan:", "class", "`kalıp`"),
            ("try:\n    x = 1", "try", "`dene`"),
            ("except:\n    x = 2", "except", "`yakala`"),
            ("break", "break", "`kır`"),
            ("continue", "continue", "`devam`"),
        ]
        for kod, kelime, karsilik in durumlar:
            with self.assertRaises(SozdizimHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            beklenen = f"Petek'te `{kelime}` yerine {karsilik} yazılır."
            self.assertEqual(ctx.exception.mesaj, beklenen, f"Kod için mesaj hatalı: {kod}")

        # Hemen ardından '=' gelen atama durumlarında hata tetiklenmemeli
        cikti = calistir_ve_cikti_al("def = 42\nyazdır(def)")
        self.assertEqual(cikti, "42")
        cikti = calistir_ve_cikti_al("return = 100\nyazdır(return)")
        self.assertEqual(cikti, "100")

    def test_b_secim_ok_ve_oksus_bicim(self):
        # -> olmayan yeni biçim
        kod_oksus = """
        hava = "güneşli"
        hava değerine göre:
            "yağmurlu" ise yazdır("kovan")
            "güneşli"  ise yazdır("uçuş")
            değilse        yazdır("bekle")
        """
        self.assertEqual(calistir_ve_cikti_al(kod_oksus), "uçuş")

        # -> olan eski biçim geriye uyumluluk testi
        kod_oklu = """
        hava = "yağmurlu"
        hava değerine göre:
            "yağmurlu" ise -> yazdır("kovan")
            "güneşli"  ise -> yazdır("uçuş")
            değilse        -> yazdır("bekle")
        """
        self.assertEqual(calistir_ve_cikti_al(kod_oklu), "kovan")

    def test_c_nfc_normalizasyonu(self):
        # NFC yazılmış tanım + NFD yazılmış kullanım
        kod = 'değer = 5\n' + unicodedata.normalize("NFD", "yazdır(değer)")
        self.assertEqual(calistir_ve_cikti_al(kod), "5")

    def test_a5_hitap_birligi(self):
        # 'demek istediniz' yerine 'demek istedin' olmalı
        from petek.hata import en_yakin_oner
        oneri = en_yakin_oner("yazdr", ["yazdır"])
        self.assertIn("demek istedin:", oneri)
        self.assertNotIn("demek istediniz", oneri)

    def test_gorev_5_2_indeksleme(self):
        # 1. 0 tabanlı (karar: 2026-12-01): m[0] ilk, m[-1] son, negatif sondan sayar
        kod = """
        m = [10, 20, 30]
        yazdır(m[0])
        yazdır(m[uzunluk(m) - 1])
        yazdır(m[-1])
        yazdır(m[-2])
        """
        self.assertEqual(calistir_ve_cikti_al(kod).splitlines(), ["10", "30", "30", "20"])

        # Metin indeksleme: "merhaba"[0] -> "m"
        self.assertEqual(calistir_ve_cikti_al('yazdır("merhaba"[0])'), "m")
        self.assertEqual(calistir_ve_cikti_al('yazdır("merhaba"[-1])'), "a")

        # 2. m[uzunluk(m)] sınır dışıdır: son geçerli indeks uzunluk - 1
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nyazdır(m[3])")
        self.assertEqual(ctx.exception.mesaj, "İndeks sınırların dışında: 3")
        self.assertEqual(ctx.exception.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

        # 3. Sınır dışı hata ipucu
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nyazdır(m[4])")
        self.assertEqual(ctx.exception.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nyazdır(m[-4])")
        self.assertEqual(ctx.exception.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

        # Boş dizi hata ipucu
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = []\nyazdır(m[0])")
        self.assertEqual(ctx.exception.ipucu, "Dizi boş, hiç eleman yok.")

        # Boş metin hata ipucu
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al('m = ""\nyazdır(m[0])')
        self.assertEqual(ctx.exception.ipucu, "Metin boş")

    def test_gorev_5_2_atama_ve_bilesik_atama(self):
        # 4. Atama ve bileşik atama 0 tabanlıdır
        kod = """
        m = [10, 20, 30]
        m[0] = 5
        m[1] += 1
        yazdır(m)
        """
        self.assertEqual(calistir_ve_cikti_al(kod), "[5, 21, 30]")

        # m[uzunluk] = x hatası
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nm[3] = 5")
        self.assertEqual(ctx.exception.mesaj, "Liste boyutu aşıldı: indeks 3")
        self.assertEqual(ctx.exception.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

        # m[uzunluk] += 1 hatası (önce okunur)
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nm[3] += 1")
        self.assertIn("sınırların dışında: 3", ctx.exception.mesaj)

        # Sınır dışı atama ipucu
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20, 30]\nm[5] = 99")
        self.assertEqual(ctx.exception.ipucu, "Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).")

        # Sözlükte anahtarla atama değişmez
        kod_sozluk = """
        s = {"a": 1}
        s["a"] = 5
        s["b"] = 10
        yazdır(s["a"], s["b"])
        """
        self.assertEqual(calistir_ve_cikti_al(kod_sozluk), "5 10")

    def test_gorev_5_2_dilimleme(self):
        # 5. Dilimleme: iki uç da dahil
        kod = """
        m = [10, 20, 30, 40, 50]
        yazdır(m[1:4])
        yazdır(m[2:])
        yazdır(m[:2])
        yazdır(m[-3:])
        yazdır(m[1:-1])
        yazdır(m[-1::-1])
        yazdır(m[0:5:2])
        yazdır("merhaba"[0:3])
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[20, 30, 40]")
        self.assertEqual(cikti[1], "[30, 40, 50]")
        self.assertEqual(cikti[2], "[10, 20]")
        self.assertEqual(cikti[3], "[30, 40, 50]")
        self.assertEqual(cikti[4], "[20, 30, 40]")
        self.assertEqual(cikti[5], "[50, 40, 30, 20, 10]")
        self.assertEqual(cikti[6], "[10, 30, 50]")
        self.assertEqual(cikti[7], "mer")

        # 0 sınırı geçerlidir (ilk eleman); 0 adımı hatadır
        self.assertEqual(calistir_ve_cikti_al("yazdır([1, 2][0:2], [1, 2][0:1], [1, 2][1::-1])"), "[1, 2] [1] [2, 1]")
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("m = [1, 2][0:2:0]")

        # Sözlükte dilimleme hatası
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al('s = {"a": 1}\nyazdır(s[1:3])')
        self.assertIn("sözlük türünde dilimleme yapılamaz", ctx.exception.mesaj)

        # 6. Eski iki ucu dahil 'm[a .. b]' dilimi (2026-12-01'den önce): kullanıcının yazdığından üretilen
        #    somut öneriyle sözdizimi hatası; sessizce anlam değiştirmez
        from petek.ayristirici import ESKI_DILIM_ILETISI, ESKI_DILIM_GENEL_IPUCU
        for eski, ipucu in (
            ('m = [1, 2, 3]\nyazdır(m[1 .. 2])', "'[1 .. 2]' yerine '[1:3]' yaz."),
            ('m = [1, 2]\nyazdır(m[.. 1])', "'[.. 1]' yerine '[:2]' yaz."),
            ('m = [1, 2]\nyazdır(m[1 ..])', "'[1 ..]' yerine '[1:]' yaz."),
            ('m = [1, 2]\nyazdır(m[0 .. -1])', "'[0 .. -1]' yerine '[0:]' yaz."),
            ('m = [1, 2, 3]\nyazdır(m[-3 .. -2])', "'[-3 .. -2]' yerine '[-3:-1]' yaz."),
            ('m = [1, 2]\nyazdır(m[.. adım -1])', "'[.. adım -1]' yerine '[::-1]' yaz."),
            ('m = [1, 2, 3]\nyazdır(m[2 .. 0 adım -1])', "'[2 .. 0 adım -1]' yerine '[2::-1]' yaz."),
            ('m = [1, 2, 3, 4]\nyazdır(m[0 .. 3 ikişer])', "'[0 .. 3 ikişer]' yerine '[0:4:2]' yaz."),
            ('m = [1, 2, 3]\ni = 0\nyazdır(m[i .. i + 1])', "'[i .. i + 1]' yerine '[i:i + 2]' yaz."),
            ('m = [1, 2, 3]\nyazdır(m[0 .. uzunluk(m) - 1])', "'[0 .. uzunluk(m) - 1]' yerine '[0:uzunluk(m)]' yaz."),
            ('m = [1, 2, 3]\nk = 2\nyazdır(m[0 .. 2 adım k])', ESKI_DILIM_GENEL_IPUCU),
        ):
            with self.assertRaises(SozdizimHatasi) as ctx:
                calistir_ve_cikti_al(eski)
            self.assertEqual(ctx.exception.mesaj, ESKI_DILIM_ILETISI)
            self.assertEqual(ctx.exception.ipucu, ipucu)

        # 7. Çok boyutlu erişimde virgül: yönlendiren ipucu
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al("m = [[1, 2], [3, 4]]\nyazdır(m[1, 0])")
        self.assertEqual(ctx.exception.mesaj, "İndeks erişimini kapatmak için ']' bekleniyordu.")
        self.assertIn("m[1][2]", ctx.exception.ipucu)

    def test_liste_carpimi_kume_kurucuya_yonlendirir(self):
        """'[0] * 3' Python alışkanlığı: hata, kullanıcının değerleriyle küme kurucu önerir (iki Python motoru aynı)."""
        for kod, ornek in (("yazdır([0] * 3)", "[0 her i için 1 .. 3 içinde]"),
                           ('yazdır(4 * [" "])', '[" " her i için 1 .. 4 içinde]'),
                           ("yazdır([[0]] * 2)", "[[0] her i için 1 .. 2 içinde]"),
                           ("yazdır([1, 2] * 2)", "[0 her i için 1 .. 3 içinde]")):
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            self.assertIn("çarpılamaz", ctx.exception.mesaj)
            self.assertEqual(
                ctx.exception.ipucu,
                f"Petek'te liste çarpımı yoktur. Aynı değerle dolu liste için küme kurucu kullan: {ornek} "
                "(her eleman ayrı üretilir); listeleri art arda eklemek için '+' kullan.",
            )
        # İki metnin çarpımında bu ipucu verilmez
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al('yazdır("a" * "b")')
        self.assertIn("sayı(...)", ctx.exception.ipucu)

    def test_gorev_5_2_dongu_ve_yerlesikler(self):
        # 7. Yerleşik ters
        self.assertEqual(calistir_ve_cikti_al("yazdır(ters([1, 2, 3]))"), "[3, 2, 1]")
        self.assertEqual(calistir_ve_cikti_al('yazdır(ters("abc"))'), "cba")
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("ters(123)")

        # 8. İkili döngüde indeks 0'dan başlar (dizi ve metin)
        kod_dizi = """
        liste = ["a", "b", "c"]
        liste içinden her sira, eleman için
            yazdır(sira, eleman)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_dizi).splitlines(), ["0 a", "1 b", "2 c"])

        kod_metin = """
        "xyz" içinden her sira, harf için
            yazdır(sira, harf)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_metin).splitlines(), ["0 x", "1 y", "2 z"])

        # 9. çıkar(dizi, sıra): 0 tabanlı ve varsayılan son eleman (-1)
        kod_cikar = """
        m = [10, 20, 30]
        yazdır(çıkar(m, 0))
        yazdır(çıkar(m))
        yazdır(m)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_cikar).splitlines(), ["10", "30", "[20]"])

        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("m = [10, 20]\nçıkar(m, 2)")
        self.assertEqual(ctx.exception.mesaj, "Geçersiz dizi indeksi: 2")

    def test_gorev_5_3_baglamsal_anahtar_kelimeler(self):
        # 1. Yumuşak kümedeki her kelime için atama + okuma
        for kelime in YUMUSAK_KELIMELER:
            kod = f"{kelime} = 42\nyazdır({kelime})"
            cikti = calistir_ve_cikti_al(kod).strip()
            self.assertEqual(cikti, "42", f"Yumuşak kelime atama/okuma başarısız: {kelime}")

        # 2. işlev f(son, adım) çağrısı
        kod_islev_param = """
        işlev f(son, adım):
            ver son + adım
        yazdır(f(10, 20))
        """
        self.assertEqual(calistir_ve_cikti_al(kod_islev_param).strip(), "30")

        # 3. değişken durum = 1
        kod_degisken_durum = """
        değişken durum = 1
        yazdır(durum)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_degisken_durum).strip(), "1")

        # 4. kalıp alanı görev = "" ve bu.görev erişimi
        kod_kalip = """
        kalıp Proje:
            görev = "ödev"
            işlev oku():
                ver bu.görev
        p = Proje()
        yazdır(p.görev)
        yazdır(p.oku())
        """
        self.assertEqual(calistir_ve_cikti_al(kod_kalip).splitlines(), ["ödev", "ödev"])

        # 5. döngü değişkeni liste içinden her son için
        kod_dongu_var = """
        liste = [100, 200]
        liste içinden her son için:
            yazdır(son)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_dongu_var).splitlines(), ["100", "200"])

        # 6. adım = 2 ardından 1 .. 10 adım adım arası her i için ve m[0:9:adım]
        kod_adim_degisken = """
        adım = 2
        1 .. 5 adım adım arası her i için:
            yazdır(i)
        m = [10, 20, 30, 40, 50, 60, 70, 80, 90]
        yazdır(m[0:9:adım])
        """
        self.assertEqual(
            calistir_ve_cikti_al(kod_adim_degisken).splitlines(),
            ["1", "3", "5", "[10, 30, 50, 70, 90]"]
        )

        # 7. tek başına son hâlâ bloğu kapatır
        kod_tek_son = """
        eğer doğru:
            yazdır("blok_içi")
        """
        self.assertEqual(calistir_ve_cikti_al(kod_tek_son).strip(), "blok_içi")

        # 8. görev topla(a, b) hâlâ işlev tanımıdır
        kod_gorev = """
        görev topla(a, b):
            ver a + b
        yazdır(topla(3, 4))
        """
        self.assertEqual(calistir_ve_cikti_al(kod_gorev).strip(), "7")

        # 9. ver x hâlâ döndürür
        kod_ver = """
        işlev test_ver():
            ver 123
        yazdır(test_ver())
        """
        self.assertEqual(calistir_ve_cikti_al(kod_ver).strip(), "123")

        # 10. arı başlat f(...) ve arı f(...) hâlâ çalışır
        kod_ari = """
        işlev gorev_ari():
            ver "ari_calisti"
        a1 = arı başlat gorev_ari()
        a2 = arı gorev_ari()
        yazdır(a1.bekle())
        yazdır(a2.bekle())
        """
        self.assertEqual(calistir_ve_cikti_al(kod_ari).splitlines(), ["ari_calisti", "ari_calisti"])

        # 11. sert kelime hataları (eğer = 3, doğru = 1, işlev(5) gibi) doğru mesaj ve sütunla
        hatali_kodlar = [
            ("eğer = 3", "eğer", 1, 1),
            ("doğru = 1", "doğru", 1, 1),
            ("işlev(5)", "işlev", 1, 1),
            ("değişken eğer = 1", "eğer", 1, 10),
            ("işlev f(eğer): son", "eğer", 1, 9),
            ("kalıp eğer: son", "eğer", 1, 7),
            ("x = 1 + eğer", "eğer", 1, 9),
            ("x = işlev(5)", "işlev", 1, 5),
            ("eğer doğru ise\n   eğer = 3", "eğer", 2, 4),
        ]
        for kod, kelime, beklenen_satir, beklenen_sutun in hatali_kodlar:
            with self.assertRaises(SozdizimHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            beklenen_mesaj = f"`{kelime}` Petek'in özel bir kelimesi, ad olarak kullanılamaz. Başka bir ad seç (ör. `{kelime}_`)."
            self.assertEqual(ctx.exception.mesaj, beklenen_mesaj, f"Hata mesajı uyuşmuyor: {kod}")
            self.assertEqual(ctx.exception.satir, beklenen_satir, f"Satır uyuşmuyor: {kod}")
            self.assertEqual(ctx.exception.sutun, beklenen_sutun, f"Sütun uyuşmuyor: {kod}")

    def test_dongu_ailesi(self):
        """GÖREV 5-4: Yeni döngü ailesi (kez, olana kadar, sürekli, iken) testleri."""
        # 1. N kez tekrarla
        kod_kez = """
        toplam = 0
        4 kez tekrarla:
            toplam += 2
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_kez).strip(), "8")

        # N döngü başında bir kez hesaplanır
        kod_kez_tek_hesap = """
        n = 3
        toplam = 0
        n kez tekrarla:
            n = 100
            toplam += 1
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_kez_tek_hesap).strip(), "3")

        # 0 kez tekrarla (gövde hiç çalışmaz)
        kod_sifir_kez = """
        calisti = yanlış
        0 kez tekrarla:
            calisti = doğru
        yazdır(calisti)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_sifir_kez).strip(), "yanlış")

        # Negatif kez tekrarla (gövde hiç çalışmaz)
        kod_negatif_kez = """
        calisti = yanlış
        -5 kez tekrarla:
            calisti = doğru
        yazdır(calisti)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_negatif_kez).strip(), "yanlış")

        # Tam sayı olmayan tekrar sayısı hatası: "Tekrar sayısı tam sayı olmalı."
        for hatali_ifade in ["3.5", "'3'", "doğru", "boş"]:
            kod_hata = f"{hatali_ifade} kez tekrarla:\n    yazdır(1)"
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod_hata)
            self.assertIn("Tekrar sayısı tam sayı olmalı.", str(ctx.exception))

        # kez tekrarla: kır ve devam
        kod_kez_kir_devam = """
        sonuc = []
        5 kez tekrarla:
            ekle(sonuc, "tur")
            eğer uzunluk(sonuc) == 2 ise:
                devam
            eğer uzunluk(sonuc) == 3 ise:
                kır
        yazdır(uzunluk(sonuc))
        """
        self.assertEqual(calistir_ve_cikti_al(kod_kez_kir_devam).strip(), "3")

        # 2. <koşul> olana kadar tekrarla
        kod_olana_kadar = """
        sayac = 0
        sayac == 4 olana kadar tekrarla:
            sayac += 1
        yazdır(sayac)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_olana_kadar).strip(), "4")

        # Koşul baştan doğruyken olana kadar tekrarla hiç çalışmaz
        kod_olana_kadar_bastan_dogru = """
        calisti = yanlış
        doğru olana kadar tekrarla:
            calisti = doğru
        yazdır(calisti)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_olana_kadar_bastan_dogru).strip(), "yanlış")

        # olana kadar tekrarla: kır ve devam
        kod_olana_kadar_kir_devam = """
        sayac = 0
        toplam = 0
        sayac == 10 olana kadar tekrarla:
            sayac += 1
            eğer sayac == 2 ise:
                devam
            eğer sayac == 4 ise:
                kır
            toplam += sayac
        yazdır(toplam)
        """
        # sayac=1 -> toplam=1, sayac=2 -> devam, sayac=3 -> toplam=4, sayac=4 -> kır
        self.assertEqual(calistir_ve_cikti_al(kod_olana_kadar_kir_devam).strip(), "4")

        # 3. sürekli tekrarla içinden kır ile çıkış
        kod_surekli_kir = """
        sayac = 0
        sürekli tekrarla:
            sayac += 1
            eğer sayac == 5 ise:
                kır
        yazdır(sayac)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_surekli_kir).strip(), "5")

        # sürekli tekrarla: ASCII surekli ve devam desteği
        kod_surekli_devam = """
        sayac = 0
        toplam = 0
        surekli tekrarla:
            sayac += 1
            eğer sayac == 1 ise:
                devam
            toplam += sayac
            eğer sayac == 3 ise:
                kır
        yazdır(toplam)
        """
        # sayac=1 -> devam, sayac=2 -> toplam=2, sayac=3 -> toplam=5, kır
        self.assertEqual(calistir_ve_cikti_al(kod_surekli_devam).strip(), "5")

        # sürekli tekrarla: döndür ile çıkış
        kod_surekli_dondur = """
        işlev f():
            i = 0
            sürekli tekrarla:
                i += 1
                eğer i == 3 ise:
                    döndür "cikti"
        yazdır(f())
        """
        self.assertEqual(calistir_ve_cikti_al(kod_surekli_dondur).strip(), "cikti")

        # sürekli tekrarla zaman sınırı denetimi (web / güvenli mod)
        kod_sonsuz = "sürekli tekrarla:\n    x = 1"
        c = SozcukCozumleyici(kod_sonsuz, dosya_adi="<test>")
        ast = SozdizimCozumleyici(c.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod_sonsuz).ayristir()
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod_sonsuz, zaman_siniri=0.05)
        with self.assertRaises(ZamanAsimiHatasi):
            y.yorumla(ast)

        # 4. <koşul> iken (yeni sıra) ve iken <koşul> yap (eski sıra)
        kod_iken_yeni = """
        geri = 3
        geri > 0 iken:
            geri -= 1
        yazdır(geri)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_iken_yeni).strip(), "0")

        kod_iken_yeni_yap = """
        geri = 3
        geri > 0 iken yap:
            geri -= 1
        yazdır(geri)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_iken_yeni_yap).strip(), "0")

        kod_iken_eski = """
        geri = 3
        iken geri > 0 yap:
            geri -= 1
        yazdır(geri)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_iken_eski).strip(), "0")

        # iken: kır ve devam
        kod_iken_kir_devam = """
        i = 0
        toplam = 0
        i < 10 iken:
            i += 1
            eğer i == 2 ise:
                devam
            eğer i == 4 ise:
                kır
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_iken_kir_devam).strip(), "4")

        # 5. kez ve tekrarla ad olarak (yumuşak anahtar kelimeler)
        kod_ad_olarak = """
        kez = 3
        tekrarla = 42
        yazdır(kez)
        yazdır(tekrarla)
        işlev f(kez, tekrarla):
            ver kez + tekrarla
        yazdır(f(10, 20))
        """
        self.assertEqual(calistir_ve_cikti_al(kod_ad_olarak).splitlines(), ["3", "42", "30"])

        # 6. REPL çok satırlı blok algılaması (blok_derinligi)
        repl_testleri = [
            ("4 kez tekrarla", 1),
            ("4 kez tekrarla:", 1),
            ("x olana kadar tekrarla", 1),
            ("sürekli tekrarla", 1),
            ("x > 0 iken", 1),
            ("iken x > 0 yap", 1),
            ("1 .. 5 arası her i için", 1),
            ("için i = 1 .. 5", 1),
            ("dene", 1),
            ("dene:", 1),
            ("dene\n    x = 1\nyakala hata", 1),
            ("dene\n    x = 1\nyakala hata:", 1),
            ("x > 3 ise\n    y = 1\ndeğilse", 1),
            ("x > 3 ise\n    y = 1\ndeğilse:", 1),
            ("yakala hata", 0),
            ("değilse", 0),
            ("x göre", 1),
            ("x göre:", 1),
            ("x = 5", 0),
            ("yazdır(123)", 0),
        ]
        for kod, beklenen in repl_testleri:
            self.assertEqual(blok_derinligi(kod), beklenen, f"REPL blok derinliği uyuşmuyor: {kod}")


class TestTurkceEkUyumu(unittest.TestCase):
    """Öneri 5.2: Türkçe ek uyumu testleri."""

    def test_ek_tablosu_sayilar(self):
        """Kullanıcı tablosundaki sayı testlerinin birebir doğrulanması."""
        testler = [
            (5, [("den", "5'ten"), ("de", "5'te"), ("e", "5'e"), ("i", "5'i"), ("in", "5'in"), ("le", "5'le")]),
            (6, [("dan", "6'dan"), ("da", "6'da"), ("ya", "6'ya"), ("yı", "6'yı"), ("nın", "6'nın"), ("yla", "6'yla")]),
            (10, [("dan", "10'dan"), ("a", "10'a"), ("u", "10'u"), ("un", "10'un")]),
            (3, [("ten", "3'ten"), ("e", "3'e"), ("ü", "3'ü"), ("ün", "3'ün")]),
            (2, [("den", "2'den"), ("ye", "2'ye"), ("yi", "2'yi"), ("nin", "2'nin")]),
            (4, [("ten", "4'ten"), ("e", "4'e"), ("ü", "4'ü"), ("ün", "4'ün")]),
            (9, [("dan", "9'dan"), ("a", "9'a"), ("u", "9'u")]),
            (40, [("tan", "40'tan")]),
            (60, [("tan", "60'tan")]),
            (70, [("ten", "70'ten")]),
            (80, [("den", "80'den")]),
            (90, [("dan", "90'dan")]),
            (100, [("den", "100'den")]),
            (1000, [("den", "1000'den")]),
            (1500, [("den", "1500'den")]),
            (0, [("dan", "0'dan"), ("a", "0'a")]),
            (3.5, [("ten", "3.5'ten")]),
        ]
        for sayi, ek_listesi in testler:
            for girilen_ek, beklenen in ek_listesi:
                # 1. ek(sayi, ek) fonksiyonu ile
                kod = f"yazdır(ek({sayi}, '{girilen_ek}'))"
                cikti = calistir_ve_cikti_al(kod).strip()
                self.assertEqual(cikti, beklenen, f"ek({sayi}, '{girilen_ek}') -> {cikti} != {beklenen}")

                # 2. Metin içi kısayol {sayi:ek} ile
                kod_metin = f"yazdır(\"{{{sayi}:{girilen_ek}}}\")"
                cikti_metin = calistir_ve_cikti_al(kod_metin).strip()
                self.assertEqual(cikti_metin, beklenen, f"{{{sayi}:{girilen_ek}}} -> {cikti_metin} != {beklenen}")

    def test_ek_tablosu_ozel_adlar_ve_kelimeler(self):
        """Kullanıcı tablosundaki ad ve sözcük testlerinin doğrulanması."""
        testler = [
            ("Ankara", [("de", "Ankara'da"), ("den", "Ankara'dan"), ("e", "Ankara'ya"), ("i", "Ankara'yı"), ("in", "Ankara'nın")]),
            ("İzmir", [("de", "İzmir'de"), ("den", "İzmir'den"), ("e", "İzmir'e"), ("i", "İzmir'i"), ("in", "İzmir'in")]),
            ("Zeynep", [("de", "Zeynep'te"), ("e", "Zeynep'e"), ("i", "Zeynep'i")]),
            ("Burak", [("de", "Burak'ta"), ("e", "Burak'a"), ("i", "Burak'ı")]),
            ("Ali", [("e", "Ali'ye"), ("i", "Ali'yi"), ("in", "Ali'nin"), ("le", "Ali'yle")]),
            ("elma", [("den", "elmadan"), ("i", "elmayı"), ("ler", "elmalar")]),
            ("kitap", [("den", "kitaptan"), ("ler", "kitaplar")]),
        ]
        for sozcuk, ek_listesi in testler:
            for girilen_ek, beklenen in ek_listesi:
                kod = f"s = '{sozcuk}'\nyazdır(ek(s, '{girilen_ek}'))"
                cikti = calistir_ve_cikti_al(kod).strip()
                self.assertEqual(cikti, beklenen, f"ek('{sozcuk}', '{girilen_ek}') -> {cikti} != {beklenen}")

                kod_metin = f"s = '{sozcuk}'\nyazdır(\"{{s:{girilen_ek}}}\")"
                cikti_metin = calistir_ve_cikti_al(kod_metin).strip()
                self.assertEqual(cikti_metin, beklenen, f"{{'{sozcuk}':{girilen_ek}}} -> {cikti_metin} != {beklenen}")

    def test_metin_ici_ek_ifadeleri(self):
        """Metin içi {ifade:ek} kullanımları ve iç içe ifadeler."""
        kod1 = """
        n = 5
        yazdır("{n:den} büyük")
        """
        self.assertEqual(calistir_ve_cikti_al(kod1).strip(), "5'ten büyük")

        kod2 = """
        m = [5, 10]
        yazdır("{m[0]:e}")
        """
        self.assertEqual(calistir_ve_cikti_al(kod2).strip(), "5'e")

        # Ek ayracı olmayan ':' içeren sözlük ifadesi bozulmamalı
        kod3 = r'''
        yazdır("{ {\"a\": 1}[\"a\"] }")
        '''
        self.assertEqual(calistir_ve_cikti_al(kod3).strip(), "1")

        kod3_tek_tirnak = """
        yazdır('{ {"a": 1}["a"] }')
        """
        self.assertEqual(calistir_ve_cikti_al(kod3_tek_tirnak).strip(), "1")

        # Kaçışların korunması
        kod4 = r"""
        n = 5
        yazdır("\{ {n:den} \}")
        yazdır("{{ {n:de} }}")
        """
        cikti4 = calistir_ve_cikti_al(kod4).splitlines()
        self.assertEqual(cikti4[0], "{ 5'ten }")
        self.assertEqual(cikti4[1], "{ 5'te }")

    def test_taninmayan_ek_hatasi(self):
        """Tanınmayan ek girildiğinde verilen hata ve ipucu."""
        kod = "ek(5, 'xyz')"
        try:
            calistir_ve_cikti_al(kod)
            self.fail("Tanınmayan ek için CalismaZamaniHatasi bekleniyordu.")
        except CalismaZamaniHatasi as h:
            self.assertIn("'xyz' tanınan bir ek değil", str(h))
            self.assertIn("Kullanılabilecek ekler: den, de, e, i, in, le, ler", h.ipucu)

        kod2 = 'n = 5\nyazdır("{n:xyz}")'
        try:
            calistir_ve_cikti_al(kod2)
            self.fail("Tanınmayan ek için CalismaZamaniHatasi bekleniyordu.")
        except CalismaZamaniHatasi as h:
            self.assertIn("'xyz' tanınan bir ek değil", str(h))


class TestAdliArgumanlarVeKendiligindenKurucu(unittest.TestCase):
    """GÖREV 5-6: Adlı argümanlar ve kendiliğinden kurucu (Öneri 5.4) testleri."""

    def test_cagrida_adli_arguman_temel_ve_farkli_islev_kelimeleri(self):
        """Kullanıcı işlevlerinde farklı tanım kelimeleriyle adlı argüman kullanımı."""
        kod = """
        işlev topla1(a, b = 10)
            döndür a + b
        görev topla2(a, b = 10)
            döndür a + b
        fonksiyon topla3(a, b = 10)
            döndür a + b
        eylem topla4(a, b = 10)
            döndür a + b

        yazdır(topla1(5, b: 20))
        yazdır(topla1(b: 30, a: 2))
        yazdır(topla2(a: 7))
        yazdır(topla3(b: 15, a: 3))
        yazdır(topla4(a: 4, b: 6))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["25", "32", "17", "18", "10"])

    def test_isimsiz_islevlerde_adli_arguman(self):
        """İsimsiz işlevlerde (=>) adlı argüman ve varsayılan değer."""
        kod = """
        f = (x, y = 10) => x * y
        yazdır(f(3))
        yazdır(f(x: 4, y: 5))
        yazdır(f(y: 2, x: 7))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["30", "20", "14"])

    def test_sozluk_ve_dilim_ve_ek_etkilenmez(self):
        """ad: değer sözdiziminin sözlükleri, dilimleri ve {ifade:ek} biçimini etkilememesi."""
        kod = """
        s = {"ad": "Ali", "yas": 25}
        yazdır(s["ad"])
        d = [10, 20, 30, 40]
        yazdır(d[1:3])
        n = 5
        yazdır("{n:den} büyük")
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["Ali", "[20, 30]", "5'ten büyük"])

    def test_varsayilan_deger_her_cagrida_yeniden_hesaplanir(self):
        """Python değiştirilebilir varsayılan tuzağının olmaması: liste = [] her çağrıda tazedir."""
        kod = """
        işlev ekle_ve_ver(x, liste = [])
            ekle(liste, x)
            döndür liste

        yazdır(ekle_ve_ver(1))
        yazdır(ekle_ve_ver(2))
        yazdır(ekle_ve_ver(3))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["[1]", "[2]", "[3]"])

    def test_tanimda_varsayilanli_varsayilansiz_sirasi_hatasi(self):
        """Varsayılanlı parametreden sonra varsayılansız parametre gelirse Türkçe sözdizim hatası."""
        kod = """
        işlev hatali(a = 1, b)
            döndür a + b
        """
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("Varsayılan değeri olan parametrelerden sonra varsayılan değeri olmayan parametre ('b') gelemez", ctx.exception.mesaj)
        self.assertIn("sonuna yazmalısın", ctx.exception.ipucu)

    def test_ascii_katlama(self):
        """Ad eşleştirmede Türkçe karakterlerin ASCII'ye katlanması (unvan: -> ünvan)."""
        kod = """
        işlev kaydet(isim, ünvan = "Usta", şehir = "Konya")
            döndür isim + " - " + ünvan + " - " + şehir

        yazdır(kaydet("Ahmet", unvan: "Mühendis", sehir: "Ankara"))
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "Ahmet - Mühendis - Ankara")

    def test_yerlesikler_adli_argumanlar(self):
        """Yerleşik işlevlerin (sırala, aralık, json_metin, böl, birleştir, yuvarla, çıkar, rastgele) adla çağrılması."""
        kod = """
        # 1. sırala
        yazdır(sırala([3, 1, 2], ters: doğru))

        # 2. aralık
        yazdır(aralık(1, 5, adım: 2))
        yazdır(aralık(1, 5, adim: 2))

        # 3. json_metin
        değişken j = json_metin({"sayi": 42}, girinti: boş)
        yazdır(j)

        # 4. böl
        yazdır(böl("karpuz,kavun,incir", ayraç: ","))
        yazdır(böl("karpuz,kavun,incir", ayrac: ","))

        # 5. birleştir
        yazdır(birleştir(["a", "b", "c"], ayraç: "-"))

        # 6. yuvarla
        yazdır(yuvarla(3.14159, basamak: 2))

        # 7. çıkar
        d = [10, 20, 30]
        yazdır(çıkar(d, sıra: 1))
        yazdır(d)

        # 8. rastgele
        yazdır(rastgele(alt: 7, üst: 7))
        yazdır(rastgele(ust: 9, alt: 9))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[3, 2, 1]")
        self.assertEqual(cikti[1], "[1, 3, 5]")
        self.assertEqual(cikti[2], "[1, 3, 5]")
        self.assertIn('"sayi": 42', cikti[3])
        self.assertEqual(cikti[4], '["karpuz", "kavun", "incir"]')
        self.assertEqual(cikti[5], '["karpuz", "kavun", "incir"]')
        self.assertEqual(cikti[6], "a-b-c")
        self.assertEqual(cikti[7], "3.14")
        self.assertEqual(cikti[8], "20")
        self.assertEqual(cikti[9], "[10, 30]")
        self.assertEqual(cikti[10], "7")
        self.assertEqual(cikti[11], "9")

    def test_kendiliginden_kurucu_uc_kullanim(self):
        """Kendiliğinden kurucu: Nokta(3, 4), Nokta(x: 3, y: 4), Nokta(y: 4)."""
        kod = """
        kalıp Nokta:
            x = 0
            y = 0

        p1 = Nokta(3, 4)
        yazdır(p1.x, p1.y)

        p2 = Nokta(x: 3, y: 4)
        yazdır(p2.x, p2.y)

        p3 = Nokta(y: 4)
        yazdır(p3.x, p3.y)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["3 4", "3 4", "0 4"])

    def test_tanimli_kurucu_ve_adli_arguman(self):
        """Kalıpta kur tanımlıysa onun kullanılması ve adlı argüman kabul etmesi."""
        kod = """
        kalıp Kovan:
            bal = 0
            sahip = ""
            işlev kur(bu, bal, sahip = "Bilinmiyor")
                bu.bal = bal
                bu.sahip = sahip

        k1 = Kovan(50, sahip: "Ali")
        yazdır(k1.bal, k1.sahip)

        k2 = Kovan(bal: 100)
        yazdır(k2.bal, k2.sahip)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti, ["50 Ali", "100 Bilinmiyor"])

    def test_kendiliginden_kurucu_fazla_arguman_hatasi(self):
        """Kendiliğinden kurucuda fazla argüman verilince Türkçe hata."""
        kod = """
        kalıp Nokta:
            x = 0
            y = 0
        Nokta(1, 2, 3)
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("'Nokta' kalıbı en fazla 2 parametre kabul ediyor, ancak 3 verildi", ctx.exception.mesaj)
        self.assertIn("Parametreler: x, y", ctx.exception.ipucu)

    def test_hata_bilinmeyen_ad_ve_benzer_oneri(self):
        """Bilinmeyen ad hatası, parametre listesi ve benzer ad önerisi."""
        kod = """
        işlev selamla(isim, ünvan = "")
            boş
        selamla(isim: "Ali", unvn: "Dr.")
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("'selamla' işlevinin 'unvn' adlı bir parametresi yok", ctx.exception.mesaj)
        self.assertIn("Parametreler: isim, ünvan", ctx.exception.ipucu)
        self.assertIn("ünvan", ctx.exception.ipucu)

    def test_hata_ayni_parametreye_iki_deger(self):
        """Aynı parametreye birden fazla değer verilmesi hatası."""
        kod = """
        işlev selamla(isim, ünvan = "")
            boş
        selamla("Ali", isim: "Veli")
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("'selamla' işlevinin 'isim' parametresine birden fazla değer verildi", ctx.exception.mesaj)
        self.assertIn("Parametreler: isim, ünvan", ctx.exception.ipucu)

    def test_hata_adlidon_sonra_konumsal_arguman(self):
        """Adlı argümandan sonra konumsal argüman gelirse sözdizim hatası."""
        kod = """
        işlev selamla(isim, ünvan = "")
            boş
        selamla(ünvan: "Dr.", "Ali")
        """
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("Adlı argümanlardan sonra konumsal argüman gelemez", ctx.exception.mesaj)
        self.assertIn("önce yazmalısın", ctx.exception.ipucu)

    def test_hata_eksik_zorunlu_parametre(self):
        """Zorunlu bir parametreye değer verilmezse Türkçe hata."""
        kod = """
        işlev selamla(isim, ünvan = "")
            boş
        selamla()
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("'isim' parametresine değer verilmedi", ctx.exception.mesaj)
        self.assertIn("selamla", ctx.exception.ipucu)

    def test_boru_hatti_ile_adli_arguman(self):
        """Boru hattı (->) ilk konumsal argümanı vermeye devam eder: notlar -> sırala(ters: doğru)."""
        kod = """
        değişken notlar = [45, 90, 72, 30, 88]
        değişken sonuc = notlar -> sırala(ters: doğru)
        yazdır(sonuc)

        # Metin bölme boru hattı
        değişken kelimeler = "elma,armut,muz" -> böl(ayraç: ",")
        yazdır(kelimeler)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[90, 88, 72, 45, 30]")
        self.assertEqual(cikti[1], '["elma", "armut", "muz"]')

    def test_gorev_5_7_ondalik_ve_decimal(self):
        """0.1 + 0.2 == 0.3 doğru ve yazdır(0.1 + 0.2) -> 0.3."""
        kod = """
        yazdır(0.1 + 0.2 == 0.3)
        yazdır(0.1 + 0.2)
        yazdır(0.1 + 0.7)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "doğru")
        self.assertEqual(cikti[1], "0.3")
        self.assertEqual(cikti[2], "0.8")

    def test_gorev_5_7_bolme(self):
        """Bölme: tam bölünüyorsa int (10 / 2 -> 5), değilse Decimal (7 / 2 -> 3.5)."""
        kod = """
        yazdır(10 / 2)
        yazdır(7 / 2)
        yazdır(6 / 3)
        yazdır(1 / 4)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "5")
        self.assertEqual(cikti[1], "3.5")
        self.assertEqual(cikti[2], "2")
        self.assertEqual(cikti[3], "0.25")

    def test_gorev_5_7_gosterim_kurallari(self):
        """En çok 15 anlamlı basamak, sondaki sıfırlar atılır, tam değerli ondalık tam sayı gibi görünür; bilimsel gösterim yok."""
        kod = """
        yazdır(2.50)
        yazdır(3.0)
        yazdır(1 / 3)
        yazdır((1 / 3) * 3)
        yazdır(metin(2.50))
        yazdır(metin(3.0))
        yazdır("{3.0}")
        yazdır(10000000000000000000.0)
        yazdır(0.00000000000000000001)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "2.5")
        self.assertEqual(cikti[1], "3")
        self.assertEqual(cikti[2], "0.333333333333333")
        self.assertEqual(cikti[3], "1")
        self.assertEqual(cikti[4], "2.5")
        self.assertEqual(cikti[5], "3")
        self.assertEqual(cikti[6], "3")
        self.assertNotIn("E", cikti[7])
        self.assertNotIn("e", cikti[7])
        self.assertNotIn("E", cikti[8])
        self.assertNotIn("e", cikti[8])

    def test_gorev_5_7_taban_bolme_ve_mod(self):
        """// ve % taban bölme ve bölenle aynı işaretli kalan kuralını ondalıkta da uygular."""
        kod = """
        yazdır(-7 // 2)
        yazdır(-7 % 2)
        yazdır(-7.5 // 2)
        yazdır(-7.5 % 2)
        yazdır(7.5 // 2)
        yazdır(7.5 % 2)
        yazdır(7.5 // -2)
        yazdır(7.5 % -2)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "-4")
        self.assertEqual(cikti[1], "1")
        self.assertEqual(cikti[2], "-4")
        self.assertEqual(cikti[3], "0.5")
        self.assertEqual(cikti[4], "3")
        self.assertEqual(cikti[5], "1.5")
        self.assertEqual(cikti[6], "-4")
        self.assertEqual(cikti[7], "-0.5")

    def test_gorev_5_7_us_alma(self):
        """** negatif ve kesirli üslerde float değil Decimal sonuç üretir."""
        kod = """
        yazdır(2 ** 3)
        yazdır(2 ** -1)
        yazdır(4 ** 0.5)
        yazdır(2 ** -2)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "8")
        self.assertEqual(cikti[1], "0.5")
        self.assertEqual(cikti[2], "2")
        self.assertEqual(cikti[3], "0.25")

        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("yazdır((-4) ** 0.5)")

    def test_gorev_5_7_float_sizmamali(self):
        """Hiçbir dahili işlem veya işlevden ortama float sızmaz."""
        from decimal import Decimal
        kod = """
        s1 = sayı("3.5")
        j1 = json_çöz(json_metin({"a": 3.5}))
        zd = zaman_damgası()
        k1 = karekök(2)
        k2 = karekök(4)
        sn = sinüs(30)
        ks = kosinüs(60)
        tn = tanjant(45)
        tb = taban(3.7)
        tv = tavan(3.2)
        mt1 = mutlak(-3.5)
        mt2 = mutlak(-5)
        rg = rastgele(1, 10)
        bekle(0.001)
        git(10.5, 20.5)
        km = konum()
        ac = açı()
        jm = json_metin({"sayi": 3.5})
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=kod).ayristir()
        yorumlayici = Yorumlayici(dosya_adi="<test>", kaynak_kod=kod)
        yorumlayici.yorumla(ast)
        ortam = yorumlayici.ortam

        self.assertIsInstance(ortam.getir("s1"), Decimal)
        self.assertIsInstance(ortam.getir("j1")["a"], Decimal)
        self.assertIsInstance(ortam.getir("zd"), Decimal)
        self.assertIsInstance(ortam.getir("k1"), Decimal)
        self.assertIsInstance(ortam.getir("k2"), int)
        self.assertIsInstance(ortam.getir("sn"), Decimal)
        self.assertIsInstance(ortam.getir("ks"), Decimal)
        self.assertIsInstance(ortam.getir("tn"), Decimal)
        self.assertIsInstance(ortam.getir("tb"), int)
        self.assertIsInstance(ortam.getir("tv"), int)
        self.assertIsInstance(ortam.getir("mt1"), Decimal)
        self.assertIsInstance(ortam.getir("mt2"), int)
        self.assertIsInstance(ortam.getir("rg"), int)
        km = ortam.getir("km")
        self.assertTrue(all(isinstance(x, (int, Decimal)) for x in km))
        self.assertIsInstance(ortam.getir("ac"), (int, Decimal))
        self.assertIn('"sayi": 3.5', ortam.getir("jm"))

        # Karışık int/Decimal karşılaştırma ve sırala
        kod2 = """
        yazdır(3 > 2.5)
        yazdır(2.0 == 2)
        yazdır(sırala([3, 1.5, 2, 0.5]))
        """
        cikti2 = calistir_ve_cikti_al(kod2).splitlines()
        self.assertEqual(cikti2[0], "doğru")
        self.assertEqual(cikti2[1], "doğru")
        self.assertEqual(cikti2[2], "[0.5, 1.5, 2, 3]")

    def test_gorev_5_7_tam_sayi_bekleyen_yerler(self):
        """İndeks, dilim, aralık, kez tekrarla vb. tam değerli Decimal kabul eder; aksi halde hata verir."""
        kod = """
        değişken dizi = ["a", "b", "c", "d"]
        yazdır(dizi[1.0])
        yazdır(dizi[0.0:3.0])
        yazdır(aralık(1.0, 3.0))
        toplam = 0
        2.0 kez tekrarla:
            toplam += 1
        yazdır(toplam)
        yazdır("x" * 3.0)
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "b")
        self.assertEqual(cikti[1], '["a", "b", "c"]')
        self.assertEqual(cikti[2], "[1, 2, 3]")
        self.assertEqual(cikti[3], "2")
        self.assertEqual(cikti[4], "xxx")

        # Geçersiz ondalıklar
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('dizi = [1, 2]; yazdır(dizi[1.5])')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('dizi = [1, 2]; yazdır(dizi[1.5:3])')
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("1.5 kez tekrarla:\n    yazdır(1)")
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('yazdır(aralık(1.5, 3))')

    def test_gorev_5_7_okul_yuvarlamasi(self):
        """yuvarla ROUND_HALF_UP uygular: 2.5 -> 3, -2.5 -> -3, 3.14159, 2 -> 3.14."""
        kod = """
        yazdır(yuvarla(2.5))
        yazdır(yuvarla(-2.5))
        yazdır(yuvarla(3.14159, 2))
        yazdır(yuvarla(2.500))
        yazdır(yuvarla(1.2345, 3))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "3")
        self.assertEqual(cikti[1], "-3")
        self.assertEqual(cikti[2], "3.14")
        self.assertEqual(cikti[3], "3")
        self.assertEqual(cikti[4], "1.235")

    def test_gorev_5_7_sayi_ve_sayi_oku(self):
        """sayı('3,5') ve sayı_oku davranışı."""
        kod = """
        yazdır(sayı("3,5"))
        yazdır(sayı("42"))
        yazdır(sayı("3.5"))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "3.5")
        self.assertEqual(cikti[1], "42")
        self.assertEqual(cikti[2], "3.5")

        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al('sayı("1,2,3")')

        # sayı_oku stdin simülasyonu: geçersiz girdi -> geçerli girdi
        eski_stdin = sys.stdin
        eski_stdout = sys.stdout
        try:
            sys.stdin = io.StringIO("abc\n3,5\n")
            f = io.StringIO()
            sys.stdout = f
            from petek.yerlesik import yerlesik_sayi_oku
            sonuc = yerlesik_sayi_oku("Lütfen girin: ")
            self.assertEqual(str(sonuc), "3.5")
            self.assertIn("🍯 Lütfen bir sayı yaz", f.getvalue())
        finally:
            sys.stdin = eski_stdin
            sys.stdout = eski_stdout

        # sayı_oku EOF durumu sonsuz döngüye girmez, Türkçe hata fırlatır
        try:
            sys.stdin = io.StringIO("")
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                from petek.yerlesik import yerlesik_sayi_oku
                yerlesik_sayi_oku()
            self.assertIn("Girdi akışı kapandı", ctx.exception.mesaj)
        finally:
            sys.stdin = eski_stdin

        # Web güvenli modda sayı_oku kapalıdır
        yorumlayici_guvenli = Yorumlayici(guvenli_mod=True)
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            yorumlayici_guvenli.ortam.getir("sayı_oku")()
        self.assertIn("güvenlik", ctx.exception.mesaj)

    def test_gorev_5_7_tur_fonksiyonu(self):
        """tür() çıktısı hem int hem Decimal için 'sayı'dır."""
        kod = """
        yazdır(tür(42))
        yazdır(tür(3.5))
        yazdır(tür(0.1 + 0.2))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "sayı")
        self.assertEqual(cikti[1], "sayı")
        self.assertEqual(cikti[2], "sayı")

    def test_gorev_5_7_cizim_ondalik(self):
        """Çizim işlevleri ondalık girdi alır ve float sızdırmaz."""
        kod = """
        kullan "cizim"
        çizim_temizle()
        yazdır(ileri(50.5))
        yazdır(sağa_dön(22.5))
        yazdır(sola_dön(10))
        yazdır(tür(geri(0.5)[1]))
        yazdır(tür(petek_çiz(40.5)[1]))
        """
        cikti = calistir_ve_cikti_al(kod).splitlines()
        self.assertEqual(cikti[0], "[0, 50.5]")
        self.assertEqual(cikti[1], "67.5")
        self.assertEqual(cikti[2], "77.5")
        self.assertEqual(cikti[3], "sayı")
        self.assertEqual(cikti[4], "sayı")

    def test_surum_numarasi(self):
        """Petek sürümünün 0.8.0 olduğunu doğrular."""
        import petek
        from petek import kabuk
        self.assertEqual(petek.__version__, "0.8.0")
        self.assertEqual(kabuk.SURUM, "0.8.0")

    def test_dongu_yap_iki_nokta_birlikte(self):
        """GÖREV 6-1b: Döngülerde 'yap:' birlikte kullanımı testleri."""
        # 1. Aralık döngüsü biçim 1: için i = 1 .. 3 yap:
        kod1 = """
        toplam = 0
        için i = 1 .. 3 yap:
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod1), "6")

        # 2. Aralık döngüsü biçim 2: 1 .. 3 arası her i için yap:
        kod2 = """
        toplam = 0
        1 .. 3 arası her i için yap:
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod2), "6")

        # 3. Dizi döngüsü biçim 1: dizi içinden her eleman için yap:
        kod3 = """
        toplam = 0
        [10, 20, 30] içinden her x için yap:
            toplam += x
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod3), "60")

        # 4. Dizi döngüsü biçim 2: her eleman içinde dizi yap:
        kod4 = """
        toplam = 0
        her x içinde [10, 20, 30] yap:
            toplam += x
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod4), "60")

        # 5. İken döngüsü: iken x > 0 yap:
        kod5 = """
        x = 3
        toplam = 0
        iken x > 0 yap:
            toplam += x
            x -= 1
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod5), "6")

    def test_dongu_disi_kir_ve_devam(self):
        """GÖREV 6-1b: Döngü dışı kır ve devam ayrıştırma hatası ve doğru sütun testleri."""
        # En dış düzeyde kır (1. satır, 1. sütun)
        kod_kir_1 = "kır"
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_kir_1)
        self.assertEqual(ctx.exception.mesaj, "`kır` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 1)
        self.assertEqual(ctx.exception.sutun, 1)

        # Döngüsüz blokta kır (2. satır, 5. sütun)
        kod_kir_5 = "eğer doğru ise\n    kır"
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_kir_5)
        self.assertEqual(ctx.exception.mesaj, "`kır` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 2)
        self.assertEqual(ctx.exception.sutun, 5)

        # En dış düzeyde devam (1. satır, 1. sütun)
        kod_devam_1 = "devam"
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_devam_1)
        self.assertEqual(ctx.exception.mesaj, "`devam` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 1)
        self.assertEqual(ctx.exception.sutun, 1)

        # Döngüsüz blokta devam (2. satır, 7. sütun)
        kod_devam_7 = "eğer doğru ise\n      devam"
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_devam_7)
        self.assertEqual(ctx.exception.mesaj, "`devam` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 2)
        self.assertEqual(ctx.exception.sutun, 7)

        # Döngü içindeki bir işlevde döngü dışı kır -> hata
        kod_islev_kir = """
        1 .. 3 arası her i için:
            işlev f():
                kır
            f()
        """
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_islev_kir)
        self.assertEqual(ctx.exception.mesaj, "`kır` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 4)
        self.assertEqual(ctx.exception.sutun, 9)

        # Döngü içindeki bir kalıp/hücrede döngü dışı kır -> hata
        kod_kalip_kir = """
        1 .. 3 arası her i için:
            kalıp Kovan:
                işlev metot():
                    kır
        """
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_kalip_kir)
        self.assertEqual(ctx.exception.mesaj, "`kır` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 5)
        self.assertEqual(ctx.exception.sutun, 13)

        # Döngü dışındaki eğer bloğunda kır -> hata
        kod_eger_kir = """
        eğer doğru ise:
            kır
        """
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod_eger_kir)
        self.assertEqual(ctx.exception.mesaj, "`kır` yalnızca bir döngünün içinde kullanılabilir.")
        self.assertEqual(ctx.exception.satir, 3)
        self.assertEqual(ctx.exception.sutun, 5)

    def test_dongu_ici_kir_ve_devam_gecerli(self):
        """GÖREV 6-1b: Döngü içi kır/devam ve blok içi kır geçerlilik testleri."""
        # 1. Döngü içindeki eğer bloğunda kır geçerli
        kod_eger = """
        toplam = 0
        1 .. 5 arası her i için:
            eğer i == 3 ise:
                kır
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_eger), "3")

        # 2. Döngü içindeki seç bloğunda kır geçerli
        kod_sec = """
        toplam = 0
        1 .. 5 arası her i için:
            seç i:
                durum 3:
                    kır
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_sec), "3")

        # 3. Döngü içindeki dene bloğunda kır geçerli
        kod_dene = """
        toplam = 0
        1 .. 5 arası her i için:
            dene:
                eğer i == 3 ise:
                    kır
            yakala h:
                yazdır(h)
            toplam += i
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod_dene), "3")

        # 4. Altı döngü biçiminin her birinin içinde kır geçerli:
        # Biçim 1: aralik_dongusu_1
        kod_b1 = "toplam = 0\niçin i = 1 .. 10:\n    eğer i == 4 ise:\n        kır\n    toplam += i\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b1), "6")

        # Biçim 2: aralik_dongusu_2
        kod_b2 = "toplam = 0\n1 .. 10 arası her i için:\n    eğer i == 4 ise:\n        kır\n    toplam += i\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b2), "6")

        # Biçim 3: dizi_dongusu_1
        kod_b3 = "toplam = 0\n[1, 2, 3, 4, 5] içinden her x için:\n    eğer x == 4 ise:\n        kır\n    toplam += x\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b3), "6")

        # Biçim 4: dizi_dongusu_2
        kod_b4 = "toplam = 0\nher x içinde [1, 2, 3, 4, 5]:\n    eğer x == 4 ise:\n        kır\n    toplam += x\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b4), "6")

        # Biçim 5: iken_dongusu (önde ve sonda iken)
        kod_b5_on = "x = 1\niken doğru:\n    eğer x == 4 ise:\n        kır\n    x += 1\nyazdır(x)"
        self.assertEqual(calistir_ve_cikti_al(kod_b5_on), "4")

        kod_b5_son = "x = 1\ndoğru iken:\n    eğer x == 4 ise:\n        kır\n    x += 1\nyazdır(x)"
        self.assertEqual(calistir_ve_cikti_al(kod_b5_son), "4")

        # Biçim 6: tekrar_dongusu (kez, olana kadar, sürekli)
        kod_b6_kez = "toplam = 0\n10 kez tekrarla:\n    toplam += 1\n    eğer toplam == 3 ise:\n        kır\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b6_kez), "3")

        kod_b6_olana = "toplam = 0\nyanlış olana kadar tekrarla:\n    toplam += 1\n    eğer toplam == 3 ise:\n        kır\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b6_olana), "3")

        kod_b6_surekli = "toplam = 0\nsürekli tekrarla:\n    toplam += 1\n    eğer toplam == 3 ise:\n        kır\nyazdır(toplam)"
        self.assertEqual(calistir_ve_cikti_al(kod_b6_surekli), "3")

        # Döngü içindeki işlevin kendi döngüsü içinde kır geçerli
        kod_islev_ic_dongu = """
        1 .. 2 arası her i için:
            işlev topla_uc():
                s = 0
                1 .. 10 arası her j için:
                    eğer j == 4 ise:
                        kır
                    s += j
                döndür s
            yazdır(topla_uc())
            kır
        """
        self.assertEqual(calistir_ve_cikti_al(kod_islev_ic_dongu), "6")

    def test_sonda_iken_dongusu(self):
        """GÖREV 6-1b: Sonda iken (<koşul> iken:) döngüsü bağımsız birim testleri."""
        # Temel 'x > 0 iken:' kullanımı
        kod1 = """
        x = 5
        toplam = 0
        x > 0 iken:
            toplam += x
            x -= 1
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod1), "15")

        # 'x > 0 iken yap:' kullanımı
        kod2 = """
        x = 3
        sonuc = []
        x > 0 iken yap:
            ekle(sonuc, x)
            x -= 1
        yazdır(sonuc)
        """
        self.assertEqual(calistir_ve_cikti_al(kod2), "[3, 2, 1]")

        # 'x > 0 iken yap' (iki noktasız) kullanımı
        kod3 = """
        x = 3
        toplam = 0
        x > 0 iken yap
            toplam += x
            x -= 1
        yazdır(toplam)
        """
        self.assertEqual(calistir_ve_cikti_al(kod3), "6")

        # Başlangıçta koşul yanlışsa gövde hiç çalışmaz
        kod4 = """
        calisti = yanlış
        yanlış iken:
            calisti = doğru
        yazdır(calisti)
        """
        self.assertEqual(calistir_ve_cikti_al(kod4), "yanlış")

        # Sonda iken içinde kır ve devam
        kod5 = """
        x = 0
        sonuc = []
        x < 6 iken:
            x += 1
            eğer x == 2 ise:
                devam
            eğer x == 5 ise:
                kır
            ekle(sonuc, x)
        yazdır(sonuc)
        """
        self.assertEqual(calistir_ve_cikti_al(kod5), "[1, 3, 4]")


class TestCalismaModulu(unittest.TestCase):
    """calisma.py modülünün saf çalışma zamanı işlevlerini doğrudan test eder."""

    def test_islem(self):
        from petek.calisma import islem
        from decimal import Decimal
        # Başarılı durumlar
        self.assertEqual(islem(2, '+', 3), 5)
        self.assertEqual(islem(Decimal("2.5"), '+', Decimal("1.5")), Decimal("4.0"))
        self.assertEqual(islem("merhaba ", '+', "dünya"), "merhaba dünya")
        self.assertEqual(islem([1, 2], '+', [3, 4]), [1, 2, 3, 4])
        self.assertEqual(islem(10, '-', 4), 6)
        self.assertEqual(islem(3, '*', 4), 12)
        self.assertEqual(islem("a", '*', 3), "aaa")
        self.assertEqual(islem(10, '/', 2), 5)
        self.assertEqual(islem(7, '//', 2), 3)
        self.assertEqual(islem(7, '%', 3), 1)
        self.assertEqual(islem(2, '**', 3), 8)
        self.assertTrue(islem(5, '==', 5))
        self.assertTrue(islem(5, '!=', 6))
        self.assertTrue(islem(3, '<', 5))
        self.assertTrue(islem("ç", '>', "c"))

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):
            islem(5, '/', 0)
        with self.assertRaises(CalismaZamaniHatasi):
            islem(5, '//', 0)
        with self.assertRaises(CalismaZamaniHatasi):
            islem(5, '%', 0)
        with self.assertRaises(CalismaZamaniHatasi):
            islem("metin", '+', 5)
        with self.assertRaises(CalismaZamaniHatasi):
            islem(5, '+', "metin")
        with self.assertRaises(CalismaZamaniHatasi):
            islem("metin", '-', 5)
        with self.assertRaises(CalismaZamaniHatasi):
            islem(5, '<', "metin")
        with self.assertRaises(CalismaZamaniHatasi):
            islem(1, 'gecersiz', 2)

    def test_tekli(self):
        from petek.calisma import tekli
        from decimal import Decimal
        # Başarılı durumlar
        self.assertEqual(tekli('-', 5), -5)
        self.assertEqual(tekli('+', 5), 5)
        self.assertEqual(tekli('-', Decimal("3.14")), Decimal("-3.14"))
        self.assertFalse(tekli('değil', True))
        self.assertTrue(tekli('değil', False))
        self.assertTrue(tekli('!', False))

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):
            tekli('-', "metin")
        with self.assertRaises(CalismaZamaniHatasi):
            tekli('+', [1, 2])
        with self.assertRaises(CalismaZamaniHatasi):
            tekli('bilinmeyen', 5)

    def test_dogru_mu(self):
        from petek.calisma import dogru_mu
        # Doğruluk kuralı denetimleri
        self.assertTrue(dogru_mu(True))
        self.assertTrue(dogru_mu(1))
        self.assertTrue(dogru_mu("metin"))
        self.assertTrue(dogru_mu([1]))
        self.assertFalse(dogru_mu(False))
        self.assertFalse(dogru_mu(0))
        self.assertFalse(dogru_mu(""))
        self.assertFalse(dogru_mu([]))
        self.assertFalse(dogru_mu({}))
        self.assertFalse(dogru_mu(None))

    def test_icinde(self):
        from petek.calisma import icinde
        # Başarılı durumlar
        self.assertTrue(icinde(2, [1, 2, 3]))
        self.assertFalse(icinde(5, [1, 2, 3]))
        self.assertTrue(icinde("a", {"a": 1}))
        self.assertFalse(icinde("b", {"a": 1}))
        self.assertTrue(icinde("el", "kelime"))
        self.assertFalse(icinde("z", "kelime"))

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):
            icinde(1, 123)
        with self.assertRaises(CalismaZamaniHatasi):
            icinde("a", None)

    def test_sira_al(self):
        from petek.calisma import sira_al
        # Başarılı durumlar
        self.assertEqual(sira_al([10, 20, 30], 0), 10)
        self.assertEqual(sira_al([10, 20, 30], 2), 30)
        self.assertEqual(sira_al([10, 20, 30], -1), 30)
        self.assertEqual(sira_al([10, 20, 30], -3), 10)
        self.assertEqual(sira_al("petek", 0), "p")
        self.assertEqual(sira_al({"ad": "Petek"}, "ad"), "Petek")
        self.assertEqual(sira_al({0: "sıfır"}, 0), "sıfır")  # sözlükte 0 bir anahtardır

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):  # uzunluk sınır dışıdır
            sira_al([10, 20], 2)
        with self.assertRaises(CalismaZamaniHatasi):  # Sınır aşımı
            sira_al([10, 20], 5)
        with self.assertRaises(CalismaZamaniHatasi):  # Boş dizide 0 da sınır dışıdır
            sira_al([], 0)
        with self.assertRaises(CalismaZamaniHatasi):  # Olmayan anahtar
            sira_al({"a": 1}, "b")
        with self.assertRaises(CalismaZamaniHatasi):  # Geçersiz tür
            sira_al(123, 1)

    def test_sira_ata(self):
        from petek.calisma import sira_ata
        # Başarılı durumlar
        dizi = [1, 2, 3]
        sira_ata(dizi, 0, 99)
        self.assertEqual(dizi, [99, 2, 3])
        sira_ata(dizi, -1, 50)
        self.assertEqual(dizi, [99, 2, 50])

        sozluk = {"a": 1}
        sira_ata(sozluk, "b", 2)
        self.assertEqual(sozluk, {"a": 1, "b": 2})

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):  # uzunluk sınır dışıdır
            sira_ata([1, 2], 2, 10)
        with self.assertRaises(CalismaZamaniHatasi):  # Sınır aşımı
            sira_ata([1, 2], 5, 10)
        with self.assertRaises(CalismaZamaniHatasi):  # Metne atama yapılamaz
            sira_ata("metin", 1, "a")

    def test_dilim(self):
        from petek.calisma import dilim
        # Başarılı durumlar (Python dilimi: 0 tabanlı, bitiş hariç)
        self.assertEqual(dilim([10, 20, 30, 40], 0, 3), [10, 20, 30])
        self.assertEqual(dilim("petek", 0, 3), "pet")
        self.assertEqual(dilim([10, 20, 30, 40], 1, None), [20, 30, 40])
        self.assertEqual(dilim([10, 20, 30, 40], 0, 4, 2), [10, 30])
        self.assertEqual(dilim([10, 20, 30, 40], 3, None, -1), [40, 30, 20, 10])
        self.assertEqual(dilim([10, 20, 30, 40], None, None, -1), [40, 30, 20, 10])
        self.assertEqual(dilim([10, 20, 30, 40], -2, None), [30, 40])
        self.assertEqual(dilim([10, 20, 30, 40], 2, 2), [])

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):  # Adım 0 olamaz
            dilim([1, 2, 3], 1, 2, 0)
        with self.assertRaises(CalismaZamaniHatasi):  # Sınır tam sayı olmalı
            dilim([1, 2, 3], "a", 2)
        with self.assertRaises(CalismaZamaniHatasi):  # Geçersiz hedef türü
            dilim({"a": 1}, 1, 2)

    def test_metne(self):
        from petek.calisma import metne
        from decimal import Decimal
        # Başarılı durumlar
        self.assertEqual(metne(True), "doğru")
        self.assertEqual(metne(False), "yanlış")
        self.assertEqual(metne(None), "boş")
        self.assertEqual(metne(123), "123")
        self.assertEqual(metne(Decimal("3.14")), "3.14")
        self.assertEqual(metne([1, "a"]), '[1, "a"]')
        self.assertEqual(metne({"k": "v"}), '{"k": "v"}')
        self.assertEqual(metne("düz metin"), "düz metin")

    def test_gez_ve_gez_ikili(self):
        from petek.calisma import gez, gez_ikili
        # Başarılı gez
        self.assertEqual(list(gez([1, 2, 3])), [1, 2, 3])
        self.assertEqual(list(gez("abc")), ['a', 'b', 'c'])
        self.assertEqual(list(gez({"x": 1, "y": 2})), ['x', 'y'])

        # Başarılı gez_ikili
        self.assertEqual(list(gez_ikili(['a', 'b'])), [(0, 'a'), (1, 'b')])
        self.assertEqual(list(gez_ikili("ab")), [(0, 'a'), (1, 'b')])
        self.assertEqual(list(gez_ikili({"x": 10})), [('x', 10)])

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):
            list(gez(123))
        with self.assertRaises(CalismaZamaniHatasi):
            list(gez_ikili(123))

    def test_aralik_degerleri(self):
        from petek.calisma import aralik_degerleri
        # Başarılı durumlar
        self.assertEqual(list(aralik_degerleri(1, 5, 1)), [1, 2, 3, 4, 5])
        self.assertEqual(list(aralik_degerleri(1, 5, 2)), [1, 3, 5])
        self.assertEqual(list(aralik_degerleri(5, 1, -1)), [5, 4, 3, 2, 1])
        self.assertEqual(list(aralik_degerleri(5, 1, 1)), [])

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):  # Adım 0 olamaz
            aralik_degerleri(1, 5, 0)
        with self.assertRaises(CalismaZamaniHatasi):  # Tam sayı olmalı
            aralik_degerleri("bir", 5, 1)

    def test_tekrar_sayisi(self):
        from petek.calisma import tekrar_sayisi
        # Başarılı durumlar
        self.assertEqual(tekrar_sayisi(5), 5)
        self.assertEqual(tekrar_sayisi(0), 0)
        self.assertEqual(tekrar_sayisi(-3), 0)

        # Hatalı durumlar
        with self.assertRaises(CalismaZamaniHatasi):
            tekrar_sayisi("beş")
        with self.assertRaises(CalismaZamaniHatasi):
            tekrar_sayisi([1, 2])

    def test_nitelik_al_ve_nitelik_ata(self):
        """GÖREV 6-2c: calisma.py nitelik_al ve nitelik_ata birim testleri."""
        from petek.calisma import nitelik_al, nitelik_ata
        from petek.yorumlayici import AriGorevi, PetekKuyrugu

        # 1. Sözlük (0.7.0: nokta erişimi desteklenmez; ModulNesnesi desteklenir)
        from petek.calisma import ModulNesnesi
        d = {"a": 10, "b": "test"}
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            nitelik_al(d, "a")
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; sözlük["a"] yaz.', str(ctx.exception.mesaj))

        with self.assertRaises(CalismaZamaniHatasi) as ctx2:
            nitelik_ata(d, "c", 30)
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; sözlük["c"] yaz.', str(ctx2.exception.mesaj))

        m = ModulNesnesi({"a": 10, "b": "test"})
        self.assertEqual(nitelik_al(m, "a"), 10)
        with self.assertRaises(CalismaZamaniHatasi) as ctx3:
            nitelik_al(m, "c")
        self.assertIn("Modülde 'c' ögesi bulunamadı.", str(ctx3.exception.mesaj))
        nitelik_ata(m, "c", 30)
        self.assertEqual(m["c"], 30)
        self.assertEqual(nitelik_al(m, "c"), 30)

        # 2. Kalıp ve Örnek Nesnesi (duck typing / mock)
        class MockKalip:
            def __init__(self):
                self.ad = "Kare"
                self.alan_adlari = ["kenar"]
                self.metotlar = {"alan": lambda ornek: ornek.nitelikler.get("kenar", 0) ** 2}

        class MockOrnek:
            def __init__(self, kalip):
                self.kalip = kalip
                self.nitelikler = {"kenar": 5}

            def nitelik_getir(self, ad):
                if ad in self.nitelikler:
                    return self.nitelikler[ad]
                if ad in self.kalip.metotlar:
                    return self.kalip.metotlar[ad]
                raise CalismaZamaniHatasi(f"'{self.kalip.ad}' nesnesinde '{ad}' bulunamadı.")

            def nitelik_ata(self, ad, deger):
                self.nitelikler[ad] = deger
                return deger

        kalip = MockKalip()
        ornek = MockOrnek(kalip)

        self.assertEqual(nitelik_al(ornek, "kenar"), 5)
        self.assertTrue(callable(nitelik_al(ornek, "alan")))
        nitelik_ata(ornek, "kenar", 7)
        self.assertEqual(nitelik_al(ornek, "kenar"), 7)
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_al(ornek, "olmayan")

        # Kalıp nesnesinde metot alma ve atama engeli
        self.assertTrue(callable(nitelik_al(kalip, "alan")))
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_al(kalip, "olmayan")
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_ata(kalip, "yeni", 1)

        # 3. Arı Görevi
        gorev = AriGorevi(lambda: 42, [], ad="test_ari")
        self.assertTrue(callable(nitelik_al(gorev, "bekle")))
        self.assertTrue(callable(nitelik_al(gorev, "bitti_mi")))
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_al(gorev, "bilinmeyen")
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_ata(gorev, "x", 1)

        # 4. Petek Kuyruğu
        kuyruk = PetekKuyrugu()
        self.assertTrue(callable(nitelik_al(kuyruk, "koy")))
        self.assertTrue(callable(nitelik_al(kuyruk, "al")))
        self.assertTrue(callable(nitelik_al(kuyruk, "boyut")))
        self.assertTrue(callable(nitelik_al(kuyruk, "boş_mu")))
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_al(kuyruk, "bilinmeyen")
        with self.assertRaises(CalismaZamaniHatasi):
            nitelik_ata(kuyruk, "x", 1)

        # 5. Desteklenmeyen türler
        for gecersiz in ("metin", 123, [1, 2], True, None):
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                nitelik_al(gecersiz, "nitelik")
            self.assertIn("nitelik erişimi yapılamaz", str(ctx.exception.mesaj))

            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                nitelik_ata(gecersiz, "nitelik", 10)
            self.assertIn("nitelik ataması yapılamaz", str(ctx.exception.mesaj))

    def test_metin_ici_ifade_hata_konumu(self):
        """Metin içindeki {ifade} hatası, metnin bulunduğu satırı ve ifadenin sütununu gösterir."""
        kod = 'x = "a"\n\nyazdır("değer: {y + 1} son")'
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertEqual(ctx.exception.satir, 3)
        self.assertEqual(ctx.exception.sutun, 17)

    def test_y1_bagli_metot_adli_arguman_ve_varsayilanlar(self):
        """Kalıp metoduna bağlı metot (BagliMetot) üzerinden adlı argüman ve varsayılan parametreler."""
        kod1 = """
        kalıp Hesap:
            işlev topla(bu, a, b):
                ver a + b
        değişken h = Hesap()
        yazdır(h.topla(a: 10, b: 20))
        """
        cikti1 = calistir_ve_cikti_al(kod1).strip()
        self.assertEqual(cikti1, "30")

        kod2 = """
        kalıp Test:
            işlev topla(a=1, b=2):
                ver a + b
        değişken t = Test()
        yazdır(t.topla(5))
        """
        cikti2 = calistir_ve_cikti_al(kod2).strip()
        self.assertEqual(cikti2, "7")

    def test_y2_bilesik_kosul_ve_icinde(self):
        """Ayrıştırıcıda 've' / 'veya' sonrasında 'içinde' içeren bileşik koşulların doğru ayrıştırılması."""
        kod = """
        değişken x = 1
        değişken liste = ["a", "b"]
        değişken sonuc = "yanlış"
        eğer x == 1 ve "a" içinde liste ise:
            sonuc = "doğru"
        yazdır(sonuc)
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "doğru")

    def test_y4_sozluk_bilesik_atama_bos_ve_unhashable(self):
        """Sözlük bileşik atamalarında 'boş' değeri için doğru hata ve unhashable anahtar denetimi."""
        # 'boş' değeri varken
        kod1 = """
        değişken s = {"a": boş}
        s["a"] += 1
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx1:
            calistir_ve_cikti_al(kod1)
        self.assertIn("toplanamaz", str(ctx1.exception.mesaj))

        # Unhashable anahtar
        kod2 = """
        değişken s = {}
        s[[1]] += 1
        """
        with self.assertRaises(CalismaZamaniHatasi) as ctx2:
            calistir_ve_cikti_al(kod2)
        self.assertIn("Sözlük anahtarı olarak dizi türü kullanılamaz.", str(ctx2.exception.mesaj))

    def test_o1_tam_bolme_buyuk_tamsayi_hassasiyet(self):
        """Tam bölme (//) tam sayılarda Decimal hassasiyet sınırına (28 basamak) takılmadan doğru çalışır."""
        kod = """
        değişken a = 100000000000000000000000000000001234567
        değişken b = a // 1
        yazdır(b)
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "100000000000000000000000000000001234567")

    def test_i3_son_takili_icinde_virgullu_cagri(self):
        """Virgüllü işlev çağrısı sonucunda son takılı 'içinde' ayrıştırması."""
        kod = """
        işlev ikili(a, b):
            döndür [a, b]
        eğer 2 ikili(1, 2) içinde ise:
            yazdır("var")
        yazdır(5 ikili(1, 2) içinde değil)
        """
        cikti = calistir_ve_cikti_al(kod).strip().splitlines()
        self.assertEqual(cikti, ["var", "doğru"])

    def test_i3_son_takili_icinde_ice_ice_cagri(self):
        """İşlev argüman listesinde virgülle ayrılmış parametre içinde son takılı 'içinde' ayrıştırması."""
        kod = """
        işlev ikili(a, b):
            döndür [a, b]
        yazdır(1 ikili(1, 2) içinde, 3)
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "doğru 3")

    def test_o5_tur_karsilastirma_hatalari(self):
        """Sıralanamayan veya karışık tür karşılaştırmalarında Türkçe CalismaZamaniHatasi."""
        # Sözlükler
        with self.assertRaises(CalismaZamaniHatasi) as ctx1:
            calistir_ve_cikti_al("yazdır({} < {})")
        self.assertIn("'sözlük' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", ctx1.exception.mesaj)

        # Karışık tipli diziler
        with self.assertRaises(CalismaZamaniHatasi) as ctx2:
            calistir_ve_cikti_al('yazdır([1, "a"] < [1, 2])')
        self.assertIn("'dizi' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz.", ctx2.exception.mesaj)

    def test_y3_kisa_islev_cagri_aninda_varsayilan(self):
        """Kısa işlevlerde varsayılan parametreler çağrı anında dinamik hesaplanır."""
        kod = """
        değişken n = 1
        değişken f = (a, b = n) => a + b
        işlev g(a, b = n):
            döndür a + b
        n = 100
        yazdır(f(1), g(1))
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "101 101")

    def test_7_1_yorumlayici_desteklenmeyen_ast_hatasi(self):
        """Yorumlayıcı dağıtım önbelleği: desteklenmeyen AST düğümü hatası verir ve önbelleğe alınmaz."""
        class BilinmeyenDugum:
            satir = 5
            sutun = 10

        yor = Yorumlayici()
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            yor.yorumla(BilinmeyenDugum())
        self.assertIn("Desteklenmeyen AST düğümü: BilinmeyenDugum", ctx.exception.mesaj)
        self.assertNotIn(BilinmeyenDugum, yor._dagitim_onbellegi)

    def test_7_1_yorumlayici_zaman_asimi_hatasi(self):
        """Zaman sınırı aşıldığında ZamanAsimiHatasi fırlatılır."""
        kod = "iken doğru yap:\n    x = 1\n"
        coz = SozcukCozumleyici(kod)
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=kod).ayristir()
        yor = Yorumlayici(kaynak_kod=kod, zaman_siniri=0.01)
        with self.assertRaises(ZamanAsimiHatasi):
            yor.yorumla(ast)

    def test_7_2_kabuk_readline_yokken_ice_aktarilabilir(self):
        """Readline yokken kabuk sorunsuz çalışır ve istemler renklendirme bayrakları içermez."""
        import importlib
        import unittest.mock as mock
        import petek.kabuk as kabuk

        # Renkli istem beklenir: sınama sürecinin terminalde olup olmamasından bağımsız (FORCE_COLOR)
        ortam = {k: v for k, v in os.environ.items() if k != "NO_COLOR"}
        ortam["FORCE_COLOR"] = "1"
        with mock.patch.dict(os.environ, ortam, clear=True), mock.patch.dict(sys.modules, {"readline": None}):
            # readline modülü yok simülasyonu
            with mock.patch.object(kabuk, "readline", None):
                istem_ana = kabuk._istem_al(ana=True)
                istem_devam = kabuk._istem_al(ana=False)
                self.assertEqual(istem_ana, "\033[1;33mpetek>\033[0m ")
                self.assertEqual(istem_devam, "\033[1;36m  bal> \033[0m ")
                self.assertNotIn("\001", istem_ana)
                self.assertNotIn("\002", istem_ana)

        # Readline varken ve stdin tty iken istemler \001...\002 ile sarılmalıdır
        with mock.patch.dict(os.environ, ortam, clear=True), mock.patch.object(kabuk, "readline", mock.MagicMock()):
            with mock.patch.object(sys.stdin, "isatty", return_value=True):
                istem_rl = kabuk._istem_al(ana=True)
                self.assertEqual(istem_rl, "\001\033[1;33m\002petek>\001\033[0m\002 ")
                self.assertIn("\001", istem_rl)
                self.assertIn("\002", istem_rl)

    def test_7_4c_kabuk_renksiz_istem(self):
        """NO_COLOR ayarlıyken ya da standart çıktı terminal değilken istem renk kodsuz ve sarmasızdır."""
        import unittest.mock as mock
        import petek.kabuk as kabuk

        temiz = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "FORCE_COLOR", "TERM")}
        for ek_ortam, stdout_tty in (({"NO_COLOR": "1"}, True), ({"NO_COLOR": "1", "FORCE_COLOR": "1"}, True),
                                     ({}, False), ({"TERM": "dumb"}, True)):
            with self.subTest(ortam=ek_ortam, stdout_tty=stdout_tty), \
                    mock.patch.dict(os.environ, {**temiz, **ek_ortam}, clear=True), \
                    mock.patch.object(kabuk, "readline", mock.MagicMock()), \
                    mock.patch.object(sys.stdin, "isatty", return_value=True), \
                    mock.patch.object(sys.stdout, "isatty", return_value=stdout_tty):
                self.assertEqual(kabuk._istem_al(ana=True), "petek> ")
                self.assertEqual(kabuk._istem_al(ana=False), "  bal> ")

    def test_7_4b_kabuk_stdin_terminal_degilken_istem_sarilmaz(self):
        """stdin terminal değilken veya isatty hata verdiğinde istemler \x01 ve \x02 içermez."""
        import unittest.mock as mock
        import petek.kabuk as kabuk

        ortam = {k: v for k, v in os.environ.items() if k != "NO_COLOR"}
        ortam["FORCE_COLOR"] = "1"
        with mock.patch.dict(os.environ, ortam, clear=True), mock.patch.object(kabuk, "readline", mock.MagicMock()):
            # 1. stdin.isatty() False durumu
            with mock.patch.object(sys.stdin, "isatty", return_value=False):
                istem_ana = kabuk._istem_al(ana=True)
                istem_devam = kabuk._istem_al(ana=False)
                self.assertEqual(istem_ana, "\033[1;33mpetek>\033[0m ")
                self.assertEqual(istem_devam, "\033[1;36m  bal> \033[0m ")
                self.assertNotIn("\x01", istem_ana)
                self.assertNotIn("\x02", istem_ana)
                self.assertNotIn("\x01", istem_devam)
                self.assertNotIn("\x02", istem_devam)

            # 2. stdin.isatty() hata fırlattığında sarma yapılmaz
            with mock.patch.object(sys.stdin, "isatty", side_effect=OSError("isatty hatası")):
                istem_hata_ana = kabuk._istem_al(ana=True)
                istem_hata_devam = kabuk._istem_al(ana=False)
                self.assertEqual(istem_hata_ana, "\033[1;33mpetek>\033[0m ")
                self.assertEqual(istem_hata_devam, "\033[1;36m  bal> \033[0m ")
                self.assertNotIn("\x01", istem_hata_ana)
                self.assertNotIn("\x02", istem_hata_ana)
                self.assertNotIn("\x01", istem_hata_devam)
                self.assertNotIn("\x02", istem_hata_devam)

    def test_kabuk_dongunun_ic_adini_gostermez(self):
        """'her (x, y) içinde l' döngüsünün öğeyi tuttuğu iç ad kabuğun '.değişkenler' listesinde görünmez; '_öğe_' diye
        başlayan kullanıcı değişkeni görünür (2026-12-24)."""
        import subprocess
        kod = "her (x, y) içinde [[1, 2]]\n    yaz(x + y)\n\n_öğe_sayısı = 7\n.değişkenler\n.çıkış\n"
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        r = subprocess.run([sys.executable, ana], input=kod, capture_output=True, text=True, timeout=60,
                           env={**os.environ, "NO_COLOR": "1"})
        self.assertIn("3", r.stdout)
        self.assertIn("x = 1", r.stdout)
        self.assertIn("y = 2", r.stdout)
        self.assertIn("_öğe_sayısı = 7", r.stdout)
        self.assertNotRegex(r.stdout, r"_öğe_\d")

    def test_7_2_kabuk_isatty_yanlisken_gecmis_dosyasi_yazilmaz(self):
        """stdin tty değilken (borulu girdi, test) geçmiş dosyası okunup yazılmaz."""
        import unittest.mock as mock
        import petek.kabuk as kabuk

        mock_readline = mock.MagicMock()
        with mock.patch.object(kabuk, "readline", mock_readline):
            with mock.patch.object(kabuk, "_gecmis_yuklendi", False):
                with mock.patch.object(sys.stdin, "isatty", return_value=False):
                    kabuk._gecmisi_hazirla()
                    mock_readline.read_history_file.assert_not_called()
                    mock_readline.write_history_file.assert_not_called()

    def test_7_7a_adli_arguman_esittir_ipucu(self):
        """Adlı argümanda '=' yazıldığında satır ve sütunu '=' belirtecini gösteren ipuçlu hata verilir."""
        # f(1, b=2)
        coz1 = SozcukCozumleyici("f(1, b=2)")
        ayr1 = SozdizimCozumleyici(coz1.belirtecleri_al(), kaynak_kod="f(1, b=2)")
        with self.assertRaises(SozdizimHatasi) as ctx1:
            ayr1.ayristir()
        self.assertEqual(ctx1.exception.mesaj, "Argüman listesini kapatmak için ')' bekleniyordu.")
        self.assertEqual(ctx1.exception.satir, 1)
        self.assertEqual(ctx1.exception.sutun, 7)
        self.assertEqual(ctx1.exception.ipucu, "Adlı argüman 'ad: değer' biçiminde yazılır: b: 2")

        # Kovan(isim="Kafkas")
        kod2 = 'Kovan(isim="Kafkas")'
        coz2 = SozcukCozumleyici(kod2)
        ayr2 = SozdizimCozumleyici(coz2.belirtecleri_al(), kaynak_kod=kod2)
        with self.assertRaises(SozdizimHatasi) as ctx2:
            ayr2.ayristir()
        self.assertEqual(ctx2.exception.mesaj, "Argüman listesini kapatmak için ')' bekleniyordu.")
        self.assertEqual(ctx2.exception.satir, 1)
        self.assertEqual(ctx2.exception.sutun, 11)
        self.assertEqual(ctx2.exception.ipucu, 'Adlı argüman \'ad: değer\' biçiminde yazılır: isim: "Kafkas"')

        # '==' karşılaştırması ise sözdizimi hatası olmamalı
        coz3 = SozcukCozumleyici("f(b == 2)")
        ayr3 = SozdizimCozumleyici(coz3.belirtecleri_al(), kaynak_kod="f(b == 2)")
        ast3 = ayr3.ayristir()
        self.assertIsNotNone(ast3)


class TestOneri74(unittest.TestCase):
    """Öneri 7.4: Paket adından bağımsız içe aktarma (T5), pyproject.toml (I4) ve argparse CLI (I1)."""

    def setUp(self):
        self.kok_dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.ana_py = os.path.join(self.kok_dizin, "ana.py")
        self.ornek_bal = os.path.join(self.kok_dizin, "ornekler", "01_merhaba.bal")

    def test_7_4_cli_surum(self):
        """-v, --version, --sürüm, --surum bayrakları Petek 0.8.0 çıktısı verir."""
        import subprocess
        for bayrak in ("-v", "--version", "--sürüm", "--surum"):
            sonuc = subprocess.run(
                [sys.executable, self.ana_py, bayrak],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0)
            self.assertIn("Petek 0.8.0", sonuc.stdout)

    def test_7_4_cli_yardim(self):
        """-h, --help, yardım, yardim argümanları Türkçe yardım metnini basar."""
        import subprocess
        for komut in ("-h", "--help", "yardım", "yardim"):
            sonuc = subprocess.run(
                [sys.executable, self.ana_py, komut],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0)
            self.assertIn("Petek Programlama Dili - Ana Komut Satırı Arayüzü", sonuc.stdout)
            self.assertIn("Kullanım:", sonuc.stdout)

    def test_7_4_cli_bayrak_sirasi_hizli(self):
        """'ana.py --hızlı dosya.bal' ve 'ana.py dosya.bal --hızlı' (ayrıca --hizli) sıradan bağımsız çalışır."""
        import subprocess
        kombinasyonlar = [
            ["--hızlı", self.ornek_bal],
            [self.ornek_bal, "--hızlı"],
            ["--hizli", self.ornek_bal],
            [self.ornek_bal, "--hizli"],
        ]
        for args in kombinasyonlar:
            sonuc = subprocess.run(
                [sys.executable, self.ana_py] + args,
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0, f"Hata veren kombinasyon: {args}")
            self.assertIn("Merhaba Dünya! Petek programlama diline hoş geldiniz.", sonuc.stdout)
            self.assertIn("Öğrencinin adı: Ayşe", sonuc.stdout)

    def test_7_4_cli_bayrak_sirasi_izle(self):
        """'ana.py --izle dosya.bal' ve 'ana.py dosya.bal --izle' sıradan bağımsız çalışır."""
        import subprocess
        kombinasyonlar = [
            ["--izle", self.ornek_bal],
            [self.ornek_bal, "--izle"],
        ]
        for args in kombinasyonlar:
            sonuc = subprocess.run(
                [sys.executable, self.ana_py] + args,
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0, f"Hata veren kombinasyon: {args}")
            self.assertIn("Merhaba Dünya! Petek programlama diline hoş geldiniz.", sonuc.stdout)

    def test_7_4_cli_bayrak_sirasi_python(self):
        """'ana.py python dosya.bal', 'ana.py --python dosya.bal' ve 'ana.py dosya.bal --python' Python kodunu basar."""
        import subprocess
        kombinasyonlar = [
            ["python", self.ornek_bal],
            ["--python", self.ornek_bal],
            [self.ornek_bal, "--python"],
        ]
        for args in kombinasyonlar:
            sonuc = subprocess.run(
                [sys.executable, self.ana_py] + args,
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0, f"Hata veren kombinasyon: {args}")
            self.assertIn("from petek.cevirici import hazirla_bagimsiz_ortam", sonuc.stdout)
            self.assertIn("isim = 'Ayşe'", sonuc.stdout)

    def test_7_4_cli_bilinmeyen_bayrak(self):
        """Bilinmeyen bayrak verildiğinde sessizce yok saymak yerine Türkçe hata verip sıfır olmayan kodla çıkar."""
        import subprocess
        kombinasyonlar = [
            [self.ornek_bal, "--bilinmeyen"],
            ["--bilinmeyen", self.ornek_bal],
            ["--tanimsiz-secenek"],
        ]
        for args in kombinasyonlar:
            sonuc = subprocess.run(
                [sys.executable, self.ana_py] + args,
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertNotEqual(sonuc.returncode, 0)
            self.assertIn("Tanınmayan seçenek/argüman", sonuc.stderr)

    def test_7_4_farkli_klasor_adi_ice_aktarma(self):
        """Depo 'petek-main' gibi farklı bir klasör adıyla klonlandığında ModuleNotFoundError oluşmaz."""
        import subprocess
        import tempfile
        import shutil

        with tempfile.TemporaryDirectory() as td:
            hedef_dizin = os.path.join(td, "petek-main")
            shutil.copytree(
                self.kok_dizin,
                hedef_dizin,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
            # 1. ana.py --sürüm
            sonuc1 = subprocess.run(
                [sys.executable, "ana.py", "--sürüm"],
                capture_output=True,
                text=True,
                cwd=hedef_dizin,
            )
            self.assertEqual(sonuc1.returncode, 0)
            self.assertIn("Petek 0.8.0", sonuc1.stdout)

            # 2. ana.py ornekler/01_merhaba.bal (yorumlayıcı)
            sonuc2 = subprocess.run(
                [sys.executable, "ana.py", os.path.join("ornekler", "01_merhaba.bal")],
                capture_output=True,
                text=True,
                cwd=hedef_dizin,
            )
            self.assertEqual(sonuc2.returncode, 0)
            self.assertIn("Merhaba Dünya!", sonuc2.stdout)
            self.assertNotIn("ModuleNotFoundError", sonuc2.stderr)

            # 3. ana.py ornekler/01_merhaba.bal --hızlı (çevirici)
            sonuc3 = subprocess.run(
                [sys.executable, "ana.py", os.path.join("ornekler", "01_merhaba.bal"), "--hızlı"],
                capture_output=True,
                text=True,
                cwd=hedef_dizin,
            )
            self.assertEqual(sonuc3.returncode, 0)
            self.assertIn("Merhaba Dünya!", sonuc3.stdout)

            # 4. python3 ayristirici.py / belirtec.py içe aktarımı
            kod = "import ayristirici, belirtec; c = belirtec.SozcukCozumleyici('yazdır(1)'); print(len(c.belirtecleri_al()))"
            sonuc4 = subprocess.run(
                [sys.executable, "-c", kod],
                capture_output=True,
                text=True,
                cwd=hedef_dizin,
            )
            self.assertEqual(sonuc4.returncode, 0)
            self.assertNotIn("ModuleNotFoundError", sonuc4.stderr)

    def test_7_4_pyproject_toml(self):
        """PEP 621 uyumlu pyproject.toml dosyası doğrulanır."""
        try:
            import tomllib
        except ModuleNotFoundError:
            tomllib = None

        pyproject_yolu = os.path.join(self.kok_dizin, "pyproject.toml")
        self.assertTrue(os.path.exists(pyproject_yolu), "pyproject.toml bulunamadı")

        if tomllib is not None:
            with open(pyproject_yolu, "rb") as f:
                veri = tomllib.load(f)

            proje = veri.get("project", {})
            self.assertEqual(proje.get("name"), "petek")
            self.assertEqual(proje.get("version"), "0.8.0")
            self.assertEqual(proje.get("license"), {"text": "MIT"})
            self.assertEqual(proje.get("requires-python"), ">=3.10")
            self.assertEqual(proje.get("scripts", {}).get("petek"), "petek.ana:main")

            setuptools_cfg = veri.get("tool", {}).get("setuptools", {})
            self.assertEqual(setuptools_cfg.get("package-dir"), {"petek": "."})
            self.assertEqual(setuptools_cfg.get("packages"), ["petek"])
        else:
            # Python 3.10 standart kütüphanesinde tomllib yoktur; temel PEP 621 alanlarını metinden doğrula
            with open(pyproject_yolu, "r", encoding="utf-8") as f:
                metin = f.read()
            for beklenen in (
                'name = "petek"',
                'version = "0.8.0"',
                'license = { text = "MIT" }',
                'requires-python = ">=3.10"',
                'petek = "petek.ana:main"',
                'package-dir = { "petek" = "." }',
                'packages = ["petek"]',
            ):
                self.assertIn(beklenen, metin)

    @unittest.skipIf(sys.version_info < (3, 12), "f-string'in içini yalnız Python 3.12 ve sonrası belirteçlere ayırır")
    def test_fstring_yazimi_python_310_ile_uyumlu(self):
        """f-string ifadesinin içinde ters bölü, dıştaki tırnak, açıklama ve satır sonu ancak 3.12'den beri yazılabilir; 3.10 ve
        3.11'de dosya hiç yüklenmez (yerelde görünmez, yalnız CI'da ortaya çıkar)."""
        import glob
        import tokenize
        kusurlar = []
        for yol in [y for d in ("*.py", "tests/*.py", "docs/**/*.py", "editor/**/*.py") for y in glob.glob(os.path.join(self.kok_dizin, d), recursive=True)]:
            dis = []  # açık f-string'lerin tırnakları
            with open(yol, encoding="utf-8") as f:
                for b in tokenize.generate_tokens(f.readline):
                    tur = tokenize.tok_name[b.type]
                    if tur == "FSTRING_END":
                        dis.pop()
                        continue
                    distaki = dis[:-1] if tur == "FSTRING_MIDDLE" else dis  # metin kısmı kendi f-string'ine aittir
                    if distaki and (("\\" in b.string and tur in ("STRING", "FSTRING_MIDDLE")) or any(t in b.string for t in distaki)
                                    or tur == "COMMENT" or (tur == "NL" and any(len(t) == 1 for t in distaki))):
                        kusurlar.append(f"{os.path.relpath(yol, self.kok_dizin)}:{b.start[0]}: {b.string[:60]}")
                    if tur == "FSTRING_START":
                        dis.append(b.string.lstrip("rRfF"))
        self.assertEqual(kusurlar, [])


class TestOneri75(unittest.TestCase):
    """Öneri 7.5: Web oyun alanında Python Tutor tarzı adım adım bellek/kapsam görselleştirici testleri."""

    def test_basit_degisken_atama_ve_degisim_takibi(self):
        """Basit değişken atama, sabitlik ve adımlar arası 'degisti' takibi doğrulanır."""
        from petek import web
        kod = """
        sabit x = 10
        y = 20
        y = 25
        """
        res = web.petek_kodu_calistir(kod, izle=True)
        self.assertTrue(res["basarili"])
        izleme = res["izleme"]
        self.assertGreaterEqual(len(izleme), 3)

        # Adım 1: sabit x tanımlandı
        kapsamlar_1 = izleme[0]["kapsamlar"]
        kuresel_1 = [k for k in kapsamlar_1 if k["kuresel"]][0]
        deg_map_1 = {d["ad"]: d for d in kuresel_1["degiskenler"]}
        self.assertIn("x", deg_map_1)
        self.assertEqual(deg_map_1["x"]["tur"], "sayı")
        self.assertEqual(deg_map_1["x"]["temsil"], "10")
        self.assertTrue(deg_map_1["x"]["sabit"])
        self.assertTrue(deg_map_1["x"]["degisti"])

        # Adım 2: y = 20
        kapsamlar_2 = izleme[1]["kapsamlar"]
        kuresel_2 = [k for k in kapsamlar_2 if k["kuresel"]][0]
        deg_map_2 = {d["ad"]: d for d in kuresel_2["degiskenler"]}
        self.assertIn("x", deg_map_2)
        self.assertFalse(deg_map_2["x"]["degisti"], "x değişmediği için degisti=False olmalı")
        self.assertIn("y", deg_map_2)
        self.assertEqual(deg_map_2["y"]["temsil"], "20")
        self.assertFalse(deg_map_2["y"]["sabit"])
        self.assertTrue(deg_map_2["y"]["degisti"], "y yeni tanımlandığı için degisti=True olmalı")

        # Adım 3: y = 25
        kapsamlar_3 = izleme[2]["kapsamlar"]
        kuresel_3 = [k for k in kapsamlar_3 if k["kuresel"]][0]
        deg_map_3 = {d["ad"]: d for d in kuresel_3["degiskenler"]}
        self.assertFalse(deg_map_3["x"]["degisti"])
        self.assertTrue(deg_map_3["y"]["degisti"], "y güncellendiği için degisti=True olmalı")
        self.assertEqual(deg_map_3["y"]["temsil"], "25")

    def test_islev_cagrisi_yerel_ve_kuresel_kapsam(self):
        """İşlev çağrısında yerel ve küresel kapsamların doğru adlarla birlikte yakalanması doğrulanır."""
        from petek import web
        kod = """
        işlev topla(a, b):
            c = a + b
            ver c

        sonuc = topla(3, 4)
        """
        res = web.petek_kodu_calistir(kod, izle=True)
        self.assertTrue(res["basarili"])
        izleme = res["izleme"]

        # İşlev içindeki bir adımı (örneğin c = a + b) bul
        islev_adimlari = [
            adim for adim in izleme
            if any(k["ad"] == "işlev topla" for k in adim["kapsamlar"])
        ]
        self.assertTrue(len(islev_adimlari) > 0, "İşlev kapsamı kaydedilmiş bir adım bulunmalı")

        adim_islev = islev_adimlari[0]
        kapsamlar = adim_islev["kapsamlar"]
        self.assertEqual(len(kapsamlar), 2, "Küresel ve yerel olmak üzere 2 kapsam olmalı")

        # İlk kapsam küresel olmalı
        self.assertTrue(kapsamlar[0]["kuresel"])
        self.assertEqual(kapsamlar[0]["ad"], "Küresel")

        # İkinci kapsam yerel işlev olmalı
        self.assertFalse(kapsamlar[1]["kuresel"])
        self.assertEqual(kapsamlar[1]["ad"], "işlev topla")
        yerel_deg_map = {d["ad"]: d for d in kapsamlar[1]["degiskenler"]}
        self.assertIn("a", yerel_deg_map)
        self.assertIn("b", yerel_deg_map)
        self.assertEqual(yerel_deg_map["a"]["temsil"], "3")
        self.assertEqual(yerel_deg_map["b"]["temsil"], "4")

    def test_yapisal_detaylar_liste_sozluk_ve_hucre(self):
        """Liste (1-tabanlı indeks), sözlük ve kalıp hücresi yapısal detayları doğrulanır."""
        from petek import web
        kod = """
        sayilar = [10, 20]
        bilgi = {"kovan": "altın"}
        kalıp Kovan:
            bal = 100
        k = Kovan()
        """
        res = web.petek_kodu_calistir(kod, izle=True)
        self.assertTrue(res["basarili"])
        izleme = res["izleme"]
        son_adim = izleme[-1]
        kuresel = [k for k in son_adim["kapsamlar"] if k["kuresel"]][0]
        deg_map = {d["ad"]: d for d in kuresel["degiskenler"]}

        # Liste detayı (1-tabanlı indeks)
        self.assertIn("sayilar", deg_map)
        liste_detay = deg_map["sayilar"]["detay"]
        self.assertEqual(liste_detay["bicim"], "liste")
        self.assertEqual(liste_detay["uzunluk"], 2)
        self.assertEqual(liste_detay["ogeler"][0]["indeks"], 0)
        self.assertEqual(liste_detay["ogeler"][0]["deger"], "10")
        self.assertEqual(liste_detay["ogeler"][1]["indeks"], 1)  # 0 tabanlı indeks
        self.assertEqual(liste_detay["ogeler"][1]["deger"], "20")

        # Sözlük detayı
        self.assertIn("bilgi", deg_map)
        sozluk_detay = deg_map["bilgi"]["detay"]
        self.assertEqual(sozluk_detay["bicim"], "sozluk")
        self.assertEqual(sozluk_detay["uzunluk"], 1)
        self.assertEqual(sozluk_detay["ciftler"][0]["anahtar"], '"kovan"')
        self.assertEqual(sozluk_detay["ciftler"][0]["deger"], '"altın"')

        # Kalıp hücresi detayı
        self.assertIn("k", deg_map)
        hucre_detay = deg_map["k"]["detay"]
        self.assertEqual(hucre_detay["bicim"], "hucre")
        self.assertEqual(hucre_detay["kalip"], "Kovan")
        alanlar_map = {a["ad"]: a for a in hucre_detay["alanlar"]}
        self.assertIn("bal", alanlar_map)
        self.assertEqual(alanlar_map["bal"]["deger"], "100")

    def test_maks_izle_adimi_siniri(self):
        """MAKS_IZLE_ADIMI sınırı aşıldığında izle_sinir_asildi bayrağının set edildiği doğrulanır."""
        from petek import web, yorumlayici
        self.assertEqual(yorumlayici.MAKS_IZLE_ADIMI, 500)
        kod = """
        toplam = 0
        i = 0
        iken i < 600 yap:
            toplam += 1
            i += 1
        """
        res = web.petek_kodu_calistir(kod, izle=True)
        self.assertTrue(res["basarili"])
        self.assertTrue(res["izle_sinir_asildi"])
        self.assertEqual(len(res["izleme"]), 500)

    def test_web_calistir_ve_html_sablonu_bilesenleri(self):
        """Web oyun alanı çalıştırma ve HTML_SABLONU içindeki görselleştirici bileşenleri doğrulanır."""
        from petek import web
        kod = "x = 42\nyazdır(x)"
        res = web.petek_kodu_calistir(kod, izle=True)
        self.assertTrue(res["basarili"])
        self.assertIn("izleme", res)
        self.assertIn("izle_sinir_asildi", res)
        self.assertFalse(res["izle_sinir_asildi"])
        self.assertGreaterEqual(len(res["izleme"]), 2)

        # HTML şablonu içerik denetimleri
        html = web.HTML_SABLONU
        self.assertIn("🔍 Adım Adım İzle", html)
        self.assertIn("koduIzle()", html)
        self.assertIn("🎨 Canlı Arı Çizimi", html)
        self.assertIn("🧠 Bellek ve Kapsam", html)
        self.assertIn("sekmeDegistir", html)
        self.assertIn("adim-kaydirici", html)
        self.assertIn("adim-gosterge", html)
        self.assertIn("izle-aktif-satir", html)
        self.assertIn("kapsam-listesi", html)
        self.assertIn("✨ değişti", html)
        self.assertIn("🔒 sabit", html)
        self.assertIn("ilkAdim()", html)
        self.assertIn("oncekiAdim()", html)
        self.assertIn("oynatDuraklat()", html)
        self.assertIn("sonrakiAdim()", html)
        self.assertIn("sonAdim()", html)


class TestOneri76(unittest.TestCase):
    """Öneri 7.6: ASCII çift adların programatik üretimi ve turkce_kucuk tek kaynağı testleri."""

    def test_turkce_kucuk_tek_kaynak(self):
        """calisma.turkce_kucuk fonksiyonunun belirtec.turkce_kucuk ile aynı nesne (tek kaynak) olduğu doğrulanır."""
        from petek import calisma, belirtec
        self.assertIs(calisma.turkce_kucuk, belirtec.turkce_kucuk)

    def test_turkce_kucuk_ve_ascii_katla_harf_harftir(self):
        """Toplu dönüşüm harf harf dönüşümle aynıdır: sözcük sonundaki 'Σ', birleşen imler ve iki harfe açılan 'İ' (2026-12-24)."""
        from petek.belirtec import ascii_katla, turkce_kucuk
        kucuk = {"I": "ı", "İ": "i"}
        katla = {"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"}
        harfler = "".join(map(chr, [*range(0xD800), *range(0xE000, 0x10000), *range(0x10400, 0x10450)]))
        for metin in (harfler, "IŞIK İğne ÇĞIÖŞÜ", "ΟΔΟΣ ΟΔΟΣ.", "Σ", "aΣ bΣ", "I\u0307 i\u0307", ""):
            beklenen = "".join(kucuk.get(c, c.lower()) for c in metin)
            self.assertTrue(turkce_kucuk(metin) == beklenen, metin[:20])
            self.assertTrue(ascii_katla(metin) == "".join(katla.get(c, c) for c in beklenen), metin[:20])

    def test_ascii_katla_cift_ad_kapsami(self):
        """
        ANAHTAR_KELIMELER, YUMUSAK_KELIMELER, SERT_KELIMELER, varsayilan_ortami_olustur(),
        YERLESIK_PARAMETRELERI, GUVENLI_MODDA_KAPALI tablolarındaki her Türkçe adın
        ascii_katla ikizinin de aynı tabloda bulunduğu doğrulanır.
        """
        from petek import belirtec, yerlesik, calisma

        # 1. ANAHTAR_KELIMELER
        for k in belirtec.ANAHTAR_KELIMELER:
            ikiz = belirtec.ascii_katla(k)
            self.assertIn(ikiz, belirtec.ANAHTAR_KELIMELER)
            self.assertEqual(belirtec.ANAHTAR_KELIMELER[k], belirtec.ANAHTAR_KELIMELER[ikiz])

        # 2. YUMUSAK_KELIMELER
        for k in belirtec.YUMUSAK_KELIMELER:
            ikiz = belirtec.ascii_katla(k)
            self.assertIn(ikiz, belirtec.YUMUSAK_KELIMELER)

        # 3. SERT_KELIMELER
        for k in belirtec.SERT_KELIMELER:
            ikiz = belirtec.ascii_katla(k)
            self.assertIn(ikiz, belirtec.SERT_KELIMELER)

        # 4. varsayilan_ortami_olustur()
        ortam = yerlesik.varsayilan_ortami_olustur()
        for k in ortam:
            ikiz = yerlesik.ascii_katla(k)
            self.assertIn(ikiz, ortam)

        # 5. YERLESIK_PARAMETRELERI
        for k in yerlesik.YERLESIK_PARAMETRELERI:
            ikiz = yerlesik.ascii_katla(k)
            self.assertIn(ikiz, yerlesik.YERLESIK_PARAMETRELERI)
            self.assertEqual(yerlesik.YERLESIK_PARAMETRELERI[k], yerlesik.YERLESIK_PARAMETRELERI[ikiz])

        # 6. GUVENLI_MODDA_KAPALI
        for k in calisma.GUVENLI_MODDA_KAPALI:
            ikiz = calisma.ascii_katla(k)
            self.assertIn(ikiz, calisma.GUVENLI_MODDA_KAPALI)

    def test_cizim_modulu_ascii_ikizleri(self):
        """modul_yukle('cizim') ile yüklenen sözlükteki her Türkçe adın ascii_katla ikizinin bulunduğu doğrulanır."""
        from petek import calisma
        sozluk, adlar = calisma.modul_yukle("cizim", lambda y, k: None)
        for k in sozluk:
            ikiz = calisma.ascii_katla(k)
            self.assertIn(ikiz, sozluk)


class TestOneri81(unittest.TestCase):
    """Öneri 8.1: Dil çekirdeği ve yerleşik işlev sağlamlık/verimlilik düzeltmeleri testleri."""

    def test_kapatilmamis_cok_satirli_yorum_hatasi(self):
        """Kapatılmamış /* çok satırlı yorumu SozcukHatasi fırlatır."""
        kod = "x = 1\n/* bu bir yorum\nsona kadar açık"
        with self.assertRaises(SozcukHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("Kapatılmamış çok satırlı yorum", str(ctx.exception.mesaj))
        self.assertEqual(ctx.exception.satir, 2)
        self.assertIn("*/", ctx.exception.ipucu)

    def test_kullan_tirnaksiz_modul_adi(self):
        """kullan cizim gibi tırnaksız modül adı çağrıları çalışır."""
        kod = """
        kullan cizim
        ileri(10)
        yazdır("tamam")
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "tamam")

    def test_bicimli_metin_sozdizim_hatalari(self):
        """Biçimli metin içinde geçersiz sözdizimi sessizce yutulmaz, SozdizimHatasi fırlatır."""
        with self.assertRaises(SozdizimHatasi):
            calistir_ve_cikti_al('yazdır("Sonuç: {1 +}")')

        with self.assertRaises(SozdizimHatasi):
            calistir_ve_cikti_al('yazdır("{1: 2}")')

        with self.assertRaises(SozdizimHatasi):
            calistir_ve_cikti_al('yazdır("{a, b:den}")')

        with self.assertRaises(SozdizimHatasi):
            calistir_ve_cikti_al('yazdır("{saat:00}")')

    def test_bicimli_metin_taninmayan_ek_calisma_zamani_hatasi(self):
        """{n:xyz} sözdizimi geçerlidir ancak çalışma zamanında tanınmayan ek hatası fırlatır."""
        kod = 'n = 5\nyazdır("{n:xyz}")'
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("tanınan bir ek değil", str(ctx.exception.mesaj))

    def test_json_metin_girinti_parametre_dogrulamasi(self):
        """json_metin girinti parametresi 2.0 gibi tam float/Decimal'leri kabul eder, 2.5 ve mantık türünde hata verir."""
        kod1 = 'yazdır(json_metin({"a": 1}, 2.0))'
        cikti1 = calistir_ve_cikti_al(kod1).strip()
        self.assertIn('"a": 1', cikti1)
        self.assertIn("\n  ", cikti1)

        kod2 = 'json_metin({"a": 1}, 2.5)'
        with self.assertRaises(CalismaZamaniHatasi) as ctx2:
            calistir_ve_cikti_al(kod2)
        self.assertIn("girinti parametresi bir tam sayı veya metin olmalıdır", str(ctx2.exception.mesaj))

        kod3 = 'json_metin({"a": 1}, doğru)'
        with self.assertRaises(CalismaZamaniHatasi) as ctx3:
            calistir_ve_cikti_al(kod3)
        self.assertIn("girinti parametresi bir tam sayı veya metin olmalıdır", str(ctx3.exception.mesaj))

    def test_sirala_anahtar_islevi_ve_siralanabilirlik_hatalari(self):
        """sırala() ölçüt işlevinin eksik parametresini ve sıralanamayan tür hatasını açıkça bildirir."""
        kod_arite = "sırala([1, 2], ekle)"
        with self.assertRaises(CalismaZamaniHatasi) as ctx1:
            calistir_ve_cikti_al(kod_arite)
        self.assertEqual(ctx1.exception.mesaj, "'eleman' parametresine değer verilmedi.")

        kod_sozluk = 'sırala([{"a": 1}, {"b": 2}])'
        with self.assertRaises(CalismaZamaniHatasi) as ctx2:
            calistir_ve_cikti_al(kod_sozluk)
        self.assertIn("'sözlük' türündeki değerler sıralanamaz", str(ctx2.exception.mesaj))

    def test_sirala_ters_kararliligi(self):
        """sırala() reverse=True olduğunda da eşit anahtarlı elemanların orijinal sırasını korur."""
        kod = """
        liste = [
            {"ad": "Ali", "puan": 100},
            {"ad": "Veli", "puan": 100},
            {"ad": "Ayşe", "puan": 90}
        ]
        s = sırala(liste, x => x["puan"], doğru)
        yazdır(s[0]["ad"] + "," + s[1]["ad"] + "," + s[2]["ad"])
        """
        cikti = calistir_ve_cikti_al(kod).strip()
        self.assertEqual(cikti, "Ali,Veli,Ayşe")

    def test_turkce_sira_anahtari_ascii_ve_karisik_tutarliligi(self):
        """turkce_sira_anahtari ASCII ve Türkçe karakterli metinlerde tutarlı sıralama üretir."""
        from petek.calisma import turkce_sira_anahtari
        kelimeler = ["çilek", "armut", "elma", "ışık", "İzmir", "üzüm", "zebra", "banana", "apple"]
        sirali = sorted(kelimeler, key=turkce_sira_anahtari)
        self.assertEqual(sirali, ["apple", "armut", "banana", "çilek", "elma", "ışık", "İzmir", "üzüm", "zebra"])


class TestOneri82(unittest.TestCase):
    """Öneri 8.2: Web sunucusu, çizim eşzamanlılığı ve statik HTML oyun alanı iyileştirmeleri testleri."""

    def test_y5_es_zamanli_calistirma_yarismasi(self):
        """2+ iş parçacığında eşzamanlı petek_kodu_calistir çağrılarının birbirinin çıktı ve SVG durumunu ezmediğini doğrular."""
        from petek.web import petek_kodu_calistir
        import concurrent.futures

        kod_a = """
        çizim_temizle()
        renk("mavi")
        ileri(40)
        yazdır("SONUC_A")
        """
        kod_b = """
        çizim_temizle()
        renk("kırmızı")
        ileri(80)
        yazdır("SONUC_B")
        """

        sonuclar_a = []
        sonuclar_b = []

        def calis_a():
            return petek_kodu_calistir(kod_a)

        def calis_b():
            return petek_kodu_calistir(kod_b)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            gorevler = []
            for _ in range(8):
                gorevler.append(executor.submit(calis_a))
                gorevler.append(executor.submit(calis_b))
            for f in concurrent.futures.as_completed(gorevler):
                res = f.result()
                if "SONUC_A" in res["cikti"]:
                    sonuclar_a.append(res)
                elif "SONUC_B" in res["cikti"]:
                    sonuclar_b.append(res)
                else:
                    self.fail(f"Beklenmeyen çıktı: {res['cikti']}")

        self.assertEqual(len(sonuclar_a), 8)
        self.assertEqual(len(sonuclar_b), 8)

        for res in sonuclar_a:
            self.assertTrue(res["basarili"])
            self.assertEqual(res["cikti"], "SONUC_A")
            self.assertIn("#1E88E5", res["cizim_svg"])  # mavi renk hex
            self.assertNotIn("#E53935", res["cizim_svg"])  # kırmızı renk olmamalı

        for res in sonuclar_b:
            self.assertTrue(res["basarili"])
            self.assertEqual(res["cikti"], "SONUC_B")
            self.assertIn("#E53935", res["cizim_svg"])  # kırmızı renk hex
            self.assertNotIn("#1E88E5", res["cizim_svg"])  # mavi renk olmamalı

    def test_d1_ve_y5_http_isleyici(self):
        """PetekHttpIsleyici ve PetekThreadingHTTPServer ile HTTP uç noktalarını ve sınır kontrollerini test eder."""
        from petek.web import PetekThreadingHTTPServer, PetekHttpIsleyici, WEB_ISTEK_SINIRI
        import threading
        import http.client
        import json

        sunucu = PetekThreadingHTTPServer(("127.0.0.1", 0), PetekHttpIsleyici)
        port = sunucu.server_address[1]
        t = threading.Thread(target=sunucu.serve_forever, daemon=True)
        t.start()

        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)

            # 1. GET /?v=1 (200)
            conn.request("GET", "/?v=1")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("text/html", res.getheader("Content-Type", ""))
            self.assertIsNotNone(res.getheader("Content-Length"))
            body = res.read().decode("utf-8")
            self.assertIn("Petek Canlı Oyun Alanı", body)

            # 2. GET /ornekler?x=2 (200)
            conn.request("GET", "/ornekler?x=2")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("application/json", res.getheader("Content-Type", ""))
            veri = json.loads(res.read().decode("utf-8"))
            self.assertIn("merhaba", veri)

            # 3. GET /bilinmeyen (404)
            conn.request("GET", "/bilinmeyen")
            res = conn.getresponse()
            self.assertEqual(res.status, 404)
            res.read()

            # 4. POST /calistir geçerli kod (200)
            istek_govdesi = json.dumps({"kod": 'yazdır("HTTP_TEST_TAMAM")', "izle": False}).encode("utf-8")
            conn.request("POST", "/calistir", body=istek_govdesi, headers={"Content-Type": "application/json"})
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            sonuc = json.loads(res.read().decode("utf-8"))
            self.assertTrue(sonuc["basarili"])
            self.assertEqual(sonuc["cikti"], "HTTP_TEST_TAMAM")

            # 5. POST /calistir aşırı Content-Length > WEB_ISTEK_SINIRI (413)
            conn.request("POST", "/calistir", headers={"Content-Length": str(WEB_ISTEK_SINIRI + 10)})
            res = conn.getresponse()
            self.assertEqual(res.status, 413)
            sonuc = json.loads(res.read().decode("utf-8"))
            self.assertFalse(sonuc["basarili"])
            self.assertIn("1 MB", sonuc["hata"])

            # 6. POST /calistir geçersiz negatif Content-Length (400)
            conn.request("POST", "/calistir", headers={"Content-Length": "-5"})
            res = conn.getresponse()
            self.assertEqual(res.status, 400)
            sonuc = json.loads(res.read().decode("utf-8"))
            self.assertFalse(sonuc["basarili"])
            self.assertIn("Geçersiz Content-Length", sonuc["hata"])

            conn.close()
        finally:
            sunucu.shutdown()
            sunucu.server_close()
            t.join(timeout=2)

    def test_d6_ve_o8_statik_oyun_alani_senkronizasyonu(self):
        """petek_oyun_alani.html dosyasının oyun_alani_html_uret() ile birebir senkronize olduğunu ve eski kalıntıları içermediğini doğrular."""
        import os
        from petek.web import oyun_alani_html_uret

        html_yolu = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "petek_oyun_alani.html")
        self.assertTrue(os.path.exists(html_yolu))

        with open(html_yolu, "r", encoding="utf-8") as f:
            dosya_icerigi = f.read()

        beklenen = oyun_alani_html_uret()
        self.assertTrue(dosya_icerigi == beklenen,
                        "petek_oyun_alani.html eski: web.py ya da ogretici_motor.js değişmiş. Yeniden üret: python3 ana.py html")

        # Güvenlik ve bağımsızlık kontrolleri
        self.assertNotIn("gstatic.com", dosya_icerigi)
        self.assertNotIn("runPetekJS", dosya_icerigi)
        self.assertIn("Petek Canlı Oyun Alanı", dosya_icerigi)
        self.assertIn("PetekMotoru", dosya_icerigi)
        self.assertIn("GECERLI_RENK_RE", dosya_icerigi)
        self.assertIn("petek --web", dosya_icerigi)


class TestOneri91(unittest.TestCase):
    """Öneri 9.1: 'doğrula()' yerleşik işlevi ve 'petek test' sınav çalıştırıcısı testleri."""

    def setUp(self):
        self.kok_dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.ana_py = os.path.join(self.kok_dizin, "ana.py")
        self.ornekler_dizini = os.path.join(self.kok_dizin, "ornekler")

    def test_dogrula_ve_dogrula_ikizi_gecerli_degerler(self):
        """doğrula / dogrula doğru veya doğrulumsu değerlerde Boş (None) döner ve hata fırlatmaz."""
        from petek.cevirici import cevir_ve_calistir
        from petek.yerlesik import yerlesik_dogrula

        gecerli_degerler = [True, 1, -5, "merhaba", [1, 2], {"anahtar": "değer"}, (1, 2)]
        for deger in gecerli_degerler:
            self.assertIsNone(yerlesik_dogrula(deger))

        # Yorumlayıcı ile deneme
        kod_yorumlayici = """
        değişken sonuc1 = doğrula(doğru)
        değişken sonuc2 = dogrula(1 == 1)
        değişken sonuc3 = doğrula("dolu metin")
        değişken sonuc4 = dogrula([10, 20])
        yazdır(sonuc1, sonuc2, sonuc3, sonuc4)
        """
        cikti = calistir_ve_cikti_al(kod_yorumlayici)
        self.assertEqual(cikti, "boş boş boş boş")

        # Çevirici ile deneme (--hızlı)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod_yorumlayici)
        self.assertEqual(f.getvalue().strip(), "boş boş boş boş")

    def test_dogrula_hatali_degerler_ve_hata_sinifi(self):
        """doğrula / dogrula yanlış veya yanlışsı değerlerde DogrulamaHatasi (ve CalismaZamaniHatasi) fırlatır."""
        from petek.cevirici import cevir_ve_calistir
        from petek.yerlesik import yerlesik_dogrula

        self.assertTrue(issubclass(DogrulamaHatasi, CalismaZamaniHatasi))
        self.assertTrue(issubclass(DogrulamaHatasi, PetekHatasi))

        yanlis_degerler = [False, 0, "", [], None]
        for deger in yanlis_degerler:
            with self.assertRaises(DogrulamaHatasi) as ctx:
                yerlesik_dogrula(deger)
            self.assertIsInstance(ctx.exception, CalismaZamaniHatasi)
            self.assertIn("Doğrulama başarısız.", str(ctx.exception))

        # Yorumlayıcı hatası
        kod_yorumlayici = "doğrula(yanlış)"
        try:
            calistir_ve_cikti_al(kod_yorumlayici)
            self.fail("DogrulamaHatasi fırlatılmalıydı.")
        except DogrulamaHatasi as e:
            self.assertIn("Doğrulama başarısız.", e.mesaj)
            self.assertIn("🐝 [Petek Doğrulama Hatası]", e.bicimlendir())

        # Çevirici hatası
        kod_cevirici = "dogrula(0)"
        try:
            cevir_ve_calistir(kod_cevirici)
            self.fail("DogrulamaHatasi fırlatılmalıydı.")
        except DogrulamaHatasi as e:
            self.assertIn("Doğrulama başarısız.", e.mesaj)
            self.assertIn("🐝 [Petek Doğrulama Hatası]", e.bicimlendir())

    def test_dogrula_dene_yakala_ile_yakalama(self):
        """doğrula tarafından fırlatılan DogrulamaHatasi 'dene ... yakala' ile yakalanabilir."""
        from petek.cevirici import cevir_ve_calistir

        kod = """
        değişken yakalandi = yanlış
        değişken alinan_mesaj = ""
        dene:
            doğrula(yanlış, "Özel test hatası!")
        yakala hata:
            yakalandi = doğru
            alinan_mesaj = hata
        yazdır(yakalandi, alinan_mesaj)
        """
        # Yorumlayıcı
        cikti_yor = calistir_ve_cikti_al(kod)
        self.assertEqual(cikti_yor, "doğru Özel test hatası!")

        # Çevirici
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod)
        self.assertEqual(f.getvalue().strip(), "doğru Özel test hatası!")

    def test_dogrula_mesaj_bicimlendirme(self):
        """Varsayılan mesaj, özel metin mesajı ve metin dışı mesajlar (sayı, dizi vb.) doğru metinleşir."""
        from petek.cevirici import cevir_ve_calistir

        kod = """
        dene:
            doğrula(yanlış)
        yakala h1:
            yazdır("VARS:", h1)

        dene:
            doğrula(yanlış, "Özel metin mesajı")
        yakala h2:
            yazdır("METIN:", h2)

        dene:
            doğrula(yanlış, 42)
        yakala h3:
            yazdır("SAYI:", h3)

        dene:
            doğrula(yanlış, [1, 2, 3])
        yakala h4:
            yazdır("DIZI:", h4)
        """
        # Yorumlayıcı
        cikti = calistir_ve_cikti_al(kod)
        self.assertIn("VARS: Doğrulama başarısız.", cikti)
        self.assertIn("METIN: Özel metin mesajı", cikti)
        self.assertIn("SAYI: 42", cikti)
        self.assertIn("DIZI: [1, 2, 3]", cikti)

        # Çevirici
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod)
        cikti_cev = f.getvalue().strip()
        self.assertIn("VARS: Doğrulama başarısız.", cikti_cev)
        self.assertIn("METIN: Özel metin mesajı", cikti_cev)
        self.assertIn("SAYI: 42", cikti_cev)
        self.assertIn("DIZI: [1, 2, 3]", cikti_cev)

    def test_dogrula_konumlu_ve_adli_argumanlar(self):
        """doğrula ve dogrula hem konumsal hem de 'koşul:', 'kosul:', 'mesaj:' adlı argümanlarıyla çalışır."""
        from petek.cevirici import cevir_ve_calistir
        from petek.yerlesik import yerlesik_dogrula

        # Doğrudan Python fonksiyonunda hem 'kosul=' hem 'koşul=' hem 'mesaj=' desteklenir
        self.assertIsNone(yerlesik_dogrula(kosul=True))
        self.assertIsNone(yerlesik_dogrula(koşul=True))
        self.assertIsNone(yerlesik_dogrula(koşul=True, mesaj="geçer"))
        self.assertIsNone(yerlesik_dogrula(mesaj="geçer", koşul=True))
        self.assertIsNone(yerlesik_dogrula(mesaj="geçer", kosul=True))

        with self.assertRaises(DogrulamaHatasi) as ctx1:
            yerlesik_dogrula(koşul=False, mesaj="python hata 1")
        self.assertEqual(str(ctx1.exception), "python hata 1")

        with self.assertRaises(DogrulamaHatasi) as ctx2:
            yerlesik_dogrula(kosul=False, mesaj="python hata 2")
        self.assertEqual(str(ctx2.exception), "python hata 2")

        kod = """
        doğrula(koşul: doğru)
        dogrula(kosul: doğru)
        doğrula(koşul: doğru, mesaj: "gecer")
        doğrula(mesaj: "gecer", koşul: doğru)
        dogrula(mesaj: "gecer", kosul: doğru)

        dene:
            doğrula(koşul: yanlış, mesaj: "adli hata 1")
        yakala h1:
            yazdır(h1)

        dene:
            dogrula(kosul: yanlış, mesaj: "adli hata 2")
        yakala h2:
            yazdır(h2)
        """
        # Yorumlayıcı
        cikti = calistir_ve_cikti_al(kod)
        self.assertIn("adli hata 1", cikti)
        self.assertIn("adli hata 2", cikti)

        # Çevirici
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod)
        cikti_cev = f.getvalue().strip()
        self.assertIn("adli hata 1", cikti_cev)
        self.assertIn("adli hata 2", cikti_cev)

    def test_cli_test_ornekler_dizini(self):
        """'petek test ornekler/' ve 'petek test --hızlı ornekler/' komutları başarıyla çalışır ve çıkış kodu 0'dır."""
        import subprocess

        # Örnek klasöründe '.beklenen' çıktısı olan her program bir sınavdır (yeni örnek eklenince sayı kendiliğinden artar)
        toplam = sum(1 for ad in os.listdir(os.path.join(self.kok_dizin, "ornekler")) if ad.endswith(".beklenen"))
        self.assertGreaterEqual(toplam, 11)
        ozet = f"{toplam} geçti, 0 kaldı (Toplam: {toplam})"

        # 1. Yorumlayıcı ile 'test ornekler/'
        sonuc = subprocess.run(
            [sys.executable, self.ana_py, "test", "ornekler/"],
            capture_output=True,
            text=True,
            cwd=self.kok_dizin,
        )
        self.assertEqual(sonuc.returncode, 0, f"Hata çıktısı:\n{sonuc.stderr}\n{sonuc.stdout}")
        self.assertIn("[Petek Sınav Çalıştırıcısı]", sonuc.stdout)
        self.assertIn("✓ ornekler/01_merhaba.bal", sonuc.stdout)
        self.assertIn(ozet, sonuc.stdout)

        # 2. Hızlı mod ile 'test --hızlı ornekler/'
        sonuc_hizli = subprocess.run(
            [sys.executable, self.ana_py, "test", "--hızlı", "ornekler/"],
            capture_output=True,
            text=True,
            cwd=self.kok_dizin,
        )
        self.assertEqual(sonuc_hizli.returncode, 0, f"Hata çıktısı:\n{sonuc_hizli.stderr}\n{sonuc_hizli.stdout}")
        self.assertIn("(Hızlı Mod)", sonuc_hizli.stdout)
        self.assertIn("✓ ornekler/01_merhaba.bal", sonuc_hizli.stdout)
        self.assertIn(ozet, sonuc_hizli.stdout)

        # 3. Bayrak biçimi '--test ornekler/'
        sonuc_bayrak = subprocess.run(
            [sys.executable, self.ana_py, "--test", "ornekler/"],
            capture_output=True,
            text=True,
            cwd=self.kok_dizin,
        )
        self.assertEqual(sonuc_bayrak.returncode, 0)
        self.assertIn(ozet, sonuc_bayrak.stdout)

    def test_cli_test_islevleri_basarili_ve_basarisiz(self):
        """test_*, sına_*, sina_* işlevlerinin bağımsız yürütülmesi ve hata raporlaması."""
        import tempfile
        import subprocess

        with tempfile.TemporaryDirectory() as tmpdir:
            # 1. Başarılı testler içeren dosya
            test_kod = """
            işlev test_toplama()
                doğrula(2 + 2 == 4, "toplama hatası")

            işlev sına_carpma()
                doğrula(3 * 3 == 9, "çarpma hatası")

            işlev sina_bolme()
                doğrula(10 / 2 == 5, "bölme hatası")
            """
            dosya_yolu = os.path.join(tmpdir, "test_matematik.bal")
            with open(dosya_yolu, "w", encoding="utf-8") as f:
                f.write(test_kod)

            sonuc = subprocess.run(
                [sys.executable, self.ana_py, "test", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0)
            self.assertIn("✓", sonuc.stdout)
            self.assertIn("test_matematik.bal::test_toplama", sonuc.stdout)
            self.assertIn("test_matematik.bal::sına_carpma", sonuc.stdout)
            self.assertIn("test_matematik.bal::sina_bolme", sonuc.stdout)
            self.assertIn("3 geçti, 0 kaldı (Toplam: 3)", sonuc.stdout)

            # Hızlı modda da doğrula
            sonuc_hizli = subprocess.run(
                [sys.executable, self.ana_py, "test", "--hızlı", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_hizli.returncode, 0)
            self.assertIn("3 geçti, 0 kaldı (Toplam: 3)", sonuc_hizli.stdout)

            # 2. Başarısız sınav içeren dosya ekle
            hatali_kod = """
            işlev test_gecer()
                doğrula(doğru)

            işlev test_kalir()
                doğrula(1 == 2, "bir ikiye esit olamaz")
            """
            hatali_yol = os.path.join(tmpdir, "test_hatali.bal")
            with open(hatali_yol, "w", encoding="utf-8") as f:
                f.write(hatali_kod)

            sonuc_hata = subprocess.run(
                [sys.executable, self.ana_py, "test", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_hata.returncode, 1)
            self.assertIn("✗", sonuc_hata.stdout)
            self.assertIn("test_hatali.bal::test_kalir", sonuc_hata.stdout)
            self.assertIn("bir ikiye esit olamaz", sonuc_hata.stdout)
            self.assertIn("4 geçti, 1 kaldı (Toplam: 5)", sonuc_hata.stdout)

            # Hızlı modda da 4 geçti, 1 kaldı olmalı
            sonuc_hata_hizli = subprocess.run(
                [sys.executable, self.ana_py, "test", "--hızlı", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_hata_hizli.returncode, 1)
            self.assertIn("test_hatali.bal::test_kalir", sonuc_hata_hizli.stdout)
            self.assertIn("4 geçti, 1 kaldı (Toplam: 5)", sonuc_hata_hizli.stdout)

    def test_cli_duz_betik_test_dosyasi(self):
        """İçinde test_* işlevi olmayan düz betiklerin sınav olarak çalıştırılması."""
        import tempfile
        import subprocess

        with tempfile.TemporaryDirectory() as tmpdir:
            dosya_gecer = os.path.join(tmpdir, "sinav_duz_gecer.bal")
            with open(dosya_gecer, "w", encoding="utf-8") as f:
                f.write("değişken a = 10\ndoğrula(a > 0)\n")

            sonuc = subprocess.run(
                [sys.executable, self.ana_py, "test", dosya_gecer],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0)
            self.assertIn("✓", sonuc.stdout)
            self.assertIn("sinav_duz_gecer.bal", sonuc.stdout)
            self.assertIn("1 geçti, 0 kaldı (Toplam: 1)", sonuc.stdout)

            # Başarısız düz betik
            dosya_kalir = os.path.join(tmpdir, "sinav_duz_kalir.bal")
            with open(dosya_kalir, "w", encoding="utf-8") as f:
                f.write("doğrula(yanlış, 'Düz betik hatası')\n")

            sonuc_kalir = subprocess.run(
                [sys.executable, self.ana_py, "test", dosya_kalir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_kalir.returncode, 1)
            self.assertIn("✗", sonuc_kalir.stdout)
            self.assertIn("Düz betik hatası", sonuc_kalir.stdout)
            self.assertIn("0 geçti, 1 kaldı (Toplam: 1)", sonuc_kalir.stdout)

    def test_cli_beklenen_eslesme_ve_farki(self):
        """'.beklenen' dosyası ile eşleşme ve uyuşmazlık diff tespiti."""
        import tempfile
        import subprocess

        with tempfile.TemporaryDirectory() as tmpdir:
            bal_yolu = os.path.join(tmpdir, "test_cikti.bal")
            beklenen_yolu = os.path.join(tmpdir, "test_cikti.beklenen")

            with open(bal_yolu, "w", encoding="utf-8") as f:
                f.write("yazdır('Merhaba Petek')\n")

            with open(beklenen_yolu, "w", encoding="utf-8") as f:
                f.write("Merhaba Petek\n")

            # Eşleşme durumu
            sonuc = subprocess.run(
                [sys.executable, self.ana_py, "test", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc.returncode, 0)
            self.assertIn("✓", sonuc.stdout)

            # Uyuşmazlık durumu
            with open(beklenen_yolu, "w", encoding="utf-8") as f:
                f.write("Farklı Beklenen Çıktı\n")

            sonuc_fark = subprocess.run(
                [sys.executable, self.ana_py, "test", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_fark.returncode, 1)
            self.assertIn("✗", sonuc_fark.stdout)
            self.assertIn("Çıktı beklenen dosya ile uyuşmuyor", sonuc_fark.stdout)
            self.assertIn("-Farklı Beklenen Çıktı", sonuc_fark.stdout)
            self.assertIn("+Merhaba Petek", sonuc_fark.stdout)

    def test_cli_var_olmayan_hedef_ve_bos_dizin(self):
        """Var olmayan hedef verildiğinde ve test dosyası bulunamadığında çıkış kodu 1 olur."""
        import tempfile
        import subprocess

        # 1. Var olmayan hedef
        sonuc_yok = subprocess.run(
            [sys.executable, self.ana_py, "test", "kesinlikle_olmayan_hedef_dizin_xyz/"],
            capture_output=True,
            text=True,
            cwd=self.kok_dizin,
        )
        self.assertEqual(sonuc_yok.returncode, 1)
        self.assertIn("Test hedefi bulunamadı", sonuc_yok.stderr + sonuc_yok.stdout)

        # 2. Test dosyası olmayan boş dizin
        with tempfile.TemporaryDirectory() as tmpdir:
            sonuc_bos = subprocess.run(
                [sys.executable, self.ana_py, "test", tmpdir],
                capture_output=True,
                text=True,
                cwd=self.kok_dizin,
            )
            self.assertEqual(sonuc_bos.returncode, 1)
            self.assertIn("Hiçbir sınav/test dosyası bulunamadı", sonuc_bos.stdout)

    def test_cli_test_json_ve_islev_secimi(self):
        """'petek test --json' tek satır JSON yazar (editör Test Gezgini); 'dosya.bal::işlev' yalnız o işlevi çalıştırır."""
        import json
        import tempfile
        import subprocess

        with tempfile.TemporaryDirectory() as tmpdir:
            dosya = os.path.join(tmpdir, "sinav_json.bal")
            with open(dosya, "w", encoding="utf-8") as f:
                f.write("işlev test_gecer()\n    yazdır(\"iç çıktı\")\n    doğrula(1 == 1)\n\n"
                        "işlev test_kalir()\n    doğrula(1 == 2, \"bir iki değil\")\n")
            with open(os.path.join(tmpdir, "esli.bal"), "w", encoding="utf-8") as f:
                f.write("yazdır(\"a\")\n")
            with open(os.path.join(tmpdir, "esli.beklenen"), "w", encoding="utf-8") as f:
                f.write("b\n")

            sonuc = subprocess.run([sys.executable, self.ana_py, "test", "--json", tmpdir],
                                   capture_output=True, text=True, cwd=self.kok_dizin)
            self.assertEqual(sonuc.returncode, 1)
            satirlar = [s for s in sonuc.stdout.splitlines() if s.strip()]
            self.assertEqual(len(satirlar), 1, sonuc.stdout)  # insan çıktısı karışmaz
            kayit = json.loads(satirlar[0])
            self.assertEqual((kayit["gecen"], kayit["kalan"]), (1, 2))
            dosyalar = {os.path.basename(d["dosya"]): d for d in kayit["dosyalar"]}
            self.assertEqual(dosyalar["esli.bal"]["beklenen"]["beklenen"], "b\n")
            self.assertEqual(dosyalar["esli.bal"]["beklenen"]["alinan"], "a\n")
            sinavlar = {s["ad"]: s for s in dosyalar["sinav_json.bal"]["sinavlar"]}
            self.assertEqual(sinavlar["test_gecer"]["durum"], "gecti")
            self.assertEqual(sinavlar["test_gecer"]["cikti"], "iç çıktı\n")
            hata = sinavlar["test_kalir"]["hata"]
            self.assertEqual((hata["ileti"], hata["satir"], hata["sutun"]), ("bir iki değil", 6, 12))
            self.assertEqual(hata["dosya"], os.path.abspath(dosya))

            # Yalnız seçilen işlev; bulunamayan işlev açık iletiyle kalır
            sonuc = subprocess.run([sys.executable, self.ana_py, "test", f"{dosya}::test_gecer"],
                                   capture_output=True, text=True, cwd=self.kok_dizin)
            self.assertEqual(sonuc.returncode, 0, sonuc.stdout)
            self.assertIn("1 geçti, 0 kaldı (Toplam: 1)", sonuc.stdout)
            self.assertNotIn("test_kalir", sonuc.stdout)
            sonuc = subprocess.run([sys.executable, self.ana_py, "test", f"{dosya}::test_olmayan"],
                                   capture_output=True, text=True, cwd=self.kok_dizin)
            self.assertEqual(sonuc.returncode, 1)
            self.assertIn("'test_olmayan' sınav işlevi bulunamadı.", sonuc.stdout)

            # Var olmayan hedefte JSON'da hata alanı
            sonuc = subprocess.run([sys.executable, self.ana_py, "test", "--json", os.path.join(tmpdir, "yok.bal")],
                                   capture_output=True, text=True, cwd=self.kok_dizin)
            self.assertEqual(sonuc.returncode, 1)
            self.assertIn("Test hedefi bulunamadı", json.loads(sonuc.stdout)["hata"])


class TestBloklarGirintiyleBiterVeAdim(unittest.TestCase):
    """Kullanıcı kararları (2026-11-27): 'son' blok kapatıcısı hiçbir blokta yok, bloklar yalnız girintiyle biter;
    aralık döngüsünde adımın asıl yeri 'A .. B arası N adım her x için' (eski yerler kabul edilir)."""

    def _sozdizim_hatasi(self, kod):
        with self.assertRaises(SozdizimHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        return ctx.exception

    def _uyarilar(self, kod):
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al(), dosya_adi="<test>",
                                  kaynak_kod=cozumleyici.kaynak_kod).ayristir()
        uyari, cikti = io.StringIO(), io.StringIO()
        with redirect_stdout(cikti):
            Yorumlayici(dosya_adi="<test>", kaynak_kod=cozumleyici.kaynak_kod, uyari_akisi=uyari).yorumla(ast)
        return re.sub(r"\x1b\[[0-9;]*m", "", uyari.getvalue())

    def test_son_tasima_ipucuyla_hata(self):
        for kod in ("eğer doğru ise\n    yazdır(1)\nson\n",
                    "1 .. 3 arası her i için\n    yazdır(i)\n    son\n",
                    "işlev f()\n    döndür 1\nson\nyazdır(f())\n",
                    "işlev f() son\n",
                    "dene\n    yazdır(1)\nyakala e\n    yazdır(e)\nson\n",
                    "kalıp K son\n"):
            with self.subTest(kod=kod):
                h = self._sozdizim_hatasi(kod)
                self.assertIn("'son' artık kullanılmıyor", h.mesaj)
                self.assertIn("girintiyi geri al", h.ipucu)

    def test_son_yumusak_kelime_olarak_ad(self):
        kod = "son = [1, 2, 3][-1]\nyazdır(son)\nyazdır(son + 1)\nkalıp K:\n    son = 7\nyazdır(K().son)\n"
        self.assertEqual(calistir_ve_cikti_al(kod).split(), ["3", "4", "7"])

    def test_bos_blok_bos_ile_yazilir(self):
        kod = "eğer doğru ise\n    boş\ndene\n    yazdır(1 / 0)\nyakala\n    boş\nyazdır(\"tamam\")\n"
        self.assertEqual(calistir_ve_cikti_al(kod), "tamam")

    def test_girintisiz_secim_ve_kalip_acik_hata(self):
        self.assertIn("girintili", self._sozdizim_hatasi("x = 1\nx değerine göre\n1 ise yazdır(1)\n").mesaj)
        self.assertIn("girintili", self._sozdizim_hatasi("kalıp K\na = 1\n").mesaj)

    def test_ic_ice_bloklar_girintiyle_dogru_kapanir(self):
        kod = """
        1 .. 3 arası her i için
            eğer i == 2 ise
                yazdır("iki")
            değilse
                1 .. 2 arası her j için
                    yazdır(i * 10 + j)
        yazdır("bitti")
        """
        self.assertEqual(calistir_ve_cikti_al(kod).split(), ["11", "12", "iki", "31", "32", "bitti"])

    def test_adim_asil_bicim_ve_eski_yerler(self):
        kod = """
        2 .. 10 arası 2 adım her çift için
            yazdır(çift)
        değişken k = 3
        10 .. 1 arası -k adım her i için
            yazdır(i)
        1 .. 7 arası (k - 1) adım her j için:
            yazdır(j)
        1 .. 5 adım 2 arası her a için
            yazdır(a)
        1 .. 5 arası adım 2 her b için
            yazdır(b)
        1 .. 5 arası her c için adım 2
            yazdır(c)
        1 .. 6 arası üçer her d için
            yazdır(d)
        """
        self.assertEqual(calistir_ve_cikti_al(kod).split(),
                         "2 4 6 8 10 10 7 4 1 1 3 5 7 1 3 5 1 3 5 1 3 5 1 4".split())

    def test_adim_yazim_hatalari(self):
        self.assertIn("'2' yerine 'her'", self._sozdizim_hatasi("1 .. 10 arası 2 her i için\n    yazdır(i)\n").mesaj)
        self.assertIn("'adım' kelimesi bekleniyordu",
                      self._sozdizim_hatasi("1 .. 10 arası 2 3 adım her i için\n    yazdır(i)\n").mesaj)

    def test_degiskenle_verilen_negatif_adimda_bos_aralik_uyarisi_yok(self):
        self.assertEqual(self._uyarilar("değişken k = 2\n10 .. 1 arası -k adım her i için\n    boş\n"), "")
        uyari = self._uyarilar("5 .. 1 arası her i için\n    boş\nyazdır(aralık(4, 2))\n")
        self.assertIn("Geri saymak için '5 .. 1 arası -1 adım her i için'", uyari)
        self.assertIn("Geri saymak için 'aralık(4, 2, -1)'", uyari)


class TestOneri92(unittest.TestCase):
    """Öneri 9.2: 'kullan ... olarak ...' ad alanı (namespace) desteği testleri."""

    def setUp(self):
        self.kok_dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def _calistir_yorumlayici(self, kod, dosya_adi="<test>", guvenli_mod=False):
        f = io.StringIO()
        with redirect_stdout(f):
            coz = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
            kaynak = coz.kaynak_kod
            belirtecler = coz.belirtecleri_al()
            ayristirici = SozdizimCozumleyici(belirtecler, dosya_adi=dosya_adi, kaynak_kod=kaynak)
            ast = ayristirici.ayristir()
            yorumlayici = Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=kaynak, guvenli_mod=guvenli_mod)
            yorumlayici.yorumla(ast)
        return f.getvalue().strip()

    def _calistir_cevirici(self, kod, dosya_adi="<test>", guvenli_mod=False):
        from petek.cevirici import cevir_ve_calistir
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi=dosya_adi, guvenli_mod=guvenli_mod)
        return f.getvalue().strip()

    def _calistir_diferansiyel(self, kod, dosya_adi="<test>", guvenli_mod=False):
        c_yor = self._calistir_yorumlayici(kod, dosya_adi=dosya_adi, guvenli_mod=guvenli_mod)
        c_cev = self._calistir_cevirici(kod, dosya_adi=dosya_adi, guvenli_mod=guvenli_mod)
        self.assertEqual(c_yor, c_cev, f"Yorumlayıcı ve çevirici çıktıları uyuşmuyor:\nYorumlayıcı: {c_yor}\nÇevirici: {c_cev}")
        return c_yor

    def _dosyada_calistir_diferansiyel(self, kod, dosya_yolu, guvenli_mod=False):
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(kod)
        return self._calistir_diferansiyel(kod, dosya_adi=dosya_yolu, guvenli_mod=guvenli_mod)

    def _dosyada_calistir_yorumlayici(self, kod, dosya_yolu, guvenli_mod=False):
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(kod)
        return self._calistir_yorumlayici(kod, dosya_adi=dosya_yolu, guvenli_mod=guvenli_mod)

    def _dosyada_calistir_cevirici(self, kod, dosya_yolu, guvenli_mod=False):
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(kod)
        return self._calistir_cevirici(kod, dosya_adi=dosya_yolu, guvenli_mod=guvenli_mod)

    def test_01_modul_takma_ad_ve_izolasyon(self):
        """1. 'kullan \"mat.bal\" olarak m' ile yükleme: m.topla, m.pi çalışır; topla ve oran doğrudan tanımsız kalır."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            mat_yol = os.path.join(td, "mat.bal")
            with open(mat_yol, "w", encoding="utf-8") as f:
                f.write("işlev topla(a, b):\n    döndür a + b\n\nsabit pi = 3.14\nsabit oran = 2.5\n")

            ana_yol = os.path.join(td, "ana.bal")
            kod_gecerli = """
kullan "mat.bal" olarak m
yazdır(m.topla(3, 5))
yazdır(m.pi)
yazdır(m.oran)
"""
            cikti = self._dosyada_calistir_diferansiyel(kod_gecerli, ana_yol)
            self.assertEqual(cikti, "8\n3.14\n2.5")

            # İzolasyon denetimi: 'topla' doğrudan çağrılamaz
            kod_izolasyon_topla = """
kullan "mat.bal" olarak m
topla(3, 5)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_yorumlayici(kod_izolasyon_topla, ana_yol)
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_cevirici(kod_izolasyon_topla, ana_yol)

            # İzolasyon denetimi: 'oran' doğrudan erişilemez
            kod_izolasyon_oran = """
kullan "mat.bal" olarak m
yazdır(oran)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_yorumlayici(kod_izolasyon_oran, ana_yol)
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_cevirici(kod_izolasyon_oran, ana_yol)

            # İzolasyon denetimi: 'mat' otomatik bağlanmaz
            kod_izolasyon_mat = """
kullan "mat.bal" olarak m
mat.topla(3, 5)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_yorumlayici(kod_izolasyon_mat, ana_yol)
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_cevirici(kod_izolasyon_mat, ana_yol)

            # İzolasyon denetimi: modül içindeki 'pi = 3.14' çağıranın yerleşik 'pi' değerini ezmez
            kod_izolasyon_pi = """
kullan "mat.bal" olarak m
yazdır(m.pi == 3.14, pi == 3.14)
"""
            cikti_pi = self._dosyada_calistir_diferansiyel(kod_izolasyon_pi, ana_yol)
            self.assertEqual(cikti_pi, "doğru yanlış")

    def test_02_cizim_kovani_takma_ad_ve_guvenli_mod(self):
        """2. 'kullan cizim olarak cz' ve 'kullan \"cizim\" olarak cz': cz.ileri, cz.konum çalışır; doğrudan simgeler sızmaz."""
        for hedef_ifadesi in ["cizim", '"cizim"']:
            kod = f"""
kullan {hedef_ifadesi} olarak cz
cz.cizim_temizle()
cz.ileri(25)
değişken p = cz.konum()
yazdır(p[0], p[1])
"""
            # Normal modda diferansiyel test
            cikti = self._calistir_diferansiyel(kod)
            self.assertEqual(cikti, "0 25")

            # Güvenli modda (web oyun alanı) diferansiyel test
            cikti_guvenli = self._calistir_diferansiyel(kod, guvenli_mod=True)
            self.assertEqual(cikti_guvenli, "0 25")

            # İzolasyon denetimi: 'cizim' / 'çizim' kapsama sızmamalı
            kod_izolasyon_cizim = f"""
kullan {hedef_ifadesi} olarak cz
cizim.ileri(25)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._calistir_yorumlayici(kod_izolasyon_cizim)
            with self.assertRaises(CalismaZamaniHatasi):
                self._calistir_cevirici(kod_izolasyon_cizim)

            kod_izolasyon_cizim2 = f"""
kullan {hedef_ifadesi} olarak cz
çizim.ileri(25)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._calistir_yorumlayici(kod_izolasyon_cizim2)
            with self.assertRaises(CalismaZamaniHatasi):
                self._calistir_cevirici(kod_izolasyon_cizim2)

    def test_03_ayni_adli_islevler_farkli_modullerde_cakismasiz(self):
        """3. 'a.bal' ve 'b.bal' içindeki 'hesapla()' ad alanı takma adlarıyla çakışmadan çağrılabilir."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "a.bal"), "w", encoding="utf-8") as f:
                f.write("işlev hesapla():\n    döndür 10\n")
            with open(os.path.join(td, "b.bal"), "w", encoding="utf-8") as f:
                f.write("işlev hesapla():\n    döndür 20\n")

            ana_yol = os.path.join(td, "ana.bal")
            kod = """
kullan "a.bal" olarak mod_a
kullan "b.bal" olarak mod_b
yazdır(mod_a.hesapla(), mod_b.hesapla())
"""
            cikti = self._dosyada_calistir_diferansiyel(kod, ana_yol)
            self.assertEqual(cikti, "10 20")

            # Kapsamda çıplak 'hesapla' bulunmamalı
            kod_cakisma = """
kullan "a.bal" olarak mod_a
kullan "b.bal" olarak mod_b
hesapla()
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_yorumlayici(kod_cakisma, ana_yol)
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_cevirici(kod_cakisma, ana_yol)

    def test_04_geriye_donuk_uyumluluk(self):
        """4. Mevcut 'kullan \"mat.bal\"' ve 'kullan cizim' hem doğrudan hem modül adıyla erişilebilir kalmalı."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("işlev topla(a, b):\n    döndür a + b\n")

            ana_yol = os.path.join(td, "ana.bal")
            kod_mat = """
kullan "mat.bal"
yazdır(topla(2, 3), mat.topla(2, 3))
"""
            cikti_mat = self._dosyada_calistir_diferansiyel(kod_mat, ana_yol)
            self.assertEqual(cikti_mat, "5 5")

        kod_cizim = """
kullan cizim
cizim_temizle()
ileri(10)
değişken p = cizim.konum()
yazdır(p[0], p[1])
"""
        cikti_cizim = self._calistir_diferansiyel(kod_cizim)
        self.assertEqual(cikti_cizim, "0 10")

    def test_05_yumusak_anahtar_kelime_uyumlulugu(self):
        """5. 'olarak' yumuşak anahtar kelimesi değişken, işlev ve parametre adı olarak sorunsuz kullanılabilir."""
        kod_degisken_ve_parametre = """
değişken olarak = 42
işlev katla(olarak):
    döndür olarak * 2
yazdır(olarak, katla(5))
"""
        cikti1 = self._calistir_diferansiyel(kod_degisken_ve_parametre)
        self.assertEqual(cikti1, "42 10")

        kod_islev_adi = """
işlev olarak(x):
    döndür x + 10
yazdır(olarak(5))
"""
        cikti2 = self._calistir_diferansiyel(kod_islev_adi)
        self.assertEqual(cikti2, "15")

    def test_06_islev_govdesi_icinde_kullan_olarak(self):
        """6. İşlev gövdesi içinde 'kullan ... olarak ...' yerel kapsamda doğru çalışır ve dış kapsama sızmaz."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("işlev topla(a, b):\n    döndür a + b\n")

            ana_yol = os.path.join(td, "ana.bal")
            kod = """
işlev hesap():
    kullan "mat.bal" olarak m_yerel
    döndür m_yerel.topla(100, 200)

yazdır(hesap())
"""
            cikti = self._dosyada_calistir_diferansiyel(kod, ana_yol)
            self.assertEqual(cikti, "300")

            # Dış kapsamda 'm_yerel' tanımsız olmalı
            kod_dis_erisim = """
işlev hesap():
    kullan "mat.bal" olarak m_yerel
    döndür m_yerel.topla(100, 200)

hesap()
yazdır(m_yerel)
"""
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_yorumlayici(kod_dis_erisim, ana_yol)
            with self.assertRaises(CalismaZamaniHatasi):
                self._dosyada_calistir_cevirici(kod_dis_erisim, ana_yol)

    def test_07_sozdizimi_hatalari(self):
        """7. 'kullan ... <ad> olarak' ve 'kullan ... olarak <ad>' hatalı kullanımlarında SozdizimHatasi fırlatılır."""
        hatali_kodlar = [
            ('kullan "cizim" olarak\n', "'olarak'"),
            ('kullan "cizim" olarak ve\n', "ve"),
            ('kullan "cizim" olarak 123\n', "'olarak'"),
            ('kullan "cizim" ve olarak\n', "ve"),
            ('kullan cizim ve olarak\n', "ve"),
            ('kullan "cizim" 123 olarak\n', "'olarak'"),
            ('kullan cizim 123 olarak\n', "'olarak'"),
            ('# kip: sistem\nkullan "mat" m olarak\n', "Sistem kipinde modül takma adı"),
        ]
        for kod, beklenen_metin in hatali_kodlar:
            coz = SozcukCozumleyici(kod)
            ayr = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod)
            with self.assertRaises(SozdizimHatasi) as ctx:
                ayr.ayristir()
            self.assertIn(beklenen_metin, ctx.exception.mesaj)

    def test_08_yerlesikler_ad_alanina_sizmaz(self):
        """8. İç içe yerleşiklerin ('yazdır' vb.) ad alanı sözlüğüne sızmadığı yorumlayıcı ve çeviricide doğrulanır."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("işlev topla(a, b):\n    döndür a + b\n")

            ana_yol = os.path.join(td, "ana.bal")
            kod = """
kullan "mat.bal" olarak m
yazdır("yazdır" m içinde, "liste" m içinde, "sayı" m içinde, "topla" m içinde)
"""
            cikti = self._dosyada_calistir_diferansiyel(kod, ana_yol)
            self.assertEqual(cikti, "yanlış yanlış yanlış doğru")

    def test_09_turkce_sontaki_kullan_ad_olarak(self):
        """9. Asıl Türkçe yazım 'kullan <modül> <ad> olarak' (tırnaklı, yalın ve ifadeli) iki yolda ve LSP'de çalışır."""
        import io
        import tempfile
        from petek.lsp import PetekDilSunucusu

        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "mat.bal"), "w", encoding="utf-8") as f:
                f.write("sabit PI = 3.14\nişlev topla(a, b)\n    döndür a + b\n")
            ana_yol = os.path.join(td, "ana.bal")

            for kod in (
                'kullan "mat.bal" m olarak\nyaz(m.topla(3, 4), m.PI)\n',
                'kullan mat m olarak\nyaz(m.topla(3, 4), m.PI)\n',
                'kullan "ma" + "t.bal" m olarak\nyaz(m.topla(3, 4), m.PI)\n',
                'kullan mat; yaz(topla(3, 4), PI)\n',
            ):
                with self.subTest(kod=kod.splitlines()[0]):
                    self.assertEqual(self._dosyada_calistir_diferansiyel(kod, ana_yol), "7 3.14")

        # Dahili çizim kovanı: tırnaklı ve yalın
        for hedef in ('"cizim"', 'cizim'):
            kod = f'kullan {hedef} cz olarak\ncz.çizim_temizle()\ncz.ileri(10)\nyaz(cz.konum())\n'
            self.assertEqual(self._calistir_diferansiyel(kod), "[0, 10]")

        # LSP hover + documentSymbol + semanticTokens yeni yazımı doğru çözümler
        uri = "dosya:///yeni_kullan.bal"
        lsp_kod = 'kullan "cizim" cz olarak\ncz.ileri(5)\n'
        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(), cikti_akisi=io.BytesIO())
        sunucu.belgeler[uri] = lsp_kod
        hover = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 1, "character": 0}})
        self.assertIsNotNone(hover)
        self.assertIn('kullan "cizim" cz olarak', hover["contents"]["value"])
        semboller = sunucu.textDocument_documentSymbol({"textDocument": {"uri": uri}})
        cz_s = next(s for s in semboller if s["name"] == "cz")
        self.assertEqual(cz_s["range"]["start"], {"line": 0, "character": 15})
        self.assertEqual(cz_s["range"]["end"], {"line": 0, "character": 17})


class TestOneri93(unittest.TestCase):
    """Görev 9.3: Hafif LSP Sunucusu ('lsp.py' + 'petek lsp') ve GitHub Actions CI Testleri."""

    def _lsp_mesaj_paketi(self, yontem, params=None, istek_id=None):
        import json
        mesaj = {"jsonrpc": "2.0", "method": yontem}
        if params is not None:
            mesaj["params"] = params
        if istek_id is not None:
            mesaj["id"] = istek_id
        govde = json.dumps(mesaj, ensure_ascii=False).encode("utf-8")
        return f"Content-Length: {len(govde)}\r\n\r\n".encode("latin1") + govde

    def _lsp_yanitlari_ayristir(self, cikti_bytes):
        import io, json
        from petek.lsp import _AkisOkuyucu
        yanitlar = []
        akim = io.BytesIO(cikti_bytes)
        okuyucu = _AkisOkuyucu(akim)
        while True:
            satir = okuyucu.satir_oku()
            if not satir:
                break
            satir_str = satir.decode("latin1").strip()
            if ":" in satir_str:
                k, v = satir_str.split(":", 1)
                if k.strip().lower() == "content-length":
                    uzunluk = int(v.strip())
                    while True:
                        bos = okuyucu.satir_oku()
                        if not bos or bos.strip() == b"":
                            break
                    govde = okuyucu.bayt_oku(uzunluk)
                    yanitlar.append(json.loads(govde.decode("utf-8")))
        return yanitlar

    def test_01_yasam_dongusu_ve_cerceveleme(self):
        """1. Content-Length çerçeveleme ve initialize -> initialized -> shutdown -> exit yaşam döngüsü."""
        from petek.lsp import PetekDilSunucusu
        import io

        # a) Temiz Kapanma: shutdown ardından exit -> çıkış kodu 0
        girdi_verisi = (
            self._lsp_mesaj_paketi("initialize", {"capabilities": {}}, istek_id=1) +
            self._lsp_mesaj_paketi("initialized", {}) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=2) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        cikis_kodu = sunucu.calistir()
        self.assertEqual(cikis_kodu, 0)

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        self.assertEqual(len(yanitlar), 2)

        # initialize yanıtı
        self.assertEqual(yanitlar[0]["id"], 1)
        self.assertIn("capabilities", yanitlar[0]["result"])
        caps = yanitlar[0]["result"]["capabilities"]
        self.assertEqual(caps["textDocumentSync"], 1)
        self.assertTrue(caps["hoverProvider"])
        self.assertTrue(caps["documentSymbolProvider"])
        self.assertEqual(caps["completionProvider"]["triggerCharacters"], ["."])
        self.assertEqual(yanitlar[0]["result"]["serverInfo"]["name"], "petek-lsp")

        # shutdown yanıtı
        self.assertEqual(yanitlar[1]["id"], 2)
        self.assertIsNone(yanitlar[1]["result"])

        # b) Shutdown Olmadan Exit -> çıkış kodu 1
        girdi_anormal = io.BytesIO(self._lsp_mesaj_paketi("exit"))
        cikti_anormal = io.BytesIO()
        sunucu_anormal = PetekDilSunucusu(girdi_akisi=girdi_anormal, cikti_akisi=cikti_anormal)
        cikis_kodu_anormal = sunucu_anormal.calistir()
        self.assertEqual(cikis_kodu_anormal, 1)

    def test_02_tanilama_didopen_didchange_didclose(self):
        """2. didOpen ve didChange üzerinde publishDiagnostics üretimi ve didClose temizliği."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///test.bal"
        # 1. didOpen hatalı sözdizim
        hatali_kod = "değişken x = \n"
        # 2. didChange düzeltilmiş kod
        duzgun_kod = "değişken x = 42\n"
        # 3. didClose
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": hatali_kod}
            }) +
            self._lsp_mesaj_paketi("textDocument/didChange", {
                "textDocument": {"uri": uri},
                "contentChanges": [{"text": duzgun_kod}]
            }) +
            self._lsp_mesaj_paketi("textDocument/didClose", {
                "textDocument": {"uri": uri}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=10) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        cikis = sunucu.calistir()
        self.assertEqual(cikis, 0)

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        bildirimler = [y for y in yanitlar if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler), 3)

        # 1. bildirim: hatayı içermeli
        diag1 = bildirimler[0]["params"]["diagnostics"]
        self.assertGreater(len(diag1), 0)
        self.assertEqual(diag1[0]["severity"], 1)
        self.assertEqual(diag1[0]["source"], "petek")
        self.assertEqual(diag1[0]["range"]["start"]["line"], 0)

        # 2. bildirim: temizlenmiş olmalı (boş liste)
        diag2 = bildirimler[1]["params"]["diagnostics"]
        self.assertEqual(len(diag2), 0)

        # 3. bildirim: kapatılınca boş teşhis
        diag3 = bildirimler[2]["params"]["diagnostics"]
        self.assertEqual(len(diag3), 0)
        self.assertNotIn(uri, sunucu.belgeler)

    def test_03_tamamlama_completion(self):
        """3. Genel tamamlama ve 'cizim' modülü nokta öneki (cz.) tamamlaması."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///deneme.bal"
        kod = """
kullan "cizim" olarak cz
işlev topla(a, b):
    döndür a + b
değişken sayac = 100
cz.
"""
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            # 1. İstek: 'cz.' sonrası tamamlama (5. satır, 3. karakter)
            self._lsp_mesaj_paketi("textDocument/completion", {
                "textDocument": {"uri": uri},
                "position": {"line": 5, "character": 3}
            }, istek_id=1) +
            # 2. İstek: 'ya' genel tamamlama
            self._lsp_mesaj_paketi("textDocument/completion", {
                "textDocument": {"uri": uri},
                "position": {"line": 2, "character": 0}
            }, istek_id=2) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=3) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        sunucu.calistir()

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        yanit_map = {y.get("id"): y.get("result") for y in yanitlar if "id" in y}

        # 1. 'cz.' modül tamamlaması: cizim işlevleri gelmeli
        cz_items = yanit_map[1]["items"]
        cz_labels = [it["label"] for it in cz_items]
        self.assertIn("ileri", cz_labels)
        self.assertIn("petek_çiz", cz_labels)
        self.assertIn("sağa_dön", cz_labels)

        # 2. Genel tamamlama: yerleşikler ve belgedeki tanımlar gelmeli
        genel_items = yanit_map[2]["items"]
        genel_labels = [it["label"] for it in genel_items]
        self.assertIn("yazdır", genel_labels)
        self.assertIn("doğrula", genel_labels)
        self.assertIn("topla", genel_labels)
        self.assertIn("sayac", genel_labels)
        self.assertIn("cz", genel_labels)

    def test_04_hover_bilgisi(self):
        """4. Yerleşik ve belge içi tanımlar için Markdown hover bilgisi."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///hover.bal"
        kod = """
işlev kare(sayi):
    döndür sayi * sayi

sabit HIZ = 120
doğrula(doğru)
"""
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            # 1. 'kare' işlevi hover (satır 1, karakter 8)
            self._lsp_mesaj_paketi("textDocument/hover", {
                "textDocument": {"uri": uri},
                "position": {"line": 1, "character": 8}
            }, istek_id=1) +
            # 2. 'HIZ' sabiti hover (satır 4, karakter 7)
            self._lsp_mesaj_paketi("textDocument/hover", {
                "textDocument": {"uri": uri},
                "position": {"line": 4, "character": 7}
            }, istek_id=2) +
            # 3. 'doğrula' yerleşiği hover (satır 5, karakter 3)
            self._lsp_mesaj_paketi("textDocument/hover", {
                "textDocument": {"uri": uri},
                "position": {"line": 5, "character": 3}
            }, istek_id=3) +
            # 4. Bilinmeyen sözcük
            self._lsp_mesaj_paketi("textDocument/hover", {
                "textDocument": {"uri": uri},
                "position": {"line": 0, "character": 0}
            }, istek_id=4) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=5) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        sunucu.calistir()

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        yanit_map = {y.get("id"): y.get("result") for y in yanitlar if "id" in y}

        # 1. İşlev hover
        hover1 = yanit_map[1]
        self.assertIsNotNone(hover1)
        self.assertIn("işlev kare(sayi)", hover1["contents"]["value"])

        # 2. Sabit hover
        hover2 = yanit_map[2]
        self.assertIsNotNone(hover2)
        self.assertIn("sabit HIZ", hover2["contents"]["value"])

        # 3. Yerleşik doğrula hover
        hover3 = yanit_map[3]
        self.assertIsNotNone(hover3)
        self.assertIn("doğrula", hover3["contents"]["value"])
        self.assertIn("koşul", hover3["contents"]["value"])

        # 4. Bilinmeyen
        hover4 = yanit_map[4]
        self.assertIsNone(hover4)

    def test_05_belge_sembolleri_document_symbol(self):
        """5. Belgedeki işlev, kalıp (metot ve alanlar dahil), değişken ve modül sembolleri."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///sembol.bal"
        kod = """
kullan "cizim" olarak cz
sabit LIMIT = 50

işlev topla(x, y):
    döndür x + y

kalıp Kovan:
    değişken petek_sayisi = 10
    işlev bal_ekle(miktar):
        döndür miktar
"""
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            self._lsp_mesaj_paketi("textDocument/documentSymbol", {
                "textDocument": {"uri": uri}
            }, istek_id=1) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=2) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        sunucu.calistir()

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        yanit_map = {y.get("id"): y.get("result") for y in yanitlar if "id" in y}

        semboller = yanit_map[1]
        adlar = {s["name"]: s for s in semboller}

        # Modül
        self.assertIn("cz", adlar)
        self.assertEqual(adlar["cz"]["kind"], 2)

        # Sabit
        self.assertIn("LIMIT", adlar)
        self.assertEqual(adlar["LIMIT"]["kind"], 14)

        # İşlev
        self.assertIn("topla", adlar)
        self.assertEqual(adlar["topla"]["kind"], 12)

        # Kalıp ve çocukları (alan ve metot)
        self.assertIn("Kovan", adlar)
        kovan = adlar["Kovan"]
        self.assertEqual(kovan["kind"], 5)
        cocuk_adlari = {c["name"]: c for c in kovan.get("children", [])}
        self.assertIn("petek_sayisi", cocuk_adlari)
        self.assertEqual(cocuk_adlari["petek_sayisi"]["kind"], 8)
        self.assertIn("bal_ekle", cocuk_adlari)
        self.assertEqual(cocuk_adlari["bal_ekle"]["kind"], 6)

    def test_06_bilinmeyen_yontem_ve_cli_entegrasyonu(self):
        """6. Bilinmeyen istekte -32601 hata kodu ve CLI 'ana.py lsp' stdin kapanma davranışı."""
        from petek.lsp import PetekDilSunucusu
        import io
        import subprocess

        # a) Bilinmeyen istek ve bildirim
        girdi_verisi = (
            self._lsp_mesaj_paketi("olmayan/istek", {}, istek_id=42) +
            self._lsp_mesaj_paketi("olmayan/bildirim", {}) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=43) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(girdi_verisi)
        cikti = io.BytesIO()

        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        sunucu.calistir()

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        hata_yaniti = next((y for y in yanitlar if y.get("id") == 42), None)
        self.assertIsNotNone(hata_yaniti)
        self.assertIn("error", hata_yaniti)
        self.assertEqual(hata_yaniti["error"]["code"], -32601)

        # b) CLI entegrasyonu: python3 ana.py lsp stdin kapanınca 0 kodu ile çıkmalı
        cli_res = subprocess.run(
            [sys.executable, "ana.py", "lsp"],
            input=b"",
            capture_output=True,
            timeout=5
        )
        self.assertEqual(cli_res.returncode, 0)

        cli_flag_res = subprocess.run(
            [sys.executable, "ana.py", "--lsp"],
            input=b"",
            capture_output=True,
            timeout=5
        )
        self.assertEqual(cli_flag_res.returncode, 0)

    def test_07_ci_is_akisi_dogrulamasi(self):
        """7. GitHub Actions CI iş akışı dosyasının (.github/workflows/ci.yml) varlığı ve içeriği."""
        ci_yolu = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".github", "workflows", "ci.yml")
        self.assertTrue(os.path.exists(ci_yolu), f"CI dosyası bulunamadı: {ci_yolu}")

        with open(ci_yolu, "r", encoding="utf-8") as f:
            icerik = f.read()

        # Tetikleyiciler (yayın deposunun varsayılan dalı main)
        self.assertIn("- main", icerik)
        self.assertIn("master", icerik)
        self.assertIn("gelistirme", icerik)
        self.assertIn("push:", icerik)
        self.assertIn("pull_request:", icerik)

        # Platform ve matris
        self.assertIn("ubuntu-latest", icerik)
        for surum in ["3.10", "3.11", "3.12", "3.13"]:
            self.assertIn(surum, icerik)

        # Test ve kontrol adımları
        self.assertIn("compileall", icerik)
        self.assertIn("test_petek.py", icerik)
        self.assertIn("test_ornekler.py", icerik)
        self.assertIn("test_editor.py", icerik)
        self.assertIn("test_cevirici.py", icerik)
        self.assertIn("python3 ana.py test ornekler/", icerik)
        self.assertIn("python3 ana.py test --hızlı ornekler/", icerik)

    def test_08_bozuk_json_ve_dayanikli_lsp(self):
        """8. LSP sunucusu bozuk JSON, geçersiz UTF-8 veya 10MB üstü isteklerde -32700 döner ve döngüyü sürdürür."""
        from petek.lsp import PetekDilSunucusu

        # a) Bozuk JSON ardından geçerli istekler gelince sunucu kapanmamalı
        bozuk_govde = b"{ bu bozuk bir json metnidir"
        bozuk_paket = f"Content-Length: {len(bozuk_govde)}\r\n\r\n".encode("latin1") + bozuk_govde

        istekler = (
            bozuk_paket +
            self._lsp_mesaj_paketi("initialize", {"capabilities": {}}, istek_id=1) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=2) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi = io.BytesIO(istekler)
        cikti = io.BytesIO()
        sunucu = PetekDilSunucusu(girdi_akisi=girdi, cikti_akisi=cikti)
        cikis_kodu = sunucu.calistir()
        self.assertEqual(cikis_kodu, 0)

        yanitlar = self._lsp_yanitlari_ayristir(cikti.getvalue())
        self.assertGreaterEqual(len(yanitlar), 2)
        # İlk yanıt -32700 Parse error olmalı
        self.assertIn("error", yanitlar[0])
        self.assertEqual(yanitlar[0]["error"]["code"], -32700)
        # Sonraki initialize yanıtı başarılı olmalı
        self.assertEqual(yanitlar[1]["id"], 1)
        self.assertIn("result", yanitlar[1])

        # b) Aşırı büyük (10 MB üstü) Content-Length başlığı reddedilmeli
        dev_paket = b"Content-Length: 15000000\r\n\r\n" + (
            self._lsp_mesaj_paketi("initialize", {"capabilities": {}}, istek_id=10) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=11) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi_dev = io.BytesIO(dev_paket)
        cikti_dev = io.BytesIO()
        sunucu_dev = PetekDilSunucusu(girdi_akisi=girdi_dev, cikti_akisi=cikti_dev)
        cikis_dev = sunucu_dev.calistir()
        self.assertEqual(cikis_dev, 0)
        yanitlar_dev = self._lsp_yanitlari_ayristir(cikti_dev.getvalue())
        self.assertGreaterEqual(len(yanitlar_dev), 2)
        self.assertEqual(yanitlar_dev[0]["error"]["code"], -32700)
        self.assertEqual(yanitlar_dev[1]["id"], 10)

        # c) Sayı olmayan Content-Length başlığı reddedilmeli
        gecersiz_paket = b"Content-Length: gecersiz\r\n\r\n" + (
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=20) +
            self._lsp_mesaj_paketi("exit")
        )
        girdi_gecersiz = io.BytesIO(gecersiz_paket)
        cikti_gecersiz = io.BytesIO()
        sunucu_gecersiz = PetekDilSunucusu(girdi_akisi=girdi_gecersiz, cikti_akisi=cikti_gecersiz)
        self.assertEqual(sunucu_gecersiz.calistir(), 0)
        yanitlar_gecersiz = self._lsp_yanitlari_ayristir(cikti_gecersiz.getvalue())
        self.assertGreaterEqual(len(yanitlar_gecersiz), 2)
        self.assertEqual(yanitlar_gecersiz[0]["error"]["code"], -32700)
        self.assertEqual(yanitlar_gecersiz[1]["id"], 20)

    def test_09_petek_denetle_tanilamalari(self):
        """9. 'petek denetle' tanılamalarının LSP publishDiagnostics'e bağlanması ve seçenek kontrolleri."""
        from petek.lsp import PetekDilSunucusu
        from unittest.mock import patch
        import io

        # a) Tür hatalı program -> severity 1, source "petek denetle", doğru aralık
        uri_tur_hata = "dosya:///tur_hatasi.bal"
        kod_tur_hata = 'değişken x: tam32 = "a"\n'
        girdi_verisi = (
            self._lsp_mesaj_paketi("initialize", {"capabilities": {}}, istek_id=1) +
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_tur_hata, "text": kod_tur_hata}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=2) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_verisi), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu.calistir(), 0)
        yanitlar = self._lsp_yanitlari_ayristir(sunucu.cikti_akisi.getvalue())
        bildirimler = [y for y in yanitlar if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler), 1)
        diag = bildirimler[0]["params"]["diagnostics"]
        self.assertEqual(len(diag), 1)
        self.assertEqual(diag[0]["severity"], 1)
        self.assertEqual(diag[0]["source"], "petek denetle")
        self.assertIn("'x' değişkenini 'tam32' olarak bildirdin", diag[0]["message"])
        self.assertEqual(diag[0]["range"]["start"], {"line": 0, "character": 0})
        self.assertEqual(diag[0]["range"]["end"], {"line": 0, "character": 8})  # 'değişken' kelimesi

        # b) Kanonik biçim notu -> severity 3, source "petek denetle", ipucu dahil
        uri_not = "dosya:///not.bal"
        kod_not = "değişken d: dizi[tam32] = [1]\n"
        girdi_not = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_not, "text": kod_not}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=3) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_not = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_not), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_not.calistir(), 0)
        yanitlar_not = self._lsp_yanitlari_ayristir(sunucu_not.cikti_akisi.getvalue())
        bildirimler_not = [y for y in yanitlar_not if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_not), 1)
        diag_not = bildirimler_not[0]["params"]["diagnostics"]
        self.assertEqual(len(diag_not), 1)
        self.assertEqual(diag_not[0]["severity"], 3)
        self.assertEqual(diag_not[0]["source"], "petek denetle")
        self.assertIn("kanonik 'tam32 dizisi'", diag_not[0]["message"])
        self.assertIn("İpucu:", diag_not[0]["message"])

        # b2) seviye="uyarı" olan not -> severity 2 (Warning)
        from denetle import DenetimNotu
        uyari_notu = DenetimNotu("Eski sözlük sözdizimi kullanımı", satir=1, sutun=1)
        uyari_notu.seviye = "uyarı"
        with patch("petek.lsp.denetle_kaynak", return_value=([], [uyari_notu])):
            sunucu_uyari = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_not), cikti_akisi=io.BytesIO())
            self.assertEqual(sunucu_uyari.calistir(), 0)
            yanitlar_uyari = self._lsp_yanitlari_ayristir(sunucu_uyari.cikti_akisi.getvalue())
            bildirimler_uyari = [y for y in yanitlar_uyari if y.get("method") == "textDocument/publishDiagnostics"]
            self.assertEqual(len(bildirimler_uyari), 1)
            diag_uyari = bildirimler_uyari[0]["params"]["diagnostics"]
            self.assertEqual(diag_uyari[0]["severity"], 2)
            self.assertEqual(diag_uyari[0]["source"], "petek denetle")

        # c) Temiz program -> boş tanı listesi
        uri_temiz = "dosya:///temiz.bal"
        kod_temiz = "değişken x: tam32 = 42\n"
        girdi_temiz = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_temiz, "text": kod_temiz}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=4) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_temiz = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_temiz), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_temiz.calistir(), 0)
        yanitlar_temiz = self._lsp_yanitlari_ayristir(sunucu_temiz.cikti_akisi.getvalue())
        bildirimler_temiz = [y for y in yanitlar_temiz if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_temiz), 1)
        self.assertEqual(bildirimler_temiz[0]["params"]["diagnostics"], [])

        # d) Ayrıştırma hatası -> yalnızca ayrıştırma tanısı, denetleyici çağrılmaz, yineleme yok
        uri_ayristirma = "dosya:///ayristirma.bal"
        kod_ayristirma = "değişken x = \n"
        girdi_ayristirma = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_ayristirma, "text": kod_ayristirma}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=5) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_ayr = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_ayristirma), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_ayr.calistir(), 0)
        yanitlar_ayr = self._lsp_yanitlari_ayristir(sunucu_ayr.cikti_akisi.getvalue())
        bildirimler_ayr = [y for y in yanitlar_ayr if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_ayr), 1)
        diag_ayr = bildirimler_ayr[0]["params"]["diagnostics"]
        self.assertEqual(len(diag_ayr), 1)
        self.assertEqual(diag_ayr[0]["source"], "petek")
        self.assertEqual(diag_ayr[0]["severity"], 1)

        # e) didChange ile hata düzelince tanılar temizlenir
        uri_duzelme = "dosya:///duzelme.bal"
        girdi_duzelme = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_duzelme, "text": 'değişken x: tam32 = "a"\n'}
            }) +
            self._lsp_mesaj_paketi("textDocument/didChange", {
                "textDocument": {"uri": uri_duzelme},
                "contentChanges": [{"text": "değişken x: tam32 = 42\n"}]
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=6) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_duz = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_duzelme), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_duz.calistir(), 0)
        yanitlar_duz = self._lsp_yanitlari_ayristir(sunucu_duz.cikti_akisi.getvalue())
        bildirimler_duz = [y for y in yanitlar_duz if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_duz), 2)
        # İlk didOpen'da hata var
        self.assertEqual(len(bildirimler_duz[0]["params"]["diagnostics"]), 1)
        # didChange ile hata temizlendi
        self.assertEqual(bildirimler_duz[1]["params"]["diagnostics"], [])

        # f) Denetleyici beklenmeyen istisnası -> sunucu çökmez, boş tanı yayınlanır, yanıt vermeye devam eder
        uri_istisna = "dosya:///istisna.bal"
        girdi_istisna = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_istisna, "text": 'değişken x: tam32 = "a"\n'}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=7) +
            self._lsp_mesaj_paketi("exit")
        )
        with patch("petek.lsp.denetle_kaynak", side_effect=RuntimeError("Beklenmeyen denetim çökmesi")):
            stderr_yakala = io.StringIO()
            with patch("sys.stderr", stderr_yakala):
                sunucu_istisna = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_istisna), cikti_akisi=io.BytesIO())
                cikis_istisna = sunucu_istisna.calistir()
                self.assertEqual(cikis_istisna, 0)
                yanitlar_istisna = self._lsp_yanitlari_ayristir(sunucu_istisna.cikti_akisi.getvalue())
                bildirimler_istisna = [y for y in yanitlar_istisna if y.get("method") == "textDocument/publishDiagnostics"]
                self.assertEqual(len(bildirimler_istisna), 1)
                self.assertEqual(bildirimler_istisna[0]["params"]["diagnostics"], [])
                # stderr'e tek satır hata yazılmış olmalı
                hata_log = stderr_yakala.getvalue()
                self.assertIn("petek denetle istisnası", hata_log)

        # g) initializationOptions {"denetim": false} -> yalnızca ayrıştırma tanıları, denetleyici çalışmaz
        girdi_kapali = (
            self._lsp_mesaj_paketi("initialize", {
                "capabilities": {},
                "initializationOptions": {"denetim": False}
            }, istek_id=8) +
            # 1. Tür hatalı kod (denetim kapalı olduğu için tanı gelmemeli)
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": "dosya:///kapali_tur.bal", "text": 'değişken x: tam32 = "a"\n'}
            }) +
            # 2. Ayrıştırma hatalı kod (ayrıştırma tanısı gelmeli)
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": "dosya:///kapali_ayr.bal", "text": 'değişken y = \n'}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=9) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_kapali = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_kapali), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_kapali.calistir(), 0)
        yanitlar_kapali = self._lsp_yanitlari_ayristir(sunucu_kapali.cikti_akisi.getvalue())
        bildirimler_kapali = [y for y in yanitlar_kapali if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_kapali), 2)
        # İlk belgede tanı yok (denetim kapalı)
        self.assertEqual(bildirimler_kapali[0]["params"]["diagnostics"], [])
        # İkinci belgede sözdizim tanısı var (source "petek")
        self.assertEqual(len(bildirimler_kapali[1]["params"]["diagnostics"]), 1)
        self.assertEqual(bildirimler_kapali[1]["params"]["diagnostics"][0]["source"], "petek")

        # h) Türkçe karakterli satırda (ş, ğ) aralık sütunları doğru
        uri_tr = "dosya:///turkce.bal"
        kod_tr = 'değişken ş: tam32 = 1\nş = "metin"\n'
        girdi_tr = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri_tr, "text": kod_tr}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=10) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu_tr = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_tr), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu_tr.calistir(), 0)
        yanitlar_tr = self._lsp_yanitlari_ayristir(sunucu_tr.cikti_akisi.getvalue())
        bildirimler_tr = [y for y in yanitlar_tr if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler_tr), 1)
        diag_tr = bildirimler_tr[0]["params"]["diagnostics"]
        self.assertEqual(len(diag_tr), 1)
        # Satır 2: 'ş = "metin"' -> sütun 3 '=' simgesi, character 2..3
        self.assertEqual(diag_tr[0]["range"]["start"], {"line": 1, "character": 2})
        self.assertEqual(diag_tr[0]["range"]["end"], {"line": 1, "character": 3})

        # _tani_araligi doğrudan kontrolü (Türkçe sözcük ve sınır durumları)
        ornek_satir = "  çağlayan_ışığı = 5"
        # 1-tabanlı sütun 3 ('ç' harfi, 0-tabanlı character 2) -> 'çağlayan_ışığı' sözcüğü (14 harf -> bitiş 16)
        aralik_sozcuk = sunucu._tani_araligi(ornek_satir, satir=1, sutun=3)
        self.assertEqual(aralik_sozcuk["start"], {"line": 0, "character": 2})
        self.assertEqual(aralik_sozcuk["end"], {"line": 0, "character": 16})

        # 1-tabanlı sütun 18 ('=' sembolü, 0-tabanlı character 17) -> tek karakter (bitiş 18)
        aralik_sembol = sunucu._tani_araligi(ornek_satir, satir=1, sutun=18)
        self.assertEqual(aralik_sembol["start"], {"line": 0, "character": 17})
        self.assertEqual(aralik_sembol["end"], {"line": 0, "character": 18})

    def test_10_document_symbol_ve_utf16_araliklari(self):
        """10. documentSymbol aralıklarının anahtar kelimeyi değil tanımlayıcı adını göstermesi ve hiyerarşi kontrolü."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///sembol_araliklari.bal"
        # 0. satır: kullan "cizim" olarak cz  -> 'cz' takma ad Python 24..26, UTF-16 24..26
        # 1. satır: işlev topla(a, b):        -> 'topla' Python 6..11, UTF-16 6..11 (anahtar kelime 0..5 DEĞİL)
        # 2. satır:     döndür a + b
        # 3. satır: değişken x = "🐝 x"       -> 'x' Python 9..10, UTF-16 9..10 (anahtar kelime 0..8 DEĞİL)
        # 4. satır: kalıp Kovan:              -> 'Kovan' Python 6..11, UTF-16 6..11
        # 5. satır:     değişken petek = 10   -> 'petek' Python 13..18, UTF-16 13..18
        # 6. satır:     işlev üret():         -> 'üret' Python 10..14, UTF-16 10..14
        kod = (
            'kullan "cizim" olarak cz\n'
            "işlev topla(a, b):\n"
            "    döndür a + b\n"
            'değişken x = "🐝 x"\n'
            "kalıp Kovan:\n"
            "    değişken petek = 10\n"
            "    işlev üret():\n"
            "        döndür 1\n"
        )
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            self._lsp_mesaj_paketi("textDocument/documentSymbol", {
                "textDocument": {"uri": uri}
            }, istek_id=1) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=2) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_verisi), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu.calistir(), 0)

        yanitlar = self._lsp_yanitlari_ayristir(sunucu.cikti_akisi.getvalue())
        semboller = next(y["result"] for y in yanitlar if y.get("id") == 1)
        sembol_haritasi = {s["name"]: s for s in semboller}

        # 1. 'cz' modül sembolü: ad konumu 22..24 ('kullan "cizim" olarak cz')
        self.assertIn("cz", sembol_haritasi)
        cz_sembol = sembol_haritasi["cz"]
        self.assertEqual(cz_sembol["range"]["start"], {"line": 0, "character": 22})
        self.assertEqual(cz_sembol["range"]["end"], {"line": 0, "character": 24})

        # 2. 'topla' işlevi: ad aralığı 6..11 olmalı (anahtar kelime 'işlev' olan 0..5 DEĞİL)
        self.assertIn("topla", sembol_haritasi)
        topla_sembol = sembol_haritasi["topla"]
        self.assertEqual(topla_sembol["range"]["start"], {"line": 1, "character": 6})
        self.assertEqual(topla_sembol["range"]["end"], {"line": 1, "character": 11})
        self.assertEqual(topla_sembol["selectionRange"]["start"], {"line": 1, "character": 6})
        self.assertEqual(topla_sembol["selectionRange"]["end"], {"line": 1, "character": 11})

        # 3. 'x' değişkeni: ad aralığı 9..10 olmalı (anahtar kelime 'değişken' olan 0..8 DEĞİL)
        self.assertIn("x", sembol_haritasi)
        x_sembol = sembol_haritasi["x"]
        self.assertEqual(x_sembol["range"]["start"], {"line": 3, "character": 9})
        self.assertEqual(x_sembol["range"]["end"], {"line": 3, "character": 10})
        self.assertEqual(x_sembol["selectionRange"]["start"], {"line": 3, "character": 9})
        self.assertEqual(x_sembol["selectionRange"]["end"], {"line": 3, "character": 10})

        # 4. 'Kovan' kalıbı ve içindeki 'petek' alanı ve 'üret' metodu
        self.assertIn("Kovan", sembol_haritasi)
        kovan_sembol = sembol_haritasi["Kovan"]
        self.assertEqual(kovan_sembol["range"]["start"], {"line": 4, "character": 6})
        self.assertEqual(kovan_sembol["range"]["end"], {"line": 4, "character": 11})

        cocuklar = {c["name"]: c for c in kovan_sembol.get("children", [])}
        self.assertIn("petek", cocuklar)
        petek_sembol = cocuklar["petek"]
        self.assertEqual(petek_sembol["range"]["start"], {"line": 5, "character": 13})
        self.assertEqual(petek_sembol["range"]["end"], {"line": 5, "character": 18})

        self.assertIn("üret", cocuklar)
        uret_sembol = cocuklar["üret"]
        self.assertEqual(uret_sembol["range"]["start"], {"line": 6, "character": 10})
        self.assertEqual(uret_sembol["range"]["end"], {"line": 6, "character": 14})

    def test_11_utf16_tamamlama_ve_hover(self):
        """11. BMP dışı karakter (🐝) içeren satırda hover ve tamamlama sütun hesaplarının UTF-16 doğruluğu."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///utf16_hover.bal"
        # 0. satır: değişken x = 42
        # 1. satır: sabit s = "🐝 x"
        # 2. satır: kullan "cizim" olarak cz
        # 3. satır: m = "🐝 x" + cz.
        kod = (
            "değişken x = 42\n"
            'sabit s = "🐝 x"\n'
            'kullan "cizim" olarak cz\n'
            'm = "🐝 x" + cz.\n'
        )
        # Satır 1: 'sabit s = "🐝 x"'
        # 'sabit s = "' (11 UTF-16 birimi) + '🐝' (2 UTF-16 birimi, 11..13) + ' ' (13..14) + 'x' (14..15)
        # 'x' üzerinde hover için UTF-16 character = 14
        # Satır 3: 'm = "🐝 x" + cz.'
        # 'cz.' noktasından hemen sonra UTF-16 character = 16 (Python len 15)

        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            # 1. Hover İsteği: satır 1, '"🐝 x"' içindeki 'x' üzerinde (UTF-16 character 14)
            self._lsp_mesaj_paketi("textDocument/hover", {
                "textDocument": {"uri": uri},
                "position": {"line": 1, "character": 14}
            }, istek_id=1) +
            # 2. Tamamlama İsteği: satır 3, 'm = "🐝 x" + cz.' noktadan hemen sonra (UTF-16 character 16)
            self._lsp_mesaj_paketi("textDocument/completion", {
                "textDocument": {"uri": uri},
                "position": {"line": 3, "character": 16}
            }, istek_id=2) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=3) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_verisi), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu.calistir(), 0)

        yanitlar = self._lsp_yanitlari_ayristir(sunucu.cikti_akisi.getvalue())
        yanit_map = {y.get("id"): y.get("result") for y in yanitlar if "id" in y}

        # 1. Hover yanıtı: 'x' değişkenini bulmalı
        hover_res = yanit_map[1]
        self.assertIsNotNone(hover_res)
        self.assertIn("değişken x", hover_res["contents"]["value"])

        # 2. Tamamlama yanıtı: 'cz.' sonrası çizim işlevleri (ileri vb.) gelmeli
        comp_res = yanit_map[2]
        self.assertIsNotNone(comp_res)
        labels = [it["label"] for it in comp_res.get("items", [])]
        self.assertIn("ileri", labels)
        self.assertIn("sağa_dön", labels)

    def test_12_utf16_tanilama_araligi(self):
        """12. BMP dışı karakter (🐝) içeren satırda tanılama aralıklarının UTF-16 dönüşümü."""
        from petek.lsp import PetekDilSunucusu
        import io

        uri = "dosya:///utf16_tani.bal"
        # Satırda 'yazdır("🐝 x", tanimsiz_degisken)'
        # 'yazdır("' (8) + 🐝 (2) + ' x", ' (5) = 15 UTF-16 birimi
        # 'tanimsiz_degisken' 15..32 UTF-16 aralığında olmalıdır.
        kod = 'yazdır("🐝 x", tanimsiz_degisken)\n'
        girdi_verisi = (
            self._lsp_mesaj_paketi("textDocument/didOpen", {
                "textDocument": {"uri": uri, "text": kod}
            }) +
            self._lsp_mesaj_paketi("shutdown", {}, istek_id=1) +
            self._lsp_mesaj_paketi("exit")
        )
        sunucu = PetekDilSunucusu(girdi_akisi=io.BytesIO(girdi_verisi), cikti_akisi=io.BytesIO())
        self.assertEqual(sunucu.calistir(), 0)

        yanitlar = self._lsp_yanitlari_ayristir(sunucu.cikti_akisi.getvalue())
        bildirimler = [y for y in yanitlar if y.get("method") == "textDocument/publishDiagnostics"]
        self.assertEqual(len(bildirimler), 1)
        diag = bildirimler[0]["params"]["diagnostics"]
        self.assertEqual(len(diag), 1)
        self.assertEqual(diag[0]["severity"], 1)
        self.assertEqual(diag[0]["source"], "petek denetle")
        self.assertIn("'tanimsiz_degisken' adında bir değişken", diag[0]["message"])
        # UTF-16 aralığı 15..32 olmalı (Python karakteri 14 değil!)
        self.assertEqual(diag[0]["range"]["start"], {"line": 0, "character": 15})
        self.assertEqual(diag[0]["range"]["end"], {"line": 0, "character": 32})

        # Satır veya sütun None/0 ise satır başı
        aralik_varsayilan = sunucu._tani_araligi("şeker = 1", satir=None, sutun=0)
        self.assertEqual(aralik_varsayilan["start"], {"line": 0, "character": 0})
        self.assertEqual(aralik_varsayilan["end"], {"line": 0, "character": 5})


class TestOneri101(unittest.TestCase):
    """Öneri 10.1: Kalıcı Etkileşimli Öğretici (Tutorial), Kapsamlı Dokümantasyon ve CLI/Web Entegrasyonu Testleri."""

    def test_01_dersler_yapisi_ve_cozum_dogrulamasi(self):
        """DERSLER listesinin eksiksizliğini, her dersin alanlarını ve çözüm kodlarının geçerliliğini doğrular."""
        from petek.ogretici import DERSLER, DOKUMANTASYON, ogretici_kodu_dogrula
        self.assertGreaterEqual(len(DERSLER), 12, "En az 12 etkileşimli ders bulunmalıdır.")

        gorulen_idler = set()
        zorunlu_alanlar = [
            "id", "baslik", "kategori", "sure_tahmini", "seviye", "ozet",
            "aciklama_html", "gorev", "ipucu", "baslangic_kodu", "cozum_kodu",
            "dogrulama", "ilgili_dok_anahtarlari"
        ]

        for ders in DERSLER:
            for alan in zorunlu_alanlar:
                self.assertIn(alan, ders, f"Ders '{ders.get('id')}' içinde zorunlu alan '{alan}' eksik.")

            ders_id = ders["id"]
            self.assertNotIn(ders_id, gorulen_idler, f"Ders ID '{ders_id}' mükerrer.")
            gorulen_idler.add(ders_id)

            for dok_anahtari in ders["ilgili_dok_anahtarlari"]:
                self.assertIn(
                    dok_anahtari, DOKUMANTASYON,
                    f"Ders '{ders_id}' bilinmeyen dokümantasyon anahtarına ({dok_anahtari}) başvuruyor."
                )

            cozum = ders["cozum_kodu"]
            dogrulama_sonucu = ogretici_kodu_dogrula(ders_id, cozum)
            self.assertTrue(
                dogrulama_sonucu["gecti"],
                f"Ders '{ders_id}' çözüm kodu doğrulamayı geçemedi: {dogrulama_sonucu.get('mesaj')}"
            )
            self.assertIsNotNone(dogrulama_sonucu["sonuc"])
            self.assertTrue(dogrulama_sonucu["sonuc"]["basarili"])

    def test_02_hatali_kod_dogrulamasi(self):
        """Hatalı, eksik veya sözdizimsel bozuk kodların ogretici_kodu_dogrula tarafından reddedildiğini doğrular."""
        from petek.ogretici import ogretici_kodu_dogrula

        res_bilinmeyen = ogretici_kodu_dogrula("ders_olmayan_99", "yazdır(1)")
        self.assertFalse(res_bilinmeyen["gecti"])
        self.assertIn("Geçersiz ders kimliği", res_bilinmeyen["mesaj"])

        res_sozdizim = ogretici_kodu_dogrula("ders_01", "eğer ise: yazdır(")
        self.assertFalse(res_sozdizim["gecti"])
        self.assertIn("çalıştırma hatası", res_sozdizim["mesaj"].lower())

        res_yanlis_cikti = ogretici_kodu_dogrula("ders_01", 'yazdır("Farklı Metin")\n# yorum')
        self.assertFalse(res_yanlis_cikti["gecti"])
        self.assertIn("Merhaba Petek!", res_yanlis_cikti["mesaj"])

        res_desen_eksik = ogretici_kodu_dogrula("ders_02", 'yazdır("Altın Petek", "24", "metin", "sayı")')
        self.assertFalse(res_desen_eksik["gecti"])
        self.assertIn("sözdizim", res_desen_eksik["mesaj"])

    def test_03_dokumantasyon_yapisi_ve_tutarlilik(self):
        """Rehber docs/ belgelerinden üretilir: her '##' bölümü bir konu, örnekler sınanan örneklerle birebir,
        bağlantılar rehberin içine ya da GitHub'a gider, anahtar kelimeler ve yerleşikler eksiksiz."""
        import tempfile
        from petek import ogretici
        from petek.ogretici import DOKUMANTASYON, REHBER_BELGELERI, rehber_ornekleri, baslik_capasi
        from petek.belirtec import _TEMEL_SERT_KELIMELER
        from petek.tests import test_belgeler

        # Her belgenin '##' bölümleri (İçindekiler dışında) sırayla birer konu; kategoriler belge sırasında
        beklenen_kategoriler = []
        for dosya, onek, kategori in REHBER_BELGELERI:
            beklenen_kategoriler.append(kategori)
            yol = os.path.join(ogretici._BELGE_DIZINI, dosya)
            with open(yol, encoding="utf-8") as f:
                bolumler = re.findall(r"^## (.+)$", test_belgeler._citsiz(f.read()), re.MULTILINE)
            konular = [d for d in DOKUMANTASYON.values() if d["kategori"] == kategori]
            self.assertEqual([d["baslik"] for d in konular[1:]],
                             [b.replace("`", "") for b in bolumler if b != "İçindekiler"], dosya)
            self.assertTrue(konular[0]["id"].endswith("-giris"), dosya)
        self.assertEqual(list(dict.fromkeys(d["kategori"] for d in DOKUMANTASYON.values())), beklenen_kategoriler)

        for dok_id, doc in DOKUMANTASYON.items():
            self.assertEqual(doc["id"], dok_id)
            self.assertRegex(dok_id, r"^[a-z0-9-]+$")
            for alan in ("baslik", "baslik_html", "kategori", "icerik_html", "kaynak_adi"):
                self.assertTrue(doc[alan], (dok_id, alan))
            self.assertTrue(doc["kaynak"].startswith(ogretici.DEPO_ADRESI + "/blob/main/docs/"), dok_id)
            self.assertIsInstance(doc["etiketler"], list)
            self.assertGreater(len(doc["etiketler"]), 0)
            icerik = doc["icerik_html"]
            # Bütün kod blokları rehber kutularına çevrildi; ham HTML ve göreli adres kalmadı
            self.assertNotIn("<pre><code", icerik, dok_id)
            self.assertNotIn("<script", icerik.lower(), dok_id)
            for adres in re.findall(r'(?:href|src)="([^"]*)"', icerik):
                self.assertRegex(adres, r"^(#|https://)", (dok_id, adres))
            # Rehber içi bağlantıların hedef konusu ve alt başlığı var
            for hedef, capa in re.findall(r'<a href="#([^"]*)"(?: data-capa="([^"]*)")?>', icerik):
                self.assertTrue(hedef == "ogretici" or hedef in DOKUMANTASYON, (dok_id, hedef))
                if capa:
                    self.assertIn(f'id="{capa}"', DOKUMANTASYON[hedef]["icerik_html"], (dok_id, capa))
            for dis in re.findall(r'<a href="https://[^"]*"([^>]*)>', icerik):
                self.assertIn('target="_blank" rel="noopener"', dis, dok_id)

        anahtar_html = DOKUMANTASYON["rehber-anahtar-kelimeler"]["icerik_html"]
        for kw in _TEMEL_SERT_KELIMELER:
            self.assertIn(f"<code>{kw}</code>", anahtar_html, f"Sert anahtar kelime '{kw}' rehberde geçmiyor.")
        yerlesik_html = "".join(d["icerik_html"] for d in DOKUMANTASYON.values() if d["kategori"] == "Yerleşik İşlevler")
        for fn in ["yazdır", "sayı", "metin", "uzunluk", "sırala", "petek_çiz", "arı_başlat", "doğrula",
                   "eşle", "süz", "kesir", "biçimle", "csv_oku", "grafik_çiz", "birleşim"]:
            self.assertIn(fn, yerlesik_html, f"Yerleşik işlev '{fn}' rehberde geçmiyor.")

        # 'Editörde Dene'nin aktardığı kod, test_belgeler'in çalıştırıp çıktısını sınadığı örnekle birebir aynı
        belgedeki = [o.kod.rstrip("\n") for dosya, _, _ in REHBER_BELGELERI
                     for o in test_belgeler.ornekleri_bul("docs/" + dosya)]
        self.assertEqual([kod for _, kod in rehber_ornekleri()], belgedeki)
        self.assertGreater(len(belgedeki), 70)

        # Çapa kuralı test_belgeler ile aynı (belgeler arası bağlantılar doğru konuya düşsün)
        for dosya, _, _ in REHBER_BELGELERI:
            with open(os.path.join(ogretici._BELGE_DIZINI, dosya), encoding="utf-8") as f:
                for baslik in re.findall(r"^#{1,6}[ \t]+(.+?)[ \t]*$", test_belgeler._citsiz(f.read()), re.MULTILINE):
                    self.assertEqual(baslik_capasi(baslik), test_belgeler.baslik_capasi(baslik), baslik)

        # Hata göstermeyen örneklerde --hızlı yorumlayıcıyla aynı çıktıyı verir (dosya örnekleri geçici dizinde)
        from petek.cevirici import cevir_ve_calistir
        eski_dizin = os.getcwd()
        with tempfile.TemporaryDirectory() as gecici:
            os.chdir(gecici)
            try:
                for dok_id, kod in rehber_ornekleri():
                    if "# kip: sistem" in kod:
                        continue
                    try:
                        with redirect_stderr(io.StringIO()):
                            cikti_yor = calistir_ve_cikti_al(kod)
                    except PetekHatasi:
                        continue  # rehberin bilerek hata gösteren örnekleri
                    f = io.StringIO()
                    with redirect_stdout(f), redirect_stderr(io.StringIO()):
                        cevir_ve_calistir(kod, dosya_adi=f"<{dok_id}>", uyari_akisi=io.StringIO())
                    self.assertEqual(cikti_yor, f.getvalue().strip(), f"'{dok_id}' örneğinde yorumlayıcı ve --hızlı farklı")
            finally:
                os.chdir(eski_dizin)

        # Belgeler yoksa (eksik kurulum) rehber GitHub'daki belgelere yönlendiren tek konu gösterir
        eski = ogretici._BELGE_DIZINI
        try:
            ogretici._BELGE_DIZINI = os.path.join(eski, "olmayan-dizin")
            yedek = ogretici._rehber_uret()
        finally:
            ogretici._BELGE_DIZINI = eski
        self.assertEqual(list(yedek), ["rehber-yok"])
        self.assertIn(ogretici.DEPO_ADRESI, yedek["rehber-yok"]["icerik_html"])

    def test_03b_sayfa_secici_ve_rehber_gezinmesi(self):
        """Oyun alanı ve öğreticinin en üstünde aynı seçim şeridi: Oyun Alanı · Öğretici · Rehber."""
        from petek import web
        from petek.ogretici import ogretici_html_uret
        oyun = web.oyun_alani_html_uret()
        ogr = ogretici_html_uret()
        for sayfa, aktif, adresler in (
                (oyun, "oyun-alani", ("#", "docs/ogretici.html#ogretici", "docs/ogretici.html#rehber")),
                (ogr, "ogretici", ("../petek_oyun_alani.html", "#ogretici", "#rehber"))):
            self.assertNotIn("__SAYFA_SECICI", sayfa)
            self.assertEqual(sayfa.count('<nav class="sayfa-secici"'), 1)
            # Şerit gövdenin ilk öğesi (başlığın üstünde)
            self.assertLess(sayfa.index('<nav class="sayfa-secici"'), sayfa.index("<header>"))
            dugmeler = re.findall(r'<a class="sayfa-dugmesi( aktif)?"(?: aria-current="page")? id="sayfa-([a-z-]+)" '
                                  r'href="([^"]*)">([^<]+)</a>', sayfa)
            self.assertEqual([(d[1], d[2], d[3]) for d in dugmeler],
                             list(zip(("oyun-alani", "ogretici", "rehber"), adresler, ("🍯 Oyun Alanı", "🎓 Öğretici", "📚 Rehber"))))
            self.assertEqual([d[1] for d in dugmeler if d[0]], [aktif])
            self.assertIn("--sayfa-secici-yuksekligi", sayfa)
        # Eski düğmeler kalktı; öğretici görünümü adresle (#ogretici, #rehber, #konu) seçer
        self.assertNotIn("🎓 Öğretici</button>", oyun)
        self.assertNotIn("Ayrıntılı Dokümantasyon", ogr)
        self.assertNotIn("oyunAlaninaGit", ogr)
        for parca in ("function adresiIzle", "addEventListener('hashchange'", "history.pushState", "function koduEditoreYaz"):
            self.assertIn(parca, ogr)

    def test_04_statik_ogretici_html_ve_guvenlik(self):
        """docs/ogretici.html dosyasının şablonla birebir senkron olduğunu ve güvenlik kurallarına uyduğunu doğrular.
        Test dosyayı yazmaz: GitHub Pages depodaki dosyayı yayımladığı için eski bir kopya burada yakalanmalı."""
        from petek.ogretici import ogretici_html_uret

        html_yolu = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "ogretici.html")
        self.assertTrue(os.path.exists(html_yolu))

        with open(html_yolu, "r", encoding="utf-8") as f:
            icerik = f.read()

        beklenen = ogretici_html_uret()
        self.assertTrue(icerik == beklenen,
                        "docs/ogretici.html eski: belgeler, dersler ya da ogretici_motor.js değişmiş. "
                        "Yeniden üret: python3 ana.py ogretici --html")

        self.assertNotIn("gstatic.com", icerik)
        self.assertNotIn("googleapis.com", icerik)
        self.assertNotIn("runPetekJS", icerik)
        self.assertIn("escapeHtml", icerik)
        self.assertIn("Petek Etkileşimli Öğretici", icerik)

    def test_05_http_sunucu_ogretici_uc_noktalari(self):
        """Web sunucusunun /ogretici, /ogretici/veri ve /ogretici/dogrula uç noktalarını doğrular."""
        from petek.web import PetekThreadingHTTPServer, PetekHttpIsleyici
        import threading
        import http.client
        import json

        sunucu = PetekThreadingHTTPServer(("127.0.0.1", 0), PetekHttpIsleyici)
        port = sunucu.server_address[1]
        t = threading.Thread(target=sunucu.serve_forever, daemon=True)
        t.start()

        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)

            conn.request("GET", "/ogretici")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("text/html", res.getheader("Content-Type", ""))
            html_govde = res.read().decode("utf-8")
            self.assertIn("Petek Etkileşimli Öğretici", html_govde)

            conn.request("GET", "/tutorial")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            res.read()

            # Oyun alanının göreli öğretici bağlantısı ('docs/ogretici.html') sunucuda da açılır
            conn.request("GET", "/docs/ogretici.html")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("Petek Etkileşimli Öğretici", res.read().decode("utf-8"))

            # Öğreticinin göreli oyun alanı bağlantısı ('../petek_oyun_alani.html') sunucuda da açılır
            conn.request("GET", "/petek_oyun_alani.html")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("Petek Canlı Oyun Alanı", res.read().decode("utf-8"))

            conn.request("GET", "/ogretici/veri")
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertIn("application/json", res.getheader("Content-Type", ""))
            veri = json.loads(res.read().decode("utf-8"))
            self.assertIn("dersler", veri)
            self.assertIn("dokumantasyon", veri)
            self.assertGreaterEqual(len(veri["dersler"]), 12)

            istek = json.dumps({
                "ders_id": "ders_01",
                "kod": 'yazdır("Merhaba Petek!")\n# Yorum'
            }).encode("utf-8")
            conn.request("POST", "/ogretici/dogrula", body=istek, headers={"Content-Type": "application/json"})
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            sonuc = json.loads(res.read().decode("utf-8"))
            self.assertTrue(sonuc["gecti"])

            istek_yanlis = json.dumps({
                "ders_id": "ders_01",
                "kod": 'yazdır("Eksik")'
            }).encode("utf-8")
            conn.request("POST", "/ogretici/dogrula", body=istek_yanlis, headers={"Content-Type": "application/json"})
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            sonuc_yanlis = json.loads(res.read().decode("utf-8"))
            self.assertFalse(sonuc_yanlis["gecti"])

            istek_eksik = json.dumps({"kod": 'yazdır("test")'}).encode("utf-8")
            conn.request("POST", "/ogretici/dogrula", body=istek_eksik, headers={"Content-Type": "application/json"})
            res = conn.getresponse()
            self.assertEqual(res.status, 400)
            res.read()

            conn.close()
        finally:
            sunucu.shutdown()
            sunucu.server_close()
            t.join(timeout=2)

    def test_06_cli_ogretici_ve_html_argumanlari(self):
        """CLI arayüzünün 'ogretici', 'tutorial', '--ogretici' ve '--html' seçeneklerini doğrular."""
        import subprocess

        kok_dizin = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ana_py = os.path.join(kok_dizin, "ana.py")

        res_help = subprocess.run([sys.executable, ana_py, "--help"], capture_output=True, text=True, timeout=5)
        self.assertEqual(res_help.returncode, 0)
        self.assertIn("ogretici", res_help.stdout)

        gecici_hedef = os.path.join(kok_dizin, "test_gecici_ogretici.html")
        try:
            res_cli = subprocess.run(
                [sys.executable, ana_py, "ogretici", "--html", gecici_hedef],
                capture_output=True, text=True, timeout=5
            )
            self.assertEqual(res_cli.returncode, 0)
            self.assertTrue(os.path.exists(gecici_hedef))
            with open(gecici_hedef, "r", encoding="utf-8") as f:
                icerik = f.read()
            self.assertIn("Petek Etkileşimli Öğretici", icerik)
        finally:
            if os.path.exists(gecici_hedef):
                os.remove(gecici_hedef)


class TestOneri111(unittest.TestCase):
    """Görev 11.1: Türkçe Morfoloji (Ünsüz Yumuşaması), Türkçe Sayı Okuma/Yazma, Morfolojik Hata İpuçları ve Hal Ekleriyle Parametre Bağlama Testleri."""

    def _calistir_iki_motor(self, kod):
        """Kodu hem yorumlayıcıda hem çeviricide çalıştırır, çıktıların birebir aynı olduğunu doğrular."""
        from petek.cevirici import cevir_ve_calistir

        cikti_yor = calistir_ve_cikti_al(kod)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=io.StringIO())
        cikti_cev = f.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        return cikti_yor

    def test_01_unsuz_yumusamasi_cins_isimler(self):
        """A1. Küçük harfli cins isimlerde ünlüyle başlayan eklerde (yönelme, belirtme, ilgi) ünsüz yumuşaması."""
        vaka_listesi = [
            # p -> b
            ("kitap", "e", "kitaba"),
            ("kitap", "i", "kitabı"),
            ("kitap", "in", "kitabın"),
            ("kalp", "e", "kalbe"),
            ("kalp", "i", "kalbi"),
            ("kalp", "in", "kalbin"),
            # ç -> c
            ("ağaç", "e", "ağaca"),
            ("ağaç", "i", "ağacı"),
            ("ağaç", "in", "ağacın"),
            ("uç", "e", "uca"),
            ("uç", "i", "ucu"),
            ("uç", "in", "ucun"),
            # t -> d
            ("kanat", "e", "kanada"),
            ("kanat", "i", "kanadı"),
            ("kanat", "in", "kanadın"),
            ("yoğurt", "e", "yoğurda"),
            ("umut", "e", "umuda"),
            ("yurt", "e", "yurda"),
            # k -> ğ
            ("petek", "e", "peteğe"),
            ("petek", "i", "peteği"),
            ("petek", "in", "peteğin"),
            ("sokak", "e", "sokağa"),
            ("çocuk", "e", "çocuğa"),
            # nk -> ng
            ("renk", "e", "renge"),
            ("renk", "i", "rengi"),
            ("renk", "in", "rengin"),
            ("ahenk", "e", "ahenge"),
            ("denk", "e", "denge"),
            ("çelenk", "e", "çelenge"),
            # Çok kelimeli küçük harfli tamlamalar
            ("altın petek", "e", "altın peteğe"),
            ("altın petek", "i", "altın peteği"),
            ("eski kitap", "in", "eski kitabın"),
        ]
        satirlar = []
        beklenenler = []
        for kelime, ek_adi, beklenen in vaka_listesi:
            satirlar.append(f'yazdır(ek("{kelime}", "{ek_adi}"), "{{ \\"{kelime}\\":{ek_adi} }}")')
            beklenenler.append(f"{beklenen} {beklenen}")

        kod = "\n".join(satirlar)
        cikti = self._calistir_iki_motor(kod).splitlines()
        self.assertEqual(cikti, beklenenler)

    def test_02_unsuz_yumusamasi_istisnalar_ve_korumalar(self):
        """A2. Yumuşamayan kelimeler kümesi, özel adlar, sayılar ve ünsüzle başlayan ekler korunur."""
        from petek.yerlesik import _YUMUSAMAYAN_KELIMELER, yerlesik_ek

        # 1. İstisna kümesindeki tüm kelimeler yumuşamadan kalmalı
        for istisna in sorted(_YUMUSAMAYAN_KELIMELER):
            sonuc = yerlesik_ek(istisna, "e")
            self.assertTrue(
                sonuc.startswith(istisna),
                f"İstisna kelime '{istisna}' yumuşamamalıydı ama '{sonuc}' üretildi."
            )

        # 2. Özel adlar, sayılar ve ünsüzle başlayan ekler
        koruma_vakalari = [
            ("Burak", "e", "Burak'a"),
            ("Burak", "i", "Burak'ı"),
            ("Zeynep", "e", "Zeynep'e"),
            ("Zeynep", "i", "Zeynep'i"),
            ("Ankara", "e", "Ankara'ya"),
            ("İzmir", "e", "İzmir'e"),
            ("Ali", "in", "Ali'nin"),
            ("kitap", "den", "kitaptan"),
            ("kitap", "de", "kitapta"),
            ("kitap", "le", "kitapla"),
            ("kitap", "ler", "kitaplar"),
            ("petek", "den", "petekten"),
            ("petek", "de", "petekte"),
            ("petek", "ler", "petekler"),
            ("renk", "den", "renkten"),
            ("renk", "ler", "renkler"),
            ("at", "e", "ata"),
            ("süt", "e", "süte"),
            ("ip", "e", "ipe"),
            ("saç", "e", "saça"),
            ("ok", "e", "oka"),
            ("hukuk", "e", "hukuka"),
            ("devlet", "e", "devlete"),
            ("sanat", "e", "sanata"),
            ("sepet", "e", "sepete"),
            ("paket", "e", "pakete"),
            ("bulut", "e", "buluta"),
        ]
        for kelime, ek_adi, beklenen in koruma_vakalari:
            self.assertEqual(yerlesik_ek(kelime, ek_adi), beklenen)

        kod = """
        yazdır(ek("Burak", "e"), ek("Zeynep", "e"), ek("kitap", "den"), ek("kitap", "ler"), ek("sepet", "e"), ek(5, "e"))
        """
        self.assertEqual(self._calistir_iki_motor(kod), "Burak'a Zeynep'e kitaptan kitaplar sepete 5'e")

    def test_03_turkce_sayi_yaz_ve_okunusu(self):
        """B1. sayiyi_yaziya_cevir, sayı_yaz ve sayı_okunuşu yerleşik işlevleri."""
        from decimal import Decimal
        from petek.calisma import sayiyi_yaziya_cevir

        vaka_listesi = [
            (0, "sıfır"),
            (1, "bir"),
            (9, "dokuz"),
            (10, "on"),
            (42, "kırk iki"),
            (100, "yüz"),
            (101, "yüz bir"),
            (200, "iki yüz"),
            (1000, "bin"),
            (1205, "bin iki yüz beş"),
            (-1205, "eksi bin iki yüz beş"),
            (21000, "yirmi bir bin"),
            (101000, "yüz bir bin"),
            (201300, "iki yüz bir bin üç yüz"),
            (1000000, "bir milyon"),
            (1500000, "bir milyon beş yüz bin"),
            (1000000000, "bir milyar"),
            (1000000000000, "bir trilyon"),
            (1000000000000000, "bir katrilyon"),
            (1000000000000000000, "bir kentilyon"),
            (Decimal("3.0"), "üç"),
            (Decimal("3.14"), "üç tam yüzde on dört"),
            (Decimal("0.5"), "sıfır tam onda beş"),
            (Decimal("-1.25"), "eksi bir tam yüzde yirmi beş"),
            (Decimal("0.001"), "sıfır tam binde bir"),
            (Decimal("0.0005"), "sıfır tam on binde beş"),
            (Decimal("0.00005"), "sıfır tam yüz binde beş"),
            (Decimal("0.000001"), "sıfır tam milyonda bir"),
        ]
        for deger, beklenen in vaka_listesi:
            self.assertEqual(sayiyi_yaziya_cevir(deger), beklenen)

        # bool veya sayı olmayan türlerde CalismaZamaniHatasi
        for gecersiz in [True, False, "42", [1], {"a": 1}, None]:
            with self.assertRaises(CalismaZamaniHatasi):
                sayiyi_yaziya_cevir(gecersiz)

        kod = """
        yazdır(sayı_yaz(0))
        yazdır(sayi_yaz(42))
        yazdır(sayı_okunuşu(100))
        yazdır(sayi_okunusu(1000))
        yazdır(sayı_yaz(-1205))
        yazdır(sayı_yaz(101000))
        yazdır(sayı_yaz(3.14))
        yazdır(sayı_okunuşu(0.5))
        yazdır(sayı_yaz(-1.25))
        yazdır(sayı_yaz(sayı: 21000))
        """
        beklenen_cikti = "\n".join([
            "sıfır",
            "kırk iki",
            "yüz",
            "bin",
            "eksi bin iki yüz beş",
            "yüz bir bin",
            "üç tam yüzde on dört",
            "sıfır tam onda beş",
            "eksi bir tam yüzde yirmi beş",
            "yirmi bir bin",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen_cikti)

    def test_04_yazidan_sayi_ve_sayi_donusumu(self):
        """B2. yazidan_sayiya_cevir, yazıdan_sayı ve sayı('kırk iki') desteği."""
        from decimal import Decimal
        from petek.calisma import yazidan_sayiya_cevir, sayiyi_yaziya_cevir

        vaka_listesi = [
            ("sıfır", 0),
            ("kırk iki", 42),
            ("kirk iki", 42),
            ("yüz", 100),
            ("bin", 1000),
            ("eksi bin iki yüz beş", -1205),
            ("iki yüz bir bin üç yüz", 201300),
            ("bir milyon beş yüz bin", 1500000),
            ("uc yuz bes", 305),
            ("üç tam yüzde on dört", Decimal("3.14")),
            ("sıfır tam onda beş", Decimal("0.5")),
            ("uc tam onda bes", Decimal("3.5")),
            ("eksi bir tam yüzde yirmi beş", Decimal("-1.25")),
            ("üç virgül beş", Decimal("3.5")),
            ("üç nokta beş", Decimal("3.5")),
            ("sıfır tam binde yedi", Decimal("0.007")),
            ("sıfır tam on binde beş", Decimal("0.0005")),
            ("sıfır tam yüz binde beş", Decimal("0.00005")),
            ("sıfır tam milyonda bir", Decimal("0.000001")),
        ]
        for metin_girdi, beklenen in vaka_listesi:
            sonuc = yazidan_sayiya_cevir(metin_girdi)
            self.assertEqual(sonuc, beklenen)
            self.assertIs(type(sonuc), type(beklenen))

        # Tersinirlik (round-trip) kontrolü
        for n in [0, 1, 7, 19, 42, 100, 105, 999, 1000, 1001, 21000, 101000, 201300, 1000000, -42, Decimal("3.14"), Decimal("-0.5")]:
            self.assertEqual(yazidan_sayiya_cevir(sayiyi_yaziya_cevir(n)), n)

        # Geçersiz metinlerde CalismaZamaniHatasi
        for hatali in ["", "   ", "merhaba dünya", "iki üç", "yirmi otuz", "bin milyon", "sıfır bir", "üç tam", "üç virgül", 123]:
            with self.assertRaises(CalismaZamaniHatasi):
                yazidan_sayiya_cevir(hatali)

        kod = """
        yazdır(yazıdan_sayı("kırk iki"))
        yazdır(yazidan_sayi("kirk iki"))
        yazdır(yazıdan_sayı("eksi bin iki yüz beş"))
        yazdır(yazıdan_sayı("üç tam yüzde on dört"))
        yazdır(yazıdan_sayı("üç virgül beş"))
        yazdır(yazıdan_sayı("üç nokta beş"))
        yazdır(sayı("kırk iki") + 8)
        yazdır(sayi("uc tam onda bes") * 2)
        yazdır(yazıdan_sayı(metinden: "iki yüz bir bin üç yüz"))
        """
        beklenen_cikti = "\n".join([
            "42",
            "42",
            "-1205",
            "3.14",
            "3.5",
            "3.5",
            "50",
            "7",
            "201300",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen_cikti)

        # sayı() çözülemeyen metinde mevcut hatayı aynen korumalı
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al('sayı("geçersiz_sayı_metni")')
        self.assertEqual(ctx.exception.mesaj, "'geçersiz_sayı_metni' bir sayıya dönüştürülemedi.")

    def test_05_morfolojik_hata_ipuclari(self):
        """C. turkce_kok_adaylari ve en_yakin_oner ile çekim eki / ünsüz yumuşaması duyarlı hata ipuçları."""
        from petek.hata import turkce_kok_adaylari, en_yakin_oner
        from petek.cevirici import cevir_ve_calistir

        # 1. turkce_kok_adaylari birim kontrolleri
        self.assertIn("kitap", turkce_kok_adaylari("kitaptan"))
        self.assertIn("kitap", turkce_kok_adaylari("kitaba"))
        self.assertIn("kitap", turkce_kok_adaylari("kitabı"))
        self.assertIn("petek", turkce_kok_adaylari("peteğe"))
        self.assertIn("renk", turkce_kok_adaylari("renge"))
        self.assertIn("ağaç", turkce_kok_adaylari("ağaca"))
        self.assertIn("kanat", turkce_kok_adaylari("kanada"))
        self.assertIn("sayılar", turkce_kok_adaylari("sayıları"))
        self.assertIn("sayı", turkce_kok_adaylari("sayıları"))

        # 2. en_yakin_oner birim kontrolleri
        self.assertEqual(
            en_yakin_oner("kitaptan", ["kitap", "defter"]),
            "'kitaptan' tanımlı değil. Bunu mu demek istedin: 'kitap'?"
        )
        self.assertEqual(
            en_yakin_oner("kitaba", ["kitap", "kalem"]),
            "'kitaba' tanımlı değil. Bunu mu demek istedin: 'kitap'?"
        )
        self.assertEqual(
            en_yakin_oner("peteğe", ["petek", "kovan"]),
            "'peteğe' tanımlı değil. Bunu mu demek istedin: 'petek'?"
        )
        self.assertEqual(
            en_yakin_oner("renge", ["renk", "boyut"]),
            "'renge' tanımlı değil. Bunu mu demek istedin: 'renk'?"
        )
        self.assertEqual(
            en_yakin_oner("sayilari", ["sayılar", "isim"]),
            "'sayilari' tanımlı değil. Bunu mu demek istedin: 'sayılar'?"
        )

        # 3. Yorumlayıcı ve çeviricide çalışma zamanı tanımsız değişken ipucu kontrolleri
        test_kodlari = [
            ("değişken kitap = 'Çalıkuşu'\nyazdır(kitaptan)", "kitap"),
            ("değişken kitap = 'Çalıkuşu'\nyazdır(kitaba)", "kitap"),
            ("değişken sayılar = [1, 2, 3]\nyazdır(sayıları)", "sayılar"),
            ("değişken ağaç = 'Çınar'\nyazdır(ağacından)", "ağaç"),
        ]
        for kod, beklenen_aday in test_kodlari:
            with self.assertRaises(CalismaZamaniHatasi) as ctx_y:
                calistir_ve_cikti_al(kod)
            self.assertIn(f"Bunu mu demek istedin: '{beklenen_aday}'?", ctx_y.exception.ipucu)

            with self.assertRaises(CalismaZamaniHatasi) as ctx_c:
                cevir_ve_calistir(kod, dosya_adi="<test>")
            self.assertIn(f"Bunu mu demek istedin: '{beklenen_aday}'?", ctx_c.exception.ipucu)

    def test_06_hal_ekleriyle_parametre_baglama(self):
        """D. Hal ekleriyle (ve ünsüz yumuşaması / ASCII katlamayla) semantik parametre bağlama."""
        kod = """
        # 1. Yerleşik işlevlerde hal ekli parametreler
        yazdır(aralık(başlangıçtan: 1, bitişe: 5))
        yazdır(aralik(baslangictan: 2, bitise: 8, adimla: 2))
        yazdır(böl(metinden: "a,b,c", ayraçla: ","))
        yazdır(birleştir(diziden: ["bal", "petek"], ayraçla: "-"))
        yazdır(yuvarla(sayıyı: 3.14159, basamağa: 2))

        # 2. Kullanıcı işlevlerinde hal ekli parametreler
        işlev aktar(kaynak, hedef):
            döndür kaynak + " -> " + hedef

        yazdır(aktar(kaynaktan: "A", hedefe: "B"))
        yazdır(aktar(hedefe: "Kovan", kaynaktan: "Çiçek"))
        yazdır(aktar(kaynağa: "X", hedeften: "Y"))

        # 3. Ünsüz yumuşamalı parametre adları
        işlev incele(kitap, petek, renk = "altın"):
            döndür "{kitap} / {petek} / {renk}"

        yazdır(incele(kitaptan: "X", peteğe: "Y"))
        yazdır(incele(kitaba: "A", petekten: "B", renge: "sarı"))
        yazdır(incele(kitabi: "K", petegi: "P", rengi: "mavi"))

        # 4. Kalıp kendiliğinden kurucu ve metotlarda hal ekli parametreler
        kalıp Rota:
            başlangıç = ""
            bitiş = ""
            işlev özet(bu, araç):
                döndür "{bu.başlangıç}-{bu.bitiş} ({araç})"

        değişken r = Rota(başlangıçtan: "Ankara", bitişe: "İzmir")
        yazdır(r.özet(araçla: "tren"))
        """
        beklenen = "\n".join([
            "[1, 2, 3, 4, 5]",
            "[2, 4, 6, 8]",
            '["a", "b", "c"]',
            "bal-petek",
            "3.14",
            "A -> B",
            "Çiçek -> Kovan",
            "X -> Y",
            "X / Y / altın",
            "A / B / sarı",
            "K / P / mavi",
            "Ankara-İzmir (tren)",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)


class TestOneri112(unittest.TestCase):
    """Görev 11.2: Son-Takılı Yüklem/Sorgu Sözdizimi, Üleştirme ve Birinci Sınıf Aralık İfadesi, Küme Kurucu ve Türkçe Veri Akışı/Yoksa Testleri."""

    def _calistir_iki_motor(self, kod):
        """Kodu hem yorumlayıcıda hem çeviricide çalıştırır, çıktıların birebir aynı olduğunu doğrular."""
        from petek.cevirici import cevir_ve_calistir

        cikti_yor = calistir_ve_cikti_al(kod)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=io.StringIO())
        cikti_cev = f.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        return cikti_yor

    def _hata_iki_motor(self, kod, hata_sinifi):
        """Kodun hem yorumlayıcıda hem çeviricide aynı hata sınıfını fırlattığını doğrular."""
        from petek.cevirici import cevir_ve_calistir

        with self.assertRaises(hata_sinifi):
            calistir_ve_cikti_al(kod)
        with self.assertRaises(hata_sinifi):
            cevir_ve_calistir(kod, dosya_adi="<test>")

    def test_01_yerlesik_yuklemler(self):
        """A1. Yerleşik yüklem (predicate) işlevleri ve ASCII ikizleri."""
        kod = """
        yazdır(çift_mi(4), cift_mi(0), çift_mi(-6), çift_mi(4.0), çift_mi(3), çift_mi(2.5))
        yazdır(tek_mi(3), tek_mi(-5), tek_mi(3.0), tek_mi(4), tek_mi(3.5))
        yazdır(asal_mı(2), asal_mi(3), asal_mı(17), asal_mı(13.0), asal_mı(1), asal_mı(0), asal_mı(-7), asal_mı(9), asal_mı(2.5))
        yazdır(pozitif_mi(5), pozitif_mi(0.1), pozitif_mi(0), pozitif_mi(-3))
        yazdır(negatif_mi(-5), negatif_mi(-0.1), negatif_mi(0), negatif_mi(3))
        yazdır(tam_mı(10), tam_mi(10.0), tam_mı(-3), tam_mı(2.5), tam_mı(doğru), tam_mı("10"), tam_mı(boş))
        yazdır(boş_mu(boş), bos_mu(""), boş_mu([]), boş_mu({}), boş_mu(0), boş_mu(yanlış), boş_mu("a"), boş_mu([1]), boş_mu({"a": 1}))
        yazdır(sayı_mı(42), sayi_mi(3.14), sayı_mı(doğru), sayı_mı("42"))
        yazdır(metin_mi("bal"), metin_mi(42), dizi_mi([1, 2]), dizi_mi("bal"))
        yazdır(sözlük_mü({"a": 1}), sozluk_mu([1]), mantık_mı(doğru), mantik_mi(yanlış), mantık_mı(1))
        yazdır(çift_mi(sayıyı: 8), asal_mı(sayıdan: 11), boş_mu(değeri: []))
        """
        beklenen = "\n".join([
            "doğru doğru doğru doğru yanlış yanlış",
            "doğru doğru doğru yanlış yanlış",
            "doğru doğru doğru doğru yanlış yanlış yanlış yanlış yanlış",
            "doğru doğru yanlış yanlış",
            "doğru doğru yanlış yanlış",
            "doğru doğru doğru yanlış yanlış yanlış yanlış",
            "doğru doğru doğru doğru yanlış yanlış yanlış yanlış yanlış",
            "doğru doğru yanlış yanlış",
            "doğru yanlış doğru yanlış",
            "doğru yanlış doğru doğru yanlış",
            "doğru doğru doğru",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        for hatali in [
            'çift_mi("4")',
            'çift_mi(doğru)',
            'tek_mi("3")',
            'tek_mi(yanlış)',
            'asal_mı("7")',
            'asal_mı(doğru)',
            'pozitif_mi("1")',
            'pozitif_mi(doğru)',
            'negatif_mi("-1")',
            'negatif_mi(yanlış)',
        ]:
            self._hata_iki_motor(hatali, CalismaZamaniHatasi)

    def test_02_son_takili_yuklem_sozdizimi(self):
        """A2. UFCS yüklem/sorgu çağrıları ('x.çift_mi()', 'x.boş_mu() değil') ve kullanıcı tanımlı '_mi' işlevleri."""
        kod = """
        değişken sayı = 8
        eğer sayı.çift_mi() ise:
            yazdır("çift")

        eğer sayı.tek_mi() değil ise:
            yazdır("tek değil")

        değişken liste = [2, 3, 4, 5, 6, 7]
        eğer liste.boş_mu() değil:
            yazdır("dolu")

        yazdır(liste -> süz(x => x.asal_mı()))
        yazdır(liste -> süz(x => x.çift_mi() değil))
        yazdır((3 + 4).tek_mi(), (2 * 3).çift_mi(), [].boş_mu(), [1].boş_mu() değil)
        yazdır("merhaba".metin_mi(), 42.sayı_mı(), {"a": 1}.sözlük_mü(), doğru.mantık_mı())

        # Kullanıcı tanımlı yüklem işlevleri (_mı, _mi, _mu, _mü)
        işlev reşit_mi(yaş):
            döndür yaş >= 18

        işlev uygun_mu(puan):
            döndür puan >= 70

        yazdır(20.reşit_mi(), 15.reşit_mi(), 15.reşit_mi() değil)
        yazdır(85.uygun_mu(), 50.uygun_mu() değil)

        # '_mi' ile biten değişken tanımlama ve atama bozulmamalı
        değişken bitti_mi = yanlış
        bitti_mi = doğru
        yazdır(bitti_mi)
        """
        beklenen = "\n".join([
            "çift",
            "tek değil",
            "dolu",
            "[2, 3, 5, 7]",
            "[3, 5, 7]",
            "doğru doğru doğru doğru",
            "doğru doğru doğru doğru",
            "doğru yanlış doğru",
            "doğru doğru",
            "doğru",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_03_ulestirme_ve_birinci_sinif_aralik_ifadesi(self):
        """B. Üleştirme ('ikişer', 'üçer', '2\\'şer') ve birinci sınıf aralık ifadesi ('1 .. 10 [ikişer]')."""
        kod = """
        # 1. Döngülerde üleştirme (3 konumda + rakamlı üleştirme)
        değişken a = []
        1 .. 9 arası ikişer her i için:
            ekle(a, i)
        yazdır(a)

        değişken b = []
        1 .. 9 ikişer arası her i için:
            ekle(b, i)
        yazdır(b)

        değişken c = []
        1 .. 9 arası her i için ikişer:
            ekle(c, i)
        yazdır(c)

        değişken d = []
        1 .. 10 arası 3'er her i için:
            ekle(d, i)
        yazdır(d)

        değişken e = []
        0 .. 20 arası 5'er her i için:
            ekle(e, i)
        yazdır(e)

        değişken f = []
        10 .. 40 arası onar her i için:
            ekle(f, i)
        yazdır(f)

        # 2. Dilimlemede üleştirme
        değişken dizi = [10, 20, 30, 40, 50, 60, 70]
        yazdır(dizi[0:7:2])
        yazdır(dizi[0:7:3])
        yazdır(dizi[1:6:2])
        yazdır("abcdefg"[0:7:2])

        # 3. Birinci sınıf aralık ifadeleri
        değişken s1 = 1 .. 5
        değişken s2 = 1 .. 9 ikişer
        değişken s3 = 0 .. 15 5'er
        değişken s4 = 10 .. 2 adım -2
        yazdır(s1)
        yazdır(s2)
        yazdır(s3)
        yazdır(s4)
        yazdır(1 .. 6 üçer)
        yazdır((1 .. 10) -> toplam)
        yazdır(1 .. 5 -> çarpım)

        # 4. Üleştirme kelimesi değişken adı olarak da kullanılabilir
        değişken ikişer = 99
        yazdır(ikişer)
        """
        beklenen = "\n".join([
            "[1, 3, 5, 7, 9]",
            "[1, 3, 5, 7, 9]",
            "[1, 3, 5, 7, 9]",
            "[1, 4, 7, 10]",
            "[0, 5, 10, 15, 20]",
            "[10, 20, 30, 40]",
            "[10, 30, 50, 70]",
            "[10, 40, 70]",
            "[20, 40, 60]",
            "aceg",
            "[1, 2, 3, 4, 5]",
            "[1, 3, 5, 7, 9]",
            "[0, 5, 10, 15]",
            "[10, 8, 6, 4, 2]",
            "[1, 4]",
            "55",
            "120",
            "99",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        # Hatalı döngü sözdizimi koruması ('arası' veya 'her' olmadan geçersiz)
        self._hata_iki_motor("1 .. 5 i için:\n    yazdır(i)", SozdizimHatasi)

    def test_04_kume_kurucu_liste_ureticisi(self):
        """C. Küme kurucu / liste üreticisi (Matematiksel ve Türkçe SOV biçimleri)."""
        kod = """
        değişken sayılar = [1, 2, 3, 4, 5, 6, 7, 8]

        # 1. Matematiksel küme gösterimi
        yazdır([x ** 2 her x için sayılar içinde])
        yazdır([x ** 2 her x için 1 .. 10 içinde eğer x.çift_mi()])
        yazdır([i * 10 her i için 1 .. 5 arası])
        yazdır([x + 1 her x için 1 .. 7 ikişer içinde])

        # 2. Türkçe SOV (Kaynak-Önce) gösterimi
        yazdır([sayılar içindeki her x için x * 10])
        yazdır([sayılar içindeki her x için eğer x > 5 ise x * 10])
        yazdır([1 .. 6 içindeki her n için n ** 2 eğer n.tek_mi()])
        yazdır([1 .. 9 ikişer içinden her n için n + 100])
        yazdır(["bal" içindeki her h için büyük_harf(h)])

        # 3. Kapsam yalıtımı: dıştaki x değişkeni bozulmamalı
        değişken x = 777
        değişken kareler = [x * x her x için 1 .. 4 içinde]
        yazdır(kareler, x)
        """
        beklenen = "\n".join([
            "[1, 4, 9, 16, 25, 36, 49, 64]",
            "[4, 16, 36, 64, 100]",
            "[10, 20, 30, 40, 50]",
            "[2, 4, 6, 8]",
            "[10, 20, 30, 40, 50, 60, 70, 80]",
            "[60, 70, 80]",
            "[1, 9, 25]",
            "[101, 103, 105, 107, 109]",
            '["B", "A", "L"]',
            "[1, 4, 9, 16] 777",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        self._hata_iki_motor("yazdır([x her x için 123 içinde])", CalismaZamaniHatasi)

    def test_05_veri_akisi_koleksiyon_cebiri_ve_yoksa(self):
        """D. Veri akışı yerleşikleri (toplam, çarpım, ortalama, en_büyük, en_küçük, tekil, say, grupla, hepsi_mi, herhangi_mi) ve 'yoksa'."""
        kod = """
        # 1. Koleksiyon cebiri yerleşikleri
        yazdır(toplam([1, 2, 3, 4]), toplam([1, 2, 3], 10), toplam(diziden: [5, 5], başlangıçla: 20))
        yazdır(çarpım([1, 2, 3, 4]), carpim([2, 3], 10))
        yazdır(ortalama([10, 20, 30]), ortalama([1, 2]))
        yazdır(en_büyük([10, 50, 20]), en_küçük([10, 50, 20]))
        yazdır(en_buyuk(["c", "ç", "d"]), en_kucuk(["i", "ı", "j"]))

        değişken öğrenciler = [{"ad": "Ali", "not": 70}, {"ad": "Ayşe", "not": 95}, {"ad": "Can", "not": 80}]
        yazdır(en_büyük(öğrenciler, ö => ö["not"])["ad"])
        yazdır(en_küçük(öğrenciler, anahtarla: ö => ö["not"])["ad"])

        yazdır(tekil([3, 1, 2, 1, 3, 4, 2]))
        yazdır(tekil(["elma", "armut", "elma"]))
        yazdır(say([10, 20, 30]), say([1, 2, 3, 4, 5, 6], x => x.çift_mi()), say([1, 2, 2, 3, 2], 2), say("adana", "a"))

        değişken g = grupla(1 .. 6, x => x % 2)
        yazdır(g[1], g[0])

        yazdır(hepsi_mi([2, 4, 6], x => x.çift_mi()), hepsi_mi([2, 3, 6], x => x.çift_mi()))
        yazdır(herhangi_mi([1, 3, 4], x => x.çift_mi()), herhangi_mi([1, 3, 5], x => x.çift_mi()))
        yazdır([doğru, 1, "a"].hepsi_mi(), [doğru, yanlış].hepsi_mi(), [yanlış, 0, "a"].herhangi_mi(), [yanlış, 0].herhangi_mi())

        # 2. Boru hattı (->) zincirleri
        yazdır(1 .. 10 -> süz(x => x.asal_mı()) -> eşle(x => x ** 2) -> toplam)
        yazdır([5, 2, 5, 8, 2, 9] -> tekil -> sırala -> ortalama)

        # 3. 'boşsa' boş-birleştirme (null-coalescing) operatörü
        değişken a = boş
        değişken b = "Petek"
        yazdır(a boşsa "Varsayılan")
        yazdır(b boşsa "Varsayılan")
        yazdır(boş boşsa yok boşsa "Üçüncü")

        # 0, yanlış, "", [] boş değildir; boşsa sol tarafı korur
        yazdır(0 boşsa 99, yanlış boşsa doğru, "" boşsa "dolu", [] boşsa [1])

        # Kısa devre (short-circuit) doğrulaması
        değişken sayac = []
        işlev yan_etki():
            ekle(sayac, 1)
            döndür "çağrıldı"

        yazdır("hazır" boşsa yan_etki(), uzunluk(sayac))
        yazdır(boş boşsa yan_etki(), uzunluk(sayac))
        """
        beklenen = "\n".join([
            "10 16 30",
            "24 60",
            "20 1.5",
            "50 10",
            "d ı",
            "Ayşe",
            "Ali",
            "[3, 1, 2, 4]",
            '["elma", "armut"]',
            "3 3 3 3",
            "[1, 3, 5] [2, 4, 6]",
            "doğru yanlış",
            "doğru yanlış",
            "doğru yanlış doğru yanlış",
            "87",
            "6",
            "Varsayılan",
            "Petek",
            "Üçüncü",
            '0 yanlış  []',
            "hazır 0",
            "çağrıldı 1",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        for hatali in [
            'toplam([1, "a"])',
            'çarpım([1, "a"])',
            'ortalama([])',
            'en_büyük([])',
            'en_küçük([])',
        ]:
            self._hata_iki_motor(hatali, CalismaZamaniHatasi)


class TestOneri121(unittest.TestCase):
    """Görev 12.1: Evrensel İşlev Çağrısı (UFCS), Genel Son-Takılı 'değil' ve Eski Son-Takılı Yüklem Kaldırımı."""

    def _calistir_iki_motor(self, kod):
        """Kodu hem yorumlayıcıda hem çeviricide çalıştırır, çıktıların birebir aynı olduğunu doğrular."""
        from petek.cevirici import cevir_ve_calistir

        cikti_yor = calistir_ve_cikti_al(kod)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=io.StringIO())
        cikti_cev = f.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        return cikti_yor

    def _hata_iki_motor(self, kod, hata_sinifi):
        """Kodun hem yorumlayıcıda hem çeviricide aynı hata sınıfını fırlattığını doğrular."""
        from petek.cevirici import cevir_ve_calistir

        with self.assertRaises(hata_sinifi) as ctx_yor:
            calistir_ve_cikti_al(kod)
        with self.assertRaises(hata_sinifi) as ctx_cev:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        return ctx_yor.exception, ctx_cev.exception

    def test_01_yerlesiklerle_ufcs(self):
        """1. Sayı, metin, dizi ve sözlük türlerinde yerleşik işlevlerle UFCS ve zincirleme."""
        kod = """
        # Sayı ve boş
        yazdır(4.çift_mi(), 4.0.tam_mı(), (-5).negatif_mi(), 7.asal_mı(), boş.boş_mu())

        # Metin
        yazdır("merhaba".büyük_harf())
        yazdır("a,b,c".böl(","))
        yazdır("  petek  ".kırp().büyük_harf())

        # Dizi, zincirleme ve yerleşik adlı argümanlar
        yazdır([3, 1, 2].sırala().ters())
        yazdır([3, 1, 2].sırala(ters: doğru))

        değişken meyveler = ["Elma", "Armut", "Muz"]
        meyveler.ekle("Karpuz")
        yazdır(meyveler)
        değişken cikan = meyveler.çıkar(sıra: 1)
        yazdır(cikan, meyveler)

        # Aralık ve akış zinciri
        yazdır((1 .. 10).süz(x => x.çift_mi()).eşle(x => x ** 2).toplam())

        # Sözlük
        değişken s = {"a": 1, "b": 2}
        yazdır(s.anahtarlar())
        yazdır(s.uzunluk())
        """
        beklenen = "\n".join([
            "doğru doğru doğru doğru doğru",
            "MERHABA",
            '["a", "b", "c"]',
            "PETEK",
            "[3, 2, 1]",
            "[3, 2, 1]",
            '["Elma", "Armut", "Muz", "Karpuz"]',
            'Armut ["Elma", "Muz", "Karpuz"]',
            "220",
            '["a", "b"]',
            "2",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_02_kullanici_ve_yerel_islevlerle_ufcs(self):
        """2. Üst düzey, işlev içi (yerel/closure) işlevler ve Kalıp nesnesi üzerinde serbest işlevle UFCS."""
        kod = """
        # Üst düzey kullanıcı işlevi
        işlev reşit_mi(yaş):
            döndür yaş >= 18

        işlev katla(x, çarpan = 2):
            döndür x * çarpan

        yazdır(20.reşit_mi(), 12.reşit_mi(), 7.katla(), 7.katla(çarpan: 3))

        # İşlev içi yerel işlev ve iç içe kapanış (closure)
        işlev yerel_test(taban):
            işlev yerel_mi(x):
                döndür x > taban
            değişken kisa_artir = x => x + taban
            işlev ic_cagir(deger):
                döndür deger.yerel_mi()
            döndür [5.yerel_mi(), 2.yerel_mi(), 5.kisa_artir(), ic_cagir(6)]

        yazdır(yerel_test(3))

        # Kalıp nesnesi üzerinde serbest işlev
        kalıp Kovan:
            ad = ""
            bal = 0

        işlev özet(k):
            döndür "{k.ad}: {k.bal} kg"

        değişken k1 = Kovan("Kuzey", 12)
        yazdır(k1.özet())
        """
        beklenen = "\n".join([
            "doğru yanlış 14 21",
            "[doğru, yanlış, 8, doğru]",
            "Kuzey: 12 kg",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_03_oncelik_yan_etki_ve_hata_korumasi(self):
        """3. Kalıp metodu, PetekKuyrugu, sözlük anahtarı ve modül önceliği; tek değerlendirme ve hata koruması."""
        kod = """
        # Kalıp metodu aynı adlı küresel işlevden önceliklidir
        işlev tanit(x):
            döndür "serbest"

        kalıp Ari:
            ad = ""
            işlev tanit():
                döndür "metot:" + bu.ad

        değişken a = Ari("Maya")
        yazdır(a.tanit(), "düz".tanit())

        # PetekKuyrugu.boş_mu() sıfır argümanla kuyruk metodunu çağırır
        değişken k = petek_kuyruğu()
        yazdır(k.boş_mu())
        k.koy("polen")
        yazdır(k.boş_mu(), k.al(), k.boş_mu())

        # Sözlük anahtarı UFCS'ten önceliklidir
        değişken soz = {"uzunluk": () => 999, "boş_mu": () => "sözlük_metodu"}
        yazdır(soz.uzunluk(), soz.boş_mu())

        # Modül (kullan) işlevi aynı adlı küresel işlevden (UFCS) önceliklidir
        işlev konum(x):
            döndür "ufcs_konum"
        kullan "cizim" olarak cz
        cz.çizim_temizle()
        cz.ileri(10)
        yazdır(cz.konum())

        # Alıcı ifadesi yan etkiliyse yalnızca BİR KEZ değerlendirilir
        değişken sayac = 0
        işlev alici_uret():
            sayac += 1
            döndür [3, 1, 2]

        değişken sirali = alici_uret().sırala()
        yazdır(sirali, sayac)

        # Kalıp metodu çağrısında da alıcı tek kez değerlendirilir
        değişken sayac2 = 0
        işlev ari_uret():
            sayac2 += 1
            döndür Ari("Zeynep")

        yazdır(ari_uret().tanit(), sayac2)
        """
        beklenen = "\n".join([
            "metot:Maya serbest",
            "doğru",
            "yanlış polen doğru",
            "2 yanlış",
            "[0, 10]",
            "[1, 2, 3] 1",
            "metot:Zeynep 1",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        # Çağrısız nitelik okuma UFCS tetiklememelidir
        e_yor, e_cev = self._hata_iki_motor("değişken x = 4.çift_mi", CalismaZamaniHatasi)
        self.assertEqual(e_yor.mesaj, e_cev.mesaj)
        self.assertIn("nitelik erişimi yapılamaz", e_yor.mesaj)

        # Tanımsız metot/işlev mevcut hata mesajını korumalıdır
        kod_olmayan = """
        kalıp Kutu:
            deger = 1
        değişken k1 = Kutu(5)
        k1.olmayan()
        """
        e_yor2, e_cev2 = self._hata_iki_motor(kod_olmayan, CalismaZamaniHatasi)
        self.assertEqual(e_yor2.mesaj, e_cev2.mesaj)
        self.assertIn("olmayan", e_yor2.mesaj)

        # Çağrılamaz küresel ad UFCS'e düşüp maskeleme yapmamalıdır
        kod_cagrilamaz = """
        değişken olmayan = 123
        kalıp Kutu:
            deger = 1
        değişken k1 = Kutu(5)
        k1.olmayan()
        """
        e_yor3, e_cev3 = self._hata_iki_motor(kod_cagrilamaz, CalismaZamaniHatasi)
        self.assertEqual(e_yor3.mesaj, e_cev3.mesaj)
        self.assertIn("olmayan", e_yor3.mesaj)

        # Görünür UFCS yokken sözlükte nokta çağrısı desteklenmez (0.7.0)
        e_yor4, e_cev4 = self._hata_iki_motor('değişken s = {"özel_anahtar": 42}\ns.özel_anahtar()', CalismaZamaniHatasi)
        self.assertEqual(e_yor4.mesaj, e_cev4.mesaj)
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; s["özel_anahtar"](...) yaz.', e_yor4.mesaj)

    def test_04_genel_son_takili_degil(self):
        """4. Genel son-takılı 'değil' ('ifade değil') ve mevcut 'değil x' / 'içinde değil' uyumu."""
        kod = """
        yazdır(4.çift_mi() değil, 3.çift_mi() değil, 3.çift_mi() degil)

        # Kuyruk ile sonradan iken + son-takılı değil
        değişken kuyruk = petek_kuyruğu()
        kuyruk.koy(10)
        kuyruk.koy(20)
        kuyruk.koy(30)
        değişken alinanlar = []
        kuyruk.boş_mu() değil iken:
            alinanlar.ekle(kuyruk.al())
        yazdır(alinanlar)

        # Eğer koşullarında son-takılı değil
        değişken hazır = yanlış
        eğer hazır değil ise:
            yazdır("bekle")

        değişken a = 5
        değişken b = 9
        eğer a == b değil ise:
            yazdır("farklı")

        # Mantıksal bağlaçlarla öncelik (x değil ve y == (değil x) ve y)
        değişken x = yanlış
        değişken y = doğru
        yazdır(x değil ve y, y değil ve x, x veya y değil, değil x)

        # Mevcut 'içinde değil' korunur
        değişken kovan = ["polen", "nektar"]
        yazdır("bal" kovan içinde değil, "polen" kovan içinde değil)

        # Çok satırlı parantezli ifade sonrasında aynı satırda değil
        değişken cok_satirli = (
            a == b
        ) değil
        yazdır(cok_satirli)
        """
        beklenen = "\n".join([
            "yanlış doğru doğru",
            "[10, 20, 30]",
            "bekle",
            "farklı",
            "doğru yanlış yanlış doğru",
            "doğru yanlış",
            "doğru",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        # '!' sembolü son-takılı değil olarak kabul edilmemelidir
        self._hata_iki_motor("yazdır(doğru !)", SozdizimHatasi)

    def test_05_eski_son_takili_yuklem_kaldirildi(self):
        """5. Eski parantezsiz 'x çift_mi' / 'liste boş_mu' sözdizimi artık SozdizimHatasi ve açıklayıcı hata iletisi vermelidir."""
        ornekler_ve_hatalar = [
            ("yazdır(4 çift_mi)", "Argüman listesini kapatmak için ')' bekleniyordu."),
            ("değişken liste = []\nyazdır(liste boş_mu)", "Argüman listesini kapatmak için ')' bekleniyordu."),
            ("değişken x = 4\neğer x çift_mi ise:\n    yazdır(x)", "Satırın burada bitmesi bekleniyordu, ama 'çift_mi' geldi."),
            ("değişken liste = []\neğer liste boş_mu:\n    yazdır(1)", "Satırın burada bitmesi bekleniyordu, ama 'boş_mu' geldi."),
            ("yazdır([x her x için [1, 2] içinde eğer x çift_mi])", "Küme kurucu ifadeyi kapatmak için ']' bekleniyordu."),
        ]
        for eski_sozdizimi, beklenen_mesaj in ornekler_ve_hatalar:
            e_yor, e_cev = self._hata_iki_motor(eski_sozdizimi, SozdizimHatasi)
            self.assertEqual(e_yor.mesaj, beklenen_mesaj)
            self.assertEqual(e_cev.mesaj, beklenen_mesaj)


class TestOneri122(unittest.TestCase):
    """Görev 12.2 (PGÖ 0001 Deney 1): Baştaki 'eğer' olmadan 'koşul ise', tek satırlık koruyucular ve değer üreten şart ifadesi."""

    def _calistir_iki_motor(self, kod):
        """Kodu hem yorumlayıcıda hem çeviricide (--hızlı) çalıştırır, çıktıların birebir aynı olduğunu doğrular."""
        from petek.cevirici import cevir_ve_calistir

        cikti_yor = calistir_ve_cikti_al(kod)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=io.StringIO())
        cikti_cev = f.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        return cikti_yor

    def _hata_iki_motor(self, kod, hata_sinifi):
        """Kodun hem yorumlayıcıda hem çeviricide aynı hata sınıfını fırlattığını doğrular."""
        from petek.cevirici import cevir_ve_calistir

        with self.assertRaises(hata_sinifi) as ctx_yor:
            calistir_ve_cikti_al(kod)
        with self.assertRaises(hata_sinifi) as ctx_cev:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        return ctx_yor.exception, ctx_cev.exception

    def test_01_bastaki_egersiz_cok_satirli_kosul_ise(self):
        """1. Baştaki 'eğer' olmadan çok satırlı 'koşul ise:' ve ':' olmadan 'son' blokları."""
        kod = """
        işlev not_harfi_iki_nokta(puan):
            puan >= 85 ise:
                döndür "Pekiyi"
            yoksa puan >= 70 ise:
                döndür "İyi"
            değilse puan >= 55 ise:
                döndür "Orta"
            yoksa:
                döndür "Kaldı"

        işlev not_harfi_son(puan):
            puan >= 85 ise
                yazdır("S:" + metin(puan) + ":Pekiyi")
            yoksa puan >= 70 ise
                yazdır("S:" + metin(puan) + ":İyi")
            değilse puan >= 55 ise
                yazdır("S:" + metin(puan) + ":Orta")
            değilse
                yazdır("S:" + metin(puan) + ":Kaldı")

        yazdır(not_harfi_iki_nokta(92), not_harfi_iki_nokta(75), not_harfi_iki_nokta(60), not_harfi_iki_nokta(40))
        not_harfi_son(90)
        not_harfi_son(72)
        not_harfi_son(55)
        not_harfi_son(30)
        """
        beklenen = "\n".join([
            "Pekiyi İyi Orta Kaldı",
            "S:90:Pekiyi",
            "S:72:İyi",
            "S:55:Orta",
            "S:30:Kaldı",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_02_tek_satirlik_koruyucu_deyimler(self):
        """2. Tek satırlık koruyucu deyimler: devam, kır, döndür, çağrı, eğer ile, yoksa/değilse ile atama."""
        kod = """
        # Döngü içinde devam ve kır koruyucuları (hem 'eğer'siz hem 'eğer'li)
        değişken secilenler = []
        1 .. 10 arası her k için:
            k == 3 ise devam
            eğer k == 4 ise devam
            k == 6 ise kır
            secilenler.ekle(k)
        yazdır(secilenler)

        # İşlevde taban koşulu koruyucusu
        işlev fakt(n):
            n <= 1 ise döndür 1
            döndür n * fakt(n - 1)
        yazdır(fakt(5))

        # Tek satır çağrı ve yoksa/değilse dalları
        değişken yaş = 20
        yaş >= 18 ise yazdır("Yetişkin")
        yaş < 18 ise yazdır("Hata") yoksa yazdır("Reşit")

        değişken a = 5
        değişken x = 0
        a > 0 ise x = 1 yoksa x = 2
        yazdır(x)
        a = -3
        a > 0 ise x = 1 yoksa x = 2
        yazdır(x)

        # Tek satır zincirli değilse ... ise ... değilse ...
        işlev sinifla(p):
            değişken durum = ""
            p >= 85 ise durum = "A" değilse p >= 70 ise durum = "B" yoksa durum = "C"
            döndür durum
        yazdır(sinifla(90), sinifla(75), sinifla(50))

        # Tek satır koruyucu içinde parantezli boşsa boş-birleştirme
        değişken ad = boş
        yaş >= 18 ise yazdır(ad boşsa "Misafir") yoksa yazdır("Küçük")
        """
        beklenen = "\n".join([
            "[1, 2, 5]",
            "120",
            "Yetişkin",
            "Reşit",
            "1",
            "2",
            "A B C",
            "Misafir",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_03_tek_satirlik_deger_ureten_sart_ifadesi(self):
        """3. Tek satırlık değer üreten şart ifadesi: yoksa, değilse, zincirli, döndür, argüman ve kısa işlev."""
        kod = """
        değişken yaş = 20
        değişken etiket1 = yaş >= 18 ise "Yetişkin" yoksa "Çocuk"
        değişken etiket2 = yaş < 18 ise "Çocuk" değilse "Yetişkin"
        yazdır(etiket1, etiket2)

        # Zincirli şart ifadesi (sağdan birleşimli + isteğe bağlı 'eğer')
        işlev isaret(x):
            döndür x > 0 ise "pozitif" yoksa x < 0 ise "negatif" yoksa "sıfır"

        işlev isaret_egerli(x):
            döndür x > 0 ise "pozitif" yoksa eğer x < 0 ise "negatif" değilse "sıfır"

        yazdır(isaret(7), isaret(-2), isaret(0))
        yazdır(isaret_egerli(3), isaret_egerli(-9), isaret_egerli(0))

        # döndür ile tek satır şart ifadesi
        işlev fark(a, b):
            döndür a > b ise a - b yoksa b - a
        yazdır(fark(10, 4), fark(4, 10))

        # Fonksiyon argümanında, biçimli metinde ve kısa işlevde (=>)
        yazdır("Sonuç:", 5 > 3 ise 100 yoksa 200)
        değişken mutlak = x => x >= 0 ise x yoksa -x
        yazdır([-5, 0, 7] -> eşle(mutlak))
        yazdır([1, 2, 3, 4] -> eşle(x => x.çift_mi() ise "Ç" yoksa "T"))
        yazdır("Durum: {yaş >= 18 ise 'tamam' yoksa 'bekle'}")
        """
        beklenen = "\n".join([
            "Yetişkin Yetişkin",
            "pozitif negatif sıfır",
            "pozitif negatif sıfır",
            "6 6",
            "Sonuç: 100",
            "[5, 0, 7]",
            '["T", "Ç", "T", "Ç"]',
            "Durum: tamam",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_04_cok_satirli_girintili_deger_ureten_sart_ifadesi_ve_repl(self):
        """4. Çok satırlı girintili değer üreten şart ifadesi (değişken, sabit, atama, döndür) ve REPL blok_derinligi."""
        kod = """
        işlev karne(puan):
            değişken sonuç =
                puan >= 85 ise "Pekiyi (5)"
                puan >= 70 ise "İyi (4)"
                puan >= 55 ise "Orta (3)"
                yoksa "Kaldı (1)"
            döndür sonuç

        yazdır(karne(95))
        yazdır(karne(75))
        yazdır(karne(60))
        yazdır(karne(40))

        # Normal atama ve değilse / yoksa ... ise varyasyonları
        değişken x = 12
        değişken aciklama = ""
        aciklama =
            x < 0 ise "negatif"
            yoksa x == 0 ise "sıfır"
            değilse x < 10 ise "tek basamak"
            değilse "büyük"
        yazdır(aciklama)

        # Sabit tanımı ve 'yoksa:' / 'yoksa ->'
        sabit sabit_sonuc =
            x > 100 ise "çok büyük"
            yoksa: "normal"
        yazdır(sabit_sonuc)

        # döndür ile özyinelemeli faktöriyel
        işlev faktöriyel(n):
            döndür
                n <= 1 ise 1
                yoksa n * faktöriyel(n - 1)
        yazdır(faktöriyel(6))
        """
        beklenen = "\n".join([
            "Pekiyi (5)",
            "İyi (4)",
            "Orta (3)",
            "Kaldı (1)",
            "büyük",
            "normal",
            "720",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        # REPL blok_derinligi denetimi
        self.assertEqual(blok_derinligi("değişken sonuç ="), 1)
        self.assertEqual(blok_derinligi("sonuç ="), 1)
        self.assertEqual(blok_derinligi("puan >= 85 ise:"), 1)
        self.assertEqual(blok_derinligi("puan >= 85 ise"), 1)
        self.assertEqual(blok_derinligi("değişken sonuç =\n    puan >= 85 ise \"Pekiyi\""), 1)
        # Değer üreten seçim ifadesi: 'değilse' dalı gelene kadar devam satırı beklenir (2026-11-30)
        self.assertEqual(blok_derinligi("r = puan değerine göre:\n    85 .. 100 ise \"Pekiyi\""), 1)
        self.assertEqual(blok_derinligi("r = puan değerine göre:\n    85 .. 100 ise \"Pekiyi\"\n    değilse \"Diğer\""), 1)
        self.assertEqual(blok_derinligi("a, b = 1, 2; a, b = b, a"), 0)
        self.assertEqual(blok_derinligi("x == 5"), 0)
        self.assertEqual(blok_derinligi("x != 5"), 0)
        self.assertEqual(blok_derinligi("x <= 5"), 0)
        self.assertEqual(blok_derinligi("x >= 5"), 0)
        self.assertEqual(blok_derinligi("değişken x = 5"), 0)
        self.assertEqual(blok_derinligi("k == 3 ise yazdır(k)"), 0)

    def test_05_kisa_devre_dogrulamasi(self):
        """5. Kısa devre (short-circuit): seçilmeyen dallar ve sonraki koşullar asla değerlendirilmez."""
        kod = """
        # Sıfıra bölme seçilmeyen dalda tetiklenmez
        değişken guvenli1 = 0 != 0 ise 1 / 0 yoksa 42
        değişken guvenli2 = 1 == 1 ise 99 yoksa 1 / 0
        yazdır(guvenli1, guvenli2)

        # Yan etkili işlevlerin yalnızca seçilen dalda çağrılması (tek satır)
        değişken iz = []
        işlev kayit(etiket, deger):
            iz.ekle(etiket)
            döndür deger

        değişken s1 = kayit("k1", doğru) ise kayit("d1", "A") yoksa kayit("k2", doğru) ise kayit("d2", "B") yoksa kayit("v", "C")
        yazdır(s1, iz)

        # Çok satırlı şart ifadesinde kısa devre (hem dal değeri hem sonraki koşullar)
        değişken iz2 = []
        işlev kayit2(etiket, deger):
            iz2.ekle(etiket)
            döndür deger

        değişken s2 =
            kayit2("c1", yanlış) ise kayit2("v1", 1)
            kayit2("c2", doğru) ise kayit2("v2", 2)
            kayit2("c3", doğru) ise kayit2("v3", 3)
            yoksa kayit2("v4", 1 / 0)
        yazdır(s2, iz2)
        """
        beklenen = "\n".join([
            "42 99",
            'A ["k1", "d1"]',
            '2 ["c1", "c2", "v2"]',
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_06_geriye_donuk_uyumluluk_ve_cakisma_testleri(self):
        """6. 'boşsa' boş-birleştirme, parantezli birleşim, küme kurucu, seç/göre, eğer, UFCS/son-takılı değil ve boş döndür."""
        kod = """
        # 'boşsa' boş-birleştirme operatörü ('YoksaDugumu')
        değişken ad = boş
        değişken isim = ad boşsa "Misafir"
        yazdır(isim)

        # Parantez içinde 'boşsa' boş-birleştirme + dışta şart ifadesi
        değişken a = 10
        değişken b = 5
        yazdır(a > b ise (ad boşsa "Misafir") yoksa "Diğer")
        yazdır(a < b ise (ad boşsa "Misafir") yoksa (ad boşsa "Yedek"))
        yazdır(a < b ise "İlk" yoksa ad boşsa "İkinci")

        # Küme kurucular (hem matematiksel hem Türkçe SOV)
        değişken sayılar = [1, 2, 3, 4, 5]
        yazdır([x ** 2 her x için 1 .. 6 içinde eğer x.çift_mi()])
        yazdır([sayılar içindeki her x için eğer x > 2 ise x * 10])

        # seç / göre yapısı ('ise' ile)
        değişken hava = "güneşli"
        hava göre:
            "güneşli" ise yazdır("Şapka tak")
            "yağmurlu" ise yazdır("Şemsiye al")
            değilse: yazdır("Normal")

        # Klasik 'eğer ... ise' ve son-takılı 'değil' + UFCS
        değişken sayi = 3
        eğer sayi.çift_mi() değil ise:
            yazdır("tek")
        değilse:
            yazdır("çift")

        # Baştaki 'eğer'siz son-takılı 'değil' + UFCS
        sayi.çift_mi() değil ise yazdır("yine tek")

        # Değersiz boş 'döndür' -> boş (None)
        işlev bos_don(x):
            x < 0 ise döndür
            döndür
        yazdır(bos_don(-1), bos_don(5))
        """
        beklenen = "\n".join([
            "Misafir",
            "Misafir",
            "Yedek",
            "İkinci",
            "[4, 16, 36]",
            "[30, 40, 50]",
            "Şapka tak",
            "tek",
            "yine tek",
            "boş boş",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_07_sozdizimi_hatalari(self):
        """7. Eksik 'yoksa'/'değilse' ve hatalı çok satırlı şart ifadeleri SozdizimHatasi ve tutarlı iletiler üretir."""
        hatali_kodlar = [
            ("değişken a = 5\ndeğişken x = a > 0 ise 1",
             "Değer üreten 'ise' ifadesinde 'yoksa' veya 'değilse' dalı bekleniyordu."),
            ("işlev f(a):\n    döndür a > 0 ise 1",
             "Değer üreten 'ise' ifadesinde 'yoksa' veya 'değilse' dalı bekleniyordu."),
            ('değişken puan = 80\ndeğişken s =\n    puan >= 85 ise "Pekiyi"\n    puan >= 70 ise "İyi"',
             "Çok satırlı şart ifadesinde en az bir 'koşul ise değer' dalı ve sonunda 'yoksa'/'değilse' dalı bulunmalıdır."),
            ('değişken s =\n    yoksa "Kaldı"',
             "Çok satırlı şart ifadesinde en az bir 'koşul ise değer' dalı ve sonunda 'yoksa'/'değilse' dalı bulunmalıdır."),
            ('değişken puan = 80\ndeğişken s =\n    puan >= 85 ise "Pekiyi"\n    yoksa "Kaldı"\n    puan >= 50 ise "Geçti"',
             "Çok satırlı şart ifadesinde 'yoksa'/'değilse' dalından sonra başka dal gelemez."),
            ('değişken puan = 80\ndeğişken s =\n    puan >= 85 "Pekiyi"\n    yoksa "Kaldı"',
             "Çok satırlı şart ifadesinde her koşuldan sonra 'ise' bekleniyordu."),
        ]
        for kod, beklenen_mesaj in hatali_kodlar:
            e_yor, e_cev = self._hata_iki_motor(kod, SozdizimHatasi)
            self.assertEqual(e_yor.mesaj, beklenen_mesaj)
            self.assertEqual(e_cev.mesaj, beklenen_mesaj)


class TestOneri123(unittest.TestCase):
    """Görev 12.3 (PGÖ 0001 Deney 2, Deney 3 Uç B ve Deney 4): Kısa aralık döngüsü, çatı ayrımı ve parçalı/ifade odaklı işlevler."""

    def _calistir_iki_motor(self, kod):
        """Kodu hem yorumlayıcıda hem çeviricide (--hızlı) çalıştırır, çıktıların birebir aynı olduğunu doğrular."""
        from petek.cevirici import cevir_ve_calistir

        cikti_yor = calistir_ve_cikti_al(kod)
        f = io.StringIO()
        with redirect_stdout(f):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=io.StringIO())
        cikti_cev = f.getvalue().strip()
        self.assertEqual(cikti_yor, cikti_cev)
        return cikti_yor

    def _hata_iki_motor(self, kod, hata_sinifi):
        """Kodun hem yorumlayıcıda hem çeviricide aynı hata sınıfını fırlattığını doğrular."""
        from petek.cevirici import cevir_ve_calistir

        with self.assertRaises(hata_sinifi) as ctx_yor:
            calistir_ve_cikti_al(kod)
        with self.assertRaises(hata_sinifi) as ctx_cev:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        return ctx_yor.exception, ctx_cev.exception

    def test_01_deney2_kisa_aralik_dongusu_ve_koruyucular(self):
        """1. Deney 2: İsteğe bağlı 'arası' ile kısa aralık döngüleri, adım/üleştirme ve tek satır koruyucular."""
        kod = """
        değişken a = []
        2 .. 10 ikişer arası her çift için:
            a.ekle(çift)
        yazdır(a)

        değişken b = []
        2 .. 10 ikişer her çift için:
            b.ekle(çift)
        yazdır(b)

        değişken c = []
        1 .. 10 adım 2 her i için:
            c.ekle(i)
        yazdır(c)

        değişken d = []
        2 .. 10 arası ikişer her çift için:
            d.ekle(çift)
        yazdır(d)

        değişken e = []
        2 .. 10 adım 2 arası her çift için:
            e.ekle(çift)
        yazdır(e)

        değişken f = []
        1 .. 10 her k için:
            k == 3 ise devam
            k == 6 ise kır
            f.ekle(k)
        yazdır(f)

        değişken geri = 4
        değişken g = []
        geri > 0 iken:
            g.ekle(geri)
            geri -= 1
        yazdır(g)
        """
        beklenen = "\n".join([
            "[2, 4, 6, 8, 10]",
            "[2, 4, 6, 8, 10]",
            "[1, 3, 5, 7, 9]",
            "[2, 4, 6, 8, 10]",
            "[2, 4, 6, 8, 10]",
            "[1, 2, 4, 5]",
            "[4, 3, 2, 1]",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

        # Hem 'arası' hem 'her' yoksa açıklayıcı SozdizimHatasi
        e_yor, e_cev = self._hata_iki_motor("1 .. 10 için:\n    yazdır(1)", SozdizimHatasi)
        self.assertIn("'arası' veya 'her'", e_yor.mesaj)
        self.assertIn("'arası' veya 'her'", e_cev.mesaj)

    def test_02_deney3_uc_b_cati_ayrimi_saf_vs_yerinde(self):
        """2. Deney 3 (Uç B): Saf/kopya vs dönüşlü çatı/yerinde mutasyon işlevleri, UFCS zincirleme ve adlı argümanlar."""
        kod = """
        # Deney 3 tam akışı
        değişken meyveler = ["Elma", "Armut", "Muz"]
        yazdır(meyveler.uzunluk())
        meyveler.ekle("Karpuz")
        yazdır(meyveler)
        değişken cikan = meyveler.çıkar(sıra: 1)
        yazdır(cikan, meyveler)

        # Saf (değişmez) işlemler özgün diziyi DEĞİŞTİRMEZ
        değişken d = [3, 1, 2, 1, 4]
        değişken yeni_ekli = d.ekli(99)
        değişken yeni_sirali = d.sırala()
        değişken yeni_ters = d.ters()
        değişken yeni_suz = d.süz(x => x >= 2)
        değişken yeni_tekil = d.tekil()
        yazdır("özgün:", d)
        yazdır("saf:", yeni_ekli, yeni_sirali, yeni_ters, yeni_suz, yeni_tekil)

        # Dönüşlü çatı (yerinde mutasyon) aynı nesneyi değiştirir ve döndürür
        değişken ref = d
        değişken donen = d.ekle(99).sıralan().terslen()
        yazdır("mut1:", d, ref, donen)

        # Adlı ve hal ekli argümanlarla sıralan / süzül
        değişken k = [10, 3, 7, 1]
        k.sıralan(ters: doğru)
        yazdır("ters_sirali:", k)

        değişken kelimeler = ["arı", "kovan", "bal", "petek"]
        kelimeler.sıralan(anahtarla: m => m.uzunluk(), ters: doğru)
        yazdır("anahtar_sirali:", kelimeler)

        değişken sayilar = [1, 2, 3, 4, 5, 6]
        değişken sayilar_ref = sayilar
        sayilar.süzül(x => x.çift_mi())
        yazdır("suzul:", sayilar, sayilar_ref)

        değişken sayilar2 = [1, 2, 3, 4, 5]
        sayilar2.süzül(işlevle: x => x > 3)
        yazdır("suzul_adli:", sayilar2)

        değişken tekrarli = [3, 1, 3, 2, 1, 4]
        değişken tek_ref = tekrarli
        tekrarli.tekilleş()
        yazdır("tekilles:", tekrarli, tek_ref)

        # ASCII ikizleri ve temizlen (dizi + sözlük)
        değişken asc = [4, 2, 2, 1]
        asc.tekilles().siralan().suzul(x => x >= 2)
        yazdır("ascii:", asc)

        değişken temiz_dizi = [1, 2, 3]
        değişken temiz_dizi_ref = temiz_dizi
        değişken temiz_don = temiz_dizi.temizlen()
        yazdır("temiz_dizi:", temiz_dizi, temiz_dizi_ref, temiz_don)

        değişken s = {"a": 1, "b": 2}
        değişken s_ref = s
        değişken s_don = s.temizlen()
        yazdır("temiz_sozluk:", s, s_ref, s_don)
        """
        beklenen = "\n".join([
            "3",
            '["Elma", "Armut", "Muz", "Karpuz"]',
            'Armut ["Elma", "Muz", "Karpuz"]',
            "özgün: [3, 1, 2, 1, 4]",
            "saf: [3, 1, 2, 1, 4, 99] [1, 1, 2, 3, 4] [4, 1, 2, 1, 3] [3, 2, 4] [3, 1, 2, 4]",
            "mut1: [99, 4, 3, 2, 1, 1] [99, 4, 3, 2, 1, 1] [99, 4, 3, 2, 1, 1]",
            "ters_sirali: [10, 7, 3, 1]",
            'anahtar_sirali: ["kovan", "petek", "arı", "bal"]',
            "suzul: [2, 4, 6] [2, 4, 6]",
            "suzul_adli: [4, 5]",
            "tekilles: [3, 1, 2, 4] [3, 1, 2, 4]",
            "ascii: [2, 4]",
            "temiz_dizi: [] [] []",
            "temiz_sozluk: {} {} {}",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_03_deney3_hatali_turler(self):
        """3. Yeni koleksiyon işlevlerine hatalı türler verildiğinde CalismaZamaniHatasi ve doğru hata iletisi üretilir."""
        hatali_kodlar = [
            ('ekli("metin", "a")', 'İlk argüman dizi olmalı, ancak metin verildi.'),
            ('ekle("metin", "a")', 'İlk argüman dizi olmalı, ancak metin verildi.'),
            ('sıralan("abc")', "'sıralan' işlevi yalnızca dizi üzerinde çalışır, metin verildi."),
            ('terslen("abc")', "'terslen' işlevi yalnızca dizi üzerinde çalışır, metin verildi."),
            ('süzül("abc", x => x == "a")', "'süzül' işlevi yalnızca dizi üzerinde çalışır, metin verildi."),
            ('tekilleş("abc")', "'tekilleş' işlevi yalnızca dizi üzerinde çalışır, metin verildi."),
            ('temizlen(5)', "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, sayı verildi."),
            ('temizlen("abc")', "'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, metin verildi."),
        ]
        for kod, beklenen_mesaj in hatali_kodlar:
            e_yor, e_cev = self._hata_iki_motor(kod, CalismaZamaniHatasi)
            self.assertEqual(e_yor.mesaj, beklenen_mesaj)
            self.assertEqual(e_cev.mesaj, beklenen_mesaj)


    def test_04_deney4_parcali_ve_ifade_odakli_islevler(self):
        """4. Deney 4: Parçalı işlev gövdeleri, ifade gövdeli işlevler ('='), çok satırlı ifade işlevleri ve kalıp metotları."""
        kod = """
        # Parçalı işlev gövdesi: mutlak_fark
        işlev mutlak_fark(a, b):
            a > b ise a - b
            yoksa     b - a

        # Özyinelemeli parçalı işlev: faktöriyel
        işlev faktöriyel(n):
            n <= 1 ise 1
            yoksa      n * faktöriyel(n - 1)

        # 4 dallı parçalı işlev: harf_notu
        işlev harf_notu(puan):
            puan >= 85 ise "Pekiyi"
            puan >= 70 ise "İyi"
            puan >= 55 ise "Orta"
            yoksa          "Kaldı"

        # Yan-etkili yazdır dalları (ekrana yazar ve boş döner)
        işlev durum_yaz(x):
            x > 0 ise yazdır("pozitif")
            x < 0 ise yazdır("negatif")
            yoksa     yazdır("sıfır")

        # İfade gövdeli işlevler (=)
        işlev kare(x) = x ** 2
        işlev mutlak(a, b) = a > b ise a - b yoksa b - a
        işlev notla(p) =
            p >= 85 ise "A"
            yoksa "B"

        # Kalıp içinde hem ifade gövdeli hem parçalı metot
        kalıp Dikdörtgen:
            en = 0
            boy = 0
            işlev alan() = bu.en * bu.boy
            işlev sekil():
                bu.en == bu.boy ise "Kare"
                yoksa               "Dikdörtgen"

        yazdır(mutlak_fark(10, 3), mutlak_fark(3, 10))
        yazdır(faktöriyel(0), faktöriyel(5))
        yazdır(harf_notu(90), harf_notu(75), harf_notu(60), harf_notu(40))

        değişken r1 = durum_yaz(5)
        değişken r2 = durum_yaz(-2)
        değişken r3 = durum_yaz(0)
        yazdır(r1, r2, r3)

        yazdır(kare(6), mutlak(4, 11), notla(90), notla(70))

        değişken d1 = Dikdörtgen(4, 5)
        değişken d2 = Dikdörtgen(4, 4)
        yazdır(d1.alan(), d1.sekil(), d2.alan(), d2.sekil())
        """
        beklenen = "\n".join([
            "7 7",
            "1 120",
            "Pekiyi İyi Orta Kaldı",
            "pozitif",
            "negatif",
            "sıfır",
            "boş boş boş",
            "36 7 A B",
            "20 Dikdörtgen 16 Kare",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_05_deney4_geriye_donuk_uyumluluk(self):
        """5. Geriye dönük uyumluluk: atamalı/döndürlü tek satır dallar ve döndürsüz normal işlevler bozulmadan çalışır."""
        kod = """
        değişken kutu = {"a": 0}
        işlev g(x):
            x > 0 ise kutu["a"] = 1
            yoksa kutu["a"] = 2

        işlev g_yerel(x, a):
            x > 0 ise a = 1
            yoksa a = 2

        işlev h(x):
            x > 0 ise döndür 1
            yoksa döndür 2

        işlev bloklu(x):
            x > 0 ise:
                kutu["a"] = 10
            yoksa:
                kutu["a"] = 20

        işlev normal_islev(x):
            değişken y = x + 1
            yazdır("normal:", y)

        işlev tek_dal(x):
            x > 0 ise yazdır("buyuk")

        değişken g_don = g(5)
        yazdır(kutu["a"], g_don, g_yerel(5, 0))
        g(-1)
        yazdır(kutu["a"])
        yazdır(h(5), h(-1))
        bloklu(3)
        yazdır(kutu["a"])
        bloklu(0)
        yazdır(kutu["a"])
        değişken n_don = normal_islev(4)
        yazdır(n_don)
        tek_dal(2)
        tek_dal(-2)
        """
        beklenen = "\n".join([
            "1 boş boş",
            "2",
            "1 2",
            "10",
            "20",
            "normal: 5",
            "boş",
            "buyuk",
        ])
        self.assertEqual(self._calistir_iki_motor(kod), beklenen)

    def test_07_bos_aralik_uyarisi_yorumlayici_ve_cevirici(self):
        """7. Sabit başlangıç > bitiş aralıklarında ('5 .. 1') iki motor da boş liste döner ve uyarı verir."""
        from petek.cevirici import cevir_ve_calistir
        from petek.yorumlayici import Yorumlayici
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici

        def _calistir_uyariyla_yor(kod):
            u = io.StringIO()
            coz = SozcukCozumleyici(kod, dosya_adi="<test>")
            ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
            y = Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod, uyari_akisi=u)
            f = io.StringIO()
            with redirect_stdout(f):
                y.yorumla(ast)
            return f.getvalue().strip(), u.getvalue().strip()

        def _calistir_uyariyla_cev(kod):
            u = io.StringIO()
            f = io.StringIO()
            with redirect_stdout(f):
                cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=u)
            return f.getvalue().strip(), u.getvalue().strip()

        # a) 5 .. 1 sabit boş aralık: uyarı basılmalı, çıktı []
        kod1 = "yazdır(5 .. 1)"
        out_y1, war_y1 = _calistir_uyariyla_yor(kod1)
        out_c1, war_c1 = _calistir_uyariyla_cev(kod1)
        self.assertEqual(out_y1, "[]")
        self.assertEqual(out_c1, "[]")
        self.assertIn("5 .. 1 boş bir aralıktır", war_y1)
        self.assertIn("5 .. 1 boş bir aralıktır", war_c1)

        # b) 5 .. 1 ikişer: pozitif adımda da uyarı basılmalı
        kod2 = "yazdır(5 .. 1 ikişer)"
        out_y2, war_y2 = _calistir_uyariyla_yor(kod2)
        out_c2, war_c2 = _calistir_uyariyla_cev(kod2)
        self.assertEqual(out_y2, "[]")
        self.assertEqual(out_c2, "[]")
        self.assertIn("5 .. 1 boş bir aralıktır", war_y2)
        self.assertIn("5 .. 1 boş bir aralıktır", war_c2)

        # c) Açık negatif adım: 5 .. 1 adım -1 -> uyarı YOK, çıktı [5, 4, 3, 2, 1]
        kod3 = "yazdır(5 .. 1 adım -1)"
        out_y3, war_y3 = _calistir_uyariyla_yor(kod3)
        out_c3, war_c3 = _calistir_uyariyla_cev(kod3)
        self.assertEqual(out_y3, "[5, 4, 3, 2, 1]")
        self.assertEqual(out_c3, "[5, 4, 3, 2, 1]")
        self.assertEqual(war_y3, "")
        self.assertEqual(war_c3, "")

        # d) Değişken uç: 5 .. n -> uç değişken olduğunda uyarı YOK
        kod4 = "değişken n = 1\nyazdır(5 .. n)"
        out_y4, war_y4 = _calistir_uyariyla_yor(kod4)
        out_c4, war_c4 = _calistir_uyariyla_cev(kod4)
        self.assertEqual(out_y4, "[]")
        self.assertEqual(out_c4, "[]")
        self.assertEqual(war_y4, "")
        self.assertEqual(war_c4, "")

    def test_08_hata_bicimlendirme_sutun_sifir_gorunmemeli(self):
        """8. Sütun 0 veya None olduğunda 'Sütun 0' hata başlığında yer almamalıdır."""
        from petek.hata import CalismaZamaniHatasi
        h0 = CalismaZamaniHatasi("örnek hata", satir=4, sutun=0)
        self.assertNotIn("Sütun 0", h0.bicimlendir())
        self.assertIn("Satır 4", h0.bicimlendir())

        h_none = CalismaZamaniHatasi("örnek hata", satir=4, sutun=None)
        self.assertNotIn("Sütun", h_none.bicimlendir())
        self.assertIn("Satır 4", h_none.bicimlendir())

        h_pos = CalismaZamaniHatasi("örnek hata", satir=4, sutun=7)
        self.assertIn("Satır 4, Sütun 7", h_pos.bicimlendir())


class TestOneriler9(unittest.TestCase):
    """Kullanıcı Kararları 9.1, 9.2 ve 9.3 Geçiş ve Uyarı Testleri."""

    def _calistir_iki_motor_uyariyla(self, kod):
        from petek.yorumlayici import Yorumlayici
        from petek.cevirici import cevir_ve_calistir
        from petek.belirtec import SozcukCozumleyici
        from petek.ayristirici import SozdizimCozumleyici

        # Yorumlayıcı
        coz = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
        u_yor = io.StringIO()
        f_yor = io.StringIO()
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod, uyari_akisi=u_yor)
        with redirect_stdout(f_yor):
            y.yorumla(ast)
        out_yor = f_yor.getvalue().strip()
        war_yor = u_yor.getvalue()

        # Çevirici
        u_cev = io.StringIO()
        f_cev = io.StringIO()
        with redirect_stdout(f_cev):
            cevir_ve_calistir(kod, dosya_adi="<test>", uyari_akisi=u_cev)
        out_cev = f_cev.getvalue().strip()
        war_cev = u_cev.getvalue()

        self.assertEqual(out_yor, out_cev)
        return out_yor, war_yor, war_cev

    def _hata_iki_motor(self, kod, hata_turu):
        from petek.cevirici import cevir_ve_calistir
        with self.assertRaises(hata_turu) as c_yor:
            calistir_ve_cikti_al(kod)
        with self.assertRaises(hata_turu) as c_cev:
            cevir_ve_calistir(kod, dosya_adi="<test>")
        return c_yor.exception, c_cev.exception

    def test_01_sozluk_nokta_okuma_hatasi(self):
        """9.1 a (0.7.0): Sözlükte nokta okuma kaldırıldı; değişken adıyla s["k"] öneren hata verir."""
        from petek.hata import CalismaZamaniHatasi
        for kod, beklenen in [
            ('değişken s = {"a": 42}\nyazdır(s.a)', 'Sözlükte nokta erişimi desteklenmiyor; s["a"] yaz.'),
            ('değişken ogrenci = {"ad": "Ali", "yas": 15}\nyazdır(ogrenci.yas)', 'Sözlükte nokta erişimi desteklenmiyor; ogrenci["yas"] yaz.'),
        ]:
            e_yor, e_cev = self._hata_iki_motor(kod, CalismaZamaniHatasi)
            self.assertEqual(e_yor.mesaj, beklenen)
            self.assertEqual(e_cev.mesaj, beklenen)
            self.assertIn("kalıp alanları", e_yor.ipucu)
            self.assertIn("kalıp alanları", e_cev.ipucu)

    def test_02_sozluk_nokta_atama_ve_bilesik_atama_hatasi(self):
        """9.1 b (0.7.0): Sözlükte nokta atama ve bileşik atama hata verir."""
        from petek.hata import CalismaZamaniHatasi
        for kod in [
            'değişken s = {"x": 10}\ns.x = 20',
            'değişken s = {"x": 10}\ns.x += 5',
        ]:
            e_yor, e_cev = self._hata_iki_motor(kod, CalismaZamaniHatasi)
            self.assertEqual(e_yor.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["x"] yaz.')
            self.assertEqual(e_cev.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["x"] yaz.')

    def test_03_sozluk_nokta_cagri_ufcs_onceligi(self):
        """9.1 c: Çağrıda UFCS çalışır; s.uzunluk() sözlükteki 'uzunluk' anahtarını değil yerleşik işlevi çağırır."""
        kod = """
        değişken s = {"a": 1, "uzunluk": 99}
        yazdır(s.uzunluk())
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "2")
        self.assertNotIn("Sözlükte nokta erişimi", w_yor)
        self.assertNotIn("Sözlükte nokta erişimi", w_cev)

    def test_04_sozluk_nokta_cagri_cagrilabilir_anahtar_hatasi(self):
        """9.1 c (0.7.0): Sözlükte UFCS dışı nokta çağrısı hata verir; s["selam"]() çalışır."""
        from petek.hata import CalismaZamaniHatasi
        kod_hata = """
        işlev selam_uret():
            döndür "merhaba"
        değişken s = {"selam": selam_uret}
        yazdır(s.selam())
        """
        e_yor, e_cev = self._hata_iki_motor(kod_hata, CalismaZamaniHatasi)
        self.assertEqual(e_yor.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["selam"](...) yaz.')
        self.assertEqual(e_cev.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["selam"](...) yaz.')
        self.assertIn("UFCS", e_yor.ipucu)
        self.assertIn("UFCS", e_cev.ipucu)

        kod_dogru = """
        işlev selam_uret():
            döndür "merhaba"
        değişken s = {"selam": selam_uret}
        yazdır(s["selam"]())
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod_dogru)
        self.assertEqual(out, "merhaba")
        self.assertEqual(w_yor, "")
        self.assertEqual(w_cev, "")

    def test_05_sozluk_nokta_cagri_olmayan_anahtar_hata(self):
        """9.1 c (0.7.0): Görünür UFCS yoksa sözlükte nokta çağrısı desteklenmiyor hatası verir."""
        from petek.hata import CalismaZamaniHatasi
        kod = 'değişken s = {"a": 1}\ns.olmayan()'
        e_yor, e_cev = self._hata_iki_motor(kod, CalismaZamaniHatasi)
        self.assertEqual(e_yor.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["olmayan"](...) yaz.')
        self.assertEqual(e_cev.mesaj, 'Sözlükte nokta erişimi desteklenmiyor; s["olmayan"](...) yaz.')

    def test_06_kalip_ve_modul_nokta_erisiminde_uyari_verilmez(self):
        """9.1: Kalıp örnekleri ve 'kullan ... olarak' modülleri nokta erişiminden ETKİLENMEZ."""
        kod = """
        kalıp Kutu:
            değişken deger = 10
            işlev oku():
                döndür bu.deger
        değişken k = Kutu()
        yazdır(k.deger)
        k.deger = 20
        yazdır(k.oku())
        kullan "cizim" olarak cz
        cz.çizim_temizle()
        cz.ileri(10)
        yazdır(cz.konum()[1])
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "10\n20\n10")
        self.assertNotIn("Sözlükte nokta erişimi", w_yor)
        self.assertNotIn("Sözlükte nokta erişimi", w_cev)

    def test_07_bossa_temel_ve_kisa_devre(self):
        """9.2: 'boşsa' ikili işleci null-coalescing yapar ve kısa devre çalışır."""
        kod = """
        değişken a = boş
        değişken b = "Petek"
        yazdır(a boşsa "Misafir")
        yazdır(b boşsa "Misafir")
        yazdır(0 boşsa 99, yanlış boşsa doğru, [] boşsa [1])
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "Misafir\nPetek\n0 yanlış []")
        self.assertNotIn("kullanılıyor", w_yor)
        self.assertNotIn("kullanılıyor", w_cev)

    def test_08_inceleme_b4_bossa_ile_dogru_calisir(self):
        """9.2 (B4): 'doğru ise v boşsa "B" yoksa "C"' ifadesi parantezsiz "B" döner."""
        kod = """
        değişken v = boş
        değişken x = doğru ise v boşsa "B" yoksa "C"
        yazdır(x)
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "B")

    def test_09_yoksa_bos_birlestirme_hatasi(self):
        """9.2 (0.7.0): yoksa'nın boş-birleştirme olarak kullanımı sözdizim hatası verir ve 'boşsa' önerir."""
        kod = """
        değişken ad = boş
        yazdır(ad yoksa "Misafir")
        """
        e_yor, e_cev = self._hata_iki_motor(kod, SozdizimHatasi)
        self.assertEqual(e_yor.mesaj, "Boş-birleştirme için 'yoksa' kaldırıldı; bunun yerine 'boşsa' yaz.")
        self.assertEqual(e_cev.mesaj, e_yor.mesaj)
        self.assertIn('ad boşsa "Misafir"', e_yor.ipucu)
        self.assertIn('ad boşsa "Misafir"', e_cev.ipucu)

    def test_10_yoksa_degilse_rolunde_uyari_vermez(self):
        """9.2: yoksa'nın 'değilse' ve 'değilse-eğer' rolleri değişmez ve uyarı verilmez."""
        kod = """
        değişken x = 10
        eğer x > 20 ise:
            yazdır("büyük")
        yoksa:
            yazdır("küçük")
        değişken y = x > 20 ise "A" yoksa "B"
        yazdır(y)
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "küçük\nB")
        self.assertEqual(w_yor, "")
        self.assertEqual(w_cev, "")

    def test_11_eklen_kaldirildi_hatasi(self):
        """9.3 (0.7.0): 'eklen' kaldırıldı; doğrudan ve UFCS çağrısında açıklayıcı hata verir."""
        from petek.hata import CalismaZamaniHatasi
        for kod in [
            "değişken l = [1, 2]\neklen(l, 3)",
            "değişken l = [1, 2]\nl.eklen(4)",
        ]:
            e_yor, e_cev = self._hata_iki_motor(kod, CalismaZamaniHatasi)
            self.assertEqual(e_yor.mesaj, "'eklen' işlevi 0.7.0 sürümünde kaldırıldı.")
            self.assertEqual(e_cev.mesaj, e_yor.mesaj)
            self.assertIn("ekle(l, x)", e_yor.ipucu)
            self.assertIn("ekli(l, x)", e_yor.ipucu)
            self.assertEqual(e_cev.ipucu, e_yor.ipucu)

    def test_12_ekle_ve_ekli_uyarisiz_calisir(self):
        """9.3: 'ekle' (yerinde) ve 'ekli' (saf) uyarısız çalışır."""
        kod = """
        değişken l = [1, 2]
        ekle(l, 3)
        l.ekle(4)
        değişken k = l.ekli(5)
        yazdır(l)
        yazdır(k)
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "[1, 2, 3, 4]\n[1, 2, 3, 4, 5]")
        self.assertEqual(w_yor, "")
        self.assertEqual(w_cev, "")

    def test_13_modern_sozluk_bossa_ve_ekle_uyarisiz(self):
        """0.7.0 önerilen biçimleri (s["k"], boşsa, ekle) döngüde sıfır uyarıyla çalışır."""
        kod = """
        değişken s = {"sayac": 0}
        değişken bos_deger = boş
        değişken liste = []
        1 .. 10 her i için:
            s["sayac"] += 1
            değişken v = bos_deger boşsa "Varsayılan"
            liste.ekle(i)
        yazdır(s["sayac"], uzunluk(liste))
        """
        out, w_yor, w_cev = self._calistir_iki_motor_uyariyla(kod)
        self.assertEqual(out, "10 10")
        self.assertEqual(w_yor, "")
        self.assertEqual(w_cev, "")


class TestAsamaATurBildirimleri(unittest.TestCase):
    """Aşama A: Tür bildirimleri ve ayrıştırıcı testleri."""

    def test_01_degisken_ve_sabit_tur_bildirimleri(self):
        kod = """
        değişken a: tam32 = 10
        sabit B: metin = "Petek"
        değişken c: tam32
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al()).ayristir()
        self.assertEqual(len(ast.deyimler), 3)

        d1 = ast.deyimler[0]
        self.assertEqual(d1.ad, "a")
        self.assertIsNotNone(d1.tur)
        self.assertEqual(d1.tur.metin(), "tam32")

        d2 = ast.deyimler[1]
        self.assertEqual(d2.ad, "B")
        self.assertTrue(d2.sabit)
        self.assertEqual(d2.tur.metin(), "metin")

        d3 = ast.deyimler[2]
        self.assertEqual(d3.ad, "c")
        self.assertIsNone(d3.deger)
        self.assertEqual(d3.tur.metin(), "tam32")

    def test_02_islev_parametre_ve_varsayilan_tur_bildirimi(self):
        kod = """
        işlev f(a: tam32, b: metin = "x")
            döndür a
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al()).ayristir()
        fn = ast.deyimler[0]
        self.assertEqual(fn.parametreler, ["a", "b"])
        self.assertEqual(fn.parametre_turleri["a"].metin(), "tam32")
        self.assertEqual(fn.parametre_turleri["b"].metin(), "metin")
        self.assertIn("b", fn.varsayilanlar)

    def test_03_islev_donus_turu_bicimleri(self):
        # 1. 'tam32 döndürür:' biçimi
        kod1 = """
        işlev topla(a: tam32, b: tam32) tam32 döndürür:
            döndür a + b
        """
        cozumleyici1 = SozcukCozumleyici(kod1, dosya_adi="<test>")
        ast1 = SozdizimCozumleyici(cozumleyici1.belirtecleri_al()).ayristir()
        fn1 = ast1.deyimler[0]
        self.assertEqual(fn1.donus_turu.metin(), "tam32")

        # 2. İfade gövdeli biçim: 'tam32 döndürür = x ** 2'
        kod2 = """
        işlev kare(x: tam32) tam32 döndürür = x ** 2
        """
        cozumleyici2 = SozcukCozumleyici(kod2, dosya_adi="<test>")
        ast2 = SozdizimCozumleyici(cozumleyici2.belirtecleri_al()).ayristir()
        fn2 = ast2.deyimler[0]
        self.assertEqual(fn2.donus_turu.metin(), "tam32")

        # 3. İki noktasız son ile biten biçim
        kod3 = """
        işlev carp(a: tam32, b: tam32) tam32 döndürür
            döndür a * b
        """
        cozumleyici3 = SozcukCozumleyici(kod3, dosya_adi="<test>")
        ast3 = SozdizimCozumleyici(cozumleyici3.belirtecleri_al()).ayristir()
        fn3 = ast3.deyimler[0]
        self.assertEqual(fn3.donus_turu.metin(), "tam32")

    def test_04_ok_ile_donus_turu_acik_hata(self):
        kod = """
        işlev topla(a: tam32) -> tam32:
            döndür a
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        with self.assertRaises(SozdizimHatasi) as ctx:
            SozdizimCozumleyici(cozumleyici.belirtecleri_al()).ayristir()
        self.assertIn("dönüş türü '->' ile belirtilmez", str(ctx.exception))

    def test_05_kalip_alani_tur_bildirimi(self):
        kod = """
        kalıp Nokta:
            x: tam32 = 0
            y: tam32 = 0
            z: tam32
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al()).ayristir()
        k = ast.deyimler[0]
        self.assertEqual(k.ad, "Nokta")
        self.assertEqual(len(k.alanlar), 3)
        self.assertEqual(k.alanlar[0].ad, "x")
        self.assertEqual(k.alanlar[0].tur.metin(), "tam32")
        self.assertEqual(k.alanlar[2].ad, "z")
        self.assertEqual(k.alanlar[2].tur.metin(), "tam32")
        self.assertIsNone(k.alanlar[2].deger)

    def test_06_tur_ifadeleri_ayristirma(self):
        kod = """
        değişken b: belki tam32
        değişken t: 8 bayt
        değişken d: tam32 dizisi
        değişken k: kesit bayt
        değişken j1: dizi[tam32]
        değişken j2: sözlük[metin, tam32]
        değişken j3: dizi[dizi[gerçek64]]
        değişken j4: Kutu[tam32]
        """
        cozumleyici = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(cozumleyici.belirtecleri_al()).ayristir()
        self.assertEqual(len(ast.deyimler), 8)
        self.assertEqual(ast.deyimler[0].tur.metin(), "belki tam32")
        self.assertEqual(ast.deyimler[1].tur.metin(), "8 bayt")
        self.assertEqual(ast.deyimler[2].tur.metin(), "tam32 dizisi")
        self.assertEqual(ast.deyimler[3].tur.metin(), "kesit bayt")
        self.assertEqual(ast.deyimler[4].tur.metin(), "dizi[tam32]")
        self.assertEqual(ast.deyimler[5].tur.metin(), "sözlük[metin, tam32]")
        self.assertEqual(ast.deyimler[6].tur.metin(), "dizi[dizi[gerçek64]]")
        self.assertEqual(ast.deyimler[7].tur.metin(), "Kutu[tam32]")


class TestOrtakAdCozme(unittest.TestCase):
    """calisma.py ve denetle.py tarafından ortak kullanılan arguman_adini_coz testleri."""

    def test_birebir_eslesme(self):
        from petek.calisma import arguman_adini_coz
        params = ["başlangıç", "bitiş", "adım"]
        ad, ipucu = arguman_adini_coz("başlangıç", params)
        self.assertEqual(ad, "başlangıç")
        self.assertIsNone(ipucu)

    def test_ascii_katlama(self):
        from petek.calisma import arguman_adini_coz
        params = ["başlangıç", "bitiş", "adım"]
        ad, ipucu = arguman_adini_coz("baslangic", params)
        self.assertEqual(ad, "başlangıç")
        ad2, ipucu2 = arguman_adini_coz("adim", params)
        self.assertEqual(ad2, "adım")

    def test_hal_ekleri(self):
        from petek.calisma import arguman_adini_coz
        params = ["başlangıç", "bitiş", "adım"]
        # -den hali
        ad, _ = arguman_adini_coz("başlangıçtan", params)
        self.assertEqual(ad, "başlangıç")
        # -e hali
        ad2, _ = arguman_adini_coz("bitişe", params)
        self.assertEqual(ad2, "bitiş")
        # -le vasıta hali
        ad3, _ = arguman_adini_coz("adımla", params)
        self.assertEqual(ad3, "adım")

        # dizi / eleman
        params2 = ["dizi", "eleman"]
        ad4, _ = arguman_adini_coz("elemanı", params2)
        self.assertEqual(ad4, "eleman")
        ad5, _ = arguman_adini_coz("diziden", params2)
        self.assertEqual(ad5, "dizi")

    def test_bilinmeyen_ad_ve_ipucu(self):
        from petek.calisma import arguman_adini_coz
        params = ["başlangıç", "bitiş", "adım"]
        ad, ipucu = arguman_adini_coz("baslangictan_yanlis", params)
        self.assertIsNone(ad)
        self.assertIsNotNone(ipucu)

        # Benzerlik önerisi
        ad2, ipucu2 = arguman_adini_coz("baslangc", params)
        self.assertIsNone(ad2)
        self.assertIn("başlangıç", ipucu2)

    def test_calisma_zamani_ve_denetleyici_uyumu(self):
        from petek.calisma import parametreleri_bagla
        from petek.denetle import denetle_kaynak

        # 1. Çalışma zamanı bağlama
        baglanan = parametreleri_bagla(
            islev_adi="aralık",
            parametreler=["başlangıç", "bitiş", "adım"],
            varsayilanlar={"adım": 1},
            adli_argumanlar=[("başlangıçtan", 1), ("bitişe", 5)]
        )
        self.assertEqual(baglanan["başlangıç"], 1)
        self.assertEqual(baglanan["bitiş"], 5)
        self.assertEqual(baglanan["adım"], 1)

        # 2. Denetleyicinin aynı kodu kabul etmesi
        kod = "yazdır(aralık(başlangıçtan: 1, bitişe: 5))"
        hatalar, _ = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0, "Denetleyici çalışma zamanının kabul ettiği adları kabul etmeli")

    def test_dizi_dongusu_icinde_ve_kume_kurucu(self):
        """'X içinde her k için' döngü ve küme kurucu biçimleri testi."""
        from petek.cevirici import cevir_ve_calistir

        def _calistir_iki_motor(kod):
            out_yor = calistir_ve_cikti_al(kod).strip()
            f = io.StringIO()
            with redirect_stdout(f):
                cevir_ve_calistir(kod, dosya_adi="<test>")
            out_cev = f.getvalue().strip()
            self.assertEqual(out_yor, out_cev, f"Yorumlayıcı ve çevirici çıktıları uyuşmuyor: {out_yor!r} != {out_cev!r}")
            return out_yor

        # 1. Bozuk biçimler (deyim ve küme kurucu, tek ve iki döngü değişkeni, Türkçe ve ASCII)
        # 1.1 Tek değişkenli Türkçe 'içinde her ... için'
        kod1 = """
        değişken d = [1, 2]
        d içinde her k için:
            yazdır(k)
        """
        self.assertEqual(_calistir_iki_motor(kod1), "1\n2")

        # 1.2 Tek değişkenli ASCII 'icinde her ... icin'
        kod2 = """
        değişken d = [1, 2]
        d icinde her k icin:
            yazdır(k)
        """
        self.assertEqual(_calistir_iki_motor(kod2), "1\n2")

        # 1.3 İki değişkenli Türkçe 'içinde her i, k için'
        kod3 = """
        değişken d = ["elma", "armut"]
        d içinde her i, k için:
            yazdır(i, k)
        """
        self.assertEqual(_calistir_iki_motor(kod3), "0 elma\n1 armut")

        # 1.4 İki değişkenli ASCII 'icinde her i, k icin'
        kod4 = """
        değişken d = ["elma", "armut"]
        d icinde her i, k icin:
            yazdır(i, k)
        """
        self.assertEqual(_calistir_iki_motor(kod4), "0 elma\n1 armut")

        # 1.5 Küme kurucu: [d içinde her x için x * 2]
        kod5 = """
        değişken d = [1, 2]
        yazdır([d içinde her x için x * 2])
        """
        self.assertEqual(_calistir_iki_motor(kod5), "[2, 4]")

        # 1.6 Küme kurucu ASCII: [d icinde her x icin x * 2]
        kod6 = """
        değişken d = [1, 2]
        yazdır([d icinde her x icin x * 2])
        """
        self.assertEqual(_calistir_iki_motor(kod6), "[2, 4]")

        # 1.7 Küme kurucu koşullu: ön koşul ve son koşul
        kod7 = """
        değişken d = [1, 2, 3]
        yazdır([d içinde her x için eğer x > 1 ise x * 10])
        yazdır([d içinde her x için x * 10 eğer x < 3])
        """
        self.assertEqual(_calistir_iki_motor(kod7), "[20, 30]\n[10, 20]")

        # 2. Sonlandırma çeşitleri ("yap", ":", "yap:", yalın)
        kod8 = """
        değişken d = [10, 20]
        d içinde her k için yap
            yazdır(k)
        d içinde her k için:
            yazdır(k)
        d içinde her k için yap:
            yazdır(k)
        d içinde her k için
            yazdır(k)
        """
        self.assertEqual(_calistir_iki_motor(kod8), "10\n20\n10\n20\n10\n20\n10\n20")

        # 3. Gerileme koruması (daha önce çalışan biçimlerin bozulmadığının doğrulanması)
        kod9 = """
        değişken d = [1, 2]
        d içinden her k için:
            yazdır(k)
        her k içinde d:
            yazdır(k)
        her k içinden d:
            yazdır(k)
        yazdır([x * 2 her x için d içinde])
        yazdır([d içindeki her x için x * 2])
        yazdır([d içinden her x için x * 2])
        yazdır([d içindeki her x için eğer x > 1 ise x * 2])
        """
        self.assertEqual(_calistir_iki_motor(kod9), "1\n2\n1\n2\n1\n2\n[2, 4]\n[2, 4]\n[2, 4]\n[4]")

        # 4. Üyelik işleci ayrıştırma testleri
        kod10 = """
        değişken d = [1, 2]
        yazdır(1 d içinde)
        yazdır(3 d içinde)
        eğer 1 d içinde ise
            yazdır("1 var")
        değişken çiçekler = ["Gül", "Lale"]
        eğer "Papatya" çiçekler içinde değilse
            yazdır("Papatya yok")
        yazdır(1 içinde [1, 2])
        yazdır(3 içinde [1, 2])
        """
        self.assertEqual(_calistir_iki_motor(kod10), "doğru\nyanlış\n1 var\nPapatya yok\ndoğru\nyanlış")


class TestDenetimS1S17Regresyon(unittest.TestCase):
    """Denetim bulguları (S2, S6, S9, S13, S16, S17) regresyon testleri."""

    def test_s2_sabit_ayni_kapsamda_yeniden_tanimlanamaz(self):
        for kod in ("sabit x = 1\nsabit x = 2\n", "sabit x = 1\ndeğişken x = 2\n"):
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            self.assertIn("bir sabittir", ctx.exception.mesaj)

    def test_s6_sozluk_dongude_boyut_degisimi(self):
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al('s = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n')
        self.assertIn("sözlük boyutu değiştirilemez", ctx.exception.mesaj)
        self.assertEqual(
            calistir_ve_cikti_al('s = {"a": 1, "b": 2}\nher k, v içinde s:\n    s["c"] = 3\n    kır\nyazdır(uzunluk(s))\n').strip(),
            "3"
        )

    def test_s9_sifir_negatif_kuvvet_turkce_hata(self):
        for kod in ("yazdır(0 ** -1)\n", "yazdır(0.0 ** -1.0)\n"):
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            self.assertIn("Sıfırın negatif kuvveti", ctx.exception.mesaj)

    def test_s13_sirala_uc_arguman_bool_anahtar_hatasi(self):
        self.assertEqual(calistir_ve_cikti_al("yazdır(sırala([1, 3, 2], doğru))\n").strip(), "[3, 2, 1]")
        with self.assertRaises(CalismaZamaniHatasi):
            calistir_ve_cikti_al("yazdır(sırala([1, 3, 2], doğru, yanlış))\n")

    def test_s16_lsp_kalip_alani_ornek_tamamlama_ve_ust_duzey_atama(self):
        from petek.lsp import PetekDilSunucusu
        sunucu = PetekDilSunucusu()
        uri = "file:///s16.bal"
        kod_gecerli = (
            'sehir = "Ankara"\n'
            'kalıp Kovan:\n'
            '    ad = "Yayla"\n'
            '    işlev rapor():\n'
            '        döndür bu.ad\n'
            'k = Kovan()\n'
        )
        sunucu.belgeler[uri] = kod_gecerli
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)

        semboller = sunucu.textDocument_documentSymbol({"textDocument": {"uri": uri}})
        adlar = {s["name"]: [c["name"] for c in s.get("children", [])] for s in semboller}
        self.assertIn("sehir", adlar)
        self.assertIn("k", adlar)
        self.assertIn("ad", adlar["Kovan"])
        self.assertIn("rapor", adlar["Kovan"])

        hover = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 0, "character": 2}})
        self.assertIsNotNone(hover)
        self.assertIn("sehir", hover["contents"]["value"])

        # Örnek üzerinden nokta tamamlama (k.)
        sunucu.belgeler[uri] = kod_gecerli + "k.\n"
        tamam = sunucu.textDocument_completion({"textDocument": {"uri": uri}, "position": {"line": 6, "character": 2}})
        etiketler = {it["label"] for it in tamam["items"]}
        self.assertIn("ad", etiketler)
        self.assertIn("rapor", etiketler)

    def test_s17_gitignore_ve_pyproject_uyumu(self):
        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(kok, ".gitignore"), encoding="utf-8") as f:
            self.assertIn(".obsidian/", f.read())
        with open(os.path.join(kok, "pyproject.toml"), encoding="utf-8") as f:
            toml = f.read()
        self.assertIn('requires-python = ">=3.10"', toml)
        self.assertIn("Programming Language :: Python :: 3.13", toml)
        self.assertNotIn("Programming Language :: Python :: 3.8", toml)

    def test_r4_dev_metin_tekrari_turkce_hata(self):
        """R4: Dev metin tekrarında Python İngilizce iletisi yerine Türkçe CalismaZamaniHatasi verilmelidir."""
        for kod in (
            'yazdır("ab" * 4611686018427387904)\n',
            'yazdır(4611686018427387904 * "ab")\n',
        ):
            with self.assertRaises(CalismaZamaniHatasi) as ctx:
                calistir_ve_cikti_al(kod)
            self.assertEqual(ctx.exception.mesaj, "Metin tekrarı çok büyük; bellek sınırı aşıldı.")
            self.assertNotIn("repeated string", ctx.exception.mesaj)

        kod_dene = (
            'dene\n'
            '    x = "ab" * 4611686018427387904\n'
            'yakala e\n'
            '    yazdır(e)\n'
            ''
            'dene\n'
            '    y = 4611686018427387904 * "ab"\n'
            'yakala e2\n'
            '    yazdır(e2)\n'
            ''
        )
        cikti = calistir_ve_cikti_al(kod_dene).strip().splitlines()
        self.assertEqual(cikti, [
            "Metin tekrarı çok büyük; bellek sınırı aşıldı.",
            "Metin tekrarı çok büyük; bellek sınırı aşıldı.",
        ])

    def test_a41_dongusel_kalip_ve_islev_kopya(self):
        """Döngüsel kalıp grafikleri ve işlev değerleri kopya() ile sonsuz döngüsüz kopyalanmalıdır."""
        kod = (
            'kalıp Dugum:\n'
            '    deger = 0\n'
            '    sonraki = boş\n'
            'd = Dugum(7)\n'
            'd.sonraki = d\n'
            'k = kopya(d)\n'
            'k.deger = 99\n'
            'f = x => x * 2\n'
            'g = kopya(f)\n'
            'yazdır(d.deger, k.deger, k == d, k.sonraki == k, g(5))\n'
        )
        self.assertEqual(calistir_ve_cikti_al(kod).strip(), "7 99 yanlış doğru 10")

    def test_engelli_cagri_temel_ve_kisa_devre(self):
        """Çağrı engelleme eki ')ma(koşul)' / ')me(koşul)': temel anlam, doğruluk ve tam kısa devre."""
        kod = (
            'log = []\n'
            'işlev vur(hedef):\n'
            '    ekle(log, "vur:" + hedef)\n'
            '    döndür 42\n'
            'işlev patla():\n'
            '    hata_fırlat("patlamamalı")\n'
            'işlev artir_yanlis():\n'
            '    ekle(log, "kosul")\n'
            '    döndür yanlış\n'
            'a = vur("A")ma(doğru)\n'
            'b = vur("B")me(yanlış)\n'
            'c = vur(1 / 0)ma(doğru)\n'
            'd = olmayan_islev(1 / 0)ma(doğru)\n'
            'e = boş.metot(1 / 0)me(1)\n'
            'f = patla().vur(patla())ma("dolu")\n'
            'g = vur("C")ma(artir_yanlis())\n'
            'h = vur("D")me(0)\n'
            'i = vur("E")ma("")\n'
            'j = vur("F")me([])\n'
            'k = vur("G")ma({})\n'
            'l = vur("H")me(boş)\n'
            'yazdır(a, b, c, d, e, f, g, h, i, j, k, l)\n'
            'yazdır(log)\n'
        )
        satirlar = calistir_ve_cikti_al(kod).strip().splitlines()
        self.assertEqual(satirlar[0], "boş 42 boş boş boş boş 42 42 42 42 42 42")
        self.assertEqual(
            satirlar[1],
            '["vur:B", "kosul", "vur:C", "vur:D", "vur:E", "vur:F", "vur:G", "vur:H"]'
        )

    def test_engelli_cagri_kalip_ufcs_adli_boru_ari_kapanis_dene(self):
        """Kalıp metodu, UFCS, adlı argüman, boru |>, arı başlat, kapanış, boşsa, dene/yakala, biçimli metin, çok satırlı, ma/me adları."""
        kod = (
            'kalıp Oyuncu:\n'
            '    mermi = 0\n'
            '    atış = 0\n'
            '    işlev vur(hedef, guc = 1):\n'
            '        bu.atış += guc\n'
            '        döndür hedef + ":" + metin(bu.atış)\n'
            'işlev iki_kat(x):\n'
            '    döndür x * 2\n'
            'işlev kaydet(isim, yas = 18):\n'
            '    döndür isim + "-" + metin(yas)\n'
            'işlev geri_say(n):\n'
            '    döndür geri_say(n - 1)ma(n <= 0) boşsa n\n'
            'o = Oyuncu(mermi: 0)\n'
            'r1 = o.vur("hedef", guc: 5)ma(o.mermi == 0)\n'
            'o.mermi = 3\n'
            'r2 = o.vur(guc: 2, hedef: "kale")ma(o.mermi == 0)\n'
            'r3 = (7).iki_kat()ma(yanlış)\n'
            'r4 = (7).iki_kat()me(doğru) boşsa 99\n'
            'isim1 = boş\n'
            'isim2 = "Ali"\n'
            'r5 = isim1 |> kaydet(20)me(isim1 == boş)\n'
            'r6 = isim2 |> kaydet(20)me(isim2 == boş)\n'
            'r7 = (\n'
            '    kaydet(\n'
            '        "Ayşe",\n'
            '        25\n'
            '    )me(\n'
            '        yanlış\n'
            '    )\n'
            ')\n'
            'esik = 10\n'
            'f = x => iki_kat(x)ma(x < esik)\n'
            'r8 = f(5)\n'
            'r9 = f(12)\n'
            'r10 = geri_say(3)\n'
            'r11 = "{iki_kat(4)ma(doğru)}|{iki_kat(4)ma(yanlış)}"\n'
            'yazdır(r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, r11)\n'
            '# Parantez içi bayrak sıfırlaması (ise/yoksa ve ..)\n'
            'eğer iki_kat(3)ma(doğru ise yanlış yoksa doğru) == 6 ise:\n'
            '    yazdır("bayrak_ok")\n'
            'yazdır(iki_kat(3)ma(2 içinde 1 .. 5))\n'
            '# dene/yakala etkileşimi\n'
            'dene\n'
            '    yazdır(iki_kat(1 / 0)ma(doğru))\n'
            'yakala e\n'
            '    yazdır("yakalanmamali:" + e)\n'
            ''
            'dene\n'
            '    yazdır(iki_kat(1 / 0)ma(yanlış))\n'
            'yakala e\n'
            '    yazdır("yakalandi_cagri")\n'
            ''
            'dene\n'
            '    yazdır(iki_kat(1)ma(1 / 0 == 0))\n'
            'yakala e\n'
            '    yazdır("yakalandi_kosul")\n'
            ''
            '# ma ve me değişken/işlev adlarıyla çakışmama\n'
            'ma = 10\n'
            'işlev me(x):\n'
            '    döndür x + ma\n'
            'yazdır(ma, me(5), me(5)ma(yanlış), me(5)me(doğru))\n'
            '# arı başlat etkileşimi\n'
            'ari_sayac = 0\n'
            'işlev isci(v):\n'
            '    ari_sayac += 1\n'
            '    döndür v + 1\n'
            'g1 = arı başlat isci(10)ma(doğru)\n'
            'g2 = arı başlat isci(10)ma(yanlış)\n'
            'yazdır(g1, g2.bekle(), ari_sayac)\n'
        )
        satirlar = calistir_ve_cikti_al(kod).strip().splitlines()
        self.assertEqual(satirlar[0], "boş kale:2 14 99 boş Ali-20 Ayşe-25 boş 24 0 boş|8")
        self.assertEqual(satirlar[1], "bayrak_ok")
        self.assertEqual(satirlar[2], "boş")
        self.assertEqual(satirlar[3], "boş")
        self.assertEqual(satirlar[4], "yakalandi_cagri")
        self.assertEqual(satirlar[5], "yakalandi_kosul")
        self.assertEqual(satirlar[6], "10 15 15 boş")
        self.assertEqual(satirlar[7], "boş 11 1")

    def test_engelli_cagri_sozdizim_hatalari_ve_modul(self):
        """Çağrı engelleme ekinde tüm sözdizimi hataları ve modül çağrıları."""
        import tempfile

        hatali_durumlar = [
            ('vur()ma (doğru)\n', "hemen sonra boşluksuz '('"),
            ('vur()me\n', "hemen sonra boşluksuz '('"),
            ('vur()ma()\n', "koşul ifadesi bekleniyordu"),
            ('vur()me(a, b)\n', "tek bir koşul ifadesi alır"),
            ('vur()ma(a)me(b)\n', "birden fazla ')ma' / ')me' eki bağlanamaz"),
            ('vur()ma(doğru) = 5\n', ""),
            ('yazdır((1 + 2)ma(doğru))\n', ""),
            ('yazdır(vur() ma(doğru))\n', ""),
            ('yazdır(vur()MA(doğru))\n', ""),
        ]
        for kod, beklenen in hatali_durumlar:
            with self.subTest(kod=kod.strip()):
                with self.assertRaises(SozdizimHatasi) as ctx:
                    calistir_ve_cikti_al(kod)
                if beklenen:
                    self.assertIn(beklenen, ctx.exception.mesaj)

        # Bitişik olmayan, büyük harfli veya çağrıya bağlanmayan ek: satırın kalanı eskiden sessizce ayrı bir deyim sayılırdı
        for kod in ('(1 + 2)ma(doğru)\n', 'vur() ma(doğru)\n', 'vur()MA(doğru)\n'):
            with self.subTest(satirda=kod.strip()):
                with self.assertRaises(SozdizimHatasi) as ctx:
                    calistir_ve_cikti_al(kod)
                self.assertIn("Çağrı eki, çağrının ')' işaretine bitişik ve küçük harfle yazılır", ctx.exception.ipucu)

        # Modül m.f()ma(k) ve m.olmayan()ma(doğru)
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "yardimci_eng.bal"), "w", encoding="utf-8") as fh:
                fh.write("işlev iki(x):\n    döndür x * 2\n")
            ana_yol = os.path.join(td, "ana_eng.bal")
            ana_kod = (
                'kullan "yardimci_eng" olarak m\n'
                'yazdır(m.iki(6)ma(yanlış), m.iki(6)ma(doğru), m.olmayan()ma(doğru))\n'
            )
            with open(ana_yol, "w", encoding="utf-8") as fh:
                fh.write(ana_kod)
            coz = SozcukCozumleyici(ana_kod, dosya_adi=ana_yol)
            ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=ana_yol, kaynak_kod=coz.kaynak_kod).ayristir()
            buf = io.StringIO()
            eski = sys.stdout
            sys.stdout = buf
            try:
                Yorumlayici(dosya_adi=ana_yol, kaynak_kod=coz.kaynak_kod).calistir(ast)
            finally:
                sys.stdout = eski
            self.assertEqual(buf.getvalue().strip(), "12 boş boş")


class TestTurkceCalismaHatalari(unittest.TestCase):
    """Çalışma anı hataları Türkçe (2026-11-30): yazılım çalışırken çıkan hatalar mümkün olduğunca Türkçe.
    Ham Python/OS iletileri (Errno, codec, Expecting..., <class 'decimal...'>, ... object ...) kullanıcıya ulaşmaz."""

    INGILIZCE_IZ = re.compile(
        r"Errno|codec|Traceback|<class|NoneType|Expecting|Extra data|Unterminated|"
        r"\b(object|not|invalid|literal|unsupported|cannot|must|maximum|recursion|exceeded|denied|such file|"
        r"directory|unhashable|iterable|subscriptable|attribute|argument|expected|Stack overflow|too large)\b"
    )

    def _hata(self, kod, hizli=False):
        """(sınıf, ileti, ipucu, satır) — hata yoksa None."""
        from petek.cevirici import cevir_ve_calistir
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                if hizli:
                    cevir_ve_calistir(kod, dosya_adi="<test>")
                else:
                    coz = SozcukCozumleyici(kod, dosya_adi="<test>")
                    ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
                    Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).yorumla(ast)
        except PetekHatasi as e:
            return type(e).__name__, e.mesaj, e.ipucu, e.satir
        return None

    def _iki_motorda(self, kod, beklenen_ileti, ipucu_icerir=None):
        sonuclar = {}
        for hizli in (False, True):
            h = self._hata(kod, hizli=hizli)
            self.assertIsNotNone(h, f"hata bekleniyordu (hızlı={hizli}): {kod!r}")
            self.assertEqual(h[1], beklenen_ileti, f"hızlı={hizli}: {kod!r}")
            self.assertNotRegex(h[1], self.INGILIZCE_IZ)
            if ipucu_icerir:
                self.assertIn(ipucu_icerir, h[2] or "")
            sonuclar[hizli] = h
        self.assertEqual(sonuclar[False][3], sonuclar[True][3], "iki motor aynı satırı göstermeli")

    def test_istisna_turkce_bilinen_turler(self):
        import decimal
        import errno
        import json
        from petek.hata import istisna_turkce, dosya_hatasi
        vakalar = [
            (PermissionError(errno.EACCES, "Permission denied", "/x"), "Erişim izni yok: '/x'."),
            (IsADirectoryError(errno.EISDIR, "Is a directory", "d"), "Bu bir klasör, dosya değil: 'd'."),
            (decimal.Overflow(), "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız)."),
            (decimal.DivisionByZero(), "Sıfıra bölme hatası: bölen sıfır olamaz."),
            (RecursionError("maximum recursion depth exceeded"), "İç içe çağrı ya da yapı derinliği sınırı aşıldı."),
            (MemoryError(), "Bellek yetersiz: program kullanılabilir belleği tüketti."),
            (OverflowError("int too large to convert to float"), "Sayı, gerçek sayıya çevrilemeyecek kadar büyük."),
            (ValueError("math domain error"), "Matematik tanım hatası: işlem bu değer için tanımlı değil."),
            (TypeError("unsupported operand type(s) for +: 'int' and 'str'"), "'+' işlemi 'sayı' ile 'metin' arasında yapılamaz."),
            (TypeError("unhashable type: 'list'"), "Sözlük anahtarı olarak dizi türü kullanılamaz."),
            (TypeError("cannot use 'dict' as a dict key (unhashable type: 'dict')"), "Sözlük anahtarı olarak sözlük türü kullanılamaz."),
            (AttributeError("'int' object has no attribute 'upper'"), "'sayı' türündeki değerin 'upper' özelliği yok."),
            (SyntaxError("too many statically nested blocks"),
             "Program --hızlı kipinde çalıştırılamıyor: çok fazla iç içe blok var (Python sınırı). Programı --hızlı olmadan çalıştır."),
        ]
        for e, beklenen in vakalar:
            with self.subTest(type(e).__name__):
                self.assertEqual(istisna_turkce(e), beklenen)
        try:
            json.loads("{")
        except json.JSONDecodeError as e:
            self.assertEqual(istisna_turkce(e), "Geçersiz JSON metni: çift tırnak içinde bir anahtar adı bekleniyordu (satır 1, sütun 2).")
        # Bilinmeyen istisna: Türkçe çerçeve + hata bildirimi için teknik ayrıntı
        self.assertEqual(istisna_turkce(NameError("x")), "Beklenmeyen iç hata (NameError: x).")
        # Dosya hatası kalıbı (C çalışma anı aynısını üretir) ve bilinmeyen errno
        self.assertEqual(dosya_hatasi("dosyası okunamadı", "a.txt", errno.EACCES)[0], "'a.txt' dosyası okunamadı: erişim izni yok.")
        self.assertEqual(dosya_hatasi("dosyası silinemedi", "a", 99999), ("'a' dosyası silinemedi: sistem hatası (kod 99999).", None))
        utf = dosya_hatasi("dosyası okunamadı", "b.bin", UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"))
        self.assertEqual(utf[0], "'b.bin' dosyası okunamadı: içerik UTF-8 biçiminde değil.")
        self.assertIn("UTF-8", utf[1])

    def test_dosya_hatalari_iki_motorda_turkce(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_tr_hata_") as td:
            td_ = td.replace("\\", "/")
            ikili = f"{td_}/ikili.bin"
            with open(ikili, "wb") as fh:
                fh.write(b"\xff\xfe abc")
            self._iki_motorda(f'yazdır(dosya_oku("{td_}"))', f"'{td_}' dosyası okunamadı: bu bir klasör, dosya değil.",
                              "Klasörün içindeki")
            self._iki_motorda(f'yazdır(dosya_oku("{ikili}"))', f"'{ikili}' dosyası okunamadı: içerik UTF-8 biçiminde değil.",
                              "UTF-8 kodlamasıyla kaydet")
            self._iki_motorda(f'dosya_yaz("{td_}/yok/a.txt", "x")',
                              f"'{td_}/yok/a.txt' dosyasına yazılamadı: böyle bir dosya ya da klasör yok.", "var olduğundan")
            self._iki_motorda(f'dosya_ekle("{td_}", "x")', f"'{td_}' dosyasına ekleme yapılamadı: bu bir klasör, dosya değil.")
            self._iki_motorda(f'dosya_sil("{td_}")', f"'{td_}' dosyası silinemedi: bu bir klasör, dosya değil.")
            self._iki_motorda(f'kullan "{ikili}"', f"'{ikili}' kovanı (modülü) okunamadı: içerik UTF-8 biçiminde değil.")

    def test_json_ve_yerlesik_tur_hatalari_turkce(self):
        self._iki_motorda('yazdır(json_çöz("{"))', "Geçersiz JSON metni: çift tırnak içinde bir anahtar adı bekleniyordu (satır 1, sütun 2).")
        self._iki_motorda('yazdır(json_çöz("1 2"))', "Geçersiz JSON metni: değerden sonra fazladan veri var (satır 1, sütun 3).")
        self._iki_motorda('işlev f(x) = x\nyazdır(json_metin(f))', "'işlev' türündeki değer JSON metnine dönüştürülemez.")
        # 2026-12-28: NaN 0 oluyor, -Infinity anlamsız bir karşılaştırma hatası veriyor, tek vekil ancak yazdırılırken duruyordu
        for m in ("NaN", "[Infinity]", "-Infinity"):
            self._iki_motorda(f'yazdır(json_çöz("{m}"))', "Geçersiz JSON metni: JSON'da NaN, Infinity ve -Infinity değerleri yoktur.")
        for m in ("ud800", "udc00", r"ud83d\\u0041"):
            self._iki_motorda(f'x = json_çöz("[\\"\\\\{m}\\"]")', "Geçersiz JSON metni: \\uD800 - \\uDFFF kaçış dizileri yalnızca "
                              "çift olarak (\\uD83D\\uDE00) bir karakter gösterir.")
        self._iki_motorda('yazdır(json_metin({kesir(1, 2): 1}))',
                          "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'kesir' türü kullanılamaz.")
        self._iki_motorda('yazdır(json_metin({0.5: 1}))',
                          "JSON metnine dönüştürme hatası: JSON'da sözlük anahtarı olarak 'sayı' türü kullanılamaz.")
        self._iki_motorda('yazdır(büyük_harf(boş))', "'büyük_harf' bir metin bekliyor, boş verildi.", "'büyük_harf(metin)'")
        self._iki_motorda('yazdır(küçük_harf([1]))', "'küçük_harf' bir metin bekliyor, dizi verildi.")
        self._iki_motorda('yazdır(içerir_mi("abc", 5))', "'içerir_mi' bir metnin içinde yalnız metin arayabilir, sayı verildi.")
        self._iki_motorda('yazdır(içerir_mi({"a": 1}, [1]))', "Sözlük anahtarı olarak dizi türü kullanılamaz.", "değişmez")
        self._iki_motorda('s = {}\ns[[1]] = 2', "Sözlük anahtarı olarak dizi türü kullanılamaz.")
        self._iki_motorda('yazdır([1] içinde {"a": 1})', "Sözlük anahtarı olarak dizi türü kullanılamaz.")
        # Okuma da yazmadaki ileti ve ipucuyla (eskiden ipucusuz 'Geçersiz sözlük anahtarı türü: dizi')
        self._iki_motorda('s = {"a": 1}\nyazdır(s[[1]])', "Sözlük anahtarı olarak dizi türü kullanılamaz.", "değişmez")
        self._iki_motorda('s = {"a": 1}\nk = [1]\nyazdır(s[k])', "Sözlük anahtarı olarak dizi türü kullanılamaz.", "değişmez")
        self._iki_motorda('yazdır(yuvarla(1.5, 100))', "'yuvarla' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.")
        self._iki_motorda('yazdır(yakın_mı(1, 1, boş))', "'yakın_mı' toleransı bir sayı olmalıdır, boş verildi.")
        self._iki_motorda('yazdır(ek("²", "de"))', "'²' tam sayıya çevrilemez.")
        self._iki_motorda('git(5, "abc")', "'git' bir sayı bekliyor, metin verildi.")
        self._iki_motorda('geri(boş)', "'geri' bir sayı bekliyor, boş verildi.")
        self._iki_motorda('yazdır(sinüs(10.0 ** 400))', "Sayı, gerçek sayıya çevrilemeyecek kadar büyük.")
        # Mantık değeri sayısal yerleşiklerde 1/0 gibi davranır (eskiden Decimal('True') ile çöküyordu)
        self.assertEqual(calistir_ve_cikti_al("yazdır(yakın_mı(1, doğru), yakın_mı(5, doğru))"), "doğru yanlış")

    def test_yerlesik_iletisinde_cagrilan_ad(self):
        """Türkçe adlı yerleşiğin bağlama iletisi iç ASCII adı göstermez (2026-12-23; eskiden en_küçük → 'en_kucuk',
        çıkar → 'sil'): çağrıdaki ad yerleşiğin adlarından biriyse o, değilse belgelerdeki Türkçe asıl ad."""
        vakalar = (
            ("yazdır(en_küçük(4, 7, 1))", "'en_küçük' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: en_küçük(dizi, anahtar)"),
            ("yazdır(en_kucuk(4, 7, 1))", "'en_kucuk' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: en_kucuk(dizi, anahtar)"),
            ("yazdır([4, 7].en_küçük(1, 2))", "'en_küçük' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: en_küçük(dizi, anahtar)"),
            ("f = en_küçük\nyazdır(f(4, 7, 1))", "'en_küçük' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: en_küçük(dizi, anahtar)"),
            ("yazdır(en_küçük([4, 7], sayı: 1))", "'en_küçük' işlevinin 'sayı' adlı bir parametresi yok.",
             "'en_küçük' işlevinin parametreleri: dizi, anahtar"),
            ("yazdır(büyük_harf())", "'metin' parametresine değer verilmedi.", "'büyük_harf' işlevinin parametreleri: metin"),
            ("l = [1, 2]\nyazdır(çıkar(l, 0, 1))", "'çıkar' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: çıkar(koleksiyon, sıra)"),
            ("l = [1, 2]\nyazdır(sil(l, 0, 1))", "'sil' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: sil(koleksiyon, sıra)"),
            ("f = sil\nl = [1]\nyazdır(f(l, 0, 1))", "'çıkar' işlevi 2 parametre bekliyor, ancak 3 verildi.",
             "İşlevin tanımı: çıkar(koleksiyon, sıra)"),
            ("f = sayı_yaz\nyazdır(f(1, 2))", "'sayı_okunuşu' işlevi 1 parametre bekliyor, ancak 2 verildi.",
             "İşlevin tanımı: sayı_okunuşu(sayı)"),
        )
        for kod, ileti, ipucu in vakalar:
            with self.subTest(kod=kod):
                self._iki_motorda(kod, ileti, ipucu)

    def test_yerlesik_bilgisinde_turkce_asil_ad(self):
        from petek.yerlesik import varsayilan_ortami_olustur, _TEMEL_YERLESIK_PARAMETRELERI, _YERLESIK_ES_ADLARI
        ortam = varsayilan_ortami_olustur()
        bilgili = 0
        for ad, f in ortam.items():
            bilgi = getattr(f, "_petek_bilgi", None)
            if bilgi is None:
                continue
            bilgili += 1
            with self.subTest(ad=ad):
                self.assertIn(bilgi[0], _TEMEL_YERLESIK_PARAMETRELERI)
                self.assertNotIn(bilgi[0], _YERLESIK_ES_ADLARI)
                self.assertIn(ad, f._petek_adlari)
                self.assertIn(bilgi[0], f._petek_adlari)
        self.assertGreater(bilgili, 100)
        for es, asil in _YERLESIK_ES_ADLARI.items():
            self.assertIs(ortam[es], ortam[asil])

    def test_yerlesigi_ortulen_ad_cagrisinda_ipucu(self):
        """Yerleşik işlevle aynı adlı değişken çağrılınca ipucu yerleşiğin üstünün örtüldüğünü söyler (2026-12-23;
        eskiden yalnız 'Yalnızca tanımlı işlevleri çağırabilirsin.'). Nitelik, liste öğesi, yerleşik olmayan ad ve işlev
        olmayan yerleşik (pi) değerin türüne göre ipucu alır."""
        def hedefli(ad):
            return (f"'{ad}' adlı değişken yerleşik '{ad}' işlevinin üstünü örtüyor. "
                    f"Değişkene başka bir ad ver; örneğin '{ad}_değeri'.")
        genel = "Çarpma için araya '*' yaz: 2 * (x + 1)"
        vakalar = (
            ("yaz = 30\nyaz(1)", "'yaz' bir işlev değildir (sayı türünde).", hedefli("yaz")),
            ("uzunluk = 5\nyazdır(uzunluk([1, 2]))", "'uzunluk' bir işlev değildir (sayı türünde).", hedefli("uzunluk")),
            ('işlev f()\n    büyük_harf = "a"\n    döndür büyük_harf("b")\nyaz(f())',
             "'büyük_harf' bir işlev değildir (metin türünde).", hedefli("büyük_harf")),
            ("işlev f(uzunluk)\n    döndür uzunluk([1])\nyaz(f(3))", "'uzunluk' bir işlev değildir (sayı türünde).",
             hedefli("uzunluk")),
            ("en_kucuk = 3\nyaz(en_kucuk([1, 2]))", "'en_kucuk' bir işlev değildir (sayı türünde).", hedefli("en_kucuk")),
            ("uzunluk = boş\nuzunluk(1)", "'uzunluk' bir işlev değildir (boş türünde).", hedefli("uzunluk")),
            ('dosya_oku = 3\ndosya_oku("a")', "'dosya_oku' bir işlev değildir (sayı türünde).", hedefli("dosya_oku")),
            ("yaz = 30\nl = [1]\nl.ekle(2)ince(yaz)", "'yaz' bir işlev değildir (sayı türünde).", hedefli("yaz")),
            ("x = 5\nx(1)", "'x' bir işlev değildir (sayı türünde).", genel),
            ("yaz(pi(1))", "'pi' bir işlev değildir (sayı türünde).", genel),
            ("l = [5]\nl[0](1)", "Çağrılan değer bir işlev değildir (sayı türünde).", genel),
            ("kalıp K:\n    uzunluk = 5\nk = K()\nk.uzunluk(1)", "'uzunluk' bir işlev değildir (sayı türünde).", genel),
            ("kalıp K:\n    uzunluk = 5\nk = K()\nl = [1]\nl.ekle(2)ince(k.uzunluk)",
             "'uzunluk' bir işlev değildir (sayı türünde).", genel),
        )
        for kod, ileti, ipucu in vakalar:
            with self.subTest(kod=kod):
                self._iki_motorda(kod, ileti, ipucu)

    def test_tasma_ve_derin_yapilar_turkce(self):
        self._iki_motorda("yazdır(10.0 ** 999999999)", "Sayı sınırı aşıldı (sonuç sonsuz veya tanımsız).")
        # Çok derin iç içe yapıların karşılaştırması, sırası ve kopyası özyinelemesizdir (eskiden derinlik hatası)
        kod = ("a = [1]\nb = [2]\n1 .. 100000 arası her i için:\n    a = [a]\n    b = [b]\n"
               "doğrula(a != b ve a < b ve değil (b < a) ve a == kopya(a) ve b içinde [a, kopya(b)])")
        for hizli in (False, True):
            self.assertIsNone(self._hata(kod, hizli=hizli))
        # Ayrıştırıcının derinlik sınırı: SozdizimHatasi. Ayrıştırıcı özyineleme sınırını kendisi yükseltir (ilk
        # ayrıştırma da aynı derinliğe iner; eskiden CLI'de ~65 parantezde tükeniyordu)
        derin = "yazdır(" + "(" * 3000 + "1" + ")" * 3000 + ")"
        for hizli in (False, True):
            h = self._hata(derin, hizli=hizli)
            self.assertEqual(h[0], "SozdizimHatasi")
            self.assertIn("çok derin iç içe", h[1])
        # --hızlı: Python'un 20 iç içe blok sınırı açıkça Türkçe iletilir; yorumlayıcı çalıştırır
        ic_ice = "".join("    " * i + f"1 .. 1 arası her i{i} için:\n" for i in range(25)) + "    " * 25 + "yazdır(1)"
        self.assertEqual(calistir_ve_cikti_al(ic_ice), "1")
        h = self._hata(ic_ice, hizli=True)
        self.assertIn("--hızlı kipinde çalıştırılamıyor: çok fazla iç içe blok var", h[1])
        # Tek başına satırda 'arı başlat f()' (eskiden --hızlı reddediyordu)
        for hizli in (False, True):
            self.assertIsNone(self._hata("işlev f():\n    boş\narı başlat f()", hizli=hizli))

    def test_cli_iletileri_turkce(self):
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory(prefix="petek_tr_cli_") as td:
            bir = os.path.join(td, "bir.bal")
            with open(bir, "w", encoding="utf-8") as fh:
                fh.write("yazdır(1)\n")
            latin = os.path.join(td, "latin.bal")
            with open(latin, "wb") as fh:
                fh.write('yazdır("ğ")\n'.encode("iso-8859-9"))
            cok = os.path.join(td, "cok.bal")
            with open(cok, "w", encoding="utf-8") as fh:
                fh.write("1 .. 200000 arası her i için:\n    yazdır(i)\n")

            def cli(*arglar):
                p = subprocess.run([sys.executable, ana, *arglar], capture_output=True, text=True, timeout=120,
                                   stdin=subprocess.DEVNULL)
                return re.sub(r"\x1b\[[0-9;]*m", "", p.stdout + p.stderr)

            self.assertIn("'-o/--çıktı/--cikti' seçeneği bir değer bekliyor.", cli("derle", bir, "-o"))
            self.assertIn("'--hedef' için geçersiz değer: 'x'", cli("derle", bir, "--hedef=x"))
            self.assertRegex(cli("--hiz", bir), r"Tanınmayan seçenek/argüman: --hiz\n.*Bunu mu demek istedin: '--hızlı'\?")
            self.assertIn("'--hızlı/--hizli' seçeneği değer almaz", cli("--hızlı=3", bir))
            for arglar in ((latin,), ("--hızlı", latin), ("derle", latin), ("denetle", latin)):
                with self.subTest(arglar=arglar):
                    cikti = cli(*arglar)
                    self.assertIn("dosyası okunamadı: içerik UTF-8 biçiminde değil.", cikti)
                    self.assertIn("UTF-8 kodlamasıyla kaydet", cikti)
                    self.assertNotRegex(cikti, self.INGILIZCE_IZ)
            self.assertIn("dosyası okunamadı: bu bir klasör, dosya değil.", cli(td))
            # Çıktı borusu erken kapanırsa (ör. '| head') İngilizce BrokenPipeError uyarısı basılmaz
            for bayrak in ([], ["--hızlı"]):
                with self.subTest(boru=bayrak):
                    p = subprocess.Popen([sys.executable, ana, *bayrak, cok], stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
                    p.stdout.read(16)
                    p.stdout.close()
                    hata_cikti = p.stderr.read().decode("utf-8", "replace")
                    p.wait(timeout=120)
                    p.stderr.close()
                    self.assertNotIn("BrokenPipe", hata_cikti)
                    self.assertNotIn("Exception ignored", hata_cikti)

    def test_argparse_iletileri_cevrilir(self):
        from petek.ana import argparse_iletisi_turkce
        self.assertEqual(argparse_iletisi_turkce("unrecognized arguments: --x"), "Tanınmayan seçenek/argüman: --x")
        self.assertEqual(argparse_iletisi_turkce("the following arguments are required: dosya"), "Şu argümanlar gerekli: dosya.")
        self.assertEqual(argparse_iletisi_turkce("argument -o: expected one argument"), "'-o' seçeneği bir değer bekliyor.")
        self.assertEqual(argparse_iletisi_turkce("bambaşka bir ileti"), "bambaşka bir ileti")


class TestIncelemeTuru2Regresyon(unittest.TestCase):
    """2026-12-04 kapsamlı incelemesinde doğrulanıp düzeltilen bulguların (R1–R19, D1–D2) regresyon testleri.
    Yorumlayıcı ile --hızlı her vakada aynı çıktıyı / aynı Türkçe hatayı verir."""

    def _calistir(self, kod, hizli=False, dosya_adi="<test>"):
        """(çıktı, hata) — hata: (sınıf adı, ileti, ipucu, satır, sütun) ya da None."""
        from petek.cevirici import cevir_ve_calistir
        f = io.StringIO()
        hata = None
        try:
            with redirect_stdout(f), redirect_stderr(io.StringIO()):
                if hizli:
                    cevir_ve_calistir(kod, dosya_adi=dosya_adi)
                else:
                    coz = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
                    ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=dosya_adi, kaynak_kod=coz.kaynak_kod).ayristir()
                    Yorumlayici(dosya_adi=dosya_adi, kaynak_kod=coz.kaynak_kod).yorumla(ast)
        except PetekHatasi as e:
            hata = (type(e).__name__, e.mesaj, e.ipucu, e.satir, e.sutun)
        return f.getvalue().strip(), hata

    def _iki_motor(self, kod, cikti=None, ileti=None, satir=None):
        """İki motor aynı sonucu verir; verilen çıktı/ileti/satır beklentilerini de doğrular."""
        yor = self._calistir(kod)
        hiz = self._calistir(kod, hizli=True)
        self.assertEqual(yor[0], hiz[0], f"çıktı farkı: {kod!r}")
        self.assertEqual(yor[1] is None, hiz[1] is None, f"hata farkı: {kod!r}\n{yor[1]}\n{hiz[1]}")
        if yor[1] is not None:
            self.assertEqual(yor[1][1], hiz[1][1], f"ileti farkı: {kod!r}")
            self.assertEqual(yor[1][3], hiz[1][3], f"satır farkı: {kod!r}")
        if cikti is not None:
            self.assertEqual(yor[0], cikti)
        if ileti is not None:
            self.assertIsNotNone(yor[1], f"hata bekleniyordu: {kod!r}")
            self.assertEqual(yor[1][1], ileti)
        if satir is not None:
            self.assertEqual(yor[1][3], satir)
        return yor

    # --- R1 / R8: web oyun alanı -------------------------------------------------------------
    def test_r1_web_sistem_kipi_kullan_diske_dokunmadan_reddedilir(self):
        import web
        for yol in ("/etc/passwd", "/etc/olmayan_dosya_999", "oz_derleyici/tur"):
            with self.subTest(yol=yol):
                r = web.petek_kodu_calistir(f'# kip: sistem\nkullan "{yol}" olarak p\nyazdır(1)\n')
                self.assertFalse(r["basarili"])
                self.assertIn("Web oyun alanında", r["hata"])
                self.assertNotIn("modülü", r["hata"])  # varlık/yokluk ayırt edilmez
                self.assertEqual(r["cikti"], "")

    def test_r8_web_hata_yaniti_ortak_semada(self):
        import web
        r = web.petek_kodu_calistir("# kip: sistem\nx = \n")
        self.assertFalse(r["basarili"])
        self.assertEqual(sorted(r), ["basarili", "cikti", "cizim_svg", "hata", "izle_sinir_asildi", "izleme"])

    def test_r8_d1_http_kaynak_icerik_turu_ve_json_denetimi(self):
        import threading
        import http.client
        import json
        from petek.web import PetekThreadingHTTPServer, PetekHttpIsleyici
        self.assertEqual(PetekHttpIsleyici.timeout, 15)  # D1: yarım kalan gövde iş parçacığını sonsuza dek tutmaz
        sunucu = PetekThreadingHTTPServer(("127.0.0.1", 0), PetekHttpIsleyici)
        port = sunucu.server_address[1]
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        govde = json.dumps({"kod": 'yazdır("tamam")'}).encode("utf-8")
        try:
            vakalar = [
                ({"Content-Type": "application/json", "Origin": "http://kotu.example"}, govde, 403),
                ({"Content-Type": "text/plain"}, govde, 415),
                ({"Content-Type": "application/json"}, b"yazdir(1)", 400),
                ({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"}, govde, 200),
            ]
            for basliklar, g, beklenen in vakalar:
                with self.subTest(basliklar=basliklar, beklenen=beklenen):
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                    conn.request("POST", "/calistir", body=g, headers=basliklar)
                    res = conn.getresponse()
                    veri = json.loads(res.read().decode("utf-8"))
                    conn.close()
                    self.assertEqual(res.status, beklenen)
                    if beklenen == 200:
                        self.assertEqual(veri["cikti"], "tamam")
                    else:
                        self.assertFalse(veri["basarili"])
                        self.assertEqual(veri["cikti"], "")  # çalıştırılmadı
        finally:
            sunucu.shutdown()
            sunucu.server_close()

    # --- R2, R4, R5, R6, R7, R9, R10 ----------------------------------------------------------
    def test_r2_hizli_kalip_alanlari_bagimli_ve_bilesik(self):
        self._iki_motor(
            "kalıp K\n    değişken a = 2\n    değişken b = a * 10\n    değişken c = 1\n    c += a\nk = K()\nyazdır(k.a, k.b, k.c)\n",
            cikti="2 20 3")

    def test_r4_satir_basi_parantez_blok_disinda_kalir(self):
        self._iki_motor('eğer yanlış ise\n    yazdır("içeride")\n(1 + 2) -> yazdır\n[4, 5] -> yazdır\n',
                        cikti="3\n[4, 5]")

    def test_r5_islev_disinda_dondur_sozdizimi_hatasidir(self):
        for kod, metin in (("döndür 5\n", "döndür"), ('hata döndür "x"\n', "hata döndür")):
            with self.subTest(kod=kod):
                _, hata = self._iki_motor(kod, ileti=f"`{metin}` yalnızca bir işlevin içinde kullanılabilir.", satir=1)
                self.assertEqual(hata[0], "SozdizimHatasi")

    def test_r6_r7_mantik_ve_bos_petek_metin_bicimiyle(self):
        self._iki_motor(
            'yazdır(sayı(doğru), tür(sayı(doğru)), sayı(yanlış))\n'
            'yazdır(ek(doğru, "den"), ek(boş, "de"))\n'
            'yazdır(doğru içinde "doğru söz", boş içinde "boşluk")\n'
            'yazdır(böl("a1b1c", 1), birleştir(["x", "y"], doğru))\n'
            'yazdır(değiştir("a1a", 1, 2), başlar_mı("doğru!", doğru), biter_mi("hep boş", boş))\n',
            cikti='1 sayı 0\ndoğrudan boşta\ndoğru doğru\n["a", "b", "c"] xdoğruy\na2a doğru doğru')

    def test_r9_ascii_olmayan_rakam_konumlu_sozcuk_hatasi(self):
        _, hata = self._calistir("x = ²\n")
        self.assertEqual(hata[0], "SozcukHatasi")
        self.assertEqual((hata[3], hata[4]), (1, 5))

    def test_r10_ari_baslat_adli_arguman(self):
        self._iki_motor("işlev f(a, b = 1)\n    döndür a + b\ng = arı başlat f(a: 5)\nyazdır(g.bekle())\n", cikti="6")
        # Yerleşik işlev de doğrudan çağrıdaki gibi adlı argüman alır; hata, sonuç beklenince görünür
        self._iki_motor("g = arı başlat yuvarla(2.345, basamak: 1)\nyazdır(g.bekle())\n", cikti="2.3")
        self._iki_motor("g = arı başlat uzunluk(a: [1])\nyazdır(1)\ng.bekle()\n",
                        ileti="'uzunluk' işlevinin 'a' adlı bir parametresi yok.", satir=1)

    # --- R12: hata iletileri ------------------------------------------------------------------
    def test_r12_sozluk_ve_nitelik_ipuclari_petek_bicimiyle(self):
        vakalar = [
            ('s = {"a": 1, "b": 2}\nyazdır(s["c"])\n', "Sözlükte 'c' anahtarı bulunamadı.", 'Mevcut anahtarlar: ["a", "b"]'),
            ("s = {doğru: 1, boş: 2}\nyazdır(s[yanlış])\n", "Sözlükte 'yanlış' anahtarı bulunamadı.", "Mevcut anahtarlar: [doğru, boş]"),
            ("s = {1.5: 1}\nçıkar(s, 2)\n", "Sözlükte '2' anahtarı bulunamadı.", "Mevcut anahtarlar: [1.5]"),
            ("kalıp N\n    değişken x = 0\nn = N()\nyazdır(n.y)\n",
             "'N' nesnesinde 'y' adında bir özellik veya metot bulunamadı.", 'Mevcut özellikler: ["x"]'),
        ]
        for kod, ileti, ipucu in vakalar:
            with self.subTest(kod=kod):
                for hizli in (False, True):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertEqual(hata[1], ileti)
                    self.assertEqual(hata[2], ipucu)
        self._iki_motor("s = {doğru: 1}\ns[yanlış] += 1\n",
                        ileti="'yanlış' anahtarı sözlükte bulunmadığından '+=' işlemi yapılamaz.")

    def test_r12_ayristirici_gorunmez_belirtecleri_sozle_anlatir(self):
        vakalar = [
            ("x = \n", "Beklenmeyen ifade veya sözcük: satır sonu"),
            ("x = (1 +\n", "Beklenmeyen ifade veya sözcük: dosya sonu"),
            ('yazdır("{1 +}")\n', "Beklenmeyen ifade veya sözcük: ifadenin sonu"),
            ("l = [1]\nl içinden\n", "Satır sonu yerine 'her' kelimesi bekleniyordu."),
        ]
        for kod, ileti in vakalar:
            with self.subTest(kod=kod):
                _, hata = self._calistir(kod)
                self.assertEqual(hata[1], ileti)
                self.assertNotIn("None", hata[1])
                self.assertNotIn("\n", hata[1])
        from petek.belirtec import Belirtec, BelirtecTuru
        a = SozdizimCozumleyici([])
        self.assertEqual(a._belirtec_gosterimi(Belirtec(BelirtecTuru.DOSYA_SONU, None, 1, 1), cumle_basi=True), "Dosya sonu")
        self.assertEqual(a._belirtec_gosterimi(Belirtec(BelirtecTuru.YENI_SATIR, ";", 1, 1)), "';'")
        self.assertEqual(a._belirtec_gosterimi(Belirtec(BelirtecTuru.GIRINTI, None, 1, 1)), "girinti")

    def test_r12_sabit_uzerine_tanim_konumlu_ve_iki_motorda_ayni(self):
        vakalar = [
            ("sabit f = 1\nişlev f()\n    döndür 2\n", "'f'", 2),
            ("sabit K = 1\nkalıp K\n    değişken x = 1\n", "'K'", 2),
            ('sabit cizim = 1\nkullan "cizim"\n', "'cizim'", 2),
            ('sabit c = 1\nkullan "cizim" olarak c\n', "'c'", 2),
        ]
        for kod, ad, satir in vakalar:
            with self.subTest(kod=kod):
                _, hata = self._iki_motor(kod, ileti=f"{ad} bir sabittir, değeri sonradan değiştirilemez.", satir=satir)
                self.assertEqual(hata[4], 1)  # sütun da yorumlayıcıda kayıp değil

    def test_r12_hizli_islev_icinde_takma_adsiz_kullan_acik_ret(self):
        _, hata = self._calistir('işlev f()\n    kullan "cizim"\n    döndür 1\nf()\n', hizli=True)
        self.assertIn("--hızlı kipinde henüz desteklenmiyor", hata[1])
        cikti, hata = self._calistir('işlev f()\n    kullan "cizim"\n    döndür 1\nyazdır(f())\n')
        self.assertIsNone(hata)
        self.assertEqual(cikti, "1")

    def test_r12_temel_hata_basligi_ve_turkce_buyuk_harf(self):
        import errno
        from petek.hata import istisna_turkce
        self.assertIn("[Petek Hatası]", PetekHatasi("deneme").bicimlendir())
        self.assertEqual(istisna_turkce(PermissionError(errno.EPERM, "x", "/a")), "İşleme izin verilmedi: '/a'.")
        self.assertEqual(istisna_turkce(InterruptedError(errno.EINTR, "x")), "İşlem kesintiye uğradı.")

    def test_r12_hata_metni_turkce_ve_dene_kirik_boruyu_yakalamaz(self):
        import errno
        import subprocess
        import tempfile
        from petek.calisma import hata_metni
        self.assertEqual(hata_metni(OSError(errno.EPIPE, "Broken pipe")), "Bağlantının öteki ucu kapandı.")
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as td:
            prog = os.path.join(td, "boru.bal")
            isaret = os.path.join(td, "yakalandi.txt").replace("\\", "/")
            with open(prog, "w", encoding="utf-8") as f:
                f.write(f'dene\n    1 .. 200000 arası her i için\n        yazdır(i)\nyakala e\n    dosya_yaz("{isaret}", e)\n')
            for bayrak in ([], ["--hızlı"]):
                with self.subTest(bayrak=bayrak):
                    p = subprocess.Popen([sys.executable, ana, *bayrak, prog], stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
                    p.stdout.read(8)
                    p.stdout.close()
                    p.wait(timeout=120)
                    self.assertFalse(os.path.exists(isaret), "kapanan çıktı borusu 'dene' ile yakalanmamalı")

    def test_renk_mantik_degerini_renk_sanmaz(self):
        self._iki_motor('kullan "cizim"\nrenk(doğru)\n', ileti="'doğru' geçerli bir renk değil.", satir=2)

    # --- R13: bu / kendisi ----------------------------------------------------------------------
    def test_r13_acik_alicida_bu_ve_kendisi_birlikte(self):
        vakalar = [
            ("kalıp K\n    değişken x = 1\n    işlev f(bu)\n        döndür kendisi.x\nyazdır(K().f())\n", "1"),
            ("kalıp K\n    değişken x = 1\n    işlev f(kendisi)\n        döndür bu.x\nyazdır(K().f())\n", "1"),
            ("kalıp K\n    değişken x = 1\n    işlev f(bu, kendisi)\n        döndür bu.x + kendisi\nyazdır(K().f(10))\n", "11"),
            ("kalıp K\n    değişken x = 1\n    işlev f(a, kendisi)\n        döndür bu.x + a + kendisi\nyazdır(K().f(10, 100))\n", "111"),
            ("kalıp K\n    değişken x = 0\n    işlev kur(kendisi, a)\n        bu.x = a\n    işlev g(bu)\n"
             "        kendisi.x += 1\n        döndür bu.x\nyazdır(K(41).g())\n", "42"),
        ]
        for kod, beklenen in vakalar:
            with self.subTest(kod=kod):
                self._iki_motor(kod, cikti=beklenen)

    # --- R14, R17, R18: CLI, kip ve kabuk ------------------------------------------------------
    def test_r14_cli_gecersiz_kip_asm_bayragi_ve_port(self):
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        temizle = lambda s: re.sub(r"\x1b\[[0-9;]*m", "", s)
        with tempfile.TemporaryDirectory() as td:
            kip = os.path.join(td, "kip.bal")
            egitim = os.path.join(td, "egitim.bal")
            with open(kip, "w", encoding="utf-8") as f:
                f.write("# kip: yanlis\nyazdır(1)\n")
            with open(egitim, "w", encoding="utf-8") as f:
                f.write("yazdır(42)\n")
            r = subprocess.run([sys.executable, ana, "derle", kip], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 1)
            self.assertIn("[Petek Sözcük Hatası] " + kip, temizle(r.stdout + r.stderr))
            self.assertNotIn("İç Hata", r.stdout + r.stderr)
            r = subprocess.run([sys.executable, ana, "derle", "--hedef=asm", egitim, "-o", os.path.join(td, "x")],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 1)
            self.assertIn("yalnızca '# kip: sistem' dosyaları içindir", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(td, "x")))
        for port in ("99999", "0", "²"):
            with self.subTest(port=port):
                r = subprocess.run([sys.executable, ana, "web", port], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 1)
                self.assertIn("Geçersiz port numarası", r.stderr)

    def test_r17_ayni_satirda_birden_cok_blok_yorumu(self):
        from petek.belirtec import kip_belirle
        self.assertEqual(kip_belirle("/* a */ /* b */\n# kip: sistem\n")[0], "sistem")
        self.assertEqual(kip_belirle("/* a */ /* b\nc */ # kip: sistem\n")[0], "sistem")
        self.assertEqual(kip_belirle("/*/ x */\n# kip: sistem\n")[0], "sistem")
        with self.assertRaises(SozcukHatasi) as bag:
            kip_belirle("# kip: yanlis\n", dosya_adi="ders.bal")
        self.assertEqual(bag.exception.dosya_adi, "ders.bal")

    def test_r18_kabuk_belirtec_tabanli_devam_satiri(self):
        for kod, beklenen in (('x = "test_yap"', 0), ("2 ^ 3", 0), ('yazdır("a:")', 0), ("x = 5  # açıklama ise", 0),
                              ("x = 1 +", 0), ('yazdır("', 1), ("/* yorum", 1), ("eğer x ise", 1), ("l = [1,", 1)):
            with self.subTest(kod=kod):
                self.assertEqual(blok_derinligi(kod), beklenen)

    # --- D2: terminal çizimi ------------------------------------------------------------------
    def test_d2_dev_cizgi_ekrana_cizimde_takilmaz(self):
        import time as _time
        from petek import cizim
        ari = cizim.AriCizim()
        ari.ileri(10 ** 12)
        ari.saga_don(90)
        ari.ileri(10 ** 12)
        bas = _time.monotonic()
        with redirect_stdout(io.StringIO()) as f:
            ari.ekrana_ciz(20, 6)
        self.assertLess(_time.monotonic() - bas, 2.0)
        self.assertIn("✦", f.getvalue())
        for gen, yuk in ((0, 5), (501, 5), (10, -1), (4.5, 5), (True, 5)):
            with self.subTest(gen=gen, yuk=yuk):
                with self.assertRaises(CalismaZamaniHatasi):
                    ari.ekrana_ciz(gen, yuk)


class TestZincirliKarsilastirma(unittest.TestCase):
    """Zincirli karşılaştırma (karar: 2026-12-05): 'a < b < c' = 'a < b ve b < c'; her terim bir kez ve soldan sağa,
    bir halka yanlışsa sağı hesaplanmaz. Eskiden '(a < b) < c' diye hesaplanıp sessizce yanlış sonuç veriyordu."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_degerler_ve_isleç_karisimi(self):
        self._iki_motor(
            "x = 50\nyazdır(0 < x < 10, 10 > 5 > 1, 1 < 2 < 3 < 4, 1 < 3 < 2 < 4)\n"
            "yazdır(1 == 1 == 1, 1 == 1 != 2, 5 >= 5 > 4 <= 4, \"a\" < \"ç\" < \"d\")\n",
            cikti="yanlış doğru doğru yanlış\ndoğru doğru doğru doğru")

    def test_her_terim_bir_kez_ve_kisa_devre(self):
        self._iki_motor(
            'işlev f(n)\n    yazdır("f", n)\n    döndür n\n'
            "yazdır(f(1) < f(2) < f(3))\nyazdır(f(3) < f(2) < f(10))\n",
            cikti="f 1\nf 2\nf 3\ndoğru\nf 3\nf 2\nyanlış")

    def test_parantezli_karsilastirma_zincir_degildir(self):
        self._iki_motor("yazdır((1 < 2) == doğru, (3 > 2) > 0)\n", cikti="doğru doğru")

    def test_kume_kurucu_kisa_islev_ve_son_takili_degil(self):
        self._iki_motor(
            "l = [3, 7, 1]\nyazdır([x her x için l içinde eğer 2 < x < 8])\n"
            "g = n => 0 < n < 10\nyazdır(g(5), g(50), 0 < 5 < 10 değil)\n",
            cikti="[3, 7]\ndoğru yanlış yanlış")

    def test_hata_yanlis_giden_halkanin_konumunda(self):
        _, hata = self._iki_motor('yazdır(1 < 2 < "a")\n', ileti="Farklı türler karşılaştırılamaz: 'sayı' ve 'metin'.", satir=1)
        self.assertEqual(hata[4], 14)  # ikinci '<'
        _, hata = self._iki_motor('yazdır(5 < 2 < "a")\n', cikti="yanlış")  # ilk halka yanlış: sağ hesaplanmaz
        self.assertIsNone(hata)

    def test_ast_isareti(self):
        from petek.ayristirici import IkiTerimliIslemDugumu
        coz = SozcukCozumleyici("a < b <= c\n")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir()
        dis = ast.deyimler[0].ifade
        self.assertIsInstance(dis, IkiTerimliIslemDugumu)
        self.assertTrue(dis.zincirli)
        self.assertFalse(getattr(dis.sol, "zincirli", False))
        self.assertEqual((dis.sol.islec, dis.islec), ("<", "<="))


class TestRakamAyraci(unittest.TestCase):
    """Rakam ayracı (karar: 2026-12-05): 1_000_000; '_' yalnız iki rakam arasında, değere katılmaz."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_gecerli_yazimlar(self):
        self._iki_motor(
            "yazdır(1_000_000, 3.141_592, 1_0 + 2_0, -2_5, 0.000_1)\nnüfus = 85_000_000\nyazdır(nüfus // 1_000)\n"
            "1 .. 1_0 arası 3 adım her i için\n    yazdır(i)\n",
            cikti="1000000 3.141592 30 -25 0.0001\n85000\n1\n4\n7\n10")

    def test_hatali_yazimlar_konumlu_sozcuk_hatasi(self):
        for kod, sutun in (("yazdır(1__000)\n", 9), ("yazdır(1_000_)\n", 13), ("x = 5_kat\n", 6), ("x = 2._5\n", 7)):
            with self.subTest(kod=kod):
                _, hata = self._calistir(kod)
                if kod == "x = 2._5\n":  # '2.' ondalık değil: nokta erişimi; ayraç kuralına girmez
                    self.assertNotEqual(hata[1], "Sayıda '_' yalnızca iki rakam arasında kullanılabilir.")
                    continue
                self.assertEqual(hata[0], "SozcukHatasi")
                self.assertEqual(hata[1], "Sayıda '_' yalnızca iki rakam arasında kullanılabilir.")
                self.assertEqual((hata[3], hata[4]), (1, sutun))

    def test_metinden_donusumde_ayrac_ve_ascii_olmayan_rakam_reddedilir(self):
        for metin in ("1_000", "٣", "1_0.5"):
            with self.subTest(metin=metin):
                self._iki_motor(f'yazdır(sayı("{metin}"))\n', ileti=f"'{metin}' bir sayıya dönüştürülemedi.")
        self._iki_motor('yazdır(sayı(" 1000 "), sayı("3,5"), sayı("üç"))\n', cikti="1000 3.5 3")

    def test_hizli_kipte_uleştirme_belirteci_ad_olarak(self):
        self._iki_motor("yazdır(2'şer)\n", ileti="'2'şer' adında bir değişken veya işlev tanımlanmamış.")


class TestIslevOrnekleri(unittest.TestCase):
    """İşlev örnekleri (karar: 2026-12-05): en dış düzeyde işlevin ardından 'örnekler:'; normal çalışmada atlanır,
    'petek test' her ifadeyi ayrı sınav olarak çalıştırır."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    KOD = ('işlev kare(x)\n    döndür x * x\nörnekler:\n    kare(3) == 9\n    kare(2) == 5\n    0 < kare(2) < 5\n\n'
           'işlev selam(ad) = "Merhaba {ad}"\nornekler\n    selam("Ali") == "Merhaba Ali"\n    çift_mi(kare(3))\n'
           '    sonra(1) == 2\n\nişlev sonra(n) = n + 1\nyazdır(kare(4))\n')

    def test_normal_calismada_atlanir(self):
        self._iki_motor(self.KOD, cikti="16")

    def test_ayristirma_kurallari(self):
        vakalar = [
            ("x = 1\nörnekler:\n    x == 1\n", "`örnekler` bloğu bir işlev tanımından hemen sonra gelmeli."),
            ("işlev f()\n    örnekler:\n        f() == 1\n", "`örnekler` bloğu yalnızca en dış düzeydeki bir işlev tanımından sonra yazılabilir."),
            ("işlev f() = 1\nörnekler:\n    y = 2\n", "`örnekler` bloğuna yalnızca sınanacak ifadeler yazılır (ör. kare(3) == 9)."),
        ]
        for kod, ileti in vakalar:
            with self.subTest(kod=kod):
                _, hata = self._iki_motor(kod, ileti=ileti)
                self.assertEqual(hata[0], "SozdizimHatasi")
        # 'örnekler' sıradan bir ad olarak kullanılmaya devam eder
        self._iki_motor("örnekler = [1, 2]\nyazdır(örnekler)\n", cikti="[1, 2]")

    def _petek_test(self, *bayraklar):
        import json
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory() as td:
            yol = os.path.join(td, "kare.bal")  # adı sınav kalıbına uymaz: 'örnekler:' bloğu yüzünden bulunmalı
            with open(yol, "w", encoding="utf-8") as f:
                f.write(self.KOD)
            r = subprocess.run([sys.executable, ana, "test", *bayraklar, td], capture_output=True, text=True, timeout=120)
            rj = subprocess.run([sys.executable, ana, "test", "--json", *bayraklar, td], capture_output=True, text=True, timeout=120)
            rs = subprocess.run([sys.executable, ana, "test", *bayraklar, yol + "::selam"], capture_output=True, text=True, timeout=120)
            temiz = lambda s: re.sub(r"\x1b\[[0-9;]*m", "", s).replace(td, "<dizin>")
            return temiz(r.stdout), json.loads(rj.stdout), temiz(rs.stdout), r.returncode

    def test_petek_test_iki_kipte_ayni(self):
        sonuclar = []
        for bayraklar in ((), ("--hızlı",)):
            with self.subTest(bayraklar=bayraklar):
                cikti, js, suzgecli, rc = self._petek_test(*bayraklar)
                self.assertEqual(rc, 1)
                self.assertIn("✓ Sınav Sonucu", cikti.replace("✗ Sınav Sonucu", "✓ Sınav Sonucu"))
                self.assertIn("4 geçti, 2 kaldı (Toplam: 6)", cikti)
                self.assertIn("kare örneği 2", cikti)
                self.assertIn("Satır 5: kare(2) == 5", cikti)
                self.assertIn("Örnek sağlanmadı: beklenen 5, bulunan 4.", cikti)
                self.assertIn("Örnek sağlanmadı: sonuç yanlış.", cikti)
                sinavlar = {s["ad"]: s for s in js["dosyalar"][0]["sinavlar"]}
                self.assertEqual(sorted(sinavlar), ["kare örneği 1", "kare örneği 2", "kare örneği 3",
                                                    "selam örneği 1", "selam örneği 2", "selam örneği 3"])
                self.assertEqual(sinavlar["kare örneği 2"]["hata"]["satir"], 5)
                self.assertEqual(sinavlar["selam örneği 3"]["durum"], "gecti")  # sonra tanımlanan işlev görülür
                self.assertIn("2 geçti, 1 kaldı (Toplam: 3)", suzgecli)  # yalnız selam örnekleri
                sonuclar.append(cikti.replace(" (Hızlı Mod)", ""))
        self.assertEqual(sonuclar[0], sonuclar[1])


BICIMLE_KOD = ('yazdır("[" + biçimle(2.5, basamak: 2) + "]", "[" + biçimle(3, basamak: 2, genişlik: 8) + "]")\n'
               'yazdır("[" + biçimle("Ali", genişlik: 6) + "]", "[" + biçimle("Ali", genişlik: 7, hizala: "orta") + "]", '
               '"[" + biçimle("Şü", genişlik: 4, hizala: "SAĞ") + "]")\n'
               'yazdır(biçimle(2.675, basamak: 2), biçimle(0.125, basamak: 2), biçimle(-0.004, basamak: 2), biçimle(1234.5), '
               'bicimle(doğru, genişlik: 3), biçimle(-2.5, basamak: 0))\n'
               'yazdır(biçimle([1, 2], genişlik: 10, hizala: "orta"), biçimle(boş), biçimle(7, 0), biçimle(0.000001234, 9), '
               'biçimle(1 / 3, basamak: 5))\n')
BICIMLE_CIKTI = ('[2.50] [    3.00]\n[Ali   ] [  Ali  ] [  Şü]\n2.68 0.13 0.00 1234.5 doğru -3\n'
                 '  [1, 2]   boş 7 0.000001234 0.33333')
BICIMLE_HATALARI = [
    ('yazdır(biçimle("a", basamak: 2))\n', "'biçimle' işlevinde basamak yalnız sayılarla kullanılabilir, metin verildi."),
    ("yazdır(biçimle(3, basamak: -1))\n", "'biçimle' işlevinde basamak 0 ile 100 arasında bir tam sayı olmalıdır."),
    ("yazdır(biçimle(3, genişlik: 2.5))\n", "'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır."),
    ('yazdır(biçimle(3, hizala: "yukarı"))\n', "'biçimle' işlevinde hizala \"sol\", \"sağ\" ya da \"orta\" olmalıdır."),
    ("yazdır(biçimle(10.0 ** 30, basamak: 2))\n", "'biçimle' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor."),
]


class TestBicimle(unittest.TestCase):
    """biçimle(değer, basamak, genişlik, hizala) (karar: 2026-12-05): sabit ondalık (okul yuvarlaması), genişlik,
    hizalama; denetim sırası ve iletiler bütün motorlarda aynı."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_bicimler(self):
        self._iki_motor(BICIMLE_KOD, cikti=BICIMLE_CIKTI)

    def test_hatalar(self):
        for kod, ileti in BICIMLE_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod, ileti=ileti, satir=1)



KUME_KOD = ('A = {1, 2, 3, 2}\nB = küme([3, 4])\n'
            'yazdır(A, B, küme(), {}, uzunluk(A), 2 içinde A, tür(A), küme("elma"), küme({"x": 1, "y": 2}))\n'
            'yazdır(birleşim(A, B), kesişim(A, B), fark(A, B), alt_küme_mi({1, 2}, A), A == {3, 2, 1}, A != B, küme_mi(A), küme_mi([1]))\n'
            'ekle(A, 9)\nçıkar(A, 1)\n'
            'yazdır(A, sırala({"c", "a", "b"}), toplam(A), [x * 2 her x için A içinde], dizi(A), kopya(A) == A, {1, 1.0, "1"})\n'
            'A içinden her i, x için\n    yazdır(i, x)\n'
            'eğer küme() ise\n    yazdır("boş küme doğru")\ndeğilse\n    yazdır("boş küme yanlış")\n'
            'yazdır(A.birleşim({7}), {doğru, boş, 2.5}, en_büyük({3, 8, 1}), ortalama({2, 4}))\n')
KUME_CIKTI = ('{1, 2, 3} {3, 4} küme() {} 3 doğru küme {"e", "l", "m", "a"} {"x", "y"}\n'
              '{1, 2, 3, 4} {3} {1, 2} doğru doğru doğru doğru yanlış\n'
              '{2, 3, 9} ["a", "b", "c"] 14 [4, 6, 18] [2, 3, 9] doğru {1, "1"}\n'
              '0 2\n1 3\n2 9\nboş küme yanlış\n{2, 3, 9, 7} {doğru, boş, 2.5} 8 3')
KUME_HATALARI = [
    ("yazdır({1, [2]})\n", "Kümeye dizi türünde eleman eklenemez."),
    ("yazdır({1, 2} + {3})\n", "'küme' ile 'küme' toplanamaz."),
    ("yazdır({1, 2} - {1})\n", "'-' işlemi yalnızca sayılar arasında yapılabilir ('küme' ve 'küme' verildi)."),
    ("yazdır({1} < {1, 2})\n", "'küme' türündeki değerler büyüklük/küçüklük olarak karşılaştırılamaz."),
    ("yazdır(birleşim({1}, [2]))\n", "'birleşim' işlevi iki küme ister, dizi verildi."),
    ("çıkar({1, 2}, 5)\n", "Kümede '5' elemanı bulunamadı."),
    ("yazdır({1, 2: 3})\n", "Küme değişmezinde ':' kullanılmaz."),
    ("yazdır(küme(5))\n", "'küme' işlevi dizi, metin, sözlük ya da küme bekler, sayı verildi."),
    ("s = {}\ns[{1}] = 2\n", "Sözlük anahtarı olarak küme türü kullanılamaz."),
    ("yazdır([1] içinde {1, 2})\n", "Kümede dizi türünde eleman aranamaz."),
]


class TestKume(unittest.TestCase):
    """Küme türü (karar: 2026-12-05): {1, 2, 3}, küme(...), birleşim/kesişim/fark/alt_küme_mi; ekleme sıralı."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_kume_islemleri(self):
        self._iki_motor(KUME_KOD, cikti=KUME_CIKTI)

    def test_hatalar_ve_yonlendiren_ipuclari(self):
        for kod, ileti in KUME_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod, ileti=ileti)
        _, hata = self._calistir("yazdır({1, 2} + {3})\n")
        self.assertEqual(hata[2], "Kümelerde birleşim(A, B), kesişim(A, B) ve fark(A, B) kullanılır.")
        _, hata = self._calistir("yazdır({1} < {1, 2})\n")
        self.assertEqual(hata[2], "Alt küme için alt_küme_mi(A, B) kullan.")

    def test_kume_kurucu(self):
        """Küme kurucu (karar: 2026-12-06): {ifade her x için kaynak (eğer koşul)}, liste kurucuyla aynı iki yazım."""
        self._iki_motor(
            'yazdır({x % 3 her x için 1 .. 10 arası}, {x her x için [3, 1, 3] içinde eğer x > 0}, {h her h için "arı" içinde})\n'
            'yazdır({["a", "b", "a"] içindeki her h için h + "!"}, {[1, 2, 3] içindeki her x için eğer x > 1 ise x % 2})\n'
            'k = {x * x her x için küme([-2, 2, 3]) içinde}\nyazdır(k, tür(k), uzunluk(k), {x her x için [] içinde}, {}, {1, 2})\n'
            's = {"a": 1, "b": 2}\nyazdır({v * 10 her v için değerler(s) içinde}, {a her a için s içinde})\n',
            cikti='{1, 2, 0} {3, 1} {"a", "r", "ı"}\n{"a!", "b!"} {0, 1}\n{4, 9} küme 2 küme() {} {1, 2}\n{10, 20} {"a", "b"}')
        self._iki_motor("yazdır({[x] her x için [1, 2] içinde})\n", ileti="Kümeye dizi türünde eleman eklenemez.", satir=1)
        self._iki_motor("yazdır({x her x için [1] içinde)\n", ileti="Küme kurucu ifadeyi kapatmak için '}' bekleniyordu.")

    def test_yerlesik_adlarini_golgeleyen_degiskenler(self):
        self._iki_motor("fark = 5 - 3\nküme = [1]\nyazdır(fark, küme)\n", cikti="2 [1]")
        self._iki_motor('yazdır({"a" 1})\n', ileti="Sözlük elemanında anahtar ile değer arasında ':' bekleniyordu.")



KESIR_KOD = ('a = kesir(1, 3)\nb = kesir(1, 6)\n'
             'yazdır(a + b, a - b, a * b, a / b, a // b, a % b, -a, a ** 2, a ** -1, (a + b) * 2)\n'
             'yazdır(kesir(2, 4), kesir(0.25), kesir("3/4"), kesir(" -6 / 8 "), kesir(5), kesir(6, 2), tür(a), kesir_mi(a), kesir_mi(0.5))\n'
             'yazdır(a + 0.5, a < 0.34, a > 0.3333, kesir(1, 2) == 0.5, kesir(2, 1) == 2, pay(kesir(2, 6)), payda(kesir(2, 6)), payda(0.25))\n'
             'yazdır(sayı(a), sayı(kesir(6, 3)), yuvarla(a, 3), mutlak(-a), taban(kesir(7, 2)), tavan(kesir(7, 2)), karekök(kesir(1, 4)))\n'
             'yazdır(toplam([kesir(1, 2), kesir(1, 3), kesir(1, 6)]), ortalama([kesir(1, 2), kesir(1, 4)]), en_büyük([a, b, kesir(1, 2)]), sırala([kesir(1, 2), 0.3, 1]))\n'
             'yazdır(biçimle(a, basamak: 4), biçimle(a), [1, 2, 3][kesir(4, 2)], {kesir(1, 2), 0.5, kesir(2, 4)}, sayı_mı(a), tam_mı(kesir(4, 2)))\n'
             'yazdır(kesir(-7, 2) // 2, kesir(-7, 2) % 2, kesir(7, -2), kesir(1, 3) + doğru, taban(kesir(-7, 2)), tavan(kesir(-7, 2)), kesir(0, 5))\n'
             's = {kesir(1, 2): "yarım", 2: "iki"}\nyazdır(s[0.5], s[kesir(4, 2)], kesir("+3/4"), kesir("üç"), kesir("0,5"))\n'
             'yazdır(ek(kesir(1, 3), "i"), ek(kesir(3, 4), "de"), ek(kesir(-1, 2), "e"), "{kesir(2, 5):i}", çift_mi(kesir(4, 2)), tek_mi(kesir(1, 2)), pozitif_mi(kesir(-1, 2)), negatif_mi(kesir(-1, 2)))\n')
KESIR_CIKTI = ('1/2 1/6 1/18 2 2 0 -1/3 1/9 3 1\n1/2 1/4 3/4 -3/4 5 3 kesir doğru yanlış\n'
               '0.833333333333333 doğru doğru doğru doğru 1 3 4\n0.333333333333333 2 0.333 1/3 3 4 0.5\n'
               '1 3/8 1/2 [0.3, 1/2, 1]\n0.3333 1/3 3 {1/2} doğru doğru\n-2 1/2 -7/2 4/3 -4 -3 0\nyarım iki 3/4 3 1/2\n'
               "1/3'i 3/4'te -1/2'e 2/5'yi doğru yanlış yanlış doğru")
KESIR_HATALARI = [
    ("yazdır(kesir(1, 0))\n", "Kesrin paydası sıfır olamaz."),
    ("yazdır(kesir(1.5, 2))\n", "'kesir(pay, payda)' için pay ve payda tam sayı olmalıdır."),
    ('yazdır(kesir("abc"))\n', "'abc' bir kesre dönüştürülemedi."),
    ('yazdır(kesir(1, 2) + "a")\n', "Metin ile kesir doğrudan toplanamaz."),
    ("yazdır(kesir(1, 2) / 0)\n", "Sıfıra bölme hatası: Bir sayı 0'a bölünemez."),
    ("yazdır(kesir([1]))\n", "'kesir' işlevi sayı ya da \"3/4\" biçiminde metin bekler, dizi verildi."),
    ('yazdır(pay("a"))\n', "'pay' işlevi bir sayı bekler, metin verildi."),
    ('yazdır(kesir("1/0"))\n', "Kesrin paydası sıfır olamaz."),
]


class TestKesir(unittest.TestCase):
    """Kesin kesir (karar: 2026-12-05): kesir(1, 3) + kesir(1, 6) -> 1/2; gerçek sayıyla karışınca ondalık."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_kesir_aritmetigi_ve_yerlesikler(self):
        self._iki_motor(KESIR_KOD, cikti=KESIR_CIKTI)

    def test_secim_araliginda_kesir_sayidir(self):
        """Seçim aralığının uçları ve hedefi kesir olabilir (karar: 2026-12-06): kesir sayı sayılır."""
        self._iki_motor('x = kesir(1, 2)\nx değerine göre\n    0 .. 1 ise yazdır("içinde")\n    değilse yazdır("dışında")\ny = seç kesir(3, 2):\n    kesir(1, 2) .. 1 ise "ilk"\n    1 .. kesir(5, 2) ise "ikinci"\n    değilse "yok"\nyazdır(y)\nz = 0.75 değerine göre:\n    kesir(1, 2) .. kesir(3, 4) ise "aralıkta"\n    değilse "dışında"\nyazdır(z)\n"b" değerine göre\n    kesir(1, 2) .. 1 ise yazdır("olmaz")\n    değilse yazdır("metin eşleşmez")\ndene\n    kesir(1, 2) değerine göre\n        kesir(1, 3) .. "z" ise yazdır("x")\n        değilse yazdır("y")\nyakala e\n    yazdır(e)\n',
                        cikti="içinde\nikinci\naralıkta\nmetin eşleşmez\nSeçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır.")

    def test_hatalar(self):
        for kod, ileti in KESIR_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod, ileti=ileti)

    def test_python_yerlesikleri_kesri_sayi_sayar(self):
        """Çevrimdışı motorda olmayan yerleşikler de kesri sayı sayar (sayı_mı(kesir) doğru)."""
        self._iki_motor('yazdır(sayı_yaz(kesir(3, 4)), "|", sayı_yaz(kesir(-5, 6)), "|", sayı_yaz(kesir(1, 40)), "|", sayı_yaz(kesir(6, 3)))\n'
                        'yazdır(kes_böl(kesir(7, 1), 2), kes_kalan(kesir(-7, 1), 2), yakın_mı(kesir(1, 3), 0.3333, 0.001), tekil([kesir(2, 4), 0.5, 1, kesir(1, 1)]))\n'
                        'yazdır(yuvarla(sinüs(kesir(30, 1)), 3), asal_mı(kesir(7, 1)), yakın_mı(0.5, 0.5, kesir(1, 100)))\n',
                        cikti="dörtte üç | eksi altıda beş | kırkta bir | iki\n3 -1 doğru [1/2, 1]\n0.5 doğru doğru")
        self._iki_motor("yazdır(kes_böl(kesir(7, 2), 2))\n", ileti="'kes_böl' yalnızca tam sayılarla çalışır, kesirli değer verildi.")



GRAFIK_KOD = ('satış = {"elma": 12, "armut": 7.5, "kiraz": kesir(1, 3), "muz": 0}\n'
              'grafik_çiz(satış, başlık: "Meyve satışları")\n'
              'grafik_çiz([3, 1, 4, 1, 5], genişlik: 10)\n'
              'grafik_çiz({1: 2, boş: 3, kesir(1, 2): 1, "çğıöşü": 0.001}, genişlik: 4, başlık: 42)\n'
              'grafik_çiz([1, 2.4, 9.99, 10], genişlik: 7)\n'
              'grafik_çiz({"a": 0, "b": 0}, genişlik: 5)\n'
              'yazdır(grafik_çiz([1], genişlik: 1))\n')
GRAFIK_CIKTI = """Meyve satışları
elma  │████████████████████████████████████████ 12
armut │█████████████████████████ 7.5
kiraz │█▏ 1/3
muz   │ 0
0 │██████ 3
1 │██ 1
2 │████████ 4
3 │██ 1
4 │██████████ 5
42
1      │██▋ 2
boş    │████ 3
1/2    │█▍ 1
çğıöşü │ 0.001
0 │▊ 1
1 │█▋ 2.4
2 │███████ 9.99
3 │███████ 10
a │ 0
b │ 0
0 │█ 1
boş"""
GRAFIK_HATALARI = [
    ("grafik_çiz(5)\n", "'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, sayı verildi."),
    ('grafik_çiz({"a": "x"})\n', "'grafik_çiz' yalnız sayıları çizer; 'a' için metin verildi."),
    ("grafik_çiz([1, -2])\n", "'grafik_çiz' negatif değer çizemez; [1] için -2 verildi."),
    ("grafik_çiz([])\n", "'grafik_çiz' için çizilecek değer yok (veri boş)."),
    ("grafik_çiz([1], genişlik: 0)\n", "'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır."),
    ("grafik_çiz([1], genişlik: 2.5)\n", "'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır."),
    ("grafik_çiz([doğru])\n", "'grafik_çiz' yalnız sayıları çizer; [0] için mantık verildi."),
]
CSV_DURUMLARI = [
    (r'yazdır(csv_çöz("ad,yaş,boy,şehir,posta\nAli,12,1.45,Ankara,06100\nAyşe, 11 ,,\"İzmir, Türkiye\",35000\n\nCan,13\n"))',
     '[{"ad": "Ali", "yaş": 12, "boy": 1.45, "şehir": "Ankara", "posta": "06100"}, '
     '{"ad": "Ayşe", "yaş": 11, "boy": boş, "şehir": "İzmir, Türkiye", "posta": 35000}, '
     '{"ad": "Can", "yaş": 13, "boy": boş, "şehir": boş, "posta": boş}]'),
    (r'yazdır(csv_çöz("ürün;fiyat;not\nelma;3,5;1.5\narmut;-0,25;-7\n"))',
     '[{"ürün": "elma", "fiyat": 3.5, "not": "1.5"}, {"ürün": "armut", "fiyat": -0.25, "not": -7}]'),
    (r'yazdır(csv_çöz("a\tb\n1\t2.5\n"), csv_çöz("x|y\n1|+2\n", ayraç: "|"), csv_çöz("sep=;\r\na;b\r\n1,5;x\r\n"))',
     '[{"a": 1, "b": 2.5}] [{"x": 1, "y": "+2"}] [{"a": 1.5, "b": "x"}]'),
    (r'yazdır(csv_çöz(""), csv_çöz("a,b\n"), csv_çöz("a,b,\n1,2,\n3,4\n"))', '[] [] [{"a": 1, "b": 2}, {"a": 3, "b": 4}]'),
    (r'yazdır(csv_çöz("a,b\n\"x \"\"y\"\"\",\"1\n2\"\n"))', r'[{"a": "x \"y\"", "b": "1\n2"}]'),
    (r'yazdır(csv_çöz("a,b,c,d,e,f\n1e5,0532,12.,.5,1_000,٣\n"))',
     '[{"a": "1e5", "b": "0532", "c": "12.", "d": ".5", "e": "1_000", "f": "٣"}]'),
]
CSV_HATALARI = [
    (r'csv_çöz("a,b\n1,2,3\n")', "CSV metninin 2. satırında 3 alan var; başlıkta 2 sütun var."),
    (r'csv_çöz("a,a\n1,2\n")', "CSV metninin başlık satırında 'a' sütunu birden çok kez geçiyor."),
    (r'csv_çöz("a,,b\n1,2,3\n")', "CSV metninin başlık satırında adı boş bir sütun var."),
    (r'csv_çöz("a,b\n\"x,1\n")', "CSV metninin 2. satırı CSV biçimine uymuyor."),
    (r'csv_çöz("a,b\n\"x\"y,1\n")', "CSV metninin 2. satırı CSV biçimine uymuyor."),
    (r'csv_çöz("a", ayraç: ",,")', "'csv_çöz' ayracı tek karakterlik bir metin olmalıdır (ör. \",\" ya da \";\")."),
    (r'csv_çöz("a", ayraç: "\"")', "'csv_çöz' ayracı tek karakterlik bir metin olmalıdır (ör. \",\" ya da \";\")."),
    ('csv_çöz(5)', "'csv_çöz' işlevi metin bekler, sayı verildi."),
    ('csv_oku(5)', "Dosya yolu bir metin olmalıdır, sayı verildi."),
]


class TestCsvVeGrafik(unittest.TestCase):
    """csv_oku / csv_çöz ve metin çubuk grafiği grafik_çiz (karar: 2026-12-05)."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_grafik(self):
        self._iki_motor(GRAFIK_KOD, cikti=GRAFIK_CIKTI)

    def test_grafik_hatalari(self):
        for kod, ileti in GRAFIK_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod, ileti=ileti)

    def test_csv_coz(self):
        for kod, cikti in CSV_DURUMLARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod + "\n", cikti=cikti)

    def test_csv_hatalari(self):
        for kod, ileti in CSV_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod + "\n", ileti=ileti)

    def test_csv_oku_dosyadan(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            def yaz(ad, veri):
                yol = os.path.join(td, ad)
                with open(yol, "wb") as f:
                    f.write(veri)
                return yol
            excel = yaz("excel.csv", "﻿sep=;\r\nürün;fiyat\r\nelma;3,5\r\n".encode("utf-8"))
            self._iki_motor(f'yazdır(csv_oku("{excel}"))\n', cikti='[{"ürün": "elma", "fiyat": 3.5}]')
            fazla = yaz("fazla.csv", b"sep=;\na;b\n1;2;3\n")
            self._iki_motor(f'csv_oku("{fazla}")\n', ileti=f"'{fazla}' dosyasının 3. satırında 3 alan var; başlıkta 2 sütun var.")
            ansi = yaz("ansi.csv", "ad;şehir\nAyşe;İzmir\n".encode("cp1254"))
            sonuc = self._iki_motor(f'csv_oku("{ansi}")\n', ileti=f"'{ansi}' dosyası okunamadı: içerik UTF-8 biçiminde değil.")
            self.assertIn("CSV UTF-8", sonuc[1][2])
            self._iki_motor(f'csv_oku("{os.path.join(td, "yok.csv")}")\n', ileti=f"'{os.path.join(td, 'yok.csv')}' dosyası bulunamadı.")
            self._iki_motor('csv_oku("a\x00b.csv")\n', ileti="'a\x00b.csv' dosyası okunamadı: metin boş karakter (NUL) içeremez.")
            aylar = yaz("aylar.csv", "ay,satış\nOcak,120\nŞubat,95\n".encode("utf-8"))
            self._iki_motor(f'veri = csv_oku("{aylar}")\ntoplamlar = {{}}\nher s içinde veri\n    toplamlar[s["ay"]] = s["satış"]\n'
                            'grafik_çiz(toplamlar, genişlik: 10)\n',
                            cikti="Ocak  │██████████ 120\nŞubat │███████▉ 95")

    def test_csv_oku_web_oyun_alaninda_kapali(self):
        from petek import web
        sonuc = web.petek_kodu_calistir('csv_oku("veri.csv")\n')
        self.assertFalse(sonuc["basarili"])
        self.assertIn("'csv_oku' işlevi web oyun alanında güvenlik nedeniyle kapalıdır.", sonuc["hata"])
        self.assertTrue(web.petek_kodu_calistir('yazdır(csv_çöz("a\\n1\\n"))\n')["basarili"])


ICINDE_ATAMA_KOD = ('s = {"a": 1}\nl = [1, 2]\nvar_mi = yanlış\nvar_mi = "a" s içinde\n'
                    'x = 0\nx = "a" s içinde ise 1 yoksa 2\nd = {}\nd["k"] = 3 l içinde değil\n'
                    'x += "z" s içinde ise 5 yoksa 10\nx -= 1 l içinde ise 1 yoksa 0\nx *= 2 l içinde ise 3 yoksa 1\n'
                    'x //= 2 l içinde ise 2 yoksa 1\nx %= 4 l içinde ise 7 yoksa 4\ny = 9\ny /= 1 l içinde ise 2 yoksa 1\n'
                    'kalıp N:\n    v = 0\nn = N()\nn.v = "a" "bal" içinde\na, b = "a" s içinde, 5 l içinde\n'
                    'l[0] = 7 l içinde değil\nyazdır(var_mi, x, d, y, n.v, a, b, l)\n')
ICINDE_ATAMA_HATALARI = [
    ('s = {"a": 1}\nx = 1\neğer x = "a" s içinde ise\n    yazdır(1)\n', "Koşulda '=' kullanılamaz."),
]


class TestAtamadaSonTakiliIcinde(unittest.TestCase):
    """Var olan hedefe atamada son takılı 'içinde' ('x = "a" s içinde', '... içinde ise ... yoksa ...', 'x += ...').
    Eskiden sözdizimi hatasıydı: satırda 'içinde' arayan tarama atama işlecinde durmuyor, hedefi 'içinde'nin öğesi sanıyordu."""

    _calistir = TestIncelemeTuru2Regresyon._calistir
    _iki_motor = TestIncelemeTuru2Regresyon._iki_motor

    def test_atama_bicimleri(self):
        self._iki_motor(ICINDE_ATAMA_KOD, cikti='doğru 3 {"k": doğru} 4.5 doğru doğru yanlış [doğru, 2]')

    def test_kosulda_esit_iletisi(self):
        for kod, ileti in ICINDE_ATAMA_HATALARI:
            with self.subTest(kod=kod):
                self._iki_motor(kod, ileti=ileti, satir=3)

    def test_ast(self):
        from petek.ayristirici import AtamaDugumu, IcindeDugumu
        coz = SozcukCozumleyici('x += "a" s içinde değil\n')
        dugum = SozdizimCozumleyici(coz.belirtecleri_al(), kaynak_kod=coz.kaynak_kod).ayristir().deyimler[0]
        self.assertIsInstance(dugum, AtamaDugumu)
        self.assertEqual((dugum.hedef.ad, dugum.islec), ("x", "+="))
        self.assertIsInstance(dugum.deger, IcindeDugumu)
        self.assertEqual((dugum.deger.eleman.deger, dugum.deger.koleksiyon.ad, dugum.deger.degil), ("a", "s", True))


class TestKiyasBulgulari(unittest.TestCase):
    """Kıyas düzeneğinin (2026-12-12) karar gerektirmeyen bulguları: --hızlı özyineleme derinliği ve derin yapıda
    yerleşik hatası (bulgu 4), Python derleyici sınırlarının Türkçe iletisi ve CLI'de derin ayrıştırma (bulgu 13)."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    def _cli(self, kod, *bayraklar):
        """Yeni süreçte çalıştırır (özyineleme sınırı bu süreçteki testlerden etkilenmesin); renksiz stdout + stderr."""
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory(prefix="petek_kiyas_") as td:
            yol = os.path.join(td, "k.bal")
            with open(yol, "w", encoding="utf-8") as fh:
                fh.write(kod)
            p = subprocess.run([sys.executable, ana, *bayraklar, yol], capture_output=True, text=True, timeout=120,
                               stdin=subprocess.DEVNULL)
        return re.sub(r"\x1b\[[0-9;]*m", "", p.stdout + p.stderr).strip()

    def test_hizli_kipte_ozyineleme_derinligi(self):
        # Eskiden --hızlı Python'un varsayılan sınırıyla yaklaşık 325 derinlikte duruyordu
        kod = "işlev f(n)\n    eğer n == 0 ise\n        döndür 0\n    döndür 1 + f(n - 1)\nyazdır(f(2000))\n"
        for bayrak in ((), ("--hızlı",)):
            with self.subTest(bayrak=bayrak):
                self.assertEqual(self._cli(kod, *bayrak), "2000")

    @unittest.skipUnless(os.name == "posix", "yığın sınırı POSIX'te ayarlanır")
    def test_sonsuz_ozyineleme_olagan_yiginda_cokmez(self):
        # Python 3.10'da (3.11'de --hızlı) 8 MB'lık yığın özyineleme sınırından önce doluyor, süreç iletisiz çöküyordu
        import resource
        import subprocess
        import tempfile
        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        def olagan_yigin():
            kati = resource.getrlimit(resource.RLIMIT_STACK)[1]
            resource.setrlimit(resource.RLIMIT_STACK, (8 << 20, kati))

        duz = "işlev f(x)\n    döndür f(x + 1)\n"
        esle = "işlev f(x)\n    döndür eşle([x + 1], f)\n"
        ari = "a = arı başlat f(1)\nyaz(a.bekle())\n"
        metot = "kalıp K\n    a = 0\n    işlev f(bu, n)\n        döndür bu.f(n + 1)\nk = K()\ndene\n    k.f(1)\nyakala e\n    yaz(e)\n"
        cok = "'f' işlevi kendini çok fazla çağırdı"
        derinlik = "'eşle' çalışırken iç içe yapı ya da çağrı derinliği sınırı aşıldı"
        surecler = []
        with tempfile.TemporaryDirectory(prefix="petek_yigin_") as td:
            for i, (kod, ileti) in enumerate(((duz + "f(1)\n", cok), (esle + "f(1)\n", ""), (duz + ari, cok), (metot, cok),
                                              ("yaz(" + "(" * 3000 + "1" + ")" * 3000 + ")\n", "iç içe"))):
                yol = os.path.join(td, f"y{i}.bal")
                with open(yol, "w", encoding="utf-8") as fh:
                    fh.write(kod)
                for bayrak in ((), ("--hızlı",)):
                    surecler.append((yol, bayrak, ileti, subprocess.Popen(
                        [sys.executable, os.path.join(kok, "ana.py"), *bayrak, yol], stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, preexec_fn=olagan_yigin)))
            for yol, bayrak, ileti, p in surecler:
                cikti = p.communicate(timeout=120)[0]
                with self.subTest(dosya=os.path.basename(yol), bayrak=bayrak):
                    self.assertGreaterEqual(p.returncode, 0, "süreç sinyalle çöktü")
                    self.assertIn(ileti, cikti)
                    if not ileti:  # hangi çağrının sınıra denk geldiği sürüme bağlı
                        self.assertTrue(cok in cikti or derinlik in cikti, cikti[-300:])

    def test_derin_yapida_yerlesik_hatasi(self):
        kod = "a = []\n1 .. 100000 arası her i için:\n    a = [a]\nyazdır(a)\n"
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                _, h = self._calistir(kod, hizli=hizli)
                self.assertEqual(h[1], "'yazdır' çalışırken iç içe yapı ya da çağrı derinliği sınırı aşıldı, program durduruldu.")
                self.assertIn("özyinelemenin durma koşulunu", h[2])
                self.assertEqual(h[3], 4)

    def test_hizli_kipte_python_derleyici_sinirlari_turkce(self):
        bloklar = "".join("    " * i + "eğer doğru ise\n" for i in range(110)) + "    " * 110 + "yazdır(1)\n"
        uzun = "yazdır(" + " + ".join(["1"] * 300) + ")\n"
        for kod, cikti, ileti in ((bloklar, "1", "çok fazla iç içe blok var"), (uzun, "300", "ifade çok uzun ya da çok iç içe")):
            with self.subTest(ileti=ileti):
                self.assertEqual(self._calistir(kod), (cikti, None))
                _, h = self._calistir(kod, hizli=True)
                self.assertIn(f"--hızlı kipinde çalıştırılamıyor: {ileti}", h[1])
                self.assertNotRegex(h[1], TestTurkceCalismaHatalari.INGILIZCE_IZ)

    def test_cli_derin_parantez(self):
        # Eskiden CLI ayrıştırmayı özyineleme sınırını yükseltmeden önce yaptığı için yaklaşık 65 parantezde tükeniyordu
        kod = "yazdır(" + "(" * 300 + "1" + ")" * 300 + ")\n"
        for bayrak in ((), ("--hızlı",)):
            with self.subTest(bayrak=bayrak):
                self.assertEqual(self._cli(kod, *bayrak), "1")

    BUYUK_TAM_SAYI_KODU = (
        'x = 2 ** 20000\n'
        'yazdır(uzunluk(metin(x)), metin(x)[0:12], x % 1000003)\n'
        f'yazdır(sayı("{"7" * 5000}") % 97, json_çöz("[" + "9" * 5000 + "]")[0] % 1000)\n'
        f'a = {"1" * 5000}\n'
        'yazdır(a % 7, uzunluk(json_metin([a])), metin(3 ** 9000)[-8:])\n'
    )

    def test_buyuk_tam_sayi_basamak_siniri_yok(self):
        # Bulgu 6 (karar 2026-12-12): Python'un 4300 basamaklık tam sayı ↔ metin sınırı Petek'e geçmez
        for bayrak in ((), ("--hızlı",)):
            with self.subTest(bayrak=bayrak):
                self.assertEqual(self._cli(self.BUYUK_TAM_SAYI_KODU, *bayrak),
                                 "6021 398027684033 959844\n73 999\n4 5002 96980001")

    COK_BUYUK_USLER = (
        ("9 ** 9 ** 9", "yaklaşık 369 milyon"), ("(-7) ** 10 ** 12", "yaklaşık 845 milyar"), ("3 ** 10 ** 14", "yaklaşık 47 trilyon"),
        ("2 ** 10 ** 40", "trilyonlarca"), ("(10 ** 400) ** 10 ** 6", "yaklaşık 400 milyon"), ("kesir(1, 3) ** -1000000000", "yaklaşık 477 milyon"),
        ("kesir(-7, 2) ** 10 ** 9", "yaklaşık 845 milyon"),
    )
    US_SINIRININ_ALTI = "yaz((-1) ** 10 ** 30, 1 ** 10 ** 30, 0 ** 10 ** 30, 2 ** 65, (-3) ** 65, kesir(1, 1) ** 10 ** 4, 2.5 ** 3)\n"

    def test_cok_buyuk_us_programi_dondurmaz(self):
        """2026-12-24: 9 ** 9 ** 9 (369 milyon basamak) dakikalarca yanıt vermeden bellek dolduruyordu; artık hesaplanmadan durur."""
        from petek.calisma import US_IPUCU
        kod = "".join(f"dene\n    x = {ifade}\nyakala h\n    yaz(h)\n" for ifade, _boy in self.COK_BUYUK_USLER)
        beklenen = "".join(f"Üs almanın sonucu çok büyük: {boy} basamaklı bir sayı.\n" for _ifade, boy in self.COK_BUYUK_USLER)
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                calistir = lambda k: TestIncelemeTuru2Regresyon._calistir(self, k, hizli=hizli)
                self.assertEqual(calistir(kod), (beklenen.strip(), None))
                self.assertEqual(calistir("x = 9 ** 9 ** 9\n")[1][2], US_IPUCU)
                self.assertEqual(calistir(self.US_SINIRININ_ALTI),
                                 ("1 1 0 36893488147419103232 -10301051460877537453973547267843 1 15.625", None))
                self.assertEqual(calistir("x = 2 ** 136279841\nyaz(x % 1000)\n"), ("552", None))  # bilinen en büyük asalın bir fazlası

    def test_web_oyun_alani_basamak_sinirini_korur(self):
        from petek import web
        if not hasattr(sys, "set_int_max_str_digits"):
            self.skipTest("Bu Python sürümünde basamak sınırı yok")
        try:
            web.basamak_sinirini_geri_koy()
            sonuc = web.petek_kodu_calistir("yazdır(uzunluk(metin(2 ** 20000)))\n")
        finally:
            sys.set_int_max_str_digits(0)
        self.assertFalse(sonuc["basarili"])
        self.assertIn("Sayı çok fazla basamak içeriyor (oyun alanında en çok 4300 basamak; "
                      "bilgisayarındaki petek komutunda bu sınır yok).", sonuc["hata"])


class TestAdOnerisiVeKalitim(unittest.TestCase):
    """Ad önerisi asıl yazımla verilir ve benzerlik Türkçe harfler katlanarak da ölçülür; yorumlayıcı, --hızlı ve
    denetleyici aynı adı önerir. 'kalıp Kedi(Hayvan):' girinti hatası yerine kalıtım olmadığını söyler."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    def test_en_yakin_aday(self):
        from petek.hata import en_yakin_aday
        vakalar = [
            ("yass", ["yaş", "yanlış", "yanlis"], "yaş"),  # 'yanlis' asıl yazım değil; 'yaş' katlanınca 'yas'
            ("cikr", ["çıkar", "cikar", "ekle"], "çıkar"),
            ("sayilr", ["sayılar", "sayı", "sayi"], "sayılar"),
            ("cikr", ["cikar"], "cikar"),  # Türkçe harfli eşi yoksa harfsiz ad kalır
            ("meyvve", ["meyve", "mevsim"], "meyve"),
            ("Merhaba", ["metin", "yazdır"], None),
        ]
        for aranan, adaylar, beklenen in vakalar:
            with self.subTest(aranan=aranan, adaylar=adaylar):
                self.assertEqual(en_yakin_aday(aranan, adaylar), beklenen)

    def test_yorumlayici_ve_hizli_ayni_adi_onerir(self):
        vakalar = [
            ("yaş = 12\nyazdır(yass)\n", "yass", "yaş"),
            ("l = [3, 1]\ncikr(l, 0)\n", "cikr", "çıkar"),
            ("sayılar = [1]\nyazdır(sayilr)\n", "sayilr", "sayılar"),
        ]
        for kod, aranan, aday in vakalar:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[2], f"'{aranan}' tanımlı değil. Bunu mu demek istedin: '{aday}'?")

    def test_denetleyici_ayni_adi_onerir(self):
        from petek.denetle import denetle_kaynak
        vakalar = [
            ("yaş = 12\nyazdır(yass)\n", "yaş"),
            ("l = [3, 1]\ncikr(l, 0)\n", "çıkar"),
            ("sayılar = [1]\nyazdır(sayilr)\n", "sayılar"),
            ("yazdır(dogr)\n", "doğru"),
        ]
        for kod, aday in vakalar:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertTrue(hatalar, kod)
                self.assertEqual(hatalar[0].ipucu, f"Bunu mu demek istedin: '{aday}'?")

    # (kod, aranan ad, önerilen ad; None: öneri yok). Değer konumunda dil sabitleri de aday, çağrı hedefinde değil
    # (çağrılamazlar); 'yok' ve kalıp dışında 'bu'/'kendisi' aday değil. İşlev içinde yereller, parametreler,
    # döngü ve küme kurucu değişkenleri, kısa işlevin dışındaki yereller (kapanış), metotta 'bu'/'kendisi',
    # alan varsayılanında önceki alanlar da aday (yorumlayıcı eskiden yalnız küresel adlara bakıyordu).
    KAPSAM_VAKALARI = [
        ("yazdır(dogr)\n", "dogr", "doğru"),
        ("x = bş\nyazdır(x)\n", "bş", "boş"),
        ("işlev f():\n    döndür yanls\nf()\n", "yanls", "yanlış"),
        ("dogr(5)\n", "dogr", "doğrula"),
        ("yazdır(yk)\n", "yk", None),
        ("yazdır(kendis)\n", "kendis", None),
        ("işlev f(meyveler):\n    yazdır(meyvler)\nf([1])\n", "meyvler", "meyveler"),
        ("işlev f():\n    sayilar = [1]\n    yazdır(sayilr)\nf()\n", "sayilr", "sayilar"),
        ("işlev f(l):\n    her eleman içinde l\n        yazdır(eleman)\n    yazdır(elemn)\nf([1])\n", "elemn", "eleman"),
        ("işlev f(l, esik):\n    yazdır([x her x için l eğer x > esk])\nf([1], 0)\n", "esk", "esik"),
        ("işlev f(carpan):\n    kat = y => y * carpn\n    yazdır(kat(2))\nf(3)\n", "carpn", "carpan"),
        ("işlev uygula(g, deger):\n    döndür g(deger)\nişlev f(carpan):\n    yazdır(uygula(y => y * carpn, 2))\nf(3)\n",
         "carpn", "carpan"),
        ("işlev f(n):\n    kare = y => y * y\n    yazdır(kre(n))\nf(3)\n", "kre", "kare"),
        ("kalıp K:\n    a = 1\n    işlev f():\n        yazdır(kendis.a)\nK().f()\n", "kendis", "kendisi"),
        ("kalıp K:\n    a = 1\n    işlev f(deger):\n        yazdır(dger)\nK().f(2)\n", "dger", "deger"),
        ("kalıp K:\n    uzunluk_ = 3\n    alan = uzunlk_ + 1\nK()\n", "uzunlk_", "uzunluk_"),
    ]

    def test_kapsamdaki_adlar_ve_dil_sabitleri_onerilir(self):
        for kod, aranan, aday in self.KAPSAM_VAKALARI:
            beklenen = (f"'{aranan}' tanımlı değil. Bunu mu demek istedin: '{aday}'?" if aday else
                        f'Bunu metin olarak yazmak istediysen tırnak içine al: "{aranan}"')
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[2], beklenen)

    def test_denetleyici_kapsamdaki_adlari_ve_dil_sabitlerini_onerir(self):
        from petek.denetle import denetle_kaynak
        for kod, aranan, aday in self.KAPSAM_VAKALARI:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertTrue(hatalar, kod)
                self.assertIn(f"'{aranan}'", hatalar[0].mesaj)
                self.assertEqual(hatalar[0].ipucu, f"Bunu mu demek istedin: '{aday}'?" if aday else
                                 f'Bunu metin olarak yazmak istediysen tırnak içine al: "{aranan}"')

    KALITIM = "Petek'te kalıtım yok: bir kalıp başka bir kalıptan türetilemez."
    PARANTEZ = "Kalıp adından sonra parantez gelmez; alanlar kalıbın içinde yazılır."

    def test_kalip_adindan_sonra_parantez(self):
        vakalar = [
            ('kalıp Hayvan:\n    ad = ""\n\nkalıp Kedi(Hayvan):\n    ses = "miyav"\n', 4, 11, self.KALITIM,
             "Parantezi kaldır: 'kalıp Kedi:'. Hayvan gerekiyorsa onu bir alan olarak ekle: hayvan = Hayvan()"),
            ("hücre Kedi(modul.Hayvan, Evcil)\n    x = 1\n", 1, 11, self.KALITIM,
             "Parantezi kaldır: 'hücre Kedi:'. modul.Hayvan gerekiyorsa onu bir alan olarak ekle: "
             "hayvan = modul.Hayvan()"),
            ("kalıp Nokta(x, y):\n    boş\n", 1, 12, self.PARANTEZ,
             "Parantezi kaldır: 'kalıp Nokta:'. Alanları kalıbın içinde, her birini ayrı satırda varsayılan "
             "değeriyle yaz: x = boş"),
            ("kalıp Nokta():\n    x = 0\n", 1, 12, self.PARANTEZ,
             "Parantezi kaldır: 'kalıp Nokta:'. Alanları kalıbın içinde, her birini ayrı satırda varsayılan "
             "değeriyle yaz."),
        ]
        for kod, satir, sutun, ileti, ipucu in vakalar:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertEqual(hata, ("SozdizimHatasi", ileti, ipucu, satir, sutun))

    def test_sistem_kipinde_alan_turuyle_onerilir(self):
        from petek.denetle import denetle_kaynak
        vakalar = [
            ("# kip: sistem\nkalıp Kutu[T](Taban):\n    değer: T\n", self.KALITIM,
             "Parantezi kaldır: 'kalıp Kutu[T]:'. Taban gerekiyorsa onu bir alan olarak ekle: taban: Taban"),
            ("# kip: sistem\nkalıp Nokta(x: tam32):\n    y: tam32\n", self.PARANTEZ,
             "Parantezi kaldır: 'kalıp Nokta:'. Alanları kalıbın içinde, her birini ayrı satırda türüyle yaz "
             "(örn. x: tam32)."),
        ]
        for kod, ileti, ipucu in vakalar:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual((hatalar[0].mesaj, hatalar[0].ipucu, hatalar[0].satir), (ileti, ipucu, 2))

    def test_gecerli_kaliplar_etkilenmez(self):
        kod = 'kalıp Kedi:\n    ses = "miyav"\n\nkalıp Kutu\n    x = 1\nyazdır(Kedi().ses, Kutu(x: 2).x)\n'
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("miyav 2", None))


class TestYeniTurkceEkler(unittest.TestCase):
    """Sıra (:inci), üleştirme (:şer), nitelik (:li) ve yokluk (:siz) ekleri."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    ORNEK_KOD = (
        'yazdır(ek(0, "inci"), ek(1, "inci"), ek(2, "inci"), ek(3, "inci"), ek(4, "inci"), ek(5, "inci"))\n'
        'yazdır(ek(6, "inci"), ek(7, "inci"), ek(8, "inci"), ek(9, "inci"), ek(10, "inci"), ek(20, "inci"))\n'
        'yazdır(ek(50, "nci"), ek(60, "ncı"), ek(70, "ncu"), ek(80, "ncü"), ek(90, "ıncı"), ek(100, "üncü"))\n'
        'yazdır(ek("orta", "inci"), ek("dört", "üncü"), ek("son", "inci"), ek("saat", "inci"), ek("Mehmet", "inci"))\n'
        'yazdır(ek(kesir(3, 4), "inci"), "{2:inci}", "{6:inci}", "{9:uncu}")\n'
        'yazdır(ek(1, "er"), ek(2, "şer"), ek(3, "er"), ek(6, "şar"), ek(7, "şer"), ek(10, "ar"), ek(20, "ser"), ek(100, "sar"))\n'
        'yazdır(ek("bir", "er"), ek("iki", "er"), ek("dört", "er"), ek("altı", "er"), "{2:şer}", "{3:şer}")\n'
        'yazdır(ek("Ankara", "lı"), ek("İstanbul", "lu"), ek("İzmir", "li"), ek("Bursa", "lı"), ek("Göl", "lü"))\n'
        'yazdır(ek("Ankara", "sız"), ek("İzmir", "siz"), ek("tuz", "suz"), ek("alkol", "süz"), ek("kalp", "li"))\n'
        'yazdır(ek("kitap", "lı"), ek("renk", "siz"), ek(2, "li"), ek(3, "lü"), ek(0, "sız"), ek(4, "lü"))\n'
        'yazdır("{2:li}", "{3:siz}", "{\'Ankara\':li}", "{\'İstanbul\':siz}")\n'
        'yazdır(ek("", "inci"), ek("", "şer"), ek("", "li"), ek("", "siz"))\n'
    )

    BEKLENEN = "\n".join([
        "0'ıncı 1'inci 2'nci 3'üncü 4'üncü 5'inci",
        "6'ncı 7'nci 8'inci 9'uncu 10'uncu 20'nci",
        "50'nci 60'ıncı 70'inci 80'inci 90'ıncı 100'üncü",
        "ortancı dördüncü sonuncu saatinci Mehmet'inci",
        "3/4'üncü 2'nci 6'ncı 9'uncu",
        "1'er 2'şer 3'er 6'şar 7'şer 10'ar 20'şer 100'er",
        "birer ikişer dörder altışar 2'şer 3'er",
        "Ankaralı İstanbullu İzmirli Bursalı Göllü",
        "Ankarasız İzmirsiz tuzsuz alkolsüz kalpli",
        "kitaplı renksiz 2'li 3'lü 0'sız 4'lü",
        "2'li 3'süz Ankaralı İstanbulsuz",
        "nci şer li siz",
    ])

    def test_yeni_ekler_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_taninmayan_ek_ipucu_guncel(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                _, hata = self._calistir('yazdır(ek(5, "xyz"))\n', hizli=hizli)
                self.assertEqual(hata[0], "CalismaZamaniHatasi")
                self.assertEqual(hata[2], "Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz")


class TestEkTurkceKurallari(unittest.TestCase):
    """ek() ve "{x:ek}" Türkçe kuralları: tek heceliler, sert ünsüz kümeleri, -iyet, ünlü düşmesi, kısaltmalar,
    özel adlarda çokluk eki. Aynı tablo tarayıcı motorunda (test_ogretici_motor) ve derlenmiş programda
    (test_derleme) da sınanır; beklenenler TDK yazımıdır."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    TABLO = [
        # Tek heceliler çoğunlukla yumuşamaz
        ("hap", "ı", "hapı"), ("tüp", "ü", "tüpü"), ("kat", "ı", "katı"), ("not", "u", "notu"), ("kek", "i", "keki"),
        ("göç", "ü", "göçü"), ("iç", "e", "içe"), ("üç", "ün", "üçün"), ("top", "a", "topa"), ("tank", "ı", "tankı"),
        ("park", "a", "parka"), ("link", "in", "linkin"), ("kamp", "ı", "kampı"), ("test", "i", "testi"),
        ("kart", "ı", "kartı"),
        # Yumuşayan tek heceliler (liste)
        ("kap", "ı", "kabı"), ("dip", "e", "dibe"), ("uç", "u", "ucu"), ("güç", "ün", "gücün"), ("tat", "ı", "tadı"),
        ("gök", "e", "göğe"), ("renk", "i", "rengi"), ("yurt", "a", "yurda"), ("dört", "ün", "dördün"),
        ("kalp", "i", "kalbi"), ("grup", "u", "grubu"), ("blok", "a", "bloğa"),
        # Çok heceliler varsayılan olarak yumuşar
        ("kitap", "ı", "kitabı"), ("ağaç", "a", "ağaca"), ("çocuk", "un", "çocuğun"), ("kanat", "ı", "kanadı"),
        ("umut", "u", "umudu"), ("kilit", "i", "kilidi"), ("ahenk", "i", "ahengi"), ("yoğurt", "u", "yoğurdu"),
        ("sevinç", "i", "sevinci"), ("müzik", "i", "müziği"), ("kulüp", "e", "kulübe"),
        # Yumuşamayan çok heceliler: liste, -iyet/-iyat, sert ünsüzden sonra
        ("bilet", "i", "bileti"), ("internet", "e", "internete"), ("robot", "u", "robotu"), ("anıt", "ın", "anıtın"),
        ("cumhuriyet", "i", "cumhuriyeti"), ("edebiyat", "ı", "edebiyatı"), ("ticaret", "e", "ticarete"),
        ("ittifak", "ı", "ittifakı"), ("tebrik", "i", "tebriki"), ("turist", "i", "turisti"), ("hukuk", "u", "hukuku"),
        # İnce ünlülü ek alan alıntılar
        ("saat", "i", "saati"), ("seyahat", "e", "seyahate"), ("terminal", "i", "terminali"),
        ("protokol", "ün", "protokolün"), ("vaat", "i", "vaadi"), ("kalp", "e", "kalbe"),
        # Ünlü düşmesi yalnız ünlüyle başlayan çekim eklerinde ve cins adlarda
        ("isim", "i", "ismi"), ("şehir", "e", "şehre"), ("burun", "un", "burnun"), ("ağız", "ı", "ağzı"),
        ("metin", "i", "metni"), ("kayıt", "ı", "kaydı"), ("vakit", "i", "vakti"), ("kayıp", "ı", "kaybı"),
        ("büyük şehir", "i", "büyük şehri"), ("şehir", "de", "şehirde"), ("isim", "ler", "isimler"),
        ("isim", "le", "isimle"), ("Emir", "i", "Emir'i"),
        # Sayı adları: sıra ve üleştirme
        ("üç", "üncü", "üçüncü"), ("kırk", "ıncı", "kırkıncı"), ("dört", "er", "dörder"), ("üç", "er", "üçer"),
        ("kırk", "ar", "kırkar"),
        # Özel adlar: çekim ekinde kesme, yapım ve çokluk ekinde kesmesiz
        ("Zeynep", "i", "Zeynep'i"), ("Tokat", "a", "Tokat'a"), ("Ahmet", "ler", "Ahmetler"),
        ("Isparta", "lar", "Ispartalar"), ("Ankara", "lı", "Ankaralı"), ("Isparta", "da", "Isparta'da"),
        # Sayılarda her ek kesmeyle
        (3, "ler", "3'ler"), (1990, "lar", "1990'lar"), (4, "üncü", "4'üncü"), (40, "ar", "40'ar"),
        # Kısaltmalar: hep kesme; harf harf okunanlarda ek son harfin adına uyar
        ("TDK", "e", "TDK'ye"), ("TDK", "in", "TDK'nin"), ("TDK", "de", "TDK'de"), ("PTT", "i", "PTT'yi"),
        ("ABD", "e", "ABD'ye"), ("ABD", "li", "ABD'li"), ("AB", "in", "AB'nin"), ("AKP", "de", "AKP'de"),
        ("STK", "ler", "STK'ler"), ("B", "i", "B'yi"), ("X", "de", "X'te"), ("Q", "in", "Q'nün"),
        ("NATO", "e", "NATO'ya"), ("NATO", "in", "NATO'nun"), ("TÜBİTAK", "a", "TÜBİTAK'a"), ("ODTÜ", "e", "ODTÜ'ye"),
        ("MEB", "e", "MEB'e"), ("TÜRK", "e", "TÜRK'e"), ("AŞK", "ı", "AŞK'ı"),
    ]

    ORNEK_KOD = "".join(f'yazdır(ek({chr(34) + d + chr(34) if isinstance(d, str) else d}, "{e}"))\n' for d, e, _ in TABLO)
    BEKLENEN = "\n".join(b for _, _, b in TABLO)

    def test_yerlesik_ek_tablosu(self):
        from petek.yerlesik import yerlesik_ek
        for deger, ek_adi, beklenen in self.TABLO:
            with self.subTest(deger=deger, ek=ek_adi):
                self.assertEqual(yerlesik_ek(deger, ek_adi), beklenen)

    def test_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_metin_ici_ek_ayni_kurallar(self):
        kod = 'x = "şehir"\ny = "TDK"\nz = "Ahmet"\nyazdır("{x:e} {y:in} {z:ler} {x:i}")\n'
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("şehre TDK'nin Ahmetler şehri", None))

    def test_tablolar_tutarli(self):
        from petek import yerlesik as y
        self.assertFalse(y._YUMUSAMAYAN_KELIMELER & y._YUMUSAYAN_TEK_HECELILER)
        for k in y._YUMUSAMAYAN_KELIMELER:
            self.assertGreaterEqual(y._hece_sayisi(k), 2, k)
            self.assertIn(k[-1], "pçtk", k)
        for k in y._YUMUSAYAN_TEK_HECELILER:
            self.assertEqual(y._hece_sayisi(k), 1, k)
            self.assertIn(k[-1], "pçtk", k)
        for k in y._UNLU_DUSUREN_KELIMELER:
            self.assertIn(k[-2], y._TUM_UNLULER, k)
            self.assertNotIn(k[-1], y._TUM_UNLULER, k)
        for c in y._SOZCUK_SONU_UNSUZ_CIFTLERI:
            self.assertEqual(len(c), 2, c)
            self.assertFalse(set(c) & set(y._TUM_UNLULER), c)


class TestOrtaklikCagrisi(unittest.TestCase):
    """Ölçüt ve alan ortaklığı çağrısı: <ad>_daş / _deş / _taş / _teş."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    ORNEK_KOD = (
        'kalıp Kutu:\n'
        '    ton = ""\n'
        '    boy = 0\n'
        '    işlev ağırlık_daş(bu, x):\n'
        '        döndür "metot:" + metin(x)\n'
        '\n'
        'kalıp Baska:\n'
        '    ton = ""\n'
        '\n'
        'kalıp Tonsuz:\n'
        '    kod = 0\n'
        '\n'
        'k1 = Kutu("mavi", 10)\n'
        'k2 = Kutu("mavi", 20)\n'
        'k3 = Kutu("yeşil", 10)\n'
        'b1 = Baska("mavi")\n'
        'r1 = Tonsuz(1)\n'
        'yazdır(k1.ton_daş(k2), k1.ton_deş(k2, b1), k1.ton_taş(k2, k3), k1.ton_tes(k3, r1))\n'
        'yazdır(k1.boy_das(k3), k1.boy_des(k2), k1.ağırlık_daş(5))\n'
        '\n'
        'işlev arkadaş(a, b):\n'
        '    döndür a + b\n'
        'işlev yoldaş(x):\n'
        '    döndür x * 2\n'
        'işlev boy_taş(a, b):\n'
        '    döndür "kullanıcı"\n'
        'yazdır(arkadaş(3, 4), yoldaş(5), boy_taş(k1, k2), k1.boy_taş(k2))\n'
        '\n'
        'yazdır(uzunluk_daş("elma", "erik", "ayva"), uzunluk_deş("elma", "nar"))\n'
        'yazdır("elma".uzunluk_das("erik", "ayva"), "elma".uzunluk_tes("nar"))\n'
        'yazdır(uzunluk_daş([1, 2], [3, 4], "ab"), uzunluk_daş([1], [2, 3]))\n'
        '\n'
        'sayac = 0\n'
        'işlev olc(x):\n'
        '    sayac += 1\n'
        '    döndür x % 3\n'
        'yazdır(olc_daş(1, 4, 7), sayac)\n'
        'sayac = 0\n'
        'yazdır(olc_daş(1, 2, 7), sayac)\n'
        '\n'
        'adli_sayac = 0\n'
        'işlev bolen_ver():\n'
        '    adli_sayac += 1\n'
        '    döndür 3\n'
        'işlev kalan_olc(x, bolen = 2):\n'
        '    döndür x % bolen\n'
        'yazdır(kalan_olc_daş(4, 7, 10, bolen: bolen_ver()), adli_sayac)\n'
        'yazdır(yuvarla_daş(1.234, 1.231, 1.2349, basamak: 2), 1.234.yuvarla_das(1.239, basamak: 2))\n'
        '\n'
        's1 = {"ton": "mavi", "a": "1"}\n'
        's2 = {"ton": "mavi", "b": "2"}\n'
        'yazdır(s1.uzunluk_daş(s2))\n'
        'dene\n'
        '    yazdır(s1.ton_daş(s2))\n'
        'yakala h\n'
        '    yazdır("sozluk:", h)\n'
        'dene\n'
        '    yazdır(k1.ton_daş(k2, s1))\n'
        'yakala h\n'
        '    yazdır("alan_sozluk:", h)\n'
        'dene\n'
        '    yazdır(k1.ton_daş(r1))\n'
        'yakala h\n'
        '    yazdır("alan_yok:", h)\n'
        'işlev aynen(x):\n'
        '    döndür x\n'
        'yazdır(aynen_daş(uzunluk_daş("ab", "cd"), uzunluk_daş("x", "y")))\n'
    )

    BEKLENEN = "\n".join([
        "doğru doğru yanlış yanlış",
        "doğru yanlış metot:5",
        "7 10 kullanıcı kullanıcı",
        "doğru yanlış",
        "doğru yanlış",
        "doğru yanlış",
        "doğru 3",
        "yanlış 2",
        "doğru 1",
        "doğru yanlış",
        "doğru",
        'sozluk: Sözlükte nokta erişimi desteklenmiyor; s1["ton_daş"](...) yaz.',
        'alan_sozluk: Sözlükte nokta erişimi desteklenmiyor; sözlük["ton"] yaz.',
        "alan_yok: 'Tonsuz' nesnesinde 'ton' adında bir özellik veya metot bulunamadı.",
        "doğru",
    ])

    def test_ortaklik_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_ortaklik_hata_vakalari(self):
        vakalar = [
            ('uzunluk_daş("tek")\n', "en az 2"),
            ('"tek".uzunluk_daş()\n', "en az 2"),
            ('kalıp K:\n    x = 1\nk = K(1)\nk.x_daş()\n', "en az 1"),
            ('kalıp K:\n    x = 1\nk = K(1)\nk.x_daş(k, ekstra: 1)\n', "adlı argüman kullanılamaz"),
            ('x = 5\nx_daş(1, 2)\n', "tanımlanmamış"),
        ]
        for kod, parca in vakalar:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "CalismaZamaniHatasi")
                    self.assertIn(parca, hata[1])

    def test_ortaklik_kapanis_ve_degisken_islev(self):
        kod = (
            'işlev uret(k):\n'
            '    f = x => x % k\n'
            '    döndür (a, b) => f_daş(a, b)\n'
            'g = uret(4)\n'
            'yazdır(g(5, 9), g(5, 6))\n'
        )
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("doğru yanlış", None))


class TestEgitimOlmazsa(unittest.TestCase):
    """Eğitim kipinde tek satır hata ele alma: ifade olmazsa ..."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    ORNEK_KOD = (
        'yan = 0\n'
        'işlev artir():\n'
        '    yan += 1\n'
        '    döndür 99\n'
        '\n'
        'yazdır(sayı("42") olmazsa artir(), yan)\n'
        'yazdır(sayı("abc") olmazsa artir(), yan)\n'
        'yazdır((10 // 0) olmazsa -1, [1, 2][5] olmazsa 0)\n'
        'yazdır((10 // 0) olmazsa (sayı("x") olmazsa 7))\n'
        'yazdır((10 // 0) olmazsa boş boşsa 55)\n'
        '\n'
        'h = "dis"\n'
        'r1 = metin(10 // 0) olmazsa h => "yak:" + h\n'
        'yazdır(r1, h)\n'
        'r2 = metin(sayı("12")) olmazsa h => "hata:" + h\n'
        'yazdır(r2)\n'
        '\n'
        'işlev ikile(s):\n'
        '    n = sayı(s) olmazsa döndür\n'
        '    döndür n * 2\n'
        'yazdır(ikile("21"), ikile("bozuk"))\n'
        '\n'
        'işlev toplam_gecerli(dizi):\n'
        '    t = 0\n'
        '    her s içinde dizi:\n'
        '        n = sayı(s) olmazsa 0\n'
        '        t += n\n'
        '    döndür t\n'
        'yazdır(toplam_gecerli(["10", "x", "25", "y", "5"]))\n'
        '\n'
        'işlev ic_ice_dondur(s):\n'
        '    dene\n'
        '        a = (sayı(s) olmazsa döndür) olmazsa 999\n'
        '        döndür a + 1\n'
        '    yakala e\n'
        '        döndür -1\n'
        'yazdır(ic_ice_dondur("5"), ic_ice_dondur("nope"))\n'
        '\n'
        'kisa = s => (sayı(s) olmazsa döndür) + 10\n'
        'yazdır(kisa("7"), kisa("abc"))\n'
        '\n'
        'kapanis_h = metin(10 // 0) olmazsa err => (() => "kap:" + err)()\n'
        'yazdır(kapanis_h)\n'
    )

    BEKLENEN = "\n".join([
        "42 0",
        "99 1",
        "-1 0",
        "7",
        "55",
        "yak:Sıfıra bölme hatası. dis",
        "12",
        "42 boş",
        "40",
        "6 boş",
        "17 boş",
        "kap:Sıfıra bölme hatası.",
    ])

    def test_egitim_olmazsa_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_olmazsa_dondur_ust_duzey_hata(self):
        for kod in ('x = sayı("abc") olmazsa döndür\n', 'x = 1 olmazsa döndür\n'):
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "CalismaZamaniHatasi")
                    self.assertIn("yalnızca işlev içinde", hata[1])

    def test_olmazsa_denetim_akisi_yakalamaz(self):
        kod = (
            'işlev erken():\n'
            '    döndür 42\n'
            'işlev dene_akis():\n'
            '    s = 0\n'
            '    1 .. 5 arası her i için:\n'
            '        eğer i == 3 ise:\n'
            '            kır\n'
            '        s += (i olmazsa 0)\n'
            '    döndür s\n'
            'yazdır(dene_akis())\n'
        )
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("3", None))


class TestCagriSonuEkleri(unittest.TestCase):
    """Çağrı sonu ekleri: )ıp ailesi (ıp/ip/up/üp/yıp/yip/yup/yüp) ve )ince(...)."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    ORNEK_KOD = (
        '# Ek adları anahtar kelime değildir; değişken/işlev adı olarak serbest\n'
        'ıp = 10\n'
        'yip = 20\n'
        'ince = 30\n'
        'unca = 40\n'
        'yazdır(ıp + yip + ince + unca)\n'
        '\n'
        '# 1) )ıp / )ip / )up / )üp / )yıp / )yip / )yup / )yüp: alıcı ve ilk konumsal argüman bir kez hesaplanır\n'
        'alici_sayac = 0\n'
        'kalıp Sepet:\n'
        '    toplam = 0\n'
        '    işlev ekle_puan(bu, x):\n'
        '        bu.toplam += x\n'
        '        döndür 999\n'
        'işlev sepet_ver():\n'
        '    alici_sayac += 1\n'
        '    döndür Sepet(1)\n'
        's = sepet_ver().ekle_puan(4)ıp.ekle_puan(5)ip\n'
        'yazdır(s.toplam, alici_sayac)\n'
        '\n'
        'l = [1, 2].ekle(3)yip.ekle(4)yüp.ekle(5)up\n'
        'yazdır(l)\n'
        '\n'
        'arg_sayac = 0\n'
        'işlev uret_sayi():\n'
        '    arg_sayac += 1\n'
        '    döndür 7\n'
        'işlev logla(x, etiket = "ok"):\n'
        '    yazdır("log:", etiket, x)\n'
        '    döndür 0\n'
        'v = logla(uret_sayi(), etiket: "test")yıp\n'
        'yazdır(v, arg_sayac)\n'
        '\n'
        'son = [10, 20] -> ekle(30)yup -> ekle(40)üp -> toplam\n'
        'yazdır(son)\n'
        '\n'
        '# 2) )ince(...) ve tüm ünlü/ASCII biçimleri + kısa devre\n'
        'yan_etki = 0\n'
        'işlev selamla(ad):\n'
        '    yan_etki += 1\n'
        '    döndür "Merhaba " + ad\n'
        'işlev kullanici_bul(id):\n'
        '    eğer id == 1 ise:\n'
        '        döndür "Ada"\n'
        '    döndür boş\n'
        'işlev sayi_bul(k):\n'
        '    eğer k > 0 ise:\n'
        '        döndür k * 3\n'
        '    döndür boş\n'
        'yazdır(kullanici_bul(1)unca(selamla), yan_etki)\n'
        'yazdır(kullanici_bul(9)unca(selamla), yan_etki)\n'
        'yazdır(sayi_bul(4)unca(x => x * 2) boşsa 0, sayi_bul(-1)ınca(x => x * 2) boşsa 0)\n'
        'yazdır(sayi_bul(2)ince(x => x + 1), sayi_bul(2)ünce(x => x + 2))\n'
        'yazdır(sayi_bul(2)yınca(x => x + 3), sayi_bul(2)yince(x => x + 4))\n'
        'yazdır(sayi_bul(2)yunca(x => x + 5), sayi_bul(2)yünce(x => x + 6))\n'
        'yazdır(sayi_bul(2)inca(x => x + 7), sayi_bul(2)yinca(x => x + 8))\n'
        'yazdır(1 -> kullanici_bul()unca(selamla), (9 -> kullanici_bul()ince(selamla)) boşsa "yok")\n'
        'işlev her_zaman_bos():\n'
        '    döndür boş\n'
        'işlev patlat():\n'
        '    döndür x => 1 / 0\n'
        'yazdır(her_zaman_bos()ince(patlat()))\n'
    )

    BEKLENEN = "\n".join([
        "100",
        "10 1",
        "[1, 2, 3, 4, 5]",
        "log: test 7",
        "7 1",
        "100",
        "Merhaba Ada 1",
        "boş 1",
        "24 0",
        "7 8",
        "9 10",
        "11 12",
        "13 14",
        "Merhaba Ada yok",
        "boş",
    ])

    def test_cagri_sonu_ekleri_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_cagri_sonu_ekleri_sozdizimi_ve_calisma_hatalari(self):
        sozdizim_vakalari = [
            ('f(1)ıp(2)\n', "parantezli argüman almaz"),
            ('f(1)yüp()\n', "parantezli argüman almaz"),
            ('f(1)ince (g)\n', "boşluksuz '('"),
            ('f(1)ince()\n', "işleyici ifadesi bekleniyordu"),
            ('f(1)ince(a, b)\n', "tek bir işleyici ifadesi alır"),
            ('f(1)ma(doğru)ip\n', "birden fazla çağrı sonu eki"),
            ('f(1)ma(doğru)ince(g)\n', "birden fazla çağrı sonu eki"),
            ('f(1)ince(g)ma(doğru)\n', "birden fazla çağrı sonu eki"),
            ('f(1)ince(g)up\n', "birden fazla çağrı sonu eki"),
            ('f(1)ince(g)ince(h)\n', "birden fazla çağrı sonu eki"),
        ]
        for kod, parca in sozdizim_vakalari:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "SozdizimHatasi")
                    self.assertIn(parca, hata[1])

        calisma_vakalari = [
            ('işlev bos_is():\n    döndür 1\nbos_is()ıp\n', "en az bir alıcı veya konumsal argüman"),
            ('işlev adli_is(a = 1):\n    döndür a\nadli_is(a: 2)yip\n', "en az bir alıcı veya konumsal argüman"),
        ]
        for kod, parca in calisma_vakalari:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "CalismaZamaniHatasi")
                    self.assertIn(parca, hata[1])


    def test_eski_akis_ekleri_hedefli_hata_ve_unlu_uyumlu_oneri(self):
        """')arak' ailesinin yerine '-ıp' geldi: eski yazım, çağrının adından ünlü uyumlu öneriyle reddedilir."""
        vakalar = [
            ("l = [1].ekle(2)yerek\n", "yerek", "'ekle(...)yerek' yerine 'ekle(...)yip' yaz."),
            ("l = sırala([2, 1])yarak\n", "yarak", "'sırala(...)yarak' yerine 'sırala(...)yıp' yaz."),
            ("l = [1]\nl.ekle(2)arak\n", "arak", "'ekle(...)arak' yerine 'ekle(...)yip' yaz."),
            ("işlev kur(a):\n    döndür a\nk = kur([1])arak\n", "arak", "'kur(...)arak' yerine 'kur(...)up' yaz."),
            ("işlev böl(a):\n    döndür a\nk = böl([1])erek\n", "erek", "'böl(...)erek' yerine 'böl(...)üp' yaz."),
            ("işlev oku(a):\n    döndür a\nk = oku([1])yarak\n", "yarak", "'oku(...)yarak' yerine 'oku(...)yup' yaz."),
            ("işlev al(a):\n    döndür a\nk = al([1])arak\n", "arak", "'al(...)arak' yerine 'al(...)ıp' yaz."),
            ("işlev sil(a):\n    döndür a\nk = sil([1])erek\n", "erek", "'sil(...)erek' yerine 'sil(...)ip' yaz."),
            ("işlev f2(a):\n    döndür a\nk = f2([1])erek\n", "erek", "Çağrının adının son ünlüsüne göre ')ıp', ')ip', ')up' ya da ')üp' yaz; ad ünlüyle bitiyorsa başına 'y' gelir: 'ekle(x)yip', 'kur()up'."),
        ]
        for kod, eski, ipucu in vakalar:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "SozdizimHatasi")
                    self.assertEqual(hata[1], f"'){eski}' çağrı sonu eki artık yok; yerine '-ıp' eki kullanılır (ıp/ip/up/üp, ünlüden sonra yıp/yip/yup/yüp).")
                    self.assertEqual(hata[2], ipucu)
                    satir = kod.rstrip("\n").split("\n")[-1]
                    self.assertEqual((hata[3], hata[4]), (kod.count("\n"), satir.index(")" + eski) + 2))
        # Bitişik olmayan ya da çağrı sonunda olmayan eski ek adları dokunulmadan kalır: değişken adı olarak serbest
        self.assertEqual(self._calistir("arak = 1\nerek = arak + 1\nyazdır([arak, erek])\n"), ("[1, 2]", None))


class TestYabanciSozdizimiIpuclari(unittest.TestCase):
    """Başka dillerden gelen yazımlar için hedefli sözcük/sözdizimi hata iletileri ve yanlış alarm yokluğu."""

    @staticmethod
    def _ayristir_hatasi(kod):
        try:
            sc = SozcukCozumleyici(kod, dosya_adi="<test>")
            belirtecler = sc.belirtecleri_al()
            SozdizimCozumleyici(belirtecler, dosya_adi="<test>", kaynak_kod=kod).ayristir()
            return None
        except PetekHatasi as e:
            return (type(e).__name__, e.mesaj, e.ipucu or "")

    def test_hedefli_yabanci_sozdizimi_hatalari(self):
        vakalar = [
            ("yazdır(0xFF)\n", "SozcukHatasi", "onaltılık sayı sabiti ('0xFF')", "Onluk tabanda yaz: 255"),
            ("yazdır(0b1010)\n", "SozcukHatasi", "ikili sayı sabiti ('0b1010')", "Onluk tabanda yaz: 10"),
            ("yazdır(0o17)\n", "SozcukHatasi", "sekizli sayı sabiti ('0o17')", "Onluk tabanda yaz: 15"),
            ("yazdır(0xGG)\n", "SozcukHatasi", "onaltılık sayı sabiti ('0xGG')", "onluk tabanda yazılır"),
            ('yazdır("{x:.2f}")\n', "SozdizimHatasi", "biçim belirteci (':.2f')", "biçimle(x, basamak: 2)"),
            ('yazdır("{x:04d}")\n', "SozdizimHatasi", "biçim belirteci (':04d')", "biçimle(x"),
            ('yazdır("{ad:>10}")\n', "SozdizimHatasi", "biçim belirteci (':>10')", "biçimle(ad"),
            ('yazdır("{x:,.2f}")\n', "SozdizimHatasi", "biçim belirteci (':,.2f')", "biçimle(x"),
            ("işlev topla(*sayılar):\n    döndür sayılar\n", "SozdizimHatasi", "değişken sayıda argüman ('*sayılar')", "dizi parametresi"),
            ("işlev ayar(**sec):\n    döndür sec\n", "SozdizimHatasi", "değişken sayıda argüman ('**sec')", "sözlük parametresi"),
            ("f = (*a) => a\n", "SozdizimHatasi", "değişken sayıda argüman ('*a')", "dizi parametresi"),
        ]
        for kod, tur, mesaj_p, ipucu_p in vakalar:
            with self.subTest(kod=kod):
                h = self._ayristir_hatasi(kod)
                self.assertIsNotNone(h, f"Hata bekleniyordu: {kod!r}")
                self.assertEqual(h[0], tur)
                self.assertIn(mesaj_p, h[1])
                self.assertIn(ipucu_p, h[2])

    def test_yanlis_alarm_yok_json_ve_gecerli_yazimlar(self):
        # JSON metnindeki {"x": 1} biçim belirteci sanılmamalı, yine '{{' ipucu vermeli
        h = self._ayristir_hatasi('v = json_çöz("{\\"x\\": 1}")\n')
        self.assertIsNotNone(h)
        self.assertIn("{{", h[2])
        # Geçerli yazımlar sorunsuz ayrışmalı
        for kod in (
            'yazdır("", \'\', 0, 1\'er, 2\'şer, "{2:inci}", "{ad:den}", l[1:3], {"a": 1})\n',
            'yazdır("{{x:.2f}}", "\\{x:.2f\\}")\n',
        ):
            with self.subTest(kod=kod):
                self.assertIsNone(self._ayristir_hatasi(kod))


class TestKalipYapisalEsitlik(unittest.TestCase):
    """Kalıp örneklerinde yapısal eşitlik ve değiştirilebilir kalıpların anahtar/küme elemanı olamaması."""

    ORNEK_KOD = (
        'kalıp Nokta:\n    x = 0\n    y = 0\n'
        'kalıp Baska:\n    x = 0\n    y = 0\n'
        'kalıp Cizgi:\n    bas = Nokta(0, 0)\n    bit = Nokta(1, 1)\n'
        'kalıp BosK:\n    boş\n'
        'kalıp Ops:\n    a = 1\n    işlev kur(bu, bayrak):\n        eğer bayrak ise\n            bu.ek = 42\n'
        'kalıp Dugum:\n    deger = 0\n    sonraki = boş\n'
        'kalıp Kutu:\n    etiket = ""\n    liste = []\n    sozluk = {}\n'
        'p1 = Nokta(1, 2)\np2 = Nokta(1, 2)\np3 = Nokta(1, 3)\n'
        'yazdır(p1 == p2, p1 != p2, p1 == p3, p1 != p3)\n'
        'yazdır(Nokta(1, 2) == Baska(1, 2), Nokta(1, 2) == boş, BosK() == BosK())\n'
        'yazdır(Cizgi(Nokta(1, 2), Nokta(3, 4)) == Cizgi(Nokta(1, 2), Nokta(3, 4)))\n'
        'yazdır(Cizgi(Nokta(1, 2), Nokta(3, 4)) == Cizgi(Nokta(1, 2), Nokta(3, 5)))\n'
        'yazdır(Ops(doğru) == Ops(doğru), Ops(yanlış) == Ops(yanlış), Ops(doğru) == Ops(yanlış))\n'
        'd1 = Dugum(1, Dugum(2, boş))\nd2 = Dugum(1, Dugum(2, boş))\nd3 = Dugum(1, Dugum(3, boş))\n'
        'yazdır(d1 == d2, d1 == d3)\n'
        'k1 = Kutu("a", [1, 2], {"k": 3})\nk2 = Kutu("a", [1, 2], {"k": 3})\nk3 = Kutu("a", [1, 9], {"k": 3})\n'
        'yazdır(k1 == k2, k1 == k3)\n'
        'yazdır([Nokta(1, 2), Nokta(3, 4)] == [Nokta(1, 2), Nokta(3, 4)])\n'
        'yazdır(Nokta(1, 2) içinde [Nokta(1, 2), Nokta(3, 4)], Nokta(9, 9) içinde [Nokta(1, 2)])\n'
        'yazdır(uzunluk(tekil([p1, p2, p3, p1])), say([p1, p2, p3], Nokta(1, 2)))\n'
        'p1 değerine göre:\n    Nokta(1, 3) ise yazdır("uc")\n    Nokta(1, 2) ise yazdır("iki")\n    değilse yazdır("yok")\n'
        'dongu = Dugum(7, boş)\ndongu.sonraki = dongu\nyazdır(dongu == dongu)\n'
    )

    BEKLENEN = "\n".join([
        "doğru yanlış yanlış doğru",
        "yanlış yanlış doğru",
        "doğru",
        "yanlış",
        "doğru doğru yanlış",
        "doğru yanlış",
        "doğru yanlış",
        "doğru",
        "doğru yanlış",
        "2 2",
        "iki",
        "doğru",
    ])

    _calistir = TestIncelemeTuru2Regresyon._calistir

    def test_kalip_yapisal_esitlik_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_kalip_sozluk_ve_kume_anahtari_olamaz(self):
        vakalar = [
            ('kalıp N:\n    x = 1\ns = {N(1): 10}\n', "Sözlük anahtarı olarak"),
            ('kalıp N:\n    x = 1\nk = {N(1)}\n', "Kümeye hücre<N> türünde eleman eklenemez"),
        ]
        for kod, parca in vakalar:
            for hizli in (False, True):
                with self.subTest(kod=kod, hizli=hizli):
                    _, hata = self._calistir(kod, hizli=hizli)
                    self.assertIsNotNone(hata)
                    self.assertEqual(hata[0], "CalismaZamaniHatasi")
                    self.assertIn(parca, hata[1])


class TestAlUcluSozlukKurucuBilimsel(unittest.TestCase):
    """al(), çok satırlı üç tırnaklı metin, sözlük kurucu ve bilimsel gösterim sabiti testleri."""

    ORNEK_KOD = (
        's = {"a": 1, "b": boş}\n'
        'yazdır(al(s, "a"), al(s, "c"), al(s, "c", 0), al(s, "b", 99), s.al("a", -1), s.al("yok") boşsa 7)\n'
        'yazdır(al(s, "yok", varsayılan: 42), al(s, anahtar: "a", varsayilan: 0))\n'
        'sayilar = {1: "bir"}\n'
        'yazdır(al(sayilar, 1.0, "yok"), al({}, "x", 5), al({"a": 1}, 5, 0))\n'
        'ad = "Petek"\n'
        'm1 = """birinci\nikinci "{ad}" satır"""\n'
        "m2 = '''tek\n'tırnak'\n{ad:de}'''\n"
        'm3 = """satır\\\nbirleşir"""\n'
        'm4 = """"""\n'
        'yazdır(m1)\n'
        'yazdır(m2)\n'
        'yazdır(m3, uzunluk(m4))\n'
        'k1 = {k: k * k her k için 1 .. 4 arası}\n'
        'k2 = {k: k * 10 her k için 1 .. 5 arası eğer k % 2 == 1}\n'
        'k3 = {1 .. 3 arası her x için x: x + 100}\n'
        'k4 = {["a", "bb", "a"] içindeki her w için w: uzunluk(w)}\n'
        'k5 = {["a", "bb", "ccc"] içindeki her w için eğer uzunluk(w) >= 2 ise w: uzunluk(w)}\n'
        'k6 = {k: s[k] her k için s içinde}\n'
        'k7 = {h: h + "!" her h için "arı" içinde}\n'
        'yazdır(k1)\n'
        'yazdır(k2)\n'
        'yazdır(k3)\n'
        'yazdır(k4)\n'
        'yazdır(k5)\n'
        'yazdır(k6)\n'
        'yazdır(k7)\n'
        'yazdır(1e3 + 1, 2.5e-3, 1E+5, 1_000e-2, 1e1_0, -2.5e-3, 1e-9)\n'
        'yazdır(1e3 == 1000, tür(1e3), 2.5e-3 + kesir(1, 2))\n'
    )

    BEKLENEN = "\n".join([
        "1 boş 0 boş 1 7",
        "42 1",
        "bir 5 0",
        'birinci\nikinci "Petek" satır',
        "tek\n'tırnak'\nPetek'te",
        "satırbirleşir 0",
        "{1: 1, 2: 4, 3: 9, 4: 16}",
        "{1: 10, 3: 30, 5: 50}",
        "{1: 101, 2: 102, 3: 103}",
        '{"a": 1, "bb": 2}',
        '{"bb": 2, "ccc": 3}',
        '{"a": 1, "b": boş}',
        '{"a": "a!", "r": "r!", "ı": "ı!"}',
        "1001 0.0025 100000 10 10000000000 -0.0025 0.000000001",
        "doğru sayı 0.5025",
    ])

    _calistir = TestIncelemeTuru2Regresyon._calistir

    def test_yorumlayici_ve_hizli(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(self.ORNEK_KOD, hizli=hizli), (self.BEKLENEN, None))

    def test_al_hatalar_ve_kuyruk_korunur(self):
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                _, h1 = self._calistir('al([1, 2], 0)\n', hizli=hizli)
                self.assertIsNotNone(h1)
                self.assertEqual(h1[0], "CalismaZamaniHatasi")
                self.assertIn("İlk argüman sözlük olmalı", h1[1])

                _, h2 = self._calistir('al({"a": 1}, [1])\n', hizli=hizli)
                self.assertIsNotNone(h2)
                self.assertEqual(h2[0], "CalismaZamaniHatasi")
                self.assertIn("Sözlük anahtarı olarak dizi türü kullanılamaz", h2[1])

                # Petek kuyruğunun kendi .al() metodu gölgelenmez
                cikti, h3 = self._calistir('k = petek_kuyruğu()\nk.koy(7)\nyazdır(k.al())\n', hizli=hizli)
                self.assertIsNone(h3)
                self.assertEqual(cikti, "7")

    def test_sozluk_kurucu_kapsam_ve_hatalar(self):
        kod = (
            'x = 99\n'
            's = {x: x * 2 her x için 1 .. 3 arası}\n'
            'yazdır(x, s)\n'
        )
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("99 {1: 2, 2: 4, 3: 6}", None))
                _, h = self._calistir('s = {[x]: x her x için [1] içinde}\n', hizli=hizli)
                self.assertIsNotNone(h)
                self.assertIn("Sözlük anahtarı olarak dizi türü kullanılamaz", h[1])

    def test_uclu_tirnak_kapanmamis_kip_ve_kabuk(self):
        from petek.belirtec import kip_belirle
        from petek.kabuk import blok_derinligi, _acik_metin_veya_yorum_mu
        # Üç tırnak içindeki '# kip: sistem' kip bildirimi sayılmaz
        kod = 'm = """satır\n# kip: sistem\nbitiş"""\nyazdır(uzunluk(m))\n'
        self.assertEqual(kip_belirle(kod), ("eğitim", 0))
        # Kapatılmamış üç tırnak hata verir ve kabukta devam satırı ister
        acik = 'm = """merhaba\ndünya'
        self.assertEqual(blok_derinligi(acik), 1)
        self.assertTrue(_acik_metin_veya_yorum_mu(acik))
        _, h = self._calistir(acik + '\n', hizli=False)
        self.assertIsNotNone(h)
        self.assertEqual(h[0], "SozcukHatasi")
        self.assertIn("Kapatılmamış çok satırlı metin", h[1])
        # Çok satırlı metin içindeki hatalı biçim ifadesi doğru satırı bildirir
        _, h_ic = self._calistir('m = """ilk\n  {1 + @}\n"""\n', hizli=False)
        self.assertIsNotNone(h_ic)
        self.assertEqual(h_ic[0], "SozcukHatasi")

    def test_bilimsel_bozuk_alt_cizgi(self):
        _, h = self._calistir('x = 1e2_\n', hizli=False)
        self.assertIsNotNone(h)
        self.assertEqual(h[0], "SozcukHatasi")
        self.assertIn("'_' yalnızca iki rakam arasında", h[1])

    def test_denetle_ve_lsp_destegi(self):
        from petek.denetle import denetle_kaynak
        from petek.lsp import PetekDilSunucusu
        hatalar, _ = denetle_kaynak(self.ORNEK_KOD, dosya_adi="t.bal")
        self.assertEqual(hatalar, [], [str(h) for h in hatalar])
        sunucu = PetekDilSunucusu()
        uri = "file:///t.bal"
        kod = 's = {k: k * 2 her k için 1 .. 3 arası}\nyazdır(al(s, 1, 0), 1e3)\n'
        sunucu.belgeler[uri] = kod
        sunucu.ast_onbellegi[uri] = sunucu._belge_ast_al(uri)
        hover = sunucu.textDocument_hover({"textDocument": {"uri": uri}, "position": {"line": 1, "character": 8}})
        self.assertIsNotNone(hover)
        self.assertIn("al(", hover["contents"]["value"])

    def test_sistem_kipi_dondurulmus_sozluk_kurucu_dort_katmanda_red(self):
        from petek.denetle import denetle_kaynak
        from petek.yorumlayici import SistemYorumlayici
        from petek.c_arka_uc import CUretici
        from petek.asm_arka_uc import AsmUretici
        kod = '# kip: sistem\nişlev ana() tam32 döndürür:\n    değişken s: sözlük[tam64, tam64] = {k: k * 2 her k için 1 .. 3 arası}\n    döndür 0\nana()\n'
        hatalar, _, ast = denetle_kaynak(kod, dosya_adi="sis_sk.bal", ast_dondur=True)
        self.assertTrue(any("sözlük kurucu" in h.mesaj.lower() for h in hatalar), [h.mesaj for h in hatalar])
        with self.assertRaises(Exception) as cm_y:
            SistemYorumlayici(kaynak_kod=kod).yorumla(ast)
        self.assertIn("sözlük kurucu", str(cm_y.exception).lower())
        with self.assertRaises(Exception) as cm_c:
            CUretici().uret(ast)
        self.assertIn("sözlük kurucu", str(cm_c.exception).lower())
        with self.assertRaises(Exception) as cm_a:
            AsmUretici().uret(ast)
        self.assertIn("sözlük kurucu", str(cm_a.exception).lower())
        # Sistem kipindeki 2 argümanlı al(s, k) olduğu gibi korunur (3 argüman reddedilir)
        sis_al_ok = '# kip: sistem\nişlev ana() tam32 döndürür:\n    değişken s: sözlük[metin, tam32] = {"a": 5}\n    değişken v: belki tam32 = al(s, "a")\n    döndür v boşsa 0\n'
        hatalar_ok, _ = denetle_kaynak(sis_al_ok, dosya_adi="sis_al.bal")
        self.assertEqual(hatalar_ok, [])
        sis_al_3 = '# kip: sistem\nişlev ana() tam32 döndürür:\n    değişken s: sözlük[metin, tam32] = {"a": 5}\n    değişken v: belki tam32 = al(s, "a", 0)\n    döndür 0\n'
        hatalar_3, _ = denetle_kaynak(sis_al_3, dosya_adi="sis_al3.bal")
        self.assertTrue(len(hatalar_3) > 0)



class TestYorumlayiciSaglamlik(unittest.TestCase):
    """Çağrı yolu ve sınır düzeltmeleri: iş parçacığına özel işlev derinliği, görselleştirici çıktısı,
    dış ortam ve kovanda kısıtlar, indeks + çağrı, eğitim kipinde genel tanım, PETEK_HATA_AYIKLA."""

    def _ast(self, kod, dosya_adi="<test>"):
        coz = SozcukCozumleyici(kod, dosya_adi=dosya_adi)
        return coz.kaynak_kod, SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi=dosya_adi, kaynak_kod=coz.kaynak_kod).ayristir()

    def test_ari_islev_icindeyken_ust_duzey_olmazsa_dondur(self):
        """İşlev içinde bekleyen arı, ana iş parçacığının 'üst düzey' olduğunu değiştirmez (derinlik iş parçacığına özel)."""
        kod = (
            "işlev uyuyan():\n    bekle(0.3)\n"
            "a = arı başlat uyuyan()\n"
            "bekle(0.05)\n"
            'x = sayı("abc") olmazsa döndür\n'
        )
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al(kod)
        self.assertIn("'olmazsa döndür' yalnızca işlev içinde kullanılabilir.", ctx.exception.mesaj)
        # İşlev içinde arı çalışırken de 'olmazsa döndür' işlevden döner
        kod2 = (
            "işlev uyuyan():\n    bekle(0.2)\n"
            "işlev oku(m):\n    x = sayı(m) olmazsa döndür\n    döndür x + 1\n"
            "a = arı başlat uyuyan()\n"
            'yazdır(oku("abc"), oku("41"))\n'
        )
        self.assertEqual(calistir_ve_cikti_al(kod2), "boş 42")

    def test_izle_ciktisi_en_son_yazilani_gosterir(self):
        """Görselleştirici adımının konsolu 4000 karakteri aşınca baştan değil sondan kesilir."""
        from petek.yorumlayici import IZLE_CIKTI_SINIRI
        kod = '1 .. 120 arası her i için:\n    yazdır("satır", i, "-" * 40)\n'
        kaynak, ast = self._ast(kod)
        f = io.StringIO()
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=kaynak, izle_kaydi=True, cikti_okuyucu=f.getvalue)
        with redirect_stdout(f):
            y.yorumla(ast)
        son = y.izle_adimlari[-1]["cikti"]
        self.assertEqual(len(son), IZLE_CIKTI_SINIRI)
        self.assertTrue(son.startswith("…"))
        self.assertIn("satır 119 ", son)
        self.assertIn(son[1:], f.getvalue())

    def test_dis_ortam_guvenli_modda_kisitlanir(self):
        """Dışarıdan verilen ortam da güvenli kipte kısıtlanır (yerleşikler kök ortamda olsa bile)."""
        from petek.yorumlayici import Ortam
        from petek.yerlesik import varsayilan_ortami_olustur
        kok = Ortam()
        for ad, deger in varsayilan_ortami_olustur().items():
            kok.tanimla(ad, deger)
        kaynak, ast = self._ast('dosya_oku("x.txt")\n')
        y = Yorumlayici(dosya_adi="<test>", kaynak_kod=kaynak, ortam=Ortam(ebeveyn=kok), guvenli_mod=True)
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            y.yorumla(ast)
        self.assertIn("güvenlik", ctx.exception.mesaj)

    def test_kovan_ana_programin_sure_sinirini_paylasir(self):
        """'kullan' ile yüklenen kovan ana programın süre sınırıyla durur."""
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "uzun.bal"), "w", encoding="utf-8") as f:
                f.write("t = 0\n1 .. 2000000 arası her i için:\n    t += i\n")
            ana_yol = os.path.join(td, "ana.bal")
            with open(ana_yol, "w", encoding="utf-8") as f:
                f.write('kullan "uzun.bal"\nyazdır("bitti")\n')
            kaynak, ast = self._ast('kullan "uzun.bal"\nyazdır("bitti")\n', dosya_adi=ana_yol)
            y = Yorumlayici(dosya_adi=ana_yol, kaynak_kod=kaynak, zaman_siniri=0.2)
            bas = time.monotonic()
            with redirect_stdout(io.StringIO()), self.assertRaises(ZamanAsimiHatasi):
                y.yorumla(ast)
            self.assertLess(time.monotonic() - bas, 2.0)

    def test_indeks_sonrasi_cagri(self):
        """Eğitim kipinde 'ad[i](...)' her zaman indeks + çağrıdır; işlev indekslenince açık hata."""
        kod = (
            "islevler = [(x) => x + 1, (x) => x * 2]\n"
            "i = 1\n"
            "yazdır(islevler[i](5))\n"
            's = {"a": (x) => x - 1}\n'
            'yazdır(s["a"](5), islevler[0](5))\n'
        )
        self.assertEqual(calistir_ve_cikti_al(kod), "10\n4 6")
        with self.assertRaises(CalismaZamaniHatasi) as ctx:
            calistir_ve_cikti_al("işlev f(x):\n    döndür x * 3\ni = 0\nyazdır(f[i](5))\n")
        self.assertIn("işlev türünde indeks erişimi yapılamaz.", ctx.exception.mesaj)

    def test_egitim_kipinde_genel_tanim_sozdizimi_hatasi(self):
        """'kalıp Kutu[T]:' ve 'işlev kimlik[T](x):' yalnız sistem kipindedir; eğitim kipinde açık sözdizimi hatası."""
        vakalar = (
            ("kalıp Kutu[T]:\n    deger = 0\n", "Tür parametreli (genel) kalıp yalnız sistem kipinde yazılır.",
             "Köşeli ayraçları kaldır: 'kalıp Kutu:'"),
            ("işlev kimlik[T](x):\n    döndür x\n", "Tür parametreli (genel) işlev yalnız sistem kipinde yazılır.",
             "Köşeli ayraçları kaldır: 'işlev kimlik(...)'"),
        )
        for kod, mesaj, ipucu in vakalar:
            with self.subTest(kod=kod):
                with self.assertRaises(SozdizimHatasi) as ctx:
                    calistir_ve_cikti_al(kod)
                self.assertEqual(ctx.exception.mesaj, mesaj)
                self.assertEqual((ctx.exception.satir, ctx.exception.sutun), (1, kod.index("[") + 1))
                self.assertIn(ipucu, ctx.exception.ipucu)
        # Sistem kipinde genel tanım ve genel çağrı (tür argümanı) ayrıştırılmaya devam eder
        _, ast = self._ast("# kip: sistem\nişlev kimlik[T](x: T) T döndürür:\n    döndür x\nyazdır(kimlik[tam32](7))\n")
        self.assertEqual(ast.deyimler[0].tur_parametreleri, ["T"])
        cagri = ast.deyimler[1].ifade.argumanlar[0]
        self.assertEqual(type(cagri).__name__, "IslevCagrisiDugumu")
        self.assertEqual(len(cagri.tur_argumanlari), 1)

    def test_hata_ayikla_ic_hatanin_python_dokumunu_gosterir(self):
        """PETEK_HATA_AYIKLA=1: Türkçe iletiye çevrilmiş iç hatanın altındaki Python dökümü stderr'e yazılır."""
        import subprocess
        import tempfile
        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        betik = (
            "import sys\n"
            f"sys.path.insert(0, {kok!r})\n"
            "import ana\n"
            "import petek.yerlesik as y, petek.yorumlayici as yr\n"
            "asil = y.varsayilan_ortami_olustur\n"
            "def bozuk():\n    return {}['iç_anahtar']\n"
            "def yeni():\n    d = asil(); d['bozuk'] = bozuk; return d\n"
            "yr.varsayilan_ortami_olustur = yeni\n"
            "sys.exit(ana.main([sys.argv[1]]))\n"
        )
        with tempfile.TemporaryDirectory() as td:
            bal = os.path.join(td, "bozuk.bal")
            with open(bal, "w", encoding="utf-8") as f:
                f.write('yazdır("önce")\nbozuk()\n')
            for ayikla in (False, True):
                ortam = dict(os.environ, NO_COLOR="1")
                ortam.pop("PETEK_HATA_AYIKLA", None)
                if ayikla:
                    ortam["PETEK_HATA_AYIKLA"] = "1"
                with self.subTest(ayikla=ayikla):
                    r = subprocess.run([sys.executable, "-c", betik, bal], capture_output=True, text=True, env=ortam, timeout=60)
                    self.assertEqual(r.returncode, 1)
                    # Programın çıktısı standart çıktıda, hata iletisi standart hatada
                    self.assertEqual(r.stdout, "önce\n")
                    self.assertIn("Anahtar bulunamadı: 'iç_anahtar'.", r.stderr)
                    if ayikla:
                        self.assertIn("[PETEK_HATA_AYIKLA]", r.stderr)
                        self.assertIn("KeyError: 'iç_anahtar'", r.stderr)
                        self.assertIn("in bozuk", r.stderr)
                    else:
                        self.assertNotIn("Traceback", r.stderr)


class TestDeneIcHatayiYakalamaz(unittest.TestCase):
    """'dene' ve 'olmazsa' tanınmayan iç hatayı ('Beklenmeyen iç hata') yakalamaz, program durur (hata.ic_hata_mi):
    yorumlayıcının kendi hatası kullanıcının yakala bloğunda kaybolmasın. Petek'in çalışma hataları ve Türkçeye
    çevrilen bilinen hatalar yakalanmaya devam eder. Yorumlayıcı ve --hızlı aynı; tarayıcı motoru (yalnız PHata) ve
    derlenmiş program (yalnız Petek tuzakları) zaten böyleydi."""

    # Python'un kendi iç hataları İngilizce iletilidir; Türkçe iletili istisna Petek'in açık iletisi sayılır (bilinen)
    BETIK = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import ana\n"
        "import petek.yerlesik as y, petek.yorumlayici as yr, petek.cevirici as cv\n"
        "asil = y.varsayilan_ortami_olustur\n"
        "def bozuk():\n    raise AssertionError('unexpected state')\n"
        "def bilinen():\n    return 1 / 0\n"
        "def yeni():\n    d = asil(); d['bozuk'] = bozuk; d['bilinen'] = bilinen; return d\n"
        "yr.varsayilan_ortami_olustur = yeni\n"
        "cv.varsayilan_ortami_olustur = yeni\n"
        "sys.exit(ana.main(sys.argv[2:]))\n"
    )
    # Her biçim: HATA() yerine bozuk() program durur, bilinen() yakalanır
    PROGRAMLAR = {
        "dene": 'dene\n    HATA()\nyakala h\n    yazdır("YAKALANDI", h)\n',
        "aksilik": 'dene\n    HATA()\naksilik olursa a\n    yazdır("YAKALANDI", a)\n',
        "olmazsa_varsayilan": 'x = HATA() olmazsa "yedek"\nyazdır("YAKALANDI", x)\n',
        "olmazsa_yakala": 'x = HATA() olmazsa h => h\nyazdır("YAKALANDI", x)\n',
        "olmazsa_dondur": 'işlev f()\n    HATA() olmazsa döndür\n    döndür 1\nyazdır("YAKALANDI", f())\n',
        "ari": 'işlev isci()\n    HATA()\na = arı başlat isci()\ndene\n    a.bekle()\nyakala h\n    yazdır("YAKALANDI", h)\n',
        "kovan": 'dene\n    kullan "hatali_kovan"\nyakala h\n    yazdır("YAKALANDI", h)\n',
    }

    def test_ic_hata_siniflandirmasi(self):
        import decimal
        import json
        from petek.hata import ic_hata_mi, ic_hata_isaretle, istisna_turkce
        for e in (AssertionError("x"), StopIteration(), RuntimeError("cannot join current thread"), SystemError("s")):
            with self.subTest(e=repr(e)):
                self.assertTrue(ic_hata_mi(e))
                self.assertTrue(istisna_turkce(e).startswith("Beklenmeyen iç hata ("))
        bilinenler = (
            ZeroDivisionError("d"), KeyError("k"), IndexError("i"), TypeError("t"), ValueError("v"), AttributeError("a"),
            OSError(2, "No such file", "a.txt"), RecursionError(), MemoryError(), NameError("n"),
            UnboundLocalError("u"), NotImplementedError(), decimal.InvalidOperation(), OverflowError("o"),
            json.JSONDecodeError("m", "x", 0), RuntimeError("dictionary changed size during iteration"),
            RuntimeError("Bu yapı henüz desteklenmiyor"), CalismaZamaniHatasi("m"), DogrulamaHatasi("m"),
        )
        for e in bilinenler:
            with self.subTest(e=repr(e)):
                self.assertFalse(ic_hata_mi(e))
        h = ic_hata_isaretle(CalismaZamaniHatasi("Beklenmeyen iç hata (AssertionError)."), AssertionError())
        self.assertTrue(ic_hata_mi(h))
        self.assertFalse(ic_hata_mi(ic_hata_isaretle(CalismaZamaniHatasi("m"), ZeroDivisionError())))

    def test_dene_ve_olmazsa_ic_hatada_programi_durdurur(self):
        import subprocess
        import tempfile
        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory() as td:
            betik = os.path.join(td, "calistir.py")
            with open(betik, "w", encoding="utf-8") as f:
                f.write(self.BETIK)
            ortam = dict(os.environ, NO_COLOR="1")
            ortam.pop("PETEK_HATA_AYIKLA", None)
            for islev, yakalanir in (("bozuk", False), ("bilinen", True)):
                with open(os.path.join(td, "hatali_kovan.bal"), "w", encoding="utf-8") as f:
                    f.write(f'yazdır("kovan")\n{islev}()\n')
                for ad, kod in self.PROGRAMLAR.items():
                    bal = os.path.join(td, f"{ad}.bal")
                    with open(bal, "w", encoding="utf-8") as f:
                        f.write(kod.replace("HATA", islev))
                    for kip in ((), ("--hızlı",)):
                        with self.subTest(islev=islev, bicim=ad, kip=" ".join(kip) or "yorumlayıcı"):
                            r = subprocess.run([sys.executable, betik, kok, *kip, bal], capture_output=True,
                                               text=True, env=ortam, cwd=td, timeout=60)
                            if yakalanir:
                                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                                self.assertIn("YAKALANDI", r.stdout)
                                if ad not in ("olmazsa_varsayilan", "olmazsa_dondur"):
                                    self.assertIn("Sıfıra bölme hatası", r.stdout)
                            else:
                                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                                self.assertNotIn("YAKALANDI", r.stdout)
                                # Hata iletisi standart hataya yazılır
                                self.assertIn("Beklenmeyen iç hata (AssertionError: unexpected state).", r.stderr)
                                self.assertNotIn("Beklenmeyen iç hata", r.stdout)
                                self.assertNotIn("Traceback", r.stderr)


class TestHataAkisiVeCikisKodu(unittest.TestCase):
    """Hata iletileri standart hataya (stderr) yazılır; programın çıktısı standart çıktıda kalır, yönlendirilen çıktı
    hata iletisiyle karışmaz (ileti, standart çıktı boşaltıldıktan sonra yazılır). Ctrl+C ile durdurulan program
    130 ile çıkar. Yorumlayıcı ve --hızlı aynı."""

    KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def _ortam(self):
        ortam = dict(os.environ, NO_COLOR="1", PYTHONUNBUFFERED="1")
        ortam.pop("PETEK_HATA_AYIKLA", None)
        return ortam

    def test_hata_iletisi_standart_hataya(self):
        import subprocess
        import tempfile
        vakalar = (
            ("calisma", 'yazdır("önce")\nyazdır(1 / 0)\n', "önce\n", "Sıfıra bölme hatası"),
            ("tanimsiz", 'yazdır("önce")\nyazdır(tanımsız)\n', "önce\n", "'tanımsız' adında"),
            ("dogrula", 'yazdır("önce")\ndoğrula(1 == 2, "olmadı")\n', "önce\n", "olmadı"),
            ("sozdizim", 'yazdır("önce"\n', "", "Sözdizim Hatası"),
        )
        with tempfile.TemporaryDirectory() as td:
            for ad, kod, cikti, parca in vakalar:
                bal = os.path.join(td, f"{ad}.bal")
                with open(bal, "w", encoding="utf-8") as f:
                    f.write(kod)
                for kip in ((), ("--hızlı",)):
                    with self.subTest(vaka=ad, kip=" ".join(kip) or "yorumlayıcı"):
                        r = subprocess.run([sys.executable, os.path.join(self.KOK, "ana.py"), *kip, bal],
                                           capture_output=True, text=True, env=self._ortam(), cwd=td, timeout=60,
                                           stdin=subprocess.DEVNULL)
                        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                        self.assertEqual(r.stdout, cikti)
                        self.assertIn(parca, r.stderr)
                        self.assertIn(f"{ad}.bal - Satır", r.stderr)
            # Sistem kipi denetim reddi ve bulunamayan dosya da standart hataya
            bal = os.path.join(td, "sistem.bal")
            with open(bal, "w", encoding="utf-8") as f:
                f.write('# kip: sistem\ndeğişken x: tam32 = "a"\n')
            for argumanlar, parca in (([bal], "Denetim Hatası"), (["--hızlı", bal], "yalnızca yorumlayıcıyla"),
                                      ([os.path.join(td, "yok.bal")], "dosyası bulunamadı")):
                with self.subTest(argumanlar=argumanlar[:-1], parca=parca):
                    r = subprocess.run([sys.executable, os.path.join(self.KOK, "ana.py"), *argumanlar],
                                       capture_output=True, text=True, env=self._ortam(), cwd=td, timeout=60,
                                       stdin=subprocess.DEVNULL)
                    self.assertEqual((r.returncode, r.stdout), (1, ""))
                    self.assertIn(parca, r.stderr)

    @unittest.skipIf(os.name != "posix", "SIGINT gönderimi POSIX'e özgü")
    def test_ctrl_c_130_ile_cikar(self):
        import signal
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            bal = os.path.join(td, "dongu.bal")
            with open(bal, "w", encoding="utf-8") as f:
                f.write('yazdır("başladı")\niken doğru:\n    bekle(0.05)\n')
            for kip in ((), ("--hızlı",)):
                with self.subTest(kip=" ".join(kip) or "yorumlayıcı"):
                    p = subprocess.Popen([sys.executable, os.path.join(self.KOK, "ana.py"), *kip, bal],
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                         text=True, env=self._ortam(), cwd=td)
                    try:
                        self.assertEqual(p.stdout.readline(), "başladı\n")
                        p.send_signal(signal.SIGINT)
                        cikti, hata = p.communicate(timeout=30)
                    finally:
                        if p.poll() is None:
                            p.kill()
                            p.communicate()
                    self.assertEqual(p.returncode, 130, hata)
                    self.assertEqual(cikti, "")
                    self.assertIn("[Durduruldu]", hata)


class TestKurucuAdlariVeNitelikOnerisi(unittest.TestCase):
    """Kurucu adları yalnız 'kur', 'başlat', 'baslat' (bir kalıpta yalnız biri; 'oluştur', '__kur__' sıradan metot) ve
    kalıpta olmayan özellik/metot için 'Bunu mu demek istedin: ...?' önerisi."""

    _calistir = TestIncelemeTuru2Regresyon._calistir

    def test_iki_kurucu_sozdizimi_hatasi(self):
        vakalar = [
            ("kalıp K:\n    işlev kur(x):\n        bu.a = x\n    işlev başlat(x):\n        bu.a = x\n", "kur", "başlat", 4),
            ("kalıp K:\n    işlev baslat():\n        bu.a = 1\n    a = 0\n    işlev kur():\n        bu.a = 2\n", "baslat", "kur", 5),
            ("kalıp K:\n    işlev başlat():\n        bu.a = 1\n    işlev baslat():\n        bu.a = 2\n", "başlat", "baslat", 4),
        ]
        for kod, ilk, ikinci, satir in vakalar:
            with self.subTest(kod=kod):
                with self.assertRaises(SozdizimHatasi) as bag:
                    SozdizimCozumleyici(SozcukCozumleyici(kod).belirtecleri_al(), kaynak_kod=kod).ayristir()
                h = bag.exception
                self.assertEqual(h.mesaj, f"Bir kalıbın tek kurucusu olur: '{ilk}' ve '{ikinci}' birlikte tanımlanamaz.")
                self.assertEqual(h.ipucu, f"Kurucuyu tek metotta topla: '{ikinci}' metodunun işini '{ilk}' içine taşı "
                                          f"ya da ona başka bir ad ver.")
                self.assertEqual(h.satir, satir)
        # Sistem kipinde 'başlat' sıradan metottur: 'kur' ile birlikte yazılabilir
        kod = ("# kip: sistem\nkalıp K:\n    n: tam32 = 0\n    işlev kur(n: tam32):\n        bu.n = n\n"
               "    işlev başlat():\n        bu.n = 1\n")
        SozdizimCozumleyici(SozcukCozumleyici(kod).belirtecleri_al(), kaynak_kod=kod).ayristir()

    def test_eski_kurucu_adlari_siradan_metot(self):
        kod = ("kalıp F:\n    sayı = 0\n    işlev oluştur():\n        döndür bu.sayı * 2\n    işlev __kur__():\n"
               "        döndür 7\n    işlev olustur():\n        döndür 1\nf = F(5)\nyazdır(f.sayı, f.oluştur(), f.__kur__(), f.olustur())\n")
        for hizli in (False, True):
            with self.subTest(hizli=hizli):
                self.assertEqual(self._calistir(kod, hizli=hizli), ("5 10 7 1", None))

    def test_nitelik_onerisi(self):
        kod = 'kalıp Kisi:\n    ad = ""\n    yaş = 1\n    işlev selam():\n        döndür "selam"\nk = Kisi()\n'
        vakalar = [
            ("yazdır(k.yass)\n", "yass", "Bunu mu demek istedin: 'yaş'? "),
            ("yazdır(k.selm())\n", "selm", "Bunu mu demek istedin: 'selam'? "),
            ("yazdır(k.zzzz)\n", "zzzz", ""),
        ]
        for ek, ad, oneri in vakalar:
            for hizli in (False, True):
                with self.subTest(ek=ek, hizli=hizli):
                    _, hata = self._calistir(kod + ek, hizli=hizli)
                    self.assertEqual(hata[1], f"'Kisi' nesnesinde '{ad}' adında bir özellik veya metot bulunamadı.")
                    self.assertEqual(hata[2], f'{oneri}Mevcut özellikler: ["ad", "yaş", "selam"]')


class TestYakalaDegiskeniYerel(unittest.TestCase):
    """'yakala h' hata değişkeni bloğa yereldir ('olmazsa h =>' gibi): yorumlayıcıda ayrı kapsam (YakalaOrtami),
    denetleyicide blok boyunca tanım. Dört motorun birebirliği test_cevirici / test_derleme / test_ogretici_motor'da."""

    def test_yorumlayicida_kapsam_uyarisi_yalniz_dis_degiskene(self):
        kod = ('h = 1\nsayac = 0\nişlev f()\n    dene\n        x = 1 / 0\n    yakala h\n        h = "a"\n'
               '        sayac = 5\n    döndür h\nyazdır(f(), h, sayac)\n')
        cikti, uyari = io.StringIO(), io.StringIO()
        coz = SozcukCozumleyici(kod, dosya_adi="<test>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
        with redirect_stdout(cikti):
            Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod, uyari_akisi=uyari).yorumla(ast)
        self.assertEqual(cikti.getvalue(), "1 1 5\n")
        # Yalnız dıştaki 'sayac'a atama uyarılır; bloğun kendi 'h'sine atama uyarılmaz
        self.assertIn("'sayac' işlevin dışında tanımlı", uyari.getvalue())
        self.assertNotIn("'h' işlevin dışında tanımlı", uyari.getvalue())

    def test_denetleyici(self):
        from petek.denetle import denetle_kaynak
        kod = ('sabit s = 1\ndene\n    x = sayı("a")\nyakala s\n    s = s + "!"\n    yeni = 1\nyazdır(yeni, s)\n'
               'işlev f()\n    dene\n        x = 1\n    yakala m\n        m += "?"\n    yazdır(m)\nf()\n')
        hatalar, _notlar = denetle_kaynak(kod)
        # Sabiti gölgeleyen hata değişkeni ve ona atama hata değil; bloktan sonra 'm' tanımsız
        self.assertEqual([(h.satir, h.mesaj) for h in hatalar],
                         [(13, "'m' adında bir değişken ya da işlev tanımlanmamış.")])


class TestVeriYiginiParcalari(unittest.TestCase):
    """CPython 3.11+ çerçeveleri 16 KB'lık veri yığını parçalarında tutar; özyineleme bir parça sınırında gidip geldikçe
    parça her geçişte yeniden eşleniyordu (fib(27) iki kat yavaş). Program deyimleri ve arılar büyük bir parçada çalışır."""

    SALINIM_KODU = (
        "işlev in_çık(n)\n"
        "    eğer n == 0 ise\n"
        "        döndür 0\n"
        "    döndür in_çık(n - 1) + 1\n"
        "değişken t = 0\n"
        "1 .. 300 arası her i için\n"
        "    t += in_çık(60)\n"
        "yazdır(t)\n"
    )

    def test_program_ve_arilar_genis_yiginda_calisir(self):
        from petek import calisma, yorumlayici as y
        self.assertGreaterEqual(calisma.genis_veri_yigininda.__code__.co_stacksize, 70000)
        asil = calisma.genis_veri_yigininda
        cagrilar = []

        def casus(islev, *argumanlar):
            cagrilar.append(getattr(islev, "__name__", type(islev).__name__))
            return asil(islev, *argumanlar)

        y.genis_veri_yigininda = calisma.genis_veri_yigininda = casus
        try:
            kod = "işlev kare(x)\n    döndür x * x\na = arı başlat kare(7)\nyazdır(a.bekle())\n"
            self.assertEqual(calistir_ve_cikti_al(kod), "49")
        finally:
            y.genis_veri_yigininda = calisma.genis_veri_yigininda = asil
        self.assertEqual(sorted(cagrilar), ["_program_deyimlerini_calistir", "partial"])

    @unittest.skipUnless(sys.platform.startswith("linux") and sys.version_info >= (3, 11),
                         "veri yığını parçaları CPython 3.11+, sayfa hatası sayacı Linux ister")
    def test_salinan_ozyineleme_parca_sinirinda_bellek_eslemez(self):
        import resource
        coz = SozcukCozumleyici(self.SALINIM_KODU, dosya_adi="<test>")
        ast = SozdizimCozumleyici(coz.belirtecleri_al(), dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).ayristir()
        for tur in range(2):  # ilk tur ısınma: bellek ayırıcının ilk büyümesi sayılmasın
            f = io.StringIO()
            once = resource.getrusage(resource.RUSAGE_SELF).ru_minflt
            with redirect_stdout(f):
                Yorumlayici(dosya_adi="<test>", kaynak_kod=coz.kaynak_kod).yorumla(ast)
            hata_sayisi = resource.getrusage(resource.RUSAGE_SELF).ru_minflt - once
        self.assertEqual(f.getvalue().strip(), "18000")
        # Ölçüm (CPython 3.13, Linux): düzeltmeden önce tur başına ~11.400 küçük sayfa hatası, sonra ~30
        self.assertLess(hata_sayisi, 1000, "özyineleme veri yığını parça sınırında bellek eşliyor")


class TestAriCizimSvg(unittest.TestCase):
    """Arı Çizim SVG'si: parıltı süzgeci çizgi başına, çizginin sınır kutusuna göre (objectBoundingBox) verildiğinde
    tarayıcı sınır kutusu sıfır genişlikte ya da yükseklikte olan yatay ve dikey çizgileri hiç çizmiyordu (kare
    görünmüyor, altıgenin dikey kenarları eksik, parıltı dikdörtgene kırpılıyor). Ölçek, oyun alanı örneği ve düzen."""

    def _svg(self, kod):
        from petek.web import petek_kodu_calistir
        sonuc = petek_kodu_calistir(kod)
        self.assertTrue(sonuc["basarili"], sonuc["hata"])
        return sonuc["cizim_svg"]

    def test_suzgec_tek_grupta_ve_bolgesi_cizim_alani(self):
        svg = self._svg("1 .. 4 arası her i için\n    ileri(100)\n    sağa_dön(90)")
        kutu = re.search(r'viewBox="([^"]+)"', svg)[1].split()
        suzgec = re.search(r'<filter id="glow" filterUnits="userSpaceOnUse" '
                           r'x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)">', svg)
        self.assertIsNotNone(suzgec, svg)
        self.assertEqual(list(suzgec.groups()), kutu)
        self.assertEqual(svg.count("filter="), 1, "süzgeç yalnız çizgileri saran grupta")
        grup = svg[svg.index('<g filter="url(#glow)"'):svg.index("</g>")]
        self.assertEqual(grup.count("<line"), 4)
        self.assertEqual(svg.count("<line"), 4)
        self.assertNotIn("%", svg.split("<style")[0].split("</defs>")[0].split("<defs>")[1])

    def test_cizim_buyudukce_pay_kalinlik_parilti_ve_ari_ayni_oranda(self):
        kucuk = self._svg("ileri(100)")
        for parca in ('viewBox="-40.0 -40.0 200 200"', 'stdDeviation="3.00"', 'stroke-width="2.00"', 'font-size="24.00"'):
            self.assertIn(parca, kucuk)
        # x 0..1000, y 0..600: ölçek (1000 + 80) / 200 = 5.4, kenar payı 40 * 5.4 = 216
        buyuk = self._svg("git(1000, 600)")
        for parca in ('viewBox="-216.0 -216.0 1432.0 1032.0"', 'stdDeviation="16.20"', 'stroke-width="10.80"',
                      'font-size="129.60"'):
            self.assertIn(parca, buyuk)
        self.assertIn('viewBox="-40.0 -48.6824 200 200"', self._svg("sağa_dön(100)\nileri(50)"))

    def test_oyun_alani_altin_petek_ornegi_uc_goz_cizer(self):
        from petek.web import ORNEKLER
        svg = self._svg(ORNEKLER["altin_petek"]["kod"])
        altin, baslar = [], []
        for m in re.finditer(r'<line x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)" stroke="#FFD700"', svg):
            a, b = (round(float(m[1])), round(float(m[2]))), (round(float(m[3])), round(float(m[4])))
            altin.append(tuple(sorted([a, b])))
            baslar.append((float(m[1]), float(m[2])))
        # 120 derece dönen üç göz bir köşede buluşur: 18 kenar, ikişer göz birer kenarı paylaşır (15 ayrı kenar).
        # Eski örnekler aynı altıgeni üst üste çiziyordu ya da altı gözü 60 derecede bindiriyordu.
        self.assertEqual(len(altin), 18)
        self.assertEqual(len(set(altin)), 15)
        # Petek simgesindeki gibi: bir göz üstte ortada, ikisi altta yan yana (SVG'de y aşağı doğru büyür)
        merkezler = [(sum(x for x, _ in baslar[i:i + 6]) / 6, sum(y for _, y in baslar[i:i + 6]) / 6) for i in (0, 6, 12)]
        ust, sol, sag = sorted(merkezler, key=lambda m: (round(m[1], 1), m[0]))
        self.assertAlmostEqual(sol[1], sag[1], delta=0.05)
        self.assertLess(ust[1], sol[1] - 10)
        self.assertAlmostEqual(ust[0], (sol[0] + sag[0]) / 2, delta=0.05)

    def test_oyun_alani_duzeni_ve_sunucusuz_calisma(self):
        from petek import web
        html = web.HTML_SABLONU
        # Çizim kutuyu doldurur ama boyunu belirlemez: panel çizime göre büyüyüp konsolu ekrandan itmez
        self.assertIn("grid-template-rows: minmax(0, 1fr) minmax(0, 1fr);", html)
        self.assertRegex(html, r"\.canvas-container svg \{\s*position: absolute;")
        # Sunucu yoksa (GitHub Pages) ilk başarısız denemeden sonra doğrudan gömülü motor
        self.assertIn("window.location.protocol === 'file:' || sunucuYok", html)
        self.assertIn("if (veri === null) sunucuYok = true;", html)


class TestPetekYolVePaketModulu(unittest.TestCase):
    """PETEK_YOL ortam değişkeni ve <paket>/<paket>.bal klasör kuralı (yorumlayıcı ve --hızlı)."""

    def test_petek_yol_ve_paket_klasoru(self):
        import os
        import subprocess
        import tempfile
        from petek.calisma import modul_yolu_coz

        with tempfile.TemporaryDirectory(prefix="petek_yol_") as td:
            kutup = os.path.join(td, "kutup")
            paket = os.path.join(kutup, "sayac")
            uyg = os.path.join(td, "uyg")
            os.makedirs(paket)
            os.makedirs(uyg)
            paket_bal = os.path.join(paket, "sayac.bal")
            with open(paket_bal, "w", encoding="utf-8") as fh:
                fh.write("işlev iki_kat(x)\n    döndür x * 2\n")
            ana_bal = os.path.join(uyg, "ana.bal")
            with open(ana_bal, "w", encoding="utf-8") as fh:
                fh.write('kullan "sayac" olarak s\nyaz(s.iki_kat(21))\n')

            eski = os.environ.get("PETEK_YOL")
            try:
                os.environ["PETEK_YOL"] = kutup
                self.assertEqual(modul_yolu_coz("sayac", ana_bal), paket_bal)
                for bayrak in ([], ["--hızlı"]):
                    sonuc = subprocess.run(
                        [sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py"), *bayrak, ana_bal],
                        capture_output=True, text=True, timeout=30,
                    )
                    self.assertEqual(sonuc.returncode, 0, sonuc.stdout + sonuc.stderr)
                    self.assertEqual(sonuc.stdout.strip(), "42")
            finally:
                if eski is None:
                    os.environ.pop("PETEK_YOL", None)
                else:
                    os.environ["PETEK_YOL"] = eski


class TestSistemYerlesikleri(unittest.TestCase):
    """İkili dosya, klasör, dosya bilgisi, süreç ve dış program yerleşikleri (yorumlayıcı ve --hızlı)."""

    def _cli(self, kod, betik_arg=(), env_ek=None, hizli=False):
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        with tempfile.TemporaryDirectory(prefix="petek_sis_") as td:
            bal = os.path.join(td, "test.bal")
            with open(bal, "w", encoding="utf-8") as fh:
                fh.write(kod)
            env = dict(os.environ)
            env["PETEK_SINAMA_DIZIN"] = td
            if env_ek:
                env.update(env_ek)
            cmd = [sys.executable, ana] + (["--hızlı"] if hizli else []) + [bal] + list(betik_arg)
            return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, env=env)

    def test_ikili_dosya_ve_bayttan_metin(self):
        kod = (
            'd = ortam_al("PETEK_SINAMA_DIZIN", "")\n'
            'yol = d + "/ornek.bin"\n'
            'ham = [0, 65, 195, 167, 255]\n'
            'doğrula(dosya_bayt_yaz(yol, ham) == doğru)\n'
            'yaz(dosya_bayt_oku(yol))\n'
            'm = "çiçek 🐝"\n'
            'doğrula(bayttan_metin(baytlar(m)) == m)\n'
            'dene\n'
            '    bayttan_metin([255, 254])\n'
            'yakala h\n'
            '    yaz("utf8:", h)\n'
            'dene\n'
            '    dosya_bayt_yaz(yol, [256])\n'
            'yakala h\n'
            '    yaz("aralik:", h)\n'
        )
        for hizli in (False, True):
            r = self._cli(kod, hizli=hizli)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(
                r.stdout.strip().splitlines(),
                ["[0, 65, 195, 167, 255]", "utf8: Geçersiz UTF-8 bayt dizisi.", "aralik: Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır."],
            )

    def test_dosya_tasi_baska_diske(self):
        """dosya_taşı başka diske de taşır; içerik, izin ve zaman korunur, yarım ya da geçici dosya kalmaz (2026-12-28)."""
        import shutil
        import subprocess
        import tempfile
        try:
            baska = tempfile.TemporaryDirectory(dir="/dev/shm")
        except OSError:
            self.skipTest("/dev/shm yok")
        with baska, tempfile.TemporaryDirectory() as d:
            if os.stat(d).st_dev == os.stat(baska.name).st_dev:
                self.skipTest("ikinci bir disk yok")
            kod = (
                f'k = "{d}/a.bin"\nh = "{baska.name}/b.bin"\n'
                'yaz(dosya_taşı(k, h), dosya_var_mı(k), dosya_bilgisi(h)["boyut"])\n'
                f'klasör_oluştur("{d}/kl")\n'
                f'dene\n    dosya_taşı("{d}/kl", "{baska.name}/kl")\nyakala e\n    yaz(dosya_var_mı("{d}/kl"), biter_mi(e, "başka bir aygıta taşınamaz."))\n'
                f'dosya_yaz(k, "x")\ndene\n    dosya_taşı(k, "{baska.name}")\nyakala e\n    yaz(dosya_oku(k), biter_mi(e, "klasör, dosya değil."))\n'
                f'yaz(klasör_listele("{baska.name}"))\n'
            )
            veri = bytes(range(256)) * 700
            for kip in ("yorum", "hizli", "derle"):
                with open(d + "/a.bin", "wb") as f:
                    f.write(veri)
                os.chmod(d + "/a.bin", 0o640)
                os.utime(d + "/a.bin", ns=(10**18, 10**18 + 5))
                with open(baska.name + "/b.bin", "w") as f:
                    f.write("eski")
                if kip == "derle":
                    if not (shutil.which("cc") or shutil.which("gcc")):
                        continue
                    with open(d + "/p.bal", "w", encoding="utf-8") as f:
                        f.write(kod)
                    ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
                    r = subprocess.run([sys.executable, ana, "derle", d + "/p.bal", "-o", d + "/p"], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    r = subprocess.run([d + "/p"], capture_output=True, text=True)
                else:
                    r = self._cli(kod, hizli=kip == "hizli")
                self.assertEqual(r.stdout.splitlines(), ["doğru yanlış 179200", "doğru doğru", "x doğru", '["b.bin"]'], kip + r.stderr)
                with open(baska.name + "/b.bin", "rb") as f:
                    self.assertEqual(f.read(), veri)
                b = os.stat(baska.name + "/b.bin")
                self.assertEqual((b.st_mode & 0o777, b.st_mtime_ns), (0o640, 10**18 + 5), kip)

    def test_klasor_bilgi_kopyala_tasi(self):
        kod = (
            'd = ortam_al("PETEK_SINAMA_DIZIN", "")\n'
            'alt = d + "/kat1/kat2"\n'
            'doğrula(klasör_oluştur(alt) == doğru)\n'
            'doğrula(klasor_olustur(alt) == doğru)\n'
            'dosya_yaz(alt + "/b.txt", "merhaba")\n'
            'dosya_bayt_yaz(alt + "/a.bin", [1, 2, 3, 4])\n'
            'doğrula(dosya_kopyala(alt + "/a.bin", alt + "/c.bin") == doğru)\n'
            'doğrula(dosya_taşı(alt + "/c.bin", alt + "/0.bin") == doğru)\n'
            'yaz(klasör_listele(alt))\n'
            'fb = dosya_bilgisi(alt + "/0.bin")\n'
            'kb = dosya_bilgisi(alt)\n'
            'yaz(fb["boyut"], fb["klasör_mü"], fb["değiştirilme"] > 0, kb["klasör_mü"])\n'
            # Eski içerik yitmez (2026-12-24): dosyayı kendi üzerine kopyalamak da yazılamayan metni yazmak da onu boşaltıyordu
            'dene\n    dosya_kopyala(alt + "/a.bin", alt + "/../kat2/a.bin")\nyakala h\n    yaz(h[uzunluk(alt) + 1:], dosya_bayt_oku(alt + "/a.bin"))\n'
            'dene\n    dosya_yaz(alt + "/b.txt", json_çöz("[\\"\\\\ud800\\"]")[0])\nyakala h\n    yaz(dosya_oku(alt + "/b.txt"))\n'
        )
        for hizli in (False, True):
            r = self._cli(kod, hizli=hizli)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(
                r.stdout.strip().splitlines(),
                ['["0.bin", "a.bin", "b.txt"]', "4 yanlış doğru doğru",
                 "/a.bin' dosyası kopyalanamadı: kaynak ile hedef aynı dosya. [1, 2, 3, 4]", "merhaba"],
            )

    def test_dosya_bolumu_ve_sembolik_bag(self):
        """dosya_bayt_oku'nun başlangıç ve adedi, sembolik bağlar, dosya_sil'in bağın kendisini silmesi (2026-12-28)."""
        from tests.test_derleme import DOSYA_BOLUMU_VE_BAG
        for hizli in (False, True):
            r = self._cli(DOSYA_BOLUMU_VE_BAG[0], hizli=hizli)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.splitlines(), DOSYA_BOLUMU_VE_BAG[1])

    def test_surec_arguman_ortam_hata_yaz_cikis(self):
        kod = (
            'yaz(argümanlar())\n'
            'yaz(ortam_al("PETEK_OZEL_DEG", "yok"), ortam_al("OLMAYAN_DEG_XYZ", "vars"), boş_mu(ortam_al("OLMAYAN_DEG_XYZ")))\n'
            'hata_yaz("uyarı:", 123)\n'
            'dene\n'
            '    çıkış(3)\n'
            'yakala h\n'
            '    yaz("yakalanmamalı")\n'
        )
        for hizli in (False, True):
            r = self._cli(kod, betik_arg=["--", "--hızlı", "dosya.txt"], env_ek={"PETEK_OZEL_DEG": "bal"}, hizli=hizli)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip().splitlines(), ['["--hızlı", "dosya.txt"]', "bal vars doğru"])
            self.assertEqual(r.stderr, "uyarı: 123\n")

    def test_komut_calistir_ve_zaman_asimi(self):
        kod = (
            'r_t = komut_çalıştır(["true"])\n'
            'r_f = komut_çalıştır(["false"])\n'
            'r_e = komut_çalıştır(["echo", "merhaba", "$HOME; exit 9"])\n'
            'r_s = komut_çalıştır(["sh", "-c", "echo cik; echo hat >&2; exit 3"])\n'
            'yaz(r_t["kod"], r_f["kod"], r_e["kod"], kırp(r_e["çıktı"]), r_s["kod"], kırp(r_s["çıktı"]), kırp(r_s["hata"]))\n'
            'r_b = komut_çalıştır(["sh", "-c", "i=0; while [ $i -lt 400 ]; do echo 012345678901234567890123456789; echo e01234567890123456789012345678 >&2; i=$((i+1)); done"])\n'
            'yaz(r_b["kod"], uzunluk(r_b["çıktı"]) > 8000, uzunluk(r_b["hata"]) > 8000)\n'
            'dene\n'
            '    komut_çalıştır(["sleep", "5"], 1)\n'
            'yakala h\n'
            '    yaz("za:", içerir_mi(h, "zaman aşımına"))\n'
            'dene\n'
            '    komut_çalıştır(["olmayan_komut_xyz_777"])\n'
            'yakala h\n'
            '    yaz("yok:", içerir_mi(h, "bulunamadı"))\n'
        )
        for hizli in (False, True):
            r = self._cli(kod, hizli=hizli)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(
                r.stdout.strip().splitlines(),
                [
                    "0 1 0 merhaba $HOME; exit 9 3 cik hat",
                    "0 doğru doğru",
                    "za: doğru",
                    "yok: doğru",
                ],
            )

    def test_guvenli_modda_sistem_yerlesikleri_kapali(self):
        from petek.web import petek_kodu_calistir
        for kod in (
            'dosya_bayt_oku("x")',
            'dosya_bayt_yaz("x", [1])',
            'klasör_listele(".")',
            'klasör_oluştur("x")',
            'dosya_bilgisi("x")',
            'dosya_kopyala("a", "b")',
            'dosya_taşı("a", "b")',
            'sembolik_bağ_oluştur("a", "b")',
            'sembolik_bağ_oku("a")',
            'argümanlar()',
            'ortam_al("PATH")',
            'çıkış(0)',
            'hata_yaz("x")',
            'komut_çalıştır(["true"])',
            'süreç_başlat(["true"])',
            'süreç_yaz(1, "a")',
            'süreç_oku(1)',
            'süreç_girdiyi_kapat(1)',
            'süreç_bitir(1)',
            'http_dinle(0)',
            'http_bekle(1)',
            'http_başlık(1, "a")',
            'http_gövde(1)',
            'http_yanıt_başlığı(1, "a", "b")',
            'http_yanıtla(1, 200)',
            'http_dosya_gönder(1, "a")',
            'http_kapat(1)',
        ):
            r = petek_kodu_calistir(kod)
            self.assertFalse(r["basarili"], kod)
            self.assertIn("güvenlik", r["hata"], kod)



def _renk_ortami(**ek):
    """NO_COLOR, FORCE_COLOR ve TERM'i temizlenmiş, verilenlerin eklendiği ortam (renk kuralı sınamaları için)."""
    ortam = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "FORCE_COLOR", "TERM", "PETEK_HATA_AYIKLA")}
    ortam["PYTHONUNBUFFERED"] = "1"
    ortam.update(ek)
    return ortam


def _ptyde_calistir(komut, ortam, cwd=None):
    """Komutu standart çıktısı ve standart hatası bir sözde terminale (pty) bağlı çalıştırır: (çıkış kodu, çıktı)."""
    import pty
    import subprocess
    ana, yan = pty.openpty()
    try:
        p = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=yan, stderr=yan, env=ortam, cwd=cwd, close_fds=True)
    finally:
        os.close(yan)
    parcalar = []
    while True:
        try:
            b = os.read(ana, 65536)
        except OSError:  # yazan taraf kapandı (Linux: EIO)
            break
        if not b:
            break
        parcalar.append(b)
    os.close(ana)
    return p.wait(timeout=120), b"".join(parcalar).decode("utf-8", "replace")


class TestJsonSondakiVirgul(unittest.TestCase):
    """json_çöz'ün iletisi Python sürümüne bağlı değildir (CI'da 3.13 öncesi sürümlerde derlenmiş programdan ayrılıyordu)."""

    def test_her_python_surumunde_ayni_ileti(self):
        import json
        from petek.hata import json_hatasi_turkce
        deger, anahtar = "Expecting value", "Expecting property name enclosed in double quotes"
        dizi, nesne = "dizinin sonunda fazladan virgül var", "nesnenin sonunda fazladan virgül var"
        for metin, eski_ileti, eski_yer, beklenen in (  # eski_*: Python 3.10-3.12'nin verdiği ileti ve konum
            ("[1,]", deger, 3, dizi + " (satır 1, sütun 3)"),
            ("[1,\n ]", deger, 5, dizi + " (satır 1, sütun 3)"),
            ('[2,\n["ü" ,\t]]', deger, 11, dizi + " (satır 2, sütun 6)"),
            ('{"a":1,}', anahtar, 7, nesne + " (satır 1, sütun 7)"),
            ('{"a":1 ,\n\n  }', anahtar, 12, nesne + " (satır 1, sütun 8)"),
            ("[1,}", deger, 3, "bir değer bekleniyordu (satır 1, sütun 4)"),
            ("[,]", deger, 1, "bir değer bekleniyordu (satır 1, sütun 2)"),
            ("[1,", deger, 3, "bir değer bekleniyordu (satır 1, sütun 4)"),
            ('{"a":1,]', anahtar, 7, "çift tırnak içinde bir anahtar adı bekleniyordu (satır 1, sütun 8)"),
        ):
            with self.subTest(metin=metin):
                self.assertEqual(json_hatasi_turkce(json.JSONDecodeError(eski_ileti, metin, eski_yer)), beklenen)
                with self.assertRaises(json.JSONDecodeError) as h:
                    json.loads(metin)
                self.assertEqual(json_hatasi_turkce(h.exception), beklenen)


class TestBozukGirdi(unittest.TestCase):
    """UTF-8 olmayan girdi yerel ayardan bağımsız olarak hatadır (CI'ın C.UTF-8 ortamında sessizce geçiyordu)."""

    def test_her_yerel_ayarda_ayni_hata(self):
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        ortam = {k: d for k, d in os.environ.items() if not k.startswith("LC_") and k not in ("LANG", "PYTHONUTF8", "PYTHONIOENCODING")}
        with tempfile.TemporaryDirectory(prefix="petek_bozuk_girdi_") as td:
            for ad, kod in (("oku", "yazdır(oku())\n"), ("sayi", "yazdır(sayı_oku())\n")):
                yol = os.path.join(td, ad + ".bal")
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(kod)
                for yerel in ({"LC_ALL": "C.UTF-8"}, {"LC_ALL": "C"}, {"PYTHONUTF8": "1"}):
                    for kip in ((), ("--hızlı",)):
                        with self.subTest(program=ad, yerel=yerel, kip=kip):
                            r = subprocess.run([sys.executable, ana, *kip, yol], input=b"a\xffb\n", capture_output=True,
                                               timeout=60, env={**ortam, **yerel})
                            self.assertEqual((r.returncode, r.stdout), (1, b""))
                            self.assertIn("Veri UTF-8 olarak çözülemedi (bayt konumu 1).", r.stderr.decode("utf-8"))
                            r = subprocess.run([sys.executable, ana, *kip, yol], input="12\n".encode(), capture_output=True,
                                               timeout=60, env={**ortam, **yerel})
                            self.assertEqual((r.returncode, r.stdout), (0, b"12\n"), r.stderr)


class TestRenkliIletiler(unittest.TestCase):
    """Petek'in kendi iletileri yalnız terminalde renkli: NO_COLOR boş değilse renksiz, FORCE_COLOR boş değilse renkli
    (ikisi birden ayarlıysa NO_COLOR); ikisi de yoksa akış terminalse ve TERM 'dumb' değilse renkli. Renk biçimlendirmede
    seçilir: programın kendi çıktısına ve iletideki kullanıcı verisine dokunulmaz. Yorumlayıcı ve --hızlı aynı."""

    KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    HATA = 'yaz("önce")\ndeğişken l = [1, 2]\nyaz(l[5])\n'
    UYARI = ("değişken sayaç = 0\nişlev artır()\n    sayaç = sayaç + 1\nartır()\n"
             "5 .. 1 arası her i için\n    yaz(i)\nyaz(sayaç)\n")
    ANSI = re.compile(r"\x1b\[[0-9;]*m")

    def test_renkli_mi_kurali(self):
        from unittest import mock
        from petek.hata import renkli_mi

        class Akis:
            def __init__(self, tty):
                self.tty = tty

            def isatty(self):
                if isinstance(self.tty, Exception):
                    raise self.tty
                return self.tty

        vakalar = (
            ({}, True, True), ({}, False, False),
            ({"NO_COLOR": "1"}, True, False), ({"NO_COLOR": "0"}, True, False), ({"NO_COLOR": ""}, True, True),
            ({"FORCE_COLOR": "1"}, False, True), ({"FORCE_COLOR": "0"}, False, True), ({"FORCE_COLOR": ""}, False, False),
            ({"NO_COLOR": "1", "FORCE_COLOR": "1"}, True, False),
            ({"TERM": "dumb"}, True, False), ({"TERM": "dumb", "FORCE_COLOR": "1"}, False, True),
            ({"TERM": "xterm-256color"}, True, True),
            ({}, ValueError("I/O operation on closed file"), False), ({}, OSError("isatty"), False),
        )
        for ek, tty, beklenen in vakalar:
            with self.subTest(ortam=ek, tty=tty), mock.patch.dict(os.environ, _renk_ortami(**ek), clear=True):
                self.assertIs(renkli_mi(Akis(tty)), beklenen)
        with mock.patch.dict(os.environ, _renk_ortami(), clear=True):
            self.assertFalse(renkli_mi(object()))  # isatty'siz akış
            self.assertFalse(renkli_mi(io.StringIO()))
            with mock.patch.object(sys.stderr, "isatty", return_value=True):
                self.assertTrue(renkli_mi())  # varsayılan akış standart hata
            with mock.patch.object(sys.stderr, "isatty", return_value=False):
                self.assertFalse(renkli_mi())

    def test_bicimlendirme_renksiz_metin_renk_kodlari_atilmis_hali(self):
        from petek.hata import CalismaZamaniHatasi, boya, renk, renksiz
        from petek.denetle import denetle_kaynak
        from petek.calisma import kapsam_uyarisi_yaz, bos_aralik_uyarisi_yaz, kullanimdan_kalkma_uyarisi
        h = CalismaZamaniHatasi("İleti", satir=2, sutun=3, dosya_adi="a.bal", kaynak_kod="x\nyaz(1)\n", ipucu="İpucu")
        self.assertIn("\x1b[1;33m", h.bicimlendir())  # varsayılan renkli (biçimlendirme işlevi akış bilmez)
        self.assertEqual(h.bicimlendir(renkli=False), self.ANSI.sub("", h.bicimlendir()))
        self.assertNotIn("\x1b", h.bicimlendir(renkli=False))
        _, notlar, _ = denetle_kaynak("değişken x = 5\nyaz(x)\nsıra = 3\n", dosya_adi="n.bal", ast_dondur=True)
        for t in notlar:
            self.assertEqual(t.bicimlendir(renkli=False), self.ANSI.sub("", t.bicimlendir()))
        uyarilar = (
            lambda a, r: kapsam_uyarisi_yaz("sayaç", dosya_adi="u.bal", satir=3, uyari_akisi=a, renkli=r),
            lambda a, r: bos_aralik_uyarisi_yaz(5, 1, dosya_adi="u.bal", satir=5, uyari_akisi=a, renkli=r),
            lambda a, r: kullanimdan_kalkma_uyarisi("k", "Eski yazım.", ipucu="Yenisi", dosya_adi="u.bal", satir=1,
                                                    uyari_akisi=a, renkli=r),
        )
        for yaz in uyarilar:
            renkli_a, duz_a, kendiliginden = io.StringIO(), io.StringIO(), io.StringIO()
            yaz(renkli_a, True)
            yaz(duz_a, False)
            yaz(kendiliginden, None)  # akış terminal değil: renksiz
            self.assertIn("\x1b[", renkli_a.getvalue())
            self.assertEqual(duz_a.getvalue(), self.ANSI.sub("", renkli_a.getvalue()))
            self.assertEqual(kendiliginden.getvalue(), duz_a.getvalue())
        self.assertEqual((boya("a", "1", False), renk("1", False)), ("a", ""))
        self.assertEqual((boya("a", "1;31"), renk("0")), ("\x1b[1;31ma\x1b[0m", "\x1b[0m"))
        self.assertEqual(renksiz("\x1b[1;33mpetek>\x1b[0m \x1b[0;36mx\x1b[0m"), "petek> x")

    def _dosyalar(self, td):
        yollar = {}
        for ad, kod in (("hata", self.HATA), ("uyari", self.UYARI)):
            yollar[ad] = os.path.join(td, f"{ad}.bal")
            with open(yollar[ad], "w", encoding="utf-8") as f:
                f.write(kod)
        return yollar

    def test_yorumlayici_ve_hizli_yonlendirilmis_cikti(self):
        import subprocess
        import tempfile
        ana = os.path.join(self.KOK, "ana.py")
        with tempfile.TemporaryDirectory() as td:
            yollar = self._dosyalar(td)
            for kip in ((), ("--hızlı",)):
                for ad, beklenen_kod, ileti in (("hata", 1, "İndeks sınırların dışında"), ("uyari", 0, "boş bir aralıktır")):
                    sonuclar = {}
                    for etiket, ek in (("varsayılan", {}), ("NO_COLOR", {"NO_COLOR": "1"}), ("TERM=dumb", {"TERM": "dumb"}),
                                       ("FORCE_COLOR", {"FORCE_COLOR": "1"}),
                                       ("ikisi", {"NO_COLOR": "1", "FORCE_COLOR": "1"})):
                        with self.subTest(kip=kip, program=ad, ortam=etiket):
                            r = subprocess.run([sys.executable, ana, *kip, yollar[ad]], capture_output=True, text=True,
                                               env=_renk_ortami(**ek), timeout=120, stdin=subprocess.DEVNULL)
                            self.assertEqual(r.returncode, beklenen_kod, r.stderr)
                            self.assertIn(ileti, r.stderr)
                            self.assertNotIn("\x1b", r.stdout)  # programın çıktısı
                            self.assertEqual("\x1b[" in r.stderr, etiket == "FORCE_COLOR", r.stderr)
                            sonuclar[etiket] = r
                    # Renksiz ileti, renkli iletinin renk kodları atılmış hali; çıktı her durumda aynı
                    for etiket in ("varsayılan", "NO_COLOR", "TERM=dumb", "ikisi"):
                        self.assertEqual(sonuclar[etiket].stderr, self.ANSI.sub("", sonuclar["FORCE_COLOR"].stderr))
                        self.assertEqual(sonuclar[etiket].stdout, sonuclar["FORCE_COLOR"].stdout)

    @unittest.skipUnless(os.name == "posix", "sözde terminal (pty) yalnız POSIX'te")
    def test_yorumlayici_ve_hizli_terminalde(self):
        import tempfile
        ana = os.path.join(self.KOK, "ana.py")
        with tempfile.TemporaryDirectory() as td:
            yollar = self._dosyalar(td)
            for kip in ((), ("--hızlı",)):
                for ad in ("hata", "uyari"):
                    cikti = {}
                    for etiket, ek in (("varsayılan", {}), ("NO_COLOR", {"NO_COLOR": "1"}), ("TERM=dumb", {"TERM": "dumb"}),
                                       ("TERM=dumb+FORCE", {"TERM": "dumb", "FORCE_COLOR": "1"})):
                        with self.subTest(kip=kip, program=ad, ortam=etiket):
                            _, cikti[etiket] = _ptyde_calistir([sys.executable, ana, *kip, yollar[ad]], _renk_ortami(**ek))
                            self.assertEqual("\x1b[" in cikti[etiket], etiket in ("varsayılan", "TERM=dumb+FORCE"),
                                             cikti[etiket])
                    self.assertEqual(cikti["NO_COLOR"], self.ANSI.sub("", cikti["varsayılan"]))
                    self.assertEqual(cikti["TERM=dumb"], cikti["NO_COLOR"])

    def test_program_ciktisina_ve_kullanici_iletisine_dokunulmaz(self):
        import subprocess
        import tempfile
        ana = os.path.join(self.KOK, "ana.py")
        kod = ('değişken esc = bayttan_metin([27])\nyaz(esc + "[31mprogramın rengi" + esc + "[0m")\n'
               'hata_fırlat(esc + "[32mkullanıcı iletisi" + esc + "[0m")\n')
        with tempfile.TemporaryDirectory() as td:
            yol = os.path.join(td, "kacis.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            for kip in ((), ("--hızlı",)):
                with self.subTest(kip=kip):
                    r = subprocess.run([sys.executable, ana, *kip, yol], capture_output=True, text=True,
                                       env=_renk_ortami(NO_COLOR="1"), timeout=120, stdin=subprocess.DEVNULL)
                    self.assertEqual(r.returncode, 1)
                    self.assertEqual(r.stdout, "\x1b[31mprogramın rengi\x1b[0m\n")
                    self.assertIn("\n  \x1b[32mkullanıcı iletisi\x1b[0m\n", r.stderr)
                    self.assertTrue(r.stderr.startswith("🐝 [Petek Çalışma Zamanı Hatası]"), r.stderr)

    def test_sinav_denetim_ve_derleme_iletileri(self):
        import subprocess
        import tempfile
        ana = os.path.join(self.KOK, "ana.py")
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "test_renk.bal"), "w", encoding="utf-8") as f:
                f.write("işlev test_gecen()\n    doğrula(1 == 1)\n\nişlev test_kalan()\n    doğrula(1 == 2, \"olmadı\")\n")
            with open(os.path.join(td, "denetim.bal"), "w", encoding="utf-8") as f:
                f.write("yaz(tanımsız_ad)\n")
            with open(os.path.join(td, "derlenmez.bal"), "w", encoding="utf-8") as f:
                f.write('yaz("önce"\n')
            komutlar = (
                ("test", [sys.executable, ana, "test", os.path.join(td, "test_renk.bal")], 1, "Sınav Sonucu"),
                ("denetle", [sys.executable, ana, "denetle", os.path.join(td, "denetim.bal")], 1, "tanımsız_ad"),
                ("derle", [sys.executable, ana, "derle", os.path.join(td, "derlenmez.bal"), "-o",
                           os.path.join(td, "derlenmez")], 1, "Sözdizim Hatası"),
                ("dosya yok", [sys.executable, ana, os.path.join(td, "yok.bal")], 1, "[Hata]"),
            )
            for ad, komut, kod, parca in komutlar:
                metinler = {}
                for etiket, ek in (("varsayılan", {}), ("FORCE_COLOR", {"FORCE_COLOR": "1"})):
                    with self.subTest(komut=ad, ortam=etiket):
                        r = subprocess.run(komut, capture_output=True, text=True, env=_renk_ortami(**ek), timeout=180,
                                           stdin=subprocess.DEVNULL, cwd=td)
                        self.assertEqual(r.returncode, kod, r.stdout + r.stderr)
                        metinler[etiket] = r.stdout + r.stderr
                        self.assertIn(parca, metinler[etiket])
                        self.assertEqual("\x1b[" in metinler[etiket], etiket == "FORCE_COLOR", metinler[etiket])
                self.assertEqual(metinler["varsayılan"], self.ANSI.sub("", metinler["FORCE_COLOR"]))


class TestSinavHataKonumu(unittest.TestCase):
    """'petek test' sınav işlevindeki hatanın dosyasını, satırını ve ipucunu iki kipte aynı verir (2026-12-23). Eskiden
    --hızlı'da tanımsız ad 'Beklenmeyen iç hata (NameError ...)' oluyor, sıfıra bölme ve kovandaki hata satırsız
    kalıyordu; yorumlayıcıda parametre isteyen sınav işlevi 'Satır 0' gösteriyordu."""

    KOVAN = 'işlev artır(x)\n    döndür x + 1\n'
    SINAV = ('kullan "kovan.bal" m olarak\n'
             'işlev test_kovanda()\n    m.artır("a")\n'
             'işlev test_tanımsız()\n    değişken toplam = 1\n    döndür toplm\n'
             'işlev test_bölme()\n    döndür 1 / 0\n'
             'işlev test_geri_çağrı()\n    [1, "a"].eşle(x => x - 1)\n'
             'işlev test_yanlış_argüman()\n    m.artır()\n'
             'işlev test_parametreli(a)\n    döndür a\n'
             'işlev test_geçer()\n    doğrula(m.artır(1) == 2)\n')
    # sınav: (dosya, satır, iletiden parça, ipucundan parça ya da None)
    BEKLENEN = {
        "test_kovanda": ("kovan.bal", 2, "Metin ile sayı doğrudan toplanamaz.", "metin(...)"),
        "test_tanımsız": ("test_yer.bal", 6, "'toplm' adında bir değişken", "Bunu mu demek istedin: 'toplam'?"),
        "test_bölme": ("test_yer.bal", 8, "Sıfıra bölme hatası", None),
        "test_geri_çağrı": ("test_yer.bal", 10, "'metin' ve 'sayı' verildi", "sayı(...)"),
        "test_yanlış_argüman": ("test_yer.bal", 12, "'x' parametresine değer verilmedi.", "parametreleri: x"),
        "test_parametreli": ("test_yer.bal", 13, "'a' parametresine değer verilmedi.", "parametreleri: a"),
    }

    def test_iki_kipte_ayni_yer_ve_ipucu(self):
        import json
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        # Sütun ve imleç yalnız yorumlayıcıda vardır
        sade = lambda s: re.sub(r"(?m)^ *\^+ *\n|, Sütun \d+| \(Hızlı Mod\)", "", s)
        ciktilar = []
        with tempfile.TemporaryDirectory() as td:
            for ad, kod in (("kovan.bal", self.KOVAN), ("test_yer.bal", self.SINAV)):
                with open(os.path.join(td, ad), "w", encoding="utf-8") as f:
                    f.write(kod)
            for bayraklar in ((), ("--hızlı",)):
                r, rj = (subprocess.run([sys.executable, ana, "test", *ek, *bayraklar, "test_yer.bal"], capture_output=True,
                                        text=True, timeout=120, cwd=td, env=_renk_ortami()) for ek in ((), ("--json",)))
                self.assertEqual((r.returncode, rj.returncode), (1, 1), r.stdout + r.stderr)
                ciktilar.append(sade(r.stdout))
                sinavlar = {s["ad"]: s for s in json.loads(rj.stdout)["dosyalar"][0]["sinavlar"]}
                self.assertEqual(sorted(sinavlar), sorted([*self.BEKLENEN, "test_geçer"]))
                self.assertEqual(sinavlar["test_geçer"]["durum"], "gecti")
                for ad, (dosya, satir, ileti, ipucu) in self.BEKLENEN.items():
                    with self.subTest(bayraklar=bayraklar, sinav=ad):
                        hata = sinavlar[ad]["hata"]
                        self.assertEqual((os.path.basename(hata["dosya"]), hata["satir"]), (dosya, satir), hata)
                        self.assertIn(ileti, hata["ileti"])
                        self.assertEqual(ipucu is None, hata["ipucu"] is None, hata)
                        self.assertIn(ipucu or "", hata["ipucu"] or "")
        self.assertEqual(ciktilar[0], ciktilar[1])


class TestAdOnerileri(unittest.TestCase):
    """2026-12-24: önerilen ad gerçekten vardır, eşit puanda her zaman aynı addır; çizim_kaydet yol olarak yalnız metin alır."""

    def test_ingilizce_karsiliklar_yerlesik(self):
        from petek.hata import INGILIZCE_CAGRILAR, INGILIZCE_SOZLUK
        from petek.yorumlayici import Yorumlayici
        yerlesikler = Yorumlayici()._ana_ortam.degerler
        for ingilizce, karsilik in INGILIZCE_CAGRILAR.items():
            with self.subTest(ingilizce):
                self.assertIn(karsilik.partition("(")[0], yerlesikler)
                self.assertNotIn(ingilizce, yerlesikler)
                self.assertNotIn(ingilizce, INGILIZCE_SOZLUK)
                self.assertEqual(ingilizce, ingilizce.lower())

    def test_derleyicinin_tanidigi_yazimlar_yorumlayicininkiler(self):
        """'petek derle' eskiden YAZ, Uzunluk, en_buyük gibi yorumlayıcının tanımadığı yazımları da kabul ediyordu."""
        from petek.belirtec import ascii_katla
        from petek.tur_cikarimi import yerlesik_adlari, yerlesik_norm
        yerlesikler = {a for a in Yorumlayici()._ana_ortam.degerler if not a.startswith("_")} - {"kullan"}
        self.assertEqual({yerlesik_norm(a) for a in yerlesikler} - yerlesik_adlari(), set())
        for ad in yerlesikler:
            for yazim in {ad, ascii_katla(ad), ad.upper(), ad.capitalize(), ad.replace("ü", "u", 1), ad.replace("ı", "i", 1)}:
                with self.subTest(yazim):
                    self.assertEqual(yerlesik_norm(yazim) in yerlesik_adlari(), yazim in yerlesikler)

    def test_esit_puanda_oneri_siraya_bagli_degil(self):
        """Yorumlayıcıda adaylar bir kümeden gelir: aynı program eskiden çalıştırmadan çalıştırmaya başka ad önerebiliyordu."""
        import itertools
        import random
        from petek.hata import en_yakin_aday, en_yakin_aday_sirasi
        self.assertEqual({en_yakin_aday("kapıya", s) for s in itertools.permutations(["kapıda", "kapıla", "sayı", "kalem"])}, {"kapıla"})
        r, kokler, ekler = random.Random(7), ["kapı", "bal", "arı", "petek"], ["", "da", "la", "ya", "lar", "lı", "dan", "1", "2", "_x"]
        for _ in range(150):
            adaylar = sorted({r.choice(kokler) + r.choice(ekler) for _ in range(7)})
            aranan = r.choice(kokler) + r.choice(ekler)
            adaylar = [a for a in adaylar if a != aranan]
            beklenen = en_yakin_aday(aranan, adaylar)
            karisik = adaylar[:]
            r.shuffle(karisik)
            self.assertEqual(en_yakin_aday(aranan, karisik), beklenen, (aranan, adaylar))
            alt = r.sample(adaylar, len(adaylar) // 2)
            sira = [a for a, ikizler in en_yakin_aday_sirasi(aranan, karisik) if a in alt and not set(ikizler) & set(alt)]
            self.assertEqual(sira[0] if sira else None, en_yakin_aday(aranan, alt), (aranan, alt))

    def test_cizim_kaydet_yolu_metin(self):
        import subprocess
        import tempfile
        ana = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ana.py")
        kod = 'kullan "cizim"\nileri(5)\ndene\n    çizim_kaydet(1)\nyakala h\n    yaz(h)\nyaz("sürüyor")\n'
        with tempfile.TemporaryDirectory() as td:
            yol = os.path.join(td, "a.bal")
            with open(yol, "w", encoding="utf-8") as f:
                f.write(kod)
            r = subprocess.run([sys.executable, ana, yol], capture_output=True, text=True, timeout=60, cwd=td)
        self.assertEqual((r.returncode, r.stdout), (0, "Dosya yolu bir metin olmalıdır, sayı verildi.\nsürüyor\n"), r.stderr)


class TestKabukOturumu(unittest.TestCase):
    """Etkileşimli kabukta çok satırlı bloklar (2026-12-24): blok boş satırla, başlıkla aynı hizadaki yeni bir deyimle ya
    da girdinin sonuyla biter; 'değilse', 'yakala' ve 'örnekler' bloğu sürdürür."""

    SON = "\nProgram sonlandırıldı. Görüşmek üzere!\n"

    def _oturum(self, *satirlar):
        """Satırları kabuğa yazar; istemler ve yazılanlar dışındaki çıktıyı döndürür. "^C": Ctrl+C."""
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock
        from petek import kabuk
        girdiler, cikti, self.istemler = iter(satirlar), io.StringIO(), []

        def girdi(istem=""):
            self.istemler.append(istem)
            satir = next(girdiler, None)
            if satir is None:
                raise EOFError
            if satir == "^C":
                raise KeyboardInterrupt
            return satir

        ortam = {**{a: d for a, d in os.environ.items() if a not in ("FORCE_COLOR", "PETEK_RENK")}, "NO_COLOR": "1"}
        with mock.patch.dict(os.environ, ortam, clear=True), mock.patch.object(kabuk, "_gecmisi_hazirla"), \
                mock.patch("builtins.input", girdi), redirect_stdout(cikti), redirect_stderr(cikti):
            kabuk.kabuk_baslat()
        return cikti.getvalue().replace(kabuk.renksiz(kabuk.BANNER) + "\n", "", 1)

    def test_blok_bitene_kadar_beklenir(self):
        """Eskiden blok ilk girintili satırdan sonra çalışıyordu: ikinci satır, 'değilse', 'yakala' ve kalıp gövdesi
        yazılamıyordu."""
        for ad, satirlar, beklenen in (
            ("ikinci_satir_ve_degilse", ["puan = 80", "eğer puan >= 70 ise", '    yaz("geçti")', '    yaz("tebrikler")', "değilse",
                                         '    yaz("kaldı")', "", 'yaz("son")'], "geçti\ntebrikler\nson\n"),
            ("tirnaksiz_kosul", ["x = 1", "x > 3 ise", "    yaz(1)", "yoksa x > 0 ise", "    yaz(2)", "değilse", "    yaz(3)", ""], "2\n"),
            ("yakala", ["dene", "    yaz(1 / 0)", "yakala h", '    yaz("yakalandı")', ""], "yakalandı\n"),
            ("islev_ve_ornekler", ["işlev g(x)", "    döndür x * 2", "örnekler", "    g(2) == 4", "", "g(4)"], "=> 8\n"),
            ("kalip", ["kalıp K", "    en = 1", "    işlev al()", "        döndür bu.en", "", "K().al()", "K(7).al()"], "=> 1\n=> 7\n"),
            ("degerine_gore", ["x = 3", "x değerine göre", "    1 ise yaz(\"bir\")", "    değilse yaz(\"başka\")", ""], "başka\n"),
            ("arada_yorum", ["2 kez tekrarla", "    yaz(1)", "# not", "    yaz(2)", ""], "1\n2\n1\n2\n"),
            ("girintili_yapistirma", ["    x = 1", "    x > 0 ise", "        yaz(x)", "    yaz(\"dış\")"], "1\ndış\n"),
            ("acik_parantez", ["l = [1,", "  2]", "l"], "=> [1, 2]\n"),
            ("cok_satirli_metin", ['m = """bir', "", 'iki"""', "m"], "=> bir\n\niki\n"),
        ):
            with self.subTest(ad):
                self.assertEqual(self._oturum(*satirlar), beklenen + self.SON)

    def test_blogu_bitiren_deyim_de_calisir(self):
        """Boş satır yazmadan başlıkla aynı hizada yazılan yeni deyim önce bloğu, sonra kendini çalıştırır; kabuk komutu da."""
        self.assertEqual(self._oturum("2 kez tekrarla", '    yaz("a")', 'yaz("b")', "yaz(3)"), "a\na\nb\n3\n" + self.SON)
        self.assertEqual(self._oturum("x = 5", "x > 3 ise", "    y = 1", ".değişkenler"), "  x = 5\n  y = 1\n" + self.SON)
        self.assertEqual(self._oturum("kalıp K", "yaz(K())", ".çıkış"), "K()\nGörüşmek üzere! 🐝\n")
        self.assertEqual(self.istemler, ["petek> ", "  bal> ", "petek> "])

    def test_girdinin_sonu_bekleyen_blogu_calistirir(self):
        """Ctrl+D (borulu girdide dosya sonu) bekleyen bloğu çalıştırır; yarım kalan girdi atılır."""
        self.assertEqual(self._oturum("2 kez tekrarla", '    yaz("sonda")'), "\nsonda\nsonda\n" + self.SON)
        self.assertEqual(self._oturum("2 kez tekrarla"), self.SON)
        self.assertEqual(self._oturum("l = [1,"), self.SON)

    def test_yanlis_satir_hemen_bildirilir(self):
        """Girintisiz gövde, bağsız 'değilse' ve 'yakala'sı olmayan 'dene' boş satır beklemeden bildirilir; oturum sürer."""
        for ad, satirlar, ileti in (
            ("girintisiz_govde", ["x = 5", "x > 3 ise", "yaz(1)"], "Bloğun başlangıcında girintili bir satır bekleniyordu."),
            ("bagsiz_degilse", ["değilse"], "`değilse` burada bir koşula bağlı değil."),
            ("yakalasiz_dene", ["dene", "    yaz(1)", "yaz(2)"], "`dene` bloğundan sonra `yakala` bekleniyordu."),
        ):
            with self.subTest(ad):
                cikti = self._oturum(*satirlar, 'yaz("sürüyor")')
                self.assertIn(ileti, cikti)
                self.assertEqual(cikti.count("Hatası]"), 1, cikti)
                self.assertTrue(cikti.endswith("sürüyor\n" + self.SON), cikti)

    def test_ctrl_c_oturumu_kapatmaz(self):
        """Ctrl+C yarım girdiyi siler ya da çalışan programı durdurur; boş istemde kabuktan çıkar."""
        from unittest import mock
        self.assertEqual(self._oturum("5 kez tekrarla", "    yaz(1)", "^C", 'yaz("sürüyor")'), "\nsürüyor\n" + self.SON)
        self.assertEqual(self._oturum("^C", "yaz(1)"), self.SON)
        with mock.patch("time.sleep", side_effect=KeyboardInterrupt):
            cikti = self._oturum("bekle(5)", 'yaz("sürüyor")')
        self.assertEqual(cikti, "\n[Durduruldu] Program kullanıcı tarafından iptal edildi.\nsürüyor\n" + self.SON)

    def test_yalniz_ifadenin_degeri_gosterilir(self):
        """'=>' ifadenin değerini gösterir; atama, tanım ve değeri boş olan çağrı sessizdir."""
        cikti = self._oturum("x = 5", "x += 1", "değişken y = 2", "a, b = 1, 2", "işlev f() = 3", "l = [1]", "l[0] = 7", "yaz(x)", "boş",
                             "x", "f()", "[a, b]", "l", '"Merhaba"')
        self.assertEqual(cikti, "6\n=> 6\n=> 3\n=> [1, 2]\n=> [7]\n=> Merhaba\n" + self.SON)

    def test_kosullu_degerin_sonucu_gosterilir(self):
        """Dalları tek ifade olan koşulun değeri de gösterilir (eskiden 'x > 3 ise "büyük" yoksa "küçük"' hiçbir şey yazmıyordu)."""
        cikti = self._oturum("x = 5", 'x > 3 ise "büyük" yoksa "küçük"', "x < 3 ise 7", "x == 5 ise 7", 'x > 3 ise yaz("a") yoksa yaz("b")',
                             "x > 3 ise z = 4 yoksa z = 5", "eğer x > 9 ise", '    "a"', "değilse eğer x > 4 ise", '    "b"', "değilse",
                             '    "c"', "", "x > 3 ise", "    x", "    z", "")
        self.assertEqual(cikti, "=> büyük\n=> 7\na\n=> b\n" + self.SON)


class TestKomutSatiriGuvenligi(unittest.TestCase):
    """Çıktı üreten komut kaynak dosyasını ezmez; ilgisiz seçenek ve fazla argüman sessizce yutulmaz; yanlış ada öneri verilir."""

    DOSYALAR = {
        "p.bal": 'yaz(argümanlar())\n', "q.bal": "yaz(2)\n", "merhaba.bal": "yaz(3)\n", "klasor.bal": "yaz(4)\n", "prog": "yaz(5)\n",
        "B.BAL": "yaz(6)\n", "veri.json": '{"a": 1}\n', "q.c": "int main(void) { return 0; }\n", "d.defter": "# Ders\n\n```petek\nyaz(1)\n```\n",
    }

    def setUp(self):
        import tempfile
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.klasor = gecici.name
        for ad, icerik in self.DOSYALAR.items():
            with open(os.path.join(self.klasor, ad), "w", encoding="utf-8") as f:
                f.write(icerik)
        os.mkdir(os.path.join(self.klasor, "klasor"))

    def _kos(self, *argv):
        import contextlib
        import io
        from petek import ana
        cikti, hata, onceki = io.StringIO(), io.StringIO(), os.getcwd()
        os.chdir(self.klasor)
        try:
            with contextlib.redirect_stdout(cikti), contextlib.redirect_stderr(hata):
                try:
                    kod = ana.main(list(argv))
                except SystemExit as e:
                    kod = e.code
        finally:
            os.chdir(onceki)
        for ad, icerik in self.DOSYALAR.items():
            with open(os.path.join(self.klasor, ad), encoding="utf-8", errors="replace") as f:
                self.assertEqual(f.read(), icerik, f"'{ad}' değişti: petek {' '.join(argv)}")
        return kod, cikti.getvalue(), hata.getvalue()

    def test_cikti_kaynak_dosyasinin_uzerine_yazilmaz(self):
        program = "bir Petek programının adı; çıktı onun üzerine yazılmaz."
        for argv, parca in (
            (["p.bal", "--html"], f"'p.bal' {program}"),
            (["html", "p.bal"], "petek html sayfa.html"),
            (["html", "yok.bal"], f"'yok.bal' {program}"),
            (["html", "veri.json"], "'veri.json' zaten var ve bir HTML dosyası değil; üzerine yazılmadı."),
            (["ogretici", "--html", "p.bal"], f"'p.bal' {program}"),
            (["ogretici", "html", "p.bal"], f"'p.bal' {program}"),
            (["html-ogretici", "p.bal"], f"'p.bal' {program}"),
            (["defter", "d.defter", "--html", "-o", "d.defter"], "'d.defter' bir Petek defterinin adı; çıktı onun üzerine yazılmaz."),
            (["defter", "d.defter", "--html", "-o", "veri.json"], "'veri.json' zaten var ve bir HTML dosyası değil"),
            (["derle", "p.bal", "-o", "p.bal"], f"'p.bal' {program}"),
            (["derle", "p.bal", "-o", "q.bal"], "petek derle p.bal -o <ad>"),
            (["derle", "p.bal", "-o", "veri.json"], "'veri.json' zaten var ve derlenmiş bir program değil; üzerine yazılmadı."),
            (["derle", "prog"], "'prog' zaten var ve derlenmiş bir program değil"),
            (["derle", "B.BAL"], f"'B.BAL' {program}"),
            (["derle", "klasor.bal"], "'klasor' adında bir klasör var; derlenen program bu ada yazılamaz."),
            (["derle", "p.bal", "-o", "yok/cikti"], "'yok' klasörü yok; derlenen program 'yok/cikti' yoluna yazılamaz."),
            (["derle", "p.bal", "-o", "yok/"], "'yok' klasörü yok"),
            (["derle", "p.bal", "-o", "klasor/"], "adında bir klasör var; derlenen program bu ada yazılamaz."),
            (["derle", "p.bal", "--c", "-o", "p.c"], "'p.c' derlenen programın adı olamaz: '.c' C kaynağının uzantısıdır."),
            (["derle", "p.bal", "-o", "yeni.c"], "Üretilen kaynağı görmek için: petek derle p.bal --c."),
            (["derle", "q.bal", "--c", "-o", "cikti"], "'q.c' zaten var ve Petek'in ürettiği bir dosya değil"),
        ):
            with self.subTest(argv=argv):
                kod, cikti, hata = self._kos(*argv)
                self.assertEqual((kod, cikti), (1, ""), hata)
                self.assertIn(parca, hata)
        # Programa verilmek istenmiş olabilir
        self.assertIn("petek p.bal -- --html", self._kos("p.bal", "--html")[2])

    def test_sistem_kipi_ciktisi_da_kaynagi_ezmez(self):
        for ad, icerik in (("s.bal", "# kip: sistem\nyazdır(1)\n"), ("s.c", "int elle(void) { return 1; }\n"), ("s.s", "elle:\n    ret\n")):
            with open(os.path.join(self.klasor, ad), "w", encoding="utf-8") as f:
                f.write(icerik)
        for argv, parca in (
            (["derle", "s.bal"], "'s.c' zaten var ve Petek'in ürettiği bir dosya değil"),
            (["derle", "s.bal", "--c"], "'s.c' zaten var ve Petek'in ürettiği bir dosya değil"),
            (["derle", "--yalnızca-asm", "s.bal"], "'s.s' zaten var ve Petek'in ürettiği bir dosya değil"),
            (["derle", "--asm", "s.bal", "-o", "s.bal"], "'s.bal' bir Petek programının adı"),
        ):
            with self.subTest(argv=argv):
                kod, cikti, hata = self._kos(*argv)
                self.assertEqual((kod, cikti), (1, ""), hata)
                self.assertIn(parca, hata)
        with open(os.path.join(self.klasor, "s.c"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "int elle(void) { return 1; }\n")

    def test_html_ciktisi_yeniden_uretilebilir(self):
        for hedef in ("sayfa.html", "sayfa"):  # ikincisi ilk üretimde yok, sonra kendi ürettiğimiz HTML
            for _ in range(2):
                self.assertEqual(self._kos("html", hedef)[0], 0)
                with open(os.path.join(self.klasor, hedef), encoding="utf-8") as f:
                    self.assertIn("<html", f.read(300).lower())

    def test_ilgisiz_secenek_ve_fazla_arguman_hatadir(self):
        for argv, parca in (
            (["p.bal", "--beyaz", "5"], "araya '--' koy: petek p.bal -- --beyaz 5"),
            (["--hızlı", "p.bal", "iki söz", "-n", "3"], "araya '--' koy: petek --hızlı p.bal -- 'iki söz' -n 3"),
            (["p.bal", "-o", "x.txt"], "'-o' seçeneği program çalıştırırken kullanılmaz; 'petek derle' ve 'petek defter' içindir."),
            (["p.bal", "-o", "x.txt"], "araya '--' koy: petek p.bal -- -o x.txt"),
            (["p.bal", "--json"], "'petek test' ve 'petek defter' içindir."),
            (["p.bal", "--hedef=c"], "'--hedef' seçeneği program çalıştırırken kullanılmaz; 'petek derle' içindir."),
            (["p.bal", "--te"], "Tanınmayan seçenek/argüman: --te"),  # kısaltma '--test' sayılmaz
            (["derle", "p.bal", "--html"], "'--html' seçeneği 'petek derle' ile kullanılmaz; 'petek html', 'petek ogretici' ve 'petek defter' içindir."),
            (["test", "--izle", "p.bal"], "'--izle' seçeneği 'petek test' ile kullanılmaz; program çalıştırma içindir."),
            (["test", "--web"], "'petek test' ile '--web' birlikte kullanılamaz"),
            (["derle", "p.bal", "q.bal"], "Fazla argüman: q.bal ('petek derle' tek argüman alır)."),
            (["python", "p.bal", "q.bal"], "Fazla argüman: q.bal"),
            (["lsp", "x"], "('petek lsp' argüman almaz)"),
        ):
            with self.subTest(argv=argv, parca=parca):
                kod, cikti, hata = self._kos(*argv)
                self.assertEqual((kod, cikti), (2, ""), hata)
                self.assertIn(parca, hata)
        for argv in (["p.bal", "--", "-o", "x", "--beyaz"], ["p.bal", "--hızlı", "--", "-o", "x", "--beyaz"]):
            with self.subTest(argv=argv):
                self.assertEqual(self._kos(*argv)[:2], (0, '["-o", "x", "--beyaz"]\n'))

    def test_yanlis_yazilan_secenek_komut_ve_dosyaya_oneri(self):
        for argv, kod, ipucu in (
            (["--hizlı", "p.bal"], 2, "Bunu mu demek istedin: '--hızlı'?"),
            (["prg.bal", "x"], 1, None),
            (["merhba.bal"], 1, "Bunu mu demek istedin: 'merhaba.bal'?"),
            (["merhaba"], 1, "Bunu mu demek istedin: 'merhaba.bal'?"),
            (["derle", "merhaba"], 1, "Bunu mu demek istedin: 'merhaba.bal'?"),
            (["derel", "p.bal"], 1, "Bunu mu demek istedin: 'petek derle'?"),
            (["çalıştır", "p.bal"], 1, "Programı çalıştırmak için dosyanın adını yazman yeter: petek p.bal"),
        ):
            with self.subTest(argv=argv):
                gelen, cikti, hata = self._kos(*argv)
                self.assertEqual((gelen, cikti), (kod, ""), hata)
                self.assertIn(ipucu, hata) if ipucu else self.assertNotIn("İpucu", hata)

    def test_yerlesik_donus_turleri_ve_subprocess_tembel_yukleme(self):
        import subprocess
        from petek.yerlesik import YERLESIK_DONUS_TURLERI
        for ad, beklenen in (
            ("değiştir", "metin"), ("ek", "metin"), ("eşle", "dizi"), ("süz", "dizi"), ("süzül", "dizi"),
            ("sıralan", "dizi"), ("terslen", "dizi"), ("tekilleş", "dizi"), ("anahtarlar", "dizi"),
            ("değerler", "dizi"), ("liste", "dizi"), ("kesir", "kesir"), ("girdi", "metin"), ("sayı_oku", "sayı"),
            ("dosya_yaz", "mantık"), ("dosya_ekle", "mantık"), ("dosya_sil", "mantık"), ("bekle", "boş"),
            ("doğrula", "boş"), ("temizle", "boş"), ("arı_başlat", "arı_görevi"), ("petek_kuyruğu", "petek_kuyruğu"),
            ("ileri", "dizi"), ("konum", "dizi"), ("açı", "sayı"), ("renk", "metin"), ("çizim_svg", "metin"),
        ):
            self.assertEqual(YERLESIK_DONUS_TURLERI.get(ad), beklenen, ad)
        # Duruma göre değişen türler eklenmez
        for degisken in ("ekle", "temizlen", "ters", "çıkar", "sil", "en_büyük", "en_küçük", "toplam", "çarpım", "ortalama", "json_çöz"):
            self.assertNotIn(degisken, YERLESIK_DONUS_TURLERI)
        # yerlesik.py içe aktarılırken subprocess yüklenmez
        r = subprocess.run(
            [sys.executable, "-c", "import sys, yerlesik; print('subprocess' in sys.modules)"],
            capture_output=True, text=True, timeout=15,
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "False")


class TestArilarVeProgramSonu(unittest.TestCase):
    """Arılar uçarken biten program ve arıdan 'çıkış' (yorumlayıcı ve --hızlı; derlenmiş program: test_derleme.TestAriDerleme)."""

    _cli = TestSistemYerlesikleri._cli

    def test_sure_sira_ve_program_sonu(self):
        from tests.test_derleme import ARI_ZAMAN_VAKALARI
        for ad, kod, cikis, cikti in ARI_ZAMAN_VAKALARI:
            for hizli in (False, True):
                with self.subTest(ad, hizli=hizli):
                    r = self._cli(kod, hizli=hizli)  # 30 sn süre sınırıyla
                    self.assertEqual(r.returncode, cikis, r.stdout + r.stderr)
                    if cikti is not None:
                        self.assertEqual((r.stdout.strip(), r.stderr), (cikti, ""))

    def test_yazan_arilar_varken_program_biter(self):
        """Python'un olağan kapanışı, çıktının kilidini tutan bir arı varken 'Fatal Python error' ile çöküyordu (kod 134)."""
        kod = ('işlev yazıcı(ad)\n    i = 0\n    doğru iken\n        yaz(ad, i)\n        i += 1\na = arı başlat yazıcı("a")\nb = arı başlat yazıcı("b")\n'
               'bekle(0.05)\nyaz("ana bitti")\n')
        for hizli in (False, True):
            for _ in range(4):
                r = self._cli(kod, hizli=hizli)
                self.assertEqual((r.returncode, r.stderr), (0, ""))
                self.assertEqual(r.stdout.count("ana bitti\n"), 1)

    def test_ayni_surecte_aridan_cikis(self):
        """Kabuk, defter ve sınamalar aynı süreçte koşar: arının çıkış isteği süreci değil, sonucu bekleyeni durdurur."""
        from petek.cevirici import cevir_ve_calistir
        kod = "işlev f()\n    çıkış(3)\na = arı başlat f()\nbekle(0.01)\ndene\n    a.bekle()\nyakala h\n    yaz(h)\n"
        for hizli in (False, True):
            with self.subTest(hizli=hizli), self.assertRaises(SystemExit) as h:
                calistir_ve_cikti_al(kod) if not hizli else cevir_ve_calistir(kod)
            self.assertEqual(h.exception.code, 3)

    def test_modul_olarak_calistirinca_cikis_kodu(self):
        """'python3 -m petek denetle hatalı.bal' de 1 koduyla biter (eskiden hep 0)."""
        import subprocess
        import tempfile
        kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with tempfile.TemporaryDirectory(prefix="petek_modul_") as td:
            os.symlink(kok, os.path.join(td, "petek"))
            for ad, kod, cikis in (("iyi", "yaz(1)\n", 0), ("kotu", "yaz(olmayan)\n", 1)):
                with open(os.path.join(td, ad + ".bal"), "w", encoding="utf-8") as f:
                    f.write(kod)
                r = subprocess.run([sys.executable, "-m", "petek", "denetle", ad + ".bal"], cwd=td, capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, cikis, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
