# Petek Belgeleri

Petek'in ayrıntılı belgeleri bu klasördedir. Kısa bir tanıtım için [ana sayfaya](../README.md) bak.

## Nereden başlamalı?

| Durumun | Okuma sırası |
|---|---|
| Programlamayı Petek'le öğreniyorsun | [Kurulum](KURULUM.md) → [Öğretici](OGRETICI.md) → [Dil Rehberi](DIL_REHBERI.md) |
| Başka bir programlama dili biliyorsun | [Python bilenler için](DIL_REHBERI.md#25-python-bilenler-için) → [Dil Rehberi](DIL_REHBERI.md) → [Yerleşik İşlevler](YERLESIKLER.md) |
| Ders hazırlıyorsun | [Öğretici](OGRETICI.md) → [Petek Defteri](DEFTER.md) → [Oyun alanı](KOMUTLAR.md#petek-web-ve-petek-html-oyun-alanı) |
| Programını hızlandırmak istiyorsun | [Derleme](DERLEME.md) → [Kurulum: derleyici bileşenleri](KURULUM.md#derleyici-için-isteğe-bağlı-bileşenler) |
| Editörünü kuruyorsun | [Kurulum: editör desteği](KURULUM.md#editör-desteği) → [VS Code eklentisi](../editor/vscode-petek/README.md) |
| Petek'i geliştirmek istiyorsun | [Mimari](MIMARI.md) → [Katkı Rehberi](../CONTRIBUTING.md) → [Dil Tanımı](DIL_TANIMI.md) |

## Öğrenmek

| Belge | İçerik |
|---|---|
| [Öğretici](OGRETICI.md) | 12 derslik müfredat: ilk programdan kalıplara, hata yönetimine ve araçlara; her derste örnek, beklenen çıktı ve alıştırma. Tarayıcıda etkileşimli olarak: `petek ogretici`, çevrimdışı [ogretici.html](ogretici.html) ya da [çevrimiçi](https://muratboy.github.io/petek/docs/ogretici.html). |
| [Dil Rehberi](DIL_REHBERI.md) | Dilin bütün yapıları tek sayfada, çalıştırılıp sınanmış örneklerle; Python karşılaştırma tablosu. |
| [Petek Defteri](DEFTER.md) | Anlatımı, kodu ve çıktısını tek dosyada tutan `.defter` biçimi; komut satırı ve VS Code defter görünümü. |
| [Örnek programlar](../ornekler/) | Merhaba dünyadan kalıplara, Arı Çizim'den sistem kipine ve Türkçeye özgü yapılara 15 örnek program ve bir örnek defter. |

## Başvuru

| Belge | İçerik |
|---|---|
| [Yerleşik İşlevler](YERLESIKLER.md) | Hazır işlevlerin konulara göre hızlı başvurusu. |
| [Komut Satırı](KOMUTLAR.md) | `petek` komutunun bütün alt komutları, seçenekleri, ortam değişkenleri ve çıkış kodları. |
| [Dil Tanımı](DIL_TANIMI.md) | Biçimsel tanım: sözcük yapısı, EBNF dilbilgisi, işleç önceliği, anlam kuralları, yerleşikler, tür bildirimleri, sistem kipi ve sürüm politikası. |

## Araçlar

| Belge | İçerik |
|---|---|
| [Kurulum](KURULUM.md) | Python ile kurulum, derleyici bileşenleri, editör desteği, sorun giderme. |
| [Derleme](DERLEME.md) | `petek derle`: tür yazmadan yerel koda derleme; neler derlenir, hız ve bellek ölçümleri, bilinen farklar. |
| [VS Code eklentisi](../editor/vscode-petek/README.md) | Renklendirme, temalar, dil sunucusu özellikleri, Test Gezgini, defter görünümü ve ayarlar. |
| [C Arka Ucu](C_ARKA_UCU.md) | Sistem kipi programlarının C'ye çevrilmesi: tasarım ilkeleri, anlam eşlemesi, sınırlar. |

## Geliştirme

| Belge | İçerik |
|---|---|
| [Mimari](MIMARI.md) | Kaynaktan çıktıya aşamalar, modüller, dört çalıştırma yolu ve tek anlam ilkesi, testler. |
| [Katkı Rehberi](../CONTRIBUTING.md) | Hata bildirme, geliştirme ortamı, testler, kod ilkeleri. |
| [Geliştirme Önerileri (PGÖ)](pgo/) | Dile yapılacak değişikliklerin önerildiği belgeler ve [şablon](pgo/0000-sablon.md). |

Mevcut öneriler:

- [PGÖ 0001](pgo/0001-turkce-oncelikli-dusunce-deneyi.md): Türkçe öncelikli dil tasarımı düşünce deneyi
- [PGÖ 0002](pgo/0002-turkce-oncelikli-sistem-dili.md): Türkçe öncelikli sistem diline yol haritası
- [PGÖ 0003](pgo/0003-sistem-kipi-anlam-kararlari.md): Sistem kipinin anlam kararları
- [PGÖ 0004](pgo/0004-turkce-makine-modeli-ve-assembly.md): Türkçe makine modeli, morfolojik erişim kipi ve doğrudan x86-64 Assembly arka ucu

## Bu belgelerde

- Komutlar `petek ...` biçiminde yazılır. Petek'i kurmadan depodan çalıştırıyorsan `petek` yerine `python3 ana.py` yaz.
- Kod örneklerinin altındaki **çıktı** blokları programın gerçek çıktısıdır. Ana sayfadaki, rehberdeki ve başvurudaki örnekler testlerle her değişiklikte yeniden çalıştırılır.
- Belgeler Petek 0.8.0'ı anlatır. 1.0 sürümünden önce dil değişebilir; değişiklikler [Dil Tanımı](DIL_TANIMI.md)'na işlenir, sürümler arasındaki farklar [Değişiklik Günlüğü](../CHANGELOG.md)'ndedir.
