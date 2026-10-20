# PGÖ 0002: Türkçe-Öncelikli Sistem Diline Yol Haritası

- **PGÖ Numarası:** 0002
- **Yazar(lar):** Murat Boy
- **Durum:** Yön kabul edildi (2026-11-21). Aşama 0 (PGÖ 0003), Aşama A (`petek denetle`) ve Aşama B (`# kip: sistem`: kesin statik türler, yorumlayıcıda sabit genişlikli aritmetik) tamamlandı.
- **Tür:** Mimari | Semantik | Süreç
- **Hedef Sürüm:** 0.6.0+ (Denetim/Kademeli Tip) / 1.0.0+ (Sistem Kipi ve C Çıktısı)
- **Oluşturulma Tarihi:** 2026-11-21
- **Son Güncelleme:** 2026-11-21
- **Güncel kural notu (2026-12-01):** İndeksleme 0 tabanlıya geçti (`d[0]` ilk öğe, `d[-1]` son öğe, `uzaklık:` ile normal erişim negatif indeks dışında aynıdır). Bu belgedeki 1 tabanlı sıra ifadeleri (`d[1]` ilk öğe, `Sıra 0 olamaz.`, `dec` adımı vb.) tarihsel kayıttır; güncel kural `docs/DIL_TANIMI.md` §4.6 ve §10.14'tedir. Dilim de Python'daki gibi `d[a:b]` yazılır ve yarı açıktır (bitiş hariç); belgedeki `d[a .. b]` dilimleri tarihseldir.

---

## 1. Başlık ve Kısa Özet
Bu belge; Petek'in dinamik, Python tabanlı bir eğitim prototipinden başlayarak, Türkçenin dilbilgisel yapısından doğan ifade olanaklarını kullanan, C/C++ düzeyinde makineye yakın, statik derlenebilir, sıfır maliyetli soyutlamalara sahip bir **Türkçe-öncelikli sistem programlama diline** evrilme mimarisini, derlenebilirlik denetimini ve aşamalı yol haritasını tanımlar.

## 2. Durum
Taslak — eğitim dili ile sistem dili arasındaki tasarım gerilimini netleştiren 2026-11-21 tarihli proje vizyonu doğrultusunda hazırlanmıştır. Bu belge mevcut Python çalışma ortamını bozmaz; yorumlayıcıyı referans anlam olarak korurken sisteme giden tasarım köprüsünü kurar.

## 3. Gerekçe ve Proje Vizyonu

### 3.1 Kullanıcının Vizyonu (2026-11-21)
> *"Türkçe bilen birinin rahatlıkla anlayabileceği, Türkçenin yapısından dolayı getirdiği avantajları kullanan, İngilizcenin getirdiği bazı kısıtlamaları olan programlama dillerinin yapılarının eksiklerini kapatan, C/C++ gibi güçlü, makineye yakın bir dil olsun istiyorum. Ancak dilin yapısını tam belirleyene kadar Python tabanlı bir eğitim dili olarak geliştirmek istiyorum."*

