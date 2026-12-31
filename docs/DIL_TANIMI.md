# Petek Dil Tanımı — Sürüm 0.8.0 taslağı

> **Belge Durumu:** Yaşayan Şartname Taslağı (Canlı Referans)  
> **Geçerli Sürüm:** 0.8.0  
> **Doğruluk Kaynağı:** Petek Çekirdek Kaynak Kodları (`belirtec.py`, `ayristirici.py`, `yorumlayici.py`, `yerlesik.py`) ve Birim/Entegrasyon Testleri (`test_petek.py`).

---

## 1. Kapsam ve Gösterim

### 1.1 Kapsam
Bu belge, Petek Programlama Dili'nin 0.8.0 sürümündeki sözcük yapısını, biçimsel dilbilgisini (EBNF), anlam (semantik) kurallarını, yerleşik kütüphanesini ve sürüm politikasını eksiksiz olarak tanımlar.

Tanım ile mevcut kod tabanı arasında bir uyuşmazlık tespit edildiğinde kod değiştirilmez; uyuşmazlık bu belgenin **8. Açık Sorular** bölümüne kaydedilir.

### 1.2 Uygulamalar
Petek dilinin üç temel yürütme uygulaması bulunur:
1. **Yorumlayıcı (`yorumlayici.py`):** AST üzerinde doğrudan yürütme, adım adım etkileşimli izleme (`--izle`) ve REPL kabuğu; dilin başvuru anlamıdır.
2. **Python Çevirici (`cevirici.py`):** Petek programlarını okunabilir Python kaynak koduna çevirerek doğrudan Python çalışma hızında çalıştırma (`--hızlı` / `--hizli`) ve Python karşılığını görüntüleme (`ana.py python`).
3. **Yerel Kod Derleyicisi (`tur_cikarimi.py` + `c_arka_uc.py`):** Tür yazılmamış eğitim kodunu tür çıkarımıyla arka planda C üzerinden yerel ikiliye derler (`petek derle`, bkz. `docs/DERLEME.md`). Ayrıca çevrimdışı öğretici ve oyun alanı için JavaScript motoru (`ogretici_motor.js`) bulunur.

Yorumlayıcı ve Python çevirici dilin temel işlem anlamını (`calisma.py`) ortaklaşa paylaşır; yerel derleyici ve çevrimdışı JS motoru da başvuru yorumlayıcısıyla birebir çıktı ya da açık ret garantisiyle sınanır.

### 1.3 Gösterim Kuralları (EBNF)
Belgede kullanılan Genişletilmiş Backus-Naur Formu (EBNF) gösterimi aşağıdaki kurallara dayanır:

| Gösterim | Anlamı |
| :--- | :--- |
| `kural ::= ...` | Bir dilbilgisi kuralının tanımı |
| `"kelime"` | Değişmez sözcük belirteci (anahtar kelime, işleç veya noktalama) |
| `[ oge ]` | İsteğe bağlı öge (0 veya 1 kez geçer) |
| `{ oge }` | Tekrarlı öge (0 veya daha fazla kez geçer) |
| `oge1 \| oge2` | Seçenek / Alternatif (ya biri ya diğeri) |
| `( oge1 oge2 )` | Ögeleri bir arada gruplama |
| `GİRİNTİ` | Blok başlangıcını belirten artan girinti belirteci |
| `ÇIKINTI` | Blok bitişini belirten azalan girinti belirteci |
| `YENİ_SATIR` | Satır sonu (`\n`) veya deyim ayırıcı noktalı virgül (`;`) |
| `<kural>` | Tanımlanmış başka bir sözdizim kuralına başvuru |

---

## 2. Sözcük Yapısı (Lexical Structure)

### 2.1 Kaynak Kodlama ve Normalizasyon
- Petek kaynak kodları UTF-8 kodlamasında metin dosyalarıdır (`.bal` uzantılı).
- Kaynak kod ayrıştırılmadan önce `unicodedata.normalize("NFC", ...)` ile standart Unicode Normalizasyon Biçimi C (NFC) formuna dönüştürülür. Böylece birleşik Türkçe karakterler (örn. `c` + `¸` yerine doğrudan `ç`) tek bir kurallı forma indirgenir.

### 2.2 Satırlar, Boşluklar ve Girinti Kuralları
- **Satır Sonu:** Kaynak kod satır sonu karakterleriyle (`\n`) bölünür. Arka arkaya gelen boş satırlar tek bir `YENİ_SATIR` belirtecine indirgenir.
- **Noktalı Virgül (`;`):** Petek'te `;` karakteri sözcük çözümleyici düzeyinde `YENİ_SATIR` gibi işlem görür. Bu sayede tek satırda birden fazla deyim yazılabilir (örn. `a = 1; b = 2`). `;` satır başı girintisi başlatmaz; girintili bir bloğun içinde de kullanılabilir (`    x = 1; y = 2`), satır sonundaki `;` zararsızdır. Tek satırlık blok gövdesini bitirir: `eğer k ise yaz(1); yaz(2)` satırında yalnız `yaz(1)` koşula bağlıdır, `yaz(2)` her durumda çalışır (Python'dan farklı).
- **Deyim Sonu:** Deyim satır sonunda ya da `;` ile biter. Deyim bittiği hâlde satır sürüyorsa sözdizimi hatası verilir (`Satırın burada bitmesi bekleniyordu, ama … geldi.`); satırın kalanı ayrı bir deyim sayılmaz: `yaz "a"`, `x = 5 3`, `yaz(1) yaz(2)`. Blok başlığı da (`her x içinde l`, `k iken`, `dene`) satır sonunda biter; yalnız `ise`, `yoksa` ve `değilse` gövdesi aynı satıra yazılabilir (`k ise yaz(1) yoksa yaz(2)`). `… değerine göre` bloğunda aynı satıra yazılan durum tek deyimliktir, `;` ardından yeni bir durum gelir: `1 ise yaz(1); 2 ise yaz(2)`. Sistem kipinde satırın kalanı denetlenmez.
- **Sekme Karakteri (`\t`):** Sekme karakteri, bir sonraki 4 sütunluk durağa hizalanacak şekilde dinamik sütun genişliği hesaplar: `sutun += 4 - ((sutun - 1) % 4)`. Kod bloklarında tutarlı olarak 4 boşluk kullanılması önerilir.
- **Bloklar yalnız girintiyle biter:** `son` blok kapatıcısı dilden kaldırıldı (2026-11-27). Satırda tek başına `son` ya da blok başlığından hemen sonra gelen `son` sözdizimi hatası verir (ipucu: satırı sil, girintiyi geri al). Boş bir blok için içine `boş` yazılır. `son` yumuşak anahtar kelime olarak değişken adı olabilir (`son = l[-1]`).
- **Girinti Yığını (INDENT / DEDENT):** Petek Python benzeri girinti tabanlı bir dildir. Bir satırın başındaki boşluk miktarı önceki satırdan fazlaysa `GİRİNTİ`, azaldıysa önceki seviyelere kadar `ÇIKINTI` belirteçleri üretilir. Eğer çıkıntı miktarı yığındaki hiçbir önceki girinti seviyesiyle örtüşmüyorsa sözcük hatası (`SozcukHatasi`) verilir.
- **Beklenmeyen Girinti (2026-12-24):** Girinti yalnız blok başlatan bir satırdan sonra artar. Başka bir satırın ya da gövdesi kendi satırında biten bir koşulun, işlevin, dalın altındaki daha derin satır sözdizimi hatasıdır (`Beklenmeyen girinti: bu satır öncekinden daha içeride, ama yeni bir blok başlamadı.`). Eskiden böyle bir satır en dış düzeyde sessizce çalışıyordu.
- **Parantez İçi Esneklik:** Açık olan parantez `(`, köşeli parantez `[` veya süslü parantez `{` derinliği sıfırdan büyük olduğu sürece `\n` karakterleri `YENİ_SATIR` veya girinti/çıkıntı üretmez. Bu sayede uzun listeler, sözlükler ve çok satırlı ifadeler parantez içinde serbestçe bölünebilir.

### 2.3 Yorumlar
- **Tek Satırlı Yorum:** `#` karakteriyle başlar ve satırın sonuna kadar sürer.
- **Çok Satırlı Yorum:** `/*` ile başlar ve `*/` ile biter. Satır atlamalarını kapsar ve belirteç akışına dahil edilmez. Satır böyle bir yorumla başlıyorsa girintisi yorumun başladığı sütundur (`    /* not */ yaz(2)` 4 boşluk içeridedir); yorum başka bir satırda bitiyorsa onu izleyen kod da yorumun başladığı yere göre girintili sayılır.

### 2.4 Tanımlayıcılar (Identifiers)
- Bir tanımlayıcı harf veya alt çizgi (`_`) ile başlar; harf, rakam veya alt çizgi ile devam eder (`[A-Za-zÇçĞğIıİiÖöŞşÜü_][A-Za-z0-9ÇçĞğIıİiÖöŞşÜü_]*`).
- Türkçe karakterler (`ç, Ç, ğ, Ğ, ı, I, İ, i, ö, Ö, ş, Ş, ü, Ü`) tam desteklenir.
- Büyük/küçük harf dönüşümünde Türkçe kuralları gözetilir: `I` -> `ı`, `İ` -> `i`.

### 2.5 Sert ve Yumuşak Anahtar Kelimeler

#### 2.5.1 Sert (Her Zaman Ayrılmış) Anahtar Kelimeler
Bu sözcükler hiçbir zaman değişken, işlev, parametre veya alan adı olarak kullanılamaz. Kullanılmaya çalışıldığında ayrıştırıcı `SozdizimHatasi` üretir.

| Türkçe Anahtar Kelime | ASCII Karşılığı | Açıklama |
| :--- | :--- | :--- |
| `eğer` | `eger` | Koşul deyimi başlangıcı |
| `ise` | `ise` | Koşul gövdesi bağlacı |
| `değilse`, `yoksa` | `degilse`, `yoksa` | Koşul veya seçim alternatifi; koşuldan sonra gelen `değilse`, `değil ise` demektir |
| `iken` | `iken` | Koşullu döngü |
| `için` | `icin` | Döngü bağlacı |
| `içinde`, `içinden`, `içindeki` | `icinde`, `icinden`, `icindeki` | Üyelik ve döngü bağlaçları |
| `ve` | `ve` | Mantıksal VE işleci |
| `veya` | `veya` | Mantıksal VEYA işleci |
| `değil` | `degil` | Mantıksal DEĞİL işleci |
| `doğru` | `dogru` | Mantıksal doğru sabiti (`True`) |
| `yanlış` | `yanlis` | Mantıksal yanlış sabiti (`False`) |
| `boş`, `yok` | `bos`, `yok` | Boş değer sabiti (`None`) |
| `boşsa` | `bossa` | Boş-birleştirme işleci (`null-coalescing`) |
| `işlev` | `islev` | İşlev tanımlayıcı |
| `döndür` | `dondur` | İşlevden değer döndürme |
| `kır` | `kir` | Döngü kırıcı (`break`) |
| `devam` | `devam` | Döngü adımı atlayıcı (`continue`) |
| `dene` | `dene` | Hata yakalama bloğu |
| `yakala` | `yakala` | Hata yakalama işleyicisi |
| `kalıp` | `kalip` | Sınıf/Nesne kalıbı tanımı |
| `değişken` | `degisken` | Değişken bildirim belirteci |
| `sabit` | `sabit` | Sabit değer bildirimi |
| `kullan` | `kullan` | Modül/kovan yükleme |

#### 2.5.2 Yumuşak (Bağlamsal) Anahtar Kelimeler
Yalnızca dilbilgisinin belirli bir yapıyı (örneğin döngü başlığını veya seçim dalını) beklediği konumlarda anahtar kelime işlevi görür. Başka her yerde sıradan bir değişken veya işlev adı olarak serbestçe kullanılabilirler.

Tam liste (ve ASCII alternatifleri):
`son`, `adım` (`adim`), `kadar`, `kez`, `tekrarla`, `sürekli` (`surekli`), `olana`, `her`, `arası` (`arasi`, `arasında`, `arasinda`), `yap`, `döngü` (`dongu`), `görev` (`gorev`), `eylem`, `işlem` (`islem`), `fonksiyon`, `ver`, `üret` (`uret`), `seç` (`sec`), `durum`, `göre` (`gore`), `değerine` (`degerine`), `kovan`, `hücre` (`hucre`), `arı` (`ari`), `başlat` (`baslat`), `aksilik`, `olursa`, `bu`, `kendisi`, `olarak`, `döndürür` (`dondurur`).

Satır başında ardından `.` gelen yumuşak kelime her zaman addır: `döngü.ekle(4)`, `seç.çalıştır()`. `döngü`, `her` ve `hücre` için `[` de böyledir (`döngü[0].ekle(4)`); `ver [1, 2]`, `üret [1, 2]` ve `seç [1, 2]` ise köşeli ayraçtan başlayan bir değer alır.

### 2.6 Değişmezler (Literals)
- **Sayı Değişmezleri:**
  - Tam sayılar: `42`, `0`, `1000` (`int`)
  - Ondalıklı sayılar: `3.14`, `0.5` (`Decimal`)
  - Bilimsel gösterim: `1e3`, `2.5e-3`, `1E+5`, `1_000e-2` (`Decimal`; `e`/`E` ardından isteğe bağlı `+`/`-` ve ASCII rakamlar; üs içinde de `_` iki rakam arasında kullanılabilir)
  - Sayılarda ondalık ayracı olarak nokta (`.`) zorunludur. Virgül kullanıldığında (örn. `3,14`) sözdizim hatasında açıklayıcı nokta ipucu verilir.
  - **Rakam ayracı (karar: 2026-12-05):** Uzun sayılar alt çizgiyle gruplanabilir: `1_000_000`, `85_000_000`, `3.141_592`. `_` yalnız iki rakam arasında geçerlidir ve değere katılmaz; `1__000`, `1_000_` ya da `5_kat` sözcük hatasıdır. `sayı("1_000")` gibi metinden dönüşümde ayraç kabul edilmez (yalnız ASCII rakamlar).
- **Metin Değişmezleri:**
  - Çift tırnak (`"..."`), tek tırnak (`'...'`) veya çok satırlı üç tırnak (`"""..."""`, `'''...'''`) içine yazılır.
  - Çok satırlı üç tırnaklı metinlerde satır sonları olduğu gibi metne dahil edilir; satır sonundaki `\` karakteri satır devamı olarak satır sonunu birleştirir.
  - Kaçış karakterleri: `\n` (yeni satır), `\t` (sekme), `\r` (satır başı), `\\` (ters bölü), `\"` (çift tırnak), `\'` (tek tırnak).
  - Süslü parantez kaçışları: `\{` ve `\}` ile süslü parantezler metin içi ifadeye girmeden yazılabilir. Metin içinde çift süslü parantez `{{` ve `}}` de tek süslü paranteze dönüştürülür.
- **Metin İçi İfade (Metin Enterpolasyonu / f-string):**
  - Tırnaklı metinlerin içinde `{ifade}` yazıldığında çalışma zamanında ifadenin değeri metne çevrilerek yerine yerleştirilir (örn. `"Sonuç: {a + b}"`).
  - **İçteki tırnak (karar: 2026-12-24):** Metni saran tırnak `{...}` bölümünün içinde de metni bitirir; içerideki metin öteki tırnakla yazılır (`"{k ise 'a' yoksa 'b'}"`). Aynı tırnak yazılırsa (`"{k ise "a" yoksa "b"}"`) `Metnin içindeki {...} bölümünde metnin kendi tırnağı kullanılamaz.` sözdizimi hatası verilir. `"{a" + "b}"` gibi iki ayrı metin bu kurala girmez. Üç tırnaklı metnin içinde `"` ve `'` serbesttir.
- **Türkçe Ek Kısayolu (`{ifade:ek}`):**
  - Metin içi ifadede iki nokta üst üste ve ek adı yazılarak Türkçe ünlü uyumuna ve ünsüz yumuşamasına uygun ek takısı otomatik üretilir: `"{sayi:e}"`, `"{n:den}"`, `"{sehir:e}"`.
  - Bu yapı arka planda `ek(ifade, "ek_adi")` yerleşik işlev çağrısına dönüştürülür.

