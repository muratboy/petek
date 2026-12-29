# Petek Defteri (`.defter`)

Petek defteri, anlatımı, çalıştırılabilir kodu ve kodun çıktısını tek bir dosyada bir arada tutan eğitim
biçimidir. Ders notu, alıştırma kâğıdı ya da adım adım çözülmüş örnek yazmak için kullanılır: okur anlatımı
okur, kodu çalıştırır, değiştirir, yeniden çalıştırır.

```bash
petek defter ders.defter          # bütün kod gözlerini çalıştırır, çıktıları dosyaya yazar
petek defter ders.defter --html   # ders.html: tek dosya, çevrimdışı, tarayıcıda çalışan etkileşimli sayfa
```

VS Code eklentisi `.defter` dosyalarını defter görünümünde açar (bkz. [VS Code](#vs-code)).

Örnek: [ornekler/defter_tanitim.defter](../ornekler/defter_tanitim.defter).

## Biçim

Defter **düz Markdown** dosyasıdır. Her metin düzenleyicide açılır, kod barındırma sitelerinde okunaklı görünür,
git farkları satır satır anlaşılır.

````markdown
# Kareler

Bir sayının karesi kendisiyle çarpımıdır.

```petek
işlev kare(x)
    döndür x * x

yaz(kare(12))
```

```çıktı
144
```
````

- Satır başında ` ```petek ` ile açılan çitli blok bir **kod gözüdür**.
- Bir kod gözünün hemen ardından (arada yalnız boş satırlar) gelen ` ```çıktı ` bloğu o gözün **son çıktısıdır**.
  Çıktıyı Petek yazar; elle düzenlemeye gerek yoktur.
- Geri kalan her şey **anlatımdır** (Markdown): başlıklar, paragraflar, listeler, tablolar, resimler, başka dillerde
  kod örnekleri.

Defterin her parçasına **göz** denir (bal peteğinin gözleri gibi). Çıktısı boş olan gözün ` ```çıktı ` bloğu yazılmaz.

### Ayrıntılar

- Çit en az üç ters tırnak (`` ` ``) ya da tilde (`~`) olabilir. Petek dosyayı yazarken içerikteki çitlerden uzun bir
  çit seçer; kodda ya da çıktıda ` ``` ` geçse de blok kesilmez.
- Anlatımda **çalışmayan** bir Petek örneği göstermek için bloğa başka bir ad ver (` ```bal `) ya da çiti bir boşlukla
  girintile. Satır başında olmayan ` ```petek ` göz sayılmaz; Petek dosyayı yazarken anlatımdaki satır başı
  ` ```petek ` ve ` ```çıktı ` çitlerini bu yüzden bir boşlukla girintiler (Markdown görünümü değişmez).
- Başka bir çitli bloğun içindeki ` ```petek ` göz değildir.
- Art arda iki anlatım gözü dosyada birleşir (aralarında kod gözü yoksa tek anlatımdır).
- Satır sonları `LF` olarak yazılır; `CRLF` ve UTF-8 BOM'lu dosyalar da okunur.

## Çalıştırma: yukarıdan sırayla

Kod gözleri **aynı ortamda, yukarıdan aşağıya** çalışır. Bir gözde tanımlanan değişken ve işlev sonraki gözlerde
kullanılabilir.

Bir gözü çalıştırmak, **üstündeki bütün kod gözlerini de baştan çalıştırmak** demektir. Gözler her seferinde temiz
bir ortamda yeniden çalıştığı için gizli durum yoktur: ekranda gördüğün her çıktı, o anda yazılı olan koda karşılık
gelir. (Gözleri karışık sırayla çalıştırıp eski değerlerle çalışmak gibi bir tuzak yoktur.)

- **Hatalar:** Bir gözdeki hata yalnız o gözü durdurur. Hata iletisi gözün çıktısına yazılır, sonraki gözler çalışmaya
  devam eder. Böylece hatayı göstermek isteyen örnek gözler defteri kesmez. Hata konumu göz adıyla verilir
  (`göz 3 - Satır 2`). Başka bir gözde tanımlanan işlevdeki hatada, işlevin tanımlandığı göz gösterilir.
- **Uyarılar** (ör. boş aralık) çıktının sonuna eklenir.
- **Klavye:** Defter etkileşimsiz çalışır. `oku`, `girdi` ve `sayı_oku` açık bir hata verir. Değeri doğrudan yaz
  (`ad = "Ayşe"`) ya da klavyeden okuyan programı `petek dosya.bal` ile çalıştır.
