"""
Petek Programlama Dili - Etkileşimli Öğretici ve Kapsamlı Başvuru Dokümantasyonu
Modül: ogretici.py

Bu modül:
1. 12 adımlı etkileşimli Petek müfredatını (DERSLER),
2. Ayrıntılı başvuru dokümantasyonu konularını ve yerleşikler sözlüğünü (DOKUMANTASYON),
3. Gerçek Petek motoru üzerinden görev doğrulama sistemini (ogretici_kodu_dogrula),
4. Hem canlı sunucu hem de çevrimdışı (file://) çalışan çift motorlu tek dosya HTML üretecini
   (ogretici_html_uret, statik_ogretici_olustur) içerir.
"""

import sys
import os
import re
import json
import html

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

from petek.web import petek_kodu_calistir
from petek.belirtec import (
    _TEMEL_ANAHTAR_KELIMELER, _TEMEL_SERT_KELIMELER, _TEMEL_YUMUSAK_KELIMELER,
    ascii_katla
)
from petek.yerlesik import varsayilan_ortami_olustur, YERLESIK_PARAMETRELERI


# -----------------------------------------------------------------------------
# 1. ETKİLEŞİMLİ DERSLER MÜFREDATI (12 DERS)
# -----------------------------------------------------------------------------

DERSLER = [
    {
        "id": "ders_01",
        "baslik": "1. Merhaba Petek ve Yorumlar",
        "kategori": "Temel Kavramlar",
        "sure_tahmini": "3 dk",
        "seviye": "Başlangıç",
        "ozet": "yazdır() işlevi ile ekrana metin basma ve # ile /* ... */ yorum satırları.",
        "aciklama_html": """
<p><strong>Petek</strong> dünyasına hoş geldin! İlk programında ekrana bir mesaj yazdıracağız ve kodumuzu açıklayan yorum satırları ekleyeceğiz.</p>
<h4>Temel Sözdizim:</h4>
<ul>
  <li><code>yazdır("Merhaba!")</code>: Ekrana (konsola) metin yazar. Birden çok değeri virgülle ayırarak yazdırabilirsin: <code>yazdır("Bal", 100)</code>.</li>
  <li><code># Tek satırlı yorum</code>: <code>#</code> işaretinden satır sonuna kadar olan kısımlar yorumdur, bilgisayar tarafından çalıştırılmaz.</li>
  <li><code>/* Çok satırlı yorum */</code>: Birden fazla satıra yayılan açıklama blokları için kullanılır.</li>
</ul>
""",
        "gorev": "Ekrana tam olarak <code>Merhaba Petek!</code> metnini yazdır ve altına en az bir yorum satırı (<code># ...</code> veya <code>/* ... */</code>) ekle.",
        "ipucu": "<code>yazdır(\"Merhaba Petek!\")</code> yazdıktan sonra bir alt satıra <code># İlk Petek programım</code> ekleyebilirsin.",
        "baslangic_kodu": """# Petek Dünyasına Hoş Geldin!
# Aşağıya kodunu yaz:
""",
        "cozum_kodu": """# İlk Petek Programı
yazdır("Merhaba Petek!")
# Program başarıyla tamamlandı!
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Merhaba Petek!"],
            "kod_desenleri": [r"yazdır\s*\(", r"(?:#|/\*)"]
        },
        "ilgili_dok_anahtarlari": ["anahtar_kelimeler", "yerlesikler_sozlugu"]
    },
    {
        "id": "ders_02",
        "baslik": "2. Değişkenler, Sabitler ve Türler",
        "kategori": "Temel Kavramlar",
        "sure_tahmini": "5 dk",
        "seviye": "Başlangıç",
        "ozet": "değişken ve sabit tanımlama; sayı, metin, mantık, boş türleri ve tür() işlevi.",
        "aciklama_html": """
<p>Petek'te verileri saklamak için <code>değişken</code> ve değeri sonradan değiştirilemeyen <code>sabit</code> anahtar kelimeleri kullanılır.</p>
<h4>Veri Türleri:</h4>
<ul>
  <li><strong>Sayı (sayı):</strong> Tam sayılar (<code>24</code>) ve ondalık sayılar (<code>3.14</code>). Petek ondalık sayılarda finansal hassasiyetli <em>Decimal</em> aritmetiği kullanır.</li>
  <li><strong>Metin (metin):</strong> Çift veya tek tırnak içindeki yazılar (<code>"Altın Petek"</code>).</li>
  <li><strong>Mantık (mantık):</strong> <code>doğru</code> veya <code>yanlış</code>.</li>
  <li><strong>Boşluk (boş):</strong> Değersizlik belirten <code>boş</code> (veya <code>yok</code>).</li>
  <li><code>tür(değer)</code>: Bir değerin tür adını Türkçe metin olarak döner (<code>"sayı"</code>, <code>"metin"</code> vb.).</li>
</ul>
<h4>Çoklu Atama:</h4>
<p>Birden çok ada tek satırda değer verilebilir; geçici değişken olmadan takas yapılır: <code>a, b = 1, 2</code> ve <code>a, b = b, a</code>. Sağda tek bir liste varsa öğelerine çözülür: <code>ilk, ikinci = [10, 20]</code>.</p>
""",
        "gorev": "<code>değişken kovan_adi = \"Altın Petek\"</code> ve <code>sabit petek_sayisi = 24</code> tanımla. Her iki değişkeni ve <code>tür(...)</code> işleviyle türlerini ekrana yazdır.",
        "ipucu": "<code>yazdır(kovan_adi, tür(kovan_adi))</code> ve <code>yazdır(petek_sayisi, tür(petek_sayisi))</code> kullanabilirsin.",
        "baslangic_kodu": """# Değişken ve sabitleri tanımla ve türlerini yazdır:
""",
        "cozum_kodu": """değişken kovan_adi = "Altın Petek"
sabit petek_sayisi = 24
yazdır(kovan_adi, tür(kovan_adi))
yazdır(petek_sayisi, tür(petek_sayisi))
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Altın Petek", "24", "metin", "sayı"],
            "kod_desenleri": [r"değişken\s+kovan_adi", r"sabit\s+petek_sayisi", r"tür\s*\("]
        },
        "ilgili_dok_anahtarlari": ["kapsam_ve_turler", "anahtar_kelimeler", "yerlesikler_sozlugu"]
    },
    {
        "id": "ders_03",
        "baslik": "3. Metin İçi İfade ve Türkçe Ek Uyumu",
        "kategori": "Metin ve Dil",
        "sure_tahmini": "5 dk",
        "seviye": "Başlangıç",
        "ozet": "\"{ifade}\" enterpolasyonu, {{}} kaçışları, akıllı {n:den} ek uyumu ve büyük_harf.",
        "aciklama_html": """
<p>Petek'te metinler içinde süslü parantez ile ifadeler doğrudan değerlendirilir: <code>\"{ifade}\"</code>. Metin ile sayıyı <code>+</code> ile toplamak yasaktır; enterpolasyon dili hem temiz hem güvenli kılar.</p>
<h4>Türkçe Akıllı Ek Motoru:</h4>
<p>Metin içi ifadelerde iki nokta (<code>:</code>) ile Türkçe durum eki eklendiğinde büyük/küçük ünlü uyumu ve ünsüz yumuşaması/benzeşmesi otomatik işletilir:</p>
<ul>
  <li><code>\"{arı:den}\"</code> -> <code>arı = 15</code> ise otomatik olarak <code>15'ten</code> üretir!</li>
  <li><code>\"{sehir:e}\"</code> -> <code>sehir = \"Ankara\"</code> ise <code>Ankara'ya</code> üretir.</li>
  <li>Süslü parantezin kendisini metinde göstermek için <code>{{</code> ve <code>}}</code> veya <code>\\{</code> kullanılır.</li>
  <li><code>büyük_harf(\"petek\")</code> -> <code>\"PETEK\"</code>, <code>küçük_harf(\"IŞIK\")</code> -> <code>\"ışık\"</code>.</li>
</ul>
""",
        "gorev": "<code>arı = 15</code> olsun. <code>yazdır(\"{arı:den} fazla bal arısı kovanda çalışıyor.\")</code> ve <code>yazdır(büyük_harf(\"petek\"))</code> çalıştırarak Türkçe ek uyumunu gözlemle.",
        "ipucu": "<code>değişken arı = 15</code> yazıp ardından iki <code>yazdır(...)</code> çağrısını ekle.",
        "baslangic_kodu": """değişken arı = 15
# Metin içi ifade ve ek uyumunu yazdır:
""",
        "cozum_kodu": """değişken arı = 15
yazdır("{arı:den} fazla bal arısı kovanda çalışıyor.")
yazdır(büyük_harf("petek"))
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["15'ten fazla bal arısı kovanda çalışıyor.", "PETEK"],
            "kod_desenleri": [r"\{arı:den\}", r"büyük_harf\s*\("]
        },
        "ilgili_dok_anahtarlari": ["metin_ve_ek", "yerlesikler_sozlugu"]
    },
    {
        "id": "ders_04",
        "baslik": "4. Koşullar ve Seçim Yapısı",
        "kategori": "Kontrol Akışı",
        "sure_tahmini": "5 dk",
        "seviye": "Temel",
        "ozet": "eğer ... ise ... değilse, ve / veya / değil işleçleri ve değerine göre seçim yapısı.",
        "aciklama_html": """
<p>Petek'te program akışını yönlendirmek için doğal Türkçe koşul ve seçim kalıpları kullanılır:</p>
<pre><code>eğer sicaklik &gt; 25 ise:
    yazdır("Kovan havalandırılmalı")
değilse:
    yazdır("Sıcaklık normal")</code></pre>
<h4>Seçim (Eşleme) Yapısı:</h4>
<pre><code>durum değerine göre:
    "aktif" ise:
        yazdır("Kovan faal")
    değilse:
        yazdır("Dinlenmede")</code></pre>
<p>Mantıksal işleçler olarak Türkçe <code>ve</code>, <code>veya</code> ve <code>değil</code> kelimeleri kullanılır.</p>
<h4>Aralık, Çoklu Seçenek ve Değer Üreten Seçim:</h4>
<p>Bir dal kapalı aralık (<code>85 .. 100</code>) ya da virgülle ayrılmış seçenekler (<code>"muaf", "izinli"</code>) içerebilir. Seçim bir değer de üretebilir; o zaman <code>değilse</code> dalı zorunludur:</p>
<pre><code>not_harfi = puan değerine göre:
    85 .. 100        ise "Pekiyi"
    70 .. 84         ise "İyi"
    "muaf", "izinli" ise "Geçti"
    değilse              "Kaldı"</code></pre>
""",
        "gorev": "<code>sicaklik = 28</code> ve <code>durum = \"aktif\"</code> tanımla. Sıcaklık 25'ten büyükse \"Kovan havalandırılmalı\", değilse \"Kovan sıcaklığı normal\" yazdır. Durum içinse <code>değerine göre</code> yapısıyla \"aktif\" ise \"Kovan faal durumda\" yazdır.",
        "ipucu": "<code>eğer sicaklik > 25 ise:</code> bloğu ve <code>durum değerine göre:</code> bloğunu art arda kur.",
        "baslangic_kodu": """değişken sicaklik = 28
değişken durum = "aktif"

# Koşul ve seçim bloklarını oluştur:
""",
        "cozum_kodu": """değişken sicaklik = 28
değişken durum = "aktif"
eğer sicaklik > 25 ise:
    yazdır("Kovan havalandırılmalı")
değilse:
    yazdır("Kovan sıcaklığı normal")

durum değerine göre:
    "aktif" ise:
        yazdır("Kovan faal durumda")
    değilse:
        yazdır("Kovan dinleniyor")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Kovan havalandırılmalı", "Kovan faal durumda"],
            "kod_desenleri": [r"eğer\s+.*ise:", r"değerine\s+göre:"]
        },
        "ilgili_dok_anahtarlari": ["anahtar_kelimeler", "kapsam_ve_turler"]
    },
    {
        "id": "ders_05",
        "baslik": "5. Döngüler ve Aralıklar (İki Ucu Dahil)",
        "kategori": "Kontrol Akışı",
        "sure_tahmini": "6 dk",
        "seviye": "Temel",
        "ozet": "1 .. 5 arası her i için, adım belirleme, iken döngüsü ve N kez tekrarla.",
        "aciklama_html": """
<p>Petek'te aralıklar günlük dildeki gibi <strong>iki ucu dahil</strong> sayılır: <code>1 .. 5</code> "1'den 5'e kadar" demektir ve 5 de dahildir.</p>
<ul>
  <li><code>1 .. 5 arası her i için:</code> döngüsü sırasıyla <code>1, 2, 3, 4, 5</code> değerlerini alır (5 dahildir).</li>
  <li><code>1 .. 10 arası 2 adım her i için:</code> ikişer ikişer atlayarak çalışır (kısaca <code>1 .. 10 arası ikişer her i için:</code>).</li>
  <li><code>3 kez tekrarla:</code> sayaç değişkenine ihtiyaç duyulmayan durumlar için en temiz tekrarlama yapısıdır.</li>
  <li><code>iken koşul yap:</code> koşul doğru olduğu sürece çalışmaya devam eder. Döngüyü kırmak için <code>kır</code>, sıradaki tura geçmek için <code>devam</code> kullanılır.</li>
  <li>Bir listenin indeksleri <code>0</code>'dan başlar (6. ders); listeyi gezmek için çoğu zaman indekse gerek yoktur: <code>her x içinde liste</code> ya da indeksle birlikte <code>her i, x içinde liste</code>.</li>
</ul>
""",
        "gorev": "<code>1 .. 5 arası her i için:</code> döngüsüyle her adımda <code>i * 2</code> yazdır. Ardından <code>3 kez tekrarla:</code> bloğu ile ekrana <code>\"Vızzz!\"</code> yazdır.",
        "ipucu": "Girintiye (4 boşluk) dikkat et: döngü gövdesi girintili olmalıdır.",
        "baslangic_kodu": """# 1..5 arası döngü ve 3 kez tekrarla:
""",
        "cozum_kodu": """1 .. 5 arası her i için:
    yazdır(i * 2)

3 kez tekrarla:
    yazdır("Vızzz!")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["2", "4", "6", "8", "10", "Vızzz!"],
            "kod_desenleri": [r"1\s*\.\.\s*5\s+arası\s+her\s+\w+\s+için:", r"3\s+kez\s+tekrarla:"]
        },
        "ilgili_dok_anahtarlari": ["sayma_modeli", "anahtar_kelimeler"]
    },
    {
        "id": "ders_06",
        "baslik": "6. Listeler ve Sözlükler (0-Tabanlı İndeks)",
        "kategori": "Veri Yapıları",
        "sure_tahmini": "7 dk",
        "seviye": "Orta",
        "ozet": "Listelerde 0-tabanlı indeksleme (liste[0]), Python'daki gibi dilimleme (liste[1:4]), ekle, çıkar, sırala ve sözlükler.",
        "aciklama_html": """
<p>Petek'te listeler köşeli parantezle (<code>[\"Lavanta\", \"Kekik\"]</code>), sözlükler süslü parantezle (<code>{\"kovan\": 1}</code>) tanımlanır.</p>
<h4>0-Tabanlı İndeksleme Kuralı:</h4>
<ul>
  <li>İlk eleman <code>liste[0]</code>, ikincisi <code>liste[1]</code> dir: indeks, elemanın <em>baştan uzaklığıdır</em> (Python, C ve JavaScript'teki gibi).</li>
  <li>Son eleman <code>liste[-1]</code>, sondan bir önceki <code>liste[-2]</code> dir. Son geçerli pozitif indeks <code>uzunluk(liste) - 1</code> dir; <code>liste[uzunluk(liste)]</code> sınır dışı hatası verir.</li>
  <li>Dilimleme Python'daki gibi <code>liste[baş:bitiş]</code> şeklinde yapılır ve <strong>bitiş hariçtir</strong>: <code>liste[1:4]</code> 1, 2 ve 3 indeksli elemanları, <code>liste[:3]</code> ilk üçünü, <code>liste[-2:]</code> son ikisini, <code>liste[::-1]</code> tersini verir.</li>
  <li>Yerleşik işlevler: <code>ekle(liste, eleman)</code>, <code>çıkar(liste, indeks)</code>, <code>sırala(liste)</code>, <code>uzunluk(liste)</code>.</li>
</ul>
""",
        "gorev": "<code>petekler = [\"Lavanta\", \"Kekik\", \"Kestane\"]</code> listesi oluştur. İlk çiçeği (<code>petekler[0]</code>) yazdır, <code>ekle(petekler, \"Akasya\")</code> ile yeni çiçek ekle ve <code>sırala(petekler)</code> ile sıralayarak ekrana yazdır.",
        "ipucu": "<code>yazdır(\"İlk çiçek:\", petekler[0])</code> ardından <code>ekle</code> ve <code>sırala</code> çağrılarını yap.",
        "baslangic_kodu": """petekler = ["Lavanta", "Kekik", "Kestane"]
# İlk elemanı yazdır, Akasya ekle ve sırala:
""",
        "cozum_kodu": """petekler = ["Lavanta", "Kekik", "Kestane"]
yazdır("İlk çiçek:", petekler[0])
ekle(petekler, "Akasya")
sirali = sırala(petekler)
yazdır("Sıralı liste:", sirali)
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["İlk çiçek: Lavanta", "Akasya"],
            "kod_desenleri": [r"petekler\[0\]", r"ekle\s*\(", r"sırala\s*\("]
        },
        "ilgili_dok_anahtarlari": ["sayma_modeli", "yerlesikler_sozlugu"]
    },
    {
        "id": "ders_07",
        "baslik": "7. İşlevler, Varsayılanlar ve Boru Hattı",
        "kategori": "İşlevsel Programlama",
        "sure_tahmini": "6 dk",
        "seviye": "Orta",
        "ozet": "işlev/görev tanımlama, döndür/ver, adlandırılmış parametreler ve -> akış işleci.",
        "aciklama_html": """
<p>İşlevler <code>görev</code> veya <code>işlev</code> anahtar kelimesiyle tanımlanır. Değer döndürmek için <code>ver</code> veya <code>döndür</code> kullanılır:</p>
<pre><code>görev ucle_carp(n):
    ver n * 3</code></pre>
<h4>Boru Hattı (Akış) İşleci (<code>-></code>):</h4>
<p>Verilerin işlevden işleve doğal bir sırayla akmasını sağlar. Örneğin <code>x -> f -> g -> yazdır</code> ifadesi, <code>yazdır(g(f(x)))</code> anlamına gelir.</p>
<p>Sol değer sağdaki çağrının ilk argümanı olur; başka bir yere gitmesi gerekiyorsa o yere <code>_</code> yazılır: <code>10 -> çıkar(3, _)</code> = <code>çıkar(3, 10)</code>.</p>
""",
        "gorev": "<code>görev ucle_carp(n): ver n * 3</code> ve <code>görev bir_ekle(n): ver n + 1</code> işlevlerini tanımla. <code>5 -> ucle_carp -> bir_ekle -> yazdır</code> boru hattını çalıştırarak 16 sonucunu al.",
        "ipucu": "Her iki işlevi girintili olarak tanımla, ardından <code>-></code> ile zincirleme çağrıyı yap.",
        "baslangic_kodu": """# İşlevleri tanımla ve -> boru hattı ile çalıştır:
""",
        "cozum_kodu": """görev ucle_carp(n):
    ver n * 3

görev bir_ekle(n):
    ver n + 1

5 -> ucle_carp -> bir_ekle -> yazdır
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["16"],
            "kod_desenleri": [r"(?:görev|işlev)\s+ucle_carp", r"(?:görev|işlev)\s+bir_ekle", r"->\s*ucle_carp\s*->\s*bir_ekle\s*->\s*yazdır"]
        },
        "ilgili_dok_anahtarlari": ["anahtar_kelimeler", "kapsam_ve_turler"]
    },
    {
        "id": "ders_08",
        "baslik": "8. Kalıplar ve Hücreler (Nesne Modeli)",
        "kategori": "Nesne Yönelimli",
        "sure_tahmini": "8 dk",
        "seviye": "İleri",
        "ozet": "kalıp/hücre tanımı, kur yapıcı metodu, bu/kendisi başvurusu ve metotlar.",
        "aciklama_html": """
<p>Petek'te nesne yönelimli yapılar <code>kalıp</code> (veya <code>hücre</code>) ile kurulur:</p>
<pre><code>kalıp Petek:
    tip = "Genel"
    doluluk = 0

    görev kur(bu, tip):
        bu.tip = tip
        bu.doluluk = 0

    görev doldur(bu, miktar):
        bu.doluluk += miktar
        ver bu.doluluk</code></pre>
<p>Metotların ilk parametresi nesnenin kendisini temsil eden <code>bu</code> (veya <code>kendisi</code>) kelimesidir. Nesne <code>p = Petek(\"Süzme\")</code> şeklinde üretilir ve metotları <code>p.doldur(30)</code> ile çağrılır.</p>
""",
        "gorev": "Yukarıdaki gibi <code>kalıp Petek</code> tanımla. <code>p = Petek(\"Süzme\")</code> nesnesi oluştur, <code>p.doldur(30)</code> çağır ve <code>yazdır(\"Petek tipi:\", p.tip, \"Doluluk:\", p.doluluk)</code> ile çıktıyı yazdır.",
        "ipucu": "<code>kur(bu, tip)</code> yapıcısında <code>bu.tip = tip</code> atamasını yapmayı unutma.",
        "baslangic_kodu": """# Kalıp Petek yapısını tanımla ve bir örnek oluştur:
""",
        "cozum_kodu": """kalıp Petek:
    tip = "Genel"
    doluluk = 0
    görev kur(bu, tip):
        bu.tip = tip
        bu.doluluk = 0
    görev doldur(bu, miktar):
        bu.doluluk += miktar
        ver bu.doluluk

p = Petek("Süzme")
p.doldur(30)
yazdır("Petek tipi:", p.tip, "Doluluk:", p.doluluk)
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Petek tipi: Süzme", "30"],
            "kod_desenleri": [r"kalıp\s+Petek:", r"görev\s+kur\s*\(bu", r"p\.doldur\(30\)"]
        },
        "ilgili_dok_anahtarlari": ["kalip_ve_arilar", "anahtar_kelimeler"]
    },
    {
        "id": "ders_09",
        "baslik": "9. Arı Çizim Motoru (SVG)",
        "kategori": "Görsel Sanat ve Çizim",
        "sure_tahmini": "5 dk",
        "seviye": "Orta",
        "ozet": "çizim_temizle, renk, ileri, sağa_dön, sola_dön ve petek_çiz ile SVG üretimi.",
        "aciklama_html": """
<p>Petek, kaplumbağa grafiği tarzında 60 derecelik altıgen geometriye sahip dahili bir <strong>Arı Çizim</strong> motoru barındırır!</p>
<ul>
  <li><code>çizim_temizle()</code>: Çizim tuvalini ve arının konumunu sıfırlar.</li>
  <li><code>renk(\"altın\")</code>: Kalem rengini ayarlar (<code>\"altın\"</code>, <code>\"bal\"</code>, <code>\"mavi\"</code>, <code>\"kırmızı\"</code> veya <code>\"#FFD700\"</code>).</li>
  <li><code>petek_çiz(kenar)</code>: 6 kenarlı tam bir altıgen petek hücresi çizer.</li>
  <li><code>ileri(mesafe)</code>, <code>geri(mesafe)</code>, <code>sağa_dön(derece)</code>, <code>sola_dön(derece)</code>.</li>
</ul>
<p>Çizilen tüm çizgiler web arayüzünde canlı SVG olarak sağ panelde anında görüntülenir!</p>
""",
        "gorev": "<code>çizim_temizle()</code> çağır, rengi <code>\"altın\"</code> yap, <code>petek_çiz(40)</code> ile altıgen petek çiz ve konsola <code>yazdır(\"Çizim tamamlandı!\")</code> yazdır.",
        "ipucu": "Sırasıyla <code>çizim_temizle()</code>, <code>renk(\"altın\")</code> ve <code>petek_çiz(40)</code> çağır.",
        "baslangic_kodu": """# Arı Çizim motoruyla altın petek çiz:
""",
        "cozum_kodu": """çizim_temizle()
renk("altın")
petek_çiz(40)
yazdır("Çizim tamamlandı!")
""",
        "dogrulama": {
            "cizim_sekil_en_az": 1,
            "cikti_satirlari_icerir": ["Çizim tamamlandı!"],
            "kod_desenleri": [r"çizim_temizle\(\)", r"renk\(", r"petek_çiz\("]
        },
        "ilgili_dok_anahtarlari": ["yerlesikler_sozlugu"]
    },
    {
        "id": "ders_10",
        "baslik": "10. Modüller ve 'kullan ... olarak ...' Ad Alanları",
        "kategori": "Modüler Kodlama",
        "sure_tahmini": "5 dk",
        "seviye": "İleri",
        "ozet": "kullan deyimi, kullan \"cizim\" olarak cz ad alanı takma adı ve kapsam izolasyonu.",
        "aciklama_html": """
<p>Büyük projelerde kodları modüllere ayırmak için <code>kullan</code> anahtar kelimesi kullanılır:</p>
<pre><code>kullan "cizim" olarak cz

cz.çizim_temizle()
cz.renk("mavi")
cz.ileri(50)</code></pre>
<p><code>olarak takma_ad</code> kullanımı, modüldeki işlevleri ad alanı (namespace) altında toplayarak küresel kapsamın kirlenmesini önler ve kodun hangi kütüphaneden geldiğini açıkça gösterir.</p>
""",
        "gorev": "<code>kullan \"cizim\" olarak cz</code> ile çizim modülünü ad alanıyla içe aktar. <code>cz.çizim_temizle()</code>, <code>cz.renk(\"mavi\")</code> ve <code>cz.ileri(50)</code> çalıştırarak <code>yazdır(\"Modül başarıyla kullanıldı\")</code> yazdır.",
        "ipucu": "Tüm çizim işlevlerinin başına <code>cz.</code> eklemeyi unutma.",
        "baslangic_kodu": """# Modül içe aktarımı ve ad alanı kullanımı:
""",
        "cozum_kodu": """kullan "cizim" olarak cz
cz.çizim_temizle()
cz.renk("mavi")
cz.ileri(50)
yazdır("Modül başarıyla kullanıldı")
""",
        "dogrulama": {
            "cizim_sekil_en_az": 1,
            "cikti_satirlari_icerir": ["Modül başarıyla kullanıldı"],
            "kod_desenleri": [r'kullan\s+"cizim"\s+olarak\s+cz', r"cz\.ileri\("]
        },
        "ilgili_dok_anahtarlari": ["moduller_ve_araclar", "anahtar_kelimeler"]
    },
    {
        "id": "ders_11",
        "baslik": "11. Hata Yönetimi ve Eşzamanlı Arılar",
        "kategori": "İleri Konular",
        "sure_tahmini": "8 dk",
        "seviye": "İleri",
        "ozet": "dene ... yakala, aksilik olursa, arı başlat iş parçacığı ve petek_kuyruğu iletişimi.",
        "aciklama_html": """
<p>Petek'te program hatalarını zarifçe yakalamak için <code>dene ... yakala hata</code> veya <code>aksilik olursa</code> kalıbı kullanılır:</p>
<pre><code>dene:
    x = sayı("gecersiz")
yakala hata:
    yazdır("Hata yakalandı!")</code></pre>
<h4>Eşzamanlı İşçi Arılar:</h4>
<p>Arka planda çalışan eşzamanlı iş parçacıkları <code>arı başlat işlev()</code> ile oluşturulur. Görevin tamamlanmasını beklemek ve dönüş değerini almak için <code>arı_nesnesi.bekle()</code> çağrılır. Arılar arasında veri aktarımı için <code>petek_kuyruğu()</code> kullanılır.</p>
""",
        "gorev": "Bir <code>dene ... yakala hata</code> bloğunda <code>sayı(\"gecersiz\")</code> çağrısını yakalayarak \"Hata yakalandı!\" yazdır. Ardından <code>görev nektar(): ver \"Bal hazır\"</code> tanımlayıp <code>a = arı başlat nektar()</code> ile çalıştır ve <code>yazdır(a.bekle())</code> sonucunu al.",
        "ipucu": "<code>dene:</code> altında hatalı işlemi, <code>yakala hata:</code> altında mesajı yazdır.",
        "baslangic_kodu": """# Hata yakalama ve arı eşzamanlılığı:
""",
        "cozum_kodu": """dene:
    x = sayı("gecersiz")
yakala hata:
    yazdır("Hata yakalandı!")

görev nektar():
    ver "Bal hazır"

a = arı başlat nektar()
yazdır(a.bekle())
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Hata yakalandı!", "Bal hazır"],
            "kod_desenleri": [r"dene:", r"yakala\s+\w+:", r"arı\s+başlat"]
        },
        "ilgili_dok_anahtarlari": ["kalip_ve_arilar", "anahtar_kelimeler"]
    },
    {
        "id": "ders_12",
        "baslik": "12. Doğrulama ve Araç Zinciri",
        "kategori": "Test ve Araçlar",
        "sure_tahmini": "6 dk",
        "seviye": "İleri",
        "ozet": "doğrula() yerleşik işlevi, DogrulamaHatasi, petek test, --hızlı, petek derle ve petek lsp araçları.",
        "aciklama_html": """
<p>Petek ekosistemi, profesyonel yazılım geliştirme pratiklerini ana dilde sunan araçlarla donatılmıştır:</p>
<ul>
  <li><code>doğrula(koşul, "Hata mesajı")</code>: Bir koşulun doğruluğunu denetler. Yanlışsa <code>DogrulamaHatasi</code> fırlatır. Birim testlerde sav (assert) olarak kullanılır.</li>
  <li><code>petek test [dizin]</code>: Kaynak dosyalarındaki test işlevlerini (<code>sinav_...</code> veya <code>test_...</code>) otomatik bulur, çalıştırır ve <code>.beklenen</code> dosyalarıyla karşılaştırır.</li>
  <li><code>petek --hızlı program.bal</code>: Kodu saf Python'a derleyerek ~10 kat daha hızlı çalıştırır.</li>
  <li><code>petek derle program.bal</code>: Hiç tür yazmadan yazdığın programı yerel makine koduna derler (türleri derleyici çıkarır, arka planda C kullanılır). Derlenmiş program yorumlayıcıyla <strong>aynı çıktıyı</strong> verir ve yüzlerce kat hızlı çalışabilir; güvenle derleyemediği bir yapıyı ise satırını göstererek açıkça reddeder.</li>
  <li><code>petek derle program.bal --hızlı-gerçek</code>: Ondalıklı sayıları donanımın <code>double</code> türüyle hesaplar; çok daha hızlıdır ama son basamaklar yorumlayıcıdan ayrılabilir.</li>
  <li><code>petek lsp</code>: VS Code ve modern editörler için anlık sözdizim denetimi, tamamlama ve yardım sağlayan Dil Sunucusunu başlatır.</li>
</ul>
""",
        "gorev": "<code>değişken kovan_sayisi = 10</code> tanımla. <code>doğrula(kovan_sayisi == 10, \"Kovan sayısı 10 olmalı\")</code> ile doğrula ve başarılı olunca <code>yazdır(\"Tüm testler başarılı!\")</code> yazdır.",
        "ipucu": "<code>doğrula</code> işlevinde koşul doğru olduğu sürece hata verilmez ve program akışı devam eder.",
        "baslangic_kodu": """değişken kovan_sayisi = 10
# doğrula() ile kovan_sayisi'nin 10 olduğunu denetle:
""",
        "cozum_kodu": """değişken kovan_sayisi = 10
doğrula(kovan_sayisi == 10, "Kovan sayısı 10 olmalı")
yazdır("Tüm testler başarılı!")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Tüm testler başarılı!"],
            "kod_desenleri": [r"doğrula\s*\(.*=="]
        },
        "ilgili_dok_anahtarlari": ["moduller_ve_araclar", "yerlesikler_sozlugu"]
    }
]


