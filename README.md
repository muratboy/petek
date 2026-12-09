# 🐝 Petek - Eğitim Odaklı Türkçe Programlama Dili (.bal)

**Petek**, programlamaya yeni başlayan öğrencilerin, gençlerin ve algoritma meraklılarının kendi ana dillerinde kod yazabilmesi için tasarlanan modern, zarif ve zengin Türkçe sözdizimine sahip bir programlama dilidir. 

Kaynak dosyaları **`.bal`** uzantısını kullanır ve temiz, girinti tabanlı (indentation-based) bir yapı sunar.

---

## 🌟 Neden Petek?

1. **Doğal ve Akıcı Türkçe:** `if`, `for`, `def`, `dict`, `match` yerine; `eğer`, `1 .. 10 arası her i için`, `içinden her anahtar, değer için`, `içinde`, `değerine göre ... ise`, `dene ... yakala` gibi ana dilde düşünmeyi sağlayan ifadeler.
2. **Girinti Tabanlı Temiz Kod:** Kod blokları Python gibi yalnız girintiyle belirlenir; blok kapatıcı `son` kelimesi yoktur (yazılırsa açık sözdizimi hatası verir). Boş bir blok için içine `boş` yazılır.
3. **Metin İçi Değişkenler (Interpolation):** `"Merhaba {isim}, kovan {arı_sayısı * 2} arıya ulaştı!"` şeklinde doğrudan dinamik ifadeler.
4. **Akış / Boru Hattı Operatörü (`->`):** Verilerin işlevden işleve akması (`veri -> filtrele -> sırala -> yazdır`).
5. **Kovan Modül Sistemi (`kullan`):** Harici `.bal` peteklerini ve kütüphaneleri projeye dahil etme (`kullan "cizim"`).
6. **Güvenli Kod ve Hata Yakalama:** `dene ... yakala hata` ve `aksilik olursa` bloklarıyla programın çökmesini engelleme.
7. **🎨 Eğitici "Arı Çizim" Modülü:** 60 derecelik açılarla altıgen petekler çizen, terminalde ASCII önizlemesi yapan ve vektörel SVG üreten dahili çizim motoru.
8. **Petek & Arı Metaforu ve Eğitici Hatalar:** Hatalar karmaşık teknik yığınlar yerine öğrencileri cesaretlendiren sevimli Petek ipuçlarıyla (`🐝 [Petek Hatası]`, `🍯 Petek İpucu:`) sunulur.
9. **Tam Türkçe Karakter Desteği:** Değişken, sözlük anahtarı ve işlev adlarında `ç, ğ, ı, ö, ş, ü` serbestçe kullanılabilir.
10. **Sıfır Bağımlılık (Pure Python):** Harici paket veya Tkinter gerektirmez; standart Python 3 ile doğrudan çalışır.

---

## 🚀 Hızlı Başlangıç

### Kurulum
Petek yalnız Python 3.10 ve üstüyle çalışır; ek paket gerekmez. Depoyu indirdikten sonra komutları doğrudan `python3 ana.py ...` diye çalıştırabilir ya da `petek` komutunu kurabilirsin:
```bash
python3 -m pip install .        # 'petek' komutunu kurar (geliştirirken: python3 -m pip install -e .)
petek --version
```
`petek derle` ile yerel koda derlemek için bir C derleyicisi (`cc`, `gcc` ya da `clang`) gerekir. Gerçek (ondalıklı) sayı kullanan programlar ayrıca **libmpdec** kütüphanesine bağlanır (Debian/Ubuntu: `libmpdec-dev`, Arch: `mpdecimal`); kurulu değilse `--hızlı-gerçek` kullanılabilir. Ayrıntılar: [docs/DERLEME.md](docs/DERLEME.md).

### 1. Etkileşimli Kabuğu (REPL) Başlatma
Terminalde:
```bash
python3 ana.py
```

Karşınıza Petek etkileşimli kabuğu gelecektir:
```text
      ___     
     /   \    Petek Programlama Dili [Sürüm 0.7.0]
    |  *  |   Bal peteği gibi tatlı ve düzenli kodlama!
     \___/    Dosya Uzantısı: .bal | Çıkış: .çıkış | Yardım: .yardım

petek> kovan = {"isim": "Altın Petek", "arı": 1200}
petek> kovan["arı"] += 300
petek> yazdır("Kovan {kovan['isim']} içinde {kovan['arı']} arı var!")
Kovan Altın Petek içinde 1500 arı var!
```

### 2. Dosya Çalıştırma
Bir `.bal` dosyasını çalıştırmak için:
```bash
python3 ana.py ornekler/09_yeni_sozdizimi.bal
python3 ana.py ornekler/10_ari_cizim_petek.bal
```

### 3. Adım Adım İzleme Modu (--izle)
Kodun satır satır çalışmasını ve her deyim sonrasında değişkenlerin aldığı değerleri adım adım izlemek için `--izle` bayrağı kullanılır:
```bash
python3 ana.py --izle program.bal
```

Örnek çıktı:
```text
🔍   1 │ x = 5
      ⟶ x = 5
🔍   2 │ x += 2
      ⟶ x = 7
🔍   3 │ yazdır(x)
7
```

### 4. Python'a Çevirme ve Hızlı Çalıştırma

Petek programlarını doğrudan temiz ve okunabilir Python 3 kaynak koduna çevirebilir veya Python hızında yürütebilirsiniz:

- **Hızlı Çalıştırma (`--hızlı` / `--hizli`):**  
  Petek programını anında Python koduna çevirip çalıştırır. Özellikle döngü ve hesaplama yoğun işlerde yorumlayıcıya göre yaklaşık **10 kat daha hızlıdır**:
  ```bash
  python3 ana.py --hızlı program.bal
  # veya ASCII uyumlu:
  python3 ana.py --hizli program.bal
  ```

- **Python Karşılığını Görüntüleme (`python`):**  
  Öğrencinin yazdığı Petek kodunun standart Python karşılığını ekrana yazar veya bir `.py` dosyası olarak kaydetmesini sağlar:
  ```bash
  python3 ana.py python program.bal
  # Doğrudan Python dosyası olarak kaydetme:
  python3 ana.py python program.bal > program.py
  python3 program.py
  ```

### 5. Statik Kod ve Tür Denetimi (petek denetle)

