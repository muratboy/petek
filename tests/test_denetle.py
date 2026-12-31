"""
Petek Programlama Dili - Statik Denetleyici Birim ve Entegrasyon Testleri (test_denetle.py)

PGÖ 0002 ve PGÖ 0003 Aşama A gereksinimlerini sınar:
- Tanımsız adlar ve Türkçe/İngilizce ipuçları
- Bildirilen tür uyumluluğu ve atama kontrolleri
- Sabit genişlikli tamsayı aralık sınırları
- Boş değer ve 'belki' sarmalayıcısı
- İşlev parametresi, çağrı argüman sayısı/adları ve dönüş türleri
- Kalıp alanları ve metotları
- Kanonik biçim notları (tek düzeyli tamlama vs köşeli biçim)
- Türsüz dinamik kodda sıfır yanlış alarm
- ornekler/ dizininde SIFIR hata
"""

import unittest
import os
import sys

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

from petek.denetle import denetle_kaynak, denetle_cli, dosyalari_topla
from petek.ayristirici import SozdizimHatasi


class TestDenetleTemel(unittest.TestCase):
    """Tanımsız ad ve kapsam denetimleri."""

    def test_01_tanimli_degiskenler_ve_yerlesikler_hata_yok(self):
        kod = """
        değişken x = 10
        sabit Y = 20
        yazdır(x + Y)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_02_tanimsiz_degisken_hatasi(self):
        kod = """
        yazdır(tanimsiz_degisken)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'tanimsiz_degisken' adında bir değişken ya da işlev tanımlanmamış.", hatalar[0].mesaj)

    def test_03_tanimsiz_ad_ingilizce_ipucu(self):
        kod = """
        print(123)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("İngilizce 'print' yerine Türkçe 'yaz' kullanmalısın.", hatalar[0].ipucu)

    def test_03b_yaz_adli_degisken_uyarisi(self):
        # 'yaz' (ve eş adları) adlı değişken ekrana yazan işlevin üstünü örter: hata değil, uyarı
        for kod, ad, satir in (
            ("yaz = 30\nyazdır(yaz)\n", "yaz", 1),
            ('değişken yaz = "Haziran"\n', "yaz", 1),
            ("sabit yaz = 3\n", "yaz", 1),
            ("işlev f()\n    yaz = 3\n    döndür yaz\nyaz(f())\n", "yaz", 2),
            ("yaz, kış = 30, 5\n", "yaz", 1),
            ("yazdır = 5\n", "yazdır", 1),
        ):
            with self.subTest(kod=kod):
                hatalar, notlar = denetle_kaynak(kod)
                self.assertEqual(hatalar, [])
                self.assertEqual([(n.seviye, n.satir) for n in notlar], [("uyarı", satir)])
                self.assertIn(f"'{ad}' adlı değişken, ekrana yazan '{ad}' işlevinin üstünü örtüyor", notlar[0].mesaj)
                self.assertIn("başka bir ad", notlar[0].ipucu)
        # Kullanıcının kendi 'yaz' işlevi bilinçli bir tanımdır; sıradan kullanım ve öteki yerleşik adları uyarı vermez
        for kod in ('işlev yaz(x)\n    yazdır("<", x, ">")\nyaz(5)\n', 'yaz("a")\nyazdır("b")\n10 -> yaz\n',
                    "toplam = 0\nuzunluk = 3\n"):
            with self.subTest(kod=kod):
                self.assertEqual(denetle_kaynak(kod), ([], []))

    def test_04_tanimsiz_ad_benzer_onerisi(self):
        kod = """
        değişken sayac = 0
        sayacc += 1
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("sayac", hatalar[0].ipucu)

    def test_04b_oneri_kapsama_gore_ve_onbellekte_karismaz(self):
        # Öneriler önbellekte tutulur (dil sunucusu dosyayı her değişiklikte yeniden denetler). Aynı yanlış ad her
        # kapsamda yalnız orada görünen adlardan öneri alır; ikinci denetim (önbellekten) de aynıdır.
        kod = (
            "işlev f():\n"
            "    öğrenciler = [1]\n"
            "    yazdır(öğrenmenler)\n"
            "işlev g():\n"
            "    öğretmenler = 2\n"
            "    yazdır(öğrenmenler)\n"
            "yazdır(öğrenmenler)\n"
        )
        beklenen = [(3, "Bunu mu demek istedin: 'öğrenciler'?"), (6, "Bunu mu demek istedin: 'öğretmenler'?"),
                    (7, 'Bunu metin olarak yazmak istediysen tırnak içine al: "öğrenmenler"')]
        for _ in range(2):
            hatalar, _notlar = denetle_kaynak(kod)
            self.assertEqual([(h.satir, h.ipucu) for h in hatalar], beklenen)

    def test_05_dongu_degiskenleri_kapsamda_gecerli(self):
        kod = """
        1 .. 10 arası her i için:
            yazdır(i)

        liste = [1, 2, 3]
        liste içinden her eleman için:
            yazdır(eleman)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_06_liste_uretici_kapsami(self):
        kod = """
        kareler = [x * x her x için [1, 2, 3] eğer x > 1]
        yazdır(kareler)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_07_dene_yakala_hata_degiskeni_kapsamda(self):
        kod = """
        dene:
            yazdır(1 / 0)
        yakala e:
            yazdır(e)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)


class TestDenetleTurBildirimleri(unittest.TestCase):
    """Değişken ve sabitlerde tür bildirimleri ve uyumluluk."""

    def test_08_uyumlu_degisken_bildirimleri(self):
        kod = """
        değişken t: tam32 = 100
        değişken m: metin = "Petek"
        değişken b: mantık = doğru
        değişken g: gerçek64 = 3.14
        değişken say: sayı = 42
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_09_uyumsuz_degisken_atama_hatasi(self):
        kod = """
        değişken x: tam32 = "metin_değeri"
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'x' değişkenini 'tam32' olarak bildirdin, fakat 'metin' türünde değer atıyorsun.", hatalar[0].mesaj)

    def test_10_sonradan_uyumsuz_atama_hatasi(self):
        kod = """
        değişken s: metin = "ilk"
        s = 123
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'s' değişkeni 'metin' türünde, fakat 'tam' türünde değer atıyorsun.", hatalar[0].mesaj)

    def test_11_sabit_tekrar_atama_hatasi(self):
        kod = """
        sabit HIZ = 100
        HIZ = 200
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("Sabit olarak tanımlanmış 'HIZ' değerini değiştiremezsin.", hatalar[0].mesaj)

    def test_12_degeri_bos_bildirim(self):
        kod = """
        değişken x: tam32
        x = 5
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)


class TestDenetleSabitGenislikVeAralik(unittest.TestCase):
    """Sabit genişlikli türlerin aralık sınırları denetimi."""

    def test_13_dogal8_ve_bayt_aralik_disi(self):
        kod = """
        değişken b: doğal8 = 300
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("0 ile 255 arasında değer alabilir; 300 bu aralığın dışındadır", hatalar[0].mesaj)

    def test_14_dogal_negatif_deger_hatasi(self):
        kod = """
        değişken u: doğal32 = -1
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("0 ile 4294967295 arasında değer alabilir; -1 bu aralığın dışındadır", hatalar[0].mesaj)

    def test_15_tam8_sinir_disi_hatasi(self):
        kod = """
        değişken k: tam8 = 128
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("-128 ile 127 arasında değer alabilir; 128 bu aralığın dışındadır", hatalar[0].mesaj)

    def test_16_tam_tamsayi_turune_ondalikli_sayi_hatasi(self):
        kod = """
        değişken x: tam32 = 3.5
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'tam32' tamsayı türüne ondalıklı (3.5) değer atayamazsın.", hatalar[0].mesaj)

    def test_17_gecerli_sinir_degerleri(self):
        kod = """
        değişken a: tam8 = -128
        değişken b: tam8 = 127
        değişken c: bayt = 0
        değişken d: bayt = 255
        değişken e: tam16 = 32767
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)


class TestDenetleBelkiVeYokluk(unittest.TestCase):
    """'belki T' ve boş değer denetimleri."""

    def test_18_belki_olmayan_ture_bos_atama_hatasi(self):
        kod = """
        değişken x: tam32 = boş
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("boş değeri yalnızca 'belki tam32' türüne verilebilir.", hatalar[0].mesaj)

    def test_19_belki_turune_bos_atama_gecerli(self):
        kod = """
        değişken x: belki tam32 = boş
        değişken m: belki metin = "dolu"
        m = boş
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_20_belki_turune_uyumsuz_deger_hatasi(self):
        kod = """
        değişken x: belki tam32 = "metin"
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("belki tam32", hatalar[0].mesaj)


