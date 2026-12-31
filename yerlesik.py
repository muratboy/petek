"""
Petek Programlama Dili - Dahili (Yerleşik) Fonksiyonlar ve Yardımcılar
"""

import sys
import os
import re
import errno
import functools

if "petek" not in sys.modules:
    import importlib.util
    _dizin = os.path.dirname(os.path.abspath(__file__))
    _init = os.path.join(_dizin, "__init__.py")
    if os.path.exists(_init):
        _spec = importlib.util.spec_from_file_location("petek", _init, submodule_search_locations=[_dizin])
        if _spec and _spec.loader:
            _mod = importlib.util.module_from_spec(_spec)
            sys.modules["petek"] = _mod
            _spec.loader.exec_module(_mod)

import time
import datetime
import json
import csv
import io
import math
import random
import shutil
import stat
import threading
import types
from decimal import Decimal, Context, ROUND_HALF_UP, InvalidOperation
from petek.calisma import (
    turkce_tur_adi, tamsayiya_donustur, sayi_metinlestir, metne, deger_metinlestir,
    deger_temsil, TURKCE_ALFABE, sira_anahtari, SiraCifti, sayi_mi_kontrol, sayi_beklenir,
    AriGorevi, PetekKuyrugu, GUVENLI_MODDA_KAPALI, dogru_mu, islem,
    sayiyi_yaziya_cevir, yazidan_sayiya_cevir,
    egitim_bit_ve, egitim_bit_veya, egitim_bit_ozel_veya, egitim_bit_degil,
    egitim_sola_kaydir, egitim_saga_kaydir, tam_argumanlar, SistemSonuc, icinde, Kume, gez, _kesir_ondalik, ekrana_yaz, hataya_yaz,
    esit_mi, dizide_bul, yapi_mi, TEMEL_TURLER, arinin_isi, dinlen
)
from fractions import Fraction
from petek.hata import (
    CalismaZamaniHatasi, DogrulamaHatasi, dosya_hatasi, istisna_turkce, ic_hata_isaretle, ilk_harf_kucuk, json_hatasi_turkce,
    JSON_SAYISIZ_ILETISI, JSON_VEKIL_ILETISI,
)
from petek.belirtec import turkce_kucuk, ascii_katla
from petek import cizim

_VARSAYILAN_YOK = object()
# İsteğe bağlı parametrenin 'verilmedi' işareti: 'boş'un da anlamlı bir argüman olduğu yerleşiklerde varsayılan değer
_VERILMEDI = object()

# Yerleşik işlevlerin parametre adları ve varsayılan değerleri tablosu
# (param_adi, varsayilan_deger). Eğer varsayılan değer yoksa _VARSAYILAN_YOK kullanılır.
_TEMEL_YERLESIK_PARAMETRELERI = {
    "sırala": [("dizi", _VARSAYILAN_YOK), ("anahtar", None), ("ters", None)],
    "aralık": [("başlangıç", _VARSAYILAN_YOK), ("bitiş", _VARSAYILAN_YOK), ("adım", 1)],
    "json_metin": [("değer", _VARSAYILAN_YOK), ("girinti", None)],
    "böl": [("metin", _VARSAYILAN_YOK), ("ayraç", None)],
    "birleştir": [("dizi", _VARSAYILAN_YOK), ("ayraç", "")],
    "yuvarla": [("sayı", _VARSAYILAN_YOK), ("basamak", 0)],
    "biçimle": [("değer", _VARSAYILAN_YOK), ("basamak", None), ("genişlik", 0), ("hizala", None)],
    "küme": [("kaynak", None)],
    "birleşim": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "kesişim": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "fark": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "alt_küme_mi": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "küme_mi": [("değer", _VARSAYILAN_YOK)],
    "kesir": [("pay", _VARSAYILAN_YOK), ("payda", None)],
    "pay": [("sayı", _VARSAYILAN_YOK)],
    "payda": [("sayı", _VARSAYILAN_YOK)],
    "kesir_mi": [("değer", _VARSAYILAN_YOK)],
    "csv_oku": [("yol", _VARSAYILAN_YOK), ("ayraç", None)],
    "csv_çöz": [("metin", _VARSAYILAN_YOK), ("ayraç", None)],
    "grafik_çiz": [("veri", _VARSAYILAN_YOK), ("genişlik", 40), ("başlık", None)],
    "çıkar": [("koleksiyon", _VARSAYILAN_YOK), ("sıra", -1)],
    "sil": [("koleksiyon", _VARSAYILAN_YOK), ("sıra", -1)],
    "al": [("sözlük", _VARSAYILAN_YOK), ("anahtar", _VARSAYILAN_YOK), ("varsayılan", None)],
    "rastgele": [("alt", _VARSAYILAN_YOK), ("üst", _VARSAYILAN_YOK)],
    "sayı_oku": [("mesaj", "")],
    "doğrula": [("koşul", _VARSAYILAN_YOK), ("mesaj", None)],
    "sayı_yaz": [("sayı", _VARSAYILAN_YOK)],
    "sayı_okunuşu": [("sayı", _VARSAYILAN_YOK)],
    "yazıdan_sayı": [("metin", _VARSAYILAN_YOK)],
    "çift_mi": [("sayı", _VARSAYILAN_YOK)],
    "tek_mi": [("sayı", _VARSAYILAN_YOK)],
    "asal_mı": [("sayı", _VARSAYILAN_YOK)],
    "pozitif_mi": [("sayı", _VARSAYILAN_YOK)],
    "negatif_mi": [("sayı", _VARSAYILAN_YOK)],
    "tam_mı": [("değer", _VARSAYILAN_YOK)],
    "boş_mu": [("değer", _VARSAYILAN_YOK)],
    "sayı_mı": [("değer", _VARSAYILAN_YOK)],
    "metin_mi": [("değer", _VARSAYILAN_YOK)],
    "dizi_mi": [("değer", _VARSAYILAN_YOK)],
    "sözlük_mü": [("değer", _VARSAYILAN_YOK)],
    "mantık_mı": [("değer", _VARSAYILAN_YOK)],
    "toplam": [("dizi", _VARSAYILAN_YOK), ("başlangıç", 0)],
    "çarpım": [("dizi", _VARSAYILAN_YOK), ("başlangıç", 1)],
    "ortalama": [("dizi", _VARSAYILAN_YOK)],
    "en_büyük": [("dizi", _VARSAYILAN_YOK), ("anahtar", None)],
    "en_küçük": [("dizi", _VARSAYILAN_YOK), ("anahtar", None)],
    "tekil": [("dizi", _VARSAYILAN_YOK)],
    "say": [("dizi", _VARSAYILAN_YOK), ("ölçüt", _VERILMEDI)],
    "grupla": [("dizi", _VARSAYILAN_YOK), ("anahtar", _VARSAYILAN_YOK)],
    "hepsi_mi": [("dizi", _VARSAYILAN_YOK), ("ölçüt", None)],
    "herhangi_mi": [("dizi", _VARSAYILAN_YOK), ("ölçüt", None)],
    "ekle": [("dizi", _VARSAYILAN_YOK), ("eleman", _VARSAYILAN_YOK)],
    "ekli": [("dizi", _VARSAYILAN_YOK), ("eleman", _VARSAYILAN_YOK)],
    "sıralan": [("dizi", _VARSAYILAN_YOK), ("anahtar", None), ("ters", None)],
    "eşle": [("koleksiyon", _VARSAYILAN_YOK), ("işlev", _VARSAYILAN_YOK)],
    "süz": [("koleksiyon", _VARSAYILAN_YOK), ("işlev", _VARSAYILAN_YOK)],
    "ters": [("koleksiyon", _VARSAYILAN_YOK)],
    "petek_kuyruğu": [("kapasite", 0)],
    "sözlük": [],
    "terslen": [("dizi", _VARSAYILAN_YOK)],
    "süzül": [("dizi", _VARSAYILAN_YOK), ("işlev", _VARSAYILAN_YOK)],
    "tekilleş": [("dizi", _VARSAYILAN_YOK)],
    "temizlen": [("koleksiyon", _VARSAYILAN_YOK)],
    "uzunluk": [("koleksiyon", _VARSAYILAN_YOK)],
    "tam": [("değer", _VARSAYILAN_YOK)],
    "sayı": [("değer", _VARSAYILAN_YOK)],
    "metin": [("değer", _VARSAYILAN_YOK)],
    "mantık": [("değer", _VARSAYILAN_YOK)],
    "tür": [("değer", _VARSAYILAN_YOK)],
    "mutlak": [("sayı", _VARSAYILAN_YOK)],
    "karekök": [("sayı", _VARSAYILAN_YOK)],
    "sinüs": [("açı", _VARSAYILAN_YOK)],
    "kosinüs": [("açı", _VARSAYILAN_YOK)],
    "tanjant": [("açı", _VARSAYILAN_YOK)],
    "arksinüs": [("sayı", _VARSAYILAN_YOK)],
    "arkkosinüs": [("sayı", _VARSAYILAN_YOK)],
    "arktanjant": [("dikey", _VARSAYILAN_YOK), ("yatay", 1)],
    "ln": [("sayı", _VARSAYILAN_YOK)],
    "logaritma": [("sayı", _VARSAYILAN_YOK), ("taban", 10)],
    "üstel": [("üs", _VARSAYILAN_YOK)],
    "taban": [("sayı", _VARSAYILAN_YOK)],
    "tavan": [("sayı", _VARSAYILAN_YOK)],
    "küçük_harf": [("metin", _VARSAYILAN_YOK)],
    "büyük_harf": [("metin", _VARSAYILAN_YOK)],
    "kırp": [("metin", _VARSAYILAN_YOK)],
    "değiştir": [("metin", _VARSAYILAN_YOK), ("eski", _VARSAYILAN_YOK), ("yeni", _VARSAYILAN_YOK)],
    "başlar_mı": [("metin", _VARSAYILAN_YOK), ("önek", _VARSAYILAN_YOK)],
    "biter_mi": [("metin", _VARSAYILAN_YOK), ("sonek", _VARSAYILAN_YOK)],
    "içerir_mi": [("metin", _VARSAYILAN_YOK), ("parça", _VARSAYILAN_YOK)],
    "bul": [("koleksiyon", _VARSAYILAN_YOK), ("aranan", _VARSAYILAN_YOK), ("başlangıç", 0)],
    "petek_oku": [("yol", _VARSAYILAN_YOK)],
    "petek_yaz": [("yol", _VARSAYILAN_YOK), ("içerik", _VARSAYILAN_YOK)],
    "dosya_oku": [("yol", _VARSAYILAN_YOK)],
    "dosya_yaz": [("yol", _VARSAYILAN_YOK), ("içerik", _VARSAYILAN_YOK)],
    "dosya_ekle": [("yol", _VARSAYILAN_YOK), ("içerik", _VARSAYILAN_YOK)],
    "dosya_var_mı": [("yol", _VARSAYILAN_YOK)],
    "dosya_sil": [("yol", _VARSAYILAN_YOK)],
    "dosya_bayt_oku": [("yol", _VARSAYILAN_YOK), ("başlangıç", 0), ("adet", None)],
    "dosya_bayt_yaz": [("yol", _VARSAYILAN_YOK), ("baytlar", _VARSAYILAN_YOK)],
    "bayttan_metin": [("baytlar", _VARSAYILAN_YOK)],
    "klasör_listele": [("yol", ".")],
    "klasör_oluştur": [("yol", _VARSAYILAN_YOK)],
    "dosya_bilgisi": [("yol", _VARSAYILAN_YOK)],
    "dosya_kopyala": [("kaynak", _VARSAYILAN_YOK), ("hedef", _VARSAYILAN_YOK)],
    "dosya_taşı": [("kaynak", _VARSAYILAN_YOK), ("hedef", _VARSAYILAN_YOK)],
    "sembolik_bağ_oluştur": [("hedef", _VARSAYILAN_YOK), ("yol", _VARSAYILAN_YOK)],
    "sembolik_bağ_oku": [("yol", _VARSAYILAN_YOK)],
    "argümanlar": [],
    "ortam_al": [("ad", _VARSAYILAN_YOK), ("varsayılan", None)],
    "çıkış": [("kod", 0)],
    "komut_çalıştır": [("komut", _VARSAYILAN_YOK), ("zaman_aşımı", None), ("girdi", None)],
    "süreç_başlat": [("komut", _VARSAYILAN_YOK)],
    "süreç_yaz": [("no", _VARSAYILAN_YOK), ("satır", _VARSAYILAN_YOK)],
    "süreç_oku": [("no", _VARSAYILAN_YOK), ("zaman_aşımı", None)],
    "süreç_girdiyi_kapat": [("no", _VARSAYILAN_YOK)],
    "süreç_bitir": [("no", _VARSAYILAN_YOK), ("süre", None)],
    "http_dinle": [("kapı", 0)],
    "http_bekle": [("kapı", _VARSAYILAN_YOK), ("süre", None)],
    "http_başlık": [("no", _VARSAYILAN_YOK), ("ad", _VARSAYILAN_YOK)],
    "http_gövde": [("no", _VARSAYILAN_YOK)],
    "http_yanıt_başlığı": [("no", _VARSAYILAN_YOK), ("ad", _VARSAYILAN_YOK), ("değer", _VARSAYILAN_YOK)],
    "http_yanıtla": [("no", _VARSAYILAN_YOK), ("kod", _VARSAYILAN_YOK), ("içerik", ""), ("tür", "txt")],
    "http_dosya_gönder": [("no", _VARSAYILAN_YOK), ("yol", _VARSAYILAN_YOK), ("tür", None)],
    "http_kapat": [("kapı", _VARSAYILAN_YOK)],
    "json_çöz": [("metin", _VARSAYILAN_YOK)],
    "bekle": [("saniye", _VARSAYILAN_YOK)],
    "hata_fırlat": [("mesaj", _VARSAYILAN_YOK)],
    "bayt_sayısı": [("metin", _VARSAYILAN_YOK)],
    "baytlar": [("metin", _VARSAYILAN_YOK)],
    "karakter_sayısı": [("metin", _VARSAYILAN_YOK)],
    "karakterler": [("metin", _VARSAYILAN_YOK)],
    "yakın_mı": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK), ("tolerans", Decimal("0.000000001"))],
    "kes_böl": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "kes_kalan": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "bit_ve": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "bit_veya": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "bit_özel_veya": [("a", _VARSAYILAN_YOK), ("b", _VARSAYILAN_YOK)],
    "bit_değil": [("a", _VARSAYILAN_YOK)],
    "sola_kaydır": [("a", _VARSAYILAN_YOK), ("n", _VARSAYILAN_YOK)],
    "sağa_kaydır": [("a", _VARSAYILAN_YOK), ("n", _VARSAYILAN_YOK)],
    "kopya": [("değer", _VARSAYILAN_YOK)],
    "hatalı_mı": [("sonuç", _VARSAYILAN_YOK)],
    "hata_al": [("sonuç", _VARSAYILAN_YOK)],
    "değer_al": [("değer", _VARSAYILAN_YOK)],
    "oku": [("ileti", "")],
    "girdi": [("ileti", "")],
    "anahtarlar": [("sözlük", _VARSAYILAN_YOK)],
    "değerler": [("sözlük", _VARSAYILAN_YOK)],
    "ek": [("değer", _VARSAYILAN_YOK), ("ek", _VARSAYILAN_YOK)],
    "zaman": [],
    "tarih": [],
    "zaman_damgası": [],
    # Arı çizimi
    "ileri": [("adım", 50)],
    "geri": [("adım", 50)],
    "sağa_dön": [("derece", 60)],
    "sola_dön": [("derece", 60)],
    "petek_çiz": [("kenar", 40)],
    "renk": [("ad", _VARSAYILAN_YOK)],
    "kalem_kaldır": [],
    "kalem_indir": [],
    "git": [("x", _VARSAYILAN_YOK), ("y", _VARSAYILAN_YOK)],
    "konum": [],
    "açı": [],
    "çizim_kaydet": [("dosya", "petek.svg")],
    "ekrana_çiz": [("genişlik", 45), ("yükseklik", 18)],
    "çizim_temizle": [],
    "çizim_svg": [],
}

_TEMEL_YERLESIK_DONUS_TURLERI = {
    "uzunluk": "tam",
    "tam": "tam",
    "sayı": "sayı",
    "yuvarla": "sayı",
    "biçimle": "metin",
    "küme": "küme",
    "birleşim": "küme",
    "kesişim": "küme",
    "fark": "küme",
    "alt_küme_mi": "mantık",
    "küme_mi": "mantık",
    "pay": "tam",
    "payda": "tam",
    "kesir_mi": "mantık",
    "csv_oku": "dizi",
    "csv_çöz": "dizi",
    "grafik_çiz": "boş",
    "mutlak": "sayı",
    "bayt_sayısı": "tam",
    "baytlar": "dizi",
    "karakter_sayısı": "tam",
    "karakterler": "dizi",
    "yakın_mı": "mantık",
    "kes_böl": "tam",
    "kes_kalan": "tam",
    "bit_ve": "tam",
    "bit_veya": "tam",
    "bit_özel_veya": "tam",
    "bit_değil": "tam",
    "sola_kaydır": "tam",
    "sağa_kaydır": "tam",
    "zaman": "metin",
    "tarih": "metin",
    "zaman_damgası": "sayı",
    "karekök": "sayı",
    "sinüs": "sayı",
    "kosinüs": "sayı",
    "tanjant": "sayı",
    "arksinüs": "sayı",
    "arkkosinüs": "sayı",
    "arktanjant": "sayı",
    "ln": "sayı",
    "logaritma": "sayı",
    "üstel": "sayı",
    "taban": "tam",
    "tavan": "tam",
    "say": "tam",
    "rastgele": "tam",
    "yazıdan_sayı": "tam",
    "mantık": "mantık",
    "çift_mi": "mantık",
    "tek_mi": "mantık",
    "asal_mı": "mantık",
    "pozitif_mi": "mantık",
    "negatif_mi": "mantık",
    "tam_mı": "mantık",
    "boş_mu": "mantık",
    "sayı_mı": "mantık",
    "metin_mi": "mantık",
    "dizi_mi": "mantık",
    "sözlük_mü": "mantık",
    "mantık_mı": "mantık",
    "hepsi_mi": "mantık",
    "herhangi_mi": "mantık",
    "başlar_mı": "mantık",
    "biter_mi": "mantık",
    "içerir_mi": "mantık",
    "bul": "herhangi",
    "dosya_var_mı": "mantık",
    "dosya_bayt_oku": "dizi",
    "dosya_bayt_yaz": "mantık",
    "bayttan_metin": "metin",
    "klasör_listele": "dizi",
    "klasör_oluştur": "mantık",
    "dosya_bilgisi": "sözlük",
    "dosya_kopyala": "mantık",
    "dosya_taşı": "mantık",
    "sembolik_bağ_oluştur": "mantık",
    "sembolik_bağ_oku": "herhangi",
    "dosya_yaz": "mantık",
    "petek_yaz": "mantık",
    "dosya_ekle": "mantık",
    "dosya_sil": "mantık",
    "argümanlar": "dizi",
    "ortam_al": "herhangi",
    "çıkış": "boş",
    "hata_yaz": "boş",
    "bekle": "boş",
    "doğrula": "boş",
    "temizle": "boş",
    "komut_çalıştır": "sözlük",
    "süreç_başlat": "sayı",
    "süreç_yaz": "boş",
    "süreç_oku": "herhangi",
    "süreç_girdiyi_kapat": "boş",
    "süreç_bitir": "sayı",
    "http_dinle": "sayı",
    "http_bekle": "herhangi",
    "http_başlık": "herhangi",
    "http_gövde": "dizi",
    "http_yanıt_başlığı": "boş",
    "http_yanıtla": "boş",
    "http_dosya_gönder": "mantık",
    "http_kapat": "mantık",
    "metin": "metin",
    "tür": "metin",
    "büyük_harf": "metin",
    "küçük_harf": "metin",
    "kırp": "metin",
    "değiştir": "metin",
    "birleştir": "metin",
    "ek": "metin",
    "json_metin": "metin",
    "sayı_yaz": "metin",
    "sayı_okunuşu": "metin",
    "oku": "metin",
    "girdi": "metin",
    "sayı_oku": "sayı",
    "dosya_oku": "metin",
    "petek_oku": "metin",
    "dizi": "dizi",
    "liste": "dizi",
    "aralık": "dizi",
    "böl": "dizi",
    "sırala": "dizi",
    "sıralan": "dizi",
    "tersle": "dizi",
    "terslen": "dizi",
    "tekil": "dizi",
    "tekilleş": "dizi",
    "ekli": "dizi",
    "eşle": "dizi",
    "süz": "dizi",
    "süzül": "dizi",
    "anahtarlar": "dizi",
    "değerler": "dizi",
    "kesir": "kesir",
    "sözlük": "sözlük",
    "grupla": "sözlük",
    "arı_başlat": "arı_görevi",
    "petek_kuyruğu": "petek_kuyruğu",
    "petek": "petek_kuyruğu",
    "ileri": "dizi",
    "geri": "dizi",
    "git": "dizi",
    "konum": "dizi",
    "petek_çiz": "dizi",
    "açı": "sayı",
    "sağa_dön": "sayı",
    "sola_dön": "sayı",
    "renk": "metin",
    "kalem_kaldır": "mantık",
    "kalem_indir": "mantık",
    "çizim_kaydet": "metin",
    "çizim_svg": "metin",
    "çizim_temizle": "boş",
    "ekrana_çiz": "boş",
    "yaz": "boş",
    "yazdır": "boş",
    "kopya": "herhangi",
    "al": "herhangi",
    "hatalı_mı": "mantık",
    "hata_al": "herhangi",
    "değer_al": "herhangi",
}

