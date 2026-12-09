# Tür Yazmadan Derleme (`petek derle`)

Petek'te Python'a benzeyen Türkçe eğitim kodunu **hiç tür yazmadan** yerel makine koduna derleyebilirsin. Türleri derleyici kendisi çıkarır. Arka planda C kodu üretilir ve bilgisayarındaki C derleyicisiyle (`cc`, `gcc` ya da `clang`) derlenir; C kodunu görmen gerekmez.

Temel kural: **derlenmiş program, yorumlayıcıyla (`petek program.bal`) aynı çıktıyı verir.** Derleyici bir programı güvenle derleyemiyorsa yanlış kod üretmez; hangi satırda neyin desteklenmediğini söyler ve programı yorumlayıcıda çalıştırmanı önerir.

## Kullanım

```bash
petek derle program.bal              # ./program adında yerel ikili üretir
petek derle program.bal -o hizli     # ikiliye ad ver
petek derle program.bal --c          # üretilen C dosyasını da bırak (hata ayıklama için)
petek derle program.bal --hızlı-gerçek   # gerçek sayılar double: çok daha hızlı, son basamaklar ayrılabilir
```

Gerçek (ondalıklı) sayı kullanan programlar, yorumlayıcıyla aynı sonucu vermek için **libmpdec** kütüphanesini kullanır; bu, Python'ın kendi `decimal` modülünün kütüphanesidir. Linux'ta çoğunlukla Python ile birlikte kuruludur. Kurulu değilse paketi kur (Arch/CachyOS: `mpdecimal`, Debian/Ubuntu: `libmpdec-dev`) ya da `--hızlı-gerçek` kullan. Yalnız tam sayı kullanan programlar bu kütüphaneye bağlanmaz.

Depodan çalıştırıyorsan `petek` yerine `python3 ana.py` yaz. `--c` ile bırakılan C dosyasını kendin derlersen `petek derle`'nin bayraklarını kullan: `cc -std=c11 -O2 -ffp-contract=off -fno-fast-math -fno-optimize-sibling-calls program.c -o program -lmpdec -lm` (son bayrak kuyruk özyinelemesinin sonsuz döngüye dönüşmesini önler).

## Örnek ve hız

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

| Program | Yorumlayıcı | Derlenmiş | Hızlanma |
|---|---|---|---|
| Yukarıdaki program | 727 ms | 0,4 ms | yaklaşık 1.900× |
| 300 binlik Eratosthenes eleği (tür yazılmamış) | 4.152 ms | 2,5 ms | yaklaşık 1.650× |
| 1 milyon kez `t = t + i / 4` (gerçek sayılar) | 3.245 ms | 124 ms | yaklaşık 26× |
| Aynısı, `--hızlı-gerçek` ile | 3.245 ms | 1,3 ms | yaklaşık 2.500× |

İlk üç satırda çıktılar birebir aynı. `--hızlı-gerçek` hızlıdır ama birikmiş yuvarlama son basamakları değiştirebilir: örneğin 300 bin kez çarpılıp toplanan bir değer yorumlayıcıda `101515.118177628`, `--hızlı-gerçek` ile `101515.118178522` çıktı (ölçüm: 2026-11-23, gcc -O2).

## Türler nasıl çıkarılır?