# -----------------------------------------------------------------------------
# 2. AYRINTILI BAŞVURU DOKÜMANTASYONU (7 KONU)
# -----------------------------------------------------------------------------

def _yerlesikler_sozlugu_html_uret():
    """yerlesik.py ortamındaki fonksiyonlardan dinamik ve düzenli sözlük HTML'i üretir."""
    kategoriler = {
        "Girdi / Çıktı": [
            ("yazdır", "yazdır(*argumanlar)", "Ekrana boşlukla ayırarak değerleri yazar ve satır atlar.", "yazdır(\"Bal:\", 50)"),
            ("oku", "oku(mesaj=\"\")", "Terminalden kullanıcı girdisi alır.", "ad = oku(\"Adın ne? \")"),
            ("sayı_oku", "sayı_oku(mesaj=\"\")", "Geçerli bir sayı girilene kadar sorarak sayı okur.", "yas = sayı_oku(\"Yaşın: \")")
        ],
        "Tür Dönüşümleri": [
            ("sayı", "sayı(deger)", "Metin veya mantık değerini sayıya (Decimal/int) çevirir.", "s = sayı(\"42.5\")"),
            ("metin", "metin(deger)", "Herhangi bir değeri metne dönüştürür.", "m = metin(120)"),
            ("mantık", "mantık(deger)", "Doğruluk kuralına göre doğru veya yanlış döner.", "b = mantık(1)"),
            ("tür", "tür(deger)", "Değerin Türkçe tür adını döndürür ('sayı', 'metin'...).", "t = tür([1, 2])")
        ],
        "Dizi ve Koleksiyon": [
            ("uzunluk", "uzunluk(koleksiyon)", "Dizi, metin veya sözlüğün eleman sayısını verir.", "n = uzunluk([10, 20])"),
            ("ekle", "ekle(dizi, eleman)", "Dizinin sonuna yeni bir eleman ekler.", "ekle(liste, \"yeni\")"),
            ("çıkar", "çıkar(dizi, sıra=-1)", "Belirtilen indeksteki (0-tabanlı; varsayılan -1: son) elemanı diziden çıkarır ve döner.", "son = çıkar(liste)"),
            ("sırala", "sırala(dizi, anahtar=boş, ters=yanlış)", "Türkçe harf sırasına uygun yeni sıralı dizi döner.", "s = sırala([\"üzüm\", \"elma\"])"),
            ("aralık", "aralık(başlangıç, bitiş, adım=1)", "Belirtilen aralıkta dizi üretir (iki uç dahil).", "d = aralık(1, 5)"),
            ("al", "al(sözlük, anahtar, varsayılan=boş)", "Sözlükten anahtarı okur; anahtar yoksa varsayılan değeri (boş) döner.", 'p = al(notlar, "Ali", 0)'),
            ("anahtarlar", "anahtarlar(sözlük)", "Sözlüğün tüm anahtarlarını liste olarak döner.", "a = anahtarlar(kovan)"),
            ("değerler", "değerler(sözlük)", "Sözlüğün tüm değerlerini liste olarak döner.", "d = değerler(kovan)")
        ],
        "Matematik": [
            ("rastgele", "rastgele(alt, üst)", "İki sınır arasında rastgele tam sayı üretir (dahil).", "zar = rastgele(1, 6)"),
            ("mutlak", "mutlak(sayı)", "Sayının mutlak değerini verir.", "fark = mutlak(-15)"),
            ("yuvarla", "yuvarla(sayı, basamak=0)", "Sayıyı belirtilen basamağa yuvarlar.", "y = yuvarla(3.1415, 2)"),
            ("karekök", "karekök(sayı)", "Sayının karekökünü hesaplar.", "k = karekök(16)"),
            ("PI", "PI", "Pi sayısı sabiti (3.141592653589793).", "cevre = 2 * PI * r")
        ],
        "Metin İşleme": [
            ("ek", "ek(kelime, ek_türü)", "Kelimeye Türkçe ses uyumuna göre doğru durumu ekler.", "e = ek(\"Ankara\", \"e\")"),
            ("böl", "böl(metin, ayraç=\" \")", "Metni belirtilen ayraçtan parçalara böler.", "p = böl(\"a,b,c\", \",\")"),
            ("birleştir", "birleştir(dizi, ayraç=\"\")", "Dizideki metinleri ayraçla birleştirir.", "m = birleştir([\"a\", \"b\"], \"-\")"),
            ("büyük_harf", "büyük_harf(metin)", "Türkçe kurallara uygun büyük harfe çevirir (i->İ, ı->I).", "b = büyük_harf(\"ışık\")"),
            ("küçük_harf", "küçük_harf(metin)", "Türkçe kurallara uygun küçük harfe çevirir (İ->i, I->ı).", "k = küçük_harf(\"İZMİR\")")
        ],
        "Arı Çizim Motoru": [
            ("ileri", "ileri(adım=50)", "Arıyı mevcut yönde belirtilen adım kadar yürütür.", "ileri(40)"),
            ("geri", "geri(adım=50)", "Arıyı geriye doğru yürütür.", "geri(20)"),
            ("sağa_dön", "sağa_dön(derece=60)", "Arıyı saat yönünde döndürür (varsayılan: 60° petek açısı).", "sağa_dön(60)"),
            ("sola_dön", "sola_dön(derece=60)", "Arıyı saat yönünün tersine döndürür.", "sola_dön(60)"),
            ("petek_çiz", "petek_çiz(kenar=40)", "Bulunulan noktada tam bir altıgen petek hücresi çizer.", "petek_çiz(30)"),
            ("renk", "renk(ad_veya_kod)", "Kalem rengini ayarlar (örn: 'altın', 'mavi', '#FFD700').", "renk(\"altın\")"),
            ("çizim_temizle", "çizim_temizle()", "Tuvali ve arı konumunu sıfırlar.", "çizim_temizle()")
        ],
        "Eşzamanlılık ve Kuyruk": [
            ("arı_başlat", "arı_başlat(görev, *argümanlar)", "Yeni bir işçi arı iş parçacığı başlatır.", "a = arı başlat nektar()"),
            ("petek_kuyruğu", "petek_kuyruğu()", "İş parçacıkları arasında güvenli mesaj kuyruğu döner.", "k = petek_kuyruğu()"),
            ("bekle", "bekle(saniye)", "Yürütmeyi belirtilen saniye kadar duraklatır.", "bekle(0.5)")
        ],
        "Doğrulama ve Dosya": [
            ("doğrula", "doğrula(koşul, mesaj=boş)", "Koşul yanlışsa DogrulamaHatasi fırlatır.", "doğrula(x > 0)"),
            ("dosya_oku", "dosya_oku(yol)", "Metin dosyasını UTF-8 olarak okur.", "veri = dosya_oku(\"not.txt\")"),
            ("dosya_yaz", "dosya_yaz(yol, icerik)", "Metin dosyasına UTF-8 olarak yazar.", "dosya_yaz(\"bal.txt\", \"10 kg\")"),
            ("json_çöz", "json_çöz(metin)", "JSON metnini Petek sözlük/dizisine çevirir.", "obj = json_çöz(txt)"),
            ("json_metin", "json_metin(değer, girinti=boş)", "Değeri JSON metnine dönüştürür.", "txt = json_metin(obj, 2)")
        ]
    }

    html_parcalari = []
    for kat_adi, fn_listesi in kategoriler.items():
        html_parcalari.append(f"<h3 style='margin-top: 18px; color: var(--primary);'>{html.escape(kat_adi)}</h3>")
        html_parcalari.append("<div style='display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; margin-top: 8px;'>")
        for ad, imza, aciklama, ornek in fn_listesi:
            html_parcalari.append(f"""
<div style='background: var(--card-bg); border: 1px solid var(--card-border); border-radius: 8px; padding: 10px;'>
  <div style='font-family: monospace; font-weight: bold; color: #38bdf8;'>{html.escape(imza)}</div>
  <div style='font-size: 13px; color: var(--text-muted); margin: 6px 0;'>{html.escape(aciklama)}</div>
  <code style='font-size: 12px; background: rgba(0,0,0,0.3); padding: 2px 6px; border-radius: 4px; display: inline-block;'>{html.escape(ornek)}</code>
</div>""")
        html_parcalari.append("</div>")

    return "".join(html_parcalari)


