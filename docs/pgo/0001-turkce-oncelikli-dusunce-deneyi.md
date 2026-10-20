# PGÖ 0001: Türkçe-Öncelikli Dil Tasarımı Düşünce Deneyi

- **PGÖ Numarası:** 0001
- **Yazar(lar):** Murat Boy
- **Durum:** Taslak (Araştırma / Karar Girdisi)
- **Tür:** Sözdizimi | Semantik | Tasarım Analizi
- **Hedef Sürüm:** 0.6.0 / 1.0.0 öncesi mimari karar
- **Oluşturulma Tarihi:** 2026-11-20
- **Son Güncelleme:** 2026-11-20

---

## 1. Başlık ve Kısa Özet
Bu belge, `ornekler/` dizinindeki 7 gerçek `.bal` programını *"Programlama dilleri İngilizce yerine sıfırdan Türkçe kurgulansaydı nasıl yazılırdı?"* sorusuyla yeniden yazarak bugünkü Petek ile yan yana karşılaştırır. Amaç; kâğıt üzerindeki sezgileri gerçek kodla sınayarak **gerçekten kısıtladığımız Türkçe avantajlarını**, **araç/okunabilirlik bedeli ağır olan tuzakları** ve **`[?]` işaretli son-takılı yüklem sözdiziminin** geleceğini somut verilerle belirlemektir.

## 2. Durum
Taslak — dil tasarım önerileri kapsamında oluşturuldu. Bu belge doğrudan kod değişikliği yapmaz; bir sonraki tasarım kararlarına (özellikle 0.6 / 1.0 yönüne) somut kanıt sağlar.

## 3. Gerekçe
Petek (ve dünyadaki neredeyse tüm modern programlama dilleri), İngilizcenin SVO (Özne-Yüklem-Nesne), edatlı ve az çekimli yapısından türeyen Algol/C/Python geleneğini miras alır. Türkçe ise SOV (Özne-Nesne-Yüklem), son-takılı ve sondan eklemeli (aglutinatif) bir dildir.

Şu iki soruya kod üzerinden dürüst yanıt arıyoruz:
1. İngilizce dil kalıplarını çevirerek Türkçenin programlamada doğal avantaj sağlayacağı hangi yapıları farkında olmadan kısıtladık?
2. Buna karşılık, "kulağa çok Türkçe gelen" hangi fikirler gerçek bir üretim dilinde belirsizlik, arama/IDE zorluğu veya okuma maliyeti üretir?

---

## 4. Ayrıntılı Tasarım: 7 Gerçek Örnek Üzerinde Yan Yana Karşılaştırma

### Deney 1 — Koşullar (`ornekler/03_kosullar.bal`)

**Bugünkü Petek:**
```petek
değişken puan = 82

eğer puan >= 85 ise
    yazdır("Sonuç: Pekiyi (5)")
değilse eğer puan >= 70 ise
    yazdır("Sonuç: İyi (4)")
değilse eğer puan >= 55 ise
    yazdır("Sonuç: Orta (3)")
değilse
    yazdır("Sonuç: Kaldı (1)")
son
```

**Türkçe-Öncelikli Kurgu (Baştaki `eğer` olmadan `ise` + değer üreten ifade):**
```petek
puan = 82

# Biçim A — Deyim bloğu (baştaki İngilizce 'if' çevirisi 'eğer' yok):
puan >= 85 ise:
    yazdır("Sonuç: Pekiyi (5)")
yoksa puan >= 70 ise:
    yazdır("Sonuç: İyi (4)")
yoksa puan >= 55 ise:
    yazdır("Sonuç: Orta (3)")
yoksa:
    yazdır("Sonuç: Kaldı (1)")

# Biçim B — Değer üreten şart ifadesi (expression-oriented):
sonuç =
    puan >= 85 ise "Pekiyi (5)"
    puan >= 70 ise "İyi (4)"
    puan >= 55 ise "Orta (3)"
    yoksa          "Kaldı (1)"
yazdır("Sonuç:", sonuç)
```

