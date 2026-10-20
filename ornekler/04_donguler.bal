# --------------------------------------------------
# Örnek 4: Döngüler (Aralık Döngüsü, İken, Kır, Devam)
# --------------------------------------------------

yazdır("--- 1'den 5'e kadar sayma (arası her ... için) ---")
1 .. 5 arası her i için
    yazdır("Sayı:", i)

yazdır("\n--- 2'şer 2'şer 10'a kadar sayma ---")
2 .. 10 arası 2 adım her çift için
    yazdır("Çift sayı:", çift)

yazdır("\n--- Geriye doğru sayım (iken döngüsü) ---")
değişken geri = 5
iken geri > 0 yap
    yazdır("Geri sayım:", geri)
    geri -= 1
yazdır("Ateşlendi! 🚀")

yazdır("\n--- Kır ve Devam örneği ---")
1 .. 10 arası her k için
    eğer k == 3 ise
        yazdır(k, "atlandı (devam)")
        devam
    eğer k == 6 ise
        yazdır(k, "bulundu ve döngü durduruldu (kır)")
        kır
    yazdır("İşlenen sayı:", k)