DOKUMANTASYON = {
    "sayma_modeli": {
        "id": "sayma_modeli",
        "baslik": "0-Tabanlı İndeksleme ve Dilimleme",
        "kategori": "Temel Anlambilim",
        "etiketler": ["indeks", "dilim", "0-tabanlı", "dizi", "liste", "metin", "matris", "sayma"],
        "icerik_html": """
<p>Petek'te liste ve metin elemanları <strong>0'dan başlayarak</strong> indekslenir: indeks, elemanın baştan uzaklığıdır. İlk eleman <code>dizi[0]</code>, son eleman <code>dizi[-1]</code> dir.</p>
<h4>Neden 0-Tabanlı İndeksleme?</h4>
<p>Python, C, JavaScript, Java ve Go gibi yaygın dillerin hepsi 0'dan sayar; Petek'te edindiğin alışkanlık bu dillere olduğu gibi taşınır. İndeksin "baştan uzaklık" olması ızgara ve matris koordinatlarını (<code>m[satır][sütun]</code>), dairesel (mod) aritmetiği ve bellekteki adres hesabını (adres = başlangıç + indeks × boyut) da sadeleştirir.</p>
<h4>Kurallar ve Hata Önleme:</h4>
<ul>
  <li><code>dizi[0]</code>: Koleksiyonun ilk elemanıdır.</li>
  <li><code>dizi[-1]</code>: Son elemandır (<code>-2</code> sondan bir önceki).</li>
  <li><code>dizi[uzunluk(dizi)]</code>: <strong>Sınır dışıdır!</strong> Son geçerli indeks <code>uzunluk(dizi) - 1</code> dir; hata iletisi geçerli aralığı (<code>0 ile N-1</code>) gösterir.</li>
  <li><code>dizi[1:4]</code>: Python'daki gibi <strong>yarı açık</strong> dilimleme yapar (bitiş hariç); 1, 2 ve 3 indeksli (2., 3. ve 4.) elemanları içeren yeni bir liste döner. <code>dizi[:k] + dizi[k:]</code> her zaman listenin tamamıdır; adım için <code>dizi[a:b:k]</code>, ters için <code>dizi[::-1]</code>.</li>
  <li>Aralıklar (<code>1 .. 5</code>) ise sayma içindir ve iki ucu dahildir; bir listenin bütün indeksleri <code>0 .. uzunluk(dizi) - 1</code> aralığıdır. Eski <code>dizi[1 .. 3]</code> dilim yazımı hata verir ve <code>dizi[1:4]</code> önerir.</li>
</ul>
""",
        "ornek_kod": """kovanlar = ["Altın Petek", "Gümüş Petek", "Yayla Kovanı", "Orman Kovanı"]

yazdır("İlk kovan:", kovanlar[0])
yazdır("Son kovan:", kovanlar[-1])
yazdır("1 ve 2 indeksliler:", kovanlar[1:3])
"""
    },
    "anahtar_kelimeler": {
        "id": "anahtar_kelimeler",
        "baslik": "Sert vs Yumuşak Anahtar Kelimeler ve ASCII İkizleri",
        "kategori": "Sözdizim ve Dilbilgisi",
        "etiketler": ["anahtar", "kelime", "sert", "yumuşak", "ascii", "ayrılmış", "sözcük"],
        "icerik_html": """
<p>Petek'in anahtar kelime sistemi iki kategoriye ayrılır:</p>
<h4>1. Sert (Her Zaman Ayrılmış) Anahtar Kelimeler:</h4>
<p>Değişken, parametre veya alan adı olarak kesinlikle kullanılamazlar:</p>
<div style='font-family: monospace; font-size: 13px; line-height: 1.6; background: rgba(0,0,0,0.2); padding: 8px; border-radius: 6px;'>
eğer, ise, değilse, yoksa, boşsa, iken, için, içinde, içinden, içindeki, ve, veya, değil, doğru, yanlış, boş, yok, işlev, döndür, kır, devam, dene, yakala, kalıp, değişken, sabit, kullan
</div>
<h4>2. Yumuşak (Bağlamsal) Anahtar Kelimeler:</h4>
<p>Yalnızca ilgili sözdizimsel yapının beklendiği konumda anahtar kelimedir; başka yerlerde değişken adı olarak kullanılabilir:</p>
<div style='font-family: monospace; font-size: 13px; line-height: 1.6; background: rgba(0,0,0,0.2); padding: 8px; border-radius: 6px;'>
görev, eylem, işlem, ver, üret, adım, kadar, kez, tekrarla, sürekli, olana, her, arası, arasında, yap, seç, durum, göre, değerine, kovan, hücre, arı, başlat, bu, kendisi, olarak, aksilik, olursa
</div>
<h4>ASCII İkizleri:</h4>
<p>Türkçe karakter içermeyen klavyelerde tam uyumluluk için her Türkçe anahtar kelimenin birebir ASCII karşılığı da geçerlidir (<code>eger</code>, <code>degilse</code>, <code>islev</code>, <code>dondur</code>, <code>dogru</code>, <code>degisken</code> vb.).</p>
""",
        "ornek_kod": """değişken kez = 5  # 'kez' yumuşak kelimedir, ad olarak geçerlidir
değişken adım = 2

kez kez tekrarla:
    yazdır("Adım:", adım)
"""
    },
    "metin_ve_ek": {
        "id": "metin_ve_ek",
        "baslik": "Metin Kuralları, Kaçışlar ve Türkçe Ek Motoru",
        "kategori": "Metin ve Dilbilim",
        "etiketler": ["metin", "ek", "enterpolasyon", "uyum", "kaçış", "büyük_harf", "küçük_harf"],
        "icerik_html": """
<p>Petek metinleri UTF-8 destekli olup çift tırnak (<code>\"...\"</code>) veya tek tırnak (<code>'...'</code>) ile yazılır.</p>
<h4>Temel Kurallar:</h4>
<ul>
  <li><strong>Metin + Sayı Yasağı:</strong> <code>\"Kovan \" + 10</code> gibi üstü kapalı tür dönüşümü çalışma zamanı hatası verir. Yerine <code>\"{kovan} adet\"</code> veya açıkça <code>metin(10)</code> kullanılmalıdır.</li>
  <li><strong>Kaçışlar:</strong> <code>\\n</code> (yeni satır), <code>\\t</code> (sekme), <code>\\\"</code>, <code>\\'</code>. Süslü parantez için <code>\\{</code>, <code>\\}</code> veya <code>{{</code>, <code>}}</code> kullanılır.</li>
</ul>
<h4>Otomatik Türkçe Ek Uyumu (<code>{ifade:ek}</code>):</h4>
<p>Petek yerleşik Türkçe ses kuralları motoru barındırır. İki nokta ile durum eki belirtildiğinde:</p>
<ul>
  <li><strong>Ayrılma:</strong> <code>{n:den}</code> -> <code>15'ten</code>, <code>İstanbul'dan</code></li>
  <li><strong>Bulunma:</strong> <code>{n:de}</code> -> <code>10'da</code>, <code>evde</code>, <code>sepette</code></li>
  <li><strong>Yönelme:</strong> <code>{n:e}</code> -> <code>Ankara'ya</code>, <code>okula</code>, <code>köye</code></li>
  <li><strong>Belirtme:</strong> <code>{n:i}</code> -> <code>Ahmet'i</code>, <code>kitabı</code>, <code>gölü</code></li>
  <li><strong>İlgi:</strong> <code>{n:in}</code> -> <code>Ali'nin</code>, <code>kovanın</code></li>
</ul>
""",
        "ornek_kod": """değişken sehir = "İzmir"
değişken saat = 14
değişken arı_kg = 5

yazdır("{sehir:e} saat {saat:de} {arı_kg:den} fazla kovan ulaştı.")
"""
    },
    "kapsam_ve_turler": {
        "id": "kapsam_ve_turler",
        "baslik": "Türler, Doğruluk Kuralları, Decimal Hassasiyeti ve Kapsam Uyarıları",
        "kategori": "Veri ve Kapsam",
        "etiketler": ["tür", "decimal", "kapsam", "doğruluk", "falsy", "sabit", "değişken", "sayı", "mantık"],
        "icerik_html": """
<p>Petek tür güvenliğini ve tahmin edilebilir davranışı ön planda tutar.</p>
<h4>Doğruluk (Falsy / Truthy) Kuralları:</h4>
<p>Yalnızca şu değerler <strong>yanlış (falsy)</strong> kabul edilir; diğer tüm değerler doğrudur:</p>
<ul>
  <li><code>yanlış</code> mantık değeri</li>
  <li><code>boş</code> (veya <code>yok</code>)</li>
  <li><code>0</code> ve <code>0.0</code> sayıları</li>
  <li>Boş metin: <code>\"\"</code></li>
  <li>Boş liste: <code>[]</code></li>
  <li>Boş sözlük: <code>{}</code></li>
</ul>
<h4>Finansal Decimal Hassasiyeti:</h4>
<p>Klasik dillerde <code>0.1 + 0.2 == 0.3</code> IEEE-754 kayan nokta hatası yüzünden <code>false</code> dönerken, Petek'te tam olarak <strong>doğru</strong> döner! Sayılar arka planda Decimal ile korunur.</p>
<h4>Kapsam İzolasyonu ve 'değişken' Bildirimi:</h4>
<p>Yerel bir değişken tanımlarken <code>değişken x = ...</code> yazılması önerilir. Dış kapsamdaki bir değişkene yerel bildirim olmadan doğrudan atama yapıldığında Petek kullanıcıyı uyaran akıllı kapsam kuralları uygular.</p>
""",
        "ornek_kod": """# Decimal hassasiyeti kanıtı:
yazdır("0.1 + 0.2 == 0.3 mü?", 0.1 + 0.2 == 0.3)

# Boş koleksiyon doğruluğu:
değişken sepet = []
eğer sepet ise:
    yazdır("Sepet dolu")
değilse:
    yazdır("Sepet boş, nektar toplanmalı!")
"""
    },
    "kalip_ve_arilar": {
        "id": "kalip_ve_arilar",
        "baslik": "Kalıp Yaşam Döngüsü, Bağlı Metotlar ve Eşzamanlı Arılar",
        "kategori": "Nesne ve Eşzamanlılık",
        "etiketler": ["kalıp", "hücre", "nesne", "kur", "bu", "arı", "eşzamanlı", "kuyruk", "iş parçacığı"],
        "icerik_html": """
<p>Petek nesne modeli ve eşzamanlı çalışma mimarisi kovan ve arı metaforuyla tasarlanmıştır.</p>
<h4>Kalıp Yaşam Döngüsü:</h4>
<p><code>kalıp Ad:</code> tanımlandığında, bir örnek oluşturulurken <code>kur(bu, ...)</code> yapıcı metodu çalıştırılır. Nesneye bağlı tüm metotlar ilk parametre olarak <code>bu</code> veya <code>kendisi</code> başvurusu alır.</p>
<h4>Eşzamanlı İşçi Arılar ve Kuyruk:</h4>
<p><code>arı başlat fonksiyon(argümanlar)</code> arka planda hafif bir iş parçacığı (worker bee) başlatır:</p>
<ul>
  <li><code>arı_nesnesi.bekle()</code>: Arının işini bitirmesini bekler ve dönüş değerini alır.</li>
  <li><code>petek_kuyruğu()</code>: İş parçacıkları arasında güvenli veri kuyruğu sağlar; <code>koy(veri)</code>, <code>al()</code>, <code>bos_mu()</code> metotlarına sahiptir.</li>
  <li><strong>GIL Notu:</strong> Giriş/çıkış ve bekleme ağırlıklı işlemlerde arılar paralel çalışarak performansı artırır.</li>
</ul>
""",
        "ornek_kod": """değişken kuyruk = petek_kuyruğu()

görev arı_calis(ad):
    bekle(0.1)
    kuyruk.koy("{ad} kovana döndü.")
    ver 100

a1 = arı başlat arı_calis("Maya")
puan = a1.bekle()
yazdır("Toplanan puan:", puan)
yazdır("Kuyruktan mesaj:", kuyruk.al())
"""
    },
    "moduller_ve_araclar": {
        "id": "moduller_ve_araclar",
        "baslik": "Kovan Modül Sistemi ve Geliştirici Araç Zinciri",
        "kategori": "Ekosistem ve Araçlar",
        "etiketler": ["kullan", "modül", "doğrula", "test", "lsp", "hızlı", "izle", "cli", "derle", "derleme"],
        "icerik_html": """
<p>Petek, kod tabanınızı modüllere bölmek ve programları test etmek için zengin araçlara sahiptir.</p>
<h4>Kovan Modül Sistemi (<code>kullan</code>):</h4>
<ul>
  <li><code>kullan "matematik"</code>: <code>matematik.bal</code> dosyasındaki tüm genel sembolleri içe aktarır.</li>
  <li><code>kullan "cizim" olarak cz</code>: Çizim kütüphanesini <code>cz</code> ad alanı takma adıyla güvenli bir şekilde projeye bağlar.</li>
</ul>
<h4>Birim Test ve 'doğrula()':</h4>
<p><code>doğrula(koşul, [mesaj])</code> işlevi test senaryolarını güvenceye alır.</p>
<h4>CLI Araç Zinciri:</h4>
<ul>
  <li><code>petek test [hedef]</code>: Sınav/test fonksiyonlarını çalıştırır, <code>.beklenen</code> dosyalarıyla karşılaştırır.</li>
  <li><code>petek --hızlı dosya.bal</code>: Python çeviricisi ile 10 kat hızlandırılmış yürütme.</li>
  <li><code>petek --izle dosya.bal</code>: Adım adım bellek ve kapsam izleme modu.</li>
  <li><code>petek derle dosya.bal</code>: Tür yazmadan yerel makine koduna derleme (arka planda C); çıktı yorumlayıcıyla aynıdır, desteklenmeyen yapı açıkça reddedilir. <code>-o ad</code> ikiliye ad verir; <code>--hızlı-gerçek</code> ondalıklı sayıları <code>double</code> ile hesaplar (çok hızlı, son basamaklar ayrılabilir).</li>
  <li><code>petek lsp</code>: Editörler için Language Server Protocol sunucusu.</li>
</ul>
""",
        "ornek_kod": """kullan "cizim" olarak cz

cz.çizim_temizle()
cz.renk("altın")
cz.petek_çiz(25)

doğrula(1 + 1 == 2, "Temel matematik doğru olmalı")
yazdır("Modül ve test başarılı!")
"""
    },
    "yerlesikler_sozlugu": {
        "id": "yerlesikler_sozlugu",
        "baslik": "Yerleşik İşlevler Tam Sözlüğü",
        "kategori": "Standart Kütüphane",
        "etiketler": ["yerleşik", "işlev", "fonksiyon", "sözlük", "kütüphane", "imza", "parametre"],
        "icerik_html": _yerlesikler_sozlugu_html_uret(),
        "ornek_kod": """# Yerleşik işlevlerin bir arada kullanımı:
değişken sayılar = [15, 3, 42, 8]
yazdır("Uzunluk:", uzunluk(sayılar))
yazdır("Sıralı:", sırala(sayılar))
yazdır("Rastgele:", rastgele(1, 100))
yazdır("Karekök 81:", karekök(81))
"""
    }
}


