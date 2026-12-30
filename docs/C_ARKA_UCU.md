# Petek İnce C Arka Ucu (petek derle)

Bu belge, Petek dilinin Sistem Kipi (`# kip: sistem`) programlarını doğrudan standart C11 kaynak koduna çevirip yerel makine ikilisine derleyen **İnce C Arka Ucu**nun (`c_arka_uc.py`) mimarisini, desteklenen alt kümesini, anlam eşleme kurallarını, ad dönüştürme politikasını ve sınırlamalarını belgeler.

---

## 1. Tasarım İlkeleri

1. **Doğrudan AST'den Üretim:** Ara dil (PAD) katmanı olmadan, statik tür denetleyicisinin (`denetle.py`) AST düğümleri üzerine yazdığı zengin tür notları (`statik_tur`, `ortuk_donusum`) doğrudan C11 koduna indirgenir.
2. **Başvuru Denkliği (SistemYorumlayici):** Petek Sistem Kipi'nin başvuru semantiği `yorumlayici.SistemYorumlayici`'dır. Derlenen C programı ile başvuru yorumlayıcı aynı girdiler için birebir aynı standart çıktıyı (`stdout`) ve aynı çıkış kodunu (0 ya da sıfır dışı tuzak) üretir.
3. **Sıfır Tanımsız Davranış (UB Yok):** C dilinde tanımsız davranışa yol açabilecek durumlar (işaretli tamsayı taşması, sıfıra bölme, `INT_MIN // -1`, `INT_MIN % -1`, aralık dışı tür dönüşümü, sınır dışı indeks erişimi) derleme anında veya çalışma zamanında kontrollü tuzaklara (`p_tuzak`) bağlanmıştır. Asla UB'ye düşülmez.
4. **Sessizce Yanlış C Üretmeme:** Desteklenmeyen veya henüz uygulanmamış herhangi bir dil yapısıyla karşılaşıldığında derleyici sessizce yanlış kod üretmez; kaynak dosya satır ve sütunuyla açık bir hata fırlatır:
   `C arka ucunda henüz desteklenmiyor: <yapı>`
5. **Dış Bağımlılıksız Saf C11:** Üretilen C kodu yalnızca standart C11 kütüphanelerini (`stdio.h`, `stdint.h`, `inttypes.h`, `stdbool.h`, `math.h`, `string.h`, `stdlib.h`) kullanır; harici çalışma zamanı kütüphanesi veya başlık dosyası gerektirmez (tüm yardımcılar tek dosya içinde `static inline` olarak gömülüdür).
6. **Eğitim Kipine Sıfır Etki:** Yalnızca `# kip: sistem` ile başlayan dosyalar C'ye derlenir. Eğitim kipi dosyaları açık bir hata mesajıyla reddedilir.

---

## 2. Desteklenen Alt Küme

### 2.1 Türler
- **Sabit Genişlikli İşaretli Tamsayılar:** `tam8` (`int8_t`), `tam16` (`int16_t`), `tam32` (`int32_t`), `tam64` (`int64_t`).
- **Sabit Genişlikli İşaretsiz Tamsayılar:** `doğal8` (`uint8_t`), `doğal16` (`uint16_t`), `doğal32` (`uint32_t`), `doğal64` (`uint64_t`), `bayt` (`uint8_t`), `boyut` (`uint64_t`).
- **Kayan Nokta:** `gerçek32` (C `float`, IEEE 754 tek duyarlık), `gerçek64` (C `double`, IEEE 754 çift duyarlık).
- **Mantık:** `mantık` (`bool`, `true` / `false`).
- **Karakter:** `karakter` (`uint32_t` Unicode skaler değer, UTF-8 yazdırma).
- **Metin:** Değişmezler, arena üzerinde dinamik birleştirme (`+`), değer olarak biçimli metin (`"{x}"`), `metin(x)`, karşılaştırmalar (`<`, `<=`, `>`, `>=`, `==`, `!=`), `içinde`, `bayt_sayısı`, `karakter_sayısı`, `girdi()`, `m.baytlar()`, `m.karakterler()`.
- **Seçimli Tür (`belki T`):** `T` temel türleri (sayılar, mantık, karakter, metin) için `struct { bool var_mi; T deger; }` temsili; `boş` değişmezi, `T -> belki T` örtük genişletme ve `boşsa` işleci.
- **Sabit Boyutlu Dizi (`N T`):** `struct { T e[N]; }` düz C struct yapısı; değer semantiğiyle saklanır.
- **Dinamik Dizi (`T dizisi`):** `struct { T *veri; int64_t uzunluk; int64_t kapasite; }` dinamik dizi yapısı; arena bellek modeli üzerinde yerinde büyür.
- **Dizi Kesiti (`kesit T`):** `struct { const T *veri; int64_t uzunluk; }` salt okunur görünüm; sıfır kopyalama ile alt dizi ve metin baytlarına doğrudan bakar.
- **Kalıplar (`kalıp`):** Kullanıcı tanımlı yapılar; tüm alanlar (iç içe kalıp ve dizi alanları dahil) C struct'ı içinde doğrudan değer olarak saklanır. Kurucular konumsal ve adlı argümanları, taze hesaplanan varsayılan alan değerlerini ve varsa `kur` metodunu tam destekler.