Petek programlarını çalıştırmadan önce sözdizimsel yapı, tanımsız adlar, işlev çağrı argümanları ve isteğe bağlı tür bildirimleri açısından denetlemek için `denetle` alt komutu kullanılır:

```bash
python3 ana.py denetle program.bal
# veya bir dizindeki tüm .bal dosyalarını denetleme:
python3 ana.py denetle ornekler/
```

Petek'in kademeli tür yaklaşımında tür bildirimleri çalışma anında yok sayılır (sıfır ek maliyet); yalnızca `denetle` aracı tarafından AST üzerinde statik olarak denetlenir.

### 6. Sistem Kipi ve Kesin Statik Türler (`# kip: sistem`) — isteğe bağlı, ileri düzey

> **Not (2026-11-22):** Sistem kipi donduruldu; yeni özellik eklenmiyor. Hızlı program için tür yazmak gerekmez: düz eğitim kodu `petek derle` ile doğrudan yerel koda derlenir (bkz. 7. bölüm).

Petek varsayılan olarak dinamik ve kademeli türlü **eğitim kipinde** çalışır. Sistem seviyesinde kesinlik, sabit genişlikli tamsayılar (`tam32`, `doğal64`, `boyut`), IEEE 754 kayan nokta (`gerçek32`, `gerçek64`) ve katı tür denetimi gerektiren durumlar için dosya başında `# kip: sistem` bildirimi kullanılır:

```petek
# kip: sistem
değişken a: tam32 = 10
değişken b: tam32 = 20
yazdır(a + b)
```

Sistem kipinde dinamik türler (`herhangi`, `sayı`) ve türsüz değişkenler yasaktır; tüm ifadelerin statik türü derleme ve denetim anında kesin olarak belirlenir (`petek denetle`).

Aşama B2 ile birlikte sistem kipi doğrudan yorumlayıcıda (`SistemYorumlayici`), test çalıştırıcısında (`petek test`) ve Web oyun alanında tam semantikle çalıştırılır:
- **Sabit Genişlikli Tamsayılar ve Tuzaklar:** Aralık dışı taşmalarda otomatik `TasmaHatasi` (tuzak) tetiklenir.
- **Tabana Yuvarlanan Bölme:** `//` ve `%` işlemleri matematiksel tabana yuvarlama (Knuth) uygular (`(-7) // 2 = -4`).
- **IEEE 754 Kayan Nokta:** `gerçek64` ve tek duyarlıklı `gerçek32` (C `float` ile bit bit uyumlu yuvarlama).
- **Açık ve Güvenli Dönüşümler:** `tam32(x)`, `gerçek64(x)`, `karakter(n)` (Unicode skaler doğrulaması).
- **Sarmal ve Doygun Aritmetik:** `sarmal_topla` / `sarmal_çarp` (ikinin tümleyeni) ve `doygun_topla` / `doygun_çıkar`.

### 7. Yerel Koda Derleme (`petek derle`) — tür yazmadan

Python'a benzeyen Türkçe eğitim kodunu **hiç tür yazmadan** yerel makine koduna derleyebilirsin. Türleri derleyici kendisi çıkarır; arka planda C üretilip `cc`/`gcc`/`clang` ile derlenir (C'yi görmezsin). Derlenmiş program yorumlayıcıyla birebir aynı çıktıyı verir:

```petek
işlev kare(x)
    döndür x * x
değişken toplam = 0
1 .. 100000 arası her i için:
    eğer i % 2 == 0 ise
        toplam += kare(i) - i
    değilse
        toplam -= 1
yazdır(toplam)
```

```bash
python3 ana.py derle hiz.bal -o hiz    # yerel ikili üretir
./hiz                                   # 166669166600000 (yorumlayıcıda 0,88 sn, derlenmiş 0,4 ms)
```

Desteklenenler: sayılar (varsayılan olarak `libmpdec` ile yorumlayıcıdaki gibi 28 basamaklı ondalık, `--hızlı-gerçek` ile yüksek hızlı `double`), metin, `boş` ve `boşsa`, tek türlü ve iç içe listeler, ekleme sıralı sözlükler, `kalıp`/`hücre` nesneleri, işlevler (özyineleme dahil), `=>` kısa işlevler ve kapanışlar, `->` boru hattı, `eşle`/`süz`, girdi (`oku`/`sayı_oku`), `rastgele`, bütün döngüler, koşullar, `değerine göre`, küme kurucu, biçimli metin, kesirler, kümeler, CSV (`csv_oku`/`csv_çöz`) ve `grafik_çiz`. Desteklenmeyen bir yapı kullanıldığında derleyici satırı gösteren açık bir ileti verir ve program yorumlayıcıda çalışmaya devam eder. Bilinen farklar: derlenmiş programda tam sayı değişkenleri ile kesirlerin payı ve paydası 64 bittir (taşmada program durur). Ayrıntılar: [docs/DERLEME.md](docs/DERLEME.md).

Sistem kipi programları (`# kip: sistem`) da aynı komutla derlenir; ayrıntı için [docs/C_ARKA_UCU.md](docs/C_ARKA_UCU.md).

### 8. Editör Desteği (VS Code)
Petek dili (`.bal`) kaynak kodlarını Visual Studio Code ortamında sözdizimi renklendirmesi (syntax highlighting) ve otomatik girinti desteğiyle yazabilirsiniz. Ayrıntılı kurulum adımları için [editor/vscode-petek/README.md](editor/vscode-petek/README.md) rehberine bakın.

**Dil sunucusu (`petek lsp`):** LSP destekli düzenleyiciler (Neovim, Helix, Kate, Emacs ya da LSP istemcili VS Code) yazarken sözdizimi hatalarının yanında `petek denetle` bulgularını da tanılama olarak gösterir (hata, uyarı ve not ayrı önem derecesinde). İstemci `initializationOptions` içinde `{"denetim": false}` gönderirse yalnızca sözdizimi hataları gösterilir.

### 9. Etkileşimli Web Öğreticisi ve Başvuru Kılavuzu
Petek'i adım adım öğrenmek ve tarayıcıda canlı kodlamak için 12 görevli etkileşimli öğreticiyi başlatabilirsiniz:
```bash
python3 ana.py ogretici
```
Ayrıca öğreticiye tamamen çevrimdışı olarak [docs/ogretici.html](docs/ogretici.html) dosyasını tarayıcınızda açarak erişebilir; müfredatın tamamını [docs/OGRETICI.md](docs/OGRETICI.md) kılavuzundan inceleyebilirsiniz.