# -----------------------------------------------------------------------------
# 3. DOĞRULAMA MOTORU VE ÖZET LİSTELERİ
# -----------------------------------------------------------------------------

def dersler_ozeti():
    """İstemciye ve JSON uç noktalarına uygun dersler listesi döner."""
    return [
        {
            "id": d["id"],
            "baslik": d["baslik"],
            "kategori": d["kategori"],
            "sure_tahmini": d["sure_tahmini"],
            "seviye": d["seviye"],
            "ozet": d["ozet"],
            "aciklama_html": d["aciklama_html"],
            "gorev": d["gorev"],
            "ipucu": d["ipucu"],
            "baslangic_kodu": d["baslangic_kodu"],
            "cozum_kodu": d["cozum_kodu"],
            "dogrulama": d["dogrulama"],
            "ilgili_dok_anahtarlari": d["ilgili_dok_anahtarlari"]
        }
        for d in DERSLER
    ]


def dokumantasyon_listesi():
    """İstemciye ve arama motoruna uygun dokümantasyon bölümleri listesi döner."""
    return list(DOKUMANTASYON.values())


def ogretici_kodu_dogrula(ders_id, kod):
    """Verilen ders için kullanıcının kodunu Petek yorumlayıcısında çalıştırır ve doğrular."""
    secilen_ders = None
    for d in DERSLER:
        if d["id"] == ders_id:
            secilen_ders = d
            break

    if secilen_ders is None:
        return {
            "gecti": False,
            "mesaj": f"Geçersiz ders kimliği: '{ders_id}'.",
            "sonuc": None
        }

    # 1. Gerçek Petek motorunda çalıştır
    sonuc = petek_kodu_calistir(kod, izle=False)

    if not sonuc["basarili"]:
        return {
            "gecti": False,
            "mesaj": f"Kod çalıştırma hatası: {sonuc['hata']}",
            "sonuc": sonuc
        }

    # 2. Ders doğrulama kurallarını sına
    dogrulama = secilen_ders.get("dogrulama", {})

    # Çıktı satırları kontrolleri
    beklenen_satirlar = dogrulama.get("cikti_satirlari_icerir", [])
    cikti = sonuc.get("cikti", "")
    for beklenen in beklenen_satirlar:
        if beklenen not in cikti:
            return {
                "gecti": False,
                "mesaj": f"Çıktıda beklenen '{beklenen}' ifadesi bulunamadı.",
                "sonuc": sonuc
            }

    # Kod desenleri kontrolleri
    kod_desenleri = dogrulama.get("kod_desenleri", [])
    for desen in kod_desenleri:
        if not re.search(desen, kod):
            return {
                "gecti": False,
                "mesaj": "Yazdığın kod bu ders için beklenen sözdizim kalıbını içermiyor. Yönergeyi ve ipucunu kontrol et.",
                "sonuc": sonuc
            }

    # Çizim şekli kontrolleri
    cizim_en_az = dogrulama.get("cizim_sekil_en_az", 0)
    if cizim_en_az > 0:
        svg = sonuc.get("cizim_svg", "")
        cizgi_sayisi = len(re.findall(r"<line", svg))
        if cizgi_sayisi < cizim_en_az:
            return {
                "gecti": False,
                "mesaj": f"Bu görevde tuvale en az {cizim_en_az} çizgi çizilmelidir.",
                "sonuc": sonuc
            }

    return {
        "gecti": True,
        "mesaj": "Tebrikler! Görevi başarıyla tamamladın. 🐝🎉",
        "sonuc": sonuc
    }


