# Petek Dil Rehberi

Bu rehber Petek'in bütün yapılarını kısa açıklamalar ve çalıştırılabilir örneklerle anlatır. Programlamayı ilk kez öğreniyorsan önce [12 derslik öğreticiye](OGRETICI.md) başla. Bu rehber, dili tek sayfada görmek ya da bir yapıya hızlıca bakmak isteyenler içindir. Kuralların kesin tanımı ve dilbilgisi (EBNF) [Dil Tanımı](DIL_TANIMI.md)'nda, yerleşik işlevlerin listesi [Yerleşik İşlevler](YERLESIKLER.md)'dedir.

> **Örnekler sınanır.** Bu sayfadaki her kod bloğu ayrı bir program olarak çalıştırılır; altındaki **çıktı** bloğu o programın gerçek çıktısıdır. Bir örneği denemek için kodu `deneme.bal` adlı bir dosyaya kopyala ve `petek deneme.bal` ile çalıştır (depodan çalıştırıyorsan `python3 ana.py deneme.bal`).

Python biliyorsan önce [Python bilenler için](#25-python-bilenler-için) tablosuna göz at. Rehber Petek 0.8.0'ı anlatır.

## İçindekiler

1. [Program yapısı](#1-program-yapısı)
2. [Değerler ve türler](#2-değerler-ve-türler)
3. [Değişkenler ve sabitler](#3-değişkenler-ve-sabitler)
4. [Sayılar](#4-sayılar)
5. [Karşılaştırma ve mantık](#5-karşılaştırma-ve-mantık)
6. [Metinler](#6-metinler)
7. [Listeler](#7-listeler)
8. [Sözlükler](#8-sözlükler)
9. [Kümeler](#9-kümeler)
10. [Koşullar](#10-koşullar)
11. [Seçim: `değerine göre`](#11-seçim-değerine-göre)
12. [Döngüler](#12-döngüler)
13. [İşlevler](#13-i̇şlevler)
14. [Boru hattı ve zincirleme çağrı](#14-boru-hattı-ve-zincirleme-çağrı)
15. [Kalıplar (nesneler)](#15-kalıplar-nesneler)
16. [Hatalar ve hata yakalama](#16-hatalar-ve-hata-yakalama)
17. [Modüller](#17-modüller)
18. [Dosyalar, JSON ve CSV](#18-dosyalar-json-ve-csv)
19. [Klavyeden girdi](#19-klavyeden-girdi)
20. [Arı Çizim](#20-arı-çizim)
21. [İşçi arılar](#21-i̇şçi-arılar)
22. [Sınamalar: `örnekler:` ve `doğrula`](#22-sınamalar-örnekler-ve-doğrula)
23. [İsteğe bağlı tür bildirimleri](#23-i̇steğe-bağlı-tür-bildirimleri)
24. [Anahtar kelimeler](#24-anahtar-kelimeler)
25. [Python bilenler için](#25-python-bilenler-için)
26. [Sistem kipi](#26-sistem-kipi)

---

## 1. Program yapısı

Bir Petek programı yukarıdan aşağıya, satır satır çalışır. `yaz` verilen değerleri aralarına boşluk koyarak ekrana yazar ve satır atlar; aynı işi yapan `yazdır` adı da çalışır.

```petek
# Bu bir yorumdur; çalışmaz.
yaz("Merhaba, Petek!")
yaz("Toplam:", 2 + 3)   # satırın sonuna da yorum yazılabilir
/* Birden çok satıra yayılan
   yorum böyle yazılır. */
```

```çıktı
Merhaba, Petek!
Toplam: 5
```

**Bloklar girintiyle belirlenir.** Koşul, döngü ya da işlev gibi bir yapının gövdesi, alt satırlara 4 boşluk içeriden yazılır; girinti geri alınınca blok biter. Bloğu kapatan ayrı bir sözcük yoktur. Başlık satırının sonundaki `:` isteğe bağlıdır.

```petek
sıcaklık = 31
eğer sıcaklık > 30 ise
    yaz("Hava sıcak.")
    yaz("Arılar suya gidiyor.")
yaz("Bu satır her durumda çalışır.")
```

```çıktı
Hava sıcak.
Arılar suya gidiyor.
Bu satır her durumda çalışır.
```

- Boş kalması gereken bir bloğa `boş` yaz.
- Girinti yalnız blok başlatan bir satırdan sonra artar. Başka bir satırın altına daha içeriden yazılan satır program başlamadan hata verir; gövdesi kendi satırında biten koşul (`x > 5 ise yaz(x)`) da alt satırda sürmez.
- `;` aynı satıra birden çok deyim yazmayı sağlar: `a = 1; b = 2`. `;` unutulursa program başlamadan hata verir.
- Parantez, köşeli parantez ya da süslü parantez açıkken satır bölünebilir:

```petek
renkler = [
    "kırmızı",
    "sarı",
]
yaz(renkler)
```

```çıktı
["kırmızı", "sarı"]
```

## 2. Değerler ve türler

| Tür | Örnek değer | `tür(...)` sonucu |
|---|---|---|
| Sayı (tam, ondalıklı, bilimsel) | `42`, `-7`, `3.14`, `1_000_000`, `1e3`, `2.5e-3` | `"sayı"` |
| Metin | `"bal"`, `'petek'` | `"metin"` |
| Mantık | `doğru`, `yanlış` | `"mantık"` |
| Boş değer | `boş` | `"boş"` |
| Dizi (liste) | `[1, 2, 3]` | `"dizi"` |
| Sözlük | `{"ad": "Ali"}` | `"sözlük"` |
| Küme | `{1, 2, 3}` | `"küme"` |
| Kesir | `kesir(1, 3)` | `"kesir"` |
| İşlev | `x => x * 2` | `"işlev"` |
| Kalıp örneği | `Nokta(3, 4)` | `"hücre<Nokta>"` |

```petek
yaz(tür(42), tür(3.5), tür("bal"), tür(doğru), tür(boş))
yaz(tür([1, 2]), tür({"a": 1}), tür({1, 2}), tür(kesir(1, 2)))
```

```çıktı
sayı sayı metin mantık boş
dizi sözlük küme kesir
```

Koşullarda `yanlış`, `boş`, `0`, boş metin `""`, boş dizi `[]`, boş sözlük `{}` ve boş küme **yanlış** sayılır; geri kalan her değer **doğrudur**. Türler arasında dönüşüm için `sayı(...)`, `metin(...)`, `mantık(...)` kullanılır:

```petek
yaz(sayı("42") + 1, sayı("3,5"), metin(12) + "!", mantık(0), mantık("bal"))
```

```çıktı
43 3.5 12! yanlış doğru
```

## 3. Değişkenler ve sabitler

Bir değişkene değer atamak için `=` yeterlidir. `değişken` sözcüğüyle açıkça bildirmek de olur; işlevlerin içinde yerel bir değişken açmak için gereklidir ([İşlevler](#13-i̇şlevler)). `sabit` ile tanımlanan bir adın değeri sonradan değiştirilemez.

```petek
ad = "Deniz"
yaş = 12
yaş += 1
değişken şehir = "Rize"
sabit KOVAN_SAYISI = 8
yaz(ad, yaş, şehir, KOVAN_SAYISI)
```

```çıktı
Deniz 13 Rize 8
```

Bileşik atamalar: `+=`, `-=`, `*=`, `/=`, `//=`, `%=`, `**=` (`x **= 2`, `x = x ** 2` demektir). Birden çok değişkene aynı anda atama yapılabilir; önce sağ tarafın tamamı hesaplanır, bu yüzden takas için ara değişken gerekmez:

```petek
a, b = 1, 2
a, b = b, a
ilk, ikinci = [10, 20]
yaz(a, b, ilk, ikinci)
```

```çıktı
2 1 10 20
```

Bir sabiti değiştirmeye çalışmak hatadır:

```petek
sabit PI_YARIM = 1.57
PI_YARIM = 2
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 2, Sütun 10
  'PI_YARIM' bir sabittir, değeri sonradan değiştirilemez.
  2 | PI_YARIM = 2
               ^
  🍯 Petek İpucu: Değeri değişecekse tanımından `sabit` sözcüğünü kaldır, değişmeyecekse yeni değere başka bir ad ver.
```

Adlarda Türkçe harfler serbestçe kullanılabilir (`öğrenci_sayısı`). Büyük ve küçük harf farklı sayılır. `eğer`, `için` gibi [sert anahtar kelimeler](#24-anahtar-kelimeler) ad olamaz.

## 4. Sayılar

| İşleç | Anlamı | Örnek | Sonuç |
|---|---|---|---|
| `+` `-` `*` | toplama, çıkarma, çarpma | `7 * 2` | `14` |
| `/` | bölme (kalansızsa tam sayı) | `7 / 2`, `10 / 2` | `3.5`, `5` |
| `//` | tam bölme (aşağı yuvarlar) | `7 // 2`, `-7 // 2` | `3`, `-4` |
| `%` | kalan | `7 % 2` | `1` |
| `**` | üs alma (sağdan birleşir) | `2 ** 10` | `1024` |

```petek
yaz(7 + 2, 7 - 2, 7 * 2, 7 / 2)
yaz(10 / 2, 7 // 2, 7 % 2, 2 ** 10)
yaz(-7 // 2, -2 ** 2, 2 ** 100)
```

```çıktı
9 5 14 3.5
5 3 1 1024
-4 -4 1267650600228229401496703205376
```

**Okul matematiği gibi:** Ondalıklı sayılar ikili kayan nokta değil, ondalık olarak tutulur; bu yüzden `0.1 + 0.2` tam olarak `0.3` eder. Hesap 28 anlamlı basamakla yapılır, ekrana en çok 15 anlamlı basamak yazılır. Tam sayıların büyüklük sınırı yoktur. Uzun sayılar okunaklı olsun diye rakamlar alt çizgiyle gruplanabilir.

```petek
yaz(0.1 + 0.2, 0.1 + 0.2 == 0.3)
yaz(1 / 3)
nüfus = 85_000_000
yaz(nüfus * 2)
```

```çıktı
0.3 doğru
0.333333333333333
170000000
```

Ondalık ayırıcı noktadır; `3,14` yazarsan Petek seni uyarır. Metinden sayıya çevirirken ise `sayı("3,5")` kabul edilir.

**Yuvarlama ve matematik işlevleri.** `yuvarla` okulda öğretildiği gibi yarımları yukarı yuvarlar:

```petek
yaz(yuvarla(2.5), yuvarla(-2.5), yuvarla(3.14159, 2))
yaz(taban(2.7), tavan(2.1), mutlak(-3), karekök(16), karekök(2))
yaz(sinüs(30), kosinüs(60), PI)
```

```çıktı
3 -3 3.14
2 3 3 4 1.4142135623731
0.5 0.5 3.14159265358979
```

Açı alan işlevler (`sinüs`, `kosinüs`, `tanjant`) dereceyle çalışır; tersleri de (`arksinüs`, `arkkosinüs`, `arktanjant`) açıyı derece olarak verir. İki nokta arasındaki yön için `arktanjant(dikey, yatay)` yazılır: `arktanjant(1, -1)` `135`'tir. Logaritma için `logaritma(1000)` (10 tabanında), `logaritma(8, 2)` ve `ln(x)`, eˣ için `üstel(x)` kullanılır.

Büyük veya çok küçük sayılar **bilimsel gösterimle** (`1e3`, `2.5e-3`, `1E+5`) yazılabilir; değerler yine 28 basamaklı ondalık olarak saklanır:

```petek
yaz(1e3 + 1, 2.5e-3, 1E+5, 1_000e-2, 1e3 == 1000)
```

```çıktı
1001 0.0025 100000 10 doğru
```

**Kesirler** kesin hesaplanır ve kendiliğinden sadeleşir. Değeri tam sayıya eşit olan bir kesir de kesir olarak kalır: `kesir(4, 2)` ekrana `2` yazar ve `2`'ye eşittir ama türü `kesir`dir. Ondalık değeri için `sayı(k)` kullanılır.

```petek
k = kesir(1, 3) + kesir(1, 6)
yaz(k, pay(k), payda(k))
yaz(kesir(3, 4) * 2, sayı(kesir(1, 4)), kesir(4, 2) == 2)
```

```çıktı
1/2 1 2
3/2 0.25 doğru
```

**Türkçe okunuş.** `sayı_okunuşu` bir sayının okunuşunu metin olarak verir (ekrana yazmaz; eş anlamlısı `sayı_yaz`), `yazıdan_sayı` (ya da `sayı`) okunuştan sayıya çevirir:

```petek
yaz(sayı_okunuşu(1453))
yaz(sayı_okunuşu(3.14))
yaz(yazıdan_sayı("eksi bin iki yüz beş"), sayı("kırk iki"))
```

```çıktı
bin dört yüz elli üç
üç tam yüzde on dört
-1205 42
```

## 5. Karşılaştırma ve mantık

Karşılaştırma işleçleri `==`, `!=`, `<`, `<=`, `>`, `>=`; mantık işleçleri `ve`, `veya`, `değil`. Karşılaştırmalar matematikteki gibi zincirlenebilir: `0 < x < 10`, `0 < x ve x < 10` demektir.

```petek
x = 7
yaz(x > 5 ve x < 10, x == 3 veya x == 7, değil (x > 5))
yaz(0 < x < 10, 1 < x < 5)
yaz(1 == "1", 1 == 1.0, [1, 2] == [1, 2])
```

```çıktı
doğru doğru yanlış
doğru yanlış
yanlış doğru doğru
```

`değil` bir ifadenin arkasına da yazılabilir; Türkçe cümle gibi okunur:

```petek
hazır = yanlış
eğer hazır değil ise
    yaz("Henüz hazır değil.")
```

```çıktı
Henüz hazır değil.
```

Bir değerin bir listede, kümede, sözlükte ya da metinde bulunup bulunmadığı `içinde` ile sorulur. Liste yerinde de yazılabilir; `[`'den önce bir boşluk bırak, yoksa indeks sanılır:

```petek
renk = "sarı"
eğer renk ["sarı", "turuncu"] içinde ise
    yaz("Sıcak renk.")
yaz("e" "petek" içinde, 7 [1, 2, 3] içinde değil)
```

```çıktı
Sıcak renk.
doğru doğru
```

Metinler Türk alfabesinin sırasıyla karşılaştırılır (`c` < `ç`, `ı` < `i`); büyük/küçük harf sırayı değiştirmez:

```petek
yaz("ceviz" < "çilek", "ılık" < "ince")
yaz(sırala(["çilek", "ceviz", "ılgın", "incir", "Zerdali", "armut"]))
```

```çıktı
doğru doğru
["armut", "ceviz", "çilek", "ılgın", "incir", "Zerdali"]
```

## 6. Metinler

Metinler çift (`"..."`) ya da tek (`'...'`) tırnak içine yazılır. Kaçış dizileri: `\n` (yeni satır), `\t` (sekme), `\"`, `\'`, `\\`. Çok satırlı metinler üç tırnakla (`"""..."""` veya `'''...'''`) yazılabilir; satır sonları korunur ve `{...}` ifadeleri aynı biçimde çalışır:

```petek
ad = "Petek"
şiir = """Birinci satır
İkinci satır: {ad}"""
yaz(şiir)
```

```çıktı
Birinci satır
İkinci satır: Petek
```

**Metin içi ifade:** Tırnağın içindeki `{...}` bölümü hesaplanıp metne yerleştirilir. Süslü parantezin kendisini yazmak için `{{` `}}` ya da `\{` `\}` kullanılır.

```petek
ad = "Ece"
yaş = 11
yaz("Merhaba {ad}! Seneye {yaş + 1} yaşında olacaksın.")
yaz("{{ad}} yazısı aynen görünür, \{bu\} da.")
```

```çıktı
Merhaba Ece! Seneye 12 yaşında olacaksın.
{ad} yazısı aynen görünür, {bu} da.
```

`{...}` bölümünün içinde metni saran tırnak kullanılamaz: aynı tırnak metni orada bitirir. İçerideki metni öteki tırnakla yaz:

```petek
not = 72
yaz("Sonuç: {not >= 50 ise 'geçti' yoksa 'kaldı'}")
```

```çıktı
Sonuç: geçti
```

`+` iki metni birleştirir, iki sayıyı toplar; ikisini karıştırmaz. Sayıyı metne katmak için ya metin içi ifade ya da `metin(...)` kullan, metindeki sayıyla hesap yapmak için `sayı(...)`; yanlış kullanımda Petek ne yapman gerektiğini söyler:

```petek
yaş = 12
yaz("Yaş: " + yaş)
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 2, Sütun 13
  Metin ile sayı doğrudan toplanamaz.
  2 | yaz("Yaş: " + yaş)
                  ^
  🍯 Petek İpucu: Birleştirmek için metin(...) kullan ya da değeri metnin içine yaz: "Yaş: {yaş}"; toplamak için metni sayı(...) ile çevir.
```

**Türkçe ek uyumu.** `{ifade:ek}` ya da `ek(değer, "ek")` biçimiyle ek, ünlü uyumuna, ünsüz sertleşmesine ve kaynaştırma harflerine göre doğru biçimde eklenir. Özel adlarda, sayılarda ve kısaltmalarda kesme işareti kendiliğinden konur; küçük harfli sözcüklerde ünsüz yumuşaması (`kitap` → `kitabı`) ve sık geçen sözcüklerde ünlü düşmesi (`şehir` → `şehre`) yapılır.

```petek
şehir = "Ankara"
yaz("{şehir:de} yaşıyorum, {şehir:den} geldim, {şehir:e} dönüyorum.")
n = 5
yaz("{n:den} büyük, {10:a} kadar, {3.5:ten} fazla")
yaz(ek("kitap", "i"), ek("elma", "den"), ek("Ahmet", "e"), ek("çiçek", "ler"), ek(kesir(3, 4), "i"))
yaz("{2:inci}", "{3:şer}", ek("dört", "üncü"), ek("Ankara", "lı"), ek(2, "li"), ek("tuz", "suz"))
yaz(ek("top", "a"), ek("şehir", "e"), ek("Ahmet", "ler"), ek("TDK", "e"), ek("ABD", "li"), ek("NATO", "ya"))
```

```çıktı
Ankara'da yaşıyorum, Ankara'dan geldim, Ankara'ya dönüyorum.
5'ten büyük, 10'a kadar, 3.5'ten fazla
kitabı elmadan Ahmet'e çiçekler 3/4'ü
2'nci 3'er dördüncü Ankaralı 2'li tuzsuz
topa şehre Ahmetler TDK'ye ABD'li NATO'ya
```

Ek adları: `den` (ayrılma: -den/-dan/-ten/-tan), `de` (bulunma), `e` (yönelme: -e/-a/-ye/-ya), `i` (belirtme), `in` (ilgi), `le` (vasıta), `ler` (çoğul), `inci` (sıra: -inci/-nci), `şer` (üleştirme: -er/-şer), `li` (nitelik: -li/-lı/-lu/-lü), `siz` (yokluk: -siz/-sız/-suz/-süz). Sayılarda ek, sayının okunuşuna göre seçilir (`5'ten`, `10'a`, `2'nci`, `6'şar`); `li` ve `siz` yapım eki olduğundan özel adlarda kesme almaz (`Ankaralı`), çokluk eki de almaz (`Ahmetler`); sayılarda ve kısaltmalarda her ek kesmeyle ayrılır (`2'li`, `ABD'li`).

Kurallar sözlüksüz çalışır; Türkçenin kuralları ve elle seçilmiş istisna listeleriyle:

- **Ünsüz yumuşaması:** çok heceli sözcüklerde varsayılan (`ağaç` → `ağacı`, `kanat` → `kanadı`); tek hecelilerde yalnız yumuşayanlar listesindekilerde (`kap` → `kabı`, `renk` → `rengi`), ötekiler olduğu gibi kalır (`top` → `topu`, `park` → `parkı`). Sert ünsüzden sonra (`turist` → `turisti`), `-iyet`/`-iyat` ile bitenlerde (`cumhuriyet` → `cumhuriyeti`) ve listedeki alıntılarda (`bilet`, `internet`, `ittifak`) yumuşama olmaz.
- **Ünlü düşmesi:** listedeki sık sözcüklerde, ünlüyle başlayan çekim ekinden önce (`isim` → `ismi`, `burun` → `burnu`, `kayıt` → `kaydı`).
- **Kısaltmalar:** büyük harfli kısaltma ünlüsüzse, iki harfliyse ya da Türkçe bir sözcük gibi bitmiyorsa harf harf okunur ve ek son harfin adına uyar (`TDK'ye`, `AB'nin`, `ABD'de`); ötekiler sözcük gibi okunur (`NATO'ya`, `TÜBİTAK'a`).
- **Sınırlar:** listede olmayan sözcükte ünlü düşmesi yapılmaz, ünsüz ikizleşmesi (`hak` → `hakkı`, `his` → `hissi`) hiç yapılmaz; alıntı sözcüklerin bir kısmında yumuşama ya da ünlü uyumu yanlış çıkabilir. Kurum adları özel ad sayılır ve kesme alır (`Müze Müdürlüğü'nün`; TDK'ye göre `Müze Müdürlüğünün`). Böyle sözcüklerde çekimli biçimi doğrudan yaz (`"hakkı"`).

**İndeks, dilim ve yardımcılar.** Metinler de listeler gibi 0'dan başlayan indeksle okunur ve dilimlenir ([Listeler](#7-listeler)). Büyük/küçük harf dönüşümleri Türkçe kurallara uyar (`i` → `İ`, `ı` → `I`).

```petek
söz = "Bal peteği"
yaz(uzunluk(söz), söz[0], söz[-1], söz[0:3], ters("kovan"))
yaz(büyük_harf("ışık istanbul"), küçük_harf("İZMİR IĞDIR"))
yaz(böl("elma,armut,erik", ","), birleştir(["a", "b", "c"], "-"))
yaz(değiştir("bal kabağı", "bal", "su"), "[" + kırp("  arı  ") + "]", "ab" * 3)
yaz(başlar_mı("petek", "pe"), biter_mi("petek", "ek"), içerir_mi("petek", "te"))
```

```çıktı
10 B i Bal navok
IŞIK İSTANBUL izmir ığdır
["elma", "armut", "erik"] a-b-c
su kabağı [arı] ababab
doğru doğru doğru
```

**Biçimleme.** `biçimle(değer, basamak: n, genişlik: n, hizala: "sol"|"sağ"|"orta")` sabit ondalıklı ve hizalı çıktı verir; tablolar için idealdir. Sayılar varsayılan olarak sağa, metinler sola yaslanır.

```petek
fiyatlar = {"Çiçek balı": 240, "Kestane balı": 385.5, "Polen": 90.25}
fiyatlar içinden her ürün, fiyat için
    yaz(biçimle(ürün, genişlik: 14) + biçimle(fiyat, basamak: 2, genişlik: 8) + " TL")
```

```çıktı
Çiçek balı      240.00 TL
Kestane balı    385.50 TL
Polen            90.25 TL
```

## 7. Listeler

Liste (dizi) köşeli parantezle kurulur. **İndeksler 0'dan başlar:** `l[0]` ilk eleman, `l[-1]` son elemandır. Sınır dışına çıkınca Petek geçerli aralığı söyler.

```petek
meyveler = ["elma", "armut", "erik"]
yaz(meyveler[0], meyveler[-1], uzunluk(meyveler))
meyveler[1] = "kiraz"
yaz(meyveler)
yaz("erik" meyveler içinde, "muz" meyveler içinde değil)
yaz(meyveler[3])
```

```çıktı
elma erik 3
["elma", "kiraz", "erik"]
doğru doğru
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 6, Sütun 13
  İndeks sınırların dışında: 3
  6 | yaz(meyveler[3])
                  ^
  🍯 Petek İpucu: Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3).
```

**Dilim** `l[baş:bitiş:adım]` yeni bir liste verir. Başlangıç dahil, **bitiş hariçtir**; uçlar boş bırakılabilir.

```petek
m = [10, 20, 30, 40, 50]
yaz(m[1:4], m[:2], m[2:], m[-3:])
yaz(m[1:-1], m[::2], m[::-1])
```

```çıktı
[20, 30, 40] [10, 20] [30, 40, 50] [30, 40, 50]
[20, 30, 40] [10, 30, 50] [50, 40, 30, 20, 10]
```

**Ekleme ve çıkarma.** `ekle` listeyi yerinde değiştirir; `ekli` listeye dokunmadan eklenmiş bir kopya verir. `çıkar(l)` son elemanı, `çıkar(l, i)` `i` konumundaki elemanı çıkarıp döndürür.

```petek
l = [3, 1, 2]
yaz(ekli(l, 9), l)
ekle(l, 4)
yaz(l)
yaz(çıkar(l), çıkar(l, 0), l)
```

```çıktı
[3, 1, 2, 9] [3, 1, 2]
[3, 1, 2, 4]
4 3 [1, 2]
```

**Saf ve yerinde işlevler.** Türkçedeki çatı ayrımı dile yansır: yalın fiil (`sırala`, `ters`, `süz`, `tekil`) yeni bir liste döndürür, özgün listeye dokunmaz; dönüşlü/edilgen biçim (`sıralan`, `terslen`, `süzül`, `tekilleş`) listeyi yerinde değiştirir.

```petek
notlar = [72, 95, 58]
yaz(sırala(notlar), notlar)
sıralan(notlar)
yaz(notlar)
```

```çıktı
[58, 72, 95] [72, 95, 58]
[58, 72, 95]
```

**Sık kullanılan liste işlevleri:**

```petek
l = [4, 8, 15, 16, 23, 42]
yaz(toplam(l), ortalama(l), en_büyük(l), en_küçük(l))
yaz(eşle(l, x => x * 2))
yaz(süz(l, x => x % 2 == 0))
yaz(sırala(l, ters: doğru), tekil([1, 2, 2, 3, 1]))
yaz(say(l, x => x > 10), hepsi_mi(l, x => x > 0), herhangi_mi(l, x => x > 40))
```

```çıktı
108 18 42 4
[8, 16, 30, 32, 46, 84]
[4, 8, 16, 42]
[42, 23, 16, 15, 8, 4] [1, 2, 3]
4 doğru doğru
```

**Aralıklar.** `a .. b` iki ucu da dahil bir sayı listesi üretir; `ikişer` ya da `aralık(baş, bitiş, adım)` ile adım verilir. Aralık zaten bir liste olduğu için köşeli paranteze alınmaz: `[1 .. 5]`, tek öğesi `1 .. 5` listesi olan bir listedir.

```petek
yaz(1 .. 5, 1 .. 9 ikişer, aralık(10, 1, -3), ters(1 .. 4))
```

```çıktı
[1, 2, 3, 4, 5] [1, 3, 5, 7, 9] [10, 7, 4, 1] [4, 3, 2, 1]
```

**Küme kurucu** (liste üreteci) bir listeyi tek satırda üretir; iki yazımı vardır:

```petek
yaz([x ** 2 her x için 1 .. 5 arası])
yaz([x * 10 her x için [1, 2, 3] içinde eğer x > 1])
sayılar = [3, -1, 4]
yaz([sayılar içindeki her x için eğer x > 0 ise x * 10])
```

```çıktı
[1, 4, 9, 16, 25]
[20, 30]
[30, 40]
```

Öğenin sırası da gerekiyorsa döngüdeki gibi iki ad yazılır: `her i, x`. Sözlükte bunlar anahtar ve değerdir:

```petek
meyveler = ["elma", "armut", "kiraz"]
yaz(["{i + 1}. {x}" her i, x için meyveler])
yaz({x: i her i, x için meyveler eğer i > 0})
yaz([k her k, v için {"Ali": 85, "Ece": 40} eğer v >= 50])
```

```çıktı
["1. elma", "2. armut", "3. kiraz"]
{"armut": 1, "kiraz": 2}
["Ali"]
```

Petek'te liste çarpımı yoktur; aynı değerle dolu bir liste için küme kurucu kullanılır. Yanlış yazarsan doğrusunu önerir:

```petek
sıfırlar = [0] * 3
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 1, Sütun 16
  'dizi' ile 'sayı' çarpılamaz.
  1 | sıfırlar = [0] * 3
                     ^
  🍯 Petek İpucu: Petek'te liste çarpımı yoktur. Aynı değerle dolu liste için küme kurucu kullan: [0 her i için 1 .. 3 içinde] (her eleman ayrı üretilir); listeleri art arda eklemek için '+' kullan.
```

## 8. Sözlükler

Sözlük, anahtar → değer çiftlerini tutar ve ekleme sırasını korur. Değerlere `s["anahtar"]` ile erişilir.

```petek
kovan = {"ad": "Kaçkar", "arı": 1200}
kovan["arı"] += 300
kovan["bal"] = 45
yaz(kovan)
yaz(kovan["arı"], "bal" kovan içinde, uzunluk(kovan))
yaz(anahtarlar(kovan), değerler(kovan))
yaz(çıkar(kovan, "bal"), kovan)
```

```çıktı
{"ad": "Kaçkar", "arı": 1500, "bal": 45}
1500 doğru 3
["ad", "arı", "bal"] ["Kaçkar", 1500, 45]
45 {"ad": "Kaçkar", "arı": 1500}
```

Sözlükte dolaşmak için anahtar ve değer birlikte alınabilir:

```petek
stok = {"çiçek balı": 24, "kestane balı": 12}
stok içinden her çeşit, kavanoz için
    yaz("{çeşit}: {kavanoz} kavanoz")
```

```çıktı
çiçek balı: 24 kavanoz
kestane balı: 12 kavanoz
```

Olmayan bir anahtarı hata almadan varsayılan değerle okumak için `al(sözlük, anahtar, varsayılan)` (veya `s.al(anahtar, varsayılan)`) kullanılır; **sözlük kurucu** ile tek satırda sözlük üretilebilir:

```petek
notlar = {"Ali": 85, "Ece": boş}
yaz(al(notlar, "Ali", 0), al(notlar, "Can", 0), al(notlar, "Can"), notlar.al("Ece", 50))
kareler = {k: k * k her k için 1 .. 4 arası}
tekler = {1 .. 5 arası her k için eğer k % 2 == 1 ise k: k * 10}
yaz(kareler, tekler)
```

```çıktı
85 0 boş boş
{1: 1, 2: 4, 3: 9, 4: 16} {1: 10, 3: 30, 5: 50}
```

Doğrudan `s["anahtar"]` ile olmayan bir anahtar okunursa Petek var olan anahtarları gösterir. Sözlükte nokta erişimi (`kovan.ad`) yoktur; nokta yalnız kalıp alanları, metotlar ve modüller içindir.

```petek
kovan = {"ad": "Kaçkar", "arı": 1200}
yaz(kovan["bal"])
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 2, Sütun 10
  Sözlükte 'bal' anahtarı bulunamadı.
  2 | yaz(kovan["bal"])
               ^
  🍯 Petek İpucu: Mevcut anahtarlar: ["ad", "arı"]
```

## 9. Kümeler

Küme, her elemanı bir kez tutar ve ekleme sırasını korur. Boş küme `küme()` ile kurulur (`{}` boş sözlüktür).

```petek
A = {1, 2, 3}
B = küme([3, 4, 4])
yaz(B, birleşim(A, B), kesişim(A, B), fark(A, B))
yaz(2 içinde A, alt_küme_mi({1, 2}, A), küme())
yaz({x % 3 her x için 1 .. 10 arası})
```

```çıktı
{3, 4} {1, 2, 3, 4} {3} {1, 2}
doğru doğru küme()
{1, 2, 0}
```

## 10. Koşullar

```petek
not = 75
eğer not >= 85 ise
    yaz("Pekiyi")
değilse eğer not >= 70 ise
    yaz("İyi")
değilse
    yaz("Çalışmaya devam")
```

```çıktı
İyi
```

- `değilse eğer` yerine `yoksa eğer`, `değilse` yerine `yoksa` da yazılabilir.
- `eğer` sözcüğü atlanabilir: `not >= 50 ise`.
- Gövde tek deyimse aynı satıra yazılabilir; döngülerde kısa koruyucu olarak kullanışlıdır: `i == 3 ise devam`, `hata_var ise kır`.
- `koşul değilse`, `koşul değil ise` demektir. Koşulsuz yazılan `değilse` ise üstteki koşulun öteki dalıdır.

```petek
puanlar = {"Ece": 85, "Can": 40}
"Ali" puanlar içinde değilse
    yaz("Ali'nin puanı yok.")
hazır = yanlış
hazır değilse yaz("Bekle.")
```

```çıktı
Ali'nin puanı yok.
Bekle.
```

**Değer üreten koşul** bir değeri tek satırda seçer. **`boşsa`**, solundaki değer `boş` ise sağındakini verir:

```petek
puan = 64
durum = puan >= 50 ise "Geçti" yoksa "Kaldı"
yaz(durum)
takma_ad = boş
yaz(takma_ad boşsa "isimsiz")
```

```çıktı
Geçti
isimsiz
```

## 11. Seçim: `değerine göre`

Uzun `eğer` zincirleri yerine bir değeri durumlarla karşılaştırır. Bir durum birden çok değer (`"a", "b" ise`) ya da iki ucu dahil bir aralık (`85 .. 100 ise`) olabilir; hiçbiri tutmazsa `değilse` çalışır.

```petek
hava = "rüzgarlı"
hava değerine göre
    "güneşli" ise yaz("Arılar bal toplamaya çıktı.")
    "yağmurlu", "rüzgarlı" ise yaz("Arılar kovanda kalıyor.")
    değilse yaz("Hava gözleniyor.")
```

```çıktı
Arılar kovanda kalıyor.
```

Seçim bir değer de üretebilir; bu biçimde `değilse` zorunludur. `seç x:` aynı şeyin kısa yazımıdır.

```petek
puan = 72
harf = puan değerine göre:
    85 .. 100 ise "Pekiyi"
    70 .. 84 ise "İyi"
    değilse "Geçer"
yaz(harf)
kısa = seç puan:
    90 .. 100 ise "AA"
    değilse "BB"
yaz(kısa)
```

```çıktı
İyi
BB
```

## 12. Döngüler

**Sayarak:** `a .. b arası her i için` (iki uç dahil). Adım `arası`'ndan sonra yazılır.

```petek
1 .. 3 arası her i için
    yaz("{i}. tur")
0 .. 10 arası 5 adım her i için
    yaz(i)
```

```çıktı
1. tur
2. tur
3. tur
0
5
10
```

Geri saymak için `aralık(10, 1, -1)` ya da `ters(1 .. 10)` kullan; `10 .. 1` boş bir aralıktır ve Petek bunu uyarır.

**Bir listede dolaşmak:** İki yazım da aynıdır. İki ad verilirse ilki sıra numarasıdır (0'dan başlar).

```petek
çiçekler = ["lavanta", "kekik", "akasya"]
her çiçek içinde çiçekler
    yaz(çiçek)
çiçekler içinden her sıra, çiçek için
    yaz("{sıra + 1}. durak: {çiçek}")
```

```çıktı
lavanta
kekik
akasya
1. durak: lavanta
2. durak: kekik
3. durak: akasya
```

**Öğeyi parçalarına ayırmak:** Listenin öğeleri de listeyse döngü değişkeni yerine `(x, y)` yaz; her öğe bu adlara bölünür. Ad sayısı öğenin uzunluğuna uymalıdır, uymazsa Petek hata verir.

```petek
noktalar = [[3, 4], [6, 8]]
her (x, y) içinde noktalar
    yaz("x = {x}, y = {y}")
noktalar içinden her sıra, (x, y) için
    yaz("{sıra + 1}. nokta: {x + y}")
```

```çıktı
x = 3, y = 4
x = 6, y = 8
1. nokta: 7
2. nokta: 14
```

**Tekrar, koşullu döngüler:**

```petek
3 kez tekrarla
    yaz("vız")

geri = 3
geri > 0 iken
    yaz("Geri sayım:", geri)
    geri -= 1

enerji = 0
enerji >= 100 olana kadar tekrarla
    enerji += 40
yaz("Enerji:", enerji)
```

```çıktı
vız
vız
vız
Geri sayım: 3
Geri sayım: 2
Geri sayım: 1
Enerji: 120
```

| Yazım | Ne zaman |
|---|---|
| `N kez tekrarla` | Sayaç gerekmeyen sabit sayıda tekrar |
| `koşul iken` | Koşul doğru olduğu sürece |
| `koşul olana kadar tekrarla` | Koşul doğru olana kadar (önce koşula bakılır) |
| `sürekli tekrarla` | Yalnız `kır`, `döndür` ya da bir hatayla biten döngü |

`kır` döngüden çıkar, `devam` sonraki tura geçer:

```petek
sayaç = 0
sürekli tekrarla
    sayaç += 1
    sayaç % 2 == 0 ise devam
    sayaç > 7 ise kır
    yaz(sayaç)
```

```çıktı
1
3
5
7
```

## 13. İşlevler

```petek
işlev alan(en, boy)
    döndür en * boy

işlev kare(x) = x * x

yaz(alan(3, 4), kare(9))
```

```çıktı
12 81
```

`döndür` yerine `ver`, `işlev` yerine `görev`, `eylem` ya da `işlem` da yazılabilir.

**Varsayılan değerler ve adlı argümanlar.** Varsayılan değer her çağrıda yeniden hesaplanır. Argümanlar parametre adıyla verilebilir (`ad: değer`); adın Türkçe harfsiz yazımı da tanınır.

```petek
işlev selamla(isim, ünvan = "Arıcı")
    yaz(ünvan, isim)

selamla("Ahmet")
selamla("Ayşe", ünvan: "Mühendis")
selamla(isim: "Mehmet", unvan: "Doktor")
```

```çıktı
Arıcı Ahmet
Mühendis Ayşe
Doktor Mehmet
```

**Kısa işlevler** `=>` ile ad vermeden yazılır ve bir değere atanabilir ya da başka işleve verilebilir. İç içe işlevler dış değişkenleri hatırlar (kapanış):

```petek
topla = (a, b) => a + b
yaz(topla(2, 3))

işlev sayaç_yap()
    değişken n = 0
    işlev artır()
        n += 1
        döndür n
    döndür artır

say = sayaç_yap()
say()
say()
yaz(say())
```

```çıktı
5
3
```

İşlev de bir değerdir: listede ya da sözlükte durabilir ve oradan çağrılabilir. Uzun bir `eğer` zinciri yerine bir işlem tablosu yazılabilir:

```petek
işlemler = {"topla": (a, b) => a + b, "çarp": (a, b) => a * b}
her ad, işlem içinde işlemler
    yaz(ad, işlem(6, 7))
```

```çıktı
topla 13
çarp 42
```

**Kapsam kuralı.** İşlevin içinde, dışarıda tanımlı bir değişkene `=` ile atama yapmak dıştaki değişkeni değiştirir; Petek bunu bir uyarıyla bildirir. Yalnızca işlevin içinde kullanılacak yeni bir değişken için `değişken x = ...` yaz.

```petek
x = 1
işlev dışı_değiştir()
    x = 5
işlev yerel_kullan()
    değişken x = 99
    döndür x
dışı_değiştir()
yaz(x, yerel_kullan(), x)
```

```çıktı
🐝 [Petek Uyarısı] program.bal - Satır 3
  'x' işlevin dışında tanımlı; bu atama dıştaki değişkeni değiştiriyor.
  🍯 Petek İpucu: Yalnızca işlevin içinde kullanılacak yeni bir değişken için 'değişken x = ...' yaz.
5 99 5
```

Yerleşik işlevlerin adları bu kurala girmez, çünkü onlar senin değişkenin değildir. İşlevin içinde `toplam = ...` yazmak işlevin kendi değişkenini oluşturur: uyarı çıkmaz, yerleşik `toplam` işlevin dışında çalışmayı sürdürür. Programın başında `toplam = 0` yazdıysan `toplam` artık senin değişkenindir ve kural ona da uygulanır.

```petek
işlev ortalama_bul(l)
    toplam = toplam(l)
    döndür toplam / uzunluk(l)

yaz(ortalama_bul([4, 8]), toplam([1, 2]))
```

```çıktı
6 3
```

**Özyineleme** desteklenir; durma koşulu unutulursa Petek programı açıklayıcı bir iletiyle durdurur:

```petek
işlev faktöriyel(n)
    eğer n <= 1 ise
        döndür 1
    döndür n * faktöriyel(n - 1)
yaz(faktöriyel(20))
```

```çıktı
2432902008176640000
```

**Nokta ile çağrı.** `x.işlev(a)` yazımı `işlev(x, a)` demektir; bu yüzden yerleşik işlevler de nesne metodu gibi çağrılabilir:

```petek
l = [5, 1, 4]
yaz(l.uzunluk(), l.sırala(), 17.asal_mı(), "bal".büyük_harf())
```

```çıktı
3 [1, 4, 5] doğru BAL
```

## 14. Boru hattı ve zincirleme çağrı

`->` (ya da `|>`) solundaki değeri sağındaki işleve verir; veri işlevden işleve akar. Argümanlı bir çağrıda soldaki değer ilk argüman olur; başka bir yere koymak için `_` yer tutucusu kullanılır.

```petek
işlev iki_katı(x) = x * 2
işlev eksilt(a, b) = a - b

10 -> iki_katı -> yaz
[45, 90, 72, 30, 88] -> süz(n => n >= 50) -> sırala(ters: doğru) -> yaz
yaz(10 -> eksilt(3), 10 -> eksilt(3, _))
```

```çıktı
20
[90, 88, 72]
7 -7
```

**Noktayla çağrı.** `f(x, a)` çağrısı `x.f(a)` biçiminde de yazılabilir: noktadan önceki değer işlevin ilk argümanı olur. Yerleşiklerle de kendi işlevlerinle de çalışır, çağrılar arka arkaya eklenebilir.

```petek
işlev iki_katı(x) = x * 2

yaz([3, 1, 2].sırala().ters(), 5.iki_katı())
```

```çıktı
[3, 2, 1] 10
```

Parantez unutulursa ya da ad İngilizce yazılırsa ipucu doğru yazımı söyler; `l.append(4)` için de "Petek'te `append` yerine `ekle` kullanılır." der.

```petek
l = [3, 1, 2]
yaz(l.uzunluk)
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 2, Sütun 6
  'dizi' nesnesinde nitelik erişimi yapılamaz.
  2 | yaz(l.uzunluk)
           ^
  🍯 Petek İpucu: 'uzunluk' bir işlev: noktadan sonra parantezle çağrılır, '.uzunluk()'.
```

**Çağrı engelleme eki.** Bir çağrının kapanış parantezine bitişik `ma(koşul)` ya da `me(koşul)` yazılırsa koşul doğruyken çağrı hiç yapılmaz (argümanlar da hesaplanmaz) ve sonuç `boş` olur. Türkçedeki olumsuzluk ekinden esinlenir: "bildir**me**".

```petek
işlev bildir(ileti)
    yaz("Bildirim:", ileti)

sessiz = doğru
bildir("bu yazılmaz")me(sessiz)
bildir("bu yazılır")me(yanlış)
```

```çıktı
Bildirim: bu yazılır
```

**Akış sürdürme (`)ıp`) ve sonuç zincirleme (`)ince(...)`) ekleri.** Çağrı sonuna boşluksuz `)ıp` eklendiğinde (biçim adın son ünlüsüne uyar: `ıp`/`ip`/`up`/`üp`, ünlüyle biten adlarda `yıp`/`yip`/`yup`/`yüp`; örneğin `sırala(l)yıp`, `ekle(x)yip`, `kur()up`) alıcı veya ilk konumsal argüman bir kez hesaplanır, çağrı yan etkisi için çalıştırılır ve o ilk değer geri döndürülür. `)ince(işleyici)` (`ınca`/`unca`/`ünce`/`yınca`...) eklendiğinde ise çağrı sonucu `boş` ise işleyici hiç çalışmadan `boş` döner, `boş` değilse `işleyici(sonuç)` çağrılır. Aynı tek çağrıya birden fazla çağrı sonu eki bağlanamaz; ek adları anahtar kelime değildir.

```petek
liste = [1, 2].ekle(3)yip.ekle(4)yip
yaz(liste)

işlev kullanıcı_bul(id)
    eğer id == 1 ise
        döndür "Ada"
    döndür boş

işlev selamla(ad) = "Merhaba " + ad
yaz(kullanıcı_bul(1)unca(selamla), kullanıcı_bul(9)unca(selamla) boşsa "Yok")
```

```çıktı
[1, 2, 3, 4]
Merhaba Ada Yok
```

**Ölçüt ve alan ortaklığı çağrısı (`<ad>_daş`).** Bir işlev veya kalıp alanı adının sonuna `_daş` (`_deş`, `_taş`, `_teş`) eklenerek verilen adayların o ölçüt veya alan bakımından eşit olup olmadığı soldan sağa kısa devreyle sınanır. Aynı adda doğrudan tanımlı bir işlev veya metot varsa her zaman doğrudan tanım çalışır (`arkadaş`, `yoldaş` gibi adlar etkilenmez).

```petek
kalıp Kutu:
    ton = ""

k1 = Kutu("mavi")
k2 = Kutu("mavi")
k3 = Kutu("yeşil")
yaz(k1.ton_daş(k2), k1.ton_daş(k2, k3))
yaz(uzunluk_daş("elma", "erik", "ayva"), yuvarla_daş(1.234, 1.231, basamak: 2))
```

```çıktı
doğru yanlış
doğru doğru
```

## 15. Kalıplar (nesneler)

`kalıp` (ya da eş anlamlısı `hücre`) kendi veri türünü tanımlar: alanlar varsayılan değerleriyle yazılır, işlevler (metotlar) nesneye `bu` ile erişir.

```petek
kalıp Kovan:
    ad = "Bilinmeyen"
    bal = 0

    işlev bal_ekle(miktar)
        bu.bal += miktar
        döndür bu.bal

    işlev rapor()
        döndür "{bu.ad} kovanında {bu.bal} kg bal var."

k = Kovan("Kaçkar", 120)
k.bal_ekle(30)
yaz(k.rapor())
yaz(k, tür(k))
yaz(Kovan(bal: 5).rapor())
```

```çıktı
Kaçkar kovanında 150 kg bal var.
Kovan(ad="Kaçkar", bal=150) hücre<Kovan>
Bilinmeyen kovanında 5 kg bal var.
```

- Kurucu yazılmazsa alanlar tanım sırasıyla kurucu parametresi olur; konumla ya da adla verilebilir, verilmeyen alan varsayılan değerinde kalır.
- Özel bir kurucu gerekiyorsa `kur` (ya da `başlat`) adlı bir işlev tanımlanır. Bir kalıbın tek kurucusu olur; ikisini birlikte yazmak hata verir.
- Metodun içinde alanlara ve öteki metotlara `bu.` ile erişilir (`bu.bal`). `bu.` unutulursa `bal` tanımsız bir addır; ipucu doğru yazımı gösterir.
- `bu` yerine `kendisi` de yazılabilir; parametre listesine `bu` yazmak isteğe bağlıdır.
- Nesne oluştururken `yeni` gibi bir sözcük yazılmaz: `k = Kovan()`.
- Alanın başlangıç değeri kendinden önceki alanları okuyabilir (`alan = bu.en * bu.boy`). Değer nesne oluşurken bir kez hesaplanır; kurucuya verilen değerler alanlara bundan sonra yazılır. Sonradan da güncel kalması gereken bir değer için metot yaz.
- Kalıtım yoktur: bir kalıp başka bir kalıptan türetilemez (`kalıp Kedi(Hayvan):` hata verir). Başka bir kalıbın parçası gerekiyorsa onu alan olarak ekle: `hayvan = Hayvan()`.
- **Yapısal eşitlik:** Aynı kalıptan iki örnek tüm alanları eşitse `==` ile eşit sayılır (`Kovan("A", 10) == Kovan("A", 10)` → `doğru`). Değiştirilebilir oldukları için sözlük anahtarı ya da küme elemanı yapılamazlar.

```petek
kalıp Nokta:
    x = 0
    y = 0

yaz(Nokta(1, 2) == Nokta(1, 2), Nokta(1, 2) == Nokta(1, 3))
```

```çıktı
doğru yanlış
```

- **Kalıbın kendisi de bir değerdir:** değişkene, listeye ya da sözlüğe konur, işleve verilir; çağrılınca nesne oluşturur.

```petek
kalıp Daire:
    r = 1
    işlev alan()
        döndür 3 * bu.r * bu.r

kalıp Kare:
    en = 1
    işlev alan()
        döndür bu.en * bu.en

biçimler = {"daire": Daire, "kare": Kare}
ş = biçimler["kare"](4)
yaz(ş, ş.alan(), eşle([1, 2], Daire))
```

```çıktı
Kare(en=4) 16 [Daire(r=1), Daire(r=2)]
```

- **Birbirini gösteren nesneler:** Bir nesne başka bir nesnenin alanında durabilir; ikisi birbirini de gösterebilir: komşu şehirler, üstünü bilen bir ağaç düğümü, çift bağlı liste. `==`, `içinde` ve `kopya` böyle nesnelerde de çalışır. `yaz`, yazmakta olduğu nesneyle yeniden karşılaşınca onu ilk alanıyla kısaltır.

```petek
kalıp Şehir:
    ad = ""
    komşular = []

ankara = Şehir("Ankara")
konya = Şehir("Konya")
ankara.komşular.ekle(konya)
konya.komşular.ekle(ankara)
yaz(ankara konya.komşular içinde)
yaz(ankara)
```

```çıktı
doğru
Şehir(ad="Ankara", komşular=[Şehir(ad="Konya", komşular=[Şehir(ad="Ankara", ...)])])
```

```petek
kalıp Sayaç:
    değer = 0

    işlev kur(başlangıç)
        bu.değer = başlangıç * 10

    işlev artır()
        kendisi.değer += 1

s = Sayaç(2)
s.artır()
yaz(s.değer)
```

```çıktı
21
```

```petek
kalıp Tarla:
    en = 20
    boy = 30
    ilk_alan = bu.en * bu.boy

    işlev alan()
        döndür bu.en * bu.boy

t = Tarla()
t.en = 50
yaz(t.ilk_alan, t.alan())
yaz(Tarla(1, 2).ilk_alan, Tarla(1, 2).alan())
```

```çıktı
600 1500
600 2
```

Farklı kalıplardan nesneler aynı listede durabilir; aynı adlı metotları birlikte kullanılır:

```petek
kalıp Dikdörtgen:
    en = 1
    boy = 1

    işlev alan()
        döndür bu.en * bu.boy

kalıp Kare:
    kenar = 1

    işlev alan()
        döndür bu.kenar * bu.kenar

şekiller = [Dikdörtgen(2, 5), Kare(3)]
her ş içinde şekiller
    yaz(ş.alan())
yaz(toplam(eşle(şekiller, ş => ş.alan())))
```

```çıktı
10
9
19
```

## 16. Hatalar ve hata yakalama

Petek'in hata iletileri dört parçadan oluşur: ne olduğu ve nerede olduğu (dosya, satır, sütun), hatalı satır ve tam yeri gösteren `^` işareti, ve nasıl düzeltileceğine dair **Petek İpucu**. Tanımlanmamış bir ad yazıldığında o noktada görünen adlar (işlevin yerelleri ve parametreleri, küreseller, yerleşikler; değer yerinde `doğru`, `yanlış`, `boş` da) arasından en yakınını önerir:

```petek
sayılar = [3, 8, 5]
yazz(sayılar)
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 2, Sütun 1
  'yazz' adında bir değişken veya işlev tanımlanmamış.
  2 | yazz(sayılar)
      ^
  🍯 Petek İpucu: 'yazz' tanımlı değil. Bunu mu demek istedin: 'yaz'?
```

Bir kalıp örneğinde olmayan bir alana ya da metoda erişildiğinde de kalıbın alanları ve metotları arasından en yakını önerilir:

```petek
kalıp Öğrenci:
    ad = ""
    yaş = 0

ö = Öğrenci("Ece", 12)
yaz(ö.yass)
```

```çıktı
🐝 [Petek Çalışma Zamanı Hatası] program.bal - Satır 6, Sütun 6
  'Öğrenci' nesnesinde 'yass' adında bir özellik veya metot bulunamadı.
  6 | yaz(ö.yass)
           ^
  🍯 Petek İpucu: Bunu mu demek istedin: 'yaş'? Mevcut özellikler: ["ad", "yaş"]
```

**Hata yakalama.** `dene` bloğunda bir hata olursa program durmaz, hemen ardından yazılan `yakala` bloğu çalışır; `yakala` yazılmazsa program başlamaz. `aksilik olursa ad` aynı işin başka bir yazımıdır. `hata_fırlat(ileti)` kendi hatanı oluşturur. Petek'in kendi iç hatası (`Beklenmeyen iç hata (...)` iletisi) yakalanmaz; program durur ki hata gözden kaçmasın ve bildirilebilsin.

```petek
işlev not_gir(n)
    eğer n < 0 veya n > 100 ise
        hata_fırlat("Not 0 ile 100 arasında olmalı")
    döndür n

dene
    not_gir(120)
yakala hata
    yaz("Yakalandı:", hata)

dene
    yaz(1 / 0)
aksilik olursa aksilik
    yaz("Aksilik:", aksilik)
```

```çıktı
Yakalandı: Not 0 ile 100 arasında olmalı
Aksilik: Sıfıra bölme hatası: Bir sayı 0'a bölünemez.
```

Hata değişkeni (`yakala hata` ile `hata`) yalnız kendi bloğunda görünür; dışarıda aynı adlı bir değişken varsa onu ezmez, bloktan sonra o değişken değişmeden kullanılır. Ad yazılmazsa (`yakala`) hata metni yine yalnız blokta görünen `hata` adına bağlanır.

```petek
hata = "önceki değer"
dene
    yaz(1 / 0)
yakala hata
    yaz("Blokta:", hata)
yaz("Bloktan sonra:", hata)
```

```çıktı
Blokta: Sıfıra bölme hatası: Bir sayı 0'a bölünemez.
Bloktan sonra: önceki değer
```

**Tek satır hata ele alma (`olmazsa`).** Kısa kurtarma işlemleri için `dene/yakala` bloğu açmadan `ifade olmazsa varsayılan`, `ifade olmazsa h => kurtarma` veya işlev içinde `ifade olmazsa döndür` (işlevden `boş` döndürür) yazılabilir. `h` yalnızca sağ ifadenin çocuk kapsamında sabit olarak bağlanır.

```petek
yaz(sayı("42") olmazsa 0, sayı("abc") olmazsa 0)
yaz(metin(10 // 0) olmazsa h => "Hata: " + h)

işlev iki_katı(metin_sayı)
    n = sayı(metin_sayı) olmazsa döndür
    döndür n * 2

yaz(iki_katı("15"), iki_katı("x"))
```

```çıktı
42 0
Hata: Sıfıra bölme hatası.
30 boş
```

`doğrula(koşul, ileti)` koşul yanlışsa bir **doğrulama hatası** verir; varsayımlarını programın içinde denetlemek ve [sınamalar](#22-sınamalar-örnekler-ve-doğrula) yazmak için kullanılır.

**Sözleşme (`olmalı`).** `koşul olmalı "ileti"` aynı denetimi cümle gibi yazar; ileti yazılmayabilir. İleti yalnız koşul yanlışsa hesaplanır, hata `yakala` ile yakalanabilir.

```petek
işlev pay_et(bal, kişi)
    kişi > 0 olmalı "Kişi sayısı artı olmalı, {kişi} verildi."
    döndür bal / kişi

yaz(pay_et(12, 4))
yaz(pay_et(12, 0))
```

```çıktı
3
🐝 [Petek Doğrulama Hatası] program.bal - Satır 2, Sütun 14
  Kişi sayısı artı olmalı, 0 verildi.
  2 |     kişi > 0 olmalı "Kişi sayısı artı olmalı, {kişi} verildi."
                   ^
```

**İşi bitince kapanan nesne (`süresince`).** Açılan bir bağlantı, süreç ya da geçici dosya hata olsa da kapatılmalıdır. `nesne süresince ad` bloğu bitince nesnenin `bırakılınca()` metodu kendiliğinden çağrılır; blok hatayla, `döndür`, `kır` ya da `devam` ile bitse de. `ad` yalnız blokta görünür.

```petek
kalıp Kapı
    ad = ""

    işlev bırakılınca()
        yaz(bu.ad, "kapandı")

işlev geç(kişi)
    Kapı("Bahçe kapısı") süresince kapı
        eğer kişi == "yabancı" ise
            döndür "giremez"
        yaz(kişi, kapı.ad + "ndan geçti")
    döndür "tamam"

yaz(geç("Ece"))
yaz(geç("yabancı"))
```

```çıktı
Ece Bahçe kapısından geçti
Bahçe kapısı kapandı
tamam
Bahçe kapısı kapandı
giremez
```

## 17. Modüller

Başka bir `.bal` dosyasındaki işlevleri, kalıpları ve değişkenleri kullanmak için `kullan` yazılır. Dosya sırasıyla `kullan` satırının bulunduğu dosyanın klasöründe, çalışma klasöründe ve `PETEK_YOL` ortam değişkeninde verilen klasörlerde aranır (her yerde önce verilen ad, sonra `.bal` eklenmiş hâli, sonra `<ad>/<ad>.bal` paket dosyası). `<takma_ad> olarak` ile modül bir ada bağlanır; böylece adları programınkilerle karışmaz (eski `kullan "araclar.bal" olarak a` sırası da eş yazım olarak çalışır).

```text
# araclar.bal
değişken sayaç = 0
sabit SINIR = 10
işlev artır()
    sayaç += 1
    döndür sayaç
```

```text
# program.bal
kullan "araclar.bal" a olarak
yaz(a.artır(), a.sayaç)          # 1 1
a.sayaç = 5
yaz(a.artır())                   # 6

kullan araclar b olarak          # aynı dosya: yeniden çalışmaz, aynı kovan paylaşılır
yaz(b.sayaç)                     # 6
```

**Program başına tek yükleme:** Her dosya program boyunca yalnız **bir kez** çalıştırılır (Python'daki `import` gibi). Aynı dosyayı birden çok kovan, döngü ya da işlev kullansa da üst düzey kodu yalnızca ona ulaşan ilk `kullan`da çalışır; değişkenleri, işlevleri ve kalıpları tektir (iki yoldan gelen aynı kalıp aynı türdür). Yükleme bir hatayla yarıda kalırsa dosya yüklenmemiş sayılır ve sonraki `kullan` yeniden dener.

- **Canlı ad alanı:** `kullan "araclar" a olarak` ile bağlanan `a` (ve takma adsız kullanımda bağlanan `araclar`) canlı ad alanıdır: `a.sayaç` güncel değeri okur, `a.sayaç = 5` kovanın değişkenini değiştirir, `a.SINIR = 3` gibi bir sabite atama hata verir.
- **Takma adsız `kullan "araclar"`:** Kovanın adları o andaki değerleriyle kopyalanarak kapsama bağlanır (örneğin `sayaç` kendi değişkenin olur; `artır()` yine kovanın sayacını artırır). Aynı kovana yeniden `kullan "araclar"` yazmak dosyayı yeniden çalıştırmaz, güncel değerleri yeniden bağlar.
- **Dairesel kullanım ve kendini yükleme:** Birbirini yükleyen iki dosya (`a → b → a`) ikinci kez çalıştırılmaz; `a` henüz bitmeden `a`'nın tanımlanmamış bir adına erişilirse açık hata verilir. Bir dosya doğrudan kendini yükleyemez (`'ana.bal' kendini yükleyemez: zaten çalışıyor.`).
- **Kabuk ve defter:** Çalışan programda dosya diskte değişse de yeniden yüklenmez; etkileşimli kabukta ve defterde ise dosya (ya da onun kullandığı bir dosya) diskte değiştiyse sonraki `kullan` yenisini yükler.

## 18. Dosyalar, JSON ve CSV

Dosya işlevleri UTF-8 metin dosyalarıyla çalışır; yollar programın çalıştığı klasöre göredir.

```petek
dosya_yaz("kovan.txt", "Kaçkar\n")
dosya_ekle("kovan.txt", "Uludağ\n")
yaz(dosya_oku("kovan.txt"))
yaz(dosya_var_mı("kovan.txt"))
dosya_sil("kovan.txt")
yaz(dosya_var_mı("kovan.txt"))
```

```çıktı
Kaçkar
Uludağ

doğru
yanlış
```

**JSON.** `json_metin(değer, girinti)` bir değeri JSON metnine, `json_çöz(metin)` JSON metnini Petek değerine çevirir (`doğru` ↔ `true`, `boş` ↔ `null`). Kodun içine JSON yazarken `{` işaretlerini `\{` diye kaçırmayı unutma.

```petek
veri = {"ad": "Ali", "notlar": [90, 85], "aktif": doğru, "veli": boş}
metin = json_metin(veri)
yaz(metin)
geri = json_çöz(metin)
yaz(geri["notlar"][0], tür(geri))
yaz(json_metin({"sayılar": [1, 2]}, 2))
```

```çıktı
{"ad": "Ali", "notlar": [90, 85], "aktif": true, "veli": null}
90 sözlük
{
  "sayılar": [
    1,
    2
  ]
}
```

**CSV ve grafik.** `csv_oku(yol)` (ya da metin için `csv_çöz`) başlık satırını anahtar yapıp her satırı bir sözlüğe çevirir. Türkçe Excel'in `;` ayracını ve `95,5` gibi ondalıkları kendisi tanır; `0532` gibi baştaki sıfırlı alanlar metin kalır. `grafik_çiz` bir sözlüğü ya da sayı listesini düz metin çubuk grafiği olarak yazar.

```petek
dosya_yaz("hasat.csv", "kovan;bal\nKaçkar;120\nUludağ;95,5\n")
hasat = csv_oku("hasat.csv")
yaz(hasat)
toplamlar = {}
her satır içinde hasat
    toplamlar[satır["kovan"]] = satır["bal"]
grafik_çiz(toplamlar, genişlik: 20, başlık: "Bal hasadı (kg)")
```

```çıktı
[{"kovan": "Kaçkar", "bal": 120}, {"kovan": "Uludağ", "bal": 95.5}]
Bal hasadı (kg)
Kaçkar │████████████████████ 120
Uludağ │███████████████▉ 95.5
```

## 19. Klavyeden girdi

`oku(ileti)` kullanıcının yazdığını metin olarak döndürür. `sayı_oku(ileti)` geçerli bir sayı girilene kadar yeniden sorar ve `3,5` gibi virgüllü yazımı da kabul eder.

```text
ad = oku("Adın ne? ")
yaş = sayı_oku("Kaç yaşındasın? ")
yaz("Merhaba {ad}, {yaş + 1} yaşına az kaldı!")
```

Web oyun alanında ve defterde klavyeden okunamaz; bu işlevler orada açık bir hata verir.

## 20. Arı Çizim

Arı Çizim, ekranda yürüyen bir arının ardında iz bırakmasıyla çizim yapan eğitici bir grafik motorudur (kaplumbağa grafiğinin peteğe uyarlanmış hâli). Varsayılan dönüş açısı 60 derecedir; böylece altıgenler kolayca çizilir.

```petek
çizim_temizle()
renk("altın")
1 .. 6 arası her yaprak için
    petek_çiz(40)
    sağa_dön(60)
çizim_kaydet("petek.svg")
```

| İşlev | Görevi |
|---|---|
| `ileri(adım)`, `geri(adım)` | Arıyı yürütür |
| `sağa_dön(derece)`, `sola_dön(derece)` | Arıyı döndürür (varsayılan 60°) |
| `petek_çiz(kenar)` | Bulunulan yerde bir altıgen çizer |
| `renk(ad)` | Kalem rengi: `"altın"`, `"mavi"`, `"#FFD700"` ... |
| `kalem_kaldır()`, `kalem_indir()` | İz bırakmadan yürüme |
| `git(x, y)`, `konum()`, `açı()` | Konuma gitme ve konumu okuma |
| `ekrana_çiz()` | Çizimi terminalde önizler |
| `çizim_kaydet(yol)`, `çizim_svg()` | SVG dosyası ya da SVG metni |
| `çizim_temizle()` | Tuvali ve arıyı sıfırlar |

İşlevlerin adları kendi adlarınla karışmasın istersen çizimi bir ada bağla: `kullan "çizim" ç olarak` satırından sonra `ç.renk("mavi")` ve `ç.ileri(50)` yaz.

Çizimi canlı görmek için web oyun alanını kullan: `petek web` ([Komut Satırı](KOMUTLAR.md#petek-web-ve-petek-html-oyun-alanı)).

## 21. İşçi arılar

Bir işlevi arka planda çalıştırmak için `arı başlat işlev(...)` (ya da `arı_başlat(işlev, ...)`) yazılır; program işin bitmesini beklemeden sonraki satıra geçer. Dönen arının `bekle()` metodu işin bitmesini bekleyip sonucunu verir. Arılar arasında veri alışverişi için `petek_kuyruğu()` kullanılır (`koy`, `al`).

```petek
kuyruk = petek_kuyruğu()

işlev topla(ad, sayılar)
    kuyruk.koy("{ad} bitti")
    döndür toplam(sayılar)

a = arı başlat topla("birinci", [1, 2, 3])
b = arı_başlat(topla, "ikinci", [10, 20])
yaz(a.bekle() + b.bekle())
yaz(sırala([kuyruk.al(), kuyruk.al()]))
```

```çıktı
36
["birinci bitti", "ikinci bitti"]
```

| Yazım | Ne yapar |
|---|---|
| `a.bekle()` | İşin bitmesini bekler, sonucunu verir |
| `a.bekle(0.5)` | En çok yarım saniye bekler; iş bitmediyse `boş` verir |
| `a.bitti_mi()` | İş bittiyse `doğru` verir; beklemez |
| `a.sonuç()` | İş bittiyse sonucunu, bitmediyse `boş` verir; beklemez |
| `kuyruk.koy(değer)` | Değeri kuyruğun sonuna koyar |
| `kuyruk.al()` | Baştaki değeri alır; kuyruk boşsa değer gelmesini bekler |
| `kuyruk.al(yanlış)` | Beklemez; kuyruk boşsa `boş` verir |
| `kuyruk.al(doğru, 0.5)` | En çok yarım saniye bekler; değer gelmezse `boş` verir |
| `kuyruk.boyut()`, `kuyruk.boş_mu()` | Kuyrukta duran değerlerin sayısı; kuyruğun boş olup olmadığı |
| `petek_kuyruğu(10)` | En çok 10 değer tutan kuyruk; doluyken `koy` yer açılmasını bekler |

Arıda çıkan hata, sonucu istenince (`bekle()`) oluştuğu satırla birlikte bildirilir ve `dene ... yakala` ile yakalanır. `bekle()` çağrılmayan arının hatası görünmez.

```petek
işlev böl_bakalım(a, b)
    döndür a / b

arı_1 = arı başlat böl_bakalım(6, 3)
arı_2 = arı başlat böl_bakalım(6, 0)
yaz(arı_1.bekle())
dene
    yaz(arı_2.bekle())
yakala hata
    yaz("Arı başaramadı: {hata}")
```

```çıktı
2
Arı başaramadı: Sıfıra bölme hatası: Bir sayı 0'a bölünemez.
```

Program, ana bölümün son satırıyla biter; o anda çalışan arılar yarıda kalır. İşini bitirmesi gereken arı için `bekle()` yaz. `çıkış(kod)` arının içinde de bütün programı bitirir.

Arılar sırayla, dönüşümlü çalışır; aynı anda birden çok çekirdeği kullanmaz. Bu yüzden uzun bir hesabı hızlandırmazlar. İşe yaradıkları yer, biri beklerken (`bekle`, `komut_çalıştır`, kuyruktan gelecek değer) ötekilerin çalışmayı sürdürmesidir.

## 22. Sınamalar: `örnekler:` ve `doğrula`

Bir işlevin hemen altına, nasıl davranması gerektiğini gösteren örnekler yazılabilir. Program normal çalışırken bu blok atlanır; `petek test` her satırı ayrı bir sınav olarak çalıştırır.

```petek
işlev kare(x)
    döndür x * x
örnekler:
    kare(3) == 9
    kare(-2) == 4

yaz(kare(5))
```

```çıktı
25
```

```text
$ petek test kare.bal
🐝 [Petek Sınav Çalıştırıcısı]
  ✓ kare.bal::kare örneği 1
  ✓ kare.bal::kare örneği 2
```

Daha uzun sınamalar için adı `test_` ya da `sına_` ile başlayan işlevler yazılır ve içlerinde `doğrula` kullanılır. `petek test` bir klasörde `test_*.bal`, `sınav_*.bal`, `*_test.bal` gibi adlı dosyaları, yanında `.beklenen` çıktı dosyası olan programları ve `örnekler:` bloğu içeren dosyaları kendiliğinden bulur. Ayrıntılar: [Komut Satırı → `petek test`](KOMUTLAR.md#petek-test-sınamalar).

## 23. İsteğe bağlı tür bildirimleri

Petek'te tür yazmak zorunlu değildir. İstersen değişkenlere ve işlevlere tür bildirebilirsin. Bildirimler programın çalışmasını etkilemez ve yavaşlatmaz; `petek denetle` onları çalıştırmadan denetler.

```petek
değişken yaş: tam = 12
işlev topla(a: tam, b: tam) tam döndürür
    döndür a + b
yaz(topla(yaş, 3))
```

```çıktı
15
```

Tür adları: `sayı`, `tam`, `gerçek`, `metin`, `mantık`, `herhangi`; diziler `tam dizisi` biçiminde yazılır. Bildirime uymayan bir değer `petek denetle` çıktısında satırıyla gösterilir. Tam liste: [Dil Tanımı §9](DIL_TANIMI.md#9-tür-bildirimleri-ve-petek-denetle-aşama-a).

## 24. Anahtar kelimeler

**Sert anahtar kelimeler** hiçbir zaman ad olarak kullanılamaz:

`eğer` `ise` `değilse` `yoksa` `boşsa` `iken` `için` `içinde` `içinden` `içindeki` `ve` `veya` `değil` `doğru` `yanlış` `boş` `yok` `işlev` `döndür` `kır` `devam` `dene` `yakala` `kalıp` `değişken` `sabit` `kullan`

Yalnız `işlev`, çağrıda argüman adı olarak yazılabilir: `eşle(l, işlev: x => x * 2)`.

**Yumuşak anahtar kelimeler** yalnız ilgili yapının beklendiği yerde özel anlam taşır; başka yerde sıradan ad olabilir (`son = l[-1]`, `adım = 2`, `görev = "ödev"`):

`son` `adım` `kadar` `kez` `tekrarla` `sürekli` `olana` `her` `arası` `arasında` `yap` `döngü` `görev` `eylem` `işlem` `fonksiyon` `ver` `üret` `seç` `durum` `göre` `değerine` `kovan` `hücre` `arı` `başlat` `aksilik` `olursa` `bu` `kendisi` `olarak` `döndürür` `olmazsa` `olmalı` `süresince` `örnekler`

Türkçe klavyen yoksa her anahtar kelimenin ve yerleşik işlevin Türkçe harfsiz yazımı da çalışır: `eger`, `icin`, `dondur`, `sirala`, `buyuk_harf` ...

```petek
eger 3 > 2 ise
    yaz(sirala([3, 1, 2]), buyuk_harf("harfsiz yazım"))
```

```çıktı
[1, 2, 3] HARFSİZ YAZIM
```

## 25. Python bilenler için

Petek'in sözdizimi Python'a yakındır; çoğu kavramın doğrudan bir karşılığı vardır.

| Python | Petek | Not |
|---|---|---|
| `print(a, b)` | `yaz(a, b)` | `yazdır` da olur |
| `input("?")` | `oku("?")`, `sayı_oku("?")` | |
| `if x > 0:` / `elif` / `else:` | `eğer x > 0 ise` / `değilse eğer` / `değilse` | `:` isteğe bağlı |
| `if not k:` / `if x not in l:` | `k değilse` / `x l içinde değilse` | |
| `a if k else b` | `k ise a yoksa b` | |
| `x if x is not None else d` | `x boşsa d` | |
| `for i in range(1, 11):` | `1 .. 10 arası her i için` | aralığın iki ucu dahil |
| `for x in l:` | `her x içinde l` ya da `l içinden her x için` | |
| `for i, x in enumerate(l):` | `her i, x içinde l` | |
| `for x, y in noktalar:` | `her (x, y) içinde noktalar` | sıra numarasıyla: `her i, (x, y) içinde noktalar` |
| `for k, v in d.items():` | `d içinden her k, v için` | |
| `while k:` | `k iken` | |
| `match x:` / `case 1:` / `case _:` | `x değerine göre` / `1 ise` / `değilse` | |
| `break` / `continue` / `pass` | `kır` / `devam` / `boş` | |
| `def f(x):` / `return` | `işlev f(x)` / `döndür` | |
| `lambda x: x * 2` | `x => x * 2` | |
| `f(x=1)` | `f(x: 1)` | |
| `class Nokta:` / `self` | `kalıp Nokta:` / `bu` | kurucu kendiliğinden |
| `class Kedi(Hayvan):` | yok | kalıtım yok; parçayı alan olarak ekle: `hayvan = Hayvan()` |
| `try:` / `except E as e:` | `dene` / `yakala e` | `e` yalnız blokta görünür, dıştaki `e` korunur |
| `raise ValueError("...")` | `hata_fırlat("...")` | |
| `assert k, "..."` | `k olmalı "..."` ya da `doğrula(k, "...")` | |
| `import araclar` | `kullan "araclar.bal"` | program başına bir kez yüklenir; adları kapsama kopyalar |
| `import araclar as a` | `kullan araclar a olarak` | `kullan "araclar.bal" a olarak` da olur; `a` canlı ad alanıdır |
| `True` / `False` / `None` | `doğru` / `yanlış` / `boş` | |
| `and` / `or` / `not` | `ve` / `veya` / `değil` | |
| `x in l`, `x in [1, 2]` | `x l içinde`, `x [1, 2] içinde` | Türkçe sözcük sırası |
| `f"{a}"` | `"{a}"` | her metin biçimlidir; `{...}` içinde metnin kendi tırnağı yazılmaz |
| `len(l)`, `sorted(l)`, `sum(l)` | `uzunluk(l)`, `sırala(l)`, `toplam(l)` | |
| `l.append(x)` | `ekle(l, x)` ya da `l.ekle(x)` | |
| `[x*x for x in l if x > 0]` | `[x * x her x için l içinde eğer x > 0]` | |
| `{k: k*k for k in range(1, 4)}` | `{k: k * k her k için 1 .. 3 arası}` | |
| `d.get("k", 0)` | `al(d, "k", 0)` ya da `d.al("k", 0)` | |
| `d.keys()`, `d.values()` | `anahtarlar(d)`, `değerler(d)` | |
| `[0] * 3` | `[0 her i için 1 .. 3 içinde]` | liste çarpımı yok |
| `0.1 + 0.2` → `0.30000000000000004` | `0.1 + 0.2` → `0.3` | ondalık aritmetik |

Önemli farklar: sözlükte nokta erişimi yoktur (`d["k"]`); `1 .. 5` aralığı iki ucu da içerir ama dilim (`l[1:3]`) Python'daki gibi bitişi dışarıda bırakır; işlevin içinde dış değişkene atama uyarı verir ([Kapsam kuralı](#13-i̇şlevler)).

## 26. Sistem kipi

Dosyanın ilk satırına `# kip: sistem` yazılırsa program, sabit genişlikli tam sayılar (`tam32`, `doğal64` ...), IEEE 754 kayan nokta, zorunlu tür bildirimleri ve katı kurallarla çalışan **sistem kipine** geçer. Sistem kipi C'ye ve doğrudan x86-64 Assembly'ye derlenebilir. İsteğe bağlı, ileri düzey bir katmandır ve dondurulmuştur: yeni özellik eklenmez. Bu yüzden ekrana yazmanın adı burada yalnız `yazdır`'dır (`yaz` eklenmedi) ve modül takma adı yalnız `kullan "mat" olarak m` biçimindedir. Hızlı program yazmak için sistem kipine gerek yoktur; sıradan Petek kodu [`petek derle`](DERLEME.md) ile tür yazmadan yerel koda derlenir.

```petek
# kip: sistem
değişken a: tam32 = 2_000_000_000
değişken b: tam32 = 2_000_000_000
yazdır(a + b)
```

```çıktı
🐝 [Petek Taşma Hatası] program.bal - Satır 4, Sütun 10
  Taşma: 2000000000 + 2000000000 = 4000000000, 'tam32' aralığının (-2147483648 .. 2147483647) dışında.
  4 | yazdır(a + b)
               ^
  🍯 Petek İpucu: Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla.
```

Ayrıntılar: [Dil Tanımı §10](DIL_TANIMI.md#10-sistem-kipi-aşama-b) ve [C Arka Ucu](C_ARKA_UCU.md).
