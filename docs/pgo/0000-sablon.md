# PGÖ XXXX: [Öneri Başlığı]

- **PGÖ Numarası:** XXXX
- **Yazar(lar):** [Ad Soyad / Takma Ad]
- **Durum:** Taslak | Tartışılıyor | Kabul Edildi | Reddedildi | Ertelendi | Uygulandı
- **Tür:** Sözdizimi | Semantik | Standart Kütüphane | Süreç
- **Hedef Sürüm:** [Örn. 0.6.0 veya 1.0.0]
- **Oluşturulma Tarihi:** [YYYY-AA-GG]
- **Son Güncelleme:** [YYYY-AA-GG]

---

## 1. Başlık ve Kısa Özet
Önerinin tek cümlelik veya tek paragraflık kısa ve öz açıklaması.

## 2. Durum
Bu önerinin mevcut aşaması ve tartışma geçmişi (Taslak, İncelemede, Karara Bağlandı vb.).

## 3. Gerekçe
Bu değişikliğe veya yeni özelliğe neden ihtiyaç duyuldu?
- Hangi mevcut sorunu veya eksikliği çözüyor?
- Kullanıcı veya öğrenici deneyiminde nasıl bir iyileşme sağlayacak?

## 4. Ayrıntılı Tasarım
Değişikliğin teknik ve sözdizimsel ayrıntıları:
- Belirteç (Lexer) düzeyindeki etkiler: Yeni anahtar kelimeler (sert/yumuşak), semboller.
- Ayrıştırıcı (Parser) ve EBNF kuralları: Yeni dilbilgisi kuralları ve AST yapısı.
- Yorumlayıcı (Interpreter) ve Çalışma Zamanı davranışları.
- Kod örnekleri (geçerli ve geçersiz kullanımlar).

## 5. Geriye Uyum (Geriye Dönük Uyumluluk)
- Mevcut `.bal` programlarını kırıyor mu?
- Kırıcı bir değişiklik ise geçiş yolu ve amortisman (uyarı) süreci nedir?
- Standart sürümleme politikasına göre hangi sürüm penceresinde devreye girecek?

## 6. Öğretim Etkisi
Petek'in ana misyonu olan "Türkçe düşünerek programlama öğrenme" ve "okul matematiği/Türkçe dil kuralları uyumu" açısından etkisi:
- Yeni başlayan bir öğrencinin kavramsal yükünü nasıl etkiler?
- Hata mesajları ve öğrenici ipuçları nasıl düzenlenmelidir?

## 7. Alternatifler
Bu sorunu çözmek için değerlendirilen fakat elenen diğer sözdizimi veya tasarım seçenekleri. Neden bu alternatifler yerine önerilen yaklaşım seçildi?

## 8. Açık Sorular
Henüz karara bağlanmamış tasarım noktaları, köşe durumlar ve topluluk/yönetici kararı bekleyen konular.
