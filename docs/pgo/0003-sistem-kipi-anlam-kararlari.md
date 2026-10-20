# PGÖ 0003: Sistem Kipinin Anlam Kararları

- **PGÖ Numarası:** 0003
- **Yazar(lar):** Murat Boy
- **Durum:** Kabul edildi (kararlar 2026-11-21); ertelenen sorular sırası gelince sorulacak.
- **Tür:** Semantik | Mimari
- **Hedef Sürüm:** 0.6.0+ (Aşama A) / 1.0.0+ (Sistem Kipi ve C Çıktısı)
- **Oluşturulma Tarihi:** 2026-11-21
- **Son Güncelleme:** 2026-11-21
- **Güncel kural notu (2026-12-01):** İndeksleme 0 tabanlıya geçti (`d[0]` ilk öğe, `d[-1]` son öğe, `uzaklık:` ile normal erişim negatif indeks dışında aynıdır). Bu belgedeki 1 tabanlı sıra ifadeleri (`d[1]` ilk öğe, `Sıra 0 olamaz.`, `dec` adımı vb.) tarihsel kayıttır; güncel kural `docs/DIL_TANIMI.md` §4.6 ve §10.14'tedir. Dilim de Python'daki gibi `d[a:b]` yazılır ve yarı açıktır (bitiş hariç); belgedeki `d[a .. b]` dilimleri tarihseldir.

---

## 1. Başlık ve Kısa Özet
Bu öneri; PGÖ 0002'de kabul edilen Türkçe-öncelikli sistem dili yol haritasının Aşama 0 adımını oluşturur. Aşama A'da (`ad: tür` bildirimi ve `petek denetle`) statik denetime ve C arka ucuna geçilmeden önce sistem kipinin temel anlam kararlarını (aritmetik, taşma, bölme, metin, diziler, hata modeli, bellek, sözleşmeler ve dönüş türü) 17 maddede seçenekleri, sektör karşılaştırmaları ve gerekçeli kararlarıyla tanımlar.

## 2. Durum
Kabul edildi (kararlar 2026-11-21); ertelenen sorular sırası gelince sorulacak. 2026-11-21 tarihli proje vizyonu, Öneriler 9 kararları ve teknik inceleme doğrultusunda sistem kipinin temel anlam kararları kesinleştirilmiş, sözdizimsel ayrıntılar (uzaklık, iletme, görünürlük, erişim kipi) ilgili geliştirme aşamalarına ertelenmiştir.

## 3. Gerekçe
Petek, dinamik bir eğitim dili prototipinden C/C++ sınıfında makineye yakın bir sistem diline evrilmektedir. C arka ucu ile Python yorumlayıcısı arasında diferansiyel testlerin tutarlı çalışabilmesi için ("tek anlam kaynağı" ilkesi), derleme ve çalışma anı semantiğinin baştan kesinleştirilmesi zorunludur.

---

## 4. Ayrıntılı Tasarım: Sistem Kipinin Anlam Kararları (K1 – K17)

### K1. Sayı Türleri, Karakter ve Değişmezler
- **(1) Soru:** Sabit genişlikli sayı, mantık, bayt, karakter ve boyut türleri nasıl adlandırılmalı; sistem kipinde türü yazılmamış tamsayı değişmezlerinin varsayılan türü ne olmalıdır?
- **(2) Seçenekler:** (A) `tam8..tam64`, `doğal8..doğal64`, `gerçek32/gerçek64`, `mantık`, `bayt` (= `doğal8`), `karakter` (Unicode skaler değer), `boyut` (`size_t`). Değişmezler `tam` (= `tam64`). (B) `harf` türü ve değişmez varsayılanı `tam32`. (C) Kısaltmalar: `i8..i64`, `u8..u64`, `f32/f64`, `bool`, `char`, `usize`.
- **(3) Karşılaştırma:** C (`int`, `uint32_t`, `size_t`, `char`), Rust (`i8..i64`, `u8..u64`, `f32/f64`, `bool`, `char`=4B UTF-32, `usize`), Zig (`i32`, `u8`, `f64`, `bool`, `usize`), Go (`int32`, `uint8`, `byte`, `rune`=int32), Python (`int`, `float`, `bool`, tek karakterlik `str`).
- **(4) Öneri ve Gerekçe:** Karakter türünün adı `karakter`'dir ("harf" değil); çünkü "5", "?" ve boşluk birer harf değildir, Unicode skaler değerleri eksiksiz temsil eden terim "karakter"dir. Türü yazılmamış tamsayı değişmezleri `tam` (yani `tam64`) türündedir; bu K2'deki yalın `tam` kararıyla tam tutarlıdır. `bayt` = `doğal8`, `boyut` = platform `size_t` karşılığıdır.
- **(5) Eğitim Kipine Etkisi:** Sıfır. Eğitim kipi dinamik `int`/`Decimal` kullanır; tür adları isteğe bağlıdır.
- **(6) Python Yorumlayıcısında Modelleme:** `calisma.py` içine sabit genişlik sınır denetleyicileri eklenir.
- **(7) C'ye İndirgeme:** `int8_t..int64_t`, `uint8_t..uint64_t`, `float`, `double`, `bool`, `uint8_t`, `uint32_t`, `size_t`.
- **(8) Gerekli Testler:** Taşma sınır testleri, `bayt`-`doğal8` özdeşliği, `karakter` Unicode aralık doğrulaması.
- **(9) Karar:** Karakter türü "karakter", tür yazılmamış tamsayı değişmezleri "tam" (= tam64) kabul edildi (2026-11-21).

### K2. Yalın `tam` / `doğal` / `gerçek`: Sabit mi, Platforma Bağlı mı?
- **(1) Soru:** Sistem kipinde genişlik belirtilmeyen yalın `tam`, `doğal` ve `gerçek` türleri ne anlama gelir?
- **(2) Seçenekler:** (A) Sabit 64 bit (`tam` = `tam64`, `doğal` = `doğal64`, `gerçek` = `gerçek64`). (B) Platform işaretçi genişliği (`tam` = `isize`, `doğal` = `usize`). (C) Yalın adlar sistem kipinde yasaklanır; açık genişlik zorunlu tutulur.
- **(3) Karşılaştırma:** C (`int` en az 16 bit, platforma göre 32/64; taşınabilirlik tuzağı), Rust (`i32` varsayılan; `isize`/`usize` ayrıdır), Zig (`isize`/`usize` ayrı, yalın `int` yok), Go (`int` mimariye göre 32/64 bit), Python (sonsuz tamsayı).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Eğitim kipindeki sayı sezgisini korur, modern donanımda taşmayı geciktirir ve mimariler arası veri yapısı boyutu sapmasını engeller. Bellek ve adresleme için açık `boyut` türü bulunduğundan `tam`'ın platforma göre değişmesine gerek yoktur.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde `tam(x)` Python `int` döndürür.
- **(6) Python Yorumlayıcısında Modelleme:** 64-bit işaretli/işaretsiz aralık sınır denetimi uygulanır.
- **(7) C'ye İndirgeme:** `int64_t`, `uint64_t`, `double`.
- **(8) Gerekli Testler:** Farklı mimarilerde `tam` boyutunun 8 bayt olduğunun doğrulanması.
- **(9) Karar:** Seçenek A kabul edildi; tam=tam64, doğal=doğal64, gerçek=gerçek64 sabit 64-bit genişliktedir (2026-11-21).

