# =============================================================
# Petek (.bal) Dili - Standart Kütüphane (Dosya, JSON, Metin, Matematik)
# =============================================================

yazdır("=== 🐝 PETEK DİLİ: STANDART KÜTÜPHANE ===")

# 1. Metin İşleme
değişken ham_veri = "  kaftas,anadolu,karniyol,mugla  "
değişken temiz = kırp(ham_veri)
değişken arı_ırkları = böl(temiz, ayraç: ",")

yazdır("\n--- 🌸 METİN İŞLEMLERİ ---")
yazdır("Temizlenmiş ırklar:", birleştir(arı_ırkları, ayraç: " • "))
yazdır("Ters sıralı ırklar:", sırala(arı_ırkları, ters: doğru))
yazdır("Büyük harfli:", değiştir(temiz, "kaftas", "kafkas"))
yazdır("Kovan öneki var mı?:", başlar_mı("kovan_01", "kovan"))
yazdır("Bal uzantılı mı?:", biter_mi("petek.bal", ".bal"))

# 2. JSON Dönüşümleri
yazdır("\n--- 🍯 JSON VE VERİ PAKETLEME ---")
değişken kovan_verisi = {
    "isim": "Kaçkar Zirve Kovani",
    "kurulus_yili": 2024,
    "arı_sayısı": 2400,
    "hasat_edildi_mi": doğru,
    "çiçekler": ["Orman Gülü", "Kestane", "Yayla Çiçeği"]
}

değişken json_cikti = json_metin(kovan_verisi, girinti: 2)
yazdır("Paketlenen JSON:\n" + json_cikti)

değişken cozulmus = json_çöz(json_cikti)
yazdır("Geri çözülen kovan adı:", cozulmus["isim"])

# 3. Dosya İşlemleri (Kovan Günlüğü)
yazdır("\n--- 📁 DOSYA İŞLEMLERİ ---")
değişken gunluk_dosyasi = "kovan_gunlugu.txt"
dosya_yaz(gunluk_dosyasi, "=== PETEK KOVAN GÜNLÜĞÜ ===\nTarih: " + zaman() + "\n")
dosya_ekle(gunluk_dosyasi, "Durum: İşçi arılar yaylaya ulaştı, nektar akışı harika.\n")

eğer dosya_var_mı(gunluk_dosyasi) ise
    yazdır("✅ Günlük dosyası oluşturuldu. İçerik:")
    yazdır(dosya_oku(gunluk_dosyasi))
    dosya_sil(gunluk_dosyasi)
    yazdır("Temizlik: Günlük dosyası güvenle silindi.")

# 4. İleri Matematik ve Zaman
yazdır("\n--- 📐 GEOMETRİ VE MATEMATİK ---")
yazdır("Şu anki zaman:", zaman())
yazdır("Açı 30° sinüs:", yuvarla(sinüs(30), basamak: 2))
yazdır("Açı 60° kosinüs:", yuvarla(kosinüs(60), basamak: 2))
yazdır("Taban(7.85):", taban(7.85))
yazdır("Tavan(7.15):", tavan(7.15))

yazdır("\n✨ Standart kütüphane başarıyla çalıştırıldı!")