# -----------------------------------------------------------------------------
# 4. TEK PARÇA GÖMÜLÜ HTML ŞABLONU VE ÜRETECİ (HARİCİ CDN YOK, ÇİFT MOTOR)
# -----------------------------------------------------------------------------

OGRETICI_HTML_SABLONU = """<!DOCTYPE html>
<html lang="tr" data-theme="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>🐝 Petek Programlama Dili - Etkileşimli Öğretici ve Kapsamlı Başvuru</title>
  <style>
    :root {
      --bg: #09090b;
      --card-bg: #18181b;
      --card-border: #27272a;
      --primary: #f59e0b;
      --primary-hover: #d97706;
      --text: #f4f4f5;
      --text-muted: #a1a1aa;
      --editor-bg: #121215;
      --console-bg: #0d0d10;
      --success: #10b981;
      --danger: #ef4444;
      --accent: #38bdf8;
      --drawer-bg: #202025;
    }

    [data-theme="light"] {
      --bg: #f8fafc;
      --card-bg: #ffffff;
      --card-border: #e2e8f0;
      --primary: #d97706;
      --primary-hover: #b45309;
      --text: #0f172a;
      --text-muted: #64748b;
      --editor-bg: #f1f5f9;
      --console-bg: #0f172a;
      --success: #059669;
      --danger: #dc2626;
      --accent: #0284c7;
      --drawer-bg: #f1f5f9;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background-color: var(--bg); color: var(--text); min-height: 100vh; display: flex; flex-direction: column; }

    header {
      background: var(--card-bg);
      border-bottom: 1px solid var(--card-border);
      padding: 10px 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      position: sticky;
      top: 0;
      z-index: 100;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }

    .brand-icon {
      font-size: 26px;
      background: rgba(245, 158, 11, 0.15);
      width: 42px;
      height: 42px;
      display: flex;
      align-items: center;
      justify-content: center;
      border-radius: 10px;
      border: 1px solid rgba(245, 158, 11, 0.3);
    }

    .brand h1 { font-size: 18px; font-weight: 700; color: var(--text); }
    .brand p { font-size: 11px; color: var(--text-muted); }

    .nav-tabs {
      display: flex;
      align-items: center;
      gap: 6px;
      background: rgba(0, 0, 0, 0.2);
      padding: 4px;
      border-radius: 8px;
      border: 1px solid var(--card-border);
    }

    .nav-tab {
      background: transparent;
      color: var(--text-muted);
      border: none;
      padding: 6px 14px;
      font-size: 13px;
      font-weight: 600;
      border-radius: 6px;
      cursor: pointer;
      transition: all 0.2s;
    }

    .nav-tab.active {
      background: var(--primary);
      color: #000;
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .status-badge {
      font-size: 11px;
      font-weight: 600;
      padding: 4px 8px;
      border-radius: 6px;
      border: 1px solid var(--card-border);
    }
    .status-live { background: rgba(16, 185, 129, 0.15); color: var(--success); border-color: rgba(16, 185, 129, 0.3); }
    .status-offline { background: rgba(245, 158, 11, 0.15); color: var(--primary); border-color: rgba(245, 158, 11, 0.3); }

    button {
      background: #27272a;
      color: var(--text);
      border: 1px solid #3f3f46;
      border-radius: 6px;
      padding: 6px 12px;
      font-size: 13px;
      cursor: pointer;
      transition: all 0.2s;
    }
    button:hover { border-color: var(--primary); }

    .btn-primary { background: var(--primary); color: #000; font-weight: 600; border: none; }
    .btn-primary:hover { background: var(--primary-hover); }

    .btn-success { background: var(--success); color: #fff; font-weight: 600; border: none; }
    .btn-success:hover { opacity: 0.9; }

    main {
      flex: 1;
      display: flex;
      overflow: hidden;
      height: calc(100vh - 65px);
    }

    /* GÖRÜNÜM 1: DERSLER */
    #view-dersler {
      display: flex;
      width: 100%;
      height: 100%;
    }

    .sidebar {
      width: 320px;
      min-width: 280px;
      max-width: 380px;
      background: var(--card-bg);
      border-right: 1px solid var(--card-border);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    .progress-box {
      padding: 12px;
      border-bottom: 1px solid var(--card-border);
      background: rgba(255, 255, 255, 0.02);
    }

    .progress-bar-bg {
      height: 8px;
      background: #27272a;
      border-radius: 4px;
      overflow: hidden;
      margin-top: 6px;
    }

    .progress-bar-fill {
      height: 100%;
      background: var(--success);
      width: 0%;
      transition: width 0.3s ease;
    }

    .filter-pills {
      display: flex;
      gap: 4px;
      padding: 8px 12px;
      overflow-x: auto;
      border-bottom: 1px solid var(--card-border);
    }

    .filter-pill {
      font-size: 11px;
      padding: 3px 8px;
      border-radius: 12px;
      background: #27272a;
      color: var(--text-muted);
      cursor: pointer;
      white-space: nowrap;
    }
    .filter-pill.active { background: var(--primary); color: #000; font-weight: 600; }

    .lesson-list {
      flex: 1;
      overflow-y: auto;
      padding: 6px;
    }

    .lesson-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      border-radius: 8px;
      margin-bottom: 4px;
      cursor: pointer;
      border: 1px solid transparent;
      transition: all 0.15s;
    }

    .lesson-item:hover {
      background: rgba(255, 255, 255, 0.04);
    }

    .lesson-item.active {
      background: rgba(245, 158, 11, 0.12);
      border-color: rgba(245, 158, 11, 0.3);
    }

    .lesson-item-title {
      font-size: 13px;
      font-weight: 600;
      color: var(--text);
    }

    .lesson-item-meta {
      font-size: 11px;
      color: var(--text-muted);
      margin-top: 2px;
    }

    .lesson-check {
      font-size: 16px;
      color: var(--success);
      margin-left: 8px;
    }

    .lesson-content {
      flex: 1;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }

    .lesson-top-pane {
      height: 45%;
      min-height: 200px;
      border-bottom: 1px solid var(--card-border);
      overflow-y: auto;
      padding: 18px 24px;
      background: var(--bg);
    }

    .task-box {
      margin-top: 14px;
      background: rgba(245, 158, 11, 0.08);
      border-left: 4px solid var(--primary);
      padding: 12px 16px;
      border-radius: 0 8px 8px 0;
    }

    .task-box h4 { font-size: 13px; color: var(--primary); margin-bottom: 4px; }
    .task-box p { font-size: 13px; color: var(--text); line-height: 1.5; }

    .doc-drawer-toggle {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin-top: 10px;
      font-size: 12px;
      color: var(--accent);
      cursor: pointer;
      text-decoration: underline;
    }

    .doc-drawer {
      display: none;
      margin-top: 10px;
      padding: 10px 14px;
      background: var(--drawer-bg);
      border: 1px solid var(--card-border);
      border-radius: 8px;
      font-size: 12px;
    }

    .lesson-bottom-pane {
      flex: 1;
      display: flex;
      overflow: hidden;
    }

    .editor-section {
      flex: 1.2;
      display: flex;
      flex-direction: column;
      border-right: 1px solid var(--card-border);
    }

    .editor-toolbar {
      padding: 8px 12px;
      background: var(--card-bg);
      border-bottom: 1px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }

    .editor-container {
      flex: 1;
      position: relative;
    }

    textarea.code-editor {
      width: 100%;
      height: 100%;
      background: var(--editor-bg);
      color: var(--text);
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 14px;
      line-height: 1.5;
      padding: 12px;
      border: none;
      outline: none;
      resize: none;
      tab-size: 4;
    }

    .results-section {
      flex: 1;
      display: flex;
      flex-direction: column;
      background: var(--console-bg);
      overflow: hidden;
    }

    .results-header {
      padding: 8px 12px;
      background: var(--card-bg);
      border-bottom: 1px solid var(--card-border);
      font-size: 12px;
      font-weight: 600;
      color: var(--text-muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .console-output {
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 13px;
      line-height: 1.5;
      white-space: pre-wrap;
      color: #38bdf8;
    }

    .canvas-preview {
      height: 180px;
      border-top: 1px solid var(--card-border);
      background: #18181b;
      display: none;
    }

    .validation-alert {
      padding: 10px 14px;
      font-size: 13px;
      font-weight: 600;
      display: none;
      border-top: 1px solid var(--card-border);
    }
    .validation-pass { background: rgba(16, 185, 129, 0.2); color: #6ee7b7; border-color: rgba(16, 185, 129, 0.4); }
    .validation-fail { background: rgba(239, 68, 68, 0.2); color: #fca5a5; border-color: rgba(239, 68, 68, 0.4); }

    /* GÖRÜNÜM 2: DOKÜMANTASYON */
    #view-dokumantasyon {
      display: none;
      width: 100%;
      height: 100%;
    }

    .doc-sidebar {
      width: 300px;
      min-width: 260px;
      background: var(--card-bg);
      border-right: 1px solid var(--card-border);
      display: flex;
      flex-direction: column;
    }

    .doc-search-box {
      padding: 12px;
      border-bottom: 1px solid var(--card-border);
    }

    .doc-search-box input {
      width: 100%;
      background: #27272a;
      border: 1px solid #3f3f46;
      border-radius: 6px;
      padding: 6px 10px;
      color: var(--text);
      font-size: 13px;
      outline: none;
    }

    .doc-menu {
      flex: 1;
      overflow-y: auto;
      padding: 8px;
    }

    .doc-menu-item {
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 13px;
      color: var(--text-muted);
      cursor: pointer;
      margin-bottom: 2px;
    }
    .doc-menu-item:hover { color: var(--text); background: rgba(255, 255, 255, 0.04); }
    .doc-menu-item.active { color: var(--primary); font-weight: 600; background: rgba(245, 158, 11, 0.1); }

    .doc-content-pane {
      flex: 1;
      overflow-y: auto;
      padding: 24px 32px;
      max-width: 900px;
      margin: 0 auto;
    }

    .doc-section-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 10px;
      padding: 20px;
      margin-bottom: 24px;
    }

    .doc-section-card h2 {
      color: var(--primary);
      font-size: 20px;
      margin-bottom: 12px;
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 8px;
    }

    .doc-section-card p, .doc-section-card li {
      font-size: 14px;
      line-height: 1.6;
      color: var(--text);
      margin-bottom: 10px;
    }

    .doc-example-box {
      margin-top: 16px;
      background: #121215;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      overflow: hidden;
    }

    .doc-example-header {
      background: rgba(255, 255, 255, 0.03);
      padding: 6px 12px;
      font-size: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--card-border);
    }

    .doc-example-code {
      padding: 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 13px;
      color: #f8fafc;
      white-space: pre-wrap;
    }

    @media (max-width: 850px) {
      main { flex-direction: column; }
      .sidebar, .doc-sidebar { width: 100%; max-width: 100%; height: 200px; }
      #view-dersler { flex-direction: column; }
      .lesson-bottom-pane { flex-direction: column; }
    }
  </style>
</head>
<body>

  <header>
    <div class="brand">
      <div class="brand-icon">🐝</div>
      <div>
        <h1>Petek Etkileşimli Öğretici</h1>
        <p>12 Adımlı Canlı Müfredat & Kapsamlı Başvuru Dokümantasyonu</p>
      </div>
    </div>

    <div class="nav-tabs">
      <button class="nav-tab active" id="tab-btn-dersler" onclick="modDegistir('dersler')">🎓 Etkileşimli Dersler</button>
      <button class="nav-tab" id="tab-btn-dokuman" onclick="modDegistir('dokuman')">📚 Ayrıntılı Dokümantasyon</button>
    </div>

    <div class="header-actions">
      <span id="durum-gostergesi" class="status-badge status-offline">🟡 Çevrimdışı Tarayıcı Motoru</span>
      <button onclick="temaDegistir()" title="Tema Değiştir (Açık/Koyu)">🌞/🌙</button>
      <button onclick="oyunAlaninaGit()" title="Canlı Oyun Alanına Git">🍯 Oyun Alanı</button>
    </div>
  </header>

  <main>
    <!-- GÖRÜNÜM 1: ETKİLEŞİMLİ DERSLER -->
    <div id="view-dersler">
      <!-- Sol Ders Listesi Menüsü -->
      <div class="sidebar">
        <div class="progress-box">
          <div style="display: flex; justify-content: space-between; font-size: 12px; font-weight: 600;">
            <span>Müfredat İlerlemesi</span>
            <span id="progress-text">%0 (0 / 12)</span>
          </div>
          <div class="progress-bar-bg">
            <div class="progress-bar-fill" id="progress-bar"></div>
          </div>
        </div>

        <div class="filter-pills" id="kategori-filtreleri">
          <div class="filter-pill active" onclick="filtreUygula('Tümü')">Tümü</div>
          <div class="filter-pill" onclick="filtreUygula('Temel Kavramlar')">Temel</div>
          <div class="filter-pill" onclick="filtreUygula('Kontrol Akışı')">Döngü & Koşul</div>
          <div class="filter-pill" onclick="filtreUygula('Veri Yapıları')">Veri</div>
          <div class="filter-pill" onclick="filtreUygula('İleri Konular')">İleri</div>
        </div>

        <div class="lesson-list" id="dersler-listesi">
          <!-- Dinamik olarak doldurulur -->
        </div>
      </div>

      <!-- Orta / Sağ Ders İçeriği ve Editör -->
      <div class="lesson-content">
        <!-- Üst Bilgi ve Yönerge Paneli -->
        <div class="lesson-top-pane" id="ders-yönerge-paneli">
          <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
            <div>
              <span id="ders-kategori-rozet" style="font-size: 11px; padding: 2px 8px; border-radius: 4px; background: rgba(245, 158, 11, 0.15); color: var(--primary); font-weight: 600;">Temel</span>
              <h2 id="ders-baslik" style="font-size: 20px; font-weight: 700; margin: 4px 0;">1. Merhaba Petek ve Yorumlar</h2>
              <div id="ders-meta" style="font-size: 12px; color: var(--text-muted);">Süre: 3 dk | Seviye: Başlangıç</div>
            </div>
            <button id="btn-tamamlandi-isaret" onclick="aktifDersiTamamlaManüel()" style="font-size: 12px;">✓ Tamamlandı İşaretle</button>
          </div>

          <div id="ders-aciklama-html" style="margin-top: 12px; font-size: 14px; line-height: 1.6;">
            <!-- Ders HTML açıklaması -->
          </div>

          <div class="task-box">
            <h4>🎯 GÖREV:</h4>
            <p id="ders-gorev-metni">-</p>
          </div>

          <div class="doc-drawer-toggle" onclick="dokumanCekmecesiniAc()">
            📖 Bu Dersin Ayrıntılı Dokümantasyonunu Aç ▼
          </div>
          <div class="doc-drawer" id="dokuman-cekmecesi">
            <!-- İlgili dokümantasyon özetleri ve bağlantıları -->
          </div>

          <div id="ders-ipucu-kutusu" style="display: none; margin-top: 10px; background: rgba(56, 189, 248, 0.1); border-left: 4px solid var(--accent); padding: 8px 12px; border-radius: 0 6px 6px 0; font-size: 13px;">
            💡 <strong>İpucu:</strong> <span id="ders-ipucu-metni">-</span>
          </div>
        </div>

        <!-- Alt Editör ve Sonuç Paneli -->
        <div class="lesson-bottom-pane">
          <!-- Editör -->
          <div class="editor-section">
            <div class="editor-toolbar">
              <div style="display: flex; gap: 6px;">
                <button class="btn-primary" onclick="koduCalistir()">▶ Çalıştır (Ctrl+Enter)</button>
                <button class="btn-success" onclick="goreviDogrula()">✓ Görevi Doğrula</button>
              </div>
              <div style="display: flex; gap: 6px;">
                <button onclick="ipucuGoster()">💡 İpucu</button>
                <button onclick="cozumuYukle()">🔧 Çözümü Yükle</button>
                <button onclick="koduSifirla()">↺ Sıfırla</button>
              </div>
            </div>
            <div class="editor-container">
              <textarea class="code-editor" id="kod-alani" spellcheck="false" placeholder="Petek kodunu buraya yaz..."></textarea>
            </div>
          </div>

          <!-- Canlı Çıktı ve Görsel Çizim -->
          <div class="results-section">
            <div class="results-header">
              <span>CANLI ÇIKTI KONSOLU</span>
              <span id="calisma-durumu" style="color: var(--text-muted);">Hazır</span>
            </div>
            <div class="console-output" id="konsol-cikti">Petek motoru hazır. Kodu çalıştırmak için ▶ Çalıştır düğmesine bas.</div>

            <!-- Arı Çizim SVG Önizleme Tuvali (Eğer çizim varsa) -->
            <div class="canvas-preview" id="tuval-onizleme"></div>

            <!-- Doğrulama Rozet Kutusu -->
            <div class="validation-alert" id="dogrulama-bildirimi"></div>
          </div>
        </div>
      </div>
    </div>

    <!-- GÖRÜNÜM 2: AYRINTILI BAŞVURU DOKÜMANTASYONU -->
    <div id="view-dokumantasyon">
      <div class="doc-sidebar">
        <div class="doc-search-box">
          <input type="text" id="doc-search-input" placeholder="🔍 Konularda veya işlevlerde ara..." oninput="dokumanAramaYap(this.value)">
        </div>
        <div class="doc-menu" id="doc-menu-listesi">
          <!-- Dinamik doküman menüsü -->
        </div>
      </div>

      <div class="doc-content-pane" id="doc-icerik-alani">
        <!-- Seçilen dokümantasyon kartları -->
      </div>
    </div>
  </main>

  <script>
__PETEK_MOTOR_JS__
  </script>
  <script>
    // GÖMÜLÜ DERSLER VE DOKÜMANTASYON VERİSİ
    const DERSLER_VERISI = __DERSLER_JSON__;
    const DOKUMAN_VERISI = __DOKUMAN_JSON__;

    let aktifDersId = "ders_01";
    let tamamlananDersler = new Set(JSON.parse(localStorage.getItem('petek_tamamlanan_dersler') || '[]'));
    let aktifFiltre = "Tümü";
    let sunucuAktif = false;

    // -------------------------------------------------------------
    // ÇEVRİMDIŞI GÜVENLİ PETEK MOTORU (ogretici_motor.js)
    // -------------------------------------------------------------
    function yerelPetekCalistir(kaynakKod) {
      return window.PetekMotoru.calistir(kaynakKod);
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }

    // -------------------------------------------------------------
    // KULLANICI ARAYÜZÜ VE ETKİLEŞİM YÖNETİMİ
    // -------------------------------------------------------------

    function modDegistir(mod) {
      const vDersler = document.getElementById('view-dersler');
      const vDokuman = document.getElementById('view-dokumantasyon');
      const btnDersler = document.getElementById('tab-btn-dersler');
      const btnDokuman = document.getElementById('tab-btn-dokuman');

      if (mod === 'dersler') {
        vDersler.style.display = 'flex';
        vDokuman.style.display = 'none';
        btnDersler.classList.add('active');
        btnDokuman.classList.remove('active');
      } else {
        vDersler.style.display = 'none';
        vDokuman.style.display = 'flex';
        btnDersler.classList.remove('active');
        btnDokuman.classList.add('active');
        dokumanMenuDoldur();
      }
    }

    function dersleriListele() {
      const container = document.getElementById('dersler-listesi');
      container.innerHTML = '';

      DERSLER_VERISI.forEach((d) => {
        if (aktifFiltre !== "Tümü" && d.kategori !== aktifFiltre) return;

        const isTamam = tamamlananDersler.has(d.id);
        const isActive = d.id === aktifDersId;

        const item = document.createElement('div');
        item.className = `lesson-item ${isActive ? 'active' : ''}`;
        item.onclick = () => dersSec(d.id);

        item.innerHTML = `
          <div>
            <div class="lesson-item-title">${escapeHtml(d.baslik)}</div>
            <div class="lesson-item-meta">${escapeHtml(d.kategori)} • ${escapeHtml(d.sure_tahmini)}</div>
          </div>
          ${isTamam ? '<span class="lesson-check">✓</span>' : ''}
        `;
        container.appendChild(item);
      });

      ilerlemeGuncelle();
    }

    function dersSec(dersId) {
      aktifDersId = dersId;
      const d = DERSLER_VERISI.find(x => x.id === dersId);
      if (!d) return;

      document.getElementById('ders-kategori-rozet').innerText = d.kategori;
      document.getElementById('ders-baslik').innerText = d.baslik;
      document.getElementById('ders-meta').innerText = `Süre: ${d.sure_tahmini} | Seviye: ${d.seviye}`;
      document.getElementById('ders-aciklama-html').innerHTML = d.aciklama_html;
      document.getElementById('ders-gorev-metni').innerHTML = d.gorev;
      document.getElementById('ders-ipucu-metni').innerText = d.ipucu;

      document.getElementById('kod-alani').value = d.baslangic_kodu;

      // İlgili doküman çekmecesi
      const drawer = document.getElementById('dokuman-cekmecesi');
      drawer.style.display = 'none';
      let drawerHtml = '<div style="font-weight:600; margin-bottom:6px;">İlgili Başvuru Konuları:</div>';
      d.ilgili_dok_anahtarlari.forEach(key => {
        if (DOKUMAN_VERISI[key]) {
          drawerHtml += `<div style="margin-top:4px;"><a href="javascript:void(0)" onclick="dokumanaGit('${key}')" style="color:var(--accent); text-decoration:none;">🔗 ${escapeHtml(DOKUMAN_VERISI[key].baslik)}</a></div>`;
        }
      });
      drawer.innerHTML = drawerHtml;

      // Bildirim ve tuvali temizle
      document.getElementById('dogrulama-bildirimi').style.display = 'none';
      document.getElementById('tuval-onizleme').style.display = 'none';
      document.getElementById('konsol-cikti').innerText = "Hazır. '▶ Çalıştır' veya '✓ Görevi Doğrula' ile test et.";

      dersleriListele();
    }

    function dokumanCekmecesiniAc() {
      const drawer = document.getElementById('dokuman-cekmecesi');
      drawer.style.display = drawer.style.display === 'block' ? 'none' : 'block';
    }

    function dokumanaGit(dokId) {
      modDegistir('dokuman');
      dokumanGoster(dokId);
      const target = document.getElementById(`dok-kart-${dokId}`);
      if (target) target.scrollIntoView({ behavior: 'smooth' });
    }

    function filtreUygula(kat) {
      aktifFiltre = kat;
      document.querySelectorAll('.filter-pill').forEach(el => {
        el.classList.toggle('active', el.innerText === kat);
      });
      dersleriListele();
    }

    function ilerlemeGuncelle() {
      const count = tamamlananDersler.size;
      const total = DERSLER_VERISI.length;
      const pct = Math.round((count / total) * 100);
      document.getElementById('progress-text').innerText = `%${pct} (${count} / ${total})`;
      document.getElementById('progress-bar').style.width = `${pct}%`;
    }

    function aktifDersiTamamlaManüel() {
      if (tamamlananDersler.has(aktifDersId)) {
        tamamlananDersler.delete(aktifDersId);
      } else {
        tamamlananDersler.add(aktifDersId);
      }
      localStorage.setItem('petek_tamamlanan_dersler', JSON.stringify([...tamamlananDersler]));
      dersleriListele();
    }

    function ipucuGoster() {
      const box = document.getElementById('ders-ipucu-kutusu');
      box.style.display = box.style.display === 'none' ? 'block' : 'none';
    }

    function cozumuYukle() {
      const d = DERSLER_VERISI.find(x => x.id === aktifDersId);
      if (d) document.getElementById('kod-alani').value = d.cozum_kodu;
    }

    function koduSifirla() {
      const d = DERSLER_VERISI.find(x => x.id === aktifDersId);
      if (d) document.getElementById('kod-alani').value = d.baslangic_kodu;
    }

    // -------------------------------------------------------------
    // KOD ÇALIŞTIRMA VE DOĞRULAMA (SUNUCU VEYA ÇEVRİMDIŞI)
    // -------------------------------------------------------------
    async function koduCalistir() {
      const kod = document.getElementById('kod-alani').value;
      const konsol = document.getElementById('konsol-cikti');
      const tuval = document.getElementById('tuval-onizleme');
      const durum = document.getElementById('calisma-durumu');

      durum.innerText = "Çalıştırılıyor...";
      konsol.innerText = "Yürütülüyor...";

      let res = null;
      if (sunucuAktif && window.location.protocol !== 'file:') {
        try {
          const resp = await fetch('/calistir', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ kod: kod, izle: false })
          });
          res = await resp.json();
        } catch (e) {
          res = null; // Çevrimdışı motora düş
        }
      }

      if (!res) {
        res = yerelPetekCalistir(kod);
      }

      durum.innerText = res.destek === false ? "Desteklenmiyor (Çevrimdışı)" : (res.basarili ? "Tamamlandı" : "Hata");

      if (res.basarili) {
        konsol.innerText = res.cikti || "(Program başarıyla çalıştı, çıktı yok)";
        konsol.style.color = "#38bdf8";
      } else {
        konsol.innerText = res.cikti ? (res.hata + "\\n" + res.cikti) : res.hata;
        konsol.style.color = "#fca5a5";
      }

      if (res.cizim_svg) {
        tuval.style.display = 'block';
        tuval.innerHTML = res.cizim_svg;
      } else {
        tuval.style.display = 'none';
        tuval.innerHTML = '';
      }
    }

    async function goreviDogrula() {
      const kod = document.getElementById('kod-alani').value;
      const bildirim = document.getElementById('dogrulama-bildirimi');
      bildirim.style.display = 'none';

      let vRes = null;
      if (sunucuAktif && window.location.protocol !== 'file:') {
        try {
          const resp = await fetch('/ogretici/dogrula', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ders_id: aktifDersId, kod: kod })
          });
          vRes = await resp.json();
        } catch (e) {
          vRes = null;
        }
      }

      if (!vRes) {
        // Çevrimdışı İstemci Doğrulama Mantığı
        const runRes = yerelPetekCalistir(kod);
        const ders = DERSLER_VERISI.find(x => x.id === aktifDersId);
        let gecti = runRes.basarili;
        let mesaj = "Tebrikler! Görevi başarıyla tamamladın. 🐝🎉";

        if (!runRes.basarili) {
          gecti = false;
          mesaj = runRes.hata;
        } else if (ders && ders.dogrulama) {
          for (let bek of (ders.dogrulama.cikti_satirlari_icerir || [])) {
            if (!runRes.cikti.includes(bek)) {
              gecti = false;
              mesaj = `Çıktıda beklenen '${bek}' bulunamadı.`;
              break;
            }
          }
          if (gecti && ders.dogrulama.kod_desenleri) {
            for (let pat of ders.dogrulama.kod_desenleri) {
              if (!new RegExp(pat).test(kod)) {
                gecti = false;
                mesaj = "Kod beklenen sözdizim desenini içermiyor.";
                break;
              }
            }
          }
          if (gecti && (ders.dogrulama.cizim_sekil_en_az || 0) > 0) {
            const cizgiSayisi = (runRes.cizim_svg.match(/<line/g) || []).length;
            if (cizgiSayisi < ders.dogrulama.cizim_sekil_en_az) {
              gecti = false;
              mesaj = `Bu görevde tuvale en az ${ders.dogrulama.cizim_sekil_en_az} çizgi çizilmelidir.`;
            }
          }
        }
        vRes = { gecti: gecti, mesaj: mesaj, sonuc: runRes };
      }

      bildirim.style.display = 'block';
      if (vRes.gecti) {
        bildirim.className = 'validation-alert validation-pass';
        bildirim.innerHTML = `✓ ${escapeHtml(vRes.mesaj)}`;
        tamamlananDersler.add(aktifDersId);
        localStorage.setItem('petek_tamamlanan_dersler', JSON.stringify([...tamamlananDersler]));
        dersleriListele();
      } else {
        bildirim.className = 'validation-alert validation-fail';
        bildirim.innerHTML = `✗ ${escapeHtml(vRes.mesaj)}`;
      }

      // Tuval ve konsolu da güncelle
      if (vRes.sonuc) {
        const konsol = document.getElementById('konsol-cikti');
        konsol.innerText = vRes.sonuc.cikti || vRes.sonuc.hata || '';
        if (vRes.sonuc.cizim_svg) {
          const tuval = document.getElementById('tuval-onizleme');
          tuval.style.display = 'block';
          tuval.innerHTML = vRes.sonuc.cizim_svg;
        }
      }
    }

    // -------------------------------------------------------------
    // DOKÜMANTASYON ARAYÜZÜ YÖNETİMİ
    // -------------------------------------------------------------
    function dokumanMenuDoldur() {
      const menu = document.getElementById('doc-menu-listesi');
      menu.innerHTML = '';

      Object.values(DOKUMAN_VERISI).forEach(doc => {
        const item = document.createElement('div');
        item.className = 'doc-menu-item';
        item.innerText = doc.baslik;
        item.onclick = () => dokumanGoster(doc.id);
        menu.appendChild(item);
      });

      dokumanGoster(Object.keys(DOKUMAN_VERISI)[0]);
    }

    function dokumanGoster(docId) {
      const pane = document.getElementById('doc-icerik-alani');
      pane.innerHTML = '';

      const doc = DOKUMAN_VERISI[docId];
      if (!doc) return;

      document.querySelectorAll('.doc-menu-item').forEach(el => {
        el.classList.toggle('active', el.innerText === doc.baslik);
      });

      const card = document.createElement('div');
      card.className = 'doc-section-card';
      card.id = `dok-kart-${doc.id}`;
      card.innerHTML = `
        <h2>${escapeHtml(doc.baslik)}</h2>
        <div>${doc.icerik_html}</div>
        <div class="doc-example-box">
          <div class="doc-example-header">
            <span>Örnek Petek Kaynak Kodu:</span>
            <button class="btn-primary" onclick="koduEditoreAktar('${escapeAttr(doc.ornek_kod)}')">📝 Editörde Dene</button>
          </div>
          <div class="doc-example-code">${escapeHtml(doc.ornek_kod)}</div>
        </div>
      `;
      pane.appendChild(card);
    }

    function dokumanAramaYap(terim) {
      let q = terim.toLowerCase().trim();
      const pane = document.getElementById('doc-icerik-alani');
      pane.innerHTML = '';

      if (!q) {
        dokumanMenuDoldur();
        return;
      }

      Object.values(DOKUMAN_VERISI).forEach(doc => {
        let eslesti = doc.baslik.toLowerCase().includes(q) ||
                      doc.etiketler.some(t => t.toLowerCase().includes(q)) ||
                      doc.icerik_html.toLowerCase().includes(q);
        if (eslesti) {
          const card = document.createElement('div');
          card.className = 'doc-section-card';
          card.innerHTML = `
            <h2>${escapeHtml(doc.baslik)}</h2>
            <div>${doc.icerik_html}</div>
            <div class="doc-example-box">
              <div class="doc-example-header">
                <span>Örnek Kod:</span>
                <button class="btn-primary" onclick="koduEditoreAktar('${escapeAttr(doc.ornek_kod)}')">📝 Editörde Dene</button>
              </div>
              <div class="doc-example-code">${escapeHtml(doc.ornek_kod)}</div>
            </div>
          `;
          pane.appendChild(card);
        }
      });
    }

    function escapeAttr(s) {
      return encodeURIComponent(s);
    }

    function koduEditoreAktar(kodEncoded) {
      const kod = decodeURIComponent(kodEncoded);
      modDegistir('dersler');
      document.getElementById('kod-alani').value = kod;
      document.getElementById('kod-alani').scrollIntoView({ behavior: 'smooth' });
    }

    function temaDegistir() {
      const cur = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('petek_tema', next);
    }

    function oyunAlaninaGit() {
      // Petek sunucusu yoksa (file:// ya da statik barındırma) oyun alanı dosyası göreli adresle açılır
      if (sunucuAktif) {
        window.location.href = '/';
      } else {
        window.location.href = window.location.pathname.includes('/docs/') ? '../petek_oyun_alani.html' : 'petek_oyun_alani.html';
      }
    }

    // Sunucu bağlantı testi
    async function sunucuDurumunuDenetle() {
      const badge = document.getElementById('durum-gostergesi');
      if (window.location.protocol === 'file:') {
        badge.className = 'status-badge status-offline';
        badge.innerText = '🟡 Çevrimdışı Tarayıcı Motoru — Tam motor: python3 ana.py ogretici';
        sunucuAktif = false;
        return;
      }

      try {
        const resp = await fetch('/ogretici/veri', { method: 'GET' });
        if (resp.ok) {
          badge.className = 'status-badge status-live';
          badge.innerText = '🟢 Canlı Petek Sunucusu';
          sunucuAktif = true;
        } else {
          throw new Error();
        }
      } catch (e) {
        badge.className = 'status-badge status-offline';
        badge.innerText = '🟡 Çevrimdışı Tarayıcı Motoru — Tam motor: python3 ana.py ogretici';
        sunucuAktif = false;
      }
    }

    // Tuş Kısayolları (Tab = 4 Boşluk, Ctrl+Enter = Çalıştır)
    document.getElementById('kod-alani').addEventListener('keydown', function(e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        koduCalistir();
      }
      if (e.key === 'Tab') {
        e.preventDefault();
        const start = this.selectionStart;
        const end = this.selectionEnd;
        this.value = this.value.substring(0, start) + "    " + this.value.substring(end);
        this.selectionStart = this.selectionEnd = start + 4;
      }
    });

    // Başlangıç Yüklemesi
    window.onload = function() {
      const kayitliTema = localStorage.getItem('petek_tema');
      if (kayitliTema) document.documentElement.setAttribute('data-theme', kayitliTema);

      dersSec('ders_01');
      sunucuDurumunuDenetle();
    };
  </script>
</body>
</html>
"""