### K3. Tamsayı Taşması (Overflow)
- **(1) Soru:** Sabit genişlikli tamsayı işlemlerinde taşma durumunda davranış ne olmalı; sarmal ve doygun aritmetik nasıl ifade edilmelidir?
- **(2) Seçenekler:** (A) Her zaman tuzak (trap / abort); hata ayıklama ve sürüm derlemesinde aynıdır. Sarmal ve doygun aritmetik açık işlevlerle (`sarmal_topla`, `doygun_topla`) yapılır. (B) Hata ayıklamada tuzak, sürümde sessiz sarmal (Rust modeli). (C) İşleç sembolleri (`+~`, `+|`).
- **(3) Karşılaştırma:** C/C++ (işaretli taşma Tanımsız Davranış - UB; açıkların ana kaynağı), Rust (debug'da panik, release'de sarmal; `wrapping_add`), Zig (ReleaseFast'te UB, Debug/ReleaseSafe'te panik; `+%`, `+|`), Go (sessiz sarmal), Python (otomatik büyük tamsayıya büyüme).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. PGÖ 0002 Y3 kararıdır. Güvenlik açıkları sürüm modunda oluştuğundan sürümde de tuzak tetiklenmelidir. Açık işlevler (`sarmal_topla(a, b)` veya UFCS `a.sarmal_topla(b)`) işleç gürültüsünü önler.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde sayılar sonsuz duyarlıklı olduğundan taşmaz.
- **(6) Python Yorumlayıcısında Modelleme:** İşlem sınırları aştığında `TasmaHatasi` fırlatılır.
- **(7) C'ye İndirgeme:** GCC/Clang `__builtin_add_overflow(a, b, &res) ? abort() : res`.
- **(8) Gerekli Testler:** `tam32` üst sınırına +1 ekleme, en küçük negatifin -1 ile çarpımı, sarmal/doygun testleri.
- **(9) Karar:** Seçenek A kabul edildi; her zaman tuzak, sarmal ve doygun aritmetik açık işlevlerle (teknik inceleme, 2026-11-21).

