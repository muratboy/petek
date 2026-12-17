# --------------------------------------------------
# Örnek 4: Döngüler (Aralık Döngüsü, İken, Kır, Devam)
# --------------------------------------------------

yaz("--- 1'den 5'e kadar sayma (arası her ... için) ---")
1 .. 5 arası her i için
    yaz("Sayı:", i)

yaz("\n--- 2'şer 2'şer 10'a kadar sayma ---")
2 .. 10 arası 2 adım her çift için
    yaz("Çift sayı:", çift)

yaz("\n--- Geriye doğru sayım (iken döngüsü) ---")
geri = 5
iken geri > 0 yap
    yaz("Geri sayım:", geri)
    geri -= 1
yaz("Ateşlendi! 🚀")

yaz("\n--- Kır ve Devam örneği ---")
1 .. 10 arası her k için
    eğer k == 3 ise
        yaz(k, "atlandı (devam)")
        devam
    eğer k == 6 ise
        yaz(k, "bulundu ve döngü durduruldu (kır)")
        kır
    yaz("İşlenen sayı:", k)