- **`temizle()`** ekranı değil, gözün o ana kadarki çıktısını siler.
- **Dosyalar ve modüller:** Göreli yollar (`dosya_oku("veri.txt")`, `kullan "araclar"`) defterin bulunduğu klasöre
  göredir. Bir defter çalıştırmasında `kullan` aynı dosyayı gözler arasında paylaşır (diskte metni değiştiyse sonraki
  `kullan` yenisini yükler); ayrı defter çalıştırmaları arasında durum sızmaz.
- **Kip:** Gözler eğitim kipinde çalışır. `# kip: sistem` bildiren göz açık bir hata verir.
- **Çıktı sınırı:** Bir gözün çıktısı 50.000 karakterden uzunsa kesilir ve sonuna bunu söyleyen bir satır eklenir.
- Komut satırında çalışma süresi sınırı yoktur. Sonsuz döngüde `Ctrl+C` ile, VS Code'da gözün durdurma düğmesiyle
  durdurulur.

## Komut satırı

| Komut | Ne yapar |
| --- | --- |
| `petek defter ders.defter` | Bütün kod gözlerini çalıştırır, çıktıları dosyaya yazar. Çıktılar zaten günceldiyse dosyaya dokunmaz. Hata veren gözler özette listelenir. |
| `petek ders.defter` | Aynısı (kısa yazım). |
| `petek defter ders.defter --html [-o sayfa.html]` | Defteri taze çalıştırıp tek dosya HTML sayfası üretir (varsayılan: `ders.html`). `.defter` dosyası değişmez. |
| `petek defter --json` | Editörler içindir: stdin'den `{"gozler": ["kod", ...], "dizin": "klasör"}` okur, stdout'a `{"surum": 1, "gozler": [{"cikti": "...", "hata": "..."}, ...]}` yazar. |

Hata veren göz bulunsa da çıkış kodu `0`'dır: hata gösteren gözler defterin içeriğinin parçası olabilir.

## HTML sayfası

`petek defter ders.defter --html` tek dosyalık bir sayfa üretir. Sayfa internet bağlantısı istemez; Petek'in
tarayıcıda çalışan motoru sayfanın içine gömülüdür.

- Anlatım biçimlenmiş Markdown olarak, kod gözleri düzenlenebilir kutular olarak görünür. Çıktılar ilk açılışta,
  sayfa üretilirken komut satırında alınan çıktılardır.
- **▶ Çalıştır** (ya da kutudayken `Ctrl+Enter`) o gözü ve üstündekileri yukarıdan sırayla yeniden çalıştırır; hepsinin
  çıktısı yenilenir. **Tümünü çalıştır** bütün gözleri çalıştırır, **Sıfırla** sayfayı ilk hâline döndürür.
- Açık ve koyu tema, telefon genişliği desteklenir.

Tarayıcıdaki motor komut satırıyla aynı sonucu verir; şu farklar dışında:

- Dosya işlevleri (`dosya_oku`, `dosya_yaz`, `csv_oku`, `çizim_kaydet` ...) tarayıcıda kapalıdır, açık bir hata verir.
- Çevrimdışı motorun desteklemediği yapılar (ör. `ekrana_çiz`, `zaman`, kip bildirimi) açıkça bildirilir. O göz ve
  sonrakiler çalıştırılmaz, çünkü ortam artık eksik olurdu.
- Çok uzun süren gözler motorun adım sınırında durdurulur.

## VS Code

Eklenti kuruluysa `.defter` dosyası **Petek Defteri** görünümünde açılır.

- Anlatım gözleri Markdown, kod gözleri Petek dilindedir. Yeni göz eklemek için gözlerin arasındaki **+ Kod** /
  **+ Markdown** düğmelerini kullan.
- Bir gözün yanındaki ▶ o gözü ve üstündeki bütün kod gözlerini çalıştırır. Sıra numarası gözün defterdeki sırasıdır
  (`[3]`); çalışan bütün gözlerin çıktısı yenilenir. **Tümünü Çalıştır** ve durdurma düğmesi de çalışır.
- Kaydedince çıktılar dosyadaki ` ```çıktı ` bloklarına yazılır.
- Yeni defter: Komut Paleti → **Petek: Yeni Defter** (ya da **Dosya → Yeni Dosya... → Petek Defteri**).
- Gözler `petek defter --json` ile çalışır; komut `petek.sunucu.komut` ayarından alınır.
- Bu aşamada dil sunucusu özellikleri (tanılama, tamamlama, bilgi balonu) defter gözlerinde kapalıdır, çünkü her göz
  tek başına denetlenseydi önceki gözlerde tanımlanan adlar "tanımsız" görünürdü. Gözlerde sözdizimi renklendirmesi
  çalışır.
- `.defter` dosyaları Gezgin'de kendi spiral defter simgesiyle görünür. Metin olarak açılırsa (**Reopen Editor With... →
  Text Editor**) anlatım Markdown, ` ```petek ` gözleri Petek olarak renklendirilir.
