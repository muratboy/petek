# kip: sistem
# Petek Dilinde Sistem Kipi (# kip: sistem) Örneği

# 1. Sabit ve Değişken Tür Bildirimleri
sabit PI: gerçek64 = 3.141592653589793
değişken a: tam32 = 42
değişken b: tam32 = 10
değişken u: doğal8 = 250

# 2. Taşmasız Temel Aritmetik ve Tabana Yuvarlanan Bölme
değişken toplam: tam32 = a + b
değişken p: tam32 = -7
değişken q: tam32 = -1
yazdır("Toplam:", toplam)
yazdır("Tabana bölme:", p // 2, p % 2, q % 8)

# 3. Kesmeli Bölme (Donanım/C Semantiği)
yazdır("Kesmeli bölme:", kes_böl(p, 2), kes_kalan(p, 2))

# 4. Açık Tür Dönüşümleri
değişken g: gerçek64 = 3.7
değişken tam_g: tam32 = tam32(g)
değişken k: karakter = karakter(65)
yazdır("Dönüşümler:", tam_g, k, doğal32(k))

# 5. Sarmal ve Doygun Aritmetik
değişken sarmal_sonuc: doğal8 = sarmal_topla(u, 10)
değişken doygun_sonuc: doğal8 = doygun_topla(u, 10)
yazdır("Sarmal ve Doygun:", sarmal_sonuc, doygun_sonuc)

# 6. Türkçe Metin API (Bayt ve Karakter Ayrımı)
değişken kelime: metin = "şeker"
yazdır("Kelime:", kelime)
yazdır("Bayt sayısı:", kelime.bayt_sayısı())
yazdır("Karakter sayısı:", kelime.karakter_sayısı())

# 7. Gerçek Sayı Yazımı ve Kayan Nokta
değişken tam_gercek: gerçek64 = 2.0
değişken eksi_sifir: gerçek64 = -0.0
değişken f32: gerçek32 = 0.1
yazdır("Gerçek yazımı:", tam_gercek, eksi_sifir, f32)
