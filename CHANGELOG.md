# Değişiklik Günlüğü

Petek'in sürümleri arasındaki önemli değişiklikler bu dosyada tutulur. Petek 1.0 sürümüne kadar küçük sürümler (`0.7` → `0.8`) geriye uyumsuz değişiklik içerebilir; ayrıntı için [sürüm politikası](docs/DIL_TANIMI.md#6-sürüm-politikası).

## Yayımlanmamış

### Yeni dil özellikleri

- **Modül takma adında Türkçe son takı sırası: `kullan modül m olarak`.** `olarak` Türkçede son çekim edatı olduğundan modül takma adı artık `kullan rastgele r olarak` ve `kullan "araclar.bal" a olarak` biçiminde yazılır. Eski `kullan rastgele olarak r` sırası geriye dönük uyum için eş yazım olarak çalışmayı sürdürür; belgeler, öğretici, editör parçacıkları ve dil sunucusu yeni sırayı kullanır. Dondurulmuş sistem kipinde yalnız `kullan "mat" olarak m` geçerlidir.
- **Ekrana yazmanın asıl adı `yaz`.** `yaz("Merhaba", ad)` değerleri aralarına boşluk koyarak ekrana yazar ve satır atlar. `yazdır` (ve `yazdir`) aynı işlevin kalıcı eş adıdır; eski programlar değişmeden çalışır. Böylece ekranda `oku` / `yaz`, dosyada `dosya_oku` / `dosya_yaz` çifti oluşur. Belgeler, öğretici, örnek programlar ve editör parçacıkları `yaz` kullanır. Programında `yaz` adlı bir işlev ya da değişken varsa o kullanılır; `petek denetle` ve editör, ekrana yazan işlevin üstünü örten `yaz = ...` gibi bir değişkende uyarır. Dondurulmuş sistem kipinde yalnız `yazdır` vardır; orada `yaz` yazılırsa ipucu `yazdır`'ı gösterir. Python'dan gelenlere `print` yerine artık `yaz` önerilir.

### Araçlar