---

## 📖 Dil Rehberi ve Yeni Özellikler (Syntax)

### 1. Metin İçi Değişken Gösterimi (String Interpolation)
Metinler içine süslü parantez `{...}` ile değişkenler veya matematiksel ifadeler doğrudan yerleştirilebilir:
```text
kovan_adı = "Kaçkar"
arı_sayısı = 1500

yazdır("Hoş geldiniz! {kovan_adı} kovanında {arı_sayısı} arı var.")
yazdır("Hedeflenen bal: {arı_sayısı * 0.05} kg.")

# Süslü parantezin kendisini yazmak için {{ }} veya \{ \} kullanılır:
yazdır("{{kovan_adı}} yazısı ekranda aynen görünür")   # {kovan_adı} yazısı ekranda aynen görünür
yazdır("küme: \{1, 2\}")                               # küme: {1, 2}
```
*(Metin ile sayı, mantık veya boş gibi metin olmayan türler `+` ile doğrudan toplanamaz; hata verir. Değerleri metinle birleştirmek için süslü parantez `"{değişken}"` gösterimi ya da `metin(...)` işlevi kullanılmalıdır.)*

#### 1.1. Türkçe Ek Uyumu (`ek()` ve `{ifade:ek}`)
Petek, Türkçe ses uyumunu (büyük/küçük ünlü uyumu, ünsüz sertleşmesi, kaynaştırma ünsüzleri) yerleşik olarak destekler. Metin içinde `{ifade:ek}` kısayolu veya `ek(değer, "ek")` işlevi kullanılabilir:

```text
n = 5
yazdır("{n:den} büyük")              # 5'ten büyük
yazdır("{10:a} kadar say")          # 10'a kadar say
yazdır("{3.5:ten}")                 # 3.5'ten

şehir = "Ankara"
yazdır("{şehir:de} yaşıyorum")      # Ankara'da yaşıyorum
yazdır("{'İzmir':den} geldim")      # İzmir'den geldim
yazdır("{'Ali':ye} selam ver")      # Ali'ye selam ver

yazdır(ek("elma", "den"))           # elmadan
yazdır(ek("kitap", "ler"))          # kitaplar
```

* **Desteklenen ekler:** `den` (ayrılma: -den/-dan/-ten/-tan), `de` (bulunma: -de/-da/-te/-ta), `e` (yönelme: -e/-a/-ye/-ya), `i` (belirtme: -i/-ı/-u/-ü/-yi/-yı/-yu/-yü), `in` (ilgi: -in/-ın/-un/-ün/-nin/-nın/-nun/-nün), `le` (vasıta: -le/-la/-yle/-yla), `ler` (çoğul: -ler/-lar).
* **Kesme işareti:** Sayılarda ve büyük harfle başlayan özel adlarda otomatik kullanılır (`5'ten`, `Ankara'da`). Küçük harfli sözcüklerde doğrudan eklenir (`elmadan`).
* **Sayılar:** Ekin biçimi sayının Türkçe okunuşunun son kelimesine göre belirlenir (0 sıfır, 10 on, 40 kırk, 100 yüz, 1000 bin, 3.5 beş).
* **Ünsüz yumuşaması:** Küçük harfli cins isimlerde ünlüyle başlayan eklerde kurallı ünsüz yumuşaması yapılır (`ek("kitap", "i")` → `kitabı`, `p->b`, `ç->c`, `t->d`, `k->ğ`). Özel adlar büyük harfle korunduğunda kesme işareti kullanılır ve yumuşama yapılmaz (`'Ahmet':e` → `Ahmet'e`).

---

### 2. Döngüler ve Döngü Ailesi

Petek dilinde Türkçe cümle sırasına ve Scratch gibi blok dillerine uygun, zengin bir döngü ailesi bulunur:

#### 2.1. Sayaçsız Tekrar (`N kez tekrarla`)
Belli sayıda işlemi sayaç değişkenine ihtiyaç duymadan doğrudan çalıştırmak için kullanılır. Örneğin 6 kenarlı bir petek hücresi (altıgen) çizimi:
```text
kullan "cizim"

# 6 kenarlı altıgen petek hücresi çizimi
6 kez tekrarla:
    ileri(30)
    sağa_dön(60)
```

#### 2.2. Koşul Gerçekleşene Kadar (`<koşul> olana kadar tekrarla`)
Her turdan önce koşula bakılır; koşul doğru olduğunda döngü biter. Koşul baştan doğruysa gövde hiç çalışmaz:
```text
değişken enerji = 0
enerji == 100 olana kadar tekrarla:
    enerji += 25
    yazdır("Enerji toplanıyor: %{enerji}")
```

#### 2.3. Sonsuz Döngü (`sürekli tekrarla`)
Yalnızca `kır`, `döndür` ya da bir hata ile çıkılan döngü (oyun döngüleri ve olay dinleyicileri için):
```text
değişken sayaç = 0
sürekli tekrarla:
    sayaç += 1
    eğer sayaç == 5 ise:
        kır
```

#### 2.4. Koşullu Döngü (`<koşul> iken`)
Koşul doğru olduğu sürece devam eden döngü (eski `iken <koşul> yap` yazımı da desteklenir):
```text
değişken geri = 3
geri > 0 iken:
    yazdır("Geri sayım:", geri)
    geri -= 1
```

#### 2.5. Koleksiyon ve Aralık Döngüleri (`her ... için`)
Sözlüklerde hem anahtarı hem değeri aynı anda; dizilerde ise sıra numarası ve elemanı birlikte çekebilirsiniz:
```text
envanter = {"çiçek_balı": 24, "kestane_balı": 12, "polen": 5}

# Sözlük üzerinde anahtar ve değer ile döngü
envanter içinden her bal_türü, kavanoz için
    yazdır("🍯 {bal_türü}: {kavanoz} adet.")

# Dizi üzerinde sıra numarası (0'dan başlar) ve eleman ile döngü
çiçekler = ["Lavanta", "Kekik", "Akasya"]
çiçekler içinden her sıra, çiçek için
    yazdır("{sıra + 1}. durak: {çiçek}")   # 1. durak: Lavanta
```

---

