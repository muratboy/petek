# =============================================================
# Petek (.bal) Dili - Kalıplar (Sınıflar), İşçi Arılar ve Eşzamanlılık
# =============================================================

yazdır("=== 🐝 PETEK DİLİ: KALIPLAR VE EŞZAMANLI İŞÇİ ARILAR ===")

# 1. Kalıp (Sınıf / Veri Modeli) Tanımlama
kalıp Kovan:
    ad = "Bilinmeyen Kovan"
    bal_miktari = 0
    isci_sayisi = 0

    görev kur(bu, kovan_adi, baslangic_bali, ari_sayisi):
        bu.ad = kovan_adi
        bu.bal_miktari = baslangic_bali
        bu.isci_sayisi = ari_sayisi

    eylem bal_ekle(bu, miktar):
        bu.bal_miktari += miktar
        üret bu.bal_miktari

    işlem durum_raporu():
        ver "🏠 [{bu.ad}] Kovanı | Mevcut Bal: {bu.bal_miktari} gr | İşçi Arı: {bu.isci_sayisi}"

# 2. Hücre (Küçük Model / Yapı) Tanımlama
hücre PetekGozesi:
    satir = 0
    sutun = 0
    dolu_mu = yanlış

    görev kur(s, sut):
        bu.satir = s
        bu.sutun = sut

    görev doldur():
        bu.dolu_mu = doğru
        ver "Göze ({bu.satir}, {bu.sutun}) balla dolduruldu."

# Kovan nesnesi oluşturalım
değişken ana_kovan = Kovan("Altın Petek", 150, 4)
yazdır(ana_kovan.durum_raporu())

değişken goze = PetekGozesi(1, 3)
yazdır(goze.doldur())

# 3. İşçi Arılar ile Eşzamanlı Çalışma ve Petek Kuyruğu
yazdır("\n--- 🌸 İŞÇİ ARILAR NEKTAR TOPLAMAYA ÇIKIYOR ---")

değişken nektar_peteği = petek_kuyruğu()

görev nektar_topla(ari_adi, cicek_turu, miktar):
    yazdır("🐝 {ari_adi} {cicek_turu} çiçeğine uçtu...")
    bekle(0.1)
    nektar_peteği.koy("{ari_adi} -> {miktar} gr {cicek_turu} nektarı")
    ver miktar

# İki ayrı işçi arıyı arka planda eşzamanlı başlatalım
değişken ari1 = arı başlat nektar_topla("Maya", "Lavanta", 40)
değişken ari2 = arı_başlat(nektar_topla, "Vızvız", "Ihlamur", 60)

# Arıların kovana dönmesini bekleyelim
değişken toplanan1 = ari1.bekle()
değişken toplanan2 = ari2.bekle()

yazdır("✅ Maya döndü, getirilen: {toplanan1} gr")
yazdır("✅ Vızvız döndü, getirilen: {toplanan2} gr")

# Kovana getirilen nektarları ekleyelim
ana_kovan.bal_ekle(toplanan1 + toplanan2)

yazdır("\n--- 🍯 PETEK KUYRUĞUNDAKİ TESLİMATLAR ({nektar_peteği.boyut()} adet) ---")
iken değil nektar_peteği.bos_mu() yap:
    yazdır("📦 " + nektar_peteği.al())

yazdır("\n" + ana_kovan.durum_raporu())
yazdır("✨ İşlem başarıyla tamamlandı!")
