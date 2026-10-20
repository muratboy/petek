# 🐝 Petek Dili - Yeni Doğal Türkçe Sözdizimi Vitrini (.bal)

yazdır("=== 1. Metin İçi Değişken Gösterimi (String Interpolation) ===")
kovan_adı = "Kaçkar Arılığı"
arı_sayısı = 1250
bal_kg = 38.5

yazdır("Hoş geldiniz! {kovan_adı} kovanında {arı_sayısı} arı ile {bal_kg * 1.5} kg bal hedefleniyor.")

yazdır("\n=== 2. Anahtar-Değer İkili Döngüsü ===")
envanter = {
    "çiçek_balı": 24,
    "çam_balı": 18,
    "kestane_balı": 12,
    "propolis": 5
}

envanter içinden her bal_türü, kavanoz_sayısı için
    yazdır("🍯 {bal_türü}: {kavanoz_sayısı} kavanoz hazır.")

yazdır("\n=== 3. Doğal Türkçe 'içinde' Operatörü ===")
çiçekler = ["Ihlamur", "Lavanta", "Kekik", "Papatya"]

eğer "Lavanta" çiçekler içinde ise
    yazdır("🌸 Lavanta nektar sahası mevcut.")

eğer "Gül" çiçekler içinde değilse
    yazdır("🥀 Gül bu bölgede bulunmuyor.")

eğer "propolis" envanter içinde ise
    yazdır("🛡️ Kovan propolis rezervi güvende.")

yazdır("\n=== 4. Seçim ve Eşleme Yapısı (göre ... ise) ===")
hava_durumu = "güneşli"

hava_durumu değerine göre
    "yağmurlu" ise yazdır("🌧️ Hava yağmurlu, arılar kovan içinde dinleniyor.")
    "rüzgarlı" ise yazdır("💨 Hava rüzgarlı, uçuş mesafesi kısa tutuluyor.")
    "güneşli"  ise yazdır("☀️ Hava mükemmel! İşçi arılar bal toplamaya çıktı.")
    değilse        yazdır("☁️ Hava durumu izleniyor.")

yazdır("\n=== 5. Boru Hattı / Akış Operatörü (->) ===")
işlev üç_ile_çarp(x)
    döndür x * 3

işlev on_ekle(x)
    döndür x + 10

# 5 sayısı sırayla üç_ile_çarp'a, sonra on_ekle'ye, en son yazdır'a akar:
5 -> üç_ile_çarp -> on_ekle -> yazdır

yazdır("\n=== 6. Hata Yakalama (dene ... yakala / aksilik olursa) ===")
dene
    payda = 0
    oran = 100 / payda
yakala sorun
    yazdır("⚠️ Hata yakalandı (Program çökmedi): {sorun}")

dene
    bilgi = {"arı": "İşçi"}
    yazdır(bilgi["olmayan_anahtar"])
aksilik olursa aksilik
    yazdır("🐝 Bir aksilik tespit edildi: {aksilik}")

yazdır("\n✨ Tüm Petek özellikleri başarıyla çalıştı!")
