# --------------------------------------------------
# Örnek 13: Döngü Ailesi (kez, olana kadar, sürekli, iken)
# --------------------------------------------------

yazdır("--- 1. N kez tekrarla ---")
3 kez tekrarla:
    yazdır("Bal peteği hücresi örülüyor 🐝")

yazdır("\n--- 2. olana kadar tekrarla ---")
değişken nektar = 0
nektar == 3 olana kadar tekrarla:
    nektar += 1
    yazdır("Nektar seviyesi:", nektar)

yazdır("\n--- 3. sürekli tekrarla (kır ile çıkış) ---")
değişken adım = 1
sürekli tekrarla:
    yazdır("Döngü adımı:", adım)
    adım += 1
    eğer adım > 3 ise:
        kır

yazdır("\n--- 4. <koşul> iken döngüsü ---")
değişken geri = 3
geri > 0 iken:
    yazdır("Kalkışa kalan:", geri)
    geri -= 1
yazdır("Uçuş başladı! 🚀")
