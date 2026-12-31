# Yerleşik İşlevler

Petek'te hazır gelen işlevlerin konulara göre hızlı başvurusu. Hiçbiri için `kullan` gerekmez. Anlamın kesin kuralları [Dil Tanımı §5](DIL_TANIMI.md#5-yerleşik-i̇şlevler-standart-kütüphane)'tedir, dilin genel anlatımı [Dil Rehberi](DIL_REHBERI.md)'ndedir.

- **Türkçe harfsiz yazım:** Her işlevin Türkçe harfsiz yazımı da çalışır: `sırala` / `sirala`, `büyük_harf` / `buyuk_harf`.
- **Nokta ile çağrı:** `x.işlev(a)` yazımı `işlev(x, a)` ile aynıdır: `l.sırala()`, `17.asal_mı()`.
- **Adlı argüman:** Çoğu işlev parametre adıyla çağrılabilir: `sırala(l, ters: doğru)`, `biçimle(x, basamak: 2)`.
- **Saf ve yerinde:** Yalın fiil yeni bir değer döndürür (`sırala`, `ters`, `süz`, `tekil`); dönüşlü biçim listeyi yerinde değiştirir (`sıralan`, `terslen`, `süzül`, `tekilleş`).

Aşağıdaki imzalarda `=` sonrası parametrenin varsayılan değeridir. Her bölümün sonundaki örnek sınanır; çıktısı gerçek çıktıdır.

## İçindekiler

