# 🐝 Petek Dili - Yeni Doğal Türkçe Sözdizimi Vitrini (.bal)

yaz("=== 1. Metin İçi Değişken Gösterimi (String Interpolation) ===")
kovan_adı = "Kaçkar Arılığı"
arı_sayısı = 1250
bal_kg = 38.5

yaz("Hoş geldiniz! {kovan_adı} kovanında {arı_sayısı} arı ile {bal_kg * 1.5} kg bal hedefleniyor.")

yaz("\n=== 2. Anahtar-Değer İkili Döngüsü ===")
envanter = {
    "çiçek_balı": 24,
    "çam_balı": 18,
    "kestane_balı": 12,
    "propolis": 5
}

envanter içinden her bal_türü, kavanoz_sayısı için
    yaz("🍯 {bal_türü}: {kavanoz_sayısı} kavanoz hazır.")

yaz("\n=== 3. Doğal Türkçe 'içinde' Operatörü ===")
çiçekler = ["Ihlamur", "Lavanta", "Kekik", "Papatya"]

"Lavanta" çiçekler içinde ise
    yaz("🌸 Lavanta nektar sahası mevcut.")

"Gül" çiçekler içinde değilse
    yaz("🥀 Gül bu bölgede bulunmuyor.")

"propolis" envanter içinde ise
    yaz("🛡️ Kovan propolis rezervi güvende.")

yaz("\n=== 4. Seçim ve Eşleme Yapısı (göre ... ise) ===")
hava_durumu = "güneşli"

hava_durumu değerine göre
    "yağmurlu" ise yaz("🌧️ Hava yağmurlu, arılar kovan içinde dinleniyor.")
    "rüzgarlı" ise yaz("💨 Hava rüzgarlı, uçuş mesafesi kısa tutuluyor.")
    "güneşli"  ise yaz("☀️ Hava mükemmel! İşçi arılar bal toplamaya çıktı.")
    değilse        yaz("☁️ Hava durumu izleniyor.")

yaz("\n=== 5. Boru Hattı / Akış Operatörü (->) ===")
işlev üç_ile_çarp(x)
    döndür x * 3

işlev on_ekle(x)
    döndür x + 10

# 5 sayısı sırayla üç_ile_çarp'a, sonra on_ekle'ye, en son yaz'a akar:
5 -> üç_ile_çarp -> on_ekle -> yaz

yaz("\n=== 6. Hata Yakalama (dene ... yakala / aksilik olursa) ===")
dene
    payda = 0
    oran = 100 / payda
yakala sorun
    yaz("⚠️ Hata yakalandı (Program çökmedi): {sorun}")

dene
    bilgi = {"arı": "İşçi"}
    yaz(bilgi["olmayan_anahtar"])
aksilik olursa aksilik
    yaz("🐝 Bir aksilik tespit edildi: {aksilik}")

yaz("\n✨ Tüm Petek özellikleri başarıyla çalıştı!")
