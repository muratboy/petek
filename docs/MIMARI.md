# Mimari

Bu belge Petek'in kaynak kodunun nasıl düzenlendiğini anlatır: bir `.bal` dosyasının geçtiği aşamalar, modüllerin görevleri, aynı dilin dört ayrı çalıştırma yolunda nasıl aynı davrandığı ve bunun nasıl sınandığı. Katkı vermek istiyorsan bunun ardından [Katkı Rehberi](../CONTRIBUTING.md)'ni oku.

## Kaynaktan çıktıya

```mermaid
flowchart LR
    kaynak["program.bal"] --> sozcuk["Sözcük çözümleyici<br/>belirtec.py"]
    sozcuk --> ayristirici["Ayrıştırıcı<br/>ayristirici.py"]
    ayristirici --> ast(["AST"])
    ast --> yorumlayici["Yorumlayıcı<br/>yorumlayici.py"]
    ast --> cevirici["Çevirici<br/>cevirici.py"]
    ast --> denetleyici["Statik denetleyici<br/>denetle.py"]
    ast --> cikarim["Tür çıkarımı<br/>tur_cikarimi.py"]
    cevirici --> python["Python kodu<br/>--hızlı"]
    cikarim --> carka["C arka ucu<br/>c_arka_uc.py"]
    carka --> cc["cc / gcc / clang"]
    cc --> ikili["Yerel ikili"]
    yorumlayici --> ortak["Ortak çalışma anı<br/>calisma.py, yerlesik.py, hata.py"]
    python --> ortak
```

1. **Sözcük çözümleyici** (`belirtec.py`) kaynağı Unicode NFC'ye getirir, belirteçlere ayırır, girintiden blok belirteçleri üretir ve dosyanın kipini (`# kip: sistem`) belirler. Türkçe anahtar kelime tabloları ve Türkçe harfsiz yazımların katlanması buradadır.
2. **Ayrıştırıcı** (`ayristirici.py`) belirteçlerden soyut sözdizim ağacını (AST) kurar. Sözdizimi hatalarının çoğu kullanıcının yazdığından türetilmiş bir düzeltme önerisi taşır (eski dilim yazımı, başka dillerden gelen alışkanlıklar ...).
3. AST'yi dört yol işler: **yorumlayıcı** doğrudan çalıştırır, **çevirici** Python koduna çevirir, **denetleyici** çalıştırmadan inceler, **tür çıkarımı** ise derleyiciye tür bilgisi hazırlar.

## Çalıştırma yolları

| Yol | Nasıl çağrılır | Ne yapar | Kaynak |
|---|---|---|---|
| Yorumlayıcı | `petek program.bal` | AST'yi ağaç üzerinde yürüterek çalıştırır. Dilin **başvuru anlamıdır**: öteki yollar onunla aynı çıktıyı vermek zorundadır. | `yorumlayici.py` |
| Çevirici | `petek --hızlı program.bal` | AST'yi Python kaynağına çevirip çalıştırır. | `cevirici.py` |
| Derleyici | `petek derle program.bal` | Türleri çıkarır, C11 kodu üretir, C derleyicisiyle yerel ikiliye çevirir. Ondalıklı sayılar libmpdec ile, bellek varsa libgc ile yönetilir. | `tur_cikarimi.py`, `c_arka_uc.py` |
| Tarayıcı motoru | öğretici, `petek html`, defter HTML sayfaları | JavaScript ile yazılmış ayrı bir Petek motoru; sunucusuz, çevrimdışı çalışır. | `ogretici_motor.js` |

**Sistem kipi** (`# kip: sistem`) ayrı bir katmandır: kesin statik türler (`denetle.py`), sistem kipi yorumlayıcısı (`yorumlayici.py` içinde `SistemYorumlayici`), C arka ucu ve doğrudan x86-64 Assembly arka ucu (`asm_arka_uc.py`). `oz_derleyici/` klasöründe, sistem kipinde yazılmış ve kendini sözcüklerine ayırabilen bir Petek sözcük çözümleyicisi vardır (kendi kendini barındırma denemesi). Bu katman dondurulmuştur.

## Tek anlam ilkesi

Aynı program hangi yoldan çalışırsa çalışsın aynı sonucu vermelidir. Bir yol bir yapıyı doğru çalıştıramıyorsa **açıkça reddeder**, sessizce farklı sonuç üretmez. Bunu sağlayan düzenlemeler:

- **Ortak çalışma anı:** İşleçlerin anlamı, indeks ve dilim kuralları, aralıklar gibi temel işlemler `calisma.py`'de tek yerde tanımlıdır; yorumlayıcı ve çevirici aynı kodu çağırır.
- **Ortak hata dili:** Kullanıcıya gösterilen bütün iletiler Türkçedir ve `hata.py`'den gelir. Python ya da işletim sistemi iletileri (`istisna_turkce`, `dosya_hatasi`) Türkçeye çevrilir; derlenmiş programların C çalışma anındaki hata tablosu da buradan üretilir.
- **Açık ret:** Derleyici güvenle derleyemediği yapıda satırı gösterip yorumlayıcıyı önerir; tarayıcı motoru desteklemediği yerleşikte açık bir ileti verir.
- **Diferansiyel testler:** Aynı programlar yorumlayıcıda, çeviricide, derlenmiş ikilide ve tarayıcı motorunda çalıştırılıp çıktıları karşılaştırılır ([Testler](#testler)).

## Modüller

| Dosya | Görevi |
|---|---|
| `ana.py` | Komut satırı: alt komutlar ve seçenekler ([Komut Satırı](KOMUTLAR.md)). `__main__.py` ile `python3 -m petek` de çalışır. |
| `belirtec.py` | Sözcük çözümleyici, girinti yönetimi, anahtar kelime tabloları, kip bildirimi. |
| `ayristirici.py` | Ayrıştırıcı ve AST düğümleri; sözdizimi hataları ve düzeltme önerileri. |
| `yorumlayici.py` | Ağaç yürüten yorumlayıcı, kapsam ve ortam yönetimi, kalıplar, işçi arılar; sistem kipi yorumlayıcısı. |
| `calisma.py` | İşleçler, indeks/dilim, aralık gibi ortak çalışma anı işlemleri (AST'den bağımsız). |
| `ag.py` | HTTP sunucusu yerleşiklerinin çalışma anı (tek döngü, beklemesiz soketler); C karşılığı `c_arka_uc.C_HTTP`. |
| `surec.py` | Çalışan programla konuşma yerleşiklerinin çalışma anı (`süreç_*`); C karşılığı `c_arka_uc.C_SUREC_KONUSMA`. |
| `yerlesik.py` | Yerleşik işlevler ve varsayılan ortam; yerleşiklerin parametre ve dönüş türü tabloları. |
| `hata.py` | Hata sınıfları, hata iletisi biçimi, ipuçları, Python/OS iletilerinin Türkçe karşılıkları. |
| `cevirici.py` | AST → Python çevirici (`--hızlı`, `petek python`). |
| `denetle.py` | Statik tür, kapsam, çağrı ve aralık denetleyicisi (`petek denetle`); sistem kipinin tür kuralları. |
| `kesin_hata.py` | Her değerde hata veren işlemi, türün temsilci değerleriyle çalışma anı işlevlerini deneyerek bulur; denetleyici ve derleyici ortak kullanır. |
| `tur_cikarimi.py` | Tür yazılmamış kod için tür çıkarımı: sabit noktalı, akışa duyarsız, liste öğeleri için birleşim-bul (union-find), monomorflaştırma. |
| `ic_islev.py` | İşlevin içinde tanımlanan işlevleri, yakaladıkları değişkenlerle birlikte dosya düzeyine taşır; `tur_cikarimi.py` çözümlemeden önce çağırır. |
| `arilar.py` | `arı başlat`, `arı_başlat` ve `petek_kuyruğu`nu gizli kalıplara ve işlevlere indirger; `tur_cikarimi.py` çözümlemeden önce çağırır. C karşılığı `c_arka_uc.C_ARILAR`. |
| `c_arka_uc.py` | C11 kod üreteci ve gömülü C çalışma anı; `petek derle`. |
| `asm_arka_uc.py` | Sistem kipi için doğrudan x86-64 Assembly arka ucu. |
| `cizim.py` | Arı Çizim motoru: terminal önizlemesi ve SVG çıktısı. |
| `kabuk.py` | Etkileşimli kabuk (REPL). |
| `web.py` | Oyun alanı ve öğretici için yerel HTTP sunucusu; güvenli kip sınırları. |
| `ogretici.py` | 12 derslik müfredat, belgelerden üretilen Rehber (Dil Rehberi, Yerleşik İşlevler, Komut Satırı) ve tek dosya HTML öğretici üreteci. |
| `ogretici_motor.js` | Tarayıcıda çalışan JavaScript Petek motoru. |
| `defter.py` | Petek defteri: biçim, gözleri yukarıdan sırayla çalıştırma, HTML üreteci (`petek defter`). |
| `lsp.py` | Dil sunucusu (`petek lsp`): JSON-RPC 2.0 üzerinden tanılama, tamamlama, gezinme, yeniden adlandırma ... |

| Klasör | İçeriği |
|---|---|
| `editor/vscode-petek/` | VS Code / VSCodium eklentisi: dilbilgisi ve temalar, bağımlılıksız LSP istemcisi (`extension.js`), Test Gezgini (`sinav.js`), defter görünümü (`defter.js`) ve testleri. |
| `ornekler/` | Örnek programlar; yanlarındaki `.beklenen` dosyaları beklenen çıktılardır. |
| `oz_derleyici/` | Sistem kipinde yazılmış öz-sözcük çözümleyici. |
| `tests/` | Test paketleri ([aşağıda](#testler)). |
| `docs/` | Belgeler ([dizin](README.md)), Petek Geliştirme Önerileri (`pgo/`), README görselleri (`gorseller/`). |
| `.github/workflows/` | Python 3.10–3.13 üzerinde testleri koşan sürekli tümleştirme (`ci.yml`) ve oyun alanıyla öğreticiyi GitHub Pages'te yayımlayan iş akışı (`pages.yml`). |

## Testler

Test paketleri `tests/` klasöründedir; kurulan pakete girmezler.

| Test paketi | Neyi sınar |
|---|---|
| `tests/test_petek.py` | Dilin birim ve tümleşik testleri: sözdizimi, anlam, yerleşikler, hata iletileri, kabuk, dil sunucusu. |
| `tests/test_ornekler.py` | `ornekler/*.bal` çıktıları `.beklenen` dosyalarıyla aynı mı? Klavye girdisine, rastgeleliğe, saate ya da arıların sırasına bağlı örnekler belirlenmiş girdiyle iki yolda (yorumlayıcı, `--hızlı`) geçici klasörde çalışır; çıktının değişen kısımları sabitlenip `tests/ornek_ciktilari/` ile karşılaştırılır. |
| `tests/test_belgeler.py` | Belgelerdeki her ` ```petek ` örneği çalışıyor ve çıktısı belgedekiyle aynı mı; bağlantılar ve başlık çapaları geçerli mi? |
| `tests/test_cevirici.py` | Çevirici: yorumlayıcıyla aynı çıktı ve aynı hatalar. |
| `tests/test_denetle.py` | Statik denetleyici: kapsam, tür uyumu, aralık, çağrı; yanlış alarm olmaması. |
| `tests/test_derleme.py` | Tür çıkarımlı derleme: yorumlayıcı = derlenmiş ikili, açık retler. |
| `tests/test_c_arka_uc.py`, `test_asm_arka_uc.py`, `test_sistem.py`, `test_oz_derleyici.py` | Sistem kipi: kurallar, C ve Assembly arka uçları, öz-sözcük çözümleyici. |
| `tests/test_ogretici_motor.py` | Tarayıcı motoru = yorumlayıcı. |
| `tests/test_surec.py` | Dış program yerleşikleri (`komut_çalıştır` girdisi, `süreç_*`): bütün kiplerde aynı çıktı. |
| `tests/test_http.py` | HTTP sunucusu: yorumlayıcı, `--hızlı` ve derlenmiş programın yanıtları bayt bayt aynı. |
| `tests/test_defter.py` | Defter biçimi, çalıştırma anlamı, komut satırı, Python ve JavaScript uygulamalarının denkliği. |
| `tests/test_editor.py` | VS Code eklentisi: dilbilgisi ve anahtar kelime kapsamı, JavaScript LSP istemcisi, Test Gezgini ve defter görünümü (Node.js testleri). |

Çalıştırma komutları ve hangi testin hangi aracı gerektirdiği: [Katkı Rehberi → Testler](../CONTRIBUTING.md#testler).

## Üretilen dosyalar

Bazı dosyalar elle değil, kaynaktan üretilir; kaynağı değiştirince yeniden üret:

| Dosya | Üreten komut |
|---|---|
| `docs/ogretici.html` (Rehber bölümü `docs/DIL_REHBERI.md`, `docs/YERLESIKLER.md` ve `docs/KOMUTLAR.md`'den gelir) | `python3 ana.py ogretici --html` |
| `petek_oyun_alani.html` | `python3 ana.py html` |
| `ornekler/*.beklenen`, `tests/ornek_ciktilari/` | `python3 tests/test_ornekler.py --guncelle` |
| Belgelerdeki ` ```çıktı ` blokları | `python3 tests/test_belgeler.py --guncelle` |
| `docs/gorseller/vitrin.svg`, `docs/gorseller/hata-iletisi.svg` | `python3 docs/gorseller/vitrin_uret.py` |

## Dil nasıl değişir?

Sözdizimine ya da anlama yapılacak her değişiklik bir **Petek Geliştirme Önerisi (PGÖ)** ile önerilir ([şablon](pgo/0000-sablon.md)). Kabul edilen değişiklik [Dil Tanımı](DIL_TANIMI.md)'na işlenir. Sürümleme ve kaldırma süreci: [Dil Tanımı §6](DIL_TANIMI.md#6-sürüm-politikası).