### 2.2 İfadeler ve Operatörler
- Değişmezler (tamsayılar, ondalık sayılar, mantıksal değerler, metinler, karakterler, `boş`, dizi değişmezleri `[1, 2]`, kalıp örnekleme `Nokta(1, 2)`).
- İkili Aritmetik: `+`, `-`, `*`, `//` (matematiksel tabana yuvarlayan bölme), `%` (tabana yuvarlayan kalan), `/` (gerçek bölme), `**` (tam sayı üs alma).
- Metin İşleçleri: `+` (metin birleştirme), `içinde` (`strstr` alt metin araması), `m.baytlar()` (kesit doğal8), `m.karakterler()` (karakter dizisi).
- Dizi ve Kalıp İşleçleri:
  - 0-tabanlı indeksleme ve negatif indeksleme (`d[i]`, `d[-1]`).
  - Sınır denetimi: Sınır dışı okumada (`İndeks sınırların dışında: ...`) ve sınır dışı yazmada (`Liste boyutu aşıldı: indeks ...`) başvuru yorumlayıcıyla birebir aynı hata bloğu.
  - Dilimleme: `d[a:b]`, `d[a:]`, `d[:b]` (Python dilimi, bitiş hariç; adımlı dilim sistem kipinde desteklenmez) başvuru kurallarıyla; sonuç kesit görünümüdür.
  - Yerleşikler: `uzunluk(d)`, `ekle(d, x)`, `ekli(d, x)`.
  - Öğe üyeliği: `x d içinde` (skaler öğeler için linear tarama).
  - Derin Kopya: `x.kopya()` (her tür için üretilmiş özyinelemeli derin kopya).
- Alan Erişimi ve Metot Çağrısı: `k.alan`, `k.metot(...)`, iç içe zincirler (`o.in.artır()`, `ks[1].artır()`).
- Tekli Operatörler: `-` (taşma korumalı tekli eksi), `değil` (mantıksal değil).
- Karşılaştırmalar: `<`, `<=`, `>`, `>=`, `==`, `!=` (sayılar, karakterler ve bayt sıralı metinler için; ayrıca `x == boş`, `x != boş`).
- Seçim İşleci: `a boşsa b` (varsayılan değer çözümleme).
- Mantıksal İşleçler: `ve`, `veya` (C `&&` ve `||` ile kısa devre değerlendirme).
- Şart İfadesi: `<koşul> ise <değer> yoksa <değer>` (üçlü C işleci `? :`).
- Örtük Dönüşümler: Denetleyicinin yazdığı `ortuk_donusum` notuna göre güvenli genişletmeler (`((c_tur)(ifade))` ve `(p_belki_T){ true, deger }`).
- Açık Dönüşümler: `tam8`..`tam64`, `doğal8`..`doğal64`, `gerçek32`, `gerçek64`, `karakter`, `metin`.
- Sistem Yerleşikleri: `sarmal_topla`, `sarmal_çıkar`, `sarmal_çarp`, `doygun_topla`, `doygun_çıkar`, `doygun_çarp`, `kes_böl`, `kes_kalan`, `mutlak`, `karekök`, `en_büyük`, `en_küçük`, `yakın_mı`.
- Bit İşlemleri Yerleşikleri: `bit_ve`, `bit_veya`, `bit_özel_veya`, `bit_değil`, `sola_kaydır`, `sağa_kaydır` (doğrudan veya UFCS `x.sola_kaydır(n)`).
- Metin Yerleşikleri: `bayt_sayısı(m)`, `karakter_sayısı(m)` (UFCS `m.karakter_sayısı()`), `girdi(istem)`.
- Tür Sorgusu: `tür(x)` (derleme anında sabit metin değişmezine indirgenir).

