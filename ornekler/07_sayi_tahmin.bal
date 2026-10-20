# --------------------------------------------------
# Örnek 7: Sayı Tahmin Oyunu (Mini Konsol Oyunu)
# --------------------------------------------------

yazdır("======================================")
yazdır("🎲 SAYI TAHMİN OYUNUNA HOŞ GELDİNİZ 🎲")
yazdır("======================================")
yazdır("1 ile 100 arasında bir sayı tuttum.")

değişken gizli_sayi = rastgele(1, 100)
değişken deneme_sayisi = 0
değişken bildi_mi = yanlış

iken bildi_mi == yanlış yap
    değişken cevap = oku("Tahmininizi girin (1-100): ")
    
    eğer cevap == "" ise
        yazdır("Oyun sonlandırıldı.")
        kır

    değişken tahmin = sayı(cevap)
    deneme_sayisi += 1

    eğer tahmin == gizli_sayi ise
        yazdır("🎉 Tebrikler! Doğru bildiniz!")
        yazdır("Gizli sayı:", gizli_sayi)
        yazdır(deneme_sayisi, "denemede bildiniz.")
        bildi_mi = doğru
    değilse eğer tahmin < gizli_sayi ise
        yazdır("🔼 Daha BÜYÜK bir sayı söyleyin.")
    değilse
        yazdır("🔽 Daha KÜÇÜK bir sayı söyleyin.")