### 3. Doğal Türkçe `içinde` Operatörü (Üyelik Kontrolü)
Bir elemanın listede veya sözlükte olup olmadığını Türkçenin doğal sözcük sırasıyla sorgulayabilirsiniz:
```text
çiçekler = ["Lavanta", "Kekik", "Akasya"]
kovan = {"isim": "Kafkas", "bal": 45}

eğer "Lavanta" çiçekler içinde ise
    yazdır("Lavanta sahası bulundu!")

eğer "Gül" çiçekler içinde değilse
    yazdır("Bu çiçek listede yok.")

eğer "bal" kovan içinde ise
    yazdır("Kovanda bal mevcut.")
```

#### 3.1. Kümeler (`{1, 2, 3}`)
Matematikteki kümeler doğrudan yazılır; aynı eleman bir kez bulunur, sıra korunur:
```text
A = {1, 2, 3}
B = küme([3, 4, 4])
yazdır(birleşim(A, B), kesişim(A, B), fark(A, B))   # {1, 2, 3, 4} {3} {1, 2}
yazdır(2 içinde A, alt_küme_mi({1, 2}, A))          # doğru doğru
```
Boş küme `küme()` ile kurulur (`{}` boş sözlüktür). Liste kurucu süslü parantezle küme üretir: `{x % 3 her x için 1 .. 10 arası}` → `{1, 2, 0}`.

#### 3.2. Zincirli Karşılaştırma (`0 < x < 10`)
Karşılaştırmalar matematikte yazıldığı gibi zincirlenebilir; `a < b < c` ifadesi `a < b ve b < c` demektir ve ortadaki terim bir kez hesaplanır:
```text
not = 80
eğer 70 <= not < 85 ise
    yazdır("İyi")        # İyi
yazdır(10 > 5 > 1)        # doğru
yazdır(0 < 50 < 10)       # yanlış
```

---

### 4. Seçim ve Eşleme Yapısı (`göre ... ise` — Match/Switch)
Uzun `eğer / değilse eğer` zincirleri yerine okunaklı ve zarif bir durum tablosu:
```text
hava = "güneşli"

hava değerine göre
    "yağmurlu" ise yazdır("🌧️ Arılar kovanda dinleniyor.")
    "rüzgarlı" ise yazdır("💨 Uçuş mesafesi kısa tutuluyor.")
    "güneşli"  ise yazdır("☀️ İşçi arılar bal toplamaya çıktı!")
    değilse        yazdır("☁️ Hava durumu gözlemleniyor.")
```
*(Tek satırlık veya girintili çok satırlı bloklar kullanılabilir).*

---

### 5. Boru Hattı / Akış Operatörü (`->` veya `|>`)
Veriyi sırayla işlevden işleve aktarır (arıların nektarı işleyip bala dönüştürmesi gibi):
```text
işlev iki_katı(x)
    döndür x * 2

işlev beş_ekle(x)
    döndür x + 5

# 10 sayısı önce iki_katı'na, sonra beş_ekle'ye, en son yazdır'a akar:
10 -> iki_katı -> beş_ekle -> yazdır   # Çıktı: 25

144 -> karekök -> yazdır               # Çıktı: 12

# İsimsiz işlevlerle süzme ve sıralama:
notlar = [45, 90, 72, 30, 88]
notlar -> süz(n => n >= 50) -> sırala -> yazdır   # Çıktı: [72, 88, 90]
```

---

### 5.1. İsimsiz İşlevler (`=>`) ve Dizi İşlevleri: `sırala`, `eşle`, `süz`
Kısa işlevleri ad vermeden, tek satırda yazabilirsiniz: `n => n * 2` veya `(a, b) => a + b`.
```text
sayılar = [3, 1, 2]
yazdır(eşle(sayılar, n => n * 10))       # [30, 10, 20]
yazdır(süz(sayılar, n => n > 1))         # [3, 2]
yazdır(sırala(sayılar))                  # [1, 2, 3]
yazdır(sırala(sayılar, ters: doğru))     # [3, 2, 1]  (büyükten küçüğe)

öğrenciler = [{"ad": "Ali", "not": 70}, {"ad": "Ece", "not": 95}]
yazdır(sırala(öğrenciler, anahtar: ö => ö["not"], ters: doğru)[0]["ad"])   # Ece

topla = (a, b) => a + b
yazdır(topla(2, 3))                      # 5
```
**Türkçe alfabe sırası:** Metinler `a b c ç d e f g ğ h ı i j k l m n o ö p r s ş t u ü v y z` sırasıyla sıralanır ve karşılaştırılır (`"ceviz" < "çilek"`, `"ılık" < "ince"`). Büyük/küçük harf sırayı değiştirmez.

---

### 5.2. Dilimleme (`dizi[baş:bitiş]`)
> **Not:** Petek'te indeksler 0'dan başlar (`m[0]` ilk eleman, `m[-1]` son eleman). Dilimler Python'daki gibi yarı açıktır (bitiş hariç); sayma aralıkları (`1 .. 5`) ise iki ucu dahildir.

Dizi ve metinlerin bir bölümünü alır. Başlangıç dahil, **bitiş hariçtir**; uçlar boş bırakılabilir:
```text
m = [10, 20, 30, 40, 50]
yazdır(m[1:4])                # [20, 30, 40]  (4 hariç)
yazdır(m[:2])                 # [10, 20]      (ilk iki)
yazdır(m[2:])                 # [30, 40, 50]
yazdır(m[-3:])                # [30, 40, 50]  (son 3 eleman)
yazdır(m[1:-1])               # [20, 30, 40]  (baş ve son hariç)
yazdır(m[::2])                # [10, 30, 50]  (ikişer atlayarak)
yazdır(m[::-1])               # [50, 40, 30, 20, 10]  (ters çevirme)
yazdır(ters(m))               # [50, 40, 30, 20, 10]  (yerleşik ters)
yazdır("merhaba"[0:3])        # mer
```
Eski `m[1 .. 3]` yazımı hata verir ve ipucu yeni yazımı önerir: `'[1 .. 3]' yerine '[1:4]' yaz.`

---

### 5.3. Adlı Argümanlar ve Kendiliğinden Kurucu
Petek dilinde işlevleri ve kalıpları parametre adlarıyla çağırabilirsiniz (`ad: değer`):
```text
işlev selamla(isim, ünvan = "Arıcı")
    yazdır(ünvan, isim)

selamla("Ahmet")                        # Arıcı Ahmet
selamla("Ayşe", ünvan: "Mühendis")       # Mühendis Ayşe
selamla(isim: "Mehmet", unvan: "Doktor") # Doktor Mehmet (ASCII katlama: unvan -> ünvan)
```

