# --------------------------------------------------
# Örnek 15: Türkçeye Özgü Yapılar
# Ekler, çok satırlı metin, bilimsel sayı, sözlük kurucu, olmazsa,
# çağrı sonu ekleri, ortaklık çağrısı (_daş) ve yapısal eşitlik
# --------------------------------------------------

yaz("--- 1. Metinde Türkçe ekler ---")
şehir = "Rize"
sıra = 3
çerçeve = 6
ürün = "şeker"
# :inci sıra, :şer üleştirme, :li nitelik, :siz yokluk eki; ünlü uyumu kendiliğinden
yaz("{sıra:inci} kovan {şehir:den} geldi; her kovana {çerçeve:şer} çerçeve kondu.")
yaz("{şehir:li} arıcının {ürün:siz} balı")

yaz("\n--- 2. Çok satırlı metin ---")
rapor = """Kovan raporu
  Şehir: {şehir}
  Sıra : {sıra:inci} kovan"""
yaz(rapor)

yaz("\n--- 3. Bilimsel gösterimle sayılar ---")
arı_sayısı = 4.5e4   # 45 bin arı
damla = 2.5e-3       # bir arının bir uçuşta taşıdığı nektar (kg)
yaz(arı_sayısı, damla, arı_sayısı * damla)

yaz("\n--- 4. Sözlük kurucu ve al() ---")
kovanlar = ["Kaçkar", "Uludağ", "Ilgaz"]
harf_sayısı = {ad: uzunluk(ad) her ad için kovanlar}
yaz(harf_sayısı)
kareler = {1 .. 4 arası her k için k: k * k}
yaz(kareler)
stok = {"çiçek": 24, "kestane": 12}
# Olmayan anahtarda hata yerine varsayılan değer
yaz(stok.al("çiçek", 0), stok.al("akasya", 0))

yaz("\n--- 5. Tek satırda hata ele alma: olmazsa ---")
yaz(sayı("42") olmazsa 0, sayı("bal") olmazsa 0)
yaz(metin(100 // 0) olmazsa h => "Hesaplanamadı: " + h)

işlev kavanoz_sayısı(kg_metni)
    kg = sayı(kg_metni) olmazsa döndür   # sayıya çevrilemezse işlevden boş döner
    döndür kg * 2

yaz(kavanoz_sayısı("12"), kavanoz_sayısı("bilinmiyor"))

yaz("\n--- 6. Çağrı sonu ekleri: )yip ve )unca ---")
# )yip: çağrıyı yapar, sonucu yerine alıcıyı (listeyi) döndürür
çerçeveler = [1, 2].ekle(3)yip.ekle(4)yip
yaz(çerçeveler)

işlev kovan_bul(no)
    no == 1 ise
        döndür "Kaçkar"
    döndür boş

işlev selamla(ad) = "Merhaba {ad}!"

# )unca: sonuç boş değilse işleyiciye verir, boşsa boş döner
yaz(kovan_bul(1)unca(selamla))
yaz(kovan_bul(9)unca(selamla) boşsa "Kovan bulunamadı")

yaz("\n--- 7. Ortaklık çağrısı: _daş ---")
kalıp Kovan:
    ad = ""
    bölge = ""
    bal = 0

k1 = Kovan("Kaçkar", "Karadeniz", 150)
k2 = Kovan("Uzungöl", "Karadeniz", 90)
k3 = Kovan("Uludağ", "Marmara", 40)
# bölge_daş: verilen kovanların hepsi aynı bölgede mi?
yaz(k1.bölge_daş(k2), k1.bölge_daş(k2, k3))
yaz(uzunluk_daş("bal", "arı", "kek"))

yaz("\n--- 8. Kalıplarda yapısal eşitlik ---")
# Aynı kalıptan, bütün alanları eşit iki örnek eşittir
yaz(Kovan("Ilgaz", "İç Anadolu", 60) == Kovan("Ilgaz", "İç Anadolu", 60))
yaz(k1 == k2)
