# Katkı Rehberi

Petek'e katkı vermek istediğin için teşekkürler! Hata bildirmek, belgeyi düzeltmek, örnek program ya da ders yazmak, dili geliştirmek: hepsi değerli. Bu rehber, katkının kolayca kabul edilebilmesi için bilmen gerekenleri toplar. Kodun nasıl düzenlendiğini [Mimari](docs/MIMARI.md) belgesi anlatır.

## Hata bildirmek

İyi bir hata bildirimi şunları içerir:

- Petek ve Python sürümü (`petek --sürüm`, `python3 --version`) ve işletim sistemi,
- hatayı gösteren **en kısa** program,
- beklediğin çıktı ve gerçekte gördüğün çıktı,
- hata hangi yolda: yorumlayıcı (`petek x.bal`), `--hızlı`, `petek derle`, öğretici, oyun alanı, defter ya da editör.

`Petek İç Hatası` iletisi Petek'in kendi hatasıdır; ayrıntılı dökümü `PETEK_HATA_AYIKLA=1 petek x.bal` ile alıp bildirime ekle. Hata iletisi yanlış yönlendiriyorsa ya da anlaşılmıyorsa bu da bir hatadır: iletiler Petek'in öğretme aracıdır.

## Geliştirme ortamı

Petek'in kendisi için Python 3.10+ yeter. Bazı test paketleri ek araç ister; araç bulunamazsa o testler atlanır:

| Araç | Hangi testler |
|---|---|
| C derleyicisi + libmpdec | derleme ve C arka ucu testleri |
| libgc | çöp toplayıcılı derleme testleri |
| Node.js | tarayıcı motoru, defter denkliği ve VS Code eklentisi testleri |

Kurulum ayrıntıları: [Kurulum](docs/KURULUM.md). Komutları deponun kök klasöründe çalıştır.

## Testler

Bütün test paketleri (CI'da koşan komutun aynısı):

```bash
python3 -m unittest tests/test_petek.py tests/test_ornekler.py tests/test_belgeler.py tests/test_editor.py tests/test_cevirici.py tests/test_denetle.py tests/test_sistem.py tests/test_c_arka_uc.py tests/test_asm_arka_uc.py tests/test_oz_derleyici.py tests/test_derleme.py tests/test_ogretici_motor.py tests/test_defter.py tests/test_http.py tests/test_surec.py
```

Örnekler üzerinde komut satırı denetimleri:

```bash
python3 ana.py denetle ornekler/
python3 ana.py test ornekler/
python3 ana.py test --hızlı ornekler/
```

Tek bir paket ya da tek bir test:

```bash
python3 -m unittest tests/test_petek.py
python3 -m unittest tests.test_petek.TestKume.test_kume_kurucu
```

Beklenen çıktıları bilerek değiştirdiysen yeniden üret, sonra farkı gözden geçir:

```bash
python3 tests/test_ornekler.py --guncelle     # ornekler/*.beklenen ve tests/ornek_ciktilari/
python3 tests/test_belgeler.py --guncelle     # belgelerdeki ```çıktı blokları
```

## İlkeler

Petek'in tutarlı kalmasını sağlayan kurallar:

1. **Sıfır bağımlılık.** Petek yalnız Python standart kütüphanesini kullanır; VS Code eklentisi de bağımlılıksızdır. Yeni bir paket ekleme.
2. **Python 3.10 uyumu.** Daha yeni sürümlere özgü sözdizimi kullanma (ör. f-string içinde ters bölü ya da aynı tırnak).
3. **Tek anlam.** Yorumlayıcı başvuru anlamıdır. Yeni bir dil özelliği ya da yerleşik, `--hızlı` çeviricisinde, `petek derle`'de ve tarayıcı motorunda (`ogretici_motor.js`) **aynı** davranmalı ya da açıkça reddedilmelidir; sessizce farklı sonuç kabul edilmez. Her yol için test ekle.
4. **Türkçe iletiler.** Kullanıcının gördüğü her ileti Türkçedir; ham Python ya da işletim sistemi iletisi gösterilmez. Hata yolları `hata.py`'deki yardımcıları (`istisna_turkce`, `dosya_hatasi` ...) kullanır. İyi bir hata iletisi ne olduğunu, nerede olduğunu ve nasıl düzeltileceğini söyler.
5. **Türkçe adlar.** Kodda Türkçe adlar kullanılır (Python tanımlayıcılarında Türkçe harfsiz: `sozcuk_cozumleyici`); var olan dosyanın stiline uy.
6. **Odaklı değişiklik.** İlgisiz yeniden düzenleme yapma; bir değişiklik tek bir işi yapsın.

## Dil değişiklikleri

Sözdizimine ya da anlama dokunan değişiklikler önce bir **Petek Geliştirme Önerisi (PGÖ)** olarak tartışılır: [docs/pgo/0000-sablon.md](docs/pgo/0000-sablon.md) şablonunu kopyalayıp doldur. Kabul edilen öneri [Dil Tanımı](docs/DIL_TANIMI.md)'na işlenir ve sürüm politikasına (§6) uyar. Sistem kipi dondurulmuştur; ona yeni özellik eklenmez.

## Belgeler

- Kullanıcı belgeleri `docs/` altındadır; dizin: [docs/README.md](docs/README.md).
- `README.md` ve `docs/` altındaki rehberlerde (`tests/test_belgeler.py`'deki liste) her ` ```petek ` bloğu çalıştırılır. Çıktısını göstermek istediğin örneğin hemen altına boş bir ` ```çıktı ` bloğu koy ve `python3 tests/test_belgeler.py --guncelle` ile doldur. Çalıştırılmaması gereken kodu (klavye girdisi, rastgelelik, birden çok dosya) ` ```text ` bloğuna yaz.
- Öğreticinin Rehber bölümü `docs/DIL_REHBERI.md`, `docs/YERLESIKLER.md` ve `docs/KOMUTLAR.md`'den üretilir. Bu belgeleri değiştirince `python3 ana.py ogretici --html` ile `docs/ogretici.html`'i yeniden üret; her `##` başlığı bir Rehber konusu olur.
- `docs/ogretici.html` ve `petek_oyun_alani.html` tarayıcı motorunu (`ogretici_motor.js`) da içerir; GitHub Pages bu iki dosyayı depodan olduğu gibi yayımlar. Motoru, dersleri ya da yukarıdaki belgeleri değiştirince iki sayfayı da yeniden üret (`python3 ana.py ogretici --html`, `python3 ana.py html`) ve commit'e kat. Sayfa eskiyse testler hangi komutu çalıştıracağını söyleyerek kırılır.
- Bağlantılar ve başlık çapaları da sınanır. Başlıkta `İ` varsa GitHub çapada onu `i` + birleşen nokta (U+0307) yapar; kırık çapada test doğru yazımı önerir.
- README görselleri `python3 docs/gorseller/vitrin_uret.py` ile yeniden üretilir.

## Değişikliği göndermek

- Testler geçmeli; yeni davranış için test ekle.
- Commit iletisi Türkçe ve açıklayıcı olsun: ne değişti, neden.
- Kullanıcıya görünen bir değişiklikse ilgili belgeyi aynı değişiklikte güncelle.

## Lisans

Gönderdiğin katkılar projenin [MIT lisansı](LICENSE) altında dağıtılır.