- `değişken x = 5` → tam sayı; `değişken y = 2.5` ya da `x / 2` → gerçek sayı. Gerçek sayı değişkeni, yorumlayıcıdaki gibi o anki değeri tamsa tam tutar: `6 / 3` tam `2`'dir, `7 / 2` ondalık `3.5`'tir; `//` her zaman tam sayı verir.
- Bir değişkenin programın tamamında tek bir türü vardır. Bir yerde gerçek sayı alıyorsa baştan gerçek olur (`t = 1` sonra `t = t + 0.5`). Yazdırırken fark görünmez: tam değerli gerçek sayı `1` diye yazılır.
- Liste öğeleri ve sözlük anahtar/değerleri tek türlü olmalıdır: `[1, 2.5]` gerçek sayı listesi, `{"a": 1, "b": 2.5}` metinden gerçek sayıya sözlüktür; `[1, "a"]` ya da `{"a": 1, "b": "x"}` derlenemez. Boş liste `[]` ve boş sözlük `{}` türünü sonraki `ekle` ya da atamalardan alır.
- Listeler, sözlükler ve kalıp nesneleri Python'daki gibi paylaşılır: `b = a` sonrası ikisi aynı nesnedir. Aynı liste ya da sözlüğü gösteren bütün değerler birlikte genişler (`ekle(b, 2.5)` veya `b["y"] = 2.5`); kalıp alanları da bütün atama ve kurucu kullanımlarından tek tür çıkarır (`tam`→`gerçek`, `T`→`belki[T]`). İşleve verilen ve işlevden dönen nesneler için de aynısı geçerlidir.
- İşlev parametrelerinin türü çağrıldıkları yerden çıkarılır. Bir işlev farklı türlerle çağrılırsa (`göster(5)`, `göster("arı")`) her tür birleşimi için ayrı derlenir.
- Eğitim kapsam kuralı aynen geçerlidir: işlev içinde `değişken` yazmadan yapılan atama, aynı adlı bir küresel değişken varsa onu günceller.
- Değerlendirme sırası yorumlayıcıdaki gibi soldan sağadır: `g + artır()` önce `g`'yi okur; `yazdır` önce bütün argümanlarını hesaplar, sonra yazar.

## Şimdilik desteklenenler

