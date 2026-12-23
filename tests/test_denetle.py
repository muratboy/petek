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
        beklenen = [(3, "Bunu mu demek istedin: 'öğrenciler'"), (6, "Bunu mu demek istedin: 'öğretmenler'"), (7, None)]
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
        self.assertIn("'topla' işlevi en az 2 argüman bekliyor, ancak 1 argüman verdin.", hatalar[0].mesaj)

    def test_28_cagri_fazla_arguman_hatasi(self):
        kod = """
        işlev tek_param(x)
            döndür x
        tek_param(1, 2, 3)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'tek_param' işlevi en fazla 1 argüman alabilir, ancak 3 argüman verdin.", hatalar[0].mesaj)

    def test_29_cagri_bilinmeyen_adli_arguman(self):
        kod = """
        işlev yap(hiz, yon = 1)
            döndür hiz
        yap(10, yanlis_ad: 2)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'yap' işlevinde 'yanlis_ad' adında bir parametre yok.", hatalar[0].mesaj)

    def test_30_yerlesik_cagri_arguman_sayisi(self):
        kod = """
        uzunluk()
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'uzunluk' işlevi en az 1 argüman bekliyor, ancak 0 argüman verdin.", hatalar[0].mesaj)

    def test_31_yerlesik_bilinmeyen_adli_arguman(self):
        kod = """
        sırala([3, 1, 2], olmayan_secenek: doğru)
        """
        hatalar, notlar = denetle_kaynak(kod)
        self.assertGreaterEqual(len(hatalar), 1)
        self.assertIn("'sırala' yerleşik işlevinde 'olmayan_secenek' adında bir parametre yok.", hatalar[0].mesaj)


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
        self.assertIn("'ekle' yerleşik işlevinde 'listeye' adında bir parametre yok.", hatalar[0].mesaj)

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
        self.assertIn("topla", mesajlar)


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
                self.assertIn("'topla' işlevi en az 2 argüman bekliyor", mesajlar)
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


if __name__ == "__main__":
    unittest.main()