class TestDenetleIslevVeCagri(unittest.TestCase):
    """İşlev parametreleri, dönüş türü ve çağrı denetimleri."""

    def test_21_islev_donus_turu_dogru(self):
        kod = """
        işlev topla(a: tam32, b: tam32) tam32 döndürür:
            döndür a + b
        yazdır(topla(10, 20))
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_22_islev_donus_turu_uyumsuz_hatasi(self):
        kod = """
        işlev topla(a: tam32, b: tam32) tam32 döndürür:
            döndür "sonuç"
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'topla' işlevi 'tam32' döndürmeli, fakat 'metin' türünde değer döndürüyorsun.", hatalar[0].mesaj)

    def test_23_islev_bos_dondurme_hatasi(self):
        kod = """
        işlev sayi() tam32 döndürür:
            döndür
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'sayi' işlevi 'tam32' döndürmeli, fakat boş değer döndürüyorsun.", hatalar[0].mesaj)

    def test_24_islev_belki_bos_dondurme_gecerli(self):
        kod = """
        işlev ara(k: metin) belki tam32 döndürür:
            döndür boş
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_25_islev_ifade_govdeli_donus_turu(self):
        kod = """
        işlev kare(x: tam32) tam32 döndürür = x ** 2
        işlev hatali(x: tam32) tam32 döndürür = "metin"
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 1)
        self.assertIn("'hatali' işlevi 'tam32' döndürmeli, fakat 'metin' türünde değer döndürüyorsun.", hatalar[0].mesaj)

    def test_26_cagri_parametre_turu_uyumsuzlugu(self):
        kod = """
        işlev selamla(ad: metin)
            yazdır("Merhaba " + ad)

        selamla(123)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'selamla' işlevinin 'ad' parametresi 'metin' türünde, fakat 'tam' türünde değer verdin.", hatalar[0].mesaj)

    def test_27_cagri_eksik_arguman_hatasi(self):
        kod = """
        işlev topla(a, b)
            döndür a + b
        topla(5)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'b' parametresine değer verilmedi.", hatalar[0].mesaj)
        self.assertEqual(hatalar[0].ipucu, "'topla' işlevinin parametreleri: a, b")

    def test_28_cagri_fazla_arguman_hatasi(self):
        kod = """
        işlev tek_param(x)
            döndür x
        tek_param(1, 2, 3)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'tek_param' işlevi 1 parametre bekliyor, ancak 3 verildi.", hatalar[0].mesaj)

    def test_29_cagri_bilinmeyen_adli_arguman(self):
        kod = """
        işlev yap(hiz, yon = 1)
            döndür hiz
        yap(10, yanlis_ad: 2)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'yap' işlevinin 'yanlis_ad' adlı bir parametresi yok.", hatalar[0].mesaj)

    def test_30_yerlesik_cagri_arguman_sayisi(self):
        kod = """
        uzunluk()
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'koleksiyon' parametresine değer verilmedi.", hatalar[0].mesaj)

    def test_31_yerlesik_bilinmeyen_adli_arguman(self):
        kod = """
        sırala([3, 1, 2], olmayan_secenek: doğru)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'sırala' işlevinin 'olmayan_secenek' adlı bir parametresi yok.", hatalar[0].mesaj)


class TestDenetleKanonikNotVeTurIfadeleri(unittest.TestCase):
    """Kanonik tür biçimi notları ve tür ifadeleri."""

    def test_32_tek_duzeyli_dizi_kanonik_notu(self):
        kod = """
        değişken d: dizi[tam32] = [1, 2, 3]
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)
        self.assertEqual(len(notlar), 1)
        self.assertIn("'dizi[tam32]' yerine kanonik 'tam32 dizisi' biçimini kullanabilirsin.", notlar[0].mesaj)

    def test_33_tamlama_bicimi_kanoniktir_not_uretmez(self):
        kod = """
        değişken d: tam32 dizisi = [1, 2, 3]
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)
        self.assertEqual(len(notlar), 0)

    def test_34_ice_ice_ve_cok_parametreli_turler_kanoniktir(self):
        kod = """
        değişken matris: dizi[dizi[gerçek64]]
        değişken soz: sözlük[metin, tam32]
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)
        self.assertEqual(len(notlar), 0)

    def test_35_sabit_boyutlu_dizi_ve_kesit(self):
        kod = """
        değişken tampon: 8 bayt
        değişken gorunum: kesit bayt
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)
        self.assertEqual(len(notlar), 0)


class TestDenetleKalip(unittest.TestCase):
    """Kalıp alanı ve metot bildirimleri."""

    def test_36_kalip_alani_tur_bildirimi(self):
        kod = """
        kalıp Nokta:
            x: tam32 = 0
            y: tam32 = 0

            işlev sıfır_mı() mantık döndürür:
                döndür bu.x == 0 ve bu.y == 0

        n = Nokta()
        yazdır(n.sıfır_mı())
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_37_kalip_alani_uyumsuz_deger_hatasi(self):
        kod = """
        kalıp Nokta:
            x: tam32 = "metin"
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'x' değişkenini 'tam32' olarak bildirdin, fakat 'metin' türünde değer atıyorsun.", hatalar[0].mesaj)


class TestDenetleYanlisAlarmYok(unittest.TestCase):
    """Türsüz dinamik kodda sıfır yanlış alarm ilkesi."""

    def test_38_tur_belirtilmemis_dinamik_kod(self):
        kod = """
        değişken a = 10
        a = "şimdi metin"
        a = [1, 2, "karışık"]
        yazdır(a)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_39_islevler_ve_kalip_dinamik_kullanim(self):
        kod = """
        işlev topla(a, b)
            döndür a + b

        x = topla(1, 2)
        y = topla("a", "b")
        yazdır(x, y)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_yerlesikle_ayni_adli_islev_ve_kalip_kendi_turunu_verir(self):
        # Programdaki aynı adlı işlev ya da kalıp yerleşiğin üstünü örter: dönüş türü yerleşiğin tablosundan alınmaz
        for kod in (
            "işlev tarih() sayı döndürür\n    döndür 5\ndeğişken x: sayı = tarih()\nyazdır(x)\n",
            "işlev zaman() sayı döndürür\n    döndür 5\ndeğişken x: sayı = zaman()\nyazdır(x)\n",
            "işlev büyük_harf(m) sayı döndürür\n    döndür 1\ndeğişken x: sayı = büyük_harf(\"a\")\nyazdır(x)\n",
            "kalıp Tarih:\n    yıl = 0\ndeğişken t: Tarih = Tarih(2024)\nyazdır(t.yıl)\n",
        ):
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual([h.mesaj for h in hatalar], [])
        # Örtülmeyen yerleşikte tür yine denetlenir
        hatalar, _ = denetle_kaynak("değişken x: sayı = tarih()\nyazdır(x)\n")
        self.assertEqual(len(hatalar), 1)
        self.assertIn("'metin' türünde değer", hatalar[0].mesaj)

    def test_buyuk_ondalik_sabit_ic_hata_vermez(self):
        # 28 basamaklı bağlamda Decimal % 1 InvalidOperation fırlatıyordu (1e28, 1e30, 31 basamaklı 1...0.0)
        for kod in ("x = 1e30\nyazdır(x * 10)\n", "yazdır(1e28, 1e400, 1e-400)\n",
                    "x = 1000000000000000000000000000000.0\nyazdır(x)\n"):
            hatalar, _ = denetle_kaynak(kod)
            self.assertEqual([h.mesaj for h in hatalar], [], kod)

    def test_kurucu_degiskeni_atama_hedefiyle_ayni_adda(self):
        # Kurucu değişkeni kendi kapsamındadır; sonra atanan aynı adlı üst düzey değişken sayılmaz
        for kod in ("l = [1, 2]\nk = [k * 2 her k için l]\nyazdır(k)\n",
                    "l = [1, 2]\nt = [t her t için l eğer t > 1]\nyazdır(t)\n",
                    "l = [1, 2]\nm = {m: m * 10 her m için l}\nyazdır(m)\n",
                    "l = [1, 2]\nr = {r * 2 her r için l}\nyazdır(r)\n",
                    "n = [1 .. 3 arası her n için n * 10]\nyazdır(n)\n",
                    "p = {1 .. 3 arası her p için p: p * 10}\nyazdır(p)\n"):
            hatalar, _ = denetle_kaynak(kod)
            self.assertEqual([h.mesaj for h in hatalar], [], kod)
        # Gerçek kullanım-tanım öncesi hatası (kurucu içinde de) bildirilmeye devam eder
        hatalar, _ = denetle_kaynak("l = [1]\nyazdır(k)\nk = [k her k için l]\na = [x + b her x için l]\nb = 5\n")
        self.assertEqual([(h.satir, h.mesaj) for h in hatalar],
                         [(2, "'k' değişkenini tanımından önce kullanıyorsun."),
                          (4, "'b' değişkenini tanımından önce kullanıyorsun.")])

    def test_40_ornekler_dizininde_sifir_hata(self):
        """KABUL ÖLÇÜTÜ: ornekler/ dizini içindeki tüm var olan kodlarda SIFIR hata çıkmalı."""
        ornekler_yolu = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ornekler")
        if os.path.exists(ornekler_yolu):
            kod = denetle_cli([ornekler_yolu])
            self.assertEqual(kod, 0, "ornekler/ dizininde sıfır hata olmalı!")


class TestDenetleAsciiVeCli(unittest.TestCase):
    """ASCII ikizleri ve CLI çıkış kodu testleri."""

    def test_41_ascii_ikizleri(self):
        kod = """
        degisken a: dogal8 = 10
        degisken g: gercek64 = 2.5
        degisken m: mantik = dogru

        islev iki_kat(x: tam32) tam32 dondurur = x * 2
        yazdir(iki_kat(a))
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0)

    def test_42_ok_ile_donus_turu_yasak(self):
        kod = """
        işlev topla(a: tam32) -> tam32:
            döndür a
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("dönüş türü '->' ile belirtilmez", hatalar[0].mesaj)

    def test_43_hal_ekli_adli_argumanlar_yerlesik_ve_kullanici(self):
        kod = """
        yazdır(aralık(başlangıçtan: 1, bitişe: 5))
        yazdır(yuvarla(sayıyı: 3.14159, basamağa: 2))

        işlev aktar(kaynak, hedef):
            döndür kaynak + " -> " + hedef

        yazdır(aktar(kaynaktan: "A", hedefe: "B"))
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0, f"Hal ekli adlı argümanlar hata vermemeli: {[h.mesaj for h in hatalar]}")

    def test_44_ekle_hal_eki_tek_hata(self):
        kod = """
        değişken l = [1]
        ekle(listeye: l, elemanı: 2)
        """
        hatalar, notlar = denetle_kaynak(kod)
        # Sadece 'listeye' hatalı olmalı; 'elemanı' eleman parametresiyle eşleştiği için kabul edilmeli
        self.assertEqual(len(hatalar), 1)
        self.assertIn("'ekle' işlevinin 'listeye' adlı bir parametresi yok.", hatalar[0].mesaj)

    def test_45_sozluk_parametreli_turler(self):
        kod = """
        değişken yaşlar: sözlük[metin, tam32] = {"Ali": 12, "Ayşe": 15}
        değişken boş_sözlük: sözlük[metin, tam32] = {}
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertEqual(len(hatalar), 0, f"Parametreli sözlük değişmezi hata vermemeli: {[h.mesaj for h in hatalar]}")

    def test_46_sozluk_anahtar_ve_deger_uyumsuzlugu(self):
        kod_anahtar = """
        değişken yaşlar: sözlük[metin, tam32] = {100: 12}
        """
        hatalar, _ = denetle_kaynak(kod_anahtar)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("Sözlük anahtarı 'metin' türünde olmalı", hatalar[0].mesaj)

        kod_deger = """
        değişken yaşlar: sözlük[metin, tam32] = {"Ali": "on iki"}
        """
        hatalar2, _ = denetle_kaynak(kod_deger)
        self.assertGreaterEqual(len(hatalar2), 1)
        self.assertIn("Sözlük değeri 'tam32' türünde olmalı", hatalar2[0].mesaj)

    def test_47_dizi_parametreli_turler_ve_eleman_uyumsuzlugu(self):
        kod_gecerli = """
        değişken sayılar: tam32 dizisi = [10, 20, 30]
        değişken boş_dizi: tam32 dizisi = []
        """
        hatalar, _ = denetle_kaynak(kod_gecerli)
        self.assertEqual(len(hatalar), 0)

        kod_uyumsuz = """
        değişken a: tam32 dizisi = [1, "x"]
        """
        hatalar_u, _ = denetle_kaynak(kod_uyumsuz)
        self.assertGreaterEqual(len(hatalar_u), 1)
        self.assertIn("Dizi elemanı 'tam32' türünde olmalı, fakat 'metin' türünde değer verildi.", hatalar_u[0].mesaj)

    def test_48_sabit_boyutlu_dizi_uzunluk_ve_tur_uyumsuzlugu(self):
        kod_gecerli = """
        değişken b: 4 bayt = [1, 2, 3, 4]
        """
        hatalar, _ = denetle_kaynak(kod_gecerli)
        self.assertEqual(len(hatalar), 0)

        kod_uzunluk = """
        değişken b: 4 bayt = [1, 2]
        """
        hatalar_uz, _ = denetle_kaynak(kod_uzunluk)
        self.assertGreaterEqual(len(hatalar_uz), 1)
        self.assertIn("'4 bayt' türü 4 eleman bekliyor, ancak 2 eleman verildi.", hatalar_uz[0].mesaj)

        kod_aralik = """
        değişken b: 4 bayt = [1, 2, 3, 300]
        """
        hatalar_ar, _ = denetle_kaynak(kod_aralik)
        self.assertGreaterEqual(len(hatalar_ar), 1)
        self.assertIn("300 bu aralığın dışındadır", hatalar_ar[0].mesaj)

    def test_49_cli_ozet_satiri_en_sonda_basilir(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        # Hem not (kanonik dizi) hem hata içeren bir kod
        kod = """
        değişken d: dizi[tam32] = [1, "x"]
        """
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".bal", delete=False) as f:
            f.write(kod)
            temp_path = f.name

        try:
            out_err = io.StringIO()
            with redirect_stderr(out_err):
                ret = denetle_cli([temp_path])
            self.assertEqual(ret, 1)
            cikti = out_err.getvalue().strip().splitlines()
            # En son satır özet satırı olmalı
            son_satir = cikti[-1]
            self.assertTrue("✗" in son_satir and "hata" in son_satir and "not" in son_satir, f"Son satır özet olmalı: {son_satir}")
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_50_egitim_kipi_tanimindan_once_cagri_olumlu(self):
        """Eğitim kipinde en üst düzeyde daha sonra tanımlanan işlev veya kalıp çağrısı hata verir."""
        kod_islev = """
        yazdır(kare(3))

        işlev kare(x):
            döndür x * x
        """
        hatalar, _ = denetle_kaynak(kod_islev)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'kare' işlevini tanımından önce çağırıyorsun.", hatalar[0].mesaj)
        self.assertIn("İşlev tanımını çağrının üstüne taşı.", hatalar[0].ipucu)

        kod_kalip = """
        değişken n = Nokta(1, 2)

        kalıp Nokta:
            x = 0
            y = 0
        """
        hatalar_k, _ = denetle_kaynak(kod_kalip)
        self.assertGreaterEqual(len(hatalar_k), 1)
        self.assertIn("'Nokta' kalıbını tanımından önce çağırıyorsun.", hatalar_k[0].mesaj)
        self.assertIn("Kalıp tanımını çağrının üstüne taşı.", hatalar_k[0].ipucu)

    def test_51_egitim_kipi_tanimindan_once_cagri_olumsuz_yanlis_alarm_yok(self):
        """İşlev gövdesi içi çağrılar, yerleşik gölgeleme ve önceki tanımlar yanlış alarm üretmemelidir."""
        # 1. İşlev gövdesi içinde ileri çağrı (karşılıklı özyineleme veya fonksiyonlar arası çağrı)
        kod_govde_ici = """
        işlev f(x):
            döndür g(x)

        işlev g(x):
            döndür x + 1

        yazdır(f(5))
        """
        hatalar_g, _ = denetle_kaynak(kod_govde_ici)
        self.assertEqual(len(hatalar_g), 0)

        # 2. Yerleşik bir adı gölgeleyen sonraki tanım (çağrıldığı anda yerleşik çağrılır)
        kod_yerlesik = """
        yazdır(mutlak(-5))

        işlev mutlak(x):
            döndür x
        """
        hatalar_y, _ = denetle_kaynak(kod_yerlesik)
        self.assertEqual(len(hatalar_y), 0)

        # 3. Önce tanımlanmış olan işlev
        kod_normal = """
        işlev topla(a, b):
            döndür a + b

        yazdır(topla(2, 3))
        """
        hatalar_n, _ = denetle_kaynak(kod_normal)
        self.assertEqual(len(hatalar_n), 0)

    def test_52_s15_egitim_kipi_kapsam_sabit_070_kacaklari(self):
        """S15: Üst düzey erken kullanım, döngü ve tanımda sabit ezme, => varsayılanı ve 0.7.0 kaldırmaları."""
        kod_hatali = """
yazdır(sonradan)
sonradan = 42
sabit x = 10
1 .. 3 arası her x için:
    yazdır(x)
x = 99
s = {"a": 1}
yazdır(s.a)
s.a = 2
[1, 2].eklen(3)
eklen([1], 2)
f = (a, b = olmayan_xyz) => a + b
"""
        hatalar, _ = denetle_kaynak(kod_hatali)
        mesajlar = "\n".join(h.mesaj for h in hatalar)
        self.assertIn("'sonradan' değişkenini tanımından önce kullanıyorsun.", mesajlar)
        self.assertGreaterEqual(mesajlar.count("Sabit olarak tanımlanmış 'x'"), 2)
        self.assertIn('Sözlükte nokta erişimi desteklenmiyor; s["a"] yaz.', mesajlar)
        self.assertGreaterEqual(mesajlar.count("'eklen' işlevi 0.7.0 sürümünde kaldırıldı."), 2)
        self.assertIn("'olmayan_xyz' adında bir değişken ya da işlev tanımlanmamış.", mesajlar)

        # Yanlış alarm olmamalı: işlev içi sonradan tanımlı küresel ve sözlükte UFCS
        kod_temiz = """
işlev f():
    yazdır(sonra_tanimli)
sonra_tanimli = 42
s = {"a": 1}
yazdır(s.uzunluk())
f()
"""
        hatalar_temiz, _ = denetle_kaynak(kod_temiz)
        self.assertEqual(hatalar_temiz, [])

    def test_53_engelli_cagri_belki_turu_ve_ic_denetim(self):
        """Engelli çağrı ')ma'/'me' belki T dönüş türü, uyumluluk düzeltmesi ve iç hata yakalama."""
        kod_gecerli = """
işlev topla(a: tam, b: tam) tam döndürür:
    döndür a + b
işlev bul(x: tam) belki tam döndürür:
    döndür x
değişken k: mantık = doğru
değişken x: belki tam = topla(1, 2)ma(k)
değişken y: belki tam = bul(5)me(k)
değişken z: tam = topla(1, 2)ma(k) boşsa 0
yazdır("selam")ma(k)
"""
        hatalar_ok, _ = denetle_kaynak(kod_gecerli)
        self.assertEqual(hatalar_ok, [], [h.mesaj for h in hatalar_ok])

        kod_hatali = """
işlev topla(a: tam, b: tam) tam döndürür:
    döndür a + b
