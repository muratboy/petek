# --------------------------------------------------
# Örnek 7: Sayı Tahmin Oyunu (Mini Konsol Oyunu)
# --------------------------------------------------

yazdır("======================================")
yazdır("🎲 SAYI TAHMİN OYUNUNA HOŞ GELDİNİZ 🎲")
yazdır("======================================")
yazdır("1 ile 100 arasında bir sayı tuttum.")

gizli_sayi = rastgele(1, 100)
deneme_sayisi = 0
bildi_mi = yanlış

iken bildi_mi == yanlış yap
    cevap = oku("Tahmininizi girin (1-100): ")
    
    cevap == "" ise
        yazdır("Oyun sonlandırıldı.")
        kır

    tahmin = sayı(cevap)
    deneme_sayisi += 1

    tahmin == gizli_sayi ise
        yazdır("🎉 Tebrikler! Doğru bildiniz!")
        yazdır("Gizli sayı:", gizli_sayi)
        yazdır(deneme_sayisi, "denemede bildiniz.")
        bildi_mi = doğru
    değilse tahmin < gizli_sayi ise
        yazdır("🔼 Daha BÜYÜK bir sayı söyleyin.")
    değilse
        yazdır("🔽 Daha KÜÇÜK bir sayı söyleyin.")