### 2.7 İşleçler ve Noktalama
- **Aritmetik İşleçler:** `+`, `-`, `*`, `/`, `//` (tam bölme), `%` (mod), `**` (üs alma; Python'daki gibi). `^` işleci kullanılmaz: yazılırsa sözcük hatası verilir ve `**` önerilir (bit düzeyinde özel veya için `bit_özel_veya`).
- **Atama İşleçleri:** `=`, `+=`, `-=`, `*=`, `/=`, `//=`, `%=`, `**=`.
- **Karşılaştırma İşleçleri:** `==`, `!=`, `<`, `<=`, `>`, `>=`.
- **Akış ve Fonksiyonel İşleçler:** `->` veya `|>` (boru hattı akışı), `=>` (isimsiz/kısa işlev).
- **Noktalama İşaretleri:** `(`, `)`, `[`, `]`, `{`, `}`, `,`, `:`, `..` (aralık), `.` (nitelik erişimi), `;` (yeni satır ayracı).

---

## 3. Dilbilgisi (EBNF)

Ayrıştırıcının (`ayristirici.py`) kabul ettiği gerçek sözdizimi aşağıda gösterilmiştir:

```ebnf
program             ::= { YENİ_SATIR | deyim } DOSYA_SONU

blok                ::= GİRİNTİ { YENİ_SATIR | deyim } ÇIKINTI
                      | deyim

deyim               ::= degisken_tanimi
                      | sabit_tanimi
                      | eger_deyimi
                      | dongu_deyimi
                      | kir_deyimi
                      | devam_deyimi
                      | secim_deyimi
                      | dene_deyimi
                      | islev_tanimi
                      | dondur_deyimi
                      | hata_dondur_deyimi
                      | kalip_tanimi
                      | suresince_deyimi
                      | kullan_deyimi
                      | ari_deyimi
                      | sozlesme_deyimi
                      | atama_veya_ifade

ad                  ::= TANIMLAYICI | yumusak_kelime

/* 2.5.2'deki yumuşak (bağlamsal) anahtar kelimeler */
yumusak_kelime      ::= "son" | "adım" | "adim" | "kadar" | "kez" | "tekrarla"
                      | "sürekli" | "surekli" | "olana" | "her"
                      | "arası" | "arasi" | "arasında" | "arasinda" | "yap"
                      | "döngü" | "dongu" | "görev" | "gorev" | "eylem"
                      | "işlem" | "islem" | "fonksiyon" | "ver" | "üret" | "uret"
                      | "seç" | "sec" | "durum" | "göre" | "gore"
                      | "değerine" | "degerine" | "kovan" | "hücre" | "hucre"
                      | "arı" | "ari" | "başlat" | "baslat" | "aksilik" | "olursa"
                      | "bu" | "kendisi" | "olarak" | "döndürür" | "dondurur"

degisken_tanimi     ::= ( "değişken" | "degisken" ) ad [ ":" tur_ifadesi ] [ "=" deger_ifadesi ]
                      | ( "değişken" | "degisken" ) ad "," ad { "," ad } "=" coklu_degerler
sabit_tanimi        ::= "sabit" ad [ ":" tur_ifadesi ] "=" deger_ifadesi
                      | "sabit" ad "," ad { "," ad } "=" coklu_degerler

atama_veya_ifade    ::= coklu_atama
                      | atama_hedefi ( "=" | "+=" | "-=" | "*=" | "/=" | "//=" | "%=" | "**=" ) deger_ifadesi
                      | ifade

/* Çoklu atama (2026-11-30): yalnız '='; sağda ya hedef sayısı kadar virgüllü değer ya da tek bir liste/metin
   (çözme) bulunur. Önce bütün sağ taraf hesaplanır, sonra hedefler soldan sağa atanır (bkz. 4.14). */
coklu_atama         ::= atama_hedefi "," atama_hedefi { "," atama_hedefi } "=" coklu_degerler
coklu_degerler      ::= ifade "," ifade { "," ifade }
                      | deger_ifadesi

/* Değer bekleyen yerlerde (atama ve tanım sağ tarafı, 'döndür', 'işlev f(x) = ...') çok satırlı biçimler de yazılabilir. */
deger_ifadesi       ::= ifade | secim_ifadesi

atama_hedefi        ::= ad
                      | atom "[" [ ( "uzaklık" | "uzaklik" ) ":" ] ifade "]"   /* 'uzaklık:' yalnız sistem kipinde */
                      | atom "." ad

kosul_sonu          ::= "ise" | "değilse" | "degilse"     /* 'k değilse' = 'k değil ise' (2026-12-24) */
eger_deyimi         ::= [ "eğer" | "eger" ] ifade [ kosul_sonu ] [ ":" ] ( blok | deyim )
                        { ( "değilse" | "degilse" | "yoksa" ) ( ( "eğer" | "eger" ) ifade [ kosul_sonu ] | ifade kosul_sonu ) [ ":" ] ( blok | deyim ) }
                        [ ( "değilse" | "degilse" | "yoksa" ) [ ":" ] ( blok | deyim ) ]
/* Not: Baştaki 'eğer' olmadan 'koşul ise' kullanıldığında 'ise' (ya da 'değilse') zorunludur. Satır başındaki 'değilse'
   aynı hizadaki koşulun, seçimin öteki dalıdır; bağlanacağı bir koşul yoksa sözdizimi hatasıdır. */

/* Altı Döngü Biçimi */
dongu_deyimi        ::= aralik_dongusu_1
                      | aralik_dongusu_2
                      | dizi_dongusu_1
                      | dizi_dongusu_2
                      | iken_dongusu
                      | tekrar_dongusu

aralik_dongusu_1    ::= ( "için" | "icin" | "döngü" | "dongu" ) ad "=" ifade ".." ifade [ ( "adım" | "adim" ) ifade | ulestirme ] [ "yap" ] [ ":" ] blok
aralik_dongusu_2    ::= ifade ".." ifade ( "arası" | "arasi" | "arasında" | "arasinda" ) [ ifade ( "adım" | "adim" ) | ulestirme ] "her" ad ( "için" | "icin" ) [ "yap" ] [ ":" ] blok
                      | ifade ".." ifade [ ( "adım" | "adim" ) ifade | ulestirme ] [ "arası" | "arasi" | "arasında" | "arasinda" ] [ ( "adım" | "adim" ) ifade | ulestirme ] "her" ad ( "için" | "icin" ) [ ( "adım" | "adim" ) ifade | ulestirme ] [ "yap" ] [ ":" ] blok
/* Asıl biçim (2026-11-27): 2 .. 10 arası 2 adım her çift için. İkinci satırdaki eski adım yerleri ('adım 2 arası',
   'arası adım 2', 'için adım 2') geriye dönük uyumluluk için kabul edilir. */
dizi_dongusu_1      ::= ifade ( "içinden" | "icinden" | "içinde" | "icinde" ) "her" dongu_ogesi [ "," dongu_ogesi ] ( "için" | "icin" ) [ "yap" ] [ ":" ] blok
dizi_dongusu_2      ::= "her" dongu_ogesi [ "," dongu_ogesi ] ( "içinde" | "icinde" | "içinden" | "icinden" ) ifade [ "yap" ] [ ":" ] blok
dongu_ogesi         ::= ad | "(" ad "," ad { "," ad } ")"   /* parantezli biçim öğeyi çözer (bkz. 4.14); sistem kipinde yok */
iken_dongusu        ::= "iken" ifade [ "yap" ] [ ":" ] blok
                      | ifade "iken" [ "yap" ] [ ":" ] blok
tekrar_dongusu      ::= ifade "kez" "tekrarla" [ ":" ] blok
                      | ifade "olana" "kadar" "tekrarla" [ ":" ] blok
                      | ( "sürekli" | "surekli" ) "tekrarla" [ ":" ] blok

kir_deyimi          ::= "kır" | "kir"
devam_deyimi        ::= "devam"

secim_deyimi        ::= ( "seç" | "sec" ) ifade [ ":" ] secim_govdesi
                      | ifade [ "değerine" | "degerine" ] ( "göre" | "gore" ) [ ":" ] secim_govdesi

secim_govdesi       ::= [ GİRİNTİ ] { secim_durumu | secim_varsayilan } [ ÇIKINTI ]
secim_durumu        ::= [ "durum" ] secim_deseni [ "ise" ] [ "->" | ":" ] ( deyim | blok )
secim_varsayilan    ::= ( "değilse" | "degilse" | "yoksa" ) [ "->" | ":" ] ( deyim | blok )

/* Seçim deseni (2026-11-30): virgülle ayrılmış tek değerler ve kapalı aralıklar; aralıkta adım yazılamaz (bkz. 4.15). */
secim_deseni        ::= tek_desen { "," tek_desen }
tek_desen           ::= ifade [ ".." ifade ]

/* Değer üreten seçim ifadesi: 'değilse'/'yoksa' dalı zorunlu ve en sonda; her dal tek bir değer üretir. */
secim_ifadesi       ::= ( ( "seç" | "sec" ) ifade | ifade [ "değerine" | "degerine" ] ( "göre" | "gore" ) ) [ ":" ] YENİ_SATIR
                        GİRİNTİ { [ "durum" ] secim_deseni ( "ise" | ":" ) deger_ifadesi YENİ_SATIR }
                        ( "değilse" | "degilse" | "yoksa" ) [ ":" ] deger_ifadesi YENİ_SATIR ÇIKINTI

dene_deyimi         ::= "dene" [ ":" ] blok
                        ( "yakala" | "aksilik" [ "olursa" ] ) [ ad ] [ ":" ] blok

islev_kelimesi      ::= "işlev" | "islev" | "görev" | "gorev" | "eylem" | "işlem" | "islem" | "fonksiyon"
tur_parametre_listesi ::= "[" ad { "," ad } "]"
tur_arguman_listesi ::= "[" tur_ifadesi { "," tur_ifadesi } "]"
islev_tanimi        ::= [ "açık" | "acik" ] islev_kelimesi ad [ tur_parametre_listesi ] "(" [ parametre_listesi ] ")" [ [ ":" ] tur_ifadesi [ "döndürür" | "dondurur" ] | ":" tur_ifadesi ] "=" ifade
                      | [ "açık" | "acik" ] islev_kelimesi ad [ tur_parametre_listesi ] "(" [ parametre_listesi ] ")" [ [ ":" ] tur_ifadesi [ "döndürür" | "dondurur" ] | ":" tur_ifadesi ] [ ":" ] ( parcali_kosul_govdesi | blok )

parametre_listesi   ::= parametre { "," parametre } [ "," ]     /* aynı ad iki kez yazılamaz (2026-12-24) */
parametre           ::= ad [ ":" tur_ifadesi ] [ "=" ifade ]

dondur_kelimesi     ::= "döndür" | "dondur" | "ver" | "üret" | "uret"
dondur_deyimi       ::= dondur_kelimesi [ deger_ifadesi ]
hata_dondur_deyimi  ::= "hata" ( "döndür" | "dondur" ) ifade
sozlesme_deyimi     ::= ifade ( "olmalı" | "olmali" ) [ ifade ]     /* ikinci ifade hata iletisidir (metin) */

kalip_kelimesi      ::= "kalıp" | "kalip" | "hücre" | "hucre"
kalip_tanimi        ::= [ "açık" | "acik" ] [ "sıkışık" | "sikisik" ] kalip_kelimesi ad [ tur_parametre_listesi ] [ ":" ] kalip_govdesi
kalip_govdesi       ::= [ GİRİNTİ ] { deyim | alan_tanimi } [ ÇIKINTI ]
alan_tanimi         ::= ad ":" tur_ifadesi [ "=" ifade ]
suresince_deyimi    ::= ifade ( "süresince" | "suresince" ) ad [ ":" ] blok

kullan_deyimi       ::= "kullan" ifade [ ad "olarak" | "olarak" ad ]
ari_deyimi          ::= ( "arı" | "ari" ) [ "başlat" | "baslat" ] cagri_ifadesi
```

### 3.1 İfade Öncelik ve Birleşme Yönü Tablosu

İfadeler en düşük öncelikten en yüksek önceliğe doğru şu dilbilgisi basamaklarıyla çözümlenir:

| Düzey | İşleç / Yapı | Anlamı | Birleşme Yönü |
| :---: | :--- | :--- | :---: |
| 1 | `=>` | İsimsiz / Kısa İşlev | Sağdan |
| 2 | `->`, `\|>` | Boru Hattı Akışı (Pipeline) | Soldan |
| 2.5 | `boşsa`, `olmazsa` | Yokluk (`belki T`) / Hata Ele Alma (`olmazsa`) ve Sistem Kipi Hata Kanalı (`Sonuç[T, H]`) | Soldan |
| 3 | `veya` | Mantıksal VEYA | Soldan |
| 4 | `ve` | Mantıksal VE | Soldan |
| 5 | `değil`, `!` | Mantıksal DEĞİL (tekli) | Sağdan |
| 6 | `==`, `!=`, `<`, `<=`, `>`, `>=`, `içinde`, `içinde değil` | Karşılaştırma ve Üyelik | Soldan |
| 7 | `+`, `-` | Toplama, Çıkarma | Soldan |
| 8 | `*`, `/`, `//`, `%` | Çarpma, Bölme, Tam Bölme, Kalan | Soldan |
| 9 | `+`, `-` (tekli) | Pozitif / Negatif İşaret | Sağdan |
| 10 | `**` | Üs Alma | Sağdan |
| 11 | `(...)`, `[...]`, `[:]`, `.` | Çağrı, İndeks, Dilim, Nitelik | Soldan |
| 12 | Atomlar | Sayı, Metin, Tanımlayıcı, Dizi, Sözlük | - |

```ebnf
ifade               ::= kisa_islev | kosul_ifadesi
kisa_islev          ::= ( ad | "(" [ parametre_listesi ] ")" ) "=>" ifade
kosul_ifadesi       ::= boru_hatti [ kosul_sonu ifade ( "yoksa" | "değilse" | "degilse" ) [ "eğer" | "eger" ] ifade ]
                      | GİRİNTİ { [ "eğer" | "eger" | "yoksa" | "değilse" | "degilse" ] ifade "ise" ifade YENİ_SATIR }
                        ( "yoksa" | "değilse" | "degilse" ) ifade YENİ_SATIR ÇIKINTI
boru_hatti          ::= bos_birlestirme { ( "->" | "|>" ) bos_birlestirme }
/* Boru hattı: sol değer sağdaki çağrının ilk argümanı olur; argümanlardan biri tam olarak '_' (ya da 'ad: _')
   ise sol değer onun yerine geçer (2026-11-30). Bir adımda en çok bir '_' yazılabilir; '_ + 1' gibi bir
   ifadenin içindeki '_' yer tutucu değildir. Örnek: 10 -> çıkar(_, 3) = çıkar(10, 3); 10 -> çıkar(3, _) = çıkar(3, 10). */
bos_birlestirme     ::= mantiksal_veya { "boşsa" mantiksal_veya
                                       | "olmazsa" ( ( "döndür" | "dondur" )
                                                   | ad "=>" ( hata_dondur_deyimi | mantiksal_veya )
                                                   | mantiksal_veya ) }
mantiksal_veya      ::= mantiksal_ve { "veya" mantiksal_ve }
mantiksal_ve        ::= mantiksal_degil { "ve" mantiksal_degil }
mantiksal_degil     ::= ( "değil" | "degil" | "!" ) mantiksal_degil | karsilastirma
karsilastirma       ::= aralik_ifadesi [ ( "==" | "!=" | "<" | "<=" | ">" | ">=" ) aralik_ifadesi
                                         { ( "==" | "!=" | "<" | "<=" | ">" | ">=" ) aralik_ifadesi }
                                       | "içinde" aralik_ifadesi [ "değil" ]
                                       | aralik_ifadesi "içinde" [ "değil" ] ]
                        [ "değil" | "degil" ]
/* 'renk ["mavi", "sarı"] içinde': koleksiyon yerine yazılan liste indeksle karışmaz; içinde virgül varsa, boşsa ya da
   '[' öncesinde boşluk varsa listedir ('l[0] içinde' indekstir). 'x [1 .. 5] içinde' hatadır: 'x 1 .. 5 içinde' yazılır. */
aralik_ifadesi      ::= ekleme [ ".." ekleme [ ( "adım" | "adim" ) ekleme | ulestirme ] ]
ulestirme           ::= "ikişer" | "2'şer" | "2'ar" | "üçer" | "3'er" | "dörder" | "4'er" | "beşer" | "5'er" | SAYI ( "'şer" | "'ar" | "'er" )
ekleme              ::= carpma { ( "+" | "-" ) carpma }
carpma              ::= tek_terimli { ( "*" | "/" | "//" | "%" ) tek_terimli }
tek_terimli         ::= ( "+" | "-" ) tek_terimli | us_alma
us_alma             ::= cagri_ve_indeks [ "**" tek_terimli ]
cagri_ve_indeks     ::= atom { cagri_eki | indeks_veya_dilim_eki | nitelik_eki }

cagri_eki           ::= [ tur_arguman_listesi ] "(" [ arguman_listesi ] ")" [ bitisik_engelli_ek ]
bitisik_engelli_ek  ::= ( "ma" | "me" ) "(" ifade ")"
/* Not: '[' + virgüllü tür listesi + ']' yalnızca hemen ardından '(' geliyorsa açık tür argümanlı genel çağrıdır; aksi hâlde (örn. 'd[0]', 'islevler[0](x)', 's["a"]') 'indeks_veya_dilim_eki' olarak ayrıştırılır.
   Not: 'bitisik_engelli_ek' yalnızca çağrı kapanış ')' karakterinden hemen sonra aynı satırda boşluksuz gelen küçük harf 'ma'/'me' ve yine aynı satırda boşluksuz '(' ile tek bir koşul ifadesinden oluşur; bir çağrıya birden fazla ')ma'/')me' eki bağlanamaz. 'ma' ve 'me' anahtar kelime değildir. */
arguman_listesi     ::= arguman { "," arguman } [ "," ]
arguman             ::= [ ad ":" ] ifade

indeks_veya_dilim_eki ::= "[" ifade "]"
                        | "[" [ ifade ] ":" [ ifade ] [ ":" [ ifade ] ] "]"
                        | "[" ( "uzaklık" | "uzaklik" ) ":" ifade "]"       /* yalnız sistem kipinde */
/* Dilim Python'daki gibidir (2026-12-01): '[baş:bitiş:adım]', yarı açık (bitiş hariç), uçlar boş bırakılabilir.
   Eski iki ucu dahil '[a .. b]' yazımı sözdizimi hatası verir ve ipucu yeni yazımı önerir ('[1 .. 3]' -> '[1:4]').
   Eğitim kipinde 'uzaklık' sıradan bir addır: 'l[uzaklık:3]' bir dilimdir. 'm[1, 2]' hata + ipucu: 'm[1][2]'. */

nitelik_eki         ::= "." ad

atom                ::= SAYI
                      | METIN
                      | "doğru" | "dogru" | "yanlış" | "yanlis"
                      | "boş" | "bos" | "yok"
                      | ad
                      | "[" [ liste_elemanlari | kume_kurucu_ifadesi ] "]"
                      | "{" [ sozluk_elemanlari | kume_elemanlari | kume_kurucu_ifadesi ] "}"
                      | "(" ifade ")"
                      | ari_deyimi

kume_kurucu_ifadesi ::= ifade "her" ad [ "," ad ] "için" ifade [ ( "içinde" | "içinden" | "arası" ) ] [ "eğer" ifade [ "ise" ] ]
                      | ifade ( "içindeki" | "içinden" | "içinde" | "arası" ) "her" ad [ "," ad ] "için" [ "eğer" ifade "ise" ] ifade [ "eğer" ifade [ "ise" ] ]
liste_elemanlari    ::= ifade { "," ifade } [ "," ]
sozluk_elemanlari   ::= ifade ":" ifade { "," ifade ":" ifade } [ "," ]
kume_elemanlari     ::= ifade { "," ifade } [ "," ]        (* {1, 2, 3}; boş küme: küme() *)
```

---

## 4. Anlam Kuralları (Semantics)

### 4.1 Değerler ve Türler
Petek dinamik tipli bir dildir. `tür(değer)` yerleşik işlevi şu metin dizgilerini üretir:
- `"sayı"`: Tam sayılar (`int`) ve duyarlıklı sayılar (`Decimal`).
- `"metin"`: Karakter dizgileri (`str`).
- `"mantık"`: Mantıksal doğruluk değerleri (`True`, `False`).
- `"boş"`: Değer yokluğu (`None`).
- `"dizi"`: Sıralı ve dinamik eleman koleksiyonları, yani listeler (`list`); `dizi(...)` ve `dizi_mi(x)` ile aynı ad.
- `"sözlük"`: Anahtar-değer haritaları (`dict`).
- `"küme"`: Matematikteki küme (karar: 2026-12-05): aynı eleman bir kez bulunur, ekleme sırası korunur (bkz. §4.17).
- `"kesir"`: Kesin kesir (karar: 2026-12-05): `kesir(1, 3)`; bkz. §4.4.
- `"işlev"`: Kullanıcı tanımlı veya yerleşik fonksiyonlar ile kapanışlar (`KullaniciIslevi`).
- `"kalıp"`: Tanımlanmış sınıf şablonu (`KalipNesnesi`).
- `"hücre<Ad>"`: Kalıptan üretilmiş somut nesne, kalıbın adıyla (`OrnekNesnesi`): `tür(Nokta(1, 2))` → `"hücre<Nokta>"`.
- `"modül"`: `kullan` ile yüklenen modül (`ModulNesnesi`).
- `"arı_görevi"`: Eşzamanlı çalışan arka plan iş parçacığı (`AriGorevi`), `arı başlat` sonucu.
- `"petek_kuyruğu"`: Güvenli mesajlaşma kuyruğu (`PetekKuyrugu`), `petek_kuyruğu()` sonucu.

> **Testler:** `test_petek.py — test_gorev_5_7_tur_fonksiyonu, test_kalip_ve_hucre_nesnesi, test_ari_eszamanliligi, test_ari_kuyruk_coklu_iletisim`

### 4.2 Doğruluk Değerleri (Falsy & Truthy)
Koşul ifadelerinde (`eğer`, `iken`, `olana kadar`, `ve`, `veya`, `değil`) bir değerin mantıksal karşılığı şu kuralla belirlenir:
- **Yanlış (Falsy) Kabul Edilenler:** `yanlış` (`False`), `boş` (`None`), `0` (tam sayı), `0.0` (`Decimal("0")`), boş metin `""`, boş liste `[]`, boş sözlük `{}`.
- **Doğru (Truthy) Kabul Edilenler:** Yukarıdaki liste dışındaki tüm değerler (sıfır olmayan sayılar, eleman içeren listeler/sözlükler, nesneler, işlevler) `doğru` (`True`) sayılır.

> **Testler:** `test_petek.py — test_mantiksal_islemler, test_eger_kosullari, test_sonda_iken_dongusu`

### 4.3 Eşitlik ve Karşılaştırma
- `==` ve `!=` işleçleri değer eşitliğini denetler. Sayılarda `int` ve `Decimal` eşitliği desteklenir (`1 == 1.0` doğrudur).
- `<, <=, >, >=` işleçleri sayı, metin ve dizilerde sıralama yapar. Dizilerde sırayı baştan ilk farklı öğe çifti belirler; biri ötekinin başıysa kısa olan küçüktür (`[1, 2] < [1, 3]`, `[1] < [1, 0]`). Farklı uyumsuz türlerin karşılaştırılması `CalismaZamaniHatasi` fırlatır.
- **Birbirini gösteren ve çok derin yapılar (karar: 2026-12-30):** Kalıp örnekleri, listeler ve sözlükler birbirini ya da kendini içerebilir (birbirine arkadaş iki kişi, üstünü bilen ağaç düğümü, çift bağlı liste, `l[1] = l`). `==`, `!=`, `içinde`, `bul`, `say`, `tekil`, seçim desenleri, `<` ve `sırala` böyle yapılarda ve her derinlikte sonuç verir. Karşılaştırma, incelemekte olduğu bir çiftle yeniden karşılaşınca onu eşit sayıp sürer: iki yapıda aynı yollar izlenince hiçbir yerde farklı bir değere varılmıyorsa yapılar eşittir. Nasıl kuruldukları önemli değildir; aynı değeri taşıyan bir düğümlük halka ile iki düğümlük halka eşittir.
- **Zincirli karşılaştırma (karar: 2026-12-05):** Karşılaştırma işleçleri matematikteki gibi zincirlenir: `0 < x < 10`, `a == b == c`, `1 <= i < n`. `a op1 b op2 c` ifadesi `a op1 b ve b op2 c` anlamına gelir; her terim bir kez ve soldan sağa hesaplanır, bir halka yanlışsa sağındaki terimler hesaplanmaz. Hata, yanlış giden karşılaştırmanın işlecinde gösterilir. Parantezli `(a < b) < c` zincir değildir (önce `a < b` mantık değeri hesaplanır). Sistem kipinde zincirli karşılaştırma desteklenmez.
- **Türkçe Alfabe Sıralaması:** Metinlerin (dizilerin içindekiler dahil) sıralanmasında ve karşılaştırılmasında Türk alfabesi geçerlidir:  
  `a < b < c < ç < d < ... < g < ğ < h < ı < i < ... < o < ö < ... < s < ş < ... < u < ü < v < y < z`.
  Şapkalı harfler (`â -> a`, `î -> i`, `û -> u`) taban harfle birincil düzeyde eşlenir; büyük/küçük harf ayrımı metinler yalnızca aynı harflerden oluştuğunda ikincil ayırıcıdır.

> **Testler:** `test_petek.py — test_turkce_alfabe_siralamasi, test_aritmetik_islemler, test_tasma_ve_derin_yapilar_turkce`, `test_cevirici.py — TestDortMotorVakalari`, `test_derleme.py — TestZincirliKarsilastirmaDerleme, TestDortMotorVakalariDerleme`

### 4.4 Sayılar ve Aritmetik
- **Kesirler (karar: 2026-12-05):** `kesir(pay, payda)` kesin bir kesir kurar ve kendiliğinden sadeleşir (`kesir(2, 4)` → `1/2`); `kesir(0.25)` → `1/4` (ondalığın kesin değeri), `kesir("3/4")` metinden kurar. Kesirle kesir ya da tam sayı işlemleri (`+ - * / // % **`, tam sayı üs) kesin sonuç verir ve kesir kalır: `kesir(1, 3) + kesir(1, 6)` → `1/2`. Kesirle gerçek sayı işlemi gerçek sayı verir (`kesir(1, 3) + 0.5` → `0.833333333333333`). Karşılaştırma ve eşitlik kesindir (`kesir(1, 2) == 0.5` doğru; eşit sayılar aynı sözlük anahtarı/küme elemanıdır). Yazdırma `1/2` (payda 1 ise yalnız pay); `tür(k)` → `"kesir"`. `pay(k)`, `payda(k)`, `kesir_mi(x)`, `sayı(k)` (ondalığa çevirir), `yuvarla`, `mutlak`, `taban`, `tavan`, `karekök`, `toplam`, `ortalama`, `biçimle`, `sinüs`, `yakın_mı` ve öteki sayı yerleşikleri kesirle çalışır (`sayı_mı(k)` doğru); tam sayı bekleyenler (`çift_mi`, `asal_mı`, `kes_böl`, indeks, döngü sınırı) paydası 1 olan kesri tam sayı gibi kabul eder. `sayı_yaz` kesri paydasıyla okur (`kesir(3, 4)` → `"dörtte üç"`); `ek` de okunuşa uyar, yani son okunan paya: `ek(kesir(3, 4), "i")` → `3/4'ü` ("dörtte üçü"). Değeri tam olan kesir de kesir kalır (karar: 2026-12-09): `kesir(4, 2)` ekrana `2` yazar ve `kesir(4, 2) == 2` doğrudur, ama `tür` sonucu `"kesir"`dir ve sonraki bölmeler kesin kalır (`(kesir(1, 2) + kesir(1, 2)) / 3` → `1/3`); kesirden çıkıp sayıyla sürdürmek için `sayı(k)`. Derlenmiş programda (`petek derle`) kesrin payı ve paydası 64 bittir; aşan sonuç açık bir taşma hatasıyla durur.
- **İki Sayı Türü:** Tam sayılar (`int`) ve ondalıklı sayılar (`Decimal`). Petek'te okul matematiği kuralları geçerlidir; Python'un kayan noktalı `float` türünün ikili taban yuvarlama kusurları dile sızdırılmaz.
- **Tam sayılar sınırsızdır (karar: 2026-12-12):** `2 ** 20000` hesaplanır ve 6021 basamağıyla yazdırılır; `sayı(...)`, `json_çöz` ve kaynaktaki uzun sayılar için de basamak sınırı yoktur (Python'un 4300 basamaklık tam sayı ↔ metin sınırı Petek'e geçmez). Yalnız web oyun alanı bu sınırı korur (bkz. §4.13). Derlenmiş programda tam sayılar 64 bittir (`docs/DERLEME.md`).
- **Bölme (`/`):** Her zaman duyarlıklı bölme yapar; sonuç tamsa tam sayıdır (`4 / 2` → `2`), değilse 28 basamaklı ondalık (`1 / 3` ekrana `0.333333333333333` yazılır). `%` ve `**` da tam çıkan sonucu tam sayı yapar; `+`, `-`, `*` ise ondalık işlenenle ondalık kalır (`1.5 + 0.5` ondalık `2.0`'dır, ekrana `2` yazılır). Ayrım kesirle işlemde görünür: tam sayı ile kesir kesir verir (`(4 / 2) + kesir(1, 3)` → `7/3`), ondalık ile kesir ondalık (`2.0 + kesir(1, 3)` → `2.33333333333333`). Sıfıra bölme `CalismaZamaniHatasi` verir.
- **Tam Bölme (`//`) ve Kalan (`%`):** Tam sayılı bölme ve kalan işlemlerini yapar. Tam sayılarda `int`, ondalıklarda `Decimal` üretir.
- **Üs Alma (`**`):** Sağdan birleşimlidir (`2 ** 3 ** 2` -> `2 ** 9 = 512`); tekli eksiden önce bağlanır (`-2 ** 2` -> `-4`). Her sayının sıfırıncı kuvveti 1'dir, sıfırınki de (`0 ** 0`, `0.0 ** 0`). Tam sayı ya da kesir sonucunun yaklaşık 80 milyondan (2²⁸ ikili) çok basamağı olacaksa işlem yapılmadan `Üs almanın sonucu çok büyük: …` hatası verilir (`9 ** 9 ** 9`).
- **Normalize Gösterim:** Sayılar metne çevrilirken ve ekrana yazdırılırken en çok 15 anlamlı basamakla yuvarlanır ve `1e+20` gibi bilimsel üslü gösterim yerine açık basamaklar yazılır (`sayi_metinlestir`).
- **Okul Yuvarlaması:** `yuvarla(sayı, basamak=0)` işlevi okul matematiğindeki "yarım yukarı" (`ROUND_HALF_UP`) kuralıyla çalışır (örn. `2.5 -> 3`, `-2.5 -> -3`).

> **Testler:** `test_petek.py — test_gorev_5_7_ondalik_ve_decimal, test_gorev_5_7_bolme, test_gorev_5_7_gosterim_kurallari, test_gorev_5_7_taban_bolme_ve_mod, test_gorev_5_7_us_alma, test_gorev_5_7_float_sizmamali, test_gorev_5_7_okul_yuvarlamasi`

### 4.5 Metin ve `+` Kuralları
- `metin + metin`: İki metni birleştirir (`"bal" + "kaymak"` -> `"balkaymak"`).
- `metin + sayı` veya `sayı + metin`: **YASAKTIR.** Çalışma zamanı hatası verir. Hata iletisi kullanıcıya metin içi enterpolasyonu (`"{sayı}"`) veya `metin(sayı)` dönüşümünü önerir.
- `metin * sayı`: Metni belirtilen tamsayı adetince tekrarlar.

> **Testler:** `test_petek.py — test_metin_birlestirme_turkce_bicim, test_metin_toplama_hatalari_ve_ipucu`

### 4.6 Sayma Modeli (0'dan Başlayan İndeks, İki Ucu Dahil Aralık ve Dilim)
- **0 Tabanlı İndeksleme (karar: 2026-12-01):** Liste ve metin elemanları 0'dan başlanarak indekslenir: indeks, elemanın baştan uzaklığıdır (`liste[0]` ilk, `liste[1]` ikinci elemandır). Son geçerli pozitif indeks `uzunluk(liste) - 1`'dir; `liste[uzunluk(liste)]` sınır dışıdır. Sınır dışı erişim `"İndeks sınırların dışında: <i>"` (atamada `"Liste boyutu aşıldı: indeks <i>"`) hatasını, ipucu olarak da geçerli aralığı verir: `"Uzunluk 3; geçerli indeksler 0 ile 2 arası (sondan: -1 ile -3)."`. Aynı kural `çıkar`/`sil` konumu, iki değişkenli döngünün indeksi (`her i, x içinde liste` → `i` 0'dan başlar), sistem kipi ve dört motorun hepsi için geçerlidir. (2026-12-01'den önce indeksler 1'den başlıyordu ve `liste[0]` hataydı.)
- **İki Ucu Dahil Aralık:** `1 .. 5` aralığı 1, 2, 3, 4, 5 sayılarını üretir (iki uç da dahildir; sayma, döngü ve seçim desenleri içindir). Bir listenin bütün indeksleri `0 .. uzunluk(liste) - 1` aralığıdır; indekse gerek yoksa doğrudan `her x içinde liste` ya da `her i, x içinde liste` kullanılır. Aralık bir liste değeridir: `[1 .. 5]` bu listeyi tek öğe olarak tutan bir listedir (`petek denetle` uyarır).
- **Python Dilimi (yarı açık, karar: 2026-12-01):** `liste[baş:bitiş:adım]` Python'daki gibidir: başlangıç dahil, **bitiş hariç**; uçlar ve adım boş bırakılabilir, negatifler sondan sayar, taşan uçlar kırpılır, `boş` değerli uç verilmemiş sayılır, adım 0 hatadır. `liste[0:3]` ilk üç, `liste[-2:]` son iki, `liste[1:-1]` baş ve son hariç, `liste[::2]` ikişer atlayarak, `liste[::-1]` ters; `liste[:k] + liste[k:]` her zaman listenin tamamıdır. Eski iki ucu dahil `liste[a .. b]` yazımı **sözdizimi hatasıdır** ve ipucu kullanıcının yazdığından yeni yazımı üretir (`'[1 .. 3]' yerine '[1:4]' yaz.`, `'[.. adım -1]' yerine '[::-1]' yaz.`); dilimlerde üleştirme (`ikişer`) yerine sayısal adım yazılır. Sistem kipinde adımlı dilim desteklenmez (açık hata).
- **Aralık Yönü ve Boş Aralık Kuralı (`a .. b`):** Başlangıç bitişten büyük olduğunda (`a > b`), liste kendiliğinden ters dönmez; boş liste `[]` üretir (bu davranış `0 .. uzunluk(liste) - 1` kullanımında listenin boş olması durumunda döngüye girilmemesini garanti altına alır). Geri sayım için açık negatif adım (`5 .. 1 adım -1`) veya `ters(1 .. 5)` kullanılmalıdır. İki uç da sayı değişmezi olduğunda ve açık negatif adım verilmediğinde (`5 .. 1` veya `5 .. 1 ikişer`), çalışma zamanında bilgilendirici uyarı verilir:
  `"5 .. 1 boş bir aralıktır. Geri saymak için '5 .. 1 adım -1' ya da 'ters(1 .. 5)' yaz."`
  Uçlardan biri değişken olduğunda (`5 .. n`) dinamik aralık güvenliği gereği uyarı basılmaz. İki motor (yorumlayıcı ve `--hızlı` çevirici) aynı uyarıyı üretir.
- **Negatif İndeks:** Listenin sonundan geriye doğru sayar (`liste[-1]` son elemandır).

> **Testler:** `test_petek.py — test_gorev_5_2_indeksleme, test_gorev_5_2_dilimleme, test_dilimleme, test_yeni_aralik_dongusu, test_dongu_yap_iki_nokta_birlikte, test_dongu_ici_kir_ve_devam_gecerli, test_07_bos_aralik_uyarisi_yorumlayici_ve_cevirici, test_cevirici.py — test_hata_24_b2_bos_aralik_uyarisi`

### 4.7 Kapsam ve Bağlama Kuralları
- **Yerel ve Dış Kapsam:** Bir işlev kendi yerel ortamında yeni bir değişken tanımlamak istediğinde `değişken x = ...` sözdizimini kullanmalıdır.
- **Dış Değişkene `=` Uyarısı:** Bir işlev içinde önceden yerel bildirilmemiş bir ada doğrudan `=` ile atama yapılırsa ve bu ad bir dış kapsamda tanımlıysa, Petek bunu dış değişkene müdahale uyarısı olarak algılar ve standart uyarı akışına tek seferlik kapsam uyarısı basar.
- **Yerleşik adları dış değişken değildir (karar: 2026-12-24):** Hâlâ yerleşiğe bağlı bir ada (`toplam`, `say`, `uzunluk`, `pi` ...) işlev içinde atama yapmak uyarısız yerel bir değişken oluşturur; yerleşik değişmez. Ad işlevde ilk değerini alana dek yerleşiği gösterir: `toplam = toplam(l)` çalışır, sonraki `toplam(l)` çağrısı `'toplam' bir işlev değildir (sayı türünde).` hatasını verir. Program ya da `kullan` ile yüklenen bir kovan bu adı üst düzeyde bağladıysa (`toplam = 0`, `işlev toplam(...)`) ad artık sıradan bir dış değişkendir. `toplam += x`, ad hâlâ yerleşiğe bağlıysa hatadır; ipucu başlangıç değeri vermeyi söyler.
- **Bloklar kapsam açmaz:** `eğer`, döngü, `değerine göre`, `dene` ve `süresince` bloklarında atanan ad, bulunduğu işlevin ya da üst düzeyin değişkenidir ve bloktan sonra da görünür. Yalnız `yakala h` ile `süresince k` satırındaki ad bloğa yereldir (§4.10, §10.16).
- **Kapanışlar (Lexical Closures):** İç içe işlevler, tanımlandıkları andaki dış kapsam değişkenlerine erişebilir ve onları saklar.

> **Testler:** `test_cevirici.py — TestYerlesikAdliDegisken, TestSuresince`, `test_denetle.py — TestDenetleYerlesikAdSuresinceVeKumeKurucu`, `test_derleme.py — TestYerlesikAdliDegiskenDerleme`, `test_ogretici_motor.py — test_54_yerlesik_adli_degisken_ve_kume_kurucu`, `test_petek.py — test_kapsam_uyarisi_dis_degisken_atama, test_kapsam_uyarisi_degisken_tanimi_uyari_vermez, test_kapsam_uyarisi_bilesik_atama_uyari_vermez, test_islevler_ve_kapanis`

### 4.8 İşlev Çağrısı ve Argüman Eşleme
- **Konumsal ve Adlı Argümanlar:** `f(1, 2, ad: "Ali")`. Adlı argüman `ad: değer` biçiminde yazılır (`=` değil). Adlı argümanlardan sonra konumsal argüman yazılamaz. Argümanlar yazıldıkları sırayla hesaplanır. Sert anahtar kelimelerden yalnız `işlev` argüman adı olabilir (`eşle(l, işlev: f)`).
- **Parametre Adları:** Bir parametre listesinde aynı ad iki kez yazılamaz (`işlev f(a, a)` ve `(a, a) => a` sözdizimi hatasıdır). Eskiden sonraki argüman öncekini sessizce eziyordu.
- **Hal Ekli Adlı Argümanlar:** Çağrılarda adlı argümanlar Türkçe hal ekleriyle ve ünsüz yumuşamasıyla yazılabilir (`aralık(başlangıçtan: 1, bitişe: 10)`, `aktar(kaynaktan: a, hedefe: b)`).
- **Tek Satır İfade İşlevi (`=`):** `işlev kare(x) = x ** 2` veya `görev topla(a, b) = a + b`. Blok açmadan ve `döndür` anahtar kelimesi kullanmadan doğrudan ifade sonucu döndürülür.
- **Parçalı İşlev Gövdesi:** Gövdede açık `döndür` olmadan ardışık `koşul ise ifade` satırları ve `yoksa ifade` yazılarak matematiksel parçalı fonksiyonlar tanımlanabilir.
- **`doğrula()`:** `doğrula(koşul, mesaj=boş)` (`dogrula`): Koşul doğruysa `boş` döner; yanlışsa `DogrulamaHatasi` fırlatır. `petek test` sınav aracıyla test yürütmek için kullanılır.
- **Varsayılan Argümanların Taze Hesaplanması:** Fonksiyona parametre varsayılanı tanımlandığında (`işlev f(x, l=[])`), varsayılan değer tanım anında değil, çağrı sırasında parametre eksik kaldığında sıfırdan yeniden hesaplanır (Python'ın değişebilir varsayılan argüman hatası Petek'te yaşanmaz).
- **ASCII Katlama:** Argüman adları çağrılırken Türkçe-ASCII farkları tolere edilir (örn. `baslangic` adı `başlangıç` parametresine bağlanır).
- **İfade Olan Çağrı Hedefi:** Çağrılan değer bir indeks ya da nitelik erişimiyle bulunabilir (`islevler[i](5)`, `s["topla"](1, 2)`, `k.l[0](x)`): önce değer bulunur, sonra çağrılır. Eğitim kipinde `ad[...](...)` her zaman indeks + çağrıdır (tür argümanlı genel çağrı yalnız sistem kipindedir, §10.20). İşlev indekslenemez: `f[0](5)` `işlev türünde indeks erişimi yapılamaz.` hatasını verir.
- **Çağrı Engelleme Eki (`)ma(koşul)` / `)me(koşul)`):** Herhangi bir işlev, metot veya UFCS çağrısının kapanış parantezine boşluksuz bitişik küçük harf `ma(...)` veya `me(...)` eklenebilir (`vur()ma(yaş < 18)`, `kaydet(isim, yaş)me(isim == boş)`, `oyuncu.vur(hedef)ma(mermi == 0)`). Önce `koşul` doğruluk kuralıyla (`dogru_mu`) değerlendirilir; koşul doğruysa çağrı **kısa devreyle** atlanır (ne alıcı, ne işlev hedefi, ne de argümanlar çalışır) ve `boş` döner. Koşul yanlışsa çağrı olağan biçimde çalışır ve kendi değerini döndürür. Boru hattında (`isim |> kaydet(yaş)me(isim == boş)`) sol ifade iç çağrının ilk argümanı olur; `arı başlat vur()ma(koşul)` biçiminde koşul çağıran iş parçacığında değerlendirilir ve doğruysa iş parçacığı başlatılmadan `boş` döner. `ma` ve `me` anahtar kelime değildir; değişken/işlev adı olarak kullanılabilir. Sistem kipinde (`# kip: sistem`) desteklenmez.
- **Yan Etki / Akış Sürdürme Eki (`)ıp` / `)ip` / `)up` / `)üp`; ünlüden sonra `)yıp` / `)yip` / `)yup` / `)yüp`):** Çağrının kapanış parantezine aynı satırda boşluksuz eklenir; parantezli argüman almaz (`f(x)ıp(y)` sözdizimi hatasıdır). Biçim çağrılan adın son ünlüsüne uyar (`sırala(l)yıp`, `liste.ekle(x)yip`, `kur()up`, `böl(x)üp`); sekiz biçimin anlamı aynıdır, ünlü uyumu denetlenmez. Çağrının alıcısı (`liste.ekle(x)yip`) veya ilk konumsal argümanı (`ekle(liste, x)yip`; boru hattında sol değer ilk argümandır) **bir kez** hesaplanır (`v`), çağrı çalıştırılır, dönüş değeri atılır ve `v` geri döndürülür. Alıcısı ve konumsal argümanı olmayan çağrıda (`f()ıp`) hata verir. Ek adları anahtar kelime değildir. Eski `)arak` / `)erek` / `)yarak` / `)yerek` yazımı sözdizimi hatasıdır; ipucu çağrının adından uygun biçimi önerir (`'ekle(...)yerek' yerine 'ekle(...)yip' yaz.`, adda ünlü yoksa kuralı anlatır). Sistem kipinde desteklenmez.
- **Boş-Olmayan Sonucu Zincirleme Eki (`)ince(...)`):** Çağrının kapanış parantezine aynı satırda boşluksuz `ınca`/`ince`/`unca`/`ünce`/`yınca`/`yince`/`yunca`/`yünce` (ve ASCII `inca`/`yinca`/`yunca`) ve hemen ardından boşluksuz `(işleyici)` gelir (`kullanıcı_bul(id)unca(selamla)`, `sayı_bul(k)unca(x => x * 2) boşsa 0`). Önce iç çağrı çalışır; sonuç `boş` ise işleyici ifade hiç değerlendirilmeden `boş` döner; `boş` değilse `işleyici(sonuç)` çağrılıp sonucu üretilir. Boru hattında sol ifade iç çağrının ilk argümanı olur. Aynı tek çağrıya birden fazla çağrı sonu eki (`)ma`, `)ıp`, `)ince`) zincirlenemez. Ek adları anahtar kelime değildir. Sistem kipinde desteklenmez.
- **Ölçüt ve Alan Ortaklığı Çağrısı (`<ad>_daş(...)` / `_deş` / `_taş` / `_teş`):** Kapsamda veya alıcı kalıbın metotlarında doğrudan `<ad>_daş` (veya ASCII eşdeğeri `_das`/`_des`/`_tas`/`_tes`) tanımlıysa her zaman doğrudan tanım çalışır (`arkadaş`, `yoldaş` gibi kullanıcı tanımları gölgelenmez). Doğrudan tanım yoksa en az 1 karakterlik `<ad>` kökü çözümlenir:
  - **Kalıp alanı ortaklığı (`a.<alan>_daş(b, ...)`):** `a` bir kalıp örneği ve `<alan>` o kalıbın alanıysa en az 1 konumsal argüman zorunludur (adlı argüman kullanılamaz). `a.<alan>` bir kez okunur ve soldan sağa her `bi` için `v0 == bi.<alan>` kısa devreyle sınanır (sözlüklerde nokta erişimi açılmaz).
  - **İşlev / UFCS ortaklığı (`<işlev>_daş(a, b, ..., **adlı)` veya `a.<işlev>_daş(b, ..., **adlı)`):** Görünür `<işlev>` için toplam en az 2 aday zorunludur. Adlı argüman ifadeleri soldan sağa bir kez hesaplanıp her çağrıya verilir (`yuvarla_daş(x, y, basamak: 2)`). İlk adayın sonucu bir kez hesaplanır, diğer adaylarla soldan sağa kısa devreyle `==` karşılaştırılır. Sistem kipinde desteklenmez.

> **Testler:** `test_petek.py — test_cagrida_adli_arguman_temel_ve_farkli_islev_kelimeleri, test_varsayilan_deger_her_cagrida_yeniden_hesaplanir, test_ascii_katlama, test_yerlesikler_adli_argumanlar, test_04_deney4_parcali_ve_ifade_odakli_islevler, test_01_dogrula_yerlesik_basarili, test_02_dogrula_yerlesik_basarisiz, TestOneri91`

### 4.9 Kalıplar ve Nesne Yönelimi
- `kalıp Ad:` veya `hücre Ad:` ile nesne şablonu oluşturulur.
- Gövdede yer alan doğrudan atamalar nesnenin varsayılan alanlarını, işlev tanımları ise nesnenin metotlarını oluşturur.
- **Alanın başlangıç değeri (2026-12-24):** Değerler nesne oluşurken, kurucudan önce, yazılış sırasıyla hesaplanır; her alan değeri verildiği satırda oluşur. Değer, önceki alanları yalın adla ya da `bu.ad` / `kendisi.ad` ile okuyabilir (`alan = bu.en * bu.boy`). Henüz oluşmamış alanı okumak çalışma hatasıdır ve ipucu bunu söyler (`'en' alanı burada henüz oluşmadı: ...`). Kurucuya verilen değerler alanlara sonra yazılır: `en = 2`, `alan = bu.en * 3` ise `Kutu(5).alan` 6'dır. Derlenmiş programda `bu` başlangıç değerinde yalnız önceki bir alanı doğrudan okumak için kullanılabilir (`docs/DERLEME.md`).
- **Kurucu Metot (`kur` veya `başlat`):** Varsa nesne örneği çağrılırken ilk olarak çalıştırılır. Kurucu adları yalnız `kur`, `başlat` ve ASCII yazımı `baslat`'tır; başka adlı metotlar (`oluştur` gibi) sıradan metottur. Bir kalıbın tek kurucusu olur: bu adlardan ikisi aynı kalıpta tanımlanırsa sözdizimi hatası verilir (`Bir kalıbın tek kurucusu olur: 'kur' ve 'başlat' birlikte tanımlanamaz.`). Sistem kipinde kurucu yalnız `kur`'dur (§10.8).
- **Kendiliğinden Kurucu (Synthesized Constructor):** Kalıpta açıkça `kur` veya `başlat` yazılmamışsa, kalıbın alanları sırasıyla veya adlı argümanlarla nesne başlatılırken otomatik doldurulabilir (`Kovan(isim: "Kafkas", bal: 10)`).
- **`bu` ve `kendisi`:** Nesne metotlarında geçerli nesne örneğine erişmek için `bu.alan` veya `kendisi.alan` sözdizimi kullanılır; kalıbın dışında ikisi de tanımsız addır. Alıcı parametre listesinde açıkça yazılsa da (`işlev f(bu)` ya da `işlev f(kendisi)`) iki ad da nesneyi gösterir; bu adlardan biri ayrıca sıradan bir parametre olarak yazılmışsa (`işlev f(bu, kendisi)`) o ad parametrenin değerini alır.
- **Kalıtım yok:** Bir kalıp başka bir kalıptan türetilemez. Kalıp adından (ve varsa tür parametrelerinden) sonra parantez gelirse sözdizimi hatası verilir: içi büyük harfle başlayan bir ad ya da ad listesiyse (`kalıp Kedi(Hayvan):`) `Petek'te kalıtım yok: bir kalıp başka bir kalıptan türetilemez.`, değilse (`kalıp Nokta(x, y):`) `Kalıp adından sonra parantez gelmez; alanlar kalıbın içinde yazılır.` İpucu parantezsiz başlığı ve ortak parçanın alan olarak eklenmesini önerir (`hayvan = Hayvan()`; sistem kipinde `hayvan: Hayvan`).
- **Kalıp değeri:** Kalıbın adı bir değerdir: `tür(Nokta)` → `"kalıp"`, `yaz(Nokta)` → `<kalıp Nokta>`. Değişkene, listeye ya da sözlüğe konabilir, işleve verilebilir; çağrılınca nesne oluşturur (`f = Nokta`, `f(1, 2)`, `eşle(sayılar, Nokta)`). `==` aynı tanımın aynı çalışmasından gelen kalıpları eşit sayar.
- **Yapısal eşitlik:** Eğitim kipinde aynı kalıptan iki örnek alan adları ve alan değerleri özyinelemeli olarak eşitse `==` ile eşit sayılır (`Nokta(1, 2) == Nokta(1, 2)` → `doğru`); farklı kalıpların örnekleri eşit değildir (`A(1) == B(1)` → `yanlış`). Birbirini gösteren örneklerin eşitliği §4.3'tedir. Kalıp örnekleri değiştirilebilir olduğundan diziler ve sözlükler gibi sözlük anahtarı ya da küme elemanı olamaz.
- **Olmayan alan ya da metot:** Kalıp örneğinde bulunmayan bir ada erişim (`ö.yass`, `ö.yass()`) çalışma hatasıdır: `'Öğrenci' nesnesinde 'yass' adında bir özellik veya metot bulunamadı.` İpucu, örneğin alanları (eklenme sırasıyla) ve ardından kalıbın metotları arasından tanımsız adlardaki ölçütle (§9.5) en yakın adı önerir ve bu adları listeler: `Bunu mu demek istedin: 'yaş'? Mevcut özellikler: ["ad", "yaş"]` (yakın ad yoksa yalnız liste). Dört çalıştırma yolu aynı iletiyi verir; derlenmiş program o satır çalıştığında durur.

> **Testler:** `test_petek.py — test_kalip_ve_hucre_nesnesi, test_kendiliginden_kurucu_uc_kullanim, test_tanimli_kurucu_ve_adli_arguman, test_kalip_nitelik_atama_ve_coklu_ornekler, TestAdOnerisiVeKalitim, TestKalipYapisalEsitlik, TestKurucuAdlariVeNitelikOnerisi`, `test_cevirici.py — TestCeviriciNitelikOnerisi`, `test_derleme.py — TestNitelikOnerisiDerleme`

### 4.10 Hatalar ve İstisna Modeli
- Çalışma zamanında oluşan hatalar `dene ... yakala [hata]:` veya `dene ... aksilik olursa [hata]:` bloklarıyla yakalanabilir.
- **İç hatalar yakalanmaz:** `dene` ve `olmazsa` Petek'in çalışma hatalarını ve Türkçeye çevrilen bilinen sistem hatalarını (sıfıra bölme, dönüşüm, dosya, özyineleme ve bellek sınırı...) yakalar. Petek'in tanımadığı bir iç hata (`Beklenmeyen iç hata (...)`, yani yorumlayıcının kendi hatası) yakalanmaz: program durur ve hata görünür kalır (kullanıcının `yakala` bloğunda kaybolmaz, bildirilebilir). Dört motor aynı sınırı çizer: yorumlayıcı ve `--hızlı` için tek kaynak `hata.ic_hata_mi`, tarayıcı motoru yalnız kendi Petek hatalarını, derlenmiş program yalnız Petek tuzaklarını yakalar.
- **Hata değişkeni bloğa yereldir:** `yakala h` (ya da `aksilik olursa h`) bloğunda `h` hata metnine bağlanır ve yalnız o bloğun içinde görünür; ad yazılmazsa örtük ad `hata`'dır. Dıştaki aynı adlı değişken (sabit, parametre ya da yerleşik adı da olsa) blok boyunca gölgelenir ve bloktan sonra değişmeden geri gelir; daha önce tanımlı değilse bloktan sonra `h` tanımsızdır. Değişken bloğun her çalışmasında yeniden bağlanır ve blokta ona atama yapılabilir (kapsam uyarısı verilmez). Bloktaki öteki atamalar her zamanki gibi bulunduğu kapsama (işleve ya da üst düzeye) yazılır. Blokta tanımlanan bir iç işlev ya da kısa işlev hata değişkenini kullanırsa bloğun o çalışmasındaki iletiyi saklar. `--hızlı` ve `petek derle` iki durumu açık iletiyle reddeder: blokta tanımlanan iç işlevin ya da kalıbın hata değişkenine erişmesi ve blokta hata değişkeniyle aynı adlı yeni bir bildirim (`değişken`, `sabit`, döngü değişkeni, `işlev`, `kalıp`, `süresince`, `kullan … olarak`). Kısa işlev değişkeni ikisinde de kullanabilir; yalnız döngüdeki blokta birer kısıt vardır: `petek derle` döngünün bir işlevin içinde olmasını ister, `--hızlı` değişkene blokta yeni değer verilmemesini.
- **Tek Satır Hata Ele Alma (`ifade olmazsa ...`):** Eğitim kipinde `boşsa` ile aynı öncelik ve soldan birleşimle çalışır; yakalama sözleşmesi `dene/yakala` ile birebir aynıdır (`döndür`/`kır`/`devam`, zaman aşımı, `BrokenPipeError` ve derlenmiş programın bilinen fark tuzakları yakalanmaz). Sol ifade hata vermeden çalışırsa değeri döner ve sağ taraf değerlendirilmez. Hata oluşursa:
  - `ifade olmazsa varsayılan`: sağ ifade değerlendirilip döner (`sayı(girdi) olmazsa 0`).
  - `ifade olmazsa h => ifade`: yeni çocuk kapsamda `h` sabiti hata metnine bağlanır (dış kapsamı kirletmez) ve sağ ifade değerlendirilir (`dosya_oku(yol) olmazsa h => "Hata: {h}"`).
  - `ifade olmazsa döndür`: yalnızca işlev içinde geçerlidir (üst düzeyde açık hata verir); işlevden `boş` döndürür (`veri = json_çöz(m) olmazsa döndür`). Sistem kipindeki `Sonuç[T, H]` anlamı ayrı olarak korunur.
- Kullanıcı `hata_fırlat("Hata mesajı")` ile özel çalışma zamanı hatası tetikleyebilir.
- **Özyineleme Sınırı:** Sonsuz özyinelemeleri yakalamak için çağrı derinliği sınırlıdır (başvuru yorumlayıcısında yaklaşık 2.000 iç içe çağrı). Aşılınca eğitici bir hata iletisi basılır (`'f' işlevi kendini çok fazla çağırdı`); bu hata `dene` ile yakalanabilir. Derlenmiş programda (`petek derle`) sınır yığın boyutuna bağlıdır ve aşılması `dene` ile yakalanmayan, açık iletili bir bilinen farktır (`docs/DERLEME.md`).
- Temel Hata Sınıfları: `SozcukHatasi`, `SozdizimHatasi`, `CalismaZamaniHatasi`, `DogrulamaHatasi` (`CalismaZamaniHatasi` alt sınıfı).
- **Hata iletileri standart hataya (`stderr`) yazılır.** Yakalanmayan hata programı `1` koduyla durdurur; ileti, o ana dek yazılan çıktı boşaltıldıktan sonra standart hataya gider, programın çıktısı standart çıktıda kalır. Yorumlayıcı, `--hızlı` ve derlenmiş program aynıdır.
- **İleti hatanın oluştuğu yeri gösterir.** `kullan` ile yüklenen bir dosyadaki işlevin içinde oluşan hata o dosyanın adını ve satırını, `l.eşle(f)` gibi bir çağrıda `f`'nin gövdesinde oluşan hata `f`'nin satırını verir. Yanlış argümanla yapılan çağrıda (eksik, fazla ya da bilinmeyen adlı argüman) yer çağrının satırıdır; işlev, kalıp ya da metot başka bir dosyada tanımlı olsa da çağıran dosya gösterilir. Yorumlayıcı ve `--hızlı` aynı yeri verir (`--hızlı`'da sütun yoktur), derlenmiş program da çalışırken aynıdır; `petek test` sınav işlevindeki hatayı bu yerle bildirir.
- **Hata iletileri Türkçedir.** Python'dan ya da işletim sisteminden gelen hatalar da kullanıcıya ham İngilizce iletiyle değil, Türkçe karşılığıyla gösterilir (`hata.istisna_turkce`). Dosya hataları `'yol' dosyası okunamadı: erişim izni yok.` kalıbındadır (eylemler: `dosyası okunamadı`, `dosyasına yazılamadı`, `dosyasına ekleme yapılamadı`, `dosyası silinemedi`, `kovanı (modülü) okunamadı`); UTF-8 olmayan dosya `içerik UTF-8 biçiminde değil` iletisini verir. JSON hataları satır ve sütunla verilir (`Geçersiz JSON metni: bir değer bekleniyordu (satır 1, sütun 1).`). Çok derin iç içe yapılar ve bellek tükenmesi gibi beklenmeyen durumlar da konumlu Türkçe bir çalışma hatasıdır. Tanınmayan bir iç hata `Beklenmeyen iç hata (...)` çerçevesiyle, hata bildirimi için teknik ayrıntısıyla gösterilir; komut satırında `PETEK_HATA_AYIKLA=1` Python ayrıntısını (traceback) açar: beklenmeyen istisna olduğu gibi yükselir; Türkçe iletiye çevrilmiş bir iç hatanın (ör. yerleşik içindeki `KeyError`) altındaki Python dökümü de iletinin ardından `stderr`'e yazılır. Derlenmiş program aynı iletileri birebir verir.

> **Testler:** `test_petek.py — TestHataAkisiVeCikisKodu, TestSinavHataKonumu, test_dene_yakala_hata_yonetimi, test_hata_firlatma, test_ozyineleme_siniri_mesaji, test_dongu_disi_kir_ve_devam, TestOneri91, TestTurkceCalismaHatalari, TestYakalaDegiskeniYerel`, `test_derleme.py — test_turkce_calisma_hatalari_yorumlayici_ile_ayni, TestYakalaYerelDerleme`, `test_cevirici.py — TestCeviriciYakalaYerel, TestCeviriciKovanHataKonumu`, `test_ogretici_motor.py — test_39_yakala_degiskeni_bloga_yerel`, `test_editor.py — test_lsp_yakala_degiskeni_bloga_yerel`

### 4.11 Modüller ve `kullan`
- `kullan "dosya.bal"` veya `kullan modul` deyimi harici dosyaları ve dahili `"cizim"` kovanını ortama yükler.
- **Arama Sırası:** Önce `kullan` satırının bulunduğu dosyanın dizini (yüklenen bir kovandaki `kullan` için o kovanın dizini), ardından çalışma dizini, sonra `PETEK_YOL` dizinleri taranır. `.bal` uzantısı verilmediyse otomatik eklenir; paket klasörü olarak `<ad>/<ad>.bal` da aranır. Bulunamayan kovanın iletisi aranan dosya adını ve bakılan yerleri söyler.
- **Program Başına Tek Yükleme:** Her `.bal` dosyası çözülmüş gerçek yoluyla (simge bağları çözülür) program başına **bir kez** yüklenir. Ana program da bu tablodadır. Dosyanın üst düzey kodu ona ulaşan ilk `kullan`da bir kez çalışır; sonraki `kullan`lar (başka dosyadan, döngüden, işlevden ya da arıdan) dosyayı yeniden çalıştırmaz, aynı kovanı verir. Kovanın kalıpları, işlevleri ve değişkenleri program boyunca tektir (iki yoldan gelen aynı kalıp aynı türdür). Yükleme bir hatayla yarıda kalırsa dosya yüklenmemiş sayılır ve sonraki `kullan` yeniden dener.
- **Canlı Ad Alanı ve Takma Adsız `kullan`:** `kullan "dosya.bal" takma_ad olarak` veya `kullan modul takma_ad olarak` (eski `kullan "dosya.bal" olarak takma_ad` sırası eş yazım olarak kabul edilir) biçiminde modülün tanımları çağıran kapsama dökülmez; `takma_ad` kovanın **canlı** ad alanıdır: `takma_ad.n` güncel değeri okur, `takma_ad.n = 5` kovanın değişkenini değiştirir, `sabit`e atama dosyanın kendi içindekiyle aynı iletiyle hatadır (`'ÜST' bir sabittir, değeri sonradan değiştirilemez.`). Takma ad verilmezse kovanın o andaki adları değerleriyle kopyalanarak kapsama bağlanır ve kovanın kendi kısa adıyla canlı ad alanı da bağlanır; aynı kovana yeniden yazılan takma adsız `kullan` dosyayı yeniden çalıştırmadan güncel değerleri yeniden bağlar; aynı adı birden çok farklı `kullan` getirirse sonra yüklenen geçerlidir. Sistem kipinde (dondurulmuş katman) yalnız `kullan "modul" olarak m` biçimi geçerlidir.
- **Dairesel Kullanım ve Kendini Yükleme:** Yüklenmekte olan bir dosya dolaylı olarak yeniden istenirse (`a.bal → b.bal → a.bal`) ikinci kez çalıştırılmaz, o ana kadar tanımladığı adlarla aynı kovan verilir. Henüz tanımlanmamış bir ada erişim `'f' henüz tanımlanmadı: 'a.bal' hâlâ yükleniyor.` hatasıyla durur ve ipucu döngü zincirini söyler (`a.bal → b.bal → a.bal`). Bir dosyanın doğrudan kendini yüklemesi `'ana.bal' kendini yükleyemez: zaten çalışıyor.` hatasıdır. Ayrı dosyaların iç içe yükleme zinciri en çok 200 derinlikte sınırlıdır. `petek denetle` ve editör doğrudan kendini yüklemeyi hata, dairesel `kullan`ı uyarı olarak bildirir. `petek derle` dairesel `kullan`ı derlerken açıkça reddeder.
- **Program Sınırı, Etkileşimli Yenileme ve Arılar:** Her `petek` çalıştırması, `petek test`te her sınama dosyası, kabuğun ve defterin her oturumu ayrı programdır; kovan durumu birinden ötekine sızmaz. Çalışan programda dosya diskte değişse de yeniden yüklenmez; etkileşimli kabukta ve defterde kullanıcının yazdığı `kullan`, dosyanın (ya da onun yüklediği dosyaların) metni son yüklemeden beri değiştiyse yeniden yükler, değişmediyse paylaşır. Aynı dosyayı aynı anda isteyen arılardan biri yükler, ötekiler bittiğini bekler; yükleyen iş parçacığının başlattığı arı aynı dosyayı isterse kilitlenmez, dairesel yükleme kuralı uygulanır.

> **Testler:** `test_petek.py — test_kovan_modul_sistemi, TestOneri92`, `test_cevirici.py — TestKovanYukleme, TestKullanBirKez`, `test_denetle.py — test_kullan_bir_kez_denetim_kurallari`, `test_editor.py — test_kullan_bir_kez_lsp_tanilari`, `test_derleme.py — TestAyniAdiGetirenKovanlarDerleme`

### 4.12 Eşzamanlılık (İşçi Arılar ve Kuyruk)
- `arı başlat islev(arg)` veya `arı islev(arg)` ile bir işlev arka planda bağımsız bir iş parçacığı olarak çalıştırılır. Deyim ya da ifade olabilir; değeri arı görevidir (`tür` sonucu `"arı_görevi"`). Hedef ve argümanlar arıyı başlatan iş parçacığında, yazıldıkları sırayla hesaplanır. `arı başlat`ın hedefi işlev değilse hata, argümanlar hesaplanmadan o satırda verilir.
- `arı başlat` ifadesinin bütününe uygulanır: `arı başlat kare(2).bekle()` arının değil, `kare(2)` sonucunun `bekle` metodunu çağırırdı; bu yazım sözdizimi hatasıdır (karar: 2026-12-31). Doğrusu: `(arı başlat kare(2)).bekle()`.
- **Arı görevi:** `bekle(zaman_aşımı=boş)` arının bitmesini bekler ve sonucunu verir; süre (saniye, kesirli olabilir) dolarsa `boş` verir. Arıda çıkan hata `bekle()` çağrısında, özgün konumuyla yeniden fırlatılır; `bekle()` çağrılmazsa görünmez. `bitti_mi()` ve `sonuç()` beklemez; `sonuç()` iş bitmediyse ya da hatayla bittiyse `boş` verir. Arı kendi görevini bekleyemez (hata).
- **Tek Çekirdek Kısıtı:** Çoklu iş parçacığıdır fakat aynı anda tek arı çalışır; arılar zaman paylaşımlıdır (yorumlayıcıda Python'un GIL'i, derlenmiş programda aynı işi gören bir sıra). Bekleyen arı (`bekle`, kuyruk, `oku`, `komut_çalıştır`, `süreç_oku`, `http_bekle`) sırayı bırakır.
- **Kuyruk İletişimi:** Arılar arasında veri paylaşımı `petek_kuyruğu(kapasite=0)` nesnesi ile iş parçacığı güvenli şekilde gerçekleştirilir. `koy(değer)` (eş adı `ekle`) değeri sona ekler ve değeri döndürür; kapasitesi dolan kuyrukta yer açılmasını bekler. `al(bekle=doğru, zaman_aşımı=boş)` baştaki değeri alır; kuyruk boşken `al(yanlış)` hemen, `al(doğru, süre)` süre dolunca `boş` verir. `boyut()` ve `boş_mu()` o anki durumu söyler.
- **Eşitlik ve kopya:** Arı görevi ve kuyruk yalnız kendisine eşittir; `kopya` aynı arıyı ve kuyruğu gösterir.
- **Uyanma sırası (karar: 2026-12-31):** Beklemesi aynı anda biten arılar (`bekle(0.1)`), beklemeye başladıkları sırayla sürer. Bunun dışında arıların birbirine göre sırası belirsizdir.
- **Program sonu (karar: 2026-12-31):** Program, ana bölümün son satırıyla biter; o anda çalışan arılar yarıda kalır ve program onları beklemez. `çıkış(kod)` arının içinde de programı o kodla bitirir. Program yakalanmayan bir hatayla biterse çalışan arılar yine yarıda kalır.
- Tarayıcı motorunda arı başlatıldığı satırda sonuna dek çalışır; dolu kuyruğa `koy` ve değer gelmeyecek boş kuyruktan `al` orada açık bir iletiyle durur.

> **Testler:** `test_petek.py — test_ari_eszamanliligi, test_ari_kuyruk_coklu_iletisim, TestArilarVeProgramSonu`, `test_cevirici.py — ARI_VAKALARI`, `test_derleme.py — TestAriDerleme`

### 4.13 Güvenli Mod (Web Oyun Alanı Kısıtları)
- Web oyun alanı veya korumalı çalışma ortamında `Yorumlayici(guvenli_mod=True)` ile başlatılır.
- **Kapatılan İşlevler:** `dosya_oku`, `dosya_yaz`, `dosya_ekle`, `dosya_var_mı`, `dosya_sil`, `dosya_bayt_oku`, `dosya_bayt_yaz`, `dosya_bilgisi`, `dosya_kopyala`, `dosya_taşı`, `sembolik_bağ_oluştur`, `sembolik_bağ_oku`, `klasör_listele`, `klasör_oluştur`, `argümanlar`, `ortam_al`, `çıkış`, `hata_yaz`, `komut_çalıştır`, `süreç_başlat`, `süreç_yaz`, `süreç_oku`, `süreç_girdiyi_kapat`, `süreç_bitir`, `http_dinle`, `http_bekle`, `http_başlık`, `http_gövde`, `http_yanıt_başlığı`, `http_yanıtla`, `http_dosya_gönder`, `http_kapat`, `petek_oku`, `petek_yaz`, `çizim_kaydet`, `temizle`, `oku`, `girdi`, `sayı_oku`, `csv_oku`.
- **Modül Kısıtı:** Güvenli modda harici `.bal` dosyaları `kullan` ile yüklenemez; yalnızca dahili `"cizim"` kovanı kullanılabilir.
- **Zaman Sınırı:** Sonsuz döngüleri durdurmak için 5 saniyelik çalıştırma süresi sınırı uygulanır.
- **Basamak Sınırı:** Dev bir sayının metne çevrilmesi tek parça sürdüğü ve zaman sınırını aşabileceği için oyun alanında 4300 basamaktan uzun tam sayı metne (ya da metinden sayıya) çevrilemez; bilgisayardaki `petek` komutunda bu sınır yoktur (§4.4).

> **Testler:** `test_petek.py — test_web_guvenli_mod_ve_zaman_siniri`

### 4.14 Çoklu Atama ve Çözme
- `a, b = b, a` takas eder; `değişken a, b = 1, 2` ve `sabit A, B = 1, 2` her adı ayrı ayrı tanımlar. Hedefler değişken, kalıp alanı (`n.x`) veya dizi/sözlük elemanı (`l[0]`, `s["a"]`) olabilir.
- **Sıra:** Önce sağ taraftaki bütün değerler soldan sağa hesaplanır, sonra hedefler soldan sağa atanır; indeks hedefi atama anında okunur (`i, l[i] = 1, 99` önce `i`'yi 1 yapar, sonra `l[1]`'e yazar). Her hedef tekli atamanın kurallarına uyar (sabit koruması, işlevde dış değişkene `=` uyarısı).
- **Çözme:** Sağda tek bir değer varsa o değer bir dizi ya da metin olmalı ve hedef sayısı kadar öğe içermelidir (`ilk, ikinci = liste`, `a, b = "çğ"`); aksi hâlde "Çözülecek listede 3 öğe var, ancak 2 hedef verildi." gibi bir çalışma hatası oluşur. Virgüllü değer sayısı hedef sayısından farklıysa sözdizimi hatasıdır.
- Yalnız `=` kullanılabilir (`a, b += 1, 2` sözdizimi hatası). Sistem kipinde çoklu atama desteklenmez.
- **Döngüde çözme (2026-12-24):** `her (x, y) içinde noktalar` ve `noktalar içinden her (x, y) için` her öğeyi çoklu atama kurallarıyla adlara böler; `her i, (x, y) içinde noktalar` sıra numarasını, `her (a, b), n içinde sözlük` anahtarın parçalarını da verir. Ad sayısı öğe sayısına uymazsa hata çoklu atamadaki gibidir. Tek adlı (`her (x)`) ve iç içe (`her ((a, b), c)`) biçim ile küme kurucuda çözme yoktur; sayma döngüsünde (`1 .. 3 arası her ... için`) yalnız ad yazılır.

> **Testler:** `test_cevirici.py — TestDonguCozme, TestYeniSozdizimiCeviriciEsligi`, `test_derleme.py — TestDonguCozmeVeAlanVarsayilaniDerleme`, `test_ogretici_motor.py — test_11_yeni_sozdizimi_denkligi_ve_ast`, `test_denetle.py — TestDenetleYeniSozdizimi`

### 4.15 Seçim Desenleri ve Değer Üreten Seçim
- **Desenler:** Bir seçim dalı virgülle ayrılmış tek değerler (`"muaf", "izinli" ise ...`) ve kapalı aralıklar (`85 .. 100 ise ...`) içerebilir; ikisi karışabilir (`1 .. 3, 10 ise ...`). Tek değer `==` ile karşılaştırılır. Desenler sırayla ve ilk eşleşmede durarak hesaplanır; hedef yalnız bir kez hesaplanır.
- **Aralık:** İki uç da sayı (kesir dahil: `kesir(1, 2) .. 1 ise`) ya da ikisi de metin olmalıdır (mantık değeri sayı sayılmaz); aksi hâlde "Seçim aralığının iki ucu da sayı veya ikisi de metin olmalıdır." çalışma hatası. Metin aralıkları Türk alfabesi sırasıyla karşılaştırılır (`"c" .. "d"` aralığına `"ç"` girer). Hedefin türü aralığın türüyle uyuşmuyorsa hata değil, eşleşmeme olur. Aralıkta adım yazılamaz.
- **Değer üreten seçim:** `sonuç = puan değerine göre:` (ya da `seç puan:`) biçiminde atama, tanım, `döndür` ve kısa işlev gövdesinde değer olarak kullanılabilir. Her dal `desen ise değer` (ya da `desen: değer`) biçimindedir; `değilse`/`yoksa` dalı zorunludur ve en sonda yer alır.

```petek
not_harfi = puan değerine göre:
    85 .. 100        ise "Pekiyi"
    70 .. 84         ise "İyi"
    "muaf", "izinli" ise "Geçti"
    değilse              "Kaldı"
```

> **Testler:** `test_cevirici.py — TestYeniSozdizimiCeviriciEsligi, test_cok_satirli_ifade_hata_satiri`, `test_sistem.py — test_yeni_sozdizimi_sistem_kipi_dort_katman_reddi`

### 4.16 İşlev Örnekleri (`örnekler:`) (karar: 2026-12-05)
- En dış düzeydeki bir işlev tanımının hemen altına girintisiz `örnekler:` (iki nokta isteğe bağlı; ASCII yazımı `ornekler`) ve girintili satırlarda sınanacak ifadeler yazılır. Her satır bir ifadedir; atama ya da döngü gibi deyimler sözdizimi hatasıdır.
- Normal çalışmada (yorumlayıcı, `--hızlı`, derlenmiş program, web oyun alanı) blok hesaplanmaz.
- `petek test` (ve `--hızlı`) modül çalıştıktan sonra her ifadeyi ayrı bir sınav olarak çalıştırır (`kare örneği 1`, `kare örneği 2` …). İfade `a == b` ise iki yan ayrı hesaplanır ve başarısızlıkta `beklenen b, bulunan a` gösterilir; öteki ifadeler doğru değer vermelidir. `örnekler:` içeren dosyalar dizin taramasında sınav dosyası sayılır; `petek test dosya.bal::kare` yalnız o işlevin örneklerini çalıştırır.
- Örnek ifadeleri modülün bütün tanımlarını görür (sonra tanımlanan işlevler de kullanılabilir). Blok bir işlevin ardından değilse ya da iç blokta yazılırsa sözdizimi hatasıdır. Sistem kipinde desteklenmez.

```petek
işlev kare(x)
    döndür x * x
örnekler:
    kare(3) == 9
    kare(-2) == 4
    0 < kare(2) < 5
```

---

### 4.17 Kümeler (`küme`) (karar: 2026-12-05)
- **Kurma:** `{1, 2, 3}` küme değişmezidir (ilk öğeden sonra `:` yerine `,` ya da `}` gelir); `{}` boş sözlük olarak kalır, boş küme `küme()` ile kurulur. `küme(dizi)`, `küme(metin)` (harfleri), `küme(sözlük)` (anahtarları) dönüştürür. Küme kurucu: `{x * x her x için 1 .. 5 arası}` (liste kurucunun süslü parantezli biçimi, §5.3).
- **Elemanlar** sözlük anahtarı gibi değişmez değerlerdir (sayı, metin, mantık, boş, kesir, işlev, kalıbın kendisi); dizi, sözlük ya da küme eleman olamaz. Aynı eleman bir kez bulunur (`{1, 1.0, "1"}` → `{1, "1"}`). Ekleme sırası korunur: yazdırma ve yineleme bütün motorlarda aynıdır.
- **Yazdırma:** `{1, 2, 3}`; boş küme `küme()`. `tür(A)` → `"küme"`, boş küme yanlış sayılır.
- **İşlemler:** `x içinde A`, `uzunluk(A)`, `her x için A içinde`, `A == B` (sıradan bağımsız), `ekle(A, x)` (yerinde), `çıkar(A, x)` (yoksa hata), `birleşim(A, B)`, `kesişim(A, B)`, `fark(A, B)`, `alt_küme_mi(A, B)`, `küme_mi(x)`, `boş_mu(A)`, `içerir_mi(A, x)` (`x A içinde` ile aynı); UFCS ile `A.birleşim(B)`. `dizi(A)`, `sırala(A)`, `toplam(A)`, `en_büyük(A)` gibi dizi işlevleri kümeyi elemanlarının dizisi olarak alır. `A + B`, `A - B`, `A < B` hata verir ve küme işlevlerine yönlendirir.
- Derleyici (`petek derle`) kümeleri derler, elemanları farklı türde olanları da; sistem kipinde desteklenmez.

```petek
A = {1, 2, 3}
B = küme([3, 4])
yaz(birleşim(A, B), kesişim(A, B), fark(A, B))   # {1, 2, 3, 4} {3} {1, 2}
yaz(2 içinde A, alt_küme_mi({1, 2}, A))          # doğru doğru
```

---

## 5. Yerleşik İşlevler (Standart Kütüphane)

### 5.1 Çıktı ve Girdi
- `yaz(*argümanlar)`: Verilen değerleri boşlukla ayırarak ekrana yazar ve yeni satıra geçer; `boş` döndürür. `yazdır` ve `yazdir` aynı işlevin kalıcı eş adlarıdır (karar: 2026-12-17; `yaz` asıl ad, dosyaya yazma `dosya_yaz`/`dosya_ekle` ile). Kullanıcının `yaz` adlı işlevi ya da değişkeni yerleşiği gölgeler; değişken için `petek denetle` uyarır. Sistem kipinde (§10) yalnız `yazdır` vardır.
  - **Birbirini gösteren yapıların yazılışı (karar: 2026-12-30):** Yazılmakta olan bir kalıp örneğiyle yeniden karşılaşılırsa yalnız adı ve değeri sayı ya da metin olan ilk alanı yazılır: `Kişi(ad="Ali", arkadaş=Kişi(ad="Ayşe", arkadaş=Kişi(ad="Ali", ...)))`; böyle alanı yoksa `Düğüm(...)`. Araya bir örnek girmeden kendini içeren liste `[1, [...]]`, sözlük `{"ad": "Ayşe", "ben": {"ad": "Ayşe", ...}}` diye kısaltılır. Yazılmış ve içinde kısaltma geçen bir örnek aynı yazımda yeniden geçerse o da kısaltılır (liste ve sözlük, içinde bir liste ya da sözlük kısaltılmışsa). Kendine dönmeyen yapıda birkaç yerde geçen ortak nesne her yerde tam yazılır. `metin(...)` ve `"{x}"` aynı yazımı verir.
- `oku(mesaj="")`: Kullanıcıdan metin girdisi alır.
- `sayı_oku(mesaj="")`: Kullanıcıdan girdi alır ve doğrudan sayıya (`int`/`Decimal`) dönüştürür; geçersizse tekrar sorar.

### 5.2 Tip Dönüşümleri, Tür Sorguları ve Türkçe Sayı Okuma/Yazma
- `sayı(değer)`: Rakam dizisini, Türkçe sayı okunuşunu (`sayı("kırk iki")` → `42`) veya mantık değerini sayıya (`int` veya `Decimal`) dönüştürür.
- `sayı_okunuşu(sayı)` / `sayı_yaz(sayı)`: Tam veya ondalıklı sayıyı kurallı Türkçe okunuş metnine çevirir (ekrana yazmaz) (`42` → `"kırk iki"`, `3.14` → `"üç tam yüzde on dört"`).
- `yazıdan_sayı(metin)`: Türkçe sayı okunuş metnini sayıya (`int` veya `Decimal`) çözümler (`"eksi bin iki yüz beş"` → `-1205`).
- `metin(değer)`: Herhangi bir Petek değerini ekranda gösterilecek metin temsiline dönüştürür.
- `mantık(değer)`: Verilen değerin doğruluk değerini (`doğru`/`yanlış`) döndürür.
- `tür(değer)`: Değerin tür adını metin olarak döndürür (bkz. Bölüm 4.1).
- **Tür ve Durum Yüklemleri ve UFCS (`x.yüklem_mi()` / `yüklem_mi(x)` / `x -> yüklem_mi`):**
  - `boş_mu(değer)`, `sayı_mı(değer)`, `tam_mı(değer)`, `metin_mi(değer)`, `dizi_mi(değer)`, `sözlük_mü(değer)`, `mantık_mı(değer)`.
  - **Evrensel İşlev Çağrısı (UFCS) ve Çözümleme Sırası:** `nesne.işlev(arg...)` çağrısında şu çözümleme sırası uygulanır:
    1. `nesne` bir kalıp örneği ise örnek alanı veya metodu aranır (`bu.alan`, `nesne.metot()`).
    2. `nesne` bir modül (`kullan ... olarak`) veya kuyruk ise modül/kuyruk üyesi aranır. Modül bir ad alanıdır: üyesi olmayan ad `Modülde 'x' ögesi bulunamadı.` hatasıdır, dışarıdaki `x` işlevi modülün kendisiyle çağrılmaz (4. adım modüle uygulanmaz); o adda görünen bir işlev varsa ipucu modül adı olmadan çağırmayı söyler.
    3. `nesne` bir sözlük ise:
       - Çağrılarda (`s.x(...)`): Yalnızca UFCS denenir; görünür bir `x` işlevi varsa (kullanıcı veya yerleşik) `x(s, ...)` olarak çağrılır (örn. `s.uzunluk()`). Görünür `x` işlevi yoksa sözlükte nokta erişimi desteklenmediği için `s["x"](...)` yazımını öneren çalışma zamanı hatası verilir.
       - Okuma ve atamada (`s.x`, `s.x = v`, `s.x += 1`): Sözlükte nokta erişimi 0.7.0 itibarıyla desteklenmez; `s["x"]` yazımını öneren çalışma zamanı hatası verilir.
    4. Yukarıdaki yerel niteliklerde bulunamazsa (veya nesne sayı, metin, dizi, sözlük gibi yerleşik bir türse), geçerli çalışma ortamında tanımlı bir işlev / yerleşik (`işlev`) aranır ve ilk argümanı `nesne` olacak şekilde evrensel işlev çağrısı (UFCS) yapılır: `işlev(nesne, arg...)` (`4.çift_mi()`, `[3, 1, 2].sırala().ters()`, `meyveler.ekle("Karpuz")`).
    - **Noktadan sonraki ad bulunamazsa ipucu (2026-12-24):** Görünen bir işlevin parantezsiz okunması (`l.uzunluk`) çağrı yazımını (`'uzunluk' bir işlev: noktadan sonra parantezle çağrılır, '.uzunluk()'.`), İngilizce ad (`l.append(3)`, `m.upper()`) Türkçe karşılığını, yazım yanlışı (`l.uzunlk()`) en yakın işlevi (§9.5 ölçütü) söyler. Hiçbiri yoksa okumada nokta erişiminin, çağrıda `x.f(a)` = `f(x, a)` kuralının neler için olduğu yazılır. Dört çalıştırma yolu aynı iletiyi ve ipucunu verir. Birden çok ad aynı ölçüde yakınsa öneri her çalıştırmada aynıdır.
    > **Testler:** `test_petek.py — test_01_ufcs_koleksiyon_ve_sayisal_islemler, test_nitelik_al_ve_nitelik_ata, test_cevirici.py — test_hata_d4_koleksiyon_temizle_ipucu`
  - **Genel Son-Takılı `değil`:** Aynı satırda bir ifadenin ardından Türkçe `değil`/`degil` kelimesi (`!` hariç) gelerek mantıksal olumsuzlama yapılır (`4.çift_mi() değil`, `kuyruk.boş_mu() değil iken:`, `eğer hazır değil ise:`).
    > **Testler:** `test_petek.py — test_04_genel_son_takili_degil, test_05_eski_son_takili_yuklem_kaldirildi`

### 5.3 Koleksiyon, Dizi, Küme Kurucu ve Sözlük İşlemleri
- **Birinci Sınıf Aralık ve Üleştirme (`a .. b [ikişer | 2'şer | adım k]`):** İfade içinde `1 .. 5` veya `1 .. 9 ikişer` (`2'şer`) doğrudan kapalı aralık listesi üretir; döngülerde de aynı üleştirme adımları geçerlidir (dilimde adım sayıyla yazılır: `dizi[0:10:2]`).
  > **Testler:** `test_petek.py — test_01_kisa_aralik_dongusu_ve_ulestirme, test_06_birinci_sinif_aralik_ifadesi`
- **Küme Kurucu (List & Set Comprehension):**
  - Matematiksel gösterim: `[x ** 2 her x için 1 .. 10 içinde eğer x.çift_mi()]`
  - Türkçe SOV gösterimi: `[sayılar içindeki her x için eğer x > 0 ise x * 10]`
  - Küme kurucu: aynı iki gösterim süslü parantezle küme üretir: `{x % 3 her x için 1 .. 10 arası}` → `{1, 2, 0}`, `{sayılar içindeki her x için eğer x > 0 ise x * 10}`. Öğeler sırayla eklenir, aynı öğe bir kez bulunur; değişmez olmayan öğe (dizi, sözlük, küme, kalıp örneği) hata verir.
  - **Sözlük kurucu:** süslü parantezde `anahtar: değer` çiftiyle tek ifadede sözlük kurulur: `{k: k * k her k için 1 .. 4 arası}` → `{1: 1, 2: 4, 3: 9, 4: 16}`, isteğe bağlı `eğer` koşuluyla `{k: k * 10 her k için 1 .. 5 arası eğer k % 2 == 1}`, Türkçe SOV biçimiyle `{1 .. 3 arası her x için x: x + 100}`. Döngü değişkeni yerel kapsamda kalır; değişmez olmayan anahtar hata verir. Sistem kipinde desteklenmez.
  - **İki ad (2026-12-28):** liste, küme ve sözlük kurucunun iki gösteriminde de `her i, x için` yazılabilir; adlar `her i, x içinde` döngüsündeki gibi bağlanır: listede, metinde, kümede ve aralıkta 0'dan başlayan sıra ve öğe, sözlükte anahtar ve değer. `["{i}:{x}" her i, x için ["a", "b"]]` → `["0:a", "1:b"]`, `{v: k her k, v için {"a": 1}}` → `{1: "a"}`. Sıra, `eğer` koşulunun elediği öğeleri de sayar.
  > **Testler:** `test_petek.py — test_01_liste_uretici_temel, test_02_liste_uretici_filtreli, test_04_turkce_kume_kurucu_soz_dizimi, TestKume.test_kume_kurucu`, `test_cevirici.py — IKILI_KURUCU_VAKALARI` (dört motor)
- **Eğer'siz `koşul ise:` ve Tek Satır Koruyucular:**
  - `eğer` anahtar kelimesi olmadan doğrudan `koşul ise:` blokları yazılabilir.
  - Tek satır koruyucularda `k == 3 ise devam`, `x > 10 ise kır`, `hata_var ise döndür 0` biçiminde satır içi koruyucular desteklenir.
  - **Değer Üreten Şart İfadesi:** `durum = puan >= 50 ise "Geçti" yoksa "Kaldı"` tek satırda veya çok satırlı blok halinde değer üretir.
  > **Testler:** `test_petek.py — test_01_bastaki_egersiz_cok_satirli_kosul_ise, test_02_tek_satir_koruyucular_ve_kisa_devre, test_03_tek_satir_deger_ureten_sart_ifadesi, test_04_cok_satirli_deger_ureten_sart_ifadesi, test_07_sozdizimi_hatalari`
- **`boşsa` Boş-Birleştirme (Null-Coalescing) ve Öncelik Kuralı:** `değer boşsa varsayılan` ifadesi `değer` `boş` (`None`) değilse `değer`'i, `boş` ise kısa devreyle `varsayılan`'ı döndürür. Öncelik sırası boru hattı (`->`, `|>`) ile mantıksal `veya` arasındadır (Düzey 2.5). Eski `değer yoksa varsayılan` biçimi 0.7.0'da kaldırılmıştır ve `boşsa` kullanımını öneren sözdizim hatası üretir.
  - **Şart İfadesi ile Birlikte Kullanım:** `boşsa` bağımsız bir anahtar kelime olduğundan, şart ifadesiyle iç içe kullanımında karışıklık yaşanmaz: `doğru ise v boşsa "B" yoksa "C"` ifadesinde şart doğru ve `v` `boş` olduğunda beklenen `"B"` değeri hatasız üretilir.
  > **Testler:** `test_petek.py — test_yoksa_bos_birlestirme_temel, test_yoksa_ve_boru_hatti_oncelik, test_yoksa_kisa_devre`
- **Hal Ekli Adlı Argümanlar:** Çağrılarda adlı argümanlar Türkçe hal ekleriyle ve ünsüz yumuşamasıyla yazılabilir (`aralık(başlangıçtan: 1, bitişe: 10)`, `aktar(kaynaktan: a, hedefe: b)`).
- **Türkçe Çatı ve Adlandırma Kuralı (Saf Kopya vs Yerinde Mutasyon):**
  - **Koleksiyon NESNE rolündeyse:** Yalın fiil saf (yeni kopya döndürür), dönüşlü/edilgen çatı yerinde çalışır:
    - *Saf (yeni kopya döndürür, özgün diziyi bozmaz):* `sırala(dizi, anahtar=None, ters=False)`, `ters(koleksiyon)`, `süz(koleksiyon, işlev)`, `tekil(dizi)`.
    - *Dönüşlü/edilgen çatı (yerinde değiştirir, UFCS zincirlemesi için koleksiyonu döndürür):* `sıralan(dizi, anahtar=None, ters=False)`, `terslen(dizi)`, `süzül(dizi, işlev)`, `tekilleş(dizi)`, `temizlen(koleksiyon)`.
  - **Koleksiyon HEDEF rolündeyse:** İşlem yerindedir ("listeye ekle"):
    - *Yerinde (hedefe ekler, koleksiyonu döndürür):* `ekle(dizi, eleman)` veya `dizi.ekle(eleman)`.
    - *Saf (yeni eleman eklenmiş kopya üretir):* `ekli(dizi, eleman)` veya `dizi.ekli(eleman)`.
    - *0.7.0'da kaldırılan:* `eklen` (dilbilgisi gereği liste değil eleman eklendiğinden 0.7.0'da kaldırılmıştır; kullanıldığında `ekle`/`ekli` öneren açıklayıcı hata üretir).
  > **Testler:** `test_petek.py — test_02_cati_ayrimi_saf_ve_yerinde_donuslu_koleksiyon_islevleri, test_03_deney3_hatali_turler`
- **Modül Ad Alanı (`kullan ... <ad> olarak`):** `kullan "dosya.bal" cz olarak` (ve eş yazımı `kullan "dosya.bal" olarak cz`) modül içeriklerini `cz.ileri(50)` biçiminde yalıtılmış bir sözlüğe bağlar; ana çalışma ortamını kirletmez.
  > **Testler:** `test_petek.py — test_01_kullan_olarak_temel, test_07_sozdizimi_hatalari`
- `uzunluk(koleksiyon)`: Dizi, sözlük veya metnin eleman/karakter sayısını döndürür.
- `ekle(liste, eleman)`: Listenin sonuna yeni bir eleman ekler ve listeyi döndürür.
- `çıkar(koleksiyon, sıra=-1)`: Belirtilen indeksteki (0 tabanlı; negatifse sondan, varsayılan son eleman) elemanı diziden veya anahtarı sözlükten siler ve döndürür.
- `aralık(başlangıç, bitiş, adım=1)`: İki uç da dahil olmak üzere sayı dizisi listesi üretir.
- `dizi(*elemanlar)`: Verilen argümanlardan yeni bir liste oluşturur. Tek argüman liste ya da kümeyse öğelerinden yeni bir liste verir (sığ kopya); başka tek değer tek öğeli listeye girer (`dizi("abc")` → `["abc"]`).
- `sözlük()`: Yeni ve boş bir sözlük oluşturur.
- `al(sözlük, anahtar, varsayılan=boş)`: Sözlükten anahtarın değerini döndürür; anahtar yoksa `varsayılan` (`boş`) döner (anahtar sözlükte olup değeri `boş` ise `boş` döner). UFCS ile `s.al("k", 0)` biçiminde de çağrılabilir.
- `anahtarlar(sözlük)`: Sözlüğün tüm anahtarlarını liste olarak döndürür.
- `değerler(sözlük)`: Sözlüğün tüm değerlerini liste olarak döndürür.
- `sırala(dizi, anahtar=None, ters=False)`: Diziyi Türkçe alfabe sırasına veya özel anahtar işleve göre sıralar.
- `ters(koleksiyon)`: Dizi veya metnin ters çevrilmiş kopyasını döndürür.
- `eşle(koleksiyon, işlev)`: Koleksiyondaki her elemana işlevi uygulayarak yeni liste döndürür (`map`).
- `süz(koleksiyon, işlev)`: Koşul işlevinin doğru döndürdüğü elemanları filtreler (`filter`).
- `toplam(dizi, başlangıç=0)`, `çarpım(dizi, başlangıç=1)`, `ortalama(dizi)`: Sayı dizisi indirgeme işlevleri.
- `en_büyük(dizi, anahtar=None)`, `en_küçük(dizi, anahtar=None)`: Türkçe sıralama ve sayı kurallarına göre uç değerler. Üç biçimi var: iki değer (`en_büyük(3, 5)` → `5`), dizi (`en_küçük(["b", "a"])` → `"a"`; boş dizi hata) ve anahtar işleviyle dizi (`en_büyük(öğrenciler, anahtar: ö => ö["not"])`, anahtarı en büyük olan elemanı döndürür). Sistem kipindeki iki argümanlı biçim için bkz. §10.9.
- `tekil(dizi)`: Sırayı koruyarak tekrarlanan elemanları eler.
- `say(dizi)`, `say(dizi, ölçüt)`: Ölçüt verilmezse eleman sayısını (metin, sözlük ve kümede de), koşul işleviyse onu sağlayanların sayısını, değerse kaç kez geçtiğini döndürür. `boş` da bir değerdir: `say([1, boş, boş], boş)` → `2`.
- `grupla(dizi, anahtar)`: Elemanları `anahtar(öge)` değerine göre sözlükte gruplar.
- `hepsi_mi(dizi, ölçüt=None)`, `herhangi_mi(dizi, ölçüt=None)`: Evrensel (`∀`) ve varoluşsal (`∃`) mantıksal nicelikleyiciler.

### 5.4 Matematik ve Sayısal Yüklemler
- `çift_mi(sayı)`, `tek_mi(sayı)`, `asal_mı(sayı)`, `pozitif_mi(sayı)`, `negatif_mi(sayı)`: Sayısal yüklemler (`asal_mı(n)`, UFCS `n.asal_mı()` veya boru `n -> asal_mı` ile).
- `mutlak(sayı)`: Sayının mutlak değerini döndürür.
- `yuvarla(sayı, basamak=0)`: Sayıyı okul matematiği kuralıyla en yakın basamağa yuvarlar.
- `karekök(sayı)`: Sayının karekökünü `Decimal` olarak hesaplar.
- `rastgele(alt, üst)`: Belirtilen iki tamsayı arasında (uçlar dahil) rastgele tamsayı üretir.
- `sinüs(derece)`: Derece cinsinden açının sinüs değerini döndürür.
- `kosinüs(derece)`: Derece cinsinden açının kosinüs değerini döndürür.
- `tanjant(derece)`: Derece cinsinden açının tanjant değerini döndürür.
- `arksinüs(sayı)`, `arkkosinüs(sayı)`: Sinüsü (-90 .. 90) ya da kosinüsü (0 .. 180) verilen sayı olan açıyı derece cinsinden döndürür. Sayı -1 ile 1 arasında değilse hata verir.
- `arktanjant(dikey, yatay=1)`: Tek sayıyla tanjantı o olan açıyı (-90 .. 90), iki sayıyla başlangıç noktasından (yatay, dikey) noktasına giden yönün açısını (-180 .. 180) derece cinsinden döndürür; `yatay` 0 olabilir, `arktanjant(0, 0)` 0'dır. 15 basamakta tam görünen açı tamdır (`arksinüs(0.5) == 30` doğru).
- `ln(sayı)`: Doğal logaritma. Sayı sıfır ya da eksiyse hata verir.
- `logaritma(sayı, taban=10)`: Verilen tabanda logaritma; sayı tabanın tam kuvvetiyse sonuç tamdır (`logaritma(125, 5)` → `3`). Taban sıfırdan büyük ve 1'den farklı olmalıdır.
- `üstel(üs)`: *e* sayısının kuvveti; üs 709'dan büyükse sonuç gerçek sayıya sığmaz ve hata verir.
- `taban(sayı)`: Sayıyı alta yuvarlayan en büyük tamsayıyı döndürür (`floor`).
- `tavan(sayı)`: Sayıyı üste yuvarlayan en küçük tamsayıyı döndürür (`ceil`).
- `PI`: Pi sayısı sabiti (`3.141592653589793`).

### 5.5 Metin İşleme
- `küçük_harf(metin)`: Metni Türkçe karakter uyumlu olarak küçük harfe çevirir (`İ -> i`, `I -> ı`).
- `büyük_harf(metin)`: Metni Türkçe karakter uyumlu olarak büyük harfe çevirir (`i -> İ`, `ı -> I`).
- `böl(metin, ayraç=None)`: Metni belirtilen ayraca göre parçalara bölerek liste döndürür.
- `birleştir(dizi, ayraç="")`: Dizi elemanlarını aralarına ayracı koyarak tek metin yapar.
- `değiştir(metin, eski, yeni)`: Metindeki eski parçaları yeni parçayla değiştirir.
- `kırp(metin)`: Metnin başındaki ve sonundaki boşlukları temizler.
- `biçimle(değer, basamak=boş, genişlik=0, hizala=boş)` (karar: 2026-12-05): Değeri biçimli metne çevirir. `basamak` sayılarda sabit ondalık basamak sayısıdır (0–100; okul yuvarlaması, `yuvarla` ile aynı: `biçimle(2.5, basamak: 2)` → `"2.50"`, `biçimle(-0.004, basamak: 2)` → `"0.00"`); `genişlik` en az karakter sayısıdır (0–1000, eksik kısım boşlukla doldurulur); `hizala` `"sol"`, `"sağ"` ya da `"orta"` olur (verilmezse sayılar sağa, öteki değerler sola). Basamak yalnız sayılarla kullanılabilir. Tablo, para ve yüzde çıktıları içindir: `biçimle(fiyat, basamak: 2, genişlik: 9)`.
- `başlar_mı(metin, önek)`: Metnin belirtilen önekle başlayıp başlamadığını denetler.
- `biter_mi(metin, sonek)`: Metnin belirtilen sonekle bitip bitmediğini denetler.
- `içerir_mi(hedef, aranan)`: Metin veya koleksiyonun aranan ögeyi içerip içermediğini denetler.
- `bul(hedef, aranan, başlangıç=0)` (karar: 2026-12-28): Parçanın metindeki (karakter olarak) ya da değerin dizideki ilk sırasını döndürür; `başlangıç` sırasından önceki eşleşmelere bakılmaz. Yoksa `boş` döndürür: `-1` geçerli bir sıradır (son öğe) ve denetlenmediğinde sessizce yanlış sonuç verirdi. `başlangıç` 0 ya da daha büyük tam sayı olmalıdır; metinde yalnız metin aranır.
- `ek(değer, ek_adı)`: Değere Türkçe ünlü/ünsüz uyumu ve küçük harfli cins isimlerde ünsüz yumuşaması (`p->b`, `ç->c`, `t->d`, `k->ğ`, `nk->ng`; özel adlarda çekim eklerinde kesme işaretiyle koruma) kurallarına göre belirtilen eki ekler: `den`, `de`, `e`, `i`, `in`, `le`, `ler`, `inci` (sıra: `2'nci`, `dördüncü`), `şer` (üleştirme: `2'şer`, `3'er`, `dörder`), `li` (nitelik: `Ankaralı`, `2'li`), `siz` (yokluk: `İzmirsiz`, `3'süz`). Yapım ekleri olan `li` ve `siz` (ve üleştirme `şer`) ile çokluk eki `ler` TDK kuralına göre özel adlarda kesme işareti almaz (`Ankaralı`, `Ahmetler`); sayılarda ve kısaltmalarda her ek kesmeyle ayrılır (`2'li`, `1990'lar`, `ABD'li`).
  - **Yumuşama:** ünlüyle başlayan ekten (`e`, `i`, `in`, `inci`, `şer`) önce sondaki `p`, `ç`, `t`, `k` çok heceli sözcüklerde yumuşar; tek heceliler yalnız yumuşayanlar listesindeyse yumuşar (`kap`, `uç`, `tat`, `gök`, `renk`, `dört`, `grup`...; `top` → `topu`). Sert ünsüzden sonra (`turist` → `turisti`), `k` başka bir ünsüzden sonra (`n` dışında: `park` → `parkı`), `-iyet`/`-iyat` ile biten sözcükte ve yumuşamayanlar listesindeki çok hecelilerde (`bilet`, `internet`, `hakikat`, `ittifak`...) yumuşama olmaz.
  - **Ünlü düşmesi:** ünlü düşürenler listesindeki cins isimlerde ünlüyle başlayan çekim ekinden (`e`, `i`, `in`) önce son hecenin ünlüsü düşer (`isim` → `ismi`, `şehir` → `şehre`, `kayıt` → `kaydı`).
  - **Kısaltma:** son sözcük yalnız büyük harflerden oluşuyorsa kısaltmadır. Ünsüzle bitip ünlüsüzse, iki harfliyse ya da sonundaki ünsüz çifti Türkçe sözcük sonunda bulunmuyorsa harf harf okunur ve ek son harfin adına (`be`, `ke`; `Q` kü, `W` ve, `X` iks) uyar (`TDK'ye`, `AB'nin`, `ABD'de`); ötekiler sözcük gibi okunur (`NATO'ya`, `TÜBİTAK'a`, `TÜRK'e`). Kısaltmada yumuşama ve ünlü düşmesi olmaz.
  - Sözcük listeleri (`yerlesik.py`) tek kaynaktır: derlenmiş programın C çalışma anı onlardan üretilir, tarayıcı motorundaki kopya testle eşlenir. Listede olmayan sözcükte ünlü düşmesi, hiçbir sözcükte ünsüz ikizleşmesi (`hak` → `hakkı`) yapılmaz.

### 5.6 Dosya ve JSON
- `dosya_oku(dosya_yolu)`: Metin dosyasının tüm içeriğini UTF-8 olarak okur.
- `dosya_yaz(dosya_yolu, içerik)`: Metin dosyasına içeriği sıfırdan yazar.
- `dosya_ekle(dosya_yolu, içerik)`: Dosyanın sonuna metin ekler.
- `dosya_var_mı(dosya_yolu)`: Belirtilen yolda dosya olup olmadığını kontrol eder.
- `dosya_sil(dosya_yolu)`: Dosyayı diskten siler; yoksa `yanlış` döndürür, klasörde hata verir. Sembolik bağın (klasörü gösterse ya da kırık olsa da) yalnız kendisini siler.
- `dosya_bayt_oku(dosya_yolu, başlangıç=0, adet=boş)`: Dosyayı ikili kipte okur ve 0..255 arası tam sayılardan oluşan liste döndürür (`baytlar(metin)` ile aynı gösterim). `başlangıç`tan önceki ve `adet`ten sonraki baytlar diskten okunmaz; dosya daha kısaysa var olan baytlar (hiç yoksa boş liste) döner. İkisi de 0 ya da daha büyük tam sayı olmalıdır.
- `dosya_bayt_yaz(dosya_yolu, baytlar)`: 0..255 arası tam sayılardan oluşan bayt listesini ikili dosya olarak yazar.
- `bayttan_metin(baytlar)`: 0..255 arası bayt listesini katı UTF-8 kuralıyla metne çevirir.
- `klasör_listele(yol=".")`: Klasördeki öğe adlarını sıralı metin listesi olarak döndürür.
- `klasör_oluştur(yol)`: Klasörü ara klasörleriyle oluşturur; zaten varsa hata vermez.
- `dosya_bilgisi(yol)`: `{"boyut": tam, "değiştirilme": sayı, "klasör_mü": mantık}` sözlüğünü döndürür.
- `dosya_kopyala(kaynak, hedef)`: Kaynak dosyayı hedefe ikili olarak kopyalar (hedef varsa üzerine yazar; hedef kaynağın kendisiyse, başka bir yolla ya da bağla yazılsa da, hata verir ve dosyaya dokunmaz).
- `dosya_taşı(kaynak, hedef)`: Kaynak dosya ya da klasörü hedefe taşır (varsa üzerine yazar). Hedef başka diskteyse dosya önce hedefin klasöründe geçici bir ada kopyalanır, sonra tek adımda yerine konur ve kaynak silinir; klasör ve sembolik bağ başka diske taşınmaz, hata verir.
- `sembolik_bağ_oluştur(hedef, yol)`: `yol` adında, `hedef`i gösteren bir sembolik bağ oluşturur; `yol` zaten varsa hata verir, `hedef`in var olması gerekmez.
- `sembolik_bağ_oku(yol)`: Bağın hedefini yazıldığı gibi döndürür; `yol` bir sembolik bağ değilse ya da yoksa `boş` döndürür.
- `json_çöz(metin)`: JSON biçimli metni Petek dizi/sözlük yapısına dönüştürür. JSON'da olmayan `NaN`, `Infinity`, `-Infinity` ve eşi olmayan vekil kaçışı (`\ud800`) hatadır (karar: 2026-12-28).
- `json_metin(değer, girinti=None)`: Petek değerini JSON metnine dönüştürür. Sözlük anahtarı metin, tam değerli sayı, mantık ya da `boş` olabilir ve metne çevrilir (`{5: 1}` → `{"5": 1}`; `2.5 * 2` de `"5"` olur). Derleyici (`petek derle`) ikisini de derler.
- `csv_oku(yol, ayraç=boş)` / `csv_çöz(metin, ayraç=boş)` (karar: 2026-12-05): CSV verisini, başlık satırını anahtar yapan sözlüklerin dizisine çevirir. Dosya UTF-8 okunur (baştaki BOM atlanır; UTF-8 değilse Excel'in "CSV UTF-8" kaydı önerilir). Ayraç verilmezse ilk satırda en sık geçen `,`, `;` ya da sekme seçilir; Excel'in `sep=;` ilk satırı ayracı bildirir ve veriden sayılmaz. Alanların baştaki/sondaki boşlukları atılır; boş alan ve eksik alan `boş` olur; tümüyle boş satırlar atlanır. Sayıya benzeyen alan sayıya çevrilir: `12`, `-3`, `1.45`; `;` ayracında ondalık ayırıcı virgüldür (`3,5`) ve noktalı yazım metin kalır (`1.234` binlik ayracı olabilir). Bilgi kaybolmasın diye `0532` (baştaki sıfır), `+3`, `1e5`, `12.`, `.5` metin kalır. Başlıkta boş ya da tekrarlanan sütun adı, başlıktan fazla dolu alan ve kapanmamış tırnak satır numarasıyla hata verir; sondaki fazladan boş alanlar (`ad,yaş,`) yok sayılır. `csv_oku` web oyun alanında kapalıdır; `csv_çöz` çalışır. Derleyici (`petek derle`) ikisini de derler; alan değerleri orada türü çalışma anında belli olan değerlerdir (boş, sayı ya da metin) ve işlemler yorumlayıcının kuralıyla yürür.
- `grafik_çiz(veri, genişlik=40, başlık=boş)` (karar: 2026-12-05): Sözlüğü (anahtar → sayı) ya da sayı dizisini (etiket: indeks) yatay çubuk grafiği olarak yazdırır ve `boş` döndürür. Çıktı düz metindir (`█` ve sekizde bir parçalar `▏▎▍▌▋▊▉`), bu yüzden terminalde, web oyun alanında ve çevrimdışı öğreticide aynı görünür. En büyük değer `genişlik` karakter olur; her çubuk sekizde bir karakter çözünürlüğünde, kesin kesir aritmetiğiyle yarım yukarı yuvarlanır. Değerler sıfır ya da pozitif sayı (kesir dahil) olmalı; `genişlik` 1–200 arası tam sayı.

### 5.7 Sistem ve Zaman
- `bekle(saniye)`: Programın çalışmasını belirtilen saniye kadar duraklatır.
- `zaman()`: Geçerli yerel tarih ve saati `YYYY-AA-GG SS:DD:SS` biçiminde metin olarak döndürür.
- `tarih()`: Bugünün yerel tarihini `YYYY-AA-GG` biçiminde metin olarak döndürür.
- `zaman_damgası()`: Unix zaman damgasını saniye cinsinden döndürür.
- `temizle()`: Terminal ekranını temizler.
- `argümanlar()`: Betiğe (ya da derlenmiş programa) komut satırından verilen argüman listesini döndürür.
- `ortam_al(ad, varsayılan=boş)`: Ortam değişkeninin değerini döndürür; tanımlı değilse `varsayılan`.
- `çıkış(kod=0)`: Programı belirtilen tam sayı çıkış koduyla hemen sonlandırır (`dene ... yakala` ile yakalanmaz; işçi arının içinde de bütün programı sonlandırır).
- `hata_yaz(değer, ...)`: Değerleri aralarına boşluk koyarak standart hataya (`stderr`) yazar ve satır atlar.
- `komut_çalıştır(komut, zaman_aşımı=boş, girdi=boş)`: Dış programı kabuk kullanmadan argüman listesiyle çalıştırır; `{"kod": tam, "çıktı": metin, "hata": metin}` döndürür. `girdi` metni alt sürecin standart girdisine UTF-8 olarak yazılır, verilmezse girdi boştur (`/dev/null`); girdi yazılırken `stdout` ve `stderr` boruları eşzamanlı okunur. Program girdinin tamamını okumadan biterse bu hata değildir. İsteğe bağlı `zaman_aşımı` saniye cinsindendir.
- `süreç_başlat(komut)`: Dış programı kabuk kullanmadan başlatır, bitmesini beklemeden süreç numarasını döndürür (1'den başlar, yeniden kullanılmaz). Alt programın girdisi ve çıktısı bu programa bağlıdır; hata çıktısı (`stderr`) bu programınkiyle aynı yere gider.
- `süreç_yaz(no, satır)`: Metni ve ardından satır sonunu alt programın girdisine yazar. Alt program bitmiş ya da girdisini kapatmışsa hata verir (yazılanı okumadan bitecek bir programda hata ancak sonraki yazmada görülebilir). Yazarken alt programın çıktısı toplanır: iki program birbirini kilitlemez.
- `süreç_oku(no, zaman_aşımı=boş)`: Çıktının sıradaki satırını `\n` olmadan döndürür, çıktı bittiyse `boş`; satır sonu olmayan son parça da satırdır. Süre içinde satır tamamlanmazsa `zaman aşımına uğradı` hatası verir ve gelen parça sonraki okumaya kalır.
- `süreç_girdiyi_kapat(no)`: Alt program girdisinin bittiğini görür; çıktısı okunmayı sürdürür. Yinelenmesi etkisizdir.
- `süreç_bitir(no, süre=boş)`: Girdiyi kapatır, okunmamış çıktıyı atar, bitmesini bekler ve çıkış kodunu döndürür; `süre` saniyede bitmeyen programı zorla durdurur (kod `-9`). Numara bundan sonra geçersizdir. Bitirilmeyen alt program, ana program sonlanınca girdisinin kapandığını görür.
- `http_dinle(kapı=0)`: `127.0.0.1` üzerinde HTTP sunucusu başlatır, dinlenen kapıyı döndürür (`0`: boş bir kapı). Aynı programda zaten dinlenen kapı için çağrı etkisizdir.
- `http_bekle(kapı, süre=boş)`: Tamamı gelmiş sıradaki isteği `{"no": tam, "yöntem": metin, "yol": metin, "sorgu": metin}` olarak döndürür; `süre` saniye dolarsa `boş`. Bütün bağlantılar yalnız bu çağrı sırasında (ve `http_kapat`'ta) ilerler. `yol` yüzde kodlaması çözülmüş hâldedir, `sorgu` gönderildiği gibidir.
- `http_başlık(no, ad)`, `http_gövde(no)`: İsteğin başlığı (yoksa `boş`; yinelenen başlıklar `, ` ile birleşir) ve gövdesi (bayt listesi). İstek yanıtlanınca numarası geçersiz olur.
- `http_yanıt_başlığı(no, ad, değer)`, `http_yanıtla(no, kod, içerik="", tür="txt")`: Yanıta başlık ekler ve yanıtı verir. `Content-Type`, `Content-Length`, `Connection` ve `Transfer-Encoding` başlıklarını sunucu yazar. İstekler herhangi bir sırada yanıtlanabilir.
- `http_dosya_gönder(no, yol, tür=boş)`: Dosyayı `Range`, `If-Range`, `ETag` ve `If-None-Match` kurallarıyla gönderir; `yol` sıradan bir dosya değilse `yanlış` döndürür ve isteği yanıtlamaz.
- `http_kapat(kapı)`: Dinlemeyi bitirir; başlamış yanıtlar en çok 5 saniye beklenir, yanıtlanmamış istekler kapanır.
- Sunucunun kendiliğinden reddettiği istekler: bozuk istek ya da `..` içeren yol `400`, `localhost`/`127.0.0.1` dışında `Host` `403`, 16 MB'tan büyük gövde `413`, 64 KB'tan büyük başlık `431`, parçalı gövde `501`.
- `hata_fırlat(mesaj)`: Belirtilen iletiyle çalışma zamanı hatası fırlatır.
- `doğrula(koşul, mesaj=boş)` (`dogrula`): `koşul` yanlışsıysa `DogrulamaHatasi` fırlatır (`dene ... yakala` ile yakalanabilir); doğruysa `boş` döndürür. (`petek test` sınav çalıştırıcısıyla birlikte kullanılır.)

### 5.8 Çizim (Arı Çizim Modülü)
Bu adlar her programda hazırdır; `kullan "çizim" ç olarak` aynı işlevleri `ç.ileri(50)` biçiminde verir. Sayı isteyen argüman sayı ya da sayı yazan metindir.
- `ileri(adım=50)`: Arıyı baktığı yönde ilerletir ve çizgi çizer.
- `geri(adım=50)`: Arıyı ters yönde hareket ettirir.
- `sağa_dön(derece=60)`: Arının yönünü saat yönünde döndürür.
- `sola_dön(derece=60)`: Arının yönünü saat yönünün tersine döndürür.
- `petek_çiz(kenar=40)`: Arının bulunduğu konuma muntazam altıgen çizer.
- `renk(ad)`: Çizim kaleminin rengini ayarlar: Türkçe renk adı (`"sarı"`, `"kırmızı"`, `"mavi"` vb.; büyük/küçük harf ve Türkçe karakter ayrımı yoktur), SVG renk adı, `#` kodu ya da `rgb(r, g, b)`. Başka bir metin hatadır.
- `kalem_kaldır()`: Kalemi kaldırarak iz bırakmadan hareket etmesini sağlar.
- `kalem_indir()`: Kalemi indirerek çizime devam eder.
- `git(x, y)`: Arıyı koordinat düzleminde belirtilen konuma taşır.
- `konum()`: Arının geçerli `[x, y]` koordinatlarını liste olarak döndürür.
- `açı()`: Arının geçerli bakış açısını derece cinsinden döndürür.
- `ekrana_çiz(genişlik=45, yükseklik=18)`: Çizimi terminale karakterlerle yazar; ikisi de 1 ile 500 arasında tam sayıdır.
- `çizim_kaydet(dosya="petek.svg")`: Yapılan çizimi SVG dosyası olarak kaydeder, dosyanın tam yolunu döndürür.
- `çizim_temizle()`: Tuvali temizler ve arıyı başlangıç noktasına `[0, 0]` getirir.
- `çizim_svg()`: Yapılan çizimin ham SVG metin çıktısını döndürür.

### 5.9 Eşzamanlılık ve Kuyruk
- `arı_başlat(işlev, *argümanlar)`: Verilen işlevi arka planda bağımsız bir işçi arı olarak çalıştırır, arı görevini döndürür (`bekle`, `bitti_mi`, `sonuç`; §4.12). Adlı argüman almaz; onun için `arı başlat selamla(ad: "Ece")` yazılır.
- `petek_kuyruğu(kapasite=0)`: İş parçacıkları arasında güvenli mesajlaşma sağlayan kuyruk nesnesi oluşturur (`koy`, `al`, `boyut`, `boş_mu`; §4.12). Kapasite 0 ya da negatifse kuyruk sınırsızdır.

---

## 6. Sürüm Politikası

Petek dili, topluluk ve öğrenici güvenini korumak amacıyla açık ve öngörülebilir bir sürüm politikası izler.

### 6.1 Anlamsal Sürümleme (Semantic Versioning)
Sürüm numaraları `BÜYÜK.KÜÇÜK.YAMA` (örn. `0.5.0`) biçimindedir:
1. **0.x Dönemi (Geliştirme / Dondurulmamış Aşama):**
   - Dilin eğitim hedeflerine uyumunu sağlamak amacıyla sözdizimsel ve anlamsal değişiklikler (örn. indekslerin 1'den mi 0'dan mı başladığı) küçük sürümlerde (`0.5`, `0.6`) yapılabilir.
2. **1.0 ve Sonrası (Kararlı Sürüm Sözü):**
   - **BÜYÜK Sürüm Değişimi (1.0 -> 2.0):** Geriye uyumsuz, kırıcı sözdizim veya davranış değişiklikleri.
   - **KÜÇÜK Sürüm Değişimi (1.0 -> 1.1):** Geriye dönük uyumlu yeni özellikler, yeni yerleşik işlevler veya ek sözdizim kolaylıkları.
   - **YAMA Sürüm Değişimi (1.0.0 -> 1.0.1):** Geriye dönük uyumlu hata düzeltmeleri, performans ve dokümantasyon iyileştirmeleri.

### 6.2 Amortisman ve Kaldırma Süreci
1.0 sürümünden sonra dilden herhangi bir anahtar kelime veya işlev doğrudan kaldırılamaz:
- Kaldırılması planlanan özellik, en az **bir tam küçük sürüm** boyunca çalışmaya devam eder fakat kullanımında amortisman uyarısı (`DeprecationWarning`) üretilir.
- Özellik ancak bir sonraki büyük sürümde (`2.0`) tamamen kaldırılabilir.

### 6.3 Petek Geliştirme Önerisi (PGÖ) Süreci
Dile yeni bir sözdizimi eklenmesi, anahtar kelime revizyonu veya standart kütüphane mimarisinin değiştirilmesi Python'un PEP sürecine benzer şekilde **PGÖ (Petek Geliştirme Önerisi)** belgeleriyle teklif edilir.
- Teklifler `docs/pgo/` dizini altında numaralandırılmış markdown dosyaları olarak tutulur.
- Her teklif `docs/pgo/0000-sablon.md` şablonunu takip etmek zorundadır.

### 6.4 0.7.0'da Kaldırılanlar (Removed in 0.7.0)
0.6.0'da kullanımdan kalkma uyarısı verilen aşağıdaki yapılar (karar: 2026-11-21) **0.7.0'da kesin olarak kaldırılmıştır** ve açıklayıcı ipucuyla hata üretir:
1. **Sözlükte Nokta Erişimi (`s.anahtar`):** Nokta erişimi yalnızca kalıp alanları, metotlar, modüller ve UFCS içindir. Sözlük öğelerine erişmek ve atamak için `s["anahtar"]` yazılmalıdır.
2. **`yoksa` Boş-Birleştirme İşleci:** Boş-birleştirme için `boşsa` işleci (`ad boşsa "Misafir"`) kullanılmalıdır. `yoksa` yalnızca `değilse`, `ise ... yoksa` ve `yoksa eğer` rollerinde geçerlidir.
3. **`eklen` Yerleşik İşlevi:** Koleksiyon HEDEF rolünde olduğunda işlem yerindedir ("listeye ekle"); yerinde eklemek için `ekle(l, x)` ya da `l.ekle(x)` yazılmalıdır. Saf kopya `ekli` aynen korunur.

### 6.5 0.8.0'da Değişenler (Kırıcı Değişiklikler)
0.8.0 sürümü aşağıdaki geriye uyumsuz değişiklikleri içerir; yeni özellikler ve geçiş örnekleri [Değişiklik Günlüğü](../CHANGELOG.md)'ndedir. Kaldırılan yazımlar açıklayıcı ipucuyla hata verir; **sessiz** diye işaretlenenler eski programda hata vermeden farklı sonuç verebilir.
1. **0 tabanlı indeks (§4.6, sessiz):** `l[0]` ilk öğedir; `her i, x içinde l` döngüsünde `i` ve `çıkar`/`sil` konumları 0'dan başlar. Sayma aralıkları (`1 .. 5`) iki ucu dahil kalır.
2. **Python dilimi (§4.6):** `l[baş:bitiş:adım]`, bitiş hariç; eski `l[a .. b]` dilimi sözdizimi hatası verir ve karşılığını önerir.
3. **Üs işleci `**`:** `^` sözcük hatası verir (bit düzeyinde özel veya için `bit_özel_veya`).
4. **`son` kaldırıldı:** bloklar yalnız girintiyle biter; tek başına `son` sözdizimi hatasıdır.
5. **Zincirli karşılaştırma (§4.3, sessiz):** `a < b < c` artık `a < b ve b < c` demektir; eskiden `(a < b) < c` diye hesaplanıyordu.
6. **Kalıp örneklerinde yapısal eşitlik (§4.9, sessiz):** `==` alanları karşılaştırır (eskiden kimlik); kalıp örnekleri sözlük anahtarı ve küme elemanı olamaz.
7. **Kurucu adları (§4.9, sessiz):** yalnız `kur`, `başlat` ve `baslat`; `oluştur`, `olustur` ve `__kur__` sıradan metottur, iki kurucu adı aynı kalıpta sözdizimi hatasıdır.
8. **`yakala` hata değişkeni bloğa yerel (§4.10, sessiz):** dıştaki aynı adlı değişken korunur; eskiden hata metni onun üzerine yazılıyordu.
9. **Eğitim kipinde tür parametresi yok:** `kalıp Kutu[T]:` ve `işlev f[T](x)` sözdizimi hatası verir (sistem kipinde geçerlidir); `f[i](5)` indeksleme ve ardından çağrıdır.

---

## 7. 1.0 Öncesi Kapanması Gereken Kararlar

Aşağıdaki konular 1.0 nihai sürümüne ulaşılmadan önce proje yürütücüsü ve topluluk tarafından karara bağlanmalıdır (bu liste bilgilendirme amaçlıdır; karar verilmemiştir):

1. **Eş Anlamlı Anahtar Kelimeler:**
   - İşlev tanımlama kelimeleri: `işlev`, `görev`, `eylem`, `işlem`, `fonksiyon` teke mi indirilmeli, yoksa hepsi kalmalı mı?
   - Fonksiyon dönüş kelimeleri: `döndür`, `ver`, `üret` ayrımı nasıl netleşecek?
   - Koşul alternatifi: `değilse` ve `yoksa` birlikte mi kalacak?
   - Boru hattı sembolü: `->` ve `|>` tek biçime indirgenecek mi?
   - Hata yakalama: `yakala` ve `aksilik olursa` birlikteliği.
2. **`üret` ve `görev` Sözcüklerinin Ayrılması:**
   - `üret` sözcüğünün üreteçler (`yield`) için ayrılması.
   - `görev` sözcüğünün eşzamanlı görevler (`task`/`async`) için ayrılması.
3. **Standart Biçimlendirici:**
   - Resmi Petek kod biçimlendiricisi (`biçimle` / `petek format`) komutunun geliştirilmesi.
4. **Dil Seviyeleri (Öneri 5.9):**
   - Eğitim kademelerine göre (Başlangıç, Temel, İleri) dil seviyelerinin veya modlarının CLI/yapılandırma seviyesinde sınırlandırılması.

---

## 8. Açık Sorular ve Belirsizlikler

### 8.1 Kod ve Belge Çelişkileri / Tasarım Belirsizlikleri
1. **`kullan` Ad Alanı Çiftlemesi (Çözüldü — Görev 9.2):** `kullan` deyimi geriye dönük uyumluluk için modül öğelerini ana ortama aktarmayı sürdürürken, isteğe bağlı `kullan "modul.bal" olarak takma_ad` (ve `kullan cizim olarak cz`) ad alanı sözdizimi eklenerek genel kapsam kirliliği ve ad çakışması sorunu giderildi.
2. **Döngü Dışında `kır` ve `devam` (Çözüldü — GÖREV 6-1b):** Döngü dışında (en dış düzeyde veya döngü içindeki bir işlev gövdesinde) `kır` veya `devam` kullanıldığında ayrıştırma sırasında sözdizim hatası (`SozdizimHatasi`) fırlatılır ("`kır` yalnızca bir döngünün içinde kullanılabilir.").
3. **Tekli Ünlem (`!`):** Belirteç çözümleyicide `!` karakteri `BelirtecTuru.DEGIL` üretir. Dolayısıyla hem `değil x` hem de `!x` çalışmaktadır. Petek'in Türkçe sadelik vizyonunda sembolik `!` kalmalı mıdır?
4. **Negatif Bölme ve Kalan Semantiği:** `Decimal` ve `int` için negatif sayılarda tam bölme (`//`) ve mod (`%`) işlemlerinde okul matematiğindeki beklentiler ile Python `Decimal` varsayılanları arasındaki olası sınır durumlar test takımıyla tam denetlenmelidir.
5. **Seçim Yapısında Eşleşmeme Davranışı:** `seç` veya `değerine göre` yapısında hiçbir durum eşleşmezse ve `değilse` dalı yoksa program sessizce devam eder; bir hata fırlatılmaz.
6. **Aralık Döngüsünde `yap` ve `:` Birlikteliği (Çözüldü — GÖREV 6-1b):** `_aralik_dongusu_deyimi` metodunda hem `yap` hem `:` belirteçlerinin birlikte (`yap:`) ardışık olarak tüketilmesi sağlandı; diğer döngü yapılarıyla tutarlı kılındı.
7. **Son Takılı `içinde` ve Köşeli Parantez Çakışması:** Son takılı içinde kuralında (`öğe koleksiyon içinde`), eğer koleksiyon doğrudan köşeli parantezli bir liste değişmezi ise (`"a" ["a", "b"] içinde`), ayrıştırıcı `"a"[...]` ifadesini indeksleme olarak algılamaktadır; bu nedenle son takılı içinde yapısı pratikte bir değişken veya ad (`"a" kovan içinde`) ile kullanılmak durumundadır.

### 8.2 Testi Eksik Kurallar
Aşağıdaki kurallar kodda uygulanmış olmakla birlikte henüz doğrudan adanmış birim testlerine sahip değildir:

1. **Güvenli Mod Dosya Engeli Varyasyonları:** `dosya_sil`, `dosya_ekle`, `dosya_var_mı`, `petek_yaz`, `petek_oku` işlevlerinin güvenli modda `CalismaZamaniHatasi` fırlattığının doğrudan testi (`test_petek.py`'da yalnızca `sayı_oku` ve `web_guvenli_mod` test edilmiştir).
2. **Hatalı Girinti Seviyesi Hatası:** Önceki girinti seviyeleriyle örtüşmeyen girintide fırlatılan `SozcukHatasi("Hatalı girinti seviyesi...")` testi.
3. **Çok Satırlı Blok Yorumu:** `/* ... */` çok satırlı yorum sözdiziminin belirteç çözümleyicide yok sayıldığının doğrudan testi.

---

## 9. Tür Bildirimleri ve petek denetle (Aşama A)

> **Testler:** `test_petek.py`, `test_denetle.py`, `test_cevirici.py`

Petek'in Aşama A geliştirme döngüsünde (PGÖ 0002 yol haritası ve PGÖ 0003 kararları), sisteme isteğe bağlı statik tür bildirimleri ve `petek denetle` aracı kazandırılmıştır.

### 9.1 Temel İlkeler
1. **Çalışma Zamanı Sıfır Maliyet:** Eğitim kipinde ve dinamik çalışma ortamında tür bildirimleri çalışma zamanında tamamen yok sayılır. Yorumlayıcı (`yorumlayici.py`) ve çevirici (`cevirici.py`) üzerinde sıfır ek yük oluşturur; derleyici (`petek derle`) de bildirime bakmaz, türü değerden çıkarır.
2. **Yalnızca `petek denetle` Denetler:** Tür ve kapsam denetimi kod çalıştırılmadan, doğrudan AST üzerinde statik analiz yürüten `petek denetle` komutu tarafından gerçekleştirilir.
3. **Kademeli Tür Yaklaşımı (Gradual Typing):** Türü bilinmeyen değişken ve ifadeler `herhangi` sayılır ve kesin olmayan durumlarda hata üretilmez. Türsüz dinamik kodda yalnızca kesin hatalar (tanımsız ad, geçersiz aralık aşımı vb.) raporlanır.
4. **Sıfır Yanlış Alarm:** Var olan geçerli dinamik programlar ve örnekler (`ornekler/`) sıfır hata ile denetimden geçer. Yanlış alarm, denetleyicinin en kritik hatası olarak kabul edilir.

### 9.2 Biçimsel Dilbilgisi (EBNF)

```ebnf
degisken_tanimi     ::= ( "değişken" | "degisken" ) ad [ ":" tur_ifadesi ] [ "=" ifade ]
sabit_tanimi        ::= "sabit" ad [ ":" tur_ifadesi ] "=" ifade

islev_tanimi        ::= ( "işlev" | "islev" | "fonksiyon" | "görev" | "gorev" | "eylem" | "işlem" | "islem" ) ad
                        "(" [ parametre_listesi ] ")" [ tur_ifadesi ( "döndürür" | "dondurur" ) ]
                        ( ":" blok | "=" ifade )

parametre           ::= ad [ ":" tur_ifadesi ] [ "=" ifade ]

kalip_alani         ::= ad ":" tur_ifadesi [ "=" ifade ]

tur_ifadesi         ::= temel_tur
                      | "belki" tur_ifadesi
                      | SAYI tur_ifadesi
                      | tur_ifadesi ( "dizisi" | "dizisi" )
                      | "kesit" tur_ifadesi
                      | ad "[" tur_ifadesi { "," tur_ifadesi } "]"
                      | ad
```

> **Not:** "->" işleci dönüş türü için KULLANILMAZ (Öneri 5.6 gereği "->" yalnızca veri akışı / boru hattı içindir). Dönüş türü için `döndürür` (veya `dondurur`) bağlamsal anahtar kelimesi kullanılır (ör. `işlev topla(a: tam32, b: tam32) tam32 döndürür:`).

### 9.3 Tür Adları ve Takma Adlar
Tür adları **bağlamsaldır** (contextual); yalnızca tür konumu beklendiğinde tür olarak yorumlanır. Başka konumlarda değişken veya yerleşik işlev adı (`metin()`, `sayı()`) olarak serbestçe kullanılmaya devam eder.

- **Temel Türler:**
  - Tam sayılar: `tam`, `tam8`, `tam16`, `tam32`, `tam64`
  - Doğal sayılar: `doğal`, `doğal8`, `doğal16`, `doğal32`, `doğal64`
  - Gerçek sayılar: `gerçek`, `gerçek32`, `gerçek64`
  - Eğitim kipi genel sayı türü: `sayı`
  - Diğer temel türler: `mantık`, `metin`, `karakter`, `bayt` (= `doğal8`), `boyut`, `herhangi` (açık dinamik tür).
- **Takma Adlar (Aliases):**
  - `tam` = `tam64`
  - `doğal` = `doğal64`
  - `gerçek` = `gerçek64`
  - `bayt` = `doğal8`
  - `sayı` = genel sayı türü (tam ve gerçek türleriyle genişleyen uyumluluk)
- **ASCII İkizleri:**
  Tüm tür adları Petek'in ASCII katlama mekanizmasıyla ikizleriyle desteklenir (`dogal`, `gercek`, `mantik`, `dizisi`, `dondurur` vb.).

### 9.4 Kanonik Yazım Kuralı
1. **Tek Düzeyli Dizi:** `tam32 dizisi`, `metin dizisi` şeklinde tamlama biçiminde yazılır. Köşeli biçim (`dizi[tam32]`) kabul edilir ancak `petek denetle` eğitici bir **NOT** üretir ("tam32 dizisi yaz"). Notlar hata sayılmaz ve çıkış kodunu 1 yapmaz.
2. **Çok Parametreli ve İç İçe Türler:** Köşeli biçimde yazılır: `sözlük[metin, tam32]`, `dizi[dizi[gerçek64]]`, `Kutu[tam32]`. İç içe yapılarda kanonik notu üretilmez.

### 9.5 Denetim Kuralları (`petek denetle`)
1. **Tanımsız Ad:** Görünür kapsamlarda veya yerleşiklerde bulunmayan adlar tespit edilir. İngilizce adlar için Türkçe sözlük, öteki adlar için yorumlayıcının ipucuyla aynı ölçütle en yakın ad önerilir (`hata.en_yakin_aday`: Türkçe çekim ekleri ve ünsüz yumuşaması, benzerlik (en az 0,7) yazıldığı gibi ve Türkçe harfler katlanarak; öneri her zaman asıl yazımla verilir: `yass` → `yaş`, `cikr` → `çıkar`). Adaylar adın yazıldığı yerden görünen adlardır: yereller ve parametreler, dıştaki işlevin yerelleri (kapanış), kalıp gövdesinde ve metotlarda `bu`/`kendisi`, küreseller ve yerleşikler. Değer yerinde dil sabitleri `doğru`, `yanlış`, `boş` da adaydır (`dogr` → `doğru`); çağrı hedefinde değildir, çünkü çağrılamazlar (`dogr(5)` → `doğrula`). `yok` (`boş`'un eşi) ve ASCII yazımlar önerilmez. Eğitim kipinde adlar çalışırkenki sırayla bağlanır: yerleşikler, `pi` ve `PI` program başlarken, öteki adlar onları bağlayan satırda; sabitler dışında hepsine sonradan başka türde değer verilebilir. Blokta (`eğer`, döngü, `… değerine göre`, `dene`) bağlanan ad bloktan sonra da tanımlı sayılır, aynı `eğer`in öteki dalında sayılmaz. Döngü gövdesinin aşağısında bağlanan ad, yukarıda okunursa ilk turda tanımsızdır; okuma ilk turda atlanabiliyorsa (`eğer` içinde, `ve`nin sağında, `olmazsa`nın solunda) bildirilmez. Gövdesi sonra çalışan işlev, kısa işlev ve varsayılan parametre değeri, bulunduğu gövdenin aşağısında bağlanan adları da görür. `sabit` ve bildirilen tür, satırının çalıştığı kesinse bağlayıcıdır: `eğer` ile `değilse`nin ikisinde de tanımlanan sabite sonradan değer verilemez, yalnız birinde tanımlanana verilen değer bildirilmez. Ad farklı tanımlara bağlı olabiliyorsa (iki dalda iki ayrı işlev, işlevin adına sonradan verilen değer, başka bir işlevin de değer verdiği değişken) türü ve parametreleri bilinmez sayılır. İşlevin ya da kalıbın adına çağrılamayan bir değer verilmesi hata değil, uyarıdır.
2. **Tür Uyumu ve Parametreli Türler:** Bildirimli değişkene, alana veya parametreye uyumsuz türde değer verilmesi engellenir. Dizi ve sözlük değişmezleri parametreli türlerle (`T dizisi`, `dizi[T]`, `sözlük[K, V]`, `belki T`, `N T`) uyumlu kabul edilir; eleman, anahtar ve değer türleri çıkarılabiliyorsa alt tür düzeyinde denetlenir (örn. `tam32 dizisi = [1, "x"]` eleman uyuşmazlığı hatası üretir). Sabit boyutlu dizilerde uzunluk uyuşmazlığı (`4 bayt = [1, 2]`) denetlenir.
3. **Sabit Genişlik ve Aralık Aşımı:** Sabit genişlikli tam/doğal türlerde sınır dışı değişmezler (`doğal8 = 300`, `doğal32 = -1`, `tam32 = 3.5`) hata üretir.
4. **Çağrı Denetimi ve Hal Ekli Adlı Argümanlar:** Kullanıcı işlevleri ve standart yerleşikler için parametre sayısı, adlı argüman adları ve bildirimli parametrelere verilen argüman türleri statik olarak denetlenir. Tek anlam kaynağı ilkesi gereği ad çözümleme mantığı (`arguman_adini_coz`), çalışma zamanı bağlama motoru (`calisma.py`) ile tamamen ortaktır; ASCII ikizleri ve Türkçe hal ekleri (`-e`, `-i`, `-den`, `-le`: örn. `başlangıçtan: 1, bitişe: 5`) denetleyici tarafından da geçerli kabul edilir. Eğitim kipinde kalıp kurucuları, kurucusuz kalıplar, metotlar, noktalı çağrılar, yüklenen kovanların işlevleri ve kalıpları da denetlenir; ileti ve ipucu programın çalışırken verdiğiyle aynıdır (2026-12-24).
5. **Dönüş Türü Denetimi:** Bildirilen dönüş türüne (`tam32 döndürür:`) aykırı `döndür` ifadeleri denetlenir.
6. **Belki ve Boş Değer:** `belki` ile nitelenmemiş bildirimli türlere `boş` atanması hata üretir ("boş değeri yalnızca 'belki TÜR' türüne verilebilir").
7. **Çıkış Durumu:** Hata varsa çıkış kodu 1, hata yoksa (yalnızca not olsa dahi) 0 döner. Tüm tanılamalar sırayla ekrana basılır ve özet satırı en sonda yer alır.
8. **`kullan` ile Gelen Adlar (Eğitim Kipi):** Kovan dosyası çalıştırılmadan okunur; içindeki hatalar o dosya denetlenirken bildirilir. `kullan` satırı çalışırken hangi adları bağlıyorsa denetimde de onları bağlar: kovanın üst düzey adları (kendi `kullan`larıyla gelenler ve bloklarında bağlananlar dahil) ile kısa adı, takma ad verilmişse yalnız o. Adlar o satırdan sonra tanımlıdır (`'X' adını, onu getiren 'kullan' satırından önce kullanıyorsun.`), aynı adı birden çok satır bağlarsa sonra çalışan geçerlidir; gelen adlar sabit değildir, yeniden değer verilebilir. Kovanda olmayan üyeye erişim (`m.ad`) hatadır; `m.ad(...)` çağrısı, görünen `ad` işlevi modülü ilk argüman olarak alabiliyorsa geçerlidir. Bulunamayan, okunamayan, sözdizimi hatalı ya da kendi koşulsuz `kullan`ı yüklenemeyen kovan yalnız üst düzeydeki koşulsuz `kullan` satırında bildirilir: blokta ya da işlevde kovan isteğe bağlı olabilir (`dene` / `yakala`). Adları bilinemeyen bir kovan yüklendikten sonra (yüklenemiyor ya da adı çalışırken hesaplanıyor) tanımsız ad bildirilmez.
9. **Nokta Erişimi ve Çağrısı (Eğitim Kipi, 2026-12-24):** `x.ad`, `x.ad(...)` ve `x.ad = v` çalışırkenki çözümleme sırasıyla (§5.2) denetlenir. `x`'in türü kesinse ve o türde işlem hiçbir zaman çalışmıyorsa hata bildirilir: sayıda, metinde, listede ya da sözlükte nitelik okuma ve yazma, hiçbir yerde tanımlı olmayan bir işlevin çağrılması. `x`'in türü bilinmiyorsa (parametre gibi) programın hiçbir kalıbında, işlevinde ve yerleşiklerde geçmeyen ad, üst düzeyde hata, işlevin içinde ise yalnız belli bir düzeltmesi varsa (İngilizce ad, yazım yanlışı) uyarı olur. Çağrılamayan bir değerin çağrılması (`f = 5` sonra `f(1)`), başlangıç değeri verilmeden yerleşiğin adıyla `toplam += x` yazılması, kalıbın dışında `bu` ve oluşmamış alanın okunması da hatadır.
10. **Kesin Hatalı İşlem (Eğitim Kipi, 2026-12-24):** İşlenenlerin türü ya da değeri kesinse ve işlem o türün hiçbir değerinde çalışmıyorsa satır, yorumlayıcının iletisi ve ipucuyla hata olarak bildirilir: `yaş = oku("Yaş? ")` sonrası `yaş + 1` ya da `yaş < 18`, `1 / 0`, `"Sayı: " + 5`, `uzunluk(5)`, `{[1]: 2}`. İşlem, türün temsilci değerleriyle çalışma anı işlevlerinin kendisinde denenir (`kesin_hata.py`), bu yüzden ayrı bir kural listesi yoktur. `dene` bloğunda ve `olmazsa`nın solunda bildirilmez; türü sonradan değişen adda ve tek değeri `boş` olan adda denetleyici susar. İki yazım çalıştığı hâlde uyarı alır: sonucu hep `boş` olan `ad = yaz("Adın?")` ve tek öğeli liste veren `[1 .. 5]`.

---

## 10. Sistem Kipi (Aşama B)

> **Not:** Sistem kipi donduruldu (karar: 2026-11-22); isteğe bağlı ileri düzey katman olarak çalışmaya devam eder, yeni özellik eklenmez. Yeni işler tür yazmadan derleme yönündedir (`docs/DERLEME.md`).

> **Testler:** `test_sistem.py` (112 test), `test_ornekler.py`, `ornekler/14_sistem_kipi.bal`  
> **Referans Kararlar:** PGÖ 0002 Aşama B, PGÖ 0003 Kararları (K1–K6, K9, K15, K16).

Petek'in Aşama B geliştirme döngüsünde, dilin sistem programlama hedeflerini gerçekleştirmek üzere kesin tür garantili, kademeli olmayan ve sıfır çalışma zamanı ek yükü hedefleyen **Sistem Kipi** tanımlanmıştır. Aşama B1, sistem kipinin statik denetimini ve tür kurallarını eksiksiz uygular; Aşama B2 ise başvuru yorumlayıcısında (`SistemYorumlayici`) sabit genişlikli tamsayı ve IEEE 754 kayan nokta çalışma zamanı semantiğini devreye almıştır. Bu anlam ileride C arka ucunun diferansiyel testinde kehanet (oracle) olarak kullanılır.

### 10.1 Kip Bildirimi (`kip_belirle`, K15)
1. **Sözdizimi:** Bir Petek kaynak dosyasının kipini belirlemek için dosyanın en başında (yalnızca yorumlar ve boş satırlardan sonra, ilk kod satırından önce ve girintisiz) özel kip bildirimi yorumu yer alır:
   - `# kip: sistem` (veya `# kip: egitim` / `# kip: eğitim`)
   - Boşluklar esnektir: `#kip:sistem` ve `#  kip :  sistem` geçerlidir.
   - Bildirim yalnızca küçük harflerle yazılabilir; dosya başında büyük harf içeren veya tanınmayan varyasyonlar (`# kip: SISTEM`, `# kip: sistm`) sözcük düzeyinde reddedilir.
   - Girintili (`    # kip: ...`) ya da satırda kod varken yazılan (`x = 1 # kip: ...`) `# kip:` satırları sıradan yorum sayılır.
2. **Varsayılan Kip:** Dosyada hiçbir kip bildirimi yoksa kip varsayılan olarak `eğitim` kipidir. Var olan dinamik Petek programlarının davranışı kesinlikle değişmez.
3. **Kip Hataları:**
   - **Gecikmiş Bildirim:** İlk yürütülebilir koddan sonra, girintisiz olarak yazılan ve değeri tanınan bir kip adı (`sistem`, `eğitim`, `egitim`) olan `# kip:` satırı derleme hatasıdır: `"Kip bildirimi dosyanın başında, ilk koddan önce olmalı."` Tanınmayan değer taşıyan girintisiz `# kip:` satırları ilk koddan sonra sıradan yorum sayılır.
   - **Bilinmeyen Kip:** Dosya başında `"Bilinmeyen kip 'sistm'. Geçerli kipler: eğitim, sistem."` (en yakın öneri ipucu ile).
   - **Çelişen Bildirimler:** Dosya başında birden fazla ve birbiriyle çelişen kip bildirimi yer alamaz.

### 10.2 Sistem Kipi Tür Sistemi ve Kanonik Adlar
Sistem kipinde dinamik türleme (`herhangi`) ve genel sayı türü (`sayı`) tamamen yasaktır. Bütün ifadeler statik olarak kesin bir türe sahip olmalıdır.

- **Kanonik Çözümleme:**
  - `tam` $\rightarrow$ `tam64`
  - `doğal` $\rightarrow$ `doğal64`
  - `gerçek` $\rightarrow$ `gerçek64`
  - `bayt` $\rightarrow$ `doğal8`
  - `boyut` $\rightarrow$ Hedef mimariye bağlı en az 32-bit, en fazla 64-bit işaretsiz tamsayı türüdür. Başvuru ortamında `doğal64` genişliğindedir ancak ayrı bir semantik tür olarak ele alınır.
- **Kullanıcı Bildirimleri:** Hata iletilerinde kullanıcının yazdığı orijinal tür adı korunur.

### 10.3 Örtük ve Açık Tür Dönüşüm Kuralları (R1–R4)
Sistem kipinde veri kaybı veya işaret belirsizliği yaratabilecek hiçbir dönüşüm örtük (otomatik) yapılmaz:

- **R1 (Tamsayılar Arası Dönüşüm):** Bir $S$ tamsayı türü $T$ tamsayı türüne **yalnızca $T$, $S$'nin BÜTÜN olası değerlerini kapsayabiliyorsa** örtük dönüşür:
  - Geçerli örtük örnekler: `tam32` $\rightarrow$ `tam64`, `doğal8` $\rightarrow$ `tam16`, `doğal32` $\rightarrow$ `doğal64`, `doğal32` $\rightarrow$ `tam64`.
  - `boyut` türü için: `doğal8`/`doğal16`/`doğal32` $\rightarrow$ `boyut` ve `boyut` $\rightarrow$ `doğal64` örtüktür.
  - Veri kaybı veya işaret uyumsuzluğu olan diğer tüm yönler açık dönüşüm gerektirir: `tam32(x)`.
- **R2 (Tamdan Gerçeğe Dönüşüm):** Tamsayı türleri aritmetikte, karşılaştırmada, atamada, argüman aktarımında ve işlev dönüşünde örtük olarak gerçek türlerine dönüşür (`tam32` $\rightarrow$ `gerçek64`).
  > **Not:** `tam64` ve `doğal64` türlerinden `gerçek64`'e dönüşümde $2^{53}$ değerinin üzerindeki sayılarda IEEE 754 yuvarlama hassasiyet kaybı oluşabilir.
- **R3 (Gerçekten Tama Dönüşüm):** Gerçek türlerden tamsayı türlerine örtük dönüşüm kesinlikle yasaktır; her zaman açık kesme/dönüştürme gerekir: `tam32(x)`.
- **R4 (Gerçekler Arası Dönüşüm):** `gerçek32` $\rightarrow$ `gerçek64` dönüşümü örtüktür; `gerçek64` $\rightarrow$ `gerçek32` dönüşümü açık olmalıdır: `gerçek32(x)`.

### 10.4 Değişmezler ve İki Yönlü Tür Çıkarımı (R5)
- **Tamsayı Değişmezleri:** Türsüz bir tamsayı değişmezi (örn. `42`), kullanıldığı bağlamın beklenen türünü alır (iki yönlü çıkarım): atanan değişken türü, işlev parametresi, dönüş türü veya ikili işlemdeki diğer türlü işlenen. Değişmez değer bağlam türünün sınırlarını aşıyorsa derleme hatası verilir. Herhangi bir bağlam yoksa varsayılan tür `tam` (`tam64`) kabul edilir.
- **Tekli Eksi Sınırı:** Tekli eksi ile değişmez tamsayı tek bir negatif sabit olarak çözümlenir; örneğin `-128` değişmezi `tam8` türü için geçerli bir sınır değerdir.
- **Ondalıklı Değişmezler:** Ondalıklı bir değişmez varsayılan olarak `gerçek64`'tür; `gerçek32` bağlamında otomatik olarak `gerçek32` olur. Gerçek bağlamındaki tamsayı değişmezi de gerçek türe genişletilir.
- **Karakter Değişmezi:** Tek karakterlik metin değişmezi (`"a"`), `karakter` bağlamında `karakter` türüne uyarlanır.

### 10.5 İkili İşlemler, Üs, Bölme ve Karşılaştırma (R6–R8)
- **R6 (İkili Aritmetik: `+`, `-`, `*`, `//`, `%`):**
  - İki tamsayı işlenen arasında işlem yapılıyorsa ortak tür, diğer işlenenin bütün değerlerini kapsayabilen işlenenin türüdür.
  - İki işlenen birbirini kapsayamıyorsa (örn. `tam32 + doğal32` veya `tam64 + doğal64`), doğrudan işlem yapılamaz ve açık dönüştürme hatası verilir: `"'tam32' ile 'doğal32' türleri doğrudan birlikte kullanılamaz; ikisi de ötekinin bütün değerlerini tutamaz. İpucu: Birini açıkça dönüştür: tam64(a) + tam64(b)"`.
  - İşlenenlerden biri gerçek türündeyse sonuç `gerçek64`'tür (her iki işlenen de `gerçek32` ise sonuç `gerçek32`'dir).
  - İşlem işlenenlerin ortak türünde icra edilir; hedef atama türü işlemi genişletmez (`x: tam64 = a32 * b32` işleminde çarpma `tam32` genişliğinde yapılır).
  - `metin + metin` birleştirmedir. Metin ile sayı türünün `+` ile toplanması yasaktır (`metin(x)` önerilir).
- **R6b (Üs Alma: `**`):**
  - Sonuç türü **tabanın türüdür**. Üs herhangi bir tamsayı türü olabilir.
  - Taban tamsayı türündeyse üs negatif olamaz (sabit negatif üs derleme hatasıdır).
  - Taban veya üs gerçek türündeyse sonuç gerçek türünde döner.
- **R7 (Kayan Nokta Bölmesi: `/`):**
  - Tamsayılar arası bölme işlemi (`tam / tam`) `gerçek64` sonucunu üretir; her iki işlenen de `gerçek64`'e genişletilir (K4).
  - Tamsayı değişkenine `/` ile bölme atanamaz: `x: tam32 /= 2` hatasında `"Tam bölme için x = x // 2 yaz"` ipucu verilir.
- **R8 (Karşılaştırma: `==`, `!=`, `<`, `<=`, `>`, `>=`):**
  - İşlenenler ortak türe getirilir; ortak tür yoksa hata verilir. Sonuç her zaman `mantık` türüdür.
  - `==` ve `!=` yalnızca sayı türleri, `mantık`, `karakter`, `metin` ve `belki T` ile `boş` arasında desteklenir. Dizi ve kalıp karşılaştırmaları Aşama B1'de henüz desteklenmemektedir.
  - **K5 Kayan Nokta Eşitlik Uyarısı:** Gerçek sayılarda `==` ve `!=` kullanımı uyarı üretir: `"Gerçek sayıları == ile karşılaştırmak yanıltıcı olabilir (0.1 + 0.2 == 0.3 yanlış çıkar). İpucu: yakın_mı(a, b) kullan."`

### 10.6 Mantık Koşulları, Taşmalar ve Atamalar (R9–R14)
- **R9 (Mantık Koşulu Zorunluluğu):** `eğer`, `iken`, `olana kadar`, `ise ... yoksa` ifadeleri ile `ve`, `veya`, `değil` işleçlerinin tüm işlenenleri kesinlikle `mantık` türünde olmalıdır. Örn. `eğer x:` tamsayı ise hata verilir: `"Sistem kipinde koşul 'mantık' türünde olmalı; 'tam32' verdin. İpucu: x != 0 yaz."`
- **R10 (Sabit İfade Taşması):** Yalnızca değişmezlerden oluşan sabit ifadelerin değeri derleme anında hesaplanır. Türün sınırlarını aşıyorsa derleme hatası üretilir (örn. `değişken x: tam32 = 2 ** 31` derleme hatasıdır). Sabit bölen 0 ise derleme anında sıfıra bölme hatası verilir.
- **R11 (Doğal Türlerde Tekli Eksi):** `doğal` türlerinde tekli eksi (`-u`) yasaktır.
- **R12 (`belki T` ve `boşsa` Güvenliği):**
  - `belki T` türündeki bir değer doğrudan aritmetikte veya kesin $T$ bekleyen yerlerde kullanılamaz: `"'belki tam32' değeri doğrudan kullanılamaz; önce boşluğunu ele al: x boşsa 0."`
  - `boşsa` işleci (`x boşsa varsayılan`): Sol işlenen `belki T` türünde olmalıdır (değilse derleme hatası verilir). Sağ işlenen $T$ bağlamında tür çıkarımına tabi tutulur ve değişmezler $T$'ye uyarlanır; sağ taraf $T$'ye örtük dönüşmelidir. İfadenin sonuç türü $T$'dir (örn. `(y boşsa 0) + 1` ifadesinde `y: belki tam32` ise sonuç `tam32` olur).
  - `belki T` türündeki bir değerin `boş` ile karşılaştırılması (`y == boş`, `y != boş`) serbesttir ve derleme hatası vermeden `mantık` türü üretir.
- **R13 (İlk Değer Zorunluluğu):** Sistem kipinde `değişken x: T` tanımında ilk değer verilmesi zorunludur. İlk değersiz bildirim yalnızca `belki T` türü için geçerlidir (varsayılan değeri `boş` olur). Diğer türlerde hata verilir: `"Sistem kipinde 'x' değişkenine ilk değer vermelisin. İpucu: değişken x: tam32 = 0"`.
- **R14 (Bileşik Atama):** `x += e` bileşik ataması `x = x + e` kurallarıyla denetlenir. Sağ tarafın sonucu sol tarafın türüne örtük dönüşemiyorsa hata fırlatılır.
- **R15 (Sözlük Kuralları: `sözlük[K, V]`):**
  - Sözlükler `sözlük[K, V]` kanonik parametrik türüyle tanımlanır (örn. `değişken s: sözlük[metin, tam32] = {"a": 1}`).
  - Değişmez sözlüklerde anahtar ve değerler beklenen `sözlük[K, V]` bağlamına göre uyarlanır. Bağlamsız değişmezlerde tür ilk çiftten çıkarılır. Türsüz boş `{}` sözlük bildirimleri yasaktır; açık tür bildirimi zorunludur.
  - Öğe erişimi `s[k]` ile yapılır; $k$ anahtarı $K$ türüne örtük dönüşmelidir ve ifade $V$ türünü üretir.
  - Öğe ataması `s[k] = v` ile denetlenir; $k$ anahtarı $K$'ya, $v$ değeri $V$'ye örtük dönüşmelidir.
  - Yineleme: `her k, v içinde s:` sözdiziminde anahtar $k: K$, değer $v: V$ türünü alır; tek değişkenli `her k içinde s:` ise anahtar üzerinde döngü kurar ($k: K$).
  - Üyelik ve uzunluk: `k s içinde` anahtar üyeliğini denetler ve `mantık` üretir; `uzunluk(s)` sözlükteki çift sayısını verir (`tam64`). Nokta ile erişim (`s.x`) yasaktır (`s["x"]` kullanılmalıdır).

### 10.7 Sistem Kipi Yasakları ve Katılık Kuralları (K16)
Sistem kipi, dilin dinamik özelliklerini bilinçli olarak sınırlar:
1. **Türsüz Değişken Yasaktır:** İlk değerinden tür çıkarılamayan veya türü bildirilmeyen değişkenler derleme hatasıdır (örn. boş dizi `[]` bildiriminde `değişken d: tam32 dizisi = []` zorunludur).
2. **İşlev ve Kalıp Katılığı:** Bütün işlev parametreleri tür bildirimine sahip olmalıdır. Değer döndüren işlevler dönüş türünü (`tam32 döndürür:`) belirtmek zorundadır. Kalıp alanları türlü tanımlanmalıdır (`x: tam32 = 0`).
3. **`herhangi` ve `sayı` Yoktur:** Dinamik türler tamamen yasaktır; `sayı()` yerleşik dönüşümü de yoktur (`tam64(x)` veya `gerçek64(x)` önerilir).
4. **`kullan` Kısıtı (K12 / K15):** Takma adsız `kullan` deyimi yasaktır (`kullan "mat"` yerine `kullan "mat" olarak m`). İçe aktarılan her modül `# kip: sistem` bildirimi taşımalıdır; eğitim kipi modülleri sistem kipinden içe aktarılamaz. Ayrıntılar için bkz. §10.19.
5. **`dene / yakala` Yoktur:** `"Sistem kipinde dene/yakala yok; hata durumlarını koşullarla denetle."`
6. **Sözlükte Nokta Erişimi Yasaktır:** `s.x` hatadır; `s["x"]` kullanılmalıdır.
7. **`boş` Değeri:** Yalnızca `belki T` bağlamında geçerlidir.
8. **Eşzamanlılık:** `arı`, `kuyruk` ve eşzamanlılık yapıları sistem kipinde henüz yer almamaktadır.
9. **K6 Metin Katılığı:** Metinler üzerinde doğrudan uzunluk (`uzunluk(m)`), indeksleme (`m[i]`), dilimleme (`m[a:b]`) ve yineleme (`her k m içinde`) yasaktır. Çünkü UTF-8 metinlerde bayt ve karakter uzunlukları farklıdır:
   - Uzunluk için: `m.bayt_sayısı()` veya `m.karakter_sayısı()`.
   - Yineleme için: `m.baytlar()` veya `m.karakterler()`.
10. **Aşama B1'de Desteklenmeyen Diğer Yapılar:** Kısa işlev (`=>`), liste üretici (küme kurucu), boru hattı (`->`), işlevi değer olarak geçirme ve tablo dışı dinamik yerleşikler açık bir `"henüz desteklenmiyor"` hatası üretir.

### 10.8 Desteklenen Yapılar
Sistem kipi Aşama B1'de aşağıdaki temel dil yapılarını tam destekler:
- Değişken ve sabit tanımları, atama ve bileşik atamalar
- Aritmetik, karşılaştırma ve mantıksal işleçler
- `eğer` / `değilse` / `yoksa eğer` koşul dalları
- `iken`, `olana kadar`, `kez tekrarla` döngüleri
- `a .. b arası her i için` aralık döngüleri (sınır türlerinin ortak tamsayı türünde)
- `dizi` ve `kesit` üzerinde `her x d içinde için` yineleme döngüleri
- `seç`, `durum`, `değilse`, `kır`, `devam` kontrol akışı
- Kullanıcı işlevleri (özyineleme ve ileri başvuru dahil)
- Kalıplar: türlü alanlar, kurucu çağrısı, alan okuma/yazma, türlü metotlar ve `bu` anahtar kelimesi (kurucu yalnız `kur` adlı metottur; `başlat` sistem kipinde sıradan bir metottur)
- Dizi değişmezleri, `T dizisi`, sabit boyutlu `N T` ve `kesit T` indeksleme/atama işlemleri
- UFCS (Evrensel İşlev Çağrı Sözdizimi) ile nesne/dizi/metin metot çağrıları.

### 10.9 Sistem Kipi Yerleşik Tablosu
Aşama B1 statik denetleyicisi ve çalışma zamanı çekirdeğinde kayıtlı sistem yerleşikleri:

| Yerleşik Adı | İmza / Açıklama |
| :--- | :--- |
| `yazdır(...)` | Konsola metin veya değer yazdırma |
| `girdi(mesaj?)` | Konsoldan metin girdisi alma |
| `uzunluk(koleksiyon)` | Yalnızca dizi, kesit veya sözlük uzunluğu (metin için K6 yasaktır) |
| `kopya(x)` | Değiştirilebilir bileşik değerlerin derin kopyasını, skalerlerin kendisini üretir (`x.kopya()`) |
| `ekle(dizi, öğe)` | Diziye yerinde eleman ekleme |
| `ekli(dizi, öğe)` | Diziye eleman ekleyerek yeni bir kopya dizi döndürür |
| `çıkar(dizi, indeks?)` | Diziden eleman silme |
| `al(sözlük, anahtar)` | Sözlükte anahtar varsa dolu `belki D`, yoksa `boş` döndürür (`s.al(k) boşsa ...`) |
| `sil(sözlük, anahtar)` | Sözlükten anahtarı yerinde siler; varsa `doğru`, yoksa `yanlış` (`mantık`) |
| `temizlen(koleksiyon)` | Dizi veya sözlüğün bütün öğelerini yerinde temizler |
| `anahtarlar(sözlük)` | Sözlüğün anahtarlarını ekleme sırasıyla `A dizisi` olarak döndürür |
| `değerler(sözlük)` | Sözlüğün değerlerini ekleme sırasıyla `D dizisi` olarak döndürür (`degerler`) |
| `bayt_sayısı(metin)` | Metnin UTF-8 bayt uzunluğu (`m.bayt_sayısı()`) |
| `karakter_sayısı(metin)` | Metnin Unicode karakter sayısı (`m.karakter_sayısı()`) |
| `baytlar(metin)` | Metnin UTF-8 bayt dizisi (`kesit doğal8`) |
| `karakterler(metin)` | Metnin karakter dizisi (`karakter dizisi`) |
| `yakın_mı(a, b, tolerans?)`| İki gerçek sayının birbirine yakınlığını denetleme |
| `kes_böl(a, b)` | Tamsayı kesmeli bölme (`tam64` / `tam32` vb.) |
| `kes_kalan(a, b)` | Tamsayı kesmeli kalan/mod |
| `bit_ve(a, b)` | İki tümleyen bit düzeyinde VE (`&`) işlemi (R6 ortak tamsayı türünde) |
| `bit_veya(a, b)` | İki tümleyen bit düzeyinde VEYA (`|`) işlemi (R6 ortak tamsayı türünde) |
| `bit_özel_veya(a, b)` | İki tümleyen bit düzeyinde ÖZEL VEYA (C/Python'daki `^`) işlemi (R6 ortak tamsayı türünde) |
| `bit_değil(a)` | Bit düzeyinde DEĞİL işlemi (`tamN`: `-a - 1`, `doğalN`: `(2^N - 1) - a`) |
| `sola_kaydır(a, n)` | Bit örüntüsünü $n$ bit sola kaydırır; taşan bitler atılır; $n < 0$ veya $n \ge w$ tuzaktır |
| `sağa_kaydır(a, n)` | Bit örüntüsünü $n$ bit sağa kaydırır (`tamN` aritmetik, `doğalN` mantıksal); $n < 0$ veya $n \ge w$ tuzaktır |
| `en_küçük(a, b)` / `en_büyük(a, b)` | İki sayının küçüğü / büyüğü |
| `mutlak(x)` | Tamsayı veya gerçek mutlak değer |
| `sarmal_topla(a, b)` | Aşma durumunda ikiye tümleyen sarmallı tamsayı toplama |
| `sarmal_çıkar(a, b)` | Aşma durumunda sarmallı çıkarma |
| `sarmal_çarp(a, b)` | Aşma durumunda sarmallı çarpma |
| `doygun_topla(a, b)` | Aşma durumunda türün uç sınırında doyan toplama |
| `doygun_çıkar(a, b)` | Aşma durumunda türün uç sınırında doyan çıkarma |
| `doygun_çarp(a, b)` | Aşma durumunda türün uç sınırında doyan çarpma |
| `hatalı_mı(s)` | `Sonuç[T, H]` değerinin hata taşıyıp taşımadığını döndürür (`mantık`; UFCS: `s.hatalı_mı()`) |
| `hata_al(s)` | Hatalı `Sonuç[T, H]` içindeki hata değerini (`H`) döndürür; başarılıysa tuzak (`s.hata_al()`) |
| `değer_al(x)` | `belki T` veya `Sonuç[T, H]` içindeki değeri (`T`) döndürür; boş/hatalıysa tuzak (`x.değer_al()`) |
| `bayt_boyutu(T \| x)` | Verilen türün veya ifadenin bellek düzenindeki bayt boyutunu (`tam64`) döndürür (UFCS: `x.bayt_boyutu()`) |
| `Bölge()` | O(1) yüksek-su işaretlemeli bölge bellek ayırıcısı açar (`b.sıfırla()`, `b.kullanılan()`, `b.aktif_mi()`) |
| Tür Dönüşümleri | `tam8(x)`, `tam16(x)`, `tam32(x)`, `tam64(x)`, `doğal8(x)`, `doğal16(x)`, `doğal32(x)`, `doğal64(x)`, `gerçek32(x)`, `gerçek64(x)`, `boyut(x)`, `karakter(x)`, `metin(x)`, `mantık(x)` |

### 10.10 Çalışma Zamanı Semantiği (Aşama B2)
Aşama B2 ile birlikte sistem kipi programları denetimden hatasız geçtikten sonra başvuru yorumlayıcısında (`SistemYorumlayici`) deterministik ve katı semantikle çalıştırılır. Çalışma zamanı anlamı `calisma.py` modülündeki saf işlevler üzerinden yönetilir:

1. **Değer Temsili:**
   - Sabit genişlikli tamsayılar (`tamN`, `doğalN`, `boyut`): Python `int` ile temsil edilir; değer daima türün tanımlı kapalı aralığındadır (`SABIT_GENISLIK_ARALIKLARI`).
   - `gerçek64`: Python `float` (IEEE 754 64-bit çift duyarlık).
   - `gerçek32`: 32-bit tek duyarlıklı kayan nokta; her işlem veya dönüşüm sonucunda `struct.pack/unpack("f")` ile float32 formatına yuvarlanır. Temel işlemlerde C dili `float` türü ile bit bit aynıdır.
   - Sistem kipinde `Decimal` kesinlikle oluşturulmaz; ondalıklı sayılar doğrudan `float`'tır.
   - `mantık`: `bool`, `metin`: `str`, `karakter`: tek karakterlik `str`.
   - `T dizisi`, `N T`, `kesit T`: `list`, `sözlük[K, V]`: `dict`, `belki T`: `None` veya değer.

2. **Tamsayı Aritmetiği ve Taşma Tuzakları:**
   - İkili aritmetik (`+`, `-`, `*`, `//`, `%`, `**`) ve tekli `-` işlemleri matematiksel olarak hesaplanır ve sonuç düğümün statik tür aralığıyla denetlenir. Aralık aşımında anında `TasmaHatasi` fırlatılır (tuzak).
   - Bölme (`//`) ve kalan (`%`) tabana yuvarlanan (Knuth / Python Floored Division) semantiğe sahiptir: `(-7) // 2 = -4`, `(-7) % 2 = 1`, `-1 % 8 = 7`.
   - İkiye tümleyen sınır taşması: En küçük negatif tamsayının `-1`'e taban bölmesi (`tamN_min // -1`) taşmadır (tuzak). `tamN_min % -1 = 0` döner.
   - Sıfıra bölme (`//`, `%`, `/`, `kes_böl`, `kes_kalan`) çalışma zamanı tuzağıdır.
   - Üs alma (`**`): Negatif üs tamsayı tabanda tuzaktır. Sonuç tabanın türündedir; dev üslerde Python belleği veya CPU harcanmadan erken bit genişliği kontrolüyle tuzak fırlatılır.

3. **Gerçek Sayı Aritmetiği:**
   - Kayan nokta bölmesi (`/`): İki tamsayı işlenen önce `float()`'a genişletilir ve ardından bölünür (`float(a) / float(b)`). C arka ucu ile tam uyum sağlanır.
   - Gerçek sayılarda `//` ve `%`: Python float bölme/kalan algoritması uygulanır (C arka ucu bu algoritmayı taşıyacaktır).
   - Gerçek işlemlerde taşma IEEE 754 kurallarına göre `sonsuz` veya `-sonsuz` üretir; sıfıra bölme ve negatif sayının `karekök`'ü tuzaktır.

4. **Dönüşümler (Örtük ve Açık):**
   - **Örtük Dönüşüm:** Denetleyicinin `ortuk_donusum` notu koyduğu ifadeler (`tam` $\rightarrow$ `gerçek`, `gerçek32` yuvarlama vb.) çalışma zamanında otomatik dönüştürülür.
   - **Açık Tamsayı ve Gerçek Sayı Dönüşümleri:**
     - Tamsayıdan tamsayıya: Aralık denetimi yapılır (taşmada tuzak).
     - Gerçek sayıdan tamsayıya: Sıfıra doğru kesme (`trunc`) ve aralık denetimi (NaN ve sonsuz tuzaktır).
     - **Metinden Sayıya Dönüşüm (Katı Dilbilgisi):** Python çalışma zamanının örtük esneklikleri (alt çizgi `4_2`, bilimsel gösterim `1e5`, `inf`/`nan`, metin kesme `3.7` $\rightarrow$ `3` ve tek karakterlik metni otomatik kod noktasına çevirme `tam32("A") = 65`) sistem kipinde tamamen kaldırılmıştır.
       - Tamsayı dönüşümleri (`tamN(m)`, `doğalN(m)`, `boyut(m)`): Tam olarak `^[ \t]*[+-]?[0-9]+[ \t]*$` dilbilgisine uymalıdır.
       - Gerçek sayı dönüşümleri (`gerçek32(m)`, `gerçek64(m)`): Tam olarak `^[ \t]*[+-]?([0-9]+([.,][0-9]*)?|[.,][0-9]+)[ \t]*$` dilbilgisine uymalıdır (ondalık ayırıcı nokta `.` veya virgül `,` olabilir).
       - Dilbilgisine uymayan metin anında çalışma zamanı tuzağıdır: `"'abc', 'tam32' türüne dönüştürülemez."` (İpucu: `"Sayısal bir metin gir veya formatı denetle."`).
       - Ayrıştırılan sayı türün kapalı aralığı dışındaysa sayı dönüşümündeki gibi taşma tuzağı (`TasmaHatasi`) tetiklenir.
       - Kod noktası elde etmek isteyen açıkça `doğal32(karakter("A"))` yazmalıdır.
       - Bu kurallar yalnızca sistem kipini etkiler; eğitim kipindeki dinamik `sayı()` davranışı değişmez.
   - **Karakter Dönüşümü:** `karakter(n)` tamsayı kod noktasının geçerli bir Unicode skaler değeri ($0 \le n \le 0x10FFFF$, vekil aralığı $0xD800-0xDFFF$ hariç) olduğunu doğrular. `karakter("A")` tek karakter doğrulaması yapar.

5. **Sarmal ve Doygun İşlemler:**
   - `sarmal_topla`, `sarmal_çıkar`, `sarmal_çarp`: İkinin tümleyeni modüler taşma semantiği uygular.
   - `doygun_topla`, `doygun_çıkar`: Aşma durumunda türün minimum veya maksimum sınır değerine sabitlenir.
   - İşlem genişliği doğrudan çağrı düğümünün `statik_tur` etiketinden alınır.

6. **Yazdırma Biçimlendirmesi (`deger_metinlestir_sistem`):**
   - `gerçek64`: En kısa geri dönüşlü ondalık gösterim (Python `repr`). Tam değerli sayılar `.0` olmadan yazılır (`2.0` $\rightarrow$ `"2"`, `-0.0` $\rightarrow$ `"-0"`, `1e+16`).
   - `gerçek32`: 32-bit kayan nokta geri dönüşlü en kısa ondalık (`0.1` $\rightarrow$ `"0.1"`).
   - IEEE özel değerleri: `sonsuz`, `-sonsuz`, `belirsiz` (NaN).
   - `tür(x)` yerleşiği sistem kipinde ifadenin derleme anındaki statik tür adını döndürür (`"tam32"`).

7. **Tuzak Mesajı ve Denetim:**
   - Tuzaklar `TasmaHatasi` sınıfı ile üretilir; işlem, taşan değer, hedef tür aralığı ve çözüm önerisi ("Daha geniş bir tür kullan...") net şekilde raporlanır.
   - Sistem kipinde `dene / yakala` yer almaz; tuzak programı doğrudan 1 çıkış kodu ile durdurur.

8. **Bit İşlemleri ve C Eşlemesi:**
   - Adlı yerleşiklerle yapılır: `bit_ve`, `bit_veya`, `bit_özel_veya`, `bit_değil`, `sola_kaydır`, `sağa_kaydır` (ASCII ikizleri ve UFCS: `a.sola_kaydır(3)` geçerlidir). `^` üs işleci olarak kalır.
   - **İşlenen Türleri:** Yalnızca tamsayı türleri (`tamN`, `doğalN`, `boyut`) kabul edilir; gerçek, metin ve mantık türleri hatadır.
   - **İkili İşlemler:** R6 ortak tamsayı türünü kullanır; ortak türü olmayan işlenenler (`tam32` + `doğal32`) derleme hatasıdır.
   - **Kaydırma Taşması:** `sola_kaydır` işleminde taşan bitler atılır (tuzak tetiklenmez, Rust semantiği); sonuç `tamN` iki tümleyen sınırlarına göre yorumlanır.
   - **Kaydırma Sınırı Tuzağı:** $n < 0$ veya $n \ge w$ (tür genişliği) çalışma anında tuzaktır (`TasmaHatasi`); $n$ değişmez sabitse derleme anında hatadır.
   - **Eğitim Kipi:** Eğitim kipinde de sınırsız Python tamsayılarıyla (`bit_değil(a) = -a - 1`) çalışırlar; kesirli değerlerde ve $0 \le n \le 1024$ aralığı dışındaki kaydırmalarda açık hata verirler.
   - **C Arka Ucu Eşleme Notu:**
     - `&`, `|`, `^`, `~` ve kaydırmalarda dar türler (8/16 bit) C'nin tamsayı yükseltmesi (integer promotion) yüzünden hedef tür genişliğine uygun maske ya da açık tür kalıplaması (`(uint8_t)`) gerektirir.
     - İşaretli sola kaydırma C dilinde tanımsız davranıştan (UB) kaçınmak için işaretsiz türde yapılıp geri kalıplanır (`(intN_t)((uintN_t)a << n)`).
     - Kaydırma miktarı ($n < 0$ veya $n \ge w$) çalışma zamanında denetlenir (C'de tanımsız davranıştır).
9. **İleri Başvuru ve İki Kip Arasındaki Fark:**
   - **Sistem Kipi:** En üst düzeydeki bütün işlev ve kalıp tanımları dosya boyunca görünür (C, Go ve Rust semantiği). Başvuru yorumlayıcısı (`SistemYorumlayici`) ve C arka ucu, herhangi bir en üst düzey deyim çalıştırılmadan önce dosyadaki bütün işlev ve kalıp tanımlarını ortama yükler. Değişkenler öne alınmaz; ilk değerleri kaynak kod sırasıyla atanır. Sistem kipinde aynı adla iki en üst düzey işlev ya da kalıp tanımlamak derleme hatasıdır (`"'kare' adında iki tanım var; sistem kipinde her işlev ve kalıp adı bir kez tanımlanır."`). Bir değişken ile bir işlevin aynı adı taşıması da derleme hatasıdır.
   - **Eğitim Kipi:** Eğitim kipinde ve çeviricide (`--hızlı`) tanımlar yukarıdan aşağıya, çalıştırıldıkları satırdan sonra görünür (Python gibi). Eğitim kipi denetleyicisi, en üst düzeyde bir deyimin aynı dosyada daha sonra tanımlanan bir kullanıcı işlevini ya da kalıbını çağırmasını veya değer olarak kullanmasını erken çalışma zamanı hatası olarak raporlar (`"'kare' işlevini tanımından önce çağırıyorsun."` İpucu: `"İşlev tanımını çağrının üstüne taşı."`; değer olarak: `"'kare' işlevini tanımından önce kullanıyorsun."`). İşlev gövdeleri içindeki çağrılar ve yerleşik ad gölgelemeleri bu kapsamda değildir (çalışma zamanında geçerlidir).

### 10.11 Takma Ad Yasağı (Aşama B2)

#### Gerekçe ve Amaç
Başvuru yorumlayıcısı (Python), bileşik türlerde başvuru (referans) anlamı kullanır; örneğin `b = a` atamasından sonra iki ad aynı bellek bloğunu gösterir ve `b[0] = 99` işlemi `a[0]` değerini de değiştirir. C dili ise değer anlamı (değer kopyalama) kullanır.

Sistem kipinde temel hedef, **başvuru anlamı ile değer anlamının kabul edilen tüm programlarda birebir aynı sonucu vermesidir**. Bu kural sayesinde:
- İki farklı ad aynı değiştirilebilir bileşik değeri (DBT) gösteremez.
- C arka ucu (sonraki aşama) dizileri ve kalıpları ister değer ister işaretçi olarak temsil etsin, programın semantiği kesinlikle değişmez ve ek kopya ek yükü oluşmaz.

#### Tanımlar
1. **Değiştirilebilir Bileşik Tür (DBT):** Sabit boyutlu dizi (`N T`), dinamik dizi (`T dizisi`), sözlük (`sözlük[K, V]`), kalıp türleri ve bunları sarmalayan `belki T` türleridir.
2. **Değişmez ve Skaler Türler:** `metin`, `karakter`, sayılar (`tamN`, `doğalN`, `gerçekN`, `boyut`), `mantık` ve `boş` değişmez veya skalerdir; takma ad yasağından etkilenmezler.
3. **Salt Okunur Kesitler:** `kesit T` salt okunur bir görünümdür; bugün yalnızca metinden üretildiği için kuraldan etkilenmez (ileride eklenecek dizi kesitleri de salt okunur görünüm semantiğini koruyacaktır).
4. **Taze Değer:** Yeni üretilen ve başka hiçbir ad tarafından paylaşılmayan değerdir:
   - **DBT Değişmezi:** Liste (`[...]`) veya sözlük (`{...}`) değişmezi; ancak içindeki DBT türündeki her öğe/değer de özyinelemeli olarak taze ise tazedir. Skaler öğeler bu şarttan muaftır.
   - **Kurucu Çağrısı:** Kalıp kurucu çağrısı (`Nokta(...)`, `Kutu(...)`); ancak kurucunun DBT türündeki her alanına verilen argüman (konumsal ya da adlı) taze olmalıdır (T1).
   - **DBT Döndüren İşlev Çağrısı:** Bir işlev çağrısının sonucu (`f(...)`).
   - **Derin Kopya Yerleşiği:** `kopya(x)` veya `x.kopya()`.
   - **Koleksiyon Üreten Saf Yerleşikler:** `ekli(d, x)` veya `d.ekli(x)`; ancak eklenen `x` değeri DBT ise taze olmalıdır.
   - **Koşul İfadesi ve Boşsa:** `koşul ise d1 yoksa d2` ve `sol boşsa sag` ifadeleri ancak değerlendirilebilecek bütün dalları taze ise tazedir.
   - **Dilimleme (`d[bas:bit]`):** Öğe türü DBT olan bir dizinin dilimi taze DEĞİLDİR (çünkü dilim yeni bir dış dizi/görünüm üretse de iç öğeleri paylaşır; taze kopya için `.kopya()` gerekir). Öğe türü skaler olan dilimler tazedir.
   - **Skaler ve Değişmez Değerler:** Sayı, metin, mantık ve `boş` değişmezleri her zaman tazedir.
   *Çıplak değişken, alan veya indeks erişimi taze değildir.*

#### Kurallar (T1–T7)

- **T1 Bağlama Kuralı:** DBT türünden bir değer şu yerlere yalnızca **TAZE** değer olarak verilebilir:
  - Değişken ve sabit ilk değeri, değişken ataması
  - Alan ataması (`p.konum = ...`), dizi/sözlük öğesi ataması (`d[i] = ...`)
  - Kalıp kurucusunun DBT alanına argüman aktarımı (`Kutu(d: a)` veya `Kutu(a)`)
  - Koleksiyona eleman koyan yerleşikler (`ekle(d, x)`, `ekli(d, x)`)
  *Çıplak bir değişken veya alan bağlanamaz.*  
  **Derleme Hatası (Değişken):** `"'a' dizisini başka bir ada bağlayamazsın; iki ad aynı diziyi gösterirdi."`  
  **Derleme Hatası (Alan/Kurucu):** `"'a' dizisini 'd' alanına bağlayamazsın; iki ad aynı diziyi gösterirdi."`  
  **İpucu:** `"Kopya için: a.kopya()"`

- **T2 Parametre Salt Okunurluğu:** Fonksiyon parametreleri çağıranın bağlamını korumak için salt okunurdur. DBT parametresi üzerinde şunlar derleme hatasıdır:
  - Öğe ataması, alan ataması, bileşik atama (`p.x = 1`, `d[0] = 5`, `d[0] += 1`)
  - Koleksiyonu yerinde değiştiren yerleşikler (`ekle`, `çıkar`, `sıralan`, `terslen`, `temizlen`, `süzül` vb.)
  - `bu`'yu değiştiren bir metodun çağrılması  
  *Salt okunurluk alt öğelere de geçer (`p.konum.x = 1` de hatadır).*  
  **Derleme Hatası:** `"'p' parametresi salt okunur."`  
  **İpucu:** `"Değiştirilmiş bir değer döndür ya da yerel bir kopya kullan: değişken q = p.kopya()"`

- **T3 Dönüş Kuralı:** `döndür x` ifadesinde `x` bir DBT ise `x` ya taze bir değer olmalı ya da işlevin kendi yerel değişkeni olmalıdır.  
  *Parametreler, küresel değişkenler, `bu.alan` ve bunların alt öğeleri doğrudan döndürülemez; `.kopya()` gerekir.*  
  **Derleme Hatası:** `"Parametre, küresel değişken veya nesne alanı doğrudan döndürülemez; iki ad aynı bileşik değeri gösterirdi."`  
  **İpucu:** `"Kopya için: ...kopya()"`

- **T4 Metot Alıcısı Kuralı:** Metotlar `bu`'yu ve `bu`'nun alanlarını değiştirebilir (`bu.x += 1`, `bu.dizi.ekle(...)`).
  - Bir metodun `bu`'yu değiştiren ("mutating") olup olmadığı derleme anında sabit nokta yayılımı (fixed-point iteration) ile statik olarak çıkarılır; değiştiren başka bir metodu çağıran metot da değiştiren metottur.
  - Değiştiren metot yerel bir değişken, küresel bir değişken ya da bir dizi öğesi (`d[0].artır()`) üzerinde çağrılabilir. Parametreler ve döngü değişkenleri üzerinde çağrılamaz (T2 ve T5 gereği).

- **T5 Döngü Değişkeni Kuralı:** `her x içinde d` yinelemesinde öğeler DBT türünde ise döngü değişkeni `x` salt okunurdur (T2 kuralı gibi). Değişiklik için yerel kopya alınmalıdır.  
  **Derleme Hatası:** `"'x' döngü değişkeni salt okunur."`  
  **İpucu:** `"Değiştirilmiş bir değer oluştur ya da yerel bir kopya kullan: değişken q = x.kopya()"`

- **T6 Küresel Değişken Değişikliği:** Küresel DBT'ler işlevlerin içinden doğrudan okunabilir ve değiştirilebilir. Bu işlem yeni bir ad bağlaması oluşturmadığından takma ad üretmez.

- **T7 Derin Kopya (`kopya()`):**
  - Her türde bağımsız derin kopya üretir; skalerlerde değerin kendisidir.
  - Hem sistem kipinde hem de eğitim kipinde çalışır; UFCS destekler (`a.kopya()`).
  - `SISTEM_YERLESIKLERI` ve varsayılan ortama eklenmiştir. Dönüş türü argümanın statik türüdür ve sonucu taze değer kabul edilir.

- **D1 Kesit ve Dilim Semantiği (Aşama B2 / C11):**
  Kesit (`kesit T`) bir görünüm (view/pointer) değil, salt okunur bir KOPYADIR. `d[a:b]` dilim ifadesi ve `T dizisi` / `N T` türlerinin `kesit T` türüne örtük dönüşümü yeni bir bellek alanı ayırarak elemanları kopyalar. Dolayısıyla dilimleme ve kesite dönüştürme takma ad üretmez; yerel bir diziden kesit döndürmek bellek açısından güvenlidir.

- **D2 Gölgeleme ve Yeniden Tanımlama Yasağı (Sistem Kipi):**
  Bir iç blokta (eğer, döngü, dene vb.), dış kapsamda görünen bir adla yeni değişken tanımlamak derleme hatasıdır (C# kuralı). Aynı kapsamda aynı adla yeniden tanımlama yapmak da hatadır.  
  **Derleme Hatası:** `"'x' adı dış kapsamda zaten tanımlı; sistem kipinde iç blokta aynı adla yeni değişken tanımlanamaz."`  
  **Derleme Hatası (Aynı Kapsam):** `"'x' adı bu kapsamda zaten tanımlı; aynı adla yeniden tanımlanamaz."`

- **D3 Küresel Çakışma Kuralı (Sistem Kipi, Takma Ad Yasağı Eki):**
  Bir küresel DBT değişkeni $G$, ilgili işlevin veya metodun geçişli yazma kümesi $G$'yi içeriyorsa şu konumlarda kullanılamaz:
  1. Bir işleve veya metoda argüman olarak ($f(G)$ veya $nesne.m(G)$)
  2. Bir metodun alıcısı olarak ($G.metot()$)
  3. `her x içinde G` döngüsünde (döngü gövdesi doğrudan veya çağrılar üzerinden $G$'ye yazıyorsa)  
  **Derleme Hatası:** `"'g' hem argüman olarak veriliyor hem de çağrılan işlev içinde değiştiriliyor."`  
  **Derleme Hatası (Döngü):** `"'g' hem döngü kaynağı hem de döngü içinde değiştiriliyor."`

#### Eğitim Kipi Farkı
Eğitim kipi dinamik ve öğrenme odaklıdır; takma ad oluşturulması (`b = a`) serbesttir ve Python ile aynı başvuru paylaşımını sürdürür. Bu kurallar yalnızca sistem kipinde (`# kip: sistem`) zorunludur.

#### K13 Tasarımı ile İlişki
K13 uygulanmıştır (PGÖ 0004, Kural M1–M5). `değişir` niteleyicisi taşımayan parametreler salt okunurdur (M1). Parametre türünün önüne `değişir` yazılırsa işlev o argümanı yerinde değiştirebilir; değişiklik çağıranın değişkenine geri yazılır (M2). Hal ekli argümanlar serbest sırayla verilebilir ve kök parametre adıyla eşleşir (`kaynaktan:` ↔ `kaynak`) (M3). `değişir` parametreye yalnız değiştirilebilir bir sol-değer verilebilir ve aynı çağrıdaki başka hiçbir argümanla aynı kök değişkeni paylaşamaz (ayrık hedef garantisi, M4).

### 10.12 Hata Kanalı (`Sonuç[T, H]`, `hata döndür`, `olmazsa` — K10)
Sistem kipinde beklenen hata durumları `dene / yakala` yerine açık ve statik denetimli **`Sonuç[T, H]`** türüyle taşınır (`Sonuc[T, H]` ASCII ikizi geçerlidir; kanonik biçim `Sonuç[T, H]`).

- **Bağlamsal Sözdizimi:** `Sonuç`, `hata` ve `olmazsa` sert anahtar kelime değildir; `değişken hata = 5`, `değişken sonuç = 10` gibi kullanımlar korunur.
- **Dönüş ve Örtük Başarı Sarması:** Dönüş türü `Sonuç[T, H]` olan bir işlevde:
  - `döndür v` ifadesinde `v` doğrudan `Sonuç[T, H]` ise olduğu gibi döndürülür; `T` türüne örtük dönüşebiliyorsa otomatik olarak başarılı `Tamam(v)` sarmasına alınır.
  - `hata döndür e` yalnızca dönüş türü `Sonuç[T, H]` olan bir işlev içinde geçerlidir (`e` ifadesi `H` türüne örtük dönüşmelidir). Tek satır koruyucularda (`b == 0 ise hata döndür "Sıfıra bölünemez"`) kullanılabilir.
- **Üç Kipli Kısa Devreli `olmazsa` İşleci:** Sol taraf mutlaka `Sonuç[T, H]` türünde olmalıdır (`belki T` için `boşsa` kullanılmalıdır; `olmazsa` derleme hatası verir). Sol taraf başarılıysa sağ taraf **asla değerlendirilmez**:
  1. **Varsayılan Değer (`s olmazsa yedek`):** Hata durumunda `yedek` (`T`) döner; sonuç türü `T`.
  2. **Hata İletimi (`s olmazsa döndür`):** Hata durumunda mevcut `Sonuç[_, H2]` işlevinden doğrudan `hata döndür <H>` ile yukarı iletir (`H` $\rightarrow$ `H2` örtük dönüşebilmelidir); sonuç türü `T`.
  3. **Hata Yakalama (`s olmazsa e => ifade` veya `s olmazsa e => hata döndür ifade`):** Hata değerini yerel `e: H` adına bağlar; sağda `T` türünde yedek ifade ya da zenginleştirilmiş yeni bir `hata döndür` bulunabilir; sonuç türü `T`.
- **Göz Ardı Edilen `Sonuç` Engeli:** Sistem kipinde dönüş türü `Sonuç[T, H]` olan bir ifade deyim konumunda (ne bir değişkene atanmış ne de `olmazsa` ile açılmış) bırakılamaz; derleme hatası üretilir.
- **Yardımcılar ve Yazdırma:** `hatalı_mı(s)` (`mantık`), `hata_al(s)` (`H`; başarılıda tuzak), `değer_al(s)` (`T`; hatalıda tuzak) hem çağrı hem UFCS ile çalışır. `yazdır(s)` ve `metin(s)` başarılı değeri `Tamam(...)`, hatalı değeri `Hata(...)` biçiminde gösterir.
- **Donanım Hata Kanalı (PGÖ 0004):** Doğrudan x86-64 Assembly arka ucunda `Sonuç[T, H]` dönen işlevler başarılı dönüş epilogunda `clc` (`CF=0`), hata dönüş epilogunda `stc` (`CF=1`) üretir.

### 10.13 Sözleşmeler (`olmalı` — K11)
Programcı hatalarını (ön koşul, son koşul, değişmez) doğrulamak için bağlamsal **`olmalı`** (`olmali`) deyimi kullanılır:

```petek
payda != 0 olmalı
payda != 0 olmalı "Bölen sıfır olamaz"
x > 0 ise y > 0 olmalı
```

- **Statik Kurallar (Sistem Kipi):** Koşul kesinlikle `mantık` türünde olmalıdır; isteğe bağlı özel mesaj verilmişse `metin` türünde olmalıdır.
- **Çalışma Zamanı:** Koşul yanlışsa sistem kipinde **`Sözleşme Hatası`** (`SozlesmeHatasi`) tuzağı tetiklenir (özel mesaj yoksa `"Sözleşme sağlanmadı."`, ipucu: `'Sözleşme ("olmalı") ihlali programcı hatasını gösterir.'`). Eğitim kipinde `DogrulamaHatasi` fırlatılır. Koşul doğruysa özel mesaj ifadesi değerlendirilmez.
- **`--sözleşmesiz` / `--sozlesmesiz` Derleme Bayrağı:** Varsayılan olarak tüm derlemelerde sözleşme denetimleri üretilir. `petek derle --sözleşmesiz` (hem `--hedef=asm` hem `--hedef=c` için) verildiğinde sözleşme denetimleri koddan çıkarılır; derleyici hiçbir zaman tanımsız davranış (UB / `__builtin_unreachable`) varsayımı yapmaz.
- **Eğitim Kipi:** `koşul olmalı [ileti]` yorumlayıcıda, `--hızlı`da, derlenmiş programda ve tarayıcı motorunda aynı çalışır; ihlal `dene` ve `olmazsa` ile yakalanabilir. Hata iletisi yerine sayı, mantık değeri ya da `boş` yazmak (`x olmalı 5`) sözdizimi hatasıdır. `--sözleşmesiz` tür yazılmamış programlarda da geçerlidir: koşul da ileti de hesaplanmaz.

### 10.14 Donanım Uzaklığı (`uzaklık:`)
Normal indeks erişimi (`d[0]`) de 0 tabanlıdır ve negatif indeksi sondan sayar (`d[-1]` son öğe). İkili dosya biçimleri, ağ paketleri ve donanım arabellekleri için bunun yanında **yalnız** `0 ≤ uzaklık < N` aralığını kabul eden açık uzaklık (ofset) erişimi sunulur; negatif uzaklık sondan saymaz, tuzaktır (2026-12-01'den önce normal erişim 1 tabanlı olduğu için bu ayrım daha belirgindi; biçim geriye dönük uyumluluk ve açıklık için korunur):

```petek
değişken d: 4 bayt = [10, 20, 30, 40]
değişken ilk: bayt = d[uzaklık: 0]      # 10
d[uzaklık: 3] = 99
d[uzaklık: 1] += 5
```

- **Bağlamsal Sözdizimi:** `uzaklık` (`uzaklik`) sert anahtar kelime değildir; `değişken uzaklık = 1` gibi kullanımlar korunur. Yalnızca **sistem kipinde** ve köşeli parantez içinde `[uzaklık: ifade]` / `[uzaklik: ifade]` konumunda 0-tabanlı ofset anlamı kazanır; eğitim kipinde `l[uzaklık:3]` sıradan bir Python dilimidir (2026-12-01).
- **Kapsam ve Türler:** Sabit boyutlu diziler (`N T`), dinamik diziler (`T dizisi`) ve kesitler (`kesit T`, yalnızca okuma) üzerinde okuma, yazma ve bileşik atama (`+=`, `-=`, vb.) desteklenir. Sözlüklerde (`sözlük[K, V]`) kullanımı derleme hatasıdır.
- **Sınır Denetimi ve Tuzak:** Geçerli aralık $0 \le \text{off} < N$'dir. Negatif değerler (`-1`) sondan sayma YAPMAZ; doğrudan tuzaktır. Sınır aşımında tüm üç motorda (SistemYorumlayici, C11, x86-64 ASM) birebir **`İndeks Hatası`** (`IndeksHatasi`) üretilir:
  - İleti: `"Dizi uzaklığı sınır dışında: uzaklık <off>, dizi uzunluğu <N>."`
  - İpucu: `"Uzaklık 0 ile uzunluk - 1 arasında olmalıdır."`
- **x86-64 Donanım Eşlemesi:** Doğrudan Assembly arka ucunda tek dallanmalı işaretsiz karşılaştırma (`cmp rcx, rdx` + `jae _p_tuzak_uzaklik`) üretilir. Normal indeks erişimi ise önce negatif indeksi `cmovs` ile uzunluk ekleyerek indirger, sonra aynı tek `cmp` + `jae` denetimini yapar (`dec` adımı yoktur).

### 10.15 Sıkışık Bellek Düzeni (`sıkışık kalıp`) ve `bayt_boyutu(...)`
İkili başlıklar ve donanım yapıları için alanlar arasına hizalama dolgusu (padding) koymayan bağlamsal **`sıkışık kalıp`** (`sikisik kalip`) bildirimi ve derleme zamanı **`bayt_boyutu(...)`** yerleşiği tanımlanmıştır:

```petek
sıkışık kalıp DosyaBaşlığı:
    sihir: 4 bayt = [80, 84, 75, 0]
    surum: doğal16 = 1
    bayraklar: doğal16 = 0
    boyut: doğal32 = 0
```

- **Bağlamsal Sözdizimi:** `sıkışık` (`sikisik`) sert anahtar kelime değildir (`değişken sıkışık = doğru` geçerlidir); yalnızca aynı satırda `kalıp` / `hücre` önünde yer aldığında sıkışık düzen belirteci olur.
- **Bellek Düzeni Tek Kaynağı:** Normal `kalıp` türleri System V x86-64 / C11 doğal hizalamasına (her alan kendi doğal hizalamasına, toplam boyut en büyük alan hizalamasına yuvarlanır), `sıkışık kalıp` türleri ise 1 bayt hizalamalı sıfır dolgulu düzene uyar (`calisma.py`: `kalip_duzeni_hesapla` / `tur_bayt_boyutu_ve_hizalamasi`).
  - Örnek: `bayt`, `tam32`, `doğal16` alanlı normal `kalıp` = `12` bayt; aynı alanlı `sıkışık kalıp` = `7` bayt. `DosyaBaşlığı` = `12` bayt.
- **Arka Uç Güvenliği:** C11 arka ucunda `typedef struct __attribute__((packed)) { ... } p_kalip_K;` üretilir ve paketli alanların adresi alınmadan (`-Wall -Wextra -Werror`, UBSan/ASan temiz) okuma/yazma yapılır. Doğrudan x86-64 ASM arka ucunda sıkışık kalıp alanları gerçek genişlikleriyle (1B/2B/4B/8B) ve ortak ofsetlerle okunup yazılır.
- **`bayt_boyutu(...)`:** Bir tür adını (`bayt_boyutu(tam32)`, `bayt_boyutu(4 bayt)`, `bayt_boyutu(DosyaBaşlığı)`) ya da bir ifadeyi (`bayt_boyutu(h)`, `h.bayt_boyutu()`) alır ve üç motorda birebir aynı `tam64` bayt boyutunu döndürür.

### 10.16 Deterministik Kaynak Yönetimi (`bırakılınca()` ve `süresince`)
Sistem kipinde kaynakların deterministik ve sırası belirli biçimde serbest bırakılması için **`bırakılınca()`** yıkıcı metodu ve zarf-fiil **`süresince`** (`suresince`) bloğu kullanılır:

```petek
kalıp Kaynak:
    ad: metin = ""
    işlev bırakılınca():
        yazdır("bırakıldı:", bu.ad)

Kaynak("dosya") süresince k:
    yazdır("kullanılıyor:", k.ad)
```

- **Yıkıcı Kuralları (`bırakılınca` / `birakilinca`):** Bir kalıp içinde en çok bir adet tanımlanabilir; parametre alamaz (örtük `bu`/`kendisi` dışında) ve değer döndüremez.
- **LIFO Kapsam Çıkışı:** Yıkıcıya sahip yerel kalıp değişkenleri (ve `Bölge` nesneleri), tanımlandıkları kapsamdan çıkarken oluşturulma sırasının tam tersine (**LIFO**) otomatik olarak bırakılır. Bu kural normal blok/işlev sonunun yanı sıra `kır`, `devam`, `döndür`, `hata döndür`, `olmazsa döndür` ve `olmazsa e => hata döndür ...` erken çıkışlarının tamamında geçerlidir.
- **Sahiplik Aktarımı (`döndür k`):** Bir işlevin yerel `k` kaynağını doğrudan `döndür k` ile çağıranına döndürmesi durumunda sahiplik aktarılır; işlev çıkışında `k.bırakılınca()` çağrılmaz (çift bırakma veya erken bırakma oluşmaz).
- **Zarf-Fiil `süresince` Bloğu:** `<kaynak> süresince <ad>: ...` yalnızca `Bölge` veya `bırakılınca()` metoduna sahip taze bir kalıp değeriyle kullanılabilir; mevcut bir değişkenin doğrudan bağlanması çift bırakmayı önlemek için derleme hatasıyla reddedilir.
- **Eğitim Kipi:** `kaynak süresince k` tür yazılmayan programlarda da, bütün kiplerde, `petek derle` ile ve tarayıcıda çalışır; her değerle kullanılabilir. `k` yalnız blokta görünür, dıştaki aynı adlı değişken korunur; blokta atanan öteki adlar bloktan sonra da görünür (§4.7). Blok nasıl biterse bitsin (hata, `döndür`, `kır`, `devam`, `çıkış()`) örneğin varsa `bırakılınca()` metodu çağrılır. Bloktaki iç işlev ve kısa işlevlerin `k`yi kullanması §4.10'daki hata değişkeniyle aynı kurallara uyar.

### 10.17 Bölge Bellek Ayırıcısı (`Bölge` — K14)
Geçici yığın/arena tahsislerini O(1) maliyetle geri sarmak için **`Bölge`** (`Bolge`) bellek ayırıcısı tanımlanmıştır:

```petek
değişken toplam: tam64 = 0
1 .. 1000 arası her i için:
    Bölge() süresince b:
        değişken gecici: tam64 dizisi = [i, i + 1, i + 2]
        toplam += gecici[uzaklık: 0] + gecici[uzaklık: 2]
```

- **Kurucu ve Metotlar:**
  - `Bölge()` / `Bolge()`: Mevcut arena konumunu O(1) yüksek-su işareti (checkpoint) olarak kaydeder.
  - `b.sıfırla()` / `b.sifirla()`: Arena göstergesini bölge başlangıcına geri sarar ve bu süreçte açılan taşma bloklarını anında serbest bırakır (`free`).
  - `b.kullanılan()` / `b.kullanilan()` $\rightarrow$ `tam64`: Bölge açıldığından (veya son sıfırlamadan) beri ayrılan tahmini/gerçek bayt miktarı (`b.sıfırla()` sonrası `0`).
  - `b.aktif_mi()` $\rightarrow$ `mantık`: Bölgenin hâlen açık olup olmadığı.
- **Statik Bölge Kaçış Engeli (`denetle.py`):** Bir `Bölge() süresince b:` bloğu içinde oluşturulan arena-bağımlı değerler (`T dizisi`, `metin`, `kesit T`, `Bölge` veya bunları içeren kalıp/dizi/`belki`/`Sonuç`) bölge dışındaki bir değişkene atanamaz, dış diziye eklenemez veya işlevden döndürülemez. Bölge dışına yalnızca skaler değerler (ve skaler alanlı kalıp/sabit diziler) çıkarılabilir.
- **O(1) Bellek Sabitliği:** Hem C11 (`p_bolge_ac`/`p_bolge_sifirla`/`p_bolge_kapat`) hem de doğrudan x86-64 Assembly (`_p_bolge_ac`/`_p_bolge_sifirla`/`_p_bolge_kapat`) arka uçlarında bölge kapanışında tüm ara taşma blokları serbest bırakılır ve bellek tüketimi 1000+ döngüde sabit kalır.

### 10.18 Sistem Kipinde Sözlük / Karma Tablo (`sözlük[A, D]`)
Sistem kipinde ekleme sırasını koruyan, statik türlü ve arena-tabanlı karma tablo **`sözlük[A, D]`** (`sozluk[A, D]`) tüm üç motorda (`SistemYorumlayici`, C11 ve doğrudan x86-64 Assembly) birebir aynı anlamla desteklenir:

```petek
# kip: sistem
değişken envanter: sözlük[metin, tam32] = {"elma": 10, "armut": 20}
envanter["muz"] = 30
envanter["elma"] += 5
değişken adet: tam32 = envanter.al("karpuz") boşsa 0
envanter içinden her anahtar, deger için:
    yazdır(anahtar, deger)
```

- **Anahtar ve Değer Türleri:**
  - **Desteklenen Anahtar Türleri ($A$):** `metin`, tüm işaretli/işaretsiz tamsayı türleri (`tam8..tam64`, `doğal8..doğal64`, `tam`, `doğal`, `bayt`, `boyut`), `karakter`, `mantık`. Kayan nokta (`gerçek32`/`gerçek64`), dizi, kalıp veya sözlük anahtar türü olarak verildiğinde açık Türkçe derleme hatası üretilir.
  - **Desteklenen Değer Türleri ($D$):** Skalerler, `metin`, `belki T`, `Sonuç[T, H]`, `N T`, `T dizisi`, `kalıp` ve iç içe `sözlük[A2, D2]`.
  - **Değişmezler:** Boş sözlük `{}` yalnızca beklenen `sözlük[A, D]` türüyle (değişken bildirimi, parametre, dönüş türü) geçerlidir; türsüz çıplak `{}` derleme hatasıdır. Dolu değişmez (`{"elma": 10}`) açık türle veya ilk çiftten tür çıkarımıyla kullanılır.
- **DBT, Takma Ad ve Bölge Kuralları:** `sözlük[A, D]` bir Değiştirilebilir Bileşik Türdür (DBT): takma ad yasağına (T1–T7), `değişir` parametre aktarımına, `sabit` derin değişmezliğine (sabit/salt okunur sözlükte `s[k] = v`, `s.sil(k)`, `s.temizlen()` derleme hatasıdır) ve `Bölge` kaçış engeline tam dahildir. Sözlükte nokta alan erişimi (`s.anahtar`) derleme hatasıdır; yalnızca `s["anahtar"]` ve UFCS metotları geçerlidir.
- **İşlemler ve Tuzaklar:**
  - `s[k]` $\rightarrow$ `D`: Anahtar yoksa üç motorda birebir **`Anahtar Hatası`** (`AnahtarHatasi`) tuzağı tetiklenir (`"'<k>' anahtarı sözlükte bulunamadı."`, ipucu: `"Önce 'k s içinde' veya 's.al(k)' ile denetleyebilirsin."`).
  - `s.al(k)` / `al(s, k)` $\rightarrow$ `belki D`: Anahtar varsa dolu `belki D` (DBT değerlerinde taze derin kopya), yoksa `boş` döndürür; `s.al(k) boşsa varsayılan` ile doğrudan kullanılır.
  - `s[k] = v` ekleme/güncelleme (mevcut anahtarda ekleme sırasını korur) ve bileşik atama (`+=`, `-=`, `*=`, `//=`, `%=`, `**=` — anahtar yoksa `AnahtarHatasi` tuzağı, varsa taşma denetimli güncelleme).
  - `k s içinde` $\rightarrow$ `mantık`, `s.sil(k)` $\rightarrow$ `mantık`, `uzunluk(s)` / `s.uzunluk()` $\rightarrow$ `tam64`, `s.boş_mu()` $\rightarrow$ `mantık`, `s.temizlen()`, `s.kopya()` $\rightarrow$ `sözlük[A, D]`, `s.anahtarlar()` $\rightarrow$ `A dizisi`, `s.değerler()` $\rightarrow$ `D dizisi` (ekleme sırasıyla).
  - Yineleme: `s içinde her anahtar için:` ve `s içinden her anahtar, deger için:` (ekleme sırasıyla; silinen kayıtlar atlanır).
  - Yazdırma: `yazdır(s)` ve `metin(s)` ekleme sırasıyla `{"elma": 10, "armut": 20}` biçimini üretir.
- **Donanım Karma Tablo Gerçeklemesi (C11 & x86-64 ASM):** FNV-1a 64-bit karma işlevi ve kompakt sıralı açık adreslemeli (linear probing) kova tablosu (`-1` boş, `-2` silindi mezar taşı) kullanılır; kayıt dizisi ekleme sırasını korur, %65 yük eşiğinde 2 katına büyüyüp sıkıştırılarak yeniden karmalanır. Tüm tahsisler arena üzerinde yapıldığından `Bölge() süresince b:` çıkışında O(1) geri sarılır ve ASan/UBSan sızıntısızdır.

### 10.19 Sistem Kipinde Modüller ve Görünürlük (`kullan ... olarak` + Bağlamsal `açık` — PGÖ 0003 K12)
Sistem kipinde çok dosyalı programlar yalıtılmış modül ad alanları ve açık dışa aktarım görünürlüğüyle derlenir:

```petek
# mat.bal
# kip: sistem
sabit GIZLI_CARPAN: tam64 = 2
açık sabit PI_TAM: tam64 = 3
açık değişken sayac: tam64 = 0

açık kalıp Vektor:
    x: tam64
    y: tam64

açık işlev kaydir(v: değişir Vektor, dx: tam64):
    v.x += dx
```

```petek
# ana.bal
# kip: sistem
kullan "mat" olarak m
değişken v: m.Vektor = m.Vektor(1, 2)
m.kaydir(v, 5)
m.sayac += 1
```

- **Bağlamsal `açık` / `acik` Niteleyicisi:** `açık` (`acik`) sert anahtar kelime değildir (`değişken açık: mantık = doğru`, `açık = yanlış` geçerlidir). Yalnızca aynı satırda üst düzey `işlev`, `kalıp`, `sıkışık kalıp`, `sabit` veya `değişken` tanımının önünde yer aldığında dışa aktarım belirteci olur. `açık` ile işaretlenmeyen tüm modül içi tanımlar modüle özel (gizli) kalır.
- **Yalıtımlı İçe Aktarım ve Katı Denetim:**
  - Sistem kipinde `olarak` olmadan `kullan "mat"` yazmak derleme hatasıdır (`"Sistem kipinde modüller genel kapsama dökülemez; ..."`).
  - `kullan "mat" olarak m` mevcut dosyanın dizininden `mat.bal` (veya göreli yol) dosyasını yükler, ayrıştırır ve `# kip: sistem` zorunluluğunu denetler (eğitim kipi modülleri K15 gereği reddedilir).
  - Döngüsel içe aktarımlar (`a -> b -> a`) derleme hatasıyla yakalanır.
  - Gizli bir modül üyesine `m.gizli` ile erişim derleme hatası verir (`"'mat' modülündeki 'gizli' dışa açık değil; modülde 'açık' ile işaretlemelisin."`).
  - Nitelikli türler her tür konumunda desteklenir: `m.Vektor`, `belki m.Vektor`, `m.Vektor dizisi`, `Sonuç[m.Vektor, metin]`, `sözlük[metin, m.Vektor]`, `değişir m.Vektor`.
  - Modülden `açık sabit` üzerine yazma derleme hatasıdır; `açık değişken` üzerinde okuma, yazma ve bileşik atama (`m.sayac += 1`) desteklenir.
- **Zincirleme ve Elmas (Diamond) Bağımlılıklar:** `ana -> b -> c` zincirleme ve `ana -> b, ana -> c, b -> ortak, c -> ortak` elmas bağımlılıkları topolojik sırayla çözülür; her modülün üst düzey başlatma kodu program başında **yalnızca bir kez** yürütülür.
- **Üç Motor Gerçeklemesi:** `SistemYorumlayici` modülleri topolojik sırayla yalıtılmış ad alanlarında yürütür; `c_arka_uc.py` tüm bağımlı modülleri benzersiz `pm_<mod>_<ad>` önekleriyle (gizliler `static`) tek çeviri biriminde derler; `asm_arka_uc.py` benzersiz `pm_<mod>_<ad>` etiketleri ve `pm_<mod>__init` başlatıcılarıyla doğrudan tek `.s` x86-64 Assembly çıktısı üretir.

### 10.20 Genel Kalıplar ve Genel İşlevler (Derleme Zamanı Monomorflaştırma — PGÖ 0003 K8)
Sistem kipinde tür parametreli veri yapıları (**genel kalıplar**) ve tür parametreli algoritmalar (**genel işlevler**) çalışma zamanı yükü olmadan derleme zamanında somutlaştırma (**monomorflaştırma**) ile desteklenir:

```petek
# kip: sistem
kalıp Kutu[T]:
    deger: T
    işlev oku(bu) T döndürür:
        döndür bu.deger.kopya()

sıkışık kalıp SikisikCift[A, B]:
    ilk: A
    ikinci: B

işlev takas_genel[T](a: değişir T, b: değişir T):
    değişken gecici: T = a.kopya()
    a = b.kopya()
    b = gecici.kopya()

değişken k: Kutu[tam32] = Kutu[tam32](42)
değişken x: tam32 = 10
değişken y: tam32 = 20
takas_genel(x, y)
yazdır(k, x, y, bayt_boyutu(SikisikCift[bayt, doğal32]))
```

- **Sözdizimi ve Tür Ayrıştırma:**
  - Genel kalıplar `kalıp Kutu[T]:`, `açık kalıp Yigin[T]:`, `sıkışık kalıp Cift[A, B]:`; genel işlevler `işlev kimlik[T](x: T) T döndürür:`, `açık işlev takas_genel[T](a: değişir T, b: değişir T):` biçiminde tanımlanır (ifade gövdeli `= ...` ve parçalı gövde dahil).
  - Genel tanım ve tür argümanlı çağrı yalnız sistem kipindedir. Eğitim kipinde `kalıp Kutu[T]:` ve `işlev kimlik[T](x):` sözdizimi hatasıdır (`Tür parametreli (genel) kalıp yalnız sistem kipinde yazılır.`, ipucu: `Köşeli ayraçları kaldır: 'kalıp Kutu:'. Eğitim kipinde tür yazılmaz; alanlar her türden değeri tutabilir.`); orada `ad[i](...)` her zaman indeks + çağrıdır (§4.8).
  - Açık tür argümanlı çağrılar `Kutu[tam32](42)`, `Cift[tam32, metin](1, "a")`, `kimlik[tam32 dizisi]([1, 2])`, `m.Yigin[tam32]()`, `m.kimlik[metin]("x")` biçimindedir. Sistem kipinde `[...]` sonrası yalnızca geçerli tür listesi + `]` hemen ardından `(` geliyorsa açık tür argümanlı çağrı olarak ayrıştırılır; `d[1]`, `islevler[1](x)`, `s["a"]` indeks erişimi olarak kalır.
  - Bileşik ve iç içe genel türler her tür konumunda geçerlidir: `Kutu[Kutu[tam32]]`, `Kutu[tam32] dizisi`, `belki Kutu[tam32]`, `Sonuç[Kutu[tam32], metin]`, `sözlük[metin, Kutu[tam32]]`, `m.Kutu[tam32]`, `değişir Kutu[tam32]`.
- **Tek Merkezli Monomorflaştırma (`denetle.py`):**
  - Şablon tanımları (tür parametreli kalıp/işlevler) doğrudan kod üretimine gönderilmez; her somut kullanım noktasında deterministik benzersiz adlarla (`Kutu__tam32`, `Cift__tam32__metin`, `takas_genel__tam32`) AST derin kopyalanır, tür parametreleri özyinelemeli olarak ikame edilir ve somut AST tam statik denetimden geçirilir (tür uyumu, takma ad yasağı, `değişir`, `sıkışık kalıp`, `bırakılınca()` RAII, `Bölge` kaçışı).
  - Örtük tür çıkarımı, argüman ifadelerinin türlerinden (`T`, `T dizisi`, `kesit T`, `belki T`, `Sonuç[T, H]`, `sözlük[A, D]`, `Kutu[T]`, `değişir T`) ve bağlamsal beklenen türden tür parametrelerini otomatik çıkarır (`kimlik(42)`, `takas_genel(x, y)`, `ilk(d[1:4])`, `Kutu(42)`).
  - Özyinelemeli genel işlev çağrıları sonsuz döngüye girmeden (somut kayıt önce oluşturularak) desteklenir.
  - Modülde `açık` ile işaretlenen genel kalıp ve işlevler (`m.Yigin[tam32]()`, `m.kimlik(42)`) dışarıdan monomorflaştırılabilir; gizli genel şablonlara dış erişim derleme hatasıyla reddedilir.
  - Geçersiz somutlaştırmalar (`topla_genel[mantık](doğru, yanlış)`), yanlış tür argümanı sayısı, çıkarılamayan tür parametresi ve tür argümansız çıplak genel kalıp kullanımı açık Türkçe derleme hatalarıyla yakalanır.
- **Üç Motor Eşliği:** `SistemYorumlayici`, C11 (`-Wall -Wextra -Werror`, ASan/UBSan temiz; genel `sıkışık kalıp` için `__attribute__((packed))`) ve doğrudan x86-64 Assembly (`.intel_syntax noprefix`) arka uçlarının tamamı denetleyicinin ürettiği somut kalıp/işlevleri doğrudan yürütür/derler; somut kalıbın görünen yazdırma adı (örn. `Kutu(deger=42)`) üç motorda birebir aynıdır.
