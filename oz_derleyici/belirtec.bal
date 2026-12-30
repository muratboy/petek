# kip: sistem
# Petek Öz-Sözcük Çözümleyici: Türkçe-Öncelikli Sistem Kipinde Tam Lexer

kullan "tur" olarak t

işlev rakam_mi(ch: karakter) mantık döndürür:
    döndür ch >= "0" ve ch <= "9"

işlev harf_mi(ch: karakter) mantık döndürür:
    eğer (ch >= "a" ve ch <= "z") veya (ch >= "A" ve ch <= "Z") veya ch == "_" ise:
        döndür doğru
    eğer ch == "ğ" veya ch == "ü" veya ch == "ş" veya ch == "ı" veya ch == "ö" veya ch == "ç" ise:
        döndür doğru
    eğer ch == "Ğ" veya ch == "Ü" veya ch == "Ş" veya ch == "İ" veya ch == "Ö" veya ch == "Ç" ise:
        döndür doğru
    eğer ch == "â" veya ch == "î" veya ch == "û" veya ch == "Â" veya ch == "Î" veya ch == "Û" ise:
        döndür doğru
    döndür yanlış

işlev tanimlayici_devam_mi(ch: karakter) mantık döndürür:
    döndür harf_mi(ch) veya rakam_mi(ch)

işlev sayı_oku(ks: kesit karakter, konum: değişir tam64, satir: tam32, sutun: değişir tam32) t.Belirtec döndürür:
    satir >= 1 olmalı "Satır numarası en az 1 olmalı"
    sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
    değişken n: tam64 = uzunluk(ks)
    değişken bas_sutun: tam32 = sutun
    değişken parca: metin = ""
    değişken ondalikli: mantık = yanlış

    iken konum < n:
        değişken ch: karakter = ks[uzaklık: konum]
        eğer rakam_mi(ch) ise:
            parca = parca + metin(ch)
            konum += 1
            sutun += 1
        değilse eğer ch == "_" ve konum + 1 < n ve rakam_mi(ks[uzaklık: konum + 1]) ise:
            # Rakam ayracı (1_000_000): iki rakam arasında, değere katılmaz
            konum += 1
            sutun += 1
        değilse eğer ch == "." ve değil ondalikli ve konum + 1 < n ve rakam_mi(ks[uzaklık: konum + 1]) ise:
            ondalikli = doğru
            parca = parca + "."
            konum += 1
            sutun += 1
        değilse:
            kır

    döndür t.Belirtec("SAYI", parca, satir, bas_sutun)

işlev kelime_oku(ks: kesit karakter, konum: değişir tam64, satir: tam32, sutun: değişir tam32) metin döndürür:
    satir >= 1 olmalı "Satır numarası en az 1 olmalı"
    sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
    değişken n: tam64 = uzunluk(ks)
    değişken parca: metin = ""

    iken konum < n ve tanimlayici_devam_mi(ks[uzaklık: konum]):
        parca = parca + metin(ks[uzaklık: konum])
        konum += 1
        sutun += 1

    döndür parca

işlev metin_oku(ks: kesit karakter, konum: değişir tam64, satir: değişir tam32, sutun: değişir tam32) Sonuç[t.Belirtec, metin] döndürür:
    satir >= 1 olmalı "Satır numarası en az 1 olmalı"
    sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
    değişken n: tam64 = uzunluk(ks)
    değişken bas_satir: tam32 = satir
    değişken bas_sutun: tam32 = sutun
    değişken tirnak: karakter = ks[uzaklık: konum]
    konum += 1
    sutun += 1

    değişken icerik: metin = ""
    değişken kacis: mantık = yanlış

    iken konum < n:
        değişken ch: karakter = ks[uzaklık: konum]
        konum += 1
        eğer ch == "\n" ise:
            satir += 1
            sutun = 1
        değilse eğer ch == "\t" ise:
            sutun += 4 - ((sutun - 1) % 4)
        değilse:
            sutun += 1

        eğer kacis ise:
            eğer ch == "n" ise:
                icerik = icerik + "\n"
            değilse eğer ch == "t" ise:
                icerik = icerik + "\t"
            değilse eğer ch == "r" ise:
                icerik = icerik + "\r"
            değilse eğer ch == "\\" ise:
                icerik = icerik + "\\"
            değilse eğer ch == "\"" ise:
                icerik = icerik + "\""
            değilse eğer ch == "'" ise:
                icerik = icerik + "'"
            değilse:
                icerik = icerik + metin(ch)
            kacis = yanlış
        değilse eğer ch == "\\" ise:
            kacis = doğru
        değilse eğer ch == tirnak ise:
            döndür t.Belirtec("METIN", icerik, bas_satir, bas_sutun)
        değilse:
            icerik = icerik + metin(ch)

    hata döndür "Kapatılmamış metin değişmezi (satır " + metin(bas_satir) + ", sütun " + metin(bas_sutun) + ")"

