# Petek Dili - VS Code / VSCodium Uzantısı

Petek programlama dili (`.bal`) için Visual Studio Code ve VSCodium sözdizimi renklendirmesi, AST tabanlı anlamsal renklendirme (Semantic Tokens), kod parçacıkları (snippets), çalıştırma/derleme komutları, Petek defteri (`.defter`) görünümü ve sıfır bağımlılıklı LSP istemcisi.

## 🌟 Özellikler

- **Zengin Sözdizimi, Özel Temalar ve Anlamsal Renklendirme:**
  - İki yerleşik renk teması (`Ctrl+K Ctrl+T`): **Petek Koyu (Bal Peteği)** ve **Petek Açık (Bal Peteği)** + özel `.bal` bal peteği simgesi ve renkli parantez çiftleri (`colorizedBracketPairs`).
  - Koşul (`eğer`, `ise`, `değilse`, `boşsa`), döngü (`her`, `için`, `iken`, `tekrarla`), dönüş (`döndür`, `kır`, `devam`), hata (`dene`, `yakala`, `olmazsa`), içe aktarma (`kullan`, `olarak`) ve bildirim (`işlev`, `kalıp`, `sabit`, `değişken`, `değişir`) ayrımı.
  - İşlev parametre listesi, adlandırılmış argümanlar (`ters: doğru`), sözlük anahtarları (`{"ad": "Arı"}`), `=>` kısa işlev parametreleri, tür açıklamaları (`: tam32`, `tam döndürür`), `kalıp` alan ve metot erişimleri (`bu.ad`, `k.rapor()`), `PI` ve `BÜYÜK_HARF` sabitleri.
  - Metin içi ifade ve Türkçe hal eki vurgulama (`"Merhaba {ad:e}, {x + 1}"`), üleştirme adımları (`2'şer`, `5'er`), belgeleme yorumları (`##`, `/** ... */`), yorum etiketleri (`TODO`, `FIXME`, `NOT`, `UYARI`) ve `0.7.0`'da kaldırılan `eklen` için üstü çizili uyarı.
  - **Anlamsal Renklendirme (Semantic Tokens):** `petek lsp` üzerinden gerçek kapsam analiziyle sabit (`readonly`), parametre, tür, kalıp sınıfı, alan, metot, kullanıcı işlevi, modül ve yerleşik ayrımı (`semanticTokenScopes` sayesinde tüm VS Code temalarıyla uyumlu).
- **Akıllı Editör Deneyimi:**
  - Türkçe harf destekli sözcük seçimi (`çğıöşüÇĞİÖŞÜ`) ve girinti tabanlı kod katlama (folding) + `# bölge` / `# son_bölge` işaretleri.
  - 17 hazır Türkçe kod parçacığı (`islev`, `kalip`, `eger`, `egerd`, `her`, `her2`, `icin`, `iken`, `kez`, `sec`, `dene`, `sabit`, `yaz`, `kisa`, `uretici`, `dogrula`, `kullan`).
  - Editör başlık çubuğundan tek tıkla çalıştırma (`▶`), `--hızlı` çalıştırma, `petek denetle` ve `petek derle` komutları.
- **Yerleşik Dil Sunucusu (`petek lsp`):**
  - Canlı `petek denetle` tanılamaları, akıllı tamamlama (`.`, `kalıp` örnekleri dahil), üst yorumlu (`##`/`#`) ve tür çıkarımlı bilgi balonu (**Hover**), Belge Sembolleri (**Outline**), **Tanıma Git (`F12`)** ve **İmza Yardımı (`(` / `,`)**. Hepsi imlecin bulunduğu işlevin parametrelerini, bloklarda ve döngülerde bağlanan adları, iç işlevleri ve `kullan` ile yüklenen kovanların üyelerini de bilir; kovandaki bir işlevde **Tanıma Git** o kovanın dosyasını açar.
  - **Belge İçi Vurgulama (Document Highlight):** İmleç altındaki sembolün tüm okuma/yazma noktalarını vurgular.
  - **Tüm Başvuruları Bul (`Shift+F12`)** ve **Kapsam-Duyarlı Yeniden Adlandırma (`F2`)**: Yerel parametre, değişken, işlev ve `kalıp` alan/metotlarını güvenle yeniden adlandırır.
  - **Tek Tıkla Hızlı Düzeltmeler (`Ctrl+.`):** `eklen` → `ekle`/`ekli`, sözlükte `s.a` → `s["a"]`, metotta unutulan `bu.` (`bal` → `bu.bal`), unutulan parantez (`l.uzunluk` → `l.uzunluk()`), İngilizce → Türkçe (`l.append(3)` → `l.ekle(3)`) ve yazım hatası düzeltmeleri (kovan üyelerinde ve nokta çağrılarında da).
  - **Satır İçi İpuçları (Inlay Hints):** Tür yazılmamış değişkenlerde çıkarılan tür (`: tam`, `: metin`) ve çok argümanlı çağrılarda parametre adları.
  - **Belge Biçimlendirme (`Shift+Alt+F`):** Metin, yorum ve `2'şer` gibi üleştirmeleri bozmadan boşluk, virgül, işleç ve sekmeleri düzenler.
  - **Modül Bağlantıları:** `kullan "araclar"` satırındaki modül adına `Ctrl+tıklayınca` modül dosyası açılır (yorumlayıcının arama kuralıyla: belgenin klasöründe `ad`, sonra `ad.bal`).
  - **Petek güncellenince kendiliğinden yeniden başlar:** Sunucu, Python kaynak dizinini bildirir; oradaki bir `.py` dosyası değişince (depoda geliştirme, `git pull`, `pipx upgrade`) eklenti sunucuyu yeniden başlatır. Böylece eski sunucu süreci yeni sözdizimine yanlış hata çizmez. Elle yeniden başlatmak için durum çubuğundaki **Petek** öğesine tıklayın ya da **Petek: Dil Sunucusunu Yeniden Başlat** komutunu çalıştırın.