- **Varsayılan Değerler:** Her çağrıda bağımsız olarak yeniden hesaplanır (`liste = []` her çağrıda taze liste başlatır).
- **Kendiliğinden Kurucu:** Bir kalıpta `kur` veya `başlat` tanımlanmamışsa, alanlar tanım sırasıyla ve varsayılan değerleriyle kurucu parametresi olur:
```text
kalıp Nokta:
    x = 0
    y = 0

p1 = Nokta(3, 4)         # x=3, y=4
p2 = Nokta(x: 3, y: 4)   # x=3, y=4
p3 = Nokta(y: 4)         # x=0, y=4 (x varsayılan değerinde kalır)
```
- **Boru Hattı:** `notlar -> sırala(ters: doğru)` şeklinde ilk konumsal argüman boru hattından aktarılır.

### 5.4. İşlev Örnekleri (`örnekler:`) ve `petek test`
Bir işlevin hemen altına, işlevin nasıl davranması gerektiğini gösteren örnekler yazabilirsin. Program normal çalışırken bu blok atlanır; `petek test` her satırı ayrı bir sınav olarak çalıştırır:
```text
işlev kare(x)
    döndür x * x
örnekler:
    kare(3) == 9
    kare(-2) == 4
```
```bash
python3 ana.py test kare.bal
#   ✓ kare.bal::kare örneği 1
#   ✓ kare.bal::kare örneği 2
```
Tutmayan bir örnekte satırı ve `Örnek sağlanmadı: beklenen 9, bulunan 6.` gibi bir açıklamayı gösterir.

---

### 6. Hata Yakalama ve Güvenli Kod (`dene ... yakala` / `aksilik olursa`)
Programın beklenmedik durumlarda çökmesini engelleyen güvenli bloklar:
```text
dene
    sonuç = 100 / sayı(girdi)
yakala hata
    yazdır("Bir hata oluştu ancak program devam ediyor:", hata)

dene
    yazdır(kovan["olmayan_kayıt"])
aksilik olursa aksilik
    yazdır("Kayıt bulunamadı:", aksilik)

# Kendi hatanızı fırlatmak için hata_fırlat:
işlev not_gir(n)
    eğer n < 0 veya n > 100 ise
        hata_fırlat("Not 0 ile 100 arasında olmalı")
    döndür n
```
*Kendini sonsuza kadar çağıran bir işlev, Python hatası yerine "İşlev kendini çok fazla çağırdı, durma koşulu eksik olabilir mi?" mesajıyla durdurulur.*

---

### 7. 🎨 Görsel / Eğitici "Arı Çizim" Modülü (Hexagonal & Turtle Graphic)
Arının rotasını izleyerek 60 derecelik altıgen petekler çizen, terminalde anında ASCII çıktısı veren ve yüksek çözünürlüklü vektörel SVG kaydeden görsel modül:
```text
çizim_temizle()
renk("altın")

# 6 kanatlı altıgen petek çiçeği çizelim
1 .. 6 arası her yaprak için
    petek_çiz(40)
    sağa_dön(60)

# Terminalde anında göster
ekrana_çiz()

# SVG olarak kaydet
çizim_kaydet("petek.svg")
```

---

### 8. Kovan Modül ve Paket Sistemi (`kullan`)
Farklı `.bal` dosyalarını veya dahili kütüphaneleri projeye dahil etme:
```text
kullan "cizim"
kullan "yardımcılar.bal"
```

---

### 9. 🏛️ `kalıp` ve `hücre` (Veri Modeli / Nesne & Sınıf)
Verileri ve metotları düzenli bir yapıda toplamak için nesne yönelimli sınıflar ve hafif yapılar oluşturabilirsiniz:
```text
kalıp Kovan:
    ad = "Bilinmeyen"
    bal_miktari = 0

    görev kur(bu, kovan_adi, baslangic_bali):
        bu.ad = kovan_adi
        bu.bal_miktari = baslangic_bali

    eylem bal_ekle(bu, miktar):
        bu.bal_miktari += miktar
        ver bu.bal_miktari

    işlem durum_raporu():
        ver "{bu.ad} kovanında {bu.bal_miktari} gr bal var."

# Yeni bir kovan hücresi örneği üretelim:
kovan1 = Kovan("Kafkas", 120)
kovan1.bal_ekle(30)
yazdır(kovan1.durum_raporu())   # Kafkas kovanında 150 gr bal var.
```
*(Kurucu metot `kur` veya `başlat` adıyla tanımlanabilir. Parametre listesinde `bu` isteğe bağlıdır; gövde içinde `bu` ve `kendisi` nesneye erişir).*

---

### 10. 🐝 Arı Eşzamanlılığı (Concurrency - İşçi Arılar & Petek Kuyruğu)
İşleri arka planda eşzamanlı çalıştırıp sonuçları toplama ve aralarındaki iletişimi güvenli bir `petek_kuyruğu` ile sağlama:
*(Arılar iş parçacığıdır, sırayla dönüşümlü çalışır, aynı anda birden çok çekirdekte çalışmaz.)*
```text
petek = petek_kuyruğu()

görev nektar_topla(cicek, miktar):
    petek.koy("{cicek} nektarı toplandı")
    ver miktar * 10

# İki işçi arıyı arka planda eşzamanlı başlatalım:
arı1 = arı başlat nektar_topla("Lavanta", 5)
arı2 = arı_başlat(nektar_topla, "Kekik", 8)

# Arıların kovana dönmesini ve sonucunu getirmesini bekleme:
sonuc1 = arı1.bekle()
sonuc2 = arı2.bekle()

# Kuyruktaki teslimatları alma:
yazdır(petek.al())   # Lavanta nektarı toplandı
```

---

### 11. 🎯 Zengin İşlev ve Dönüş Alternatifleri
Öğrencilerin ve yazılımcıların kendilerini en rahat ifade edebileceği Türkçe anahtar kelimeler:
- **Tanımlama:** `işlev`, `görev`, `eylem`, `işlem`
- **Dönüş:** `döndür`, `ver`, `üret`

*(Kapsam Uyarısı: İşlev içinde dışarıda tanımlı bir değişkene düz `=` ile değer atanırsa Petek bir kapsam uyarısı verir ve dıştaki değişkeni günceller. Yalnızca işlevin içinde kullanılacak yeni bir değişken için `değişken x = ...` yazılmalıdır. `+=`, `-=` gibi bileşik atamalarda uyarı verilmez).*

