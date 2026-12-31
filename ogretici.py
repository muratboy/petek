"""
Petek Programlama Dili - Etkileşimli Öğretici ve Rehber
Modül: ogretici.py

Bu modül:
1. 12 adımlı etkileşimli Petek müfredatını (DERSLER),
2. docs/ altındaki sınanmış belgelerden (Dil Rehberi, Yerleşik İşlevler, Komut Satırı) üretilen
   Rehber konularını (DOKUMANTASYON),
3. Gerçek Petek motoru üzerinden görev doğrulama sistemini (ogretici_kodu_dogrula),
4. Hem canlı sunucu hem de çevrimdışı (file://) çalışan çift motorlu tek dosya HTML üretecini
   (ogretici_html_uret, statik_ogretici_olustur) içerir.
"""

import sys
import os
import re
import json
import html
import posixpath
import unicodedata
from urllib.parse import unquote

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

from petek.web import petek_kodu_calistir, sayfa_secici_html, SAYFA_SECICI_CSS
from petek.defter import md_html
from petek.belirtec import (
    _TEMEL_ANAHTAR_KELIMELER, _TEMEL_SERT_KELIMELER, _TEMEL_YUMUSAK_KELIMELER,
    ascii_katla
)
from petek.yerlesik import varsayilan_ortami_olustur, YERLESIK_PARAMETRELERI


# -----------------------------------------------------------------------------
# 1. ETKİLEŞİMLİ DERSLER MÜFREDATI (12 DERS)
# -----------------------------------------------------------------------------

# Ders doğrulamasındaki kod desenleri tarayıcıda bayraksız 'new RegExp' ile de sınanır: orada \w ve \b yalnız ASCII
# harfleri tanır, bu yüzden Türkçe harfli adlar için \S kullanılır. Eş anlamlı yazımların hepsi kabul edilir.
_YAZ_DESENI = r"(?:yazdır|yazdir|yaz)"
_ISLEV_DESENI = r"(?:işlev|islev|görev|gorev|eylem|işlem|islem|fonksiyon)"