### 2.3 Deyimler ve Denetim Akışı
- Değişken ve Sabit Tanımları: `değişken x: tür = değer`, `sabit y: tür = değer`.
- Atama ve Bileşik Atama: `=`, `+=`, `-=`, `*=`, `//=`, `%=`, `**=`, `/=`. Değişken ataması, dizi öğesi ataması (`d[i] += 1`), kalıp alanı ataması (`k.p.x = 3`).
- Şartlı Dallanma: `eğer ... ise`, `yoksa eğer ... ise`, `değilse`.
- Döngüler:
  - `iken <koşul>:`
  - `<koşul> olana kadar tekrarla:`
  - `<adet> kez tekrarla:`
  - `sürekli tekrarla:`
  - `<bas> .. <bit> arası her <i> için:` (taşmasız aralık döngüsü)
  - `her <x> içinde <d>:` (koleksiyon üzerinde tek değişkenli döngü; DBT öğelerde const işaretçi, skaler öğelerde kopya)
  - `her <i>, <x> içinde <d>:` (indeks ve öğe ile döngü; indeks 0'dan başlar)
- Döngü Kontrolü: `kır` (`break`), `devam` (`goto <cont_label>`).
- Fonksiyonlar ve Metotlar:
  - Fonksiyonlar: Değerle dönüş, DBT parametrelerinde `const X*` ile sıfır kopyalı aktarım (T2).
  - Metotlar: `static RT K_ad(K *bu, ...)` veya değiştirmeyen metotlarda `const K *bu`.
- Çıktı ve Doğrulama: `yazdır(...)` (`calisma.deger_metinlestir_sistem` ile birebir özdeş temsil tamponu), `doğrula(koşul, mesaj)`.

---

## 3. Anlam Eşlemesi (Semantik Uyumluluk)

### 3.1 Taşma Denetimi
- Toplama, çıkarma ve çarpma işlemlerinde Clang/GCC dahili fonksiyonları (`__builtin_add_overflow`, `__builtin_sub_overflow`, `__builtin_mul_overflow`) kullanılır.
- 8-bit ve 16-bit dar tamsayı türlerinde C'nin otomatik `int` yükseltmesi dikkate alınarak, işlem 32-bit tamsayıda hesaplandıktan sonra hedef türün `[MIN, MAX]` sınırları kontrol edilir.
- Aralık aşımında program anında tuzak fırlatır.

### 3.2 Matematiksel Bölme ve Kalan (`//`, `%`)
- C'nin `/` ve `%` işleçleri sıfıra doğru keser (truncated division). Petek ise Python ve Knuth gibi tabana doğru yuvarlama (floored division) uygular.
- Arka uç, tüm tamsayı ve kayan nokta türleri için tabana yuvarlayan `static inline` yardımcılar kullanır:
  - `b == 0`: Sıfıra bölme tuzağı.
  - `tamN_min // -1`: Taşma tuzağı (C'de tanımsız davranıştır, arka uçta kontrollü yakalanır).
  - `tamN_min % -1`: C'de tanımsız davranıştır; Petek semantiğine göre `0` döner.
- Gerçek sayılarda `//` ve `%`: `fmod` ve `floor` algoritmalarıyla Python float kurallarıyla birebir eşleştirilmiştir.

### 3.3 Üs Alma (`**`)
- Tamsayı üs almada ikili kare alma (binary exponentiation) yöntemi kullanılır.
- Üs negatif olduğunda çalışma zamanı tuzağı tetiklenir.
- Taban `0`, `1` veya `-1` olduğunda devasa üslerde bile `O(1)` sürede taşmasız hesaplanır.
- Ara çarpımlarda taşma kontrolü yapılır.

### 3.4 Gerçek Sayı Yazdırma ve Biçimlendirme
- `calisma.gercek_metinlestir_sistem` algoritması C tarafında `p_format_g64` ve `p_format_g32` yardımcılarıyla birebir uygulanmıştır:
  - En kısa geri dönüşlü ondalık (round-trip) hassasiyeti için `p = 1..17` (gerçek32 için `p = 1..9`) arasında `snprintf("%.*e")` ve `strtod` / `strtof` doğrulaması yapılır.
  - Python `repr` kuralları: tam değerli reel sayılarda sonundaki `.0` kesilir (`2.0` -> `"2"`), sıfırın işareti korunur (`-0.0` -> `"-0"`), `-4 <= exp < 16` aralığında sabit nokta, dışında `"1e+16"` ve `"1e-05"` bilimsel gösterimi kullanılır.
  - Özel değerler: IEEE 754 `+inf` -> `"sonsuz"`, `-inf` -> `"-sonsuz"`, `NaN` -> `"belirsiz"`.

### 3.5 Karakter ve UTF-8
- `karakter` türü bellekte 32-bit Unicode kod noktası (`uint32_t`) olarak tutulur.
- `karakter(n)` açık dönüşümünde Unicode skaler değer aralığı (`0..0xD7FF` ve `0xE000..0x10FFFF`) kontrol edilir; geçersiz ise tuzak tetiklenir.
- Yazdırma sırasında kod noktası anında 1 ila 4 baytlık geçerli UTF-8 dizisine dönüştürülüp `fputs` ile yazdırılır.

### 3.6 Birebir Tuzak ve Hata Bildirimi
Derlenmiş makine ikilisi, bir çalışma zamanı tuzağında (`exit(1)`) başvurunun (`SistemYorumlayici`) standart hataya (`stderr`) yazdığı `PetekHatasi.bicimlendir` hata bloğunun **birebir aynısını** yine standart hataya yazar; tuzağa kadar yazılan çıktı standart çıktıda kalır (önce o boşaltılır):
```text
🐝 [Petek <tür>] <dosya> - Satır L, Sütun C
  <ileti>
  L | <kaynak satırı>
  <işaret ^>
  🍯 Petek İpucu: <ipucu>
```
1. **Gömülü Kaynak Satırları:** Derleme aşamasında kaynak dosyanın tüm satırları C koduna `p_kaynak_satirlari[]` dizisi olarak gömülür.
2. **Dosya Adı:** `petek derle` komutuna verilen dosya yolu (`p_dosya_adi`) birebir C ikilisine işlenir.
3. **Konum ve Metinler:** Satır, sütun, hata türü (`Taşma Hatası`, `Çalışma Zamanı Hatası`), ileti ve ipucu metni `SistemYorumlayici` ile tamamen özdeştir.
4. **ANSI Temizliği:** Diferansiyel testlerde ANSI renk kodları temizlenerek tam blok karşılaştırması yapılır.
5. **Kapsanan Tuzaklar:**
   - İkili işlem taşmaları (`+`, `-`, `*`), tekli eksi ve tür dönüşüm taşmaları
   - Sıfıra bölme ve sıfıra kalan (`//`, `%`, `/`)
   - Negatif tamsayı üssü
   - Kaydırma miktarı aralık dışılığı ($n < 0$ veya $n \ge w$)
   - `karekök` negatif argüman
   - Geçersiz karakter kodu ($> 0x10FFFF$ veya vekil aralık)
   - Katı metin ayrıştırma format ve aralık tuzakları
   - Dizi indeks sınır dışı okuma (`İndeks sınırların dışında: ...`)
   - Dizi indeks sınır dışı yazma (`Liste boyutu aşıldı: indeks ...`)
   - `doğrula` başarısızlığı

### 3.7 Bit İşlemleri
Petek sistem kipinde bit işlemleri C arka ucunda sıfır tanımsız davranış ve başvuru (`calisma.py`) ile tam denklikle çalışır:
- **Bit Düzeyinde İşleçler:** `bit_ve`, `bit_veya`, `bit_özel_veya`, `bit_değil`.
  - C'nin dar tamsayı türlerinde (8/16 bit) uyguladığı otomatik `int` yükseltmesine karşı sonuçlar hedef türün genişliğine göre maskelenir (`& 0xFF`, `& 0xFFFF`) veya hedef türe kalıplanır (`(uint8_t)`, `(int8_t)`). Örneğin `doğal8` türünde `bit_değil(0)` değeri `int` yükseltmesinden kaynaklı `-1` değil, tam olarak `255` üretir.
- **Sola Kaydırma (`sola_kaydır`):**
  - C standardında işaretli tamsayıların sola kaydırılması veya taşması tanımsız davranış (UB) üretebilir. Bu nedenle C arka ucunda işaretli sola kaydırma önce denk işaretsiz türe kalıplanarak (`uintN_t`) güvenli biçimde kaydırılır, ardından iki tümleyen kuralına göre hedef işaretli türe geri kalıplanır (`(int8_t)((uint8_t)a << n)`). Örneğin `tam8` türünde `sola_kaydır(64, 1)` güvenle `-128` üretir.
- **Sağa Kaydırma (`sağa_kaydır`):**
  - İşaretsiz türlerde mantıksal sağa kaydırma (`>>`), işaretli türlerde ise aritmetik (işaret korumalı) sağa kaydırma uygulanır. C standardında negatif işaretli sayıların sağa kaydırılması uygulamaya bağlıdır (implementation-defined). Taşınabilirliği ve her platformda deterministik aritmetik kaydırmayı garanti etmek için negatif sayılarda `a < 0 ? ~(intN_t)(((uintN_t)(~a)) >> n) : (a >> n)` formülü kullanılır.
- **Aralık Denetimi ve Tuzak:**
  - Kaydırma miktarı `n`, `0 <= n < bit_genişliği` sınırlarının dışındaysa (`n < 0` veya `n >= N`), C arka ucu donanımsal tanımsız davranışa izin vermez; `p_tuzak_kaydirma` ile başvuru yorumlayıcıyla birebir aynı hata iletisi (`Aralık dışı: Kaydırma miktarı 0..N-1 arasında olmalı...`) ve kaynak kod satır/sütun bilgisiyle programı sonlandırır.

### 3.8 Seçimli Tür (`belki T`) Temsili
Sayı türleri, mantık, karakter ve metin için `belki T` türü C tarafında düz bir değer türü (struct) olarak temsil edilir:
```c
typedef struct {
    bool var_mi;
    T deger;
} p_belki_T;
```
- **`boş` Değişmezi:** `(p_belki_T){ false, {0} }`.
- **Örtük Genişletme:** `T` türündeki bir değer `belki T` beklenen bir yere geçtiğinde denetleyicinin `ortuk_donusum = "belki T"` notuyla otomatik olarak `(p_belki_T){ true, deger }` yapısına sarılır.
- **`boşsa` İşleci (`YoksaDugumu`):** `p_bossa_T(b, varsayilan)` fonksiyonu ile `b.var_mi ? b.deger : varsayilan` şeklinde değerlendirilir.
- **Eşitlik Denetimi:** `b == boş` ifadesi `!b.var_mi`, `b != boş` ifadesi ise `b.var_mi` koduna dönüştürülür.
- **İşlev Dönüşü ve Yazdırma:** `belki T` döndüren işlevler doğrudan struct döndürür. Yazdırma işleminde değer varsa hedef türün yazdırma yordamı, yoksa `"boş"` dizesi yazdırılır.

### 3.9 Metin İşlemleri ve Arena Bellek Modeli
Metinler C tarafında UTF-8 kodlanmış, NUL (`\0`) sonlandırmalı `const char*` dizileri olarak tutulur. Metnin içindeki U+0000 karakteri bellekte `C0 80` bayt çiftiyle durur: bu çift geçerli UTF-8'de bulunmaz, kod noktası okuyucuları da onu 0 diye çözer. Metin sabiti, `karakter(0)` ve `girdi()` bu gösterimi üretir; ekrana ve `baytlar()` dizisine asıl `00` baytı gider. `p_sifir_var` bayrağı sayesinde böyle bir karakter oluşmayan programda çıktı yolları metni taramaz:
1. **Arena Bellek Ayırıcı:** Dinamik metin işlemleri (birleştirme `+`, değer olarak biçimli metin `"{x}"`, `girdi()`, `metin(x)`), dinamik diziler (`T dizisi`) ve `m.karakterler()` için program düzeyinde blok zincirli artan bir bellek arenası (`p_arena_chunk`, `p_arena_alloc`) kullanılır.
   > [!NOTE]
   > Bu arena ayırıcı, Aşama E'deki açık ayırıcı ve yerleşik bellek yönetimi mimarisine (K14) kadar geçerli geçici bellek modelidir.
   Program sonlandığında `atexit(p_arena_free_all)` ile ayrılmış bütün bellek blokları işletim sistemine geri iade edilir.
2. **Metin Karşılaştırmaları:** `<, <=, >, >=, ==, !=` işleçleri doğrudan bayt sırasına göre (`strcmp`) karşılaştırılır. UTF-8 kodlamasında bayt sırası Unicode skaler değer sırası ile özdeş olduğundan bu işlem standartlara tam uygundur. Sıralama işleçleri U+0000'ı en küçük karakter sayar (`p_metin_kars`).
3. **Alt Metin (`içinde`):** C standart kütüphanesindeki `strstr` işleviyle aranır.
4. **Uzunluk Yerleşikleri:**
   - `bayt_sayısı(m)`: `strlen(m)` ile bayt uzunluğu; U+0000 tek bayt sayılır.
   - `karakter_sayısı(m)`: UTF-8 devam baytlarını (`(c & 0xC0) != 0x80`) sayan O(N) algoritma.
   - Hem doğrudan hem UFCS (`m.bayt_sayısı()`) olarak çağrılabilir.
5. **Girdi Okuma (`girdi`):**
   - Varsa istem metnini `stdout`'a yazar ve tamponu boşaltır (`fflush(stdout)`).
   - `stdin` üzerinden bir satır okur (`getline` veya `fgets`), sondaki `\r` ve `\n` karakterlerini temizler ve arenada saklayarak işaretçisini döner.
6. **Katı Metinden Sayıya Dönüştürme:**
   - Tamsayılar: `^[ \t]*[+-]?[0-9]+[ \t]*$` regex doğrulaması, aralık ve taşma denetimi.
   - Gerçek sayılar: `^[ \t]*[+-]?([0-9]+([.,][0-9]*)?|[.,][0-9]+)[ \t]*$` regex doğrulaması (ondalık ayırıcı nokta veya virgül).
   - Format uymuyorsa `"'<deger>', '<tur>' türüne dönüştürülemez."` tuzağı verilir.

---

## 4. Diziler, Kesitler ve Kalıpların Eşlemesi

### 4.1 C Veri Yapıları Eşleme Tablosu

| Petek Türü | C11 Temsili | Bellek / Semantik |
| --- | --- | --- |
| `N T` (Sabit Boyutlu Dizi) | `typedef struct { T e[N]; } p_arr_N_T;` | Düz C yapısı, değer semantiği (`memcpy`). Yığıtta veya yapının içinde düz ayrılır. |
| `T dizisi` (Dinamik Dizi) | `typedef struct { T *veri; int64_t uzunluk; int64_t kapasite; } p_dizi_T;` | Dinamik veri arenadadır. `ekle` kapasiteyi 2 katına çıkarır; eski blok arenada kalır. |
| `kesit T` (Dizi Kesiti) | `typedef struct { const T *veri; int64_t uzunluk; } p_kesit_T;` | Karar D1: Arenada kopya depolama. Yığıttan kaçmaz, kaynak mutasyonundan etkilenmez. |
| `kalıp Ad` | `struct p_kalip_Ad { Alan1_Tur alan1; ... };` | C yapısı. Tüm alanlar değer semantiğiyle doğrudan struct içinde saklanır. |

### 4.2 Neden Takma Ad Yasağı (§10.11, T1–T7) Bu Eşlemeyi Doğru Kılıyor?

Petek sistem kipinde çöp toplayıcı (Garbage Collector), referans sayma (Reference Counting) veya karmaşık sahiplik çalışma zamanı yoktur. Buna rağmen C kodunun başvuru yorumlayıcı (`SistemYorumlayici`, Python referans anlamı) ile **birebir aynı sonuçları** üretmesi, Takma Ad Yasağı'nın katı statik garantileri sayesindedir:

1. **T1 (Değiştirilebilir Değere İkinci Ad Verilemez):**
   Statik denetleyici, bir dizi veya kalıbın (`DBT`) birden fazla değişkene bağlanmasını, argüman olarak iletilirken başka bir adla paylaşılmasını veya dizi içine eklenirken eski adının kalmasını yasaklar. Bu sayede C tarafında bir yapı değerle (`struct`) taşındığında veya göstericisi kopyalandığında, iki farklı ad asla aynı değiştirilebilir bellek bloğunu gösteremez.
2. **T2 (DBT Parametreleri Salt Okunurdur):**
   İşlevlere parametre olarak geçirilen DBT değerleri C'de `const T *` olarak aktarılır. Çağıranın değeri üzerinde kopya yapılmaz (sıfır ek yük), fakat çağrılan işlev bu veriyi değiştiremez.
3. **T3 (DBT Dönüşü Sahiplik Taşır):**
   Bir işlevden yerel dizi veya kalıp döndürüldüğünde, yerel ad işlev bitiminde ölür (T3). C'de `struct` değer olarak döndürülür; işaretçi taşınır ve çağıran yeni sahibi olur. Asla yerel yığıt işaretçisi kaçmaz (`no dangling pointer`).
4. **T4 (Değiştiren Metot Ayrımı):**
   Kalıp metotlarında `bu` nesnesi incelenir: `bu`'yu değiştiren metotlar (`bu.x = ...`, `ekle(bu.d, ...)`) `K *bu` işaretçisi alır; yalnızca okuyan metotlar `const K *bu` alabilir. T2 kuralı sayesinde parametre olarak gelen salt okunur kalıplarda değiştiren metotlar çağrılamaz.
5. **T5 (Döngü Değişkenleri Salt Okunurdur):**
   `her x içinde d` döngüsünde `x` skaler ise değer kopyalanır; DBT ise `const T *` olarak işaret edilir. Döngü içinde `x` üzerinden değişiklik yapılması statik olarak engellendiğinden C tarafında aliasing veya iterator invalidation riski sıfırdır.
6. **T6 ve T7 (Kopya Bağımsızlığı):**
   Bir DBT'den bağımsız bir örnek üretmek için tek yol `x.kopya()` çağrısıdır. C tarafında üretilen özyinelemeli `p_dizi_kopya` ve `p_kalip_kopya` işlevleri her iç içe yapıyı taze arena bloklarına kopyalar. Kopya sonrası yapılan değişiklikler orijinali kesinlikle etkilemez.

### 4.3 Dizi İşlemleri ve Sınır Denetimi

- **0-Tabanlı İndeksleme:** Petek'te indeksler 0'dan başlar; `d[i]` C tarafında doğrudan `d.veri[i]`'dir (2026-12-01'den önce 1 tabanlıydı).
- **Negatif İndeksleme:** Python kurallarıyla aynıdır: `d[-1]` son öğeyi (`d.veri[uzunluk - 1]`) gösterir.
- **Sınır Kontrolü ve Tuzaklar:**
  - `idx < -uzunluk || idx >= uzunluk`:
    - Okuma işleminde: `İndeks sınırların dışında: <idx>`
    - Yazma / atama işleminde: `Liste boyutu aşıldı: indeks <idx>`
    - İpucu: `Uzunluk N; geçerli indeksler 0 ile N-1 arası (sondan: -1 ile -N).` (boş dizide: `Dizi boş, hiç eleman yok.`)
  - Hata konumu, atama deyiminde (`d[5] = 10`) atama işlecinin konumunu (`satir`, `sutun`) birebir korur.
- **Dilimleme (`d[a:b]`):**
  - Başlangıç ve bitiş sınırları `calisma.dilim` ile aynı kuralla hesaplanır (`p_dilim_hesapla`).
  - Python dilimi: uçlar 0 tabanlı indekslerdir, başlangıç dahil, bitiş hariç; taşan uçlar kırpılır.
  - **Karar D1 (Kesit Kopyadır):** Dilimleme sonucu yeni bir dizi kesiti (`kesit T`) döner; öğeler arenada yeni depolama alanına kopyalanır (`p_kesit_dilim_*`, `p_dizi_dilim_*`, `p_arr_dilim_*`). Bu sayede:
    1. Yığıtta tanımlı yerel bir sabit diziden (`N T`) dönen kesit yığıt göstericisi kaçırmaz (`stack-use-after-return` oluşmaz, ASan temizdir).
    2. Kaynak dizide yapılan sonraki değişiklikler kesiti etkilemez (mutasyon izolasyonu).
    3. `N T` ve `T dizisi`'nin `kesit T` parametresine örtük dönüşümünde (`p_arr_to_kesit_*`, `p_dizi_to_kesit_*`) de veri arenada kopyalanır.
- **`m.baytlar()` ve `m.karakterler()`:**
  - `m.baytlar()`: Metnin UTF-8 bayt dizisini arenada kopyalayarak `kesit doğal8` olarak döner (D1 kuralı).
  - `m.karakterler()`: Metni Unicode kod noktalarına çözerek arenada `uint32_t` tabanlı `p_dizi_karakter` oluşturur ve döner.

### 4.4 Kalıp Mekanizması ve Kurucular

- **Yapı Tanımı:** Her kalıp için C'de `struct p_kalip_<Ad>` üretilir. Alanlar bildirim sırasıyla yerleştirilir.
- **Topolojik Sıralama:** İç içe kalıplar ve kalıp dizileri taranır; bağımlılıklar çözülerek C struct typedef ve tanımları topolojik sırada yayılır.
- **Kurucu (Constructor):**
  - Konumsal ve adlı argümanlar (`K(y: 2, x: 1)`) derleme anında parametre sırasına çözülür.
  - Varsayılan alan değerleri her örnekleme anında yeniden hesaplanır (taze değer semantiği).
  - Kalıpta `kur(...)` metodu tanımlanmışsa, önce varsayılanlarla örnek kurulur, ardından `p_kalip_<Ad>_kur(&res, ...)` çağrılır.
- **Yazdırma ve Biçimlendirme:**
  - `yazdır(k)` çıktısı `calisma.deger_metinlestir_sistem` ile birebir aynıdır: `Nokta(x=1, y=2)`.
  - Koleksiyon içindeki metinler tırnaklı (`["a", "b"]`), kalıp içindeki metin alanları doğrudan yazdırılır (`Kutu(ad=ali)`).

### 4.5 Atamada Soldan Sağa Değerlendirme Sırası (Karar D4)

C standardında atama işleçlerinin (`=`, `+=`, vb.) sol ve sağ tarafının değerlendirme sırası tanımsız/belirsizdir. Petek semantiğine göre soldan sağa deterministik değerlendirme garanti altına alınmıştır:
- `hedef[indeks] = deger` ve `hedef.alan[indeks] = deger` deyimlerinde kod üretici geçici değişkenlerle bir C bloğu üretir:
  1. `_base`: Hedef taban adresi değerlendirilir.
  2. `_idx`: İndeks ifadesi değerlendirilir ve sınır denetimi yapılır.
  3. `_target`: Hedef elemanın işaretçisi çözülür.
  4. `_val`: Sağ taraftaki değer ifadesi değerlendirilir.
  5. Atama veya bileşik işlem yürütülür (`*_target = _val`).
- Bu sayede `a()[b()] = c()` ifadelerinde yan etkiler deterministik olarak `a`, `b`, `c` sırasıyla yürütülür.

---

## 5. Belirlenimci ve İnjektif Ad Dönüştürme (Name Mangling - B11)

C anahtar kelimeleri, çalışma zamanı kütüphanesi sembolleri (`p_buf`, `p_dosya_adi`, `p_girdi` vb.) ve derleyici geçici değişkenleriyle (`ptmp_...`, `lbl_...`) çakışmayı matematiksel olarak imkansız kılmak için birebir (injektif) bir ad dönüştürme şeması uygulanır:
1. **Kullanıcı Öneki (`pu_`):** Her kullanıcı tanımlayıcısına `pu_` öneki eklenir. Böylece çalışma zamanı sembolleri (`p_...`) ve geçici derleyici değişkenleri ile çakışma yaşanmaz.
2. **Alt Çizgi Kaçışı (`_u005f`):** Tanımlayıcı içindeki `_` (alt çizgi) karakteri `_u005f` olarak kaçırılır.
3. **Unicode Harf Dönüşümü (`_uXXXX`):** ASCII olmayan tüm Türkçe/Unicode harfler, `_uXXXX` biçiminde 4 basamaklı küçük harf onaltılık (hex) kod noktasına dönüştürülür:
   - `şeker` -> `pu__u015feker`
   - `_u015f` (doğrudan yazılmış ad) -> `pu__u005fu015f`
4. **Birebirlik (İnjektiflik):** Bu kaçış şeması sayesinde `ş` ile `_u015f` birbirinden tamamen farklı C sembollerine eşlenir; aynı isim alanında çakışmaları imkansızdır.

---

## 6. Aralık Döngüsü Güvenliği (`a .. b`)

`a .. b arası her i için` döngüsünde:
- Eğer `a > b` ise döngü gövdesi hiç çalıştırılmaz.
- Bitiş değeri türün en üst sınırı olduğunda (örneğin `250 .. 255 arası her i: doğal8 için`), gövde yürütüldükten sonra sayaç artırılırken taşma olmaması için döngü çıkış kontrolü gövdenin hemen bitiminde, sayacın artırılmasından ÖNCE yapılır:
  ```c
  if (p_i == end_var) break;
  p_i++;
  ```
- `devam` (`continue`) deyimleri bu bitiş denetimini atlamamak için doğrudan gövde sonundaki denetim etiketine (`goto cont_lbl;`) yönlendirilir.

---

## 7. Sabit Derleme Bayrakları

C derleyicisi çağrılırken (`cc`, `gcc` veya `clang`) aşağıdaki bayraklar SABİTTİR:
```bash
-std=c11 -O2 -ffp-contract=off -fno-fast-math <dosya>.c -o <çıktı> -lm
```
- `-std=c11`: Modern C standardı uyumluluğu.
- `-O2`: Yüksek optimizasyon ve verimli makine kodu.
- `-ffp-contract=off`: Fused Multiply-Add (FMA) birleştirmesini kapatır. Böylece donanımsal FMA ara yuvarlamaları atlamaz ve IEEE 754 başvuru yorumlayıcı sonuçlarıyla bit düzeyinde eşleşir.
- `-fno-fast-math`: IEEE 754 kurallarının korunmasını garanti eder.
- `-lm`: Standart matematik kütüphanesi bağlantısı.

---

## 8. CLI Kullanımı (`petek derle`)

```bash
# 1. Varsayılan derleme: program.c üretir ve ikiliye derler
petek derle program.bal

# 2. Özel çıktı dosyası belirleme:
petek derle program.bal -o benim_programim

# 3. Yalnızca C kaynak kodunu üretme (derleyiciyi çağırmadan):
petek derle program.bal --c
```

---

## 9. Başarım ve Diferansiyel Test Sonuçları

`test_c_arka_uc.py` test paketi 150'nin üzerinde programı otomatik olarak hem `SistemYorumlayici` hem de derlenmiş C ikilisi üzerinde diferansiyel olarak çalıştırır ve çıktılarının, çıkış kodlarının ve tuzak bloklarının birebir denkliğini doğrular.

### Başarım Karşılaştırması (`hiz_sistem.bal` - 1.000.000 iterasyonlu döngü)
- **Başvuru (SistemYorumlayici):** 1.3045 saniye
- **C11 İkilisi (`gcc -O2`):** 0.000426 saniye (0.43 ms)
- **Hızlanma Oranı:** **3063.8x**

### Tanımsız Davranış ve Bellek Doğrulaması (ASan + UBSan)
Dizi, kesit ve kalıp kullanan 25 temsili sistem programı:
```bash
gcc -std=c11 -fsanitize=undefined,address -fno-sanitize-recover=all prog.c -o prog -lm
```
komutuyla derlenip çalıştırılmış, 0 bellek hatası, 0 sızıntı/taşma ve 0 tanımsız davranışla başarıyla tamamlanmıştır.

---

## 10. Sınırlamalar ve Desteklenmeyen Yapılar

Bu aşamada bilinçli olarak kapsam dışı bırakılan ve karşılaşıldığında derleme anında açık hata veren yapılar:
- **Kalıp Eşitliği (`==`, `!=`):** C arka ucunda henüz desteklenmiyor: dizi veya kalıp eşitliği (dizi eşitliğini denetleyici reddeder).
- **Öğeleri ya da Değerleri `belki` Olan Kaplar (`dizi[belki T]`, `sözlük[K, belki V]`):** C arka ucunda henüz desteklenmiyor. Kendisi boş olabilen dizi, sözlük ve kalıp (`belki T dizisi`, `belki Nokta`) desteklenir.
- **Akış ve Görev Yapıları:** `seç`, `arı` (Aşama D ve C sonrası ele alınacaktır).
- **Açık bellek yönetimi ve dinamik serbest bırakma:** K14 açık ayırıcı Aşama E'de ele alınacaktır.
