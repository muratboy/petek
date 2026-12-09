# Petek Dili - VS Code / VSCodium Uzantısı

Petek programlama dili (`.bal`) için Visual Studio Code ve VSCodium sözdizimi renklendirmesi, AST tabanlı anlamsal renklendirme (Semantic Tokens), kod parçacıkları (snippets), çalıştırma/derleme komutları ve sıfır bağımlılıklı LSP istemcisi.

## 🌟 Özellikler

- **Zengin Sözdizimi, Özel Temalar ve Anlamsal Renklendirme:**
  - İki yerleşik renk teması (`Ctrl+K Ctrl+T`): **Petek Koyu (Bal Peteği)** ve **Petek Açık (Bal Peteği)** + özel `.bal` bal peteği simgesi ve renkli parantez çiftleri (`colorizedBracketPairs`).
  - Koşul (`eğer`, `ise`, `değilse`, `boşsa`), döngü (`her`, `için`, `iken`, `tekrarla`), dönüş (`döndür`, `kır`, `devam`), hata (`dene`, `yakala`, `olmazsa`), içe aktarma (`kullan`, `olarak`) ve bildirim (`işlev`, `kalıp`, `sabit`, `değişken`, `değişir`) ayrımı.
  - İşlev parametre listesi, adlandırılmış argümanlar (`ters: doğru`), sözlük anahtarları (`{"ad": "Arı"}`), `=>` kısa işlev parametreleri, tür açıklamaları (`: tam32`, `tam döndürür`), `kalıp` alan ve metot erişimleri (`bu.ad`, `k.rapor()`), `PI` ve `BÜYÜK_HARF` sabitleri.
  - Metin içi ifade ve Türkçe hal eki vurgulama (`"Merhaba {ad:e}, {x + 1}"`), üleştirme adımları (`2'şer`, `5'er`), belgeleme yorumları (`##`, `/** ... */`), yorum etiketleri (`TODO`, `FIXME`, `NOT`, `UYARI`) ve `0.7.0`'da kaldırılan `eklen` için üstü çizili uyarı.
  - **Anlamsal Renklendirme (Semantic Tokens):** `petek lsp` üzerinden gerçek kapsam analiziyle sabit (`readonly`), parametre, tür, kalıp sınıfı, alan, metot, kullanıcı işlevi, modül ve yerleşik ayrımı (`semanticTokenScopes` sayesinde tüm VS Code temalarıyla uyumlu).
- **Akıllı Editör Deneyimi:**
  - Türkçe harf destekli sözcük seçimi (`çğıöşüÇĞİÖŞÜ`) ve girinti tabanlı kod katlama (folding) + `# bölge` / `# son_bölge` işaretleri.
  - 17 hazır Türkçe kod parçacığı (`islev`, `kalip`, `eger`, `egerd`, `her`, `her2`, `icin`, `iken`, `kez`, `sec`, `dene`, `sabit`, `yazdir`, `kisa`, `uretici`, `dogrula`, `kullan`).
  - Editör başlık çubuğundan tek tıkla çalıştırma (`▶`), `--hızlı` çalıştırma, `petek denetle` ve `petek derle` komutları.
- **Yerleşik Dil Sunucusu (`petek lsp`):**
  - Canlı `petek denetle` tanılamaları, akıllı tamamlama (`.`, `kalıp` örnekleri dahil), üst yorumlu (`##`/`#`) ve tür çıkarımlı bilgi balonu (**Hover**), Belge Sembolleri (**Outline**), **Tanıma Git (`F12`)** ve **İmza Yardımı (`(` / `,`)**.
  - **Belge İçi Vurgulama (Document Highlight):** İmleç altındaki sembolün tüm okuma/yazma noktalarını vurgular.
  - **Tüm Başvuruları Bul (`Shift+F12`)** ve **Kapsam-Duyarlı Yeniden Adlandırma (`F2`)**: Yerel parametre, değişken, işlev ve `kalıp` alan/metotlarını güvenle yeniden adlandırır.
  - **Tek Tıkla Hızlı Düzeltmeler (`Ctrl+.`):** `eklen` → `ekle`/`ekli`, sözlükte `s.a` → `s["a"]`, İngilizce → Türkçe ve yazım hatası düzeltmeleri.
  - **Satır İçi İpuçları (Inlay Hints):** Tür yazılmamış değişkenlerde çıkarılan tür (`: tam`, `: metin`) ve çok argümanlı çağrılarda parametre adları.
  - **Belge Biçimlendirme (`Shift+Alt+F`):** Metin, yorum ve `2'şer` gibi üleştirmeleri bozmadan boşluk, virgül, işleç ve sekmeleri düzenler.
  - **Modül Bağlantıları:** `kullan "araclar"` satırındaki modül adına `Ctrl+tıklayınca` modül dosyası açılır (yorumlayıcının arama kuralıyla: belgenin klasöründe `ad`, sonra `ad.bal`).
