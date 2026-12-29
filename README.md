<div align="center">

<img src="editor/vscode-petek/images/petek-ikon.svg" width="104" alt="Petek simgesi: bal peteği gözleri">

# Petek

**Türkçe düşün, Türkçe yaz.**<br>
Programlamayı ana dilinde öğrenmek için tasarlanmış, Python'a benzeyen Türkçe programlama dili.

[![Sürüm 0.8.0](https://img.shields.io/badge/s%C3%BCr%C3%BCm-0.8.0-F59E0B)](CHANGELOG.md)
[![Petek CI](https://github.com/muratboy/petek/actions/workflows/ci.yml/badge.svg)](https://github.com/muratboy/petek/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](docs/KURULUM.md)
[![Bağımlılık yok](https://img.shields.io/badge/ba%C4%9F%C4%B1ml%C4%B1l%C4%B1k-yok-2EA44F)](docs/KURULUM.md#gereksinimler)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-blue)](LICENSE)

[Tarayıcıda dene](https://muratboy.github.io/petek/) · [Kurulum](docs/KURULUM.md) · [Öğretici](docs/OGRETICI.md) · [Dil Rehberi](docs/DIL_REHBERI.md) · [Yerleşik İşlevler](docs/YERLESIKLER.md) · [Bütün belgeler](docs/README.md)

</div>

<p align="center">
  <img src="docs/gorseller/vitrin.svg" alt="Bir Petek programı ve çıktısı: Türkçe anahtar kelimeler, metnin içinde değişkenler ve Türkçe ek, boru hattı, aralık döngüsü; 0.1 + 0.2 == 0.3 karşılaştırması doğru çıkıyor.">
</p>

Petek, programlamaya yeni başlayanların kendi dillerinde kod yazabilmesi için tasarlandı. Anahtar kelimeler, hata iletileri, öğretici ve belgeler Türkçedir. Sözdizimi Python'a benzer ve bloklar girintiyle belirlenir. Petek programları `.bal` uzantılı dosyalarda durur.

## Neden Petek?

<table>
<tr>
<td width="33%" valign="top">

**Türkçe ve doğal**

`eğer`, `her ... için`, `değerine göre`, `dene ... yakala`. Adlarda Türkçe harfler serbesttir; `"{şehir:den}"` eki ünlü uyumuna göre `İzmir'den`, `Ankara'dan` olur.

</td>
<td width="33%" valign="top">

**Öğreten hatalar**

Her hata iletisi hatanın yerini gösterir, nedenini anlatır ve bir düzeltme önerir. Yanlış yazılmış bir adın yerine en yakın tanımlı adı önerir.

</td>
<td width="33%" valign="top">

**Doğru hesap**

Ondalıklı sayılar ondalık aritmetikle hesaplanır: `0.1 + 0.2 == 0.3` doğrudur. Kesirler kesir kalır: `kesir(1, 3) + kesir(1, 6)` sonucu `1/2`.

</td>
</tr>
<tr>
<td valign="top">

**Öğrenme araçları**

12 derslik etkileşimli öğretici, tarayıcıda oyun alanı, adım adım izleme (`--izle`), kaplumbağa tarzı Arı Çizim ve anlatımlı Petek defterleri.

</td>
<td valign="top">

**Gerektiğinde hızlı**

`petek derle` programı tür yazmaya gerek kalmadan yerel makine koduna derler. Derlenen program yorumlayıcıyla aynı sonucu verir; derleyemediği yapıyı açıkça söyler.

</td>
<td valign="top">

**Hazır araç kutusu**

Sınama aracı, statik denetleyici, dil sunucusu ve bağımlılıksız bir VS Code eklentisi. Petek'in kendisi yalnız Python 3.10 ister, ek paket gerektirmez.

</td>
</tr>
</table>

## Başlarken

Kurmadan denemek için tarayıcıda [oyun alanını](https://muratboy.github.io/petek/) ya da [12 derslik öğreticiyi](https://muratboy.github.io/petek/docs/ogretici.html) aç; kod sayfanın içindeki Petek motoruyla çalışır.

Bilgisayarında çalıştırmak için Python 3.10 ya da üstü yeterli. Depoyu indir ve ilk örneği çalıştır:

```bash
git clone https://github.com/muratboy/petek.git
cd petek
python3 ana.py ornekler/01_merhaba.bal
```

Her klasörden `petek` diye çalıştırmak için `pipx install .` yeterli. Öteki kurulum yolları, derleyici bileşenleri ve editör desteği [Kurulum](docs/KURULUM.md) belgesinde.

**İlk programın.** Aşağıdakini `merhaba.bal` adıyla kaydedip `python3 ana.py merhaba.bal` ile (kurduysan `petek merhaba.bal`) çalıştır:

```petek
hello = "Esenlikler"
world = "Yeryüzü"
yaz("{hello}, {world}!")
```

```çıktı
Esenlikler, Yeryüzü!
```

Kodu satır satır denemek için etkileşimli kabuğu aç: `python3 ana.py`. Sonra [12 derslik öğretici](docs/OGRETICI.md) seni adım adım götürür: `python3 ana.py ogretici`.

## Hatalar öğretir

Petek bir hata bulduğunda ne olduğunu, nerede olduğunu ve nasıl düzeltileceğini Türkçe söyler:

<p align="center">
  <img src="docs/gorseller/hata-iletisi.svg" alt="Petek hata iletisi: Çalışma Zamanı Hatası, yaş.bal, satır 2, sütun 15. Metin ile sayı doğrudan toplanamaz. Hatalı satır gösterilir ve artı işaretinin altına bir ok konur. Petek İpucu: birleştirmek için metin(...) kullan ya da değeri metnin içine yaz; toplamak için metni sayı(...) ile çevir.">
</p>

Öneriler yazdığın koddan üretilir. Başka dillerden gelen alışkanlıklarda doğru yazımı gösterir (`2 ^ 3` yerine `2 ** 3`, `l[1 .. 3]` yerine `l[1:4]`), yanlış yazılmış adlarda en yakın adı bulur (`uzunlk` yerine `uzunluk`).

## Dile hızlı bakış

```petek
kalıp Kovan:
    ad = "Bilinmeyen"
    bal = 0

    işlev hasat(miktar)
        eğer miktar > bu.bal ise
            hata_fırlat("{bu.ad} kovanında yalnız {bu.bal} kg bal var")
        bu.bal -= miktar

kovanlar = [Kovan("Kaçkar", 150), Kovan("Uludağ", 40)]

her kovan içinde kovanlar
    durum = kovan.bal değerine göre:
        100 .. 1000 ise "bereketli"
        değilse "idareli"
    yaz("{kovan.ad}: {kovan.bal} kg, {durum}")

dene
    kovanlar[1].hasat(60)
yakala hata
    yaz("Hasat olmadı:", hata)

stok = {"çiçek": 12, "kestane": 5, "çam": 8}
stok içinden her çeşit, kg için
    yaz(biçimle(çeşit, genişlik: 8) + "▮" * kg)
```

```çıktı
Kaçkar: 150 kg, bereketli
Uludağ: 40 kg, idareli
Hasat olmadı: Uludağ kovanında yalnız 40 kg bal var
çiçek   ▮▮▮▮▮▮▮▮▮▮▮▮
kestane ▮▮▮▮▮
çam     ▮▮▮▮▮▮▮▮
```

Türkçenin ekleri dilin parçasıdır: ek, sayının ve adın okunuşuna uyar. `olmazsa` hatayı tek satırda karşılar; `sayı` yazıyla yazılmış sayıları da tanır:

```petek
şehir = "Rize"
yaz("{3:inci} kovan {şehir:den} geldi; her kovana {6:şer} çerçeve kondu.")
yaz(sayı("on iki") olmazsa 0, sayı("bal") olmazsa 0)
```

```çıktı
3'üncü kovan Rize'den geldi; her kovana 6'şar çerçeve kondu.
12 0
```

Bütün yapılar örnekleriyle [Dil Rehberi](docs/DIL_REHBERI.md)'nde. Python biliyorsan önce [Python bilenler için](docs/DIL_REHBERI.md#25-python-bilenler-için) tablosuna bak.

## Araç kutusu

| Komut | Ne yapar |
|---|---|
| `petek` | Etkileşimli kabuğu açar: kodu satır satır dene. |
| `petek program.bal` | Programı çalıştırır. |
| `petek --izle program.bal` | Programı adım adım, her satırdan sonra değişkenleri göstererek çalıştırır. |
| `petek ogretici` | 12 derslik etkileşimli öğreticiyi tarayıcıda açar. |
| `petek web` | Tarayıcıda çalışan oyun alanını açar. |
| `petek test` | Sınamaları çalıştırır. |
| `petek denetle` | Programı çalıştırmadan hataları arar. |
| `petek derle program.bal` | Programı yerel makine koduna derler. |
| `petek defter ders.defter` | Anlatımı, kodu ve çıktıyı bir arada tutan defteri çalıştırır. |
| `petek lsp` | Editörler için dil sunucusunu başlatır. |

Bütün komutlar ve seçenekler: [Komut Satırı](docs/KOMUTLAR.md). VS Code ve VSCodium eklentisi renklendirme, iki renk teması, tanılama, tamamlama, Test Gezgini ve defter görünümü sunar ([kurulum](docs/KURULUM.md#editör-desteği)).

## Belgeler

| Belge | Ne için |
|---|---|
| [Kurulum](docs/KURULUM.md) | Petek'i kurmak, derleyiciyi ve editörü hazırlamak |
| [Öğretici](docs/OGRETICI.md) | Programlamaya 12 derste sıfırdan başlamak |
| [Dil Rehberi](docs/DIL_REHBERI.md) | Dilin bütün yapılarını örnekleriyle görmek |
| [Yerleşik İşlevler](docs/YERLESIKLER.md) | Hazır işlevlere hızlıca bakmak |
| [Komut Satırı](docs/KOMUTLAR.md) | `petek` komutlarının ve seçeneklerinin ayrıntısı |
| [Derleme](docs/DERLEME.md) | Programları yerel koda derleyip hızlandırmak |
| [Petek Defteri](docs/DEFTER.md) | Anlatımlı, çalıştırılabilir ders defterleri hazırlamak |
| [Dil Tanımı](docs/DIL_TANIMI.md) | Dilin biçimsel tanımı: dilbilgisi ve anlam kuralları |
| [Mimari](docs/MIMARI.md) | Petek'in kaynak kodunu tanımak |
| [Değişiklik Günlüğü](CHANGELOG.md) | Sürümler arasında nelerin değiştiğini görmek |

Bütün belgeler ve kime hangi sırayla önerildiği: [Belgeler dizini](docs/README.md).

## Örnek programlar

[`ornekler/`](ornekler/) klasöründeki programlar temelden ileriye sıralıdır. Her birini `python3 ana.py ornekler/01_merhaba.bal` gibi çalıştırabilirsin.

<details>
<summary>Örneklerin listesi</summary>

| Dosya | Konu |
|---|---|
| [01_merhaba.bal](ornekler/01_merhaba.bal) | İlk program ve değişkenler |
| [02_hesaplamalar.bal](ornekler/02_hesaplamalar.bal) | Hesaplamalar ve sabitler |
| [03_kosullar.bal](ornekler/03_kosullar.bal) | Koşullar: `... ise`, `değilse ... ise`, `değilse` (`eğer` isteğe bağlı), `ve` / `veya` |
| [04_donguler.bal](ornekler/04_donguler.bal) | Döngüler: aralık, `iken`, `kır`, `devam` |
| [05_listeler.bal](ornekler/05_listeler.bal) | Listeler ve liste işlemleri |
| [06_islevler.bal](ornekler/06_islevler.bal) | İşlevler ve özyineleme |
| [07_sayi_tahmin.bal](ornekler/07_sayi_tahmin.bal) | Sayı tahmin oyunu: klavyeden girdi |
| [08_petek_sozluk_ve_girinti.bal](ornekler/08_petek_sozluk_ve_girinti.bal) | Girintili bloklar ve sözlükler |
| [09_yeni_sozdizimi.bal](ornekler/09_yeni_sozdizimi.bal) | Türkçe sözdiziminin vitrini |
| [10_ari_cizim_petek.bal](ornekler/10_ari_cizim_petek.bal) | Arı Çizim ile altıgen petek deseni |
| [11_kalip_ve_arilar.bal](ornekler/11_kalip_ve_arilar.bal) | Kalıplar ve işçi arılar (eşzamanlılık) |
| [12_standart_kutuphane.bal](ornekler/12_standart_kutuphane.bal) | Dosya, JSON, metin ve matematik işlevleri |
| [13_tekrarla.bal](ornekler/13_tekrarla.bal) | Döngü ailesi: `kez`, `olana kadar`, `sürekli`, `iken` |
| [14_sistem_kipi.bal](ornekler/14_sistem_kipi.bal) | Sistem kipi (ileri düzey) |
| [15_turkce_yapilar.bal](ornekler/15_turkce_yapilar.bal) | Türkçeye özgü yapılar: ekler, `olmazsa`, çağrı sonu ekleri, `_daş`, sözlük kurucu |
| [defter_tanitim.defter](ornekler/defter_tanitim.defter) | Örnek bir Petek defteri |

</details>

## Proje durumu

- **Sürüm 0.8.0.** Dil 1.0 sürümüne kadar değişebilir; sürümler arasındaki değişiklikler [Değişiklik Günlüğü](CHANGELOG.md)'nde. Öneriler [Petek Geliştirme Önerileri](docs/pgo/) ile tartışılır ve [Dil Tanımı](docs/DIL_TANIMI.md)'na işlenir.
- **Tek anlam.** Yorumlayıcı, `--hızlı` çeviricisi, `petek derle` ve tarayıcı motoru aynı programa aynı sonucu verir; bir yol bir yapıyı çalıştıramıyorsa bunu açıkça söyler.
- **Sistem kipi** (`# kip: sistem`): kesin türlerle C'ye ve x86-64 Assembly'ye derlenen, isteğe bağlı ileri düzey katman. Dondurulmuştur; yeni özellik eklenmiyor.
- **Testler.** Binden fazla birim ve tümleşik test, Python 3.10–3.13 üzerinde sürekli tümleştirmeyle koşar. Belgelerdeki örnekler de sınanır: bu sayfadaki çıktılar gerçek çıktılardır.

## Katkı

Hata bildirimleri, belge düzeltmeleri, örnek programlar ve dersler memnuniyetle karşılanır. Başlamadan önce [Katkı Rehberi](CONTRIBUTING.md)'ni oku; kodun düzeni [Mimari](docs/MIMARI.md) belgesinde.

## Lisans

Petek [MIT Lisansı](LICENSE) ile dağıtılır. Telif © 2026 Murat Boy.

Kodu, belgeleri ve örnekleri dilediğin gibi kullanabilir, değiştirebilir ve dağıtabilirsin; tek koşul, kopyalarda telif ve lisans notunu korumaktır. Yazılım "olduğu gibi" sunulur, hiçbir garanti verilmez. *(Bu bir özettir; bağlayıcı olan, [LICENSE](LICENSE) dosyasındaki İngilizce metindir.)*

## Geliştirme notu

Petek, yapay zekâ kodlama araçlarının yardımıyla geliştirildi. Kodun, testlerin, belgelerin ve örneklerin büyük bölümü bu araçlarla yazıldı; tasarım kararları, inceleme ve denemeler bana ait.