değişken k: mantık = doğru
değişken kesin: tam = topla(1, 2)ma(k)
değişken a = topla(1)ma(bilinmeyen_kosul)
değişken b = bilinmeyen_fn()me(k)
"""
        hatalar, _ = denetle_kaynak(kod_hatali)
        mesajlar = "\n".join(h.mesaj for h in hatalar)
        self.assertIn("belki tam", mesajlar)
        self.assertIn("'bilinmeyen_kosul'", mesajlar)
        self.assertIn("'bilinmeyen_fn'", mesajlar)
        self.assertIn("'b' parametresine değer verilmedi.", mesajlar)


class TestDenetleYeniSozdizimi(unittest.TestCase):
    """Çoklu atama, seçim aralık/çoklu deseni, değer üreten seçim ifadesi ve boru '_' (2026-11-30)."""

    def test_gecerli_programlarda_yanlis_alarm_yok(self):
        from petek.tests.test_cevirici import YENI_SOZDIZIMI_VAKALARI
        from petek import web
        for ad, kod in YENI_SOZDIZIMI_VAKALARI:
            # 'dene' içinde bilerek yakalanan kesin hatalar (ör. tanımsız ad) denetimde de raporlanır
            if web.petek_kodu_calistir(kod)["hata"] or kod.startswith("dene"):
                continue
            with self.subTest(ad):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual([h.mesaj for h in hatalar], [])

    def test_coklu_atama_hedefleri_tanimlanir_ve_kurallar_isler(self):
        hatalar, _ = denetle_kaynak("değişken ilk, ikinci = 1, 2\nyazdır(ilk + ikinci)\nişlev f()\n    a, b = [3, 4]\n    döndür a + b\nyazdır(f())\n")
        self.assertEqual(hatalar, [])
        hatalar, _ = denetle_kaynak("sabit A, B = 1, 2\nA, x = 3, 4\n")
        self.assertEqual([(h.satir, h.mesaj) for h in hatalar], [(2, "Sabit olarak tanımlanmış 'A' değerini değiştiremezsin.")])

    def test_degismez_cozme_uyusmazliklari(self):
        vakalar = [
            ("a, b = [1, 2, 3]\n", "Çözülecek listede 3 öğe var, ancak 2 hedef verildi."),
            ('a, b, c = "ab"\n', "Çözülecek metinde 2 karakter var, ancak 3 hedef verildi."),
            ("a, b = 5\n", "sayı türü çoklu atamada çözülemez."),
        ]
        for kod, mesaj in vakalar:
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual([h.mesaj for h in hatalar], [mesaj])

    def test_secim_araligi_karma_uclar(self):
        for kod in ('5 değerine göre:\n    1 .. "z" ise yazdır(1)\n',
                    "5 değerine göre:\n    doğru .. 3 ise yazdır(1)\n",
                    'r = 5 değerine göre:\n    1 .. "z" ise 1\n    değilse 2\n'):
            with self.subTest(kod=kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual([h.mesaj for h in hatalar], ["Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır."])

    def test_secim_ifadesi_icindeki_adlar_denetlenir(self):
        hatalar, _ = denetle_kaynak('r = 1 değerine göre:\n    1 .. sınr ise "a"\n    değilse olmayan\n')
        mesajlar = [h.mesaj for h in hatalar]
        self.assertIn("'sınr' adında bir değişken ya da işlev tanımlanmamış.", mesajlar)
        self.assertIn("'olmayan' adında bir değişken ya da işlev tanımlanmamış.", mesajlar)

    def test_ortaklik_cagrisi_denetimi(self):
        kod = (
            'kalıp Kutu:\n'
            '    renk = ""\n'
            'k1 = Kutu("mavi")\n'
            'k2 = Kutu("mavi")\n'
            'değişken a: mantık = k1.renk_daş(k2)\n'
            'değişken b: mantık = uzunluk_daş("ab", "cd")\n'
            'değişken c: mantık = yuvarla_daş(1.234, 1.239, basamak: 2)\n'
            'değişken d: mantık = "ab".uzunluk_deş("cd")\n'
            'yazdır(a, b, c, d)\n'
        )
        hatalar, _ = denetle_kaynak(kod)
        self.assertEqual([h.mesaj for h in hatalar], [])
        hatalar2, _ = denetle_kaynak('uzunluk_daş("tek")\n')
        self.assertEqual(len(hatalar2), 1)
        self.assertIn("en az 2", hatalar2[0].mesaj)
        hatalar3, _ = denetle_kaynak('kalıp K:\n    x = 1\nk = K(1)\nk.x_daş(k, ekstra: 1)\n')
        self.assertEqual(len(hatalar3), 1)
        self.assertIn("adlı argüman kullanılamaz", hatalar3[0].mesaj)

    def test_egitim_olmazsa_denetimi(self):
        kod = (
            'a = sayı("42") olmazsa 0\n'
            'b = (10 // 0) olmazsa h => "Hata: {h}"\n'
            'işlev f(s):\n'
            '    v = sayı(s) olmazsa döndür\n'
            '    döndür v\n'
            'g = s => sayı(s) olmazsa döndür\n'
            'yazdır(a, b, f("1"), g("2"))\n'
        )
        hatalar, _ = denetle_kaynak(kod)
        self.assertEqual([h.mesaj for h in hatalar], [])
        hatalar_ust, _ = denetle_kaynak('x = sayı("1") olmazsa döndür\n')
        self.assertEqual(len(hatalar_ust), 1)
        self.assertIn("yalnızca işlev içinde", hatalar_ust[0].mesaj)

    def test_cagri_sonu_ekleri_denetimi(self):
        kod = (
            'işlev bul(k):\n'
            '    döndür k\n'
            'işlev isle(x):\n'
            '    döndür x * 2\n'
            'l = [1].ekle(2)yip\n'
            'r = bul(3)unca(isle)\n'
            'yazdır(l, r)\n'
        )
        hatalar, _ = denetle_kaynak(kod)
        self.assertEqual([h.mesaj for h in hatalar], [])
        h_argsiz, _ = denetle_kaynak('işlev f():\n    döndür 1\nf()ıp\n')
        self.assertEqual(len(h_argsiz), 1)
        self.assertIn("en az bir alıcı veya konumsal argüman", h_argsiz[0].mesaj)
        h_tanimsiz, _ = denetle_kaynak('işlev f(x):\n    döndür x\nf(1)ince(olmayan_fn)\n')
        self.assertEqual(len(h_tanimsiz), 1)
        self.assertIn("olmayan_fn", h_tanimsiz[0].mesaj)


    def test_egitim_kullan_modul_ve_kalip_uye_denetimi(self):
        import tempfile

        with tempfile.TemporaryDirectory(prefix="petek_denetle_mod_") as td:
            kutup = os.path.join(td, "kutup")
            paket = os.path.join(kutup, "sayac")
            os.makedirs(paket)
            with open(os.path.join(paket, "sayac.bal"), "w", encoding="utf-8") as fh:
                fh.write(
                    "işlev topla(a, b)\n"
                    "    döndür a + b\n"
                    "kalıp Kutu:\n"
                    "    x = 1\n"
                    "    işlev değer()\n"
                    "        döndür bu.x\n"
                )
            ana_yol = os.path.join(td, "ana.bal")
            eski = os.environ.get("PETEK_YOL")
            try:
                os.environ["PETEK_YOL"] = kutup
                # 1. Geçerli kullanım: yeni 'ad olarak' ve eski 'olarak ad' sırası sıfır hata
                for kullan_satiri in ('kullan "sayac" s olarak', 'kullan sayac s olarak', 'kullan "sayac" olarak s'):
                    hatalar_ok, _ = denetle_kaynak(
                        f'{kullan_satiri}\n'
                        'k = s.Kutu(5)\n'
                        'yaz(s.topla(1, 2), k.değer(), k.x_daş(k))\n',
                        dosya_adi=ana_yol,
                    )
                    self.assertEqual([h.mesaj for h in hatalar_ok], [], kullan_satiri)

                # 2. Bulunamayan modül, takma adlı kullanımda tanımsız ad, olmayan üye/metot ve yanlış argüman sayısı
                hatalar, _ = denetle_kaynak(
                    'kullan "olmayan_mod" olarak x\n'
                    'kullan "sayac" olarak s\n'
                    'yazz(1)\n'
                    'yaz(s.olmayan_fn())\n'
                    'yaz(s.topla(1))\n'
                    'k = s.Kutu(5)\n'
                    'yaz(k.olmayan_metot())\n',
                    dosya_adi=ana_yol,
                )
                mesajlar = "\n".join(h.mesaj for h in hatalar)
                self.assertIn("'olmayan_mod' kovanı (modülü) bulunamadı.", mesajlar)
                self.assertIn("'yazz' adında bir değişken ya da işlev tanımlanmamış.", mesajlar)
                self.assertIn("'s' modülünde 'olmayan_fn' adında bir üye bulunamadı.", mesajlar)
                self.assertIn("'b' parametresine değer verilmedi.", mesajlar)
                self.assertIn("'Kutu' kalıbında 'olmayan_metot' adında bir alan veya metot bulunamadı.", mesajlar)
            finally:
                if eski is None:
                    os.environ.pop("PETEK_YOL", None)
                else:
                    os.environ["PETEK_YOL"] = eski

        # Metotlu kalıpta _daş çağrısı sözlük-anahtar yineleme hatasıyla çökmemeli
        hatalar_das, _ = denetle_kaynak(
            'kalıp K:\n    x = 1\n    işlev al()\n        döndür bu.x\nk = K(1)\nyaz(k.x_daş(k), k.al())\n'
        )
        self.assertEqual([h.mesaj for h in hatalar_das], [])

        # Kalıp metotları ve alanları, metot gövdesindeki yerleşikleri (sil, metin vb.) gölgelememeli
        hatalar_golge, _ = denetle_kaynak(
            'kalıp Depo:\n'
            '    metin = ""\n'
            '    veriler = {}\n'
            '    işlev sil(anahtar)\n'
            '        sil(bu.veriler, anahtar)\n'
            '        bu.metin = metin(anahtar)\n'
            'd = Depo()\n'
            'd.sil("a")\n'
        )
        self.assertEqual([h.mesaj for h in hatalar_golge], [])


        # Kalıp alanı üst düzey işlev/sabit/yerleşikle aynı adda olabilir (üst kapsamı değiştirmez)
        hatalar_alan, notlar_alan = denetle_kaynak(
            'sabit esik = 10\n'
            'işlev medyan(x)\n'
            '    döndür x\n'
            'kalıp Ozet:\n'
            '    esik = 0\n'
            '    medyan = 0.0\n'
            '    yaz = ""\n'
            'o = Ozet(1, 2.5, "ok")\n'
            'yaz(o.esik, o.medyan, o.yaz, medyan(3))\n'
        )
        self.assertEqual([h.mesaj for h in hatalar_alan], [])
        self.assertEqual(notlar_alan, [])

        # İç içe kalıp alanlarında (bu.alt.olmayan() / d.alt.olmayan()) metot denetimi
        hatalar_ic, _ = denetle_kaynak(
            'kalıp Motor:\n'
            '    işlev calistir()\n'
            '        döndür 1\n'
            'kalıp Arac:\n'
            '    motor = Motor()\n'
            '    işlev test()\n'
            '        döndür bu.motor.calistir() + bu.motor.olmayan_metot()\n'
            'a = Arac()\n'
            'yaz(a.test(), a.motor.baska_yok())\n'
        )
        mesajlar_ic = "\n".join(h.mesaj for h in hatalar_ic)
        self.assertIn("'Motor' kalıbında 'olmayan_metot' adında bir alan veya metot bulunamadı.", mesajlar_ic)
        self.assertIn("'Motor' kalıbında 'baska_yok' adında bir alan veya metot bulunamadı.", mesajlar_ic)
        self.assertNotIn("calistir", mesajlar_ic)


def _oku(yol):
    with open(yol, encoding="utf-8") as f:
        return f.read()


def _iki_yoldan(td, kod):
    """(yorumlayıcının hatası ya da None, denetimin hataları)"""
    import contextlib
    import io
    from petek.ayristirici import SozdizimCozumleyici
    from petek.belirtec import SozcukCozumleyici
    from petek.hata import PetekHatasi
    from petek.yorumlayici import Yorumlayici

    yol = os.path.join(td, "ana.bal")
    with open(yol, "w", encoding="utf-8") as fh:
        fh.write(kod)
    hata, soz = None, SozcukCozumleyici(kod, dosya_adi=yol)
    ast = SozdizimCozumleyici(soz.belirtecleri_al(), dosya_adi=yol, kaynak_kod=soz.kaynak_kod).ayristir()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            Yorumlayici(dosya_adi=yol, kaynak_kod=soz.kaynak_kod).yorumla(ast)
    except PetekHatasi as e:
        hata = e
    return hata, denetle_kaynak(kod, dosya_adi=yol)[0]


class TestDenetleKullan(unittest.TestCase):
    """'kullan' satırının getirdiği adlar denetimde de çalışırkenki gibi bağlanır (2026-12-23). Eskiden bütün 'kullan'lar
    program başında yüklenmiş sayılıyordu: 'dene', 'eğer' ya da işlev içindekilerin adları tanımsız, sonradan değer verilen ad
    'tanımından önce' kullanılmış görünüyor, iki kovanın aynı adlı işlevinden ilki geçerli sanılıyordu. Programlar
    yorumlayıcıda da çalıştırılır: geçerli olan çalışmalı, hatalı olan bildirilen satırda durmalı."""

    KOVANLAR = {
        "a.bal": "X = 1\nsabit S = 7\nişlev f(x) = x\nkalıp N:\n    x = 0\n    işlev uzak() = 1\n",
        "b.bal": "X = 2\nişlev f(x, y) = x + y\nkalıp N:\n    y = 0\n    işlev yakın() = 1\n",
        "ara.bal": 'kullan "a"\nZ = X + 1\n',
        "adlar.bal": "işlev ekle(a, b, c) = a + b + c\nişlev uzunluk(a, b) = a + b\nters = 5\n",
        "kosul.bal": 'eğer doğru ise\n    K = 1\nher i içinde [1, 2]\n    D = i\ndene\n    hata_fırlat("x")\nyakala hh\n    Y = 1\n',
        "kisa.bal": "işlev f(x) = x\nf = (a, b) => a + b\n",
        "geo.bal": "kalıp Nokta:\n    x = 0\n    işlev uzak() = bu.x\nişlev yap(a) Nokta döndürür\n    döndür Nokta(a)\n",
        "hesap.bal": 'ad = "a"\nkullan "{ad}"\n',
        "daire1.bal": 'A1 = 1\nkullan "daire2"\n',
        "daire2.bal": 'B1 = 2\neğer yanlış ise\n    kullan "daire1"\n',
        "bozuk.bal": "işlev f(x\n    döndür x\n",
        "eksik.bal": 'işlev f(x) = x\nkullan "yok_kovan"\n',
        "istege_bagli.bal": 'işlev f(x) = x\ndene\n    kullan "yok_kovan"\nyakala h\n    yaz(h)\n',
    }

    GECERLI = {
        # 'kullan' nerede durursa dursun adları oradan sonra tanımlıdır
        "dene içinde": 'dene\n    kullan "a"\nyakala h\n    yaz(h)\nyaz(f(1), X)\n',
        "yakala içinde": 'dene\n    hata_fırlat("x")\nyakala h\n    kullan "a"\nyaz(f(1))\n',
        "eğer içinde, takma ad": 'eğer doğru ise\n    kullan "a" m olarak\nyaz(m.f(1))\n',
        "seçim içinde": 'x = 1\nx değerine göre\n    1 ise\n        kullan "a"\n    değilse\n        yaz(0)\nyaz(f(3))\n',
        "döngü içinde": 'her i içinde [1]\n    kullan "a"\n    yaz(f(i))\nyaz(X)\n',
        "işlev içinde": 'işlev g()\n    eğer doğru ise\n        kullan "a"\n    döndür f(1)\nyaz(g())\n',
        "kalıp metodunda": 'kalıp K:\n    y = 1\n    işlev g()\n        kullan "a"\n        döndür f(bu.y)\nyaz(K(5).g())\n',
        "işlevde, dıştaki aynı ad": 'işlev f(x, y) = x\nişlev g()\n    a = f(1, 2)\n    kullan "a"\n    döndür f(1) + a.X\nyaz(g())\n',
        "sonraki turda": 'hazır = yanlış\n2 kez tekrarla\n    eğer hazır ise\n        yaz(f(1))\n    değilse\n        kullan "a"\n        hazır = doğru\n',
        "sonraki turda, sonra da tanımlı": 'hazır = yanlış\n2 kez tekrarla\n    eğer hazır ise\n        yaz(N(1).uzak())\n    değilse\n        kullan "a"\n        hazır = doğru\nkalıp N:\n    w = 1\n',
        # Gövdesi sonra çalışanlar aşağıdaki 'kullan'ı görür
        "işlev önce": 'işlev g() = f(1)\nkullan "a"\nyaz(g())\n',
        "varsayılan değer önce": 'işlev g(x = X) = x\nkullan "a"\nyaz(g())\n',
        "iç işlev önce": 'işlev g()\n    işlev i() = f(1)\n    kullan "a"\n    döndür i()\nyaz(g())\n',
        # Kovandan gelen ad sıradan değişkendir
        "okunup sonra atanan": 'kullan "a"\nyaz(X)\nX = 5\nyaz(X)\n',
        "ara kovandan, bileşik atama": 'kullan "ara"\nX += 1\nX = X * 2\nyaz(X, Z)\n',
        "sabite atama": 'kullan "a"\nS = 5\nişlev g()\n    S = 6\n    döndür S\nyaz(S, g())\n',
        "kovanın adı değişken": 'kullan "a"\na = 0\na += 1\nyaz(a)\n',
        "üyeye atama": 'kullan "a" m olarak\nişlev g() = m.yeni\nm.yeni = 5\nm.f = (a, b) => a + b\nyaz(g(), m.f(1, 2))\n',
        # Aynı adı birden çok tanım bağlıyor: sonra çalışan geçerli
        "sonra yüklenen": 'kullan "a"\nkullan "b"\nyaz(f(1, 2), a.f(1), b.f(1, 2))\n',
        "aynı takma ad": 'kullan "a" m olarak\nn = m.N(1)\nkullan "b" m olarak\nyaz(m.f(1, 2), n.uzak(), m.N(2).yakın())\n',
        "arada çalışan işlev": 'kullan "a"\nişlev g(x) = f(x)\nyaz(g(1))\nişlev k() = f(1, 2)\nkullan "b"\nyaz(k())\n',
        "kendi işlevi üstüne": 'işlev f(x, y, z) = z\nkullan "a"\nyaz(f(2))\nişlev f(x, y) = x * y\nyaz(f(2, 3))\n',
        "koşullu iki kovan": 'k = doğru\neğer k ise\n    kullan "a"\ndeğilse\n    kullan "b"\nyaz(f(1))\n',
        "yüklenmeyen dal": 'işlev f(x, y, z) = x\neğer yanlış ise\n    kullan "a"\nyaz(f(1, 2, 3))\n',
        "kovanda işlev üstüne": 'kullan "kisa"\nyaz(f(1, 2))\n',
        "yerleşik adlı işlev": 'yaz(uzunluk([1]))\nkullan "adlar"\nyaz(ekle(1, 2, 3), uzunluk(1, 2), ters)\n',
        "kovanda koşullu ad": 'kullan "kosul"\nyaz(K, D, i, Y)\n',
        # Kovanın kalıpları
        "kalıp dönüş türü": 'kullan "geo" g olarak\nkalıp Nokta:\n    a = 1\nn = g.yap(3)\nyaz(n.uzak(), g.yap(4).uzak(), Nokta(2).a)\n',
        "eski kalıbın örneği": 'kullan "geo"\neski = yap(3)\nkalıp Nokta:\n    a = 1\nyaz(eski.uzak(), Nokta(2).a)\n',
        "takma adlı tür": 'kullan "geo" g olarak\nkullan "geo" k olarak\ndeğişken n: g.Nokta = k.Nokta(1)\nyaz(n.x)\n',
        "takma adlı türün dizisi": 'kullan "geo" g olarak\ndeğişken l: g.Nokta dizisi = [g.Nokta(1), g.yap(2)]\ndeğişken b: belki g.Nokta = boş\nb = g.yap(3)\nyaz(l[0].x, b.x)\n',
        # Adları bilinmeyen kovan
        "isteğe bağlı kovan": 'var = doğru\ndene\n    kullan "yok_kovan"\nyakala h\n    var = yanlış\neğer var ise\n    yaz(yk(1))\n',
        "isteğe bağlı kovanı olan kovan": 'kullan "istege_bagli"\nyaz(f(1))\ndene\n    kullan "eksik"\nyakala h\n    yaz(h)\n',
        "hesaplanan ad": 'kullan "hesap"\nyaz(f(1))\nad = "b"\nkullan "{ad}" m olarak\nyaz(m.f(1, 2))\n',
        "birbirini anan kovanlar": 'kullan "daire1"\nkullan "daire2" m olarak\nyaz(A1, B1, m.B1)\n',
    }

    HATALI = {
        "sonra yüklenen": ('kullan "a"\nkullan "b"\nyaz(f(1))\n', 3, "'y' parametresine değer verilmedi."),
        "dene içindeki": ('dene\n    kullan "a"\nyakala h\n    yaz(h)\nyaz(f(1, 2))\n', 5, "'f' işlevi 1 parametre bekliyor, ancak 2 verildi."),
        "yerleşik adlı işlev": ('kullan "adlar"\nyaz(ekle([1], 2))\n', 2, "'c' parametresine değer verilmedi."),
        "kullan'dan önce": ('yaz(1)\nyaz(X)\nkullan "a"\n', 2, "'X' adını, onu getiren 'kullan' satırından önce kullanıyorsun."),
        "kullan'dan önce, bileşik atama": ('X += 1\nkullan "a"\n', 1, "'X' adını, onu getiren 'kullan' satırından önce kullanıyorsun."),
        "kullan'dan önce, takma ad": ('yaz(m.f(1))\nkullan "a" m olarak\n', 1, "'m' adını, onu getiren 'kullan' satırından önce kullanıyorsun."),
        "kullan'dan önce, işlevde": ('işlev g()\n    y = f(1)\n    kullan "a"\n    döndür y\nyaz(g())\n', 2, "'f' adını, onu getiren 'kullan' satırından önce kullanıyorsun."),
        "işlevden sızmaz": ('işlev g()\n    kullan "a"\n    döndür f(1)\nyaz(g())\nyaz(f(1))\n', 5, "'f' adında bir değişken ya da işlev tanımlanmamış."),
        "takma adla çıplak ad": ('kullan "a" m olarak\nyaz(f(1))\n', 2, "'f' adında bir değişken ya da işlev tanımlanmamış."),
        "kovanın yakala adı": ('kullan "kosul"\nyaz(hh)\n', 2, "'hh' adında bir değişken ya da işlev tanımlanmamış."),
        "olmayan üye": ('kullan "a" m olarak\nyaz(m.g)\n', 2, "'m' modülünde 'g' adında bir üye bulunamadı."),
        "modülün dışındaki yerleşik": ('kullan "a" m olarak\nyaz(m.uzunluk())\n', 2, "'m' modülünde 'uzunluk' adında bir üye bulunamadı."),
        "modülün dışındaki işlev": ('kullan "a" m olarak\nişlev kaç(k, n) = n\nyaz(m.kaç(1))\n', 3, "'m' modülünde 'kaç' adında bir üye bulunamadı."),
        "kovandaki kalıbın olmayan metodu": ('kullan "geo" g olarak\nn = g.yap(3)\nn.olmaz(1)\n', 3, "'Nokta' kalıbında 'olmaz' adında bir alan veya metot bulunamadı."),
        "bozuk kovan": ('yaz(1)\nkullan "bozuk"\nyaz(f(1))\n', 2, "'bozuk' kovanı yüklenemiyor (bozuk.bal - Satır 2): Parametre listesini kapatmak için ')' bekleniyordu."),
        "kovanın kovanı yok": ('yaz(1)\nkullan "eksik" m olarak\nyaz(m.f(1))\n', 2, "'eksik' kovanı yüklenemiyor (eksik.bal - Satır 2): 'yok_kovan' kovanı (modülü) bulunamadı."),
        "olmayan kovan": ('kullan "yok_kovan"\nyaz(yk(1))\n', 1, "'yok_kovan' kovanı (modülü) bulunamadı."),
    }

    def _kovanlari_yaz(self, td):
        for ad, kod in self.KOVANLAR.items():
            with open(os.path.join(td, ad), "w", encoding="utf-8") as fh:
                fh.write(kod)

    def test_gecerli_programa_hata_verilmez(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_denetle_kullan_") as td:
            self._kovanlari_yaz(td)
            for ad, kod in self.GECERLI.items():
                with self.subTest(program=ad):
                    hata, denetim = _iki_yoldan(td, kod)
                    self.assertIsNone(hata)
                    self.assertEqual([(h.satir, h.mesaj) for h in denetim], [])

    def test_hatali_kullanim_bildirilir(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_denetle_kullan_") as td:
            self._kovanlari_yaz(td)
            for ad, (kod, satir, mesaj) in self.HATALI.items():
                with self.subTest(program=ad):
                    hata, denetim = _iki_yoldan(td, kod)
                    self.assertIsNotNone(hata)
                    if "kovanı" not in mesaj:  # kovan yüklenemiyorsa çalışırken hata kovanın satırını gösterebilir
                        self.assertEqual(hata.satir, satir)
                    self.assertEqual([(h.satir, h.mesaj) for h in denetim], [(satir, mesaj)])
            # İpucu, yukarı taşınacak satırı gösterir
            _, denetim = _iki_yoldan(td, 'yaz(X)\nkullan "a"\n')
            self.assertEqual(denetim[0].ipucu, "'kullan \"a\"' satırını (satır 2) bu satırın üstüne taşı.")

    def test_sonra_baglanan_adlar(self):
        """Gövdesi sonra çalışan işlev, aşağıda (blokta, döngüde ya da dış işlevde) bağlanan adı görür; adın bağlandığı
        tanım dallara göre değişiyorsa argüman sayısı denetlenmez. 'kullan' gerekmez."""
        import tempfile
        gecerli = {
            "iç işlev, sonraki yerel": "işlev d()\n    işlev i()\n        döndür x\n    x = 5\n    döndür i()\nyaz(d())\n",
            "sonraki eğer bloğu": "işlev f()\n    döndür x\neğer doğru ise\n    x = 5\nyaz(f())\n",
            "sonraki döngü değişkeni": "işlev f()\n    döndür i\nher i içinde [1, 2]\n    yaz(f())\n",
            "varsayılan değer": "işlev g(x = k) = x\nk = 5\nyaz(g())\n",
            "sonra değişen işlev": "işlev f(x) = x\nişlev g() = f(1, 2)\nişlev f(x, y) = x + y\nyaz(g())\n",
            "dallara göre değişen işlev": "k = doğru\neğer k ise\n    işlev f(x) = x\ndeğilse\n    işlev f(x, y) = x + y\nyaz(f(1))\n",
            "yerleşik adlı kısa işlev": "ekle = (a, b, c) => a + b + c\nyaz(ekle(1, 2, 3))\n",
            "yerleşik adlı parametre": "işlev g(uzunluk) = uzunluk(1, 2)\nyaz(g((a, b) => a + b))\n",
            "sonra atanan nitelik": "kalıp K:\n    x = 1\nk = K(1)\nişlev g() = k.yeni()\nk.yeni = () => 5\nyaz(g())\n",
        }
        with tempfile.TemporaryDirectory(prefix="petek_denetle_sonra_") as td:
            for ad, kod in gecerli.items():
                with self.subTest(program=ad):
                    hata, denetim = _iki_yoldan(td, kod)
                    self.assertIsNone(hata)
                    self.assertEqual([(h.satir, h.mesaj) for h in denetim], [])
            # Çağrılmadan önce bağlanmayan ad yine hatadır; ipucu adın kendisini önermez
            for kod, satir in (("yaz(xk)\neğer doğru ise\n    xk = 5\n", 1), ("işlev f()\n    yaz(xk)\n    xk = 5\nf()\n", 2)):
                hata, denetim = _iki_yoldan(td, kod)
                self.assertEqual(hata.satir, satir)
                self.assertEqual([(h.satir, h.mesaj, h.ipucu) for h in denetim],
                                 [(satir, "'xk' adında bir değişken ya da işlev tanımlanmamış.",
                                   'Bunu metin olarak yazmak istediysen tırnak içine al: "xk"')])


class TestDenetleCalismaSirasi(unittest.TestCase):
    """Denetim adları yorumlayıcının çalıştırdığı sırayla bağlar (2026-12-23): sorunsuz çalışan programa hata verilmez, duran
    programda durduğu satır bildirilir. Programlar yorumlayıcıda da çalıştırılır."""

    N = 'kalıp N:\n    ad = "n"\n'
    M = "işlev m(x: metin) = x\n"

    GECERLI = {
        # pi, PI ve 'bu' sıradan adlardır
        "pi": "pi = 3.14\nr = 2\nyaz(pi * r * r)\n",
        "PI işlevde": "işlev alan(r)\n    PI = 3\n    döndür PI * r\nyaz(alan(2))\n",
        "PI türlü parametreye": "işlev f(x: sayı) = x * 2\ndeğişken y: sayı = PI\nyaz(f(PI) > 6, y > 3)\n",
        "PI çoklu atamada": "PI, e = 3, 2\nyaz(PI, e)\n",
        "kalıp dışında bu": "bu = 5\nbu += 1\nyaz(bu)\n",
        # döngü ve 'yakala' değişkeni başka türde değer alabilir
        "döngü değişkenine sonra sayı": 'her ad içinde ["Ali", "Ece"]\n    yaz(ad)\nad = 5\nyaz(ad)\n',
        "döngü değişkeni gövdede çevrilir": M + '1 .. 3 arası her i için\n    i = metin(i)\n    yaz(m(i))\n',
        "döngü değişkenini işlev değiştirir": M + 'işlev g()\n    x = "b"\nher x içinde [1, 2]\n    g()\n    yaz(m(x))\n',
        "sözlükte ilk ad anahtardır": M + 'her k, v içinde {"a": 1}\n    yaz(m(k), v)\n',
        "yakala değişkenine sayı": "dene\n    yaz(1 / 0)\nyakala h\n    h = 5\n    yaz(h)\n",
        "yakala değişkeni bloğa yereldir": "sabit h = 5\ndene\n    yaz(1 / 0)\nyakala h\n    yaz(uzunluk(h) > 1)\nyaz(h + 1)\n",
        # döngünün ilk turunda atlanan okuma
        "ilk turda atlanan okuma": "ilk = doğru\nher s içinde [1, 2]\n    eğer değil ilk ise\n        yaz(önceki)\n    önceki = s\n    ilk = yanlış\n",
        "ve ile atlanan": "ilk = doğru\nher s içinde [1, 2]\n    eğer değil ilk ve önceki < s ise\n        yaz(s)\n    önceki = s\n    ilk = yanlış\n",
        "koşul ifadesiyle atlanan": "ilk = doğru\nher s içinde [1, 2]\n    yaz(ilk ise s yoksa önceki)\n    önceki = s\n    ilk = yanlış\n",
        "+= atlanan": "n = 0\nher s içinde [1, 2]\n    eğer n > 0 ise\n        t += s\n    n += 1\n    eğer n == 1 ise\n        t = s\nyaz(t)\n",
        "iç döngüde atlanan": "her s içinde [[], [1]]\n    her y içinde s\n        yaz(eski)\n    eski = s\n",
        "seçimde atlanan": "her s içinde [1, 2]\n    s değerine göre\n        2 ise yaz(a)\n        değilse yaz(0)\n    a = s\n",
        "olmazsa ve boşsa ile atlanan": "b = 1\nher s içinde [1, 2]\n    yaz(a olmazsa 0, b boşsa a)\n    b = boş\n    a = s\n",
        "devam ile atlanan": "her s içinde [1, 2, 3]\n    eğer s == 1 ise\n        a = s\n        devam\n    yaz(a)\n",
        "üreteçte atlanan": "l = []\nher s içinde [1, 2]\n    yaz([x + a her x için l])\n    a = s\n    l = [s]\n",
        "döngüde sonra tanımlanan işlev": "ilk = doğru\nher s içinde [1, 2]\n    eğer değil ilk ise\n        yaz(g(s))\n    işlev g(x) = x + 1\n    ilk = yanlış\n",
        # işlev ve kalıp adları da değişkendir
        "işlev adına değer": "işlev f(x) = x\nyaz(f(1))\nf = 5\nyaz(f)\n",
        "işlevi sarmalama": "işlev f(x) = x\neski = f\nf = (a, b) => eski(a) + b\nyaz(f(1, 2))\n",
        "işlevi işlev değiştirir": "işlev f(x) = x\nişlev değiştir()\n    f = (a, b) => a + b\ndeğiştir()\nyaz(f(1, 2))\n",
        "yer değiştiren işlevler": "işlev f(x) = x\nişlev g(x, y) = x + y\nf, g = g, f\nyaz(f(1, 2), g(1))\n",
        "işlev adlı döngü değişkeni": "işlev f(x) = x\nher f içinde [1, 2]\n    yaz(f)\n",
        "kalıp adına değer": N + "n = N()\nN = 5\nyaz(N, n.ad)\n",
        "değişkenden sonra işlev": "x = 5\nyaz(x)\nişlev x() = 1\nyaz(x())\n",
        "işlev kendi adına toplar": "işlev tutar(l)\n    tutar = 0\n    her x içinde l\n        tutar += x\n    döndür tutar\nyaz(tutar([1, 2]))\n",
        # yerleşik işlev, program aynı adı bağlayana dek yerleşiktir
        "yerleşik adıyla sonra işlev": "yaz(uzunluk([1, 2]))\nişlev uzunluk(a, b) = a + b\nyaz(uzunluk(1, 2))\n",
        "yerleşik adıyla sonra sabit": "yaz(uzunluk([1, 2]))\nsabit uzunluk = 5\nyaz(uzunluk)\n",
        "yerleşik adıyla çalışmayan tanım": "eğer yanlış ise\n    işlev uzunluk(a, b) = 1\nyaz(uzunluk([1]))\n",
        # 'sabit' ve bildirilen tür, satırı çalışınca bağlar
        "iki dalda aynı sabit": "k = doğru\neğer k ise\n    sabit S = 1\ndeğilse\n    sabit S = 2\nyaz(S)\n",
        "çalışmayan dalda sabit": "eğer yanlış ise\n    sabit S = 1\nS = 2\nyaz(S)\n",
        "yarıda kalan sabit": "dene\n    yaz(1 / 0)\n    sabit S = 1\nyakala h\n    S = 2\nyaz(S)\n",
        "sabitten önce çağrılan işlev": "işlev g()\n    S = 1\n    döndür S\nyaz(g())\nsabit S = 5\nyaz(S)\n",
        "türü sonra bildirilen ad": 'işlev g()\n    t = 1\n    döndür t\nyaz(g())\ndeğişken t: metin = "a"\nyaz(t)\n',
        "türlü değişkende bileşik atama": "değişken b: bayt = 250\nb += -5\nyaz(b)\n",
        # adın değeri dallarda, döngüde ve çağrılarla değişir
        "sözlük, dalda kalıp olur": N + "v = {}\neğer doğru ise\n    v = N()\nyaz(v.ad)\n",
        "sözlük, sonra kalıp olur": N + "v = {}\nişlev g() = v.ad\nv = N()\nyaz(g())\n",
        "sözlük, döngüde kalıp olur": N + "v = {}\nher i içinde [1, 2]\n    eğer i == 2 ise\n        yaz(v.ad)\n    v = N()\n",
        "sözlüğü işlev değiştirir": N + "işlev kur()\n    v = N()\nv = {}\nkur()\nyaz(v.ad)\n",
        "sözlüğü zincirdeki işlev değiştirir": N + "v = {}\nişlev kur(x)\n    v = N()\nuzunluk([1])unca(kur)\nyaz(v.ad)\n",
        "sözlüğü arı değiştirir": N + "işlev kur()\n    v = N()\nv = {}\na = arı başlat kur()\na.bekle()\nyaz(v.ad)\n",
        "sözlük, süresince bloğunda değişir": N + "v = {}\nN() süresince k:\n    v = N()\nyaz(v.ad)\n",
        "iç işlev önce dıştakini görür": "işlev u() = 1\nişlev d()\n    işlev i() = u()\n    s = i()\n    işlev u(x) = x\n    döndür s + u(2)\nyaz(d())\n",
    }

    HATALI = {
        "sabit değişir": ("sabit PI = 3.14\nPI = 3\n", 2, "Sabit olarak tanımlanmış 'PI' değerini"),
        "sabit işlevde değişir": ("işlev artır()\n    SAYAÇ += 1\nsabit SAYAÇ = 0\nartır()\n", 2, "Sabit olarak tanımlanmış 'SAYAÇ'"),
        "sabit döngü değişkeni": ("sabit S = 1\nher S içinde [1, 2]\n    yaz(S)\n", 2, "Sabit olarak tanımlanmış 'S'"),
        "iki dalda sabit, sonra değişir": ("k = doğru\neğer k ise\n    sabit S = 1\ndeğilse\n    sabit S = 2\nS = 3\n", 6, "Sabit olarak tanımlanmış 'S'"),
        "ilk turda okuma": ("her s içinde [1, 2]\n    yaz(önceki)\n    önceki = s\n", 2, "'önceki' adında bir değişken"),
        "ilk turda +=": ("her s içinde [1, 2]\n    eğer s > 0 ise\n        tutar += s\n", 3, "'tutar' adında bir değişken"),
        "döngü koşulunda okuma": ("x < 3 iken\n    x = 1\n", 1, "'x' adında bir değişken"),
        "öteki dalda bağlanan": ("eğer yanlış ise\n    y = 1\ndeğilse\n    yaz(y)\n", 4, "'y' adında bir değişken"),
        "tanımından önce değişken": ("yaz(x)\nx = 5\n", 1, "'x' değişkenini tanımından önce kullanıyorsun."),
        "tanımından önce çağrı": ("eğer doğru ise\n    f(1)\nişlev f(x) = x\n", 2, "'f' işlevini tanımından önce çağırıyorsun."),
        "tanımından önce işlev değeri": ("g = f\nişlev f(x) = x\n", 1, "'f' işlevini tanımından önce kullanıyorsun."),
        "tanımından önce kalıp değeri": ("g = N\n" + N, 1, "'N' kalıbını tanımından önce kullanıyorsun."),
        "atamadan önce argüman sayısı": ("işlev f(x) = x\nyaz(f(1, 2))\nf = 5\n", 2, "'f' işlevi 1 parametre bekliyor, ancak 2 verildi."),
        "sonraki işlevin argüman sayısı": ("işlev g() = f(1, 2)\nişlev f(x) = x\nyaz(g())\n", 1, "'f' işlevi 1 parametre bekliyor, ancak 2 verildi."),
        "işlevde sözlüğe nokta": ('v = {"ad": 1}\nişlev g() = v.ad\nyaz(g())\n', 2, "Sözlükte nokta erişimi"),
    }

    def test_gecerli_programa_hata_verilmez(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_denetle_sira_") as td:
            for ad, kod in self.GECERLI.items():
                with self.subTest(program=ad):
                    hata, denetim = _iki_yoldan(td, kod)
                    self.assertIsNone(hata)
                    self.assertEqual([(h.satir, h.mesaj) for h in denetim], [])
        # Arı, program 'bekle'deyken de çalışır; çıktısı zamanlamaya bağlı olduğundan bu program yalnız denetlenir
        kod = self.N + "işlev kur()\n    bekle(0.01)\n    v = N()\narı başlat kur()\nv = {}\nbekle(0.2)\nyaz(v.ad)\n"
        self.assertEqual(denetle_kaynak(kod), ([], []))

    def test_hatali_program_bildirilir(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_denetle_sira_") as td:
            for ad, (kod, satir, mesaj) in self.HATALI.items():
                with self.subTest(program=ad):
                    hata, denetim = _iki_yoldan(td, kod)
                    self.assertEqual(hata.satir, satir)
                    self.assertEqual([h.satir for h in denetim], [satir])
                    self.assertIn(mesaj, denetim[0].mesaj)

    def test_bildirilen_tur_satiri_calisinca_baglar(self):
        # Bildirilen türler çalışırken değil, yalnız denetimde sınanır
        for kod, satir in (('değişken n: tam = 1\nn = "a"\n', 2), ('değişken n: tam = 1\nişlev g()\n    n = "a"\ng()\n', 3),
                           ('k = doğru\neğer k ise\n    değişken n: tam = 1\ndeğilse\n    değişken n: tam = 2\nn = "a"\n', 6),
                           ('eğer yanlış ise\n    değişken n: tam = 1\nn = "a"\n', None)):
            with self.subTest(kod=kod):
                self.assertEqual([(h.satir, h.mesaj) for h in denetle_kaynak(kod)[0]],
                                 [(satir, "'n' değişkeni 'tam' türünde, fakat 'metin' türünde değer atıyorsun.")] if satir else [])
        # PI, program ona başka bir değer verene dek 3.14 gibi ondalıklı bir sayıdır
        self.assertEqual([h.mesaj for h in denetle_kaynak("değişken n: tam = PI\n")[0]], ["'tam' tamsayı türüne ondalıklı (3.141592653589793) değer atayamazsın."])
        self.assertEqual(denetle_kaynak("PI = 3\ndeğişken n: tam = PI\n")[0], [])

    def test_islev_adina_baska_deger_uyarisi(self):
        # Adına başka bir değer verilen işlev artık çağrılamaz: program çalışır, denetim uyarır
        for kod, satir in (("işlev f(x) = x\nf = 5\n", 2), ("işlev f(x) = x\ndeğişken f = 5\n", 2), ("işlev f(x) = x\nher f içinde [1, 2]\n    yaz(f)\n", 2),
                           ("işlev f(x) = x\nişlev g()\n    f = 1\n", 3), ("işlev f(l)\n    f = 0\n    döndür f\n", 2), ("f = 5\nişlev f(x) = x\nf, g = 1, 2\n", 3)):
            with self.subTest(kod=kod):
                hatalar, notlar = denetle_kaynak(kod)
                self.assertEqual(hatalar, [])
                self.assertEqual([(n.seviye, n.satir) for n in notlar], [("uyarı", satir)])
                self.assertEqual(notlar[0].mesaj, "'f' işlevinin adına başka bir değer veriyorsun; bundan sonra f(...) çağrılamaz.")
        # Başka bir işlev vermek, işlevdeki yerel değişken ve önce değişken olan ad uyarı vermez
        for kod in ("işlev f(x) = x\neski = f\nf = x => eski(x) + 1\n", "işlev f(x) = x\nişlev g(k)\n    f = k\n", "f = 5\nişlev f(x) = x\n",
                    "işlev f(x) = x\nişlev g()\n    değişken f = 1\n    döndür f\n"):
            with self.subTest(kod=kod):
                self.assertEqual(denetle_kaynak(kod), ([], []))


class TestDenetleKovanAdiIcTirnakVeKalipUyesi(unittest.TestCase):
    """2026-12-24: 'kullan "m" m olarak'tan sonra m'ye başka bir değer verilmesi, metnin {…} bölümünde metnin kendi tırnağı
    ve metotta unutulan 'bu.' denetimde de söylenir."""

    KOVAN_ADI = {
        # kod: uyarının (satır, sütun)u; programlar 'k = m.kare(2)' diye biten bir kovanı kullanır
        "her s içinde [1, 2]\n    yaz(s)\n": (2, 1),
        "işlev f(l)\n    her s içinde l\n        yaz(s)\nf([1])\n": (3, 5),
        "işlev f()\n    s = 5\n    döndür s\nyaz(f())\n": (3, 7),
        "s = 5\nyaz(s + 1)\n": (2, 3),
        "değişken s = 3\nyaz(s)\n": (2, 1),
        "her (s, t) içinde [[1, 2]]\n    yaz(s, t)\n": (2, 6),
        "her i, s içinde [1, 2]\n    yaz(i, s)\n": (2, 1),
        "s, t = 1, 2\nyaz(s, t)\n": (2, 1),
    }
    KOVAN_ADI_YOK = [
        # parametre, küme kurucu değişkeni ve işlevdeki yerel değişken kovanın adını yalnız kendi yerinde gölgeler
        'kullan "m" s olarak\nişlev f(s) = s + 1\nişlev g()\n    değişken s = 5\n    döndür s\n'
        'yaz(f(2), [s * 2 her s için [1, 2]], g(), s.kare(4))\n',
        'dene\n    kullan "yok_boyle_bir_kovan" ek olarak\nyakala h\n    ek = boş\nyaz(ek)\n',
        'eğer 1 > 0 ise\n    kullan "m" k olarak\ndeğilse\n    kullan "m" k olarak\nyaz(k.kare(2))\n',
        'k = 5\nyaz(k)\nkullan "m" k olarak\nyaz(k.kare(2))\n',
        'kullan "m"\nkare = x => x + 1\nyaz(kare(3))\n',
        'kullan "m"\nişlev f(l)\n    her kare içinde l\n        yaz(kare)\nyaz(kare(4))\n',
    ]

    def test_kovanin_adina_baska_deger(self):
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_kovan_adi_") as td:
            with open(os.path.join(td, "m.bal"), "w", encoding="utf-8") as fh:
                fh.write("işlev kare(x)\n    döndür x * x\n")
            yol = os.path.join(td, "ana.bal")
            for kod, konum in self.KOVAN_ADI.items():
                with self.subTest(kod=kod):
                    hatalar, notlar = denetle_kaynak('kullan "m" s olarak\n' + kod, dosya_adi=yol)
                    self.assertEqual(hatalar, [])
                    self.assertEqual([(n.seviye, n.satir, n.sutun) for n in notlar], [("uyarı", *konum)])
                    self.assertEqual(notlar[0].mesaj, "'s' kovanının adına başka bir değer veriyorsun; bundan sonra s o kovanı göstermez.")
                    self.assertEqual(notlar[0].ipucu, "Değişkene başka bir ad ver; örneğin 's_değeri'.")
            for kod in self.KOVAN_ADI_YOK:
                with self.subTest(kod=kod):
                    self.assertIsNone(_iki_yoldan(td, kod)[0])
                    self.assertEqual(denetle_kaynak(kod, dosya_adi=yol), ([], []))

    def test_ic_tirnak(self):
        from petek.tests.test_cevirici import IC_TIRNAK_ILETISI, IC_TIRNAK_VAKALARI
        for ad, kod, konum, _cikti in IC_TIRNAK_VAKALARI:
            with self.subTest(ad):
                hatalar, notlar = denetle_kaynak(kod)
                self.assertEqual([(h.mesaj, (h.satir, h.sutun)) for h in hatalar], [(IC_TIRNAK_ILETISI, konum)] if konum else [])
                self.assertEqual([n.mesaj for n in notlar if "kapanmamış" in n.mesaj], [])
        # Yazım geçerli ama büyük olasılıkla istenen bu değil: iki ayrı metin yan yana yazılmış sayılır, denetim uyarır
        for kod in ('l = ["a", "b"]\nyaz("{birleştir(l, ", ")}")\n', 'l = ["a", "b"]\nyaz("x: {l[", "]}")\n'):
            with self.subTest(kod=kod):
                hatalar, notlar = denetle_kaynak(kod)
                self.assertEqual(hatalar, [])
                self.assertEqual([(n.seviye, n.satir) for n in notlar], [("uyarı", 2)])
                self.assertIn("Bu metin kapanmamış '{' ile bitiyor", notlar[0].mesaj)
        # Kod üreten programların süslü ayraçları uyarı vermez
        for kod in ('yaz("işlev f() {", "}")\n', 'yaz("f(x) { return [", "]; }")\n', 'yaz("{", "}")\nyaz("a {b", "c} d")\n',
                    'c = "int main() \\{ return ("\nyaz(c, ") }")\n'):
            with self.subTest(kod=kod):
                self.assertEqual(denetle_kaynak(kod), ([], []))

    def test_unutulan_bu(self):
        from petek.tests.test_cevirici import KALIP_UYESI_VAKALARI
        for ad, kod, ipucu, _derlenir in KALIP_UYESI_VAKALARI:
            with self.subTest(ad):
                hatalar, _notlar = denetle_kaynak(kod)
                self.assertGreaterEqual(len(hatalar), 1)
                self.assertIn("adında bir değişken ya da işlev tanımlanmamış.", hatalar[0].mesaj)
                if ipucu is None:
                    self.assertNotIn("bu kalıbın", hatalar[0].ipucu or "")
                else:
                    self.assertEqual(hatalar[0].ipucu, ipucu)


class TestDenetleSatirSonu(unittest.TestCase):
    """2026-12-24: süren satır denetimde (ve düzenleyicide) de çalışırkenki ileti, konum ve ipucuyla bildirilir."""

    def test_calisma_anindakiyle_ayni(self):
        from petek.tests.test_cevirici import SATIR_SONU_GECERLI, SATIR_SONU_VAKALARI, _hata_al
        for kod, _ipucu in SATIR_SONU_VAKALARI:
            with self.subTest(kod):
                e = _hata_al("yorumlayici", kod)[1]
                hatalar, _notlar = denetle_kaynak(kod)
                self.assertEqual([(h.mesaj, h.ipucu, h.satir, h.sutun) for h in hatalar], [(e.mesaj, e.ipucu, e.satir, e.sutun)])
        for kod, _cikti in SATIR_SONU_GECERLI:
            with self.subTest(kod):
                self.assertEqual(denetle_kaynak(kod)[0], [])


class TestDenetleNoktaVeTurler(unittest.TestCase):
    """2026-12-24: noktayla yazılan ad, çağrılamayan ad, alanın başlangıç değeri ve kalıp dışında 'bu' denetlenir; yanlış alarm yok."""

    def _seviyeler(self, kod, dosya_adi="<kod>"):
        hatalar, notlar = denetle_kaynak(kod, dosya_adi=dosya_adi)
        return [("hata", h.satir) for h in hatalar] + [("uyarı", n.satir) for n in notlar if n.seviye == "uyarı"]

    def test_calisma_anindaki_ipucuyla_ayni(self):
        """Üst düzeyde ya da türü bilinen alıcıda: programın çalışırken vereceği hata, aynı satırda ve aynı ipucuyla bildirilir."""
        from petek.tests.test_cevirici import ALAN_BASLANGICI_VAKALARI, NOKTA_VAKALARI, OZEL_AD_VAKALARI, _hata_al
        sessiz = {"degisken_onerilmez", "islev_tutan_parametre", "metotta_sirasi_gelmemis"}  # alıcının türü bilinmiyor
        vakalar = [(v[0], v[1]) for v in NOKTA_VAKALARI + OZEL_AD_VAKALARI] + [(v[0], v[1]) for v in ALAN_BASLANGICI_VAKALARI if v[3]]
        for ad, kod in vakalar:
            with self.subTest(ad):
                e = _hata_al("yorumlayici", kod)[1]
                hatalar, notlar = denetle_kaynak(kod)
                if ad in sessiz:
                    self.assertEqual((hatalar, [n for n in notlar if n.seviye == "uyarı"]), ([], []))
                    continue
                hatalar = hatalar or notlar  # işlevde alıcının türü bilinmiyorsa belirgin yanlış uyarıdır
                self.assertEqual(hatalar[0].satir, e.satir)
                if ad == "bos_alici":  # değişkenin boş kaldığı kesin sayılmaz; yazım yanlışı bildirilir
                    self.assertIn("'ekle'", hatalar[0].ipucu)
                    continue
                if ad != "sayiya_atama":  # denetleyici '=' yerine alanı gösterir
                    self.assertEqual(hatalar[0].sutun, e.sutun)
                if "İngilizce" in (hatalar[0].ipucu or ""):  # denetleyicinin kendi cümlesi, aynı karşılık
                    self.assertEqual(hatalar[0].ipucu.split("'")[3], e.ipucu.split("`")[3])
                elif e.ipucu and "Mevcut özellikler" not in e.ipucu and "tırnak içine al" not in e.ipucu:
                    self.assertIn(hatalar[0].ipucu, e.ipucu)

    HATALAR = [
        'yaz([1].ozel())\n',
        'l = [1, 2]\nyaz(l.eklle(3))\n',
        'l = süz([1, 2], x => x > 1)\nyaz(l.sırl())\n',
        's = {"a": 1}\ns.a = 5\n',
        'm = "abc"\nm.boy = 5\n',
        'toplam = 0\nyaz(toplam([1, 2]))\n',
        'işlev f(l)\n    her x içinde l\n        toplam += x\n    döndür toplam\nyaz(f([1]))\n',
        'yaz += 1\n',
        'x = 5\nyaz(x.sonradan_yok(1, 2))\n',
        'kalıp K\n    en = 1\nk = K()\nyaz(k.enn)\n',
        'kalıp K\n    en = 1\nk = K()\nyaz(k.boy())\n',
        'a = girdi() veya 5\nyaz(a.bambaşka_ad())\n',
    ]
    UYARILAR = [  # alıcının türü bilinmiyor ama yazılan ad belirgin biçimde yanlış
        'işlev f(x)\n    döndür x.length()\nyaz(f("a"))\n',
        'işlev f(x)\n    döndür x.uzunlk()\nyaz(f("a"))\n',
        'işlev f(x)\n    x.append(3)\nf([1])\n',
    ]
    SESSIZ = [
        # İşlevin alıcısı programı yükleyen dosyadan gelen bir nesne olabilir: bilinmeyen ad yanlış sayılmaz
        'işlev çiz(şekil)\n    döndür şekil.alanı_hesapla() + şekil.kalınlık\n',
        'işlev f(x)\n    döndür x.tam_al()\n',
        # Türü sonradan değişebilen değişken, işlevin adına verilen işlev, bilinmeyen kovan
        'x = 5\nişlev değiş()\n    x = {"a": 1}\ndeğiş()\nyaz(x["a"])\n',
        'sıralı = sırala\nyaz([2, 1].sıralı())\n',
        'kullan "yok_boyle_bir_kovan"\nyaz([1].ozel_islev())\n',
        'eğer 1 > 0 ise\n    işlev kare(n) = n * n\nyaz((3).kare())\n',
        'işlev f(g)\n    döndür (3).g()\nyaz(f(x => x + 1))\n',
        'kalıp K\n    işlev kur()\n        bu.gizli = 1\nyaz(K().gizli)\n',
        'işlev f(bu)\n    döndür bu + 1\nyaz(f(1), [bu * 2 her bu için [1, 2]])\n',
        'işlev g()\n    döndür bu\nbu = 3\nyaz(g())\n',
        'kalıp K\n    f = () => bu.en\n    en = 2\nyaz(K().f())\n',
        'kalıp K\n    boy = bu.hazırla()\n    alan = bu.en\n    en = 2\n    işlev hazırla()\n        bu.en = 7\n        döndür 1\nyaz(K().alan)\n',
        # 've' / 'veya' işlenenlerden birini, '/' kesir verebilir; küme türü öğe türüne bakmadan uyumludur
        'değişken ad: metin = oku() veya "adsız"\nyaz(ad)\n',
        'değişken yarım: kesir = kesir(1, 2) / 2\nyaz(yarım)\n',
        'değişken k: küme[tam] = {1, 2}\nyaz(k)\n',
        'x = [1, 2] ve "a"\nyaz(x.büyük_harf())\n',
        'x = 2 ** -1\nyaz(x.yuvarla(1))\n',
        'l = [1, 2, 3][0:2]\nyaz(l.uzunluk(), "abc"[0:2].uzunluk(), [x her x için [1]].uzunluk(), {1, 2}.uzunluk())\n',
    ]

    def test_seviyeler(self):
        for kod in self.HATALAR:
            with self.subTest(kod=kod):
                self.assertEqual([s for s, _ in self._seviyeler(kod)], ["hata"])
        for kod in self.UYARILAR:
            with self.subTest(kod=kod):
                self.assertEqual(self._seviyeler(kod), [("uyarı", 2)])
        for kod in self.SESSIZ:
            with self.subTest(kod=kod):
                self.assertEqual([s for s in self._seviyeler(kod) if "kovan" not in kod or s[0] == "hata"], [])

    def test_baslangic_degeri_olmayan_bilesik_atama(self):
        h, = denetle_kaynak('işlev f(l)\n    her x içinde l\n        toplam += x\n    döndür toplam\nyaz(f([1]))\n')[0]
        self.assertEqual((h.mesaj, h.satir), ("'toplam' burada bir işlevin adı; '+=' ile değiştirilemez.", 3))
        self.assertEqual(h.ipucu, "Bu adı değişken olarak kullanıyorsan önce '=' ile bir başlangıç değeri ver: toplam = 0")

    def test_nesne_uyeleri_calisma_aniyla_ayni(self):
        """Arı görevinin ve kuyruğun üyeleri denetleyicide elle yazılı: nitelik_al'ın tanıdıklarıyla aynı olmalı."""
        import inspect
        import re
        from petek import calisma
        kod = inspect.getsource(calisma.nitelik_al)
        kod = kod[kod.index('elif tur == "AriGorevi":'):kod.index("elif isinstance(nesne, ModulNesnesi):")]
        taninan = re.findall(r'"(\w+)"', " ".join(re.findall(r"if ad (?:==|in) .*", kod)))
        self.assertEqual(sorted(taninan), sorted(calisma.YERLESIK_NESNE_UYELERI))