def _motor_varsayilani(deger):
    from decimal import Decimal
    from petek.yerlesik import _VARSAYILAN_YOK
    if deger is _VARSAYILAN_YOK:
        return {"yok": True}
    if deger is None or isinstance(deger, (bool, str)):
        return deger
    if isinstance(deger, int):
        return {"tam": str(deger)}
    if isinstance(deger, Decimal):
        return {"ondalik": str(deger)}
    raise TypeError(f"Motor verisine çevrilemeyen varsayılan değer: {deger!r}")


def _motor_imzasi(fn):
    import inspect
    try:
        imza = inspect.signature(fn)
    except (TypeError, ValueError):
        return None
    poz = [[p.name, p.default is not inspect.Parameter.empty] for p in imza.parameters.values()
           if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
    return {"p": poz, "v": any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in imza.parameters.values())}


def _motor_verisi():
    """Çevrimdışı motorun (ogretici_motor.js) kullandığı tabloları başvuru uygulamasından üretir.

    Böylece anahtar kelimeler, yerleşik işlev adları/parametreleri ve AST alan sıraları
    Python tarafıyla kendiliğinden eşit kalır."""
    from decimal import Decimal
    from petek import belirtec, ayristirici, hata as hata_modulu, calisma, cizim, web
    from petek.yerlesik import (_YERLESIK_BASLANGIC, YERLESIK_PARAMETRELERI,
                                EGITIMDE_YASAK_SISTEM_DONUSUMLERI, SISTEM_SAR_DOY_ISLEVLERI)
    from petek.yorumlayici import Yorumlayici

    def islev_kodu(fn, ad):
        if getattr(fn, "__name__", "") == "kapali":
            return {"t": "kapali"}
        bilgi = getattr(fn, "_petek_bilgi", None)
        return {
            "t": "islev",
            "k": fn.__name__,
            "b": [bilgi[0], [[p, _motor_varsayilani(v)] for p, v in bilgi[1]]] if bilgi else None,
            "i": _motor_imzasi(fn),
        }

    y = Yorumlayici(dosya_adi="<oyun_alanı>", guvenli_mod=True, zaman_siniri=web.WEB_ZAMAN_SINIRI)
    adlara_gore = {}
    yerlesikler = []
    for ad, deger in y._ana_ortam.degerler.items():
        if isinstance(deger, Decimal):
            yerlesikler.append([ad, {"t": "ondalik", "v": str(deger), "o": False}])
            continue
        if not callable(deger):
            raise TypeError(f"Beklenmeyen yerleşik değer: {ad}")
        kod = islev_kodu(deger, ad)
        if kod["t"] == "islev":
            onceki = adlara_gore.setdefault(kod["k"], deger)
            if onceki is not deger:
                raise ValueError(f"Aynı adlı iki farklı yerleşik işlev: {kod['k']}")
        kod["o"] = ad in _YERLESIK_BASLANGIC and deger is _YERLESIK_BASLANGIC[ad]
        yerlesikler.append([ad, kod])

    modul, _ = calisma.modul_yukle("cizim", None, guvenli_mod=True, bitis_zamani=y._bitis_zamani)
    cizim_modulu = [[ad, islev_kodu(fn, ad)] for ad, fn in modul.items()]

    return {
        "anahtar_kelimeler": {k: v.name for k, v in belirtec.ANAHTAR_KELIMELER.items()},
        "sert_kelimeler": sorted(belirtec.SERT_KELIMELER),
        "yumusak_kelimeler": sorted(belirtec.YUMUSAK_KELIMELER),
        "ulestirme": dict(belirtec.ULESTIRME_SOZLUGU),
        "ingilizce_anahtar": dict(ayristirici.INGILIZCE_ANAHTAR_KELIMELER),
        "ingilizce_sozluk": dict(hata_modulu.INGILIZCE_SOZLUK),
        "cekim_ekleri": list(hata_modulu._TURKCE_CEKIM_EKLERI),
        "yasak_sistem_donusumleri": sorted(EGITIMDE_YASAK_SISTEM_DONUSUMLERI),
        "sistem_sar_doy": sorted(SISTEM_SAR_DOY_ISLEVLERI),
        "dugum_alanlari": {
            ad: list(calisma._dugum_alanlari(sinif))
            for ad, sinif in vars(ayristirici).items()
            if isinstance(sinif, type) and issubclass(sinif, ayristirici.Dugum)
        },
        "yerlesikler": yerlesikler,
        "yerlesik_parametreleri": {
            ad: [[p, _motor_varsayilani(v)] for p, v in liste] for ad, liste in YERLESIK_PARAMETRELERI.items()
        },
        "cati_yerinde": dict(calisma.CATI_YERINDE_HARITASI),
        "cizim_modulu": cizim_modulu,
        "renkler": dict(cizim.AriCizim.RENKLER),
    }