- **Bulgu:** Baştaki `eğer` İngilizce `if` kelimesinin doğrudan izidir; Türkçede şartı sondaki `ise` zaten taşır. Petek bunu döngülerde (`sayac > 0 iken`, `1 .. 5 arası`) başarmış ama koşullarda `eğer` zorunluluğunda kalmıştır. `koşul ise` doğrudan desteklenince `if`, `elif`, `match` ve üçlü operatör (`ternary`) tek bir Türkçe yapıya indirgenir.
- **Maliyet:** Düşük. `ayristirici.py` içinde `_atama_veya_ifade` zaten ifade sonrasındaki son-takıları (`..`, `içinden`, `kez`, `iken`, `göre`) tanıyor; `BelirtecTuru.ISE` aynı desene oturur.

---

### Deney 2 — Döngüler ve Koruyucu Satırlar (`ornekler/04_donguler.bal`)

**Bugünkü Petek:**
```petek
2 .. 10 adım 2 arası her çift için
    yazdır("Çift sayı:", çift)
son

değişken geri = 5
iken geri > 0 yap
    yazdır("Geri sayım:", geri)
    geri -= 1
son

1 .. 10 arası her k için
    eğer k == 3 ise
        yazdır(k, "atlandı (devam)")
        devam
    son
    eğer k == 6 ise
        yazdır(k, "bulundu ve döngü durduruldu (kır)")
        kır
    son
    yazdır("İşlenen sayı:", k)
son
```

**Türkçe-Öncelikli Kurgu:**
```petek
2 .. 10 ikişer arası her çift için:
    yazdır("Çift sayı:", çift)

geri = 5
geri > 0 iken:
    yazdır("Geri sayım:", geri)
    geri -= 1

1 .. 10 arası her k için:
    k == 3 ise devam
    k == 6 ise kır
    yazdır("İşlenen sayı:", k)
```

- **Bulgu:** Petek döngü başlıklarında (`geri > 0 iken:`, `2 .. 10 ikişer`) zaten güçlü. Asıl eksiklik **tek satırlık koruyucu cümleler** (`k == 3 ise devam`, `n <= 1 ise ver 1`). `seç` içinde `"güneşli" ise yazdır(...)` tek satırda çalışırken, normal koşullarda çalışmaması tutarsızlık yaratıyor.

---

### Deney 3 — Listeler: Tam Morfoloji vs UFCS (`ornekler/05_listeler.bal`)

**Bugünkü Petek:**
```petek
değişken meyveler = ["Elma", "Armut", "Muz", "Çilek"]
yazdır("Meyve sayısı:", uzunluk(meyveler))
ekle(meyveler, "Karpuz")
değişken cikarilan = çıkar(meyveler, sıra: 2)
meyveler içinden her meyve için yap
    yazdır("🍎", meyve)
son
```

**Türkçe-Öncelikli — Uç A (Tam Morfolojik / Serbest Sıralı Hal Ekleri):**
```petek
meyveler = ["Elma", "Armut", "Muz", "Çilek"]
meyvelerin uzunluğunu yazdır
meyvelere "Karpuz" ekle
meyvelerden 2. çıkar -> çıkarılan
```

**Türkçe-Öncelikli — Uç B (Ölçülü SOV: UFCS + Boru + Çatı Ayrımı):**
```petek
meyveler = ["Elma", "Armut", "Muz", "Çilek"]
yazdır("Meyve sayısı:", meyveler.uzunluk())
meyveler.ekle("Karpuz")
çıkarılan = meyveler.çıkar(sıra: 2)
meyveler içinden her meyve için:
    yazdır("🍎", meyve)
```

- **Bulgu (En Kritik Ders):**
  - **Uç A gerçek kodda kırılıyor:** `meyveler` değişkeni tek dosyada `meyvelerin`, `meyvelere`, `meyvelerden`, `meyveleri` biçimlerine bölünüyor. Büyük bir üretim kod tabanında *"Find References"*, *"Rename Symbol"*, `grep`, kod inceleme ve belirsizlik çözümü (`kitabı` = belirtme mi iyelik mi?) ağır hasar alır. Parantezsiz çok argümanlı son-yüklem (`a b c f g`) iç içe çağrılarda Forth/RPN belirsizliğine düşer.
  - **Uç B gerçek kazancı veriyor:** **Evrensel İşlev Çağrısı (UFCS — `nesne.işlev(arg)` ↔ `işlev(nesne, arg)`)** sayesinde:
    1. Değişken adı (`meyveler`) her yerde tek ve sabittir (IDE/LSP/grep kusursuz).
    2. Akış sırası Türkçedir: **önce nesne, sonra işlem** (`meyveler.ekle("Karpuz")`, `sayılar.sırala().ters().ortalama()`).
    3. Şu an `calisma.py:nitelik_al` temel türlerde (`dizi`, `metin`, `sayı`) nokta erişimini kapattığı için bu doğal akış kısıtlanmış durumdadır.
  - Ayrıca `ekle(meyveler, "Karpuz")` (yerinde mutasyon) ile `sırala(meyveler)` (yeni kopya) arasındaki sessiz fark, Türkçe çatı/adlandırma sözleşmesiyle (`sırala` saf vs `sıralan` yerinde) görünür kılınabilir.