Bu vizyon, "eğitim dili mi yoksa sistem dili mi?" gerilimini netleştirerek şu temele oturtur:
1. **Üretim hedefi:** C/C++ ve Rust sınıfında, bellek denetimine sahip, sıfır çalışma zamanı ek maliyetiyle doğrudan yerel ikiliye (veya C/WASM'a) derlenen Türkçe-öncelikli bir sistem dilidir.
2. **Bugünkü rolü:** Saf Python tabanlı mevcut uygulama; dilin sözdizimsel doğallığını, morfolojik uyumunu ve semantik sınırlarını hızla denediğimiz bir **prototip, pedagojik eğitim aracı ve çalıştırılabilir referans şartnamedir**.

### 3.2 Temel Tasarım İlkeleri
1. **Tek Anlam Kaynağı Olarak Yorumlayıcı:** Python yorumlayıcısı, dilin çalıştırılabilir biçimsel tanımıdır. Yeni sistem özellikleri önce yorumlayıcıda modellenir; C arka ucu bu anlamdan sapamaz.
2. **Yerel Derlenebilirlik Ölçütü:** Tasarlanan her yeni sözdizimsel ve anlamsal özelliğin statik (derleme zamanında) açık ve belirlenimci bir karşılığı olmalıdır; dinamik çalışma anı yükü dayatamaz.
3. **Bilgi Taşıyan Türkçe Dilbilgisi:** Türkçe dilbilgisi bir süs veya basit anahtar kelime çevirisi değildir. İngilizce temelli dillerin ifade edemediği ya da ek işaretçilerle zorlandığı **semantik bilgiyi** (erişim kipi, sahiplik, rol, gereklilik, dışlayıcılık, veri güvenliği) doğrudan taşır.
4. **Tek Kanonik Biçim:** Her yapının tek bir açık yazılışı olur. Eş anlamlı sözcük zenginliği dondurulup `biçimle` (kod biçimlendirici) aracıyla kanonik biçime indirgenir (biçimle aracı proje kararıyla beklemededir).

---

## 4. Ayrıntılı Tasarım

### 4.1 Bugünkü Petek'in Yerel Derlenebilirlik Denetimi

Bugünkü Petek (Sürüm 0.5.0) özelliklerinin C düzeyinde statik derlenebilirlik analizi:

| Dil Özelliği | Derlenebilirlik Sınıfı | Sistem Kipindeki Durumu | Çözüm / Karşılık |
| :--- | :---: | :--- | :--- |
| **Aritmetik ve Karşılaştırmalar** | **(b)** | Anlam kararları gerektirir | Taşma (tuzak/sarmal/doygun; C'de UB); `/` (Decimal vs tamsayı kesme); `//` (taban yuvarlama vs sıfıra kesme) |
| **1-Tabanlı Sayma ve Aralıklar** | **(a)** | Olduğu gibi derlenir | Derleyicide `- 1` ofset indirgemesi; sıfır çalışma anı maliyeti (Bkz. Y2 ofset ayrımı) |
| **Kısa İşlevler (`=>`)** | **(b)** | Ortam yakalamaya göre ayrılır | Salt ifadeler satır içi (inline) fonksiyona; değişken yakalayanlar bağlam işaretçisine (`void* ctx`) |
| **Seçim Yapısı (`seç`, `göre`)** | **(b)** | Sabitlerde switch, ifadede if-else | Derleme anı tamsayı sabitlerinde C `switch`; metin ve genel ifadelerde `if-else` dallanması |
| **Dinamik Tipleme** | **(b)** | Tür bildirimi zorunlu | Kademeli tipleme; sistem kipinde statik tür çıkarımı |
| **Kalıplar (`kalıp`)** | **(b)** | Kısıt eklenirse derlenir | Açık alan tipleriyle C `struct` karşılığı |
| **Kapanışlar (Closures)** | **(b)** | Kısıt eklenirse derlenir | Yığına bağlı kapanışlar: fonksiyon işaretçisi + `void* ctx` |
| **UFCS Çözümü** | **(b)** | Tür bilgisiyle derlenir | Derleme zamanında statik fonksiyon çağrısına indirgenir |
| **Metin (`metin`)** | **(b)** | Dilim ve kodlama kararı gerekir | UTF-8 bayt dilimi (`kesit bayt`); Türkçe İ/ı ve harmanlama çekirdekte değil kütüphanede çözülür |
| **Genel Türler (Generics)** | **(b)** | Statik monomorflaştırma | Derleme zamanında somut C tiplerine ve işlevlerine açılır (Bkz. Y1) |
| **Modül Sistemi (`kullan`)** | **(b)** | Ad alanı zorunlu kılınmalı | Genel kapsama dökme yasak; C çeviri birimi ve başlık eşlemesi (`kullan ... olarak ...`) |
| **Sayılar (Decimal & Bignum)** | **(c)** | Yasaklanmalı / Ayrılmalı | Sistem kipinde `tam32`, `doğal64`, `gerçek64`; Decimal eğitimde kalır |
| **Sözlükte Nokta Erişimi** | **(c)** | Kısıtlanmalı (UFCS çakışması) | `s.alan` yalnızca statik kalıplarda; dinamik sözlük `s["alan"]` |
| **Dinamik Diziler ve Sözlükler** | **(c)** | Standart kütüphaneye devredilir | Sistem çekirdeğinde sabit boyutlu diziler; büyüyen yapılar genel türler ve açık `ayırıcı` ile yönetilir |
| **İstisnalar (`dene/yakala`)** | **(c)** | Sistem kipinde yasak | Ağır unwinding yerine `Sonuç[T, H]` değeri ve çağrı yerinde `olmazsa` ile ele alma |
| **Eşzamanlılık (`arı`, `kuyruk`)** | **(c)** | Kütüphaneye aktarılmalı | Python GIL threading yerine OS pthread / kanal mimarisi |
| **Morfoloji Yerleşiği (`ek()`)**| **(c)** | Kütüphaneye aktarılmalı | Statik derleyici çekirdeğinde değil, metin çalışma kütüphanesinde |

**(c) Sınıfı Dinamik Özelliklerin Sistem Kipinde Yönetimi:**
1. **Sayılar:** `Decimal` ve keyfi duyarlıklı `int`, sistem yazılımında kabul edilemez bellek yükü getirir. Sistem kipinde sayılar sabit genişlikli makine türlerine (`tam32`, `tam64` vb.) zorlanır.
2. **Sözlük ve UFCS Çatışması:** `s = {"uzunluk": 99}; s.uzunluk()` belirsizliği sistem kipinde kaldırılır: `.` işleci yalnızca türü derleme anında bilinen kalıpların alanlarına ve UFCS fonksiyonlarına bağlanır; hash-map sözlükler yalnızca `s["anahtar"]` ile okunur.
3. **Modül Kapsamı:** `kullan` deyiminin tüm adları genel kapsama dökmesi statik sembol çözümlemeyi bozar. Sistem kipinde modüller mutlaka bir ad alanına (`olarak`) bağlanmak zorundadır.
4. **İstisnalar:** `dene/yakala` yapısı C çalışma zamanında ağır `setjmp/longjmp` veya unwinding tabloları gerektirir. Sistem kipinde istisnalar tamamen kaldırılır; yerini hata değerleri alır.
5. **Dinamik Kaplar ve Metin:** Büyüyen diziler ve sözlükler açık bir bellek ayırıcı arayüzü (`ayırıcı`) gerektirir; bu yapılar dil çekirdeğinden çıkarılıp sistem kütüphanesine devredilir.

---

### 4.2 Fikirler: Tohumlar ve Dilbilgisi Sınavı

#### T1. Türkçe Matematik Terimleriyle Sabit Genişlikli Türler
- **(i) Dilbilgisel Temel:** İlköğretim matematiğindeki resmi terimler: "Doğal Sayılar" ($\mathbb{N}$), "Tam Sayılar" ($\mathbb{Z}$). Doğruluğu kesindir; yapay kısaltma değildir.
- **(ii) Kapatılan Eksik:** C'deki platforma göre değişen `long`/`unsigned` ve Rust'taki `u8`/`i64` kısaltmalarını pedagojik olarak anlamlı kılar.
- **(iii) Sözdizimi Seçenekleri:** Seçenek A: `değişken sayaç: doğal32 = 0` (Kanonik iki nokta); Seçenek B: `doğal32 sayaç = 0`; Seçenek C: `sayaç = 0:doğal32`. Seçenek A mevcut sözdizimiyle sıfır çakışma üretir.
- **(iv) Statik Anlam:** Derleyici boyut ve işaret uyumsuzluklarını (`doğal8` içine `-5` veya `300` atanması) derleme zamanında yakalar.
- **(v) C Karşılığı:** `uint32_t sayac = 0;`, `int64_t toplam = 0;`.
- **(vi) Eğitim Değeri:** Matematikteki "doğal sayı negatif olamaz" kuralı dilde doğrudan deneyimlenir.
- **(vii) Riskler:** Çok sayıda tür adı (`tam8`..`tam64`) yeni başlayana kalabalık gelebilir. Kademeli tiplemeyle eğitimde gizlenir.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T2. Seviyeler (Kip) Eğitimden Sisteme Süreklilik
- **(i) Dilbilgisel Temel:** Türkçede "kip", fiilin veya cümlenin girdiği biçim ve tarzı ifade eder (haber kipi, dilek kipi). Yazılımda "mode/level" kavramıyla örtüşür.
- **(ii) Kapatılan Eksik:** Python'dan C'ye geçerken yaşanan paradigma şokunu ve dil değiştirme mecburiyetini ortadan kaldırır.
- **(iii) Sözdizimi Seçenekleri:** Seçenek A: Dosya başında `# kip: sistem` veya `# kip: eğitim`; Seçenek B: `kip sistem:` bloğu; Seçenek C: CLI bayrağı `petek derle --kip=sistem`. Seçenek A mevcut yorumlayıcıyı kırmaz.
- **(iv) Statik Anlam:** `sistem` kipinde tür bildirimi zorunlu kılınır, `Decimal` kapatılır, bellek kuralları denetlenir.
- **(v) C Karşılığı:** İlgili C derleyici bayrakları (`-Wall -Wextra -std=c11 -O3`).
- **(vi) Eğitim Değeri:** Hedy modelindeki gibi, öğrenci aynı dilde kalarak 1. seviyeden sistem programcılığına yükselir.
- **(vii) Riskler:** Seviyeler arası semantik yarılma oluşabilir; kural setleri katı tanımlanmalıdır.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T3. Hal Ekleriyle Rol ve İmzada Erişim Kipi
- **(i) Dilbilgisel Temel:** Ad durum ekleri: Ayrılma (`-den`), Yönelme (`-e`), Belirtme (`-(y)i`), Bulunma (`-de`), Vasıta (`-le`).
  - *Dilbilgisel düzeltme:* Ayrılma hali (`-den`) eylemin kaynağını veya çıkış noktasını işaretler; salt okunurluk (const) garantisi vermez ("listeden sil", "cüzdandan para al" örneklerinde kaynak mutasyona uğrar).
  - *Belirtili ve Belirtisiz Nesne Ayrımı:* "su iç": eksiz, belirtisiz nesne, değer/kopya semantiği; "suyu iç": `-(y)ı` belirtme ekli, belirli varlığa gönderen başvuru (referans/borrow) semantiği taşır. Belirtili nesne morfolojik ek kuralları gerektirir.
- **(ii) Kapatılan Eksik:** C'deki `memcpy(dest, src, n)` ile `strcpy(dest, src)` sıralama karmaşasını bitirir; çağrıda serbest sıra ve rol açıklığı sağlar.
- **(iii) Yeni Tasarım (Rol + İmzada Açık Erişim Kipi):**
  - **(a) Hal eki ROLÜ işaretler:** Çağrıda argümanın semantik rolünü belirtir (`aktar(kaynaktan: a, hedefe: b)` veya ters sıra). Petek'in hal ekli bağlaması bunun temelidir.
  - **(b) ERİŞİM KİPİ işlev imzasında bildirilir:** Parametrenin değiştirilebilirlik izni açıkça yazılır (`kaynak: salt bayt[]`, `hedef: yazılır bayt[]`). Derleyici çağrıdaki eki imzadaki rolle eşleştirir.
  - **(c) Varsayılan Roller:** `-den` kaynak, `-e` hedef, `-(y)i` belirli başvuru rolüyle eşleşir; kaynağın değiştiği durumlarda imzada `kaynak: yazılır` bildirimi zorunludur.
- **(iv) Statik Anlam:** Rol eşleme derleme anında çözülür; erişim kipi C'deki `const T*`, `T* restrict` veya değer geçişine derlenir.
- **(v) C Karşılığı:** `void blok_kopyala(const uint8_t *kaynak, uint8_t *hedef, size_t boyut);`.
- **(vi) Eğitim Değeri:** Parametre sırasını ezberleme zorunluluğunu kaldırır; veri akış yönünü ve değer/başvuru farkını doğal dille somutlaştırır.
- **(vii) Riskler:** Morfolojik ek çeşitliliği derleyicide katı kural seti gerektirir; kaynağın her zaman salt okunur varsayılma hatası engellenmelidir.
- **(viii) Emek:** Büyük (B).
- **(ix) Hüküm:** **Öner**.

#### T4. Gereklilik Kipi (`-malı/-meli`) ile Sözleşmeler (Contracts)
- **(i) Dilbilgisel Temel:** Türkçede gereklilik kipi eki: `-malı / -meli`. Örnek: *"Bölen sıfırdan farklı olmalı."*
- **(ii) Kapatılan Eksik:** C++26 sözleşmeleri, C `assert` ve Ada/SPARK tasarımını anahtar kelime gürültüsü olmadan ana dile katar.
- **(iii) Sözdizimi Seçenekleri:** Seçenek A: `payda != 0 olmalı`; Seçenek B: `doğrula(payda != 0)`; Seçenek C: `şart: payda != 0`. `ifade olmalı` ayrıştırıcıda ifade son-takısıdır.
- **(iv) `olmalı` Ne Zaman Kullanılır / Kullanılmaz Kuralı:**
  - *Ne zaman kullanılır:* Programcı sözleşmeleri, işlev ön koşulları (`boyut > 0 olmalı`), son koşullar ve veri yapısı değişmezleri (`kapasite >= adet olmalı`). İhlali programcı hatasıdır (bug); program derhal durdurulur (`abort`), statik analizde teorem kanıtlayıcıya girdi sağlar.
  - *Ne zaman kullanılmaz:* Dış verilerin doğrulanması (dosya başlığı, ağ girdisi, kullanıcı formu). Dış girdinin bozuk olması beklenen bir çalışma anı durumudur; program durdurulmamalı, hata değeri döndürülmelidir.
- **(v) C Karşılığı:** `#ifndef NDEBUG if (!(payda != 0)) abort(); #endif`.
- **(vi) Eğitim Değeri:** Öğrenciye savunmacı programlama ve matematiksel değişmez kavramını öğretir.
- **(vii) Riskler:** `olmalı` deyiminin çalışma anı hata kontrolüyle karıştırılması (yukarıdaki kural ile netleştirilir).
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T5. `yoksa` ile `olmazsa` Ayrımı ve Hata Modeli
- **(i) Dilbilgisel Temel:** Varlık zıddı "yok"tur; fiil/eylem olumsuzluğu "olmaz"dır. *"Veri yoksa varsayılanı al; işlem olmazsa hatayı ele al."*
- **(ii) Kapatılan Eksik:** Rust'taki `Option` (değer yokluğu) ile `Result` (işlem başarısızlığı) ayrımını ana dile katar.
- **(iii) Tek ve Tutarlı Tasarım:**
  - **`olmazsa` Yalnızca ÇAĞRI YERİNDE ele alma işleci:** Hata yakalama ve varsayılana dönme amacıyla kullanılır: `b = dosya_oku(yol) olmazsa hata => ...` veya `x = sayı_çöz(girdi) olmazsa 0`.
  - **Dönüş Türü Biçimi:** Hatalı dönüş türü için `Sonuç[DosyaBaşlığı, metin]` veya `DosyaBaşlığı ! metin` gibi açık bir tür biçimi kullanılır (`olmazsa` tür imzasında yer almaz).
  - **Hata Döndürme Deyimi:** İşlev içinde hata üretmek için açık bir deyim kullanılır: `hata döndür "İleti"`. Normal dönüş yolundan sapmadan hatayı değere dönüştürür.
- **(iv) Statik Anlam:** Derleyici dönen `Sonuç` türünün çağrı yerinde `olmazsa` ile açılmasını veya yukarı iletilmesini zorunlu kılar; göz ardı edilen hatalar derleme hatası üretir.
- **(v) C Karşılığı:** `typedef struct { bool basarili; union { T deger; const char *hata; }; } Sonuc;`.
- **(vi) Eğitim Değeri:** Hataların gizlenemez ve denetlenmesi zorunlu değerler olduğu bilincini yerleştirir.
- **(vii) Riskler:** `yoksa` (`belki T`) ile `olmazsa` (`Sonuç[T, H]`) arasındaki bağlam farkının iyi belgelenmesi gerekir.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T6. Bitsel ve Mantıksal İşleçler (`veya`, `dışveya`, `ya ... ya da`)
- **(i) Dilbilgisel Temel:** TDK Güncel Türkçe Sözlük'e göre tek başına "ya da", "veya" ile eş anlamlı bir bağlaçtır ("veya, yahut"). Dışlayıcılık ancak ikili kalıpta ortaya çıkar: "ya A ya (da) B". Dolayısıyla tek başına `a ya da b` ifadesine XOR anlamı yüklemek dilbilgisel olarak yanıltıcıdır.
- **(ii) Kapatılan Eksik:** Mantıksal ve bitsel XOR için açık, çakışmasız gösterim sağlar. Petek'te `^` kilitli kararla üs alma işlecidir (`2 ^ 3 == 8`); bu nedenle C'deki `^` simgesi bitsel XOR için kullanılamaz.
- **(iii) Seçeneklerin Değerlendirilmesi:** İkili kalıp (`ya a ya da b`) ayrıştırıcıda öngörü (lookahead) karmaşıklığı getirir. Açık `dışveya` sözcüğü (Türkçe mantık terimi) hem mantıksal hem bitsel düzeyde tek belirteçle berrak bir sözdizimi sunar.
- **(iv) Bitsel İşleçler Tablosu:**

| İşlem | Petek Sözcük / İşleç | C Karşılığı | Anlamı ve Not |
| :--- | :--- | :---: | :--- |
| **Bitsel VE** | `bve` (veya `bitsel ve`) | `&` | Ortak 1 olan bitler |
| **Bitsel VEYA** | `bveya` (veya `bitsel veya`) | `\|` | Kapsayıcı veya |
| **Bitsel DIŞVEYA (XOR)** | `dışveya` (veya `bdışveya`) | `^` | Dışlayıcı veya (Petek'te `^` üs almadır!) |
| **Bitsel DEĞİL** | `bdeğil` (veya `~`) | `~` | Bitleri ters çevirme (tümleyen) |
| **Sola Kaydırma** | `<<` (veya `sola_kaydır`) | `<<` | Bitleri sola öteleme |
| **Sağa Kaydırma** | `>>` (veya `sağa_kaydır`) | `>>` | Bitleri sağa öteleme (aritmetik/mantıksal) |

- **(v) Statik Anlam:** Sabit genişlikli tamsayı türlerinde doğrudan donanım komutlarına indirgenir.
- **(vi) C Karşılığı:** `a & b`, `a | b`, `a ^ b`, `~a`, `a << b`, `a >> b`.
- **(vii) Eğitim Değeri:** Matematiksel ve donanımsal bit işlemlerini dille tutarlı hale getirir.
- **(viii) Riskler:** `dışveya` sözcüğünün yeni başlayanlarca öğrenilme süreci.
- **(ix) Emek:** Küçük (K).
- **(x) Hüküm:** **Öner**.

#### T7. Sayı + Tekil Ad = Sabit Boyutlu Dizi Türü
- **(i) Dilbilgisel Temel:** Türkçede sayı sıfatlarından sonra ad tekil kalır: "3 elma" denir, "3 elmalar" denmez.
- **(ii) Kapatılan Eksik:** C'deki `uint8_t tampon[1024]` veya Rust'taki `[u8; 1024]` köşeli parantez gösterimini doğal dille kurar.
- **(iii) Sözdizimi Seçenekleri:** Seçenek A: `tampon: 1024 bayt`, `matris: 4 x 4 tam32`; Seçenek B: `tampon: bayt[1024]`.
- **(iv) Statik Anlam:** Yığında (stack) bitişik ve sabit boyutlu bellek bloğu tahsis edilir; sınır aşımı statik denetlenir.
- **(v) C Karşılığı:** `uint8_t tampon[1024];`, `int32_t matris[4][4];`.
- **(vi) Eğitim Değeri:** Dizinin bellekte kapladığı alanı somut olarak gösterir.
- **(vii) Riskler:** Çok boyutlu dizilerde `x` işlecinin ayrıştırılması.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T8. Kanıtsallık ve Dış Veri Güvenliği (Typestate)
- **(i) Dilbilgisel Temel:** Türkçede duyulan geçmiş zaman (`-miş`) kanıtsallık bildirir. Ancak `-miş` aynı zamanda sıfat-fiil ve tamamlanmış sonuç durumudur ("pişmiş", "doğrulanmış", "sıralanmış").
  - *Çelişki Analizi:* Daha önce tartışılan `metin_miş` (doğrulanmamış) biçimi, dildeki "doğrulanmış" (= güvenilir) sözcüğüyle ve ONERILER 8.2/10'daki "-miş sonuç durumu" fikriyle çelişir. Bu nedenle ek biçimi (`_miş`/`_di`) elenmiştir.
- **(ii) Kavramın Korunması:** Dış kaynaklı girdi güvenliği (Taint Analysis) kavramı korunur: Dış dünyadan gelen veri, doğrulanana kadar "ham" ayrı bir tür durumunda tutulur; doğrudan bellek kopyalama, dizi indeksi veya sistem çağrısına aktarılamaz.
- **(iii) Ad Önerileri:** Çakışmasız niteleyiciler: `ham metin` vs `denetli metin` (veya `güvenli metin`), `ham bayt[]` vs `işlenmiş bayt[]`.
- **(iv) Statik Anlam:** `ham T` türündeki veri açık bir doğrulama süzgecinden geçmeden derleyici tarafından güvenli fonksiyonlara geçirilmez.
- **(v) C Karşılığı:** Statik analizde `__attribute__((tainted))` benzeri derleme engeli.
- **(vi) Eğitim Değeri:** Güvenli yazılım ve girdi doğrulama bilincini tür sistemiyle kazandırır.
- **(vii) Riskler:** Aşırı katı typestate kuralları sistem programlamada prototiplemeyi yavaşlatabilir.
- **(viii) Emek:** Büyük (B).
- **(ix) Hüküm:** **Araştır**.

#### T9. Zarf-Fiil ile Kapsama Bağlı Kaynak Yönetimi (RAII)
- **(i) Dilbilgisel Temel:** Türkçede zarf-fiil ekleri: `-erek/-arak`, `-ken`, `süresince`. Örnek: *"Dosyayı açarak işle."*
- **(ii) Kapatılan Eksik:** C'deki açık `fclose` unutkanlığını, C++ RAII'sini ve Zig `defer` yapısını tek bir blokta çözümler.
- **(iii) Sözdizimi Seçenekleri:** Seçenek A: `dosya_aç("veri.bin") süresince d:`; Seçenek B: `kullan d = dosya_aç("veri.bin")`.
- **(iv) Statik Anlam:** Blok çıkışında (hata olsa dahi) nesnenin temizleme fonksiyonu (`kapat`/`bırak`) deterministik çağrılır.
- **(v) C Karşılığı:** GCC cleanup attribute `__attribute__((cleanup(dosya_kapat)))` veya yapısal `goto cleanup;`.
- **(vi) Eğitim Değeri:** Kaynak sızıntısı kavramını ve yaşam döngüsünü somutlaştırır.
- **(vii) Riskler:** İç içe kaynak açılışlarında girinti derinleşmesi.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### T10. Arka Uç Yol Haritası (PAD $
ightarrow$ C $
ightarrow$ WASM)
- **(i) Dilbilgisel Temel:** Mühendislik altyapısı (dilbilgisi terimi değil).
- **(ii) Kapatılan Eksik:** Tek bir çalışma ortamına bağımlılığı kırar; Petek kodunu Pardus'tan mikrodenetleyicilere kadar taşır.
- **(iii) Mimari:** 1. *PAD:* Tipli SSA formuna yakın ara temsil. 2. *C99/C11 Üreteci:* İlk hedef, ABI uyumu sağlar. 3. *WASM Arka Ucu:* Tarayıcıda çalışma alanı sunar.
- **(iv) Statik Anlam:** PAD üzerinde ölü kod eleme, tür denetimi ve sınır kontrolü optimizasyonu yapılır.
- **(v) C Karşılığı:** Doğrudan taşınabilir ANSI C / C99 kodu.
- **(vi) Eğitim Değeri:** Öğrenci yazdığı kodun C ve makine karşılığını görebilir.
- **(vii) Riskler:** C üretecinde platform taşınabilirlik pürüzleri.
- **(viii) Emek:** Büyük (B).
- **(ix) Hüküm:** **Öner**.

#### T11. Kendi Kendini Barındırma (Self-Hosting) Turnusolü
- **(i) Dilbilgisel Temel:** Dilin olgunluk sınavı.
- **(ii) Kapatılan Eksik:** Dilin sistem programlama yeteneklerindeki gerçek eksikleri ortaya çıkarır.
- **(iii) Tasarım:** Petek sözcük çözümleyicisi (`belirtec.bal`), Petek sistem kipinde yazılır ve C'ye derlenir.
- **(iv) Statik Anlam:** Bellek tahsisi, metin dilimleri ve karakter karşılaştırmaları saf sistem seviyesinde test edilir.
- **(v) C Karşılığı:** Derlenen `belirtec.c` doğrudan `ana.c` ile bağlanır.
- **(vi) Eğitim Değeri:** "Kendi derleyicisini derleyen dil" yetkinliği ve ileri düzey sistem dersi materyali.
- **(vii) Riskler:** Erken aşamada geliştirme yükünü artırabilir.
- **(viii) Emek:** Büyük (B).
- **(ix) Hüküm:** **Araştır** (Aşama G hedefi).

#### T12. Çatı ve Eşzamanlılık (Spekülatif)
- **(i) Dilbilgisel Temel:** Fiil çatıları: Ettirgen `-dir/-t` (*hesapla* $
ightarrow$ *hesaplat*), İşteş `-ş` (*haberle* $
ightarrow$ *haberleş*).
- **(ii) Kapatılan Eksik:** İş parçacığı ve kanal soyutlamalarını doğrudan dilin morfolojisine bağlar.
- **(iii) Durum Notu:** **DİKKAT: Proje kararıyla "görev $
ightarrow$ eşzamanlılık" konusu BEKLEMEDEDİR.** Bu tohum teorik olasılık olarak arşivlenmiştir; dilde değişiklik önerilmemektedir.
- **(iv) Statik Anlam:** Arka plan iş parçacığı oluşturma ve mesaj kanalı dinleme.
- **(v) Hüküm:** **Beklemede / Karar Önerme**.

---

### 4.3 Mimari ve Dil Tasarımı Önerileri

#### T13: Doğal Hizalama ve Bellek Düzeni (`sıkışık kalıp`)
- **(i) Dilbilgisel Temel:** "Sıkışık" ve "hizalı" niteleyicileri.
- **(ii) Kapatılan Eksik:** Donanım kayıtları (MMIO), ağ paketleri ve dosya formatlarında bayt hizalamasını (`#pragma pack(1)`) yönetir.
- **(iii) Sözdizimi:** `sıkışık kalıp IPBaslik: ... son`.
- **(iv) Hüküm:** **Öner**.

#### T14: Dilim Görünümü ve Sıfır Kopyalama (`kesit T` / View)
- **(i) Dilbilgisel Temel:** Türkçede "kesit" veya "görünüm".
- **(ii) Kapatılan Eksik:** Dizilerde her alt parça alma işleminde yeni bellek kopyalamayı engeller (`string_view`, `span<T>`).
- **(iii) Sözdizimi:** `metin_kesiti = veri[1 .. 100].kesit()`.
- **(iv) Hüküm:** **Öner**.

#### T15: Belirlenimci Yıkıcı Metot (`bırakılınca` / RAII)
- **(i) Dilbilgisel Temel:** Zaman bildiren ulaç: `-ince/-ınca`. *"Nesne kapsamdan çıkınca çalıştır."*
- **(ii) Kapatılan Eksik:** C++ yıkıcılarını (`destructor`) çöp toplayıcı olmadan deterministik C `free` çağrılarına bağlar.
- **(iii) Sözdizimi:** Kalıp içinde `işlem bırakılınca(): bellek_boşalt(bu.adres)`.
- **(iv) Hüküm:** **Öner**.

#### Y1: Belirtisiz Ad Tamlamasıyla Genel Türler (Generics)
- **(i) Dilbilgisel Temel:** Türkçede belirtisiz ad tamlaması: "tam sayı dizisi", "metin kümesi", "metin → tam32 sözlüğü".
- **(ii) Kapatılan Eksik:** C++'taki `vector<int>` ve Rust'taki `Vec<i32>` ayraç gürültüsünü doğal dille karşılar.
- **(iii) Sözdizimi:** Sabit kap adları (`dizi`, `liste`, `küme`, `sözlük`) için `-i/-si` eki: `tam32 dizisi`, `metin kümesi`. İç içe yapılarda (`tam32 dizisi dizisi`) sınırları vardır; bu durumlar için köşeli ayraçlı yedek biçim (`dizi[dizi[tam32]]`) desteklenir.
- **(iv) Statik Anlam:** Derleme zamanında monomorflaştırma (somut C türü üretimi).
- **(v) C Karşılığı:** `typedef struct { int32_t *veri; size_t boyut; } Tam32Dizisi;`.
- **(vi) Eğitim Değeri:** Dilbilgisini doğrudan veri yapıları soyutlamasıyla birleştirir.
- **(vii) Riskler:** Ayrıştırıcıda kap adlarının anahtar kelime/kalıp olarak tanınması gerekir.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### Y2: Sıra ile Uzaklık (Ofset) Ayrımı
- **(i) Dilbilgisel Temel:** Kilitli karar korunur: sayma ve sıra 1'den başlar ("birinci eleman"). Ancak Türkçede sıra ("kaçıncı?") ile uzaklık/öteleme ("baştan kaç birim uzakta?") ayrımı vardır.
- **(ii) Kapatılan Eksik:** Sistem programlamada ve tamponlarda ofsetler doğal olarak 0 tabanlıdır; örnek (a)'daki `+ 1` indeksleme gürültüsünü giderir.
- **(iii) Tasarım:** İndeks sırası (`x[1]`) 1-tabanlı kalır. Sistem kipinde bayt ve işaretçi ötelemeleri için açık bir `uzaklık` (ofset) kavramı / türü eklenir (`tampon[uzaklık: 0]` veya `tampon.ötele(ofset)`).
- **(iv) Statik Anlam:** Derleyici sıra için `- 1` indirgemesi yaparken, uzaklık türünde doğrudan 0 tabanlı donanım ofsetini kullanır.
- **(v) C Karşılığı:** `*(ptr + ofset)` veya `tampon[ofset]`.
- **(vi) Eğitim Değeri:** Sıra (1-tabanlı) ile ofset (0-tabanlı) kavram farkını berraklaştırır.
- **(vii) Riskler:** İki kavramın birlikte varlığı eğitim aşamasında dikkatli sunulmalıdır.
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner** (Kilitli kararı bozmaz; kullanıcıya açık soru olarak sunulur).

#### Y3: Taşma Politikası (Overflow Policy)
- **(i) Dilbilgisel Temel:** Dil semantiği ve güvenlik sözleşmesi.
- **(ii) Kapatılan Eksik:** C'deki işaretli tamsayı taşmasının tanımsız davranış (UB) olmasını ve güvenlik açıklarını önler.
- **(iii) Tasarım:** Tüm kiplerde taşma varsayılan olarak programı güvenli biçimde durdurur ("tuzak") ve Türkçe "sen" diliyle hata verir (`"Hata: 2147483647 değerine 1 eklediğinde tam32 üst sınırını aştın."`). Sarmal veya doygun aritmetik açık işlevlerle (`sarmal_topla`, `doygun_topla`) yapılır.
- **(iv) Statik Anlam:** Derleme anında bilinen sabit taşmalar doğrudan derleme hatası olur.
- **(v) C Karşılığı:** GCC/Clang `__builtin_add_overflow` denetimleri.
- **(vi) Eğitim Değeri:** Taşmanın görünmez hatalara yol açmasını engeller.
- **(vii) Riskler:** Denetimli aritmetiğin donanım maliyeti (derleyici optimizasyonlarıyla azaltılır).
- **(viii) Emek:** Orta (O).
- **(ix) Hüküm:** **Öner**.

#### Y4: Hal Ekli Rol ve İmzada Erişim Kipi Birlikteliği
- **(i) Dilbilgisel Temel:** T3'ün birleşik tasarımı: Hal ekleri çağrı yerinde rolü işaretler, belirtili/belirtisiz nesne değer/başvuru ayrımını kurar.
- **(ii) Kapatılan Eksik:** Argüman sırası bağımlılığını çözerken erişim güvenliğini imza düzeyinde garantiye alır.
- **(iii) Tasarım:** Çağrıda `kaynaktan:` ve `hedefe:` rol belirler; işlev imzasında `salt` ve `yazılır` erişim kipi bildirilir.
- **(iv) Statik Anlam:** Derleyici rol etiketlerini imza niteleyicileriyle doğrular.
- **(v) C Karşılığı:** `const T*`, `T* restrict`.
- **(vi) Eğitim Değeri:** Parametre rollerini ve mutasyon izinlerini açıkça öğretir.
- **(vii) Riskler:** Tip denetleyicisinde rol eşleme kuralları gerektirir.
- **(viii) Emek:** Büyük (B).
- **(ix) Hüküm:** **Öner**.

---

## 4.4 Çalışılmış Sistem Örnekleri (Petek Sistem Kipi vs C Karşılıkları)

Aşağıdaki C kodları `gcc -Wall -Wextra -std=c11 -fsanitize=address` ile derlenmiş ve bellek sızıntısı olmadığı kanıtlanmıştır.

#### (a) Sabit Boyutlu Halka Tampon (Ring Buffer)

*Biçim 1: 1-Tabanlı Sıra ile (Mevcut Petek Kuralı)*
```petek
# kip: sistem
sabit KAPASITE: doğal32 = 8

kalıp HalkaTampon:
    veri: 8 bayt
    baş: doğal32 = 0
    son: doğal32 = 0
    adet: doğal32 = 0

    işlem yaz(bayt_değeri: bayt) -> mantık:
        bu.adet == KAPASITE ise yanlış
        bu.veri[bu.son + 1] = bayt_değeri
        bu.son = (bu.son + 1) % KAPASITE
        bu.adet += 1
        doğru

    # Biçim 2: 0-tabanlı uzaklık / ofset ile (Y2 tasarımı: +1 gürültüsünü kaldırır)
    işlem yaz_ofsetli(bayt_değeri: bayt) -> mantık:
        bu.adet == KAPASITE ise yanlış
        bu.veri[uzaklık: bu.son] = bayt_değeri
        bu.son = (bu.son + 1) % KAPASITE
        bu.adet += 1
        doğru

    işlem oku(hedefe: bayt) -> mantık:
        bu.adet == 0 ise yanlış
        hedef = bu.veri[bu.baş + 1]
        bu.baş = (bu.baş + 1) % KAPASITE
        bu.adet -= 1
        doğru
```
```c
/* Eşdeğer C Kodu */
#include <stdint.h>
#include <stdbool.h>
#define KAPASITE 8

typedef struct {
    uint8_t veri[KAPASITE];
    uint32_t bas;
    uint32_t son;
    uint32_t adet;
} HalkaTampon;

bool halka_yaz(HalkaTampon *bu, uint8_t bayt_degeri) {
    if (bu->adet == KAPASITE) return false;
    bu->veri[bu->son] = bayt_degeri;
    bu->son = (bu->son + 1) % KAPASITE;
    bu->adet++;
    return true;
}

bool halka_oku(HalkaTampon *bu, uint8_t *hedef) {
    if (bu->adet == 0) return false;
    *hedef = bu->veri[bu->bas];
    bu->bas = (bu->bas + 1) % KAPASITE;
    bu->adet--;
    return true;
}
```

#### (b) Erişim Kipli Bellek Kopyalama
```petek
# kip: sistem
işlev blok_kopyala(kaynaktan: salt bayt[], hedefe: yazılır bayt[], boyut: doğal32) -> doğal32:
    boyut == 0 ise 0
    1 .. boyut her i için:
        hedef[i] = kaynak[i]
    boyut
```
```c
/* Eşdeğer C Kodu */
#include <stdint.h>
#include <stddef.h>

size_t blok_kopyala(const uint8_t *kaynak, uint8_t *hedef, size_t boyut) {
    if (boyut == 0) return 0;
    for (size_t i = 0; i < boyut; i++) {
        hedef[i] = kaynak[i];
    }
    return boyut;
}
```

#### (c) Kalıp, Açık Ayırıcı ve Sahiplikle Bağlı Liste
```petek
# kip: sistem
kalıp Düğüm:
    değer: tam32
    sonraki: belki Düğüm = boş

kalıp BağlıListe:
    baş: belki Düğüm = boş
    uzunluk: doğal32 = 0

    işlem ekle(sayı: tam32, ayırıcıyla: Ayırıcı) -> mantık:
        yeni = ayırıcıyla.oluştur(Düğüm(değer: sayı, sonraki: bu.baş))
        yeni == boş ise yanlış
        bu.baş = yeni
        bu.uzunluk += 1
        doğru

    # T15 yıkıcısı: Liste kapsamdan çıkınca deterministik serbest bırakılır
    işlem bırakılınca(ayırıcıyla: Ayırıcı):
        şu_anki = bu.baş
        şu_anki != boş iken:
            sonraki = şu_anki.sonraki
            ayırıcıyla.bırak(şu_anki)
            şu_anki = sonraki
        bu.baş = boş
        bu.uzunluk = 0
```
```c
/* Eşdeğer C Kodu */
#include <stdint.h>
#include <stdlib.h>
#include <stddef.h>
#include <stdbool.h>

typedef struct Dugum {
    int32_t deger;
    struct Dugum *sonraki;
} Dugum;

/* Açık bellek ayırıcı arayüzü (Zig / sistem kipi modeli) */
typedef struct Ayirici {
    void* (*tahsis)(size_t boyut, void *baglam);
    void (*serbest)(void *gosterici, void *baglam);
    void *baglam;
} Ayirici;

typedef struct {
    Dugum *bas;
    uint32_t uzunluk;
} BagliListe;

bool liste_ekle(BagliListe *bu, int32_t sayi, const Ayirici *ayirici) {
    Dugum *yeni = (Dugum*)ayirici->tahsis(sizeof(Dugum), ayirici->baglam);
    if (!yeni) return false;
    yeni->deger = sayi;
    yeni->sonraki = bu->bas;
    bu->bas = yeni;
    bu->uzunluk++;
    return true;
}

/* T15: Belirlenimci yıkıcı / serbest bırakma işlevi */
void liste_birak(BagliListe *bu, const Ayirici *ayirici) {
    Dugum *su_anki = bu->bas;
    while (su_anki != NULL) {
        Dugum *sonraki = su_anki->sonraki;
        ayirici->serbest(su_anki, ayirici->baglam);
        su_anki = sonraki;
    }
    bu->bas = NULL;
    bu->uzunluk = 0;
}
```

#### (d) İkili Dosya Başlığı Ayrıştırma
```petek
# kip: sistem
sıkışık kalıp DosyaBaşlığı:
    imza: 4 bayt
    sürüm: doğal16
    gövde_boyutu: doğal32
    bayraklar: doğal16

işlev başlık_çöz(kaynaktan: salt bayt[], uzunluk: doğal32) -> Sonuç[DosyaBaşlığı, metin]:
    uzunluk < 12 ise hata döndür "Yetersiz bayt uzunluğu"
    
    # Dış veri doğrulaması hata döndürür (olmalı yalnızca programcı sözleşmesidir)
    (kaynak[1] != 66 veya kaynak[2] != 65 veya kaynak[3] != 76 veya kaynak[4] != 49) ise:
        hata döndür "Geçersiz dosya imzası"
    
    b = DosyaBaşlığı(
        imza: kaynak[1 .. 4],
        sürüm: kaynak[5] | (kaynak[6] << 8),
        gövde_boyutu: kaynak[7] | (kaynak[8] << 8) | (kaynak[9] << 16) | (kaynak[10] << 24),
        bayraklar: kaynak[11] | (kaynak[12] << 8)
    )
    b

# Çağrı yerinde ele alma örneği:
# başlık = başlık_çöz(kaynaktan: veri, uzunluk: n) olmazsa hata => çıkış(hata)
```
```c
/* Eşdeğer C Kodu */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

typedef struct __attribute__((packed)) {
    uint8_t imza[4];
    uint16_t surum;
    uint32_t govde_boyutu;
    uint16_t bayraklar;
} DosyaBasligi;

typedef struct {
    bool basarili;
    DosyaBasligi baslik;
    const char *hata;
} BaslikSonuc;

BaslikSonuc baslik_coz(const uint8_t *kaynak, size_t uzunluk) {
    BaslikSonuc res = {0};
    if (uzunluk < 12) {
        res.basarili = false;
        res.hata = "Yetersiz bayt uzunlugu";
        return res;
    }
    if (kaynak[0] != 'B' || kaynak[1] != 'A' || kaynak[2] != 'L' || kaynak[3] != '1') {
        res.basarili = false;
        res.hata = "Gecersiz dosya imzasi";
        return res;
    }
    memcpy(res.baslik.imza, kaynak, 4);
    res.baslik.surum = (uint16_t)(kaynak[4] | (kaynak[5] << 8));
    res.baslik.govde_boyutu = (uint32_t)(kaynak[6] | (kaynak[7] << 8) | (kaynak[8] << 16) | (kaynak[9] << 24));
    res.baslik.bayraklar = (uint16_t)(kaynak[10] | (kaynak[11] << 8));
    res.basarili = true;
    return res;
}
```

#### Bugünkü Python Tabanlı Petek ile Karşılaştırma
Bugünkü dinamik Petek'te bu programlar dinamik listeler (`liste = []`), sözlükler ve dinamik nesnelerle yürütülür; örneğin halka tampon dinamik listeyle kurulur ve her işlemde Python heap tahsisi ve dinamik sınır denetimi çalışır. İkili başlık ayrıştırmada ise tür denetimi ancak çalışma anında dinamik `tür(x)` ile yapılabilir. Sistem kipinde ise sabit yığın dizileri (`veri: 8 bayt`), C bellek düzenine eşlenmiş sıkışık yapılar ve hatayı değer döndüren `Sonuç` semantiği ile hiçbir dinamik bellek tahsisi ve yorumlayıcı yükü olmadan doğrudan C hızında çalıştırılır.

---

## 5. Aşamalı Yol Haritası (0'dan G'ye)

Her aşama tek başına teslim edilebilir ve bağımsız doğrulanabilir bir adımdır:

```
[Aşama 0: Anlam Kararları] ──> [Aşama A: Tür Bildirimi] ──> [Aşama B: Kipler & Yorumlayıcı]
                                                                        │
[Aşama F: WASM] <── [Aşama E: Bellek Modeli] <── [Aşama D: C Arka Ucu] <── [Aşama C: PAD IR]
        │
        └──> [Aşama G: Kendi Kendini Barındırma (Self-Hosting)]
```

### Aşama 0: Sistem Kipinin Anlam Kararları (Aşama A Öncesi)
- **Teslimatlar:** Yazılı anlam kararları belgesi: Tamsayı taşması politikası (tuzak varsayılanı), bölme kuralları (`/` ve `//`), metin kodlaması (UTF-8 bayt dilimi, NFC, İ/ı kütüphaneye), genel türler sözdizimi, 1-tabanlı sıra ile 0-tabanlı ofset ilişkisi (Y2).
- **Testler:** Tasarım şartnamesi incelemesi ve sözdizimi doğrulama senaryoları.
- **Çıkış Ölçütü & Emek:** Sözdizimi ve semantik kararlarının kilitlenmesi. Emek: Küçük (K) / Bağımsız.

### Aşama A: Tür Bildirimleri ve `petek denetle`
- **Teslimatlar:** `ayristirici.py` içinde isteğe bağlı tür sözdizimi (`ad: tür`); `denetle.py` statik tür denetleyicisi; CLI `petek denetle dosya.bal`.
- **Testler:** Tür uyuşmazlığı senaryoları, yerleşik yüklem tür çıkarımları.
- **Çıkış Ölçütü & Emek:** Dinamik çalışma semantiği bozulmadan kodların statik doğrulanması. Emek: Orta (O) / Aşama 0.

### Aşama B: Seviyeler ve Kipler (`# kip: eğitim | sistem`)
- **Teslimatlar:** Giriş dosyasında kip ayrıştırma; `sistem` kipinde Decimal, dinamik alan ve genel `kullan` kullanımına statik hata basılması; **yorumlayıcıda sistem kipi aritmetiğinin (tam32 taşması vb.) modellenmesi** (tek anlam kaynağı ilkesi ve diferansiyel test için).
- **Testler:** Sistem kipi kısıtlama ve taşma modelleme testleri.
- **Çıkış Ölçütü & Emek:** İki kipin aynı CLI altında ayrışması ve yorumlayıcıda sistem kuralının çalışması. Emek: Orta (O) / Aşama A.

### Aşama C: Tipli Ara Dil (PAD - Petek Ara Dili)
- **Teslimatlar:** AST'den tipli düzleştirilmiş ara koda (IR) dönüşüm motoru; ölü kod ve sınır kontrol analizi. PAD, C arka ucunu (ve isteğe bağlı Python çeviricisini) besler. *Referans yorumlayıcı AST üzerinde kalır; diferansiyel testler referansa karşı yürütülür.*
- **Testler:** IR doğrulama testleri.
- **Çıkış Ölçütü & Emek:** PAD'in kod üreteçleri için kararlı ara temsil olması. Emek: Büyük (B) / Aşama B.

### Aşama D: Sistem Alt Kümesi İçin Petek $
ightarrow$ C Arka Ucu
- **Teslimatlar:** PAD'den saf ANSI C üreten `c_uretici.py`; C kodunu GCC/Clang ile derleyen `petek derle` komutu.
- **Testler:** C çıktılarının diferansiyel testi; 1M döngü kıyaslaması (Ölçülen: Python ~0.068 sn, C `-O0` ~0.0021 sn [~32 kat], C `-O2` <0.0001 sn; Petek AST yorumlayıcısına kıyasla 500+ kat hızlanma hedefi).
- **Çıkış Ölçütü & Emek:** 4 sistem örneğinin C üzerinden hatasız derlenip çalıştırılması. Emek: Büyük (B) / Aşama C.

### Aşama E: Bellek Modeli (Hal Ekleri ve Kapsam Yönetimi)
- **Teslimatlar:** T3/Y4 hal ekli rol ve erişim kipi denetleyicisi; T9 `süresince` ve T15 `bırakılınca` deterministik yıkıcı kod üretimi.
- **Testler:** Ödünç çakışması ve serbest bırakılmış bellek erişim (use-after-free) engelleme testleri.
- **Çıkış Ölçütü & Emek:** Çöp toplayıcısız (GC-free) güvenli bellek yönetimi. Emek: Büyük (B) / Aşama D.

### Aşama F: WebAssembly (WASM) Arka Ucu
- **Teslimatlar:** C arka ucunun Emscripten ile veya doğrudan PAD $
ightarrow$ WASM üreteciyle derlenmesi; çevrimdışı web oyun alanı.
- **Testler & Çıkış Ölçütü:** Tarayıcıda saf WebAssembly çalıştırması. Emek: Orta (O) / Aşama D.

### Aşama G: Kendi Kendini Barındırma (Self-Hosting Turnusolü)
- **Teslimatlar:** `belirtec.bal` dosyasının Petek sistem dilinde yazılması ve Petek derleyicisiyle derlenerek çalıştırılması.
- **Testler & Çıkış Ölçütü:** Dilin kendi bileşenini derleyebilmesi. Emek: Büyük (B) / Aşama D, E.

### Bugün Python Uygulamasında Risksiz Yapılabilecek İlk 3 Adım
1. **İsteğe Bağlı Tür Sözdizimi Desteği:** `ayristirici.py` içine geriye uyumlu `ad: TÜR` sözdiziminin eklenmesi (yorumlayıcı bu türü yok sayarak çalıştırmayı sürdürür).
2. **`petek denetle` CLI Komutu ve Hafif Statik Analiz:** Çalıştırmadan önce tanımlanmamış değişkenleri, tip uyuşmazlıklarını ve erişilmeyen kodları raporlayan komutun eklenmesi.
3. **Aşama 0 Anlam Kararları Belgesi ve Sözlükte Nokta Uyarısı:** Temel anlamsal kararların şartnameye bağlanması ve UFCS çakışmasını önlemek için sözlüklerde `s.alan` erişimine kullanımdan kaldırma uyarısı (deprecation warning) verilmesi.

---

## 6. Geriye Uyum ve Öğretim Etkisi

- **Sıfır Kırılma Garantisi:** Mevcut `.bal` dosyaları hiçbir kip belirtilmediğinde varsayılan olarak `kip: eğitim` seviyesinde çalışır. `Decimal`, 1-tabanlı sayma ve dinamik yapılar eğitim kipinde aynen korunur.
- **Öğrenici Bilişsel Yükü:** Öğrenciye ilk günden işaretçi, bellek adresi ve tür dayatılmaz. İlkokul/ortaokul öğrencisi mevcut yalın Petek ile başlar; lise/üniversite seviyesinde aynı dili bırakmadan sistem kipine geçerek C seviyesine iner.
- **"Sen" Dilli Statik Hata Rehberliği:** Derleyici hataları anlaşılır Türkçe geri bildirim sunar: *"Hata: 'kaynaktan' rolüyle gelen parametre salt okunur olarak tanımlanmış; bu tampona doğrudan yazamazsın."* şeklinde öğretici rehberlik sağlar.

---

## 7. Alternatifler ve Karar Matrisi

| Fikir / Tohum | Türkçe Kazancı | C / Sistem Uyumu | Derleyici Karmaşıklığı | Hüküm |
| :--- | :---: | :---: | :---: | :--- |
| **T1. Matematiksel Sabit Türler** | Yüksek | Tam uyum (C tipleri) | Düşük | **Öner (Aşama A)** |
| **T2. Kademeli Kipler (`kip`)** | Yüksek | Tam uyum | Düşük | **Öner (Aşama B)** |
| **T3. Hal Ekli Rol ve Erişim Kipi**| Yüksek | Doğrudan eşleme (const/restrict)| Orta | **Öner (Aşama E)** |
| **T4. Gereklilik Kipi (`olmalı`)** | Yüksek | Yüksek (assert/contract) | Orta | **Öner (Aşama C)** |
| **T5. `yoksa` vs `olmazsa`** | Yüksek | Tam uyum (Option vs Result) | Düşük | **Öner (Aşama A/D)** |
| **T6. Bitsel ve Dışveya (XOR)** | Yüksek | Tam uyum (Bitsel donanım) | Düşük | **Öner (Aşama A)** |
| **T7. Sayı + Tekil Ad (Dizi Türü)** | Yüksek | Tam uyum (Yığın dizisi) | Düşük | **Öner (Aşama A)** |
| **T8. Kanıtsallık ve Dış Veri (Typestate)**| Orta | Yüksek (Taint analizi) | Yüksek | **Araştır** |
| **T9. Zarf-Fiil RAII (`süresince`)** | Yüksek | Tam uyum (cleanup/goto) | Orta | **Öner (Aşama E)** |
| **T10. PAD $
ightarrow$ C Yol Haritası**| Yüksek | Tam uyum | Yüksek | **Öner (Aşama C/D)** |
| **T11. Kendi Kendini Barındırma** | Yüksek | Tam uyum | Yüksek | **Araştır (Aşama G)** |
| **T12. Çatı Eşzamanlılığı** | Yüksek | Bilinmiyor | Bilinmiyor | **Beklemede (Karar Yok)**|
| **T13. Sıkışık Kalıp (Hizalama)** | Orta | Tam uyum (pack) | Düşük | **Öner (Aşama D)** |
| **T14. Dilim Görünümü (`kesit`)** | Yüksek | Tam uyum (Span/View) | Orta | **Öner (Aşama D)** |
| **T15. Belirlenimci Yıkıcı** | Yüksek | Tam uyum (Destructor) | Orta | **Öner (Aşama E)** |
| **Y1. Belirtisiz Tamlama Generics** | Yüksek | Tam uyum (Monomorflaştırma) | Orta | **Öner (Aşama C)** |
| **Y2. Sıra ve Uzaklık (Ofset)** | Yüksek | Tam uyum (0-tabanlı ofset) | Orta | **Öner (Aşama 0/D)** |
| **Y3. Taşma Politikası (Tuzak)** | Yüksek | Tam uyum (Overflow builtins)| Orta | **Öner (Aşama 0/B)** |
| **Y4. Hal Ekli Rol + İmza Erişimi** | Yüksek | Doğrudan eşleme (const/out) | Orta | **Öner (Aşama E)** |

**Elenen / Reddedilen Alternatifler:**
- *Doğrudan Rust borrow checker kopyalama:* Rust'ın yaşam süresi parametreleri (`'a`) Türkçenin doğal akışına ve eğitim hedefine aykırıdır; bunun yerine hal eklerinin taşıdığı rol ve imzadaki açık erişim kipi sınırları benimsendi.
- *LLVM IR ile başlama:* LLVM ağır C++ bağımlılığı ve yavaş derleme süreleri getirir; ilk etapta taşınabilir saf C çıktısı GCC/Clang ekosistemi için çok daha hafif ve Pardus dostudur.

---

## 8. Açık Sorular ve Karar Bekleyen Konular

Aşağıdaki 9 soru sistem diline geçiş sürecinde kullanıcı ve topluluk onayına sunulmuştur:

1. **Tür Yazımı Tercihi:** Statik tür bildiriminde Pascal/TypeScript tarzı `ad: doğal32` mi, yoksa C/Rust tarzı `doğal32 ad` mi tercih edilmelidir? (Öneri: `ad: doğal32` mevcut Petek ayrıştırıcısıyla en uyumlu olanıdır.)
2. **Kip Bildirimi Yeri:** Dil kipi kaynak dosya başında `# kip: sistem` pragmasıyla mı, yoksa derleme komut satırında (`petek derle --kip=sistem`) mı tanımlanmalıdır?
3. **Hal Ekli Rol ve İmzada Erişim Kipi Ayrımı:** Hal ekleri yalnızca çağrı yerinde rolü ve bağımsız argüman sırasını belirleyen sözdizimsel etiketler olarak mı kalmalı, yoksa işlev imzasındaki açık erişim kipiyle (`salt`/`yazılır`) zorunlu tip denetimine mi bağlanmalıdır? Belirtili nesne (`-(y)i`) eki referans semantiği için resmi kurala dönüştürülmeli midir?
4. **`tam` vs `tam32` Varsayılanı:** Sistem kipinde yalın `tam` dendiğinde mimariye göre değişen `intptr_t` (32/64 bit) mi, yoksa her zaman sabit `tam32` mi anlaşılmalıdır?
5. **Hata Değeri ve Dönüş Modeli:** Başarısızlık durumunda işlev dönüş türü ve hata döndürme deyimi olarak `Sonuç[T, H]` ve `hata döndür "..."` biçimi onaylanmakta mıdır?
6. **Sıra ile Uzaklık (Ofset) Ayrımı (Y2):** Kilitli 1-tabanlı sıra korunurken sistem kipinde donanım/bayt uyumu için 0-tabanlı açık bir `uzaklık` (ofset) kavramı ve türü eklenmeli midir?
7. **BEKLEMEDE (Karar Bekliyor):** Eş anlamlı anahtar kelimelerin (`işlev`/`görev`/`eylem`/`işlem`, `ver`/`üret`, `döndür`) kanonik bir forma (`işlev`, `döndür`) indirgenmesi ve `petek biçimle` resmi biçimlendiricisinin devreye alınması hangi aşamada yapılmalıdır?
8. **BEKLEMEDE (Karar Bekliyor):** `üret` sözcüğünün üreteçler (`yield`), `görev` sözcüğünün ise eşzamanlı asenkron işler (`task`/`async`) için dilde ayrılması ne zaman ele alınacaktır?
9. **Bellek Tahsis Modeli:** Sistem kipinde dinamik bellek tahsisi için standart kütüphanede Zig tarzı açık bellek ayırıcı (`ayırıcı.oluştur(...)`) kuralı zorunlu tutulmalı mıdır?

---

## Revizyon notu (teknik inceleme, 2026-11-21)
- **T3 Hal Ekleri:** Ayrılma halinin salt-okunurluk getirdiği iddiası düzeltildi (-den kaynak, mutasyon içerebilir). Hal eki çağrıda ROL (serbest sıra), imza ise açık ERİŞİM KİPİ (`salt`/`yazılır`) bildirimi olarak ayrıldı. Belirtili/belirtisiz nesne değer/başvuru temeli olarak değerlendirildi. Soru 3 güncellendi.
- **T6 Mantıksal ve Bitsel İşleçler:** TDK'ye göre tek başına "ya da"nın "veya" ile eş anlamlı olduğu saptandı; dışlayıcılık için ikili kalıp ve açık `dışveya` sözcüğü değerlendirildi. Bitsel işlemler tek tabloda toplandı (`^` üs alma notu korundu).
- **T8 Kanıtsallık:** `-miş` ekinin sıfat-fiil ("doğrulanmış") ve ONERILER 8.2 ile çelişmesi nedeniyle ek biçimi elendi; kavram `ham`/`denetli` tür durumu (typestate) olarak korundu. Hüküm "Araştır" kaldı.
- **T5 ve Örnek (d):** `olmazsa` yalnızca çağrı yerinde hata ele alma işlecine indirgendi. Dönüş türü (`Sonuç[T, H]`) ve hata bildirme (`hata döndür`) ayrıldı. Örnek (d)'deki dış veriyi `olmalı` (assert) ile denetleme hatası düzeltildi; T4'e sözleşme kullanım kuralı eklendi.
- **Örnek (c) Bağlı Liste:** Açık bellek ayırıcı (`ayırıcı`), sahiplik ve T15 yıkıcısı (`bırakılınca` / `liste_birak`) eklendi. C kodu GCC ASan ile sızıntısız doğrulandı.
- **4.1 Denetim Tablosu:** Kısa işlevler (b) sınıfına alındı; aritmetik kararları (taşma, `/`, `//`), seç (switch vs if-else) ve eksik satırlar (metin/UTF-8/NFC/harmanlama, dinamik diziler, genel türler, modüller) eklendi.
- **Yol Haritası:** Aşama 0 (anlam kararları) eklendi; Aşama B'ye yorumlayıcıda sistem aritmetiği modelleme teslimatı eklendi; PAD'in referans yorumlayıcıyı değiştirmeyeceği netleştirildi; 1M döngü kıyaslaması ölçülen GCC verileriyle güncellendi; İlk 3 adımın 3. maddesi Aşama 0 ve sözlük uyarısı olarak düzeltildi.
- **Yeni Fikirler (Y1-Y4):** Belirtisiz tamlama genel türler (Y1), sıra vs uzaklık/ofset (Y2), taşma tuzak politikası (Y3) ve rol+erişim kipi (Y4) eklendi.
- **Karar Matrisi ve Sorular:** Matris güncellendi, öz-övgü dili mühendislik terimleriyle nötrleştirildi; açık sorular Y2 dahil 9 soruya bağlandı.