DERSLER = [
    {
        "id": "ders_01",
        "baslik": "1. Merhaba Petek ve Yorumlar",
        "kategori": "Temel Kavramlar",
        "sure_tahmini": "3 dk",
        "seviye": "Başlangıç",
        "ozet": "yaz() işlevi ile ekrana metin yazma ve # ile /* ... */ yorum satırları.",
        "aciklama_html": """
<p><strong>Petek</strong> dünyasına hoş geldin! İlk programında ekrana bir mesaj yazacağız ve kodumuzu açıklayan yorum satırları ekleyeceğiz.</p>
<h4>Temel Sözdizim:</h4>
<ul>
  <li><code>yaz("Merhaba!")</code>: Ekrana (konsola) metin yazar. Birden çok değeri virgülle ayırarak yazabilirsin: <code>yaz("Bal", 100)</code>. Aynı işi yapan <code>yazdır</code> adı da çalışır.</li>
  <li><code># Tek satırlı yorum</code>: <code>#</code> işaretinden satır sonuna kadar olan kısımlar yorumdur, bilgisayar tarafından çalıştırılmaz.</li>
  <li><code>/* Çok satırlı yorum */</code>: Birden fazla satıra yayılan açıklama blokları için kullanılır.</li>
</ul>
""",
        "gorev": "Ekrana tam olarak <code>Merhaba Petek!</code> metnini yaz ve altına en az bir yorum satırı (<code># ...</code> veya <code>/* ... */</code>) ekle.",
        "ipucu": "<code>yaz(\"Merhaba Petek!\")</code> yazdıktan sonra bir alt satıra <code># İlk Petek programım</code> ekleyebilirsin.",
        "baslangic_kodu": """# Petek Dünyasına Hoş Geldin!
# Aşağıya kodunu yaz:
""",
        "cozum_kodu": """# İlk Petek Programı
yaz("Merhaba Petek!")
# Program başarıyla tamamlandı!
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Merhaba Petek!"],
            "kod_desenleri": [_YAZ_DESENI + r"\s*\(", r"(?:#|/\*)"]
        },
        "ilgili_dok_anahtarlari": ["rehber-program-yapisi", "yerlesikler-girdi-ve-cikti", "rehber-anahtar-kelimeler"]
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
        "gorev": "<code>değişken kovan_adi = \"Altın Petek\"</code> ve <code>sabit petek_sayisi = 24</code> tanımla. Her iki değişkeni ve <code>tür(...)</code> işleviyle türlerini ekrana yaz.",
        "ipucu": "<code>yaz(kovan_adi, tür(kovan_adi))</code> ve <code>yaz(petek_sayisi, tür(petek_sayisi))</code> kullanabilirsin.",
        "baslangic_kodu": """# Değişken ve sabitleri tanımla ve türlerini yaz:
""",
        "cozum_kodu": """değişken kovan_adi = "Altın Petek"
sabit petek_sayisi = 24
yaz(kovan_adi, tür(kovan_adi))
yaz(petek_sayisi, tür(petek_sayisi))
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Altın Petek", "24", "metin", "sayı"],
            "kod_desenleri": [r"değişken\s+kovan_adi", r"sabit\s+petek_sayisi", r"tür\s*\("]
        },
        "ilgili_dok_anahtarlari": ["rehber-degiskenler-ve-sabitler", "rehber-degerler-ve-turler", "yerlesikler-donusum-ve-tur-bilgisi"]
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
        "gorev": "<code>arı = 15</code> olsun. <code>yaz(\"{arı:den} fazla bal arısı kovanda çalışıyor.\")</code> ve <code>yaz(büyük_harf(\"petek\"))</code> çalıştırarak Türkçe ek uyumunu gözlemle.",
        "ipucu": "<code>değişken arı = 15</code> yazıp ardından iki <code>yaz(...)</code> çağrısını ekle.",
        "baslangic_kodu": """değişken arı = 15
# Metin içi ifade ve ek uyumunu yaz:
""",
        "cozum_kodu": """değişken arı = 15
yaz("{arı:den} fazla bal arısı kovanda çalışıyor.")
yaz(büyük_harf("petek"))
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["15'ten fazla bal arısı kovanda çalışıyor.", "PETEK"],
            "kod_desenleri": [r"\{arı:den\}", r"büyük_harf\s*\("]
        },
        "ilgili_dok_anahtarlari": ["rehber-metinler", "yerlesikler-metinler"]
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
<pre><code>eğer sicaklik &gt; 25 ise
    yaz("Kovan havalandırılmalı")
değilse
    yaz("Sıcaklık normal")</code></pre>
<p>Bloklar girintiyle belirlenir: koşulun gövdesi 4 boşluk içeride yazılır, girinti geri alınınca blok biter. <code>eğer</code> sözcüğü isteğe bağlıdır (<code>sicaklik &gt; 25 ise</code> da olur); ara dallar <code>değilse eğer ... ise</code> ile eklenir.</p>
<h4>Seçim (Eşleme) Yapısı:</h4>
<pre><code>durum değerine göre
    "aktif" ise yaz("Kovan faal")
    değilse yaz("Dinlenmede")</code></pre>
<p>Mantıksal işleçler olarak Türkçe <code>ve</code>, <code>veya</code> ve <code>değil</code> kelimeleri kullanılır.</p>
<h4>Aralık, Çoklu Seçenek ve Değer Üreten Seçim:</h4>
<p>Bir dal kapalı aralık (<code>85 .. 100</code>) ya da virgülle ayrılmış seçenekler (<code>"muaf", "izinli"</code>) içerebilir. Seçim bir değer de üretebilir; o zaman <code>değilse</code> dalı zorunludur:</p>
<pre><code>not_harfi = puan değerine göre:
    85 .. 100        ise "Pekiyi"
    70 .. 84         ise "İyi"
    "muaf", "izinli" ise "Geçti"
    değilse              "Kaldı"</code></pre>
""",
        "gorev": "<code>sicaklik = 28</code> ve <code>durum = \"aktif\"</code> tanımla. Sıcaklık 25'ten büyükse \"Kovan havalandırılmalı\", değilse \"Kovan sıcaklığı normal\" yaz. Durum içinse <code>değerine göre</code> yapısıyla \"aktif\" ise \"Kovan faal durumda\" yaz.",
        "ipucu": "<code>eğer sicaklik > 25 ise</code> bloğu ve <code>durum değerine göre</code> bloğunu art arda kur.",
        "baslangic_kodu": """değişken sicaklik = 28
değişken durum = "aktif"

# Koşul ve seçim bloklarını oluştur:
""",
        "cozum_kodu": """değişken sicaklik = 28
değişken durum = "aktif"
eğer sicaklik > 25 ise
    yaz("Kovan havalandırılmalı")
değilse
    yaz("Kovan sıcaklığı normal")

durum değerine göre
    "aktif" ise yaz("Kovan faal durumda")
    değilse yaz("Kovan dinleniyor")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Kovan havalandırılmalı", "Kovan faal durumda"],
            "kod_desenleri": [r"\sise\b", r"değerine\s+göre"]
        },
        "ilgili_dok_anahtarlari": ["rehber-kosullar", "rehber-secim-degerine-gore", "rehber-karsilastirma-ve-mantik"]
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
  <li><code>1 .. 5 arası her i için</code> döngüsü sırasıyla <code>1, 2, 3, 4, 5</code> değerlerini alır (5 dahildir).</li>
  <li><code>1 .. 10 arası 2 adım her i için</code> ikişer ikişer atlayarak çalışır (kısaca <code>1 .. 10 arası ikişer her i için</code>).</li>
  <li><code>3 kez tekrarla</code> sayaç değişkenine ihtiyaç duyulmayan durumlar için en temiz tekrarlama yapısıdır.</li>
  <li><code>sayaç &lt; 10 iken</code> koşul doğru olduğu sürece çalışmaya devam eder; <code>koşul olana kadar tekrarla</code> ise koşul doğru olana kadar. Döngüyü kırmak için <code>kır</code>, sıradaki tura geçmek için <code>devam</code> kullanılır.</li>
  <li>Bir listenin indeksleri <code>0</code>'dan başlar (6. ders); listeyi gezmek için çoğu zaman indekse gerek yoktur: <code>her x içinde liste</code> ya da indeksle birlikte <code>her i, x içinde liste</code>.</li>
</ul>
""",
        "gorev": "<code>1 .. 5 arası her i için</code> döngüsüyle her adımda <code>i * 2</code> yaz. Ardından <code>3 kez tekrarla</code> bloğu ile ekrana <code>\"Vızzz!\"</code> yaz.",
        "ipucu": "Girintiye (4 boşluk) dikkat et: döngü gövdesi girintili olmalıdır.",
        "baslangic_kodu": """# 1..5 arası döngü ve 3 kez tekrarla:
""",
        "cozum_kodu": """1 .. 5 arası her i için
    yaz(i * 2)

3 kez tekrarla
    yaz("Vızzz!")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["2", "4", "6", "8", "10", "Vızzz!"],
            "kod_desenleri": [r"1\s*\.\.\s*5\s+arası\s+her\s+\S+\s+için", r"3\s+kez\s+tekrarla"]
        },
        "ilgili_dok_anahtarlari": ["rehber-donguler"]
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
        "gorev": "<code>petekler = [\"Lavanta\", \"Kekik\", \"Kestane\"]</code> listesi oluştur. İlk çiçeği (<code>petekler[0]</code>) yaz, <code>ekle(petekler, \"Akasya\")</code> ile yeni çiçek ekle ve <code>sırala(petekler)</code> ile sıralayarak ekrana yaz.",
        "ipucu": "<code>yaz(\"İlk çiçek:\", petekler[0])</code> ardından <code>ekle</code> ve <code>sırala</code> çağrılarını yap.",
        "baslangic_kodu": """petekler = ["Lavanta", "Kekik", "Kestane"]
# İlk elemanı yaz, Akasya ekle ve sırala:
""",
        "cozum_kodu": """petekler = ["Lavanta", "Kekik", "Kestane"]
yaz("İlk çiçek:", petekler[0])
ekle(petekler, "Akasya")
sirali = sırala(petekler)
yaz("Sıralı liste:", sirali)
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["İlk çiçek: Lavanta", "Akasya"],
            "kod_desenleri": [r"petekler\[0\]", r"ekle\s*\(", r"sırala\s*\("]
        },
        "ilgili_dok_anahtarlari": ["rehber-listeler", "rehber-sozlukler", "yerlesikler-listeler"]
    },
    {
        "id": "ders_07",
        "baslik": "7. İşlevler, Varsayılanlar ve Boru Hattı",
        "kategori": "İşlevsel Programlama",
        "sure_tahmini": "6 dk",
        "seviye": "Orta",
        "ozet": "işlev tanımlama, döndür, varsayılan değerler, adlı argümanlar ve -> akış işleci.",
        "aciklama_html": """
<p>İşlevler <code>işlev</code> anahtar kelimesiyle tanımlanır; değer döndürmek için <code>döndür</code> kullanılır. Gövde 4 boşluk içeride yazılır; tek ifadelik işlev tek satırda da yazılabilir. (<code>işlev</code> yerine <code>görev</code>, <code>döndür</code> yerine <code>ver</code> da olur.)</p>
<pre><code>işlev ucle_carp(n)
    döndür n * 3

işlev bir_ekle(n) = n + 1</code></pre>
<p>Parametreye varsayılan değer verilebilir; argüman, parametrenin adıyla da verilebilir:</p>
<pre><code>işlev selamla(isim, ünvan = "Arıcı")
    yaz(ünvan, isim)

selamla("Ahmet")                     # Arıcı Ahmet
selamla("Ayşe", ünvan: "Mühendis")   # Mühendis Ayşe</code></pre>
<h4>Boru Hattı (Akış) İşleci (<code>-></code>):</h4>
<p>Verilerin işlevden işleve doğal bir sırayla akmasını sağlar. Örneğin <code>x -> f -> g -> yaz</code> ifadesi, <code>yaz(g(f(x)))</code> anlamına gelir.</p>
<p>Sol değer sağdaki çağrının ilk argümanı olur (<code>10 -> eksilt(3)</code> = <code>eksilt(10, 3)</code>); başka bir yere gitmesi gerekiyorsa o yere <code>_</code> yazılır: <code>10 -> eksilt(3, _)</code> = <code>eksilt(3, 10)</code>.</p>
""",
        "gorev": "<code>n * 3</code> döndüren <code>ucle_carp(n)</code> ve <code>n + 1</code> döndüren <code>bir_ekle(n)</code> işlevlerini tanımla. <code>5 -> ucle_carp -> bir_ekle -> yaz</code> boru hattını çalıştırarak 16 sonucunu al.",
        "ipucu": "Her iki işlevi tanımla (gövde 4 boşluk içeride ya da tek satırda <code>işlev bir_ekle(n) = n + 1</code>), ardından <code>-></code> ile zincirleme çağrıyı yap.",
        "baslangic_kodu": """# İşlevleri tanımla ve -> boru hattı ile çalıştır:
""",
        "cozum_kodu": """işlev ucle_carp(n)
    döndür n * 3

işlev bir_ekle(n) = n + 1

5 -> ucle_carp -> bir_ekle -> yaz
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["16"],
            "kod_desenleri": [_ISLEV_DESENI + r"\s+ucle_carp", _ISLEV_DESENI + r"\s+bir_ekle",
                              r"->\s*ucle_carp\s*->\s*bir_ekle\s*->\s*" + _YAZ_DESENI]
        },
        "ilgili_dok_anahtarlari": ["rehber-islevler", "rehber-boru-hatti-ve-zincirleme-cagri"]
    },
    {
        "id": "ders_08",
        "baslik": "8. Kalıplar ve Hücreler (Nesne Modeli)",
        "kategori": "Nesne Yönelimli",
        "sure_tahmini": "8 dk",
        "seviye": "İleri",
        "ozet": "kalıp/hücre tanımı, alanlar, kur kurucusu, bu/kendisi başvurusu ve metotlar.",
        "aciklama_html": """
<p>Petek'te nesne yönelimli yapılar <code>kalıp</code> (veya <code>hücre</code>) ile kurulur:</p>
<pre><code>kalıp Petek:
    tip = "Genel"
    doluluk = 0

    işlev kur(tip)
        bu.tip = tip

    işlev doldur(miktar)
        bu.doluluk += miktar
        döndür bu.doluluk</code></pre>
<p>Alanlar varsayılan değerleriyle yazılır. Metotlar nesnenin kendisine <code>bu</code> (veya <code>kendisi</code>) ile erişir; parametre listesine <code>bu</code> yazmak isteğe bağlıdır. <code>kur</code> (ya da <code>başlat</code>) adlı işlev kurucudur. Nesne <code>p = Petek(\"Süzme\")</code> şeklinde üretilir ve metotları <code>p.doldur(30)</code> ile çağrılır.</p>
<p>Kurucu yazmak zorunlu değildir: yazılmazsa alanlar tanım sırasıyla kurucu parametresi olur, konumla ya da adla verilir (<code>Petek(\"Süzme\", 10)</code>, <code>Petek(doluluk: 10)</code>).</p>
""",
        "gorev": "Yukarıdaki gibi <code>kalıp Petek</code> tanımla. <code>p = Petek(\"Süzme\")</code> nesnesi oluştur, <code>p.doldur(30)</code> çağır ve <code>yaz(\"Petek tipi:\", p.tip, \"Doluluk:\", p.doluluk)</code> ile çıktıyı yaz.",
        "ipucu": "<code>kur(tip)</code> kurucusunda <code>bu.tip = tip</code> atamasını yapmayı unutma.",
        "baslangic_kodu": """# Kalıp Petek yapısını tanımla ve bir örnek oluştur:
""",
        "cozum_kodu": """kalıp Petek:
    tip = "Genel"
    doluluk = 0

    işlev kur(tip)
        bu.tip = tip

    işlev doldur(miktar)
        bu.doluluk += miktar
        döndür bu.doluluk

p = Petek("Süzme")
p.doldur(30)
yaz("Petek tipi:", p.tip, "Doluluk:", p.doluluk)
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Petek tipi: Süzme", "30"],
            "kod_desenleri": [r"(?:kalıp|kalip|hücre|hucre)\s+Petek", _ISLEV_DESENI + r"\s+doldur\s*\(", r"p\.doldur\(30\)"]
        },
        "ilgili_dok_anahtarlari": ["rehber-kaliplar-nesneler"]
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
        "gorev": "<code>çizim_temizle()</code> çağır, rengi <code>\"altın\"</code> yap, <code>petek_çiz(40)</code> ile altıgen petek çiz ve konsola <code>yaz(\"Çizim tamamlandı!\")</code> yaz.",
        "ipucu": "Sırasıyla <code>çizim_temizle()</code>, <code>renk(\"altın\")</code> ve <code>petek_çiz(40)</code> çağır.",
        "baslangic_kodu": """# Arı Çizim motoruyla altın petek çiz:
""",
        "cozum_kodu": """çizim_temizle()
renk("altın")
petek_çiz(40)
yaz("Çizim tamamlandı!")
""",
        "dogrulama": {
            "cizim_sekil_en_az": 1,
            "cikti_satirlari_icerir": ["Çizim tamamlandı!"],
            "kod_desenleri": [r"çizim_temizle\(\)", r"renk\(", r"petek_çiz\("]
        },
        "ilgili_dok_anahtarlari": ["rehber-ari-cizim", "yerlesikler-ari-cizim"]
    },
    {
        "id": "ders_10",
        "baslik": "10. Modüller ve 'kullan ... ad olarak' Ad Alanları",
        "kategori": "Modüler Kodlama",
        "sure_tahmini": "5 dk",
        "seviye": "İleri",
        "ozet": "kullan deyimi, kullan \"cizim\" cz olarak ad alanı takma adı ve kapsam izolasyonu.",
        "aciklama_html": """
<p>Büyük projelerde kodları modüllere ayırmak için <code>kullan</code> anahtar kelimesi kullanılır:</p>
<pre><code>kullan "cizim" cz olarak

cz.çizim_temizle()
cz.renk("mavi")
cz.ileri(50)</code></pre>
<p><code>takma_ad olarak</code> kullanımı (eski <code>olarak takma_ad</code> sırası da eş yazım olarak çalışır), modüldeki işlevleri ad alanı (namespace) altında toplayarak küresel kapsamın kirlenmesini önler ve kodun hangi kütüphaneden geldiğini açıkça gösterir.</p>
""",
        "gorev": "<code>kullan \"cizim\" cz olarak</code> ile çizim modülünü ad alanıyla içe aktar. <code>cz.çizim_temizle()</code>, <code>cz.renk(\"mavi\")</code> ve <code>cz.ileri(50)</code> çalıştırarak <code>yaz(\"Modül başarıyla kullanıldı\")</code> yaz.",
        "ipucu": "Tüm çizim işlevlerinin başına <code>cz.</code> eklemeyi unutma.",
        "baslangic_kodu": """# Modül içe aktarımı ve ad alanı kullanımı:
""",
        "cozum_kodu": """kullan "cizim" cz olarak
cz.çizim_temizle()
cz.renk("mavi")
cz.ileri(50)
yaz("Modül başarıyla kullanıldı")
""",
        "dogrulama": {
            "cizim_sekil_en_az": 1,
            "cikti_satirlari_icerir": ["Modül başarıyla kullanıldı"],
            "kod_desenleri": [r'kullan\s+(?:"cizim"|\'cizim\'|cizim)\s+(?:cz\s+olarak|olarak\s+cz)', r"cz\.ileri\("]
        },
        "ilgili_dok_anahtarlari": ["rehber-moduller"]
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
<pre><code>dene
    x = sayı("gecersiz")
yakala hata
    yaz("Hata yakalandı!")</code></pre>
<p>Tek satırlık kısa yolu <code>olmazsa</code>dır: <code>x = sayı("gecersiz") olmazsa 0</code> hata olursa <code>0</code> verir.</p>
<h4>Eşzamanlı İşçi Arılar:</h4>
<p>Arka planda çalışan eşzamanlı iş parçacıkları <code>arı başlat işlev()</code> ile oluşturulur. Görevin tamamlanmasını beklemek ve dönüş değerini almak için <code>arı_nesnesi.bekle()</code> çağrılır. Arılar arasında veri aktarımı için <code>petek_kuyruğu()</code> kullanılır.</p>
""",
        "gorev": "Bir <code>dene ... yakala hata</code> bloğunda <code>sayı(\"gecersiz\")</code> çağrısını yakalayarak \"Hata yakalandı!\" yaz. Ardından <code>\"Bal hazır\"</code> döndüren bir <code>nektar()</code> işlevi tanımlayıp <code>a = arı başlat nektar()</code> ile çalıştır ve sonucunu <code>yaz(a.bekle())</code> ile yaz.",
        "ipucu": "<code>dene</code> altında hatalı işlemi, <code>yakala hata</code> altında mesajı yaz.",
        "baslangic_kodu": """# Hata yakalama ve arı eşzamanlılığı:
""",
        "cozum_kodu": """dene
    x = sayı("gecersiz")
yakala hata
    yaz("Hata yakalandı!")

işlev nektar()
    döndür "Bal hazır"

a = arı başlat nektar()
yaz(a.bekle())
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Hata yakalandı!", "Bal hazır"],
            "kod_desenleri": [r"\bdene\b", r"(?:yakala|aksilik\s+olursa)", r"(?:arı|ari)\s+(?:başlat|baslat)"]
        },
        "ilgili_dok_anahtarlari": ["rehber-hatalar-ve-hata-yakalama", "rehber-isci-arilar"]
    },
    {
        "id": "ders_12",
        "baslik": "12. Doğrulama ve Araç Zinciri",
        "kategori": "Test ve Araçlar",
        "sure_tahmini": "6 dk",
        "seviye": "İleri",
        "ozet": "doğrula() yerleşik işlevi, örnekler: blokları, petek test, --hızlı, petek derle ve petek lsp araçları.",
        "aciklama_html": """
<p>Petek ekosistemi, profesyonel yazılım geliştirme pratiklerini ana dilde sunan araçlarla donatılmıştır:</p>
<ul>
  <li><code>doğrula(koşul, "Hata mesajı")</code>: Bir koşulun doğruluğunu denetler. Yanlışsa program verilen iletiyle bir doğrulama hatası verip durur (<code>dene</code> ile yakalanabilir). Sınamalarda sav (assert) olarak kullanılır.</li>
  <li><code>örnekler:</code> bloğu: Bir işlevin hemen altına <code>kare(3) == 9</code> gibi satırlar yazılır. Program normal çalışırken atlanır; <code>petek test</code> her satırı ayrı bir sınav olarak çalıştırır.</li>
  <li><code>petek test [dizin]</code>: Adı <code>test_</code> ya da <code>sına_</code> ile başlayan sınav işlevlerini ve <code>örnekler:</code> bloklarını kendiliğinden bulup çalıştırır; yanında <code>.beklenen</code> dosyası olan programların çıktısını o dosyayla karşılaştırır.</li>
  <li><code>petek --hızlı program.bal</code>: Kodu Python'a çevirip çalıştırır; çıktı aynıdır, döngü ve hesap ağırlıklı programlarda belirgin biçimde hızlıdır.</li>
  <li><code>petek derle program.bal</code>: Hiç tür yazmadan yazdığın programı yerel makine koduna derler (türleri derleyici çıkarır, arka planda C kullanılır). Derlenmiş program yorumlayıcıyla <strong>aynı çıktıyı</strong> verir ve yüzlerce kat hızlı çalışabilir; güvenle derleyemediği bir yapıyı ise satırını göstererek açıkça reddeder.</li>
  <li><code>petek derle program.bal --hızlı-gerçek</code>: Ondalıklı sayıları donanımın <code>double</code> türüyle hesaplar; çok daha hızlıdır ama son basamaklar yorumlayıcıdan ayrılabilir.</li>
  <li><code>petek lsp</code>: VS Code ve modern editörler için anlık sözdizim denetimi, tamamlama ve yardım sağlayan Dil Sunucusunu başlatır.</li>
</ul>
""",
        "gorev": "<code>değişken kovan_sayisi = 10</code> tanımla. <code>doğrula(kovan_sayisi == 10, \"Kovan sayısı 10 olmalı\")</code> ile doğrula ve başarılı olunca <code>yaz(\"Tüm testler başarılı!\")</code> yaz.",
        "ipucu": "<code>doğrula</code> işlevinde koşul doğru olduğu sürece hata verilmez ve program akışı devam eder.",
        "baslangic_kodu": """değişken kovan_sayisi = 10
# doğrula() ile kovan_sayisi'nin 10 olduğunu denetle:
""",
        "cozum_kodu": """değişken kovan_sayisi = 10
doğrula(kovan_sayisi == 10, "Kovan sayısı 10 olmalı")
yaz("Tüm testler başarılı!")
""",
        "dogrulama": {
            "cikti_satirlari_icerir": ["Tüm testler başarılı!"],
            "kod_desenleri": [r"doğrula\s*\(.*=="]
        },
        "ilgili_dok_anahtarlari": ["rehber-sinamalar-ornekler-ve-dogrula", "komutlar-petek-test-sinamalar", "komutlar-ozet"]
    }
]


