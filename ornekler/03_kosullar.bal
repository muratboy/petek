# --------------------------------------------------
# Örnek 3: Koşullu İfadeler (Eğer, Değilse Eğer, Değilse)
# --------------------------------------------------

puan = 82

yaz("Öğrencinin Sınav Puanı:", puan)

eğer puan >= 85 ise
    yaz("Sonuç: Pekiyi (5)")
değilse puan >= 70 ise
    yaz("Sonuç: İyi (4)")
değilse eğer puan >= 55 ise
    yaz("Sonuç: Orta (3)")
değilse puan >= 45 ise
    yaz("Sonuç: Geçer (2)")
değilse
    yaz("Sonuç: Kaldı (1)")

# Mantıksal VE / VEYA operatörleri
yaş = 16
veli_izni = doğru

yaş >= 18 veya veli_izni == doğru ise
    yaz("Etkinliğe katılabilir.")
değilse
    yaz("Etkinliğe katılamaz.")