class TestDenetleYerlesikAdSuresinceVeKumeKurucu(unittest.TestCase):
    """2026-12-24: yerleşik adlı değişkenler yanlış alarm vermez; 'süresince' bloğunun içi de denetlenir."""

    def test_yanlis_alarm_yok(self):
        from petek.tests.test_cevirici import ISLEV_KAPSAMI_VAKALARI, ISLEV_METNI_VAKALARI, YERLESIK_AD_VAKALARI
        bilerek = {  # programın 'dene' ya da 'olmazsa' ile kendisinin yakaladığı hatalar: (satır, ad, değerinin türü) ya da (satır, ileti)
            "blokta_ilk_atama": None,
            "kisa_islev_ve_yakala": [(3, "toplam", "sayı")],
            "coklu_atama_ve_olmazsa": [(3, "metin", "metin")],
            "nokta_cagrisi": [(5, "uzunluk", "sayı")],
            "ondalik_ve_sozluk": [(3, "toplam", "sayı"), (8, "toplam", "sözlük")],
            "yanlis_argumanla_ortulen_cagri": [(11, "'en_büyük' işlevi 2 parametre bekliyor, ancak 3 verildi."), (16, "en_büyük", "sayı")],
            "yerlesik_adli_dongu": [(12, "metin", "sayı")],
        }
        for ad, kod, _cikti, ileti, _derlenir in YERLESIK_AD_VAKALARI + ISLEV_KAPSAMI_VAKALARI + ISLEV_METNI_VAKALARI:
            if ileti is None and bilerek.get(ad, ()) is not None:
                with self.subTest(ad):
                    self.assertEqual([(h.satir, h.mesaj) for h in denetle_kaynak(kod)[0]],
                                     [(v[0], v[1] if len(v) == 2 else f"'{v[1]}' bir işlev değildir ({v[2]} türünde).")
                                      for v in bilerek.get(ad, ())])

    def test_suresince(self):
        from petek.tests.test_cevirici import SURESINCE_VAKALARI
        for ad, kod, _cikti, _ileti, satir in SURESINCE_VAKALARI:
            with self.subTest(ad):
                self.assertEqual([h.satir for h in denetle_kaynak(kod)[0]], [satir] if satir else [])

    def test_kume_kurucu_ipucu(self):
        from petek.tests.test_cevirici import KUME_KURUCU_VAKALARI
        for ad, kod, _cikti, ileti, ipucu in KUME_KURUCU_VAKALARI:
            with self.subTest(ad):
                self.assertEqual([(h.mesaj, h.ipucu) for h in denetle_kaynak(kod)[0]], [(ileti, ipucu)] if ileti else [])

    def test_bulunamayan_kovan_ve_sistem_kipi(self):
        """Bulunamayan kovanın ipucu aranan dosyayı ve yerleri söyler (iki motorda da aynı); sistem kipinde döngüde çözme yok."""
        kod = 'kullan "yok_boyle_bir_kovan" k olarak\n'
        beklenen = ("'yok_boyle_bir_kovan' kovanı (modülü) bulunamadı.",
                    "Aranan dosya: yok_boyle_bir_kovan.bal. Önce bu 'kullan' satırının bulunduğu dosyanın klasörüne, sonra çalışma "
                    "klasörüne ve PETEK_YOL klasörlerine bakılır.")
        from petek.tests.test_cevirici import _hata_al
        for motor in ("yorumlayici", "cevirici"):
            e = _hata_al(motor, kod)[1]
            self.assertEqual((e.mesaj, e.ipucu), beklenen)
        self.assertEqual([(h.mesaj, h.ipucu) for h in denetle_kaynak(kod, dosya_adi="/tmp/ana.bal")[0]], [beklenen])
        hatalar = denetle_kaynak("# kip: sistem\nişlev ana():\n    her (x, y) içinde [1, 2]\n        yaz(x)\n")[0]
        self.assertIn("Sistem kipinde çoklu atama desteklenmiyor.", [h.mesaj for h in hatalar])