- **Test Gezgini (Sınavlar):**
  - Çalışma alanındaki sınav dosyaları (`sinav_*.bal`, `test_*.bal`, `*_sınav.bal` ..., yanında `.beklenen` olan dosyalar ya da üst düzeyde `test_`/`sına_`/`sina_` işlevi ya da işlev `örnekler:` bloğu tanımlayanlar), içlerindeki sınav işlevleri ve işlev örnekleri (`kare örneği 1`, `kare örneği 2` ...; her örnek kendi satırında) **Test** görünümünde listelenir.
  - Satır başındaki `▶` ile tek işlev, dosya ya da hepsi çalışır (**Çalıştır** ya da **Hızlı çalıştır (`--hızlı`)**); kalan sınavın hata iletisi hata satırında gösterilir, `.beklenen` farkı yan yana karşılaştırma olarak açılır, sınavın `yazdır` çıktısı sınav çıktı panelindedir.
  - Arka planda `petek test --json dosya.bal::test_ad` (örnek için `dosya.bal::kare örneği 2`) kullanılır; kaydedilmemiş sınav dosyası önce kaydedilir.
- **Derlenebilirlik Göstergesi:** Durum çubuğu etkin dosyanın `petek derle` ile yerel koda derlenip derlenemeyeceğini gösterir (`⚡ Derlenebilir` / `⊘ Derlenemez`). Derlenemiyorsa ipucu nedeni ve satırı söyler; tıklayınca satıra gidilir ya da program yorumlayıcıda çalıştırılır. C derleyicisi çağrılmaz, derleyicinin kendi ret kararı kullanılır.
- **Komutlar:** `Petek: Etkileşimli Kabuğu (REPL) Aç` ve `Petek: Öğreticiyi Aç` (12 derslik çevrimdışı öğretici tarayıcıda açılır; sunucu ya da port gerekmez).

---

## 🚀 Kurulum

### VS Code
```bash
ln -sfn "$(pwd)/editor/vscode-petek" ~/.vscode/extensions/petek.petek-dili-0.1.0
```

### VSCodium
```bash
ln -sfn "$(pwd)/editor/vscode-petek" ~/.vscode-oss/extensions/petek.petek-dili-0.1.0
```

Kurulumdan sonra editörde `Ctrl+Shift+P` → **`Developer: Reload Window`** çalıştırın.

---

## ⚙️ Ayarlar

| Ayar | Tür | Varsayılan | Açıklama |
| --- | --- | --- | --- |
| `petek.sunucu.etkin` | `boolean` | `true` | Dil sunucusunu (LSP) etkinleştirir. |
| `petek.sunucu.komut` | `array` | `["petek", "lsp"]` | Dil sunucusunu başlatan komut (depodan: `["python3", "/yol/petek/ana.py", "lsp"]`). |
| `petek.denetim` | `boolean` | `true` | `petek denetle` statik tür ve kural denetimlerini etkinleştirir. |
| `petek.anlamsalRenklendirme` | `boolean` | `true` | AST tabanlı anlamsal renklendirmeyi (Semantic Tokens) etkinleştirir. |
| `petek.satirIciIpuclari` | `boolean` | `true` | Tür ve çok argümanlı parametre satır içi ipuçlarını (Inlay Hints) gösterir. |
| `petek.derlenebilirlikGostergesi` | `boolean` | `true` | Durum çubuğunda etkin dosyanın `petek derle` ile derlenebilirliğini (değilse nedeni ve satırı) gösterir. |

> `petek` komutu sistem `PATH` içinde değilse `petek.sunucu.komut` ayarına `["python3", "/tam/yol/petek/ana.py", "lsp"]` yazın; çalıştırma/denetleme/derleme komutları, Test Gezgini, kabuk ve öğretici de bu ayarı otomatik olarak kullanır.
