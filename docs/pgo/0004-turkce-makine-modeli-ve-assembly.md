# PGÖ 0004: Türkçe Makine Modeli, Morfolojik Erişim Kipi ve Doğrudan x86-64 Assembly Arka Ucu

- **PGÖ Numarası:** 0004
- **Yazar(lar):** Murat Boy
- **Durum:** Revize edildi (2026-11-22): birincil arka uç C11 (kullanıcıya görünmez); doğrudan x86-64 Assembly öğretim ve deney hedefi; sistem kipi donduruldu, isteğe bağlı ileri düzey katman.
- **Tür:** Mimari | Semantik | Arka Uç
- **Hedef Sürüm:** 0.6.0+ / 0.7.0
- **Oluşturulma Tarihi:** 2026-11-22
- **Son Güncelleme:** 2026-11-22
- **Güncel kural notu (2026-12-01):** İndeksleme 0 tabanlıya geçti (`d[0]` ilk öğe, `d[-1]` son öğe, `uzaklık:` ile normal erişim negatif indeks dışında aynıdır). Bu belgedeki 1 tabanlı sıra ifadeleri (`d[1]` ilk öğe, `Sıra 0 olamaz.`, `dec` adımı vb.) tarihsel kayıttır; güncel kural `docs/DIL_TANIMI.md` §4.6 ve §10.14'tedir. Dilim de Python'daki gibi `d[a:b]` yazılır ve yarı açıktır (bitiş hariç); belgedeki `d[a .. b]` dilimleri tarihseldir.

---

## 1. Başlık ve Kısa Özet
Bu belge sistem kipinin **morfolojik erişim kipini** (`değişir` + hal ekli serbest sıra çağrısı + ayrık hedef garantisi, Kural M1–M5) ve öğretim/deney amaçlı **doğrudan x86-64 Assembly arka ucunu** (`asm_arka_uc.py`, `petek derle --hedef=asm`) tanımlar. Birincil arka uç C11'dir ve kullanıcıya görünmez (`c_arka_uc.py`; tür yazılmamış eğitim kodu için bkz. `docs/DERLEME.md`).