---

### Deney 4 — İşlevler ve Özyineleme (`ornekler/06_islevler.bal`)

**Bugünkü Petek:**
```petek
işlev mutlak_fark(a, b)
    eğer a > b ise
        döndür a - b
    değilse
        döndür b - a
    son
son

işlev faktoriyel(n)
    eğer n <= 1 ise
        döndür 1
    son
    döndür n * faktoriyel(n - 1)
son
```

**Türkçe-Öncelikli Kurgu (Parçalı / İfade Odaklı Tanım):**
```petek
işlev mutlak_fark(a, b):
    a > b ise a - b
    yoksa     b - a

işlev faktöriyel(n):
    n <= 1 ise 1
    yoksa      n * faktöriyel(n - 1)
```

- **Bulgu:** Matematiksel işlev çağrısı `mutlak_fark(25, 40)` ve `n * faktöriyel(n - 1)` İngilizce mirası değil, evrensel matematik gösterimidir; bunları `25 40 mutlak_fark` yapmak kodu bozar. Asıl fazlalık C/Python'un `deyim` vs `ifade` ayrımından gelen `döndür` tekrarlarıdır.

---

### Deney 5 — Boru Hattı, Üyelik ve `[?]` Son-Takılı Yüklem (`ornekler/09_yeni_sozdizimi.bal`)

**Bugünkü Petek:**
```petek
eğer "Lavanta" çiçekler içinde ise
    yazdır("🌸 Lavanta nektar sahası mevcut.")

eğer "Gül" çiçekler içinde değilse
    yazdır("🥀 Gül bu bölgede bulunmuyor.")

5 -> üç_ile_çarp -> on_ekle -> yazdır
```

**`[?]` Son-Takılı Yüklem Karşılaştırması:**
```petek
# 1. Mevcut [?] kural (ad '_mi' ile bitiyorsa parantezsiz son-takı çağrı):
sayı çift_mi                # çalışır
liste boş_mu değil          # çalışır
# Sorun: 11_kalip_ve_arilar.bal satır 29'daki 'dolu_mu = yanlış' gibi boolean
# değişkenler de '_mu' ile bitiyor! Ad üzerinden sihirli sözdizimi kuralı
# değişken ile işlev arasındaki sınırı bulanıklaştırıyor.

# 2. Ayrı soru edatı ('çift mi'):
sayı çift mi                # Türkçeye en yakın, ama tanım/ayrıştırma belirsizliği var
                            # ('işlev çift(n)' mi? 'x + y çift mi' önceliği ne?)

# 3. UFCS veya Boru Hattı (sıfır sihirli ad kuralı):
sayı.çift_mi()              # veya: sayı -> çift_mi
liste.boş_mu() değil        # genel son-takılı 'değil' ile
```

- **Bulgu:** Kullanıcının son-takılı yükleme `[?]` koyması son derece isabetlidir. Bir belirtecin sonunun `_mı/_mi/_mu/_mü` olmasından ötürü sözdiziminin değişmesi ("isim büyüsü"), `dolu_mu = yanlış` gibi boolean değişkenlerle çatışma potansiyeli taşır. UFCS (`nesne.işlev()`) + genel son-takılı `değil` (`nesne.boş_mu() değil`) aynı Türkçe akışı hiçbir isim büyüsü olmadan ve tam tip/IDE güvenliğiyle sağlar.

---

### Deney 6 — Arı Çizim DSL'i (`ornekler/10_ari_cizim_petek.bal`)