> **Bağlamsal (Yumuşak) ve Sert Anahtar Kelimeler:**
> Türkçede doğal değişken adlarının anahtar kelimelerle çakışmaması için kelimeler ikiye ayrılır:
> - **Şu kelimeler ad olarak da kullanılabilir (Yumuşak küme):** `son`, `adım`, `kadar`, `kez`, `tekrarla`, `sürekli`, `olana`, `her`, `arası`, `arasında`, `yap`, `döngü`, `görev`, `eylem`, `işlem`, `fonksiyon`, `ver`, `üret`, `seç`, `durum`, `göre`, `değerine`, `kovan`, `hücre`, `arı`, `başlat`, `aksilik`, `olursa`, `bu`, `kendisi`. Yalnızca ilgili yapının beklendiği konumda özel anlam taşır (ör. `son = 3`, `adım = 2`, `görev = "ödev"`, `işlev f(son, adım)` serbesttir).
> - **Sert (ayrılmış) kelimeler:** `eğer`, `ise`, `değilse`, `yoksa`, `boşsa`, `iken`, `için`, `içinde`, `içinden`, `içindeki`, `ve`, `veya`, `değil`, `doğru`, `yanlış`, `boş`, `yok`, `işlev`, `döndür`, `kır`, `devam`, `dene`, `yakala`, `kalıp`, `değişken`, `sabit`, `kullan`. Bu kelimeler ad olarak kullanılamaz.

```text
görev topla(a, b):
    ver a + b

eylem carp(x, y):
    üret x * y

işlev kare(n):
    döndür n * n
```

---