# -----------------------------------------------------------------------------
# 2. REHBER: docs/ ALTINDAKİ SINANMIŞ BELGELERDEN ÜRETİLİR
# -----------------------------------------------------------------------------
# Öğreticinin "Rehber" görünümü elle yazılmaz. Dil Rehberi, Yerleşik İşlevler ve Komut Satırı belgelerinin
# her '## ' bölümü bir konu olur. Belgelerdeki her ```petek örneği test_belgeler.py ile çalıştırılıp altındaki
# ```çıktı bloğuyla karşılaştırıldığı için rehber dilin bugünkü haliyle aynı kalır. Bir belge değişince
# 'python3 ana.py ogretici --html' ile docs/ogretici.html yeniden üretilir.

DEPO_ADRESI = "https://github.com/muratboy/petek"
REHBER_BELGELERI = (
    # (docs/ altındaki dosya, konu kimliği öneki, kategori)
    ("DIL_REHBERI.md", "rehber", "Dil Rehberi"),
    ("YERLESIKLER.md", "yerlesikler", "Yerleşik İşlevler"),
    ("KOMUTLAR.md", "komutlar", "Komut Satırı"),
)
_BELGE_DIZINI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")
_CIT_ACAN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_BASLIK_SATIRI = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_TURKCE_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_PETEK_BLOGU = re.compile(r'<pre><code class="dil-petek">(.*?)</code></pre>', re.S)
_CIKTI_BLOGU = re.compile(r'<pre><code class="dil-çıktı">(.*?)</code></pre>', re.S)
_DUZ_BLOK = re.compile(r'<pre><code(?: class="dil-[^"]*")?>(.*?)</code></pre>', re.S)
_ORNEK_KODU = re.compile(r'<pre class="doc-example-code">(.*?)</pre>', re.S)
_BAGLANTI_ACILISI = re.compile(r'<a href="([^"]*)">')