**Bugünkü Petek:**
```petek
çizim_temizle()
renk("altın")
1 .. 6 arası her yaprak için
    petek_çiz(40)
    sağa_dön(60)
```

**Türkçe-Öncelikli Kurgu:**
```petek
kullan "cizim" olarak arı
arı.temizle()
arı.renk("altın")
6 kez tekrarla:
    arı.petek_çiz(40)
    arı.sağa_dön(60)
```

- **Bulgu:** Emir kipleri mevcut Petek'te zaten çok doğal. Burada iyileştirme alanı dilbilgisi değil, `kullan ... olarak` ile birlikte çizim kovanının önek tekrarlarından (`çizim_temizle` → `temizle`) arındırılması ve kullanılmayan sayaç değişkenleri yerine `6 kez tekrarla:` kültürünün öne çıkarılmasıdır.

---

### Deney 7 — Kalıplar, Eşzamanlılık ve Son-Takılı Olumsuzlama (`ornekler/11_kalip_ve_arilar.bal`)

**Bugünkü Petek (kesit):**
```petek
kalıp Kovan:
    ad = "Bilinmeyen Kovan"
    bal_miktari = 0
    görev kur(bu, kovan_adi, baslangic_bali, ari_sayisi):
        bu.ad = kovan_adi
        bu.bal_miktari = baslangic_bali
        bu.isci_sayisi = ari_sayisi
    eylem bal_ekle(bu, miktar):
        bu.bal_miktari += miktar
        üret bu.bal_miktari
    işlem durum_raporu():
        ver "..."

iken değil nektar_peteği.bos_mu() yap:
    yazdır("📦 " + nektar_peteği.al())
```

**Türkçe-Öncelikli Kurgu:**
```petek
kalıp Kovan:
    ad = "Bilinmeyen Kovan"
    bal_miktarı = 0
    işçi_sayısı = 0

    işlev bal_ekle(miktar):
        bu.bal_miktarı += miktar
        döndür bu.bal_miktarı

    işlev durum_raporu():
        döndür "🏠 [{bu.ad}] Kovanı | Bal: {bu.bal_miktarı} gr"

nektar_peteği.boş_mu() değil iken:
    yazdır("📦 {nektar_peteği.al()}")
```

- **Bulgu:**
  1. `iken değil nektar_peteği.bos_mu() yap:` satırı tam bir İngilizce (`while not queue.is_empty():`) çevirisidir. Türkçede olumsuzlama sonda gelir: **`nektar_peteği.boş_mu() değil iken:`**. Şu an Petek genel `ifade değil` son-takısını desteklemiyor (yalnızca `içinde değil` ve `[?]` yüklemde destekliyor).
  2. Aynı dosyada `görev`, `eylem`, `işlem`, `ver`, `üret` gibi 5 eş anlamlı anahtar kelimenin karışık kullanılması, kodun tutarlılığını ve okuma hızını belirgin biçimde düşürüyor.

---

## 5. Geriye Uyum ve Karar Matrisi

Bu düşünce deneyinin somut sonuç tablosu:

| Öneri / Bulgu | Türkçe Kazancı | Üretim Dili & IDE Uyumu | Geriye Uyum | Tavsiye |
| :--- | :---: | :---: | :---: | :--- |
| **1. UFCS (`nesne.işlev(arg)` ↔ `işlev(nesne, arg)`)** | Çok yüksek (SOV akış) | Mükemmel (sabit adlar) | %100 uyumlu | **Uygulandı (Görev 12.1)** |
| **2. Baştaki `eğer` olmadan `koşul ise:` ve tek satır `koşul ise deyim`** | Çok yüksek | Mükemmel | %100 uyumlu | **Uygulandı (Görev 12.2)** |
| **3. Genel son-takılı `değil` (`ifade değil`)** | Yüksek (`boş_mu() değil iken:`) | Mükemmel | %100 uyumlu | **Uygulandı (Görev 12.1)** |
| **4. Değer üreten `ise ... yoksa` ifadesi** | Yüksek (parçalı matematik) | Mükemmel | %100 uyumlu | **Uygulandı (Görev 12.2)** |
| **5. Çatı ekleriyle mutasyon standardı (`sırala` vs `sıralan`)** | Orta-Yüksek | Yüksek | %100 uyumlu | **Uygulandı (Görev 12.3)** |
| **6. `[?]` Ad-temelli son-takılı yüklem (`x çift_mi`)** | Orta | Riskli (boolean alanlarla bulanıklık) | Kırıcı değil ama kural belirsiz | **Kaldırıldı; UFCS (`x.çift_mi()`) benimsendi (Görev 12.1)** |
| **7. Değişken gövdesine bitişik tam morfolojik çekim (`meyvelere`, `meyvelerden`)** | Görünürde yüksek | Düşük (Rename/grep/belirsizlik) | Büyük kırılma | **Elenmeli (yalnızca sınırlı/opsiyonel adlı argümanlarda kalsın)** |
| **8. Parantezsiz çok argümanlı SOV (`a b c f`)** | Görünürde yüksek | Düşük (iç içe çağrı belirsizliği) | Büyük kırılma | **Elenmeli (`f(x, y)` matematiksel ve evrensel)** |

