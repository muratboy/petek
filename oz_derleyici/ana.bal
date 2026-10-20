# kip: sistem
# Petek Kendi Kendini Barındırma Turnusolü: Çok Modüllü Öz-Sözcük Çözümleyici Sürücüsü

kullan "tur" olarak t
kullan "belirtec" olarak b

işlev belirtec_ozeti_yazdir(etiket: metin, kaynak: metin):
    değişken kip_adi: metin = t.kip_tespit_et(kaynak)
    değişken r = b.cozumle(kaynak)
    eğer r.hatalı_mı() ise:
        yazdır(etiket + "|kip=" + kip_adi + "|hata=" + r.hata_al())
        döndür
    değişken belirtecler: t.Belirtec dizisi = r olmazsa []
    değişken toplam: tam64 = uzunluk(belirtecler)
    değişken sayi_adeti: tam32 = 0
    değişken metin_adeti: tam32 = 0
    değişken aralik_adeti: tam32 = 0
    değişken girinti_adeti: tam32 = 0
    değişken cikinti_adeti: tam32 = 0
    değişken i: tam64 = 0
    iken i < toplam:
        değişken tok: t.Belirtec = belirtecler[uzaklık: i].kopya()
        eğer tok.tur == "SAYI" ise:
            sayi_adeti += 1
        değilse eğer tok.tur == "METIN" ise:
            metin_adeti += 1
        değilse eğer tok.tur == "ARALIK" ise:
            aralik_adeti += 1
        değilse eğer tok.tur == "GIRINTI" ise:
            girinti_adeti += 1
        değilse eğer tok.tur == "CIKINTI" ise:
            cikinti_adeti += 1
        i += 1
    yazdır(
        etiket
        + "|kip=" + kip_adi
        + "|toplam=" + metin(toplam)
        + "|sayi=" + metin(sayi_adeti)
        + "|metin=" + metin(metin_adeti)
        + "|aralik=" + metin(aralik_adeti)
        + "|girinti=" + metin(girinti_adeti)
        + "|cikinti=" + metin(cikinti_adeti)
    )
    değişken goster: tam64 = toplam < 8 ise toplam yoksa 8
    değişken j: tam64 = 0
    iken j < goster:
        değişken bt: t.Belirtec = belirtecler[uzaklık: j].kopya()
        yazdır("  " + bt.ozet())
        j += 1

Bölge() süresince bolge:
    değişken ornek_sistem: metin = "# kip: sistem\nkalıp Ölçüm:\n    değer: gerçek64 = 3.14\nson\nişlev topla_aralık(son_değer: tam32) tam32 döndürür:\n    değişken toplam: tam32 = 0\n    1 .. 5 arası her i için:\n        toplam += i\n    son\n    döndür toplam + son_değer\nson\nyazdır(\"şeker\\nkovan\", topla_aralık(42))\n"
    belirtec_ozeti_yazdir("SISTEM", ornek_sistem)

    değişken ornek_egitim: metin = "# Eğitim örneği\ndeğişken çiçek = 'arı'\n1 .. 10 arası her sayı için:\n    yazdır(çiçek, sayı)\nson\n"
    belirtec_ozeti_yazdir("EGITIM", ornek_egitim)

    değişken hatali_metin: metin = "# kip: sistem\ndeğişken ad: metin = \"kapanmamis\n"
    belirtec_ozeti_yazdir("HATA_METIN", hatali_metin)

    değişken hatali_girinti: metin = "# kip: sistem\neğer doğru ise:\n    yazdır(1)\n  yazdır(2)\nson\n"
    belirtec_ozeti_yazdir("HATA_GIRINTI", hatali_girinti)

    # Doğrudan olmazsa ile hata yakalama doğrulaması
    değişken bos_yedek: t.Belirtec dizisi = b.cozumle(hatali_metin) olmazsa []
    değişken hata_mesaji: metin = "yok"
    değişken yakalanan: t.Belirtec dizisi = b.cozumle(hatali_girinti) olmazsa e => [t.Belirtec("HATA_YAKALANDI", e, 1, 1)]
    eğer uzunluk(yakalanan) > 0 ise:
        hata_mesaji = yakalanan[uzaklık: 0].ozet()
    yazdır("OLMAZSA|yedek=" + metin(uzunluk(bos_yedek)) + "|yakalanan=" + hata_mesaji)
    yazdır("BOLGE|aktif=" + metin(bolge.aktif_mi()) + "|kullanildi=" + metin(bolge.kullanılan() > 0))