# Her değerde hata veren işlemler (2026-12-24): denetleyici yorumlayıcının iletisini, ipucunu ve satırını programı çalıştırmadan verir
KESIN_ISLEM_VAKALARI = [
    'yaş = oku("Yaş? ")\nyaz(yaş + 1)\n', 'yaş = oku("Yaş? ")\neğer yaş < 18 ise\n    yaz("küçük")\n',
    'yaz(1 / 0)\n', 'yaz(7 % 0, 7 // 0)\n', 'x = 5\nyaz(x / 0)\n',
    'l = [1, 2]\nyaz(l - l)\n', 's = {"a": 1}\nyaz(s < s)\n', 'her i içinde 1 .. 3\n    yaz("Sayı: " + i)\n',
    'yaz("abc"["a"])\n', 'l = [1, 2, 3]\nyaz(l["a":2])\n', 'l = [1, 2, 3]\nyaz(l[::0])\n', 'x = 5\nher a, b içinde x\n    yaz(a)\n',
    'yaz({[1]: 2})\n', 'k = {[1, 2]}\n', 's = {"a": 1}\ns[[1]] = 2\n',
    'kalıp K\n    a = 1\nk = K()\nyaz(k + 1)\n', 'kalıp K\n    a = 1\nk = K()\nyaz(k[0])\n', 'kalıp K\n    a = 1\nher x içinde K()\n    yaz(x)\n',
    'yaz(uzunluk(5))\n', 'yaz(karekök("a"))\n', 'yaz(birleştir(5, ","))\n', 'yaz(toplam(["a"]))\n', 'yaz(büyük_harf(5))\n', 'yaz(sırala(5))\n',
    'yaz(5.uzunluk())\n', 'x = 5\nyaz(x.uzunluk())\n', 'yaz(mutlak("a"))\n', 'yaz(metin(5) + 1)\n', 'yaz(5 içinde 5)\n', 'yaz(-"a")\n', 'yaz(1 .. "a")\n',
    'yaz(say(5))\n', 'yaz(say({"a": 1}, 1))\n', 'yaz(hepsi_mi({"a": 1}))\n', 'yaz(json_metin({1, 2}))\n', 'yaz(biçimle("a", 2))\n',
]
# Argüman sayısı ve adları: yerleşik, işlev, kurucu, kurucusuz kalıp, metot ve noktalı çağrı
ARGUMAN_VAKALARI = [
    'yaz(uzunluk())\n', 'yaz(uzunluk("a", "b"))\n', 'yaz(yuvarla(1.5, basamk: 2))\n', 'l = [1]\nl.ekle()\n', 'l = [1]\nl.ekle(1, 2)\n', 'l = [1]\nl.temizle()\n',
    'işlev f(a, b)\n    döndür a\nyaz(f(1))\n', 'işlev f(a, b)\n    döndür a\nyaz(f(1, 2, 3))\n', 'işlev f(a, b)\n    döndür a\nyaz(f(1, c: 2))\n',
    'işlev f(a, b)\n    döndür a\nyaz(f(1, a: 2))\n', 'işlev f(b)\n    döndür b\nyaz(f(b: 1, b: 2))\n', 'işlev f(a, b = 3)\n    döndür a + b\nyaz(f())\n',
    'işlev f(a, b)\n    döndür a\nyaz(5.f())\n', 'işlev f(a, b)\n    döndür a\nyaz(5.f(1, 2))\n',
    'kalıp K\n    işlev kur(ad)\n        bu.ad = ad\nK()\n', 'kalıp K\n    işlev kur(ad)\n        bu.ad = ad\nK(1, 2)\n',
    'kalıp K\n    işlev kur(ad)\n        bu.ad = ad\nK(soyad: 2)\n', 'kalıp K\n    en = 1\nK(1, 2)\n', 'kalıp K\n    en = 1\nK(boy: 2)\n',
    'kalıp K\n    işlev al(n)\n        döndür n\nK().al()\n', 'kalıp K\n    işlev al(n)\n        döndür n\nk = K()\nk.al(1, 2)\n',
]
# Aynı işlemler yakalanıyorsa, değere bağlıysa ya da adın türü değişiyorsa hata yoktur
KESIN_OLMAYAN_VAKALAR = [
    'yaş = oku("Yaş? ")\nyaş = sayı(yaş)\nyaz(yaş + 1)\n', 'dene\n    yaz(1 / 0)\nyakala h\n    yaz(h)\n', 'yaz(1 / 0 olmazsa "yok")\n',
    'x = 1\nx = "a"\nyaz(x + "b")\n', 'işlev f(x)\n    döndür x + 1\nyaz(f(2))\n', 'x = 5\neğer x > 3 ise\n    x = "beş"\nyaz(x + "!")\n',
    'l = []\nekle(l, "a")\nyaz(l[0] + "b")\n', 'l = [1, "a"]\nyaz(l[0] + 1, l[1] + "b")\n', 'n = 0\nyaz(n == 0 ise "sıfır" yoksa 10 / n)\n',
    'işlev f(x)\n    eğer tür(x) == "metin" ise\n        döndür x + "a"\n    döndür x + 1\nyaz(f("b"), f(2))\n',
    'yaz(2 * "ab", "ab" * 2, [1] + [2], kesir(1, 2) + 1, 1.5 + 2)\n', 's = {"a": [1]}\ns["a"] += [2]\nyaz(s)\n',
    'yaz(doğru + 1)\n', 'yaz("a" == 1, boş == 0, [1] == "a", 1 != "a")\n', 'yaz({1, 2} == {2, 1}, 1 içinde {1, 2}, "a" içinde "abc")\n',
    'kalıp K\n    a = boş\nk = K()\nk.a = 5\nyaz(k.a + 1)\n', 'her x içinde [1, 2]\n    y = x * 2\nyaz(y + 1)\n', 'işlev f()\n    döndür 1\ng = f\nyaz(g() + 1)\n',
    'k = küme([5, boş])\nk.çıkar(boş)\nyaz(k)\n', 's = {boş: 1}\nyaz(s[boş])\ns.sil(boş)\n',
    'l = [1, 2]\nyaz(say(l, x => x > 1), l.say(boş), hepsi_mi("ab", h => h == "a"), json_metin(l, 2), biçimle("a", genişlik: 5))\n',
]