## 2. Durum
Revize edildi (2026-11-22). Morfolojik erişim kipi (PGÖ 0002 T3/Y4 ve PGÖ 0003 K13'te ertelenmişti) uygulanmıştır. Yön düzeltmesiyle birincil arka uç C11 oldu; doğrudan Assembly arka ucu, öğrencinin kendi kodunun hangi komutlara dönüştüğünü görmesi için öğretim ve deney hedefi olarak kalır. Sistem kipi dondurulmuştur: isteğe bağlı ileri düzey katman olarak saklanır, yeni özellik eklenmez.

## 3. Gerekçe (revize edildi)

### 3.1 Hal ekleri ve SOV sırası yüzey sözdizimidir
- Hal ekli argümanlar (`kaynaktan:`, `hedefe:`) ve serbest argüman sırası okunabilirlik ve öğretim içindir: kodu okuyan, bir argümanın kaynak mı hedef mi olduğunu ve yerinde değiştirilip değiştirilmeyeceğini adından anlar.
- Makine düzeyinde bunun bir karşılığı yoktur. System V ABI her zaman konumsaldır: argümanlar sırayla `rdi`, `rsi`, `rdx` ... yazmaçlarına konur; C'de de Assembly'de de böyledir. İç içe ifadeler de (`yazdır(ekle(karesi(x), 1))`) her derleyicide soldan sağa doğrusal komutlara açılır.
- Bu yüzden C'yi ara dil olarak kullanmak Petek'in yüzeyine İngilizce bir yapı dayatmaz.

### 3.2 Birincil arka uç neden C
1. **Taşma bayrakları:** C işlemci bayraklarına erişebilir. `__builtin_add_overflow` ve C23 `ckd_add`, gcc -O2 ile `add` + `jo` komutlarına derlenir (doğal sayılarda `jc`); Petek'in C arka ucu bunları kullanır.
2. **İki değerli dönüş:** `rax:rdx` yazmaç çiftiyle dönüş System V ABI'nin kendisidir; C derleyicileri de 16 baytlık iki alanlı yapıları (`metin`, `kesit T`, `belki T`) aynı biçimde döndürür, yığıtta paketleme gerekmez.
3. **Ayrık hedef garantisi:** Denetleyiciden (`denetle.py`) gelir, arka uçtan değil; C çıktısında `restrict` ile derleyiciye iletilebilir.
4. **Hız:** Ölçüm (2026-11-22, gcc -O2): 2 milyonluk Eratosthenes eleği C'de 12,0 ms, doğrudan Assembly'de 35,6 ms (3,0× yavaş); 3 milyon işlev çağrısı C'de 10,5 ms, Assembly'de 43,8 ms (4,2× yavaş).
5. **Taşınabilirlik:** Doğrudan Assembly arka ucu yalnız Linux x86-64'te çalışır; C her platformda derlenir.

---

## 4. Ayrıntılı Tasarım

### 4.1 Türkçe Morfolojik Erişim Kipi ve Hal Ekli Rol Modeli (PGÖ 0003 K13 Çözümü)

Sistem kipinde bir verinin bir işleve hangi rolle girdiği ve yerinde değiştirilip değiştirilemeyeceği C tarzı işaretçilerle değil, **imzadaki `değişir` erişim kipi** ve **çağrıdaki Türkçe hal ekleri / UFCS** ile belirlenir:

#### Kural M1 — Varsayılan Salt Okunurluk (Gözlem / Kaynak)
İmzada `değişir` niteleyicisi taşımayan her parametre (skaler, dizi, kesit, kalıp) işlev gövdesi içinde **salt okunurdur**:
```petek
# kip: sistem
işlev toplam(diziden: tam32 dizisi) tam32 döndürür:
    # diziden[1] = 99      --> DERLEME HATASI: salt okunur parametre değiştirilemez
    # diziden.ekle(10)     --> DERLEME HATASI: salt okunur parametre üzerinde değiştiren işlem çağrılamaz
    değişken t: tam32 = 0
    diziden içinde her x için:
        t += x
    döndür t
```

#### Kural M2 — Açık Yerinde Değiştirme (`değişir` + Yönelme/Belirtme Rolü)
Bir işlev kendisine verilen diziyi, kalıbı veya skaler değişkeni yerinde değiştirecekse, parametre türünden önce bağlamsal **`değişir`** (ASCII ikizi: `degisir`) niteleyicisini kullanmak zorundadır:
```petek
# kip: sistem
işlev uçları_ekle(diziye: değişir tam32 dizisi, baş: tam32, son: tam32):
    diziye.ekle(baş)
    diziye.ekle(son)

işlev takas(a: değişir tam32, b: değişir tam32):
    değişken geçici: tam32 = a
    a = b
    b = geçici

işlev aktar(kaynaktan: kesit tam32, hedefe: değişir tam32 dizisi):
    kaynaktan içinde her öğe için:
        hedefe.ekle(öğe)
```

#### Kural M3 — Hal Ekli Serbest Sıra Çağrısı ve UFCS Uyumu
Türkçede hal ekleri kelimenin rolünü açıkça işaretlediği için çağrı yerinde argüman sırası serbesttir ve hal ekli argümanlar kök parametre adıyla da (`kaynak` ↔ `kaynaktan:`, `hedef` ↔ `hedefe:`, `dizi` ↔ `diziye:`) eşleşir:
```petek
# Aşağıdaki üç çağrı anlamsal ve üretilen makine kodu olarak birebir aynıdır:
aktar(kaynaktan: a, hedefe: b)
aktar(hedefe: b, kaynaktan: a)
a.aktar(hedefe: b)
```

#### Kural M4 — Çağrı Yeri Sol-Değer ve Ayrık Hedef Garantisi
1. **Sol-Değer Zorunluluğu:** `değişir` bir parametreye yalnızca değiştirilebilir bir sol-değer (değişken, değiştirilebilir dizi elemanı veya kalıp alanı) verilebilir. `sabit` değişkenler, salt okunur parametreler veya geçici ifadeler (`[1, 2]`, `5`, `f()`) `değişir` parametreye verilemez.
2. **Ayrık Hedef Garantisi (Disjoint Borrow):** Aynı işlev çağrısında `değişir` bir parametreye verilen argümanın kök değişkeni, aynı çağrıdaki **başka hiçbir argümanın** (ister `değişir` ister salt okunur olsun) kök değişkeniyle aynı olamaz:
   ```petek
   aktar(kaynaktan: d, hedefe: d)   # DERLEME HATASI: 'd' aynı çağrıda hem hedef hem kaynak olamaz!
   takas(x, x)                      # DERLEME HATASI: 'x' aynı çağrıda iki ayrı 'değişir' parametreye verilemez!
   ```
   *Kazanç:* Hedef ve kaynak argümanların bellekte çakışmadığı derleme zamanında denetleyicide (`denetle.py`) kanıtlanır. Garanti arka uçtan bağımsızdır: C arka ucunda `restrict` ile derleyiciye iletilebilir, Assembly arka ucunda da aynı varsayımla kod üretilebilir.

#### Kural M5 — Fiil Çatısı Sözleşmesi
Yerleşik ve standart kütüphane işlemlerinde Türkçe fiil çatısı, mutasyon davranışını doğrudan kodlar:
- **Saf (Yeni Değer Üreten — Ortaç / Yalın Dönüşüm):** `ekli(d, x)`, `kopya(d)`, `sırala(d)`, `tersle(d)`, `süz(d, f)` → kaynağı değiştirmez, yeni değer üretir.
- **Yerinde Değiştiren (Dönüşlü / Edilgen Çatı veya `-e` Hedefli Eylem):** `d.ekle(x)`, `d.çıkar()`, `d.temizlen()`, `d.sıralan()`, `d.terslen()`, `d.süzül(f)`, `d.tekilleş()` → nesneyi yerinde değiştirir; salt okunur parametre veya `sabit` üzerinde çağrılması derleme hatasıdır.

---

### 4.2 Petek x86-64 Donanım ve Assembly Modeli (Petek ABI)

`asm_arka_uc.py` (öğretim ve deney hedefi), Petek AST'sini (`denetle.py` tarafından türleri ve erişim kipleri doğrulandıktan sonra) C'ye uğramadan doğrudan **GNU Assembler (`.intel_syntax noprefix`) uyumlu x86-64 Assembly (`.s`)** koduna ve çalıştırılabilir ELF ikilisine derler. Aşağıdaki kalıplar öğrencinin işlemcide ne olduğunu görmesi içindir; C derleyicileri (gcc -O2) aynı denetimler için aynı komut kalıplarını üretir (bkz. §7).

#### 1. Donanım Taşma Bayraklarıyla (`JO` / `JC`) Tek Komutta Tuzaklı Aritmetik
Assembly arka ucu işlemcinin taşma bayraklarını doğrudan kullanır (C arka ucunda `__builtin_add_overflow` / `ckd_add` aynı `add` + `jo` dizisine derlenir):

- **İşaretli Tam Sayılar (`tam8`, `tam16`, `tam32`, `tam64`):**
  ```nasm
  add  rax, rcx
  jo   _p_tuzak_tasma     ; Donanım Overflow Flag (OF=1) ise doğrudan tuzak!
  ```
  Dar türlerde (`tam8`, `tam16`, `tam32`) işlem kendi bit genişliğinde (`al`/`ax`/`eax`) veya 64-bit üzerinden yapılıp `movsx` + sınır/bayrak kontrolüyle tek dallanmada doğrulanır.
- **Doğal Sayılar (`doğal8`, `doğal16`, `doğal32`, `doğal64`):**
  ```nasm
  add  rax, rcx
  jc   _p_tuzak_tasma     ; Donanım Carry Flag (CF=1) ise doğrudan tuzak!
  sub  rax, rcx
  jc   _p_tuzak_tasma     ; Donanım Borrow Flag (CF=1) ise (0 altı çıkarma) doğrudan tuzak!
  ```

#### 2. 1-Tabanlı Sıra Denetimi (`dec` + `cmp` + `jae`)
Petek'in kilitli **1-tabanlı sıra modeli (`1 <= i <= N`)** x86-64'te şu 3 komutluk diziye indirgenir:

```nasm
dec  rcx                  ; 1-tabanlı sıra (1..N) -> 0-tabanlı donanım ofseti (0..N-1)
cmp  rcx, rdx             ; rdx = dizi uzunluğu (N)
jae  _p_tuzak_indeks      ; İşaretsiz karşılaştırma: i <= 0 ise (i - 1) çok büyük bir
                          ; işaretsiz sayı olur; i > N ise (i - 1) >= N olur. İkisi de bu dallanmada yakalanır.
```
Tek dallanma 1-tabanlılıktan gelmez: 0-tabanlı sınır denetimi de işaretsiz karşılaştırmayla tek `cmp` + `jae`'dir. 1-tabanlı sıra fazladan bir `dec`/`sub` gerektirir ya da bu adres ofsetine katlanır; donanım avantajı yoktur. 1-tabanlı sayma öğretim için seçilmiş kilitli bir karardır. 0-tabanlı `uzaklık:` erişimi `dec`'siz `cmp` + `jae` üretir.

#### 3. Yazmaç Çifti (`rax:rdx`) ile `metin`, `kesit T` ve `belki T`
System V x86-64 ABI, iki tamsayı alanlı 16 baytlık yapıları **`(rax, rdx)` yazmaç çiftinde** döndürür; C derleyicileri de aynısını yapar. Petek'in temel türleri bu standart kurala şöyle eşlenir:

| Petek Türü | Boyut | `rax` (1. Yazmaç) | `rdx` (2. Yazmaç) | Açıklama |
| :--- | :---: | :--- | :--- | :--- |
| `tam8..tam64`, `doğal8..doğal64` | 1–8 B | Değer (`al`..`rax`) | — | Sabit genişlikli tamsayı |
| `mantık`, `karakter` | 1 / 4 B | `0`/`1` (`al`), Unicode (`eax`) | — | Mantıksal / UTF-32 skaler |
| `gerçek32`, `gerçek64` | 4 / 8 B | `xmm0` (SSE2) | — | IEEE 754 kayan nokta |
| `metin` | 16 B | `veri` (`const uint8_t*`) | `uzunluk` (`uint64_t` bayt) | `\0` bağımsız UTF-8 dilimi |
| `kesit T` | 16 B | `veri` (`const T*`) | `uzunluk` (`uint64_t` öğe) | Sıfır kopyalı görünüm |
| `belki T` (skaler ≤ 8 B) | 16 B | `var_mı` (`0` veya `1`) | `değer` (`T`) | `boşsa` için `test rax, rax` + `jz` |
| `değişir T` (parametre) | 8 B | Hedef bellek adresi (`T*`) | — | Doğrudan yerinde okuma/yazma |

#### 4. CLI Entegrasyonu (`petek derle`)
- `petek derle dosya.bal` → Varsayılan: C üzerinden yerel koda derleme. Tür yazılmamış eğitim kodu tür çıkarımıyla derlenir (`docs/DERLEME.md`); `# kip: sistem` dosyaları C11 arka ucuyla.
- `petek derle --hedef=asm dosya.bal` (veya `petek derle --asm dosya.bal`) → Öğretim/deney: doğrudan `asm_arka_uc.py` üzerinden x86-64 Assembly (`.s`) üretir ve `/usr/bin/as` + bağlayıcı ile yerel ikiliye derler (yalnız Linux x86-64).
- `petek derle --hedef=asm --yalnızca-asm dosya.bal` → Yalnızca açıklamalı `.s` Assembly kaynak dosyasını üretir.

---

## 5. Geriye Uyum
- **Eğitim Kipi (`# kip: eğitim` / varsayılan):** Hiçbir değişiklik yoktur; tüm mevcut `.bal` programları ve 12 derslik öğretici aynen çalışır.
- **Sistem Kipi (`# kip: sistem`):** Mevcut salt okunur parametre davranışı varsayılan olarak korunur; `değişir` niteleyicisi geriye dönük hiçbir mevcut sistem kipi testini kırmadan yerinde parametre mutasyonunu ve hal ekli serbest sıra çağrısını açar.

## 6. Öğretim Etkisi
- Öğrenci C'deki `*p`, `&x`, `int **pp` işaretçi aritmetiği bataklığına girmeden, kendi ana dilindeki **"kaynaktan oku, hedefe (`değişir`) yaz"** ayrımıyla bellek güvenliğini ve değer/referans farkını öğrenir.
- `petek derle --hedef=asm --yalnızca-asm` komutuyla öğrenci yazdığı Türkçe Petek kodunun işlemcide hangi `mov`, `add`, `jo`, `cmp`, `jae` komutlarına dönüştüğünü Türkçe açıklamalarla doğrudan inceler.

## 7. Revizyon Notu (2026-11-22)
- Yön düzeltmesiyle birincil arka uç C11 oldu (kullanıcıya görünmez); doğrudan Assembly öğretim ve deney hedefi; sistem kipi donduruldu.
- İlk sürümdeki şu iddialar yanlıştı ve düzeltildi: C'nin taşma bayraklarına erişemediği (§3.2, §4.2.1); 1-tabanlı saymanın donanım avantajı (§4.2.2); `rax:rdx` dönüşünün C'ye üstünlük olduğu (§4.2.3); hal eklerinin ve SOV sırasının makine düzeyinde karşılığı olduğu (§3.1); ayrık hedef garantisinin C'de ifade edilemediği (M4).
- Doğrulama: gcc 16.2 -O2 çıktısında `__builtin_add_overflow` ve `ckd_add` → `add` + `jo`; 0-tabanlı denetim `cmp` + `jae`, 1-tabanlı fazladan `sub`; iki alanlı yapı `rax:rdx`'te döner.
- M1–M5 dil kuralları değişmedi.