YERLESIK_DONUS_TURLERI = {}
for _k, _tur in _TEMEL_YERLESIK_DONUS_TURLERI.items():
    YERLESIK_DONUS_TURLERI[_k] = _tur
    YERLESIK_DONUS_TURLERI[ascii_katla(_k)] = _tur

YERLESIK_PARAMETRELERI = {}
for _k, _v in _TEMEL_YERLESIK_PARAMETRELERI.items():
    YERLESIK_PARAMETRELERI[_k] = _v
    YERLESIK_PARAMETRELERI[ascii_katla(_k)] = _v

# Aynı işleve bağlı eş adlar -> belgelerdeki ana ad (YERLESIKLER.md). Çağrıdaki ad işlevin adlarından biri değilse
# (ör. f = sil; f(...)) iletiler ana adı gösterir.
_YERLESIK_ES_ADLARI = {
    "sil": "çıkar",
    "sayı_yaz": "sayı_okunuşu",
    "petek_oku": "dosya_oku",
    "petek_yaz": "dosya_yaz",
}


def turkce_buyuk(metin):
    """Türkçe küçük/büyük harf dönüşümünü doğru yapar (i -> İ, ı -> I)."""
    donusum = {'i': 'İ', 'ı': 'I'}
    return ''.join(donusum.get(c, c.upper()) for c in metin)


def _metin_argumani_denetle(metin, islev_adi):
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'{islev_adi}' bir metin bekliyor, {turkce_tur_adi(metin)} verildi.",
            ipucu=f"'{islev_adi}(metin)' şeklinde kullan."
        )


def yerlesik_buyuk_harf(metin):
    """büyük_harf(metin): Türkçe kurala göre büyük harfe çevirir."""
    _metin_argumani_denetle(metin, "büyük_harf")
    return turkce_buyuk(metin)


def yerlesik_kucuk_harf(metin):
    """küçük_harf(metin): Türkçe kurala göre küçük harfe çevirir."""
    _metin_argumani_denetle(metin, "küçük_harf")
    return turkce_kucuk(metin)


# -------------------------------------------------------------
# Dahili Fonksiyon Uygulamaları
# -------------------------------------------------------------

def _kopya_kabi(deger, memo, bekleyen):
    """Değerin kopyası. Dizi, sözlük ve nesnede yeni, boş kap: içi doldurulmak üzere bekleyene eklenir."""
    kimlik = id(deger)
    if kimlik in memo:
        return memo[kimlik]
    if isinstance(deger, list):
        yeni = []
    elif isinstance(deger, dict):
        yeni = {}
    elif deger is None or isinstance(deger, (int, float, Decimal, str)):
        return deger
    elif isinstance(deger, SistemSonuc):
        yeni = SistemSonuc(deger.basarili, None, None)
    elif hasattr(deger, "kalip") and hasattr(deger, "nitelikler"):
        yeni = deger.__class__(deger.kalip)
    elif isinstance(deger, Kume):  # elemanlar değişmezdir
        yeni = memo[kimlik] = Kume(deger.ogeler)
        return yeni
    elif callable(deger):
        return deger
    else:
        import copy
        return copy.deepcopy(deger, memo)
    memo[kimlik] = yeni
    bekleyen.append((deger, yeni))
    return yeni


def yerlesik_kopya(deger):
    """Her türde derin kopya üretir; skalerlerde değerin kendisidir. Aynı nesne bir kez kopyalanır: ortak ve birbirini
    gösteren yapılar korunur. Özyineleme yoktur; çok derin yapı ve uzun zincir de kopyalanır."""
    if type(deger) in TEMEL_TURLER:
        return deger
    memo, bekleyen = {}, []
    sonuc = _kopya_kabi(deger, memo, bekleyen)
    while bekleyen:
        eski, yeni = bekleyen.pop()
        if isinstance(eski, SistemSonuc):
            yeni.deger, yeni.hata = _kopya_kabi(eski.deger, memo, bekleyen), _kopya_kabi(eski.hata, memo, bekleyen)
        elif isinstance(eski, list):
            yeni.extend([x if type(x) in TEMEL_TURLER else _kopya_kabi(x, memo, bekleyen) for x in eski])
        else:
            hedef, ogeler = (yeni, eski) if isinstance(eski, dict) else (yeni.nitelikler, eski.nitelikler)
            hedef.update({k: x if type(x) in TEMEL_TURLER else _kopya_kabi(x, memo, bekleyen) for k, x in ogeler.items()})
    return sonuc


def yerlesik_yazdir(*argumanlar):
    """Ekrana argümanları boşlukla ayırarak yazar."""
    cikti = " ".join(deger_metinlestir(a) for a in argumanlar)
    # Satır tek parça yazılır: print() metni ve satır sonunu ayrı yazdığından aynı anda yazan arıların satırları
    # karışabiliyordu ('B satır 9C satır 1'). Eski Python sürümlerindeki çıktı bozulması için: calisma.ekrana_yaz.
    ekrana_yaz(cikti + "\n")
    return None


def _girdi_satiri(istem):
    """input(), ama UTF-8 olmayan girdi her ortamda hatadır: Python, C ve C.UTF-8 yerel ayarında ve UTF-8 kipinde
    (PYTHONUTF8=1) bozuk baytları sessizce vekil karaktere çevirir ('surrogateescape'); derlenmiş program çevirmez."""
    if getattr(sys.stdin, "errors", None) == "surrogateescape":
        try:
            sys.stdin.reconfigure(errors="strict")
        except (AttributeError, ValueError):  # okunmaya başlanmış ya da değiştirilmiş akış
            pass
    return input(istem)


def yerlesik_oku(mesaj=""):
    """Kullanıcıdan terminal üzerinden girdi alır."""
    try:
        return _girdi_satiri(str(mesaj))
    except (EOFError, KeyboardInterrupt):
        return ""


def yerlesik_sayi(deger):
    """Bir metin veya değeri sayıya dönüştürür."""
    if isinstance(deger, bool):  # bool, int'in alt sınıfıdır: önce denetlenmeli (sayı(doğru) == 1)
        return 1 if deger else 0
    if isinstance(deger, int):
        return deger
    if isinstance(deger, Decimal):
        return deger
    if isinstance(deger, float):
        return Decimal(str(deger))
    if isinstance(deger, Fraction):
        return _kesir_ondalik(deger)
    if isinstance(deger, str):
        temiz = deger.strip()
        if temiz.count(",") == 1 and "." not in temiz:
            temiz = temiz.replace(",", ".")
        try:
            if not temiz.isascii() or "_" in temiz:
                # Python int()/Decimal() '٣' ve '1_000' yazımlarını da kabul eder; derlenmiş program ve dilin
                # kendi kuralı yalnız ASCII rakam ister (rakam ayracı '_' yalnız kaynak koddaki sayılarda geçerli)
                raise ValueError
            if "." in temiz:
                return Decimal(temiz)
            return int(temiz)
        except (ValueError, InvalidOperation):
            try:
                return yazidan_sayiya_cevir(deger)
            except CalismaZamaniHatasi:
                raise CalismaZamaniHatasi(
                    f"'{deger}' bir sayıya dönüştürülemedi.",
                    ipucu="Metnin yalnızca rakamlardan oluştuğundan emin ol."
                )
    raise CalismaZamaniHatasi(f"{turkce_tur_adi(deger)} türü sayıya dönüştürülemez.")


def yerlesik_sayi_oku(mesaj=""):
    """Kullanıcıdan geçerli bir sayı girilene kadar yeniden sorarak girdi alır."""
    prompt = str(mesaj)
    while True:
        try:
            ham = _girdi_satiri(prompt)
        except (EOFError, KeyboardInterrupt):
            raise CalismaZamaniHatasi("Girdi akışı kapandı, sayı okunamadı.")
        try:
            return yerlesik_sayi(ham)
        except CalismaZamaniHatasi:
            ekrana_yaz("🍯 Lütfen bir sayı yaz (ör. 42 ya da 3,5).\n")


def yerlesik_metin(deger):
    """Bir değeri metne dönüştürür."""
    return deger_metinlestir(deger)


def yerlesik_sayi_yaz(sayi):
    """Bir sayıyı Türkçe okunuş metnine dönüştürür."""
    return sayiyi_yaziya_cevir(sayi)


def yerlesik_yazidan_sayi(metin):
    """Türkçe sayı okunuşu metnini sayıya (int veya Decimal) dönüştürür."""
    return yazidan_sayiya_cevir(metin)


def yerlesik_mantik(deger):
    """Bir değerin doğruluk durumunu döndürür."""
    return bool(deger)


def yerlesik_uzunluk(koleksiyon):
    """Metin, dizi, sözlük ya da kümenin eleman sayısını verir."""
    if isinstance(koleksiyon, (list, str, dict, Kume)):
        return len(koleksiyon)
    raise CalismaZamaniHatasi(
        f"{turkce_tur_adi(koleksiyon)} türünün uzunluğu bulunamaz.",
        ipucu="'uzunluk()' işlevi sadece metin, dizi, sözlük ve kümeler ile kullanılabilir."
    )


def yerlesik_ekle(dizi, eleman):
    """Listeye (sonuna) ya da kümeye yeni bir eleman ekler."""
    if isinstance(dizi, Kume):
        dizi.ekle(eleman)
        return dizi
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"İlk argüman dizi olmalı, ancak {turkce_tur_adi(dizi)} verildi.",
            ipucu="'ekle(dizi, eleman)' şeklinde kullan."
        )
    dizi.append(eleman)
    return dizi


def yerlesik_ekli(dizi, eleman):
    """Özgün diziyi değiştirmeden sonuna yeni eleman eklenmiş kopyasını döndürür."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"İlk argüman dizi olmalı, ancak {turkce_tur_adi(dizi)} verildi.",
            ipucu="'ekli(dizi, eleman)' veya 'dizi.ekli(eleman)' şeklinde kullan."
        )
    return list(dizi) + [eleman]


def yerlesik_terslen(dizi):
    """Diziyi yerinde ters çevirir ve dizinin kendisini döndürür."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"'terslen' işlevi yalnızca dizi üzerinde çalışır, {turkce_tur_adi(dizi)} verildi.",
            ipucu="Metin gibi değişmez türler için 'ters()' kullanabilirsin."
        )
    dizi.reverse()
    return dizi


def yerlesik_temizlen(koleksiyon):
    """Dizi veya sözlüğün tüm elemanlarını yerinde siler ve koleksiyonun kendisini döndürür."""
    if isinstance(koleksiyon, (list, dict)):
        koleksiyon.clear()
        return koleksiyon
    raise CalismaZamaniHatasi(
        f"'temizlen' işlevi yalnızca dizi veya sözlük üzerinde çalışır, {turkce_tur_adi(koleksiyon)} verildi."
    )


def yerlesik_cikar(koleksiyon, indeks=-1):
    """Diziden indeksteki elemanı, sözlükten anahtarı ya da kümeden elemanı çıkarır ve döndürür."""
    if isinstance(koleksiyon, Kume):
        if koleksiyon.var_mi(indeks):
            del koleksiyon.ogeler[indeks]
            return indeks
        raise CalismaZamaniHatasi(
            f"Kümede '{metne(indeks)}' elemanı bulunamadı.",
            ipucu=f"Mevcut elemanlar: {metne(koleksiyon)}"
        )
    if isinstance(koleksiyon, dict):
        if icinde(indeks, koleksiyon):
            return koleksiyon.pop(indeks)
        raise CalismaZamaniHatasi(
            f"Sözlükte '{metne(indeks)}' anahtarı bulunamadı.",
            ipucu=f"Mevcut anahtarlar: {metne(list(koleksiyon.keys()))}"
        )
    if not isinstance(koleksiyon, list):
        raise CalismaZamaniHatasi("İlk argüman bir dizi veya sözlük olmalıdır.")
    t_indeks = tamsayiya_donustur(indeks)
    if t_indeks is None:
        raise sayi_beklenir("Dizi indeksi bir tamsayı olmalıdır.", indeks)
    indeks = t_indeks
    try:
        return koleksiyon.pop(indeks)
    except IndexError:
        uzunluk = len(koleksiyon)
        if uzunluk == 0:
            ipucu = "Dizi boş, hiç eleman yok."
        else:
            ipucu = f"Uzunluk {uzunluk}; geçerli indeksler 0 ile {uzunluk - 1} arası (sondan: -1 ile -{uzunluk})."
        raise CalismaZamaniHatasi(
            f"Geçersiz dizi indeksi: {indeks}",
            ipucu=ipucu
        )


def yerlesik_ters(koleksiyon):
    """Dizi veya metnin ters çevrilmiş yeni kopyasını döndürür."""
    if isinstance(koleksiyon, list):
        return list(reversed(koleksiyon))
    if isinstance(koleksiyon, str):
        return koleksiyon[::-1]
    raise CalismaZamaniHatasi(
        f"{turkce_tur_adi(koleksiyon)} türü ters çevrilemez.",
        ipucu="'ters' işlevi yalnızca dizi ve metinler için geçerlidir. Örnek: ters([1, 2, 3]) veya ters(\"abc\")"
    )


def yerlesik_aralik(baslangic, bitis, adim=1):
    """Başlangıçtan bitişe kadar (dahil) sayı listesi oluşturur."""
    t_bas = tamsayiya_donustur(baslangic)
    t_bit = tamsayiya_donustur(bitis)
    t_adm = tamsayiya_donustur(adim)
    if t_bas is None or t_bit is None or t_adm is None:
        raise sayi_beklenir("Aralık parametreleri tamsayı olmalıdır.", baslangic, bitis, adim)
    baslangic, bitis, adim = t_bas, t_bit, t_adm
    if adim == 0:
        raise CalismaZamaniHatasi("Aralık adımı 0 olamaz.")

    if baslangic <= bitis and adim > 0:
        return list(range(baslangic, bitis + 1, adim))
    elif baslangic >= bitis and adim < 0:
        return list(range(baslangic, bitis - 1, adim))
    else:
        return []


def yerlesik_al(sozluk, anahtar, varsayilan=None):
    """Sözlükten anahtarın değerini okur; anahtar yoksa varsayılan değeri (boş) döndürür."""
    if not isinstance(sozluk, dict):
        raise CalismaZamaniHatasi(
            f"İlk argüman sözlük olmalı, ancak {turkce_tur_adi(sozluk)} verildi.",
            ipucu='Örnek: al(sözlük, "anahtar", 0)'
        )
    try:
        return sozluk[anahtar] if anahtar in sozluk else varsayilan
    except TypeError:
        raise CalismaZamaniHatasi(
            f"Sözlük anahtarı olarak {turkce_tur_adi(anahtar)} türü kullanılamaz.",
            ipucu="Sözlük anahtarları metin veya sayı gibi değişmez değerler olmalıdır."
        ) from None


def yerlesik_anahtarlar(sozluk):
    """Sözlüğün tüm anahtarlarını liste olarak döndürür."""
    if not isinstance(sozluk, dict):
        raise CalismaZamaniHatasi(f"İlk argüman sözlük olmalı, ancak {turkce_tur_adi(sozluk)} verildi.")
    return list(sozluk.keys())


def yerlesik_degerler(sozluk):
    """Sözlüğün tüm değerlerini liste olarak döndürür."""
    if not isinstance(sozluk, dict):
        raise CalismaZamaniHatasi(f"İlk argüman sözlük olmalı, ancak {turkce_tur_adi(sozluk)} verildi.")
    return list(sozluk.values())


def yerlesik_dizi(*elemanlar):
    """Yeni bir dizi oluşturur."""
    if len(elemanlar) == 1 and isinstance(elemanlar[0], (list, tuple, range, Kume)):
        return list(elemanlar[0])
    return list(elemanlar)


def yerlesik_sozluk():
    """Boş bir sözlük oluşturur."""
    return {}


def yerlesik_rastgele(alt, ust):
    """Belirtilen alt ve üst sınırlar arasında rastgele bir tamsayı üretir."""
    t_alt = tamsayiya_donustur(alt)
    t_ust = tamsayiya_donustur(ust)
    if t_alt is None or t_ust is None:
        raise sayi_beklenir("'rastgele' işlevinin sınırları tamsayı olmalıdır.", alt, ust)
    alt, ust = t_alt, t_ust
    if alt > ust:
        alt, ust = ust, alt
    return random.randint(alt, ust)


def yerlesik_ari_baslat(islev, *argumanlar):
    """Yeni bir arka plan işçi arı görevi başlatır."""
    return AriGorevi(arinin_isi(islev), list(argumanlar))


def yerlesik_petek_kuyrugu(kapasite=0):
    """Arılar arası güvenli veri aktarımı sağlayan petek kuyruğu oluşturur."""
    return PetekKuyrugu(kapasite=kapasite)


def yerlesik_tur(deger):
    """Kullanıcıya değerin türünü metin olarak verir."""
    return turkce_tur_adi(deger)


def yerlesik_temizle():
    """Terminal ekranını temizler."""
    _ciktiyi_bosalt()  # önce yazılanlar silmeden sonra görünmesin
    os.system('cls' if os.name == 'nt' else 'clear')
    return None


