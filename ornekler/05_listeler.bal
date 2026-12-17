# --------------------------------------------------
# Örnek 5: Listeler (Diziler) ve Koleksiyon İşlemleri
# --------------------------------------------------

meyveler = ["Elma", "Armut", "Muz", "Çilek"]

yaz("Tüm meyveler:", meyveler)
yaz("Meyve sayısı:", uzunluk(meyveler))
yaz("İlk meyve:", meyveler[0])
yaz("Son meyve:", meyveler[-1])

# Yeni eleman ekleme
ekle(meyveler, "Karpuz")
yaz("Karpuz eklendikten sonra:", meyveler)

# Eleman çıkarma
çıkarılan = çıkar(meyveler, sıra: 1) # Armut'u çıkar (indeks 1)
yaz("Çıkarılan meyve:", çıkarılan)
yaz("Kalan liste:", meyveler)

# Dizi üzerinde gezinme (dizi içinden her ... için)
yaz("\nMeyve Sepeti:")
meyveler içinden her meyve için yap
    yaz("🍎", meyve)

# Sayı listesi oluşturma
sayılar = aralık(10, 50, adım: 10)
yaz("\nOluşturulan sayı aralığı:", sayılar)