## 6. Öğretim Etkisi
- **UFCS**, **baştaki `eğer` olmadan `koşul ise:`** ve **genel son-takılı `değil`** üçlüsü:
  - Türkçede düşünen öğrenciye en doğal cümle yapısını verir,
  - Aynı zamanda Python/Rust/Kotlin/D gibi gerçek üretim dillerine geçiş köprüsünü **zayıflatmaz, aksine güçlendirir** (UFCS = metot zincirleme, `ise ... yoksa` = expression-based Rust/Kotlin `if`).
- Tam morfolojik değişken çekiminden kaçınmak, öğrencinin "değişken adı değişmez bir etikettir" temel bilgisayar bilimi kavramını sağlam kurmasını korur.

## 7. Alternatifler
- **Alternatif A (Saf Doğal Dil / Morfolojik Programlama):** Tüm değişkenlerin çekim eki alabilmesi (`meyvelere "Elma" ekle`). Deney 3'te görüldüğü gibi büyük projelerde araç desteği, belirsizlik ve hata ayıklama maliyeti kazancını aşıyor.
- **Alternatif B (Birebir Python Klonu):** Tüm Türkçe akış yapılarını kaldırıp yalnızca anahtar kelimeleri çevirmek. Bu durumda Petek'in özgün eğitim ve ifade gücü kaybolur.
- **Seçilen Yön (Ölçülü Türkçe-Öncelikli Mühendislik):** Değişken adlarını ve matematiksel ifadeleri (`f(x)`, `+ - * /`) sabit ve deterministik tut; buna karşın akış yönünde (UFCS, `->`), şart/döngü son-takılarında (`ise`, `iken`, `değil`) ve standart kütüphane tasarımında (1-tabanlı sayma, `ek()`, çatı ayrımı) Türkçenin yapısal gücünden sonuna kadar yararlan.

## 8. Açık Sorular
1. ~~`[?]` Mevcut `x çift_mi` son-takılı yüklem kuralı: UFCS (`x.çift_mi()`) eklendikten sonra kaldırılsın mı?~~ **Karara Bağlandı ve Uygulandı (Görev 12.1, 2026-11-20):** UFCS (`nesne.işlev(arg)` ↔ `işlev(nesne, arg)`) ve genel son-takılı `değil` (`ifade değil`) eklendi; eski parantezsiz `x çift_mi` sözdizimi kuralı kaldırıldı (yerleşik yüklemler `çift_mi(x)` / `x.çift_mi()` olarak korundu).
2. ~~`koşul ise:` yapısında `yoksa` (şu an boş-birleştirme `a yoksa b` ile de kullanılıyor) ile `değilse` arasındaki rol dağılımı nasıl netleştirilmeli?~~ **Çözüldü (Görev 12.2, 2026-11-20):** `ise` içindeki doğru dalda en dış düzey `yoksa` şart ayırıcısına aittir (`a > b ise x yoksa y`); parantez içi `(x yoksa 0)` ve `ise`'siz `ad yoksa "Misafir"` boş-birleştirme olarak korunur.
3. Eş anlamlı anahtar kelimelerin (`görev`/`eylem`/`işlem`, `ver`/`üret`) kanonik bir biçime (`işlev`, `döndür`) çekilmesi ve `petek biçimle` aracının eklenmesi 0.6'da mı 1.0'da mı yapılmalı?