- **Kütüphane arama yolu (`PETEK_YOL`) ve paket klasörü kuralı.** `kullan "ad"` artık program klasörü ve çalışma klasörünün ardından `PETEK_YOL` ortam değişkenindeki klasörlerde de aranır; her yerde `<ad>`, `<ad>.bal` ve `<ad>/<ad>.bal` paket girişi desteklenir. Yorumlayıcı, `--hızlı`, `petek derle`, `petek denetle` ve VS Code eklentisindeki `kullan` bağlantıları aynı arama kuralını kullanır.
- **`petek denetle` eğitim kipinde `kullan` modüllerini denetler.** Bulunamayan modüller bildirilir; `kullan "ad" m olarak` (veya `kullan "ad" olarak m`) yazıldığında dosyadaki öteki tanımsız adlar (ör. `yazz`) artık gizlenmez, modülde olmayan üye erişimleri (`m.yok()`), yanlış argüman sayıları ve içe aktarılan kalıp örneklerinde olmayan metot çağrıları yakalanır.
- **Tarayıcı motorunda trigonometri desteği.** Çevrimdışı tarayıcı motoru (`petek html` ve `docs/ogretici.html`) artık `sinüs`, `kosinüs` ve `tanjant` işlevlerini başvuru yorumlayıcısıyla birebir aynı sonuçla çalıştırır.
- **Öğretici dilin bugünkü yazımına geçti.** Dersler belgelerle aynı yazımı kullanır: blok başlıklarında `:` yok, `eğer` isteğe bağlı, `işlev` / `döndür` (`görev` / `ver` eş anlamlı olarak anılır), parametre listesinde `bu` yazmadan metotlar, varsayılan değer ve adlı argüman, `olmazsa`, `örnekler:` blokları. Ders denetimi eş anlamlı ve isteğe bağlı yazımların hepsini kabul eder (`yazdır`, `görev`, `:` ile ya da `eğer`siz koşul). [Öğretici](docs/OGRETICI.md) belgesindeki örnekler artık sınanır ve çıktıları gerçek çıktılardır. Etkileşimli kabuğun yardımı da güncellendi.
- **Öğretici ve oyun alanında ortak sayfa seçici.** İki sayfanın en üstünde, ortada aynı şerit durur: 🍯 Oyun Alanı · 🎓 Öğretici · 📚 Rehber. Bulunduğun sayfanın düğmesi vurgulanır.
- **Öğreticinin başvuru bölümü artık "Rehber".** Elle yazılmış yedi kısa konu yerine [Dil Rehberi](docs/DIL_REHBERI.md), [Yerleşik İşlevler](docs/YERLESIKLER.md) ve [Komut Satırı](docs/KOMUTLAR.md) belgelerinin tamamından üretilir (55 konu). Konular aranabilir, örneklerin altında gerçek çıktıları durur, "Editörde Dene" örneği düzenleyiciye aktarır. Her konunun paylaşılabilir bir adresi vardır (`docs/ogretici.html#rehber-islevler` gibi); `#rehber` Rehber'i, `#ogretici` dersleri açar.
- **Dil sunucusu ve `petek denetle` yazım yanlışı çok olan dosyada hızlandı.** "Acaba … mı demek istedin?" önerisi her tanımsız ad için bütün adayları baştan hazırlıyordu. 92 tanımsız adlı 50 satırlık bir programın denetimi 553 ms'den 66 ms'ye, aynı dosyanın yeniden denetimi (editörde her değişiklik) 10 ms'ye indi. Öneriler değişmedi.
- **Kurulan paket test dosyalarını içermiyor.** `pipx install` 13 test modülünü de kuruyordu (1,3 MB). Testler artık deponun `tests/` klasöründe; katkıda bulunanlar için komutlar `python3 -m unittest tests/test_petek.py …` biçiminde ([Katkı Rehberi](CONTRIBUTING.md#testler)).

### Düzeltmeler

- **`petek derle` yerleşik `hata_fırlat(...)` ile biten dalları kesin çıkış sayar.** Bütün normal dallardan `döndür` ile dönüp sonunda `hata_fırlat(...)` çağıran işlevlerin dönüş türü artık gereksiz yere `boş` olabilen (`belki`) türe genişlemez; sonucu `biçimle(...)` gibi işlemlere doğrudan verilebilir.
- **`petek derle` boş sözlük (`{}`) ve boş küme (`küme()`) argümanlı işlev/metot çağrılarında artık çökmüyor.** Tür çıkarımının monomorfik örnek anahtarı (`_ornek_etiket_anahtari`) artık `SozlukTur` anahtar/değer hücrelerine doğru alanlardan erişir ve `KumeTur` boş hücrelerini de ayırır; varsayılan `bağlam = {}` gibi parametreli kalıp metotları ve işlevler temiz biçimde derlenir.
- **`petek derle` kalıp varsayılan alanlarında adlı işlevleri ve tarayıcı motoru `kopya()` içinde çağrılabilir değerleri destekler.** Olay veriyolu/geri çağırma gibi kalıplarda `dinleyici = varsayılan_işlev` tanımı yerel koda derlenir; tarayıcı motorunda `kopya()` işlev, bağlı metot ve kalıp değerlerini Python başvuru yorumlayıcısıyla aynı biçimde korur.
- **`petek derle` içinde `örnekler:` bloğu bulunan modülleri temiz biçimde derler.** İçe aktarılan bir `.bal` dosyasındaki `örnekler:` bloğu artık derleyici genişletmesinde gereksiz çalışma anı hazırlık bayrağı üretmez.
- **Metotlu kalıplarda `<alan>_daş(...)`, alan bildirimi, iç içe alan metot çağrıları (`bu.alt.metot()`) ve metot kapsamı statik denetimi düzeltildi.** `petek denetle` metodu olan bir kalıp örneğinde `_daş` çağrısı incelerken sözlük anahtarları üzerinde hatalı yineleme yapmıyor; kalıp alan ve metot adları metot gövdesine çıplak ad olarak sızıp yerleşikleri (`sil`, `metin` vb.) gölgelemiyor; üst düzey bir işlev ya da sabitle aynı adlı kalıp alanı bildirimi (`medyan = 0.0`) artık sabit değiştirme hatası vermiyor; başka bir kalıp örneğiyle başlatılan alanlarda (`bu.fizik.olmayan()`) geçersiz metot çağrıları yakalanıyor.
- **`ek()` ve `{x:ek}` Türkçe yazım kurallarına daha çok uyuyor.** Bu sözcüklerde eski programların çıktısı değişir (yanlıştan doğruya):
  - Tek heceli sözcüklerin çoğu yumuşamaz: `hapı`, `topa`, `notu`, `parkı`, `üçüncü` (eskiden `habı`, `nodu`, `parğı`, `ücüncü`). Yumuşayanlar listede: `kabı`, `ucu`, `tadı`, `rengi`, `dördüncü`, `grubu`.
  - Sert ünsüzden sonra (`turisti`, `testi`), `-iyet`/`-iyat` ile bitenlerde (`cumhuriyeti`) ve sık alıntılarda (`bileti`, `interneti`, `ittifakı`, `hakikati`) yumuşama olmaz. `kilit` artık `kilidi` olur.
  - Sık sözcüklerde ünlü düşer: `ismi`, `şehre`, `burnu`, `metni`, `kaydı`.
  - Kısaltmalar harf harf okunuşa uyar ve her ekte kesme alır: `TDK'ye`, `TDK'nin`, `ABD'de`, `ABD'li`, `AB'nin` (eskiden `TDK'e`, `ABD'da`, `ABDlı`); `NATO'ya` ve `TÜBİTAK'a` gibi sözcük gibi okunanlar değişmez.
  - Özel adlarda çokluk eki kesmesiz: `Ahmetler`, `Ispartalar`.
  - Kurallar sözlüksüzdür; sınırları [Dil Rehberi](docs/DIL_REHBERI.md#6-metinler)'nde (ünsüz ikizleşmesi, listede olmayan sözcükte ünlü düşmesi, bazı alıntılar). Yorumlayıcı, `--hızlı`, derlenmiş program ve tarayıcı aynı sonucu verir.
- **`dene` ve `olmazsa` Petek'in kendi iç hatalarını yakalamıyor.** Yorumlayıcıda ya da `--hızlı`'da bir iç hata (`Beklenmeyen iç hata (...)` iletisi) programın `yakala` bloğuna düşüp gizlenebiliyordu. Artık program durur ve hata görünür; bildirebilirsin. Sıfıra bölme, dosya, dönüşüm gibi bilinen hatalar eskisi gibi yakalanır. Tarayıcıdaki motor ve derlenmiş program zaten böyle davranıyordu.
- **Aynı anda yazan arıların satırları birbirine karışmıyor.** `yaz` metni ve satır sonunu ayrı ayrı yazıyordu; iki arı aynı anda yazınca bir satır ötekinin ortasına girebiliyordu (`B satır 987C satır 1`). Artık her satır tek seferde yazılır; `grafik_çiz` ve `ekrana_çiz` de çıktılarını tek parça yazar. Python 3.10'da (3.11 ve 3.12'nin eski ara sürümlerinde de) çıktı bir dosyaya ya da başka bir programa yönlendirildiğinde aynı anda yazan arıların bazı satırları kaybolabiliyor, çıktıya bozuk karakterler karışabiliyordu; bu Python'un kendi hatasıydı. Bu sürümlerde arılar ekrana sırayla yazar.
- **Arı çiziminde yatay ve dikey çizgiler görünmüyordu.** Web oyun alanında, öğreticide ve `çizim_kaydet` ile kaydedilen SVG dosyalarında karenin kenarları, peteğin dikey kenarları gibi tam yatay ya da dikey çizgiler tarayıcıda hiç çizilmiyor, eğik çizgilerin parıltısı da kesiliyordu. Büyük çizimlerde kenar payı, çizgi kalınlığı, parıltı ve arı artık çizimle aynı oranda büyür; çizgiler ince bir tele dönmez, arı kenarda kesilmez.
- Web oyun alanının açılış örneği aynı peteği altı kez üst üste çiziyordu; artık Petek simgesindeki gibi bir köşede buluşan üç petek gözü çizer.
- Web oyun alanında çizim paneli çizimin boyuna göre büyüyüp konsolu ekranın dışına itmiyor. Dar ekranlarda (telefon) düğmeler alt satıra geçer, düzenleyici ve çizim kullanılabilir boyda kalır.
- Öğreticide uzun bir ders ya da konu bütün sayfayı uzatıyordu; artık yalnız içerik bölmesi kayar, başlık ve düzenleyici yerinde kalır.
- Tarayıcıdaki öğretici, döngü değişkeni Türkçe harfli (`her sayı için`) doğru çözümleri reddediyordu; ders denetimi artık tarayıcıda ve sunucuda aynı sonucu verir. [Öğretici](docs/OGRETICI.md) belgesinin içindekiler tablosundaki dört bağlantı (`İ` harfli başlıklar) GitHub'da yanlış yere gidiyordu.
- Sunucusuz açılan oyun alanı (GitHub Pages ya da dosyadan) her çalıştırmada olmayan sunucuya boşuna istek göndermiyor. "Adım Adım İzle" bu sayfada hata yerine, izlemenin bilgisayardaki Petek sunucusuyla (`petek --web`) çalıştığını anlatan bir not gösterir.

## 0.8.0 (2026-12-16)

### Kırıcı değişiklikler

Kaldırılan yazımların çoğu açık bir hata iletisi ve düzeltme ipucuyla durur. **Sessiz** diye işaretlenen değişiklikler eski bir programda hata vermeden farklı sonuç verebilir; 0.7.0 için yazılmış programları bu maddelere göre gözden geçir.

- **İndeksler 0'dan başlar (sessiz).** `l[0]` ilk, `l[-1]` son öğedir; `her i, x içinde l` döngüsündeki `i` ile `çıkar` ve `sil` konumları da 0'dan başlar. Sayma aralıkları (`1 .. 5`) iki ucu dahil kalır.
- **Dilim Python'daki gibi `:` ile yazılır.** `l[baş:bitiş:adım]` başlangıcı içerir, bitişi içermez (`l[0:3]` ilk üç öğe). Eski `l[1 .. 3]` yazımı sözdizimi hatası verir ve `:` karşılığını önerir. Öneri yalnız yazımı çevirir: 1'den sayan eski bir programda indeksleri ayrıca bir azalt (eski `l[1 .. 3]`, yani ilk üç öğe, artık `l[0:3]`).
- **Üs işleci `**`.** `2 ** 3` sonucu 8'dir. `^` sözcük hatası verir; bit düzeyinde özel veya için `bit_özel_veya(a, b)` kullan.
- **`son` kaldırıldı.** Bloklar Python'daki gibi yalnız girintiyle biter. Tek başına `son` satırı hata verir ve silinmesini önerir. Boş bir blok için içine `boş` yaz. `son` artık değişken adı olabilir (`son = l[-1]`).
- **Zincirli karşılaştırma (sessiz).** `0 < x < 10` matematikteki gibi `0 < x ve x < 10` demektir. Eskiden `(0 < x) < 10` diye hesaplanıyor ve `x = 50` için bile `doğru` veriyordu.
- **Kalıp örneklerinde yapısal eşitlik (sessiz).** Aynı kalıptan, alanları eşit iki örnek `==` ile eşittir: `Nokta(1, 2) == Nokta(1, 2)` artık `doğru` (eskiden `yanlış`). Kalıp örnekleri değiştirilebilir olduğu için sözlük anahtarı ya da küme elemanı olamaz.
- **Kurucu adları yalnız `kur`, `başlat` ve `baslat` (sessiz).** `oluştur`, `olustur` ve `__kur__` adlı metotlar artık sıradan metottur. Bu adlarla kurucu yazılmış bir kalıp, alanlarını sırayla dolduran kendiliğinden kurucuyla kurulur; metodu `kur` olarak yeniden adlandır. Bir kalıpta iki kurucu adı (ör. `kur` ve `başlat`) birlikte tanımlanırsa sözdizimi hatası verilir.
- **`yakala` hata değişkeni bloğa yereldir (sessiz).** `yakala h` bloğundaki `h` yalnız o blokta görünür. Dışarıda aynı adlı bir değişken varsa bloktan sonra değişmeden kullanılır; eskiden hata metni onun üzerine yazılıyordu. Ad yazılmadığında kullanılan örtük `hata` adı da bloğa yereldir.
- **Eğitim kipinde tür parametresi yazılmaz.** `kalıp Kutu[T]:` ve `işlev f[T](x)` sözdizimi hatası verir; eskiden türler sessizce yok sayılıyordu. Sistem kipinde bu yazımlar geçerlidir. Eğitim kipinde `işlevler[i](5)` dizideki işlevi çağırır.

### Yeni dil özellikleri

- **Kümeler:** `{1, 2, 3}`, `küme([3, 4, 4])`, boş küme `küme()`; `birleşim`, `kesişim`, `fark`, `alt_küme_mi`, `küme_mi`; küme kurucu `{x * x her x için l}`.
- **Kesirler:** kesin kesir türü (`kesir(1, 3) + kesir(1, 6)` sonucu `1/2`, `kesir("3/4")`), `pay`, `payda`, `kesir_mi`.
- **Sözlük kurucu** `{k: k * k her k için 1 .. 3 arası}` ve varsayılanlı okuma `al(s, "k", 0)` ya da `s.al("k", 0)`.
- **Yeni yazımlar:** çok satırlı metin `"""..."""` ve `'''...'''`, bilimsel sayı (`1e3`, `2.5e-3`), rakam ayracı (`1_000_000`).
- **Çoklu atama ve çözme:** `a, b = b, a`, `ilk, ikinci = liste`. Bir satırda `;` ile birden çok deyim yazılabilir.
- **Seçim:** desenlerde aralık ve birden çok değer (`85 .. 100 ise`, `"muaf", "izinli" ise`); değer üreten seçim (`sonuç = puan değerine göre:` ya da `seç puan:`).
- **Boru hattında `_`:** `10 -> f(3, _)` değeri istenen argümana yerleştirir.
- **Tek satır hata ele alma:** `sayı(girdi) olmazsa 0`, `dosya_oku(yol) olmazsa h => "Hata: {h}"`, işlev içinde `json_çöz(m) olmazsa döndür`.
- **Türkçe ekler:** metin içinde ve `ek()` ile sıra (`"{2:inci}"` → `2'nci`), üleştirme (`"{3:şer}"` → `3'er`), nitelik (`ek("Ankara", "lı")` → `Ankaralı`) ve yokluk (`ek("tuz", "suz")` → `tuzsuz`) ekleri; ek, sözcüğün ses uyumuna göre biçimlenir.
- **Çağrı ekleri:** `bildir("...")me(sessiz)` koşul doğruysa çağrıyı yapmaz; `[1, 2].ekle(3)yip` çağrıdan sonra alıcıyı döndürür (ek adın son ünlüsüne uyar: `sırala(l)yıp`, `kur()up`, `böl(x)üp`); `kullanıcı_bul(1)unca(selamla)` sonuç `boş` değilse onu işleyiciye verir.
- **Ortaklık çağrısı `_daş`:** `k1.ton_daş(k2)`, `uzunluk_daş("elma", "erik")` adayların bir alanda ya da ölçütte eşit olup olmadığını sınar.
- **İşlev örnekleri:** işlevin içine yazılan `örnekler:` bloğu belge görevi görür ve `petek test` ile sınanır.
- **Adımın yeri:** `2 .. 10 arası 2 adım her çift için` (eski yazımlar da geçerli).
- **Yeni yerleşikler:** `biçimle` (sabit ondalıklı ve hizalı çıktı), `csv_oku` ve `csv_çöz`, `grafik_çiz` (metin çubuk grafiği).

### Araçlar

- **Petek defteri (`.defter`).** Anlatım ve kod gözlerinden oluşan Markdown tabanlı defter biçimi. `petek defter dosya.defter` gözleri yukarıdan sırayla çalıştırıp çıktılarını dosyaya yazar; `--html` çevrimdışı çalışan etkileşimli tek bir sayfa üretir. VS Code'da defter görünümüyle açılır. Ayrıntı: [Petek Defteri](docs/DEFTER.md).
- **`petek derle` çok genişledi.** Tür yazmadan yerel koda derleme artık dilimleme, adlı ve varsayılan argümanlar, `dene`/`yakala` ve `olmazsa`, `kullan` ile modüller, dosya işlemleri, kesirler, kümeler, CSV, `grafik_çiz`, Türkçe ekler ve standart kütüphanenin çoğunu destekler. Sistemde libgc kuruluysa çöp toplayıcı kullanılır. Yorumlayıcıda da hata verecek bir program "Bu programda hata var" iletisiyle bildirilir; derlenemeyen yapılar açık bir iletiyle reddedilir, program sessizce farklı sonuç vermez. Ayrıntı: [Tür Yazmadan Derleme](docs/DERLEME.md).
- **`petek test`:** tek bir sınav işlevi çalıştırılabilir (`petek test dosya.bal::işlev`), `--json` makine okunur çıktı verir, `örnekler:` blokları da sınanır.
- **VS Code / VSCodium eklentisi:** Test Gezgini, defter görünümü, durum çubuğunda derlenebilirlik göstergesi, hızlı düzeltmeler, satır içi ipuçları, yeniden adlandırma, `kullan` bağlantıları, açık ve koyu Bal Peteği temaları, `.bal` ve `.defter` simgeleri. Petek güncellenince dil sunucusu kendiliğinden yeniden başlar.
- **Tarayıcı motoru** (öğretici ve oyun alanı): yeni yerleşikler, yerleşik işlevleri ve kalıpları başka işlevlere argüman olarak verme, ayarlanabilir adım sınırı.
- **`PETEK_HATA_AYIKLA=1`** beklenmeyen bir iç hatada Python ayrıntısını (traceback) gösterir.

### Hata iletileri

- Python'dan ya da işletim sisteminden gelen hatalar da Türkçe gösterilir (`'yok.txt' dosyası bulunamadı.` gibi).
- Ad önerileri iyileşti: Türkçe harfli asıl ad önerilir (`yass` yerine `yaş`), işlevin yerel değişkenleri ve parametreleri de aday olur. Bir kalıp örneğinde olmayan bir alana ya da metoda erişildiğinde en yakın alan önerilir (`Acaba 'yaş' mı demek istedin?`).
- Başka dillerden gelen yazımlara hedefli ipuçları: `0xFF`, `{x:.2f}`, `*liste`, `[0] * 3`, `kalıp Kedi(Hayvan):` (Petek'te kalıtım yok).

### Düzeltmeler

- Tam sayılarda 4.300 basamak sınırı kalktı (`2 ** 20000` yazdırılabilir; web oyun alanı sınırı korur).
- Atamanın sağında sondaki `içinde` çalışır: `x = "a" s içinde`.
- Dört çalıştırma yolu (yorumlayıcı, `--hızlı`, `petek derle` ve tarayıcı motoru) rastgele üretilmiş programlarla karşılaştırıldı ve bulunan farklar giderildi. Bunlar arasında `--hızlı` kipinde `bu` yazılmadan tanımlanan kurucuların çökmesi de var.
- Sistem kipinde metot ve kurucu yerellerinin yıkıcıları çağrı bitince çalışır (C ve Assembly arka uçlarıyla aynı).
- VS Code eklentisi dil sunucusunu yeniden başlatınca eski sunucu arka planda açık kalmıyor. Eskiden her yeniden başlatma (Petek güncellenince kendiliğinden olanlar dahil) bir Python sürecini editör kapanana dek açık bırakıyordu.
- Yorumlayıcı ve `--hızlı` özyinelemeli programlarda hızlandı. Python 3.11 ve sonrası, çağrı derinliği belli değerlerin çevresinde gidip geldikçe çağrı yığını için her seferinde yeniden bellek ayırıyordu; program artık önceden ayrılmış geniş bir yığın alanında çalışır. Yorumlayıcı işlev çağrısını da daha az Python çerçevesiyle yapar. 0.7.0'a göre (Python 3.13): yorumlayıcıda `fib(27)` 1,8 kat, N vezir 1,6 kat, ikili ağaçlar 1,3 kat; `--hızlı`'da `fib(27)` 1,3 kat hızlı.

## 0.7.0 (2026-11-24)

### Kaldırılanlar

0.6.0'da kullanımdan kalkma uyarısı veren yazımlar kaldırıldı; kullanıldıklarında açıklayıcı ipucuyla hata verirler.

- Sözlükte nokta erişimi (`s.anahtar`): `s["anahtar"]` yaz.
- `yoksa` ile boş-birleştirme: `ad boşsa "Misafir"` yaz.
- `eklen`: yerinde eklemek için `ekle(l, x)`, yeni dizi için `ekli(l, x)` kullan.

Daha eski sürümler için ayrı bir değişiklik günlüğü tutulmadı.