def motor_js_uret():
    """Çevrimdışı güvenli motoru (ogretici_motor.js) Python'dan üretilen tablolarla birlikte döndürür."""
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ogretici_motor.js")
    with open(yol, "r", encoding="utf-8") as f:
        kaynak = f.read()
    veri = json.dumps(_motor_verisi(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    yer_tutucu = "/*__PETEK_MOTOR_VERISI__*/null"
    if kaynak.count(yer_tutucu) != 1:
        raise ValueError("ogretici_motor.js içinde veri yer tutucusu bulunamadı.")
    sonuc = kaynak.replace(yer_tutucu, veri)
    return re.sub(r"</(?=script)", r"<\\/", sonuc, flags=re.IGNORECASE)


def ogretici_html_uret():
    """Tüm dersler, dokümantasyon JSON verileri ve çevrimdışı güvenli motoru gömerek tek dosya HTML üretir."""
    html = OGRETICI_HTML_SABLONU
    dersler_json = json.dumps(dersler_ozeti(), ensure_ascii=False).replace("</", "<\\/")
    dokuman_json = json.dumps(DOKUMANTASYON, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("__PETEK_MOTOR_JS__", motor_js_uret())
    html = html.replace("__DERSLER_JSON__", dersler_json)
    html = html.replace("__DOKUMAN_JSON__", dokuman_json)
    return html


def statik_ogretici_olustur(hedef_yol="docs/ogretici.html"):
    """Dışa aktarılabilir bağımsız tek parça HTML öğretici dosyası üretir ve kaydeder."""
    hedef_yol = os.path.abspath(hedef_yol)
    os.makedirs(os.path.dirname(hedef_yol), exist_ok=True)
    html_icerik = ogretici_html_uret()
    with open(hedef_yol, "w", encoding="utf-8") as f:
        f.write(html_icerik)
    return hedef_yol
