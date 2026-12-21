# 🐝 Petek Programlama Dili — Etkileşimli Öğretici ve Başvuru Kılavuzu

Bu belge, **Petek Programlama Dili**'nin temel kavramlarından ileri düzey nesne yönelimli ve eşzamanlı mimarisine kadar uzanan 12 adımlı müfredatını, sözdizim kurallarını, örnek kodlarını ve alıştırma görevlerini içerir.

> 💡 **Canlı ve Etkileşimli Deneyim:**  
> Bu öğreticiyi tarayıcınızda canlı kod editörü, anlık çıktı konsolu ve Arı Çizim SVG tuvaliyle çalıştırmak için:
> ```bash
> # Web tabanlı etkileşimli öğreticiyi başlat:
> python3 ana.py ogretici
> # veya bağımsız çevrimdışı HTML dosyasını tarayıcınızda açın:
> open docs/ogretici.html
> ```
> Ayrıntılı biçimsel dilbilgisi ve EBNF tanımı için [docs/DIL_TANIMI.md](DIL_TANIMI.md) belgesine başvurabilirsiniz.

---

## 📚 Müfredat İçindekiler Tablosu

1. [Ders 01: Merhaba Petek ve Yorumlar](#ders-01-merhaba-petek-ve-yorumlar)
2. [Ders 02: Değişkenler, Sabitler ve Türler](#ders-02-değişkenler-sabitler-ve-türler)
3. [Ders 03: Metin İçi İfade ve Türkçe Ek Uyumu](#ders-03-metin-i̇çi-i̇fade-ve-türkçe-ek-uyumu)
4. [Ders 04: Koşullar ve Seçim Yapısı](#ders-04-koşullar-ve-seçim-yapısı)
5. [Ders 05: Döngüler ve Aralıklar (İki Ucu Dahil)](#ders-05-döngüler-ve-aralıklar-i̇ki-ucu-dahil)
6. [Ders 06: Listeler ve Sözlükler (0-Tabanlı İndeks)](#ders-06-listeler-ve-sözlükler-0-tabanlı-i̇ndeks)
7. [Ders 07: İşlevler, Varsayılanlar ve Boru Hattı](#ders-07-i̇şlevler-varsayılanlar-ve-boru-hattı)
8. [Ders 08: Kalıplar ve Hücreler (Nesne Modeli)](#ders-08-kalıplar-ve-hücreler-nesne-modeli)
9. [Ders 09: Arı Çizim Motoru (SVG)](#ders-09-arı-çizim-motoru-svg)
10. [Ders 10: Modüller ve 'kullan ... ad olarak' Ad Alanları](#ders-10-modüller-ve-kullan--ad-olarak-ad-alanları)
11. [Ders 11: Hata Yönetimi ve Eşzamanlı Arılar](#ders-11-hata-yönetimi-ve-eşzamanlı-arılar)
12. [Ders 12: Doğrulama ve Araç Zinciri](#ders-12-doğrulama-ve-araç-zinciri)

---

### Ders 01: Merhaba Petek ve Yorumlar

Petek programlama dilinde ilk adım, ekrana çıktı vermek ve kodlarımıza açıklayıcı yorum satırları eklemektir.

- **`yaz(...)`**: Argümanları aralarına boşluk koyarak ekrana yazar ve satır atlar. Aynı işi yapan `yazdır` adı da çalışır.
- **`# ...`**: Tek satırlı yorum. `#` işaretinden satır sonuna kadar derleyici tarafından göz ardı edilir.
- **`/* ... */`**: Çok satırlı yorum bloğu.

#### Örnek Kod ve Çıktısı:
```petek
# İlk Petek Programı
yaz("Merhaba Petek!")
/* Bu satırlar
   çok satırlı bir açıklama bloğudur */
yaz("Kovan hazır 🍯")
```

```çıktı
Merhaba Petek!
Kovan hazır 🍯
```

#### Alıştırma Görevi:
Ekrana tam olarak `"Merhaba Petek!"` metnini yazan ve altında açıklayıcı bir `#` yorum satırı barındıran bir program yaz.

---

### Ders 02: Değişkenler, Sabitler ve Türler

Petek'te verileri saklamak için `değişken` ve sonradan değiştirilemeyen `sabit` anahtar kelimeleri kullanılır.

- **Temel Türler:**
  - `sayı`: Tam sayılar (`24`) ve finansal hassasiyetli ondalık sayılar (`3.14`).
  - `metin`: Çift veya tek tırnaklı metinler (`"Altın Petek"`).
  - `mantık`: `doğru` veya `yanlış`.
  - `boş`: Değersizlik belirten `boş` (veya `yok`).
- **`tür(değer)`**: Değerin tür adını Türkçe metin olarak döner (`"sayı"`, `"metin"`, `"mantık"`, `"boş"` vb.).
- **Çoklu atama:** `a, b = 1, 2` birden çok ada değer verir, `a, b = b, a` geçici değişken olmadan takas eder; `ilk, ikinci = [10, 20]` bir listeyi öğelerine çözer (uzunluk tutmazsa açık hata).

#### Örnek Kod ve Çıktısı:
```petek
değişken kovan_adi = "Altın Petek"
sabit petek_sayisi = 24
değişken aktif_mi = doğru

yaz(kovan_adi, tür(kovan_adi))
yaz(petek_sayisi, tür(petek_sayisi))
yaz("Faal:", aktif_mi)
```

```çıktı
Altın Petek metin
24 sayı
Faal: doğru
```

#### Alıştırma Görevi:
Bir `kovan_adi = "Altın Petek"` değişkeni ve `petek_sayisi = 24` sabiti tanımla. Her ikisini ve türlerini ekrana yaz.

---

### Ders 03: Metin İçi İfade ve Türkçe Ek Uyumu

Petek'te metinler içinde süslü parantez ile ifadeler doğrudan değerlendirilir: `"{ifade}"`. Petek'te metin ile sayıyı doğrudan `+` ile toplamak yasaktır; metin içi enterpolasyon dili hem güvenli hem de doğal kılar.

- **Akıllı Türkçe Ek Motoru (`{ifade:ek}`):**
  - `{n:den}`: Ayrılma durumu (`15'ten`, `İstanbul'dan`)
  - `{n:de}`: Bulunma durumu (`10'da`, `evde`)
  - `{n:e}`: Yönelme durumu (`Ankara'ya`, `okula`)
  - `{n:i}`: Belirtme durumu (`Ahmet'i`, `kovanı`)
- **Kaçışlar:** `{` karakterini metinde göstermek için `{{` veya `\{` kullanılır.
- **Harf Dönüşümü:** `büyük_harf("petek")` -> `"PETEK"`, `küçük_harf("IŞIK")` -> `"ışık"`.

#### Örnek Kod ve Çıktısı:
```petek
değişken arı = 15
değişken sehir = "Ankara"

yaz("{sehir:e} giden arı sayısı: {arı:den} fazla.")
yaz(büyük_harf("petek"))
```

```çıktı
Ankara'ya giden arı sayısı: 15'ten fazla.
PETEK
```

#### Alıştırma Görevi:
`arı = 15` tanımla. `yaz("{arı:den} fazla bal arısı kovanda çalışıyor.")` ve `yaz(büyük_harf("petek"))` satırlarını çalıştır.

---

### Ders 04: Koşullar ve Seçim Yapısı

Program akışını yönlendirmek için `eğer ... ise ... değilse` ve çoklu dallanmalar için `değerine göre ... ise` eşleme blokları kullanılır.

- **Bloklar girintiyle belirlenir:** Koşulun gövdesi 4 boşluk içeride yazılır, girinti geri alınınca blok biter. `eğer` sözcüğü isteğe bağlıdır (`sicaklik > 25 ise` da olur); ara dallar `değilse eğer ... ise` ile eklenir.
- **Mantıksal İşleçler:** `ve`, `veya`, `değil`.
- **Karşılaştırmalar:** `==`, `!=`, `<`, `<=`, `>`, `>=`. Matematikteki gibi zincirlenebilir: `0 < x < 10` ifadesi `0 < x ve x < 10` demektir.
- **Aralık ve çoklu seçenek:** Bir seçim dalı `85 .. 100 ise ...` (kapalı aralık) ya da `"muaf", "izinli" ise ...` biçiminde yazılabilir.
- **Değer üreten seçim:** `not_harfi = puan değerine göre:` ardından girintili `85 .. 100 ise "Pekiyi"` dalları ve zorunlu son `değilse "Kaldı"` dalı.

#### Örnek Kod ve Çıktısı:
```petek
değişken sicaklik = 28
değişken durum = "aktif"

eğer sicaklik > 25 ise
    yaz("Kovan havalandırılmalı")
değilse
    yaz("Kovan sıcaklığı normal")

durum değerine göre
    "aktif" ise yaz("Kovan faal durumda")
    değilse yaz("Kovan dinleniyor")
```

```çıktı
Kovan havalandırılmalı
Kovan faal durumda
```

#### Alıştırma Görevi:
Sıcaklık 25'ten büyükse havalandırma uyarısı veren, ardından durum değişkenini `değerine göre` ile kontrol eden bir blok kur.

---

### Ders 05: Döngüler ve Aralıklar (İki Ucu Dahil)

Petek'te aralıklar günlük dildeki gibi **iki ucu dahil** sayılır: `1 .. 5` "1'den 5'e kadar" demektir ve 5 de dahildir.

- **`1 .. 5 arası her i için`**: `1, 2, 3, 4, 5` değerlerini üretir (5 dahildir).
- **`2 adım`**: Belirli adımlarla atlama (örn: `1 .. 10 arası 2 adım her i için`; kısaca `1 .. 10 arası ikişer her i için`).
- **`3 kez tekrarla`**: Sayaç değişkeni gerektirmeyen en sade döngü biçimi.
- **`sayaç < 10 iken`**: Koşul doğru olduğu sürece yinelenen döngü; `koşul olana kadar tekrarla` ise koşul doğru olana kadar döner. Döngüyü kırmak için `kır`, sıradaki adıma geçmek için `devam` kullanılır.
- Bir listenin indeksleri `0`'dan başlar (Ders 06); listeyi gezmek için çoğu zaman indekse gerek yoktur: `her x içinde liste` ya da indeksle birlikte `her i, x içinde liste`.

#### Örnek Kod ve Çıktısı:
```petek
1 .. 5 arası her i için
    yaz(i * 2)

3 kez tekrarla
    yaz("Vızzz!")
```

```çıktı
2
4
6
8
10
Vızzz!
Vızzz!
Vızzz!
```

#### Alıştırma Görevi:
1'den 5'e kadar olan sayıların 2 katını yaz, ardından 3 kez "Vızzz!" tekrarla.

---

### Ders 06: Listeler ve Sözlükler (0-Tabanlı İndeks)

Petek'te listeler köşeli parantezle (`["a", "b"]`), sözlükler süslü parantezle (`{"kovan": 1}`) tanımlanır.

- **0-Tabanlı İndeks:**
  - İlk eleman `liste[0]`, ikincisi `liste[1]` dir: indeks, elemanın baştan uzaklığıdır (Python, C ve JavaScript'teki gibi).
  - Son eleman `liste[-1]`; son geçerli pozitif indeks `uzunluk(liste) - 1` dir. `liste[uzunluk(liste)]` sınır dışı hatası verir ve ipucu geçerli aralığı gösterir.
  - Dilimleme Python'daki gibi `liste[baş:bitiş]` ile yapılır ve **bitiş hariçtir**: `liste[1:4]` 1, 2 ve 3 indeksli elemanları, `liste[:3]` ilk üçünü, `liste[-2:]` son ikisini, `liste[::-1]` tersini verir. Eski `liste[1 .. 3]` yazımı hata verir ve `liste[1:4]` önerir.
- **Yardımcı İşlevler:** `ekle(dizi, öge)`, `çıkar(dizi, indeks)`, `sırala(dizi)`, `uzunluk(dizi)`.

#### Örnek Kod ve Çıktısı:
```petek
petekler = ["Lavanta", "Kekik", "Kestane"]
yaz("İlk çiçek:", petekler[0])
ekle(petekler, "Akasya")
sirali = sırala(petekler)
yaz("Sıralı liste:", sirali)
```

```çıktı
İlk çiçek: Lavanta
Sıralı liste: ["Akasya", "Kekik", "Kestane", "Lavanta"]
```

#### Alıştırma Görevi:
Bir çiçek listesi oluştur, ilk elemanını (`[0]`) yaz, yeni bir çiçek ekle ve listeyi sıralayarak ekrana bas.

---

### Ders 07: İşlevler, Varsayılanlar ve Boru Hattı

İşlevler `işlev` anahtar kelimesiyle tanımlanır; değer döndürmek için `döndür` kullanılır (`işlev` yerine `görev`, `döndür` yerine `ver` da olur). Gövde 4 boşluk içeride yazılır; tek ifadelik işlev tek satırda da yazılabilir: `işlev bir_ekle(n) = n + 1`.

- **Varsayılan değer ve adlı argüman:** `işlev selamla(isim, ünvan = "Arıcı")` tanımlanınca `selamla("Ahmet")` varsayılanı kullanır, `selamla("Ayşe", ünvan: "Mühendis")` argümanı parametrenin adıyla verir.
- **Akış / Boru Hattı İşleci (`->`):** Verilerin işlevden işleve doğal akışı:
  `veri -> fn1 -> fn2 -> yaz` ifadesi `yaz(fn2(fn1(veri)))` çağrısına denktir.
- **`_` yer tutucusu:** Sol değer sağdaki çağrının ilk argümanı olur (`10 -> eksilt(3)` = `eksilt(10, 3)`); başka bir yere gitmesi gerekiyorsa o yere `_` yazılır: `10 -> eksilt(3, _)` = `eksilt(3, 10)`.

#### Örnek Kod ve Çıktısı:
```petek
işlev ucle_carp(n)
    döndür n * 3

işlev bir_ekle(n) = n + 1

5 -> ucle_carp -> bir_ekle -> yaz
```

```çıktı
16
```

#### Alıştırma Görevi:
`ucle_carp` ve `bir_ekle` işlevlerini tanımlayıp `5 -> ucle_carp -> bir_ekle -> yaz` akışını oluştur.

---

### Ders 08: Kalıplar ve Hücreler (Nesne Modeli)

Petek nesne modeli `kalıp` (veya `hücre`) ile kurulur:

- Alanlar varsayılan değerleriyle yazılır (`tip = "Genel"`).
- `bu` (veya `kendisi`): Metodun çalıştığı nesne örneğine başvuru; parametre listesine `bu` yazmak isteğe bağlıdır.
- `kur(...)` (ya da `başlat`): Kurucu (constructor). Yazmak zorunlu değildir: yazılmazsa alanlar tanım sırasıyla kurucu parametresi olur, konumla ya da adla verilir (`Petek("Süzme", 10)`, `Petek(doluluk: 10)`).
- `p = Petek("Süzme")`: Yeni nesne örneği oluşturma.
- `p.doldur(30)`: Bağlı metot çağrısı.

#### Örnek Kod ve Çıktısı:
```petek
kalıp Petek:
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
```

```çıktı
Petek tipi: Süzme Doluluk: 30
```

#### Alıştırma Görevi:
`Petek` kalıbını tanımla, "Süzme" türünde bir örnek oluşturup 30 birim doldur ve değerleri ekrana yaz.

---

### Ders 09: Arı Çizim Motoru (SVG)

Petek, kaplumbağa grafiği tarzında 60 derecelik altıgen geometriye sahip dahili bir **Arı Çizim** motoru barındırır.

- `çizim_temizle()`: Tuvali ve arıyı sıfırlar.
- `renk("altın")`: Kalem rengi (`altın`, `bal`, `mavi`, `kırmızı`, `#FFD700` vb.).
- `petek_çiz(40)`: 6 kenarlı tam bir altıgen petek hücresi çizer.
- `ileri(adım)`, `geri(adım)`, `sağa_dön(derece)`, `sola_dön(derece)`.

#### Örnek Kod ve Çıktısı:
```petek
çizim_temizle()
renk("altın")
petek_çiz(40)
yaz("Çizim tamamlandı!")
```

```çıktı
Çizim tamamlandı!
```
*(Sağ panelde canlı vektörel SVG altıgen petek hücresi çizilir)*

#### Alıştırma Görevi:
Çizimi temizle, altın renkle 40 piksellik bir petek hücresi çiz ve konsola tamamlandı mesajı yaz.

---

### Ders 10: Modüller ve 'kullan ... ad olarak' Ad Alanları

Petek modül sistemi `kullan` deyimiyle çalışır:

- `kullan "cizim" cz olarak`: Kütüphaneyi `cz` takma ad alanıyla projeye bağlar (geriye dönük uyum için `kullan "cizim" olarak cz` da çalışır).
- Ad alanları küresel kapsamın kirlenmesini önler ve işlevlerin kütüphane aidiyetini netleştirir.

#### Örnek Kod ve Çıktısı:
```petek
kullan "cizim" cz olarak

cz.çizim_temizle()
cz.renk("mavi")
cz.ileri(50)
yaz("Modül başarıyla kullanıldı")
```

```çıktı
Modül başarıyla kullanıldı
```

#### Alıştırma Görevi:
`cizim` modülünü `cz` ad alanıyla içe aktar, tuvali temizle ve mavi renkle 50 adım ileri çizim yap.

---

### Ders 11: Hata Yönetimi ve Eşzamanlı Arılar

Petek'te program hatalarını zarifçe yakalamak için `dene ... yakala hata` blokları kullanılır. Eşzamanlı arka plan iş parçacıkları ise `arı başlat` ile yönetilir:

- `sayı("gecersiz") olmazsa 0`: Tek satırlık kısa yol; hata olursa `0` verir.
- `a = arı başlat işlev_adı()`: Arka planda işçi arı iş parçacığı başlatır.
- `a.bekle()`: Görevin tamamlanmasını bekler ve sonucunu döner.
- `petek_kuyruğu()`: İş parçacıkları arasında güvenli mesajlaşma kuyruğu sağlar.

#### Örnek Kod ve Çıktısı:
```petek
dene
    x = sayı("gecersiz")
yakala hata
    yaz("Hata yakalandı!")

işlev nektar()
    döndür "Bal hazır"

a = arı başlat nektar()
yaz(a.bekle())
```

```çıktı
Hata yakalandı!
Bal hazır
```

#### Alıştırma Görevi:
Geçersiz bir sayı dönüşümünü `dene ... yakala` ile ele al, ardından eşzamanlı bir arı başlatıp sonucunu bekle.

---

### Ders 12: Doğrulama ve Araç Zinciri

Petek profesyonel yazılım geliştirme araçları içerir:

- **`doğrula(koşul, [mesaj])`**: Bir savı (assertion) test eder; yanlışsa program verilen iletiyle bir doğrulama hatası verip durur (`dene` ile yakalanabilir).
- **`örnekler:` bloğu**: Bir işlevin hemen altına `kare(3) == 9` gibi satırlar yazılır; program normal çalışırken atlanır, `petek test` her satırı ayrı bir sınav olarak çalıştırır.
- **`petek test`**: Otomatik test bulucu ve çalıştırıcı. `petek test dosya.bal::test_ad` yalnız o sınav işlevini, `dosya.bal::kare` bir işlevin bütün örneklerini (`örnekler:` bloğu), `dosya.bal::kare örneği 2` tek örneği çalıştırır; `--json` sonuçları makine okunur verir (VS Code eklentisinin Test Gezgini sınav işlevlerini ve örnekleri bununla gösterir).
- **`petek --hızlı`**: Kodu Python'a çevirip çalıştırır; çıktı aynıdır, döngü ve hesap ağırlıklı programlarda belirgin biçimde hızlıdır.
- **`petek derle`**: Tür yazmadan yerel makine koduna derleme (arka planda C). Derlenmiş program yorumlayıcıyla aynı çıktıyı verir; güvenle derlenemeyen yapı açıkça reddedilir. `--hızlı-gerçek` ondalıklı sayıları `double` ile hesaplar (çok hızlı, son basamaklar ayrılabilir). Ayrıntı: [DERLEME.md](DERLEME.md).
- **`petek lsp`**: Dil Sunucusu (Language Server Protocol) desteği.

#### Örnek Kod ve Çıktısı:
```petek
değişken kovan_sayisi = 10
doğrula(kovan_sayisi == 10, "Kovan sayısı 10 olmalı")
yaz("Tüm testler başarılı!")
```

```çıktı
Tüm testler başarılı!
```

#### Alıştırma Görevi:
Bir değişken tanımla, `doğrula()` ile değerini test et ve başarı mesajını ekrana yaz.

---

## 🛠️ CLI ve Web Kullanım Özeti

| Komut | Açıklama |
| :--- | :--- |
| `python3 ana.py ogretici` | Etkileşimli web öğreticisini yerel tarayıcıda başlatır |
| `python3 ana.py ogretici --html docs/ogretici.html` | Bağımsız, tek dosya HTML öğretici üretir |
| `python3 ana.py web` | Canlı oyun alanını (playground) başlatır |
| `python3 ana.py html` | Bağımsız canlı oyun alanı HTML dosyası üretir |
| `python3 ana.py test` | Petek sınamalarını (`test_` işlevleri, `örnekler:` blokları, `.beklenen` dosyaları) çalıştırır |
| `python3 ana.py --hızlı program.bal` | Python'a çevirip daha hızlı çalıştırır |
| `python3 ana.py derle program.bal` | Tür yazmadan yerel makine koduna derler (`--hızlı-gerçek`: double) |
| `python3 ana.py lsp` | Editörler için Dil Sunucusunu (LSP) başlatır |