class TestDenetleKesinHatalar(unittest.TestCase):
    """Çalıştırılınca kesin duracak satırlar: denetleyicinin iletisi, ipucu ve satırı yorumlayıcınınkiyle aynıdır."""

    def _karsilastir(self, vakalar):
        import io
        from unittest import mock
        from petek.tests.test_cevirici import _hata_ipucu
        for kod in vakalar:
            with self.subTest(kod):
                with mock.patch("sys.stdin", io.StringIO("5\n")):
                    ileti, ipucu, satir = _hata_ipucu("yorumlayici", kod)[1:]
                self.assertIsNotNone(ileti)
                hatalar = denetle_kaynak(kod)[0]
                self.assertEqual((hatalar[0].mesaj, hatalar[0].ipucu, hatalar[0].satir) if hatalar else None, (ileti, ipucu, satir))

    def test_her_degerde_hata_veren_islem(self):
        self._karsilastir(KESIN_ISLEM_VAKALARI)

    def test_arguman_sayisi_ve_adlari(self):
        self._karsilastir(ARGUMAN_VAKALARI)

    def test_kesin_degilse_hata_yok(self):
        for kod in KESIN_OLMAYAN_VAKALAR:
            with self.subTest(kod):
                self.assertEqual([(h.satir, h.mesaj) for h in denetle_kaynak(kod)[0]], [])

    def test_dort_motorun_ortak_vakalari(self):
        """Hatasız programlara hata verilmez. Hatalı programda ilk hata çalışma anındakiyle aynıdır; değeri bilinmeyen
        adlarda (tek değeri 'boş' olan ad, kalıp alanı, işlev parametresi, sözlük öğesi) denetleyici susar."""
        from petek.tests.test_cevirici import DORT_MOTOR_VAKALARI, SOZLESME_VAKALARI
        susabilir = {v[0] for v in SOZLESME_VAKALARI} | {
            "yaz_sonucu", "bos_kucuk", "bos_eksi", "bos_sira", "bos_dongu", "bos_atama", "bos_dongu_islevden", "bos_deger_ortada",
            "bos_parantezle", "sira_ondalik", "kesir_metin", "sozlukte_artir", "alanda_artir", "liste_solda_her_yerde", "ortada_hata",
            "alan_parantezle", "liste_alani_parantezle", "alan_argumanla", "metotta_alan_parantezle", "oge_parantezle",
            "değer yanlış türde: metin", "değer yanlış türde: sayı", "değer yanlış türde: öğe",
            "yerleşik değer: hata çağrının yerinde", "yerleşik değer: eşlemede hata", "anahtarlı en büyük: boş dizi",
            "anahtarlı en büyük: farklı ölçütler",
            "kısa işlevde varsayılan: hata varsayılanın yerinde", "iç işlev: hata içteki satırda",
            "blokta işlev: çalışmayan dal", "blokta işlev: hata kendi satırında", "işlev kendi adına değer verir", "tür koruması: çalışmayan dalda atanan ad",
            "içerir_mi: kümede dizi aranamaz", "boş olabilen öğeler: boşta duran işlevler",
            "karışık değer: alanı olmayan değerde okuma, ipucu kalıbın adını söyler",
            "karışık değer: noktayla atamada sözlük baştan, öteki değerler sağ taraftan sonra durur",
            "karışık değer: alanla karşılaştıran _daş", "karışık değer: _daş kökü işlev değilse argümandan önce durur",
            "karışık değer: alanı olmayan nesnede bileşik atama ve adlı sözlük", "kalıbın adına değer verme",
            "blokta kalıp: birbirini kuran kalıplar", "işlev ve kalıp sözlük anahtarı ve küme ögesi", "işlev anahtarı: sayaç ve önbellek",
            "tanımından önce kullanılabilen ad", "işlevlerin en büyüğü olmaz", "iletide işlevin metni",
            "json_metin: metne çevrilemeyen anahtar", "sözlük anahtarı: anahtar olamayan çalışma anı değeri",
            "hiç dönmeyen işlev: çağrının değeri yoktur", "anahtar ya da ölçüt olamayan değer",
            "yerleşiğe hep yanlış türde argüman", "değeri hiç oluşmayan argüman: çağrı yapılmaz",
            "çizim: geçersiz renk işlevde", "yerleşik değer: her argüman biçimi", "işlev alan yerleşik değer olarak",
            "yerleşik değer: iç içe çağrıda hatanın satırı", "yerleşik değer: kalıp alanında",
            "yerleşiğin adlı argümanları yazıldığı sırayla", "yerleşik değer: türü değişen değişken",
            "yerleşik değer: ölçütlü sıralamada hatanın satırı",
            "yerleşiğe verilen işlevin parametre sayısı", "arı: hedef işlev olmayan alan",
            "arı: beklenmeyen arının hatası görünmez"}
        # 'dene' içinde bilerek denenirken de bildirilir (hata sayısı)
        yakalanan = {"sabit_yakalanir": 1, "tanımsız işleve adlı argüman": 1, "koşullu hata: dene ile yakalanır": 1,
                     "koşullu hata: anahtar, eleman ve atama": 1, "karışık değer: yerleşikte eksik ve fazla argüman dene içinde": 2,
                     "kalıba fazla argüman verip alanını okumak dene içinde": 4, "koşullu hata: yanlış sayıda argüman": 4,
                     "nesnede kaldırılan eklen": 1, "kalıp değeri: hatalar": 4, "işlev olmayan ifadenin çağrısı": 4,
                     "koşullu hata: sıra gelmeyen koşul ve işleyici": 2, "çizim kovanı takma adla": 1,
                     "arı: hata sonucu bekleyene geçer": 4, "kuyruk: metotlar, hatalar, değer olarak metot": 12}
        # Tanımsız adın, sabite atamanın ve boş nesnenin denetimdeki iletisi eskiden beri farklıdır; satır aynıdır
        kendi_iletisi = {"anahtar_tirnaksiz", "sirada_tirnaksiz", "sabite_atama", "sabite_ekleme", "sabit_coklu_atama", "sabit_dongude",
                         "oneri_uzak_ad", "oneri_yakin_ad", "bos_nokta", "iç işlev: önerilen ad dıştakinin",
                         "karışık değer: yakalanmayan eksik nitelik önerisi",
                         "karışık değer: değişkendeki işlev ve kalıp noktayla çağrılır", "kalıbın adıyla okunan metot",
                         "tanımlanmamış işlevin sonucu başka işleve verilince", "tanımlanmamış işlevden sonrası",
                         "metodun içindeki işlevde unutulan bu: alan", "metodun içindeki işlevde unutulan bu: metot"}
        for ad, kod, _cikti, ileti, ipucu, satir, _derleme in DORT_MOTOR_VAKALARI:
            if ad in ("koşullu hata: çalışmayan dal", "hep hata fırlatan çağrıdan sonrası"):  # hiç çalışmayan satırdaki hatalar da bildirilir
                continue
            with self.subTest(ad):
                hatalar = [(h.mesaj, h.ipucu, h.satir) for h in denetle_kaynak(kod)[0]]
                if ileti is None:
                    self.assertEqual(hatalar, hatalar[:yakalanan.get(ad, 0)])
                elif ad in kendi_iletisi:
                    self.assertEqual(hatalar[0][2], satir)
                elif hatalar or ad not in susabilir:
                    self.assertEqual(hatalar[0] if hatalar else None, (ileti, ipucu, satir))

    def test_degiskende_duran_yerlesik(self):
        """'f = yuvarla' sonrasında 'f(1, 2, 3)' doğrudan çağrı gibi denetlenir; hangi yerleşik olduğu belli değilse susulur."""
        from petek.tests.test_cevirici import _hata_ipucu
        for kod in ("f = yuvarla\nyaz(f(1, 2, 3))\n", 'f = yuvarla\nyaz(f("x"))\n', "f = bit_ve\nyaz(eşle([1, 2], f))\n", "yaz(sırala([2, 1], ekle))\n",
                    "f = eşle\nyaz(f([1, 2], (a, b) => a))\n", "f = eşle\nyaz(f([1, 2], 5))\n", "s = sil\ns([1], 2, 3)\n", "h = en_kucuk\nh()\n",
                    'uzunluk = büyük_harf\nuzunluk("a", 2)\n', "f = yuvarla\nyaz(f(1.5, basamk: 3))\n"):
            with self.subTest(kod):
                self.assertEqual([(h.mesaj, h.ipucu, h.satir) for h in denetle_kaynak(kod)[0]], [_hata_ipucu("yorumlayici", kod)[1:]])
        for kod in ("k = uzunluk(argümanlar()) > 0\nf = taban\nk ise f = böl\nyaz(f(1.5, 2))\n", "f = yaz\nf(1, 2, 3)\ng = dizi\ng(1, 2)\n",
                    'f = yuvarla\nişlev g()\n    döndür f("a b")\nf = böl\nyaz(g())\n', "f = yuvarla\nyaz(f(1.5), f(1.5, 1), f(basamak: 1, sayı: 2))\n"):
            with self.subTest(kod):
                self.assertEqual(denetle_kaynak(kod)[0], [])

    def test_noktayla_cagrilan_deger(self):
        """'x.y()' satırında 'y' bir değerse denetleyici hangi adın işlev olmadığını söyler; ipucu çalışma anındakidir."""
        from petek.tests.test_cevirici import _hata_ipucu
        for kod, ad in (("x = 5\ny = 3\nyaz(x.y())\n", "y"), ("x = 5\ny = 3\nyaz(x.y(1))\n", "y"), ('x = "a"\nuzunluk = 3\nyaz(x.uzunluk())\n', "uzunluk")):
            with self.subTest(kod):
                _cikti, _ileti, ipucu, satir = _hata_ipucu("yorumlayici", kod)
                self.assertEqual([(h.mesaj, h.ipucu, h.satir) for h in denetle_kaynak(kod)[0]],
                                 [(f"'{ad}' bir işlev değildir (sayı türünde).", ipucu, satir)])

    def test_sabitin_adiyla_islev_ve_kalip(self):
        """'sabit f' ile aynı adı taşıyan işlev ya da kalıp çalışırken hata verir; denetleyici tanımın satırını gösterir."""
        for tanim, ne in (("işlev f()\n    döndür 1", "işleve"), ("kalıp f\n    a = 1", "kalıba")):
            with self.subTest(tanim):
                self.assertEqual([(h.satir, h.mesaj, h.ipucu) for h in denetle_kaynak(f"sabit f = 5\n{tanim}\n")[0]],
                                 [(2, "Sabit olarak tanımlanmış 'f' değerini değiştiremezsin.",
                                   f"'f' sabitini değiştirmek yerine {ne} başka bir ad verebilirsin.")])

    def test_yaz_sonucu_ve_koseli_aralik_uyarisi(self):
        """'ad = yaz(...)' hep boştur; '[1 .. 5]' tek öğeli listedir: ikisi de çalışır, denetleyici uyarır."""
        yaz = "'yaz' ekrana yazar, bir değer döndürmez; 'ad' her zaman boş olur."
        aralik = "Köşeli parantez içindeki aralık tek öğe sayılır; sayılar o öğenin içinde kalır."
        for kod, beklenen in (
            ('ad = yaz("Adın?")\nyaz(ad)\n', [(1, yaz)]), ('işlev f()\n    ad = yaz(5)\n    döndür ad\nf()\n', [(2, yaz)]), ('ad = oku("Adın?")\nyaz(ad)\n', []),
            ("l = [1 .. 5]\nyaz(l)\n", [(1, aralik)]), ("her x içinde [1 .. 3]\n    yaz(x)\n", [(1, aralik)]),
            ("l = [1 .. 5, 7]\nyaz(l)\n", []), ("l = 1 .. 5\nyaz([x * 2 her x için 1 .. 5 içinde], [aralık(1, 5)], l)\n", []),
        ):
            with self.subTest(kod):
                hatalar, notlar = denetle_kaynak(kod)
                self.assertEqual(([h.mesaj for h in hatalar], [(n.satir, n.mesaj) for n in notlar]), ([], beklenen))

    def test_kisa_islev_geri_cagri_ve_ic_modul_hatalari(self):
        """Değişkendeki kısa işlev, eşle/süz/sırala geri çağrısı, iç içe modül ve modülün sayı üyesi (2026-12-27)."""
        import tempfile
        # Değişkendeki kısa işlev ve doğrudan çağrı
        for kod, satir, mesaj, ipucu in (
            ("topla2 = (a, b) => a + b\nyaz(topla2(1))\n", 2, "'b' parametresine değer verilmedi.", "'isimsiz' işlevinin parametreleri: a, b"),
            ("işlev iki(a, b)\n    döndür a + b\nyaz(eşle([1, 2], iki))\n", 3, "'b' parametresine değer verilmedi.", "'iki' işlevinin parametreleri: a, b"),
            ("işlev iki(a, b)\n    döndür a + b\nyaz(sırala([1, 2], anahtar: iki))\n", 3, "'b' parametresine değer verilmedi.", "'iki' işlevinin parametreleri: a, b"),
            ("işlev iki(a, b)\n    döndür a + b\nyaz(grupla([1], iki))\n", 3, "'b' parametresine değer verilmedi.", "'iki' işlevinin parametreleri: a, b"),
            ("yaz(süz([1], () => doğru))\n", 1, "'isimsiz' işlevi 0 parametre bekliyor, ancak 1 verildi.", "İşlevin tanımı: isimsiz()"),
        ):
            with self.subTest(kod):
                hatalar, _ = denetle_kaynak(kod)
                self.assertEqual([(h.satir, h.mesaj, h.ipucu) for h in hatalar], [(satir, mesaj, ipucu)])
        # Boş koleksiyonda geri çağrı hiç çalışmaz: hata yok
        self.assertEqual(denetle_kaynak("işlev iki(a, b)\n    döndür a + b\nyaz(eşle([], iki), süz(\"\", iki))\n")[0], [])
        # İç içe modül (u.alt.uzunluk()) ve modülün sayı üyesini çağırmak (a.sayı())
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "alt.bal"), "w", encoding="utf-8") as fh:
                fh.write("sayı = 3\nişlev s()\n    döndür 1\n")
            with open(os.path.join(td, "ust.bal"), "w", encoding="utf-8") as fh:
                fh.write('kullan "alt" alt olarak\nz = 1\n')
            ana = os.path.join(td, "ana.bal")
            h1, _ = denetle_kaynak('kullan "ust" u olarak\nyaz(u.alt.uzunluk())\n', dosya_adi=ana)
            self.assertEqual([(h.satir, h.mesaj, h.ipucu) for h in h1], [
                (2, "'u.alt' modülünde 'uzunluk' adında bir üye bulunamadı.",
                 "'uzunluk' modülün dışında tanımlı: başına modülün adını yazma, uzunluk(...).")
            ])
            h2, _ = denetle_kaynak('kullan "alt" a olarak\nyaz(a.sayı())\n', dosya_adi=ana)
            self.assertEqual([(h.satir, h.mesaj, h.ipucu) for h in h2], [
                (2, "'sayı' bir işlev değildir (sayı türünde).",
                 "Değeri okumak için parantez yazılmaz; sondaki '()' işaretini kaldır.")
            ])

    def test_yinelenen_anahtar_uye_ve_dal_uyarilari(self):
        """Sözlükte yinelenen sabit anahtar, kalıpta yinelenen alan/metot, değerine göre'de yinelenen sabit dal."""
        h, n = denetle_kaynak('d = {\n    "a": 1,\n    "b": 2,\n    "a": 3\n}\nyaz(d)\n')
        self.assertEqual(h, [])
        self.assertEqual([(x.satir, x.seviye) for x in n], [(4, "uyarı")])
        self.assertIn("2. satırda", n[0].mesaj)

        h, n = denetle_kaynak('kalıp N:\n    x = 1\n    x = 2\n    işlev f()\n        döndür 1\n    işlev f()\n        döndür 2\nyaz(N().f())\n')
        self.assertEqual(h, [])
        self.assertEqual([(x.satir, x.seviye) for x in n], [(3, "uyarı"), (6, "uyarı")])
        self.assertIn("2. satırda", n[0].mesaj)
        self.assertIn("4. satırda", n[1].mesaj)

        h, n = denetle_kaynak('x = 2\nx değerine göre\n    1 ise\n        yaz("bir")\n    2 ise\n        yaz("iki")\n    2 ise\n        yaz("yine iki")\n')
        self.assertEqual(h, [])
        self.assertEqual([(x.satir, x.seviye) for x in n], [(7, "uyarı")])
        self.assertIn("5. satırda", n[0].mesaj)

    def test_kullan_bir_kez_denetim_kurallari(self):
        """Dairesel 'kullan' uyarısı, kendini yükleme hatası, m.SABİT atama hatası, iki yoldan gelen aynı kalıp."""
        import tempfile
        with tempfile.TemporaryDirectory(prefix="petek_den_k1_") as td:
            def yaz_dosya(rel, icerik):
                tam = os.path.join(td, rel)
                os.makedirs(os.path.dirname(tam), exist_ok=True)
                with open(tam, "w", encoding="utf-8") as fh:
                    fh.write(icerik)
                return tam

            # 1. Dairesel 'kullan' -> uyarı ("dosya ikinci kez çalıştırılmaz"), hata yok
            yaz_dosya("a.bal", 'kullan "b" b olarak\nişlev f() = 1\n')
            yaz_dosya("b.bal", 'kullan "a" a olarak\nişlev g() = a.f()\n')
            ana_d = yaz_dosya("ana_d.bal", 'kullan "a" a olarak\nyaz(a.f())\n')
            h, n = denetle_kaynak(_oku(ana_d), dosya_adi=ana_d)
            self.assertEqual(h, [])
            self.assertTrue(any(x.seviye == "uyarı" and "dosya ikinci kez çalıştırılmaz" in x.mesaj for x in n), n)

            # 2. Doğrudan kendini yükleme -> hata
            ana_k = yaz_dosya("ana_k.bal", 'kullan "ana_k"\n')
            h, _ = denetle_kaynak('kullan "ana_k"\n', dosya_adi=ana_k)
            self.assertEqual(len(h), 1)
            self.assertIn("kendini yükleyemez", h[0].mesaj)

            # 3. m.SABİT = ... -> hata; m.n = ... (değişken) -> temiz
            yaz_dosya("sayac.bal", "değişken n = 0\nsabit ÜST = 6\nişlev artır()\n    n += 1\n    döndür n\n")
            ana_s = yaz_dosya("ana_s.bal", 'kullan "sayac" s olarak\ns.n = 5\ns.ÜST = 3\n')
            h, _ = denetle_kaynak(_oku(ana_s), dosya_adi=ana_s)
            self.assertEqual([(x.satir, x.mesaj) for x in h], [(3, "'ÜST' bir sabittir, değeri sonradan değiştirilemez.")])

            # 4. İki yoldan gelen aynı kalıp aynı türdür; farklı dosyanın aynı adlı kalıbı farklı türdür
            yaz_dosya("kutu.bal", "kalıp Kutu:\n    x = 0\nişlev yap(v) Kutu döndürür\n    döndür Kutu(v)\n")
            yaz_dosya("sarmal.bal", 'kullan "kutu" k olarak\nişlev sarmal_yap(v) k.Kutu döndürür\n    döndür k.yap(v)\n')
            yaz_dosya("baska_kutu.bal", "kalıp Kutu:\n    x = 0\nişlev baska_yap(v) Kutu döndürür\n    döndür Kutu(v)\n")
            ana_t = yaz_dosya(
                "ana_t.bal",
                'kullan "kutu" k olarak\nkullan "sarmal" s olarak\n'
                "işlev al(c: k.Kutu)\n    yaz(c.x)\n"
                "al(s.sarmal_yap(2))\n",
            )
            h, _ = denetle_kaynak(_oku(ana_t), dosya_adi=ana_t)
            self.assertEqual(h, [])

            ana_f = yaz_dosya(
                "ana_f.bal",
                'kullan "kutu" k olarak\nkullan "baska_kutu" bk olarak\n'
                "işlev al(c: k.Kutu)\n    yaz(c.x)\n"
                "al(bk.baska_yap(2))\n",
            )
            h, _ = denetle_kaynak(_oku(ana_f), dosya_adi=ana_f)
            self.assertEqual(len(h), 1)
            self.assertEqual(h[0].satir, 5)


if __name__ == "__main__":
    unittest.main()
