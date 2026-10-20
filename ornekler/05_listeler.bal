# --------------------------------------------------
# Örnek 5: Listeler (Diziler) ve Koleksiyon İşlemleri
# --------------------------------------------------

değişken meyveler = ["Elma", "Armut", "Muz", "Çilek"]

yazdır("Tüm meyveler:", meyveler)
yazdır("Meyve sayısı:", uzunluk(meyveler))
yazdır("İlk meyve:", meyveler[0])
yazdır("Son meyve:", meyveler[-1])

# Yeni eleman ekleme
ekle(meyveler, "Karpuz")
yazdır("Karpuz eklendikten sonra:", meyveler)

# Eleman çıkarma
değişken cikarilan = çıkar(meyveler, sıra: 1) # Armut'u çıkar (indeks 1)
yazdır("Çıkarılan meyve:", cikarilan)
yazdır("Kalan liste:", meyveler)

# Dizi üzerinde gezinme (dizi içinden her ... için)
yazdır("\nMeyve Sepeti:")
meyveler içinden her meyve için yap
    yazdır("🍎", meyve)

# Sayı listesi oluşturma
değişken sayılar = aralık(10, 50, adım: 10)
yazdır("\nOluşturulan sayı aralığı:", sayılar)