işlev ham_belirtecleri_coz(kaynak: metin) Sonuç[t.Belirtec dizisi, metin] döndürür:
    değişken k_dizi: karakter dizisi = karakterler(kaynak)
    değişken n: tam64 = uzunluk(k_dizi)
    değişken anahtarlar: sözlük[metin, metin] = t.anahtar_kelime_tablosu()
    değişken sonuc: t.Belirtec dizisi = []

    değişken konum: tam64 = 0
    değişken satir: tam32 = 1
    değişken sutun: tam32 = 1

    iken konum < n:
        satir >= 1 olmalı "Satır numarası en az 1 olmalı"
        sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
        değişken ch: karakter = k_dizi[uzaklık: konum]

        # Boşluklar (yeni satır hariç)
        eğer ch == " " veya ch == "\r" ise:
            konum += 1
            sutun += 1
            devam
        eğer ch == "\t" ise:
            konum += 1
            sutun += 4 - ((sutun - 1) % 4)
            devam

        # Tek satırlı yorum (# ...)
        eğer ch == "#" ise:
            iken konum < n ve k_dizi[uzaklık: konum] != "\n":
                konum += 1
                sutun += 1
            devam

        # Çok satırlı yorum (/* ... */)
        eğer ch == "/" ve konum + 1 < n ve k_dizi[uzaklık: konum + 1] == "*" ise:
            değişken y_satir: tam32 = satir
            değişken y_sutun: tam32 = sutun
            konum += 2
            sutun += 2
            değişken kapandi: mantık = yanlış
            iken konum < n:
                eğer k_dizi[uzaklık: konum] == "*" ve konum + 1 < n ve k_dizi[uzaklık: konum + 1] == "/" ise:
                    konum += 2
                    sutun += 2
                    kapandi = doğru
                    kır
                eğer k_dizi[uzaklık: konum] == "\n" ise:
                    satir += 1
                    sutun = 1
                değilse:
                    sutun += 1
                konum += 1
            eğer değil kapandi ise:
                hata döndür "Kapatılmamış çok satırlı yorum (satır " + metin(y_satir) + ", sütun " + metin(y_sutun) + ")"
            devam

        # Yeni satır
        eğer ch == "\n" ise:
            değişken ys_satir: tam32 = satir
            değişken ys_sutun: tam32 = sutun
            konum += 1
            satir += 1
            sutun = 1
            eğer uzunluk(sonuc) == 0 ise:
                ekle(sonuc, t.Belirtec("YENI_SATIR", "", ys_satir, ys_sutun))
            değilse:
                değişken son_b: t.Belirtec = sonuc[uzaklık: uzunluk(sonuc) - 1].kopya()
                eğer son_b.tur != "YENI_SATIR" ise:
                    ekle(sonuc, t.Belirtec("YENI_SATIR", "", ys_satir, ys_sutun))
            devam

        # Sayı (tam veya ondalık)
        eğer rakam_mi(ch) ise:
            değişken sb: t.Belirtec = sayı_oku(k_dizi, konum, satir, sutun)
            ekle(sonuc, sb.kopya())
            devam

        # Tanımlayıcı veya anahtar kelime (UTF-8 Türkçe harfler + '_')
        eğer harf_mi(ch) ise:
            değişken k_sutun: tam32 = sutun
            değişken ham_kelime: metin = kelime_oku(k_dizi, konum, satir, sutun)
            değişken kucuk_kelime: metin = t.turkce_kucuk(ham_kelime)
            değişken k_tur: metin = anahtarlar.al(kucuk_kelime) boşsa "TANIMLAYICI"
            ekle(sonuc, t.Belirtec(k_tur, ham_kelime, satir, k_sutun))
            devam

        # Metin ("..." veya '...')
        eğer ch == "\"" veya ch == "'" ise:
            değişken mb: t.Belirtec = metin_oku(k_dizi, konum, satir, sutun) olmazsa döndür
            ekle(sonuc, mb.kopya())
            devam

        değişken s_satir: tam32 = satir
        değişken s_sutun: tam32 = sutun
        değişken sonraki_var: mantık = konum + 1 < n

        # .. ve .
        eğer ch == "." ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "." ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("ARALIK", "..", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("NOKTA", ".", s_satir, s_sutun))
            devam

        # ==, =>, =
        eğer ch == "=" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("ESIT", "==", s_satir, s_sutun))
            değilse eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == ">" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("KISA_ISLEV", "=>", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("ATAMA", "=", s_satir, s_sutun))
            devam

        # !=, !
        eğer ch == "!" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("ESIT_DEGIL", "!=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("DEGIL", "!", s_satir, s_sutun))
            devam

        # <=, <
        eğer ch == "<" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("KUCUK_ESIT", "<=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("KUCUK", "<", s_satir, s_sutun))
            devam

        # >=, >
        eğer ch == ">" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("BUYUK_ESIT", ">=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("BUYUK", ">", s_satir, s_sutun))
            devam

        # +=, +
        eğer ch == "+" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("ARTI_ATAMA", "+=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("ARTI", "+", s_satir, s_sutun))
            devam

        # -=, ->, -
        eğer ch == "-" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("EKSI_ATAMA", "-=", s_satir, s_sutun))
            değilse eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == ">" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("OK", "->", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("EKSI", "-", s_satir, s_sutun))
            devam

        # **=, ** (üs), *=, *
        eğer ch == "*" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "*" ise:
                eğer konum + 2 < n ve k_dizi[uzaklık: konum + 2] == "=" ise:
                    konum += 3
                    sutun += 3
                    ekle(sonuc, t.Belirtec("US_ATAMA", "**=", s_satir, s_sutun))
                değilse:
                    konum += 2
                    sutun += 2
                    ekle(sonuc, t.Belirtec("US", "**", s_satir, s_sutun))
            değilse eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("CARPI_ATAMA", "*=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("CARPI", "*", s_satir, s_sutun))
            devam

        # //=, //, /=, /
        eğer ch == "/" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "/" ise:
                eğer konum + 2 < n ve k_dizi[uzaklık: konum + 2] == "=" ise:
                    konum += 3
                    sutun += 3
                    ekle(sonuc, t.Belirtec("TAM_BOLU_ATAMA", "//=", s_satir, s_sutun))
                değilse:
                    konum += 2
                    sutun += 2
                    ekle(sonuc, t.Belirtec("TAM_BOLU", "//", s_satir, s_sutun))
            değilse eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("BOLU_ATAMA", "/=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("BOLU", "/", s_satir, s_sutun))
            devam

        # %=, %
        eğer ch == "%" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == "=" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("MOD_ATAMA", "%=", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("MOD", "%", s_satir, s_sutun))
            devam

        # ^: üs işleci artık '**'
        eğer ch == "^" ise:
            hata döndür "'^' işleci kullanılmıyor; üs almak için '**' yaz (satır " + metin(s_satir) + ", sütun " + metin(s_sutun) + ")"

        # |>, |
        eğer ch == "|" ise:
            eğer sonraki_var ve k_dizi[uzaklık: konum + 1] == ">" ise:
                konum += 2
                sutun += 2
                ekle(sonuc, t.Belirtec("BORU", "|>", s_satir, s_sutun))
            değilse:
                konum += 1
                sutun += 1
                ekle(sonuc, t.Belirtec("BORU", "|", s_satir, s_sutun))
            devam

        # Tek karakterli ayraçlar ve noktalamalar
        eğer ch == "(" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SOL_PARANTEZ", "(", s_satir, s_sutun))
            devam
        eğer ch == ")" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SAG_PARANTEZ", ")", s_satir, s_sutun))
            devam
        eğer ch == "[" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SOL_KOSELI", "[", s_satir, s_sutun))
            devam
        eğer ch == "]" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SAG_KOSELI", "]", s_satir, s_sutun))
            devam
        eğer ch == "{" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SOL_SUSLU", "{", s_satir, s_sutun))
            devam
        eğer ch == "}" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("SAG_SUSLU", "}", s_satir, s_sutun))
            devam
        eğer ch == ":" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("IKI_NOKTA", ":", s_satir, s_sutun))
            devam
        eğer ch == "," ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("VIRGUL", ",", s_satir, s_sutun))
            devam
        eğer ch == ";" ise:
            konum += 1
            sutun += 1
            ekle(sonuc, t.Belirtec("YENI_SATIR", ";", s_satir, s_sutun))
            devam

        hata döndür "Tanınmayan karakter: '" + metin(ch) + "' (satır " + metin(s_satir) + ", sütun " + metin(s_sutun) + ")"

    ekle(sonuc, t.Belirtec("DOSYA_SONU", "", satir, sutun))
    döndür sonuc

işlev girintileri_isle(ham: kesit t.Belirtec) Sonuç[t.Belirtec dizisi, metin] döndürür:
    değişken sonuc: t.Belirtec dizisi = []
    değişken girinti_yigini: t.Yigin[tam32] = t.Yigin[tam32]()
    girinti_yigini.it(0)

    değişken parantez_derinligi: tam32 = 0
    değişken satir_baslangici: mantık = doğru
    değişken n: tam64 = uzunluk(ham)
    değişken i: tam64 = 0

    iken i < n:
        değişken b: t.Belirtec = ham[uzaklık: i].kopya()
        i += 1

        eğer b.tur == "YENI_SATIR" ise:
            eğer parantez_derinligi == 0 ise:
                ekle(sonuc, b.kopya())
                eğer b.deger != ";" ise:
                    satir_baslangici = doğru
            devam

        eğer b.tur == "DOSYA_SONU" ise:
            iken girinti_yigini.uzunluk() > 1:
                değişken kapatilan: tam32 = girinti_yigini.cek() boşsa 0
                kapatilan >= 0 olmalı "Girinti seviyesi negatif olamaz"
                ekle(sonuc, t.Belirtec("CIKINTI", "", b.satir, b.sutun))
            ekle(sonuc, b.kopya())
            kır

        eğer satir_baslangici ve parantez_derinligi == 0 ise:
            b.sutun >= 1 olmalı "Sütun numarası en az 1 olmalı"
            değişken mevcut_girinti: tam32 = b.sutun - 1
            değişken onceki_girinti: tam32 = girinti_yigini.tepe() boşsa 0

            eğer mevcut_girinti > onceki_girinti ise:
                girinti_yigini.it(mevcut_girinti)
                ekle(sonuc, t.Belirtec("GIRINTI", "", b.satir, b.sutun))
            değilse eğer mevcut_girinti < onceki_girinti ise:
                iken girinti_yigini.uzunluk() > 1 ve (girinti_yigini.tepe() boşsa 0) > mevcut_girinti:
                    değişken atilan: tam32 = girinti_yigini.cek() boşsa 0
                    atilan >= 0 olmalı "Girinti seviyesi negatif olamaz"
                    ekle(sonuc, t.Belirtec("CIKINTI", "", b.satir, b.sutun))
                değişken guncel_tepe: tam32 = girinti_yigini.tepe() boşsa 0
                eğer guncel_tepe != mevcut_girinti ise:
                    hata döndür "Hatalı girinti seviyesi (" + metin(mevcut_girinti) + " boşluk, satır " + metin(b.satir) + ")"
            satir_baslangici = yanlış

        eğer b.tur == "SOL_PARANTEZ" veya b.tur == "SOL_KOSELI" veya b.tur == "SOL_SUSLU" ise:
            parantez_derinligi += 1
        değilse eğer b.tur == "SAG_PARANTEZ" veya b.tur == "SAG_KOSELI" veya b.tur == "SAG_SUSLU" ise:
            eğer parantez_derinligi > 0 ise:
                parantez_derinligi -= 1

        ekle(sonuc, b.kopya())

    döndür sonuc

açık işlev cozumle(kaynak: metin) Sonuç[t.Belirtec dizisi, metin] döndürür:
    değişken ham: t.Belirtec dizisi = ham_belirtecleri_coz(kaynak) olmazsa döndür
    değişken sonuc: t.Belirtec dizisi = girintileri_isle(ham) olmazsa döndür
    döndür sonuc