def baslik_capasi(baslik):
    """GitHub'ın başlıktan çapa üretme kuralı (test_belgeler.baslik_capasi ile aynı): küçük harf,
    harf/rakam/işaret/-/boşluk dışı atılır, boşluk '-' olur ('İ' küçülünce 'i' + U+0307)."""
    baslik = re.sub(r"<[^>]+>", "", baslik)
    baslik = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", baslik)
    baslik = baslik.replace("`", "").replace("*", "").strip().lower()
    tutulan = "".join(c for c in baslik if c in "- _" or unicodedata.category(c)[0] in "LMN")
    return tutulan.replace(" ", "-")


def _konu_kimligi(onek, baslik):
    """'13. İşlevler' -> 'rehber-islevler': numarasız ve Türkçe harfsiz (sayfa adresinde #rehber-islevler)."""
    sade = re.sub(r"^\d+\.\s*", "", baslik.replace("`", ""))
    sade = sade.replace("İ", "i").replace("I", "ı").lower().translate(_TURKCE_ASCII)
    return onek + "-" + (re.sub(r"[^a-z0-9]+", "-", sade).strip("-") or "konu")


def _satir_ici_baslik(metin, duzey=2):
    """Başlık metnini satır içi biçimiyle (`kod`) HTML'e çevirir."""
    h = md_html("#" * duzey + " " + metin)
    return re.sub(rf"^<h{duzey}>(.*)</h{duzey}>$", r"\1", h, flags=re.S)