- [Girdi ve çıktı](#girdi-ve-çıktı)
- [Dönüşüm ve tür bilgisi](#dönüşüm-ve-tür-bilgisi)
- [Matematik](#matematik)
- [Kesirler](#kesirler)
- [Listeler](#listeler)
- [Sözlükler](#sözlükler)
- [Kümeler](#kümeler)
- [Metinler](#metinler)
- [Dosya ve veri](#dosya-ve-veri)
- [Hatalar ve sınama](#hatalar-ve-sınama)
- [Zaman ve sistem](#zaman-ve-sistem)
- [HTTP sunucusu](#http-sunucusu)
- [Arı Çizim](#arı-çizim)
- [İşçi arılar ve kuyruk](#i̇şçi-arılar-ve-kuyruk)
- [Bit işlemleri ve sistem kipi yardımcıları](#bit-işlemleri-ve-sistem-kipi-yardımcıları)

## Girdi ve çıktı

| İşlev | Ne yapar |
|---|---|
| `yaz(değer, ...)` | Değerleri aralarına boşluk koyarak ekrana yazar ve satır atlar. Eş anlamlısı: `yazdır`. |
| `oku(ileti="")` | İletiyi gösterir, klavyeden bir satır okur ve metin olarak döndürür. Eş anlamlısı: `girdi`. |
| `sayı_oku(ileti="")` | Geçerli bir sayı girilene kadar sorar; `3,5` gibi virgüllü yazımı kabul eder. |

Web oyun alanında ve defterde klavyeden okunamaz; `oku` ve `sayı_oku` orada açık bir hata verir.

## Dönüşüm ve tür bilgisi

| İşlev | Ne yapar |
|---|---|
| `sayı(değer)` | Metni (`"42"`, `"3,5"`, `"kırk iki"`) ya da mantık değerini sayıya çevirir. |
| `metin(değer)` | Değeri ekranda göründüğü biçimiyle metne çevirir. |
| `mantık(değer)` | Değerin doğruluk karşılığını verir (`0`, `""`, `[]`, `boş` ... yanlış). |
| `tür(değer)` | Tür adı: `"sayı"`, `"metin"`, `"mantık"`, `"boş"`, `"dizi"`, `"sözlük"`, `"küme"`, `"kesir"`, `"işlev"`, `"hücre<Ad>"`. |
| `kopya(değer)` | İç içe listeler, sözlükler ve nesneler dahil bağımsız (derin) bir kopya. Birbirini gösteren nesneler kopyada da birbirini gösterir. |
| `sayı_okunuşu(sayı)` | Sayının Türkçe okunuşunu metin olarak verir (ekrana yazmaz): `1453` → `"bin dört yüz elli üç"`. Eş anlamlısı: `sayı_yaz`. |
| `yazıdan_sayı(metin)` | Türkçe okunuştan sayıya: `"eksi bin iki yüz beş"` → `-1205`. |
| `sayı_mı`, `tam_mı`, `metin_mi`, `mantık_mı`, `dizi_mi`, `sözlük_mü`, `küme_mi`, `kesir_mi`, `boş_mu` | Değer o türden mi? (`doğru` / `yanlış`) |

```petek
yaz(sayı("3,5") * 2, metin(42) + "!", mantık([]), tür({"a": 1}))
yaz(sayı_okunuşu(1453), yazıdan_sayı("yüz on"))
yaz(tam_mı(3), tam_mı(3.5), metin_mi("bal"), boş_mu(boş))
a = [1, [2, 3]]
b = kopya(a)
b[1][0] = 99
yaz(a, b)
```

```çıktı
7 42! yanlış sözlük
bin dört yüz elli üç 110
doğru yanlış doğru doğru
[1, [2, 3]] [1, [99, 3]]
```

## Matematik

| İşlev | Ne yapar |
|---|---|
| `mutlak(sayı)` | Mutlak değer. |
| `yuvarla(sayı, basamak=0)` | Okul yuvarlaması: yarımlar sıfırdan uzağa (`2.5` → `3`, `-2.5` → `-3`). |
| `taban(sayı)`, `tavan(sayı)` | Aşağı ve yukarı en yakın tam sayı. |
| `karekök(sayı)` | Karekök. |
| `sinüs(açı)`, `kosinüs(açı)`, `tanjant(açı)` | Trigonometri; açı **derece** cinsinden. |
| `arksinüs(sayı)`, `arkkosinüs(sayı)` | Sinüsü ya da kosinüsü verilen açı, **derece** cinsinden; sayı -1 ile 1 arasında olmalı. |
| `arktanjant(dikey, yatay=1)` | Tanjantı verilen açı (`arktanjant(1)` → `45`); iki sayıyla o yönün açısı, -180 ile 180 derece arasında (`arktanjant(1, -1)` → `135`). |
| `logaritma(sayı, taban=10)`, `ln(sayı)` | Verilen tabanda (yazılmazsa 10) ve doğal (*e* tabanında) logaritma; sayı sıfırdan büyük olmalı. |
| `üstel(üs)` | *e* sayısının kuvveti, eˣ; `ln`'nin tersi. |
| `rastgele(alt, üst)` | İki uç dahil rastgele bir tam sayı. |
| `yakın_mı(a, b, tolerans=0.000000001)` | İki sayı arasındaki fark toleranstan küçük mü? |
| `çift_mi`, `tek_mi`, `asal_mı`, `pozitif_mi`, `negatif_mi` | Sayı yüklemleri. |
| `PI` | Pi sayısı. |

`toplam`, `çarpım`, `ortalama`, `en_büyük`, `en_küçük` için bkz. [Listeler](#listeler).

```petek
yaz(mutlak(-7), yuvarla(2.5), yuvarla(3.14159, 2), taban(-2.5), tavan(2.1))
yaz(karekök(81), sinüs(30), tanjant(45), yuvarla(PI, 4))
yaz(arksinüs(0.5), arkkosinüs(0.5), arktanjant(1), arktanjant(1, -1))
yaz(logaritma(1000), logaritma(32, 2), üstel(0), yuvarla(ln(10), 4))
yaz(çift_mi(10), asal_mı(97), 15.tek_mi(), yakın_mı(0.1 + 0.2, 0.3))
zar = rastgele(1, 6)
yaz(1 <= zar <= 6)
```

```çıktı
7 3 3.14 -3 3
9 0.5 1 3.1416
30 60 45 135
3 5 1 2.3026
doğru doğru doğru doğru
doğru
```

## Kesirler

| İşlev | Ne yapar |
|---|---|
| `kesir(pay, payda)` | Sadeleşmiş kesin kesir kurar. `kesir(0.25)` ve `kesir("3/4")` da olur. |
| `pay(k)`, `payda(k)` | Kesrin payı ve paydası. |
| `sayı(k)` | Kesrin ondalık değeri. |

Kesirle kesir ya da tam sayı işlemleri kesin kalır; gerçek (ondalıklı) sayıyla karışınca sonuç ondalık olur.

```petek
k = kesir(1, 3) + kesir(1, 6)
yaz(k, pay(k), payda(k), sayı(k))
yaz(kesir(3, 4) * 2, kesir("6/8"), kesir(0.25), kesir(1, 2) + 0.25)
yaz(sayı_okunuşu(kesir(3, 4)), ek(kesir(3, 4), "i"))
```

```çıktı
1/2 1 2 0.5
3/2 3/4 1/4 0.75
dörtte üç 3/4'ü
```

## Listeler

| İşlev | Ne yapar |
|---|---|
| `uzunluk(koleksiyon)` | Eleman (metinde karakter) sayısı. |
| `ekle(dizi, eleman)` | Sona ekler (yerinde); listeyi döndürür. |
| `ekli(dizi, eleman)` | Listeye dokunmadan eklenmiş bir kopya döndürür. |
| `çıkar(koleksiyon, sıra=-1)` | Verilen konumdaki elemanı (varsayılan: son) çıkarıp döndürür; sözlükte anahtarı siler. Eş anlamlısı: `sil`. |
| `dizi(eleman, ...)` | Argümanlardan liste kurar. Tek argüman liste ya da kümeyse öğelerinden yeni bir liste verir: `dizi(küme([3, 1, 3]))` → `[3, 1]`. Eş anlamlısı: `liste`. |
| `aralık(başlangıç, bitiş, adım=1)` | İki uç dahil sayı listesi; `adım` eksi olabilir. |
| `sırala(dizi, anahtar=boş, ters=yanlış)` | Türk alfabesine ve sayı sırasına göre sıralı kopya. Birden çok ölçüt için anahtar liste döndürür: önce ilk öğelere, eşitse sonrakilere bakılır. Yerinde: `sıralan`. |
| `ters(koleksiyon)` | Ters çevrilmiş kopya (metinde de çalışır). Yerinde: `terslen`. |
| `eşle(koleksiyon, işlev)` | Her elemana işlevi uygular, yeni liste döndürür. |
| `süz(koleksiyon, işlev)` | İşlevin doğru dediği elemanlar. Yerinde: `süzül`. |
| `tekil(dizi)` | Tekrarları atar, sırayı korur. Yerinde: `tekilleş`. |
| `temizlen(koleksiyon)` | Listeyi ya da sözlüğü yerinde boşaltır. |
| `toplam(dizi, başlangıç=0)`, `çarpım(dizi, başlangıç=1)`, `ortalama(dizi)` | Toplam, çarpım, ortalama. |
| `en_büyük(...)`, `en_küçük(...)` | İki değer (`en_büyük(3, 5)`), bir liste ya da `anahtar:` ile liste alır. |
| `say(dizi)`, `say(dizi, ölçüt)` | Eleman sayısı; ölçüt bir değerse kaç kez geçtiği (`say(yanıtlar, boş)` boş bırakılanları sayar), işlevse kaç elemanın sağladığı. |
| `grupla(dizi, anahtar)` | Elemanları `anahtar(eleman)` değerine göre bir sözlükte toplar. |
| `hepsi_mi(dizi, ölçüt=boş)`, `herhangi_mi(dizi, ölçüt=boş)` | Hepsi mi / en az biri mi ölçütü sağlıyor? |
| `içerir_mi(koleksiyon, değer)` | Değer koleksiyonda var mı? (`değer l içinde` ile aynı) |
| `bul(dizi, değer, başlangıç=0)` | Değerin listedeki ilk sırası; aramaya `başlangıç` sırasından başlar, yoksa `boş` verir. |

```petek
l = [4, 8, 15, 16, 23, 42]
yaz(uzunluk(l), toplam(l), ortalama(l), en_büyük(l), en_küçük(3, 1))
yaz(eşle(l, x => x * 2), süz(l, x => x > 15))
yaz(sırala(["çilek", "armut", "elma"]), sırala(l, ters: doğru))
öğrenciler = [{"ad": "Çetin", "not": 90}, {"ad": "Can", "not": 90}, {"ad": "Bora", "not": 95}]
yaz(sırala(öğrenciler, ö => [-ö["not"], ö["ad"]]))  # notu yüksekten düşüğe, eşitlerde ada göre
yaz(en_büyük(["elma", "karpuz", "üzüm"], anahtar: m => uzunluk(m)))
yaz(say([1, 2, 2, 3], 2), say(l, x => x.çift_mi()), tekil([1, 2, 2, 1]))
yaz(grupla(["elma", "armut", "erik"], m => m[0]))
yaz(hepsi_mi(l, x => x > 0), herhangi_mi(l, x => x > 40), aralık(10, 1, -3))
```

```çıktı
6 108 18 42 1
[8, 16, 30, 32, 46, 84] [16, 23, 42]
["armut", "çilek", "elma"] [42, 23, 16, 15, 8, 4]
[{"ad": "Bora", "not": 95}, {"ad": "Can", "not": 90}, {"ad": "Çetin", "not": 90}]
karpuz
2 4 [1, 2]
{"e": ["elma", "erik"], "a": ["armut"]}
doğru doğru [10, 7, 4, 1]
```

## Sözlükler

| İşlev | Ne yapar |
|---|---|
| `sözlük()` | Boş sözlük kurar (`{}` ile aynı). |
| `al(sözlük, anahtar, varsayılan=boş)` | Anahtarın değerini döndürür; yoksa `varsayılan` (varsayılan `boş`) döner. |
| `anahtarlar(sözlük)` | Anahtarların listesi (ekleme sırasıyla). |
| `değerler(sözlük)` | Değerlerin listesi. |
| `çıkar(sözlük, anahtar)` | Anahtarı siler ve değerini döndürür. |
| `uzunluk(sözlük)` | Anahtar sayısı. |

```petek
stok = {"çiçek": 24, "kestane": 12}
stok["polen"] = 5
yaz(al(stok, "çiçek", 0), al(stok, "çam", 0), stok.al("çam"))
yaz(anahtarlar(stok), değerler(stok), uzunluk(stok))
yaz(çıkar(stok, "polen"), stok, "çiçek" stok içinde)
```

```çıktı
24 0 boş
["çiçek", "kestane", "polen"] [24, 12, 5] 3
5 {"çiçek": 24, "kestane": 12} doğru
```

## Kümeler

| İşlev | Ne yapar |
|---|---|
| `küme(kaynak=boş)` | Boş küme ya da bir listeden küme kurar (`{}` boş sözlüktür). |
| `birleşim(a, b)`, `kesişim(a, b)`, `fark(a, b)` | Küme işlemleri. |
| `alt_küme_mi(a, b)` | `a`'nın her elemanı `b`'de mi? |

```petek
A = {1, 2, 3}
B = küme([3, 4, 4])
yaz(birleşim(A, B), kesişim(A, B), fark(A, B), alt_küme_mi({1, 2}, A))
```

```çıktı
{1, 2, 3, 4} {3} {1, 2} doğru
```

## Metinler

| İşlev | Ne yapar |
|---|---|
| `ek(değer, ek)` | Türkçe ses uyumuna göre ek ekler: `den`, `de`, `e`, `i`, `in`, `le`, `ler`, `inci`, `şer`, `li`, `siz`. Ünsüz yumuşaması, sık sözcüklerde ünlü düşmesi, özel ad ve kısaltmalarda kesme (`şehre`, `Ahmetler`, `TDK'ye`); kurallar ve sınırlar: [Dil Rehberi](DIL_REHBERI.md#6-metinler). Metin içinde kısayolu: `"{ad:e}"`. |
| `böl(metin, ayraç=boş)` | Metni parçalara böler; ayraç verilmezse boşluklardan. |
| `birleştir(dizi, ayraç="")` | Parçaları aralarına ayraç koyarak birleştirir. |
| `değiştir(metin, eski, yeni)` | Bütün `eski` parçaları `yeni` ile değiştirir. |
| `kırp(metin)` | Baştaki ve sondaki boşlukları atar. |
| `başlar_mı(metin, önek)`, `biter_mi(metin, sonek)`, `içerir_mi(metin, parça)` | Metin denetimleri. |
| `bul(metin, parça, başlangıç=0)` | Parçanın metindeki ilk yeri (karakter sırası); yoksa `boş`. Bulunduktan sonrası: `metin[yer + 1:]`. |
| `büyük_harf(metin)`, `küçük_harf(metin)` | Türkçe kurallarla harf dönüşümü (`i` ↔ `İ`, `ı` ↔ `I`). |
| `biçimle(değer, basamak=boş, genişlik=0, hizala=boş)` | Sabit ondalık basamak, en az genişlik ve `"sol"` / `"sağ"` / `"orta"` hizalama. |
| `karakterler(metin)`, `karakter_sayısı(metin)` | Karakter listesi ve sayısı. |
| `bayt_sayısı(metin)`, `baytlar(metin)`, `bayttan_metin(baytlar)` | UTF-8 bayt sayısı, 0..255 bayt listesi ve bayt listesinden UTF-8 metin. |

```petek
yaz(ek("Ankara", "e"), ek("kitap", "i"), ek(40, "den"), "{'İzmir':de}", "{2:inci}", ek("Ankara", "lı"), ek(3, "şer"))
yaz(böl("a,b,c", ","), birleştir(["a", "b"], " + "), değiştir("bal", "b", "d"))
yaz("[" + kırp("  arı ") + "]", büyük_harf("ılık"), küçük_harf("IŞIK"))
yaz("[" + biçimle(3.5, basamak: 2, genişlik: 7) + "]", "[" + biçimle("orta", genişlik: 8, hizala: "orta") + "]")
yaz(karakterler("bal"), karakter_sayısı("çiçek"), bayt_sayısı("çiçek"))
satır = "ad=Ayşe=Nur"
yer = bul(satır, "=")
yaz(satır[:yer], satır[yer + 1:], bul(satır, "=", yer + 1), bul(satır, "?"))
```

```çıktı
Ankara'ya kitabı 40'tan İzmir'de 2'nci Ankaralı 3'er
["a", "b", "c"] a + b dal
[arı] ILIK ışık
[   3.50] [  orta  ]
["b", "a", "l"] 5 7
ad Ayşe=Nur 7 boş
```

## Dosya ve veri

| İşlev | Ne yapar |
|---|---|
| `dosya_oku(yol)` | Metin dosyasını UTF-8 olarak okur. |
| `dosya_yaz(yol, içerik)` | Dosyayı baştan yazar (yoksa oluşturur). |
| `dosya_ekle(yol, içerik)` | Dosyanın sonuna ekler. |
| `dosya_var_mı(yol)` | Dosya ya da klasör var mı? |
| `dosya_sil(yol)` | Dosyayı siler; dosya yoksa `yanlış` verir. Sembolik bağda yalnız bağı siler, gösterdiği dosya durur. |
| `dosya_bayt_oku(yol, başlangıç=0, adet=boş)` | Dosyayı ikili kipte okur; 0..255 arası bayt listesi döndürür (`baytlar(metin)` ile aynı biçim). `başlangıç` ve `adet` verilirse yalnız o bölümü okur: büyük bir dosyanın ilk 8 baytı `dosya_bayt_oku(yol, 0, 8)`. |
| `dosya_bayt_yaz(yol, baytlar)` | 0..255 arası bayt listesini ikili dosya olarak yazar. |
| `dosya_bilgisi(yol)` | `{"boyut": tam, "değiştirilme": sayı, "klasör_mü": mantık}` sözlüğünü döndürür (`değiştirilme` Unix saniye). |
| `dosya_kopyala(kaynak, hedef)` | Kaynak dosyayı hedef yola ikili olarak kopyalar (hedef varsa üzerine yazar; hedef kaynağın kendisiyse hata verir). |
| `dosya_taşı(kaynak, hedef)` | Kaynak dosya ya da klasörü hedef yola taşır (varsa üzerine yazar). Dosya başka diske de taşınır; klasör yalnız aynı disk içinde. |
| `sembolik_bağ_oluştur(hedef, yol)` | `yol` adında, `hedef`i gösteren bir sembolik bağ oluşturur; `yol` zaten varsa hata verir. |
| `sembolik_bağ_oku(yol)` | Bağın gösterdiği hedefi verir; `yol` bir sembolik bağ değilse ya da yoksa `boş`. |
| `klasör_listele(yol=".")` | Klasördeki dosya ve alt klasör adlarını sıralı liste olarak döndürür. |
| `klasör_oluştur(yol)` | Klasörü ara klasörleriyle birlikte oluşturur; zaten varsa hata vermez. |
| `json_metin(değer, girinti=boş)` | Değeri JSON metnine çevirir (`doğru` → `true`, `boş` → `null`). |
| `json_çöz(metin)` | JSON metnini Petek değerine çevirir. |
| `csv_oku(yol, ayraç=boş)`, `csv_çöz(metin, ayraç=boş)` | CSV'yi, başlık satırını anahtar yapan sözlüklerin listesine çevirir; `,`, `;` ve sekme ayracını kendisi tanır, sayıya benzeyen alanlar sayı olur. |
| `grafik_çiz(veri, genişlik=40, başlık=boş)` | Sözlükten ya da sayı listesinden düz metin çubuk grafiği yazar. |

`dosya_oku` ve `dosya_yaz` için `petek_oku` ve `petek_yaz` adları da kullanılabilir. Web oyun alanında ve tarayıcıdaki defterde dosya/klasör işlevleri kapalıdır.

```petek
dosya_yaz("notlar.csv", "ad,not\nAyşe,92\nCan,78\n")
notlar = csv_oku("notlar.csv")
yaz(notlar[0]["ad"], notlar[0]["not"] + 1)
yaz(json_metin(notlar))
grafik_çiz({"Ayşe": 92, "Can": 78}, genişlik: 10)
dosya_sil("notlar.csv")
klasör_oluştur("veri/alt")
dosya_bayt_yaz("veri/alt/selam.bin", baytlar("arı"))
dosya_kopyala("veri/alt/selam.bin", "veri/alt/kopya.bin")
dosya_taşı("veri/alt/kopya.bin", "veri/alt/son.bin")
yaz(bayttan_metin(dosya_bayt_oku("veri/alt/son.bin")), klasör_listele("veri/alt"))
bilgi = dosya_bilgisi("veri/alt/son.bin")
yaz(bilgi["boyut"], bilgi["klasör_mü"])
dosya_sil("veri/alt/selam.bin")
dosya_sil("veri/alt/son.bin")
```

```çıktı
Ayşe 93
[{"ad": "Ayşe", "not": 92}, {"ad": "Can", "not": 78}]
Ayşe │██████████ 92
Can  │████████▌ 78
arı ["selam.bin", "son.bin"]
4 yanlış
```

## Hatalar ve sınama

| İşlev | Ne yapar |
|---|---|
| `hata_fırlat(ileti)` | Verilen iletiyle bir çalışma hatası oluşturur; `dene ... yakala` ile yakalanabilir. |
| `doğrula(koşul, ileti=boş)` | Koşul yanlışsa doğrulama hatası verir; `petek test` sınamalarında kullanılır. |

```petek
dene
    hata_fırlat("Kovan boş")
yakala hata
    yaz("Yakalandı:", hata)
doğrula(1 + 1 == 2, "matematik bozuk")
yaz("Doğrulama geçti.")
```

```çıktı
Yakalandı: Kovan boş
Doğrulama geçti.
```

## Zaman ve sistem

| İşlev | Ne yapar |
|---|---|
| `zaman()` | Şu anki yerel tarih ve saat, `YYYY-AA-GG SS:DD:SS` biçiminde metin. |
| `tarih()` | Bugünün yerel tarihi, `YYYY-AA-GG` biçiminde metin. |
| `zaman_damgası()` | Unix zaman damgası (saniye). |
| `bekle(saniye)` | Programı verilen süre kadar bekletir (`bekle(0.5)`). |
| `temizle()` | Terminal ekranını temizler. |
| `argümanlar()` | Betiğe (ya da derlenmiş programa) komut satırından verilen argümanların listesi. |
| `ortam_al(ad, varsayılan=boş)` | Ortam değişkeninin değerini döndürür; tanımlı değilse `varsayılan`. |
| `çıkış(kod=0)` | Programı belirtilen tam sayı çıkış koduyla hemen sonlandırır (`dene ... yakala` ile yakalanmaz). İşçi arının içinde de bütün programı sonlandırır. |
| `hata_yaz(değer, ...)` | Değerleri aralarına boşluk koyarak standart hataya (`stderr`) yazar ve satır atlar. |
| `komut_çalıştır(komut, zaman_aşımı=boş, girdi=boş)` | Dış programı **kabuk kullanmadan** argüman listesiyle (`["echo", "merhaba"]`) çalıştırır; `{"kod": tam, "çıktı": metin, "hata": metin}` döndürür. `girdi` programın okuyacağı metindir (verilmezse girdi boştur); `zaman_aşımı` saniye cinsindendir. |

`komut_çalıştır` kabuk (`sh`) başlatmaz: `$HOME`, `*`, `;`, `|` gibi kabuk karakterleri genişletilmez ve doğrudan programa argüman olarak gider. Web oyun alanında ve tarayıcıdaki defterde bu sistem işlevleri kapalıdır.

```petek
yaz(ortam_al("OLMAYAN_ORNEK_DEG", "varsayılan"), argümanlar())
sonuc = komut_çalıştır(["echo", "merhaba"])
yaz(sonuc["kod"], kırp(sonuc["çıktı"]))
sıralı = komut_çalıştır(["sort"], girdi: "kiraz\narmut\n")
yaz(böl(kırp(sıralı["çıktı"]), "\n"))
```

```çıktı
varsayılan []
0 merhaba
["armut", "kiraz"]
```

### Çalışan programla konuşma

`komut_çalıştır` programın bitmesini bekler. Uzun süre açık kalan ve soru yanıtladıkça sürdürülen bir program için:

| İşlev | Ne yapar |
|---|---|
| `süreç_başlat(komut)` | Programı başlatır ve beklemeden süreç numarasını döndürür. Hata çıktısı bu programınkiyle aynı yere yazılır. |
| `süreç_yaz(no, satır)` | Programın girdisine bir satır yazar (satır sonunu kendisi ekler). Program artık okumuyorsa hata verir. |
| `süreç_oku(no, zaman_aşımı=boş)` | Programın yazdığı sıradaki satır; çıktı bittiyse `boş`. Satır `zaman_aşımı` saniyede gelmezse hata verir. |
| `süreç_girdiyi_kapat(no)` | "Girdi bitti" der: `sort` gibi girdinin sonunu bekleyen programlar bundan sonra yanıt verir. |
| `süreç_bitir(no, süre=boş)` | Girdiyi kapatır, programın bitmesini bekler ve çıkış kodunu döndürür; `süre` saniyede bitmezse zorla durdurur. |

```petek
no = süreç_başlat(["cat"])
süreç_yaz(no, "merhaba")
yaz(süreç_oku(no))
süreç_yaz(no, "yine ben")
yaz(süreç_oku(no), süreç_bitir(no))
```

```çıktı
merhaba
yine ben 0
```

- Başka programların çoğu, çıktısı bir programa bağlıyken satırları biriktirip toplu gönderir; yanıt gelmiyorsa o programda her satırdan sonra çıktıyı boşalt (Python'da `print(..., flush=True)` ya da `python3 -u`).
- `süreç_bitir(no, 0)` programı beklemeden durdurur.

## HTTP sunucusu

Tarayıcıdan açılan bir sayfa ya da küçük bir hizmet. Sunucuya yalnız bu bilgisayardan erişilir (`127.0.0.1`).

| İşlev | Ne yapar |
|---|---|
| `http_dinle(kapı=0)` | Sunucuyu başlatır ve dinlenen kapıyı döndürür; `0` boş bir kapı buldurur. Kapı bu programda zaten açıksa bir şey değişmez. |
| `http_bekle(kapı, süre=boş)` | Sıradaki isteği bekler: `{"no": tam, "yöntem": metin, "yol": metin, "sorgu": metin}`. `süre` saniye içinde istek gelmezse `boş`. |
| `http_başlık(no, ad)` | İsteğin başlığı (büyük/küçük harf ayrımı yok); istekte yoksa `boş`. |
| `http_gövde(no)` | İsteğin gövdesi, 0–255 arası bayt listesi (metin için `bayttan_metin(http_gövde(no))`). |
| `http_yanıt_başlığı(no, ad, değer)` | Yanıta başlık ekler; yanıttan önce çağrılır. |
| `http_yanıtla(no, kod, içerik="", tür="txt")` | İsteği yanıtlar. İçerik metin ya da bayt listesidir; `tür` `"html"`, `"json"`, `"png"` gibi bir uzantı ya da `"image/png"` gibi tam tür olabilir. |
| `http_dosya_gönder(no, yol, tür=boş)` | İsteği dosyayla yanıtlar; tür uzantıdan bulunur. Öyle bir dosya yoksa `yanlış` döndürür ve istek hâlâ yanıt bekler. |
| `http_kapat(kapı)` | Sunucuyu kapatır; başlamış yanıtların gitmesini en çok 5 saniye bekler. Kapı dinlenmiyorsa `yanlış`. |

`site` klasöründeki dosyaları sunan ve bir adreste JSON veren program:

```text
kapı = http_dinle(8000)
yaz("http://localhost:{kapı} (kapatmak için Ctrl+C)")
sayaç = 0
doğru iken
    istek = http_bekle(kapı)
    no, yol = istek["no"], istek["yol"]
    eğer yol == "/" ise
        yol = "/index.html"
    eğer yol == "/sayaç" ise
        sayaç += 1
        http_yanıtla(no, 200, json_metin({"sayaç": sayaç}), "json")
    yoksa eğer http_dosya_gönder(no, "site" + yol) == yanlış ise
        http_yanıtla(no, 404, "Böyle bir sayfa yok: {yol}")
```

- Bağlantılar ve dosya gönderimi `http_bekle` içinde ilerler: yavaş ya da duraklatılmış bir indirme öteki istekleri bekletmez. Uzun bir hesap yapan program o sırada yanıt veremez.
- `yol` çözülmüş gelir (`%20` yerine boşluk) ve hep `/` ile başlar; `..` parçası taşıyan istek programa ulaşmadan `400` alır, bu yüzden `"site" + yol` klasörün dışına çıkmaz (klasördeki sembolik bağlar izlenir).
- `http_dosya_gönder` ses ve videoda ileri sarma (`Range`) ile önbellek denetimini (`ETag`) kendisi yapar.
- `localhost` ya da `127.0.0.1` dışında bir adla gelen istek `403` alır. Veri değiştiren bir adreste `http_başlık(no, "Origin")` değerine de bak: başka bir sitenin sayfası da bu bilgisayardaki sunucuya istek gönderebilir.
- İstek gövdesi en çok 16 MB olabilir. Web oyun alanında ve tarayıcıdaki defterde bu işlevler kapalıdır.

```petek
kapı = http_dinle()
yaz(kapı > 0, http_bekle(kapı, 0.1), http_kapat(kapı))
```

```çıktı
doğru boş doğru
```

## Arı Çizim

Arının ardında iz bırakarak yürüdüğü eğitici çizim motoru. Ayrıntı ve örnek: [Dil Rehberi → Arı Çizim](DIL_REHBERI.md#20-arı-çizim).

| İşlev | Ne yapar |
|---|---|
| `ileri(adım=50)`, `geri(adım=50)` | Arıyı baktığı yönde ileri ya da geri yürütür. |
| `sağa_dön(derece=60)`, `sola_dön(derece=60)` | Arıyı döndürür. |
| `petek_çiz(kenar=40)` | Bulunulan yerde bir altıgen çizer. |
| `renk(ad)` | Kalem rengi: Türkçe ad (`"altın"`, `"mavi"`), SVG renk adı (`"tomato"`), `"#FFD700"` ya da `"rgb(255, 215, 0)"`. Başka bir söz hata verir. |
| `kalem_kaldır()`, `kalem_indir()` | İz bırakmadan yürüme ve yeniden çizme. |
| `git(x, y)` | Arıyı verilen konuma taşır. |
| `konum()`, `açı()` | Konum (`[x, y]`) ve bakış açısı (derece). |
| `ekrana_çiz(genişlik=45, yükseklik=18)` | Çizimi terminalde karakterlerle önizler. |
| `çizim_kaydet(dosya="petek.svg")`, `çizim_svg()` | Çizimi SVG dosyasına kaydeder ya da SVG metni olarak döndürür. |
| `çizim_temizle()` | Tuvali temizler, arıyı başlangıca alır. |

```petek
çizim_temizle()
ileri(30)
sağa_dön(90)
ileri(30)
yaz(konum(), açı())
ekrana_çiz(20, 6)
```

```çıktı
[30, 30] 0
┌────────────────────┐
│✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦✦🐝│
│✦                   │
│✦                   │
│✦                   │
│✦                   │
│✦                   │
└────────────────────┘
```

## İşçi arılar ve kuyruk

| İşlev | Ne yapar |
|---|---|
| `arı_başlat(işlev, argüman, ...)` | İşlevi arka planda çalıştırır; `arı başlat işlev(...)` yazımıyla aynı. Dönen arının metotları: `bekle(zaman_aşımı=boş)` (bitmesini bekler, sonucunu verir; arıda çıkan hatayı bildirir; verilen saniye dolarsa `boş`), `bitti_mi()`, `sonuç()` (beklemez; bitmediyse `boş`). |
| `petek_kuyruğu(kapasite=0)` | Arılar arasında güvenli veri aktarımı için kuyruk; kapasite 0 ise sınırsızdır. Metotları: `koy(değer)` (kuyruk doluysa yer açılmasını bekler), `al(bekle=doğru, zaman_aşımı=boş)` (kuyruk boşsa değer bekler; `al(yanlış)` beklemez, değer yoksa `boş`), `boyut()`, `boş_mu()`. |

Örnek: [Dil Rehberi → İşçi arılar](DIL_REHBERI.md#21-i̇şçi-arılar).

## Bit işlemleri ve sistem kipi yardımcıları

Bunlar daha çok [sistem kipi](DIL_REHBERI.md#26-sistem-kipi) içindir ama eğitim kipinde de çalışır. Sistem kipinin kendi yerleşik tablosu: [Dil Tanımı §10.9](DIL_TANIMI.md#109-sistem-kipi-yerleşik-tablosu).

| İşlev | Ne yapar |
|---|---|
| `bit_ve(a, b)`, `bit_veya(a, b)`, `bit_özel_veya(a, b)`, `bit_değil(a)` | Bit düzeyinde ve, veya, özel veya, değil. |
| `sola_kaydır(a, n)`, `sağa_kaydır(a, n)` | Bitleri kaydırır. |
| `kes_böl(a, b)`, `kes_kalan(a, b)` | Sıfıra doğru kesen bölme ve kalanı (C'deki gibi; `//` ve `%` ise aşağı yuvarlar). |
| `hatalı_mı(sonuç)`, `hata_al(sonuç)`, `değer_al(değer)` | Sistem kipindeki `Sonuç` ve `belki` türlerinin yardımcıları. |

```petek
yaz(bit_ve(12, 10), bit_veya(12, 10), bit_özel_veya(12, 10), sola_kaydır(1, 4))
yaz(kes_böl(-7, 2), kes_kalan(-7, 2), -7 // 2, -7 % 2)
```

```çıktı
8 14 6 16
-3 -1 -4 1
```
