# --------------------------------------------------
# Örnek 6: İşlevler (Fonksiyonlar) ve Özyineleme (Rekürsiyon)
# --------------------------------------------------

# Basit işlev
işlev selamla(isim)
    yaz("Merhaba", isim, "- Günün harika geçsin!")

selamla("Zeynep")
selamla("Mehmet")

# Değer döndüren işlev
işlev mutlak_fark(a, b)
    a > b ise
        döndür a - b
    değilse
        döndür b - a

yaz("\n25 ile 40 arasındaki fark:", mutlak_fark(25, 40))
yaz("50 ile 18 arasındaki fark:", mutlak_fark(50, 18))

# Özyineli (Rekürsif) Faktöriyel işlevi
işlev faktoriyel(n)
    n <= 1 ise
        döndür 1
    döndür n * faktoriyel(n - 1)

yaz("\nFaktöriyel Hesapları:")
için i = 1 .. 6 yap
    yaz(i, "! =", faktoriyel(i))