def _belgeyi_bol(metin):
    """Belgeyi '## ' başlıklarından bölümlere ayırır; çitli kod içindeki '#' satırları başlık sayılmaz.
    Döndürür: (belge başlığı, [(bölüm başlığı (giriş için None), [(satır, başlık düzeyi ya da 0)])])."""
    belge_basligi, bolumler, cit = "", [(None, [])], None
    for satir in metin.split("\n"):
        duzey = 0
        if cit is not None:
            if re.match(rf"^ {{0,3}}{re.escape(cit[0])}{{{len(cit)},}}[ \t]*$", satir):
                cit = None
        elif _CIT_ACAN.match(satir):
            cit = _CIT_ACAN.match(satir).group(1)
        else:
            m = _BASLIK_SATIRI.match(satir)
            if m:
                duzey = len(m.group(1))
                if duzey == 1 and not belge_basligi:
                    belge_basligi = m.group(2)
                    continue
                if duzey == 2:
                    bolumler.append((m.group(2), []))
                    continue
        bolumler[-1][1].append((satir, duzey))
    return belge_basligi, bolumler


def _ornek_kutusu(m):
    return ('<div class="doc-example-box"><div class="doc-example-header"><span>Petek</span>'
            '<button type="button" class="btn-primary doc-dene" title="Örneği öğreticinin düzenleyicisine aktarır">'
            f'📝 Editörde Dene</button></div><pre class="doc-example-code">{m.group(1)}</pre></div>')


def _cikti_kutusu(m):
    return ('<div class="doc-cikti-kutusu"><div class="doc-cikti-basligi">Çıktı</div>'
            f'<pre class="doc-cikti-kodu">{m.group(1)}</pre></div>')


def _rehber_uret():
    """REHBER_BELGELERI'ni konulara böler: {kimlik: {id, baslik, baslik_html, kategori, etiketler,
    icerik_html, kaynak, kaynak_adi}}. Belgeler yoksa (eksik kurulum) GitHub'a yönlendiren tek konu döner."""
    belgeler = []
    try:
        for dosya, onek, kategori in REHBER_BELGELERI:
            with open(os.path.join(_BELGE_DIZINI, dosya), encoding="utf-8") as f:
                belgeler.append((dosya, onek, kategori) + _belgeyi_bol(f.read()))
    except OSError:
        adres = f"{DEPO_ADRESI}/blob/main/docs/README.md"
        return {"rehber-yok": {
            "id": "rehber-yok", "baslik": "Rehber bulunamadı", "baslik_html": "Rehber bulunamadı",
            "kategori": "Dil Rehberi", "etiketler": ["rehber"],
            "icerik_html": f'<p>Bu kurulumda rehber belgeleri yok. Güncel belgeler: <a href="{adres}" '
                           f'target="_blank" rel="noopener">{adres}</a></p>',
            "kaynak": adres, "kaynak_adi": "docs/README.md"}}

    # 1. geçiş: konu kimlikleri ve GitHub çapaları (belgeler arası bağlantılar rehberin içinde açılsın)
    haritalar, belge_capalari, konular, kimlikler = {}, {}, [], set()
    for dosya, onek, kategori, belge_basligi, bolumler in belgeler:
        sayac, harita = {}, {}

        def capa_ver(baslik):
            capa = baslik_capasi(baslik)
            if capa in sayac:
                sayac[capa] += 1
                capa = f"{capa}-{sayac[capa]}"
            else:
                sayac[capa] = 0
            return capa

        belge_capasi = capa_ver(belge_basligi)
        for bolum_basligi, satirlar in bolumler:
            giris = bolum_basligi is None
            bolum_capasi = None if giris else capa_ver(bolum_basligi)
            elemanlar = [capa_ver(_BASLIK_SATIRI.match(s).group(2)) if d else None for s, d in satirlar]
            if not giris and bolum_basligi.strip() == "İçindekiler":
                continue
            if giris and not any(s.strip() for s, _ in satirlar):
                continue
            kimlik = _konu_kimligi(onek, "giriş" if giris else bolum_basligi)
            while kimlik in kimlikler:
                kimlik += "-2"
            kimlikler.add(kimlik)
            harita.setdefault(belge_capasi if giris else bolum_capasi, (kimlik, None))
            for capa in elemanlar:
                if capa:
                    harita[capa] = (kimlik, f"{onek}--{capa}")
            konular.append((dosya, onek, kategori, kimlik, belge_basligi if giris else bolum_basligi,
                            bolum_capasi, satirlar, [f"{onek}--{c}" if c else None for c in elemanlar]))
        if konular and belge_capasi not in harita:
            harita[belge_capasi] = (next(k[3] for k in konular if k[0] == dosya), None)
        haritalar["docs/" + dosya] = harita
        belge_capalari["docs/" + dosya] = belge_capasi

    def baglanti(m, dosya):
        adres = html.unescape(m.group(1))
        if re.match(r"^[a-z][a-z0-9+.-]*:", adres, re.IGNORECASE):  # https:, mailto: ...
            return f'<a href="{html.escape(adres, quote=True)}" target="_blank" rel="noopener">'
        yol, _, capa = adres.partition("#")
        capa = unquote(capa)
        hedef = posixpath.normpath(posixpath.join("docs", unquote(yol))) if yol else "docs/" + dosya
        if hedef in haritalar:
            harita = haritalar[hedef]
            kimlik, eleman = harita.get(capa) or harita[belge_capalari[hedef]]
            ek = f' data-capa="{html.escape(eleman, quote=True)}"' if eleman else ""
            return f'<a href="#{kimlik}"{ek}>'
        if hedef in ("docs/OGRETICI.md", "docs/ogretici.html"):  # öğreticinin kendisi: dersler görünümü
            return '<a href="#ogretici">'
        tam = f"{DEPO_ADRESI}/blob/main/{hedef}" + (f"#{capa}" if capa else "")
        return f'<a href="{html.escape(tam, quote=True)}" target="_blank" rel="noopener">'

    # 2. geçiş: konuların HTML'i
    sonuc = {}
    for dosya, onek, kategori, kimlik, baslik, bolum_capasi, satirlar, elemanlar in konular:
        parcalar, govde, alt_basliklar = [], [], []
        for (satir, duzey), eleman in zip(satirlar, elemanlar):
            if not duzey:
                govde.append(satir)
                continue
            if govde:
                parcalar.append(md_html("\n".join(govde)))
                govde = []
            metin = _BASLIK_SATIRI.match(satir).group(2)
            alt_basliklar.append(metin.replace("`", ""))
            parcalar.append(f'<h{duzey} id="{html.escape(eleman, quote=True)}">'
                            f'{_satir_ici_baslik(metin, duzey)}</h{duzey}>')
        if govde:
            parcalar.append(md_html("\n".join(govde)))
        icerik = "\n".join(p for p in parcalar if p)
        icerik = _PETEK_BLOGU.sub(_ornek_kutusu, icerik)
        icerik = _CIKTI_BLOGU.sub(_cikti_kutusu, icerik)
        icerik = _DUZ_BLOK.sub(lambda m: f'<pre class="doc-duz-kod">{m.group(1)}</pre>', icerik)
        icerik = _BAGLANTI_ACILISI.sub(lambda m, d=dosya: baglanti(m, d), icerik)
        kaynak = f"{DEPO_ADRESI}/blob/main/docs/{dosya}" + (f"#{bolum_capasi}" if bolum_capasi else "")
        sonuc[kimlik] = {
            "id": kimlik,
            "baslik": baslik.replace("`", ""),
            "baslik_html": _satir_ici_baslik(baslik),
            "kategori": kategori,
            "etiketler": [kategori] + alt_basliklar,
            "icerik_html": icerik,
            "kaynak": kaynak,
            "kaynak_adi": f"docs/{dosya}",
        }
    return sonuc


