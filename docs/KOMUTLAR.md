# Komut Satırı

`petek` komutunun bütün alt komutları ve seçenekleri. Petek'i `pip` ile kurduysan `petek` yaz; depodan kurmadan çalıştırıyorsan `petek` yerine `python3 ana.py` yaz (`python3 ana.py program.bal`). Kurulum için bkz. [Kurulum](KURULUM.md).

## Özet

| Komut | Ne yapar |
|---|---|
| `petek` | Etkileşimli kabuğu (REPL) açar. |
| `petek program.bal` | Programı çalıştırır. |
| `petek --izle program.bal` | Programı adım adım, her satırdan sonra değişkenleri göstererek çalıştırır. |
| `petek --hızlı program.bal` | Programı Python'a çevirip daha hızlı çalıştırır. |
| `petek python program.bal` | Programın Python'a çevrilmiş hâlini yazar. |
| `petek derle program.bal` | Tür yazmadan yerel makine koduna derler. |
| `petek test [hedef ...]` | `örnekler:` bloklarını ve sınav dosyalarını çalıştırır. |
| `petek denetle [hedef ...]` | Programı çalıştırmadan denetler. |
| `petek defter ders.defter` | Petek defterinin kod gözlerini çalıştırır. |
| `petek ogretici` | 12 derslik etkileşimli öğreticiyi tarayıcıda açar. |
| `petek web` | Tarayıcıda çalışan oyun alanını açar. |
| `petek html` | Oyun alanını tek dosya HTML olarak kaydeder. |
| `petek lsp` | Editörler için dil sunucusunu başlatır. |
| `petek --sürüm` | Sürümü yazar (`-v`, `--version`). |
| `petek yardım` | Yardım metnini yazar (`-h`, `--help`). |

Seçeneklerin yeri serbesttir: `petek --hızlı program.bal` ile `petek program.bal --hızlı` aynıdır. Komutun kullanmadığı seçenek (`petek test --izle`) ve fazla argüman (`petek derle a.bal b.bal`) hatadır. Türkçe harfli seçeneklerin harfsiz yazımı da çalışır (`--hizli`, `--surum`).

## Program çalıştırma

```bash
petek program.bal
petek program.bal girdi.txt cikti.txt
petek --hızlı program.bal -- --bayrak deger
```