- **Test Gezgini (Sınavlar):**
  - Çalışma alanındaki sınav dosyaları (`sinav_*.bal`, `test_*.bal`, `*_sınav.bal` ..., yanında `.beklenen` olan dosyalar ya da üst düzeyde `test_`/`sına_`/`sina_` işlevi ya da işlev `örnekler:` bloğu tanımlayanlar), içlerindeki sınav işlevleri ve işlev örnekleri (`kare örneği 1`, `kare örneği 2` ...; her örnek kendi satırında) **Test** görünümünde listelenir.
  - Satır başındaki `▶` ile tek işlev, dosya ya da hepsi çalışır (**Çalıştır** ya da **Hızlı çalıştır (`--hızlı`)**); kalan sınavın hata iletisi hata satırında gösterilir, `.beklenen` farkı yan yana karşılaştırma olarak açılır, sınavın ekran çıktısı sınav çıktı panelindedir.
  - Arka planda `petek test --json dosya.bal::test_ad` (örnek için `dosya.bal::kare örneği 2`) kullanılır; kaydedilmemiş sınav dosyası önce kaydedilir.
- **Petek Defteri (`.defter`):**
  - `.defter` dosyaları defter görünümünde açılır: Markdown anlatım gözleri ve Petek kod gözleri, her gözün çıktısı altında. Dosya düz Markdown'dur (` ```petek ` kod gözü, ardından ` ```çıktı `); kaydedince çıktılar dosyaya yazılır.
  - Gözler **yukarıdan sırayla** çalışır: bir gözün ▶ düğmesi o gözü ve üstündeki bütün kod gözlerini aynı ortamda baştan çalıştırır, hepsinin çıktısı yenilenir (gizli durum yok). Bir gözdeki hata yalnız o gözü durdurur. **Tümünü Çalıştır** ve durdurma düğmesi desteklenir.
  - Yeni defter: **Petek: Yeni Defter** (ya da **Dosya → Yeni Dosya...**). Arka planda `petek defter --json` kullanılır (komut `petek.sunucu.komut` ayarından).
  - Bu aşamada dil sunucusu özellikleri defter gözlerinde kapalıdır (her göz tek başına denetlenseydi önceki gözlerdeki adlar "tanımsız" görünürdü); gözlerde sözdizimi renklendirmesi çalışır. Biçim ve komut satırı için bkz. [docs/DEFTER.md](../../docs/DEFTER.md).
  - `.defter` dosyaları Gezgin'de kendi spiral defter simgesiyle görünür. Metin olarak açıldığında (ör. **Reopen Editor With... → Text Editor**) anlatım Markdown, ` ```petek ` gözleri Petek olarak renklendirilir.
- **Derlenebilirlik Göstergesi:** Durum çubuğu etkin dosyanın `petek derle` ile yerel koda derlenip derlenemeyeceğini gösterir (`⚡ Derlenebilir` / `⊘ Derlenemez`). Derlenemiyorsa ipucu nedeni ve satırı (neden `kullan` ile yüklenen bir dosyadaysa o dosyayı da) söyler; tıklayınca satıra gidilir ya da program yorumlayıcıda çalıştırılır. C derleyicisi çağrılmaz, derleyicinin kendi ret kararı kullanılır.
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

Kurulumdan sonra editörde `Ctrl+Shift+P` → **`Developer: Reload Window`** çalıştırın. Bağlantı depoyu gösterdiği için eklenti dosyaları hep günceldir; eklentinin kendisi (`extension.js`, dilbilgisi, simgeler) değişince yine pencereyi yeniden yükleyin. Dil sunucusu kendiliğinden yeniden başlar.

Eklenti simgesi (`images/eklenti-ikon.png`) `.bal` simgesinden (`images/petek-ikon.svg`) üretilir. Simgeyi değiştirdikten sonra `python3 editor/vscode-petek/images/eklenti_ikonu_uret.py` çalıştırın (Inkscape gerekir).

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
