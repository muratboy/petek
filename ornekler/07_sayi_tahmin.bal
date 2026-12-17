# --------------------------------------------------
# Örnek 7: Sayı Tahmin Oyunu (Mini Konsol Oyunu)
# --------------------------------------------------

yaz("======================================")
yaz("🎲 SAYI TAHMİN OYUNUNA HOŞ GELDİNİZ 🎲")
yaz("======================================")
yaz("1 ile 100 arasında bir sayı tuttum.")

gizli_sayi = rastgele(1, 100)
deneme_sayisi = 0
bildi_mi = yanlış

iken bildi_mi == yanlış yap
    cevap = oku("Tahmininizi girin (1-100): ")
    
    cevap == "" ise
        yaz("Oyun sonlandırıldı.")
        kır

    tahmin = sayı(cevap)
    deneme_sayisi += 1

    tahmin == gizli_sayi ise
        yaz("🎉 Tebrikler! Doğru bildiniz!")
        yaz("Gizli sayı:", gizli_sayi)
        yaz(deneme_sayisi, "denemede bildiniz.")
        bildi_mi = doğru
    değilse tahmin < gizli_sayi ise
        yaz("🔼 Daha BÜYÜK bir sayı söyleyin.")
    değilse
        yaz("🔽 Daha KÜÇÜK bir sayı söyleyin.")
