# --------------------------------------------------
# Örnek 6: İşlevler (Fonksiyonlar) ve Özyineleme (Rekürsiyon)
# --------------------------------------------------

# Basit işlev
işlev selamla(isim)
    yazdır("Merhaba", isim, "- Günün harika geçsin!")

selamla("Zeynep")
selamla("Mehmet")

# Değer döndüren işlev
işlev mutlak_fark(a, b)
    eğer a > b ise
        döndür a - b
    değilse
        döndür b - a

yazdır("\n25 ile 40 arasındaki fark:", mutlak_fark(25, 40))
yazdır("50 ile 18 arasındaki fark:", mutlak_fark(50, 18))

# Özyineli (Rekürsif) Faktöriyel işlevi
işlev faktoriyel(n)
    eğer n <= 1 ise
        döndür 1
    döndür n * faktoriyel(n - 1)

yazdır("\nFaktöriyel Hesapları:")
için i = 1 .. 6 yap
    yazdır(i, "! =", faktoriyel(i))