### K4. Bölme ve Kalan (`/`, `//`, `%`)
- **(1) Soru:** Tam sayılarda `/` ne döndürmelidir; `//` ve `%` iki kipte nasıl davranmalıdır; sıfıra kesen bölme nasıl sağlanır?
- **(2) Seçenekler:** (A) `/` sistem kipinde de her zaman gerçek sayı verir (`5 / 2 == 2.5`). `//` ve `%` iki kipte de tabana yuvarlar (`(-7) // 2 == -4`, `(-7) % 2 == 1`, `-1 % 8 == 7`). Sıfıra kesen işlem için açık yerleşikler (`kes_böl`, `kes_kalan`) sunulur. (B) C gibi `//` ve `%` sıfıra keser. (C) `/` tam sayılarda tam bölme yapar.
- **(3) Karşılaştırma:** C/C++ (`/` sıfıra keser, `%` bölünenin işaretini alır; `-1 % 8 == -1` klasik hata kaynağı), Rust (`/` tam bölme sıfıra keser), Python (`/` daima `float`, `//` ve `%` tabana yuvarlar: `-1 % 8 == 7`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Aynı kod kip değişince farklı sonuç vermemelidir (`5 / 2 == 2.5` korunur). Tabana yuvarlanan kalan, halka tampon ve karma tablolarında matematiksel olarak güvenlidir; C'deki `-1 % 8 == -1` klasik bir güvenlik tuzağıdır. C'ye indirgemede küçük bir satır içi yardımcı yeterlidir (işaret farkı ve kalan varsa düzeltme yapar, maliyeti birkaç komuttur). Donanım `idiv` semantiğine (sıfıra kesme) ihtiyaç duyan sistem kodu için açık adlı `kes_böl(a, b)` ve `kes_kalan(a, b)` yerleşikleri sunulur; donanım düzeyinde açık ve kafa karıştırmayan bir adlandırmadır.
- **(5) Eğitim Kipine Etkisi:** Sıfır; iki kipte de tam uyum sağlanır, anlamsal sapma ortadan kalkar.
- **(6) Python Yorumlayıcısında Modelleme:** Python'un doğal `//` ve `%` işlemleri kullanılır; `kes_böl(a, b)` için `int(a / b)`, `kes_kalan(a, b)` için `a - int(a / b) * b` uygulanır.
- **(7) C'ye İndirgeme:** `/` gerçek sayı bölmesi (`double`). `//` ve `%` satır içi yardımcı işlevle tabana yuvarlanır; `kes_böl` ve `kes_kalan` doğrudan C `/` ve `%` donanım komutlarına indirgenir.
- **(8) Gerekli Testler:** `(-7) // 2 == -4`, `(-7) % 2 == 1`, `-1 % 8 == 7`, `kes_böl(-7, 2) == -3`, `kes_kalan(-7, 2) == -1`, sıfıra bölme tuzağı.
- **(9) Karar:** `/` daima gerçek sayı verir; `//` ve `%` iki kipte de tabana yuvarlar; sıfıra kesen işlemler için `kes_böl`/`kes_kalan` yerleşikleri sunulur (teknik inceleme, 2026-11-21).

### K5. Decimal ve Ondalık Sayılar
- **(1) Soru:** Sistem kipinde keyfi duyarlıklı `Decimal` türü desteklenmeli midir; ondalık değişmezlerin varsayılan türü ne olmalı ve gerçek sayı karşılaştırmaları nasıl denetlenmelidir?
- **(2) Seçenekler:** (A) `Decimal` sistem kipinde çekirdekten çıkarılır, standart kütüphaneye (`kullan "ondalık"`) devredilir. Değişmezler (`3.14`) varsayılan olarak `gerçek64` olur. Gerçek sayılar `==` veya `!=` ile karşılaştırıldığında denetleyici uyarı verir ve `yakın_mı(a, b, tolerans)` yerleşiğini önerir. (B) `Decimal` çekirdekte kalır. (C) `==` doğrudan derleme hatası olur.
- **(3) Karşılaştırma:** C, C++, Rust, Zig, Go (çekirdekte donanımsal IEEE 754; doğrudan `==` kayan nokta tuzağıdır), Python (`float` donanımsal, `math.isclose()`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Sistem programlama doğrudan donanım FPU komutlarıyla çalışmalıdır. `Decimal`'in dinamik bellek ve yazılımsal yavaşlığı sistem düzeyinde kabul edilemez. Kayan noktalı sayıların hassasiyet kaybı nedeniyle `==` ve `!=` ile doğrudan eşitlik sorgulanması tehlikelidir; denetleyicinin uyarı verip `yakın_mı()` önermesi hataları kaynağında önler.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipi `0.1 + 0.2 == 0.3` doğruluğu için varsayılan `Decimal` kullanır.
- **(6) Python Yorumlayıcısında Modelleme:** Sistem kipinde ondalık değişmezler Python `float` nesnesine bağlanır; statik denetçi gerçek sayı `==` kontrolünde uyarı üretir.
- **(7) C'ye İndirgeme:** `double` (gerçek64) veya `float` (gerçek32). `yakın_mı(a, b, eps)` -> `fabs(a - b) <= eps`.
- **(8) Gerekli Testler:** IEEE 754 duyarlık sınırları, `Decimal` nesnesinin sistem kipinde derleme hatası vermesi, `==` karşılaştırmasında uyarı üretimi.
- **(9) Karar:** Seçenek A kabul edildi; Decimal kütüphaneye, gerçek64 varsayılan; ==/!= karşılaştırmasında denetleyici uyarısı ve yakın_mı() önerisi (teknik inceleme, 2026-11-21).

### K6. Metin (Kodlama, İndeksleme ve Türkçe)
- **(1) Soru:** Sistem kipinde metin bellekte nasıl saklanmalı; `uzunluk(m)` ve `m[i]` gibi belirsiz işlemler nasıl ele alınmalıdır?
- **(2) Seçenekler:** (A) Sistem kipinde belirsiz `uzunluk(m)` ve `m[i]` DERLEME HATASI olur. Açık API'ler zorunludur: `m.bayt_sayısı()`, `m.baytlar()` (kesit bayt; 1-tabanlı sıra), `m.karakter_sayısı()`, `m.karakterler()` (karakter yineleyicisi). Bellekte UTF-8, kaynakta NFC; Türkçe harmanlama standart kütüphanededir. (B) `uzunluk(m)` sessizce bayt sayısı döner. (C) `m[i]` daima O(n) kod noktası arar.
- **(3) Karşılaştırma:** Rust (`str` üzerinde tamsayı indeksleme `s[i]` derleme hatasıdır; açık `.len()` bayttır, `.chars()` kod noktasıdır), Zig (`[]const u8` bayt dilimidir), Go (`len(s)` bayt, for-range rune döner), Python (PEP 393 kod noktası).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Türkçe harflerin (ş, ğ, ı, ö, ü, ç) her biri UTF-8'de 2 bayt yer tutar. `uzunluk("çiçek")` eğitim kipinde 5 iken sistem kipinde sessizce 7 dönerse bu feci bir tuzaktır; belirsiz işlemi derleme anında yasaklamak, anlamı sessizce değiştirmekten çok daha güvenlidir. Denetleyici "bayt mı karakter mi?" diye sorar ve açık API'leri (`m.bayt_sayısı()` / `m.karakter_sayısı()`) önerir. O(1) tampon erişimi `m.baytlar()` ile sağlanır.
- **(5) Eğitim Kipine Etkisi:** Sıfır. Eğitim kipi 1-tabanlı sezgisel karakter erişimini (`uzunluk(m)` karakter sayısı, `m[1]` ilk karakter) sürdürür.
- **(6) Python Yorumlayıcısında Modelleme:** Sistem kipinde metin üzerinde `uzunluk(m)` veya `m[i]` çağrıldığında statik denetleyici açık hata verir.
- **(7) C'ye İndirgeme:** `typedef struct { const uint8_t *veri; size_t bayt_sayisi; } Metin;`. `baytlar()` doğrudan işaretçi döner.
- **(8) Gerekli Testler:** Sistem kipinde `uzunluk(m)` ve `m[i]`'nin derleme hatası vermesi; `m.bayt_sayısı()`, `m.karakter_sayısı()`, `m.baytlar()` ve `m.karakterler()` testleri.
- **(9) Karar:** Belirsiz uzunluk(m) ve m[i] derleme hatası; açık bayt ve karakter API'leri zorunlu (teknik inceleme, 2026-11-21).

### K7. Diziler ve Kesitler (Sıra ve Uzaklık)
- **(1) Soru:** Sabit boyutlu dizi, dinamik dizi ve kesit türleri nasıl adlandırılır; sınır denetimi nasıldır ve 1-tabanlı sıra ile 0-tabanlı uzaklık (ofset) nasıl ayrılır?
- **(2) Seçenekler:** (A) Sabit dizi `N T` (örn. `8 bayt`), dinamik dizi `T dizisi`, kesit `kesit T`. Sınır denetimi daima açıktır. Dilde "liste" türü yoktur (eğitim kipinde `tür()` de "dizi" der). 0-tabanlı uzaklık yazımı Aşama D/E'de kararlaştırılır. (B) Dinamik yapıya `T listesi` denmesi. (C) Sistem kipinde dizilerin 0-tabanlı olması.
- **(3) Karşılaştırma:** C (0-tabanlı ham işaretçi, sınır denetimi yok), Rust (`[T; N]`, `Vec<T>`, `&[T]`), Zig (`[N]T`, `[]T`), Go (`[N]T`, `[]T`), Python (dinamik `list`).
- **(4) Öneri ve Gerekçe:** Tür adları kesinleşmiştir: sabit dizi `N T` (örn. `8 bayt`), dinamik dizi `T dizisi` (eğitim kipindeki `tür()` yerleşiği de "dizi" döndürdüğünden ad birliği sağlanmıştır; "liste" türü yoktur), görünüm ise `kesit T`'dir. 1-tabanlı sıra (`dizi[1]`) ve sınır denetimi korunur. Donanım tamponlarında 0-tabanlı uzaklık (ofset) yazımı Aşama D/E'ye ertelenmiştir (mevcut teknik eğilim: `dizi[uzaklık: n]`).
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipindeki dinamik dizi semantiği aynen sürer.
- **(6) Python Yorumlayıcısında Modelleme:** Sabit dizi ve kesit türleri için sınır denetimli sarmalayıcı sınıflar kullanılır.
- **(7) C'ye İndirgeme:** `N T` -> `T dizi[N]`; `T dizisi` -> `struct { T *veri; size_t uzunluk; size_t kapasite; }`; `kesit T` -> `struct { T *veri; size_t uzunluk; }`.
- **(8) Gerekli Testler:** Sabit dizi sınır aşımı tuzağı, `T dizisi` dinamik büyüme testleri, `kesit T` dilimleme testleri.
- **(9) Karar:** Tür adları kabul edildi (sabit N T, T dizisi, kesit T; liste türü yok); uzaklık yazımı ertelendi (Aşama D/E, eğilim: dizi[uzaklık: n]).

### K8. Genel Türlerin (Generics) Yazımı
- **(1) Soru:** Genel türler (generics) Türkçenin yapısına uygun olarak nasıl yazılmalı; kullanıcı tanımlı genel kalıplar desteklenmeli midir?
- **(2) Seçenekler:** (A) Kanonik kural: Tek düzeyli dizi tamlamayla yazılır (`tam32 dizisi`). Çok parametreli (`sözlük[metin, tam32]`) ve iç içe (`dizi[dizi[gerçek64]]`) türler köşeli parantezle yazılır. `dizi[tam32]` kabul edilir ama denetleyici "tam32 dizisi yaz" notu verir. Kalıp tanımı: `kalıp Kutu[T]`. (B) Yalnızca tamlama. (C) Yalnızca köşeli ayraç.
- **(3) Karşılaştırma:** Rust (`Vec<i32>`, `HashMap<K, V>`), C++ (`vector<int>`), Zig (`comptime T: type`), Go (`Kutu[T]`), Python (`list[int]`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Türkçede "tam32 dizisi" son derece doğaldır; ancak iç içe yapılarda ("tam32 dizisi dizisi") dilbilgisi bozulduğundan ve çok parametreli yapılarda (`sözlük[metin, tam32]`) tamlama yetersiz kaldığından köşeli parantez kanonik yedektir. Genel kalıplar `kalıp Kutu[T]: ... son` biçiminde tanımlanır ve C'ye monomorflaştırılarak indirgenir.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde diziler ve sözlükler dinamik ve serbest türdedir.
- **(6) Python Yorumlayıcısında Modelleme:** `TurMeta` nesnesi üzerinden parametrik tür doğrulaması yapılır.
- **(7) C'ye İndirgeme:** Monomorflaştırma ile somut C yapıları: `Tam32Dizisi`, `Kutu_Tam32`.
- **(8) Gerekli Testler:** `tam32 dizisi` ile `dizi[tam32]` eşliği, iç içe tür ayrıştırma, genel kalıp monomorflaştırma testleri.
- **(9) Karar:** Tamlama + köşeli yedek kuralı kabul edildi (2026-11-21).

### K9. Boş Değer (Yokluk Semantiği)
- **(1) Soru:** Sistem kipinde `boş` (null) değeri serbestçe her türe atanabilir mi; değer yokluğu nasıl modellenir?
- **(2) Seçenekler:** (A) Çıplak `boş` türe atanamaz (null işaretçi yasak). Yokluk yalnızca `belki T` türüyle sarılır. Değere erişirken `boşsa` işleci kullanılır (Öneriler 9.2). (B) C/Go gibi her gösterici serbestçe `boş` olabilir. (C) `boş` yerine türlerin sıfır değerleri kullanılır.
- **(3) Karşılaştırma:** Rust (`Option<T>`, çıplak null yok), Zig (`?T`, `orelse`), Go (çıplak `nil` var), C/C++ (`NULL`/`nullptr`, bellek faciaları), Python (`None` serbesttir).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Null işaretçi hatalarını baştan önler. Değişken `belki T` olarak bildirilmemişse asla boş olamaz. `belki T` C'ye sıfır maliyetle (nullable pointer optimizasyonu) indirgenir; değer yokluğunda güvenli varsayılan `boşsa` işleciyle verilir.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde dinamik değişkenlere serbestçe `boş` atanabilir.
- **(6) Python Yorumlayıcısında Modelleme:** `Belki` sarmalayıcısı; çıplak türe `None` atanınca `TurHatasi` verilir.
- **(7) C'ye İndirgeme:** İşaretçide doğrudan `T*` (NULL yokluğu temsil eder); değerde `struct { bool var_mi; T deger; }`.
- **(8) Gerekli Testler:** Çıplak türe `boş` atanmasının derleme anında reddedilmesi, `boşsa` kısa devre testi.
- **(9) Karar:** Seçenek A kabul edildi; çıplak boş yasak, belki T ve boşsa zorunlu (teknik inceleme, 2026-11-21).

### K10. Hata Modeli (Başarısızlık Semantiği)
- **(1) Soru:** Sistem kipinde işlev başarısızlıkları nasıl temsil edilmeli; istisnalar (`dene/yakala`) yasaklanmalı mı; hata yukarı nasıl iletilmelidir?
- **(2) Seçenekler:** (A) `dene/yakala` yasaktır. Başarısız olabilen işlevler `Sonuç[T, H]` döner. Hata `hata döndür e` ile üretilir. Çağrıda `olmazsa` ile ele alınır. Yukarı iletme yazımı Aşama D'de kararlaştırılır. (B) C gibi tamsayı hata kodu döndürülür. (C) İstisnalar serbest bırakılır.
- **(3) Karşılaştırma:** Rust (`Result<T, E>`, `?` işleci), Zig (`!T`, `try`), Go (`(T, error)` çoklu dönüş), C (dönüş kodu + `errno`), Python (`try/except/finally` istisna motoru).
- **(4) Öneri ve Gerekçe:** Temel model kabul edildi: `dene/yakala` sistem kipinde yasaktır; hata bir değerdir ve `Sonuç[T, H]` döner; çağıran `olmazsa` ile hatayı ele almak zorundadır. Hatayı çağıran işleve erken iletme yazımı Aşama D'ye ertelenmiştir. Teknik eğilim `veri = dosya_oku(yol) olmazsa döndür` biçimidir; gerekçesi: dilde zaten var olan sözcükleri kullanır, yabancı simgeler (`!`, `?`) sokmaz ve tek bir hata ele alma işleci (`olmazsa`) bırakır.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde `dene/yakala` dinamik hataları yakalamayı sürdürür.
- **(6) Python Yorumlayıcısında Modelleme:** `Sonuc` sınıfı; denetlenmeyen hatalar kapsam sonunda uyarı basar.
- **(7) C'ye İndirgeme:** `typedef struct { bool basarili; union { T deger; H hata; }; } Sonuc_T_H;`.
- **(8) Gerekli Testler:** `olmazsa` ile yakalama, `hata döndür` kontrol akışı testleri.
- **(9) Karar:** Hata modeli (Sonuç[T, H], dene/yakala yasak) kabul edildi; yukarı iletme yazımı ertelendi (Aşama D, eğilim: "olmazsa döndür").

### K11. Sözleşmeler (Contracts - `olmalı`)
- **(1) Soru:** `olmalı` deyimi nerelerde kullanılabilir; hata ayıklama ve sürüm derlemesinde nasıl davranır?
- **(2) Seçenekler:** (A) Sözleşmeler varsayılan olarak HER derlemede (sürüm dahil) denetlenir ve ihlalinde tuzak (`abort()`) oluşturur. Açık bir derleme bayrağıyla (`--sozlesmesiz`) tamamen kaldırılabilir. Hiçbir zaman derleyici varsayımına (`__builtin_unreachable`) çevrilmez. (B) Sürüm derlemesinde derleyici varsayımına dönüştürülür. (C) Sürüm derlemesinde sessizce kaldırılır.
- **(3) Karşılaştırma:** C (`assert` NDEBUG ile kalkar), C++26 (Contracts ihlali UB olabilir), Ada/SPARK (kanıtlanabilir sözleşmeler), Rust (`assert!` sürümde de çalışır, `debug_assert!` kalkar), Zig (`@setRuntimeSafety`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Sözleşmeyi derleyici varsayımına dönüştürmek, bir sözleşme ihlalini anında Tanımsız Davranışa (UB) ve sömürülebilir güvenlik açığına çevirir. K3'teki "sürümde de güvenli" ilkesi gereği `olmalı` deyimi sürümde de varsayılan olarak denetlenmelidir. Azami hız gereken durumlarda açık bir derleme bayrağıyla tamamen koddan çıkarılabilir, ancak asla UB üretilmez. Dış girdi denetimi için kullanılamaz (`hata döndür` zorunludur).
- **(5) Eğitim Kipine Etkisi:** Eğitim kipinde `olmalı` deyimi `doğrula()` gibi çalışır; yanlışsa `DogrulamaHatasi` verir.
- **(6) Python Yorumlayıcısında Modelleme:** Koşul yanlış ise `SozlesmeHatasi` üretilir.
- **(7) C'ye İndirgeme:** `if (!(kosul)) abort()`; bayrakla kaldırma durumunda boş satır (kod üretilmez); asla `__builtin_unreachable()` üretilmez.
- **(8) Gerekli Testler:** Ön koşul ihlalinde durma, sürüm derlemesinde denetimin çalıştığı testi, bayrakla kodun elendiği testi.
- **(9) Karar:** Sözleşmeler her derlemede denetlenir; bayrakla kaldırılabilir; asla derleyici varsayımına çevrilmez (teknik inceleme, 2026-11-21).

### K12. Modüller ve Görünürlük
- **(1) Soru:** Sistem kipinde modül içe aktarımı nasıl sınırlandırılmalı; sembollerin dışa açıklığı (görünürlük) nasıl belirtilmelidir?
- **(2) Seçenekler:** (A) `kullan "modul" olarak m` zorunludur (genel alana dökme yasaktır). Görünürlük sözcüğü Aşama D'de kararlaştırılır. (B) Go tarzı büyük harf kuralı. (C) Her şey varsayılan açık.
- **(3) Karşılaştırma:** Rust (`pub`, varsayılan özel), Zig (`pub fn`), Go (büyük harf açık), C (her şey global), Python (`_` teamülü).
- **(4) Öneri ve Gerekçe:** Modül yalıtım kuralı kabul edildi: Sistem kipinde ad çakışmalarını önlemek için `kullan ... olarak` zorunludur, genel kapsama ad dökülemez. Dışa açıklık sözcüğü Aşama D'ye ertelenmiştir. Mevcut eğilim: `açık` anahtar sözcüğüdür ve mutlaka **bağlamsal** olmalıdır; çünkü "açık" Türkçede sıkça kullanılan bir değişken adıdır (`açık: mantık = doğru`).
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde `kullan "modul"` adları genel alana dökmeyi sürdürür.
- **(6) Python Yorumlayıcısında Modelleme:** Modül yüklenirken yetkisiz erişimde `ErisimHatasi` verilir.
- **(7) C'ye İndirgeme:** Gizli semboller `static`, açık semboller başlık (`.h`) dosyasına yazılır.
- **(8) Gerekli Testler:** Modülü `olarak`sız aktarma girişiminin derleme hatası olması, gizli fonksiyona dışarıdan erişim engeli.
- **(9) Karar:** Modül yalıtımı kuralı kabul edildi; görünürlük sözcüğü ertelendi (Aşama D, eğilim: bağlamsal "açık").

### K13. Erişim Kipleri ve Hal Ekleri (T3 / Y4)
- **(1) Soru:** İşlev imzalarında parametrelerin değiştirilebilirlik izni hangi sözcüklerle belirtilmeli; çağrıdaki hal ekleriyle nasıl denetlenmelidir?
- **(2) Seçenekler:** (A) Çağrıda hal eki veri akış rolünü kurar (`kaynaktan:` -den, `hedefe:` -e). İmzada erişim kipi sözcükleri Aşama E'de kararlaştırılır. (B) Hal eki tek başına erişim kipini belirler. (C) Hal eklerinden bağımsız C tarzı `const`.
- **(3) Karşılaştırma:** C (`const T*`), Rust (`&T` sabit vs `&mut T` değişebilir; varsayılan sabittir), Zig (`const` işaretçi), C++ (`const&`).
- **(4) Öneri ve Gerekçe:** Hal eki semantiği kabul edildi: "-den" ayrılma hali mutasyon anlamına da gelebileceğinden salt okunurluk güvencesi vermez; hal eki anlamsal veri akış rolünü kurar. Güvenlik ise imzadaki erişim kipiyle sağlanır. Sözcük seçimi Aşama E'ye ertelenmiştir. Teknik eğilim: Rust'taki gibi varsayılanın salt okunur olması, YALNIZCA değiştirilebilir olanın işaretlenmesidir (sözcük: `değişir` veya `yazılır`).
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde Python referans semantiği geçerlidir.
- **(6) Python Yorumlayıcısında Modelleme:** Değiştirilemez parametreye atama yapıldığında `DegistirilemezlikHatasi` verilir.
- **(7) C'ye İndirgeme:** Salt parametreler `const T*`, değişir parametreler `T* restrict`.
- **(8) Gerekli Testler:** Değiştirilemez tampona yazma girişiminin derleme hatası olması, rol etiketi doğrulama testleri.
- **(9) Karar:** Hal eki semantiği kabul edildi; erişim kipi sözcükleri ertelendi (Aşama E, eğilim: varsayılan salt, işaretli "değişir" ya da "yazılır").

### K14. Bellek Modeli (Yığın, Öbek ve RAII)
- **(1) Soru:** Sistem kipinde bellek yönetimi nasıl olmalı; dinamik öbek tahsisi ve belirlenimci kaynak temizliği nasıl modellenmelidir?
- **(2) Seçenekler:** (A) Yığın (stack) varsayılandır. Dinamik öbek için otomatik çöp toplayıcı (GC) yoktur; standart kütüphane açık bellek ayırıcı (`ayırıcı`) kullanır. Kaynak ömrü `süresince` bloğu (RAII) veya kalıp yıkıcısı `işlem bırakılınca()` ile deterministik sonlandırılır. (B) Referans sayıcı (ARC). (C) Manuel `malloc`/`free`.
- **(3) Karşılaştırma:** C (manuel bellek), C++ (RAII, akıllı işaretçiler), Rust (sahiplik, RAII), Zig (açık `Allocator`, `defer`), Go (çöp toplayıcı - GC).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Ayrıntısı Aşama E'de olgunlaştırılmak üzere, sistem kipi sıfır gizli çalışma zamanı maliyetini hedefler. Zig tarzı açık `ayırıcı` tahsisatın nerede yapıldığını görünür kılar. `bırakılınca` metodu kapsamdan çıkan nesneleri deterministik serbest bırakır.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Eğitim kipinde Python bellek yöneticisi ve GC şeffafça çalışır.
- **(6) Python Yorumlayıcısında Modelleme:** `Ayirici` taklit sınıfı tahsis edilen baytları izler; sızıntıda uyarı basar.
- **(7) C'ye İndirgeme:** `Ayirici` fonksiyon işaretçileri yapısı; GCC cleanup niteliği veya yapısal blok sonu temizliği.
- **(8) Gerekli Testler:** Kapsam çıkışında `bırakılınca` çağrısı, bellek sızıntısı olmaması (ASan testi).
- **(9) Karar:** Seçenek A kabul edildi; yığın varsayılan, açık ayırıcı, RAII (teknik inceleme, 2026-11-21).

### K15. Kip Bildirimi ve Birlikte Çalışabilirlik
- **(1) Soru:** Dil kipi nasıl bildirilmeli; kapsamı dosya başına mı olmalı ve farklı kipteki modüller birbirini çağırabilir mi?
- **(2) Seçenekler:** (A) Dosya başında yorum satırı pragması `# kip: sistem` (veya `# kip: eğitim`). Bildirilmeyen dosyalar varsayılan `eğitim` kipindedir. Sistem modülleri eğitim kodunu doğrudan çağıramaz; eğitim kodu sistem modüllerini güvenli sarmalayıcıyla çağırabilir. (B) Sert anahtar kelime `kip sistem:` bloğu. (C) Dosya uzantısıyla ayrım (`.sbal`).
- **(3) Karşılaştırma:** Rust (`Cargo.toml` edition), Python (`from __future__ import ...`), Zig (`comptime` ayrımı), C/C++ (`extern "C"`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Dosya uzantısını `.bal` olarak korumak kilitli karardır. `# kip: sistem` pragması mevcut araçları ve editörleri bozmaz. Dosya düzeyinde yalıtım kuralları netleştirir.
- **(5) Eğitim Kipine Etkisi:** Sıfır. Mevcut hiçbir dosya bozulmaz; varsayılan eğitimdir.
- **(6) Python Yorumlayıcısında Modelleme:** `belirtec.py` dosya başındaki pragmayı okuyarak ayrıştırıcı ve denetleyiciye iletir.
- **(7) C'ye İndirgeme:** Sistem kipi dosyaları C'ye derlenir; eğitim dosyaları C derlemesinde açık hata ile reddedilir.
- **(8) Gerekli Testler:** Sistem kipinde yasaklı bir yapının eğitim kipinde çalışıp sistem kipinde reddedildiğini doğrulayan testler.
- **(9) Karar:** Seçenek A kabul edildi; dosya başında # kip: sistem pragması (2026-11-21).

### K16. Sistem Kipinde Yasaklar ve Kısıtlar Listesi
- **(1) Soru:** Sistem kipine geçildiğinde kesin olarak yasaklanacak dinamik dil özellikleri nelerdir?
- **(2) Seçenekler:** (A) Aşağıdaki dinamik özellikler sistem kipinde derleme hatasıdır: (1) Türsüz değişken tanımı (tür çıkarımı yapılamıyorsa), (2) `Decimal` değişmezleri, (3) `kullan ...` deyiminde `olarak` bulunmaması, (4) `dene/yakala` istisna blokları, (5) Dinamik sözlükte `.` ile alan erişimi, (6) Serbest `boş` kullanımı (`belki` dışında). *Kapsam dışı:* `arı`, `kuyruk` ve `görev` eşzamanlılığı proje kararıyla BEKLEMEDEDİR ve sistem kipinde şimdilik kapsam dışıdır. (B) Kısıtlar yalnızca derleme uyarısı olsun.
- **(3) Karşılaştırma:** Rust/Zig (statik tür zorunluluğu, istisnasızlık, tam belirlenimcilik), C (statik tür ama zayıf tür güvenliği), Go (statik tür, GC var).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Bu yasaklar olmadan C düzeyinde sıfır maliyetli ve güvenli ikili üretmek imkansızdır. Kısıtlar kesin ve tavizsiz olmalıdır.
- **(5) Eğitim Kipine Etkisi:** Yoktur. Bu yasakların hiçbiri eğitim kipinde geçerli değildir.
- **(6) Python Yorumlayıcısında Modelleme:** Statik denetim aşamasında bu AST düğümleri tespit edildiğinde `SistemKipiHatasi` verilir.
- **(7) C'ye İndirgeme:** Karşılığı olmayan dinamik yapıların C üretecine ulaşması engellenir.
- **(8) Gerekli Testler:** Yasaklanan her dinamik özelliğin sistem kipinde açık Türkçe hata iletisiyle reddedildiğinin testi.
- **(9) Karar:** Seçenek A kabul edildi; dinamik özellikler yasak, eşzamanlılık kapsam dışı (teknik inceleme, 2026-11-21).

### K17. İşlev Dönüş Türü Yazımı (`döndürür`)
- **(1) Soru:** İşlevlerin dönüş türü imzada nasıl belirtilmeli; ifade gövdeli işlevlerde nasıl yazılmalıdır?
- **(2) Seçenekler:** (A) `işlev topla(...) tam32 döndürür:` ("döndürür" bağlamsal anahtar kelime, ASCII ikizi "dondurur"; ifade gövdesi: `işlev kare(x: tam32) tam32 döndürür = x ^ 2`). (B) Ok simgesi: `-> tam32`. (C) İki nokta üst üste: `: tam32`.
- **(3) Karşılaştırma:** Rust (`fn f() -> i32`), Go (`func f() int`), Python (`def f() -> int:`), Zig (`fn f() i32`), C (`int f()`).
- **(4) Öneri ve Gerekçe:** Seçenek A kabul edildi. Öneri 5.6 gereğince `->` simgesi Petek'te yalnızca veri akışı / boru hattı için ayrılmıştır; dönüş türünde `->` kullanılması anlamsal çakışma yaratır. `döndürür`, parametre listesinden sonra gelen bağlamsal bir anahtar kelimedir (diğer konumlarda değişken adı olarak serbesttir; ASCII ikizi `dondurur`). İfade gövdeli işlevlerle (`işlev kare(x: tam32) tam32 döndürür = x ^ 2`) tam uyumludur.
- **(5) Eğitim Kipine Etkisi:** İsteğe bağlıdır; eğitim kipinde yazılırsa çalışma anında yok sayılır.
- **(6) Python Yorumlayıcısında Modelleme:** Ayrıştırıcı parametre parantezinden sonraki bağlamsal `döndürür` belirtecini okur ve AST'de `donus_turu` alanına kaydeder.
- **(7) C'ye İndirgeme:** C fonksiyonunun dönüş türü olarak yazılır: `int32_t topla(int32_t a, int32_t b)`.
- **(8) Gerekli Testler:** Blok ve ifade gövdeli dönüş türü ayrıştırma testleri, ASCII `dondurur` desteği, dönüş türünde `->` kullanımının derleme hatası vermesi.
- **(9) Karar:** "döndürür" bağlamsal anahtar kelimesi kabul edildi; "->" kullanılmaz (2026-11-21).

---

## 5. Aşama A Kapsam Önerisi

### 5.1 İlk Sürümde Desteklenecek Tür Bildirimleri (`ad: tür`)
Aşama A'da sözdizimi ayrıştırıcıya eklenecek ve `petek denetle` tarafından doğrulanacak asgari tür kümesi:
1. **Temel Tamsayılar:** `tam8`, `tam16`, `tam32`, `tam64` ve `doğal8`, `doğal16`, `doğal32`, `doğal64`. Yalın `tam` (= `tam64`), `doğal` (= `doğal64`).
2. **Kayan Nokta ve Mantık:** `gerçek32`, `gerçek64`, yalın `gerçek` (= `gerçek64`), `mantık`, `bayt` (= `doğal8`), `boyut` (`size_t`).
3. **Metin ve Karakter:** `metin`, `karakter` (Unicode skaler değer; `harf` değil).
4. **Eğitim Kipi Türleri ve Dinamik Kaçış:** `sayı` (eğitim kipinin genel sayı türü), `herhangi` (açık dinamik tür).
5. **Bileşik ve Sarmalayıcı Türler:** `belki T` (örn. `belki tam32`), sabit dizi `N T` (örn. `8 bayt`), dinamik dizi `T dizisi` (örn. `tam32 dizisi`; `dizi[tam32]` kabul edilir ancak tamlama önerilir; "liste" türü yoktur), kesit `kesit T` (örn. `kesit bayt`).
6. **İşlev Dönüş Türü:** `döndürür` bağlamsal anahtar kelimesi (örn. `işlev topla(a: tam32, b: tam32) tam32 döndürür:`). İfade gövdeli biçim: `işlev kare(x: tam32) tam32 döndürür = x ^ 2`. `->` KULLANILMAZ (Öneri 5.6 gereği yalnızca akış içindir).
7. **Bağlamsallık İlkesi:** Tür adları bağlamsaldır (`metin`, `sayı`, `karakter`, `dizi`, `tam`, `doğal`, `gerçek`, `herhangi` vb.). `metin()`, `sayı()` gibi mevcut yerleşik işlevler ad olarak serbestçe kullanılmaya devam eder.

### 5.2 Eğitim Kipinde Çalışma Anı Davranışı
Eğitim kipinde yazılan `ad: tür` ve `T döndürür` bildirimleri Python Type Hints yaklaşımında olduğu gibi **çalışma anında yok sayılır**. Yorumlayıcı (`yorumlayici.py`) ve çevirici (`cevirici.py`) bu türleri dinamik olarak zorlamaz; böylece mevcut kodların esnekliği ve yürütme hızı korunur. Tür denetimi yalnızca açıkça çağrılan `petek denetle` aracıyla statik olarak yapılır. `petek denetle`, var olan örneklerde YANLIŞ ALARM vermemeli ve eğitim kipi kodlarında geriye dönük uyumluluğu tam korumalıdır.

### 5.3 `petek denetle` CLI Çıktı Biçimi ("Sen" Dili)
Hata ve uyarı iletileri Petek'in pedagojik "sen" dili standardına ve açık satır/sütun koordinatlarına tam uyar:
```text
Hata (sayac.bal:12:5): 'sayaç' değişkenini 'tam32' olarak bildirdin, fakat 'metin' türünde değer atıyorsun.
İpucu: Sayıyı dönüştürmek istiyorsan 'sayı(metin_değeri)' kullanabilirsin.

Hata (hesap.bal:18:9): 'böl' işlevine 'payda' için 0 sabiti verdin; tam bölmede bölen sıfır olamaz.

Hata (metin.bal:7:12): Sistem kipinde metin üzerinde doğrudan indeksleme 'm[i]' kullanamazsın.
İpucu: Bayt mı karakter mi? 'm.baytlar()' veya 'm.karakterler()' kullanmalısın.

Hata (ag.bal:4:1): 'kullan "soket"' ile modülü genel kapsama döktün.
İpucu: Sistem kipinde ad çakışmalarını önlemek için 'kullan "soket" olarak soket' yazmalısın.
```

### 5.4 Asgari Test Planı ve Etkilenecek Dosyalar
- **Etkilenecek Dosyalar:**
  - `belirtec.py`: Tür adlarının bağlamsal belirteç olarak tanınması, `:` iki nokta ve `döndürür` bağlamı.
  - `ayristirici.py`: Değişken/sabit tanımlarında, işlev parametrelerinde ve dönüş tipinde `ad: tür` ve `T döndürür` EBNF kuralları.
  - `denetle.py` (yeni dosya): AST üzerinde yürüyen statik tip denetleyicisi, sembol tablosu ve tip çıkarım motoru.
  - `ana.py`: CLI'ya `petek denetle <dosya.bal>` alt komutunun eklenmesi.
- **Gerekli Testler:**
  - `test_denetle.py` (yeni dosya): Tür uyumsuzlukları, tanımlanmamış değişkenler, dönüş türü eksiklikleri ve "sen" dili ipuçlarının birim testleri (en az 40 test senaryosu).
- **Emek Tahmini:** Orta (O) — Yaklaşık 2 hafta geliştirme ve doğrulama eforu.

---

## 6. Geriye Uyum (Geriye Dönük Uyumluluk)
- **Sıfır Kırılma İlkesi:** Başında `# kip: sistem` yer almayan tüm mevcut `.bal` programları varsayılan olarak `eğitim` kipinde çalışır. Mevcut programların hiçbir davranışı değişmez.
- **Kilitli Kararlara Uyum:** 1-tabanlı sayma (`dizi[1]`), iki ucu kapalı aralıklar (`1 .. 10`), `.bal` uzantısı, MIT lisansı, tek anlam kaynağı (`calisma.py`) ve Öneriler 9 kararları (`boşsa`, çatı modeli) aynen korunmuştur.

---

## 7. Öğretim Etkisi
Petek, Hedy modelindeki gibi aşamalı bir pedagoji sunar: İlköğretim öğrencisi türsüz, `Decimal` tabanlı ve dinamik eğitim kipiyle başlar; lise ve üniversitede aynı dilde kalarak `# kip: sistem` ile C/C++ düzeyinde makineye yakın sistem programcılığına yükselir. Böylece dil değiştirme ve sözdizimi şoku yaşanmadan tek dille eğitimden sanayiye tam süreklilik sağlanır.

---

## 8. Alternatifler ve Karar Özeti Tablosu

| Kod | Konu | Karar / Durum | Kararı Veren |
| :--- | :--- | :--- | :---: |
| **K1** | Sayı ve Karakter Türleri | `tam8..64`, `doğal8..64`, `gerçek32/64`, `bayt`, `karakter`, `boyut`; değişmez `tam` (= `tam64`) | **Proje sahibi** |
| **K2** | Yalın `tam` / `doğal` / `gerçek` | Sabit 64-bit (`tam64`, `doğal64`, `gerçek64`) | **Proje sahibi** |
| **K3** | Tamsayı Taşması | Her zaman tuzak (trap); açık `sarmal_topla`, `doygun_topla` | **Teknik inceleme** |
| **K4** | Bölme ve Kalan | `/` daima `gerçek64`; `//` ve `%` iki kipte de tabana yuvarlar; `kes_böl`/`kes_kalan` yerleşikleri | **Teknik inceleme** |
| **K5** | Decimal ve Ondalık | `Decimal` kütüphaneye; değişmezler `gerçek64`; `==`/`!=` uyarısı ve `yakın_mı()` önerisi | **Teknik inceleme** |
| **K6** | Metin | Belirsiz `uzunluk(m)` ve `m[i]` derleme hatası; açık `m.bayt_*`, `m.karakter_*` API'leri | **Teknik inceleme** |
| **K7** | Diziler ve Kesitler | Sabit `N T`, `T dizisi` (liste türü yok), `kesit T` kabul; uzaklık yazımı ertelendi | **Proje sahibi / teknik inceleme** |
| **K8** | Genel Türler (Generics) | Tamlama (`tam32 dizisi`) + iç içe/çoklu köşeli yedek (`sözlük[metin, tam32]`); `Kutu[T]` | **Proje sahibi** |
| **K9** | Boş Değer | Çıplak `boş` yasak; `belki T` ve `boşsa` zorunlu | **Teknik inceleme** |
| **K10**| Hata Modeli | `dene/yakala` yasak, `Sonuç[T, H]`, `olmazsa` kabul; yukarı iletme yazımı ertelendi | **Teknik inceleme** |
| **K11**| Sözleşmeler (`olmalı`) | Sürüm dahil her derlemede denetlenir; bayrakla kaldırılabilir; asla derleyici varsayımı (UB) yok | **Teknik inceleme** |
| **K12**| Modüller ve Görünürlük | `kullan ... olarak` zorunlu kabul; görünürlük sözcüğü ertelendi (eğilim: bağlamsal `açık`) | **Proje sahibi / teknik inceleme** |
| **K13**| Erişim Kipleri | Hal eki rolü kabul; erişim kipi sözcükleri ertelendi (eğilim: varsayılan salt, işaretli `değişir`/`yazılır`) | **Teknik inceleme** |
| **K14**| Bellek Modeli | Yığın varsayılan; öbek için açık `ayırıcı`; `süresince` ve `bırakılınca` (RAII) | **Teknik inceleme** |
| **K15**| Kip Bildirimi | Dosya başında `# kip: sistem` pragması; bildirim yoksa eğitim kipi | **Proje sahibi** |
| **K16**| Yasaklar ve Kısıtlar | Dinamik tipler, Decimal, dene/yakala yasak; eşzamanlılık kapsam dışı (beklemede) | **Teknik inceleme** |
| **K17**| İşlev Dönüş Türü | `T döndürür` bağlamsal anahtar kelimesi; `->` kullanılmaz (yalnızca akış içindir) | **Proje sahibi** |

---

## 9. Kararlar ve Ertelenen Sorular

### 9.1 Verilen Kararlar (2026-11-21)
1. **K1 (Karakter ve Değişmez Türü):** Karakter türünün adı `karakter`'dir ("5", "?" ve boşluk birer harf değildir). Tür yazılmamış tamsayı değişmezlerinin varsayılan türü `tam`'dır (`tam64`, K2 ile uyumlu). *(Proje sahibi)*
2. **K2 (Yalın Tür Genişlikleri):** Yalın `tam` = `tam64`, `doğal` = `doğal64`, `gerçek` = `gerçek64` sabit 64-bit genişliktedir. *(Proje sahibi)*
3. **K3 (Tamsayı Taşması):** Her zaman tuzak tetikler; sarmal ve doygun aritmetik açık işlevlerle (`sarmal_topla`, `doygun_topla`) yapılır. *(Teknik inceleme)*
4. **K4 (Bölme ve Kalan):** `/` sistem kipinde de her zaman gerçek sayı verir (`5 / 2 == 2.5`). `//` ve `%` iki kipte de tabana yuvarlar (`(-7) // 2 == -4`, `(-7) % 2 == 1`, `-1 % 8 == 7`). Donanım `idiv` semantiği için `kes_böl(a, b)` ve `kes_kalan(a, b)` yerleşikleri sunulur. *(Teknik inceleme)*
5. **K5 (Ondalık ve Decimal):** `Decimal` standart kütüphaneye devredilir; ondalık değişmezler `gerçek64` olur. Sistem kipinde `==` ve `!=` ile karşılaştırmada denetleyici uyarı verir ve `yakın_mı(a, b, tolerans)` önerir. *(Teknik inceleme)*
6. **K6 (Metin İndeksleme ve Uzunluk):** Sistem kipinde belirsiz `uzunluk(m)` ve `m[i]` derleme hatasıdır (Türkçe 2 baytlık harflerin gizli tuzak olmasını önler). Açık API'ler zorunludur: `m.bayt_sayısı()`, `m.baytlar()` (kesit bayt; 1-tabanlı sıra), `m.karakter_sayısı()`, `m.karakterler()`. *(Teknik inceleme)*
7. **K7 (Dizi ve Kesit Tür Adları):** Sabit dizi `N T` (örn. `8 bayt`), dinamik dizi `T dizisi` (dilde "liste" türü yoktur, eğitim kipindeki `tür()` ile uyumludur), görünüm `kesit T` kabul edilmiştir. *(Proje sahibi / teknik inceleme)*
8. **K8 (Genel Tür Yazımı):** Tek düzeyli diziler tamlamayla (`tam32 dizisi`), iç içe ve çok parametreli türler köşeli parantezle (`sözlük[metin, tam32]`, `dizi[dizi[gerçek64]]`) yazılır; kalıp `Kutu[T]`. *(Proje sahibi)*
9. **K9 (Boş Değer):** Çıplak `boş` yasaktır; yokluk `belki T` ile modellenir, erişimde `boşsa` zorunludur. *(Teknik inceleme)*
10. **K10 (Hata Modeli Temeli):** `dene/yakala` sistem kipinde yasaktır; işlevler `Sonuç[T, H]` döner, hata `hata döndür` ile fırlatılır ve `olmazsa` ile yakalanır. *(Teknik inceleme)*
11. **K11 (Sözleşmeler):** `olmalı` sözleşmeleri sürüm dahil her derlemede varsayılan olarak denetlenir; bayrakla (`--sozlesmesiz`) kaldırılabilir; asla derleyici varsayımına (`__builtin_unreachable`) çevrilmez (UB üretilmez). *(Teknik inceleme)*
12. **K14 (Bellek Modeli):** Yığın varsayılandır; dinamik bellek açık `ayırıcı` ile yönetilir; deterministik temizlik `süresince` ve `bırakılınca` (RAII) ile sağlanır. *(Teknik inceleme)*
13. **K15 (Kip Bildirimi):** Dosya başında `# kip: sistem` pragması kullanılır; bildirim yoksa varsayılan eğitim kipidir. *(Proje sahibi)*
14. **K16 (Yasaklar):** Dinamik özellikler derleme hatasıdır; eşzamanlılık (`arı`, `kuyruk`, `görev`) beklemede olup şimdilik kapsam dışıdır. *(Teknik inceleme)*
15. **K17 (İşlev Dönüş Türü):** Dönüş türü `işlev topla(...) tam32 döndürür:` biçiminde bağlamsal `döndürür` kelimesiyle belirtilir (ifade gövdesi: `işlev kare(x: tam32) tam32 döndürür = x ^ 2`). `->` simgesi Öneri 5.6 gereği yalnızca veri akışı içindir, kullanılmaz. *(Proje sahibi)*

### 9.2 Ertelenen Sorular (Sırası Gelince)
1. **Soru 1 (K7 — Donanım Uzaklık / Ofset Yazımı - Aşama D/E):** 1-tabanlı sıra (`dizi[1]`) korunurken 0-tabanlı donanım uzaklığı nasıl yazılmalıdır?
   - **Seçenekler:** (A) `dizi[uzaklık: ofset]`, (B) `dizi.ötele(ofset)`, (C) Açıkça `dizi[ofset + 1]`.
   - **Teknik eğilim:** `dizi[uzaklık: n]` (sıra ve uzaklık ayrımını görsel ve anlamsal olarak netleştirir).
2. **Soru 2 (K10 — Hatayı Yukarı İletme Yazımı - Aşama D):** Başarısızlık durumunda hatayı çağıran işleve erken döndüren (Rust'taki `?` karşılığı) sözdizimi nasıl olmalıdır?
   - **Seçenekler:** (A) `veri = dosya_oku(yol) olmazsa döndür`, (B) `veri = dosya_oku(yol)!`, (C) `veri = dosya_oku(yol)?`, (D) `veri = dosya_oku(yol) ilet`.
   - **Teknik eğilim ve gerekçe:** `olmazsa döndür`. Dilde var olan sözcükleri kullanır, sembol gürültüsü yaratmaz ve dilde hata ele alma için tek bir tutarlı işleç ailesi (`olmazsa`) bırakır.
3. **Soru 3 (K12 — Modüllerde Dışa Açıklık Sözcüğü - Aşama D):** Modülden dışa sunulan sembolleri belirtmek için hangi anahtar sözcük kullanılmalıdır?
   - **Seçenekler:** (A) `açık` (`açık işlev`), (B) `kamusal`, (C) `paylaşılan`.
   - **Eğilim:** `açık` sözcüğü tercih edilmeli ve kesinlikle **bağlamsal** anahtar kelime olmalıdır; çünkü "açık" Türkçede sıkça kullanılan bir değişken adıdır (`açık: mantık = doğru`).
4. **Soru 4 (K13 — Parametre Erişim Kipi Sözcükleri - Aşama E):** İşlev imzasında parametrelerin değiştirilebilirlik izni nasıl belirtilmelidir?
   - **Seçenekler:** (A) Varsayılan salt okunur olsun; yalnızca değiştirilebilir olan işaretlensin (`tampon: değişir kesit bayt` veya `tampon: yazılır kesit bayt`). (B) Her iki durum da açık niteleyici alsın: `salt` ve `yazılır`.
   - **Teknik eğilim:** Rust'taki gibi varsayılanın salt okunur olması, yalnızca mutasyona uğrayan parametrelerin işaretlenmesidir (sözcük seçimi: `değişir` ya da `yazılır`).

---

## 10. Revizyon Notu (2026-11-21)
- **Revizyon:** PGÖ 0003 son kararlarla kabul edildi; Aşama 0 anlamsal temeli tamamlandı.
- **Proje sahibi kararları:** K1 (`karakter`, değişmez `tam`), K2 (sabit 64-bit), K7 (tür adları: `N T`, `T dizisi`, `kesit T`), K8 (tamlama + köşeli yedek), K15 (`# kip: sistem`), K17 (`T döndürür`).
- **Teknik inceleme kararları:** K3 (her zaman tuzak), K4 (`/` gerçek64, `//` ve `%` tabana yuvarlar, `kes_böl`/`kes_kalan`), K5 (`Decimal` kütüphaneye, `==`/`!=` uyarısı), K6 (belirsiz metin indeks/uzunluk hatası, açık API'ler), K9 (çıplak `boş` yasak), K10 (`Sonuç[T, H]`), K11 (sözleşmeler her derlemede aktif, UB yok), K14 (yığın + ayırıcı), K16 (dinamik yasaklar).
- **Ertelenen Konular:** K7 uzaklık yazımı (Aşama D/E), K10 yukarı iletme yazımı (Aşama D), K12 görünürlük sözcüğü (Aşama D), K13 erişim kipi sözcükleri (Aşama E).
- **Düzeltme (2026-11-21):** K6 örneğindeki "şeker" UTF-8'de 6 bayttır (yalnızca `ş` iki bayt); örnek "çiçek" (5 karakter, 7 bayt) olarak düzeltildi.
