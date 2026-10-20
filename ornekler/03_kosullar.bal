# --------------------------------------------------
# Örnek 3: Koşullu İfadeler (Eğer, Değilse Eğer, Değilse)
# --------------------------------------------------

değişken puan = 82

yazdır("Öğrencinin Sınav Puanı:", puan)

eğer puan >= 85 ise
    yazdır("Sonuç: Pekiyi (5)")
değilse eğer puan >= 70 ise
    yazdır("Sonuç: İyi (4)")
değilse eğer puan >= 55 ise
    yazdır("Sonuç: Orta (3)")
değilse eğer puan >= 45 ise
    yazdır("Sonuç: Geçer (2)")
değilse
    yazdır("Sonuç: Kaldı (1)")

# Mantıksal VE / VEYA operatörleri
değişken yaş = 16
değişken veli_izni = doğru

eğer yaş >= 18 veya veli_izni == doğru ise
    yazdır("Etkinliğe katılabilir.")
değilse
    yazdır("Etkinliğe katılamaz.")