- Sayılar, metin (Türkçe harflerle, karakter cinsinden `uzunluk` ve `m[i]`), mantık değerleri, **`boş` değeri** (ve `boş` olabilen değişkenler/listeler/sözlükler/kalıplar, değersiz `değişken x` bildirimi), tek türlü listeler, **iç içe listeler** (`[[1, 2], [3]]`, 16 kata kadar), **ekleme sıralı sözlükler** (`{"a": 1}`, `{}`, iç içe sözlük ve liste bileşimleri) ve **`kalıp`/`hücre` nesneleri** (kendiliğinden ya da `kur`/`başlat`/`oluştur` kurucusu, açık/örtük `bu`/`kendisi`, metotlar, bağlı metot değerleri `f = s.artir`, öz-yinelemeli bağlı liste/ağaç/graf alanları, monomorflaştırmayla çok biçimlilik).
- Değişken, atama, bileşik atama (`+=` ..., `l[i] += ...`, `s[k] += ...`, `o.alan += ...`), aritmetik, karşılaştırma (listelerde, sözlüklerde sıradan bağımsız, kalıplarda kimlik ve `boş` ile `==`, `!=`, `içinde` ve `değerine göre` dahil), `boşsa` boş-birleştirme, `ve`/`veya`/`değil`.
- Metin eşitliği harfi harfine (`"Arı" == "arı"` yanlış), sıralaması Türk alfabesiyle (`"ş" > "z"`), yorumlayıcıyla aynı.
- Doğruluk kuralı yorumlayıcıyla aynı: `boş`, `0`, `0.0`, `""`, `[]`, `{}` yanlış sayılır; `0 veya 5` → `5`, `boş veya 5` → `5`.
- `eğer`/`değilse`/`yoksa eğer`, `iken`, `olana kadar`, `kez tekrarla`, `sürekli tekrarla`, `a .. b arası her i için` (adım dahil), listede/metinde/sözlükte `her` (`her k içinde s:` ve `her k, v içinde s:`), `kır`, `devam`.
- `değerine göre` seçimi, `ise ... yoksa` ifadesi, küme kurucu (liste, metin ya da sözlük üzerinde), biçimli metin (`"{x}"`, liste, sözlük, `boş` ve işlev de olur), liste birleştirme (`a + b`), işlevler (özyineleme, çıplak `döndür` ve değer döndürmeden bitince `boş` dönüşü dahil), **`=>` kısa işlevler ve kapanışlar** (`(x) => x * 2`, iç içe kapanışlar, işlevi değer olarak geçirme/döndürme/listede ve sözlükte saklama), `->` boru hattı ve `x.çift_mi()` gibi çağrılar.
- Yerleşikler: `yazdır` (ifade olarak `boş` döndürür), `uzunluk`, `ekle`, `çıkar`, `sil`, `anahtarlar`, `değerler`, `eşle`, `süz`, `süzül`, `hepsi_mi`, `herhangi_mi`, `toplam`, `en_büyük`, `en_küçük`, `mutlak`, `karekök`, `çift_mi`, `tek_mi`, `boş_mu`, `değer_al`, `metin`, `sayı` (`sayı("1,75")` ve yazıyla `sayı("kırk iki")` dahil), `aralık`, `rastgele`; **Aşama 3.1a:** `tür`, `doğrula`, `hata_fırlat`, `ters`, `ekli`, `kırp`, `böl`, `birleştir`, `değiştir`, `başlar_mı`, `biter_mi`, `yuvarla` (basamak sabit bir tam sayı olmalı; `ROUND_HALF_UP`), `ortalama`, `çarpım`, `taban`, `tavan`, `pozitif_mi`, `negatif_mi`, `asal_mı`, `tam_mı`, `sayı_mı`, `metin_mi`, `dizi_mi`, `sözlük_mü`, `mantık_mı`; **Aşama 3.1b:** `sırala` (liste, metin; ters bayrağı `sırala(l, doğru)` ve anahtar işlevi `sırala(l, (x) => -x)`; eşit öğelerin sırası korunur), `büyük_harf`, `küçük_harf` (Türkçe `i`/`İ`, `ı`/`I` dahil bütün Unicode harfleri, yorumlayıcıyla aynı); **Aşama 3.1c:** `ek` ve metin içi ekler (`"{şehir:den} geldim"`, `"{n:ten}"`; ses uyumu, kaynaştırma, yumuşama, özel adda ve sayıda kesme işareti, sayıların okunuşu yorumlayıcıyla aynı); **Aşama 3.4:** `içerir_mi` (metin, liste, sözlük, skaler/boş), `sayı_yaz`/`sayı_okunuşu` (Türkçe okunuş, kentilyona ve 15 ondalık basamağa kadar), `yazıdan_sayı`, `tekil` (saf kopya), yerinde çatı yerleşikleri (`tekilleş`, `terslen`, `temizlen`, `sıralan`) ve dosya işlemleri (`dosya_oku`, `dosya_yaz`, `dosya_ekle`, `dosya_var_mı`, `dosya_sil`, `petek_oku`, `petek_yaz`; UTF-8, evrensel satır sonu ve `dene`/`yakala` uyumlu hata tuzakları); **Aşama 4.1:** yerleşik sabit `PI`/`pi` (kullanıcı gölgeleyebilir), metin kodlama (`bayt_sayısı`, `baytlar`, `karakter_sayısı`, `karakterler`), trigonometri (`sinüs`, `kosinüs`, `tanjant`), yakınlık (`yakın_mı`), sıfıra doğru kesme bölme (`kes_böl`, `kes_kalan`), bit işlemleri (`bit_ve`, `bit_veya`, `bit_özel_veya`, `bit_değil`, `sola_kaydır`, `sağa_kaydır`), zaman ve bekleme (`zaman`, `zaman_damgası`, `bekle`), bağımsız derin kopya (`kopya`, döngüsel kalıp grafikleri dahil) ve koleksiyon cebiri (`say`, `grupla`). Aynı adda kendi işlevini yazarsan seninki kullanılır.
- **Adlı argümanlar ve varsayılan parametreler (Aşama 3.2b):** `işlev selam(ad, ek = "!")`, `selam(ek: "?", ad: "Can")`, kalıp kurucularında ve metotlarında da (`Nokta(y: 4)`, `k.topla(c: 1)`); yerleşiklerde `çıkar(l, sıra: 2)`, `sırala(l, ters: doğru)`. Varsayılan değer yorumlayıcıdaki gibi her çağrıda ve işlevin tanım ortamında hesaplanır (`işlev f(x, y = x)` küresel `x`'i görür); bilinmeyen ya da yinelenen ad, eksik ya da fazla argüman hataları yorumlayıcıyla aynı iletiyle durur.
- **Çağrı engelleme eki (`)ma(koşul)` / `)me(koşul)`):** `vur()ma(yaş < 18)`, `kaydet(isim, yaş)me(isim == boş)`, `oyuncu.vur(hedef)ma(mermi == 0)` ve `isim |> kaydet(yaş)me(isim == boş)` derlemede tam desteklenir. Önce koşul değerlendirilir; doğruysa alıcı/hedef/argümanlar hiç çalışmadan kısa devreyle `boş` döner, sonuç türü otomatik olarak `belki[T]` (veya `boş`) çıkarılır ve `boşsa` ile doğal olarak birleşir.
- **Çoklu atama, seçim desenleri ve değer üreten seçim (2026-11-30):** `a, b = b, a`, `değişken ilk, ikinci = 1, 2`, `l[0], l[2] = l[2], l[0]`, dizi ya da metin çözme (`x, y, z = l`; uzunluk tutmazsa yorumlayıcının iletisiyle durur ve `dene` ile yakalanır), `85 .. 100 ise` / `"muaf", "izinli" ise` / `1 .. 3, 10 ise` desenleri (sayı ve Türkçe sıralı metin aralıkları), `sonuç = puan değerine göre:` ve `seç x:` değer üreten seçimi; ayrıca `;` deyim ayırıcı ve boru hattında `_`. Derleme hattı bunları tür çıkarımından önce bildiği yapılara indirger (geçici değişkenler, `eğer` zinciri, şart ifadesi); değer üreten seçim bir atamanın, tanımın ya da `döndür`ün bütün değeriyse ek maliyeti yoktur, öteki yerlerde (bir dalın değeri yine seçimse, `l[i] =`, `x +=`) küçük bir kapanışla çalışır. Dizi ya da metin olmayan bir değeri çözme (`a, b = 5`) ve `boş` olabilen aralık uçları açıkça reddedilir.
- **Hata yakalama (Aşama 3.3):** `dene ... yakala e`, `aksilik olursa e`, değişkensiz `yakala` (ileti `hata` değişkenine bağlanır), iç içe `dene`, `dene` içinden `döndür`/`kır`/`devam`. İç içe işlev çağrılarının derininden gelen hatalar da yakalanır (`hata_fırlat`, `doğrula`, sıfıra bölme, sınır dışı sıra, `sayı("abc")` ...); yakalanan ileti yorumlayıcıdakinin aynısıdır. Yakala değişkeni düz atama gibi bağlanır: işlevin içinde aynı adlı bir küresel varsa ona yazılır.
- **Modül sistemi (Aşama 3.5):** üst düzey (ve üst düzey `dene`/`yakala` içindeki) `kullan "modül"` ve `kullan "modül" olarak m`, geçişli modüller, aynı modülü birden çok takma adla bağımsız yükleme, yorumlayıcıyla birebir anlık görüntü (snapshot) / kapanış ayrımı (`m.sayaç` vs `m.artır()`), paylaşılan liste/sözlük/kalıp, modül işlev ve kalıplarında özgün görünen adlar ve çok dosyalı hata konumları.
- **Dilimleme (Aşama 3.2a):** `l[1:4]`, `m[:3]`, `l[-2:]`, `l[4::-1]`, `l[::2]` (liste ve metin; Python'daki gibi 0 tabanlı ve yarı açık, bitiş hariç; sınır `boş` ise verilmemiş sayılır; hatalar ve taşan sınırların kırpılması yorumlayıcıyla aynı).
- Girdi: `oku`/`girdi` (istemi yazar, bir satır okur; girdi bitince boş metin) ve `sayı_oku` (geçerli bir sayı girilene dek yeniden sorar). Satır sonu ve hata iletileri yorumlayıcıyla aynı.
- Gerçek sayılar yorumlayıcıyla birebir aynı hesaplanır: 28 basamak ondalık (`0.1 + 0.2 == 0.3` doğru), yazdırma en çok 15 anlamlı basamak.
- **Kümeler:** `{1, 2, 3}`, `küme()`, `küme(dizi | metin | sözlük | küme)`, `x içinde A`, `uzunluk`, `her x içinde A` (ekleme sırasıyla, anlık görüntü üzerinde), `A == B` (sıradan bağımsız), `ekle`, `çıkar`/`sil` (yoksa yorumlayıcının iletisiyle durur), `birleşim`, `kesişim`, `fark`, `alt_küme_mi`, `küme_mi`, `kopya`; `toplam`, `ortalama`, `çarpım`, `en_büyük`, `en_küçük`, `sırala`, `eşle`, `süz`, `say`, `grupla`, `hepsi_mi`, `herhangi_mi` kümeyi elemanlarının dizisi olarak alır. Yazdırma (`{1, 2}`, boş küme `küme()`) ve eleman sırası yorumlayıcıyla aynıdır. Elemanlar tek türlüdür (tam ile gerçek ya da tam ile kesir bir arada olabilir); kalıp nesneleri kimlikleriyle eleman olur.
- **CSV:** `csv_oku(yol, ayraç)` ve `csv_çöz(metin, ayraç)` yorumlayıcıdaki kurallarla (ayraç tanıma, Excel'in `sep=` satırı, BOM, tırnaklı ve satır aşan alanlar, satır numaralı hatalar, sayıya benzeyen alanların dönüşümü, UTF-8 olmayan dosyada Excel ipucu) başlık satırı anahtar olan sözlüklerin dizisini verir. Alanlar çalışma anında `boş`, sayı ya da metin olabilir (derleyicide "CSV değeri"): yazdırma, `==` ve `<` gibi karşılaştırmalar, aritmetik (`toplam += satır["bal"]`, `satır["ad"] + "!"`), `boşsa`, doğruluk, `ve`/`veya`, `sayı(...)`, `metin(...)`, `tür`, `sayı_mı`/`metin_mi`/`tam_mı`, `ek`, sözlük anahtarı ve değeri, liste öğesi, kalıp alanı, işlev argümanı ve `grafik_çiz` yorumlayıcıdaki gibi çalışır; tür uyuşmazlığı (`"abc" - 1`, `boş + 1`) yorumlayıcının iletisiyle durur ve `dene` ile yakalanır.
- **Metin çubuk grafiği:** `grafik_çiz(sözlük | dizi, genişlik, başlık)`; çubuk uzunlukları tam sayı ve kesir değerlerde kesin kesirle, gerçek sayılarda libmpdec ile yorumlayıcıdaki gibi yuvarlanır; boş, negatif ya da sayı olmayan değer, boş veri ve geçersiz genişlik aynı iletiyle durur.
- **Kesirler:** `kesir(1, 3) + kesir(1, 6)` → `1/2`, `kesir("3/4")`, `kesir(0.25)` → `1/4`, `pay`, `payda`, `kesir_mi`; kesirle `+ - * / // % **` (tam sayı üs), kesin karşılaştırma (gerçek sayıyla da: `kesir(1, 2) == 0.5` doğru), kesirle gerçek sayı işlemi gerçek sayı verir. Kesirler sözlük anahtarı, liste öğesi ve kalıp alanı olabilir; `toplam`, `ortalama`, `çarpım`, `en_büyük`, `en_küçük`, `sırala`, `tekil`, `sayı`, `yuvarla`, `mutlak`, `taban`, `tavan`, `karekök`, trigonometri, `çift_mi`, `kes_böl`, `yakın_mı`, `ek`, `sayı_yaz` (`"dörtte üç"`) ve `biçimle` kesirle çalışır. Bir değişken tam sayıyla başlayıp kesir tutabilir (`toplam = 0`, sonra `toplam += kesir(1, 2)`); değer çalışma anında kendi türünü (`tür(x)`) korur.
- Hatalar yorumlayıcıdakiyle aynı iletiyle durur: tanımlanmamış ya da henüz atanmamış değişken, sınır dışı sıra, sıfıra bölme, `l[2.5]` gibi tam olmayan sıra, adımı 0 olan döngü.

## Henüz derlenmeyenler

Karışık türlü sözlük (`{"a": 1, "b": "x"}`), kalıp dışında dinamik yeni alan ekleme (`o.yeni = 1`), kalıbı ya da yerleşiği değer olarak geçirme, `=>` kısa işlevde varsayılan parametre, işlev değerine (kapanışa) adlı argüman, varsayılanlı işlevi değer olarak geçirme, dinamik/koşullu/döngüsel `kullan` ve modül nesnesini değer olarak geçirme (`x = m`, `f(m)`, `m.yeni = 1`), listeler/sözlükler/kalıplar arası sıralama (`<`, `>`), kendini içeren döngüsel liste/sözlük veya işlev türü, arı/kuyruk, çizim, JSON işlemleri. CSV değerinde: metin ya da liste bekleyen yerleşikler (`uzunluk(satır["ad"])`, `büyük_harf(...)`; önce `metin(...)` ile dönüştür), kesirle ya da mantık değeriyle işlem. Kümede: karışık türlü küme (`{1, "a"}`), `A < B`, `A + B` (yorumlayıcıda da hata), boş olabilen kümeyle dizi işlevleri. Kesirde: kesir üs (`2 ** kesir(1, 2)`; sonucun türü üssün değerine bağlı), aynı değişkende ya da listede hem kesir hem gerçek sayı (`x = kesir(1, 2)` sonra `x = 0.5`), seçim aralığında kesir. Bu programlar yorumlayıcıda çalışmaya devam eder.

## Bilinen farklar

Derlenmiş program bu durumlarda sessizce farklı sonuç vermez; açık bir iletiyle durur:

- **Tam sayı değişkenleri 64 bittir.** Yorumlayıcıda tam sayılar sınırsızdır; derlenmiş programda tam sayı değişkeninde 64 biti aşan bir hesap "Tam sayı 64 bit sınırını aştı" iletisiyle durur. Gerçek sayı değişkeninde ve `sayı(...)` sonucunda tam değerler 38 basamağa kadar kesin tutulur (`10.0 ** 20` bütün basamaklarıyla yazılır). 64 biti aşan gerçek sayı dilim sınırı (`l[1:10.0 ** 30]`) da aynı iletiyle durur; yorumlayıcı böyle bir sınırı kırpar.
- **Kesirlerin payı ve paydası 64 bittir.** Aşan sonuç "Kesrin payı ya da paydası 64 bit sınırını aştı" iletisiyle durur (ör. `1/1 + 1/2 + ... + 1/50` toplamı); yorumlayıcıda kesirler sınırsızdır.
- **Kesir tutabilen değişkendeki tam sayının bölünmesi:** tam sayıyla başlayıp kesir de tutabilen bir değişken o an tam sayı tutarken tam bölünmeyen bir sayıya bölünürse (`y = 7` ... `y / 2`) yorumlayıcı ondalık sayı verir; derlenmiş program "Bu bölme derlenmiş programda kesir değil ondalık sayı verirdi" iletisiyle durur. `kesir(y) / 2` kesin sonucu verir.
- **Negatif tam sayı üssü** değişkenle verilirse (`2 ** e`, `e = -1`) derlenmiş programda durur; yorumlayıcıda 0.5 verir. Sabit negatif üs (`2 ** -1`) yorumlayıcıdaki gibi çalışır.
- **`sayı` ve `sayı_oku`** alt çizgili (`"1_000"`) ya da Latin dışı rakamlı sayı yazımlarını tanımaz; rakamlarla ve yazıyla yazılmış sayılar (`"42"`, `"3,5"`, `"kırk iki"`) tanınır.
- **`rastgele`** her çalıştırmada farklı sayılar üretir (yorumlayıcıdaki gibi); iki motorun ürettiği sayılar elbette aynı değildir.
- **Küresel değişkenden önce işlev ataması**: işlev, ana programda henüz tanımlanmamış bir küresele atama yaparsa yorumlayıcıda atama işleve yerel kalır; derlenmiş program durur.
- **Latin alfabesi dışında harf içeren metinleri sıralama** (`<`, `>`, `sırala`; örn. Yunanca) durur. Eşitlik ve emojiler sorunsuzdur.
- **Bilinen farklar `dene` ile yakalanmaz.** Bu listedeki durumlarda derlenmiş program `dene` içinde de durur: yorumlayıcı orada hata vermeyeceği (ya da başka bir hata vereceği) için yakalamak sonucu sessizce değiştirirdi.
- **Çok derin özyineleme.** Yorumlayıcı yaklaşık 2.000 iç içe çağrıdan sonra "... kendini çok fazla çağırdı" hatası verir ve bu hata `dene` ile yakalanabilir. Derlenmiş program çok daha derine iner (8 MB yığında on binlerce çağrı); sonsuz özyineleme yığını taşırıp iletisiz çökmeden "... derlenmiş programın yığın sınırı aşıldı" iletisiyle durur. Bu durum `dene` ile yakalanmaz.
- **Uyarılar** (işlev içinde küresel değiştirme, boş aralık) derlenmiş programda yazılmaz; yalnız yorumlayıcıda görünür.
- **`--hızlı-gerçek` ile** gerçek sayılar double olur: birikmiş yuvarlama son basamakları ve nadiren `//` ya da `%` sonucunu değiştirebilir; kesirle gerçek sayı karşılaştırması da double duyarlığındadır. Rastgele sınamada gerçek sayı kullanan programların yaklaşık %2'sinde görüldü; varsayılan (ondalık) derlemede hiç görülmedi.

## Yol haritası

- **Aşama 4.1 (tamamlandı):** `PI`/`pi` sabiti, `petek_oku`/`petek_yaz`, `bayt_sayısı`/`baytlar`/`karakter_sayısı`/`karakterler`, `sinüs`/`kosinüs`/`tanjant`, `yakın_mı`, `kes_böl`/`kes_kalan`, `bit_*`/`sola_kaydır`/`sağa_kaydır`, `zaman`/`zaman_damgası`/`bekle`, `kopya` (döngüsel kalıplar dahil), `say` (3 kip), `grupla`.
- **Aşama 3 (tamamlandı):** 3.1a basit yerleşikler, 3.1b `sırala`/`büyük_harf`/`küçük_harf`, 3.1c `ek` ve metin içi ekler, 3.2a dilimleme, 3.2b adlı/varsayılan argümanlar, 3.3 `dene`/`yakala`, 3.4 `içerir_mi`/`sayı_yaz`/`yazıdan_sayı`/`tekil`/`tekilleş`/`terslen`/`temizlen`/`sıralan` ve dosya yerleşikleri, 3.5 `kullan` modül sistemi.
- **Aşama 2 (tamamlandı):** doğruluk kuralları, libmpdec ondalık sayı anlamı (`--hızlı-gerçek`), girdi/yazıyla sayı/`rastgele`, iç içe liste ve liste eşitliği, `boş`/`belki`/`boşsa`, `=>` kısa işlevler/kapanışlar/`eşle`/`süz`, sözlük ve `kalıp`/`hücre`.
- Doğrudan x86-64 Assembly arka ucu (`petek derle --hedef=asm`) işlemcide ne olduğunu göstermek için öğretim aracı olarak kalır.
