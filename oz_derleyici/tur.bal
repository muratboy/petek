# kip: sistem
# Petek Öz-Sözcük Çözümleyici: Temel Türler, Genel Yığın ve Anahtar Kelime Tablosu

açık kalıp Belirtec:
    tur: metin = ""
    deger: metin = ""
    satir: tam32 = 1
    sutun: tam32 = 1

    işlev kur(tur: metin, deger: metin, satir: tam32, sutun: tam32):
        satir >= 1 olmalı "Satır numarası en az 1 olmalı"
        sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
        bu.tur = tur
        bu.deger = deger
        bu.satir = satir
        bu.sutun = sutun

    işlev ozet() metin döndürür:
        eğer bu.deger == "" ise:
            döndür bu.tur + "@" + metin(bu.satir) + ":" + metin(bu.sutun)
        döndür bu.tur + "(" + bu.deger + ")@" + metin(bu.satir) + ":" + metin(bu.sutun)

açık kalıp Yigin[T]:
    elemanlar: T dizisi = []

    işlev it(x: T):
        ekle(bu.elemanlar, x.kopya())

    işlev cek() belki T döndürür:
        eğer uzunluk(bu.elemanlar) == 0 ise:
            döndür boş
        döndür çıkar(bu.elemanlar)

    işlev tepe() belki T döndürür:
        eğer uzunluk(bu.elemanlar) == 0 ise:
            döndür boş
        döndür bu.elemanlar[uzaklık: uzunluk(bu.elemanlar) - 1].kopya()

    işlev uzunluk() tam64 döndürür:
        döndür uzunluk(bu.elemanlar)

açık işlev karakter_kucult(ch: karakter) karakter döndürür:
    eğer ch == "I" ise:
        döndür karakter("ı")
    eğer ch == "İ" ise:
        döndür karakter("i")
    eğer ch == "Ğ" ise:
        döndür karakter("ğ")
    eğer ch == "Ü" ise:
        döndür karakter("ü")
    eğer ch == "Ş" ise:
        döndür karakter("ş")
    eğer ch == "Ö" ise:
        döndür karakter("ö")
    eğer ch == "Ç" ise:
        döndür karakter("ç")
    eğer ch == "Â" ise:
        döndür karakter("â")
    eğer ch == "Î" ise:
        döndür karakter("î")
    eğer ch == "Û" ise:
        döndür karakter("û")
    eğer ch >= "A" ve ch <= "Z" ise:
        döndür karakter(doğal32(ch) + 32)
    döndür ch

açık işlev turkce_kucuk(girdi_metin: metin) metin döndürür:
    değişken ks: karakter dizisi = karakterler(girdi_metin)
    değişken n: tam64 = uzunluk(ks)
    değişken cikti: metin = ""
    değişken i: tam64 = 0
    iken i < n:
        değişken k: karakter = karakter_kucult(ks[uzaklık: i])
        cikti = cikti + metin(k)
        i += 1
    döndür cikti

