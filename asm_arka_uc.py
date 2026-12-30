"""
Petek Programlama Dili - Doğrudan x86-64 Assembly Arka Ucu (asm_arka_uc.py)

PGÖ 0004 kararları doğrultusunda:
- Yalnızca '# kip: sistem' dosyalarını kabul eder.
- denetle_kaynak(..., ast_dondur=True) çıktısındaki statik tür ve örtük dönüşüm
  notlarını kullanarak C'ye hiç uğramadan doğrudan GNU Assembler (.intel_syntax noprefix)
  uyumlu x86-64 Assembly (.s) kaynak kodu üretir.
- Donanım taşma bayrakları ('jo' / 'jc'), 0-tabanlı tek-dallanma indeksleme
  ('dec' + 'cmp' + 'jae'), (rax, rdx) 16 baytlık 'metin'/'kesit T'/'belki T' temsili,
  kısa devreli 'boşsa' ('test' + 'jnz') ve 'değişir' parametrelerle Türkçe morfolojik
  erişim kipini doğrudan donanım komutlarıyla uygular.
"""

import sys
import os
import re
import struct
import shutil
import tempfile
import subprocess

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

from petek.belirtec import kip_belirle, ascii_katla, turkce_kucuk
from petek.ayristirici import (
    Dugum,
    SayiDugumu,
    MetinDugumu,
    MantikDugumu,
    BosDugumu,
    ListeDugumu,
    SozlukDugumu,
    DegiskenDugumu,
    IkiTerimliIslemDugumu,
    TekTerimliIslemDugumu,
    IslevCagrisiDugumu,
    EngelliCagriDugumu,
    AkisCagriDugumu,
    ZincirCagriDugumu,
    CokluAtamaDugumu,
    SecimIfadesiDugumu,
    AdliArgumanDugumu,
    IndeksErisimDugumu,
    DilimDugumu,
    AtamaDugumu,
    DegiskenTanimDugumu,
    EgerDugumu,
    IkenDugumu,
    KezTekrarlaDugumu,
    OlanaKadarDugumu,
    SurekliTekrarlaDugumu,
    IcinDugumu,
    HerDugumu,
    IslevTanimDugumu,
    KisaIslevDugumu,
    DondurDugumu,
    HataDondurDugumu,
    SozlesmeDugumu,
    KirDugumu,
    DevamDugumu,
    SecimDugumu,
    KullanDugumu,
    DeneDugumu,
    NitelikErisimDugumu,
    KalipTanimDugumu,
    SuresinceDugumu,
    AriGorevDugumu,
    BicimliMetinDugumu,
    IcindeDugumu,
    ListeUreticiDugumu,
    SozlukUreticiDugumu,
    YoksaDugumu,
    OlmazsaDugumu,
    KosulIfadesiDugumu,
    ProgramDugumu,
    IfadeDeyimiDugumu,
    BelkiTurDugumu,
)
from petek.hata import PetekHatasi, istisna_turkce, dosya_hatasi_satiri, derleme_ciktisi_engeli, renkli_mi, boya
from petek.calisma import (
    SABIT_GENISLIK_ARALIKLARI,
    SISTEM_TAMSAYI_TURLERI,
    SISTEM_GERCEK_TURLERI,
    arguman_adini_coz,
    sonuc_turlerini_ayir,
    sozluk_turlerini_ayir,
    kalip_duzeni_hesapla,
    tur_bayt_boyutu_ve_hizalamasi,
    ortaklik_koku,
)
from petek.denetle import (
    denetle_kaynak,
    tur_adi_norm,
    kanonik_tur_adi,
    dizi_turu_mu,
    dizi_ogesi_turu,
    kalip_degistiren_metotlari_analiz_et,
    tum_kaliplar_degistiren_metotlari_analiz_et,
    KalipSembolu,
    IslevSembolu,
)


def asm_ad_parcasi(ad: str) -> str:
    """Kullanıcı adını injektif x86-64 sembol parçasına dönüştürür."""
    parcalar = []
    for ch in ad:
        if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9"):
            parcalar.append(ch)
        else:
            parcalar.append(f"_u{ord(ch):04x}")
    return "".join(parcalar)


def asm_ad_donustur(ad: str) -> str:
    """Belirlenimci ve çakışmasız (injektif) x86-64 sembol adı üretir ('pu_' önekli)."""
    return "pu_" + asm_ad_parcasi(ad)


TEMEL_TURLER = {
    "tam8", "tam16", "tam32", "tam64", "tam",
    "doğal8", "doğal16", "doğal32", "doğal64", "doğal", "bayt",
    "dogal8", "dogal16", "dogal32", "dogal64", "dogal", "boyut",
    "gerçek32", "gerçek64", "gerçek", "gercek32", "gercek64", "gercek",
    "mantık", "mantik", "karakter", "harf", "metin", "boş", "bos", "yok", "void",
    "bölge", "bolge", "Bölge", "Bolge",
}

ISARETLI_TAM_TURLER = {"tam8", "tam16", "tam32", "tam64", "tam"}
DOGAL_TAM_TURLER = {
    "doğal8", "doğal16", "doğal32", "doğal64", "doğal", "bayt", "boyut",
    "dogal8", "dogal16", "dogal32", "dogal64", "dogal"
}


def kanonik_tur(t) -> str:
    if not t:
        return ""
    if hasattr(t, "metin"):
        t = t.metin()
    return kanonik_tur_adi(str(t).strip())


def kalip_mi_tur(tur_str, kalip_adlari=None) -> bool:
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    if k == "Bölge":
        return False
    if sonuc_turlerini_ayir(k) is not None or sozluk_turlerini_ayir(k) is not None:
        return False
    if kalip_adlari:
        return k in kalip_adlari or turkce_kucuk(k) in [turkce_kucuk(x) for x in kalip_adlari]
    if dizi_turu_mu(k) or k.startswith("kesit ") or k.startswith("belki ") or k.startswith("sözlük["):
        return False
    if re.match(r"^\d+\s+", k):
        return False
    return tur_adi_norm(k) not in TEMEL_TURLER


def dbt_mi_tur(tur_str, kalip_adlari=None) -> bool:
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    if dizi_turu_mu(k) or sozluk_turlerini_ayir(k) is not None:
        return True
    if re.match(r"^\d+\s+", k):
        return True
    return kalip_mi_tur(k, kalip_adlari)


def bilesik_bellek_turu_mu(tur_str, kalip_adlari=None) -> bool:
    """Bellekte >16 bayt veya adresle taşınan bileşik tür mü? (T dizisi, N T, sözlük, kalıp, Bölge)"""
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    if k == "Bölge":
        return True
    if dizi_turu_mu(k) or sozluk_turlerini_ayir(k) is not None or re.match(r"^\d+\s+", k):
        return True
    return kalip_mi_tur(k, kalip_adlari)


def ikili_yazmac_turu_mu(tur_str) -> bool:
    """(rax, rdx) 16 baytlık yazmaç çiftinde taşınan tür mü? (metin, kesit T, belki T)"""
    if not tur_str:
        return False
    k = kanonik_tur(tur_str)
    return k == "metin" or k.startswith("kesit ") or k.startswith("belki ")


def tur_etiketi(tur_adi) -> str:
    k = kanonik_tur(tur_adi)
    if k == "Bölge":
        return "bolge"
    if sonuc_p := sonuc_turlerini_ayir(k):
        return f"sonuc_{tur_etiketi(sonuc_p[0])}__{tur_etiketi(sonuc_p[1])}"
    if sozluk_p := sozluk_turlerini_ayir(k):
        return f"sozluk_{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
    if k.startswith("belki "):
        return f"belki_{tur_etiketi(k[6:].strip())}"
    if k.startswith("kesit "):
        return f"kesit_{tur_etiketi(k[6:].strip())}"
    if dizi_turu_mu(k):
        return f"dizi_{tur_etiketi(k[:-7].strip())}"
    if m := re.match(r"^(\d+)\s+(.+)$", k):
        return f"arr_{m.group(1)}_{tur_etiketi(m.group(2).strip())}"
    if kalip_mi_tur(k):
        return f"kalip_{asm_ad_parcasi(k)}"
    esleme = {
        "tam8": "tam8", "tam16": "tam16", "tam32": "tam32", "tam64": "tam64",
        "doğal8": "dogal8", "doğal16": "dogal16", "doğal32": "dogal32", "doğal64": "dogal64",
        "bayt": "dogal8", "boyut": "boyut",
        "gerçek32": "gercek32", "gerçek64": "gercek64", "gerçek": "gercek64",
        "mantık": "mantik", "karakter": "karakter", "metin": "metin", "boş": "bos", "yok": "bos"
    }
    return esleme.get(k, ascii_katla(k))


def tur_bit_genisligi(tur_adi) -> int:
    k = kanonik_tur(tur_adi)
    if "8" in k or k == "bayt":
        return 8
    if "16" in k:
        return 16
    if "32" in k:
        return 32
    return 64


# -----------------------------------------------------------------------------
# Doğrudan x86-64 (.intel_syntax noprefix) Çalışma Zamanı Yardımcıları
# -----------------------------------------------------------------------------
ASM_CALISMA_ZAMANI_BASLIGI = r"""# [Petek x86-64] Doğrudan x86-64 Assembly Arka Ucu (.intel_syntax noprefix)
.intel_syntax noprefix

.section .rodata
.LC_empty_str:
    .asciz ""
.LC_dogru_str:
    .asciz "doğru"
.LC_yanlis_str:
    .asciz "yanlış"
.LC_bos_str:
    .asciz "boş"
.LC_belirsiz_str:
    .asciz "belirsiz"
.LC_sonsuz_str:
    .asciz "sonsuz"
.LC_eksi_sonsuz_str:
    .asciz "-sonsuz"
.LC_sifir_str:
    .asciz "0"
.LC_eksi_sifir_str:
    .asciz "-0"
.LC_virgul_bosluk:
    .asciz ", "
.LC_ac_kose:
    .asciz "["
.LC_kapa_kose:
    .asciz "]"
.LC_kapa_paren:
    .asciz ")"
.LC_kacis_tirnak:
    .asciz "\\\""
.LC_kacis_ters_bolu:
    .asciz "\\\\"
.LC_kacis_n:
    .asciz "\\n"
.LC_kacis_t:
    .asciz "\\t"
.LC_kacis_r:
    .asciz "\\r"
.LC_fmt_i64:
    .asciz "%lld"
.LC_fmt_u64:
    .asciz "%llu"
.LC_fmt_exp:
    .asciz "%.*e"
.LC_fmt_g32:
    .asciz "%.*g"
.LC_fmt_g32_9:
    .asciz "%.9g"
.LC_fmt_exp_d:
    .asciz "%d"
.LC_fmt_f0:
    .asciz "%.0f"
.LC_fmt_fg:
    .asciz "%g"
.LC_tuzak_baslik_1:
    .asciz "%s\xf0\x9f\x90\x9d [Petek %s] %s"
.LC_tuzak_satir_fmt:
    .asciz " - Satır %d"
.LC_tuzak_sutun_fmt:
    .asciz ", Sütun %d"
.LC_tuzak_mesaj_fmt:
    .asciz "%s\n  %s"
.LC_tuzak_mesaj_son_fmt:
    .asciz "%s\n"
.LC_tuzak_satir_no_fmt:
    .asciz "%d | "
.LC_tuzak_kod_fmt:
    .asciz "  %s%s%s"
.LC_tuzak_iki_bosluk:
    .asciz "  "
.LC_tuzak_sapka:
    .asciz "%s^%s\n"
.LC_tuzak_ipucu_fmt:
    .asciz "  %s\xf0\x9f\x8d\xaf Petek İpucu:%s %s\n"
# Tuzak bloğunun renkleri (_p_renkli renksiz derse hepsinin yerine .LC_renk_bos)
.LC_renk_sari:
    .asciz "\033[1;33m"
.LC_renk_kalin:
    .asciz "\033[1m"
.LC_renk_mavi:
    .asciz "\033[36m"
.LC_renk_yesil:
    .asciz "\033[1;32m"
.LC_renk_sifir:
    .asciz "\033[0m"
.LC_renk_bos:
    .asciz ""
.LC_ortam_no_color:
    .asciz "NO_COLOR"
.LC_ortam_force_color:
    .asciz "FORCE_COLOR"
.LC_ortam_term:
    .asciz "TERM"
.LC_ortam_dumb:
    .asciz "dumb"

.LC_tur_tasma_hatasi:
    .asciz "Taşma Hatası"
.LC_tur_calisma_hatasi:
    .asciz "Çalışma Zamanı Hatası"
.LC_tur_dogrulama_hatasi:
    .asciz "Doğrulama Hatası"
.LC_tur_sozlesme_hatasi:
    .asciz "Sözleşme Hatası"
.LC_tur_indeks_hatasi:
    .asciz "İndeks Hatası"
.LC_tur_anahtar_hatasi:
    .asciz "Anahtar Hatası"
.LC_msg_anahtar_yok_son:
    .asciz "' anahtarı sözlükte bulunamadı."
.LC_ipucu_anahtar_yok:
    .asciz "Önce 'k s içinde' veya 's.al(k)' ile denetleyebilirsin."
.LC_iki_nokta_bosluk:
    .asciz ": "
.LC_msg_uzaklik_sinir_fmt:
    .asciz "Dizi uzaklığı sınır dışında: uzaklık %lld, dizi uzunluğu %lld."
.LC_ipucu_uzaklik_sinir:
    .asciz "Uzaklık 0 ile uzunluk - 1 arasında olmalıdır."
.LC_bolge_acik_on:
    .asciz "Bölge(açık, kullanılan="
.LC_bolge_kapali_on:
    .asciz "Bölge(kapalı, kullanılan="

.LC_msg_tasma_op_fmt:
    .asciz "Taşma: %s %s %s = %s, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_eksi_fmt:
    .asciz "Taşma: -(%s) = %s, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_mutlak_fmt:
    .asciz "Taşma: mutlak(%s) = %s, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_kes_bol_fmt:
    .asciz "Taşma: kes_böl(%lld, %lld), '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_us_buyuk_i_fmt:
    .asciz "Taşma: %lld ^ %lld, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_us_buyuk_u_fmt:
    .asciz "Taşma: %llu ^ %lld, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_us_i_fmt:
    .asciz "Taşma: %lld ^ %lld = %s, '%s' aralığının (%s .. %s) dışında."
.LC_msg_tasma_us_u_fmt:
    .asciz "Taşma: %llu ^ %lld = %s, '%s' aralığının (%s .. %s) dışında."
.LC_ipucu_tasma_genel:
    .asciz "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç: sarmal_topla / doygun_topla."
.LC_ipucu_tasma_eksi:
    .asciz "Daha geniş bir tür kullan (tam64) ya da taşma davranışını açıkça seç."
.LC_ipucu_tasma_kisa:
    .asciz "Daha geniş bir tür kullan."

.LC_msg_sifira_bolme:
    .asciz "Sıfıra bölme hatası: Bölen 0 olamaz."
.LC_ipucu_sifira_bolme:
    .asciz "Bölenin 0 olmadığını denetle."
.LC_msg_negatif_us:
    .asciz "Negatif üs hatası: Sistem kipinde tam sayı üssü negatif olamaz."
.LC_ipucu_negatif_us:
    .asciz "Pozitif bir üs kullan veya gerçek sayıya dönüştür."
.LC_msg_kaydirma_fmt:
    .asciz "Geçersiz kaydırma miktarı: %lld. '%s' (%d bit) için kaydırma miktarı 0 .. %d aralığında olmalıdır."
.LC_ipucu_kaydirma:
    .asciz "Kaydırma miktarını türün bit genişliği içinde tut."
.LC_msg_karekok_neg:
    .asciz "Geçersiz işlem: Negatif sayının karekökü alınamaz."
.LC_ipucu_karekok_neg:
    .asciz "Pozitif bir sayı ver."
.LC_msg_dogrula_varsayilan:
    .asciz "Doğrulama başarısız."
.LC_msg_deger_al_bos:
    .asciz "'boş' olan bir 'belki' değerinden 'değer_al' ile değer alınamaz."
.LC_ipucu_deger_al_bos:
    .asciz "Önce 'boş_mu(x)' ile denetle ya da 'x boşsa varsayılan' kullan."
.LC_msg_sozlesme_varsayilan:
    .asciz "Sözleşme sağlanmadı."
.LC_ipucu_sozlesme:
    .asciz "Sözleşme (\"olmalı\") ihlali programcı hatasını gösterir."
.LC_msg_hata_al_basarili:
    .asciz "Başarılı bir 'Sonuç' değerinden 'hata_al' ile hata alınamaz."
.LC_msg_deger_al_hatali:
    .asciz "Hatalı bir 'Sonuç' değerinden 'değer_al' ile değer alınamaz."
.LC_ipucu_sonuc_al:
    .asciz "Önce 'hatalı_mı(s)' ile denetle ya da 'olmazsa' kullan."
.LC_tamam_ac:
    .asciz "Tamam("
.LC_hata_ac:
    .asciz "Hata("
.LC_msg_donusum_tasma_fmt:
    .asciz "%s, '%s' aralığına (%s .. %s) sığmaz."
.LC_ipucu_donusum_tasma:
    .asciz "Değeri önce denetle ya da daha geniş bir tür seç."
.LC_msg_nan_donusum_fmt:
    .asciz "Belirsiz veya sonsuz gerçek sayı '%s' türüne dönüştürülemez."
.LC_ipucu_nan_donusum:
    .asciz "Geçerli bir gerçek sayı kullan."
.LC_msg_metin_donusum_fmt:
    .asciz "'%s', '%s' türüne dönüştürülemez."
.LC_ipucu_metin_donusum:
    .asciz "Geçerli bir sayı metni ver."
.LC_msg_gecersiz_karakter_fmt:
    .asciz "%llu geçerli bir Unicode karakter kodu değildir."
.LC_ipucu_gecersiz_karakter:
    .asciz "0 ile 0x10FFFF arasında ve vekil aralığı (0xD800-0xDFFF) dışında bir kod noktası ver."
.LC_msg_tek_karakter_degil_fmt:
    .asciz "'%s' tek bir karakter değil; karakter() yalnızca tek karakterlik metinleri kabul eder."

.LC_msg_indeks_sinir_fmt:
    .asciz "İndeks sınırların dışında: %lld"
.LC_msg_liste_boyutu_fmt:
    .asciz "Liste boyutu aşıldı: indeks %lld"
.LC_msg_cikar_sinir_fmt:
    .asciz "Geçersiz dizi indeksi: %lld"
.LC_ipucu_dizi_bos:
    .asciz "Dizi boş, hiç eleman yok."
.LC_ipucu_indeks_sinir_fmt:
    .asciz "Uzunluk %lld; geçerli indeksler 0 ile %lld arası (sondan: -1 ile -%lld)."

    .align 8
.LC_f64_abs_mask:
    .quad 0x7FFFFFFFFFFFFFFF
    .quad 0
.LC_f64_sign_mask:
    .quad 0x8000000000000000
    .quad 0
.LC_f64_1e30:
    .double 1.0e30
.LC_f64_half:
    .double 0.5
.LC_f64_one:
    .double 1.0
.LC_f64_min_i64:
    .double -9223372036854775808.0
.LC_f64_max_i64_excl:
    .double 9223372036854775808.0
.LC_f64_max_u64_excl:
    .double 18446744073709551616.0

.section .bss
    .align 8
_p_arena_head:
    .zero 8
_p_arena_total_used:
    .zero 8

.section .text

# [Petek x86-64] Arena Bellek Ayırıcı (_p_arena_alloc: rdi=boyut -> rax=adres)
_p_arena_alloc:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    add  rdi, 7
    and  rdi, -8
    test rdi, rdi
    jnz  .L_arena_nonzero
    mov  edi, 8
.L_arena_nonzero:
    mov  r12, rdi
    mov  rbx, qword ptr [rip + _p_arena_head]
    test rbx, rbx
    jz   .L_arena_new
    mov  rax, qword ptr [rbx + 16]
    add  rax, r12
    cmp  rax, qword ptr [rbx + 8]
    ja   .L_arena_new
    mov  rax, qword ptr [rbx + 16]
    lea  rcx, [rax + r12]
    mov  qword ptr [rbx + 16], rcx
    add  qword ptr [rip + _p_arena_total_used], r12
    lea  rax, [rbx + rax + 24]
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_arena_new:
    mov  rdi, 65536
    cmp  r12, rdi
    cmova rdi, r12
    mov  rbx, rdi
    add  rdi, 24
    call malloc
    test rax, rax
    jz   .L_arena_oom
    mov  rcx, qword ptr [rip + _p_arena_head]
    mov  qword ptr [rax + 0], rcx
    mov  qword ptr [rax + 8], rbx
    mov  qword ptr [rax + 16], r12
    mov  qword ptr [rip + _p_arena_head], rax
    add  qword ptr [rip + _p_arena_total_used], r12
    add  rax, 24
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_arena_oom:
    mov  eax, 60
    mov  edi, 1
    syscall

# [Petek x86-64] Arena Bellek Temizleyici (_p_arena_free_all)
_p_arena_free_all:
    push rbp
    mov  rbp, rsp
    push rbx
    sub  rsp, 8
    mov  rbx, qword ptr [rip + _p_arena_head]
    mov  qword ptr [rip + _p_arena_head], 0
    mov  qword ptr [rip + _p_arena_total_used], 0
.L_arena_free_loop:
    test rbx, rbx
    jz   .L_arena_free_done
    mov  rdi, rbx
    mov  rbx, qword ptr [rbx + 0]
    call free
    jmp  .L_arena_free_loop
.L_arena_free_done:
    add  rsp, 8
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] Bölge Bellek Ayırıcısı (K14: O(1) İşaretle / Geri Sar)
# Yapı (32 bayt): [+0]=saved_chunk, [+8]=saved_used, [+16]=start_total_used, [+24]=aktif
_p_bolge_ac:
    mov  rcx, qword ptr [rip + _p_arena_head]
    mov  qword ptr [rdi + 0], rcx
    xor  edx, edx
    test rcx, rcx
    jz   .L_bolge_ac_zero
    mov  rdx, qword ptr [rcx + 16]
.L_bolge_ac_zero:
    mov  qword ptr [rdi + 8], rdx
    mov  rcx, qword ptr [rip + _p_arena_total_used]
    mov  qword ptr [rdi + 16], rcx
    mov  qword ptr [rdi + 24], 1
    mov  rax, rdi
    ret

_p_bolge_sifirla:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    mov  r12, rdi
    cmp  qword ptr [r12 + 24], 0
    je   .L_bolge_sifirla_done
    mov  rbx, qword ptr [rip + _p_arena_head]
.L_bolge_sifirla_loop:
    test rbx, rbx
    jz   .L_bolge_sifirla_after
    cmp  rbx, qword ptr [r12 + 0]
    je   .L_bolge_sifirla_after
    mov  rdi, rbx
    mov  rbx, qword ptr [rbx + 0]
    mov  qword ptr [rip + _p_arena_head], rbx
    call free
    jmp  .L_bolge_sifirla_loop
.L_bolge_sifirla_after:
    mov  qword ptr [rip + _p_arena_head], rbx
    test rbx, rbx
    jz   .L_bolge_sifirla_tot
    mov  rax, qword ptr [r12 + 8]
    mov  qword ptr [rbx + 16], rax
.L_bolge_sifirla_tot:
    mov  rax, qword ptr [r12 + 16]
    mov  qword ptr [rip + _p_arena_total_used], rax
.L_bolge_sifirla_done:
    pop  r12
    pop  rbx
    pop  rbp
    ret

_p_bolge_kapat:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 8
    mov  r12, rdi
    cmp  qword ptr [r12 + 24], 0
    je   .L_bolge_kapat_done
    call _p_bolge_sifirla
    mov  qword ptr [r12 + 24], 0
.L_bolge_kapat_done:
    add  rsp, 8
    pop  r12
    pop  rbp
    ret

_p_bolge_kullanilan:
    cmp  qword ptr [rdi + 24], 0
    je   .L_bolge_kull_zero
    mov  rax, qword ptr [rip + _p_arena_total_used]
    sub  rax, qword ptr [rdi + 16]
    test rax, rax
    js   .L_bolge_kull_zero
    ret
.L_bolge_kull_zero:
    xor  eax, eax
    ret

_p_bolge_aktif_mi:
    cmp  qword ptr [rdi + 24], 0
    setne al
    movzx eax, al
    ret

_p_temsil_bolge:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rdi
    mov  r13, rsi
    cmp  qword ptr [r12 + 24], 0
    je   .L_tbolge_kapali
    lea  rsi, [rip + .LC_bolge_acik_on]
    jmp  .L_tbolge_puts
.L_tbolge_kapali:
    lea  rsi, [rip + .LC_bolge_kapali_on]
.L_tbolge_puts:
    mov  rdi, r13
    call _p_buf_puts
    mov  rdi, r12
    call _p_bolge_kullanilan
    mov  rdi, rax
    mov  rsi, r13
    xor  edx, edx
    call _p_temsil_tam64
    mov  rdi, r13
    mov  esi, 41
    call _p_buf_putc
    pop  r13
    pop  r12
    pop  rbp
    ret

_p_metin_bolge:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_bolge
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_yazdir_bolge:
    push rbp
    mov  rbp, rsp
    call _p_metin_bolge
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

# [Petek x86-64] İşaretsiz 128-bit Sayıyı Metne Dönüştür (_p_u128_to_str: rdi=lo, rsi=hi, rdx=out_buf)
_p_u128_to_str:
    push rbp
    mov  rbp, rsp
    sub  rsp, 80
    mov  r8, rdi
    mov  r9, rsi
    mov  r10, rdx
    mov  rax, r8
    or   rax, r9
    jnz  .L_u128_loop_init
    mov  byte ptr [r10], 48
    mov  byte ptr [r10 + 1], 0
    mov  rsp, rbp
    pop  rbp
    ret
.L_u128_loop_init:
    xor  r11d, r11d
    mov  ecx, 10
.L_u128_div_loop:
    mov  rax, r8
    or   rax, r9
    jz   .L_u128_rev
    xor  edx, edx
    mov  rax, r9
    div  rcx
    mov  r9, rax
    mov  rax, r8
    div  rcx
    mov  r8, rax
    add  dl, 48
    mov  byte ptr [rbp - 64 + r11], dl
    inc  r11
    jmp  .L_u128_div_loop
.L_u128_rev:
    xor  ecx, ecx
.L_u128_rev_loop:
    test r11, r11
    jz   .L_u128_done
    dec  r11
    movzx eax, byte ptr [rbp - 64 + r11]
    mov  byte ptr [r10 + rcx], al
    inc  rcx
    jmp  .L_u128_rev_loop
.L_u128_done:
    mov  byte ptr [r10 + rcx], 0
    mov  rsp, rbp
    pop  rbp
    ret

# [Petek x86-64] İşaretli 128-bit Sayıyı Metne Dönüştür (_p_i128_to_str: rdi=lo, rsi=hi, rdx=out_buf)
_p_i128_to_str:
    push rbp
    mov  rbp, rsp
    test rsi, rsi
    jns  .L_i128_pos
    mov  byte ptr [rdx], 45
    inc  rdx
    not  rdi
    not  rsi
    add  rdi, 1
    adc  rsi, 0
.L_i128_pos:
    call _p_u128_to_str
    mov  rsp, rbp
    pop  rbp
    ret

# [Petek x86-64] Renk kararı (_p_renkli; C çalışma anındaki p_renkli ve yorumlayıcıdaki hata.renkli_mi ile aynı kural):
# NO_COLOR boş değilse renksiz, FORCE_COLOR boş değilse renkli; ikisi de yoksa TERM "dumb" ise renksiz, değilse
# standart hata terminalse (isatty(2)) renkli. Dönüş: eax = 1 renkli, 0 renksiz
_p_renkli:
    push rbx
    lea  rdi, [rip + .LC_ortam_no_color]
    call getenv
    test rax, rax
    jz   .L_renk_force
    cmp  byte ptr [rax], 0
    jne  .L_renk_yok
.L_renk_force:
    lea  rdi, [rip + .LC_ortam_force_color]
    call getenv
    test rax, rax
    jz   .L_renk_term
    cmp  byte ptr [rax], 0
    jne  .L_renk_var
.L_renk_term:
    lea  rdi, [rip + .LC_ortam_term]
    call getenv
    test rax, rax
    jz   .L_renk_tty
    mov  rdi, rax
    lea  rsi, [rip + .LC_ortam_dumb]
    call strcmp
    test eax, eax
    jz   .L_renk_yok
.L_renk_tty:
    mov  edi, 2
    call isatty
    test eax, eax
    setne al
    movzx eax, al
    pop  rbx
    ret
.L_renk_var:
    mov  eax, 1
    pop  rbx
    ret
.L_renk_yok:
    xor  eax, eax
    pop  rbx
    ret

# Programın metni tuzak iletisine girerken: rdi=veri_ptr, rsi=uzunluk -> rax=NUL sonlu kopya. Metindeki U+0000,
# C çalışma zamanındaki gibi C0 80 çiftiyle taşınır (geçerli UTF-8'de bulunmaz); _p_tuzak_yaz geri çevirir.
_p_tuzak_metni:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rdi
    mov  r13, rsi
    lea  rdi, [rsi + rsi + 1]
    call _p_arena_alloc
    mov  rdx, rax
    xor  ecx, ecx
.L_tzm_loop:
    cmp  rcx, r13
    jae  .L_tzm_son
    movzx esi, byte ptr [r12 + rcx]
    inc  rcx
    test esi, esi
    jnz  .L_tzm_yaz
    mov  byte ptr [rdx], 0xC0
    inc  rdx
    mov  esi, 0x80
.L_tzm_yaz:
    mov  byte ptr [rdx], sil
    inc  rdx
    jmp  .L_tzm_loop
.L_tzm_son:
    mov  byte ptr [rdx], 0
    pop  r13
    pop  r12
    pop  rbp
    ret

# rdi=NUL sonlu metin; C0 80 çifti U+0000 olarak basılır
_p_tuzak_yaz:
    push rbp
    mov  rbp, rsp
    push rbx
    sub  rsp, 8
    mov  rbx, rdi
.L_tzy_loop:
    movzx edi, byte ptr [rbx]
    test edi, edi
    jz   .L_tzy_son
    inc  rbx
    cmp  edi, 0xC0
    jne  .L_tzy_bas
    cmp  byte ptr [rbx], 0x80
    jne  .L_tzy_bas
    inc  rbx
    xor  edi, edi
.L_tzy_bas:
    call putchar
    jmp  .L_tzy_loop
.L_tzy_son:
    add  rsp, 8
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] Birebir Türkçe Tuzak Bloğu Basıcı ve Çıkış (_p_tuzak_blok)
# rdi=tur_adi, rsi=mesaj, rdx=satir, rcx=sutun, r8=ipucu
# Yerel: [rbp-80] satır no tamponu (32 bayt); renkler (_p_renkli renksiz derse boş dizge):
# [rbp-104] sarı, [rbp-112] kalın, [rbp-120] camgöbeği, [rbp-128] yeşil, [rbp-136] sıfırlama
_p_tuzak_blok:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 104
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rbx, r8

    xor  edi, edi
    call fflush

    call _p_renkli
    lea  rcx, [rip + .LC_renk_bos]
    lea  rdx, [rip + .LC_renk_sari]
    test eax, eax
    cmovz rdx, rcx
    mov  qword ptr [rbp - 104], rdx
    lea  rdx, [rip + .LC_renk_kalin]
    test eax, eax
    cmovz rdx, rcx
    mov  qword ptr [rbp - 112], rdx
    lea  rdx, [rip + .LC_renk_mavi]
    test eax, eax
    cmovz rdx, rcx
    mov  qword ptr [rbp - 120], rdx
    lea  rdx, [rip + .LC_renk_yesil]
    test eax, eax
    cmovz rdx, rcx
    mov  qword ptr [rbp - 128], rdx
    lea  rdx, [rip + .LC_renk_sifir]
    test eax, eax
    cmovz rdx, rcx
    mov  qword ptr [rbp - 136], rdx
    # Tuzak bloğu standart hataya: program bundan sonra yalnız bu bloğu yazıp çıkar; dup2(2, 1) ile
    # printf/putchar çıktısı stderr'in gittiği yere yönelir (C çalışma anındaki fprintf(stderr, ...) ile aynı)
    mov  edi, 2
    mov  esi, 1
    call dup2

    lea  rdi, [rip + .LC_tuzak_baslik_1]
    mov  rsi, qword ptr [rbp - 104]
    mov  rdx, r12
    mov  rcx, qword ptr [rip + _p_dosya_adi]
    xor  eax, eax
    call printf

    cmp  r14, 0
    jle  .L_tuzak_baslik_son
    lea  rdi, [rip + .LC_tuzak_satir_fmt]
    mov  rsi, r14
    xor  eax, eax
    call printf

    cmp  r15, 0
    jle  .L_tuzak_baslik_son
    lea  rdi, [rip + .LC_tuzak_sutun_fmt]
    mov  rsi, r15
    xor  eax, eax
    call printf

.L_tuzak_baslik_son:
    lea  rdi, [rip + .LC_tuzak_mesaj_fmt]
    mov  rsi, qword ptr [rbp - 136]
    mov  rdx, qword ptr [rbp - 112]
    xor  eax, eax
    call printf
    mov  rdi, r13
    call _p_tuzak_yaz
    lea  rdi, [rip + .LC_tuzak_mesaj_son_fmt]
    mov  rsi, qword ptr [rbp - 136]
    xor  eax, eax
    call printf

    cmp  r14, 0
    jle  .L_tuzak_ipucu_kontrol
    movsxd rax, dword ptr [rip + _p_kaynak_satir_sayisi]
    cmp  r14, rax
    jg   .L_tuzak_ipucu_kontrol

    lea  rax, [rip + _p_kaynak_satirlari]
    mov  rcx, r14
    dec  rcx
    mov  r12, qword ptr [rax + rcx*8]

    lea  rdi, [rbp - 80]
    mov  esi, 32
    lea  rdx, [rip + .LC_tuzak_satir_no_fmt]
    mov  rcx, r14
    xor  eax, eax
    call snprintf

    lea  rdi, [rip + .LC_tuzak_kod_fmt]
    mov  rsi, qword ptr [rbp - 120]
    lea  rdx, [rbp - 80]
    mov  rcx, qword ptr [rbp - 136]
    xor  eax, eax
    call printf
    mov  rdi, r12
    call _p_tuzak_yaz
    mov  edi, 10
    call putchar

    cmp  r15, 0
    jle  .L_tuzak_ipucu_kontrol

    lea  rdi, [rbp - 80]
    call strlen
    lea  r12, [rax + r15 - 1]

    lea  rdi, [rip + .LC_tuzak_iki_bosluk]
    xor  eax, eax
    call printf

    xor  r13d, r13d
.L_tuzak_bosluk_loop:
    cmp  r13, r12
    jge  .L_tuzak_sapka_bas
    mov  edi, 32
    call putchar
    inc  r13
    jmp  .L_tuzak_bosluk_loop

.L_tuzak_sapka_bas:
    lea  rdi, [rip + .LC_tuzak_sapka]
    mov  rsi, qword ptr [rbp - 104]
    mov  rdx, qword ptr [rbp - 136]
    xor  eax, eax
    call printf

.L_tuzak_ipucu_kontrol:
    test rbx, rbx
    jz   .L_tuzak_cikis
    cmp  byte ptr [rbx], 0
    je   .L_tuzak_cikis
    lea  rdi, [rip + .LC_tuzak_ipucu_fmt]
    mov  rsi, qword ptr [rbp - 128]
    mov  rdx, qword ptr [rbp - 136]
    mov  rcx, rbx
    xor  eax, eax
    call printf

.L_tuzak_cikis:
    xor  edi, edi
    call fflush
    # [Petek x86-64] Linux sys_exit(1) sistem çağrısı (syscall) ve exit(1)
    mov  eax, 60
    mov  edi, 1
    syscall
    mov  edi, 1
    call exit

# [Petek x86-64] İşaretli Taşma Tuzak İşleyicisi (_p_tuzak_tasma_isaretli)
# rdi=op_kod (1='+', 2='-', 3='*', 4='//', 5='neg', 6='mutlak'), rsi=a, rdx=b, rcx=tur_bilgi_ptr, r8=satir, r9=sutun
# tur_bilgi_ptr: [+0]=tur_adi, [+8]=alt_str, [+16]=ust_str
_p_tuzak_tasma_isaretli:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 552
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  qword ptr [rbp - 48], r8
    mov  qword ptr [rbp - 56], r9

    # s_a = _p_i128_to_str(a)
    mov  rax, r13
    cqo
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 128]
    call _p_i128_to_str

    # s_b = _p_i128_to_str(b)
    mov  rax, r14
    cqo
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 192]
    call _p_i128_to_str

    # 128-bit tam sonucu hesapla (rdx:rax)
    cmp  r12, 1
    je   .L_ti_add
    cmp  r12, 2
    je   .L_ti_sub
    cmp  r12, 3
    je   .L_ti_mul
    cmp  r12, 4
    je   .L_ti_div
    # neg veya mutlak: -(int128)a
    mov  rax, r13
    cqo
    not  rax
    not  rdx
    add  rax, 1
    adc  rdx, 0
    jmp  .L_ti_res_str
.L_ti_add:
    mov  rax, r13
    cqo
    mov  r8, rax
    mov  r9, rdx
    mov  rax, r14
    cqo
    add  rax, r8
    adc  rdx, r9
    jmp  .L_ti_res_str
.L_ti_sub:
    mov  rax, r13
    cqo
    mov  r8, rax
    mov  r9, rdx
    mov  rax, r14
    cqo
    sub  r8, rax
    sbb  r9, rdx
    mov  rax, r8
    mov  rdx, r9
    jmp  .L_ti_res_str
.L_ti_mul:
    mov  rax, r13
    imul r14
    jmp  .L_ti_res_str
.L_ti_div:
    # a // -1 taşması -> -(int128)a
    mov  rax, r13
    cqo
    not  rax
    not  rdx
    add  rax, 1
    adc  rdx, 0
.L_ti_res_str:
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 256]
    call _p_i128_to_str

    cmp  r12, 5
    je   .L_ti_fmt_eksi
    cmp  r12, 6
    je   .L_ti_fmt_mutlak

    # İkili işlem (+, -, *, //)
    lea  rbx, [rip + .LC_op_arti]
    cmp  r12, 1
    je   .L_ti_op_ok
    lea  rbx, [rip + .LC_op_eksi]
    cmp  r12, 2
    je   .L_ti_op_ok
    lea  rbx, [rip + .LC_op_carp]
    cmp  r12, 3
    je   .L_ti_op_ok
    lea  rbx, [rip + .LC_op_bol]
.L_ti_op_ok:
    sub  rsp, 32
    mov  rax, qword ptr [r15 + 16]
    mov  qword ptr [rsp + 16], rax
    mov  rax, qword ptr [r15 + 8]
    mov  qword ptr [rsp + 8], rax
    mov  rax, qword ptr [r15 + 0]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 560]
    mov  esi, 280
    lea  rdx, [rip + .LC_msg_tasma_op_fmt]
    lea  rcx, [rbp - 128]
    mov  r8, rbx
    lea  r9, [rbp - 192]
    # 7. argüman s_res -> [rsp + 0], 8. tur -> [rsp + 8], 9. alt -> [rsp + 16], 10. ust -> [rsp + 24]
    lea  rax, [rbp - 256]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r15 + 0]
    mov  qword ptr [rsp + 8], rax
    mov  rax, qword ptr [r15 + 8]
    mov  qword ptr [rsp + 16], rax
    mov  rax, qword ptr [r15 + 16]
    mov  qword ptr [rsp + 24], rax
    xor  eax, eax
    call snprintf
    add  rsp, 32

    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 560]
    mov  rdx, qword ptr [rbp - 48]
    mov  rcx, qword ptr [rbp - 56]
    lea  r8, [rip + .LC_ipucu_tasma_genel]
    call _p_tuzak_blok

.L_ti_fmt_eksi:
    sub  rsp, 16
    mov  rax, qword ptr [r15 + 8]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r15 + 16]
    mov  qword ptr [rsp + 8], rax
    lea  rdi, [rbp - 560]
    mov  esi, 280
    lea  rdx, [rip + .LC_msg_tasma_eksi_fmt]
    lea  rcx, [rbp - 128]
    lea  r8, [rbp - 256]
    mov  r9, qword ptr [r15 + 0]
    xor  eax, eax
    call snprintf
    add  rsp, 16

    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 560]
    mov  rdx, qword ptr [rbp - 48]
    mov  rcx, qword ptr [rbp - 56]
    lea  r8, [rip + .LC_ipucu_tasma_eksi]
    call _p_tuzak_blok

.L_ti_fmt_mutlak:
    sub  rsp, 16
    mov  rax, qword ptr [r15 + 8]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r15 + 16]
    mov  qword ptr [rsp + 8], rax
    lea  rdi, [rbp - 560]
    mov  esi, 280
    lea  rdx, [rip + .LC_msg_tasma_mutlak_fmt]
    lea  rcx, [rbp - 128]
    lea  r8, [rbp - 256]
    mov  r9, qword ptr [r15 + 0]
    xor  eax, eax
    call snprintf
    add  rsp, 16

    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 560]
    mov  rdx, qword ptr [rbp - 48]
    mov  rcx, qword ptr [rbp - 56]
    lea  r8, [rip + .LC_ipucu_tasma_kisa]
    call _p_tuzak_blok

# [Petek x86-64] Doğal Sayı Taşma Tuzak İşleyicisi (_p_tuzak_tasma_dogal)
# rdi=op_kod (1='+', 2='-', 3='*'), rsi=a, rdx=b, rcx=tur_bilgi_ptr, r8=satir, r9=sutun
_p_tuzak_tasma_dogal:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 552
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  qword ptr [rbp - 48], r8
    mov  qword ptr [rbp - 56], r9

    mov  rdi, r13
    xor  esi, esi
    lea  rdx, [rbp - 128]
    call _p_u128_to_str

    mov  rdi, r14
    xor  esi, esi
    lea  rdx, [rbp - 192]
    call _p_u128_to_str

    cmp  r12, 1
    je   .L_tu_add
    cmp  r12, 2
    je   .L_tu_sub
    # mul
    mov  rax, r13
    mul  r14
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 256]
    call _p_u128_to_str
    jmp  .L_tu_fmt
.L_tu_add:
    mov  rax, r13
    xor  edx, edx
    add  rax, r14
    adc  rdx, 0
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 256]
    call _p_u128_to_str
    jmp  .L_tu_fmt
.L_tu_sub:
    # a < b çıkarma taşması: sonuç negatif (- (b - a))
    xor  eax, eax
    xor  edx, edx
    mov  rax, r13
    sub  rax, r14
    sbb  rdx, 0
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 256]
    call _p_i128_to_str

.L_tu_fmt:
    lea  rbx, [rip + .LC_op_arti]
    cmp  r12, 1
    je   .L_tu_op_ok
    lea  rbx, [rip + .LC_op_eksi]
    cmp  r12, 2
    je   .L_tu_op_ok
    lea  rbx, [rip + .LC_op_carp]
.L_tu_op_ok:
    sub  rsp, 32
    lea  rax, [rbp - 256]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r15 + 0]
    mov  qword ptr [rsp + 8], rax
    mov  rax, qword ptr [r15 + 8]
    mov  qword ptr [rsp + 16], rax
    mov  rax, qword ptr [r15 + 16]
    mov  qword ptr [rsp + 24], rax
    lea  rdi, [rbp - 560]
    mov  esi, 280
    lea  rdx, [rip + .LC_msg_tasma_op_fmt]
    lea  rcx, [rbp - 128]
    mov  r8, rbx
    lea  r9, [rbp - 192]
    xor  eax, eax
    call snprintf
    add  rsp, 32

    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 560]
    mov  rdx, qword ptr [rbp - 48]
    mov  rcx, qword ptr [rbp - 56]
    lea  r8, [rip + .LC_ipucu_tasma_genel]
    call _p_tuzak_blok

.section .rodata
.LC_op_arti:
    .asciz "+"
.LC_op_eksi:
    .asciz "-"
.LC_op_carp:
    .asciz "*"
.LC_op_bol:
    .asciz "//"

    .align 8
_p_tinfo_tam8:
    .quad .LC_tn_tam8, .LC_ta_tam8, .LC_tu_tam8
_p_tinfo_tam16:
    .quad .LC_tn_tam16, .LC_ta_tam16, .LC_tu_tam16
_p_tinfo_tam32:
    .quad .LC_tn_tam32, .LC_ta_tam32, .LC_tu_tam32
_p_tinfo_tam64:
    .quad .LC_tn_tam64, .LC_ta_tam64, .LC_tu_tam64
_p_tinfo_dogal8:
    .quad .LC_tn_dogal8, .LC_sifir_str, .LC_tu_dogal8
_p_tinfo_dogal16:
    .quad .LC_tn_dogal16, .LC_sifir_str, .LC_tu_dogal16
_p_tinfo_dogal32:
    .quad .LC_tn_dogal32, .LC_sifir_str, .LC_tu_dogal32
_p_tinfo_dogal64:
    .quad .LC_tn_dogal64, .LC_sifir_str, .LC_tu_dogal64
_p_tinfo_boyut:
    .quad .LC_tn_boyut, .LC_sifir_str, .LC_tu_dogal64

.LC_tn_tam8:    .asciz "tam8"
.LC_ta_tam8:    .asciz "-128"
.LC_tu_tam8:    .asciz "127"
.LC_tn_tam16:   .asciz "tam16"
.LC_ta_tam16:   .asciz "-32768"
.LC_tu_tam16:   .asciz "32767"
.LC_tn_tam32:   .asciz "tam32"
.LC_ta_tam32:   .asciz "-2147483648"
.LC_tu_tam32:   .asciz "2147483647"
.LC_tn_tam64:   .asciz "tam64"
.LC_ta_tam64:   .asciz "-9223372036854775808"
.LC_tu_tam64:   .asciz "9223372036854775807"
.LC_tn_dogal8:  .asciz "doğal8"
.LC_tu_dogal8:  .asciz "255"
.LC_tn_dogal16: .asciz "doğal16"
.LC_tu_dogal16: .asciz "65535"
.LC_tn_dogal32: .asciz "doğal32"
.LC_tu_dogal32: .asciz "4294967295"
.LC_tn_dogal64: .asciz "doğal64"
.LC_tu_dogal64: .asciz "18446744073709551615"
.LC_tn_boyut:   .asciz "boyut"
.LC_tn_gercek32:.asciz "gerçek32"
.LC_tn_gercek64:.asciz "gerçek64"

.section .text

# [Petek x86-64] Temel Tuzak Yardımcıları
_p_tuzak_sifira_bolme:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_sifira_bolme]
    lea  r8, [rip + .LC_ipucu_sifira_bolme]
    call _p_tuzak_blok

_p_tuzak_negatif_us:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_negatif_us]
    lea  r8, [rip + .LC_ipucu_negatif_us]
    call _p_tuzak_blok

_p_tuzak_karekok_negatif:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_karekok_neg]
    lea  r8, [rip + .LC_ipucu_karekok_neg]
    call _p_tuzak_blok

_p_tuzak_deger_al_bos:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_deger_al_bos]
    lea  r8, [rip + .LC_ipucu_deger_al_bos]
    call _p_tuzak_blok

_p_tuzak_hata_al_basarili:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_hata_al_basarili]
    lea  r8, [rip + .LC_ipucu_sonuc_al]
    call _p_tuzak_blok

_p_tuzak_deger_al_hatali:
    push rbp
    mov  rbp, rsp
    mov  rdx, rdi
    mov  rcx, rsi
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rip + .LC_msg_deger_al_hatali]
    lea  r8, [rip + .LC_ipucu_sonuc_al]
    call _p_tuzak_blok

# rdi=mesaj_ptr_or_null, rsi=satir, rdx=sutun
_p_tuzak_sozlesme:
    push rbp
    mov  rbp, rsp
    mov  rcx, rdx
    mov  rdx, rsi
    mov  rsi, rdi
    test rsi, rsi
    jnz  .L_tuzak_soz_go
    lea  rsi, [rip + .LC_msg_sozlesme_varsayilan]
.L_tuzak_soz_go:
    lea  rdi, [rip + .LC_tur_sozlesme_hatasi]
    lea  r8, [rip + .LC_ipucu_sozlesme]
    call _p_tuzak_blok

# rdi=n, rsi=tur_adi, rdx=w, rcx=satir, r8=sutun
_p_tuzak_kaydirma:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    sub  rsp, 272
    mov  r12, rcx
    mov  r13, r8
    mov  rcx, rdi
    mov  r8, rsi
    mov  r9, rdx
    lea  eax, [rdx - 1]
    sub  rsp, 16
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 272]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_kaydirma_fmt]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 272]
    mov  rdx, r12
    mov  rcx, r13
    lea  r8, [rip + .LC_ipucu_kaydirma]
    call _p_tuzak_blok

# rdi=kosul, rsi=mesaj_ptr_or_null, rdx=satir, rcx=sutun, r8=mesaj_uzunlugu
_p_dogrula:
    test rdi, rdi
    jnz  .L_dogrula_ok
    push rbp
    mov  rbp, rsp
    test rsi, rsi
    jz   .L_dogrula_def
    test r8, r8
    jz   .L_dogrula_def
    push rdx
    push rcx
    mov  rdi, rsi
    mov  rsi, r8
    call _p_tuzak_metni
    mov  rsi, rax
    pop  rcx
    pop  rdx
    jmp  .L_dogrula_go
.L_dogrula_def:
    lea  rsi, [rip + .LC_msg_dogrula_varsayilan]
.L_dogrula_go:
    lea  rdi, [rip + .LC_tur_dogrulama_hatasi]
    xor  r8d, r8d
    call _p_tuzak_blok
.L_dogrula_ok:
    ret

# [Petek x86-64] 0-Tabanlı İndeks Tuzağı
# rdi=idx, rsi=len, rdx=satir, rcx=sutun, r8=is_write (0=oku, 1=yaz, 2=cikar)
_p_tuzak_indeks_ortak:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 400
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    lea  rdx, [rip + .LC_msg_indeks_sinir_fmt]
    cmp  r8, 1
    jne  .L_tio_chk2
    lea  rdx, [rip + .LC_msg_liste_boyutu_fmt]
    jmp  .L_tio_fmt_msg
.L_tio_chk2:
    cmp  r8, 2
    jne  .L_tio_fmt_msg
    lea  rdx, [rip + .LC_msg_cikar_sinir_fmt]
.L_tio_fmt_msg:
    lea  rdi, [rbp - 160]
    mov  esi, 128
    mov  rcx, r12
    xor  eax, eax
    call snprintf

    test r13, r13
    jnz  .L_tio_nonempty
    lea  r8, [rip + .LC_ipucu_dizi_bos]
    jmp  .L_tio_call
.L_tio_nonempty:
    lea  rdi, [rbp - 416]
    mov  esi, 256
    lea  rdx, [rip + .LC_ipucu_indeks_sinir_fmt]
    mov  rcx, r13
    lea  r8, [r13 - 1]
    mov  r9, r13
    xor  eax, eax
    call snprintf
    lea  r8, [rbp - 416]
.L_tio_call:
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rbp - 160]
    mov  rdx, r14
    mov  rcx, r15
    call _p_tuzak_blok

# [Petek x86-64] 0-Tabanlı Donanım Uzaklık Sınır Tuzağı (_p_tuzak_uzaklik)
# rdi=off, rsi=len, rdx=satir, rcx=sutun
_p_tuzak_uzaklik:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    sub  rsp, 160
    mov  r12, rdx
    mov  r13, rcx
    mov  r8, rsi
    mov  rcx, rdi
    lea  rdi, [rbp - 176]
    mov  esi, 160
    lea  rdx, [rip + .LC_msg_uzaklik_sinir_fmt]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_indeks_hatasi]
    lea  rsi, [rbp - 176]
    mov  rdx, r12
    mov  rcx, r13
    lea  r8, [rip + .LC_ipucu_uzaklik_sinir]
    call _p_tuzak_blok
"""

ASM_CALISMA_ZAMANI_BASLIGI += r"""
# [Petek x86-64] kes_böl Taşma Tuzağı (_p_tuzak_kes_bol_tasma: rdi=a, rsi=b, rdx=tinfo, rcx=satir, r8=sutun)
_p_tuzak_kes_bol_tasma:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    sub  rsp, 288
    mov  r12, rcx
    mov  r13, r8
    mov  r10, rdx
    mov  rcx, rdi
    mov  r8, rsi
    mov  r9, qword ptr [r10 + 0]
    sub  rsp, 16
    mov  rax, qword ptr [r10 + 8]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r10 + 16]
    mov  qword ptr [rsp + 8], rax
    lea  rdi, [rbp - 288]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_tasma_kes_bol_fmt]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 288]
    mov  rdx, r12
    mov  rcx, r13
    lea  r8, [rip + .LC_ipucu_tasma_kisa]
    call _p_tuzak_blok

# [Petek x86-64] Üs Alma Metin Hesaplayıcısı (_p_us_metin_hesapla: rdi=base, rsi=exp, rdx=out_buf)
_p_us_metin_hesapla:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 536
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    xor  r15d, r15d
    test r12, r12
    jns  .L_umh_pos
    test r13, 1
    jz   .L_umh_neg_abs
    mov  r15d, 1
.L_umh_neg_abs:
    not  r12
    inc  r12
.L_umh_pos:
    lea  rdi, [rbp - 560]
    xor  esi, esi
    mov  edx, 512
    call memset
    mov  byte ptr [rbp - 560], 1
    mov  ebx, 1
    xor  r8d, r8d
.L_umh_step_loop:
    cmp  r8, r13
    jae  .L_umh_format
    xor  r9d, r9d
    xor  r10d, r10d
.L_umh_digit_loop:
    cmp  r10d, ebx
    jge  .L_umh_carry_loop
    movzx eax, byte ptr [rbp - 560 + r10]
    mul  r12
    add  rax, r9
    mov  ecx, 10
    xor  edx, edx
    div  rcx
    mov  byte ptr [rbp - 560 + r10], dl
    mov  r9, rax
    inc  r10d
    jmp  .L_umh_digit_loop
.L_umh_carry_loop:
    test r9, r9
    jz   .L_umh_next_step
    cmp  ebx, 510
    jge  .L_umh_next_step
    mov  rax, r9
    mov  ecx, 10
    xor  edx, edx
    div  rcx
    movsxd r11, ebx
    mov  byte ptr [rbp - 560 + r11], dl
    mov  r9, rax
    inc  ebx
    jmp  .L_umh_carry_loop
.L_umh_next_step:
    inc  r8
    jmp  .L_umh_step_loop
.L_umh_format:
    xor  ecx, ecx
    test r15d, r15d
    jz   .L_umh_rev_loop
    mov  byte ptr [r14], 45
    mov  ecx, 1
.L_umh_rev_loop:
    test ebx, ebx
    jle  .L_umh_done
    dec  ebx
    movsxd rax, ebx
    movzx edx, byte ptr [rbp - 560 + rax]
    add  dl, 48
    mov  byte ptr [r14 + rcx], dl
    inc  rcx
    jmp  .L_umh_rev_loop
.L_umh_done:
    mov  byte ptr [r14 + rcx], 0
    add  rsp, 536
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] İşaretli Tam Sayı Üs Alma (_p_us_isaretli)
# rdi=base, rsi=exp, rdx=alt_val, rcx=ust_val, r8=tinfo_ptr, r9=satir, [rbp+16]=sutun
_p_us_isaretli:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 1176
    mov  r12, rdi
    mov  r13, rsi
    mov  qword ptr [rbp - 48], rdx
    mov  qword ptr [rbp - 56], rcx
    mov  r14, r8
    mov  r15, r9
    mov  rbx, qword ptr [rbp + 16]

    test r13, r13
    js   .L_usi_neg_exp
    test r12, r12
    jnz  .L_usi_chk1
    test r13, r13
    sete al
    movzx eax, al
    jmp  .L_usi_ret
.L_usi_chk1:
    cmp  r12, 1
    jne  .L_usi_chkm1
    mov  eax, 1
    jmp  .L_usi_ret
.L_usi_chkm1:
    cmp  r12, -1
    jne  .L_usi_chk_exp64
    mov  eax, 1
    mov  rcx, -1
    test r13, 1
    cmovnz rax, rcx
    jmp  .L_usi_ret
.L_usi_chk_exp64:
    cmp  r13, 64
    jg   .L_usi_tasma_buyuk

    mov  rax, 1
    xor  ecx, ecx
.L_usi_loop:
    cmp  rcx, r13
    jge  .L_usi_range_chk
    imul rax, r12
    jo   .L_usi_tasma_hesapla
    inc  rcx
    jmp  .L_usi_loop
.L_usi_range_chk:
    cmp  rax, qword ptr [rbp - 48]
    jl   .L_usi_tasma_hesapla
    cmp  rax, qword ptr [rbp - 56]
    jg   .L_usi_tasma_hesapla
.L_usi_ret:
    add  rsp, 1176
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_usi_neg_exp:
    mov  rdi, r15
    mov  rsi, rbx
    call _p_tuzak_negatif_us
.L_usi_tasma_buyuk:
    sub  rsp, 16
    mov  rax, qword ptr [r14 + 8]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 8], rax
    lea  rdi, [rbp - 640]
    mov  esi, 512
    lea  rdx, [rip + .LC_msg_tasma_us_buyuk_i_fmt]
    mov  rcx, r12
    mov  r8, r13
    mov  r9, qword ptr [r14 + 0]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 640]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_tasma_eksi]
    call _p_tuzak_blok
.L_usi_tasma_hesapla:
    mov  rdi, r12
    mov  rsi, r13
    lea  rdx, [rbp - 1168]
    call _p_us_metin_hesapla
    sub  rsp, 32
    mov  rax, qword ptr [r14 + 0]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r14 + 8]
    mov  qword ptr [rsp + 8], rax
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 16], rax
    lea  rdi, [rbp - 640]
    mov  esi, 576
    lea  rdx, [rip + .LC_msg_tasma_us_i_fmt]
    mov  rcx, r12
    mov  r8, r13
    lea  r9, [rbp - 1168]
    xor  eax, eax
    call snprintf
    add  rsp, 32
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 640]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_tasma_genel]
    call _p_tuzak_blok

# [Petek x86-64] Doğal Sayı Üs Alma (_p_us_dogal)
# rdi=base, rsi=exp, rdx=ust_val, rcx=tinfo_ptr, r8=satir, r9=sutun
_p_us_dogal:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 1176
    mov  r12, rdi
    mov  r13, rsi
    mov  qword ptr [rbp - 48], rdx
    mov  r14, rcx
    mov  r15, r8
    mov  rbx, r9

    test r13, r13
    js   .L_usd_neg_exp
    test r12, r12
    jnz  .L_usd_chk1
    test r13, r13
    sete al
    movzx eax, al
    jmp  .L_usd_ret
.L_usd_chk1:
    cmp  r12, 1
    jne  .L_usd_chk64
    mov  eax, 1
    jmp  .L_usd_ret
.L_usd_chk64:
    cmp  r13, 64
    jg   .L_usd_tasma_buyuk

    mov  rax, 1
    xor  ecx, ecx
.L_usd_loop:
    cmp  rcx, r13
    jge  .L_usd_range_chk
    mul  r12
    jc   .L_usd_tasma_hesapla
    inc  rcx
    jmp  .L_usd_loop
.L_usd_range_chk:
    cmp  rax, qword ptr [rbp - 48]
    ja   .L_usd_tasma_hesapla
.L_usd_ret:
    add  rsp, 1176
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_usd_neg_exp:
    mov  rdi, r15
    mov  rsi, rbx
    call _p_tuzak_negatif_us
.L_usd_tasma_buyuk:
    sub  rsp, 16
    mov  rax, qword ptr [r14 + 8]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 8], rax
    lea  rdi, [rbp - 640]
    mov  esi, 512
    lea  rdx, [rip + .LC_msg_tasma_us_buyuk_u_fmt]
    mov  rcx, r12
    mov  r8, r13
    mov  r9, qword ptr [r14 + 0]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 640]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_tasma_eksi]
    call _p_tuzak_blok
.L_usd_tasma_hesapla:
    mov  rdi, r12
    mov  rsi, r13
    lea  rdx, [rbp - 1168]
    call _p_us_metin_hesapla
    sub  rsp, 32
    mov  rax, qword ptr [r14 + 0]
    mov  qword ptr [rsp + 0], rax
    mov  rax, qword ptr [r14 + 8]
    mov  qword ptr [rsp + 8], rax
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 16], rax
    lea  rdi, [rbp - 640]
    mov  esi, 576
    lea  rdx, [rip + .LC_msg_tasma_us_u_fmt]
    mov  rcx, r12
    mov  r8, r13
    lea  r9, [rbp - 1168]
    xor  eax, eax
    call snprintf
    add  rsp, 32
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 640]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_tasma_genel]
    call _p_tuzak_blok

# [Petek x86-64] Gerçek Sayılarda Taban Bölme ve Kalan (_p_taban_bol_g64, _p_taban_kalan_g64)
# xmm0=vx, xmm1=wx, rdi=satir, rsi=sutun -> xmm0, rax
_p_taban_bol_g64:
    push rbp
    mov  rbp, rsp
    sub  rsp, 48
    xorpd xmm2, xmm2
    ucomisd xmm1, xmm2
    jp   .L_tbg_ok
    jne  .L_tbg_ok
    call _p_tuzak_sifira_bolme
.L_tbg_ok:
    movsd qword ptr [rbp - 8], xmm0
    movsd qword ptr [rbp - 16], xmm1
    call fmod
    movsd qword ptr [rbp - 24], xmm0
    movsd xmm1, qword ptr [rbp - 8]
    subsd xmm1, xmm0
    divsd xmm1, qword ptr [rbp - 16]
    movsd qword ptr [rbp - 32], xmm1

    xorpd xmm2, xmm2
    ucomisd xmm0, xmm2
    jp   .L_tbg_nonzero
    je   .L_tbg_zero_mod
.L_tbg_nonzero:
    # (wx < 0.0) != (mod < 0.0)
    movsd xmm3, qword ptr [rbp - 16]
    xorpd xmm2, xmm2
    ucomisd xmm2, xmm3
    seta al
    ucomisd xmm2, xmm0
    seta cl
    cmp  al, cl
    je   .L_tbg_floor
    movsd xmm1, qword ptr [rbp - 32]
    subsd xmm1, qword ptr [rip + .LC_f64_one]
    movsd qword ptr [rbp - 32], xmm1
    jmp  .L_tbg_floor
.L_tbg_zero_mod:
    movsd xmm0, qword ptr [rbp - 8]
    divsd xmm0, qword ptr [rbp - 16]
    movsd xmm1, xmm0
    movsd xmm0, qword ptr [rbp - 32]
    call copysign
    movsd qword ptr [rbp - 32], xmm0
.L_tbg_floor:
    movsd xmm0, qword ptr [rbp - 32]
    call floor
    movsd xmm1, qword ptr [rbp - 32]
    subsd xmm1, xmm0
    ucomisd xmm1, qword ptr [rip + .LC_f64_half]
    jbe  .L_tbg_done
    addsd xmm0, qword ptr [rip + .LC_f64_one]
.L_tbg_done:
    movq rax, xmm0
    mov  rsp, rbp
    pop  rbp
    ret

_p_taban_kalan_g64:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    xorpd xmm2, xmm2
    ucomisd xmm1, xmm2
    jp   .L_tkg_ok
    jne  .L_tkg_ok
    call _p_tuzak_sifira_bolme
.L_tkg_ok:
    movsd qword ptr [rbp - 8], xmm0
    movsd qword ptr [rbp - 16], xmm1
    call fmod
    xorpd xmm2, xmm2
    ucomisd xmm0, xmm2
    jp   .L_tkg_nonzero
    je   .L_tkg_zero
.L_tkg_nonzero:
    movsd xmm3, qword ptr [rbp - 16]
    ucomisd xmm2, xmm3
    seta al
    ucomisd xmm2, xmm0
    seta cl
    cmp  al, cl
    je   .L_tkg_done
    addsd xmm0, xmm3
    jmp  .L_tkg_done
.L_tkg_zero:
    xorpd xmm0, xmm0
    movsd xmm1, qword ptr [rbp - 16]
    call copysign
.L_tkg_done:
    movq rax, xmm0
    mov  rsp, rbp
    pop  rbp
    ret

# [Petek x86-64] Gerçek64 ve Gerçek32 Biçimlendirme (_p_format_g64, _p_format_g32)
# xmm0=fx, rdi=out_buf
_p_format_g64:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 200
    mov  r12, rdi
    movsd qword ptr [rbp - 48], xmm0

    # isnan kontrolü
    ucomisd xmm0, xmm0
    jnp  .L_fg64_not_nan
    mov  rdi, r12
    lea  rsi, [rip + .LC_belirsiz_str]
    call strcpy
    jmp  .L_fg64_ret
.L_fg64_not_nan:
    # signbit ve fabs
    movq rax, xmm0
    mov  r13, rax
    shr  r13, 63
    mov  rcx, 0x7FFFFFFFFFFFFFFF
    and  rax, rcx
    mov  rcx, 0x7FF0000000000000
    cmp  rax, rcx
    jne  .L_fg64_not_inf
    test r13, r13
    jz   .L_fg64_pos_inf
    mov  rdi, r12
    lea  rsi, [rip + .LC_eksi_sonsuz_str]
    call strcpy
    jmp  .L_fg64_ret
.L_fg64_pos_inf:
    mov  rdi, r12
    lea  rsi, [rip + .LC_sonsuz_str]
    call strcpy
    jmp  .L_fg64_ret
.L_fg64_not_inf:
    test rax, rax
    jnz  .L_fg64_nonzero
    test r13, r13
    jz   .L_fg64_pos_zero
    mov  rdi, r12
    lea  rsi, [rip + .LC_eksi_sifir_str]
    call strcpy
    jmp  .L_fg64_ret
.L_fg64_pos_zero:
    mov  rdi, r12
    lea  rsi, [rip + .LC_sifir_str]
    call strcpy
    jmp  .L_fg64_ret
.L_fg64_nonzero:
    movq xmm0, rax
    movsd qword ptr [rbp - 56], xmm0

    mov  r14d, 16
    xor  ebx, ebx
.L_fg64_p_loop:
    cmp  ebx, 16
    jg   .L_fg64_p_found
    lea  rdi, [rbp - 128]
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_exp]
    mov  ecx, ebx
    movsd xmm0, qword ptr [rbp - 56]
    mov  eax, 1
    call snprintf
    lea  rdi, [rbp - 128]
    xor  esi, esi
    call strtod
    ucomisd xmm0, qword ptr [rbp - 56]
    jp   .L_fg64_p_next
    jne  .L_fg64_p_next
    mov  r14d, ebx
    jmp  .L_fg64_p_found
.L_fg64_p_next:
    inc  ebx
    jmp  .L_fg64_p_loop
.L_fg64_p_found:
    lea  rdi, [rbp - 128]
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_exp]
    mov  ecx, r14d
    movsd xmm0, qword ptr [rbp - 56]
    mov  eax, 1
    call snprintf

    # 'e' konumunu bul ve rakamları çıkar
    lea  rdi, [rbp - 128]
    mov  esi, 101
    call strchr
    mov  r15, rax

    xor  r14d, r14d
    lea  rcx, [rbp - 128]
.L_fg64_d_loop:
    cmp  rcx, r15
    jae  .L_fg64_d_done
    movzx eax, byte ptr [rcx]
    cmp  al, 48
    jb   .L_fg64_d_next
    cmp  al, 57
    ja   .L_fg64_d_next
    mov  byte ptr [rbp - 192 + r14], al
    inc  r14
.L_fg64_d_next:
    inc  rcx
    jmp  .L_fg64_d_loop
.L_fg64_d_done:
    mov  byte ptr [rbp - 192 + r14], 0
    lea  rdi, [r15 + 1]
    call atoi
    movsxd rbx, eax

    mov  r15, r12
    test r13, r13
    jz   .L_fg64_chk_range
    mov  byte ptr [r15], 45
    inc  r15
.L_fg64_chk_range:
    cmp  rbx, -4
    jl   .L_fg64_sci
    cmp  rbx, 16
    jge  .L_fg64_sci

    cmp  rbx, 0
    jl   .L_fg64_neg_exp_fix
    # exp_val >= 0: int_digits = exp_val + 1
    lea  r13, [rbx + 1]
    cmp  r14, r13
    jg   .L_fg64_pos_frac
    # dcount <= int_digits
    mov  rdi, r15
    lea  rsi, [rbp - 192]
    mov  rdx, r14
    call memcpy
    add  r15, r14
    mov  rcx, r13
    sub  rcx, r14
.L_fg64_pad0_loop:
    test rcx, rcx
    jle  .L_fg64_term
    mov  byte ptr [r15], 48
    inc  r15
    dec  rcx
    jmp  .L_fg64_pad0_loop
.L_fg64_pos_frac:
    mov  rdi, r15
    lea  rsi, [rbp - 192]
    mov  rdx, r13
    call memcpy
    add  r15, r13
    mov  byte ptr [r15], 46
    inc  r15
    mov  rdx, r14
    sub  rdx, r13
    mov  rdi, r15
    lea  rsi, [rbp - 192 + r13]
    mov  r13, rdx
    call memcpy
    add  r15, r13
    jmp  .L_fg64_term

.L_fg64_neg_exp_fix:
    mov  byte ptr [r15], 48
    mov  byte ptr [r15 + 1], 46
    add  r15, 2
    mov  rcx, rbx
    neg  rcx
    dec  rcx
.L_fg64_lead0_loop:
    test rcx, rcx
    jle  .L_fg64_copy_all_d
    mov  byte ptr [r15], 48
    inc  r15
    dec  rcx
    jmp  .L_fg64_lead0_loop
.L_fg64_copy_all_d:
    mov  rdi, r15
    lea  rsi, [rbp - 192]
    mov  rdx, r14
    call memcpy
    add  r15, r14
    jmp  .L_fg64_term

.L_fg64_sci:
    movzx eax, byte ptr [rbp - 192]
    mov  byte ptr [r15], al
    inc  r15
    cmp  r14, 1
    jle  .L_fg64_sci_e
    mov  byte ptr [r15], 46
    inc  r15
    lea  rdx, [r14 - 1]
    mov  rdi, r15
    lea  rsi, [rbp - 191]
    mov  r13, rdx
    call memcpy
    add  r15, r13
.L_fg64_sci_e:
    mov  byte ptr [r15], 101
    inc  r15
    cmp  rbx, 0
    jl   .L_fg64_sci_neg
    mov  byte ptr [r15], 43
    inc  r15
    jmp  .L_fg64_sci_exp_num
.L_fg64_sci_neg:
    mov  byte ptr [r15], 45
    inc  r15
    neg  rbx
.L_fg64_sci_exp_num:
    cmp  rbx, 10
    jge  .L_fg64_sci_sprintf
    mov  byte ptr [r15], 48
    inc  r15
.L_fg64_sci_sprintf:
    mov  rdi, r15
    lea  rsi, [rip + .LC_fmt_exp_d]
    mov  rdx, rbx
    xor  eax, eax
    call sprintf
    jmp  .L_fg64_ret

.L_fg64_term:
    mov  byte ptr [r15], 0
.L_fg64_ret:
    add  rsp, 200
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# xmm0=fx (float32), rdi=out_buf
_p_format_g32:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    sub  rsp, 104
    mov  r12, rdi
    movss dword ptr [rbp - 28], xmm0

    ucomiss xmm0, xmm0
    jnp  .L_fg32_not_nan
    mov  rdi, r12
    lea  rsi, [rip + .LC_belirsiz_str]
    call strcpy
    jmp  .L_fg32_ret
.L_fg32_not_nan:
    movd eax, xmm0
    mov  r13d, eax
    shr  r13d, 31
    and  eax, 0x7FFFFFFF
    cmp  eax, 0x7F800000
    jne  .L_fg32_not_inf
    test r13d, r13d
    jz   .L_fg32_pos_inf
    mov  rdi, r12
    lea  rsi, [rip + .LC_eksi_sonsuz_str]
    call strcpy
    jmp  .L_fg32_ret
.L_fg32_pos_inf:
    mov  rdi, r12
    lea  rsi, [rip + .LC_sonsuz_str]
    call strcpy
    jmp  .L_fg32_ret
.L_fg32_not_inf:
    test eax, eax
    jnz  .L_fg32_nonzero
    test r13d, r13d
    jz   .L_fg32_pos_zero
    mov  rdi, r12
    lea  rsi, [rip + .LC_eksi_sifir_str]
    call strcpy
    jmp  .L_fg32_ret
.L_fg32_pos_zero:
    mov  rdi, r12
    lea  rsi, [rip + .LC_sifir_str]
    call strcpy
    jmp  .L_fg32_ret
.L_fg32_nonzero:
    mov  ebx, 1
.L_fg32_loop:
    cmp  ebx, 9
    jg   .L_fg32_fallback
    lea  rdi, [rbp - 96]
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_g32]
    mov  ecx, ebx
    movss xmm0, dword ptr [rbp - 28]
    cvtss2sd xmm0, xmm0
    mov  eax, 1
    call snprintf
    lea  rdi, [rbp - 96]
    xor  esi, esi
    call strtof
    ucomiss xmm0, dword ptr [rbp - 28]
    jp   .L_fg32_next
    jne  .L_fg32_next
    mov  rdi, r12
    lea  rsi, [rbp - 96]
    call strcpy
    jmp  .L_fg32_strip
.L_fg32_next:
    inc  ebx
    jmp  .L_fg32_loop
.L_fg32_fallback:
    mov  rdi, r12
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_g32_9]
    movss xmm0, dword ptr [rbp - 28]
    cvtss2sd xmm0, xmm0
    mov  eax, 1
    call snprintf
.L_fg32_strip:
    mov  rdi, r12
    mov  esi, 101
    call strchr
    test rax, rax
    jnz  .L_fg32_ret
    mov  rdi, r12
    mov  esi, 46
    call strchr
    test rax, rax
    jz   .L_fg32_ret
    mov  rdi, r12
    call strlen
    lea  rcx, [r12 + rax - 1]
.L_fg32_strip_loop:
    cmp  byte ptr [rcx], 48
    jne  .L_fg32_strip_dot
    mov  byte ptr [rcx], 0
    dec  rcx
    jmp  .L_fg32_strip_loop
.L_fg32_strip_dot:
    cmp  byte ptr [rcx], 46
    jne  .L_fg32_ret
    mov  byte ptr [rcx], 0
.L_fg32_ret:
    add  rsp, 104
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] Dinamik Metin Formatlama Tamponu (p_buf: [+0]=data, [+8]=len, [+16]=cap)
_p_buf_init:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 8
    mov  r12, rdi
    mov  qword ptr [r12 + 8], 0
    mov  qword ptr [r12 + 16], 128
    mov  edi, 128
    call _p_arena_alloc
    mov  qword ptr [r12 + 0], rax
    mov  byte ptr [rax], 0
    add  rsp, 8
    pop  r12
    pop  rbp
    ret

_p_buf_putc:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rdi
    mov  r13d, esi
    mov  rax, qword ptr [r12 + 8]
    add  rax, 2
    cmp  rax, qword ptr [r12 + 16]
    jb   .L_bputc_ok
    mov  rdi, qword ptr [r12 + 16]
    add  rdi, 128
    shl  rdi, 1
    mov  qword ptr [r12 + 16], rdi
    call _p_arena_alloc
    mov  rdi, rax
    mov  rsi, qword ptr [r12 + 0]
    mov  rdx, qword ptr [r12 + 8]
    mov  qword ptr [r12 + 0], rax
    call memcpy
.L_bputc_ok:
    mov  rax, qword ptr [r12 + 0]
    mov  rcx, qword ptr [r12 + 8]
    mov  byte ptr [rax + rcx], r13b
    inc  rcx
    mov  byte ptr [rax + rcx], 0
    mov  qword ptr [r12 + 8], rcx
    pop  r13
    pop  r12
    pop  rbp
    ret

# rdi=buf_ptr, rsi=str_ptr, rdx=str_len
_p_buf_put_mem:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    test r14, r14
    jz   .L_bpm_done
    mov  rax, qword ptr [r12 + 8]
    add  rax, r14
    inc  rax
    cmp  rax, qword ptr [r12 + 16]
    jb   .L_bpm_ok
    mov  rdi, qword ptr [r12 + 16]
    add  rdi, r14
    add  rdi, 128
    shl  rdi, 1
    mov  qword ptr [r12 + 16], rdi
    call _p_arena_alloc
    mov  rbx, rax
    mov  rdi, rax
    mov  rsi, qword ptr [r12 + 0]
    mov  rdx, qword ptr [r12 + 8]
    call memcpy
    mov  qword ptr [r12 + 0], rbx
.L_bpm_ok:
    mov  rdi, qword ptr [r12 + 0]
    add  rdi, qword ptr [r12 + 8]
    mov  rsi, r13
    mov  rdx, r14
    call memcpy
    mov  rcx, qword ptr [r12 + 8]
    add  rcx, r14
    mov  qword ptr [r12 + 8], rcx
    mov  rax, qword ptr [r12 + 0]
    mov  byte ptr [rax + rcx], 0
.L_bpm_done:
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# rdi=buf_ptr, rsi=c_str
_p_buf_puts:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rdi
    mov  r13, rsi
    mov  rdi, rsi
    call strlen
    mov  rdi, r12
    mov  rsi, r13
    mov  rdx, rax
    call _p_buf_put_mem
    pop  r13
    pop  r12
    pop  rbp
    ret

# rdi=buf_ptr, rsi=cp (uint32_t)
_p_buf_put_utf8:
    push rbp
    mov  rbp, rsp
    sub  rsp, 16
    mov  eax, esi
    cmp  eax, 0x7F
    ja   .L_bpu_2
    mov  byte ptr [rbp - 8], al
    mov  esi, eax
    call _p_buf_putc
    mov  rsp, rbp
    pop  rbp
    ret
.L_bpu_2:
    cmp  eax, 0x7FF
    ja   .L_bpu_3
    mov  ecx, eax
    shr  ecx, 6
    and  ecx, 0x1F
    or   ecx, 0xC0
    mov  byte ptr [rbp - 8], cl
    and  eax, 0x3F
    or   eax, 0x80
    mov  byte ptr [rbp - 7], al
    lea  rsi, [rbp - 8]
    mov  edx, 2
    call _p_buf_put_mem
    mov  rsp, rbp
    pop  rbp
    ret
.L_bpu_3:
    cmp  eax, 0xFFFF
    ja   .L_bpu_4
    mov  ecx, eax
    shr  ecx, 12
    and  ecx, 0x0F
    or   ecx, 0xE0
    mov  byte ptr [rbp - 8], cl
    mov  ecx, eax
    shr  ecx, 6
    and  ecx, 0x3F
    or   ecx, 0x80
    mov  byte ptr [rbp - 7], cl
    and  eax, 0x3F
    or   eax, 0x80
    mov  byte ptr [rbp - 6], al
    lea  rsi, [rbp - 8]
    mov  edx, 3
    call _p_buf_put_mem
    mov  rsp, rbp
    pop  rbp
    ret
.L_bpu_4:
    mov  ecx, eax
    shr  ecx, 18
    and  ecx, 0x07
    or   ecx, 0xF0
    mov  byte ptr [rbp - 8], cl
    mov  ecx, eax
    shr  ecx, 12
    and  ecx, 0x3F
    or   ecx, 0x80
    mov  byte ptr [rbp - 7], cl
    mov  ecx, eax
    shr  ecx, 6
    and  ecx, 0x3F
    or   ecx, 0x80
    mov  byte ptr [rbp - 6], cl
    and  eax, 0x3F
    or   eax, 0x80
    mov  byte ptr [rbp - 5], al
    lea  rsi, [rbp - 8]
    mov  edx, 4
    call _p_buf_put_mem
    mov  rsp, rbp
    pop  rbp
    ret

# [Petek x86-64] Temel Türlerin Temsil, Metin ve Yazdırma İşlevleri
# _p_temsil_tam64(rdi=v, rsi=buf_ptr, rdx=in_c)
_p_temsil_tam8:
_p_temsil_tam16:
_p_temsil_tam32:
_p_temsil_tam64:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 72
    mov  r12, rsi
    mov  rcx, rdi
    lea  rdi, [rbp - 72]
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_i64]
    xor  eax, eax
    call snprintf
    mov  rdi, r12
    lea  rsi, [rbp - 72]
    call _p_buf_puts
    add  rsp, 72
    pop  r12
    pop  rbp
    ret

_p_temsil_dogal8:
_p_temsil_dogal16:
_p_temsil_dogal32:
_p_temsil_dogal64:
_p_temsil_boyut:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 72
    mov  r12, rsi
    mov  rcx, rdi
    lea  rdi, [rbp - 72]
    mov  esi, 64
    lea  rdx, [rip + .LC_fmt_u64]
    xor  eax, eax
    call snprintf
    mov  rdi, r12
    lea  rsi, [rbp - 72]
    call _p_buf_puts
    add  rsp, 72
    pop  r12
    pop  rbp
    ret

_p_temsil_mantik:
    push rbp
    mov  rbp, rsp
    mov  rax, rdi
    mov  rdi, rsi
    lea  rsi, [rip + .LC_dogru_str]
    lea  rcx, [rip + .LC_yanlis_str]
    test rax, rax
    cmovz rsi, rcx
    call _p_buf_puts
    pop  rbp
    ret

# rdi=bits, rsi=buf_ptr, rdx=in_c
_p_temsil_gercek64:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 136
    mov  r12, rsi
    movq xmm0, rdi
    lea  rdi, [rbp - 136]
    call _p_format_g64
    mov  rdi, r12
    lea  rsi, [rbp - 136]
    call _p_buf_puts
    add  rsp, 136
    pop  r12
    pop  rbp
    ret

_p_temsil_gercek32:
    push rbp
    mov  rbp, rsp
    push r12
    sub  rsp, 72
    mov  r12, rsi
    movd xmm0, edi
    lea  rdi, [rbp - 72]
    call _p_format_g32
    mov  rdi, r12
    lea  rsi, [rbp - 72]
    call _p_buf_puts
    add  rsp, 72
    pop  r12
    pop  rbp
    ret

# rdi=cp, rsi=buf_ptr, rdx=in_c
_p_temsil_karakter:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12d, edi
    mov  r13, rsi
    test edx, edx
    jz   .L_tkar_raw
    mov  rdi, r13
    mov  esi, 34
    call _p_buf_putc
    cmp  r12d, 34
    je   .L_tkar_q
    cmp  r12d, 92
    je   .L_tkar_bs
    cmp  r12d, 10
    je   .L_tkar_n
    cmp  r12d, 9
    je   .L_tkar_t
    cmp  r12d, 13
    je   .L_tkar_r
    mov  rdi, r13
    mov  esi, r12d
    call _p_buf_put_utf8
    jmp  .L_tkar_close
.L_tkar_q:
    mov  rdi, r13
    lea  rsi, [rip + .LC_kacis_tirnak]
    call _p_buf_puts
    jmp  .L_tkar_close
.L_tkar_bs:
    mov  rdi, r13
    lea  rsi, [rip + .LC_kacis_ters_bolu]
    call _p_buf_puts
    jmp  .L_tkar_close
.L_tkar_n:
    mov  rdi, r13
    lea  rsi, [rip + .LC_kacis_n]
    call _p_buf_puts
    jmp  .L_tkar_close
.L_tkar_t:
    mov  rdi, r13
    lea  rsi, [rip + .LC_kacis_t]
    call _p_buf_puts
    jmp  .L_tkar_close
.L_tkar_r:
    mov  rdi, r13
    lea  rsi, [rip + .LC_kacis_r]
    call _p_buf_puts
.L_tkar_close:
    mov  rdi, r13
    mov  esi, 34
    call _p_buf_putc
    jmp  .L_tkar_ret
.L_tkar_raw:
    mov  rdi, r13
    mov  esi, r12d
    call _p_buf_put_utf8
.L_tkar_ret:
    pop  r13
    pop  r12
    pop  rbp
    ret

# rdi=veri_ptr, rsi=uzunluk, rdx=buf_ptr, rcx=in_c
_p_temsil_metin:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    test ecx, ecx
    jz   .L_tmet_raw
    mov  rdi, r14
    mov  esi, 34
    call _p_buf_putc
    xor  ebx, ebx
.L_tmet_loop:
    cmp  rbx, r13
    jae  .L_tmet_close
    movzx eax, byte ptr [r12 + rbx]
    cmp  al, 34
    je   .L_tmet_q
    cmp  al, 92
    je   .L_tmet_bs
    cmp  al, 10
    je   .L_tmet_n
    cmp  al, 9
    je   .L_tmet_t
    cmp  al, 13
    je   .L_tmet_r
    mov  rdi, r14
    mov  esi, eax
    call _p_buf_putc
    jmp  .L_tmet_next
.L_tmet_q:
    mov  rdi, r14
    lea  rsi, [rip + .LC_kacis_tirnak]
    call _p_buf_puts
    jmp  .L_tmet_next
.L_tmet_bs:
    mov  rdi, r14
    lea  rsi, [rip + .LC_kacis_ters_bolu]
    call _p_buf_puts
    jmp  .L_tmet_next
.L_tmet_n:
    mov  rdi, r14
    lea  rsi, [rip + .LC_kacis_n]
    call _p_buf_puts
    jmp  .L_tmet_next
.L_tmet_t:
    mov  rdi, r14
    lea  rsi, [rip + .LC_kacis_t]
    call _p_buf_puts
    jmp  .L_tmet_next
.L_tmet_r:
    mov  rdi, r14
    lea  rsi, [rip + .LC_kacis_r]
    call _p_buf_puts
.L_tmet_next:
    inc  rbx
    jmp  .L_tmet_loop
.L_tmet_close:
    mov  rdi, r14
    mov  esi, 34
    call _p_buf_putc
    jmp  .L_tmet_ret
.L_tmet_raw:
    mov  rdi, r14
    mov  rsi, r12
    mov  rdx, r13
    call _p_buf_put_mem
.L_tmet_ret:
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] Değeri 16 Baytlık Metne (rax=veri_ptr, rdx=uzunluk) Çevirme
_p_metin_tam8:
_p_metin_tam16:
_p_metin_tam32:
_p_metin_tam64:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_tam64
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_metin_dogal8:
_p_metin_dogal16:
_p_metin_dogal32:
_p_metin_dogal64:
_p_metin_boyut:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_dogal64
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_metin_gercek64:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_gercek64
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_metin_gercek32:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_gercek32
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_metin_mantik:
    test rdi, rdi
    jz   .L_mm_yanlis
    lea  rax, [rip + .LC_dogru_str]
    mov  edx, 6
    ret
.L_mm_yanlis:
    lea  rax, [rip + .LC_yanlis_str]
    mov  edx, 8
    ret

_p_metin_karakter:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  qword ptr [rbp - 8], rdi
    lea  rdi, [rbp - 32]
    call _p_buf_init
    mov  rdi, qword ptr [rbp - 8]
    lea  rsi, [rbp - 32]
    xor  edx, edx
    call _p_temsil_karakter
    mov  rax, qword ptr [rbp - 32]
    mov  rdx, qword ptr [rbp - 24]
    mov  rsp, rbp
    pop  rbp
    ret

_p_metin_metin:
    mov  rax, rdi
    mov  rdx, rsi
    ret

# [Petek x86-64] Standart Çıktıya Yazdırma İşlevleri
# _p_yazdir_metin(rdi=veri_ptr, rsi=uzunluk)
_p_yazdir_metin:
    push rbp
    mov  rbp, rsp
    mov  rdx, rsi
    mov  esi, 1
    mov  rcx, qword ptr [rip + stdout]
    call fwrite
    pop  rbp
    ret

_p_yazdir_tam8:
_p_yazdir_tam16:
_p_yazdir_tam32:
_p_yazdir_tam64:
    push rbp
    mov  rbp, rsp
    call _p_metin_tam64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

_p_yazdir_dogal8:
_p_yazdir_dogal16:
_p_yazdir_dogal32:
_p_yazdir_dogal64:
_p_yazdir_boyut:
    push rbp
    mov  rbp, rsp
    call _p_metin_dogal64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

_p_yazdir_gercek64:
    push rbp
    mov  rbp, rsp
    call _p_metin_gercek64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

_p_yazdir_gercek32:
    push rbp
    mov  rbp, rsp
    call _p_metin_gercek32
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

_p_yazdir_mantik:
    push rbp
    mov  rbp, rsp
    call _p_metin_mantik
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

_p_yazdir_karakter:
    push rbp
    mov  rbp, rsp
    call _p_metin_karakter
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

# belki T metin ve yazdırma yardımcıları (rdi=var_mi, rsi=deger)
_p_metin_belki_tam8:
_p_metin_belki_tam16:
_p_metin_belki_tam32:
_p_metin_belki_tam64:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_tam64
_p_metin_belki_dogal8:
_p_metin_belki_dogal16:
_p_metin_belki_dogal32:
_p_metin_belki_dogal64:
_p_metin_belki_boyut:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_dogal64
_p_metin_belki_gercek64:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_gercek64
_p_metin_belki_gercek32:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_gercek32
_p_metin_belki_mantik:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_mantik
_p_metin_belki_karakter:
    test rdi, rdi
    jz   .L_mb_bos
    mov  rdi, rsi
    jmp  _p_metin_karakter
_p_metin_belki_metin:
    # belki metin için rdi=veri_ptr (0 ise boş), rsi=uzunluk
    test rdi, rdi
    jz   .L_mb_bos
    mov  rax, rdi
    mov  rdx, rsi
    ret
.L_mb_bos:
    lea  rax, [rip + .LC_bos_str]
    mov  edx, 4
    ret

_p_yazdir_belki_tam8:
_p_yazdir_belki_tam16:
_p_yazdir_belki_tam32:
_p_yazdir_belki_tam64:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_tam64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_dogal8:
_p_yazdir_belki_dogal16:
_p_yazdir_belki_dogal32:
_p_yazdir_belki_dogal64:
_p_yazdir_belki_boyut:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_dogal64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_gercek64:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_gercek64
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_gercek32:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_gercek32
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_mantik:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_mantik
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_karakter:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_karakter
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret
_p_yazdir_belki_metin:
    push rbp
    mov  rbp, rsp
    call _p_metin_belki_metin
    mov  rdi, rax
    mov  rsi, rdx
    call _p_yazdir_metin
    pop  rbp
    ret

# [Petek x86-64] 16 Baytlık Metin İşlemleri (Birleştirme, Karşılaştırma, İçinde, UTF-8)
# _p_metin_birlestir(rdi=s1_ptr, rsi=s1_len, rdx=s2_ptr, rcx=s2_len) -> (rax=ptr, rdx=len)
_p_metin_birlestir:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 8
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    lea  rdi, [r13 + r15 + 1]
    call _p_arena_alloc
    mov  rbx, rax
    test r13, r13
    jz   .L_mbir_2
    mov  rdi, rbx
    mov  rsi, r12
    mov  rdx, r13
    call memcpy
.L_mbir_2:
    test r15, r15
    jz   .L_mbir_term
    lea  rdi, [rbx + r13]
    mov  rsi, r14
    mov  rdx, r15
    call memcpy
.L_mbir_term:
    lea  rdx, [r13 + r15]
    mov  byte ptr [rbx + rdx], 0
    mov  rax, rbx
    add  rsp, 8
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_metin_karsilastir(rdi=s1_ptr, rsi=s1_len, rdx=s2_ptr, rcx=s2_len) -> rax (<0, 0, >0)
_p_metin_karsilastir:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rsi
    mov  r13, rcx
    mov  rsi, rdx
    mov  rdx, r12
    cmp  r13, r12
    cmovb rdx, r13
    test rdx, rdx
    jz   .L_mkar_len
    call memcmp
    movsxd rax, eax
    test rax, rax
    jnz  .L_mkar_ret
.L_mkar_len:
    mov  rax, r12
    sub  rax, r13
.L_mkar_ret:
    pop  r13
    pop  r12
    pop  rbp
    ret

# _p_metin_icinde(rdi=needle_ptr, rsi=needle_len, rdx=hay_ptr, rcx=hay_len) -> rax (0 veya 1)
_p_metin_icinde:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 8
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    test r13, r13
    jz   .L_mici_true
    cmp  r13, r15
    ja   .L_mici_false
    sub  r15, r13
    xor  ebx, ebx
.L_mici_loop:
    cmp  rbx, r15
    ja   .L_mici_false
    lea  rdi, [r14 + rbx]
    mov  rsi, r12
    mov  rdx, r13
    call memcmp
    test eax, eax
    jz   .L_mici_true
    inc  rbx
    jmp  .L_mici_loop
.L_mici_true:
    mov  eax, 1
    jmp  .L_mici_ret
.L_mici_false:
    xor  eax, eax
.L_mici_ret:
    add  rsp, 8
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_karakter_sayisi(rdi=s_ptr, rsi=s_len) -> rax
_p_karakter_sayisi:
    xor  eax, eax
    xor  ecx, ecx
.L_ks_loop:
    cmp  rcx, rsi
    jae  .L_ks_done
    movzx edx, byte ptr [rdi + rcx]
    and  edx, 0xC0
    cmp  edx, 0x80
    je   .L_ks_next
    inc  rax
.L_ks_next:
    inc  rcx
    jmp  .L_ks_loop
.L_ks_done:
    ret

# _p_dilim_hesapla(rdi=uzunluk, rsi=has_bas, rdx=bas, rcx=has_bit, r8=bit, r9=satir, [rbp+16]=sutun, [rbp+24]=out_start, [rbp+32]=out_len)
_p_dilim_hesapla:
    push rbp
    mov  rbp, rsp
    xor  r10d, r10d
    test rsi, rsi
    jz   .L_dh_calc_stop
    mov  r10, rdx
.L_dh_calc_stop:
    mov  r11, rdi
    test rcx, rcx
    jz   .L_dh_norm_start
    mov  r11, r8
.L_dh_norm_start:
    cmp  r10, 0
    jge  .L_dh_clamp_start_hi
    add  r10, rdi
    cmp  r10, 0
    jge  .L_dh_clamp_start_hi
    xor  r10d, r10d
.L_dh_clamp_start_hi:
    cmp  r10, rdi
    cmovg r10, rdi
    cmp  r11, 0
    jge  .L_dh_clamp_stop_hi
    add  r11, rdi
    cmp  r11, 0
    jge  .L_dh_clamp_stop_hi
    xor  r11d, r11d
.L_dh_clamp_stop_hi:
    cmp  r11, rdi
    cmovg r11, rdi
    cmp  r11, r10
    cmovl r11, r10
    mov  rax, qword ptr [rbp + 24]
    mov  qword ptr [rax], r10
    sub  r11, r10
    mov  rax, qword ptr [rbp + 32]
    mov  qword ptr [rax], r11
    pop  rbp
    ret

# _p_metin_dilim(rdi=s_ptr, rsi=s_len, rdx=has_bas, rcx=bas, r8=has_bit, r9=bit, [rbp+16]=satir, [rbp+24]=sutun) -> (rax=ptr, rdx=len)
_p_metin_dilim:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 40
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  qword ptr [rbp - 48], r8
    mov  qword ptr [rbp - 56], r9

    call _p_karakter_sayisi
    mov  rdi, rax
    mov  rsi, r14
    mov  rdx, r15
    mov  rcx, qword ptr [rbp - 48]
    mov  r8, qword ptr [rbp - 56]
    mov  r9, qword ptr [rbp + 16]
    sub  rsp, 32
    mov  rax, qword ptr [rbp + 24]
    mov  qword ptr [rsp + 0], rax
    lea  rax, [rbp - 64]
    mov  qword ptr [rsp + 8], rax
    lea  rax, [rbp - 72]
    mov  qword ptr [rsp + 16], rax
    call _p_dilim_hesapla
    add  rsp, 32

    mov  r14, qword ptr [rbp - 64]
    mov  r15, qword ptr [rbp - 72]
    cmp  r15, 0
    jg   .L_md_nonempty
    lea  rax, [rip + .LC_empty_str]
    xor  edx, edx
    jmp  .L_md_ret
.L_md_nonempty:
    xor  ecx, ecx
    xor  edx, edx
.L_md_find_start:
    cmp  rcx, r13
    jae  .L_md_found_start
    movzx eax, byte ptr [r12 + rcx]
    and  eax, 0xC0
    cmp  eax, 0x80
    je   .L_md_fs_cont
    cmp  rdx, r14
    je   .L_md_found_start
    inc  rdx
.L_md_fs_cont:
    inc  rcx
    jmp  .L_md_find_start
.L_md_found_start:
    mov  rbx, rcx
    xor  edx, edx
.L_md_find_end:
    cmp  rcx, r13
    jae  .L_md_found_end
    movzx eax, byte ptr [r12 + rcx]
    and  eax, 0xC0
    cmp  eax, 0x80
    je   .L_md_fe_cont
    cmp  rdx, r15
    je   .L_md_found_end
    inc  rdx
.L_md_fe_cont:
    inc  rcx
    jmp  .L_md_find_end
.L_md_found_end:
    mov  r14, rcx
    sub  r14, rbx
    lea  rdi, [r14 + 1]
    call _p_arena_alloc
    mov  r15, rax
    mov  rdi, rax
    lea  rsi, [r12 + rbx]
    mov  rdx, r14
    call memcpy
    mov  byte ptr [r15 + r14], 0
    mov  rax, r15
    mov  rdx, r14
.L_md_ret:
    add  rsp, 40
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_metin_baytlar(rdi=s_ptr, rsi=s_len) -> (rax=veri_ptr (uint64_t*), rdx=len)
_p_metin_baytlar:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    mov  r12, rdi
    mov  r13, rsi
    test r13, r13
    jg   .L_mbayt_alloc
    xor  eax, eax
    xor  edx, edx
    pop  r13
    pop  r12
    pop  rbp
    ret
.L_mbayt_alloc:
    lea  rdi, [r13*8]
    call _p_arena_alloc
    xor  ecx, ecx
.L_mbayt_loop:
    cmp  rcx, r13
    jae  .L_mbayt_done
    movzx edx, byte ptr [r12 + rcx]
    mov  qword ptr [rax + rcx*8], rdx
    inc  rcx
    jmp  .L_mbayt_loop
.L_mbayt_done:
    mov  rdx, r13
    pop  r13
    pop  r12
    pop  rbp
    ret

# _p_metin_karakterler(rdi=s_ptr, rsi=s_len) -> rax=dizi_ptr (24B: veri, uzunluk, kapasite)
_p_metin_karakterler:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    mov  r12, rdi
    mov  r13, rsi
    call _p_karakter_sayisi
    mov  r14, rax
    mov  edi, 24
    call _p_arena_alloc
    mov  rbx, rax
    test r14, r14
    jg   .L_mkar_alloc
    mov  qword ptr [rbx + 0], 0
    mov  qword ptr [rbx + 8], 0
    mov  qword ptr [rbx + 16], 0
    mov  rax, rbx
    jmp  .L_mkar_done_ret
.L_mkar_alloc:
    lea  rdi, [r14*8]
    call _p_arena_alloc
    mov  qword ptr [rbx + 0], rax
    mov  qword ptr [rbx + 8], r14
    mov  qword ptr [rbx + 16], r14
    mov  rdi, rax
    xor  ecx, ecx
    xor  r8d, r8d
.L_mkar_decode:
    cmp  rcx, r13
    jae  .L_mkar_done
    cmp  r8, r14
    jae  .L_mkar_done
    movzx eax, byte ptr [r12 + rcx]
    cmp  eax, 0x7F
    jbe  .L_mkar_1
    mov  edx, eax
    and  edx, 0xE0
    cmp  edx, 0xC0
    je   .L_mkar_2
    mov  edx, eax
    and  edx, 0xF0
    cmp  edx, 0xE0
    je   .L_mkar_3
    and  eax, 0x07
    mov  r9d, 4
    jmp  .L_mkar_cont
.L_mkar_1:
    mov  r9d, 1
    jmp  .L_mkar_store
.L_mkar_2:
    and  eax, 0x1F
    mov  r9d, 2
    jmp  .L_mkar_cont
.L_mkar_3:
    and  eax, 0x0F
    mov  r9d, 3
.L_mkar_cont:
    mov  r10d, 1
.L_mkar_cloop:
    cmp  r10, r9
    jae  .L_mkar_store
    lea  r11, [rcx + r10]
    cmp  r11, r13
    jae  .L_mkar_store
    movzx edx, byte ptr [r12 + r11]
    and  edx, 0x3F
    shl  eax, 6
    or   eax, edx
    inc  r10
    jmp  .L_mkar_cloop
.L_mkar_store:
    mov  qword ptr [rdi + r8*8], rax
    inc  r8
    add  rcx, r9
    jmp  .L_mkar_decode
.L_mkar_done:
    mov  rax, rbx
.L_mkar_done_ret:
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_girdi(rdi=istem_ptr, rsi=istem_len) -> (rax=ptr, rdx=len)
_p_girdi:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    sub  rsp, 8
    test rsi, rsi
    jz   .L_girdi_read
    call _p_yazdir_metin
    xor  edi, edi
    call fflush
.L_girdi_read:
    mov  r12d, 256
    xor  r13d, r13d
    mov  rdi, r12
    call _p_arena_alloc
    mov  rbx, rax
.L_girdi_loop:
    call getchar
    cmp  eax, -1
    je   .L_girdi_end
    cmp  eax, 10
    je   .L_girdi_end
    mov  dword ptr [rbp - 28], eax
    lea  rax, [r13 + 2]
    cmp  rax, r12
    jb   .L_girdi_put
    shl  r12, 1
    mov  rdi, r12
    call _p_arena_alloc
    mov  rdi, rax
    mov  rsi, rbx
    mov  rdx, r13
    mov  rbx, rax
    call memcpy
.L_girdi_put:
    mov  eax, dword ptr [rbp - 28]
    mov  byte ptr [rbx + r13], al
    inc  r13
    jmp  .L_girdi_loop
.L_girdi_end:
    test r13, r13
    jz   .L_girdi_term
    cmp  byte ptr [rbx + r13 - 1], 13
    jne  .L_girdi_term
    dec  r13
.L_girdi_term:
    mov  byte ptr [rbx + r13], 0
    mov  rax, rbx
    mov  rdx, r13
    add  rsp, 8
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# [Petek x86-64] Metinden Sayıya ve Türler Arası Dönüşüm Yardımcıları
# _p_metin_ayristir_tam(rdi=s_ptr, rsi=s_len, rdx=kati_mi (0=boşluklu, 1=boşluksuz), rcx=out_lo, r8=out_hi, r9=out_ovf) -> eax (0 veya 1)
_p_metin_ayristir_tam:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    xor  r10d, r10d
    test edx, edx
    jnz  .L_mat_sign
.L_mat_ws1:
    cmp  r10, rsi
    jae  .L_mat_sign
    movzx eax, byte ptr [rdi + r10]
    cmp  al, 32
    je   .L_mat_ws1_next
    cmp  al, 9
    je   .L_mat_ws1_next
    jmp  .L_mat_sign
.L_mat_ws1_next:
    inc  r10
    jmp  .L_mat_ws1
.L_mat_sign:
    mov  r11d, 1
    cmp  r10, rsi
    jae  .L_mat_fail
    movzx eax, byte ptr [rdi + r10]
    cmp  al, 43
    je   .L_mat_plus
    cmp  al, 45
    jne  .L_mat_digits_check
    mov  r11d, -1
.L_mat_plus:
    inc  r10
.L_mat_digits_check:
    cmp  r10, rsi
    jae  .L_mat_fail
    movzx eax, byte ptr [rdi + r10]
    cmp  al, 48
    jb   .L_mat_fail
    cmp  al, 57
    ja   .L_mat_fail

    xor  ebx, ebx
    xor  r12d, r12d
    xor  r13d, r13d
.L_mat_dloop:
    cmp  r10, rsi
    jae  .L_mat_after_d
    movzx eax, byte ptr [rdi + r10]
    cmp  al, 48
    jb   .L_mat_after_d
    cmp  al, 57
    ja   .L_mat_after_d
    sub  eax, 48
    # 128-bit (r12:rbx) * 10 + rax
    push rdx
    push rcx
    push r8
    mov  rcx, rax
    mov  rax, r12
    mov  r8d, 10
    mul  r8
    test rdx, rdx
    jz   .L_mat_hi_ok
    mov  r13d, 1
.L_mat_hi_ok:
    mov  r12, rax
    mov  rax, rbx
    mul  r8
    add  r12, rdx
    jc   .L_mat_ovf1
    jmp  .L_mat_add_d
.L_mat_ovf1:
    mov  r13d, 1
.L_mat_add_d:
    add  rax, rcx
    adc  r12, 0
    jc   .L_mat_ovf2
    jmp  .L_mat_d_done
.L_mat_ovf2:
    mov  r13d, 1
.L_mat_d_done:
    mov  rbx, rax
    pop  r8
    pop  rcx
    pop  rdx
    inc  r10
    jmp  .L_mat_dloop

.L_mat_after_d:
    test edx, edx
    jnz  .L_mat_end_chk
.L_mat_ws2:
    cmp  r10, rsi
    jae  .L_mat_end_chk
    movzx eax, byte ptr [rdi + r10]
    cmp  al, 32
    je   .L_mat_ws2_next
    cmp  al, 9
    je   .L_mat_ws2_next
    jmp  .L_mat_fail
.L_mat_ws2_next:
    inc  r10
    jmp  .L_mat_ws2
.L_mat_end_chk:
    cmp  r10, rsi
    jne  .L_mat_fail

    mov  byte ptr [r9], r13b
    cmp  r11d, -1
    jne  .L_mat_store
    # 128-bit uval > 2^127 ise overflow işaretle
    bt   r12, 63
    jnc  .L_mat_negate
    mov  byte ptr [r9], 1
.L_mat_negate:
    not  rbx
    not  r12
    add  rbx, 1
    adc  r12, 0
    jmp  .L_mat_store_direct
.L_mat_store:
    bt   r12, 63
    jnc  .L_mat_store_direct
    mov  byte ptr [r9], 1
.L_mat_store_direct:
    mov  qword ptr [rcx], rbx
    mov  qword ptr [r8], r12
    mov  eax, 1
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_mat_fail:
    xor  eax, eax
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_donustur_int_metin(rdi=s_ptr, rsi=s_len, rdx=min_val, rcx=max_val, r8=tinfo_ptr, r9=satir, [rbp+16]=sutun) -> rax
_p_donustur_int_metin:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 360
    mov  r12, rdi
    mov  r13, rsi
    mov  qword ptr [rbp - 48], rdx
    mov  qword ptr [rbp - 56], rcx
    mov  r14, r8
    mov  r15, r9
    mov  rbx, qword ptr [rbp + 16]

    xor  edx, edx
    lea  rcx, [rbp - 64]
    lea  r8, [rbp - 72]
    lea  r9, [rbp - 80]
    call _p_metin_ayristir_tam
    test eax, eax
    jz   .L_dim_gecersiz

    cmp  byte ptr [rbp - 80], 0
    jne  .L_dim_tasma
    mov  rax, qword ptr [rbp - 64]
    mov  rdx, qword ptr [rbp - 72]
    mov  rcx, rax
    sar  rcx, 63
    cmp  rdx, rcx
    jne  .L_dim_tasma
    cmp  rax, qword ptr [rbp - 48]
    jl   .L_dim_tasma
    cmp  rax, qword ptr [rbp - 56]
    jg   .L_dim_tasma
    add  rsp, 360
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_dim_gecersiz:
    mov  rdi, r12
    mov  rsi, r13
    call _p_tuzak_metni
    mov  r12, rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_metin_donusum_fmt]
    mov  rcx, r12
    mov  r8, qword ptr [r14 + 0]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_metin_donusum]
    call _p_tuzak_blok
.L_dim_tasma:
    mov  rdi, qword ptr [rbp - 64]
    mov  rsi, qword ptr [rbp - 72]
    lea  rdx, [rbp - 144]
    call _p_i128_to_str
    sub  rsp, 16
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 144]
    mov  r8, qword ptr [r14 + 0]
    mov  r9, qword ptr [r14 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_donustur_uint_metin(rdi=s_ptr, rsi=s_len, rdx=max_val, rcx=tinfo_ptr, r8=satir, r9=sutun) -> rax
_p_donustur_uint_metin:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 360
    mov  r12, rdi
    mov  r13, rsi
    mov  qword ptr [rbp - 48], rdx
    mov  r14, rcx
    mov  r15, r8
    mov  rbx, r9

    xor  edx, edx
    lea  rcx, [rbp - 64]
    lea  r8, [rbp - 72]
    lea  r9, [rbp - 80]
    call _p_metin_ayristir_tam
    test eax, eax
    jz   .L_dum_gecersiz

    cmp  byte ptr [rbp - 80], 0
    jne  .L_dum_tasma
    mov  rax, qword ptr [rbp - 64]
    mov  rdx, qword ptr [rbp - 72]
    test rdx, rdx
    jnz  .L_dum_tasma
    cmp  rax, qword ptr [rbp - 48]
    ja   .L_dum_tasma
    add  rsp, 360
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_dum_gecersiz:
    mov  rdi, r12
    mov  rsi, r13
    call _p_tuzak_metni
    mov  r12, rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_metin_donusum_fmt]
    mov  rcx, r12
    mov  r8, qword ptr [r14 + 0]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_metin_donusum]
    call _p_tuzak_blok
.L_dum_tasma:
    mov  rdi, qword ptr [rbp - 64]
    mov  rsi, qword ptr [rbp - 72]
    lea  rdx, [rbp - 144]
    call _p_i128_to_str
    sub  rsp, 16
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 144]
    mov  r8, qword ptr [r14 + 0]
    mov  r9, qword ptr [r14 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_tam_coz(rdi=s_ptr, rsi=s_len) -> (rax=var_mi, rdx=deger)
_p_tam_coz:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32
    mov  edx, 1
    lea  rcx, [rbp - 8]
    lea  r8, [rbp - 16]
    lea  r9, [rbp - 24]
    call _p_metin_ayristir_tam
    test eax, eax
    jz   .L_tcoz_bos
    cmp  byte ptr [rbp - 24], 0
    jne  .L_tcoz_bos
    mov  rdx, qword ptr [rbp - 8]
    mov  rcx, qword ptr [rbp - 16]
    mov  rax, rdx
    sar  rax, 63
    cmp  rcx, rax
    jne  .L_tcoz_bos
    mov  eax, 1
    mov  rsp, rbp
    pop  rbp
    ret
.L_tcoz_bos:
    xor  eax, eax
    xor  edx, edx
    mov  rsp, rbp
    pop  rbp
    ret

# _p_metin_ayristir_gercek(rdi=s_ptr, rsi=s_len, rdx=kati_mi, rcx=out_double) -> eax (0 veya 1)
_p_metin_ayristir_gercek:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rcx
    xor  r8d, r8d
    test edx, edx
    jnz  .L_mag_sign
.L_mag_ws1:
    cmp  r8, r13
    jae  .L_mag_sign
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 32
    je   .L_mag_ws1_n
    cmp  al, 9
    je   .L_mag_ws1_n
    jmp  .L_mag_sign
.L_mag_ws1_n:
    inc  r8
    jmp  .L_mag_ws1
.L_mag_sign:
    cmp  r8, r13
    jae  .L_mag_fail
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 43
    je   .L_mag_s_n
    cmp  al, 45
    jne  .L_mag_int
.L_mag_s_n:
    inc  r8
.L_mag_int:
    xor  r9d, r9d
.L_mag_iloop:
    cmp  r8, r13
    jae  .L_mag_dot
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 48
    jb   .L_mag_dot
    cmp  al, 57
    ja   .L_mag_dot
    inc  r9
    inc  r8
    jmp  .L_mag_iloop
.L_mag_dot:
    xor  r10d, r10d
    cmp  r8, r13
    jae  .L_mag_chk_count
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 46
    je   .L_mag_floop_init
    cmp  al, 44
    jne  .L_mag_chk_count
.L_mag_floop_init:
    inc  r8
.L_mag_floop:
    cmp  r8, r13
    jae  .L_mag_chk_count
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 48
    jb   .L_mag_chk_count
    cmp  al, 57
    ja   .L_mag_chk_count
    inc  r10
    inc  r8
    jmp  .L_mag_floop
.L_mag_chk_count:
    mov  rax, r9
    or   rax, r10
    jz   .L_mag_fail
    test edx, edx
    jnz  .L_mag_end_chk
.L_mag_ws2:
    cmp  r8, r13
    jae  .L_mag_end_chk
    movzx eax, byte ptr [r12 + r8]
    cmp  al, 32
    je   .L_mag_ws2_n
    cmp  al, 9
    je   .L_mag_ws2_n
    jmp  .L_mag_fail
.L_mag_ws2_n:
    inc  r8
    jmp  .L_mag_ws2
.L_mag_end_chk:
    cmp  r8, r13
    jne  .L_mag_fail

    lea  rdi, [r13 + 1]
    call _p_arena_alloc
    mov  rbx, rax
    xor  ecx, ecx
.L_mag_copy:
    cmp  rcx, r13
    jae  .L_mag_strtod
    movzx eax, byte ptr [r12 + rcx]
    mov  edx, 46
    cmp  al, 44
    cmove eax, edx
    mov  byte ptr [rbx + rcx], al
    inc  rcx
    jmp  .L_mag_copy
.L_mag_strtod:
    mov  byte ptr [rbx + r13], 0
    mov  rdi, rbx
    xor  esi, esi
    call strtod
    movsd qword ptr [r14], xmm0
    mov  eax, 1
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_mag_fail:
    xor  eax, eax
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_donustur_gercek_metin(rdi=s_ptr, rsi=s_len, rdx=is_g32, rcx=satir, r8=sutun) -> xmm0, rax
_p_donustur_gercek_metin:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 280
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rbx, r8

    xor  edx, edx
    lea  rcx, [rbp - 48]
    call _p_metin_ayristir_gercek
    test eax, eax
    jz   .L_dgm_fail
    movsd xmm0, qword ptr [rbp - 48]
    test r14, r14
    jz   .L_dgm_g64
    cvtsd2ss xmm0, xmm0
    movd eax, xmm0
    jmp  .L_dgm_ret
.L_dgm_g64:
    movq rax, xmm0
.L_dgm_ret:
    add  rsp, 280
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_dgm_fail:
    mov  rdi, r12
    mov  rsi, r13
    call _p_tuzak_metni
    mov  r12, rax
    lea  r8, [rip + .LC_tn_gercek64]
    lea  rcx, [rip + .LC_tn_gercek32]
    test r14, r14
    cmovnz r8, rcx
    lea  rdi, [rbp - 304]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_metin_donusum_fmt]
    mov  rcx, r12
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 304]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_metin_donusum]
    call _p_tuzak_blok

# _p_gercek_coz(rdi=s_ptr, rsi=s_len) -> (rax=var_mi, rdx=bits)
_p_gercek_coz:
    push rbp
    mov  rbp, rsp
    sub  rsp, 16
    mov  edx, 1
    lea  rcx, [rbp - 8]
    call _p_metin_ayristir_gercek
    test eax, eax
    jz   .L_gcoz_bos
    mov  rdx, qword ptr [rbp - 8]
    mov  eax, 1
    mov  rsp, rbp
    pop  rbp
    ret
.L_gcoz_bos:
    xor  eax, eax
    xor  edx, edx
    mov  rsp, rbp
    pop  rbp
    ret

# _p_donustur_int_int(rdi=val, rsi=min_val, rdx=max_val, rcx=tinfo_ptr, r8=satir, r9=sutun) -> rax
_p_donustur_int_int:
    cmp  rdi, rsi
    jl   .L_dii_tasma
    cmp  rdi, rdx
    jg   .L_dii_tasma
    mov  rax, rdi
    ret
.L_dii_tasma:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    sub  rsp, 344
    mov  r12, rcx
    mov  r13, r8
    mov  r14, r9
    mov  rax, rdi
    cqo
    mov  rdi, rax
    mov  rsi, rdx
    lea  rdx, [rbp - 96]
    call _p_i128_to_str
    sub  rsp, 16
    mov  rax, qword ptr [r12 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 96]
    mov  r8, qword ptr [r12 + 0]
    mov  r9, qword ptr [r12 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r13
    mov  rcx, r14
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_donustur_uint_uint(rdi=val, rsi=max_val, rdx=tinfo_ptr, rcx=satir, r8=sutun) -> rax
_p_donustur_uint_uint:
    cmp  rdi, rsi
    ja   .L_duu_tasma
    mov  rax, rdi
    ret
.L_duu_tasma:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    sub  rsp, 344
    mov  r12, rdx
    mov  r13, rcx
    mov  r14, r8
    xor  esi, esi
    lea  rdx, [rbp - 96]
    call _p_u128_to_str
    sub  rsp, 16
    mov  rax, qword ptr [r12 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 360]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 96]
    mov  r8, qword ptr [r12 + 0]
    mov  r9, qword ptr [r12 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 360]
    mov  rdx, r13
    mov  rcx, r14
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_donustur_int_float(xmm0=d, rdi=min_val, rsi=max_val, rdx=tinfo_ptr, rcx=satir, r8=sutun) -> rax
_p_donustur_int_float:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 424
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rbx, r8

    ucomisd xmm0, xmm0
    jp   .L_dif_nan
    movq rax, xmm0
    mov  rcx, 0x7FFFFFFFFFFFFFFF
    and  rax, rcx
    mov  rcx, 0x7FF0000000000000
    cmp  rax, rcx
    je   .L_dif_nan

    call trunc
    movsd qword ptr [rbp - 48], xmm0
    ucomisd xmm0, qword ptr [rip + .LC_f64_min_i64]
    jb   .L_dif_tasma
    movsd xmm1, qword ptr [rip + .LC_f64_max_i64_excl]
    ucomisd xmm0, xmm1
    jae  .L_dif_tasma

    cvttsd2si rax, xmm0
    cmp  rax, r12
    jl   .L_dif_tasma
    cmp  rax, r13
    jg   .L_dif_tasma
    add  rsp, 424
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_dif_nan:
    lea  rdi, [rbp - 400]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_nan_donusum_fmt]
    mov  rcx, qword ptr [r14 + 0]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 400]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_nan_donusum]
    call _p_tuzak_blok
.L_dif_tasma:
    movsd xmm0, qword ptr [rbp - 48]
    movq rax, xmm0
    mov  rcx, 0x7FFFFFFFFFFFFFFF
    and  rax, rcx
    movq xmm1, rax
    lea  rdx, [rip + .LC_fmt_f0]
    lea  rcx, [rip + .LC_fmt_fg]
    ucomisd xmm1, qword ptr [rip + .LC_f64_1e30]
    cmovae rdx, rcx
    lea  rdi, [rbp - 176]
    mov  esi, 128
    mov  eax, 1
    call snprintf
    sub  rsp, 16
    mov  rax, qword ptr [r14 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 448]
    mov  esi, 272
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 176]
    mov  r8, qword ptr [r14 + 0]
    mov  r9, qword ptr [r14 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 448]
    mov  rdx, r15
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_donustur_uint_float(xmm0=d, rdi=max_val, rsi=tinfo_ptr, rdx=satir, rcx=sutun) -> rax
_p_donustur_uint_float:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    sub  rsp, 432
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  rbx, rcx

    ucomisd xmm0, xmm0
    jp   .L_duf_nan
    movq rax, xmm0
    mov  rcx, 0x7FFFFFFFFFFFFFFF
    and  rax, rcx
    mov  rcx, 0x7FF0000000000000
    cmp  rax, rcx
    je   .L_duf_nan

    call trunc
    movsd qword ptr [rbp - 48], xmm0
    xorpd xmm1, xmm1
    ucomisd xmm0, xmm1
    jb   .L_duf_tasma
    ucomisd xmm0, qword ptr [rip + .LC_f64_max_u64_excl]
    jae  .L_duf_tasma

    movsd xmm1, qword ptr [rip + .LC_f64_max_i64_excl]
    ucomisd xmm0, xmm1
    jae  .L_duf_large_u64
    cvttsd2si rax, xmm0
    jmp  .L_duf_chk_max
.L_duf_large_u64:
    subsd xmm0, xmm1
    cvttsd2si rax, xmm0
    mov  rcx, 0x8000000000000000
    or   rax, rcx
.L_duf_chk_max:
    cmp  rax, r12
    ja   .L_duf_tasma
    add  rsp, 432
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret
.L_duf_nan:
    lea  rdi, [rbp - 400]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_nan_donusum_fmt]
    mov  rcx, qword ptr [r13 + 0]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 400]
    mov  rdx, r14
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_nan_donusum]
    call _p_tuzak_blok
.L_duf_tasma:
    movsd xmm0, qword ptr [rbp - 48]
    movq rax, xmm0
    mov  rcx, 0x7FFFFFFFFFFFFFFF
    and  rax, rcx
    movq xmm1, rax
    lea  rdx, [rip + .LC_fmt_f0]
    lea  rcx, [rip + .LC_fmt_fg]
    ucomisd xmm1, qword ptr [rip + .LC_f64_1e30]
    cmovae rdx, rcx
    lea  rdi, [rbp - 176]
    mov  esi, 128
    mov  eax, 1
    call snprintf
    sub  rsp, 16
    mov  rax, qword ptr [r13 + 16]
    mov  qword ptr [rsp + 0], rax
    lea  rdi, [rbp - 448]
    mov  esi, 272
    lea  rdx, [rip + .LC_msg_donusum_tasma_fmt]
    lea  rcx, [rbp - 176]
    mov  r8, qword ptr [r13 + 0]
    mov  r9, qword ptr [r13 + 8]
    xor  eax, eax
    call snprintf
    add  rsp, 16
    lea  rdi, [rip + .LC_tur_tasma_hatasi]
    lea  rsi, [rbp - 448]
    mov  rdx, r14
    mov  rcx, rbx
    lea  r8, [rip + .LC_ipucu_donusum_tasma]
    call _p_tuzak_blok

# _p_donustur_karakter_int(rdi=cp, rsi=satir, rdx=sutun) -> rax
_p_donustur_karakter_int:
    cmp  rdi, 0x10FFFF
    ja   .L_dki_err
    cmp  rdi, 0xD800
    jb   .L_dki_ok
    cmp  rdi, 0xDFFF
    jbe  .L_dki_err
.L_dki_ok:
    mov  rax, rdi
    ret
.L_dki_err:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    sub  rsp, 160
    mov  r12, rsi
    mov  r13, rdx
    mov  rcx, rdi
    lea  rdi, [rbp - 160]
    mov  esi, 128
    lea  rdx, [rip + .LC_msg_gecersiz_karakter_fmt]
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rbp - 160]
    mov  rdx, r12
    mov  rcx, r13
    lea  r8, [rip + .LC_ipucu_gecersiz_karakter]
    call _p_tuzak_blok

# _p_donustur_karakter_metin(rdi=s_ptr, rsi=s_len, rdx=satir, rcx=sutun) -> rax
_p_donustur_karakter_metin:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    sub  rsp, 264
    mov  r12, rdi
    mov  r13, rdx
    mov  r14, rcx
    test rsi, rsi
    jz   .L_dkm_err
    movzx eax, byte ptr [r12]
    cmp  eax, 0x7F
    jbe  .L_dkm_1
    mov  edx, eax
    and  edx, 0xE0
    cmp  edx, 0xC0
    je   .L_dkm_2
    mov  edx, eax
    and  edx, 0xF0
    cmp  edx, 0xE0
    je   .L_dkm_3
    mov  edx, eax
    and  edx, 0xF8
    cmp  edx, 0xF0
    je   .L_dkm_4
    jmp  .L_dkm_err
.L_dkm_1:
    mov  ecx, 1
    jmp  .L_dkm_chk
.L_dkm_2:
    and  eax, 0x1F
    mov  ecx, 2
    jmp  .L_dkm_cont
.L_dkm_3:
    and  eax, 0x0F
    mov  ecx, 3
    jmp  .L_dkm_cont
.L_dkm_4:
    and  eax, 0x07
    mov  ecx, 4
.L_dkm_cont:
    cmp  rsi, rcx
    jne  .L_dkm_err
    mov  edx, 1
.L_dkm_loop:
    cmp  rdx, rcx
    jae  .L_dkm_chk
    movzx r8d, byte ptr [r12 + rdx]
    mov  r9d, r8d
    and  r9d, 0xC0
    cmp  r9d, 0x80
    jne  .L_dkm_err
    and  r8d, 0x3F
    shl  eax, 6
    or   eax, r8d
    inc  rdx
    jmp  .L_dkm_loop
.L_dkm_chk:
    cmp  rsi, rcx
    jne  .L_dkm_err
    add  rsp, 264
    pop  r14
    pop  r13
    pop  r12
    pop  rbp
    ret
.L_dkm_err:
    mov  rdi, r12
    call _p_tuzak_metni
    mov  r12, rax
    lea  rdi, [rbp - 280]
    mov  esi, 256
    lea  rdx, [rip + .LC_msg_tek_karakter_degil_fmt]
    mov  rcx, r12
    xor  eax, eax
    call snprintf
    lea  rdi, [rip + .LC_tur_calisma_hatasi]
    lea  rsi, [rbp - 280]
    mov  rdx, r13
    mov  rcx, r14
    xor  r8d, r8d
    call _p_tuzak_blok

# =============================================================================
# [Petek x86-64] Donanım Sıralı Açık Adreslemeli Karma Tablo (sözlük[A, D])
# =============================================================================
# Başlık (48B): [+0] entries, [+8] entry_len, [+16] entry_cap,
#               [+24] buckets, [+32] bucket_cap, [+40] count
# Girdi:        [+0] durum(1/0), [+8] karma(u64), [+16] k0, ([+24] k1), [+val_off] deger
# Tanımlayıcı:  [+0] key_is_str, [+8] val_off, [+16] val_size, [+24] entry_size

# _p_fnv1a_bytes(rdi=ptr, rsi=len) -> rax=u64
_p_fnv1a_bytes:
    mov  rax, 0xcbf29ce484222325
    mov  r8, 0x100000001b3
    xor  ecx, ecx
.L_fnvb_loop:
    cmp  rcx, rsi
    jae  .L_fnvb_done
    movzx edx, byte ptr [rdi + rcx]
    xor  rax, rdx
    imul rax, r8
    inc  rcx
    jmp  .L_fnvb_loop
.L_fnvb_done:
    ret

# _p_fnv1a_u64(rdi=val) -> rax=u64
_p_fnv1a_u64:
    mov  rax, 0xcbf29ce484222325
    mov  r8, 0x100000001b3
    mov  ecx, 8
.L_fnvu_loop:
    movzx edx, dil
    xor  rax, rdx
    imul rax, r8
    shr  rdi, 8
    dec  ecx
    jnz  .L_fnvu_loop
    ret

# _p_sozluk_hash_key(rdi=desc, rsi=k0, rdx=k1) -> rax=u64
_p_sozluk_hash_key:
    cmp  qword ptr [rdi + 0], 0
    je   .L_shk_scalar
    mov  rdi, rsi
    mov  rsi, rdx
    jmp  _p_fnv1a_bytes
.L_shk_scalar:
    mov  rdi, rsi
    jmp  _p_fnv1a_u64

# _p_tuzak_anahtar_yok(rdi=key_ptr, rsi=key_len, rdx=satir, rcx=sutun)
_p_tuzak_anahtar_yok:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 32
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    lea  rdi, [rbp - 64]
    call _p_buf_init
    lea  rdi, [rbp - 64]
    mov  esi, 39
    call _p_buf_putc
    mov  rdi, r12
    mov  rsi, r13
    call _p_tuzak_metni
    mov  r12, rax
    lea  rdi, [rbp - 64]
    mov  rsi, r12
    call _p_buf_puts
    lea  rdi, [rbp - 64]
    lea  rsi, [rip + .LC_msg_anahtar_yok_son]
    call _p_buf_puts
    lea  rdi, [rip + .LC_tur_anahtar_hatasi]
    mov  rsi, qword ptr [rbp - 64]
    mov  rdx, r14
    mov  rcx, r15
    lea  r8, [rip + .LC_ipucu_anahtar_yok]
    call _p_tuzak_blok

# _p_sozluk_rehash(rdi=soz, rsi=desc, rdx=yeni_kova_kap)
_p_sozluk_rehash:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 56
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    cmp  r14, 8
    jge  .L_srh_bcap_ok
    mov  r14, 8
.L_srh_bcap_ok:
    mov  rdi, r14
    shl  rdi, 3
    call _p_arena_alloc
    mov  r15, rax
    xor  ecx, ecx
.L_srh_fill:
    cmp  rcx, r14
    jge  .L_srh_fill_done
    mov  qword ptr [r15 + rcx*8], -1
    inc  rcx
    jmp  .L_srh_fill
.L_srh_fill_done:
    mov  rax, qword ptr [r12 + 40]
    lea  rcx, [rax + rax]
    cmp  rcx, 8
    jge  .L_srh_ecap1
    mov  ecx, 8
.L_srh_ecap1:
    lea  rdx, [rax + 1]
    cmp  rcx, rdx
    jge  .L_srh_ecap2
    mov  rcx, rdx
.L_srh_ecap2:
    mov  qword ptr [rbp - 48], rcx
    imul rdi, rcx, 1
    imul rdi, qword ptr [r13 + 24]
    call _p_arena_alloc
    mov  qword ptr [rbp - 56], rax
    mov  qword ptr [rbp - 64], 0
    xor  ebx, ebx
.L_srh_loop:
    cmp  rbx, qword ptr [r12 + 8]
    jge  .L_srh_done
    mov  rsi, rbx
    imul rsi, qword ptr [r13 + 24]
    add  rsi, qword ptr [r12 + 0]
    cmp  qword ptr [rsi + 0], 1
    jne  .L_srh_next
    mov  rax, qword ptr [rbp - 64]
    mov  rdi, rax
    imul rdi, qword ptr [r13 + 24]
    add  rdi, qword ptr [rbp - 56]
    mov  rdx, qword ptr [r13 + 24]
    call memcpy
    mov  rcx, qword ptr [rax + 8]
    lea  r8, [r14 - 1]
    and  rcx, r8
.L_srh_probe:
    cmp  qword ptr [r15 + rcx*8], 0
    jl   .L_srh_place
    inc  rcx
    and  rcx, r8
    jmp  .L_srh_probe
.L_srh_place:
    mov  rax, qword ptr [rbp - 64]
    mov  qword ptr [r15 + rcx*8], rax
    inc  rax
    mov  qword ptr [rbp - 64], rax
.L_srh_next:
    inc  rbx
    jmp  .L_srh_loop
.L_srh_done:
    mov  rax, qword ptr [rbp - 56]
    mov  qword ptr [r12 + 0], rax
    mov  rax, qword ptr [rbp - 64]
    mov  qword ptr [r12 + 8], rax
    mov  rcx, qword ptr [rbp - 48]
    mov  qword ptr [r12 + 16], rcx
    mov  qword ptr [r12 + 24], r15
    mov  qword ptr [r12 + 32], r14
    mov  qword ptr [r12 + 40], rax
    add  rsp, 56
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_sozluk_bul(rdi=soz, rsi=desc, rdx=k0, rcx=k1, r8=hash, r9=out_bucket_or_0) -> rax=eidx_or_-1
_p_sozluk_bul:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 56
    mov  r12, rdi
    mov  r13, rsi
    mov  qword ptr [rbp - 48], rdx
    mov  qword ptr [rbp - 56], rcx
    mov  r14, r8
    mov  qword ptr [rbp - 64], r9
    mov  rax, qword ptr [r12 + 32]
    test rax, rax
    jle  .L_sb_notfound
    cmp  qword ptr [r12 + 40], 0
    jle  .L_sb_notfound
    lea  rcx, [rax - 1]
    mov  qword ptr [rbp - 72], rcx
    mov  r15, r14
    and  r15, rcx
    xor  ebx, ebx
.L_sb_loop:
    cmp  rbx, qword ptr [r12 + 32]
    jge  .L_sb_notfound
    mov  rax, qword ptr [r12 + 24]
    mov  rax, qword ptr [rax + r15*8]
    cmp  rax, -1
    je   .L_sb_notfound
    test rax, rax
    jl   .L_sb_next
    mov  qword ptr [rbp - 80], rax
    mov  rsi, rax
    imul rsi, qword ptr [r13 + 24]
    add  rsi, qword ptr [r12 + 0]
    cmp  qword ptr [rsi + 0], 1
    jne  .L_sb_next
    cmp  qword ptr [rsi + 8], r14
    jne  .L_sb_next
    cmp  qword ptr [r13 + 0], 0
    jne  .L_sb_str
    mov  rcx, qword ptr [rbp - 48]
    cmp  qword ptr [rsi + 16], rcx
    je   .L_sb_found
    jmp  .L_sb_next
.L_sb_str:
    mov  rdx, qword ptr [rbp - 56]
    cmp  qword ptr [rsi + 24], rdx
    jne  .L_sb_next
    test rdx, rdx
    jz   .L_sb_found
    mov  rdi, qword ptr [rsi + 16]
    mov  rsi, qword ptr [rbp - 48]
    call memcmp
    test eax, eax
    jz   .L_sb_found
.L_sb_next:
    inc  r15
    and  r15, qword ptr [rbp - 72]
    inc  rbx
    jmp  .L_sb_loop
.L_sb_found:
    mov  rcx, qword ptr [rbp - 64]
    test rcx, rcx
    jz   .L_sb_ret_idx
    mov  qword ptr [rcx], r15
.L_sb_ret_idx:
    mov  rax, qword ptr [rbp - 80]
    jmp  .L_sb_epilog
.L_sb_notfound:
    mov  rax, -1
.L_sb_epilog:
    add  rsp, 56
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_sozluk_bul_val_ptr(rdi=soz, rsi=desc, rdx=k0, rcx=k1) -> rax=val_ptr_or_0
_p_sozluk_bul_val_ptr:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    push r15
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rdi, r13
    mov  rsi, r14
    mov  rdx, r15
    call _p_sozluk_hash_key
    mov  rdi, r12
    mov  rsi, r13
    mov  rdx, r14
    mov  rcx, r15
    mov  r8, rax
    xor  r9d, r9d
    call _p_sozluk_bul
    test rax, rax
    jl   .L_sbvp_none
    imul rax, qword ptr [r13 + 24]
    add  rax, qword ptr [r12 + 0]
    add  rax, qword ptr [r13 + 8]
    jmp  .L_sbvp_done
.L_sbvp_none:
    xor  eax, eax
.L_sbvp_done:
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbp
    ret

# _p_sozluk_icinde(rdi=soz, rsi=desc, rdx=k0, rcx=k1) -> rax=0/1
_p_sozluk_icinde:
    push rbp
    mov  rbp, rsp
    call _p_sozluk_bul_val_ptr
    test rax, rax
    setne al
    movzx eax, al
    pop  rbp
    ret

# _p_sozluk_koy_slot(rdi=soz, rsi=desc, rdx=k0, rcx=k1) -> rax=val_slot_ptr
_p_sozluk_koy_slot:
    push rbp
    mov  rbp, rsp
    push rbx
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 40
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rdi, r13
    mov  rsi, r14
    mov  rdx, r15
    call _p_sozluk_hash_key
    mov  rbx, rax
    mov  rdi, r12
    mov  rsi, r13
    mov  rdx, r14
    mov  rcx, r15
    mov  r8, rbx
    xor  r9d, r9d
    call _p_sozluk_bul
    test rax, rax
    jl   .L_sks_new
    imul rax, qword ptr [r13 + 24]
    add  rax, qword ptr [r12 + 0]
    add  rax, qword ptr [r13 + 8]
    jmp  .L_sks_done
.L_sks_new:
    mov  rcx, qword ptr [r12 + 32]
    test rcx, rcx
    jnz  .L_sks_chk_load
    mov  edx, 8
    jmp  .L_sks_rehash
.L_sks_chk_load:
    mov  rax, qword ptr [r12 + 8]
    inc  rax
    imul rax, rax, 100
    imul rdx, rcx, 65
    cmp  rax, rdx
    jle  .L_sks_chk_ecap
    mov  rax, qword ptr [r12 + 40]
    inc  rax
    imul rax, rax, 100
    imul rdx, rcx, 50
    cmp  rax, rdx
    jle  .L_sks_keep_cap
    lea  rdx, [rcx + rcx]
    jmp  .L_sks_rehash
.L_sks_keep_cap:
    mov  rdx, rcx
.L_sks_rehash:
    mov  rdi, r12
    mov  rsi, r13
    call _p_sozluk_rehash
.L_sks_chk_ecap:
    mov  rax, qword ptr [r12 + 8]
    cmp  rax, qword ptr [r12 + 16]
    jl   .L_sks_place
    mov  rcx, qword ptr [r12 + 16]
    shl  rcx, 1
    mov  edx, 8
    test rcx, rcx
    cmovz rcx, rdx
    mov  qword ptr [rbp - 48], rcx
    mov  rdi, rcx
    imul rdi, qword ptr [r13 + 24]
    call _p_arena_alloc
    mov  qword ptr [rbp - 56], rax
    mov  rcx, qword ptr [r12 + 8]
    test rcx, rcx
    jle  .L_sks_set_e
    cmp  qword ptr [r12 + 0], 0
    je   .L_sks_set_e
    mov  rdi, rax
    mov  rsi, qword ptr [r12 + 0]
    mov  rdx, rcx
    imul rdx, qword ptr [r13 + 24]
    call memcpy
.L_sks_set_e:
    mov  rax, qword ptr [rbp - 56]
    mov  qword ptr [r12 + 0], rax
    mov  rcx, qword ptr [rbp - 48]
    mov  qword ptr [r12 + 16], rcx
.L_sks_place:
    mov  r8, qword ptr [r12 + 32]
    dec  r8
    mov  rcx, rbx
    and  rcx, r8
    mov  r9, qword ptr [r12 + 24]
.L_sks_probe:
    cmp  qword ptr [r9 + rcx*8], 0
    jl   .L_sks_write
    inc  rcx
    and  rcx, r8
    jmp  .L_sks_probe
.L_sks_write:
    mov  rdx, qword ptr [r12 + 8]
    lea  rax, [rdx + 1]
    mov  qword ptr [r12 + 8], rax
    mov  qword ptr [r9 + rcx*8], rdx
    inc  qword ptr [r12 + 40]
    mov  rax, rdx
    imul rax, qword ptr [r13 + 24]
    add  rax, qword ptr [r12 + 0]
    mov  qword ptr [rax + 0], 1
    mov  qword ptr [rax + 8], rbx
    mov  qword ptr [rax + 16], r14
    cmp  qword ptr [r13 + 0], 0
    je   .L_sks_ret_val
    mov  qword ptr [rax + 24], r15
.L_sks_ret_val:
    add  rax, qword ptr [r13 + 8]
.L_sks_done:
    add  rsp, 40
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbx
    pop  rbp
    ret

# _p_sozluk_sil(rdi=soz, rsi=desc, rdx=k0, rcx=k1) -> rax=0/1
_p_sozluk_sil:
    push rbp
    mov  rbp, rsp
    push r12
    push r13
    push r14
    push r15
    sub  rsp, 16
    mov  r12, rdi
    mov  r13, rsi
    mov  r14, rdx
    mov  r15, rcx
    mov  rdi, r13
    mov  rsi, r14
    mov  rdx, r15
    call _p_sozluk_hash_key
    mov  rdi, r12
    mov  rsi, r13
    mov  rdx, r14
    mov  rcx, r15
    mov  r8, rax
    lea  r9, [rbp - 40]
    call _p_sozluk_bul
    test rax, rax
    jl   .L_ssil_false
    imul rax, qword ptr [r13 + 24]
    add  rax, qword ptr [r12 + 0]
    mov  qword ptr [rax + 0], 0
    mov  rcx, qword ptr [rbp - 40]
    mov  rdx, qword ptr [r12 + 24]
    mov  qword ptr [rdx + rcx*8], -2
    dec  qword ptr [r12 + 40]
    mov  eax, 1
    jmp  .L_ssil_done
.L_ssil_false:
    xor  eax, eax
.L_ssil_done:
    add  rsp, 16
    pop  r15
    pop  r14
    pop  r13
    pop  r12
    pop  rbp
    ret

# _p_sozluk_temizlen(rdi=soz)
_p_sozluk_temizlen:
    mov  qword ptr [rdi + 8], 0
    mov  qword ptr [rdi + 40], 0
    mov  rsi, qword ptr [rdi + 24]
    test rsi, rsi
    jz   .L_stem_done
    mov  rcx, qword ptr [rdi + 32]
    test rcx, rcx
    jle  .L_stem_done
    xor  edx, edx
.L_stem_loop:
    cmp  rdx, rcx
    jge  .L_stem_done
    mov  qword ptr [rsi + rdx*8], -1
    inc  rdx
    jmp  .L_stem_loop
.L_stem_done:
    ret
"""


# -----------------------------------------------------------------------------
# Doğrudan x86-64 Assembly Kod Üreteci (AsmUretici)
# -----------------------------------------------------------------------------
ARG_REGS = ["rdi", "rsi", "rdx", "rcx", "r8", "r9"]


class AsmUretici:
    """
    Petek AST'sini (denetle.py çalıştıktan sonra) doğrudan GNU Assembler
    (.intel_syntax noprefix) x86-64 Assembly (.s) koduna çeviren üreteç.
    """

    _HAZIR_BELKI_ETIKETLERI = {
        "tam8", "tam16", "tam32", "tam64",
        "dogal8", "dogal16", "dogal32", "dogal64", "boyut",
        "gercek32", "gercek64", "mantik", "karakter", "metin",
    }

    def __init__(self, dosya_adi="<kod>", kaynak_kod="", sozlesmesiz=False):
        self.dosya_adi = dosya_adi
        self.kaynak_kod = kaynak_kod
        self.sozlesmesiz = sozlesmesiz
        self.kuresel_degiskenler = []          # [(ad, k_tur, dugum, mk, acik_mi)]
        self.kuresel_turler = {}               # ana dosya küreselleri
        self._mod_kuresel_turler = {}          # mk -> {ad: k_tur}
        self.islevler = []                     # [(islev_dugumu, mod)]
        self.islev_imzalari = {}               # (mk, ad) -> (donus_tur, params, varsayilanlar, etiket)
        self.kaliplar = {}                     # kanonik_kalip_ad -> KalipTanimDugumu
        self.kalip_modulleri = {}              # kanonik_kalip_ad -> YuklenenModul | None
        self.kalip_degistiren_metotlar = {}
        self.tipler = []
        self.belki_turler = []
        self.sozluk_desc_satirlar = []
        self._yuklenen_moduller = []
        self._ana_modul_baglantilari = {}
        self._aktif_modul = None
        self.etiket_sayaci = 0
        self.rodata_metinler = {}
        self.rodata_liste = []
        self._yerel_ofset = 0
        self._yerel_harita = {}
        self._yerel_turler = {}
        self.isaretsel_degiskenler = set()
        self.dongu_yigiti = []
        self._raii_kapsamlar = []
        self._aktif_islev_donus_turu = "yok"
        self._aktif_hata_epilog = None
        self._aktif_kalip = None
        self._satirlar = []

    def _aktif_modul_kimlik(self):
        return self._aktif_modul.kimlik if self._aktif_modul is not None else None

    def _aktif_baglantilar(self):
        if self._aktif_modul is not None:
            return self._aktif_modul.bagimliliklar
        return self._ana_modul_baglantilari

    def _sembol_asm_adi(self, ad: str, mod_kimlik=None) -> str:
        if mod_kimlik:
            return f"pm_{asm_ad_parcasi(mod_kimlik)}_{asm_ad_parcasi(ad)}"
        return asm_ad_donustur(ad)

    def _degisken_asm_adi(self, ad: str) -> str:
        mk = self._aktif_modul_kimlik()
        if mk and ad in self._mod_kuresel_turler.get(mk, {}):
            return self._sembol_asm_adi(ad, mk)
        return asm_ad_donustur(ad)

    def _modul_uye_bilgisi(self, nitelik_dugumu):
        mu = getattr(nitelik_dugumu, "modul_uye", None)
        if mu is not None:
            return mu[0], mu[1]
        if isinstance(nitelik_dugumu.hedef, DegiskenDugumu):
            bag = self._aktif_baglantilar()
            if nitelik_dugumu.hedef.ad in bag:
                return bag[nitelik_dugumu.hedef.ad], nitelik_dugumu.nitelik
        return None

    def _islev_donus_turu(self, fn) -> str:
        coz = getattr(fn, "cozulmus_donus_turu", None)
        if coz:
            return kanonik_tur(coz)
        if getattr(fn, "donus_turu", None) is not None:
            return kanonik_tur(fn.donus_turu.metin())
        return "yok"

    def _islev_param_turu(self, fn, p_ad: str) -> str:
        coz = getattr(fn, "cozulmus_param_turleri", None) or {}
        if p_ad in coz and coz[p_ad]:
            return kanonik_tur(coz[p_ad])
        p_turleri = getattr(fn, "parametre_turleri", {}) or {}
        p_obj = p_turleri.get(p_ad)
        if p_obj is not None:
            return kanonik_tur(p_obj.metin())
        return "tam64"

    def _degisken_tanim_turu(self, d) -> str:
        st = getattr(d, "statik_tur", None)
        if st and st not in ("herhangi", "hata"):
            return kanonik_tur(st)
        if getattr(d, "tur", None) is not None:
            return kanonik_tur(d.tur.metin())
        if getattr(getattr(d, "deger", None), "statik_tur", None):
            return kanonik_tur(d.deger.statik_tur)
        return "tam64"

    def _sozluk_duzeni(self, sozluk_tur: str) -> tuple[str, str, int, int, int, int, str]:
        """(k_tur, v_tur, key_is_str, val_off, val_size, entry_size, desc_etiket)"""
        k_tur, v_tur = sozluk_turlerini_ayir(kanonik_tur(sozluk_tur))
        key_is_str = 1 if k_tur == "metin" else 0
        val_off = 32 if key_is_str else 24
        val_size = max(8, (self.tur_boyutu(v_tur) + 7) & ~7)
        entry_size = ((val_off + val_size + 7) & ~7)
        soz_ek = f"{tur_etiketi(k_tur)}__{tur_etiketi(v_tur)}"
        return k_tur, v_tur, key_is_str, val_off, val_size, entry_size, f"_p_soz_desc_{soz_ek}"

    def _derin_kopya_gerekli_mi(self, tur_str: str) -> bool:
        k = kanonik_tur(tur_str)
        if k == "Bölge":
            return False
        if bilesik_bellek_turu_mu(k, self.kaliplar) or sonuc_turlerini_ayir(k) is not None:
            return True
        if k.startswith("belki "):
            return self._derin_kopya_gerekli_mi(k[6:].strip())
        return False

    def _yeni_etiket(self, on_ek="L") -> str:
        self.etiket_sayaci += 1
        return f".L_{on_ek}_{self.etiket_sayaci}"

    def _emit(self, satir: str):
        self._satirlar.append(satir)

    def _alan_ayir(self, boyut: int) -> int:
        boyut = max(8, (boyut + 7) & ~7)
        self._yerel_ofset += boyut
        return self._yerel_ofset

    def _asm_dizgi_kacis(self, s: str, sifir: str = "\\000") -> str:
        out = []
        for b in s.encode("utf-8"):
            if b == 34:
                out.append('\\"')
            elif b == 92:
                out.append("\\\\")
            elif b == 10:
                out.append("\\n")
            elif b == 9:
                out.append("\\t")
            elif b == 13:
                out.append("\\r")
            elif 32 <= b <= 126:
                out.append(chr(b))
            elif b == 0:
                out.append(sifir)
            else:
                out.append(f"\\{b:03o}")
        return "".join(out)

    def _metin_sabiti_etiketi(self, s: str) -> tuple[str, int]:
        if s not in self.rodata_metinler:
            lbl = f".LC_str_{len(self.rodata_liste)}"
            b_len = len(s.encode("utf-8"))
            self.rodata_metinler[s] = (lbl, b_len)
            self.rodata_liste.append((lbl, s, b_len))
        return self.rodata_metinler[s]

    def _alan_turu(self, alan) -> str:
        st = getattr(alan, "statik_tur", None)
        if st and st not in ("herhangi", "hata"):
            return kanonik_tur(st)
        if alan.tur:
            return kanonik_tur(alan.tur.metin())
        if getattr(getattr(alan, "deger", None), "statik_tur", None):
            return kanonik_tur(alan.deger.statik_tur)
        return "tam64"

    def kalip_duzeni(self, kalip_adi: str):
        kal = self.kaliplar[kalip_adi]
        alanlar = [(a.ad, self._alan_turu(a)) for a in kal.alanlar]
        return kalip_duzeni_hesapla(
            alanlar,
            sikisik=bool(getattr(kal, "sikisik", False)),
            kaliplar=self.kaliplar,
        )

    def _sikisik_kalip_erisim_mi(self, dugum) -> bool:
        cur = dugum
        while isinstance(cur, NitelikErisimDugumu):
            h_tur = kanonik_tur(getattr(cur.hedef, "statik_tur", ""))
            if h_tur in self.kaliplar and getattr(self.kaliplar[h_tur], "sikisik", False):
                return True
            cur = cur.hedef
        return False

    def _kalip_yikici_adi(self, tur_str):
        k = kanonik_tur(tur_str)
        if k in self.kaliplar:
            kal = self.kaliplar[k]
            for m in kal.metotlar:
                if ascii_katla(turkce_kucuk(m.ad)) == "birakilinca":
                    return k, m.ad
        return None

    def _raii_kaydet(self, petek_ad: str, konum: tuple, tur_str: str, suresince: bool = False):
        if not self._raii_kapsamlar:
            return
        k = kanonik_tur(tur_str)
        if k == "Bölge":
            self._raii_kapsamlar[-1]["ogeler"].append({
                "petek_ad": petek_ad, "konum": konum, "tur": "bolge",
                "kalip_ad": None, "yikici_ad": None, "suresince": suresince,
            })
            return
        yik = self._kalip_yikici_adi(k)
        if yik is not None:
            self._raii_kapsamlar[-1]["ogeler"].append({
                "petek_ad": petek_ad, "konum": konum, "tur": "kalip",
                "kalip_ad": yik[0], "yikici_ad": yik[1], "suresince": suresince,
            })

    def _raii_oge_temizle(self, oge):
        tur_k, konum_val = oge["konum"]
        if tur_k == "yerel":
            self._emit(f"    lea  rdi, [rbp - {konum_val}]")
        else:
            self._emit(f"    lea  rdi, [rip + {konum_val}]")
        if oge["tur"] == "bolge":
            self._emit("    call _p_bolge_kapat")
        else:
            c_kad = asm_ad_parcasi(oge["kalip_ad"])
            c_mad = asm_ad_parcasi(oge["yikici_ad"])
            self._emit(f"    call _p_kalip_{c_kad}_{c_mad}")

    def _raii_temizlik_uret(self, ogeler, haric_petek_ad=None):
        for oge in reversed(ogeler):
            if haric_petek_ad is not None and not oge["suresince"] and oge["petek_ad"] == haric_petek_ad:
                continue
            self._raii_oge_temizle(oge)

    def _raii_temizlik_tumu_uret(self, dur_turu: str = "islev", haric_petek_ad=None):
        for cerceve in reversed(self._raii_kapsamlar):
            self._raii_temizlik_uret(cerceve["ogeler"], haric_petek_ad=haric_petek_ad)
            if dur_turu == "dongu" and cerceve["tur"] == "dongu":
                break
            if dur_turu == "islev" and cerceve["tur"] == "islev":
                break

    def _raii_var_mi(self, dur_turu: str = "islev", haric_petek_ad=None) -> bool:
        for cerceve in reversed(self._raii_kapsamlar):
            for oge in cerceve["ogeler"]:
                if haric_petek_ad is not None and not oge["suresince"] and oge["petek_ad"] == haric_petek_ad:
                    continue
                return True
            if dur_turu == "dongu" and cerceve["tur"] == "dongu":
                break
            if dur_turu == "islev" and cerceve["tur"] == "islev":
                break
        return False

    def tur_boyutu(self, tur_str) -> int:
        k = kanonik_tur(tur_str)
        if k in ("", "yok", "boş", "bos", "void"):
            return 0
        if k == "Bölge":
            return 32
        if sozluk_turlerini_ayir(k) is not None:
            return 48
        if ikili_yazmac_turu_mu(k):
            return 16
        if dizi_turu_mu(k):
            return 24
        if m := re.match(r"^(\d+)\s+(.+)$", k):
            n = int(m.group(1))
            el_boy = self.tur_boyutu(m.group(2).strip())
            return max(8, n * el_boy)
        if k in self.kaliplar:
            kal = self.kaliplar[k]
            if getattr(kal, "sikisik", False):
                boyut, _, _ = self.kalip_duzeni(k)
                return max(1, boyut)
            toplam = sum(self.tur_boyutu(self._alan_turu(a)) for a in kal.alanlar)
            return max(8, toplam)
        return 8

    def sonuc_duzen_bilgisi(self, sonuc_tur: str) -> tuple[str, str, int, int, int]:
        """Sonuç[T, H] kutu düzeni: [+0: basarili (8B), +8: deger (t_boy), +8+t_boy: hata (h_boy)]."""
        sonuc_p = sonuc_turlerini_ayir(kanonik_tur(sonuc_tur))
        if not sonuc_p:
            raise PetekHatasi(f"Geçersiz Sonuç türü: {sonuc_tur}")
        t_tur, h_tur = sonuc_p
        t_boy = max(8, self.tur_boyutu(t_tur))
        h_boy = max(8, self.tur_boyutu(h_tur))
        toplam = 8 + t_boy + h_boy
        return t_tur, h_tur, t_boy, h_boy, toplam

    def kalip_alan_bilgisi(self, kalip_adi: str, alan_adi: str) -> tuple[int, str]:
        kal = self.kaliplar[kalip_adi]
        if getattr(kal, "sikisik", False):
            _, _, yerlesim = self.kalip_duzeni(kalip_adi)
            for a_ad, a_tur, ofset, _boy in yerlesim:
                if a_ad == alan_adi:
                    return ofset, kanonik_tur(a_tur)
            raise PetekHatasi(f"'{kalip_adi}' kalıbında '{alan_adi}' alanı bulunamadı.")
        ofset = 0
        for a in kal.alanlar:
            a_tur = self._alan_turu(a)
            if a.ad == alan_adi:
                return ofset, a_tur
            ofset += self.tur_boyutu(a_tur)
        raise PetekHatasi(f"'{kalip_adi}' kalıbında '{alan_adi}' alanı bulunamadı.")

    def _tinfo_sembolu(self, tur_str: str) -> str:
        k = kanonik_tur(tur_str)
        es = {
            "tam8": "_p_tinfo_tam8",
            "tam16": "_p_tinfo_tam16",
            "tam32": "_p_tinfo_tam32",
            "tam64": "_p_tinfo_tam64",
            "tam": "_p_tinfo_tam64",
            "doğal8": "_p_tinfo_dogal8",
            "bayt": "_p_tinfo_dogal8",
            "doğal16": "_p_tinfo_dogal16",
            "doğal32": "_p_tinfo_dogal32",
            "doğal64": "_p_tinfo_dogal64",
            "doğal": "_p_tinfo_dogal64",
            "boyut": "_p_tinfo_boyut",
        }
        return es.get(k, "_p_tinfo_tam64")

    def _on_inceleme(self, ast):
        self._yuklenen_moduller = list(getattr(ast, "yuklenen_moduller", None) or [])
        self._ana_modul_baglantilari = dict(getattr(ast, "modul_baglantilari", None) or {})
        ana_deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else [ast]

        birimler = []
        for mod in self._yuklenen_moduller:
            m_deyim = mod.ast.deyimler if isinstance(mod.ast, ProgramDugumu) else [mod.ast]
            birimler.append((mod, m_deyim))
        birimler.append((None, ana_deyimler))

        monomorf_kaliplar = list(getattr(ast, "monomorf_kaliplar", None) or [])
        monomorf_islevler = list(getattr(ast, "monomorf_islevler", None) or [])

        for mod, deyimler in birimler:
            mk = mod.kimlik if mod is not None else None
            self._tanimli_cagri_adlari = getattr(self, "_tanimli_cagri_adlari", set())
            for _d in deyimler:
                if isinstance(_d, IslevTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                elif isinstance(_d, KalipTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                    for _m in getattr(_d, "metotlar", ()) or ():
                        self._tanimli_cagri_adlari.add(_m.ad)
                    for _a in getattr(_d, "alanlar", ()) or ():
                        if getattr(_a, "ad", None):
                            self._tanimli_cagri_adlari.add(_a.ad)

            for d in deyimler:
                if isinstance(d, KalipTanimDugumu):
                    if getattr(d, "tur_parametreleri", None):
                        continue
                    k_ad = getattr(d, "kanonik_ad", None) or (f"{mk}.{d.ad}" if mk else d.ad)
                    self.kaliplar[k_ad] = d
                    self.kalip_modulleri[k_ad] = mod
                    metot_dict = {m.ad: m for m in d.metotlar}
                    self.kalip_degistiren_metotlar[k_ad] = kalip_degistiren_metotlari_analiz_et(metot_dict)

        for k_d, mod in monomorf_kaliplar:
            mk = mod.kimlik if mod is not None else None
            k_ad = getattr(k_d, "kanonik_ad", None) or (f"{mk}.{k_d.ad}" if mk else k_d.ad)
            self.kaliplar[k_ad] = k_d
            self.kalip_modulleri[k_ad] = mod
            metot_dict = {m.ad: m for m in k_d.metotlar}
            self.kalip_degistiren_metotlar[k_ad] = kalip_degistiren_metotlari_analiz_et(metot_dict)

        toplanan_turler = {"kesit doğal8", "karakter dizisi"} | set(self.kaliplar.keys())

        def _ekle_tur(t_str, d=None):
            if not t_str:
                return
            k = kanonik_tur(t_str)
            if (sozluk_turlerini_ayir(k) or ("", ""))[1].startswith("belki "):
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: değerleri 'belki' türünde olan sözlük", satir=getattr(d, "satir", 0), sutun=getattr(d, "sutun", 0))
            if not k or k in ("hata", "herhangi", "yok", "boş", "bos", "işlev", "kalıp", "metot", "yerleşik", "tür", "genel_kalıp", "genel_işlev") or k.startswith("modül<"):
                return
            toplanan_turler.add(k)

        def _tur_topla(d):
            if d is None:
                return
            if isinstance(d, (KalipTanimDugumu, IslevTanimDugumu)) and getattr(d, "tur_parametreleri", None):
                return
            _ekle_tur(getattr(d, "statik_tur", None), d)
            _ekle_tur(getattr(d, "ortuk_donusum", None))
            for attr_ad in ("sonuc_turu", "hedef_sonuc_turu", "sol_sonuc_turu", "kaynak_turu"):
                _ekle_tur(getattr(d, attr_ad, None))
            if isinstance(d, IslevTanimDugumu):
                _ekle_tur(self._islev_donus_turu(d))
                for p_ad in d.parametreler:
                    if p_ad not in ("bu", "kendisi"):
                        _ekle_tur(self._islev_param_turu(d, p_ad))
            if isinstance(d, DegiskenTanimDugumu):
                _ekle_tur(self._degisken_tanim_turu(d))
            for k_f, v in vars(d).items():
                if k_f in ("modul", "modul_uye", "modul_cagrisi", "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar", "monomorf_kaliplar", "monomorf_islevler"):
                    continue
                if isinstance(v, Dugum):
                    _tur_topla(v)
                elif isinstance(v, (list, tuple)):
                    for item in v:
                        if isinstance(item, Dugum):
                            _tur_topla(item)

        for _mod, deyimler in birimler:
            self._tanimli_cagri_adlari = getattr(self, "_tanimli_cagri_adlari", set())
            for _d in deyimler:
                if isinstance(_d, IslevTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                elif isinstance(_d, KalipTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                    for _m in getattr(_d, "metotlar", ()) or ():
                        self._tanimli_cagri_adlari.add(_m.ad)
                    for _a in getattr(_d, "alanlar", ()) or ():
                        if getattr(_a, "ad", None):
                            self._tanimli_cagri_adlari.add(_a.ad)

            for d in deyimler:
                _tur_topla(d)
        for k_d, _mod in monomorf_kaliplar:
            _tur_topla(k_d)
        for f_d, _mod in monomorf_islevler:
            _tur_topla(f_d)

        for kal in self.kaliplar.values():
            for alan in kal.alanlar:
                _ekle_tur(self._alan_turu(alan))
            for m in kal.metotlar:
                _ekle_tur(self._islev_donus_turu(m))
                for p_ad in m.parametreler:
                    if p_ad not in ("bu", "kendisi"):
                        _ekle_tur(self._islev_param_turu(m, p_ad))

        def _deps_of(t):
            k = kanonik_tur(t)
            res = set()
            if k.startswith("kesit "):
                el = k[6:].strip()
                res.add(el)
                res.add(f"{el} dizisi")
            elif dizi_turu_mu(k):
                elem = k[:-7].strip()
                res.add(elem)
                res.add(f"kesit {elem}")
            elif m := re.match(r"^(\d+)\s+(.+)$", k):
                elem = m.group(2).strip()
                res.add(elem)
                res.add(f"kesit {elem}")
                res.add(f"{elem} dizisi")
            elif k.startswith("belki "):
                alt = k[6:].strip()
                res.add(alt)
            elif sonuc_p := sonuc_turlerini_ayir(k):
                res.add(sonuc_p[0])
                res.add(sonuc_p[1])
            elif sozluk_p := sozluk_turlerini_ayir(k):
                k_t, v_t = sozluk_p
                res.add(k_t)
                res.add(v_t)
                res.add(f"belki {v_t}")
                res.add(f"{k_t} dizisi")
                res.add(f"{v_t} dizisi")
            elif k in self.kaliplar:
                kal = self.kaliplar[k]
                for alan in kal.alanlar:
                    res.add(self._alan_turu(alan))
            return res

        genisletilmis = set(toplanan_turler)
        degisti = True
        while degisti:
            degisti = False
            for t in list(genisletilmis):
                for dep in _deps_of(t):
                    dep_k = kanonik_tur(dep)
                    if dep_k and dep_k not in genisletilmis:
                        genisletilmis.add(dep_k)
                        degisti = True

        bilesik_turler = [
            t for t in genisletilmis
            if t not in ("", "yok", "boş", "bos", "void", "herhangi", "hata")
            and not t.startswith("belki ")
            and tur_adi_norm(t) not in TEMEL_TURLER
        ]
        self.belki_turler = sorted([
            t for t in genisletilmis
            if t.startswith("belki ")
            and tur_etiketi(t[6:].strip()) not in self._HAZIR_BELKI_ETIKETLERI
        ])

        sirali = []
        ziyaret_edildi = set()

        def _ziyaret_et(node):
            if node in ziyaret_edildi or tur_adi_norm(node) in TEMEL_TURLER or node.startswith("belki "):
                return
            ziyaret_edildi.add(node)
            for dep in _deps_of(node):
                dep_k = kanonik_tur(dep)
                if dep_k and tur_adi_norm(dep_k) not in TEMEL_TURLER and not dep_k.startswith("belki "):
                    _ziyaret_et(dep_k)
            sirali.append(node)

        for t in sorted(bilesik_turler):
            _ziyaret_et(t)

        self.tipler = sirali

        for mod, deyimler in birimler:
            mk = mod.kimlik if mod is not None else None
            gorulen_kureseller = set()
            mod_kt = {}
            self._mod_kuresel_turler[mk] = mod_kt

            def _kuresel_tara(d):
                if d is None or isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                    return
                if isinstance(d, DegiskenTanimDugumu):
                    if d.ad not in gorulen_kureseller:
                        gorulen_kureseller.add(d.ad)
                        k_tur = self._degisken_tanim_turu(d)
                        acik_mi = bool(getattr(d, "acik", False)) if mk else False
                        self.kuresel_degiskenler.append((d.ad, k_tur, d, mk, acik_mi))
                        mod_kt[d.ad] = k_tur
                        if mk is None:
                            self.kuresel_turler[d.ad] = k_tur
                    return
                if isinstance(d, EgerDugumu):
                    for sd in d.govde:
                        _kuresel_tara(sd)
                    if d.degilse_govde:
                        for sd in d.degilse_govde:
                            _kuresel_tara(sd)
                    for _k, b in d.degilse_egerler:
                        for sd in b:
                            _kuresel_tara(sd)
                elif isinstance(d, (IkenDugumu, OlanaKadarDugumu, SurekliTekrarlaDugumu, KezTekrarlaDugumu, IcinDugumu, HerDugumu)):
                    for sd in d.govde:
                        _kuresel_tara(sd)

            self._tanimli_cagri_adlari = getattr(self, "_tanimli_cagri_adlari", set())
            for _d in deyimler:
                if isinstance(_d, IslevTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                elif isinstance(_d, KalipTanimDugumu):
                    self._tanimli_cagri_adlari.add(_d.ad)
                    for _m in getattr(_d, "metotlar", ()) or ():
                        self._tanimli_cagri_adlari.add(_m.ad)
                    for _a in getattr(_d, "alanlar", ()) or ():
                        if getattr(_a, "ad", None):
                            self._tanimli_cagri_adlari.add(_a.ad)

            for d in deyimler:
                if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu)) and getattr(d, "tur_parametreleri", None):
                    continue
                self._yapilari_denetle(d)
                if isinstance(d, IslevTanimDugumu):
                    donus_tur = self._islev_donus_turu(d)
                    params = []
                    p_degisir = getattr(d, "parametre_degisir", {}) or {}
                    for p_ad in d.parametreler:
                        tur_str = self._islev_param_turu(d, p_ad)
                        is_deg = bool(p_degisir.get(p_ad, False))
                        is_dbt = dbt_mi_tur(tur_str, self.kaliplar)
                        params.append((p_ad, tur_str, is_dbt, is_deg))
                    varsayilanlar = d.varsayilanlar or {}
                    etiket = self._sembol_asm_adi(d.ad, mk)
                    self.islev_imzalari[(mk, d.ad)] = (donus_tur, params, varsayilanlar, etiket)
                    self.islevler.append((d, mod))
                elif not isinstance(d, (KalipTanimDugumu, KullanDugumu)):
                    _kuresel_tara(d)

        for k_d, _mod in monomorf_kaliplar:
            self._yapilari_denetle(k_d)

        for f_d, mod in monomorf_islevler:
            mk = mod.kimlik if mod is not None else None
            self._yapilari_denetle(f_d)
            donus_tur = self._islev_donus_turu(f_d)
            params = []
            p_degisir = getattr(f_d, "parametre_degisir", {}) or {}
            for p_ad in f_d.parametreler:
                tur_str = self._islev_param_turu(f_d, p_ad)
                is_deg = bool(p_degisir.get(p_ad, False))
                is_dbt = dbt_mi_tur(tur_str, self.kaliplar)
                params.append((p_ad, tur_str, is_dbt, is_deg))
            varsayilanlar = f_d.varsayilanlar or {}
            etiket = self._sembol_asm_adi(f_d.ad, mk)
            self.islev_imzalari[(mk, f_d.ad)] = (donus_tur, params, varsayilanlar, etiket)
            self.islevler.append((f_d, mod))

        if self.kaliplar:
            gecici_kaliplar = {
                k_ad: KalipSembolu(k_ad, alanlar=kal.alanlar, metotlar=kal.metotlar)
                for k_ad, kal in self.kaliplar.items()
            }
            gecici_islevler = {
                fn.ad: IslevSembolu(fn.ad, fn.parametreler, fn.govde, parametre_degisir=getattr(fn, "parametre_degisir", {}))
                for fn, _m in self.islevler
            }
            tum_kaliplar_degistiren_metotlari_analiz_et(gecici_kaliplar, islevler_dict=gecici_islevler)
            for k_ad, k_sem in gecici_kaliplar.items():
                self.kalip_degistiren_metotlar[k_ad] = getattr(k_sem, "degistiren_metotlar", set())

    def _yapilari_denetle(self, dugum, _tanimli=None):
        if dugum is None:
            return
        if _tanimli is None:
            _tanimli = set(getattr(self, "_tanimli_cagri_adlari", ()))
            if isinstance(dugum, ProgramDugumu):
                for _d in getattr(dugum, "deyimler", ()) or ():
                    if isinstance(_d, IslevTanimDugumu):
                        _tanimli.add(_d.ad)
                    elif isinstance(_d, KalipTanimDugumu):
                        _tanimli.add(_d.ad)
                        for _m in getattr(_d, "metotlar", ()) or ():
                            _tanimli.add(_m.ad)
                        for _a in getattr(_d, "alanlar", ()) or ():
                            if getattr(_a, "ad", None):
                                _tanimli.add(_a.ad)
        if isinstance(dugum, (KalipTanimDugumu, IslevTanimDugumu)) and getattr(dugum, "tur_parametreleri", None):
            return
        if isinstance(dugum, DeneDugumu):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: dene", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SecimDugumu):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: seç", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, AriGorevDugumu):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: arı", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, ListeUreticiDugumu):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: liste üretici", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SozlukUreticiDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: sözlük kurucu", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, KisaIslevDugumu):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: kısa işlev", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, EngelliCagriDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: çağrı engelleme eki", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, AkisCagriDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: çağrı sonu akış eki ()ıp/)ip)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, ZincirCagriDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: çağrı sonu zincirleme eki ()ince)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, IslevCagrisiDugumu):
            h_ad = dugum.hedef.ad if isinstance(dugum.hedef, DegiskenDugumu) else (
                dugum.hedef.nitelik if isinstance(dugum.hedef, NitelikErisimDugumu) else None
            )
            if h_ad and ortaklik_koku(h_ad) is not None and h_ad not in _tanimli:
                raise PetekHatasi("Assembly arka ucunda desteklenmiyor: ortaklık çağrısı (_daş)", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, CokluAtamaDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: çoklu atama", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, SecimIfadesiDugumu):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: değer üreten seçim ifadesi", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, IkiTerimliIslemDugumu) and getattr(dugum, "zincirli", False):
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: zincirli karşılaştırma", satir=dugum.satir, sutun=dugum.sutun)
        if type(dugum).__name__ == "OrneklerDugumu":
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: örnekler bloğu", satir=dugum.satir, sutun=dugum.sutun)
        if type(dugum).__name__ == "KumeDugumu":
            raise PetekHatasi("Assembly arka ucunda desteklenmiyor: küme", satir=dugum.satir, sutun=dugum.sutun)
        if isinstance(dugum, IkiTerimliIslemDugumu) and dugum.islec in ("==", "!="):
            st_sol = getattr(dugum.sol, "statik_tur", "")
            st_sag = getattr(dugum.sag, "statik_tur", "")
            if (dbt_mi_tur(st_sol, self.kaliplar) or dbt_mi_tur(st_sag, self.kaliplar)) and not (
                isinstance(dugum.sol, BosDugumu) or isinstance(dugum.sag, BosDugumu)
            ):
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: dizi veya kalıp eşitliği", satir=dugum.satir, sutun=dugum.sutun)

        for k_f, v in vars(dugum).items():
            if k_f in ("modul", "modul_uye", "modul_cagrisi", "yuklenen_moduller", "modul_baglantilari", "tum_kaliplar", "monomorf_kaliplar", "monomorf_islevler"):
                continue
            if isinstance(v, Dugum):
                self._yapilari_denetle(v, _tanimli)
            elif isinstance(v, (list, tuple)):
                for item in v:
                    if isinstance(item, Dugum):
                        self._yapilari_denetle(item, _tanimli)

    # -------------------------------------------------------------------------
    # Bileşik Türlerin (Kalıp, Dizi, Sabit Dizi, Kesit) Assembly Yardımcıları
    # -------------------------------------------------------------------------
    def _bilesik_tur_yardimcilarini_uret(self) -> list[str]:
        satirlar = []

        def emit(s):
            satirlar.append(s)

        for t in self.tipler:
            k = kanonik_tur(t)
            tag = tur_etiketi(k)

            if k in self.kaliplar:
                kal = self.kaliplar[k]
                c_kad = asm_ad_parcasi(k)
                sikisik_mi = bool(getattr(kal, "sikisik", False))
                boyut = self.tur_boyutu(k)

                def _emit_sikisik_skaler_yukle(hedef_reg: str, adres_ifade: str, t_str: str):
                    kt = kanonik_tur(t_str)
                    r32 = "eax" if hedef_reg == "rax" else "edi"
                    if kt == "tam8":
                        emit(f"    movsx {hedef_reg}, byte ptr [{adres_ifade}]")
                    elif kt in ("doğal8", "bayt", "mantık"):
                        emit(f"    movzx {r32}, byte ptr [{adres_ifade}]")
                    elif kt == "tam16":
                        emit(f"    movsx {hedef_reg}, word ptr [{adres_ifade}]")
                    elif kt == "doğal16":
                        emit(f"    movzx {r32}, word ptr [{adres_ifade}]")
                    elif kt == "tam32":
                        emit(f"    movsxd {hedef_reg}, dword ptr [{adres_ifade}]")
                    elif kt in ("doğal32", "karakter", "gerçek32"):
                        emit(f"    mov  {r32}, dword ptr [{adres_ifade}]")
                    else:
                        emit(f"    mov  {hedef_reg}, qword ptr [{adres_ifade}]")

                # 1. _p_kopya_kalip_<c_kad>(rdi=src_ptr) -> rax=new_ptr
                emit(f"# [Petek x86-64] '{k}' kalıbı derin kopya yardımcısı")
                emit(f"_p_kopya_kalip_{c_kad}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    mov  r12, rdi")
                emit(f"    mov  edi, {boyut}")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                if sikisik_mi:
                    emit("    mov  rdi, r13")
                    emit("    mov  rsi, r12")
                    emit(f"    mov  edx, {boyut}")
                    emit("    call memcpy")
                    _, _, yerlesim = self.kalip_duzeni(k)
                    for _a_ad, a_tur_raw, ofset, a_boy in yerlesim:
                        a_tur = kanonik_tur(a_tur_raw)
                        a_tag = tur_etiketi(a_tur)
                        if dizi_turu_mu(a_tur) or (a_tur in self.kaliplar):
                            emit(f"    lea  rdi, [r12 + {ofset}]")
                            emit(f"    call _p_kopya_{a_tag}")
                            emit(f"    lea  rdi, [r13 + {ofset}]")
                            emit("    mov  rsi, rax")
                            emit(f"    mov  edx, {a_boy}")
                            emit("    call memcpy")
                else:
                    ofset = 0
                    for alan in kal.alanlar:
                        a_tur = self._alan_turu(alan)
                        a_boy = self.tur_boyutu(a_tur)
                        a_tag = tur_etiketi(a_tur)
                        if bilesik_bellek_turu_mu(a_tur, self.kaliplar):
                            emit(f"    lea  rdi, [r12 + {ofset}]")
                            emit(f"    call _p_kopya_{a_tag}")
                            emit(f"    lea  rdi, [r13 + {ofset}]")
                            emit("    mov  rsi, rax")
                            emit(f"    mov  edx, {a_boy}")
                            emit("    call memcpy")
                        elif sonuc_turlerini_ayir(a_tur) is not None:
                            emit(f"    mov  rdi, qword ptr [r12 + {ofset}]")
                            emit(f"    call _p_kopya_{a_tag}")
                            emit(f"    mov  qword ptr [r13 + {ofset}], rax")
                        elif a_tur.startswith("belki ") and self._derin_kopya_gerekli_mi(a_tur):
                            emit(f"    mov  rdi, qword ptr [r12 + {ofset}]")
                            emit(f"    mov  rsi, qword ptr [r12 + {ofset + 8}]")
                            emit(f"    call _p_kopya_{a_tag}")
                            emit(f"    mov  qword ptr [r13 + {ofset}], rax")
                            emit(f"    mov  qword ptr [r13 + {ofset + 8}], rdx")
                        elif a_boy == 16:
                            emit(f"    mov  rax, qword ptr [r12 + {ofset}]")
                            emit(f"    mov  rdx, qword ptr [r12 + {ofset + 8}]")
                            emit(f"    mov  qword ptr [r13 + {ofset}], rax")
                            emit(f"    mov  qword ptr [r13 + {ofset + 8}], rdx")
                        else:
                            emit(f"    mov  rax, qword ptr [r12 + {ofset}]")
                            emit(f"    mov  qword ptr [r13 + {ofset}], rax")
                        ofset += a_boy
                emit("    mov  rax, r13")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

                # 2. _p_temsil_kalip_<c_kad>(rdi=kalip_ptr, rsi=buf_ptr, rdx=in_c)
                gorunen = getattr(kal, "gorunen_ad", None) or kal.ad
                lbl_bas, _ = self._metin_sabiti_etiketi(f"{gorunen}(")
                emit(f"_p_temsil_kalip_{c_kad}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    sub  rsp, 8")
                emit("    mov  r12, rdi")
                emit("    mov  r13, rsi")
                emit("    mov  rdi, r13")
                emit(f"    lea  rsi, [rip + {lbl_bas}]")
                emit("    call _p_buf_puts")
                if sikisik_mi:
                    _, _, yerlesim = self.kalip_duzeni(k)
                    for idx_a, (a_ad, a_tur_raw, ofset, _a_boy) in enumerate(yerlesim):
                        if idx_a > 0:
                            emit("    mov  rdi, r13")
                            emit("    lea  rsi, [rip + .LC_virgul_bosluk]")
                            emit("    call _p_buf_puts")
                        lbl_alan, _ = self._metin_sabiti_etiketi(f"{a_ad}=")
                        emit("    mov  rdi, r13")
                        emit(f"    lea  rsi, [rip + {lbl_alan}]")
                        emit("    call _p_buf_puts")
                        a_tur = kanonik_tur(a_tur_raw)
                        a_tag = tur_etiketi(a_tur)
                        if m_arr := re.match(r"^(\d+)\s+(.+)$", a_tur):
                            arr_n = int(m_arr.group(1))
                            el_tur = kanonik_tur(m_arr.group(2).strip())
                            el_tag = tur_etiketi(el_tur)
                            el_pboy, _ = tur_bayt_boyutu_ve_hizalamasi(el_tur, kaliplar=self.kaliplar)
                            lbl_lp = self._yeni_etiket(f"tpka_{c_kad}_{idx_a}_lp")
                            lbl_el = self._yeni_etiket(f"tpka_{c_kad}_{idx_a}_el")
                            lbl_dn = self._yeni_etiket(f"tpka_{c_kad}_{idx_a}_dn")
                            emit("    mov  rdi, r13")
                            emit("    mov  esi, 91")
                            emit("    call _p_buf_putc")
                            emit("    xor  ebx, ebx")
                            emit(f"{lbl_lp}:")
                            emit(f"    cmp  rbx, {arr_n}")
                            emit(f"    jge  {lbl_dn}")
                            emit("    test rbx, rbx")
                            emit(f"    jz   {lbl_el}")
                            emit("    mov  rdi, r13")
                            emit("    lea  rsi, [rip + .LC_virgul_bosluk]")
                            emit("    call _p_buf_puts")
                            emit(f"{lbl_el}:")
                            if el_pboy == 1:
                                emit("    mov  rax, rbx")
                            elif el_pboy == 2:
                                emit("    lea  rax, [rbx + rbx]")
                            elif el_pboy == 4:
                                emit("    lea  rax, [rbx*4]")
                            elif el_pboy == 8:
                                emit("    lea  rax, [rbx*8]")
                            else:
                                emit(f"    imul rax, rbx, {el_pboy}")
                            emit(f"    lea  rax, [r12 + rax + {ofset}]")
                            if bilesik_bellek_turu_mu(el_tur, self.kaliplar):
                                emit("    mov  rdi, rax")
                                emit("    mov  rsi, r13")
                                emit("    mov  edx, 1")
                                emit(f"    call _p_temsil_{el_tag}")
                            elif ikili_yazmac_turu_mu(el_tur):
                                emit("    mov  rdi, qword ptr [rax + 0]")
                                emit("    mov  rsi, qword ptr [rax + 8]")
                                emit("    mov  rdx, r13")
                                emit("    mov  ecx, 1")
                                emit(f"    call _p_temsil_{el_tag}")
                            else:
                                _emit_sikisik_skaler_yukle("rdi", "rax", el_tur)
                                emit("    mov  rsi, r13")
                                emit("    mov  edx, 1")
                                emit(f"    call _p_temsil_{el_tag}")
                            emit("    inc  rbx")
                            emit(f"    jmp  {lbl_lp}")
                            emit(f"{lbl_dn}:")
                            emit("    mov  rdi, r13")
                            emit("    mov  esi, 93")
                            emit("    call _p_buf_putc")
                        elif bilesik_bellek_turu_mu(a_tur, self.kaliplar):
                            emit(f"    lea  rdi, [r12 + {ofset}]")
                            emit("    mov  rsi, r13")
                            emit("    xor  edx, edx")
                            emit(f"    call _p_temsil_{a_tag}")
                        elif ikili_yazmac_turu_mu(a_tur):
                            emit(f"    mov  rdi, qword ptr [r12 + {ofset}]")
                            emit(f"    mov  rsi, qword ptr [r12 + {ofset + 8}]")
                            emit("    mov  rdx, r13")
                            emit("    xor  ecx, ecx")
                            emit(f"    call _p_temsil_{a_tag}")
                        else:
                            _emit_sikisik_skaler_yukle("rdi", f"r12 + {ofset}", a_tur)
                            emit("    mov  rsi, r13")
                            emit("    xor  edx, edx")
                            emit(f"    call _p_temsil_{a_tag}")
                else:
                    ofset = 0
                    for idx_a, alan in enumerate(kal.alanlar):
                        if idx_a > 0:
                            emit("    mov  rdi, r13")
                            emit("    lea  rsi, [rip + .LC_virgul_bosluk]")
                            emit("    call _p_buf_puts")
                        lbl_alan, _ = self._metin_sabiti_etiketi(f"{alan.ad}=")
                        emit("    mov  rdi, r13")
                        emit(f"    lea  rsi, [rip + {lbl_alan}]")
                        emit("    call _p_buf_puts")
                        a_tur = self._alan_turu(alan)
                        a_boy = self.tur_boyutu(a_tur)
                        a_tag = tur_etiketi(a_tur)
                        if bilesik_bellek_turu_mu(a_tur, self.kaliplar):
                            emit(f"    lea  rdi, [r12 + {ofset}]")
                            emit("    mov  rsi, r13")
                            emit("    xor  edx, edx")
                            emit(f"    call _p_temsil_{a_tag}")
                        elif ikili_yazmac_turu_mu(a_tur):
                            emit(f"    mov  rdi, qword ptr [r12 + {ofset}]")
                            emit(f"    mov  rsi, qword ptr [r12 + {ofset + 8}]")
                            emit("    mov  rdx, r13")
                            emit("    xor  ecx, ecx")
                            emit(f"    call _p_temsil_{a_tag}")
                        else:
                            emit(f"    mov  rdi, qword ptr [r12 + {ofset}]")
                            emit("    mov  rsi, r13")
                            emit("    xor  edx, edx")
                            emit(f"    call _p_temsil_{a_tag}")
                        ofset += a_boy
                emit("    mov  rdi, r13")
                emit("    mov  esi, 41")
                emit("    call _p_buf_putc")
                emit("    add  rsp, 8")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 3. _p_metin_kalip_<c_kad>(rdi=kalip_ptr) -> (rax, rdx)
                emit(f"_p_metin_kalip_{c_kad}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    sub  rsp, 32")
                emit("    mov  qword ptr [rbp - 8], rdi")
                emit("    lea  rdi, [rbp - 32]")
                emit("    call _p_buf_init")
                emit("    mov  rdi, qword ptr [rbp - 8]")
                emit("    lea  rsi, [rbp - 32]")
                emit("    xor  edx, edx")
                emit(f"    call _p_temsil_kalip_{c_kad}")
                emit("    mov  rax, qword ptr [rbp - 32]")
                emit("    mov  rdx, qword ptr [rbp - 24]")
                emit("    mov  rsp, rbp")
                emit("    pop  rbp")
                emit("    ret")

                # 4. _p_yazdir_kalip_<c_kad>(rdi=kalip_ptr)
                emit(f"_p_yazdir_kalip_{c_kad}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    call _p_metin_kalip_{c_kad}")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, rdx")
                emit("    call _p_yazdir_metin")
                emit("    pop  rbp")
                emit("    ret")

            elif k.startswith("kesit "):
                elem_tur = k[6:].strip()
                elem_tag = tur_etiketi(elem_tur)
                elem_boy = self.tur_boyutu(elem_tur)

                # _p_temsil_kesit_<elem_tag>(rdi=veri_ptr, rsi=uzunluk, rdx=buf_ptr, rcx=in_c)
                emit(f"_p_temsil_kesit_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    mov  r12, rdi")
                emit("    mov  r13, rsi")
                emit("    mov  r14, rdx")
                emit("    mov  rdi, r14")
                emit("    mov  esi, 91")
                emit("    call _p_buf_putc")
                emit("    xor  ebx, ebx")
                emit(f".L_tkes_loop_{elem_tag}:")
                emit("    cmp  rbx, r13")
                emit(f"    jge  .L_tkes_done_{elem_tag}")
                emit("    test rbx, rbx")
                emit(f"    jz   .L_tkes_elem_{elem_tag}")
                emit("    mov  rdi, r14")
                emit("    lea  rsi, [rip + .LC_virgul_bosluk]")
                emit("    call _p_buf_puts")
                emit(f".L_tkes_elem_{elem_tag}:")
                emit(f"    imul rax, rbx, {elem_boy}")
                emit("    add  rax, r12")
                if bilesik_bellek_turu_mu(elem_tur, self.kaliplar):
                    emit("    mov  rdi, rax")
                    emit("    mov  rsi, r14")
                    emit("    mov  edx, 1")
                    emit(f"    call _p_temsil_{elem_tag}")
                elif ikili_yazmac_turu_mu(elem_tur):
                    emit("    mov  rdi, qword ptr [rax + 0]")
                    emit("    mov  rsi, qword ptr [rax + 8]")
                    emit("    mov  rdx, r14")
                    emit("    mov  ecx, 1")
                    emit(f"    call _p_temsil_{elem_tag}")
                else:
                    emit("    mov  rdi, qword ptr [rax]")
                    emit("    mov  rsi, r14")
                    emit("    mov  edx, 1")
                    emit(f"    call _p_temsil_{elem_tag}")
                emit("    inc  rbx")
                emit(f"    jmp  .L_tkes_loop_{elem_tag}")
                emit(f".L_tkes_done_{elem_tag}:")
                emit("    mov  rdi, r14")
                emit("    mov  esi, 93")
                emit("    call _p_buf_putc")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # _p_metin_kesit_<elem_tag>(rdi=veri_ptr, rsi=uzunluk) -> (rax, rdx)
                emit(f"_p_metin_kesit_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    sub  rsp, 48")
                emit("    mov  qword ptr [rbp - 8], rdi")
                emit("    mov  qword ptr [rbp - 16], rsi")
                emit("    lea  rdi, [rbp - 40]")
                emit("    call _p_buf_init")
                emit("    mov  rdi, qword ptr [rbp - 8]")
                emit("    mov  rsi, qword ptr [rbp - 16]")
                emit("    lea  rdx, [rbp - 40]")
                emit("    xor  ecx, ecx")
                emit(f"    call _p_temsil_kesit_{elem_tag}")
                emit("    mov  rax, qword ptr [rbp - 40]")
                emit("    mov  rdx, qword ptr [rbp - 32]")
                emit("    mov  rsp, rbp")
                emit("    pop  rbp")
                emit("    ret")

                emit(f"_p_yazdir_kesit_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    call _p_metin_kesit_{elem_tag}")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, rdx")
                emit("    call _p_yazdir_metin")
                emit("    pop  rbp")
                emit("    ret")

                # _p_kesit_dilim_<elem_tag>(rdi=veri_ptr, rsi=uzunluk, rdx=has_bas, rcx=bas, r8=has_bit, r9=bit, [rbp+16]=satir, [rbp+24]=sutun) -> (rax, rdx)
                emit(f"_p_kesit_dilim_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    sub  rsp, 24")
                emit("    mov  r12, rdi")
                emit("    mov  rdi, rsi")
                emit("    mov  rsi, rdx")
                emit("    mov  rdx, rcx")
                emit("    mov  rcx, r8")
                emit("    mov  r8, r9")
                emit("    mov  r9, qword ptr [rbp + 16]")
                emit("    sub  rsp, 32")
                emit("    mov  rax, qword ptr [rbp + 24]")
                emit("    mov  qword ptr [rsp + 0], rax")
                emit("    lea  rax, [rbp - 32]")
                emit("    mov  qword ptr [rsp + 8], rax")
                emit("    lea  rax, [rbp - 40]")
                emit("    mov  qword ptr [rsp + 16], rax")
                emit("    call _p_dilim_hesapla")
                emit("    add  rsp, 32")
                emit("    mov  r13, qword ptr [rbp - 32]")
                emit("    mov  r14, qword ptr [rbp - 40]")
                emit("    cmp  r14, 0")
                emit(f"    jg   .L_kdil_alloc_{elem_tag}")
                emit("    xor  eax, eax")
                emit("    xor  edx, edx")
                emit(f"    jmp  .L_kdil_ret_{elem_tag}")
                emit(f".L_kdil_alloc_{elem_tag}:")
                emit(f"    imul rdi, r14, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  rdi, rax")
                emit(f"    imul rsi, r13, {elem_boy}")
                emit("    add  rsi, r12")
                emit(f"    imul rdx, r14, {elem_boy}")
                emit("    mov  r12, rax")
                emit("    call memcpy")
                emit("    mov  rax, r12")
                emit("    mov  rdx, r14")
                emit(f".L_kdil_ret_{elem_tag}:")
                emit("    add  rsp, 24")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

            elif dizi_turu_mu(k):
                elem_tur = k[:-7].strip()
                elem_tag = tur_etiketi(elem_tur)
                elem_boy = self.tur_boyutu(elem_tur)

                # 1. _p_kopya_dizi_<elem_tag>(rdi=src_dizi_ptr) -> rax=new_dizi_ptr
                emit(f"_p_kopya_dizi_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    mov  r12, rdi")
                emit("    mov  edi, 24")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                emit("    mov  r14, qword ptr [r12 + 8]")
                emit("    test r14, r14")
                emit(f"    jg   .L_kdiz_nonempty_{elem_tag}")
                emit("    mov  qword ptr [r13 + 0], 0")
                emit("    mov  qword ptr [r13 + 8], 0")
                emit("    mov  qword ptr [r13 + 16], 0")
                emit("    mov  rax, r13")
                emit(f"    jmp  .L_kdiz_ret_{elem_tag}")
                emit(f".L_kdiz_nonempty_{elem_tag}:")
                emit(f"    imul rdi, r14, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  qword ptr [r13 + 0], rax")
                emit("    mov  qword ptr [r13 + 8], r14")
                emit("    mov  qword ptr [r13 + 16], r14")
                if self._derin_kopya_gerekli_mi(elem_tur):
                    emit("    xor  ebx, ebx")
                    emit(f".L_kdiz_loop_{elem_tag}:")
                    emit("    cmp  rbx, r14")
                    emit(f"    jge  .L_kdiz_done_{elem_tag}")
                    emit(f"    imul rax, rbx, {elem_boy}")
                    emit("    add  rax, qword ptr [r12 + 0]")
                    if bilesik_bellek_turu_mu(elem_tur, self.kaliplar):
                        emit("    mov  rdi, rax")
                        emit(f"    call _p_kopya_{elem_tag}")
                        emit(f"    imul rdi, rbx, {elem_boy}")
                        emit("    add  rdi, qword ptr [r13 + 0]")
                        emit("    mov  rsi, rax")
                        emit(f"    mov  edx, {elem_boy}")
                        emit("    call memcpy")
                    elif sonuc_turlerini_ayir(elem_tur) is not None:
                        emit("    mov  rdi, qword ptr [rax]")
                        emit(f"    call _p_kopya_{elem_tag}")
                        emit(f"    imul rcx, rbx, {elem_boy}")
                        emit("    add  rcx, qword ptr [r13 + 0]")
                        emit("    mov  qword ptr [rcx], rax")
                    else:
                        emit("    mov  rdi, qword ptr [rax + 0]")
                        emit("    mov  rsi, qword ptr [rax + 8]")
                        emit(f"    call _p_kopya_{elem_tag}")
                        emit(f"    imul rcx, rbx, {elem_boy}")
                        emit("    add  rcx, qword ptr [r13 + 0]")
                        emit("    mov  qword ptr [rcx + 0], rax")
                        emit("    mov  qword ptr [rcx + 8], rdx")
                    emit("    inc  rbx")
                    emit(f"    jmp  .L_kdiz_loop_{elem_tag}")
                    emit(f".L_kdiz_done_{elem_tag}:")
                else:
                    emit("    mov  rdi, rax")
                    emit("    mov  rsi, qword ptr [r12 + 0]")
                    emit(f"    imul rdx, r14, {elem_boy}")
                    emit("    call memcpy")
                emit("    mov  rax, r13")
                emit(f".L_kdiz_ret_{elem_tag}:")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 2. _p_dizi_ekle_slot_<elem_tag>(rdi=dizi_ptr) -> rax=new_elem_slot_addr
                emit(f"_p_dizi_ekle_slot_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    mov  r12, rdi")
                emit("    mov  rax, qword ptr [r12 + 8]")
                emit("    cmp  rax, qword ptr [r12 + 16]")
                emit(f"    jl   .L_des_ok_{elem_tag}")
                emit("    mov  r13, qword ptr [r12 + 16]")
                emit("    shl  r13, 1")
                emit("    mov  ecx, 4")
                emit("    test r13, r13")
                emit("    cmovz r13, rcx")
                emit(f"    imul rdi, r13, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  rcx, qword ptr [r12 + 8]")
                emit("    test rcx, rcx")
                emit(f"    jle  .L_des_set_{elem_tag}")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, qword ptr [r12 + 0]")
                emit(f"    imul rdx, rcx, {elem_boy}")
                emit("    push rax")
                emit("    sub  rsp, 8")
                emit("    call memcpy")
                emit("    add  rsp, 8")
                emit("    pop  rax")
                emit(f".L_des_set_{elem_tag}:")
                emit("    mov  qword ptr [r12 + 0], rax")
                emit("    mov  qword ptr [r12 + 16], r13")
                emit(f".L_des_ok_{elem_tag}:")
                emit("    mov  rcx, qword ptr [r12 + 8]")
                emit("    lea  rdx, [rcx + 1]")
                emit("    mov  qword ptr [r12 + 8], rdx")
                emit(f"    imul rcx, rcx, {elem_boy}")
                emit("    mov  rax, qword ptr [r12 + 0]")
                emit("    add  rax, rcx")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

                # 3. _p_dizi_cikar_slot_<elem_tag>(rdi=dizi_ptr, rsi=idx, rdx=satir, rcx=sutun) -> rax=removed_elem_temp_addr
                emit(f"_p_dizi_cikar_slot_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    mov  r12, rdi")
                emit("    mov  r8, rsi")
                emit("    mov  r9, qword ptr [r12 + 8]")
                emit("    # [Petek x86-64] çıkar() 0-tabanlı indeks indirgemesi (cmovs + cmp + jae)")
                emit("    lea  rax, [rsi + r9]")
                emit("    test rsi, rsi")
                emit("    cmovs rsi, rax")
                emit("    cmp  rsi, r9")
                emit(f"    jae  .L_dcs_tuzak_{elem_tag}")
                emit("    mov  r13, rsi")
                emit(f"    mov  edi, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  r14, rax")
                emit("    mov  rdi, rax")
                emit(f"    imul rsi, r13, {elem_boy}")
                emit("    add  rsi, qword ptr [r12 + 0]")
                emit(f"    mov  edx, {elem_boy}")
                emit("    call memcpy")
                emit("    mov  rcx, qword ptr [r12 + 8]")
                emit("    dec  rcx")
                emit("    mov  qword ptr [r12 + 8], rcx")
                emit("    sub  rcx, r13")
                emit("    test rcx, rcx")
                emit(f"    jle  .L_dcs_done_{elem_tag}")
                emit(f"    imul rdi, r13, {elem_boy}")
                emit("    add  rdi, qword ptr [r12 + 0]")
                emit(f"    lea  rsi, [rdi + {elem_boy}]")
                emit(f"    imul rdx, rcx, {elem_boy}")
                emit("    call memmove")
                emit(f".L_dcs_done_{elem_tag}:")
                emit("    mov  rax, r14")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")
                emit(f".L_dcs_tuzak_{elem_tag}:")
                emit("    mov  rdi, r8")
                emit("    mov  rsi, r9")
                emit("    mov  r8d, 2")
                emit("    call _p_tuzak_indeks_ortak")

                # 4. _p_temsil_dizi_<elem_tag>, _p_metin_dizi_<elem_tag>, _p_yazdir_dizi_<elem_tag>
                emit(f"_p_temsil_dizi_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    mov  rcx, rdx")
                emit("    mov  rdx, rsi")
                emit("    mov  rsi, qword ptr [rdi + 8]")
                emit("    mov  rdi, qword ptr [rdi + 0]")
                emit(f"    call _p_temsil_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

                emit(f"_p_metin_dizi_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    mov  rsi, qword ptr [rdi + 8]")
                emit("    mov  rdi, qword ptr [rdi + 0]")
                emit(f"    call _p_metin_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

                emit(f"_p_yazdir_dizi_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    mov  rsi, qword ptr [rdi + 8]")
                emit("    mov  rdi, qword ptr [rdi + 0]")
                emit(f"    call _p_yazdir_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

            elif m := re.match(r"^(\d+)\s+(.+)$", k):
                N = int(m.group(1))
                elem_tur = m.group(2).strip()
                elem_tag = tur_etiketi(elem_tur)
                elem_boy = self.tur_boyutu(elem_tur)
                toplam_boy = max(8, N * elem_boy)

                # 1. _p_kopya_arr_<N>_<elem_tag>(rdi=src_arr_ptr) -> rax=new_arr_ptr
                emit(f"_p_kopya_arr_{N}_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    sub  rsp, 8")
                emit("    mov  r12, rdi")
                emit(f"    mov  edi, {toplam_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                if N > 0:
                    if dbt_mi_tur(elem_tur, self.kaliplar):
                        emit("    xor  ebx, ebx")
                        emit(f".L_karr_loop_{N}_{elem_tag}:")
                        emit(f"    cmp  rbx, {N}")
                        emit(f"    jge  .L_karr_done_{N}_{elem_tag}")
                        emit(f"    imul rdi, rbx, {elem_boy}")
                        emit("    add  rdi, r12")
                        emit(f"    call _p_kopya_{elem_tag}")
                        emit(f"    imul rdi, rbx, {elem_boy}")
                        emit("    add  rdi, r13")
                        emit("    mov  rsi, rax")
                        emit(f"    mov  edx, {elem_boy}")
                        emit("    call memcpy")
                        emit("    inc  rbx")
                        emit(f"    jmp  .L_karr_loop_{N}_{elem_tag}")
                        emit(f".L_karr_done_{N}_{elem_tag}:")
                    else:
                        emit("    mov  rdi, r13")
                        emit("    mov  rsi, r12")
                        emit(f"    mov  edx, {N * elem_boy}")
                        emit("    call memcpy")
                emit("    mov  rax, r13")
                emit("    add  rsp, 8")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 2. _p_temsil_arr_<N>_<elem_tag>, _p_metin_arr_<N>_<elem_tag>, _p_yazdir_arr_<N>_<elem_tag>
                emit(f"_p_temsil_arr_{N}_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    mov  rcx, rdx")
                emit("    mov  rdx, rsi")
                emit(f"    mov  esi, {N}")
                emit(f"    call _p_temsil_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

                emit(f"_p_metin_arr_{N}_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    mov  esi, {N}")
                emit(f"    call _p_metin_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

                emit(f"_p_yazdir_arr_{N}_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    mov  esi, {N}")
                emit(f"    call _p_yazdir_kesit_{elem_tag}")
                emit("    pop  rbp")
                emit("    ret")

            elif sonuc_p := sonuc_turlerini_ayir(k):
                t_tur, h_tur, t_boy, h_boy, toplam = self.sonuc_duzen_bilgisi(k)
                t_tag = tur_etiketi(t_tur)
                h_tag = tur_etiketi(h_tur)

                # 1. _p_kopya_<tag>(rdi=src_ptr) -> rax=new_ptr
                emit(f"# [Petek x86-64] '{k}' derin kopya yardımcısı")
                emit(f"_p_kopya_{tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    mov  r12, rdi")
                emit(f"    mov  edi, {toplam}")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                emit("    mov  rdi, r13")
                emit("    mov  rsi, r12")
                emit(f"    mov  edx, {toplam}")
                emit("    call memcpy")
                if dbt_mi_tur(t_tur, self.kaliplar) or dbt_mi_tur(h_tur, self.kaliplar):
                    emit("    cmp  qword ptr [r12 + 0], 0")
                    emit(f"    je   .L_kson_hata_{tag}")
                    if dbt_mi_tur(t_tur, self.kaliplar):
                        emit("    lea  rdi, [r12 + 8]")
                        emit(f"    call _p_kopya_{t_tag}")
                        emit("    lea  rdi, [r13 + 8]")
                        emit("    mov  rsi, rax")
                        emit(f"    mov  edx, {t_boy}")
                        emit("    call memcpy")
                    emit(f"    jmp  .L_kson_done_{tag}")
                    emit(f".L_kson_hata_{tag}:")
                    if dbt_mi_tur(h_tur, self.kaliplar):
                        emit(f"    lea  rdi, [r12 + {8 + t_boy}]")
                        emit(f"    call _p_kopya_{h_tag}")
                        emit(f"    lea  rdi, [r13 + {8 + t_boy}]")
                        emit("    mov  rsi, rax")
                        emit(f"    mov  edx, {h_boy}")
                        emit("    call memcpy")
                    emit(f".L_kson_done_{tag}:")
                emit("    mov  rax, r13")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

                # 2. _p_temsil_<tag>(rdi=sonuc_ptr, rsi=buf_ptr, rdx=in_c)
                emit(f"_p_temsil_{tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    mov  r12, rdi")
                emit("    mov  r13, rsi")
                emit("    cmp  qword ptr [r12 + 0], 0")
                emit(f"    je   .L_tson_hata_{tag}")
                emit("    mov  rdi, r13")
                emit("    lea  rsi, [rip + .LC_tamam_ac]")
                emit("    call _p_buf_puts")
                if bilesik_bellek_turu_mu(t_tur, self.kaliplar):
                    emit("    lea  rdi, [r12 + 8]")
                    emit("    mov  rsi, r13")
                    emit("    xor  edx, edx")
                    emit(f"    call _p_temsil_{t_tag}")
                elif ikili_yazmac_turu_mu(t_tur):
                    emit("    mov  rdi, qword ptr [r12 + 8]")
                    emit("    mov  rsi, qword ptr [r12 + 16]")
                    emit("    mov  rdx, r13")
                    emit("    xor  ecx, ecx")
                    emit(f"    call _p_temsil_{t_tag}")
                else:
                    emit("    mov  rdi, qword ptr [r12 + 8]")
                    emit("    mov  rsi, r13")
                    emit("    xor  edx, edx")
                    emit(f"    call _p_temsil_{t_tag}")
                emit(f"    jmp  .L_tson_kapa_{tag}")
                emit(f".L_tson_hata_{tag}:")
                emit("    mov  rdi, r13")
                emit("    lea  rsi, [rip + .LC_hata_ac]")
                emit("    call _p_buf_puts")
                if bilesik_bellek_turu_mu(h_tur, self.kaliplar):
                    emit(f"    lea  rdi, [r12 + {8 + t_boy}]")
                    emit("    mov  rsi, r13")
                    emit("    xor  edx, edx")
                    emit(f"    call _p_temsil_{h_tag}")
                elif ikili_yazmac_turu_mu(h_tur):
                    emit(f"    mov  rdi, qword ptr [r12 + {8 + t_boy}]")
                    emit(f"    mov  rsi, qword ptr [r12 + {8 + t_boy + 8}]")
                    emit("    mov  rdx, r13")
                    emit("    xor  ecx, ecx")
                    emit(f"    call _p_temsil_{h_tag}")
                else:
                    emit(f"    mov  rdi, qword ptr [r12 + {8 + t_boy}]")
                    emit("    mov  rsi, r13")
                    emit("    xor  edx, edx")
                    emit(f"    call _p_temsil_{h_tag}")
                emit(f".L_tson_kapa_{tag}:")
                emit("    mov  rdi, r13")
                emit("    mov  esi, 41")
                emit("    call _p_buf_putc")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

                # 3. _p_metin_<tag>(rdi=sonuc_ptr) -> (rax, rdx)
                emit(f"_p_metin_{tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    sub  rsp, 32")
                emit("    mov  qword ptr [rbp - 8], rdi")
                emit("    lea  rdi, [rbp - 32]")
                emit("    call _p_buf_init")
                emit("    mov  rdi, qword ptr [rbp - 8]")
                emit("    lea  rsi, [rbp - 32]")
                emit("    xor  edx, edx")
                emit(f"    call _p_temsil_{tag}")
                emit("    mov  rax, qword ptr [rbp - 32]")
                emit("    mov  rdx, qword ptr [rbp - 24]")
                emit("    mov  rsp, rbp")
                emit("    pop  rbp")
                emit("    ret")

                # 4. _p_yazdir_<tag>(rdi=sonuc_ptr)
                emit(f"_p_yazdir_{tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    call _p_metin_{tag}")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, rdx")
                emit("    call _p_yazdir_metin")
                emit("    pop  rbp")
                emit("    ret")

            elif sozluk_p := sozluk_turlerini_ayir(k):
                k_tur, v_tur, key_is_str, val_off, val_size, entry_size, desc_lbl = self._sozluk_duzeni(k)
                k_tag = tur_etiketi(k_tur)
                v_tag = tur_etiketi(v_tur)
                soz_ek = f"{k_tag}__{v_tag}"
                key_boy = self.tur_boyutu(k_tur)
                val_boy = self.tur_boyutu(v_tur)

                # .rodata tanımlayıcısı
                self.sozluk_desc_satirlar.extend([
                    "    .align 8",
                    f"{desc_lbl}:",
                    f"    .quad {key_is_str}",
                    f"    .quad {val_off}",
                    f"    .quad {val_size}",
                    f"    .quad {entry_size}",
                ])

                # 1. _p_kopya_sozluk_<soz_ek>(rdi=src_soz_ptr) -> rax=new_soz_ptr
                emit(f"# [Petek x86-64] '{k}' derin kopya yardımcısı")
                emit(f"_p_kopya_sozluk_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    push r15")
                emit("    sub  rsp, 8")
                emit("    mov  r12, rdi")
                emit("    mov  edi, 48")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                emit("    mov  rdi, rax")
                emit("    xor  esi, esi")
                emit("    mov  edx, 48")
                emit("    call memset")
                emit("    xor  ebx, ebx")
                emit(f".L_ksoz_lp_{soz_ek}:")
                emit("    cmp  rbx, qword ptr [r12 + 8]")
                emit(f"    jge  .L_ksoz_dn_{soz_ek}")
                emit(f"    imul r14, rbx, {entry_size}")
                emit("    add  r14, qword ptr [r12 + 0]")
                emit("    cmp  qword ptr [r14 + 0], 1")
                emit(f"    jne  .L_ksoz_nx_{soz_ek}")
                emit("    mov  rdi, r13")
                emit(f"    lea  rsi, [rip + {desc_lbl}]")
                emit("    mov  rdx, qword ptr [r14 + 16]")
                if key_is_str:
                    emit("    mov  rcx, qword ptr [r14 + 24]")
                else:
                    emit("    xor  ecx, ecx")
                emit("    call _p_sozluk_koy_slot")
                emit("    mov  r15, rax")
                if bilesik_bellek_turu_mu(v_tur, self.kaliplar):
                    emit(f"    lea  rdi, [r14 + {val_off}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit("    mov  rdi, r15")
                    emit("    mov  rsi, rax")
                    emit(f"    mov  edx, {val_boy}")
                    emit("    call memcpy")
                elif sonuc_turlerini_ayir(v_tur) is not None:
                    emit(f"    mov  rdi, qword ptr [r14 + {val_off}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit("    mov  qword ptr [r15], rax")
                elif v_tur.startswith("belki ") and self._derin_kopya_gerekli_mi(v_tur):
                    emit(f"    mov  rdi, qword ptr [r14 + {val_off}]")
                    emit(f"    mov  rsi, qword ptr [r14 + {val_off + 8}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit("    mov  qword ptr [r15 + 0], rax")
                    emit("    mov  qword ptr [r15 + 8], rdx")
                elif val_boy == 16:
                    emit(f"    mov  rax, qword ptr [r14 + {val_off}]")
                    emit(f"    mov  rdx, qword ptr [r14 + {val_off + 8}]")
                    emit("    mov  qword ptr [r15 + 0], rax")
                    emit("    mov  qword ptr [r15 + 8], rdx")
                else:
                    emit(f"    mov  rax, qword ptr [r14 + {val_off}]")
                    emit("    mov  qword ptr [r15], rax")
                emit(f".L_ksoz_nx_{soz_ek}:")
                emit("    inc  rbx")
                emit(f"    jmp  .L_ksoz_lp_{soz_ek}")
                emit(f".L_ksoz_dn_{soz_ek}:")
                emit("    mov  rax, r13")
                emit("    add  rsp, 8")
                emit("    pop  r15")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 2. _p_sozluk_anahtarlar_<soz_ek>(rdi=soz_ptr) -> rax=dizi_ptr
                emit(f"_p_sozluk_anahtarlar_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    mov  r12, rdi")
                emit("    mov  edi, 24")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                emit("    mov  r14, qword ptr [r12 + 40]")
                emit("    test r14, r14")
                emit(f"    jg   .L_sana_ne_{soz_ek}")
                emit("    mov  qword ptr [r13 + 0], 0")
                emit("    mov  qword ptr [r13 + 8], 0")
                emit("    mov  qword ptr [r13 + 16], 0")
                emit("    mov  rax, r13")
                emit(f"    jmp  .L_sana_ret_{soz_ek}")
                emit(f".L_sana_ne_{soz_ek}:")
                emit(f"    imul rdi, r14, {key_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  qword ptr [r13 + 0], rax")
                emit("    mov  qword ptr [r13 + 8], r14")
                emit("    mov  qword ptr [r13 + 16], r14")
                emit("    xor  ebx, ebx")
                emit("    xor  ecx, ecx")
                emit("    mov  r8, qword ptr [r12 + 0]")
                emit("    mov  r9, qword ptr [r12 + 8]")
                emit(f".L_sana_lp_{soz_ek}:")
                emit("    cmp  rbx, r9")
                emit(f"    jge  .L_sana_dn_{soz_ek}")
                emit(f"    imul rdx, rbx, {entry_size}")
                emit("    add  rdx, r8")
                emit("    cmp  qword ptr [rdx + 0], 1")
                emit(f"    jne  .L_sana_nx_{soz_ek}")
                emit(f"    imul rsi, rcx, {key_boy}")
                emit("    add  rsi, rax")
                emit("    mov  rdi, qword ptr [rdx + 16]")
                emit("    mov  qword ptr [rsi + 0], rdi")
                if key_is_str:
                    emit("    mov  rdi, qword ptr [rdx + 24]")
                    emit("    mov  qword ptr [rsi + 8], rdi")
                emit("    inc  rcx")
                emit(f".L_sana_nx_{soz_ek}:")
                emit("    inc  rbx")
                emit(f"    jmp  .L_sana_lp_{soz_ek}")
                emit(f".L_sana_dn_{soz_ek}:")
                emit("    mov  rax, r13")
                emit(f".L_sana_ret_{soz_ek}:")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 3. _p_sozluk_degerler_<soz_ek>(rdi=soz_ptr) -> rax=dizi_ptr
                emit(f"_p_sozluk_degerler_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    push r15")
                emit("    sub  rsp, 8")
                emit("    mov  r12, rdi")
                emit("    mov  edi, 24")
                emit("    call _p_arena_alloc")
                emit("    mov  r13, rax")
                emit("    mov  r14, qword ptr [r12 + 40]")
                emit("    test r14, r14")
                emit(f"    jg   .L_sdeg_ne_{soz_ek}")
                emit("    mov  qword ptr [r13 + 0], 0")
                emit("    mov  qword ptr [r13 + 8], 0")
                emit("    mov  qword ptr [r13 + 16], 0")
                emit("    mov  rax, r13")
                emit(f"    jmp  .L_sdeg_ret_{soz_ek}")
                emit(f".L_sdeg_ne_{soz_ek}:")
                emit(f"    imul rdi, r14, {val_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  qword ptr [r13 + 0], rax")
                emit("    mov  qword ptr [r13 + 8], r14")
                emit("    mov  qword ptr [r13 + 16], r14")
                emit("    xor  ebx, ebx")
                emit("    xor  r15d, r15d")
                emit(f".L_sdeg_lp_{soz_ek}:")
                emit("    cmp  rbx, qword ptr [r12 + 8]")
                emit(f"    jge  .L_sdeg_dn_{soz_ek}")
                emit(f"    imul rax, rbx, {entry_size}")
                emit("    add  rax, qword ptr [r12 + 0]")
                emit("    cmp  qword ptr [rax + 0], 1")
                emit(f"    jne  .L_sdeg_nx_{soz_ek}")
                if bilesik_bellek_turu_mu(v_tur, self.kaliplar):
                    emit(f"    lea  rdi, [rax + {val_off}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit(f"    imul rdi, r15, {val_boy}")
                    emit("    add  rdi, qword ptr [r13 + 0]")
                    emit("    mov  rsi, rax")
                    emit(f"    mov  edx, {val_boy}")
                    emit("    call memcpy")
                elif sonuc_turlerini_ayir(v_tur) is not None:
                    emit(f"    mov  rdi, qword ptr [rax + {val_off}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit(f"    imul rcx, r15, {val_boy}")
                    emit("    add  rcx, qword ptr [r13 + 0]")
                    emit("    mov  qword ptr [rcx], rax")
                elif v_tur.startswith("belki ") and self._derin_kopya_gerekli_mi(v_tur):
                    emit(f"    mov  rdi, qword ptr [rax + {val_off}]")
                    emit(f"    mov  rsi, qword ptr [rax + {val_off + 8}]")
                    emit(f"    call _p_kopya_{v_tag}")
                    emit(f"    imul rcx, r15, {val_boy}")
                    emit("    add  rcx, qword ptr [r13 + 0]")
                    emit("    mov  qword ptr [rcx + 0], rax")
                    emit("    mov  qword ptr [rcx + 8], rdx")
                elif val_boy == 16:
                    emit(f"    imul rcx, r15, {val_boy}")
                    emit("    add  rcx, qword ptr [r13 + 0]")
                    emit(f"    mov  rdx, qword ptr [rax + {val_off}]")
                    emit(f"    mov  rsi, qword ptr [rax + {val_off + 8}]")
                    emit("    mov  qword ptr [rcx + 0], rdx")
                    emit("    mov  qword ptr [rcx + 8], rsi")
                else:
                    emit(f"    imul rcx, r15, {val_boy}")
                    emit("    add  rcx, qword ptr [r13 + 0]")
                    emit(f"    mov  rdx, qword ptr [rax + {val_off}]")
                    emit("    mov  qword ptr [rcx], rdx")
                emit("    inc  r15")
                emit(f".L_sdeg_nx_{soz_ek}:")
                emit("    inc  rbx")
                emit(f"    jmp  .L_sdeg_lp_{soz_ek}")
                emit(f".L_sdeg_dn_{soz_ek}:")
                emit("    mov  rax, r13")
                emit(f".L_sdeg_ret_{soz_ek}:")
                emit("    add  rsp, 8")
                emit("    pop  r15")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 4. _p_temsil_sozluk_<soz_ek>(rdi=soz_ptr, rsi=buf_ptr, rdx=in_c)
                emit(f"_p_temsil_sozluk_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    push r15")
                emit("    sub  rsp, 8")
                emit("    mov  r12, rdi")
                emit("    mov  r13, rsi")
                emit("    mov  rdi, r13")
                emit("    mov  esi, 123")
                emit("    call _p_buf_putc")
                emit("    xor  ebx, ebx")
                emit("    xor  r15d, r15d")
                emit(f".L_tsoz_lp_{soz_ek}:")
                emit("    cmp  rbx, qword ptr [r12 + 8]")
                emit(f"    jge  .L_tsoz_dn_{soz_ek}")
                emit(f"    imul r14, rbx, {entry_size}")
                emit("    add  r14, qword ptr [r12 + 0]")
                emit("    cmp  qword ptr [r14 + 0], 1")
                emit(f"    jne  .L_tsoz_nx_{soz_ek}")
                emit("    test r15, r15")
                emit(f"    jz   .L_tsoz_kv_{soz_ek}")
                emit("    mov  rdi, r13")
                emit("    lea  rsi, [rip + .LC_virgul_bosluk]")
                emit("    call _p_buf_puts")
                emit(f".L_tsoz_kv_{soz_ek}:")
                if key_is_str:
                    emit("    mov  rdi, qword ptr [r14 + 16]")
                    emit("    mov  rsi, qword ptr [r14 + 24]")
                    emit("    mov  rdx, r13")
                    emit("    mov  ecx, 1")
                    emit("    call _p_temsil_metin")
                else:
                    emit("    mov  rdi, qword ptr [r14 + 16]")
                    emit("    mov  rsi, r13")
                    emit("    mov  edx, 1")
                    emit(f"    call _p_temsil_{k_tag}")
                emit("    mov  rdi, r13")
                emit("    lea  rsi, [rip + .LC_iki_nokta_bosluk]")
                emit("    call _p_buf_puts")
                if bilesik_bellek_turu_mu(v_tur, self.kaliplar):
                    emit(f"    lea  rdi, [r14 + {val_off}]")
                    emit("    mov  rsi, r13")
                    emit("    mov  edx, 1")
                    emit(f"    call _p_temsil_{v_tag}")
                elif ikili_yazmac_turu_mu(v_tur):
                    emit(f"    mov  rdi, qword ptr [r14 + {val_off}]")
                    emit(f"    mov  rsi, qword ptr [r14 + {val_off + 8}]")
                    emit("    mov  rdx, r13")
                    emit("    mov  ecx, 1")
                    emit(f"    call _p_temsil_{v_tag}")
                else:
                    emit(f"    mov  rdi, qword ptr [r14 + {val_off}]")
                    emit("    mov  rsi, r13")
                    emit("    mov  edx, 1")
                    emit(f"    call _p_temsil_{v_tag}")
                emit("    inc  r15")
                emit(f".L_tsoz_nx_{soz_ek}:")
                emit("    inc  rbx")
                emit(f"    jmp  .L_tsoz_lp_{soz_ek}")
                emit(f".L_tsoz_dn_{soz_ek}:")
                emit("    mov  rdi, r13")
                emit("    mov  esi, 125")
                emit("    call _p_buf_putc")
                emit("    add  rsp, 8")
                emit("    pop  r15")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # 5. _p_metin_sozluk_<soz_ek>(rdi=soz_ptr) -> (rax, rdx)
                emit(f"_p_metin_sozluk_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    sub  rsp, 32")
                emit("    mov  qword ptr [rbp - 8], rdi")
                emit("    lea  rdi, [rbp - 32]")
                emit("    call _p_buf_init")
                emit("    mov  rdi, qword ptr [rbp - 8]")
                emit("    lea  rsi, [rbp - 32]")
                emit("    xor  edx, edx")
                emit(f"    call _p_temsil_sozluk_{soz_ek}")
                emit("    mov  rax, qword ptr [rbp - 32]")
                emit("    mov  rdx, qword ptr [rbp - 24]")
                emit("    mov  rsp, rbp")
                emit("    pop  rbp")
                emit("    ret")

                # 6. _p_yazdir_sozluk_<soz_ek>(rdi=soz_ptr)
                emit(f"_p_yazdir_sozluk_{soz_ek}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit(f"    call _p_metin_sozluk_{soz_ek}")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, rdx")
                emit("    call _p_yazdir_metin")
                emit("    pop  rbp")
                emit("    ret")

        return satirlar

    # -------------------------------------------------------------------------
    # Ek Çalışma Zamanı ve Bileşik Tür Yardımcıları
    # -------------------------------------------------------------------------
    def _ek_yardimcilari_uret(self) -> list[str]:
        satirlar = []

        def emit(s):
            satirlar.append(s)

        # 1. _p_metin_get_karakter(rdi=s_ptr, rsi=s_len, rdx=idx, rcx=satir, r8=sutun) -> rax=cp (uint32)
        emit("# [Petek x86-64] Metinden 0-tabanlı UTF-8 karakter okuma (cmovs + cmp + jae)")
        emit("_p_metin_get_karakter:")
        emit("    push rbp")
        emit("    mov  rbp, rsp")
        emit("    push rbx")
        emit("    push r12")
        emit("    push r13")
        emit("    push r14")
        emit("    push r15")
        emit("    sub  rsp, 24")
        emit("    mov  r12, rdi")
        emit("    mov  r13, rsi")
        emit("    mov  r15, rdx")
        emit("    mov  qword ptr [rbp - 48], rcx")
        emit("    mov  qword ptr [rbp - 56], r8")
        emit("    call _p_karakter_sayisi")
        emit("    mov  r14, rax")
        emit("    mov  rcx, r15")
        emit("    lea  rax, [rcx + r14]")
        emit("    test rcx, rcx")
        emit("    cmovs rcx, rax")
        emit("    cmp  rcx, r14")
        emit("    jae  .L_mgk_tuzak")
        emit("    xor  rbx, rbx")
        emit("    xor  r9d, r9d")
        emit(".L_mgk_scan:")
        emit("    cmp  rbx, r13")
        emit("    jae  .L_mgk_tuzak")
        emit("    movzx eax, byte ptr [r12 + rbx]")
        emit("    mov  edx, eax")
        emit("    and  edx, 0xC0")
        emit("    cmp  edx, 0x80")
        emit("    je   .L_mgk_next")
        emit("    cmp  r9, rcx")
        emit("    je   .L_mgk_decode")
        emit("    inc  r9")
        emit(".L_mgk_next:")
        emit("    inc  rbx")
        emit("    jmp  .L_mgk_scan")
        emit(".L_mgk_decode:")
        emit("    movzx eax, byte ptr [r12 + rbx]")
        emit("    cmp  eax, 0x7F")
        emit("    jbe  .L_mgk_done")
        emit("    mov  edx, eax")
        emit("    and  edx, 0xE0")
        emit("    cmp  edx, 0xC0")
        emit("    je   .L_mgk_2")
        emit("    mov  edx, eax")
        emit("    and  edx, 0xF0")
        emit("    cmp  edx, 0xE0")
        emit("    je   .L_mgk_3")
        emit("    and  eax, 0x07")
        emit("    mov  r9d, 4")
        emit("    jmp  .L_mgk_cont")
        emit(".L_mgk_2:")
        emit("    and  eax, 0x1F")
        emit("    mov  r9d, 2")
        emit("    jmp  .L_mgk_cont")
        emit(".L_mgk_3:")
        emit("    and  eax, 0x0F")
        emit("    mov  r9d, 3")
        emit(".L_mgk_cont:")
        emit("    mov  r10d, 1")
        emit(".L_mgk_cloop:")
        emit("    cmp  r10, r9")
        emit("    jae  .L_mgk_done")
        emit("    lea  r11, [rbx + r10]")
        emit("    cmp  r11, r13")
        emit("    jae  .L_mgk_done")
        emit("    movzx edx, byte ptr [r12 + r11]")
        emit("    and  edx, 0x3F")
        emit("    shl  eax, 6")
        emit("    or   eax, edx")
        emit("    inc  r10")
        emit("    jmp  .L_mgk_cloop")
        emit(".L_mgk_done:")
        emit("    add  rsp, 24")
        emit("    pop  r15")
        emit("    pop  r14")
        emit("    pop  r13")
        emit("    pop  r12")
        emit("    pop  rbx")
        emit("    pop  rbp")
        emit("    ret")
        emit(".L_mgk_tuzak:")
        emit("    mov  rdi, r15")
        emit("    mov  rsi, r14")
        emit("    mov  rdx, qword ptr [rbp - 48]")
        emit("    mov  rcx, qword ptr [rbp - 56]")
        emit("    xor  r8d, r8d")
        emit("    call _p_tuzak_indeks_ortak")

        # 2. belki T temsil yardımcıları (rdi=var_mi/ptr, rsi=deger/len, rdx=buf_ptr, rcx=in_c)
        emit("# [Petek x86-64] belki T temsil yardımcıları")
        for tag, hedef in (
            ("tam8", "tam64"), ("tam16", "tam64"), ("tam32", "tam64"), ("tam64", "tam64"),
            ("dogal8", "dogal64"), ("dogal16", "dogal64"), ("dogal32", "dogal64"),
            ("dogal64", "dogal64"), ("boyut", "dogal64"),
            ("gercek32", "gercek32"), ("gercek64", "gercek64"),
            ("mantik", "mantik"), ("karakter", "karakter"),
        ):
            emit(f"_p_temsil_belki_{tag}:")
            emit("    test rdi, rdi")
            emit("    jz   .L_tbelki_bos")
            emit("    mov  rdi, rsi")
            emit("    mov  rsi, rdx")
            emit("    mov  rdx, rcx")
            emit(f"    jmp  _p_temsil_{hedef}")
        emit("_p_temsil_belki_metin:")
        emit("    test rdi, rdi")
        emit("    jz   .L_tbelki_bos")
        emit("    jmp  _p_temsil_metin")
        emit(".L_tbelki_bos:")
        emit("    mov  rdi, rdx")
        emit("    lea  rsi, [rip + .LC_bos_str]")
        emit("    jmp  _p_buf_puts")

        # 2b. Bileşik / dinamik belki T yardımcıları (belki Kalıp, belki T dizisi, belki sözlük, ...)
        for bt in self.belki_turler:
            alt = bt[6:].strip()
            alt_tag = tur_etiketi(alt)
            b_tag = f"belki_{alt_tag}"
            kutulu_ikili = ikili_yazmac_turu_mu(alt) and alt != "metin"
            emit(f"_p_temsil_{b_tag}:")
            emit("    test rdi, rdi")
            emit("    jz   .L_tbelki_bos")
            if kutulu_ikili:
                emit("    mov  rdi, qword ptr [rsi + 0]")
                emit("    mov  rsi, qword ptr [rsi + 8]")
                emit(f"    jmp  _p_temsil_{alt_tag}")
            else:
                emit("    mov  rdi, rsi")
                emit("    mov  rsi, rdx")
                emit("    mov  rdx, rcx")
                emit(f"    jmp  _p_temsil_{alt_tag}")

            emit(f"_p_metin_{b_tag}:")
            emit("    push rbp")
            emit("    mov  rbp, rsp")
            emit("    sub  rsp, 48")
            emit("    mov  qword ptr [rbp - 8], rdi")
            emit("    mov  qword ptr [rbp - 16], rsi")
            emit("    lea  rdi, [rbp - 40]")
            emit("    call _p_buf_init")
            emit("    mov  rdi, qword ptr [rbp - 8]")
            emit("    mov  rsi, qword ptr [rbp - 16]")
            emit("    lea  rdx, [rbp - 40]")
            emit("    xor  ecx, ecx")
            emit(f"    call _p_temsil_{b_tag}")
            emit("    mov  rax, qword ptr [rbp - 40]")
            emit("    mov  rdx, qword ptr [rbp - 32]")
            emit("    mov  rsp, rbp")
            emit("    pop  rbp")
            emit("    ret")

            emit(f"_p_yazdir_{b_tag}:")
            emit("    push rbp")
            emit("    mov  rbp, rsp")
            emit(f"    call _p_metin_{b_tag}")
            emit("    mov  rdi, rax")
            emit("    mov  rsi, rdx")
            emit("    call _p_yazdir_metin")
            emit("    pop  rbp")
            emit("    ret")

            if self._derin_kopya_gerekli_mi(alt):
                emit(f"_p_kopya_{b_tag}:")
                emit("    test rdi, rdi")
                emit(f"    jnz  .L_kb_dolu_{alt_tag}")
                emit("    xor  eax, eax")
                emit("    xor  edx, edx")
                emit("    ret")
                emit(f".L_kb_dolu_{alt_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                if kutulu_ikili:
                    emit("    mov  rdi, qword ptr [rsi + 0]")
                    emit("    mov  rsi, qword ptr [rsi + 8]")
                    emit(f"    call _p_kopya_{alt_tag}")
                    emit("    push rax")
                    emit("    push rdx")
                    emit("    mov  edi, 16")
                    emit("    call _p_arena_alloc")
                    emit("    pop  rdx")
                    emit("    pop  rcx")
                    emit("    mov  qword ptr [rax + 0], rcx")
                    emit("    mov  qword ptr [rax + 8], rdx")
                    emit("    mov  rdx, rax")
                    emit("    mov  eax, 1")
                else:
                    emit("    mov  rdi, rsi")
                    emit(f"    call _p_kopya_{alt_tag}")
                    emit("    mov  rdx, rax")
                    emit("    mov  eax, 1")
                emit("    pop  rbp")
                emit("    ret")

        # 3. Bileşik tür ek yardımcıları: dizi->kesit, kesit->dizi (dizi_yap), arr->kesit, icinde
        for t in self.tipler:
            k = kanonik_tur(t)
            if k.startswith("kesit "):
                elem_tur = k[6:].strip()
                elem_tag = tur_etiketi(elem_tur)
                elem_boy = self.tur_boyutu(elem_tur)

                # _p_dizi_to_kesit_<elem_tag>(rdi=dizi_ptr) -> (rax=veri, rdx=uzunluk)
                emit(f"_p_dizi_to_kesit_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push r12")
                emit("    push r13")
                emit("    mov  r12, qword ptr [rdi + 0]")
                emit("    mov  r13, qword ptr [rdi + 8]")
                emit("    test r13, r13")
                emit(f"    jle  .L_dtk_empty_{elem_tag}")
                emit("    test r12, r12")
                emit(f"    jz   .L_dtk_empty_{elem_tag}")
                emit(f"    imul rdi, r13, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  rdi, rax")
                emit("    mov  rsi, r12")
                emit(f"    imul rdx, r13, {elem_boy}")
                emit("    mov  r12, rax")
                emit("    call memcpy")
                emit("    mov  rax, r12")
                emit("    mov  rdx, r13")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")
                emit(f".L_dtk_empty_{elem_tag}:")
                emit("    xor  eax, eax")
                emit("    xor  edx, edx")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbp")
                emit("    ret")

                # _p_kesit_to_dizi_<elem_tag>(rdi=veri_ptr, rsi=uzunluk) -> rax=dizi_ptr
                emit(f"_p_kesit_to_dizi_{elem_tag}:")
                emit("    push rbp")
                emit("    mov  rbp, rsp")
                emit("    push rbx")
                emit("    push r12")
                emit("    push r13")
                emit("    push r14")
                emit("    mov  r12, rdi")
                emit("    mov  r13, rsi")
                emit("    mov  edi, 24")
                emit("    call _p_arena_alloc")
                emit("    mov  r14, rax")
                emit("    test r13, r13")
                emit(f"    jg   .L_ktd_nonempty_{elem_tag}")
                emit("    mov  qword ptr [r14 + 0], 0")
                emit("    mov  qword ptr [r14 + 8], 0")
                emit("    mov  qword ptr [r14 + 16], 0")
                emit("    mov  rax, r14")
                emit(f"    jmp  .L_ktd_ret_{elem_tag}")
                emit(f".L_ktd_nonempty_{elem_tag}:")
                emit(f"    imul rdi, r13, {elem_boy}")
                emit("    call _p_arena_alloc")
                emit("    mov  qword ptr [r14 + 0], rax")
                emit("    mov  qword ptr [r14 + 8], r13")
                emit("    mov  qword ptr [r14 + 16], r13")
                if dbt_mi_tur(elem_tur, self.kaliplar):
                    emit("    xor  ebx, ebx")
                    emit(f".L_ktd_loop_{elem_tag}:")
                    emit("    cmp  rbx, r13")
                    emit(f"    jge  .L_ktd_done_{elem_tag}")
                    emit(f"    imul rdi, rbx, {elem_boy}")
                    emit("    add  rdi, r12")
                    emit(f"    call _p_kopya_{elem_tag}")
                    emit(f"    imul rdi, rbx, {elem_boy}")
                    emit("    add  rdi, qword ptr [r14 + 0]")
                    emit("    mov  rsi, rax")
                    emit(f"    mov  edx, {elem_boy}")
                    emit("    call memcpy")
                    emit("    inc  rbx")
                    emit(f"    jmp  .L_ktd_loop_{elem_tag}")
                    emit(f".L_ktd_done_{elem_tag}:")
                else:
                    emit("    mov  rdi, rax")
                    emit("    mov  rsi, r12")
                    emit(f"    imul rdx, r13, {elem_boy}")
                    emit("    call memcpy")
                emit("    mov  rax, r14")
                emit(f".L_ktd_ret_{elem_tag}:")
                emit("    pop  r14")
                emit("    pop  r13")
                emit("    pop  r12")
                emit("    pop  rbx")
                emit("    pop  rbp")
                emit("    ret")

                # _p_icinde_kesit_<elem_tag> (skaler / metin / belki için)
                if not dbt_mi_tur(elem_tur, self.kaliplar):
                    emit(f"_p_icinde_kesit_{elem_tag}:")
                    if elem_tur == "metin":
                        # rdi=n_ptr, rsi=n_len, rdx=veri_ptr, rcx=uzunluk -> rax (0/1)
                        emit("    push rbp")
                        emit("    mov  rbp, rsp")
                        emit("    push rbx")
                        emit("    push r12")
                        emit("    push r13")
                        emit("    push r14")
                        emit("    push r15")
                        emit("    sub  rsp, 8")
                        emit("    mov  r12, rdi")
                        emit("    mov  r13, rsi")
                        emit("    mov  r14, rdx")
                        emit("    mov  r15, rcx")
                        emit("    xor  ebx, ebx")
                        emit(f".L_ick_loop_{elem_tag}:")
                        emit("    cmp  rbx, r15")
                        emit(f"    jge  .L_ick_false_{elem_tag}")
                        emit("    mov  rax, rbx")
                        emit("    shl  rax, 4")
                        emit("    mov  rdi, qword ptr [r14 + rax + 0]")
                        emit("    mov  rsi, qword ptr [r14 + rax + 8]")
                        emit("    mov  rdx, r12")
                        emit("    mov  rcx, r13")
                        emit("    call _p_metin_karsilastir")
                        emit("    test rax, rax")
                        emit(f"    jz   .L_ick_true_{elem_tag}")
                        emit("    inc  rbx")
                        emit(f"    jmp  .L_ick_loop_{elem_tag}")
                        emit(f".L_ick_true_{elem_tag}:")
                        emit("    mov  eax, 1")
                        emit(f"    jmp  .L_ick_ret_{elem_tag}")
                        emit(f".L_ick_false_{elem_tag}:")
                        emit("    xor  eax, eax")
                        emit(f".L_ick_ret_{elem_tag}:")
                        emit("    add  rsp, 8")
                        emit("    pop  r15")
                        emit("    pop  r14")
                        emit("    pop  r13")
                        emit("    pop  r12")
                        emit("    pop  rbx")
                        emit("    pop  rbp")
                        emit("    ret")
                    elif elem_tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                        # rdi=val_bits, rsi=veri_ptr, rdx=uzunluk
                        emit("    movq xmm0, rdi")
                        emit("    xor  ecx, ecx")
                        emit(f".L_ick_loop_{elem_tag}:")
                        emit("    cmp  rcx, rdx")
                        emit(f"    jge  .L_ick_false_{elem_tag}")
                        emit("    movsd xmm1, qword ptr [rsi + rcx*8]")
                        emit("    ucomisd xmm0, xmm1")
                        emit(f"    jp   .L_ick_next_{elem_tag}")
                        emit(f"    je   .L_ick_true_{elem_tag}")
                        emit(f".L_ick_next_{elem_tag}:")
                        emit("    inc  rcx")
                        emit(f"    jmp  .L_ick_loop_{elem_tag}")
                        emit(f".L_ick_true_{elem_tag}:")
                        emit("    mov  eax, 1")
                        emit("    ret")
                        emit(f".L_ick_false_{elem_tag}:")
                        emit("    xor  eax, eax")
                        emit("    ret")
                    elif elem_tur in ("gerçek32", "gercek32"):
                        emit("    movd xmm0, edi")
                        emit("    xor  ecx, ecx")
                        emit(f".L_ick_loop_{elem_tag}:")
                        emit("    cmp  rcx, rdx")
                        emit(f"    jge  .L_ick_false_{elem_tag}")
                        emit("    movss xmm1, dword ptr [rsi + rcx*8]")
                        emit("    ucomiss xmm0, xmm1")
                        emit(f"    jp   .L_ick_next_{elem_tag}")
                        emit(f"    je   .L_ick_true_{elem_tag}")
                        emit(f".L_ick_next_{elem_tag}:")
                        emit("    inc  rcx")
                        emit(f"    jmp  .L_ick_loop_{elem_tag}")
                        emit(f".L_ick_true_{elem_tag}:")
                        emit("    mov  eax, 1")
                        emit("    ret")
                        emit(f".L_ick_false_{elem_tag}:")
                        emit("    xor  eax, eax")
                        emit("    ret")
                    elif elem_tur.startswith("belki "):
                        # rdi=w0, rsi=w1, rdx=veri_ptr, rcx=uzunluk
                        emit("    xor  r8d, r8d")
                        emit(f".L_ick_loop_{elem_tag}:")
                        emit("    cmp  r8, rcx")
                        emit(f"    jge  .L_ick_false_{elem_tag}")
                        emit("    mov  r9, r8")
                        emit("    shl  r9, 4")
                        emit("    cmp  qword ptr [rdx + r9 + 0], rdi")
                        emit(f"    jne  .L_ick_next_{elem_tag}")
                        emit("    test rdi, rdi")
                        emit(f"    jz   .L_ick_true_{elem_tag}")
                        emit("    cmp  qword ptr [rdx + r9 + 8], rsi")
                        emit(f"    je   .L_ick_true_{elem_tag}")
                        emit(f".L_ick_next_{elem_tag}:")
                        emit("    inc  r8")
                        emit(f"    jmp  .L_ick_loop_{elem_tag}")
                        emit(f".L_ick_true_{elem_tag}:")
                        emit("    mov  eax, 1")
                        emit("    ret")
                        emit(f".L_ick_false_{elem_tag}:")
                        emit("    xor  eax, eax")
                        emit("    ret")
                    else:
                        # 8-byte tam/dogal/mantik/karakter: rdi=val, rsi=veri_ptr, rdx=uzunluk
                        emit("    xor  ecx, ecx")
                        emit(f".L_ick_loop_{elem_tag}:")
                        emit("    cmp  rcx, rdx")
                        emit(f"    jge  .L_ick_false_{elem_tag}")
                        emit("    cmp  qword ptr [rsi + rcx*8], rdi")
                        emit(f"    je   .L_ick_true_{elem_tag}")
                        emit("    inc  rcx")
                        emit(f"    jmp  .L_ick_loop_{elem_tag}")
                        emit(f".L_ick_true_{elem_tag}:")
                        emit("    mov  eax, 1")
                        emit("    ret")
                        emit(f".L_ick_false_{elem_tag}:")
                        emit("    xor  eax, eax")
                        emit("    ret")

            elif m := re.match(r"^(\d+)\s+(.+)$", k):
                N = int(m.group(1))
                elem_tur = m.group(2).strip()
                elem_tag = tur_etiketi(elem_tur)
                elem_boy = self.tur_boyutu(elem_tur)

                # _p_arr_to_kesit_<N>_<elem_tag>(rdi=arr_ptr) -> (rax=veri, rdx=N)
                emit(f"_p_arr_to_kesit_{N}_{elem_tag}:")
                if N <= 0:
                    emit("    xor  eax, eax")
                    emit("    xor  edx, edx")
                    emit("    ret")
                else:
                    emit("    push rbp")
                    emit("    mov  rbp, rsp")
                    emit("    push r12")
                    emit("    push r13")
                    emit("    mov  r12, rdi")
                    emit(f"    mov  edi, {N * elem_boy}")
                    emit("    call _p_arena_alloc")
                    emit("    mov  r13, rax")
                    emit("    mov  rdi, rax")
                    emit("    mov  rsi, r12")
                    emit(f"    mov  edx, {N * elem_boy}")
                    emit("    call memcpy")
                    emit("    mov  rax, r13")
                    emit(f"    mov  edx, {N}")
                    emit("    pop  r13")
                    emit("    pop  r12")
                    emit("    pop  rbp")
                    emit("    ret")

        return satirlar

    # -------------------------------------------------------------------------
    # Ana Program Üretimi (uret)
    # -------------------------------------------------------------------------
    def uret(self, ast) -> str:
        self._on_inceleme(ast)

        # Bileşik tür ve ek yardımcıları üret
        bilesik_kod = self._bilesik_tur_yardimcilarini_uret()
        ek_kod = self._ek_yardimcilari_uret()

        # Kalıp metotları
        metot_kodlari = []
        for k_ad, kal in self.kaliplar.items():
            eski_mod = self._aktif_modul
            self._aktif_modul = self.kalip_modulleri.get(k_ad)
            for m in kal.metotlar:
                metot_kodlari.extend(self._metot_uret(k_ad, m))
                metot_kodlari.append("")
            self._aktif_modul = eski_mod

        # Kullanıcı işlevleri
        islev_kodlari = []
        for fn, mod in self.islevler:
            eski_mod = self._aktif_modul
            self._aktif_modul = mod
            islev_kodlari.extend(self._islev_uret(fn, mod))
            islev_kodlari.append("")
            self._aktif_modul = eski_mod

        # Modül başlatma işlevleri (topolojik sırada her biri bir kez)
        modul_init_kodlari = []
        for mod in self._yuklenen_moduller:
            eski_mod = self._aktif_modul
            self._aktif_modul = mod
            modul_init_kodlari.extend(self._modul_init_uret(mod))
            modul_init_kodlari.append("")
            self._aktif_modul = eski_mod

        # Ana program (main)
        self._aktif_modul = None
        main_kodlari = self._main_uret(ast)

        # Kaynak satırları ve dosya adı sabitleri (.rodata)
        rodata_satirlar = [
            "",
            ".section .rodata",
            "# [Petek x86-64] Program Metin Sabitleri ve Kaynak Satır Tablosu",
        ]
        for lbl, s, _blen in self.rodata_liste:
            kacis = self._asm_dizgi_kacis(s)
            rodata_satirlar.append(f"{lbl}:")
            rodata_satirlar.append(f'    .asciz "{kacis}"')
        if self.sozluk_desc_satirlar:
            rodata_satirlar.append("# [Petek x86-64] Sözlük Tür Tanımlayıcıları")
            rodata_satirlar.extend(self.sozluk_desc_satirlar)

        dosya_kacis = self._asm_dizgi_kacis(self.dosya_adi)
        rodata_satirlar.append(".LC_dosya_adi_str:")
        rodata_satirlar.append(f'    .asciz "{dosya_kacis}"')

        kaynak_satirlari = self.kaynak_kod.splitlines()
        for idx, ks in enumerate(kaynak_satirlari):
            rodata_satirlar.append(f".LC_src_line_{idx}:")
            kacis = self._asm_dizgi_kacis(ks, sifir="\\300\\200")  # bkz. _p_tuzak_yaz
            rodata_satirlar.append(f'    .asciz "{kacis}"')

        rodata_satirlar.append("    .align 8")
        rodata_satirlar.append("_p_dosya_adi:")
        rodata_satirlar.append("    .quad .LC_dosya_adi_str")
        rodata_satirlar.append("    .align 4")
        rodata_satirlar.append("_p_kaynak_satir_sayisi:")
        rodata_satirlar.append(f"    .long {len(kaynak_satirlari)}")
        rodata_satirlar.append("    .align 8")
        rodata_satirlar.append("_p_kaynak_satirlari:")
        if kaynak_satirlari:
            for idx in range(len(kaynak_satirlari)):
                rodata_satirlar.append(f"    .quad .LC_src_line_{idx}")
        else:
            rodata_satirlar.append("    .quad .LC_empty_str")

        # Küresel değişkenler (.bss)
        bss_satirlar = [
            "",
            ".section .bss",
            "# [Petek x86-64] Küresel Değişkenler",
        ]
        for ad, k_tur, _d, mk, _acik in self.kuresel_degiskenler:
            boy = max(8, self.tur_boyutu(k_tur))
            bss_satirlar.append("    .align 8")
            bss_satirlar.append(f"{self._sembol_asm_adi(ad, mk)}:")
            bss_satirlar.append(f"    .zero {boy}")

        # Tüm bölümleri birleştir
        parcalar = [
            ASM_CALISMA_ZAMANI_BASLIGI,
            "\n".join(rodata_satirlar),
            "\n".join(bss_satirlar),
            "",
            ".section .text",
            "# [Petek x86-64] Bileşik Tür Yardımcıları",
            "\n".join(bilesik_kod),
            "",
            "\n".join(ek_kod),
            "",
            "# [Petek x86-64] Kalıp Metotları",
            "\n".join(metot_kodlari),
            "",
            "# [Petek x86-64] Kullanıcı İşlevleri",
            "\n".join(islev_kodlari),
            "",
            "# [Petek x86-64] Modül Başlatma İşlevleri",
            "\n".join(modul_init_kodlari),
            "",
            "# [Petek x86-64] Ana Giriş Noktası (main)",
            "\n".join(main_kodlari),
            "",
            '.section .note.GNU-stack,"",@progbits',
            "",
        ]
        return "\n".join(parcalar)

    # -------------------------------------------------------------------------
    # Yığıt Çerçevesi ve İşlev / Metot / Main Üretimi
    # -------------------------------------------------------------------------
    def _alan_ayir(self, boyut: int) -> int:
        boyut = max(8, (boyut + 7) & ~7)
        self._yerel_ofset += boyut
        if self._yerel_ofset > getattr(self, "_max_yerel_ofset", 0):
            self._max_yerel_ofset = self._yerel_ofset
        return self._yerel_ofset

    def _fonksiyon_basla(self, etiket: str, donus_turu: str, aktif_kalip=None, global_mi=False) -> int:
        self._satirlar = []
        self._tuzak_bloklari = []
        self._yerel_ofset = 0
        self._max_yerel_ofset = 0
        self._yerel_harita = {}
        self._yerel_turler = {}
        self.isaretsel_degiskenler = set()
        self.dongu_yigiti = []
        self._raii_kapsamlar = []
        self._aktif_islev_donus_turu = kanonik_tur(donus_turu) if donus_turu else "yok"
        self._aktif_hata_epilog = (
            self._yeni_etiket("hata_epilog")
            if sonuc_turlerini_ayir(self._aktif_islev_donus_turu) is not None
            else None
        )
        self._aktif_kalip = aktif_kalip
        self._aktif_epilog = self._yeni_etiket("epilog")

        if global_mi:
            self._emit(f".globl {etiket}")
        self._emit(f"{etiket}:")
        self._emit("    push rbp")
        self._emit("    mov  rbp, rsp")
        placeholder_idx = len(self._satirlar)
        self._emit("    # FRAME_PLACEHOLDER")
        return placeholder_idx

    def _fonksiyon_bitir(self, placeholder_idx: int) -> list[str]:
        if self._aktif_hata_epilog is not None:
            self._emit(f"{self._aktif_epilog}:")
            self._emit("    # [Petek x86-64] PGÖ 0004 Donanım Hata Kanalı: Tamam (CF=0)")
            self._emit("    clc")
            self._emit("    mov  rsp, rbp")
            self._emit("    pop  rbp")
            self._emit("    ret")
            self._emit(f"{self._aktif_hata_epilog}:")
            self._emit("    # [Petek x86-64] PGÖ 0004 Donanım Hata Kanalı: Hata (CF=1)")
            self._emit("    stc")
            self._emit("    mov  rsp, rbp")
            self._emit("    pop  rbp")
            self._emit("    ret")
        else:
            self._emit(f"{self._aktif_epilog}:")
            self._emit("    mov  rsp, rbp")
            self._emit("    pop  rbp")
            self._emit("    ret")

        # Soğuk tuzak blokları (sıcak akışta fazladan dallanma bırakmaz)
        if self._tuzak_bloklari:
            for tb in self._tuzak_bloklari:
                self._emit(tb)

        cerceve = ((self._max_yerel_ofset + 15) // 16) * 16
        if cerceve > 0:
            self._satirlar[placeholder_idx] = f"    sub  rsp, {cerceve}"
        else:
            self._satirlar[placeholder_idx] = "    # (yığıt çerçevesi yok)"

        sonuc = self._satirlar
        self._satirlar = []
        self._tuzak_bloklari = []
        self._aktif_kalip = None
        return sonuc

    def _tuzak_ekle(self, satirlar_listesi: list[str]):
        self._tuzak_bloklari.extend(satirlar_listesi)

    def _parametre_kelime_sayisi(self, tur_str: str, is_dbt: bool, is_deg: bool) -> int:
        if is_deg or is_dbt:
            return 1
        if ikili_yazmac_turu_mu(tur_str):
            return 2
        return 1

    def _gelen_parametreleri_yerlestir(self, param_listesi: list[tuple[str, str, bool, bool]]):
        """
        SysV/Petek çağrı kuralına göre gelen kelimeleri (rdi..r9, [rbp+16]...) yerel yuvalara yazar.
        param_listesi: [(ad, tur_str, is_dbt, is_deg), ...]
        """
        kelime_idx = 0
        for p_ad, p_tur, is_dbt, is_deg in param_listesi:
            if is_deg or is_dbt or p_tur == "Bölge":
                off = self._alan_ayir(8)
                self._yerel_harita[p_ad] = off
                self._yerel_turler[p_ad] = p_tur
                self.isaretsel_degiskenler.add(p_ad)
                self._gelen_kelimeyi_yaz(kelime_idx, off)
                kelime_idx += 1
            elif ikili_yazmac_turu_mu(p_tur):
                off = self._alan_ayir(16)
                self._yerel_harita[p_ad] = off
                self._yerel_turler[p_ad] = p_tur
                self._gelen_kelimeyi_yaz(kelime_idx, off)
                self._gelen_kelimeyi_yaz(kelime_idx + 1, off - 8)
                kelime_idx += 2
            else:
                off = self._alan_ayir(8)
                self._yerel_harita[p_ad] = off
                self._yerel_turler[p_ad] = p_tur
                self._gelen_kelimeyi_yaz(kelime_idx, off)
                kelime_idx += 1

    def _gelen_kelimeyi_yaz(self, kelime_idx: int, rbp_off: int):
        if kelime_idx < 6:
            reg = ARG_REGS[kelime_idx]
            self._emit(f"    mov  qword ptr [rbp - {rbp_off}], {reg}")
        else:
            stack_off = 16 + (kelime_idx - 6) * 8
            self._emit(f"    mov  rax, qword ptr [rbp + {stack_off}]")
            self._emit(f"    mov  qword ptr [rbp - {rbp_off}], rax")

    def _varsayilan_donus_uret(self, donus_tur: str):
        k = kanonik_tur(donus_tur)
        if k in ("", "yok", "boş", "bos", "void"):
            return
        if k.startswith("belki "):
            self._emit("    xor  eax, eax")
            self._emit("    xor  edx, edx")
        elif k == "metin":
            self._emit("    lea  rax, [rip + .LC_empty_str]")
            self._emit("    xor  edx, edx")
        elif k.startswith("kesit "):
            self._emit("    xor  eax, eax")
            self._emit("    xor  edx, edx")
        elif sonuc_turlerini_ayir(k) is not None:
            _, _, _, _, toplam = self.sonuc_duzen_bilgisi(k)
            self._emit(f"    mov  edi, {toplam}")
            self._emit("    call _p_arena_alloc")
            off_p = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_p}], rax")
            self._emit("    mov  rdi, rax")
            self._emit("    xor  esi, esi")
            self._emit(f"    mov  edx, {toplam}")
            self._emit("    call memset")
            self._emit(f"    mov  rax, qword ptr [rbp - {off_p}]")
        elif bilesik_bellek_turu_mu(k, self.kaliplar):
            boy = self.tur_boyutu(k)
            self._emit(f"    mov  edi, {boy}")
            self._emit("    call _p_arena_alloc")
            off_p = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_p}], rax")
            self._emit("    mov  rdi, rax")
            self._emit("    xor  esi, esi")
            self._emit(f"    mov  edx, {boy}")
            self._emit("    call memset")
            self._emit(f"    mov  rax, qword ptr [rbp - {off_p}]")
        else:
            self._emit("    xor  eax, eax")

    def _metot_uret(self, kalip_ad: str, metot) -> list[str]:
        c_kad = asm_ad_parcasi(kalip_ad)
        p_mad = asm_ad_parcasi(metot.ad)
        donus_tur = self._islev_donus_turu(metot)
        etiket = f"_p_kalip_{c_kad}_{p_mad}"
        ph = self._fonksiyon_basla(etiket, donus_tur, aktif_kalip=kalip_ad)

        p_degisir = getattr(metot, "parametre_degisir", {}) or {}
        param_listesi = [("bu", kalip_ad, True, True)]
        for p_ad in metot.parametreler:
            if p_ad in ("bu", "kendisi"):
                continue
            tur_str = self._islev_param_turu(metot, p_ad)
            is_deg = bool(p_degisir.get(p_ad, False))
            is_dbt = dbt_mi_tur(tur_str, self.kaliplar)
            param_listesi.append((p_ad, tur_str, is_dbt, is_deg))

        self._gelen_parametreleri_yerlestir(param_listesi)
        # 'kendisi' de 'bu' ile aynı yuvayı paylaşır
        self._yerel_harita["kendisi"] = self._yerel_harita["bu"]
        self._yerel_turler["kendisi"] = kalip_ad
        self.isaretsel_degiskenler.add("kendisi")

        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        for d in metot.govde:
            self._deyim_uret(d, kuresel_mi=False)
        metot_cerceve = self._raii_kapsamlar.pop()
        if not metot.govde or not isinstance(metot.govde[-1], (DondurDugumu, HataDondurDugumu)):
            self._raii_temizlik_uret(metot_cerceve["ogeler"])

        if donus_tur not in ("", "yok", "boş", "bos", "void") and (
            not metot.govde or not isinstance(metot.govde[-1], (DondurDugumu, HataDondurDugumu))
        ):
            self._varsayilan_donus_uret(donus_tur)

        return self._fonksiyon_bitir(ph)

    def _islev_uret(self, islev, mod=None) -> list[str]:
        mk = mod.kimlik if mod is not None else None
        donus_tur, params, _, etiket = self.islev_imzalari[(mk, islev.ad)]
        ph = self._fonksiyon_basla(etiket, donus_tur)
        self._gelen_parametreleri_yerlestir(params)

        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        for d in islev.govde:
            self._deyim_uret(d, kuresel_mi=False)
        islev_cerceve = self._raii_kapsamlar.pop()
        if not islev.govde or not isinstance(islev.govde[-1], (DondurDugumu, HataDondurDugumu)):
            self._raii_temizlik_uret(islev_cerceve["ogeler"])

        if donus_tur not in ("", "yok", "boş", "bos", "void") and (
            not islev.govde or not isinstance(islev.govde[-1], (DondurDugumu, HataDondurDugumu))
        ):
            self._varsayilan_donus_uret(donus_tur)

        return self._fonksiyon_bitir(ph)

    def _modul_init_uret(self, mod) -> list[str]:
        etiket = f"pm_{asm_ad_parcasi(mod.kimlik)}__init"
        ph = self._fonksiyon_basla(etiket, "yok")
        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        deyimler = mod.ast.deyimler if isinstance(mod.ast, ProgramDugumu) else [mod.ast]
        for d in deyimler:
            if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                continue
            self._deyim_uret(d, kuresel_mi=True)
        cerceve = self._raii_kapsamlar.pop()
        self._raii_temizlik_uret(cerceve["ogeler"])
        return self._fonksiyon_bitir(ph)

    def _main_uret(self, ast) -> list[str]:
        ph = self._fonksiyon_basla("main", "tam32", global_mi=True)
        self._emit("    lea  rdi, [rip + _p_arena_free_all]")
        self._emit("    call atexit")
        for mod in self._yuklenen_moduller:
            self._emit(f"    call pm_{asm_ad_parcasi(mod.kimlik)}__init")

        self._raii_kapsamlar.append({"tur": "islev", "ogeler": []})
        deyimler = ast.deyimler if isinstance(ast, ProgramDugumu) else [ast]
        for d in deyimler:
            if isinstance(d, (IslevTanimDugumu, KalipTanimDugumu, KullanDugumu)):
                continue
            self._deyim_uret(d, kuresel_mi=True)
        ana_cerceve = self._raii_kapsamlar.pop()
        self._raii_temizlik_uret(ana_cerceve["ogeler"])

        self._emit("    xor  eax, eax")
        return self._fonksiyon_bitir(ph)

    # -------------------------------------------------------------------------
    # Düşük Düzey Değer, Bellek ve Dönüşüm Yardımcıları
    # -------------------------------------------------------------------------
    def _etkin_tur(self, dugum) -> str:
        if dugum is None:
            return "tam64"
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        ortuk = getattr(dugum, "ortuk_donusum", None)
        if ortuk:
            return kanonik_tur(ortuk)
        st = getattr(dugum, "statik_tur", None)
        if st:
            return kanonik_tur(st)
        return "tam64"

    def _ham_tur(self, dugum) -> str:
        if dugum is None:
            return "tam64"
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger
        st = getattr(dugum, "statik_tur", None)
        return kanonik_tur(st) if st else "tam64"

    def _yukle_imm64(self, reg: str, val: int):
        u = val & 0xFFFFFFFFFFFFFFFF
        if u == 0 and reg in ("rax", "rbx", "rcx", "rdx", "rsi", "rdi"):
            r32 = "e" + reg[1:]
            self._emit(f"    xor  {r32}, {r32}")
        elif -2147483648 <= val <= 2147483647:
            self._emit(f"    mov  {reg}, {val}")
        else:
            self._emit(f"    mov  {reg}, 0x{u:x}")

    def _yukle_adresten(self, tur_str: str):
        """rax içindeki bellek adresinden tur_str değerini rax / (rax, rdx) içine yükler."""
        k = kanonik_tur(tur_str)
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            # Bileşik değerler zaten adresle (rax = T*) taşınır
            return
        if ikili_yazmac_turu_mu(k):
            self._emit("    mov  rdx, qword ptr [rax + 8]")
            self._emit("    mov  rax, qword ptr [rax + 0]")
        else:
            self._emit("    mov  rax, qword ptr [rax]")

    def _kaydet_adrese(self, dst_ptr_slot: int, tur_str: str):
        """
        rax / (rax, rdx) içindeki değeri [rbp - dst_ptr_slot] yuvasındaki hedef adrese yazar.
        """
        k = kanonik_tur(tur_str)
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            boy = self.tur_boyutu(k)
            self._emit(f"    mov  rdi, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  rsi, rax")
            if boy == 8:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
            elif boy == 16:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  r8, qword ptr [rsi + 8]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
                self._emit("    mov  qword ptr [rdi + 8], r8")
            elif boy == 24:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  r8, qword ptr [rsi + 8]")
                self._emit("    mov  r9, qword ptr [rsi + 16]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
                self._emit("    mov  qword ptr [rdi + 8], r8")
                self._emit("    mov  qword ptr [rdi + 16], r9")
            else:
                self._emit(f"    mov  edx, {boy}")
                self._emit("    call memmove")
        elif ikili_yazmac_turu_mu(k):
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  qword ptr [rcx + 0], rax")
            self._emit("    mov  qword ptr [rcx + 8], rdx")
        else:
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  qword ptr [rcx], rax")

    def _yukle_sikisik_adresten(self, tur_str: str):
        """Sıkışık kalıp alanını [rax] adresinden gerçek bayt genişliğiyle (1B/2B/4B/8B) yükler."""
        k = kanonik_tur(tur_str)
        if m_arr := re.match(r"^(\d+)\s+(.+)$", k):
            n = int(m_arr.group(1))
            el_tur = kanonik_tur(m_arr.group(2).strip())
            el_pboy, _ = tur_bayt_boyutu_ve_hizalamasi(el_tur, kaliplar=self.kaliplar)
            el_uboy = self.tur_boyutu(el_tur)
            eski_of = self._yerel_ofset
            t_src = self._alan_ayir(8)
            t_dst = self._alan_ayir(8)
            t_i = self._alan_ayir(8)
            t_el_dst = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_src}], rax")
            self._emit(f"    mov  edi, {max(8, n * el_uboy)}")
            self._emit("    call _p_arena_alloc")
            self._emit(f"    mov  qword ptr [rbp - {t_dst}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_i}], 0")
            lbl_lp = self._yeni_etiket("unpk_lp")
            lbl_dn = self._yeni_etiket("unpk_dn")
            self._emit(f"{lbl_lp}:")
            self._emit(f"    mov  rcx, qword ptr [rbp - {t_i}]")
            self._emit(f"    cmp  rcx, {n}")
            self._emit(f"    jge  {lbl_dn}")
            self._emit(f"    imul rax, rcx, {el_pboy}")
            self._emit(f"    add  rax, qword ptr [rbp - {t_src}]")
            self._yukle_sikisik_adresten(el_tur)
            self._emit(f"    mov  rcx, qword ptr [rbp - {t_i}]")
            self._emit(f"    imul r10, rcx, {el_uboy}")
            self._emit(f"    add  r10, qword ptr [rbp - {t_dst}]")
            self._emit(f"    mov  qword ptr [rbp - {t_el_dst}], r10")
            self._kaydet_adrese(t_el_dst, el_tur)
            self._emit(f"    inc  qword ptr [rbp - {t_i}]")
            self._emit(f"    jmp  {lbl_lp}")
            self._emit(f"{lbl_dn}:")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_dst}]")
            self._yerel_ofset = eski_of
            return
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            return
        if ikili_yazmac_turu_mu(k):
            self._emit("    mov  rdx, qword ptr [rax + 8]")
            self._emit("    mov  rax, qword ptr [rax + 0]")
        elif k == "tam8":
            self._emit("    movsx rax, byte ptr [rax]")
        elif k in ("doğal8", "bayt", "mantık"):
            self._emit("    movzx eax, byte ptr [rax]")
        elif k == "tam16":
            self._emit("    movsx rax, word ptr [rax]")
        elif k == "doğal16":
            self._emit("    movzx eax, word ptr [rax]")
        elif k == "tam32":
            self._emit("    movsxd rax, dword ptr [rax]")
        elif k in ("doğal32", "karakter", "gerçek32"):
            self._emit("    mov  eax, dword ptr [rax]")
        else:
            self._emit("    mov  rax, qword ptr [rax]")

    def _kaydet_sikisik_adrese(self, dst_ptr_slot: int, tur_str: str):
        """rax / (rax, rdx) değerini [rbp - dst_ptr_slot] sıkışık kalıp adresine gerçek bayt genişliğiyle yazar."""
        k = kanonik_tur(tur_str)
        if m_arr := re.match(r"^(\d+)\s+(.+)$", k):
            n = int(m_arr.group(1))
            el_tur = kanonik_tur(m_arr.group(2).strip())
            el_pboy, _ = tur_bayt_boyutu_ve_hizalamasi(el_tur, kaliplar=self.kaliplar)
            el_uboy = self.tur_boyutu(el_tur)
            eski_of = self._yerel_ofset
            t_src = self._alan_ayir(8)
            t_i = self._alan_ayir(8)
            t_el_dst = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_src}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_i}], 0")
            lbl_lp = self._yeni_etiket("pk_lp")
            lbl_dn = self._yeni_etiket("pk_dn")
            self._emit(f"{lbl_lp}:")
            self._emit(f"    mov  rcx, qword ptr [rbp - {t_i}]")
            self._emit(f"    cmp  rcx, {n}")
            self._emit(f"    jge  {lbl_dn}")
            self._emit(f"    imul rax, rcx, {el_uboy}")
            self._emit(f"    add  rax, qword ptr [rbp - {t_src}]")
            self._yukle_adresten(el_tur)
            self._emit(f"    mov  rcx, qword ptr [rbp - {t_i}]")
            self._emit(f"    imul r10, rcx, {el_pboy}")
            self._emit(f"    add  r10, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit(f"    mov  qword ptr [rbp - {t_el_dst}], r10")
            self._kaydet_sikisik_adrese(t_el_dst, el_tur)
            self._emit(f"    inc  qword ptr [rbp - {t_i}]")
            self._emit(f"    jmp  {lbl_lp}")
            self._emit(f"{lbl_dn}:")
            self._yerel_ofset = eski_of
            return
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            boy = self.tur_boyutu(k)
            self._emit(f"    mov  rdi, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  rsi, rax")
            self._emit(f"    mov  edx, {boy}")
            self._emit("    call memmove")
        elif ikili_yazmac_turu_mu(k):
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  qword ptr [rcx + 0], rax")
            self._emit("    mov  qword ptr [rcx + 8], rdx")
        elif k in ("tam8", "doğal8", "bayt", "mantık"):
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  byte ptr [rcx], al")
        elif k in ("tam16", "doğal16"):
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  word ptr [rcx], ax")
        elif k in ("tam32", "doğal32", "karakter", "gerçek32"):
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  dword ptr [rcx], eax")
        else:
            self._emit(f"    mov  rcx, qword ptr [rbp - {dst_ptr_slot}]")
            self._emit("    mov  qword ptr [rcx], rax")

    def _kaydet_yerel(self, slot_off: int, tur_str: str):
        """rax / (rax, rdx) değerini doğrudan [rbp - slot_off] yerel yuvasına yazar."""
        k = kanonik_tur(tur_str)
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            boy = self.tur_boyutu(k)
            self._emit(f"    lea  rdi, [rbp - {slot_off}]")
            self._emit("    mov  rsi, rax")
            if boy == 8:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
            elif boy == 16:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  r8, qword ptr [rsi + 8]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
                self._emit("    mov  qword ptr [rdi + 8], r8")
            elif boy == 24:
                self._emit("    mov  rcx, qword ptr [rsi + 0]")
                self._emit("    mov  r8, qword ptr [rsi + 8]")
                self._emit("    mov  r9, qword ptr [rsi + 16]")
                self._emit("    mov  qword ptr [rdi + 0], rcx")
                self._emit("    mov  qword ptr [rdi + 8], r8")
                self._emit("    mov  qword ptr [rdi + 16], r9")
            else:
                self._emit(f"    mov  edx, {boy}")
                self._emit("    call memmove")
        elif ikili_yazmac_turu_mu(k):
            self._emit(f"    mov  qword ptr [rbp - {slot_off}], rax")
            self._emit(f"    mov  qword ptr [rbp - {slot_off - 8}], rdx")
        else:
            self._emit(f"    mov  qword ptr [rbp - {slot_off}], rax")

    def _yukle_yerel(self, slot_off: int, tur_str: str):
        k = kanonik_tur(tur_str)
        if bilesik_bellek_turu_mu(k, self.kaliplar):
            self._emit(f"    lea  rax, [rbp - {slot_off}]")
        elif ikili_yazmac_turu_mu(k):
            self._emit(f"    mov  rax, qword ptr [rbp - {slot_off}]")
            self._emit(f"    mov  rdx, qword ptr [rbp - {slot_off - 8}]")
        else:
            self._emit(f"    mov  rax, qword ptr [rbp - {slot_off}]")

    def _normalizasyon_uret(self, tur_str: str):
        """rax içindeki tamsayıyı hedef türün bit genişliğine göre işaret/sıfır genişletir."""
        k = kanonik_tur(tur_str)
        if k == "tam8":
            self._emit("    movsx rax, al")
        elif k == "tam16":
            self._emit("    movsx rax, ax")
        elif k == "tam32":
            self._emit("    movsxd rax, eax")
        elif k in ("doğal8", "bayt"):
            self._emit("    movzx eax, al")
        elif k == "doğal16":
            self._emit("    movzx eax, ax")
        elif k == "doğal32":
            self._emit("    mov  eax, eax")

    def _int_to_f64_uret(self, kaynak_tur: str):
        """rax içindeki tamsayıyı xmm0'a double olarak çevirir ve rax'e bitlerini yazar."""
        k = kanonik_tur(kaynak_tur)
        if k in ("doğal64", "doğal", "boyut"):
            lbl_hi = self._yeni_etiket("u2d_hi")
            lbl_ok = self._yeni_etiket("u2d_ok")
            self._emit("    test rax, rax")
            self._emit(f"    js   {lbl_hi}")
            self._emit("    cvtsi2sd xmm0, rax")
            self._emit(f"    jmp  {lbl_ok}")
            self._emit(f"{lbl_hi}:")
            self._emit("    mov  rcx, rax")
            self._emit("    shr  rax, 1")
            self._emit("    and  ecx, 1")
            self._emit("    or   rax, rcx")
            self._emit("    cvtsi2sd xmm0, rax")
            self._emit("    addsd xmm0, xmm0")
            self._emit(f"{lbl_ok}:")
            self._emit("    movq rax, xmm0")
        else:
            self._emit("    cvtsi2sd xmm0, rax")
            self._emit("    movq rax, xmm0")

    def _sonuc_alani_yukle(self, ptr_slot: int, ofset: int, tur_str: str, kopyala_dbt: bool = False):
        """[rbp - ptr_slot] içindeki Sonuç* kutusunun ofset baytındaki değeri rax / (rax, rdx) içine yükler."""
        self._emit(f"    mov  rax, qword ptr [rbp - {ptr_slot}]")
        if bilesik_bellek_turu_mu(tur_str, self.kaliplar):
            if kopyala_dbt:
                self._emit(f"    lea  rdi, [rax + {ofset}]")
                self._emit(f"    call _p_kopya_{tur_etiketi(tur_str)}")
            else:
                self._emit(f"    lea  rax, [rax + {ofset}]")
        elif ikili_yazmac_turu_mu(tur_str):
            self._emit(f"    mov  rdx, qword ptr [rax + {ofset + 8}]")
            self._emit(f"    mov  rax, qword ptr [rax + {ofset}]")
        else:
            self._emit(f"    mov  rax, qword ptr [rax + {ofset}]")

    def _sonuc_kutu_olustur(self, sonuc_tur: str, basarili: bool):
        """
        rax / (rax, rdx) içindeki değerden arena üzerinde Sonuç[T, H] kutusu oluşturur
        ve 64-bit kutu işaretçisini rax içine bırakır.
        """
        t_tur, h_tur, t_boy, _h_boy, toplam = self.sonuc_duzen_bilgisi(sonuc_tur)
        ic_tur = t_tur if basarili else h_tur
        ic_ofset = 8 if basarili else (8 + t_boy)
        eski_of = self._yerel_ofset
        if ikili_yazmac_turu_mu(ic_tur):
            t_v0 = self._alan_ayir(8)
            t_v1 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_v0}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_v1}], rdx")
        else:
            t_v0 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_v0}], rax")
            t_v1 = None
        self._emit(f"    mov  edi, {toplam}")
        self._emit("    call _p_arena_alloc")
        t_box = self._alan_ayir(8)
        self._emit(f"    mov  qword ptr [rbp - {t_box}], rax")
        self._emit("    mov  rdi, rax")
        self._emit("    xor  esi, esi")
        self._emit(f"    mov  edx, {toplam}")
        self._emit("    call memset")
        self._emit(f"    mov  r10, qword ptr [rbp - {t_box}]")
        self._emit(f"    mov  qword ptr [r10 + 0], {1 if basarili else 0}")
        t_dst = self._alan_ayir(8)
        self._emit(f"    lea  r11, [r10 + {ic_ofset}]")
        self._emit(f"    mov  qword ptr [rbp - {t_dst}], r11")
        if bilesik_bellek_turu_mu(ic_tur, self.kaliplar):
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_v0}]")
            self._emit(f"    call _p_kopya_{tur_etiketi(ic_tur)}")
            self._kaydet_adrese(t_dst, ic_tur)
        elif ikili_yazmac_turu_mu(ic_tur):
            self._emit(f"    mov  rax, qword ptr [rbp - {t_v0}]")
            self._emit(f"    mov  rdx, qword ptr [rbp - {t_v1}]")
            self._kaydet_adrese(t_dst, ic_tur)
        else:
            self._emit(f"    mov  rax, qword ptr [rbp - {t_v0}]")
            self._kaydet_adrese(t_dst, ic_tur)
        self._emit(f"    mov  rax, qword ptr [rbp - {t_box}]")
        self._yerel_ofset = eski_of

    def _deger_donustur_ortuk(self, kaynak_tur: str, hedef_tur: str):
        """
        rax / (rax, rdx) içindeki değeri kaynak_tur'dan hedef_tur'a örtük olarak dönüştürür.
        """
        ks = kanonik_tur(kaynak_tur)
        kh = kanonik_tur(hedef_tur)
        if not kh or kh in ("yok", "herhangi", "hata") or ks == kh:
            return

        # T / Sonuç[T1, H1] -> Sonuç[T2, H2]
        if sonuc_h := sonuc_turlerini_ayir(kh):
            ht, hh = sonuc_h
            if sonuc_s := sonuc_turlerini_ayir(ks):
                kt, kh_src = sonuc_s
                if kt == ht and kh_src == hh:
                    return
                _, _, src_t_boy, _, _ = self.sonuc_duzen_bilgisi(ks)
                eski_of = self._yerel_ofset
                t_src = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_src}], rax")
                lbl_hata = self._yeni_etiket("sonuc_conv_hata")
                lbl_son = self._yeni_etiket("sonuc_conv_son")
                self._emit("    cmp  qword ptr [rax + 0], 0")
                self._emit(f"    je   {lbl_hata}")
                self._sonuc_alani_yukle(t_src, 8, kt, kopyala_dbt=False)
                if kt != ht:
                    self._deger_donustur_ortuk(kt, ht)
                self._sonuc_kutu_olustur(kh, basarili=True)
                self._emit(f"    jmp  {lbl_son}")
                self._emit(f"{lbl_hata}:")
                self._sonuc_alani_yukle(t_src, 8 + src_t_boy, kh_src, kopyala_dbt=False)
                if kh_src != hh:
                    self._deger_donustur_ortuk(kh_src, hh)
                self._sonuc_kutu_olustur(kh, basarili=False)
                self._emit(f"{lbl_son}:")
                self._yerel_ofset = eski_of
                return
            if ks != ht:
                self._deger_donustur_ortuk(ks, ht)
            self._sonuc_kutu_olustur(kh, basarili=True)
            return

        # T -> belki T
        if kh.startswith("belki "):
            alt = kh[6:].strip()
            if ks in ("boş", "bos", "yok"):
                self._emit("    xor  eax, eax")
                self._emit("    xor  edx, edx")
                return
            if ks.startswith("belki "):
                return
            if ks != alt:
                self._deger_donustur_ortuk(ks, alt)
            if alt == "metin":
                # metin zaten (veri_ptr != 0, uzunluk) -> belki metin ile özdeş!
                return
            if ikili_yazmac_turu_mu(alt):
                eski_of = self._yerel_ofset
                t0 = self._alan_ayir(8)
                t1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t1}], rdx")
                self._emit("    mov  edi, 16")
                self._emit("    call _p_arena_alloc")
                self._emit(f"    mov  rcx, qword ptr [rbp - {t0}]")
                self._emit(f"    mov  r8, qword ptr [rbp - {t1}]")
                self._emit("    mov  qword ptr [rax + 0], rcx")
                self._emit("    mov  qword ptr [rax + 8], r8")
                self._emit("    mov  rdx, rax")
                self._emit("    mov  eax, 1")
                self._yerel_ofset = eski_of
                return
            if bilesik_bellek_turu_mu(alt, self.kaliplar) or sonuc_turlerini_ayir(alt) is not None:
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_kopya_{tur_etiketi(alt)}")
            self._emit("    mov  rdx, rax")
            self._emit("    mov  eax, 1")
            return

        # T dizisi / N T -> kesit T
        if kh.startswith("kesit "):
            elem_tur = kh[6:].strip()
            elem_tag = tur_etiketi(elem_tur)
            if ks.startswith("kesit "):
                return
            if dizi_turu_mu(ks):
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_dizi_to_kesit_{elem_tag}")
                return
            if m := re.match(r"^(\d+)\s+(.+)$", ks):
                N = int(m.group(1))
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_arr_to_kesit_{N}_{elem_tag}")
                return
            return

        # gerçek64 hedefi
        if kh in ("gerçek64", "gerçek", "gercek64", "gercek"):
            if ks in ("gerçek64", "gerçek", "gercek64", "gercek"):
                return
            if ks in ("gerçek32", "gercek32"):
                self._emit("    movd xmm0, eax")
                self._emit("    cvtss2sd xmm0, xmm0")
                self._emit("    movq rax, xmm0")
                return
            self._int_to_f64_uret(ks)
            return

        # gerçek32 hedefi
        if kh in ("gerçek32", "gercek32"):
            if ks in ("gerçek32", "gercek32"):
                return
            if ks in ("gerçek64", "gerçek", "gercek64", "gercek"):
                self._emit("    movq xmm0, rax")
                self._emit("    cvtsd2ss xmm0, xmm0")
                self._emit("    movd eax, xmm0")
                return
            self._int_to_f64_uret(ks)
            self._emit("    cvtsd2ss xmm0, xmm0")
            self._emit("    movd eax, xmm0")
            return

        # Tamsayı genişletme/daraltma (işaret/sıfır uzatma zaten 64-bit)
        if kh in ISARETLI_TAM_TURLER or kh in DOGAL_TAM_TURLER:
            self._normalizasyon_uret(kh)
            return

    # -------------------------------------------------------------------------
    # Sol-Değer (Adres) Üretimi (_ref_uret) — 0-Tabanlı cmovs+cmp+jae Denetimli
    # -------------------------------------------------------------------------
    def _ref_uret(self, dugum, is_write=False, konum_dugumu=None):
        """Sol-değerin veya alıcının bellek adresini (T*) rax yazmacına yükler."""
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger

        if isinstance(dugum, DegiskenDugumu):
            ad = dugum.ad
            if ad in ("bu", "kendisi") and "bu" in self._yerel_harita:
                self._emit(f"    mov  rax, qword ptr [rbp - {self._yerel_harita['bu']}]")
                return
            if ad in self._yerel_harita:
                off = self._yerel_harita[ad]
                if ad in self.isaretsel_degiskenler:
                    self._emit(f"    mov  rax, qword ptr [rbp - {off}]")
                else:
                    self._emit(f"    lea  rax, [rbp - {off}]")
                return
            self._emit(f"    lea  rax, [rip + {self._degisken_asm_adi(ad)}]")
            return

        if isinstance(dugum, NitelikErisimDugumu):
            mu = self._modul_uye_bilgisi(dugum)
            if mu is not None:
                self._emit(f"    lea  rax, [rip + {self._sembol_asm_adi(mu[1], mu[0].kimlik)}]")
                return
            obj_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            if isinstance(dugum.hedef, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.hedef, "ortuk_donusum", None):
                self._ref_uret(dugum.hedef, is_write=is_write)
            else:
                self._ifade_uret(dugum.hedef)
            ofset, _ = self.kalip_alan_bilgisi(obj_tur, dugum.nitelik)
            if ofset > 0:
                self._emit(f"    add  rax, {ofset}")
            return

        if isinstance(dugum, IndeksErisimDugumu):
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            kd = konum_dugumu or dugum
            sat = getattr(kd, "satir", getattr(dugum, "satir", 0))
            sut = getattr(kd, "sutun", getattr(dugum, "sutun", 0))
            wr_kod = 1 if is_write else 0
            uzaklik_mi = bool(getattr(dugum, "uzaklik_mi", False))

            if sozluk_turlerini_ayir(h_tur) is not None:
                k_tur, _v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(h_tur)
                k_tag = tur_etiketi(k_tur)
                eski_of = self._yerel_ofset
                if isinstance(dugum.hedef, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.hedef, "ortuk_donusum", None):
                    self._ref_uret(dugum.hedef, is_write=is_write)
                else:
                    self._ifade_uret(dugum.hedef)
                t_soz = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_soz}], rax")
                self._ifade_uret(dugum.indeks, beklenen_tur=k_tur)
                t_k0 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_k0}], rax")
                if key_is_str:
                    t_k1 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_k1}], rdx")
                    self._emit("    mov  rcx, rdx")
                else:
                    t_k1 = None
                    self._emit("    xor  ecx, ecx")
                self._emit("    mov  rdx, rax")
                self._emit(f"    mov  rdi, qword ptr [rbp - {t_soz}]")
                self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
                self._emit("    call _p_sozluk_bul_val_ptr")
                tuzak_lbl = self._yeni_etiket("soz_anahtar_yok")
                self._emit("    test rax, rax")
                self._emit(f"    jz   {tuzak_lbl}")
                if key_is_str:
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        f"    mov  rdi, qword ptr [rbp - {t_k0}]",
                        f"    mov  rsi, qword ptr [rbp - {t_k1}]",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        "    call _p_tuzak_anahtar_yok",
                    ])
                else:
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        f"    mov  rdi, qword ptr [rbp - {t_k0}]",
                        f"    call _p_metin_{k_tag}",
                        "    mov  rdi, rax",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        "    call _p_tuzak_anahtar_yok",
                    ])
                self._yerel_ofset = eski_of
                return

            def _olcekle_rcx(boy: int):
                if boy == 1:
                    pass
                elif boy == 2:
                    self._emit("    shl  rcx, 1")
                elif boy == 4:
                    self._emit("    shl  rcx, 2")
                elif boy == 8:
                    self._emit("    shl  rcx, 3")
                elif boy == 16:
                    self._emit("    shl  rcx, 4")
                else:
                    self._emit(f"    imul rcx, rcx, {boy}")

            # D4: Önce hedef, sonra indeks
            eski_of = self._yerel_ofset
            if h_tur.startswith("kesit "):
                elem_tur = h_tur[6:].strip()
                elem_boy = self.tur_boyutu(elem_tur)
                self._ifade_uret(dugum.hedef)
                t_ptr = self._alan_ayir(8)
                t_len = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t_len}], rdx")
                self._ifade_uret(dugum.indeks)
                self._emit("    mov  rcx, rax")
                self._emit(f"    mov  rdx, qword ptr [rbp - {t_len}]")
                if uzaklik_mi:
                    tuzak_lbl = self._yeni_etiket("uzk_tuzak")
                    self._emit("    # [Petek x86-64] 0-tabanlı donanım uzaklığı tek-dallanma denetimi (cmp + jae)")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, rcx",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        "    call _p_tuzak_uzaklik",
                    ])
                else:
                    self._emit("    mov  r8, rax")
                    tuzak_lbl = self._yeni_etiket("idx_tuzak")
                    self._emit("    # [Petek x86-64] 0-tabanlı tek-dallanma sınır denetimi (cmovs + cmp + jae)")
                    self._emit("    lea  rax, [rcx + rdx]")
                    self._emit("    test rcx, rcx")
                    self._emit("    cmovs rcx, rax")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, r8",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        f"    mov  r8d, {wr_kod}",
                        "    call _p_tuzak_indeks_ortak",
                    ])
                _olcekle_rcx(elem_boy)
                self._emit(f"    mov  rax, qword ptr [rbp - {t_ptr}]")
                self._emit("    add  rax, rcx")
                self._yerel_ofset = eski_of
                return

            if dizi_turu_mu(h_tur):
                elem_tur = h_tur[:-7].strip()
                elem_boy = self.tur_boyutu(elem_tur)
                if isinstance(dugum.hedef, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.hedef, "ortuk_donusum", None):
                    self._ref_uret(dugum.hedef, is_write=False)
                else:
                    self._ifade_uret(dugum.hedef)
                t_base = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_base}], rax")
                self._ifade_uret(dugum.indeks)
                self._emit("    mov  rcx, rax")
                self._emit(f"    mov  r9, qword ptr [rbp - {t_base}]")
                self._emit("    mov  rdx, qword ptr [r9 + 8]")
                if uzaklik_mi:
                    tuzak_lbl = self._yeni_etiket("uzk_tuzak")
                    self._emit("    # [Petek x86-64] 0-tabanlı donanım uzaklığı tek-dallanma denetimi (cmp + jae)")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, rcx",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        "    call _p_tuzak_uzaklik",
                    ])
                else:
                    self._emit("    mov  r8, rax")
                    tuzak_lbl = self._yeni_etiket("idx_tuzak")
                    self._emit("    # [Petek x86-64] 0-tabanlı tek-dallanma sınır denetimi (cmovs + cmp + jae)")
                    self._emit("    lea  rax, [rcx + rdx]")
                    self._emit("    test rcx, rcx")
                    self._emit("    cmovs rcx, rax")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, r8",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        f"    mov  r8d, {wr_kod}",
                        "    call _p_tuzak_indeks_ortak",
                    ])
                _olcekle_rcx(elem_boy)
                self._emit("    mov  rax, qword ptr [r9 + 0]")
                self._emit("    add  rax, rcx")
                self._yerel_ofset = eski_of
                return

            if m := re.match(r"^(\d+)\s+(.+)$", h_tur):
                N = int(m.group(1))
                elem_tur = m.group(2).strip()
                if self._sikisik_kalip_erisim_mi(dugum.hedef):
                    elem_boy, _ = tur_bayt_boyutu_ve_hizalamasi(elem_tur, kaliplar=self.kaliplar)
                else:
                    elem_boy = self.tur_boyutu(elem_tur)
                if isinstance(dugum.hedef, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.hedef, "ortuk_donusum", None):
                    self._ref_uret(dugum.hedef, is_write=False)
                else:
                    self._ifade_uret(dugum.hedef)
                t_base = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_base}], rax")
                self._ifade_uret(dugum.indeks)
                self._emit("    mov  rcx, rax")
                self._emit(f"    mov  edx, {N}")
                if uzaklik_mi:
                    tuzak_lbl = self._yeni_etiket("uzk_tuzak")
                    self._emit("    # [Petek x86-64] Sabit dizi 0-tabanlı uzaklık denetimi (cmp + jae)")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, rcx",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        "    call _p_tuzak_uzaklik",
                    ])
                else:
                    self._emit("    mov  r8, rax")
                    tuzak_lbl = self._yeni_etiket("idx_tuzak")
                    self._emit("    # [Petek x86-64] Sabit dizi 0-tabanlı sınır denetimi (cmovs + cmp + jae)")
                    self._emit("    lea  rax, [rcx + rdx]")
                    self._emit("    test rcx, rcx")
                    self._emit("    cmovs rcx, rax")
                    self._emit("    cmp  rcx, rdx")
                    self._emit(f"    jae  {tuzak_lbl}")
                    self._tuzak_ekle([
                        f"{tuzak_lbl}:",
                        "    mov  rdi, r8",
                        "    mov  rsi, rdx",
                        f"    mov  edx, {sat}",
                        f"    mov  ecx, {sut}",
                        f"    mov  r8d, {wr_kod}",
                        "    call _p_tuzak_indeks_ortak",
                    ])
                _olcekle_rcx(elem_boy)
                self._emit(f"    mov  rax, qword ptr [rbp - {t_base}]")
                self._emit("    add  rax, rcx")
                self._yerel_ofset = eski_of
                return

        raise PetekHatasi(
            f"Assembly arka ucunda henüz desteklenmiyor: geçersiz sol taraf ({type(dugum).__name__})",
            satir=getattr(dugum, "satir", 0),
            sutun=getattr(dugum, "sutun", 0),
        )

    # -------------------------------------------------------------------------
    # Deyim Üretimi (_deyim_uret)
    # -------------------------------------------------------------------------
    def _deyim_uret(self, dugum, kuresel_mi=False):
        if dugum is None or isinstance(dugum, KullanDugumu):
            return
        self._emit(f"    # satır {dugum.satir}")

        if isinstance(dugum, DegiskenTanimDugumu):
            k_tur = self._degisken_tanim_turu(dugum) or "tam64"
            eski_of = self._yerel_ofset
            dogrudan_bolge = (
                k_tur == "Bölge"
                and isinstance(dugum.deger, IslevCagrisiDugumu)
                and isinstance(dugum.deger.hedef, DegiskenDugumu)
                and dugum.deger.hedef.ad in ("Bölge", "Bolge")
            )

            mk = self._aktif_modul_kimlik()
            mod_kt = self._mod_kuresel_turler.get(mk, {})
            if kuresel_mi and dugum.ad in mod_kt and dugum.ad not in self._yerel_harita:
                sym_ad = self._sembol_asm_adi(dugum.ad, mk)
                if dogrudan_bolge:
                    self._emit(f"    lea  rdi, [rip + {sym_ad}]")
                    self._emit("    call _p_bolge_ac")
                else:
                    if dugum.deger is None:
                        self._varsayilan_donus_uret(k_tur)
                    else:
                        self._ifade_uret(dugum.deger, beklenen_tur=k_tur)
                    t_dst = self._alan_ayir(8)
                    self._emit(f"    lea  r10, [rip + {sym_ad}]")
                    self._emit(f"    mov  qword ptr [rbp - {t_dst}], r10")
                    self._kaydet_adrese(t_dst, k_tur)
                self._yerel_ofset = eski_of
                self._raii_kaydet(dugum.ad, ("kuresel", sym_ad), k_tur, suresince=False)
            else:
                if dogrudan_bolge:
                    boy = max(8, self.tur_boyutu(k_tur))
                    off = self._alan_ayir(boy)
                    self._emit(f"    lea  rdi, [rbp - {off}]")
                    self._emit("    call _p_bolge_ac")
                else:
                    if dugum.deger is None:
                        self._varsayilan_donus_uret(k_tur)
                    else:
                        self._ifade_uret(dugum.deger, beklenen_tur=k_tur)
                    self._yerel_ofset = eski_of
                    boy = max(8, self.tur_boyutu(k_tur))
                    off = self._alan_ayir(boy)
                    self._kaydet_yerel(off, k_tur)
                self._yerel_harita[dugum.ad] = off
                self._yerel_turler[dugum.ad] = k_tur
                self.isaretsel_degiskenler.discard(dugum.ad)
                self._raii_kaydet(dugum.ad, ("yerel", off), k_tur, suresince=False)
            return

        if isinstance(dugum, SuresinceDugumu):
            kaynak_tur = kanonik_tur(getattr(dugum, "kaynak_turu", None) or getattr(dugum.kaynak, "statik_tur", ""))
            boy = max(8, self.tur_boyutu(kaynak_tur))
            off = self._alan_ayir(boy)
            dogrudan_bolge = (
                kaynak_tur == "Bölge"
                and isinstance(dugum.kaynak, IslevCagrisiDugumu)
                and isinstance(dugum.kaynak.hedef, DegiskenDugumu)
                and dugum.kaynak.hedef.ad in ("Bölge", "Bolge")
            )
            if dogrudan_bolge:
                self._emit(f"    lea  rdi, [rbp - {off}]")
                self._emit("    call _p_bolge_ac")
            else:
                eski_of = self._yerel_ofset
                self._ifade_uret(dugum.kaynak, beklenen_tur=kaynak_tur)
                self._kaydet_yerel(off, kaynak_tur)
                self._yerel_ofset = eski_of

            eski_harita = dict(self._yerel_harita)
            eski_turler = dict(self._yerel_turler)
            eski_isaret = set(self.isaretsel_degiskenler)
            self._yerel_harita[dugum.ad] = off
            self._yerel_turler[dugum.ad] = kaynak_tur
            self.isaretsel_degiskenler.discard(dugum.ad)

            self._raii_kapsamlar.append({"tur": "blok", "ogeler": []})
            self._raii_kaydet(dugum.ad, ("yerel", off), kaynak_tur, suresince=True)
            for sd in dugum.govde:
                self._deyim_uret(sd, kuresel_mi=False)
            cerceve = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                self._raii_temizlik_uret(cerceve["ogeler"])

            self._yerel_harita = eski_harita
            self._yerel_turler = eski_turler
            self.isaretsel_degiskenler = eski_isaret
            return

        if isinstance(dugum, AtamaDugumu):
            h_sat = getattr(dugum.hedef, "satir", dugum.satir)
            h_sut = getattr(dugum.hedef, "sutun", dugum.sutun)
            hedef_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", "tam64"))
            if dugum.islec == "/=" and (hedef_tur in ISARETLI_TAM_TURLER or hedef_tur in DOGAL_TAM_TURLER):
                raise PetekHatasi("Tamsayı türünde '/=' işleci desteklenmez; '//=' kullanın.", satir=h_sat, sutun=h_sut)

            # Sözlük anahtar ekleme/güncelleme: s[k] = v
            if isinstance(dugum.hedef, IndeksErisimDugumu) and dugum.islec == "=":
                h_kol_tur = kanonik_tur(getattr(dugum.hedef.hedef, "statik_tur", ""))
                if sozluk_turlerini_ayir(h_kol_tur) is not None:
                    k_tur, v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(h_kol_tur)
                    eski_of = self._yerel_ofset
                    self._ref_uret(dugum.hedef.hedef, is_write=True)
                    t_soz = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_soz}], rax")
                    self._ifade_uret(dugum.hedef.indeks, beklenen_tur=k_tur)
                    t_k0 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_k0}], rax")
                    if key_is_str:
                        t_k1 = self._alan_ayir(8)
                        self._emit(f"    mov  qword ptr [rbp - {t_k1}], rdx")
                    else:
                        t_k1 = None
                    self._ifade_uret(dugum.deger, beklenen_tur=v_tur)
                    t_v0 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_v0}], rax")
                    if ikili_yazmac_turu_mu(v_tur):
                        t_v1 = self._alan_ayir(8)
                        self._emit(f"    mov  qword ptr [rbp - {t_v1}], rdx")
                    else:
                        t_v1 = None
                    self._emit(f"    mov  rdi, qword ptr [rbp - {t_soz}]")
                    self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
                    self._emit(f"    mov  rdx, qword ptr [rbp - {t_k0}]")
                    if t_k1 is not None:
                        self._emit(f"    mov  rcx, qword ptr [rbp - {t_k1}]")
                    else:
                        self._emit("    xor  ecx, ecx")
                    self._emit("    call _p_sozluk_koy_slot")
                    t_slot = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_slot}], rax")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_v0}]")
                    if t_v1 is not None:
                        self._emit(f"    mov  rdx, qword ptr [rbp - {t_v1}]")
                    self._kaydet_adrese(t_slot, v_tur)
                    self._yerel_ofset = eski_of
                    return

            sikisik_yaz = (
                self._sikisik_kalip_erisim_mi(dugum.hedef)
                or (isinstance(dugum.hedef, IndeksErisimDugumu) and self._sikisik_kalip_erisim_mi(dugum.hedef.hedef))
            )

            eski_of = self._yerel_ofset
            # D4: Soldan sağa değerlendirme — önce hedef adresi
            self._ref_uret(dugum.hedef, is_write=True, konum_dugumu=dugum)
            t_dst = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_dst}], rax")

            if dugum.islec == "=":
                if isinstance(dugum.hedef, DegiskenDugumu) and (hedef_tur == "Bölge" or self._kalip_yikici_adi(hedef_tur) is not None):
                    if hedef_tur == "Bölge":
                        t_yeni = self._alan_ayir(32)
                        self._ifade_uret(dugum.deger, beklenen_tur=hedef_tur)
                        self._kaydet_yerel(t_yeni, hedef_tur)
                        self._emit(f"    mov  rdi, qword ptr [rbp - {t_dst}]")
                        self._emit("    call _p_bolge_kapat")
                        self._emit(f"    lea  rax, [rbp - {t_yeni}]")
                        self._kaydet_adrese(t_dst, hedef_tur)
                    else:
                        yk_kad, yk_mad = self._kalip_yikici_adi(hedef_tur)
                        boy = max(8, self.tur_boyutu(hedef_tur))
                        t_yeni = self._alan_ayir(boy)
                        self._ifade_uret(dugum.deger, beklenen_tur=hedef_tur)
                        self._kaydet_yerel(t_yeni, hedef_tur)
                        self._emit(f"    mov  rdi, qword ptr [rbp - {t_dst}]")
                        self._emit(f"    call _p_kalip_{asm_ad_parcasi(yk_kad)}_{asm_ad_parcasi(yk_mad)}")
                        self._emit(f"    lea  rax, [rbp - {t_yeni}]")
                        self._kaydet_adrese(t_dst, hedef_tur)
                    self._yerel_ofset = eski_of
                    return
                self._ifade_uret(dugum.deger, beklenen_tur=hedef_tur)
                if sikisik_yaz:
                    self._kaydet_sikisik_adrese(t_dst, hedef_tur)
                else:
                    self._kaydet_adrese(t_dst, hedef_tur)
                self._yerel_ofset = eski_of
                return

            op_es = {
                "+=": "+", "-=": "-", "*=": "*",
                "//=": "//", "%=": "%", "**=": "**", "/=": "/",
            }
            op = op_es.get(dugum.islec)
            if not op:
                raise PetekHatasi(f"Assembly arka ucunda henüz desteklenmiyor: {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)

            if hedef_tur == "metin" and op == "+":
                self._ifade_uret(dugum.deger, beklenen_tur="metin")
                t_r0 = self._alan_ayir(8)
                t_r1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_r0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t_r1}], rdx")
                self._emit(f"    mov  rax, qword ptr [rbp - {t_dst}]")
                self._emit("    mov  rdi, qword ptr [rax + 0]")
                self._emit("    mov  rsi, qword ptr [rax + 8]")
                self._emit(f"    mov  rdx, qword ptr [rbp - {t_r0}]")
                self._emit(f"    mov  rcx, qword ptr [rbp - {t_r1}]")
                self._emit("    call _p_metin_birlestir")
                self._kaydet_adrese(t_dst, "metin")
                self._yerel_ofset = eski_of
                return

            # Sağ tarafı hedef_tur'a çevirerek değerlendir
            self._ifade_uret(dugum.deger, beklenen_tur=hedef_tur)
            t_rhs = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_rhs}], rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_dst}]")
            if sikisik_yaz:
                self._yukle_sikisik_adresten(hedef_tur)
            else:
                self._emit("    mov  rax, qword ptr [rax]")
            self._emit(f"    mov  rcx, qword ptr [rbp - {t_rhs}]")
            self._ikili_aritmetik_uret(op, hedef_tur, h_sat, h_sut)
            if sikisik_yaz:
                self._kaydet_sikisik_adrese(t_dst, hedef_tur)
            else:
                self._kaydet_adrese(t_dst, hedef_tur)
            self._yerel_ofset = eski_of
            return

        if isinstance(dugum, IfadeDeyimiDugumu):
            eski_of = self._yerel_ofset
            if (
                isinstance(dugum.ifade, IslevCagrisiDugumu)
                and isinstance(dugum.ifade.hedef, DegiskenDugumu)
                and dugum.ifade.hedef.ad in ("yazdır", "yazdir")
            ):
                self._yazdir_uret(dugum.ifade)
            else:
                self._ifade_uret(dugum.ifade)
            self._yerel_ofset = eski_of
            return

        if isinstance(dugum, EgerDugumu):
            lbl_son = self._yeni_etiket("eger_son")
            lbl_sonraki = self._yeni_etiket("eger_dal")
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.kosul)
            self._yerel_ofset = eski_of
            self._emit("    test rax, rax")
            self._emit(f"    jz   {lbl_sonraki}")

            self._blok_uret(dugum.govde, kuresel_mi)
            self._emit(f"    jmp  {lbl_son}")
            self._emit(f"{lbl_sonraki}:")

            for ek_kosul, ek_govde in dugum.degilse_egerler:
                lbl_next_ek = self._yeni_etiket("eger_dal")
                eski_of = self._yerel_ofset
                self._ifade_uret(ek_kosul)
                self._yerel_ofset = eski_of
                self._emit("    test rax, rax")
                self._emit(f"    jz   {lbl_next_ek}")
                self._blok_uret(ek_govde, kuresel_mi)
                self._emit(f"    jmp  {lbl_son}")
                self._emit(f"{lbl_next_ek}:")

            if dugum.degilse_govde:
                self._blok_uret(dugum.degilse_govde, kuresel_mi)

            self._emit(f"{lbl_son}:")
            return

        if isinstance(dugum, IkenDugumu):
            lbl_bas = self._yeni_etiket("iken_bas")
            lbl_son = self._yeni_etiket("iken_son")
            self.dongu_yigiti.append({"cont": lbl_bas, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.kosul)
            self._yerel_ofset = eski_of
            self._emit("    test rax, rax")
            self._emit(f"    jz   {lbl_son}")
            self._blok_uret(dugum.govde, kuresel_mi, cerceve_turu="dongu")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")
            self.dongu_yigiti.pop()
            return

        if isinstance(dugum, OlanaKadarDugumu):
            lbl_bas = self._yeni_etiket("olana_bas")
            lbl_son = self._yeni_etiket("olana_son")
            self.dongu_yigiti.append({"cont": lbl_bas, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.kosul)
            self._yerel_ofset = eski_of
            self._emit("    test rax, rax")
            self._emit(f"    jnz  {lbl_son}")
            self._blok_uret(dugum.govde, kuresel_mi, cerceve_turu="dongu")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")
            self.dongu_yigiti.pop()
            return

        if isinstance(dugum, SurekliTekrarlaDugumu):
            lbl_bas = self._yeni_etiket("sur_bas")
            lbl_son = self._yeni_etiket("sur_son")
            self.dongu_yigiti.append({"cont": lbl_bas, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            self._blok_uret(dugum.govde, kuresel_mi, cerceve_turu="dongu")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")
            self.dongu_yigiti.pop()
            return

        if isinstance(dugum, KezTekrarlaDugumu):
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.adet)
            self._yerel_ofset = eski_of
            off_cnt = self._alan_ayir(8)
            off_i = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_cnt}], rax")
            self._emit(f"    mov  qword ptr [rbp - {off_i}], 0")
            lbl_bas = self._yeni_etiket("kez_bas")
            lbl_cont = self._yeni_etiket("kez_cont")
            lbl_son = self._yeni_etiket("kez_son")
            self.dongu_yigiti.append({"cont": lbl_cont, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            self._emit(f"    mov  rax, qword ptr [rbp - {off_i}]")
            self._emit(f"    cmp  rax, qword ptr [rbp - {off_cnt}]")
            self._emit(f"    jge  {lbl_son}")
            self._blok_uret(dugum.govde, kuresel_mi, cerceve_turu="dongu")
            self._emit(f"{lbl_cont}:")
            self._emit(f"    inc  qword ptr [rbp - {off_i}]")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")
            self.dongu_yigiti.pop()
            return

        if isinstance(dugum, IcinDugumu):
            if dugum.adim is not None:
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: adımlı aralık döngüsü", satir=dugum.satir, sutun=dugum.sutun)
            loop_tur = kanonik_tur(getattr(dugum.baslangic, "statik_tur", "tam64"))
            is_uns = loop_tur in DOGAL_TAM_TURLER

            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.baslangic, beklenen_tur=loop_tur)
            off_start = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_start}], rax")
            self._ifade_uret(dugum.bitis, beklenen_tur=loop_tur)
            off_end = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_end}], rax")

            lbl_bas = self._yeni_etiket("icin_bas")
            lbl_cont = self._yeni_etiket("icin_cont")
            lbl_son = self._yeni_etiket("icin_son")

            self._emit(f"    mov  rax, qword ptr [rbp - {off_start}]")
            self._emit(f"    cmp  rax, qword ptr [rbp - {off_end}]")
            self._emit(f"    {'ja' if is_uns else 'jg'}   {lbl_son}")

            off_var = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {off_var}], rax")

            eski_harita = dict(self._yerel_harita)
            eski_turler = dict(self._yerel_turler)
            eski_isaret = set(self.isaretsel_degiskenler)

            self._yerel_harita[dugum.degisken_adi] = off_var
            self._yerel_turler[dugum.degisken_adi] = loop_tur
            self.isaretsel_degiskenler.discard(dugum.degisken_adi)

            self.dongu_yigiti.append({"cont": lbl_cont, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sd in dugum.govde:
                self._deyim_uret(sd, kuresel_mi)
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                self._raii_temizlik_uret(dongu_c["ogeler"])
            self._emit(f"{lbl_cont}:")
            self._emit(f"    mov  rax, qword ptr [rbp - {off_var}]")
            self._emit(f"    cmp  rax, qword ptr [rbp - {off_end}]")
            self._emit(f"    je   {lbl_son}")
            self._emit("    inc  rax")
            self._emit(f"    mov  qword ptr [rbp - {off_var}], rax")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")

            self.dongu_yigiti.pop()
            self._yerel_harita = eski_harita
            self._yerel_turler = eski_turler
            self.isaretsel_degiskenler = eski_isaret
            return

        if isinstance(dugum, HerDugumu):
            kol_tur = kanonik_tur(getattr(dugum.dizi_ifadesi, "statik_tur", ""))
            if sozluk_turlerini_ayir(kol_tur) is not None:
                k_tur, v_tur, key_is_str, val_off, _vs, entry_size, _desc_lbl = self._sozluk_duzeni(kol_tur)
                off_soz = self._alan_ayir(8)
                off_idx = self._alan_ayir(8)
                off_ent = self._alan_ayir(8)
                if isinstance(dugum.dizi_ifadesi, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.dizi_ifadesi, "ortuk_donusum", None):
                    self._ref_uret(dugum.dizi_ifadesi, is_write=False)
                else:
                    self._ifade_uret(dugum.dizi_ifadesi)
                self._emit(f"    mov  qword ptr [rbp - {off_soz}], rax")
                self._emit(f"    mov  qword ptr [rbp - {off_idx}], 0")

                lbl_bas = self._yeni_etiket("hers_bas")
                lbl_cont = self._yeni_etiket("hers_cont")
                lbl_son = self._yeni_etiket("hers_son")

                eski_harita = dict(self._yerel_harita)
                eski_turler = dict(self._yerel_turler)
                eski_isaret = set(self.isaretsel_degiskenler)

                k_name = dugum.degisken_adi
                off_k_var = self._alan_ayir(max(8, self.tur_boyutu(k_tur)))
                self._yerel_harita[k_name] = off_k_var
                self._yerel_turler[k_name] = k_tur
                self.isaretsel_degiskenler.discard(k_name)

                v_dbt = bilesik_bellek_turu_mu(v_tur, self.kaliplar)
                if dugum.degisken_adi2 is not None:
                    v_name = dugum.degisken_adi2
                    if v_dbt:
                        off_v_var = self._alan_ayir(8)
                        self._yerel_harita[v_name] = off_v_var
                        self._yerel_turler[v_name] = v_tur
                        self.isaretsel_degiskenler.add(v_name)
                    else:
                        off_v_var = self._alan_ayir(max(8, self.tur_boyutu(v_tur)))
                        self._yerel_harita[v_name] = off_v_var
                        self._yerel_turler[v_name] = v_tur
                        self.isaretsel_degiskenler.discard(v_name)
                else:
                    off_v_var = None

                self.dongu_yigiti.append({"cont": lbl_cont, "brk": lbl_son})
                self._emit(f"{lbl_bas}:")
                self._emit(f"    mov  rcx, qword ptr [rbp - {off_idx}]")
                self._emit(f"    mov  r10, qword ptr [rbp - {off_soz}]")
                self._emit("    cmp  rcx, qword ptr [r10 + 8]")
                self._emit(f"    jge  {lbl_son}")
                self._emit(f"    imul rax, rcx, {entry_size}")
                self._emit("    add  rax, qword ptr [r10 + 0]")
                self._emit("    cmp  qword ptr [rax + 0], 1")
                self._emit(f"    jne  {lbl_cont}")
                self._emit(f"    mov  qword ptr [rbp - {off_ent}], rax")
                if key_is_str:
                    self._emit("    mov  rdx, qword ptr [rax + 24]")
                    self._emit("    mov  rax, qword ptr [rax + 16]")
                else:
                    self._emit("    mov  rax, qword ptr [rax + 16]")
                self._kaydet_yerel(off_k_var, k_tur)
                if off_v_var is not None:
                    self._emit(f"    mov  rax, qword ptr [rbp - {off_ent}]")
                    self._emit(f"    add  rax, {val_off}")
                    if v_dbt:
                        self._emit(f"    mov  qword ptr [rbp - {off_v_var}], rax")
                    else:
                        self._yukle_adresten(v_tur)
                        self._kaydet_yerel(off_v_var, v_tur)

                self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
                for sd in dugum.govde:
                    self._deyim_uret(sd, kuresel_mi)
                dongu_c = self._raii_kapsamlar.pop()
                if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                    self._raii_temizlik_uret(dongu_c["ogeler"])

                self._emit(f"{lbl_cont}:")
                self._emit(f"    inc  qword ptr [rbp - {off_idx}]")
                self._emit(f"    jmp  {lbl_bas}")
                self._emit(f"{lbl_son}:")

                self.dongu_yigiti.pop()
                self._yerel_harita = eski_harita
                self._yerel_turler = eski_turler
                self.isaretsel_degiskenler = eski_isaret
                return

            off_ptr = self._alan_ayir(8)
            off_len = self._alan_ayir(8)
            off_idx = self._alan_ayir(8)

            if kol_tur == "metin":
                elem_tur = "karakter"
                elem_boy = 8
                self._ifade_uret(dugum.dizi_ifadesi)
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit("    call _p_metin_karakterler")
                self._emit("    mov  rcx, qword ptr [rax + 0]")
                self._emit("    mov  rdx, qword ptr [rax + 8]")
                self._emit(f"    mov  qword ptr [rbp - {off_ptr}], rcx")
                self._emit(f"    mov  qword ptr [rbp - {off_len}], rdx")
            elif kol_tur.startswith("kesit "):
                elem_tur = kol_tur[6:].strip()
                elem_boy = self.tur_boyutu(elem_tur)
                self._ifade_uret(dugum.dizi_ifadesi)
                self._emit(f"    mov  qword ptr [rbp - {off_ptr}], rax")
                self._emit(f"    mov  qword ptr [rbp - {off_len}], rdx")
            elif dizi_turu_mu(kol_tur):
                elem_tur = kol_tur[:-7].strip()
                elem_boy = self.tur_boyutu(elem_tur)
                if isinstance(dugum.dizi_ifadesi, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.dizi_ifadesi, "ortuk_donusum", None):
                    self._ref_uret(dugum.dizi_ifadesi, is_write=False)
                else:
                    self._ifade_uret(dugum.dizi_ifadesi)
                self._emit("    mov  rcx, qword ptr [rax + 0]")
                self._emit("    mov  rdx, qword ptr [rax + 8]")
                self._emit(f"    mov  qword ptr [rbp - {off_ptr}], rcx")
                self._emit(f"    mov  qword ptr [rbp - {off_len}], rdx")
            elif m := re.match(r"^(\d+)\s+(.+)$", kol_tur):
                N = int(m.group(1))
                elem_tur = m.group(2).strip()
                elem_boy = self.tur_boyutu(elem_tur)
                if isinstance(dugum.dizi_ifadesi, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.dizi_ifadesi, "ortuk_donusum", None):
                    self._ref_uret(dugum.dizi_ifadesi, is_write=False)
                else:
                    self._ifade_uret(dugum.dizi_ifadesi)
                self._emit(f"    mov  qword ptr [rbp - {off_ptr}], rax")
                self._emit(f"    mov  qword ptr [rbp - {off_len}], {N}")
            else:
                raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen 'her' koleksiyonu: {kol_tur}", satir=dugum.satir, sutun=dugum.sutun)

            self._emit(f"    mov  qword ptr [rbp - {off_idx}], 0")
            lbl_bas = self._yeni_etiket("her_bas")
            lbl_cont = self._yeni_etiket("her_cont")
            lbl_son = self._yeni_etiket("her_son")

            eski_harita = dict(self._yerel_harita)
            eski_turler = dict(self._yerel_turler)
            eski_isaret = set(self.isaretsel_degiskenler)

            elem_dbt = bilesik_bellek_turu_mu(elem_tur, self.kaliplar)
            if dugum.degisken_adi2 is not None:
                i_name = dugum.degisken_adi
                x_name = dugum.degisken_adi2
                off_i_var = self._alan_ayir(8)
                self._yerel_harita[i_name] = off_i_var
                self._yerel_turler[i_name] = "tam64"
                self.isaretsel_degiskenler.discard(i_name)
            else:
                i_name = None
                x_name = dugum.degisken_adi
                off_i_var = None

            if elem_dbt:
                off_x_var = self._alan_ayir(8)
                self._yerel_harita[x_name] = off_x_var
                self._yerel_turler[x_name] = elem_tur
                self.isaretsel_degiskenler.add(x_name)
            else:
                off_x_var = self._alan_ayir(max(8, self.tur_boyutu(elem_tur)))
                self._yerel_harita[x_name] = off_x_var
                self._yerel_turler[x_name] = elem_tur
                self.isaretsel_degiskenler.discard(x_name)

            self.dongu_yigiti.append({"cont": lbl_cont, "brk": lbl_son})
            self._emit(f"{lbl_bas}:")
            self._emit(f"    mov  rcx, qword ptr [rbp - {off_idx}]")
            self._emit(f"    cmp  rcx, qword ptr [rbp - {off_len}]")
            self._emit(f"    jge  {lbl_son}")

            if off_i_var is not None:
                self._emit(f"    mov  qword ptr [rbp - {off_i_var}], rcx")

            if elem_boy == 8:
                self._emit("    shl  rcx, 3")
            elif elem_boy == 16:
                self._emit("    shl  rcx, 4")
            else:
                self._emit(f"    imul rcx, rcx, {elem_boy}")
            self._emit(f"    mov  rax, qword ptr [rbp - {off_ptr}]")
            self._emit("    add  rax, rcx")
            if elem_dbt:
                self._emit(f"    mov  qword ptr [rbp - {off_x_var}], rax")
            else:
                self._yukle_adresten(elem_tur)
                self._kaydet_yerel(off_x_var, elem_tur)

            self._raii_kapsamlar.append({"tur": "dongu", "ogeler": []})
            for sd in dugum.govde:
                self._deyim_uret(sd, kuresel_mi)
            dongu_c = self._raii_kapsamlar.pop()
            if not dugum.govde or not isinstance(dugum.govde[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
                self._raii_temizlik_uret(dongu_c["ogeler"])

            self._emit(f"{lbl_cont}:")
            self._emit(f"    inc  qword ptr [rbp - {off_idx}]")
            self._emit(f"    jmp  {lbl_bas}")
            self._emit(f"{lbl_son}:")

            self.dongu_yigiti.pop()
            self._yerel_harita = eski_harita
            self._yerel_turler = eski_turler
            self.isaretsel_degiskenler = eski_isaret
            return

        if isinstance(dugum, KirDugumu):
            if not self.dongu_yigiti:
                raise PetekHatasi("'kır' deyimi bir döngü içinde olmalı.", satir=dugum.satir, sutun=dugum.sutun)
            self._raii_temizlik_tumu_uret(dur_turu="dongu")
            self._emit(f"    jmp  {self.dongu_yigiti[-1]['brk']}")
            return

        if isinstance(dugum, DevamDugumu):
            if not self.dongu_yigiti:
                raise PetekHatasi("'devam' deyimi bir döngü içinde olmalı.", satir=dugum.satir, sutun=dugum.sutun)
            self._raii_temizlik_tumu_uret(dur_turu="dongu")
            self._emit(f"    jmp  {self.dongu_yigiti[-1]['cont']}")
            return

        if isinstance(dugum, DondurDugumu):
            donus_tur = self._aktif_islev_donus_turu
            if dugum.deger is None:
                self._raii_temizlik_tumu_uret(dur_turu="islev")
                self._varsayilan_donus_uret(donus_tur)
                self._emit(f"    jmp  {self._aktif_epilog}")
                return
            tasinan_ad = dugum.deger.ad if isinstance(dugum.deger, DegiskenDugumu) else None
            raii_gerek = self._raii_var_mi(dur_turu="islev", haric_petek_ad=tasinan_ad)
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.deger, beklenen_tur=donus_tur)
            if self._aktif_hata_epilog is not None:
                if raii_gerek:
                    _, _, _, _, toplam = self.sonuc_duzen_bilgisi(donus_tur)
                    t_sbox = self._alan_ayir(toplam)
                    self._emit(f"    lea  rdi, [rbp - {t_sbox}]")
                    self._emit("    mov  rsi, rax")
                    self._emit(f"    mov  edx, {toplam}")
                    self._emit("    call memcpy")
                    self._raii_temizlik_tumu_uret(dur_turu="islev", haric_petek_ad=tasinan_ad)
                    self._emit(f"    mov  edi, {toplam}")
                    self._emit("    call _p_arena_alloc")
                    t_nb = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_nb}], rax")
                    self._emit("    mov  rdi, rax")
                    self._emit(f"    lea  rsi, [rbp - {t_sbox}]")
                    self._emit(f"    mov  edx, {toplam}")
                    self._emit("    call memcpy")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_nb}]")
                self._yerel_ofset = eski_of
                self._emit("    cmp  qword ptr [rax + 0], 0")
                self._emit(f"    je   {self._aktif_hata_epilog}")
                self._emit(f"    jmp  {self._aktif_epilog}")
                return
            if bilesik_bellek_turu_mu(donus_tur, self.kaliplar):
                boy = self.tur_boyutu(donus_tur)
                if raii_gerek:
                    t_stk = self._alan_ayir(max(8, boy))
                    self._emit(f"    lea  rdi, [rbp - {t_stk}]")
                    self._emit("    mov  rsi, rax")
                    self._emit(f"    mov  edx, {boy}")
                    self._emit("    call memmove")
                    self._raii_temizlik_tumu_uret(dur_turu="islev", haric_petek_ad=tasinan_ad)
                    self._emit(f"    mov  edi, {boy}")
                    self._emit("    call _p_arena_alloc")
                    t_dst = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_dst}], rax")
                    self._emit("    mov  rdi, rax")
                    self._emit(f"    lea  rsi, [rbp - {t_stk}]")
                    self._emit(f"    mov  edx, {boy}")
                    self._emit("    call memcpy")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_dst}]")
                else:
                    # Yığıttan kaçış güvenliği: dönen bileşik değeri arena bloğuna kopyala
                    t_src = self._alan_ayir(8)
                    t_dst = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_src}], rax")
                    self._emit(f"    mov  edi, {boy}")
                    self._emit("    call _p_arena_alloc")
                    self._emit(f"    mov  qword ptr [rbp - {t_dst}], rax")
                    self._emit("    mov  rdi, rax")
                    self._emit(f"    mov  rsi, qword ptr [rbp - {t_src}]")
                    self._emit(f"    mov  edx, {boy}")
                    self._emit("    call memcpy")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_dst}]")
            elif raii_gerek:
                if ikili_yazmac_turu_mu(donus_tur):
                    t_r0 = self._alan_ayir(8)
                    t_r1 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_r0}], rax")
                    self._emit(f"    mov  qword ptr [rbp - {t_r1}], rdx")
                    self._raii_temizlik_tumu_uret(dur_turu="islev", haric_petek_ad=tasinan_ad)
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_r0}]")
                    self._emit(f"    mov  rdx, qword ptr [rbp - {t_r1}]")
                else:
                    t_r0 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_r0}], rax")
                    self._raii_temizlik_tumu_uret(dur_turu="islev", haric_petek_ad=tasinan_ad)
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_r0}]")
            self._yerel_ofset = eski_of
            self._emit(f"    jmp  {self._aktif_epilog}")
            return

        if isinstance(dugum, HataDondurDugumu):
            donus_tur = self._aktif_islev_donus_turu
            sonuc_p = sonuc_turlerini_ayir(donus_tur)
            if not sonuc_p or self._aktif_hata_epilog is None:
                raise PetekHatasi(
                    "'hata döndür' yalnızca 'Sonuç[T, H]' dönen işlevlerde kullanılabilir.",
                    satir=dugum.satir,
                    sutun=dugum.sutun,
                )
            _t_tur, h_tur = sonuc_p
            raii_gerek = self._raii_var_mi(dur_turu="islev")
            eski_of = self._yerel_ofset
            self._ifade_uret(dugum.deger, beklenen_tur=h_tur)
            if raii_gerek:
                if bilesik_bellek_turu_mu(h_tur, self.kaliplar):
                    h_boy = self.tur_boyutu(h_tur)
                    t_hs = self._alan_ayir(max(8, h_boy))
                    self._emit(f"    lea  rdi, [rbp - {t_hs}]")
                    self._emit("    mov  rsi, rax")
                    self._emit(f"    mov  edx, {h_boy}")
                    self._emit("    call memmove")
                    self._raii_temizlik_tumu_uret(dur_turu="islev")
                    self._emit(f"    lea  rax, [rbp - {t_hs}]")
                elif ikili_yazmac_turu_mu(h_tur):
                    t_h0 = self._alan_ayir(8)
                    t_h1 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_h0}], rax")
                    self._emit(f"    mov  qword ptr [rbp - {t_h1}], rdx")
                    self._raii_temizlik_tumu_uret(dur_turu="islev")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_h0}]")
                    self._emit(f"    mov  rdx, qword ptr [rbp - {t_h1}]")
                else:
                    t_h0 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_h0}], rax")
                    self._raii_temizlik_tumu_uret(dur_turu="islev")
                    self._emit(f"    mov  rax, qword ptr [rbp - {t_h0}]")
            self._sonuc_kutu_olustur(donus_tur, basarili=False)
            self._yerel_ofset = eski_of
            self._emit(f"    jmp  {self._aktif_hata_epilog}")
            return

        if isinstance(dugum, SozlesmeDugumu):
            if self.sozlesmesiz:
                self._emit("    # [Petek x86-64] sözleşme (--sözleşmesiz ile çıkarıldı)")
                return
            lbl_ok = self._yeni_etiket("sozlesme_ok")
            eski_of = self._yerel_ofset
            self._emit("    # [Petek x86-64] 'olmalı' sözleşmesi")
            self._ifade_uret(dugum.kosul)
            self._emit("    test al, al")
            self._emit(f"    jnz  {lbl_ok}")
            if dugum.mesaj is not None:
                self._ifade_uret(dugum.mesaj, beklenen_tur="metin")
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit("    call _p_tuzak_metni")
                self._emit("    mov  rdi, rax")
            else:
                self._emit("    xor  edi, edi")
            self._emit(f"    mov  esi, {dugum.satir}")
            self._emit(f"    mov  edx, {dugum.sutun}")
            self._emit("    call _p_tuzak_sozlesme")
            self._emit(f"{lbl_ok}:")
            self._yerel_ofset = eski_of
            return

        raise PetekHatasi(
            f"Assembly arka ucunda henüz desteklenmiyor: {type(dugum).__name__}",
            satir=dugum.satir,
            sutun=dugum.sutun,
        )

    def _blok_uret(self, deyimler, kuresel_mi: bool, cerceve_turu: str = "blok"):
        eski_harita = dict(self._yerel_harita)
        eski_turler = dict(self._yerel_turler)
        eski_isaret = set(self.isaretsel_degiskenler)
        self._raii_kapsamlar.append({"tur": cerceve_turu, "ogeler": []})
        for sd in deyimler:
            self._deyim_uret(sd, kuresel_mi)
        cerceve = self._raii_kapsamlar.pop()
        if not deyimler or not isinstance(deyimler[-1], (DondurDugumu, HataDondurDugumu, KirDugumu, DevamDugumu)):
            self._raii_temizlik_uret(cerceve["ogeler"])
        self._yerel_harita = eski_harita
        self._yerel_turler = eski_turler
        self.isaretsel_degiskenler = eski_isaret

    def _yazdir_deger_uret(self, dugum):
        tur = self._etkin_tur(dugum)
        tag = tur_etiketi(tur)
        self._ifade_uret(dugum)
        if ikili_yazmac_turu_mu(tur):
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit(f"    call _p_yazdir_{tag}")
        else:
            self._emit("    mov  rdi, rax")
            self._emit(f"    call _p_yazdir_{tag}")

    def _yazdir_uret(self, cagri_dugumu):
        argumanlar = cagri_dugumu.argumanlar
        n_args = len(argumanlar)
        for i, arg in enumerate(argumanlar):
            if isinstance(arg, AdliArgumanDugumu):
                arg = arg.deger
            if isinstance(arg, BicimliMetinDugumu):
                for parca in arg.parcalar:
                    if isinstance(parca, str):
                        if parca:
                            lbl, blen = self._metin_sabiti_etiketi(parca)
                            self._emit(f"    lea  rdi, [rip + {lbl}]")
                            self._emit(f"    mov  rsi, {blen}")
                            self._emit("    call _p_yazdir_metin")
                    else:
                        eski_of = self._yerel_ofset
                        self._yazdir_deger_uret(parca)
                        self._yerel_ofset = eski_of
            else:
                eski_of = self._yerel_ofset
                self._yazdir_deger_uret(arg)
                self._yerel_ofset = eski_of
            if i < n_args - 1:
                self._emit("    mov  edi, 32")
                self._emit("    call putchar")
        self._emit("    mov  edi, 10")
        self._emit("    call putchar")

    # -------------------------------------------------------------------------
    # İfade Üretimi (_ifade_uret ve _ifade_uret_ham)
    # -------------------------------------------------------------------------
    def _ifade_uret(self, dugum, beklenen_tur=None):
        if dugum is None:
            self._emit("    xor  eax, eax")
            return
        if isinstance(dugum, AdliArgumanDugumu):
            dugum = dugum.deger

        self._ifade_uret_ham(dugum)
        mevcut_tur = self._ham_tur(dugum)

        ortuk = getattr(dugum, "ortuk_donusum", None)
        if ortuk:
            k_ortuk = kanonik_tur(ortuk)
            if k_ortuk.startswith("belki ") and isinstance(dugum, BosDugumu):
                self._emit("    xor  eax, eax")
                self._emit("    xor  edx, edx")
            else:
                self._deger_donustur_ortuk(mevcut_tur, k_ortuk)
            mevcut_tur = k_ortuk

        if beklenen_tur:
            k_bek = kanonik_tur(beklenen_tur)
            if k_bek and k_bek != mevcut_tur:
                if k_bek.startswith("belki ") and isinstance(dugum, BosDugumu):
                    self._emit("    xor  eax, eax")
                    self._emit("    xor  edx, edx")
                else:
                    self._deger_donustur_ortuk(mevcut_tur, k_bek)

    def _ifade_uret_ham(self, dugum):
        if isinstance(dugum, SayiDugumu):
            tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            if tur in ("gerçek32", "gercek32"):
                bits = struct.unpack("<I", struct.pack("<f", float(dugum.deger)))[0]
                self._emit(f"    mov  eax, 0x{bits:08x}")
            elif tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                bits = struct.unpack("<Q", struct.pack("<d", float(dugum.deger)))[0]
                self._yukle_imm64("rax", bits)
            else:
                v = int(dugum.deger)
                self._yukle_imm64("rax", v)
            return

        if isinstance(dugum, MetinDugumu):
            tur = kanonik_tur(getattr(dugum, "statik_tur", "metin"))
            if tur == "karakter":
                cp = ord(dugum.deger[0]) if dugum.deger else 0
                self._emit(f"    mov  eax, {cp}")
            else:
                lbl, blen = self._metin_sabiti_etiketi(dugum.deger)
                self._emit(f"    lea  rax, [rip + {lbl}]")
                self._yukle_imm64("rdx", blen)
            return

        if isinstance(dugum, MantikDugumu):
            if dugum.deger:
                self._emit("    mov  eax, 1")
            else:
                self._emit("    xor  eax, eax")
            return

        if isinstance(dugum, BosDugumu):
            self._emit("    xor  eax, eax")
            self._emit("    xor  edx, edx")
            return

        if isinstance(dugum, DegiskenDugumu):
            ad = dugum.ad
            tur = self._ham_tur(dugum)
            if not tur or tur == "tam64":
                mk = self._aktif_modul_kimlik()
                if ad in self._yerel_turler:
                    tur = self._yerel_turler[ad]
                elif ad in self._mod_kuresel_turler.get(mk, {}):
                    tur = self._mod_kuresel_turler[mk][ad]
                elif ad in self.kuresel_turler:
                    tur = self.kuresel_turler[ad]
            self._ref_uret(dugum, is_write=False)
            self._yukle_adresten(tur)
            return

        if isinstance(dugum, NitelikErisimDugumu):
            tur = self._ham_tur(dugum)
            self._ref_uret(dugum, is_write=False)
            if self._modul_uye_bilgisi(dugum) is None and self._sikisik_kalip_erisim_mi(dugum):
                self._yukle_sikisik_adresten(tur)
            else:
                self._yukle_adresten(tur)
            return

        if isinstance(dugum, SozlukDugumu):
            st = kanonik_tur(getattr(dugum, "statik_tur", ""))
            k_tur, v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(st)
            eski_of = self._yerel_ofset
            self._emit("    mov  edi, 48")
            self._emit("    call _p_arena_alloc")
            t_soz = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_soz}], rax")
            self._emit("    mov  rdi, rax")
            self._emit("    xor  esi, esi")
            self._emit("    mov  edx, 48")
            self._emit("    call memset")
            for k_d, v_d in dugum.ciftler:
                self._ifade_uret(k_d, beklenen_tur=k_tur)
                t_k0 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_k0}], rax")
                if key_is_str:
                    t_k1 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_k1}], rdx")
                else:
                    t_k1 = None
                self._ifade_uret(v_d, beklenen_tur=v_tur)
                t_v0 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_v0}], rax")
                if ikili_yazmac_turu_mu(v_tur):
                    t_v1 = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_v1}], rdx")
                else:
                    t_v1 = None
                self._emit(f"    mov  rdi, qword ptr [rbp - {t_soz}]")
                self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
                self._emit(f"    mov  rdx, qword ptr [rbp - {t_k0}]")
                if t_k1 is not None:
                    self._emit(f"    mov  rcx, qword ptr [rbp - {t_k1}]")
                else:
                    self._emit("    xor  ecx, ecx")
                self._emit("    call _p_sozluk_koy_slot")
                t_slot = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_slot}], rax")
                self._emit(f"    mov  rax, qword ptr [rbp - {t_v0}]")
                if t_v1 is not None:
                    self._emit(f"    mov  rdx, qword ptr [rbp - {t_v1}]")
                self._kaydet_adrese(t_slot, v_tur)
            self._emit(f"    mov  rax, qword ptr [rbp - {t_soz}]")
            self._yerel_ofset = eski_of
            return

        if isinstance(dugum, ListeDugumu):
            st = kanonik_tur(getattr(dugum, "statik_tur", ""))
            if st.startswith("belki "):  # 'belki T dizisi' boş olabilen dizidir; öğeleri belki olan dizinin ayrı adı yok
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: öğeleri 'belki' türünde olan dizi", satir=dugum.satir, sutun=dugum.sutun)
            eski_of = self._yerel_ofset
            if m := re.match(r"^(\d+)\s+(.+)$", st):
                N = int(m.group(1))
                elem_tur = m.group(2).strip()
                elem_boy = self.tur_boyutu(elem_tur)
                toplam = max(8, N * elem_boy)
                self._emit(f"    mov  edi, {toplam}")
                self._emit("    call _p_arena_alloc")
                t_arr = self._alan_ayir(8)
                t_slot = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_arr}], rax")
                for idx, e in enumerate(dugum.elemanlar):
                    self._ifade_uret(e, beklenen_tur=elem_tur)
                    self._emit(f"    mov  r10, qword ptr [rbp - {t_arr}]")
                    if idx * elem_boy > 0:
                        self._emit(f"    add  r10, {idx * elem_boy}")
                    self._emit(f"    mov  qword ptr [rbp - {t_slot}], r10")
                    self._kaydet_adrese(t_slot, elem_tur)
                self._emit(f"    mov  rax, qword ptr [rbp - {t_arr}]")
                self._yerel_ofset = eski_of
                return
            else:
                elem_tur = st[:-7].strip() if dizi_turu_mu(st) else "tam64"
                elem_boy = self.tur_boyutu(elem_tur)
                n = len(dugum.elemanlar)
                self._emit("    mov  edi, 24")
                self._emit("    call _p_arena_alloc")
                t_hdr = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_hdr}], rax")
                if n == 0:
                    self._emit("    mov  qword ptr [rax + 0], 0")
                    self._emit("    mov  qword ptr [rax + 8], 0")
                    self._emit("    mov  qword ptr [rax + 16], 0")
                else:
                    self._emit(f"    mov  edi, {n * elem_boy}")
                    self._emit("    call _p_arena_alloc")
                    t_buf = self._alan_ayir(8)
                    t_slot = self._alan_ayir(8)
                    self._emit(f"    mov  qword ptr [rbp - {t_buf}], rax")
                    self._emit(f"    mov  rcx, qword ptr [rbp - {t_hdr}]")
                    self._emit("    mov  qword ptr [rcx + 0], rax")
                    self._emit(f"    mov  qword ptr [rcx + 8], {n}")
                    self._emit(f"    mov  qword ptr [rcx + 16], {n}")
                    for idx, e in enumerate(dugum.elemanlar):
                        self._ifade_uret(e, beklenen_tur=elem_tur)
                        self._emit(f"    mov  r10, qword ptr [rbp - {t_buf}]")
                        if idx * elem_boy > 0:
                            self._emit(f"    add  r10, {idx * elem_boy}")
                        self._emit(f"    mov  qword ptr [rbp - {t_slot}], r10")
                        self._kaydet_adrese(t_slot, elem_tur)
                self._emit(f"    mov  rax, qword ptr [rbp - {t_hdr}]")
                self._yerel_ofset = eski_of
                return

        if isinstance(dugum, IndeksErisimDugumu):
            h_tur = kanonik_tur(getattr(dugum.hedef, "statik_tur", ""))
            if h_tur == "metin":
                eski_of = self._yerel_ofset
                self._ifade_uret(dugum.hedef)
                t_s0 = self._alan_ayir(8)
                t_s1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_s0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t_s1}], rdx")
                self._ifade_uret(dugum.indeks)
                self._emit("    mov  rdx, rax")
                self._emit(f"    mov  rdi, qword ptr [rbp - {t_s0}]")
                self._emit(f"    mov  rsi, qword ptr [rbp - {t_s1}]")
                self._emit(f"    mov  ecx, {dugum.satir}")
                self._emit(f"    mov  r8d, {dugum.sutun}")
                self._emit("    call _p_metin_get_karakter")
                self._yerel_ofset = eski_of
                return
            tur = self._ham_tur(dugum)
            self._ref_uret(dugum, is_write=False)
            if self._sikisik_kalip_erisim_mi(dugum.hedef):
                self._yukle_sikisik_adresten(tur)
            else:
                self._yukle_adresten(tur)
            return

        if isinstance(dugum, DilimDugumu):
            self._dilim_uret(
                dugum.hedef,
                dugum.baslangic,
                dugum.bitis,
                dugum.satir,
                dugum.sutun,
            )
            return

        if isinstance(dugum, TekTerimliIslemDugumu):
            if dugum.islec == "değil":
                self._ifade_uret(dugum.ifade)
                self._emit("    test rax, rax")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
                return
            if dugum.islec == "-":
                tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
                if isinstance(dugum.ifade, SayiDugumu):
                    if tur in ("gerçek32", "gercek32"):
                        bits = struct.unpack("<I", struct.pack("<f", -float(dugum.ifade.deger)))[0]
                        self._emit(f"    mov  eax, 0x{bits:08x}")
                    elif tur in ("gerçek64", "gerçek", "gercek64", "gercek") or "." in str(dugum.ifade.deger):
                        bits = struct.unpack("<Q", struct.pack("<d", -float(dugum.ifade.deger)))[0]
                        self._yukle_imm64("rax", bits)
                    else:
                        self._yukle_imm64("rax", -int(dugum.ifade.deger))
                    return
                self._ifade_uret(dugum.ifade, beklenen_tur=tur)
                if tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                    self._emit("    mov  rcx, 0x8000000000000000")
                    self._emit("    xor  rax, rcx")
                    return
                if tur in ("gerçek32", "gercek32"):
                    self._emit("    xor  eax, 0x80000000")
                    return
                tuzak_lbl = self._yeni_etiket("neg_tasma")
                tinfo = self._tinfo_sembolu(tur)
                self._emit("    mov  r8, rax")
                if tur == "tam8":
                    self._emit("    neg  al")
                    self._emit(f"    jo   {tuzak_lbl}")
                    self._emit("    movsx rax, al")
                elif tur == "tam16":
                    self._emit("    neg  ax")
                    self._emit(f"    jo   {tuzak_lbl}")
                    self._emit("    movsx rax, ax")
                elif tur == "tam32":
                    self._emit("    neg  eax")
                    self._emit(f"    jo   {tuzak_lbl}")
                    self._emit("    movsxd rax, eax")
                else:
                    self._emit("    neg  rax")
                    self._emit(f"    jo   {tuzak_lbl}")
                self._tuzak_ekle([
                    f"{tuzak_lbl}:",
                    "    mov  edi, 5",
                    "    mov  rsi, r8",
                    "    xor  edx, edx",
                    f"    lea  rcx, [rip + {tinfo}]",
                    f"    mov  r8d, {dugum.satir}",
                    f"    mov  r9d, {dugum.sutun}",
                    "    call _p_tuzak_tasma_isaretli",
                ])
                return
            raise PetekHatasi(f"Assembly arka ucunda henüz desteklenmiyor: tekli {dugum.islec}", satir=dugum.satir, sutun=dugum.sutun)

        if isinstance(dugum, IkiTerimliIslemDugumu):
            self._ikili_islem_uret(dugum)
            return

        if isinstance(dugum, YoksaDugumu):
            sol_tur = self._etkin_tur(dugum.sol)
            if not sol_tur.startswith("belki "):
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: belki dışı boşsa", satir=dugum.satir, sutun=dugum.sutun)
            alt = sol_tur[6:].strip()
            lbl_dolu = self._yeni_etiket("bossa_dolu")
            lbl_son = self._yeni_etiket("bossa_son")
            self._emit("    # [Petek x86-64] Kısa devreli 'boşsa' (test + jnz)")
            self._ifade_uret(dugum.sol)
            self._emit("    test rax, rax")
            self._emit(f"    jnz  {lbl_dolu}")
            self._ifade_uret(dugum.sag, beklenen_tur=alt)
            self._emit(f"    jmp  {lbl_son}")
            self._emit(f"{lbl_dolu}:")
            if alt == "metin":
                pass
            elif ikili_yazmac_turu_mu(alt):
                self._emit("    mov  rax, qword ptr [rdx + 0]")
                self._emit("    mov  rdx, qword ptr [rdx + 8]")
            else:
                self._emit("    mov  rax, rdx")
            self._emit(f"{lbl_son}:")
            return

        if isinstance(dugum, OlmazsaDugumu):
            sol_sonuc_tur = getattr(dugum, "sol_sonuc_turu", None) or self._etkin_tur(dugum.sol)
            t_tur, h_tur, t_boy, _h_boy, _toplam = self.sonuc_duzen_bilgisi(sol_sonuc_tur)
            eski_of = self._yerel_ofset
            self._emit(f"    # [Petek x86-64] Kısa devreli 'olmazsa' (kip={dugum.kip})")
            self._ifade_uret(dugum.sol)
            t_ptr = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
            lbl_hata = self._yeni_etiket("olmazsa_hata")
            lbl_son = self._yeni_etiket("olmazsa_son")
            self._emit("    cmp  qword ptr [rax + 0], 0")
            self._emit(f"    je   {lbl_hata}")
            self._sonuc_alani_yukle(t_ptr, 8, t_tur, kopyala_dbt=True)
            self._emit(f"    jmp  {lbl_son}")
            self._emit(f"{lbl_hata}:")
            if dugum.kip == "varsayilan":
                self._ifade_uret(dugum.sag, beklenen_tur=t_tur)
            elif dugum.kip == "dondur":
                hedef_sonuc_tur = getattr(dugum, "hedef_sonuc_turu", None) or self._aktif_islev_donus_turu
                _ht2, h2_tur = sonuc_turlerini_ayir(hedef_sonuc_tur)
                self._sonuc_alani_yukle(t_ptr, 8 + t_boy, h_tur, kopyala_dbt=False)
                if h_tur != h2_tur:
                    self._deger_donustur_ortuk(h_tur, h2_tur)
                if self._raii_var_mi(dur_turu="islev"):
                    if bilesik_bellek_turu_mu(h2_tur, self.kaliplar):
                        h2_boy = self.tur_boyutu(h2_tur)
                        t_hs = self._alan_ayir(max(8, h2_boy))
                        self._emit(f"    lea  rdi, [rbp - {t_hs}]")
                        self._emit("    mov  rsi, rax")
                        self._emit(f"    mov  edx, {h2_boy}")
                        self._emit("    call memmove")
                        self._raii_temizlik_tumu_uret(dur_turu="islev")
                        self._emit(f"    lea  rax, [rbp - {t_hs}]")
                    elif ikili_yazmac_turu_mu(h2_tur):
                        t_h0 = self._alan_ayir(8)
                        t_h1 = self._alan_ayir(8)
                        self._emit(f"    mov  qword ptr [rbp - {t_h0}], rax")
                        self._emit(f"    mov  qword ptr [rbp - {t_h1}], rdx")
                        self._raii_temizlik_tumu_uret(dur_turu="islev")
                        self._emit(f"    mov  rax, qword ptr [rbp - {t_h0}]")
                        self._emit(f"    mov  rdx, qword ptr [rbp - {t_h1}]")
                    else:
                        t_h0 = self._alan_ayir(8)
                        self._emit(f"    mov  qword ptr [rbp - {t_h0}], rax")
                        self._raii_temizlik_tumu_uret(dur_turu="islev")
                        self._emit(f"    mov  rax, qword ptr [rbp - {t_h0}]")
                self._sonuc_kutu_olustur(hedef_sonuc_tur, basarili=False)
                self._emit(f"    jmp  {self._aktif_hata_epilog}")
            elif dugum.kip == "yakala":
                eski_harita = dict(self._yerel_harita)
                eski_turler = dict(self._yerel_turler)
                eski_isaret = set(self.isaretsel_degiskenler)
                h_boy_yerel = max(8, self.tur_boyutu(h_tur))
                off_e = self._alan_ayir(h_boy_yerel)
                self._sonuc_alani_yukle(t_ptr, 8 + t_boy, h_tur, kopyala_dbt=True)
                self._kaydet_yerel(off_e, h_tur)
                self._yerel_harita[dugum.hata_adi] = off_e
                self._yerel_turler[dugum.hata_adi] = h_tur
                self.isaretsel_degiskenler.discard(dugum.hata_adi)
                if isinstance(dugum.sag, HataDondurDugumu):
                    self._deyim_uret(dugum.sag, kuresel_mi=False)
                else:
                    self._ifade_uret(dugum.sag, beklenen_tur=t_tur)
                    if (
                        isinstance(dugum.sag, DegiskenDugumu)
                        and dugum.sag.ad == dugum.hata_adi
                        and bilesik_bellek_turu_mu(t_tur, self.kaliplar)
                    ):
                        self._emit("    mov  rdi, rax")
                        self._emit(f"    call _p_kopya_{tur_etiketi(t_tur)}")
                self._yerel_harita = eski_harita
                self._yerel_turler = eski_turler
                self.isaretsel_degiskenler = eski_isaret
            self._emit(f"{lbl_son}:")
            self._yerel_ofset = eski_of
            return

        if isinstance(dugum, IcindeDugumu):
            self._icinde_uret(dugum)
            return

        if isinstance(dugum, BicimliMetinDugumu):
            if not dugum.parcalar:
                self._emit("    lea  rax, [rip + .LC_empty_str]")
                self._emit("    xor  edx, edx")
                return
            eski_of = self._yerel_ofset
            buf_off = self._alan_ayir(24)
            self._emit(f"    lea  rdi, [rbp - {buf_off}]")
            self._emit("    call _p_buf_init")
            for p in dugum.parcalar:
                if isinstance(p, str):
                    if p:
                        lbl, blen = self._metin_sabiti_etiketi(p)
                        self._emit(f"    lea  rdi, [rbp - {buf_off}]")
                        self._emit(f"    lea  rsi, [rip + {lbl}]")
                        self._yukle_imm64("rdx", blen)
                        self._emit("    call _p_buf_put_mem")
                else:
                    p_tur = self._etkin_tur(p)
                    p_tag = tur_etiketi(p_tur)
                    self._ifade_uret(p)
                    if p_tur == "metin":
                        self._emit("    mov  rsi, rax")
                        self._emit(f"    lea  rdi, [rbp - {buf_off}]")
                        self._emit("    call _p_buf_put_mem")
                    elif bilesik_bellek_turu_mu(p_tur, self.kaliplar):
                        self._emit("    mov  rdi, rax")
                        self._emit(f"    lea  rsi, [rbp - {buf_off}]")
                        self._emit("    xor  edx, edx")
                        self._emit(f"    call _p_temsil_{p_tag}")
                    elif ikili_yazmac_turu_mu(p_tur):
                        self._emit("    mov  rdi, rax")
                        self._emit("    mov  rsi, rdx")
                        self._emit(f"    lea  rdx, [rbp - {buf_off}]")
                        self._emit("    xor  ecx, ecx")
                        self._emit(f"    call _p_temsil_{p_tag}")
                    else:
                        self._emit("    mov  rdi, rax")
                        self._emit(f"    lea  rsi, [rbp - {buf_off}]")
                        self._emit("    xor  edx, edx")
                        self._emit(f"    call _p_temsil_{p_tag}")
            self._emit(f"    mov  rax, qword ptr [rbp - {buf_off}]")
            self._emit(f"    mov  rdx, qword ptr [rbp - {buf_off - 8}]")
            self._yerel_ofset = eski_of
            return

        if isinstance(dugum, KosulIfadesiDugumu):
            if dugum.varsayilan is None:
                raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: 'yoksa' dalı olmayan koşul ifadesi", satir=dugum.satir, sutun=dugum.sutun)
            hedef_tur = self._ham_tur(dugum)
            lbl_son = self._yeni_etiket("kosul_son")
            for k_d, v_d in dugum.dallar:
                lbl_next = self._yeni_etiket("kosul_dal")
                self._ifade_uret(k_d)
                self._emit("    test rax, rax")
                self._emit(f"    jz   {lbl_next}")
                self._ifade_uret(v_d, beklenen_tur=hedef_tur)
                self._emit(f"    jmp  {lbl_son}")
                self._emit(f"{lbl_next}:")
            self._ifade_uret(dugum.varsayilan, beklenen_tur=hedef_tur)
            self._emit(f"{lbl_son}:")
            return

        if isinstance(dugum, IslevCagrisiDugumu):
            self._cagri_uret(dugum)
            return

        raise PetekHatasi(
            f"Assembly arka ucunda henüz desteklenmiyor: {type(dugum).__name__}",
            satir=dugum.satir,
            sutun=dugum.sutun,
        )

    # -------------------------------------------------------------------------
    # Dilimleme ve Üyelik (içinde)
    # -------------------------------------------------------------------------
    def _dilim_uret(self, hedef_d, bas_d, bit_d, satir: int, sutun: int):
        h_tur = kanonik_tur(getattr(hedef_d, "statik_tur", ""))
        eski_of = self._yerel_ofset

        has_bas = 0 if (bas_d is None or isinstance(bas_d, BosDugumu)) else 1
        has_bit = 0 if (bit_d is None or isinstance(bit_d, BosDugumu)) else 1

        # Hedefin (veri_ptr, uzunluk) çiftini elde et
        t_ptr = self._alan_ayir(8)
        t_len = self._alan_ayir(8)
        if h_tur == "metin" or h_tur.startswith("kesit "):
            self._ifade_uret(hedef_d)
            self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_len}], rdx")
            elem_tag = None if h_tur == "metin" else tur_etiketi(h_tur[6:].strip())
        elif dizi_turu_mu(h_tur):
            elem_tag = tur_etiketi(h_tur[:-7].strip())
            if isinstance(hedef_d, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(hedef_d, "ortuk_donusum", None):
                self._ref_uret(hedef_d, is_write=False)
            else:
                self._ifade_uret(hedef_d)
            self._emit("    mov  rcx, qword ptr [rax + 0]")
            self._emit("    mov  rdx, qword ptr [rax + 8]")
            self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rcx")
            self._emit(f"    mov  qword ptr [rbp - {t_len}], rdx")
        elif m := re.match(r"^(\d+)\s+(.+)$", h_tur):
            N = int(m.group(1))
            elem_tag = tur_etiketi(m.group(2).strip())
            if isinstance(hedef_d, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(hedef_d, "ortuk_donusum", None):
                self._ref_uret(hedef_d, is_write=False)
            else:
                self._ifade_uret(hedef_d)
            self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_len}], {N}")
        else:
            raise PetekHatasi(f"Assembly arka ucunda dilimleme desteklenmiyor: {h_tur}", satir=satir, sutun=sutun)

        t_bas = self._alan_ayir(8)
        t_bit = self._alan_ayir(8)
        if has_bas:
            self._ifade_uret(bas_d)
            self._emit(f"    mov  qword ptr [rbp - {t_bas}], rax")
        else:
            self._emit(f"    mov  qword ptr [rbp - {t_bas}], 0")
        if has_bit:
            self._ifade_uret(bit_d)
            self._emit(f"    mov  qword ptr [rbp - {t_bit}], rax")
        else:
            self._emit(f"    mov  qword ptr [rbp - {t_bit}], 0")

        self._emit("    sub  rsp, 16")
        self._emit(f"    mov  qword ptr [rsp + 0], {satir}")
        self._emit(f"    mov  qword ptr [rsp + 8], {sutun}")
        self._emit(f"    mov  rdi, qword ptr [rbp - {t_ptr}]")
        self._emit(f"    mov  rsi, qword ptr [rbp - {t_len}]")
        self._emit(f"    mov  edx, {has_bas}")
        self._emit(f"    mov  rcx, qword ptr [rbp - {t_bas}]")
        self._emit(f"    mov  r8d, {has_bit}")
        self._emit(f"    mov  r9, qword ptr [rbp - {t_bit}]")
        if h_tur == "metin":
            self._emit("    call _p_metin_dilim")
        else:
            self._emit(f"    call _p_kesit_dilim_{elem_tag}")
        self._emit("    add  rsp, 16")
        self._yerel_ofset = eski_of

    def _icinde_uret(self, dugum):
        kol_tur = kanonik_tur(getattr(dugum.koleksiyon, "statik_tur", ""))
        eski_of = self._yerel_ofset
        if kol_tur == "metin":
            self._ifade_uret(dugum.eleman, beklenen_tur="metin")
            t_n0 = self._alan_ayir(8)
            t_n1 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_n0}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_n1}], rdx")
            self._ifade_uret(dugum.koleksiyon, beklenen_tur="metin")
            self._emit("    mov  rcx, rdx")
            self._emit("    mov  rdx, rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_n0}]")
            self._emit(f"    mov  rsi, qword ptr [rbp - {t_n1}]")
            self._emit("    call _p_metin_icinde")
            self._yerel_ofset = eski_of
            return

        if sozluk_turlerini_ayir(kol_tur) is not None:
            k_tur, _v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(kol_tur)
            self._ifade_uret(dugum.eleman, beklenen_tur=k_tur)
            t_k0 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_k0}], rax")
            if key_is_str:
                t_k1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_k1}], rdx")
            else:
                t_k1 = None
            if isinstance(dugum.koleksiyon, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.koleksiyon, "ortuk_donusum", None):
                self._ref_uret(dugum.koleksiyon, is_write=False)
            else:
                self._ifade_uret(dugum.koleksiyon)
            self._emit("    mov  rdi, rax")
            self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
            self._emit(f"    mov  rdx, qword ptr [rbp - {t_k0}]")
            if t_k1 is not None:
                self._emit(f"    mov  rcx, qword ptr [rbp - {t_k1}]")
            else:
                self._emit("    xor  ecx, ecx")
            self._emit("    call _p_sozluk_icinde")
            self._yerel_ofset = eski_of
            return

        if kol_tur.startswith("kesit "):
            elem_tur = kol_tur[6:].strip()
        elif dizi_turu_mu(kol_tur):
            elem_tur = kol_tur[:-7].strip()
        elif m := re.match(r"^(\d+)\s+(.+)$", kol_tur):
            elem_tur = m.group(2).strip()
        else:
            raise PetekHatasi(f"Assembly arka ucunda desteklenmiyor: '{kol_tur}' üzerinde içinde", satir=dugum.satir, sutun=dugum.sutun)

        if dbt_mi_tur(elem_tur, self.kaliplar):
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: bileşik elemanlı içinde", satir=dugum.satir, sutun=dugum.sutun)

        elem_tag = tur_etiketi(elem_tur)
        self._ifade_uret(dugum.eleman, beklenen_tur=elem_tur)
        if ikili_yazmac_turu_mu(elem_tur):
            t_e0 = self._alan_ayir(8)
            t_e1 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_e0}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_e1}], rdx")
        else:
            t_e0 = self._alan_ayir(8)
            t_e1 = None
            self._emit(f"    mov  qword ptr [rbp - {t_e0}], rax")

        if kol_tur.startswith("kesit "):
            self._ifade_uret(dugum.koleksiyon)
            # rax=veri, rdx=uzunluk
        elif dizi_turu_mu(kol_tur):
            if isinstance(dugum.koleksiyon, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.koleksiyon, "ortuk_donusum", None):
                self._ref_uret(dugum.koleksiyon, is_write=False)
            else:
                self._ifade_uret(dugum.koleksiyon)
            self._emit("    mov  rdx, qword ptr [rax + 8]")
            self._emit("    mov  rax, qword ptr [rax + 0]")
        else:
            N = int(re.match(r"^(\d+)\s+", kol_tur).group(1))
            if isinstance(dugum.koleksiyon, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(dugum.koleksiyon, "ortuk_donusum", None):
                self._ref_uret(dugum.koleksiyon, is_write=False)
            else:
                self._ifade_uret(dugum.koleksiyon)
            self._emit(f"    mov  edx, {N}")

        if ikili_yazmac_turu_mu(elem_tur):
            self._emit("    mov  rcx, rdx")
            self._emit("    mov  rdx, rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_e0}]")
            self._emit(f"    mov  rsi, qword ptr [rbp - {t_e1}]")
        else:
            self._emit("    mov  rsi, rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_e0}]")
        self._emit(f"    call _p_icinde_kesit_{elem_tag}")
        self._yerel_ofset = eski_of

    # -------------------------------------------------------------------------
    # İkili İşlemler, Donanım Bayraklı Aritmetik (jo/jc/idiv) ve Karşılaştırma
    # -------------------------------------------------------------------------
    def _ikili_islem_uret(self, dugum):
        islec = dugum.islec

        # 1. belki T == boş / != boş
        if isinstance(dugum.sag, BosDugumu) and islec in ("==", "!="):
            self._ifade_uret(dugum.sol)
            self._emit("    test rax, rax")
            self._emit("    sete al" if islec == "==" else "    setne al")
            self._emit("    movzx eax, al")
            return
        if isinstance(dugum.sol, BosDugumu) and islec in ("==", "!="):
            self._ifade_uret(dugum.sag)
            self._emit("    test rax, rax")
            self._emit("    sete al" if islec == "==" else "    setne al")
            self._emit("    movzx eax, al")
            return

        # 2. Kısa devreli mantıksal 've' / 'veya'
        if islec == "ve":
            lbl_f = self._yeni_etiket("ve_false")
            lbl_ok = self._yeni_etiket("ve_done")
            self._ifade_uret(dugum.sol)
            self._emit("    test rax, rax")
            self._emit(f"    jz   {lbl_f}")
            self._ifade_uret(dugum.sag)
            self._emit("    test rax, rax")
            self._emit("    setne al")
            self._emit("    movzx eax, al")
            self._emit(f"    jmp  {lbl_ok}")
            self._emit(f"{lbl_f}:")
            self._emit("    xor  eax, eax")
            self._emit(f"{lbl_ok}:")
            return

        if islec == "veya":
            lbl_t = self._yeni_etiket("veya_true")
            lbl_ok = self._yeni_etiket("veya_done")
            self._ifade_uret(dugum.sol)
            self._emit("    test rax, rax")
            self._emit(f"    jnz  {lbl_t}")
            self._ifade_uret(dugum.sag)
            self._emit("    test rax, rax")
            self._emit("    setne al")
            self._emit("    movzx eax, al")
            self._emit(f"    jmp  {lbl_ok}")
            self._emit(f"{lbl_t}:")
            self._emit("    mov  eax, 1")
            self._emit(f"{lbl_ok}:")
            return

        sol_tur = self._etkin_tur(dugum.sol)
        sag_tur = self._etkin_tur(dugum.sag)
        eski_of = self._yerel_ofset

        # 3. Metin işlemleri (+ ve karşılaştırmalar)
        if sol_tur == "metin" or sag_tur == "metin":
            self._ifade_uret(dugum.sol, beklenen_tur="metin")
            t_s0 = self._alan_ayir(8)
            t_s1 = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_s0}], rax")
            self._emit(f"    mov  qword ptr [rbp - {t_s1}], rdx")
            self._ifade_uret(dugum.sag, beklenen_tur="metin")
            self._emit("    mov  rcx, rdx")
            self._emit("    mov  rdx, rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_s0}]")
            self._emit(f"    mov  rsi, qword ptr [rbp - {t_s1}]")
            if islec == "+":
                self._emit("    call _p_metin_birlestir")
                self._yerel_ofset = eski_of
                return
            if islec in ("==", "!=", "<", "<=", ">", ">="):
                self._emit("    call _p_metin_karsilastir")
                self._emit("    cmp  rax, 0")
                set_map = {"==": "sete", "!=": "setne", "<": "setl", "<=": "setle", ">": "setg", ">=": "setge"}
                self._emit(f"    {set_map[islec]} al")
                self._emit("    movzx eax, al")
                self._yerel_ofset = eski_of
                return
            raise PetekHatasi(f"Assembly arka ucunda desteklenmiyor: metin üzerinde '{islec}'", satir=dugum.satir, sutun=dugum.sutun)

        # 4. Karşılaştırmalar
        if islec in ("==", "!=", "<", "<=", ">", ">="):
            hedef_cmp_tur = self._ortak_karsilastirma_turu(sol_tur, sag_tur)
            self._ifade_uret(dugum.sol, beklenen_tur=hedef_cmp_tur)
            t_lhs = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_lhs}], rax")
            self._ifade_uret(dugum.sag, beklenen_tur=hedef_cmp_tur)
            self._emit("    mov  rcx, rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_lhs}]")
            self._karsilastirma_uret(islec, hedef_cmp_tur, sol_tur, sag_tur)
            self._yerel_ofset = eski_of
            return

        # 5. Aritmetik (+, -, *, /, //, %, ^)
        sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
        if islec == "/":
            op_tur = "gerçek32" if sonuc_tur in ("gerçek32", "gercek32") else "gerçek64"
        else:
            op_tur = sonuc_tur

        self._ifade_uret(dugum.sol, beklenen_tur=op_tur)
        t_lhs = self._alan_ayir(8)
        self._emit(f"    mov  qword ptr [rbp - {t_lhs}], rax")
        # Üs almada üs negatif olabilir; taban doğal iken üs tam olabilir
        sag_bek = op_tur if islec != "**" else (sag_tur if op_tur in DOGAL_TAM_TURLER and sag_tur in ISARETLI_TAM_TURLER else op_tur)
        self._ifade_uret(dugum.sag, beklenen_tur=sag_bek)
        self._emit("    mov  rcx, rax")
        self._emit(f"    mov  rax, qword ptr [rbp - {t_lhs}]")
        self._ikili_aritmetik_uret(islec, op_tur, dugum.satir, dugum.sutun)
        self._yerel_ofset = eski_of

    def _ortak_karsilastirma_turu(self, t1: str, t2: str) -> str:
        k1, k2 = kanonik_tur(t1), kanonik_tur(t2)
        if k1 in ("gerçek64", "gerçek", "gercek64", "gercek") or k2 in ("gerçek64", "gerçek", "gercek64", "gercek"):
            return "gerçek64"
        if k1 in ("gerçek32", "gercek32") and k2 in ("gerçek32", "gercek32"):
            return "gerçek32"
        if k1 in ("gerçek32", "gercek32") or k2 in ("gerçek32", "gercek32"):
            return "gerçek64"
        if k1 in DOGAL_TAM_TURLER and k2 in DOGAL_TAM_TURLER:
            return "doğal64"
        if k1 in ("karakter", "mantık") and k2 in ("karakter", "mantık"):
            return "doğal64"
        if (k1 in ("doğal64", "doğal", "boyut") and k2 in ISARETLI_TAM_TURLER) or (
            k2 in ("doğal64", "doğal", "boyut") and k1 in ISARETLI_TAM_TURLER
        ):
            return ""  # Karma 64-bit işaretli/doğal — özel karşılaştırma
        return "tam64"

    def _karsilastirma_uret(self, islec: str, cmp_tur: str, sol_tur: str, sag_tur: str):
        """rax (sol) ile rcx (sağ) değerlerini karşılaştırıp 0/1 sonucunu rax'e yazar."""
        if cmp_tur == "gerçek64":
            self._emit("    movq xmm0, rax")
            self._emit("    movq xmm1, rcx")
            if islec == "==":
                self._emit("    ucomisd xmm0, xmm1")
                self._emit("    sete al")
                self._emit("    setnp cl")
                self._emit("    and  al, cl")
                self._emit("    movzx eax, al")
            elif islec == "!=":
                self._emit("    ucomisd xmm0, xmm1")
                self._emit("    setne al")
                self._emit("    setp cl")
                self._emit("    or   al, cl")
                self._emit("    movzx eax, al")
            elif islec == "<":
                self._emit("    ucomisd xmm1, xmm0")
                self._emit("    seta al")
                self._emit("    movzx eax, al")
            elif islec == "<=":
                self._emit("    ucomisd xmm1, xmm0")
                self._emit("    setae al")
                self._emit("    movzx eax, al")
            elif islec == ">":
                self._emit("    ucomisd xmm0, xmm1")
                self._emit("    seta al")
                self._emit("    movzx eax, al")
            elif islec == ">=":
                self._emit("    ucomisd xmm0, xmm1")
                self._emit("    setae al")
                self._emit("    movzx eax, al")
            return

        if cmp_tur == "gerçek32":
            self._emit("    movd xmm0, eax")
            self._emit("    movd xmm1, ecx")
            if islec == "==":
                self._emit("    ucomiss xmm0, xmm1")
                self._emit("    sete al")
                self._emit("    setnp cl")
                self._emit("    and  al, cl")
                self._emit("    movzx eax, al")
            elif islec == "!=":
                self._emit("    ucomiss xmm0, xmm1")
                self._emit("    setne al")
                self._emit("    setp cl")
                self._emit("    or   al, cl")
                self._emit("    movzx eax, al")
            elif islec == "<":
                self._emit("    ucomiss xmm1, xmm0")
                self._emit("    seta al")
                self._emit("    movzx eax, al")
            elif islec == "<=":
                self._emit("    ucomiss xmm1, xmm0")
                self._emit("    setae al")
                self._emit("    movzx eax, al")
            elif islec == ">":
                self._emit("    ucomiss xmm0, xmm1")
                self._emit("    seta al")
                self._emit("    movzx eax, al")
            elif islec == ">=":
                self._emit("    ucomiss xmm0, xmm1")
                self._emit("    setae al")
                self._emit("    movzx eax, al")
            return

        if cmp_tur == "":
            # Karma işaretli/doğal64
            sol_s = kanonik_tur(sol_tur) in ISARETLI_TAM_TURLER
            lbl_neg = self._yeni_etiket("mcmp_neg")
            lbl_ok = self._yeni_etiket("mcmp_ok")
            if sol_s:
                self._emit("    test rax, rax")
                self._emit(f"    js   {lbl_neg}")
                self._emit("    cmp  rax, rcx")
                u_map = {"==": "sete", "!=": "setne", "<": "setb", "<=": "setbe", ">": "seta", ">=": "setae"}
                self._emit(f"    {u_map[islec]} al")
                self._emit("    movzx eax, al")
                self._emit(f"    jmp  {lbl_ok}")
                self._emit(f"{lbl_neg}:")
                val_neg = 1 if islec in ("!=", "<", "<=") else 0
                self._emit(f"    mov  eax, {val_neg}")
                self._emit(f"{lbl_ok}:")
            else:
                self._emit("    test rcx, rcx")
                self._emit(f"    js   {lbl_neg}")
                self._emit("    cmp  rax, rcx")
                u_map = {"==": "sete", "!=": "setne", "<": "setb", "<=": "setbe", ">": "seta", ">=": "setae"}
                self._emit(f"    {u_map[islec]} al")
                self._emit("    movzx eax, al")
                self._emit(f"    jmp  {lbl_ok}")
                self._emit(f"{lbl_neg}:")
                val_neg = 1 if islec in ("!=", ">", ">=") else 0
                self._emit(f"    mov  eax, {val_neg}")
                self._emit(f"{lbl_ok}:")
            return

        self._emit("    cmp  rax, rcx")
        if cmp_tur == "doğal64":
            u_map = {"==": "sete", "!=": "setne", "<": "setb", "<=": "setbe", ">": "seta", ">=": "setae"}
            self._emit(f"    {u_map[islec]} al")
        else:
            s_map = {"==": "sete", "!=": "setne", "<": "setl", "<=": "setle", ">": "setg", ">=": "setge"}
            self._emit(f"    {s_map[islec]} al")
        self._emit("    movzx eax, al")

    def _ikili_aritmetik_uret(self, islec: str, tur_str: str, satir: int, sutun: int):
        """
        rax (a) ve rcx (b) üzerinde tur_str türünde donanım bayraklı aritmetik uygular.
        Sonucu rax'e yazar.
        """
        k = kanonik_tur(tur_str)

        # --- GERÇEK64 ---
        if k in ("gerçek64", "gerçek", "gercek64", "gercek"):
            self._emit("    movq xmm0, rax")
            self._emit("    movq xmm1, rcx")
            if islec == "+":
                self._emit("    addsd xmm0, xmm1")
                self._emit("    movq rax, xmm0")
            elif islec == "-":
                self._emit("    subsd xmm0, xmm1")
                self._emit("    movq rax, xmm0")
            elif islec == "*":
                self._emit("    mulsd xmm0, xmm1")
                self._emit("    movq rax, xmm0")
            elif islec == "/":
                lbl_ok = self._yeni_etiket("fdiv_ok")
                lbl_tz = self._yeni_etiket("fdiv_tz")
                self._emit("    xorpd xmm2, xmm2")
                self._emit("    ucomisd xmm1, xmm2")
                self._emit(f"    jp   {lbl_ok}")
                self._emit(f"    je   {lbl_tz}")
                self._emit(f"{lbl_ok}:")
                self._emit("    divsd xmm0, xmm1")
                self._emit("    movq rax, xmm0")
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    f"    mov  edi, {satir}",
                    f"    mov  esi, {sutun}",
                    "    call _p_tuzak_sifira_bolme",
                ])
            elif islec == "//":
                self._emit(f"    mov  edi, {satir}")
                self._emit(f"    mov  esi, {sutun}")
                self._emit("    call _p_taban_bol_g64")
            elif islec == "%":
                self._emit(f"    mov  edi, {satir}")
                self._emit(f"    mov  esi, {sutun}")
                self._emit("    call _p_taban_kalan_g64")
            elif islec == "**":
                self._emit("    call pow")
                self._emit("    movq rax, xmm0")
            else:
                raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen gerçek64 işleci: {islec}", satir=satir, sutun=sutun)
            return

        # --- GERÇEK32 ---
        if k in ("gerçek32", "gercek32"):
            self._emit("    movd xmm0, eax")
            self._emit("    movd xmm1, ecx")
            if islec == "+":
                self._emit("    addss xmm0, xmm1")
                self._emit("    movd eax, xmm0")
            elif islec == "-":
                self._emit("    subss xmm0, xmm1")
                self._emit("    movd eax, xmm0")
            elif islec == "*":
                self._emit("    mulss xmm0, xmm1")
                self._emit("    movd eax, xmm0")
            elif islec == "/":
                lbl_ok = self._yeni_etiket("f32div_ok")
                lbl_tz = self._yeni_etiket("f32div_tz")
                self._emit("    xorps xmm2, xmm2")
                self._emit("    ucomiss xmm1, xmm2")
                self._emit(f"    jp   {lbl_ok}")
                self._emit(f"    je   {lbl_tz}")
                self._emit(f"{lbl_ok}:")
                self._emit("    divss xmm0, xmm1")
                self._emit("    movd eax, xmm0")
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    f"    mov  edi, {satir}",
                    f"    mov  esi, {sutun}",
                    "    call _p_tuzak_sifira_bolme",
                ])
            elif islec == "//":
                self._emit("    cvtss2sd xmm0, xmm0")
                self._emit("    cvtss2sd xmm1, xmm1")
                self._emit(f"    mov  edi, {satir}")
                self._emit(f"    mov  esi, {sutun}")
                self._emit("    call _p_taban_bol_g64")
                self._emit("    cvtsd2ss xmm0, xmm0")
                self._emit("    movd eax, xmm0")
            elif islec == "%":
                self._emit("    cvtss2sd xmm0, xmm0")
                self._emit("    cvtss2sd xmm1, xmm1")
                self._emit(f"    mov  edi, {satir}")
                self._emit(f"    mov  esi, {sutun}")
                self._emit("    call _p_taban_kalan_g64")
                self._emit("    cvtsd2ss xmm0, xmm0")
                self._emit("    movd eax, xmm0")
            elif islec == "**":
                self._emit("    cvtss2sd xmm0, xmm0")
                self._emit("    cvtss2sd xmm1, xmm1")
                self._emit("    call pow")
                self._emit("    cvtsd2ss xmm0, xmm0")
                self._emit("    movd eax, xmm0")
            else:
                raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen gerçek32 işleci: {islec}", satir=satir, sutun=sutun)
            return

        # --- İŞARETLİ TAM SAYILAR (tam8, tam16, tam32, tam64) — Donanım OF ('jo') ---
        tinfo = self._tinfo_sembolu(k)
        alt_val, ust_val = SABIT_GENISLIK_ARALIKLARI.get(k, (-9223372036854775808, 9223372036854775807))

        if k in ISARETLI_TAM_TURLER:
            if islec in ("+", "-", "*"):
                op_kod = {"+": 1, "-": 2, "*": 3}[islec]
                lbl_tz = self._yeni_etiket("jo_tasma")
                self._emit("    mov  r8, rax")
                if k == "tam8":
                    if islec == "+":
                        self._emit("    add  al, cl")
                    elif islec == "-":
                        self._emit("    sub  al, cl")
                    else:
                        self._emit("    imul cl")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsx rax, al")
                elif k == "tam16":
                    if islec == "+":
                        self._emit("    add  ax, cx")
                    elif islec == "-":
                        self._emit("    sub  ax, cx")
                    else:
                        self._emit("    imul ax, cx")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsx rax, ax")
                elif k == "tam32":
                    if islec == "+":
                        self._emit("    add  eax, ecx")
                    elif islec == "-":
                        self._emit("    sub  eax, ecx")
                    else:
                        self._emit("    imul eax, ecx")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsxd rax, eax")
                else:
                    if islec == "+":
                        self._emit("    add  rax, rcx")
                    elif islec == "-":
                        self._emit("    sub  rax, rcx")
                    else:
                        self._emit("    imul rax, rcx")
                    self._emit(f"    jo   {lbl_tz}")
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    f"    mov  edi, {op_kod}",
                    "    mov  rsi, r8",
                    "    mov  rdx, rcx",
                    f"    lea  rcx, [rip + {tinfo}]",
                    f"    mov  r8d, {satir}",
                    f"    mov  r9d, {sutun}",
                    "    call _p_tuzak_tasma_isaretli",
                ])
                return

            if islec in ("//", "%"):
                lbl_div0 = self._yeni_etiket("div0_tz")
                lbl_done = self._yeni_etiket("div_done")
                lbl_fl_ok = self._yeni_etiket("fl_ok")
                self._emit("    test rcx, rcx")
                self._emit(f"    jz   {lbl_div0}")
                self._tuzak_ekle([
                    f"{lbl_div0}:",
                    f"    mov  edi, {satir}",
                    f"    mov  esi, {sutun}",
                    "    call _p_tuzak_sifira_bolme",
                ])
                # alt_val // -1 taşması veya alt_val % -1 == 0 kontrolü
                lbl_not_min = self._yeni_etiket("not_min")
                self._emit("    cmp  rcx, -1")
                self._emit(f"    jne  {lbl_not_min}")
                self._yukle_imm64("r9", alt_val)
                self._emit("    cmp  rax, r9")
                self._emit(f"    jne  {lbl_not_min}")
                if islec == "//":
                    lbl_ovf = self._yeni_etiket("div_ovf_tz")
                    self._emit("    mov  r8, rax")
                    self._emit(f"    jmp  {lbl_ovf}")
                    self._tuzak_ekle([
                        f"{lbl_ovf}:",
                        "    mov  edi, 4",
                        "    mov  rsi, r8",
                        "    mov  rdx, -1",
                        f"    lea  rcx, [rip + {tinfo}]",
                        f"    mov  r8d, {satir}",
                        f"    mov  r9d, {sutun}",
                        "    call _p_tuzak_tasma_isaretli",
                    ])
                else:
                    self._emit("    xor  eax, eax")
                    self._emit(f"    jmp  {lbl_done}")
                self._emit(f"{lbl_not_min}:")
                self._emit("    cqo")
                self._emit("    idiv rcx")
                # K4: Tabana yuvarlayan bölme ve kalan düzeltmesi
                self._emit("    test rdx, rdx")
                self._emit(f"    jz   {lbl_fl_ok}")
                self._emit("    mov  r9, rdx")
                self._emit("    xor  r9, rcx")
                self._emit(f"    jns  {lbl_fl_ok}")
                if islec == "//":
                    self._emit("    dec  rax")
                else:
                    self._emit("    add  rdx, rcx")
                self._emit(f"{lbl_fl_ok}:")
                if islec == "%":
                    self._emit("    mov  rax, rdx")
                self._emit(f"{lbl_done}:")
                return

            if islec == "**":
                self._emit("    sub  rsp, 16")
                self._emit(f"    mov  qword ptr [rsp + 0], {sutun}")
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rcx")
                self._yukle_imm64("rdx", alt_val)
                self._yukle_imm64("rcx", ust_val)
                self._emit(f"    lea  r8, [rip + {tinfo}]")
                self._emit(f"    mov  r9d, {satir}")
                self._emit("    call _p_us_isaretli")
                self._emit("    add  rsp, 16")
                return

            raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen işaretli işleç: {islec}", satir=satir, sutun=sutun)

        # --- DOĞAL SAYILAR (doğal8, doğal16, doğal32, doğal64, boyut) — Donanım CF ('jc') ---
        if k in DOGAL_TAM_TURLER:
            if islec in ("+", "-", "*"):
                op_kod = {"+": 1, "-": 2, "*": 3}[islec]
                lbl_tz = self._yeni_etiket("jc_tasma")
                self._emit("    mov  r8, rax")
                if k in ("doğal8", "bayt"):
                    if islec == "+":
                        self._emit("    add  al, cl")
                    elif islec == "-":
                        self._emit("    sub  al, cl")
                    else:
                        self._emit("    mul  cl")
                    self._emit(f"    jc   {lbl_tz}")
                    self._emit("    movzx eax, al")
                elif k == "doğal16":
                    if islec == "+":
                        self._emit("    add  ax, cx")
                    elif islec == "-":
                        self._emit("    sub  ax, cx")
                    else:
                        self._emit("    mul  cx")
                    self._emit(f"    jc   {lbl_tz}")
                    self._emit("    movzx eax, ax")
                elif k == "doğal32":
                    if islec == "+":
                        self._emit("    add  eax, ecx")
                    elif islec == "-":
                        self._emit("    sub  eax, ecx")
                    else:
                        self._emit("    mul  ecx")
                    self._emit(f"    jc   {lbl_tz}")
                else:
                    if islec == "+":
                        self._emit("    add  rax, rcx")
                    elif islec == "-":
                        self._emit("    sub  rax, rcx")
                    else:
                        self._emit("    mul  rcx")
                    self._emit(f"    jc   {lbl_tz}")
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    f"    mov  edi, {op_kod}",
                    "    mov  rsi, r8",
                    "    mov  rdx, rcx",
                    f"    lea  rcx, [rip + {tinfo}]",
                    f"    mov  r8d, {satir}",
                    f"    mov  r9d, {sutun}",
                    "    call _p_tuzak_tasma_dogal",
                ])
                return

            if islec in ("//", "%"):
                lbl_div0 = self._yeni_etiket("udiv0_tz")
                self._emit("    test rcx, rcx")
                self._emit(f"    jz   {lbl_div0}")
                self._tuzak_ekle([
                    f"{lbl_div0}:",
                    f"    mov  edi, {satir}",
                    f"    mov  esi, {sutun}",
                    "    call _p_tuzak_sifira_bolme",
                ])
                self._emit("    xor  edx, edx")
                self._emit("    div  rcx")
                if islec == "%":
                    self._emit("    mov  rax, rdx")
                return

            if islec == "**":
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rcx")
                self._yukle_imm64("rdx", ust_val)
                self._emit(f"    lea  rcx, [rip + {tinfo}]")
                self._emit(f"    mov  r8d, {satir}")
                self._emit(f"    mov  r9d, {sutun}")
                self._emit("    call _p_us_dogal")
                return

            raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen doğal işleç: {islec}", satir=satir, sutun=sutun)

        raise PetekHatasi(f"Assembly arka ucunda desteklenmeyen aritmetik türü: {tur_str}", satir=satir, sutun=sutun)

    # -------------------------------------------------------------------------
    # Çağrı, Hal Ekli Parametre Eşleme (arguman_adini_coz), Yerleşikler ve UFCS
    # -------------------------------------------------------------------------
    def _argumanlari_coz(self, raw_args, param_adlari, islev_adi, satir, sutun, tur_adi=None):
        """
        Hal ekli serbest sıra argümanlarını (calisma.arguman_adini_coz / hal_eki_parametre_esle)
        parametre yuvalarına bağlar. Önce adlı argümanlar, sonra konumsallar yerleştirilir.
        """
        resolved = [None] * len(param_adlari)
        konumsallar = []

        for arg in raw_args:
            if isinstance(arg, AdliArgumanDugumu):
                hedef_p, ipucu = arguman_adini_coz(arg.ad, param_adlari, islev_adi=islev_adi, tur_adi=tur_adi)
                if hedef_p is None:
                    raise PetekHatasi(
                        f"'{islev_adi}' içinde '{arg.ad}' adlı bir parametre/alan yok. {ipucu or ''}",
                        satir=arg.satir,
                        sutun=arg.sutun,
                    )
                idx = param_adlari.index(hedef_p)
                if resolved[idx] is not None:
                    raise PetekHatasi(
                        f"'{hedef_p}' parametresine birden fazla değer verildi.",
                        satir=arg.satir,
                        sutun=arg.sutun,
                    )
                resolved[idx] = arg.deger
            else:
                konumsallar.append(arg)

        pos_idx = 0
        for arg in konumsallar:
            while pos_idx < len(param_adlari) and resolved[pos_idx] is not None:
                pos_idx += 1
            if pos_idx >= len(param_adlari):
                raise PetekHatasi(
                    f"'{islev_adi}' en fazla {len(param_adlari)} argüman alabilir.",
                    satir=satir,
                    sutun=sutun,
                )
            resolved[pos_idx] = arg
            pos_idx += 1

        return resolved

    def _cagri_yap(self, hedef_etiket: str, kelime_slotlari: list[int]):
        """
        kelime_slotlari: her biri 64-bitlik argüman kelimesinin [rbp - off] ofseti.
        İlk 6 kelimeyi rdi..r9'a, kalanları 16 bayt hizalı yığıta yükleyip hedef_etiket'i çağırır.
        """
        n = len(kelime_slotlari)
        ekstra = max(0, n - 6)
        stack_bytes = ((ekstra * 8 + 15) // 16) * 16
        if stack_bytes > 0:
            self._emit(f"    sub  rsp, {stack_bytes}")
            for i in range(ekstra):
                off = kelime_slotlari[6 + i]
                self._emit(f"    mov  rax, qword ptr [rbp - {off}]")
                self._emit(f"    mov  qword ptr [rsp + {i * 8}], rax")
        for i in range(min(6, n)):
            off = kelime_slotlari[i]
            self._emit(f"    mov  {ARG_REGS[i]}, qword ptr [rbp - {off}]")
        self._emit(f"    call {hedef_etiket}")
        if stack_bytes > 0:
            self._emit(f"    add  rsp, {stack_bytes}")

    def _arguman_kelimelerini_hazirla(self, arg_spec_listesi: list[tuple]) -> list[int]:
        """
        arg_spec_listesi: [(dugum, p_tur, is_dbt, is_deg), ...]
        Her argümanı değerlendirip geçici yuvaya kaydeder; 64-bit kelime ofsetleri listesini döner.
        """
        kelimeler = []
        for a_dugum, p_tur, is_dbt, is_deg in arg_spec_listesi:
            if is_deg:
                # Türkçe Morfolojik Erişim Kipi: hedef bellek adresi (64-bit işaretçi) geçirilir
                self._ref_uret(a_dugum, is_write=True)
                off = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {off}], rax")
                kelimeler.append(off)
            elif is_dbt or p_tur == "Bölge":
                if (
                    isinstance(a_dugum, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu))
                    and not getattr(a_dugum, "ortuk_donusum", None)
                    and not (self._sikisik_kalip_erisim_mi(a_dugum) and re.match(r"^\d+\s+", kanonik_tur(p_tur)))
                ):
                    self._ref_uret(a_dugum, is_write=False)
                else:
                    self._ifade_uret(a_dugum, beklenen_tur=p_tur)
                off = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {off}], rax")
                kelimeler.append(off)
            elif ikili_yazmac_turu_mu(p_tur):
                self._ifade_uret(a_dugum, beklenen_tur=p_tur)
                off0 = self._alan_ayir(8)
                off1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {off0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {off1}], rdx")
                kelimeler.append(off0)
                kelimeler.append(off1)
            else:
                self._ifade_uret(a_dugum, beklenen_tur=p_tur)
                off = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {off}], rax")
                kelimeler.append(off)
        return kelimeler

    def _kalip_yapici_uret(self, kalip_ad: str, dugum, eski_of: int):
        kal = self.kaliplar[kalip_ad]
        c_kad = asm_ad_parcasi(kalip_ad)
        islev_adi = kal.ad
        sikisik_mi = bool(getattr(kal, "sikisik", False))
        boyut = self.tur_boyutu(kalip_ad)
        self._emit(f"    mov  edi, {boyut}")
        self._emit("    call _p_arena_alloc")
        t_kal = self._alan_ayir(8)
        t_slot = self._alan_ayir(8)
        self._emit(f"    mov  qword ptr [rbp - {t_kal}], rax")
        self._emit("    mov  rdi, rax")
        self._emit("    xor  esi, esi")
        self._emit(f"    mov  edx, {boyut}")
        self._emit("    call memset")

        alan_ofsetleri = []
        if sikisik_mi:
            _, _, yerlesim = self.kalip_duzeni(kalip_ad)
            for idx_y, (_a_ad, a_tur_raw, a_off, _a_boy) in enumerate(yerlesim):
                alan_ofsetleri.append((kal.alanlar[idx_y], kanonik_tur(a_tur_raw), a_off))
        else:
            cur_off = 0
            for alan in kal.alanlar:
                a_tur = self._alan_turu(alan)
                alan_ofsetleri.append((alan, a_tur, cur_off))
                cur_off += self.tur_boyutu(a_tur)

        kur_m = next((m for m in kal.metotlar if m.ad == "kur"), None)
        if kur_m:
            for alan, a_tur, ofset in alan_ofsetleri:
                if alan.deger is not None:
                    self._ifade_uret(alan.deger, beklenen_tur=a_tur)
                    self._emit(f"    mov  r10, qword ptr [rbp - {t_kal}]")
                    if ofset > 0:
                        self._emit(f"    add  r10, {ofset}")
                    self._emit(f"    mov  qword ptr [rbp - {t_slot}], r10")
                    if sikisik_mi:
                        self._kaydet_sikisik_adrese(t_slot, a_tur)
                    else:
                        self._kaydet_adrese(t_slot, a_tur)

            kur_params = [p for p in kur_m.parametreler if p not in ("bu", "kendisi")]
            resolved = self._argumanlari_coz(dugum.argumanlar, kur_params, islev_adi, dugum.satir, dugum.sutun)
            kur_defaults = kur_m.varsayilanlar or {}
            kur_p_degisir = getattr(kur_m, "parametre_degisir", {}) or {}

            kelimeler = [t_kal]
            ek_specs = []
            for idx, p_ad in enumerate(kur_params):
                val_arg = resolved[idx] if resolved[idx] is not None else kur_defaults.get(p_ad)
                if val_arg is None:
                    raise PetekHatasi(f"'{islev_adi}' kurucusunun '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                p_tur_str = self._islev_param_turu(kur_m, p_ad)
                ek_specs.append((val_arg, p_tur_str, dbt_mi_tur(p_tur_str, self.kaliplar), bool(kur_p_degisir.get(p_ad, False))))
            kelimeler.extend(self._arguman_kelimelerini_hazirla(ek_specs))
            self._cagri_yap(f"_p_kalip_{c_kad}_kur", kelimeler)
        else:
            alan_adlari = [a.ad for a in kal.alanlar]
            resolved = self._argumanlari_coz(dugum.argumanlar, alan_adlari, islev_adi, dugum.satir, dugum.sutun, tur_adi="kalıbının")
            for idx, (alan, a_tur, ofset) in enumerate(alan_ofsetleri):
                val_d = resolved[idx] if resolved[idx] is not None else alan.deger
                if val_d is None:
                    raise PetekHatasi(f"'{islev_adi}' kalıbının '{alan.ad}' alanı için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                self._ifade_uret(val_d, beklenen_tur=a_tur)
                self._emit(f"    mov  r10, qword ptr [rbp - {t_kal}]")
                if ofset > 0:
                    self._emit(f"    add  r10, {ofset}")
                self._emit(f"    mov  qword ptr [rbp - {t_slot}], r10")
                if sikisik_mi:
                    self._kaydet_sikisik_adrese(t_slot, a_tur)
                else:
                    self._kaydet_adrese(t_slot, a_tur)

        self._emit(f"    mov  rax, qword ptr [rbp - {t_kal}]")
        self._yerel_ofset = eski_of

    def _kullanici_islev_cagrisi_uret(self, imza_key, raw_args, dugum, eski_of: int):
        _mk, islev_adi = imza_key
        _donus_tur, params, varsayilanlar, etiket = self.islev_imzalari[imza_key]
        param_adlari = [p[0] for p in params]
        resolved = self._argumanlari_coz(raw_args, param_adlari, islev_adi, dugum.satir, dugum.sutun)
        arg_specs = []
        for idx, (p_ad, p_tur, is_dbt, is_deg) in enumerate(params):
            val_arg = resolved[idx] if resolved[idx] is not None else varsayilanlar.get(p_ad)
            if val_arg is None:
                raise PetekHatasi(f"'{islev_adi}' işlevinin '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
            arg_specs.append((val_arg, p_tur, is_dbt, is_deg))
        kelimeler = self._arguman_kelimelerini_hazirla(arg_specs)
        self._cagri_yap(etiket, kelimeler)
        self._yerel_ofset = eski_of

    def _cagri_uret(self, dugum):
        eski_of = self._yerel_ofset

        # 0. Modül üye çağrısı (m.topla(...), m.Vektor(...))
        mc = getattr(dugum, "modul_cagrisi", None)
        if mc is not None:
            mod_obj, uye_ad, uye_sem = mc
            if isinstance(uye_sem, KalipSembolu):
                kalip_ad = uye_sem.ad if uye_sem.ad in self.kaliplar else f"{mod_obj.kimlik}.{uye_ad}"
                self._kalip_yapici_uret(kalip_ad, dugum, eski_of)
                return
            if (mod_obj.kimlik, uye_ad) in self.islev_imzalari:
                self._kullanici_islev_cagrisi_uret((mod_obj.kimlik, uye_ad), list(dugum.argumanlar), dugum, eski_of)
                return

        ufcs_alici = None
        if isinstance(dugum.hedef, NitelikErisimDugumu):
            ufcs_alici = dugum.hedef.hedef
            islev_adi = dugum.hedef.nitelik
        elif isinstance(dugum.hedef, DegiskenDugumu):
            islev_adi = dugum.hedef.ad
        else:
            raise PetekHatasi("Assembly arka ucunda henüz desteklenmiyor: dinamik işlev çağrısı", satir=dugum.satir, sutun=dugum.sutun)

        mk = self._aktif_modul_kimlik()

        # 1. UFCS Bölge ve Kalıp Metot Çağrısı
        if ufcs_alici is not None:
            alici_tur = kanonik_tur(getattr(ufcs_alici, "statik_tur", ""))
            if alici_tur == "Bölge":
                m_norm = turkce_kucuk(islev_adi)
                if m_norm in ("sıfırla", "sifirla"):
                    self._ref_uret(ufcs_alici, is_write=True)
                    self._emit("    mov  rdi, rax")
                    self._emit("    call _p_bolge_sifirla")
                    self._emit("    xor  eax, eax")
                    self._yerel_ofset = eski_of
                    return
                if m_norm in ("kullanılan", "kullanilan"):
                    self._ref_uret(ufcs_alici, is_write=False)
                    self._emit("    mov  rdi, rax")
                    self._emit("    call _p_bolge_kullanilan")
                    self._yerel_ofset = eski_of
                    return
                if m_norm == "aktif_mi":
                    self._ref_uret(ufcs_alici, is_write=False)
                    self._emit("    mov  rdi, rax")
                    self._emit("    call _p_bolge_aktif_mi")
                    self._yerel_ofset = eski_of
                    return
            if alici_tur in self.kaliplar:
                kal = self.kaliplar[alici_tur]
                c_kad = asm_ad_parcasi(alici_tur)
                if islev_adi == "kopya":
                    if isinstance(ufcs_alici, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(ufcs_alici, "ortuk_donusum", None):
                        self._ref_uret(ufcs_alici, is_write=False)
                    else:
                        self._ifade_uret(ufcs_alici)
                    self._emit("    mov  rdi, rax")
                    self._emit(f"    call _p_kopya_kalip_{c_kad}")
                    self._yerel_ofset = eski_of
                    return

                m_dugum = next((m for m in kal.metotlar if m.ad == islev_adi), None)
                if m_dugum:
                    is_mut = islev_adi in self.kalip_degistiren_metotlar.get(alici_tur, set())
                    m_params = [p for p in m_dugum.parametreler if p not in ("bu", "kendisi")]
                    resolved = self._argumanlari_coz(dugum.argumanlar, m_params, islev_adi, dugum.satir, dugum.sutun)
                    m_defaults = m_dugum.varsayilanlar or {}
                    p_degisir = getattr(m_dugum, "parametre_degisir", {}) or {}

                    arg_specs = [(ufcs_alici, alici_tur, True, is_mut)]
                    for idx, p_ad in enumerate(m_params):
                        val_arg = resolved[idx] if resolved[idx] is not None else m_defaults.get(p_ad)
                        if val_arg is None:
                            raise PetekHatasi(f"'{islev_adi}' metodunun '{p_ad}' parametresi için değer verilmedi.", satir=dugum.satir, sutun=dugum.sutun)
                        p_tur_str = self._islev_param_turu(m_dugum, p_ad)
                        is_deg = bool(p_degisir.get(p_ad, False))
                        is_dbt = dbt_mi_tur(p_tur_str, self.kaliplar)
                        arg_specs.append((val_arg, p_tur_str, is_dbt, is_deg))

                    kelimeler = self._arguman_kelimelerini_hazirla(arg_specs)
                    self._cagri_yap(f"_p_kalip_{c_kad}_{asm_ad_parcasi(islev_adi)}", kelimeler)
                    self._yerel_ofset = eski_of
                    return

        # 2. Kalıp Yapıcı (Constructor) Çağrısı
        if ufcs_alici is None:
            yerel_kalip = f"{mk}.{islev_adi}" if (mk and f"{mk}.{islev_adi}" in self.kaliplar) else (islev_adi if islev_adi in self.kaliplar else None)
            if yerel_kalip is not None:
                self._kalip_yapici_uret(yerel_kalip, dugum, eski_of)
                return

        # 3. Kullanıcı İşlevi Önceliği (denetle.py ile uyumlu)
        raw_args = ([ufcs_alici] if ufcs_alici is not None else []) + list(dugum.argumanlar)

        if (mk, islev_adi) in self.islev_imzalari:
            self._kullanici_islev_cagrisi_uret((mk, islev_adi), raw_args, dugum, eski_of)
            return

        # 4. Yerleşikler
        def _arg0(i):
            a = raw_args[i]
            return a.deger if isinstance(a, AdliArgumanDugumu) else a

        if islev_adi in ("Bölge", "Bolge") and ufcs_alici is None:
            t_bg = self._alan_ayir(32)
            self._emit(f"    lea  rdi, [rbp - {t_bg}]")
            self._emit("    call _p_bolge_ac")
            return

        if islev_adi == "bayt_boyutu":
            boyut = int(getattr(dugum, "hesaplanan_bayt_boyutu", 8))
            if ufcs_alici is not None:
                self._ifade_uret(ufcs_alici)
            elif not getattr(dugum, "bayt_boyutu_tur_mu", False) and dugum.argumanlar:
                self._ifade_uret(_arg0(0))
            self._yukle_imm64("rax", boyut)
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("yazdır", "yazdir"):
            self._yazdir_uret(dugum)
            self._emit("    xor  eax, eax")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("doğrula", "dogrula"):
            self._ifade_uret(_arg0(0))
            t_k = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_k}], rax")
            if len(raw_args) > 1:
                self._ifade_uret(_arg0(1), beklenen_tur="metin")
                self._emit("    mov  rsi, rax")
                self._emit("    mov  r8, rdx")
            else:
                self._emit("    xor  esi, esi")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_k}]")
            self._emit(f"    mov  edx, {dugum.satir}")
            self._emit(f"    mov  ecx, {dugum.sutun}")
            self._emit("    call _p_dogrula")
            self._emit("    xor  eax, eax")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "uzunluk":
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            if a_tur == "metin":
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit("    call _p_karakter_sayisi")
            elif m := re.match(r"^(\d+)\s+", a_tur):
                self._ifade_uret(a)  # B10: yan etkiler çalışsın
                self._yukle_imm64("rax", int(m.group(1)))
            elif a_tur.startswith("kesit "):
                self._ifade_uret(a)
                self._emit("    mov  rax, rdx")
            elif dizi_turu_mu(a_tur):
                self._ifade_uret(a)
                self._emit("    mov  rax, qword ptr [rax + 8]")
            elif sozluk_turlerini_ayir(a_tur) is not None:
                self._ifade_uret(a)
                self._emit("    mov  rax, qword ptr [rax + 40]")
            else:
                raise PetekHatasi(f"uzunluk() '{a_tur}' üzerinde desteklenmiyor.", satir=dugum.satir, sutun=dugum.sutun)
            self._yerel_ofset = eski_of
            return

        if islev_adi == "al" and raw_args:
            s_node = _arg0(0)
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_turlerini_ayir(s_tur) is not None:
                k_tur, v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(s_tur)
                if isinstance(s_node, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(s_node, "ortuk_donusum", None):
                    self._ref_uret(s_node, is_write=False)
                else:
                    self._ifade_uret(s_node)
                t_soz = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_soz}], rax")
                self._ifade_uret(_arg0(1), beklenen_tur=k_tur)
                self._emit("    mov  rcx, rdx" if key_is_str else "    xor  ecx, ecx")
                self._emit("    mov  rdx, rax")
                self._emit(f"    mov  rdi, qword ptr [rbp - {t_soz}]")
                self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
                self._emit("    call _p_sozluk_bul_val_ptr")
                lbl_yok = self._yeni_etiket("sal_yok")
                lbl_son = self._yeni_etiket("sal_son")
                self._emit("    test rax, rax")
                self._emit(f"    jz   {lbl_yok}")
                self._yukle_adresten(v_tur)
                self._deger_donustur_ortuk(v_tur, f"belki {v_tur}")
                self._emit(f"    jmp  {lbl_son}")
                self._emit(f"{lbl_yok}:")
                self._emit("    xor  eax, eax")
                self._emit("    xor  edx, edx")
                self._emit(f"{lbl_son}:")
                self._yerel_ofset = eski_of
                return

        if islev_adi == "sil" and raw_args:
            s_node = _arg0(0)
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_turlerini_ayir(s_tur) is not None:
                k_tur, _v_tur, key_is_str, _vo, _vs, _es, desc_lbl = self._sozluk_duzeni(s_tur)
                self._ref_uret(s_node, is_write=True)
                t_soz = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_soz}], rax")
                self._ifade_uret(_arg0(1), beklenen_tur=k_tur)
                self._emit("    mov  rcx, rdx" if key_is_str else "    xor  ecx, ecx")
                self._emit("    mov  rdx, rax")
                self._emit(f"    mov  rdi, qword ptr [rbp - {t_soz}]")
                self._emit(f"    lea  rsi, [rip + {desc_lbl}]")
                self._emit("    call _p_sozluk_sil")
                self._yerel_ofset = eski_of
                return

        if islev_adi == "anahtarlar" and raw_args:
            s_node = _arg0(0)
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                if isinstance(s_node, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(s_node, "ortuk_donusum", None):
                    self._ref_uret(s_node, is_write=False)
                else:
                    self._ifade_uret(s_node)
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_sozluk_anahtarlar_{soz_ek}")
                self._yerel_ofset = eski_of
                return

        if islev_adi in ("değerler", "degerler") and raw_args:
            s_node = _arg0(0)
            s_tur = kanonik_tur(getattr(s_node, "statik_tur", ""))
            if sozluk_p := sozluk_turlerini_ayir(s_tur):
                soz_ek = f"{tur_etiketi(sozluk_p[0])}__{tur_etiketi(sozluk_p[1])}"
                if isinstance(s_node, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(s_node, "ortuk_donusum", None):
                    self._ref_uret(s_node, is_write=False)
                else:
                    self._ifade_uret(s_node)
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_sozluk_degerler_{soz_ek}")
                self._yerel_ofset = eski_of
                return

        if islev_adi == "ekle":
            d_node = _arg0(0)
            x_node = _arg0(1)
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = dizi_ogesi_turu(d_tur, dugum, "Assembly")
            elem_tag = tur_etiketi(elem_tur)
            self._ref_uret(d_node, is_write=True)
            t_d = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_d}], rax")
            self._ifade_uret(x_node, beklenen_tur=elem_tur)
            if ikili_yazmac_turu_mu(elem_tur):
                t_x0 = self._alan_ayir(8)
                t_x1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_x0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t_x1}], rdx")
            else:
                t_x0 = self._alan_ayir(8)
                t_x1 = None
                self._emit(f"    mov  qword ptr [rbp - {t_x0}], rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_d}]")
            self._emit(f"    call _p_dizi_ekle_slot_{elem_tag}")
            t_slot = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_slot}], rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_x0}]")
            if t_x1 is not None:
                self._emit(f"    mov  rdx, qword ptr [rbp - {t_x1}]")
            self._kaydet_adrese(t_slot, elem_tur)
            self._emit("    xor  eax, eax")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "ekli":
            d_node = _arg0(0)
            x_node = _arg0(1)
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = dizi_ogesi_turu(d_tur, dugum, "Assembly")
            elem_tag = tur_etiketi(elem_tur)
            self._ifade_uret(d_node)
            self._emit("    mov  rdi, rax")
            self._emit(f"    call _p_kopya_dizi_{elem_tag}")
            t_new = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_new}], rax")
            self._ifade_uret(x_node, beklenen_tur=elem_tur)
            if ikili_yazmac_turu_mu(elem_tur):
                t_x0 = self._alan_ayir(8)
                t_x1 = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_x0}], rax")
                self._emit(f"    mov  qword ptr [rbp - {t_x1}], rdx")
            else:
                t_x0 = self._alan_ayir(8)
                t_x1 = None
                self._emit(f"    mov  qword ptr [rbp - {t_x0}], rax")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_new}]")
            self._emit(f"    call _p_dizi_ekle_slot_{elem_tag}")
            t_slot = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_slot}], rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_x0}]")
            if t_x1 is not None:
                self._emit(f"    mov  rdx, qword ptr [rbp - {t_x1}]")
            self._kaydet_adrese(t_slot, elem_tur)
            self._emit(f"    mov  rax, qword ptr [rbp - {t_new}]")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("çıkar", "cikar"):
            d_node = _arg0(0)
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            elem_tur = dizi_ogesi_turu(d_tur, dugum, "Assembly")
            elem_tag = tur_etiketi(elem_tur)
            self._ref_uret(d_node, is_write=True)
            t_d = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_d}], rax")
            if len(raw_args) > 1:
                self._ifade_uret(_arg0(1))
                self._emit("    mov  rsi, rax")
            else:
                self._emit("    mov  rsi, -1")
            self._emit(f"    mov  rdi, qword ptr [rbp - {t_d}]")
            self._emit(f"    mov  edx, {dugum.satir}")
            self._emit(f"    mov  ecx, {dugum.sutun}")
            self._emit(f"    call _p_dizi_cikar_slot_{elem_tag}")
            self._yukle_adresten(elem_tur)
            self._yerel_ofset = eski_of
            return

        if islev_adi == "temizlen":
            d_node = _arg0(0)
            d_tur = kanonik_tur(getattr(d_node, "statik_tur", ""))
            self._ref_uret(d_node, is_write=True)
            if sozluk_turlerini_ayir(d_tur) is not None:
                self._emit("    mov  rdi, rax")
                self._emit("    call _p_sozluk_temizlen")
            else:
                self._emit("    mov  qword ptr [rax + 8], 0")
            self._emit("    xor  eax, eax")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "kopya":
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            if sonuc_turlerini_ayir(a_tur) is not None:
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_kopya_{tur_etiketi(a_tur)}")
            elif dbt_mi_tur(a_tur, self.kaliplar):
                if isinstance(a, (DegiskenDugumu, NitelikErisimDugumu, IndeksErisimDugumu)) and not getattr(a, "ortuk_donusum", None):
                    self._ref_uret(a, is_write=False)
                else:
                    self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_kopya_{tur_etiketi(a_tur)}")
            elif a_tur.startswith("belki ") and self._derin_kopya_gerekli_mi(a_tur):
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit(f"    call _p_kopya_{tur_etiketi(a_tur)}")
            else:
                self._ifade_uret(a)
            self._yerel_ofset = eski_of
            return

        if islev_adi == "dizi_yap":
            a = _arg0(0)
            a_tur = kanonik_tur(getattr(a, "statik_tur", ""))
            if a_tur.startswith("kesit "):
                elem_tag = tur_etiketi(a_tur[6:].strip())
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit(f"    call _p_kesit_to_dizi_{elem_tag}")
            elif dizi_turu_mu(a_tur):
                elem_tag = tur_etiketi(a_tur[:-7].strip())
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_kopya_dizi_{elem_tag}")
            elif m := re.match(r"^(\d+)\s+(.+)$", a_tur):
                N = int(m.group(1))
                elem_tag = tur_etiketi(m.group(2).strip())
                self._ifade_uret(a)
                self._emit("    mov  rdi, rax")
                self._emit(f"    mov  esi, {N}")
                self._emit(f"    call _p_kesit_to_dizi_{elem_tag}")
            else:
                raise PetekHatasi(f"dizi_yap() '{a_tur}' üzerinde desteklenmiyor.", satir=dugum.satir, sutun=dugum.sutun)
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("boş_mu", "bos_mu"):
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            if isinstance(a, BosDugumu):
                self._emit("    mov  eax, 1")
            elif a_tur == "belki metin":
                self._ifade_uret(a)
                lbl_t = self._yeni_etiket("bm_true")
                lbl_d = self._yeni_etiket("bm_done")
                self._emit("    test rax, rax")
                self._emit(f"    jz   {lbl_t}")
                self._emit("    test rdx, rdx")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
                self._emit(f"    jmp  {lbl_d}")
                self._emit(f"{lbl_t}:")
                self._emit("    mov  eax, 1")
                self._emit(f"{lbl_d}:")
            elif a_tur.startswith("belki "):
                self._ifade_uret(a)
                self._emit("    test rax, rax")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
            elif a_tur == "metin" or a_tur.startswith("kesit "):
                self._ifade_uret(a)
                self._emit("    test rdx, rdx")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
            elif dizi_turu_mu(a_tur):
                self._ifade_uret(a)
                self._emit("    cmp  qword ptr [rax + 8], 0")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
            elif sozluk_turlerini_ayir(a_tur) is not None:
                self._ifade_uret(a)
                self._emit("    cmp  qword ptr [rax + 40], 0")
                self._emit("    sete al")
                self._emit("    movzx eax, al")
            elif m := re.match(r"^(\d+)\s+", a_tur):
                self._ifade_uret(a)
                self._emit(f"    mov  eax, {1 if int(m.group(1)) == 0 else 0}")
            else:
                self._ifade_uret(a)
                self._emit("    xor  eax, eax")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("hatalı_mı", "hatali_mi"):
            a = _arg0(0)
            self._ifade_uret(a)
            self._emit("    cmp  qword ptr [rax + 0], 0")
            self._emit("    sete al")
            self._emit("    movzx eax, al")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "hata_al":
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            _t_tur, h_tur, t_boy, _h_boy, _toplam = self.sonuc_duzen_bilgisi(a_tur)
            self._ifade_uret(a)
            t_ptr = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
            lbl_tz = self._yeni_etiket("hata_al_tz")
            self._emit("    cmp  qword ptr [rax + 0], 0")
            self._emit(f"    jne  {lbl_tz}")
            self._sonuc_alani_yukle(t_ptr, 8 + t_boy, h_tur, kopyala_dbt=True)
            self._tuzak_ekle([
                f"{lbl_tz}:",
                f"    mov  edi, {dugum.satir}",
                f"    mov  esi, {dugum.sutun}",
                "    call _p_tuzak_hata_al_basarili",
            ])
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("değer_al", "deger_al"):
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            if sonuc_turlerini_ayir(a_tur) is not None:
                t_tur, _h_tur, _t_boy, _h_boy, _toplam = self.sonuc_duzen_bilgisi(a_tur)
                self._ifade_uret(a)
                t_ptr = self._alan_ayir(8)
                self._emit(f"    mov  qword ptr [rbp - {t_ptr}], rax")
                lbl_tz = self._yeni_etiket("deger_al_sonuc_tz")
                self._emit("    cmp  qword ptr [rax + 0], 0")
                self._emit(f"    je   {lbl_tz}")
                self._sonuc_alani_yukle(t_ptr, 8, t_tur, kopyala_dbt=True)
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    f"    mov  edi, {dugum.satir}",
                    f"    mov  esi, {dugum.sutun}",
                    "    call _p_tuzak_deger_al_hatali",
                ])
                self._yerel_ofset = eski_of
                return
            alt = a_tur[6:].strip() if a_tur.startswith("belki ") else a_tur
            self._ifade_uret(a)
            lbl_tz = self._yeni_etiket("deger_al_tz")
            self._emit("    test rax, rax")
            self._emit(f"    jz   {lbl_tz}")
            if alt == "metin":
                pass
            elif ikili_yazmac_turu_mu(alt):
                self._emit("    mov  rax, qword ptr [rdx + 0]")
                self._emit("    mov  rdx, qword ptr [rdx + 8]")
            else:
                self._emit("    mov  rax, rdx")
            self._tuzak_ekle([
                f"{lbl_tz}:",
                f"    mov  edi, {dugum.satir}",
                f"    mov  esi, {dugum.sutun}",
                "    call _p_tuzak_deger_al_bos",
            ])
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("bayt_sayısı", "bayt_sayisi"):
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rax, rdx")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("karakter_sayısı", "karakter_sayisi"):
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit("    call _p_karakter_sayisi")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "baytlar":
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit("    call _p_metin_baytlar")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "karakterler":
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit("    call _p_metin_karakterler")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "dilim":
            self._dilim_uret(_arg0(0), _arg0(1), _arg0(2), dugum.satir, dugum.sutun)
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("tam_çöz", "tam_coz"):
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit("    call _p_tam_coz")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("gerçek_çöz", "gercek_coz"):
            self._ifade_uret(_arg0(0), beklenen_tur="metin")
            self._emit("    mov  rdi, rax")
            self._emit("    mov  rsi, rdx")
            self._emit("    call _p_gercek_coz")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "girdi":
            if raw_args:
                self._ifade_uret(_arg0(0), beklenen_tur="metin")
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
            else:
                self._emit("    lea  rdi, [rip + .LC_empty_str]")
                self._emit("    xor  esi, esi")
            self._emit("    call _p_girdi")
            self._yerel_ofset = eski_of
            return

        if islev_adi == "metin":
            a = _arg0(0)
            a_tur = self._etkin_tur(a)
            a_tag = tur_etiketi(a_tur)
            self._ifade_uret(a)
            if a_tur == "metin":
                pass
            elif ikili_yazmac_turu_mu(a_tur):
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit(f"    call _p_metin_{a_tag}")
            else:
                self._emit("    mov  rdi, rax")
                self._emit(f"    call _p_metin_{a_tag}")
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("tür", "tur"):
            if raw_args:
                a0 = _arg0(0)
                self._ifade_uret(a0)  # B10: yan etki korunsun
                tur_str = getattr(a0, "statik_tur", "bilinmeyen")
            else:
                tur_str = "yok"
            lbl, blen = self._metin_sabiti_etiketi(tur_str)
            self._emit(f"    lea  rax, [rip + {lbl}]")
            self._yukle_imm64("rdx", blen)
            self._yerel_ofset = eski_of
            return

        # --- Bit İşlemleri ---
        if islev_adi in ("bit_ve", "bit_veya", "bit_özel_veya", "bit_ozel_veya"):
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            t_a = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
            self._ifade_uret(_arg0(1), beklenen_tur=sonuc_tur)
            self._emit("    mov  rcx, rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_a}]")
            if islev_adi == "bit_ve":
                self._emit("    and  rax, rcx")
            elif islev_adi == "bit_veya":
                self._emit("    or   rax, rcx")
            else:
                self._emit("    xor  rax, rcx")
            self._normalizasyon_uret(sonuc_tur)
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("bit_değil", "bit_degil"):
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            self._emit("    not  rax")
            self._normalizasyon_uret(sonuc_tur)
            self._yerel_ofset = eski_of
            return

        if islev_adi in ("sola_kaydır", "sola_kaydir", "sağa_kaydır", "saga_kaydir"):
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            w = tur_bit_genisligi(sonuc_tur)
            tag = tur_etiketi(sonuc_tur)
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            t_a = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
            self._ifade_uret(_arg0(1))
            self._emit("    mov  rcx, rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_a}]")
            lbl_tz = self._yeni_etiket("kaydir_tz")
            self._emit(f"    cmp  rcx, {w}")
            self._emit(f"    jae  {lbl_tz}")
            self._tuzak_ekle([
                f"{lbl_tz}:",
                "    mov  rdi, rcx",
                f"    lea  rsi, [rip + .LC_tn_{tag}]",
                f"    mov  edx, {w}",
                f"    mov  ecx, {dugum.satir}",
                f"    mov  r8d, {dugum.sutun}",
                "    call _p_tuzak_kaydirma",
            ])
            if islev_adi in ("sola_kaydır", "sola_kaydir"):
                self._emit("    shl  rax, cl")
                self._normalizasyon_uret(sonuc_tur)
            else:
                if sonuc_tur in ISARETLI_TAM_TURLER:
                    self._emit("    sar  rax, cl")
                else:
                    self._emit("    shr  rax, cl")
            self._yerel_ofset = eski_of
            return

        # --- Sarmal ve Doygun Aritmetik ---
        if islev_adi in (
            "sarmal_topla", "sarmal_çıkar", "sarmal_cikar", "sarmal_çarp", "sarmal_carp",
            "doygun_topla", "doygun_çıkar", "doygun_cikar", "doygun_çarp", "doygun_carp",
        ):
            self._sarmal_doygun_uret(islev_adi, _arg0(0), _arg0(1), kanonik_tur(getattr(dugum, "statik_tur", "tam64")))
            self._yerel_ofset = eski_of
            return

        # --- kes_böl / kes_kalan ---
        if islev_adi in ("kes_böl", "kes_bol", "kes_kalan"):
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            t_a = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
            self._ifade_uret(_arg0(1), beklenen_tur=sonuc_tur)
            self._emit("    mov  rcx, rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_a}]")
            lbl_div0 = self._yeni_etiket("kes_div0")
            self._emit("    test rcx, rcx")
            self._emit(f"    jz   {lbl_div0}")
            self._tuzak_ekle([
                f"{lbl_div0}:",
                f"    mov  edi, {dugum.satir}",
                f"    mov  esi, {dugum.sutun}",
                "    call _p_tuzak_sifira_bolme",
            ])
            if sonuc_tur in DOGAL_TAM_TURLER:
                self._emit("    xor  edx, edx")
                self._emit("    div  rcx")
                if islev_adi == "kes_kalan":
                    self._emit("    mov  rax, rdx")
            else:
                alt_val, _ = SABIT_GENISLIK_ARALIKLARI[sonuc_tur]
                lbl_ok = self._yeni_etiket("kes_not_min")
                lbl_done = self._yeni_etiket("kes_done")
                self._emit("    cmp  rcx, -1")
                self._emit(f"    jne  {lbl_ok}")
                self._yukle_imm64("r9", alt_val)
                self._emit("    cmp  rax, r9")
                self._emit(f"    jne  {lbl_ok}")
                if islev_adi in ("kes_böl", "kes_bol"):
                    lbl_ovf = self._yeni_etiket("kes_ovf")
                    self._emit("    mov  r8, rax")
                    self._emit(f"    jmp  {lbl_ovf}")
                    self._tuzak_ekle([
                        f"{lbl_ovf}:",
                        "    mov  rdi, r8",
                        "    mov  rsi, -1",
                        f"    lea  rdx, [rip + {self._tinfo_sembolu(sonuc_tur)}]",
                        f"    mov  ecx, {dugum.satir}",
                        f"    mov  r8d, {dugum.sutun}",
                        "    call _p_tuzak_kes_bol_tasma",
                    ])
                else:
                    self._emit("    xor  eax, eax")
                    self._emit(f"    jmp  {lbl_done}")
                self._emit(f"{lbl_ok}:")
                self._emit("    cqo")
                self._emit("    idiv rcx")
                if islev_adi == "kes_kalan":
                    self._emit("    mov  rax, rdx")
                self._emit(f"{lbl_done}:")
            self._yerel_ofset = eski_of
            return

        # --- mutlak ---
        if islev_adi == "mutlak":
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            if sonuc_tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                self._emit("    mov  rcx, 0x7FFFFFFFFFFFFFFF")
                self._emit("    and  rax, rcx")
            elif sonuc_tur in ("gerçek32", "gercek32"):
                self._emit("    and  eax, 0x7FFFFFFF")
            elif sonuc_tur in ISARETLI_TAM_TURLER:
                lbl_pos = self._yeni_etiket("mut_pos")
                lbl_tz = self._yeni_etiket("mut_tz")
                self._emit("    test rax, rax")
                self._emit(f"    jns  {lbl_pos}")
                self._emit("    mov  r8, rax")
                if sonuc_tur == "tam8":
                    self._emit("    neg  al")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsx rax, al")
                elif sonuc_tur == "tam16":
                    self._emit("    neg  ax")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsx rax, ax")
                elif sonuc_tur == "tam32":
                    self._emit("    neg  eax")
                    self._emit(f"    jo   {lbl_tz}")
                    self._emit("    movsxd rax, eax")
                else:
                    self._emit("    neg  rax")
                    self._emit(f"    jo   {lbl_tz}")
                self._emit(f"{lbl_pos}:")
                self._tuzak_ekle([
                    f"{lbl_tz}:",
                    "    mov  edi, 6",
                    "    mov  rsi, r8",
                    "    xor  edx, edx",
                    f"    lea  rcx, [rip + {self._tinfo_sembolu(sonuc_tur)}]",
                    f"    mov  r8d, {dugum.satir}",
                    f"    mov  r9d, {dugum.sutun}",
                    "    call _p_tuzak_tasma_isaretli",
                ])
            self._yerel_ofset = eski_of
            return

        # --- karekök ---
        if islev_adi in ("karekök", "karekok"):
            self._ifade_uret(_arg0(0), beklenen_tur="gerçek64")
            self._emit("    movq xmm0, rax")
            lbl_ok = self._yeni_etiket("sqrt_ok")
            lbl_tz = self._yeni_etiket("sqrt_tz")
            self._emit("    xorpd xmm1, xmm1")
            self._emit("    ucomisd xmm0, xmm1")
            self._emit(f"    jp   {lbl_ok}")
            self._emit(f"    jb   {lbl_tz}")
            self._emit(f"{lbl_ok}:")
            self._emit("    sqrtsd xmm0, xmm0")
            self._emit("    movq rax, xmm0")
            self._tuzak_ekle([
                f"{lbl_tz}:",
                f"    mov  edi, {dugum.satir}",
                f"    mov  esi, {dugum.sutun}",
                "    call _p_tuzak_karekok_negatif",
            ])
            self._yerel_ofset = eski_of
            return

        # --- en_büyük / en_küçük (B10: tek değerlendirme) ---
        if islev_adi in ("en_büyük", "en_buyuk", "en_küçük", "en_kucuk"):
            is_max = islev_adi in ("en_büyük", "en_buyuk")
            sonuc_tur = kanonik_tur(getattr(dugum, "statik_tur", "tam64"))
            self._ifade_uret(_arg0(0), beklenen_tur=sonuc_tur)
            t_a = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
            self._ifade_uret(_arg0(1), beklenen_tur=sonuc_tur)
            self._emit("    mov  rcx, rax")
            self._emit(f"    mov  rax, qword ptr [rbp - {t_a}]")
            if sonuc_tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                lbl_k = self._yeni_etiket("minmax_ok")
                self._emit("    movq xmm0, rax")
                self._emit("    movq xmm1, rcx")
                if is_max:
                    self._emit("    ucomisd xmm0, xmm1")
                else:
                    self._emit("    ucomisd xmm1, xmm0")
                self._emit(f"    jae  {lbl_k}")
                self._emit("    mov  rax, rcx")
                self._emit(f"{lbl_k}:")
            elif sonuc_tur in ("gerçek32", "gercek32"):
                lbl_k = self._yeni_etiket("minmax32_ok")
                self._emit("    movd xmm0, eax")
                self._emit("    movd xmm1, ecx")
                if is_max:
                    self._emit("    ucomiss xmm0, xmm1")
                else:
                    self._emit("    ucomiss xmm1, xmm0")
                self._emit(f"    jae  {lbl_k}")
                self._emit("    mov  rax, rcx")
                self._emit(f"{lbl_k}:")
            elif sonuc_tur in DOGAL_TAM_TURLER:
                self._emit("    cmp  rax, rcx")
                self._emit(f"    {'cmovb' if is_max else 'cmova'} rax, rcx")
            else:
                self._emit("    cmp  rax, rcx")
                self._emit(f"    {'cmovl' if is_max else 'cmovg'} rax, rcx")
            self._yerel_ofset = eski_of
            return

        # --- yakın_mı ---
        if islev_adi in ("yakın_mı", "yakin_mi"):
            self._ifade_uret(_arg0(0), beklenen_tur="gerçek64")
            t_a = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
            self._ifade_uret(_arg0(1), beklenen_tur="gerçek64")
            t_b = self._alan_ayir(8)
            self._emit(f"    mov  qword ptr [rbp - {t_b}], rax")
            if len(raw_args) > 2:
                self._ifade_uret(_arg0(2), beklenen_tur="gerçek64")
                self._emit("    movq xmm2, rax")
            else:
                bits_tol = struct.unpack("<Q", struct.pack("<d", 1e-9))[0]
                self._yukle_imm64("rax", bits_tol)
                self._emit("    movq xmm2, rax")
            self._emit(f"    movsd xmm0, qword ptr [rbp - {t_a}]")
            self._emit(f"    subsd xmm0, qword ptr [rbp - {t_b}]")
            self._emit("    movq rax, xmm0")
            self._emit("    mov  rcx, 0x7FFFFFFFFFFFFFFF")
            self._emit("    and  rax, rcx")
            self._emit("    movq xmm0, rax")
            self._emit("    ucomisd xmm2, xmm0")
            self._emit("    setae al")
            self._emit("    movzx eax, al")
            self._yerel_ofset = eski_of
            return

        # --- Açık Tür Dönüşümleri ---
        hedef_tur_norm = tur_adi_norm(islev_adi)
        if hedef_tur_norm in SISTEM_TAMSAYI_TURLERI or hedef_tur_norm in SISTEM_GERCEK_TURLERI or hedef_tur_norm in ("karakter", "mantık", "mantik"):
            self._acik_donusum_uret(kanonik_tur(hedef_tur_norm), _arg0(0), dugum.satir, dugum.sutun)
            self._yerel_ofset = eski_of
            return

        raise PetekHatasi(f"Tanımlanmamış işlev: '{islev_adi}'", satir=dugum.satir, sutun=dugum.sutun)

    def _sarmal_doygun_uret(self, islev_adi: str, a_node, b_node, sonuc_tur: str):
        self._ifade_uret(a_node, beklenen_tur=sonuc_tur)
        t_a = self._alan_ayir(8)
        self._emit(f"    mov  qword ptr [rbp - {t_a}], rax")
        self._ifade_uret(b_node, beklenen_tur=sonuc_tur)
        self._emit("    mov  rcx, rax")
        self._emit(f"    mov  rax, qword ptr [rbp - {t_a}]")

        if islev_adi.startswith("sarmal_"):
            if islev_adi == "sarmal_topla":
                self._emit("    add  rax, rcx")
            elif islev_adi in ("sarmal_çıkar", "sarmal_cikar"):
                self._emit("    sub  rax, rcx")
            else:
                self._emit("    imul rax, rcx")
            self._normalizasyon_uret(sonuc_tur)
            return

        # Doygun aritmetik
        w = tur_bit_genisligi(sonuc_tur)
        alt_val, ust_val = SABIT_GENISLIK_ARALIKLARI[sonuc_tur]
        if w < 64:
            if islev_adi == "doygun_topla":
                self._emit("    add  rax, rcx")
            elif islev_adi in ("doygun_çıkar", "doygun_cikar"):
                self._emit("    sub  rax, rcx")
            else:
                self._emit("    imul rax, rcx")
            self._yukle_imm64("r8", alt_val)
            self._yukle_imm64("r9", ust_val)
            self._emit("    cmp  rax, r8")
            self._emit("    cmovl rax, r8")
            self._emit("    cmp  rax, r9")
            self._emit("    cmovg rax, r9")
            return

        lbl_ok = self._yeni_etiket("doy_ok")
        if sonuc_tur in ISARETLI_TAM_TURLER:
            if islev_adi == "doygun_topla":
                self._emit("    add  rax, rcx")
                self._emit(f"    jno  {lbl_ok}")
                self._yukle_imm64("rax", 9223372036854775807)
                self._yukle_imm64("rdx", -9223372036854775808)
                self._emit("    test rcx, rcx")
                self._emit("    cmovs rax, rdx")
            elif islev_adi in ("doygun_çıkar", "doygun_cikar"):
                self._emit("    sub  rax, rcx")
                self._emit(f"    jno  {lbl_ok}")
                self._yukle_imm64("rax", -9223372036854775808)
                self._yukle_imm64("rdx", 9223372036854775807)
                self._emit("    test rcx, rcx")
                self._emit("    cmovs rax, rdx")
            else:
                self._emit("    mov  r8, rax")
                self._emit("    imul rax, rcx")
                self._emit(f"    jno  {lbl_ok}")
                self._emit("    xor  r8, rcx")
                self._yukle_imm64("rax", 9223372036854775807)
                self._yukle_imm64("rdx", -9223372036854775808)
                self._emit("    test r8, r8")
                self._emit("    cmovs rax, rdx")
            self._emit(f"{lbl_ok}:")
        else:
            if islev_adi == "doygun_topla":
                self._emit("    add  rax, rcx")
                self._emit(f"    jnc  {lbl_ok}")
                self._emit("    mov  rax, -1")
            elif islev_adi in ("doygun_çıkar", "doygun_cikar"):
                self._emit("    sub  rax, rcx")
                self._emit(f"    jnc  {lbl_ok}")
                self._emit("    xor  eax, eax")
            else:
                self._emit("    mul  rcx")
                self._emit(f"    jnc  {lbl_ok}")
                self._emit("    mov  rax, -1")
            self._emit(f"{lbl_ok}:")

    def _acik_donusum_uret(self, hedef_tur: str, arg_node, satir: int, sutun: int):
        arg_tur = self._etkin_tur(arg_node)

        if hedef_tur == "mantık":
            self._ifade_uret(arg_node)
            if arg_tur in ("metin",) or arg_tur.startswith("kesit "):
                self._emit("    test rdx, rdx")
                self._emit("    setne al")
                self._emit("    movzx eax, al")
            elif arg_tur in ("gerçek64", "gerçek", "gercek64", "gercek"):
                self._emit("    movq xmm0, rax")
                self._emit("    xorpd xmm1, xmm1")
                self._emit("    ucomisd xmm0, xmm1")
                self._emit("    setne al")
                self._emit("    setp cl")
                self._emit("    or   al, cl")
                self._emit("    movzx eax, al")
            else:
                self._emit("    test rax, rax")
                self._emit("    setne al")
                self._emit("    movzx eax, al")
            return

        if hedef_tur == "karakter":
            self._ifade_uret(arg_node)
            if arg_tur == "metin":
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit(f"    mov  edx, {satir}")
                self._emit(f"    mov  ecx, {sutun}")
                self._emit("    call _p_donustur_karakter_metin")
            else:
                self._emit("    mov  rdi, rax")
                self._emit(f"    mov  esi, {satir}")
                self._emit(f"    mov  edx, {sutun}")
                self._emit("    call _p_donustur_karakter_int")
            return

        if hedef_tur in ("gerçek32", "gerçek64", "gerçek"):
            is_g32 = 1 if hedef_tur == "gerçek32" else 0
            if arg_tur == "metin":
                self._ifade_uret(arg_node)
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._emit(f"    mov  edx, {is_g32}")
                self._emit(f"    mov  ecx, {satir}")
                self._emit(f"    mov  r8d, {sutun}")
                self._emit("    call _p_donustur_gercek_metin")
            else:
                self._ifade_uret(arg_node, beklenen_tur=hedef_tur)
            return

        # Hedef sabit genişlikli tamsayı
        alt_val, ust_val = SABIT_GENISLIK_ARALIKLARI[hedef_tur]
        tinfo = self._tinfo_sembolu(hedef_tur)
        hedef_isaretli = hedef_tur in ISARETLI_TAM_TURLER

        if arg_tur == "metin":
            self._ifade_uret(arg_node)
            if hedef_isaretli:
                self._emit("    sub  rsp, 16")
                self._emit(f"    mov  qword ptr [rsp + 0], {sutun}")
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._yukle_imm64("rdx", alt_val)
                self._yukle_imm64("rcx", ust_val)
                self._emit(f"    lea  r8, [rip + {tinfo}]")
                self._emit(f"    mov  r9d, {satir}")
                self._emit("    call _p_donustur_int_metin")
                self._emit("    add  rsp, 16")
            else:
                self._emit("    mov  rdi, rax")
                self._emit("    mov  rsi, rdx")
                self._yukle_imm64("rdx", ust_val)
                self._emit(f"    lea  rcx, [rip + {tinfo}]")
                self._emit(f"    mov  r8d, {satir}")
                self._emit(f"    mov  r9d, {sutun}")
                self._emit("    call _p_donustur_uint_metin")
            return

        if arg_tur in ("gerçek32", "gerçek64", "gerçek", "gercek32", "gercek64", "gercek"):
            self._ifade_uret(arg_node, beklenen_tur="gerçek64")
            self._emit("    movq xmm0, rax")
            if hedef_isaretli:
                self._yukle_imm64("rdi", alt_val)
                self._yukle_imm64("rsi", ust_val)
                self._emit(f"    lea  rdx, [rip + {tinfo}]")
                self._emit(f"    mov  ecx, {satir}")
                self._emit(f"    mov  r8d, {sutun}")
                self._emit("    call _p_donustur_int_float")
            else:
                self._yukle_imm64("rdi", ust_val)
                self._emit(f"    lea  rsi, [rip + {tinfo}]")
                self._emit(f"    mov  edx, {satir}")
                self._emit(f"    mov  ecx, {sutun}")
                self._emit("    call _p_donustur_uint_float")
            return

        # Tamsayı / karakter / mantık -> Tamsayı
        self._ifade_uret(arg_node)
        if arg_tur in ("doğal64", "doğal", "boyut", "karakter"):
            self._emit("    mov  rdi, rax")
            self._yukle_imm64("rsi", ust_val)
            self._emit(f"    lea  rdx, [rip + {tinfo}]")
            self._emit(f"    mov  ecx, {satir}")
            self._emit(f"    mov  r8d, {sutun}")
            self._emit("    call _p_donustur_uint_uint")
        else:
            # İşaretli (veya <=32 bit doğal) kaynak: int64_t aralığında temsil edilir
            ust_i64 = min(ust_val, 9223372036854775807)
            self._emit("    mov  rdi, rax")
            self._yukle_imm64("rsi", alt_val)
            self._yukle_imm64("rdx", ust_i64)
            self._emit(f"    lea  rcx, [rip + {tinfo}]")
            self._emit(f"    mov  r8d, {satir}")
            self._emit(f"    mov  r9d, {sutun}")
            self._emit("    call _p_donustur_int_int")


# -----------------------------------------------------------------------------
# Dışa Aktarılan API ve CLI Giriş Noktaları
# -----------------------------------------------------------------------------
def asm_araclari_bul() -> tuple[str | None, str | None]:
    """Sistemdeki GNU Assembler ('/usr/bin/as' veya PATH) ile bağlayıcıyı ('gcc'/'cc') bulur."""
    as_yol = "/usr/bin/as" if os.path.exists("/usr/bin/as") else shutil.which("as")
    baglayici = None
    for aday in ("gcc", "cc", "clang"):
        p = shutil.which(aday)
        if p:
            baglayici = p
            break
    return as_yol, baglayici


def asm_kod_uret(kaynak: str, dosya_adi: str = "<kod>", sozlesmesiz: bool = False) -> str:
    """
    Petek kaynak kodunu C'ye hiç uğramadan doğrudan GNU Assembler
    (.intel_syntax noprefix) uyumlu x86-64 Assembly (.s) metnine dönüştürür.
    """
    kip, _ = kip_belirle(kaynak, dosya_adi=dosya_adi)
    if kip != "sistem":
        raise PetekHatasi(
            "Assembly arka ucu yalnızca '# kip: sistem' dosyalarını derler.",
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak,
        )

    hatalar, _notlar, ast = denetle_kaynak(kaynak, dosya_adi=dosya_adi, ast_dondur=True)
    if hatalar:
        if len(hatalar) == 1:
            raise hatalar[0]
        ph = PetekHatasi(
            hatalar[0].mesaj,
            satir=hatalar[0].satir,
            sutun=hatalar[0].sutun,
            dosya_adi=dosya_adi,
            kaynak_kod=kaynak,
        )
        ph.bicimlendir = lambda renkli=True: "\n".join(h.bicimlendir(renkli) for h in hatalar)
        raise ph

    ureteci = AsmUretici(dosya_adi=dosya_adi, kaynak_kod=kaynak, sozlesmesiz=sozlesmesiz)
    return ureteci.uret(ast)


def asm_derle(
    kaynak: str,
    cikti_yolu: str,
    dosya_adi: str = "<kod>",
    yalnizca_asm: bool = False,
    sozlesmesiz: bool = False,
) -> str:
    """
    Petek kaynağını doğrudan x86-64 Assembly (.s) dosyasına üretir ve
    yalnizca_asm=False ise /usr/bin/as + gcc -no-pie ... -lm ile ELF ikilisine derler.
    Üretilen çıktı dosya yolunu döndürür.
    """
    asm_kod = asm_kod_uret(kaynak, dosya_adi=dosya_adi, sozlesmesiz=sozlesmesiz)

    if yalnizca_asm:
        with open(cikti_yolu, "w", encoding="utf-8") as f:
            f.write(asm_kod)
        return cikti_yolu

    as_yol, baglayici = asm_araclari_bul()
    if not as_yol:
        raise RuntimeError("Sistemde GNU Assembler (/usr/bin/as) bulunamadı.")
    if not baglayici:
        raise RuntimeError("Sistemde bağlayıcı (gcc/cc/clang) bulunamadı.")

    with tempfile.TemporaryDirectory(prefix="petek_asm_") as td:
        s_yolu = os.path.join(td, "program.s")
        o_yolu = os.path.join(td, "program.o")
        with open(s_yolu, "w", encoding="utf-8") as f:
            f.write(asm_kod)

        p_as = subprocess.run(
            [as_yol, "--64", s_yolu, "-o", o_yolu],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        if p_as.returncode != 0:
            raise RuntimeError(f"GNU Assembler (as) hatası:\n{p_as.stderr or p_as.stdout}")

        p_ld = subprocess.run(
            [baglayici, "-no-pie", o_yolu, "-o", cikti_yolu, "-lm"],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        if p_ld.returncode != 0:
            raise RuntimeError(f"Bağlayıcı ({baglayici}) hatası:\n{p_ld.stderr or p_ld.stdout}")

    return cikti_yolu


def asm_derle_ve_calistir(
    kaynak: str,
    dosya_adi: str = "<kod>",
    girdi_metni: str | None = None,
    sozlesmesiz: bool = False,
) -> tuple[int, str, str]:
    """
    Petek kaynağını geçici dizinde x86-64 ELF ikilisine derleyip çalıştırır;
    (cikis_kodu, stdout, stderr) üçlüsünü döndürür.
    """
    with tempfile.TemporaryDirectory(prefix="petek_asm_run_") as td:
        ikili = os.path.join(td, "prog")
        try:
            asm_derle(kaynak, ikili, dosya_adi=dosya_adi, yalnizca_asm=False, sozlesmesiz=sozlesmesiz)
        except PetekHatasi as ph:
            return 1, "", ph.bicimlendir() + "\n"

        if girdi_metni is not None:
            rp = subprocess.run(
                [ikili],
                input=girdi_metni,
                capture_output=True,
                text=True,
                timeout=20,
            )
        else:
            rp = subprocess.run(
                [ikili],
                capture_output=True,
                text=True,
                timeout=20,
                stdin=subprocess.DEVNULL,
            )
        return rp.returncode, rp.stdout, rp.stderr


def asm_derle_cli(
    dosya_yolu: str,
    cikti: str | None = None,
    yalnizca_asm: bool = False,
    sozlesmesiz: bool = False,
) -> int:
    """'petek derle --hedef=asm' alt komutunu yürütür. Çıkış kodu: 0 (başarı), 1 (hata)."""
    if not os.path.exists(dosya_yolu):
        print(f"{boya('[Hata]', '1;31', renkli_mi())} '{dosya_yolu}' dosyası bulunamadı.", file=sys.stderr)
        return 1

    try:
        with open(dosya_yolu, "r", encoding="utf-8") as f:
            kaynak_kod = f.read()
    except Exception as e:
        print(f"{boya('[Dosya Okuma Hatası]', '1;31', renkli_mi())} {dosya_hatasi_satiri('dosyası okunamadı', dosya_yolu, e, renkli_mi())}", file=sys.stderr)
        return 1

    kok = dosya_yolu[:-4] if dosya_yolu.endswith(".bal") else dosya_yolu
    hedef_yol = cikti if cikti else (kok + ".s" if yalnizca_asm else kok)
    engel = derleme_ciktisi_engeli(dosya_yolu, None if yalnizca_asm else hedef_yol, hedef_yol if yalnizca_asm else None, renkli_mi())
    if engel:
        print(engel, file=sys.stderr)
        return 1

    try:
        uret_yol = asm_derle(
            kaynak_kod,
            hedef_yol,
            dosya_adi=dosya_yolu,
            yalnizca_asm=yalnizca_asm,
            sozlesmesiz=sozlesmesiz,
        )
    except PetekHatasi as ph:
        if ph.dosya_adi in (None, "", "<kod>"):
            ph.dosya_adi = dosya_yolu
        if not ph.kaynak_kod:
            ph.kaynak_kod = kaynak_kod
        print(ph.bicimlendir(renkli_mi()), file=sys.stderr)
        return 1
    except Exception as e:
        # RuntimeError iletileri (as/bağlayıcı bulunamadı, as hatası) zaten Türkçe
        print(f"{boya('[Assembly Derleme Hatası]', '1;31', renkli_mi())} {e if type(e) is RuntimeError else istisna_turkce(e)}", file=sys.stderr)
        return 1

    if yalnizca_asm:
        print(f"x86-64 Assembly dosyası üretildi: {uret_yol}")
    return 0

