# --------------------------------------------------
# Petek Dili (.bal) Örnek: Girinti Tabanlı Bloklar ve Sözlük
# --------------------------------------------------

yaz("🐝 Petek Diline Hoş Geldiniz!")

# 1. Sözlük (Dictionary) Tanımlama
kovan_bilgisi = {
    "isim": "Altın Petek",
    "arı_sayısı": 1500,
    "bal_miktarı_kg": 42.5,
    "durum": "sağlıklı"
}

yaz("\n--- Kovan Bilgileri ---")
yaz("Kovan Adı:", kovan_bilgisi["isim"])
yaz("Arı Sayısı:", kovan_bilgisi["arı_sayısı"])
yaz("Bal Miktarı (kg):", kovan_bilgisi["bal_miktarı_kg"])

# Yeni anahtar ekleme ve güncelleme
kovan_bilgisi["arı_sayısı"] += 250
kovan_bilgisi["bölge"] = "Kaçkar Yaylası"

yaz("Güncel Arı Sayısı:", kovan_bilgisi["arı_sayısı"])
yaz("Kovan Alanı:", kovan_bilgisi["bölge"])

# 2. Girinti Tabanlı Koşul (Hiçbir 'son' kelimesi olmadan!)
yaz("\n--- Kovan Durumu Denetimi ---")
eğer kovan_bilgisi["arı_sayısı"] > 1000:
    yaz("✨ Kovan çok güçlü ve verimli!")
değilse:
    yaz("⚠️ Kovana destek verilmesi gerekiyor.")

# 3. Dizi ve Aralık Döngüsü (Girinti Tabanlı)
yaz("\n--- 1'den 5'e Petek Gözü Sayımı ---")
1 .. 5 arası her petek_gozu için:
    yaz("Altıgen Hücre:", petek_gozu)

# 4. Sözlük Üzerinde Gezinme
yaz("\n--- Kovan Kayıt Anahtarları ---")
kovan_bilgisi içinden her anahtar için:
    yaz("•", anahtar, "=>", kovan_bilgisi[anahtar])