açık işlev anahtar_kelime_tablosu() sözlük[metin, metin] döndürür:
    değişken tablo: sözlük[metin, metin] = {
        "değişken": "DEGISKEN",
        "degisken": "DEGISKEN",
        "sabit": "SABIT",
        "işlev": "ISLEV",
        "islev": "ISLEV",
        "eğer": "EGER",
        "eger": "EGER",
        "ise": "ISE",
        "değilse": "DEGILSE",
        "degilse": "DEGILSE",
        "yoksa": "DEGILSE",
        "boşsa": "BOSSA",
        "bossa": "BOSSA",
        "iken": "IKEN",
        "her": "HER",
        "için": "ICIN",
        "icin": "ICIN",
        "arası": "ARASI",
        "arasi": "ARASI",
        "arasında": "ARASI",
        "arasinda": "ARASI",
        "döndür": "DONDUR",
        "dondur": "DONDUR",
        "kır": "KIR",
        "kir": "KIR",
        "devam": "DEVAM",
        "kalıp": "KALIP",
        "kalip": "KALIP",
        "kullan": "KULLAN",
        "olarak": "OLARAK",
        "doğru": "DOGRU",
        "dogru": "DOGRU",
        "yanlış": "YANLIS",
        "yanlis": "YANLIS",
        "boş": "BOS",
        "bos": "BOS",
        "yok": "BOS",
        "ve": "VE",
        "veya": "VEYA",
        "değil": "DEGIL",
        "degil": "DEGIL",
        "içinde": "ICINDE",
        "icinde": "ICINDE",
        "içinden": "ICINDEN",
        "icinden": "ICINDEN",
        "hata": "HATA",
        "olmalı": "OLMALI",
        "olmali": "OLMALI",
        "olmazsa": "OLMAZSA",
        "süresince": "SURESINCE",
        "suresince": "SURESINCE",
        "açık": "ACIK",
        "acik": "ACIK",
        "sıkışık": "SIKISIK",
        "sikisik": "SIKISIK",
        "son": "SON",
        "bu": "BU",
        "kendisi": "KENDISI",
        "kez": "KEZ",
        "tekrarla": "TEKRARLA",
        "sürekli": "SUREKLI",
        "surekli": "SUREKLI",
        "olana": "OLANA",
        "kadar": "KADAR",
        "adım": "ADIM",
        "adim": "ADIM",
        "döngü": "DONGU",
        "dongu": "DONGU",
        "yap": "YAP",
        "seç": "SEC",
        "sec": "SEC",
        "durum": "DURUM",
        "dene": "DENE",
        "yakala": "YAKALA"
    }
    döndür tablo

işlev kip_harf_mi(ch: karakter) mantık döndürür:
    eğer (ch >= "a" ve ch <= "z") veya (ch >= "A" ve ch <= "Z") ise:
        döndür doğru
    eğer ch == "ğ" veya ch == "ü" veya ch == "ş" veya ch == "ı" veya ch == "ö" veya ch == "ç" ise:
        döndür doğru
    eğer ch == "Ğ" veya ch == "Ü" veya ch == "Ş" veya ch == "İ" veya ch == "Ö" veya ch == "Ç" ise:
        döndür doğru
    döndür yanlış

açık işlev kip_tespit_et(kaynak: metin) metin döndürür:
    değişken ks: karakter dizisi = karakterler(kaynak)
    değişken n: tam64 = uzunluk(ks)
    değişken i: tam64 = 0

    iken i < n:
        iken i < n ve (ks[uzaklık: i] == " " veya ks[uzaklık: i] == "\t" veya ks[uzaklık: i] == "\r"):
            i += 1
        eğer i >= n ise:
            kır
        eğer ks[uzaklık: i] == "\n" ise:
            i += 1
            devam
        eğer ks[uzaklık: i] != "#" ise:
            kır

        i += 1
        iken i < n ve (ks[uzaklık: i] == " " veya ks[uzaklık: i] == "\t"):
            i += 1

        değişken anahtar: metin = ""
        iken i < n ve kip_harf_mi(ks[uzaklık: i]):
            anahtar = anahtar + metin(karakter_kucult(ks[uzaklık: i]))
            i += 1

        iken i < n ve (ks[uzaklık: i] == " " veya ks[uzaklık: i] == "\t"):
            i += 1

        eğer anahtar == "kip" ve i < n ve ks[uzaklık: i] == ":" ise:
            i += 1
            iken i < n ve (ks[uzaklık: i] == " " veya ks[uzaklık: i] == "\t"):
                i += 1
            değişken deger: metin = ""
            iken i < n ve kip_harf_mi(ks[uzaklık: i]):
                deger = deger + metin(karakter_kucult(ks[uzaklık: i]))
                i += 1
            eğer deger == "sistem" ise:
                döndür "sistem"
            eğer deger == "eğitim" veya deger == "egitim" ise:
                döndür "eğitim"

        iken i < n ve ks[uzaklık: i] != "\n":
            i += 1
        eğer i < n ise:
            i += 1

    döndür "eğitim"
