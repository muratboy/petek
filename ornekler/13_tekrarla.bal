# --------------------------------------------------
# Örnek 13: Döngü Ailesi (kez, olana kadar, sürekli, iken)
# --------------------------------------------------

yaz("--- 1. N kez tekrarla ---")
3 kez tekrarla:
    yaz("Bal peteği hücresi örülüyor 🐝")

yaz("\n--- 2. olana kadar tekrarla ---")
nektar = 0
nektar == 3 olana kadar tekrarla:
    nektar += 1
    yaz("Nektar seviyesi:", nektar)

yaz("\n--- 3. sürekli tekrarla (kır ile çıkış) ---")
adım = 1
sürekli tekrarla:
    yaz("Döngü adımı:", adım)
    adım += 1
    eğer adım > 3 ise:
        kır

yaz("\n--- 4. <koşul> iken döngüsü ---")
geri = 3
geri > 0 iken:
    yaz("Kalkışa kalan:", geri)
    geri -= 1
yaz("Uçuş başladı! 🚀")