### 12. 📁 Zengin Standart Kütüphane (Dosya, JSON, Metin, Matematik)
Öğrencilerin gerçek dünyada veri depolaması, dosya okuyup yazması ve JSON formatında haberleşmesi için dahili araçlar:
* **Dosya İşlemleri:** `dosya_oku(yol)`, `dosya_yaz(yol, içerik)`, `dosya_ekle(yol, içerik)`, `dosya_var_mı(yol)`, `dosya_sil(yol)`
* **JSON İşleme:** `json_metin(değer, girinti)`, `json_çöz(metin)`
* **CSV ve Grafik:** `csv_oku(yol)` başlık satırını anahtar yapıp sözlük listesi döndürür (Türkçe Excel'in `;` ayracını ve `3,5` ondalığını kendisi tanır; `0532` gibi baştaki sıfırlı alanlar metin kalır); `grafik_çiz(veri, genişlik, başlık)` sözlükten ya da sayı dizisinden düz metin çubuk grafiği yazdırır.
* **Metin Yardımcıları:** `böl(metin, ayraç)`, `birleştir(dizi, ayraç)`, `değiştir(metin, eski, yeni)`, `kırp(metin)`, `başlar_mı(m, önek)`, `biter_mi(m, sonek)`, `içerir_mi(m, parça)`
* **Matematik & Zaman:** `zaman()`, `zaman_damgası()`, `sinüs(açı)`, `kosinüs(açı)`, `tanjant(açı)`, `taban(sayı)`, `tavan(sayı)`

#### 12.1. Okul Matematiği Gibi Sayılar ve Güvenli Girdi
* **Okul Matematiği:** Ondalık sayılar Python `decimal` ile tutulur; kayan nokta (IEEE 754 float) hataları yaşanmaz: `0.1 + 0.2 == 0.3` doğrudur (`yazdır(0.1 + 0.2)` → `0.3`). Bölme kalansızsa tam sayı (`10 / 2` → `5`), kalanlıysa ondalık (`7 / 2` → `3.5`) üretir.
* **Okul Yuvarlaması:** `yuvarla(sayı, basamak = 0)` yarım değerleri yukarı yuvarlar (`ROUND_HALF_UP`): `yuvarla(2.5)` → `3`, `yuvarla(-2.5)` → `-3`, `yuvarla(3.14159, 2)` → `3.14`.
* **"3,5" Kabulü:** Türk öğrencilerin alışkanlığı olarak `sayı("3,5")` geçerli bir ondalık sayı (`3.5`) kabul edilir.
* **Kesirler:** `kesir(1, 3) + kesir(1, 6)` → `1/2`; kesirler kendiliğinden sadeleşir, kesirle tam sayı işlemleri kesin kalır, gerçek sayıyla karışınca ondalığa döner. `pay(k)`, `payda(k)`, `sayı(k)` (ondalık değeri); `sayı_yaz(kesir(3, 4))` → `dörtte üç`, `ek(kesir(3, 4), "i")` → `3/4'ü`.
* **Rakam Ayracı:** Uzun sayılar okunaklı yazılabilir: `nüfus = 85_000_000`, `pi = 3.141_592`. Alt çizgi yalnız iki rakam arasında geçerlidir ve değere katılmaz.
* **Güvenli Sayı Girdisi (`sayı_oku`):** `sayı_oku("Yaşın: ")` geçerli bir sayı girilene kadar `"🍯 Lütfen bir sayı yaz (ör. 42 ya da 3,5)."` diyerek yeniden sorar; girdi akışı kapanırsa (EOF) Türkçe bir hatayla durur.

```text
dosya_yaz("kovan.txt", "Kaçkar Arılığı\n")
dosya_ekle("kovan.txt", "Hasat: 120 kg\n")
yazdır(dosya_oku("kovan.txt"))

değişken veri = {"kovan": "Kaçkar", "bal": 120}
değişken json_str = json_metin(veri)
yazdır(json_str)
```

```text
# hasat.csv:  kovan;bal
#             Kaçkar;120
#             Uludağ;95,5
toplamlar = {}
her satır içinde csv_oku("hasat.csv")
    toplamlar[satır["kovan"]] = satır["bal"]
grafik_çiz(toplamlar, genişlik: 20, başlık: "Bal hasadı (kg)")
```

```text
Bal hasadı (kg)
Kaçkar │████████████████████ 120
Uludağ │███████████████▉ 95.5
```

---

### 13. 🌐 Canlı Web Oyun Alanı (Web IDE / Playground & Canlı SVG Canvası)
Petek dilini görsel olarak tarayıcıda deneyimlemek, kodları anında çalıştırmak ve **Arı Çizim** motorunun çizdiği altıgen petekleri canlı SVG canvas üzerinde izlemek için dahili web sunucusu:

```bash
# Yerel interaktif Web Oyun Alanını başlatır ve tarayıcıda açar:
python3 ana.py web

# veya bağımsız tek dosya HTML olarak dışa aktarır:
python3 ana.py html
```
**Güvenlik:** Sunucu yalnızca bu bilgisayardan (`127.0.0.1`) erişilebilir. Oyun alanında dosya (`dosya_*`, `çizim_kaydet`), klavye (`oku`), sistem (`temizle`) işlevleri ve dış `.bal` kovanları kapalıdır. Bir program en fazla 5 saniye çalışabilir; sonsuz döngüler "Zaman Aşımı" ile durdurulur.

---

## 🛠️ Yerleşik Fonksiyonlar (Dahili Kütüphane)

| Kategori | Fonksiyonlar | Açıklama |
|---|---|---|
| **Girdi / Çıktı** | `yazdır(...)`, `oku(mesaj)`, `sayı_oku(mesaj)` | Konsola yazdırma, klavyeden okuma ve güvenli sayı girdisi. |
| **Dönüşüm / Bilgi** | `sayı(d)`, `metin(d)`, `mantık(d)`, `tür(d)` | Tip dönüşümleri ve tür bilgisi. |
| **Koleksiyonlar** | `dizi(...)`, `sözlük()`, `uzunluk(k)`, `ekle(d, e)`, `çıkar(k, i)`, `ters(k)` | Dizi ve sözlük işlemleri, ters çevirme. |
| **Dizi İşleme** | `sırala(d, anahtar, ters)`, `eşle(d, işlev)`, `süz(d, işlev)` | Türkçe alfabeye göre sıralama, dönüştürme ve süzme. |
| **Hata** | `hata_fırlat(mesaj)` | `dene ... yakala` ile yakalanabilen hata oluşturur. |
| **Sözlük Anahtar/Değer** | `anahtarlar(s)`, `değerler(s)` | Sözlük anahtar ve değer listeleri. |
| **📁 Dosya İşlemleri** | `dosya_oku(yol)`, `dosya_yaz(yol, i)`, `dosya_ekle(yol, i)`, `dosya_var_mı(yol)`, `dosya_sil(yol)` | Dosya okuma, yazma, ekleme, kontrol ve silme. |
| **🍯 JSON / Veri** | `json_metin(d, girinti)`, `json_çöz(m)` | Petek verisini JSON'a çevirme ve JSON'dan çözme. |
| **📊 CSV ve Grafik** | `csv_oku(yol, ayraç)`, `csv_çöz(m, ayraç)`, `grafik_çiz(veri, genişlik, başlık)` | CSV'den sözlük listesi; sözlükten ya da sayı dizisinden düz metin çubuk grafiği. |
| **📝 Metin İşleme** | `ek(d, ek)`, `böl(m, a)`, `birleştir(d, a)`, `değiştir(m, e, y)`, `kırp(m)`, `başlar_mı(m, ö)`, `biter_mi(m, s)` | Türkçe ek uyumu, metin parçalama, birleştirme, temizleme ve arama. |
| **➗ Kesirler** | `kesir(p, q)`, `pay(k)`, `payda(k)`, `kesir_mi(d)` | Kesin kesir aritmetiği: `kesir(1, 3) + kesir(1, 6)` → `1/2`. |
| **🧮 Kümeler** | `küme(k)`, `birleşim(a, b)`, `kesişim(a, b)`, `fark(a, b)`, `alt_küme_mi(a, b)`, `küme_mi(d)` | Matematikteki küme işlemleri; değişmez: `{1, 2, 3}`. |
| **🧾 Biçimleme** | `biçimle(d, basamak, genişlik, hizala)` | Sabit ondalık (`biçimle(12.5, basamak: 2)` → `12.50`), hizalı tablo sütunları (`biçimle(ad, genişlik: 10)`). |
| **Aralık & Matematik**| `aralık(b, s, a)`, `rastgele(a, u)`, `karekök(s)`, `mutlak(s)`, `taban(s)`, `tavan(s)` | Sayı aralıkları, mutlak değer ve yuvarlama. |
| **📐 Trigonometri & Zaman**| `sinüs(açı)`, `kosinüs(açı)`, `tanjant(açı)`, `zaman()`, `zaman_damgası()` | Derece cinsinden trigonometri ve sistem saati. |
| **🐝 Eşzamanlılık & Arılar** | `arı_başlat(işlev, *arg)`, `petek_kuyruğu()` | Arka plan işçi arı görevi ve thread-safe petek kuyruğu. |
| **🎨 Arı Çizim** | `ileri(a)`, `geri(a)`, `sağa_dön(d)`, `sola_dön(d)`, `petek_çiz(k)` | Kaplumbağa/arı hareket ve altıgen çizimi. |
| **🎨 Görsel Çıktı** | `renk(ad)`, `kalem_kaldır()`, `kalem_indir()`, `ekrana_çiz()`, `çizim_kaydet(dosya)`, `çizim_svg()` | Terminal ASCII önizleme ve dinamik SVG çıktısı. |
| **Modül** | `kullan(dosya_veya_kovan)` | Dışarıdan kovan/modül yükleme. |
| **Sistem** | `temizle()`, `bekle(saniye)` | Ekran temizleme ve bekletme. |

---

## 📁 Proje Dosya Yapısı

```
petek/
├── belirtec.py          # Sözcük Çözümleyici (Lexer) & Girinti Yöneticisi
├── ayristirici.py       # Sözdizim Çözümleyici (Parser) & AST Düğümleri
├── yorumlayici.py       # Ağaç Gezgini Yorumlayıcı (Interpreter), Kalıp & Arı Motoru
├── calisma.py           # Dilin ortak çalışma zamanı anlamı (işleçler, dilim, aralık)
├── cevirici.py          # Petek AST'sini saf Python koduna çeviren ve yürüten çevirici (--hızlı)
├── tur_cikarimi.py      # Tür yazılmamış eğitim kodu için tür çıkarımı (petek derle)
├── c_arka_uc.py         # C11 arka ucu: tür çıkarımlı eğitim kodu ve sistem kipi derleyicisi (petek derle)
├── asm_arka_uc.py       # Sistem kipi için doğrudan x86-64 Assembly arka ucu (petek derle --hedef=asm)
├── denetle.py           # AST tabanlı statik tür, ad, aralık ve çağrı denetleyicisi (petek denetle)
├── lsp.py               # JSON-RPC 2.0 hafif Petek Dil Sunucusu (petek lsp)
├── yerlesik.py          # Dahili Türkçe işlevler (Dosya, JSON, Metin, Matematik)
├── web.py               # 🌐 Web Sunucusu ve Canlı Oyun Alanı (Playground)
├── cizim.py             # 🎨 Arı Çizim grafik motoru (ASCII + SVG)
├── ogretici.py          # 12 derslik müfredat, başvuru kılavuzu ve HTML üreteci (petek ogretici)
├── ogretici_motor.js    # Çevrimdışı HTML öğretici ve oyun alanı için JavaScript Petek motoru
├── hata.py              # Petek temalı eğitici hata ve ipucu mekanizması
├── kabuk.py             # Petek temalı REPL (Etkileşimli kabuk)
├── ana.py               # CLI ana çalıştırıcı (.bal, web, html, lsp, derle desteği)
├── editor/              # Editör eklentileri
│   └── vscode-petek/    # VS Code eklentisi (sözdizimi renklendirme ve LSP istemcisi)
├── oz_derleyici/        # Petek sistem kipinde yazılmış öz-sözcük çözümleyici (kendi kendini barındırma denemesi)
├── docs/                # Dil tanımı, öğretici, derleme belgeleri ve geliştirme önerileri (PGÖ)
├── test_petek.py        # Birim ve entegrasyon testleri (LSP dahil)
├── test_ornekler.py     # ornekler/*.bal çıktılarını .beklenen dosyalarıyla karşılaştırır
├── test_denetle.py      # Statik denetleyici birim testleri (kapsam, tür, aralık, çağrı)
├── test_sistem.py       # Sistem kipi tür, kip ve çalışma kuralı testleri
├── test_cevirici.py     # Çevirici diferansiyel testleri
├── test_c_arka_uc.py    # C11 arka ucu (sistem kipi) diferansiyel ve başvuru testleri
├── test_asm_arka_uc.py  # x86-64 Assembly arka ucu testleri
├── test_derleme.py      # Tür çıkarımlı derleme diferansiyel testleri (yorumlayıcı = derlenmiş ikili)
├── test_oz_derleyici.py # Öz-sözcük çözümleyici testleri
├── test_ogretici_motor.py # JavaScript motoru ≡ yorumlayıcı denklik testleri
├── test_editor.py       # VS Code eklentisi ve LSP istemcisi testleri
├── petek_oyun_alani.html # Dışa aktarılabilir bağımsız tek sayfa Web IDE
└── ornekler/            # Örnek betikler
    ├── 01_merhaba.bal ... 07_sayi_tahmin.bal
    ├── 08_petek_sozluk_ve_girinti.bal
    ├── 09_yeni_sozdizimi.bal
    ├── 10_ari_cizim_petek.bal
    ├── 11_kalip_ve_arilar.bal
    ├── 12_standart_kutuphane.bal
    ├── 13_tekrarla.bal
    └── 14_sistem_kipi.bal
```

---

## 🧪 Testleri Çalıştırma

Tüm test paketini tek komutla çalıştırma (derleme testleri için C derleyicisi ve libmpdec, JavaScript testleri için Node.js gerekir; bulunmayanlar atlanır):
```bash
python3 -m unittest test_petek.py test_ornekler.py test_editor.py test_cevirici.py test_denetle.py test_sistem.py test_c_arka_uc.py test_asm_arka_uc.py test_oz_derleyici.py test_derleme.py test_ogretici_motor.py
```

Örnekler üzerinde statik kod ve tür denetimi:
```bash
python3 ana.py denetle ornekler/
```

Temel dil birim testleri:
```bash
python3 -m unittest test_petek.py
```

Statik denetleyici testleri:
```bash
python3 -m unittest test_denetle.py
```

Sistem kipi ve C arka ucu testleri:
```bash
python3 -m unittest test_sistem.py test_c_arka_uc.py
```

VS Code eklenti ve LSP istemci testleri:
```bash
python3 -m unittest test_editor.py
```

Örnek programların çıktı testleri:
```bash
python3 -m unittest test_ornekler.py
```

Örnek programların beklenen çıktılarını (`.beklenen`) güncellemek için:
```bash
python3 test_ornekler.py --guncelle
```

---

## 📜 Dil Tanımı ve Sürümler

Petek Programlama Dili, biçimsel bir dilbilgisi ve şeffaf bir sürüm politikası ile geliştirilmektedir:

- **Dil Şartnamesi (EBNF & Semantik):** Dilin güncel sözcük yapısı, EBNF dilbilgisi, anlam kuralları ve standart kütüphane imzaları için [Petek Dil Tanımı (docs/DIL_TANIMI.md)](docs/DIL_TANIMI.md) belgesini inceleyebilirsiniz.
- **Sürümleme Politikası:** Petek anlamsal sürümleme (`BÜYÜK.KÜÇÜK.YAMA`) uygular. Dil henüz dondurulmadığı için `0.7.0` sürümündedir. 1.0 sürümünden sonra geriye dönük uyumluluk sözü verilir ve özellik kaldırma süreçleri aşamalı amortisman uyarılarıyla yürütülür.
- **Geliştirme Önerileri (PGÖ):** Dile yapılacak her türlü sözdizimsel veya anlamsal değişiklik **PGÖ (Petek Geliştirme Önerisi)** süreciyle teklif edilir. Teklif taslağı oluşturmak için [docs/pgo/0000-sablon.md](docs/pgo/0000-sablon.md) şablonu kullanılır.

---

## ⚖️ Lisans

Petek, kâr amacı gütmeyen, kısıtlamasız bir açık kaynak projesidir ve [MIT Lisansı](LICENSE) ile dağıtılır. Kodu, belgeleri ve örnekleri dilediğin gibi kullanabilir, değiştirebilir, dağıtabilir, kendi projene katabilir, hatta satabilirsin. Tek koşul, kopyalarda telif ve lisans notunu (LICENSE dosyasını) korumaktır. Yazılım "olduğu gibi" sunulur; hiçbir garanti verilmez.

*(Bu bölüm bir özettir; bağlayıcı olan, [LICENSE](LICENSE) dosyasındaki İngilizce metindir.)*

