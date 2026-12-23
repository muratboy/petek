# =============================================================
# Petek (.bal) Dili - Standart Kütüphane (Dosya, JSON, Metin, Matematik)
# =============================================================

yaz("=== 🐝 PETEK DİLİ: STANDART KÜTÜPHANE ===")

# 1. Metin İşleme
değişken ham_veri = "  kaftas,anadolu,karniyol,mugla  "
değişken temiz = kırp(ham_veri)
değişken arı_ırkları = böl(temiz, ayraç: ",")

yaz("\n--- 🌸 METİN İŞLEMLERİ ---")
yaz("Temizlenmiş ırklar:", birleştir(arı_ırkları, ayraç: " • "))
yaz("Ters sıralı ırklar:", sırala(arı_ırkları, ters: doğru))
yaz("Düzeltilmiş ırklar:", değiştir(temiz, "kaftas", "kafkas"))
yaz("Kovan öneki var mı?:", başlar_mı("kovan_01", "kovan"))
yaz("Bal uzantılı mı?:", biter_mi("petek.bal", ".bal"))

# 2. JSON Dönüşümleri
yaz("\n--- 🍯 JSON VE VERİ PAKETLEME ---")
değişken kovan_verisi = {
    "isim": "Kaçkar Zirve Kovani",
    "kurulus_yili": 2024,
    "arı_sayısı": 2400,
    "hasat_edildi_mi": doğru,
    "çiçekler": ["Orman Gülü", "Kestane", "Yayla Çiçeği"]
}

değişken json_cikti = json_metin(kovan_verisi, girinti: 2)
yaz("Paketlenen JSON:\n" + json_cikti)

değişken cozulmus = json_çöz(json_cikti)
yaz("Geri çözülen kovan adı:", cozulmus["isim"])

# 3. Dosya İşlemleri (Kovan Günlüğü)
yaz("\n--- 📁 DOSYA İŞLEMLERİ ---")
değişken gunluk_dosyasi = "kovan_gunlugu.txt"
dosya_yaz(gunluk_dosyasi, "=== PETEK KOVAN GÜNLÜĞÜ ===\nTarih: " + zaman() + "\n")
dosya_ekle(gunluk_dosyasi, "Durum: İşçi arılar yaylaya ulaştı, nektar akışı harika.\n")

eğer dosya_var_mı(gunluk_dosyasi) ise
    yaz("✅ Günlük dosyası oluşturuldu. İçerik:")
    yaz(dosya_oku(gunluk_dosyasi))
    dosya_sil(gunluk_dosyasi)
    yaz("Temizlik: Günlük dosyası güvenle silindi.")

# 4. İleri Matematik ve Zaman
yaz("\n--- 📐 GEOMETRİ VE MATEMATİK ---")
yaz("Şu anki zaman:", zaman())
yaz("Açı 30° sinüs:", yuvarla(sinüs(30), basamak: 2))
yaz("Açı 60° kosinüs:", yuvarla(kosinüs(60), basamak: 2))
yaz("Taban(7.85):", taban(7.85))
yaz("Tavan(7.15):", tavan(7.15))

yaz("\n✨ Standart kütüphane başarıyla çalıştırıldı!")
