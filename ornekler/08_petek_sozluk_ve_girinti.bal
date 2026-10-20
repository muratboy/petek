# --------------------------------------------------
# Petek Dili (.bal) Örnek: Girinti Tabanlı Bloklar ve Sözlük
# --------------------------------------------------

yazdır("🐝 Petek Diline Hoş Geldiniz!")

# 1. Sözlük (Dictionary) Tanımlama
değişken kovan_bilgisi = {
    "isim": "Altın Petek",
    "arı_sayısı": 1500,
    "bal_miktarı_kg": 42.5,
    "durum": "sağlıklı"
}

yazdır("\n--- Kovan Bilgileri ---")
yazdır("Kovan Adı:", kovan_bilgisi["isim"])
yazdır("Arı Sayısı:", kovan_bilgisi["arı_sayısı"])
yazdır("Bal Miktarı (kg):", kovan_bilgisi["bal_miktarı_kg"])

# Yeni anahtar ekleme ve güncelleme
kovan_bilgisi["arı_sayısı"] += 250
kovan_bilgisi["bölge"] = "Kaçkar Yaylası"

yazdır("Güncel Arı Sayısı:", kovan_bilgisi["arı_sayısı"])
yazdır("Kovan Alanı:", kovan_bilgisi["bölge"])

# 2. Girinti Tabanlı Koşul (Hiçbir 'son' kelimesi olmadan!)
yazdır("\n--- Kovan Durumu Denetimi ---")
eğer kovan_bilgisi["arı_sayısı"] > 1000:
    yazdır("✨ Kovan çok güçlü ve verimli!")
değilse:
    yazdır("⚠️ Kovana destek verilmesi gerekiyor.")

# 3. Dizi ve Aralık Döngüsü (Girinti Tabanlı)
yazdır("\n--- 1'den 5'e Petek Gözü Sayımı ---")
1 .. 5 arası her petek_gozu için:
    yazdır("Altıgen Hücre:", petek_gozu)

# 4. Sözlük Üzerinde Gezinme
yazdır("\n--- Kovan Kayıt Anahtarları ---")
kovan_bilgisi içinden her anahtar için:
    yazdır("•", anahtar, "=>", kovan_bilgisi[anahtar])
