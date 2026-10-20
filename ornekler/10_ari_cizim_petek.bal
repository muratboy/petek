# 🐝 Petek Dili - Arı Çizim Modülü ile Altıgen Petek Deseni (.bal)

yazdır("🐝 Arı Çizim Motoru Başlatılıyor...")
çizim_temizle()
renk("altın")

yazdır("🌸 6 Kanatlı Altın Petek Çiçeği Çiziliyor...")

# 6 yöne altıgen petek gözü çizerek petek çiçeği oluşturalım
1 .. 6 arası her yaprak için
    petek_çiz(40)
    sağa_dön(60)

# Ortadaki göbeği çizelim
renk("turuncu")
petek_çiz(20)

yazdır("\n--- Terminal Üzerinde Arı Çizim Önizlemesi ---")
ekrana_çiz()

svg_yolu = çizim_kaydet("ornekler/altin_petek.svg")
yazdır("\n🍯 Vektörel SVG Çizimi Başarıyla Kaydedildi:")
yazdır("Dosya:", svg_yolu)
yazdır("Tarayıcınızda veya görsel görüntüleyicide açabilirsiniz! ✨")