def yerlesik_bekle(saniye):
    """Belirtilen saniye kadar programı bekletir."""
    if not isinstance(saniye, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Bekleme süresi bir sayı olmalıdır.", saniye)
    dinlen(max(0, float(saniye)))
    return None


def yerlesik_mutlak(sayi):
    """Sayının mutlak değerini döndürür."""
    if not isinstance(sayi, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Mutlak değer için bir sayı gereklidir.", sayi)
    return abs(sayi)


_KESIR_METNI = __import__("re").compile(r"([+-]?[0-9]+)[ \t]*/[ \t]*([+-]?[0-9]+)")


def yerlesik_kesir(pay, payda=None):
    """Kesin kesir (karar: 2026-12-05): kesir(1, 3) -> 1/3, kendiliğinden sadeleşir (kesir(2, 4) -> 1/2);
    kesir(0.25) -> 1/4 (ondalığın kesin değeri); kesir("3/4"). Kesirle tam sayı işlemleri kesin sonuç verir."""
    if payda is None:
        if isinstance(pay, Fraction):
            return pay
        if isinstance(pay, (int, Decimal)) and not isinstance(pay, bool):
            return Fraction(pay)
        if isinstance(pay, str):
            m = _KESIR_METNI.fullmatch(pay.strip())
            if m:
                if int(m.group(2)) == 0:
                    raise CalismaZamaniHatasi("Kesrin paydası sıfır olamaz.")
                return Fraction(int(m.group(1)), int(m.group(2)))
            try:
                return yerlesik_kesir(yerlesik_sayi(pay))
            except CalismaZamaniHatasi:
                raise CalismaZamaniHatasi(f"'{pay}' bir kesre dönüştürülemedi.",
                                          ipucu='Örnek: kesir("3/4") ya da kesir(3, 4)') from None
        raise CalismaZamaniHatasi(
            f"'kesir' işlevi sayı ya da \"3/4\" biçiminde metin bekler, {turkce_tur_adi(pay)} verildi.",
            ipucu="Örnek: kesir(3, 4)"
        )
    t_pay, t_payda = tamsayiya_donustur(pay), tamsayiya_donustur(payda)
    if t_pay is None or t_payda is None:
        raise CalismaZamaniHatasi("'kesir(pay, payda)' için pay ve payda tam sayı olmalıdır.", ipucu="Örnek: kesir(3, 4)")
    if t_payda == 0:
        raise CalismaZamaniHatasi("Kesrin paydası sıfır olamaz.")
    return Fraction(t_pay, t_payda)


def _kesir_parcasi(sayi, islev_adi):
    if isinstance(sayi, bool) or not isinstance(sayi, (int, Decimal, Fraction)):
        raise sayi_beklenir(f"'{islev_adi}' işlevi bir sayı bekler, {turkce_tur_adi(sayi)} verildi.", sayi)
    return Fraction(sayi)


def yerlesik_pay(sayi):
    """Kesrin (sadeleşmiş) payı: pay(kesir(2, 6)) -> 1."""
    return _kesir_parcasi(sayi, "pay").numerator


def yerlesik_payda(sayi):
    """Kesrin (sadeleşmiş) paydası: payda(kesir(2, 6)) -> 3."""
    return _kesir_parcasi(sayi, "payda").denominator


def yerlesik_kesir_mi(deger):
    """Değer bir kesir mi?"""
    return isinstance(deger, Fraction)


def yerlesik_kume(kaynak=None):
    """Yeni bir küme: küme() boş küme; küme(dizi), küme(metin) (harfleri), küme(sözlük) (anahtarları)."""
    if kaynak is None:
        return Kume()
    if isinstance(kaynak, (list, str, dict, Kume)):
        return Kume(gez(kaynak))
    raise CalismaZamaniHatasi(
        f"'küme' işlevi dizi, metin, sözlük ya da küme bekler, {turkce_tur_adi(kaynak)} verildi.",
        ipucu="Örnek: küme([1, 2, 2]) ya da {1, 2, 3}"
    )


def _iki_kume(a, b, islev_adi):
    for x in (a, b):
        if not isinstance(x, Kume):
            raise CalismaZamaniHatasi(
                f"'{islev_adi}' işlevi iki küme ister, {turkce_tur_adi(x)} verildi.",
                ipucu=f"Diziyi önce kümeye çevir: {islev_adi}(küme(dizi), B)"
            )


def yerlesik_birlesim(a, b):
    """İki kümenin birleşimi (A ∪ B): önce A'nın elemanları, sonra B'de olup A'da olmayanlar."""
    _iki_kume(a, b, "birleşim")
    return Kume([*a.ogeler, *b.ogeler])


def yerlesik_kesisim(a, b):
    """İki kümenin kesişimi (A ∩ B), A'daki sırayla."""
    _iki_kume(a, b, "kesişim")
    return Kume(x for x in a.ogeler if x in b.ogeler)


def yerlesik_fark(a, b):
    """İki kümenin farkı (A \\ B): A'da olup B'de olmayan elemanlar."""
    _iki_kume(a, b, "fark")
    return Kume(x for x in a.ogeler if x not in b.ogeler)


def yerlesik_alt_kume_mi(a, b):
    """A kümesi B'nin alt kümesi mi (A ⊆ B)?"""
    _iki_kume(a, b, "alt_küme_mi")
    return all(x in b.ogeler for x in a.ogeler)


def yerlesik_kume_mi(deger):
    """Değer bir küme mi?"""
    return isinstance(deger, Kume)


_BICIMLE_HIZALAR = {"sol": "sol", "sağ": "sağ", "sag": "sağ", "orta": "orta"}


def yerlesik_bicimle(deger, basamak=None, genislik=0, hizala=None):
    """Değeri biçimli metne çevirir (tablo, para, yüzde çıktıları için):
    basamak: sabit ondalık basamak sayısı (okul yuvarlaması ROUND_HALF_UP, 'yuvarla' ile aynı; 2.5 -> "2.50");
    genişlik: en az karakter sayısı (boşlukla doldurulur); hizala: "sol", "sağ" ya da "orta" (sayılar varsayılan
    olarak sağa, öteki değerler sola). Denetim sırası JS motoru ve derlenmiş programla aynıdır."""
    sayi_mi = isinstance(deger, (int, float, Decimal, Fraction)) and not isinstance(deger, bool)
    if basamak is not None:
        t_basamak = tamsayiya_donustur(basamak)
        if t_basamak is None or not 0 <= t_basamak <= 100:
            raise CalismaZamaniHatasi("'biçimle' işlevinde basamak 0 ile 100 arasında bir tam sayı olmalıdır.")
        if not sayi_mi:
            raise CalismaZamaniHatasi(
                f"'biçimle' işlevinde basamak yalnız sayılarla kullanılabilir, {turkce_tur_adi(deger)} verildi.",
                ipucu="Metni hizalamak için yalnız genişlik ver: biçimle(ad, genişlik: 10)"
            )
        if isinstance(deger, Fraction):
            deger = _kesir_ondalik(deger)
        d = Decimal(str(deger)) if isinstance(deger, float) else (Decimal(deger) if isinstance(deger, int) else deger)
        try:
            q = d.quantize(Decimal(f"1e{-t_basamak}"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            raise CalismaZamaniHatasi("'biçimle' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.") from None
        metin = format(q, "f")
        if q == 0 and metin.startswith("-"):  # -0.004 -> "0.00" (eksi sıfır yazılmaz)
            metin = metin[1:]
    else:
        metin = metne(deger)
    t_genislik = tamsayiya_donustur(genislik)
    if t_genislik is None or not 0 <= t_genislik <= 1000:
        raise CalismaZamaniHatasi("'biçimle' işlevinde genişlik 0 ile 1000 arasında bir tam sayı olmalıdır.")
    if hizala is None:
        yon = "sağ" if sayi_mi else "sol"
    else:
        yon = _BICIMLE_HIZALAR.get(turkce_kucuk(hizala.strip())) if isinstance(hizala, str) else None
        if yon is None:
            raise CalismaZamaniHatasi("'biçimle' işlevinde hizala \"sol\", \"sağ\" ya da \"orta\" olmalıdır.")
    eksik = t_genislik - len(metin)
    if eksik <= 0:
        return metin
    if yon == "sol":
        return metin + " " * eksik
    if yon == "sağ":
        return " " * eksik + metin
    sol = eksik // 2
    return " " * sol + metin + " " * (eksik - sol)


def yerlesik_yuvarla(sayi, basamak=0):
    """Sayıyı okul matematiği kuralıyla (ROUND_HALF_UP) yuvarlar."""
    if isinstance(sayi, Fraction):
        sayi = _kesir_ondalik(sayi)
    if not isinstance(sayi, (int, float, Decimal)):
        raise sayi_beklenir("Yuvarlama için bir sayı gereklidir.", sayi)
    t_basamak = tamsayiya_donustur(basamak)
    if t_basamak is None:
        raise sayi_beklenir("Yuvarlama basamağı tamsayı olmalıdır.", basamak)
    basamak = t_basamak

    d = Decimal(str(sayi)) if isinstance(sayi, float) else (Decimal(sayi) if isinstance(sayi, int) else sayi)
    hedef = Decimal(f"1e{-basamak}")
    try:
        sonuc = d.quantize(hedef, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        raise CalismaZamaniHatasi("'yuvarla' sonucu gerçek sayı duyarlığına (28 basamak) sığmıyor.") from None
    if basamak <= 0:
        return int(sonuc)
    return sonuc


def yerlesik_karekok(sayi):
    """Sayının karekökünü hesaplar."""
    if isinstance(sayi, Fraction):
        sayi = _kesir_ondalik(sayi)
    if not isinstance(sayi, (int, float, Decimal)):
        raise sayi_beklenir("Karekök için bir sayı gereklidir.", sayi)
    if sayi < 0:
        raise CalismaZamaniHatasi("Negatif sayıların karekökü alınamaz.")
    d = Decimal(str(sayi)) if isinstance(sayi, float) else (Decimal(sayi) if isinstance(sayi, int) else sayi)
    sonuc = d.sqrt()
    if sonuc == int(sonuc):
        return int(sonuc)
    return sonuc


# -------------------------------------------------------------
# Dosya İşlemleri (Kovan & Bal Veri Depolama)
# -------------------------------------------------------------

def yerlesik_dosya_oku(dosya_yolu):
    """Belirtilen dosyanın tüm içeriğini metin olarak okur."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi(f"Dosya yolu bir metin olmalıdır, {turkce_tur_adi(dosya_yolu)} verildi.")
    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        raise CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası bulunamadı.", ipucu="Dosya yolunun ve adının doğruluğunu kontrol et.")
    except (OSError, UnicodeDecodeError) as e:
        mesaj, ipucu = dosya_hatasi("dosyası okunamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası okunamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_dosya_yaz(dosya_yolu, icerik):
    """Belirtilen dosyaya içeriği yazar (varsa üzerine yazar)."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        metin = deger_metinlestir(icerik)
        metin.encode("utf-8")  # yazılamayan içerik, var olan dosya boşaltılmadan bildirilir
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(metin)
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyasına yazılamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyasına yazılamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_dosya_ekle(dosya_yolu, icerik):
    """Belirtilen dosyanın sonuna ekleme yapar."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        with open(dosya_yolu, "a", encoding="utf-8") as f:
            f.write(deger_metinlestir(icerik))
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyasına ekleme yapılamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyasına ekleme yapılamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_dosya_var_mi(dosya_yolu):
    """Dosyanın veya dizinin var olup olmadığını kontrol eder."""
    if not isinstance(dosya_yolu, str):
        return False
    return os.path.exists(dosya_yolu)


def yerlesik_dosya_sil(dosya_yolu):
    """Belirtilen dosyayı siler."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        if os.path.lexists(dosya_yolu):  # sembolik bağın kendisi silinir, gösterdiği dosya ya da klasör durur
            if os.path.isdir(dosya_yolu) and not os.path.islink(dosya_yolu):  # derlenmiş programla aynı: klasör silinmez (EISDIR)
                raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR), dosya_yolu)
            os.remove(dosya_yolu)
            return True
        return False
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyası silinemedi", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası silinemedi: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def _bayt_listesini_coz(baytlar, islev_adi):
    """Petek bayt listesini (0..255 tam sayıları) Python bytes nesnesine çevirir."""
    if not isinstance(baytlar, list):
        raise CalismaZamaniHatasi(f"'{islev_adi}' bayt listesi bekliyor, {turkce_tur_adi(baytlar)} verildi.")
    tampon = bytearray(len(baytlar))
    for i, b in enumerate(baytlar):
        if isinstance(b, bool):
            raise CalismaZamaniHatasi("Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.")
        t = b if isinstance(b, int) else tamsayiya_donustur(b)
        if t is None or t < 0 or t > 255:
            raise CalismaZamaniHatasi("Bayt değeri 0 ile 255 arasında bir tam sayı olmalıdır.")
        tampon[i] = t
    return bytes(tampon)


def _sifirdan_kucuk_olmayan(deger, ad):
    """Konum ya da adet argümanı: 0 ya da daha büyük tam sayı; değilse Türkçe hata."""
    t = tamsayiya_donustur(deger)
    if t is None or t < 0:
        raise CalismaZamaniHatasi(f"{ad} 0 ya da daha büyük bir tam sayı olmalıdır.")
    return t


def yerlesik_dosya_bayt_oku(dosya_yolu, baslangic=0, adet=None):
    """Belirtilen dosyayı ikili kipte okur ve 0..255 bayt listesi döndürür. baslangic ve adet verilirse yalnız o bölüm
    okunur; dosya daha kısaysa var olan baytlar döner."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi(f"Dosya yolu bir metin olmalıdır, {turkce_tur_adi(dosya_yolu)} verildi.")
    baslangic = min(_sifirdan_kucuk_olmayan(baslangic, "'dosya_bayt_oku' başlangıcı"), 2 ** 63 - 1)
    if adet is not None:
        adet = _sifirdan_kucuk_olmayan(adet, "'dosya_bayt_oku' adedi")
    try:
        with open(dosya_yolu, "rb") as f:
            if baslangic:
                f.raw.seek(baslangic)
            if adet is None:
                return list(f.read())
            veri = bytearray()
            while len(veri) < adet:  # parça parça: dosyadan büyük bir adet belleği doldurmasın
                parca = f.read(min(adet - len(veri), 1 << 20))
                if not parca:
                    break
                veri += parca
            return list(veri)
    except FileNotFoundError:
        raise CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası bulunamadı.", ipucu="Dosya yolunun ve adının doğruluğunu kontrol et.") from None
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyası okunamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası okunamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def bayt_yazma_verisi(dosya_yolu, baytlar):
    """dosya_bayt_yaz'ın argüman denetimi ve yazılacak baytlar; dosyaya dokunmaz (derleyici hata iletilerini de bundan alır)."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    return _bayt_listesini_coz(baytlar, "dosya_bayt_yaz")


def yerlesik_dosya_bayt_yaz(dosya_yolu, baytlar):
    """Bayt listesini (0..255) belirtilen dosyaya ikili kipte yazar."""
    veri = bayt_yazma_verisi(dosya_yolu, baytlar)
    try:
        with open(dosya_yolu, "wb") as f:
            f.write(veri)
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyasına yazılamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyasına yazılamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_bayttan_metin(baytlar):
    """0..255 bayt listesini UTF-8 metne çevirir."""
    veri = _bayt_listesini_coz(baytlar, "bayttan_metin")
    try:
        return veri.decode("utf-8")
    except UnicodeDecodeError:
        raise CalismaZamaniHatasi("Geçersiz UTF-8 bayt dizisi.") from None


def yerlesik_klasor_listele(yol="."):
    """Belirtilen klasördeki öğe adlarını sıralı liste olarak döndürür."""
    if not isinstance(yol, str):
        raise CalismaZamaniHatasi("Klasör yolu bir metin olmalıdır.")
    try:
        return sorted(os.listdir(yol))
    except FileNotFoundError:
        raise CalismaZamaniHatasi(f"'{yol}' klasörü bulunamadı.", ipucu="Klasör yolunun ve adının doğruluğunu kontrol et.") from None
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("klasörü listelenemedi", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{yol}' klasörü listelenemedi: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_klasor_olustur(yol):
    """Belirtilen klasörü ara klasörleriyle birlikte oluşturur (varsa hata vermez)."""
    if not isinstance(yol, str):
        raise CalismaZamaniHatasi("Klasör yolu bir metin olmalıdır.")
    if not yol:
        raise CalismaZamaniHatasi("Klasör yolu boş olamaz.")
    try:
        os.makedirs(yol, exist_ok=True)
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("klasörü oluşturulamadı", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{yol}' klasörü oluşturulamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_dosya_bilgisi(yol):
    """Dosya ya da klasörün boyut, değiştirilme zamanı (Unix sn) ve klasör bilgisini sözlük olarak döndürür."""
    if not isinstance(yol, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        st = os.stat(yol)
    except FileNotFoundError:
        raise CalismaZamaniHatasi(f"'{yol}' dosyası bulunamadı.", ipucu="Dosya yolunun ve adının doğruluğunu kontrol et.") from None
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("bilgisi alınamadı", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{yol}' bilgisi alınamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None
    degistirilme = Decimal(st.st_mtime_ns) / Decimal(1_000_000_000)
    return {
        "boyut": int(st.st_size),
        "değiştirilme": degistirilme,
        "klasör_mü": stat.S_ISDIR(st.st_mode),
    }


def yerlesik_dosya_kopyala(kaynak, hedef):
    """Kaynak dosyayı hedef yola ikili olarak kopyalar (hedef varsa üzerine yazar)."""
    if not isinstance(kaynak, str) or not isinstance(hedef, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        st = os.stat(kaynak)
        if stat.S_ISDIR(st.st_mode):
            raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR), kaynak)
        if os.path.exists(hedef) and os.path.samefile(kaynak, hedef):  # yazmak için açmak dosyayı boşaltırdı
            raise CalismaZamaniHatasi(f"'{kaynak}' dosyası kopyalanamadı: kaynak ile hedef aynı dosya.")
        with open(kaynak, "rb") as kf, open(hedef, "wb") as hf:
            shutil.copyfileobj(kf, hf)
        return True
    except CalismaZamaniHatasi:
        raise
    except OSError as e:
        hatali_yol = getattr(e, "filename", None) or kaynak
        mesaj, ipucu = dosya_hatasi("dosyası kopyalanamadı", hatali_yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{kaynak}' dosyası kopyalanamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def _aygitlar_arasi_tasi(kaynak, hedef):
    """Dosyayı başka diske ya da bölüme taşır: hedefin klasöründe geçici kopya, tek adımda yerine koyma, sonra kaynağı silme.
    Yarıda kalırsa hedefteki eski dosya da kaynak da durur. İzinler ve değiştirilme zamanı korunur."""
    gecici = os.path.join(os.path.dirname(hedef), f".petek-tasi-{os.getpid()}")
    with open(kaynak, "rb") as k:
        bilgi = os.fstat(k.fileno())
        hf = os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            with os.fdopen(hf, "wb") as h:
                shutil.copyfileobj(k, h, 1 << 20)
                h.flush()
                os.fsync(h.fileno())
            try:
                os.chmod(gecici, stat.S_IMODE(bilgi.st_mode))
                os.utime(gecici, ns=(bilgi.st_atime_ns, bilgi.st_mtime_ns))
            except OSError:
                pass   # izin ya da zaman tutmayan diskte de taşınır
            os.replace(gecici, hedef)
        except BaseException:
            os.unlink(gecici)
            raise
    os.unlink(kaynak)


def yerlesik_dosya_tasi(kaynak, hedef):
    """Kaynak dosyayı ya da klasörü hedef yola taşır (varsa üzerine yazar)."""
    if not isinstance(kaynak, str) or not isinstance(hedef, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        try:
            os.replace(kaynak, hedef)
        except OSError as e:
            if e.errno != errno.EXDEV or not stat.S_ISREG(os.lstat(kaynak).st_mode):
                raise
            _aygitlar_arasi_tasi(kaynak, hedef)
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyası taşınamadı", kaynak, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{kaynak}' dosyası taşınamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_sembolik_bag_olustur(hedef, yol):
    """yol adında, hedefi gösteren bir sembolik bağ oluşturur (yol zaten varsa hata verir; hedefin var olması gerekmez)."""
    if not isinstance(hedef, str) or not isinstance(yol, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        os.symlink(hedef, yol)
        return True
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("sembolik bağı oluşturulamadı", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{yol}' sembolik bağı oluşturulamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def yerlesik_sembolik_bag_oku(yol):
    """Sembolik bağın gösterdiği hedefi yazıldığı gibi döndürür; yol bir sembolik bağ değilse (ya da yoksa) boş döndürür."""
    if not isinstance(yol, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    try:
        return os.readlink(yol)
    except OSError as e:
        if e.errno in (errno.EINVAL, errno.ENOENT):
            return None
        mesaj, ipucu = dosya_hatasi("sembolik bağı okunamadı", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{yol}' sembolik bağı okunamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


# -------------------------------------------------------------
# Süreç, Ortam ve Dış Program İşlemleri
# -------------------------------------------------------------

_BETIK_ARGUMANLARI = []


def betik_argumanlarini_ayarla(argumanlar):
    """Çalıştırılan Petek betiğinin komut satırı argümanlarını ayarlar; önceki listeyi döndürür."""
    global _BETIK_ARGUMANLARI
    onceki = list(_BETIK_ARGUMANLARI)
    _BETIK_ARGUMANLARI = [str(a) for a in (argumanlar or ())]
    return onceki


def yerlesik_argumanlar():
    """Betiğe verilen komut satırı argümanlarını metin listesi olarak döndürür."""
    return list(_BETIK_ARGUMANLARI)


def yerlesik_ortam_al(ad, varsayilan=None):
    """Belirtilen ortam değişkeninin değerini döndürür; tanımlı değilse varsayılanı verir."""
    if not isinstance(ad, str):
        raise CalismaZamaniHatasi(f"'ortam_al' ortam değişkeni adı olarak metin bekler, {turkce_tur_adi(ad)} verildi.")
    deger = os.environ.get(ad)
    return varsayilan if deger is None else deger


def yerlesik_cikis(kod=0):
    """Programı belirtilen tam sayı çıkış koduyla sonlandırır."""
    if isinstance(kod, bool):
        raise sayi_beklenir("'çıkış' kodu bir tam sayı olmalıdır.", kod)
    t = kod if isinstance(kod, int) else tamsayiya_donustur(kod)
    if t is None:
        raise sayi_beklenir("'çıkış' kodu bir tam sayı olmalıdır.", kod)
    try:
        sys.stdout.flush()
    except Exception:
        pass
    try:
        sys.stderr.flush()
    except Exception:
        pass
    sys.exit(t)


def yerlesik_hata_yaz(*argumanlar):
    """Değerleri aralarına boşluk koyarak standart hataya (stderr) yazar ve satır atlar."""
    cikti = " ".join(deger_metinlestir(a) for a in argumanlar)
    hataya_yaz(cikti + "\n")
    return None


def _komut_denetle(ad, komut):
    """Dış program çalıştıran yerleşiklerin argüman listesi: ilk öğesi program adı olan, boş olmayan metin listesi."""
    if not isinstance(komut, list):
        raise CalismaZamaniHatasi(
            f"'{ad}' argüman listesi bekliyor, {turkce_tur_adi(komut)} verildi.",
            ipucu=f'Örnek: {ad}(["echo", "merhaba"])'
        )
    if not komut:
        raise CalismaZamaniHatasi(f"'{ad}' boş komut listesiyle çağrılamaz.")
    for oge in komut:
        if not isinstance(oge, str):
            raise CalismaZamaniHatasi(f"'{ad}' komut listesindeki her öğe metin olmalıdır.")
    if not komut[0]:
        raise CalismaZamaniHatasi(f"'{ad}' program adı boş olamaz.")


def _komut_baslatma_hatasi(program, e):
    """Dış program başlatılamadığında Python istisnasının Petek hatası."""
    if isinstance(e, FileNotFoundError):
        return CalismaZamaniHatasi(f"'{program}' komutu bulunamadı.")
    if isinstance(e, OSError):
        mesaj, ipucu = dosya_hatasi("komutu çalıştırılamadı", program, e)
        return CalismaZamaniHatasi(mesaj, ipucu=ipucu)
    return ic_hata_isaretle(CalismaZamaniHatasi(f"'{program}' komutu çalıştırılamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e)


def yerlesik_komut_calistir(komut, zaman_asimi=None, girdi=None):
    """Dış programı kabuk kullanmadan (argüman listesiyle) çalıştırır; {'kod', 'çıktı', 'hata'} döndürür. girdi: programın
    standart girdisine verilecek metin (yoksa girdi boştur)."""
    _komut_denetle("komut_çalıştır", komut)
    sure = None
    if zaman_asimi is not None:
        if isinstance(zaman_asimi, bool) or not isinstance(zaman_asimi, (int, float, Decimal, Fraction)):
            raise CalismaZamaniHatasi("'komut_çalıştır' zaman aşımı pozitif bir sayı olmalıdır.")
        sure = float(zaman_asimi)
        if not math.isfinite(sure) or sure <= 0.0:
            raise CalismaZamaniHatasi("'komut_çalıştır' zaman aşımı pozitif bir sayı olmalıdır.")
    if girdi is not None and not isinstance(girdi, str):
        raise CalismaZamaniHatasi(f"'komut_çalıştır' girdisi bir metin olmalıdır, {turkce_tur_adi(girdi)} verildi.")

    import subprocess
    try:
        proc = subprocess.run(
            komut,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=sure,
            shell=False,
            **({"stdin": subprocess.DEVNULL} if girdi is None else {"input": girdi.encode("utf-8", "replace")}),
        )
    except subprocess.TimeoutExpired:
        raise CalismaZamaniHatasi(
            f"'{komut[0]}' komutu zaman aşımına uğradı ({deger_metinlestir(zaman_asimi)} sn)."
        ) from None
    except Exception as e:
        raise _komut_baslatma_hatasi(komut[0], e) from None

    return {
        "kod": int(proc.returncode),
        "çıktı": proc.stdout.decode("utf-8", errors="replace"),
        "hata": proc.stderr.decode("utf-8", errors="replace"),
    }


# -------------------------------------------------------------
# Çalışan programla konuşma (ayrıntı: surec.py)
# -------------------------------------------------------------

SUREC_NO_ILETISI = "'{}' süreç numarası bir tam sayı olmalıdır."
SUREC_SURE_ILETISI = "'{}' süresi 0 ya da daha büyük bir sayı olmalıdır."
SUREC_YOK_IPUCU = 'Önce programı başlat: no = süreç_başlat(["sort"])'


def _surec(ad, no):
    """Numarası verilen süreç: (tam sayı numara, surec.Surec)."""
    from petek import surec
    t = tamsayiya_donustur(no)
    if t is None:
        raise CalismaZamaniHatasi(SUREC_NO_ILETISI.format(ad))
    s = surec.bul(t)
    if s is None:
        raise CalismaZamaniHatasi(f"{t} numaralı süreç yok ya da bitirildi.", ipucu=SUREC_YOK_IPUCU)
    return t, s


def _surec_suresi(ad, sure):
    if sure is None:
        return None
    if isinstance(sure, bool) or not isinstance(sure, (int, float, Decimal, Fraction)):
        raise CalismaZamaniHatasi(SUREC_SURE_ILETISI.format(ad))
    sn = float(sure)
    if not math.isfinite(sn) or sn < 0.0:
        raise CalismaZamaniHatasi(SUREC_SURE_ILETISI.format(ad))
    return min(sn, threading.TIMEOUT_MAX)


def _ciktiyi_bosalt():
    """Karşıdakini beklemeden ya da başka bir program ekrana yazmadan önce: çıktısı boruya giden programın yazdıkları görünsün."""
    try:
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def yerlesik_surec_baslat(komut):
    """Dış programı başlatır ve bitmesini beklemeden süreç numarasını döndürür."""
    from petek import surec
    _komut_denetle("süreç_başlat", komut)
    _ciktiyi_bosalt()
    try:
        return surec.baslat(komut)
    except Exception as e:
        raise _komut_baslatma_hatasi(komut[0], e) from None


def yerlesik_surec_yaz(no, satir):
    """Başlatılan programın girdisine bir satır yazar (sonuna satır sonu eklenir)."""
    no, s = _surec("süreç_yaz", no)
    if not isinstance(satir, str):
        raise CalismaZamaniHatasi(f"'süreç_yaz' satırı bir metin olmalıdır, {turkce_tur_adi(satir)} verildi.")
    if not s.girdi_acik:
        raise CalismaZamaniHatasi(f"{no} numaralı sürecin girdisi kapatıldı, artık yazılamaz.")
    if not s.yaz(satir.encode("utf-8", "replace") + b"\n"):
        raise CalismaZamaniHatasi(f"'{s.ad}' komutu artık girdi okumuyor: bitmiş ya da girdisini kapatmış.")
    return None


def yerlesik_surec_oku(no, zaman_asimi=None):
    """Başlatılan programın çıktısından sıradaki satırı okur; çıktı bittiyse boş döndürür."""
    from petek import surec
    _no, s = _surec("süreç_oku", no)
    sure = _surec_suresi("süreç_oku", zaman_asimi)
    _ciktiyi_bosalt()
    try:
        satir = s.oku(sure)
    except surec.ZamanAsimi:
        raise CalismaZamaniHatasi(f"'{s.ad}' komutu zaman aşımına uğradı ({deger_metinlestir(zaman_asimi)} sn).") from None
    return None if satir is None else satir.decode("utf-8", errors="replace")


def yerlesik_surec_girdiyi_kapat(no):
    """Başlatılan programın girdisini kapatır: program girdisinin bittiğini görür, çıktısı okunmayı sürdürür."""
    _surec("süreç_girdiyi_kapat", no)[1].girdiyi_kapat()
    return None


def yerlesik_surec_bitir(no, sure=None):
    """Programın girdisini kapatıp bitmesini bekler (süre dolarsa zorla durdurur); çıkış kodunu döndürür."""
    from petek import surec
    no, s = _surec("süreç_bitir", no)
    sure = _surec_suresi("süreç_bitir", sure)
    _ciktiyi_bosalt()
    kod = s.bitir(sure)
    surec.unut(no)
    return int(kod)


# -------------------------------------------------------------
# HTTP sunucusu (yalnız bu bilgisayardan erişilir; ayrıntı: ag.py)
# -------------------------------------------------------------

HTTP_KAPI_ILETISI = "'{}' kapısı 0 ile 65535 arasında bir tam sayı olmalıdır."
HTTP_NO_ILETISI = "'{}' istek numarası bir tam sayı olmalıdır."
HTTP_SURE_ILETISI = "'http_bekle' süresi 0 ya da daha büyük bir sayı olmalıdır."
HTTP_KOD_ILETISI = "'http_yanıtla' kodu 200 ile 599 arasında bir tam sayı olmalıdır."
HTTP_KAPI_DOLU_IPUCU = "Bu kapıyı başka bir program kullanıyor: onu kapat ya da başka bir kapı seç (0 yazarsan boş bir kapı bulunur)."
HTTP_KAPI_IZIN_IPUCU = "1024'ten küçük kapılar yönetici izni ister; 8000 gibi bir kapı seç."
HTTP_TUR_IPUCU = 'Örnek: "html", "json", "txt" ya da "image/png"'


def _http_kapi(ad, kapi):
    t = tamsayiya_donustur(kapi)
    if t is None or not 0 <= t <= 65535:
        raise CalismaZamaniHatasi(HTTP_KAPI_ILETISI.format(ad))
    return t


def _http_istek(ad, no):
    t = tamsayiya_donustur(no)
    if t is None:
        raise CalismaZamaniHatasi(HTTP_NO_ILETISI.format(ad))
    from petek import ag
    bag = ag.istek(t)
    if bag is None:
        raise CalismaZamaniHatasi(f"{t} numaralı HTTP isteği yok ya da zaten yanıtlandı.")
    return bag


def _http_metin(ad, ne, deger):
    if not isinstance(deger, str):
        raise CalismaZamaniHatasi(f"'{ad}' {ne} bir metin olmalıdır, {turkce_tur_adi(deger)} verildi.")
    return deger


def _http_turu(ad, tur):
    from petek import ag
    sonuc = ag.icerik_turu(_http_metin(ad, "içerik türü", tur))
    if sonuc is None:
        raise CalismaZamaniHatasi(f"'{ad}' içerik türü tanınmıyor: '{tur}'.", ipucu=HTTP_TUR_IPUCU)
    return sonuc


def yerlesik_http_dinle(kapi=0):
    """Yalnız bu bilgisayardan erişilen bir HTTP sunucusu başlatır ve dinlenen kapıyı döndürür (0: boş bir kapı bulunur)."""
    from petek import ag
    kapi = _http_kapi("http_dinle", kapi)
    try:
        return ag.dinle(kapi)
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("kapısı dinlenemedi", kapi, e)
        if e.errno in (errno.EADDRINUSE, errno.EACCES):
            ipucu = HTTP_KAPI_DOLU_IPUCU if e.errno == errno.EADDRINUSE else HTTP_KAPI_IZIN_IPUCU
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None


def yerlesik_http_bekle(kapi, sure=None):
    """Kapıya gelecek sıradaki isteği bekler: {'no', 'yöntem', 'yol', 'sorgu'}; süre (sn) dolarsa boş döndürür."""
    from petek import ag
    kapi = _http_kapi("http_bekle", kapi)
    if sure is not None:
        if isinstance(sure, bool) or not isinstance(sure, (int, float, Decimal, Fraction)):
            raise CalismaZamaniHatasi(HTTP_SURE_ILETISI)
        sure = float(sure)
        if not math.isfinite(sure) or sure < 0.0:
            raise CalismaZamaniHatasi(HTTP_SURE_ILETISI)
    if not ag.dinliyor_mu(kapi):
        raise CalismaZamaniHatasi(f"{kapi} kapısı dinlenmiyor.", ipucu="Önce sunucuyu başlat: kapı = http_dinle(8000)")
    try:
        sys.stdout.flush()              # çıktısı boruya giden sunucunun yazdıkları beklerken görünsün
    except (OSError, ValueError):
        pass
    try:
        bag = ag.bekle(kapi, sure)
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("kapısına gelen bağlantı alınamadı", kapi, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    if bag is None:
        return None
    return {"no": bag.no, "yöntem": bag.yontem, "yol": bag.yol, "sorgu": bag.sorgu}


def yerlesik_http_baslik(no, ad):
    """İsteğin başlığını (büyük/küçük harf ayrımı olmadan) döndürür; istekte yoksa boş."""
    bag = _http_istek("http_başlık", no)
    deger = bag.basliklar.get(_http_metin("http_başlık", "başlık adı", ad).encode("utf-8", "replace").lower().decode("utf-8"))
    return None if deger is None else deger.decode("utf-8", errors="replace")


def yerlesik_http_govde(no):
    """İsteğin gövdesini 0..255 bayt listesi olarak döndürür (metin için: bayttan_metin)."""
    from petek import ag
    return list(ag.govde(_http_istek("http_gövde", no)))


def yerlesik_http_yanit_basligi(no, ad, deger):
    """Yanıta başlık ekler; http_yanıtla ya da http_dosya_gönder'den önce çağrılır."""
    from petek import ag
    bag = _http_istek("http_yanıt_başlığı", no)
    _http_metin("http_yanıt_başlığı", "başlık adı", ad)
    _http_metin("http_yanıt_başlığı", "başlık değeri", deger)
    if not ag.ad_gecerli_mi(ad):
        raise CalismaZamaniHatasi(f"'http_yanıt_başlığı' başlık adı geçersiz: '{ad}'.", ipucu='Örnek: "Cache-Control"')
    if ad.lower() in ag.SUNUCU_BASLIKLARI:
        raise CalismaZamaniHatasi(f"'{ad}' başlığını sunucu kendisi yazar.", ipucu="İçerik türü için 'tür' argümanını kullan.")
    if not ag.deger_gecerli_mi(deger):
        raise CalismaZamaniHatasi("'http_yanıt_başlığı' başlık değerinde satır sonu ya da denetim karakteri olamaz.")
    bag.ek_basliklar.append((ad, deger))
    return None


def yerlesik_http_yanitla(no, kod, icerik="", tur="txt"):
    """İsteği yanıtlar; içerik metin ya da bayt listesidir, tür 'html' gibi kısa ad ya da 'image/png' gibi tam tür olabilir."""
    from petek import ag
    bag = _http_istek("http_yanıtla", no)
    k = tamsayiya_donustur(kod)
    if k is None or not 200 <= k <= 599:
        raise CalismaZamaniHatasi(HTTP_KOD_ILETISI)
    if isinstance(icerik, str):
        baytlar = icerik.encode("utf-8")
    elif isinstance(icerik, list):
        baytlar = _bayt_listesini_coz(icerik, "http_yanıtla")
    else:
        raise CalismaZamaniHatasi(f"'http_yanıtla' içeriği metin ya da bayt listesi olmalıdır, {turkce_tur_adi(icerik)} verildi.")
    ag.yanitla(bag, k, _http_turu("http_yanıtla", tur), baytlar)
    return None


def yerlesik_http_dosya_gonder(no, yol, tur=None):
    """İsteği dosyayla yanıtlar (bölüm isteği ve önbellek denetimi dahil). Öyle bir dosya yoksa yanlış döndürür ve
    istek yanıt beklemeyi sürdürür; tür verilmezse dosya uzantısından bulunur."""
    from petek import ag
    bag = _http_istek("http_dosya_gönder", no)
    if not isinstance(yol, str):
        raise CalismaZamaniHatasi("Dosya yolu bir metin olmalıdır.")
    if tur is not None:
        tur = _http_turu("http_dosya_gönder", tur)
    if "\0" in yol:
        return False
    try:
        return ag.dosya_gonder(bag, yol, tur)
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyası okunamadı", yol, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None


def yerlesik_http_kapat(kapi):
    """Sunucuyu kapatır (başlamış yanıtların gitmesini en çok 5 saniye bekler); kapı dinlenmiyorsa yanlış döndürür."""
    from petek import ag
    return ag.kapat(_http_kapi("http_kapat", kapi))


# -------------------------------------------------------------
# JSON / Veri Dönüşüm Fonksiyonları
# -------------------------------------------------------------

_JSON_VEKIL_KACISI = re.compile(r"\\u[dD][89a-fA-F]")


def _json_sayisiz(_ad):
    raise CalismaZamaniHatasi(JSON_SAYISIZ_ILETISI)


def yerlesik_json_coz(metin):
    """JSON formatındaki metni Petek sözlük/liste yapısına dönüştürür."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(f"JSON çözme işlemi için metin gereklidir, {turkce_tur_adi(metin)} verildi.")
    try:
        deger = json.loads(metin, parse_float=Decimal, parse_constant=_json_sayisiz)
        if _JSON_VEKIL_KACISI.search(metin):  # tek başına vekil: metni geri kodlamak yakalar
            json.dumps(deger, ensure_ascii=False, default=_json_varsayilan).encode("utf-8")
        return deger
    except CalismaZamaniHatasi:
        raise
    except UnicodeEncodeError:
        raise CalismaZamaniHatasi(JSON_VEKIL_ILETISI) from None
    except json.JSONDecodeError as e:
        raise CalismaZamaniHatasi(f"Geçersiz JSON metni: {json_hatasi_turkce(e)}.") from None
    except RecursionError:
        raise CalismaZamaniHatasi("JSON metni çözülemedi: yapı çok derin iç içe.") from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"JSON metni çözülemedi: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


def _json_varsayilan(obj):
    if isinstance(obj, Decimal):
        if obj == int(obj):
            return int(obj)
        return float(obj)
    raise CalismaZamaniHatasi(f"'{turkce_tur_adi(obj)}' türündeki değer JSON metnine dönüştürülemez.")


def _json_anahtarlari_tamla(v, gorulen):
    """Tam değerli Decimal anahtarları int yapar ({2.5 * 2: 1} -> "5"): Petek'te 5 ile 5.0 aynı sayıdır, Python json'ı
    ise Decimal anahtarı reddeder. Paylaşılan ve kendini içeren yapılar korunur."""
    if not isinstance(v, (list, dict)):
        return v
    if id(v) in gorulen:
        return gorulen[id(v)]
    yeni = gorulen[id(v)] = type(v)() if type(v) in (list, dict) else [] if isinstance(v, list) else {}
    if isinstance(v, list):
        yeni.extend(_json_anahtarlari_tamla(x, gorulen) for x in v)
    else:
        for k, x in v.items():
            yeni[int(k) if isinstance(k, Decimal) and k == k.to_integral_value() else k] = _json_anahtarlari_tamla(x, gorulen)
    return yeni


def yerlesik_json_metin(deger, girinti=None):
    """Petek veri yapısını JSON metnine dönüştürür."""
    if girinti is not None:
        if isinstance(girinti, bool):
            raise CalismaZamaniHatasi(
                "json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.",
                ipucu="Örnek: json_metin(veri, 2)"
            )
        if isinstance(girinti, (Decimal, float)):
            t_girinti = tamsayiya_donustur(girinti)
            if t_girinti is None:
                raise CalismaZamaniHatasi(
                    "json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.",
                    ipucu="Örnek: json_metin(veri, 2)"
                )
            girinti = t_girinti
        elif not isinstance(girinti, (int, str)):
            raise CalismaZamaniHatasi(
                "json_metin() girinti parametresi bir tam sayı veya metin olmalıdır.",
                ipucu="Örnek: json_metin(veri, 2)"
            )

    try:
        try:
            return json.dumps(deger, ensure_ascii=False, indent=girinti, default=_json_varsayilan)
        except TypeError:  # desteklenmeyen anahtar türü
            return json.dumps(_json_anahtarlari_tamla(deger, {}), ensure_ascii=False, indent=girinti, default=_json_varsayilan)
    except Exception as e:
        if isinstance(e, CalismaZamaniHatasi):
            raise
        if isinstance(e, RecursionError):
            raise CalismaZamaniHatasi("JSON metnine dönüştürme hatası: yapı çok derin iç içe.") from None
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"JSON metnine dönüştürme hatası: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None


# -------------------------------------------------------------
# Veri: CSV okuma ve metin çubuk grafiği
# -------------------------------------------------------------

def _csv_alan_degeri(alan, ondalik):
    """CSV alanını Petek değerine çevirir: boş alan boş, sayıya benzeyen alan sayı, gerisi metin.

    '12', '-3', '0.5' (';' ayracında '0,5') sayı olur; '0532' (baştaki sıfır), '+3', '1e5',
    '1.234,5' gibi yazımlar bilgi kaybolmasın diye metin kalır.
    """
    alan = alan.strip()
    if not alan:
        return None
    govde = alan[1:] if alan.startswith("-") else alan
    tam, ayrac_var, kesirli = govde.partition(ondalik)
    if not (tam.isascii() and tam.isdigit()) or (len(tam) > 1 and tam[0] == "0"):
        return alan
    if not ayrac_var:
        return int(alan)
    if not (kesirli.isascii() and kesirli.isdigit()):
        return alan
    return Decimal(("-" if alan.startswith("-") else "") + tam + "." + kesirli)


def _csv_coz(metin, ayrac, islev_adi, dosya_yolu=None):
    """CSV metnini başlık satırı anahtar olan sözlüklerin dizisine çevirir (csv_oku ve csv_çöz ortak)."""
    kaynak = f"'{dosya_yolu}' dosyasının" if dosya_yolu is not None else "CSV metninin"
    if ayrac is not None and (not isinstance(ayrac, str) or len(ayrac) != 1 or ayrac in "\"\r\n"):
        raise CalismaZamaniHatasi(f"'{islev_adi}' ayracı tek karakterlik bir metin olmalıdır (ör. \",\" ya da \";\").")
    if metin.startswith("﻿"):
        metin = metin[1:]
    if "\x00" in metin:
        raise CalismaZamaniHatasi(f"{kaynak} içinde NUL karakteri var; CSV metni olarak okunamadı.")
    ilk_satir, _, kalan = metin.partition("\n")
    if ilk_satir.strip().lower().startswith("sep=") and len(ilk_satir.strip()) == 5:
        # Excel'in ayraç bildirimi: ilk satır "sep=;" ise ayraç odur ve satır veriden sayılmaz.
        if ayrac is None:
            ayrac = ilk_satir.strip()[4]
        metin, ilk_satir = kalan, kalan.partition("\n")[0]
        satir_kaymasi = 1
    else:
        satir_kaymasi = 0
    if ayrac is None:
        sayilar = {a: ilk_satir.count(a) for a in (",", ";", "\t")}
        ayrac = max((",", ";", "\t"), key=lambda a: sayilar[a]) if any(sayilar.values()) else ","
    ondalik = "," if ayrac == ";" else "."
    okuyucu = csv.reader(io.StringIO(metin, newline=""), delimiter=ayrac, strict=True)
    satirlar = []
    try:
        for alanlar in okuyucu:
            if any(a.strip() for a in alanlar):   # tümüyle boş satırlar atlanır
                satirlar.append((okuyucu.line_num + satir_kaymasi, alanlar))
    except csv.Error:
        raise CalismaZamaniHatasi(
            f"{kaynak} {okuyucu.line_num + satir_kaymasi}. satırı CSV biçimine uymuyor.",
            ipucu="Tırnak içindeki alanlarda tırnağın kapandığından emin ol; alanın içindeki tırnak \"\" diye yazılır."
        ) from None
    if not satirlar:
        return []
    anahtarlar = [a.strip() for a in satirlar[0][1]]
    while anahtarlar and not anahtarlar[-1]:   # sondaki fazladan ayraçlar ("ad,yaş,")
        anahtarlar.pop()
    if "" in anahtarlar:
        raise CalismaZamaniHatasi(f"{kaynak} başlık satırında adı boş bir sütun var.",
                                  ipucu="Başlık satırındaki her sütuna bir ad ver.")
    for i, anahtar in enumerate(anahtarlar):
        if anahtar in anahtarlar[:i]:
            raise CalismaZamaniHatasi(f"{kaynak} başlık satırında '{anahtar}' sütunu birden çok kez geçiyor.",
                                      ipucu="Her sütunun adı ayrı olmalı; satırlar bu adlarla sözlüğe dönüşür.")
    sonuc = []
    for satir_no, alanlar in satirlar[1:]:
        if any(a.strip() for a in alanlar[len(anahtarlar):]):
            raise CalismaZamaniHatasi(
                f"{kaynak} {satir_no}. satırında {len(alanlar)} alan var; başlıkta {len(anahtarlar)} sütun var.",
                ipucu="Alanın içinde ayraç geçiyorsa alanı tırnak içine al: \"Ankara, Türkiye\"."
            )
        sonuc.append({anahtar: (_csv_alan_degeri(alanlar[i], ondalik) if i < len(alanlar) else None)
                      for i, anahtar in enumerate(anahtarlar)})
    return sonuc


def yerlesik_csv_coz(metin, ayrac=None):
    """CSV metnini çözer: başlık satırı anahtar olur, her satır bir sözlük olarak döner."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(f"'csv_çöz' işlevi metin bekler, {turkce_tur_adi(metin)} verildi.")
    return _csv_coz(metin, ayrac, "csv_çöz")


def yerlesik_csv_oku(dosya_yolu, ayrac=None):
    """CSV dosyasını okur: başlık satırı anahtar olur, her satır bir sözlük olarak döner."""
    if not isinstance(dosya_yolu, str):
        raise CalismaZamaniHatasi(f"Dosya yolu bir metin olmalıdır, {turkce_tur_adi(dosya_yolu)} verildi.")
    try:
        with open(dosya_yolu, "r", encoding="utf-8", newline="") as f:
            metin = f.read()
    except FileNotFoundError:
        raise CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası bulunamadı.", ipucu="Dosya yolunun ve adının doğruluğunu kontrol et.") from None
    except UnicodeDecodeError as e:
        mesaj, _ = dosya_hatasi("dosyası okunamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(
            mesaj, ipucu="Excel'de 'Farklı Kaydet' → 'CSV UTF-8 (Virgülle ayrılmış)' seçeneğiyle kaydet."
        ) from None
    except OSError as e:
        mesaj, ipucu = dosya_hatasi("dosyası okunamadı", dosya_yolu, e)
        raise CalismaZamaniHatasi(mesaj, ipucu=ipucu) from None
    except Exception as e:
        raise ic_hata_isaretle(CalismaZamaniHatasi(f"'{dosya_yolu}' dosyası okunamadı: {ilk_harf_kucuk(istisna_turkce(e))}"), e) from None
    return _csv_coz(metin, ayrac, "csv_oku", dosya_yolu)


_GRAFIK_PARCALARI = "▏▎▍▌▋▊▉"


def yerlesik_grafik_ciz(veri, genislik=40, baslik=None):
    """Sözlüğü ya da sayı dizisini yatay çubuk grafiği olarak yazdırır (düz metin, her ortamda aynı)."""
    if type(veri) is dict:
        ogeler = [(metne(k), f"'{metne(k)}'", v) for k, v in veri.items()]
    elif isinstance(veri, list):
        ogeler = [(str(i), f"[{i}]", v) for i, v in enumerate(veri)]
    else:
        raise CalismaZamaniHatasi(
            f"'grafik_çiz' işlevi sözlük ya da sayı dizisi bekler, {turkce_tur_adi(veri)} verildi.",
            ipucu="Örnek: grafik_çiz({\"elma\": 12, \"armut\": 7})"
        )
    t_genislik = tamsayiya_donustur(genislik)
    if t_genislik is None or not 1 <= t_genislik <= 200:
        raise CalismaZamaniHatasi("'grafik_çiz' işlevinde genişlik 1 ile 200 arasında bir tam sayı olmalıdır.")
    for _, yer, v in ogeler:
        if isinstance(v, bool) or not isinstance(v, (int, Decimal, Fraction)):
            raise CalismaZamaniHatasi(f"'grafik_çiz' yalnız sayıları çizer; {yer} için {turkce_tur_adi(v)} verildi.")
        if v < 0:
            raise CalismaZamaniHatasi(f"'grafik_çiz' negatif değer çizemez; {yer} için {metne(v)} verildi.")
    if not ogeler:
        raise CalismaZamaniHatasi("'grafik_çiz' için çizilecek değer yok (veri boş).")
    en_buyuk = max(Fraction(v) for _, _, v in ogeler)
    etiket_genisligi = max(len(etiket) for etiket, _, _ in ogeler)
    satirlar = [] if baslik is None else [metne(baslik)]
    for etiket, _, v in ogeler:
        # Çubuk sekizde bir karakter çözünürlüğüyle, kesin kesir aritmetiğiyle yuvarlanır (yarım yukarı).
        sekizde = 0 if en_buyuk == 0 else math.floor(Fraction(v) * t_genislik * 8 / en_buyuk + Fraction(1, 2))
        tam, artan = divmod(sekizde, 8)
        cubuk = "█" * tam + (_GRAFIK_PARCALARI[artan - 1] if artan else "")
        satirlar.append(f"{etiket.ljust(etiket_genisligi)} │{cubuk} {metne(v)}")
    ekrana_yaz("\n".join(satirlar) + "\n")
    return None


# -------------------------------------------------------------
# Metin İşleme Fonksiyonları
# -------------------------------------------------------------

def yerlesik_bol(metin, ayirici=None):
    """Metni belirtilen ayırıcıya göre bölüp liste döndürür."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi("İlk argüman bir metin olmalıdır.")
    if ayirici is None or ayirici == "":
        return metin.split()
    return metin.split(metne(ayirici))


def yerlesik_birlestir(liste, ayirici=""):
    """Dizideki metin elemanlarını belirtilen ayırıcı ile birleştirir."""
    if not isinstance(liste, (list, tuple)):
        raise CalismaZamaniHatasi("İlk argüman bir dizi olmalıdır.")
    return metne(ayirici).join(deger_metinlestir(x) for x in liste)


def yerlesik_degistir(metin, eski, yeni):
    """Metin içindeki 'eski' parçaları 'yeni' ile değiştirir."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi("İlk argüman bir metin olmalıdır.")
    return metin.replace(metne(eski), metne(yeni))


def yerlesik_kirp(metin):
    """Metnin başındaki ve sonundaki boşlukları temizler."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi("Argüman bir metin olmalıdır.")
    return metin.strip()


def yerlesik_baslar_mi(metin, onek):
    """Metnin belirtilen önek ile başlayıp başlamadığını kontrol eder."""
    if not isinstance(metin, str):
        return False
    return metin.startswith(metne(onek))


def yerlesik_biter_mi(metin, sonek):
    """Metnin belirtilen sonek ile bitip bitmediğini kontrol eder."""
    if not isinstance(metin, str):
        return False
    return metin.endswith(metne(sonek))


def yerlesik_bul(hedef, aranan, baslangic=0):
    """Aranan parçanın metindeki ya da öğenin dizideki ilk sırasını (başlangıçtan sonra) döndürür; yoksa boş döndürür."""
    if not isinstance(hedef, (str, list)):
        raise CalismaZamaniHatasi(f"'bul' işlevi bir metin ya da dizi bekliyor, {turkce_tur_adi(hedef)} verildi.")
    if isinstance(hedef, str) and not isinstance(aranan, str):
        raise CalismaZamaniHatasi(
            f"'bul' bir metnin içinde yalnız metin arayabilir, {turkce_tur_adi(aranan)} verildi.",
            ipucu="Sayıyı aramak için önce metne çevir: bul(m, metin(5))"
        )
    baslangic = _sifirdan_kucuk_olmayan(baslangic, "'bul' başlangıcı")
    if isinstance(hedef, str):
        sira = hedef.find(aranan, baslangic)
        return None if sira < 0 else sira
    return dizide_bul(hedef, aranan, min(baslangic, len(hedef)))


def yerlesik_icerir_mi(hedef, aranan):
    """Metin, dizi, küme ya da sözlüğün aranan parçayı içerip içermediğini kontrol eder."""
    if isinstance(hedef, str):
        if not isinstance(aranan, str):
            raise CalismaZamaniHatasi(
                f"'içerir_mi' bir metnin içinde yalnız metin arayabilir, {turkce_tur_adi(aranan)} verildi.",
                ipucu="Sayıyı aramak için önce metne çevir: içerir_mi(m, metin(5))"
            )
        return aranan in hedef
    if isinstance(hedef, (list, dict, Kume)):
        return icinde(aranan, hedef)
    return False


# -------------------------------------------------------------
# Türkçe Ek Uyumu (ek yerleşik işlevi)
# -------------------------------------------------------------

_BIRLER_SOZLERI = {
    1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş",
    6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"
}
_ONLAR_SOZLERI = {
    1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli",
    6: "altmış", 7: "yetmiş", 8: "seksen", 9: "doksan"
}
_BASAMAK_GRUPLARI = [
    "", "bin", "milyon", "milyar", "trilyon", "katrilyon"
]

def _tamsayi_son_kelimesi(n):
    n = abs(n)
    if n == 0:
        return "sıfır"
    b = n % 10
    if b != 0:
        return _BIRLER_SOZLERI[b]
    o = (n // 10) % 10
    if o != 0:
        return _ONLAR_SOZLERI[o]
    y = (n // 100) % 10
    if y != 0:
        return "yüz"
    temp = n // 1000
    idx = 1
    while temp > 0:
        k = temp % 1000
        if k != 0:
            if idx < len(_BASAMAK_GRUPLARI):
                return _BASAMAK_GRUPLARI[idx]
            return "bin"
        temp //= 1000
        idx += 1
    return "sıfır"

def _metin_sayi_mi(m):
    s = m.strip()
    if s.startswith(("+", "-")):
        s = s[1:]
    if not s:
        return False
    parts = s.split(".")
    if len(parts) == 1:
        return parts[0].isdigit()
    elif len(parts) == 2:
        return parts[0].isdigit() and parts[1].isdigit()
    return False

_EK_GRUPLARI = {
    "den": "ayrilma", "dan": "ayrilma", "ten": "ayrilma", "tan": "ayrilma",
    "de": "bulunma", "da": "bulunma", "te": "bulunma", "ta": "bulunma",
    "e": "yonelme", "a": "yonelme", "ye": "yonelme", "ya": "yonelme",
    "i": "belirtme", "ı": "belirtme", "u": "belirtme", "ü": "belirtme",
    "yi": "belirtme", "yı": "belirtme", "yu": "belirtme", "yü": "belirtme",
    "in": "ilgi", "ın": "ilgi", "un": "ilgi", "ün": "ilgi",
    "nin": "ilgi", "nın": "ilgi", "nun": "ilgi", "nün": "ilgi",
    "le": "vasita", "la": "vasita", "yle": "vasita", "yla": "vasita",
    "ler": "cogul", "lar": "cogul",
    "inci": "sira", "ıncı": "sira", "uncu": "sira", "üncü": "sira",
    "nci": "sira", "ncı": "sira", "ncu": "sira", "ncü": "sira",
    "er": "ulestirme", "ar": "ulestirme", "şer": "ulestirme", "şar": "ulestirme",
    "ser": "ulestirme", "sar": "ulestirme",
    "li": "nitelik", "lı": "nitelik", "lu": "nitelik", "lü": "nitelik",
    "siz": "yokluk", "sız": "yokluk", "suz": "yokluk", "süz": "yokluk",
}

_KALIN_UNLULER = "aıouâû"
_INCE_UNLULER = "eiöüî"
_TUM_UNLULER = _KALIN_UNLULER + _INCE_UNLULER
_SERT_UNSUZLER = "fstkçşhp"

# Ek tabloları tek kaynaktır: C çalışma anı bunlardan üretilir (c_arka_uc.c_ek_yardimcilari), tarayıcı
# motorundaki kopyaların aynı kaldığını test_ogretici_motor sınar.

# Çok heceli olup yumuşamayan sözcükler. Tek heceliler zaten yumuşamaz (top, saç, park); yumuşayan tek
# heceliler _YUMUSAYAN_TEK_HECELILER'de.
_YUMUSAMAYAN_KELIMELER = {
    # Arapça kökenli
    "hukuk", "evrak", "ahlak", "merak", "ittifak", "tebrik", "tahrik", "tetkik", "tasdik", "teşvik",
    "tespit", "devlet", "millet", "sanat", "hayat", "saat", "hakikat", "dikkat", "şefkat", "ticaret",
    "seyahat", "cesaret", "adalet", "ziyaret", "kuvvet", "hareket", "hizmet", "memleket", "sohbet",
    "nöbet", "işaret", "fırsat", "cennet", "nimet", "şikayet", "cinayet", "vilayet", "emanet",
    "felaket", "nasihat", "itaat", "kanaat", "cemaat", "sıhhat", "teşkilat", "talimat", "ihracat",
    "ithalat",
    # Batı kökenli
    "sepet", "kaset", "paket", "bilet", "ceket", "tablet", "internet", "robot", "market", "pilot",
    "roket", "omlet", "tuvalet", "bisiklet", "etiket", "kravat", "komut", "format",
    # Türkçe
    "bulut", "anıt", "taşıt", "yapıt", "konut", "ölçüt", "yaşıt", "kanıt", "yakıt",
}

# Tek heceli olup yumuşayan sözcükler (kap → kabı, renk → rengi, grup → grubu)
_YUMUSAYAN_TEK_HECELILER = {
    "kap", "dip", "cep", "kalp", "harp", "grup", "klip", "grip",
    "uç", "güç", "taç", "genç", "borç", "tunç",
    "tat", "but", "yurt", "kurt", "dert", "dört", "cilt", "art", "bant", "bent", "ant", "fert",
    "gök", "çok", "blok", "plak", "renk", "denk", "cenk",
}

_INCE_EK_ALAN_KELIMELER = {
    "kalp", "saat", "harf", "dikkat", "şefkat", "hakikat", "seyahat", "nasihat", "itaat", "kanaat",
    "cemaat", "sıhhat", "vaat",
    "alkol", "rol", "gol", "sembol", "kontrol", "petrol", "protokol",
    "normal", "kabul", "meşgul", "usul", "meçhul", "mahsul", "hayal", "ideal", "hal", "meal",
    "ihtimal", "istiklal", "istikbal", "misal", "emsal", "terminal", "sinyal", "metal", "final",
    "festival", "orijinal", "moral", "kristal", "lokal", "santral", "general",
}

# Ünlüyle başlayan çekim ekinde son hecesindeki ünlüyü düşüren sözcükler (isim → ismi, şehir → şehre)
_UNLU_DUSUREN_KELIMELER = {
    "isim", "resim", "şehir", "fikir", "akıl", "ağız", "burun", "oğul", "alın", "gönül", "beyin",
    "boyun", "omuz", "ömür", "sabır", "nehir", "zehir", "emir", "metin", "kısım", "kayıt", "kayıp",
    "vakit", "hüküm", "şekil", "asıl", "nesil", "keşif", "göğüs", "karın", "devir", "nabız",
}

# Türkçe sözcük sonunda bulunabilen ünsüz çiftleri. Büyük harfli sözcük bunlardan biriyle bitiyorsa
# sözcük gibi okunur (TÜRK'e, AŞK'a); bitmiyorsa kısaltma sayılıp harf harf okunur (ABD'ye, AKP'nin).
_SOZCUK_SONU_UNSUZ_CIFTLERI = {
    "rç", "rd", "rf", "rg", "rj", "rk", "rm", "rn", "rp", "rs", "rş", "rt", "rz",
    "lf", "lk", "lm", "lp", "ls", "lt", "nç", "nd", "ng", "nk", "ns", "nt", "nz",
    "sk", "sp", "st", "şk", "şt", "ft", "ht", "ks", "kt", "ps", "pt", "mp",
    "yb", "yh", "yt", "yz", "zk", "zm",
}

# Kısaltmada geçebilen harfler (Türk abecesi ve q, w, x); harf adı ünsüze "e" eklenerek okunur (be, ke)
_KISALTMA_HARFLERI = frozenset("abcçdefgğhıijklmnoöprsştuüvyzqwx")
_HARF_ADI_OZEL = {"q": "kü", "w": "ve", "x": "iks"}


def _hece_sayisi(kelime):
    return sum(1 for c in kelime if c in _TUM_UNLULER)


def _kisaltma_mi(kelime):
    """Yalnız büyük harflerden oluşan sözcük (TDK, ABD, NATO, B): ekleri her zaman kesmeyle ayrılır."""
    if not kelime:
        return False
    for c in kelime:
        k = turkce_kucuk(c)
        if k == c or k not in _KISALTMA_HARFLERI:
            return False
    return True


def _harf_harf_okunur_mu(k):
    """k: küçük harfe çevrilmiş kısaltma. Ünsüzle biten kısaltma ünlüsüzse, iki harfliyse ya da Türkçe
    sözcük sonunda bulunmayan bir ünsüz çiftiyle bitiyorsa harf harf okunur (TDK'ye, AB'nin, ABD'de);
    öteki kısaltmalar sözcük gibi okunur (NATO'ya, TÜBİTAK'a, MEB'e)."""
    if k[-1] in _TUM_UNLULER:
        return False
    if len(k) <= 2 or not any(c in _TUM_UNLULER for c in k):
        return True
    return k[-2] not in _TUM_UNLULER and k[-2:] not in _SOZCUK_SONU_UNSUZ_CIFTLERI


def _yumusar_mi(kelime, govde):
    """Ünlüyle başlayan ekten önce sondaki p, ç, t, k yumuşar mı? kelime: küçük harfli sözcük;
    govde: ünlü düşmesinden sonraki biçimi (kayıt → kayt)."""
    if kelime in _YUMUSAYAN_TEK_HECELILER:
        return True
    if kelime in _YUMUSAMAYAN_KELIMELER or _hece_sayisi(kelime) < 2:
        return False  # tek heceliler çoğunlukla yumuşamaz: top, saç, park
    if kelime.endswith(("iyet", "iyat")):
        return False  # cumhuriyet, edebiyat
    if len(govde) < 2:
        return True
    onceki = govde[-2]
    if onceki in _SERT_UNSUZLER:
        return False  # test, turist, aşk: sert ünsüzden sonra yumuşama olmaz
    # ğ ünsüzden sonra gelmez (park, kırk); nk ise ng olur (ahenk → ahengi)
    return not (govde[-1] == "k" and onceki not in _TUM_UNLULER and onceki != "n")

def _ek_tamsayi(rakamlar):
    """isdigit() geçen ama int() ile okunamayan rakamlar (ör. '²') için Türkçe hata; C çalışma anı aynı iletiyi verir."""
    try:
        return int(rakamlar)
    except ValueError:
        raise CalismaZamaniHatasi(f"'{rakamlar}' tam sayıya çevrilemez.") from None


def yerlesik_ek(deger, ek_adi):
    """Değere Türkçe ses uyumuna göre doğru eki ekler ve metin döndürür."""
    ek_str = turkce_kucuk(metne(ek_adi).strip())
    if ek_str not in _EK_GRUPLARI:
        raise CalismaZamaniHatasi(
            f"'{metne(ek_adi)}' tanınan bir ek değil.",
            ipucu="Kullanılabilecek ekler: den, de, e, i, in, le, ler, inci, şer, li, siz"
        )

    grup = _EK_GRUPLARI[ek_str]

    if isinstance(deger, Fraction):
        metin_deger = metne(deger)
        sayi_mi = True
    elif isinstance(deger, (int, float, Decimal)) and not isinstance(deger, bool):
        metin_deger = deger_metinlestir(deger)
        sayi_mi = True
    else:
        metin_deger = metne(deger)  # Petek'in metin biçimi: doğru, boş, [1, 2] (Python str() değil)
        sayi_mi = _metin_sayi_mi(metin_deger)

    if isinstance(deger, Fraction):
        # Kesir önce paydasıyla okunur (3/4: "dörtte üç"); ek, son okunan sözcüğe, yani paya uyar.
        son_kelime = _tamsayi_son_kelimesi(abs(deger.numerator))
    elif sayi_mi:
        s = metin_deger.strip()
        if "." in s:
            ondalik = s.split(".")[1]
            if _ek_tamsayi(ondalik) == 0:
                son_kelime = "sıfır"
            else:
                son_kelime = _tamsayi_son_kelimesi(_ek_tamsayi(ondalik))
        else:
            tam_sayi = _ek_tamsayi(s.lstrip("+"))
            son_kelime = _tamsayi_son_kelimesi(tam_sayi)
    else:
        kelimeler = metin_deger.strip().split()
        son_kelime = kelimeler[-1] if kelimeler else ""

    son_kelime_k = turkce_kucuk(son_kelime)
    kisaltma = not sayi_mi and _kisaltma_mi(son_kelime)
    okunus = son_kelime_k
    if kisaltma and _harf_harf_okunur_mu(son_kelime_k):
        # Harf harf okunan kısaltmada ek son harfin adına uyar: TDK → "te-de-ke" → TDK'ye
        okunus = _HARF_ADI_OZEL.get(son_kelime_k[-1], son_kelime_k[-1] + "e")
    son_harf = ""
    for c in reversed(okunus):
        if c.isalpha():
            son_harf = c
            break
    if not son_harf and okunus:
        son_harf = okunus[-1]

    son_unlu = ""
    for c in reversed(okunus):
        if c in _TUM_UNLULER:
            son_unlu = c
            break
    if not son_unlu:
        son_unlu = "e"
    elif son_kelime_k in _INCE_EK_ALAN_KELIMELER:
        son_unlu = "ü" if son_unlu in "ouû" else "e"

    son_harf_unlu_mu = son_harf in _TUM_UNLULER
    son_harf_sert_mi = son_harf in _SERT_UNSUZLER
    son_unlu_kalin_mi = son_unlu in _KALIN_UNLULER

    if grup == "ayrilma":
        unsuz = "t" if son_harf_sert_mi else "d"
        unlu = "a" if son_unlu_kalin_mi else "e"
        uretilen_ek = unsuz + unlu + "n"
    elif grup == "bulunma":
        unsuz = "t" if son_harf_sert_mi else "d"
        unlu = "a" if son_unlu_kalin_mi else "e"
        uretilen_ek = unsuz + unlu
    elif grup == "yonelme":
        kaynastirma = "y" if son_harf_unlu_mu else ""
        unlu = "a" if son_unlu_kalin_mi else "e"
        uretilen_ek = kaynastirma + unlu
    elif grup == "belirtme":
        kaynastirma = "y" if son_harf_unlu_mu else ""
        if son_unlu in "aıâ":
            unlu = "ı"
        elif son_unlu in "eiî":
            unlu = "i"
        elif son_unlu in "ouû":
            unlu = "u"
        else:
            unlu = "ü"
        uretilen_ek = kaynastirma + unlu
    elif grup == "ilgi":
        kaynastirma = "n" if son_harf_unlu_mu else ""
        if son_unlu in "aıâ":
            unlu = "ın"
        elif son_unlu in "eiî":
            unlu = "in"
        elif son_unlu in "ouû":
            unlu = "un"
        else:
            unlu = "ün"
        uretilen_ek = kaynastirma + unlu
    elif grup == "vasita":
        kaynastirma = "y" if son_harf_unlu_mu else ""
        unlu = "la" if son_unlu_kalin_mi else "le"
        uretilen_ek = kaynastirma + unlu
    elif grup == "cogul":
        uretilen_ek = "lar" if son_unlu_kalin_mi else "ler"
    elif grup == "sira":
        if son_unlu in "aıâ":
            dar = "ı"
        elif son_unlu in "eiî":
            dar = "i"
        elif son_unlu in "ouû":
            dar = "u"
        else:
            dar = "ü"
        uretilen_ek = f"nc{dar}" if son_harf_unlu_mu else f"{dar}nc{dar}"
    elif grup == "ulestirme":
        kaynastirma = "ş" if son_harf_unlu_mu else ""
        unlu = "ar" if son_unlu_kalin_mi else "er"
        uretilen_ek = kaynastirma + unlu
    elif grup == "nitelik":
        if son_unlu in "aıâ":
            dar = "ı"
        elif son_unlu in "eiî":
            dar = "i"
        elif son_unlu in "ouû":
            dar = "u"
        else:
            dar = "ü"
        uretilen_ek = f"l{dar}"
    elif grup == "yokluk":
        if son_unlu in "aıâ":
            dar = "ı"
        elif son_unlu in "eiî":
            dar = "i"
        elif son_unlu in "ouû":
            dar = "u"
        else:
            dar = "ü"
        uretilen_ek = f"s{dar}z"

    ozel_ad_mi = bool(metin_deger and metin_deger[0].isalpha() and metin_deger[0] == turkce_buyuk(metin_deger[0]))
    # Özel adlarda yapım ekleri ve çokluk eki kesmesiz (Ankaralı, Ahmetler); sayı ve kısaltmada hep kesme (1990'lar, ABD'li)
    yapim_kesmesiz = grup in ("ulestirme", "nitelik", "yokluk", "cogul")
    kesme = "'" if (sayi_mi or kisaltma or (ozel_ad_mi and not yapim_kesmesiz)) else ""

    if (not sayi_mi and not ozel_ad_mi and not kisaltma and grup in ("yonelme", "belirtme", "ilgi", "sira", "ulestirme")
            and not son_harf_unlu_mu):
        if metin_deger and turkce_kucuk(metin_deger[-1]) == son_harf:
            govde = son_kelime_k
            if grup in ("yonelme", "belirtme", "ilgi") and son_kelime_k in _UNLU_DUSUREN_KELIMELER:
                metin_deger = metin_deger[:-2] + metin_deger[-1]  # isim → ism-i, şehir → şehr-e
                govde = son_kelime_k[:-2] + son_kelime_k[-1]
            if govde[-1] in ("p", "ç", "t", "k") and _yumusar_mi(son_kelime_k, govde):
                yumusak = "g" if govde.endswith("nk") else {"p": "b", "ç": "c", "t": "d", "k": "ğ"}[govde[-1]]
                metin_deger = metin_deger[:-1] + yumusak

    return f"{metin_deger}{kesme}{uretilen_ek}"


# -------------------------------------------------------------
# Dizi İşleme: sırala, eşle, süz (isimsiz işlevlerle: n => n * 2)
# -------------------------------------------------------------

def _dizi_ogeleri(koleksiyon, islev_adi):
    if isinstance(koleksiyon, (list, str, Kume)):
        return list(koleksiyon)
    ipucu = f"'{islev_adi}()' dizi veya metin ile kullanılır."
    if isinstance(koleksiyon, dict):
        ipucu += " Sözlükler için anahtarlar(sözlük) veya değerler(sözlük) kullanabilirsin."
    raise CalismaZamaniHatasi(f"{turkce_tur_adi(koleksiyon)} türü üzerinde '{islev_adi}' yapılamaz.", ipucu=ipucu)


def _islev_mi_kontrol(islev, islev_adi, ornek):
    if not callable(islev):
        raise CalismaZamaniHatasi(
            f"'{islev_adi}' işlevinin ikinci argümanı bir işlev olmalıdır, {turkce_tur_adi(islev)} verildi.",
            ipucu=f"Örnek: {ornek}"
        )


def yerlesik_sirala(koleksiyon, anahtar=None, ters=None):
    """Elemanları Türkçe alfabe / sayı sırasına göre dizilmiş yeni bir dizi döndürür.

    sırala(d), sırala(d, doğru) (büyükten küçüğe), sırala(d, ö => ö["not"]), sırala(d, ö => ö["not"], doğru)
    """
    if isinstance(anahtar, bool) and ters is None:
        anahtar, ters = None, anahtar
    ters_bayrak = False if ters is None else bool(ters)
    ogeler = _dizi_ogeleri(koleksiyon, "sırala")
    if anahtar is not None:
        _islev_mi_kontrol(anahtar, "sırala", 'sırala(öğrenciler, ö => ö["not"])')

    degerler = ogeler if anahtar is None else [anahtar(oge) for oge in ogeler]
    try:
        anahtarlar = [sira_anahtari(d) if isinstance(d, (str, list)) else d for d in degerler]
    except RecursionError:
        anahtarlar = [SiraCifti(d) for d in degerler]

    try:
        sirali_indeksler = sorted(range(len(ogeler)), key=anahtarlar.__getitem__, reverse=ters_bayrak)
    except TypeError:
        tur_kumeleri = {turkce_tur_adi(d) for d in degerler}
        if len(tur_kumeleri) > 1:
            raise CalismaZamaniHatasi(
                "Farklı türdeki değerler birlikte sıralanamaz (örneğin sayı ile metin).",
                ipucu="Sıralanacak dizideki elemanların hepsi sayı ya da hepsi metin olmalıdır."
            )
        ilk_tur = turkce_tur_adi(degerler[0]) if degerler else "nesne"
        raise CalismaZamaniHatasi(
            f"'{ilk_tur}' türündeki değerler sıralanamaz.",
            ipucu="Sıralama yapabilmek için sıralanabilir değerler (sayı veya metin) kullanmalı veya bir anahtar işlevi belirtmelisin."
        )

    return [ogeler[i] for i in sirali_indeksler]


def yerlesik_esle(koleksiyon, islev):
    """Her elemana işlevi uygular, sonuçları yeni bir dizi olarak döndürür: eşle([1, 2], n => n * 10)"""
    ogeler = _dizi_ogeleri(koleksiyon, "eşle")
    _islev_mi_kontrol(islev, "eşle", "eşle(sayılar, n => n * 2)")
    return [islev(oge) for oge in ogeler]


def yerlesik_suz(koleksiyon, islev):
    """İşlevin doğru döndürdüğü elemanlardan yeni bir dizi oluşturur: süz(notlar, n => n >= 50)"""
    ogeler = _dizi_ogeleri(koleksiyon, "süz")
    _islev_mi_kontrol(islev, "süz", "süz(notlar, n => n >= 50)")
    return [oge for oge in ogeler if islev(oge)]


def yerlesik_siralan(dizi, anahtar=None, ters=None):
    """Diziyi yerinde sıralar ve dizinin kendisini döndürür."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"'sıralan' işlevi yalnızca dizi üzerinde çalışır, {turkce_tur_adi(dizi)} verildi.",
            ipucu="Metin gibi değişmez türler için 'sırala()' kullanabilirsin."
        )
    if anahtar is not None and not (isinstance(anahtar, bool) and ters is None):
        _islev_mi_kontrol(anahtar, "sıralan", 'sıralan(öğrenciler, ö => ö["not"])')
    sirali = yerlesik_sirala(dizi, anahtar=anahtar, ters=ters)
    dizi[:] = sirali
    return dizi


def yerlesik_suzul(dizi, islev):
    """Diziyi işlevin doğru döndürdüğü elemanlarla yerinde günceller ve dizinin kendisini döndürür."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"'süzül' işlevi yalnızca dizi üzerinde çalışır, {turkce_tur_adi(dizi)} verildi.",
            ipucu="Metin gibi değişmez türler için 'süz()' kullanabilirsin."
        )
    _islev_mi_kontrol(islev, "süzül", "süzül(notlar, n => n >= 50)")
    dizi[:] = yerlesik_suz(dizi, islev)
    return dizi


# -------------------------------------------------------------
# Yerleşik Yüklem (Predicate) İşlevleri (Öneri 11.2)
# -------------------------------------------------------------

def _sayi_arguman_denetle(deger, islev_adi):
    if isinstance(deger, bool) or not isinstance(deger, (int, float, Decimal, Fraction)):
        raise sayi_beklenir(f"'{islev_adi}' işlevi bir sayı bekliyor, {turkce_tur_adi(deger)} verildi.", deger)


def yerlesik_cift_mi(sayi):
    """Sayı tam sayıysa ve 2'ye tam bölünüyorsa True, kesirliyse False döndürür."""
    _sayi_arguman_denetle(sayi, "çift_mi")
    tam = tamsayiya_donustur(sayi)
    if tam is None:
        return False
    return tam % 2 == 0


def yerlesik_tek_mi(sayi):
    """Sayı tam sayıysa ve 2'ye bölünmüyorsa True, kesirliyse False döndürür."""
    _sayi_arguman_denetle(sayi, "tek_mi")
    tam = tamsayiya_donustur(sayi)
    if tam is None:
        return False
    return tam % 2 != 0


def yerlesik_asal_mi(sayi):
    """Sayı >= 2 asal tam sayı ise True, diğer tüm sayılarda False döndürür."""
    _sayi_arguman_denetle(sayi, "asal_mı")
    tam = tamsayiya_donustur(sayi)
    if tam is None or tam < 2:
        return False
    if tam == 2:
        return True
    if tam % 2 == 0:
        return False
    sinir = math.isqrt(tam)
    for bolen in range(3, sinir + 1, 2):
        if tam % bolen == 0:
            return False
    return True


def yerlesik_pozitif_mi(sayi):
    """Sayı > 0 ise True, <= 0 ise False döndürür."""
    _sayi_arguman_denetle(sayi, "pozitif_mi")
    return sayi > 0


def yerlesik_negatif_mi(sayi):
    """Sayı < 0 ise True, >= 0 ise False döndürür."""
    _sayi_arguman_denetle(sayi, "negatif_mi")
    return sayi < 0


def yerlesik_tam_mi(deger):
    """Değer bool hariç int veya kesirsiz Decimal/float ise True, aksi halde False döndürür."""
    return tamsayiya_donustur(deger) is not None


def yerlesik_bos_mu(deger):
    """Değer None (boş), '', [], {} ya da boş küme ise True, aksi halde False döndürür."""
    if deger is None:
        return True
    if isinstance(deger, (str, list, dict, Kume)) and len(deger) == 0:
        return True
    return False


def yerlesik_hatali_mi(deger):
    """Sonuç değerinin hatalı olup olmadığını döndürür."""
    if isinstance(deger, SistemSonuc):
        return not deger.basarili
    return False


def yerlesik_hata_al(deger):
    """Hatalı bir Sonuç değerinden hata değerini alır; başarılıysa hata fırlatır."""
    if isinstance(deger, SistemSonuc) and not deger.basarili:
        return deger.hata
    raise CalismaZamaniHatasi(
        "Başarılı bir 'Sonuç' değerinden 'hata_al' ile hata alınamaz.",
        ipucu="Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
    )


def yerlesik_deger_al(deger):
    """Belki veya Sonuç değerinden asıl değeri alır; boş veya hatalıysa hata fırlatır."""
    if isinstance(deger, SistemSonuc):
        if not deger.basarili:
            raise CalismaZamaniHatasi(
                "Hatalı bir 'Sonuç' değerinden 'değer_al' ile değer alınamaz.",
                ipucu="Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
            )
        return deger.deger
    if deger is None:
        raise CalismaZamaniHatasi(
            "'boş' olan bir 'belki' değerinden 'değer_al' ile değer alınamaz.",
            ipucu="Önce 'boş_mu(x)' ile denetle ya da 'x boşsa varsayılan' kullan."
        )
    return deger


def yerlesik_sayi_mi(deger):
    """Değer bir sayı (bool hariç int, float, Decimal, kesir) ise True döndürür."""
    return not isinstance(deger, bool) and isinstance(deger, (int, float, Decimal, Fraction))


def yerlesik_metin_mi(deger):
    """Değer bir metin ise True döndürür."""
    return isinstance(deger, str)


def yerlesik_dizi_mi(deger):
    """Değer bir dizi (liste) ise True döndürür."""
    return isinstance(deger, list)


def yerlesik_sozluk_mu(deger):
    """Değer bir sözlük ise True döndürür."""
    return isinstance(deger, dict)


def yerlesik_mantik_mi(deger):
    """Değer bir mantıksal değer (doğru/yanlış) ise True döndürür."""
    return isinstance(deger, bool)


# -------------------------------------------------------------
# Veri Akışı ve Koleksiyon Cebiri Yerleşikleri (Öneri 11.2)
# -------------------------------------------------------------

def _sayi_normalize(deger, islev_adi):
    if isinstance(deger, bool) or not isinstance(deger, (int, float, Decimal, Fraction)):
        raise sayi_beklenir(f"'{islev_adi}' işlevi yalnızca sayılarla çalışır, {turkce_tur_adi(deger)} verildi.", deger)
    if isinstance(deger, float):
        return Decimal(str(deger))
    return deger


def _topla(ogeler, baslangic, islev_adi):
    sonuc = _sayi_normalize(baslangic, islev_adi)
    for el in ogeler:
        sonuc = islem(sonuc, "+", _sayi_normalize(el, islev_adi))
    return sonuc


def yerlesik_toplam(dizi, baslangic=0):
    """Dizideki (ya da kümedeki) sayıların toplamını döndürür."""
    if isinstance(dizi, Kume):
        dizi = list(dizi)
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(f"'toplam' işlevi bir dizi bekliyor, {turkce_tur_adi(dizi)} verildi.")
    return _topla(dizi, baslangic, "toplam")


def yerlesik_carpim(dizi, baslangic=1):
    """Dizideki (ya da kümedeki) sayıların çarpımını döndürür."""
    if isinstance(dizi, Kume):
        dizi = list(dizi)
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(f"'çarpım' işlevi bir dizi bekliyor, {turkce_tur_adi(dizi)} verildi.")
    sonuc = _sayi_normalize(baslangic, "çarpım")
    for el in dizi:
        norm_el = _sayi_normalize(el, "çarpım")
        sonuc = islem(sonuc, "*", norm_el)
    return sonuc


def yerlesik_ortalama(dizi):
    """Sayı dizisinin (ya da kümesinin) aritmetik ortalamasını döndürür."""
    if isinstance(dizi, Kume):
        dizi = list(dizi)
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(f"'ortalama' işlevi bir dizi bekliyor, {turkce_tur_adi(dizi)} verildi.")
    if not dizi:
        raise CalismaZamaniHatasi("Boş dizinin ortalaması hesaplanamaz.")
    return islem(_topla(dizi, 0, "ortalama"), "/", len(dizi))


def _en_uc_bul(dizi, anahtar, islev_adi, en_buyuk_mu):
    # İki argümanlı kullanım desteği: en_büyük(a, b) veya en_küçük(a, b)
    if not isinstance(dizi, list) and anahtar is not None and not callable(anahtar):
        islec = ">" if en_buyuk_mu else "<"
        return dizi if islem(dizi, islec, anahtar) else anahtar

    ogeler = _dizi_ogeleri(dizi, islev_adi)
    if not ogeler:
        raise CalismaZamaniHatasi(f"Boş dizide '{islev_adi}' eleman bulunamaz.")
    if anahtar is not None:
        _islev_mi_kontrol(anahtar, islev_adi, f'{islev_adi}(öğrenciler, ö => ö["not"])')

    en_iyi_oge = ogeler[0]
    en_iyi_deger = anahtar(en_iyi_oge) if anahtar is not None else en_iyi_oge
    islec = ">" if en_buyuk_mu else "<"
    for oge in ogeler[1:]:
        deger = anahtar(oge) if anahtar is not None else oge
        if islem(deger, islec, en_iyi_deger):
            en_iyi_oge = oge
            en_iyi_deger = deger
    return en_iyi_oge


def yerlesik_bayt_sayisi(metin):
    """Metnin UTF-8 bayt sayısını verir ('şeker' -> 6, 'çiçek' -> 7)."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'bayt_sayısı' bir metin bekliyor, {turkce_tur_adi(metin)} verildi.",
            ipucu="'bayt_sayısı(metin)' şeklinde kullan."
        )
    return len(metin.encode("utf-8"))


def yerlesik_baytlar(metin):
    """Metnin UTF-8 bayt dizisini döndürür (1-tabanlı liste)."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'baytlar' bir metin bekliyor, {turkce_tur_adi(metin)} verildi.",
            ipucu="'baytlar(metin)' şeklinde kullan."
        )
    return list(metin.encode("utf-8"))


def yerlesik_karakter_sayisi(metin):
    """Metnin Unicode karakter (skaler değer) sayısını verir ('şeker' -> 5)."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'karakter_sayısı' bir metin bekliyor, {turkce_tur_adi(metin)} verildi.",
            ipucu="'karakter_sayısı(metin)' şeklinde kullan."
        )
    return len(metin)


def yerlesik_karakterler(metin):
    """Metni tek karakterlik metinlerden oluşan bir dizi olarak döndürür."""
    if not isinstance(metin, str):
        raise CalismaZamaniHatasi(
            f"'karakterler' bir metin bekliyor, {turkce_tur_adi(metin)} verildi.",
            ipucu="'karakterler(metin)' şeklinde kullan."
        )
    return list(metin)


def yerlesik_yakin_mi(a, b, tolerans=Decimal("0.000000001")):
    """
    İki sayının verilen tolerans dahilinde birbirine yakın olup olmadığını denetler.
    Formül: |a - b| <= tolerans * en_büyük(1, |a|, |b|)
    Eğitim kipinde Decimal ve float değerlerle çalışır.
    """
    sayi_mi_kontrol(a, b, "yakın_mı")
    if not isinstance(tolerans, (int, float, Decimal, Fraction)):
        raise sayi_beklenir(f"'yakın_mı' toleransı bir sayı olmalıdır, {turkce_tur_adi(tolerans)} verildi.", tolerans)
    a, b, tolerans = _kesir_ondalik(a), _kesir_ondalik(b), _kesir_ondalik(tolerans)
    if isinstance(a, float) or isinstance(b, float) or isinstance(tolerans, float):
        fa = float(a)
        fb = float(b)
        ftol = float(tolerans)
        fark = abs(fa - fb)
        esik = ftol * max(1.0, abs(fa), abs(fb))
        return fark <= esik
    else:
        da = Decimal(int(a)) if isinstance(a, int) else a
        db = Decimal(int(b)) if isinstance(b, int) else b
        dtol = Decimal(int(tolerans)) if isinstance(tolerans, int) else tolerans
        fark = abs(da - db)
        esik = dtol * max(Decimal(1), abs(da), abs(db))
        return fark <= esik


def _kes_hesapla(a, b, islem_adi):
    sayi_mi_kontrol(a, b, islem_adi)
    a_tam, b_tam = tam_argumanlar(islem_adi, a, b)
    if b_tam == 0:
        raise CalismaZamaniHatasi(
            "Sıfıra bölme hatası: bölen sıfır olamaz.",
            ipucu="Bölenin sıfırdan farklı bir değer olduğundan emin ol."
        )
    q = abs(a_tam) // abs(b_tam)
    if (a_tam < 0) ^ (b_tam < 0):
        q = -q
    kalan = a_tam - b_tam * q
    return q, kalan


def yerlesik_kes_bol(a, b):
    """Sıfıra doğru kesen tam bölme. kes_böl(-7, 2) == -3."""
    q, _ = _kes_hesapla(a, b, "kes_böl")
    return q


def yerlesik_kes_kalan(a, b):
    """Sıfıra doğru kesen bölmenin kalanı. kes_kalan(-7, 2) == -1."""
    _, kalan = _kes_hesapla(a, b, "kes_kalan")
    return kalan


def yerlesik_en_buyuk(dizi, anahtar=None):
    """Dizinin en büyük elemanını (Türkçe metin ve sayı sıralamasıyla uyumlu) döndürür."""
    return _en_uc_bul(dizi, anahtar, "en_büyük", en_buyuk_mu=True)


def yerlesik_en_kucuk(dizi, anahtar=None):
    """Dizinin en küçük elemanını (Türkçe metin ve sayı sıralamasıyla uyumlu) döndürür."""
    return _en_uc_bul(dizi, anahtar, "en_küçük", en_buyuk_mu=False)


def yerlesik_tekil(dizi):
    """Sırayı koruyarak dizideki tekrarlanan öğeleri çıkarır."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(f"'tekil' işlevi bir dizi bekliyor, {turkce_tur_adi(dizi)} verildi.")
    sonuc = []
    gorulen_hashli = set()
    gorulen_hashsiz = []
    for oge in dizi:
        tur_etiketi = "mantik" if isinstance(oge, bool) else ("sayi" if isinstance(oge, (int, float, Decimal, Fraction)) else type(oge))
        anahtar = (tur_etiketi, oge)
        try:
            if anahtar not in gorulen_hashli:
                gorulen_hashli.add(anahtar)
                sonuc.append(oge)
        except TypeError:
            if dizide_bul(gorulen_hashsiz, oge) is None:
                gorulen_hashsiz.append(oge)
                sonuc.append(oge)
    return sonuc


def yerlesik_tekilles(dizi):
    """Dizideki tekrarlanan öğeleri sırayı koruyarak yerinde çıkarır ve dizinin kendisini döndürür."""
    if not isinstance(dizi, list):
        raise CalismaZamaniHatasi(
            f"'tekilleş' işlevi yalnızca dizi üzerinde çalışır, {turkce_tur_adi(dizi)} verildi."
        )
    dizi[:] = yerlesik_tekil(dizi)
    return dizi


def yerlesik_say(dizi, olcut=_VERILMEDI):
    """Ölçüt verilmemişse uzunluğu; işlevse ölçütü sağlayanların sayısını; değerse ('boş' da) eşit eleman sayısını döndürür."""
    if olcut is _VERILMEDI:
        if isinstance(dizi, (list, str, dict, Kume)):
            return len(dizi)
        raise CalismaZamaniHatasi(f"'say' işlevi dizi, metin, sözlük veya küme bekliyor, {turkce_tur_adi(dizi)} verildi.")
    ogeler = _dizi_ogeleri(dizi, "say")
    if callable(olcut):
        return sum(1 for x in ogeler if dogru_mu(olcut(x)))
    if isinstance(dizi, str) and isinstance(olcut, str):
        return dizi.count(olcut)
    if yapi_mi(olcut):
        return sum(1 for x in ogeler if esit_mi(x, olcut))
    return sum(1 for x in ogeler if (isinstance(x, bool) == isinstance(olcut, bool)) and x == olcut)


def yerlesik_grupla(dizi, anahtar):
    """'anahtar(x)' işlevinin döndürdüğü değere göre elemanları sözlükte gruplar."""
    ogeler = _dizi_ogeleri(dizi, "grupla")
    _islev_mi_kontrol(anahtar, "grupla", "grupla(sayılar, x => x % 2)")
    sonuc = {}
    for oge in ogeler:
        k = anahtar(oge)
        try:
            if k not in sonuc:
                sonuc[k] = []
            sonuc[k].append(oge)
        except TypeError:
            raise CalismaZamaniHatasi(f"Gruplama anahtarı olarak {turkce_tur_adi(k)} türü kullanılamaz.")
    return sonuc


def yerlesik_hepsi_mi(dizi, olcut=None):
    """Tüm elemanlar (veya ölçüt(eleman)) doğru ise True döndürür."""
    ogeler = _dizi_ogeleri(dizi, "hepsi_mi")
    if olcut is not None:
        _islev_mi_kontrol(olcut, "hepsi_mi", "hepsi_mi(sayılar, x => x > 0)")
        return all(dogru_mu(olcut(x)) for x in ogeler)
    return all(dogru_mu(x) for x in ogeler)


def yerlesik_herhangi_mi(dizi, olcut=None):
    """En az bir eleman (veya ölçüt(eleman)) doğru ise True döndürür."""
    ogeler = _dizi_ogeleri(dizi, "herhangi_mi")
    if olcut is not None:
        _islev_mi_kontrol(olcut, "herhangi_mi", "herhangi_mi(sayılar, x => x > 0)")
        return any(dogru_mu(olcut(x)) for x in ogeler)
    return any(dogru_mu(x) for x in ogeler)


def yerlesik_hata_firlat(mesaj="Bir hata oluştu."):
    """Programda bilerek bir hata oluşturur; 'dene ... yakala' ile yakalanabilir."""
    raise CalismaZamaniHatasi(mesaj if isinstance(mesaj, str) else deger_metinlestir(mesaj))


def yerlesik_dogrula(kosul=_VARSAYILAN_YOK, mesaj=None, **ek):
    """Koşulun doğruluğunu denetler; yanlış ise DogrulamaHatasi fırlatır."""
    if kosul is _VARSAYILAN_YOK:
        if "koşul" in ek:
            kosul = ek.pop("koşul")
        elif "kosul" in ek:
            kosul = ek.pop("kosul")
        else:
            raise CalismaZamaniHatasi("'doğrula' işlevi en az 1 parametre bekliyor, ancak 0 verildi.")
    if ek:
        raise CalismaZamaniHatasi(f"'doğrula' işlevinin '{next(iter(ek))}' adlı bir parametresi yok.")
    if dogru_mu(kosul):
        return None
    if mesaj is None:
        hata_metni = "Doğrulama başarısız."
    elif isinstance(mesaj, str):
        hata_metni = mesaj
    else:
        hata_metni = deger_metinlestir(mesaj)
    raise DogrulamaHatasi(hata_metni)


# -------------------------------------------------------------
# Matematik ve Zaman Fonksiyonları
# -------------------------------------------------------------

def yerlesik_zaman():
    """Mevcut sistem zamanını 'YIL-AY-GÜN SAAT:DAKİKA:SANİYE' formatında metin olarak döndürür."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def yerlesik_tarih():
    """Bugünün tarihini (yerel saat) 'YIL-AY-GÜN' biçiminde metin olarak döndürür."""
    return datetime.datetime.now().strftime("%Y-%m-%d")


def yerlesik_zaman_damgasi():
    """Saniye cinsinden Unix zaman damgasını verir."""
    return Decimal(str(time.time()))


def yerlesik_sinus(derece):
    """Açının (derece cinsinden) sinüsünü hesaplar."""
    if not isinstance(derece, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Açı bir sayı olmalıdır.", derece)
    return Decimal(str(math.sin(math.radians(float(derece)))))


def yerlesik_kosinus(derece):
    """Açının (derece cinsinden) kosinüsünü hesaplar."""
    if not isinstance(derece, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Açı bir sayı olmalıdır.", derece)
    return Decimal(str(math.cos(math.radians(float(derece)))))


def yerlesik_tanjant(derece):
    """Açının (derece cinsinden) tanjantını hesaplar."""
    if not isinstance(derece, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Açı bir sayı olmalıdır.", derece)
    return Decimal(str(math.tan(math.radians(float(derece)))))


def _gercek_sayi_al(deger, mesaj):
    """Logaritma, üstel ve ters trigonometri işlevlerinin argümanını 64 bitlik gerçek sayıya çevirir."""
    if not isinstance(deger, (int, float, Decimal, Fraction)):
        raise sayi_beklenir(mesaj, deger)
    try:
        sonuc = float(deger)
    except OverflowError:
        sonuc = math.inf
    if math.isinf(sonuc):
        raise CalismaZamaniHatasi("Sayı, gerçek sayıya çevrilemeyecek kadar büyük.")
    return sonuc


def _dereceye_cevir(radyan):
    """Ters trigonometrinin sonucunu dereceye çevirir; 15 basamakta tam görünen açı tamdır (30.000000000000004 → 30)."""
    derece = math.degrees(radyan)
    tam = float(round(derece))
    return Decimal(str(tam if abs(derece - tam) < 1e-15 * abs(tam) else derece))


def yerlesik_arksinus(sayi):
    """Sinüsü verilen sayı olan açıyı derece cinsinden (-90 .. 90) hesaplar: arksinüs(0.5) → 30."""
    x = _gercek_sayi_al(sayi, "Arksinüs için bir sayı gereklidir.")
    if not -1.0 <= x <= 1.0:
        raise CalismaZamaniHatasi("Arksinüs yalnız -1 ile 1 arasındaki sayılar için hesaplanır.")
    return _dereceye_cevir(math.asin(x + 0.0))


def yerlesik_arkkosinus(sayi):
    """Kosinüsü verilen sayı olan açıyı derece cinsinden (0 .. 180) hesaplar: arkkosinüs(0.5) → 60."""
    x = _gercek_sayi_al(sayi, "Arkkosinüs için bir sayı gereklidir.")
    if not -1.0 <= x <= 1.0:
        raise CalismaZamaniHatasi("Arkkosinüs yalnız -1 ile 1 arasındaki sayılar için hesaplanır.")
    return _dereceye_cevir(math.acos(x))


def yerlesik_arktanjant(dikey, yatay=1):
    """Tanjantı verilen sayı olan açıyı (-90 .. 90) ya da (yatay, dikey) noktasının yönünü (-180 .. 180) derece verir."""
    d = _gercek_sayi_al(dikey, "Arktanjant için bir sayı gereklidir.")
    y = _gercek_sayi_al(yatay, "Arktanjant için bir sayı gereklidir.")
    return _dereceye_cevir(math.atan2(d + 0.0, y + 0.0))  # + 0.0: eksi sıfır yönü değiştirmez


def _logaritmasi_alinabilir_mi(deger, gercek):
    """Logaritmanın tanım aralığını denetler (deger: verilen sayı, gercek: 64 bitlik karşılığı)."""
    if deger <= 0:
        raise CalismaZamaniHatasi("Sıfırın ve negatif sayıların logaritması alınamaz.")
    if gercek == 0.0:
        raise CalismaZamaniHatasi("Sayı, gerçek sayıya çevrilemeyecek kadar küçük.")


def yerlesik_ln(sayi):
    """Sayının doğal logaritmasını (e tabanında) hesaplar."""
    x = _gercek_sayi_al(sayi, "Logaritma için bir sayı gereklidir.")
    _logaritmasi_alinabilir_mi(sayi, x)
    return Decimal(str(math.log(x)))


def yerlesik_logaritma(sayi, taban=10):
    """Sayının verilen tabandaki logaritmasını hesaplar: logaritma(1000) → 3, logaritma(8, 2) → 3."""
    x = _gercek_sayi_al(sayi, "Logaritma için bir sayı gereklidir.")
    t = _gercek_sayi_al(taban, "Logaritma tabanı bir sayı olmalıdır.")
    _logaritmasi_alinabilir_mi(sayi, x)
    if t <= 0.0 or t == 1.0:
        raise CalismaZamaniHatasi("Logaritma tabanı 0'dan büyük ve 1'den farklı olmalıdır.")
    if t == 10.0:
        sonuc = math.log10(x)
    elif t == 2.0:
        sonuc = math.log2(x)
    else:
        sonuc = math.log(x) / math.log(t)
        # Tam kuvvetlerde bölmenin yuvarlaması kalmasın: logaritma(125, 5) → 3 (2.9999… ya da 3.0000…4 değil)
        tam = float(round(sonuc))
        if abs(sonuc - tam) < 1e-9 and abs(tam) <= 1024 and t ** tam == x:
            sonuc = tam
    return Decimal(str(sonuc))


def yerlesik_ustel(us):
    """e sayısının verilen kuvvetini (e^x) hesaplar; ln'nin tersi."""
    x = _gercek_sayi_al(us, "Üstel işlev için bir sayı gereklidir.")
    if x > 709.782712893384:
        raise CalismaZamaniHatasi("Üstel işlevin sonucu çok büyük: üs en çok 709 olabilir.")
    return Decimal(str(math.exp(x)))


def yerlesik_taban(sayi):
    """Sayının taban tam sayısını (floor) verir."""
    if not isinstance(sayi, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Argüman bir sayı olmalıdır.", sayi)
    return int(math.floor(sayi))


def yerlesik_tavan(sayi):
    """Sayının tavan tam sayısını (ceil) verir."""
    if not isinstance(sayi, (int, float, Decimal, Fraction)):
        raise sayi_beklenir("Argüman bir sayı olmalıdır.", sayi)
    return int(math.ceil(sayi))


def varsayilan_ortami_olustur():
    """Başlangıçta mevcut olan tüm dahili fonksiyon ve değişkenleri içeren sözlüğü döndürür."""
    temel_ortam = {
        # Çıktı / Girdi ('yaz' asıl ad; 'yazdır' kalıcı eş ad)
        "yaz": yerlesik_yazdir,
        "yazdır": yerlesik_yazdir,
        "oku": yerlesik_oku,
        "girdi": yerlesik_oku,
        "sayı_oku": yerlesik_sayi_oku,

        # Tip Dönüşümleri ve Bilgi
        "sayı": yerlesik_sayi,
        "sayı_yaz": yerlesik_sayi_yaz,
        "sayı_okunuşu": yerlesik_sayi_yaz,
        "yazıdan_sayı": yerlesik_yazidan_sayi,
        "metin": yerlesik_metin,
        "mantık": yerlesik_mantik,
        "tür": yerlesik_tur,
        "kopya": yerlesik_kopya,

        # Koleksiyon, Dizi ve Sözlük İşlemleri
        "uzunluk": yerlesik_uzunluk,
        "ekle": yerlesik_ekle,
        "ekli": yerlesik_ekli,
        "çıkar": yerlesik_cikar,
        "sil": yerlesik_cikar,
        "aralık": yerlesik_aralik,
        "dizi": yerlesik_dizi,
        "liste": yerlesik_dizi,
        "sözlük": yerlesik_sozluk,
        "al": yerlesik_al,
        "anahtarlar": yerlesik_anahtarlar,
        "sırala": yerlesik_sirala,
        "sıralan": yerlesik_siralan,
        "ters": yerlesik_ters,
        "terslen": yerlesik_terslen,
        "eşle": yerlesik_esle,
        "süz": yerlesik_suz,
        "süzül": yerlesik_suzul,
        "değerler": yerlesik_degerler,
        "toplam": yerlesik_toplam,
        "çarpım": yerlesik_carpim,
        "ortalama": yerlesik_ortalama,
        "en_büyük": yerlesik_en_buyuk,
        "en_küçük": yerlesik_en_kucuk,
        "tekil": yerlesik_tekil,
        "tekilleş": yerlesik_tekilles,
        "temizlen": yerlesik_temizlen,
        "say": yerlesik_say,
        "grupla": yerlesik_grupla,
        "hepsi_mi": yerlesik_hepsi_mi,
        "herhangi_mi": yerlesik_herhangi_mi,

        # Yerleşik Yüklemler (Predicates)
        "çift_mi": yerlesik_cift_mi,
        "tek_mi": yerlesik_tek_mi,
        "asal_mı": yerlesik_asal_mi,
        "pozitif_mi": yerlesik_pozitif_mi,
        "negatif_mi": yerlesik_negatif_mi,
        "tam_mı": yerlesik_tam_mi,
        "boş_mu": yerlesik_bos_mu,
        "hatalı_mı": yerlesik_hatali_mi,
        "hata_al": yerlesik_hata_al,
        "değer_al": yerlesik_deger_al,
        "sayı_mı": yerlesik_sayi_mi,
        "metin_mi": yerlesik_metin_mi,
        "dizi_mi": yerlesik_dizi_mi,
        "sözlük_mü": yerlesik_sozluk_mu,
        "küme_mi": yerlesik_kume_mi,
        "kesir_mi": yerlesik_kesir_mi,
        "mantık_mı": yerlesik_mantik_mi,

        # Matematik ve Mantık
        "rastgele": yerlesik_rastgele,
        "mutlak": yerlesik_mutlak,
        "yuvarla": yerlesik_yuvarla,
        "karekök": yerlesik_karekok,
        "PI": Decimal("3.141592653589793"),

        # Metin İşlemleri
        "küçük_harf": yerlesik_kucuk_harf,
        "büyük_harf": yerlesik_buyuk_harf,
        "biçimle": yerlesik_bicimle,

        # Kümeler (matematikteki küme işlemleri)
        "küme": yerlesik_kume,
        "birleşim": yerlesik_birlesim,
        "kesişim": yerlesik_kesisim,
        "fark": yerlesik_fark,
        "alt_küme_mi": yerlesik_alt_kume_mi,

        # Kesirler (kesin kesir aritmetiği)
        "kesir": yerlesik_kesir,
        "pay": yerlesik_pay,
        "payda": yerlesik_payda,

        # Hata Fırlatma ve Doğrulama
        "hata_fırlat": yerlesik_hata_firlat,
        "doğrula": yerlesik_dogrula,

        # Sistem
        "temizle": yerlesik_temizle,
        "bekle": yerlesik_bekle,

        # 🎨 Görsel / Eğitici "Arı Çizim" Modülü
        "ileri": cizim.ileri,
        "geri": cizim.geri,
        "sağa_dön": cizim.saga_don,
        "sola_dön": cizim.sola_don,
        "petek_çiz": cizim.petek_ciz,
        "renk": cizim.renk,
        "kalem_kaldır": cizim.kalem_kaldir,
        "kalem_indir": cizim.kalem_indir,
        "git": cizim.git,
        "konum": cizim.konum,
        "açı": cizim.aci,
        "çizim_kaydet": cizim.cizim_kaydet,
        "ekrana_çiz": cizim.ekrana_ciz,
        "çizim_temizle": cizim.cizim_temizle,
        "çizim_svg": cizim.cizim_svg,

        # Eşzamanlılık & İşçi Arılar
        "arı_başlat": yerlesik_ari_baslat,
        "petek_kuyruğu": yerlesik_petek_kuyrugu,
        "petek": yerlesik_petek_kuyrugu,

        # Dosya İşlemleri (Kovan & Bal Veri Depolama)
        "dosya_oku": yerlesik_dosya_oku,
        "dosya_yaz": yerlesik_dosya_yaz,
        "dosya_ekle": yerlesik_dosya_ekle,
        "dosya_var_mı": yerlesik_dosya_var_mi,
        "dosya_sil": yerlesik_dosya_sil,
        "dosya_bayt_oku": yerlesik_dosya_bayt_oku,
        "dosya_bayt_yaz": yerlesik_dosya_bayt_yaz,
        "bayttan_metin": yerlesik_bayttan_metin,
        "klasör_listele": yerlesik_klasor_listele,
        "klasör_oluştur": yerlesik_klasor_olustur,
        "dosya_bilgisi": yerlesik_dosya_bilgisi,
        "dosya_kopyala": yerlesik_dosya_kopyala,
        "dosya_taşı": yerlesik_dosya_tasi,
        "sembolik_bağ_oluştur": yerlesik_sembolik_bag_olustur,
        "sembolik_bağ_oku": yerlesik_sembolik_bag_oku,
        "petek_oku": yerlesik_dosya_oku,
        "petek_yaz": yerlesik_dosya_yaz,

        # Süreç, Ortam ve Dış Program
        "argümanlar": yerlesik_argumanlar,
        "ortam_al": yerlesik_ortam_al,
        "çıkış": yerlesik_cikis,
        "hata_yaz": yerlesik_hata_yaz,
        "komut_çalıştır": yerlesik_komut_calistir,
        "süreç_başlat": yerlesik_surec_baslat,
        "süreç_yaz": yerlesik_surec_yaz,
        "süreç_oku": yerlesik_surec_oku,
        "süreç_girdiyi_kapat": yerlesik_surec_girdiyi_kapat,
        "süreç_bitir": yerlesik_surec_bitir,
        "http_dinle": yerlesik_http_dinle,
        "http_bekle": yerlesik_http_bekle,
        "http_başlık": yerlesik_http_baslik,
        "http_gövde": yerlesik_http_govde,
        "http_yanıt_başlığı": yerlesik_http_yanit_basligi,
        "http_yanıtla": yerlesik_http_yanitla,
        "http_dosya_gönder": yerlesik_http_dosya_gonder,
        "http_kapat": yerlesik_http_kapat,

        # JSON / Veri Dönüşüm
        "json_çöz": yerlesik_json_coz,
        "json_metin": yerlesik_json_metin,

        # Veri: CSV ve metin çubuk grafiği
        "csv_oku": yerlesik_csv_oku,
        "csv_çöz": yerlesik_csv_coz,
        "grafik_çiz": yerlesik_grafik_ciz,

        # Metin İşleme
        "ek": yerlesik_ek,
        "böl": yerlesik_bol,
        "birleştir": yerlesik_birlestir,
        "değiştir": yerlesik_degistir,
        "kırp": yerlesik_kirp,
        "başlar_mı": yerlesik_baslar_mi,
        "biter_mi": yerlesik_biter_mi,
        "içerir_mi": yerlesik_icerir_mi,
        "bul": yerlesik_bul,

        # Zaman ve İleri Matematik
        "zaman": yerlesik_zaman,
        "tarih": yerlesik_tarih,
        "zaman_damgası": yerlesik_zaman_damgasi,
        "sinüs": yerlesik_sinus,
        "kosinüs": yerlesik_kosinus,
        "tanjant": yerlesik_tanjant,
        "arksinüs": yerlesik_arksinus,
        "arkkosinüs": yerlesik_arkkosinus,
        "arktanjant": yerlesik_arktanjant,
        "ln": yerlesik_ln,
        "logaritma": yerlesik_logaritma,
        "üstel": yerlesik_ustel,
        "taban": yerlesik_taban,
        "tavan": yerlesik_tavan,
        "bayt_sayısı": yerlesik_bayt_sayisi,
        "baytlar": yerlesik_baytlar,
        "karakter_sayısı": yerlesik_karakter_sayisi,
        "karakterler": yerlesik_karakterler,
        "yakın_mı": yerlesik_yakin_mi,
        "kes_böl": yerlesik_kes_bol,
        "kes_kalan": yerlesik_kes_kalan,
        "bit_ve": egitim_bit_ve,
        "bit_veya": egitim_bit_veya,
        "bit_özel_veya": egitim_bit_ozel_veya,
        "bit_değil": egitim_bit_degil,
        "sola_kaydır": egitim_sola_kaydir,
        "sağa_kaydır": egitim_saga_kaydir,
    }

    ortam = dict(temel_ortam)
    for ad, val in list(temel_ortam.items()):
        ortam[ascii_katla(ad)] = val

    # _petek_bilgi: (iletilerdeki ad, [(parametre, tablo varsayılanı)]). İletilerdeki ad işlevin Türkçe asıl adıdır
    # (ASCII katlanmış eşi ya da eş adı değil); _petek_adlari işleve bağlı bütün adlardır: çağrıdaki ad bunlardan
    # biriyse (ör. en_kucuk, sil) iletiler çağrıdaki adı kullanır (yorumlayıcı, --hızlı, petek derle ve tarayıcı motoru).
    adlar = {}
    for ad, val in ortam.items():
        if callable(val):
            adlar.setdefault(id(val), set()).add(ad)
    for ad, params in _TEMEL_YERLESIK_PARAMETRELERI.items():
        val = ortam.get(ad)
        if ad not in _YERLESIK_ES_ADLARI and callable(val):
            val._petek_bilgi = (ad, params)
            val._petek_adlari = frozenset(adlar[id(val)])

    return ortam


# Arı görevinin ve kuyruğun yöntemleri: parametreleri ve iletilerde geçebilen adları (yerleşik işlevlerdeki gibi)
for _yontem, _adlar, _parametreler in (
    (AriGorevi.bekle, ("bekle",), [("zaman_aşımı", None)]),
    (AriGorevi.bitti_mi, ("bitti_mi", "bittiMi"), []),
    (AriGorevi.sonuc, ("sonuç", "sonuc"), []),
    (PetekKuyrugu.koy, ("koy", "ekle"), [("değer", _VARSAYILAN_YOK)]),
    (PetekKuyrugu.al, ("al", "getir"), [("bekle", True), ("zaman_aşımı", None)]),
    (PetekKuyrugu.boyut, ("boyut", "uzunluk"), []),
    (PetekKuyrugu.bos_mu, ("boş_mu", "bos_mu", "boşMu", "bosMu"), []),
):
    _yontem._petek_bilgi = (_adlar[0], _parametreler)
    _yontem._petek_adlari = frozenset(_adlar)


def deneme_ortami_olustur():
    """Yerleşikleri örnek argümanlarla denemek için ortam (denetleyici ve derleyici): çizim işlevleri programın çizimine, dosyaya
    ve ekrana dokunmaz, 'temizle' ekranı silmez."""
    ortam, deneme, denemelikler = varsayilan_ortami_olustur(), cizim.DenemeCizimi(), {}
    ortam["temizle"] = functools.wraps(ortam["temizle"])(lambda: None)
    for ad in ortam:
        if ascii_katla(ad) in cizim.ARGUMANLI_ISLEVLER:
            asil, metot = ortam[ad], getattr(deneme, ascii_katla(ad))
            if asil not in denemelikler:
                @functools.wraps(asil)
                def dene(*argumanlar, _metot=metot):
                    deneme.sifirla()
                    return _metot(*argumanlar)
                denemelikler[asil] = dene
            ortam[ad] = denemelikler[asil]
    return ortam


_YERLESIK_BASLANGIC = varsayilan_ortami_olustur()
_YERLESIK_ADLAR = set(_YERLESIK_BASLANGIC.keys()) | {"kullan"}

# Argümanındaki işlevi çağıran yerleşikler: çağrıları kullanıcı kodu çalıştırabilir (bkz. cevirici._UstDuzeyGezici)
ISLEV_CAGIRAN_YERLESIKLER = frozenset(
    ad for asil in ("eşle", "süz", "süzül", "sırala", "sıralan", "grupla", "say", "hepsi_mi", "herhangi_mi",
                    "en_büyük", "en_küçük", "arı_başlat")
    for ad in (asil, ascii_katla(asil))
)

# Sistem kipine özgü dönüşüm adları
SISTEM_DONUSUMLERI = {
    "tam8", "tam16", "tam32", "tam64",
    "doğal8", "doğal16", "doğal32", "doğal64",
    "dogal8", "dogal16", "dogal32", "dogal64",
    "bayt", "boyut",
    "gerçek32", "gerçek64", "gercek32", "gercek64",
    "karakter", "harf",
    "tam", "doğal", "dogal", "gerçek", "gercek"
}

# Eğitim kipinde tanımsız ad hatasında özel mesaj verecek sistem kipine özgü dönüşümler
# (tam, metin, sayı, mantık, tür eğitim kipinde zaten var)
EGITIMDE_YASAK_SISTEM_DONUSUMLERI = {
    "tam8", "tam16", "tam32",
    "doğal8", "doğal16", "doğal32", "doğal64",
    "dogal8", "dogal16", "dogal32", "dogal64",
    "bayt", "boyut",
    "gerçek32", "gercek32",
    "karakter", "harf"
}

# Sistem kipine özgü sarmal / doygun aritmetik işlevleri
SISTEM_SAR_DOY_ISLEVLERI = {
    "sarmal_topla", "sarmal_çıkar", "sarmal_cikar", "sarmal_çarp", "sarmal_carp",
    "doygun_topla", "doygun_çıkar", "doygun_cikar", "doygun_çarp", "doygun_carp",
}

# Bit işlemleri
SISTEM_BIT_ISLEVLERI = {
    "bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya",
    "bit_değil", "bit_degil", "sola_kaydır", "sola_kaydir",
    "sağa_kaydır", "saga_kaydir",
}

# Sistem kipi yerleşik tablosu: yerleşiklerin imzaları ve tür kuralları
SISTEM_YERLESIKLERI = {
    # G/Ç ve Genel
    "yazdır": {"parametreler": None, "donus": "yok"},
    "yazdir": {"parametreler": None, "donus": "yok"},
    "kopya": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "x_ile_ayni"},
    "girdi": {"parametreler": [("istem", "metin", '""')], "donus": "metin"},
    "metin": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "metin"},
    "tür": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "metin"},
    "tur": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "metin"},
    "doğrula": {"parametreler": [("koşul", "mantık", _VARSAYILAN_YOK), ("ileti", "metin", '""')], "donus": "yok"},
    "dogrula": {"parametreler": [("koşul", "mantık", _VARSAYILAN_YOK), ("ileti", "metin", '""')], "donus": "yok"},
    "bayt_boyutu": {"parametreler": [("hedef", "herhangi", _VARSAYILAN_YOK)], "donus": "tam64"},
    "Bölge": {"parametreler": [], "donus": "Bölge"},
    "Bolge": {"parametreler": [], "donus": "Bölge"},

    # Dizi ve Sözlük
    "uzunluk": {"parametreler": [("d", "dizi", _VARSAYILAN_YOK)], "donus": "tam64"},
    "ekle": {"parametreler": [("d", "T dizisi", _VARSAYILAN_YOK), ("x", "T", _VARSAYILAN_YOK)], "donus": "yok"},
    "çıkar": {"parametreler": [("d", "T dizisi", _VARSAYILAN_YOK)], "donus": "eleman_turu"},
    "cikar": {"parametreler": [("d", "T dizisi", _VARSAYILAN_YOK)], "donus": "eleman_turu"},
    "temizlen": {"parametreler": [("d", "T dizisi", _VARSAYILAN_YOK)], "donus": "yok"},
    "ekli": {"parametreler": [("d", "T dizisi", _VARSAYILAN_YOK), ("x", "T", _VARSAYILAN_YOK)], "donus": "d_ile_ayni"},
    "dizi_yap": {"parametreler": [("k", "kesit T", _VARSAYILAN_YOK)], "donus": "T dizisi"},
    "al": {"parametreler": [("s", "sözlük[A, D]", _VARSAYILAN_YOK), ("anahtar", "A", _VARSAYILAN_YOK)], "donus": "belki_deger_turu"},
    "sil": {"parametreler": [("s", "sözlük[A, D]", _VARSAYILAN_YOK), ("anahtar", "A", _VARSAYILAN_YOK)], "donus": "mantık"},
    "anahtarlar": {"parametreler": [("s", "sözlük[A, D]", _VARSAYILAN_YOK)], "donus": "anahtar_dizisi"},
    "değerler": {"parametreler": [("s", "sözlük[A, D]", _VARSAYILAN_YOK)], "donus": "deger_dizisi"},
    "degerler": {"parametreler": [("s", "sözlük[A, D]", _VARSAYILAN_YOK)], "donus": "deger_dizisi"},

    # Belki ve Sonuç
    "boş_mu": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "mantık"},
    "bos_mu": {"parametreler": [("x", "herhangi", _VARSAYILAN_YOK)], "donus": "mantık"},
    "değer_al": {"parametreler": [("x", "belki T", _VARSAYILAN_YOK)], "donus": "T"},
    "deger_al": {"parametreler": [("x", "belki T", _VARSAYILAN_YOK)], "donus": "T"},
    "hatalı_mı": {"parametreler": [("s", "Sonuç[T, H]", _VARSAYILAN_YOK)], "donus": "mantık"},
    "hatali_mi": {"parametreler": [("s", "Sonuç[T, H]", _VARSAYILAN_YOK)], "donus": "mantık"},
    "hata_al": {"parametreler": [("s", "Sonuç[T, H]", _VARSAYILAN_YOK)], "donus": "H"},

    # Sayı
    "mutlak": {"parametreler": [("x", "sayı", _VARSAYILAN_YOK)], "donus": "x_ile_ayni"},
    "karekök": {"parametreler": [("x", "sayı", _VARSAYILAN_YOK)], "donus": "gerçek64"},
    "karekok": {"parametreler": [("x", "sayı", _VARSAYILAN_YOK)], "donus": "gerçek64"},
    "en_büyük": {"parametreler": [("a", "T", _VARSAYILAN_YOK), ("b", "T", _VARSAYILAN_YOK)], "donus": "ortak_tur"},
    "en_buyuk": {"parametreler": [("a", "T", _VARSAYILAN_YOK), ("b", "T", _VARSAYILAN_YOK)], "donus": "ortak_tur"},
    "en_küçük": {"parametreler": [("a", "T", _VARSAYILAN_YOK), ("b", "T", _VARSAYILAN_YOK)], "donus": "ortak_tur"},
    "en_kucuk": {"parametreler": [("a", "T", _VARSAYILAN_YOK), ("b", "T", _VARSAYILAN_YOK)], "donus": "ortak_tur"},
    "yakın_mı": {"parametreler": [("a", "gerçek", _VARSAYILAN_YOK), ("b", "gerçek", _VARSAYILAN_YOK), ("tolerans", "gerçek", "0.000000001")], "donus": "mantık"},
    "yakin_mi": {"parametreler": [("a", "gerçek", _VARSAYILAN_YOK), ("b", "gerçek", _VARSAYILAN_YOK), ("tolerans", "gerçek", "0.000000001")], "donus": "mantık"},
    "kes_böl": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "kes_bol": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "kes_kalan": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},

    # Bit İşlemleri
    "bit_ve": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "bit_veya": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "bit_özel_veya": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "bit_ozel_veya": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "bit_değil": {"parametreler": [("a", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},
    "bit_degil": {"parametreler": [("a", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},
    "sola_kaydır": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("n", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},
    "sola_kaydir": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("n", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},
    "sağa_kaydır": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("n", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},
    "saga_kaydir": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("n", "tam", _VARSAYILAN_YOK)], "donus": "a_ile_ayni"},

    # Metin
    "bayt_sayısı": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "tam64"},
    "bayt_sayisi": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "tam64"},
    "baytlar": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "kesit doğal8"},
    "karakter_sayısı": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "tam64"},
    "karakter_sayisi": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "tam64"},
    "karakterler": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "karakter dizisi"},
    "dilim": {"parametreler": [("m", "metin", _VARSAYILAN_YOK), ("baş", "tam64", _VARSAYILAN_YOK), ("son", "tam64", _VARSAYILAN_YOK)], "donus": "metin"},
    "tam_çöz": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "belki tam64"},
    "tam_coz": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "belki tam64"},
    "gerçek_çöz": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "belki gerçek64"},
    "gercek_coz": {"parametreler": [("m", "metin", _VARSAYILAN_YOK)], "donus": "belki gerçek64"},

    # Sarmal / Doygun
    "sarmal_topla": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "sarmal_çıkar": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "sarmal_cikar": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "sarmal_çarp": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "sarmal_carp": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "doygun_topla": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "doygun_çıkar": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "doygun_cikar": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "doygun_çarp": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
    "doygun_carp": {"parametreler": [("a", "tam", _VARSAYILAN_YOK), ("b", "tam", _VARSAYILAN_YOK)], "donus": "ortak_tam"},
}

# Dönüşümleri SISTEM_YERLESIKLERI tablosuna ekle
for _d_ad in SISTEM_DONUSUMLERI:
    _kanonik = _d_ad
    if _d_ad in ("tam", "doğal", "dogal", "gerçek", "gercek"):
        _kanonik = {"tam": "tam64", "doğal": "doğal64", "dogal": "doğal64", "gerçek": "gerçek64", "gercek": "gerçek64"}[_d_ad]
    elif _d_ad == "bayt":
        _kanonik = "doğal8"
    elif _d_ad == "harf":
        _kanonik = "karakter"
    elif _d_ad.startswith("dogal"):
        _kanonik = "doğal" + _d_ad[5:]
    elif _d_ad.startswith("gercek"):
        _kanonik = "gerçek" + _d_ad[6:]

    SISTEM_YERLESIKLERI[_d_ad] = {
        "parametreler": [("x", "kaynak_donusum", _VARSAYILAN_YOK)],
        "donus": _kanonik,
        "donusum": True
    }