Program yorumlayıcıda çalışır. Dosya adından sonra verilen ek argümanlar program içinden `argümanlar()` ile okunur; `-` ile başlayan betik seçeneklerini geçmek için `--` ayracı kullanılır (`petek program.bal -- --bayrak`). Ayraç unutulursa Petek programı başlatmaz, doğru satırı gösterir. Hata olursa ileti satırı, sütunu ve düzeltme ipucunu gösterir. Hata iletileri standart hataya (`stderr`) yazılır; programın çıktısı standart çıktıda kalır, böylece `petek program.bal > sonuc.txt` ile yönlendirilen çıktıya hata iletisi karışmaz (ileti yine ekranda görünür). İletiler terminalde renklidir; bir dosyaya ya da başka bir programa yönlendirilince renk kodsuz yazılır ([Ortam değişkenleri](#ortam-değişkenleri): `NO_COLOR`, `FORCE_COLOR`). Derlenmiş programlar (`petek derle`) da aynı biçimde davranır. Çıkış kodu başarıda `0`, hatada `1`, `Ctrl+C` ile durdurulunca `130`'dur (`çıkış(kod)` ile istenen kod verilebilir).

### `--izle`: adım adım izleme

Her deyimden önce satırı, sonra değişen değişkenleri yazar. Programın nasıl çalıştığını görmek ve hata ayıklamak için kullanılır.

```text
$ petek --izle izle.bal
🔍   1 │ x = 5
      ⟶ x = 5
🔍   2 │ x += 2
      ⟶ x = 7
🔍   3 │ l = [x, x * 2]
      ⟶ l = [7, 14]
🔍   4 │ yaz(l)
[7, 14]
```

### `--hızlı`: Python'a çevirip çalıştırma

```bash
petek --hızlı program.bal
```

Program önce Python koduna çevrilir, sonra çalıştırılır. Çıktı yorumlayıcıyla aynıdır; döngü ve hesap ağırlıklı programlarda belirgin biçimde hızlıdır. Hata iletilerinde sütun bilgisi verilmez. Daha da hız gerekirse [`petek derle`](#petek-derle-yerel-koda-derleme) kullan.

### `petek python`: Python karşılığı

```bash
petek python program.bal > program.py
```

Programın çevrilmiş Python kodunu standart çıktıya yazar (`--python` da olur). Çevrilmiş kod Petek'in çalışma anı yardımcılarını kullanır; Petek kurulu bir ortamda `python3 program.py` ile çalışır. `kullan` ile yüklenen kovanlar çevrilmez, program çalışırken `program.py`'nin klasöründe, çalışma klasöründe ve `PETEK_YOL` klasörlerinde aranır. `# kip: sistem` programları Python'a çevrilemez.

## `petek`: etkileşimli kabuk

Argümansız `petek` etkileşimli kabuğu açar. Yazdığın her satır hemen çalışır, ifadenin ve `x > 3 ise "büyük" yoksa "küçük"` gibi koşulun değeri `=>` ile gösterilir. Blok başlatan bir satırdan sonra kabuk `bal>` istemiyle devam satırı bekler; boş satır ya da blokla aynı hizada yazılan yeni bir deyim bloğu bitirip çalıştırır. `değilse`, `yakala` ve `örnekler` satırları bloğu sürdürür.

```text
petek> kovan = {"ad": "Altın Petek", "arı": 1200}
petek> kovan["arı"] += 300
petek> yaz("{kovan['ad']} kovanında {kovan['arı']} arı var.")
Altın Petek kovanında 1500 arı var.
petek> kovan["arı"] / 2
=> 750
petek> eğer kovan["arı"] > 1000 ise
  bal>     yaz("Kovan güçlü.")
  bal> değilse
  bal>     yaz("Kovan zayıf.")
  bal>
Kovan güçlü.
```

| Kabuk komutu | Ne yapar |
|---|---|
| `.yardım` | Kabuk komutlarını ve temel sözdizimi ipuçlarını gösterir. |
| `.örnekler` | Kısa kod örnekleri listeler. |
| `.değişkenler` | Tanımladığın değişkenleri listeler. |
| `.temizle` | Ekranı temizler. |
| `.çıkış` | Kabuktan çıkar (`Ctrl+D` de olur). |

`Ctrl+C` çalışan programı durdurur ya da yarım kalan girdiyi siler, tanımladıkların kaybolmaz; boş istemde kabuktan çıkar. Komut geçmişi `~/.petek_gecmis` dosyasında tutulur; yukarı/aşağı ok tuşlarıyla önceki satırlara dönülür. Kabuk oturumu tek bir program sayılır: `kullan` aynı dosyayı paylaşır, ancak dosyanın (ya da onun kullandığı bir dosyanın) metni diskte değiştiyse sonraki `kullan` yenisini yükler.

## `petek test`: sınamalar

```bash
petek test                      # bulunduğun klasörü tarar
petek test sinavlar/ kare.bal   # klasör ve dosya verilebilir
petek test kare.bal::test_sıfır # yalnız bir sınav işlevi
petek test --hızlı              # sınavları --hızlı kipinde çalıştırır
```

Bir klasör verildiğinde şu `.bal` dosyaları sınav dosyası sayılır:

- adı `test_*.bal`, `testler_*.bal`, `sınav_*.bal`, `sinav_*.bal`, `*_test.bal`, `*_sınav.bal` ya da `*_sinav.bal` olanlar,
- yanında aynı adlı bir `.beklenen` dosyası olanlar (program çalıştırılır, çıktısı bu dosyayla karşılaştırılır),
- en dış düzeyde bir `örnekler:` bloğu içerenler.

Bir dosyada adı `test_`, `sına_` ya da `sina_` ile başlayan her işlev ayrı bir sınavdır; işlevlerin `örnekler:` bloklarındaki her satır da ayrı bir sınavdır ([Dil Rehberi → Sınamalar](DIL_REHBERI.md#22-sınamalar-örnekler-ve-doğrula)). `.git`, `node_modules`, `__pycache__`, `venv`, `build`, `dist` gibi klasörler taranmaz.

```text
$ petek test kare.bal
🐝 [Petek Sınav Çalıştırıcısı]
  ✓ kare.bal::kare örneği 1
  ✗ kare.bal::kare örneği 2
    Satır 5: kare(-2) == -4
    Örnek sağlanmadı: beklenen -4, bulunan 4.
  ✓ kare.bal::test_kare_sıfır

============================================================
✗ Sınav Sonucu: 2 geçti, 1 kaldı (Toplam: 3)
============================================================
```

Bütün sınavlar geçerse çıkış kodu `0`, kalan varsa `1` olur. `--json` sonuçları tek satır JSON olarak yazar; editör Test Gezgini bu biçimi kullanır.

## `petek denetle`: statik denetim

```bash
petek denetle program.bal
petek denetle ornekler/
```

Programı **çalıştırmadan** denetler: sözdizimi, tanımsız adlar, noktayla yapılan yanlış erişim ve çağrılar (`l.uzunluk`, `l.append(3)`), işlev, kurucu ve metot çağrılarındaki argümanlar, [tür bildirimlerine](DIL_REHBERI.md#23-i̇steğe-bağlı-tür-bildirimleri) uymayan değerler, kapsam sorunları ve her çalıştırmada hata verecek işlemler (`1 / 0`, `yaş = oku("Yaş? ")` satırından sonra `yaş + 1`). Tür bildirimi yazılmamış programlar da denetlenir.

```text
$ petek denetle denet.bal
🐝 [Petek Denetim Hatası] denet.bal - Satır 1, Sütun 1
  'yaş' değişkenini 'tam' olarak bildirdin, fakat 'metin' türünde değer atıyorsun.
  1 | değişken yaş: tam = "on iki"
      ^
🐝 [Petek Denetim Hatası] denet.bal - Satır 2, Sütun 1
  'yazz' adında bir değişken ya da işlev tanımlanmamış.
  2 | yazz(yaş)
      ^
  🍯 Petek İpucu: Bunu mu demek istedin: 'yaz'?
🐝 [Petek Denetim Hatası] denet.bal - Satır 5, Sütun 10
  'b' parametresine değer verilmedi.
  5 | yaz(topla(1))
               ^
  🍯 Petek İpucu: 'topla' işlevinin parametreleri: a, b
✗ 3 hata
```

Hata yoksa `✓ Denetim: hata yok` yazar ve `0` ile çıkar; hata varsa `1` ile çıkar. Eğitici notlar hata sayılmaz. Aynı denetimler editörde [dil sunucusu](#petek-lsp-dil-sunucusu) üzerinden yazarken görünür.

## `petek derle`: yerel koda derleme

```bash
petek derle program.bal                  # ./program adlı yerel ikili üretir
petek derle program.bal -o hizli         # ikilinin adını verir
petek derle program.bal --hızlı-gerçek   # gerçek sayılar double: çok hızlı, son basamaklar ayrılabilir
petek derle program.bal --c              # üretilen C dosyasını da bırakır
```

Tür yazmadan yazılmış programı yerel makine koduna derler. Türleri derleyici kendisi çıkarır; arka planda C kodu üretilip bilgisayardaki C derleyicisiyle (`cc`, `gcc` ya da `clang`) derlenir. Derlenmiş program yorumlayıcıyla aynı çıktıyı verir. Derleyici bir yapıyı güvenle derleyemezse yanlış kod üretmez; satırı gösterip programı yorumlayıcıda çalıştırmanı önerir:

```text
$ petek derle yildizlar.bal
Bu program henüz derlenemiyor: tam sayı sabiti 64 bit sınırını aşıyor: 100000000000000000000000 (Satır 1)
İpucu: Bu programı yorumlayıcıda çalıştırabilirsin: petek program.bal (orada tam sayılar sınırsızdır)
```

| Seçenek | Ne yapar |
|---|---|
| `-o ad`, `--çıktı ad` | Üretilecek ikilinin adı ve yeri (varsayılan: kaynak dosyanın yanında, uzantısız adıyla). |
| `--hızlı-gerçek` | Ondalıklı sayıları donanımın `double` türüyle hesaplar. |
| `--c` | Üretilen C kaynağını da bırakır (hata ayıklamak için). |
| `--sözleşmesiz` | `olmalı` sözleşmelerini derlenen programa koymaz: koşul da ileti de hesaplanmaz. |
| `--hedef=asm`, `--asm`, `--yalnızca-asm` | Yalnız `# kip: sistem` programları için: doğrudan x86-64 Assembly hedefi ve ayarları ([C Arka Ucu](C_ARKA_UCU.md)). |

Gereken araçlar (C derleyicisi; ondalıklı sayılar için **libmpdec**, isteğe bağlı çöp toplayıcı **libgc**) için bkz. [Kurulum](KURULUM.md#derleyici-için-isteğe-bağlı-bileşenler). Neyin derlendiği, hız ölçümleri ve bilinen farklar: [Derleme](DERLEME.md).

## `petek defter`: Petek defteri

```bash
petek defter ders.defter                      # bütün kod gözlerini çalıştırır, çıktıları dosyaya yazar
petek defter ders.defter --html               # tek dosya, çevrimdışı etkileşimli HTML sayfası üretir
petek defter ders.defter --html -o sayfa.html
```

Defter, anlatımı, çalıştırılabilir kodu ve çıktısını tek bir Markdown dosyasında tutar. Gözler aynı ortamda yukarıdan sırayla çalışır; dosya yalnız çıktılar değiştiyse yeniden yazılır. Gözler çalışırken defter başka bir yerde kaydedildiyse o değişiklik ezilmez: çıktılar yazılmaz, komut hata verir. `petek ders.defter` de deftere gider. Biçim ve VS Code defter görünümü: [Petek Defteri](DEFTER.md).

## `petek ogretici`: etkileşimli öğretici

```bash
petek ogretici              # öğreticiyi http://127.0.0.1:8080/ogretici adresinde açar
petek ogretici 9000         # başka bir bağlantı noktası
petek ogretici --html       # tek dosya, çevrimdışı öğretici üretir (docs/ogretici.html)
```

12 derslik öğretici, kod düzenleyicisi, anlık çıktı ve çizim tuvaliyle tarayıcıda açılır. Sunucu gerektirmeyen hâli depoda hazırdır: [docs/ogretici.html](ogretici.html) dosyasını tarayıcıda açman yeter; [çevrimiçi](https://muratboy.github.io/petek/docs/ogretici.html) de açılabilir. Derslerin metni: [Öğretici](OGRETICI.md).

Sayfanın üstündeki **Rehber** düğmesi [Dil Rehberi](DIL_REHBERI.md), [Yerleşik İşlevler](YERLESIKLER.md) ve bu belgeyi aranabilir konular olarak açar; her örneğin altında çıktısı durur, "Editörde Dene" örneği düzenleyiciye aktarır.

## `petek web` ve `petek html`: oyun alanı

```bash
petek web            # oyun alanını http://127.0.0.1:8080 adresinde açar
petek web 9000       # başka bir bağlantı noktası
petek html           # tek dosya oyun alanı üretir (petek_oyun_alani.html)
petek html oyun.html
```

Oyun alanında kod yazıp çalıştırabilir, Arı Çizim'in çizdiklerini canlı görebilirsin. Tek dosya hâli sunucusuz, sayfanın içindeki Petek motoruyla çalışır; [çevrimiçi](https://muratboy.github.io/petek/) de açılabilir. Bağlantı noktası doluysa sonraki dokuz bağlantı noktası denenir; tarayıcı kendiliğinden açılır.

Oyun alanı güvenli kipte çalışır:

- Sunucu yalnızca bu bilgisayardan (`127.0.0.1`) erişilebilir.
- Dosya işlevleri (`dosya_*`, `csv_oku`, `çizim_kaydet`), klavyeden okuma (`oku`, `sayı_oku`), `temizle` ve dış `.bal` modülleri kapalıdır.
- Bir program en çok 5 saniye çalışabilir; çıktı 50.000 karakterden sonra kesilir.

`petek html` ile üretilen sayfa sunucu gerektirmez; programları tarayıcıdaki Petek motoru çalıştırır. Bu motor yerleşik işlevlerin çoğunu destekler; desteklemediği bir işlevde açık bir ileti verir.

## `petek lsp`: dil sunucusu

```bash
petek lsp
```

Dil Sunucusu Protokolü (LSP) konuşan editörler için standart girdi/çıktı üzerinden çalışan dil sunucusunu başlatır: anlık tanılama (`petek denetle` bulguları dahil), tamamlama, bilgi balonu, tanıma git, başvuruları bul, yeniden adlandırma, hızlı düzeltmeler, satır içi tür ipuçları, anlamsal renklendirme ve biçimlendirme. İstemci başlatma seçeneklerinde `{"denetim": false}` gönderirse yalnız sözdizimi hataları gösterilir.

VS Code eklentisi bu sunucuyu kendiliğinden kullanır. Başka editörlerde kurulum: [Kurulum → Editör desteği](KURULUM.md#editör-desteği).

## Ortam değişkenleri

| Değişken | Etkisi |
|---|---|
| `PETEK_YOL` | `kullan` ile içe aktarılan modül ve kütüphane klasörlerini belirtir (Linux/macOS'ta `:`, Windows'ta `;` ile ayrılır). Her klasörde önce `<ad>`, sonra `<ad>.bal`, sonra `<ad>/<ad>.bal` aranır. |
| `PETEK_HATA_AYIKLA=1` | Petek'in kendi iç hatalarında Python'un ayrıntılı hata dökümünü (traceback) gösterir; Türkçe iletiye çevrilmiş bir hatanın altında Python istisnası varsa onun dökümü de iletinin ardından yazılır. Hata bildirirken işe yarar. |
| `PETEK_GC=0` | `petek derle` çöp toplayıcıyı (libgc) kurulu olsa da kullanmaz. |
| `NO_COLOR` | Boş değilse (değeri ne olursa olsun) Petek'in hata, uyarı ve bilgi iletileri, `petek test` ve `petek denetle` sonuçları ve etkileşimli kabuk renk kodsuz yazılır ([no-color.org](https://no-color.org)). Renk, bu değişken yokken de yalnız terminale yazarken kullanılır: çıktı bir dosyaya ya da başka bir programa yönlendirildiğinde ya da `TERM=dumb` iken iletiler renksizdir. `petek derle` ile derlenmiş programlar (sistem kipinin C ve Assembly hedefleri dahil) aynı kuralı çalışırken uygular. Programın kendi çıktısına dokunulmaz. |
| `FORCE_COLOR` | Boş değilse iletiler yönlendirilmiş çıktıda ve `TERM=dumb` iken de renkli yazılır (renkli çıktıyı `less -R` ile sayfalarken işe yarar). `NO_COLOR` da ayarlıysa `NO_COLOR` geçerlidir. |

## Çıktı dosyaları

`petek derle`, `petek html`, `petek ogretici --html` ve `petek defter --html` başka bir dosyanın üzerine yazmaz: hedef bir `.bal` ya da `.defter` adıysa veya var olan ama aynı türden olmayan bir dosyaysa (örneğin `petek derle program.bal -o notlar.txt`) komut hata verir, dosyaya dokunmaz. Kendi ürettiği eski çıktıyı yeniler.

## Çıkış kodları

| Kod | Anlamı |
|---|---|
| `0` | Başarılı (sınavların hepsi geçti, denetimde hata yok). |
| `1` | Programda hata, kalan sınav, denetim hatası, bulunamayan dosya ya da derleme hatası. |
| `2` | Yanlış komut satırı: tanınmayan ya da komutun kullanmadığı seçenek, fazla argüman. |
| `130` | `Ctrl+C` ile durduruldu. |