DOKUMANTASYON = _rehber_uret()


def rehber_ornekleri():
    """Rehberdeki her Petek örneği, sayfanın 'Editörde Dene' ile aktardığı haliyle: [(konu kimliği, kod)]."""
    return [(kimlik, html.unescape(m.group(1)))
            for kimlik, konu in DOKUMANTASYON.items() for m in _ORNEK_KODU.finditer(konu["icerik_html"])]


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
  <title>🐝 Petek Programlama Dili - Etkileşimli Öğretici ve Rehber</title>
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
      top: var(--sayfa-secici-yuksekligi);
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
      height: calc(100vh - 65px - var(--sayfa-secici-yuksekligi));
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
      background: var(--editor-bg);
      border: 1px solid var(--card-border);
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

    .doc-menu-grup {
      padding: 12px 12px 4px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--primary);
    }
    .doc-menu-grup:first-child { padding-top: 4px; }

    .doc-menu-item {
      display: block;
      padding: 7px 12px;
      border-radius: 6px;
      font-size: 13px;
      color: var(--text-muted);
      text-decoration: none;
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

    /* Rehber içeriği (docs/*.md belgelerinden üretilir) */
    .doc-kategori { font-size: 11px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-muted); margin-bottom: 4px; }
    .doc-section-card h3 { font-size: 16px; margin: 22px 0 10px; color: var(--text); scroll-margin-top: 12px; }
    .doc-section-card h4 { font-size: 14px; margin: 18px 0 8px; color: var(--text); scroll-margin-top: 12px; }
    .doc-section-card ul, .doc-section-card ol { padding-left: 22px; margin-bottom: 10px; }
    .doc-section-card li { margin-bottom: 4px; }
    .doc-section-card a { color: var(--accent); }
    .doc-section-card code { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 0.92em; background: rgba(127, 127, 127, 0.16); padding: 1px 5px; border-radius: 4px; }
    .doc-section-card pre code { background: none; padding: 0; font-size: inherit; }
    .doc-section-card h2 code, .doc-menu-item code { background: none; padding: 0; font-size: 0.92em; }
    .doc-section-card blockquote { border-left: 3px solid var(--primary); background: rgba(245, 158, 11, 0.07); padding: 10px 14px; margin: 12px 0; border-radius: 0 8px 8px 0; }
    .doc-section-card blockquote p:last-child { margin-bottom: 0; }
    .doc-section-card .tablo { overflow-x: auto; margin: 10px 0 14px; }
    .doc-section-card table { border-collapse: collapse; width: 100%; font-size: 13px; }
    .doc-section-card th, .doc-section-card td { border: 1px solid var(--card-border); padding: 6px 10px; text-align: left; vertical-align: top; line-height: 1.5; }
    .doc-section-card th { background: rgba(127, 127, 127, 0.1); font-weight: 600; }
    .doc-section-card hr { border: none; border-top: 1px solid var(--card-border); margin: 18px 0; }
    .doc-kaynak { margin-top: 22px; padding-top: 10px; border-top: 1px solid var(--card-border); font-size: 12px !important; color: var(--text-muted) !important; }
    .doc-bos { color: var(--text-muted); text-align: center; padding: 40px 10px; font-size: 14px; }

    .doc-example-box {
      margin-top: 16px;
      background: #121215;
      border: 1px solid var(--card-border);
      border-radius: 8px;
      overflow: hidden;
    }

    .doc-example-header {
      background: rgba(255, 255, 255, 0.03);
      color: #a1a1aa;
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

    .doc-section-card .doc-example-box, .doc-section-card .doc-cikti-kutusu { margin-bottom: 16px; }
    .doc-example-box + .doc-cikti-kutusu { margin-top: 0; border-top: none; border-radius: 0 0 8px 8px; }
    .doc-section-card .doc-example-box:has(+ .doc-cikti-kutusu) { border-radius: 8px 8px 0 0; margin-bottom: 0; }
    .doc-cikti-kutusu { margin-top: 16px; background: #0d0d10; border: 1px solid var(--card-border); border-radius: 8px; overflow: hidden; }
    .doc-cikti-basligi { padding: 4px 12px; font-size: 11px; font-weight: 600; color: #a1a1aa; background: rgba(255, 255, 255, 0.03); border-bottom: 1px solid var(--card-border); }
    .doc-cikti-kodu, .doc-duz-kod { padding: 10px 12px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 13px; color: #d4d4d8; white-space: pre-wrap; overflow-x: auto; }
    .doc-duz-kod { margin: 12px 0; background: #121215; color: #f8fafc; border: 1px solid var(--card-border); border-radius: 8px; }

    /* Geniş ekranda sayfa kaymaz: ana alan şeridin ve başlığın altında kalan yüksekliği alır, dersler ve rehber
       kendi bölmelerinde kayar (rehberin uzun konuları bütün sayfayı kaydırıyordu) */
    @media (min-width: 851px) {
      body { height: 100vh; }
      main { flex: 1 1 0; min-height: 0; }
    }

    @media (max-width: 850px) {
      header { position: static; }
      main { flex-direction: column; }
      .sidebar, .doc-sidebar { width: 100%; max-width: 100%; height: 200px; }
      #view-dersler { flex-direction: column; }
      #view-dokumantasyon { flex-direction: column; }
      .doc-content-pane { padding: 16px 12px; }
      .doc-section-card { padding: 14px; }
      .lesson-bottom-pane { flex-direction: column; }
    }
__SAYFA_SECICI_CSS__
  </style>
</head>
<body>

  __SAYFA_SECICI__

  <header>
    <div class="brand">
      <div class="brand-icon">🐝</div>
      <div>
        <h1>Petek Etkileşimli Öğretici</h1>
        <p>12 Derslik Canlı Müfredat ve Ayrıntılı Dil Rehberi</p>
      </div>
    </div>

    <div class="header-actions">
      <span id="durum-gostergesi" class="status-badge status-offline">🟡 Çevrimdışı Tarayıcı Motoru</span>
      <button onclick="temaDegistir()" title="Tema Değiştir (Açık/Koyu)">🌞/🌙</button>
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
            📖 Bu Dersle İlgili Rehber Konuları ▼
          </div>
          <div class="doc-drawer" id="dokuman-cekmecesi">
            <!-- İlgili rehber konularının bağlantıları -->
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

    <!-- GÖRÜNÜM 2: REHBER (docs/*.md belgelerinden) -->
    <div id="view-dokumantasyon">
      <div class="doc-sidebar">
        <div class="doc-search-box">
          <input type="search" id="doc-search-input" placeholder="🔍 Rehberde ara (ör. sırala, küme)" oninput="dokumanAramaYap(this.value)">
        </div>
        <div class="doc-menu" id="doc-menu-listesi">
          <!-- Dinamik doküman menüsü -->
        </div>
      </div>

      <div class="doc-content-pane" id="doc-icerik-alani">
        <!-- Seçilen rehber konusu -->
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

    function htmlNitelik(str) {
      return escapeHtml(str).replace(/"/g, "&quot;");
    }

    // Görünüm sayfa adresine bağlıdır: #ogretici dersleri; #rehber ya da bir rehber konusunun kimliği
    // (#rehber-islevler) rehberi açar. Böylece üstteki seçim şeridi, geri/ileri düğmeleri ve paylaşılan
    // bağlantılar aynı yolu izler.
    let aktifDokumanId = null;
    let bekleyenCapa = null;

    function modDegistir(mod, konu, capa) {
      const rehber = mod !== 'dersler';
      document.getElementById('view-dersler').style.display = rehber ? 'none' : 'flex';
      document.getElementById('view-dokumantasyon').style.display = rehber ? 'flex' : 'none';
      [['sayfa-ogretici', !rehber], ['sayfa-rehber', rehber]].forEach(([kimlik, secili]) => {
        const dugme = document.getElementById(kimlik);
        dugme.classList.toggle('aktif', secili);
        if (secili) dugme.setAttribute('aria-current', 'page'); else dugme.removeAttribute('aria-current');
      });
      if (rehber) {
        if (!document.querySelector('#doc-menu-listesi .doc-menu-item')) dokumanMenuDoldur();
        dokumanGoster(konu || aktifDokumanId || Object.keys(DOKUMAN_VERISI)[0], capa);
      }
    }

    // '#%' gibi bozuk bir adres parçası sayfayı durdurmasın
    function adresHedefi(adres) {
      try { return decodeURIComponent(adres.slice(1)); } catch (e) { return adres.slice(1); }
    }

    function adresiIzle(capa) {
      capa = capa || bekleyenCapa;
      bekleyenCapa = null;
      const hedef = adresHedefi(window.location.hash);
      if (hedef === 'rehber') modDegistir('rehber');
      else if (DOKUMAN_VERISI[hedef]) modDegistir('rehber', hedef, capa);
      else modDegistir('dersler');
    }

    function adreseGit(adres, capa) {
      if (window.location.hash !== adres) {
        try {
          history.pushState(null, '', adres);
        } catch (e) {
          bekleyenCapa = capa || null;
          window.location.hash = adres;  // hashchange görünümü değiştirir
          return;
        }
      }
      adresiIzle(capa);
    }

    window.addEventListener('hashchange', () => adresiIzle());

    // Sayfa içi bağlantılar (seçim şeridi, rehber menüsü, konular arası ve ders çekmecesi bağlantıları)
    document.addEventListener('click', (e) => {
      const bag = e.target.closest('a[href^="#"]');
      if (!bag || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      const adres = bag.getAttribute('href');
      const hedef = adresHedefi(adres);
      if (hedef !== 'ogretici' && hedef !== 'rehber' && !DOKUMAN_VERISI[hedef]) return;
      e.preventDefault();
      adreseGit(adres, bag.dataset.capa);
    });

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
      let drawerHtml = '<div style="font-weight:600; margin-bottom:6px;">İlgili Rehber Konuları:</div>';
      d.ilgili_dok_anahtarlari.forEach(key => {
        if (DOKUMAN_VERISI[key]) {
          drawerHtml += `<div style="margin-top:4px;"><a href="#${htmlNitelik(key)}" style="color:var(--accent); text-decoration:none;">🔗 ${DOKUMAN_VERISI[key].baslik_html}</a></div>`;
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
    // REHBER GÖRÜNÜMÜ (konular docs/*.md belgelerinden üretilir)
    // -------------------------------------------------------------
    function dokumanMenuDoldur() {
      const menu = document.getElementById('doc-menu-listesi');
      menu.innerHTML = '';
      let sonKategori = null;
      Object.values(DOKUMAN_VERISI).forEach(doc => {
        if (doc.kategori !== sonKategori) {
          sonKategori = doc.kategori;
          const grup = document.createElement('div');
          grup.className = 'doc-menu-grup';
          grup.dataset.kategori = doc.kategori;
          grup.innerText = doc.kategori;
          menu.appendChild(grup);
        }
        const item = document.createElement('a');
        item.className = 'doc-menu-item';
        item.href = '#' + doc.id;
        item.dataset.dok = doc.id;
        item.dataset.kategori = doc.kategori;
        item.innerHTML = doc.baslik_html;
        menu.appendChild(item);
      });
    }

    function dokumanGoster(docId, capa) {
      const doc = DOKUMAN_VERISI[docId];
      if (!doc) return;
      const pane = document.getElementById('doc-icerik-alani');
      if (docId !== aktifDokumanId || !pane.querySelector('.doc-section-card')) {
        aktifDokumanId = docId;
        pane.innerHTML = `<article class="doc-section-card" id="dok-kart-${htmlNitelik(doc.id)}">
          <div class="doc-kategori">${escapeHtml(doc.kategori)}</div>
          <h2>${doc.baslik_html}</h2>
          ${doc.icerik_html}
          <p class="doc-kaynak">Bu konu <a href="${htmlNitelik(doc.kaynak)}" target="_blank" rel="noopener">${escapeHtml(doc.kaynak_adi)}</a> belgesinden alınmıştır; örnekleri sınanmıştır.</p>
        </article>`;
        pane.scrollTop = 0;
      }
      const menu = document.getElementById('doc-menu-listesi');
      menu.querySelectorAll('.doc-menu-item').forEach(el => {
        const secili = el.dataset.dok === docId;
        el.classList.toggle('active', secili);
        if (secili) {  // menüyü kaydır, sayfayı değil
          const ust = el.offsetTop - menu.offsetTop;
          if (ust < menu.scrollTop || ust + el.offsetHeight > menu.scrollTop + menu.clientHeight) {
            menu.scrollTop = ust - menu.clientHeight / 3;
          }
        }
      });
      const hedef = capa ? document.getElementById(capa) : null;
      if (hedef) hedef.scrollIntoView();
    }

    const dokumanMetinleri = {};
    function dokumanMetni(doc) {
      if (!(doc.id in dokumanMetinleri)) {
        const gecici = document.createElement('div');
        gecici.innerHTML = doc.icerik_html;
        dokumanMetinleri[doc.id] = (doc.baslik + ' ' + doc.etiketler.join(' ') + ' ' + gecici.textContent).toLocaleLowerCase('tr');
      }
      return dokumanMetinleri[doc.id];
    }

    // Arama menüyü süzer: eşleşmeyen konular ve boşalan gruplar gizlenir, açık konu eşleşmiyorsa ilk eşleşen açılır
    function dokumanAramaYap(terim) {
      const q = terim.trim().toLocaleLowerCase('tr');
      const menu = document.getElementById('doc-menu-listesi');
      if (!menu.querySelector('.doc-menu-item')) dokumanMenuDoldur();
      const ogeler = [...menu.querySelectorAll('.doc-menu-item')];
      let ilk = null;
      ogeler.forEach(el => {
        const uyar = !q || dokumanMetni(DOKUMAN_VERISI[el.dataset.dok]).includes(q);
        el.style.display = uyar ? '' : 'none';
        if (uyar && ilk === null) ilk = el.dataset.dok;
      });
      menu.querySelectorAll('.doc-menu-grup').forEach(grup => {
        const dolu = ogeler.some(el => el.dataset.kategori === grup.dataset.kategori && el.style.display !== 'none');
        grup.style.display = dolu ? '' : 'none';
      });
      // "Sonuç yok" iletisinden sonra arama düzelince ya da silinince açık konu (yoksa ilk eşleşen) geri gelir
      const pane = document.getElementById('doc-icerik-alani');
      const kartVar = !!pane.querySelector('.doc-section-card');
      const acik = DOKUMAN_VERISI[aktifDokumanId];
      if (!q) {
        if (!kartVar) dokumanGoster(aktifDokumanId || Object.keys(DOKUMAN_VERISI)[0]);
        return;
      }
      const acikUyar = !!acik && dokumanMetni(acik).includes(q);
      if (ilk === null) {
        pane.innerHTML = `<div class="doc-bos">“${escapeHtml(terim.trim())}” için rehberde sonuç yok.</div>`;
      } else if (!kartVar || !acikUyar) {
        dokumanGoster(acikUyar ? aktifDokumanId : ilk);
      }
    }

    // "📝 Editörde Dene": rehber örneğini derslerin düzenleyicisine aktarır
    function koduEditoreYaz(kod) {
      adreseGit('#ogretici');
      const alan = document.getElementById('kod-alani');
      alan.value = kod;
      document.getElementById('dogrulama-bildirimi').style.display = 'none';
      document.getElementById('tuval-onizleme').style.display = 'none';
      document.getElementById('konsol-cikti').innerText = "Rehberdeki örnek düzenleyiciye aktarıldı. '▶ Çalıştır' ile çalıştırabilirsin.";
      alan.scrollIntoView({ behavior: 'smooth', block: 'center' });
      alan.focus({ preventScroll: true });
    }

    document.getElementById('doc-icerik-alani').addEventListener('click', (e) => {
      const dugme = e.target.closest('.doc-dene');
      if (dugme) koduEditoreYaz(dugme.closest('.doc-example-box').querySelector('.doc-example-code').textContent);
    });

    function temaDegistir() {
      const cur = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('petek_tema', next);
    }

    function oyunAlaniBaglantisiniAyarla() {
      // Petek sunucusu yoksa (file:// ya da statik barındırma) oyun alanı dosyası göreli adresle açılır
      document.getElementById('sayfa-oyun-alani').href = sunucuAktif ? '/'
        : (window.location.pathname.includes('/docs/') ? '../petek_oyun_alani.html' : 'petek_oyun_alani.html');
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
      adresiIzle();
      oyunAlaniBaglantisiniAyarla();
      sunucuDurumunuDenetle().then(oyunAlaniBaglantisiniAyarla);
    };
  </script>
</body>
</html>
"""


def _motor_varsayilani(deger):
    from decimal import Decimal
    from petek.yerlesik import _VARSAYILAN_YOK, _VERILMEDI
    if deger is _VARSAYILAN_YOK:
        return {"yok": True}
    if deger is _VERILMEDI:
        return {"verilmedi": True}
    if deger is None or isinstance(deger, (bool, str)):
        return deger
    if isinstance(deger, int):
        return {"tam": str(deger)}
    if isinstance(deger, Decimal):
        return {"ondalik": str(deger)}
    raise TypeError(f"Motor verisine çevrilemeyen varsayılan değer: {deger!r}")


def _motor_imzasi(fn):
    import inspect
    from petek.calisma import imza_parametre_adi
    try:
        imza = inspect.signature(fn)
    except (TypeError, ValueError):
        return None
    poz = [[imza_parametre_adi(p.name), p.default is not inspect.Parameter.empty] for p in imza.parameters.values()
           if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)]
    return {"p": poz, "v": any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in imza.parameters.values())}


def _motor_verisi():
    """Çevrimdışı motorun (ogretici_motor.js) kullandığı tabloları başvuru uygulamasından üretir.

    Böylece anahtar kelimeler, yerleşik işlev adları/parametreleri ve AST alan sıraları
    Python tarafıyla kendiliğinden eşit kalır."""
    from decimal import Decimal
    from petek import belirtec, ayristirici, hata as hata_modulu, calisma, cizim, web
    from petek.yerlesik import (YERLESIK_PARAMETRELERI, EGITIMDE_YASAK_SISTEM_DONUSUMLERI,
                                SISTEM_SAR_DOY_ISLEVLERI)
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
            yerlesikler.append([ad, {"t": "ondalik", "v": str(deger)}])
            continue
        if not callable(deger):
            raise TypeError(f"Beklenmeyen yerleşik değer: {ad}")
        kod = islev_kodu(deger, ad)
        if kod["t"] == "islev":
            onceki = adlara_gore.setdefault(kod["k"], deger)
            if onceki is not deger:
                raise ValueError(f"Aynı adlı iki farklı yerleşik işlev: {kod['k']}")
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
        "ingilizce_cagrilar": dict(hata_modulu.INGILIZCE_CAGRILAR),
        "ara_sozcuk_ipuclari": dict(hata_modulu.ARA_SOZCUK_IPUCLARI),
        "bas_sozcuk_ipuclari": dict(hata_modulu.BAS_SOZCUK_IPUCLARI),
        "tur_sozcukleri": list(hata_modulu.TUR_SOZCUKLERI),
        "karakter_ipuclari": dict(belirtec.KARAKTER_IPUCLARI),
        "gorunmez_karakterler": belirtec.GORUNMEZ_KARAKTERLER,
        "islem_ipuclari": {
            "islev": calisma.ISLEV_ISLENEN_IPUCU, "bos": calisma.BOS_IPUCU, "sayiya": calisma.SAYIYA_CEVIR_IPUCU,
            "metne": calisma.METNE_CEVIR_IPUCU, "metin_sayi": calisma.METIN_SAYI_TOPLAMA_IPUCU,
            "liste_toplama": calisma.LISTE_TOPLAMA_IPUCU, "sira_metin": calisma.SIRA_METIN_IPUCU,
            "sira_hedef": calisma.SIRA_HEDEF_IPUCU, "gez": calisma.GEZ_IPUCU, "gez_sayi": calisma.GEZ_SAYI_IPUCU,
        },
        "islev_degil_ipuclari": dict(calisma.ISLEV_DEGIL_IPUCLARI),
        "bos_cagri_ipucu": calisma.BOS_CAGRI_IPUCU,
        "ari_hedefi_ipucu": calisma.ARI_HEDEFI_IPUCU,
        "sabit_ipucu": calisma.SABIT_IPUCU,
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
        "svg_renkleri": sorted(cizim.SVG_RENKLERI),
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
    """Tüm dersler, rehber konuları ve çevrimdışı güvenli motoru gömerek tek dosya HTML üretir."""
    secici = sayfa_secici_html("ogretici", {
        "oyun-alani": "../petek_oyun_alani.html", "ogretici": "#ogretici", "rehber": "#rehber"})
    html = OGRETICI_HTML_SABLONU.replace("__SAYFA_SECICI_CSS__", SAYFA_SECICI_CSS).replace("__SAYFA_SECICI__", secici)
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
